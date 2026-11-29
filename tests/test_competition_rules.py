"""競賽規則（CLAUDE.md「競賽規則」）：商業方案頁以外，畫面上不能出現商品化用語（購買、訂閱、價格、試用、立即下單）。
檢查首頁、偵探遊戲外框、偵測頁、防禦頁、頁首頁尾與皮可常見問題，中文版與英文版各一次。
成員姓名、學校、指導老師不能放：這個沒辦法自動判斷（不知道名字），由 PR 審查人看。"""
import json, re, sys
from lib import *
BASE = base()
results = []
def check(name, cond, extra=""):
    results.append(bool(cond)); print(("PASS " if cond else "FAIL ") + name + (("  -> " + str(extra)[:500]) if (extra and not cond) else ""))

ZH = ["購買", "訂閱", "價格", "試用", "立即下單"]
EN = [r"\bbuy\b", r"\bpurchase", r"\bsubscri", r"\bpric(e|es|ing)\b", r"\btrial\b", r"order now"]
PAGES = ["home", "game", "detect", "defense"]

with sync_playwright() as p:
    b = launch(p)
    for lang in ("zh", "en"):
        ctx = b.new_context(viewport={"width": 1280, "height": 900})
        ctx.add_init_script("try{localStorage.setItem('sca-lang','%s')}catch(e){}" % lang)
        pg = ctx.new_page(); pg.errs = []; pg.on("pageerror", lambda e: pg.errs.append(str(e)))
        for page in PAGES:
            pg.goto(BASE + "#" + page); pg.wait_for_timeout(900)
            # 頁面本身的文字（含隱藏的說明，例如 template 與 details 裡的字）
            txt = pg.evaluate("document.querySelector('.panel.active') ? document.querySelector('.panel.active').textContent : ''")
            txt += " " + pg.evaluate("[...document.querySelectorAll('header.top, footer')].map(e => e.textContent).join(' ')")
            hits = [w for w in ZH if w in txt] if lang == "zh" else [w for w in EN if re.search(w, txt, re.I)]
            check(f"R1 [{lang}] #{page}：沒有商品化用語", not hits, hits)
        ctx.close()
    # 皮可常見問題（所有頁都會出現在聊天面板）
    ctx = b.new_context(); pg = ctx.new_page()
    r = pg.request.get(BASE + "api/chat/faq"); body = r.json() if r.ok else {}
    faq = json.dumps(body, ensure_ascii=False)
    check("R2 皮可常見問題（問題與答案）沒有商品化用語", r.ok and not [w for w in ZH if w in faq], [w for w in ZH if w in faq])
    ctx.close()
    # 商業方案頁本身可以有商品化用語（例外），但導覽選單的名稱是「商業方案」
    ctx = b.new_context(viewport={"width": 1280, "height": 900}); pg = ctx.new_page(); pg.goto(BASE + "#enterprise"); pg.wait_for_timeout(900)
    check("R3 例外：商業方案頁可以有「訂閱」「報價」等字（確認這頁的檢查沒有被誤套用）", "訂閱" in pg.inner_text("#v-enterprise"))
    ctx.close()
    b.close()
print(f"\n{sum(results)} passed, {len(results) - sum(results)} failed"); sys.exit(0 if all(results) else 1)
