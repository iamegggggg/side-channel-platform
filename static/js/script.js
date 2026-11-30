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
// ── 偵探遊戲頁（#48）：遊戲在 iframe 裡。進這一頁才載入、離開就卸載（音效、計時器、序章輸入都跟著清掉；進度存在 localStorage）。
//    iframe 高度＝視窗高度減頁首（再減英文提示列），用 CSS 變數 --hdr／--note 交給 pages.css。
const gameFrame = document.getElementById("game-frame");
const gameView = document.getElementById("v-game");
function layoutGame() {
  if (!gameView) return;
  const hdr = document.querySelector("header.top"), note = document.getElementById("game-note");
  gameView.style.setProperty("--hdr", (hdr ? Math.round(hdr.getBoundingClientRect().height) : 72) + "px");
  gameView.style.setProperty("--note", (note && note.offsetHeight ? note.offsetHeight : 0) + "px");
}
function syncGame(tab) {
  if (!gameFrame) return;
  if (tab === "game") {
    layoutGame();
    if (!gameFrame.dataset.on) { gameFrame.dataset.on = "1"; gameFrame.src = gameFrame.dataset.src; }
  } else if (gameFrame.dataset.on) {
    delete gameFrame.dataset.on; gameFrame.src = "about:blank";
  }
}
if (gameView && window.ResizeObserver) {
  const ro = new ResizeObserver(layoutGame);
  ro.observe(document.querySelector("header.top")); ro.observe(document.getElementById("game-note"));
}
window.addEventListener("resize", layoutGame);

function activateTab(tab) {
  if (!panels[tab]) tab = "home";
  tabBtns.forEach((a) => {
    if (a.dataset.tab === tab) a.setAttribute("aria-current", "page");
    else a.removeAttribute("aria-current");
  });
  Object.keys(panels).forEach((k) => panels[k].classList.toggle("active", k === tab));
  document.body.dataset.view = tab;   // CSS 用它判斷目前在哪一頁
  syncGame(tab);
  if (window.__pico) window.__pico.onTab(tab);   // 偵測／防禦顯示浮動皮可，其餘隱藏
}
// 網址 hash 可能是分頁名（#detect），也可能是某頁裡的錨點（#ent-console）：後者要切到那個錨點所在的分頁。
// 舊網址 #report（檢測報告）已併進防禦頁
const TAB_ALIAS = { report: "defense" };
function tabFromHash() {
  const raw = window.location.hash.replace("#", "");
  const h = TAB_ALIAS[raw] || raw;
  if (panels[h]) return h;
  const el = h ? document.getElementById(h) : null;
  const host = el ? el.closest(".panel") : null;
  const found = host ? Object.keys(panels).find((k) => panels[k] === host) : null;
  return found || "home";
}
function scrollToHashTarget() {
  const h = window.location.hash.replace("#", "");
  const el = (h && !panels[h] && !TAB_ALIAS[h]) ? document.getElementById(h) : null;
  if (el) el.scrollIntoView(); else window.scrollTo(0, 0);
}
window.addEventListener("hashchange", () => {
  activateTab(tabFromHash());
  scrollToHashTarget();
});

// ══════════════════════════════════════════
// 皮可聊天的等待語
// ══════════════════════════════════════════
// 皮可「思考中」等待語（輪播），讓送出到回覆之間的空白不再乾等
const PICO_WAIT_LINES = [
  "皮可正在思考…🤔",
  "翻閱資安筆記中…📖",
  "掃描旁通道知識庫…🔍",
  "整理答案中，再等皮可一下…",
  "動動腦，快好了…💡",
];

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
  const launchImage = launch.querySelector(".pico-launch-img");
  const defaultLaunchImage = launchImage.getAttribute("src");
  const resultMoods = {};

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

  function renderLaunchImage() {
    const mood = resultMoods[ctx];
    launchImage.src = mood ? window.SCA.results.IMG(mood) : defaultLaunchImage;
    dock.classList.toggle("pico-has-result", Boolean(mood));
  }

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
      if (FAQ.length && window.SCA_I18N) window.SCA_I18N.registerFaq(FAQ);   // 英文版：用 id 對照 6 題的英文
    } catch (err) {
      FAQ = [];
    }
    return FAQ;
  }

  function chipsHTML() {
    let h = '<div class="chat-suggest" id="pico-chips" aria-label="常見問題"><span class="chat-suggest-label">常見問題</span>';
    h += '<button type="button" data-tour="1">網站導覽</button>';   // 第一顆：重看網站導覽（tour.js）
    if (FAQ && FAQ.length) {
      FAQ.forEach((f) => { h += '<button type="button" data-faq="' + esc(f.id) + '">' + esc(f.label) + "</button>"; });
    } else {
      SUGGEST.forEach((s) => { h += '<button type="button" data-q="' + esc(s[1]) + '">' + esc(s[0]) + "</button>"; });
    }
    return h + "</div>";
  }
  function renderEmpty() {
    pbody.innerHTML = '<div class="pico-empty" id="pico-empty"><img class="pico-empty-img" src="/static/img/pico/question.png" alt="" width="356" height="368">' + EMPTY[ctx] + "</div>" + chipsHTML();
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
    b.className = "chat-msg " + (role === "user" ? "user" : "pico");
    b.textContent = text;
    pbody.appendChild(b); pbody.scrollTop = pbody.scrollHeight;
    return b;
  }
  const appendPico = (t) => appendMsg("pico", t);

  function showChatFailure(data) {
    let message = "皮可暫時連不上 AI 服務，你可以先點下面的常見問題，或稍後再問一次。";
    if (data?.code === "quota") {
      message = "現在問的人太多了，請稍後再試。";
    } else if (["問題不能是空的", "問題太長了，請縮短一點再問皮可"].includes(data?.error)) {
      message = data.error;
    }
    appendPico(message).insertAdjacentHTML("afterend", chipsHTML());
    pbody.scrollTop = pbody.scrollHeight;
  }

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
    startWaiting();
    try {
      const res = await fetch("/api/chat/ask", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question, history }),
      });
      const data = await res.json();
      stopWaiting();
      if (!res.ok || data?.success !== true || typeof data.answer !== "string") {
        showChatFailure(data);
        return;
      }
      history.push({ role: "user", content: question });
      history.push({ role: "assistant", content: data.answer });
      if (history.length > 16) history = history.slice(-16);
      appendMsg("pico", data.answer);
    } catch (_) {
      stopWaiting();
      showChatFailure();
    } finally {
      input.disabled = false; sendBtn.disabled = false; input.focus();
    }
  }

  // 預寫答案：完全不發請求給 LLM，但保留打字動畫與對話歷史，接下去追問才接得上話。
  function answerFaq(id) {
    const item = (FAQ || []).find((f) => f.id === id);
    if (!item) return false;

    appendMsg("user", item.question).dataset.faq = "1";   // 常見問題的提問是預寫的（英文版會翻）；使用者自己輸入的不翻
    startWaiting();

    const reduced = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    setTimeout(() => {
      stopWaiting();
      appendMsg("pico", item.answer);
      history.push({ role: "user", content: item.question });
      history.push({ role: "assistant", content: item.answer });
      if (history.length > 16) history = history.slice(-16);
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
    if (b.dataset.tour) { if (window.SCA_tour) window.SCA_tour(); return; }   // 導覽會自己關掉聊天視窗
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
      // 偵探遊戲頁遊戲裡有自己的皮可，右下角小助手由 CSS（body[data-view="game"]）藏起來。
      ctx = (tab === "detect" || tab === "defense") ? tab : "ask";
      dock.classList.remove("hidden");
      plusBtn.style.display = (ctx === "detect") ? "" : "none";
      renderLaunchImage();
      resetBubble();
      if (!started && !isOpen()) renderEmpty();
    },
    setResultMood(tab, mood) {
      resultMoods[tab] = mood;
      if (ctx === tab) renderLaunchImage();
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

// ── 載入時依網址 hash 決定顯示哪一頁（例如 /#detect）──
activateTab(tabFromHash());
scrollToHashTarget();
