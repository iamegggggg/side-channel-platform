"""動態層：進場動畫、捲動進度條、數字跳動、選單底線；減少動態效果時關閉；偵探遊戲頁不套用。"""
import json, os, sys
from lib import *
BASE = base()
OUT = out_dir("motion")
results = []
def check(name, cond, extra=""):
    results.append(bool(cond)); print(("PASS " if cond else "FAIL ") + name + (("  → " + str(extra)) if (extra and not cond) else ""))
def mock(pg):
    pg.route("**/api/defense/status", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps({"A": {"running": False, "volume": 1.2}, "B": {"running": False}})))
    pg.route("**/api/defense/app-info", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps({"available": True})))
def opn(b, hash_="#home", w=1280, h=900, rm=False):
    ctx = b.new_context(viewport={"width": w, "height": h}, reduced_motion="reduce" if rm else "no-preference")
    pg = ctx.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e))); mock(pg)
    pg.goto(BASE + hash_); pg.wait_for_timeout(700); return ctx, pg, errs
def sweep(pg):   # 慢慢捲到底再回頂，讓每一塊都進入畫面
    H = pg.evaluate("document.documentElement.scrollHeight"); y = 0
    while y < H: pg.evaluate("y => window.scrollTo(0, y)", y); pg.wait_for_timeout(120); y += 500
    pg.wait_for_timeout(1300)
HIDDEN = """() => [...document.querySelectorAll('.panel.active .rv')].filter(e => e.offsetParent !== null && !e.closest('[hidden]')).filter(e => parseFloat(getComputedStyle(e).opacity) < 0.99).map(e => (e.className + ' ' + e.id).slice(0, 60))"""
hs = lambda pg: pg.evaluate("document.documentElement.scrollWidth > document.documentElement.clientWidth + 1")

with sync_playwright() as p:
    b = launch(p)
    # ===== 各頁進場 =====
    for pageh in ("#home", "#enterprise", "#detect", "#defense"):
        ctx, pg, errs = opn(b, pageh)
        n = pg.evaluate("document.querySelectorAll('.panel.active .rv').length")
        sweep(pg); left = pg.evaluate(HIDDEN)
        check(f"M1 {pageh}：有 {n} 個區塊套用進場，捲過之後全部顯示（沒有卡在透明）", n >= 3 and not left and not errs, (n, left, errs))
        if pageh == "#home": pg.evaluate("window.scrollTo(0,0)"); pg.wait_for_timeout(400); pg.screenshot(path=f"{OUT}/home.png")
        ctx.close()
    # ===== 數字跳動與長條成長（首頁）=====
    ctx, pg, errs = opn(b, "#home")
    pg.evaluate("""() => { window.__seen = {}; const els = [...document.querySelectorAll('.compare td.b, .compare td.a')];
        els.forEach((e, i) => { window.__seen[i] = new Set(); new MutationObserver(() => window.__seen[i].add(e.textContent)).observe(e, {childList: true, subtree: true, characterData: true}); });
        window.__orig = els.map(e => e.textContent); }""")
    sweep(pg)
    res = pg.evaluate("() => { const els = [...document.querySelectorAll('.compare td.b, .compare td.a')]; return els.map((e, i) => [window.__orig[i], e.textContent, window.__seen[i].size]); }")
    EXPECT = ["92.46%", "64.60%", "75.27", "39.53", "97.93%", "44.23%"]  # 首頁新聞改成發牌後（#56），論文百分比不再有數字跳動，只剩對照表的數字
    check("M2 數字跳動結束後，每個數字都還原成範本裡的原文（沒有改到任何數值）", [f for _, f, _ in res] == EXPECT, [f for _, f, _ in res])
    # #38：移除「攻擊者錄到的你」後，新聞區在首屏就露出，清單載入時數字就跳完，所以不再要求「捲動才進入畫面的數字有中間值」；結束時是否為原文由 M2 驗證
    ctx2 = b.new_context(viewport={"width": 1280, "height": 900}); pg2 = ctx2.new_page(); mock(pg2)
    pg2.add_init_script("window.__vals=[]; document.addEventListener('DOMContentLoaded',()=>{ new MutationObserver(rs=>rs.forEach(r=>{ if(r.target.parentElement && r.target.parentElement.closest('.compare td.b, .compare td.a')) window.__vals.push(r.target.nodeValue); })).observe(document.body,{subtree:true,characterData:true}); });")
    pg2.goto(BASE + "#home"); pg2.wait_for_timeout(1800)
    vals = pg2.evaluate("window.__vals"); finals = {"92.46%", "64.60%", "75.27", "39.53", "97.93%", "44.23%"}
    check("M3b 首頁對照表（首屏）的數字也有跳動，且結束時是原值", len(set(vals) - finals) >= 6 and pg2.evaluate("[...document.querySelectorAll('.compare td.b, .compare td.a')].map(e=>e.textContent)") == ["92.46%", "64.60%", "75.27", "39.53", "97.93%", "44.23%"], (len(vals), pg2.evaluate("[...document.querySelectorAll('.compare td.b, .compare td.a')].map(e=>e.textContent)")))
    ctx2.close()
    bars = pg.evaluate("() => [...document.querySelectorAll('#v-home .bar>i')].map(i => [i.style.width, i.dataset.grown || ''])")
    check("M4 長條的寬度保持原本的值", all(w.endswith('%') for w, _ in bars), bars)
    check("M5 頁首：捲動進度條存在並跟著捲動", pg.evaluate("(() => { const s = document.querySelector('.sp-bar'); return !!s && parseFloat(s.style.transform.replace('scaleX(','')) > 0.5; })()"))
    ink = pg.evaluate("(() => { const a = document.querySelector('nav.main a[aria-current=page]'), i = document.querySelector('.nav-ink'); return [i.style.width, a.offsetWidth + 'px', i.style.transform, 'translateX(' + a.offsetLeft + 'px)']; })()")
    check("M6 選單底線對齊目前頁", ink[0] == ink[1] and ink[2] == ink[3], ink)
    pg.click('nav.main a[data-tab=detect]'); pg.wait_for_timeout(600)
    ink = pg.evaluate("(() => { const a = document.querySelector('nav.main a[aria-current=page]'), i = document.querySelector('.nav-ink'); return [a.dataset.tab, i.style.transform, 'translateX(' + a.offsetLeft + 'px)']; })()")
    check("M7 換頁後底線移到「偵測」", ink[0] == "detect" and ink[1] == ink[2], ink)
    ctx.close()
    # ===== 減少動態效果：全部關閉 =====
    ctx, pg, errs = opn(b, "#home", rm=True); sweep(pg)
    st = pg.evaluate("""() => ({rv: document.querySelectorAll('.rv').length, sp: !!document.querySelector('.sp-bar'), ink: !!document.querySelector('.nav-ink'),
        inkTr: getComputedStyle(document.querySelector('.nav-ink')).transitionDuration, cnt: document.querySelectorAll('[data-cnt]').length, grown: document.querySelectorAll('[data-grown]').length,
        faded: [...document.querySelectorAll('#v-home h1, #v-home .hv2, #sig')].filter(e => parseFloat(getComputedStyle(e).opacity) < 1).length})""")
    check("M8 減少動態效果：沒有進場／數字跳動／長條成長／捲動進度條", st["rv"] == 0 and not st["sp"] and st["cnt"] == 0 and st["grown"] == 0 and st["faded"] == 0, st)
    check("M9 減少動態效果：選單底線仍標出目前頁，但不滑動（transition 為 0）", st["ink"] and st["inkTr"] in ("0s", "0s, 0s"), st)
    for hh in ("#detect", "#defense", "#enterprise"):
        pg.goto(BASE + hh); pg.wait_for_timeout(500)
        check(f"M10 減少動態效果 {hh}：沒有 .rv", pg.evaluate("document.querySelectorAll('.rv').length") == 0)
    ctx.close()
    # ===== 手機寬度：保留淡入、數字跳動、長條成長 =====
    ctx, pg, errs = opn(b, "#home", 390, 844)
    n = pg.evaluate("document.querySelectorAll('.panel.active .rv').length"); sweep(pg)
    cnt = pg.evaluate("document.querySelectorAll('[data-cnt]').length")
    check(f"M11 手機寬度（390px）：進場淡入（{n} 個）與數字跳動（{cnt} 個）仍啟用、全部顯示、沒有橫向捲軸", n >= 3 and cnt >= 3 and not pg.evaluate(HIDDEN) and not hs(pg) and not errs, (n, cnt, hs(pg), errs))
    for hh in ("#detect", "#defense", "#enterprise"):
        pg.goto(BASE + hh); pg.wait_for_timeout(500); sweep(pg)
        check(f"M12 手機 {hh}：沒有橫向捲軸、區塊都顯示", not hs(pg) and not pg.evaluate(HIDDEN))
    ctx.close()
    # ===== 偵探遊戲頁不套用（遊戲在 iframe 裡，有自己的畫面）=====
    ctx, pg, errs = opn(b, "#game")
    check("M13 偵探遊戲頁：頁面內沒有 .rv，iframe 照常顯示", pg.evaluate("document.querySelectorAll('#v-game .rv').length") == 0 and pg.is_visible("#game-frame") and not errs, errs)
    ctx.close(); b.close()
print(f"\n{sum(results)} passed, {len(results)-sum(results)} failed"); sys.exit(0 if all(results) else 1)
