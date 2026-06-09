"""进程内验证 FastMCP 工具：list_tools + call_tool（不走 stdio 子进程）。"""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mcp_server import mcp  # noqa: E402


def _text(result) -> str:
    # 兼容不同 mcp 版本的返回形态
    content = result[0] if isinstance(result, tuple) else result
    parts = []
    for c in content:
        parts.append(getattr(c, "text", str(c)))
    return "\n".join(parts)


async def main() -> None:
    tools = await mcp.list_tools()
    print("已注册 MCP 工具：", [t.name for t in tools])

    print("\n--- call_tool kb_search(query='春天') ---")
    print(_text(await mcp.call_tool("kb_search", {"query": "春天", "top_k": 1})))

    print("\n--- call_tool kb_search(query='') 空 query ---")
    print(_text(await mcp.call_tool("kb_search", {"query": ""})))

    print("\n--- call_tool kb_list ---")
    print(_text(await mcp.call_tool("kb_list", {})))


if __name__ == "__main__":
    asyncio.run(main())
