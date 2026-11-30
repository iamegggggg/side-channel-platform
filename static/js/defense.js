// 防禦與檢測頁：防禦 A、B 開關、在目前的防禦設定下檢測、風險總覽、防禦檢測報告 PDF、下載 SCA-Defense。
// 規則在 risk.js（風險等級），錄製與辨識在 engine.js。
// 原則（#52）：這一頁只顯示自己這次檢測的結果，只放在記憶體、不保存，也不讀偵測頁的結果、不做任何比較；
// 鍵盤沒有正確答案時不顯示正確率。
(function () {
  "use strict";
  const E = window.SCA.engine, R = window.SCA.risk;
  const $ = (id) => document.getElementById(id);
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  if (!$("v-defense")) return;

  const panel = $("panel-defense");
  const isActive = () => panel.classList.contains("active");
  const isMobile = () => window.matchMedia("(max-width: 760px)").matches;
  const REDUCE = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  // 風險總覽等共用的畫面片段在 results.js（偵測頁與這一頁都用）
  const { noAnswerReason, picoForResults, tilesHtml } = window.SCA.results;

  // ───────── 說明原理（皮可泡泡）─────────
  const DEFENSE_INFO = {
    A: { title: "防禦 A · 打字聲遮蔽", explanation: "鍵盤聲學攻擊是靠每個按鍵獨特的敲擊聲來反推你打了什麼字。防禦 A 用全域鍵盤鉤子監聽按鍵（不記錄按了什麼鍵、不寫檔），每次按鍵就從 1007 個誘餌音池隨機挑幾個從喇叭播出，混入攻擊者錄到的音訊、讓他的 CNN 誤判。專題實測：字元還原率 92.46% → 64.60%，語句還原的 BLEU 分數 75.27 → 39.53（BLEU 是 0–100 的相似度分數，不是百分比）。作用在執行本網站的電腦上（本機執行時即你的電腦），記得開喇叭 🔊" },
    B: { title: "防禦 B · 資源掩護雜訊", explanation: "資源旁通道攻擊是觀察 CPU／記憶體／GPU／網速的使用模式，來指認你正在用哪個網站或 App。防禦 B 在背景製造隨機、非週期性的假負載（CPU、記憶體、網路），把真實使用模式蓋掉、拉平不同網站的特徵差異，讓分類模型準確率下降。觸發間隔都是隨機抽樣、沒有固定週期（避免被 FFT 頻譜分析濾掉）；強度固定為預設的中等（調整功能只在 SCA-Defense 桌面版提供）。作用在執行本網站的電腦上。" },
    C: { title: "防禦 C · 完整系統級防禦（桌面 App 版）", explanation: "瀏覽器裡的體驗版只保護得到網頁這一層。防禦 C 是完整版的桌面 App，能跨所有程式做全域防護：全系統的誘餌鍵盤聲＋FFT 帶通遮蔽、記憶體與網路掩護工作、以及 CPU 突波保護。因為要存取系統層級的資源，瀏覽器做不到，所以需要下載桌面版安裝 🔒" },
  };
  document.querySelectorAll("[data-explain]").forEach((btn) => btn.addEventListener("click", () => {
    const info = DEFENSE_INFO[btn.dataset.explain];
    if (info && window.__pico) window.__pico.explain(info.title, info.explanation);
  }));

  // ───────── 防禦 A、B：呼叫後端啟動／停止「真正的」防禦程式 ─────────
  const def = { A: false, B: false };
  async function fetchStatus() {
    try {
      const d = await (await fetch("/api/defense/status")).json();
      if (!d || d.error) return null;
      def.A = !!(d.A && d.A.running);
      def.B = !!(d.B && d.B.running);
      return d;
    } catch (_) { return null; }
  }
  function paintSwitches() {
    if (typeof renderStaticViz === "function" && REDUCE) renderStaticViz();
    $("sw-a").setAttribute("aria-checked", String(def.A));
    $("sw-b").setAttribute("aria-checked", String(def.B));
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
    const body = { enabled };   // 音量與雜訊強度不從網頁送，由後端用預設值（調整只在桌面版）
    try {
      const res = await fetch(`/api/defense/${id}/toggle`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
      const data = await res.json();
      if (!res.ok || !data.success) throw new Error(data.error || `伺服器回應 ${res.status}`);
      def[id] = enabled;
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
  $("sw-a").addEventListener("click", () => toggle("A", !def.A));
  $("sw-b").addEventListener("click", () => toggle("B", !def.B));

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
  // 這一頁只顯示「這次檢測」的結果：只放在這一頁的記憶體（重新整理就清空），不讀偵測頁的結果，也不和任何東西比較。
  // { ks, wb, minutes, at, defense: { A, B }（檢測當時開了哪些防禦）, jobs:{ks,wb}（伺服器上的錄音工作編號）,
  //   gone:null｜"deleted"｜"expired"（伺服器上的錄音是否已刪除）, goneTimer }
  let cur = null;
  let actualSite = null;   // 實際網站類別（選填）："Chat"｜"Search"｜"Video"｜"Game"｜"skip"｜null
  let pdfBusy = false;
  const pdfMsg = $("df-msg");
  const hasResult = () => !!(cur && (cur.ks || cur.wb));
  const defLabel = (d) => d ? `防禦 A ${d.A ? "開" : "關"}・防禦 B ${d.B ? "開" : "關"}` : "未開啟防禦";
  const diffHtml = (pred, ref) => window.SCA.detect ? window.SCA.detect.diffHtml(pred, ref) : esc(pred);
  function renderPdfBtn() { $("df-pdf").disabled = !hasResult() || pdfBusy; }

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
    if (a.kind === "nogt" || a.kind === "few") h += `<p class="muted" style="font-size:var(--fs-note)">${esc(noAnswerReason(a))}，所以只顯示還原出的句子，不顯示正確率。</p>`;
    if (ks.warning) h += `<p class="muted" style="font-size:var(--fs-note)">⚠ ${esc(ks.warning)}</p>`;
    return h;
  }
  // 網站類別名稱：中文版「聊天 Chat」，英文版只寫英文（避免 Chat Chat）
  const siteName = (s) => (window.SCA_LANG === "en" ? esc(s.key) : esc(s.zh) + ' <span class="muted">' + esc(s.key) + "</span>");
  function m2Html(res, w) {
    if (!res.wb || !w) return '<div class="dt-empty">這次沒有系統資源資料。</div>';
    let h = "";
    h += `<div class="v2-verdict"><span class="muted">判斷結果</span><b>${esc(w.labelZh)}</b>` +
      (w.actual ? "" : `<span class="v2-mono muted">模型信心（不是正確率） ${esc(R.fmtPct(w.modelConfidence))}</span>`) + "</div>";
    if (w.actual) {
      h += `<p class="wb-judge ${w.hit ? "hit" : "miss"}">你選的實際類別是「<b>${esc(w.actualZh)}</b>」：<b>${w.hit ? "猜中" : "猜錯"}</b>。` +
        (w.actualConfidence === null ? "" : `模型信心（不是正確率） <b>${esc(R.fmtPct(w.actualConfidence))}</b>。`) + "</p>";
    }
    h += "<div>" + w.scores.map((s) =>
      `<div class="sitebar"><div class="lab"><span>${siteName(s)}` +
      (w.actual === s.key ? ' <span class="pill lo" style="font-size:var(--fs-tag);padding:1px 8px">你選的</span>' : "") +
      `</span><span class="v2-mono">${esc(R.fmtPct(s.score))}</span></div><div class="bar ${w.actual === s.key ? "t" : "s"}"><i style="width:${(s.score * 100).toFixed(1)}%"></i></div></div>`).join("") + "</div>";
    h += '<div class="site-ask"><span class="lab">你剛剛主要在用哪類網站？<span class="muted">（選填）</span></span><div class="site-chips" role="group">' +
      R.SITES.concat([{ key: "skip", zh: "不想回答" }]).map((s) =>
        `<button type="button" class="site-chip" data-site="${s.key}" aria-pressed="${s.key === actualSite}">${esc(s.zh)}</button>`).join("") + "</div></div>";
    h += '<p class="muted" style="font-size:var(--fs-note)">各類別的模型信心（不是正確率）</p>';
    return h;
  }

  function renderResults() {
    const root = $("df-res");
    renderPdfBtn();
    if (!hasResult()) {
      root.innerHTML = "";
      window.__pico?.setResultMood("defense", null);
      return;
    }
    const A = R.assessKeystroke(cur.ks), W = R.assessWebsite(cur.wb, actualSite), shown = { A, W };
    const mood = picoForResults(shown);
    window.__pico?.setResultMood("defense", mood);
    const dirty = cur.defense.A !== def.A || cur.defense.B !== def.B;
    let h = `<div class="v2-card stack" id="df-now"><div class="df-now"><h2>檢測結果</h2>` +
      `<span class="pill ${cur.defense.A || cur.defense.B ? "lo" : ""}">這次檢測時：${esc(defLabel(cur.defense))}</span></div>`;
    if (dirty) h += `<p class="notice">設定已和這次檢測不同：目前是「${esc(defLabel(def))}」，下面的結果是在「${esc(defLabel(cur.defense))}」下檢測的</p>`;
    h += tilesHtml(shown);
    if (cur.gone) h += `<div class="row"><span class="pill">${cur.gone === "deleted" ? "已從伺服器刪除" : "錄音已自動刪除"}</span></div>`;
    else if (serverJobs()) h += '<div class="row"><button class="btn" id="df-del" type="button">刪除這次錄音</button><span class="rp-msg" id="df-del-msg" role="status"></span></div>';
    h += "</div>";
    h += `<div class="grid2"><div class="v2-card stack mod m1"><h2 style="font-size:var(--fs-h3)">模組一・鍵盤聲學辨識</h2><p class="muted" style="font-size:var(--fs-sub)">CNN 逐鍵辨識 → 模糊字典修正 → 語言模型（LLM）語意還原</p>${m1Html(cur, A)}</div>` +
      `<div class="v2-card stack mod m2"><h2 style="font-size:var(--fs-h3)">模組二・資源旁通道辨識</h2><p class="muted" style="font-size:var(--fs-sub)">判斷你目前在使用哪一類網站</p>${m2Html(cur, W)}</div></div>`;
    root.innerHTML = h;
  }

  // 在結果區選實際類別（事件委派，因為結果區每次都重畫）
  $("df-res").addEventListener("click", async (e) => {
    const del = e.target.closest("#df-del");
    if (del) {
      const jobs = serverJobs(), mine = cur;
      if (!jobs) return;
      del.disabled = true; $("df-del-msg").textContent = "刪除中…";
      const r = await E.deleteRecording(jobs);
      if (!r.ok) { del.disabled = false; if (cur === mine) $("df-del-msg").textContent = "刪除失敗：" + r.error; return; }
      markGone("deleted", mine);
      return;
    }
    const chip = e.target.closest(".site-chip");
    if (!chip) return;
    actualSite = actualSite === chip.dataset.site ? null : chip.dataset.site;
    renderResults();
    $("df-res").querySelector(`[data-site="${chip.dataset.site}"]`)?.focus({ preventScroll: true });
  });
  // ───────── 伺服器上的錄音（#54）─────────
  // 錄音與資源紀錄只暫存在伺服器記憶體：辨識完 10 分鐘內自動刪除，也可以按「刪除這次錄音」立即刪除。
  const serverJobs = () => (cur && cur.jobs && !cur.gone && (cur.jobs.ks || cur.jobs.wb) ? cur.jobs : null);
  function markGone(why, mine) {
    if (!cur || cur !== mine || cur.gone) return;
    cur.gone = why; clearTimeout(cur.goneTimer);
    renderResults();
  }
  function armGoneTimer() {
    if (!cur || !cur.jobs) return;
    const mine = cur; clearTimeout(cur.goneTimer);
    cur.goneTimer = setTimeout(() => markGone("expired", mine), E.RECORDING_RETAIN_MS + 2000);   // 伺服器從辨識完成起算，這裡多等一下
  }
  // 重新整理或關掉網頁：結果不會保留，伺服器上的錄音（含還在錄的）也一併請它刪掉
  E.deleteRecordingOnLeave(() => (rec.session ? { ks: rec.session.ksJobId, wb: rec.session.wbJobId } : serverJobs()));
  // ───────── 在目前的防禦設定下檢測（獨立錄製，不需要先偵測）─────────
  const rec = { active: false, starting: false, busy: false, session: null, start: 0, durationSec: 60, timer: null, auto: null, defense: null };
  const setStatus = (text, cls) => { $("df-status").textContent = text || ""; $("df-status").className = "dt-status" + (cls ? " " + cls : ""); };
  const fmtTimer = (sec) => String(Math.floor(sec / 60)).padStart(2, "0") + ":" + String(Math.floor(sec % 60)).padStart(2, "0");
  function resetRunUi() {
    $("df-run").classList.remove("busy");
    $("df-run-lbl").textContent = "在目前的防禦設定下檢測";
    $("df-live").hidden = true; $("df-timer").textContent = ""; $("df-pg").style.width = "0%";
    $("df-think").hidden = true;
    $("df-minutes").disabled = false;
  }
  async function startCheck() {
    if (rec.starting || rec.active || rec.busy || isMobile()) return;
    if (!(await window.SCA.consent.request())) return;
    rec.starting = true;
    $("df-run").disabled = true; $("df-minutes").disabled = true;
    $("df-run-lbl").textContent = "啟動中…";
    setStatus("正在啟動錄製…", "busy");
    await fetchStatus(); paintSwitches();
    rec.defense = { A: def.A, B: def.B };   // 記下「檢測當時」開了哪些防禦，結果和報告都標這個
    const minutes = Math.min(Math.max(parseFloat($("df-minutes").value) || 1, 1), 15);   // 網站模型至少要 60 筆資料，所以最少 1 分鐘
    rec.durationSec = minutes * 60;
    const s = await E.startRecording(minutes, "defense");
    if (!s.micOk && !s.resOk) {
      setStatus("麥克風與系統資源都啟動失敗：" + [s.errors.ks, s.errors.wb].filter(Boolean).join("；"), "warn");
      rec.starting = false; resetRunUi(); $("df-run").disabled = false; renderResults();
      return;
    }
    rec.session = s.session; rec.starting = false; rec.active = true; rec.start = Date.now();
    // 開始新的檢測時，伺服器已經把這一頁上一次的錄音刪掉了
    if (cur && !cur.gone) { cur.gone = "deleted"; clearTimeout(cur.goneTimer); renderResults(); }
    $("df-run").disabled = false;
    $("df-run").classList.add("busy");
    $("df-run-lbl").textContent = "停止並辨識";
    $("df-live").hidden = false; $("df-type").value = ""; $("df-type").focus();
    const warn = [];
    if (!s.micOk) warn.push("麥克風啟動失敗：" + s.errors.ks);
    if (!s.resOk) warn.push("系統資源啟動失敗：" + s.errors.wb);
    setStatus(`錄製中（${defLabel(rec.defense)}）` + (warn.length ? "。注意：" + warn.join("；") : "…"), warn.length ? "warn" : "busy");
    rec.timer = setInterval(() => {
      const raw = (Date.now() - rec.start) / 1000, el = Math.min(raw, rec.durationSec);
      $("df-timer").textContent = fmtTimer(el) + " / " + fmtTimer(rec.durationSec);
      $("df-pg").style.width = Math.min(100, (el / rec.durationSec) * 100) + "%";
      if (raw >= rec.durationSec) stopCheck();
    }, 200);
    rec.auto = setTimeout(stopCheck, rec.durationSec * 1000 + 250);
  }
  async function stopCheck() {
    if (!rec.active) return;
    rec.active = false; rec.busy = true;
    clearInterval(rec.timer); clearTimeout(rec.auto);
    $("df-run").disabled = true; $("df-live").hidden = true;
    const elapsed = (Date.now() - rec.start) / 1000, reached = elapsed >= rec.durationSec - 0.75;
    try {
      await E.stopRecording(rec.session);
      if (!reached) {
        E.deleteRecording({ ks: rec.session.ksJobId, wb: rec.session.wbJobId });   // 資料不會用，馬上從伺服器刪掉
        setStatus(`錄製資料未達要求時間（需 ${fmtTimer(rec.durationSec)}，實際只錄到 ${fmtTimer(elapsed)}），已略過辨識，請重新檢測。`, "warn");
        return;
      }
      $("df-think").hidden = false;
      setStatus("錄製結束，皮可辨識中…", "busy");
      const wait = await E.waitResourceDone(rec.session);
      const res = await E.analyzeRecording(rec.session, {});
      const got = { ks: res.ks && res.ks.ok ? res.ks.data : null, wb: res.wb && res.wb.ok ? res.wb.data : null, minutes: rec.session.minutes, at: Date.now(), defense: rec.defense };
      if (!got.ks && !got.wb) {
        E.deleteRecording({ ks: rec.session.ksJobId, wb: rec.session.wbJobId });   // 沒有結果可看，錄音也不用留
        const errs = [res.ks && !res.ks.ok ? "鍵盤聲學：" + res.ks.error : "", res.wb && !res.wb.ok ? "資源旁通道：" + res.wb.error : "", wait.error || ""].filter(Boolean);
        setStatus("檢測沒有成功：" + (errs.join("；") || "兩個模組都沒有結果"), "warn");
        return;
      }
      if (cur) clearTimeout(cur.goneTimer);
      got.jobs = { ks: rec.session.ksJobId, wb: rec.session.wbJobId }; got.gone = null;
      cur = got; actualSite = null;   // 新的結果取代舊的；實際類別要重新選
      armGoneTimer();
      pdfMsg.textContent = "";
      const a = R.assessKeystroke(got.ks);
      setStatus(a.warning ? "⚠ " + a.warning : "檢測完成，結果在下面。", a.warning ? "warn" : "");
      const now = $("df-now"); if (now) now.scrollIntoView({ behavior: REDUCE ? "auto" : "smooth", block: "start" });
    } finally {
      rec.busy = false; rec.session = null; resetRunUi(); $("df-run").disabled = false; renderResults();
    }
  }
  $("df-run").addEventListener("click", () => { if (rec.active) stopCheck(); else startCheck(); });
  $("df-run").addEventListener("keydown", (e) => { if (rec.active && (e.key === " " || e.code === "Space" || e.key === "Enter")) e.preventDefault(); });
  document.addEventListener("keydown", (e) => {
    if (!rec.active) return;
    const t = e.target, typing = t && (t.tagName === "INPUT" || t.tagName === "TEXTAREA" || t.isContentEditable);
    if (!typing && (e.key === " " || e.code === "Space")) e.preventDefault();   // 錄製中空白鍵不要捲頁
  });

  // ───────── 下載防禦檢測報告 PDF（只輸出這一頁這次的結果）─────────
  $("df-pdf").addEventListener("click", async () => {
    if (!hasResult()) { pdfMsg.textContent = "還沒有檢測結果，請先在目前的防禦設定下檢測。"; return; }
    const btn = $("df-pdf"), label = btn.textContent;
    pdfBusy = true; renderPdfBtn(); btn.textContent = "產生報告中…"; pdfMsg.textContent = "";
    try {
      await E.downloadReportPdf({
        generated_at: new Date().toISOString(), kind: "defense", defense: { A: !!cur.defense.A, B: !!cur.defense.B },
        actual_site: E.reportSite(actualSite), keystroke: cur.ks || null, website: cur.wb || null,
      }, "sca_defense_report.pdf");
      pdfMsg.textContent = "已下載防禦檢測報告。";
    } catch (err) { pdfMsg.textContent = "產生報告失敗：" + err.message; }
    finally { pdfBusy = false; btn.textContent = label; renderPdfBtn(); }
  });
  // 網站載入時查詢一次，供防禦頁和商業方案頁使用。
  async function checkAppInfo() {
    const btn = $("df-cta-btn"), note = $("df-cta-note"), link = $("biz-defense-download");
    try {
      const response = await fetch("/api/defense/app-info");
      if (response.ok && (await response.json())?.available) {
        btn.hidden = false;
        link.href = btn.getAttribute("href");
        link.setAttribute("download", "");
        return;
      }
    } catch (_) { /* 查不到就當作沒有 */ }
    note.textContent = "桌面版安裝檔目前還沒有提供（管理者需要把安裝檔放進伺服器的 downloads/ 資料夾）。";
    note.hidden = false;
  }

  // ───────── 進入這一頁時 ─────────
  async function onEnter() {
    sizeVz(); if (REDUCE) renderStaticViz();
    await fetchStatus(); paintSwitches(); updatePolling(); renderResults();
  }
  window.addEventListener("hashchange", () => { updatePolling(); if (isActive()) onEnter(); });
  document.addEventListener("visibilitychange", updatePolling);
  window.addEventListener("sca-lang", renderResults);   // 切換語言時重畫
  paintSwitches(); renderResults(); checkAppInfo();
  if (isActive()) onEnter();
})();
