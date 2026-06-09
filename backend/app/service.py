"""知识库检索核心。

这是整套系统唯一的检索/管理逻辑，FastAPI、MCP server、skill 全部复用它，
保证"被人用界面调用"和"被 agent 调用"走同一套逻辑。
"""
from __future__ import annotations

import logging
from typing import Iterator, List, Optional

from .chunker import chunk_text
from .config import settings
from .db import Database, serialize_f32
from .embedder import Embedder, get_embedder
from .reranker import get_reranker
from .schemas import (
    DocumentBrief,
    DocumentOut,
    PageData,
    SearchHit,
    SearchResult,
)

logger = logging.getLogger(__name__)


# ---- 领域异常（带错误码，供上层映射）----
class KBError(Exception):
    code = "kb_error"

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


class EmptyQueryError(KBError):
    code = "empty_query"


class NotFoundError(KBError):
    code = "not_found"


class EmptyKBError(KBError):
    code = "empty_kb"


class KnowledgeBase:
    def __init__(self, db: Optional[Database] = None, embedder: Optional[Embedder] = None):
        self.embedder = embedder or get_embedder()
        self.reranker = get_reranker()
        # 数据库维度跟随实际模型维度
        self.db = db or Database(dim=self.embedder.dim)
        self.conn = self.db.conn
        self._check_embed_signature()

    def _check_embed_signature(self) -> None:
        """记录/校验 embedding 签名（模型+维度）。

        换模型/换厂商会改变向量维度，而 sqlite-vec 表维度建表时即固定；
        若与已入库向量不一致，检索会失败。这里在启动时给出明确提示。
        """
        sig = f"{self.embedder.backend}:{self.embedder.model_name}:{self.embedder.dim}"
        self.conn.execute(
            "CREATE TABLE IF NOT EXISTS kv_meta (key TEXT PRIMARY KEY, value TEXT)"
        )
        row = self.conn.execute(
            "SELECT value FROM kv_meta WHERE key='embed_sig'"
        ).fetchone()
        has_vectors = self.conn.execute(
            "SELECT COUNT(*) c FROM chunks"
        ).fetchone()["c"] > 0
        if row is None:
            self.conn.execute(
                "INSERT OR REPLACE INTO kv_meta (key, value) VALUES ('embed_sig', ?)",
                (sig,),
            )
            self.conn.commit()
        elif row["value"] != sig and has_vectors:
            logger.warning(
                "⚠ 向量签名变化（库内=%s → 当前=%s）。已入库向量与新模型维度不一致，"
                "请清空后重建：删除 kb.db 或重新导入。", row["value"], sig
            )

    # ---------- 文档管理 ----------
    def add_document(self, title: str, content: str, source: str | None = None) -> DocumentOut:
        title = (title or "").strip()
        content = (content or "").strip()
        if not title:
            raise KBError("标题不能为空")
        if not content:
            raise KBError("内容不能为空")

        cur = self.conn.execute(
            "INSERT INTO documents (title, content, source) VALUES (?, ?, ?)",
            (title, content, source),
        )
        doc_id = cur.lastrowid
        self._index_chunks(doc_id, content)
        self.conn.commit()
        return self.get_document(doc_id)

    def _index_chunks(self, doc_id: int, content: str) -> None:
        chunks = chunk_text(content)
        if not chunks:
            return
        vectors = self.embedder.embed(chunks)
        for seq, (text, vec) in enumerate(zip(chunks, vectors)):
            cur = self.conn.execute(
                "INSERT INTO chunks (document_id, seq, text) VALUES (?, ?, ?)",
                (doc_id, seq, text),
            )
            chunk_id = cur.lastrowid
            self.conn.execute(
                "INSERT INTO vec_chunks (chunk_id, embedding) VALUES (?, ?)",
                (chunk_id, serialize_f32(vec)),
            )

    def _clear_chunks(self, doc_id: int) -> None:
        rows = self.conn.execute(
            "SELECT id FROM chunks WHERE document_id = ?", (doc_id,)
        ).fetchall()
        for r in rows:
            self.conn.execute("DELETE FROM vec_chunks WHERE chunk_id = ?", (r["id"],))
        self.conn.execute("DELETE FROM chunks WHERE document_id = ?", (doc_id,))

    def get_document(self, doc_id: int) -> DocumentOut:
        row = self.conn.execute(
            "SELECT * FROM documents WHERE id = ?", (doc_id,)
        ).fetchone()
        if row is None:
            raise NotFoundError(f"文档 {doc_id} 不存在")
        count = self.conn.execute(
            "SELECT COUNT(*) c FROM chunks WHERE document_id = ?", (doc_id,)
        ).fetchone()["c"]
        return DocumentOut(
            id=row["id"],
            title=row["title"],
            content=row["content"],
            source=row["source"],
            chunk_count=count,
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def list_documents(self, page: int = 1, page_size: int = 10) -> PageData[DocumentBrief]:
        page = max(1, page)
        page_size = max(1, min(page_size, 100))
        total = self.conn.execute("SELECT COUNT(*) c FROM documents").fetchone()["c"]
        offset = (page - 1) * page_size
        rows = self.conn.execute(
            "SELECT * FROM documents ORDER BY id DESC LIMIT ? OFFSET ?",
            (page_size, offset),
        ).fetchall()
        items: List[DocumentBrief] = []
        for row in rows:
            count = self.conn.execute(
                "SELECT COUNT(*) c FROM chunks WHERE document_id = ?", (row["id"],)
            ).fetchone()["c"]
            items.append(
                DocumentBrief(
                    id=row["id"],
                    title=row["title"],
                    source=row["source"],
                    chunk_count=count,
                    preview=row["content"][:60],
                    created_at=row["created_at"],
                    updated_at=row["updated_at"],
                )
            )
        return PageData(items=items, total=total, page=page, page_size=page_size)

    def update_document(
        self,
        doc_id: int,
        title: str | None = None,
        content: str | None = None,
        source: str | None = None,
    ) -> DocumentOut:
        existing = self.conn.execute(
            "SELECT * FROM documents WHERE id = ?", (doc_id,)
        ).fetchone()
        if existing is None:
            raise NotFoundError(f"文档 {doc_id} 不存在")

        new_title = title.strip() if title is not None else existing["title"]
        new_content = content.strip() if content is not None else existing["content"]
        new_source = source if source is not None else existing["source"]
        if not new_title or not new_content:
            raise KBError("标题与内容不能为空")

        self.conn.execute(
            "UPDATE documents SET title=?, content=?, source=?, "
            "updated_at=datetime('now','localtime') WHERE id=?",
            (new_title, new_content, new_source, doc_id),
        )
        # 内容变化才重新切分+向量化
        if content is not None and new_content != existing["content"]:
            self._clear_chunks(doc_id)
            self._index_chunks(doc_id, new_content)
        self.conn.commit()
        return self.get_document(doc_id)

    def delete_document(self, doc_id: int) -> None:
        existing = self.conn.execute(
            "SELECT id FROM documents WHERE id = ?", (doc_id,)
        ).fetchone()
        if existing is None:
            raise NotFoundError(f"文档 {doc_id} 不存在")
        self._clear_chunks(doc_id)
        self.conn.execute("DELETE FROM documents WHERE id = ?", (doc_id,))
        self.conn.commit()

    def count_documents(self) -> int:
        return self.conn.execute("SELECT COUNT(*) c FROM documents").fetchone()["c"]

    # ---------- 检索 ----------
    def search(self, query: str, top_k: int | None = None) -> SearchResult:
        query = (query or "").strip()
        if not query:
            raise EmptyQueryError("query 不能为空")
        if self.count_documents() == 0:
            raise EmptyKBError("知识库为空，请先上传内容")

        top_k = top_k or settings.default_top_k
        top_k = max(1, min(top_k, 50))

        # 第一阶段：向量召回。开启重排时多召回一些候选，给精排留空间
        rerank_on = self.reranker.enabled
        recall_k = min(top_k * settings.recall_multiplier, 50) if rerank_on else top_k

        qvec = self.embedder.embed_one(query)
        rows = self.conn.execute(
            """
            SELECT v.chunk_id, v.distance, c.document_id, c.text, d.title
            FROM vec_chunks v
            JOIN chunks c ON c.id = v.chunk_id
            JOIN documents d ON d.id = c.document_id
            WHERE v.embedding MATCH ? AND k = ?
            ORDER BY v.distance
            """,
            (serialize_f32(qvec), recall_k),
        ).fetchall()

        hits: List[SearchHit] = []
        for r in rows:
            # 向量已归一化：cos = 1 - L2^2 / 2
            vscore = round(1.0 - (r["distance"] ** 2) / 2.0, 4)
            hits.append(
                SearchHit(
                    chunk_id=r["chunk_id"],
                    document_id=r["document_id"],
                    title=r["title"],
                    text=r["text"],
                    score=vscore,
                    vector_score=vscore,
                )
            )

        # 第二阶段：重排（可选）。对召回候选用交叉编码器精排，再截到 top_k
        reranked = False
        if rerank_on and hits:
            scores = self.reranker.rerank(query, [h.text for h in hits])
            if any(s != 0.0 for s in scores):
                for h, s in zip(hits, scores):
                    h.rerank_score = round(float(s), 4)
                    h.score = h.rerank_score
                hits.sort(key=lambda h: h.rerank_score, reverse=True)
                reranked = True
        hits = hits[:top_k]

        return SearchResult(
            query=query,
            hits=hits,
            backend=self.embedder.backend,
            reranked=reranked,
            rerank_backend=self.reranker.backend,
        )

    def search_stream(self, query: str, top_k: int | None = None) -> Iterator[str]:
        """检索后把结果文字逐句吐出，供 SSE 打字机式渲染。"""
        result = self.search(query, top_k)
        if not result.hits:
            yield "未找到相关内容。"
            return
        for i, hit in enumerate(result.hits, 1):
            yield f"【{i}】《{hit.title}》(相关度 {hit.score:.2f})\n"
            # 逐句吐出片段
            import re as _re

            for piece in _re.split(r"(?<=[。！？!?；;\n])", hit.text):
                if piece.strip():
                    yield piece
            yield "\n\n"
