"""首頁按鈕與文字（中文）、SCA-Defense 名稱保留、英文版首頁沒有殘留中文、英文字典鍵、皮可常見問題英文。"""
import json, os, re, sys
from lib import *
BASE = base()
OUT = out_dir("home_text")
results = []
def check(name, cond, extra=""):
    results.append(bool(cond)); print(("PASS " if cond else "FAIL ") + name + (("  → " + str(extra)) if (extra and not cond) else ""))

BTN = ".hero a[href='#game'], a.btn.primary.lg[href='#game']"
GEO = """() => { const a = document.querySelector("a.btn.primary.lg[href='#game']"), b = document.querySelector("a.btn.lg[href='#detect']");
  const ra = a.getBoundingClientRect(), rb = b.getBoundingClientRect(), cs = getComputedStyle(a);
  const rng = document.createRange(); rng.selectNodeContents(a); const rt = rng.getBoundingClientRect();
  const card = a.closest('.v2-card, .hero, section, .view').getBoundingClientRect();
  const lh = parseFloat(cs.lineHeight) || parseFloat(cs.fontSize) * 1.2;
  return { a: [ra.x, ra.y, ra.width, ra.height], b: [rb.x, rb.y, rb.width, rb.height], text: [rt.x, rt.y, rt.width, rt.height],
           lines: Math.round(rt.height / lh), padT: rt.y - ra.y, padB: ra.bottom - rt.bottom, sw: a.scrollWidth, cw: a.clientWidth,
           docOver: document.documentElement.scrollWidth > document.documentElement.clientWidth + 1, vw: innerWidth, aRight: ra.right, bRight: rb.right }; }"""

def open_home(b, w, h=844):
    ctx = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=2)
    pg = ctx.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.add_init_script("try{sessionStorage.setItem('sca-tour-done','1');localStorage.setItem('sca-tour-done','1')}catch(e){}")
    pg.goto(BASE + "#home"); pg.wait_for_selector("a.btn.primary.lg[href='#game']"); pg.wait_for_timeout(900)
    return ctx, pg, errs

def overlap(g):
    a, b = g["a"], g["b"]
    return not (a[0] + a[2] <= b[0] + 0.5 or b[0] + b[2] <= a[0] + 0.5 or a[1] + a[3] <= b[1] + 0.5 or b[1] + b[3] <= a[1] + 0.5)

with sync_playwright() as p:
    b = launch(p)

    # ===== 文字（中文）=====
    ctx, pg, errs = open_home(b, 1280, 900)
    btn = pg.inner_text("a.btn.primary.lg[href='#game']").strip()
    check("W1 首頁按鈕（中文）：你對旁通道攻擊有多了解？", btn == "你對旁通道攻擊有多了解？", btn)
    check("W2 首頁新聞標題（中文）：旁通道攻擊真實新聞", pg.locator("#nd").count() == 1 and any(h.strip() == "旁通道攻擊真實新聞" for h in pg.eval_on_selector_all("#v-home h2", "els => els.map(e => e.textContent)")))
    body = pg.inner_text("body")
    stray = re.findall(r"[^\n]{0,12}(?<![A-Za-z_\-])A?SCA(?![A-Za-z_\-]|\s*(?:Monitor|MONITOR))[^\n]{0,12}", body)
    check("W3 畫面（中文）沒有指「攻擊」的 SCA／ASCA（品牌名除外）", not stray, stray)
    check("W4 品牌名 SCA Monitor 仍在（頁首、頁尾）", pg.inner_text("header").count("SCA Monitor") >= 1 and "SCA Monitor" in pg.inner_text("footer"))
    html = pg.content()
    check("W5 SCA-Defense 名稱保留（企業頁、防禦頁）", "SCA-Defense" in html)
    ctx.close()

    # ===== 文字（英文）=====
    ctx, pg, errs = open_home(b, 1280, 900)
    pg.evaluate("window.SCA_setLang('en')"); pg.wait_for_timeout(800)
    btn = pg.inner_text("a.btn.primary.lg[href='#game']").strip()
    check("W6 首頁按鈕（英文）：How much do you know about side-channel attacks?", btn == "How much do you know about side-channel attacks?", btn)
    hs = [h.strip() for h in pg.eval_on_selector_all("#v-home h2", "els => els.map(e => e.textContent)")]
    check("W7 首頁新聞標題（英文）：Side-channel attacks in the news", "Side-channel attacks in the news" in hs, hs)
    body = pg.inner_text("body")
    stray = re.findall(r"[^\n]{0,12}(?<![A-Za-z_\-])A?SCA(?![A-Za-z_\-]|\s*(?:Monitor|MONITOR))[^\n]{0,12}", body)
    check("W8 畫面（英文）沒有指「攻擊」的 SCA／ASCA（品牌名除外）", not stray, stray)
    check("W9 英文版首頁沒有殘留中文", not re.search(r"[\u4e00-\u9fff]", pg.inner_text("#v-home")), re.findall(r"[^\n]*[\u4e00-\u9fff][^\n]*", pg.inner_text("#v-home"))[:3])
    pg.evaluate("window.SCA_setLang('zh')"); pg.wait_for_timeout(600)
    check("W10 切回中文：按鈕與標題恢復", pg.inner_text("a.btn.primary.lg[href='#game']").strip() == "你對旁通道攻擊有多了解？" and not re.search(r"[A-Za-z]{4,} [a-z]{4,} [a-z]{4,}", pg.inner_text("a.btn.primary.lg[href='#game']")))
    ctx.close()

    # ===== 皮可常見問題（檔案與畫面）=====
    faq = json.load(open(str(ROOT / "pico_faq.json"), encoding="utf-8"))["faq"]
    ans = [x for x in faq if x["id"] == "what-is-sca"][0]["answer"]
    check("W11 pico_faq what-is-sca：沒有 ASCA，有「鍵盤聲學旁通道攻擊」", "ASCA" not in ans and "鍵盤聲學旁通道攻擊" in ans, ans[:120])
    check("W12 其他常見問題也沒有 SCA／ASCA 縮寫（SCA-Defense 除外）", not any(re.search(r"(?<![A-Za-z_\-])A?SCA(?![A-Za-z_\-])", re.sub(r"SCA-Defense|SCA Monitor", "", x["answer"] + x["question"] + x["label"])) for x in faq))
    ctx, pg, errs = open_home(b, 1280, 900)
    pg.evaluate("window.SCA_setLang('en')"); pg.wait_for_timeout(500)
    pg.click("#pico-fab, .pico-fab, [data-pico-toggle], #pico-btn") if pg.locator("#pico-fab, .pico-fab, [data-pico-toggle], #pico-btn").count() else None
    pg.wait_for_timeout(400)
    en_faq = pg.evaluate("window.SCA_I18N_DATA && window.SCA_I18N_DATA.FAQ && window.SCA_I18N_DATA.FAQ['what-is-sca'] && window.SCA_I18N_DATA.FAQ['what-is-sca'].answer")
    check("W13 英文字典：what-is-sca 沒有 ASCA，有 Keyboard acoustic side-channel attacks", bool(en_faq) and "ASCA" not in en_faq and "Keyboard acoustic side-channel attacks" in en_faq, (en_faq or "")[:120])
    ctx.close()

    # ===== 按鈕在手機寬度 =====
    for lang in ("zh", "en"):
        for w in (390, 360, 320):
            ctx, pg, errs = open_home(b, w)
            if lang == "en": pg.evaluate("window.SCA_setLang('en')"); pg.wait_for_timeout(700)
            g = pg.evaluate(GEO)
            tag = f"{lang} {w}px"
            check(f"B1 {tag}：按鈕在畫面內、文字沒有溢出（scrollWidth≤clientWidth）、沒有橫向捲軸",
                  g["a"][0] >= 0 and g["aRight"] <= g["vw"] + 0.5 and g["bRight"] <= g["vw"] + 0.5 and g["sw"] <= g["cw"] + 1 and not g["docOver"], g)
            check(f"B2 {tag}：文字上下留白 ≥ 8px（換行時不貼邊），共 {g['lines']} 行", g["padT"] >= 8 and g["padB"] >= 8, (round(g["padT"], 1), round(g["padB"], 1), g["lines"]))
            check(f"B3 {tag}：兩顆按鈕不重疊", not overlap(g), g)
            pg.locator("a.btn.primary.lg[href='#game']").locator("xpath=..").screenshot(path=f"{OUT}/btn-{lang}-{w}.png")
            check(f"B4 {tag}：沒有 JS 錯誤", not errs, errs)
            ctx.close()
    b.close()
print(f"\n{sum(results)} passed, {len(results)-sum(results)} failed"); sys.exit(0 if all(results) else 1)
