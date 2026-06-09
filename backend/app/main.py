"""FastAPI 应用入口。

统一错误处理（M7）：领域异常 KBError 映射为带错误码的标准响应。
"""
from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .api import documents, search
from .deps import get_kb
from .schemas import ApiResponse
from .service import EmptyKBError, EmptyQueryError, KBError, NotFoundError

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("kb")

app = FastAPI(title="知识库 + Agent 调用", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# 错误码 -> HTTP 状态码
_STATUS = {
    EmptyQueryError: 400,
    NotFoundError: 404,
    EmptyKBError: 404,
}


@app.exception_handler(KBError)
async def kb_error_handler(request: Request, exc: KBError):
    status = next((s for cls, s in _STATUS.items() if isinstance(exc, cls)), 400)
    return JSONResponse(
        status_code=status,
        content=ApiResponse.fail(exc.code, exc.message).model_dump(),
    )


@app.exception_handler(RequestValidationError)
async def validation_handler(request: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=422,
        content=ApiResponse.fail("invalid_request", str(exc.errors())).model_dump(),
    )


@app.get("/health")
def health():
    kb = get_kb()
    return ApiResponse.success(
        {
            "status": "ok",
            "embed_backend": kb.embedder.backend,
            "embed_model": kb.embedder.model_name,
            "embed_dim": kb.embedder.dim,
            "rerank_enabled": kb.reranker.enabled,
            "rerank_backend": kb.reranker.backend,
            "documents": kb.count_documents(),
        }
    )


app.include_router(documents.router)
app.include_router(search.router)


@app.on_event("startup")
def _startup():
    # 预热向量模型，避免首次检索时阻塞（M5 风险对策）
    kb = get_kb()
    logger.info("知识库就绪，向量后端=%s，文档数=%d", kb.embedder.backend, kb.count_documents())
