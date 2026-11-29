"""偵測頁測試共用的模擬回應與輔助函式（欄位照真實的 pipeline 回傳）。"""
import json
from .harness import base

BASE = base()

# ── 模擬後端回應（欄位照真實的 pipeline 回傳）──
def ks(gt=None, n=12, raw="hxllo wprld", fz="hallo world", final="hello world", warning=None, m3=True):
    chars = list(gt or (final + "xxxxxxxxxxxx")[:n])
    details = []
    for i in range(n):
        d = {"time": round(i * 0.3, 3), "predicted": chars[i % len(chars)], "confidence": 0.9, "top3": []}
        if gt is not None:
            d["ground_truth"] = chars[i % len(chars)]; d["correct"] = True
        details.append(d)
    out = {"success": True, "total": n, "raw_prediction": raw, "after_module2": fz, "corrected": final,
           "module2_enabled": True, "module3_enabled": m3, "details": details}
    if gt is not None:
        out["ground_truth"] = gt; out["cnn_accuracy"] = 0.9
    if warning: out["warning"] = warning
    return out
def wb(label="Game", scores=None):
    scores = scores or {"Search": 0.1, "Video": 0.1, "Chat": 0.2, "Game": 0.6}
    return {"success": True, "file": "x.csv", "windows": 30,
            "site": {"label": label, "label_raw": label, "id": 0, "confidence": scores[label], "all_scores": scores},
            "evidence": []}

WAV = {"name": "a.wav", "mimeType": "audio/wav", "buffer": b"RIFF$\x00\x00\x00WAVEfmt "}
EVENTS = {"name": "ev.csv", "mimeType": "text/csv", "buffer": b"seconds_elapsed,key\n0.5,h\n0.8,e\n1.1,l\n1.4,l\n1.7,o\n"}
WBCSV = {"name": "res.csv", "mimeType": "text/csv", "buffer": b"Time,CPU Total,CPU Package,Memory Used,Memory,GPU Core,GPU Power,Upload Speed,Download Speed\n1,2,3,4,5,6,7,8,9\n"}

def json_route(pg, pattern, body, status=200, counter=None):
    def h(route):
        if counter is not None: counter.append(route.request.url)
        route.fulfill(status=status, content_type="application/json", body=json.dumps(body))
    pg.route(pattern, h)

def fresh(b, w=1280, h=900, clock=False):
    ctx = b.new_context(viewport={"width": w, "height": h}, accept_downloads=True)
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    if clock: pg.clock.install()
    pg.goto(BASE + "#detect"); pg.wait_for_selector("#dz")
    return ctx, pg, errs

def run_and_wait(pg):
    pg.click("#dt-run"); pg.wait_for_function("!document.querySelector('#dt-run').disabled", timeout=8000)
    pg.wait_for_timeout(1200)   # 數字跳動約 0.9 秒，等它結束再讀
