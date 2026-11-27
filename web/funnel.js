/* ============================================================
   转化漏斗：免费额度 → 结果引导 → 留资 → 私域
   三个页面共用。刻意做得克制：不弹窗轰炸，只在结果之后出现一次。
   ============================================================ */

(() => {
  "use strict";

  const QUOTA_KEY = "siderea_quota";
  const FREE_PER_DAY = 3;

  const today = () => new Date().toISOString().slice(0, 10);

  function readQuota() {
    try {
      const raw = JSON.parse(localStorage.getItem(QUOTA_KEY) || "{}");
      if (raw.date !== today()) return { date: today(), used: 0 };
      return { date: raw.date, used: Number(raw.used) || 0 };
    } catch (e) {
      return { date: today(), used: 0 };
    }
  }

  function writeQuota(state) {
    try {
      localStorage.setItem(QUOTA_KEY, JSON.stringify(state));
    } catch (e) {}
  }

  const Quota = {
    left() {
      return Math.max(0, FREE_PER_DAY - readQuota().used);
    },
    use() {
      const state = readQuota();
      state.used += 1;
      writeQuota(state);
      syncBadge();
      return Quota.left();
    },
    reset() {
      writeQuota({ date: today(), used: 0 });
      syncBadge();
    },
  };

  function syncBadge() {
    document.querySelectorAll("[data-quota]").forEach((el) => {
      const left = Quota.left();
      el.textContent = left > 0 ? `今日剩余 ${left} 次免费` : "今日免费额度已用完";
      el.classList.toggle("is-empty", left === 0);
    });
  }

  /* ---------------- 留资浮层 ---------------- */
  let overlay = null;

  function buildOverlay() {
    if (overlay) return overlay;
    overlay = document.createElement("div");
    overlay.className = "overlay";
    overlay.id = "lead-overlay";
    overlay.hidden = true;
    overlay.innerHTML = `
      <div class="modal lead-modal" role="dialog" aria-modal="true" aria-labelledby="lead-title">
        <button class="modal-close" type="button" data-lead-close aria-label="关闭">×</button>
        <div class="lead-body">
          <p class="modal-kicker">预约 · 一对一</p>
          <h3 class="modal-title" id="lead-title">留下联系方式</h3>
          <p class="lead-sub">30 分钟，把你的牌面或星盘落到具体处境。24 小时内回你。</p>
          <form class="lead-form" id="lead-form">
            <div class="field">
              <label for="lead-name">称呼</label>
              <input id="lead-name" name="name" type="text" autocomplete="name" placeholder="怎么称呼你">
            </div>
            <div class="field">
              <label for="lead-contact">微信 / 手机</label>
              <input id="lead-contact" name="contact" type="text" required autocomplete="tel" placeholder="方便联系到你的方式">
            </div>
            <div class="field">
              <label for="lead-intent">想聊什么</label>
              <textarea id="lead-intent" name="intent" rows="2" placeholder="比如：最近在考虑换工作"></textarea>
            </div>
            <input type="hidden" name="source" value="site">
            <button class="btn btn-gold full" type="submit">提交</button>
            <p class="form-status" id="lead-status" role="status" aria-live="polite"></p>
          </form>
          <div class="lead-done" id="lead-done" hidden>
            <p class="lead-done-title">已收到</p>
            <p>我们会尽快加你。想先看完整解读的话，扫码加微信，备注「星台」。</p>
            <div class="qr-slot" aria-label="微信二维码占位">
              <span>微信二维码</span>
              <small>把公众号/个人号二维码放进 assets/qr.png，改这里的 img 即可</small>
            </div>
          </div>
        </div>
      </div>`;
    document.body.appendChild(overlay);

    overlay.addEventListener("click", (e) => {
      if (e.target === overlay || e.target.dataset.leadClose !== undefined) closeLead();
    });
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape") closeLead();
    });

    overlay.querySelector("#lead-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const form = e.currentTarget;
      const status = overlay.querySelector("#lead-status");
      const payload = {
        name: form.name.value.trim(),
        contact: form.contact.value.trim(),
        intent: form.intent.value.trim(),
        source: form.source.value,
      };
      if (payload.contact.length < 4) {
        status.textContent = "微信号或手机号太短了。";
        return;
      }
      status.textContent = "正在提交…";
      try {
        const res = await fetch("/api/lead", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        });
        const data = await res.json();
        if (!res.ok) {
          status.textContent = data.error || "提交失败，稍后再试。";
          return;
        }
        form.hidden = true;
        overlay.querySelector("#lead-done").hidden = false;
      } catch (err) {
        status.textContent = "网络不通，稍后再试。";
      }
    });

    return overlay;
  }

  function openLead(source, intent) {
    buildOverlay();
    overlay.querySelector("#lead-form").reset();
    overlay.querySelector("#lead-form").hidden = false;
    overlay.querySelector("#lead-done").hidden = true;
    overlay.querySelector("#lead-status").textContent = "";
    overlay.querySelector("input[name=source]").value = source || "site";
    if (intent) overlay.querySelector("#lead-intent").value = intent;
    overlay.hidden = false;
    document.body.style.overflow = "hidden";
    overlay.querySelector("#lead-contact").focus();
  }

  function closeLead() {
    if (!overlay || overlay.hidden) return;
    overlay.hidden = true;
    document.body.style.overflow = "";
  }

  /* ---------------- 结果后的引导卡 ---------------- */
  function ctaHtml(source, title, sub) {
    return `
      <aside class="cta-card">
        <p class="cta-kicker">下一步</p>
        <h4>${title || "想就这次结果继续聊？"}</h4>
        <p>${sub || "30 分钟一对一，把牌面和相位落到你的实际处境里。"}</p>
        <button class="btn btn-gold" type="button" data-lead="${source}">预约一对一</button>
        <p class="cta-note">留个联系方式即可，24 小时内回你。</p>
      </aside>`;
  }

  function bindDelegates() {
    document.addEventListener("click", (e) => {
      const trigger = e.target.closest("[data-lead]");
      if (trigger) {
        openLead(trigger.dataset.lead, trigger.dataset.intent || "");
      }
    });
  }

  document.addEventListener("DOMContentLoaded", () => {
    bindDelegates();
    syncBadge();
  });

  window.Funnel = {
    Quota,
    openLead,
    closeLead,
    ctaHtml,
    syncBadge,
    FREE_PER_DAY,
  };
})();
