"""知识库文档 CRUD + 上传（M1）。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile

from ..deps import get_kb
from ..schemas import (
    ApiResponse,
    DocumentBrief,
    DocumentCreate,
    DocumentOut,
    DocumentUpdate,
    PageData,
)
from ..service import KnowledgeBase

router = APIRouter(prefix="/api/documents", tags=["documents"])


@router.get("", response_model=ApiResponse[PageData[DocumentBrief]])
def list_documents(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    kb: KnowledgeBase = Depends(get_kb),
):
    return ApiResponse.success(kb.list_documents(page, page_size))


@router.get("/{doc_id}", response_model=ApiResponse[DocumentOut])
def get_document(doc_id: int, kb: KnowledgeBase = Depends(get_kb)):
    return ApiResponse.success(kb.get_document(doc_id))


@router.post("", response_model=ApiResponse[DocumentOut])
def create_document(payload: DocumentCreate, kb: KnowledgeBase = Depends(get_kb)):
    doc = kb.add_document(payload.title, payload.content, payload.source)
    return ApiResponse.success(doc)


@router.put("/{doc_id}", response_model=ApiResponse[DocumentOut])
def update_document(
    doc_id: int, payload: DocumentUpdate, kb: KnowledgeBase = Depends(get_kb)
):
    doc = kb.update_document(doc_id, payload.title, payload.content, payload.source)
    return ApiResponse.success(doc)


@router.delete("/{doc_id}", response_model=ApiResponse[dict])
def delete_document(doc_id: int, kb: KnowledgeBase = Depends(get_kb)):
    kb.delete_document(doc_id)
    return ApiResponse.success({"id": doc_id, "deleted": True})


@router.post("/upload", response_model=ApiResponse[DocumentOut])
async def upload_document(
    file: UploadFile = File(...),
    title: str | None = Form(None),
    kb: KnowledgeBase = Depends(get_kb),
):
    """上传 .txt 文件入库（M1.2）。title 缺省时用文件名。"""
    raw = await file.read()
    try:
        content = raw.decode("utf-8")
    except UnicodeDecodeError:
        content = raw.decode("gbk", errors="ignore")
    name = title or (file.filename or "未命名").rsplit(".", 1)[0]
    doc = kb.add_document(name, content, source=file.filename)
    return ApiResponse.success(doc)
