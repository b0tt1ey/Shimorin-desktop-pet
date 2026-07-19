"""shimorin桌宠配置"""

import os


# —— 自动加载 .env 文件（同目录下） ——
def _load_dotenv():
    """读取 .env 文件，注入到 os.environ，不依赖 python-dotenv。"""
    dotenv_path = os.path.join(os.path.dirname(__file__), ".env")
    if not os.path.isfile(dotenv_path):
        return
    with open(dotenv_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, val = line.partition("=")
            key, val = key.strip(), val.strip().strip("\"").strip("'")
            if key and val:
                os.environ.setdefault(key, val)


_load_dotenv()


# —— 窗口 ——
WIN_W, WIN_H = 240, 290
WIN_TITLE = "shimorin - 桌宠"
OPACITY = 1.0

# —— 动画 (ms) ——
BREATH_INTERVAL = 50
BLINK_INTERVAL = 4000
TALK_INTERVAL = 200
THINKING_DOT_INTERVAL = 500


TTS_OUT_DIR = os.path.join(os.path.expanduser("~"), "shimorin语音")
TTS_REQUEST = os.path.join(TTS_OUT_DIR, ".tts_request.txt")
TTS_RESPONSE = os.path.join(TTS_OUT_DIR, ".tts_response.txt")
TTS_LOCK = os.path.join(TTS_OUT_DIR, ".tts_lock")

# —— Codex 对话 ——
#
# 需要在环境变量中配置以下任意一组：
#   CODEX_API_KEY=sk-xxx    （推荐）
#   或 OPENAI_API_KEY=sk-xxx
#
# 可选：
#   CODEX_API_BASE_URL=https://api.openai.com/v1
#   CODEX_MODEL=gpt-5-codex
#
# 该模式通过 OpenAI 兼容接口调用大模型，不再尝试 CLI 方式。
CODEX_TIMEOUT = 45  # 秒

# —— 卖萌短句 ——
IDLE_QUOTES = [
    "盯——在看什么呢",
    "嗯？有需要凛帮忙的吗",
    "凛有点困了...",
    "今天也是元气满满的一天！",
    "有什么问题尽管双击问我",
    "凛会一直陪着你的",
    "好想出去露营看星星啊~",
    "加油！凛给你打气",
    "唔……下次露营要不要一起？别笑我啊",
    "手有点冷，借你胳膊靠一小下，就一小会儿",
    "刚煮好热可可，分你一杯暖暖手",
    "别一直盯着我看啦，耳朵都发烫了",
    "篝火暖烘烘的，能挨着你坐一会儿吗？",
    "呜，风有点大，躲一下～",
    "刚煮好热汤，分你一口",
    "陪我看会儿山景好不好？",
    "不要捉弄凛啦",
    "山里的星空，和你一起看才好看"
]