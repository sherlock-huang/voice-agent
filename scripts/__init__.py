# -*- coding: utf-8 -*-
"""
Voice Agent - 语音交互模块
"""

from .recorder import AudioRecorder
from .transcriber import (
    get_transcriber, 
    list_providers, 
    download_vosk_model,
    TranscriptionResult,
    BaseTranscriber,
    VoskTranscriber,
    OpenAIWhisperTranscriber,
    FasterWhisperTranscriber,
    STTProviderRegistry
)
from .corrector import TranscriptCorrector, SimpleCorrector

__all__ = [
    'AudioRecorder',
    'get_transcriber',
    'list_providers',
    'download_vosk_model',
    'TranscriptionResult',
    'BaseTranscriber',
    'VoskTranscriber',
    'OpenAIWhisperTranscriber',
    'FasterWhisperTranscriber',
    'STTProviderRegistry',
    'TranscriptCorrector',
    'SimpleCorrector',
]
