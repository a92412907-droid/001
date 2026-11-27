/* ============================================================
   大阿尔卡纳 22 张 · 牌面绘制引擎
   ------------------------------------------------------------
   画面语言：深靛底 + 金色圆盘 + 黑猫剪影（描一圈极细金边）
   + 韦特体系的象征道具（杯、剑、杖、币、塔、轮…）
   全部手写 SVG，无外链、无版权素材。
   ============================================================ */

(() => {
  "use strict";

  const W = 240;
  const H = 400;

  /* ---------------- 黑猫：六个基础姿态 ---------------- */
  const CAT_FILL = "#0a0714";
  const CAT_EDGE = "rgba(201,169,98,.55)";
  const EYE = "#c9a962";

  function star(x, y, r, o) {
    return `<path d="M${x} ${y - r}L${x + r * 0.3} ${y - r * 0.3}L${x + r} ${y}L${x + r * 0.3} ${y + r * 0.3}L${x} ${y + r}L${x - r * 0.3} ${y + r * 0.3}L${x - r} ${y}L${x - r * 0.3} ${y - r * 0.3}Z" fill="${EYE}" opacity="${o || 0.75}"/>`;
  }

  function head(cx, cy, r, tilt) {
    const t = tilt || 0;
    return `<g transform="rotate(${t} ${cx} ${cy})">
      <path d="M${cx - r} ${cy - r * 0.55}L${cx - r * 0.72} ${cy - r * 1.55}L${cx - r * 0.18} ${cy - r * 1.02}Z"
            fill="${CAT_FILL}" stroke="${CAT_EDGE}" stroke-width="0.8"/>
      <path d="M${cx + r} ${cy - r * 0.55}L${cx + r * 0.72} ${cy - r * 1.55}L${cx + r * 0.18} ${cy - r * 1.02}Z"
            fill="${CAT_FILL}" stroke="${CAT_EDGE}" stroke-width="0.8"/>
      <ellipse cx="${cx}" cy="${cy}" rx="${r}" ry="${r * 0.92}" fill="${CAT_FILL}" stroke="${CAT_EDGE}" stroke-width="0.8"/>
      <ellipse cx="${cx - r * 0.36}" cy="${cy - r * 0.05}" rx="${r * 0.16}" ry="${r * 0.21}" fill="${EYE}"/>
      <ellipse cx="${cx + r * 0.36}" cy="${cy - r * 0.05}" rx="${r * 0.16}" ry="${r * 0.21}" fill="${EYE}"/>
      <path d="M${cx - r * 0.1} ${cy + r * 0.34}L${cx + r * 0.1} ${cy + r * 0.34}L${cx} ${cy + r * 0.46}Z" fill="${EYE}" opacity=".8"/>
    </g>`;
  }

  function tail(d, width) {
    return `<path d="${d}" fill="none" stroke="${CAT_FILL}" stroke-width="${width || 11}" stroke-linecap="round"/>
            <path d="${d}" fill="none" stroke="${CAT_EDGE}" stroke-width="${(width || 11) + 1.2}" stroke-linecap="round" opacity=".28"/>`;
  }

  const POSES = {
    // 端坐：梨形身 + 前腿 + 后胯，尾巴绕到右侧
    sit() {
      return `
        ${tail("M150 292 C178 288 186 268 176 246", 10)}
        <ellipse cx="99" cy="284" rx="21" ry="17" fill="${CAT_FILL}" stroke="${CAT_EDGE}" stroke-width="0.7"/>
        <ellipse cx="141" cy="284" rx="21" ry="17" fill="${CAT_FILL}" stroke="${CAT_EDGE}" stroke-width="0.7"/>
        <path d="M120 176 C100 176 86 200 84 232 C82 268 98 296 120 296
                 C142 296 158 268 156 232 C154 200 140 176 120 176 Z"
              fill="${CAT_FILL}" stroke="${CAT_EDGE}" stroke-width="0.8"/>
        <rect x="105" y="246" width="11" height="52" rx="5.5" fill="${CAT_FILL}" stroke="${CAT_EDGE}" stroke-width="0.6"/>
        <rect x="124" y="246" width="11" height="52" rx="5.5" fill="${CAT_FILL}" stroke="${CAT_EDGE}" stroke-width="0.6"/>
        ${head(120, 150, 26, 0)}`;
    },
    // 仰首：尾巴竖起成 S 形
    sit_tail() {
      return `
        ${tail("M148 290 C180 282 184 236 164 206 C154 190 170 172 180 164", 9)}
        <ellipse cx="100" cy="284" rx="20" ry="16" fill="${CAT_FILL}" stroke="${CAT_EDGE}" stroke-width="0.7"/>
        <ellipse cx="140" cy="284" rx="20" ry="16" fill="${CAT_FILL}" stroke="${CAT_EDGE}" stroke-width="0.7"/>
        <path d="M120 178 C101 178 88 200 86 230 C84 266 99 294 120 294
                 C141 294 156 266 154 230 C152 200 139 178 120 178 Z"
              fill="${CAT_FILL}" stroke="${CAT_EDGE}" stroke-width="0.8"/>
        <rect x="106" y="248" width="10" height="50" rx="5" fill="${CAT_FILL}" stroke="${CAT_EDGE}" stroke-width="0.6"/>
        <rect x="124" y="248" width="10" height="50" rx="5" fill="${CAT_FILL}" stroke="${CAT_EDGE}" stroke-width="0.6"/>
        ${head(120, 152, 25, -4)}`;
    },
    // 行走：侧面，四腿，尾巴上扬
    walk() {
      return `
        ${tail("M182 258 C206 246 208 218 196 200", 9)}
        <ellipse cx="128" cy="264" rx="52" ry="30" fill="${CAT_FILL}" stroke="${CAT_EDGE}" stroke-width="0.8"/>
        <rect x="88" y="286" width="9" height="32" rx="4.5" fill="${CAT_FILL}" stroke="${CAT_EDGE}" stroke-width="0.5"/>
        <rect x="109" y="292" width="9" height="28" rx="4.5" fill="${CAT_FILL}" stroke="${CAT_EDGE}" stroke-width="0.5"/>
        <rect x="147" y="292" width="9" height="28" rx="4.5" fill="${CAT_FILL}" stroke="${CAT_EDGE}" stroke-width="0.5"/>
        <rect x="167" y="286" width="9" height="32" rx="4.5" fill="${CAT_FILL}" stroke="${CAT_EDGE}" stroke-width="0.5"/>
        ${head(88, 226, 25, -12)}`;
    },
    // 侧卧：身体横陈，头抬起
    lie() {
      return `
        ${tail("M80 300 C52 306 44 282 58 264", 9)}
        <ellipse cx="134" cy="296" rx="58" ry="24" fill="${CAT_FILL}" stroke="${CAT_EDGE}" stroke-width="0.8"/>
        <ellipse cx="86" cy="308" rx="12" ry="5.5" fill="${CAT_FILL}" stroke="${CAT_EDGE}" stroke-width="0.6"/>
        ${head(86, 254, 24, 10)}`;
    },
    // 直立：后腿站立，前爪抬起
    rear() {
      return `
        ${tail("M158 300 C190 292 194 258 174 240", 9)}
        <path d="M124 190 C102 194 92 218 94 250 C96 284 108 304 124 304
                 C140 304 152 284 154 250 C156 218 146 194 124 190 Z"
              fill="${CAT_FILL}" stroke="${CAT_EDGE}" stroke-width="0.8"/>
        <path d="M104 206 C96 182 104 164 118 160" fill="none" stroke="${CAT_FILL}" stroke-width="9" stroke-linecap="round"/>
        <path d="M146 210 C158 188 152 168 138 162" fill="none" stroke="${CAT_FILL}" stroke-width="9" stroke-linecap="round"/>
        <ellipse cx="108" cy="308" rx="13" ry="6" fill="${CAT_FILL}" stroke="${CAT_EDGE}" stroke-width="0.6"/>
        <ellipse cx="144" cy="308" rx="13" ry="6" fill="${CAT_FILL}" stroke="${CAT_EDGE}" stroke-width="0.6"/>
        ${head(124, 176, 25, 0)}`;
    },
    // 伏低：压低身体，蓄势
    crouch() {
      return `
        ${tail("M76 294 C54 284 54 264 68 254", 8)}
        <ellipse cx="128" cy="290" rx="54" ry="22" fill="${CAT_FILL}" stroke="${CAT_EDGE}" stroke-width="0.8"/>
        <ellipse cx="92" cy="306" rx="11" ry="5" fill="${CAT_FILL}" stroke="${CAT_EDGE}" stroke-width="0.6"/>
        <ellipse cx="162" cy="306" rx="11" ry="5" fill="${CAT_FILL}" stroke="${CAT_EDGE}" stroke-width="0.6"/>
        ${head(84, 266, 23, -16)}`;
    },
    // 倒吊：由端坐姿态整体翻转
    hang() {
      return `<g transform="rotate(180 120 236)">${POSES.sit()}</g>`;
    },
  };

  function cat(pose) {
    const fn = POSES[pose] || POSES.sit;
    return `<g class="cat">${fn()}</g>`;
  }

  /* ---------------- 象征道具 ---------------- */
  const P = {
    sun: (x, y, r) => `<g class="prop">
      <circle cx="${x}" cy="${y}" r="${r}" fill="url(#g-sun)"/>
      <circle cx="${x}" cy="${y}" r="${r}" fill="none" stroke="${EYE}" stroke-width="0.8" opacity=".55"/>
      ${Array.from({ length: 12 }, (_, i) => {
        const a = (i * Math.PI) / 6;
        return `<line x1="${(x + Math.cos(a) * (r + 5)).toFixed(1)}" y1="${(y + Math.sin(a) * (r + 5)).toFixed(1)}"
                      x2="${(x + Math.cos(a) * (r + 13)).toFixed(1)}" y2="${(y + Math.sin(a) * (r + 13)).toFixed(1)}"
                      stroke="${EYE}" stroke-width="1" opacity=".5" stroke-linecap="round"/>`;
      }).join("")}
    </g>`,
    moon: (x, y, r) => `<g class="prop">
      <circle cx="${x}" cy="${y}" r="${r}" fill="url(#g-moon)"/>
      <path d="M${x + r * 0.42} ${y - r * 0.86} a ${r} ${r} 0 1 0 0 ${r * 1.72} a ${r * 0.86} ${r * 0.86} 0 1 1 0 ${-r * 1.72} Z"
            fill="#0e0b1c" opacity=".92"/>
      <circle cx="${x}" cy="${y}" r="${r}" fill="none" stroke="${EYE}" stroke-width="0.8" opacity=".45"/>
    </g>`,
    cup: (x, y, s) => `<g class="prop" transform="translate(${x} ${y}) scale(${s || 1})">
      <path d="M-13 -12 L13 -12 A13 13 0 0 1 -13 -12 Z" fill="none" stroke="${EYE}" stroke-width="1.6"/>
      <path d="M-2 0 L-2 12 M2 0 L2 12" stroke="${EYE}" stroke-width="1.4"/>
      <path d="M-9 14 L9 14" stroke="${EYE}" stroke-width="1.8" stroke-linecap="round"/>
      <path d="M13 -12 a10 10 0 0 1 0 16" fill="none" stroke="${EYE}" stroke-width="1.2" opacity=".7"/>
    </g>`,
    sword: (x, y, s, rot) => `<g class="prop" transform="translate(${x} ${y}) rotate(${rot || 0}) scale(${s || 1})">
      <path d="M0 -46 L4 -34 L4 14 L-4 14 L-4 -34 Z" fill="none" stroke="${EYE}" stroke-width="1.4"/>
      <path d="M-13 14 L13 14" stroke="${EYE}" stroke-width="2" stroke-linecap="round"/>
      <path d="M0 14 L0 30" stroke="${EYE}" stroke-width="2" stroke-linecap="round"/>
      <circle cx="0" cy="33" r="3" fill="${EYE}" opacity=".8"/>
    </g>`,
    wand: (x, y, s, rot) => `<g class="prop" transform="translate(${x} ${y}) rotate(${rot || 0}) scale(${s || 1})">
      <path d="M0 -34 L0 34" stroke="${EYE}" stroke-width="2.6" stroke-linecap="round"/>
      <path d="M0 -40 L0 -34" stroke="${EYE}" stroke-width="3.4" stroke-linecap="round"/>
      <circle cx="0" cy="-44" r="3" fill="${EYE}"/>
    </g>`,
    coin: (x, y, s) => `<g class="prop" transform="translate(${x} ${y}) scale(${s || 1})">
      <circle r="13" fill="none" stroke="${EYE}" stroke-width="1.6"/>
      <circle r="8" fill="none" stroke="${EYE}" stroke-width="0.8" opacity=".6"/>
      ${star(0, 0, 6, 0.85)}
    </g>`,
    infinity: (x, y, s) => `<g class="prop" transform="translate(${x} ${y}) scale(${s || 1})">
      <path d="M0 0 C-8 -11 -24 -9 -24 0 C-24 9 -8 11 0 0 C8 -11 24 -9 24 0 C24 9 8 11 0 0 Z"
            fill="none" stroke="${EYE}" stroke-width="1.5"/>
    </g>`,
    crown: (x, y, s) => `<g class="prop" transform="translate(${x} ${y}) scale(${s || 1})">
      <path d="M-18 6 L-18 -10 L-9 -1 L0 -12 L9 -1 L18 -10 L18 6 Z" fill="none" stroke="${EYE}" stroke-width="1.5" stroke-linejoin="round"/>
      <path d="M-18 10 L18 10" stroke="${EYE}" stroke-width="1.2" opacity=".7"/>
    </g>`,
    tower: (x, y, s) => `<g class="prop" transform="translate(${x} ${y}) scale(${s || 1})">
      <path d="M-16 40 L-16 -16 L16 -16 L16 40 Z" fill="none" stroke="${EYE}" stroke-width="1.5"/>
      <path d="M-16 -16 L-20 -26 M16 -16 L20 -26 M0 -16 L0 -26" stroke="${EYE}" stroke-width="1.2"/>
      <path d="M-16 -6 L16 -6" stroke="${EYE}" stroke-width="1" opacity=".6"/>
      <rect x="-6" y="14" width="12" height="16" fill="none" stroke="${EYE}" stroke-width="1.1"/>
    </g>`,
    wheel: (x, y, r) => `<g class="prop">
      <circle cx="${x}" cy="${y}" r="${r}" fill="none" stroke="${EYE}" stroke-width="1.6"/>
      <circle cx="${x}" cy="${y}" r="${r * 0.32}" fill="none" stroke="${EYE}" stroke-width="1.2"/>
      ${Array.from({ length: 8 }, (_, i) => {
        const a = (i * Math.PI) / 4;
        return `<line x1="${(x + Math.cos(a) * r * 0.32).toFixed(1)}" y1="${(y + Math.sin(a) * r * 0.32).toFixed(1)}"
                      x2="${(x + Math.cos(a) * r).toFixed(1)}" y2="${(y + Math.sin(a) * r).toFixed(1)}"
                      stroke="${EYE}" stroke-width="0.9" opacity=".7"/>`;
      }).join("")}
    </g>`,
    scales: (x, y, s) => `<g class="prop" transform="translate(${x} ${y}) scale(${s || 1})">
      <path d="M0 -22 L0 16" stroke="${EYE}" stroke-width="1.6"/>
      <path d="M-24 -16 L24 -16" stroke="${EYE}" stroke-width="1.6"/>
      <path d="M-24 -16 L-32 4 M24 -16 L32 4" stroke="${EYE}" stroke-width="1" opacity=".7"/>
      <path d="M-32 4 a8 8 0 0 0 16 0" fill="none" stroke="${EYE}" stroke-width="1.4"/>
      <path d="M16 4 a8 8 0 0 0 16 0" fill="none" stroke="${EYE}" stroke-width="1.4" transform="translate(8 0)"/>
      <path d="M-10 16 L10 16" stroke="${EYE}" stroke-width="1.8" stroke-linecap="round"/>
    </g>`,
    scythe: (x, y, s) => `<g class="prop" transform="translate(${x} ${y}) scale(${s || 1})">
      <path d="M0 -46 C13 -44 19 -33 16 -22" fill="none" stroke="${EYE}" stroke-width="2.2" stroke-linecap="round"/>
      <path d="M0 -46 L0 38" stroke="${EYE}" stroke-width="2" stroke-linecap="round"/>
    </g>`,
    lantern: (x, y, s) => `<g class="prop" transform="translate(${x} ${y}) scale(${s || 1})">
      <path d="M-9 -6 L9 -6 L7 12 L-7 12 Z" fill="none" stroke="${EYE}" stroke-width="1.5"/>
      <path d="M-4 -6 L-4 -12 L4 -12 L4 -6" fill="none" stroke="${EYE}" stroke-width="1.3"/>
      <circle cx="0" cy="3" r="4" fill="${EYE}" opacity=".85"/>
      <circle cx="0" cy="3" r="13" fill="url(#g-glow)"/>
    </g>`,
    key: (x, y, s, rot) => `<g class="prop" transform="translate(${x} ${y}) rotate(${rot || 0}) scale(${s || 1})">
      <circle cx="0" cy="-11" r="6" fill="none" stroke="${EYE}" stroke-width="1.5"/>
      <path d="M0 -5 L0 20" stroke="${EYE}" stroke-width="1.8" stroke-linecap="round"/>
      <path d="M0 12 L7 12 M0 17 L5 17" stroke="${EYE}" stroke-width="1.5" stroke-linecap="round"/>
    </g>`,
    pillar: (x, y, h) => `<g class="prop">
      <rect x="${x - 9}" y="${y}" width="18" height="${h}" fill="none" stroke="${EYE}" stroke-width="1.2" opacity=".65"/>
      <rect x="${x - 13}" y="${y - 7}" width="26" height="7" fill="none" stroke="${EYE}" stroke-width="1.1" opacity=".65"/>
      <rect x="${x - 13}" y="${y + h}" width="26" height="7" fill="none" stroke="${EYE}" stroke-width="1.1" opacity=".65"/>
    </g>`,
    chain: (x, y) => `<g class="prop">
      ${Array.from({ length: 5 }, (_, i) => `<ellipse cx="${x + i * 13}" cy="${y + (i % 2 ? 3 : 0)}" rx="7" ry="4.5"
        fill="none" stroke="${EYE}" stroke-width="1.2" opacity=".7"/>`).join("")}
    </g>`,
    wheat: (x, y, s) => `<g class="prop" transform="translate(${x} ${y}) scale(${s || 1})">
      <path d="M0 20 L0 -14" stroke="${EYE}" stroke-width="1.4"/>
      ${Array.from({ length: 4 }, (_, i) => `<path d="M0 ${-2 - i * 6} L-7 ${-8 - i * 6} M0 ${-2 - i * 6} L7 ${-8 - i * 6}"
        stroke="${EYE}" stroke-width="1" opacity=".75"/>`).join("")}
    </g>`,
    mountain: (x, y, s) => `<g class="prop" transform="translate(${x} ${y}) scale(${s || 1})">
      <path d="M-46 0 L-16 -34 L4 -6 L22 -28 L46 0 Z" fill="none" stroke="${EYE}" stroke-width="1.3" opacity=".55"/>
    </g>`,
    trumpet: (x, y, s, rot) => `<g class="prop" transform="translate(${x} ${y}) rotate(${rot || 0}) scale(${s || 1})">
      <path d="M-14 0 L10 0 L26 -9 L26 9 L10 0" fill="none" stroke="${EYE}" stroke-width="1.5" stroke-linejoin="round"/>
      <path d="M-14 -4 L-14 4" stroke="${EYE}" stroke-width="1.5"/>
    </g>`,
    wreath: (x, y, rx, ry) => `<g class="prop">
      <ellipse cx="${x}" cy="${y}" rx="${rx}" ry="${ry}" fill="none" stroke="${EYE}" stroke-width="1.4" opacity=".7"/>
      ${Array.from({ length: 10 }, (_, i) => {
        const a = (i * Math.PI) / 5;
        return `<ellipse cx="${(x + Math.cos(a) * rx).toFixed(1)}" cy="${(y + Math.sin(a) * ry).toFixed(1)}"
                  rx="4" ry="2.4" fill="${EYE}" opacity=".35" transform="rotate(${(a * 180) / Math.PI} ${(x + Math.cos(a) * rx).toFixed(1)} ${(y + Math.sin(a) * ry).toFixed(1)})"/>`;
      }).join("")}
    </g>`,
    ground: (y) => `<line x1="34" y1="${y}" x2="206" y2="${y}" stroke="${EYE}" stroke-width="0.9" opacity=".3"/>`,
    cliff: () => `<path d="M150 312 L206 312 L206 340 L150 340 Z" fill="none" stroke="${EYE}" stroke-width="1" opacity=".35"/>
      <path d="M150 312 L150 340" stroke="${EYE}" stroke-width="1" opacity=".35"/>`,
    table: (y) => `<rect x="58" y="${y}" width="124" height="8" fill="none" stroke="${EYE}" stroke-width="1.1" opacity=".55"/>`,
    throne: () => `<rect x="52" y="188" width="136" height="120" rx="6" fill="none" stroke="${EYE}" stroke-width="1.1" opacity=".4"/>
      <path d="M52 188 L188 188" stroke="${EYE}" stroke-width="1.4" opacity=".5"/>`,
    box: (y) => `<rect x="88" y="${y}" width="64" height="34" fill="none" stroke="${EYE}" stroke-width="1.1" opacity=".5"/>`,
    branch: (y) => `<path d="M30 ${y} C90 ${y - 10} 150 ${y + 6} 210 ${y - 4}" fill="none" stroke="${EYE}" stroke-width="2.4" opacity=".65"/>`,
    rope: (x, y1, y2) => `<g class="prop">
      <line x1="${x}" y1="${y1}" x2="${x}" y2="${y2}" stroke="${EYE}" stroke-width="1.2" opacity=".7"/>
      <ellipse cx="${x}" cy="${y2}" rx="5" ry="3.4" fill="none" stroke="${EYE}" stroke-width="1.1" opacity=".8"/>
    </g>`,
    bolt: (x, y) => `<path d="M${x} ${y} L${x - 12} ${y + 20} L${x + 2} ${y + 18} L${x - 8} ${y + 40}"
      fill="none" stroke="${EYE}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" opacity=".85"/>`,
  };

  /* ---------------- 22 张牌 ---------------- */
  const DECK = [
    { no: "0", name: "愚者", en: "The Fool", key: ["起点", "冒险", "天真"],
      up: "新的开始，凭直觉迈出第一步。不必等万事俱备，包已经背好了。",
      rev: "鲁莽，或者相反——原地不动。先看清脚下再迈。",
      pose: "walk", disc: ["sun", 120, 92, 30], scene: "猫走到悬崖边，抬头看太阳。它不知道前面是空的，也不怕。",
      items: [["cliff"], ["ground", 312]] },
    { no: "I", name: "魔术师", en: "The Magician", key: ["意志", "创造", "资源"],
      up: "你手上的资源已经够用，缺的是把它们连起来的意图。",
      rev: "用力过猛，或自我怀疑。才华被浪费在没有方向的地方。",
      pose: "sit_tail", disc: ["glow", 120, 150, 96], scene: "猫抬起爪，桌上四样法器俱全——它只是还没开始。",
      items: [["infinity", 0], ["table", 300], ["cup", 78, 286, 0.9], ["sword", 120, 286, 0.75], ["wand", 156, 286, 0.75], ["coin", 186, 288, 0.8]] },
    { no: "II", name: "女祭司", en: "The High Priestess", key: ["直觉", "秘密", "静观"],
      up: "答案在沉默里。先别急着说出口。",
      rev: "忽视直觉，或把秘密错付给了不该听的人。",
      pose: "sit", disc: ["moon", 120, 96, 34], scene: "猫坐在两根柱子之间，身后是新月。帷幕后是它知道但不说的东西。",
      items: [["pillar", 52, 150, 130], ["pillar", 188, 150, 130], ["ground", 316]] },
    { no: "III", name: "皇后", en: "The Empress", key: ["丰盛", "孕育", "身体"],
      up: "让事情自然生长。照顾身体与感官，那也是养料。",
      rev: "过度付出，或停滞。产能空转，没人受益。",
      pose: "lie", disc: ["sun", 120, 100, 40], scene: "猫卧在麦田里，身后是太阳。丰盛是躺着也能长出来的东西。",
      items: [["wheat", 62, 300, 1.1], ["wheat", 90, 310, 0.9], ["wheat", 150, 310, 0.9], ["wheat", 178, 300, 1.1], ["ground", 320]] },
    { no: "IV", name: "皇帝", en: "The Emperor", key: ["秩序", "边界", "权威"],
      up: "建立结构。规则不是限制，是让人省力的东西。",
      rev: "控制，或者失序。两种极端一样耗人。",
      pose: "sit", disc: ["glow", 120, 140, 100], scene: "猫端坐在石座上，尾巴搭在扶手。它不需要喊，谁该走哪条路很清楚。",
      items: [["throne"], ["crown", 120, 118, 0.7], ["ground", 318]] },
    { no: "V", name: "教皇", en: "The Hierophant", key: ["传统", "教导", "信念"],
      up: "借助已有的路径。找一位老师，或者先照着做。",
      rev: "形式大于内核；或者你正在质疑那些教条。",
      pose: "sit", disc: ["glow", 120, 150, 96], scene: "猫坐在学院门口，两只前爪各按一把钥匙——给出去的，和留着的。",
      items: [["key", 86, 300, 1, -18], ["key", 156, 300, 1, 18], ["ground", 320], ["pillar", 46, 160, 120], ["pillar", 194, 160, 120]] },
    { no: "VI", name: "恋人", en: "The Lovers", key: ["结合", "选择", "价值"],
      up: "一次发自价值观的选择。关系里要诚实。",
      rev: "摇摆不定，或为了迎合而牺牲自己。",
      pose: "sit", disc: ["sun", 120, 84, 36], scene: "两只黑猫相对而坐，中间隔着一道光。选择的本质是：你愿意为哪边放弃哪边。",
      items: [["ground", 318], ["star_a", 70, 250], ["star_a", 172, 250]],
      extra: "duo" },
    { no: "VII", name: "战车", en: "The Chariot", key: ["前进", "掌控", "意志"],
      up: "两股力量被驾驭住了。方向明确，就能走。",
      rev: "内耗、方向不明、用力过猛。缰绳松了。",
      pose: "rear", disc: ["glow", 120, 130, 100], scene: "猫立在车中，两只斯芬克斯一黑一白，往相反方向拉——它还没有决定。",
      items: [["box", 296], ["ground", 326], ["star_a", 60, 120], ["star_a", 180, 120]],
      extra: "chariot" },
    { no: "VIII", name: "力量", en: "Strength", key: ["温柔", "耐心", "驯服"],
      up: "用安抚而不是压制。力量在耐心那一侧。",
      rev: "自我怀疑，或被情绪反噬。手在抖。",
      pose: "sit", disc: ["glow", 120, 140, 100], scene: "猫把手放在狮子头上。狮子没有反抗，因为它认出对方更稳。",
      items: [["infinity", -4], ["ground", 318]],
      extra: "lion" },
    { no: "IX", name: "隐士", en: "The Hermit", key: ["独处", "内省", "灯火"],
      up: "退一步，把灯举高。看清了再走。",
      rev: "过度孤立；或者躲起来不见人。",
      pose: "sit", disc: ["moon", 120, 92, 30], scene: "猫站在山脊上，提一盏灯。灯照亮的不是路，是它自己的脚下。",
      items: [["mountain", 120, 318, 1.1], ["lantern", 168, 268, 1.1], ["wand", 76, 292, 1]] },
    { no: "X", name: "命运之轮", en: "Wheel of Fortune", key: ["循环", "转机", "时机"],
      up: "局面在转。顺势而为，别跟轮子较劲。",
      rev: "抗拒变化，或者重复同一个模式。",
      pose: "sit", disc: ["glow", 120, 320, 60], scene: "猫蹲在轮子顶端。它在最高点，也知道自己会下来。",
      items: [["wheel", 120, 300, 46], ["star_a", 60, 120], ["star_a", 180, 120]] },
    { no: "XI", name: "正义", en: "Justice", key: ["平衡", "因果", "决断"],
      up: "该算的账要算。诚实带来轻盈。",
      rev: "逃避责任，或者判罚失衡。",
      pose: "sit", disc: ["glow", 120, 130, 96], scene: "猫一手天平一手剑。它不偏袒，因为它知道自己也在被称。",
      items: [["scales", 84, 288, 1], ["sword", 162, 274, 1], ["ground", 320]] },
    { no: "XII", name: "倒吊人", en: "The Hanged Man", key: ["暂停", "换视角", "牺牲"],
      up: "停下来。倒过来看，答案会变。",
      rev: "无意义的等待；或者不肯松手。",
      pose: "hang", disc: ["glow", 120, 140, 100], scene: "猫被倒吊在树枝上，表情平静。它不是被困住，是自愿换个方向看世界。",
      items: [["branch", 92], ["rope", 120, 92, 118], ["ground", 352]] },
    { no: "XIII", name: "死神", en: "Death", key: ["结束", "清理", "蜕变"],
      up: "一段关系或阶段走到尽头。允许它结束。",
      rev: "抓着不放，把痛苦拖长了。",
      pose: "walk", disc: ["sun", 120, 92, 26], scene: "猫扛着镰刀走过田野，身后是刚升起的太阳。结束和开始是同一件事的两头。",
      items: [["scythe", 182, 262, 1.45], ["ground", 318], ["wheat", 70, 306, 0.8]] },
    { no: "XIV", name: "节制", en: "Temperance", key: ["调和", "节奏", "耐心"],
      up: "两种东西按比例混合。慢即是快。",
      rev: "失衡、过量、节奏被打乱。",
      pose: "sit", disc: ["sun", 120, 92, 30], scene: "猫把水从一只杯倒进另一只，一滴不洒。它练了很久。",
      items: [["cup", 82, 280, 1.1], ["cup", 160, 268, 1.1], ["ground", 318]] },
    { no: "XV", name: "恶魔", en: "The Devil", key: ["束缚", "欲望", "阴影"],
      up: "看见你的链条。它多半是自愿戴上的。",
      rev: "松动开始。承认就是解绑的第一步。",
      pose: "sit", disc: ["glow", 120, 150, 100], scene: "猫坐在锁链前，链子松垮地挂在脖子上。它随时可以走，但它没有。",
      items: [["chain", 78, 316], ["ground", 330], ["star_a", 60, 110, 0.4], ["star_a", 180, 110, 0.4]] },
    { no: "XVI", name: "塔", en: "The Tower", key: ["崩塌", "真相", "觉醒"],
      up: "结构塌了。但塌掉的都是不牢的东西。",
      rev: "迟迟不肯承认的裂缝，早晚会响。",
      pose: "crouch", disc: ["glow", 120, 120, 90], scene: "雷击塔顶，猫从窗口跃下。它不是在逃，是在落地。",
      items: [["tower", 132, 210, 1.1], ["bolt", 96, 150], ["ground", 330]] },
    { no: "XVII", name: "星星", en: "The Star", key: ["疗愈", "希望", "指引"],
      up: "灾后重建。微弱但稳定的光。",
      rev: "信心不足，或者对希望设了防。",
      pose: "sit", disc: ["glow", 120, 130, 100], scene: "猫在星空下把水倒进池子。没有人看，它还是照做。",
      items: [["star_a", 70, 100, 0.9], ["star_a", 150, 74, 1.2], ["star_a", 186, 130, 0.7], ["star_a", 54, 150, 0.6], ["cup", 168, 286, 0.9], ["ground", 320]] },
    { no: "XVIII", name: "月亮", en: "The Moon", key: ["幻象", "潜意识", "不安"],
      up: "看不清的时候，别急着下判断。",
      rev: "迷雾散开；或者恐惧被放大。",
      pose: "sit", disc: ["moon", 120, 88, 34], scene: "猫走在两座塔之间的小路上。月亮照着它，也照着水里的倒影。",
      items: [["tower", 56, 286, 0.65], ["tower", 184, 286, 0.65], ["ground", 330], ["star_a", 100, 130, 0.5], ["star_a", 142, 146, 0.4]] },
    { no: "XIX", name: "太阳", en: "The Sun", key: ["明亮", "成功", "生命力"],
      up: "事情摊在阳光下。可以放心往前走。",
      rev: "延迟的喜悦；或者过度乐观。",
      pose: "sit", disc: ["sun", 120, 100, 46], scene: "猫坐在向日葵之间，太阳就在头顶。此刻没有什么需要藏起来。",
      items: [["wheat", 62, 300, 1.2], ["wheat", 178, 300, 1.2], ["ground", 320], ["sunray", 0]] },
    { no: "XX", name: "审判", en: "Judgement", key: ["召唤", "复活", "清算"],
      up: "听见召唤。过去的事要有个了结。",
      rev: "自责循环；或者听而不闻。",
      pose: "rear", disc: ["glow", 120, 120, 96], scene: "号角响起，猫从箱中站起。它听见的不是裁决，是自己的名字。",
      items: [["trumpet", 150, 150, 1.2, -18], ["box", 292], ["ground", 330]] },
    { no: "XXI", name: "世界", en: "The World", key: ["完成", "整合", "圆满"],
      up: "一个循环闭合。可以庆祝了。",
      rev: "差最后一步；或者不肯收尾。",
      pose: "sit", disc: ["glow", 120, 150, 100], scene: "猫在花环中央。四角的四只生灵各自守着一边，它终于走完了这一圈。",
      items: [["wreath", 120, 230, 78, 108], ["ground", 340], ["star_a", 48, 100], ["star_a", 192, 100], ["star_a", 48, 330], ["star_a", 192, 330]] },
  ];

  // 别名：把数据里的简写映射到真实道具函数
  P.star_a = (x, y, s) => star(x, y, 4 * (s || 1), 0.7);
  P.sunray = () => `<g class="prop">${Array.from({ length: 8 }, (_, i) => {
    const a = (i * Math.PI) / 4 + Math.PI / 8;
    return `<line x1="${(120 + Math.cos(a) * 58).toFixed(1)}" y1="${(100 + Math.sin(a) * 58).toFixed(1)}"
                  x2="${(120 + Math.cos(a) * 74).toFixed(1)}" y2="${(100 + Math.sin(a) * 74).toFixed(1)}"
                  stroke="${EYE}" stroke-width="1" opacity=".35" stroke-linecap="round"/>`;
  }).join("")}</g>`;
  P.glow = (x, y, r) => `<circle cx="${x}" cy="${y}" r="${r}" fill="url(#g-halo)"/>`;

  /* ---------------- 组装 ---------------- */
  function renderCardSVG(card, opts) {
    const o = opts || {};
    const disc = card.disc;
    const discSVG = disc ? P[disc[0]](disc[1], disc[2], disc[3]) : "";
    const items = (card.items || []).map((it) => {
      const fn = P[it[0]];
      if (!fn) return "";
      return fn(it[1], it[2], it[3], it[4]);
    }).join("");

    const body =
      card.extra === "duo"
        ? `<g transform="translate(-40 8) translate(120 240) scale(.72) translate(-120 -240)">${cat("sit")}</g>
           <g transform="translate(40 8) translate(120 240) scale(.72) translate(-120 -240) scale(-1 1) translate(-240 0)">${cat("sit")}</g>`
        : card.extra === "chariot"
          ? `${cat(card.pose)}<ellipse cx="74" cy="300" rx="16" ry="9" fill="none" stroke="${EYE}" stroke-width="1" opacity=".6"/><ellipse cx="168" cy="300" rx="16" ry="9" fill="none" stroke="${EYE}" stroke-width="1" opacity=".6"/>`
          : card.extra === "lion"
            ? `<g transform="translate(0 26) scale(1)">${cat(card.pose)}</g>
               <circle cx="120" cy="272" r="30" fill="none" stroke="${EYE}" stroke-width="1.2" opacity=".45"/>
               ${Array.from({ length: 14 }, (_, i) => {
                 const a = (i * Math.PI) / 7;
                 return `<line x1="${(120 + Math.cos(a) * 30).toFixed(1)}" y1="${(272 + Math.sin(a) * 30).toFixed(1)}"
                               x2="${(120 + Math.cos(a) * 38).toFixed(1)}" y2="${(272 + Math.sin(a) * 38).toFixed(1)}"
                               stroke="${EYE}" stroke-width="0.9" opacity=".5"/>`;
               }).join("")}`
            : cat(card.pose);

    return `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${card.name} ${card.en}" class="${o.cls || ""}">
      <rect x="0" y="0" width="${W}" height="${H}" fill="url(#g-card)"/>
      <rect x="7" y="7" width="${W - 14}" height="${H - 14}" fill="none" stroke="rgba(201,169,98,.22)" stroke-width="1"/>
      ${discSVG}
      ${items}
      ${body}
      <text x="${W / 2}" y="42" text-anchor="middle" fill="${EYE}" opacity=".75"
            font-family="Cormorant Garamond, Georgia, serif" font-size="15" letter-spacing="3">${card.no}</text>
      <text x="${W / 2}" y="368" text-anchor="middle" fill="rgba(232,228,240,.92)"
            font-family="Noto Serif SC, Songti SC, serif" font-size="15" letter-spacing="4">${card.name}</text>
      <text x="${W / 2}" y="384" text-anchor="middle" fill="rgba(232,228,240,.35)"
            font-family="Cormorant Garamond, Georgia, serif" font-size="9" letter-spacing="2">${card.en}</text>
    </svg>`;
  }

  window.DECK = DECK;
  window.renderCardSVG = renderCardSVG;

  // 全局渐变定义：所有牌共用，避免 id 冲突
  const defs = document.createElement("div");
  defs.style.cssText = "position:absolute;width:0;height:0;overflow:hidden";
  defs.innerHTML = `<svg width="0" height="0"><defs>
    <linearGradient id="g-card" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#1a1436"/>
      <stop offset="52%" stop-color="#120e28"/>
      <stop offset="100%" stop-color="#0c091d"/>
    </linearGradient>
    <radialGradient id="g-sun">
      <stop offset="0%" stop-color="#e6cf94" stop-opacity=".85"/>
      <stop offset="60%" stop-color="#c9a962" stop-opacity=".25"/>
      <stop offset="100%" stop-color="#c9a962" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="g-moon">
      <stop offset="0%" stop-color="#e8e4f0" stop-opacity=".55"/>
      <stop offset="100%" stop-color="#e8e4f0" stop-opacity=".06"/>
    </radialGradient>
    <radialGradient id="g-halo">
      <stop offset="0%" stop-color="#c9a962" stop-opacity=".18"/>
      <stop offset="70%" stop-color="#6b5b9e" stop-opacity=".10"/>
      <stop offset="100%" stop-color="#6b5b9e" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="g-glow">
      <stop offset="0%" stop-color="#e6cf94" stop-opacity=".55"/>
      <stop offset="100%" stop-color="#e6cf94" stop-opacity="0"/>
    </radialGradient>
  </defs></svg>`;
  document.body.appendChild(defs);
})();
