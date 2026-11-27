/* ===== 背景：整個背景是一張很淡的大鍵盤。滑鼠滑過空白處，經過的鍵會亮起來，隨即淡掉 =====
   規則（issue #15、docs/design/README.md）：
   - 亮起的特效只在「有滑鼠的電腦、視窗寬度 > 760px、沒開減少動態效果」時觸發；
     手機寬度與 prefers-reduced-motion 不觸發（靜態的淡淡鍵盤背景照常畫出，沒有任何動作）。
   - 滑鼠在卡片、頁首、頁尾、皮可、遊戲區上時不亮；網站導覽進行中（html.tour-lock）也不亮。
   - 亮起前先量：那顆鍵的矩形只要和畫面上任何可見的內容（標題、段落、按鈕、卡片、表格、圖片、示範區、頁首、頁尾、
     皮可…）重疊就不亮，不會蓋住字。文字用「每一行的實際範圍」量，不是整個區塊，所以標題旁邊的空白還是會亮。
     量到的位置有快取（約 0.25 秒，捲動、縮放、換頁時立刻失效）。
   - 一開始捲動就立刻清掉所有亮著的鍵，捲動中（含捲動停下後 0.12 秒內）不觸發。
   - 只畫畫面，不讀、不存、不送出任何按鍵或滑鼠資料。 */
(function () {
  var mqRM = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)");
  var mqNarrow = window.matchMedia && window.matchMedia("(max-width:760px)");
  var mqPointer = window.matchMedia && window.matchMedia("(hover:hover) and (pointer:fine)");
  function enabled() { return !(mqRM && mqRM.matches) && !(mqNarrow && mqNarrow.matches) && !!(mqPointer && mqPointer.matches); }

  var cv = document.createElement("canvas"); cv.id = "key-fx"; cv.setAttribute("aria-hidden", "true");
  document.body.insertBefore(cv, document.body.firstChild);
  var ctx = cv.getContext("2d"), base = document.createElement("canvas"), bctx = base.getContext("2d");
  if (!ctx || !bctx) return;
  var W = 0, H = 0, DPR = 1, K = [], lit = [], running = false;
  var ROWS = [
    ["Esc", "1", "2", "3", "4", "5", "6", "7", "8", "9", "0", "-", "=", "⌫"],
    ["Tab", "Q", "W", "E", "R", "T", "Y", "U", "I", "O", "P", "[", "]", "\\"],
    ["Caps", "A", "S", "D", "F", "G", "H", "J", "K", "L", ";", "'", "Enter"],
    ["Shift", "Z", "X", "C", "V", "B", "N", "M", ",", ".", "/", "Shift"],
    ["Ctrl", "Fn", "Alt", "Space", "Alt", "Ctrl"]
  ];
  var WIDE = { "⌫": 2, "Tab": 1.5, "\\": 1.5, "Caps": 1.75, "Enter": 2.25, "Shift": 2.25, "Ctrl": 1.5, "Alt": 1.5, "Fn": 1.25, "Space": 6.5 };
  var COLORS = ["#0b7a60", "#c4432b", "#2f63c8", "#9a6200"];
  function rr(c, x, y, w, h, r) { c.beginPath(); c.moveTo(x + r, y); c.arcTo(x + w, y, x + w, y + h, r); c.arcTo(x + w, y + h, x, y + h, r); c.arcTo(x, y + h, x, y, r); c.arcTo(x, y, x + w, y, r); c.closePath(); }

  function layout() {
    DPR = Math.min(2, window.devicePixelRatio || 1); W = innerWidth; H = innerHeight;
    [cv, base].forEach(function (c) { c.width = W * DPR; c.height = H * DPR; }); cv.style.width = W + "px"; cv.style.height = H + "px";
    ctx.setTransform(DPR, 0, 0, DPR, 0, 0); bctx.setTransform(DPR, 0, 0, DPR, 0, 0);
    var U = Math.max(52, Math.min(74, W / 17)), G = 8; K = [];
    var row = 0, y = -U * 0.35;
    while (y < H + U) {
      var keys = ROWS[row % ROWS.length];
      /* 每一列從不同位置開始、往右重複，鋪滿整個寬度 */
      var x = -((row * 1.37) % 1) * U * 3 - U, i = 0;
      while (x < W + U) { var k = keys[i % keys.length], w = (WIDE[k] || 1) * U; K.push({ x: x, y: y, w: w, h: U, k: k }); x += w + G; i++; }
      y += U + G; row++;
    }
    bctx.clearRect(0, 0, W, H);
    /* 字級例外（#70）：背景鍵盤的鍵帽字（canvas，12／14／15／20px）是純裝飾，不是閱讀用文字，不套字級變數 */
    K.forEach(function (q) {
      rr(bctx, q.x, q.y, q.w, q.h, 10); bctx.fillStyle = "rgba(255,255,255,.16)"; bctx.fill();
      bctx.lineWidth = 1; bctx.strokeStyle = "rgba(196,67,43,.075)"; bctx.stroke();
      bctx.fillStyle = "rgba(196,67,43,.085)"; bctx.font = "600 " + (q.k.length > 1 ? 12 : 15) + "px ui-monospace,Consolas,monospace";
      bctx.textAlign = "left"; bctx.textBaseline = "top"; bctx.fillText(q.k, q.x + 10, q.y + 9);
    });
    draw(performance.now());
  }
  function draw(now) {
    ctx.clearRect(0, 0, W, H); ctx.drawImage(base, 0, 0, W, H);
    for (var i = lit.length - 1; i >= 0; i--) {
      var L = lit[i], k = (now - L.t0) / L.life; if (k >= 1) { lit.splice(i, 1); continue; }
      var q = L.q, a = k < 0.08 ? k / 0.08 : 1 - (k - 0.08) / 0.92, press = k < 0.15 ? k / 0.15 : 1, dy = (1 - Math.abs(1 - press * 2)) * 2;
      ctx.save(); ctx.globalAlpha = a;
      rr(ctx, q.x, q.y + dy, q.w, q.h, 10); ctx.fillStyle = L.c; ctx.globalAlpha = a * 0.16; ctx.fill();
      ctx.globalAlpha = a; ctx.lineWidth = 2; ctx.strokeStyle = L.c; ctx.stroke();
      ctx.fillStyle = L.c; ctx.font = "800 " + (q.k.length > 1 ? 14 : 20) + "px ui-monospace,Consolas,monospace"; ctx.textAlign = "center"; ctx.textBaseline = "middle";
      ctx.fillText(q.k, q.x + q.w / 2, q.y + q.h / 2 + dy); ctx.restore();
    }
    if (lit.length) requestAnimationFrame(draw); else running = false;
  }
  var rz = null;
  addEventListener("resize", function () { cancelAnimationFrame(rz); rz = requestAnimationFrame(layout); });
  layout();

  /* 只在「空白處」亮：卡片、頁首、頁尾、皮可、遊戲區上面不亮 */
  var BLANK_CLS = ["view", "wrap", "stack", "stack-lg", "hero", "grid2", "grid3", "grid4", "row", "rp-head", "ph-head"];
  var NOT_BLANK = ".v2-card,.cta,.hv2,.nd-table,.plan,.pico-dock,.pico-panel,.cs-scrim,.tr-root,#g-root,header,footer";
  function blank(t) {
    if (!t || t.nodeType !== 1) return false;
    if (t === document.body || t === document.documentElement || t.tagName === "MAIN") return true;
    if (t.tagName === "SECTION" && t.classList.contains("panel")) return true;
    var c = t.classList; if (!c) return false;
    for (var i = 0; i < BLANK_CLS.length; i++) if (c.contains(BLANK_CLS[i])) return !t.closest(NOT_BLANK);
    return false;
  }
  /* ── 內容矩形：亮起前用來避開字與卡片 ── */
  var TEXT_SEL = "h1,h2,h3,h4,p,li,label,summary,dt,dd,small,.pill,.notice,.lead";             // 量「每一行」的範圍
  var BOX_SEL = "button,.btn,input,textarea,select,table,img,svg,.v2-card,.nd-table,.cta,.hv2,.plan,.kpi,.rk,details,.sitebar,header,footer,.pico-dock,.pico-panel,#g-root";   // 量整個方塊
  var PAD = 4;           // 亮起的鍵有 2px 外框、按下時偏移 2px，所以檢查時多留 4px
  var cache = { t: 0, rects: [] };
  function measure() {
    var vw = document.documentElement.clientWidth, vh = innerHeight, out = [], i, j, r;
    function add(l, t2, rr, b) { if (rr - l >= 1 && b - t2 >= 1 && rr > 0 && b > 0 && l < vw && t2 < vh) out.push([l, t2, rr, b]); }
    var boxes = document.querySelectorAll(BOX_SEL);
    for (i = 0; i < boxes.length; i++) {
      if (boxes[i].id === "key-fx") continue;
      r = boxes[i].getBoundingClientRect(); add(r.left, r.top, r.right, r.bottom);
    }
    var texts = document.querySelectorAll(TEXT_SEL), range = document.createRange();
    for (i = 0; i < texts.length; i++) {
      var el = texts[i]; if (!el.offsetParent && getComputedStyle(el).position !== "fixed") continue;   // display:none
      range.selectNodeContents(el);
      var rs = range.getClientRects();
      for (j = 0; j < rs.length; j++) add(rs[j].left, rs[j].top, rs[j].right, rs[j].bottom);
    }
    return out;
  }
  function contentRects() {
    var now = performance.now();
    if (now - cache.t > 250) { cache.rects = measure(); cache.t = now; }
    return cache.rects;
  }
  function overlapsContent(q) {
    var L = q.x - PAD, T = q.y - PAD, R = q.x + q.w + PAD, B = q.y + q.h + PAD, rs = contentRects();
    for (var i = 0; i < rs.length; i++) { var c = rs[i]; if (L < c[2] && R > c[0] && T < c[3] && B > c[1]) return true; }
    return false;
  }

  /* ── 捲動：一開始捲就清掉所有亮著的鍵，捲動中不觸發 ── */
  var scrolling = false, scrollTm = null;
  function onScroll() {
    scrolling = true; cache.t = 0; last = null;
    if (lit.length) { lit.length = 0; draw(performance.now()); }
    clearTimeout(scrollTm); scrollTm = setTimeout(function () { scrolling = false; cache.t = 0; }, 120);
  }
  addEventListener("scroll", onScroll, { passive: true });
  addEventListener("wheel", onScroll, { passive: true });
  addEventListener("touchmove", onScroll, { passive: true });
  addEventListener("resize", function () { cache.t = 0; });
  addEventListener("hashchange", function () { cache.t = 0; lit.length = 0; last = null; draw(performance.now()); });

  var last = null;
  addEventListener("mousemove", function (e) {
    if (scrolling || !enabled() || document.documentElement.classList.contains("tour-lock") || !blank(e.target)) { last = null; return; }
    var x = e.clientX, y = e.clientY, q = null;
    for (var i = 0; i < K.length; i++) { var a = K[i]; if (x >= a.x && x <= a.x + a.w && y >= a.y && y <= a.y + a.h) { q = a; break; } }
    if (!q || q === last) return; last = q;
    if (overlapsContent(q)) return;      // 會蓋到字或卡片：這顆不亮
    lit.push({ q: q, t0: performance.now(), life: 620, c: COLORS[Math.floor(Math.random() * COLORS.length)] });
    if (lit.length > 40) lit.shift();
    if (!running) { running = true; requestAnimationFrame(draw); }
  }, { passive: true });
})();
