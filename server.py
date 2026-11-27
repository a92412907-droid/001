"""子夜星台的站点服务：静态页面 + 知识库问答接口。

只用标准库，不装 Flask/FastAPI：
- 静态文件交给 `SimpleHTTPRequestHandler`，目录锁定在 `web/`；
- 只有一个 POST 接口 `/api/ask`，内部复用 rag.py / llm.py；
- 线程池服务器，避免一个慢请求卡住整站。

启动： python server.py [--port 8501]
"""

from __future__ import annotations

import argparse
import json
import sys
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))  # 便携版 Python 的 ._pth 不会自动加脚本目录

WEB = BASE / "web"
INDEX = BASE / "data" / "kb" / "chunks.jsonl"

_retriever = None


def get_retriever():
    """索引只加载一次，常驻内存（约 280ms，2000 块的 BM25）。"""
    global _retriever
    if _retriever is None:
        import rag

        _retriever = rag.Retriever.from_jsonl(INDEX)
    return _retriever


def answer_question(question: str, k: int = 4) -> dict:
    """检索 → 拼上下文 → 让模型只依据资料作答。"""
    import llm
    import rag

    llm.load_dotenv(BASE / ".env")
    retriever = get_retriever()
    hits = retriever.search(question, k=k)

    if not hits:
        return {"answer": "典籍里没有找到与此相关的记载。", "sources": []}

    context, sources = rag.build_context(hits, max_chars=2200)
    messages = rag.build_messages(question, context)

    parts: list[str] = []
    for kind, value in llm.stream_chat(messages, temperature=0.4):
        if kind == "content":
            parts.append(str(value))

    return {"answer": "".join(parts).strip(), "sources": sources}


class Handler(SimpleHTTPRequestHandler):
    server_version = "SidereaNocte/1.0"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(WEB), **kwargs)

    # -------------------------------------------------- 响应工具
    def _json(self, code: int, payload: dict) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    # -------------------------------------------------- 路由
    def do_POST(self) -> None:  # noqa: N802 - 基类命名
        path = self.path.split("?", 1)[0]
        if path != "/api/ask":
            self._json(404, {"error": "没有这个接口"})
            return

        try:
            length = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(length) if length else b"{}"
            payload = json.loads(raw.decode("utf-8") or "{}")
        except (ValueError, UnicodeDecodeError):
            self._json(400, {"error": "请求格式不对"})
            return

        question = str(payload.get("question") or "").strip()
        if not question:
            self._json(400, {"error": "问题不能为空"})
            return
        if len(question) > 200:
            question = question[:200]

        try:
            self._json(200, answer_question(question))
        except FileNotFoundError:
            self._json(503, {"error": "知识库索引不存在，先运行 build_index.py"})
        except Exception as exc:  # 任何后端异常都变成一句人话
            message = str(exc) or type(exc).__name__
            self._json(503, {"error": f"典籍库读不了：{message}"})

    # -------------------------------------------------- 日志
    def log_message(self, fmt: str, *args) -> None:
        """静态资源不刷屏，只记录接口调用和错误。

        注意 fmt 里的 %s 会被传入 HTTPStatus 之类的非字符串对象，
        所以先整体格式化再判断，别直接拿 args[0] 当字符串用。
        """
        try:
            message = fmt % args
        except Exception:
            message = f"{fmt} {args}"
        if "/api/" in message or " 4" in message or " 5" in message:
            sys.stderr.write(f"{self.address_string()} {message}\n")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="子夜星台站点服务")
    parser.add_argument("--port", type=int, default=8501)
    parser.add_argument("--host", default="127.0.0.1")
    args = parser.parse_args(argv)

    if not (WEB / "index.html").is_file():
        print(f"找不到页面：{WEB / 'index.html'}", file=sys.stderr)
        return 1

    server = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"  子夜星台  http://{args.host}:{args.port}")
    print(f"  页面目录  {WEB}")
    print(f"  知识库    {'已找到' if INDEX.is_file() else '缺失（问卜将不可用）'}")
    print("  Ctrl+C 停止")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n  已停止")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
