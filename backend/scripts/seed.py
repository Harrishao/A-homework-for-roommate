"""把 data/ 下的 txt 导入知识库，并做一次检索自测（M2 验收）。

用法（在 backend/ 下）：
    .venv/Scripts/python.exe scripts/seed.py
"""
from __future__ import annotations

import sys
from pathlib import Path

# 允许直接脚本运行时导入 app 包
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.service import KnowledgeBase  # noqa: E402

DATA_DIR = Path(__file__).resolve().parent.parent.parent / "data"


def main() -> None:
    kb = KnowledgeBase()
    print(f"[i] 向量后端 = {kb.embedder.backend}, 维度 = {kb.embedder.dim}")

    # 清空已有同名文档，避免重复导入
    existing = {d.title for d in kb.list_documents(1, 100).items}

    for txt in sorted(DATA_DIR.glob("*.txt")):
        title = txt.stem
        if title in existing:
            print(f"[=] 已存在，跳过：《{title}》")
            continue
        content = txt.read_text(encoding="utf-8")
        doc = kb.add_document(title, content, source=txt.name)
        print(f"[+] 导入《{doc.title}》，切片 {doc.chunk_count} 段")

    print("\n=== 检索自测 ===")
    for q in ["春天", "少年闰土", "小孩子"]:
        res = kb.search(q, top_k=2)
        top = res.hits[0] if res.hits else None
        where = f"《{top.title}》(相关度 {top.score:.3f})" if top else "无结果"
        print(f"搜 '{q}' -> {where}")


if __name__ == "__main__":
    main()
