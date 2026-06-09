"""全局配置，从 .env 读取。"""
from __future__ import annotations

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# backend/ 目录
BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # 服务
    host: str = "127.0.0.1"
    port: int = 8000

    # 数据库（单文件，向量也存这里）
    db_path: str = str(BASE_DIR / "kb.db")

    # 向量化后端：local（本地 sentence-transformers）| api（OpenAI 兼容 /v1/embeddings）
    embed_provider: str = "local"
    embed_model: str = "BAAI/bge-small-zh-v1.5"
    embed_dim: int = 512  # 实际维度以模型/API 探测为准；这里仅作默认与回退
    # 本地模型加载失败时是否降级为哈希向量（保证系统仍可运行）
    embed_allow_fallback: bool = True
    # provider=api 时的服务商配置（OpenAI 兼容）
    embed_api_base: str = "https://api.openai.com/v1"
    embed_api_key: str = ""

    # 重排（reranking）：默认关闭。两阶段检索——先向量召回再交叉编码精排
    rerank_enabled: bool = False
    rerank_provider: str = "local"  # local（CrossEncoder）| api（/v1/rerank）
    rerank_model: str = "BAAI/bge-reranker-v2-m3"
    rerank_api_base: str = "https://api.openai.com/v1"
    rerank_api_key: str = ""
    # 开启重排时，召回数量 = top_k * recall_multiplier（再精排截到 top_k）
    recall_multiplier: int = 4

    # 检索
    default_top_k: int = 5

    # 切分
    chunk_max_chars: int = 220
    chunk_overlap: int = 0

    # 工具调用超时（秒），供 MCP / skill 使用
    search_timeout: float = 30.0


settings = Settings()
