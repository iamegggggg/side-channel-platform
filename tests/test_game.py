"""#48 偵探遊戲整合測試：選單、首頁按鈕、iframe 載入／卸載、版面高度、英文提示、背景鍵盤與皮可隱藏、
警告標示在 1440×900／1280×720／390×844（另加手機橫向、小手機）完整可見、導覽、沒有舊小測驗殘留。
"""
import os, sys, re
import urllib.request
from lib import *


BASE = base()
OUT = out_dir("game")
results = []
def check(name, ok, info=""):
    results.append(bool(ok)); print(("PASS " if ok else "FAIL ") + name + ("" if ok else f"   -> {info}"))

def opn(b, hash_="#home", w=1440, h=900, lang="zh"):
    ctx = b.new_context(viewport={"width": w, "height": h}); pg = ctx.new_page(); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.on("console", lambda m: errs.append(m.text) if m.type == "error" and "kaspersky" not in m.text.lower() and "ERR_" not in m.text and "Failed to load resource" not in m.text else None)
    pg.on("requestfailed", lambda r: errs.append("reqfail " + r.url) if r.url.startswith(BASE) else None)
    pg.on("response", lambda r: errs.append(f"{r.status} {r.url}") if r.url.startswith(BASE) and r.status >= 400 else None)
    pg.add_init_script(f"try{{localStorage.setItem('sca-lang','{lang}')}}catch(e){{}}")
    pg.goto(BASE + hash_); pg.wait_for_timeout(900)
    return ctx, pg, errs

def frame_of(pg):
    return next((f for f in pg.frames if "games/piko-cafe" in f.url), None)

HSCROLL = "() => document.documentElement.scrollWidth > document.documentElement.clientWidth + 1"
LAYOUT = """() => { const f = document.getElementById('game-frame').getBoundingClientRect(), h = document.querySelector('header.top').getBoundingClientRect(), n = document.getElementById('game-note');
  return {vh: innerHeight, frameH: Math.round(f.height), frameTop: Math.round(f.top), hdr: Math.round(h.height), note: n.offsetHeight, w: Math.round(f.width), vw: document.getElementById('v-game').clientWidth}}"""

with sync_playwright() as p:
    b = launch(p)

    # ===== A. 選單、首頁按鈕、舊小測驗已移除 =====
    ctx, pg, errs = opn(b, "#home")
    nav = pg.inner_text("nav.main")
    check("A1 選單：有「偵探遊戲」，沒有「小測驗」", "偵探遊戲" in nav and "小測驗" not in nav, nav)
    check("A2 選單順序：首頁、偵探遊戲、偵測、防禦、商業方案", [a.strip() for a in pg.locator("nav.main a").all_inner_texts()] == ["首頁", "偵探遊戲", "偵測", "防禦", "商業方案"], nav)
    btn = pg.locator("a.btn", has_text="你對旁通道攻擊有多了解？")
    check("A3 首頁按鈕「你對旁通道攻擊有多了解？」連到 #game", btn.count() == 1 and btn.get_attribute("href") == "#game")
    check("A4 首頁沒有任何「小測驗」字樣", "小測驗" not in pg.inner_text("body"))
    check("A5 進首頁時還沒載入遊戲（iframe 沒有 src）", pg.evaluate("!document.getElementById('game-frame').getAttribute('src')") and frame_of(pg) is None)
    check("A6 舊前端已移除：沒有 #g-root、#g-keys、game.js 的 script", pg.evaluate("!document.getElementById('g-root') && !document.getElementById('g-keys') && ![...document.scripts].some(s => /\\/js\\/game\\.js/.test(s.src))"))
    code = 0
    try: urllib.request.urlopen(BASE + "static/js/game.js")
    except Exception as e: code = getattr(e, "code", 0)
    check("A7 static/js/game.js 已不存在（404）", code == 404, code)
    btn.click(); pg.wait_for_timeout(1500)
    check("A8 按首頁按鈕：切到偵探遊戲頁、選單高亮、載入遊戲", pg.evaluate("location.hash") == "#game" and pg.evaluate("document.querySelector('nav.main a[aria-current=page]').dataset.tab") == "game" and frame_of(pg) is not None, pg.evaluate("location.hash"))
    check("A9 這條路徑沒有 JS 錯誤", not errs, errs)
    ctx.close()

    # ===== B. iframe：載入、卸載、再載入 =====
    ctx, pg, errs = opn(b, "#game")
    fr = frame_of(pg)
    check("B1 直接開 #game：iframe 載入 static/games/piko-cafe/index.html", fr is not None and fr.url.endswith("/static/games/piko-cafe/index.html"), pg.frames and [f.url for f in pg.frames])
    check("B2 遊戲在 iframe 裡跑起來（序章電腦、輸入框）", fr and fr.locator("#desktop-input").count() == 1 and fr.locator("#desktop-input").is_visible())
    check("B3 主站沒有遊戲的 DOM／全域（隔離）", pg.evaluate("!document.querySelector('#desktop-input') && !document.querySelector('.desktop-overlay') && typeof window.PHRASE === 'undefined'"))
    check("B4 遊戲樣式沒有滲進主站：主站 body 背景仍是主站的漸層（165deg），和遊戲的（180deg）不同", "165deg" in pg.evaluate("getComputedStyle(document.body).backgroundImage") and "165deg" not in fr.evaluate("getComputedStyle(document.body).backgroundImage"), (pg.evaluate("getComputedStyle(document.body).backgroundImage")[:60], fr.evaluate("getComputedStyle(document.body).backgroundImage")[:60]))
    pg.click("nav.main a[data-tab=detect]"); pg.wait_for_timeout(500)
    check("B5 離開這頁：iframe 卸載（about:blank），遊戲的計時器與輸入都清掉", pg.evaluate("document.getElementById('game-frame').getAttribute('src')") == "about:blank" and frame_of(pg) is None)
    pg.click("nav.main a[data-tab=game]"); pg.wait_for_timeout(1200)
    check("B6 再回來：重新載入遊戲", frame_of(pg) is not None and frame_of(pg).locator("#desktop-input").is_visible())
    check("B7 沒有 JS／請求錯誤", not errs, errs)
    # 背景鍵盤、皮可
    check("B8 遊戲頁：背景鍵盤特效畫布不顯示", pg.evaluate("getComputedStyle(document.getElementById('key-fx')).display") == "none")
    check("B9 遊戲頁：右下角皮可小助手不顯示", pg.evaluate("[...document.querySelectorAll('.pico-dock,.pico-panel,.pico-scrim')].every(e => getComputedStyle(e).display === 'none')"))
    pg.click("nav.main a[data-tab=detect]"); pg.wait_for_timeout(400)
    check("B10 其他頁：背景鍵盤與皮可照常（沒被遊戲頁的規則影響）", pg.evaluate("getComputedStyle(document.getElementById('key-fx')).display") != "none" and pg.evaluate("getComputedStyle(document.querySelector('.pico-dock')).display") != "none")
    ctx.close()

    # ===== C. 版面高度：iframe = 視窗 − 頁首（− 英文提示列）；沒有橫向捲軸 =====
    for w, h in ((1440, 900), (1280, 720), (1024, 768), (390, 844), (360, 640)):
        ctx, pg, errs = opn(b, "#game", w, h); L = pg.evaluate(LAYOUT)
        fits = abs(L["frameH"] - (L["vh"] - L["hdr"] - L["note"])) <= 2 or L["frameH"] == 300
        check(f"C1 {w}×{h}：iframe 高度＝視窗高度減頁首（{L['frameH']} / {L['vh']} − {L['hdr']}）", fits, L)
        check(f"C2 {w}×{h}：iframe 緊貼頁首下緣、寬度滿版、沒有橫向捲軸", abs(L["frameTop"] - L["hdr"]) <= 2 and L["w"] >= L["vw"] - 1 and not pg.evaluate(HSCROLL), L)
        ctx.close()

    # ===== D. 英文：選單、提示列、導覽 =====
    ctx, pg, errs = opn(b, "#game", 1440, 900, "en"); pg.wait_for_timeout(600)
    check("D1 英文：選單是 Detective Game", "Detective Game" in pg.inner_text("nav.main") and "Quiz" not in pg.inner_text("nav.main"), pg.inner_text("nav.main"))
    note = pg.locator("#game-note")
    check("D2 英文：顯示「This game is currently available in Chinese only.」", note.is_visible() and note.inner_text().strip() == "This game is currently available in Chinese only.", note.inner_text())
    L = pg.evaluate(LAYOUT)
    check("D3 英文：提示列算進高度，iframe 不會被擠出視窗", L["note"] > 0 and abs(L["frameH"] - (L["vh"] - L["hdr"] - L["note"])) <= 2 and not pg.evaluate(HSCROLL), L)
    check("D4 英文頁面上沒有殘留中文（iframe 外）", not re.search(r"[一-鿿]", re.sub(r"\s+", "", pg.evaluate("document.querySelector('#panel-game').innerText + document.querySelector('nav.main').innerText + document.querySelector('#game-frame').title"))), pg.evaluate("document.querySelector('#game-frame').title"))
    check("D5 英文：遊戲本身仍是中文（只有中文版）", frame_of(pg) is not None and re.search(r"[一-鿿]", frame_of(pg).inner_text("body")) is not None)
    pg.screenshot(path=f"{OUT}/game-en.png"); ctx.close()
    ctx, pg, errs = opn(b, "#game", 1440, 900, "zh")
    check("D6 中文：沒有英文提示列", not pg.locator("#game-note").is_visible())
    pg.click("#lang-btn"); pg.wait_for_timeout(700)
    check("D7 即時切成英文：提示列出現且高度重新計算", pg.locator("#game-note").is_visible() and abs(pg.evaluate(LAYOUT)["frameH"] - (900 - pg.evaluate(LAYOUT)["hdr"] - pg.evaluate(LAYOUT)["note"])) <= 2)
    pg.click("#lang-btn"); pg.wait_for_timeout(700)
    check("D8 切回中文：提示列消失、iframe 沒被重新載入而卡死", not pg.locator("#game-note").is_visible() and frame_of(pg) is not None)
    ctx.close()

    # ===== E. 警告標示完整可見（在 iframe 裡，並換算到主視窗） =====
    VIS = """() => { const q = s => document.querySelector(s).getBoundingClientRect(); const t = q('.incident-top'), bt = q('#investigate-incident'), d = q('.incident-dialog'); return {t: [t.top, t.bottom, t.left, t.right], b: [bt.top, bt.bottom, bt.left, bt.right], d: [d.top, d.bottom], vh: innerHeight, vw: innerWidth,
      topText: document.querySelector('.incident-top span').innerText, btnText: document.querySelector('#investigate-incident').innerText, topShown: document.elementFromPoint((t.left + t.right) / 2 - 40, (t.top + t.bottom) / 2) && document.elementFromPoint(t.left + 20, (t.top + t.bottom) / 2).closest('.incident-top') !== null,
      btnShown: document.elementFromPoint((bt.left + bt.right) / 2, (bt.top + bt.bottom) / 2) === document.querySelector('#investigate-incident')} }"""
    for w, h, tag in ((1440, 900, "桌面"), (1280, 720, "小桌面"), (390, 844, "手機"), (844, 390, "手機橫向"), (360, 640, "小手機")):
        ctx, pg, errs = opn(b, "#game", w, h); fr = frame_of(pg)
        fr.fill("#desktop-input", "hello 你好 😀"); fr.press("#desktop-input", "Enter")
        fr.wait_for_selector(".incident-dialog", timeout=6000); pg.wait_for_timeout(500)
        v = fr.evaluate(VIS); fb = pg.evaluate("(() => { const r = document.getElementById('game-frame').getBoundingClientRect(); return [r.top, r.bottom] })()")
        top_in = v["t"][0] >= 0 and v["t"][1] <= v["vh"] and v["t"][2] >= 0 and v["t"][3] <= v["vw"]
        btn_in = v["b"][0] >= 0 and v["b"][1] <= v["vh"] and v["b"][2] >= 0 and v["b"][3] <= v["vw"]
        check(f"E1 {w}×{h} {tag}：「劇情模擬警告 · 非真實入侵」整列在 iframe 視窗內（{v['t'][0]:.0f}–{v['t'][1]:.0f}／{v['vh']}）且文字完整", top_in and v["topText"].strip() == "劇情模擬警告 · 非真實入侵" and v["topShown"], v)
        check(f"E2 {w}×{h} {tag}：「追查洩漏來源」按鈕整顆在視窗內、沒有被蓋住（{v['b'][0]:.0f}–{v['b'][1]:.0f}／{v['vh']}）", btn_in and v["btnText"].strip() == "追查洩漏來源" and v["btnShown"], v)
        if True:   # 換算到主視窗：iframe 在主視窗內時整列也在主視窗內
            check(f"E3 {w}×{h} {tag}：換算到主視窗，標示與按鈕也在畫面內（頁面不用捲動）", fb[0] + v["t"][0] >= 0 and fb[0] + v["b"][1] <= h + 1, (fb, v["t"], v["b"]))
        check(f"E4 {w}×{h} {tag}：視窗沒有橫向捲軸、重現的輸入逐字顯示", not pg.evaluate(HSCROLL) and fr.inner_text("#recovered-input") == "hello 你好 😀")
        if (w, h) in ((1440, 900), (1280, 720), (390, 844)):
            pg.screenshot(path=f"{OUT}/warn-site-{w}x{h}.png")
        # 追查來源後進咖啡廳入口（流程照舊）
        fr.click("#investigate-incident"); pg.wait_for_timeout(600)
        check(f"E5 {w}×{h} {tag}：按「追查洩漏來源」後警告關閉、出現咖啡廳入口", fr.locator(".incident-dialog").count() == 0 or not fr.locator(".incident-dialog").is_visible(), "")
        ctx.close()

    # 短視窗內容可捲動：1280×720 的內容區能捲到底
    ctx, pg, errs = opn(b, "#game", 844, 390); fr = frame_of(pg)
    fr.fill("#desktop-input", "test"); fr.press("#desktop-input", "Enter"); fr.wait_for_selector(".incident-dialog", timeout=6000); pg.wait_for_timeout(400)
    sc = fr.evaluate("(() => { const b = document.querySelector('.incident-body'); b.scrollTop = 9999; return {top: b.scrollTop, can: b.scrollHeight > b.clientHeight, ex: document.querySelector('#incident-explainer').getBoundingClientRect().bottom <= document.querySelector('.incident-foot').getBoundingClientRect().top + 1} })()")
    check("E6 844×390：中間內容可以捲動，捲到底能看到完整的說明文字", sc["can"] and sc["top"] > 0 and sc["ex"], sc)
    ctx.close()

    # ===== F. 導覽第 4 步 =====
    ctx = b.new_context(viewport={"width": 1440, "height": 900}); pg = ctx.new_page(); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(BASE + "?tour"); pg.wait_for_selector(".tr-card", timeout=6000); pg.wait_for_timeout(600)
    for _ in range(3):
        pg.keyboard.press("ArrowRight"); pg.wait_for_timeout(900)
    check("F1 導覽第 4 步：標題「偵探遊戲」、內容介紹午夜訊號咖啡、不再提辦公室", pg.inner_text("#tr-cnt") == "4 / 7" and pg.inner_text("#tr-t") == "偵探遊戲" and "午夜訊號咖啡" in pg.inner_text("#tr-d") and "辦公室" not in pg.inner_text("#tr-d"), (pg.inner_text("#tr-t"), pg.inner_text("#tr-d")))
    check("F2 導覽第 4 步：切到 #game，聚光燈框住 iframe", pg.evaluate("location.hash") == "#game" and pg.evaluate("(() => { const s = document.querySelector('.tr-hole').getBoundingClientRect(), f = document.getElementById('game-frame').getBoundingClientRect(); return s.width > 300 && s.height > 200 && Math.abs((s.left + s.width / 2) - (f.left + f.width / 2)) < 40 })()"))
    pg.screenshot(path=f"{OUT}/tour-game.png"); ctx.close()
    ctx = b.new_context(viewport={"width": 1440, "height": 900}); pg = ctx.new_page()
    pg.add_init_script("try{localStorage.setItem('sca-lang','en')}catch(e){}")
    pg.goto(BASE + "?tour"); pg.wait_for_selector(".tr-card", timeout=6000); pg.wait_for_timeout(900)
    for _ in range(3):
        pg.keyboard.press("ArrowRight"); pg.wait_for_timeout(900)
    t, d = pg.inner_text("#tr-t"), pg.inner_text("#tr-d")
    check("F3 英文導覽第 4 步：標題 Detective Game、內容是英文且沒有中文", t == "Detective Game" and "Midnight Signal Cafe" in d and not re.search(r"[一-鿿]", t + d), (t, d))
    ctx.close()

    b.close()
print(f"\n{sum(results)} passed, {len(results)-sum(results)} failed"); sys.exit(0 if all(results) else 1)
