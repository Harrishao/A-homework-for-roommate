import { useEffect, useRef, useState } from "react";
import {
  DocumentBrief,
  createDocument,
  deleteDocument,
  getDocument,
  listDocuments,
  updateDocument,
  uploadFile,
} from "./api";

const PAGE_SIZE = 5;

interface Hit {
  chunk_id: number;
  document_id: number;
  title: string;
  score: number;
}

export default function App() {
  return (
    <div className="app">
      <header className="header">
        <h1>找义开知识库</h1>
        <span className="sub">向量检索与流式返回，可被 MCP / skill 调用</span>
      </header>
      <div className="columns">
        <ManagePanel />
        <SearchPanel />
      </div>
    </div>
  );
}

/* ---------------- 左侧：知识库管理 ---------------- */
function ManagePanel() {
  const [docs, setDocs] = useState<DocumentBrief[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [title, setTitle] = useState("");
  const [content, setContent] = useState("");
  const [editing, setEditing] = useState<number | null>(null);
  const [msg, setMsg] = useState("");
  const fileRef = useRef<HTMLInputElement>(null);

  const pages = Math.max(1, Math.ceil(total / PAGE_SIZE));

  async function refresh(p = page) {
    try {
      const data = await listDocuments(p, PAGE_SIZE);
      setDocs(data.items);
      setTotal(data.total);
      setPage(data.page);
    } catch (e: any) {
      setMsg("加载失败：" + e.message);
    }
  }

  useEffect(() => {
    refresh(1);
  }, []);

  async function onSubmit() {
    if (!title.trim() || !content.trim()) {
      setMsg("标题和内容不能为空");
      return;
    }
    try {
      if (editing) {
        await updateDocument(editing, { title, content });
        setMsg("已更新");
      } else {
        await createDocument(title, content);
        setMsg("已新增");
      }
      setTitle("");
      setContent("");
      setEditing(null);
      refresh(1);
    } catch (e: any) {
      setMsg("保存失败：" + e.message);
    }
  }

  async function onEdit(id: number) {
    const doc = await getDocument(id);
    setEditing(id);
    setTitle(doc.title);
    setContent(doc.content);
    setMsg(`正在编辑 #${id}`);
  }

  async function onDelete(id: number) {
    if (!confirm(`确认删除文档 #${id}?`)) return;
    await deleteDocument(id);
    if (editing === id) {
      setEditing(null);
      setTitle("");
      setContent("");
    }
    refresh();
  }

  async function onUpload(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    try {
      const doc = await uploadFile(file);
      setMsg(`已上传《${doc.title}》（${doc.chunk_count} 段）`);
      refresh(1);
    } catch (err: any) {
      setMsg("上传失败：" + err.message);
    } finally {
      if (fileRef.current) fileRef.current.value = "";
    }
  }

  return (
    <section className="panel">
      <h2>知识库管理</h2>

      <div className="editor">
        <input
          placeholder="文档标题"
          value={title}
          onChange={(e) => setTitle(e.target.value)}
        />
        <textarea
          placeholder="直接输入文本内容…"
          rows={5}
          value={content}
          onChange={(e) => setContent(e.target.value)}
        />
        <div className="row">
          <button onClick={onSubmit}>{editing ? "保存修改" : "新增文档"}</button>
          {editing && (
            <button
              className="ghost"
              onClick={() => {
                setEditing(null);
                setTitle("");
                setContent("");
                setMsg("");
              }}
            >
              取消编辑
            </button>
          )}
          <label className="upload">
            上传 txt
            <input
              ref={fileRef}
              type="file"
              accept=".txt"
              onChange={onUpload}
              hidden
            />
          </label>
        </div>
        {msg && <div className="msg">{msg}</div>}
      </div>

      <ul className="doclist">
        {docs.map((d) => (
          <li key={d.id}>
            <div className="doc-main">
              <span className="doc-title">《{d.title}》</span>
              <span className="doc-meta">
                #{d.id} · {d.chunk_count} 段
              </span>
              <p className="doc-preview">{d.preview}…</p>
            </div>
            <div className="doc-actions">
              <button className="ghost" onClick={() => onEdit(d.id)}>
                编辑
              </button>
              <button className="ghost danger" onClick={() => onDelete(d.id)}>
                删除
              </button>
            </div>
          </li>
        ))}
        {docs.length === 0 && <li className="empty">知识库为空，先新增或上传一篇吧～</li>}
      </ul>

      <div className="pager">
        <button disabled={page <= 1} onClick={() => refresh(page - 1)}>
          上一页
        </button>
        <span>
          {page} / {pages}（共 {total} 篇）
        </span>
        <button disabled={page >= pages} onClick={() => refresh(page + 1)}>
          下一页
        </button>
      </div>
    </section>
  );
}

/* ---------------- 右侧：搜索 + 流式结果 ---------------- */
function SearchPanel() {
  const [query, setQuery] = useState("");
  const [streaming, setStreaming] = useState(false);
  const [output, setOutput] = useState("");
  const [hits, setHits] = useState<Hit[]>([]);
  const [err, setErr] = useState("");
  const esRef = useRef<EventSource | null>(null);

  function stop() {
    esRef.current?.close();
    esRef.current = null;
    setStreaming(false);
  }

  function onSearch() {
    const q = query.trim();
    if (!q) {
      setErr("query 不能为空");
      return;
    }
    stop();
    setErr("");
    setOutput("");
    setHits([]);
    setStreaming(true);

    const url = `/api/search/stream?q=${encodeURIComponent(q)}&top_k=5`;
    const es = new EventSource(url);
    esRef.current = es;

    es.addEventListener("meta", (e) => {
      try {
        const meta = JSON.parse((e as MessageEvent).data);
        setHits(meta.hits || []);
      } catch {}
    });
    es.addEventListener("token", (e) => {
      const piece = JSON.parse((e as MessageEvent).data);
      setOutput((prev) => prev + piece);
    });
    es.addEventListener("error", (e: any) => {
      // 区分业务错误事件与连接断开
      if (e?.data) {
        try {
          const payload = JSON.parse(e.data);
          setErr(`[${payload.code}] ${payload.message}`);
        } catch {
          setErr("检索出错");
        }
      }
      stop();
    });
    es.addEventListener("done", () => stop());
  }

  return (
    <section className="panel">
      <h2>语义检索（流式）</h2>
      <div className="searchbar">
        <input
          placeholder='试试 “春天” “小孩子” …'
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && onSearch()}
        />
        <button onClick={onSearch} disabled={streaming}>
          {streaming ? "检索中…" : "搜索"}
        </button>
      </div>

      <div className="examples">
        {["春天", "少年闰土", "小孩子"].map((q) => (
          <button key={q} className="chip" onClick={() => setQuery(q)}>
            {q}
          </button>
        ))}
      </div>

      {err && <div className="msg error">{err}</div>}

      {hits.length > 0 && (
        <div className="hits">
          命中来源：
          {hits.map((h, i) => (
            <span key={h.chunk_id} className="hit-chip">
              《{h.title}》 {h.score.toFixed(2)}
            </span>
          ))}
        </div>
      )}

      <pre className="stream">
        {output}
        {streaming && <span className="caret">▍</span>}
      </pre>
    </section>
  );
}
