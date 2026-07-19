"""TTS客户端 - 通过request文件协议与shimorin_voice_daemon通信"""
import os
from config import TTS_REQUEST, TTS_RESPONSE, TTS_LOCK, TTS_OUT_DIR


def speak(text: str) -> None:
    """发送文本到TTS常驻进程。daemon会自动生成+播放，客户端无需再播放。"""
    if not text or len(text.strip()) < 2:
        return

    try:
        os.makedirs(TTS_OUT_DIR, exist_ok=True)
    except Exception:
        return

    # 清理旧响应
    try:
        os.remove(TTS_RESPONSE)
    except OSError:
        pass

    # 写入请求，daemon 负责生成 + 播放
    try:
        with open(TTS_REQUEST, 'w', encoding='utf-8') as f:
            f.write(text.strip())
    except Exception:
        pass


def is_daemon_running() -> bool:
    return os.path.exists(TTS_OUT_DIR)
