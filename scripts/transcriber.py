# -*- coding: utf-8 -*-
"""
Voice Agent - 语音转写模块

支持多种 STT 提供者（插件式架构）：
1. vosk      - 离线转写，中文支持较好
2. openai   - OpenAI Whisper API，需要 API Key
3. fasterwhisper - 本地 Whisper，需要修复 DLL 问题

使用方式：
    from transcriber import get_transcriber
    
    # 根据配置自动选择
    transcriber = get_transcriber()
    
    # 指定提供者
    transcriber = get_transcriber("vosk")
    transcriber = get_transcriber("openai")
"""

import os
import io
import wave
import tempfile
import numpy as np
from typing import Optional, Dict, Any, Type

from .config import get_config


class TranscriptionResult:
    """转写结果"""
    
    def __init__(self, text: str, language: str = "zh", confidence: float = 1.0, 
                 segments: list = None, duration: float = 0):
        self.text = text
        self.language = language
        self.confidence = confidence
        self.segments = segments or []
        self.duration = duration
    
    def __repr__(self):
        return f"<TranscriptionResult: {self.text[:50]}...>"
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "text": self.text,
            "language": self.language,
            "confidence": self.confidence,
            "segments": self.segments,
            "duration": self.duration
        }


class BaseTranscriber:
    """转写器基类（插件接口）"""
    
    name: str = "base"
    supports_realtime: bool = False
    
    def transcribe(self, audio: np.ndarray, sr: int = 16000) -> TranscriptionResult:
        """转写音频数据"""
        raise NotImplementedError
    
    def transcribe_file(self, audio_path: str) -> TranscriptionResult:
        """转写音频文件"""
        raise NotImplementedError
    
    def is_available(self) -> bool:
        """检查是否可用"""
        raise NotImplementedError
    
    @classmethod
    def from_config(cls, config: "Config" = None) -> "BaseTranscriber":
        """从配置创建实例"""
        raise NotImplementedError


# ========== Vosk 提供者 ==========

class VoskTranscriber(BaseTranscriber):
    """Vosk 离线转写器"""
    
    name = "vosk"
    supports_realtime = True
    
    def __init__(self, model_path: str = None):
        import vosk
        
        if model_path is None:
            config = get_config()
            model_path = config.get_vosk_model_path()
        
        self.model_path = model_path
        self.model = None
        self._loaded = False
    
    def _ensure_model(self):
        """确保模型已加载"""
        if self._loaded:
            return
        
        import vosk
        
        if not os.path.exists(self.model_path):
            raise FileNotFoundError(
                f"Vosk 模型不存在: {self.model_path}\n"
                "请运行以下命令下载模型:\n"
                "  python -m voice_agent.scripts.cli download"
            )
        
        print(f"[Vosk] 加载模型: {self.model_path}")
        self.model = vosk.Model(str(self.model_path))
        self._loaded = True
    
    def is_available(self) -> bool:
        """检查 Vosk 是否可用"""
        try:
            import vosk
            config = get_config()
            model_path = config.get_vosk_model_path()
            return os.path.exists(model_path)
        except ImportError:
            return False
    
    def transcribe(self, audio: np.ndarray, sr: int = 16000) -> TranscriptionResult:
        """转写音频"""
        self._ensure_model()
        import vosk
        
        # 确保音频是 int16
        if audio.dtype == np.float32:
            audio_int16 = (audio * 32767).astype(np.int16)
        elif audio.dtype == np.float64:
            audio_int16 = (audio * 32767).astype(np.int16)
        else:
            audio_int16 = audio.astype(np.int16)
        
        # 重采样到 16kHz
        if sr != 16000:
            import scipy.signal
            num_samples = int(len(audio) * 16000 / sr)
            audio_int16 = scipy.signal.resample(audio_int16, num_samples)
            sr = 16000
        
        recognizer = vosk.KaldiRecognizer(self.model, sr)
        recognizer.AcceptWaveform(audio_int16.tobytes())
        
        # 对于完整音频，使用 FinalResult
        result = recognizer.FinalResult()
        import json
        result_dict = json.loads(result)
        
        text = result_dict.get("text", "")
        
        return TranscriptionResult(
            text=text,
            language="zh",
            confidence=1.0,
            duration=len(audio_int16) / sr if sr else 0
        )
    
    def transcribe_file(self, audio_path: str) -> TranscriptionResult:
        """转写音频文件"""
        with wave.open(audio_path, 'rb') as wf:
            audio = wf.readframes(wf.getnframes())
            sr = wf.getframerate()
        
        import vosk
        self._ensure_model()
        recognizer = vosk.KaldiRecognizer(self.model, sr)
        recognizer.AcceptWaveform(audio)
        
        # 对于完整音频，使用 FinalResult
        result = recognizer.FinalResult()
        import json
        result_dict = json.loads(result)
        
        return TranscriptionResult(
            text=result_dict.get("text", ""),
            language="zh",
            duration=len(audio) / sr if sr else 0
        )
    
    @classmethod
    def from_config(cls, config: "Config" = None) -> "VoskTranscriber":
        if config is None:
            config = get_config()
        return cls(model_path=config.get_vosk_model_path())


# ========== OpenAI Whisper 提供者 ==========

class OpenAIWhisperTranscriber(BaseTranscriber):
    """OpenAI Whisper API 转写器"""
    
    name = "openai"
    supports_realtime = False
    
    def __init__(self, api_key: str = None, model: str = "whisper-1"):
        from openai import OpenAI
        
        self.api_key = api_key or get_config().OPENAI_API_KEY
        self.model = model
        
        if not self.api_key:
            raise ValueError("需要设置 OPENAI_API_KEY 环境变量")
        
        self.client = OpenAI(api_key=self.api_key)
    
    def _ensure_client(self):
        """确保客户端已初始化"""
        if self.client is None:
            from openai import OpenAI
            self.client = OpenAI(api_key=self.api_key)
    
    def is_available(self) -> bool:
        """检查 API Key 是否配置"""
        return bool(get_config().OPENAI_API_KEY)
    
    def _audio_to_wav_bytes(self, audio: np.ndarray, sr: int) -> bytes:
        """将音频转换为 WAV 格式字节"""
        if audio.dtype == np.float32:
            audio_int16 = (audio * 32767).astype(np.int16)
        elif audio.dtype == np.float64:
            audio_int16 = (audio * 32767).astype(np.int16)
        else:
            audio_int16 = audio.astype(np.int16)
        
        buffer = io.BytesIO()
        with wave.open(buffer, 'wb') as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sr)
            wf.writeframes(audio_int16.tobytes())
        
        return buffer.getvalue()
    
    def transcribe(self, audio: np.ndarray, sr: int = 16000) -> TranscriptionResult:
        """转写音频数据"""
        self._ensure_client()
        wav_bytes = self._audio_to_wav_bytes(audio, sr)
        
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
            f.write(wav_bytes)
            temp_path = f.name
        
        try:
            return self.transcribe_file(temp_path)
        finally:
            os.unlink(temp_path)
    
    def transcribe_file(self, audio_path: str) -> TranscriptionResult:
        """转写音频文件"""
        self._ensure_client()
        
        print(f"[OpenAI Whisper] 转写: {audio_path}")
        
        with open(audio_path, "rb") as audio_file:
            response = self.client.audio.transcriptions.create(
                model=self.model,
                file=audio_file,
                language="zh",
                response_format="text"
            )
        
        text = response.strip() if hasattr(response, 'strip') else str(response)
        
        print(f"[OpenAI Whisper] 转写完成: {text[:50]}...")
        
        return TranscriptionResult(text=text, language="zh", confidence=1.0)
    
    @classmethod
    def from_config(cls, config: "Config" = None) -> "OpenAIWhisperTranscriber":
        if config is None:
            config = get_config()
        return cls(api_key=config.OPENAI_API_KEY, model=config.WHISPER_MODEL)


# ========== Faster-Whisper 提供者 ==========

class FasterWhisperTranscriber(BaseTranscriber):
    """Faster-Whisper 本地转写器"""
    
    name = "fasterwhisper"
    supports_realtime = False
    
    def __init__(self, model_size: str = "medium", device: str = "cpu"):
        self.model_size = model_size
        self.device = device
        self._model = None
    
    def _load_model(self):
        """加载模型"""
        if self._model is not None:
            return
        
        try:
            from faster_whisper import WhisperModel
        except ImportError as e:
            raise RuntimeError(
                "faster-whisper 未安装或 DLL 有问题\n"
                "错误: {}\n"
                "请安装 VC++ Redistributable 或使用其他提供者".format(e)
            )
        
        print(f"[FasterWhisper] 加载模型: {self.model_size}")
        
        self._model = WhisperModel(
            self.model_size,
            device=self.device,
            compute_type="int8" if self.device == "cpu" else "float16"
        )
        print(f"[FasterWhisper] 模型已加载: {self.model_size}")
    
    def is_available(self) -> bool:
        """检查 faster-whisper 是否可用"""
        try:
            import faster_whisper
            return True
        except:
            return False
    
    def transcribe(self, audio: np.ndarray, sr: int = 16000) -> TranscriptionResult:
        """转写音频"""
        self._load_model()
        
        if audio.dtype != np.float32:
            audio = audio.astype(np.float32)
        
        if audio.max() > 1.0 or audio.min() < -1.0:
            audio = audio / max(abs(audio.max()), abs(audio.min()))
        
        if sr != 16000:
            import scipy.signal
            num_samples = int(len(audio) * 16000 / sr)
            audio = scipy.signal.resample(audio, num_samples)
            sr = 16000
        
        print(f"[FasterWhisper] 转写中... 音频长度: {len(audio)/16000:.1f}秒")
        
        segments, info = self._model.transcribe(
            audio,
            language="zh",
            beam_size=5,
            vad_filter=True
        )
        
        full_text = " ".join([seg.text.strip() for seg in segments])
        
        return TranscriptionResult(
            text=full_text,
            language=info.language,
            confidence=info.language_probability,
            duration=len(audio) / sr
        )
    
    def transcribe_file(self, audio_path: str) -> TranscriptionResult:
        """转写音频文件"""
        with wave.open(audio_path, 'rb') as wf:
            channels = wf.getnchannels()
            sample_width = wf.getsampwidth()
            sample_rate = wf.getframerate()
            n_frames = wf.getnframes()
            
            frames = wf.readframes(n_frames)
            
            if sample_width == 2:
                audio = np.frombuffer(frames, dtype=np.int16).astype(np.float32) / 32768.0
            else:
                audio = np.frombuffer(frames, dtype=np.float32)
            
            if channels > 1:
                audio = audio.reshape(-1, channels).mean(axis=1)
        
        return self.transcribe(audio, sample_rate)
    
    @classmethod
    def from_config(cls, config: "Config" = None) -> "FasterWhisperTranscriber":
        if config is None:
            config = get_config()
        return cls(
            model_size=config.FASTER_WHISPER_MODEL,
            device=config.FASTER_WHISPER_DEVICE
        )


# ========== 提供者注册表 ==========

class STTProviderRegistry:
    """STT 提供者注册表"""
    _providers: Dict[str, Type[BaseTranscriber]] = {}
    
    @classmethod
    def register(cls, name: str, provider_class: Type[BaseTranscriber]):
        """注册提供者"""
        cls._providers[name] = provider_class
        provider_class.name = name
        return provider_class
    
    @classmethod
    def get(cls, name: str) -> Optional[Type[BaseTranscriber]]:
        return cls._providers.get(name)
    
    @classmethod
    def list(cls) -> list:
        return list(cls._providers.keys())


# 注册提供者
STTProviderRegistry.register("vosk", VoskTranscriber)
STTProviderRegistry.register("openai", OpenAIWhisperTranscriber)
STTProviderRegistry.register("fasterwhisper", FasterWhisperTranscriber)


# ========== 提供者工厂函数 ==========

def get_transcriber(provider: str = None, **kwargs) -> BaseTranscriber:
    """
    获取转写器实例
    
    Args:
        provider: 提供者名称 (vosk/openai/fasterwhisper/auto)
        **kwargs: 传递给提供者的额外参数
    
    Returns:
        BaseTranscriber 实例
    """
    config = get_config()
    
    if provider is None or provider == "auto":
        provider = config.STT_PROVIDER
    
    if provider == "auto":
        # 自动选择：按优先级尝试
        for p in ["openai", "fasterwhisper", "vosk"]:
            if p in STTProviderRegistry._providers:
                try:
                    transcriber_class = STTProviderRegistry._providers[p]
                    instance = transcriber_class.from_config(config)
                    if instance.is_available():
                        print(f"[Transcriber] 自动选择提供者: {p}")
                        return instance
                except Exception as e:
                    print(f"[Transcriber] {p} 不可用: {e}")
        
        raise RuntimeError("没有可用的 STT 提供者")
    
    if provider not in STTProviderRegistry._providers:
        raise ValueError(
            f"未知的 STT 提供者: {provider}\n"
            f"可用提供者: {STTProviderRegistry.list()}"
        )
    
    transcriber_class = STTProviderRegistry._providers[provider]
    return transcriber_class.from_config(config)


def list_providers() -> Dict[str, bool]:
    """列出所有提供者及其可用状态"""
    result = {}
    config = get_config()
    
    for name in STTProviderRegistry.list():
        try:
            cls = STTProviderRegistry._providers[name]
            instance = cls.from_config(config)
            result[name] = instance.is_available()
        except:
            result[name] = False
    
    return result


# ========== 模型下载工具 ==========

def download_vosk_model(model_name: str = None, target_dir: str = None):
    """下载 Vosk 模型"""
    import zipfile
    import urllib.request
    
    if model_name is None:
        model_name = get_config().VOSK_MODEL_NAME
    
    if target_dir is None:
        target_dir = get_config().get_model_dir()
    
    # 确保目录存在
    os.makedirs(target_dir, exist_ok=True)
    
    # 模型 URL
    base_url = "https://alphacephei.com/vosk/models"
    zip_name = f"{model_name}.zip"
    zip_path = os.path.join(target_dir, zip_name)
    extract_dir = os.path.join(target_dir, model_name)
    
    if os.path.exists(extract_dir):
        print(f"[Download] 模型已存在: {extract_dir}")
        return extract_dir
    
    url = f"{base_url}/{zip_name}"
    
    print(f"[Download] 下载模型: {url}")
    print(f"[Download] 保存到: {zip_path}")
    
    # 下载
    urllib.request.urlretrieve(url, zip_path)
    
    # 解压
    print(f"[Download] 解压中...")
    with zipfile.ZipFile(zip_path, 'r') as zip_ref:
        zip_ref.extractall(target_dir)
    
    # 删除 zip 文件
    os.unlink(zip_path)
    
    print(f"[Download] 模型已保存到: {extract_dir}")
    return extract_dir


if __name__ == "__main__":
    print("STT 提供者状态:")
    for name, available in list_providers().items():
        status = "OK" if available else "不可用"
        print(f"  {name}: {status}")
