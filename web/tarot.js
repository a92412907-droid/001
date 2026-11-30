/* ============================================================
   塔罗占卜：选牌阵 → 提问 → 抽牌 → 翻牌 → 解读
   ============================================================ */

(() => {
  "use strict";

  const SPREADS = [
    {
      id: "time",
      name: "时间之流",
      desc: "过去 · 现在 · 未来，看一件事的走向",
      positions: ["过去", "现在", "未来"],
      slots: [[20, 50, 0], [50, 50, 0], [80, 50, 0]],
      size: "wide",
    },
    {
      id: "single",
      name: "单张指引",
      desc: "就一个问题抽一张，短平快",
      positions: ["指引"],
      slots: [[50, 50, 0]],
      size: "single",
    },
    {
      id: "cross",
      name: "凯尔特十字",
      desc: "十个位置，一层层拆开处境",
      positions: [
        "现状", "阻碍", "根源", "近过去", "目标",
        "近未来", "自我", "环境", "希望与恐惧", "结果",
      ],
      slots: [
        [46, 50, 0], [46, 50, 90], [46, 84, 0], [20, 50, 0], [46, 16, 0],
        [72, 50, 0], [88, 88, 0], [88, 63, 0], [88, 37, 0], [88, 11, 0],
      ],
      size: "cross",
    },
  ];

  const state = {
    spread: null,
    question: "",
    drawn: [],
    flipped: 0,
    busy: false,
  };

  const $ = (sel) => document.querySelector(sel);
  const deck = () => window.DECK || [];

  /* ---------------- 浮层（卡片详情） ---------------- */
  function openCardModal(entry) {
    const overlay = $("#overlay");
    const card = entry.card;
    const arcana = card.arcana === "minor" ? `小阿尔卡纳 · ${card.suitName}` : "大阿尔卡纳";
    $("#modal-art").innerHTML = window.renderCardSVG(card, { reversed: entry.reversed });
    $("#modal-kicker").textContent = `${arcana} · ${card.no} · ${entry.position}`;
    $("#modal-title").textContent = `${card.name} · ${entry.reversed ? "逆位" : "正位"}`;
    $("#modal-desc").innerHTML = `
      <h4>关键词</h4>
      <p>${entry.card.key.map((k) => `<span class="tag">${k}</span>`).join("")}</p>
      <h4>${entry.reversed ? "逆位" : "正位"}</h4>
      <p>${entry.reversed ? entry.card.rev : entry.card.up}</p>
      <h4>画面</h4>
      <p>${entry.card.scene}</p>`;
    overlay.hidden = false;
    document.body.style.overflow = "hidden";
    $("#modal-close").focus();
  }

  function bindOverlay() {
    const overlay = $("#overlay");
    if (!overlay) return;
    const close = () => {
      overlay.hidden = true;
      document.body.style.overflow = "";
    };
    $("#modal-close").addEventListener("click", close);
    overlay.addEventListener("click", (e) => {
      if (e.target === overlay) close();
    });
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape") close();
    });
  }

  /* ---------------- 第一步：选牌阵 ---------------- */
  function renderSpreads() {
    const host = $("#spread-list");
    if (!host) return;
    SPREADS.forEach((spread) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "spread-option";
      btn.innerHTML = `
        <span class="spread-name">${spread.name}</span>
        <span class="spread-desc">${spread.desc}</span>
        <span class="spread-count">${spread.positions.length} 张</span>`;
      btn.addEventListener("click", () => choose(spread, btn));
      host.appendChild(btn);
    });
  }

  function choose(spread, btn) {
    state.spread = spread;
    document.querySelectorAll(".spread-option").forEach((el) => el.classList.remove("is-active"));
    btn.classList.add("is-active");

    const step2 = document.querySelector('[data-step="2"]');
    step2.hidden = false;
    step2.scrollIntoView({ behavior: "smooth", block: "center" });
    $("#question").focus();
  }

  /* ---------------- 第二步：洗牌发牌 ---------------- */
  function shuffle(list) {
    const copy = [...list];
    for (let i = copy.length - 1; i > 0; i -= 1) {
      const j = Math.floor(Math.random() * (i + 1));
      [copy[i], copy[j]] = [copy[j], copy[i]];
    }
    return copy;
  }

  function deal() {
    if (!state.spread) return;
    state.question = $("#question").value.trim();
    state.drawn = [];
    state.flipped = 0;

    const pool = shuffle(deck()).slice(0, state.spread.positions.length);
    state.drawn = pool.map((card, index) => ({
      card,
      position: state.spread.positions[index],
      reversed: Math.random() < 0.32,
      flipped: false,
    }));

    renderSpread();
    const step3 = document.querySelector('[data-step="3"]');
    step3.hidden = false;
    $("#flip-all").disabled = false;
    $("#read-btn").disabled = true;
    $("#draw-hint").textContent = "牌背朝上。点一张翻一张，也可以直接「全部翻开」。";
    step3.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  function renderSpread() {
    const host = $("#spread");
    host.className = `spread spread--${state.spread.size}`;
    host.innerHTML = "";

    state.drawn.forEach((entry, index) => {
      const [x, y, rot] = state.spread.slots[index];
      const slot = document.createElement("div");
      slot.className = "slot";
      slot.style.left = `${x}%`;
      slot.style.top = `${y}%`;
      slot.style.zIndex = String(10 + index);

      const card = document.createElement("button");
      card.type = "button";
      card.className = "flip-card";
      card.setAttribute("aria-label", `${entry.position}：点击翻开`);
      card.style.setProperty("--rot", `${rot}deg`);
      card.innerHTML = `
        <span class="flip-back" aria-hidden="true"></span>
        <span class="flip-face" aria-hidden="true">${window.renderCardSVG(entry.card, { reversed: entry.reversed })}</span>`;
      card.addEventListener("click", () => flip(index, card));
      slot.appendChild(card);
      host.appendChild(slot);

      const label = document.createElement("span");
      label.className = "slot-label";
      label.textContent = entry.position;
      slot.appendChild(label);

      // 发牌动画：一张一张落下
      slot.animate(
        [
          { opacity: 0, transform: "translate(-50%,-50%) translateY(-26px) scale(.9)" },
          { opacity: 1, transform: "translate(-50%,-50%) translateY(0) scale(1)" },
        ],
        { duration: 420, delay: index * 90, easing: "cubic-bezier(.22,.8,.22,1)", fill: "both" }
      );
    });
  }

  function flip(index, el) {
    const entry = state.drawn[index];
    if (!entry || entry.flipped) {
      if (entry && entry.flipped) openCardModal(entry);
      return;
    }
    entry.flipped = true;
    el.classList.add("is-flipped");
    el.setAttribute("aria-label", `${entry.position}：${entry.card.name}${entry.reversed ? "逆位" : "正位"}`);
    state.flipped += 1;

    if (state.flipped === state.drawn.length) {
      $("#read-btn").disabled = false;
      $("#draw-hint").textContent = "牌已经全部翻开。可以解读了，也可以点任意一张回看牌义。";
    }
    setTimeout(() => openCardModal(entry), 520);
  }

  function flipAll() {
    state.drawn.forEach((entry, index) => {
      if (entry.flipped) return;
      const el = document.querySelectorAll(".flip-card")[index];
      entry.flipped = true;
      el.classList.add("is-flipped");
      state.flipped += 1;
    });
    $("#read-btn").disabled = false;
    $("#draw-hint").textContent = "牌已经全部翻开。可以解读了。";
  }

  /* ---------------- 第三步：解读 ---------------- */
  async function read() {
    if (state.busy) return;
    const panel = $("#tarot-reading");

    if (window.Funnel && window.Funnel.Quota.left() <= 0) {
      panel.innerHTML = `<p class="reading-note">今天的免费解读用完了。</p>`;
      $("#tarot-cta").innerHTML = window.Funnel.ctaHtml(
        "tarot",
        "想继续解这组牌？",
        "留下联系方式，我们把这次牌阵接着聊完。"
      );
      document.querySelector('[data-step="4"]').hidden = false;
      return;
    }

    state.busy = true;
    $("#read-btn").disabled = true;
    panel.innerHTML = `<p class="reading-note">正在解牌…</p>`;
    document.querySelector('[data-step="4"]').hidden = false;
    document.querySelector('[data-step="4"]').scrollIntoView({ behavior: "smooth", block: "start" });

    const cards = state.drawn.map((entry) => ({
      position: entry.position,
      name: entry.card.name,
      en: entry.card.en,
      reversed: entry.reversed,
      mean: entry.reversed ? entry.card.rev : entry.card.up,
    }));

    try {
      const res = await fetch("/api/tarot", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          spread: state.spread.name,
          question: state.question,
          cards,
        }),
      });
      const data = await res.json();
      if (!res.ok) {
        panel.innerHTML = `<p class="reading-note">${data.error || "解读失败，稍后再试。"}</p>`;
        $("#read-btn").disabled = false;
        state.busy = false;
        return;
      }

      if (window.Funnel) window.Funnel.Quota.use();
      panel.innerHTML = formatReading(data.reading);
      $("#tarot-cta").innerHTML = window.Funnel.ctaHtml(
        "tarot",
        "想就这组牌继续问？",
        "牌面给了方向，具体怎么走还要看你的处境。30 分钟一对一。"
      );
    } catch (err) {
      panel.innerHTML = `<p class="reading-note">网络不通，稍后再试。</p>`;
      $("#read-btn").disabled = false;
    } finally {
      state.busy = false;
    }
  }

  function formatReading(text) {
    return text
      .split(/\n{2,}/)
      .map((block) => {
        const trimmed = block.trim();
        if (!trimmed) return "";
        if (/^#{2,3}\s/.test(trimmed)) {
          return `<h4>${escapeHtml(trimmed.replace(/^#{2,3}\s*/, ""))}</h4>`;
        }
        return `<p>${escapeHtml(trimmed).replace(/\n/g, "<br>")}</p>`;
      })
      .join("");
  }

  function escapeHtml(str) {
    return str.replace(/[&<>]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;" }[c]));
  }

  /* ---------------- 启动 ---------------- */
  document.addEventListener("DOMContentLoaded", () => {
    renderSpreads();
    bindOverlay();
    $("#shuffle-btn").addEventListener("click", deal);
    $("#flip-all").addEventListener("click", flipAll);
    $("#read-btn").addEventListener("click", read);
  });
})();
