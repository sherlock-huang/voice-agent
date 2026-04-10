# -*- coding: utf-8 -*-
"""
Voice Agent Learning - Context Enhancer
上下文增强器

基于对话历史和项目上下文，提供转写提示，提高准确率。
"""

from typing import List, Dict, Optional, Set
from collections import Counter
from .models import LearningData


class ContextEnhancer:
    """
    上下文增强器
    
    功能：
    1. 追踪当前对话中的关键术语
    2. 分析用户提到的技术栈
    3. 生成上下文提示用于转写后处理
    """
    
    def __init__(self, data_manager: LearningData = None):
        self.data = data_manager or LearningData()
        self._context = self.data.load_context()
        
        # 默认技术术语列表
        self.default_terms = {
            "Python", "OpenClaw", "FastAPI", "Agent", "Whisper",
            "LLM", "API", "STT", "TTS", "MiniMax", "昆仑",
            "GitHub", "Docker", "MySQL", "Kubernetes", "Linux",
            "JavaScript", "TypeScript", "React", "Vue", "Node",
        }
    
    def add_mentioned_term(self, term: str):
        """
        添加提到的术语
        
        Args:
            term: 术语（如 "Python", "OpenClaw"）
        """
        mentioned = self._context.get("mentioned_terms", [])
        
        # 去重并维护顺序
        if term not in mentioned:
            mentioned.append(term)
            # 限制数量
            if len(mentioned) > 100:
                mentioned = mentioned[-100:]
        
        self._context["mentioned_terms"] = mentioned
        self._context["last_update"] = self._now()
        self.data.save_context(self._context)
    
    def add_mentioned_terms(self, terms: List[str]):
        """批量添加术语"""
        for term in terms:
            self.add_mentioned_term(term)
    
    def extract_terms_from_text(self, text: str) -> Set[str]:
        """
        从文本中提取可能的技术术语
        
        Args:
            text: 输入文本
        
        Returns:
            提取到的术语集合
        """
        found = set()
        text_upper = text.upper()
        
        for term in self.default_terms:
            if term.upper() in text_upper:
                found.add(term)
        
        # 检查用户术语库中的词
        glossary = self._context.get("glossary_terms", {})
        for term in glossary.keys():
            if term.upper() in text_upper:
                found.add(glossary[term])
        
        return found
    
    def get_current_context(self) -> Dict[str, any]:
        """
        获取当前上下文
        
        Returns:
            上下文字典
        """
        return {
            "mentioned_terms": self._context.get("mentioned_terms", [])[-20:],
            "current_topic": self._context.get("current_topic"),
            "project": self._context.get("project"),
            "last_update": self._context.get("last_update"),
        }
    
    def set_topic(self, topic: str):
        """设置当前话题"""
        self._context["current_topic"] = topic
        self._context["last_update"] = self._now()
        self.data.save_context(self._context)
    
    def set_project(self, project: str):
        """设置当前项目"""
        self._context["project"] = project
        self._context["last_update"] = self._now()
        self.data.save_context(self._context)
    
    def generate_hint_text(self, max_terms: int = 10) -> str:
        """
        生成上下文提示文本
        
        Args:
            max_terms: 最大术语数量
        
        Returns:
            提示文本，用于 LLM 校正时提供上下文
        """
        hints = []
        
        # 当前话题
        topic = self._context.get("current_topic")
        if topic:
            hints.append(f"当前话题: {topic}")
        
        # 提到的术语
        terms = self._context.get("mentioned_terms", [])[-max_terms:]
        if terms:
            hints.append(f"相关术语: {', '.join(terms)}")
        
        # 当前项目
        project = self._context.get("project")
        if project:
            hints.append(f"当前项目: {project}")
        
        return "\n".join(hints) if hints else ""
    
    def enhance_correction(self, original: str, corrected: str) -> str:
        """
        基于上下文增强校正结果
        
        Args:
            original: 原始 STT 输出
            corrected: 初步校正结果
        
        Returns:
            增强后的校正结果
        """
        result = corrected
        mentioned = set(self._context.get("mentioned_terms", []))
        
        # 尝试用上下文中的术语替换
        for term in mentioned:
            # 如果术语在 original 中被错误转写，尝试替换
            term_lower = term.lower()
            original_lower = original.lower()
            
            if term_lower in result.lower():
                # 已经正确了，跳过
                continue
            
            # 检查是否有变体拼写
            for mentioned_term in mentioned:
                if mentioned_term.lower() in original_lower:
                    if mentioned_term not in result:
                        result = result.replace(
                            mentioned_term.lower(),
                            mentioned_term,
                            1
                        )
        
        return result
    
    def learn_from_conversation(self, user_message: str, 
                               agent_response: str = None):
        """
        从对话中学习上下文
        
        Args:
            user_message: 用户消息
            agent_response: Agent 回复（可选）
        """
        # 从用户消息中提取术语
        terms = self.extract_terms_from_text(user_message)
        for term in terms:
            self.add_mentioned_term(term)
        
        # 检测项目名称
        project_keywords = ["项目", "project", "系统", "system"]
        for keyword in project_keywords:
            if keyword in user_message:
                # 尝试提取项目名
                # 这是一个简化版本，实际可能需要更复杂的解析
                pass
    
    def reset_context(self):
        """重置上下文"""
        self._context = {
            "mentioned_terms": [],
            "current_topic": None,
            "project": None,
        }
        self.data.save_context(self._context)
    
    def _now(self) -> str:
        """获取当前时间戳"""
        from datetime import datetime
        return datetime.now().isoformat()


# 常用技术术语表
TECHNICAL_TERMS = {
    # 编程语言
    "Python", "JavaScript", "TypeScript", "Java", "Go", "Rust",
    "C++", "C#", "Ruby", "PHP", "Swift", "Kotlin",
    
    # 框架/库
    "FastAPI", "Django", "Flask", "React", "Vue", "Angular",
    "Node", "Next.js", "Express", "Spring",
    
    # AI/ML
    "LLM", "GPT", "Whisper", "Agent", "LangChain", "RAG",
    "OpenAI", "MiniMax", "Claude", "Gemini",
    
    # DevOps
    "Docker", "Kubernetes", "K8s", "CI/CD", "GitHub",
    "Linux", "Nginx", "Apache",
    
    # 数据库
    "MySQL", "PostgreSQL", "MongoDB", "Redis", "SQLite",
    
    # 其他
    "API", "REST", "GraphQL", "JSON", "XML", "YAML",
    "OpenClaw", "昆仑", "飞书", "钉钉",
}
