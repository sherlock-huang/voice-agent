---
name: voice-input
description: |
  语音输入技能 - 将语音转换为文字输入给 OpenClaw
  流程: 语音 → 录音 → STT转写 → LLM校正 → 执行
  特性: 自我进化 - 通过用户纠错逐步提高准确率
  激活场景: 用户通过语音与 OpenClaw 交互时使用
---

# Voice Input Skill - 语音输入技能

让 OpenClaw 支持语音输入，实现"语音 → 转写 → 校正 → 执行"的完整交互流程。

## 核心特性

| 特性 | 说明 |
|------|------|
| **faster-whisper** | 本地 STT，默认 **Medium 模型** |
| **MiniMax LLM** | token_plan 校正 |
| **自我进化** | 通过用户纠错学习术语，逐步提高准确率 |

## 安装

```bash
cd voice-agent
pip install sounddevice numpy scipy openai av
```

## 配置 (.env)

```bash
# STT 提供者: fasterwhisper / vosk
VOICE_STT_PROVIDER=fasterwhisper

# Faster-Whisper 模型: tiny / base / small / medium / large
# 推荐 medium，转写质量好
FASTER_WHISPER_MODEL=medium

# MiniMax LLM 校正
MINIMAX_API_KEY=your-key
LLM_BASE_URL=https://api.minimaxi.com/anthropic/v1
LLM_MODEL=MiniMax-M2.7
```

## 使用方法

```bash
# 语音输入
python -m scripts.cli listen --duration 5

# 校正文字
python -m scripts.cli correct "派森怎么定义函数"

# 查看学习统计
python -m scripts.cli stats
```

## 模型对比测试

| 模型 | 35秒语音转写 | 推荐度 |
|------|-------------|--------|
| **tiny** | "那你用Fasper Weasper 专戏我这个语音..." | ⭐⭐ |
| **medium** | "我说的Faster Whisper是你刚才安装好的那一个语音转文字大模型..." | ⭐⭐⭐⭐⭐ |

## 自我进化学习系统

### 工作原理

```
用户纠错 → 记录 → 术语库 → 下次自动替换
```

### Python API

```python
from scripts.corrector import TranscriptCorrector

corrector = TranscriptCorrector()

# 添加自定义术语
corrector.add_term("Aginter", "Agent", source="manual")

# 获取学习统计
stats = corrector.get_learning_stats()

# 自动学习
corrector.auto_learn()
```

## 数据存储

学习数据保存在 `scripts/data/` 目录：
- `glossary.json` - 术语库
- `corrections.json` - 纠错历史
- `context.json` - 上下文
- `stats.json` - 统计

## 架构

```
┌─────────────────────────────────────────────────────────┐
│                    用户说话                             │
└─────────────────────────────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────┐
│                 recorder (录音)                        │
└─────────────────────────────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────┐
│              faster-whisper MEDIUM (STT)                │
└─────────────────────────────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────┐
│              LLM 校正 + 学习模块                         │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  │
│  │ MiniMax LLM │  │  术语库     │  │ 纠错学习    │  │
│  └─────────────┘  └─────────────┘  └─────────────┘  │
└─────────────────────────────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────┐
│                 增强后的文字                             │
└─────────────────────────────────────────────────────────┘
```

## 下一步

- [x] 自我进化学习系统
- [x] Medium 模型默认
- [ ] 全局快捷键
- [ ] OpenClaw Skill 集成
