# -*- coding: utf-8 -*-
"""
Voice Agent - 配置管理
"""

import os
from pathlib import Path
from typing import Optional, Dict, Type


def _load_env_file():
    """从 .env 文件加载环境变量"""
    env_path = Path(__file__).parent.parent / ".env"
    if env_path.exists():
        try:
            content = env_path.read_text(encoding='utf-8')
            for line in content.splitlines():
                line = line.strip()
                if line and not line.startswith('#') and '=' in line:
                    key, value = line.split('=', 1)
                    key = key.strip()
                    value = value.strip()
                    # 只有当环境变量未设置时才从 .env 加载
                    if key not in os.environ:
                        os.environ[key] = value
        except Exception as e:
            print(f"[Config] Warning: Failed to load .env file: {e}")


# 自动加载 .env 文件
_load_env_file()


class Config:
    """语音代理配置"""
    
    # ========== 音频配置 ==========
    SAMPLE_RATE = 16000
    CHANNELS = 1
    CHUNK_SIZE = 1024
    
    # ========== STT 配置 ==========
    # STT 提供者: vosk / openai / fasterwhisper
    STT_PROVIDER = os.getenv("VOICE_STT_PROVIDER", "fasterwhisper")
    
    # Vosk 配置
    VOSK_MODEL_NAME = os.getenv("VOICE_VOSK_MODEL", "vosk-model-cn-kaldi-multicn-0.15")
    
    # OpenAI Whisper 配置
    OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
    WHISPER_MODEL = os.getenv("WHISPER_MODEL", "whisper-1")
    
    # Faster-Whisper 配置
    FASTER_WHISPER_MODEL = os.getenv("FASTER_WHISPER_MODEL", "medium")
    FASTER_WHISPER_DEVICE = os.getenv("FASTER_WHISPER_DEVICE", "cpu")
    
    # ========== LLM 校正配置 (MiniMax token_plan) ==========
    # MiniMax API
    MINIMAX_API_KEY = os.getenv("MINIMAX_API_KEY", "")
    LLM_BASE_URL = os.getenv("LLM_BASE_URL", "https://api.minimaxi.com/anthropic/v1")
    LLM_MODEL = os.getenv("LLM_MODEL", "MiniMax-M2.7")
    # OpenAI API (备用)
    OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
    
    # ========== 快捷键 ==========
    PUSH_TO_TALK_KEY = "space"
    
    # ========== 路径配置 ==========
    @classmethod
    def get_model_dir(cls) -> str:
        """获取模型存储目录"""
        # 优先使用环境变量指定目录
        if os.getenv("VOICE_MODEL_DIR"):
            return os.getenv("VOICE_MODEL_DIR")
        
        # 默认使用项目目录下的 models 文件夹
        script_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        return os.path.join(script_dir, "models")
    
    @classmethod
    def get_vosk_model_path(cls) -> str:
        """获取 Vosk 模型路径"""
        model_dir = cls.get_model_dir()
        model_name = cls.VOSK_MODEL_NAME
        return os.path.join(model_dir, model_name)
    
    @classmethod
    def from_env(cls) -> "Config":
        """从环境变量加载配置"""
        return cls()


def get_config() -> Config:
    """获取配置实例"""
    return Config.from_env()


# ========== STT 提供者注册表 ==========
# 可扩展的 STT 提供者注册表

class STTProviderRegistry:
    """STT 提供者注册表"""
    _providers: Dict[str, type] = {}
    
    @classmethod
    def register(cls, name: str):
        """装饰器：注册 STT 提供者"""
        def decorator(stt_class):
            cls._providers[name] = stt_class
            stt_class.name = name
            return stt_class
        return decorator
    
    @classmethod
    def get(cls, name: str):
        return cls._providers.get(name)
    
    @classmethod
    def list(cls):
        return list(cls._providers.keys())


def register_stt_provider(name: str):
    """装饰器：注册 STT 提供者（兼容写法）"""
    return STTProviderRegistry.register(name)


def get_stt_provider(name: str = None) -> str:
    """获取 STT 提供者名称"""
    if name is None:
        name = get_config().STT_PROVIDER
    return name


def list_stt_providers() -> list:
    """列出所有已注册的 STT 提供者"""
    return STTProviderRegistry.list()


# 为了兼容，导出 _providers
STT_PROVIDERS = STTProviderRegistry._providers
