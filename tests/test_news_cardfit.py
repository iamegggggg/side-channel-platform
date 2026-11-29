"""新聞卡文字有沒有被截斷或溢出（#70）：16 張 × 中英 × 三種寬度。
字型：網站原本從 Google 載入 Noto Sans TC，測試封鎖網路後用本機字型量；沒裝 Noto Sans TC 的電腦數字可能不同。
加 -v 看每張卡的數字。"""
import sys, json
from lib import *
VERB = "-v" in sys.argv
BASE = base()
JS = """() => [...document.querySelectorAll('#nd-grid .nd-card')].map(c => {
  const t = c.querySelector('.nd-title'), f = c.querySelector('.nd-front'), i = c.querySelector('.nd-info'), s = c.querySelector('.nd-src');
  const lh = parseFloat(getComputedStyle(t).lineHeight), tl = Math.round(t.scrollHeight / lh);
  const r = f.getBoundingClientRect(); let over = 0;
  f.querySelectorAll('.nd-top,.nd-art,.nd-title,.nd-src,.nd-stat').forEach(e => { const b = e.getBoundingClientRect(); over = Math.max(over, b.bottom - r.bottom + 6 /* 外框內距 */, 0) });
  const sm = c.querySelector('.nd-stat small'); const fh = c.querySelector('.nd-flip-hint');
  const infoKids = [...i.children]; const last = infoKids[infoKids.length - 1].getBoundingClientRect(), ir = i.getBoundingClientRect();
  return {id: c.dataset.id, titleCut: t.scrollHeight > t.clientHeight + 1, titleLines: tl, frontOver: Math.round(over), frontScroll: f.scrollHeight - f.clientHeight,
          infoScroll: i.scrollHeight - i.clientHeight, infoBtnBottom: Math.round(ir.bottom - last.bottom), statWrap: sm ? Math.round(sm.getBoundingClientRect().height / parseFloat(getComputedStyle(sm).lineHeight || 16)) : 0,
          srcH: Math.round(s.getBoundingClientRect().height), cardH: Math.round(r.height), cardW: Math.round(r.width)} })"""
bad_total = 0
with sync_playwright() as p:
    b = launch(p)
    for lang in ("zh", "en"):
        for (w, h) in ((1440, 900), (1280, 720), (390, 844)):
            ctx = b.new_context(viewport={"width": w, "height": h}); ctx.add_init_script("try{sessionStorage.setItem('sca-tour-done','1');localStorage.setItem('sca-lang','%s')}catch(e){}" % lang)
            pg = ctx.new_page(); pg.goto(BASE); pg.wait_for_selector("#nd"); pg.wait_for_timeout(800)
            pg.emulate_media(reduced_motion="reduce"); pg.reload(); pg.wait_for_selector("#nd"); pg.wait_for_timeout(800)
            pg.evaluate("document.getElementById('nd-first').click()"); pg.wait_for_timeout(500); pg.evaluate("document.getElementById('nd-more').click()"); pg.wait_for_timeout(500)
            rows = pg.evaluate(JS)
            bad = [r for r in rows if r["titleCut"] or r["frontOver"] > 0 or r["frontScroll"] > 1 or r["infoScroll"] > 1 or r["infoBtnBottom"] < 8]
            bad_total += len(bad)
            ok = len(rows) == 16 and not bad
            print(("PASS" if ok else "FAIL") + f" [{lang} {w}x{h}] {len(rows)} 張，卡 {rows[0]['cardW']}×{rows[0]['cardH']}，最多標題 {max(r['titleLines'] for r in rows)} 行，有問題 {len(bad)} 張")
            for r in (rows if VERB else bad): print("   ", {k: v for k, v in r.items() if k not in ("cardH", "cardW")})
            ctx.close()
    b.close()
print("有問題總數", bad_total); sys.exit(1 if bad_total else 0)
