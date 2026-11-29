"""首頁「關於我們」（#74）：模組卡已移除、開場白與製作動機文字、字級變數、皮可揮手圖、中英切換、手機沒有橫向捲軸。"""
import os, re, sys
from lib import *
BASE = base()
results = []
def check(name, cond, extra=""):
    results.append(bool(cond)); print(("PASS " if cond else "FAIL ") + name + (("  -> " + str(extra)[:500]) if (extra and not cond) else ""))
CJK = re.compile(r"[一-鿿　-〿！-～]")
HS = "document.documentElement.scrollWidth > document.documentElement.clientWidth + 1"
LEAD_ZH = "我們是資管系的畢業專題團隊。一般人談到資安，想到的是密碼、釣魚信和病毒，但有一種攻擊完全不需要碰你的電腦：旁通道攻擊。它只聽你打字的聲音、看電腦資源怎麼起伏，就能推回你打了什麼、正在看哪類網站。"
BODY_ZH = "研究早就證明這件事做得到，例如用手機錄下打字聲，就能辨識出按了哪些鍵（Harrison 等人，2023）。但這些成果多半停在論文裡，一般人很難想像，更不知道該怎麼防。我們想讓它變得看得見：用你自己的打字聲親手測一次、看懂風險，再開啟防禦，看攻擊者還讀得出多少。"
NOTE = "依競賽規定，成員姓名、學校與指導老師資訊不在此公開。"
INFO = """() => { const c = document.querySelector('.about'); const cs = getComputedStyle(c); const inner = c.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight);
  const q = s => c.querySelector(s); const fs = e => e ? parseFloat(getComputedStyle(e).fontSize) : null; const w = e => e ? e.getBoundingClientRect().width : null;
  const lead = q('.about-lead'), h2 = q('h2'), h3 = q('h3'), ps = [...c.querySelectorAll(':scope > p')];
  return { inner, h2: h2 && h2.textContent.trim(), h3: h3 && h3.textContent.trim(), h3fs: fs(h3), lead: lead && lead.textContent.trim(), leadFs: fs(lead), leadW: w(lead), leadLh: lead && getComputedStyle(lead).lineHeight,
           body: ps[1] && ps[1].textContent.trim(), bodyFs: fs(ps[1]), bodyW: w(ps[1]), note: ps[2] && ps[2].textContent.trim(), noteFs: fs(ps[2]), nps: ps.length,
           pico: !!q('.about-h img.about-pico'), picoLoaded: (q('.about-h img') || {}).naturalWidth > 0, picoSameRow: (() => { const i = q('.about-h img').getBoundingClientRect(), t = h2.getBoundingClientRect(); return Math.abs((i.top + i.bottom) / 2 - (t.top + t.bottom) / 2) < 40 && i.right <= t.left + 2 })(),
           panels: document.querySelectorAll('.v2-panel, .about .grid3').length, aboutText: c.innerText, hs: document.documentElement.scrollWidth > document.documentElement.clientWidth + 1, fsLead: getComputedStyle(document.querySelector('.v2')).getPropertyValue('--fs-lead').trim(), em40: fs(ps[1]) * 40 } }"""
def open_home(b, w, h, lang):
    ctx = b.new_context(viewport={"width": w, "height": h}); ctx.add_init_script("try{sessionStorage.setItem('sca-tour-done','1');localStorage.setItem('sca-lang','%s')}catch(e){}" % lang)
    pg = ctx.new_page(); pg.errs = []; pg.on("pageerror", lambda e: pg.errs.append(str(e)))
    pg.goto(BASE); pg.wait_for_selector(".about"); pg.wait_for_timeout(900)
    hh = pg.evaluate("document.documentElement.scrollHeight")
    for y in range(0, hh, int(h * 0.7)): pg.evaluate("y => window.scrollTo(0, y)", y); pg.wait_for_timeout(120)
    pg.evaluate("document.querySelector('.about').scrollIntoView({block:'center'})"); pg.wait_for_timeout(900)
    return ctx, pg
with sync_playwright() as p:
    b = launch(p)
    for lang in ("zh", "en"):
        for (w, h) in ((1440, 900), (1280, 720), (390, 844), (360, 780), (320, 640)):
            tag = f"[{lang} {w}]"; mobile = w <= 640
            ctx, pg = open_home(b, w, h, lang); i = pg.evaluate(INFO)
            check(f"{tag} 模組卡已移除：沒有 .v2-panel、沒有 .grid3；區塊裡只剩 標題列＋開場白＋小標題＋內文＋註記", i["panels"] == 0 and i["nps"] == 3, (i["panels"], i["nps"]))
            if lang == "zh":
                check(f"{tag} 標題「關於我們」、小標題「製作動機」", i["h2"] == "關於我們" and i["h3"] == "製作動機", (i["h2"], i["h3"]))
                check(f"{tag} 開場白、製作動機內文、註記都和指定文字逐字相同", i["lead"] == LEAD_ZH and i["body"] == BODY_ZH and i["note"] == NOTE)
                check(f"{tag} 沒有舊內容（關於團隊、模組一、模組二、防禦 A、B、C 的卡片說明）", all(x not in i["aboutText"] for x in ("關於團隊", "模組一", "模組二", "防禦 A、B、C", "CNN →", "誘餌按鍵聲")))
            else:
                check(f"{tag} 英文標題 About us／小標題 Why we built this", i["h2"] == "About us" and i["h3"] == "Why we built this", (i["h2"], i["h3"]))
                check(f"{tag} 英文版區塊沒有殘留中文", not CJK.search(i["aboutText"]), CJK.findall(i["aboutText"])[:6])
                check(f"{tag} 英文版：人名與年份沒被翻（Harrison、2023），其餘是英文", "Harrison et al., 2023" in i["body"] and i["lead"].startswith("We are a graduation-project team") and "side-channel attack" in i["lead"], i["body"][:140])
                check(f"{tag} 英文版註記", i["note"].startswith("In line with the competition rules") or "competition" in i["note"], i["note"])
            check(f"{tag} 開場白字級 {i['leadFs']}px（{'手機 20' if mobile else '桌面 24'}），用 --fs-lead 變數（{i['fsLead']}），行高 {i['leadLh']}", i["leadFs"] == (20 if mobile else 24) and i["fsLead"] == ("20px" if mobile else "24px"), i)
            check(f"{tag} 開場白寬度填滿區塊（{i['leadW']:.0f} / {i['inner']:.0f}px；超過 40em＝{i['leadFs'] * 40:.0f}px 的限制）", i["leadW"] >= i["inner"] - 2 and (mobile or i["leadW"] > i["leadFs"] * 40), (i["leadW"], i["inner"]))
            check(f"{tag} 製作動機內文是一般內文字級（{i['bodyFs']}px）、仍限 40em（{i['bodyW']:.0f}px）", i["bodyFs"] == (16 if mobile else 17) and i["bodyW"] <= i["bodyFs"] * 40 + 2, (i["bodyFs"], i["bodyW"]))
            check(f"{tag} 小標題字級 {i['h3fs']}px、註記字級 {i['noteFs']}px（變數）", i["h3fs"] == (19 if mobile else 20) and i["noteFs"] == (13.5 if mobile else 14.5), (i["h3fs"], i["noteFs"]))
            check(f"{tag} 皮可揮手圖在標題旁、載入成功", i["pico"] and i["picoLoaded"] and i["picoSameRow"], i)
            check(f"{tag} 整頁沒有橫向捲軸", not i["hs"])
            if (lang, w) in (("zh", 1280), ("en", 390)):
                pg.screenshot(path=os.path.join(os.path.dirname(os.path.abspath(__file__)), f"about74_{lang}_{w}.png"))
            check(f"{tag} 沒有 JS 錯誤", not pg.errs, pg.errs)
            ctx.close()
    # 中英來回切換
    ctx, pg = open_home(b, 1280, 720, "zh")
    pg.evaluate("window.SCA_setLang('en')"); pg.wait_for_timeout(700); i = pg.evaluate(INFO)
    ok_en = i["h2"] == "About us" and not CJK.search(i["aboutText"])
    pg.evaluate("window.SCA_setLang('zh')"); pg.wait_for_timeout(700); j = pg.evaluate(INFO)
    check("中→英→中：英文版沒有中文，切回後標題、開場白、內文、註記與原文逐字相同", ok_en and j["h2"] == "關於我們" and j["lead"] == LEAD_ZH and j["body"] == BODY_ZH and j["note"] == NOTE, (i["h2"], j["h2"]))
    check("切換語言沒有 JS 錯誤", not pg.errs, pg.errs); ctx.close()
    # 其他字典字串沒被誤刪：偵測頁、防禦頁的模組標題仍有英文
    ctx = b.new_context(viewport={"width": 1280, "height": 900}); ctx.add_init_script("try{sessionStorage.setItem('sca-tour-done','1');localStorage.setItem('sca-lang','en')}catch(e){}")
    pg = ctx.new_page(); pg.goto(BASE + "#detect"); pg.wait_for_timeout(1200)
    d = pg.evaluate("window.SCA_T ? [window.SCA_T('模組一・鍵盤聲學辨識'), window.SCA_T('模組二・資源旁通道辨識')] : null")
    check("保留的字典鍵：模組一・…、模組二・… 仍有英文（偵測頁、防禦頁在用）", d == ["Module 1 · Keyboard acoustic recognition", "Module 2 · Resource side-channel recognition"], d)
    KS = ['關於團隊', '防禦 A、B、C', 'CNN → 模糊字典 → 語言模型，從打字聲還原句子', '從 CPU、記憶體、GPU、網速判斷網站類別', '誘餌按鍵聲、資源掩護雜訊、系統級常駐防護']
    gone = pg.evaluate("ks => ks.map(k => window.SCA_T(k))", KS)
    check("刪掉的字典鍵不再翻譯（SCA_T 原樣回傳）", all(g in (None, k) for g, k in zip(gone, KS)), gone); ctx.close()
    b.close()
print(f"\n{sum(results)}/{len(results)} 通過"); sys.exit(0 if all(results) else 1)
