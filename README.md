# 子夜星台 · SIDEREA NOCTE

[![Python](https://img.shields.io/badge/python-3.10%2B-blue)](https://www.python.org/)
[![Dependencies](https://img.shields.io/badge/frontend-zero%20deps-brightgreen)](web/)
[![Tests](https://img.shields.io/badge/tests-126-brightgreen)](tests/)

一个**占星 / 塔罗工作室站点**，外加一个吃自己旧书的知识库问答。
界面是三个手写文件的原生 HTML/CSS/JS，服务端只用 Python 标准库——没有框架、没有构建、没有 node_modules。

![首屏](docs/shot-hero.png)

<details>
<summary>服务区 / 塔罗牌 / 移动端</summary>

![服务](docs/shot-services.png)
![塔罗](docs/shot-tarot.png)
![牌义](docs/shot-card.png)
![典籍](docs/shot-library.png)
![阅读区](docs/shot-reading.png)

<img src="docs/shot-mobile.png" width="330" alt="移动端">

</details>

---

## 三层结构

| 层 | 在哪 | 做什么 |
| --- | --- | --- |
| 站点 | `web/index.html` `style.css` `main.js` | 首屏星盘、视差星空、塔罗卡、预约表单。零依赖零构建 |
| 服务 | `server.py` | 标准库 HTTP 服务：发静态页 + 一个 `POST /api/ask` 接口 |
| 知识 | `rag.py` `llm.py` `storage.py` | BM25 检索十本旧书的 2002 张卡片，交给模型作答并标注出处 |
| 后台 | `app.py`（Streamlit） | 生成栏目导读、管理会话记录，不对公众开放 |

界面层不懂检索，检索层不懂 HTTP，模型层不懂页面——换任何一层都不牵动其他层。

「典籍」区把知识库搬到了台面上：十本书的书脊（高度按篇幅变化）、七个栏目、
点开即读的导读。第一次打开某个栏目会现场写一篇（约 5 秒），之后读缓存不再花钱。

## 接口

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/api/books` | 书目与卡片数，供书脊使用 |
| GET | `/api/topics` | 七个栏目及是否已撰写 |
| GET | `/api/essay?slug=fengshui` | 栏目导读（Markdown 已转成 HTML，含出处） |
| POST | `/api/ask` | 提问，返回回答与引用片段 |

导读在服务端做 Markdown→HTML，**先转义再套标签**，模型输出里的尖括号不会变成代码。

## 设计的几条硬规矩

| 项 | 取值 | 理由 |
| --- | --- | --- |
| 底色 | `#0d0b1e → #1a1533` | 夜空纵深，不用纯黑 |
| 强调 | 暗金 `#c9a962` | 只走线条、描边、分隔符，绝不铺色块 |
| 正文 | 月光银 `#e8e4f0` @ 0.74 | 长文可读，不用纯白 |
| 标题 | Cormorant Garamond / 思源宋体 | 字距放宽到 `.24em` |
| 数字 | 衬线 + `tabular-nums` | 古籍记录感 |
| 动效 | 星盘 60s/圈，入场 0.8s，悬停 ≤0.55s | 像呼吸，不像表演 |

星盘是手写的 SVG（120 根刻度、12 个符号、六芒星、三层反向旋转），不是图片。
星空是 JS 生成的 196 颗星分三层，靠位移差做视差。

**无障碍**：`prefers-reduced-motion` 下关闭旋转、视差、倾动与入场；
`[data-reveal]` 只在 JS 生效时才隐藏（`html.js` 守卫），脚本挂了内容照样可读；
表单全程有 label，焦点有可见描边。

---

## 七十八张牌

大阿尔卡纳 22 张 + 小阿尔卡纳 56 张（权杖 / 圣杯 / 宝剑 / 星币，各 14 张），
**每一张都是手写 SVG**，没有一张图片文件、没有外链素材。

大牌借韦特体系的象征构图（愚者的悬崖、女祭司的两根柱子、命运之轮的轮盘、世界的花环），
但主体统一换成黑猫：同一只猫，六种姿态（端坐、仰卧、行走、直立、伏低、倒吊），配不同的道具与圆盘。

小牌是程序化生成的：点数牌按 1–10 排列对应数量的花色图样（权杖 / 圣杯 / 宝剑 / 星币），
宫廷牌（侍从 / 骑士 / 王后 / 国王）用不同的猫姿态加一顶王冠区分。56 张的牌义写在
`deck.js` 的 `MINOR_TEXT` 里，四花色 × 十四组正逆位。

点开任意一张，给出编号、牌名、关键词、正位、逆位，以及「画面」——画面那一栏写的是
这只猫在做什么，而不是复述符号。

> 造型是**几何剪影**风格，不是手绘插画。这个取舍是刻意的：78 张插画级 SVG 合起来
> 是几万行路径，而剪影 + 金线在暗底上足够辨认，也和整站的克制气质一致。

## 交互覆盖

页面上能点的东西都有实际去处，没有「看着像按钮但没反应」的元素：

| 元素 | 点击后 |
| --- | --- |
| 78 张牌（按花色切换） | 浮层：大幅牌面 + 牌义 |
| 三张服务卡 | 浮层：时长、形式、能拿到什么 |
| 十本书脊 | 浮层：该书两段原文（走 `/api/excerpt`） |
| 七个栏目 | 下方展开导读 |
| 问卜输入 | 调知识库作答，带出处 |
| 预约表单 | 校验并给出确认文案 |

浮层支持 Esc 关闭、点遮罩关闭、关闭后焦点回到触发元素。

## 三大功能

| 功能 | 页面 | 说明 |
| --- | --- | --- |
| 典籍问卜 | `index.html#oracle` | 检索十本书作答，**文中每条来源可点开看原文**；回答后给出 3 个延伸问题，点一下就接着问 |
| 塔罗占卜 | `tarot.html` | 时间之流 / 单张指引 / 凯尔特十字，抽牌 → 翻牌 → 解读 |
| 星盘关系 | `astro.html` | 双人出生信息 → 两张本命盘 + 合盘轮盘 + 交叉相位 + 关系解读 |

**塔罗**：78 张牌的牌义数据在前端（`deck.js`），抽牌时把位置、正逆位与含义一起发给 `/api/tarot`，
模型负责把它们串成一个故事，而不是复述牌义。

**星盘**：`astro.py` 用 JPL 近似根数算行星黄经、Meeus 简化项算月亮、数值求解上升点，
等宫制分宫。**误差约 1°**，星座交界日可能差一格，页面已标注。

## 转化 SOP

漏斗做成了页面的一部分，不是挂在外面的弹窗广告：

| 环节 | 落点 | 实现 |
| --- | --- | --- |
| 公域访问 | 首屏 | 导航常驻「今日剩余 N 次免费」徽章 |
| 免费体验 | 问卜 / 塔罗 / 星盘 | 每日 3 次，`localStorage` 计数，用尽后结果区改为引导 |
| 结果引导 | 每次解读之后 | 内嵌 `.cta-card`：「想就这次结果继续聊？」 |
| 留资 | `funnel.js` 浮层 | 称呼 + 微信/手机 + 想聊什么 → `POST /api/lead` 入库 |
| 私域沉淀 | 提交成功态 | 展示加微引导与二维码位（把图放到 `assets/qr.png` 即可） |

留资写入 SQLite 的 `leads` 表，服务端可以直接查。

## 接口

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/api/books` | 书目与卡片数 |
| GET | `/api/topics` | 七个栏目 |
| GET | `/api/essay?slug=` | 栏目导读（HTML，含出处） |
| GET | `/api/excerpt?title=` | 某本书的原文片段 |
| POST | `/api/ask` | 提问，返回回答 + 来源 + 3 个延伸问题 |
| POST | `/api/tarot` | 按牌阵与牌面生成解读 |
| POST | `/api/astro` | 排盘 + 合盘 + 关系解读 |
| POST | `/api/lead` | 保存留资 |

## 快速开始

### 最简单：双击

```
start.bat     →  站点        http://localhost:8501
admin.bat     →  后台工作台  http://localhost:8501
```

项目里已经带了便携版 Python（`.python/`，约 400MB，不进仓库），双击即用。

### 命令行

```bash
python server.py --port 8501          # 站点
python -m streamlit run app.py        # 后台工作台
```

首次运行会把 `.env.example` 复制成 `.env`，填上 `API_KEY` 再启动。

### 让问卜用上你自己的书

```bash
python build_index.py --source ./你的资料目录      # 支持 .txt/.md，装了 pypdf 可读 .pdf
python build_index.py --source ./资料 --embed      # 额外算向量（需要 EMBED_API_KEY）
```

索引落在 `data/kb/chunks.jsonl`，被 `.gitignore` 忽略——资料可能有版权，不该进公开仓库。

---

## 项目结构

```
├── web/
│   ├── index.html          # 落地页：首屏、服务、78 张牌、典籍、问卜、预约
│   ├── tarot.html          # 塔罗占卜：选阵 → 抽牌 → 翻牌 → 解读
│   ├── astro.html          # 星盘关系：双人信息 → 合盘 → 解读
│   ├── style.css           # 主题、星盘、卡片、浮层、响应式
│   ├── deck.js             # 78 张牌：绘制引擎 + 牌义数据
│   ├── funnel.js           # 免费额度、留资浮层、转化卡片
│   ├── tarot.js            # 牌阵与翻牌交互
│   ├── astro.js            # 双轮盘 SVG、相位表、表单
│   └── main.js             # 星空、星盘、视差、浮层、问卜
├── astro.py                # 简化星历：行星黄经、上升点、宫位、相位
├── server.py               # 标准库 HTTP 服务 + /api/ask
├── rag.py                  # 切块检索：BM25 / 向量 / RRF 融合
├── llm.py                  # 模型调用，异常翻译成中文
├── storage.py              # SQLite：会话、消息、导读缓存
├── embeddings.py           # 可选的向量化客户端
├── content.py              # 栏目定义与导读提示词
├── app.py / views.py        # 后台工作台（Streamlit）
├── start.bat / admin.bat   # 纯 ASCII 入口
├── launch.ps1              # 真正的启动逻辑（UTF-8 BOM）
└── tests/                  # 126 个测试，不联网、不需要 Key
```

> `start.bat` 必须是纯 ASCII：cmd.exe 按系统编码解析批处理，混入 UTF-8 中文会把命令拆断。
> 中文提示都在 `launch.ps1` 里。

---

## 常见问题

**问卜说「连不上典籍库」**
`server.py` 没在跑，或者 `data/kb/chunks.jsonl` 不存在。先 `python build_index.py`。

**回答里没有出处**
模型没按提示词标注。把 `rag.py` 里 `RAG_SYSTEM_PROMPT` 的第 2 条保留着，它是防止自由发挥的主要手段。

**字体不像宋体**
Cormorant / Noto Serif 从 Google Fonts 加载，国内可能被挡。回退链已经写了本地宋体，样子会差一点但不塌。

**改了 CSS 没生效**
浏览器缓存。硬刷新（Ctrl+F5）。

**`.env` 提交上去了怎么办**
立刻去服务商后台吊销那个 Key——删文件没用，git 历史里还在。然后 `git rm --cached .env`。

---

## 部署

站点和接口是一体的（`/api/*` 要跑 Python），所以不能丢给纯静态托管，需要一台能跑 Python 的机器。

### 免费方案：Render（免备案、不用信用卡）

仓库里带了 `render.yaml`，可以直接一键拉起：

1. 用 GitHub 登录 <https://render.com>
2. **New → Blueprint** → 选这个仓库 → Render 会读到 `render.yaml`
3. 它只问你一项：`API_KEY`（填你的 DeepSeek key）
4. 点 **Apply**，等 3–5 分钟

拿到地址形如 `https://siderea-nocte.onrender.com`。

**免费层的三个限制**（必须知道）：

- 15 分钟没人访问会休眠，下次访问冷启动 30–60 秒
- 文件系统是临时的：`data/app.db` 里的会话与留资，**重新部署就没了**
- 内存 512MB，够用但不宽裕

### 自己的 VPS

```bash
pip install -r requirements.txt
python build_index.py --source ./你的资料     # 可选：建你自己的知识库
PORT=8000 python server.py                    # 会绑 0.0.0.0
```

前面挂 Nginx 做 HTTPS 即可。

### 关于知识库

`data/kb/` 被 `.gitignore` 排除（可能有版权），所以线上没有正式索引。
服务会**自动把 `data/sample/` 下的每个 .md 当作一本书**建一个临时库，
保证问卜和典籍区能跑。这三份示例资料是为演示检索与出处标注自写的，不是古籍原文。
想用自己的资料，就在服务器上放好文件再跑一次 `build_index.py`。

---

## License

[MIT](LICENSE) —— 随便用、随便改，保留版权声明即可。
