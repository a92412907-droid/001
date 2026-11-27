"""会话持久化：用 SQLite 存对话历史，刷新页面不丢。

为什么用 SQLite 而不是 JSON 文件：

- 边写边存，进程被杀也不丢最后一句；
- 天然支持「按更新时间倒序列出会话」这类查询，不用自己排序；
- 标准库自带 `sqlite3`，零依赖、零安装；
- 单个文件，拷贝即备份。

数据库默认在 `data/app.db`，已被 `.gitignore` 忽略——聊天记录属于隐私，不该进仓库。
"""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator, Sequence

DEFAULT_DB = Path("data/app.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS conversations (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    title      TEXT    NOT NULL,
    created_at TEXT    NOT NULL,
    updated_at TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS messages (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    conversation_id INTEGER NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    role            TEXT    NOT NULL,
    content         TEXT    NOT NULL,
    reasoning       TEXT    NOT NULL DEFAULT '',
    sources         TEXT    NOT NULL DEFAULT '[]',
    created_at      TEXT    NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_messages_conversation
    ON messages (conversation_id, id);

CREATE TABLE IF NOT EXISTS articles (
    slug       TEXT PRIMARY KEY,
    title      TEXT NOT NULL,
    content    TEXT NOT NULL,
    sources    TEXT NOT NULL DEFAULT '[]',
    model      TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS leads (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    name       TEXT NOT NULL DEFAULT '',
    contact    TEXT NOT NULL,
    intent     TEXT NOT NULL DEFAULT '',
    source     TEXT NOT NULL DEFAULT '',
    payload    TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL
);
"""


def _now() -> str:
    # 精确到微秒：只到秒的话，同一秒内建的多个会话无法区分先后
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


class Store:
    """会话与消息的读写。每次操作开一个短连接，避免多线程复用同一个连接。"""

    def __init__(self, path: str | Path = DEFAULT_DB) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as conn:
            conn.executescript(SCHEMA)

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.path, timeout=5.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    # ------------------------------------------------------------ 会话
    def create_conversation(self, title: str = "新对话") -> int:
        stamp = _now()
        with self._connect() as conn:
            cursor = conn.execute(
                "INSERT INTO conversations (title, created_at, updated_at) VALUES (?, ?, ?)",
                (title.strip() or "新对话", stamp, stamp),
            )
            return int(cursor.lastrowid)

    def list_conversations(self) -> list[dict]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT c.id, c.title, c.updated_at, COUNT(m.id) AS messages,
                       COALESCE(MAX(m.id), 0) AS last_message
                FROM conversations c
                LEFT JOIN messages m ON m.conversation_id = c.id
                GROUP BY c.id
                ORDER BY c.updated_at DESC, last_message DESC, c.id DESC
                """
            ).fetchall()
        return [dict(row) for row in rows]

    def rename_conversation(self, conversation_id: int, title: str) -> None:
        with self._connect() as conn:
            conn.execute(
                "UPDATE conversations SET title = ?, updated_at = ? WHERE id = ?",
                (title.strip() or "新对话", _now(), conversation_id),
            )

    def delete_conversation(self, conversation_id: int) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM conversations WHERE id = ?", (conversation_id,))

    def exists(self, conversation_id: int) -> bool:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT 1 FROM conversations WHERE id = ?", (conversation_id,)
            ).fetchone()
        return row is not None

    # ------------------------------------------------------------ 消息
    def add_message(
        self,
        conversation_id: int,
        role: str,
        content: str,
        reasoning: str = "",
        sources: Sequence[dict] | None = None,
    ) -> int:
        stamp = _now()
        with self._connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO messages
                    (conversation_id, role, content, reasoning, sources, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    conversation_id,
                    role,
                    content,
                    reasoning,
                    json.dumps(list(sources or []), ensure_ascii=False),
                    stamp,
                ),
            )
            conn.execute(
                "UPDATE conversations SET updated_at = ? WHERE id = ?",
                (stamp, conversation_id),
            )
            return int(cursor.lastrowid)

    def get_messages(self, conversation_id: int) -> list[dict]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT id, role, content, reasoning, sources, created_at
                FROM messages WHERE conversation_id = ? ORDER BY id
                """,
                (conversation_id,),
            ).fetchall()

        messages: list[dict] = []
        for row in rows:
            try:
                sources = json.loads(row["sources"] or "[]")
            except json.JSONDecodeError:
                sources = []
            messages.append(
                {
                    "id": row["id"],
                    "role": row["role"],
                    "content": row["content"],
                    "reasoning": row["reasoning"] or "",
                    "sources": sources,
                    "created_at": row["created_at"] or "",
                }
            )
        return messages

    def count_messages(self, conversation_id: int) -> int:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT COUNT(*) AS n FROM messages WHERE conversation_id = ?",
                (conversation_id,),
            ).fetchone()
        return int(row["n"]) if row else 0

    # ------------------------------------------------------------ 导读文章
    def get_article(self, slug: str) -> dict | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT slug, title, content, sources, model, created_at FROM articles WHERE slug = ?",
                (slug,),
            ).fetchone()
        if row is None:
            return None
        try:
            sources = json.loads(row["sources"] or "[]")
        except json.JSONDecodeError:
            sources = []
        return {
            "slug": row["slug"],
            "title": row["title"],
            "content": row["content"],
            "sources": sources,
            "model": row["model"],
            "created_at": row["created_at"],
        }

    def save_article(
        self,
        slug: str,
        title: str,
        content: str,
        sources: Sequence[dict] | None = None,
        model: str = "",
    ) -> None:
        """写入或覆盖一篇导读。生成一次要花钱，所以结果必须落库复用。"""
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO articles (slug, title, content, sources, model, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(slug) DO UPDATE SET
                    title = excluded.title,
                    content = excluded.content,
                    sources = excluded.sources,
                    model = excluded.model,
                    created_at = excluded.created_at
                """,
                (
                    slug,
                    title,
                    content,
                    json.dumps(list(sources or []), ensure_ascii=False),
                    model,
                    _now(),
                ),
            )

    def delete_article(self, slug: str) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM articles WHERE slug = ?", (slug,))

    def list_articles(self) -> dict[str, str]:
        """返回 {slug: created_at}，用于在首页标记哪些栏目已经生成过。"""
        with self._connect() as conn:
            rows = conn.execute("SELECT slug, created_at FROM articles").fetchall()
        return {row["slug"]: row["created_at"] for row in rows}
    # ------------------------------------------------------------ 线索
    def add_lead(
        self,
        contact: str,
        name: str = "",
        intent: str = "",
        source: str = "",
        payload: dict | None = None,
    ) -> int:
        """记录一条留资。contact 一般是微信号或手机号。"""
        with self._connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO leads (name, contact, intent, source, payload, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    name.strip(),
                    contact.strip(),
                    intent.strip(),
                    source.strip(),
                    json.dumps(payload or {}, ensure_ascii=False),
                    _now(),
                ),
            )
            return int(cursor.lastrowid)

    def count_leads(self) -> int:
        with self._connect() as conn:
            row = conn.execute("SELECT COUNT(*) AS n FROM leads").fetchone()
        return int(row["n"]) if row else 0

    # ------------------------------------------------------------ 搜索
    def search_messages(self, query: str, limit: int = 20, window: int = 40) -> list[dict]:
        """在全部历史消息里做子串搜索，返回带上下文的片段。

        用 LIKE 而不是 FTS5：一是 FTS5 要靠分词器，中文默认切不动；
        二是会话量级最多几千条，LIKE 全表扫完全够快，还省掉一套索引维护。
        用户输入里的 `%` `_` 会被转义，避免把搜索变成通配符。
        """
        keyword = (query or "").strip()
        if not keyword:
            return []

        escaped = keyword.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        pattern = f"%{escaped}%"

        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT m.id, m.conversation_id, c.title, m.role, m.content, m.created_at
                FROM messages m
                JOIN conversations c ON c.id = m.conversation_id
                WHERE m.content LIKE ? ESCAPE '\\'
                ORDER BY m.id DESC
                LIMIT ?
                """,
                (pattern, limit),
            ).fetchall()

        lowered = keyword.lower()
        results: list[dict] = []
        for row in rows:
            content = row["content"] or ""
            position = content.lower().find(lowered)
            if position < 0:  # 大小写或全半角差异导致的漏配，退化为开头片段
                snippet = content[: window * 2]
            else:
                start = max(0, position - window)
                end = min(len(content), position + len(keyword) + window)
                snippet = ("…" if start > 0 else "") + content[start:end] + ("…" if end < len(content) else "")
            results.append(
                {
                    "message_id": row["id"],
                    "conversation_id": row["conversation_id"],
                    "title": row["title"],
                    "role": row["role"],
                    "snippet": " ".join(snippet.split()),
                    "created_at": row["created_at"] or "",
                }
            )
        return results
