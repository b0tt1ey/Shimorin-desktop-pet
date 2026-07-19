# Shimorin 桌宠 - 桌面精灵

基于 PyQt5 的透明桌面精灵，角色为像素风**志摩凛**（出自《摇曳露营》），
支持 8 种情绪/动作状态切换、AI 对话和 TTS 语音。

---

## 快速开始

### 1. 安装依赖

```bash
pip install PyQt5
```

### 2. 配置 API（可选，用于 AI 对话）

编辑项目目录下的 `.env` 文件，填入你的 API Key：

```env
CODEX_API_KEY=sk-你的key
CODEX_API_BASE_URL=https://api.openai.com/v1
CODEX_MODEL=gpt-4o
```

> 使用 DeepSeek 等兼容服务时，修改 `CODEX_API_BASE_URL` 和 `CODEX_MODEL` 即可。

### 3. 启动

```bash
python main.py
```

或者双击 `start.bat`。

桌面右下角会出现像素风志摩凛，呼吸浮动~

---

## 操作

| 操作 | 效果 |
|------|------|
| 左键拖拽 | 移动位置（自动记忆） |
| 单击 | 思考表情 + 卖萌气泡 / 唤醒睡觉的凛 |
| 双击 | 打开聊天框 → AI 对话 → TTS 语音 |
| 右键 | 打开菜单（聊天/发呆/开心/睡觉/跳舞/退出） |
| 滚轮 | 滚动气泡内长文本 |

## 情绪与动作

| 状态 | 精灵图 | 触发方式 | 说明 |
|------|--------|---------|------|
| 发呆 | `daidai.png` | 默认状态 / 右键「发呆」 | 空闲时的默认姿态 |
| 思考 | `siwei.png` | 单击 / AI 回复等待中 | 头顶出现思考点点动画 |
| 开心 | `kaixin.png` | AI 回复后 30% 概率 / 右键「开心」 | 开心表情 + 气泡 |
| 眨眼 | `blink.png` | 自动每 3.5 秒 | 短暂闪现 150ms，不影响当前状态 |
| 不屑 | `scorn.png` | 单击 8% 概率随机触发 | 2 秒后自动恢复 |
| 不开心 | `unhappy.png` | AI 回复出错时 | 4 秒后自动恢复 |
| 睡觉 | `shuijiao.png` | 空闲 60 秒自动入睡 / 右键「睡觉」 | 2 分钟后自动醒，点击可提前唤醒 |
| 跳舞 | `tiaowu.png` | 右键菜单「跳舞」 | 带律动动画，右键「停下」恢复 |

---

## AI 对话

通过 OpenAI 兼容接口调用大模型（支持 DeepSeek、通义千问等）：

```bash
# 编辑 .env 配置文件
CODEX_API_KEY=sk-xxx              # API 密钥
CODEX_API_BASE_URL=https://api.openai.com/v1  # API 地址
CODEX_MODEL=gpt-4o                # 模型名称
```

当前时间会自动通过系统消息传给模型，因此模型能准确回答"今天是几号"等问题。

如果未配置 API Key 或调用出错，桌宠仍可正常拖拽和卖萌，双击聊天时会显示对应错误提示。

---

## TTS 语音（可选）

需要搭配 [cc_voice_daemon](https://github.com/你的仓库) 常驻进程。
不启动的话，说话功能不会崩溃，只是没有声音。

---

## 无黑框启动

Windows 下直接用 `python main.py` 会弹控制台窗口。创建 `.vbs` 静默启动：

```vbscript
CreateObject("WScript.Shell").Run "pythonw main.py", 0, False
```

或创建快捷方式指向 `pythonw.exe`，参数填 `main.py` 的完整路径。

---

## 自定义角色

替换 `sprites/shimorin/` 下的 PNG 文件即可（保持文件名不变）：

| 文件 | 用途 | 文件 | 用途 |
|------|------|------|------|
| `daidai.png` | 发呆待机 | `blink.png` | 眨眼 |
| `siwei.png` | 思考中 | `scorn.png` | 不屑 |
| `kaixin.png` | 开心表情 | `unhappy.png` | 不开心 |
| `shuijiao.png` | 睡觉 | `tiaowu.png` | 跳舞 |

要求：透明背景 PNG，建议 256px 左右高度。

---

## 文件结构

```
├── main.py             # 主程序入口
├── character.py        # 精灵渲染 + 动画状态机（8 状态）
├── ai_client.py        # API 对话客户端（纯 API 模式）
├── tts_client.py       # TTS 请求（写文件协议）
├── config.py           # 窗口配置 + 自动加载 .env
├── .env                # API 配置（密钥、地址、模型）
├── start.bat           # 双击启动器
└── sprites/shimorin/   # 8 张精灵图 + 图标
```
