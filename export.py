"""把会话导出成 Markdown。

做成纯函数而不是挂在 Store 上，是因为「怎么排版」和「怎么存」是两件事：
以后想加 PDF、HTML 导出，都从这里取文本，不用碰数据库代码。
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Sequence

ROLE_LABELS = {"user": "🙋 你", "assistant": "🤖 AI"}

# 文件名里不能出现的字符（Windows 最严格，按它来）
_UNSAFE = re.compile(r'[\\/:*?"<>|\r\n\t]+')


def safe_filename(title: str, fallback: str = "conversation") -> str:
    """把会话标题变成合法文件名，中英文都保留。"""
    cleaned = _UNSAFE.sub("_", (title or "").strip())
    cleaned = cleaned.strip(" ._")
    if not cleaned:
        return fallback
    return cleaned[:60]


def _fmt_time(value: str) -> str:
    """把存库的 ISO 时间变成人看的格式，失败就原样返回。"""
    if not value:
        return ""
    try:
        return datetime.fromisoformat(value).strftime("%Y-%m-%d %H:%M")
    except ValueError:
        return value


def conversation_to_markdown(
    title: str,
    messages: Sequence[dict],
    *,
    exported_at: datetime | None = None,
) -> str:
    """生成一份可以直接贴进笔记的 Markdown。"""
    stamp = (exported_at or datetime.now(timezone.utc)).strftime("%Y-%m-%d %H:%M")
    lines: list[str] = [f"# {title or '未命名对话'}", "", f"> 导出自 AI 对话助手 · {stamp}", "", "---", ""]

    if not messages:
        lines.append("_（这个会话还没有消息）_")
        return "\n".join(lines).rstrip() + "\n"

    for message in messages:
        label = ROLE_LABELS.get(message.get("role", ""), message.get("role", "?"))
        time_text = _fmt_time(message.get("created_at", ""))
        lines.append(f"**{label}**" + (f" · {time_text}" if time_text else ""))
        lines.append("")

        reasoning = (message.get("reasoning") or "").strip()
        if reasoning:
            lines.extend(
                [
                    "<details>",
                    "<summary>🧠 思考过程</summary>",
                    "",
                    reasoning,
                    "",
                    "</details>",
                    "",
                ]
            )

        lines.append((message.get("content") or "").strip())
        lines.append("")

        sources = message.get("sources") or []
        if sources:
            lines.extend(["<details>", f"<summary>📚 引用来源（{len(sources)} 段）</summary>", ""])
            for item in sources:
                preview = " ".join(str(item.get("preview", "")).split())
                lines.append(
                    f"{item.get('index', '?')}. **{item.get('label', '')}**"
                    f" · 相关度 {item.get('score', '')}"
                )
                if preview:
                    lines.append(f"   > {preview}")
                lines.append("")
            lines.extend(["</details>", ""])

        lines.extend(["---", ""])

    return "\n".join(lines).rstrip() + "\n"
