"""大模型调用封装。

三条设计约定，后面加功能时别破坏它们：

1. 配置只从环境变量来（`.env` 文件或 Streamlit Secrets 注入），绝不写死在代码里；
2. 所有底层异常在这里翻译成中文提示，界面层不需要认识 HTTP 状态码；
3. 只依赖 OpenAI 兼容协议，想换成别家服务（硅基流动、阿里百炼、本地 Ollama…）
   通常只需要改 `API_BASE` 和 `CHAT_MODEL` 两个环境变量。
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Iterator, Sequence

DEFAULT_BASE = "https://api.deepseek.com/v1"
DEFAULT_MODEL = "deepseek-chat"


class LLMError(Exception):
    """调用失败。异常信息本身就是可以直接展示给用户的中文提示。"""


def load_dotenv(path: str | Path = ".env") -> None:
    """极简 `.env` 解析器，省掉 python-dotenv 这个依赖。

    只认 `KEY=VALUE`；忽略空行与 `#` 注释；已存在的环境变量不覆盖
    （所以 Streamlit Cloud 上注入的 Secrets 优先级更高）。
    """
    file = Path(path)
    if not file.is_file():
        return
    for raw in file.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and value and key not in os.environ:
            os.environ[key] = value


def get_config() -> dict[str, str]:
    """读取当前生效的配置。``api_key`` 为空表示还没配置。"""
    return {
        "api_key": os.getenv("API_KEY", "").strip(),
        "base_url": (os.getenv("API_BASE") or DEFAULT_BASE).rstrip("/"),
        "model": (os.getenv("CHAT_MODEL") or DEFAULT_MODEL).strip(),
    }


def _explain(exc: BaseException) -> str:
    """把各种底层异常翻译成一句人话。"""
    name = type(exc).__name__
    status = getattr(exc, "status_code", None)

    if status == 401 or name == "AuthenticationError":
        return "API Key 无效或已过期。请检查 .env 里的 API_KEY 是否填对、有没有多余空格。"
    if status == 402:
        return "账户余额不足。请到模型服务商后台充值后重试。"
    if status == 429 or name == "RateLimitError":
        return "请求太频繁（或并发超限），等几秒钟再试。"
    if status == 400:
        return "请求参数不被接受：可能是该模型不支持当前参数（例如 deepseek-reasoner 不支持 temperature）。"
    if name in {"APITimeoutError"}:
        return "请求超时。网络较慢，或模型思考时间过长，请重试。"
    if name in {"APIConnectionError", "ConnectError", "ConnectionError"}:
        return "连不上模型服务。检查网络、代理设置，或确认 API_BASE 写得对。"
    if status and 500 <= int(status) < 600:
        return "模型服务端出错（5xx），通常等一会儿重试即可。"
    return f"调用失败：{name}: {exc}"


def stream_chat(
    messages: Sequence[dict[str, str]],
    *,
    model: str | None = None,
    temperature: float = 0.7,
    api_key: str | None = None,
    base_url: str | None = None,
) -> Iterator[tuple[str, object]]:
    """流式对话，逐块产出 ``(kind, value)``。

    ``kind`` 有三种：

    - ``"content"``  —— 正式回复的一个增量片段（str）
    - ``"reasoning"`` —— 推理模型（deepseek-reasoner）的思考片段（str）
    - ``"usage"``    —— 最后一次返回的 token 用量（dict）

    ``messages`` 是 OpenAI 格式的列表，例如
    ``[{"role": "system", "content": "..."}, {"role": "user", "content": "你好"}]``。
    """
    cfg = get_config()
    key = api_key or cfg["api_key"]
    if not key:
        raise LLMError(
            "还没有配置 API Key。本地开发：把 .env.example 复制成 .env，填上 API_KEY；"
            "线上部署：在平台的环境变量里加 API_KEY，然后重新部署。"
        )

    model = model or cfg["model"]
    base_url = (base_url or cfg["base_url"]).rstrip("/")

    try:
        from openai import OpenAI
    except ImportError as exc:  # pragma: no cover - 环境问题，不是逻辑问题
        raise LLMError("缺少 openai 依赖，请先执行 pip install -r requirements.txt") from exc

    client = OpenAI(api_key=key, base_url=base_url)

    kwargs: dict[str, object] = {
        "model": model,
        "messages": list(messages),
        "stream": True,
        "stream_options": {"include_usage": True},
    }
    # 推理模型不接受 temperature，传了会 400
    if not model.startswith("deepseek-reasoner"):
        kwargs["temperature"] = temperature

    try:
        stream = client.chat.completions.create(**kwargs)
        for chunk in stream:
            if getattr(chunk, "usage", None):
                yield "usage", {
                    "prompt_tokens": chunk.usage.prompt_tokens,
                    "completion_tokens": chunk.usage.completion_tokens,
                    "total_tokens": chunk.usage.total_tokens,
                }
            if not chunk.choices:
                continue
            delta = chunk.choices[0].delta
            reasoning = getattr(delta, "reasoning_content", None)
            if reasoning:
                yield "reasoning", reasoning
            if getattr(delta, "content", None):
                yield "content", delta.content
    except LLMError:
        raise
    except Exception as exc:  # 统一翻译，避免把堆栈甩到用户脸上
        raise LLMError(_explain(exc)) from exc
