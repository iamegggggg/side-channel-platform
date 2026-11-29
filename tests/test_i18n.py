"""中英切換：各頁英文版沒有殘留中文、數字與專有名詞不被翻、?lang=en、皮可對話英文化、手機沒有橫向捲軸。"""
import json, os, re, sys
from lib import *
BASE = base()
OUT = out_dir("i18n")

results = []
def check(name, cond, extra=""):
    results.append(bool(cond)); print(("PASS " if cond else "FAIL ") + name + (("  → " + str(extra)[:600]) if (extra and not cond) else ""))

# ---- 假資料（和 defense_test 同一套）----
GT = "the quick brown fox jumps over lazy dogs"
def garble(t, n): return "".join("#" if i < n else c for i, c in enumerate(t))
def ks(errs=1, n=40, no_gt=False):
    chars = list(GT); details = []
    for i in range(n):
        d = {"time": round(i * 0.3, 3), "predicted": chars[i % 40], "confidence": 0.9, "top3": []}
        if not no_gt: d["ground_truth"] = chars[i % 40]; d["correct"] = True
        details.append(d)
    out = {"success": True, "total": n, "raw_prediction": garble(GT, errs + 3), "after_module2": garble(GT, errs + 1), "corrected": garble(GT, errs), "module2_enabled": True, "module3_enabled": True, "details": details}
    if not no_gt: out["ground_truth"] = GT; out["cnn_accuracy"] = 0.9
    return out
def wb(label="Chat", scores=None):
    scores = scores or {"Search": 0.1, "Video": 0.1, "Chat": 0.7, "Game": 0.1}
    return {"success": True, "file": "x.csv", "windows": 30, "site": {"label": label, "label_raw": label, "id": 0, "confidence": scores[label], "all_scores": scores}, "evidence": []}
def snap(k, w, defense=None):
    d = {"ks": k, "wb": w, "source": "record", "minutes": 1, "at": 1}
    if defense is not None: d["defense"] = defense
    return d
STATE_DATA = {"before": snap(ks(1), wb()), "after": snap(ks(14), wb("Game", {"Search": 0.1, "Video": 0.1, "Chat": 0.2, "Game": 0.6}), {"A": True, "B": True, "intensity": "medium"}), "actualSite": "Chat", "actualSiteAfter": "Chat"}
STATE_NOGT = {"before": snap(ks(1, no_gt=True), wb()), "after": None, "actualSite": None, "actualSiteAfter": None}
FAQ_ZH = json.load(open(f"{ROOT}/pico_faq.json", encoding="utf-8")); FAQ_ZH = FAQ_ZH if isinstance(FAQ_ZH, list) else FAQ_ZH.get("faq", FAQ_ZH)

def mock(pg, faq=None):
    pg.route("**/api/defense/status", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps({"A": {"running": False, "volume": 1.2}, "B": {"running": False}})))
    pg.route("**/api/defense/app-info", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps({"available": True, "filename": "SCA-Defense-Setup.exe"})))
    f = faq if faq is not None else FAQ_ZH
    pg.route("**/api/chat/faq", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps({"success": True, "faq": f})))
    pg.route("**/api/chat/ask", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps({"success": True, "answer": "這是 Gemini 的回答（不翻譯）。"})))

F = load_prefix("defense")

def open_page(b, hash_="#home", lang=None, w=1280, h=900, state=None, faq=None, qs=True):
    """state（舊寫法：{"before"/"after": snap, "actualSite": …}）：#52 起結果不從儲存空間讀，改成在防禦頁真的用模擬錄製跑一次檢測，
    再切到要測的語言。"""
    narrow = state is not None and w < 800
    ctx = b.new_context(viewport={"width": 1280 if narrow else w, "height": 900 if narrow else h}); pg = ctx.new_page(); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e))); mock(pg, faq)
    pg.add_init_script("try{sessionStorage.setItem('sca-tour-seed','1')}catch(e){}")
    if state is not None:
        sn = state.get("after") or state.get("before")
        pg.clock.install()
        pg.goto(BASE + "?lang=zh#defense"); pg.wait_for_selector("#v-defense", state="attached"); pg.wait_for_timeout(600)
        F["rec_mocks"](pg, sn.get("ks"), sn.get("wb")); F["run_check"](pg)
        pg.wait_for_selector("#df-res >*", timeout=8000)
        site = state.get("actualSiteAfter") or state.get("actualSite")
        if site and pg.locator(f'#df-res .site-chip[data-site="{site}"]').count():
            pg.click(f'#df-res .site-chip[data-site="{site}"]'); pg.wait_for_timeout(200)
        pg.clock.resume(); pg.wait_for_timeout(1500)
        if lang and lang != "zh": pg.evaluate(f"window.SCA_setLang('{lang}')"); pg.wait_for_timeout(500)
        if hash_ != "#defense": pg.evaluate(f"location.hash = '{hash_}'")
        if narrow: pg.set_viewport_size({"width": w, "height": h})
        pg.wait_for_timeout(3000); return ctx, pg, errs   # 數字跳動、長條成長的動畫要先跑完
    url = BASE + (f"?lang={lang}" if lang and qs else "") + hash_
    pg.goto(url)
    pg.wait_for_timeout(1800); return ctx, pg, errs   # 首頁數字跳動約 0.9 秒；負載高時 900ms 會讀到一半（舊有的時間差）

RESIDUE = """() => { const CJK = /[一-鿿　-〿！-～]/; const SKIP = 'script,style,textarea,input,.chat-msg.user,[data-no-i18n]'; const out = [];
  const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  while (w.nextNode()) { const n = w.currentNode; if (CJK.test(n.nodeValue) && !(n.parentElement && n.parentElement.closest(SKIP))) out.push(n.nodeValue.trim().slice(0, 60)); }
  document.querySelectorAll('[placeholder],[aria-label],[title],[alt]').forEach(e => { if (e.closest('[data-no-i18n]')) return; ['placeholder','aria-label','title','alt'].forEach(a => { const v = e.getAttribute(a); if (v && CJK.test(v)) out.push(a + ': ' + v.slice(0, 60)); }); });
  if (CJK.test(document.title)) out.push('title: ' + document.title);
  return out; }"""
TEXTS = """() => { const out = []; const SKIP = 'script,style,textarea,input';
  const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  while (w.nextNode()) { const n = w.currentNode, t = n.nodeValue.trim(); if (t && !(n.parentElement && n.parentElement.closest(SKIP + ',#sig'))) out.push(t); }
  document.querySelectorAll('[placeholder],[aria-label],[title],[alt]').forEach(e => ['placeholder','aria-label','title','alt'].forEach(a => { const v = e.getAttribute(a); if (v) out.push(a + '=' + v); }));
  out.push('lang=' + document.documentElement.lang + ' title=' + document.title);
  return out; }"""
NUMS = """() => { const root = document.querySelector('.panel.active').cloneNode(true); root.querySelectorAll('#sig').forEach(x => x.remove()); document.body.appendChild(root); root.style.cssText = 'position:absolute;left:-9999px'; const t = root.innerText.replace(/模組一/g, 'Module 1').replace(/模組二/g, 'Module 2'); root.remove(); return (t.match(/\\d+(?:\\.\\d+)?/g) || []).sort(); }"""
HSCROLL = "document.documentElement.scrollWidth > document.documentElement.clientWidth + 1"
OVER = """() => { const vw = document.documentElement.clientWidth, out = [];
  // 自己有左右捲動的容器（例如商業方案頁的角色導覽列 .biz-nav-track，手機上本來就是左右滑）裡面的元素超出視窗是設計如此，不算
  const inScroller = e => { for (let a = e.parentElement; a && a !== document.documentElement; a = a.parentElement) { const ox = getComputedStyle(a).overflowX; if (ox === 'auto' || ox === 'scroll') return true } return false };
  document.querySelectorAll('.panel.active *, header *, footer *').forEach(e => { if (e.closest('nav.main,svg,.pico-dock,.pico-panel,.tablebox,[hidden]') || inScroller(e)) return; const r = e.getBoundingClientRect(); if (r.width && r.height && getComputedStyle(e).position !== 'fixed' && r.right > vw + 1) out.push(e.tagName + '.' + String(e.className).slice(0, 30) + ' ' + Math.round(r.right)); });
  return out.slice(0, 8); }"""

PAGES = [("#home", None), ("#game", None), ("#enterprise", None), ("#detect", None), ("#defense", None), ("#defense", STATE_DATA), ("#defense", STATE_NOGT)]
def label(h, st): return h + ("（有前後資料）" if st is STATE_DATA else "（沒有正確答案）" if st is STATE_NOGT else "")

with sync_playwright() as p:
    b = launch(p)
    # ===== 1. 每頁、兩種寬度：英文版沒有殘留中文、沒有橫向捲軸、數字與中文版相同 =====
    for w, h in ((1280, 900), (390, 844)):
        for hash_, st in PAGES:
            ctx, pg, errs = open_page(b, hash_, "en", w, h, st)
            res = pg.evaluate(RESIDUE); en_nums = pg.evaluate(NUMS); en_over = pg.evaluate(OVER); hs = pg.evaluate(HSCROLL)
            lang = pg.evaluate("document.documentElement.lang")
            if hash_ in ("#home", "#defense") and st is None or (hash_ == "#defense" and st is STATE_DATA):
                pg.screenshot(path=f"{OUT}/en-{w}-{hash_[1:]}{'-data' if st is STATE_DATA else ''}.png", full_page=True)
            ctx.close()
            ctx, pg, errs2 = open_page(b, hash_, "zh", w, h, st)
            zh_nums = pg.evaluate(NUMS); zh_over = pg.evaluate(OVER); zh_res = pg.evaluate("() => document.documentElement.lang"); ctx.close()
            check(f"E1 {w}px {label(hash_, st)}：英文版沒有殘留中文（頁面上所有文字節點與屬性）", lang == "en" and not res and not errs, (lang, res[:6], errs))
            if hash_ != "#game":
                check(f"E2 {w}px {label(hash_, st)}：英文版與中文版的數字完全相同（沒有改到、也沒有多出數字）", en_nums == zh_nums, (sorted(set(en_nums) ^ set(zh_nums)), len(en_nums), len(zh_nums)))
            check(f"E3 {w}px {label(hash_, st)}：沒有橫向捲軸，且沒有元素超出視窗（比中文版多出來的才算）", not hs and not [x for x in en_over if x not in zh_over], (hs, en_over))

    # ===== 2. 英文切回中文：畫面與直接開中文版完全一樣 =====
    for hash_, st in (("#home", None), ("#enterprise", None), ("#detect", None), ("#defense", STATE_DATA), ("#defense", STATE_NOGT)):
        ctx, pg, errs = open_page(b, hash_, "zh", 1280, 900, st); base = pg.evaluate(TEXTS)
        pg.click("#lang-btn"); pg.wait_for_timeout(1600); en = pg.evaluate(TEXTS)
        pg.click("#lang-btn"); pg.wait_for_timeout(1600); back = pg.evaluate(TEXTS)
        diff = [x for x in back if x not in base] + [x for x in base if x not in back]
        check(f"R1 {label(hash_, st)}：中文→英文→中文，畫面文字與屬性回到原樣", back and sorted(back) == sorted(base) and en != base and not errs, (diff[:6], errs))
        ctx.close()

    # ===== 3. 切換、記住、換頁 =====
    ctx, pg, errs = open_page(b, "#home", None)
    check("S1 預設是中文，按鈕寫「EN」", pg.evaluate("document.documentElement.lang") == "zh-Hant" and pg.inner_text("#lang-btn") == "EN")
    pg.click("#lang-btn"); pg.wait_for_timeout(400)
    check("S2 按下去變英文：<html lang>、標題、按鈕「中文」、朗讀說明", pg.evaluate("document.documentElement.lang") == "en" and "Smart hardware security" in pg.title() and pg.inner_text("#lang-btn") == "中文" and pg.get_attribute("#lang-btn", "aria-label") == "Switch to Chinese")
    check("S3 選單與首頁大標變英文", [pg.inner_text(f"nav.main a[data-tab={t}]") for t in ("home", "game", "detect", "defense", "enterprise")] == ["Home", "Detective Game", "Detect", "Defense", "Business"] and "Invisible threats" in pg.inner_text("#v-home h1"))
    pg.reload(); pg.wait_for_timeout(700)
    check("S4 重新整理後仍是英文（localStorage）", pg.evaluate("document.documentElement.lang") == "en" and "Invisible threats" in pg.inner_text("#v-home h1") and not pg.evaluate(RESIDUE))
    for t, word in (("game", "Detective Game"), ("detect", "Detect"), ("defense", "Defense"), ("enterprise", "Business"), ("home", "Home")):
        pg.click(f"nav.main a[data-tab={t}]"); pg.wait_for_timeout(450)
        check(f"S5 換到「{t}」頁後仍是英文、沒有殘留中文", pg.evaluate("document.documentElement.lang") == "en" and not pg.evaluate(RESIDUE), pg.evaluate(RESIDUE)[:5])
    check("S6 英文版：首頁大標沒有被撐破（字級縮小規則生效）", pg.evaluate("parseFloat(getComputedStyle(document.querySelector('#v-home h1')).fontSize)") <= 66.5)
    pg.goto(BASE + "?lang=zh#home"); pg.wait_for_timeout(500)
    check("S7 網址 ?lang=zh 優先並記住：下次沒帶參數也是中文", pg.evaluate("document.documentElement.lang") == "zh-Hant" and pg.evaluate("localStorage.getItem('sca-lang')") == "zh")
    pg.goto(BASE + "#home"); pg.reload(); pg.wait_for_timeout(500)
    check("S8 沒帶參數、記住的是中文：保持中文", pg.evaluate("document.documentElement.lang") == "zh-Hant")
    pg.goto(BASE + "?lang=en#home"); pg.wait_for_timeout(500)
    check("S9 網址 ?lang=en 直接開英文版，並記住", pg.evaluate("document.documentElement.lang") == "en" and pg.evaluate("localStorage.getItem('sca-lang')") == "en")
    check("S10 英文版載入後畫面可見（沒有卡在 i18n-wait）", pg.evaluate("!document.documentElement.classList.contains('i18n-wait') && getComputedStyle(document.body).visibility") == "visible")
    check("S11 沒有 JS 錯誤", not errs, errs)
    ctx.close()

    # ===== 4. 皮可聊天：常見問題（用 id 對照）、使用者輸入不翻、Gemini 回答不翻 =====
    D = open(f"{ROOT}/static/js/i18n-dict.js", encoding="utf-8").read()
    ctx, pg, errs = open_page(b, "#detect", "en")
    pg.click("#pico-launch"); pg.wait_for_timeout(700)
    chips = [pg.inner_text(f"#pico-chips button:nth-of-type({i})") for i in range(2, 8)]   # 第 1 顆是「網站導覽」
    check("F1 英文版：6 個常見問題按鈕都是英文", len(chips) == 6 and not any(re.search(r"[一-鿿]", c) for c in chips) and chips[0] == "What is this site?", chips)
    check("F2 空白狀態與輸入框是英文（含 question 表情）", "Any question for Pico" in pg.inner_text("#pico-empty") or "attach" in pg.inner_text("#pico-empty"))
    check("F3 輸入框 placeholder 與按鈕的說明是英文", pg.get_attribute("#pico-input", "placeholder") == "Ask Pico..." and not re.search(r"[一-鿿]", pg.get_attribute("#pico-expand", "aria-label")), (pg.get_attribute("#pico-input", "placeholder"), pg.get_attribute("#pico-expand", "aria-label")))
    pg.click("#pico-chips button:nth-of-type(2)"); pg.wait_for_timeout(900)
    msgs = pg.evaluate("[...document.querySelectorAll('#pico-body .chat-msg')].map(e => e.className + '|' + e.innerText)")
    check("F4 點常見問題：問題與預寫答案都是英文（對照設計稿字典）", len(msgs) == 2 and "What is this website for?" in msgs[0] and msgs[1].startswith("chat-msg pico|This is the") or (len(msgs) == 2 and not re.search(r"[一-鿿]", msgs[0] + msgs[1])), msgs)
    pg.fill("#pico-input", "高"); pg.press("#pico-input", "Enter"); pg.wait_for_timeout(900)
    user = pg.evaluate("[...document.querySelectorAll('#pico-body .chat-msg.user')].map(e => e.innerText)")
    gem = pg.evaluate("[...document.querySelectorAll('#pico-body .chat-msg.pico')].map(e => e.innerText).pop()")
    check("F5 使用者自己輸入的字不翻（輸入「高」仍是「高」）、Gemini 回答維持原文", user[-1] == "高" and "不翻譯" in gem, (user, gem))
    pg.click("#lang-btn"); pg.wait_for_timeout(500)
    check("F6 切回中文：常見問題的對話也變回中文原文", "這個網站是做什麼的？" in pg.inner_text("#pico-body") and not re.search(r"What is this", pg.inner_text("#pico-body")))
    ctx.close()
    # 後端文字改了（id 不變）：仍然是英文
    faq2 = [dict(x, label=x["label"] + "（改）", question=x["question"] + "（改）", answer=x["answer"] + "（改）") for x in FAQ_ZH]
    ctx, pg, errs = open_page(b, "#detect", "en", faq=faq2)
    pg.click("#pico-launch"); pg.wait_for_timeout(700)
    chips = [pg.inner_text(f"#pico-chips button:nth-of-type({i})") for i in range(2, 8)]   # 第 1 顆是「網站導覽」
    check("F7 用 id 對照：後端改了中文字，常見問題按鈕仍是英文", chips[0] == "What is this site?" and not any(re.search(r"[一-鿿]", c) for c in chips), chips)
    ctx.close()

    # ===== 5. 防禦頁英文：網站名稱不重複、防禦說明泡泡與聊天 =====
    ctx, pg, errs = open_page(b, "#defense", "en", state=STATE_DATA)
    names = pg.evaluate("[...document.querySelectorAll('#df-res .sitebar .lab > span:first-child')].map(e => e.innerText.trim())")
    check("D1 網站類別只寫英文名稱（不是「Chat Chat」）", names and all(n in ("Chat", "Search", "Video", "Game") or n.startswith(("Chat", "Search", "Video", "Game")) for n in names) and not any(re.search(r"(\w+) \1", n) for n in names), names)
    pg.click(".defc.da .btn:has-text('How it works')"); pg.wait_for_timeout(500)
    bub = pg.inner_text("#pico-bubble")
    check("D2 防禦 A「How it works」的泡泡是英文", "Defense A" in bub and not re.search(r"[一-鿿]", bub), bub[:200])
    pg.click("#pico-launch"); pg.wait_for_timeout(600)
    txt = pg.inner_text("#pico-body")
    check("D3 打開聊天後，說明原理的內容是英文，沒有中文", "Defense A" in txt and not re.search(r"[一-鿿]", txt), txt[:300])
    ctx.close()
    for lang, w in (("en", 1280), ("en", 390)):
        ctx, pg, errs = open_page(b, "#home", lang, w, 900 if w > 600 else 844)
        hdr = pg.evaluate("(() => { const h = document.querySelector('header.top').getBoundingClientRect(), b = document.getElementById('lang-btn').getBoundingClientRect(); return {hw: h.width, bl: b.left, br: b.right, bt: b.top, bb: b.bottom, vw: innerWidth}; })()")
        check(f"H1 {w}px 英文版頁首：語言按鈕完整在視窗內", hdr["bl"] >= 0 and hdr["br"] <= hdr["vw"] + 0.5 and hdr["bb"] > hdr["bt"], hdr)
        pg.screenshot(path=f"{OUT}/en-header-{w}.png", clip={"x": 0, "y": 0, "width": hdr["vw"], "height": 150})
        ctx.close()
    b.close()
print(f"\n{sum(results)} passed, {len(results)-sum(results)} failed"); sys.exit(0 if all(results) else 1)
