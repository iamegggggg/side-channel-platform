"""防禦 A、B 開關：網頁上沒有音量與強度控制、開關狀態與 CPU／記憶體讀數、桌面版下載提示、減少動態效果。"""
import json, os, re, sys
from lib import *
BASE = base()
OUT = out_dir("defense_toggle")
results = []
def check(name, cond, extra=""):
    results.append(bool(cond)); print(("PASS " if cond else "FAIL ") + name + (("  → " + str(extra)) if (extra and not cond) else ""))

S = {"A": False, "B": False, "calls": [], "status_hits": 0}
def mocks(pg, vol=1.6, inten="high"):
    def status(r):
        S["status_hits"] += 1
        r.fulfill(status=200, content_type="application/json", body=json.dumps({"A": {"running": S["A"], "volume": vol}, "B": {"running": S["B"], "intensity": inten, "detail": {"cpu_percent": 50, "mem_percent": 60}}}))
    pg.route("**/api/defense/status", status)
    def tog(route):
        did = route.request.url.rstrip("/").split("/")[-2]; body = json.loads(route.request.post_data or "{}")
        S["calls"].append((did, body))
        if "enabled" in body: S[did] = bool(body["enabled"])
        route.fulfill(status=200, content_type="application/json", body=json.dumps({"success": True, "enabled": S[did]}))
    pg.route("**/api/defense/A/toggle", tog); pg.route("**/api/defense/B/toggle", tog)
    pg.route("**/api/defense/app-info", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps({"available": True})))

def open_page(b, w=1280, h=900, reduce=False, **kw):
    S.update({"A": False, "B": False, "calls": [], "status_hits": 0})
    ctx = b.new_context(viewport={"width": w, "height": h}, reduced_motion="reduce" if reduce else "no-preference")
    pg = ctx.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e))); mocks(pg, **kw)
    pg.goto(BASE + "#defense"); pg.wait_for_selector("#sw-a"); pg.wait_for_timeout(600)
    return ctx, pg, errs

with sync_playwright() as p:
    b = launch(p)

    # ===== 沒有控制項 =====
    ctx, pg, errs = open_page(b)
    ids = pg.evaluate("['a-vol','a-vol-out','b-lv'].filter(i => document.getElementById(i))")
    check("N1 網頁上沒有 #a-vol、#a-vol-out、#b-lv", ids == [], ids)
    check("N2 防禦頁沒有任何滑桿（range）或下拉（select）", pg.evaluate("document.querySelectorAll('#v-defense input[type=range], #v-defense select').length") == 0)
    t = pg.inner_text("#v-defense")
    check("N3 防禦頁文字沒有「誘餌音量」「雜訊強度」「倍」", all(w not in t for w in ("誘餌音量", "雜訊強度", " 倍", "low（輕）", "high（強）")), [w for w in ("誘餌音量", "雜訊強度", " 倍") if w in t])
    check("N4 A、B 卡片其他內容還在（開關、試打區、說明原理、示意動畫）",
          pg.is_visible("#sw-a") and pg.is_visible("#sw-b") and pg.is_visible("#a-test") and pg.locator("[data-explain=A]").is_visible() and pg.locator("[data-explain=B]").is_visible() and pg.is_visible("#vz-a") and pg.is_visible("#vz-b"))
    check("N5 卡片上沒有「調整只在桌面版」的提示字（依決定不加）", "桌面版提供" not in t, t[:0])
    pg.screenshot(path=f"{OUT}/defense.png", full_page=True)

    # ===== 請求內容 =====
    check("N6 載入時沒有送任何 toggle 請求（不會把後端回報的音量／強度再送回去）", S["calls"] == [], S["calls"])
    pg.click("#sw-a"); pg.wait_for_timeout(500)
    check("N7 啟動 A 的請求 body 只有 {enabled:true}，沒有 volume", S["calls"] == [("A", {"enabled": True})], S["calls"])
    pg.click("#sw-b"); pg.wait_for_timeout(500)
    check("N8 啟動 B 的請求 body 只有 {enabled:true}，沒有 intensity", S["calls"][-1] == ("B", {"enabled": True}), S["calls"])
    check("N9 開關狀態與 CPU／記憶體讀數正常", pg.get_attribute("#sw-a", "aria-checked") == "true" and pg.get_attribute("#sw-b", "aria-checked") == "true" and "CPU 50%" in pg.inner_text("#b-meter"), pg.inner_text("#b-meter"))
    pg.click("#sw-a"); pg.wait_for_timeout(300); pg.click("#sw-b"); pg.wait_for_timeout(300)
    check("N10 關閉：{enabled:false}", S["calls"][-2:] == [("A", {"enabled": False}), ("B", {"enabled": False})], S["calls"])
    check("N11 全部請求都沒有 volume 或 intensity", all("volume" not in c[1] and "intensity" not in c[1] for c in S["calls"]), S["calls"])

    # ===== 示意動畫仍會動（B 固定為中等的樣子）=====
    pg.click("#sw-b"); pg.wait_for_timeout(500)
    p1 = pg.get_attribute("#vz-b-noise", "points"); pg.wait_for_timeout(900); p2 = pg.get_attribute("#vz-b-noise", "points")
    check("N12 開 B 後紅色雜訊線有畫出來並持續變動", bool(p1) and p1 != p2, (p1 or "")[:30])
    pg.click("#sw-b"); pg.wait_for_timeout(300)
    check("N13 沒有 JS 錯誤", not errs, errs)

    # ===== 說明原理（中文／英文）=====
    pg.click("[data-explain=B]"); pg.wait_for_timeout(500)
    body = pg.inner_text("body")
    check("N14 B 的說明泡泡（中文）：強度固定預設、調整只在桌面版", "強度固定為預設的中等" in body and "調整功能只在 SCA-Defense 桌面版提供" in body and "強度可選" not in body)
    pg.evaluate("window.SCA_setLang('en')"); pg.wait_for_timeout(700)
    body = pg.inner_text("body")
    check("N15 英文版：泡泡有 fixed at the default medium level，沒有 low / medium / high", "fixed at the default medium level" in body and "can be low / medium / high" not in body, "")
    check("N16 英文版防禦頁沒有殘留中文", not re.search(r"[\u4e00-\u9fff]", pg.inner_text("#v-defense")), re.findall(r"[^\n]*[\u4e00-\u9fff][^\n]*", pg.inner_text("#v-defense"))[:3])
    pg.evaluate("window.SCA_setLang('zh')"); pg.wait_for_timeout(500)
    ctx.close()

    # ===== 減少動態效果 =====
    ctx, pg, errs = open_page(b, reduce=True)
    pg.click("#sw-b"); pg.wait_for_timeout(400)
    check("N17 減少動態效果：靜態圖正常、沒有錯誤", bool(pg.get_attribute("#vz-b-noise", "points")) and not errs, errs)
    ctx.close()

    # ===== 手機 =====
    ctx, pg, errs = open_page(b, 390, 844)
    check("N18 手機寬度：沒有橫向捲軸、兩張卡片都在", not pg.evaluate("document.documentElement.scrollWidth>document.documentElement.clientWidth+1") and pg.locator(".defc.da").is_visible() and pg.locator(".defc.db").is_visible())
    pg.locator(".defc.da").screenshot(path=f"{OUT}/A-mobile.png"); pg.locator(".defc.db").screenshot(path=f"{OUT}/B-mobile.png")
    ctx.close()
    b.close()

# ===== 皮可常見問題（檔案內容）=====
faq = json.load(open(str(ROOT / "pico_faq.json"), encoding="utf-8"))
ans = [x for x in (faq if isinstance(faq, list) else faq.get("faq") or []) if x.get("id") == "how-to-defend"]
ok = bool(ans) and "可以選輕／中／強" not in ans[0]["answer"] and "桌面版提供" in ans[0]["answer"]
check("N19 皮可常見問題 how-to-defend 不再說可以選強度，註明只在桌面版", ok, ans[0]["answer"][:80] if ans else "找不到 how-to-defend")
print(f"\n{sum(results)} passed, {len(results)-sum(results)} failed"); sys.exit(0 if all(results) else 1)
