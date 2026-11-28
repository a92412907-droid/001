"""站点服务的集成测试：起一个真实端口，验证静态资源与接口的基本行为。

不测模型回答质量（那要花钱和联网），只测路由、状态码和参数校验。
"""

import http.client
import json
import os
import sys
import threading
import unittest
from datetime import date, datetime, timedelta, timezone
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import server  # noqa: E402

# 测试期间必须断掉真实通知通道，否则跑一次测试就往手机上发一条。
# 这几个变量一旦存在于环境里，llm.load_dotenv() 就不会用 .env 覆盖它们。
_NO_NOTIFY = {
    "LEAD_WEBHOOK": "",
    "LEAD_EMAIL_TO": "",
    "LEAD_SMTP_USER": "",
    "LEAD_SMTP_PASS": "",
}


class ServerCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._env = mock.patch.dict(os.environ, _NO_NOTIFY)
        cls._env.start()
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        cls.port = cls.httpd.server_address[1]
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls._env.stop()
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
        self.assertFalse(data["notified"])  # 没配通道时只入库

    def test_lead_is_pushed_to_webhook(self):
        sent = {}

        def fake_post(url, text, timeout=6.0):
            sent["text"] = text

        store = mock.Mock()
        store.add_lead.return_value = 7
        with mock.patch.object(server, "_webhook_url", return_value="https://example.com/hook"), \
             mock.patch.object(server, "post_webhook", fake_post), \
             mock.patch.object(server, "get_store", return_value=store):
            status, body = self._post(
                "/api/lead",
                {"name": "林小满", "contact": "wx_linxiaoman", "intent": "合盘", "source": "astro"},
            )

        self.assertEqual(status, 200, body)
        self.assertTrue(json.loads(body)["notified"])
        for piece in ("wx_linxiaoman", "astro", "林小满", "合盘"):
            self.assertIn(piece, sent["text"])

    def test_lead_reports_failure_when_push_fails(self):
        def broken(url, text, timeout=6.0):
            raise server.ServiceError("通知没发出去，请再试一次")

        store = mock.Mock()
        store.add_lead.return_value = 8
        with mock.patch.object(server, "_webhook_url", return_value="https://example.com/hook"), \
             mock.patch.object(server, "post_webhook", broken), \
             mock.patch.object(server, "get_store", return_value=store):
            status, body = self._post(
                "/api/lead", {"contact": "wx_unit_test2", "source": "tarot"}
            )

        self.assertEqual(status, 503)
        self.assertIn("没发出去", json.loads(body)["error"])

    def test_email_channel_delivers(self):
        sent = {}

        def fake_mail(cfg, subject, text, timeout=10.0):
            sent["to"] = cfg["to"]
            sent["subject"] = subject
            sent["text"] = text

        store = mock.Mock()
        store.add_lead.return_value = 9
        cfg = {"to": "me@qq.com", "host": "smtp.qq.com", "port": 465,
               "user": "me@qq.com", "password": "authcode"}
        with mock.patch.object(server, "_webhook_url", return_value=""), \
             mock.patch.object(server, "_email_config", return_value=cfg), \
             mock.patch.object(server, "send_email", fake_mail), \
             mock.patch.object(server, "get_store", return_value=store):
            status, body = self._post(
                "/api/lead", {"contact": "wx_unit_test3", "source": "astro", "name": "林小满"}
            )

        self.assertEqual(status, 200, body)
        self.assertEqual(json.loads(body)["notified"], "email")
        self.assertEqual(sent["to"], "me@qq.com")
        self.assertIn("新留资", sent["subject"])
        for piece in ("wx_unit_test3", "astro", "林小满"):
            self.assertIn(piece, sent["text"])

    def test_webhook_down_still_delivers_by_email(self):
        def broken(url, text, timeout=6.0):
            raise server.ServiceError("通知没发出去，请再试一次")

        def fake_mail(cfg, subject, text, timeout=10.0):
            pass

        store = mock.Mock()
        store.add_lead.return_value = 10
        cfg = {"to": "me@qq.com", "host": "smtp.qq.com", "port": 465,
               "user": "me@qq.com", "password": "authcode"}
        with mock.patch.object(server, "_webhook_url", return_value="https://example.com/hook"), \
             mock.patch.object(server, "_email_config", return_value=cfg), \
             mock.patch.object(server, "post_webhook", broken), \
             mock.patch.object(server, "send_email", fake_mail), \
             mock.patch.object(server, "get_store", return_value=store):
            status, body = self._post("/api/lead", {"contact": "wx_unit_test4"})

        self.assertEqual(status, 200, body)
        self.assertEqual(json.loads(body)["notified"], "email")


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


class TestBookingApi(ServerCase):
    """预约表单：校验 → 推送到 LEAD_WEBHOOK。"""

    GOOD = {"name": "张三", "contact": "wx_linxiaoman", "date": "1990-07-15", "time": "03:20",
            "place": "杭州", "topic": "本命盘解读", "msg": "想问工作"}

    def test_missing_name_rejected(self):
        status, body = self._post("/api/booking", {"contact": "wx_x", "date": "1990-07-15"})
        self.assertEqual(status, 400)
        self.assertIn("称呼", json.loads(body)["error"])

    def test_missing_contact_rejected(self):
        status, body = self._post("/api/booking", {"name": "张三", "date": "1990-07-15"})
        self.assertEqual(status, 400)
        self.assertIn("联系", json.loads(body)["error"])

    def test_future_date_rejected(self):
        too_late = (server.latest_birth_day() + timedelta(days=1)).isoformat()
        status, body = self._post(
            "/api/booking", {"name": "张三", "contact": "wx_x", "date": too_late}
        )
        self.assertEqual(status, 400)
        self.assertIn("后天", json.loads(body)["error"])

    def test_bad_time_rejected(self):
        status, body = self._post(
            "/api/booking",
            {"name": "张三", "contact": "wx_x", "date": "1990-07-15", "time": "25:99"},
        )
        self.assertEqual(status, 400)
        self.assertIn("出生时间", json.loads(body)["error"])

    def test_unconfigured_webhook_is_reported(self):
        with mock.patch.object(server, "_webhook_url", return_value=""):
            status, body = self._post("/api/booking", self.GOOD)
        self.assertEqual(status, 503)
        self.assertIn("预约通道", json.loads(body)["error"])

    def test_message_is_pushed_to_webhook(self):
        sent = {}

        def fake_post(url, text, timeout=6.0):
            sent["url"] = url
            sent["text"] = text

        store = mock.Mock()
        with mock.patch.object(server, "_webhook_url", return_value="https://example.com/hook"), \
             mock.patch.object(server, "post_webhook", fake_post), \
             mock.patch.object(server, "get_store", return_value=store):
            status, body = self._post("/api/booking", self.GOOD)

        self.assertEqual(status, 200, body)
        self.assertEqual(sent["url"], "https://example.com/hook")
        for piece in ("张三", "wx_linxiaoman", "1990-07-15 03:20", "杭州", "本命盘解读", "想问工作"):
            self.assertIn(piece, sent["text"])
        store.add_lead.assert_called_once()
        self.assertEqual(store.add_lead.call_args.kwargs["contact"], "wx_linxiaoman")

    def test_webhook_body_per_platform(self):
        wecom = server._webhook_body("https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=x", "hi")
        self.assertEqual(wecom["msgtype"], "text")
        self.assertEqual(wecom["text"]["content"], "hi")

        feishu = server._webhook_body("https://open.feishu.cn/open-apis/bot/v2/hook/x", "hi")
        self.assertEqual(feishu["msg_type"], "text")

        generic = server._webhook_body("https://example.com/hook", "hi")
        self.assertEqual(generic, {"text": "hi"})

    def test_push_request_per_service(self):
        text = "【新预约】子夜星台\n称呼：林小满"

        body, ctype = server._push_request("https://sctapi.ftqq.com/SCTxxxx.send", text)
        self.assertIn("application/x-www-form-urlencoded", ctype)
        self.assertIn("title=", body.decode())
        self.assertIn("desp=", body.decode())

        body, ctype = server._push_request("https://api.day.app/abc123", text)
        self.assertIn("application/json", ctype)
        self.assertEqual(json.loads(body)["title"], "【新预约】子夜星台")

        body, ctype = server._push_request("https://ntfy.sh/zzyxt-preview", text)
        self.assertIn("text/plain", ctype)
        self.assertEqual(body.decode(), text)

        body, ctype = server._push_request(
            "https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=x", text
        )
        self.assertEqual(json.loads(body)["text"]["content"], text)


class TestTarotApi(ServerCase):
    def test_empty_cards_rejected(self):
        status, body = self._post("/api/tarot", {"spread": "时间之流", "cards": []})
        self.assertEqual(status, 400)
        self.assertIn("error", json.loads(body))


if __name__ == "__main__":
    unittest.main(verbosity=2)
