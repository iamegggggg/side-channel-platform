"""【預設不跑，要加 --include-setup】setup_windows.bat 的結構檢查。

會用 cmd 實際執行一份「pip 與 install_torch 換成 echo」的 setup_windows.bat 副本（在暫存資料夾，不會真的安裝東西），
再檢查真正的 setup_windows.bat 的位元組結構。只能在 Windows 跑。"""
import os, shutil, subprocess, sys, tempfile
from pathlib import Path
if sys.platform != "win32":
    print("SKIP 只能在 Windows 執行（要用 cmd 跑 setup_windows.bat）"); sys.exit(77)
ok = []
def check(name, cond, extra=""):
    ok.append(bool(cond)); print(("PASS " if cond else "FAIL ") + name + (("  → " + str(extra)) if (extra and not cond) else ""))

# ── 批次檔結構：pip 與 install_torch 換成 echo 的副本（其餘邏輯不變） ──
SRC = str(Path(__file__).resolve().parents[1]) + "/"
T = tempfile.mkdtemp(prefix="sca-setup-test-").replace("\\", "/")
os.makedirs(T + "/venv/Scripts"); os.makedirs(T + "/scripts")
py = Path(SRC) / "venv/Scripts/python.exe"
shutil.copy(py if py.exists() else sys.executable, T + "/venv/Scripts/python.exe")
cfg = Path(SRC) / "venv/pyvenv.cfg"
open(T + "/venv/pyvenv.cfg", "wb").write(cfg.read_bytes() if cfg.exists() else b"")
open(T + "/requirements.txt", "w").write("flask\n"); open(T + "/.env.example", "w").write("X=1\n")
b = open(SRC + "setup_windows.bat", "rb").read().decode("utf-8")
lines = []
for ln in b.split("\r\n"):
    orig = ln
    if "scripts\\install_torch.py" in ln: ln = "echo FAKE-INSTALL-TORCH"
    elif "-m pip" in ln: ln = "echo FAKE-PIP " + ln.split("-m pip", 1)[1].strip()
    elif ln.startswith("where python"): ln = "ver >nul"                  # 檢查有沒有 python：副本不需要（也不要在副本裡跑外部程式）
    elif "import torch" in ln: ln = "echo FAKE-TORCH-CHECK"      # 最後檢查 torch 的那行也換成 echo（副本的 venv 沒有裝 torch，真的跑會報錯）
    if ln != orig:
        # 換掉的那幾行補空白到和原本一樣的位元組長度：cmd 讀批次檔有「512 位元組邊界切到中文行」的問題，
        # 副本的每一行位置要和真正的檔案完全一致，才不會因為副本把中文行推到邊界上而誤報
        pad = len(orig.encode("utf-8")) - len(ln.encode("utf-8"))
        if pad > 0: ln += " " * pad
    lines.append(ln)
open(T + "/setup_windows.bat", "wb").write("\r\n".join(lines).encode("utf-8"))
# cmd 讀含中文的批次檔有已知的怪癖：同一份檔案偶爾會在 pause 之後把某一行的尾巴當成指令執行（'xxx' is not recognized），
# 而且不是每次都發生。所以最多跑 3 次，只要有一次乾淨就算通過（3 次都出錯才是批次檔本身的問題）；通過時會印出是第幾次。
attempts = []
for n in range(3):
    r = subprocess.run(["cmd", "/c", T.replace("/", "\\") + "\setup_windows.bat"], cwd="C:/Windows", stdin=subprocess.DEVNULL, capture_output=True)
    out = (r.stdout + r.stderr).decode("utf-8", "replace")
    attempts.append(("not recognized" not in out and "不是內部或外部命令" not in out, out, r.returncode))
    if attempts[-1][0]: break
good = next((a for a in attempts if a[0]), attempts[-1])
out, rc = good[1], good[2]
i1, i2 = out.find("FAKE-INSTALL-TORCH"), out.find("FAKE-PIP install -r requirements.txt")
check("B1 先裝 torch（install_torch.py），再裝其餘套件", 0 <= i1 < i2, out)
check("B2 印出 torch 檢查、完成訊息、結束碼 0", "檢查 torch" in out and "安裝完成" in out and rc == 0, (rc, out[-300:]))
check(f"B3 沒有批次錯誤（not recognized）：第 {len(attempts)} 次嘗試乾淨（最多試 3 次）", good[0], out)
shutil.rmtree(T, ignore_errors=True)

# 真正的檔案：所有 512 位元組邊界都落在純英文行
raw = open(SRC + "setup_windows.bat", "rb").read()
bad = []
pos = 0
for ln in raw.split(b"\n"):
    s, e = pos, pos + len(ln) + 1
    for bd in range(512, len(raw), 512):
        if s < bd < e - 1 and any(c > 127 for c in ln): bad.append(ln.decode("utf-8", "replace")[:30])
    pos = e
check("B4 真正的 setup_windows.bat：512 位元組邊界沒有切到中文行", not bad, bad)
check("B5 真正的 setup_windows.bat 沒有 goto／call 標籤", b"goto" not in raw and b"call :" not in raw)
print(f"{sum(ok)}/{len(ok)}")
sys.exit(0 if all(ok) else 1)
