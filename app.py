"""AI 对话助手 —— Streamlit 界面层。

职责只有三件事：攒会话状态、渲染消息、把用户的输入交给 llm.stream_chat。
模型调用、异常处理都在 llm.py 里，界面层不做网络请求。
"""

from __future__ import annotations

import os
import time

import streamlit as st

from llm import LLMError, get_config, load_dotenv, stream_chat

# 页面配置必须是最早执行的 Streamlit 调用
st.set_page_config(
    page_title="AI 对话助手",
    page_icon="💬",
    layout="centered",
)

# 配置优先级：环境变量 > .env 文件；Streamlit Cloud 上则来自 Secrets
load_dotenv()
for _key in ("API_KEY", "API_BASE", "CHAT_MODEL"):
    if not os.environ.get(_key):
        try:
            if _key in st.secrets:
                os.environ[_key] = str(st.secrets[_key])
        except Exception:  # 没有 secrets.toml 属于正常情况
            pass

cfg = get_config()

DEFAULT_SYSTEM_PROMPT = "你是一个乐于助人的中文助手。回答准确、简洁，不确定时直接说明。"
MODELS = ["deepseek-chat", "deepseek-reasoner"]

# ---------------------------------------------------------------- 会话状态
if "messages" not in st.session_state:
    st.session_state.messages = []  # [{"role": "user"/"assistant", "content": "...", "reasoning": "..."}]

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
        help="给模型的长期设定，每轮都会带上。",
    )

    st.divider()
    if st.button("🗑️ 清空对话", use_container_width=True):
        st.session_state.messages = []
        st.rerun()

    st.divider()
    if cfg["api_key"]:
        st.success("API Key 已配置", icon="🔑")
        st.caption(f"服务：{cfg['base_url']}")
    else:
        st.error("尚未配置 API Key", icon="🔑")

# ---------------------------------------------------------------- 主体
st.title("💬 AI 对话助手")
st.caption("Streamlit + DeepSeek · 支持流式输出与多轮对话")

if not cfg["api_key"]:
    st.warning("还没配置 API Key，先完成这一步再聊天：", icon="⚠️")
    st.code(
        "copy .env.example .env\n"
        "# 然后编辑 .env，把 API_KEY 换成你自己的 key\n"
        "streamlit run app.py",
        language="bash",
    )
    st.stop()

# 重放历史消息
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        if msg.get("reasoning"):
            with st.expander("查看思考过程"):
                st.markdown(msg["reasoning"])
        st.markdown(msg["content"])

# 接收输入
if prompt := st.chat_input("问点什么…（Enter 发送，Shift+Enter 换行）"):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    payload = [{"role": "system", "content": system_prompt}] if system_prompt.strip() else []
    payload += [{"role": m["role"], "content": m["content"]} for m in st.session_state.messages]

    with st.chat_message("assistant"):
        placeholder = st.empty()
        reasoning_parts: list[str] = []
        answer_parts: list[str] = []
        usage: dict = {}
        started = time.perf_counter()

        try:
            for kind, value in stream_chat(payload, model=model, temperature=temperature):
                if kind == "reasoning":
                    reasoning_parts.append(str(value))
                    placeholder.markdown(
                        "\n\n> 🧠 正在思考…\n\n" + "".join(reasoning_parts)[-1200:]
                    )
                elif kind == "content":
                    answer_parts.append(str(value))
                    placeholder.markdown("".join(answer_parts) + "▌")
                elif kind == "usage":
                    usage = dict(value)  # type: ignore[arg-type]
        except LLMError as exc:
            placeholder.empty()
            st.error(str(exc))
            st.stop()

        answer = "".join(answer_parts).strip()
        placeholder.markdown(answer)

        elapsed = time.perf_counter() - started
        meta = f"{model} · {elapsed:.1f}s"
        if usage.get("total_tokens"):
            meta += f" · {usage['total_tokens']} tokens"
        st.caption(meta)

        reasoning = "".join(reasoning_parts).strip()
        if reasoning:
            with st.expander("查看思考过程"):
                st.markdown(reasoning)

    st.session_state.messages.append(
        {"role": "assistant", "content": answer, "reasoning": reasoning}
    )
    st.rerun()
