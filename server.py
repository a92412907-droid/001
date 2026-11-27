"""子夜星台的站点服务：静态页面 + 知识库接口。

只用标准库，不装 Flask/FastAPI：
- 静态文件交给 `SimpleHTTPRequestHandler`，目录锁定在 `web/`；
- 三个 GET 接口：栏目列表、栏目导读、书籍清单；
- 一个 POST 接口 `/api/ask`；
- 内部复用 content.py / rag.py / llm.py / storage.py。

启动： python server.py [--port 8501]
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))  # 便携版 Python 的 ._pth 不会自动加脚本目录

WEB = BASE / "web"
INDEX = BASE / "data" / "kb" / "chunks.jsonl"
DB = BASE / "data" / "app.db"

_retriever = None
_store = None


def get_retriever():
    """索引只加载一次，常驻内存（2000 块的 BM25 约 280ms）。"""
    global _retriever
    if _retriever is None:
        import rag

        _retriever = rag.Retriever.from_jsonl(INDEX)
    return _retriever


def get_store():
    global _store
    if _store is None:
        import storage

        _store = storage.Store(DB)
    return _store


# ---------------------------------------------------------------- 文本渲染
_CITE = re.compile(r"\[(\d{1,2})\]")


def render_markdown(text: str) -> str:
    """把导读用的极简 Markdown 转成 HTML。

    只支持 `##` 小标题、`- ` 列表、`**粗体**`、`[n]` 出处标注。
    先做 HTML 转义再套标签，避免模型输出里的尖括号变成可执行代码。
    """
    safe = html.escape(text or "", quote=False)
    lines = safe.splitlines()
    out: list[str] = []
    in_list = False

    def close_list() -> None:
        nonlocal in_list
        if in_list:
            out.append("</ul>")
            in_list = False

    for raw in lines:
        line = raw.strip()
        if not line:
            close_list()
            continue
        if line.startswith("## "):
            close_list()
            out.append(f"<h4>{line[3:].strip()}</h4>")
        elif line.startswith("# "):
            close_list()
            out.append(f"<h4>{line[2:].strip()}</h4>")
        elif line.startswith(("- ", "* ")):
            if not in_list:
                out.append("<ul>")
                in_list = True
            out.append(f"<li>{line[2:].strip()}</li>")
        else:
            close_list()
            out.append(f"<p>{line}</p>")

    close_list()
    result = "".join(out)
    result = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", result)
    result = _CITE.sub(r'<span class="cite">[\1]</span>', result)
    return result


# ---------------------------------------------------------------- 业务
def list_books() -> list[dict]:
    """按书名聚合卡片数量，供「典籍」区展示书脊。"""
    retriever = get_retriever()
    grouped: dict[str, list] = {}
    for chunk in retriever.chunks:
        label = chunk.source_label.split(" · 第")[0]
        grouped.setdefault(label, []).append(chunk)

    books = [
        {
            "title": name,
            "chunks": len(items),
            "chars": sum(len(c.text) for c in items),
        }
        for name, items in grouped.items()
    ]
    books.sort(key=lambda b: b["chars"], reverse=True)
    return books


def list_topics() -> list[dict]:
    import content

    done = get_store().list_articles()
    return [
        {
            "slug": t.slug,
            "name": t.name,
            "emoji": t.emoji,
            "tagline": t.tagline,
            "docs": list(t.docs),
            "written": t.slug in done,
        }
        for t in content.TOPICS
    ]


def get_essay(slug: str) -> dict:
    """取栏目导读：有缓存直接给，没有就现场写一篇并入库。"""
    import content
    import llm

    topic = content.get_topic(slug)
    if topic is None:
        raise KeyError("没有这个栏目")

    store = get_store()
    article = store.get_article(slug)
    if article is None:
        retriever = get_retriever()
        context, sources = content.gather_context(retriever, topic)
        if not context:
            raise ValueError("资料里找不到与这个栏目相关的内容")

        llm.load_dotenv(BASE / ".env")
        parts: list[str] = []
        for kind, value in llm.stream_chat(
            content.build_article_messages(topic, context), temperature=0.4
        ):
            if kind == "content":
                parts.append(str(value))
        text = "".join(parts).strip()
        if not text:
            raise ValueError("模型没有返回内容")

        cfg = llm.get_config()
        store.save_article(slug, topic.name, text, sources, cfg["model"])
        article = store.get_article(slug)

    return {
        "slug": slug,
        "name": topic.name,
        "emoji": topic.emoji,
        "tagline": topic.tagline,
        "html": render_markdown(article["content"]),
        "sources": article["sources"],
        "created_at": article["created_at"],
        "model": article["model"],
    }


def get_excerpt(name: str, count: int = 2) -> dict:
    """取某本书的几段原文，供书脊点击后预览。"""
    retriever = get_retriever()
    picked = []
    for chunk in retriever.chunks:
        label = chunk.source_label.split(" · 第")[0]
        if label != name:
            continue
        text = chunk.text.strip()
        if len(text) < 60:
            continue
        picked.append({"text": text[:320], "label": chunk.source_label})
        if len(picked) >= count:
            break

    if not picked:
        raise KeyError("没有这本书")

    total = sum(1 for c in retriever.chunks if c.source_label.split(" · 第")[0] == name)
    return {"title": name, "chunks": total, "excerpts": picked}


def answer_question(question: str, k: int = 4) -> dict:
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


# ---------------------------------------------------------------- HTTP
class Handler(SimpleHTTPRequestHandler):
    server_version = "SidereaNocte/1.1"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(WEB), **kwargs)

    def _json(self, code: int, payload: dict) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        path = parsed.path

        try:
            if path == "/api/topics":
                self._json(200, {"topics": list_topics()})
                return
            if path == "/api/books":
                self._json(200, {"books": list_books()})
                return
            if path == "/api/excerpt":
                name = (parse_qs(parsed.query).get("title") or [""])[0]
                if not name:
                    self._json(400, {"error": "缺少 title"})
                    return
                self._json(200, get_excerpt(name))
                return
            if path == "/api/essay":
                slug = (parse_qs(parsed.query).get("slug") or [""])[0]
                if not slug:
                    self._json(400, {"error": "缺少 slug"})
                    return
                self._json(200, get_essay(slug))
                return
        except KeyError as exc:
            self._json(404, {"error": str(exc).strip("'\"")})
            return
        except FileNotFoundError:
            self._json(503, {"error": "知识库索引不存在，先运行 build_index.py"})
            return
        except Exception as exc:  # 任何后端异常都变成一句人话
            self._json(503, {"error": f"典籍库出错了：{exc}"})
            return

        super().do_GET()

    def do_POST(self) -> None:  # noqa: N802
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
        except Exception as exc:
            message = str(exc) or type(exc).__name__
            self._json(503, {"error": f"典籍库读不了：{message}"})

    def log_message(self, fmt: str, *args) -> None:
        """静态资源不刷屏，只记录接口调用和错误。

        fmt 里的 %s 可能传入 HTTPStatus 之类的非字符串对象，
        所以先整体格式化再判断。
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
    print(f"  知识库    {'已找到' if INDEX.is_file() else '缺失（问卜与典籍将不可用）'}")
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
