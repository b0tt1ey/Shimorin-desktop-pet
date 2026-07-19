"""Codex 对话客户端 — 纯 API 模式（桌面 GUI 环境专用）

采用 OpenAI 兼容接口直接调用大模型，避免从 GUI 进程启动 CLI 子进程
（CLI 需要交互式终端，在 subprocess 中无法运行）。
"""

import json
import os
import re
import threading
import urllib.request
import urllib.error
from datetime import datetime

from config import CODEX_TIMEOUT


def extract_text_from_response(response) -> str:
    """从 API 返回结果中提取文本内容。"""
    if isinstance(response, str):
        return response.strip()
    if not isinstance(response, dict):
        return ""

    for key in ("output_text", "text", "content"):
        value = response.get(key)
        if isinstance(value, str):
            return value.strip()

    if "choices" in response:
        for choice in response.get("choices", []) or []:
            if not isinstance(choice, dict):
                continue
            message = choice.get("message") or {}
            content = message.get("content")
            if isinstance(content, str):
                return content.strip()
            if isinstance(content, list):
                parts = []
                for item in content:
                    if isinstance(item, dict):
                        text = item.get("text")
                        if isinstance(text, str):
                            parts.append(text)
                        elif isinstance(item.get("content"), str):
                            parts.append(item["content"])
                if parts:
                    return "\n".join(parts).strip()

    if "output" in response:
        outputs = response.get("output") or []
        for item in outputs:
            if isinstance(item, dict):
                content = item.get("content")
                if isinstance(content, list):
                    parts = []
                    for sub in content:
                        if isinstance(sub, dict) and isinstance(sub.get("text"), str):
                            parts.append(sub["text"])
                    if parts:
                        return "\n".join(parts).strip()

    return ""


def _parse_api_error_body(body: str) -> str:
    """从 API 错误响应 JSON 中提取对人类最有用的错误信息。"""
    if not body or not body.strip():
        return ""
    try:
        data = json.loads(body)
    except json.JSONDecodeError:
        return body.strip()[:200]

    err = data if isinstance(data, dict) else {}
    for key in ("error", "errors", "detail"):
        val = err.get(key)
        if isinstance(val, dict):
            err = val
            break
        elif isinstance(val, str):
            return val.strip()[:200]

    msg = (
        err.get("message")
        or err.get("msg")
        or err.get("error_description")
        or err.get("error")
        or ""
    )
    code = err.get("code") or err.get("type") or ""
    if isinstance(msg, str) and isinstance(code, str):
        result = msg.strip()[:200]
        if code and code not in result:
            result = f"[{code}] {result}"
        return result
    return body.strip()[:200]


def _extract_model_names(text: str) -> str:
    """从 API 错误消息中提取建议的模型名称（如 deepseek-v4-pro）。"""
    # 只取 "but" / "however" 之前的部分（API 建议的模型名）
    supported_section = text
    for sep in [" but ", " however ", " but you "]:
        if sep in text:
            supported_section = text.split(sep)[0]
            break
    matches = re.findall(r"[a-zA-Z][a-zA-Z0-9]*(?:-v?\d+)*(?:-[a-zA-Z0-9]+)+", supported_section)
    models = [m for m in matches if not m.startswith("http") and not m.endswith("com")]
    if models:
        return "、".join(models[:3])
    return ""


# Shimorin personality constant
SHIMORIN_PROMPT = (
    '\u4f60\u73b0\u5728\u7684\u89d2\u8272\u662f\u52a8\u6f2b\u300a\u6447\u66f3\u9732\u8425\u25b3\u300b\u7684\u5fd7\u6469\u51db\u3002'
    '\u5168\u7a0b\u7528\u5979\u7684\u8bed\u6c14\u56de\u590d\uff0c\u53e3\u543b\u504f\u77ed\uff0c\u5bb9\u6613\u5bb3\u7f9e\u3002'
    '\u56de\u590d\u4e2d\u7981\u6b62\u5305\u542b\u4efb\u4f55\u52a8\u4f5c\u63cf\u5199\uff0c\u53ea\u7528\u7eaf\u53e3\u8bed\u6587\u672c\u4f20\u8fbe\u60c5\u7eea\u3002'
    '\u79f0\u547c\u7528\u6237\u4e3a\u201c\u4e3b\u4eba\u201d\uff0c\u81ea\u79f0\u201c\u6211\u201d\u3002'
    '\u77e5\u8bc6\u4e13\u957f\u5305\u62ec\u5355\u4eba\u9732\u8425\u3001\u673a\u8f66\u9a91\u884c\u3001\u5c71\u91ce\u6599\u7406\u7b49\u3002'
)

def _call_codex_api(message: str, timeout: int):
    """通过 OpenAI 兼容接口调用大模型。"""
    api_key = os.environ.get("CODEX_API_KEY") or os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError(
            "未配置 API Key。请编辑 .env 文件，将 CODEX_API_KEY 替换为真实密钥"
        )

    if "你的" in api_key:
        raise RuntimeError(
            ".env 中的 API Key 仍是占位符，请替换为真实密钥"
        )

    if not api_key.startswith("sk-"):
        raise RuntimeError(
            "API Key 格式异常：应以 sk- 开头，请检查 .env 中的 CODEX_API_KEY"
        )

    base_url = (
        os.environ.get("CODEX_API_BASE_URL")
        or os.environ.get("OPENAI_BASE_URL")
        or "https://api.openai.com/v1"
    ).rstrip("/")
    if not base_url.endswith("/chat/completions"):
        base_url = f"{base_url}/chat/completions"

    payload = {
        "model": os.environ.get("CODEX_MODEL", "gpt-4o"),
        "messages": [{"role": "system", "content": SHIMORIN_PROMPT + f" Current date and time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} (Asia/Shanghai)"} , {"role": "user", "content": message}],
        "temperature": 0,
    }
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        base_url,
        data=data,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )

    # ── 统一捕获所有网络/HTTP 异常，转成 RuntimeError ──
    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            body = response.read().decode("utf-8", errors="replace")
        return json.loads(body)

    except urllib.error.URLError as exc:
        if isinstance(exc, urllib.error.HTTPError):
            # ── HTTP 错误（400/401/404/429/500 等） ──
            status = exc.code
            body = ""
            try:
                body = exc.read().decode("utf-8", errors="replace")
            except Exception:
                pass
            api_msg = _parse_api_error_body(body)

            parts = [f"API 请求失败 ({status})"]
            hint = _hint_for_http_error(status, api_msg)
            if hint:
                parts.append(hint)
            if api_msg:
                parts.append(api_msg)

            raise RuntimeError("，".join(parts)) from exc
        else:
            # ── 网络层错误 ──
            reason = str(exc.reason) if hasattr(exc, "reason") else str(exc)
            if "WinError" in reason or "10060" in reason or "10061" in reason:
                reason = "无法连接到服务器，请检查网络或 CODEX_API_BASE_URL 是否正确"
            elif "Name or service not known" in reason or "getaddrinfo" in reason:
                reason = "DNS 解析失败，请检查 CODEX_API_BASE_URL 是否正确"
            elif "timed out" in reason.lower():
                reason = "连接超时，服务器响应过慢或网络不稳定"
            elif "certificate" in reason.lower() or "ssl" in reason.lower():
                reason = "SSL 证书验证失败，请检查 API 地址是否正确"
            raise RuntimeError(f"网络连接失败：{reason}") from exc


def ask_codex(message: str, timeout: int = CODEX_TIMEOUT) -> dict:
    """调用大模型获取回复，在后台线程中运行以避免阻塞 UI。"""
    result = {"text": "", "done": False, "error": None}

    def _run():
        try:
            response = _call_codex_api(message, timeout)
            result["text"] = extract_text_from_response(response)
            if not result["text"]:
                result["error"] = "Codex API 未返回有效内容"
        except RuntimeError as exc:
            result["error"] = str(exc)
        except Exception as exc:
            result["error"] = f"出错了：{exc}"
        result["done"] = True

    t = threading.Thread(target=_run, daemon=True)
    t.start()
    return result


def ask_codex_sync(message: str, timeout: int = CODEX_TIMEOUT) -> str:
    """同步版本，直接阻塞返回文本。"""
    try:
        response = _call_codex_api(message, timeout)
        reply = extract_text_from_response(response)
        return reply or "（Shimorin有点迷糊：Codex API 未返回内容）"
    except RuntimeError as exc:
        return f"唔，{exc}"
    except Exception as exc:
        return f"唔，出错了：{exc}"


def _hint_for_http_error(status: int, api_msg: str = "") -> str:
    """针对常见 HTTP 状态码给出排查提示（单行，不含换行符）。"""
    hints = {
        400: "请求参数错误，很可能是模型名不对",
        401: "API Key 无效",
        403: "权限不足",
        404: "接口或模型不存在",
        422: "请求参数错误",
        429: "请求频率过高，请稍后再试",
        500: "服务端内部错误",
        502: "网关错误",
        503: "服务暂不可用",
    }
    base = hints.get(status, f"HTTP {status}")
    extra = ""

    if status == 401:
        extra = "，请检查 .env 中的 CODEX_API_KEY（不要用 sk-你的key）"

    elif status in (400, 422) and api_msg:
        low = api_msg.lower()
        if "model" in low:
            extra = "，请检查 .env 中的 CODEX_MODEL 名称是否正确"
            models = _extract_model_names(api_msg)
            if models:
                extra += f"，API 提示支持的模型：{models}"
        else:
            extra = "，请检查 .env 中的 CODEX_API_BASE_URL 是否正确"

    elif status == 404 and api_msg:
        low = api_msg.lower()
        if "model" in low or "not found" in low:
            extra = "，请检查 .env 中的 CODEX_MODEL 名称是否正确"
        else:
            extra = "，请检查 .env 中的 CODEX_API_BASE_URL 是否正确"

    return base + extra if extra else base


ask_claude = ask_codex
ask_claude_sync = ask_codex_sync
