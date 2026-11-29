"""猜錯字元標示（#32）：紅字＋淡紅底、無底線、圖例只在有正確答案且真的有猜錯時出現、英文版。"""
import json, os, re, sys
from lib import *


OUT = out_dir("wrong_chars")



D = load_prefix("detect")     # ks, fresh, json_route, run_and_wait, WAV, EVENTS
F = load_prefix("defense")    # open_defense, snap, ks (防禦版), wb

results = []
def check(name, cond, extra=""):
    results.append(bool(cond))
    print(("PASS " if cond else "FAIL ") + name + (("  → " + str(extra)) if (extra and not cond) else ""))

CJK = re.compile(r"[\u4e00-\u9fff]")

JS_STYLE = """sel => { const e = document.querySelector(sel); const c = getComputedStyle(e);
  return {color: c.color, bg: c.backgroundColor, deco: c.textDecorationLine, w: c.fontWeight}; }"""

def style_ok(st):
    return st["color"] == "rgb(196, 67, 43)" and st["bg"] == "rgb(251, 230, 224)" and st["deco"] == "none"

with sync_playwright() as p:
    b = launch(p)

    # ===== 偵測頁 =====
    ctx, pg, errs = D["fresh"](b)
    D["json_route"](pg, "**/api/keystroke/predict", D["ks"](gt="hello world", n=11, final="hello wor1d"))
    pg.set_input_files("#dz-files", [D["WAV"], D["EVENTS"]]); pg.wait_for_timeout(300)
    D["run_and_wait"](pg)
    st = pg.evaluate(JS_STYLE, "#ks-final .err")
    check("D1 偵測頁猜錯的字：紅字＋淡紅底、沒有底線", style_ok(st), st)
    check("D2 圖例在結果下方（#ks-meta 內）且文字是「紅字＝猜錯的字元」",
          pg.evaluate("[...document.querySelectorAll('#ks-meta .err-legend')].map(e=>e.textContent.trim())") == ["紅字＝猜錯的字元"])
    check("D3 圖例在結果列的下面",
          pg.evaluate("document.querySelector('#ks-meta').getBoundingClientRect().top >= document.querySelector('#ks-final').getBoundingClientRect().bottom - 1"))
    sw = pg.evaluate("(()=>{const c=getComputedStyle(document.querySelector('#ks-meta .err-legend'),'::before');return [c.content,c.color,c.backgroundColor]})()")
    check("D4 圖例的色塊和猜錯字同色", sw[1] == "rgb(196, 67, 43)" and sw[2] == "rgb(251, 230, 224)", sw)
    pg.screenshot(path=f"{OUT}/D-zh.png", full_page=True)
    # 英文版
    pg.evaluate("window.SCA_setLang('en')"); pg.wait_for_timeout(500)
    t = pg.evaluate("document.querySelector('#ks-meta .err-legend').textContent.trim()")
    check("D5 英文版圖例是英文", t == "Red text = characters guessed wrong", t)
    meta_t = pg.inner_text("#ks-meta")
    check("D6 英文版結果下方沒有中文殘留", not CJK.search(meta_t), meta_t)
    pg.screenshot(path=f"{OUT}/D-en.png", full_page=True)
    check("D7 沒有 JS 錯誤", not errs, errs)
    ctx.close()

    # 手機寬度
    ctx, pg, errs = D["fresh"](b, w=390, h=844)
    D["json_route"](pg, "**/api/keystroke/predict", D["ks"](gt="hello world", n=11, final="hello wor1d"))
    pg.set_input_files("#dz-files", [D["WAV"], D["EVENTS"]]); pg.wait_for_timeout(300)
    D["run_and_wait"](pg)
    check("D8 手機寬度沒有橫向捲動", pg.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth"),
          pg.evaluate("[document.documentElement.scrollWidth, document.documentElement.clientWidth]"))
    check("D9 手機寬度仍有圖例", pg.evaluate("document.querySelectorAll('#ks-meta .err-legend').length") == 1)
    pg.screenshot(path=f"{OUT}/D-mobile.png", full_page=True)
    ctx.close()

    # 全對：有正確答案但沒有猜錯的字 → 不出圖例
    ctx, pg, errs = D["fresh"](b)
    D["json_route"](pg, "**/api/keystroke/predict", D["ks"](gt="hello world", n=11, raw="hello world", fz="hello world", final="hello world"))
    pg.set_input_files("#dz-files", [D["WAV"], D["EVENTS"]]); pg.wait_for_timeout(300)
    D["run_and_wait"](pg)
    check("D10 有正確答案但全對：沒有標示、沒有圖例",
          pg.evaluate("document.querySelectorAll('#ks-res .err').length") == 0 and pg.evaluate("document.querySelectorAll('.err-legend').length") == 0)
    ctx.close()

    # 沒有正確答案
    ctx, pg, errs = D["fresh"](b)
    D["json_route"](pg, "**/api/keystroke/predict", D["ks"]())
    pg.set_input_files("#dz-files", [D["WAV"]]); pg.wait_for_timeout(300)
    D["run_and_wait"](pg)
    check("D11 沒有正確答案：沒有標示、沒有圖例",
          pg.evaluate("document.querySelectorAll('#ks-res .err').length") == 0 and pg.evaluate("document.querySelectorAll('.err-legend').length") == 0)
    ctx.close()

    # 按鍵太少
    ctx, pg, errs = D["fresh"](b)
    D["json_route"](pg, "**/api/keystroke/predict", D["ks"](gt="hello", n=5, raw="hxllo", fz="hxllo", final="hxllo"))
    pg.set_input_files("#dz-files", [D["WAV"], D["EVENTS"]]); pg.wait_for_timeout(300)
    D["run_and_wait"](pg)
    check("D12 按鍵太少：沒有標示、沒有圖例",
          pg.evaluate("document.querySelectorAll('#ks-res .err').length") == 0 and pg.evaluate("document.querySelectorAll('.err-legend').length") == 0)
    ctx.close()

    # ===== 防禦頁 =====
    ctx, pg, errs = F["open_defense"](b, {"before": F["snap"](F["ks"](errs=1), F["wb"]()), "after": F["snap"](F["ks"](errs=2), F["wb"](), defense={"A": True, "B": False}), "actualSite": "Chat", "actualSiteAfter": "Chat"})
    st = pg.evaluate(JS_STYLE, ".rp-row.final .err")
    check("F1 防禦頁猜錯的字：紅字＋淡紅底、沒有底線", style_ok(st), st)
    leg = pg.evaluate("[...document.querySelectorAll('#df-res .err-legend')].map(e=>e.textContent.trim())")
    check("F2 防禦頁有一個圖例「紅字＝猜錯的字元」，舊的波浪線說明不見了",
          leg == ["紅字＝猜錯的字元"] and "波浪" not in pg.inner_text("#df-res"), leg)
    check("F3 圖例在結果列下方",
          pg.evaluate("document.querySelector('#df-res .err-legend').getBoundingClientRect().top >= document.querySelector('.rp-row.final').getBoundingClientRect().bottom - 1"))
    pg.screenshot(path=f"{OUT}/F-zh.png", full_page=True)
    pg.evaluate("window.SCA_setLang('en')"); pg.wait_for_timeout(500)
    t = pg.evaluate("document.querySelector('#df-res .err-legend').textContent.trim()")
    check("F4 防禦頁英文圖例", t == "Red text = characters guessed wrong", t)
    pg.screenshot(path=f"{OUT}/F-en.png", full_page=True)
    # 防禦狀態訊息 .df-card-status.err 不該被加上底色
    pg.evaluate("document.getElementById('df-st-a').className='df-card-status err'; document.getElementById('df-st-a').textContent='x'")
    s2 = pg.evaluate("(()=>{const c=getComputedStyle(document.getElementById('df-st-a'));return [c.backgroundColor,c.textDecorationLine,c.fontWeight]})()")
    check("F5 防禦開關的錯誤狀態文字（也叫 err）沒被加底色", s2[0] == "rgba(0, 0, 0, 0)" and s2[1] == "none", s2)
    check("F6 沒有 JS 錯誤", not errs, errs)
    ctx.close()

    # 防禦頁：沒有正確答案
    ctx, pg, errs = F["open_defense"](b, {"before": F["snap"](F["ks"](no_gt=True), None), "after": F["snap"](F["ks"](no_gt=True), None, defense={"A": True, "B": False})})
    check("F7 防禦頁（重測後）沒有正確答案：沒有標示、沒有圖例",
          pg.evaluate("document.querySelectorAll('#df-res .err').length") == 0 and pg.evaluate("document.querySelectorAll('.err-legend').length") == 0)
    ctx.close()

    # 防禦頁手機
    ctx, pg, errs = F["open_defense"](b, {"before": F["snap"](F["ks"](errs=1), F["wb"]()), "after": F["snap"](F["ks"](errs=2), F["wb"](), defense={"A": True, "B": False}), "actualSite": "Chat", "actualSiteAfter": "Chat"}, w=390, h=844)
    check("F8 防禦頁手機寬度沒有橫向捲動", pg.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth"))
    pg.screenshot(path=f"{OUT}/F-mobile.png", full_page=True)
    ctx.close()

    b.close()

print(f"\n{sum(results)}/{len(results)} 通過")
sys.exit(0 if all(results) else 1)
