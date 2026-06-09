"""文本切分：把长文（如《春》《故乡》）按段落/句子切成适合向量化的片段。"""
from __future__ import annotations

import re
from typing import List

from .config import settings

# 中文句末标点 + 换行
_SENT_SPLIT = re.compile(r"(?<=[。！？!?；;\n])")


def _split_sentences(paragraph: str) -> List[str]:
    parts = [s.strip() for s in _SENT_SPLIT.split(paragraph)]
    return [s for s in parts if s]


def chunk_text(
    text: str,
    max_chars: int | None = None,
    overlap: int | None = None,
) -> List[str]:
    """先按空行分段，再按句子聚合到 max_chars 以内。"""
    max_chars = max_chars or settings.chunk_max_chars
    overlap = overlap if overlap is not None else settings.chunk_overlap

    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    chunks: List[str] = []

    for para in paragraphs:
        if len(para) <= max_chars:
            chunks.append(para)
            continue
        # 段落过长：按句子聚合
        buf = ""
        for sent in _split_sentences(para):
            if buf and len(buf) + len(sent) > max_chars:
                chunks.append(buf)
                buf = buf[-overlap:] if overlap else ""
            buf += sent
            # 单句仍超长则硬切
            while len(buf) > max_chars:
                chunks.append(buf[:max_chars])
                buf = buf[max_chars - overlap : ] if overlap else buf[max_chars:]
        if buf.strip():
            chunks.append(buf.strip())

    return chunks or ([text.strip()] if text.strip() else [])
