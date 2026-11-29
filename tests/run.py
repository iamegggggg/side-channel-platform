"""一個指令跑全部測試，或只跑指定的測試。

  python tests/run.py                  跑全部（預設 2 個一起跑，不含安裝腳本測試）
  python tests/run.py about deck       只跑檔名含 about 或 deck 的（test_about.py、test_news_deck.py）
  python tests/run.py -j 4             4 個一起跑
  python tests/run.py --list           列出所有測試與是否預設執行
  python tests/run.py --shots          順便把截圖存到 tests/_out/（預設不存）
  python tests/run.py --repeat 5 i18n  同一支連跑 5 次（查偶發問題用）
  python tests/run.py --include-setup  連 setup_windows.bat 的安裝測試一起跑（會真的執行安裝腳本，只能在 Windows）

也可以直接執行單一檔案：python tests/test_about.py
結束代碼：全部通過 0；有失敗 1；找不到指定的測試 2。
"""
from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

TESTS = Path(__file__).resolve().parent
ROOT = TESTS.parent
SETUP = {"test_setup_windows"}          # 預設不跑（會真的執行 setup_windows.bat）
SKIP_CODE = 77                           # 測試自己回報「略過」的結束代碼
CRASH = re.compile(r"\[CRASH\]|Page crashed|Target crashed|Target page, context or browser has been closed")


def discover():
    return sorted(p for p in TESTS.glob("test_*") if p.suffix in (".py", ".js"))


def pick(files, names):
    if not names:
        return files
    out, missing = [], []
    for n in names:
        n = n.removesuffix(".py").removesuffix(".js").removeprefix("test_")
        hit = [f for f in files if f.stem == f"test_{n}"] or [f for f in files if n in f.stem]
        (out.extend if hit else missing.append)(hit if hit else n)
    if missing:
        print("找不到測試：" + "、".join(missing) + "（python tests/run.py --list 可看全部）")
        sys.exit(2)
    return list(dict.fromkeys(out))


def run_one(f: Path, shots: bool, timeout: int):
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1", SCA_TEST_SHOTS="1" if shots else "0")
    if f.suffix == ".js":
        node = shutil.which("node")
        if not node:
            return {"file": f, "status": "SKIP", "why": "沒有安裝 Node.js", "out": "", "sec": 0.0, "retried": False}
        cmd = [node, str(f)]
    else:
        cmd = [sys.executable, str(f)]
    t0 = time.time()
    retried = False
    for attempt in (1, 2):
        try:
            r = subprocess.run(cmd, cwd=str(ROOT), env=env, capture_output=True, timeout=timeout)
            out = (r.stdout + r.stderr).decode("utf-8", "replace")
            code = r.returncode
        except subprocess.TimeoutExpired as e:
            out = ((e.stdout or b"") + (e.stderr or b"")).decode("utf-8", "replace") + f"\n逾時（{timeout} 秒）"
            code = -1
        if code not in (0, SKIP_CODE) and attempt == 1 and CRASH.search(out):
            retried = True                    # 瀏覽器分頁崩潰：重試一次，並在報告標明
            continue
        break
    st = "SKIP" if code == SKIP_CODE else "PASS" if code == 0 else "FAIL"
    why = ""
    if st == "SKIP":
        m = re.search(r"^SKIP (.*)$", out, re.M)
        why = m.group(1) if m else ""
    return {"file": f, "status": st, "why": why, "out": out, "sec": time.time() - t0, "retried": retried, "crashed": bool(CRASH.search(out))}


def counts(out: str):
    p = len(re.findall(r"^PASS", out, re.M))
    f = len(re.findall(r"^FAIL", out, re.M))
    if not p and not f:                       # 有些測試只印總數：「N passed, M failed」或「N/M」
        m = re.search(r"(\d+) passed, (\d+) failed", out) or re.search(r"(\d+) 通過.*?(\d+) 失敗", out)
        if m:
            return int(m.group(1)), int(m.group(2))
        m = re.search(r"^(\d+)/(\d+)\s*(?:通過)?\s*$", out, re.M)
        if m:
            return int(m.group(1)), int(m.group(2)) - int(m.group(1))
    return p, f


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass
    ap = argparse.ArgumentParser(description="SCA Monitor 測試", add_help=True)
    ap.add_argument("names", nargs="*", help="只跑檔名含這些字的測試（例：about deck）")
    ap.add_argument("-j", "--jobs", type=int, default=2, help="同時跑幾個（預設 2）")
    ap.add_argument("--list", action="store_true", help="列出所有測試")
    ap.add_argument("--shots", action="store_true", help="把截圖存到 tests/_out/")
    ap.add_argument("--repeat", type=int, default=1, help="每個測試連跑幾次")
    ap.add_argument("--include-setup", action="store_true", help="也跑 setup_windows.bat 的安裝測試（會真的執行安裝腳本）")
    ap.add_argument("--timeout", type=int, default=900, help="單一檔案的逾時秒數（預設 900）")
    ap.add_argument("-v", "--verbose", action="store_true", help="通過的測試也印出完整輸出")
    a = ap.parse_args()

    files = discover()
    if a.list:
        for f in files:
            print(f"{f.name:46s}{'（預設不跑，要加 --include-setup）' if f.stem in SETUP else ''}")
        return 0
    chosen = pick(files, a.names)
    if not a.include_setup:
        held = [f for f in chosen if f.stem in SETUP]
        chosen = [f for f in chosen if f.stem not in SETUP]
        if held and a.names:
            print("略過 " + "、".join(f.name for f in held) + "：它會真的執行 setup_windows.bat 的副本，要加 --include-setup 才跑")
        if not chosen:
            return 2
    jobs = [f for f in chosen for _ in range(a.repeat)]
    print(f"執行 {len(jobs)} 個測試（{a.jobs} 個一起跑）……", flush=True)

    t0 = time.time()
    results = []
    with ThreadPoolExecutor(max_workers=max(1, a.jobs)) as ex:
        for r in ex.map(lambda f: run_one(f, a.shots, a.timeout), jobs):
            results.append(r)
            p, f_ = counts(r["out"])
            tag = {"PASS": "通過", "FAIL": "失敗", "SKIP": "略過"}[r["status"]]
            extra = "（崩潰後重試過）" if r["retried"] else ""
            print(f"[{tag}] {r['file'].name:42s} {r['sec']:6.1f}s  {p} 過 {f_} 失敗 {r['why']}{extra}", flush=True)
            if r["status"] == "FAIL" or a.verbose:
                lines = r["out"].rstrip().splitlines()
                if a.verbose:
                    show = lines
                else:
                    show = [l for l in lines if l.startswith(("FAIL", "[CRASH]"))]
                    if "Traceback" in r["out"]:                      # 例外只印最後幾行，不印整串 Playwright 內部堆疊
                        show += ["（程式丟出例外）"] + lines[-6:]
                    elif not show:
                        show = lines[-12:]
                for l in show[:60]:
                    print("    " + l[:300])

    n_pass = sum(r["status"] == "PASS" for r in results)
    n_fail = sum(r["status"] == "FAIL" for r in results)
    n_skip = sum(r["status"] == "SKIP" for r in results)
    total_checks = sum(counts(r["out"])[0] for r in results)
    failed_checks = sum(counts(r["out"])[1] for r in results)
    retried = [r["file"].name for r in results if r["retried"]]
    print(f"\n共 {len(results)} 個檔案：通過 {n_pass}、失敗 {n_fail}、略過 {n_skip}；檢查項目 {total_checks} 過 {failed_checks} 失敗；用時 {time.time() - t0:.0f} 秒")
    if retried:
        print("瀏覽器分頁崩潰後重試過：" + "、".join(retried) + "（請把這個寫進 PR，偶發崩潰要追查）")
    for r in results:
        if r["status"] == "SKIP":
            print(f"  略過 {r['file'].name}：{r['why']}")
    return 1 if n_fail else 0


if __name__ == "__main__":
    sys.exit(main())
