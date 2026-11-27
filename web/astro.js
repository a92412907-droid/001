/* ============================================================
   星盘关系分析：表单 → 接口 → 双轮盘 / 表格 / 相位 / 解读
   ============================================================ */

(() => {
  "use strict";

  const CITIES = [
    "北京", "上海", "广州", "深圳", "杭州", "成都", "南京", "武汉", "西安", "重庆",
    "苏州", "天津", "长沙", "郑州", "青岛", "厦门", "昆明", "合肥", "济南", "沈阳",
    "大连", "福州", "哈尔滨", "长春", "石家庄", "太原", "南昌", "贵阳", "南宁", "海口",
    "兰州", "乌鲁木齐", "呼和浩特", "银川", "西宁", "拉萨", "香港", "台北", "澳门",
    "东京", "首尔", "新加坡", "纽约", "伦敦", "巴黎", "洛杉矶", "悉尼",
  ];

  const SIGN_GLYPHS = ["♈", "♉", "♊", "♋", "♌", "♍", "♎", "♏", "♐", "♑", "♒", "♓"];
  // 加 U+FE0E 变体选择符，强制按文字符号渲染（否则 Windows 会退回彩色 emoji）
  const TXT = (glyph) => `${glyph}\uFE0E`;
  const SOFT = new Set(["三合", "六合"]);
  const HARD = new Set(["刑相", "对分"]);

  const $ = (sel) => document.querySelector(sel);

  function fillCities() {
    ["#a-city", "#b-city"].forEach((sel) => {
      const host = $(sel);
      if (!host) return;
      host.innerHTML = CITIES.map((c) => `<option value="${c}">${c}</option>`).join("");
    });
  }

  /* ---------------- 轮盘 ---------------- */
  function renderWheel(a, b) {
    const S = 460;
    const C = S / 2;
    const R_SIGN = 196;
    const R_INNER = 150;
    const R_A = 148;
    const R_B = 108;

    const pt = (r, lon) => {
      const t = ((180 - lon) * Math.PI) / 180;
      return [C + r * Math.cos(t), C - r * Math.sin(t)];
    };

    const parts = [];

    // 圆环
    parts.push(`<circle cx="${C}" cy="${C}" r="${R_SIGN}" fill="none" stroke="rgba(201,169,98,.35)" stroke-width="1"/>`);
    parts.push(`<circle cx="${C}" cy="${C}" r="${R_INNER}" fill="none" stroke="rgba(201,169,98,.2)" stroke-width="0.8"/>`);
    parts.push(`<circle cx="${C}" cy="${C}" r="${R_B - 14}" fill="none" stroke="rgba(232,228,240,.08)" stroke-width="0.8"/>`);

    // 12 星座分界与符号
    for (let i = 0; i < 12; i += 1) {
      const [x1, y1] = pt(R_INNER, i * 30);
      const [x2, y2] = pt(R_SIGN, i * 30);
      parts.push(`<line x1="${x1.toFixed(1)}" y1="${y1.toFixed(1)}" x2="${x2.toFixed(1)}" y2="${y2.toFixed(1)}" stroke="rgba(201,169,98,.18)" stroke-width="0.8"/>`);

      const [gx, gy] = pt(R_SIGN - 15, i * 30 + 15);
      parts.push(`<text x="${gx.toFixed(1)}" y="${(gy + 5).toFixed(1)}" text-anchor="middle" font-size="14" fill="rgba(201,169,98,.55)" font-family="serif">${TXT(SIGN_GLYPHS[i])}</text>`);
    }

    // 上升点轴线
    [["A", a.asc, "rgba(201,169,98,.5)"], ["B", b.asc, "rgba(107,91,158,.75)"]].forEach(([, lon, color]) => {
      const [x, y] = pt(R_SIGN, lon);
      const [x2, y2] = pt(28, lon);
      parts.push(`<line x1="${x.toFixed(1)}" y1="${y.toFixed(1)}" x2="${x2.toFixed(1)}" y2="${y2.toFixed(1)}" stroke="${color}" stroke-width="0.8" stroke-dasharray="3 5"/>`);
    });

    // 相位连线（画在圆内，先画线后画点）
    (a.__aspects || []).forEach((asp) => {
      const lonA = a.bodies[asp.a];
      const lonB = b.bodies[asp.b];
      if (lonA === undefined || lonB === undefined) return;
      const [x1, y1] = pt(R_A, lonA);
      const [x2, y2] = pt(R_B, lonB);
      const color = SOFT.has(asp.type)
        ? "rgba(201,169,98,.42)"
        : HARD.has(asp.type)
          ? "rgba(155,90,190,.42)"
          : "rgba(232,228,240,.16)";
      parts.push(`<line x1="${x1.toFixed(1)}" y1="${y1.toFixed(1)}" x2="${x2.toFixed(1)}" y2="${y2.toFixed(1)}" stroke="${color}" stroke-width="0.9"/>`);
    });

    // 行星点
    const drawRing = (chart, r, color, prefix) => {
      chart.detail.forEach((body) => {
        if (body.name === "天顶") return;
        const [x, y] = pt(r, body.lon);
        const [tx, ty] = pt(r + (prefix === "A" ? 12 : -14), body.lon);
        parts.push(`<line x1="${(x).toFixed(1)}" y1="${(y).toFixed(1)}" x2="${pt(r + (prefix === "A" ? 9 : -9), body.lon)[0].toFixed(1)}" y2="${pt(r + (prefix === "A" ? 9 : -9), body.lon)[1].toFixed(1)}" stroke="${color}" stroke-width="1.4"/>`);
        parts.push(`<circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="2.4" fill="${color}"/>`);
        parts.push(`<text x="${tx.toFixed(1)}" y="${(ty + 3).toFixed(1)}" text-anchor="middle" font-size="10" fill="${color}" font-family="serif">${TXT(body.glyph)}</text>`);
      });
    };

    drawRing(a, R_A, "rgba(232,228,240,.85)", "A");
    drawRing(b, R_B, "rgba(139,120,200,.9)", "B");

    parts.push(`<circle cx="${C}" cy="${C}" r="4" fill="rgba(201,169,98,.6)"/>`);

    $("#wheel").innerHTML = `<svg viewBox="0 0 ${S} ${S}" role="img" aria-label="双人合盘轮盘">${parts.join("")}</svg>`;
  }

  /* ---------------- 各区块 ---------------- */
  function renderBigThree(a, b) {
    const block = (chart, label) => {
      const bt = chart.big_three;
      const item = (name, sign) => `
        <div class="bt-item">
          <span class="bt-sign">${TXT(sign.glyph)}</span>
          <span class="bt-text">
            <b>${name}</b>
            <em>${sign.name} ${sign.degree}°</em>
          </span>
        </div>`;
      return `
        <p class="bt-label">${label}</p>
        ${item("太阳", bt.sun)}
        ${item("月亮", bt.moon)}
        ${item("上升", bt.rising)}`;
    };
    $("#bt-a").innerHTML = block(a, "A · 你");
    $("#bt-b").innerHTML = block(b, "B · 对方");
  }

  function renderTable(chart, sel, label) {
    const rows = chart.detail
      .map(
        (body) => `
        <tr>
          <td class="glyph">${TXT(body.glyph)}</td>
          <td>${body.name}</td>
          <td>${TXT(body.sign_glyph)} ${body.sign} ${body.degree}°</td>
          <td class="num">${body.house} 宫</td>
        </tr>`
      )
      .join("");
    $(sel).innerHTML = `
      <p class="table-label">${label}</p>
      <table class="planet-table">
        <thead><tr><th></th><th>行星</th><th>落座</th><th>宫位</th></tr></thead>
        <tbody>${rows}</tbody>
      </table>`;
  }

  function renderAspects(data) {
    const host = $("#aspects");
    const items = data.synastry.highlights || [];
    if (!items.length) {
      host.innerHTML = `<p class="table-label">主要相位</p><p class="reading-note">没有明显的主要相位，互动比较松散。</p>`;
      return;
    }
    const rows = items
      .map((asp) => {
        const cls = SOFT.has(asp.type) ? "soft" : HARD.has(asp.type) ? "hard" : "neutral";
        return `
        <li>
          <span class="asp-type ${cls}">${asp.type}</span>
          <span class="asp-pair">A 的 ${asp.a} — B 的 ${asp.b}</span>
          <span class="asp-orb">容许度 ${asp.orb}°</span>
        </li>`;
      })
      .join("");
    host.innerHTML = `
      <p class="table-label">主要相位 · 共 ${data.synastry.count} 个</p>
      <ul class="aspect-list">${rows}</ul>`;
  }

  function formatReading(text) {
    return text
      .split(/\n{2,}/)
      .map((block) => {
        const trimmed = block.trim();
        if (!trimmed) return "";
        if (/^#{2,3}\s/.test(trimmed)) return `<h4>${escapeHtml(trimmed.replace(/^#{2,3}\s*/, ""))}</h4>`;
        return `<p>${escapeHtml(trimmed).replace(/\n/g, "<br>")}</p>`;
      })
      .join("");
  }

  function escapeHtml(str) {
    return str.replace(/[&<>]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;" }[c]));
  }

  /* ---------------- 提交 ---------------- */
  async function submit(event) {
    event.preventDefault();
    const status = $("#astro-status");
    const btn = $("#astro-btn");

    if (window.Funnel && window.Funnel.Quota.left() <= 0) {
      document.querySelector('[data-step="result"]').hidden = false;
      $("#astro-reading").innerHTML = `<p class="reading-note">今天的免费额度用完了。留下联系方式，我们把这两张盘接着看完。</p>`;
      $("#astro-cta").innerHTML = window.Funnel.ctaHtml("astro", "想看完整合盘？", "留个联系方式，我们接着聊。");
      return;
    }

    // 上限是相对量：提交前重算一次，避免页面挂着跨过零点后放行
    const limit = window.SiteDate ? window.SiteDate.refresh() : "";
    const dateA = $("#a-date");
    const dateB = $("#b-date");
    const errA = window.SiteDate ? window.SiteDate.check(dateA.value, limit) : "";
    const errB = window.SiteDate ? window.SiteDate.check(dateB.value, limit) : "";
    if (errA || errB) {
      status.textContent = errA ? `A 的${errA}` : `B 的${errB}`;
      (errA ? dateA : dateB).focus();
      return;
    }

    const payload = {
      a: { date: $("#a-date").value, time: $("#a-time").value || "12:00", tz: 8, city: $("#a-city").value },
      b: { date: $("#b-date").value, time: $("#b-time").value || "12:00", tz: 8, city: $("#b-city").value },
    };
    if (!payload.a.date || !payload.b.date) {
      status.textContent = "两人的出生日期都要填。";
      return;
    }

    btn.disabled = true;
    status.textContent = "正在排盘并生成解读，约 5 秒…";

    try {
      const res = await fetch("/api/astro", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const data = await res.json();
      if (!res.ok) {
        status.textContent = data.error || "排盘失败，检查一下日期。";
        btn.disabled = false;
        return;
      }

      if (window.Funnel) window.Funnel.Quota.use();
      status.textContent = "";

      const chartA = { ...data.a, __aspects: data.synastry.highlights };
      const chartB = data.b;

      renderBigThree(chartA, chartB);
      renderWheel(chartA, chartB);
      renderTable(chartA, "#table-a", "A 的行星");
      renderTable(chartB, "#table-b", "B 的行星");
      renderAspects(data);
      $("#astro-reading").innerHTML = formatReading(data.reading);
      $("#astro-cta").innerHTML = window.Funnel.ctaHtml(
        "astro",
        "想细聊这张合盘？",
        "相位说的是模式，具体到你们之间发生过什么，得聊过才知道。"
      );

      const result = document.querySelector('[data-step="result"]');
      result.hidden = false;
      result.scrollIntoView({ behavior: "smooth", block: "start" });
    } catch (err) {
      status.textContent = "网络不通，稍后再试。";
    } finally {
      btn.disabled = false;
    }
  }

  document.addEventListener("DOMContentLoaded", () => {
    fillCities();
    $("#astro-form").addEventListener("submit", submit);
  });
})();
