"""向量化抽象层。

三种后端，由 EMBED_PROVIDER 选择：
- local：本地 sentence-transformers（默认 bge-small-zh-v1.5，中文语义检索强）
- api：  OpenAI 兼容的 /v1/embeddings（OpenAI / 硅基流动 / DashScope 兼容模式等通用）
- hash-fallback：本地模型加载失败且允许降级时的兜底，保证系统仍可运行（M7 健壮性）

换向量库 / 换模型 / 换厂商只改这一层，不影响上层 service。
所有后端的输出都做 L2 归一化，使得 cosine = 1 - L2²/2，与 service 的距离换算一致。
"""
from __future__ import annotations

import hashlib
import logging
import math
from typing import List

import httpx

from .config import settings

logger = logging.getLogger(__name__)


def _l2_normalize(vec: List[float]) -> List[float]:
    norm = math.sqrt(sum(v * v for v in vec))
    if norm == 0:
        return vec
    return [v / norm for v in vec]


class Embedder:
    """统一的向量化入口。"""

    def __init__(self, model_name: str | None = None, dim: int | None = None):
        self.model_name = model_name or settings.embed_model
        self.dim = dim or settings.embed_dim
        self.backend = "none"
        self._model = None
        self._client: httpx.Client | None = None
        self._load()

    def _load(self) -> None:
        if settings.embed_provider == "api":
            self._load_api()
        else:
            self._load_local()

    # ---- 本地模型 ----
    def _load_local(self) -> None:
        try:
            from sentence_transformers import SentenceTransformer

            logger.info("正在加载本地向量模型 %s ...", self.model_name)
            self._model = SentenceTransformer(self.model_name)
            self.dim = self._model.get_sentence_embedding_dimension()
            self.backend = "sentence-transformers"
            logger.info("本地向量模型加载完成，维度=%d", self.dim)
        except Exception as exc:  # noqa: BLE001
            if not settings.embed_allow_fallback:
                raise RuntimeError(f"向量模型加载失败: {exc}") from exc
            logger.warning("本地向量模型加载失败，降级为哈希向量: %s", exc)
            self.backend = "hash-fallback"
            self._model = None

    # ---- API 厂商（OpenAI 兼容）----
    def _load_api(self) -> None:
        if not settings.embed_api_key:
            if not settings.embed_allow_fallback:
                raise RuntimeError("EMBED_PROVIDER=api 但未配置 EMBED_API_KEY")
            logger.warning("未配置 EMBED_API_KEY，降级为哈希向量")
            self.backend = "hash-fallback"
            return
        self._client = httpx.Client(
            base_url=settings.embed_api_base,
            headers={"Authorization": f"Bearer {settings.embed_api_key}"},
            timeout=settings.search_timeout,
        )
        # 探测维度（用模型实际返回为准，避免维度配置错位）
        try:
            probe = self._embed_api(["维度探测"])
            self.dim = len(probe[0])
            self.backend = "api"
            logger.info("已接入向量 API（%s, 模型=%s），维度=%d",
                        settings.embed_api_base, self.model_name, self.dim)
        except Exception as exc:  # noqa: BLE001
            if not settings.embed_allow_fallback:
                raise RuntimeError(f"向量 API 调用失败: {exc}") from exc
            logger.warning("向量 API 调用失败，降级为哈希向量: %s", exc)
            self.backend = "hash-fallback"
            self._client = None

    def _embed_api(self, texts: List[str]) -> List[List[float]]:
        assert self._client is not None
        out: List[List[float]] = []
        # 分批，避免单次请求过大
        for i in range(0, len(texts), 64):
            batch = texts[i : i + 64]
            resp = self._client.post(
                "/embeddings", json={"model": self.model_name, "input": batch}
            )
            resp.raise_for_status()
            data = resp.json()["data"]
            # 按 index 排序，保证与输入顺序一致
            data.sort(key=lambda d: d.get("index", 0))
            out.extend(d["embedding"] for d in data)
        return out

    def is_fallback(self) -> bool:
        return self.backend == "hash-fallback"

    def embed(self, texts: List[str]) -> List[List[float]]:
        if not texts:
            return []
        if self.backend == "api":
            return [_l2_normalize(v) for v in self._embed_api(texts)]
        if self._model is not None:
            vecs = self._model.encode(
                texts, normalize_embeddings=True, convert_to_numpy=True
            )
            return [v.astype(float).tolist() for v in vecs]
        return [self._hash_embed(t) for t in texts]

    def embed_one(self, text: str) -> List[float]:
        return self.embed([text])[0]

    # ---- 降级实现：字符 n-gram 哈希到固定维度，再 L2 归一化 ----
    def _hash_embed(self, text: str) -> List[float]:
        vec = [0.0] * self.dim
        tokens: List[str] = []
        clean = text.strip()
        tokens.extend(list(clean))  # 单字
        tokens.extend(clean[i : i + 2] for i in range(len(clean) - 1))  # bigram
        for tok in tokens:
            h = int(hashlib.md5(tok.encode("utf-8")).hexdigest(), 16)
            idx = h % self.dim
            sign = 1.0 if (h >> 8) & 1 else -1.0
            vec[idx] += sign
        return _l2_normalize(vec)


# 进程内单例：模型只加载一次，FastAPI / MCP 共用
_embedder: Embedder | None = None


def get_embedder() -> Embedder:
    global _embedder
    if _embedder is None:
        _embedder = Embedder()
    return _embedder
