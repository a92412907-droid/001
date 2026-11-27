"""Markdown 导出的单元测试：纯字符串处理，不需要数据库。"""

import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import export  # noqa: E402


class TestSafeFilename(unittest.TestCase):
    def test_replaces_illegal_chars(self):
        self.assertEqual(export.safe_filename('a/b:c*d?"e'), "a_b_c_d_e")

    def test_keeps_chinese_and_spaces(self):
        self.assertEqual(export.safe_filename("风水问答 第一讲"), "风水问答 第一讲")

    def test_empty_falls_back(self):
        self.assertEqual(export.safe_filename(""), "conversation")
        self.assertEqual(export.safe_filename("///"), "conversation")
        self.assertEqual(export.safe_filename("   "), "conversation")

    def test_trims_trailing_dots_and_spaces(self):
        self.assertEqual(export.safe_filename("标题...  "), "标题")

    def test_truncates_long_titles(self):
        self.assertLessEqual(len(export.safe_filename("字" * 200)), 60)


class TestMarkdown(unittest.TestCase):
    def setUp(self):
        self.stamp = datetime(2026, 11, 26, 12, 0, tzinfo=timezone.utc)

    def test_header_and_roles(self):
        messages = [
            {"role": "user", "content": "问题", "created_at": "2026-11-26T11:00:00+00:00"},
            {"role": "assistant", "content": "答案", "created_at": "2026-11-26T11:00:05+00:00"},
        ]
        text = export.conversation_to_markdown("测试会话", messages, exported_at=self.stamp)

        self.assertTrue(text.startswith("# 测试会话"))
        self.assertIn("2026-11-26 12:00", text)
        self.assertIn("**🙋 你** · 2026-11-26 11:00", text)
        self.assertIn("**🤖 AI** · 2026-11-26 11:00", text)
        self.assertIn("问题", text)
        self.assertIn("答案", text)

    def test_empty_conversation_is_still_valid(self):
        text = export.conversation_to_markdown("空会话", [])
        self.assertIn("# 空会话", text)
        self.assertIn("还没有消息", text)

    def test_missing_title_falls_back(self):
        self.assertIn("# 未命名对话", export.conversation_to_markdown("", []))

    def test_sources_rendered_as_details(self):
        messages = [
            {
                "role": "assistant",
                "content": "回答",
                "created_at": "2026-11-26T11:00:00+00:00",
                "sources": [
                    {"index": 1, "label": "a.txt · 第 3 页", "score": 47.16, "preview": "片段一"},
                    {"index": 2, "label": "b.txt", "score": 0.03, "preview": "片段二"},
                ],
            }
        ]
        text = export.conversation_to_markdown("t", messages)

        self.assertIn("引用来源（2 段）", text)
        self.assertIn("1. **a.txt · 第 3 页**", text)
        self.assertIn("> 片段一", text)

    def test_reasoning_rendered_as_details(self):
        messages = [
            {
                "role": "assistant",
                "content": "答案",
                "created_at": "",
                "reasoning": "先想这个，再想那个",
            }
        ]
        text = export.conversation_to_markdown("t", messages)

        self.assertIn("思考过程", text)
        self.assertIn("先想这个，再想那个", text)

    def test_no_details_block_without_sources_or_reasoning(self):
        messages = [{"role": "user", "content": "只问一句", "created_at": ""}]
        text = export.conversation_to_markdown("t", messages)
        self.assertNotIn("<details>", text)

    def test_output_ends_with_single_newline(self):
        messages = [{"role": "user", "content": "x", "created_at": ""}]
        text = export.conversation_to_markdown("t", messages)
        self.assertTrue(text.endswith("\n"))
        self.assertFalse(text.endswith("\n\n"))

    def test_whitespace_in_preview_is_collapsed(self):
        messages = [
            {
                "role": "assistant",
                "content": "a",
                "sources": [{"index": 1, "label": "x", "score": 1, "preview": "第一行\n第二行"}],
            }
        ]
        text = export.conversation_to_markdown("t", messages)
        self.assertIn("> 第一行 第二行", text)


if __name__ == "__main__":
    unittest.main(verbosity=2)
