"""站点服务的集成测试：起一个真实端口，验证静态资源与接口的基本行为。

不测模型回答质量（那要花钱和联网），只测路由、状态码和参数校验。
"""

import http.client
import json
import sys
import threading
import unittest
from datetime import date, datetime, timedelta, timezone
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import server  # noqa: E402


class ServerCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        cls.port = cls.httpd.server_address[1]
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def _get(self, path):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        conn.request("GET", path)
        resp = conn.getresponse()
        body = resp.read()
        conn.close()
        return resp.status, body

    def _post(self, path, payload):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        body = json.dumps(payload).encode("utf-8")
        conn.request("POST", path, body=body, headers={"Content-Type": "application/json"})
        resp = conn.getresponse()
        data = resp.read()
        conn.close()
        return resp.status, data


class TestStatic(ServerCase):
    def test_index_is_served(self):
        status, body = self._get("/")
        self.assertEqual(status, 200)
        self.assertIn(b"<title>", body)
        self.assertIn("子夜星台".encode("utf-8"), body)

    def test_css_and_js_are_served(self):
        for path in ("/style.css", "/main.js"):
            status, body = self._get(path)
            self.assertEqual(status, 200, path)
            self.assertGreater(len(body), 500, path)

    def test_missing_asset_returns_404(self):
        status, _ = self._get("/nope.png")
        self.assertEqual(status, 404)

    def test_unknown_stcore_path_returns_404(self):
        # 旧版 Streamlit 页面留下的轮询请求，不该被当成页面返回
        status, _ = self._get("/_stcore/health")
        self.assertEqual(status, 404)


class TestAskApi(ServerCase):
    def test_empty_question_is_rejected(self):
        status, body = self._post("/api/ask", {"question": "   "})
        self.assertEqual(status, 400)
        self.assertIn("error", json.loads(body))

    def test_missing_field_is_rejected(self):
        status, body = self._post("/api/ask", {})
        self.assertEqual(status, 400)

    def test_broken_json_is_rejected(self):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        conn.request("POST", "/api/ask", body=b"{not json",
                     headers={"Content-Type": "application/json"})
        resp = conn.getresponse()
        self.assertEqual(resp.status, 400)
        conn.close()

    def test_unknown_post_route(self):
        status, _ = self._post("/api/nope", {"question": "x"})
        self.assertEqual(status, 404)


class TestExcerptApi(ServerCase):
    def test_known_book_returns_excerpts(self):
        status, body = self._get("/api/excerpt?title=" + quote("风水问答"))
        self.assertEqual(status, 200)
        data = json.loads(body)
        self.assertEqual(data["title"], "风水问答")
        self.assertGreater(len(data["excerpts"]), 0)
        self.assertIn("label", data["excerpts"][0])

    def test_unknown_book_returns_404(self):
        status, body = self._get("/api/excerpt?title=" + quote("不存在的书"))
        self.assertEqual(status, 404)
        self.assertIn("error", json.loads(body))

    def test_missing_title_returns_400(self):
        status, _ = self._get("/api/excerpt")
        self.assertEqual(status, 400)


class TestLeadApi(ServerCase):
    def test_short_contact_rejected(self):
        status, body = self._post("/api/lead", {"contact": "1"})
        self.assertEqual(status, 400)
        self.assertIn("error", json.loads(body))

    def test_valid_lead_is_stored(self):
        status, body = self._post(
            "/api/lead",
            {"name": "测试", "contact": "wx_unit_test", "intent": "塔罗", "source": "test"},
        )
        self.assertEqual(status, 200)
        data = json.loads(body)
        self.assertTrue(data["ok"])
        self.assertGreater(data["id"], 0)


class TestAstroApi(ServerCase):
    def test_bad_date_rejected(self):
        status, body = self._post(
            "/api/astro",
            {"a": {"date": "1990/07/15"}, "b": {"date": "1992-03-08"}},
        )
        self.assertEqual(status, 400)
        self.assertIn("生日", json.loads(body)["error"])

    def test_unknown_city_rejected(self):
        status, body = self._post(
            "/api/astro",
            {"a": {"date": "1990-07-15", "city": "不存在市"}, "b": {"date": "1992-03-08"}},
        )
        self.assertEqual(status, 400)

    def test_birth_date_beyond_limit_rejected(self):
        too_late = (server.latest_birth_day() + timedelta(days=1)).isoformat()
        status, body = self._post(
            "/api/astro",
            {"a": {"date": too_late}, "b": {"date": "1992-03-08"}},
        )
        self.assertEqual(status, 400)
        self.assertIn("后天", json.loads(body)["error"])


class TestBirthDateLimit(unittest.TestCase):
    """出生日期上限：东八区日历的今天 + 2 天（含后天）。"""

    TZ = timezone(timedelta(hours=8))

    def test_two_days_ahead(self):
        now = datetime(2026, 11, 27, 23, 30, tzinfo=self.TZ)
        self.assertEqual(server.latest_birth_day(now), date(2026, 11, 29))

    def test_crosses_month_end(self):
        now = datetime(2026, 12, 31, 9, 0, tzinfo=self.TZ)
        self.assertEqual(server.latest_birth_day(now), date(2027, 1, 2))

    def test_utc_instant_uses_beijing_calendar(self):
        # 该 UTC 时刻在北京已是 11-28，上限顺延到 11-30
        now = datetime(2026, 11, 27, 20, 0, tzinfo=timezone.utc)
        self.assertEqual(server.latest_birth_day(now), date(2026, 11, 30))

    def test_naive_datetime_is_treated_as_beijing(self):
        now = datetime(2026, 11, 27, 23, 30)
        self.assertEqual(server.latest_birth_day(now), date(2026, 11, 29))


class TestTarotApi(ServerCase):
    def test_empty_cards_rejected(self):
        status, body = self._post("/api/tarot", {"spread": "时间之流", "cards": []})
        self.assertEqual(status, 400)
        self.assertIn("error", json.loads(body))


if __name__ == "__main__":
    unittest.main(verbosity=2)
