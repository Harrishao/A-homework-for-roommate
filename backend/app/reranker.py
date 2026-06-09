"""重排（reranking）抽象层——两阶段检索的第二阶段。

向量召回（双塔，快、可能粗）拿到候选后，用交叉编码器对 (query, 片段) 逐对精排，
把最相关的排到前面。三态由配置控制：
- 关闭（RERANK_ENABLED=false）：直接用向量分，不做重排
- local：本地 CrossEncoder（默认 bge-reranker-v2-m3）
- api：  OpenAI/Jina/Cohere 风格的 /v1/rerank

任何加载/调用失败都优雅降级为"不重排"，绝不影响检索可用性。
"""
from __future__ import annotations

import logging
from typing import List

import httpx

from .config import settings

logger = logging.getLogger(__name__)


class Reranker:
    def __init__(self):
        self.backend = "off"  # off | local | api
        self._model = None
        self._client: httpx.Client | None = None
        if settings.rerank_enabled:
            self._load()

    def _load(self) -> None:
        if settings.rerank_provider == "api":
            self._load_api()
        else:
            self._load_local()

    def _load_local(self) -> None:
        try:
            from sentence_transformers import CrossEncoder

            logger.info("正在加载本地重排模型 %s ...", settings.rerank_model)
            self._model = CrossEncoder(settings.rerank_model)
            self.backend = "local"
            logger.info("本地重排模型加载完成")
        except Exception as exc:  # noqa: BLE001
            logger.warning("重排模型加载失败，本次禁用重排: %s", exc)
            self.backend = "off"

    def _load_api(self) -> None:
        if not settings.rerank_api_key:
            logger.warning("RERANK_PROVIDER=api 但未配置 RERANK_API_KEY，禁用重排")
            self.backend = "off"
            return
        self._client = httpx.Client(
            base_url=settings.rerank_api_base,
            headers={"Authorization": f"Bearer {settings.rerank_api_key}"},
            timeout=settings.search_timeout,
        )
        self.backend = "api"
        logger.info("已接入重排 API（%s, 模型=%s）",
                    settings.rerank_api_base, settings.rerank_model)

    @property
    def enabled(self) -> bool:
        return self.backend in ("local", "api")

    def rerank(self, query: str, docs: List[str]) -> List[float]:
        """返回与 docs 等长、一一对应的相关性分数（越大越相关）。"""
        if not docs or not self.enabled:
            return [0.0] * len(docs)
        try:
            if self.backend == "local":
                scores = self._model.predict([(query, d) for d in docs])
                return [float(s) for s in scores]
            return self._rerank_api(query, docs)
        except Exception as exc:  # noqa: BLE001
            logger.warning("重排调用失败，回退为不重排: %s", exc)
            return [0.0] * len(docs)

    def _rerank_api(self, query: str, docs: List[str]) -> List[float]:
        assert self._client is not None
        resp = self._client.post(
            "/rerank",
            json={"model": settings.rerank_model, "query": query, "documents": docs},
        )
        resp.raise_for_status()
        results = resp.json()["results"]
        scores = [0.0] * len(docs)
        for r in results:
            scores[r["index"]] = float(r["relevance_score"])
        return scores


_reranker: Reranker | None = None


def get_reranker() -> Reranker:
    global _reranker
    if _reranker is None:
        _reranker = Reranker()
    return _reranker
