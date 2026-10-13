// ══════════════════════════════════════════
// 皮可（Pico）狀態機 + VN 對話框
// ══════════════════════════════════════════
const mascotEl = document.getElementById("mascot");
const dialogueTextEl = document.getElementById("dialogue-text");

let dialogueTypeHandle = null;

function typeDialogue(text) {
  if (!dialogueTextEl) return;
  if (dialogueTypeHandle) {
    clearInterval(dialogueTypeHandle);
    dialogueTypeHandle = null;
  }
  const prefersReduced = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (prefersReduced || text.length > 220) {
    dialogueTextEl.textContent = text;
    return;
  }
  let i = 0;
  dialogueTextEl.textContent = "";
  dialogueTypeHandle = setInterval(() => {
    i += 2;
    dialogueTextEl.textContent = text.slice(0, i);
    if (i >= text.length) {
      clearInterval(dialogueTypeHandle);
      dialogueTypeHandle = null;
    }
  }, 16);
}

// state: idle | listening | analyzing | thinking | success | error
function setMascot(state, text) {
  if (mascotEl) mascotEl.dataset.state = state;
  if (text) typeDialogue(text);
}

const IDLE_LINES = {
  home: "嗨，我是皮可！下面的卡片可以帶你直接跳到想玩的功能 ✦",
  detect: "把音訊或 CSV 交給我，我會自動判斷要跑哪個模組 ✦",
  defense: "點選右邊的防禦卡片，我來說明原理，也可以直接開關防禦機制 ✦",
  chat: "有任何資安問題都可以問我，我會盡量幫忙 ✦",
};

// ── Tab / choice-menu switching ──
const tabBtns = document.querySelectorAll(".choice-btn");
const panels = {
  home: document.getElementById("panel-home"),
  detect: document.getElementById("panel-detect"),
  defense: document.getElementById("panel-defense"),
};
function activateTab(tab) {
  if (!panels[tab]) return;
  tabBtns.forEach((b) => {
    const on = b.dataset.tab === tab;
    b.classList.toggle("active", on);
    b.setAttribute("aria-selected", on ? "true" : "false");
  });
  Object.keys(panels).forEach((k) => panels[k].classList.toggle("active", k === tab));
  setMascot("idle", IDLE_LINES[tab]);
  if (window.__pico) window.__pico.onTab(tab);   // 偵測／防禦顯示浮動皮可，其餘隱藏
}

tabBtns.forEach((btn) => {
  btn.addEventListener("click", () => activateTab(btn.dataset.tab));
});

// 左上角的 SCA Monitor 標誌：回到外層的介紹頁（landing，也就是網站根目錄）
const brandHome = document.getElementById("brand-home");
if (brandHome) {
  brandHome.addEventListener("click", () => { window.location.href = "/"; });
}

// ── 首頁功能方塊：點選後皮可在對話框介紹該功能，按右下角按鈕才跳轉 ──
const FEATURE_INFO = {
  detect: {
    label: "前往偵測 →",
    text: "「偵測」可以把音訊或系統資源 CSV 交給我，我會自動判斷該用哪個模組分析：打字聲音 → 鍵盤聲學辨識，還原你打的內容；CPU／GPU／網速等資料 → 資源旁通道辨識，猜出你在用哪個網站。也可以直接一鍵錄製，我幫你邊錄邊分析。",
  },
  defense: {
    label: "前往防禦 →",
    text: "「防禦」可以開關對應的防禦機制，打開後會自動執行防禦程式碼；點每張卡片的「說明原理」，我也會解釋這個防禦法是怎麼運作、為什麼有效。",
  },
};

const heroDynamicText = document.getElementById("hero-dynamic-text");
const heroGotoBtn = document.getElementById("hero-goto-btn");
const heroGotoLabel = document.getElementById("hero-goto-label");
const featureCards = document.querySelectorAll(".feature-card[data-goto]");
let heroGotoTab = null;

featureCards.forEach((card) => {
  card.addEventListener("click", () => {
    const info = FEATURE_INFO[card.dataset.goto];
    if (!info) return;
    heroDynamicText.textContent = info.text;
    heroGotoLabel.textContent = info.label;
    heroGotoBtn.hidden = false;
    heroGotoTab = card.dataset.goto;
    featureCards.forEach((c) => c.classList.remove("active"));
    card.classList.add("active");
  });
});

heroGotoBtn.addEventListener("click", () => {
  if (!heroGotoTab) return;
  const target = document.querySelector(`.choice-btn[data-tab="${heroGotoTab}"]`);
  if (target) target.click();
});

// 首頁「問題」卡片：聊天已整合到浮動皮可，點了直接打開浮動皮可（放大置中）
const featureAskBtn = document.getElementById("feature-ask");
if (featureAskBtn) {
  featureAskBtn.addEventListener("click", () => {
    if (window.__pico) window.__pico.openAsk();
  });
}

function fmtTimer(sec) {
  const m = Math.floor(sec / 60).toString().padStart(2, "0");
  const s = Math.floor(sec % 60).toString().padStart(2, "0");
  return `${m}:${s}`;
}

const AUDIO_EXT = ["wav", "ogg", "webm", "mp3", "m4a", "flac"];

// 只需要讀檔案開頭一小段就能拿到標頭，不用整份讀進來
function readCSVHeaderCols(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => {
      const text = reader.result || "";
      const firstLine = text.split(/\r?\n/)[0] || "";
      resolve(firstLine.split(",").map((c) => c.trim().toLowerCase()));
    };
    reader.onerror = () => reject(reader.error);
    reader.readAsText(file.slice(0, 4096));
  });
}

const WEBSITE_CSV_COLS = ["cpu total", "cpu package", "memory used", "memory", "gpu core", "gpu power", "upload speed", "download speed"];

// 判斷檔案類型：音訊看副檔名，CSV 改成看內容（欄位標頭），不是只看 .csv 副檔名
async function classifyFile(file) {
  const ext = (file.name.split(".").pop() || "").toLowerCase();
  if (ext === "csv") {
    let cols = [];
    try {
      cols = await readCSVHeaderCols(file);
    } catch (_) {
      return "csv-unknown";
    }
    if (cols.includes("seconds_elapsed") && cols.includes("key")) return "keystroke-events";
    const matchCount = WEBSITE_CSV_COLS.filter((c) => cols.includes(c)).length;
    if (matchCount >= 4) return "website";
    return "csv-unknown";
  }
  if (AUDIO_EXT.includes(ext) || file.type.startsWith("audio/")) return "keystroke";
  return null;
}

function readFileText(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result || "");
    reader.onerror = () => reject(reader.error);
    reader.readAsText(file);
  });
}

// 把「資料收集」分頁錄出來的 seconds_elapsed,key CSV 轉成 /api/keystroke/predict 要的 events JSON
async function csvEventsFileToJSON(file) {
  const text = await readFileText(file);
  const lines = text.split(/\r?\n/).filter((l) => l.trim() !== "");
  const events = [];
  lines.forEach((line, i) => {
    if (i === 0 && /seconds_elapsed/i.test(line)) return;   // 跳過標頭
    const parts = line.split(",");
    if (parts.length < 2) return;
    const sec = parseFloat(parts[0]);
    const key = parts[1].trim();
    if (!Number.isNaN(sec) && key) events.push([sec, key]);
  });
  return JSON.stringify(events);
}

// ══════════════════════════════════════════
// 合併上傳：自動判斷檔案類型分流
// ══════════════════════════════════════════
let ksFile = null;
let ksEventsFile = null;   // 鍵盤按鍵事件 CSV（seconds_elapsed,key），跟 ksFile 的音訊配對
let wbFile = null;

const detectDropzone = document.getElementById("detect-dropzone");
const detectInput = document.getElementById("detect-files");
const detectFilenames = document.getElementById("detect-filenames");
const detectRunBtn = document.getElementById("detect-run");
const detectStatus = document.getElementById("detect-status");

async function handleIncomingFiles(fileList) {
  const files = Array.from(fileList || []);
  let unknown = [];
  for (const f of files) {
    const kind = await classifyFile(f);
    if (kind === "website") wbFile = f;
    else if (kind === "keystroke") ksFile = f;
    else if (kind === "keystroke-events") ksEventsFile = f;
    else if (kind === "csv-unknown") unknown.push(`${f.name}（CSV 欄位看不出是按鍵事件還是資源監控資料）`);
    else unknown.push(f.name);
  }
  const parts = [];
  if (ksFile) parts.push(`🎧 ${ksFile.name}`);
  if (ksEventsFile) parts.push(`🗒️ ${ksEventsFile.name}`);
  if (wbFile) parts.push(`📊 ${wbFile.name}`);
  detectFilenames.textContent = parts.join("　");

  if (unknown.length) {
    detectStatus.textContent = `無法辨識檔案類型：${unknown.join(", ")}`;
    detectStatus.classList.add("err");
  } else {
    detectStatus.classList.remove("err");
    detectStatus.textContent = "";
  }

  if (ksFile && ksEventsFile) {
    setMascot("listening", `音訊「${ksFile.name}」跟按鍵事件「${ksEventsFile.name}」都收到了，這組可以算出準確率喔！`);
  } else if (ksFile && wbFile) {
    setMascot("listening", "音訊跟 CSV 都收到了！按下「開始辨識」我兩個模組一起跑。");
  } else if (ksFile) {
    setMascot("listening", `收到音訊「${ksFile.name}」了，這是鍵盤聲學辨識的資料。`);
  } else if (wbFile) {
    setMascot("listening", `收到 CSV「${wbFile.name}」了，這是資源旁通道辨識的資料。`);
  } else if (ksEventsFile) {
    setMascot("listening", `收到按鍵事件 CSV「${ksEventsFile.name}」了，再丟一段對應的音訊給我就能一起辨識。`);
  }
}

detectDropzone.addEventListener("click", () => detectInput.click());
detectInput.addEventListener("change", () => handleIncomingFiles(detectInput.files));
["dragover", "dragenter"].forEach((evt) =>
  detectDropzone.addEventListener(evt, (e) => {
    e.preventDefault();
    detectDropzone.classList.add("dragover");
    setMascot("listening", "感覺到訊號了，放開滑鼠把資料交給我吧！");
  })
);
["dragleave", "drop"].forEach((evt) =>
  detectDropzone.addEventListener(evt, (e) => { e.preventDefault(); detectDropzone.classList.remove("dragover"); })
);
detectDropzone.addEventListener("drop", (e) => {
  handleIncomingFiles(e.dataTransfer.files);
});

detectRunBtn.addEventListener("click", async () => {
  if (!ksFile && !wbFile) {
    detectStatus.textContent = "請先選擇音訊或 CSV 檔案，或用下方一鍵錄製";
    detectStatus.classList.add("err");
    setMascot("listening", "還沒收到資料喔，先拖一個檔案給我，或直接一鍵錄製吧！");
    return;
  }
  showDetectResultCard();
  const jobs = [];
  if (ksFile) {
    let eventsText = document.getElementById("ks-events").value.trim();
    if (ksEventsFile) {
      try {
        eventsText = await csvEventsFileToJSON(ksEventsFile);
      } catch (err) {
        detectStatus.textContent = "讀取按鍵事件 CSV 失敗：" + err.message;
        detectStatus.classList.add("err");
      }
    }
    jobs.push(submitKeystrokeFile(ksFile, eventsText));
  }
  if (wbFile) {
    jobs.push(submitWebsiteFile(wbFile));
  }
  Promise.allSettled(jobs);
});

// ══════════════════════════════════════════
// 階段式進度條（Analysis stage progress）── 移植自「有防禦機制」版
// ──────────────────────────────────────────
// 後端的辨識是「一次 POST、一次回結果」，中途不會回報進度，
// 所以這裡是依 pipeline 的真實階段自動往前推進：
//   - start()        開始跑，自動走到「最後一個處理階段」後停住轉圈等結果
//   - completeAll()  真正結果回來了 → 全部打勾、100%、稍後自動收合
//   - fail(msg)      出錯 → 停在目前階段並轉成紅色錯誤樣式
// 若之後想要「真・即時進度」，要改成 SSE/串流或加 job 狀態端點，再把
// 每個階段的完成時機接到伺服器回報上即可（這個元件的 API 不用改）。
// ══════════════════════════════════════════
class StageProgress {
  constructor(container, { title = "分析中…", stages = [] } = {}) {
    this.container = container;
    this.title = title;
    this.stages = stages;
    this.timer = null;
    this.active = -1;
    this.finished = false;
    this.hideHandle = null;
  }

  _build() {
    if (this.hideHandle) { clearTimeout(this.hideHandle); this.hideHandle = null; }
    this.container.classList.remove("is-error");
    this.container.innerHTML =
      '<div class="sp-head">' +
        '<span class="sp-title"></span>' +
        '<span class="sp-pct">0%</span>' +
      '</div>' +
      '<div class="sp-track"><span class="sp-bar"></span></div>' +
      '<ul class="sp-steps">' +
        this.stages.map((s) =>
          '<li class="sp-step"><span class="sp-mark">✓</span><span class="sp-label"></span></li>'
        ).join("") +
      '</ul>';
    this.barEl = this.container.querySelector(".sp-bar");
    this.pctEl = this.container.querySelector(".sp-pct");
    this.titleEl = this.container.querySelector(".sp-title");
    this.titleEl.textContent = this.title;
    this.stepEls = Array.from(this.container.querySelectorAll(".sp-step"));
    // 用 textContent 填標籤，避免任何注入疑慮
    this.stepEls.forEach((el, i) => { el.querySelector(".sp-label").textContent = this.stages[i]; });
  }

  _setWidth(pct) {
    this.barEl.style.width = pct + "%";
    this.pctEl.textContent = Math.round(pct) + "%";
  }

  _renderActive(i) {
    this.stepEls.forEach((el, idx) => {
      el.classList.toggle("is-done", idx < i);
      el.classList.toggle("is-active", idx === i);
    });
  }

  _stopAnim() {
    if (this.timer) { clearTimeout(this.timer); this.timer = null; }
    if (this.anim) { clearInterval(this.anim); this.anim = null; }
  }

  // 依目前百分比讓各階段的勾號逐一亮起（最後一個「完成」保留給 completeAll）
  _syncSteps(pct) {
    const proc = Math.max(this.stages.length - 1, 1);
    const idx = Math.min(Math.floor((pct / 100) * proc), proc - 1);
    this.active = idx;
    this._renderActive(idx);
  }

  start() {
    this.finished = false;
    this.active = -1;
    this._stopAnim();
    this._build();
    this.container.hidden = false;

    // 平滑、穩定地往上爬到約 90%，越接近上限每步增加越小（但一直在動、慢慢增加），
    // 真正的結果回來時再交給 completeAll() 平順補到 100%——
    // 避免舊版「前面一階一階慢慢跳、最後一次直接跳到底」的觀感。
    const CAP = 90;
    let pct = 0;
    this._setWidth(0);
    this._syncSteps(0);
    this.anim = setInterval(() => {
      if (this.finished) return;
      const remaining = CAP - pct;
      const inc = Math.max(remaining * 0.012, 0.18);
      pct = Math.min(pct + inc, CAP);
      this._setWidth(pct);
      this._syncSteps(pct);
    }, 60);
  }

  completeAll() {
    this.finished = true;
    this._stopAnim();
    if (!this.stepEls) return;
    // 從目前寬度平順補到 100%，而不是瞬間跳到底
    let pct = parseFloat(this.barEl.style.width) || 0;
    const finish = setInterval(() => {
      pct = Math.min(pct + Math.max((100 - pct) * 0.25, 1.5), 100);
      this._setWidth(pct);
      if (pct >= 100) {
        clearInterval(finish);
        this.stepEls.forEach((el) => { el.classList.remove("is-active"); el.classList.add("is-done"); });
        this.titleEl.textContent = "完成 ✓";
        this.hideHandle = setTimeout(() => {
          if (this.finished && !this.container.classList.contains("is-error")) {
            this.container.hidden = true;
          }
        }, 1100);
      }
    }, 30);
  }

  fail(msg) {
    this.finished = true;
    this._stopAnim();
    if (this.hideHandle) { clearTimeout(this.hideHandle); this.hideHandle = null; }
    if (!this.container.hidden && this.stepEls) {
      this.container.classList.add("is-error");
      const cur = Math.max(this.active, 0);
      this.stepEls.forEach((el, idx) => {
        el.classList.toggle("is-active", idx === cur);
        el.classList.toggle("is-done", idx < cur);
      });
      this.titleEl.textContent = msg || "分析失敗";
      this.pctEl.textContent = "";
    }
  }
}

const KS_STAGES = ["上傳音訊", "解碼與切割按鍵片段", "CNN 聲學辨識（模組一）", "模糊比對修正（模組二）", "LLM 語意還原（模組三）", "完成"];
const WB_STAGES = ["上傳 CSV", "解析特徵（FFT／統計）", "建立時間窗", "模型比對辨識", "完成"];

const ksProgress = new StageProgress(document.getElementById("ks-progress"), {
  title: "鍵盤聲學辨識中…",
  stages: KS_STAGES,
});
const wbProgress = new StageProgress(document.getElementById("wb-progress"), {
  title: "資源旁通道辨識中…",
  stages: WB_STAGES,
});

// ══════════════════════════════════════════
// 模組一：鍵盤聲學辨識（提交與渲染）
// ══════════════════════════════════════════
const ksEmpty = document.getElementById("ks-empty");
const ksResult = document.getElementById("ks-result");

function buildKeystrokeEventsCSV(details) {
  const hasGroundTruth = details.some((d) => d.ground_truth !== undefined);
  const header = hasGroundTruth
    ? "time,predicted,confidence,ground_truth,correct"
    : "time,predicted,confidence";
  const rows = details.map((d) => {
    const base = [d.time, d.predicted, d.confidence];
    if (hasGroundTruth) base.push(d.ground_truth ?? "", d.correct ?? "");
    return base.join(",");
  });
  return [header, ...rows].join("\n");
}

let ksDownloadCsvUrl = null;

function renderKeystrokeResult(data, jobId) {
  const gtRow = document.getElementById("ks-groundtruth-row");
  if (data.ground_truth) {
    document.getElementById("ks-groundtruth").textContent = data.ground_truth;
    gtRow.hidden = false;
  } else {
    gtRow.hidden = true;
  }
  document.getElementById("ks-raw").textContent = data.raw_prediction || "(空)";
  document.getElementById("ks-mod2").textContent = data.after_module2 || "(空)";
  document.getElementById("ks-final").textContent = data.corrected || "(空)";
  document.getElementById("ks-meta").innerHTML =
    `<span><span class="k">Module 2</span> ${data.module2_enabled ? "啟用" : "未啟用"}</span>` +
    `<span><span class="k">Module 3 (LLM)</span> ${data.module3_enabled ? "啟用" : "未啟用（需設定 HF_TOKEN）"}</span>`;
  document.getElementById("ks-json").textContent = JSON.stringify(data.details, null, 2);
  ksEmpty.hidden = true;
  ksResult.hidden = false;

  // ── 下載連結：按鍵事件 CSV 一定有，錄音音檔只有「一鍵錄製」（伺服器端錄音工作）才有 ──
  if (ksDownloadCsvUrl) URL.revokeObjectURL(ksDownloadCsvUrl);
  const csvText = buildKeystrokeEventsCSV(data.details || []);
  const csvBlob = new Blob([csvText], { type: "text/csv" });
  ksDownloadCsvUrl = URL.createObjectURL(csvBlob);
  const csvLink = document.getElementById("ks-download-csv");
  csvLink.href = ksDownloadCsvUrl;
  csvLink.download = "keystroke_events.csv";

  const audioLink = document.getElementById("ks-download-audio");
  if (jobId) {
    audioLink.href = `/api/keystroke/record/download/${jobId}`;
    audioLink.download = `keystroke_record_${jobId}.wav`;
    audioLink.hidden = false;
  } else {
    audioLink.hidden = true;
  }
  document.getElementById("ks-download-row").hidden = false;

  ksData = { ...data, jobId: jobId || null };
  updateMergedResult();
}

let mod1Busy = false;
let mod2Busy = false;

// ── 合併結果卡片：進度條 + 一行結果 + 下載 ──
let ksData = null; // 最近一次成功的鍵盤聲學結果（含 jobId）
let wbData = null; // 最近一次成功的資源旁通道結果（含 jobId）

const detectProgressFill = document.getElementById("detect-progress-fill");
// 偵測結果卡：開始偵測（上傳辨識或一鍵錄製）前先隱藏，開始後才顯示
const detectResultCard = document.getElementById("detect-result-card");
function showDetectResultCard() { if (detectResultCard) detectResultCard.hidden = false; }
const detectResultLine = document.getElementById("detect-result-line");
const detectDownloadBtn = document.getElementById("detect-download-btn");

function updateDetectProgress() {
  const busy = mod1Busy || mod2Busy;
  detectProgressFill.classList.toggle("busy", busy);
  if (!busy) {
    detectProgressFill.style.width = (ksData || wbData) ? "100%" : "0%";
  }
}

function updateMergedResult() {
  const ksText = ksData ? (ksData.corrected || ksData.raw_prediction) : null;
  const wbText = wbData ? wbData.site.label : null;
  const escHtml = (s) => String(s).replace(/[&<>"]/g, (c) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const hl = (s) => `<strong class="rl-hl">${escHtml(s)}</strong>`;

  if (ksText && wbText) {
    detectResultLine.innerHTML = `在使用 ${hl(wbText)}，輸入 ${hl(ksText)}`;
  } else if (wbText) {
    detectResultLine.innerHTML = `目前偵測到在使用 ${hl(wbText)}`;
  } else if (ksText) {
    detectResultLine.innerHTML = `偵測到輸入 ${hl(ksText)}`;
  } else {
    detectResultLine.textContent = "尚未有辨識結果，上傳資料或按下方一鍵錄製開始吧。";
  }
  detectDownloadBtn.disabled = !(ksData || wbData);
  updateDetectProgress();
}

// 下載辨識報告：把最近一次的辨識結果送到伺服器，產生 2 頁 PDF
//   P1：詳細結果分析（模組一鍵盤聲學 + 模組二資源旁通道）
//   P2：防禦機制建議書
detectDownloadBtn.addEventListener("click", async () => {
  if (!(ksData || wbData)) return;
  const payload = {
    generated_at: new Date().toISOString(),
    keystroke: ksData || null,
    website: wbData || null,
  };
  const originalLabel = detectDownloadBtn.textContent;
  detectDownloadBtn.disabled = true;
  detectDownloadBtn.textContent = "產生報告中…";
  try {
    const res = await fetch("/api/report/pdf", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (!res.ok) {
      let msg = `伺服器回應 ${res.status}`;
      try { const j = await res.json(); if (j && j.error) msg = j.error; } catch (e) { /* 非 JSON 回應 */ }
      throw new Error(msg);
    }
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "pico_analysis_report.pdf";
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    detectStatus.classList.remove("err");
    setMascot("success", "辨識報告好了！P1 是詳細結果分析，P2 是防禦機制建議書。");
  } catch (err) {
    detectStatus.textContent = "產生報告失敗：" + err.message;
    detectStatus.classList.add("err");
    setMascot("error", `產生報告時出了點問題：${err.message}`);
  } finally {
    detectDownloadBtn.textContent = originalLabel;
    detectDownloadBtn.disabled = !(ksData || wbData);
  }
});

async function submitKeystrokeFile(file, eventsText) {
  mod1Busy = true;
  updateDetectProgress();
  detectRunBtn.disabled = true;
  ksProgress.start();
  setMascot("analyzing", "分析中…CNN 正在辨識每個按鍵的聲音特徵。");

  const fd = new FormData();
  fd.append("file", file);
  if (eventsText) fd.append("events", eventsText);

  try {
    const res = await fetch("/api/keystroke/predict", { method: "POST", body: fd });
    const data = await res.json();
    if (!data.success) {
      ksProgress.fail("辨識失敗，請看下方訊息");
      detectStatus.textContent = "模組一錯誤：" + data.error;
      detectStatus.classList.add("err");
      setMascot("error", `咦，鍵盤聲學辨識出了點問題：${data.error}`);
      return;
    }
    ksProgress.completeAll();
    renderKeystrokeResult(data);
    const finalText = data.corrected || data.raw_prediction || "(空)";
    if (!mod2Busy) {
      setMascot("success", `辨識完成！我覺得你打的是：「${finalText}」`);
    }
  } catch (err) {
    ksProgress.fail("請求失敗");
    detectStatus.textContent = "模組一請求失敗：" + err.message;
    detectStatus.classList.add("err");
    setMascot("error", `請求好像失敗了：${err.message}`);
  } finally {
    mod1Busy = false;
    updateDetectProgress();
    detectRunBtn.disabled = false;
  }
}

// ══════════════════════════════════════════
// 模組二：資源旁通道網站辨識（提交與渲染）
// ══════════════════════════════════════════
const wbEmpty = document.getElementById("wb-empty");
const wbResult = document.getElementById("wb-result");

function renderWebsiteResult(data, jobId) {
  document.getElementById("wb-label").textContent = data.site.label;
  document.getElementById("wb-conf").textContent = `信心 ${(data.site.confidence * 100).toFixed(1)}%`;

  document.getElementById("wb-meta").innerHTML = `<span><span class="k">來源</span> ${data.file}</span>`;
  wbEmpty.hidden = true;
  wbResult.hidden = false;

  // ── 下載連結：只有「一鍵錄製」（伺服器端即時取樣）才有 CSV 可以下載；
  //    手動上傳的 CSV 本來就在使用者電腦上，不需要再提供下載 ──
  const downloadRow = document.getElementById("wb-download-row");
  if (jobId) {
    document.getElementById("wb-download-csv").href = `/api/website/record/download/${jobId}`;
    document.getElementById("wb-download-csv").download = `website_record_${jobId}.csv`;
    downloadRow.hidden = false;
  } else {
    downloadRow.hidden = true;
  }

  wbData = { ...data, jobId: jobId || null };
  updateMergedResult();
}

async function submitWebsiteFile(file) {
  mod2Busy = true;
  updateDetectProgress();
  detectRunBtn.disabled = true;
  wbProgress.start();
  setMascot("analyzing", "分析中…我在比對 CPU / 記憶體 / GPU / 網速的模式。");

  const fd = new FormData();
  fd.append("file", file);

  try {
    const res = await fetch("/api/website/predict", { method: "POST", body: fd });
    const data = await res.json();
    if (!data.success) {
      wbProgress.fail("辨識失敗，請看下方訊息");
      detectStatus.textContent = "模組二錯誤：" + data.error;
      detectStatus.classList.add("err");
      setMascot("error", `咦，資源旁通道辨識出了點問題：${data.error}`);
      return;
    }
    wbProgress.completeAll();
    renderWebsiteResult(data);
    if (!mod1Busy) {
      setMascot("success", `分析完成！根據資源使用模式，我猜你在用：「${data.site.label}」（信心 ${(data.site.confidence * 100).toFixed(1)}%）`);
    }
  } catch (err) {
    wbProgress.fail("請求失敗");
    detectStatus.textContent = "模組二請求失敗：" + err.message;
    detectStatus.classList.add("err");
    setMascot("error", `請求好像失敗了：${err.message}`);
  } finally {
    mod2Busy = false;
    updateDetectProgress();
    detectRunBtn.disabled = false;
  }
}

// ══════════════════════════════════════════
// 一鍵錄製：同時錄音訊（麥克風）＋ 系統資源
// ══════════════════════════════════════════
const recBtn = document.getElementById("rec-btn");
const recLabel = document.getElementById("rec-btn-label");
const recTimer = document.getElementById("rec-timer");
const recMinutesInput = document.getElementById("rec-minutes");

// -- 伺服器端麥克風錄音（供模組一使用，跟 recorder_keyboard.py 同一套 sounddevice 方式）--
// 錄的是「執行這個 Flask 伺服器的機器」上的麥克風，不是瀏覽器的 getUserMedia，
// 所以不會跳瀏覽器麥克風權限視窗，但第一次執行可能需要允許終端機/Python 存取麥克風
// （尤其 Mac 要在「系統設定 > 隱私權與安全性 > 麥克風」允許）。
let ksJobId = null;

async function startMicRecording() {
  try {
    const res = await fetch("/api/keystroke/record/start", { method: "POST" });
    const data = await res.json();
    if (!data.success) {
      detectStatus.textContent = "模組一錄音啟動失敗：" + data.error;
      detectStatus.classList.add("err");
      return false;
    }
    ksJobId = data.job_id;
    return true;
  } catch (err) {
    detectStatus.textContent = "模組一請求失敗：" + err.message;
    detectStatus.classList.add("err");
    return false;
  }
}

async function stopMicRecording() {
  if (!ksJobId) return;
  try { await fetch(`/api/keystroke/record/stop/${ksJobId}`, { method: "POST" }); } catch (err) { /* ignore */ }
}

async function finishMicRecording() {
  if (!ksJobId) return;
  const jobId = ksJobId;
  mod1Busy = true;
  updateDetectProgress();
  ksProgress.start();
  try {
    const res = await fetch(`/api/keystroke/record/predict/${jobId}`, { method: "POST" });
    const data = await res.json();
    if (!data.success) {
      ksProgress.fail("辨識失敗，請看下方訊息");
      detectStatus.textContent = "模組一錯誤：" + data.error;
      detectStatus.classList.add("err");
      setMascot("error", `咦，鍵盤聲學辨識出了點問題：${data.error}`);
      return;
    }
    ksProgress.completeAll();
    renderKeystrokeResult(data, jobId);
    const finalText = data.corrected || data.raw_prediction || "(空)";
    if (data.warning) {
      detectStatus.textContent = "⚠️ " + data.warning;
      detectStatus.classList.add("err");
      setMascot("error", `⚠️ ${data.warning}`);
    } else if (!mod2Busy) {
      setMascot("success", `辨識完成！我覺得你打的是：「${finalText}」`);
    }
  } catch (err) {
    ksProgress.fail("請求失敗");
    detectStatus.textContent = "模組一請求失敗：" + err.message;
    detectStatus.classList.add("err");
    setMascot("error", `請求好像失敗了：${err.message}`);
  } finally {
    ksJobId = null;
    mod1Busy = false;
    updateDetectProgress();
  }
}

// -- 伺服器端系統資源錄製（供模組二使用）--
let wbJobId = null;

async function startResourceRecording(minutes) {
  try {
    const res = await fetch("/api/website/record/start", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ minutes }),
    });
    const data = await res.json();
    if (!data.success) {
      detectStatus.textContent = "模組二錯誤：" + data.error;
      detectStatus.classList.add("err");
      return false;
    }
    wbJobId = data.job_id;
    return true;
  } catch (err) {
    detectStatus.textContent = "模組二請求失敗：" + err.message;
    detectStatus.classList.add("err");
    return false;
  }
}

async function stopResourceRecording() {
  if (!wbJobId) return;
  try { await fetch(`/api/website/record/stop/${wbJobId}`, { method: "POST" }); } catch (err) { /* ignore */ }
}

function pollResourceUntilDone() {
  return new Promise((resolve) => {
    const handle = setInterval(async () => {
      if (!wbJobId) { clearInterval(handle); resolve(); return; }
      try {
        const res = await fetch(`/api/website/record/status/${wbJobId}`);
        const data = await res.json();
        if (!data.success) return;
        if (data.status === "done" || data.status === "stopped") {
          clearInterval(handle);
          resolve();
        } else if (data.status === "error") {
          clearInterval(handle);
          detectStatus.textContent = "模組二錄製發生錯誤：" + data.error;
          detectStatus.classList.add("err");
          resolve();
        }
      } catch (err) { /* 忽略單次輪詢失敗 */ }
    }, 1000);
  });
}

async function finishResourceRecording() {
  if (!wbJobId) return;
  const jobId = wbJobId;
  mod2Busy = true;
  updateDetectProgress();
  wbProgress.start();
  try {
    const res = await fetch(`/api/website/record/predict/${jobId}`, { method: "POST" });
    const data = await res.json();
    if (!data.success) {
      wbProgress.fail("辨識失敗，請看下方訊息");
      detectStatus.textContent = "模組二錯誤：" + data.error;
      detectStatus.classList.add("err");
      return;
    }
    wbProgress.completeAll();
    renderWebsiteResult(data, jobId);
  } catch (err) {
    wbProgress.fail("請求失敗");
    detectStatus.textContent = "模組二請求失敗：" + err.message;
    detectStatus.classList.add("err");
  } finally {
    wbJobId = null;
    mod2Busy = false;
    updateDetectProgress();
  }
}

// -- 合併控制 --
let combinedRecording = false;
let combinedTimerHandle = null;
let combinedAutoStopHandle = null;
let combinedStart = 0;
let combinedDurationSec = 60;
let recStarting = false;  // 正在啟動錄製（等待伺服器回應）中，用來防止重複點擊

async function startCombinedRecording() {
  if (recStarting || combinedRecording) return;  // 防止重複點擊造成重複啟動
  recStarting = true;
  // 點下去立刻給回饋，避免等待伺服器回應的空窗期看起來像「沒反應」
  recBtn.disabled = true;
  recBtn.classList.add("starting");
  recLabel.textContent = "啟動中…";
  detectStatus.classList.remove("err");
  detectStatus.textContent = "正在啟動錄製…";

  const minutes = Math.max(parseFloat(recMinutesInput.value) || 1, 0.5);
  combinedDurationSec = minutes * 60;

  let micOk = false, resOk = false;
  try {
    micOk = await startMicRecording();
    resOk = await startResourceRecording(minutes);
  } catch (err) {
    detectStatus.textContent = "啟動錄製時發生錯誤：" + err.message;
    detectStatus.classList.add("err");
  }

  if (!micOk && !resOk) {
    setMascot("error", "麥克風跟系統資源錄製都啟動失敗了，看看下面的錯誤訊息。可以稍等一下再按一次。");
    // 還原按鈕，讓使用者可以重試
    recBtn.disabled = false;
    recBtn.classList.remove("starting");
    recLabel.textContent = "開始一鍵錄製";
    recStarting = false;
    return;
  }

  showDetectResultCard();
  combinedRecording = true;
  recStarting = false;
  recBtn.disabled = false;
  recBtn.classList.remove("starting");
  combinedStart = Date.now();
  detectProgressFill.classList.remove("busy");
  detectProgressFill.style.width = "0%";
  recBtn.classList.add("recording");
  recBtn.blur();  // 讓按鈕失焦，避免打字時按到空白鍵被瀏覽器當成「點擊此按鈕」而停止錄製
  recLabel.textContent = "停止並辨識";
  detectStatus.textContent = micOk && resOk
    ? "錄製中（音訊＋系統資源同時進行）…"
    : micOk
      ? "錄製中（只有音訊，系統資源啟動失敗）…"
      : "錄製中（只有系統資源，麥克風啟動失敗）…";
  setMascot("listening", "一鍵錄製中！我同時聽打字聲音、也在看系統資源用量。");

  combinedTimerHandle = setInterval(() => {
    const rawElapsed = (Date.now() - combinedStart) / 1000;
    // 顯示與進度都夾在設定時間內；一旦到時間就立刻停止，不會再繼續往上跳
    const elapsed = Math.min(rawElapsed, combinedDurationSec);
    recTimer.textContent = `${fmtTimer(elapsed)} / ${fmtTimer(combinedDurationSec)}`;
    const pct = Math.min(100, (elapsed / combinedDurationSec) * 100);
    detectProgressFill.classList.remove("busy");
    detectProgressFill.style.width = pct + "%";
    if (rawElapsed >= combinedDurationSec) {
      stopCombinedRecording();
    }
  }, 200);

  // 備援：即使分頁被瀏覽器節流導致計時器變慢，到時間也一定會停
  // （實務上多半由上面的計時器先觸發 stop）
  combinedAutoStopHandle = setTimeout(() => stopCombinedRecording(), combinedDurationSec * 1000 + 250);
}

async function stopCombinedRecording() {
  if (!combinedRecording) return;
  combinedRecording = false;
  if (combinedTimerHandle) clearInterval(combinedTimerHandle);
  if (combinedAutoStopHandle) clearTimeout(combinedAutoStopHandle);
  recBtn.classList.remove("recording");
  recLabel.textContent = "開始一鍵錄製";
  recBtn.disabled = true;  // 辨識期間先鎖住按鈕，避免在上一筆還在處理時又啟動新錄製

  // 這次實際錄了多久；計時器自動停止會有些微誤差，給一點容忍值
  const elapsedSec = (Date.now() - combinedStart) / 1000;
  const REACH_TOLERANCE = 0.75;
  const reachedTarget = elapsedSec >= (combinedDurationSec - REACH_TOLERANCE);

  try {
    // 不論有沒有達標，都先停止伺服器端的錄製工作，釋放麥克風
    await Promise.all([stopMicRecording(), stopResourceRecording()]);

    if (!reachedTarget) {
      // 未達要求時間：直接結束，不把資料丟進模型辨識（省去漫長等待）
      detectProgressFill.classList.remove("busy");
      detectProgressFill.style.width = "0%";
      const need = fmtTimer(combinedDurationSec);
      const got = fmtTimer(elapsedSec);
      detectStatus.textContent = `錄製資料未達要求時間（需 ${need}，實際只錄到 ${got}），已略過辨識，請重新錄製到設定時間。`;
      detectStatus.classList.add("err");
      setMascot("error", `這次只錄到 ${got}，還沒到設定的 ${need}，我就先不送去辨識囉～麻煩重錄到時間再試一次！`);
      // 丟棄這次的工作，之後不會對它做辨識
      ksJobId = null;
      wbJobId = null;
      return;
    }

    // 有達標：照常跑辨識
    detectProgressFill.classList.add("busy");
    setMascot("analyzing", "錄製結束，兩邊資料都在整理中…");
    detectStatus.textContent = "錄製結束，辨識中…";
    await pollResourceUntilDone();
    await Promise.all([finishMicRecording(), finishResourceRecording()]);
  } finally {
    recBtn.disabled = false;  // 不論成功或失敗都解鎖，讓使用者可再次錄製
  }
}

// 一鍵錄製・使用須知確認視窗
// recConsented 只存在記憶體中：同一次瀏覽同意一次後就不再跳出，
// 但重新整理網頁後變數重置，會再次要求確認。
let recConsented = false;
const consentScrim = document.getElementById("consent-scrim");
const consentAgreeBtn = document.getElementById("consent-agree");
const consentCancelBtn = document.getElementById("consent-cancel");

function openConsent() {
  if (!consentScrim) { startCombinedRecording(); return; }
  consentScrim.classList.add("show");
  consentScrim.setAttribute("aria-hidden", "false");
  if (consentAgreeBtn) consentAgreeBtn.focus();
}
function closeConsent() {
  if (!consentScrim) return;
  consentScrim.classList.remove("show");
  consentScrim.setAttribute("aria-hidden", "true");
}
if (consentAgreeBtn) {
  consentAgreeBtn.addEventListener("click", () => {
    recConsented = true;
    closeConsent();
    startCombinedRecording();
  });
}
if (consentCancelBtn) consentCancelBtn.addEventListener("click", closeConsent);
if (consentScrim) {
  // 點遮罩空白處關閉（視為尚未同意）
  consentScrim.addEventListener("click", (e) => {
    if (e.target === consentScrim) closeConsent();
  });
}
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape" && consentScrim && consentScrim.classList.contains("show")) closeConsent();
});

recBtn.addEventListener("click", () => {
  if (recStarting) return;  // 啟動中，忽略重複點擊
  if (combinedRecording) { stopCombinedRecording(); return; }
  if (!recConsented) { openConsent(); return; }
  startCombinedRecording();
});

// 保險：錄製中時，空白鍵／Enter 不要觸發這顆按鈕（避免打字時誤停錄製）
recBtn.addEventListener("keydown", (e) => {
  if (combinedRecording && (e.key === " " || e.code === "Space" || e.key === "Enter")) {
    e.preventDefault();
  }
});

// 錄製中時，避免空白鍵把整個頁面往下捲動（焦點不在輸入框時空白鍵預設會捲頁）
document.addEventListener("keydown", (e) => {
  if (!combinedRecording) return;
  const t = e.target;
  const typing = t && (t.tagName === "INPUT" || t.tagName === "TEXTAREA" || t.isContentEditable);
  if (!typing && (e.key === " " || e.code === "Space")) {
    e.preventDefault();
  }
});

// ══════════════════════════════════════════
// Module 3：問皮可問題（LLM 聊天）── 共用邏輯，
// 「問皮可問題」分頁跟「皮可偵測」左側迷你聊天室都用這套
// ══════════════════════════════════════════
// 皮可「思考中」等待語（輪播），讓送出到回覆之間的空白不再乾等
const PICO_WAIT_LINES = [
  "皮可正在思考…🤔",
  "翻閱資安筆記中…📖",
  "掃描旁通道知識庫…🔍",
  "整理答案中，再等皮可一下…",
  "動動腦，快好了…💡",
];

// 防禦說明文字（之後要換文字，或改成呼叫 /api/chat/ask 自動生成，都只改這裡）
const DEFENSE_INFO = {
  A: { title: "防禦 A · 打字聲遮蔽", explanation: "鍵盤聲學攻擊是靠每個按鍵獨特的敲擊聲來反推你打了什麼字。防禦 A 用全域鍵盤鉤子監聽按鍵（不記錄按了什麼鍵、不寫檔），每次按鍵就從 1007 個誘餌音池隨機挑幾個從喇叭播出，混入攻擊者錄到的音訊、讓他的 CNN 誤判。離線實驗：端到端字元準確率 96%→ 19%、整句完全還原 48%→ 0%。作用在執行本網站的電腦上（本機執行時即你的電腦），記得開喇叭 🔊" },
  B: { title: "防禦 B · 資源掩護雜訊", explanation: "資源旁通道攻擊是觀察 CPU／記憶體／GPU／網速的使用模式，來指認你正在用哪個網站或 App。防禦 B 在背景製造隨機、非週期性的假負載（CPU、記憶體、網路），把真實使用模式蓋掉、拉平不同網站的特徵差異，讓分類模型準確率下降。觸發間隔都是隨機抽樣、沒有固定週期（避免被 FFT 頻譜分析濾掉）；強度可選 low／medium／high。作用在執行本網站的電腦上。" },
  C: { title: "防禦 C · 完整系統級防禦（App 獨享）", explanation: "瀏覽器裡的體驗版只保護得到網頁這一層。防禦 C 是完整版的桌面 App，能跨所有程式做全域防護：全系統的誘餌鍵盤聲＋FFT 帶通遮蔽、記憶體與網路掩護工作、以及 CPU 突波保護。因為要存取系統層級的資源，瀏覽器做不到，所以是 App 獨享、需要下載安裝 🔒" },
};

// ══════════════════════════════════════════
// 浮動皮可（Floating Pico）：偵測／防禦頁共用的客服式聊天
//   - 右下角漂浮小皮可 + 思考泡泡；點開彈出對話框（可放大置中）
//   - 沿用 /api/chat/ask、常見問題按鈕、打字動畫
//   - 偵測頁：對話框帶「＋」附加檔案給右側辨識
//   - 防禦頁：卡片「說明原理」→ 顯示在皮可頭上的泡泡（開著時直接進對話）
// ══════════════════════════════════════════
(function setupFloatingPico() {
  const dock = document.getElementById("pico-dock");
  const panel = document.getElementById("pico-panel");
  if (!dock || !panel) return;
  const launch = document.getElementById("pico-launch");
  const bubble = document.getElementById("pico-bubble");
  const pbody = document.getElementById("pico-body");
  const form = document.getElementById("pico-form");
  const input = document.getElementById("pico-input");
  const sendBtn = document.getElementById("pico-send");
  const plusBtn = document.getElementById("pico-plus");
  const closeBtn = document.getElementById("pico-close");
  const expandBtn = document.getElementById("pico-expand");
  const ndot = document.getElementById("pico-ndot");
  const scrim = document.getElementById("pico-scrim");
  const avatarEl = panel.querySelector(".pico-panel-avatar");

  let ctx = "detect";
  let history = [];
  let started = false;
  const pending = [];
  let waitTimer = null, waitBubble = null;

  const DEFBUBBLE = {
    detect: '有任何問題<br>都可以<b>問我！</b>',
    defense: '點擊說明原理<br>我來<b>解答！</b>',
    ask: '有問題<br>都可以<b>問我！</b>',
  };
  const EMPTY = {
    detect: '有任何問題都可以直接問皮可，<br>或按下面的「＋」附加檔案給右邊辨識 ✦',
    defense: '點選右邊的防禦卡片，皮可會自動說明原理；<br>也可以直接在下面問問題 ✦',
    ask: '有任何資安問題都可以問皮可，<br>點下面的常見問題或直接輸入吧 ✦',
  };
  const SUGGEST = [
    ["這個網站在做什麼？", "這個網站是做什麼的？"],
    ["怎麼開始？要傳什麼？", "我要怎麼開始使用？需要上傳什麼檔案？"],
    ["什麼是旁通道攻擊？", "什麼是旁通道攻擊？可以用簡單的方式說明嗎？"],
    ["我要怎麼防禦？", "我要怎麼保護自己？網站上的防禦 A、B、C 差在哪？"],
    ["辨識報告怎麼看？", "辨識報告要怎麼看？裡面的準確率和 BLEU 是什麼意思？"],
    ["這樣做合法嗎？", "使用這個平台合法嗎？會不會侵犯隱私？"],
  ];

  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const isOpen = () => !panel.classList.contains("hidden");

  function resetBubble() {
    bubble.className = "pico-bubble";
    bubble.innerHTML = DEFBUBBLE[ctx] + '<span class="pd1"></span><span class="pd2"></span>';
  }
  // 常見問題：從後端 /api/chat/faq 拿預寫答案，按下去不會呼叫 Gemini。
  // FAQ === null 表示還沒載入；FAQ === [] 表示載不到，這時退回舊的 SUGGEST + LLM 模式。
  let FAQ = null;

  async function loadFaq() {
    if (FAQ !== null) return FAQ;
    try {
      const res = await fetch("/api/chat/faq");
      const data = await res.json();
      FAQ = (data && data.success && Array.isArray(data.faq) && data.faq.length) ? data.faq : [];
    } catch (err) {
      FAQ = [];
    }
    return FAQ;
  }

  function chipsHTML() {
    let h = '<div class="chat-suggest" id="pico-chips" aria-label="常見問題"><span class="chat-suggest-label">常見問題</span>';
    if (FAQ && FAQ.length) {
      FAQ.forEach((f) => { h += '<button type="button" data-faq="' + esc(f.id) + '">' + esc(f.label) + "</button>"; });
    } else {
      SUGGEST.forEach((s) => { h += '<button type="button" data-q="' + esc(s[1]) + '">' + esc(s[0]) + "</button>"; });
    }
    return h + "</div>";
  }
  function renderEmpty() {
    pbody.innerHTML = '<div class="pico-empty" id="pico-empty">' + EMPTY[ctx] + "</div>" + chipsHTML();
    if (FAQ === null) {
      // 第一次打開：先當場用 SUGGEST 畫出來，FAQ 回來再換成正式的
      loadFaq().then(() => {
        const c = document.getElementById("pico-chips");
        if (c && FAQ && FAQ.length) c.outerHTML = chipsHTML();
      });
    }
  }
  function clearEmpty() {
    const e = document.getElementById("pico-empty"); if (e) e.remove();
    const c = document.getElementById("pico-chips"); if (c) c.remove();
  }

  function appendMsg(role, text) {
    started = true; clearEmpty();
    const b = document.createElement("div");
    b.className = "chat-msg " + (role === "user" ? "user" : role === "error" ? "error" : "pico");
    b.textContent = text;
    pbody.appendChild(b); pbody.scrollTop = pbody.scrollHeight;
    return b;
  }
  const appendPico = (t) => appendMsg("pico", t);

  function startWaiting() {
    waitBubble = document.createElement("div");
    waitBubble.className = "chat-msg pico typing";
    let idx = 0;
    const render = () => {
      waitBubble.innerHTML = '<span class="typing-dots"><i></i><i></i><i></i></span><span class="typing-text"></span>';
      waitBubble.querySelector(".typing-text").textContent = PICO_WAIT_LINES[idx % PICO_WAIT_LINES.length];
    };
    render(); pbody.appendChild(waitBubble); pbody.scrollTop = pbody.scrollHeight;
    waitTimer = setInterval(() => { idx += 1; render(); }, 1500);
    if (avatarEl) avatarEl.classList.add("pico-thinking");
  }
  function stopWaiting() {
    if (waitTimer) { clearInterval(waitTimer); waitTimer = null; }
    if (waitBubble) { waitBubble.remove(); waitBubble = null; }
    if (avatarEl) avatarEl.classList.remove("pico-thinking");
  }

  async function ask(question) {
    if (!question) return;
    appendMsg("user", question);
    input.value = ""; input.style.height = "auto";
    input.disabled = true; sendBtn.disabled = true;
    setMascot("thinking", "讓我想一下這個資安問題…");
    startWaiting();
    try {
      const res = await fetch("/api/chat/ask", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question, history }),
      });
      const data = await res.json();
      stopWaiting();
      if (!data.success) {
        appendMsg("error", data.error || "皮可暫時回答不出來。");
        setMascot("error", "咦，我暫時回答不出來，看看訊息。");
        return;
      }
      history.push({ role: "user", content: question });
      history.push({ role: "assistant", content: data.answer });
      if (history.length > 16) history = history.slice(-16);
      appendMsg("pico", data.answer);
      setMascot("success", "回答好囉！");
    } catch (err) {
      stopWaiting();
      appendMsg("error", "請求失敗：" + err.message);
      setMascot("error", `請求好像失敗了：${err.message}`);
    } finally {
      input.disabled = false; sendBtn.disabled = false; input.focus();
    }
  }

  // 預寫答案：完全不發請求給 LLM，但保留打字動畫與對話歷史，接下去追問才接得上話。
  function answerFaq(id) {
    const item = (FAQ || []).find((f) => f.id === id);
    if (!item) return false;

    appendMsg("user", item.question);
    setMascot("thinking", "這題皮可筆記裏有！");
    startWaiting();

    const reduced = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    setTimeout(() => {
      stopWaiting();
      appendMsg("pico", item.answer);
      history.push({ role: "user", content: item.question });
      history.push({ role: "assistant", content: item.answer });
      if (history.length > 16) history = history.slice(-16);
      setMascot("success", "這是皮可筆記裏的常見問題，没有用到 AI 額度 ✦");
      input.focus();
    }, reduced ? 0 : 420);

    return true;
  }

  function flushPending() { while (pending.length) appendPico(pending.shift()); }

  function openPanel() {
    dock.classList.add("away");
    ndot.style.display = "none";
    panel.classList.remove("hidden", "closing");
    panel.style.animation = "none"; void panel.offsetWidth; panel.style.animation = "";
    if (!started) renderEmpty();
    flushPending();
    if (panel.classList.contains("big")) scrim.classList.add("show");
    resetBubble();
    setTimeout(() => input.focus(), 300);
  }
  function closePanel() {
    panel.classList.add("closing"); scrim.classList.remove("show");
    setTimeout(() => {
      panel.classList.add("hidden");
      panel.classList.remove("closing", "big");
      dock.classList.remove("away");
    }, 250);
  }

  function showBubbleExplain(title, body) {
    bubble.className = "pico-bubble explain";
    bubble.innerHTML =
      '<span class="pico-bx" id="pico-bx">&times;</span>' +
      '<span class="pico-btitle">' + esc(title) + "</span>" +
      esc(body) +
      '<span class="pico-bmore">想深入問？點我打開對話框 →</span>' +
      '<span class="pd1"></span><span class="pd2"></span>';
    launch.classList.remove("react"); void launch.offsetWidth; launch.classList.add("react");
    pending.push("【" + title + "】" + body);
    const bx = document.getElementById("pico-bx");
    if (bx) bx.addEventListener("click", (ev) => { ev.stopPropagation(); resetBubble(); });
  }

  launch.addEventListener("click", openPanel);
  bubble.addEventListener("click", openPanel);
  closeBtn.addEventListener("click", closePanel);
  expandBtn.addEventListener("click", () => {
    panel.classList.toggle("big");
    scrim.classList.toggle("show", panel.classList.contains("big"));
  });
  scrim.addEventListener("click", () => { panel.classList.remove("big"); scrim.classList.remove("show"); });
  form.addEventListener("submit", (e) => { e.preventDefault(); ask(input.value.trim()); });
  input.addEventListener("input", () => { input.style.height = "auto"; input.style.height = Math.min(input.scrollHeight, 90) + "px"; });
  input.addEventListener("keydown", (e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); form.requestSubmit(); } });
  plusBtn.addEventListener("click", () => { if (detectInput) detectInput.click(); });
  pbody.addEventListener("click", (e) => {
    const b = e.target.closest("#pico-chips button");
    if (!b) return;
    // 有 data-faq 就走預寫答案；找不到該筆記時才退回問 LLM
    if (b.dataset.faq) {
      if (answerFaq(b.dataset.faq)) return;
      ask(b.dataset.q || b.textContent.trim());
      return;
    }
    if (b.dataset.q) ask(b.dataset.q);
  });

  // 對外介面：分頁切換、防禦說明、首頁「問題」卡片
  window.__pico = {
    onTab(tab) {
      if (tab === "detect" || tab === "defense") {
        ctx = tab;
        dock.classList.remove("hidden");
        plusBtn.style.display = (ctx === "detect") ? "" : "none";
        resetBubble();
        if (!started && !isOpen()) renderEmpty();
      } else {
        dock.classList.add("hidden");
      }
    },
    explain(title, body) {
      if (isOpen()) appendPico("【" + title + "】" + body);
      else { showBubbleExplain(title, body); ndot.style.display = "flex"; }
    },
    openAsk() {
      ctx = "ask";
      plusBtn.style.display = "none";
      if (!started) renderEmpty();
      panel.classList.add("big");
      openPanel();
    },
    say(text) {
      if (isOpen()) appendPico(text);
      else { pending.push(text); ndot.style.display = "flex"; }
    },
  };

  plusBtn.style.display = "";
  resetBubble();
  renderEmpty();
})();

// 防禦卡片「說明原理」→ 皮可頭上泡泡（對話框開著時直接進對話）
document.querySelectorAll(".defense-info-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    const info = DEFENSE_INFO[btn.dataset.defense];
    if (!info || !window.__pico) return;
    window.__pico.explain(info.title, info.explanation);
    setMascot("idle", `這是「${info.title}」的原理，看看右下角的皮可！`);
  });
});

// ═════════════════════════════════════════
// 防禦 A、B：呼叫後端啟動 / 停止「真正的」Python 防禦程式
//   A = 鍵盤聲學防禦（global_defense：pynput 全域鍵盤鉤子 + 誘餌音喇叭播放）
//   B = 資源掩護雜訊（resource_padding：CPU / 記憶體 / 網路雜訊）
// 這些防禦作用在「執行這個網站的那台電腦」上；本機執行時就是你自己的電腦。
// ═════════════════════════════════════════

// 防禦 B 執行時，定時向後端拿真實的 CPU / 記憶體使用率來更新量表
let defenseBPollHandle = null;

function startDefenseBMeter() {
  const meter = document.getElementById("defense-meter-B");
  if (meter) meter.hidden = false;
  const fill = document.getElementById("defense-meter-fill-B");
  const text = document.getElementById("defense-meter-text-B");
  const tick = async () => {
    try {
      const res = await fetch("/api/defense/status");
      const d = await res.json();
      const b = d && d.B ? d.B : null;
      if (b && b.running && b.detail) {
        const cpu = b.detail.cpu_percent;
        const mem = b.detail.mem_percent;
        if (fill && typeof cpu === "number") fill.style.width = Math.min(100, Math.max(3, cpu)) + "%";
        if (text) text.textContent = `背景填充中… CPU ${cpu ?? "?"}%　記憶體 ${mem ?? "?"}%`;
      }
    } catch (e) { /* 忽略單次輪詢失敗 */ }
  };
  tick();
  defenseBPollHandle = setInterval(tick, 1500);
}

function stopDefenseBMeter() {
  if (defenseBPollHandle) { clearInterval(defenseBPollHandle); defenseBPollHandle = null; }
  const meter = document.getElementById("defense-meter-B");
  if (meter) meter.hidden = true;
}

const defenseIntensitySel = document.getElementById("defense-intensity-B");

document.querySelectorAll(".defense-toggle").forEach((toggle) => {
  toggle.addEventListener("change", async () => {
    const id = toggle.dataset.defense;        // "A" 或 "B"
    const statusEl = document.getElementById(`defense-status-${id}`);
    const enabled = toggle.checked;
    toggle.disabled = true;
    if (statusEl) { statusEl.classList.remove("err", "on"); statusEl.textContent = enabled ? "啟動中…" : "停止中…"; }

    const body = { enabled };
    if (id === "B" && defenseIntensitySel) body.intensity = defenseIntensitySel.value;

    try {
      const res = await fetch(`/api/defense/${id}/toggle`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      const data = await res.json();
      if (!res.ok || !data.success) throw new Error(data.error || `伺服器回應 ${res.status}`);

      if (statusEl) { statusEl.textContent = enabled ? "已啟用" : "已停止"; statusEl.classList.toggle("on", enabled); }
      if (id === "B") { if (enabled) startDefenseBMeter(); else stopDefenseBMeter(); }
      setMascot(
        enabled ? "success" : "idle",
        enabled ? `防禦 ${id} 已啟用，正在這台電腦上運作！` : `防禦 ${id} 已停止。`
      );
    } catch (err) {
      if (statusEl) { statusEl.textContent = "⚠️ " + err.message; statusEl.classList.add("err"); }
      toggle.checked = !enabled;  // 還原開關狀態
      if (id === "B") stopDefenseBMeter();
      setMascot("error", `防禦 ${id} 切換失敗：${err.message}`);
    } finally {
      toggle.disabled = false;
    }
  });
});

// ── 防禦 C：完整版桌面 App 下載（App 獨享）──
// 之後把完整版桌面 App 的下載連結填在這裡，按鈕就會直接下載：
const APP_DOWNLOAD_URL = "/download/defense"; // 由平台 downloads/ 資料夾供檔；換外部連結可改成完整網址
const cDownloadBtn = document.getElementById("defense-download-C");
if (cDownloadBtn) {
  if (APP_DOWNLOAD_URL) {
    cDownloadBtn.href = APP_DOWNLOAD_URL;
    cDownloadBtn.setAttribute("download", "");
  }
  cDownloadBtn.addEventListener("click", (e) => {
    if (!APP_DOWNLOAD_URL) {
      e.preventDefault();
      const statusEl = document.getElementById("defense-status-C");
      if (statusEl) {
        statusEl.classList.remove("on");
        statusEl.classList.add("err");
        statusEl.textContent = "下載連結尚未設定（在 script.js 的 APP_DOWNLOAD_URL 填入即可）";
      }
      if (window.__pico) window.__pico.say("防禦 C 是完整版的系統級防禦，屬於桌面 App 獨享功能，瀏覽器體驗版做不到跨程式的全域防護喔！把下載連結填進 APP_DOWNLOAD_URL 後，這顆按鈕就能直接下載安裝檔 🔒");
      setMascot("idle", "防禦 C 是 App 獨享的完整版防禦～");
    }
  });
}

// ── 從外層網站帶 hash 進來（例如 /app#detect）時，直接切到對應分頁 ──
const initialTab = window.location.hash.replace("#", "");
if (panels[initialTab]) {
  const initialBtn = document.querySelector(`.choice-btn[data-tab="${initialTab}"]`);
  if (initialBtn) initialBtn.click();
}
