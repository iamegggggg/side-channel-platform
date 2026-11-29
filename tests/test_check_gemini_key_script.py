"""scripts/check_gemini_key.py 不會印出金鑰（成功、HTTP 錯誤、連線錯誤三種結果都檢查）。
全部用假的網路與假金鑰，不會連到 Google、不會讀 .env。"""
import contextlib, io, os, sys, urllib.error, urllib.request
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
FAKE = "AQ.FakeKey-1234567890-abcdef"
os.environ["GEMINI_API_KEY"] = FAKE
import check_gemini_key as G

ok = []
def check(name, cond, extra=""):
    ok.append(bool(cond)); print(("PASS " if cond else "FAIL ") + name + (("  → " + str(extra)) if (extra and not cond) else ""))

def run(fake_open):
    real = urllib.request.urlopen
    urllib.request.urlopen = fake_open
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf):
            G.main()
    finally:
        urllib.request.urlopen = real
    return buf.getvalue()

class Resp:
    def __init__(self, body): self.body = body
    def read(self): return self.body
    def __enter__(self): return self
    def __exit__(self, *a): return False

out = run(lambda req, timeout=0: Resp(b'{"candidates":[{"content":{"parts":[{"text":"ok"}]}}]}'))
check("成功：輸出沒有金鑰、也沒有金鑰開頭", FAKE not in out and FAKE[:6] not in out and "成功" in out, out)
def http_err(req, timeout=0):
    raise urllib.error.HTTPError(req.full_url, 400, "bad", {}, io.BytesIO(("API key not valid: " + FAKE).encode()))
out = run(http_err)
check("HTTP 錯誤：伺服器訊息帶到金鑰也會被遮掉", FAKE not in out and "***" in out and "HTTP 400" in out, out)
def conn_err(req, timeout=0): raise OSError("cannot reach host with key " + FAKE)
out = run(conn_err)
check("連線錯誤：例外文字帶到金鑰也會被遮掉", FAKE not in out and "***" in out, out)
import re
check("程式碼裡沒有寫死金鑰（金鑰只從環境變數與 .env 讀）", not re.search(r"AIza[0-9A-Za-z_-]{20,}|AQ\.[0-9A-Za-z_-]{20,}", Path(G.__file__).read_text("utf-8")))
print(f"{sum(ok)}/{len(ok)}"); sys.exit(0 if all(ok) else 1)
