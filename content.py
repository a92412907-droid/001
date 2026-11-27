"""站点内容层：主题定义、资料聚合、导读文章的生成。

把「有哪些主题」「每篇导读怎么生成」从界面里拆出来，
好处是这些逻辑可以单独测试，也能被别的入口（比如定时生成静态页）复用。
"""

from __future__ import annotations

from dataclasses import dataclass

import rag


@dataclass(frozen=True)
class Topic:
    """一个主题栏目。keywords 决定去哪几段资料里取材。"""

    slug: str
    name: str
    emoji: str
    tagline: str
    keywords: tuple[str, ...]
    docs: tuple[str, ...] = ()


# 主题不是拍脑袋定的，是照语料实际构成划的：
# 风水问答 606 块、西方神秘学指津 526、秘苑玫瑰 434、召唤天使 193、
# 星座与风水 103、女人的神秘圣书 59、星座合集 31、阳宅口诀 21、诅咒 19、小五芒星 10。
TOPICS: tuple[Topic, ...] = (
    Topic(
        "fengshui",
        "风水 · 阳宅",
        "🏠",
        "住哪里、怎么摆：古人的空间秩序",
        ("阳宅", "风水 灶台", "大门 朝向", "风水 口诀", "阴宅"),
        ("风水问答", "宇贺神K微博·阳宅口诀"),
    ),
    Topic(
        "occult",
        "神秘学通识",
        "🕯️",
        "从赫尔墨斯到秘苑玫瑰：这套知识从哪来",
        ("神秘学", "秘教", "赫尔墨斯", "卡巴拉", "炼金术"),
        ("西方神秘学指津", "秘苑玫瑰"),
    ),
    Topic(
        "angels",
        "天使与灵性",
        "😇",
        "指导灵、守护天使与灵性成长",
        ("天使", "指导灵", "灵性", "祈祷"),
        ("召唤天使",),
    ),
    Topic(
        "stars",
        "星座与命理",
        "✨",
        "星座、命格与流年",
        ("星座", "命格", "八字", "运势", "本命"),
        ("宇贺神K微博·星座与风水", "宇贺神K微博·星座合集"),
    ),
    Topic(
        "ritual",
        "仪式与魔法",
        "🔯",
        "小五芒星、卡巴拉十字与基础仪式",
        ("仪式", "五芒星", "卡巴拉十字", "召唤", "驱逐"),
        ("小五芒星仪式",),
    ),
    Topic(
        "curse",
        "诅咒与禁忌",
        "🕸️",
        "诅咒、巫术与破解之法",
        ("诅咒", "巫术", "符", "降头", "破"),
        ("诅咒Curses",),
    ),
    Topic(
        "feminine",
        "女性与身体",
        "🌙",
        "女性视角下的神秘学传统",
        ("女人", "女性", "身体", "月"),
        ("女人的神秘圣书",),
    ),
)

TOPIC_BY_SLUG = {topic.slug: topic for topic in TOPICS}


def get_topic(slug: str) -> Topic | None:
    return TOPIC_BY_SLUG.get(slug)


def gather_context(
    retriever: rag.Retriever,
    topic: Topic,
    *,
    per_query: int = 3,
    max_chunks: int = 10,
    max_chars: int = 3000,
) -> tuple[str, list[dict]]:
    """围绕一个主题把相关资料捞全。

    单个关键词的召回往往偏窄（比如「仪式」捞不到「LBRP」），所以用一组
    关键词各查一遍再合并去重。去重用正文前 60 字，比用对象身份稳。
    """
    seen: set[str] = set()
    hits: list[tuple[rag.Chunk, float]] = []

    for keyword in topic.keywords:
        for chunk, score in retriever.search(keyword, k=per_query):
            fingerprint = chunk.text[:60]
            if fingerprint in seen:
                continue
            seen.add(fingerprint)
            hits.append((chunk, score))

    hits.sort(key=lambda pair: pair[1], reverse=True)
    return rag.build_context(hits[:max_chunks], max_chars=max_chars)


ARTICLE_SYSTEM = """你是神秘学知识站点《秘苑》的编辑，负责为栏目撰写导读。

规则：
1. 只依据提供的资料写作，不要引入资料之外的知识，也不要美化或夸大。
2. 每一条具体说法后面用 [编号] 标注出处。
3. 资料不足的部分，明确写「现有资料未涉及」，不要编造。
4. 保持中立、平实的口吻：介绍传统与说法，不宣称其有效性，也不居高临下地否定。
5. 用中文，Markdown 格式，总长控制在 600 字以内。"""


def build_article_messages(topic: Topic, context: str) -> list[dict[str, str]]:
    """生成导读用的消息。结构和 RAG 问答一致，只是任务换成了「写文章」。"""
    request = f"""请为栏目「{topic.name}」写一篇导读，严格使用下面四个小标题：

## 一句话概括
## 核心概念
## 常见做法
## 容易误解的地方

栏目定位：{topic.tagline}"""
    return [
        {"role": "system", "content": f"{ARTICLE_SYSTEM}\n\n【资料】\n{context}"},
        {"role": "user", "content": request},
    ]


def summarize_sources(sources: list[dict], limit: int = 4) -> str:
    """把来源压成一行短标签，卡片和列表里用。"""
    labels: list[str] = []
    for item in sources[:limit]:
        label = str(item.get("label", ""))
        if label and label not in labels:
            labels.append(label)
    return " · ".join(labels)
