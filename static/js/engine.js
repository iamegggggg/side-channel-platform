// 偵測引擎：檔案分類、上傳辨識、一鍵錄製、輪詢——全部不碰畫面，只回傳結果。
// 邏輯從原本 script.js 的偵測段落搬過來（API 與流程沒變），讓偵測頁與防禦頁的「再次檢測」共用。
// 另外有一個結果暫存（SCA.store）：存在記憶體並備份到 sessionStorage（重新整理還在、關掉分頁就清掉）。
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
  async function startRecording(minutes) {
    const session = { ksJobId: null, wbJobId: null, minutes };
    const errors = {};
    const [mic, res] = await Promise.all([
      callJson("/api/keystroke/record/start", { method: "POST" }),
      callJson("/api/website/record/start", {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ minutes }),
      }),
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

  // ── 結果暫存 ──
  //   before：第一次偵測 { ks, wb, source: "record"|"upload", minutes, at }
  //   after：防禦後再次檢測（第二階段的防禦頁用）
  //   actualSite／actualSiteAfter：使用者自選的實際網站類別（"Chat"｜"Search"｜"Video"｜"Game"｜"skip"｜null）
  const store = (function () {
    const KEY = "sca.state.v1";
    const blank = () => ({ before: null, after: null, actualSite: null, actualSiteAfter: null });
    let state;
    try {
      const saved = JSON.parse(sessionStorage.getItem(KEY));
      state = saved && typeof saved === "object" ? Object.assign(blank(), saved) : blank();
    } catch (_) { state = blank(); }
    const listeners = [];
    function save() {
      try { sessionStorage.setItem(KEY, JSON.stringify(state)); } catch (_) { /* 容量不足或被停用：只留在記憶體 */ }
    }
    function emit() { listeners.forEach((fn) => { try { fn(state); } catch (_) { /* 不讓一個監聽者壞掉影響其他人 */ } }); }
    return {
      get: () => state,
      set(patch) { Object.assign(state, patch); save(); emit(); },
      clear() { state = blank(); save(); emit(); },
      subscribe(fn) { listeners.push(fn); },
    };
  })();

  root.SCA = root.SCA || {};
  root.SCA.engine = {
    AUDIO_EXT, WEBSITE_CSV_COLS,
    classifyFile, csvEventsFileToJSON,
    predictKeystrokeFile, predictWebsiteFile,
    startRecording, stopRecording, waitResourceDone, analyzeRecording,
  };
  root.SCA.store = store;
})(typeof window !== "undefined" ? window : globalThis);
