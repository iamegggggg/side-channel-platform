"""防禦頁測試共用的模擬回應與輔助函式。"""
import json
from .harness import base

BASE = base()

GT = "the quick brown fox jumps over lazy dogs"      # 40 字
def garble(text, n):                                  # 換掉前 n 個字元（每個換成 #）
    return "".join("#" if i < n else c for i, c in enumerate(text))
def ks(gt=GT, errs=1, n=40, warning=None, no_gt=False):
    final = garble(GT, errs)
    chars = list(GT)
    details = []
    for i in range(n):
        d = {"time": round(i * 0.3, 3), "predicted": chars[i % 40], "confidence": 0.9, "top3": []}
        if not no_gt: d["ground_truth"] = chars[i % 40]; d["correct"] = True
        details.append(d)
    out = {"success": True, "total": n, "raw_prediction": garble(GT, errs + 3), "after_module2": garble(GT, errs + 1), "corrected": final,
           "module2_enabled": True, "module3_enabled": True, "details": details}
    if not no_gt: out["ground_truth"] = GT; out["cnn_accuracy"] = 0.9
    if warning: out["warning"] = warning
    return out
def wb(label="Chat", scores=None):
    scores = scores or {"Search": 0.1, "Video": 0.1, "Chat": 0.7, "Game": 0.1}
    return {"success": True, "file": "x.csv", "windows": 30, "site": {"label": label, "label_raw": label, "id": 0, "confidence": scores[label], "all_scores": scores}, "evidence": []}
def snap(ks_=None, wb_=None, source="record", minutes=1, defense=None):
    d = {"ks": ks_, "wb": wb_, "source": source, "minutes": minutes, "at": 1}
    if defense is not None: d["defense"] = defense
    return d

DEF = {"A": False, "B": False, "intensity": "medium"}
LOG = []
def install_mocks(pg, app_available=True, toggle_fail=None):
    def status(route):
        body = {"A": {"running": DEF["A"]}, "B": {"running": DEF["B"]}}
        if DEF["B"]: body["B"]["intensity"] = DEF["intensity"]; body["B"]["detail"] = {"cpu_percent": 55, "mem_percent": 60}
        route.fulfill(status=200, content_type="application/json", body=json.dumps(body))
    pg.route("**/api/defense/status", status)
    def toggle(route):
        did = route.request.url.rstrip("/").split("/")[-2]
        body = json.loads(route.request.post_data or "{}")
        LOG.append((did, body))
        if toggle_fail:
            route.fulfill(status=500, content_type="application/json", body=json.dumps({"success": False, "error": toggle_fail})); return
        DEF[did] = bool(body.get("enabled"))
        if did == "B" and body.get("enabled"): DEF["intensity"] = body.get("intensity", "medium")
        route.fulfill(status=200, content_type="application/json", body=json.dumps({"success": True, "enabled": DEF[did]}))
    pg.route("**/api/defense/A/toggle", toggle); pg.route("**/api/defense/B/toggle", toggle)
    pg.route("**/api/defense/app-info", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps({"available": app_available, "filename": "SCA-Defense-Setup.exe" if app_available else None})))

def jr(pg, pattern, body, status=200):
    pg.route(pattern, lambda r: r.fulfill(status=status, content_type="application/json", body=json.dumps(body)))

def rec_mocks(pg, ks_body, wb_body, starts=None):
    def wbstart(route):
        if starts is not None: starts.append(json.loads(route.request.post_data or "{}"))
        route.fulfill(status=200, content_type="application/json", body=json.dumps({"success": True, "job_id": "w1"}))
    pg.route("**/api/website/record/start", wbstart)
    jr(pg, "**/api/keystroke/record/start", {"success": True, "job_id": "k1"})
    jr(pg, "**/api/keystroke/record/stop/k1", {"success": True}); jr(pg, "**/api/website/record/stop/w1", {"success": True})
    jr(pg, "**/api/website/record/status/w1", {"success": True, "status": "stopped"})
    jr(pg, "**/api/keystroke/record/predict/k1", ks_body if ks_body is not None else {"success": False, "error": "x"})
    jr(pg, "**/api/website/record/predict/w1", wb_body if wb_body is not None else {"success": False, "error": "x"})

RUN_LBL = "在目前的防禦設定下檢測"
def run_check(pg, seconds=61):
    """按「在目前的防禦設定下檢測」→ 同意 → 跑完整段錄製（假時鐘）→ 等辨識結束"""
    pg.click("#df-run"); pg.wait_for_timeout(400)
    if pg.is_visible("#cs-agree"): pg.click("#cs-agree")
    pg.wait_for_timeout(500)
    pg.clock.run_for(seconds * 1000); pg.wait_for_timeout(300)
    for _ in range(14):
        pg.clock.run_for(1500); pg.wait_for_timeout(250)
        if pg.inner_text("#df-run-lbl") == RUN_LBL and not pg.is_disabled("#df-run"): break

def open_defense(b, state=None, w=1280, h=900, app_available=True, toggle_fail=None, reset_def=True, defense=None, quick=False):
    """打開防禦頁。state（舊測試的寫法 {"before"/"after": snap, "actualSite": …}）：真的用模擬的錄製跑一次檢測，
    讓結果出現在畫面上（#52 起結果不再從瀏覽器儲存空間讀）。回傳 (ctx, pg, errs)。"""
    if reset_def: DEF.update({"A": False, "B": False, "intensity": "medium"})
    if defense: DEF.update(defense)   # 檢測時要先開著的防禦
    LOG.clear()
    narrow = w < 800 and bool(state)   # 手機寬度不能一鍵錄製：先用電腦寬度跑完檢測，再把視窗縮小
    ctx = b.new_context(viewport={"width": 1280 if narrow else w, "height": 900 if narrow else h}, accept_downloads=True)
    pg = ctx.new_page(); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    install_mocks(pg, app_available, toggle_fail)
    pg.clock.install()
    pg.goto(BASE + "#defense"); pg.wait_for_selector("#v-defense", state="attached"); pg.wait_for_timeout(500)
    s = (state or {}).get("after") or (state or {}).get("before")
    if s:
        if s.get("defense"): DEF.update({"A": bool(s["defense"].get("A")), "B": bool(s["defense"].get("B"))})
        pg.reload(); pg.wait_for_selector("#v-defense", state="attached"); pg.wait_for_timeout(500)
        rec_mocks(pg, s.get("ks"), s.get("wb")); run_check(pg)
        pg.wait_for_selector("#df-res >*", timeout=8000); pg.wait_for_timeout(300)
        site = (state or {}).get("actualSiteAfter") or (state or {}).get("actualSite")
        if site and pg.locator(f'#df-res .site-chip[data-site="{site}"]').count():
            pg.click(f'#df-res .site-chip[data-site="{site}"]'); pg.wait_for_timeout(200)
        pg.clock.resume(); pg.wait_for_timeout(1500)   # 數字跳動的動畫在假時鐘下停在一半，恢復後等它跑完
        if narrow: pg.set_viewport_size({"width": w, "height": h}); pg.wait_for_timeout(500)
    return ctx, pg, errs

BAD = ("未防禦時", "有效下降", "差異不大", "看第一次", "看防禦後", "防禦前後", "比較", "再次檢測", "重測", "請先偵測", "分析在偵測頁", "回偵測頁", "第一次")
