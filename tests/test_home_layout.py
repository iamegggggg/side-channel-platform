"""首頁結構：沒有舊的簽名區、標誌與副標不變形、區塊順序、整頁沒有橫向捲軸。"""
import os, re, sys, json
from lib import *
BASE = base()
OUT = out_dir("home_layout")

results = []
def check(name, cond, extra=""):
    results.append(bool(cond)); print(("PASS " if cond else "FAIL ") + name + (("  -> " + str(extra)[:600]) if (extra and not cond) else ""))
HSCROLL = "document.documentElement.scrollWidth > document.documentElement.clientWidth + 1"
CJK = re.compile(r"[\u4e00-\u9fff]")

EXPECT = [  # (href 片段, 類別, 年份來源) 由新到舊
    ("thequantuminsider.com/2026/10", "news", "2026.10"), ("thehackernews.com/2025/10", "news", "2025.10"),
    ("securityweek.com", "news", "2024.03"), ("eprint.iacr.org/2024/1380", "paper", "2024"),
    ("fortune.com/2023", "news", "2023.08"), ("arxiv.org/abs/2308.01074", "paper", "2023"),
    ("bleepingcomputer.com", "news", "2022.06"), ("arxiv.org/abs/1911.05673", "paper", "2019"),
    ("arxiv.org/abs/1811.07153", "paper", "2019"), ("fortune.com/2018", "news", "2018.01"),
    ("eprint.iacr.org/2013/857", "paper", "2013"), ("TISSEC", "paper", "2005"),
    ("cachetiming-20050414", "paper", "2005"), ("ieeexplore.ieee.org/document/1301311", "paper", "2004"),
    ("DifferentialPowerAnalysis", "paper", "1999"), ("TimingAttacks.pdf", "paper", "1996"),
]
LIST = """() => [...document.querySelectorAll('#nf-list .paper')].map(a => ({href: a.getAttribute('href'), k: a.dataset.k, hidden: a.hidden, vis: !a.hidden && a.getBoundingClientRect().height > 0,
   yr: a.querySelector('.yr').textContent, h3: a.querySelector('h3').textContent, venue: a.querySelector('.venue').textContent, stat: !!a.querySelector('.stat'),
   tgt: a.target, rel: a.rel, op: parseFloat(getComputedStyle(a).opacity)}))"""

def opn(b, path="", w=1280, h=900, rm=False, lang=None):
    ctx = b.new_context(viewport={"width": w, "height": h}, reduced_motion="reduce" if rm else "no-preference")
    pg = ctx.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.add_init_script("try{sessionStorage.setItem('sca-tour-done','1');localStorage.setItem('sca-tour-done','1')}catch(e){}")
    if lang: pg.add_init_script(f"try{{localStorage.setItem('sca-lang','{lang}')}}catch(e){{}}")
    pg.goto(BASE + path); pg.wait_for_timeout(900); return ctx, pg, errs

with sync_playwright() as p:
    b = launch(p)
    for w, h in ((1280, 900), (390, 844)):
        tag = "D" if w > 600 else "M"
        ctx, pg, errs = opn(b, "", w, h)
        # ---- 1. 「攻擊者錄到的你」已移除 ----
        check(f"{tag}1 首頁沒有 #sig、.sig-band、#sig-svg、#ws-svg、.ws-pick", pg.evaluate("['#sig','.sig-band','#sig-svg','#ws-svg','.ws-pick','#sig-n'].every(s => !document.querySelector(s))"))
        txt = pg.inner_text("#v-home")
        check(f"{tag}2 首頁文字裡沒有「這是攻擊者錄到的你」「攻擊者正在累積資料」", "攻擊者錄到的你" not in txt and "累積資料" not in txt)
        check(f"{tag}3 首頁區塊順序：大標＋對照表 → 新聞 → 企業方案 → 關於團隊", pg.evaluate("[...document.querySelectorAll('#v-home .wrap > *')].map(e => e.className.split(' ')[0])") == ["hero", "stack", "cta", "v2-card"], pg.evaluate("[...document.querySelectorAll('#v-home .wrap > *')].map(e => e.className)"))
        # 打字不會出錯（以前會畫波形）
        pg.keyboard.type("hello", delay=30); pg.wait_for_timeout(200)
        # ---- 2. 標誌與 favicon ----
        lg = pg.evaluate("""() => { const i = document.querySelector('.brand img.logo'); const r = i.getBoundingClientRect(); return {src: i.getAttribute('src'), ok: i.complete && i.naturalWidth > 0, w: r.width, h: r.height, nat: [i.naturalWidth, i.naturalHeight], text: document.querySelector('.brand .bt b').textContent, sub: document.querySelector('.brand .bt small').textContent, glyph: !!document.querySelector('.brand svg')} }""")
        check(f"{tag}4 頁首用 logo-mark.png、載入成功、高度約 40px、沒有舊的 SVG", lg["src"].endswith("/static/img/logo-mark.png") and lg["ok"] and abs(lg["h"] - 40) < 1.5 and not lg["glyph"], lg)
        check(f"{tag}5 保留「SCA Monitor」文字與副標、寬高比不變形", lg["text"] == "SCA Monitor" and lg["sub"] == "旁通道資安檢測與防護" and abs(lg["w"] / lg["h"] - lg["nat"][0] / lg["nat"][1]) < 0.03, lg)
        ic = pg.evaluate("[...document.querySelectorAll('link[rel~=icon]')].map(l => l.getAttribute('href') + '|' + l.type)")
        check(f"{tag}6 favicon 用同一張圖", len(ic) == 1 and ic[0].startswith("/static/img/logo-mark.png"), ic)
        r = pg.request.get(BASE + "static/img/logo-mark.png"); check(f"{tag}7 logo-mark.png 伺服器回 200、是 PNG", r.status == 200 and r.headers.get("content-type", "").startswith("image/png"))
        hd = pg.evaluate("(() => { const h = document.querySelector('header.top'), r = h.getBoundingClientRect(); const nav = document.querySelector('nav.main').getBoundingClientRect(); const br = document.querySelector('.brand').getBoundingClientRect(); return {h: r.height, brandR: br.right, navL: nav.left, navTop: nav.top, brandB: br.bottom, vw: document.documentElement.clientWidth}; })()")
        check(f"{tag}8 頁首不被擠壞（標誌與選單不重疊、沒有橫向捲軸）", not pg.evaluate(HSCROLL) and (hd["brandR"] <= hd["navL"] + 1 or hd["navTop"] >= hd["brandB"] - 1), hd)
        pg.screenshot(path=f"{OUT}/{tag}-top.png", clip={"x": 0, "y": 0, "width": w, "height": 140})
        check(f"{tag}24 沒有 JS 錯誤、沒有橫向捲軸", not errs and not pg.evaluate(HSCROLL), errs)
        ctx.close()

        # ---- 4. 英文版 ----
        ctx, pg, errs = opn(b, "?lang=en", w, h)
        hdr = pg.inner_text("header.top")
        check(f"{tag}29 英文版頁首沒有中文殘留（標誌旁文字）", not CJK.search(pg.inner_text(".brand")))
        home = pg.evaluate("[...document.querySelectorAll('#v-home *')].filter(e => e.children.length === 0 && /[\\u4e00-\\u9fff]/.test(e.textContent) && getComputedStyle(e).display !== 'none' && !e.closest('[hidden]')).map(e => e.textContent.trim()).slice(0, 8)")
        check(f"{tag}30 英文版首頁看得到的文字沒有中文", not home, home)
        ctx.close()

    b.close()
    b.close()
print(f"\n{sum(results)} passed, {len(results)-sum(results)} failed"); sys.exit(0 if all(results) else 1)
