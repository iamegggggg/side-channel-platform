/* ===== 語言切換：中文 / English =====
   做法：中文是原文；切到英文時，用 i18n-dict.js 的字典把畫面上的文字節點與屬性換掉，並記住原文以便切回。
   之後動態產生的內容（偵測結果、防禦頁、遊戲、聊天）由 MutationObserver 即時翻譯。
   - 語言記在 localStorage 的 sca-lang；網址 ?lang=en／?lang=zh 優先。
   - 不翻的：使用者自己輸入的字（聊天輸入、檔名）、Gemini 的回答（/api/chat/ask 不收語言參數，issue #15 排除）、
     後端回傳但字典沒有的錯誤訊息（維持原文）。
   - 常見問題 6 題的英文用 id 對照（pico_faq.json 的 id），後端文字改了也不會對不上。
   - 只換畫面上的字，不碰任何數字。
   對外介面：window.SCA_LANG、SCA_setLang(l)、SCA_T(中文) 與 "sca-lang" 事件（detail.lang）。 */
(function () {
  var DATA = window.SCA_I18N_DATA;
  if (!DATA) return;
  var D = DATA.D, LV = DATA.LV, A = DATA.A, ATTRS = ["placeholder", "aria-label", "title", "alt"];
  var CJK = /[一-鿿　-〿！-～]/;

  function tr(x) { x = String(x).trim(); return Object.prototype.hasOwnProperty.call(D, x) ? D[x] : x; }
  var P = DATA.patterns(tr, function (s) { return T(s); }, LV);
  function T(s) {
    var k = String(s).trim(); if (!k) return null;
    if (Object.prototype.hasOwnProperty.call(D, k)) return D[k];
    for (var i = 0; i < P.length; i++) { var m = k.match(P[i][0]); if (m) { var r = P[i][1].apply(null, m); if (r != null) return r; } }
    return null;
  }

  /* 不翻譯的區域：使用者輸入、檔名、Gemini 回答、不能動的畫面 */
  var SKIP = "script,style,textarea,input,.chat-msg.user:not([data-faq]),[data-no-i18n]";
  var ORIG = new WeakMap(), LANG = "zh";
  try { LANG = localStorage.getItem("sca-lang") === "en" ? "en" : "zh"; } catch (e) { }
  var q = location.search.match(/[?&]lang=(en|zh)/); if (q) LANG = q[1];

  function tNode(n) {
    var v = n.nodeValue; if (!v || !CJK.test(v)) return;
    var p = n.parentElement; if (!p || p.closest(SKIP)) return;
    var r = T(v); if (r == null) return;
    ORIG.set(n, v);
    if (r !== "") { if (/^\s/.test(v) && !/^\s/.test(r)) r = " " + r; if (/\s$/.test(v) && !/\s$/.test(r)) r = r + " "; }
    n.nodeValue = r;
  }
  function tAttrs(el) {
    if (!el.getAttribute || (el.closest && el.closest("[data-no-i18n]"))) return;
    ATTRS.forEach(function (a) {
      var v = el.getAttribute(a); if (!v || !CJK.test(v)) return;
      var r = A[v.trim()] || T(v); if (r == null) return;
      el.setAttribute("data-zh-" + a, v); el.setAttribute(a, r);
    });
  }
  function walk(root) {
    if (root.nodeType === 3) { tNode(root); return; }
    if (root.nodeType !== 1) return;
    var w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT), list = []; while (w.nextNode()) list.push(w.currentNode); list.forEach(tNode);
    tAttrs(root); [].forEach.call(root.querySelectorAll("[placeholder],[aria-label],[title],[alt]"), tAttrs);
  }
  function restore() {
    var w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    while (w.nextNode()) { var n = w.currentNode; if (ORIG.has(n)) { n.nodeValue = ORIG.get(n); ORIG.delete(n); } }
    ATTRS.forEach(function (a) {
      [].forEach.call(document.querySelectorAll("[data-zh-" + a + "]"), function (el) { el.setAttribute(a, el.getAttribute("data-zh-" + a)); el.removeAttribute("data-zh-" + a); });
    });
  }

  var mo = new MutationObserver(function (rs) {
    if (LANG !== "en") return;
    rs.forEach(function (r) {
      if (r.type === "childList") r.addedNodes.forEach(walk);
      else if (r.type === "characterData") tNode(r.target);
      else if (r.type === "attributes") tAttrs(r.target);
    });
  });
  mo.observe(document.body, { childList: true, subtree: true, characterData: true, attributes: true, attributeFilter: ATTRS });

  /* 頁首：語言按鈕（放在 .hd-tools，之後網站導覽鈕也放這裡） */
  var hw = document.querySelector("header.top .wrap"), tools = hw && hw.querySelector(".hd-tools");
  if (hw && !tools) { tools = document.createElement("div"); tools.className = "hd-tools"; hw.appendChild(tools); }
  var btn = document.createElement("button"); btn.type = "button"; btn.className = "lang-btn"; btn.id = "lang-btn";
  btn.setAttribute("data-no-i18n", "");
  if (tools) tools.appendChild(btn);

  var ZH_TITLE = document.title;
  function setLang(l, first) {
    LANG = l; window.SCA_LANG = l;
    try { localStorage.setItem("sca-lang", l); } catch (e) { }
    document.documentElement.lang = (l === "en" ? "en" : "zh-Hant");
    if (l === "en") { walk(document.body); document.title = T(ZH_TITLE) || ZH_TITLE; }
    else { if (!first) restore(); document.title = ZH_TITLE; }
    /* 按鈕本身寫「另一種語言」的名字（EN／中文），不翻譯；朗讀用的說明跟著目前語言 */
    btn.textContent = (l === "en" ? "中文" : "EN");
    btn.setAttribute("aria-label", l === "en" ? "Switch to Chinese" : "切換成英文版");
    document.documentElement.classList.remove("i18n-wait");
    /* 讓各頁依語言重畫（例如網站名稱只顯示英文），畫完再翻一次 */
    window.dispatchEvent(new CustomEvent("sca-lang", { detail: { lang: l, first: !!first } }));
    if (l === "en") walk(document.body);
    if (!first) window.dispatchEvent(new Event("resize"));
  }
  btn.addEventListener("click", function () { setLang(LANG === "en" ? "zh" : "en"); });

  /* 常見問題：依 id 對照英文，不靠中文原文比對 */
  function registerFaq(list) {
    (list || []).forEach(function (f) {
      var e = DATA.FAQ && DATA.FAQ[f.id]; if (!e) return;
      ["label", "question", "answer"].forEach(function (k) { if (f[k] && e[k]) D[String(f[k]).trim()] = e[k]; });
    });
    if (LANG === "en") walk(document.body);
  }

  window.SCA_setLang = setLang;
  window.SCA_T = function (s) { return LANG === "en" ? (T(s) || s) : s; };
  window.SCA_I18N = { registerFaq: registerFaq, T: T, lang: function () { return LANG; } };
  setLang(LANG, true);
})();
