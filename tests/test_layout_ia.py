"""結果頁的資訊架構與版面：偵測頁與防禦頁的結果卡（風險區塊在卡裡，#61／#69）、全站寬度 1280px、左緣對齊、長段落寬度。"""
import json, os, re, sys
from lib import *


OUT = out_dir("layout_ia")

BASE = base()

D = load_prefix("detect")     # ks, wb, fresh, json_route, run_and_wait, WAV, EVENTS, WBCSV
F = load_prefix("defense")    # open_defense, snap, ks（防禦版）、wb、rec_mocks、retest

results = []
def check(name, cond, extra=""):
    results.append(bool(cond)); print(("PASS " if cond else "FAIL ") + name + (("  → " + str(extra)[:220]) if (extra and not cond) else ""))

CJK = re.compile(r"[\u4e00-\u9fff]")
def run_detect(pg, files, ks_body=None, wb_body=None):
    if ks_body is not None: D["json_route"](pg, "**/api/keystroke/predict", ks_body)
    if wb_body is not None: D["json_route"](pg, "**/api/website/predict", wb_body)
    pg.set_input_files("#dz-files", files); pg.wait_for_timeout(300)
    D["run_and_wait"](pg)

with sync_playwright() as p:
    b = launch(p)

    # 風險區塊（#61、#69）：結果卡裡的兩塊，第 0 塊鍵盤聲學風險、第 1 塊網站辨識風險
    BIG = lambda pg, sel, i: pg.inner_text(f"{sel} .rk >> nth={i} >> .big").strip()
    TXT = lambda pg, sel, i: pg.inner_text(f"{sel} .rk >> nth={i} >> .rk-t")
    CLS = lambda pg, sel, i: (pg.get_attribute(f"{sel} .rk >> nth={i}", "class") or "").split()
    PIC = lambda pg, sel, i: pg.get_attribute(f"{sel} .rk >> nth={i} >> .rk-pico", "src") or ""
    NOTE = lambda pg, sel, i: pg.inner_text(f"{sel} .rk >> nth={i} >> .rk-note")
    DR = "#dt-risk-body"

    # ===== 偵測頁：有正確答案＋網站 =====
    ctx, pg, errs = D["fresh"](b)
    check("A1 偵測前：結果卡與風險區塊都不顯示", not pg.is_visible("#dt-result") and not pg.is_visible(DR))
    run_detect(pg, [D["WAV"], D["EVENTS"], D["WBCSV"]], D["ks"](gt="hello world", n=11, final="hello wor1d"), D["wb"]("Game"))
    check("A2 偵測完成：風險區塊（兩塊）、模組一、模組二都在同一張偵測結果卡裡，舊的獨立「風險總覽」（#dt-risk）已移除",
          all(pg.is_visible(x) for x in ("#dt-result", DR, "#dt-result .dt-mod.m1", "#dt-result .dt-mod.m2")) and pg.locator(DR + " .rk").count() == 2 and pg.locator("#dt-risk").count() == 0
          and pg.evaluate("document.getElementById('dt-risk-body').closest('#dt-result') !== null"))
    check("A3 風險區塊在模組一、模組二的上方", pg.evaluate("document.getElementById('dt-risk-body').getBoundingClientRect().bottom <= document.querySelector('#dt-result .dt-mod.m1').getBoundingClientRect().top + 1"))
    check("A4 兩塊標題：鍵盤聲學風險、網站辨識風險；沒有舊的「整體風險等級」「鍵盤聲洩漏」「使用行為洩漏」「風險總覽」",
          pg.inner_text(DR + " .rk >> nth=0 >> h3").strip() == "鍵盤聲學風險" and pg.inner_text(DR + " .rk >> nth=1 >> h3").strip() == "網站辨識風險"
          and not any(x in pg.inner_text("#dt-result") for x in ("整體風險等級", "鍵盤聲洩漏", "使用行為洩漏", "風險總覽")))
    check("A5 鍵盤聲學風險：高（11 字錯 1 → 90.9%），皮可 warn；網站（還沒選類別）：無法評估，皮可 report",
          BIG(pg, DR, 0) == "高" and "hi" in CLS(pg, DR, 0) and "warn.png" in PIC(pg, DR, 0) and BIG(pg, DR, 1) == "無法評估" and "report.png" in PIC(pg, DR, 1), (BIG(pg, DR, 0), BIG(pg, DR, 1)))
    check("A6 ★ 兩塊都寫出「示範門檻」", "示範門檻" in NOTE(pg, DR, 0) and "示範門檻" in NOTE(pg, DR, 1))
    check("A7 數字照 risk.js：字元正確率 90.9%", "90.9%" in TXT(pg, DR, 0), TXT(pg, DR, 0))
    check("A8 沒有「未防禦時」那類防禦後才有的字", "未防禦時" not in pg.inner_text(DR) and pg.evaluate("document.querySelectorAll('#dt-result .rk-was').length") == 0)
    check("A9 皮可橫幅沒有搬過來（沒有 .df-banner、沒有「要不要打開」）",
          pg.evaluate("document.querySelectorAll('#panel-detect .df-banner').length") == 0 and "要不要打開" not in pg.inner_text("#panel-detect"))
    check("A11 結果卡按鈕：「去開啟防禦 →」連到 #defense，舊文字不見了",
          pg.inner_text("#dt-result a.btn.primary").strip() == "去開啟防禦 →" and pg.get_attribute("#dt-result a.btn.primary", "href") == "#defense" and "看分析報告與防禦" not in pg.inner_text("#panel-detect"))
    check("A12 偵測頁原本的內容保留：四列、字元正確率、下載 CSV、選填網站、長條",
          all(pg.evaluate(f"!!document.getElementById('{i}')") for i in ("ks-gt-row", "ks-cnn", "ks-fz", "ks-final", "ks-dl-csv", "site-ask", "wb-bars")) and "字元正確率" in pg.inner_text("#ks-meta") and pg.is_visible("#site-ask"))
    pg.click("#site-ask .site-chip[data-site=Game]"); pg.wait_for_timeout(300)
    check("A13 選了實際類別「遊戲」：網站辨識風險跟著更新（中、猜中）", BIG(pg, DR, 1) == "中" and "猜中" in TXT(pg, DR, 1), (BIG(pg, DR, 1), TXT(pg, DR, 1)))
    pg.screenshot(path=f"{OUT}/A-detect-result.png", full_page=True)
    pg.click("#dt-again"); pg.wait_for_timeout(300)
    check("A15 按「重新偵測」：結果卡與風險區塊一起收起（重新整理後的清空見 test_detect_defense_isolation）", not pg.is_visible("#dt-result") and not pg.is_visible(DR))
    check("A16 沒有 JS 錯誤", not errs, errs)
    ctx.close()

    # ===== 偵測頁：沒有正確答案 =====
    ctx, pg, errs = D["fresh"](b)
    run_detect(pg, [D["WAV"]], D["ks"]())
    check("B1 ★ 沒有正確答案：鍵盤風險的說明沒有任何百分比、等級是「無法評估」", "%" not in TXT(pg, DR, 0) and BIG(pg, DR, 0) == "無法評估" and "na" in CLS(pg, DR, 0), TXT(pg, DR, 0))
    check("B2 皮可表情 report（中性）", "report.png" in PIC(pg, DR, 0))
    check("B3 網站那塊顯示「這次沒有系統資源資料」", "這次沒有系統資源資料" in TXT(pg, DR, 1), TXT(pg, DR, 1))
    ctx.close()

    # ===== 偵測頁：只有資源 CSV =====
    ctx, pg, errs = D["fresh"](b)
    run_detect(pg, [D["WBCSV"]], None, D["wb"]("Game"))
    check("C1 只有 CSV：鍵盤聲學風險「這次沒有打字聲資料」、無法評估；網站要選類別才能評估",
          "這次沒有打字聲資料" in TXT(pg, DR, 0) and BIG(pg, DR, 0) == "無法評估" and BIG(pg, DR, 1) == "無法評估" and "選擇實際類別" in TXT(pg, DR, 1), (TXT(pg, DR, 0), TXT(pg, DR, 1)))
    ctx.close()

    # ===== 偵測頁：全部失敗 =====
    ctx, pg, errs = D["fresh"](b)
    run_detect(pg, [D["WAV"]], {"success": False, "error": "無法解碼這個音訊檔"})
    check("D1 兩個模組都沒有成功：風險區塊不顯示", not pg.is_visible(DR))
    ctx.close()

    # ===== 偵測頁：英文 =====
    ctx, pg, errs = D["fresh"](b)
    run_detect(pg, [D["WAV"], D["EVENTS"], D["WBCSV"]], D["ks"](gt="hello world", n=11, final="hello wor1d"), D["wb"]("Game"))
    pg.evaluate("window.SCA_setLang('en')"); pg.wait_for_timeout(800)
    en_t = [pg.inner_text(DR + f" .rk >> nth={i} >> h3").strip() for i in (0, 1)]
    check("E1 英文：兩塊標題 Keyboard acoustics risk／Website recognition risk，按鈕 Turn on defenses →",
          en_t == ["Keyboard acoustics risk", "Website recognition risk"] and pg.inner_text("#dt-result a.btn.primary").strip() == "Turn on defenses →", (en_t, pg.inner_text("#dt-result a.btn.primary")))
    left = [l for l in pg.inner_text(DR).split("\n") if CJK.search(l)]
    check("E2 英文：風險區塊沒有殘留中文", not left, left)
    check("E3 英文：鍵盤聲學風險等級大字是 High", BIG(pg, DR, 0) == "High", BIG(pg, DR, 0))
    pg.evaluate("window.SCA_setLang('zh')"); pg.wait_for_timeout(500)
    check("E4 切回中文：恢復", pg.inner_text(DR + " .rk >> nth=0 >> h3").strip() == "鍵盤聲學風險" and BIG(pg, DR, 0) == "高")
    ctx.close()

    # ===== 偵測頁：手機 =====
    for w in (390, 360):
        ctx, pg, errs = D["fresh"](b, w=w, h=844)
        run_detect(pg, [D["WAV"], D["EVENTS"], D["WBCSV"]], D["ks"](gt="hello world", n=11, final="hello wor1d"), D["wb"]("Game"))
        check(f"F1 手機 {w}px：風險區塊在結果卡裡、兩塊直排（第二塊在第一塊下面）、沒有橫向捲軸",
              pg.is_visible(DR) and pg.evaluate("(()=>{const t=[...document.querySelectorAll('#dt-risk-body .rk')].map(e=>e.getBoundingClientRect());return t.length===2 && t[0].bottom <= t[1].top + 1 && Math.abs(t[0].left - t[1].left) < 2})()")
              and not pg.evaluate("document.documentElement.scrollWidth>document.documentElement.clientWidth+1"))
        if w == 390: pg.locator(DR).screenshot(path=f"{OUT}/F-risk-mobile.png")
        ctx.close()

    # ===== 防禦頁：這次檢測的結果（#52：只顯示這次、沒有比較）=====
    RES1 = F["snap"](F["ks"](errs=1), F["wb"]())
    DR2 = "#df-res"
    ctx, pg, errs = F["open_defense"](b, {"before": RES1, "actualSite": "Chat"})
    check("G1 防禦頁檢測後：模組一、模組二、風險區塊（兩塊）各一份，沒有舊的模組三卡", pg.locator("#df-res .mod.m1").count() == 1 and pg.locator("#df-res .mod.m2").count() == 1 and pg.locator("#df-res .rk-grid").count() == 1 and pg.locator("#df-res .rk").count() == 2 and pg.locator("#df-res .mod.m3").count() == 0)
    check("G2 PDF 下載與檢測鈕都在、PDF 啟用", pg.is_visible("#df-pdf") and not pg.is_disabled("#df-pdf") and not pg.is_disabled("#df-run"))
    check("G3 頁首副標是新的說明", "直接在目前的防禦設定下檢測" in pg.inner_text(".rp-head") and "分析結果在偵測頁" not in pg.inner_text(".rp-head"))
    check("G4 結果區沒有連到偵測頁的按鈕或「在偵測頁」", pg.locator("#df-res a[href='#detect']").count() == 0 and "在偵測頁" not in pg.inner_text("#v-defense"))
    check("G5 兩塊風險都有示範門檻說明、鍵盤字元正確率 97.5%", "示範門檻" in NOTE(pg, DR2, 0) and "示範門檻" in NOTE(pg, DR2, 1) and "97.5%" in TXT(pg, DR2, 0), TXT(pg, DR2, 0))
    ctx.close()

    # ===== 防禦頁：開了防禦、辨識變差 =====
    ctx, pg, errs = F["open_defense"](b, {"after": F["snap"](F["ks"](errs=30), F["wb"]("Game", {"Search": 0.1, "Video": 0.1, "Chat": 0.1, "Game": 0.7}), defense={"A": True, "B": True}), "actualSite": "Chat"})
    t = pg.inner_text("#df-res")
    check("H1 檢測後：模組一、模組二、風險區塊都在，沒有橫幅與比較表", all(pg.evaluate(f"document.querySelectorAll('#df-res {x}').length") >= 1 for x in (".mod.m1", ".mod.m2", ".rk-grid")) and pg.locator("#df-res .df-banner, #df-res table.cmp, #df-res .rk-was").count() == 0)
    check("H2 只有這次的數字（字元正確率 25.0%），沒有「97.5%」", "25.0%" in t and "97.5%" not in t, t)
    check("H3 鍵盤聲學風險「低」、網站（選聊天、模型信心 10.0%）也是「低」，皮可表情 shield", BIG(pg, DR2, 0) == "低" and BIG(pg, DR2, 1) == "低" and "shield.png" in PIC(pg, DR2, 0), (BIG(pg, DR2, 0), BIG(pg, DR2, 1), PIC(pg, DR2, 0)))
    check("H4 標示當時防禦：防禦 A 開・防禦 B 開", "防禦 A 開・防禦 B 開" in pg.inner_text(".df-now .pill"))
    check("H5 沒有 JS 錯誤", not errs, errs)
    ctx.close()

    # ===== 寬度：全站 1280px，頁首／頁尾／內容左緣對齊 =====
    GEO = """() => { const L = (s) => { const e = document.querySelector(s); if (!e) return null; const r = e.getBoundingClientRect(); return [Math.round(r.left * 10) / 10, Math.round(r.width * 10) / 10]; };
      const active = document.querySelector('.panel.active') || document.querySelector('.view');
      const w = active.querySelector('.wrap');
      const cs = getComputedStyle(w), pl = parseFloat(cs.paddingLeft);
      const hdr = document.querySelector('header.top .wrap'), ftr = document.querySelector('footer .wrap');
      const ft = ftr.getBoundingClientRect(), hd = hdr.getBoundingClientRect(), vw = w.getBoundingClientRect();
      const logo = document.querySelector('header.top .brand .logo').getBoundingClientRect();
      const first = active.querySelector('.v2-card, .hero, h1, .about, .plan');
      const fr = first ? first.getBoundingClientRect() : null;
      return { hdrL: hd.left, hdrW: hd.width, ftrL: ft.left, ftrW: ft.width, pageL: vw.left, pageW: vw.width, logoL: logo.left, firstL: fr ? fr.left : null, pl, iw: innerWidth, cw: document.documentElement.clientWidth, over: document.documentElement.scrollWidth > document.documentElement.clientWidth + 1 }; }"""
    PAGES = ["home", "detect", "defense", "enterprise"]
    for w in (1440, 1280, 1024):
        ctx = b.new_context(viewport={"width": w, "height": 900}); pg = ctx.new_page(); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.add_init_script("try{sessionStorage.setItem('sca-tour-done','1');localStorage.setItem('sca-tour-done','1')}catch(e){}")
        pg.goto(BASE + "#home"); pg.wait_for_timeout(600)
        for page in PAGES:
            pg.goto(BASE + "#" + page); pg.wait_for_timeout(700)
            g = pg.evaluate(GEO)
            same = abs(g["hdrW"] - g["pageW"]) < 1 and abs(g["ftrW"] - g["pageW"]) < 1
            fits = abs(g["pageW"] - 1280) < 1 if w >= 1440 else (w - 20 <= g["pageW"] <= w)   # 窄於 1280 時＝視窗寬（扣掉捲軸）
            check(f"W1 {w}px {page}：頁首、頁尾、頁面的容器寬度一致（{g['hdrW']}／{g['ftrW']}／{g['pageW']}），{'上限 1280px' if w >= 1440 else '＝視窗寬'}", same and fits, g)
            check(f"W2 {w}px {page}：頁首標誌、頁尾、頁面第一塊內容的左緣對齊（±1px）",
                  abs(g["logoL"] - (g["pageL"] + g["pl"])) <= 1 and abs(g["ftrL"] - g["pageL"]) <= 1 and (g["firstL"] is None or abs(g["firstL"] - (g["pageL"] + g["pl"])) <= 1.5 or g["firstL"] >= g["pageL"] + g["pl"] - 1), g)
            check(f"W3 {w}px {page}：沒有橫向捲軸", not g["over"])
            if page in ("detect", "defense", "home") and w in (1440, 1280, 1024): pg.screenshot(path=f"{OUT}/W-{page}-{w}.png")
        check(f"W4 {w}px 沒有 JS 錯誤", not errs, errs)
        ctx.close()

    # 長段落：首頁、企業頁、偵測頁的說明文字一行不超過約 40em（頁尾的參考文獻不在這次範圍）
    ctx = b.new_context(viewport={"width": 1440, "height": 900}); pg = ctx.new_page()
    pg.add_init_script("try{sessionStorage.setItem('sca-tour-done','1');localStorage.setItem('sca-tour-done','1')}catch(e){}")
    LONG = """() => [...document.querySelectorAll('.panel.active .view p:not(.about-lead), .panel.active .view summary')].filter(e => e.offsetParent !== null && e.textContent.trim().length >= 40).map(e => {
      const cs = getComputedStyle(e), fs = parseFloat(cs.fontSize), rg = document.createRange(); rg.selectNodeContents(e); let mw = 0; for (const q of rg.getClientRects()) mw = Math.max(mw, q.width);
      return { txt: e.textContent.trim().slice(0, 20), em: mw / fs }; })"""
    for page in ("home", "enterprise", "detect"):
        pg.goto(BASE + "#" + page); pg.wait_for_timeout(700)
        if page == "enterprise": pg.click("#ent-toggle"); pg.wait_for_timeout(200)
        for q in pg.locator(".panel.active .faq summary").all()[:4]:
            q.click()
        pg.wait_for_timeout(200)
        rows = pg.evaluate(LONG); bad = [r for r in rows if r["em"] > 41]
        check(f"L1 1440px {page}：長段落一行都不超過約 40em（共 {len(rows)} 段）", not bad, bad)
    ctx.close()

    # 手機：寬度規則不影響（390／360 都沒有橫向捲軸，容器是滿版減去 20px 內距）
    for w in (390, 360):
        ctx = b.new_context(viewport={"width": w, "height": 844}); pg = ctx.new_page()
        pg.add_init_script("try{sessionStorage.setItem('sca-tour-done','1');localStorage.setItem('sca-tour-done','1')}catch(e){}")
        ok = True
        for page in PAGES:
            pg.goto(BASE + "#" + page); pg.wait_for_timeout(500)
            g = pg.evaluate(GEO)
            this = not g["over"] and w - 20 <= g["pageW"] <= w and abs(g["pl"] - 20) < 0.5
            if not this: print("   M1 detail", page, g)
            ok = ok and this
        check(f"M1 手機 {w}px：五個頁面容器＝視窗寬、內距 20px、沒有橫向捲軸", ok)
        ctx.close()
    b.close()

print(f"\n{sum(results)} passed, {len(results)-sum(results)} failed")
sys.exit(0 if all(results) else 1)
