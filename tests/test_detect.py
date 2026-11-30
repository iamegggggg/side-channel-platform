"""偵測頁：只上傳音訊／加按鍵事件／只上傳資源 CSV／兩者都有、風險區塊（鍵盤與網站分開評估、無法評估）、猜中猜錯、一鍵錄製各種情況。"""
import json, os, re, sys
from lib import *

BASE = base()
OUT = out_dir("detect")

results = []
def check(name, cond, extra=""):
    results.append((bool(cond), name, extra))
    print(("PASS " if cond else "FAIL ") + name + (("  → " + str(extra)) if (extra and not cond) else ""))

# ── 模擬後端回應（欄位照真實的 pipeline 回傳）──
def ks(gt=None, n=12, raw="hxllo wprld", fz="hallo world", final="hello world", warning=None, m3=True):
    chars = list(gt or (final + "xxxxxxxxxxxx")[:n])
    details = []
    for i in range(n):
        d = {"time": round(i * 0.3, 3), "predicted": chars[i % len(chars)], "confidence": 0.9, "top3": []}
        if gt is not None:
            d["ground_truth"] = chars[i % len(chars)]; d["correct"] = True
        details.append(d)
    out = {"success": True, "total": n, "raw_prediction": raw, "after_module2": fz, "corrected": final,
           "module2_enabled": True, "module3_enabled": m3, "details": details}
    if gt is not None:
        out["ground_truth"] = gt; out["cnn_accuracy"] = 0.9
    if warning: out["warning"] = warning
    return out
def wb(label="Game", scores=None):
    scores = scores or {"Search": 0.1, "Video": 0.1, "Chat": 0.2, "Game": 0.6}
    return {"success": True, "file": "x.csv", "windows": 30,
            "site": {"label": label, "label_raw": label, "id": 0, "confidence": scores[label], "all_scores": scores},
            "evidence": []}

WAV = {"name": "a.wav", "mimeType": "audio/wav", "buffer": b"RIFF$\x00\x00\x00WAVEfmt "}
EVENTS = {"name": "ev.csv", "mimeType": "text/csv", "buffer": b"seconds_elapsed,key\n0.5,h\n0.8,e\n1.1,l\n1.4,l\n1.7,o\n"}
WBCSV = {"name": "res.csv", "mimeType": "text/csv", "buffer": b"Time,CPU Total,CPU Package,Memory Used,Memory,GPU Core,GPU Power,Upload Speed,Download Speed\n1,2,3,4,5,6,7,8,9\n"}

def json_route(pg, pattern, body, status=200, counter=None):
    def h(route):
        if counter is not None: counter.append(route.request.url)
        route.fulfill(status=status, content_type="application/json", body=json.dumps(body))
    pg.route(pattern, h)

def fresh(b, w=1280, h=900, clock=False):
    ctx = b.new_context(viewport={"width": w, "height": h}, accept_downloads=True)
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    if clock: pg.clock.install()
    pg.goto(BASE + "#detect"); pg.wait_for_selector("#dz")
    return ctx, pg, errs

# #61／#69 之後，風險等級在結果卡裡的兩個區塊：第 0 個是鍵盤聲學風險、第 1 個是網站辨識風險
def rk(pg, i): return pg.inner_text(f"#dt-risk-body .rk >> nth={i}")
def rk_big(pg, i): return pg.inner_text(f"#dt-risk-body .rk >> nth={i} >> .big").strip()
def rk_text(pg, i): return pg.inner_text(f"#dt-risk-body .rk >> nth={i} >> .rk-t")
def rk_note(pg, i): return pg.inner_text(f"#dt-risk-body .rk >> nth={i} >> .rk-note")
def rk_cls(pg, i): return pg.get_attribute(f"#dt-risk-body .rk >> nth={i}", "class") or ""

def run_and_wait(pg):
    pg.click("#dt-run"); pg.wait_for_function("!document.querySelector('#dt-run').disabled", timeout=8000)
    pg.wait_for_timeout(1200)   # 數字跳動約 0.9 秒，等它結束再讀

with sync_playwright() as p:
    b = launch(p)

    # ===== A. 頁面本身 =====
    ctx, pg, errs = fresh(b)
    check("A1 偵測頁可見、執行鈕一開始是停用的", pg.is_visible("#dz") and pg.is_disabled("#dt-run"))
    check("A2 一鍵錄製按鈕在電腦寬度可見、手機提示隱藏", pg.is_visible("#rec-btn") and not pg.is_visible("#rec-mobile-note"))
    check("A3 結果卡一開始隱藏", not pg.is_visible("#dt-result"))
    check("A4 舊的偵測元素都不在了", pg.evaluate("!document.getElementById('detect-dropzone') && !document.getElementById('consent-scrim')"))
    check("A5 偵測頁用到的皮可表情圖都載入（detect、upload）", pg.evaluate("[...document.querySelectorAll('#panel-detect img.ph-pico, #panel-detect img.dz-pico')].every(i=>i.complete&&i.naturalWidth>0)"))
    check("A6 舊外殼已經移除", pg.evaluate("document.getElementById('legacy-shell')===null"))
    pg.screenshot(path=f"{OUT}/A-detect-empty.png", full_page=True)
    ctx.close()

    # ===== B. 只上傳 .wav（沒有正確答案）=====
    ctx, pg, errs = fresh(b)
    json_route(pg, "**/api/keystroke/predict", ks())
    pg.set_input_files("#dz-files", [WAV]); pg.wait_for_timeout(300)
    check("B1 選了音訊後執行鈕啟用", not pg.is_disabled("#dt-run"))
    run_and_wait(pg)
    m1 = pg.inner_text(".dt-mod.m1")
    check("B2 顯示還原出的句子", "hello world" in pg.inner_text("#ks-final"))
    check("B3 鍵盤聲學風險是「無法評估」（風險區塊在結果卡裡，共兩塊）", rk_big(pg, 0) == "無法評估" and "na" in rk_cls(pg, 0).split() and pg.locator("#dt-risk-body .rk").count() == 2, (rk_big(pg, 0), rk_cls(pg, 0)))
    check("B4 ★ 模組一區塊沒有任何百分比", "%" not in m1, m1)
    check("B5 ★ 鍵盤風險區塊的說明文字沒有任何百分比（算不出就不顯示數字）", "%" not in rk_text(pg, 0), rk_text(pg, 0))
    check("B6 ★ 無法評估時仍寫出示範門檻（高 ≥ 80%、中 ≥ 50%），沒有出現「低風險」的字樣", "示範門檻" in rk_note(pg, 0) and "80%" in rk_note(pg, 0) and "低風險" not in rk(pg, 0), rk(pg, 0))
    check("B7 說明為什麼沒有正確率並提示怎麼補", "一鍵錄製" in m1 and "按鍵事件" in m1)
    check("B8 沒有正確答案那一列", not pg.is_visible("#ks-gt-row"))
    check("B9 沒有「還原率」字樣", "還原率" not in pg.inner_text("#dt-result"))
    check("B10 網站模組顯示「這次沒有系統資源資料」", "沒有系統資源資料" in pg.inner_text("#wb-empty"))
    check("B11 類別選項不顯示（沒有網站資料）", not pg.is_visible("#site-ask"))
    pg.screenshot(path=f"{OUT}/B-wav-only.png", full_page=True)
    check("B12 沒有 JS 錯誤", not errs, errs)
    ctx.close()

    # ===== C. .wav + 按鍵事件 CSV（有正確答案，≥10 下）=====
    ctx, pg, errs = fresh(b)
    json_route(pg, "**/api/keystroke/predict", ks(gt="hello world", n=11, final="hello wor1d"))
    pg.set_input_files("#dz-files", [WAV, EVENTS]); pg.wait_for_timeout(300)
    run_and_wait(pg)
    m1 = pg.inner_text(".dt-mod.m1")
    check("C1 顯示正確答案那一列", pg.is_visible("#ks-gt-row") and "hello world" in pg.inner_text("#ks-gt"))
    check("C2 字元正確率是真實計算結果 90.9%（hello wor1d 對 hello world）", "90.9%" in m1, m1)
    check("C3 鍵盤風險等級：高（≥80%），區塊也寫出同一個字元正確率", rk_big(pg, 0) == "高" and "hi" in rk_cls(pg, 0).split() and "90.9%" in rk_text(pg, 0), (rk_big(pg, 0), rk_cls(pg, 0), rk_text(pg, 0)))
    check("C4 ★ 畫面標「示範門檻」並寫出門檻", "示範門檻" in rk_note(pg, 0) and "80%" in rk_note(pg, 0) and "50%" in rk_note(pg, 0), rk_note(pg, 0))
    check("C5 預測裡錯的字有標記", pg.evaluate("document.querySelectorAll('#ks-final .err').length") == 1)
    pg.screenshot(path=f"{OUT}/C-with-gt.png", full_page=True)
    ctx.close()

    # ===== D. 有按鍵事件但按鍵太少（< 10 下）=====
    ctx, pg, errs = fresh(b)
    json_route(pg, "**/api/keystroke/predict", ks(gt="hello", n=5, final="hello"))
    pg.set_input_files("#dz-files", [WAV, EVENTS]); pg.wait_for_timeout(300)
    run_and_wait(pg)
    m1 = pg.inner_text(".dt-mod.m1")
    check("D1 ★ 按鍵太少：不顯示正確率（沒有百分比）", "%" not in m1, m1)
    check("D2 說明至少需要 10 下", "至少 10 下" in m1)
    check("D3 鍵盤風險等級：無法評估、說明裡沒有百分比", rk_big(pg, 0) == "無法評估" and "%" not in rk_text(pg, 0), (rk_big(pg, 0), rk_text(pg, 0)))
    ctx.close()

    # ===== E. 只上傳資源 CSV（網站）=====
    ctx, pg, errs = fresh(b)
    json_route(pg, "**/api/website/predict", wb())
    pg.set_input_files("#dz-files", [WBCSV]); pg.wait_for_timeout(300)
    run_and_wait(pg)
    m2 = pg.inner_text(".dt-mod.m2")
    check("E1 判斷結果：遊戲", "遊戲" in pg.inner_text("#wb-lab"))
    check("E2 ★ 沒選類別：只有「模型信心（不是正確率） 60.0%」", all(t in pg.inner_text("#wb-conf") for t in ("模型信心", "不是正確率", "60.0%")), pg.inner_text("#wb-conf"))
    wr = pg.inner_text("#wb-res")
    check("E3 沒選類別時結果區沒有猜中／猜錯", not pg.is_visible("#wb-judge") and "猜中" not in wr and "猜錯" not in wr, wr)
    check("E4 類別選項出現（5 個）", pg.is_visible("#site-ask") and pg.evaluate("document.querySelectorAll('#site-ask .site-chip').length") == 5)
    check("E5 沒選實際類別：網站風險是「無法評估」，並提示要選類別（沒有編造等級）", rk_big(pg, 1) == "無法評估" and "選擇實際類別" in rk_text(pg, 1), (rk_big(pg, 1), rk_text(pg, 1)))
    check("E5b 沒有鍵盤資料：鍵盤風險也是「無法評估」", rk_big(pg, 0) == "無法評估")
    pg.click(".site-chip[data-site=Chat]"); pg.wait_for_timeout(200)
    j = pg.inner_text("#wb-judge")
    check("E6 選聊天 → 猜錯，實際類別（聊天）信心 20.0%", "猜錯" in j and "20.0%" in j and "聊天" in j, j)
    check("E6b 選聊天 → 網站風險跟著依「實際類別的模型信心 20.0%」分級：低", rk_big(pg, 1) == "低" and "lo" in rk_cls(pg, 1).split() and "20.0%" in rk_text(pg, 1), (rk_big(pg, 1), rk_cls(pg, 1), rk_text(pg, 1)))
    check("E7 選了類別後不再顯示整體「模型信心」那段", pg.inner_text("#wb-conf").strip() == "")
    check("E8 選項標示為按下", pg.get_attribute(".site-chip[data-site=Chat]", "aria-pressed") == "true")
    pg.click(".site-chip[data-site=Game]"); pg.wait_for_timeout(200)
    check("E9 改選遊戲 → 猜中，信心 60.0%", "猜中" in pg.inner_text("#wb-judge") and "60.0%" in pg.inner_text("#wb-judge"), pg.inner_text("#wb-judge"))
    check("E10 網站風險區塊跟著更新：中、說明提到 60.0%", rk_big(pg, 1) == "中" and "60.0%" in rk_text(pg, 1), (rk_big(pg, 1), rk_text(pg, 1)))
    pg.screenshot(path=f"{OUT}/E-website-hit.png", full_page=True)
    pg.click(".site-chip[data-site=skip]"); pg.wait_for_timeout(200)
    check("E11 選「不想回答」→ 回到只顯示模型信心，網站風險回到無法評估", "模型信心" in pg.inner_text("#wb-conf") and not pg.is_visible("#wb-judge") and rk_big(pg, 1) == "無法評估", rk_big(pg, 1))
    pg.click(".site-chip[data-site=Chat]"); pg.wait_for_timeout(100)
    pg.reload(); pg.wait_for_selector("#dz"); pg.wait_for_timeout(300)
    check("E12 重新整理後結果清空（不保存）：結果卡隱藏、PDF 鈕停用、儲存空間沒有結果", not pg.is_visible("#dt-result") and pg.is_disabled("#dt-pdf") and pg.evaluate("sessionStorage.getItem('sca.state.v1')===null && localStorage.getItem('sca.state.v1')===null"), pg.inner_text("#dt-result")[:80])
    json_route(pg, "**/api/website/predict", wb()); pg.set_input_files("#dz-files", [WBCSV]); pg.wait_for_timeout(300); run_and_wait(pg)
    check("E13a 重新偵測一次後結果出現、PDF 鈕啟用", pg.is_visible("#dt-result") and not pg.is_disabled("#dt-pdf"))
    pg.click("#dt-again"); pg.wait_for_timeout(200)
    check("E13 按「重新偵測」清空：結果卡消失、PDF 鈕停用", not pg.is_visible("#dt-result") and pg.is_disabled("#dt-pdf"))
    ctx.close()

    # ===== F. 兩個模組一起（上傳）=====
    ctx, pg, errs = fresh(b)
    json_route(pg, "**/api/keystroke/predict", ks(gt="hello world", n=11, final="hello world"))
    json_route(pg, "**/api/website/predict", wb())
    pg.set_input_files("#dz-files", [WAV, EVENTS, WBCSV]); pg.wait_for_timeout(300)
    run_and_wait(pg)
    check("F1 兩個模組都有結果", pg.is_visible("#ks-res") and pg.is_visible("#wb-res"))
    check("F2 鍵盤風險等級（100% → 高），不影響網站區塊", rk_big(pg, 0) == "高" and rk_big(pg, 1) == "無法評估", (rk_big(pg, 0), rk_big(pg, 1)))
    check("F3 兩個風險區塊各自評估：鍵盤寫字元正確率、網站要求選類別，沒有合併成一個整體等級", "100.0%" in rk_text(pg, 0) and "選擇實際類別" in rk_text(pg, 1) and pg.locator("#dt-level, #dt-line").count() == 0)
    check("F4 偵測頁有「下載偵測報告 PDF」按鈕，放在結果卡上方、有結果時啟用", pg.inner_text("#dt-pdf").strip() == "下載偵測報告 PDF" and not pg.is_disabled("#dt-pdf") and pg.evaluate("document.getElementById('dt-pdf').getBoundingClientRect().bottom <= document.getElementById('dt-result').getBoundingClientRect().top"))
    check("F5 結果卡仍有「看分析報告與防禦」連到防禦頁", pg.get_attribute("#dt-result a.btn.primary", "href") == "#defense")
    # 失敗路徑
    ctx.close()

    # ===== G. 後端回錯誤 =====
    ctx, pg, errs = fresh(b)
    json_route(pg, "**/api/keystroke/predict", {"success": False, "error": "無法解碼這個音訊檔"})
    pg.set_input_files("#dz-files", [WAV]); pg.wait_for_timeout(200)
    run_and_wait(pg)
    check("G1 後端錯誤顯示在模組一，不當成結果", "無法解碼這個音訊檔" in pg.inner_text("#ks-empty"), pg.inner_text(".dt-mod.m1"))
    check("G2 沒有任何結果時不產生等級（風險區塊隱藏）", not pg.is_visible("#dt-risk-body"))
    ctx.close()

    # ===== H. 手機寬度 =====
    ctx, pg, errs = fresh(b, 390, 844)
    check("H1 一鍵錄製按鈕與分鐘輸入隱藏", not pg.is_visible("#rec-btn") and not pg.is_visible("#rec-minutes"))
    check("H2 顯示「一鍵錄製請在電腦上使用」", "一鍵錄製請在電腦上使用" in pg.inner_text("#rec-mobile-note"))
    check("H3 上傳照常（拖放區可見）", pg.is_visible("#dz"))
    json_route(pg, "**/api/keystroke/predict", ks(gt="hello world", n=11, final="hello world"))
    pg.set_input_files("#dz-files", [WAV, EVENTS]); pg.wait_for_timeout(200)
    run_and_wait(pg)
    check("H4 手機上傳辨識能走完", pg.is_visible("#ks-res"))
    check("H5 手機沒有橫向捲軸", not pg.evaluate("document.documentElement.scrollWidth>document.documentElement.clientWidth+1"))
    pg.screenshot(path=f"{OUT}/H-mobile.png", full_page=True)
    ctx.close()

    # ===== I. 一鍵錄製（假時鐘）=====
    def rec_mocks(pg, ks_body, wb_body, started):
        json_route(pg, "**/api/keystroke/record/start", {"success": True, "job_id": "k1"}, counter=started)
        json_route(pg, "**/api/website/record/start", {"success": True, "job_id": "w1"}, counter=started)
        json_route(pg, "**/api/keystroke/record/stop/k1", {"success": True})
        json_route(pg, "**/api/website/record/stop/w1", {"success": True})
        json_route(pg, "**/api/website/record/status/w1", {"success": True, "status": "stopped"})
        json_route(pg, "**/api/keystroke/record/predict/k1", ks_body)
        json_route(pg, "**/api/website/record/predict/w1", wb_body)
    def wait_done(pg, n=14):
        for _ in range(n):
            pg.clock.run_for(1500); pg.wait_for_timeout(250)
            if pg.evaluate("!document.getElementById('rec-btn').disabled && document.getElementById('rec-lbl').textContent==='開始一鍵錄製' && (document.getElementById('ks-res').hidden===false || document.getElementById('wb-res').hidden===false)"):
                return True
        return False

    # I1 正常錄製，有按鍵事件
    ctx, pg, errs = fresh(b, clock=True)
    started = []
    rec_mocks(pg, ks(gt="the weather is nice", n=19, final="the weather is nice"), wb("Chat", {"Search": 0.1, "Video": 0.1, "Chat": 0.7, "Game": 0.1}), started)
    pg.click("#rec-btn"); pg.wait_for_timeout(300)
    check("I1 第一次按下會先出現使用須知（同意前沒有任何錄製請求）", pg.is_visible("#cs-scrim") and not started, started)
    pg.screenshot(path=f"{OUT}/I-consent.png")
    pg.click("#cs-cancel"); pg.wait_for_timeout(200)
    check("I2 按「再想想」關閉、仍沒有錄製請求", not pg.is_visible("#cs-scrim") and not started)
    pg.click("#rec-btn"); pg.click("#cs-agree"); pg.wait_for_timeout(500)
    check("I3 同意後才送出兩個錄製請求", len(started) == 2, started)
    check("I4 錄製中：按鈕變「停止並辨識」、打字框出現", pg.inner_text("#rec-lbl") == "停止並辨識" and pg.is_visible("#rec-live"))
    check("I5 錄製中結果卡顯示「錄製中」提示，不是「沒有資料」", "錄製中" in pg.inner_text("#ks-empty"), pg.inner_text("#ks-empty"))
    pg.clock.run_for(5000); pg.wait_for_timeout(100)
    check("I6 計時器在走", "00:05" in pg.inner_text("#rec-timer"), pg.inner_text("#rec-timer"))
    pg.screenshot(path=f"{OUT}/I-recording.png", full_page=True)
    pg.clock.run_for(56000); pg.wait_for_timeout(300)
    ok = wait_done(pg); pg.clock.run_for(1500); pg.wait_for_timeout(100)   # 假時鐘下讓數字跳動跑完
    check("I7 到時間自動停止並辨識完成", ok)
    check("I8 一鍵錄製有正確答案 → 字元正確率 100.0%、等級高", "100.0%" in pg.inner_text(".dt-mod.m1") and rk_big(pg, 0) == "高", pg.inner_text(".dt-mod.m1")[:120])
    check("I9 錄音音檔與資源 CSV 的下載連結出現", pg.is_visible("#ks-dl-audio") and pg.is_visible("#wb-dl-csv") and "/record/download/" in (pg.get_attribute("#ks-dl-audio", "href") or ""))
    check("I10 網站：類別選項在錄製結束後出現；選了才有猜中／猜錯", pg.is_visible("#site-ask") and not pg.is_visible("#wb-judge"))
    pg.click(".site-chip[data-site=Chat]"); pg.wait_for_timeout(200)
    check("I11 選聊天 → 猜中、實際類別信心 70.0%", "猜中" in pg.inner_text("#wb-judge") and "70.0%" in pg.inner_text("#wb-judge"), pg.inner_text("#wb-judge"))
    pg.screenshot(path=f"{OUT}/I-recorded.png", full_page=True)
    check("I12 沒有 JS 錯誤", not errs, errs)
    ctx.close()

    # I13 一鍵錄製但沒攔到按鍵（warning）
    ctx, pg, errs = fresh(b, clock=True)
    started = []
    rec_mocks(pg, ks(warning="這次錄製沒有攔截到任何按鍵事件（pynput 全域監聽可能被系統擋掉了）。"), wb(), started)
    pg.click("#rec-btn"); pg.click("#cs-agree"); pg.wait_for_timeout(500)
    pg.clock.run_for(61000); pg.wait_for_timeout(300); wait_done(pg)
    check("I13 ★ 沒攔到按鍵：顯示後端 warning、沒有百分比、等級無法評估",
          "沒有攔截到任何按鍵" in pg.inner_text("#dt-status") and "%" not in pg.inner_text(".dt-mod.m1") and rk_big(pg, 0) == "無法評估",
          (pg.inner_text("#dt-status"), rk_big(pg, 0)))
    ctx.close()

    # I14 提早停止（未達要求時間）→ 略過辨識
    ctx, pg, errs = fresh(b, clock=True)
    started = []; predicted = []
    rec_mocks(pg, ks(), wb(), started)
    json_route(pg, "**/api/keystroke/record/predict/k1", ks(), counter=predicted)
    pg.click("#rec-btn"); pg.click("#cs-agree"); pg.wait_for_timeout(500)
    pg.clock.run_for(10000); pg.wait_for_timeout(100)
    pg.click("#rec-btn"); pg.wait_for_timeout(500)
    check("I14 提早停止：顯示未達時間、略過辨識、沒有送去辨識", "未達要求時間" in pg.inner_text("#dt-status") and not predicted and not pg.is_visible("#dt-result"), pg.inner_text("#dt-status"))
    check("I15 提早停止後按鈕恢復可再錄", not pg.is_disabled("#rec-btn") and pg.inner_text("#rec-lbl") == "開始一鍵錄製")
    ctx.close()

    # I16 兩邊都啟動失敗
    ctx, pg, errs = fresh(b, clock=True)
    json_route(pg, "**/api/keystroke/record/start", {"success": False, "error": "找不到麥克風"})
    json_route(pg, "**/api/website/record/start", {"success": False, "error": "缺少套件"})
    pg.click("#rec-btn"); pg.click("#cs-agree"); pg.wait_for_timeout(500)
    check("I16 兩邊都啟動失敗：顯示兩個原因、按鈕恢復", "找不到麥克風" in pg.inner_text("#dt-status") and "缺少套件" in pg.inner_text("#dt-status") and pg.inner_text("#rec-lbl") == "開始一鍵錄製", pg.inner_text("#dt-status"))
    ctx.close()

    # ===== J. 皮可「＋」＝附加檔案；其他頁面 =====
    ctx, pg, errs = fresh(b)
    pg.click("#pico-launch"); pg.wait_for_timeout(500)
    check("J1 偵測頁的皮可有「＋」", pg.is_visible("#pico-plus"))
    with pg.expect_file_chooser(timeout=4000) as fc:
        pg.click("#pico-plus")
    check("J2 按「＋」打開檔案選擇", fc.value is not None)
    pg.goto(BASE + "#home"); pg.wait_for_timeout(300)
    check("J3 首頁的皮可沒有「＋」", not pg.is_visible("#pico-plus"))
    ctx.close()

    # ===== K. 其他頁面不受影響 =====
    ctx, pg, errs = fresh(b)
    for v in ("home", "game", "defense", "enterprise", "detect"):
        pg.goto(BASE + "#" + v); pg.wait_for_timeout(350)
    pg.goto(BASE + "#defense"); pg.wait_for_timeout(400)
    check("K1 防禦頁（新版）可用：開關在、不必先偵測就能檢測", pg.evaluate("document.querySelectorAll('#v-defense .switch').length") == 2 and not pg.is_disabled("#df-run") and "請先偵測" not in pg.inner_text("#v-defense"))
    check("K2 全程沒有 JS 錯誤", not errs, errs)
    ctx.close()
    b.close()

fails = [r for r in results if not r[0]]
print(f"\n{len(results) - len(fails)} passed, {len(fails)} failed")
sys.exit(1 if fails else 0)
