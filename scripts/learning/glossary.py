# -*- coding: utf-8 -*-
"""
Voice Agent Learning - Glossary Manager
术语库管理器
"""

from typing import Dict, List, Optional, Tuple
from .models import LearningData, TermEntry


class GlossaryManager:
    """
    术语库管理器
    
    功能：
    1. 存储用户自定义术语
    2. 自动从纠错中学习新术语
    3. 提供术语替换
    4. 导出 Whisper 格式的强制词汇
    """
    
    def __init__(self, data_manager: LearningData = None):
        self.data = data_manager or LearningData()
        self._glossary = self.data.load_glossary()
    
    def add_term(self, original: str, correct: str, 
                 source: str = "manual", frequency: int = 1):
        """
        添加术语
        
        Args:
            original: 原始错误拼写
            correct: 正确拼写
            source: 来源 (manual/correction/auto)
            frequency: 使用频率
        """
        entry = TermEntry(
            term=original,
            correct=correct,
            source=source,
            frequency=frequency
        )
        self._glossary[original] = entry.to_dict()
        self.data.save_glossary(self._glossary)
        self.data.increment_stat("total_terms")
        return entry
    
    def get_term(self, original: str) -> Optional[TermEntry]:
        """获取术语"""
        data = self._glossary.get(original)
        if data:
            return TermEntry.from_dict(data)
        return None
    
    def get_correction(self, text: str) -> Tuple[str, bool]:
        """
        对文本应用术语替换
        
        Args:
            text: 输入文本
        
        Returns:
            (corrected_text, was_modified)
        """
        modified = False
        result = text
        
        # 按频率排序，优先替换高频术语
        sorted_terms = sorted(
            self._glossary.items(),
            key=lambda x: x[1].get("frequency", 0),
            reverse=True
        )
        
        for original, entry_data in sorted_terms:
            if original in result and original != entry_data["correct"]:
                result = result.replace(original, entry_data["correct"])
                modified = True
                
                # 更新使用频率
                entry_data["frequency"] += 1
                entry_data["last_used"] = datetime.now().timestamp()
        
        if modified:
            self.data.save_glossary(self._glossary)
        
        return result, modified
    
    def learn_from_correction(self, original: str, corrected: str,
                             min_frequency: int = 2) -> bool:
        """
        从纠错中学习术语
        
        Args:
            original: 原始错误拼写
            corrected: 用户校正后的正确拼写
            min_frequency: 最低学习频率
        
        Returns:
            是否学习成功
        """
        # 如果原文和校正相同，不需要学习
        if original.strip() == corrected.strip():
            return False
        
        # 检查是否已在术语库
        existing = self._glossary.get(original)
        if existing:
            # 如果已有但校正不同，更新并增加频率
            if existing["correct"] != corrected:
                existing["correct"] = corrected
                existing["frequency"] += 1
                existing["source"] = "correction"
            else:
                # 已存在，增加频率
                existing["frequency"] += 1
            self.data.save_glossary(self._glossary)
            return True
        
        # 新术语：添加到待确认队列（这里直接自动学习）
        self.add_term(original, corrected, source="correction", frequency=1)
        return True
    
    def remove_term(self, original: str) -> bool:
        """删除术语"""
        if original in self._glossary:
            del self._glossary[original]
            self.data.save_glossary(self._glossary)
            return True
        return False
    
    def get_all_terms(self) -> List[TermEntry]:
        """获取所有术语"""
        return [TermEntry.from_dict(d) for d in self._glossary.values()]
    
    def get_forced_boost_words(self) -> List[str]:
        """
        获取需要强制提升的词（用于 Whisper 后处理）
        
        Returns:
            术语列表，按频率排序
        """
        sorted_terms = sorted(
            self._glossary.items(),
            key=lambda x: x[1].get("frequency", 0),
            reverse=True
        )
        return [entry["correct"] for _, entry in sorted_terms 
                if entry["frequency"] >= 1]
    
    def export_for_whisper(self) -> Dict[str, float]:
        """
        导出 Whisper 的 word boosts 格式
        
        返回格式：{word: boost_score}
        """
        boosts = {}
        for original, entry in self._glossary.items():
            # boost 分数 = log(frequency + 1) * 10
            boost = min(10.0, (entry["frequency"] ** 0.5) * 2)
            boosts[entry["correct"]] = boost
        return boosts
    
    def clear_all(self):
        """清空术语库（谨慎使用）"""
        self._glossary = {}
        self.data.save_glossary({})


# 导入 datetime 用于时间戳
from datetime import datetime
