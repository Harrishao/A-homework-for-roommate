// 后端接口封装

export interface ApiResponse<T> {
  ok: boolean;
  data: T | null;
  error: { code: string; message: string } | null;
}

export interface DocumentBrief {
  id: number;
  title: string;
  source?: string | null;
  chunk_count: number;
  preview: string;
  created_at: string;
  updated_at: string;
}

export interface PageData<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}

export interface DocumentOut extends DocumentBrief {
  content: string;
}

async function unwrap<T>(resp: Response): Promise<T> {
  const body: ApiResponse<T> = await resp.json();
  if (!body.ok || body.data === null) {
    throw new Error(body.error?.message || `请求失败 (${resp.status})`);
  }
  return body.data;
}

export async function listDocuments(page: number, pageSize: number) {
  const r = await fetch(`/api/documents?page=${page}&page_size=${pageSize}`);
  return unwrap<PageData<DocumentBrief>>(r);
}

export async function getDocument(id: number) {
  const r = await fetch(`/api/documents/${id}`);
  return unwrap<DocumentOut>(r);
}

export async function createDocument(title: string, content: string) {
  const r = await fetch(`/api/documents`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ title, content }),
  });
  return unwrap<DocumentOut>(r);
}

export async function updateDocument(
  id: number,
  payload: { title?: string; content?: string }
) {
  const r = await fetch(`/api/documents/${id}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return unwrap<DocumentOut>(r);
}

export async function deleteDocument(id: number) {
  const r = await fetch(`/api/documents/${id}`, { method: "DELETE" });
  return unwrap<{ id: number; deleted: boolean }>(r);
}

export async function uploadFile(file: File) {
  const fd = new FormData();
  fd.append("file", file);
  const r = await fetch(`/api/documents/upload`, { method: "POST", body: fd });
  return unwrap<DocumentOut>(r);
}
