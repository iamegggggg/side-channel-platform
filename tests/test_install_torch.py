"""scripts/install_torch.py 的邏輯：怎麼挑 torch 版本、失敗時怎麼退回 CPU 版。只跑純函式，不會真的 pip install。"""
import os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import install_torch as P

ok = []
def check(name, cond, extra=""):
    ok.append(bool(cond)); print(("PASS " if cond else "FAIL ") + name + (("  → " + str(extra)) if (extra and not cond) else ""))

OLD = "| NVIDIA-SMI 551.61                 Driver Version: 551.61         CUDA Version: {v}     |"
NEW = "| NVIDIA-SMI 610.88                 KMD Version: 610.88        CUDA UMD Version: {v}     |"
for v, exp in [("13.3", "cu128"), ("12.8", "cu128"), ("12.7", "cu126"), ("12.6", "cu126"), ("12.4", "cu124"),
               ("12.2", "cu121"), ("12.1", "cu121"), ("12.0", "cpu"), ("11.8", "cpu")]:
    for fmt, label in ((OLD, "舊表頭"), (NEW, "新表頭")):
        got = P.pick(P.parse_cuda_version(fmt.format(v=v)))
        check(f"P1 {label} CUDA {v} → {exp}", got == exp, got)
check("P2 讀不到版本 → cpu", P.pick(P.parse_cuda_version("NVIDIA-SMI has failed")) == "cpu")
check("P3 空輸出／None → cpu", P.pick(P.parse_cuda_version("")) == "cpu" and P.pick(None) == "cpu")
check("P4 Driver Version 不會被誤認成 CUDA 版本", P.parse_cuda_version("Driver Version: 551.61") is None)

# ── 本機的 nvidia-smi（每台電腦不同，只檢查結果是合法的版本）──
os.environ.pop("SCA_TORCH_INDEX", None)
idx = P.pick_index()
check("R1 本機挑到的版本是 cpu／cu121／cu124／cu126／cu128 其中之一", idx in ("cpu", "cu121", "cu124", "cu126", "cu128"), idx)
os.environ["SCA_TORCH_INDEX"] = "cu124"
check("R2 SCA_TORCH_INDEX 可以手動指定", P.pick_index() == "cu124")
os.environ.pop("SCA_TORCH_INDEX", None)

# ── main() 流程：把 pip 與 torch 檢查換成假的 ──
calls = []
def fake(idx_, pip_results, cuda_build_seq):
    calls.clear()
    P.pick_index = lambda: idx_
    it = iter(pip_results)
    P.run_pip = lambda args: (calls.append(args), next(it))[1]
    seq = iter(cuda_build_seq)
    P.torch_is_cuda_build = lambda: next(seq)

def urls():
    return [a[a.index("--index-url") + 1].rsplit("/", 1)[-1] for a in calls]

fake("cpu", [0], [])
check("M1 cpu：只裝 CPU 版一次", P.main() == 0 and urls() == ["cpu"], calls)
fake("cu126", [0], [True])
check("M2 cu126：裝一次，已是 CUDA 版就結束", P.main() == 0 and urls() == ["cu126"] and "--force-reinstall" not in calls[0], calls)
fake("cu126", [0, 0], [False])
P.main()
check("M3 裝完還是 CPU 版：強制重裝 CUDA 版（--force-reinstall --no-deps），不退回 CPU",
      urls() == ["cu126", "cu126"] and "--force-reinstall" in calls[1] and "--no-deps" in calls[1], calls)
fake("cu126", [1, 0], [])
rc = P.main()
check("M4 CUDA 版裝失敗：退回 CPU 版，結束碼 0", rc == 0 and urls() == ["cu126", "cpu"], calls)
fake("cu126", [0, 1, 0], [False])
rc = P.main()
check("M5 強制重裝也失敗：退回 CPU 版", rc == 0 and urls() == ["cu126", "cu126", "cpu"], calls)
print(f"{sum(ok)}/{len(ok)}")
sys.exit(0 if all(ok) else 1)
