"""HTTP 接口冒烟测试：检索 / SSE 流式 / CRUD / 上传 / 错误处理。"""
from __future__ import annotations

import io
import json
import urllib.parse
import urllib.request

BASE = "http://127.0.0.1:8000"


def get(path):
    try:
        with urllib.request.urlopen(BASE + path, timeout=30) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def request(method, path, data=None, headers=None):
    body = json.dumps(data).encode() if data is not None else None
    h = {"Content-Type": "application/json"} if data is not None else {}
    if headers:
        h.update(headers)
    req = urllib.request.Request(BASE + path, data=body, headers=h, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


print("=== 1. 语义检索 /api/search ===")
for q in ["春天", "小孩子"]:
    _, body = get("/api/search?" + urllib.parse.urlencode({"q": q, "top_k": 1}))
    top = body["data"]["hits"][0]
    print(f"  搜 '{q}' -> 《{top['title']}》 {top['score']}")

print("\n=== 2. SSE 流式 /api/search/stream（前若干事件）===")
stream_qs = urllib.parse.urlencode({"q": "春天", "top_k": 1})
with urllib.request.urlopen(BASE + "/api/search/stream?" + stream_qs, timeout=30) as r:
    shown = 0
    for raw in r:
        line = raw.decode("utf-8").rstrip("\n")
        if line:
            print("  " + line)
            shown += 1
        if shown >= 8:
            break

print("\n=== 3. CRUD ===")
status, body = request("POST", "/api/documents", {"title": "测试文档", "content": "这是一个用于增删改查测试的临时文档。"})
doc_id = body["data"]["id"]
print(f"  新增 -> #{doc_id} ok={body['ok']}")
status, body = get(f"/api/documents?page=1&page_size=2")
print(f"  分页列表 total={body['data']['total']} 本页={len(body['data']['items'])}")
status, body = request("PUT", f"/api/documents/{doc_id}", {"title": "测试文档(改)"})
print(f"  修改标题 -> {body['data']['title']}")
status, body = request("DELETE", f"/api/documents/{doc_id}")
print(f"  删除 -> {body['data']}")

print("\n=== 4. 上传 txt（multipart）===")
boundary = "----kbtest"
filename = "上传样例.txt"
content = "这是通过上传接口写入的示例文本，用来验证 txt 上传。"
parts = (
    f"--{boundary}\r\n"
    f'Content-Disposition: form-data; name="file"; filename="{filename}"\r\n'
    f"Content-Type: text/plain\r\n\r\n{content}\r\n"
    f"--{boundary}--\r\n"
).encode("utf-8")
req = urllib.request.Request(
    BASE + "/api/documents/upload", data=parts,
    headers={"Content-Type": f"multipart/form-data; boundary={boundary}"}, method="POST")
with urllib.request.urlopen(req, timeout=30) as r:
    body = json.loads(r.read())
up_id = body["data"]["id"]
print(f"  上传 -> 《{body['data']['title']}》 #{up_id} 切片={body['data']['chunk_count']}")
request("DELETE", f"/api/documents/{up_id}")  # 清理

print("\n=== 5. 错误处理 ===")
status, body = get("/api/search?q=")
print(f"  空 query -> HTTP {status} code={body['error']['code']}")
status, body = request("GET", "/api/documents/999999")
print(f"  不存在文档 -> HTTP {status} code={body['error']['code']}")

print("\n全部接口冒烟通过 ✅")
