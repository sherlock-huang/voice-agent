---
name: voice-input
description: |
  语音输入技能 - 将语音转换为文字输入给 OpenClaw
  流程: 语音 → 录音 → STT转写 → LLM校正 → 执行
  激活场景: 用户通过语音与 OpenClaw 交互时使用
---

# Voice Input Skill - 语音输入技能

让 OpenClaw 支持语音输入，实现"语音 → 转写 → 校正 → 执行"的完整交互流程。

## 架构设计

```
┌─────────────────────────────────────────────────────────────────┐
│                        用户电脑 (本地)                           │
│                                                                 │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │  Voice Agent                                           │   │
│  │                                                         │   │
│  │  按住快捷键 ──▶ 录音 ──▶ 转写 ──▶ 校正 ──▶ 发送文字   │   │
│  │                                                         │   │
│  │  ┌─────────────────────────────────────────────────┐   │   │
│  │  │  STT 提供者 (可切换)                            │   │   │
│  │  │  ┌─────────┐  ┌─────────┐  ┌───────────────┐   │   │   │
│  │  │  │  Vosk  │  │ OpenAI │  │ FasterWhisper │   │   │   │
│  │  │  │ (离线)  │  │ Whisper│  │   (本地)      │   │   │   │
│  │  │  └─────────┘  └─────────┘  └───────────────┘   │   │   │
│  │  └─────────────────────────────────────────────────┘   │   │
│  └─────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────┘
                              ↓ 文字
                         ┌─────────────┐
                         │   飞书       │
                         │  OpenClaw   │
                         └─────────────┘
```

## 当前状态

| 组件 | 状态 | 说明 |
|------|------|------|
| 录音模块 | ✅ 可用 | sounddevice 已安装 |
| Vosk STT | ✅ 已安装 | 中文模型已下载 |
| OpenAI Whisper | ⚠️ 需要Key | 需要 OpenAI API Key |
| LLM 校正 | ⚠️ 待调试 | API 端点/权限问题 |

## 安装

```bash
cd voice-agent
pip install sounddevice numpy vosk openai
python -m scripts.cli status
```

## 配置

在 `voice-agent/.env` 文件中配置：

```bash
# STT 提供者
VOICE_STT_PROVIDER=vosk

# Vosk 模型
VOICE_VOSK_MODEL=vosk-model-cn-kaldi-multicn-0.15
VOICE_MODEL_DIR=models

# LLM 校正 (MiniMax)
OPENAI_API_KEY=your-api-key
OPENAI_BASE_URL=https://api.minimax.chat/v1
LLM_MODEL=MiniMax-Text-01
```

## 使用方法

```bash
# 查看状态
python -m scripts.cli status

# 列出音频设备
python -m scripts.cli devices

# 语音输入
python -m scripts.cli listen --duration 5 --device 6

# 校正文字
python -m scripts.cli correct "把昆仑的生日存到记忆"
```

## 添加新的 STT 提供者

```python
from voice_agent.scripts import BaseTranscriber, STTProviderRegistry

class MyTranscriber(BaseTranscriber):
    name = "myprovider"
    
    def is_available(self):
        return True
    
    def transcribe(self, audio, sr):
        # 转写逻辑
        pass
    
    @classmethod
    def from_config(cls, config):
        return cls()

# 注册
STTProviderRegistry.register("myprovider", MyTranscriber)

# 使用
transcriber = get_transcriber("myprovider")
```

## 文件结构

```
voice-agent/
├── SKILL.md
├── .env                    # 配置（填入你的 API Key）
├── models/                 # Vosk 中文模型
│   └── vosk-model-cn-kaldi-multicn-0.15/
├── scripts/
│   ├── config.py           # 配置管理
│   ├── recorder.py         # 音频录制
│   ├── transcriber.py      # STT 转写（插件式）
│   ├── corrector.py        # LLM 校正
│   └── cli.py             # 命令行入口
└── README.md
```

## 下一步

- [ ] 调试 LLM 校正 API
- [ ] 添加全局快捷键
- [ ] OpenClaw Skill 集成
- [ ] 噪声抑制
