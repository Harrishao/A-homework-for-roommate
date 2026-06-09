"""通过 MCP stdio 协议真实调用 mcp_server，验证 agent 可调用（M5 验收）。"""
from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

HERE = Path(__file__).resolve().parent.parent  # backend/
PY = str(HERE / ".venv" / "Scripts" / "python.exe")


async def main() -> None:
    params = StdioServerParameters(
        command=PY,
        args=[str(HERE / "mcp_server.py")],
        # 必须合并完整环境，否则 Windows 下子进程缺 SYSTEMROOT/PATH 无法启动
        env={**os.environ, "PYTHONIOENCODING": "utf-8", "HF_HUB_DISABLE_SYMLINKS_WARNING": "1"},
    )
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()

            tools = await session.list_tools()
            print("已暴露的 MCP 工具：", [t.name for t in tools.tools])

            print("\n--- 调用 kb_search(query='春天') ---")
            r = await session.call_tool("kb_search", {"query": "春天", "top_k": 1})
            print(r.content[0].text)

            print("\n--- 调用 kb_search(query='') 空 query 错误处理 ---")
            r = await session.call_tool("kb_search", {"query": ""})
            print(r.content[0].text)

            print("\n--- 调用 kb_list ---")
            r = await session.call_tool("kb_list", {})
            print(r.content[0].text)


if __name__ == "__main__":
    asyncio.run(main())
