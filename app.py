"""AI 对话助手 —— Streamlit 界面层。

职责只有三件事：渲染、交互、把用户的输入交给 llm / rag / storage 三个模块。
界面层不做网络请求，也不认识 HTTP 状态码。
"""

from __future__ import annotations

import os
import time
from pathlib import Path

import streamlit as st

import embeddings
import export
import rag
import storage
from llm import LLMError, get_config, load_dotenv, stream_chat

BASE_DIR = Path(__file__).resolve().parent

st.set_page_config(
    page_title="AI 对话助手",
    page_icon="💬",
    layout="centered",
)

# 配置优先级：环境变量 > .env 文件；Streamlit Cloud 上则来自 Secrets
load_dotenv(BASE_DIR / ".env")
for _key in ("API_KEY", "API_BASE", "CHAT_MODEL"):
    if not os.environ.get(_key):
        try:
            if _key in st.secrets:
                os.environ[_key] = str(st.secrets[_key])
        except Exception:  # 没有 secrets.toml 属于正常情况
            pass

cfg = get_config()
INDEX_PATH = BASE_DIR / os.getenv("RAG_INDEX", "data/kb/chunks.jsonl")
DB_PATH = BASE_DIR / os.getenv("CHAT_DB", "data/app.db")

DEFAULT_SYSTEM_PROMPT = "你是一个乐于助人的中文助手。回答准确、简洁，不确定时直接说明。"
MODELS = ["deepseek-chat", "deepseek-reasoner"]


@st.cache_resource(show_spinner="正在加载知识库…")
def load_retriever(path: str) -> rag.Retriever | None:
    """索引只建一次，之后常驻内存。建不起来就返回 None，界面据此禁用开关。

    向量化不是必需的：配了 EMBED_API_KEY 且向量文件存在时自动走高精度模式，
    否则退回 BM25，两种情况下界面都能用。
    """
    embedder = None
    if embeddings.available():
        try:
            embedder = embeddings.Embedder()
        except embeddings.EmbeddingError:
            embedder = None

    try:
        return rag.Retriever.from_jsonl(path, embedder=embedder)
    except (FileNotFoundError, ValueError):
        return None


@st.cache_resource(show_spinner=False)
def load_store(path: str) -> storage.Store:
    return storage.Store(path)


retriever = load_retriever(str(INDEX_PATH))

try:
    store: storage.Store | None = load_store(str(DB_PATH))
except Exception as exc:  # 数据库写不进去时不能让整个页面崩掉
    store = None
    st.error(f"会话数据库打不开：{exc}")

# ---------------------------------------------------------------- 会话状态
if "conversation_id" not in st.session_state:
    st.session_state.conversation_id = None

# ---------------------------------------------------------------- 侧边栏
with st.sidebar:
    st.subheader("⚙️ 设置")

    model = st.selectbox(
        "模型",
        MODELS,
        index=MODELS.index(cfg["model"]) if cfg["model"] in MODELS else 0,
        help="deepseek-chat 速度快；deepseek-reasoner 会先推理再回答，适合数学和逻辑题。",
    )

    is_reasoner = model.startswith("deepseek-reasoner")
    temperature = st.slider(
        "温度",
        0.0,
        1.5,
        0.7,
        0.1,
        help="越低越稳定保守，越高越发散。推理模型不支持这个参数。",
        disabled=is_reasoner,
    )
    if is_reasoner:
        st.caption("deepseek-reasoner 不支持温度参数，已自动忽略。")

    system_prompt = st.text_area(
        "系统提示词",
        value=DEFAULT_SYSTEM_PROMPT,
        height=120,
        help="给模型的长期设定，每轮都会带上。启用知识库时会被 RAG 规则覆盖。",
    )

    st.divider()
    st.subheader("📚 知识库")

    if retriever is None:
        st.caption("未检测到索引，当前为普通对话。")
        st.code("python build_index.py --source ./你的资料目录", language="bash")
        use_kb = False
        top_k = 4
    else:
        stats = retriever.stats
        use_kb = st.toggle(
            "使用知识库（RAG）",
            value=True,
            help="开启后先检索本地资料，再让模型基于资料回答并标注来源。",
        )
        st.caption(f"已加载 {stats['chunks']} 段 / {stats['docs']} 篇")
        if retriever.mode == "hybrid":
            st.caption("检索方式：向量 + 关键词混合")
        else:
            st.caption("检索方式：关键词（BM25）")
            if retriever.vector_error:
                st.caption(f"⚠️ {retriever.vector_error}")
        top_k = st.slider("检索段数", 1, 8, 4, help="送给模型的资料条数，越多越全但越慢越贵。")

    st.divider()
    st.subheader("🗂 对话记录")

    conversations = store.list_conversations() if store else []
    if conversations:
        labels = {c["id"]: f"{c['title']}（{c['messages']} 条）" for c in conversations}
        ids = [c["id"] for c in conversations]
        current = st.session_state.conversation_id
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
        if st.session_state.conversation_id:
            store.delete_conversation(st.session_state.conversation_id)
        st.session_state.conversation_id = None
        st.rerun()

    current_id = st.session_state.conversation_id
    if store and conversations and current_id:
        current_title = next((c["title"] for c in conversations if c["id"] == current_id), "对话")
        markdown = export.conversation_to_markdown(current_title, store.get_messages(current_id))
        st.download_button(
            "⬇️ 导出 Markdown",
            data=markdown.encode("utf-8"),
            file_name=f"{export.safe_filename(current_title)}.md",
            mime="text/markdown",
            use_container_width=True,
            help="把当前会话存成 .md，可以直接贴进笔记",
        )

    keyword = st.text_input("🔍 搜索历史", placeholder="关键词…", help="在全部会话的消息里找")
    if keyword.strip():
        hits = store.search_messages(keyword, limit=12) if store else []
        if not hits:
            st.caption("没有匹配的内容")
        for hit in hits:
            label = f"{hit['title']} · {hit['snippet'][:28]}"
            if st.button(label, key=f"hit-{hit['message_id']}", use_container_width=True):
                st.session_state.conversation_id = hit["conversation_id"]
                st.rerun()

    st.divider()
    if cfg["api_key"]:
        st.success("API Key 已配置", icon="🔑")
        st.caption(f"服务：{cfg['base_url']}")
    else:
        st.error("尚未配置 API Key", icon="🔑")

# ---------------------------------------------------------------- 主体
st.title("💬 AI 对话助手")
st.caption("Streamlit + DeepSeek · 流式输出 · 本地知识库 · 会话自动保存")

if not cfg["api_key"]:
    st.warning("还没配置 API Key，先完成这一步再聊天：", icon="⚠️")
    st.code(
        "copy .env.example .env\n"
        "# 然后编辑 .env，把 API_KEY 换成你自己的 key\n"
        "streamlit run app.py",
        language="bash",
    )
    st.stop()


def render_sources(sources: list[dict]) -> None:
    """把引用来源显示成一个折叠面板，默认收起，不干扰阅读。"""
    if not sources:
        return
    with st.expander(f"📚 引用来源（{len(sources)} 段）"):
        for item in sources:
            # 混合检索的分是 RRF（约 0.02~0.05），纯 BM25 的分可能是 40+，显示精度有别
            score_text = f"{item['score']:.3f}" if item["score"] < 1 else f"{item['score']:.2f}"
            st.markdown(f"**[{item['index']}]** {item['label']} · 相关度 {score_text}")
            st.caption(item["preview"] + "…")


conversation_id = st.session_state.conversation_id
history = store.get_messages(conversation_id) if (store and conversation_id) else []

for msg in history:
    with st.chat_message(msg["role"]):
        if msg.get("reasoning"):
            with st.expander("查看思考过程"):
                st.markdown(msg["reasoning"])
        st.markdown(msg["content"])
        render_sources(msg.get("sources", []))

if not history:
    st.caption("👋 开始你的第一个问题吧。对话会自动存进本地数据库，刷新不丢。")

placeholder_text = "就知识库内容提问…" if use_kb else "问点什么…（Enter 发送，Shift+Enter 换行）"

if prompt := st.chat_input(placeholder_text):
    # 第一句话同时充当会话标题
    if store is None:
        st.error("会话数据库不可用，本次对话不会保存。")

    if conversation_id is None and store is not None:
        title = prompt.strip().splitlines()[0][:24]
        conversation_id = store.create_conversation(title)
        st.session_state.conversation_id = conversation_id

    if store is not None and conversation_id is not None:
        store.add_message(conversation_id, "user", prompt)

    with st.chat_message("user"):
        st.markdown(prompt)

    # 重新读一次，把刚存进去的用户消息带进上下文
    history = store.get_messages(conversation_id) if (store and conversation_id) else [
        {"role": "user", "content": prompt}
    ]

    # ---- 检索（只影响这一轮）
    sources: list[dict] = []
    if use_kb and retriever is not None:
        hits = retriever.search(prompt, k=top_k)
        if hits:
            context, sources = rag.build_context(hits, max_chars=2400)
            payload = rag.build_messages(prompt, context, history=history[:-1])
            st.caption(f"🔍 检索到 {len(hits)} 段资料，基于资料作答")
        else:
            payload = [{"role": "system", "content": system_prompt}] if system_prompt.strip() else []
            payload += [{"role": m["role"], "content": m["content"]} for m in history]
            st.warning("知识库里没检索到相关内容，本次按普通对话回答。", icon="🔍")
    else:
        payload = [{"role": "system", "content": system_prompt}] if system_prompt.strip() else []
        payload += [{"role": m["role"], "content": m["content"]} for m in history]

    with st.chat_message("assistant"):
        box = st.empty()
        reasoning_parts: list[str] = []
        answer_parts: list[str] = []
        usage: dict = {}
        started = time.perf_counter()

        try:
            for kind, value in stream_chat(payload, model=model, temperature=temperature):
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
            st.stop()

        answer = "".join(answer_parts).strip()
        box.markdown(answer)

        elapsed = time.perf_counter() - started
        meta = f"{model} · {elapsed:.1f}s"
        if usage.get("total_tokens"):
            meta += f" · {usage['total_tokens']} tokens"
        if sources:
            meta += f" · {len(sources)} 段资料"
        st.caption(meta)

        reasoning = "".join(reasoning_parts).strip()
        if reasoning:
            with st.expander("查看思考过程"):
                st.markdown(reasoning)
        render_sources(sources)

    if store is not None and conversation_id is not None:
        store.add_message(
            conversation_id,
            "assistant",
            answer,
            reasoning=reasoning,
            sources=sources,
        )

    st.rerun()
