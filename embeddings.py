"""文本向量化：调用 OpenAI 兼容的 `/embeddings` 接口。

单独一个模块，是因为它属于「服务商能力」问题，不属于检索逻辑：
- DeepSeek 官方**没有** embedding 接口，只有对话接口；
- 硅基流动、阿里百炼、本地 Ollama 都有，而且都是 OpenAI 兼容格式；
- 所以向量服务和对话服务可以是**两套不同的 key 和地址**。

配置三项，都从环境变量读：

| 变量 | 默认值 | 说明 |
| --- | --- | --- |
| `EMBED_BASE` | 硅基流动 | embedding 接口地址 |
| `EMBED_API_KEY` | 回退到 `API_KEY` | embedding 的 key |
| `EMBED_MODEL` | `BAAI/bge-m3` | 向量模型 |

任何一项没配好，`Embedder()` 会抛 `EmbeddingError`，上层据此退回关键词检索——
宁可退化，也不能让应用崩掉。
"""

from __future__ import annotations

import os
from typing import Callable, Sequence

DEFAULT_BASE = "https://api.siliconflow.cn/v1"
DEFAULT_MODEL = "BAAI/bge-m3"


class EmbeddingError(Exception):
    """向量化失败。异常信息可以直接展示给用户。"""


def get_config() -> dict[str, str]:
    return {
        "base_url": (os.getenv("EMBED_BASE") or DEFAULT_BASE).rstrip("/"),
        "api_key": (os.getenv("EMBED_API_KEY") or os.getenv("API_KEY") or "").strip(),
        "model": (os.getenv("EMBED_MODEL") or DEFAULT_MODEL).strip(),
    }


def available() -> bool:
    """当前环境是否具备向量化条件。

    额外挡一种常见误配：只配了 DeepSeek 的对话 key 却没配 `EMBED_API_KEY`，
    这时地址是默认值、key 是对话 key，调用必然 401，不如提前判定为不可用。
    """
    cfg = get_config()
    if not cfg["api_key"]:
        return False
    explicit_key = bool(os.getenv("EMBED_API_KEY"))
    if not explicit_key and "deepseek" in (os.getenv("API_BASE") or "").lower():
        return False
    return True


class Embedder:
    """批量把文本转成向量。"""

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        model: str | None = None,
    ) -> None:
        cfg = get_config()
        self.api_key = (api_key or cfg["api_key"]).strip()
        self.base_url = (base_url or cfg["base_url"]).rstrip("/")
        self.model = model or cfg["model"]
        if not self.api_key:
            raise EmbeddingError(
                "没有配置 embedding 的 key。DeepSeek 不提供 embedding 接口，"
                "请在 .env 里补上 EMBED_API_KEY（硅基流动或阿里百炼都可以）。"
            )
        self._client = None

    def _get_client(self):
        if self._client is None:
            try:
                from openai import OpenAI
            except ImportError as exc:  # pragma: no cover
                raise EmbeddingError("缺少 openai 依赖，先 pip install -r requirements.txt") from exc
            self._client = OpenAI(api_key=self.api_key, base_url=self.base_url)
        return self._client

    def embed(
        self,
        texts: Sequence[str],
        batch_size: int = 32,
        on_progress: Callable[[int, int], None] | None = None,
    ) -> list[list[float]]:
        """批量向量化。分批发请求，避免单次请求过大被拒。"""
        if not texts:
            return []

        client = self._get_client()
        vectors: list[list[float]] = []
        total = len(texts)

        for start in range(0, total, batch_size):
            batch = list(texts[start : start + batch_size])
            try:
                response = client.embeddings.create(
                    model=self.model,
                    input=batch,
                    encoding_format="float",
                )
            except Exception as exc:  # 统一翻译成一句人话
                raise EmbeddingError(self._explain(exc)) from exc

            vectors.extend([list(item.embedding) for item in response.data])
            if on_progress:
                on_progress(min(start + batch_size, total), total)

        return vectors

    def embed_query(self, text: str) -> list[float]:
        vectors = self.embed([text], batch_size=1)
        if not vectors:
            raise EmbeddingError("向量服务没有返回结果")
        return vectors[0]

    @staticmethod
    def _explain(exc: BaseException) -> str:
        status = getattr(exc, "status_code", None)
        name = type(exc).__name__
        if status == 401 or name == "AuthenticationError":
            return "embedding 的 key 无效。EMBED_API_KEY 要填能调向量模型的 key，DeepSeek 的 key 不行。"
        if status == 402:
            return "embedding 账户余额不足。"
        if status == 429 or name == "RateLimitError":
            return "embedding 请求太频繁，稍等再试。"
        if name in {"APIConnectionError", "APITimeoutError"}:
            return "连不上 embedding 服务，检查网络和 EMBED_BASE。"
        if status == 404:
            return f"该服务没有这个向量模型（EMBED_MODEL={os.getenv('EMBED_MODEL', DEFAULT_MODEL)}）。"
        return f"向量化失败：{name}: {exc}"
