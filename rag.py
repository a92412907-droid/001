"""检索层：把本地资料切块、建索引、按问题取回最相关的几段。

支持两种检索，自动降级：

- **向量检索 + BM25 混合**（推荐）：先用 embedding 模型算语义相似度，
  再和关键词得分做 RRF 融合。同义词、改写提问也能召回。
- **纯 BM25**（兜底）：只做词面匹配，零外部依赖，一个对话 key 就能跑。

需要向量但没有向量文件、或者向量服务不可用时，自动退回 BM25，界面会提示原因。
**任何情况下都不会因为向量服务挂掉而让应用不可用。**

文件格式（和 `chunks.jsonl` 放在同一目录）：

- `emb.f32` —— 所有向量按 float32 顺序拼接的裸二进制，N×D
- `emb.meta.json` —— 模型名、维度、条数、以及 `chunks.jsonl` 的校验和

用裸二进制而不是 pickle/npy，是为了读的时候不需要 numpy，也不会被执行恶意代码。
"""

from __future__ import annotations

import hashlib
import json
import math
import re
from array import array
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
from operator import mul
from pathlib import Path
from typing import Sequence

# 连续的中日韩字符（含扩展区）
CJK_RE = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff]+")
# 英文单词与数字
WORD_RE = re.compile(r"[a-z0-9]+")

DEFAULT_INDEX = Path("data/kb/chunks.jsonl")
VECTOR_FILE = "emb.f32"
META_FILE = "emb.meta.json"

# 拼接资料时，剩余预算低于这个字数就不再塞新的一段
MIN_USEFUL_CHARS = 60

# RRF 融合常数，60 是原论文的经验值，越大越平滑
RRF_K = 60

# RAG 模式下最多带几条历史消息（两轮对话），再多就只增加成本
MAX_HISTORY = 4


def tokenize(text: str) -> list[str]:
    """把文本切成检索用的词元。

    中文没有空格，最省事又有效的办法是切成**字二元组**：
    「小五芒星」→ 小五 / 五芒 / 芒星。比单字更准，又不用装分词库。
    英文和数字按单词切，统一小写。
    """
    lowered = text.lower()
    tokens = WORD_RE.findall(lowered)
    for run in CJK_RE.findall(lowered):
        if len(run) == 1:
            tokens.append(run)
        else:
            tokens.extend(run[i : i + 2] for i in range(len(run) - 1))
    return tokens


@dataclass(frozen=True)
class Chunk:
    """知识库里的一段文字，带足够的出处信息以便在回答里标注来源。"""

    text: str
    doc_name: str = ""
    title: str = ""
    page: str = ""

    @property
    def source_label(self) -> str:
        label = self.title or self.doc_name or "未命名资料"
        if self.page:
            label += f" · 第 {self.page} 页"
        return label


def load_chunks(path: str | Path = DEFAULT_INDEX) -> list[Chunk]:
    """读 JSONL 格式的知识库，一行一个块。

    字段很宽松，只要求有 `text`；出处信息按下面顺序找，找不到就留空，
    这样别人拿自己导出的 jsonl 也能直接用：
    `doc_name / doc / file_name` 和 `title / doc_title`。
    """
    file = Path(path)
    if not file.is_file():
        raise FileNotFoundError(f"知识库不存在：{file}")

    chunks: list[Chunk] = []
    with file.open(encoding="utf-8") as handle:
        for line_no, line in enumerate(handle, start=1):
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"{file} 第 {line_no} 行不是合法 JSON") from exc

            text = (row.get("text") or "").strip()
            if not text:
                continue
            chunks.append(
                Chunk(
                    text=text,
                    doc_name=str(row.get("doc_name") or row.get("doc") or row.get("file_name") or ""),
                    title=str(row.get("title") or row.get("doc_title") or ""),
                    page=str(row.get("page") or row.get("page_start") or ""),
                )
            )
    if not chunks:
        raise ValueError(f"{file} 里没有可用的文本块")
    return chunks


def checksum(path: str | Path) -> str:
    """索引文件的指纹，用来发现「向量和文本对不上」。"""
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()[:16]


class BM25:
    """标准 BM25 打分。公式里 k1 控制词频饱和、b 控制长度惩罚。"""

    def __init__(self, chunks: Sequence[Chunk], k1: float = 1.5, b: float = 0.75) -> None:
        self.chunks = list(chunks)
        self.k1 = k1
        self.b = b
        self._term_freqs: list[Counter[str]] = [Counter(tokenize(c.text)) for c in self.chunks]
        self._lengths = [sum(tf.values()) for tf in self._term_freqs]
        self._avgdl = (sum(self._lengths) / len(self._lengths)) if self._lengths else 0.0

        doc_freq: Counter[str] = Counter()
        for tf in self._term_freqs:
            doc_freq.update(tf.keys())

        total = len(self.chunks)
        self._idf = {
            term: math.log(1 + (total - freq + 0.5) / (freq + 0.5))
            for term, freq in doc_freq.items()
        }

    def search(self, query: str, k: int = 4) -> list[tuple[Chunk, float]]:
        """返回得分最高的 k 段，得分降序。查不到任何词时返回空列表。"""
        terms = set(tokenize(query))
        if not terms or not self.chunks:
            return []

        scored: list[tuple[Chunk, float]] = []
        for index, tf in enumerate(self._term_freqs):
            length = self._lengths[index] or 1
            score = 0.0
            for term in terms:
                freq = tf.get(term, 0)
                if not freq:
                    continue  # 语料里没有的词直接忽略，避免虚高分
                idf = self._idf.get(term, 0.0)
                denom = freq + self.k1 * (1 - self.b + self.b * length / (self._avgdl or 1))
                score += idf * freq * (self.k1 + 1) / denom
            if score > 0:
                scored.append((self.chunks[index], score))

        scored.sort(key=lambda pair: pair[1], reverse=True)
        return scored[:k]


class VectorStore:
    """向量矩阵：从裸二进制加载，按余弦相似度检索。"""

    def __init__(self, matrix: list[array], chunks: Sequence[Chunk], meta: dict) -> None:
        self.matrix = matrix
        self.chunks = list(chunks)
        self.meta = meta
        self.dim = int(meta.get("dim") or (len(matrix[0]) if matrix else 0))
        self._norms = [math.sqrt(sum(x * x for x in vec)) or 1.0 for vec in matrix]

    @property
    def count(self) -> int:
        return len(self.matrix)

    @staticmethod
    def paths(index_path: str | Path) -> tuple[Path, Path]:
        base = Path(index_path)
        return base.parent / VECTOR_FILE, base.parent / META_FILE

    @classmethod
    def load(cls, index_path: str | Path, chunks: Sequence[Chunk]) -> "VectorStore":
        vector_path, meta_path = cls.paths(index_path)
        if not vector_path.is_file() or not meta_path.is_file():
            raise FileNotFoundError(f"没有找到向量文件：{vector_path.name}")

        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        if meta.get("chunks_sha") and meta["chunks_sha"] != checksum(index_path):
            raise ValueError("向量已过期（chunks.jsonl 变过），请重新运行 build_index.py --embed")

        dim = int(meta["dim"])
        count = int(meta["count"])
        if count != len(chunks):
            raise ValueError(f"向量条数 {count} 与文本块 {len(chunks)} 不一致，请重建索引")

        raw = vector_path.read_bytes()
        if len(raw) != count * dim * 4:
            raise ValueError("向量文件大小不对，可能损坏，请重建索引")

        flat = array("f")
        flat.frombytes(raw)
        matrix = [flat[i * dim : (i + 1) * dim] for i in range(count)]
        return cls(matrix, chunks, meta)

    @classmethod
    def save(
        cls, index_path: str | Path, vectors: Sequence[Sequence[float]], model: str
    ) -> "VectorStore":
        if not vectors:
            raise ValueError("没有向量可保存")
        dim = len(vectors[0])
        flat = array("f")
        for vec in vectors:
            if len(vec) != dim:
                raise ValueError("向量维度不一致")
            flat.extend(float(x) for x in vec)

        vector_path, meta_path = cls.paths(index_path)
        vector_path.parent.mkdir(parents=True, exist_ok=True)
        vector_path.write_bytes(flat.tobytes())
        meta = {
            "model": model,
            "dim": dim,
            "count": len(vectors),
            "chunks_sha": checksum(index_path),
            "built_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
        meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
        return cls([array("f", v) for v in vectors], [], meta)

    def search(self, query_vector: Sequence[float], k: int = 4) -> list[tuple[Chunk, float]]:
        """余弦相似度取 top-k。长度不一致时抛异常，防止静默返回垃圾结果。"""
        if len(query_vector) != self.dim:
            raise ValueError(f"查询向量维度 {len(query_vector)} 与索引 {self.dim} 不一致")

        query_norm = math.sqrt(sum(x * x for x in query_vector)) or 1.0
        scores: list[tuple[Chunk, float]] = []
        for index, vec in enumerate(self.matrix):
            dot = sum(map(mul, query_vector, vec))
            if dot:
                scores.append((self.chunks[index], dot / (query_norm * self._norms[index])))

        scores.sort(key=lambda pair: pair[1], reverse=True)
        return scores[:k]


def rrf_fuse(
    rankings: Sequence[Sequence[tuple[Chunk, float]]], k: int, constant: int = RRF_K
) -> list[tuple[Chunk, float]]:
    """倒数排名融合（RRF）。

    向量分是余弦（0~1），BM25 分可能是 0~50，**量纲完全不同，不能直接相加**。
    RRF 只用「排第几」不用「多少分」，天生免疫量纲问题，也不需要归一化。
    """
    fused: dict[Chunk, float] = {}
    for ranking in rankings:
        for rank, (chunk, _score) in enumerate(ranking, start=1):
            fused[chunk] = fused.get(chunk, 0.0) + 1.0 / (constant + rank)

    ordered = sorted(fused.items(), key=lambda pair: pair[1], reverse=True)
    return ordered[:k]


class Retriever:
    """对外的检索入口：有向量就混合，没向量就纯 BM25。"""

    def __init__(
        self,
        chunks: Sequence[Chunk],
        *,
        vectors: VectorStore | None = None,
        embedder=None,
    ) -> None:
        if not chunks:
            raise ValueError("知识库是空的")
        self.chunks = list(chunks)
        self._bm25 = BM25(self.chunks)
        self._vectors = vectors
        self._embedder = embedder
        self.vector_error = ""  # 一旦出错就记住原因，界面可以提示

    @classmethod
    def from_jsonl(cls, path: str | Path = DEFAULT_INDEX, *, embedder=None) -> "Retriever":
        """加载索引。传了 embedder 且向量文件可用时启用混合检索。"""
        chunks = load_chunks(path)
        vectors = None
        error = ""
        if embedder is not None:
            try:
                vectors = VectorStore.load(path, chunks)
            except FileNotFoundError:
                error = "没有向量文件，当前使用关键词检索"
            except ValueError as exc:
                error = str(exc)

        retriever = cls(chunks, vectors=vectors, embedder=embedder if vectors else None)
        retriever.vector_error = error
        return retriever

    @property
    def stats(self) -> dict[str, int]:
        return {
            "chunks": len(self.chunks),
            "docs": len({c.doc_name or c.title for c in self.chunks}),
        }

    @property
    def mode(self) -> str:
        if self._vectors is not None and self._embedder is not None and not self.vector_error:
            return "hybrid"
        return "bm25"

    def search(self, query: str, k: int = 4) -> list[tuple[Chunk, float]]:
        # 多取一些，融合时才有重排空间
        pool = max(k * 2, k)
        keyword_hits = self._bm25.search(query, k=pool)

        if self.mode != "hybrid":
            return keyword_hits[:k]

        try:
            query_vector = self._embedder.embed_query(query)
            semantic_hits = self._vectors.search(query_vector, k=pool)
        except Exception as exc:  # 向量服务挂了不能拖垮整个检索
            self.vector_error = f"向量检索失败，已退回关键词检索：{exc}"
            return keyword_hits[:k]

        return rrf_fuse([semantic_hits, keyword_hits], k)


def build_context(
    hits: Sequence[tuple[Chunk, float]], max_chars: int = 2400
) -> tuple[str, list[dict]]:
    """把检索结果拼成喂给模型的资料块，同时返回给界面展示的来源列表。

    超出字数预算就截断最后一段，保证 prompt 不会爆炸。剩余预算少于
    ``MIN_USEFUL_CHARS`` 时直接停止——只剩十来个字的位置，硬塞一段被截断的
    资料对模型没有帮助，只会浪费 token。
    """
    blocks: list[str] = []
    sources: list[dict] = []
    used = 0

    for order, (chunk, score) in enumerate(hits, start=1):
        # 预算要连「[1] 来源：xxx」这行标题一起算，否则实际 prompt 会超
        header = f"[{order}] 来源：{chunk.source_label}\n"
        remaining = max_chars - used - len(header) - 2  # 2 是段间空行
        if remaining < MIN_USEFUL_CHARS:
            if used > 0:
                break
            remaining = MIN_USEFUL_CHARS  # 一段都没有时兜底，总比空手好

        body = chunk.text.strip()
        if len(body) > remaining:
            body = body[:remaining].rstrip() + "…"
        if not body:
            continue

        block = header + body
        blocks.append(block)
        sources.append(
            {
                "index": order,
                "label": chunk.source_label,
                "score": round(float(score), 2),
                "preview": chunk.text.strip()[:100],
                # 供前端「点开看原文」用，长度够看清一段，又不至于把整段塞进响应
                "text": chunk.text.strip()[:600],
            }
        )
        used += len(block) + 2

    return "\n\n".join(blocks), sources


RAG_SYSTEM_PROMPT = """你是一个严谨的知识库问答助手，只能依据用户提供的资料回答。

必须遵守：
1. 只用资料里出现的信息作答，不要用资料之外的知识补充，也不要推测。
2. 每个结论后面用 [编号] 标注它来自哪一段资料，例如 [1]、[2][3]。
3. 如果资料不足以回答这个问题，就直接说「资料里没有提到」，并说明缺哪方面的信息。
4. 用中文回答，简洁、有条理，必要时分点。"""


def build_messages(
    question: str,
    context: str,
    history: Sequence[dict[str, str]] | None = None,
) -> list[dict[str, str]]:
    """把资料、历史对话和问题组装成 OpenAI 格式的消息列表。

    只带最近 ``MAX_HISTORY`` 条历史：追问里的「它」「那个」需要上文才听得懂，
    但整段历史都塞进每次请求既费钱又容易让模型跑题。
    """
    messages: list[dict[str, str]] = [
        {"role": "system", "content": f"{RAG_SYSTEM_PROMPT}\n\n【资料】\n{context}"}
    ]
    for item in (history or [])[-MAX_HISTORY:]:
        role = item.get("role")
        content = (item.get("content") or "").strip()
        if role in {"user", "assistant"} and content:
            messages.append({"role": role, "content": content})

    messages.append({"role": "user", "content": question})
    return messages
