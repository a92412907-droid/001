"""站点各页面的渲染。

界面代码集中在这里，`app.py` 只负责路由和侧边栏——
这样加一个页面只是多写一个 `render_xxx`，不用动其他地方。
"""

from __future__ import annotations

import time
from dataclasses import dataclass

import streamlit as st

import content as content_mod
import export
import rag
import storage
import theme
from llm import LLMError, stream_chat


@dataclass
class Ctx:
    """一次渲染需要的全部依赖，由 app.py 组装后传进来。"""

    store: storage.Store | None
    retriever: rag.Retriever | None
    model: str
    temperature: float
    system_prompt: str
    top_k: int
    use_kb: bool
    api_ready: bool


# ---------------------------------------------------------------- 公共零件
def hero(title: str, subtitle: str, kicker: str = "") -> None:
    st.markdown(
        f"""
        <div class="hero">
          <div class="kicker">{f'&#10022; {kicker} &#10022;' if kicker else '&#10022;'}</div>
          <h1>{title}</h1>
          <p>{subtitle}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def source_panel(sources: list[dict], label: str = "引用来源") -> None:
    if not sources:
        return
    with st.expander(f"📚 {label}（{len(sources)} 段）"):
        for item in sources:
            score = item.get("score", 0)
            score_text = f"{score:.3f}" if score < 1 else f"{score:.2f}"
            st.markdown(f"**[{item.get('index')}]** {item.get('label', '')} · 相关度 {score_text}")
            preview = str(item.get("preview", ""))
            if preview:
                st.caption(preview + "…")


# ---------------------------------------------------------------- 首页
def render_home(ctx: Ctx) -> None:
    stats = ctx.retriever.stats if ctx.retriever else {"chunks": 0, "docs": 0}
    done = ctx.store.list_articles() if ctx.store else {}

    hero(
        "秘苑",
        "一座用十本旧书搭起来的神秘学图书馆。资料只来自本库，每个说法都标出处。",
        kicker="MYSTICA · 私人知识库",
    )

    col1, col2, col3 = st.columns(3)
    for column, (value, label) in zip(
        (col1, col2, col3),
        (
            (f"{stats['docs']}", "藏书 / BOOKS"),
            (f"{stats['chunks']:,}", "知识卡片 / CARDS"),
            (f"{len(done)}/{len(content_mod.TOPICS)}", "已撰导读 / ESSAYS"),
        ),
    ):
        column.markdown(theme.stat_card(value, label), unsafe_allow_html=True)

    st.markdown("")

    st.markdown("### 栏目")

    columns = st.columns(2)
    for index, topic in enumerate(content_mod.TOPICS):
        with columns[index % 2]:
            with st.container(border=True):
                state = "已撰写" if topic.slug in done else "待生成"
                dot = "dot on" if topic.slug in done else "dot"
                st.markdown(
                    f'<div class="card-head"><span class="emoji">{topic.emoji}</span>'
                    f'<span class="name">{topic.name}</span>'
                    f'<span class="pill"><i class="{dot}"></i>{state}</span></div>'
                    f'<div class="card-tag">{topic.tagline}</div>'
                    + (
                        f'<div class="card-meta">取材 · {" · ".join(topic.docs)}</div>'
                        if topic.docs
                        else ""
                    ),
                    unsafe_allow_html=True,
                )
                if st.button("进入栏目 →", key=f"open-{topic.slug}"):
                    st.session_state.page = topic.slug
                    st.rerun()

    st.markdown("### 试试这些")
    samples = ["阳宅的大门朝向有什么讲究", "小五芒星仪式怎么开始", "召唤天使需要准备什么", "诅咒真的存在吗"]
    cols = st.columns(2)
    for index, sample in enumerate(samples):
        if cols[index % 2].button(sample, key=f"sample-{index}", use_container_width=True):
            st.session_state.page = "chat"
            st.session_state.pending_question = sample
            st.rerun()


# ---------------------------------------------------------------- 栏目页
def render_topic(ctx: Ctx, topic: content_mod.Topic) -> None:
    hero(f"{topic.emoji} {topic.name}", topic.tagline, kicker="栏目")
    if topic.docs:
        st.caption("主要取材：" + " · ".join(topic.docs))

    article = ctx.store.get_article(topic.slug) if ctx.store else None

    if article:
        st.markdown(article["content"])
        source_panel(article.get("sources", []))
        st.caption(f"撰写于 {article.get('created_at', '')[:16].replace('T', ' ')} · 模型 {article.get('model', '')}")
        if st.button("🔄 重新撰写", key=f"regen-{topic.slug}"):
            if ctx.store:
                ctx.store.delete_article(topic.slug)
            st.rerun()
        return

    # 首次访问：现场生成一篇，生成后永久缓存，不会每次都花钱
    if not ctx.api_ready:
        st.info("需要先配置 API Key，才能生成导读。")
        return
    if ctx.retriever is None:
        st.info("还没有知识库索引，先运行 build_index.py。")
        return

    context, sources = content_mod.gather_context(ctx.retriever, topic)
    if not context:
        st.warning("资料里找不到与这个栏目相关的内容。")
        return

    st.caption("首次访问需要现场撰写，约 3~8 秒，之后会存下来不再重复生成。")
    messages = content_mod.build_article_messages(topic, context)
    box = st.empty()
    parts: list[str] = []
    try:
        with st.spinner("正在翻书…"):
            for kind, value in stream_chat(messages, model=ctx.model, temperature=0.4):
                if kind == "content":
                    parts.append(str(value))
                    box.markdown("".join(parts) + "▌")
    except LLMError as exc:
        box.empty()
        st.error(str(exc))
        return

    text = "".join(parts).strip()
    box.markdown(text)
    if ctx.store:
        ctx.store.save_article(topic.slug, topic.name, text, sources, ctx.model)
    source_panel(sources)
    st.success("已保存，下次进来直接显示。")


# ---------------------------------------------------------------- 检索
def render_search(ctx: Ctx) -> None:
    hero("🔍 全库检索", "在你那十本书的两千张卡片里搜，直接看原文。", kicker="SEARCH")

    if ctx.retriever is None:
        st.info("还没有知识库索引。")
        return

    query = st.text_input("关键词", placeholder="例如：灶台、天使、五芒星", label_visibility="collapsed")
    top_k = st.slider("结果条数", 3, 20, 8)

    if not query.strip():
        st.caption("输入关键词后回车。检索是按字面匹配的，换个说法可能就搜不到。")
        return

    hits = ctx.retriever.search(query, k=top_k)
    if not hits:
        st.warning("没有匹配的原文。试试更短、更常见的词。")
        return

    st.caption(f"命中 {len(hits)} 段")
    for chunk, score in hits:
        with st.container(border=True):
            st.markdown(f"**{chunk.source_label}**")
            body = chunk.text.strip()
            st.markdown(body[:520] + ("…" if len(body) > 520 else ""))
            st.caption(f"相关度 {score:.2f}")


# ---------------------------------------------------------------- 藏书
def render_books(ctx: Ctx) -> None:
    hero("📚 藏书", "这十本书构成了这个站点全部的知识来源。", kicker="LIBRARY")

    if ctx.retriever is None:
        st.info("还没有知识库索引。")
        return

    grouped: dict[str, list[rag.Chunk]] = {}
    for chunk in ctx.retriever.chunks:
        grouped.setdefault(chunk.source_label.split(" · 第")[0], []).append(chunk)

    ordered = sorted(grouped.items(), key=lambda pair: len(pair[1]), reverse=True)

    for name, chunks in ordered:
        with st.container(border=True):
            st.markdown(f"**{name}**")
            st.caption(f"{len(chunks)} 张卡片 · 约 {sum(len(c.text) for c in chunks):,} 字")

    st.markdown("---")
    names = [name for name, _ in ordered]
    chosen = st.selectbox("翻阅一本", names)
    chunks = grouped.get(chosen, [])
    page_size = 5
    total_pages = max(1, (len(chunks) + page_size - 1) // page_size)
    page = st.number_input("页", min_value=1, max_value=total_pages, value=1, step=1)

    for chunk in chunks[(page - 1) * page_size : page * page_size]:
        with st.container(border=True):
            st.caption(chunk.source_label)
            st.markdown(chunk.text.strip())


# ---------------------------------------------------------------- 问卜
def render_chat_sidebar(ctx: Ctx) -> None:
    """问卜页专用的侧边栏：会话列表、导出、历史搜索。"""
    st.markdown("#### 🗂 对话")

    conversations = ctx.store.list_conversations() if ctx.store else []
    if conversations:
        labels = {c["id"]: f"{c['title']}（{c['messages']} 条）" for c in conversations}
        ids = [c["id"] for c in conversations]
        current = st.session_state.get("conversation_id")
        if current not in ids:
            current = ids[0]
            st.session_state.conversation_id = current
        chosen = st.selectbox(
            "历史对话",
            ids,
            index=ids.index(current),
            format_func=lambda cid: labels.get(cid, str(cid)),
            label_visibility="collapsed",
        )
        st.session_state.conversation_id = chosen

    col_new, col_del = st.columns(2)
    if col_new.button("➕ 新对话", use_container_width=True):
        st.session_state.conversation_id = None
        st.rerun()
    if conversations and col_del.button("🗑️ 删除", use_container_width=True):
        if st.session_state.get("conversation_id") and ctx.store:
            ctx.store.delete_conversation(st.session_state.conversation_id)
        st.session_state.conversation_id = None
        st.rerun()

    current_id = st.session_state.get("conversation_id")
    if ctx.store and conversations and current_id:
        title = next((c["title"] for c in conversations if c["id"] == current_id), "对话")
        markdown = export.conversation_to_markdown(title, ctx.store.get_messages(current_id))
        st.download_button(
            "⬇️ 导出 Markdown",
            data=markdown.encode("utf-8"),
            file_name=f"{export.safe_filename(title)}.md",
            mime="text/markdown",
            use_container_width=True,
        )

    keyword = st.text_input("🔍 搜索历史", placeholder="关键词…")
    if keyword.strip():
        hits = ctx.store.search_messages(keyword, limit=10) if ctx.store else []
        if not hits:
            st.caption("没有匹配")
        for hit in hits:
            if st.button(
                f"{hit['title']} · {hit['snippet'][:24]}",
                key=f"hit-{hit['message_id']}",
                use_container_width=True,
            ):
                st.session_state.conversation_id = hit["conversation_id"]
                st.rerun()


def render_chat(ctx: Ctx) -> None:
    hero("💬 问卜", "向这座图书馆提问。资料里没有的，它会直接说没有。", kicker="ORACLE")

    if not ctx.api_ready:
        st.warning("还没配置 API Key。")
        return

    conversation_id = st.session_state.get("conversation_id")
    history = ctx.store.get_messages(conversation_id) if (ctx.store and conversation_id) else []

    for message in history:
        with st.chat_message(message["role"]):
            if message.get("reasoning"):
                with st.expander("查看思考过程"):
                    st.markdown(message["reasoning"])
            st.markdown(message["content"])
            source_panel(message.get("sources", []))

    if not history:
        st.caption("👋 对话会自动保存，左边可以切回历史。")

    pending = st.session_state.pop("pending_question", None)
    typed = st.chat_input("问点什么…")
    prompt = typed or pending
    if not prompt:
        return

    if ctx.store is not None and conversation_id is None:
        conversation_id = ctx.store.create_conversation(prompt.strip().splitlines()[0][:24])
        st.session_state.conversation_id = conversation_id

    if ctx.store is not None and conversation_id is not None:
        ctx.store.add_message(conversation_id, "user", prompt)

    with st.chat_message("user"):
        st.markdown(prompt)

    history = (
        ctx.store.get_messages(conversation_id)
        if (ctx.store and conversation_id)
        else [{"role": "user", "content": prompt}]
    )

    sources: list[dict] = []
    if ctx.use_kb and ctx.retriever is not None:
        hits = ctx.retriever.search(prompt, k=ctx.top_k)
        if hits:
            context, sources = rag.build_context(hits, max_chars=2400)
            payload = rag.build_messages(prompt, context, history=history[:-1])
            st.caption(f"🔍 检索到 {len(hits)} 段资料")
        else:
            payload = [{"role": "system", "content": ctx.system_prompt}]
            payload += [{"role": m["role"], "content": m["content"]} for m in history]
            st.warning("资料里没检索到相关内容，本次按普通对话回答。")
    else:
        payload = [{"role": "system", "content": ctx.system_prompt}] if ctx.system_prompt.strip() else []
        payload += [{"role": m["role"], "content": m["content"]} for m in history]

    with st.chat_message("assistant"):
        box = st.empty()
        reasoning_parts: list[str] = []
        answer_parts: list[str] = []
        usage: dict = {}
        started = time.perf_counter()

        try:
            for kind, value in stream_chat(payload, model=ctx.model, temperature=ctx.temperature):
                if kind == "reasoning":
                    reasoning_parts.append(str(value))
                    box.markdown("\n\n> 🧠 正在思考…\n\n" + "".join(reasoning_parts)[-1200:])
                elif kind == "content":
                    answer_parts.append(str(value))
                    box.markdown("".join(answer_parts) + "▌")
                elif kind == "usage":
                    usage = dict(value)  # type: ignore[arg-type]
        except LLMError as exc:
            box.empty()
            st.error(str(exc))
            return

        answer = "".join(answer_parts).strip()
        box.markdown(answer)
        elapsed = time.perf_counter() - started
        meta = f"{ctx.model} · {elapsed:.1f}s"
        if usage.get("total_tokens"):
            meta += f" · {usage['total_tokens']} tokens"
        st.caption(meta)

        reasoning = "".join(reasoning_parts).strip()
        if reasoning:
            with st.expander("查看思考过程"):
                st.markdown(reasoning)
        source_panel(sources)

    if ctx.store is not None and conversation_id is not None:
        ctx.store.add_message(
            conversation_id, "assistant", answer, reasoning=reasoning, sources=sources
        )
    st.rerun()
