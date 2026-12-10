"""發牌時頁面跟著捲動並置中（1440×900、1280×720、390×844；第一次發牌、再發、切篩選、收牌、使用者中途打斷、減少動態效果）。

捲動動畫是「依時間算位置」的（home.js autoScroll：緩動曲線 × 經過的時間），所以測試也用時間來驗：
發牌的那一段把假時鐘停住、一格 16ms 往前推，量到的位置與電腦快慢完全無關（#83：原本量真實時間的 100ms 視窗速度，
電腦忙時主執行緒停一下、下一格補跳，就被誤判成「一按就跳」）。檢查的是：從第一張飛出就開始捲、剛好在飛行結束時到位、
整條位置曲線貼著緩動曲線、每一格的位移不超過緩動曲線的最大斜率；一次跳到底或完全不捲都會失敗。"""
import os, re, sys, time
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
FLIGHT = 1480   # 8 張：(8−1)×120+640 ms，home.js deal() 第一張飛出到最後一張落地；自動捲動也用這個長度
def ease(k):    # home.js 的 easeInOutCubic
    k = min(1, max(0, k)); return 4 * k ** 3 if k < 0.5 else 1 - (-2 * k + 2) ** 3 / 2

def step_until(pg, ms_after_slots):
    """假時鐘一格 16ms 往前推，推到「第一張牌加進頁面後」過了 ms_after_slots。回傳實際推了幾格。
    每推一格也等真實時間過 16ms（只會等、不會趕）：牌的飛行是 Web Animations、手機的 scroll-snap 要在牌落地後才吸附，這兩個走真實時間，
    假時鐘如果比真實時間快很多，捲動結束時牌還在半空中，吸附位置就會量錯。電腦忙時真實時間跑得比較快，只會讓牌更早落地，不影響結果。"""
    t_real = time.time()
    for n in range(1, 600):
        pg.clock.run_for(16)
        time.sleep(max(0, t_real + n * 0.016 - time.time()))
        r = pg.evaluate("() => { const l = window.__ys[window.__ys.length - 1]; return [window.__tSlots, l ? l[0] : 0] }")
        if r[0] is not None and r[1] - r[0] >= ms_after_slots: return n
    raise AssertionError("假時鐘推了 600 格，牌還沒進頁面")

def start_clocked(pg, sel):
    """停住假時鐘後再按（用 JS click：頁面時間停住時，不靠頁面的計時器）。之後只有 step_until 會讓頁面時間前進。"""
    reset_probe(pg); pg.evaluate("window.__from = [scrollY, document.getElementById('nd-grid').scrollLeft]")   # 按下去之前的位置（捲動若一次跳完，之後的第一個取樣就已經在終點了）
    pg.clock.pause_at(pg.evaluate("Date.now()") / 1000 + 5)      # Python 版的時間單位是「秒」
    pg.evaluate("s => document.querySelector(s).click()", sel)
    # 牌堆縮到旁邊是 CSS 過渡（走真實時間）；等它真的結束再讓頁面時間前進，發牌時量到的牌位才是最終版面
    t0 = time.time()
    while pg.evaluate("document.getAnimations().filter(a => a instanceof CSSTransition && a.playState === 'running').length") and time.time() - t0 < 5: time.sleep(0.03)

def deal_clocked(pg, sel):
    """按下發牌，假時鐘推到捲動動畫結束後一點，再放開假時鐘讓牌的飛行（Web Animations，走真實時間）自己跑完。"""
    start_clocked(pg, sel); step_until(pg, FLIGHT + 80); pg.clock.resume()

def stable_y(pg):
    """等原生的平滑捲動（滾輪、方向鍵）停下來：位置連續兩次相同。"""
    last = None
    for _ in range(60):
        y = pg.evaluate("scrollY")
        if y == last: return y
        last = y; time.sleep(0.12)
    return last

def open_home(b, w, h, clock=True, **kw):
    ctx = b.new_context(viewport={"width": w, "height": h}, **kw); ctx.add_init_script(INIT)
    pg = ctx.new_page(); pg.errs = []; pg.on("pageerror", lambda e: pg.errs.append(str(e)))
    if clock: pg.clock.install()   # 平時跟著真實時間走；要量捲動時才 pause_at 停住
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

def curve_dev(samples, v0, vf):
    """取樣 (時間, 位置) 與緩動曲線的最大差（#93）。

    取樣是在 rAF 裡讀位置，捲動（home.js autoScroll 的 step）也在 rAF 裡寫位置。同一格畫面內兩個 rAF 誰先跑，
    取決於兩者註冊的先後順序，會因頁面（甚至 Playwright 版本）不同：
      · 取樣先跑：讀到的是「上一格寫進去的位置」→ 要拿上一格的時間 a 去算緩動值；
      · 捲動先跑：讀到的是「這一格寫進去的位置」→ 要拿這一格的時間 b 去算緩動值。
    只假設其中一種，順序反過來時會整條曲線差一格的位移（曲線最大斜率 3×位移／1480 × 16ms，例如 207px→6.7px、899px→29px），
    這不是網站的問題。所以兩種對齊都算，取差較小的。

    這不是放寬：呼叫端的門檻（垂直 4px）沒有變；真正的捲動只會在其中一種對齊下貼住曲線，
    瞬間跳到底或完全不捲，兩種對齊都會差整段位移，照樣失敗（弄壞網站驗證過）。"""
    pairs = list(zip(samples, samples[1:]))
    prev = max(abs(b_[1] - (v0 + (vf - v0) * ease(a_[0] / FLIGHT))) for a_, b_ in pairs)
    same = max(abs(b_[1] - (v0 + (vf - v0) * ease(b_[0] / FLIGHT))) for a_, b_ in pairs)
    return min(prev, same)

def timing(pg, tag, expect_travel=150):
    d = pg.evaluate("() => ({ts: window.__tSlots, ys: window.__ys})")
    if d["ts"] is None: check(f"{tag}：有量到捲動取樣", False); return
    ys = [(t - d["ts"], y, x) for t, y, x in d["ys"] if t >= d["ts"] - 1]     # 時間：以第一張牌加進頁面為 0（假時鐘的毫秒）
    if ys: ys[0:0] = [(0, *pg.evaluate("window.__from"))]                      # 起點用「按下去之前」的位置
    if not ys: check(f"{tag}：有量到捲動取樣", False); return
    # 終點取「動畫結束那一格」的位置（飛行結束後頁面還可能因圖片載入等小幅位移，那不是捲動動畫的一部分）
    ys = [(t, y, x) for t, y, x in ys if t <= FLIGHT + 80]
    y0, yf = ys[0][1], next(y for t, y, x in ys if t >= FLIGHT + 16); travel = abs(yf - y0)
    if travel < expect_travel: info(f"{tag}：這次位移只有 {travel:.0f}px，略過同步檢查"); return
    start = next((t for t, y, x in ys if abs(y - y0) > 1), None)
    arrive = next((t for t, y, x in ys if abs(y - yf) <= 2), None)
    dev = curve_dev(ys, y0, yf)                                                                       # 與緩動曲線的最大差
    jump = max([abs(b_[1] - a_[1]) - 3 * travel * (b_[0] - a_[0]) / FLIGHT for a_, b_ in zip(ys, ys[1:])] or [0])   # 單格位移超出「曲線最大斜率 3×位移／時間」多少
    distinct = len(set(round(y) for _, y, _ in ys))
    check(f"{tag}：從第一張飛出就開始捲（{start if start is None else round(start)}ms）、飛行結束前到位（{arrive if arrive is None else round(arrive)}ms，預期約 1250–1480）、"
          f"位移 {travel:.0f}px 分 {distinct} 格走完、與緩動曲線最大差 {dev:.1f}px、單格位移沒超過曲線最大斜率（超出 {jump:.1f}px；不是一按就跳）",
          start is not None and start < 350 and arrive is not None and 1100 <= arrive <= FLIGHT + 40 and distinct > 40 and dev <= 4 and jump <= 2, (start, arrive, distinct, dev, jump))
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
        deal_clocked(pg, "#nd-first"); settled(pg, 8); pg.wait_for_timeout(300)
        m = pg.evaluate(METRICS, 0); judge(f"[{tag}] 第一次發牌", m); info(f"hb={m['hb']:.0f} vh={m['vh']} 批高={m['bot'] - m['top']:.0f} y={m['y']:.0f}/{m['max']:.0f}")
        timing(pg, f"[{tag}] 第一次發牌")
        pg.screenshot(path=f"{OUT}/{w}x{h}_deal1.png")
        if mobile: check(f"[{tag}] 手機：垂直置中那一排，橫向第一張在排的中央（差 {m['rowDx']:+.0f}px）", m["isRow"] and abs(m["rowDx"]) <= 20, m)
        # ── 再發 8 張 ──
        deal_clocked(pg, "#nd-more"); settled(pg, 16); pg.wait_for_timeout(300)
        m = pg.evaluate(METRICS, 8); judge(f"[{tag}] 再發 8 張", m); info(f"y={m['y']:.0f}/{m['max']:.0f}")
        timing(pg, f"[{tag}] 再發 8 張")
        if mobile:
            gl = pg.evaluate("document.getElementById('nd-grid').scrollLeft")
            check(f"[{tag}] 手機：再發 8 張後橫向捲到這批第一張（差 {m['rowDx']:+.0f}px，scrollLeft={gl:.0f}）", m["isRow"] and abs(m["rowDx"]) <= 20 and gl > 200, m)
        if mobile:
            d = pg.evaluate("() => ({ts: window.__tSlots, ys: window.__ys})"); xs = [(t - d["ts"], x) for t, y, x in d["ys"] if t >= d["ts"]]
            xs.insert(0, (0, pg.evaluate("window.__from")[1]))
            xs = [(t, x) for t, x in xs if t <= FLIGHT + 80]
            x0, xf = xs[0][1], next(x for t, x in xs if t >= FLIGHT + 16); arrive = next(t for t, x in xs if abs(x - xf) <= 2); dist = len(set(round(x) for _, x in xs))
            xdev = curve_dev(xs, x0, xf)
            check(f"[{tag}] 手機：橫向也跟發牌同步（{x0:.0f}→{xf:.0f}px，{arrive:.0f}ms 到位，分 {dist} 格，與緩動曲線最大差 {xdev:.1f}px）", abs(xf - x0) > 1000 and 1100 <= arrive <= FLIGHT + 40 and dist > 40 and xdev <= 6, (x0, xf, arrive, dist, xdev))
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
            { const r = t.getBoundingClientRect(), d = document.getElementById('nd-deck').getBoundingClientRect(); window.__fly = {dist: Math.hypot((r.left + r.width / 2) - (d.left + d.width / 2), (r.top + r.height / 2) - (d.top + d.height / 2)), y: scrollY, y0: window.__y0}; } } })
            .observe(g, {attributes: true, subtree: true, attributeFilter: ['class']}); window.__y0 = scrollY; }""")
        pg.click("#nd-first"); settled(pg, 8)
        fl = pg.evaluate("window.__fly")
        check(f"[{tag}] 最後一張（第 8 張）飛出時（頁面已捲了一大段）牌仍在牌堆附近：距離 {fl['dist'] if fl else None:.0f}px，捲動已走 {abs(fl['y'] - fl['y0']) if fl else 0:.0f}px",
              fl and fl["dist"] < 120 and abs(fl["y"] - fl["y0"]) > 60, fl)
        # ── 使用者中途操作會停止 ──
        def interrupt(kind):
            pg.click("#nd-collect"); collected(pg); pg.wait_for_timeout(1200)
            pg.evaluate("document.getElementById('nd').scrollIntoView({block:'start'})"); pg.wait_for_timeout(300)
            start_clocked(pg, "#nd-first"); step_until(pg, 450)          # 假時鐘推到自動捲動走了 450ms：捲動還在進行中
            y_a = pg.evaluate("scrollY")
            if kind == "wheel": pg.mouse.move(w / 2, h / 2); pg.mouse.wheel(0, 40)
            elif kind == "key": pg.keyboard.press("ArrowDown")
            else: pg.touchscreen.tap(8, h - 8)
            pg.clock.run_for(700); y1 = stable_y(pg)                      # 之後頁面時間再走 700ms，再走 1500ms（共 2.2 秒，遠超過原本的 1.48 秒捲動）
            pg.clock.run_for(1500); y2 = stable_y(pg)                     # 沒被打斷的話，這段時間內自動捲動會繼續走到底
            pg.clock.resume(); settled(pg, 8)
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
