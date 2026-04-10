---
name: voice-input
description: |
  语音输入技能 - 将语音转换为文字输入给 OpenClaw
  流程: 语音 → 录音 → STT转写 → LLM校正 → 执行
  激活场景: 用户通过语音与 OpenClaw 交互时使用
---

# Voice Input Skill - 语音输入技能

让 OpenClaw 支持语音输入，实现"语音 → 转写 → 校正 → 执行"的完整交互流程。

## 当前状态

| 组件 | 状态 | 说明 |
|------|------|------|
| faster-whisper | ✅ 可用 | Tiny/Base/Small/Medium 模型已安装 |
| Vosk | ✅ 备用 | 离线中文转写 |
| MiniMax LLM | ✅ 可用 | 校正层正常工作 |
| 本地麦克风 | ⚠️ 待调试 | Windows 音频设置问题 |

## 安装

```bash
cd voice-agent
pip install sounddevice numpy scipy openai av
```

## 配置 (.env)

```bash
# STT 提供者: fasterwhisper / vosk
VOICE_STT_PROVIDER=fasterwhisper
FASTER_WHISPER_MODEL=tiny

# MiniMax LLM 校正
MINIMAX_API_KEY=your-minimax-token-plan-key
LLM_BASE_URL=https://api.minimaxi.com/anthropic/v1
LLM_MODEL=MiniMax-M2.7
```

## 使用方法

```bash
# 语音输入（需麦克风正常）
python -m scripts.cli listen --duration 5

# 测试转写（用飞书语音文件）
python -m scripts.cli test-file audio.ogg

# 校正文字
python -m scripts.cli correct "派森怎么定义函数"
```

## 测试结果

| 输入 | 转写 | 校正 |
|------|------|------|
| "派森怎么定义函数" | Python怎么定义函数 | ✅ 正确 |
| "open claw打开飞书" | OpenClaw打开飞书 | ✅ 正确 |

**飞书语音文件测试：**
- STT: "那你用Fasper Weasper 专戏我这个语音 然后教演一下 发到有门 教演一下"
- LLM推断: "FastAPI 专门处理语音，演示一下，发到群里"

## 架构

```
┌─────────────────────────────────────────────────────┐
│  用户说话 ──▶ 录音(recorder) ──▶ STT转写 ──▶ LLM校正 │
└─────────────────────────────────────────────────────┘
                              │              │
                              ▼              ▼
                    faster-whisper      MiniMax
                    Vosk (备用)         token_plan
```

## 下一步

- [ ] 调试本地麦克风
- [ ] 添加全局快捷键
- [ ] OpenClaw Skill 集成
