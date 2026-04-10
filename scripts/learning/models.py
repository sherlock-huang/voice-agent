# -*- coding: utf-8 -*-
"""
Voice Agent Learning - Data Models
"""

import json
import os
from pathlib import Path
from typing import Optional, Dict, List, Any
from datetime import datetime


class LearningData:
    """学习数据管理器"""
    
    def __init__(self, data_dir: str = None):
        if data_dir is None:
            # 默认使用 scripts/data 目录
            script_dir = Path(__file__).parent.parent
            data_dir = script_dir / "data"
        
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        
        self.glossary_file = self.data_dir / "glossary.json"
        self.corrections_file = self.data_dir / "corrections.json"
        self.context_file = self.data_dir / "context.json"
        self.stats_file = self.data_dir / "stats.json"
        
        self._init_files()
    
    def _init_files(self):
        """初始化数据文件"""
        for file_path in [self.glossary_file, self.corrections_file, 
                         self.context_file, self.stats_file]:
            if not file_path.exists():
                if file_path == self.stats_file:
                    json.dump({"total_corrections": 0, "total_terms": 0, 
                              "sessions": 0}, open(file_path, 'w', encoding='utf-8'))
                elif file_path == self.corrections_file:
                    json.dump([], open(file_path, 'w', encoding='utf-8'))
                elif file_path == self.context_file:
                    json.dump({"mentioned_terms": [], "current_topic": None}, 
                             open(file_path, 'w', encoding='utf-8'))
                else:
                    json.dump({}, open(file_path, 'w', encoding='utf-8'))
    
    def load_glossary(self) -> Dict[str, Any]:
        """加载术语库"""
        try:
            return json.load(open(self.glossary_file, 'r', encoding='utf-8'))
        except:
            return {}
    
    def save_glossary(self, data: Dict[str, Any]):
        """保存术语库"""
        json.dump(data, open(self.glossary_file, 'w', encoding='utf-8'), 
                  ensure_ascii=False, indent=2)
    
    def load_corrections(self) -> List[Dict[str, Any]]:
        """加载纠错历史"""
        try:
            return json.load(open(self.corrections_file, 'r', encoding='utf-8'))
        except:
            return []
    
    def save_corrections(self, data: List[Dict[str, Any]]):
        """保存纠错历史"""
        json.dump(data, open(self.corrections_file, 'w', encoding='utf-8'),
                  ensure_ascii=False, indent=2)
    
    def load_context(self) -> Dict[str, Any]:
        """加载上下文"""
        try:
            return json.load(open(self.context_file, 'r', encoding='utf-8'))
        except:
            return {"mentioned_terms": [], "current_topic": None}
    
    def save_context(self, data: Dict[str, Any]):
        """保存上下文"""
        json.dump(data, open(self.context_file, 'w', encoding='utf-8'),
                  ensure_ascii=False, indent=2)
    
    def load_stats(self) -> Dict[str, Any]:
        """加载统计"""
        try:
            return json.load(open(self.stats_file, 'r', encoding='utf-8'))
        except:
            return {"total_corrections": 0, "total_terms": 0, "sessions": 0}
    
    def save_stats(self, data: Dict[str, Any]):
        """保存统计"""
        json.dump(data, open(self.stats_file, 'w', encoding='utf-8'),
                  ensure_ascii=False, indent=2)
    
    def increment_stat(self, key: str, value: int = 1):
        """增加统计计数"""
        stats = self.load_stats()
        stats[key] = stats.get(key, 0) + value
        self.save_stats(stats)


class TermEntry:
    """术语条目"""
    
    def __init__(self, term: str, correct: str, source: str = "auto",
                 frequency: int = 1, last_used: float = None):
        self.term = term
        self.correct = correct
        self.source = source  # "auto" / "manual" / "correction"
        self.frequency = frequency
        self.last_used = last_used or datetime.now().timestamp()
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "term": self.term,
            "correct": self.correct,
            "source": self.source,
            "frequency": self.frequency,
            "last_used": self.last_used
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "TermEntry":
        return cls(
            term=data["term"],
            correct=data["correct"],
            source=data.get("source", "auto"),
            frequency=data.get("frequency", 1),
            last_used=data.get("last_used")
        )


class CorrectionEntry:
    """纠错条目"""
    
    def __init__(self, original: str, corrected: str, 
                 context: str = None, timestamp: float = None):
        self.original = original
        self.corrected = corrected
        self.context = context
        self.timestamp = timestamp or datetime.now().timestamp()
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "original": self.original,
            "corrected": self.corrected,
            "context": self.context,
            "timestamp": self.timestamp
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "CorrectionEntry":
        return cls(
            original=data["original"],
            corrected=data["corrected"],
            context=data.get("context"),
            timestamp=data.get("timestamp")
        )
