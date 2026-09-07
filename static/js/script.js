// ══════════════════════════════════════════
// 皮可（Pico）狀態機 + VN 對話框
// ══════════════════════════════════════════
const mascotEl = document.getElementById("mascot");
const dialogueTextEl = document.getElementById("dialogue-text");

let dialogueTypeHandle = null;

function typeDialogue(text) {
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
  mascotEl.dataset.state = state;
  if (text) typeDialogue(text);
}

const IDLE_LINES = {
  detect: "把音訊或 CSV 交給我，我會自動判斷要跑哪個模組 ✦",
  quiz: "來測試看看你對側通道攻擊的敏感度吧 ✦",
  chat: "有任何資安問題都可以問我，我會盡量幫忙 ✦",
  defense: "體驗過攻擊了嗎？換我教你怎麼防禦，把工具帶回家吧 🛟",
};

// 防禦分頁：載入下載檔資訊（檔名/大小）
let defenseInfoLoaded = false;
async function loadDefenseInfo() {
  if (defenseInfoLoaded) return;
  defenseInfoLoaded = true;
  const meta = document.getElementById("defense-meta");
  const btn = document.getElementById("defense-download");
  try {
    const res = await fetch("/api/defense/info");
    const data = await res.json();
    if (data && data.available) {
      const isZip = /\.zip$/i.test(data.filename);
      const tail = isZip ? " · 下載後請先解壓縮" : "";
      meta.textContent = `適用 Windows 10 / 11 · 64 位元 · ${data.filename}（約 ${data.size_mb} MB）${tail}`;
    } else {
      meta.textContent = "下載檔尚未上架，請稍後再試。";
      if (btn) { btn.classList.add("disabled"); btn.removeAttribute("href"); }
    }
  } catch (e) {
    /* 靜默失敗，保留預設文字 */
  }
}

// ══════════════════════════════════════════
// 防禦方式選擇器（資料驅動）
// ──────────────────────────────────────────
// 未來要新增一種防禦方式，只要在 DEFENSE_METHODS 陣列加一筆：
//   status: "available" → 需要在 index.html 放一個對應的
//            <div class="defense-detail" data-defense="<id>"> …內容自由… </div>
//   status: "coming"    → 不用寫 detail，會共用 __coming__ 佔位；
//            可用 comingText 自訂那段「敬請期待」的說明文字。
// icon 是 emoji、name 是標題、tagline 是卡片上的一句話說明。
// ══════════════════════════════════════════
const DEFENSE_METHODS = [
  {
    id: "sca-defense",
    icon: "🛡️",
    name: "SCA-Defense",
    tagline: "同時抵禦鍵盤聲學辨識與資源側通道辨識的 Windows 工具。",
    status: "available",
  },
  {
    id: "audio-masker",
    icon: "🎧",
    name: "鍵盤聲學遮蔽器",
    tagline: "獨立的打字聲遮蔽方案，未來規劃跨平台版本。",
    status: "coming",
    comingText: "獨立的「鍵盤聲學遮蔽器」還在開發中，之後會提供不需整包安裝的輕量版本，敬請期待！",
  },
  {
    id: "resource-shaper",
    icon: "📊",
    name: "資源特徵整形",
    tagline: "打散 CPU／GPU／記憶體／網路的使用特徵。",
    status: "coming",
    comingText: "「資源特徵整形」防禦還在開發中，會針對資源側通道做更細緻的干擾，敬請期待！",
  },
  {
    id: "more",
    icon: "➕",
    name: "更多防禦方式",
    tagline: "皮可正在研究更多側通道防禦手段。",
    status: "coming",
    comingText: "皮可正在研究更多側通道防禦手段，有想法也歡迎回饋給開發團隊！",
  },
];

const defensePicker = document.getElementById("defense-picker");
const defenseComingText = document.getElementById("defense-coming-text");
let defensePickerRendered = false;

function selectDefense(method) {
  if (defensePicker) {
    defensePicker.querySelectorAll(".defense-tile").forEach((t) =>
      t.classList.toggle("is-selected", t.dataset.id === method.id));
  }
  const targetKey = method.status === "available" ? method.id : "__coming__";
  document.querySelectorAll(".defense-detail").forEach((d) => {
    d.hidden = d.dataset.defense !== targetKey;
  });
  if (method.status !== "available" && defenseComingText && method.comingText) {
    defenseComingText.textContent = method.comingText;
  }
  // 選到 SCA-Defense 才需要抓下載檔資訊
  if (method.id === "sca-defense") loadDefenseInfo();
}

function renderDefensePicker() {
  if (defensePickerRendered || !defensePicker) return;
  defensePickerRendered = true;
  defensePicker.innerHTML = "";
  DEFENSE_METHODS.forEach((m) => {
    const tile = document.createElement("button");
    tile.type = "button";
    tile.className = "defense-tile" + (m.status === "coming" ? " is-coming" : "");
    tile.dataset.id = m.id;
    const badgeText = m.status === "available" ? "可下載" : "即將推出";
    // icon/name/tagline 都用 textContent 塞，避免注入
    const iconEl = document.createElement("span"); iconEl.className = "dt-icon"; iconEl.textContent = m.icon;
    const nameEl = document.createElement("span"); nameEl.className = "dt-name"; nameEl.textContent = m.name;
    const tagEl = document.createElement("span"); tagEl.className = "dt-tagline"; tagEl.textContent = m.tagline;
    const badgeEl = document.createElement("span"); badgeEl.className = "dt-badge " + m.status; badgeEl.textContent = badgeText;
    tile.append(iconEl, nameEl, tagEl, badgeEl);
    tile.addEventListener("click", () => selectDefense(m));
    defensePicker.appendChild(tile);
  });
  const firstAvailable = DEFENSE_METHODS.find((m) => m.status === "available") || DEFENSE_METHODS[0];
  selectDefense(firstAvailable);
}

// ── Tab / choice-menu switching ──
const tabBtns = document.querySelectorAll(".choice-btn");
const panels = {
  detect: document.getElementById("panel-detect"),
  quiz: document.getElementById("panel-quiz"),
  chat: document.getElementById("panel-chat"),
  defense: document.getElementById("panel-defense"),
};
tabBtns.forEach((btn) => {
  btn.addEventListener("click", () => {
    tabBtns.forEach((b) => { b.classList.remove("active"); b.setAttribute("aria-selected", "false"); });
    Object.values(panels).forEach((p) => p.classList.remove("active"));
    btn.classList.add("active");
    btn.setAttribute("aria-selected", "true");
    const tab = btn.dataset.tab;
    panels[tab].classList.add("active");
    setMascot("idle", IDLE_LINES[tab]);
    if (tab === "quiz") loadQuizQuestions();
    if (tab === "defense") renderDefensePicker();
  });
});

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
    setMascot("listening", `收到 CSV「${wbFile.name}」了，這是資源側通道辨識的資料。`);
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
// 階段式進度條（Analysis stage progress）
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

  start() {
    this.finished = false;
    this.active = -1;
    if (this.timer) { clearTimeout(this.timer); this.timer = null; }
    this._build();
    this.container.hidden = false;

    // 停在「最後一個處理階段」（倒數第二個），最後一個「完成」留給 completeAll()
    const holdIndex = Math.max(this.stages.length - 2, 0);
    const denom = Math.max(this.stages.length - 1, 1);
    const advance = () => {
      if (this.finished) return;
      this.active = Math.min(this.active + 1, holdIndex);
      this._renderActive(this.active);
      this._setWidth(Math.min(((this.active + 0.85) / denom) * 100, 92));
      if (this.active < holdIndex) {
        this.timer = setTimeout(advance, 620 + Math.random() * 720);
      }
    };
    advance();
  }

  completeAll() {
    this.finished = true;
    if (this.timer) { clearTimeout(this.timer); this.timer = null; }
    if (!this.stepEls) return;
    this.stepEls.forEach((el) => { el.classList.remove("is-active"); el.classList.add("is-done"); });
    this._setWidth(100);
    this.titleEl.textContent = "完成 ✓";
    // 稍等一下讓使用者看到全部打勾，再收合，把焦點讓給下方結果
    this.hideHandle = setTimeout(() => {
      if (this.finished && !this.container.classList.contains("is-error")) {
        this.container.hidden = true;
      }
    }, 1100);
  }

  fail(msg) {
    this.finished = true;
    if (this.timer) { clearTimeout(this.timer); this.timer = null; }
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
  title: "資源側通道辨識中…",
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
}

let mod1Busy = false;
let mod2Busy = false;

async function submitKeystrokeFile(file, eventsText) {
  mod1Busy = true;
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
    detectRunBtn.disabled = false;
  }
}

// ══════════════════════════════════════════
// 模組二：資源側通道網站辨識（提交與渲染）
// ══════════════════════════════════════════
const wbEmpty = document.getElementById("wb-empty");
const wbResult = document.getElementById("wb-result");

function renderWebsiteResult(data, jobId) {
  document.getElementById("wb-label").textContent = data.site.label;
  document.getElementById("wb-conf").textContent = `信心 ${(data.site.confidence * 100).toFixed(1)}%`;

  const barsEl = document.getElementById("wb-bars");
  barsEl.innerHTML = "";
  const sorted = Object.entries(data.site.all_scores).sort((a, b) => b[1] - a[1]);
  for (const [name, score] of sorted) {
    const row = document.createElement("div");
    row.className = "bar-row";
    row.innerHTML = `
      <span class="bar-name">${name}</span>
      <span class="bar-track"><span class="bar-fill" style="width:${(score * 100).toFixed(1)}%"></span></span>
      <span class="bar-pct">${(score * 100).toFixed(1)}%</span>
    `;
    barsEl.appendChild(row);
  }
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
}

async function submitWebsiteFile(file) {
  mod2Busy = true;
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
      setMascot("error", `咦，資源側通道辨識出了點問題：${data.error}`);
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
  }
}

// -- 合併控制 --
let combinedRecording = false;
let combinedTimerHandle = null;
let combinedAutoStopHandle = null;
let combinedStart = 0;
let combinedDurationSec = 60;

async function startCombinedRecording() {
  const minutes = Math.max(parseFloat(recMinutesInput.value) || 1, 0.5);
  combinedDurationSec = minutes * 60;
  detectStatus.classList.remove("err");
  detectStatus.textContent = "";

  const micOk = await startMicRecording();
  const resOk = await startResourceRecording(minutes);

  if (!micOk && !resOk) {
    setMascot("error", "麥克風跟系統資源錄製都啟動失敗了，看看下面的錯誤訊息。");
    return;
  }

  combinedRecording = true;
  combinedStart = Date.now();
  recBtn.classList.add("recording");
  recLabel.textContent = "停止並辨識";
  detectStatus.textContent = micOk && resOk
    ? "錄製中（音訊＋系統資源同時進行）…"
    : micOk
      ? "錄製中（只有音訊，系統資源啟動失敗）…"
      : "錄製中（只有系統資源，麥克風啟動失敗）…";
  setMascot("listening", "一鍵錄製中！我同時聽打字聲音、也在看系統資源用量。");

  combinedTimerHandle = setInterval(() => {
    const elapsed = (Date.now() - combinedStart) / 1000;
    recTimer.textContent = `${fmtTimer(elapsed)} / ${fmtTimer(combinedDurationSec)}`;
  }, 200);

  combinedAutoStopHandle = setTimeout(() => stopCombinedRecording(), combinedDurationSec * 1000);
}

async function stopCombinedRecording() {
  if (!combinedRecording) return;
  combinedRecording = false;
  if (combinedTimerHandle) clearInterval(combinedTimerHandle);
  if (combinedAutoStopHandle) clearTimeout(combinedAutoStopHandle);
  recBtn.classList.remove("recording");
  recLabel.textContent = "開始一鍵錄製";

  // 音訊跟系統資源現在都是伺服器端錄製工作，兩邊都先停止、再各自觸發辨識
  await Promise.all([stopMicRecording(), stopResourceRecording()]);
  setMascot("analyzing", "錄製結束，兩邊資料都在整理中…");
  detectStatus.textContent = "錄製結束，辨識中…";
  await pollResourceUntilDone();
  await Promise.all([finishMicRecording(), finishResourceRecording()]);
}

recBtn.addEventListener("click", () => {
  if (combinedRecording) stopCombinedRecording();
  else startCombinedRecording();
});

// ══════════════════════════════════════════
// Module 3：問皮可問題（LLM 聊天）
// ══════════════════════════════════════════
const chatForm = document.getElementById("chat-form");
const chatInput = document.getElementById("chat-input");
const chatLog = document.getElementById("chat-log");
const chatEmpty = document.getElementById("chat-empty");
const chatStatus = document.getElementById("chat-status");
const chatSendBtn = document.getElementById("chat-send-btn");

let chatHistory = []; // [{role: "user"|"assistant", content: "..."}]

function appendChatMsg(role, text) {
  chatEmpty.hidden = true;
  const bubble = document.createElement("div");
  bubble.className = "chat-msg " + (role === "user" ? "user" : role === "error" ? "error" : "pico");
  bubble.textContent = text;
  chatLog.appendChild(bubble);
  chatLog.scrollTop = chatLog.scrollHeight;
  return bubble;
}

chatForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const question = chatInput.value.trim();
  if (!question) return;

  appendChatMsg("user", question);
  chatInput.value = "";
  chatInput.disabled = true;
  chatSendBtn.disabled = true;
  chatStatus.classList.remove("err");
  chatStatus.textContent = "";
  setMascot("thinking", "讓我想一下這個資安問題…");

  try {
    const res = await fetch("/api/chat/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question, history: chatHistory }),
    });
    const data = await res.json();
    if (!data.success) {
      appendChatMsg("error", data.error || "皮可暫時回答不出來。");
      chatStatus.textContent = "錯誤：" + data.error;
      chatStatus.classList.add("err");
      setMascot("error", "咦，我暫時回答不出來，看看下面的錯誤訊息。");
      return;
    }
    chatHistory.push({ role: "user", content: question });
    chatHistory.push({ role: "assistant", content: data.answer });
    if (chatHistory.length > 16) chatHistory = chatHistory.slice(-16);
    appendChatMsg("pico", data.answer);
    setMascot("success", "回答好囉，看看聊天室裡的內容！");
  } catch (err) {
    appendChatMsg("error", "請求失敗：" + err.message);
    chatStatus.textContent = "請求失敗：" + err.message;
    chatStatus.classList.add("err");
    setMascot("error", `請求好像失敗了：${err.message}`);
  } finally {
    chatInput.disabled = false;
    chatSendBtn.disabled = false;
    chatInput.focus();
  }
});

// ══════════════════════════════════════════
// 模組三：資安情境測驗
// ══════════════════════════════════════════
const quizTitleEl = document.getElementById("quiz-title");
const quizDescEl = document.getElementById("quiz-desc");
const quizLoadingEl = document.getElementById("quiz-loading");
const quizFormEl = document.getElementById("quiz-form");
const quizSubmitBtn = document.getElementById("quiz-submit");
const quizResultEl = document.getElementById("quiz-result");
const quizScoreEl = document.getElementById("quiz-score");
const quizReviewEl = document.getElementById("quiz-review");
const quizRetryBtn = document.getElementById("quiz-retry");
const quizStatusEl = document.getElementById("quiz-status");

let quizLoaded = false;
let quizQuestions = [];

async function loadQuizQuestions() {
  if (quizLoaded) return;
  quizLoaded = true;

  try {
    const res = await fetch("/api/quiz/questions");
    const data = await res.json();
    if (!data.success) throw new Error(data.error || "題目載入失敗");

    quizQuestions = data.questions;
    if (data.meta) {
      if (data.meta.title) quizTitleEl.textContent = data.meta.title;
      if (data.meta.description) quizDescEl.textContent = data.meta.description;
    }

    renderQuizForm();
    quizLoadingEl.hidden = true;
    quizFormEl.hidden = false;
    quizSubmitBtn.hidden = false;
  } catch (err) {
    quizLoaded = false; // 允許之後重新整理再試一次
    quizLoadingEl.textContent = "題目載入失敗：" + err.message;
    quizLoadingEl.classList.add("err");
  }
}

function renderQuizForm() {
  quizFormEl.innerHTML = "";
  quizQuestions.forEach((q, idx) => {
    const fieldset = document.createElement("fieldset");
    fieldset.className = "quiz-question";

    const legend = document.createElement("legend");
    legend.className = "quiz-scenario";
    legend.textContent = `${idx + 1}. ${q.scenario}`;
    fieldset.appendChild(legend);

    const optList = document.createElement("div");
    optList.className = "quiz-options";
    q.options.forEach((opt, optIdx) => {
      const label = document.createElement("label");
      label.className = "quiz-option";

      const input = document.createElement("input");
      input.type = "radio";
      input.name = `quiz-q-${q.id}`;
      input.value = String(optIdx);
      input.required = true;

      const span = document.createElement("span");
      span.textContent = opt;

      label.appendChild(input);
      label.appendChild(span);
      optList.appendChild(label);
    });
    fieldset.appendChild(optList);
    quizFormEl.appendChild(fieldset);
  });
}

function collectQuizAnswers() {
  const answers = {};
  quizQuestions.forEach((q) => {
    const checked = quizFormEl.querySelector(`input[name="quiz-q-${q.id}"]:checked`);
    if (checked) answers[q.id] = Number(checked.value);
  });
  return answers;
}

function renderQuizReview(details) {
  quizReviewEl.innerHTML = "";
  details.forEach((d, idx) => {
    const item = document.createElement("div");
    item.className = "quiz-review-item " + (d.is_correct ? "is-correct" : "is-wrong");

    const head = document.createElement("div");
    head.className = "quiz-review-head";
    head.textContent = `${idx + 1}. ${d.is_correct ? "✓ 答對了" : "✗ 答錯了"}`;
    item.appendChild(head);

    const scenario = document.createElement("p");
    scenario.className = "quiz-review-scenario";
    scenario.textContent = d.scenario;
    item.appendChild(scenario);

    const answerLine = document.createElement("p");
    answerLine.className = "quiz-review-answer mono";
    const pickedText = d.picked !== null && d.picked !== undefined ? d.options[d.picked] : "（未作答）";
    answerLine.textContent = `你的答案：${pickedText}`;
    item.appendChild(answerLine);

    if (!d.is_correct) {
      const correctLine = document.createElement("p");
      correctLine.className = "quiz-review-answer mono emphasis";
      correctLine.textContent = `正確答案：${d.options[d.correct]}`;
      item.appendChild(correctLine);
    }

    const explanation = document.createElement("p");
    explanation.className = "quiz-review-explanation";
    explanation.textContent = d.explanation;
    item.appendChild(explanation);

    quizReviewEl.appendChild(item);
  });
}

quizFormEl.addEventListener("submit", (e) => e.preventDefault());

quizSubmitBtn.addEventListener("click", async () => {
  const answers = collectQuizAnswers();
  if (Object.keys(answers).length < quizQuestions.length) {
    quizStatusEl.textContent = "還有題目沒作答喔，麻煩全部選完再送出。";
    quizStatusEl.classList.add("err");
    setMascot("worried", "還有題目沒選完，再檢查一下～");
    return;
  }

  quizStatusEl.textContent = "";
  quizStatusEl.classList.remove("err");
  quizSubmitBtn.disabled = true;
  setMascot("thinking", "讓我幫你對一下答案…");

  try {
    const res = await fetch("/api/quiz/submit", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ answers }),
    });
    const data = await res.json();
    if (!data.success) throw new Error(data.error || "計分失敗");

    quizScoreEl.textContent = `${data.score} / ${data.total}（${data.percentage}%）`;
    renderQuizReview(data.details);

    quizFormEl.hidden = true;
    quizSubmitBtn.hidden = true;
    quizResultEl.hidden = false;

    if (data.percentage >= 80) setMascot("happy", "分數很不錯耶，側通道敏感度很夠！");
    else if (data.percentage >= 50) setMascot("idle", "還不錯，錯的題目解說可以看一下～");
    else setMascot("worried", "沒關係，把解說看完，你就會更懂側通道攻擊囉！");
  } catch (err) {
    quizStatusEl.textContent = "請求失敗：" + err.message;
    quizStatusEl.classList.add("err");
    setMascot("error", `請求好像失敗了：${err.message}`);
  } finally {
    quizSubmitBtn.disabled = false;
  }
});

quizRetryBtn.addEventListener("click", () => {
  quizFormEl.querySelectorAll('input[type="radio"]').forEach((el) => { el.checked = false; });
  quizResultEl.hidden = true;
  quizFormEl.hidden = false;
  quizSubmitBtn.hidden = false;
  quizStatusEl.textContent = "";
  quizStatusEl.classList.remove("err");
  setMascot("idle", IDLE_LINES.quiz);
});
