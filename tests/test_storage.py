"""会话持久化的单元测试：真实读写临时 SQLite 文件，不需要网络。"""

import shutil
import sqlite3
import sys
import tempfile
import unittest
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import storage  # noqa: E402


class StorageCase(unittest.TestCase):
    def setUp(self):
        # 与向量测试一致：用 makedirs 而不是 mkdtemp，避开某些环境的目录权限问题
        self.dir = Path(tempfile.gettempdir()) / f"rag-store-{uuid.uuid4().hex[:10]}"
        self.dir.mkdir(parents=True, exist_ok=True)
        self.db = self.dir / "app.db"
        self.store = storage.Store(self.db)

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)


class TestConversations(StorageCase):
    def test_create_returns_incrementing_ids(self):
        first = self.store.create_conversation("第一个")
        second = self.store.create_conversation("第二个")
        self.assertEqual(second, first + 1)

    def test_blank_title_falls_back(self):
        cid = self.store.create_conversation("   ")
        self.assertEqual(self.store.list_conversations()[0]["title"], "新对话")

    def test_list_newest_first(self):
        older = self.store.create_conversation("旧")
        newer = self.store.create_conversation("新")
        self.store.add_message(older, "user", "让旧会话变活跃")

        titles = [c["title"] for c in self.store.list_conversations()]

        # 谁最近有消息谁排前面，而不是谁创建得晚
        self.assertEqual(titles[0], "旧")
        self.assertIn("新", titles)
        self.assertEqual(len(titles), 2)

    def test_rename(self):
        cid = self.store.create_conversation("原标题")
        self.store.rename_conversation(cid, "新标题")
        self.assertEqual(self.store.list_conversations()[0]["title"], "新标题")

    def test_delete_removes_conversation(self):
        cid = self.store.create_conversation()
        self.store.delete_conversation(cid)
        self.assertEqual(self.store.list_conversations(), [])
        self.assertFalse(self.store.exists(cid))

    def test_exists(self):
        cid = self.store.create_conversation()
        self.assertTrue(self.store.exists(cid))
        self.assertFalse(self.store.exists(cid + 999))


class TestMessages(StorageCase):
    def test_roundtrip_preserves_fields(self):
        cid = self.store.create_conversation()
        self.store.add_message(cid, "user", "问题")
        self.store.add_message(
            cid,
            "assistant",
            "答案",
            reasoning="思考过程",
            sources=[{"index": 1, "label": "a.txt", "score": 1.23, "preview": "片段"}],
        )

        messages = self.store.get_messages(cid)

        self.assertEqual([m["role"] for m in messages], ["user", "assistant"])
        self.assertEqual(messages[0]["content"], "问题")
        self.assertEqual(messages[1]["reasoning"], "思考过程")
        self.assertEqual(messages[1]["sources"][0]["label"], "a.txt")

    def test_empty_messages_for_new_conversation(self):
        cid = self.store.create_conversation()
        self.assertEqual(self.store.get_messages(cid), [])

    def test_count_messages(self):
        cid = self.store.create_conversation()
        self.assertEqual(self.store.count_messages(cid), 0)
        self.store.add_message(cid, "user", "1")
        self.store.add_message(cid, "assistant", "2")
        self.assertEqual(self.store.count_messages(cid), 2)

    def test_message_order_is_insertion_order(self):
        cid = self.store.create_conversation()
        for i in range(5):
            self.store.add_message(cid, "user", f"第{i}条")
        contents = [m["content"] for m in self.store.get_messages(cid)]
        self.assertEqual(contents, [f"第{i}条" for i in range(5)])

    def test_delete_cascades_to_messages(self):
        cid = self.store.create_conversation()
        self.store.add_message(cid, "user", "会被一起删掉")
        self.store.delete_conversation(cid)

        with self.store._connect() as conn:
            left = conn.execute("SELECT COUNT(*) AS n FROM messages").fetchone()["n"]
        self.assertEqual(left, 0)

    def test_unknown_conversation_returns_empty(self):
        self.assertEqual(self.store.get_messages(123456), [])


class TestPersistence(StorageCase):
    def test_survives_new_instance(self):
        cid = self.store.create_conversation("持久化测试")
        self.store.add_message(cid, "user", "关掉再打开还在吗")

        reopened = storage.Store(self.db)

        self.assertEqual(reopened.list_conversations()[0]["title"], "持久化测试")
        self.assertEqual(reopened.get_messages(cid)[0]["content"], "关掉再打开还在吗")

    def test_schema_is_idempotent(self):
        # 重复打开同一个库不应该报错或丢数据
        cid = self.store.create_conversation("已有数据")
        storage.Store(self.db)
        self.assertTrue(storage.Store(self.db).exists(cid))

    def test_corrupt_sources_json_degrades_to_empty(self):
        cid = self.store.create_conversation()
        with self.store._connect() as conn:
            conn.execute(
                "INSERT INTO messages (conversation_id, role, content, sources, created_at)"
                " VALUES (?, 'assistant', 'x', 'not-json', '2026-01-01T00:00:00+00:00')",
                (cid,),
            )
        self.assertEqual(self.store.get_messages(cid)[0]["sources"], [])

    def test_db_file_is_created(self):
        self.assertTrue(self.db.is_file())


class TestSearch(StorageCase):
    def setUp(self):
        super().setUp()
        self.cid = self.store.create_conversation("风水问答")
        self.store.add_message(self.cid, "user", "小五芒星仪式开始前要做什么？")
        self.store.add_message(self.cid, "assistant", "站在仪式区域中间，面向东方。")
        self.other = self.store.create_conversation("另一个会话")
        self.store.add_message(self.other, "user", "阳宅风水讲究坐北朝南")

    def test_finds_chinese_substring(self):
        # 「东方」只出现在 assistant 那条里，用来确认命中的是具体消息而不是整段会话
        hits = self.store.search_messages("东方")
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0]["conversation_id"], self.cid)
        self.assertIn("东方", hits[0]["snippet"])

    def test_includes_conversation_title(self):
        hits = self.store.search_messages("五芒星")
        self.assertEqual(hits[0]["title"], "风水问答")

    def test_searches_across_conversations(self):
        self.store.add_message(self.cid, "user", "顺便问下风水里的坐向")

        hits = self.store.search_messages("风水")

        self.assertEqual({hit["title"] for hit in hits}, {"风水问答", "另一个会话"})

    def test_ascii_is_case_insensitive(self):
        self.store.add_message(self.cid, "user", "Python 和 RAG 的关系")
        self.assertTrue(self.store.search_messages("python"))
        self.assertTrue(self.store.search_messages("rag"))

    def test_percent_is_escaped(self):
        self.store.add_message(self.cid, "user", "进度 100% 完成")
        self.store.add_message(self.cid, "user", "进度 1000 完成")

        hits = self.store.search_messages("100%")

        self.assertEqual(len(hits), 1)
        self.assertIn("100%", hits[0]["snippet"])

    def test_underscore_is_escaped(self):
        self.store.add_message(self.cid, "user", "变量 a_b 的用法")
        self.store.add_message(self.cid, "user", "变量 axb 的用法")

        hits = self.store.search_messages("a_b")

        self.assertEqual(len(hits), 1)

    def test_empty_query_returns_nothing(self):
        self.assertEqual(self.store.search_messages(""), [])
        self.assertEqual(self.store.search_messages("   "), [])

    def test_no_match_returns_empty(self):
        self.assertEqual(self.store.search_messages("量子力学"), [])

    def test_limit_is_respected(self):
        for i in range(10):
            self.store.add_message(self.cid, "user", f"重复关键词 {i}")
        self.assertLessEqual(len(self.store.search_messages("重复关键词", limit=3)), 3)

    def test_snippet_has_context_ellipsis(self):
        long_text = "前" * 80 + "关键" + "后" * 80
        self.store.add_message(self.cid, "user", long_text)

        snippet = self.store.search_messages("关键")[0]["snippet"]

        self.assertTrue(snippet.startswith("…"))
        self.assertTrue(snippet.endswith("…"))
        self.assertIn("关键", snippet)

    def test_newest_first(self):
        self.store.add_message(self.cid, "user", "最新的关键词")
        hits = self.store.search_messages("关键词")
        self.assertIn("最新", hits[0]["snippet"])


class TestArticles(StorageCase):
    def test_missing_article_returns_none(self):
        self.assertIsNone(self.store.get_article("nope"))

    def test_save_and_read(self):
        self.store.save_article(
            "fengshui",
            "风水 · 阳宅",
            "## 一句话概括\n住的地方有讲究",
            sources=[{"index": 1, "label": "风水问答 · 第 3 页"}],
            model="deepseek-chat",
        )

        article = self.store.get_article("fengshui")

        self.assertEqual(article["title"], "风水 · 阳宅")
        self.assertIn("住的地方有讲究", article["content"])
        self.assertEqual(article["sources"][0]["label"], "风水问答 · 第 3 页")
        self.assertEqual(article["model"], "deepseek-chat")

    def test_save_overwrites_same_slug(self):
        self.store.save_article("a", "旧", "旧内容")
        self.store.save_article("a", "新", "新内容")

        self.assertEqual(self.store.get_article("a")["content"], "新内容")
        self.assertEqual(len(self.store.list_articles()), 1)

    def test_delete(self):
        self.store.save_article("a", "标题", "内容")
        self.store.delete_article("a")
        self.assertIsNone(self.store.get_article("a"))

    def test_list_returns_slug_and_time(self):
        self.store.save_article("x", "X", "内容")
        listed = self.store.list_articles()
        self.assertIn("x", listed)
        self.assertTrue(listed["x"])

    def test_survives_reopen(self):
        self.store.save_article("persist", "持久", "内容")
        self.assertEqual(storage.Store(self.db).get_article("persist")["title"], "持久")


if __name__ == "__main__":
    unittest.main(verbosity=2)
