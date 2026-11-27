// 首頁：新聞與論文「發牌」展示（#56）。
// 16 則內容放在 templates/index.html 的 <template id="nd-src">（依年份由新到舊，data-id 對應 static/img/news/<id>.webp）。
// 為什麼放 template：中英切換引擎會翻譯畫面上的文字節點，JS 若讀到翻成英文的節點，切回中文就還原不回去；template 內容不會被翻譯，
// 複製出來的牌再由引擎翻譯。所有畫面文字都是獨立的文字節點，字典 i18n-dict.js 逐個比對。
// 流程：一開始只有牌堆與「發牌」按鈕 → 一次發 8 張（飛出、翻開、漂浮）→ 再發 8 張／收牌／篩選（切換時先收牌再發該類）。
// 減少動態效果：不飛、不漂浮、不傾斜、翻牌不做動畫，直接顯示，也不播音效。
(function () {
"use strict";
var root = document.getElementById("nd"), tpl = document.getElementById("nd-src");
if (!root || !tpl || !tpl.content) return;

var HAND = 8;                                                    // 一次發幾張
var REDUCE = !!(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches);
var LOGO = root.getAttribute("data-logo") || "", ART = root.getAttribute("data-art") || "";
var $ = function (s) { return root.querySelector(s); };
var esc = function (s) { return String(s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); };
var wait = function (ms) { return new Promise(function (r) { setTimeout(r, ms); }); };

/* ── 資料：從 template 讀（原文是中文，不會被翻譯引擎動到） ── */
var NEWS = [].map.call(tpl.content.querySelectorAll("a[data-id]"), function (a) {
  var yr = a.querySelector(".yr").cloneNode(true), kd = yr.querySelector(".kd"), kind = kd.textContent.trim();
  kd.remove();
  var st = a.querySelector(".stat"), stat = "", statl = "";
  if (st) { statl = (st.querySelector("small") || { textContent: "" }).textContent.trim(); stat = st.firstChild.nodeValue.trim(); }
  return { id: a.getAttribute("data-id"), k: a.getAttribute("data-k"), href: a.getAttribute("href"), kind: kind,
           yr: yr.textContent.trim(), t: a.querySelector("h3").textContent.trim(), d: a.querySelector(".venue").textContent.trim(), stat: stat, statl: statl };
});

var ICON = {
  news: '<svg class="nd-ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 5h13v14H6a2 2 0 0 1-2-2z"/><path d="M17 8h3v9a2 2 0 0 1-2 2"/><path d="M7 9h7M7 12h7M7 15h4"/></svg>',
  paper: '<svg class="nd-ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5"/><path d="M9 13h6M9 17h6M9 9h2"/></svg>'
};
var coverHTML = function () { return '<div class="nd-cover"><span class="nd-mark"><img src="' + esc(LOGO) + '" alt=""></span><span class="nd-brand">SCA MONITOR</span></div>'; };

/* 插畫：static/img/news/<id>.webp；載入失敗就留下程式畫的波形與圖示當備用 */
function art(i, k, id) {
  var s = i * 9301 + 49297, r = function () { s = (s * 9301 + 49297) % 233280; return s / 233280; };
  var lines = [0, 1, 2].map(function (j) {
    var d = "M0 " + (40 + j * 26);
    for (var x = 0; x <= 240; x += 8) d += " L" + x + " " + (40 + j * 26 + (r() - 0.5) * (k === "news" ? 30 : 18) * (j === 1 ? 1.6 : 1)).toFixed(1);
    return '<path d="' + d + '" fill="none" stroke="var(--nd-acc)" stroke-opacity="' + (0.18 + j * 0.12) + '" stroke-width="' + (j === 1 ? 2.4 : 1.4) + '"/>';
  }).join("");
  return '<svg viewBox="0 0 240 132" preserveAspectRatio="none" aria-hidden="true">' + lines + "</svg>" + ICON[k] + '<img src="' + esc(ART + id + ".webp") + '" alt="">';
}
function cardHTML(n, i) {
  var parts = n.yr.split(" · "), year = parts.shift(), src = parts.join(" · ");
  return '<div class="nd-card" data-k="' + n.k + '" data-id="' + esc(n.id) + '" tabindex="0" role="button" aria-pressed="false">' +
    '<div class="nd-face nd-front"><span class="nd-frame"></span>' +
      '<div class="nd-top"><span class="nd-kind">' + esc(n.kind) + '</span><span class="nd-year">' + esc(year) + "</span></div>" +
      '<div class="nd-art">' + art(i + 1, n.k, n.id) + "</div>" +
      '<div class="nd-title">' + esc(n.t) + "</div>" +
      '<div class="nd-src"><span>' + esc(src) + '<br><span class="nd-flip-hint">點一下翻牌 ↻</span></span>' +
        (n.stat ? '<span class="nd-stat"><b>' + esc(n.stat) + "</b><small>" + esc(n.statl) + "</small></span>" : "") + "</div>" +
      '<span class="nd-foil"></span><span class="nd-glare"></span></div>' +
    '<div class="nd-face nd-info"><span class="nd-kind">' + esc(n.kind) + "</span><h3>" + esc(n.t) + "</h3><p>" + esc(n.d) + "</p>" +
      '<span class="nd-meta"><span>' + esc(n.yr) + "</span>" + (n.stat ? '<span>・論文報告：</span><span>' + esc(n.stat) + "</span> <span>" + esc(n.statl) + "</span>" : "") + "</span>" +
      '<a class="nd-read" href="' + esc(n.href) + '" target="_blank" rel="noopener" tabindex="-1">閱讀原文 ↗</a></div></div>';
}
function bindCard(el) {
  var link = el.querySelector(".nd-read");
  var slot = el.closest(".nd-slot");
  function flip() { if (!slot.classList.contains("revealed")) return;   // 還在飛、還沒翻開的牌不能翻
    var on = !el.classList.contains("flipped"); el.classList.toggle("flipped", on); el.setAttribute("aria-pressed", on ? "true" : "false"); link.tabIndex = on ? 0 : -1; }
  el.addEventListener("click", function (e) { if (!e.target.closest("a")) flip(); });
  el.addEventListener("keydown", function (e) { if ((e.key === "Enter" || e.key === " ") && e.target === el) { e.preventDefault(); flip(); } });
  var img = el.querySelector(".nd-art img");
  img.addEventListener("error", function () { img.remove(); });
  if (REDUCE) return;
  el.addEventListener("pointermove", function (e) {
    if (e.pointerType === "touch" || !slot.classList.contains("revealed")) return;
    var r = el.getBoundingClientRect(), x = (e.clientX - r.left) / r.width, y = (e.clientY - r.top) / r.height;
    el.style.setProperty("--ry", ((x - 0.5) * 26).toFixed(1) + "deg"); el.style.setProperty("--rx", ((0.5 - y) * 22).toFixed(1) + "deg");
    el.style.setProperty("--mx", (x * 100).toFixed(1) + "%"); el.style.setProperty("--my", (y * 100).toFixed(1) + "%"); el.style.setProperty("--gx", (x * 100).toFixed(1) + "%");
    el.classList.add("hover");
  });
  el.addEventListener("pointerleave", function () { el.classList.remove("hover"); el.style.setProperty("--rx", "0deg"); el.style.setProperty("--ry", "0deg"); });
}

/* ── 發牌音效：Web Audio 合成的翻紙聲，不用音檔；只在使用者按下發牌後才會被呼叫 ── */
var actx = null, soundOn = true;
function flick(pitch) {
  if (!soundOn || REDUCE) return;
  try {
    actx = actx || new (window.AudioContext || window.webkitAudioContext)();
    if (actx.state === "suspended") actx.resume();
    var len = 0.07, buf = actx.createBuffer(1, Math.floor(actx.sampleRate * len), actx.sampleRate), d = buf.getChannelData(0);
    for (var i = 0; i < d.length; i++) d[i] = (Math.random() * 2 - 1) * Math.pow(1 - i / d.length, 3);
    var src = actx.createBufferSource(); src.buffer = buf;
    var f = actx.createBiquadFilter(); f.type = "bandpass"; f.frequency.value = 2400 + pitch * 300; f.Q.value = 0.8;
    var g = actx.createGain(); g.gain.value = 0.22;
    src.connect(f); f.connect(g); g.connect(actx.destination); src.start();
  } catch (e) { /* 瀏覽器不支援就靜音 */ }
}
$("#nd-snd").addEventListener("click", function (e) {
  soundOn = !soundOn; e.currentTarget.setAttribute("aria-pressed", soundOn ? "true" : "false");
  e.currentTarget.textContent = "發牌音效：" + (soundOn ? "開" : "關");
});

/* ── 牌堆 ── */
var state = { f: "all", dealt: 0, busy: false };
var table = $("#nd-table"), grid = $("#nd-grid"), deck = $("#nd-deck");
function pool() { return NEWS.map(function (n, i) { return { n: n, i: i }; }).filter(function (x) { return state.f === "all" || x.n.k === state.f; }); }
function paintDeck() {
  var total = pool().length, left = total - state.dealt;
  deck.innerHTML = Array.apply(null, { length: Math.max(1, Math.min(6, left)) }).map(function (_, i) { return coverHTML().replace('class="nd-cover"', 'class="nd-cover" style="--i:' + i + '"'); }).join("");
  deck.style.opacity = left > 0 ? 1 : 0.35;
  $("#nd-lead").textContent = "牌堆裡有 " + NEWS.length + " 則真實新聞與論文";
  $("#nd-count").textContent = left > 0 ? "牌堆還有 " + left + " 張" : "牌已經發完了";
  $("#nd-more").hidden = left <= 0;
  $("#nd-more").textContent = "再發 " + Math.min(HAND, Math.max(left, 0)) + " 張";
}
function setFilterUI() { [].forEach.call(root.querySelectorAll("[data-f]"), function (x) { x.setAttribute("aria-pressed", x.dataset.f === state.f ? "true" : "false"); }); }
function center(el) { var r = el.getBoundingClientRect(); return { x: r.left + r.width / 2, y: r.top + r.height / 2 }; }

/* ── 發牌時頁面跟著牌捲動（#60）──
   目標是「這一批新牌」的範圍：中心捲到頁首下方可視區的中心；比可視區高就把上緣對齊頁首下方；不超過頁面底部。
   捲動從第一張牌飛出時開始、最後一張落地時剛好到位（requestAnimationFrame＋緩動）。
   牌的飛行是用「牌堆與牌位在畫面上的差」算的，兩者都跟著頁面捲，所以差不隨垂直捲動改變；每張牌飛出時再量一次牌堆的位置，就不會被捲動誤差影響。
   使用者自己滾輪、觸控、按方向鍵等就立刻停止；減少動態效果時直接定位。 */
var scrollJob = null, SCROLL_KEYS = ["ArrowUp", "ArrowDown", "PageUp", "PageDown", "Home", "End", " "];
function headerBottom() { var h = document.querySelector("header.top"); return h ? Math.max(0, h.getBoundingClientRect().bottom) : 0; }
function rangeOf(els) {                                           // 一批元素在「文件座標」的上下緣
  var top = Infinity, bottom = -Infinity, y = window.pageYOffset;
  els.forEach(function (e) { var r = e.getBoundingClientRect(); top = Math.min(top, r.top + y); bottom = Math.max(bottom, r.bottom + y); });
  return { top: top, bottom: bottom };
}
function targetY(rg) {
  var hb = headerBottom(), vh = window.innerHeight, usable = vh - hb, maxY = Math.max(0, document.documentElement.scrollHeight - vh), y;
  if (rg.bottom - rg.top > usable) y = rg.top - hb - 12;          // 比可視區高：上緣對齊頁首下方（留一點空間給牌的漂浮）
  else y = (rg.top + rg.bottom) / 2 - (hb + usable / 2);
  return Math.min(Math.max(0, y), maxY);
}
function rowOf(grid_, slot) {                                     // 手機：一排左右滑動，橫向捲到這批第一張
  if (!slot || getComputedStyle(grid_).overflowX !== "auto" || grid_.scrollWidth <= grid_.clientWidth + 1) return null;
  var g = grid_.getBoundingClientRect(), s = slot.getBoundingClientRect();
  return { el: grid_, x: Math.max(0, Math.min(grid_.scrollWidth - grid_.clientWidth, grid_.scrollLeft + (s.left - g.left) - (g.width - s.width) / 2)) };
}
function stopScroll() { if (scrollJob) scrollJob.stop(); }
function autoScroll(toY, row, dur) {                                // 回傳 Promise：捲完或被打斷時 resolve
  stopScroll();
  if (REDUCE || dur <= 0) { window.scrollTo({ top: toY, behavior: "instant" }); if (row) row.el.scrollLeft = row.x; return Promise.resolve(); }
  return new Promise(function (done) {
    var y0 = window.pageYOffset, x0 = row ? row.el.scrollLeft : 0, t0 = performance.now(), lastY = y0, lastX = x0, snap = row ? row.el.style.scrollSnapType : "", over = false;
    if (row) row.el.style.scrollSnapType = "none";                // 捲動途中暫時關掉 scroll-snap，不然每一格都被吸回去
    function finish() { if (over) return; over = true; ["wheel", "touchstart", "keydown", "mousedown"].forEach(function (t) { window.removeEventListener(t, onUser, true); }); if (row) row.el.style.scrollSnapType = snap; scrollJob = null; done(); }
    function onUser(e) { if (e.type === "keydown" && SCROLL_KEYS.indexOf(e.key) < 0) return; if (e.type === "mousedown" && e.target !== document.documentElement) return; finish(); }
    ["wheel", "touchstart", "keydown", "mousedown"].forEach(function (t) { window.addEventListener(t, onUser, { capture: true, passive: true }); });
    scrollJob = { stop: finish };
    function step(now) {
      if (over) return;
      if (Math.abs(window.pageYOffset - lastY) > 3 || (row && Math.abs(row.el.scrollLeft - lastX) > 3)) return finish();   // 不是我們捲的（拖捲軸等）
      var k = Math.min(1, (now - t0) / dur), e = k < 0.5 ? 4 * k * k * k : 1 - Math.pow(-2 * k + 2, 3) / 2;
      window.scrollTo(0, y0 + (toY - y0) * e); lastY = window.pageYOffset;
      if (row) { row.el.scrollLeft = x0 + (row.x - x0) * e; lastX = row.el.scrollLeft; }
      if (k < 1) requestAnimationFrame(step); else finish();
    }
    requestAnimationFrame(step);
  });
}

async function deal(n) {
  if (state.busy) return; state.busy = true;
  var items = pool().slice(state.dealt, state.dealt + n);
  if (!items.length) { state.busy = false; return; }
  table.classList.add("dealt"); $("#nd-filters").hidden = false;
  await wait(REDUCE ? 0 : 520);                                   // 等牌堆縮到旁邊
  var first = state.dealt;
  var slots = items.map(function (x, j) {
    var el = document.createElement("div");
    el.className = "nd-slot pending";
    el.style.setProperty("--d", (-(first + j) * 0.73) % 6 + "s");
    el.style.setProperty("--rz", ((x.i * 37) % 5 - 2) * 0.6 + "deg");
    el.innerHTML = '<div class="nd-bob"><div class="nd-shell">' + coverHTML() + cardHTML(x.n, x.i) + "</div></div>";
    grid.appendChild(el); bindCard(el.querySelector(".nd-card")); return el;
  });
  state.dealt += items.length; paintDeck();
  grid.style.minHeight = "";
  var flight = (slots.length - 1) * 120 + 640;                    // 第一張飛出到最後一張落地
  autoScroll(targetY(rangeOf(slots)), rowOf(grid, slots[0]), REDUCE ? 0 : flight);
  await Promise.all(slots.map(async function (el, j) {
    if (!REDUCE) await wait(j * 120);
    var dc = center(deck), r = el.getBoundingClientRect(), dx = dc.x - (r.left + r.width / 2), dy = dc.y - (r.top + r.height / 2);
    el.classList.remove("pending");
    if (!REDUCE) {
      flick(j % 4);
      var spin = (j % 2 ? 1 : -1) * (8 + (j * 7) % 10);
      await el.animate([
        { transform: "translate(" + dx + "px," + dy + "px) rotate(" + spin * 2 + "deg) scale(.42)", offset: 0 },
        { transform: "translate(" + dx * 0.15 + "px," + (dy * 0.15 - 40) + "px) rotate(" + spin * 0.4 + "deg) scale(1.04)", offset: 0.75 },
        { transform: "none" }
      ], { duration: 640, easing: "cubic-bezier(.22,.8,.3,1)" }).finished;
      await wait(60 + j * 30);
    }
    el.classList.add("revealed"); flick(6);
    await wait(REDUCE ? 0 : 560);
    el.classList.add("floating");
  }));
  state.busy = false;
  var c = grid.querySelector(".nd-slot:not(.flown) .nd-card");     // 鍵盤使用者：發完後焦點移到第一張新牌（按鈕此時已收起）
  if (c) c.focus({ preventScroll: true });
  [].forEach.call(grid.querySelectorAll(".nd-slot"), function (s) { s.classList.add("flown"); });
}
async function collect() {
  if (state.busy) return; state.busy = true;
  var slots = [].slice.call(grid.querySelectorAll(".nd-slot"));
  await Promise.all(slots.reverse().map(async function (el, j) {
    if (REDUCE) return;
    await wait(j * 45);
    el.classList.remove("floating", "revealed");
    await wait(260);
    var dc = center(deck), r = el.getBoundingClientRect();
    flick(2);
    await el.animate([{ transform: "none" }, { transform: "translate(" + (dc.x - (r.left + r.width / 2)) + "px," + (dc.y - (r.top + r.height / 2)) + "px) rotate(-12deg) scale(.4)", opacity: 0.6 }],
      { duration: 420, easing: "cubic-bezier(.5,0,.75,0)", fill: "forwards" }).finished;
  }));
  grid.style.minHeight = grid.offsetHeight + "px";                // 清空後頁面不要突然變短（會把捲動位置往上拉）；下一次發牌或捲回牌堆後才放開
  grid.innerHTML = ""; state.dealt = 0; state.busy = false; paintDeck();
}
async function reset() {
  await collect();
  table.classList.remove("dealt"); $("#nd-filters").hidden = true; state.f = "all"; setFilterUI(); paintDeck();
  $("#nd-first").focus({ preventScroll: true });                   // 收牌後焦點回到「發牌」按鈕
  await wait(REDUCE ? 0 : 540);                                    // 等牌堆放大（轉場 0.5 秒）再量位置
  await autoScroll(targetY(rangeOf([$(".nd-deckzone")])), null, REDUCE ? 0 : 600);
  grid.style.minHeight = "";
}

$("#nd-first").addEventListener("click", function () { deal(HAND); });
$("#nd-more").addEventListener("click", function () { deal(HAND); });
$("#nd-collect").addEventListener("click", reset);
[].forEach.call(root.querySelectorAll("[data-f]"), function (b) {
  b.addEventListener("click", async function () {
    if (state.busy || b.dataset.f === state.f) return;
    await collect(); state.f = b.dataset.f; setFilterUI(); paintDeck(); deal(HAND);
  });
});
paintDeck();
})();
