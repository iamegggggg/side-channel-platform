"""#54 前端：偵測頁、防禦頁的「刪除這次錄音」、下載連結收起、10 分鐘自動刪除提示、說明文字、離開網頁時刪除。
錄製 API 全部用模擬回應＋假時鐘（沒有真的錄音）。"""
import json, os, re, sys
from lib import *

D = load_prefix("detect"); F = load_prefix("defense")
BASE = base()
OUT = out_dir("recording_ui")
results = []
def check(name, cond, extra=""):
    results.append(bool(cond)); print(("PASS " if cond else "FAIL ") + name + (("  → " + str(extra)[:240]) if (extra and not cond) else ""))
RETAIN = "錄音只暫存在執行這個網站的電腦記憶體中，辨識完 10 分鐘內自動刪除，你也可以立即刪除。"
RETAIN_EN = "Recordings are kept only in the memory of the computer running this website. They are deleted automatically within 10 minutes after recognition, and you can delete them right away."
CJK = re.compile(r"[㐀-鿿]")
KS = D["ks"](gt="the weather is nice", n=19, final="the weather is nice")
WB = D["wb"]("Chat", {"Search": 0.1, "Video": 0.1, "Chat": 0.7, "Game": 0.1})

def mocks(pg, started=None, deletes=None, delete_status=200, download=None):
    """錄製流程＋刪除 API＋下載的模擬。started/deletes 收集請求內容。"""
    def start(route):
        if started is not None: started.append((route.request.url.split("/api/")[1], json.loads(route.request.post_data or "{}")))
        job = "k1" if "keystroke" in route.request.url else "w1"
        route.fulfill(status=200, content_type="application/json", body=json.dumps({"success": True, "job_id": job}))
    pg.route("**/api/keystroke/record/start", start); pg.route("**/api/website/record/start", start)
    D["json_route"](pg, "**/api/keystroke/record/stop/k1", {"success": True}); D["json_route"](pg, "**/api/website/record/stop/w1", {"success": True})
    D["json_route"](pg, "**/api/website/record/status/w1", {"success": True, "status": "stopped"})
    D["json_route"](pg, "**/api/keystroke/record/predict/k1", KS); D["json_route"](pg, "**/api/website/record/predict/w1", WB)
    def delete(route):
        if deletes is not None: deletes.append(json.loads(route.request.post_data or "{}"))
        if delete_status != 200:
            route.fulfill(status=delete_status, content_type="application/json", body=json.dumps({"success": False, "error": "伺服器忙線中"}))
        else:
            route.fulfill(status=200, content_type="application/json", body=json.dumps({"success": True, "deleted": {"ks": True, "wb": True}}))
    pg.route("**/api/record/delete", delete)
    def dl(route):
        if download == "gone":
            route.fulfill(status=410, content_type="application/json", body=json.dumps({"success": False, "error": "錄音已自動刪除：…", "code": "recording_gone"}))
        else:
            route.fulfill(status=200, content_type="audio/wav" if "keystroke" in route.request.url else "text/csv", body=b"RIFFxxxx" if "keystroke" in route.request.url else b"a,b\n1,2\n")
    pg.route("**/api/keystroke/record/download/**", dl); pg.route("**/api/website/record/download/**", dl)

def detect_record(pg, wait=True):
    pg.click("#rec-btn"); pg.wait_for_timeout(300)
    if pg.is_visible("#cs-agree"): pg.click("#cs-agree")
    pg.wait_for_timeout(500)
    pg.clock.run_for(61000); pg.wait_for_timeout(300)
    for _ in range(14):
        pg.clock.run_for(1500); pg.wait_for_timeout(250)
        if pg.evaluate("!document.getElementById('rec-btn').disabled && document.getElementById('rec-lbl').textContent==='開始一鍵錄製' && (document.getElementById('ks-res').hidden===false || document.getElementById('wb-res').hidden===false)"): break
    pg.clock.run_for(1500); pg.wait_for_timeout(200)

# sendBeacon 在頁面卸載時送出，Playwright 的 route 攔不到；改記錄「呼叫了什麼」（存在這個測試專用的 sessionStorage，重新整理後還在），
# 另外用伺服器的存取 log 確認請求真的送到。
BEACON_SPY = """(() => { const o = navigator.sendBeacon.bind(navigator);
  navigator.sendBeacon = function (u, d) { try { sessionStorage.setItem('__beacons', (sessionStorage.getItem('__beacons') || '') + '|' + u + ' ' + (d && d.type) + ' ' + (d && d.size)); } catch (e) {} return o(u, d); }; })();"""
EXPECT = "/api/record/delete application/json " + str(len(json.dumps({"ks_job_id": "k1", "wb_job_id": "w1"}, separators=(",", ":"))))
def log_count(): return server_log().count("POST /api/record/delete")
def beacons(pg): return pg.evaluate("sessionStorage.getItem('__beacons') || ''")
def vis(pg, sel): return pg.is_visible(sel)

with sync_playwright() as p:
    b = launch(p)

    # ═════ A. 偵測頁 ═════
    ctx, pg, errs = D["fresh"](b, clock=True); started, deletes = [], []
    mocks(pg, started, deletes)
    check("A1 一鍵錄製旁寫明保存與刪除規則（完整句子）", RETAIN in pg.inner_text(".rec-box"), pg.inner_text(".rec-box")[:300])
    check("A2 還沒有結果時沒有刪除按鈕", not vis(pg, "#dt-del"))
    detect_record(pg)
    check("A3 錄製辨識完成：送出的兩個開始請求都帶 source=detect", sorted((u, d.get("source")) for u, d in started) == [("keystroke/record/start", "detect"), ("website/record/start", "detect")], started)
    check("A4 辨識完成後：刪除按鈕、錄音下載、CSV 下載都在；「已從伺服器刪除」沒出現", vis(pg, "#dt-del") and vis(pg, "#ks-dl-audio") and vis(pg, "#wb-dl-csv") and not vis(pg, "#ks-gone") and not vis(pg, "#wb-gone"))
    check("A5 按鈕文字是「刪除這次錄音」", pg.inner_text("#dt-del").strip() == "刪除這次錄音")
    pg.screenshot(path=f"{OUT}/A-before-delete.png", full_page=True)
    # 下載：用 fetch 取檔，檔名正確
    with pg.expect_download() as dl: pg.click("#ks-dl-audio")
    check("A6 點「下載錄音音檔」：下載到 keystroke_record_k1.wav", dl.value.suggested_filename == "keystroke_record_k1.wav", dl.value.suggested_filename)
    with pg.expect_download() as dl: pg.click("#wb-dl-csv")
    check("A7 點「下載資源 CSV」：下載到 website_record_w1.csv", dl.value.suggested_filename == "website_record_w1.csv", dl.value.suggested_filename)
    check("A8 下載成功時連結仍在", vis(pg, "#ks-dl-audio") and vis(pg, "#wb-dl-csv") and vis(pg, "#dt-del"))
    # 刪除
    pg.click("#dt-del"); pg.wait_for_timeout(500)
    check("A9 刪除 API 收到這次的兩個工作編號", deletes == [{"ks_job_id": "k1", "wb_job_id": "w1"}], deletes)
    check("A10 刪除後：下載錄音與資源 CSV 的連結都隱藏", not vis(pg, "#ks-dl-audio") and not vis(pg, "#wb-dl-csv"))
    check("A11 刪除後：兩處都顯示「已從伺服器刪除」", pg.inner_text("#ks-gone").strip() == "已從伺服器刪除" and pg.inner_text("#wb-gone").strip() == "已從伺服器刪除", (pg.inner_text("#ks-gone"), pg.inner_text("#wb-gone")))
    check("A12 刪除按鈕收起、訊息說明已刪除", not vis(pg, "#dt-del") and "已從伺服器刪除" in pg.inner_text("#dt-del-msg"), pg.inner_text("#dt-del-msg"))
    check("A13 辨識結果本身還在（只刪伺服器上的錄音）", "the weather is nice" in pg.inner_text("#dt-result") and vis(pg, "#dt-risk-body"))
    check("A14 按鍵事件 CSV（瀏覽器自己產生的）連結仍在", vis(pg, "#ks-dl-csv"))
    check("A15 刪除後偵測報告 PDF 仍可下載（不依賴伺服器上的錄音）", not pg.is_disabled("#dt-pdf"))
    pg.screenshot(path=f"{OUT}/A-after-delete.png", full_page=True)
    pg.clock.run_for(11 * 60 * 1000); pg.wait_for_timeout(200)
    check("A16 已刪除後 10 分鐘計時不會又改成別的訊息", "已從伺服器刪除" in pg.inner_text("#dt-del-msg") and pg.inner_text("#ks-gone").strip() == "已從伺服器刪除")
    check("A17 沒有 JS 錯誤", not errs, errs)
    ctx.close()

    # ── 刪除失敗：連結不能收起來
    ctx, pg, errs = D["fresh"](b, clock=True); deletes = []
    mocks(pg, None, deletes, delete_status=500); detect_record(pg)
    pg.click("#dt-del"); pg.wait_for_timeout(500)
    check("B1 刪除失敗：顯示失敗訊息、按鈕還在可再按", "刪除失敗" in pg.inner_text("#dt-del-msg") and "伺服器忙線中" in pg.inner_text("#dt-del-msg") and vis(pg, "#dt-del") and not pg.is_disabled("#dt-del"), pg.inner_text("#dt-del-msg"))
    check("B2 刪除失敗：下載連結沒有被收起來、也沒顯示「已從伺服器刪除」", vis(pg, "#ks-dl-audio") and vis(pg, "#wb-dl-csv") and not vis(pg, "#ks-gone"))
    ctx.close()

    # ── 下載時伺服器說已不在（410）：收起連結並說明
    ctx, pg, errs = D["fresh"](b, clock=True)
    mocks(pg, None, [], download="gone"); detect_record(pg)
    pg.click("#ks-dl-audio"); pg.wait_for_timeout(500)
    check("C1 下載回 410：連結全部收起來", not vis(pg, "#ks-dl-audio") and not vis(pg, "#wb-dl-csv") and not vis(pg, "#dt-del"))
    check("C2 顯示「錄音已自動刪除」（不是 404 頁面、也沒有離開這一頁）", pg.inner_text("#ks-gone").strip() == "錄音已自動刪除" and "錄音已自動刪除" in pg.inner_text("#dt-del-msg") and pg.url.endswith("#detect"), (pg.inner_text("#dt-del-msg"), pg.url))
    check("C3 結果仍在", "the weather is nice" in pg.inner_text("#dt-result"))
    check("C4 沒有 JS 錯誤", not errs, errs)
    ctx.close()

    # ── 10 分鐘到了，畫面自己收起連結
    ctx, pg, errs = D["fresh"](b, clock=True)
    mocks(pg, None, [], download=None); detect_record(pg)
    pg.clock.run_for(9 * 60 * 1000); pg.wait_for_timeout(200)
    check("D1 辨識完 9 分鐘：連結還在", vis(pg, "#ks-dl-audio") and vis(pg, "#wb-dl-csv") and vis(pg, "#dt-del"))
    pg.clock.run_for(70 * 1000); pg.wait_for_timeout(300)
    check("D2 超過 10 分鐘：連結收起、顯示「錄音已自動刪除」、刪除按鈕收起", not vis(pg, "#ks-dl-audio") and not vis(pg, "#wb-dl-csv") and not vis(pg, "#dt-del") and pg.inner_text("#wb-gone").strip() == "錄音已自動刪除", (pg.inner_text("#wb-gone")))
    check("D3 辨識結果仍在", "the weather is nice" in pg.inner_text("#dt-result"))
    ctx.close()

    # ── 上傳辨識（沒有一鍵錄製）：沒有刪除按鈕、沒有錄音連結
    ctx, pg, errs = D["fresh"](b); deletes = []
    pg.route("**/api/record/delete", lambda r: (deletes.append(1), r.fulfill(status=200, content_type="application/json", body='{"success":true}'))[1])
    D["json_route"](pg, "**/api/keystroke/predict", D["ks"](gt="hello world", n=11, final="hello world")); D["json_route"](pg, "**/api/website/predict", D["wb"]("Game"))
    pg.set_input_files("#dz-files", [D["WAV"], D["EVENTS"], D["WBCSV"]]); pg.wait_for_timeout(300); D["run_and_wait"](pg)
    check("E1 上傳辨識：沒有「刪除這次錄音」按鈕（沒有伺服器上的錄音）", not vis(pg, "#dt-del"))
    check("E2 上傳辨識：沒有錄音音檔連結、沒有「已從伺服器刪除」", not vis(pg, "#ks-dl-audio") and not vis(pg, "#wb-dl-csv") and not vis(pg, "#ks-gone") and not vis(pg, "#wb-gone"))
    pg.click("#dt-again"); pg.wait_for_timeout(300)
    check("E3 上傳辨識後「重新偵測」不會呼叫刪除 API", deletes == [], deletes)
    ctx.close()

    # ── 重新偵測／太短／離開網頁
    ctx, pg, errs = D["fresh"](b, clock=True); deletes = []
    mocks(pg, None, deletes); detect_record(pg)
    pg.click("#dt-again"); pg.wait_for_timeout(300)
    check("F1 一鍵錄製辨識後按「重新偵測」：順手請伺服器刪除這次錄音", deletes == [{"ks_job_id": "k1", "wb_job_id": "w1"}], deletes)
    check("F2 重新偵測後刪除按鈕、連結都收起", not vis(pg, "#dt-del") and not vis(pg, "#dt-result"))
    ctx.close()
    ctx, pg, errs = D["fresh"](b, clock=True); deletes = []
    mocks(pg, None, deletes)
    pg.click("#rec-btn"); pg.wait_for_timeout(300)
    if pg.is_visible("#cs-agree"): pg.click("#cs-agree")
    pg.wait_for_timeout(500); pg.clock.run_for(8000); pg.wait_for_timeout(100)
    pg.click("#rec-btn"); pg.wait_for_timeout(600)
    check("F3 錄製時間不夠就停止：資料不會用，馬上請伺服器刪除", deletes == [{"ks_job_id": "k1", "wb_job_id": "w1"}], deletes)
    check("F4 這種情況沒有結果、沒有刪除按鈕", not vis(pg, "#dt-del") and not vis(pg, "#dt-result"))
    ctx.close()
    ctx, pg, errs = D["fresh"](b, clock=True); deletes = []
    pg.add_init_script(BEACON_SPY); pg.reload(); pg.wait_for_selector("#dz")
    mocks(pg, None, deletes); detect_record(pg); n0 = log_count()
    pg.reload(); pg.wait_for_selector("#dz"); pg.wait_for_timeout(700)
    check("F5 辨識完直接重新整理：離開前用 sendBeacon 請伺服器刪除這次的兩個工作", EXPECT in beacons(pg), beacons(pg))
    check("F5b 該請求真的送到伺服器（存取 log 多一筆 POST /api/record/delete）", log_count() == n0 + 1, (n0, log_count()))
    check("F6 重新整理後結果消失", not vis(pg, "#dt-result"))
    ctx.close()
    ctx, pg, errs = D["fresh"](b, clock=True); deletes = []
    pg.add_init_script(BEACON_SPY); pg.reload(); pg.wait_for_selector("#dz")
    mocks(pg, None, deletes)
    pg.click("#rec-btn"); pg.wait_for_timeout(300)
    if pg.is_visible("#cs-agree"): pg.click("#cs-agree")
    pg.wait_for_timeout(500); pg.clock.run_for(5000); pg.wait_for_timeout(100); n0 = log_count()
    pg.reload(); pg.wait_for_selector("#dz"); pg.wait_for_timeout(700)
    check("F7 錄製進行中重新整理：伺服器上的錄音（麥克風）也一併請它刪除", EXPECT in beacons(pg) and log_count() == n0 + 1, (beacons(pg), n0, log_count()))
    # 沒有任何伺服器上的錄音時，離開網頁不會送出請求
    n1 = log_count(); pg.reload(); pg.wait_for_selector("#dz"); pg.wait_for_timeout(700)
    check("F8 沒有錄音時重新整理：不送刪除請求", log_count() == n1, (n1, log_count()))
    ctx.close()

    # ── 手機寬度：沒有一鍵錄製，說明文字也一併隱藏
    ctx, pg, errs = D["fresh"](b, w=390, h=844)
    check("G1 手機寬度：一鍵錄製的說明隱藏（因為不能一鍵錄製）", not vis(pg, ".rec-box .rec-retain"))
    ctx.close()

    # ═════ H. 防禦頁 ═════
    def open_def(started=None, deletes=None, delete_status=200, download=None, lang=None):
        ctx = b.new_context(viewport={"width": 1280, "height": 900}, accept_downloads=True); pg = ctx.new_page(); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        if lang: pg.add_init_script(f"try{{localStorage.setItem('sca-lang','{lang}')}}catch(e){{}}")
        F["install_mocks"](pg); mocks(pg, started, deletes, delete_status, download)
        pg.clock.install(); pg.goto(BASE + "#defense"); pg.wait_for_selector("#v-defense", state="attached"); pg.wait_for_timeout(500)
        return ctx, pg, errs
    ctx, pg, errs = open_def(started := [], deletes := []);
    check("H1 防禦頁檢測旁寫明保存與刪除規則", RETAIN in pg.inner_text("#v-defense"), "")
    check("H2 還沒檢測時沒有刪除按鈕", not vis(pg, "#df-del"))
    F["run_check"](pg); pg.wait_for_selector("#df-res .mod", timeout=8000); pg.clock.run_for(1500); pg.wait_for_timeout(300)
    check("H3 檢測的兩個開始請求都帶 source=defense", sorted((u, d.get("source")) for u, d in started) == [("keystroke/record/start", "defense"), ("website/record/start", "defense")], started)
    check("H4 結果區有「刪除這次錄音」按鈕，沒有「已從伺服器刪除」", vis(pg, "#df-del") and pg.inner_text("#df-del").strip() == "刪除這次錄音" and "已從伺服器刪除" not in pg.inner_text("#df-res"))
    pg.screenshot(path=f"{OUT}/H-before-delete.png", full_page=True)
    pg.click("#df-del"); pg.wait_for_timeout(500)
    check("H5 刪除 API 收到這次的兩個工作編號", deletes == [{"ks_job_id": "k1", "wb_job_id": "w1"}], deletes)
    check("H6 刪除後顯示「已從伺服器刪除」、按鈕收起", "已從伺服器刪除" in pg.inner_text("#df-res") and not vis(pg, "#df-del"))
    check("H7 結果與「這次檢測時：…」標示仍在", "這次檢測時" in pg.inner_text("#df-res") and vis(pg, "#df-res .rk-grid"))
    check("H8 刪除後防禦檢測報告 PDF 仍可下載", not pg.is_disabled("#df-pdf"))
    pg.screenshot(path=f"{OUT}/H-after-delete.png", full_page=True)
    check("H9 沒有 JS 錯誤", not errs, errs)
    ctx.close()
    # 刪除失敗
    ctx, pg, errs = open_def(None, deletes := [], 500)
    F["run_check"](pg); pg.wait_for_selector("#df-res .mod", timeout=8000); pg.wait_for_timeout(300)
    pg.click("#df-del"); pg.wait_for_timeout(500)
    check("I1 刪除失敗：顯示失敗訊息，按鈕還在可再按，沒有顯示已刪除", "刪除失敗" in pg.inner_text("#df-res") and vis(pg, "#df-del") and not pg.is_disabled("#df-del") and "已從伺服器刪除" not in pg.inner_text("#df-res"), pg.inner_text("#df-res")[:200])
    ctx.close()
    # 10 分鐘
    ctx, pg, errs = open_def()
    F["run_check"](pg); pg.wait_for_selector("#df-res .mod", timeout=8000); pg.clock.run_for(1500)
    pg.clock.run_for(9 * 60 * 1000); pg.wait_for_timeout(200)
    check("J1 9 分鐘：刪除按鈕還在", vis(pg, "#df-del"))
    pg.clock.run_for(70 * 1000); pg.wait_for_timeout(300)
    check("J2 超過 10 分鐘：顯示「錄音已自動刪除」、按鈕收起、結果仍在", "錄音已自動刪除" in pg.inner_text("#df-res") and not vis(pg, "#df-del") and vis(pg, "#df-res .rk-grid"))
    ctx.close()
    # 開始新檢測：舊結果標示已刪（伺服器已刪掉同一頁的舊錄音）
    ctx, pg, errs = open_def()
    F["run_check"](pg); pg.wait_for_selector("#df-res .mod", timeout=8000); pg.wait_for_timeout(200)
    pg.click("#df-run"); pg.wait_for_timeout(600)
    check("K1 開始第二次檢測：上一次的結果標示「已從伺服器刪除」、刪除按鈕收起", "已從伺服器刪除" in pg.inner_text("#df-res") and not vis(pg, "#df-del"))
    ctx.close()
    # 時間不夠／沒有結果：馬上刪
    ctx, pg, errs = open_def(None, deletes := [])
    pg.click("#df-run"); pg.wait_for_timeout(400)
    if pg.is_visible("#cs-agree"): pg.click("#cs-agree")
    pg.wait_for_timeout(500); pg.clock.run_for(5000); pg.wait_for_timeout(100)
    pg.click("#df-run"); pg.wait_for_timeout(600)
    check("L1 防禦頁錄製時間不夠：馬上請伺服器刪除", deletes == [{"ks_job_id": "k1", "wb_job_id": "w1"}], deletes)
    ctx.close()
    ctx, pg, errs = open_def(None, deletes := [])
    D["json_route"](pg, "**/api/keystroke/record/predict/k1", {"success": False, "error": "x"}); D["json_route"](pg, "**/api/website/record/predict/w1", {"success": False, "error": "y"})
    F["run_check"](pg); pg.wait_for_timeout(500)
    check("L2 兩個模組都辨識失敗（沒有結果可看）：錄音也馬上刪除", deletes == [{"ks_job_id": "k1", "wb_job_id": "w1"}] and "檢測沒有成功" in pg.inner_text("#df-status"), (deletes, pg.inner_text("#df-status")))
    ctx.close()
    # 離開網頁
    ctx, pg, errs = open_def(None, deletes := [])
    pg.add_init_script(BEACON_SPY)
    pg.reload(); pg.wait_for_selector("#v-defense", state="attached"); pg.wait_for_timeout(400)
    F["run_check"](pg); pg.wait_for_selector("#df-res .mod", timeout=8000); pg.wait_for_timeout(200); n0 = log_count()
    pg.reload(); pg.wait_for_selector("#v-defense", state="attached"); pg.wait_for_timeout(700)
    check("L3 防禦頁檢測完重新整理：離開前用 sendBeacon 請伺服器刪除", EXPECT in beacons(pg) and log_count() == n0 + 1, (beacons(pg), n0, log_count()))
    ctx.close()

    # ═════ M. 英文版 ═════
    ctx, pg, errs = D["fresh"](b, clock=True)
    pg.evaluate("localStorage.setItem('sca-lang','en')"); pg.reload(); pg.wait_for_selector("#dz"); pg.clock.install() if False else None
    mocks(pg, None, []); pg.wait_for_timeout(800)
    check("M1 英文版：一鍵錄製旁的保存說明已翻譯", RETAIN_EN in pg.inner_text(".rec-box"), pg.inner_text(".rec-box")[-300:])
    detect_record(pg)
    check("M2 英文版：刪除按鈕「Delete this recording」", pg.inner_text("#dt-del").strip() == "Delete this recording", pg.inner_text("#dt-del"))
    pg.click("#dt-del"); pg.wait_for_timeout(1500)
    en = [pg.inner_text(s).strip() for s in ("#ks-gone", "#wb-gone", "#dt-del-msg")]
    check("M3 英文版：刪除後的提示全是英文", en[0] == "Deleted from the server" and en[1] == "Deleted from the server" and en[2] == "This recording and its resource log have been deleted from the server." and not any(CJK.search(t) for t in en), en)
    ctx.close()
    ctx, pg, errs = open_def(lang="en")
    F["run_check"](pg); pg.wait_for_selector("#df-res .mod", timeout=8000); pg.wait_for_timeout(1500)
    check("M4 英文版防禦頁：保存說明與刪除按鈕已翻譯", RETAIN_EN in pg.inner_text("#v-defense") and "Delete this recording" in pg.inner_text("#df-res"), pg.inner_text("#df-res")[:200])
    pg.click("#df-del"); pg.wait_for_timeout(1500)
    check("M5 英文版防禦頁：刪除後顯示 Deleted from the server", "Deleted from the server" in pg.inner_text("#df-res"), pg.inner_text("#df-res")[:200])
    ctx.close()

    b.close()
print(f"\n{sum(results)} passed, {len(results)-sum(results)} failed"); sys.exit(0 if all(results) else 1)
