#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Voice Agent CLI - 命令行入口
"""

import sys
import os

# 添加父目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from scripts.recorder import AudioRecorder
from scripts.transcriber import get_transcriber, list_providers, download_vosk_model
from scripts.corrector import TranscriptCorrector, SimpleCorrector


def voice_to_text(duration: float = None, use_llm: bool = True, 
                  provider: str = None, device_index: int = None):
    """
    语音输入 → 转写 → 校正 → 输出文字
    
    Args:
        duration: 录音时长（秒）
        use_llm: 是否使用 LLM 校正
        provider: STT 提供者
        device_index: 录音设备索引
    """
    print("=" * 50)
    print("Voice Agent - 语音输入模式")
    print("=" * 50)
    
    # 1. 录音
    print("\n[1/4] 准备录音...")
    recorder = AudioRecorder()
    
    if device_index is not None:
        recorder.device_index = device_index
    
    try:
        audio, sr = recorder.record(duration=duration)
    except Exception as e:
        print(f"[错误] 录音失败: {e}")
        return None
    finally:
        recorder.close()
    
    if len(audio) == 0:
        print("[错误] 没有录到音频")
        return None
    
    print(f"[1/4] 录音完成: {len(audio)/sr:.1f}秒")
    
    # 2. 转写
    print("\n[2/4] 转写中...")
    
    try:
        transcriber = get_transcriber(provider)
        result = transcriber.transcribe(audio, sr)
        original_text = result.text
    except FileNotFoundError as e:
        print(f"[错误] {e}")
        print("\n提示: 运行以下命令下载模型:")
        print("  python -m voice_agent.scripts.cli download")
        return None
    except Exception as e:
        print(f"[错误] 转写失败: {e}")
        return None
    
    if not original_text:
        print("[警告] 转写结果为空")
        return None
    
    print(f"[2/4] 转写完成: {original_text}")
    
    # 3. 校正
    print("\n[3/4] 校正中...")
    
    if use_llm:
        try:
            corrector = TranscriptCorrector()
            corrected_text = corrector.correct(original_text)
        except Exception as e:
            print(f"[警告] LLM 校正失败，使用简单校正: {e}")
            corrected_text = SimpleCorrector.correct(original_text)
    else:
        corrected_text = SimpleCorrector.correct(original_text)
    
    # 4. 输出结果
    print("\n" + "=" * 50)
    print("结果:")
    print("=" * 50)
    print(f"[原始转写] {original_text}")
    print(f"[校正后]   {corrected_text}")
    print("=" * 50)
    
    return corrected_text


def correct_text(text: str, use_llm: bool = True):
    """直接校正文字"""
    print(f"[输入] {text}")
    
    if use_llm:
        try:
            corrector = TranscriptCorrector()
            result = corrector.correct(text)
        except Exception as e:
            print(f"[错误] LLM 校正失败: {e}")
            result = SimpleCorrector.correct(text)
    else:
        result = SimpleCorrector.correct(text)
    
    print(f"[校正] {result}")
    return result


def list_devices():
    """列出音频设备"""
    import sounddevice as sd
    
    print("=" * 50)
    print("音频设备:")
    print("=" * 50)
    
    print("\n输入设备 (麦克风):")
    for i, dev in enumerate(sd.query_devices()):
        if dev['max_input_channels'] > 0:
            print(f"  {i}: {dev['name']}")
            print(f"      输入通道: {dev['max_input_channels']}, 采样率: {dev['default_samplerate']}")
    
    print("\n输出设备 (扬声器):")
    for i, dev in enumerate(sd.query_devices()):
        if dev['max_output_channels'] > 0:
            print(f"  {i}: {dev['name']}")


def status():
    """检查状态"""
    print("=" * 50)
    print("Voice Agent 状态检查")
    print("=" * 50)
    
    # 录音设备
    print("\n[录音设备]")
    try:
        import sounddevice as sd
        devices = [d for d in sd.query_devices() if d['max_input_channels'] > 0]
        if devices:
            print(f"  找到 {len(devices)} 个输入设备")
            for dev in devices[:3]:
                print(f"  - {dev['name']}")
        else:
            print("  未找到输入设备")
    except Exception as e:
        print(f"  错误: {e}")
    
    # STT 提供者
    print("\n[STT 提供者]")
    for name, available in list_providers().items():
        status_str = "OK" if available else "需要配置"
        print(f"  {name}: {status_str}")
    
    # 配置
    print("\n[当前配置]")
    from scripts.config import get_config
    config = get_config()
    print(f"  STT_PROVIDER: {config.STT_PROVIDER}")
    print(f"  VOSK_MODEL: {config.VOSK_MODEL_NAME}")
    print(f"  模型目录: {config.get_model_dir()}")
    
    vosk_path = config.get_vosk_model_path()
    if os.path.exists(vosk_path):
        print(f"  Vosk 模型: 已安装")
    else:
        print(f"  Vosk 模型: 未安装 (运行 'python -m voice_agent.scripts.cli download' 下载)")


def test_all():
    """测试所有模块"""
    print("=" * 50)
    print("Voice Agent - 模块测试")
    print("=" * 50)
    
    # 测试录音
    print("\n[1/3] 测试录音模块...")
    try:
        recorder = AudioRecorder()
        print(f"  后端: {recorder.backend}")
        recorder.close()
        print("  [OK] 录音模块正常")
    except Exception as e:
        print(f"  [FAIL] 录音模块失败: {e}")
    
    # 测试 STT 提供者
    print("\n[2/3] 测试 STT 提供者...")
    providers_status = list_providers()
    available = [p for p, ok in providers_status.items() if ok]
    if available:
        print(f"  可用提供者: {', '.join(available)}")
        print("  [OK] STT 可用")
    else:
        print("  [WARN] 没有可用的 STT 提供者")
        print("  提示:")
        print("    1. 设置 OPENAI_API_KEY 使用 OpenAI Whisper API")
        print("    2. 运行 'python -m voice_agent.scripts.cli download' 下载 Vosk 模型")
    
    # 测试简单校正
    print("\n[3/3] 测试简单校正模块...")
    test_cases = [
        ("把昆仑的生日存到记忆", "昆仑"),
        ("python怎么定义函数", "Python"),
        ("open claw今天天气", "OpenClaw"),
    ]
    for original, keyword in test_cases:
        result = SimpleCorrector.correct(original)
        ok = "OK" if keyword.lower() in result.lower() else "FAIL"
        print(f"  [{ok}] '{original}' -> '{result}'")
    
    print("\n" + "=" * 50)
    print("测试完成")
    print("=" * 50)


def main():
    import argparse
    
    parser = argparse.ArgumentParser(description="Voice Agent - 语音交互工具")
    subparsers = parser.add_subparsers(dest="command", help="子命令")
    
    # listen 子命令
    listen_parser = subparsers.add_parser("listen", help="语音输入模式")
    listen_parser.add_argument(
        "--duration", "-d",
        type=float,
        default=None,
        help="录音时长（秒）"
    )
    listen_parser.add_argument(
        "--no-llm",
        action="store_true",
        help="不使用 LLM 校正"
    )
    listen_parser.add_argument(
        "--provider", "-p",
        choices=["auto", "vosk", "openai", "fasterwhisper"],
        default=None,
        help="STT 提供者"
    )
    listen_parser.add_argument(
        "--device", "-i",
        type=int,
        default=None,
        help="录音设备索引"
    )
    
    # correct 子命令
    correct_parser = subparsers.add_parser("correct", help="校正文字")
    correct_parser.add_argument("text", help="要校正的文字")
    correct_parser.add_argument(
        "--no-llm",
        action="store_true",
        help="不使用 LLM 校正"
    )
    
    # test 子命令
    subparsers.add_parser("test", help="测试所有模块")
    
    # status 子命令
    subparsers.add_parser("status", help="检查状态")
    
    # devices 子命令
    subparsers.add_parser("devices", help="列出音频设备")
    
    # download 子命令
    download_parser = subparsers.add_parser("download", help="下载模型")
    download_parser.add_argument(
        "--model", "-m",
        default=None,
        help="模型名称"
    )
    download_parser.add_argument(
        "--dir",
        default=None,
        help="下载目录"
    )
    
    args = parser.parse_args()
    
    if args.command == "listen":
        voice_to_text(
            duration=args.duration,
            use_llm=not args.no_llm,
            provider=args.provider,
            device_index=args.device
        )
    elif args.command == "correct":
        correct_text(args.text, use_llm=not args.no_llm)
    elif args.command == "test":
        test_all()
    elif args.command == "status":
        status()
    elif args.command == "devices":
        list_devices()
    elif args.command == "download":
        print("下载 STT 模型...")
        try:
            path = download_vosk_model(args.model, args.dir)
            print(f"\n模型已下载到: {path}")
        except Exception as e:
            print(f"下载失败: {e}")
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
