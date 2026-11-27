"""单元测试：不需要联网、不需要 API Key。

跑法： python -m unittest discover -s tests -v
"""

import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import llm  # noqa: E402


class TestDotenv(unittest.TestCase):
    def setUp(self):
        self._saved = dict(os.environ)
        self._paths: list[str] = []

    def tearDown(self):
        os.environ.clear()
        os.environ.update(self._saved)
        for path in self._paths:
            try:
                os.unlink(path)
            except OSError:
                pass

    def _env_file(self, text: str) -> str:
        """写一个临时 .env 文件并登记待清理。

        故意不用 TemporaryDirectory：它在某些受限环境里清理时会因为改动
        权限而失败，导致测试假失败。这里只建文件，删文件就够了。
        """
        fd, path = tempfile.mkstemp(prefix="llm-test-", suffix=".env")
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(text)
        self._paths.append(path)
        return path

    def test_parses_basic_pairs(self):
        env = self._env_file(
            "# 注释行\n"
            "API_KEY=sk-abc\n"
            "\n"
            'API_BASE="https://api.deepseek.com/v1"\n'
            "CHAT_MODEL='deepseek-reasoner'\n"
        )
        for key in ("API_KEY", "API_BASE", "CHAT_MODEL"):
            os.environ.pop(key, None)

        llm.load_dotenv(env)

        self.assertEqual(os.environ["API_KEY"], "sk-abc")
        self.assertEqual(os.environ["API_BASE"], "https://api.deepseek.com/v1")
        self.assertEqual(os.environ["CHAT_MODEL"], "deepseek-reasoner")

    def test_does_not_override_existing_env(self):
        env = self._env_file("API_KEY=sk-from-file\n")
        os.environ["API_KEY"] = "sk-from-env"

        llm.load_dotenv(env)

        self.assertEqual(os.environ["API_KEY"], "sk-from-env")

    def test_missing_file_is_fine(self):
        llm.load_dotenv(Path("definitely-not-here") / ".env")


class TestExplain(unittest.TestCase):
    """异常翻译是用户唯一看到的错误信息，值得单独测。"""

    def _fake(self, name, status=None, msg="boom"):
        exc = type(name, (Exception,), {})("")  # 伪造一个同名异常类
        exc.status_code = status
        exc.__class__.__name__ = name
        return exc

    def test_401_hints_at_api_key(self):
        msg = llm._explain(self._fake("APIStatusError", status=401))
        self.assertIn("API Key", msg)

    def test_402_hints_at_balance(self):
        self.assertIn("余额不足", llm._explain(self._fake("APIStatusError", status=402)))

    def test_429_hints_at_rate_limit(self):
        self.assertIn("频繁", llm._explain(self._fake("RateLimitError", status=429)))

    def test_connection_error(self):
        self.assertIn("网络", llm._explain(self._fake("APIConnectionError")))

    def test_unknown_falls_back_with_class_name(self):
        self.assertIn("WeirdError", llm._explain(self._fake("WeirdError")))


class TestConfig(unittest.TestCase):
    def setUp(self):
        self._saved = dict(os.environ)

    def tearDown(self):
        os.environ.clear()
        os.environ.update(self._saved)

    def test_defaults_when_unset(self):
        for k in ("API_KEY", "API_BASE", "CHAT_MODEL"):
            os.environ.pop(k, None)
        cfg = llm.get_config()
        self.assertEqual(cfg["base_url"], llm.DEFAULT_BASE)
        self.assertEqual(cfg["model"], llm.DEFAULT_MODEL)
        self.assertEqual(cfg["api_key"], "")

    def test_strips_trailing_slash(self):
        os.environ["API_BASE"] = "https://example.com/v1///"
        self.assertEqual(llm.get_config()["base_url"], "https://example.com/v1")


class TestMissingKey(unittest.TestCase):
    def test_raises_friendly_error_without_network(self):
        saved = os.environ.pop("API_KEY", None)
        try:
            with self.assertRaises(llm.LLMError) as ctx:
                next(iter(llm.stream_chat([{"role": "user", "content": "hi"}])))
            self.assertIn("API Key", str(ctx.exception))
        finally:
            if saved is not None:
                os.environ["API_KEY"] = saved


if __name__ == "__main__":
    unittest.main(verbosity=2)
