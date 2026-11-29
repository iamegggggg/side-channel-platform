"""背景大鍵盤（滑鼠經過的鍵亮起；卡片上、手機寬度、減少動態效果、發牌桌上不亮）與皮可聊天的空白狀態。"""
import json, os, sys
from lib import *
BASE = base()
OUT = out_dir("keyfx")
results = []
def check(name, cond, extra=""):
    results.append(bool(cond)); print(("PASS " if cond else "FAIL ") + name + (("  → " + str(extra)) if (extra and not cond) else ""))
def mock(pg):
    pg.route("**/api/defense/status", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps({"A": {"running": False, "volume": 1.2}, "B": {"running": False}})))
    pg.route("**/api/defense/app-info", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps({"available": True})))
    pg.route("**/api/chat/faq", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps({"success": True, "faq": [{"id": "what-is-this", "label": "這個網站在做什麼？", "question": "q", "answer": "a"}]})))
    pg.route("**/api/chat/ask", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps({"success": True, "answer": "測試回答"})))
def opn(b, hash_="#home", w=1280, h=900, rm=False):
    ctx = b.new_context(viewport={"width": w, "height": h}, reduced_motion="reduce" if rm else "no-preference")
    pg = ctx.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e))); mock(pg)
    pg.goto(BASE + hash_); pg.wait_for_timeout(600); return ctx, pg, errs
# 畫布上「很深」的像素數（靜態鍵盤很淡，alpha 都 < 60；亮起的鍵邊框是不透明的）
STRONG = """() => { const c = document.getElementById('key-fx'), d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; let n = 0; for (let i = 3; i < d.length; i += 4) if (d[i] > 120) n++; return n; }"""
def sweep_move(pg, x0, y, x1, steps=30):
    """掃過去並回傳途中量到的最大亮點數（亮起的鍵約 0.6 秒就淡掉，只在最後量會量不到）"""
    pg.mouse.move(x0, y); peak = 0
    for k in range(1, steps + 1):
        pg.mouse.move(x0 + (x1 - x0) * k / steps, y); pg.wait_for_timeout(8)
        if k % 6 == 0: peak = max(peak, pg.evaluate(STRONG))
    return peak

with sync_playwright() as p:
    b = launch(p)
    # ===== 電腦寬度 =====
    ctx, pg, errs = opn(b)
    info = pg.evaluate("(() => { const c = document.getElementById('key-fx'), r = c.getBoundingClientRect(), s = getComputedStyle(c); return {w: r.width, h: r.height, pe: s.pointerEvents, pos: s.position, first: document.body.firstElementChild === c, z: s.zIndex}; })()")
    check("K1 背景畫布：蓋滿視窗、不擋滑鼠、在 body 最前面", info["w"] == 1280 and info["h"] == 900 and info["pe"] == "none" and info["pos"] == "fixed" and info["first"], info)
    base_strong = pg.evaluate(STRONG)
    check("K2 靜態的淡淡鍵盤有畫出來（有非透明像素，但沒有亮起的鍵）", pg.evaluate("(() => { const c = document.getElementById('key-fx'), d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; let n = 0; for (let i = 3; i < d.length; i += 4) if (d[i] > 0) n++; return n; })()") > 20000 and base_strong == 0, base_strong)
    peak = sweep_move(pg, 20, 560, 60)
    check("K3 滑鼠滑過左側空白處：有鍵亮起", peak > 300, peak)
    pg.screenshot(path=f"{OUT}/lit.png")
    pg.wait_for_timeout(1000)
    check("K4 約 1 秒後淡掉、回到只有靜態鍵盤", pg.evaluate(STRONG) == 0, pg.evaluate(STRONG))
    # 在卡片上
    box = pg.locator("#v-home .hv2").bounding_box()
    pk = sweep_move(pg, box["x"] + 20, box["y"] + 200, box["x"] + box["width"] - 20)
    check("K5 滑鼠在卡片上：不亮", pk == 0, pk)
    pk = sweep_move(pg, 100, 20, 600)
    check("K6 滑鼠在頁首上：不亮", pk == 0, pk)
    # 導覽鎖捲動時
    pg.evaluate("document.documentElement.classList.add('tour-lock')"); pk = sweep_move(pg, 20, 560, 60)
    check("K7 網站導覽進行中（html.tour-lock）：不亮", pk == 0, pk)
    pg.evaluate("document.documentElement.classList.remove('tour-lock')")
    # 按鈕仍然點得到（畫布不擋）
    pg.click("a.btn.lg[href='#detect']"); pg.wait_for_timeout(400)
    check("K8 畫布不擋點擊：按「立即檢測」能換到偵測頁", pg.evaluate("location.hash") == "#detect")
    # 縮到手機寬度：不再亮
    pg.set_viewport_size({"width": 600, "height": 900}); pg.wait_for_timeout(300)
    pk = sweep_move(pg, 5, 600, 15)
    check("K9 視窗縮到手機寬度（600px）：不亮", pk == 0, pk)
    cw = pg.evaluate("document.getElementById('key-fx').getBoundingClientRect().width")
    check("K10 縮窗後畫布跟著重畫成新寬度（600px）", cw == 600, cw)
    pg.set_viewport_size({"width": 1280, "height": 900}); pg.wait_for_timeout(300)
    pg.evaluate("location.hash = '#home'"); pg.wait_for_timeout(500)   # K8 換到偵測頁了，回首頁再量
    pk = sweep_move(pg, 20, 560, 60)
    check("K11 放大回電腦寬度又會亮", pk > 300)
    check("K12 沒有 JS 錯誤", not errs, errs)
    ctx.close()
    # ===== 減少動態效果 =====
    ctx, pg, errs = opn(b, rm=True)
    pk = sweep_move(pg, 20, 560, 60)
    check("K13 prefers-reduced-motion：不亮（但靜態鍵盤背景仍在）", pk == 0 and pg.evaluate("!!document.getElementById('key-fx')"))
    ctx.close()
    # ===== 手機寬度 =====
    ctx, pg, errs = opn(b, w=390, h=844)
    pk = sweep_move(pg, 3, 600, 8)
    check("K14 手機寬度（390px）：不亮、沒有橫向捲軸", pk == 0 and not pg.evaluate("document.documentElement.scrollWidth > document.documentElement.clientWidth + 1"))
    ctx.close()
    # ===== 皮可聊天空白狀態：question 表情 =====
    for (w, h) in ((1280, 900), (390, 844)):
        ctx, pg, errs = opn(b, "#detect", w, h)
        pg.click("#pico-launch"); pg.wait_for_timeout(700)
        im = pg.evaluate("(() => { const i = document.querySelector('#pico-empty .pico-empty-img'); if (!i) return null; const r = i.getBoundingClientRect(); return {src: i.src, ok: i.naturalWidth > 0, w: Math.round(r.width), vis: r.width > 0 && r.height > 0}; })()")
        check(f"P1 {w}px：皮可聊天視窗空白狀態出現 question.png（已載入、可見）", bool(im) and im["src"].endswith("/static/img/pico/question.png") and im["ok"] and im["vis"], im)
        if w == 1280: pg.locator("#pico-panel").screenshot(path=f"{OUT}/pico-empty.png")
        else: pg.screenshot(path=f"{OUT}/pico-empty-mobile.png")
        check(f"P2 {w}px：空白狀態仍有文字與常見問題按鈕", "有任何問題" in pg.inner_text("#pico-empty") and pg.locator("#pico-chips button").count() >= 1)
        pg.click("#pico-chips button:nth-of-type(2)"); pg.wait_for_timeout(900)   # 第 1 顆是「網站導覽」
        check(f"P3 {w}px：問了問題之後空白狀態（含圖）消失", pg.locator("#pico-empty").count() == 0 and pg.locator(".pico-empty-img").count() == 0)
        check(f"P4 {w}px：沒有橫向捲軸、沒有 JS 錯誤", not pg.evaluate("document.documentElement.scrollWidth > document.documentElement.clientWidth + 1") and not errs, errs)
        ctx.close()
    b.close()

# ── 發牌桌上滑過去，背景鍵盤不亮（#56） ──
with sync_playwright() as p:
    b = launch(p)
    ctx, pg, errs = opn(b)
    pg.evaluate("window.scrollTo(0,0)"); pg.wait_for_timeout(500)
    ctl = sweep_move(pg, 20, 560, 60)
    check("KF0 對照組：首頁空白處滑過去，鍵會亮（偵測有效）", ctl > 300, ctl)
    pg.evaluate("document.getElementById('nd').scrollIntoView({block:'start'})"); pg.wait_for_timeout(700)
    # 發牌前：牌桌（牌堆與按鈕周圍）
    box = pg.evaluate("(() => { const r = document.getElementById('nd-table').getBoundingClientRect(); return {x: r.left, y: r.top, w: r.width, h: r.height} })()")
    pk = max(sweep_move(pg, box["x"] + 10, box["y"] + 40 + k * 90, box["x"] + box["w"] - 10, 60) for k in range(4))
    check("KF1 發牌前：滑鼠掃過牌桌（牌堆兩側的空白）背景鍵盤不亮", pk == 0, pk)
    pg.click("#nd-first"); pg.wait_for_function("document.querySelectorAll('#nd-grid .nd-slot.floating').length === 8", timeout=20000)
    box = pg.evaluate("(() => { const r = document.getElementById('nd-grid').getBoundingClientRect(); return {x: r.left, y: r.top, w: r.width, h: r.height} })()")
    pk = max(sweep_move(pg, box["x"] + 5, box["y"] + 10 + k * 70, box["x"] + box["w"] - 5, 80) for k in range(6))
    check("KF2 發牌後：滑鼠掃過牌與牌之間的縫隙、整個牌桌，背景鍵盤不亮", pk == 0, pk)
    check("KF3 沒有 JS 錯誤", not errs, errs)
    b.close()
print(f"\n{sum(results)} passed, {len(results)-sum(results)} failed"); sys.exit(0 if all(results) else 1)
