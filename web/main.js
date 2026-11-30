/* ============================================================
   子夜星台 · 交互
   零依赖。只做四件事：
   星空与视差 / 星盘绘制 / 滚动入场 / 问卜接口
   全站动效遵循 prefers-reduced-motion
   ============================================================ */

(() => {
  "use strict";

  const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const isTouch = window.matchMedia("(hover: none)").matches;

  /* ----------------------------------------------------------
     1. 星空：三层不同密度与亮度，视差靠位移差表现纵深
     ---------------------------------------------------------- */
  const LAYERS = [
    { id: "stars-far",  count: 110, size: [0.6, 1.1], opacity: [0.12, 0.4],  dur: [7, 14] },
    { id: "stars-mid",  count: 60,  size: [0.8, 1.5], opacity: [0.18, 0.55], dur: [5, 10] },
    { id: "stars-near", count: 26,  size: [1.0, 2.0], opacity: [0.25, 0.8],  dur: [3.5, 7] },
  ];

  const rand = (a, b) => a + Math.random() * (b - a);

  function buildStars() {
    LAYERS.forEach((layer) => {
      const host = document.getElementById(layer.id);
      if (!host) return;
      const frag = document.createDocumentFragment();
      for (let i = 0; i < layer.count; i += 1) {
        const star = document.createElement("i");
        star.className = "star";
        const size = rand(layer.size[0], layer.size[1]);
        star.style.cssText = [
          `left:${rand(0, 100).toFixed(2)}%`,
          `top:${rand(0, 100).toFixed(2)}%`,
          `width:${size.toFixed(2)}px`,
          `height:${size.toFixed(2)}px`,
          `opacity:${rand(layer.opacity[0], layer.opacity[1]).toFixed(2)}`,
          `--dur:${rand(layer.dur[0], layer.dur[1]).toFixed(1)}s`,
          `--delay:-${rand(0, 12).toFixed(1)}s`,
        ].join(";");
        frag.appendChild(star);
      }
      host.appendChild(frag);
    });
  }

  /* ----------------------------------------------------------
     2. 星盘：纯 SVG，60 秒一圈（由 CSS 驱动）
     ---------------------------------------------------------- */
  const C = 320; // 圆心
  const rad = (deg) => (deg * Math.PI) / 180;
  const pt = (r, deg) => [C + r * Math.cos(rad(deg)), C + r * Math.sin(rad(deg))];

  function buildAstrolabe() {
    const host = document.getElementById("astrolabe");
    if (!host) return;

    const parts = [];

    // 外圈双线
    parts.push(`<circle class="ring" cx="${C}" cy="${C}" r="306" opacity=".55"/>`);
    parts.push(`<circle class="ring-soft" cx="${C}" cy="${C}" r="292"/>`);

    // 刻度：120 根，每 5 根加长
    for (let i = 0; i < 120; i += 1) {
      const deg = i * 3;
      const major = i % 10 === 0;
      const mid = i % 5 === 0;
      const r1 = 292;
      const r2 = major ? 274 : mid ? 283 : 287;
      if (major) continue; // 大刻度单独画成符号
      const [x1, y1] = pt(r1, deg);
      const [x2, y2] = pt(r2, deg);
      parts.push(
        `<line class="${mid ? "tick" : "tick"}" x1="${x1.toFixed(1)}" y1="${y1.toFixed(1)}" x2="${x2.toFixed(1)}" y2="${y2.toFixed(1)}" opacity="${mid ? 0.5 : 0.3}"/>`
      );
    }

    // 12 个大刻度 + 星座符号
    const glyphs = ["✦", "✧", "✶", "✷", "⋆", "◇", "◆", "☾", "☽", "❖", "✹", "⁂"];
    glyphs.forEach((g, i) => {
      const deg = i * 30 - 90;
      const [x1, y1] = pt(292, deg);
      const [x2, y2] = pt(266, deg);
      parts.push(`<line class="tick-major" x1="${x1.toFixed(1)}" y1="${y1.toFixed(1)}" x2="${x2.toFixed(1)}" y2="${y2.toFixed(1)}"/>`);
      const [gx, gy] = pt(246, deg);
      parts.push(`<text class="glyph" x="${gx.toFixed(1)}" y="${(gy + 4).toFixed(1)}">${g}</text>`);
    });

    // 内层虚线环
    parts.push(`<circle class="dashed" cx="${C}" cy="${C}" r="212"/>`);
    parts.push(`<circle class="ring-soft" cx="${C}" cy="${C}" r="160" opacity=".3"/>`);

    // 六芒星
    const tri = (offset) =>
      [0, 120, 240]
        .map((a) => pt(212, a + offset))
        .map(([x, y]) => `${x.toFixed(1)},${y.toFixed(1)}`)
        .join(" ");
    parts.push(`<polygon class="ring-soft" points="${tri(-90)}" opacity=".38"/>`);
    parts.push(`<polygon class="ring-soft" points="${tri(90)}" opacity=".38"/>`);

    // 中心：月相
    parts.push(`<circle class="ring-soft" cx="${C}" cy="${C}" r="86" opacity=".26"/>`);
    parts.push(`<path class="ring-soft" d="M${C} ${C - 62} a62 62 0 1 0 .1 0 z" opacity=".12"/>`);
    parts.push(`<circle class="node" cx="${C}" cy="${C}" r="3.2"/>`);

    // 反向旋转的内环：虚线 + 四个节点
    parts.push(`<g class="counter"><circle class="dashed" cx="${C}" cy="${C}" r="132"/>` +
      [45, 135, 225, 315]
        .map((a) => { const [x, y] = pt(132, a); return `<circle class="node" cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="2"/>`; })
        .join("") + `</g>`);

    // 慢速外环：三个轨道点
    parts.push(`<g class="slow">` +
      [0, 120, 240]
        .map((a) => { const [x, y] = pt(306, a); return `<circle class="node" cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="2.6" opacity=".9"/>`; })
        .join("") + `</g>`);

    host.innerHTML = `<svg viewBox="0 0 640 640" aria-hidden="true">${parts.join("")}</svg>`;
  }

  /* ----------------------------------------------------------
     3. 鼠标：星空视差 + 光晕尾迹
     ---------------------------------------------------------- */
  function bindPointer() {
    const glow = document.querySelector(".cursor-glow");
    const layers = [...document.querySelectorAll(".sky-layer")];
    const showGlow = !reduceMotion && !isTouch && glow;

    let targetX = window.innerWidth / 2;
    let targetY = window.innerHeight / 2;
    let curX = targetX;
    let curY = targetY;
    let queued = false;

    const onMove = (e) => {
      targetX = e.clientX;
      targetY = e.clientY;
      if (showGlow) glow.style.opacity = "1";
      if (queued) return;
      queued = true;
      requestAnimationFrame(() => {
        queued = false;
        if (!reduceMotion) {
          const dx = (targetX / window.innerWidth - 0.5) * 2;
          const dy = (targetY / window.innerHeight - 0.5) * 2;
          layers.forEach((layer) => {
            const depth = parseFloat(layer.dataset.depth) || 0.2;
            layer.style.transform = `translate3d(${(-dx * depth * 26).toFixed(2)}px,${(-dy * depth * 26).toFixed(2)}px,0)`;
          });
        }
      });
    };

    const loop = () => {
      curX += (targetX - curX) * 0.09;
      curY += (targetY - curY) * 0.09;
      if (showGlow) glow.style.transform = `translate(${curX}px,${curY}px) translate(-50%,-50%)`;
      requestAnimationFrame(loop);
    };

    window.addEventListener("pointermove", onMove, { passive: true });
    document.addEventListener("pointerleave", () => { if (showGlow) glow.style.opacity = "0"; });
    if (showGlow) loop();
  }

  /* ----------------------------------------------------------
     4. 滚动入场：fade + 上移，0.8s
     ---------------------------------------------------------- */
  function bindReveal() {
    const items = [...document.querySelectorAll("[data-reveal]")];
    if (reduceMotion || !("IntersectionObserver" in window)) {
      items.forEach((el) => el.classList.add("in"));
      return;
    }

    const io = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (!entry.isIntersecting) return;
          const el = entry.target;
          const siblings = [...(el.parentElement?.children || [])].filter((n) => n.hasAttribute("data-reveal"));
          const idx = Math.max(0, siblings.indexOf(el));
          el.style.transitionDelay = `${Math.min(idx * 90, 360)}ms`;
          el.classList.add("in");
          io.unobserve(el);
        });
      },
      { threshold: 0.15, rootMargin: "0px 0px -8% 0px" }
    );

    items.forEach((el) => io.observe(el));
  }

  /* ----------------------------------------------------------
     5. 塔罗卡：3D 微倾斜
     ---------------------------------------------------------- */
  function bindTilt() {
    if (reduceMotion || isTouch) return;
    document.querySelectorAll(".tcard").forEach((card) => {
      card.addEventListener("pointermove", (e) => {
        const rect = card.getBoundingClientRect();
        const px = (e.clientX - rect.left) / rect.width - 0.5;
        const py = (e.clientY - rect.top) / rect.height - 0.5;
        card.style.setProperty("--ry", `${(px * 14).toFixed(2)}deg`);
        card.style.setProperty("--rx", `${(-py * 14).toFixed(2)}deg`);
        card.style.setProperty("--ty", "-8px");
      });
      card.addEventListener("pointerleave", () => {
        card.style.setProperty("--ry", "0deg");
        card.style.setProperty("--rx", "0deg");
        card.style.setProperty("--ty", "0");
      });
    });
  }

  /* ----------------------------------------------------------
     5b. 导航：滚动后压实并加底，避免文字从内容上穿过
     ---------------------------------------------------------- */
  function bindHeader() {
    const head = document.querySelector(".site-head");
    if (!head) return;
    const sync = () => head.classList.toggle("scrolled", window.scrollY > 40);
    window.addEventListener("scroll", sync, { passive: true });
    sync();
  }

  /* ----------------------------------------------------------
     6. 问卜：调后端知识库
     ---------------------------------------------------------- */
  function bindOracle(modal) {
    const form = document.getElementById("oracle-form");
    if (!form) return;

    const input = document.getElementById("oracle-q");
    const btn = document.getElementById("oracle-btn");
    const out = document.getElementById("oracle-out");
    const answerEl = document.getElementById("oracle-answer");
    const sourcesEl = document.getElementById("oracle-sources");
    const suggestEl = document.getElementById("oracle-suggestions");
    const status = document.getElementById("oracle-status");

    const escapeHtml = (str) =>
      String(str).replace(/[&<>]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;" }[c]));

    function renderSources(list) {
      sourcesEl.innerHTML = "";
      list.forEach((item) => {
        const chip = document.createElement("button");
        chip.type = "button";
        chip.className = "source-chip";
        chip.textContent = `[${item.index}] ${item.label}`;
        chip.addEventListener("click", () => {
          modal.open({
            kicker: "典籍原文",
            title: item.label,
            html: `<p style="line-height:2;font-size:.95rem">${escapeHtml(item.text || item.preview)}…</p>`,
          });
        });
        sourcesEl.appendChild(chip);
      });
    }

    function renderSuggestions(list) {
      suggestEl.innerHTML = "";
      (list || []).forEach((question) => {
        const chip = document.createElement("button");
        chip.type = "button";
        chip.className = "suggest-chip";
        chip.textContent = question;
        chip.addEventListener("click", () => {
          input.value = question;
          form.requestSubmit();
        });
        suggestEl.appendChild(chip);
      });
    }

    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const question = input.value.trim();
      if (!question) {
        status.textContent = "先写下你的问题。";
        return;
      }

      btn.disabled = true;
      status.textContent = "正在翻书…";
      out.hidden = true;

      try {
        const res = await fetch("/api/ask", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ question }),
        });
        const data = await res.json();

        if (!res.ok) {
          status.textContent = data.error || "典籍里暂时找不到答案，稍后再试。";
          return;
        }

        answerEl.textContent = data.answer;
        renderSources(data.sources || []);
        renderSuggestions(data.suggestions || []);
        out.hidden = false;
        status.textContent = "";
      } catch (err) {
        status.textContent = "连不上典籍库，检查一下服务是否在运行。";
      } finally {
        btn.disabled = false;
      }
    });
  }

  /* ----------------------------------------------------------
     6b. 典籍：书脊 + 栏目 + 阅读区
     ---------------------------------------------------------- */
  function bindLibrary(modal) {
    const topicsEl = document.getElementById("topics");
    if (!topicsEl) return;

    const shelf = document.getElementById("shelf");
    const reading = document.getElementById("reading");
    const titleEl = document.getElementById("reading-title");
    const bodyEl = document.getElementById("reading-body");
    const srcEl = document.getElementById("reading-sources");
    const status = document.getElementById("library-status");
    const closeBtn = document.getElementById("reading-close");

    // 书脊：高度按篇幅变化，像真的立在架子上
    fetch("/api/books")
      .then((r) => r.json())
      .then((data) => {
        (data.books || []).forEach((book) => {
          const spine = document.createElement("div");
          spine.className = "spine";
          spine.tabIndex = 0;
          spine.setAttribute("role", "button");
          spine.setAttribute("aria-label", `${book.title}，查看原文片段`);
          const ratio = Math.min(1, book.chars / 240000);
          spine.style.height = `${Math.round(96 + ratio * 96)}px`;
          spine.textContent = book.title;
          spine.title = `${book.title} · ${book.chunks} 张卡片`;

          const openBook = async () => {
            status.textContent = "正在翻书…";
            try {
              const res = await fetch(`/api/excerpt?title=${encodeURIComponent(book.title)}`);
              const data = await res.json();
              if (!res.ok) {
                status.textContent = data.error || "这本书暂时打不开。";
                return;
              }
              status.textContent = "";
              modal.open({
                kicker: "藏书 · 原文片段",
                title: `${data.title}`,
                html:
                  `<p>共 ${data.chunks} 张卡片。以下为其中两段原文：</p>` +
                  data.excerpts
                    .map(
                      (ex) =>
                        `<h4>${ex.label}</h4><p style="font-family:var(--serif);font-size:.95rem;line-height:2">${ex.text}…</p>`
                    )
                    .join(""),
              });
            } catch (err) {
              status.textContent = "连不上典籍库。";
            }
          };

          spine.addEventListener("click", openBook);
          spine.addEventListener("keydown", (e) => {
            if (e.key === "Enter" || e.key === " ") {
              e.preventDefault();
              openBook();
            }
          });
          shelf.appendChild(spine);
        });
      })
      .catch(() => {});

    async function openEssay(slug) {
      status.textContent = "正在翻书…第一次打开需要现写一篇，约 5 秒。";
      reading.hidden = true;
      try {
        const res = await fetch(`/api/essay?slug=${encodeURIComponent(slug)}`);
        const data = await res.json();
        if (!res.ok) {
          status.textContent = data.error || "这篇还没写出来。";
          return;
        }
        titleEl.textContent = `${data.emoji} ${data.name}`;
        bodyEl.innerHTML = data.html;
        srcEl.innerHTML = "";
        (data.sources || []).slice(0, 8).forEach((s) => {
          const span = document.createElement("span");
          span.textContent = `[${s.index}] ${s.label}`;
          srcEl.appendChild(span);
        });
        reading.hidden = false;
        status.textContent = "";
        reading.scrollIntoView({
          behavior: reduceMotion ? "auto" : "smooth",
          block: "nearest",
        });
      } catch (err) {
        status.textContent = "连不上典籍库，检查一下服务是否在运行。";
      }
    }

    fetch("/api/topics")
      .then((r) => r.json())
      .then((data) => {
        (data.topics || []).forEach((t) => {
          const btn = document.createElement("button");
          btn.type = "button";
          btn.className = "topic" + (t.written ? " written" : "");
          btn.innerHTML =
            `<span class="t-name">${t.emoji} ${t.name}<i class="t-dot"></i></span>` +
            `<span class="t-sub">${t.tagline}</span>`;
          btn.addEventListener("click", () => openEssay(t.slug));
          topicsEl.appendChild(btn);
        });
      })
      .catch(() => {
        status.textContent = "栏目加载失败，检查一下服务是否在运行。";
      });

    if (closeBtn) {
      closeBtn.addEventListener("click", () => {
        reading.hidden = true;
        status.textContent = "";
      });
    }
  }

  /* ----------------------------------------------------------
     7. 预约表单 → /api/booking → 推送到 LEAD_WEBHOOK
     ---------------------------------------------------------- */
  function bindBooking() {
    const form = document.getElementById("booking-form");
    if (!form) return;
    const status = document.getElementById("form-status");
    const btn = form.querySelector('button[type="submit"]');

    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const dateEl = form.querySelector("#f-date");
      const dateErr = window.SiteDate ? window.SiteDate.check(dateEl.value) : "";
      if (dateErr) {
        status.textContent = dateErr;
        dateEl.focus();
        return;
      }

      const payload = {
        name: form.querySelector("#f-name").value.trim(),
        contact: form.querySelector("#f-contact").value.trim(),
        date: dateEl.value,
        time: form.querySelector("#f-time").value || "",
        place: form.querySelector("#f-place").value.trim(),
        topic: form.querySelector("#f-topic").value,
        msg: form.querySelector("#f-msg").value.trim(),
      };

      btn.disabled = true;
      status.textContent = "正在送出…";
      try {
        const res = await fetch("/api/booking", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        });
        const data = await res.json();
        if (!res.ok) {
          status.textContent = data.error || "没送出去，稍后再试。";
          btn.disabled = false;
          return;
        }
        status.textContent = `已记下，${payload.name}。两个工作日内会收到回信。`;
        form.querySelectorAll("input, select, textarea, button").forEach((el) => {
          el.disabled = true;
        });
      } catch (err) {
        status.textContent = "网络不通，稍后再试。";
        btn.disabled = false;
      }
    });
  }

  /* ----------------------------------------------------------
     8. 通用浮层
     ---------------------------------------------------------- */
  function bindModal() {
    const overlay = document.getElementById("overlay");
    // 子页面（比如星盘页）不一定有浮层，给一个空实现，别让 boot 中断
    if (!overlay) return { open() {}, close() {} };

    const art = document.getElementById("modal-art");
    const kicker = document.getElementById("modal-kicker");
    const title = document.getElementById("modal-title");
    const desc = document.getElementById("modal-desc");
    const closeBtn = document.getElementById("modal-close");
    let lastFocus = null;

    function open(payload) {
      lastFocus = document.activeElement;
      art.innerHTML = payload.art || "";
      // 没有配图就收起左列，别留一条空白的竖条
      const modal = overlay.querySelector(".modal");
      if (modal) modal.classList.toggle("no-art", !payload.art);
      kicker.textContent = payload.kicker || "";
      title.textContent = payload.title || "";
      desc.innerHTML = payload.html || "";
      overlay.hidden = false;
      document.body.style.overflow = "hidden";
      closeBtn.focus();
    }

    function close() {
      if (overlay.hidden) return;
      overlay.hidden = true;
      document.body.style.overflow = "";
      if (lastFocus && lastFocus.focus) lastFocus.focus();
    }

    closeBtn.addEventListener("click", close);
    overlay.addEventListener("click", (e) => {
      if (e.target === overlay) close();
    });
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape") close();
    });

    return { open, close };
  }

  /* ----------------------------------------------------------
     9. 七十八张牌：按花色切换浏览
     ---------------------------------------------------------- */
  function bindDeck(modal) {
    const host = document.getElementById("deck");
    if (!host || !window.DECK) return;
    const tabHost = document.getElementById("deck-tabs");

    const groups = [
      { id: "major", name: "大牌", cards: window.DECK_MAJOR || [] },
      ...(window.DECK_SUITS || []).map((suit) => ({
        id: suit.id,
        name: suit.name,
        cards: (window.DECK_MINOR || []).filter((card) => card.suit === suit.id),
      })),
    ].filter((group) => group.cards.length);

    let current = groups[0].id;

    function openCard(card) {
      modal.open({
        art: window.renderCardSVG(card),
        kicker: card.arcana === "minor" ? `小阿尔卡纳 · ${card.suitName}` : "大阿尔卡纳",
        title: `${card.name} · ${card.en}`,
        html: `
          <h4>关键词</h4>
          <p>${card.key.map((k) => `<span class="tag">${k}</span>`).join("")}</p>
          <h4>正位</h4>
          <p>${card.up}</p>
          <h4>逆位</h4>
          <p>${card.rev}</p>
          ${card.scene ? `<h4>画面</h4><p>${card.scene}</p>` : ""}`,
      });
    }

    function render() {
      const group = groups.find((g) => g.id === current) || groups[0];
      host.innerHTML = "";
      group.cards.forEach((card) => {
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "tcard";
        btn.setAttribute("aria-label", `${card.name} ${card.en}，查看牌义`);
        btn.innerHTML = window.renderCardSVG(card);
        btn.addEventListener("click", () => openCard(card));
        host.appendChild(btn);
      });
    }

    if (tabHost && groups.length > 1) {
      groups.forEach((group) => {
        const tab = document.createElement("button");
        tab.type = "button";
        tab.className = "deck-tab";
        tab.dataset.group = group.id;
        tab.textContent = `${group.name} ${group.cards.length}`;
        tab.addEventListener("click", () => {
          current = group.id;
          tabHost.querySelectorAll(".deck-tab").forEach((el) => {
            const on = el.dataset.group === group.id;
            el.classList.toggle("is-active", on);
            el.setAttribute("aria-pressed", String(on));
          });
          render();
        });
        tabHost.appendChild(tab);
      });
      tabHost.querySelector(".deck-tab").classList.add("is-active");
    }

    render();
  }

  /* ----------------------------------------------------------
     10. 服务卡：点开看细节
     ---------------------------------------------------------- */
  const SERVICES = [
    {
      kicker: "服务 · 01 · 66 元",
      title: "塔罗咨询",
      html: `<h4>你会拿到什么</h4>
        <p>一次围绕单一问题的对话。抽牌只是引子，大部分时间在把牌面译成你听得懂的处境：
        眼下有几条路、各自的代价是什么、哪一步可以先走。</p>
        <h4>流程</h4>
        <ul>
          <li>① 加微信 BGsmm12138，或填下方的预约表</li>
          <li>② 先说清楚问题，我判断适合哪个牌阵</li>
          <li>③ 确认时间，付款 66 元</li>
          <li>④ 按约好的时间开始，微信语音或文字都行</li>
        </ul>
        <h4>需要准备</h4>
        <ul>
          <li>一个具体的问题（不是「我的运势如何」）</li>
          <li>你能说清的那部分背景，越具体越好</li>
        </ul>
        <h4>价格</h4>
        <p>66 元 / 次，一次一个牌阵。</p>
        <h4>适合谁</h4>
        <p>正在做选择、感到卡住的人。牌不会替你做决定，它负责把你已知但没说出口的部分摆到桌上。</p>`,
    },
    {
      kicker: "服务 · 02 · 99 元",
      title: "星盘解读",
      html: `<h4>你会拿到什么</h4>
        <p>按出生时刻排一张本命盘，逐宫看过去：性格里的惯性、反复卡住的地方、
        真正能用得上的长处。不是泛泛的性格描述，是落到具体处境上的判断。</p>
        <h4>流程</h4>
        <ul>
          <li>① 加微信 BGsmm12138，或填下方的预约表</li>
          <li>② 提供出生日期、时间、城市</li>
          <li>③ 确认时间，付款 99 元</li>
          <li>④ 按约好的时间解读，微信语音或文字都行</li>
        </ul>
        <h4>需要准备</h4>
        <ul>
          <li>出生年月日，以及尽量精确到分钟的时间</li>
          <li>出生城市</li>
          <li>现在最想弄明白的一件事</li>
        </ul>
        <h4>价格</h4>
        <p>99 元 / 次。</p>
        <h4>适合谁</h4>
        <p>想把自己看明白一次的人。也适合正处在转折点、需要重新定位的人。</p>`,
    },
    {
      kicker: "服务 · 03 · 128 元",
      title: "配对 · 命格",
      html: `<h4>你会拿到什么</h4>
        <p>选一种：<b>配对</b>是把两个人的盘放在一起，看你们怎么相处、分歧通常出在哪；
        <b>命格</b>是单独看一生命格的主线，哪些是底色，哪些是后天要磨的部分。
        约半小时，问题当场问完。</p>
        <h4>流程</h4>
        <ul>
          <li>① 加微信 BGsmm12138，说明要配对还是看命格</li>
          <li>② 提供双方的出生日期、时间、城市</li>
          <li>③ 确认时间，付款 128 元</li>
          <li>④ 约 30 分钟，微信语音或文字</li>
        </ul>
        <h4>需要准备</h4>
        <ul>
          <li>配对：两个人的出生信息</li>
          <li>命格：你自己的出生信息</li>
          <li>想重点问的方向，比如关系、事业、家庭</li>
        </ul>
        <h4>价格</h4>
        <p>128 元 / 次，约半小时。</p>
        <h4>适合谁</h4>
        <p>正在一段关系里想看清楚的人，或者想知道自己这一路的底色、不必再瞎试的人。</p>`,
    },
  ];

  function bindServices(modal) {
    document.querySelectorAll(".svc").forEach((el, index) => {
      const data = SERVICES[index];
      if (!data) return;
      const fire = () => modal.open({ ...data, art: "" });
      el.addEventListener("click", fire);
      el.addEventListener("keydown", (e) => {
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          fire();
        }
      });
    });
  }

  /* ----------------------------------------------------------
     11. 知识库状态：线上跑的是示例库还是正式库，文案要跟着变
     ---------------------------------------------------------- */
  function bindIndexStatus() {
    const title = document.getElementById("library-title");
    const lede = document.getElementById("library-lede");
    const oracleLede = document.getElementById("oracle-lede");
    if (!title && !lede) return;

    fetch("/api/health")
      .then((r) => r.json())
      .then((data) => {
        const info = data.index || {};
        if (info.source === "正式索引") return; // 正式库不用改文案

        const chunks = info.chunks ? `${info.chunks} 块` : "若干块";
        if (title) title.textContent = "示例资料，演示检索";
        if (lede) {
          lede.innerHTML =
            `当前部署运行的是<strong>示例知识库</strong>（${chunks}），用于演示检索与出处标注。` +
            `完整书库留在本地，不随仓库发布。`;
        }
        if (oracleLede) {
          oracleLede.innerHTML =
            `这里是<strong>示例资料</strong>的演示：问一句，看看它如何检索、作答、标注出处——` +
            `查不到时它会直说没有，而不是编一个。`;
        }
      })
      .catch(() => {});
  }

  /* ---------------------------------------------------------- */
  const boot = () => {
    buildStars();
    buildAstrolabe();
    bindHeader();

    const modal = bindModal();
    bindPointer();
    bindReveal();
    bindTilt();
    bindDeck(modal);
    bindServices(modal);
    bindLibrary(modal);
    bindOracle(modal);
    bindBooking();
    bindIndexStatus();
  };

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }
})();
