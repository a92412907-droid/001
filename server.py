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
import os
import re
import sys
import urllib.request
from datetime import date as date_cls, datetime, timedelta, timezone
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlparse

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))  # 便携版 Python 的 ._pth 不会自动加脚本目录

WEB = BASE / "web"
INDEX = BASE / "data" / "kb" / "chunks.jsonl"
DB = BASE / "data" / "app.db"

_retriever = None
_store = None


def _bootstrap_retriever():
    """线上部署通常没有 data/kb（索引被 gitignore）。用仓库自带的示例资料兜底，
    保证问卜和典籍区能跑起来，而不是直接 503。

    data/sample/ 下每个 .md 当作一本书，标题取文件里的一级标题。
    """
    import rag

    folder = BASE / "data" / "sample"
    samples = sorted(folder.glob("*.md")) if folder.is_dir() else []
    if not samples:
        # 兼容老的单文件布局
        legacy = folder / "demo.md"
        samples = [legacy] if legacy.is_file() else []
    if not samples:
        raise FileNotFoundError("知识库索引不存在，先运行 build_index.py")

    from build_index import split_text

    chunks = []
    for path in samples:
        text = path.read_text(encoding="utf-8")
        title = path.stem
        for line in text.splitlines():
            if line.startswith("# "):
                title = line[2:].strip()
                break
        chunks.extend(
            rag.Chunk(text=piece, doc_name=path.name, title=title)
            for piece in split_text(text, 420, 60)
        )
    if not chunks:
        raise FileNotFoundError("示例资料是空的")
    print(
        f"  [提示] 未找到正式索引，已用示例资料临时建库"
        f"（{len(samples)} 份资料 / {len(chunks)} 块）",
        file=sys.stderr,
    )
    return rag.Retriever(chunks)


def get_retriever():
    """索引只加载一次，常驻内存（2000 块的 BM25 约 280ms）。"""
    global _retriever
    if _retriever is None:
        import rag

        try:
            _retriever = rag.Retriever.from_jsonl(INDEX)
        except (FileNotFoundError, ValueError):
            _retriever = _bootstrap_retriever()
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


def _collect(messages: list[dict], temperature: float = 0.5) -> str:
    """跑一次模型调用并拼出全文。"""
    import llm

    llm.load_dotenv(BASE / ".env")
    parts: list[str] = []
    for kind, value in llm.stream_chat(messages, temperature=temperature):
        if kind == "content":
            parts.append(str(value))
    return "".join(parts).strip()


FOLLOWUP_SYSTEM = """你是神秘学站点的编辑。根据用户的问题和刚才的回答，
给出 3 个「你可能还想了解」的追问，要求：
1. 每个不超过 18 个字；
2. 是用户会真的想接着问的下一句，不是知识点罗列；
3. 只输出 3 行纯文本，不要编号、不要引号、不要解释。"""


def suggest_followups(question: str, answer: str) -> list[str]:
    """生成延伸问题。失败时退回模板，不能让主流程挂掉。"""
    try:
        text = _collect(
            [
                {"role": "system", "content": FOLLOWUP_SYSTEM},
                {"role": "user", "content": f"问题：{question}\n\n回答：{answer[:400]}"},
            ],
            temperature=0.8,
        )
        lines = [ln.strip(" -·0123456789.、") for ln in text.splitlines() if ln.strip()]
        clean = [ln for ln in lines if 4 <= len(ln) <= 30][:3]
        if len(clean) == 3:
            return clean
    except Exception:
        pass
    return [
        "这个说法出自哪本书",
        "有没有相反的观点",
        "如果我想深入了解该看什么",
    ]


TAROT_SYSTEM = """你是「子夜星台」的塔罗解读师，风格克制、具体、不说套话。

规则：
1. 结合用户的问题与牌阵中每张牌的位置逐张说，不要只做通用牌义复述；
2. 牌与牌之间要有联系，指出它们在讲同一个故事的哪一段；
3. 逆位不是「坏」，而是能量的另一种走向，要解释清楚；
4. 总长 350–500 字，中文，可用小标题；
5. 结尾用一句话把话题打开，邀请对方补充信息（不要写"如需深入请付费"这类硬广）。"""


def tarot_reading(spread: str, question: str, cards: list[dict]) -> dict:
    if not cards:
        raise ValueError("没有抽到牌")

    lines = []
    for card in cards:
        position = card.get("position") or "牌位"
        orient = "逆位" if card.get("reversed") else "正位"
        meaning = card.get("mean") or ""
        lines.append(f"- {position}：{card.get('name')}（{orient}）{meaning}")

    user = (
        f"牌阵：{spread}\n"
        f"问题：{question or '（没有具体问题，做一次开放式解读）'}\n"
        f"抽到的牌：\n" + "\n".join(lines)
    )
    text = _collect(
        [{"role": "system", "content": TAROT_SYSTEM}, {"role": "user", "content": user}],
        temperature=0.75,
    )
    if not text:
        raise ValueError("模型没有返回内容")
    return {"reading": text}


ASTRO_SYSTEM = """你是占星师，风格克制、具体、不宿命论。

规则：
1. 只依据给出的星盘事实说话，不要编造没有给出的落座或相位；
2. 合盘解读要落到「互动模式」上：谁更容易主动、分歧通常发生在哪、能互补在哪；
3. 不要下「一定会分手/一定能成」这类判断；
4. 400–550 字，中文，可分小标题；
5. 结尾邀请对方补充关系背景，语气自然。"""


BIZ_TZ = timezone(timedelta(hours=8), "UTC+8")
BIRTH_DATE_MAX_AHEAD = 2  # 出生日期最晚可填到后天（含）


def latest_birth_day(now: datetime | None = None) -> date_cls:
    """出生日期上限：按东八区日历，今天 + 2 天（含后天）。

    前端 web/dates.js 用同一口径计算，两处必须一致。
    这里再校验一次，因为前端限制可以被直接调接口绕过。
    """
    ref = now if now is not None else datetime.now(BIZ_TZ)
    if ref.tzinfo is None:
        ref = ref.replace(tzinfo=BIZ_TZ)
    return ref.astimezone(BIZ_TZ).date() + timedelta(days=BIRTH_DATE_MAX_AHEAD)


def astro_analysis(payload: dict) -> dict:
    import astro as astro_mod

    def parse_person(key: str) -> dict:
        raw = payload.get(key) or {}
        raw_date = str(raw.get("date") or "").strip()
        try:
            year, month, day = (int(x) for x in raw_date.split("-"))
            birth = date_cls(year, month, day)
        except (ValueError, TypeError):
            raise ValueError(f"{key} 的生日格式应为 YYYY-MM-DD")

        limit = latest_birth_day()
        if birth > limit:
            raise ValueError(f"{key} 的生日不能晚于 {limit.isoformat()}（含后天）")

        clock = str(raw.get("time") or "12:00")
        try:
            hour, minute = (int(x) for x in clock.split(":")[:2])
        except (ValueError, TypeError):
            raise ValueError(f"{key} 的出生时间格式应为 HH:MM")

        tz = float(raw.get("tz") or 8)
        city = str(raw.get("city") or "北京")
        return astro_mod.build_chart(year, month, day, hour, minute, tz, city)

    chart_a = parse_person("a")
    chart_b = parse_person("b")
    syn = astro_mod.synastry(chart_a, chart_b)

    def brief(chart: dict) -> str:
        bt = chart["big_three"]
        parts = [
            f"太阳{bt['sun']['name']}{bt['sun']['degree']}°、"
            f"月亮{bt['moon']['name']}{bt['moon']['degree']}°、"
            f"上升{bt['rising']['name']}{bt['rising']['degree']}°"
        ]
        for body in chart["detail"]:
            if body["name"] in ("水星", "金星", "火星"):
                parts.append(f"{body['name']}{body['sign']}{body['degree']}°第{body['house']}宫")
        return "；".join(parts)

    aspect_text = "\n".join(
        f"- {item['a']}（A）与 {item['b']}（B）{item['type']}，容许度 {item['orb']}°"
        for item in syn["highlights"][:8]
    ) or "- 没有明显的主要相位"

    user = (
        f"A 的星盘：{brief(chart_a)}\n"
        f"B 的星盘：{brief(chart_b)}\n"
        f"交叉主要相位：\n{aspect_text}\n"
        f"合盘评分（内部参考，不要直接报数字）：{syn['score']}/100"
    )
    text = _collect(
        [{"role": "system", "content": ASTRO_SYSTEM}, {"role": "user", "content": user}],
        temperature=0.6,
    )
    if not text:
        raise ValueError("模型没有返回内容")

    return {
        "a": {
            "detail": chart_a["detail"],
            "big_three": chart_a["big_three"],
            "asc": chart_a["asc"],
            "cusps": chart_a["cusps"],
            "bodies": chart_a["bodies"],
        },
        "b": {
            "detail": chart_b["detail"],
            "big_three": chart_b["big_three"],
            "asc": chart_b["asc"],
            "cusps": chart_b["cusps"],
            "bodies": chart_b["bodies"],
        },
        "synastry": {
            "score": syn["score"],
            "count": syn["count"],
            "highlights": syn["highlights"],
        },
        "reading": text,
    }


def health() -> dict:
    """线上排障用：告诉调用方「Key 配没配上、知识库用的哪份」，不泄露密钥本身。"""
    import llm

    llm.load_dotenv(BASE / ".env")  # 本地靠 .env，线上靠环境变量
    cfg = llm.get_config()
    key = cfg["api_key"]
    hint = f"{key[:5]}…{key[-4:]}" if len(key) > 12 else ""

    try:
        stats = get_retriever().stats
        source = "正式索引" if INDEX.is_file() else "示例兜底"
    except Exception:
        stats, source = {}, "不可用"

    return {
        "ok": True,
        "api_key_configured": bool(key),
        "key_hint": hint,
        "base": cfg["base_url"],
        "model": cfg["model"],
        "index": {
            "chunks": stats.get("chunks"),
            "docs": stats.get("docs"),
            "source": source,
        },
        "lead_webhook_configured": bool(_webhook_url()),
        "lead_email_configured": _email_ready(_email_config()),
    }


class ServiceError(Exception):
    """可预期的后端失败（外部推送失败），文案直接给前端看。"""


class NotConfigured(ServiceError):
    """一个通知通道都没配。"""


LEAD_WEBHOOK_ENV = "LEAD_WEBHOOK"


def _webhook_url() -> str:
    import llm

    llm.load_dotenv(BASE / ".env")
    return os.getenv(LEAD_WEBHOOK_ENV, "").strip()


def _email_config() -> dict:
    """QQ 邮箱 / 163 / 任意 SMTP 都能用，默认按 QQ 邮箱的参数来。"""
    import llm

    llm.load_dotenv(BASE / ".env")
    return {
        "to": os.getenv("LEAD_EMAIL_TO", "").strip(),
        "host": (os.getenv("LEAD_SMTP_HOST") or "smtp.qq.com").strip(),
        "port": int(os.getenv("LEAD_SMTP_PORT") or 465),
        "user": os.getenv("LEAD_SMTP_USER", "").strip(),
        "password": os.getenv("LEAD_SMTP_PASS", "").strip(),
    }


def _email_ready(cfg: dict) -> bool:
    return bool(cfg["to"] and cfg["user"] and cfg["password"])


def send_email(cfg: dict, subject: str, text: str, timeout: float = 10.0) -> None:
    import smtplib
    from email.header import Header
    from email.mime.text import MIMEText
    from email.utils import formataddr

    msg = MIMEText(text, "plain", "utf-8")
    msg["Subject"] = Header(subject, "utf-8")
    msg["From"] = formataddr((str(Header("子夜星台", "utf-8")), cfg["user"]))
    msg["To"] = cfg["to"]

    if cfg["port"] == 465:
        server = smtplib.SMTP_SSL(cfg["host"], cfg["port"], timeout=timeout)
    else:
        server = smtplib.SMTP(cfg["host"], cfg["port"], timeout=timeout)
        server.starttls()

    try:
        server.login(cfg["user"], cfg["password"])
        server.sendmail(cfg["user"], [cfg["to"]], msg.as_string())
    finally:
        try:
            server.quit()
        except Exception:
            pass


def notify(text: str) -> str:
    """把一条通知推出去，返回实际用上的通道（webhook / email）。"""
    url = _webhook_url()
    cfg = _email_config()
    has_email = _email_ready(cfg)
    if not url and not has_email:
        raise NotConfigured("还没配置通知通道")

    delivered: list[str] = []
    errors: list[str] = []

    if url:
        try:
            post_webhook(url, text)
            delivered.append("webhook")
        except ServiceError as exc:
            errors.append(str(exc))

    if has_email:
        try:
            send_email(cfg, text.splitlines()[0], text)
            delivered.append("email")
        except Exception as exc:
            sys.stderr.write(f"[email] {cfg['host']} -> {exc}\n")
            errors.append("邮件没发出去")

    if not delivered:
        raise ServiceError(errors[0] if errors else "通知没发出去，请再试一次")
    return ",".join(delivered)


def _webhook_body(url: str, text: str) -> dict:
    """按接收端的习惯拼 payload：企业微信 / 飞书 / 通用。"""
    host = urlparse(url).netloc
    if "qyapi.weixin.qq.com" in host:  # 企业微信群机器人
        return {"msgtype": "text", "text": {"content": text}}
    if "feishu.cn" in host or "larkoffice.com" in host:  # 飞书自定义机器人
        return {"msg_type": "text", "content": {"text": text}}
    return {"text": text}  # 通用：只认一个 text 字段


def _push_request(url: str, text: str) -> tuple[bytes, str]:
    """按接收端把一条通知拼成 (body, content_type)。

    同一个 LEAD_WEBHOOK 变量同时支持：企业微信 / 飞书 / Server酱 / Bark / ntfy，
    靠域名识别，用户只需要粘一个地址。
    """
    host = urlparse(url).netloc.lower()
    title = text.splitlines()[0][:32]

    if "sctapi.ftqq.com" in host:  # Server酱：表单，字段名是 title/desp
        return urlencode({"title": title, "desp": text}).encode(), \
            "application/x-www-form-urlencoded"

    if "day.app" in host or "bark" in host:  # Bark（iOS）：JSON
        return json.dumps({"title": title, "body": text}, ensure_ascii=False).encode(), \
            "application/json; charset=utf-8"

    if "ntfy.sh" in host:  # ntfy：正文就是全文，标题走不了 header（中文放不进去）
        return text.encode("utf-8"), "text/plain; charset=utf-8"

    # 企业微信 / 飞书 / 通用 webhook
    return json.dumps(_webhook_body(url, text), ensure_ascii=False).encode(), "application/json"


def post_webhook(url: str, text: str, timeout: float = 8.0) -> None:
    body, content_type = _push_request(url, text)
    req = urllib.request.Request(
        url, data=body, headers={"Content-Type": content_type}, method="POST"
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", "replace")
            if not 200 <= resp.status < 300:
                raise ServiceError("通知没发出去，请再试一次")
    except ServiceError:
        raise
    except Exception as exc:
        # 细节留给服务端日志，别把 urlopen 的错误码丢到访客脸上
        sys.stderr.write(f"[webhook] {url} -> {exc}\n")
        raise ServiceError("通知没发出去，请再试一次")

    # Server酱 出错时也回 HTTP 200，业务码藏在正文里，得看一眼
    if "sctapi.ftqq.com" in urlparse(url).netloc.lower():
        try:
            payload = json.loads(raw)
        except ValueError:
            payload = {}
        if payload.get("code") != 0:
            sys.stderr.write(f"[serverchan] {raw[:200]}\n")
            raise ServiceError("推送没成功，检查一下 Server酱 的额度是否用完")


def booking(payload: dict) -> dict:
    """预约表单：校验 → 推送到 LEAD_WEBHOOK → 本地留一份底。

    容器里的 SQLite 不持久，所以真正的收件通道是 webhook，
    本地留底只为开发时排查，失败也不影响返回。
    """
    name = str(payload.get("name") or "").strip()
    if not name:
        raise ValueError("请填一个称呼")
    if len(name) > 40:
        raise ValueError("称呼太长了")

    contact = str(payload.get("contact") or "").strip()
    if len(contact) < 4:
        raise ValueError("请填一个能联系到你的微信或手机号")

    raw_date = str(payload.get("date") or "").strip()
    try:
        year, month, day = (int(x) for x in raw_date.split("-"))
        birth = date_cls(year, month, day)
    except (ValueError, TypeError):
        raise ValueError("出生日期格式应为 YYYY-MM-DD")

    limit = latest_birth_day()
    if birth > limit:
        raise ValueError(f"出生日期不能晚于 {limit.isoformat()}（含后天）")

    clock = str(payload.get("time") or "").strip()
    if clock:
        try:
            hour, minute = (int(x) for x in clock.split(":")[:2])
            datetime(2000, 1, 1, hour, minute)
        except (ValueError, TypeError):
            raise ValueError("出生时间格式应为 HH:MM")

    place = str(payload.get("place") or "").strip()[:40]
    topic = str(payload.get("topic") or "").strip()[:40]
    note = str(payload.get("msg") or "").strip()[:500]

    when = birth.isoformat() + (f" {clock}" if clock else "")
    lines = [
        "【新预约】子夜星台",
        f"称呼：{name}",
        f"联系：{contact}",
        f"出生：{when}" + (f" · {place}" if place else ""),
        f"方向：{topic or '未选'}",
    ]
    if note:
        lines.append(f"想说的话：{note}")
    lines.append(f"提交时间：{datetime.now(BIZ_TZ):%Y-%m-%d %H:%M}（北京时间）")

    try:
        notify("\n".join(lines))
    except NotConfigured:
        raise ServiceError("预约通道还没开通，请先通过其他方式联系我们")

    try:  # 留底属于锦上添花，不因为它失败就让用户重填
        get_store().add_lead(
            contact=contact,
            name=name,
            intent=topic,
            source="booking",
            payload={
                "date": birth.isoformat(),
                "time": clock,
                "place": place,
                "msg": note,
            },
        )
    except Exception:
        pass

    return {"ok": True, "name": name}


def save_lead(payload: dict) -> dict:
    """结果页的「留个联系方式」：先入库，再推一条到 LEAD_WEBHOOK。

    容器里的库不持久，所以配了通道就以通道成功为准；
    没配通道时只在本地入库，返回 ``notified=False``。
    """
    contact = str(payload.get("contact") or "").strip()
    if len(contact) < 4:
        raise ValueError("请填写微信号或手机号")

    name = str(payload.get("name") or "").strip()[:40]
    intent = str(payload.get("intent") or "").strip()[:80]
    source = str(payload.get("source") or "site").strip()[:40]
    note = str(payload.get("note") or "").strip()[:500]

    lead_id = get_store().add_lead(
        contact=contact,
        name=name,
        intent=intent,
        source=source,
        payload={"note": note},
    )

    url = _webhook_url()
    if not url and not _email_ready(_email_config()):
        return {"ok": True, "id": lead_id, "notified": False}

    lines = ["【新留资】子夜星台", f"方式：{contact}"]
    if name:
        lines.append(f"称呼：{name}")
    lines.append(f"来源：{source}")
    if intent:
        lines.append(f"想做：{intent}")
    if note:
        lines.append(f"备注：{note}")
    lines.append(f"时间：{datetime.now(BIZ_TZ):%Y-%m-%d %H:%M}（北京时间）")

    delivered = notify("\n".join(lines))
    return {"ok": True, "id": lead_id, "notified": delivered}


def answer_question(question: str, k: int = 4) -> dict:
    import llm
    import rag

    llm.load_dotenv(BASE / ".env")
    retriever = get_retriever()
    hits = retriever.search(question, k=k)

    if not hits:
        return {
            "answer": "典籍里没有找到与此相关的记载。",
            "sources": [],
            "suggestions": ["换一种问法试试", "这本书主要讲了什么", "有哪些相关的栏目"],
        }

    context, sources = rag.build_context(hits, max_chars=2200)
    messages = rag.build_messages(question, context)

    parts: list[str] = []
    for kind, value in llm.stream_chat(messages, temperature=0.4):
        if kind == "content":
            parts.append(str(value))

    answer = "".join(parts).strip()
    return {
        "answer": answer,
        "sources": sources,
        "suggestions": suggest_followups(question, answer),
    }


# ---------------------------------------------------------------- HTTP
class Handler(SimpleHTTPRequestHandler):
    server_version = "SidereaNocte/1.1"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(WEB), **kwargs)

    def end_headers(self) -> None:
        # 页面与脚本强制重新校验，避免改了代码浏览器还拿旧的
        if self.path.endswith((".html", ".js", ".css")):
            self.send_header("Cache-Control", "no-cache")
        super().end_headers()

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
            if path == "/api/health":
                self._json(200, health())
                return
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

    def _read_json(self) -> dict | None:
        try:
            length = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(length) if length else b"{}"
            decoded = json.loads(raw.decode("utf-8") or "{}")
            return decoded if isinstance(decoded, dict) else None
        except (ValueError, UnicodeDecodeError):
            return None

    def do_POST(self) -> None:  # noqa: N802
        path = self.path.split("?", 1)[0]
        handlers = {
            "/api/ask": self._handle_ask,
            "/api/tarot": self._handle_tarot,
            "/api/astro": self._handle_astro,
            "/api/lead": self._handle_lead,
            "/api/booking": self._handle_booking,
        }
        handler = handlers.get(path)
        if handler is None:
            self._json(404, {"error": "没有这个接口"})
            return

        payload = self._read_json()
        if payload is None:
            self._json(400, {"error": "请求格式不对"})
            return

        try:
            status, body = handler(payload)
        except ValueError as exc:
            status, body = 400, {"error": str(exc)}
        except ServiceError as exc:
            status, body = 503, {"error": str(exc)}
        except KeyError as exc:
            status, body = 400, {"error": str(exc).strip("'\"")}
        except FileNotFoundError:
            status, body = 503, {"error": "知识库索引不存在，先运行 build_index.py"}
        except Exception as exc:  # 任何后端异常都变成一句人话
            status, body = 503, {"error": f"服务出错了：{exc}"}

        self._json(status, body)

    def _handle_ask(self, payload: dict) -> tuple[int, dict]:
        question = str(payload.get("question") or "").strip()
        if not question:
            raise ValueError("问题不能为空")
        return 200, answer_question(question[:200])

    def _handle_tarot(self, payload: dict) -> tuple[int, dict]:
        cards = payload.get("cards") or []
        if not isinstance(cards, list):
            raise ValueError("cards 应该是数组")
        return 200, tarot_reading(
            str(payload.get("spread") or "塔罗"), str(payload.get("question") or ""), cards
        )

    def _handle_astro(self, payload: dict) -> tuple[int, dict]:
        return 200, astro_analysis(payload)

    def _handle_lead(self, payload: dict) -> tuple[int, dict]:
        return 200, save_lead(payload)

    def _handle_booking(self, payload: dict) -> tuple[int, dict]:
        return 200, booking(payload)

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
    # 云平台（Render/Railway 等）通过 PORT 注入端口，并要求绑 0.0.0.0
    env_port = os.getenv("PORT")
    parser.add_argument("--port", type=int, default=int(env_port or 8501))
    parser.add_argument("--host", default="0.0.0.0" if env_port else "127.0.0.1")
    args = parser.parse_args(argv)

    if not (WEB / "index.html").is_file():
        print(f"找不到页面：{WEB / 'index.html'}", file=sys.stderr)
        return 1

    server = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"  子夜星台  http://{args.host}:{args.port}")
    print(f"  页面目录  {WEB}")
    print(f"  知识库    {'已找到' if INDEX.is_file() else '缺失，将用示例资料兜底'}")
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
