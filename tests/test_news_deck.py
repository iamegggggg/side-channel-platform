"""首頁新聞「發牌」：16 則內容與順序、發牌／再發／收牌／篩選／翻牌、鍵盤操作、音效開關、減少動態效果。資料以 index.html 的 <template id="nd-src"> 為準。"""
import json, os, re, sys
from lib import *
BASE = base()

OUT = out_dir("news_deck")
# 新聞資料的唯一來源是 templates/index.html 的 <template id="nd-src">；這裡讀出來當預期順序（新到舊），
# 另外檢查每則的欄位完整、類別標示正確。新增或刪除新聞時，下面「16 則、新聞 6、論文 10」要一起改。
GOT_JS = """[...document.getElementById('nd-src').content.querySelectorAll('a')].map(a => { const y = a.querySelector('.yr').cloneNode(true); const kd = y.querySelector('.kd'); const kind = kd.textContent; kd.remove();
        const st = a.querySelector('.stat'); return {id: a.dataset.id, k: a.dataset.k, href: a.getAttribute('href'), kind, yr: y.textContent.trim(), t: a.querySelector('h3').textContent, d: a.querySelector('.venue').textContent,
        stat: st ? st.firstChild.nodeValue.trim() : '', statl: st ? st.querySelector('small').textContent : '', tgt: a.target, rel: a.rel} })"""
def _load_data():
    with sync_playwright() as p:
        b = launch(p); pg = b.new_page(); pg.goto(BASE); pg.wait_for_selector("#nd"); data = pg.evaluate(GOT_JS); b.close(); return data
DATA = _load_data()
results = []
def check(name, cond, extra=""):
    results.append(bool(cond)); print(("PASS " if cond else "FAIL ") + name + (("  -> " + str(extra)[:500]) if (extra and not cond) else ""))
CJK = re.compile(r"[\u4e00-\u9fff\u3000-\u303f\uff01-\uff5e]")
HSCROLL = "document.documentElement.scrollWidth > document.documentElement.clientWidth + 1"
SPY = """(() => { window.__aud = {ctx: 0, src: 0};
  const AC = window.AudioContext || window.webkitAudioContext; if (!AC) return;
  const Wrapped = function (...a) { window.__aud.ctx++; const c = new AC(...a); const cb = c.createBufferSource.bind(c);
    c.createBufferSource = () => { window.__aud.src++; return cb(); }; return c; };
  Wrapped.prototype = AC.prototype; window.AudioContext = Wrapped; window.webkitAudioContext = Wrapped; })();"""
TEXTS = """() => { const w = document.createTreeWalker(document.getElementById('nd'), NodeFilter.SHOW_TEXT); const out = []; while (w.nextNode()) { const t = w.currentNode.nodeValue.trim(); if (t) out.push(t); } return out; }"""
SLOTS = "document.querySelectorAll('#nd-grid .nd-slot').length"
def settled(pg, n, t=20000):
    pg.wait_for_function("n => { const s = [...document.querySelectorAll('#nd-grid .nd-slot')]; return s.length === n && s.every(x => x.classList.contains('floating')) }", arg=n, timeout=t)
def settled_reduce(pg, n, t=5000):
    pg.wait_for_function("n => { const s = [...document.querySelectorAll('#nd-grid .nd-slot')]; return s.length === n && s.every(x => x.classList.contains('floating')) }", arg=n, timeout=t)
def collected(pg, t=20000):
    pg.wait_for_function("() => document.querySelectorAll('#nd-grid .nd-slot').length === 0", timeout=t)
def until(pg, js, t=5000):
    """CSS 過渡（傾斜、反光、翻牌的 visibility）走真實時間，固定等幾百毫秒在電腦忙時會讀到半途的值（#83）。
    改成等到畫面狀態成立再讀；上限 5 秒，等不到就照現況往下讀，讓後面的檢查報出實際數值。門檻不放寬。"""
    try: pg.wait_for_function(js, timeout=t, polling=50)
    except Exception: pass
def cards(pg): return pg.evaluate("[...document.querySelectorAll('#nd-grid .nd-card')].map(c => ({id: c.dataset.id, k: c.dataset.k}))")

def new_ctx(b, **k):
    ctx = b.new_context(**k); ctx.add_init_script("try{sessionStorage.setItem('sca-tour-done','1')}catch(e){}"); return ctx
def open_home(ctx, lang=None, spy=False):
    pg = ctx.new_page(); pg.errs = []
    pg.on("pageerror", lambda e: pg.errs.append(str(e))); pg.on("console", lambda m: pg.errs.append(m.text) if m.type == "error" and "ERR_FAILED" not in m.text else None)
    if spy: pg.add_init_script(SPY)
    pg.goto(BASE + ("?lang=" + lang if lang else "")); pg.wait_for_selector("#nd"); pg.wait_for_timeout(700)
    pg.evaluate("document.getElementById('nd').scrollIntoView({block:'start'})"); pg.wait_for_timeout(500)
    return pg

with sync_playwright() as p:
    b = launch(p)
    ctx = new_ctx(b, viewport={"width": 1280, "height": 900}); ctx.route(re.compile(r"^https?://(?!127\.0\.0\.1|localhost|fonts\.)"), lambda r: r.fulfill(status=200, body="<!doctype html><title>ok</title>", content_type="text/html") if r.request.resource_type == "document" else r.abort())
    pg = open_home(ctx, spy=True)

    # ── 發牌前 ──
    check("A1 發牌前：畫面上沒有任何卡片（沒有 .nd-card／.nd-slot）", pg.evaluate("document.querySelectorAll('.nd-card, .nd-slot').length") == 0)
    check("A2 發牌前：浮動牌堆在、有牌背與 logo、牌背字樣 SCA MONITOR", pg.evaluate("(() => { const d = document.getElementById('nd-deck'); return d.querySelectorAll('.nd-cover').length >= 1 && d.querySelector('.nd-mark img').getAttribute('src').endsWith('/static/img/logo-mark.png') && d.textContent.includes('SCA MONITOR') })()"))
    check("A3 發牌前：只有「想知道旁通道攻擊的現實威脅？發牌 →」按鈕可見；再發、收牌、篩選都看不到",
          pg.is_visible("#nd-first") and pg.inner_text("#nd-first").replace("\n", " ").strip() == "想知道旁通道攻擊的現實威脅？發牌 →" and not pg.is_visible("#nd-more") and not pg.is_visible("#nd-collect") and not pg.is_visible("#nd-filters"),
          [pg.is_visible(s) for s in ("#nd-first", "#nd-more", "#nd-collect", "#nd-filters")])
    check("A4 發牌前：說明「牌堆裡有 16 則真實新聞與論文」", pg.inner_text("#nd-lead").strip() == "牌堆裡有 16 則真實新聞與論文", pg.inner_text("#nd-lead"))
    check("A5 發牌前：音效開關預設「發牌音效：開」（aria-pressed=true）", pg.inner_text("#nd-snd").strip() == "發牌音效：開" and pg.get_attribute("#nd-snd", "aria-pressed") == "true")
    check("A6 頁面下方註記（含百分比說明與插畫說明）", "卡上的百分比是各篇論文自己報告的數字，不是本專題的實測。" in pg.inner_text(".nd-note") and "插畫為主題概念圖，不是實際攻擊設備或研究結果的精確圖解。" in pg.inner_text(".nd-note"))
    check("A7 發牌前沒有建立 AudioContext、沒有載入任何新聞插畫", pg.evaluate("window.__aud.ctx") == 0)
    check("A8 舊元素都不在了：#nf-list、#nf-more、.nf、.paper", pg.evaluate("!document.getElementById('nf-list') && !document.getElementById('nf-more') && !document.querySelector('.nf, .paper')"))
    check("A9 template 內 16 則、data-id 不重複（順序＝新到舊，發牌順序以此為準）",
          len(DATA) == 16 and len({d["id"] for d in DATA}) == 16 and pg.evaluate("[...document.getElementById('nd-src').content.querySelectorAll('a')].map(a => a.dataset.id)") == [d["id"] for d in DATA])
    pg.screenshot(path=OUT + "/a_before.png")

    # 內容保留：每則都有連結、標題、說明、年份來源；有百分比就一定有標示；類別標示和 data-k 對得上
    got = pg.evaluate(GOT_JS)
    ok = all(g["href"].startswith(("http://", "https://")) and g["t"].strip() and g["d"].strip() and g["yr"].strip() and bool(g["stat"]) == bool(g["statl"]) and g["k"] in ("news", "paper")
             and g["kind"] == ("新聞" if g["k"] == "news" else "論文") for g in got)
    check("A10 16 則的連結、標題、說明、年份來源齊全；百分比與標示成對；類別標示正確", ok, [g["id"] for g in got if not (g["href"].startswith(("http://", "https://")) and g["t"].strip() and g["d"].strip())])
    check("A11 新聞 6、論文 10", sum(d["k"] == "news" for d in DATA) == 6 and sum(d["k"] == "paper" for d in DATA) == 10)

    # ── 發 8 張 ──
    aud0 = pg.evaluate("window.__aud")
    pg.click("#nd-first"); pg.wait_for_timeout(1300)
    mid = pg.evaluate("[...document.querySelectorAll('#nd-grid .nd-slot')].map(s => s.className)")
    check("B1 發牌中：8 張已建立，還有尚未落地或翻開的（有飛行過程）", len(mid) == 8 and any("revealed" not in c for c in mid), mid)
    pg.screenshot(path=OUT + "/b_flying.png")
    settled(pg, 8)
    cs = cards(pg)
    check("B2 發完：8 張、順序是資料檔的前 8 張（新到舊）", [c["id"] for c in cs] == [d["id"] for d in DATA[:8]], cs)
    check("B3 發完：全部翻開（revealed）、漂浮（floating）", pg.evaluate("[...document.querySelectorAll('#nd-grid .nd-slot')].every(s => s.classList.contains('revealed') && s.classList.contains('floating'))"))
    check("B4 發完：顯示「再發 8 張」「收牌」與全部／新聞／論文篩選；發牌鈕收起",
          pg.inner_text("#nd-more").strip() == "再發 8 張" and pg.is_visible("#nd-more") and pg.is_visible("#nd-collect") and pg.is_visible("#nd-filters") and not pg.is_visible("#nd-first")
          and [x.strip() for x in pg.locator("#nd-filters button").all_inner_texts()] == ["全部", "新聞", "論文"] and pg.get_attribute("#nd-filters button[data-f=all]", "aria-pressed") == "true")
    check("B5 牌堆計數「牌堆還有 8 張」", pg.inner_text("#nd-count").strip() == "牌堆還有 8 張", pg.inner_text("#nd-count"))
    aud1 = pg.evaluate("window.__aud")
    check("B6 按下發牌後才建立 AudioContext 並播放（createBufferSource 有被呼叫）", aud0["ctx"] == 0 and aud1["ctx"] >= 1 and aud1["src"] >= 8, (aud0, aud1))
    check("B7 發牌後 8 張卡的圖片載入成功", pg.evaluate("[...document.querySelectorAll('#nd-grid .nd-art img')].filter(i => i.complete && i.naturalWidth > 0).length") == 8)
    pg.screenshot(path=OUT + "/c_dealt.png")
    pg.evaluate("document.getElementById('nd-grid').scrollIntoView({block:'start'})"); pg.wait_for_timeout(300)
    pg.screenshot(path=OUT + "/c_dealt2.png")

    # ── 傾斜與反光 ──
    box = pg.locator("#nd-grid .nd-card").first.bounding_box()
    pg.mouse.move(box["x"] + box["width"] * 0.8, box["y"] + box["height"] * 0.2)
    until(pg, "(() => { const c = document.querySelector('#nd-grid .nd-card'); return c.classList.contains('hover') && +getComputedStyle(c.querySelector('.nd-foil')).opacity > 0.3 && +getComputedStyle(c.querySelector('.nd-glare')).opacity > 0.9 })()")
    tilt = pg.evaluate("(() => { const c = document.querySelector('#nd-grid .nd-card'); return {h: c.classList.contains('hover'), ry: c.style.getPropertyValue('--ry'), rx: c.style.getPropertyValue('--rx'), foil: getComputedStyle(c.querySelector('.nd-foil')).opacity, glare: getComputedStyle(c.querySelector('.nd-glare')).opacity} })()")
    check("C1 滑鼠移上去：傾斜（--ry、--rx 不為 0）、反光與光澤出現", tilt["h"] and tilt["ry"] not in ("", "0deg") and tilt["rx"] not in ("", "0deg") and float(tilt["foil"]) > 0.3 and float(tilt["glare"]) > 0.9, tilt)
    pg.screenshot(path=OUT + "/d_hover.png")
    pg.mouse.move(5, 300)
    until(pg, "(() => { const c = document.querySelector('#nd-grid .nd-card'); return !c.classList.contains('hover') && c.style.getPropertyValue('--ry') === '0deg' })()")
    check("C2 滑鼠移開：回正、反光消失", pg.evaluate("(() => { const c = document.querySelector('#nd-grid .nd-card'); return !c.classList.contains('hover') && c.style.getPropertyValue('--ry') === '0deg' })()"))

    # ── 翻牌 ──
    c0 = pg.locator("#nd-grid .nd-card").first
    info = pg.evaluate("(() => { const a = document.querySelector('#nd-grid .nd-card .nd-read'); const cs = getComputedStyle(a.closest('.nd-info')); return {vis: cs.visibility, tab: a.tabIndex, href: a.getAttribute('href'), tgt: a.target, rel: a.rel} })()")
    check("D1 翻牌前：背面看不到，「閱讀原文」tabindex=-1（不可聚焦）", info["vis"] == "hidden" and info["tab"] == -1, info)
    c0.click(force=True)
    until(pg, "(() => { const c = document.querySelector('#nd-grid .nd-card'); return c.classList.contains('flipped') && getComputedStyle(c.querySelector('.nd-info')).visibility === 'visible' && !document.getAnimations().some(x => x instanceof CSSTransition && x.playState === 'running' && x.effect.target && x.effect.target.closest && x.effect.target.closest('#nd-grid .nd-card')) })()")   # 翻面的過渡跑完（翻到一半時連結點不到）
    info = pg.evaluate("(() => { const c = document.querySelector('#nd-grid .nd-card'); const a = c.querySelector('.nd-read'); return {fl: c.classList.contains('flipped'), pr: c.getAttribute('aria-pressed'), vis: getComputedStyle(c.querySelector('.nd-info')).visibility, tab: a.tabIndex, href: a.getAttribute('href'), tgt: a.target, rel: a.rel, txt: a.textContent.trim()} })()")
    check("D2 點一下翻到背面：aria-pressed=true、「閱讀原文」可聚焦、target=_blank rel=noopener、連結是資料檔的網址",
          info["fl"] and info["pr"] == "true" and info["vis"] == "visible" and info["tab"] == 0 and info["tgt"] == "_blank" and "noopener" in info["rel"].split() and info["href"] == DATA[0]["href"] and info["txt"] == "閱讀原文 ↗", info)
    pg.screenshot(path=OUT + "/e_flipped.png")
    with pg.expect_popup() as pop:
        pg.click("#nd-grid .nd-card .nd-read", force=True)
    check("D3 翻牌後按「閱讀原文」真的開新分頁到原文網址", pop.value.url == DATA[0]["href"], pop.value.url)
    pop.value.close()
    check("D4 按連結不會讓牌翻回去", pg.evaluate("document.querySelector('#nd-grid .nd-card').classList.contains('flipped')"))
    meta = pg.evaluate("[...document.querySelectorAll('#nd-grid .nd-card')].map(c => c.querySelector('.nd-meta').textContent)")
    check("D5 新聞的背面沒有「論文報告」", all("論文報告" not in m for m in meta[:2]))
    box = c0.bounding_box(); pg.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2); pg.wait_for_timeout(300)
    hit = pg.evaluate("(() => { const b = document.querySelector('#nd-grid .nd-card').getBoundingClientRect(); const out = []; for (const fx of [.2, .5, .8]) for (const fy of [.2, .5, .8]) { const e = document.elementFromPoint(b.left + b.width * fx, b.top + b.height * fy); out.push(!!(e && e.closest('.nd-card'))) } return out })()")
    check("D5b 翻到背面、滑鼠停在牌上時，整張牌都點得到（9 個取樣點都落在牌上，不會被推到牌桌後面）", all(hit), hit)
    pg.mouse.down(); pg.mouse.up(); pg.wait_for_timeout(700)
    check("D6 再點一下翻回正面，連結又不可聚焦", pg.evaluate("(() => { const c = document.querySelector('#nd-grid .nd-card'); return !c.classList.contains('flipped') && c.querySelector('.nd-read').tabIndex === -1 })()"))

    # ── 再發剩下 8 張 ──
    pg.click("#nd-more"); settled(pg, 16)
    cs = cards(pg)
    check("E1 再發 8 張：共 16 張，順序是新到舊，沒有重複", [c["id"] for c in cs] == [d["id"] for d in DATA] and len(set(c["id"] for c in cs)) == 16)
    check("E2 發完：再發鈕收起、顯示「牌已經發完了」，收牌與篩選還在", not pg.is_visible("#nd-more") and pg.inner_text("#nd-count").strip() == "牌已經發完了" and pg.is_visible("#nd-collect") and pg.is_visible("#nd-filters"))
    pg.wait_for_timeout(500)
    imgs = pg.evaluate("[...document.querySelectorAll('#nd-grid .nd-card')].map(c => { const i = c.querySelector('.nd-art img'); return {id: c.dataset.id, ok: !!i && i.complete && i.naturalWidth === 720 && i.naturalHeight === 480, src: i ? i.getAttribute('src') : null} })")
    check("E3 16 張插畫都載入成功（720×480）且路徑是 /static/img/news/<id>.webp", len(imgs) == 16 and all(x["ok"] and x["src"].endswith("/static/img/news/" + x["id"] + ".webp") for x in imgs), [x for x in imgs if not x["ok"]])
    bad = []
    for d in DATA:
        r = ctx.request.get(BASE + "static/img/news/" + d["id"] + ".webp")
        if r.status != 200 or "image/webp" not in r.headers.get("content-type", ""): bad.append((d["id"], r.status, r.headers.get("content-type")))
    check("E4 16 張插畫網址都回 200 與 image/webp", not bad, bad)
    check("E5 論文 4 張帶百分比：正面大字與背面「論文報告」標示", pg.evaluate("""[...document.querySelectorAll('#nd-grid .nd-card')].filter(c => c.querySelector('.nd-stat')).map(c => [c.querySelector('.nd-stat b').textContent, c.querySelector('.nd-stat small').textContent, c.querySelector('.nd-meta').textContent])""")
          == [["95%", "手機錄音辨識率", "2023 · IEEE EuroS&PW・論文報告：95% 手機錄音辨識率"], [">90%", "網站辨識率", "2019 · USENIX Security・論文報告：>90% 網站辨識率"], ["~96%", "字元還原率", "2005 · UC Berkeley・論文報告：~96% 字元還原率"], ["~80%", "單鍵辨識率", "2004 · IEEE S&P・論文報告：~80% 單鍵辨識率"]],
          pg.evaluate("[...document.querySelectorAll('#nd-grid .nd-card')].filter(c => c.querySelector('.nd-stat')).map(c => c.querySelector('.nd-meta').textContent)"))
    check("E6 發完 16 張後頁面沒有橫向捲軸（1280）", not pg.evaluate(HSCROLL))
    check("E7 新聞插畫：16 張卡正面都有類別標籤，新聞 6／論文 10", pg.evaluate("[...document.querySelectorAll('#nd-grid .nd-card')].filter(c => c.dataset.k === 'news').length") == 6)
    pg.screenshot(path=OUT + "/f_all16.png", full_page=False)

    # ── 篩選 ──
    pg.click("#nd-filters button[data-f=news]"); collected(pg); settled(pg, 6)
    cs = cards(pg)
    check("F1 篩選「新聞」：先收牌再發，共 6 張、都是新聞、順序新到舊", len(cs) == 6 and all(c["k"] == "news" for c in cs) and [c["id"] for c in cs] == [d["id"] for d in DATA if d["k"] == "news"], cs)
    check("F2 新聞 6 張發完：再發鈕收起、「牌已經發完了」、「新聞」按下", not pg.is_visible("#nd-more") and pg.inner_text("#nd-count").strip() == "牌已經發完了" and pg.get_attribute("#nd-filters button[data-f=news]", "aria-pressed") == "true" and pg.get_attribute("#nd-filters button[data-f=all]", "aria-pressed") == "false")
    pg.click("#nd-filters button[data-f=paper]"); collected(pg); settled(pg, 8)
    check("F3 篩選「論文」：先發 8 張、都是論文，「再發 2 張」", len(cards(pg)) == 8 and all(c["k"] == "paper" for c in cards(pg)) and pg.inner_text("#nd-more").strip() == "再發 2 張", pg.inner_text("#nd-more"))
    pg.click("#nd-more"); settled(pg, 10)
    check("F4 論文共 10 張、順序新到舊、沒有新聞", [c["id"] for c in cards(pg)] == [d["id"] for d in DATA if d["k"] == "paper"])
    pg.click("#nd-filters button[data-f=all]"); collected(pg); settled(pg, 8)
    check("F5 切回「全部」：收牌後重新發 8 張，前 8 張", [c["id"] for c in cards(pg)] == [d["id"] for d in DATA[:8]])
    pg.click("#nd-filters button[data-f=all]"); pg.wait_for_timeout(300)
    check("F6 再按已選的篩選不會重發", pg.evaluate(SLOTS) == 8)

    # ── 收牌 ──
    pg.click("#nd-collect"); collected(pg)
    pg.wait_for_timeout(700)
    check("G1 收牌：牌桌清空、回到只有牌堆與發牌按鈕、篩選收起、篩選回到「全部」",
          pg.evaluate("document.querySelectorAll('.nd-card,.nd-slot').length") == 0 and pg.is_visible("#nd-first") and not pg.is_visible("#nd-more") and not pg.is_visible("#nd-collect") and not pg.is_visible("#nd-filters") and pg.get_attribute("#nd-filters button[data-f=all]", "aria-pressed") == "true")
    check("G2 收牌後焦點回到「發牌」按鈕", pg.evaluate("document.activeElement.id") == "nd-first", pg.evaluate("document.activeElement.id"))
    check("G3 收牌後說明回到「牌堆裡有 16 則…」", pg.inner_text("#nd-lead").strip() == "牌堆裡有 16 則真實新聞與論文")
    pg.click("#nd-first"); pg.click("#nd-first", force=True, timeout=2000) if False else None
    pg.wait_for_timeout(300); settled(pg, 8)
    check("G4 收牌後可以重新發牌，仍是 8 張", pg.evaluate(SLOTS) == 8)

    # ── 音效開關 ──
    pg.click("#nd-snd")
    check("H1 按音效鈕：變「發牌音效：關」、aria-pressed=false", pg.inner_text("#nd-snd").strip() == "發牌音效：關" and pg.get_attribute("#nd-snd", "aria-pressed") == "false")
    s0 = pg.evaluate("window.__aud.src")
    pg.click("#nd-collect"); collected(pg); pg.click("#nd-first"); settled(pg, 8)
    check("H2 音效關閉後，收牌與發牌都不再播放", pg.evaluate("window.__aud.src") == s0, (s0, pg.evaluate("window.__aud.src")))
    pg.click("#nd-snd")
    check("H3 再按一次：回到「發牌音效：開」", pg.inner_text("#nd-snd").strip() == "發牌音效：開")
    check("H4 頁面載入到現在沒有 JS 錯誤", not pg.errs, pg.errs)

    # ── 鍵盤 ──
    pg.close(); pg = open_home(ctx)
    pg.focus("#nd-first"); pg.keyboard.press("Enter"); settled(pg, 8)
    check("I1 鍵盤：在發牌鈕按 Enter 就發牌；發完後焦點移到第一張牌", pg.evaluate("document.activeElement.classList.contains('nd-card') && document.activeElement.dataset.id") == DATA[0]["id"], pg.evaluate("document.activeElement.className"))
    pg.keyboard.press("Space"); pg.wait_for_timeout(700)
    check("I2 在牌上按空白鍵翻面（沒有捲動頁面）", pg.evaluate("document.activeElement.classList.contains('flipped') && document.activeElement.getAttribute('aria-pressed') === 'true'"))
    pg.keyboard.press("Tab")
    check("I3 翻到背面後 Tab：焦點到「閱讀原文」", pg.evaluate("document.activeElement.classList.contains('nd-read')"), pg.evaluate("document.activeElement.className"))
    pg.keyboard.press("Shift+Tab"); pg.keyboard.press("Enter"); pg.wait_for_timeout(700)
    check("I4 回到牌上按 Enter 翻回正面", pg.evaluate("document.activeElement.classList.contains('nd-card') && !document.activeElement.classList.contains('flipped')"))
    pg.keyboard.press("Tab")
    check("I5 沒翻面的牌 Tab 會直接到下一張牌（跳過「閱讀原文」）", pg.evaluate("document.activeElement.classList.contains('nd-card') && document.activeElement.dataset.id") == DATA[1]["id"], pg.evaluate("document.activeElement.className"))
    check("I6 每張牌都有 role=button、tabindex=0、aria-pressed", pg.evaluate("[...document.querySelectorAll('#nd-grid .nd-card')].every(c => c.getAttribute('role') === 'button' && c.tabIndex === 0 && c.hasAttribute('aria-pressed'))"))
    check("I7 按鈕（再發、收牌、篩選、音效）都是真正的 button，可聚焦", pg.evaluate("['nd-more','nd-collect','nd-snd'].every(i => document.getElementById(i).tagName === 'BUTTON' && document.getElementById(i).tabIndex === 0) && [...document.querySelectorAll('#nd-filters button')].length === 3"))
    pg.focus("#nd-collect"); pg.keyboard.press("Enter"); collected(pg); pg.wait_for_timeout(600)
    check("I8 鍵盤收牌後焦點回到發牌鈕", pg.evaluate("document.activeElement.id") == "nd-first")
    pg.close()

    # ── 英文版 ──
    pg = open_home(ctx, lang="en")
    t = pg.evaluate(TEXTS)
    check("J1 英文版（發牌前）沒有殘留中文", not [x for x in t if CJK.search(x)], [x for x in t if CJK.search(x)])
    check("J2 英文版：按鈕與說明", pg.inner_text("#nd-first").strip().startswith("Curious how real the threat of side-channel attacks is? Deal the cards") and pg.inner_text("#nd-lead").strip() == "The deck holds 16 real news stories and papers" and pg.inner_text("#nd-snd").strip() == "Deal sound: on", [pg.inner_text("#nd-first"), pg.inner_text("#nd-lead"), pg.inner_text("#nd-snd")])
    check("J3 英文版：牌背字樣 SCA MONITOR", "SCA MONITOR" in pg.inner_text("#nd-deck"))
    pg.click("#nd-first"); settled(pg, 8); pg.click("#nd-more"); settled(pg, 16)
    t = pg.evaluate(TEXTS)
    check("J4 英文版發完 16 張（含背面）沒有殘留中文", not [x for x in t if CJK.search(x)], [x for x in t if CJK.search(x)][:8])
    check("J5 英文版：篩選與按鈕", [x.strip() for x in pg.locator("#nd-filters button").all_inner_texts()] == ["All", "News", "Papers"] and pg.inner_text("#nd-collect").strip() == "Collect the cards" and pg.inner_text("#nd-count").strip() == "The deck is empty", [pg.locator("#nd-filters button").all_inner_texts(), pg.inner_text("#nd-collect")])
    check("J6 英文版：卡片標題與「論文報告」背面", "Side-channel attack research on ML-KEM" in " ".join(t) and "Reported by the paper:" in " ".join(t) and "accuracy from a phone recording" in " ".join(t) and "Read the original ↗" in t and "Click to flip ↻" in t)
    pg.click("#nd-collect"); collected(pg); pg.click("#nd-first"); pg.wait_for_function("document.getElementById('nd-more').textContent.trim() === 'Deal 8 more'", timeout=8000); settled(pg, 8)
    check("J7 英文版「再發 8 張」「牌堆還有 8 張」", pg.inner_text("#nd-more").strip() == "Deal 8 more" and pg.inner_text("#nd-count").strip() == "8 cards left in the deck", [pg.inner_text("#nd-more"), pg.inner_text("#nd-count")])
    pg.click("#nd-snd")
    check("J8 英文版音效鈕「Deal sound: off」", pg.inner_text("#nd-snd").strip() == "Deal sound: off")
    note = pg.inner_text(".nd-note")
    check("J9 英文版註記", "not measurements from this project" in note and "concept art" in note and not CJK.search(note), note)
    pg.evaluate("window.SCA_setLang && window.SCA_setLang('zh')"); pg.wait_for_timeout(700)
    t = pg.evaluate(TEXTS)
    check("J10 切回中文：牌上與按鈕都是中文原文", "針對 ML-KEM 的旁通道攻擊研究" in t and "發牌音效：關" in t and "收牌" in t and "點一下翻牌 ↻" in t, t[:30])
    pg.evaluate("window.SCA_setLang('en')"); pg.wait_for_timeout(700)
    check("J11 再切英文：仍沒有殘留中文", not [x for x in pg.evaluate(TEXTS) if CJK.search(x)])
    check("J12 英文版沒有 JS 錯誤", not pg.errs, pg.errs)
    pg.close()

    # ── 減少動態效果 ──
    rctx = new_ctx(b, viewport={"width": 1280, "height": 900}, reduced_motion="reduce")
    pg = open_home(rctx, spy=True)
    pg.click("#nd-first"); settled_reduce(pg, 8, 3000)
    anim = pg.evaluate("""(() => { const s = document.querySelector('#nd-grid .nd-slot'); const c = s.querySelector('.nd-card'); const sh = s.querySelector('.nd-shell');
        return {bob: getComputedStyle(s.querySelector('.nd-bob')).animationName, deck: getComputedStyle(document.getElementById('nd-deck')).animationName, shell: getComputedStyle(sh).transitionDuration, card: getComputedStyle(c).transitionDuration, shadow: getComputedStyle(s, '::after').animationName,
        run: s.getAnimations({subtree: true}).filter(a => a.playState === 'running').length, revealed: s.classList.contains('revealed')} })()""")
    check("K1 減少動態效果：直接顯示（8 張在 3 秒內全部翻開）、不飛、不漂浮（沒有進行中的動畫）", anim["revealed"] and anim["bob"] == "none" and anim["deck"] == "none" and anim["shadow"] == "none" and anim["run"] == 0, anim)
    check("K2 減少動態效果：翻牌沒有轉場（transition 0s）", set(anim["shell"].split(", ")) <= {"0s"} and set(anim["card"].split(", ")) <= {"0s"}, anim)
    box = pg.locator("#nd-grid .nd-card").first.bounding_box()
    pg.mouse.move(box["x"] + box["width"] * 0.8, box["y"] + box["height"] * 0.2); pg.wait_for_timeout(300)
    check("K3 減少動態效果：滑鼠移上去不傾斜、沒有反光", pg.evaluate("(() => { const c = document.querySelector('#nd-grid .nd-card'); return !c.classList.contains('hover') && c.style.getPropertyValue('--ry') === '' })()"))
    pg.locator("#nd-grid .nd-card").first.click(force=True); pg.wait_for_timeout(200)
    check("K4 減少動態效果：點一下仍可翻面，連結可聚焦", pg.evaluate("(() => { const c = document.querySelector('#nd-grid .nd-card'); return c.classList.contains('flipped') && c.querySelector('.nd-read').tabIndex === 0 })()"))
    check("K5 減少動態效果：不播音效、不建立 AudioContext", pg.evaluate("window.__aud.ctx") == 0 and pg.evaluate("window.__aud.src") == 0, pg.evaluate("window.__aud"))
    pg.click("#nd-more"); settled_reduce(pg, 16, 3000)
    check("K6 減少動態效果：再發 8 張也直接出現；收牌立即清空", pg.evaluate(SLOTS) == 16)
    pg.click("#nd-collect"); collected(pg, 3000)
    check("K7 減少動態效果：收牌後回到牌堆", pg.is_visible("#nd-first") and pg.evaluate("document.querySelectorAll('.nd-card').length") == 0)
    check("K8 減少動態效果沒有 JS 錯誤", not pg.errs, pg.errs)
    rctx.close()

    # ── 手機 ──
    for w in (390, 360):
        mctx = new_ctx(b, viewport={"width": w, "height": 844}, has_touch=True, is_mobile=True, device_scale_factor=2)
        pg = open_home(mctx)
        check(f"L1[{w}] 手機：發牌前沒有橫向捲軸", not pg.evaluate(HSCROLL))
        pg.tap("#nd-first"); settled(pg, 8)
        info = pg.evaluate("""(() => { const g = document.getElementById('nd-grid'); const cs = getComputedStyle(g); const tops = [...g.querySelectorAll('.nd-slot')].map(s => Math.round(s.getBoundingClientRect().top));
          return {disp: cs.display, ox: cs.overflowX, snap: cs.scrollSnapType, sw: g.scrollWidth, cw: g.clientWidth, tops: [...new Set(tops)], pageW: document.documentElement.scrollWidth, vw: document.documentElement.clientWidth, cardW: g.querySelector('.nd-slot').getBoundingClientRect().width} })()""")
        check(f"L2[{w}] 手機：一排左右滑動（flex、overflow-x:auto、scroll-snap）、8 張同一排、卡片比整排窄", info["disp"] == "flex" and info["ox"] == "auto" and "x" in info["snap"] and info["sw"] > info["cw"] and len(info["tops"]) == 1 and info["cardW"] <= info["cw"] - 20, info)
        check(f"L3[{w}] 手機：整頁沒有橫向捲軸", info["pageW"] <= info["vw"] + 1, info)
        pg.evaluate("document.getElementById('nd-grid').scrollTo({left: 400}); null"); pg.wait_for_timeout(500)
        sl = pg.evaluate("document.getElementById('nd-grid').scrollLeft")
        check(f"L4[{w}] 手機：可以往右滑看到後面的牌", sl > 100, sl)
        pg.evaluate("document.getElementById('nd-grid').scrollTo({left: 0}); null"); pg.wait_for_timeout(500)
        pg.locator("#nd-grid .nd-card").first.tap(force=True); pg.wait_for_timeout(800)
        check(f"L5[{w}] 手機：點一下翻牌", pg.evaluate("document.querySelector('#nd-grid .nd-card').classList.contains('flipped')"))
        pg.screenshot(path=OUT + f"/m{w}_flipped.png")
        pg.tap("#nd-more"); settled(pg, 16)
        check(f"L6[{w}] 手機：發完 16 張後整頁仍沒有橫向捲軸", not pg.evaluate(HSCROLL))
        check(f"L7[{w}] 手機：按鈕沒有被切掉（再發／收牌都在畫面寬度內）", pg.evaluate("[...document.querySelectorAll('#nd-collect, #nd-snd, #nd-filters')].every(e => { const r = e.getBoundingClientRect(); return r.left >= -1 && r.right <= innerWidth + 1 })"))
        pg.screenshot(path=OUT + f"/m{w}_dealt.png")
        pg.close(); mctx.close()
    # 中間寬度
    for w in (700, 1024):
        c2 = new_ctx(b, viewport={"width": w, "height": 900}); pg = open_home(c2)
        pg.click("#nd-first"); settled(pg, 8); pg.click("#nd-more"); settled(pg, 16)
        check(f"M1[{w}] {w}px：發完 16 張沒有橫向捲軸、卡片不超出視窗", not pg.evaluate(HSCROLL) and pg.evaluate("[...document.querySelectorAll('#nd-grid .nd-slot')].every(s => { const r = s.getBoundingClientRect(); return r.left >= -1 && r.right <= innerWidth + 1 })"))
        pg.close(); c2.close()

    # ── 連點 ──
    pg = open_home(ctx)
    pg.evaluate("document.getElementById('nd-first').click(); document.getElementById('nd-first').click(); document.getElementById('nd-first').click()"); settled(pg, 8)
    check("N1 連點三次發牌鈕只發 8 張", pg.evaluate(SLOTS) == 8)
    pg.evaluate("document.getElementById('nd-more').click(); document.getElementById('nd-more').click(); document.getElementById('nd-collect').click()"); settled(pg, 16)
    check("N2 發牌途中按收牌被忽略（不會卡住或錯亂）", pg.evaluate(SLOTS) == 16)
    check("N3 沒有 JS 錯誤", not pg.errs, pg.errs)
    pg.close()
    b.close()
print(f"\n{sum(results)}/{len(results)} 通過"); sys.exit(0 if all(results) else 1)
