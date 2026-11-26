// 偵測頁（改版第二階段）：上傳、一鍵錄製、辨識、結果、網站實際類別。
// 辨識與錄製的流程在 engine.js，風險等級與百分比的規則在 risk.js；這支只管畫面。
// 原則：沒有正確答案時不顯示任何百分比；網站辨識的信心一律標「模型信心（不是正確率）」。
(function () {
  "use strict";
  const E = window.SCA.engine, R = window.SCA.risk, RES = window.SCA.results;
  const $ = (id) => document.getElementById(id);
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  if (!$("dz")) return;   // 這一頁不存在就不做事

  const dz = $("dz"), dzInput = $("dz-files"), dzNames = $("dz-names");
  const runBtn = $("dt-run"), statusEl = $("dt-status"), thinkImg = $("dt-think");
  const recBtn = $("rec-btn"), recLbl = $("rec-lbl"), recTimer = $("rec-timer"), recMinutes = $("rec-minutes");
  const recLive = $("rec-live"), recPg = $("rec-pg");
  const pdfBtn = $("dt-pdf"), pdfMsg = $("dt-pdf-msg");
  const delBtn = $("dt-del"), delMsg = $("dt-del-msg");
  let pdfBusy = false;
  const resultCard = $("dt-result"), riskCard = $("dt-risk");
  const isMobile = () => window.matchMedia("(max-width: 760px)").matches;   // 手機寬度不能一鍵錄製

  // ── 狀態 ──
  let ksFile = null, ksEventsFile = null, wbFile = null;
  // 這次偵測：{ ks, wb, source, minutes, at, errors:{ks,wb}, busy:{ks,wb},
  //            jobs:{ks,wb}（一鍵錄製在伺服器上的工作編號）, gone:null｜"deleted"｜"expired"（伺服器上的錄音是否已刪除）, goneTimer }
  let cur = null;
  const rec = { active: false, starting: false, session: null, start: 0, durationSec: 60, timer: null, auto: null };

  function setStatus(text, cls) {
    statusEl.textContent = text || "";
    statusEl.className = "dt-status" + (cls ? " " + cls : "");
  }
  const fmtTimer = (sec) => String(Math.floor(sec / 60)).padStart(2, "0") + ":" + String(Math.floor(sec % 60)).padStart(2, "0");

  // 辨識中的階段提示（後端不會回報進度，這些階段名稱只是示意目前大概在做什麼；沒有任何百分比）
  const STAGES = {
    ks: ["解碼與切割按鍵片段", "CNN 逐鍵辨識", "模糊字典修正", "語言模型語意校正"],
    wb: ["解析資源特徵（FFT／統計）", "建立時間窗", "模型比對辨識"],
  };
  const ticker = { handle: null, idx: 0 };
  function updateBusy() {
    const busy = cur && cur.busy && (cur.busy.ks || cur.busy.wb);
    thinkImg.hidden = !busy;
    if (!busy) {
      if (ticker.handle) { clearInterval(ticker.handle); ticker.handle = null; }
      return;
    }
    const say = () => {
      const parts = [];
      if (cur.busy.ks) parts.push("鍵盤聲學：" + STAGES.ks[ticker.idx % STAGES.ks.length]);
      if (cur.busy.wb) parts.push("資源旁通道：" + STAGES.wb[ticker.idx % STAGES.wb.length]);
      setStatus("皮可辨識中…" + parts.join("　／　"), "busy");
    };
    if (!ticker.handle) { ticker.idx = 0; ticker.handle = setInterval(() => { ticker.idx++; say(); }, 2200); }
    say();
  }

  // ── 檔案 ──
  async function handleFiles(fileList) {
    const unknown = [];
    for (const f of Array.from(fileList || [])) {
      const kind = await E.classifyFile(f);
      if (kind === "website") wbFile = f;
      else if (kind === "keystroke") ksFile = f;
      else if (kind === "keystroke-events") ksEventsFile = f;
      else if (kind === "csv-unknown") unknown.push(`${f.name}（CSV 欄位看不出是按鍵事件還是資源監控資料）`);
      else unknown.push(f.name);
    }
    const parts = [];
    if (ksFile) parts.push("🎧 " + ksFile.name);
    if (ksEventsFile) parts.push("🗒️ " + ksEventsFile.name);
    if (wbFile) parts.push("📊 " + wbFile.name);
    dzNames.textContent = parts.join("　");
    runBtn.disabled = !(ksFile || wbFile);
    if (unknown.length) setStatus("無法辨識檔案類型：" + unknown.join("、"), "warn");
    else if (ksFile && !ksEventsFile) setStatus("只有音訊、沒有按鍵事件 CSV：可以還原出句子，但沒有正確答案，算不出正確率。", "");
    else if (ksFile && ksEventsFile) setStatus("音訊與按鍵事件都收到了，這組可以算出字元正確率。", "");
    else if (ksEventsFile && !ksFile) setStatus("收到按鍵事件 CSV 了，再加上對應的音訊就能一起辨識。", "");
    else setStatus("");
  }
  dz.addEventListener("click", (e) => { if (e.target !== dzInput) { e.preventDefault(); dzInput.click(); } });
  dz.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); dzInput.click(); } });
  dzInput.addEventListener("change", () => handleFiles(dzInput.files));
  ["dragover", "dragenter"].forEach((ev) => dz.addEventListener(ev, (e) => { e.preventDefault(); dz.classList.add("over"); }));
  ["dragleave", "drop"].forEach((ev) => dz.addEventListener(ev, (e) => { e.preventDefault(); dz.classList.remove("over"); }));
  dz.addEventListener("drop", (e) => handleFiles(e.dataTransfer.files));

  // ── 新的一次偵測 ──
  function beginRun(source, minutes) {
    if (cur) clearTimeout(cur.goneTimer);
    delMsg.textContent = "";
    cur = { ks: null, wb: null, source, minutes: minutes || null, at: Date.now(), errors: {}, busy: { ks: false, wb: false } };
    resultCard.hidden = false;
    render();
  }
  function finishRun() {
    if (!cur) return;
    cur.busy = { ks: false, wb: false };
    armGoneTimer();
    updateBusy();
    if (cur.ks || cur.wb) {
      const a = R.assessKeystroke(cur.ks);
      setStatus(a.warning ? "⚠ " + a.warning : "辨識完成。", a.warning ? "warn" : "");
    } else {
      setStatus("兩個模組都沒有成功，請看下方的訊息。", "warn");
    }
    render();
    if ((cur.ks || cur.wb) && window.SCA_replay) { window.SCA_replay(resultCard); window.SCA_replay(riskCard); }   // 結果出來了：結果卡與風險總覽重播一次進場（數字跳動、長條成長）
  }
  function applyResult(kind, r) {
    cur.busy[kind] = false;
    if (r && r.ok) { cur[kind] = r.data; delete cur.errors[kind]; }
    else cur.errors[kind] = r ? r.error : "沒有回應";
    render();
  }

  // ── 上傳辨識 ──
  runBtn.addEventListener("click", async () => {
    if (!(ksFile || wbFile)) return;
    runBtn.disabled = true;
    beginRun("upload", null);
    const jobs = [];
    if (ksFile) {
      let eventsText = $("ks-events").value.trim();
      if (ksEventsFile) {
        try { eventsText = await E.csvEventsFileToJSON(ksEventsFile); }
        catch (err) { setStatus("讀取按鍵事件 CSV 失敗：" + err.message, "warn"); }
      }
      cur.busy.ks = true; updateBusy(); render();
      jobs.push(E.predictKeystrokeFile(ksFile, eventsText).then((r) => applyResult("ks", r)));
    }
    if (wbFile) {
      cur.busy.wb = true; updateBusy(); render();
      jobs.push(E.predictWebsiteFile(wbFile).then((r) => applyResult("wb", r)));
    }
    await Promise.allSettled(jobs);
    finishRun();
    runBtn.disabled = !(ksFile || wbFile);
  });

  // ── 一鍵錄製（需要在電腦上，錄的是執行這個伺服器的那台電腦）──
  // 使用須知確認視窗：偵測頁的一鍵錄製、防禦頁的檢測共用。
  // 同意狀態只存在記憶體（同一次瀏覽同意一次後不再跳出；重新整理網頁會再次要求確認）。
  const consent = { scrim: $("cs-scrim"), agree: $("cs-agree"), cancel: $("cs-cancel"), done: false, resolve: null };
  function closeConsent(result) {
    if (consent.scrim) consent.scrim.hidden = true;
    const r = consent.resolve; consent.resolve = null;
    if (r) r(!!result);
  }
  window.SCA.consent = {
    request() {
      if (consent.done || !consent.scrim) return Promise.resolve(true);
      if (consent.resolve) closeConsent(false);   // 已經有一個在等的，先當作取消
      return new Promise((resolve) => {
        consent.resolve = resolve;
        consent.scrim.hidden = false;
        if (consent.agree) consent.agree.focus();
      });
    },
  };
  if (consent.agree) consent.agree.addEventListener("click", () => { consent.done = true; closeConsent(true); });
  if (consent.cancel) consent.cancel.addEventListener("click", () => closeConsent(false));
  if (consent.scrim) consent.scrim.addEventListener("click", (e) => { if (e.target === consent.scrim) closeConsent(false); });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape" && consent.scrim && !consent.scrim.hidden) closeConsent(false); });

  function resetRecUi() {
    recBtn.classList.remove("on");
    recBtn.disabled = false;
    recLbl.textContent = "開始一鍵錄製";
    recLive.hidden = true;
    recTimer.textContent = "";
    recPg.style.width = "0%";
  }

  async function startRecording() {
    if (rec.starting || rec.active || isMobile()) return;
    rec.starting = true;
    recBtn.disabled = true;
    recLbl.textContent = "啟動中…";
    setStatus("正在啟動錄製…", "busy");
    const minutes = Math.min(Math.max(parseFloat(recMinutes.value) || 1, 1), 15);   // 網站模型至少要 60 筆資料，所以最少 1 分鐘
    rec.durationSec = minutes * 60;

    const s = await E.startRecording(minutes, "detect");
    if (!s.micOk && !s.resOk) {
      setStatus("麥克風與系統資源都啟動失敗：" + [s.errors.ks, s.errors.wb].filter(Boolean).join("；"), "warn");
      resetRecUi(); rec.starting = false;
      return;
    }
    rec.session = s.session;
    rec.starting = false;
    rec.active = true;
    rec.start = Date.now();
    beginRun("record", minutes);
    recBtn.disabled = false;
    recBtn.classList.add("on");
    recBtn.blur();   // 避免打字時按到空白鍵被瀏覽器當成「點擊這顆按鈕」而停止錄製
    recLbl.textContent = "停止並辨識";
    recLive.hidden = false;
    $("rec-type").value = "";
    $("rec-type").focus();
    const warn = [];
    if (!s.micOk) warn.push("麥克風啟動失敗：" + s.errors.ks);
    if (!s.resOk) warn.push("系統資源啟動失敗：" + s.errors.wb);
    setStatus("錄製中（音訊＋系統資源同時進行）" + (warn.length ? "。注意：" + warn.join("；") : "…"), warn.length ? "warn" : "busy");

    rec.timer = setInterval(() => {
      const raw = (Date.now() - rec.start) / 1000;
      const elapsed = Math.min(raw, rec.durationSec);
      recTimer.textContent = fmtTimer(elapsed) + " / " + fmtTimer(rec.durationSec);
      recPg.style.width = Math.min(100, (elapsed / rec.durationSec) * 100) + "%";
      if (raw >= rec.durationSec) stopRecording();
    }, 200);
    // 備援：分頁被瀏覽器節流時，到時間也一定會停
    rec.auto = setTimeout(stopRecording, rec.durationSec * 1000 + 250);
  }

  async function stopRecording() {
    if (!rec.active) return;
    rec.active = false;
    clearInterval(rec.timer); clearTimeout(rec.auto);
    recBtn.classList.remove("on");
    recLbl.textContent = "開始一鍵錄製";
    recBtn.disabled = true;   // 辨識期間先鎖住，避免上一筆還在處理時又啟動新的錄製
    recLive.hidden = true;
    const elapsedSec = (Date.now() - rec.start) / 1000;
    const reached = elapsedSec >= rec.durationSec - 0.75;   // 計時器自動停止會有些微誤差
    try {
      await E.stopRecording(rec.session);
      if (!reached) {
        // 未達要求時間：不把資料丟進模型（網站模型至少需要 60 筆資料），錄到的資料也馬上從伺服器刪掉
        E.deleteRecording({ ks: rec.session.ksJobId, wb: rec.session.wbJobId });
        if (cur) clearTimeout(cur.goneTimer);
        cur = null; resultCard.hidden = true; riskCard.hidden = true;
        setStatus(`錄製資料未達要求時間（需 ${fmtTimer(rec.durationSec)}，實際只錄到 ${fmtTimer(elapsedSec)}），已略過辨識，請重新錄製。`, "warn");
        return;
      }
      cur.busy = { ks: !!rec.session.ksJobId, wb: !!rec.session.wbJobId };
      cur.jobs = { ks: rec.session.ksJobId, wb: rec.session.wbJobId };
      updateBusy(); render();
      const wait = await E.waitResourceDone(rec.session);
      if (wait.error) setStatus("資源錄製發生錯誤：" + wait.error, "warn");
      await E.analyzeRecording(rec.session, { onDone: (kind, r) => applyResult(kind, r) });
      // 沒有對應錄製工作的模組（例如麥克風啟動失敗）不會有 onDone，要把忙碌狀態收掉
      finishRun();
    } finally {
      resetRecUi();
      recBtn.disabled = false;
      rec.session = null;
    }
  }

  recBtn.addEventListener("click", async () => {
    if (rec.starting) return;
    if (rec.active) { stopRecording(); return; }
    if (!(await window.SCA.consent.request())) return;
    startRecording();
  });
  // 錄製中時，空白鍵／Enter 不要觸發這顆按鈕（避免打字時誤停錄製）
  recBtn.addEventListener("keydown", (e) => { if (rec.active && (e.key === " " || e.code === "Space" || e.key === "Enter")) e.preventDefault(); });
  // 錄製中時，焦點不在輸入框的話，空白鍵不要把整個頁面往下捲
  document.addEventListener("keydown", (e) => {
    if (!rec.active) return;
    const t = e.target;
    const typing = t && (t.tagName === "INPUT" || t.tagName === "TEXTAREA" || t.isContentEditable);
    if (!typing && (e.key === " " || e.code === "Space")) e.preventDefault();
  });

  // ── 網站實際類別 ──
  // 只放在這一頁的記憶體，不和防禦頁共用
  let actualSite = null;   // "Chat"｜"Search"｜"Video"｜"Game"｜"skip"｜null
  document.querySelectorAll("#site-ask .site-chip").forEach((b) => b.addEventListener("click", () => {
    const v = b.dataset.site;
    actualSite = actualSite === v ? null : v;
    render();
  }));

  // ── 結果畫面 ──
  // 把預測字串與正確答案對齊（編輯距離回溯），標出預測裡錯的字
  function diffHtml(pred, ref) {
    const p = Array.from(pred || ""), r = Array.from(ref || "");
    const m = p.length, n = r.length;
    const dp = Array.from({ length: m + 1 }, () => new Array(n + 1).fill(0));
    for (let i = 0; i <= m; i++) dp[i][0] = i;
    for (let j = 0; j <= n; j++) dp[0][j] = j;
    for (let i = 1; i <= m; i++) for (let j = 1; j <= n; j++)
      dp[i][j] = Math.min(dp[i - 1][j] + 1, dp[i][j - 1] + 1, dp[i - 1][j - 1] + (p[i - 1] === r[j - 1] ? 0 : 1));
    const wrong = new Array(m).fill(false);
    let i = m, j = n;
    while (i > 0 || j > 0) {
      if (i > 0 && j > 0 && dp[i][j] === dp[i - 1][j - 1] + (p[i - 1] === r[j - 1] ? 0 : 1)) { wrong[i - 1] = p[i - 1] !== r[j - 1]; i--; j--; }
      else if (i > 0 && dp[i][j] === dp[i - 1][j] + 1) { wrong[i - 1] = true; i--; }
      else j--;
    }
    return p.map((c, k) => (wrong[k] ? `<span class="err">${esc(c)}</span>` : esc(c))).join("");
  }
  function buildEventsCSV(details) {
    const hasGT = details.some((d) => d.ground_truth !== undefined);
    const rows = [hasGT ? "time,predicted,confidence,ground_truth,correct" : "time,predicted,confidence"];
    details.forEach((d) => {
      const base = [d.time, d.predicted, d.confidence];
      if (hasGT) base.push(d.ground_truth ?? "", d.correct ?? "");
      rows.push(base.join(","));
    });
    return rows.join("\n");
  }
  let eventsCsvUrl = null;
  function lvPill(level) {
    const el = $("dt-level");
    el.className = "pill " + ({ high: "hi", mid: "mid", low: "lo" }[level] || "");
    el.textContent = "風險等級：" + R.LEVEL_TEXT[level || "unknown"];
  }

  function renderKeystroke(ks, a, err, busy, pending) {
    const empty = $("ks-empty"), res = $("ks-res");
    if (!ks) {
      res.hidden = true; empty.hidden = false;
      empty.textContent = pending ? pending : busy ? "皮可正在分析打字聲音…"
        : err ? "鍵盤聲學辨識沒有成功：" + err
        : "這次沒有打字聲資料。上傳音訊或一鍵錄製後，皮可的分析會顯示在這裡。";
      return;
    }
    empty.hidden = true; res.hidden = false;
    const gt = a.kind === "gt" || a.kind === "few";
    $("ks-gt-row").hidden = !gt;
    if (gt) $("ks-gt").textContent = a.groundTruth;
    const stages = [["ks-cnn", ks.raw_prediction], ["ks-fz", ks.after_module2], ["ks-final", ks.corrected]];
    let anyWrong = false;
    stages.forEach(([id, text]) => {
      const html = a.kind === "gt" ? diffHtml(text, a.groundTruth) : esc(text || "(空)");
      if (html.indexOf('class="err"') >= 0) anyWrong = true;
      $(id).innerHTML = html;
    });
    const meta = [];
    meta.push(`<span>偵測到 <b>${esc(a.total)}</b> 下按鍵</span>`);
    if (a.kind === "gt") meta.push(`<span>字元正確率 <b>${esc(R.fmtPct(a.accuracy))}</b>（對照實際輸入）</span>`);
    if (anyWrong) meta.push(`<span class="err-legend">紅字＝猜錯的字元</span>`);
    meta.push(`<span>模糊修正 ${ks.module2_enabled ? "啟用" : "未啟用"}</span>`);
    // 語言模型語意還原沒啟用（沒有 token、沒有 CUDA、載入失敗）：辨識照常，只是少了最後一層，並寫出原因
    meta.push(ks.module3_enabled ? "<span>語言模型語意還原 啟用</span>"
      : `<span class="m3-off">語言模型語意還原未啟用（${esc(ks.module3_reason || "原因不明")}）</span>`);
    $("ks-meta").innerHTML = meta.join("");
    // 沒有正確答案：明講為什麼沒有百分比
    const note = $("ks-note");
    if (a.kind === "nogt") {
      note.hidden = false;
      note.textContent = "沒有正確答案（沒有按鍵事件），所以只能顯示還原出的句子，算不出字元正確率。要算出正確率，請用一鍵錄製，或上傳音訊時一併附上按鍵事件 CSV。";
    } else if (a.kind === "few") {
      note.hidden = false;
      note.textContent = `按鍵只有 ${a.total} 下（至少 ${R.MIN_KEYS} 下才計算正確率）：按鍵太少，算出的正確率沒有參考價值，所以不顯示。`;
    } else note.hidden = true;
    // 下載：按鍵事件 CSV 一定有；錄音音檔只有一鍵錄製（伺服器端錄音）才有
    if (eventsCsvUrl) URL.revokeObjectURL(eventsCsvUrl);
    eventsCsvUrl = URL.createObjectURL(new Blob([buildEventsCSV(ks.details || [])], { type: "text/csv" }));
    const dl = $("ks-dl-csv"); dl.href = eventsCsvUrl; dl.download = "keystroke_events.csv";
    const au = $("ks-dl-audio");
    const gone = !!(cur && cur.gone);
    if (ks.jobId) { au.href = `/api/keystroke/record/download/${ks.jobId}`; au.download = `keystroke_record_${ks.jobId}.wav`; au.hidden = gone; } else au.hidden = true;
    goneNote($("ks-gone"), !!ks.jobId && gone);
    $("ks-json").textContent = JSON.stringify(ks.details || [], null, 2);
  }

  function renderWebsite(wb, w, err, busy, pending) {
    const empty = $("wb-empty"), res = $("wb-res");
    if (!wb || !w) {
      res.hidden = true; empty.hidden = false;
      empty.textContent = pending ? pending : busy ? "皮可正在比對系統資源的使用模式…"
        : err ? "資源旁通道辨識沒有成功：" + err
        : "這次沒有系統資源資料。上傳 CSV 或一鍵錄製後，皮可的判斷會顯示在這裡。";
      return;
    }
    empty.hidden = true; res.hidden = false;
    $("wb-lab").textContent = w.labelZh;
    const judge = $("wb-judge");
    if (w.actual) {
      // 使用者自選了實際類別：顯示猜中／猜錯與「實際類別的信心」
      $("wb-conf").textContent = "";
      judge.hidden = false;
      judge.className = "wb-judge " + (w.hit ? "hit" : "miss");
      judge.innerHTML = `你選的實際類別是「<b>${esc(w.actualZh)}</b>」：<b>${w.hit ? "猜中" : "猜錯"}</b>。` +
        `模型對「${esc(w.actualZh)}」的信心是 <b>${esc(R.fmtPct(w.actualConfidence))}</b>（模型信心，不是正確率）。`;
    } else {
      // 沒選或不想回答：只顯示模型判斷與模型信心
      $("wb-conf").textContent = "模型信心 " + R.fmtPct(w.modelConfidence) + "（不是正確率）";
      judge.hidden = true;
    }
    $("wb-bars").innerHTML = w.scores.map((s) =>
      `<div class="sitebar"><div class="lab"><span>${siteName(s)}` +
      (w.actual === s.key ? ' <span class="pill lo" style="font-size:11.5px;padding:1px 8px">你選的</span>' : "") +
      `</span><span class="v2-mono">${esc(R.fmtPct(s.score))}</span></div>` +
      `<div class="bar ${w.actual === s.key ? "t" : "s"}"><i style="width:${(s.score * 100).toFixed(1)}%"></i></div></div>`).join("");
    const dl = $("wb-dl-csv");
    const gone = !!(cur && cur.gone);
    if (wb.jobId) { dl.href = `/api/website/record/download/${wb.jobId}`; dl.download = `website_record_${wb.jobId}.csv`; dl.hidden = gone; } else dl.hidden = true;
    goneNote($("wb-gone"), !!wb.jobId && gone);
  }

  function render() {
    if (!cur) { resultCard.hidden = true; riskCard.hidden = true; syncPdfBtn(); syncDelBtn(); return; }
    resultCard.hidden = false;
    const actual = actualSite;
    const a = R.assessKeystroke(cur.ks);
    const w = R.assessWebsite(cur.wb, actual);
    const pending = rec.active ? "錄製中，錄完後皮可會在這裡顯示分析結果。" : null;
    renderKeystroke(cur.ks, a, cur.errors.ks, cur.busy.ks, pending);
    renderWebsite(cur.wb, w, cur.errors.wb, cur.busy.wb, pending);

    // 網站實際類別的選項：一鍵錄製結束後（辨識中也能先選）、上傳 CSV 時（選填）
    const ask = $("site-ask");
    ask.hidden = !(cur.wb || cur.busy.wb);
    document.querySelectorAll("#site-ask .site-chip").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.site === actual)));

    // 風險等級：有鍵盤正確率就用鍵盤等級，沒有就「無法評估」（網站不另外編等級）
    const level = R.overallLevel(a);
    lvPill(level);
    $("dt-level").hidden = !(cur.ks || cur.wb);
    const note = $("dt-lv-note");
    if (a.kind === "gt") {
      note.hidden = false;
      note.textContent = `風險等級依字元正確率分級（示範門檻：≥ ${R.THRESHOLDS.high * 100}% 高、${R.THRESHOLDS.mid * 100}–${R.THRESHOLDS.high * 100}% 中、< ${R.THRESHOLDS.mid * 100}% 低）。`;
    } else if (cur.ks || cur.wb) {
      note.hidden = false;
      note.textContent = a.kind === "none" ? "這次沒有打字聲資料，算不出字元正確率，風險等級無法評估；網站判斷見下方，網站辨識不單獨分級。"
        : "沒有可用的正確答案，算不出字元正確率，所以風險等級是「無法評估」，不是低風險。";
    } else note.hidden = true;

    // 一句話摘要
    const parts = [];
    if (cur.ks) {
      parts.push(a.kind === "gt" ? `從打字聲還原出「${a.finalText || "(空)"}」，字元正確率 ${R.fmtPct(a.accuracy)}`
        : `從打字聲還原出「${a.finalText || "(空)"}」（沒有正確答案，不顯示正確率）`);
    }
    if (cur.wb && w) parts.push(`判斷你正在使用「${w.labelZh}」` + (w.actual ? `（${w.hit ? "猜中" : "猜錯"}你選的「${w.actualZh}」）` : `（模型信心 ${R.fmtPct(w.modelConfidence)}，不是正確率）`));
    $("dt-line").textContent = parts.length ? "皮可" + parts.join("；") + "。" : (cur.busy.ks || cur.busy.wb ? "辨識中…" : "");

    // 風險總覽：放在結果卡下方；等級門檻說明結果卡已經有（dt-lv-note），這裡不重複
    riskCard.hidden = !(cur.ks || cur.wb);
    $("dt-risk-body").innerHTML = (cur.ks || cur.wb) ? RES.tilesHtml({ A: a, W: w }, { note: false }) : "";
    syncPdfBtn();
    syncDelBtn();
  }

  // 網站類別名稱：中文版「聊天 Chat」，英文版只寫英文（避免 Chat Chat）
  const siteName = (s) => (window.SCA_LANG === "en" ? esc(s.key) : esc(s.zh) + ' <span class="muted">' + esc(s.key) + "</span>");

  // ── 伺服器上的錄音（#54）──
  // 一鍵錄製的錄音與資源紀錄只暫存在伺服器記憶體：辨識完 10 分鐘內自動刪除，也可以按「刪除這次錄音」立即刪除。
  const serverJobs = () => (cur && cur.jobs && !cur.gone && (cur.jobs.ks || cur.jobs.wb) ? cur.jobs : null);
  function goneNote(el, show) {
    el.hidden = !show;
    if (show) el.textContent = cur.gone === "deleted" ? "已從伺服器刪除" : "錄音已自動刪除";
  }
  function syncDelBtn() {
    const busy = cur && cur.busy && (cur.busy.ks || cur.busy.wb);
    delBtn.hidden = !(serverJobs() && !busy && !rec.active);
  }
  function markGone(why, mine) {
    if (!cur || cur !== mine || cur.gone) return;
    cur.gone = why; clearTimeout(cur.goneTimer);
    delMsg.textContent = why === "deleted" ? "這次的錄音與資源紀錄已從伺服器刪除。" : "錄音已自動刪除（辨識完 10 分鐘內會自動刪除）。";
    render();
  }
  function armGoneTimer() {
    if (!cur || !cur.jobs || !(cur.jobs.ks || cur.jobs.wb)) return;
    const mine = cur; clearTimeout(cur.goneTimer);
    cur.goneTimer = setTimeout(() => markGone("expired", mine), E.RECORDING_RETAIN_MS + 2000);   // 伺服器從辨識完成起算，這裡多等一下
  }
  delBtn.addEventListener("click", async () => {
    const jobs = serverJobs(), mine = cur;
    if (!jobs) return;
    delBtn.disabled = true; delMsg.textContent = "刪除中…";
    const r = await E.deleteRecording(jobs);
    delBtn.disabled = false;
    if (!r.ok) { if (cur === mine) delMsg.textContent = "刪除失敗：" + r.error; return; }
    markGone("deleted", mine);
  });
  // 下載錄音／資源 CSV：用 fetch 取檔，已刪除或過期（410）就把連結收起來並說明
  [$("ks-dl-audio"), $("wb-dl-csv")].forEach((a) => a.addEventListener("click", async (e) => {
    e.preventDefault();
    const mine = cur;
    const r = await E.downloadRecording(a.getAttribute("href"), a.getAttribute("download"));
    if (r.gone) markGone("expired", mine);
    else if (!r.ok && cur === mine) delMsg.textContent = r.error;
  }));
  // 重新整理或關掉網頁：結果不會保留，伺服器上的錄音（含還在錄的）也一併請它刪掉
  E.deleteRecordingOnLeave(() => (rec.session ? { ks: rec.session.ksJobId, wb: rec.session.wbJobId } : serverJobs()));

  // ── 重新偵測 ──
  $("dt-again").addEventListener("click", () => {
    const jobs = serverJobs();
    if (jobs) E.deleteRecording(jobs);   // 這一頁的結果要清掉了，伺服器上的錄音也不用留
    if (cur) clearTimeout(cur.goneTimer);
    delMsg.textContent = "";
    cur = null; actualSite = null;
    ksFile = ksEventsFile = wbFile = null;
    dzInput.value = ""; dzNames.textContent = ""; runBtn.disabled = true;
    resultCard.hidden = true; riskCard.hidden = true; setStatus(""); pdfMsg.textContent = ""; syncPdfBtn();
    window.scrollTo(0, 0);
  });

  // ── 對外：皮可的「＋」附加檔案（任何頁面都能用：切到偵測頁並打開檔案選擇）──
  window.SCA.detect = {
    diffHtml,
    openPicker() {
      if (window.location.hash !== "#detect") window.location.hash = "#detect";
      dzInput.click();
    },
  };

  // ── 下載偵測報告 PDF（只輸出這一頁這次的結果）──
  const hasResult = () => !!(cur && (cur.ks || cur.wb));
  function syncPdfBtn() { pdfBtn.disabled = !hasResult() || pdfBusy || rec.active; }
  pdfBtn.addEventListener("click", async () => {
    if (!hasResult()) return;
    const label = pdfBtn.textContent;
    pdfBusy = true; syncPdfBtn(); pdfBtn.textContent = "產生報告中…"; pdfMsg.textContent = "";
    try {
      await E.downloadReportPdf({ generated_at: new Date().toISOString(), kind: "detect", actual_site: E.reportSite(actualSite), keystroke: cur.ks || null, website: cur.wb || null }, "sca_detect_report.pdf");
      pdfMsg.textContent = "已下載偵測報告。";
    } catch (err) { pdfMsg.textContent = "產生報告失敗：" + err.message; }
    finally { pdfBusy = false; pdfBtn.textContent = label; syncPdfBtn(); }
  });
  // 切換語言時重畫（網站名稱等依語言不同），畫完 i18n.js 會再翻一次文字
  window.addEventListener("sca-lang", () => { render(); });
})();
