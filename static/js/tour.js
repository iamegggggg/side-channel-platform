/* ===== 網站導覽（docs/design/redesign-demo.html v22，issue #15）=====
   規則：
   - 只在首頁（沒有 hash 或 #home）自動播放，而且每次打開網站（新分頁、重開瀏覽器）播一次：
     「看過了」記在 sessionStorage 的 sca-tour-done，同一個分頁重新整理或換頁不重播；自動播放一開始就記，
     所以播到一半重新整理也不會重播。從其他連結（例如 /#defense）進來不播，也不記。網址加 ?tour 每次都播。
   - 導覽中鎖住捲動；選單步驟會直接跳到該頁；Esc 跳過、← → 換步。
   - 手機寬度也走偵測、防禦頁，只是偵測那一步的文案改成「上傳音訊或 CSV」（手機沒有一鍵錄製）。
   - 每一步的皮可表情照設計稿：wave 在第一步與最後一步，其餘依序 think、report、detect、question、upload、shield。
   - 說明卡不遮住右下角的皮可（最後一步框住皮可，說明卡放在它上方）；導覽中皮可的氣泡先藏起來。
   - prefers-reduced-motion：不捲動動畫、不轉場。
   - 只記一個「看過了」的旗標，不記錄任何使用者資料。
   對外：window.SCA_tour()（頁首按鈕與皮可「網站導覽」常見問題呼叫）。 */
(function () {
  var KEY = "sca-tour-done";   // 存在 sessionStorage：一個分頁（一次造訪）播一次
  function markSeen() { try { sessionStorage.setItem(KEY, "1"); } catch (e) { } }
  var RM = !!(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches);
  var $ = function (s) { return document.querySelector(s); };
  var IMG = function (n) { return "/static/img/pico/" + n + ".png"; };
  var isMobile = function () { return !!(window.matchMedia && window.matchMedia("(max-width:760px)").matches); };

  var STEPS = [
    { p: "wave", page: "home", t: "歡迎來到 SCA Monitor", d: "我是皮可！帶你逛一圈：這個網站會讓你親眼看到，打字聲和電腦的資源使用怎麼洩漏你在做什麼。", go: "開始導覽" },
    { p: "think", page: "home", sel: "#v-home .hero h1", t: "旁通道攻擊是什麼？", d: "攻擊者不用入侵你的電腦，只要錄下打字聲、觀察資源使用，就能猜出你打了什麼、在看哪類網站。" },
    { p: "report", page: "home", sel: ".hv2", t: "防禦前後，實測對照", d: "這是我們專題實測的數字：開啟防禦後，攻擊者能還原的內容明顯下降。" },
    { p: "detect", page: "home", sel: "#sig .sig-grid", live: true, t: "親手試試看", d: "這是模擬攻擊者看到的畫面（不會真的錄音）。現在就可以試：在鍵盤上打字，左邊會畫出每個按鍵的聲波；點右邊的網站按鈕，看攻擊者怎麼從資源曲線猜你在用什麼。" },
    { p: "question", page: "game", sel: "#g-root", t: "小測驗", d: "還不熟旁通道？先玩小測驗：找出辦公室的洩漏點、聽聲音猜按鍵，幾分鐘就能抓到概念。" },
    { p: "upload", page: "detect", sel: "#v-detect .v2-card", t: "偵測", d: "把打字錄音或資源紀錄丟進來，或用一鍵錄製，我會分析攻擊者能讀出多少。", dm: "上傳音訊或 CSV，我會分析攻擊者能讀出多少。一鍵錄製請在電腦上使用。" },
    { p: "shield", page: "defense", sel: "#v-defense .grid2", t: "防禦與檢測報告", d: "偵測完的分析報告和防禦都在這一頁：打開防禦 A（誘餌按鍵聲）和 B（資源掩護雜訊），看訊號被干擾，再測一次，下面的報告會比較前後。" },
    { p: "wave", page: "defense", sel: "#pico-launch", t: "有問題就問我", d: "我會一直待在右下角，點我就能看常見問題。祝你玩得開心！", go: "開始使用" }
  ];
  var ui = null, i = 0, steps = STEPS, tgt = null, nav = 0;

  function build() {
    var wrap = document.createElement("div"); wrap.className = "v2";   // 樣式與色彩變數都在 .v2 底下
    ui = document.createElement("div"); ui.className = "tr-root";
    ui.innerHTML =
      '<div class="tr-b"></div><div class="tr-b"></div><div class="tr-b"></div><div class="tr-b"></div><div class="tr-hole"></div><div class="tr-spot"></div>' +
      '<div class="tr-card" role="dialog" aria-modal="true" aria-labelledby="tr-t">' +
        '<div class="tr-top"><img src="" alt="" width="356" height="368"><div><b id="tr-t"></b><p id="tr-d"></p></div></div>' +
        '<div class="tr-foot"><span class="tr-dots" aria-hidden="true"></span><span class="tr-cnt" id="tr-cnt"></span>' +
          '<button type="button" class="tr-skip" id="tr-skip">跳過導覽</button>' +
          '<button type="button" class="btn mini" id="tr-prev">上一步</button>' +
          '<button type="button" class="btn primary mini" id="tr-next">下一步</button></div>' +
      '</div>';
    wrap.appendChild(ui); document.body.appendChild(wrap); ui._wrap = wrap;
    ui.querySelector("#tr-next").addEventListener("click", next);
    ui.querySelector("#tr-prev").addEventListener("click", prev);
    ui.querySelector("#tr-skip").addEventListener("click", end);
  }
  function place() {
    if (!ui) return;
    /* 版面寬度要用 clientWidth：導覽鎖捲動時 html 還保留捲軸位置，innerWidth 會多算那 15px，說明卡會貼到右邊緣 */
    var spot = ui.querySelector(".tr-spot"), card = ui.querySelector(".tr-card"), vw = document.documentElement.clientWidth, vh = innerHeight, pad = 10;
    var bl = ui.querySelectorAll(".tr-b"), hole = ui.querySelector(".tr-hole");
    function blk(t, l, w2, h2) { return "top:" + t + "px;left:" + l + "px;width:" + Math.max(0, w2) + "px;height:" + Math.max(0, h2) + "px"; }
    if (!tgt) {
      bl[0].style.cssText = blk(0, 0, vw, vh); bl[1].style.cssText = bl[2].style.cssText = bl[3].style.cssText = blk(0, 0, 0, 0); hole.style.cssText = blk(0, 0, 0, 0);
      spot.style.cssText = "top:" + (vh / 2) + "px;left:" + (vw / 2) + "px;width:0;height:0";
      card.classList.add("center"); card.style.top = ""; card.style.left = ""; return;
    }
    card.classList.remove("center");
    var r = tgt.getBoundingClientRect(), top = r.top - pad, left = r.left - pad, w = r.width + pad * 2, h = r.height + pad * 2;
    if (h > vh - 40) { h = vh - 40; }
    spot.style.cssText = "top:" + top + "px;left:" + left + "px;width:" + w + "px;height:" + h + "px";
    bl[0].style.cssText = blk(0, 0, vw, top); bl[1].style.cssText = blk(top + h, 0, vw, vh - top - h);
    bl[2].style.cssText = blk(top, 0, left, h); bl[3].style.cssText = blk(top, left + w, vw - left - w, h);
    hole.style.cssText = blk(top, left, w, h); hole.style.pointerEvents = (steps[i] && steps[i].live) ? "none" : "auto";
    var cw = card.offsetWidth, ch = card.offsetHeight, ct, cl;
    /* 說明卡放在目標下方；放不下放上方；都放不下才貼在底部（不蓋住皮可那一步會放在上方） */
    if (top + h + 16 + ch < vh) ct = top + h + 16; else if (top - 16 - ch > 0) ct = top - 16 - ch; else ct = Math.max(12, vh - ch - 12);
    cl = Math.min(Math.max(12, left + w / 2 - cw / 2), vw - cw - 12);
    card.style.top = ct + "px"; card.style.left = cl + "px";
  }
  function show() {
    var s = steps[i], my = ++nav;
    if (s.page && (location.hash || "#home") !== "#" + s.page) {
      location.hash = "#" + s.page; ui.classList.add("moving");
      setTimeout(function () { if (my === nav && ui) { ui.classList.remove("moving"); scrollTo(0, 0); show2(); } }, 380);
      return;
    }
    show2();
  }
  function show2() {
    if (!ui) return;
    var s = steps[i]; tgt = s.sel ? $(s.sel) : null;
    ui.querySelector(".tr-top img").src = IMG(s.p);
    ui.querySelector("#tr-t").textContent = s.t;
    ui.querySelector("#tr-d").textContent = (isMobile() && s.dm) ? s.dm : s.d;
    ui.querySelector("#tr-next").textContent = s.go || "下一步";
    ui.querySelector("#tr-prev").hidden = (i === 0);
    ui.querySelector("#tr-skip").hidden = (i === steps.length - 1);
    ui.querySelector(".tr-dots").innerHTML = steps.map(function (_, k) { return '<i class="' + (k === i ? "on" : "") + '"></i>'; }).join("");
    ui.querySelector("#tr-cnt").textContent = (i + 1) + " / " + steps.length;
    if (tgt) {
      var r = tgt.getBoundingClientRect();
      var fixed = getComputedStyle(tgt).position === "fixed" || !!tgt.closest(".pico-dock,header");
      if (!fixed) {
        var ch = ui.querySelector(".tr-card").offsetHeight || 240, room = innerHeight - 84;
        /* 盡量讓目標靠上，說明卡放得進目標下方，不蓋住內容 */
        var want = r.height + ch + 40 <= room ? scrollY + r.top - 84 : (r.height > room * 0.8 ? scrollY + r.top - 84 : scrollY + r.top - (innerHeight - r.height) / 2);
        if (Math.abs(want - scrollY) > 4) scrollTo({ top: Math.max(0, want), behavior: RM ? "auto" : "smooth" });
      }
      if (tgt.closest("nav.main")) tgt.scrollIntoView({ inline: "center", block: "nearest" });
    }
    place(); setTimeout(place, RM ? 0 : 420); setTimeout(place, RM ? 0 : 800);
    /* 「親手試試看」那一步要讓打字進到示範（示範不收按鈕上的按鍵），所以不把焦點放在按鈕上 */
    if (s.live) { if (document.activeElement && document.activeElement.blur) document.activeElement.blur(); }
    else ui.querySelector("#tr-next").focus({ preventScroll: true });
  }
  function next() { if (i < steps.length - 1) { i++; show(); } else end(); }
  function prev() { if (i > 0) { i--; show(); } }
  function end() {
    markSeen();
    nav++;   // 取消還在等的換頁
    document.documentElement.classList.remove("tour-lock");
    removeEventListener("wheel", block, { passive: false }); removeEventListener("touchmove", block, { passive: false });
    if ((location.hash || "#home") !== "#home") { location.hash = "#home"; }
    setTimeout(function () { scrollTo({ top: 0, behavior: RM ? "auto" : "smooth" }); }, 60);
    if (ui) { var u = ui; u.classList.add("out"); setTimeout(function () { u._wrap.remove(); }, RM ? 0 : 250); ui = null; }
    document.body.classList.remove("touring");
    removeEventListener("resize", place); removeEventListener("scroll", place, true); document.removeEventListener("keydown", keys, true);
  }
  function block(e) { if (ui && !(e.target.closest && e.target.closest(".tr-card"))) e.preventDefault(); }
  function keys(e) {
    if (!ui) return;
    var inCard = e.target.closest && e.target.closest(".tr-card");
    var live = steps[i] && steps[i].live;
    if (live && (e.key.length === 1 || e.key === "Backspace") && !inCard) return;   // 「親手試試看」：打字照常進到示範
    if ([" ", "PageDown", "PageUp", "Home", "End", "ArrowUp", "ArrowDown"].indexOf(e.key) >= 0 && !(e.target.closest && e.target.closest(".tr-card button"))) { e.preventDefault(); e.stopPropagation(); return; }
    if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); end(); }
    else if (e.key === "ArrowRight") { e.preventDefault(); e.stopPropagation(); next(); }
    else if (e.key === "ArrowLeft") { e.preventDefault(); e.stopPropagation(); prev(); }
    else if (e.key.length === 1 && e.target === document.body) { e.stopPropagation(); }
  }
  function start() {
    if (ui) return;
    var p = $("#pico-panel"); if (p && !p.classList.contains("hidden")) { var c = $("#pico-close"); if (c) c.click(); }
    if ((location.hash || "#home") !== "#home") location.hash = "#home";
    setTimeout(function () {
      if (ui) return;
      steps = STEPS; i = 0;
      document.documentElement.classList.add("tour-lock");
      addEventListener("wheel", block, { passive: false }); addEventListener("touchmove", block, { passive: false });
      build(); document.body.classList.add("touring"); show();
      addEventListener("resize", place); addEventListener("scroll", place, true); document.addEventListener("keydown", keys, true);
    }, 120);
  }
  window.SCA_tour = start;

  /* 頁首：「網站導覽」鈕（語言按鈕旁邊；手機寬度只留圖示） */
  var hw = document.querySelector("header.top .wrap"), tools = hw && hw.querySelector(".hd-tools");
  if (hw && !tools) { tools = document.createElement("div"); tools.className = "hd-tools"; hw.appendChild(tools); }
  if (tools) {
    var tb = document.createElement("button"); tb.type = "button"; tb.className = "lang-btn tour-btn"; tb.id = "tour-btn";
    tb.innerHTML = '<svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><path d="m15.5 8.5-2 5-5 2 2-5z"/></svg><span>網站導覽</span>';
    tb.setAttribute("aria-label", "網站導覽");
    tb.addEventListener("click", function () { start(); });
    tools.insertBefore(tb, tools.firstChild);
  }

  /* 只在首頁、每次打開網站播一次（sessionStorage）；其他連結不播、也不記；?tour 每次都播 */
  var seen = false; try { seen = sessionStorage.getItem(KEY) === "1"; } catch (e) { }
  var forced = /[?&]tour\b/.test(location.search);
  var atHome = function () { var h = location.hash; return !h || h === "#" || h === "#home"; };
  if ((forced || (!seen && atHome()))) {
    setTimeout(function () { if (!ui && (forced || atHome())) { if (!forced) markSeen(); start(); } }, RM ? 200 : 1600);
  }
})();
