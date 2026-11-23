// 防禦與檢測報告頁（改版第二階段）：防禦 A、B 開關、再次檢測、前後比較、風險總覽、報告 PDF、下載 SCA-Defense。
// 規則在 risk.js（風險等級、有效下降的定義），錄製與辨識在 engine.js；結果由偵測頁寫進 SCA.store。
// 原則：沒有偵測結果就顯示「請先偵測」；沒有正確答案不顯示任何百分比；只比較兩次都是真實結果的項目。
(function () {
  "use strict";
  const E = window.SCA.engine, R = window.SCA.risk, store = window.SCA.store;
  const $ = (id) => document.getElementById(id);
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  if (!$("v-defense")) return;

  const panel = $("panel-defense");
  const isActive = () => panel.classList.contains("active");
  const isMobile = () => window.matchMedia("(max-width: 760px)").matches;
  const REDUCE = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const IMG = (name) => `/static/img/pico/${name}.png`;
  const LV_CLASS = { high: "hi", mid: "mid", low: "lo" };

  // ───────── 說明原理（皮可泡泡）─────────
  const DEFENSE_INFO = {
    A: { title: "防禦 A · 打字聲遮蔽", explanation: "鍵盤聲學攻擊是靠每個按鍵獨特的敲擊聲來反推你打了什麼字。防禦 A 用全域鍵盤鉤子監聽按鍵（不記錄按了什麼鍵、不寫檔），每次按鍵就從 1007 個誘餌音池隨機挑幾個從喇叭播出，混入攻擊者錄到的音訊、讓他的 CNN 誤判。專題實測：字元還原率 92.46% → 64.60%，語句還原的 BLEU 分數 75.27 → 39.53（BLEU 是 0–100 的相似度分數，不是百分比）。作用在執行本網站的電腦上（本機執行時即你的電腦），記得開喇叭 🔊" },
    B: { title: "防禦 B · 資源掩護雜訊", explanation: "資源旁通道攻擊是觀察 CPU／記憶體／GPU／網速的使用模式，來指認你正在用哪個網站或 App。防禦 B 在背景製造隨機、非週期性的假負載（CPU、記憶體、網路），把真實使用模式蓋掉、拉平不同網站的特徵差異，讓分類模型準確率下降。觸發間隔都是隨機抽樣、沒有固定週期（避免被 FFT 頻譜分析濾掉）；強度可選 low／medium／high。作用在執行本網站的電腦上。" },
    C: { title: "防禦 C · 完整系統級防禦（桌面 App 版）", explanation: "瀏覽器裡的體驗版只保護得到網頁這一層。防禦 C 是完整版的桌面 App，能跨所有程式做全域防護：全系統的誘餌鍵盤聲＋FFT 帶通遮蔽、記憶體與網路掩護工作、以及 CPU 突波保護。因為要存取系統層級的資源，瀏覽器做不到，所以需要下載桌面版安裝 🔒" },
  };
  document.querySelectorAll("[data-explain]").forEach((btn) => btn.addEventListener("click", () => {
    const info = DEFENSE_INFO[btn.dataset.explain];
    if (info && window.__pico) window.__pico.explain(info.title, info.explanation);
  }));

  // ───────── 防禦 A、B：呼叫後端啟動／停止「真正的」防禦程式 ─────────
  const def = { A: false, B: false, intensity: "medium", volume: 1.2 };
  let volDragging = false;   // 正在拖動音量滑桿時，不要被後端回報的狀態蓋掉
  async function fetchStatus() {
    try {
      const d = await (await fetch("/api/defense/status")).json();
      if (!d || d.error) return null;
      def.A = !!(d.A && d.A.running);
      def.B = !!(d.B && d.B.running);
      if (d.B && d.B.intensity) def.intensity = d.B.intensity;
      if (d.A && typeof d.A.volume === "number" && !volDragging) def.volume = d.A.volume;
      return d;
    } catch (_) { return null; }
  }
  const volEl = $("a-vol"), volOut = $("a-vol-out");
  const fmtVol = (v) => v.toFixed(1) + " 倍";
  function paintVolume() {
    if (!volDragging) volEl.value = String(def.volume);
    volOut.textContent = fmtVol(def.volume);
  }
  function paintSwitches() {
    paintVolume();
    if (typeof renderStaticViz === "function" && REDUCE) renderStaticViz();
    $("sw-a").setAttribute("aria-checked", String(def.A));
    $("sw-b").setAttribute("aria-checked", String(def.B));
    if (def.B) $("b-lv").value = def.intensity;
    $("vz-a-cap").textContent = def.A
      ? "示意動畫：黑色是你的按鍵聲，紅色是誘餌按鍵聲，攻擊者分不出哪個才是真的"
      : "示意動畫：每個尖峰都是一次清楚的按鍵，攻擊者聽得出你打了什麼";
    $("vz-b-cap").textContent = def.B
      ? "示意動畫：紅色的掩護雜訊蓋掉了你的使用規律，攻擊者難以辨認網站類別"
      : "示意動畫：你的資源使用規律很明顯，攻擊者認得出網站類別";
  }
  async function toggle(id, enabled) {
    const sw = $("sw-" + id.toLowerCase()), st = $("df-st-" + id.toLowerCase());
    sw.disabled = true;
    st.className = "df-card-status";
    st.textContent = enabled ? "啟動中…" : "停止中…";
    const body = { enabled };
    if (id === "B") body.intensity = $("b-lv").value;
    if (id === "A" && enabled) body.volume = def.volume;   // 啟動時用滑桿目前的音量
    try {
      const res = await fetch(`/api/defense/${id}/toggle`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
      const data = await res.json();
      if (!res.ok || !data.success) throw new Error(data.error || `伺服器回應 ${res.status}`);
      def[id] = enabled;
      if (id === "B" && enabled) def.intensity = body.intensity;
      st.textContent = enabled ? "已啟用" : "已停止";
      st.classList.toggle("on", enabled);
    } catch (err) {
      st.textContent = "⚠️ " + err.message;       // 狀態不變，開關會還原成原本的樣子
      st.classList.add("err");
    } finally {
      sw.disabled = false;
      paintSwitches(); updatePolling(); renderResults();
    }
  }
  // ── 防禦 A 的誘餌音量：拖動時呼叫 API（只送 volume，不改啟停），防禦執行中即時生效 ──
  // 拖動中最多每 150 毫秒送一次，放開時再送最後的值；沒有在執行時也會送（後端記住，下次啟動沿用）。
  let volTimer = null, volSending = false, volPending = false;
  async function sendVolume() {
    if (volTimer) { clearTimeout(volTimer); volTimer = null; }
    if (volSending) { volPending = true; return; }
    volSending = true;
    const st = $("df-st-a");
    try {
      do {
        volPending = false;
        const sent = def.volume;
        try {
          const res = await fetch("/api/defense/A/toggle", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ volume: sent }) });
          const data = await res.json();
          if (!res.ok || !data.success) throw new Error(data.error || `伺服器回應 ${res.status}`);
          if (typeof data.volume === "number" && data.volume !== sent && !volPending) { def.volume = data.volume; paintVolume(); }   // 後端夾回範圍時以後端為準
          if (st.classList.contains("err")) { st.className = "df-card-status"; st.textContent = ""; }
        } catch (err) {
          st.className = "df-card-status err";
          st.textContent = "⚠️ 音量沒有套用：" + err.message;
          volPending = false;
          await fetchStatus(); paintVolume();   // 還原成後端真實的音量
        }
      } while (volPending);
    } finally { volSending = false; }
  }
  volEl.addEventListener("input", () => {
    volDragging = true;
    def.volume = Math.round(parseFloat(volEl.value) * 10) / 10;
    volOut.textContent = fmtVol(def.volume);
    if (!volTimer) volTimer = setTimeout(sendVolume, 150);
  });
  volEl.addEventListener("change", () => { volDragging = false; sendVolume(); });
  $("sw-a").addEventListener("click", () => toggle("A", !def.A));
  $("sw-b").addEventListener("click", () => toggle("B", !def.B));
  // 強度在「下次開啟防禦 B」時套用（與舊版行為一致）；正在執行時提醒一下
  $("b-lv").addEventListener("change", () => {
    if (def.B) { const st = $("df-st-b"); st.className = "df-card-status"; st.textContent = "強度會在下次開啟防禦 B 時套用。"; }
  });

  // 防禦 B 執行時，定時向後端拿真實的 CPU／記憶體使用率（只在這一頁、分頁可見時輪詢）
  let pollHandle = null;
  async function pollTick() {
    const d = await fetchStatus();
    if (!d) return;
    const meter = $("b-meter");
    if (def.B && d.B && d.B.detail) {
      const cpu = d.B.detail.cpu_percent, mem = d.B.detail.mem_percent;
      meter.hidden = false;
      meter.textContent = `背景填充中… CPU ${cpu ?? "?"}%　記憶體 ${mem ?? "?"}%（這台電腦的真實讀數）`;
    } else meter.hidden = !def.B;
    paintSwitches();
  }
  function updatePolling() {
    const need = def.B && isActive() && !document.hidden;
    if (need && !pollHandle) { pollTick(); pollHandle = setInterval(pollTick, 1500); }
    else if (!need && pollHandle) { clearInterval(pollHandle); pollHandle = null; }
    if (!def.B) $("b-meter").hidden = true;
  }

  // ───────── 示意動畫（不是真實錄音；標題與說明都寫了「示意」）─────────
  // SVG 的 viewBox 設成實際像素寬（1 個單位 = 1px），波形才不會被橫向壓扁；視窗大小改變或進到這一頁時重新量。
  const svgA = $("vz-a"), svgB = $("vz-b");
  const VZ = { W: 600, H: 130 };
  const clampY = (y) => Math.max(8, Math.min(VZ.H - 8, y));
  function sizeVz() {
    VZ.W = Math.max(240, Math.round(svgA.clientWidth) || 600);
    [svgA, svgB].forEach((s) => s.setAttribute("viewBox", `0 0 ${VZ.W} ${VZ.H}`));
    const base = svgA.querySelector(".vz-base");
    base.setAttribute("x2", VZ.W); base.setAttribute("y1", VZ.H / 2); base.setAttribute("y2", VZ.H / 2);
  }

  // ── 防禦 A：連續聲波（做法參考設計稿首頁「攻擊者錄到的你」的鍵盤波形）──
  // 每次按鍵＝一個 burst：按下時約 64px 的衰減震盪，間隔約 12px 後再一段較小的放開震盪。
  // 深色線＝你的按鍵聲；紅色線＝加上誘餌後攻擊者錄到的聲音，疊在深色線底下，只有誘餌加進來的地方才看得到紅色。
  const A = { you: [], decoy: [], scroll: 0, clock: 0, lastKey: -1e9, demo: null, nextDemo: 1.2,
    allEl: $("vz-a-all"), youEl: $("vz-a-you") };
  // burst 存「世界座標」worldX（= 當時的累積捲動量 + 螢幕 x），不是螢幕座標。
  // 為什麼：x 每 2px 取一點，但震盪的一個波只有 7–11px；如果 burst 每格移動非整數像素，
  // 取樣點每格落在波形的不同相位，形狀就會一直變（混疊，開頭振幅最大最明顯，看起來在抖）。
  // 取樣點固定在世界座標的格線上（每 2 單位一點），burst 相對取樣點的位置每格都一樣，畫面只有平移、沒有變形。
  const makeBurst = (worldX, big) => ({ worldX, a: (big ? 18 : 14) + Math.random() * 14, ph: Math.random() * 6.28, f: 0.55 + Math.random() * 0.30 });
  function burstY(list, w) {   // w：取樣點的世界座標
    let y = 0;
    for (const b of list) {
      const d = w - b.worldX;
      // 按下：約 64px 的衰減震盪；開頭用 (1 − e^(−d/3)) 淡入，避免 d=0 垂直跳躍
      if (d >= 0 && d < 64) y += b.a * Math.exp(-d / 13) * Math.sin(d * b.f + b.ph) * (1 - Math.exp(-d / 3));
      // 間隔約 12px 後，一段較小的放開震盪，同樣淡入，避免 d=76 垂直跳躍
      else if (d >= 76 && d < 120) { const e = d - 76; y += b.a * 0.45 * Math.exp(-e / 9) * Math.sin(e * b.f * 1.25 + b.ph) * (1 - Math.exp(-e / 3)); }
    }
    return y;
  }
  function pressKey() {
    const edge = A.scroll + VZ.W + 4;   // 從畫面右邊緣外進場
    A.you.push(makeBurst(edge, false));
    if (def.A) {   // 開了防禦 A：每次按鍵另外加 1～2 個紅色誘餌，位置稍微錯開
      const n = 1 + Math.floor(Math.random() * 2);
      for (let i = 0; i < n; i++) A.decoy.push(makeBurst(edge + 14 + Math.random() * 80, true));
    }
  }
  // 沒有按鍵時，中線是一條靜止的平線（沒有背景雜訊，也不逐格重新亂數）；波形只來自 burst 的震盪
  function drawA() {
    const mid = VZ.H / 2, you = [], all = [];
    const base = A.scroll - (A.scroll % 2);   // 世界座標格線的起點（偶數，精確）
    for (let k = 0; ; k++) {
      const w = base + 2 * k, x = w - A.scroll;   // x = 2k − (scroll % 2)：整條線隨捲動量平滑平移
      if (x > VZ.W + 2) break;
      const yy = mid + burstY(A.you, w);
      you.push(x.toFixed(2) + "," + clampY(yy).toFixed(1));
      all.push(x.toFixed(2) + "," + clampY(yy + burstY(A.decoy, w)).toFixed(1));
    }
    A.youEl.setAttribute("points", you.join(" "));
    A.allEl.setAttribute("points", A.decoy.length ? all.join(" ") : "");
  }
  function stepA(dt) {
    A.clock += dt;
    A.scroll += 110 * dt;   // 累積捲動量（世界座標一律不動，只有捲動量在增加）
    for (const list of [A.you, A.decoy]) for (let i = list.length - 1; i >= 0; i--) { if (list[i].worldX - A.scroll < -130) list.splice(i, 1); }
    // 沒有人打字時，偶爾自動產生一小段示範按鍵，畫面不要空著
    if (!A.demo && A.clock - A.lastKey > 2.5 && A.clock >= A.nextDemo) A.demo = { left: 3 + Math.floor(Math.random() * 4), wait: 0 };
    if (A.demo) {
      A.demo.wait -= dt;
      if (A.demo.wait <= 0) {
        pressKey(); A.demo.left--; A.demo.wait = 0.32 + Math.random() * 0.25;
        if (A.demo.left <= 0) { A.demo = null; A.nextDemo = A.clock + 3 + Math.random() * 2.5; }
      }
    }
  }
  $("a-test").addEventListener("keydown", (e) => {
    if (e.repeat || e.metaKey || e.ctrlKey || e.altKey || (e.key.length > 1 && e.key !== "Backspace")) return;
    A.lastKey = A.clock; A.demo = null; A.nextDemo = A.clock + 4;
    pressKey();
  });

  // ── 防禦 B：資源使用曲線 ──
  // 固定每 0.15 秒取樣一次（用累積的 dt 判斷，不是每個畫面格都取樣），80 點的視窗約 12 秒；
  // 深色線是週期明顯的規律；紅色掩護雜訊用平滑的隨機漫步（前一點加隨機變化再乘 0.7 衰減，偶爾大跳）。
  const SAMPLE_S = 0.15, B_POINTS = 80;
  const B = { t: 0, acc: 0, n: 0, real: [], noise: [], realEl: $("vz-b-real"), noiseEl: $("vz-b-noise") };
  function sampleB() {
    B.t += 1;
    const mid = VZ.H / 2;
    B.real.push(mid + 26 * Math.sin(B.t / 5) + 10 * Math.sin(B.t / 1.9));
    if (def.B) {
      B.n = (B.n + (Math.random() - 0.5) * 28) * 0.7;
      if (Math.random() < 0.07) B.n += (Math.random() - 0.5) * 90;   // 偶爾大跳
      B.noise.push(mid + B.n);
    } else { B.n = 0; B.noise.push(null); }   // 還沒開 B 的時候沒有雜訊，不畫（不要留一條紅色基準線）
    if (B.real.length > B_POINTS) { B.real.shift(); B.noise.shift(); }
  }
  function drawB() {
    const pts = (arr) => arr.map((y, i) => (i * VZ.W / (B_POINTS - 1)).toFixed(1) + "," + clampY(y).toFixed(1)).join(" ");
    B.realEl.setAttribute("points", pts(B.real));
    // 只畫「開了 B 之後」連續的那一段，從右邊長出來
    let i0 = B.noise.length;
    while (i0 > 0 && B.noise[i0 - 1] !== null) i0--;
    const tail = B.noise.slice(i0);
    B.noiseEl.setAttribute("points", def.B && tail.length > 1
      ? tail.map((y, i) => ((i0 + i) * VZ.W / (B_POINTS - 1)).toFixed(1) + "," + clampY(y).toFixed(1)).join(" ") : "");
  }
  for (let i = 0; i < B_POINTS; i++) sampleB();   // 一開始就有一整段曲線

  // ── 動畫迴圈：只在這一頁、分頁可見時跑 ──
  let last = performance.now();
  function frame(now) {
    const dt = Math.min(0.1, (now - last) / 1000); last = now;
    if (isActive() && !document.hidden) {
      stepA(dt); drawA();
      B.acc += dt;
      while (B.acc >= SAMPLE_S) { B.acc -= SAMPLE_S; sampleB(); }
      drawB();
    }
    requestAnimationFrame(frame);
  }
  // 減少動態效果：畫一張靜態的波形（開關 A、B 時重畫），不跑動畫
  function renderStaticViz() {
    A.scroll = 0;
    A.you = [makeBurst(70, false), makeBurst(190, false), makeBurst(300, false), makeBurst(420, false)].map((b, i) => ({ ...b, a: 20 + i * 2, ph: i * 1.7, f: 0.6 + i * 0.07 }));
    A.decoy = def.A ? A.you.map((b, i) => ({ ...b, worldX: b.worldX + 30 + i * 9, a: 14, ph: b.ph + 2.1 })) : [];
    drawA();
    B.noise = B.noise.map((_, i) => (def.B ? VZ.H / 2 + 24 * Math.sin(i * 2.3) * Math.cos(i * 0.9) : null));
    drawB();
  }
  window.addEventListener("resize", () => { sizeVz(); if (REDUCE) renderStaticViz(); });
  sizeVz();
  if (REDUCE) renderStaticViz(); else requestAnimationFrame(frame);

  // ───────── 結果畫面 ─────────
  let view = "after";   // 有再次檢測結果時，辨識結果區預設顯示防禦後
  const defLabel = (d) => d ? `防禦 A ${d.A ? "開" : "關"}・防禦 B ${d.B ? "開" : "關"}` : "未開啟防禦";
  const STATUS_TEXT = { down: "有效下降", same: "差異不大", up: "升高", na: "無法比較" };
  const diffHtml = (pred, ref) => window.SCA.detect ? window.SCA.detect.diffHtml(pred, ref) : esc(pred);

  function analyses(st) {
    const out = { b: { A: R.assessKeystroke(st.before && st.before.ks), W: R.assessWebsite(st.before && st.before.wb, st.actualSite) }, a: null, cK: null, cW: null };
    if (st.after) {
      out.a = { A: R.assessKeystroke(st.after.ks), W: R.assessWebsite(st.after.wb, st.actualSiteAfter) };
      out.cK = R.compareKeystroke(out.b.A, out.a.A);
      out.cW = R.compareWebsite(out.b.W, out.a.W);
    }
    return out;
  }
  function verdictOf(cK, cW) {
    const s = [cK && cK.status, cW && cW.status].filter(Boolean);
    if (s.includes("down")) return "down";
    if (s.includes("up")) return "up";
    if (s.includes("same")) return "same";
    return "na";
  }
  const noAnswerReason = (a) => a.kind === "nogt" ? "這次沒有正確答案（沒有按鍵事件），算不出字元正確率"
    : a.kind === "few" ? `這次按鍵只有 ${a.total} 下（至少 ${R.MIN_KEYS} 下才計算正確率）`
    : "這次沒有打字聲資料";

  function m1Html(res, a) {
    if (!res.ks) return '<div class="dt-empty">這次沒有打字聲資料。</div>';
    const ks = res.ks, gt = a.kind === "gt" || a.kind === "few";
    let anyWrong = false;
    const cell = (text) => {
      const html = a.kind === "gt" ? diffHtml(text, a.groundTruth) : esc(text || "(空)");
      if (html.indexOf('class="err"') >= 0) anyWrong = true;
      return html;
    };
    let h = '<div class="rp-rows">';
    if (gt) h += `<div class="rp-row"><span class="k">你實際打的</span><span class="v">${esc(a.groundTruth)}</span></div>`;
    h += `<div class="rp-row"><span class="k">CNN 聽出的字元</span><span class="v">${cell(ks.raw_prediction)}</span></div>`;
    h += `<div class="rp-row"><span class="k">模糊字典修正</span><span class="v">${cell(ks.after_module2)}</span></div>`;
    h += `<div class="rp-row final"><span class="k">LLM 語意還原</span><span class="v">${cell(ks.corrected)}</span></div></div>`;
    h += `<div class="meta"><span>偵測到 <b>${esc(a.total)}</b> 下按鍵</span>`;
    if (a.kind === "gt") h += `<span>字元正確率 <b>${esc(R.fmtPct(a.accuracy))}</b>（對照實際輸入）</span>`;
    if (anyWrong) h += '<span class="err-legend">紅字＝猜錯的字元</span>';
    h += "</div>";
    if (a.kind === "nogt" || a.kind === "few") h += `<p class="muted" style="font-size:13.5px">${esc(noAnswerReason(a))}，所以只顯示還原出的句子，不顯示正確率。</p>`;
    if (ks.warning) h += `<p class="muted" style="font-size:13.5px">⚠ ${esc(ks.warning)}</p>`;
    return h;
  }
  // 網站類別名稱：中文版「聊天 Chat」，英文版只寫英文（避免 Chat Chat）
  const siteName = (s) => (window.SCA_LANG === "en" ? esc(s.key) : esc(s.zh) + ' <span class="muted">' + esc(s.key) + "</span>");
  function m2Html(res, w, which) {
    if (!res.wb || !w) return '<div class="dt-empty">這次沒有系統資源資料。</div>';
    let h = "";
    h += `<div class="v2-verdict"><span class="muted">判斷結果</span><b>${esc(w.labelZh)}</b>` +
      (w.actual ? "" : `<span class="v2-mono muted">模型信心 ${esc(R.fmtPct(w.modelConfidence))}（不是正確率）</span>`) + "</div>";
    if (w.actual) {
      h += `<p class="wb-judge ${w.hit ? "hit" : "miss"}">你選的實際類別是「<b>${esc(w.actualZh)}</b>」：<b>${w.hit ? "猜中" : "猜錯"}</b>。` +
        `模型對「${esc(w.actualZh)}」的信心是 <b>${esc(R.fmtPct(w.actualConfidence))}</b>（模型信心，不是正確率）。</p>`;
    }
    h += "<div>" + w.scores.map((s) =>
      `<div class="sitebar"><div class="lab"><span>${siteName(s)}` +
      (w.actual === s.key ? ' <span class="pill lo" style="font-size:11.5px;padding:1px 8px">你選的</span>' : "") +
      `</span><span class="v2-mono">${esc(R.fmtPct(s.score))}</span></div><div class="bar ${w.actual === s.key ? "t" : "s"}"><i style="width:${(s.score * 100).toFixed(1)}%"></i></div></div>`).join("") + "</div>";
    const cur = which === "after" ? store.get().actualSiteAfter : store.get().actualSite;
    h += '<div class="site-ask"><span class="lab">你剛剛主要在用哪類網站？<span class="muted">（選填）</span></span><div class="site-chips" role="group">' +
      R.SITES.concat([{ key: "skip", zh: "不想回答" }]).map((s) =>
        `<button type="button" class="site-chip" data-which="${which}" data-site="${s.key}" aria-pressed="${s.key === cur}">${esc(s.zh)}</button>`).join("") + "</div></div>";
    h += '<p class="muted" style="font-size:13px">各類別的百分比是模型輸出的分數（模型信心），不是正確率。</p>';
    return h;
  }

  function overallPico(level, verdict, hasAfter) {
    if (hasAfter) return verdict === "down" ? "shield" : verdict === "na" ? "report" : "warn";
    return level === "unknown" ? "report" : level === "low" ? "shield" : "warn";
  }
  function bannerMsg(an, shown, hasAfter, verdict) {
    if (hasAfter) {
      const parts = [];
      if (an.cK.status !== "na") parts.push(`字元正確率 <b>${esc(R.fmtPct(an.cK.before))} → ${esc(R.fmtPct(an.cK.after))}</b>（${STATUS_TEXT[an.cK.status]}）`);
      if (an.cW.status !== "na") parts.push(`實際類別信心 <b>${esc(R.fmtPct(an.cW.beforeConfidence))} → ${esc(R.fmtPct(an.cW.afterConfidence))}</b>${an.cW.beforeHit !== an.cW.afterHit ? `（${an.cW.beforeHit ? "猜中" : "猜錯"}→${an.cW.afterHit ? "猜中" : "猜錯"}）` : ""}（${STATUS_TEXT[an.cW.status]}）`);
      const label = defLabel(store.get().after.defense);
      if (!parts.length) return `用「${esc(label)}」重測了，但<b>沒辦法比較</b>：${esc(an.cK.reason)}${an.cW.reason ? "　" + esc(an.cW.reason) : ""}`;
      const tail = { down: "防禦有效下降。", same: "差異不大。", up: "數字反而升高了，防禦設定可能沒有生效或太弱。", na: "" }[verdict];
      return `用「${esc(label)}」重測後：${parts.join("，")}。${tail}` + (an.cK.status === "na" ? `　（鍵盤部分${esc(an.cK.reason)}）` : "");
    }
    const A = shown.A, lvText = R.LEVEL_TEXT[R.overallLevel(A)];
    if (A.kind === "gt") return `你的風險等級是「<b>${lvText}</b>」：打字內容被還原了 <b>${esc(R.fmtPct(A.accuracy))}</b>。要不要打開上面的防禦 A、B，再按「再次檢測」比較看看？`;
    return `目前算不出風險等級：${esc(noAnswerReason(A))}。要比較防禦前後，建議用一鍵錄製，這樣兩次都有正確答案。`;
  }
  function tilesHtml(shown, an, showingAfter) {
    const A = shown.A, W = shown.W, level = R.overallLevel(A);
    const was = (txt) => (showingAfter ? `<span class="rk-was">${txt}</span>` : "");
    // 鍵盤
    let t1;
    if (A.kind === "gt") {
      t1 = `<div class="rk"><div class="rk-h"><span>鍵盤聲洩漏</span><span class="pill ${LV_CLASS[level]}">${R.LEVEL_TEXT[level]}</span></div>` +
        `<p class="rk-t">打字內容被還原 <b>${esc(R.fmtPct(A.accuracy))}</b>（字元正確率，對照你實際打的）。</p>` +
        was(an.cK && an.cK.status !== "na" ? `未防禦時 ${esc(R.fmtPct(an.cK.before))}・${STATUS_TEXT[an.cK.status]}` : "") + "</div>";
    } else {
      t1 = `<div class="rk"><div class="rk-h"><span>鍵盤聲洩漏</span><span class="pill">${A.kind === "none" ? "無資料" : "無法評估"}</span></div>` +
        `<p class="rk-t">${A.kind === "none" ? "這次沒有打字聲資料。" : esc(noAnswerReason(A)) + "，只顯示還原出的句子。"}</p></div>`;
    }
    // 網站（不單獨分級）
    let t2;
    if (!W) t2 = '<div class="rk"><div class="rk-h"><span>使用行為洩漏</span><span class="pill">無資料</span></div><p class="rk-t">這次沒有系統資源資料。</p></div>';
    else {
      const body = W.actual
        ? `判斷你正在用<b>「${esc(W.labelZh)}」</b>；你選的是「${esc(W.actualZh)}」：<b>${W.hit ? "猜中" : "猜錯"}</b>，實際類別信心 <b>${esc(R.fmtPct(W.actualConfidence))}</b>。`
        : `判斷你正在用<b>「${esc(W.labelZh)}」</b>（模型信心 <b>${esc(R.fmtPct(W.modelConfidence))}</b>，不是正確率）。`;
      let wasTxt = "";
      if (showingAfter && an.cW && an.cW.status !== "na") wasTxt = `未防禦時：${an.cW.beforeHit ? "猜中" : "猜錯"}、實際類別信心 ${esc(R.fmtPct(an.cW.beforeConfidence))}・${STATUS_TEXT[an.cW.status]}`;
      t2 = `<div class="rk"><div class="rk-h"><span>使用行為洩漏</span><span class="pill">不單獨分級</span></div><p class="rk-t">${body}</p>${was(wasTxt)}</div>`;
    }
    const pico = overallPico(level, showingAfter ? verdictOf(an.cK, an.cW) : null, showingAfter);
    const lv = level === "unknown" ? "na" : LV_CLASS[level];
    const big = level === "unknown" ? "無法評估" : R.LEVEL_TEXT[level];
    const t3 = `<div class="rk lvl ${lv}"><img class="rk-pico" src="${IMG(pico)}" alt=""><span style="font-weight:700">整體風險等級</span><span class="big">${big}</span>` +
      (level === "unknown" ? '<p class="rk-note">沒有正確答案時算不出風險等級；網站辨識不單獨分級。</p>'
        : `<p class="rk-note">等級門檻（示範門檻）：字元正確率 ≥ ${R.THRESHOLDS.high * 100}% 為高、${R.THRESHOLDS.mid * 100}–${R.THRESHOLDS.high * 100}% 為中、< ${R.THRESHOLDS.mid * 100}% 為低。</p>`) + "</div>";
    return `<div class="rk-grid">${t3}${t1}${t2}</div>`;
  }
  function cmpTable(an, st) {
    const rows = [];
    if (an.cK && an.cK.status !== "na") {
      rows.push(`<tr><td>鍵盤聲：字元正確率</td><td class="n">${esc(R.fmtPct(an.cK.before))}</td><td class="n ${an.cK.status === "down" ? "down" : an.cK.status === "up" ? "up" : ""}">${esc(R.fmtPct(an.cK.after))}</td></tr>`);
      rows.push(`<tr><td>整體風險等級</td><td class="n">${R.LEVEL_TEXT[an.cK.beforeLevel]}</td><td class="n ${an.cK.status === "down" ? "down" : an.cK.status === "up" ? "up" : ""}">${R.LEVEL_TEXT[an.cK.afterLevel]}</td></tr>`);
    }
    if (an.cW && an.cW.status !== "na") {
      rows.push(`<tr><td>使用行為：猜中／猜錯</td><td class="n">${an.cW.beforeHit ? "猜中" : "猜錯"}</td><td class="n ${an.cW.status === "down" ? "down" : an.cW.status === "up" ? "up" : ""}">${an.cW.afterHit ? "猜中" : "猜錯"}</td></tr>`);
      rows.push(`<tr><td>使用行為：實際類別的信心（模型信心）</td><td class="n">${esc(R.fmtPct(an.cW.beforeConfidence))}</td><td class="n ${an.cW.status === "down" ? "down" : an.cW.status === "up" ? "up" : ""}">${esc(R.fmtPct(an.cW.afterConfidence))}</td></tr>`);
    }
    if (!rows.length) return "";
    return `<div class="v2-card stack"><h2 style="font-size:20px">防禦前後比較</h2><table class="cmp"><thead><tr><th>項目</th><th>未防禦（第一次）</th><th>防禦後（${esc(defLabel(st.after.defense))}）</th></tr></thead><tbody>${rows.join("")}</tbody></table>` +
      `<p class="muted" style="font-size:14px">有效下降的定義：字元正確率下降 ≥ ${R.ACC_DELTA * 100} 個百分點或等級下降一級；網站是猜中變猜錯，或實際類別信心下降 ≥ ${R.SITE_DELTA * 100} 個百分點。其餘算「差異不大」。專題實測（多次測試結果）：字元還原 92.46% → 64.60%（防禦 A）；網站辨識 97.93% → 44.23%（防禦 B）。</p></div>`;
  }

  function renderResults() {
    const st = store.get(), root = $("df-res");
    const hasBefore = !!(st.before && (st.before.ks || st.before.wb));
    const src = $("df-src");
    if (!hasBefore) {
      src.textContent = "還沒有檢測資料。";
      root.innerHTML = `<div class="df-banner"><img src="${IMG("report")}" alt="" width="395" height="367"><div class="stack" style="gap:12px"><p class="msg"><b>請先偵測</b>：還沒有偵測結果。先到偵測頁上傳資料或一鍵錄製，這裡才會顯示攻擊者讀出多少，並讓你比較開啟防禦前後的差異。</p><div class="row"><a class="btn primary" href="#detect">去偵測 →</a></div></div></div>`;
      $("df-run").disabled = true;
      $("df-pdf").disabled = true;
      return;
    }
    const b = st.before;
    src.textContent = "檢測資料：" + (b.source === "record" ? `上次一鍵錄製的內容（${b.minutes || "?"} 分鐘）` : "上次上傳的檔案") + "。";
    $("df-run").disabled = rec.active || rec.starting || rec.busy;
    $("df-pdf").disabled = false;
    const an = analyses(st);
    const hasAfter = !!st.after;
    if (!hasAfter) view = "before";
    const showingAfter = hasAfter && view === "after";
    const shown = showingAfter ? an.a : an.b;
    const res = showingAfter ? st.after : st.before;
    const which = showingAfter ? "after" : "before";
    const verdict = hasAfter ? verdictOf(an.cK, an.cW) : null;
    const dirty = hasAfter && (st.after.defense.A !== def.A || st.after.defense.B !== def.B);
    const level = R.overallLevel(shown.A);
    const pico = overallPico(level, verdict, hasAfter);

    let h = `<div class="df-now" id="df-now"><h2>辨識結果</h2><span class="pill ${showingAfter ? "lo" : ""}">目前顯示：${esc(showingAfter ? "防禦後（" + defLabel(st.after.defense) + "）" : "未開啟防禦（第一次）")} 的結果</span>`;
    if (hasAfter) h += `<span class="site-chips" role="group" aria-label="切換顯示"><button type="button" class="site-chip" data-view="before" aria-pressed="${!showingAfter}">看第一次</button><button type="button" class="site-chip" data-view="after" aria-pressed="${showingAfter}">看防禦後</button></span>`;
    if (dirty) h += '<span class="notice">防禦設定已變更，請再次檢測</span>';
    h += "</div>";
    h += `<div class="grid2"><div class="v2-card stack mod m1"><h2 style="font-size:20px">模組一・鍵盤聲學辨識</h2><p class="muted" style="font-size:14px">CNN 逐鍵辨識 → 模糊字典修正 → 語言模型（LLM）語意還原</p>${m1Html(res, shown.A)}</div>` +
      `<div class="v2-card stack mod m2"><h2 style="font-size:20px">模組二・資源旁通道辨識</h2><p class="muted" style="font-size:14px">判斷你目前在使用哪一類網站</p>${m2Html(res, shown.W, which)}</div></div>`;
    h += `<div class="v2-card stack mod m3"><h2 style="font-size:20px">風險總覽</h2>${tilesHtml(shown, an, showingAfter)}</div>`;
    h += `<div class="df-banner"><img src="${IMG(pico)}" alt="" width="352" height="370"><p class="msg">${bannerMsg(an, shown, hasAfter, verdict)}</p></div>`;
    if (hasAfter) h += cmpTable(an, st);
    root.innerHTML = h;
  }

  // 在結果區選實際類別、切換顯示（事件委派，因為結果區每次都重畫）
  $("df-res").addEventListener("click", (e) => {
    const chip = e.target.closest(".site-chip");
    if (!chip) return;
    if (chip.dataset.view) { view = chip.dataset.view; renderResults(); return; }
    const st = store.get(), key = chip.dataset.which === "after" ? "actualSiteAfter" : "actualSite";
    store.set({ [key]: st[key] === chip.dataset.site ? null : chip.dataset.site });
  });

  // ───────── 再次檢測（防禦後重新錄製）─────────
  const rec = { active: false, starting: false, busy: false, session: null, start: 0, durationSec: 60, timer: null, auto: null, defense: null };
  const setStatus = (text, cls) => { $("df-status").textContent = text || ""; $("df-status").className = "dt-status" + (cls ? " " + cls : ""); };
  const fmtTimer = (sec) => String(Math.floor(sec / 60)).padStart(2, "0") + ":" + String(Math.floor(sec % 60)).padStart(2, "0");
  function resetRunUi() {
    $("df-run").classList.remove("busy");
    $("df-run-lbl").textContent = "用目前的防禦設定再次檢測";
    $("df-live").hidden = true; $("df-timer").textContent = ""; $("df-pg").style.width = "0%";
    $("df-think").hidden = true;
  }
  async function startRetest() {
    if (rec.starting || rec.active || rec.busy || isMobile()) return;
    const before = store.get().before;
    if (!before) { setStatus("請先偵測：到偵測頁做第一次檢測，才有東西可以比較。", "warn"); return; }
    if (!(await window.SCA.consent.request())) return;
    rec.starting = true;
    $("df-run").disabled = true;
    $("df-run-lbl").textContent = "啟動中…";
    setStatus("正在啟動錄製…", "busy");
    await fetchStatus(); paintSwitches();
    rec.defense = { A: def.A, B: def.B, intensity: def.intensity };
    const minutes = Math.min(Math.max(before.minutes || 1, 1), 15);   // 沿用第一次的長度（網站模型至少要 60 筆資料）
    rec.durationSec = minutes * 60;
    const s = await E.startRecording(minutes);
    if (!s.micOk && !s.resOk) {
      setStatus("麥克風與系統資源都啟動失敗：" + [s.errors.ks, s.errors.wb].filter(Boolean).join("；"), "warn");
      rec.starting = false; resetRunUi(); renderResults();
      return;
    }
    rec.session = s.session; rec.starting = false; rec.active = true; rec.start = Date.now();
    $("df-run").disabled = false;
    $("df-run").classList.add("busy");
    $("df-run-lbl").textContent = "停止並辨識";
    $("df-live").hidden = false; $("df-type").value = ""; $("df-type").focus();
    const warn = [];
    if (!s.micOk) warn.push("麥克風啟動失敗：" + s.errors.ks);
    if (!s.resOk) warn.push("系統資源啟動失敗：" + s.errors.wb);
    setStatus(`錄製中（目前${def.A || def.B ? defLabel(rec.defense) : "沒有開啟任何防禦，重測結果會和第一次差不多"}）` + (warn.length ? "。注意：" + warn.join("；") : "…"), warn.length ? "warn" : "busy");
    rec.timer = setInterval(() => {
      const raw = (Date.now() - rec.start) / 1000, el = Math.min(raw, rec.durationSec);
      $("df-timer").textContent = fmtTimer(el) + " / " + fmtTimer(rec.durationSec);
      $("df-pg").style.width = Math.min(100, (el / rec.durationSec) * 100) + "%";
      if (raw >= rec.durationSec) stopRetest();
    }, 200);
    rec.auto = setTimeout(stopRetest, rec.durationSec * 1000 + 250);
  }
  async function stopRetest() {
    if (!rec.active) return;
    rec.active = false; rec.busy = true;
    clearInterval(rec.timer); clearTimeout(rec.auto);
    $("df-run").disabled = true; $("df-live").hidden = true;
    const elapsed = (Date.now() - rec.start) / 1000, reached = elapsed >= rec.durationSec - 0.75;
    try {
      await E.stopRecording(rec.session);
      if (!reached) {
        setStatus(`錄製資料未達要求時間（需 ${fmtTimer(rec.durationSec)}，實際只錄到 ${fmtTimer(elapsed)}），已略過辨識，請重新檢測。`, "warn");
        return;
      }
      $("df-think").hidden = false;
      setStatus("錄製結束，皮可辨識中…", "busy");
      const wait = await E.waitResourceDone(rec.session);
      const res = await E.analyzeRecording(rec.session, {});
      const after = { ks: res.ks && res.ks.ok ? res.ks.data : null, wb: res.wb && res.wb.ok ? res.wb.data : null, source: "record", minutes: rec.session.minutes, at: Date.now(), defense: rec.defense };
      if (!after.ks && !after.wb) {
        const errs = [res.ks && !res.ks.ok ? "鍵盤聲學：" + res.ks.error : "", res.wb && !res.wb.ok ? "資源旁通道：" + res.wb.error : "", wait.error || ""].filter(Boolean);
        setStatus("再次檢測沒有成功：" + (errs.join("；") || "兩個模組都沒有結果"), "warn");
        return;
      }
      const st = store.get();
      view = "after";
      store.set({ after, actualSiteAfter: st.actualSiteAfter !== null && st.actualSiteAfter !== undefined ? st.actualSiteAfter : st.actualSite });
      const a = R.assessKeystroke(after.ks);
      setStatus(a.warning ? "⚠ " + a.warning : "再次檢測完成，結果在下面。", a.warning ? "warn" : "");
      const now = $("df-now"); if (now) now.scrollIntoView({ behavior: REDUCE ? "auto" : "smooth", block: "start" });
    } finally {
      rec.busy = false; rec.session = null; resetRunUi(); renderResults();
    }
  }
  $("df-run").addEventListener("click", () => { if (rec.active) stopRetest(); else startRetest(); });
  $("df-run").addEventListener("keydown", (e) => { if (rec.active && (e.key === " " || e.code === "Space" || e.key === "Enter")) e.preventDefault(); });
  document.addEventListener("keydown", (e) => {
    if (!rec.active) return;
    const t = e.target, typing = t && (t.tagName === "INPUT" || t.tagName === "TEXTAREA" || t.isContentEditable);
    if (!typing && (e.key === " " || e.code === "Space")) e.preventDefault();   // 錄製中空白鍵不要捲頁
  });

  // ───────── 報告 PDF（匯出目前顯示的那一份結果）─────────
  $("df-pdf").addEventListener("click", async () => {
    const st = store.get();
    const res = st.after && view === "after" ? st.after : st.before;
    const msg = $("df-msg");
    if (!res || !(res.ks || res.wb)) { msg.textContent = "請先偵測，沒有可以輸出的辨識結果。"; return; }
    const btn = $("df-pdf"), label = "下載報告 PDF";
    btn.disabled = true; btn.textContent = "產生報告中…"; msg.textContent = "";
    try {
      const r = await fetch("/api/report/pdf", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ generated_at: new Date().toISOString(), keystroke: res.ks || null, website: res.wb || null }) });
      if (!r.ok) {
        let m = `伺服器回應 ${r.status}`;
        try { const j = await r.json(); if (j && j.error) m = j.error; } catch (_) { /* 不是 JSON */ }
        throw new Error(m);
      }
      const url = URL.createObjectURL(await r.blob());
      const a = document.createElement("a"); a.href = url; a.download = "pico_analysis_report.pdf";
      document.body.appendChild(a); a.click(); a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
      msg.textContent = st.after && view === "after" ? "已下載「防禦後」這份結果的報告。" : "已下載報告。";
    } catch (err) { msg.textContent = "產生報告失敗：" + err.message; }
    finally { btn.textContent = label; btn.disabled = !(store.get().before); }
  });

  // ───────── 讓防禦常駐：下載桌面版（沒有安裝檔時顯示說明，不是 404）─────────
  async function checkAppInfo() {
    const btn = $("df-cta-btn"), note = $("df-cta-note");
    try {
      const d = await (await fetch("/api/defense/app-info")).json();
      if (d && d.available) { btn.hidden = false; note.hidden = true; return; }
    } catch (_) { /* 查不到就當作沒有 */ }
    btn.hidden = true;
    note.hidden = false;
    note.textContent = "桌面版安裝檔目前還沒有提供（管理者需要把安裝檔放進伺服器的 downloads/ 資料夾）。";
  }

  // ───────── 進入這一頁時 ─────────
  async function onEnter() {
    sizeVz(); if (REDUCE) renderStaticViz();
    await fetchStatus(); paintSwitches(); updatePolling(); renderResults();
  }
  window.addEventListener("hashchange", () => { updatePolling(); if (isActive()) onEnter(); });
  document.addEventListener("visibilitychange", updatePolling);
  store.subscribe(renderResults);
  window.addEventListener("sca-lang", renderResults);   // 切換語言時重畫
  paintSwitches(); renderResults(); checkAppInfo();
  if (isActive()) onEnter();
})();
