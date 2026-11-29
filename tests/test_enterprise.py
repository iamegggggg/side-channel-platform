"""商業方案頁（#enterprise，#73 改版）：只檢查結構與關鍵字，不把整段文案寫死。
標題「商業方案」、三個客群區塊、四種收費方式、#biz-* 錨點與角色導覽、聯絡表單（示範版不送出資料）、
IT 後台構想展開收合、常見問題、英文版沒有殘留中文、手機沒有橫向捲軸。"""
import re, sys
from lib import *
BASE = base()
results = []
def check(name, cond, extra=""):
    results.append(bool(cond)); print(("PASS " if cond else "FAIL ") + name + (("  -> " + str(extra)[:600]) if (extra and not cond) else ""))
HSCROLL = "document.documentElement.scrollWidth > document.documentElement.clientWidth + 1"
CJK = re.compile(r"[一-鿿]")
SECTIONS = ["biz-for-hw", "biz-for-me", "biz-for-biz"]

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
    pg.click("#ent-close"); pg.wait_for_timeout(400)
    check("A15 關閉後台：收起、按鈕文字回到「展開」", not pg.is_visible("#ent-console") and pg.get_attribute("#ent-toggle", "aria-expanded") == "false" and "展開" in pg.inner_text("#ent-toggle"))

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

    # ===== B. 英文版 =====
    ctx, pg = open_biz(b, lang="en")
    left = [l for l in pg.inner_text("#v-enterprise").split("\n") if CJK.search(l)]
    check("B1 英文版：商業方案頁沒有殘留中文", not left, left[:8])
    check("B2 英文版：選單沒有中文", not [t for t in pg.locator("nav.main a").all_inner_texts() if CJK.search(t)], pg.locator("nav.main a").all_inner_texts())
    en_plans = pg.inner_text("#biz-plans")
    check("B3 英文版：四種收費方式也有英文（沒有直接留空）", len(en_plans.strip()) > 100 and not CJK.search(en_plans))
    check("B4 英文版沒有 JS 錯誤", not pg.errs, pg.errs)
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
        ctx.close()
    b.close()

print(f"\n{sum(results)} passed, {len(results) - sum(results)} failed"); sys.exit(0 if all(results) else 1)
