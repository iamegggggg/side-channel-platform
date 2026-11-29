"""防禦頁：在目前的防禦設定下檢測的流程、結果、錯誤與提早停止、實際類別選擇、設定改動提示。"""
import json, os, sys
from lib import *

BASE = base()
OUT = out_dir("defense")

results = []
def check(name, cond, extra=""):
    results.append((bool(cond), name))
    print(("PASS " if cond else "FAIL ") + name + (("  → " + str(extra)) if (extra and not cond) else ""))

GT = "the quick brown fox jumps over lazy dogs"      # 40 字
def garble(text, n):                                  # 換掉前 n 個字元（每個換成 #）
    return "".join("#" if i < n else c for i, c in enumerate(text))
def ks(gt=GT, errs=1, n=40, warning=None, no_gt=False):
    final = garble(GT, errs)
    chars = list(GT)
    details = []
    for i in range(n):
        d = {"time": round(i * 0.3, 3), "predicted": chars[i % 40], "confidence": 0.9, "top3": []}
        if not no_gt: d["ground_truth"] = chars[i % 40]; d["correct"] = True
        details.append(d)
    out = {"success": True, "total": n, "raw_prediction": garble(GT, errs + 3), "after_module2": garble(GT, errs + 1), "corrected": final,
           "module2_enabled": True, "module3_enabled": True, "details": details}
    if not no_gt: out["ground_truth"] = GT; out["cnn_accuracy"] = 0.9
    if warning: out["warning"] = warning
    return out
def wb(label="Chat", scores=None):
    scores = scores or {"Search": 0.1, "Video": 0.1, "Chat": 0.7, "Game": 0.1}
    return {"success": True, "file": "x.csv", "windows": 30, "site": {"label": label, "label_raw": label, "id": 0, "confidence": scores[label], "all_scores": scores}, "evidence": []}
def snap(ks_=None, wb_=None, source="record", minutes=1, defense=None):
    d = {"ks": ks_, "wb": wb_, "source": source, "minutes": minutes, "at": 1}
    if defense is not None: d["defense"] = defense
    return d

DEF = {"A": False, "B": False, "intensity": "medium"}
LOG = []
def install_mocks(pg, app_available=True, toggle_fail=None):
    def status(route):
        body = {"A": {"running": DEF["A"]}, "B": {"running": DEF["B"]}}
        if DEF["B"]: body["B"]["intensity"] = DEF["intensity"]; body["B"]["detail"] = {"cpu_percent": 55, "mem_percent": 60}
        route.fulfill(status=200, content_type="application/json", body=json.dumps(body))
    pg.route("**/api/defense/status", status)
    def toggle(route):
        did = route.request.url.rstrip("/").split("/")[-2]
        body = json.loads(route.request.post_data or "{}")
        LOG.append((did, body))
        if toggle_fail:
            route.fulfill(status=500, content_type="application/json", body=json.dumps({"success": False, "error": toggle_fail})); return
        DEF[did] = bool(body.get("enabled"))
        if did == "B" and body.get("enabled"): DEF["intensity"] = body.get("intensity", "medium")
        route.fulfill(status=200, content_type="application/json", body=json.dumps({"success": True, "enabled": DEF[did]}))
    pg.route("**/api/defense/A/toggle", toggle); pg.route("**/api/defense/B/toggle", toggle)
    pg.route("**/api/defense/app-info", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps({"available": app_available, "filename": "SCA-Defense-Setup.exe" if app_available else None})))

def jr(pg, pattern, body, status=200):
    pg.route(pattern, lambda r: r.fulfill(status=status, content_type="application/json", body=json.dumps(body)))

def rec_mocks(pg, ks_body, wb_body, starts=None):
    def wbstart(route):
        if starts is not None: starts.append(json.loads(route.request.post_data or "{}"))
        route.fulfill(status=200, content_type="application/json", body=json.dumps({"success": True, "job_id": "w1"}))
    pg.route("**/api/website/record/start", wbstart)
    jr(pg, "**/api/keystroke/record/start", {"success": True, "job_id": "k1"})
    jr(pg, "**/api/keystroke/record/stop/k1", {"success": True}); jr(pg, "**/api/website/record/stop/w1", {"success": True})
    jr(pg, "**/api/website/record/status/w1", {"success": True, "status": "stopped"})
    jr(pg, "**/api/keystroke/record/predict/k1", ks_body if ks_body is not None else {"success": False, "error": "x"})
    jr(pg, "**/api/website/record/predict/w1", wb_body if wb_body is not None else {"success": False, "error": "x"})

RUN_LBL = "在目前的防禦設定下檢測"
def run_check(pg, seconds=61):
    """按「在目前的防禦設定下檢測」→ 同意 → 跑完整段錄製（假時鐘）→ 等辨識結束"""
    pg.click("#df-run"); pg.wait_for_timeout(400)
    if pg.is_visible("#cs-agree"): pg.click("#cs-agree")
    pg.wait_for_timeout(500)
    pg.clock.run_for(seconds * 1000); pg.wait_for_timeout(300)
    for _ in range(14):
        pg.clock.run_for(1500); pg.wait_for_timeout(250)
        if pg.inner_text("#df-run-lbl") == RUN_LBL and not pg.is_disabled("#df-run"): break

def open_defense(b, state=None, w=1280, h=900, app_available=True, toggle_fail=None, reset_def=True, defense=None, quick=False):
    """打開防禦頁。state（舊測試的寫法 {"before"/"after": snap, "actualSite": …}）：真的用模擬的錄製跑一次檢測，
    讓結果出現在畫面上（#52 起結果不再從瀏覽器儲存空間讀）。回傳 (ctx, pg, errs)。"""
    if reset_def: DEF.update({"A": False, "B": False, "intensity": "medium"})
    if defense: DEF.update(defense)   # 檢測時要先開著的防禦
    LOG.clear()
    narrow = w < 800 and bool(state)   # 手機寬度不能一鍵錄製：先用電腦寬度跑完檢測，再把視窗縮小
    ctx = b.new_context(viewport={"width": 1280 if narrow else w, "height": 900 if narrow else h}, accept_downloads=True)
    pg = ctx.new_page(); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    install_mocks(pg, app_available, toggle_fail)
    pg.clock.install()
    pg.goto(BASE + "#defense"); pg.wait_for_selector("#v-defense", state="attached"); pg.wait_for_timeout(500)
    s = (state or {}).get("after") or (state or {}).get("before")
    if s:
        if s.get("defense"): DEF.update({"A": bool(s["defense"].get("A")), "B": bool(s["defense"].get("B"))})
        pg.reload(); pg.wait_for_selector("#v-defense", state="attached"); pg.wait_for_timeout(500)
        rec_mocks(pg, s.get("ks"), s.get("wb")); run_check(pg)
        pg.wait_for_selector("#df-res >*", timeout=8000); pg.wait_for_timeout(300)
        site = (state or {}).get("actualSiteAfter") or (state or {}).get("actualSite")
        if site and pg.locator(f'#df-res .site-chip[data-site="{site}"]').count():
            pg.click(f'#df-res .site-chip[data-site="{site}"]'); pg.wait_for_timeout(200)
        pg.clock.resume(); pg.wait_for_timeout(1500)   # 數字跳動的動畫在假時鐘下停在一半，恢復後等它跑完
        if narrow: pg.set_viewport_size({"width": w, "height": h}); pg.wait_for_timeout(500)
    return ctx, pg, errs

BAD = ("未防禦時", "有效下降", "差異不大", "看第一次", "看防禦後", "防禦前後", "比較", "再次檢測", "重測", "請先偵測", "分析在偵測頁", "回偵測頁", "第一次")

with sync_playwright() as p:
    b = launch(p)

    # ===== A. 還沒檢測：頁面本身 =====
    ctx, pg, errs = open_defense(b, app_available=False)
    page_t = pg.inner_text("#v-defense")
    check("A1 標題「防禦與檢測」、副標是新的說明", pg.inner_text("#v-defense h1").strip() == "防禦與檢測" and "直接在目前的防禦設定下檢測" in pg.inner_text(".rp-head"), pg.inner_text(".rp-head")[:120])
    check("A2 還沒有結果：結果區是空的、沒有「請先偵測」", pg.inner_text("#df-res").strip() == "" and "請先偵測" not in page_t)
    check("A3 不必先偵測就能按檢測：按鈕啟用、文字是「在目前的防禦設定下檢測」", not pg.is_disabled("#df-run") and pg.inner_text("#df-run-lbl") == RUN_LBL)
    check("A4 有自己的錄製分鐘數輸入：預設 1、最少 1", pg.get_attribute("#df-minutes", "min") == "1" and pg.input_value("#df-minutes") == "1" and pg.get_attribute("#df-minutes", "type") == "number")
    check("A5 PDF 按鈕文字「下載防禦檢測報告 PDF」、沒有結果時停用", pg.inner_text("#df-pdf").strip() == "下載防禦檢測報告 PDF" and pg.is_disabled("#df-pdf"))
    check("A6 整頁沒有任何比較／再次檢測／第一次的字樣", not any(w_ in page_t for w_ in BAD), [w_ for w_ in BAD if w_ in page_t])
    check("A7 沒有「#df-src」說明、沒有連到偵測頁的連結", pg.locator("#df-src").count() == 0 and pg.locator("#v-defense a[href='#detect']").count() == 0)
    check("A8 沒有 JS 錯誤", not errs, errs)
    ctx.close()

    # ===== B. 開著防禦 A 直接檢測 =====
    ctx, pg, errs = open_defense(b)
    pg.click("#sw-a"); pg.wait_for_timeout(600)
    starts = []
    rec_mocks(pg, ks(errs=2), wb("Chat"), starts)
    pg.click("#df-run"); pg.wait_for_timeout(400)
    check("B1 按下檢測先出現使用須知", pg.is_visible("#cs-agree"))
    pg.click("#cs-agree"); pg.wait_for_timeout(500)
    check("B2 錄製中：狀態寫出目前的防禦「防禦 A 開・防禦 B 關」", "防禦 A 開・防禦 B 關" in pg.inner_text("#df-status"), pg.inner_text("#df-status"))
    check("B3 錄製中：按鈕變「停止並辨識」、分鐘數輸入停用", pg.inner_text("#df-run-lbl") == "停止並辨識" and pg.is_disabled("#df-minutes"))
    check("B4 資源錄製只錄 1 分鐘（預設）", starts and starts[-1].get("minutes") == 1, starts)
    pg.clock.run_for(61000); pg.wait_for_timeout(300)
    for _ in range(14):
        pg.clock.run_for(1500); pg.wait_for_timeout(250)
        if pg.inner_text("#df-run-lbl") == RUN_LBL and not pg.is_disabled("#df-run"): break
    pg.wait_for_selector("#df-res .mod", timeout=8000); pg.wait_for_timeout(300)
    t = pg.inner_text("#df-res")
    check("B5 檢測完成：模組一、模組二、風險區塊（結果卡裡的兩塊）都有", all(pg.locator(f"#df-res {s_}").count() >= 1 for s_ in (".mod.m1", ".mod.m2", ".rk-grid")) and pg.locator("#df-res .rk").count() == 2, t[:80])
    check("B6 標示當時開了哪些防禦：「這次檢測時：防禦 A 開・防禦 B 關」", "這次檢測時：防禦 A 開・防禦 B 關" in pg.inner_text(".df-now"), pg.inner_text(".df-now"))
    check("B7 結果區沒有任何比較字樣", not any(w_ in t for w_ in BAD), [w_ for w_ in BAD if w_ in t])
    check("B8 沒有橫幅、比較表、切換鈕", pg.locator("#df-res .df-banner, #df-res table.cmp, #df-res [data-view]").count() == 0)
    check("B9 檢測完成後分鐘數輸入恢復可用、PDF 鈕啟用", not pg.is_disabled("#df-minutes") and not pg.is_disabled("#df-pdf"))
    check("B10 狀態訊息：檢測完成，結果在下面", "檢測完成" in pg.inner_text("#df-status") and not any(w_ in pg.inner_text("#df-status") for w_ in BAD), pg.inner_text("#df-status"))
    check("B11 風險區塊沒有「未防禦時」", "未防禦" not in pg.inner_text("#df-res .rk-grid"))
    # C. 設定又改了
    check("C1 還沒改開關：沒有「設定已和這次檢測不同」", pg.locator("#df-res .notice").count() == 0)
    pg.click("#sw-b"); pg.wait_for_timeout(700)
    nt = pg.inner_text("#df-res .notice") if pg.locator("#df-res .notice").count() else ""
    check("C2 再開防禦 B：出現「設定已和這次檢測不同」，寫出目前與檢測時的設定", "設定已和這次檢測不同" in nt and "防禦 A 開・防禦 B 開" in nt and "防禦 A 開・防禦 B 關" in nt, nt)
    check("C3 提示沒有「再次檢測」「比較」", "再次檢測" not in nt and "比較" not in nt)
    check("C4 結果標籤仍是檢測當時的設定", "防禦 A 開・防禦 B 關" in pg.inner_text(".df-now .pill"))
    pg.click("#sw-b"); pg.wait_for_timeout(700)
    check("C5 設定改回來，提示消失", pg.locator("#df-res .notice").count() == 0)
    pg.screenshot(path=f"{OUT}/def52-result.png", full_page=True)
    check("B12 沒有 JS 錯誤", not errs, errs)
    ctx.close()

    # ===== D. 分鐘數 =====
    ctx, pg, errs = open_defense(b)
    starts = []; rec_mocks(pg, ks(), wb(), starts)
    pg.fill("#df-minutes", "0.2")
    pg.click("#df-run"); pg.wait_for_timeout(400)
    if pg.is_visible("#cs-agree"): pg.click("#cs-agree")
    pg.wait_for_timeout(500)
    check("D1 輸入 0.2 → 取最少 1 分鐘", starts and starts[-1].get("minutes") == 1, starts)
    pg.click("#df-run"); pg.wait_for_timeout(1500)    # 提早停止：不到時間不送進模型
    check("D2 提早停止：不辨識，說明錄製資料未達要求", "未達要求" in pg.inner_text("#df-status") and pg.locator("#df-res .mod").count() == 0, pg.inner_text("#df-status"))
    pg.fill("#df-minutes", "2"); starts.clear()
    pg.click("#df-run"); pg.wait_for_timeout(600)
    check("D3 輸入 2 → 錄 2 分鐘", starts and starts[-1].get("minutes") == 2, starts)
    pg.clock.run_for(61000); pg.wait_for_timeout(400)
    check("D4 滿 1 分鐘還沒結束（還在錄）", pg.inner_text("#df-run-lbl") == "停止並辨識", pg.inner_text("#df-run-lbl"))
    pg.clock.run_for(60500); pg.wait_for_timeout(400)
    for _ in range(14):
        pg.clock.run_for(1500); pg.wait_for_timeout(250)
        if pg.inner_text("#df-run-lbl") == RUN_LBL and not pg.is_disabled("#df-run"): break
    check("D5 滿 2 分鐘才結束並出結果", pg.locator("#df-res .mod").count() >= 1)
    pg.fill("#df-minutes", "99"); starts.clear(); pg.click("#df-run"); pg.wait_for_timeout(600)
    check("D6 上限 15 分鐘", starts and starts[-1].get("minutes") == 15, starts)
    ctx.close()

    # ===== E. 檢測失敗 =====
    ctx, pg, errs = open_defense(b)
    rec_mocks(pg, {"success": False, "error": "沒有偵測到按鍵"}, {"success": False, "error": "資源資料不足"}); run_check(pg)
    check("E1 兩個模組都失敗：狀態寫「檢測沒有成功」、沒有結果", "檢測沒有成功" in pg.inner_text("#df-status") and pg.locator("#df-res .mod").count() == 0, pg.inner_text("#df-status"))
    check("E2 PDF 仍停用、檢測鈕可再按", pg.is_disabled("#df-pdf") and not pg.is_disabled("#df-run"))
    check("E3 失敗訊息沒有「再次檢測」", "再次檢測" not in pg.inner_text("#df-status"))
    ctx.close()

    # ===== F. PDF =====
    ctx, pg, errs = open_defense(b, defense={"A": True, "B": False})
    rec_mocks(pg, ks(gt=GT, errs=1) if False else ks(errs=1), wb("Chat")); run_check(pg)
    pg.wait_for_selector("#df-res .mod", timeout=8000)
    posted = []
    pg.route("**/api/report/pdf", lambda r: (posted.append(json.loads(r.request.post_data)), r.fulfill(status=200, content_type="application/pdf", body=b"%PDF-1.4 x"))[1])
    with pg.expect_download() as dl:
        pg.click("#df-pdf")
    check("F1 下載檔名 sca_defense_report.pdf", dl.value.suggested_filename == "sca_defense_report.pdf", dl.value.suggested_filename)
    d0 = posted[-1]
    check("F2 請求 kind=defense、defense={A:true,B:false}", d0.get("kind") == "defense" and d0.get("defense") == {"A": True, "B": False}, d0.get("defense"))
    check("F3 沒選實際類別 → actual_site 是 null", d0.get("actual_site") is None, d0.get("actual_site"))
    check("F4 請求帶這一次的 keystroke 與 website，沒有別的結果欄位", d0.get("keystroke") and d0.get("website") and set(d0) <= {"generated_at", "kind", "defense", "actual_site", "keystroke", "website"}, sorted(d0))
    pg.wait_for_timeout(300)
    check("F5 下載後訊息「已下載防禦檢測報告。」、按鈕文字還原", "已下載防禦檢測報告" in pg.inner_text("#df-msg") and pg.inner_text("#df-pdf").strip() == "下載防禦檢測報告 PDF", (pg.inner_text("#df-msg"), pg.inner_text("#df-pdf")))
    pg.click('#df-res .site-chip[data-site="Search"]'); pg.wait_for_timeout(200)
    with pg.expect_download():
        pg.click("#df-pdf")
    check("F6 選了實際類別 Search → actual_site=Search", posted[-1].get("actual_site") == "Search", posted[-1].get("actual_site"))
    pg.click('#df-res .site-chip[data-site="skip"]'); pg.wait_for_timeout(200)
    with pg.expect_download():
        pg.click("#df-pdf")
    check("F7 選「不想回答」→ actual_site 是 null", posted[-1].get("actual_site") is None, posted[-1].get("actual_site"))
    # 開關改了之後下載：defense 仍是檢測當時的設定
    pg.click("#sw-b"); pg.wait_for_timeout(700)
    with pg.expect_download():
        pg.click("#df-pdf")
    check("F8 下載時送的 defense 是「檢測當時」的設定，不是現在的開關", posted[-1].get("defense") == {"A": True, "B": False}, posted[-1].get("defense"))
    pg.unroute("**/api/report/pdf")
    pg.route("**/api/report/pdf", lambda r: r.fulfill(status=400, content_type="application/json", body=json.dumps({"success": False, "error": "沒有可輸出的辨識結果，請先完成一次防禦檢測。"})))
    pg.click("#df-pdf"); pg.wait_for_timeout(500)
    check("F9 伺服器回錯誤 → 顯示「產生報告失敗：…」、按鈕恢復", "產生報告失敗" in pg.inner_text("#df-msg") and not pg.is_disabled("#df-pdf"), pg.inner_text("#df-msg"))
    ctx.close()

    # ===== G. 新的檢測取代舊的 =====
    ctx, pg, errs = open_defense(b, defense={"A": False, "B": False})
    rec_mocks(pg, ks(errs=1), wb("Chat")); run_check(pg)
    pg.click('#df-res .site-chip[data-site="Chat"]'); pg.wait_for_timeout(200)
    check("G1 選了實際類別 Chat → 顯示猜中", "猜中" in pg.inner_text("#df-res .m2"))
    pg.click("#sw-a"); pg.wait_for_timeout(600)
    rec_mocks(pg, ks(errs=30), wb("Game", {"Search": 0.1, "Video": 0.1, "Chat": 0.1, "Game": 0.7})); run_check(pg)
    pg.wait_for_timeout(300)
    check("G2 再檢測一次：標籤換成新的設定（防禦 A 開）", "防禦 A 開・防禦 B 關" in pg.inner_text(".df-now .pill"), pg.inner_text(".df-now .pill"))
    check("G3 新結果取代舊結果，實際類別選擇重置", "猜中" not in pg.inner_text("#df-res .m2") and pg.locator("#df-res .site-chip[aria-pressed=true]").count() == 0)
    check("G4 結果區只有一份（不會疊出兩組模組）", pg.locator("#df-res .mod.m1").count() == 1 and pg.locator("#df-res .rk-grid").count() == 1)
    ctx.close()

    # ===== H. 手機寬度 =====
    ctx, pg, errs = open_defense(b, w=390, h=844)
    check("H1 手機：檢測按鈕與分鐘數隱藏、顯示「檢測要用一鍵錄製，請在電腦上使用」", not pg.is_visible("#df-run") and not pg.is_visible("#df-minutes") and "請在電腦上使用" in pg.inner_text("#df-mobile-note"))
    check("H2 手機：頁面沒有橫向捲軸", pg.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth + 1"))
    ctx.close()

    b.close()
bad = [n for ok, n in results if not ok]
print(f"\n{len(results) - len(bad)} passed, {len(bad)} failed"); sys.exit(1 if bad else 0)
