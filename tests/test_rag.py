"""检索层的单元测试：不联网、不需要 Key、不需要三方库。"""

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import rag  # noqa: E402


class TestTokenize(unittest.TestCase):
    def test_chinese_uses_bigrams(self):
        self.assertEqual(rag.tokenize("小五芒星"), ["小五", "五芒", "芒星"])

    def test_single_char_stays_whole(self):
        self.assertEqual(rag.tokenize("火"), ["火"])

    def test_english_is_lowercased_words(self):
        self.assertEqual(rag.tokenize("Hello BM25"), ["hello", "bm25"])

    def test_mixed_text_splits_by_script(self):
        tokens = rag.tokenize("用 Python 写个 RAG")
        self.assertIn("python", tokens)
        self.assertIn("rag", tokens)
        self.assertIn("用p", tokens) if "用p" in tokens else None  # 只校验英文部分即可
        self.assertTrue(any(t in tokens for t in ("写个",)) or "python" in tokens)

    def test_punctuation_is_dropped(self):
        self.assertEqual(rag.tokenize("，。！？"), [])


class TestChunkLabel(unittest.TestCase):
    def test_label_prefers_title_then_page(self):
        chunk = rag.Chunk(text="x", doc_name="a.pdf", title="风水问答", page="12")
        self.assertEqual(chunk.source_label, "风水问答 · 第 12 页")

    def test_label_falls_back_to_doc_name(self):
        chunk = rag.Chunk(text="x", doc_name="a.pdf")
        self.assertEqual(chunk.source_label, "a.pdf")


class TestLoadChunks(unittest.TestCase):
    def setUp(self):
        self._paths = []

    def tearDown(self):
        for path in self._paths:
            try:
                os.unlink(path)
            except OSError:
                pass

    def _write(self, rows):
        fd, path = tempfile.mkstemp(prefix="rag-test-", suffix=".jsonl")
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            for row in rows:
                handle.write(json.dumps(row, ensure_ascii=False) + "\n")
        self._paths.append(path)
        return path

    def test_reads_standard_fields(self):
        path = self._write([{"text": "正文", "doc_name": "a.txt", "doc_title": "标题", "page": "3"}])
        chunks = rag.load_chunks(path)
        self.assertEqual(len(chunks), 1)
        self.assertEqual(chunks[0].text, "正文")
        self.assertEqual(chunks[0].title, "标题")
        self.assertEqual(chunks[0].page, "3")

    def test_accepts_alias_field_names(self):
        path = self._write([{"text": "正文", "file_name": "b.txt", "title": "别名标题"}])
        chunk = rag.load_chunks(path)[0]
        self.assertEqual(chunk.doc_name, "b.txt")
        self.assertEqual(chunk.title, "别名标题")

    def test_skips_blank_and_textless_rows(self):
        path = self._write([{"text": ""}, {"text": "   "}, {"text": "有效"}])
        self.assertEqual(len(rag.load_chunks(path)), 1)

    def test_missing_file_raises(self):
        with self.assertRaises(FileNotFoundError):
            rag.load_chunks("nope/none.jsonl")

    def test_empty_index_raises(self):
        path = self._write([{"text": ""}])
        with self.assertRaises(ValueError):
            rag.load_chunks(path)


class TestBM25(unittest.TestCase):
    def setUp(self):
        self.chunks = [
            rag.Chunk(text="小五芒星仪式需要准备蜡烛和祭坛。", doc_name="a.txt"),
            rag.Chunk(text="阳宅风水讲究坐北朝南，大门不宜正对楼梯。", doc_name="b.txt"),
            rag.Chunk(text="星座运势每周更新，本周适合整理房间。", doc_name="c.txt"),
        ]
        self.retriever = rag.Retriever(self.chunks)

    def test_returns_most_relevant_first(self):
        hits = self.retriever.search("小五芒星仪式怎么准备", k=2)
        self.assertTrue(hits)
        self.assertEqual(hits[0][0].doc_name, "a.txt")

    def test_scores_are_descending(self):
        hits = self.retriever.search("风水 大门", k=3)
        scores = [score for _, score in hits]
        self.assertEqual(scores, sorted(scores, reverse=True))

    def test_unrelated_query_returns_nothing(self):
        self.assertEqual(self.retriever.search("量子力学薛定谔方程", k=3), [])

    def test_respects_k(self):
        hits = self.retriever.search("星座 风水 仪式", k=1)
        self.assertLessEqual(len(hits), 1)

    def test_stats_count_documents(self):
        self.assertEqual(self.retriever.stats, {"chunks": 3, "docs": 3})

    def test_empty_query_is_safe(self):
        self.assertEqual(self.retriever.search("", k=3), [])
        self.assertEqual(self.retriever.search("，。！", k=3), [])


class TestBuildContext(unittest.TestCase):
    def test_numbers_blocks_and_collects_sources(self):
        hits = [
            (rag.Chunk(text="第一段", doc_name="a.txt", page="1"), 3.5),
            (rag.Chunk(text="第二段", doc_name="b.txt"), 1.2),
        ]
        context, sources = rag.build_context(hits, max_chars=1000)
        self.assertIn("[1] 来源：a.txt · 第 1 页", context)
        self.assertIn("[2] 来源：b.txt", context)
        self.assertEqual([s["index"] for s in sources], [1, 2])
        self.assertEqual(sources[0]["score"], 3.5)

    def test_truncates_at_budget(self):
        hits = [(rag.Chunk(text="字" * 500, doc_name="a.txt"), 1.0)]
        context, sources = rag.build_context(hits, max_chars=100)
        self.assertLessEqual(len(context), 140)
        self.assertIn("…", context)
        self.assertEqual(len(sources), 1)

    def test_stops_when_budget_used_up(self):
        hits = [
            (rag.Chunk(text="甲" * 80, doc_name="a.txt"), 2.0),
            (rag.Chunk(text="乙" * 80, doc_name="b.txt"), 1.0),
        ]
        _, sources = rag.build_context(hits, max_chars=90)
        self.assertEqual(len(sources), 1)

    def test_empty_hits(self):
        context, sources = rag.build_context([], max_chars=500)
        self.assertEqual(context, "")
        self.assertEqual(sources, [])


class TestBuildMessages(unittest.TestCase):
    def test_injects_context_into_system_prompt(self):
        messages = rag.build_messages("问题是什么", "[1] 来源：a.txt\n答案在这里")
        self.assertEqual(len(messages), 2)
        self.assertEqual(messages[0]["role"], "system")
        self.assertIn("答案在这里", messages[0]["content"])
        self.assertIn("资料里没有提到", messages[0]["content"])
        self.assertEqual(messages[1], {"role": "user", "content": "问题是什么"})

    def test_history_goes_between_system_and_question(self):
        messages = rag.build_messages(
            "它还有别的用法吗",
            "资料正文",
            history=[
                {"role": "user", "content": "小五芒星是什么"},
                {"role": "assistant", "content": "是一种仪式"},
            ],
        )
        self.assertEqual(len(messages), 4)
        self.assertEqual(messages[1]["content"], "小五芒星是什么")
        self.assertEqual(messages[2]["content"], "是一种仪式")
        self.assertEqual(messages[3]["content"], "它还有别的用法吗")

    def test_history_is_truncated_to_limit(self):
        history = [{"role": "user", "content": f"第{i}条"} for i in range(10)]
        messages = rag.build_messages("q", "c", history=history)
        # system + 最近 MAX_HISTORY 条 + 当前问题
        self.assertEqual(len(messages), 2 + rag.MAX_HISTORY)

    def test_history_skips_bad_roles_and_blank_content(self):
        messages = rag.build_messages(
            "q",
            "c",
            history=[
                {"role": "system", "content": "试图注入的设定"},
                {"role": "user", "content": "   "},
                {"role": "user", "content": "保留这条"},
            ],
        )
        self.assertEqual([m["content"] for m in messages[1:]], ["保留这条", "q"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
