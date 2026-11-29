"""皮可常見問題按鈕。"""
import re, sys
from lib import *
BASE = base()
res = []
def check(n, c, e=""):
    res.append(bool(c)); print(("PASS " if c else "FAIL ") + n + (("  → " + str(e)[:200]) if (e and not c) else ""))
with sync_playwright() as p:
    b = launch(p)
    ctx = b.new_context(viewport={"width": 1280, "height": 900}); pg = ctx.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.add_init_script("try{sessionStorage.setItem('sca-tour-done','1');localStorage.setItem('sca-tour-done','1')}catch(e){}")
    pg.goto(BASE + "#home"); pg.wait_for_selector("#pico-launch", state="attached"); pg.wait_for_timeout(1200)
    pg.click("#pico-launch"); pg.wait_for_selector("#pico-panel:not(.hidden)"); pg.wait_for_timeout(800)
    chips = pg.locator("#pico-body [data-faq]")
    n = chips.count()
    idx = None
    for i in range(n):
        if "旁通道攻擊" in chips.nth(i).inner_text(): idx = i; break
    check("F1 找到「什麼是旁通道攻擊」的常見問題鈕", idx is not None, [chips.nth(i).inner_text() for i in range(n)])
    chips.nth(idx).click(); pg.wait_for_timeout(1200)
    t = pg.inner_text("#pico-body")
    check("F2 中文回答：有「鍵盤聲學旁通道攻擊」，沒有 ASCA", "鍵盤聲學旁通道攻擊" in t and "ASCA" not in t, t[-300:])
    pg.evaluate("window.SCA_setLang('en')"); pg.wait_for_timeout(900)
    t = pg.inner_text("#pico-body")
    check("F3 英文回答：有 Keyboard acoustic side-channel attacks，沒有 ASCA", "Keyboard acoustic side-channel attacks" in t and "ASCA" not in t, t[-300:])
    check("F4 沒有 JS 錯誤", not errs, errs)
    b.close()
print(f"{sum(res)}/{len(res)}"); sys.exit(0 if all(res) else 1)
