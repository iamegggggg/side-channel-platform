"""#52 後端 PDF：兩種報告、檔名、標題、中文、特殊字元、錯誤處理、log 不含內容。直接 POST /api/report/pdf。"""
import io, sys, os, json, urllib.request, urllib.error
from lib import *
from pypdf import PdfReader

BASE = base().rstrip("/")
results = []
def check(name, ok, info=""):
    results.append(bool(ok)); print(("PASS " if ok else "FAIL ") + name + ("" if ok else f"   -> {info}"))

def post(payload):
    req = urllib.request.Request(BASE + "/api/report/pdf", data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"}, method="POST")
    try:
        r = urllib.request.urlopen(req, timeout=60); return r.status, dict(r.headers), r.read()
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), e.read()
def text_of(b):
    rd = PdfReader(io.BytesIO(b)); return "\n".join((p.extract_text() or "") for p in rd.pages), rd

KS = {"raw_prediction": "helo wrld", "after_module2": "hello world", "corrected": "hello world", "ground_truth": "hello world", "module2_enabled": True, "module3_enabled": True, "total": 11, "details": [{}] * 11}
WB = {"site": {"label": "Chat", "confidence": 0.91, "all_scores": {"Chat": 0.91, "Search": 0.05, "Video": 0.03, "Game": 0.01}}, "windows": 12, "file": "rec.csv"}
base = {"generated_at": "2026-11-27T10:00:00Z", "keystroke": KS, "website": WB}

# ── 偵測報告
st, h, b = post({**base, "kind": "detect", "actual_site": "Chat"})
check("D1 偵測報告回 200、application/pdf", st == 200 and h.get("Content-Type", "").startswith("application/pdf"), (st, h.get("Content-Type")))
check("D2 檔名 sca_detect_report.pdf", "sca_detect_report.pdf" in h.get("Content-Disposition", ""), h.get("Content-Disposition"))
t, rd = text_of(b)
check("D3 標題「旁通道偵測報告」", "旁通道偵測報告" in t, t[:120])
check("D4 沒有「防禦檢測報告」「檢測時開啟的防禦」字樣", "防禦檢測報告" not in t and "檢測時開啟的防禦" not in t)
check("D5 中文內容正常（鍵盤聲學風險、網站辨識風險、模組一、模組二）；舊的「綜合統整」已被兩塊風險取代（#69）", all(k in t for k in ("鍵盤聲學風險", "網站辨識風險", "模組一", "模組二")) and "綜合統整" not in t, t[:200])
check("D5b 鍵盤聲學風險依字元正確率分級：hello world 對 hello world → 高、100.0%；示範門檻有寫", "100.0%" in t and "高" in t and "示範門檻" in t, t[:300])
check("D6 PDF 中繼資料 title 是偵測報告", (rd.metadata or {}).get("/Title") == "旁通道偵測報告", rd.metadata)
check("D7 選填的實際類別寫進報告（聊天 Chat，猜中）", "聊天 Chat" in t and "猜中" in t, t[-300:])
check("D8 報告沒有任何比較字樣", not any(w in t for w in ("防禦前後", "未防禦時", "有效下降", "比較前後", "再次檢測")))
check("D9 一頁", len(rd.pages) == 1, len(rd.pages))

# ── 防禦檢測報告
st, h, b = post({**base, "kind": "defense", "defense": {"A": True, "B": False}, "actual_site": "Search"})
t, rd = text_of(b)
check("F1 防禦報告 200、檔名 sca_defense_report.pdf", st == 200 and "sca_defense_report.pdf" in h.get("Content-Disposition", ""), (st, h.get("Content-Disposition")))
check("F2 標題「防禦檢測報告」", "防禦檢測報告" in t and "旁通道偵測報告" not in t, t[:120])
check("F3 寫出檢測時開啟的防禦：防禦 A 開・防禦 B 關", "防禦 A 開・防禦 B 關" in t, t[:300])
check("F4 實際類別選 Search 但判斷是 Chat → 猜錯", "搜尋 Search" in t and "猜錯" in t)
check("F5 防禦檢測報告同樣是兩塊風險（鍵盤、網站）加示範門檻，不是前後比較，也沒有「建議搭配防禦機制」", "鍵盤聲學風險" in t and "網站辨識風險" in t and "示範門檻" in t and "建議搭配防禦機制" not in t, t[:300])
check("F6 PDF 中繼資料 title 是防禦檢測報告", (rd.metadata or {}).get("/Title") == "防禦檢測報告", rd.metadata)
st, h, b = post({**base, "kind": "defense", "defense": {"A": False, "B": True}})
t, _ = text_of(b); check("F7 防禦 A 關・B 開", "防禦 A 關・防禦 B 開" in t)
st, h, b = post({**base, "kind": "defense", "defense": {"A": False, "B": False}})
t, _ = text_of(b); check("F8 兩個都關：防禦 A 關・防禦 B 關", "防禦 A 關・防禦 B 關" in t)

# ── 輸入驗證
st, h, b = post({**base, "kind": "defense"})
check("V1 防禦報告沒有 defense → 400", st == 400, st)
st, h, b = post({"kind": "defense", "defense": {"A": True, "B": True}})
check("V2 防禦報告沒有結果 → 400，訊息提到防禦檢測", st == 400 and "防禦檢測" in json.loads(b)["error"], (st, b[:80]))
st, h, b = post({"kind": "detect"})
check("V3 偵測報告沒有結果 → 400，訊息提到偵測", st == 400 and "偵測" in json.loads(b)["error"], (st, b[:80]))
st, h, b = post({**base, "kind": "bogus"})
check("V4 未知 kind 當作 detect（檔名 sca_detect_report.pdf）", st == 200 and "sca_detect_report.pdf" in h.get("Content-Disposition", ""), (st, h.get("Content-Disposition")))
st, h, b = post(base)
check("V5 沒帶 kind 也當作 detect", st == 200 and "sca_detect_report.pdf" in h.get("Content-Disposition", ""))
st, h, b = post({**base, "kind": "detect", "actual_site": "<b>hack</b>"})
t, _ = text_of(b); check("V6 不在白名單的 actual_site 被忽略（不出現在報告）", st == 200 and "hack" not in t and "你選填的實際類別" not in t)
st, h, b = post({**base, "kind": "detect", "actual_site": "skip"})
t, _ = text_of(b); check("V7 actual_site=skip 當作沒選", st == 200 and "你選填的實際類別" not in t)

# ── 特殊字元（兩種報告）
NASTY = "<b>&\"'"
ks2 = {**KS, "raw_prediction": NASTY, "after_module2": NASTY, "corrected": NASTY, "ground_truth": NASTY, "overlap_note": NASTY + " note"}
wb2 = {"site": {"label": NASTY, "confidence": 0.5, "all_scores": {NASTY: 0.6, "Search": 0.3, "Game": 0.1}}, "windows": NASTY, "file": NASTY}
for kind, extra in (("detect", {}), ("defense", {"defense": {"A": True, "B": True}})):
    st, h, b = post({"generated_at": NASTY, "kind": kind, "keystroke": ks2, "website": wb2, **extra})
    ok = st == 200 and b[:4] == b"%PDF"
    check(f"X1 {kind}：輸入含 <b>&\"' 仍能產生 PDF（{st}）", ok, (st, b[:120]))
    if ok:
        t, _ = text_of(b)
        n = t.count(NASTY)
        check(f"X2 {kind}：特殊字元原樣顯示（出現 {n} 次，不是被當成粗體標記吃掉）", n >= 5 and "<b>" in t, t[:300])
# 標籤特殊字元（防禦頁的 defense 只收布林）
st, h, b = post({**base, "kind": "defense", "defense": {"A": "<b>x</b>", "B": 1}})
t, _ = text_of(b); check("X3 defense 欄位不是明確的 True 一律當作關", st == 200 and "防禦 A 關・防禦 B 關" in t, t[:200])

# ── 錯誤處理與 log
MARK = "SECRETMARKER_52_XYZ"
bad = {"kind": "detect", "keystroke": KS, "website": {"site": {"label": "Chat", "all_scores": {"Chat": MARK}}}}
st, h, b = post(bad)
body = b.decode("utf-8", "ignore")
check("E1 內部錯誤回 500，訊息只有例外類別、不含請求內容", st == 500 and MARK not in body and "ValueError" in body, (st, body[:120]))
log = server_log()
check("E2 伺服器 log 有記例外類別與 檔名:行號", "產生 PDF 報告失敗：ValueError（" in log, [l for l in log.splitlines() if "產生 PDF" in l][-2:])
import re
m = re.findall(r"產生 PDF 報告失敗：ValueError（([\w.]+:\d+)）", log)
check("E3 位置格式是「檔名:行號」", bool(m), m)
check("E4 log 不含請求內容（標記字串、辨識文字、使用者輸入）", MARK not in log and "hello world" not in log and NASTY not in log, [l[:100] for l in log.splitlines() if MARK in l or "hello world" in l][:3])
check("E5 log 沒有 traceback", "Traceback (most recent call last)" not in log or "產生 PDF" not in log.split("Traceback")[-1][:300], "")
print(f"\n{sum(results)} passed, {len(results)-sum(results)} failed"); sys.exit(0 if all(results) else 1)
