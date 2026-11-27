"""站点内容层的单元测试：主题定义与资料聚合，不联网。"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import content  # noqa: E402
import rag  # noqa: E402


class FakeRetriever:
    """按关键词返回预设结果，用来验证聚合逻辑而不是检索质量。"""

    def __init__(self, mapping):
        self.mapping = mapping
        self.calls = []

    def search(self, query, k=4):
        self.calls.append(query)
        return self.mapping.get(query, [])[:k]


def chunk(text, doc="a.txt", page=""):
    return rag.Chunk(text=text, doc_name=doc, page=page)


class TestTopics(unittest.TestCase):
    def test_slugs_are_unique(self):
        slugs = [t.slug for t in content.TOPICS]
        self.assertEqual(len(slugs), len(set(slugs)))

    def test_every_topic_has_keywords(self):
        for topic in content.TOPICS:
            self.assertTrue(topic.keywords, f"{topic.slug} 没有检索关键词")
            self.assertTrue(topic.name and topic.emoji and topic.tagline)

    def test_lookup(self):
        self.assertIsNotNone(content.get_topic(content.TOPICS[0].slug))
        self.assertIsNone(content.get_topic("no-such-slug"))

    def test_topic_count_matches_corpus_sections(self):
        # 十个文档拆成七个栏目，数量不该随手变动
        self.assertEqual(len(content.TOPICS), 7)


class TestGatherContext(unittest.TestCase):
    def test_queries_every_keyword(self):
        topic = content.Topic("t", "测试", "🔮", "说明", ("甲", "乙"))
        retriever = FakeRetriever({"甲": [(chunk("甲的内容"), 5.0)]})

        content.gather_context(retriever, topic)

        self.assertEqual(retriever.calls, ["甲", "乙"])

    def test_deduplicates_same_chunk_across_keywords(self):
        same = chunk("重复的正文内容，长度够长以便取指纹")
        topic = content.Topic("t", "测试", "🔮", "说明", ("甲", "乙"))
        retriever = FakeRetriever({"甲": [(same, 5.0)], "乙": [(same, 4.0), (chunk("另一段"), 3.0)]})

        text, sources = content.gather_context(retriever, topic)

        self.assertEqual(len(sources), 2)
        self.assertIn("重复的正文内容", text)
        self.assertIn("另一段", text)

    def test_respects_max_chunks(self):
        topic = content.Topic("t", "测试", "🔮", "说明", ("甲", "乙"))
        retriever = FakeRetriever(
            {
                "甲": [(chunk(f"甲第{i}段内容"), 10 - i) for i in range(5)],
                "乙": [(chunk(f"乙第{i}段内容"), 5 - i * 0.1) for i in range(5)],
            }
        )

        _, sources = content.gather_context(retriever, topic, max_chunks=3)

        self.assertLessEqual(len(sources), 3)

    def test_sorted_by_score(self):
        topic = content.Topic("t", "测试", "🔮", "说明", ("甲",))
        retriever = FakeRetriever({"甲": [(chunk("低分"), 1.0), (chunk("高分"), 9.0)]})

        text, _ = content.gather_context(retriever, topic)

        self.assertLess(text.index("高分"), text.index("低分"))

    def test_empty_results(self):
        topic = content.Topic("t", "测试", "🔮", "说明", ("甲",))
        text, sources = content.gather_context(FakeRetriever({}), topic)
        self.assertEqual(text, "")
        self.assertEqual(sources, [])


class TestArticlePrompt(unittest.TestCase):
    def setUp(self):
        self.topic = content.Topic("t", "风水 · 阳宅", "🏠", "空间秩序", ("阳宅",))

    def test_context_goes_into_system(self):
        messages = content.build_article_messages(self.topic, "[1] 来源：a\n资料正文")
        self.assertEqual(messages[0]["role"], "system")
        self.assertIn("资料正文", messages[0]["content"])

    def test_requests_four_sections(self):
        messages = content.build_article_messages(self.topic, "资料")
        request = messages[1]["content"]
        for heading in ("一句话概括", "核心概念", "常见做法", "容易误解的地方"):
            self.assertIn(heading, request)

    def test_includes_topic_name(self):
        messages = content.build_article_messages(self.topic, "资料")
        self.assertIn("风水 · 阳宅", messages[1]["content"])

    def test_prompt_forbids_fabrication(self):
        messages = content.build_article_messages(self.topic, "资料")
        self.assertIn("不要编造", messages[0]["content"])


class TestSummarizeSources(unittest.TestCase):
    def test_joins_unique_labels(self):
        sources = [{"label": "a"}, {"label": "b"}, {"label": "a"}]
        self.assertEqual(content.summarize_sources(sources), "a · b")

    def test_limits_count(self):
        sources = [{"label": f"d{i}"} for i in range(10)]
        self.assertEqual(content.summarize_sources(sources, limit=2), "d0 · d1")

    def test_empty(self):
        self.assertEqual(content.summarize_sources([]), "")


if __name__ == "__main__":
    unittest.main(verbosity=2)
