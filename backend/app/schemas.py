"""API 数据模型与统一返回结构。"""
from __future__ import annotations

from typing import Generic, List, Optional, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


# ---- 统一返回包装（M7：成功/失败/错误码标准化）----
class ApiError(BaseModel):
    code: str
    message: str


class ApiResponse(BaseModel, Generic[T]):
    ok: bool = True
    data: Optional[T] = None
    error: Optional[ApiError] = None

    @classmethod
    def success(cls, data: T) -> "ApiResponse[T]":
        return cls(ok=True, data=data)

    @classmethod
    def fail(cls, code: str, message: str) -> "ApiResponse[T]":
        return cls(ok=False, error=ApiError(code=code, message=message))


# ---- 文档 ----
class DocumentCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    content: str = Field(..., min_length=1)
    source: Optional[str] = None


class DocumentUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=200)
    content: Optional[str] = Field(None, min_length=1)
    source: Optional[str] = None


class DocumentOut(BaseModel):
    id: int
    title: str
    content: str
    source: Optional[str] = None
    chunk_count: int = 0
    created_at: str
    updated_at: str


class DocumentBrief(BaseModel):
    id: int
    title: str
    source: Optional[str] = None
    chunk_count: int = 0
    preview: str = ""
    created_at: str
    updated_at: str


class PageData(BaseModel, Generic[T]):
    items: List[T]
    total: int
    page: int
    page_size: int


# ---- 检索 ----
class SearchHit(BaseModel):
    chunk_id: int
    document_id: int
    title: str
    text: str
    score: float  # 排序依据：未重排=向量相似度，重排后=重排分
    vector_score: float  # 向量召回相似度（始终保留，便于对比）
    rerank_score: Optional[float] = None  # 重排分（仅在开启重排时有）


class SearchResult(BaseModel):
    query: str
    hits: List[SearchHit]
    backend: str  # 当前向量后端，便于演示时说明是否降级
    reranked: bool = False  # 本次结果是否经过重排
    rerank_backend: str = "off"  # off | local | api
