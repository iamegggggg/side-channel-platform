"""#52：結果只留在記憶體、兩頁互不相通、PDF 按鈕送出正確內容。"""
import json, os, sys
from lib import *

D = load_prefix("detect"); F = load_prefix("defense")
BASE = base()
results = []
def check(name, cond, extra=""):
    results.append(bool(cond)); print(("PASS " if cond else "FAIL ") + name + (("  → " + str(extra)) if (extra and not cond) else ""))

DET_TXT, DEF_TXT = "detect only sentence", "defense only sentence"
# 記錄所有寫入瀏覽器儲存的動作（sessionStorage／localStorage／IndexedDB／cookie）
SPY = """(() => {
  window.__stored = [];
  for (const S of [Storage.prototype]) { const o = S.setItem; S.setItem = function (k, v) { window.__stored.push([this === window.localStorage ? 'local' : 'session', String(k), String(v).slice(0, 200)]); return o.apply(this, arguments); }; }
  const idb = indexedDB.open; indexedDB.open = function () { window.__stored.push(['idb', String(arguments[0]), '']); return idb.apply(this, arguments); };
  const d = Object.getOwnPropertyDescriptor(Document.prototype, 'cookie');
  Object.defineProperty(document, 'cookie', { get() { return d.get.call(document); }, set(v) { window.__stored.push(['cookie', String(v).split('=')[0], '']); d.set.call(document, v); } });
})();"""
ALLOWED = {"sca-tour-done", "sca-lang", "sca-tour-seed"}   # 不是結果：導覽看過了、語言

def detect_upload(pg, final=DET_TXT):
    D["json_route"](pg, "**/api/keystroke/predict", D["ks"](gt="hello world", n=11, final=final))
    D["json_route"](pg, "**/api/website/predict", D["wb"]("Game"))
    pg.set_input_files("#dz-files", [D["WAV"], D["EVENTS"], D["WBCSV"]]); pg.wait_for_timeout(300)
    D["run_and_wait"](pg)

with sync_playwright() as p:
    b = launch(p)

    # ===== A. 結果不保存 =====
    ctx = b.new_context(viewport={"width": 1280, "height": 900}, accept_downloads=True); pg = ctx.new_page(); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.add_init_script(SPY)
    pg.goto(BASE + "#detect"); pg.wait_for_selector("#dz")
    check("A0 SCA.store 已移除（沒有跨頁暫存）", pg.evaluate("window.SCA.store === undefined"))
    detect_upload(pg)
    check("A1 偵測完成：結果卡與 PDF 鈕啟用", pg.is_visible("#dt-result") and not pg.is_disabled("#dt-pdf") and DET_TXT in pg.inner_text("#dt-result"))
    pg.click(".site-chip[data-site=Game]"); pg.wait_for_timeout(200)
    stored = pg.evaluate("window.__stored")
    check("A2 偵測過程中沒有寫入任何瀏覽器儲存（只可能是導覽／語言旗標）", all(s[1] in ALLOWED for s in stored), stored)
    dump = pg.evaluate("JSON.stringify([Object.entries(sessionStorage), Object.entries(localStorage)])")
    check("A3 sessionStorage／localStorage 裡找不到辨識結果、檔名、實際類別", all(w_ not in dump for w_ in (DET_TXT, "hello world", "a.wav", "Game", "ks", "wb")) and "sca.state.v1" not in dump, dump[:200])
    check("A4 沒有 sca.state.v1", pg.evaluate("sessionStorage.getItem('sca.state.v1')===null && localStorage.getItem('sca.state.v1')===null"))
    pg.reload(); pg.wait_for_selector("#dz"); pg.wait_for_timeout(500)
    check("A5 重新整理：偵測結果消失（結果卡、風險總覽都隱藏）", not pg.is_visible("#dt-result") and not pg.is_visible("#dt-risk"))
    check("A6 重新整理後 PDF 鈕停用、實際類別選擇也清空", pg.is_disabled("#dt-pdf") and pg.evaluate("document.querySelectorAll('#site-ask .site-chip[aria-pressed=true]').length") == 0)
    check("A7 沒有 JS 錯誤", not errs, errs)
    ctx.close()

    # ===== B. 舊版留下的 sca.state.v1 載入時被刪掉 =====
    ctx = b.new_context(viewport={"width": 1280, "height": 900}); pg = ctx.new_page()
    pg.goto(BASE + "#home"); pg.wait_for_timeout(300)
    legacy = json.dumps({"before": {"ks": {"corrected": "LEGACY SECRET"}, "wb": None, "source": "upload"}, "after": None, "actualSite": "Chat", "actualSiteAfter": None})
    pg.evaluate("s => { sessionStorage.setItem('sca.state.v1', s); localStorage.setItem('sca.state.v1', s); }", legacy)
    check("B0 先放進舊資料", pg.evaluate("sessionStorage.getItem('sca.state.v1') !== null && localStorage.getItem('sca.state.v1') !== null"))
    pg.goto(BASE + "#defense"); pg.reload(); pg.wait_for_selector("#v-defense", state="attached"); pg.wait_for_timeout(400)
    check("B1 載入後 sessionStorage 與 localStorage 的 sca.state.v1 都被刪除", pg.evaluate("sessionStorage.getItem('sca.state.v1') === null && localStorage.getItem('sca.state.v1') === null"))
    check("B2 舊資料沒有被顯示（防禦頁結果區是空的）", pg.inner_text("#df-res").strip() == "" and "LEGACY" not in pg.inner_text("body"))
    pg.evaluate("s => sessionStorage.setItem('sca.state.v1', s)", legacy)
    pg.goto(BASE + "#detect"); pg.reload(); pg.wait_for_selector("#dz"); pg.wait_for_timeout(400)
    check("B3 偵測頁載入也會刪除，且不顯示舊結果", pg.evaluate("sessionStorage.getItem('sca.state.v1') === null") and not pg.is_visible("#dt-result"))
    ctx.close()

    # ===== C. 兩頁互不相通 =====
    ctx = b.new_context(viewport={"width": 1280, "height": 900}, accept_downloads=True); pg = ctx.new_page(); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e))); pg.add_init_script(SPY)
    F["install_mocks"](pg)
    pg.clock.install()
    pg.goto(BASE + "#detect"); pg.wait_for_selector("#dz")
    detect_upload(pg); pg.clock.run_for(2000)
    pg.click(".site-chip[data-site=Chat]"); pg.wait_for_timeout(200)
    pg.goto(BASE + "#defense"); pg.wait_for_timeout(800)
    check("C1 偵測完直接到防禦頁：沒有偵測的結果、沒有偵測的文字", pg.inner_text("#df-res").strip() == "" and DET_TXT not in pg.inner_text("#v-defense"))
    check("C2 防禦頁的檢測鈕可按（不需要先偵測）、PDF 鈕停用", not pg.is_disabled("#df-run") and pg.is_disabled("#df-pdf"))
    F["rec_mocks"](pg, D["ks"](gt="hello world", n=11, final=DEF_TXT), D["wb"]("Search")); F["run_check"](pg)
    pg.wait_for_selector("#df-res .mod", timeout=8000); pg.clock.run_for(2000); pg.wait_for_timeout(300)
    check("C3 防禦檢測完成：只顯示這次檢測的文字（不含偵測頁的）", DEF_TXT in pg.inner_text("#df-res") and DET_TXT not in pg.inner_text("#df-res"))
    check("C4 防禦頁的實際類別沒有沿用偵測頁選的 Chat", pg.locator("#df-res .site-chip[aria-pressed=true]").count() == 0, pg.locator("#df-res .site-chip[aria-pressed=true]").count())
    pg.click('#df-res .site-chip[data-site="Video"]'); pg.wait_for_timeout(200)
    pg.goto(BASE + "#detect"); pg.wait_for_timeout(600)
    check("C5 回偵測頁：偵測結果還在、沒有防禦檢測的文字", pg.is_visible("#dt-result") and DET_TXT in pg.inner_text("#dt-result") and DEF_TXT not in pg.inner_text("#panel-detect"))
    check("C6 偵測頁的實際類別仍是 Chat（防禦頁選的 Video 沒有影響）", pg.get_attribute(".site-chip[data-site=Chat]", "aria-pressed") == "true" and pg.get_attribute(".site-chip[data-site=Video]", "aria-pressed") == "false")
    # PDF：偵測頁
    posted = []
    pg.route("**/api/report/pdf", lambda r: (posted.append(json.loads(r.request.post_data)), r.fulfill(status=200, content_type="application/pdf", body=b"%PDF-1.4 x"))[1])
    with pg.expect_download() as dl:
        pg.click("#dt-pdf")
    d0 = posted[-1]
    check("C7 偵測頁 PDF：檔名 sca_detect_report.pdf", dl.value.suggested_filename == "sca_detect_report.pdf", dl.value.suggested_filename)
    check("C8 偵測頁 PDF：kind=detect、沒有 defense 欄位", d0.get("kind") == "detect" and "defense" not in d0, sorted(d0))
    check("C9 偵測頁 PDF：actual_site=Chat（偵測頁自己選的）", d0.get("actual_site") == "Chat", d0.get("actual_site"))
    check("C10 偵測頁 PDF：只放偵測的結果，沒有防禦檢測的文字", (d0.get("keystroke") or {}).get("corrected") == DET_TXT and DEF_TXT not in json.dumps(d0, ensure_ascii=False), (d0.get("keystroke") or {}).get("corrected"))
    check("C11 偵測頁 PDF：請求只有這幾個欄位", set(d0) <= {"generated_at", "kind", "actual_site", "keystroke", "website"}, sorted(d0))
    pg.wait_for_timeout(300)
    check("C12 偵測頁 PDF：下載後訊息與按鈕文字", "已下載偵測報告" in pg.inner_text("#dt-pdf-msg") and pg.inner_text("#dt-pdf").strip() == "下載偵測報告 PDF")
    # 偵測頁選「不想回答」→ null
    pg.click(".site-chip[data-site=skip]"); pg.wait_for_timeout(200)
    with pg.expect_download():
        pg.click("#dt-pdf")
    check("C13 選「不想回答」→ actual_site 是 null", posted[-1].get("actual_site") is None, posted[-1].get("actual_site"))
    # 防禦頁 PDF：只放防禦檢測的結果
    pg.goto(BASE + "#defense"); pg.wait_for_timeout(500)
    with pg.expect_download() as dl:
        pg.click("#df-pdf")
    d1 = posted[-1]
    check("C14 防禦頁 PDF：kind=defense、檔名 sca_defense_report.pdf、actual_site=Video", d1.get("kind") == "defense" and dl.value.suggested_filename == "sca_defense_report.pdf" and d1.get("actual_site") == "Video", (d1.get("kind"), d1.get("actual_site")))
    check("C15 防禦頁 PDF：只放防禦檢測的文字，沒有偵測頁的", (d1.get("keystroke") or {}).get("corrected") == DEF_TXT and DET_TXT not in json.dumps(d1, ensure_ascii=False))
    stored = pg.evaluate("window.__stored")
    check("C16 整段流程沒有寫入任何瀏覽器儲存（只可能是導覽／語言旗標）", all(s[1] in ALLOWED for s in stored), stored)
    check("C17 沒有 JS 錯誤", not errs, errs)
    # 重新整理防禦頁：結果也消失
    pg.reload(); pg.wait_for_selector("#v-defense", state="attached"); pg.wait_for_timeout(600)
    check("C18 防禦頁重新整理：檢測結果消失、PDF 鈕停用", pg.inner_text("#df-res").strip() == "" and pg.is_disabled("#df-pdf"))
    ctx.close()

    # ===== D. 英文模式的字串 =====
    ctx = b.new_context(viewport={"width": 1280, "height": 900}); pg = ctx.new_page()
    pg.add_init_script("try{localStorage.setItem('sca-lang','en')}catch(e){}")
    pg.goto(BASE + "#defense"); pg.wait_for_selector("#v-defense", state="attached"); pg.wait_for_timeout(900)
    t = pg.inner_text("#v-defense")
    import re
    check("D1 英文防禦頁：沒有中文殘留", not re.search(r"[一-鿿]", t), re.findall(r"[^\n]*[一-鿿][^\n]*", t)[:4])
    check("D2 英文：標題、按鈕", "Defense & testing" in t and "Test under the current defense settings" in t and "Download defense test report (PDF)" in t, t[:200])
    pg.goto(BASE + "#detect"); pg.wait_for_timeout(900)
    check("D3 英文偵測頁：PDF 按鈕「Download detection report (PDF)」", "Download detection report (PDF)" in pg.inner_text("#panel-detect"))
    ctx.close()
    b.close()
bad = results.count(False)
print(f"\n{len(results) - bad} passed, {bad} failed"); sys.exit(1 if bad else 0)
