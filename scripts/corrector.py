# -*- coding: utf-8 -*-
"""
Voice Agent - 语义校正模块
使用 LLM 校正语音转写中的错误
支持多种 LLM 提供者：MiniMax (token_plan) / OpenAI API

集成学习模块，支持自我进化：
- 术语库
- 纠错学习
- 上下文增强
"""

import os
import json
from typing import Optional, Dict, Any

from .config import get_config

# 尝试导入学习模块
try:
    from .learning import GlossaryManager, CorrectionLearner, ContextEnhancer
    LEARNING_AVAILABLE = True
except ImportError:
    LEARNING_AVAILABLE = False


# 默认校正提示词（简化版，避免触发 thinking）
DEFAULT_CORRECTION_PROMPT = """语音转写校正：直接输出校正后的文字。

规则：
- 同音错字修正（如"派森"→"Python"，"昆虫"→"昆仑"）
- 专业术语还原（如"open claw"→"OpenClaw"，"Fasper"→"Fast"）
- 重要-中文技术语境保留：中文的"建"（create/build）在没有明确英文语境时保持中文，
  不要改成 push/pull/create 等英文。典型场景："建仓库/创建仓库/去建"中的"建"就是中文，不需要改成英文
- 不解释，只输出校正结果

输入：{transcript}

输出："""


class TranscriptCorrector:
    """
    转写校正器
    
    支持 MiniMax (token_plan) 和 OpenAI 兼容 API
    """
    
    def __init__(
        self,
        api_key: str = None,
        base_url: str = None,
        model: str = None,
        enable_learning: bool = True
    ):
        """
        初始化校正器
        
        Args:
            api_key: API 密钥
            base_url: API 地址
            model: 模型名称
            enable_learning: 是否启用学习功能
        """
        config = get_config()
        
        # MiniMax token_plan 配置
        self.api_key = api_key or config.MINIMAX_API_KEY or os.getenv("MINIMAX_API_KEY")
        self.base_url = base_url or config.LLM_BASE_URL or "https://api.minimaxi.com/anthropic/v1"
        self.model = model or config.LLM_MODEL or "MiniMax-M2.7"
        
        self._client = None
        
        # 校正历史
        self._history: list = []
        self._max_history = 5
        
        # 学习模块
        self._enable_learning = enable_learning and LEARNING_AVAILABLE
        if self._enable_learning:
            from .learning.models import LearningData
            from .learning.glossary import GlossaryManager
            from .learning.corrector_learner import CorrectionLearner
            from .learning.context_enhancer import ContextEnhancer
            
            self._data = LearningData()
            self._glossary = GlossaryManager(self._data)
            self._learner = CorrectionLearner(self._data, self._glossary)
            self._context = ContextEnhancer(self._data)
            print("[校正] 学习模块已启用")
        else:
            self._glossary = None
            self._learner = None
            self._context = None
    
    def _get_client(self):
        """获取 API 客户端"""
        if self._client is None:
            import requests
            self._client = requests.Session()
            self._client.headers.update({
                'Authorization': f'Bearer {self.api_key}',
                'Content-Type': 'application/json'
            })
        
        return self._client
    
    def correct(
        self,
        transcript: str,
        prompt: str = None,
        temperature: float = 0.3,
        max_tokens: int = 500
    ) -> str:
        """
        校正转写文字
        
        Args:
            transcript: 原始转写文字
            prompt: 自定义校正提示词
            temperature: 温度参数
            max_tokens: 最大 token 数
        
        Returns:
            校正后的文字
        """
        if not transcript or not transcript.strip():
            return transcript
        
        # 构建消息
        system_prompt = prompt or DEFAULT_CORRECTION_PROMPT
        
        # 构建上下文
        context = ""
        if self._history:
            recent = self._history[-self._max_history:]
            context = "\n\n".join([
                f"之前的对话:\n用户: {h['user']}\n校正: {h['corrected']}"
                for h in recent
            ])
            if context:
                system_prompt = context + "\n\n" + system_prompt
        
        full_prompt = system_prompt.replace("{transcript}", transcript)
        
        print(f"[校正] 原始: {transcript[:50]}...")
        
        try:
            client = self._get_client()
            
            # MiniMax 使用 Anthropic 格式
            # 添加 thinking 参数关闭 extended thinking
            response = client.post(
                f"{self.base_url}/messages",
                json={
                    "model": self.model,
                    "messages": [
                        {"role": "user", "content": full_prompt}
                    ],
                    "max_tokens": max_tokens,
                    "temperature": temperature,
                    "thinking": {
                        "type": "thinking_disabled"
                    }
                },
                timeout=30
            )
            
            if response.status_code != 200:
                print(f"[校正] API 错误: {response.status_code} {response.text}")
                # 尝试降级到简单校正
                return SimpleCorrector.correct(transcript)
            
            data = response.json()
            
            # 处理 MiniMax/Anthropic 格式: content 可能是数组
            content = data.get("content", "")
            if isinstance(content, list):
                # 找到 type="text" 的元素
                text_block = next((c for c in content if c.get("type") == "text"), None)
                corrected = text_block.get("text", "") if text_block else str(content)
            elif isinstance(content, dict):
                # MiniMax thinking 格式: {'thinking': '...', 'type': 'thinking'}
                if content.get("type") == "thinking":
                    # 这是 thinking 内容，需要找到真正的 text
                    # MiniMax 返回格式可能是: [{'type': 'thinking', 'thinking': '...', 'signature': '...'}] 
                    # 或者直接返回 thinking 字符串
                    corrected = ""
                else:
                    corrected = str(content)
            else:
                corrected = content or ""
            
            # 如果 content 是 thinking 格式，尝试解析完整响应
            if not corrected or corrected.startswith("{") or corrected.startswith("["):
                # 检查是否有 thinking 类型的 content
                if isinstance(content, list):
                    for item in content:
                        if item.get("type") == "text":
                            corrected = item.get("text", "")
                            break
            
            corrected = corrected.strip()
            
            # 更新历史
            self._history.append({
                "user": transcript,
                "corrected": corrected
            })
            
            print(f"[校正] 校正后: {corrected[:50]}...")
            
            # 学习：记录纠错
            if LEARNING_AVAILABLE and hasattr(self, '_learner'):
                self._learner.record_correction(transcript, corrected)
            
            return corrected
            
        except Exception as e:
            print(f"[校正] 异常: {e}")
            return SimpleCorrector.correct(transcript)
    
    def correct_with_context(
        self,
        transcript: str,
        context: str,
        **kwargs
    ) -> str:
        """
        带上下文的校正
        
        Args:
            transcript: 原始转写
            context: 额外上下文
            **kwargs: 其他参数
        
        Returns:
            校正后的文字
        """
        enhanced_transcript = f"[背景信息]\n{context}\n\n[用户语音输入]\n{transcript}"
        return self.correct(enhanced_transcript, **kwargs)
    
    def clear_history(self):
        """清除校正历史"""
        self._history = []
    
    # ========== 学习功能 ==========
    
    def add_term(self, original: str, correct: str, source: str = "manual"):
        """
        添加术语到术语库
        
        Args:
            original: 错误拼写
            correct: 正确拼写
            source: 来源
        """
        if self._glossary:
            self._glossary.add_term(original, correct, source=source)
    
    def get_terms(self) -> list:
        """获取所有术语"""
        if self._glossary:
            return self._glossary.get_all_terms()
        return []
    
    def get_learning_stats(self) -> dict:
        """获取学习统计"""
        if not self._learner:
            return {}
        
        return {
            "total_corrections": len(self._learner._corrections),
            "total_terms": len(self._glossary._glossary) if self._glossary else 0,
            "suggestions": self._learner.suggest_terms_from_history(),
        }
    
    def auto_learn(self) -> dict:
        """
        自动学习：从历史纠错中提取术语
        """
        if self._learner:
            return self._learner.auto_learn()
        return {"suggested": 0, "added": 0, "skipped": 0}
    
    def reset_learning(self):
        """重置学习数据"""
        if self._glossary:
            self._glossary.clear_all()
        if self._learner:
            self._learner.clear_history()
    
    def batch_correct(
        self,
        transcripts: list,
        **kwargs
    ) -> list:
        """
        批量校正
        """
        return [self.correct(t, **kwargs) for t in transcripts]


class OpenAICompatCorrector:
    """
    OpenAI 兼容格式的校正器（备用）
    """
    
    def __init__(
        self,
        api_key: str = None,
        base_url: str = None,
        model: str = None
    ):
        config = get_config()
        
        self.api_key = api_key or os.getenv("OPENAI_API_KEY")
        self.base_url = base_url or "https://api.minimax.chat/v1"
        self.model = model or "MiniMax-Text-01"
        
        self._client = None
    
    def _get_client(self):
        if self._client is None:
            import requests
            self._client = requests.Session()
            self._client.headers.update({
                'Authorization': f'Bearer {self.api_key}',
                'Content-Type': 'application/json'
            })
        return self._client
    
    def correct(self, transcript: str, **kwargs) -> str:
        if not transcript or not transcript.strip():
            return transcript
        
        prompt = DEFAULT_CORRECTION_PROMPT.replace("{transcript}", transcript)
        
        try:
            client = self._get_client()
            
            response = client.post(
                f"{self.base_url}/chat/completions",
                json={
                    "model": self.model,
                    "messages": [
                        {"role": "user", "content": prompt}
                    ],
                    "temperature": kwargs.get("temperature", 0.3),
                    "max_tokens": kwargs.get("max_tokens", 500)
                },
                timeout=30
            )
            
            if response.status_code != 200:
                print(f"[校正] API 错误: {response.status_code}")
                return SimpleCorrector.correct(transcript)
            
            data = response.json()
            corrected = data.get("choices", [{}])[0].get("message", {}).get("content", "")
            
            return corrected.strip() if corrected else transcript
            
        except Exception as e:
            print(f"[校正] 异常: {e}")
            return SimpleCorrector.correct(transcript)


class SimpleCorrector:
    """
    简单规则校正器（离线备用）
    """
    
    # 常见转写错误映射
    COMMON_CORRECTIONS = {
        # 同音错字
        "昆仑": "昆仑",
        "昆虫": "昆仑",
        "派森": "Python",
        "派神": "Python",
        "Java": "Java",
        "加瓦": "Java",
        "vue": "Vue",
        "view": "Vue",
        "react": "React",
        "瑞克特": "React",
        "open claw": "OpenClaw",
        "开放爪": "OpenClaw",
        "openclaw": "OpenClaw",
    }
    
    _glossary_cache = None
    
    @classmethod
    def _get_glossary(cls) -> dict:
        """获取用户术语库"""
        if cls._glossary_cache is None:
            if LEARNING_AVAILABLE:
                try:
                    from .learning.models import LearningData
                    from .learning.glossary import GlossaryManager
                    data = LearningData()
                    glossary = GlossaryManager(data)
                    cls._glossary_cache = glossary._glossary
                except:
                    cls._glossary_cache = {}
            else:
                cls._glossary_cache = {}
        return cls._glossary_cache
    
    @classmethod
    def correct(cls, transcript: str) -> str:
        """
        简单规则校正（优先使用用户术语库）
        """
        result = transcript
        
        # 1. 先应用用户术语库
        glossary = cls._get_glossary()
        for original, entry in glossary.items():
            correct = entry.get("correct", original)
            if original in result:
                result = result.replace(original, correct)
        
        # 2. 再应用内置规则
        for wrong, correct in cls.COMMON_CORRECTIONS.items():
            if wrong in result:
                result = result.replace(wrong, correct)
        
        result = " ".join(result.split())
        
        return result


def get_corrector(corrector_type: str = "auto") -> TranscriptCorrector:
    """
    获取校正器实例
    
    Args:
        corrector_type: auto / minimax / openai
    """
    if corrector_type == "minimax":
        return TranscriptCorrector()
    
    if corrector_type == "openai":
        return OpenAICompatCorrector()
    
    # auto 模式：优先 MiniMax
    return TranscriptCorrector()


def test_corrector():
    """测试校正功能"""
    print("=" * 50)
    print("测试 LLM 校正...")
    print("=" * 50)
    
    corrector = TranscriptCorrector()
    
    test_cases = [
        "把昆仑的生日存到记忆",
        "查询一下云端有没有Docker相关的经验",
        "python怎么定义一个函数",
        "open claw今天天气怎么样",
    ]
    
    for text in test_cases:
        corrected = corrector.correct(text)
        print(f"\n原始: {text}")
        print(f"校正: {corrected}")


if __name__ == "__main__":
    test_corrector()
