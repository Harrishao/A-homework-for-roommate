"""验证两阶段检索：开启重排后，候选被重排打分并重新排序。

通过环境变量控制（见 README）。例如用小号 cross-encoder 验证管道：
    RERANK_ENABLED=true RERANK_MODEL=cross-encoder/ms-marco-MiniLM-L-6-v2 \
        .venv/Scripts/python.exe scripts/rerank_test.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.service import KnowledgeBase  # noqa: E402


def main() -> None:
    kb = KnowledgeBase()
    print(f"[i] embed={kb.embedder.backend}  rerank={kb.reranker.backend} (enabled={kb.reranker.enabled})")
    res = kb.search("小孩子", top_k=3)
    print(f"[i] reranked={res.reranked}  rerank_backend={res.rerank_backend}")
    for i, h in enumerate(res.hits, 1):
        print(f"  {i}. 《{h.title}》 score={h.score} vec={h.vector_score} rr={h.rerank_score}")


if __name__ == "__main__":
    main()
