// 偵測引擎：檔案分類、上傳辨識、一鍵錄製、輪詢——全部不碰畫面，只回傳結果。
// 邏輯從原本 script.js 的偵測段落搬過來（API 與流程沒變），讓偵測頁與防禦頁共用。
// 結果不在這裡保存：偵測頁與防禦頁各自把結果放在自己的記憶體（#52），不寫任何瀏覽器儲存。
//
// 回傳格式統一：成功 { ok: true, data }，失敗 { ok: false, error: "給使用者看的訊息" }。
(function (root) {
  "use strict";

  const AUDIO_EXT = ["wav", "ogg", "webm", "mp3", "m4a", "flac"];
  // 資源監控 CSV 至少要有這些欄位（比對標頭用，全部小寫）
  const WEBSITE_CSV_COLS = ["cpu total", "cpu package", "memory used", "memory", "gpu core", "gpu power", "upload speed", "download speed"];

  // ── 檔案處理 ──
  // 只讀檔案開頭一小段就能拿到標頭，不用整份讀進來
  function readCSVHeaderCols(file) {
    return new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => {
        const firstLine = (reader.result || "").split(/\r?\n/)[0] || "";
        resolve(firstLine.split(",").map((c) => c.trim().toLowerCase()));
      };
      reader.onerror = () => reject(reader.error);
      reader.readAsText(file.slice(0, 4096));
    });
  }
  function readFileText(file) {
    return new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(reader.result || "");
      reader.onerror = () => reject(reader.error);
      reader.readAsText(file);
    });
  }
  // 判斷檔案類型：音訊看副檔名；CSV 看內容（欄位標頭），不是只看 .csv 副檔名
  //   回傳 "keystroke"（音訊）／"keystroke-events"（按鍵事件 CSV）／"website"（資源 CSV）／"csv-unknown"／null
  async function classifyFile(file) {
    const ext = (file.name.split(".").pop() || "").toLowerCase();
    if (ext === "csv") {
      let cols = [];
      try { cols = await readCSVHeaderCols(file); } catch (_) { return "csv-unknown"; }
      if (cols.includes("seconds_elapsed") && cols.includes("key")) return "keystroke-events";
      if (WEBSITE_CSV_COLS.filter((c) => cols.includes(c)).length >= 4) return "website";
      return "csv-unknown";
    }
    if (AUDIO_EXT.includes(ext) || (file.type || "").startsWith("audio/")) return "keystroke";
    return null;
  }
  // 把 seconds_elapsed,key 的 CSV 轉成 /api/keystroke/predict 要的 events JSON 字串
  async function csvEventsFileToJSON(file) {
    const text = await readFileText(file);
    const events = [];
    text.split(/\r?\n/).filter((l) => l.trim() !== "").forEach((line, i) => {
      if (i === 0 && /seconds_elapsed/i.test(line)) return;   // 跳過標頭
      const parts = line.split(",");
      if (parts.length < 2) return;
      const sec = parseFloat(parts[0]);
      const key = parts[1].trim();
      if (!Number.isNaN(sec) && key) events.push([sec, key]);
    });
    return JSON.stringify(events);
  }

  // ── API 呼叫 ──
  async function callJson(url, init) {
    let res;
    try { res = await fetch(url, init); } catch (err) { return { ok: false, error: "請求失敗：" + err.message }; }
    let data;
    try { data = await res.json(); } catch (_) { return { ok: false, error: `伺服器回應 ${res.status}` }; }
    if (!data || !data.success) return { ok: false, error: (data && data.error) || `伺服器回應 ${res.status}` };
    return { ok: true, data };
  }

  // 上傳辨識
  function predictKeystrokeFile(file, eventsText) {
    const fd = new FormData();
    fd.append("file", file);
    if (eventsText) fd.append("events", eventsText);
    return callJson("/api/keystroke/predict", { method: "POST", body: fd });
  }
  function predictWebsiteFile(file) {
    const fd = new FormData();
    fd.append("file", file);
    return callJson("/api/website/predict", { method: "POST", body: fd });
  }

  // ── 一鍵錄製 ──
  // 錄的是「執行這個 Flask 伺服器的機器」上的麥克風、全域按鍵與系統資源（不是瀏覽器的 getUserMedia）。
  // session = { ksJobId, wbJobId, minutes }
  // source：哪一頁開始的（"detect"｜"defense"）。伺服器開始新錄製時，會立即刪掉同一頁的舊錄音。
  async function startRecording(minutes, source) {
    const session = { ksJobId: null, wbJobId: null, minutes };
    const errors = {};
    const json = { "Content-Type": "application/json" };
    const [mic, res] = await Promise.all([
      callJson("/api/keystroke/record/start", { method: "POST", headers: json, body: JSON.stringify({ source }) }),
      callJson("/api/website/record/start", { method: "POST", headers: json, body: JSON.stringify({ minutes, source }) }),
    ]);
    if (mic.ok) session.ksJobId = mic.data.job_id; else errors.ks = mic.error;
    if (res.ok) session.wbJobId = res.data.job_id; else errors.wb = res.error;
    return { session, micOk: mic.ok, resOk: res.ok, errors };
  }
  // 不論有沒有達標都要先停止伺服器端的錄製工作，釋放麥克風
  async function stopRecording(session) {
    const calls = [];
    if (session.ksJobId) calls.push(fetch(`/api/keystroke/record/stop/${session.ksJobId}`, { method: "POST" }).catch(() => {}));
    if (session.wbJobId) calls.push(fetch(`/api/website/record/stop/${session.wbJobId}`, { method: "POST" }).catch(() => {}));
    await Promise.all(calls);
  }
  // 等資源錄製收尾（done／stopped）。回傳 { error } 或 {}
  function waitResourceDone(session) {
    return new Promise((resolve) => {
      if (!session.wbJobId) { resolve({}); return; }
      const handle = setInterval(async () => {
        try {
          const res = await fetch(`/api/website/record/status/${session.wbJobId}`);
          const data = await res.json();
          if (!data.success) return;
          if (data.status === "done" || data.status === "stopped") { clearInterval(handle); resolve({}); }
          else if (data.status === "error") { clearInterval(handle); resolve({ error: data.error || "資源錄製發生錯誤" }); }
        } catch (_) { /* 忽略單次輪詢失敗 */ }
      }, 1000);
    });
  }
  // 錄完後兩邊同時辨識。hooks.onStart(kind)／hooks.onDone(kind, result) 讓畫面即時更新（kind: "ks"｜"wb"）。
  // 回傳 { ks, wb }：沒有對應的錄製工作就是 null；有的話是 { ok, data|error }，data 內含 jobId
  async function analyzeRecording(session, hooks) {
    hooks = hooks || {};
    const run = async (kind, url, jobId) => {
      if (!jobId) return null;
      if (hooks.onStart) hooks.onStart(kind);
      const r = await callJson(url, { method: "POST" });
      if (r.ok) r.data.jobId = jobId;
      if (hooks.onDone) hooks.onDone(kind, r);
      return r;
    };
    const [ks, wb] = await Promise.all([
      run("ks", `/api/keystroke/record/predict/${session.ksJobId}`, session.ksJobId),
      run("wb", `/api/website/record/predict/${session.wbJobId}`, session.wbJobId),
    ]);
    return { ks, wb };
  }

  // ── 錄音只暫存在伺服器記憶體（#54）──
  // 伺服器把錄音（WAV）、按鍵事件與資源紀錄只放在記憶體：辨識完 10 分鐘內自動刪除（下面是畫面用的同一個數字），
  // 使用者也可以立即刪除；重新整理或關掉網頁時，這一頁也會順手請伺服器刪掉（結果不保存，留著沒有用）。
  const RECORDING_RETAIN_MS = 10 * 60 * 1000;
  const jobsPayload = (jobs) => ({ ks_job_id: (jobs && jobs.ks) || null, wb_job_id: (jobs && jobs.wb) || null });
  // jobs = { ks, wb }（一鍵錄製的工作編號）。回傳 { ok } 或 { ok:false, error }
  function deleteRecording(jobs) {
    return callJson("/api/record/delete", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(jobsPayload(jobs)) });
  }
  // 離開網頁時用：不等回應（sendBeacon 在頁面關閉時也會送出）
  function deleteRecordingOnLeave(getJobs) {
    window.addEventListener("pagehide", () => {
      const jobs = getJobs();
      if (!jobs || (!jobs.ks && !jobs.wb)) return;
      const body = JSON.stringify(jobsPayload(jobs));
      try {
        if (navigator.sendBeacon && navigator.sendBeacon("/api/record/delete", new Blob([body], { type: "application/json" }))) return;
      } catch (_) { /* 退回 fetch */ }
      try { fetch("/api/record/delete", { method: "POST", headers: { "Content-Type": "application/json" }, body, keepalive: true }).catch(() => {}); } catch (_) { /* 算了 */ }
    });
  }
  // 下載伺服器上的錄音（WAV）或資源 CSV。用 fetch 取檔：錄音已經被刪除或過期時（HTTP 410）回 { gone: true }，
  // 讓畫面把連結收起來，不是把使用者帶到一個錯誤頁。
  async function downloadRecording(url, filename) {
    let r;
    try { r = await fetch(url, { headers: { Accept: "*/*" } }); } catch (err) { return { ok: false, error: "下載失敗：" + err.message }; }
    if (r.status === 410 || r.status === 404) return { ok: false, gone: true };
    if (!r.ok) return { ok: false, error: `伺服器回應 ${r.status}` };
    const href = URL.createObjectURL(await r.blob());
    const a = document.createElement("a"); a.href = href; a.download = filename;
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(href), 1000);
    return { ok: true };
  }

  // ── 結果不保存（#52）──
  // 偵測頁與防禦頁的結果只留在各自頁面的記憶體裡，重新整理就清空；這個檔案不寫任何瀏覽器儲存。
  // 舊版曾把結果備份到 sessionStorage 的 sca.state.v1：載入時把還留在使用者瀏覽器裡的舊資料刪掉。
  try { sessionStorage.removeItem("sca.state.v1"); } catch (_) { /* 儲存被停用就算了 */ }
  try { localStorage.removeItem("sca.state.v1"); } catch (_) { /* 同上 */ }

  // ── 下載報告 PDF（偵測頁、防禦頁共用）──
  // 只把這一頁目前的結果送給 /api/report/pdf 產生檔案、存到使用者電腦；伺服器不存這份內容。
  const REPORT_SITES = ["Chat", "Search", "Video", "Game"];
  const reportSite = (v) => (REPORT_SITES.includes(v) ? v : null);   // "skip"、空值都當作沒選
  async function downloadReportPdf(payload, filename) {
    const r = await fetch("/api/report/pdf", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) });
    if (!r.ok) {
      let m = `伺服器回應 ${r.status}`;
      try { const j = await r.json(); if (j && j.error) m = j.error; } catch (_) { /* 不是 JSON */ }
      throw new Error(m);
    }
    const url = URL.createObjectURL(await r.blob());
    const a = document.createElement("a"); a.href = url; a.download = filename;
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  root.SCA = root.SCA || {};
  root.SCA.engine = {
    AUDIO_EXT, WEBSITE_CSV_COLS,
    classifyFile, csvEventsFileToJSON,
    predictKeystrokeFile, predictWebsiteFile,
    startRecording, stopRecording, waitResourceDone, analyzeRecording,
    RECORDING_RETAIN_MS, deleteRecording, deleteRecordingOnLeave, downloadRecording,
    reportSite, downloadReportPdf,
  };
})(typeof window !== "undefined" ? window : globalThis);
