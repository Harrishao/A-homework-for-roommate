"""MCP Server（FastMCP）——把知识库检索能力暴露为 agent 可调用的 tool（M5）。

复用 app.service.KnowledgeBase，与 FastAPI / skill 共用同一套检索核心。
在 Claude Code 等 MCP 客户端注册后即可调用：

    用户："帮我查一下春天相关内容"
    -> agent 调用 kb_search(query="春天")
    -> 返回知识库中最相关的片段

错误处理（任务要求二.5）：空 query、知识库为空、检索失败、调用超时。

运行（stdio）：  backend/.venv/Scripts/python.exe mcp_server.py
"""
from __future__ import annotations

import sys
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from mcp.server.fastmcp import FastMCP  # noqa: E402

from app.config import settings  # noqa: E402
from app.deps import get_kb  # noqa: E402
from app.service import KBError  # noqa: E402

mcp = FastMCP("knowledge-base")
_pool = ThreadPoolExecutor(max_workers=2)


def _run_with_timeout(fn, *args):
    """给检索加超时保护（任务要求：工具调用超时）。"""
    future = _pool.submit(fn, *args)
    try:
        return future.result(timeout=settings.search_timeout)
    except FuturesTimeout:
        raise KBError(f"检索超时（>{settings.search_timeout}s）")


@mcp.tool()
def kb_search(query: str, top_k: int = 5) -> str:
    """在知识库中检索与 query 语义最相关的片段，返回相关结果。

    参数:
        query: 用户的查询语句，例如 "春天" / "小孩子"。
        top_k: 返回的相关片段数量，默认 5。
    """
    if not query or not query.strip():
        return "❌ 错误[empty_query]：query 不能为空。"
    try:
        result = _run_with_timeout(lambda: get_kb().search(query, top_k))
    except KBError as exc:
        return f"❌ 错误[{exc.code}]：{exc.message}"
    except Exception as exc:  # noqa: BLE001
        return f"❌ 错误[internal_error]：{exc}"

    if not result.hits:
        return f"未在知识库中找到与「{query}」相关的内容。"

    lines = [f"在知识库中找到 {len(result.hits)} 条与「{query}」相关的内容（向量后端={result.backend}）：\n"]
    for i, hit in enumerate(result.hits, 1):
        lines.append(f"【{i}】《{hit.title}》 相关度 {hit.score:.3f}\n{hit.text}\n")
    return "\n".join(lines)


@mcp.tool()
def kb_list(page: int = 1, page_size: int = 10) -> str:
    """列出知识库中的文档（带分页）。"""
    page_data = get_kb().list_documents(page, page_size)
    if not page_data.items:
        return "知识库为空。"
    lines = [f"知识库共有 {page_data.total} 篇文档（第 {page_data.page} 页）："]
    for d in page_data.items:
        lines.append(f"- #{d.id} 《{d.title}》（{d.chunk_count} 段）")
    return "\n".join(lines)


@mcp.tool()
def kb_add(title: str, content: str) -> str:
    """向知识库新增一篇文档（会自动切分并向量化入库）。"""
    if not title.strip() or not content.strip():
        return "❌ 错误[empty]：标题与内容均不能为空。"
    try:
        doc = get_kb().add_document(title, content)
    except KBError as exc:
        return f"❌ 错误[{exc.code}]：{exc.message}"
    return f"✅ 已新增《{doc.title}》（#{doc.id}），切分 {doc.chunk_count} 段。"


if __name__ == "__main__":
    mcp.run()
