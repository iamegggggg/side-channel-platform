"""首頁「關於我們」的響應式版面、原文、翻譯與皮可插圖。"""
import re
import sys
from pathlib import Path

from lib import SHOTS, base, launch, out_dir, sync_playwright

BASE = base()
SHOT_VIEWPORTS = ((1440, 900), (1100, 900), (900, 900), (760, 900), (390, 844))
VIEWPORTS = SHOT_VIEWPORTS + ((1280, 720), (899, 900), (360, 780), (320, 640))
results = []


def check(name, cond, extra=""):
    results.append(bool(cond))
    print(("PASS " if cond else "FAIL ") + name + (("  -> " + str(extra)[:500]) if (extra and not cond) else ""))


CJK = re.compile(r"[一-鿿　-〿！-～]")
LEAD_ZH = "我們是資管系的畢業專題團隊。一般人談到資安，想到的是密碼、釣魚信和病毒，但有一種攻擊完全不需要碰你的電腦：旁通道攻擊。它只聽你打字的聲音、看電腦資源怎麼起伏，就能推回你打了什麼、正在看哪類網站。"
BODY_ZH = "研究早就證明這件事做得到，例如用手機錄下打字聲，就能辨識出按了哪些鍵（Harrison 等人，2023）。但這些成果多半停在論文裡，一般人很難想像，更不知道該怎麼防。我們想讓它變得看得見：用你自己的打字聲親手測一次、看懂風險，再開啟防禦，看攻擊者還讀得出多少。"
NOTE = "依競賽規定，成員姓名、學校與指導老師資訊不在此公開。"
COPY_ZH = ["關於我們", LEAD_ZH, "製作動機", BODY_ZH, NOTE]
COPY_EN = [
    "About us",
    "We are a graduation-project team from the Information Management department. When most people think of cybersecurity, "
    "they think of passwords, phishing emails and viruses — but there is a kind of attack that never touches your computer: "
    "the side-channel attack. It only listens to the sound of your typing and watches how your computer's resources rise and "
    "fall, and from that it can work out what you typed and what kind of website you are on.",
    "Why we built this",
    "Research has long shown this is possible — for example, recording typing with a phone is enough to identify which keys "
    "were pressed (Harrison et al., 2023). But most of these results stay inside papers; ordinary people find them hard to "
    "picture, and even harder to defend against. We want to make it visible: test it yourself with your own typing, understand "
    "the risk, then turn on a defense and see how much an attacker can still read.",
    "Per competition rules, member names, school and advisor are not disclosed here.",
]
ABOUT = "#v-home .about"
INFO = """about => {
    const q = selector => about.querySelector(selector);
    const grid = q(':scope > .about-grid');
    const intro = q('.about-grid > .about-intro');
    const card = q('.about-grid > .about-motivation');
    const h2 = q('.about-intro > .about-h > h2');
    const lead = q('.about-intro > .about-lead');
    const h3 = q('.about-motivation > h3');
    const body = q('.about-motivation > p');
    const note = q(':scope > p.muted');
    const pico = q('.about-h > img.about-pico');
    if (![grid, intro, card, h2, lead, h3, body, note, pico].every(Boolean)) return null;

    const copy = [h2, lead, h3, body, note];
    const box = el => el.getBoundingClientRect();
    const gridBox = box(grid), introBox = box(intro), cardBox = box(card), noteBox = box(note);
    const picoBox = box(pico), titleBox = box(h2);
    const style = getComputedStyle;
    const font = el => style(el).fontSize;
    const token = name => style(about).getPropertyValue(name).trim();
    const gridStyle = style(grid);
    const root = document.documentElement;
    const near = (a, b) => Math.abs(a - b) <= 1;
    const sameWidth = (a, b) => near(a.left, b.left) && near(a.right, b.right);

    // 改變變數來確認卡片背景與小標字級實際跟著 token 變化。
    about.style.setProperty('--surface-2', 'rgb(11, 22, 33)');
    about.style.setProperty('--fs-tag', '15px');
    const cardUsesSurface = style(card).backgroundColor === 'rgb(11, 22, 33)';
    const headingUsesTag = font(h3) === '15px';
    about.style.removeProperty('--surface-2');
    about.style.removeProperty('--fs-tag');

    return {
        text: copy.map(el => el.textContent),
        singleTextNodes: copy.every(el => el.childNodes.length === 1 && el.firstChild.nodeType === Node.TEXT_NODE),
        aboutText: about.innerText,
        panels: document.querySelectorAll('.v2-panel, .about .grid3').length,
        gridDisplay: gridStyle.display,
        tracks: gridStyle.gridTemplateColumns.split(' ').length,
        gap: gridStyle.columnGap,
        ordered: grid.firstElementChild === intro && intro.nextElementSibling === card &&
            lead.previousElementSibling === h2.parentElement && h3.nextElementSibling === body,
        twoColumns: near(introBox.top, cardBox.top) && near(cardBox.left - introBox.right, 24) &&
            near(introBox.width, cardBox.width * 1.15),
        stacked: cardBox.top >= introBox.bottom && sameWidth(introBox, cardBox),
        noteBelow: grid.nextElementSibling === note && noteBox.top >= Math.max(introBox.bottom, cardBox.bottom) &&
            sameWidth(noteBox, gridBox),
        alignedAtStart: style(card).alignSelf === 'start',
        cardUsesSurface,
        rounded: style(card).borderTopLeftRadius === token('--r'),
        headingUsesTag: headingUsesTag && font(h3) === token('--fs-tag'),
        headingEyebrow: Number(style(h3).fontWeight) >= 700 && parseFloat(style(h3).letterSpacing) > 0,
        leadFont: font(lead) === token('--fs-lead'),
        bodyFont: font(body) === token('--fs-body'),
        noteFont: font(note) === token('--fs-note'),
        picoNextToTitle: pico.naturalWidth > 0 && picoBox.right <= titleBox.left + 2 &&
            Math.abs((picoBox.top + picoBox.bottom - titleBox.top - titleBox.bottom) / 2) < 40,
        overflow: root.scrollWidth > root.clientWidth + 1 || about.scrollWidth > about.clientWidth + 1,
    };
}"""


def open_home(b, w, h, lang):
    ctx = b.new_context(viewport={"width": w, "height": h}, reduced_motion="reduce")
    pg = ctx.new_page()
    pg.errs = []
    pg.on("pageerror", lambda e: pg.errs.append(str(e)))
    pg.goto(BASE + f"?lang={lang}#home")
    pg.locator(ABOUT).wait_for()
    pg.evaluate("document.fonts.ready.then(() => null)")
    return ctx, pg


with sync_playwright() as p:
    b = launch(p)
    for lang in ("zh", "en"):
        for w, h in VIEWPORTS:
            tag = f"[{lang} {w}]"
            ctx, pg = open_home(b, w, h, lang)
            about = pg.locator(ABOUT)
            i = about.evaluate(INFO)
            check(f"{tag} 標題、開場白、製作動機及註記都在指定區塊", i and i["ordered"])
            if i is None:
                ctx.close()
                continue
            check(f"{tag} 五處原有文案各自維持單一文字節點", i["singleTextNodes"])
            check(f"{tag} 模組卡已移除", i["panels"] == 0)
            if lang == "zh":
                check(f"{tag} 五處中文與原文逐字相同，包含 Harrison 等人，2023", i["text"] == COPY_ZH, i["text"])
                check(f"{tag} 沒有舊內容（關於團隊、模組一、模組二、防禦 A、B、C 的卡片說明）", all(x not in i["aboutText"] for x in ("關於團隊", "模組一", "模組二", "防禦 A、B、C", "CNN →", "誘餌按鍵聲")))
            else:
                check(f"{tag} 五處文字都有原有的英文譯文，包含 Harrison et al., 2023", i["text"] == COPY_EN, i["text"])
                check(f"{tag} 英文版區塊沒有殘留中文", not CJK.search(i["aboutText"]), CJK.findall(i["aboutText"])[:6])
            if w >= 900:
                check(f"{tag} 左右兩欄比例 1.15:1、欄距 24px", i["gridDisplay"] == "grid" and i["tracks"] == 2 and i["gap"] == "24px" and i["twoColumns"], i)
            else:
                check(f"{tag} 開場白在上、製作動機在下", i["gridDisplay"] == "grid" and i["tracks"] == 1 and i["stacked"], i)
            check(f"{tag} 註記在 grid 下方且跨整個區塊", i["noteBelow"])
            check(f"{tag} 製作動機卡片用 --surface-2、既有圓角、靠上對齊", i["cardUsesSurface"] and i["rounded"] and i["alignedAtStart"])
            check(f"{tag} 小標使用 --fs-tag，粗體且加字距", i["headingUsesTag"] and i["headingEyebrow"])
            check(f"{tag} 開場白、內文、註記各使用對應字級變數", i["leadFont"] and i["bodyFont"] and i["noteFont"])
            check(f"{tag} 皮可揮手圖在標題旁、載入成功", i["picoNextToTitle"])
            check(f"{tag} 區塊及整頁沒有橫向捲軸", not i["overflow"])
            if SHOTS and (w, h) in SHOT_VIEWPORTS:
                clip = about.evaluate("""el => {
                    const {top, height} = el.getBoundingClientRect();
                    return {x: 0, y: Math.floor(top + scrollY) - 20, width: innerWidth, height: Math.ceil(height) + 40};
                }""")
                pg.screenshot(path=Path(out_dir("about-layout")) / f"about-{lang}-{w}.png", full_page=True, clip=clip)
            check(f"{tag} 沒有 JS 錯誤", not pg.errs, pg.errs)
            ctx.close()
    # 中英來回切換
    ctx, pg = open_home(b, 1280, 720, "zh")
    about = pg.locator(ABOUT)
    pg.evaluate("window.SCA_setLang('en')")
    i = about.evaluate(INFO)
    pg.evaluate("window.SCA_setLang('zh')")
    j = about.evaluate(INFO)
    check("中→英→中：五處文字譯成英文，切回後與原文逐字相同", i and j and i["text"] == COPY_EN and j["text"] == COPY_ZH)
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
