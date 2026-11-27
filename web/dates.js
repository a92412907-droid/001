/* ============================================================
   出生日期上限：最晚可填到后天（含）
   ------------------------------------------------------------
   为什么不用写死的 max：上限是相对量，跨零点就会变；
   为什么按东八区算：站点按北京时间营业，用客户端本地时区会让
   跨境用户差一天，也能被改系统时钟绕过。
   ============================================================ */

(() => {
  "use strict";

  const TZ = "Asia/Shanghai";
  const AHEAD_DAYS = 2; // 后天（含）

  /* 取某时区下的「今天」日历日，YYYY-MM-DD。
     用 formatToParts 拼装，不依赖 locale 的输出格式。 */
  function todayIn(tz) {
    const parts = new Intl.DateTimeFormat("en-US", {
      timeZone: tz,
      year: "numeric",
      month: "2-digit",
      day: "2-digit",
    }).formatToParts(new Date());
    const get = (type) => parts.find((p) => p.type === type).value;
    return `${get("year")}-${get("month")}-${get("day")}`;
  }

  /* 日历日加减。用 UTC 中午做锚点，避开月末与夏令时的坑。 */
  function plusDays(ymd, n) {
    const d = new Date(`${ymd}T12:00:00Z`);
    d.setUTCDate(d.getUTCDate() + n);
    return d.toISOString().slice(0, 10);
  }

  const maxBirthDate = () => plusDays(todayIn(TZ), AHEAD_DAYS);

  const message = (max) => `出生日期最晚填到后天（${max}）。`;

  /* 返回错误文案；合法则返回空串。YYYY-MM-DD 可直接按字符串比较。 */
  function check(value, max = maxBirthDate()) {
    if (!value) return ""; // 空值交给 required / 提交时的必填判断
    return value > max ? message(max) : "";
  }

  /* 把上限挂到所有 data-birth 的日期框上，并在聚焦/每分钟刷新，
     避免页面挂着跨过零点后仍按昨天的「后天」放行。 */
  const inputs = () => document.querySelectorAll('input[type="date"][data-birth]');

  function refresh() {
    const max = maxBirthDate();
    inputs().forEach((el) => {
      el.max = max;
      el.dataset.maxBirth = max;
    });
    return max;
  }

  function bind() {
    if (!inputs().length) return;
    refresh();
    inputs().forEach((el) => el.addEventListener("focus", refresh));
    setInterval(refresh, 60_000);
  }

  window.SiteDate = { TZ, AHEAD_DAYS, maxBirthDate, message, check, refresh };

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", bind);
  } else {
    bind();
  }
})();
