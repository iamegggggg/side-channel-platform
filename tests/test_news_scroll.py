"""發牌時頁面跟著捲動並置中（1440×900、1280×720、390×844；第一次發牌、再發、切篩選、收牌、使用者中途打斷、減少動態效果）。"""
import os, re, sys
from lib import *
BASE = base()

OUT = out_dir("news_scroll")
results = []
def check(name, cond, extra=""):
    results.append(bool(cond)); print(("PASS " if cond else "FAIL ") + name + (("  -> " + str(extra)[:600]) if (extra and not cond) else ""))
def info(msg): print("   · " + msg)

INIT = """try{sessionStorage.setItem('sca-tour-done','1')}catch(e){}
window.__ys = []; window.__tSlots = null; window.__fly = null;
document.addEventListener('DOMContentLoaded', () => {
  (function s() { const g = document.getElementById('nd-grid'); window.__ys.push([performance.now(), window.pageYOffset, g ? g.scrollLeft : 0]); requestAnimationFrame(s); })();
  const g = document.getElementById('nd-grid'); if (!g) return;
  new MutationObserver(ms => { for (const m of ms) for (const n of m.addedNodes) if (n.classList && n.classList.contains('nd-slot') && window.__tSlots === null) window.__tSlots = performance.now(); }).observe(g, {childList: true});
});"""
METRICS = """(startIdx) => { const hb = document.querySelector('header.top').getBoundingClientRect().bottom, vh = innerHeight;
  const s = [...document.querySelectorAll('#nd-grid .nd-slot')].slice(startIdx); let top = 1e9, bot = -1e9;
  s.forEach(e => { const r = e.getBoundingClientRect(); top = Math.min(top, r.top); bot = Math.max(bot, r.bottom) });
  const g = document.getElementById('nd-grid'), gr = g.getBoundingClientRect(), f = s[0].getBoundingClientRect();
  return {n: s.length, hb, vh, top, bot, cy: (top + bot) / 2, ucy: hb + (vh - hb) / 2, y: scrollY, max: document.documentElement.scrollHeight - vh,
          rowDx: (f.left + f.width / 2) - (gr.left + gr.width / 2), isRow: getComputedStyle(g).overflowX === 'auto' && g.scrollWidth > g.clientWidth + 1} }"""
ZONE = """() => { const hb = document.querySelector('header.top').getBoundingClientRect().bottom, vh = innerHeight; const d = document.getElementById('nd-deck').getBoundingClientRect(), b = document.getElementById('nd-first').getBoundingClientRect(), z = document.querySelector('.nd-deckzone').getBoundingClientRect();
  return {hb, vh, deckTop: d.top, deckBot: d.bottom, btnTop: b.top, btnBot: b.bottom, btnVis: getComputedStyle(document.getElementById('nd-first')).display !== 'none', zcy: (z.top + z.bottom) / 2, ucy: hb + (vh - hb) / 2, zh: z.height, y: scrollY} }"""
def settled(pg, n, t=25000):
    pg.wait_for_function("n => { const s = [...document.querySelectorAll('#nd-grid .nd-slot')]; return s.length === n && s.every(x => x.classList.contains('floating')) }", arg=n, timeout=t)
def collected(pg, t=20000): pg.wait_for_function("() => document.querySelectorAll('#nd-grid .nd-slot').length === 0", timeout=t)
def reset_probe(pg): pg.evaluate("window.__tSlots = null; window.__ys = []")
def open_home(b, w, h, **kw):
    ctx = b.new_context(viewport={"width": w, "height": h}, **kw); ctx.add_init_script(INIT)
    pg = ctx.new_page(); pg.errs = []; pg.on("pageerror", lambda e: pg.errs.append(str(e)))
    pg.goto(BASE); pg.wait_for_selector("#nd"); pg.wait_for_timeout(800)
    pg.evaluate("document.getElementById('nd-deck').scrollIntoView({block:'center'})"); pg.wait_for_timeout(500)
    return ctx, pg
def judge(tag, m):
    fits = (m["bot"] - m["top"]) <= (m["vh"] - m["hb"])
    clamped = m["y"] >= m["max"] - 1
    if fits and not clamped:
        ok = abs(m["cy"] - m["ucy"]) <= 40; what = f"中心差 {m['cy'] - m['ucy']:+.0f}px"
    elif not fits:
        ok = m["top"] >= m["hb"] - 1 and m["top"] <= m["hb"] + 30; what = f"比可視區高（{m['bot'] - m['top']:.0f}>{m['vh'] - m['hb']:.0f}），上緣在頁首下 {m['top'] - m['hb']:+.0f}px"
    else:
        ok = m["top"] >= m["hb"] - 1 and m["bot"] <= m["vh"] + 1; what = "頁面底部限制：整批在畫面內"
    check(f"{tag}：{what}；沒被頁首擋住（上緣 ≥ 頁首下緣）", ok and m["top"] >= m["hb"] - 1, m)
    return what

def timing(pg, tag, expect_travel=150):
    d = pg.evaluate("() => ({ts: window.__tSlots, ys: window.__ys})")
    ts, ys = d["ts"], [(t, y, x) for t, y, x in d["ys"] if d["ts"] is not None and t >= d["ts"] - 1]
    if not ys: check(f"{tag}：有量到捲動取樣", False); return
    y0, yf = ys[0][1], ys[-1][1]; travel = abs(yf - y0)
    if travel < expect_travel: info(f"{tag}：這次位移只有 {travel:.0f}px，略過同步檢查"); return
    start = next((t - ts for t, y, x in ys if abs(y - y0) > 1), None)
    arrive = next((t - ts for t, y, x in ys if abs(y - yf) <= 2), None)
    big = 0                                                                                           # px/ms：用 100ms 以上的視窗量（單格受主執行緒卡頓影響，會量到假的尖峰）
    for i, a in enumerate(ys):
        j = next((k for k in range(i + 1, len(ys)) if ys[k][0] - a[0] >= 100), None)
        if j is not None: big = max(big, abs(ys[j][1] - a[1]) / (ys[j][0] - a[0]))
    peak = 1.5 * travel / 1480                                                                        # easeInOutCubic 的理論最大速度
    distinct = len(set(round(y) for _, y, _ in ys))
    check(f"{tag}：從第一張飛出就開始捲（{start:.0f}ms 內）、最後一張落地時到位（{arrive:.0f}ms，預期約 1340–1480）、"
          f"位移 {travel:.0f}px 分 {distinct} 格走完、100ms 視窗最大速度 {big:.2f}px/ms（理論最大 {peak:.2f}，不是一按就跳）",
          start is not None and start < 350 and arrive is not None and 1100 <= arrive <= 1750 and distinct > 25 and big < 2.2 * peak + 0.2, (start, arrive, distinct, big, peak))
    # 單調（沒有來回）
    mono = all((b[1] - a[1]) * (yf - y0) >= -1.5 for a, b in zip(ys, ys[1:]))
    check(f"{tag}：捲動方向一致（沒有來回抖動）", mono)

with sync_playwright() as p:
    b = launch(p)
    for (w, h, mobile) in ((1440, 900, False), (1280, 720, False), (390, 844, True)):
        tag = f"{w}×{h}"
        kw = dict(has_touch=True, is_mobile=True, device_scale_factor=2) if mobile else {}
        ctx, pg = open_home(b, w, h, **kw)
        # ── 第一次發牌 ──
        reset_probe(pg); pg.click("#nd-first"); settled(pg, 8); pg.wait_for_timeout(300)
        m = pg.evaluate(METRICS, 0); judge(f"[{tag}] 第一次發牌", m); info(f"hb={m['hb']:.0f} vh={m['vh']} 批高={m['bot'] - m['top']:.0f} y={m['y']:.0f}/{m['max']:.0f}")
        timing(pg, f"[{tag}] 第一次發牌")
        pg.screenshot(path=f"{OUT}/{w}x{h}_deal1.png")
        if mobile: check(f"[{tag}] 手機：垂直置中那一排，橫向第一張在排的中央（差 {m['rowDx']:+.0f}px）", m["isRow"] and abs(m["rowDx"]) <= 20, m)
        # ── 再發 8 張 ──
        reset_probe(pg); pg.click("#nd-more"); settled(pg, 16); pg.wait_for_timeout(300)
        m = pg.evaluate(METRICS, 8); judge(f"[{tag}] 再發 8 張", m); info(f"y={m['y']:.0f}/{m['max']:.0f}")
        timing(pg, f"[{tag}] 再發 8 張")
        if mobile:
            gl = pg.evaluate("document.getElementById('nd-grid').scrollLeft")
            check(f"[{tag}] 手機：再發 8 張後橫向捲到這批第一張（差 {m['rowDx']:+.0f}px，scrollLeft={gl:.0f}）", m["isRow"] and abs(m["rowDx"]) <= 20 and gl > 200, m)
        if mobile:
            d = pg.evaluate("() => ({ts: window.__tSlots, ys: window.__ys})"); xs = [(t - d["ts"], x) for t, y, x in d["ys"] if t >= d["ts"]]
            x0, xf = xs[0][1], xs[-1][1]; arrive = next(t for t, x in xs if abs(x - xf) <= 2); dist = len(set(round(x) for _, x in xs))
            check(f"[{tag}] 手機：橫向也跟發牌同步（{x0:.0f}→{xf:.0f}px，{arrive:.0f}ms 到位，分 {dist} 格）", abs(xf - x0) > 1000 and 1100 <= arrive <= 1750 and dist > 25, (x0, xf, arrive, dist))
        if not mobile:
            rows = pg.evaluate("""() => { const s = [...document.querySelectorAll('#nd-grid .nd-slot')].map(e => Math.round(e.getBoundingClientRect().top + scrollY)); const t1 = [...new Set(s.slice(0, 8))], t2 = [...new Set(s.slice(8))];
              const per = t => t.map(v => s.filter(x => x === v).length); return {t1: t1.length, t2: t2.length, shared: t1.filter(v => t2.includes(v)).length, per1: per(t1), per2: per(t2)} }""")
            check(f"[{tag}] 桌面固定一排 4 張：每批 8 張剛好兩排（4＋4），第二批不跟第一批共用一排", rows["t1"] == 2 and rows["t2"] == 2 and rows["shared"] == 0 and rows["per1"] == [4, 4] and rows["per2"] == [4, 4], rows)
        pg.screenshot(path=f"{OUT}/{w}x{h}_deal2.png")
        # ── 切換篩選 ──
        for f, n in (("news", 6), ("paper", 8)):
            pg.evaluate("document.getElementById('nd').scrollIntoView({block:'start'})"); pg.wait_for_timeout(200)
            reset_probe(pg); pg.click(f"#nd-filters button[data-f={f}]"); collected(pg); settled(pg, n); pg.wait_for_timeout(300)
            m = pg.evaluate(METRICS, 0); judge(f"[{tag}] 切換篩選「{f}」後重發", m)
            if not mobile:
                pr = pg.evaluate("[...new Set([...document.querySelectorAll('#nd-grid .nd-slot')].map(e => Math.round(e.getBoundingClientRect().top + scrollY)))].length")
                check(f"[{tag}] 桌面「{f}」{n} 張：{'兩排（4＋2）' if n == 6 else '兩排（4＋4）'}", pr == 2, pr)
            if mobile: check(f"[{tag}] 手機：篩選後橫向在第一張（差 {m['rowDx']:+.0f}px）", m["isRow"] and abs(m["rowDx"]) <= 20, m)
        pg.screenshot(path=f"{OUT}/{w}x{h}_filter.png")
        # ── 收牌 ──
        pg.evaluate("window.scrollTo(0, document.documentElement.scrollHeight)"); pg.wait_for_timeout(300)
        pg.evaluate("document.getElementById('nd-collect').click()"); collected(pg); pg.wait_for_timeout(2200)
        z = pg.evaluate(ZONE)
        vis = z["btnVis"] and z["deckTop"] >= z["hb"] - 1 and z["deckBot"] <= z["vh"] + 1 and z["btnTop"] >= z["hb"] - 1 and z["btnBot"] <= z["vh"] + 1
        check(f"[{tag}] 收牌後牌堆與發牌按鈕都在畫面內、沒被頁首擋住；牌堆區中心差 {z['zcy'] - z['ucy']:+.0f}px", vis and abs(z["zcy"] - z["ucy"]) <= 45, z)
        pg.screenshot(path=f"{OUT}/{w}x{h}_collect.png")
        # ── 飛行路線：發牌途中第 4 張飛出時，牌的位置仍在牌堆附近（不因捲動偏掉）──
        pg.evaluate("window.__fly = null")
        pg.evaluate("""() => { const g = document.getElementById('nd-grid');
          new MutationObserver(ms => { for (const m of ms) if (m.type === 'attributes' && m.target.classList.contains('nd-slot') && !m.target.classList.contains('pending') && !m.target.__seen) {
            const t = m.target, idx = [...g.children].indexOf(t); if (idx !== 7) continue; t.__seen = true;
            requestAnimationFrame(() => requestAnimationFrame(() => { const r = t.getBoundingClientRect(), d = document.getElementById('nd-deck').getBoundingClientRect(); window.__fly = {dist: Math.hypot((r.left + r.width / 2) - (d.left + d.width / 2), (r.top + r.height / 2) - (d.top + d.height / 2)), y: scrollY, y0: window.__y0}; })); } })
            .observe(g, {attributes: true, subtree: true, attributeFilter: ['class']}); window.__y0 = scrollY; }""")
        pg.click("#nd-first"); settled(pg, 8)
        fl = pg.evaluate("window.__fly")
        check(f"[{tag}] 最後一張（第 8 張）飛出時（頁面已捲了一大段）牌仍在牌堆附近：距離 {fl['dist'] if fl else None:.0f}px，捲動已走 {abs(fl['y'] - fl['y0']) if fl else 0:.0f}px",
              fl and fl["dist"] < 120 and abs(fl["y"] - fl["y0"]) > 60, fl)
        # ── 使用者中途操作會停止 ──
        def interrupt(kind):
            pg.click("#nd-collect"); collected(pg); pg.wait_for_timeout(1200)
            pg.evaluate("document.getElementById('nd').scrollIntoView({block:'start'})"); pg.wait_for_timeout(300)
            pg.click("#nd-first"); pg.wait_for_function("document.querySelectorAll('#nd-grid .nd-slot').length > 0", timeout=5000); pg.wait_for_timeout(450)
            y_a = pg.evaluate("scrollY")
            if kind == "wheel": pg.mouse.move(w / 2, h / 2); pg.mouse.wheel(0, 40)
            elif kind == "key": pg.keyboard.press("ArrowDown")
            else: pg.touchscreen.tap(8, h - 8)
            pg.wait_for_timeout(700); y1 = pg.evaluate("scrollY"); pg.wait_for_timeout(1500); y2 = pg.evaluate("scrollY")
            settled(pg, 8)
            return y_a, y1, y2
        kinds = ("touch", "wheel", "key") if mobile else ("wheel", "key")
        for kind in kinds:
            ya, y1, y2 = interrupt(kind)
            check(f"[{tag}] 自動捲動途中使用者{ {'wheel': '滾輪', 'key': '按方向鍵', 'touch': '觸控'}[kind] }：立刻停止（之後 1.5 秒位置不再變：{y1:.0f}→{y2:.0f}）", abs(y2 - y1) <= 3 and abs(y1 - ya) < 400, (ya, y1, y2))
        check(f"[{tag}] 沒有 JS 錯誤", not pg.errs, pg.errs)
        ctx.close()

    # ── 減少動態效果 ──
    for (w, h, mobile) in ((1440, 900, False), (1280, 720, False), (390, 844, True)):
        tag = f"{w}×{h} 減少動態效果"
        kw = dict(has_touch=True, is_mobile=True, device_scale_factor=2) if mobile else {}
        ctx, pg = open_home(b, w, h, reduced_motion="reduce", **kw)
        y0 = pg.evaluate("scrollY"); reset_probe(pg)
        pg.click("#nd-first"); settled(pg, 8); pg.wait_for_timeout(400)
        ys = pg.evaluate("window.__ys"); vals = sorted(set(round(y, 1) for _, y, _ in ys))
        m = pg.evaluate(METRICS, 0); judge(f"[{tag}] 直接定位", m)
        check(f"[{tag}] 沒有捲動動畫：發牌過程中位置只出現起點與終點（{len(vals)} 個不同的值）", len(vals) <= 2, vals)
        reset_probe(pg); pg.evaluate("document.getElementById('nd-more').click()"); settled(pg, 16); pg.wait_for_timeout(300)
        ys = pg.evaluate("window.__ys"); vals = sorted(set(round(y, 1) for _, y, _ in ys)); m = pg.evaluate(METRICS, 8)
        judge(f"[{tag}] 再發 8 張直接定位", m)
        check(f"[{tag}] 再發 8 張沒有捲動動畫（{len(vals)} 個不同的值）", len(vals) <= 2, vals)
        reset_probe(pg); pg.evaluate("document.getElementById('nd-collect').click()"); collected(pg, 4000); pg.wait_for_timeout(600)
        ys = pg.evaluate("window.__ys"); vals = sorted(set(round(y, 1) for _, y, _ in ys)); z = pg.evaluate(ZONE)
        check(f"[{tag}] 收牌後直接捲回牌堆：牌堆與按鈕在畫面內、沒有捲動動畫（{len(vals)} 個不同的值）",
              z["btnVis"] and z["deckTop"] >= z["hb"] - 1 and z["btnBot"] <= z["vh"] + 1 and len(vals) <= 2, (z, vals))
        check(f"[{tag}] 沒有 JS 錯誤", not pg.errs, pg.errs)
        ctx.close()
    b.close()
print(f"\n{sum(results)}/{len(results)} 通過"); sys.exit(0 if all(results) else 1)
