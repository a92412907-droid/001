"""向量检索层的单元测试：不联网、不调用真实 embedding 服务。

用假的 embedder 注入固定向量，验证的是**接线和降级逻辑**，
而不是某个服务商的模型质量——后者只能靠真实 key 去跑。
"""

import json
import os
import shutil
import sys
import tempfile
import unittest
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import embeddings  # noqa: E402
import rag  # noqa: E402


class FakeEmbedder:
    """按文本返回固定向量，用来精确控制余弦相似度。"""

    model = "fake-model"

    def __init__(self, mapping=None, fail=False):
        self.mapping = mapping or {}
        self.fail = fail

    def embed(self, texts, batch_size=32, on_progress=None):
        return [self.embed_query(t) for t in texts]

    def embed_query(self, text):
        if self.fail:
            raise embeddings.EmbeddingError("向量服务故意失败")
        return list(self.mapping.get(text, [0.0, 0.0]))


class TempIndexCase(unittest.TestCase):
    """每个用例一个临时知识库目录。"""

    def setUp(self):
        # 用 makedirs 而不是 mkdtemp：某些受限环境里 mkdtemp 建的目录
        # 反而写不进文件（权限继承方式不同），换个建法就稳定了。
        self.dir = Path(tempfile.gettempdir()) / f"rag-vec-{uuid.uuid4().hex[:10]}"
        self.dir.mkdir(parents=True, exist_ok=True)
        self.index = self.dir / "chunks.jsonl"
        self.chunks = [
            rag.Chunk(text="苹果手机的电池续航", doc_name="a.txt"),
            rag.Chunk(text="香蕉牛奶的做法", doc_name="b.txt"),
        ]
        self.rows = [{"text": c.text, "doc_name": c.doc_name} for c in self.chunks]

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def write_index(self, rows=None):
        rows = rows if rows is not None else self.rows
        with self.index.open("w", encoding="utf-8") as handle:
            for row in rows:
                handle.write(json.dumps(row, ensure_ascii=False) + "\n")


class TestVectorStore(TempIndexCase):
    def setUp(self):
        super().setUp()
        self.write_index()

    def test_save_and_load_roundtrip(self):
        vectors = [[1.0, 0.0], [0.0, 1.0]]
        rag.VectorStore.save(self.index, vectors, "fake-model")

        store = rag.VectorStore.load(self.index, self.chunks)

        self.assertEqual(store.count, 2)
        self.assertEqual(store.dim, 2)
        self.assertEqual(store.meta["model"], "fake-model")
        self.assertAlmostEqual(store.matrix[0][0], 1.0)

    def test_cosine_ranking(self):
        rag.VectorStore.save(self.index, [[1.0, 0.0], [0.0, 1.0]], "fake")
        store = rag.VectorStore.load(self.index, self.chunks)

        hits = store.search([0.9, 0.1], k=2)

        self.assertEqual(hits[0][0].doc_name, "a.txt")
        self.assertGreater(hits[0][1], hits[1][1])

    def test_stale_vectors_rejected(self):
        rag.VectorStore.save(self.index, [[1.0, 0.0], [0.0, 1.0]], "fake")
        # 文本变了，向量没重算 → 必须报错，不能拿旧向量硬配
        self.write_index([{"text": "完全换掉的内容", "doc_name": "c.txt"}])

        with self.assertRaises(ValueError):
            rag.VectorStore.load(self.index, [rag.Chunk(text="完全换掉的内容")])

    def test_count_mismatch_rejected(self):
        rag.VectorStore.save(self.index, [[1.0, 0.0], [0.0, 1.0]], "fake")

        with self.assertRaises(ValueError):
            rag.VectorStore.load(self.index, self.chunks[:1])

    def test_query_dim_mismatch_rejected(self):
        rag.VectorStore.save(self.index, [[1.0, 0.0], [0.0, 1.0]], "fake")
        store = rag.VectorStore.load(self.index, self.chunks)

        with self.assertRaises(ValueError):
            store.search([1.0, 0.0, 0.0], k=1)

    def test_missing_files_raise(self):
        with self.assertRaises(FileNotFoundError):
            rag.VectorStore.load(self.index, self.chunks)


class TestRRF(unittest.TestCase):
    def setUp(self):
        self.a = rag.Chunk(text="A")
        self.b = rag.Chunk(text="B")
        self.c = rag.Chunk(text="C")

    def test_chunk_ranked_by_both_lists_wins(self):
        # A 在两边都靠前，B 只在一处靠前
        fused = rag.rrf_fuse(
            [[(self.a, 0.9), (self.b, 0.8)], [(self.a, 40.0), (self.c, 10.0)]], k=3
        )
        self.assertEqual(fused[0][0], self.a)

    def test_deduplicates_across_rankings(self):
        fused = rag.rrf_fuse([[(self.a, 1.0)], [(self.a, 1.0)]], k=10)
        self.assertEqual(len(fused), 1)

    def test_respects_k(self):
        fused = rag.rrf_fuse([[(self.a, 1.0), (self.b, 0.5), (self.c, 0.1)]], k=2)
        self.assertEqual(len(fused), 2)

    def test_length_mismatch_of_scale_is_irrelevant(self):
        # 向量分 0~1、BM25 分 0~50，RRF 只看名次，所以两种量纲都能合作
        fused = rag.rrf_fuse([[(self.a, 0.99), (self.b, 0.98)], [(self.b, 45.0), (self.a, 3.0)]], k=2)
        self.assertEqual({fused[0][0], fused[1][0]}, {self.a, self.b})


class TestRetrieverModes(TempIndexCase):
    def setUp(self):
        super().setUp()
        self.write_index()

    def test_bm25_only_without_vectors(self):
        retriever = rag.Retriever.from_jsonl(self.index, embedder=FakeEmbedder())
        self.assertEqual(retriever.mode, "bm25")
        self.assertIn("向量文件", retriever.vector_error)

    def test_hybrid_when_vectors_exist(self):
        rag.VectorStore.save(self.index, [[1.0, 0.0], [0.0, 1.0]], "fake")
        retriever = rag.Retriever.from_jsonl(self.index, embedder=FakeEmbedder())
        self.assertEqual(retriever.mode, "hybrid")

    def test_vector_recovers_when_keywords_miss(self):
        # 「水果」在语料里一个字都没有，BM25 必然落空；向量把牛奶那条捞回来
        rag.VectorStore.save(self.index, [[1.0, 0.0], [0.0, 1.0]], "fake")
        retriever = rag.Retriever.from_jsonl(
            self.index, embedder=FakeEmbedder(mapping={"水果": [0.0, 1.0]})
        )

        hits = retriever.search("水果", k=2)

        self.assertTrue(hits)
        self.assertEqual(hits[0][0].doc_name, "b.txt")

    def test_falls_back_when_embedder_fails(self):
        rag.VectorStore.save(self.index, [[1.0, 0.0], [0.0, 1.0]], "fake")
        retriever = rag.Retriever.from_jsonl(self.index, embedder=FakeEmbedder(fail=True))

        hits = retriever.search("苹果手机", k=2)

        self.assertTrue(hits)  # 关键词仍然命中
        self.assertEqual(retriever.mode, "bm25")
        self.assertIn("向量检索失败", retriever.vector_error)

    def test_stale_vectors_degrade_gracefully(self):
        rag.VectorStore.save(self.index, [[1.0, 0.0], [0.0, 1.0]], "fake")
        self.write_index([{"text": "苹果手机换了内容", "doc_name": "a.txt"}])

        retriever = rag.Retriever.from_jsonl(self.index, embedder=FakeEmbedder())

        self.assertEqual(retriever.mode, "bm25")
        self.assertIn("过期", retriever.vector_error)


class TestAvailability(unittest.TestCase):
    def setUp(self):
        self._saved = dict(os.environ)
        for key in ("EMBED_API_KEY", "EMBED_BASE", "EMBED_MODEL", "API_KEY", "API_BASE"):
            os.environ.pop(key, None)

    def tearDown(self):
        os.environ.clear()
        os.environ.update(self._saved)

    def test_unavailable_without_any_key(self):
        self.assertFalse(embeddings.available())

    def test_unavailable_with_deepseek_key_only(self):
        # 这是最容易踩的坑：拿对话 key 去调 embedding，必然 401
        os.environ["API_KEY"] = "sk-deepseek"
        os.environ["API_BASE"] = "https://api.deepseek.com/v1"
        self.assertFalse(embeddings.available())

    def test_available_with_explicit_embed_key(self):
        os.environ["API_KEY"] = "sk-deepseek"
        os.environ["API_BASE"] = "https://api.deepseek.com/v1"
        os.environ["EMBED_API_KEY"] = "sk-siliconflow"
        self.assertTrue(embeddings.available())

    def test_embedder_raises_without_key(self):
        with self.assertRaises(embeddings.EmbeddingError):
            embeddings.Embedder()


if __name__ == "__main__":
    unittest.main(verbosity=2)
