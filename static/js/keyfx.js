/* ===== 背景：整個背景是一張很淡的大鍵盤。滑鼠滑過空白處，經過的鍵會亮起來，隨即淡掉 =====
   規則（issue #15、docs/design/README.md）：
   - 亮起的特效只在「有滑鼠的電腦、視窗寬度 > 760px、沒開減少動態效果」時觸發；
     手機寬度與 prefers-reduced-motion 不觸發（靜態的淡淡鍵盤背景照常畫出，沒有任何動作）。
   - 滑鼠在卡片、頁首、頁尾、皮可、遊戲區上時不亮；網站導覽進行中（html.tour-lock）也不亮。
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
  var NOT_BLANK = ".v2-card,.sig-band,.cta,.hv2,.paper,.plan,.pico-dock,.pico-panel,.cs-scrim,.tr-root,#g-root,header,footer";
  function blank(t) {
    if (!t || t.nodeType !== 1) return false;
    if (t === document.body || t === document.documentElement || t.tagName === "MAIN") return true;
    if (t.tagName === "SECTION" && t.classList.contains("panel")) return true;
    var c = t.classList; if (!c) return false;
    for (var i = 0; i < BLANK_CLS.length; i++) if (c.contains(BLANK_CLS[i])) return !t.closest(NOT_BLANK);
    return false;
  }
  var last = null;
  addEventListener("mousemove", function (e) {
    if (!enabled() || document.documentElement.classList.contains("tour-lock") || !blank(e.target)) { last = null; return; }
    var x = e.clientX, y = e.clientY, q = null;
    for (var i = 0; i < K.length; i++) { var a = K[i]; if (x >= a.x && x <= a.x + a.w && y >= a.y && y <= a.y + a.h) { q = a; break; } }
    if (!q || q === last) return; last = q;
    lit.push({ q: q, t0: performance.now(), life: 620, c: COLORS[Math.floor(Math.random() * COLORS.length)] });
    if (lit.length > 40) lit.shift();
    if (!running) { running = true; requestAnimationFrame(draw); }
  }, { passive: true });
})();
