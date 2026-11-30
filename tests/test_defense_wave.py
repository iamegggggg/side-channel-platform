"""防禦頁的波形示意動畫：沒有按鍵時是平線、聲波連續震盪、捲動速度、開防禦 B 後的紅色雜訊線、靜態圖。"""
import json, os, sys, math, time
from lib import *
BASE = base()
OUT = out_dir("defense_wave")

results = []
def check(name, cond, extra=""):
    results.append(bool(cond)); print(("PASS " if cond else "FAIL ") + name + (("  → " + str(extra)) if (extra and not cond) else ""))

DEF = {"A": False, "B": False}
def mocks(pg):
    pg.route("**/api/defense/status", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps({"A": {"running": DEF["A"]}, "B": {"running": DEF["B"], "intensity": "medium"}})))
    def tog(route):
        did = route.request.url.rstrip("/").split("/")[-2]; DEF[did] = bool(json.loads(route.request.post_data)["enabled"])
        route.fulfill(status=200, content_type="application/json", body=json.dumps({"success": True}))
    pg.route("**/api/defense/A/toggle", tog); pg.route("**/api/defense/B/toggle", tog)
    pg.route("**/api/defense/app-info", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps({"available": True})))

def pts(pg, sel):
    s = pg.get_attribute(sel, "points") or ""
    return [tuple(map(float, p.split(","))) for p in s.split() if p]

def freeze(pg):
    """假時鐘「停住」：install() 單獨用的話假時鐘仍跟著真實時間走（電腦忙時真實時間會拖長，自動示範等計時就會跑到我們量測之間）。
    install 後立刻 pause_at，頁面時間之後只會在 run_for() 時前進，結果與電腦速度無關。"""
    pg.clock.install(time=1000); pg.clock.pause_at(2000)

def wait_for(pg, js, what, timeout=10.0):
    """等頁面狀態成立。用 Python 這邊輪詢 evaluate，不靠頁面的計時器（頁面時間是停住的）。"""
    t0 = time.time()
    while time.time() - t0 < timeout:
        if pg.evaluate(js): return
        time.sleep(0.02)
    raise AssertionError("等不到：" + what)

def toggle(pg, sw, on):
    """點開關，等到畫面真的切換（回應是模擬 API 的真實網路時間，不是假時鐘的時間）才往下。"""
    pg.click("#" + sw)
    wait_for(pg, f"document.getElementById('{sw}').getAttribute('aria-checked') === '{'true' if on else 'false'}' && !document.getElementById('{sw}').disabled", f"{sw} 切換成 {on}")

def type_keys(pg, text, gap_ms):
    """逐字按鍵，每按一個字把假時鐘推進 gap_ms（不用真實延遲：頁面時間是停住的）。"""
    for i, ch in enumerate(text):
        if i: pg.clock.run_for(gap_ms)
        pg.keyboard.press(ch)

# 波形的振幅、相位是 Math.random 決定的；固定亂數種子，同一份程式每次畫出一樣的波（振幅類的檢查才不會看運氣）
SEED = """(() => { let s = 20250101; Math.random = () => { s |= 0; s = s + 0x6D2B79F5 | 0; let t = Math.imul(s ^ s >>> 15, 1 | s); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; })();"""

def open_page(b, w=1280, h=900, reduce=False):
    ctx = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=2, reduced_motion="reduce" if reduce else "no-preference")
    ctx.add_init_script(SEED)
    pg = ctx.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
    DEF.update({"A": False, "B": False}); mocks(pg)
    freeze(pg)      # 動畫全部走停住的假時鐘：電腦忙的時候真實時間會拖長，數點數與速度的檢查才不會跟著飄
    pg.goto(BASE + "#defense"); pg.wait_for_selector("#vz-a-you", state="attached"); pg.clock.run_for(500)
    return ctx, pg, errs

def shift_samples(a, b, maxshift=40):
    """b 比 a 晚拍：b 相當於把 a 往左移了幾個取樣點？回傳最小平方差的位移。"""
    best, bs = 1e18, 0
    for k in range(0, maxshift + 1):
        n = min(len(a) - k, len(b))
        if n < 20: continue
        err = sum((a[i + k][1] - b[i][1]) ** 2 for i in range(n)) / n
        if err < best: best, bs = err, k
    return bs, best

with sync_playwright() as p:
    b = launch(p)
    # ===== A：沒有按鍵時是一條靜止的平線（趕在自動示範開始前量）=====
    # 用假時鐘量：電腦忙的時候真實時間會拖長，自動示範可能已經開始；假時鐘只在我們推進時才走，結果固定
    ctx0 = b.new_context(viewport={"width": 1280, "height": 900}); pg0 = ctx0.new_page(); mocks(pg0); freeze(pg0)
    pg0.goto(BASE + "#defense"); pg0.wait_for_selector("#vz-a-you", state="attached"); pg0.clock.run_for(450)
    f0 = pg0.get_attribute("#vz-a-you", "points"); pg0.clock.run_for(120); f1 = pg0.get_attribute("#vz-a-you", "points"); pg0.clock.run_for(120); f2 = pg0.get_attribute("#vz-a-you", "points")
    ys0 = {float(q.split(",")[1]) for q in f0.split()}
    check(f"A-flat1 沒有按鍵時整條線 y 都是同一個值（{sorted(ys0)}）：一條平線，沒有任何抖動", len(ys0) == 1, sorted(ys0))
    ysf = lambda s: [q.split(",")[1] for q in s.split()]
    check("A-flat2 連續三格畫面的 y 序列完全相同（不逐格重新亂數；x 只是隨捲動量平移）", ysf(f0) == ysf(f1) == ysf(f2))
    ctx0.close()

    ctx, pg, errs = open_page(b)

    # ===== B：取樣速度、週期、振幅 =====
    check("B0 viewBox 設成實際像素寬（不再被橫向壓扁）", abs(float(pg.get_attribute("#vz-b", "viewBox").split()[2]) - pg.evaluate("document.getElementById('vz-b').clientWidth")) <= 1, pg.get_attribute("#vz-b", "viewBox"))
    b0 = pts(pg, "#vz-b-real"); t0 = pg.evaluate("performance.now()")
    pg.clock.run_for(1500)
    b1 = pts(pg, "#vz-b-real"); t1 = pg.evaluate("performance.now()")
    dt = (t1 - t0) / 1000
    k, err = shift_samples(b0, b1)
    rate = k / dt
    check(f"B1 取樣速度約每 0.15 秒一點（約 6.7 點／秒）：實測 {k} 點／{dt:.2f} 秒 = {rate:.1f} 點／秒", 5.0 <= rate <= 8.5, rate)
    spacing = (b1[1][0] - b1[0][0])
    px_per_s = rate * spacing
    check(f"B2 曲線捲動速度慢：約 {px_per_s:.0f} px／秒（視窗約 {80/rate:.0f} 秒才換完；原本約 1.3 秒）", px_per_s < 60 and 80 / rate > 9, (px_per_s, 80 / rate))
    ys = [y for _, y in b1]
    check(f"B3 規律的曲線不是平的：上下起伏 {max(ys)-min(ys):.0f}px", max(ys) - min(ys) > 40)
    # 週期：慢分量 sin(t/5) 週期約 31 個取樣點；用自相關找峰
    m = sum(ys) / len(ys); d = [y - m for y in ys]
    ac = [sum(d[i] * d[i + L] for i in range(len(d) - L)) / (len(d) - L) for L in range(1, 50)]
    peak = max(range(8, 49), key=lambda L: ac[L - 1])
    check(f"B4 看得出週期：自相關峰值在 {peak} 個取樣點（預期約 31，即 {peak*0.15:.1f} 秒）", 24 <= peak <= 38, peak)
    pg.locator(".defc.db .vz").screenshot(path=f"{OUT}/B-off-1.png"); pg.clock.run_for(1200); pg.locator(".defc.db .vz").screenshot(path=f"{OUT}/B-off-2.png")
    # 開 B：紅色雜訊
    check("B4b 開 B 之前沒有紅線（不留一條紅色基準線）", (pg.get_attribute("#vz-b-noise", "points") or "") == "")
    toggle(pg, "sw-b", True); pg.clock.run_for(4500)
    nz = [y for _, y in pts(pg, "#vz-b-noise")]
    check("B5 開 B 之前沒有紅線；開 B 後約 4.5 秒的雜訊（約 30 點）從右邊長出來", pts(pg, "#vz-b-noise") and 22 <= len(nz) <= 40 and nz[-1] != 65 and pts(pg, "#vz-b-noise")[-1][0] > 0.9 * float(pg.get_attribute("#vz-b", "viewBox").split()[2]), len(nz))
    tail = nz[-40:]; steps = [abs(tail[i + 1] - tail[i]) for i in range(len(tail) - 1)]
    check(f"B6 雜訊是平滑的隨機漫步（相鄰點平均變化 {sum(steps)/len(steps):.1f}px，不是每點獨立亂數）", sum(steps) / len(steps) < 22 and max(tail) - min(tail) > 8, (sum(steps) / len(steps)))
    n0 = pts(pg, "#vz-b-noise"); pg.clock.run_for(1500); n1 = pts(pg, "#vz-b-noise")
    added = len(n1) - len(n0)
    check(f"B7 雜訊與規律曲線用同樣的取樣頻率（1.5 秒新增 {added} 點，預期約 10）", 8 <= added <= 12, added)
    pg.locator(".defc.db .vz").screenshot(path=f"{OUT}/B-on.png")
    toggle(pg, "sw-b", False); pg.clock.run_for(300)

    # ===== A：連續聲波 =====
    W = float(pg.get_attribute("#vz-a", "viewBox").split()[2]); mid = 65
    check("A0 viewBox 寬度＝實際像素寬", abs(W - pg.evaluate("document.getElementById('vz-a').clientWidth")) <= 1, W)
    a = pts(pg, "#vz-a-you")
    check("A1 是連續的 polyline：x 每 2px 一點、涵蓋整個寬度", int(W // 2) + 1 <= len(a) <= int(W // 2) + 3 and abs(a[1][0] - a[0][0] - 2) < 0.011 and a[0][0] <= 0 and a[-1][0] >= W, (len(a), W, a[0][0], a[-1][0]))
    flat_frac = sum(1 for _, y in a if y == mid) / len(a)
    check(f"A2 沒有背景雜訊：不在 burst 裡的地方是一條平線（y 剛好 = 中線 {mid}，佔 {flat_frac*100:.0f}% 的點）", flat_frac > 0.3, flat_frac)
    # 沒人打字時自動示範：等到出現 burst
    pg.clock.run_for(4500)
    seen = 0
    for _ in range(14):
        a = pts(pg, "#vz-a-you")
        if max(abs(y - mid) for _, y in a) > 9: seen += 1
        pg.clock.run_for(350)
    check("A3 沒有人打字時，會自動出現一小段示範按鍵（畫面不空著）", seen >= 2, seen)
    pg.locator(".defc.da .vz").screenshot(path=f"{OUT}/A-idle-demo.png")
    # 自己打字
    pg.click("#a-test"); pg.clock.run_for(300)
    type_keys(pg, "hello", 210); pg.clock.run_for(1200)   # 等 burst 完整捲進畫面再量（burst 從右邊外面進場，約 110px／秒）
    a = pts(pg, "#vz-a-you")
    amp = max(abs(y - mid) for _, y in a)
    check(f"A4 打字後是連續聲波，有明顯的 burst（最大偏移 {amp:.0f}px）", amp > 12, amp)
    # 衰減震盪：burst 附近會正負交替（過零點多）
    zc = sum(1 for i in range(len(a) - 1) if (a[i][1] - mid) * (a[i + 1][1] - mid) < 0)
    check(f"A5 是震盪的聲波（過零 {zc} 次），不是單根直條", zc >= 10, zc)
    check("A6 沒開 A 時沒有紅色誘餌線", pg.get_attribute("#vz-a-all", "points") in ("", None))
    pg.locator(".defc.da .vz").screenshot(path=f"{OUT}/A-typed.png")
    # 捲動速度：打一個字，量最大偏移位置在 0.5 秒內移動多少
    pg.clock.run_for(2600)   # 讓前面的 burst 都跑出去
    speeds = []
    for _ in range(3):                                   # 打一個字、等 burst 完整進到畫面內再量，重複 3 次取中位數
        pg.clock.run_for(2400)
        pg.keyboard.press("x"); pg.clock.run_for(900)
        w0 = pts(pg, "#vz-a-you"); ta = pg.evaluate("performance.now()"); pg.clock.run_for(500)
        w1 = pts(pg, "#vz-a-you"); tb = pg.evaluate("performance.now()")
        ks_, err_ = shift_samples(w0, w1, maxshift=45)   # 0.5 秒內最多 90px；每個取樣點 = 2px
        speeds.append(ks_ * 2 / ((tb - ta) / 1000))
    speed = sorted(speeds)[1]
    check(f"A7 整體以約 110 px／秒往左移：實測 {[round(s) for s in speeds]} → 中位數 {speed:.0f} px／秒", 80 <= speed <= 140, speed)
    # 開 A：紅色誘餌
    toggle(pg, "sw-a", True); pg.clock.run_for(500); pg.click("#a-test")
    type_keys(pg, "abcd", 200); pg.clock.run_for(1200)   # 讓誘餌 burst 捲進畫面（它們從右邊外面進場）
    you = pts(pg, "#vz-a-you"); allp = pts(pg, "#vz-a-all")
    check("A8 開 A 後有紅色誘餌線", len(allp) == len(you) and len(allp) > 100, (len(allp), len(you)))
    diff = sum(1 for (x1_, y1), (x2_, y2) in zip(you, allp) if abs(y1 - y2) > 3)
    check(f"A9 紅色線在誘餌加進來的地方和深色線不同（{diff} 個點差 >3px），其餘地方重疊", 8 <= diff < len(you) * 0.8, diff)
    pg.locator(".defc.da .vz").screenshot(path=f"{OUT}/A-decoy.png")
    pg.clock.run_for(250); pg.locator(".defc.da .vz").screenshot(path=f"{OUT}/A-decoy-2.png")
    check("A10 說明文字維持「示意」", "示意" in pg.inner_text("#vz-a-cap") and "示意" in pg.inner_text("#vz-b-cap"))
    check("A11 沒有 JS 錯誤", not errs, errs)
    pg.screenshot(path=f"{OUT}/full-defense.png", full_page=False)
    ctx.close()

    # ===== 減少動態效果：靜態波形 =====
    ctx, pg, errs = open_page(b, reduce=True)
    DEF.update({"A": False, "B": False})
    s0 = (pg.get_attribute("#vz-a-you", "points"), pg.get_attribute("#vz-b-real", "points"))
    pg.clock.run_for(1500)
    s1 = (pg.get_attribute("#vz-a-you", "points"), pg.get_attribute("#vz-b-real", "points"))
    check("R1 減少動態效果：有波形、而且不會動", s0[0] and s0[1] and s0 == s1)
    a = pts(pg, "#vz-a-you"); check("R2 靜態 A 波形有 burst", max(abs(y - 65) for _, y in a) > 12)
    toggle(pg, "sw-a", True); pg.clock.run_for(500); toggle(pg, "sw-b", True); pg.clock.run_for(500)
    check("R3 開 A、B 後靜態圖重畫（出現紅色誘餌與雜訊線）", bool(pg.get_attribute("#vz-a-all", "points")) and bool(pg.get_attribute("#vz-b-noise", "points")))
    pg.locator(".defc.da .vz").screenshot(path=f"{OUT}/R-A.png"); pg.locator(".defc.db .vz").screenshot(path=f"{OUT}/R-B.png")
    check("R4 沒有 JS 錯誤", not errs, errs)
    ctx.close()

    # ===== 手機寬度 =====
    ctx, pg, errs = open_page(b, 390, 844)
    wv = float(pg.get_attribute("#vz-a", "viewBox").split()[2]); cw = pg.evaluate("document.getElementById('vz-a').clientWidth")
    check(f"M1 手機寬度 viewBox ＝ 實際寬度（{wv:.0f}）", abs(wv - cw) <= 1 and cw < 400, (wv, cw))
    pg.click("#a-test"); type_keys(pg, "hi", 200); pg.clock.run_for(100)
    pg.locator(".defc.da .vz").screenshot(path=f"{OUT}/M-A.png")
    check("M2 沒有橫向捲軸", not pg.evaluate("document.documentElement.scrollWidth>document.documentElement.clientWidth+1"))
    ctx.close()
    b.close()
print(f"\n{sum(results)} passed, {len(results)-sum(results)} failed"); sys.exit(0 if all(results) else 1)
