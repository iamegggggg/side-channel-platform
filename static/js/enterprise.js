// 企業方案頁：預約表單、管理後台構想的展開／收合。
// 企業版還在構想階段，表單不會把資料送到任何地方（沒有呼叫任何 API，也不存任何東西）。
(function () {
  "use strict";
  var $ = function (id) { return document.getElementById(id); };
  var RM = !!(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches);

  /* ---------- 預約表單（示範：只驗證，不送出） ---------- */
  var form = $("contact-form");
  if (form) {
    form.addEventListener("submit", function (e) {
      e.preventDefault();
      var v = function (id) { return ($(id) || {}).value || ""; };
      var ok = v("f-co").trim() && v("f-p").trim() && /.+@.+\..+/.test(v("f-m"));
      $("f-msg").textContent = ok
        ? "已送出（示範版不會真的寄出資料）。"
        : "請填寫公司名稱、聯絡人與有效的 Email。";
    });
  }

  /* ---------- IT 管理後台構想：預設收合，按「看管理後台」展開並捲過去，再按一次或按「關閉」收起 ---------- */
  var box = $("ent-console"), toggle = $("ent-toggle"), close = $("ent-close");
  if (box && toggle) {
    var setOpen = function (open, scroll) {
      box.hidden = !open;
      toggle.setAttribute("aria-expanded", open ? "true" : "false");
      if (open && scroll) setTimeout(function () { box.scrollIntoView({ behavior: RM ? "auto" : "smooth", block: "start" }); }, 30);
    };
    toggle.addEventListener("click", function () { setOpen(box.hidden, true); });
    if (close) close.addEventListener("click", function () {
      setOpen(false, false);
      toggle.scrollIntoView({ behavior: RM ? "auto" : "smooth", block: "center" });
      toggle.focus({ preventScroll: true });
    });
    /* 舊網址 #ent-console：直接展開，不然錨點會落在隱藏的區塊上 */
    var fromHash = function () { if (location.hash === "#ent-console") setOpen(true, true); };
    window.addEventListener("hashchange", fromHash);
    fromHash();
  }
})();
