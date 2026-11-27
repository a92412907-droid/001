# 🔮 秘苑 · 神秘学知识库

[![CI](https://github.com/你的用户名/ai-chat-app/actions/workflows/ci.yml/badge.svg)](https://github.com/你的用户名/ai-chat-app/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/python-3.10%2B-blue)](https://www.python.org/)
[![Streamlit](https://img.shields.io/badge/streamlit-1.36%2B-FF4B4B)](https://streamlit.io/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

一座用十本旧书搭起来的神秘学网站：**门户、七个栏目、全库检索、藏书浏览、问卜对话**。
所有内容只来自本地知识库，每个说法都标注出处页码——不编、不吹、不联网瞎说。

> 它同时是一个可以照着改的骨架：把 `data/` 换成你自己的资料，改一改 `content.py`
> 里的栏目，就能变成中医、法律、家谱、任何领域的垂直知识站点。

![首页](docs/screenshot-home.png)

<details>
<summary>看栏目页和问卜页</summary>

![栏目页](docs/screenshot-topic.png)
![问卜](docs/screenshot-chat.png)

</details>

---

---

## ✨ 功能

**站点层**

- **门户首页**：书目统计、七个栏目卡片、一键试问
- **栏目导读**：首次访问现场撰写并入库，之后直接读缓存，不再重复花钱
- **全库检索**：在两千张原文卡片里搜，直接看原句和相关度
- **藏书浏览**：按书翻页，看每本书拆成了多少张卡片
- **深链**：`?page=fengshui` 这样的地址可以直接分享到某个栏目
- **视觉**：暗色秘境风——流光背景缓慢漂移、玻璃拟态卡片悬浮、淡入动效、衬线标题；
  已做 `prefers-reduced-motion` 降级，系统开了「减少动效」会自动关掉动画

**对话层**

- **流式输出**：字是一个一个蹦出来的，不是干等十秒才整段出现
- **本地知识库问答（RAG）**：先检索、再作答，用 `[1]` `[2]` 标注出处
- **双模式检索，自动降级**：配了向量服务就用「语义 + 关键词」混合检索，没配就退回纯 BM25——任何情况下都不会不可用
- **会话自动保存**：每条消息实时写进本地 SQLite，刷新、重启都不丢，侧边栏可切换历史会话
- **一键导出**：把当前会话存成 Markdown，粘进笔记就是一份干净记录
- **历史全文搜索**：在全部会话里按关键词找，点结果直接跳回那段对话

**工程层**

- **推理模型支持**：切到 `deepseek-reasoner` 时，先展示「思考过程」，再给答案
- **错误说人话**：401 告诉你 Key 错了，402 告诉你余额不足，429 告诉你慢点，而不是甩一坨 traceback
- **密钥永不进仓库**：`.env` 在 `.gitignore` 里，公开仓库也安全
- **自带测试**：118 个单元测试 + 页面级冒烟测试，GitHub Actions 每次 push 自动跑

---

## 🚀 快速开始

三步，十分钟。

### 0. 装 Python（已装可跳过）

到 [python.org](https://www.python.org/downloads/) 下载 **Python 3.10 或更高版本**。

> ⚠️ Windows 安装时**务必勾选 `Add python.exe to PATH`**，否则命令行找不到 `python`。

验证：

```bash
python --version
```

### 1. 拿一个 API Key

到 [platform.deepseek.com/api_keys](https://platform.deepseek.com/api_keys) 注册并创建一个 Key（新账号通常有免费额度）。

### 2. 装依赖 + 填 Key

```bash
git clone https://github.com/你的用户名/ai-chat-app.git
cd ai-chat-app

python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS / Linux:
source .venv/bin/activate

pip install -r requirements.txt

# 复制配置模板
copy .env.example .env      # Windows
# cp .env.example .env      # macOS / Linux
```

用记事本打开 `.env`，把 `API_KEY` 换成你自己的：

```ini
API_BASE=https://api.deepseek.com/v1
API_KEY=sk-你的真实key
CHAT_MODEL=deepseek-chat
```

### 3. 启动

```bash
streamlit run app.py
```

浏览器会自动打开 <http://localhost:8501>，开始聊天。

> Windows 用户也可以直接双击根目录的 `start.bat`，它会自动建环境、装依赖、启动。

### 4.（可选）让它读你的资料

```bash
# 把 .txt / .md 放进任意目录（装了 pypdf 后 .pdf 也支持）
python build_index.py --source ./你的资料目录
```

再启动应用，侧边栏勾选「使用知识库」即可。原理和局限见[下一节](#-让它读你的资料rag)。

---

## ⚙️ 配置项

全部通过环境变量（或 Streamlit Secrets）读取，代码里没有硬编码。

| 变量 | 必填 | 默认值 | 说明 |
| --- | --- | --- | --- |
| `API_KEY` | ✅ | 无 | 模型服务的密钥 |
| `API_BASE` | | `https://api.deepseek.com/v1` | 接口地址，换服务商时改这里 |
| `CHAT_MODEL` | | `deepseek-chat` | 默认模型 |

---

## ☁️ 部署到公网（免费）

想让别人也能用？**Streamlit Community Cloud** 免费，10 分钟上线：

1. 把代码推到 GitHub（公开仓库即可）
2. 打开 [share.streamlit.io](https://share.streamlit.io)，用 GitHub 登录
3. 点 **New app** → 选你的仓库 → Main file 填 `app.py` → **Deploy**
4. 在 **Advanced settings → Secrets** 里粘贴（TOML 格式，注意是等号）：

```toml
API_KEY = "sk-你的真实key"
API_BASE = "https://api.deepseek.com/v1"
CHAT_MODEL = "deepseek-chat"
```

5. 等两分钟，拿到 `https://xxx.streamlit.app` 的公网地址

> 🔒 Key 放在 Secrets 里，不会出现在仓库中。但公网应用会消耗**你自己的额度**——分享前想清楚。

---

## 📁 项目结构

```
ai-chat-app/
├── app.py                      # 路由与侧边栏：装配依赖、按页面分发
├── views.py                    # 各页面怎么画（首页/栏目/检索/藏书/问卜）
├── theme.py                    # 视觉主题：注入 CSS、流光背景、动效
├── content.py                  # 栏目定义、资料聚合、导读提示词
├── launch.ps1                  # 真正的启动逻辑（找 Python、检查配置、起服务）
├── start.bat                   # 纯 ASCII 入口，双击就用
├── llm.py                      # 模型层：调用、配置、异常翻译
├── rag.py                      # 检索层：切块、BM25、向量检索、RRF 融合、拼提示词
├── embeddings.py               # 向量化：调 OpenAI 兼容的 /embeddings 接口
├── storage.py                  # 会话持久化：SQLite 存对话与消息
├── export.py                   # 把会话导出成 Markdown
├── build_index.py              # 把资料目录建成知识库索引（--embed 时顺带算向量）
├── data/
│   ├── sample/demo.md          # 示例资料，随仓库发布
│   ├── app.db                  # 会话数据库（被忽略，不入库）
│   ├── kb/chunks.jsonl         # 生成的文本索引，被忽略，不入库
│   ├── kb/emb.f32              # 生成的向量（可选），被忽略，不入库
│   └── kb/emb.meta.json        # 向量元信息（模型/维度/校验和），被忽略
├── requirements.txt
├── .env.example                # 配置模板（可提交）
├── .env                        # 你的真实密钥（被忽略，不提交）
├── .gitignore
├── start.bat                   # Windows 一键启动
├── .streamlit/config.toml      # 主题与服务器设置
├── tests/test_llm.py           # 单元测试（不联网）
├── .github/workflows/ci.yml    # GitHub Actions：每次 push 自动跑测试
├── README.md
└── LICENSE
```

**为什么切这么多层？** `llm.py` 不认识 Streamlit，`app.py` 不认识 HTTP 状态码，
`content.py` 不知道页面长什么样。好处是：换界面（改成 Next.js、微信机器人）不动模型层，
换模型不动页面，加一个栏目只写一个 `Topic`，测试也只测逻辑不测渲染。

---

## 📚 让它读你的资料（RAG）

把一堆自己的资料变成「能问的知识库」，回答时带上出处：

```bash
python build_index.py --source ./你的资料目录    # 建索引
streamlit run app.py                            # 启动，侧边栏勾选「使用知识库」
```

索引落在 `data/kb/chunks.jsonl`，一行一个块。

**三个阶段**

| 阶段 | 做什么 | 在哪 |
| --- | --- | --- |
| 切块 | 按段落聚合到约 500 字，块间重叠 80 字，避免答案被切断在边界 | `build_index.py` |
| 检索 | 中文切**字二元组**（「小五芒星」→ 小五/五芒/芒星），BM25 打分取前 k 段 | `rag.py` |
| 生成 | 资料拼进系统提示词，要求「只用资料作答、每个结论标 `[n]`、查不到就说没有」 | `rag.py` + `llm.py` |

**为什么数据不入库**

`data/kb/` 在 `.gitignore` 里。你的资料可能是买的书、扫描件、内部文档——推到公开仓库
就是版权事故。仓库只带 `data/sample/demo.md` 一份示例，保证克隆下来能跑通流程，
真实语料留在你本地。

**两种检索模式，自动降级**

| 模式 | 触发条件 | 召回能力 |
| --- | --- | --- |
| 向量 + 关键词混合（推荐） | 配了 `EMBED_API_KEY`，且建索引时加了 `--embed` | 同义词、改写提问也能召回 |
| 纯关键词 BM25 | 其他所有情况 | 只认字面，零额外依赖 |

融合用的是 **RRF（倒数排名融合）**：余弦分是 0~1，BM25 分可能是 0~50，量纲完全不同，
直接相加是错的；RRF 只看「排第几」不看「多少分」，天生免疫这个问题。

向量以 float32 裸二进制存在 `emb.f32`，并用 `chunks.jsonl` 的校验和绑定——你重建了文本
索引却忘了重算向量时，旧向量会被判定失效并提示重跑，不会拿错向量硬配出垃圾结果。

**启用语义检索（可选）**

DeepSeek 官方**没有** embedding 接口，所以向量这步得用另一家服务：

```bash
# 1. 在 .env 里补三行（硅基流动、阿里百炼都行，都是 OpenAI 兼容格式）
EMBED_BASE=https://api.siliconflow.cn/v1
EMBED_API_KEY=sk-你的向量key
EMBED_MODEL=BAAI/bge-m3

# 2. 重建索引时加 --embed
python build_index.py --source ./你的资料目录 --embed
```

2000 块走一遍大约几分钱，之后每次提问只算**一条**查询向量。
不配这三行也完全能用，界面会显示「检索方式：关键词（BM25）」。

**诚实的局限**

BM25 只认字面：问「怎么入门神秘学」而原文只写「神秘学导论」，同义改写会漏。
开向量模式能补上这类召回，但也不是万能——真正的长尾靠 **rerank 精排**（粗排 20 段、
再用 cross-encoder 挑 4 段）效果更好，那是下一步的事。

---

## 💾 会话持久化

聊天记录存在 `data/app.db`（SQLite，Python 标准库自带，零依赖）：

- 每条消息在流式结束时立刻落库，不是等整段生成完才写；
- 侧边栏「对话记录」可以切换、新建、删除会话；
- 第一句话自动成为会话标题；
- 数据库被 `.gitignore` 忽略——聊天记录属于隐私，不该进公开仓库。

关掉浏览器、重启进程、甚至把 `data/app.db` 拷到另一台机器，记录都还在。

**导出与搜索**

- 「⬇️ 导出 Markdown」把当前会话存成 `.md`：带时间、角色、思考过程、引用来源；
  来源和思考过程折叠成 `<details>`，在 Markdown 里默认收起，不干扰阅读。
- 「🔍 搜索历史」在全部消息里做子串匹配，命中片段带前后文，点一下就跳回那个会话。

搜索用 `LIKE` 而不是 SQLite 的 FTS5：FTS5 依赖分词器，中文默认切不动；会话量级最多
几千条，全表扫足够快，还省掉一套索引维护。用户输入里的 `%`、`_` 会被转义，不会把
「100%」变成通配符搜出一切。

> ⚠️ Streamlit Community Cloud 的文件系统是**临时**的，容器重启会清空。
> 想长期保存就部署到有持久磁盘的环境，或者把它当演示环境用。

---

## 🧩 换成别的模型服务

只要对方兼容 OpenAI 协议，改 `.env` 两行即可，不用改代码：

| 服务商 | `API_BASE` | `CHAT_MODEL` 示例 |
| --- | --- | --- |
| DeepSeek 官方 | `https://api.deepseek.com/v1` | `deepseek-chat` |
| 硅基流动 | `https://api.siliconflow.cn/v1` | `deepseek-ai/DeepSeek-V3` |
| 阿里百炼 | `https://dashscope.aliyuncs.com/compatible-mode/v1` | `qwen-plus` |
| 本地 Ollama | `http://localhost:11434/v1` | `qwen2.5:7b` |

> 用 Ollama 时 `API_KEY` 随便填个非空值即可（例如 `ollama`）。

---

## ❓ 常见问题

**`API Key 无效或已过期`（401）**
`.env` 里有多余空格、引号，或者复制时漏了几位。也可能是 Key 被删了，重新生成一个。

**`余额不足`（402）**
去服务商后台充值。DeepSeek 是预付费，余额为 0 会直接拒绝。

**`请求太频繁`（429）**
免费/低配账号有并发限制，等几秒或把请求频率降下来。

**勾了知识库却说「没检索到相关内容」**
先确认 `data/kb/chunks.jsonl` 存在（没有就 `python build_index.py --source ./资料目录`），
再确认问题里的词确实出现在资料中。BM25 只认**字面**，同义改写会漏——这是它的已知边界。

**Windows 命令行里中文显示成乱码**
这是控制台编码问题，不影响网页界面。在 `cmd` 里先执行 `chcp 65001`。

**`Port 8501 is already in use`**
上一次没关干净。换端口：`streamlit run app.py --server.port 8502`。

**我不小心把 `.env` 提交上去了怎么办**
1. 立刻去服务商后台**吊销并重新生成**那个 Key（旧 Key 已经泄露，删文件也没用）
2. 从 git 历史里移除：`git rm --cached .env && git commit -m "chore: 移除误提交的密钥"`
3. 以后的提交已经由 `.gitignore` 挡住

---

## 🗺️ 下一步能加什么

按「投入产出比」排序，每个都是独立的小任务：

1. **加 rerank 精排**——粗排 20 段，再用 cross-encoder 挑真正相关的 4 段，召回质量再上一阶
2. **多模型对比**——同一句话发给两个模型，左右分栏看差异
3. **流式输出的中止按钮**——长回答不想等了可以直接停
4. **语音输入**——Whisper 转文字后走同一条链路

---

## 📄 License

[MIT](LICENSE) —— 随便用、随便改，保留版权声明即可。
