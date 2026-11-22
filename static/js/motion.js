/* ===== 動態層：進場、數字跳動、長條成長、頁首捲動進度、選單滑動底線 =====
   規則（issue #15）：
   - 「減少動態效果」（prefers-reduced-motion）時，進場、數字跳動、長條成長、捲動進度條全部關閉；
     選單底線仍要標出目前頁，所以保留，只是不滑動（CSS 關掉 transition）。
   - 手機寬度照常保留淡入、數字跳動、長條成長（只有背景鍵盤在手機關閉，見 keyfx.js）。
   - 腳本沒載入或失效時，內容照常顯示（.rv 的隱藏只有這支腳本加上 class 之後才生效）。
   只改外觀，不碰任何數字：跳動結束時一定還原成原本的文字。 */
(function () {
  var mq = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)");
  var RM = !!(mq && mq.matches);
  var $ = function (s, r) { return (r || document).querySelector(s); };

  /* 捲動進度條（頁首底部的綠線）；減少動態效果時不顯示 */
  var top = $("header.top");
  if (top && !RM) {
    var sp = document.createElement("i"); sp.className = "sp-bar"; sp.setAttribute("aria-hidden", "true"); top.appendChild(sp);
    var upd = function () { var h = document.documentElement, m = h.scrollHeight - innerHeight; sp.style.transform = "scaleX(" + (m > 0 ? Math.min(1, scrollY / m) : 0) + ")"; };
    addEventListener("scroll", upd, { passive: true }); addEventListener("resize", upd);
    addEventListener("hashchange", function () { setTimeout(upd, 50); }); upd();
  }

  /* 選單：會滑動的底線（目前頁的標示） */
  var nav = $("nav.main");
  if (nav) {
    var ink = document.createElement("span"); ink.className = "nav-ink"; ink.setAttribute("aria-hidden", "true"); nav.appendChild(ink);
    var place = function () {
      var a = nav.querySelector('a[aria-current="page"]'); if (!a) { ink.style.opacity = 0; return; }
      ink.style.opacity = 1; ink.style.width = a.offsetWidth + "px"; ink.style.transform = "translateX(" + a.offsetLeft + "px)";
    };
    addEventListener("hashchange", function () { setTimeout(place, 10); }); addEventListener("resize", place); setTimeout(place, 30);
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(place);
  }

  /* 外部（例如偵測頁出結果時）要重播某一塊的進場；減少動態效果時什麼都不做 */
  window.SCA_replay = function () {};
  if (RM) return;

  /* 數字從 0 跳到目標值 */
  var NUMSEL = ".rk-t b, .meta b, .paper .stat, .sitebar .lab .v2-mono, .verdict .v2-mono, .compare td.b, .compare td.a";
  function countUp(el) {
    if (el.dataset.cnt) return; el.dataset.cnt = "1";
    var w = document.createTreeWalker(el, NodeFilter.SHOW_TEXT), node = null, m = null;
    while (w.nextNode()) { m = w.currentNode.nodeValue.match(/\d+(?:\.\d+)?/); if (m) { node = w.currentNode; break; } }
    if (!node) return;
    var txt = node.nodeValue, pre = txt.slice(0, m.index), suf = txt.slice(m.index + m[0].length),
        target = parseFloat(m[0]), dec = (m[0].split(".")[1] || "").length, t0 = performance.now();
    (function step(t) {
      var k = Math.min(1, (t - t0) / 900), e = 1 - Math.pow(1 - k, 3);
      node.nodeValue = pre + (target * e).toFixed(dec) + suf;
      if (k < 1) requestAnimationFrame(step); else node.nodeValue = txt;   // 結束一定還原成原文
    })(t0);
    setTimeout(function () { node.nodeValue = txt; }, 1100);   // 保險：分頁在背景、動畫格被暫停時，也不會停在中間值
  }
  /* 長條從 0 長到目標寬度 */
  function grow(i) {
    if (i.dataset.grown) return; i.dataset.grown = "1";
    var w = i.style.width; if (!w) return;
    i.style.transition = "none"; i.style.width = "0%"; void i.offsetWidth;
    i.style.transition = ""; requestAnimationFrame(function () { i.style.width = w; });
  }
  function onIn(el) {
    [].forEach.call(el.querySelectorAll(NUMSEL), countUp);
    [].forEach.call(el.querySelectorAll(".bar>i"), grow);
  }
  function show(el) { el.classList.add("in"); onIn(el); }

  if (!("IntersectionObserver" in window)) return;
  var SEL = ".view h1, .view .lead, .view .hero .row, .view > .wrap > .stack > *, .view .v2-card, .view .paper, .view .cta, .view .sig-band, .view .grid2 > *, .view .rk";
  var io = new IntersectionObserver(function (es) {
    es.forEach(function (e) { if (e.isIntersecting) { show(e.target); io.unobserve(e.target); } });
  }, { rootMargin: "0px 0px -8% 0px" });
  function scan() {
    var v = document.querySelector(".panel.active .view"); if (!v) return;
    var els = [].slice.call(v.querySelectorAll(SEL)).filter(function (el) { return !el.classList.contains("rv") && !el.closest("#g-root"); });
    els.forEach(function (el) {
      if (el.parentNode && el.parentNode.closest && el.parentNode.closest(".rv")) return;
      var sib = el.parentNode ? [].indexOf.call(el.parentNode.children, el) : 0;
      el.style.transitionDelay = Math.min(sib, 5) * 70 + "ms";
      el.classList.add("rv");
      var r = el.getBoundingClientRect();
      if (r.height && r.top < innerHeight * 0.98 && r.bottom > 0) { requestAnimationFrame(function () { requestAnimationFrame(function () { show(el); }); }); }
      else io.observe(el);
    });
  }
  /* 讓某一塊重新播放進場（例如偵測完成後的結果卡） */
  window.SCA_replay = function (el) {
    if (!el || !el.classList.contains("rv")) return;
    el.classList.remove("in");
    [].forEach.call(el.querySelectorAll("[data-cnt],[data-grown]"), function (x) { delete x.dataset.cnt; delete x.dataset.grown; });
    void el.offsetWidth; requestAnimationFrame(function () { requestAnimationFrame(function () { show(el); }); });
  };
  var tm = null; function later() { clearTimeout(tm); tm = setTimeout(scan, 30); }
  addEventListener("hashchange", later);
  /* 會一直更新的小地方（計時、狀態列、波形）不要觸發重掃 */
  var NOISY = "svg,.vz,.sig-band,#rec-timer,#df-timer,#dt-status,#df-status,#df-st-a,#df-st-b,#df-msg,#f-msg";
  new MutationObserver(function (rs) {
    for (var i = 0; i < rs.length; i++) {
      var t = rs[i].target;
      if (t.nodeType === 1 && !t.closest(NOISY)) { later(); return; }
    }
  }).observe(document.querySelector("main"), { childList: true, subtree: true });
  scan();
})();
