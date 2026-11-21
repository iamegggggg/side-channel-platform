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

// ── 分頁切換：用網址 hash（#home、#detect、#defense）當路由 ──
// 頁首選單是 <a href="#xxx" data-tab="xxx">；換頁靠 hashchange，所以 /#detect 能直接開、上一頁也會動（舊連結 /app#detect 由伺服器轉到 /，hash 會保留）。
const tabBtns = document.querySelectorAll("nav.main a[data-tab]");
const panels = {
  home: document.getElementById("panel-home"),
  game: document.getElementById("panel-game"),
  detect: document.getElementById("panel-detect"),
  defense: document.getElementById("panel-defense"),
  enterprise: document.getElementById("panel-enterprise"),
};
function activateTab(tab) {
  if (!panels[tab]) tab = "home";
  tabBtns.forEach((a) => {
    if (a.dataset.tab === tab) a.setAttribute("aria-current", "page");
    else a.removeAttribute("aria-current");
  });
  Object.keys(panels).forEach((k) => panels[k].classList.toggle("active", k === tab));
  // 防禦頁還放在舊外殼裡（PR 二才改版）；其他頁不需要它的內距
  const legacyShell = document.getElementById("legacy-shell");
  if (legacyShell) legacyShell.hidden = tab !== "defense";
  document.body.dataset.view = tab;   // CSS 用它判斷目前在哪一頁
  setMascot("idle", IDLE_LINES[tab]);
  if (window.__pico) window.__pico.onTab(tab);   // 偵測／防禦顯示浮動皮可，其餘隱藏
}
// 網址 hash 可能是分頁名（#detect），也可能是某頁裡的錨點（#ent-console）：後者要切到那個錨點所在的分頁。
function tabFromHash() {
  const h = window.location.hash.replace("#", "");
  if (panels[h]) return h;
  const el = h ? document.getElementById(h) : null;
  const host = el ? el.closest(".panel") : null;
  const found = host ? Object.keys(panels).find((k) => panels[k] === host) : null;
  return found || "home";
}
function scrollToHashTarget() {
  const h = window.location.hash.replace("#", "");
  const el = (h && !panels[h]) ? document.getElementById(h) : null;
  if (el) el.scrollIntoView(); else window.scrollTo(0, 0);
}
window.addEventListener("hashchange", () => {
  activateTab(tabFromHash());
scrollToHashTarget();
  scrollToHashTarget();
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
  A: { title: "防禦 A · 打字聲遮蔽", explanation: "鍵盤聲學攻擊是靠每個按鍵獨特的敲擊聲來反推你打了什麼字。防禦 A 用全域鍵盤鉤子監聽按鍵（不記錄按了什麼鍵、不寫檔），每次按鍵就從 1007 個誘餌音池隨機挑幾個從喇叭播出，混入攻擊者錄到的音訊、讓他的 CNN 誤判。專題實測：字元還原率 92.46% → 64.60%，語句還原的 BLEU 分數 75.27 → 39.53（BLEU 是 0–100 的相似度分數，不是百分比）。作用在執行本網站的電腦上（本機執行時即你的電腦），記得開喇叭 🔊" },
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
  plusBtn.addEventListener("click", () => { if (window.SCA && window.SCA.detect) window.SCA.detect.openPicker(); });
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
      // 每一頁都顯示皮可。偵測／防禦頁有自己的說明與提示，其餘頁面用一般問答（ask）。
      // 小測驗頁遊戲裡有自己的皮可，右下角小助手由 CSS（body[data-view="game"]）藏起來。
      ctx = (tab === "detect" || tab === "defense") ? tab : "ask";
      dock.classList.remove("hidden");
      plusBtn.style.display = (ctx === "detect") ? "" : "none";
      resetBubble();
      if (!started && !isOpen()) renderEmpty();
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

// ── 載入時依網址 hash 決定顯示哪一頁（例如 /#detect）──
activateTab(tabFromHash());
scrollToHashTarget();
