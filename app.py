"""秘苑 —— 基于本地知识库的神秘学站点。

`app.py` 只做三件事：装配依赖、画侧边栏、按 `st.session_state.page` 路由。
具体每个页面长什么样，都在 `views.py` 里。
"""

from __future__ import annotations

import os
from pathlib import Path

import streamlit as st

import content
import embeddings
import rag
import storage
import views
from llm import get_config, load_dotenv

BASE_DIR = Path(__file__).resolve().parent

st.set_page_config(
    page_title="秘苑 · 神秘学知识库",
    page_icon="🔮",
    layout="wide",
    initial_sidebar_state="expanded",
)

load_dotenv(BASE_DIR / ".env")
for _key in ("API_KEY", "API_BASE", "CHAT_MODEL"):
    if not os.environ.get(_key):
        try:
            if _key in st.secrets:
                os.environ[_key] = str(st.secrets[_key])
        except Exception:
            pass

cfg = get_config()
INDEX_PATH = BASE_DIR / os.getenv("RAG_INDEX", "data/kb/chunks.jsonl")
DB_PATH = BASE_DIR / os.getenv("CHAT_DB", "data/app.db")

DEFAULT_SYSTEM_PROMPT = "你是一个乐于助人的中文助手。回答准确、简洁，不确定时直接说明。"
MODELS = ["deepseek-chat", "deepseek-reasoner"]

NAV = [
    ("home", "🏠  首页"),
    ("chat", "💬  问卜"),
    ("search", "🔍  全库检索"),
    ("books", "📚  藏书"),
]

st.markdown(
    """
    <style>
      .hero { padding: 1.6rem 0 1.1rem; border-bottom: 1px solid rgba(150,110,240,.28); margin-bottom: 1.4rem; }
      .hero h1 { font-size: 2.5rem; margin: 0; letter-spacing: .05em;
                 background: linear-gradient(92deg, #d9c7ff 0%, #9d7bff 55%, #6f4bd8 100%);
                 -webkit-background-clip: text; background-clip: text; color: transparent; }
      .hero p { color: #b3a3d4; margin: .55rem 0 0; font-size: .95rem; line-height: 1.7; }
      .kicker { font-size: .7rem; letter-spacing: .32em; color: #8b7bb5;
                text-transform: uppercase; margin-bottom: .5rem; }
      div[data-testid="stVerticalBlockBorderWrapper"] { border-radius: 14px; }
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_resource(show_spinner="正在打开书库…")
def load_retriever(path: str) -> rag.Retriever | None:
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
except Exception as exc:  # 数据库写不进去时不能让整页崩掉
    store = None
    st.error(f"数据库打不开：{exc}")

if "page" not in st.session_state:
    st.session_state.page = "home"
if "conversation_id" not in st.session_state:
    st.session_state.conversation_id = None

# 先建一个默认 ctx，侧边栏的控件再把值填进去
ctx = views.Ctx(
    store=store,
    retriever=retriever,
    model=cfg["model"] if cfg["model"] in MODELS else "deepseek-chat",
    temperature=0.7,
    system_prompt=DEFAULT_SYSTEM_PROMPT,
    top_k=4,
    use_kb=True,
    api_ready=bool(cfg["api_key"]),
)

# ---------------------------------------------------------------- 侧边栏
with st.sidebar:
    st.markdown("### 🔮 秘苑")
    st.caption("神秘学知识库")

    for key, label in NAV:
        if st.button(label, key=f"nav-{key}", use_container_width=True,
                     type="primary" if st.session_state.page == key else "secondary"):
            st.session_state.page = key
            st.rerun()

    st.markdown("---")
    st.caption("栏目")
    for topic in content.TOPICS:
        if st.button(f"{topic.emoji}  {topic.name}", key=f"nav-{topic.slug}", use_container_width=True,
                     type="primary" if st.session_state.page == topic.slug else "secondary"):
            st.session_state.page = topic.slug
            st.rerun()

    st.markdown("---")
    with st.expander("⚙️ 设置"):
        ctx.model = st.selectbox(
            "模型", MODELS, index=MODELS.index(ctx.model),
            help="deepseek-chat 快；deepseek-reasoner 会先推理，适合逻辑题。",
        )
        is_reasoner = ctx.model.startswith("deepseek-reasoner")
        ctx.temperature = st.slider("温度", 0.0, 1.5, 0.7, 0.1, disabled=is_reasoner)
        ctx.system_prompt = st.text_area("系统提示词", value=DEFAULT_SYSTEM_PROMPT, height=90)
        if retriever is not None:
            ctx.use_kb = st.toggle("使用知识库", value=True)
            ctx.top_k = st.slider("检索段数", 1, 8, 4)
            stats = retriever.stats
            st.caption(f"{stats['chunks']} 张卡片 · 检索方式：{'混合' if retriever.mode == 'hybrid' else '关键词'}")

    if st.session_state.page == "chat":
        st.markdown("---")
        views.render_chat_sidebar(ctx)

    st.markdown("---")
    if cfg["api_key"]:
        st.success("API Key 已配置", icon="🔑")
    else:
        st.error("尚未配置 API Key", icon="🔑")

# ---------------------------------------------------------------- 路由
page = st.session_state.page
if page == "home":
    views.render_home(ctx)
elif page == "chat":
    views.render_chat(ctx)
elif page == "search":
    views.render_search(ctx)
elif page == "books":
    views.render_books(ctx)
else:
    topic = content.get_topic(page)
    if topic is None:
        st.session_state.page = "home"
        st.rerun()
    else:
        views.render_topic(ctx, topic)
