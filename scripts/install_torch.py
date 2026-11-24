"""setup_windows.bat 用：依這台電腦有沒有 NVIDIA 顯示卡，安裝 CUDA 版或 CPU 版 PyTorch。

為什麼要自己裝：pip 預設從 PyPI 抓 torch，Windows 上抓到的是 CPU 版；CPU 版沒有 CUDA，
語言模型語意還原（Llama）會被停用。有 NVIDIA 顯示卡就要從 download.pytorch.org 裝 CUDA 版。

流程：
  1. 沒有 nvidia-smi（沒有 NVIDIA 顯示卡或沒裝驅動）→ 裝 CPU 版
  2. 有 → 讀 nvidia-smi 表頭的 CUDA 版本（驅動最高支援的版本），挑對應的 index（cu128、cu126…）
     安裝 CUDA 版；已經裝了 CPU 版會強制換掉；index 裝不起來就退回 CPU 版
這支腳本不會讓安裝中斷：任何失敗都只印出訊息，結束碼一律 0。

想手動指定 index 可設環境變數 SCA_TORCH_INDEX（例如 cu124 或 cpu）。
要用 venv 的 python 執行：venv\\Scripts\\python.exe scripts\\install_torch.py
"""

import os
import re
import shutil
import subprocess
import sys

INDEX_URL = "https://download.pytorch.org/whl/"

# (驅動支援的最低 CUDA 版本, PyTorch index 名稱)，由新到舊
INDEXES = [
    ((12, 8), "cu128"),
    ((12, 6), "cu126"),
    ((12, 4), "cu124"),
    ((12, 1), "cu121"),
]

SMI_FALLBACKS = [
    r"C:\Windows\System32\nvidia-smi.exe",
    r"C:\Program Files\NVIDIA Corporation\NVSMI\nvidia-smi.exe",
]


def find_nvidia_smi():
    exe = shutil.which("nvidia-smi")
    if exe:
        return exe
    for path in SMI_FALLBACKS:
        if os.path.exists(path):
            return path
    return None


def parse_cuda_version(text):
    """從 nvidia-smi 的輸出取出 (major, minor)；找不到回傳 None。

    表頭在舊驅動寫「CUDA Version: 12.4」，新驅動寫「CUDA UMD Version: 13.3」，兩種都要認。
    """
    m = re.search(r"CUDA[A-Za-z ]*Version:\s*(\d+)\.(\d+)", text or "")
    return (int(m.group(1)), int(m.group(2))) if m else None


def pick(cuda_version):
    """依 CUDA 版本回傳 index 名稱（'cpu' 或 'cuXXX'）。"""
    if not cuda_version:
        return "cpu"
    for minimum, name in INDEXES:
        if cuda_version >= minimum:
            return name
    return "cpu"


def pick_index():
    override = os.environ.get("SCA_TORCH_INDEX", "").strip().lower()
    if override:
        print(f"使用環境變數 SCA_TORCH_INDEX={override}")
        return override
    exe = find_nvidia_smi()
    if not exe:
        print("找不到 nvidia-smi（沒有 NVIDIA 顯示卡，或沒裝驅動），使用 CPU 版 PyTorch。")
        return "cpu"
    try:
        out = subprocess.run([exe], capture_output=True, text=True, timeout=30, errors="replace")
        text = (out.stdout or "") + (out.stderr or "")
    except Exception as e:  # noqa: BLE001
        print(f"執行 nvidia-smi 失敗（{type(e).__name__}: {e}），使用 CPU 版 PyTorch。")
        return "cpu"
    ver = parse_cuda_version(text)
    if not ver:
        print("讀不到 nvidia-smi 的 CUDA 版本，使用 CPU 版 PyTorch。")
        return "cpu"
    name = pick(ver)
    print(f"NVIDIA 驅動支援 CUDA {ver[0]}.{ver[1]}。")
    if name == "cpu":
        print("驅動太舊（需要支援 CUDA 12.1 以上），使用 CPU 版 PyTorch；更新 NVIDIA 驅動後重新執行 setup_windows.bat 即可改裝 CUDA 版。")
    return name


def run_pip(args):
    return subprocess.call([sys.executable, "-m", "pip", *args])


def torch_is_cuda_build():
    """目前環境裡的 torch 是不是 CUDA 版（沒裝 torch 也回傳 False）。"""
    r = subprocess.run([sys.executable, "-c", "import sys, torch; sys.exit(0 if torch.version.cuda else 1)"],
                       capture_output=True)
    return r.returncode == 0


def install_cpu():
    print("安裝 CPU 版 PyTorch ...")
    return run_pip(["install", "torch", "--index-url", INDEX_URL + "cpu"])


def main():
    idx = pick_index()
    if idx != "cpu":
        url = INDEX_URL + idx
        print(f"安裝 CUDA 版 PyTorch：{idx} ...")
        rc = run_pip(["install", "--upgrade", "torch", "--index-url", url])
        if rc == 0 and not torch_is_cuda_build():
            # 已經裝了 CPU 版：版本號相同時 pip 不會換，強制換成 CUDA 版（依賴套件已在，不重裝）
            print("目前的 torch 還是 CPU 版，強制換成 CUDA 版 ...")
            rc = run_pip(["install", "--force-reinstall", "--no-deps", "torch", "--index-url", url])
        if rc == 0:
            return 0
        print("[警告] CUDA 版 PyTorch 安裝失敗，改裝 CPU 版（語言模型語意還原會停用）。")
    install_cpu()
    return 0


if __name__ == "__main__":
    sys.exit(main())
