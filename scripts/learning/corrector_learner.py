# -*- coding: utf-8 -*-
"""
Voice Agent Learning - Correction Learner
纠错学习器

通过分析用户的纠错行为，自动学习新的术语和模式。
"""

from typing import List, Dict, Optional, Tuple
from collections import Counter
from .models import LearningData, CorrectionEntry
from .glossary import GlossaryManager


class CorrectionLearner:
    """
    纠错学习器
    
    工作流程：
    1. 记录每次用户纠错 (original → corrected)
    2. 分析纠错模式
    3. 提取潜在术语
    4. 更新术语库
    """
    
    # 纠错模式检测
    PATTERNS = {
        # 音近错误
        "sound_alike": [
            ("派森", "Python"),
            ("昆虫", "昆仑"),
            ("开放爪", "OpenClaw"),
        ],
        # 专业术语
        "technical": [
            ("Aginter", "Agent"),
            ("Fasper", "Fast"),
            ("Weasper", "Whisper"),
        ]
    }
    
    def __init__(self, data_manager: LearningData = None,
                 glossary: GlossaryManager = None):
        self.data = data_manager or LearningData()
        self.glossary = glossary or GlossaryManager(self.data)
        self._corrections = self.data.load_corrections()
    
    def record_correction(self, original: str, corrected: str, 
                         context: str = None) -> bool:
        """
        记录一次用户纠错
        
        Args:
            original: STT 原始输出
            corrected: 用户校正后的内容
            context: 上下文（可选）
        
        Returns:
            是否记录成功
        """
        if not original or not corrected:
            return False
        
        # 跳过太短的纠错
        if len(original) < 2 or len(corrected) < 2:
            return False
        
        # 创建纠错条目
        entry = CorrectionEntry(
            original=original,
            corrected=corrected,
            context=context
        )
        
        self._corrections.append(entry.to_dict())
        
        # 只保留最近 1000 条纠错
        if len(self._corrections) > 1000:
            self._corrections = self._corrections[-1000:]
        
        self.data.save_corrections(self._corrections)
        self.data.increment_stat("total_corrections")
        
        # 尝试学习新术语
        learned = self._try_learn_term(original, corrected)
        
        return True
    
    def _try_learn_term(self, original: str, corrected: str) -> bool:
        """
        尝试从纠错中学习术语
        
        分析逻辑：
        1. 如果 original 有多个可能的中文对应
        2. 如果 corrected 是英文/专业术语
        3. 如果纠错发生在词级别
        """
        # 简单策略：如果 original 和 corrected 长度相近（可能词级别纠错）
        if abs(len(original) - len(corrected)) <= 3:
            # 计算相似度
            similarity = self._calculate_similarity(original, corrected)
            
            if similarity > 0.5:
                # 可能是音近词错误
                self.glossary.learn_from_correction(original, corrected)
                return True
        
        # 策略2：如果 corrected 是已知的专业术语
        known_terms = ["Python", "OpenClaw", "FastAPI", "Agent", "Whisper", 
                      "LLM", "API", "STT", "MiniMax", "昆仑"]
        if corrected in known_terms:
            self.glossary.learn_from_correction(original, corrected)
            return True
        
        return False
    
    def _calculate_similarity(self, s1: str, s2: str) -> float:
        """计算两个字符串的相似度（简单版）"""
        if not s1 or not s2:
            return 0.0
        
        # 计算编辑距离
        longer = s1 if len(s1) >= len(s2) else s2
        shorter = s2 if len(s1) >= len(s2) else s1
        
        longer_len = len(longer)
        if longer_len == 0:
            return 1.0
        
        # 简单相似度：1 - 编辑距离 / 较长字符串长度
        distance = self._levenshtein_distance(longer, shorter)
        return (longer_len - distance) / longer_len
    
    def _levenshtein_distance(self, s1: str, s2: str) -> int:
        """计算编辑距离"""
        if len(s1) < len(s2):
            return self._levenshtein_distance(s2, s1)
        
        if len(s2) == 0:
            return len(s1)
        
        previous_row = range(len(s2) + 1)
        for i, c1 in enumerate(s1):
            current_row = [i + 1]
            for j, c2 in enumerate(s2):
                insertions = previous_row[j + 1] + 1
                deletions = current_row[j] + 1
                substitutions = previous_row[j] + (c1 != c2)
                current_row.append(min(insertions, deletions, substitutions))
            previous_row = current_row
        
        return previous_row[-1]
    
    def analyze_patterns(self) -> Dict[str, List[Dict[str, any]]]:
        """
        分析纠错模式
        
        Returns:
            按模式分类的纠错分析
        """
        patterns = {
            "sound_alike": [],
            "technical": [],
            "unknown": []
        }
        
        for entry_data in self._corrections:
            original = entry_data["original"]
            corrected = entry_data["corrected"]
            
            # 检测是否是已知模式
            found = False
            for pattern_name, pattern_list in self.PATTERNS.items():
                for wrong, right in pattern_list:
                    if wrong in original and right == corrected:
                        patterns[pattern_name].append({
                            "original": original,
                            "corrected": corrected,
                            "pattern": f"{wrong} → {right}"
                        })
                        found = True
                        break
            
            if not found:
                patterns["unknown"].append({
                    "original": original,
                    "corrected": corrected
                })
        
        return patterns
    
    def get_frequent_corrections(self, min_count: int = 2) -> List[Dict]:
        """
        获取高频纠错（可能是新的术语）
        """
        correction_pairs = Counter()
        
        for entry_data in self._corrections:
            pair = f"{entry_data['original']}→{entry_data['corrected']}"
            correction_pairs[pair] += 1
        
        frequent = []
        for pair, count in correction_pairs.most_common(50):
            if count >= min_count:
                original, corrected = pair.split("→")
                frequent.append({
                    "original": original,
                    "corrected": corrected,
                    "count": count
                })
        
        return frequent
    
    def suggest_terms_from_history(self) -> List[Dict]:
        """
        从历史纠错中提取建议术语
        
        Returns:
            建议添加到术语库的条目
        """
        suggestions = []
        seen = set()
        
        # 获取高频纠错
        for entry in self.get_frequent_corrections(min_count=2):
            key = f"{entry['original']}→{entry['corrected']}"
            if key not in seen:
                suggestions.append({
                    "original": entry["original"],
                    "corrected": entry["corrected"],
                    "confidence": min(1.0, entry["count"] / 5),
                    "source": "frequency_analysis"
                })
                seen.add(key)
        
        # 按置信度排序
        suggestions.sort(key=lambda x: x["confidence"], reverse=True)
        return suggestions[:20]
    
    def auto_learn(self) -> Dict[str, int]:
        """
        自动学习：将高置信度建议自动加入术语库
        
        Returns:
            学习统计
        """
        stats = {"suggested": 0, "added": 0, "skipped": 0}
        
        suggestions = self.suggest_terms_from_history()
        stats["suggested"] = len(suggestions)
        
        for suggestion in suggestions:
            # 只自动添加高置信度（>= 0.6）的建议
            if suggestion["confidence"] >= 0.6:
                self.glossary.add_term(
                    original=suggestion["original"],
                    correct=suggestion["corrected"],
                    source="auto",
                    frequency=suggestion["count"]
                )
                stats["added"] += 1
            else:
                stats["skipped"] += 1
        
        return stats
    
    def get_corrections(self, limit: int = 100) -> List[CorrectionEntry]:
        """获取最近的纠错"""
        recent = self._corrections[-limit:] if limit else self._corrections
        return [CorrectionEntry.from_dict(e) for e in recent]
    
    def clear_history(self):
        """清空纠错历史"""
        self._corrections = []
        self.data.save_corrections([])
