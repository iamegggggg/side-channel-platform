"""
resource_padding.py
====================
模組2(資源側通道網站辨識)防禦機制:資源使用填充(Resource Padding)

核心概念
--------
攻擊模型(models/website)是靠 CPU / 記憶體 / GPU / 網速的「使用模式」來分類
目前在用哪個網站/App。防禦的做法不是隱藏數值本身(做不到,OS 本來就會回報這些
數值),而是在背景故意製造「隨機、非週期性」的假負載,把真實使用模式蓋掉、
拉平不同網站之間的特徵差異,讓分類模型的準確率下降。

設計上的兩個關鍵
----------------
1. 非週期性(non-periodic):如果填充是固定週期觸發(例如每 2 秒一次),攻擊者
   對時間序列做 FFT 頻譜分析就能把這個規律訊號濾掉,防禦等於沒做。所以這裡
   所有的觸發間隔都是從指數分布/均勻分布隨機抽樣,沒有固定週期。
2. 強度可調(intensity levels):填充太弱蓋不住特徵,太強電腦會變卡、甚至
   讓使用者自己的使用體驗也被列進特徵裡失真。提供 low / medium / high 三檔,
   可依照當下裝置效能與可接受的效能損耗自行選擇。

使用方式
--------
CLI:
    python resource_padding.py --intensity medium --duration 60 --components cpu,mem,net

當作函式庫掛進 recorder.py:
    from resource_padding import ResourceDefense
    defense = ResourceDefense(intensity="medium", components=["cpu", "mem", "net"])
    defense.start()
    ... 這裡是原本 recorder.py 錄製 CSV 的邏輯 ...
    defense.stop()

依賴
----
必要:psutil(專案本身就已經在用)
選用:requests(沒裝的話 NetworkPadder 會自動退回 urllib)
選用:torch(沒裝或沒有 CUDA 的話 GPU 填充會自動略過,不會報錯)
"""

from __future__ import annotations

import argparse
import multiprocessing as mp
import random
import threading
import time
import urllib.request
from dataclasses import dataclass, field
from typing import Optional

try:
    import psutil
except ImportError:  # pragma: no cover
    psutil = None


# ---------------------------------------------------------------------------
# 強度設定
# ---------------------------------------------------------------------------

@dataclass
class IntensityProfile:
    # CPU:burst = 忙碌時間(秒), idle = 休息時間(秒),都是 (min, max) 範圍
    cpu_burst: tuple
    cpu_idle: tuple
    cpu_workers: int  # 使用幾個 process 製造 CPU 負載

    # 記憶體:每次配置大小 MB 範圍,持有時間秒範圍,配置間隔秒範圍
    mem_alloc_mb: tuple
    mem_hold: tuple
    mem_interval: tuple

    # 網路:每次假封包大小 KB 範圍,間隔秒範圍
    net_payload_kb: tuple
    net_interval: tuple

    # GPU(選用):每次矩陣運算的間隔秒範圍、矩陣大小
    gpu_interval: tuple
    gpu_matrix_size: int


INTENSITY_PROFILES = {
    "low": IntensityProfile(
        cpu_burst=(0.1, 0.4), cpu_idle=(1.5, 4.0), cpu_workers=1,
        mem_alloc_mb=(1, 8), mem_hold=(1.0, 3.0), mem_interval=(2.0, 5.0),
        net_payload_kb=(1, 5), net_interval=(3.0, 8.0),
        gpu_interval=(3.0, 6.0), gpu_matrix_size=512,
    ),
    "medium": IntensityProfile(
        cpu_burst=(0.2, 0.8), cpu_idle=(0.6, 2.0),
        cpu_workers=max(1, (mp.cpu_count() or 2) // 2),
        mem_alloc_mb=(5, 25), mem_hold=(0.5, 2.0), mem_interval=(1.0, 3.0),
        net_payload_kb=(5, 20), net_interval=(1.0, 4.0),
        gpu_interval=(1.5, 3.5), gpu_matrix_size=1024,
    ),
    "high": IntensityProfile(
        cpu_burst=(0.5, 1.8), cpu_idle=(0.2, 1.0),
        cpu_workers=max(1, (mp.cpu_count() or 2) - 1),
        mem_alloc_mb=(10, 50), mem_hold=(0.3, 1.5), mem_interval=(0.5, 2.0),
        net_payload_kb=(10, 50), net_interval=(0.5, 2.0),
        gpu_interval=(0.5, 1.5), gpu_matrix_size=2048,
    ),
}


# ---------------------------------------------------------------------------
# CPU 填充:多個 process 隨機忙碌/休息,避免 GIL 限制在單核心
# ---------------------------------------------------------------------------

def _cpu_worker(stop_event: "mp.synchronize.Event", burst: tuple, idle: tuple, seed: int):
    rng = random.Random(seed)
    x = 0.0001
    while not stop_event.is_set():
        burst_dur = rng.uniform(*burst)
        end_time = time.time() + burst_dur
        # 忙碌迴圈:純運算,製造 CPU 使用率
        while time.time() < end_time:
            x = (x * 1.0000001 + 1.0) % 99991
        idle_dur = rng.uniform(*idle)
        stop_event.wait(idle_dur)


class CPUPadder:
    def __init__(self, profile: IntensityProfile):
        self.profile = profile
        self._stop_event = mp.Event()
        self._procs: list[mp.Process] = []

    def start(self):
        for i in range(self.profile.cpu_workers):
            p = mp.Process(
                target=_cpu_worker,
                args=(self._stop_event, self.profile.cpu_burst, self.profile.cpu_idle,
                      random.randint(0, 2**31 - 1) + i),
                daemon=True,
            )
            p.start()
            self._procs.append(p)

    def stop(self):
        self._stop_event.set()
        for p in self._procs:
            p.join(timeout=2)
            if p.is_alive():
                p.terminate()
        self._procs.clear()


# ---------------------------------------------------------------------------
# 記憶體填充:隨機配置/釋放區塊,製造記憶體使用量的雜訊
# ---------------------------------------------------------------------------

class MemoryPadder:
    def __init__(self, profile: IntensityProfile):
        self.profile = profile
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None

    def _run(self):
        rng = random.Random()
        blocks = []
        while not self._stop_event.is_set():
            size_mb = rng.uniform(*self.profile.mem_alloc_mb)
            block = bytearray(int(size_mb * 1024 * 1024))
            # 稍微觸碰記憶體,避免被 OS 用 lazy allocation 而沒有實際佔用
            for j in range(0, len(block), 4096):
                block[j] = 1
            blocks.append(block)

            hold = rng.uniform(*self.profile.mem_hold)
            self._stop_event.wait(hold)

            # 釋放掉,製造記憶體用量的起伏而不是持續往上疊
            if blocks:
                blocks.pop(0)

            interval = rng.uniform(*self.profile.mem_interval)
            self._stop_event.wait(interval)
        blocks.clear()

    def start(self):
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self):
        self._stop_event.set()
        if self._thread:
            self._thread.join(timeout=2)


# ---------------------------------------------------------------------------
# 網路填充:隨機大小/間隔的掩護流量(cover traffic)
# ---------------------------------------------------------------------------

class NetworkPadder:
    """
    預設打向一組常見的『中性』端點(例如自己的 loopback 或公開的測速/佔位服務)。
    強烈建議改成你自己可控的伺服器端點,避免對第三方服務造成不必要負擔,
    也避免流量特徵被辨識成「明顯的填充流量」而被過濾掉。
    """

    DEFAULT_TARGETS = [
        "https://www.google.com/generate_204",  # 幾乎無回應內容,常見於連線偵測用途
    ]

    def __init__(self, profile: IntensityProfile, targets: Optional[list] = None):
        self.profile = profile
        self.targets = targets or self.DEFAULT_TARGETS
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        try:
            import requests  # noqa: F401
            self._use_requests = True
        except ImportError:
            self._use_requests = False

    def _send_once(self, size_kb: float):
        url = random.choice(self.targets)
        payload = b"0" * int(size_kb * 1024)
        try:
            if self._use_requests:
                import requests
                requests.post(url, data=payload, timeout=3)
            else:
                req = urllib.request.Request(url, data=payload, method="POST")
                urllib.request.urlopen(req, timeout=3)
        except Exception:
            # 掩護流量失敗不影響主流程,吃掉例外即可(離線環境、防火牆等情況常見)
            pass

    def _run(self):
        rng = random.Random()
        while not self._stop_event.is_set():
            size_kb = rng.uniform(*self.profile.net_payload_kb)
            threading.Thread(target=self._send_once, args=(size_kb,), daemon=True).start()
            interval = rng.uniform(*self.profile.net_interval)
            self._stop_event.wait(interval)

    def start(self):
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self):
        self._stop_event.set()
        if self._thread:
            self._thread.join(timeout=2)


# ---------------------------------------------------------------------------
# GPU 填充(選用):有 CUDA 才啟用,沒有就自動跳過不報錯
# ---------------------------------------------------------------------------

class GPUPadder:
    def __init__(self, profile: IntensityProfile):
        self.profile = profile
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._available = False
        try:
            import torch
            self._available = torch.cuda.is_available()
            self._torch = torch
        except ImportError:
            self._available = False

    def _run(self):
        rng = random.Random()
        n = self.profile.gpu_matrix_size
        while not self._stop_event.is_set():
            a = self._torch.rand((n, n), device="cuda")
            b = self._torch.rand((n, n), device="cuda")
            _ = a @ b
            self._torch.cuda.synchronize()
            del a, b
            interval = rng.uniform(*self.profile.gpu_interval)
            self._stop_event.wait(interval)

    def start(self):
        if not self._available:
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self):
        self._stop_event.set()
        if self._thread:
            self._thread.join(timeout=2)


# ---------------------------------------------------------------------------
# 統一控制介面
# ---------------------------------------------------------------------------

class ResourceDefense:
    COMPONENT_MAP = {
        "cpu": CPUPadder,
        "mem": MemoryPadder,
        "net": NetworkPadder,
        "gpu": GPUPadder,
    }

    def __init__(self, intensity: str = "medium", components: Optional[list] = None,
                 net_targets: Optional[list] = None):
        if intensity not in INTENSITY_PROFILES:
            raise ValueError(f"intensity 必須是 {list(INTENSITY_PROFILES)} 之一")
        self.intensity = intensity
        self.profile = INTENSITY_PROFILES[intensity]
        self.components = components or ["cpu", "mem", "net"]
        self._padders = {}
        for name in self.components:
            if name not in self.COMPONENT_MAP:
                raise ValueError(f"不支援的元件: {name}")
            if name == "net":
                self._padders[name] = NetworkPadder(self.profile, targets=net_targets)
            else:
                self._padders[name] = self.COMPONENT_MAP[name](self.profile)

    def start(self):
        for name, padder in self._padders.items():
            padder.start()
        return self

    def stop(self):
        for padder in self._padders.values():
            padder.stop()

    def status(self) -> dict:
        info = {"intensity": self.intensity, "components": list(self._padders.keys())}
        if psutil:
            info["cpu_percent"] = psutil.cpu_percent(interval=0.1)
            info["mem_percent"] = psutil.virtual_memory().percent
        return info


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description="模組2資源側通道防禦:資源使用填充")
    parser.add_argument("--intensity", choices=list(INTENSITY_PROFILES), default="medium")
    parser.add_argument("--duration", type=float, default=0,
                         help="執行秒數,0 表示持續執行直到 Ctrl+C")
    parser.add_argument("--components", default="cpu,mem,net",
                         help="逗號分隔,可選 cpu,mem,net,gpu")
    parser.add_argument("--net-target", action="append", default=None,
                         help="自訂掩護流量目標網址,可重複指定多次")
    args = parser.parse_args()

    components = [c.strip() for c in args.components.split(",") if c.strip()]

    defense = ResourceDefense(
        intensity=args.intensity,
        components=components,
        net_targets=args.net_target,
    )

    print(f"[resource_padding] 啟動防禦 | 強度={args.intensity} | 元件={components}")
    defense.start()

    try:
        start_time = time.time()
        while args.duration == 0 or (time.time() - start_time) < args.duration:
            time.sleep(2)
            print(f"[resource_padding] 狀態: {defense.status()}")
    except KeyboardInterrupt:
        pass
    finally:
        print("[resource_padding] 停止防禦")
        defense.stop()


if __name__ == "__main__":
    main()
