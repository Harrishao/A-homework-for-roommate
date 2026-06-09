"""共享依赖：进程内单例 KnowledgeBase。"""
from __future__ import annotations

from .service import KnowledgeBase

_kb: KnowledgeBase | None = None


def get_kb() -> KnowledgeBase:
    global _kb
    if _kb is None:
        _kb = KnowledgeBase()
    return _kb
