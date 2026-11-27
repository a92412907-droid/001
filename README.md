# 💬 AI 对话助手

[![CI](https://github.com/你的用户名/ai-chat-app/actions/workflows/ci.yml/badge.svg)](https://github.com/你的用户名/ai-chat-app/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/python-3.10%2B-blue)](https://www.python.org/)
[![Streamlit](https://img.shields.io/badge/streamlit-1.36%2B-FF4B4B)](https://streamlit.io/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

一个**从 0 到 1 的最小可用 AI 应用**：Streamlit 做界面，DeepSeek 做大脑。
不到 800 行，但该有的都有——流式输出、多轮对话、本地知识库问答、出处标注、
错误提示说人话、34 个单元测试、GitHub Actions、密钥不进仓库。

> 目标不是做一个玩具，而是让你拥有一个**能继续长大的骨架**：跑通之后，加文件上传、加知识库、加多模型都只是往里塞模块。

---

## ✨ 功能

- **流式输出**：字是一个一个蹦出来的，不是干等十秒才整段出现
- **多轮对话**：上下文会一起送给模型
- **本地知识库问答（RAG）**：把自己的资料建成索引，回答时先检索、再作答，用 `[1]` `[2]` 标注出处
- **检索不依赖 embedding 接口**：BM25 用纯标准库实现，一个对话 key 就能跑完整链路
- **推理模型支持**：切到 `deepseek-reasoner` 时，先展示「思考过程」，再给答案
- **参数可调**：侧边栏换模型、调温度、改系统提示词、一键清空
- **错误说人话**：401 告诉你 Key 错了，402 告诉你余额不足，429 告诉你慢点，而不是甩一坨 traceback
- **密钥永不进仓库**：`.env` 在 `.gitignore` 里，公开仓库也安全
- **自带测试**：`python -m unittest` 跑通，GitHub Actions 每次 push 自动跑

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
├── app.py                      # 界面层：渲染、会话状态、交互
├── llm.py                      # 模型层：调用、配置、异常翻译
├── rag.py                      # 检索层：切块、BM25 打分、拼提示词
├── build_index.py              # 把资料目录建成知识库索引
├── data/
│   ├── sample/demo.md          # 示例资料，随仓库发布
│   └── kb/chunks.jsonl         # 生成的索引，被忽略，不入库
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

**为什么分两层？** `llm.py` 不认识 Streamlit，`app.py` 不认识 HTTP 状态码。
好处是：换界面（改成 Gradio / FastAPI）不用动模型层，换模型不用动界面，测试也只测模型层。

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

**诚实的局限**

BM25 是**词面匹配**：问「怎么入门神秘学」而原文只写「神秘学导论」，同义改写会漏召回。
要更强就换向量检索——用 bge-m3 这类模型把每个块算成向量，检索时算问题向量取余弦相似度。
接口不用变：保持 `Retriever.search(query, k)` 的签名，只换内部实现，界面一行都不用改。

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

1. **会话持久化**——把 `st.session_state` 换成 SQLite，刷新页面不丢历史
2. **把 BM25 换成向量检索**——同义词、改写提问也能召回；接口不变，只换 `Retriever` 内部实现
3. **多模型对比**——同一句话发给两个模型，左右分栏看差异
4. **流式输出的中止按钮**——长回答不想等了可以直接停
5. **语音输入**——Whisper 转文字后走同一条链路

---

## 📄 License

[MIT](LICENSE) —— 随便用、随便改，保留版权声明即可。
