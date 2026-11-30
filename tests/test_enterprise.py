"""商業方案頁（#enterprise，#73 改版）：只檢查結構與關鍵字，不把整段文案寫死。
標題「商業方案」、三個客群區塊、四種收費方式、#biz-* 錨點與角色導覽、聯絡表單（示範版不送出資料）、
IT 管理後台儀表板（#85）：展開收合與捲動／焦點、各區塊、篩選、遠端開啟、政策控制、狀態訊息、示範標示、斷點、減少動態效果、英文版、手機；
常見問題、英文版沒有殘留中文、手機沒有橫向捲軸。"""
import re, sys
from lib import *
BASE = base()
results = []
def check(name, cond, extra=""):
    results.append(bool(cond)); print(("PASS " if cond else "FAIL ") + name + (("  -> " + str(extra)[:600]) if (extra and not cond) else ""))
HSCROLL = "document.documentElement.scrollWidth > document.documentElement.clientWidth + 1"
CJK = re.compile(r"[一-鿿]")
SECTIONS = ["biz-for-hw", "biz-for-me", "biz-for-biz"]

KPI_COV = "document.getElementById('ent-k-cov').textContent.replace(/\\s+/g,'')"
def cols(pg, sel):
    return pg.evaluate("s => getComputedStyle(document.querySelector(s)).gridTemplateColumns.split(' ').length", sel)
def ent_state(pg):
    return pg.evaluate("""() => ({
        cov: document.getElementById('ent-k-cov').textContent.replace(/\\s+/g,''),
        no: document.getElementById('ent-k-no').textContent.replace(/\\s+/g,''),
        nosub: document.getElementById('ent-k-nosub').textContent.trim(),
        bar: document.getElementById('ent-k-covbar').style.width,
        rows: document.querySelectorAll('#ent-dev-body tr').length,
        fix: document.querySelectorAll('#ent-dev-body [data-fix]').length,
        count: document.getElementById('ent-dev-count').textContent.trim(),
        status: document.getElementById('ent-status').textContent.trim() })""")
def storage(pg):
    return pg.evaluate("JSON.stringify([Object.entries(localStorage).sort(), Object.entries(sessionStorage).sort()])")

def open_biz(b, w=1280, h=900, lang="zh", reduce=True):
    ctx = b.new_context(viewport={"width": w, "height": h}, reduced_motion="reduce" if reduce else "no-preference")
    ctx.add_init_script("try{localStorage.setItem('sca-lang','%s')}catch(e){}" % lang)
    pg = ctx.new_page(); pg.errs = []; pg.posts = []
    pg.on("pageerror", lambda e: pg.errs.append(str(e)))
    pg.on("request", lambda r: pg.posts.append(r.url) if r.method == "POST" else None)
    pg.goto(BASE + "#enterprise"); pg.wait_for_selector("#v-enterprise .biz-hero", state="visible"); pg.wait_for_timeout(700)
    return ctx, pg

with sync_playwright() as p:
    b = launch(p)

    # ===== A. 中文版（1280×900）=====
    ctx, pg = open_biz(b)
    nav = [a.strip() for a in pg.locator("nav.main a").all_inner_texts()]
    check("A1 選單叫「商業方案」（舊名「企業方案」不在選單上）", "商業方案" in nav and "企業方案" not in nav, nav)
    check("A2 頁首標籤是「商業方案」，有一個 h1", pg.inner_text(".biz-kicker").strip() == "商業方案" and pg.locator("#v-enterprise h1").count() == 1)
    pos = pg.evaluate("ids => ids.map(i => { const e = document.getElementById(i); return e ? e.getBoundingClientRect().top + scrollY : null })", SECTIONS)
    check("A3 三個客群區塊（硬體廠商、個人使用者、企業）都存在，由上到下依序出現，各有標題",
          all(x is not None for x in pos) and pos == sorted(pos) and all(pg.locator(f"#{i} h2").count() >= 1 for i in SECTIONS), pos)
    check("A4 方案區 #biz-plans 有三張方案卡（每個客群一張）", pg.locator("#biz-plans h3").count() == 3, pg.locator("#biz-plans h3").all_inner_texts())
    plans = pg.inner_text("#biz-plans")
    kinds = ["專案報價買斷", "月訂閱", "年訂閱", "依需求報價"]
    check("A5 四種收費方式都寫出來：專案報價買斷、月訂閱、年訂閱、依需求報價", all(k in plans for k in kinds), [k for k in kinds if k not in plans])
    check("A5b 每張方案卡都有「收費」標示（共 3 個）", plans.count("收費") == 3, plans.count("收費"))
    tabs = pg.evaluate("[...document.querySelectorAll('.biz-nav-track a')].map(a => [a.textContent.trim(), a.getAttribute('href')])")
    check("A6 角色導覽共 4 個連結：硬體廠商→#biz-for-hw、個人使用者→#biz-for-me、企業→#biz-for-biz、聯絡我們→#biz-contact",
          tabs == [["硬體廠商", "#biz-for-hw"], ["個人使用者", "#biz-for-me"], ["企業", "#biz-for-biz"], ["聯絡我們", "#biz-contact"]], tabs)
    dead = pg.evaluate("[...document.querySelectorAll('#v-enterprise a[href^=\"#biz-\"]')].filter(a => !document.getElementById(a.hash.slice(1))).map(a => a.getAttribute('href'))")
    check("A6b 頁面上所有 #biz-* 連結都找得到目標", not dead, dead)
    check("A7 全頁定義的 #biz-* 錨點齊全：biz-plans、三個客群、biz-contact", all(pg.evaluate(f"!!document.getElementById('{i}')") for i in ["biz-plans", *SECTIONS, "biz-contact"]))

    pg.click(".biz-nav-track a[href='#biz-for-me']"); pg.wait_for_timeout(500)
    top = pg.evaluate("document.getElementById('biz-for-me').getBoundingClientRect().top")
    check("A8 點「個人使用者」：網址變 #biz-for-me、捲到那一區（在視窗上緣附近）、導覽標示目前位置",
          pg.evaluate("location.hash") == "#biz-for-me" and -5 <= top <= 300 and pg.get_attribute(".biz-nav-track a[href='#biz-for-me']", "aria-current") == "location", (pg.evaluate("location.hash"), top))
    pg.click("#biz-plans a[data-biz-role='hw']"); pg.wait_for_timeout(500)
    check("A9 方案卡的「預約檢測」按鈕：捲到聯絡表單、表單身分自動選「硬體廠商」、需求下拉選「硬體上市前檢測」",
          pg.evaluate("document.querySelector('input[name=role]:checked').value") == "hw" and pg.evaluate("document.getElementById('f-need').value") == "hw" and pg.evaluate("location.hash") == "#biz-contact")

    # 聯絡表單
    pg.click("input[name=role][value=me]", force=True); pg.wait_for_timeout(100)
    check("A10 身分選「個人使用者」：單位名稱變選填、預計電腦數隱藏", pg.is_visible("#biz-org-optional") and not pg.is_visible("#biz-computer-count"))
    pg.click("input[name=role][value=biz]", force=True); pg.wait_for_timeout(100)
    check("A11 身分選「企業」：單位名稱必填、預計電腦數出現（三個級距）", not pg.is_visible("#biz-org-optional") and pg.is_visible("#biz-computer-count") and pg.locator("#f-n option").count() == 3)
    pg.click("#contact-form button[type=submit]"); pg.wait_for_timeout(150)
    bad = pg.inner_text("#f-msg")
    pg.fill("#f-co", "測試單位"); pg.fill("#f-p", "測試員"); pg.fill("#f-m", "x@example.com"); pg.click("#contact-form button[type=submit]"); pg.wait_for_timeout(150)
    ok = pg.inner_text("#f-msg")
    check("A12 表單：空白送出提示要填寫；填好送出顯示「示範版不會真的寄出」，頁面不跳轉、沒有送出任何 POST 請求",
          "請填寫" in bad and "示範版" in ok and "請填寫" not in ok and pg.evaluate("location.hash") == "#biz-contact" and not pg.posts, (bad, ok, pg.posts))
    pg.fill("#f-m", "壞掉的信箱"); pg.click("#contact-form button[type=submit]"); pg.wait_for_timeout(150)
    check("A13 Email 格式不對時不會顯示已送出", "請填寫" in pg.inner_text("#f-msg") and "已送出" not in pg.inner_text("#f-msg"), pg.inner_text("#f-msg"))

    # IT 管理後台構想
    pg.click("#ent-toggle"); pg.wait_for_timeout(500)
    check("A14 展開後台構想：後台出現、按鈕 aria-expanded=true 且文字變成「收合」", pg.is_visible("#ent-console") and pg.get_attribute("#ent-toggle", "aria-expanded") == "true" and "收合" in pg.inner_text("#ent-toggle"))
    top = pg.evaluate("document.getElementById('ent-console').getBoundingClientRect().top")
    check("A14b 展開鈕在右欄、後台在兩欄下方：按下後畫面捲到後台開頭（後台上緣在視窗上緣附近）", -5 <= top <= 300, top)
    check("A14c 展開後焦點移到後台標題（#ent-title），讀屏從標題開始念", pg.evaluate("document.activeElement && document.activeElement.id") == "ent-title", pg.evaluate("document.activeElement && (document.activeElement.id || document.activeElement.tagName)"))
    geo = pg.evaluate("""() => { const r = s => document.querySelector(s).getBoundingClientRect(), c = r('#ent-console'), sec = r('#biz-for-biz'), t = r('#ent-toggle'), main = r('.biz-company-main');
        return { cw: Math.round(c.width), sw: Math.round(sec.width), cl: Math.round(c.left), sl: Math.round(sec.left), below: c.top >= main.bottom - 1, tg: t.bottom <= c.top } }""")
    check("A14d 後台用滿整個區塊寬度（和「給企業」區塊同寬、同左緣），位在展開鈕與導入流程下方", abs(geo["cw"] - geo["sw"]) <= 1 and abs(geo["cl"] - geo["sl"]) <= 1 and geo["below"] and geo["tg"], geo)
    check("A14e 後台在「給企業」區塊內，常見問題在後台下方", pg.evaluate("(() => { const c = document.getElementById('ent-console'), f = document.querySelector('#biz-for-biz .biz-faq'); return !!c.closest('#biz-for-biz') && !!f && c.getBoundingClientRect().bottom <= f.getBoundingClientRect().top })()"))

    # 頂列
    check("A20 頂列：標題「SCA-Defense 企業管理後台」＋「示範」標籤（.tag）、副標、匯出與收合按鈕",
          pg.inner_text("#ent-title").startswith("SCA-Defense 企業管理後台") and pg.locator("#ent-title .tag").inner_text().strip() == "示範"
          and "防護狀態" in pg.inner_text(".ent-brand p") and pg.is_visible("#ent-export") and pg.is_visible("#ent-close") and pg.locator("#ent-close").evaluate("e => !!e.closest('.ent-bar')"))
    check("A21 後台沒有第二個 h1；示範提示（.notice）與狀態訊息（role=status、aria-live=polite）存在",
          pg.locator("#v-enterprise h1").count() == 1 and "示範資料" in pg.inner_text("#ent-console .notice")
          and pg.get_attribute("#ent-status", "role") == "status" and pg.get_attribute("#ent-status", "aria-live") == "polite")
    gap = pg.evaluate("document.querySelector('.ent-kpis').getBoundingClientRect().top - document.querySelector('#ent-console .notice').getBoundingClientRect().bottom")
    check("A21b 狀態訊息不佔版面：示範提示與數字卡之間只有一般間距（≤ 24px），提示框是 sticky 浮動的", gap <= 24 and pg.evaluate("getComputedStyle(document.querySelector('.ent-toast-dock')).position") == "sticky" and pg.evaluate("getComputedStyle(document.getElementById('ent-status')).position") == "absolute", gap)
    check("A22 各區塊都在：4 個數字卡、裝置表（8 台）、部門篩選 4 顆、3 則告警、3 列訓練、防禦政策（下拉、滑桿、三段按鈕、開關、套用鈕）",
          pg.locator(".ent-kpi").count() == 4 and pg.locator("#ent-dev-body tr").count() == 8 and pg.locator(".ent-seg button").count() == 4
          and pg.locator(".ent-alerts li").count() == 3 and pg.locator(".ent-tr-row").count() == 3
          and pg.locator("#ent-p-when option").count() == 3 and pg.locator("#ent-p-vol").count() == 1 and pg.locator(".ent-lvl button").count() == 3
          and pg.locator("#ent-p-lock[role=switch]").count() == 1 and pg.is_visible("#ent-apply") and pg.is_visible("#ent-remind"))
    check("A23 舊的深色後台樣式與共用元件已移除：沒有 .biz-console、後台裡沒有用共用的 .kpi、table.dev、.tablebox",
          pg.locator(".biz-console, .biz-console-chart, #ent-console .kpi, #ent-console table.dev, #ent-console .tablebox").count() == 0)
    st = ent_state(pg)
    check("A24 初始數字：完整防護 3 / 8 台（進度條 37.5%）、未防護 2 台、另有 2 台部分防護、裝置數 8 台、7 台在線・1 台離線、4 台有「遠端開啟」鈕",
          st["cov"] == "3/8台" and st["no"] == "2台" and st["nosub"] == "另有 2 台部分防護" and st["bar"] == "37.5%" and st["count"] == "8 台"
          and pg.inner_text("#ent-online") == "7 台在線・1 台離線" and st["fix"] == 4 and st["status"] == ""
          and pg.locator("#ent-dev-body [data-fix]").first.inner_text().strip() == "遠端開啟", st)
    check("A25 離線的裝置（SA-NB-007）顯示灰色「離線」標籤、沒有「遠端開啟」鈕；其他標籤沿用 .st ok／part／no",
          pg.locator("#ent-dev-body tr:has-text('SA-NB-007') .st.ent-st-idle").inner_text().strip() == "離線" and pg.locator("#ent-dev-body tr:has-text('SA-NB-007') [data-fix]").count() == 0
          and pg.locator("#ent-dev-body .st.ok").count() == 3 and pg.locator("#ent-dev-body .st.part").count() == 2 and pg.locator("#ent-dev-body .st.no").count() == 2)
    check("A26 訓練：目標 80% 的線（.ent-goal）3 條；研發部 72% 為綠色，業務部 41%、行政部 58% 低於目標用黃色（.ent-low）",
          pg.locator(".ent-goal").count() == 3 and pg.locator(".ent-goal.ent-low").count() == 2 and not pg.locator(".ent-tr-row:has-text('研發部') .ent-low").count())

    before = storage(pg)
    # 部門篩選
    want = {"rd": (3, "3 台"), "sa": (3, "3 台"), "ad": (2, "2 台"), "all": (8, "8 台")}
    ok = True; seen = {}
    for d, (n, label) in want.items():
        pg.click(f".ent-seg button[data-dept={d}]"); pg.wait_for_timeout(80)
        s2 = ent_state(pg); pressed = pg.evaluate("[...document.querySelectorAll('.ent-seg button')].filter(b => b.getAttribute('aria-pressed') === 'true').map(b => b.dataset.dept)")
        seen[d] = (s2["rows"], s2["count"], pressed, s2["cov"])
        ok = ok and s2["rows"] == n and s2["count"] == label and pressed == [d] and s2["cov"] == "3/8台"
    check("A27 部門篩選：研發 3、業務 3、行政 2、全部 8 列；筆數跟著變、只有一顆按下去；數字卡不受篩選影響", ok, seen)

    # 遠端開啟
    pg.click("#ent-dev-body [data-fix='SA-NB-003']"); pg.wait_for_timeout(120)
    st = ent_state(pg)
    check("A28 按「遠端開啟」（SA-NB-003）：狀態訊息變成示範句；完整防護 4 / 8（進度條 50%）、未防護 1 台；該列變「已防護」且按鈕消失",
          st["status"] == "示範：已遠端開啟 SA-NB-003 的防禦 A、B。" and st["cov"] == "4/8台" and st["no"] == "1台" and st["bar"] == "50%" and st["fix"] == 3
          and pg.locator("#ent-dev-body tr:has-text('SA-NB-003') .st.ok").count() == 1 and pg.locator("#ent-dev-body tr:has-text('SA-NB-003') [data-fix]").count() == 0
          and pg.locator("#ent-dev-body tr:has-text('SA-NB-003')").inner_text().count("剛剛") == 1, st)
    tg = pg.evaluate("""() => { const r = document.getElementById('ent-status').getBoundingClientRect(), c = document.getElementById('ent-console').getBoundingClientRect();
        return { inView: r.top >= 0 && r.bottom <= innerHeight, inside: r.left >= c.left && r.right <= c.right, left: Math.round(r.left - c.left), opacity: getComputedStyle(document.getElementById('ent-status')).opacity } }""")
    check("A28b 提示框浮在後台左下角、在目前的視窗內看得到（不是在後台最底端），且有顯示出來", tg["inView"] and tg["inside"] and tg["left"] < 40 and tg["opacity"] == "1", tg)
    check("A29 遠端開啟後焦點留在該列（按鈕消失不會讓焦點掉到頁首）", pg.evaluate("document.activeElement && document.activeElement.tagName") == "TR" and "SA-NB-003" in pg.evaluate("document.activeElement.innerText"))
    for dev in ("RD-PC-022", "SA-NB-011", "AD-PC-002"):
        pg.click(f"#ent-dev-body [data-fix='{dev}']"); pg.wait_for_timeout(60)
    st = ent_state(pg)
    check("A30 全部開啟後：完整防護 7 / 8、未防護 0 台、「沒有部分防護的裝置」、沒有任何「遠端開啟」鈕（離線的不算在內）",
          st["cov"] == "7/8台" and st["no"] == "0台" and st["nosub"] == "沒有部分防護的裝置" and st["fix"] == 0 and st["bar"] == "87.5%", st)

    # 匯出、提醒
    pg.click("#ent-export"); pg.wait_for_timeout(60); m1 = ent_state(pg)["status"]
    pg.click("#ent-remind"); pg.wait_for_timeout(60); m2 = ent_state(pg)["status"]
    check("A31 「匯出月報 PDF」只顯示「示範版不產生月報 PDF。」；「提醒未完成的員工」只顯示示範句", m1 == "示範版不產生月報 PDF。" and m2 == "示範：已寄送提醒給 3 個部門中尚未完成的員工。", (m1, m2))

    pg.click("#ent-export"); pg.wait_for_timeout(2300)
    mid = pg.evaluate("[getComputedStyle(document.getElementById('ent-status')).opacity, document.getElementById('ent-status').textContent]")
    pg.wait_for_timeout(1300)
    late = pg.evaluate("[getComputedStyle(document.getElementById('ent-status')).opacity, document.getElementById('ent-status').textContent]")
    check("A31b 提示約 3 秒後消失：2.3 秒時還在、3.6 秒時已隱藏且文字清空（減少動態效果時直接消失，不淡出）", mid == ["1", "示範版不產生月報 PDF。"] and late == ["0", ""], (mid, late))

    # 政策
    pg.evaluate("(() => { const v = document.getElementById('ent-p-vol'); v.value = 70; v.dispatchEvent(new Event('input', {bubbles: true})) })()")
    vol = pg.evaluate("[document.getElementById('ent-p-volv').textContent, document.getElementById('ent-p-vol').style.getPropertyValue('--ent-v')]")
    check("A32 誘餌聲音量滑桿：拉到 70 → 顯示「70%」、填色寬度跟著變（66.67%）", vol[0] == "70%" and vol[1].startswith("66.6"), vol)
    pg.click(".ent-lvl button:has-text('高')")
    lv = pg.evaluate("[...document.querySelectorAll('.ent-lvl button')].map(b => b.getAttribute('aria-pressed'))")
    check("A33 資源掩護強度三段按鈕：按「高」→ 只有「高」被按下（低、中、高 = false、false、true）", lv == ["false", "false", "true"], lv)
    sw0 = pg.get_attribute("#ent-p-lock", "aria-checked"); pg.click("#ent-p-lock"); sw1 = pg.get_attribute("#ent-p-lock", "aria-checked"); pg.click("#ent-p-lock"); sw2 = pg.get_attribute("#ent-p-lock", "aria-checked")
    check("A34 「禁止員工自行關閉」開關（沿用 .switch）：預設開，按一下關、再按一下開", (sw0, sw1, sw2) == ("true", "false", "true") and pg.locator("#ent-p-lock.switch").count() == 1, (sw0, sw1, sw2))
    pg.click("#ent-apply"); pg.wait_for_timeout(60)
    check("A35 「套用到所有在線裝置」：狀態訊息寫出 7 台在線、離線 1 台下次連線時套用", ent_state(pg)["status"] == "示範：政策已套用到 7 台在線裝置（離線的 1 台會在下次連線時套用）。", ent_state(pg)["status"])
    check("A36 示範資料不留痕：整個操作過程沒有任何 POST、也沒有寫入 localStorage／sessionStorage", not pg.posts and storage(pg) == before, (pg.posts, before, storage(pg)))
    check("A37 減少動態效果時：被標示的列沒有動畫、進度條與提示框沒有過渡", pg.evaluate("(() => { const td = document.querySelector('#ent-dev-body tr td'); return getComputedStyle(td).animationName === 'none' && getComputedStyle(document.getElementById('ent-k-covbar')).transitionDuration === '0s' && getComputedStyle(document.getElementById('ent-status')).transitionDuration === '0s' })()"))
    pg.click("#ent-close"); pg.wait_for_timeout(400)
    check("A15 關閉後台：收起、按鈕文字回到「展開」", not pg.is_visible("#ent-console") and pg.get_attribute("#ent-toggle", "aria-expanded") == "false" and "展開" in pg.inner_text("#ent-toggle"))
    check("A15b 關閉後焦點回到展開鈕，展開鈕在視窗內看得到", pg.evaluate("document.activeElement && document.activeElement.id") == "ent-toggle" and pg.evaluate("(() => { const r = document.getElementById('ent-toggle').getBoundingClientRect(); return r.top >= 0 && r.bottom <= innerHeight })()"))

    # 常見問題
    qs = pg.locator("#v-enterprise summary")
    check("A16 導入前常見問題至少 4 題", qs.count() >= 4, qs.count())
    qs.first.click(); pg.wait_for_timeout(200)
    check("A17 點開第一題：看得到答案（有字、不是空的）", len(pg.evaluate("document.querySelector('#v-enterprise details[open]').innerText").strip()) > len(qs.first.inner_text().strip()) + 10)
    check("A18 整頁沒有橫向捲軸、沒有 JS 錯誤", not pg.evaluate(HSCROLL) and not pg.errs, pg.errs)
    pg.screenshot(path=f"{OUT}/biz-zh-1280.png", full_page=True) if False else None
    ctx.close()

    # 直接用網址進到錨點：捲到該區
    ctx = b.new_context(viewport={"width": 1280, "height": 900}, reduced_motion="reduce"); pg = ctx.new_page(); pg.errs = []; pg.on("pageerror", lambda e: pg.errs.append(str(e)))
    pg.goto(BASE + "#biz-for-biz"); pg.wait_for_timeout(1200)
    check("A19 直接開 #biz-for-biz 網址：停在商業方案頁並捲到「給企業」區塊", pg.is_visible("#v-enterprise") and -5 <= pg.evaluate("document.getElementById('biz-for-biz').getBoundingClientRect().top") <= 300, pg.evaluate("document.getElementById('biz-for-biz').getBoundingClientRect().top"))
    ctx.close()

    # 直接用網址開 #ent-console：自動展開並捲到後台
    ctx = b.new_context(viewport={"width": 1280, "height": 900}, reduced_motion="reduce"); pg = ctx.new_page()
    pg.goto(BASE + "#ent-console"); pg.wait_for_timeout(1200)
    check("A19b 直接開 #ent-console 網址：後台自動展開、展開鈕狀態同步、捲到後台開頭", pg.is_visible("#ent-console") and pg.get_attribute("#ent-toggle", "aria-expanded") == "true"
          and -5 <= pg.evaluate("document.getElementById('ent-console').getBoundingClientRect().top") <= 300)
    ctx.close()

    # 一般動態設定：平滑捲動後仍停在後台開頭；遠端開啟時有閃一下
    ctx, pg = open_biz(b, reduce=False)
    pg.click("#ent-toggle"); pg.wait_for_timeout(1800)
    top = pg.evaluate("document.getElementById('ent-console').getBoundingClientRect().top")
    check("A19c 一般動態設定（平滑捲動）：按展開後最後停在後台開頭，焦點在標題", -5 <= top <= 300 and pg.evaluate("document.activeElement.id") == "ent-title", top)
    pg.click("#ent-dev-body [data-fix='AD-PC-002']"); pg.wait_for_timeout(100)
    check("A19d 一般動態設定：遠端開啟的那一列有閃一下的動畫", pg.evaluate("getComputedStyle(document.querySelector('#ent-dev-body tr.ent-flash td')).animationName") == "ent-flash")
    pg.wait_for_timeout(400)
    fade_in = pg.evaluate("[getComputedStyle(document.getElementById('ent-status')).transitionDuration, getComputedStyle(document.getElementById('ent-status')).opacity]")
    pg.wait_for_timeout(3400)
    fade_out = pg.evaluate("[getComputedStyle(document.getElementById('ent-status')).opacity, document.getElementById('ent-status').textContent]")
    check("A19e 一般動態設定：提示框有淡入（過渡時間 > 0、淡入後不透明），約 3 秒後淡出並清空文字", fade_in[0] != "0s" and fade_in[1] == "1" and fade_out == ["0", ""], (fade_in, fade_out))
    ctx.close()

    # 斷點：1100 以下告警與訓練移到表格下方；880 以下數字卡兩欄；640 以下全部單欄
    bp = {}
    for w in (1280, 1100, 900, 880, 640):
        ctx, pg = open_biz(b, w=w, h=900); pg.click("#ent-toggle"); pg.wait_for_timeout(300)
        bp[w] = (cols(pg, ".ent-grid"), cols(pg, ".ent-kpis"), cols(pg, ".ent-pol"),
                 pg.evaluate("document.querySelector('.ent-side').getBoundingClientRect().top >= document.querySelector('.ent-grid > .ent-card').getBoundingClientRect().bottom - 1"))
        ctx.close()
    check("A38 斷點（欄數：裝置區／數字卡／政策；右欄是否在表格下方）：1280=2/4/4/否、1100=1/4/2/是、900=1/4/2/是、880=1/2/2/是、640=1/1/1/是",
          bp == {1280: (2, 4, 4, False), 1100: (1, 4, 2, True), 900: (1, 4, 2, True), 880: (1, 2, 2, True), 640: (1, 1, 1, True)}, bp)

    # 樣式規則：新樣式只用 .v2 變數（沒有寫死色碼、沒有寫死 font-size）
    import urllib.request, re as _re
    css = urllib.request.urlopen(BASE + "static/css/pages.css").read().decode("utf-8")
    i0 = css.index("IT 管理後台（構想畫面，#85）"); i1 = css.index(".v2 .biz-contact {", i0)
    ent_css = _re.sub(r"url\([^)]*\)", "url()", css[i0:i1])
    check("A39 後台樣式（pages.css 的 ent- 區段）沒有寫死色碼；font-size 只用變數或 clamp()", not _re.findall(r"#[0-9a-fA-F]{3,8}\b", ent_css) and not _re.findall(r"font-size:\s*\d+px", ent_css),
          (_re.findall(r"#[0-9a-fA-F]{3,8}\b", ent_css), _re.findall(r"font-size:\s*\d+px", ent_css)))
    check("A40 後台樣式的類別都用 ent- 前綴（不新增、不改共用的 .kpi、table.dev、.tablebox）", not _re.findall(r"\.v2 (?:\.kpi|table\.dev|\.tablebox)\b", ent_css))

    # ===== B. 英文版 =====
    ctx, pg = open_biz(b, lang="en")
    left = [l for l in pg.inner_text("#v-enterprise").split("\n") if CJK.search(l)]
    check("B1 英文版：商業方案頁沒有殘留中文", not left, left[:8])
    check("B2 英文版：選單沒有中文", not [t for t in pg.locator("nav.main a").all_inner_texts() if CJK.search(t)], pg.locator("nav.main a").all_inner_texts())
    en_plans = pg.inner_text("#biz-plans")
    check("B3 英文版：四種收費方式也有英文（沒有直接留空）", len(en_plans.strip()) > 100 and not CJK.search(en_plans))
    check("B4 英文版沒有 JS 錯誤", not pg.errs, pg.errs)
    pg.click("#ent-toggle"); pg.wait_for_timeout(500)
    def ent_cjk(pg):
        lines = [l for l in pg.inner_text("#ent-console").split("\n") if CJK.search(l)]
        attrs = pg.evaluate("[...document.querySelectorAll('#ent-console [aria-label],#ent-console [title],#ent-console [placeholder]')].flatMap(e => ['aria-label','title','placeholder'].map(a => e.getAttribute(a))).filter(Boolean)")
        opts = pg.evaluate("[...document.querySelectorAll('#ent-console option')].map(o => o.textContent)")
        return lines + [a for a in attrs if CJK.search(a)] + [o for o in opts if CJK.search(o)]
    check("B5 英文版後台（展開後）：文字、aria-label、下拉選項都沒有殘留中文", not ent_cjk(pg), ent_cjk(pg))
    en = ent_state(pg)
    check("B6 英文版數字句：3 / 8 devices、2 devices、2 more devices partly protected、8 devices、7 online · 1 offline",
          en["cov"] == "3/8devices" and en["no"] == "2devices" and en["nosub"] == "2 more devices partly protected" and en["count"] == "8 devices" and pg.inner_text("#ent-online") == "7 online · 1 offline", (en, pg.inner_text("#ent-online")))
    fixbtn = pg.locator("#ent-dev-body [data-fix]").first.inner_text().strip()
    check("B6b 英文版「遠端開啟」按鈕翻成 Enable remotely", fixbtn == "Enable remotely", fixbtn)
    pg.click(".ent-seg button[data-dept=sa]"); pg.click("#ent-dev-body [data-fix='SA-NB-003']"); pg.wait_for_timeout(150)
    st1 = ent_state(pg)["status"]
    pg.click("#ent-export"); st2 = ent_state(pg)["status"]
    pg.click("#ent-remind"); st3 = ent_state(pg)["status"]
    pg.click("#ent-apply"); st4 = ent_state(pg)["status"]
    check("B7 英文版互動後動態產生的文字：篩選、遠端開啟、四則狀態訊息、更新後的數字都是英文，沒有殘留中文",
          st1 == "Demo: Defense A and B turned on remotely for SA-NB-003." and st2 == "The demo does not generate a monthly report PDF." and st3.startswith("Demo: reminders sent")
          and st4 == "Demo: policy applied to 7 online devices (the 1 offline will get it the next time they connect)." and ent_state(pg)["cov"] == "4/8devices" and not ent_cjk(pg), (st1, st2, st3, st4, ent_cjk(pg)))
    check("B8 英文版互動沒有 JS 錯誤", not pg.errs, pg.errs)
    pg.goto(BASE + "#home"); pg.wait_for_timeout(900)
    heads = pg.evaluate("[...document.querySelectorAll('#v-home thead th, .panel.active thead th')].map(t => t.textContent.trim())")
    check("B9 首頁對照表的欄位標題仍是 No defense／With defense（後台的翻譯沒有影響它）", "With defense" in heads and "No defense" in heads, heads)
    ctx.close()

    # ===== C. 手機 =====
    for w, h in ((390, 844), (360, 780)):
        ctx, pg = open_biz(b, w=w, h=h)
        check(f"C1 {w}px：整頁沒有橫向捲軸，三個客群區塊直排", not pg.evaluate(HSCROLL) and pg.evaluate("ids => { const t = ids.map(i => document.getElementById(i).getBoundingClientRect()); return t[0].top < t[1].top && t[1].top < t[2].top }", SECTIONS))
        sc = pg.evaluate("(() => { const t = document.querySelector('.biz-nav-track'); return {scroll: t.scrollWidth, client: t.clientWidth, ox: getComputedStyle(t).overflowX} })()")
        check(f"C2 {w}px：角色導覽列可以左右滑（在自己的容器內捲動，不讓整頁變寬）", sc["scroll"] >= sc["client"] and sc["ox"] in ("auto", "scroll"), sc)
        pg.click(".biz-nav-track a[href='#biz-contact']"); pg.wait_for_timeout(500)
        check(f"C3 {w}px：點最右邊的「聯絡我們」：導覽列自己捲到看得見，整頁仍沒有橫向捲軸", pg.evaluate("(() => { const a = document.querySelector('.biz-nav-track a[href=\"#biz-contact\"]').getBoundingClientRect(), t = document.querySelector('.biz-nav-track').getBoundingClientRect(); return a.right <= t.right + 2 && a.left >= t.left - 2 })()") and not pg.evaluate(HSCROLL))
        check(f"C4 {w}px：沒有 JS 錯誤", not pg.errs, pg.errs)
        pg.click("#ent-toggle"); pg.wait_for_timeout(400)
        m = pg.evaluate("""() => { const t = document.querySelector('.ent-tablebox'), bar = document.querySelector('.ent-bar-actions').getBoundingClientRect(), c = document.getElementById('ent-console').getBoundingClientRect();
            return { page: document.documentElement.scrollWidth - document.documentElement.clientWidth, ox: getComputedStyle(t).overflowX, scroll: t.scrollWidth, client: t.clientWidth, cw: c.width, bw: bar.width,
                     inside: [...document.querySelectorAll('#ent-console *')].every(e => e.closest('.ent-tablebox') || e.getBoundingClientRect().right <= c.right + 1) } }""")
        check(f"C5 {w}px 展開後台：整頁沒有橫向捲軸；裝置表在自己的容器內左右捲動（容器內寬 > 容器寬）；其餘內容都在後台框裡", m["page"] <= 1 and m["ox"] in ("auto", "scroll") and m["scroll"] > m["client"] and m["inside"], m)
        check(f"C6 {w}px：數字卡、政策區全部單欄，頂列兩顆按鈕各佔一行（都看得到）", cols(pg, ".ent-kpis") == 1 and cols(pg, ".ent-pol") == 1 and cols(pg, ".ent-grid") == 1 and pg.is_visible("#ent-export") and pg.is_visible("#ent-close"))
        pg.click("#ent-dev-body [data-fix='SA-NB-003']"); pg.wait_for_timeout(150)
        check(f"C7 {w}px：在手機上按「遠端開啟」可以用、浮動提示在視窗內看得到、不被皮可聊天圖示擋住、整頁仍沒有橫向捲軸", ent_state(pg)["cov"] == "4/8台" and pg.evaluate("(() => { const r = document.getElementById('ent-status').getBoundingClientRect(); return getComputedStyle(document.getElementById('ent-status')).opacity === '1' && r.top >= 0 && r.bottom <= innerHeight && r.left >= 0 && r.right <= innerWidth && (() => { const k = document.getElementById('pico-launch').getBoundingClientRect(); return r.right <= k.left + 1 || r.top >= k.bottom || r.bottom <= k.top })() })()") and not pg.evaluate(HSCROLL))
        pg.click("#ent-close"); pg.wait_for_timeout(300)
        check(f"C8 {w}px：收合後後台隱藏、展開鈕仍可見", not pg.is_visible("#ent-console") and pg.is_visible("#ent-toggle"))
        ctx.close()
    b.close()

print(f"\n{sum(results)} passed, {len(results) - sum(results)} failed"); sys.exit(0 if all(results) else 1)
