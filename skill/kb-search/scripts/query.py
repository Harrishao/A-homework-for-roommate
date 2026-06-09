"""kb-search skill 的调用脚本：命中后端 /api/search，打印相关结果。

用法：
    python query.py "<查询语句>" [top_k]

环境变量：
    KB_API_BASE  后端地址，默认 http://127.0.0.1:8000
"""
from __future__ import annotations

import os
import sys

import urllib.parse
import urllib.request
import json

API_BASE = os.environ.get("KB_API_BASE", "http://127.0.0.1:8000")
TIMEOUT = float(os.environ.get("KB_TIMEOUT", "30"))


def main(argv: list[str]) -> int:
    if len(argv) < 2 or not argv[1].strip():
        print("❌ 错误[empty_query]：query 不能为空。用法: python query.py \"春天\" [top_k]")
        return 2
    query = argv[1].strip()
    top_k = argv[2] if len(argv) > 2 else "5"

    params = urllib.parse.urlencode({"q": query, "top_k": top_k})
    url = f"{API_BASE}/api/search?{params}"

    try:
        with urllib.request.urlopen(url, timeout=TIMEOUT) as resp:
            body = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        try:
            err = json.loads(e.read().decode("utf-8")).get("error", {})
            print(f"❌ 错误[{err.get('code','http_error')}]：{err.get('message', e)}")
        except Exception:
            print(f"❌ 请求失败：HTTP {e.code}")
        return 1
    except Exception as e:  # 连接失败 / 超时
        print(f"❌ 无法连接后端（{API_BASE}）：{e}\n请先启动后端：uvicorn app.main:app --port 8000")
        return 1

    if not body.get("ok"):
        err = body.get("error", {})
        print(f"❌ 错误[{err.get('code','error')}]：{err.get('message','')}")
        return 1

    data = body["data"]
    hits = data.get("hits", [])
    if not hits:
        print(f"未在知识库中找到与「{query}」相关的内容。")
        return 0

    print(f"在知识库中找到 {len(hits)} 条与「{query}」相关的内容（向量后端={data.get('backend')}）：\n")
    for i, h in enumerate(hits, 1):
        print(f"【{i}】《{h['title']}》 相关度 {h['score']:.3f}")
        print(h["text"])
        print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
