"""SQLite + sqlite-vec 连接与建表。

- documents：原文文档
- chunks：切片（每段单独向量化）
- vec_chunks：sqlite-vec 虚拟表，存切片向量，rowid 对应 chunks.id
"""
from __future__ import annotations

import sqlite3
import struct
from typing import Iterable

import sqlite_vec

from .config import settings


def _connect(db_path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.enable_load_extension(True)
    sqlite_vec.load(conn)
    conn.enable_load_extension(False)
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    return conn


def serialize_f32(vec: Iterable[float]) -> bytes:
    """把 float 列表编码成 sqlite-vec 需要的小端字节串。"""
    values = list(vec)
    return struct.pack(f"{len(values)}f", *values)


def init_db(conn: sqlite3.Connection, dim: int) -> None:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS documents (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            title       TEXT NOT NULL,
            content     TEXT NOT NULL,
            source      TEXT,
            created_at  TEXT NOT NULL DEFAULT (datetime('now','localtime')),
            updated_at  TEXT NOT NULL DEFAULT (datetime('now','localtime'))
        );

        CREATE TABLE IF NOT EXISTS chunks (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            document_id INTEGER NOT NULL,
            seq         INTEGER NOT NULL,
            text        TEXT NOT NULL,
            FOREIGN KEY (document_id) REFERENCES documents(id) ON DELETE CASCADE
        );
        CREATE INDEX IF NOT EXISTS idx_chunks_doc ON chunks(document_id);
        """
    )
    # 向量虚拟表：维度需与模型一致
    conn.execute(
        f"CREATE VIRTUAL TABLE IF NOT EXISTS vec_chunks USING vec0("
        f"chunk_id INTEGER PRIMARY KEY, embedding FLOAT[{dim}])"
    )
    conn.commit()


class Database:
    """对外暴露的数据库句柄（单连接，足够本任务规模）。"""

    def __init__(self, db_path: str | None = None, dim: int | None = None):
        self.db_path = db_path or settings.db_path
        self.dim = dim or settings.embed_dim
        self.conn = _connect(self.db_path)
        init_db(self.conn, self.dim)

    def close(self) -> None:
        self.conn.close()
