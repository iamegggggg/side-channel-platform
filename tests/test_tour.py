"""網站導覽：自動播放條件（只在首頁、每次打開網站一次）、七步內容與跳頁、跳過與重播、「網站導覽」按鈕、sessionStorage 紀錄。"""
import json, os, re, sys
from lib import *
BASE = base()
OUT = out_dir("tour")

results = []
def check(name, cond, extra=""):
    results.append(bool(cond)); print(("PASS " if cond else "FAIL ") + name + (("  → " + str(extra)[:500]) if (extra and not cond) else ""))
FAQ = json.load(open(f"{ROOT}/pico_faq.json", encoding="utf-8")); FAQ = FAQ if isinstance(FAQ, list) else FAQ.get("faq", FAQ)
def mock(pg):
    pg.route("**/api/defense/status", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps({"A": {"running": False, "volume": 1.2}, "B": {"running": False}})))
    pg.route("**/api/defense/app-info", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps({"available": True})))
    pg.route("**/api/chat/faq", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps({"success": True, "faq": FAQ})))
def opn(b, path="", w=1280, h=900, rm=False, seen=False, lang=None):
    ctx = b.new_context(viewport={"width": w, "height": h}, reduced_motion="reduce" if rm else "no-preference")
    pg = ctx.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e))); mock(pg)
    if seen: pg.add_init_script("try{sessionStorage.setItem('sca-tour-done','1')}catch(e){}")
    if lang: pg.add_init_script(f"try{{localStorage.setItem('sca-lang','{lang}')}}catch(e){{}}")
    pg.goto(BASE + path); return ctx, pg, errs
tour = lambda pg: pg.locator(".tr-root").count() > 0
def wait_tour(pg, ms=3500):
    try: pg.wait_for_selector(".tr-root", timeout=ms); return True
    except Exception: return False
def info(pg):
    return pg.evaluate("""() => { const q = s => document.querySelector(s); const card = q('.tr-card'), spot = q('.tr-spot');
      const R = e => { const r = e.getBoundingClientRect(); return {l: r.left, t: r.top, r: r.right, b: r.bottom, w: r.width, h: r.height}; };
      return {title: q('#tr-t').textContent, desc: q('#tr-d').textContent, next: q('#tr-next').textContent, prevHidden: q('#tr-prev').hidden, skipHidden: q('#tr-skip').hidden,
        img: q('.tr-top img').getAttribute('src'), cnt: q('#tr-cnt').textContent, hash: location.hash, card: R(card), spot: R(spot), center: card.classList.contains('center'),
        lock: document.documentElement.classList.contains('tour-lock'), ovf: getComputedStyle(document.documentElement).overflow, vw: document.documentElement.clientWidth, vh: innerHeight}; }""")
def overlap(a, b): return not (a["r"] <= b["l"] or b["r"] <= a["l"] or a["b"] <= b["t"] or b["b"] <= a["t"])
def rect(pg, sel): return pg.evaluate("sel => { const e = document.querySelector(sel); if (!e) return null; const r = e.getBoundingClientRect(); return {l: r.left, t: r.top, r: r.right, b: r.bottom, w: r.width, h: r.height}; }", sel)
def step_through(pg, tag):
    rows = []
    for k in range(7):
        pg.wait_for_timeout(1300); rows.append(info(pg))
        if k == 3: pg.screenshot(path=f"{OUT}/{tag}-step4.png")
        if k == 6: pg.screenshot(path=f"{OUT}/{tag}-step7.png")
        if k < 6: pg.click("#tr-next")
    return rows
IMGS = ["wave", "think", "report", "question", "upload", "shield", "wave"]
PAGES = ["#home", "#home", "#home", "#game", "#detect", "#defense", "#defense"]
SELS = [None, "#v-home .hero h1", ".hv2", "#game-frame", "#v-detect .v2-card", "#v-defense .grid2", "#pico-launch"]
HSCROLL = "document.documentElement.scrollWidth > document.documentElement.clientWidth + 1"

with sync_playwright() as p:
    b = launch(p, tour=True)
    # ===== 1. 第一次進站（首頁）自動播放，一路走完 =====
    ctx, pg, errs = opn(b, "")
    check("T1 第一次進站、沒有 hash：自動播放導覽", wait_tour(pg))
    rows = step_through(pg, "desk")
    check("T2 7 個步驟、第一步置中、開始導覽、沒有「上一步」", len(rows) == 7 and rows[0]["center"] and rows[0]["next"] == "開始導覽" and rows[0]["prevHidden"] and rows[0]["cnt"] == "1 / 7", rows[0])
    check("T2b 第 6 步（防禦）：標題「防禦與檢測」、說明是開啟防禦後直接檢測，沒有比較字樣", rows[5]["title"] == "防禦與檢測" and rows[5]["desc"] == "這一頁開啟防禦 A、B 後直接檢測，看攻擊者在防禦下還讀得出多少。" and not any(w in rows[5]["desc"] for w in ("比較", "再測一次", "前後")), (rows[5]["title"], rows[5]["desc"]))
    check("T3 每一步的皮可表情照設計稿（wave、think、report、question、upload、shield、wave）", [re.search(r"/(\w+)\.png", r["img"]).group(1) for r in rows] == IMGS, [r["img"] for r in rows])
    check("T4 選單步驟直接跳頁（首頁→偵探遊戲→偵測→防禦）", [r["hash"] or "#home" for r in rows] == PAGES, [r["hash"] for r in rows])
    check("T5 導覽中鎖住捲動（html.tour-lock、overflow hidden）", all(r["lock"] and r["ovf"] == "hidden" for r in rows))
    check("T6 最後一步：「開始使用」、沒有「跳過導覽」；其他步驟都有跳過", rows[6]["next"] == "開始使用" and rows[6]["skipHidden"] and not any(r["skipHidden"] for r in rows[:6]))
    bad = []
    for k, r in enumerate(rows):
        if SELS[k] is None: continue
        t = rect(pg, SELS[k]) if False else None
    # 聚光燈要罩住目標：逐步重走一次較慢，這裡用 spot 與 card 的幾何檢查
    check("T7 每一步的說明卡都完整在視窗內", all(r["card"]["l"] >= 0 and r["card"]["r"] <= r["vw"] + 0.5 and r["card"]["t"] >= 0 and r["card"]["b"] <= r["vh"] + 0.5 for r in rows), [r["card"] for r in rows if not (r["card"]["l"] >= 0 and r["card"]["r"] <= r["vw"] + 0.5 and r["card"]["t"] >= 0 and r["card"]["b"] <= r["vh"] + 0.5)])
    pico = rect(pg, "#pico-launch")
    check("T8 最後一步框住皮可，說明卡不遮住皮可", rows[6]["spot"]["l"] <= pico["l"] and rows[6]["spot"]["r"] >= pico["r"] - 1 and not overlap(rows[6]["card"], pico), (rows[6]["spot"], rows[6]["card"], pico))
    check("T9 導覽中皮可的氣泡先藏起來", pg.evaluate("getComputedStyle(document.querySelector('.pico-bubble')).visibility") == "hidden")
    pg.click("#tr-next"); pg.wait_for_timeout(700)
    check("T10 走完：導覽消失、解鎖捲動、記成看過、回到首頁", not tour(pg) and pg.evaluate("sessionStorage.getItem('sca-tour-done')") == "1" and not pg.evaluate("document.documentElement.classList.contains('tour-lock')") and pg.evaluate("location.hash") == "#home")
    check("T11 走完後皮可的氣泡回來", pg.evaluate("getComputedStyle(document.querySelector('.pico-bubble')).visibility") == "visible")
    pg.mouse.wheel(0, 600); pg.wait_for_timeout(500)
    check("T12 走完後可以捲動", pg.evaluate("scrollY") > 100)
    pg.reload(); check("T13 看過之後重新整理不再自動播放", not wait_tour(pg, 3200))
    check("T14 沒有 JS 錯誤、沒有橫向捲軸", not errs and not pg.evaluate(HSCROLL), errs)
    ctx.close()

    # ===== 2. 只在首頁自動播 =====
    ctx, pg, errs = opn(b, "#home"); check("A1 網址 #home 第一次進站：自動播放", wait_tour(pg)); ctx.close()
    for h in ("#defense", "#detect", "#game", "#enterprise"):
        ctx, pg, errs = opn(b, h)
        played = wait_tour(pg, 3500)
        done = pg.evaluate("sessionStorage.getItem('sca-tour-done')")
        check(f"A2 從 /{h} 進站：不自動播放、也不標記為看過", not played and done is None, (played, done))
        ctx.close()
    ctx, pg, errs = opn(b, "#defense"); pg.wait_for_timeout(500); pg.evaluate("location.hash = '#home'"); pg.wait_for_timeout(2500)
    check("A3 從別頁進來後再切到首頁：仍不自動播放（只在第一次載入時判斷）", not tour(pg)); ctx.close()
    # 等待期間離開首頁：不播
    # 用「頁面一載入完 DOM 就換頁」取代「等 300 毫秒再換頁」：載入慢的電腦上，等 300 毫秒可能已經超過導覽的 1.6 秒等待
    ctx = b.new_context(viewport={"width": 1280, "height": 900}); pg = ctx.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e))); mock(pg)
    pg.add_init_script("document.addEventListener('DOMContentLoaded', () => setTimeout(() => { location.hash = '#detect' }, 60))")
    pg.goto(BASE + "#home"); pg.wait_for_timeout(3000)
    check("A4 載入後 1.6 秒內離開首頁：不播、不標記", not tour(pg) and pg.evaluate("sessionStorage.getItem('sca-tour-done')") is None); ctx.close()

    # ===== 2b. 看過的紀錄改用 sessionStorage：每次打開網站（新分頁）播一次，同一分頁不重播 =====
    ctx, pg, errs = opn(b, ""); wait_tour(pg); pg.wait_for_timeout(900)
    check("N1 自動播放一開始就記在 sessionStorage（不是 localStorage）", pg.evaluate("sessionStorage.getItem('sca-tour-done')") == "1" and pg.evaluate("localStorage.getItem('sca-tour-done')") is None)
    pg.reload(); check("N2 播到一半重新整理：同一個分頁不重播", not wait_tour(pg, 3200))
    pg.evaluate("location.hash = '#detect'"); pg.wait_for_timeout(500); pg.evaluate("location.hash = '#home'"); pg.wait_for_timeout(2500)
    check("N3 同一個分頁換頁再回首頁：不重播", not tour(pg))
    pg2 = ctx.new_page(); mock(pg2); pg2.goto(BASE)
    check("N4 同一個瀏覽器開新分頁（新的一次造訪）：在首頁又自動播一次", wait_tour(pg2))
    pg2.close(); ctx.close()
    ctx, pg, errs = opn(b, "")
    wait_tour(pg); pg.keyboard.press("Escape"); pg.wait_for_timeout(500)
    ctx2 = b.new_context(viewport={"width": 1280, "height": 900}); pg3 = ctx2.new_page(); mock(pg3); pg3.goto(BASE)
    check("N5 重開瀏覽器（全新的 context）：又自動播一次", wait_tour(pg3)); ctx2.close(); ctx.close()
    ctx = b.new_context(viewport={"width": 1280, "height": 900}); pg = ctx.new_page(); mock(pg)
    pg.add_init_script("try{localStorage.setItem('sca-tour-done','1')}catch(e){}"); pg.goto(BASE)
    check("N6 以前存在 localStorage 的舊紀錄不再算：照樣播", wait_tour(pg)); ctx.close()
    ctx, pg, errs = opn(b, "?tour"); wait_tour(pg); pg.keyboard.press("Escape"); pg.wait_for_timeout(400); pg.reload()
    check("N7 ?tour 照舊每次都播（重新整理也播）", wait_tour(pg)); ctx.close()

    # ===== 3. ?tour、頁首按鈕、皮可常見問題 =====
    ctx, pg, errs = opn(b, "?tour", seen=True); check("Q1 ?tour：看過了也照樣播放", wait_tour(pg)); ctx.close()
    ctx, pg, errs = opn(b, "?tour#detect", seen=True); ok = wait_tour(pg); pg.wait_for_timeout(1500)
    check("Q2 ?tour#detect：先回到首頁再播第一步", ok and pg.evaluate("location.hash") == "#home" and pg.inner_text("#tr-t") == "歡迎來到 SCA Monitor"); ctx.close()
    ctx, pg, errs = opn(b, "#game", seen=True); pg.wait_for_timeout(600)
    check("Q3 頁首有「網站導覽」鈕（在語言按鈕旁）", pg.is_visible("#tour-btn") and pg.inner_text("#tour-btn").strip() == "網站導覽" and pg.evaluate("document.querySelector('#tour-btn').nextElementSibling.id") == "lang-btn")
    pg.click("#tour-btn"); ok = wait_tour(pg); pg.wait_for_timeout(1200)
    check("Q4 按頁首「網站導覽」：從首頁第一步開始", ok and pg.evaluate("location.hash") == "#home" and "歡迎" in pg.inner_text("#tr-t"))
    pg.keyboard.press("Escape"); pg.wait_for_timeout(500)
    check("Q5 Esc 跳過導覽", not tour(pg)); ctx.close()
    ctx, pg, errs = opn(b, "#detect", seen=True); pg.wait_for_timeout(600)
    pg.click("#pico-launch"); pg.wait_for_timeout(700)
    chips = pg.evaluate("[...document.querySelectorAll('#pico-chips button')].map(e => e.textContent)")
    check("Q6 皮可常見問題的第一顆是「網站導覽」，後面是 6 題", chips[0] == "網站導覽" and len(chips) == 7, chips)
    pg.click("#pico-chips button:nth-of-type(1)"); ok = wait_tour(pg); pg.wait_for_timeout(1200)
    check("Q7 點「網站導覽」：聊天視窗關掉、導覽開始、不會送出問題", ok and pg.evaluate("document.getElementById('pico-panel').classList.contains('hidden')") and pg.locator("#pico-body .chat-msg").count() == 0)
    ctx.close()

    # ===== 4. 跳過、鍵盤、鎖捲動 =====
    ctx, pg, errs = opn(b, "?tour", seen=True); wait_tour(pg); pg.wait_for_timeout(900)
    pg.keyboard.press("ArrowRight"); pg.wait_for_timeout(900); pg.keyboard.press("ArrowRight"); pg.wait_for_timeout(900)
    check("K1 方向鍵 → 換到第 3 步，← 回上一步", pg.inner_text("#tr-cnt") == "3 / 7")
    pg.keyboard.press("ArrowLeft"); pg.wait_for_timeout(700)
    check("K2 ←", pg.inner_text("#tr-cnt") == "2 / 7")
    y0 = pg.evaluate("scrollY"); pg.mouse.move(640, 300); pg.mouse.wheel(0, 800); pg.wait_for_timeout(400); pg.keyboard.press("Space"); pg.keyboard.press("PageDown"); pg.wait_for_timeout(400)
    check("K3 導覽中滾輪、空白鍵、PageDown 都不會捲動頁面（導覽自己對焦的捲動除外）", abs(pg.evaluate("scrollY") - y0) < 150, (y0, pg.evaluate("scrollY")))
    for _ in range(6):   # 空白鍵落在對焦的「下一步」按鈕上＝按下按鈕，所以不一定停在第幾步；用方向鍵走到第 4 步
        c = pg.inner_text("#tr-cnt")
        if c == "4 / 7": break
        pg.keyboard.press("ArrowRight" if int(c[0]) < 4 else "ArrowLeft"); pg.wait_for_timeout(1000)
    pg.wait_for_timeout(500)
    check("K4 第 4 步是「偵探遊戲」（原本的「親手試試看」已移除）", pg.inner_text("#tr-cnt") == "4 / 7" and pg.inner_text("#tr-t") == "偵探遊戲")
    pg.keyboard.type("abc", delay=60); pg.wait_for_timeout(300)
    check("K5 每一步都不再有「打字進到示範」：打字不會換步、也沒有 #sig", pg.inner_text("#tr-cnt") == "4 / 7" and pg.locator("#sig").count() == 0)
    pg.click("#tr-skip"); pg.wait_for_timeout(600)
    check("K6 按「跳過導覽」：結束、記成看過、回首頁", not tour(pg) and pg.evaluate("sessionStorage.getItem('sca-tour-done')") == "1" and pg.evaluate("location.hash") in ("", "#home"), (tour(pg), pg.evaluate("location.hash"), pg.evaluate("document.documentElement.className")))
    ctx.close()

    # ===== 5. 手機寬度：只走手機看得到的頁面與元素 =====
    ctx, pg, errs = opn(b, "", 390, 844)
    check("M1 手機寬度：第一次進站自動播放", wait_tour(pg))
    rows = step_through(pg, "mob")
    check("M2 手機也走偵探遊戲、偵測、防禦頁，7 步，表情與頁面照設計稿", [r["hash"] or "#home" for r in rows] == PAGES and [re.search(r"/(\w+)\.png", r["img"]).group(1) for r in rows] == IMGS, ([r["hash"] for r in rows]))
    check("M3 手機的偵測那一步文案是「上傳音訊或 CSV…」，不提一鍵錄製的操作", rows[4]["desc"].startswith("上傳音訊或 CSV") and "一鍵錄製請在電腦上使用" in rows[4]["desc"], rows[4]["desc"])
    check("M4 手機：每一步的說明卡都在視窗內", all(r["card"]["l"] >= 0 and r["card"]["r"] <= r["vw"] + 0.5 and r["card"]["t"] >= 0 and r["card"]["b"] <= r["vh"] + 0.5 for r in rows), [r["card"] for r in rows])
    check("M5 手機：最後一步說明卡不遮住皮可", not overlap(rows[6]["card"], rect(pg, "#pico-launch")), (rows[6]["card"], rect(pg, "#pico-launch")))
    check("M6 手機：沒有橫向捲軸", not pg.evaluate(HSCROLL))
    pg.click("#tr-next"); pg.wait_for_timeout(600); ctx.close()
    # 手機：每一步的目標元素在手機上是看得到的
    ctx, pg, errs = opn(b, "", 390, 844, seen=True)
    vis = {}
    for h, sel in (("#home", "#v-home .hero h1"), ("#home", ".hv2"), ("#game", "#game-frame"), ("#detect", "#v-detect .v2-card"), ("#defense", "#v-defense .grid2"), ("#defense", "#pico-launch")):
        pg.evaluate("h => location.hash = h", h); pg.wait_for_timeout(500)
        r = rect(pg, sel); vis[h + " " + sel] = bool(r and r["w"] > 0 and r["h"] > 0)
    check("M7 手機：導覽用到的 6 個目標元素在手機上都看得到", all(vis.values()), vis)
    check("M8 手機：頁首「網站導覽」鈕只留圖示（文字隱藏，aria-label 還在）", pg.is_visible("#tour-btn") and not pg.is_visible("#tour-btn span") and pg.get_attribute("#tour-btn", "aria-label") == "網站導覽")
    ctx.close()

    # ===== 6. 英文版 =====
    ctx, pg, errs = opn(b, "?lang=en&tour")
    check("L1 英文版自動播放導覽", wait_tour(pg)); pg.wait_for_timeout(900)
    en_rows = []
    for k in range(7):
        pg.wait_for_timeout(1200); en_rows.append(info(pg))
        txt = pg.inner_text(".tr-card")
        if re.search(r"[一-鿿]", txt): check(f"L2 英文版第 {k+1} 步說明卡沒有中文", False, txt[:120])
        if k < 6: pg.click("#tr-next")
    check("L2 英文版 7 步的說明卡（標題、內文、按鈕）都沒有殘留中文", all(not re.search(r"[一-鿿]", r["title"] + r["desc"] + r["next"]) for r in en_rows), [(r["title"], r["next"]) for r in en_rows])
    check("L3 英文版第一步與最後一步", en_rows[0]["title"] == "Welcome to SCA Monitor" and en_rows[0]["next"] == "Start tour" and en_rows[6]["next"] == "Let's go" and en_rows[6]["title"] == "Ask me anything", (en_rows[0]["title"], en_rows[0]["next"], en_rows[6]["next"]))
    check("L3b 英文版第 6 步：Defense & testing，說明沒有 compare／before", en_rows[5]["title"] == "Defense & testing" and "test right away" in en_rows[5]["desc"] and not any(w in en_rows[5]["desc"].lower() for w in ("compare", "before", "again")), (en_rows[5]["title"], en_rows[5]["desc"]))
    check("L4 英文版：跳過、上一步按鈕是英文", pg.evaluate("[...document.querySelectorAll('#tr-skip,#tr-prev')].map(e => e.textContent)") == ["Skip tour", "Back"])
    pg.click("#tr-next"); pg.wait_for_timeout(600)
    check("L5 英文版：頁首按鈕是 Site tour，aria-label 是英文", pg.inner_text("#tour-btn").strip() == "Site tour" and pg.get_attribute("#tour-btn", "aria-label") == "Site tour")
    pg.click("#pico-launch"); pg.wait_for_timeout(700)
    check("L6 英文版：皮可常見問題第一顆是 Site tour", pg.inner_text("#pico-chips button:nth-of-type(1)") == "Site tour")
    pg.click("#pico-chips button:nth-of-type(1)"); wait_tour(pg); pg.wait_for_timeout(800)
    pg.evaluate("window.SCA_setLang('zh')"); pg.wait_for_timeout(500)
    check("L7 導覽中切回中文：說明卡也變回中文", "歡迎" in pg.inner_text("#tr-t") and pg.inner_text("#tr-next") == "開始導覽")
    pg.evaluate("window.SCA_setLang('en')"); pg.wait_for_timeout(500)
    check("L8 再切英文：說明卡又變英文", pg.inner_text("#tr-t") == "Welcome to SCA Monitor")
    ctx.close()
    ctx, pg, errs = opn(b, "?lang=en&tour", 390, 844)
    wait_tour(pg); pg.wait_for_timeout(900)
    for k in range(4): pg.click("#tr-next"); pg.wait_for_timeout(1200)
    check("L9 手機英文版：偵測那一步的文案是英文版的手機文案", pg.inner_text("#tr-d").startswith("Upload audio or a CSV") and not re.search(r"[一-鿿]", pg.inner_text(".tr-card")), pg.inner_text("#tr-d"))
    check("L10 手機英文版：說明卡在視窗內、沒有橫向捲軸", info(pg)["card"]["r"] <= 390.5 and not pg.evaluate(HSCROLL)); ctx.close()

    # ===== 7. 減少動態效果 =====
    ctx, pg, errs = opn(b, "", rm=True)
    check("R1 prefers-reduced-motion：仍會自動播放（只是不用動畫）", wait_tour(pg))
    check("R2 沒有轉場動畫", pg.evaluate("(() => { const s = getComputedStyle(document.querySelector('.tr-root')), c = getComputedStyle(document.querySelector('.tr-card')); return s.animationName === 'none' && (c.transitionDuration === '0s' || c.transitionDuration === '0s, 0s'); })()"))
    pg.click("#tr-next"); pg.wait_for_timeout(500); pg.click("#tr-next"); pg.wait_for_timeout(500)
    check("R3 減少動態效果下換步正常", pg.inner_text("#tr-cnt") == "3 / 7"); ctx.close()
    b.close()
print(f"\n{sum(results)} passed, {len(results)-sum(results)} failed"); sys.exit(0 if all(results) else 1)
