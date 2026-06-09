"""检索接口：普通 JSON 检索（M2）+ SSE 流式检索（M3）。"""
from __future__ import annotations

import json
from typing import Optional

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse

from ..deps import get_kb
from ..schemas import ApiResponse, SearchResult
from ..service import KnowledgeBase

router = APIRouter(prefix="/api", tags=["search"])


@router.get("/search", response_model=ApiResponse[SearchResult])
def search(
    q: str = Query(..., description="查询语句"),
    top_k: Optional[int] = Query(None, ge=1, le=50),
    kb: KnowledgeBase = Depends(get_kb),
):
    return ApiResponse.success(kb.search(q, top_k))


@router.get("/search/stream")
def search_stream(
    q: str = Query(..., description="查询语句"),
    top_k: Optional[int] = Query(None, ge=1, le=50),
    kb: KnowledgeBase = Depends(get_kb),
):
    """SSE 流式返回，前端用 EventSource 接收，逐字渲染（M3/M4）。"""

    def event_gen():
        try:
            # 先把命中元信息作为一个事件发出，便于前端展示来源
            result = kb.search(q, top_k)
            meta = {
                "backend": result.backend,
                "hits": [
                    {
                        "chunk_id": h.chunk_id,
                        "document_id": h.document_id,
                        "title": h.title,
                        "score": h.score,
                    }
                    for h in result.hits
                ],
            }
            yield f"event: meta\ndata: {json.dumps(meta, ensure_ascii=False)}\n\n"

            if not result.hits:
                yield f"event: token\ndata: {json.dumps('未找到相关内容。', ensure_ascii=False)}\n\n"
            else:
                import re

                for i, hit in enumerate(result.hits, 1):
                    header = f"【{i}】《{hit.title}》(相关度 {hit.score:.2f})\n"
                    yield f"event: token\ndata: {json.dumps(header, ensure_ascii=False)}\n\n"
                    for piece in re.split(r"(?<=[。！？!?；;\n])", hit.text):
                        if piece.strip():
                            yield f"event: token\ndata: {json.dumps(piece, ensure_ascii=False)}\n\n"
                    yield f"event: token\ndata: {json.dumps(chr(10) + chr(10), ensure_ascii=False)}\n\n"

            yield "event: done\ndata: {}\n\n"
        except Exception as exc:  # noqa: BLE001
            from ..service import KBError

            code = getattr(exc, "code", "internal_error") if isinstance(exc, KBError) else "internal_error"
            payload = {"code": code, "message": str(exc)}
            yield f"event: error\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"

    return StreamingResponse(
        event_gen(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
