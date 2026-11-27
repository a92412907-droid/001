"""视觉主题：把 Streamlit 的默认样式压下去，换成暗色秘境风。

Streamlit 是拿 Python 写前端的框架，原生样式偏「内部工具」。
能改的东西其实不少，靠三条路：

1. **注入 CSS**：覆盖 `data-testid` 选择器，改颜色、圆角、动效；
2. **原生 HTML 片段**：`st.markdown(unsafe_allow_html=True)`，用来做卡片、标题这类只读区块；
3. **config.toml**：改主题基色。

注意两点现实约束：
- 动效会在每次重跑时重播（Streamlit 会重建 DOM），所以时长都压在 0.4s 以内，
  重播时看起来只是「轻轻一顿」，不刺眼；
- `data-testid` 是内部标记，升级 Streamlit 可能变，所以样式都写成「无害降级」：
  选择器失效时页面只是回到默认样式，不会错位。
"""

from __future__ import annotations

import streamlit as st

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Cormorant+Garamond:wght@300;500;600&family=Noto+Serif+SC:wght@300;500&display=swap');

:root{
  --ink:#08060e;
  --violet:#8b5cf6;
  --violet-soft:#c4a7ff;
  --gold:#d8b871;
  --text:#eae3f8;
  --muted:#a294c4;
  --line:rgba(160,120,255,.16);
}

/* ---------- 底色：三层径向渐变叠一层竖向渐变，模拟「深空」 ---------- */
.stApp{
  background:
    radial-gradient(1100px 620px at 12% -8%, rgba(139,92,246,.20), transparent 62%),
    radial-gradient(900px 480px at 88% -2%, rgba(216,184,113,.10), transparent 58%),
    radial-gradient(1200px 760px at 50% 112%, rgba(84,44,170,.22), transparent 62%),
    linear-gradient(180deg,#08060e 0%,#0c0817 38%,#08060e 100%);
  background-attachment: fixed;
}

/* ---------- 流光：三个模糊光斑缓慢漂移 ---------- */
.aurora{position:fixed;inset:0;z-index:0;pointer-events:none;overflow:hidden}
.aurora i{
  position:absolute;display:block;border-radius:50%;
  filter:blur(80px);opacity:.34;will-change:transform;
}
.aurora i:nth-child(1){width:46vw;height:46vw;left:-10vw;top:-12vw;
  background:radial-gradient(circle,#7c4dff 0%,transparent 68%);
  animation:drift-a 26s ease-in-out infinite alternate}
.aurora i:nth-child(2){width:38vw;height:38vw;right:-8vw;top:12vh;
  background:radial-gradient(circle,#b98b2f 0%,transparent 70%);
  animation:drift-b 32s ease-in-out infinite alternate}
.aurora i:nth-child(3){width:52vw;height:52vw;left:22vw;bottom:-28vw;
  background:radial-gradient(circle,#5b2bd6 0%,transparent 70%);
  animation:drift-c 38s ease-in-out infinite alternate}

@keyframes drift-a{from{transform:translate3d(0,0,0) scale(1)}to{transform:translate3d(6vw,5vh,0) scale(1.14)}}
@keyframes drift-b{from{transform:translate3d(0,0,0) scale(1.06)}to{transform:translate3d(-5vw,7vh,0) scale(.94)}}
@keyframes drift-c{from{transform:translate3d(0,0,0) scale(1)}to{transform:translate3d(-7vw,-6vh,0) scale(1.12)}}

/* 内容压在流光之上 */
[data-testid="stAppViewContainer"] > .main{position:relative;z-index:1}
.block-container{padding-top:2.2rem;max-width:1180px}
html{scroll-behavior:smooth}

/* ---------- 暗角：让画面有电影感，注意力收向中间 ---------- */
.stApp::after{
  content:"";position:fixed;inset:0;pointer-events:none;z-index:0;
  background:
    radial-gradient(ellipse 82% 66% at 50% 6%, transparent 52%, rgba(0,0,0,.42) 100%),
    linear-gradient(180deg, rgba(0,0,0,.16) 0%, transparent 16%, transparent 84%, rgba(0,0,0,.30) 100%);
}
/* 内容必须整体抬到暗角之上，否则会被压暗 */
[data-testid="stAppViewContainer"]{position:relative;z-index:1}

/* ---------- 隐藏 Streamlit 的开发工具条，让它像个正经网站 ---------- */
[data-testid="stToolbar"]{display:none}
[data-testid="stDecoration"]{display:none}
[data-testid="stStatusWidget"]{display:none}
#MainMenu{visibility:hidden}
footer{visibility:hidden}
[data-testid="stHeader"]{background:transparent;height:0}

/* ---------- 标题与文字 ---------- */
h1,h2,h3{letter-spacing:.03em;font-weight:500}
h2,h3{position:relative;margin-top:1.6rem}
h2::before,h3::before{
  content:"◆";color:rgba(216,184,113,.8);font-size:.62em;
  margin-right:.55rem;vertical-align:.12em;
  filter:drop-shadow(0 0 8px rgba(216,184,113,.55));
}
/* 侧边栏的小标题是导航，不需要装饰符 */
[data-testid="stSidebar"] h2::before,[data-testid="stSidebar"] h3::before{content:none}
.hero{padding:2.4rem 0 1.6rem;margin-bottom:1.8rem;position:relative;animation:rise .5s ease both}
.hero::after{
  content:"";position:absolute;left:0;right:0;bottom:0;height:1px;
  background:linear-gradient(90deg,transparent,rgba(160,120,255,.55),rgba(216,184,113,.35),transparent);
  background-size:200% 100%;animation:sweep 8s linear infinite;
}
@keyframes sweep{from{background-position:0% 0}to{background-position:200% 0}}
@keyframes rise{from{opacity:0;transform:translateY(12px)}to{opacity:1;transform:none}}

.hero .kicker{
  font-family:'Cormorant Garamond',Georgia,serif;
  font-size:.78rem;letter-spacing:.42em;text-transform:uppercase;
  color:rgba(196,167,255,.75);margin-bottom:.7rem;
}
.hero h1{
  font-family:'Cormorant Garamond','Noto Serif SC',Georgia,'Songti SC',serif;
  font-size:3.3rem;line-height:1.1;margin:0;font-weight:500;
  background:linear-gradient(96deg,#f1e8ff 0%,#c4a7ff 42%,#d8b871 100%);
  -webkit-background-clip:text;background-clip:text;color:transparent;
  filter:drop-shadow(0 6px 30px rgba(139,92,246,.30));
}
.hero p{color:var(--muted);margin:.9rem 0 0;font-size:1rem;line-height:1.85;max-width:62ch}
.hero p strong{color:var(--violet-soft);font-weight:500}

/* 正文可读性：行距拉大、颜色提亮，长文才好读 */
[data-testid="stMarkdownContainer"] p{line-height:1.92;color:#d6ccea}
[data-testid="stMarkdownContainer"] li{line-height:1.85;color:#d6ccea;margin-bottom:.35rem}

/* ---------- 统计卡 ---------- */
.stat{
  background:linear-gradient(155deg,rgba(38,26,62,.55),rgba(14,10,24,.35));
  border:1px solid var(--line);border-radius:16px;padding:1.15rem 1.3rem;
  transition:border-color .35s ease, transform .35s ease;
}
.stat:hover{border-color:rgba(180,140,255,.42);transform:translateY(-3px)}
.stat .v{
  font-family:'Cormorant Garamond',Georgia,serif;font-size:2.3rem;line-height:1;
  color:var(--gold);text-shadow:0 0 26px rgba(216,184,113,.32);
}
.stat .l{color:var(--muted);font-size:.82rem;letter-spacing:.16em;margin-top:.5rem;text-transform:uppercase}

/* ---------- 卡片（st.container(border=True)） ---------- */
div[data-testid="stVerticalBlockBorderWrapper"]{
  background:linear-gradient(160deg,rgba(34,23,56,.62),rgba(14,10,24,.42));
  border:1px solid var(--line);
  border-radius:18px;
  backdrop-filter:blur(12px);
  -webkit-backdrop-filter:blur(12px);
  transition:transform .38s cubic-bezier(.2,.8,.2,1),border-color .38s ease,box-shadow .38s ease;
  animation:rise .45s ease both;
}
div[data-testid="stVerticalBlockBorderWrapper"]:hover{
  transform:translateY(-4px);
  border-color:rgba(184,146,255,.46);
  box-shadow:0 22px 54px -18px rgba(112,64,220,.55), 0 0 0 1px rgba(184,146,255,.10) inset;
}

/* ---------- 按钮 ---------- */
.stButton > button{
  border-radius:12px;
  border:1px solid rgba(160,120,255,.26);
  background:linear-gradient(120deg,rgba(139,92,246,.16),rgba(139,92,246,.05));
  color:var(--text);
  transition:transform .25s ease,border-color .25s ease,box-shadow .25s ease,background .25s ease;
}
.stButton > button:hover{
  transform:translateY(-1px);
  border-color:rgba(200,170,255,.62);
  background:linear-gradient(120deg,rgba(139,92,246,.30),rgba(139,92,246,.12));
  box-shadow:0 0 26px -6px rgba(139,92,246,.75);
}
.stButton > button:active{transform:translateY(0)}
.stButton > button[kind="primary"]{
  background:linear-gradient(120deg,rgba(139,92,246,.62),rgba(88,48,180,.45));
  border-color:rgba(200,170,255,.52);
  box-shadow:0 0 22px -8px rgba(139,92,246,.9), inset 0 0 0 1px rgba(255,255,255,.05);
  color:#f7f1ff;
}
.stButton > button[kind="primary"]:hover{
  background:linear-gradient(120deg,rgba(150,105,255,.75),rgba(100,58,200,.55));
  box-shadow:0 0 30px -6px rgba(139,92,246,1);
}

/* ---------- 侧边栏 ---------- */
[data-testid="stSidebar"]{
  background:linear-gradient(180deg,rgba(16,11,27,.94),rgba(8,6,14,.97));
  border-right:1px solid rgba(160,120,255,.12);
}
[data-testid="stSidebar"] .stButton > button{text-align:left;justify-content:flex-start}

/* ---------- 指标、代码块、分隔线 ---------- */
[data-testid="stMetricValue"]{
  font-family:'Cormorant Garamond',Georgia,serif;color:var(--gold);
  text-shadow:0 0 20px rgba(216,184,113,.30);
}
hr{border:0;height:1px;
  background:linear-gradient(90deg,transparent,rgba(160,120,255,.38),transparent)}
code{border-radius:6px}
::selection{background:rgba(139,92,246,.45);color:#fff}

/* ---------- 滚动条 ---------- */
::-webkit-scrollbar{width:10px;height:10px}
::-webkit-scrollbar-track{background:transparent}
::-webkit-scrollbar-thumb{
  background:linear-gradient(180deg,rgba(139,92,246,.55),rgba(90,45,180,.45));
  border-radius:10px;border:2px solid #08060e;
}
::-webkit-scrollbar-thumb:hover{background:rgba(160,120,255,.75)}

/* ---------- 聊天气泡 ---------- */
[data-testid="stChatMessage"]{
  background:rgba(24,17,40,.45);
  border:1px solid rgba(160,120,255,.12);
  border-radius:16px;
  animation:rise .4s ease both;
}

/* ---------- 栏目标题行 ---------- */
div[data-testid="stVerticalBlockBorderWrapper"] div[data-testid="stVerticalBlock"]{gap:.42rem}
div[data-testid="stVerticalBlockBorderWrapper"] .stButton{margin-top:.1rem}
div[data-testid="stVerticalBlockBorderWrapper"] .stButton > button{
  padding:.28rem .85rem;font-size:.84rem;letter-spacing:.04em;
  border-radius:999px;border-color:rgba(160,120,255,.3);
}
.card-head{display:flex;align-items:center;gap:.6rem;margin:-.15rem 0 0}
.card-head .emoji{font-size:1.4rem;filter:drop-shadow(0 0 12px rgba(196,167,255,.55))}
.card-head .name{font-size:1.1rem;font-weight:500;letter-spacing:.02em;color:#f2ecff}
.card-head .pill{
  margin-left:auto;display:inline-flex;align-items:center;gap:.42rem;
  font-size:.72rem;letter-spacing:.12em;color:var(--muted);
  border:1px solid rgba(160,120,255,.22);border-radius:999px;
  padding:.2rem .6rem;background:rgba(139,92,246,.08);
}
.card-tag{color:var(--muted);font-size:.9rem;line-height:1.7;margin-top:.1rem}
.card-meta{
  color:rgba(162,148,196,.62);font-size:.74rem;letter-spacing:.06em;
  margin-top:.05rem;padding-top:.45rem;border-top:1px dashed rgba(160,120,255,.14);
}
.dot{width:6px;height:6px;border-radius:50%;display:inline-block;
  background:rgba(162,148,196,.5)}
.dot.on{background:#7ef0c0;box-shadow:0 0 10px rgba(126,240,192,.85);
  animation:pulse 2.6s ease-in-out infinite}
@keyframes pulse{0%,100%{opacity:.6;transform:scale(1)}50%{opacity:1;transform:scale(1.3)}}

/* ---------- 无障碍：尊重系统的减少动效设置 ---------- */
@media (prefers-reduced-motion: reduce){
  .aurora i, .hero, .hero::after,
  div[data-testid="stVerticalBlockBorderWrapper"],
  [data-testid="stChatMessage"]{animation:none !important}
  .stButton > button{transition:none}
}
</style>
"""

BACKGROUND = """
<div class="aurora" aria-hidden="true"><i></i><i></i><i></i></div>
"""


def inject() -> None:
    """在每个页面最前面调用一次，把主题铺上去。"""
    st.markdown(CSS + BACKGROUND, unsafe_allow_html=True)


def stat_card(value: str, label: str) -> str:
    """纯展示的统计卡，用原生 HTML 写，动效和排版比 st.metric 自由。"""
    return f'<div class="stat"><div class="v">{value}</div><div class="l">{label}</div></div>'
