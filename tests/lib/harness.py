"""測試共用工具：自己起一台 Flask、啟動瀏覽器（封鎖外部網路）、截圖開關、路徑。

不需要 GPU、模型、.env、網路。
- 伺服器：127.0.0.1 的空閒埠，每個測試檔各起一台，結束時關閉；不會碰 5000 或別人的伺服器。
- 瀏覽器：外部網路一律封鎖（含 Google 字型），API 回應由各測試用 page.route 模擬。
- 截圖：預設不存檔；設環境變數 SCA_TEST_SHOTS=1（run.py --shots）才寫到 tests/_out/。
"""
from __future__ import annotations

import atexit
import os
import re
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]          # 專案根目錄
TESTS = ROOT / "tests"
SHOTS = os.environ.get("SCA_TEST_SHOTS") == "1"
_OUT_ROOT = Path(os.environ.get("SCA_TEST_OUT") or TESTS / "_out")

__all__ = ["server_log", "ROOT", "TESTS", "SHOTS", "base", "launch", "out_dir", "load_prefix", "need_node", "report_fonts", "sync_playwright"]

# 沒有 Playwright 時直接講清楚，不要丟一長串 ImportError
try:
    from playwright.sync_api import sync_playwright
    import playwright.sync_api as _pa
except ImportError:  # pragma: no cover
    print("找不到 playwright。請先：pip install -r tests/requirements.txt，再 playwright install chromium（或安裝 Google Chrome）")
    sys.exit(2)

# ───────────────────────── 伺服器 ─────────────────────────
_server = {"proc": None, "base": None, "log": None}


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _stop_server():
    p = _server["proc"]
    if p and p.poll() is None:
        p.terminate()
        try:
            p.wait(5)
        except subprocess.TimeoutExpired:
            p.kill()
    _server["proc"] = None


def base() -> str:
    """回傳測試伺服器的網址（結尾有 /）。第一次呼叫時才啟動。SCA_TEST_BASE 有設就直接用（除錯用）。"""
    if os.environ.get("SCA_TEST_BASE"):
        return os.environ["SCA_TEST_BASE"].rstrip("/") + "/"
    if _server["base"]:
        return _server["base"]
    port = _free_port()
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1", PORT=str(port))
    # 讓 .env 裡的金鑰不會被載入（load_dotenv 不覆蓋已存在的環境變數），測試才不會碰到真的金鑰或網路
    for k in ("GEMINI_API_KEY", "GOOGLE_API_KEY", "HF_TOKEN", "CHAT_MODEL", "CHAT_MODEL_FALLBACKS"):
        env[k] = ""
    env.pop("SCA_RECORDING_TTL_SEC", None)
    log = tempfile.NamedTemporaryFile("w+b", prefix="sca-test-server-", suffix=".log", delete=False)
    code = f"import app; app.app.run(host='127.0.0.1', port={port}, debug=False, use_reloader=False)"
    kw = {"creationflags": 0x08000000} if os.name == "nt" else {}          # Windows：不要跳出主控台視窗
    proc = subprocess.Popen([sys.executable, "-c", code], cwd=str(ROOT), env=env, stdout=log, stderr=subprocess.STDOUT, **kw)
    _server.update(proc=proc, log=log.name)
    atexit.register(_stop_server)
    url = f"http://127.0.0.1:{port}/"
    for _ in range(120):
        if proc.poll() is not None:
            break
        try:
            with urllib.request.urlopen(url, timeout=2) as r:
                if r.status == 200:
                    _server["base"] = url
                    return url
        except Exception:
            time.sleep(0.5)
    tail = Path(log.name).read_text("utf-8", "replace")[-1500:]
    _stop_server()
    print("測試伺服器沒有起來（要先 pip install -r requirements.txt）：\n" + tail)
    sys.exit(2)


# ───────────────────────── 瀏覽器 ─────────────────────────
_EXTERNAL = re.compile(r"^https?://(?!(127\.0\.0\.1|localhost)([:/]|$))")
_NO_TOUR = "try{sessionStorage.setItem('sca-tour-done','1');localStorage.setItem('sca-tour-done','1')}catch(e){}"
_fonts_reported = False       # False＝還沒檢查；檢查後存 True／False


def _font_dirs():
    home = Path.home()
    if sys.platform == "win32":
        return [Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts", home / "AppData/Local/Microsoft/Windows/Fonts"]
    if sys.platform == "darwin":
        return [Path("/Library/Fonts"), Path("/System/Library/Fonts"), home / "Library/Fonts"]
    return [Path("/usr/share/fonts"), Path("/usr/local/share/fonts"), home / ".fonts", home / ".local/share/fonts"]


def report_fonts() -> bool:
    """版面類測試以 Noto Sans TC 為準。網站原本從 Google 載入，測試封鎖網路後只剩本機字型；沒裝就提醒一次。"""
    global _fonts_reported
    if _fonts_reported is not False:
        return _fonts_reported
    found = False
    for d in _font_dirs():
        try:
            for f in d.rglob("*"):
                n = f.name.lower().replace("-", "").replace("_", "").replace(" ", "")
                if n.startswith(("notosanstc", "notosanscjk", "notosanscjktc")):
                    found = True
                    break
        except OSError:
            pass
        if found:
            break
    if not found:
        print("[提醒] 本機沒找到 Noto Sans TC（或 Noto Sans CJK）。測試不連網，文字寬度會用系統字型量，"
              "卡片、換行、溢位這類版面檢查的結果可能和實際網站不同。", file=sys.stderr)
    _fonts_reported = found
    return found


def _patch_playwright():
    """全部瀏覽器共用的行為：外部網路封鎖、導覽預設不跳、崩潰留紀錄、截圖預設不存檔。"""
    if getattr(_pa, "_sca_patched", False):
        return
    _pa._sca_patched = True
    orig_new_context = _pa.Browser.new_context
    orig_shot = _pa.Page.screenshot

    def watch(page):
        page.on("crash", lambda *_: print(f"[CRASH] 分頁崩潰：{page.url}", flush=True))

    def new_context(self, *a, **k):
        ctx = orig_new_context(self, *a, **k)
        ctx.route(_EXTERNAL, lambda route: route.abort())
        if not getattr(self, "_sca_tour", False):
            ctx.add_init_script(_NO_TOUR)           # 第一次進站會自動播放導覽，遮罩會擋住測試；測導覽本身的檔案用 launch(p, tour=True)
        ctx.on("page", watch)
        return ctx

    def new_page(self, *a, **k):
        return self.new_context(**k).new_page()

    def screenshot(self, *a, **k):
        if k.get("path") and not SHOTS:
            return b""                                  # 沒開 --shots：不截圖、不寫檔
        if k.get("path"):
            Path(k["path"]).parent.mkdir(parents=True, exist_ok=True)
        return orig_shot(self, *a, **k)

    _pa.Browser.new_context = new_context
    _pa.Browser.new_page = new_page
    _pa.Page.screenshot = screenshot


def launch(p, tour=False, **kw):
    """啟動瀏覽器：先用本機 Google Chrome，沒有就用 Playwright 內建 Chromium（playwright install chromium）。"""
    _patch_playwright()
    report_fonts()
    kw.setdefault("headless", os.environ.get("SCA_TEST_HEADED") != "1")
    want = os.environ.get("SCA_TEST_CHANNEL")
    tries = [want] if want else ["chrome", None]
    err = None
    for ch in tries:
        try:
            b = p.chromium.launch(**({"channel": ch} if ch and ch != "chromium" else {}), **kw)
            b._sca_tour = tour
            return b
        except Exception as e:  # noqa: BLE001
            err = e
    print("找不到可用的瀏覽器：請安裝 Google Chrome，或執行 playwright install chromium。\n" + str(err)[:300])
    sys.exit(2)


def server_log() -> str:
    """測試伺服器到目前為止的輸出（請求紀錄與 log）。用 SCA_TEST_BASE 連外部伺服器時沒有這份紀錄。"""
    if not _server["log"]:
        print("SKIP 這個檢查要讀自己啟動的伺服器 log（沒有設 SCA_TEST_BASE）")
        sys.exit(77)
    return Path(_server["log"]).read_text("utf-8", "replace")


def out_dir(name: str) -> str:
    """截圖資料夾（只有 --shots 才會真的建立與寫入）。"""
    d = _OUT_ROOT / name
    if SHOTS:
        d.mkdir(parents=True, exist_ok=True)
    return str(d)


def load_prefix(name: str) -> dict:
    """取共用的模擬資料與輔助函式（lib/<name>_fx.py），回傳可用 D["ks"] 取用的 dict。"""
    import importlib
    m = importlib.import_module(f"lib.{name}_fx")
    return dict(vars(m))


def need_node() -> str:
    import shutil
    n = shutil.which("node")
    if not n:
        print("SKIP 沒有安裝 Node.js，略過")
        sys.exit(77)
    return n
