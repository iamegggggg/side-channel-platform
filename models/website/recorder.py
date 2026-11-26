"""
即時系統資源錄製器（給模組 2：資源旁通道網站辨識 用）

在伺服器所在的這台機器上，用背景執行緒每秒取樣一次 CPU / 記憶體 / GPU / 網速，
錄滿指定時間後，直接組成跟訓練時同樣欄位的 DataFrame，交給 WebsitePipeline 辨識。

取樣資料來源，依優先順序：
  1. LibreHardwareMonitor 網頁伺服器（models/website/lhm_recorder.py）：
     直接連官方 LHM 桌面程式內建的 Remote Web Server（預設 http://localhost:8085），
     用 SensorId 路徑比對感測器、解析數值字串——這是跟訓練資料完全一致的取值
     方式（訓練資料是用 record_fixed.py 錄的，也是連這個），不做任何額外的
     單位換算。如果這個有跑起來，優先用它。
  2. HardwareAgent（../hardware_agent/，C# + LibreHardwareMonitorLib）：
     如果這個小程式有跑起來（預設 http://127.0.0.1:8585），會直接用它讀到的
     真實硬體感測器數值。注意：這是另一套獨立實作，取值方式不保證跟
     LibreHardwareMonitor 網頁伺服器完全一致，只在第 1 項不可用時當備援。
  3. psutil / pynvml 近似值（最後手段的 fallback）：
     前兩個都沒有的話才會退回這個方式自己算。CPU Package 用整體 CPU
     使用率代替（沒有 vendor-specific 感測器讀數），GPU 只支援 NVIDIA，
     網速是用 psutil 的位元組計數器自己算出來的，跟前兩種方式的取值邏輯
     不同，準確度會有落差。建議優先確保第 1 項可用。
"""

import os
import threading
import time
import uuid

import pandas as pd
import psutil

from models.job_registry import JobRegistry

try:
    import requests
except ImportError:
    requests = None

try:
    import pynvml

    pynvml.nvmlInit()
    _GPU_HANDLE = pynvml.nvmlDeviceGetHandleByIndex(0)
    HAS_GPU = True
except Exception:
    HAS_GPU = False
    _GPU_HANDLE = None

MIN_SAMPLES = 60  # 對齊 website pipeline 的 window_size 下限

# HardwareAgent（hardware_agent/ 底下的 C# 小程式，用 LibreHardwareMonitorLib
# 讀真實感測器）如果有跑起來，優先用它的數值，準確度比 psutil 近似值好很多。
# 沒跑的話會自動 fallback 回 psutil / pynvml。
HARDWARE_AGENT_URL = os.environ.get("HARDWARE_AGENT_URL", "http://127.0.0.1:8585")
_agent_checked = False
_agent_available = False


def _check_agent():
    global _agent_checked, _agent_available
    if _agent_checked:
        return _agent_available
    _agent_checked = True
    if requests is None:
        _agent_available = False
        return False
    try:
        r = requests.get(f"{HARDWARE_AGENT_URL}/health", timeout=1)
        _agent_available = r.status_code == 200
    except Exception:
        _agent_available = False
    return _agent_available


def _sample_from_agent():
    r = requests.get(f"{HARDWARE_AGENT_URL}/sample", timeout=2)
    r.raise_for_status()
    return r.json()


def _sample_once(prev_net, dt):
    # ── 第一優先：直接連 LibreHardwareMonitor 的網頁伺服器 ──
    # 這是跟訓練資料完全一致的取值方式（record_fixed.py 也是連這個），
    # 抓到什麼數字字串就直接用，不額外做任何單位換算。
    from models.website import lhm_recorder

    if lhm_recorder.is_available():
        try:
            values = lhm_recorder.fetch_sensors()
            row = {"Time": time.strftime("%m/%d/%Y %H:%M:%S")}
            for name in ("CPU Total", "CPU Package", "Memory Used", "Memory",
                         "GPU Core", "GPU Power", "Upload Speed", "Download Speed"):
                row[name] = values.get(name, 0.0)
            return row, prev_net
        except Exception:
            pass  # LHM 網頁伺服器暫時連不上/回應異常的話，退回下面的方式

    if _check_agent():
        try:
            row = _sample_from_agent()
            row.setdefault("Time", time.strftime("%m/%d/%Y %H:%M:%S"))
            return row, prev_net
        except Exception:
            pass  # agent 暫時掛掉的話，這次退回用 psutil 補

    cpu_total = psutil.cpu_percent(interval=None)
    cpu_package = cpu_total  # 近似值，見檔案開頭說明

    vm = psutil.virtual_memory()
    memory_used_gb = vm.used / (1024 ** 3)
    memory_pct = vm.percent

    if HAS_GPU:
        try:
            util = pynvml.nvmlDeviceGetUtilizationRates(_GPU_HANDLE)
            gpu_core = float(util.gpu)
            gpu_power = pynvml.nvmlDeviceGetPowerUsage(_GPU_HANDLE) / 1000.0
        except Exception:
            gpu_core, gpu_power = 0.0, 0.0
    else:
        gpu_core, gpu_power = 0.0, 0.0

    net = psutil.net_io_counters()
    upload_speed = max(0.0, (net.bytes_sent - prev_net.bytes_sent) / dt / (1024 ** 2))    # MB/s
    download_speed = max(0.0, (net.bytes_recv - prev_net.bytes_recv) / dt / (1024 ** 2))  # MB/s

    row = {
        "Time": time.strftime("%m/%d/%Y %H:%M:%S"),
        "CPU Total": cpu_total,
        "CPU Package": cpu_package,
        "Memory Used": memory_used_gb,
        "Memory": memory_pct,
        "GPU Core": gpu_core,
        "GPU Power": gpu_power,
        "Upload Speed": upload_speed,
        "Download Speed": download_speed,
    }
    return row, net


class RecordingJob:
    """一次資源錄製工作。只放在記憶體（REGISTRY），錄製結束後最多保留 10 分鐘就自動刪除（#54）。"""

    REGISTRY = JobRegistry()

    def __init__(self, duration_sec, interval_sec=1.0, source="other"):
        self.id = uuid.uuid4().hex[:12]
        self.source = source  # 哪一頁開始的（detect／defense），開始新錄製時用來刪同一來源的舊工作
        self._discarded = False
        self._rows_lock = threading.Lock()
        self.duration_sec = duration_sec
        self.interval_sec = interval_sec
        self.rows = []
        self.status = "recording"  # recording | done | stopped | error | deleted
        self.error = None

        from models.website import lhm_recorder

        self.uses_lhm = lhm_recorder.is_available()
        self.uses_agent = (not self.uses_lhm) and _check_agent()
        self.data_source = "lhm" if self.uses_lhm else ("agent" if self.uses_agent else "psutil")
        self.has_gpu = HAS_GPU or self.uses_agent or self.uses_lhm
        self._stop_flag = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)

    @classmethod
    def start(cls, duration_sec, interval_sec=1.0, source="other"):
        cls.REGISTRY.drop_source(source)  # 同一來源的舊紀錄立即刪除
        job = cls(duration_sec, interval_sec, source)
        cls.REGISTRY.add(job)
        job._thread.start()
        return job

    @classmethod
    def get(cls, job_id):
        return cls.REGISTRY.get(job_id)

    def stop(self):
        self._stop_flag.set()

    def discard(self):
        """真的刪除：讓取樣執行緒結束並清空資料。可重複呼叫。"""
        self._discarded = True
        self._stop_flag.set()
        with self._rows_lock:
            self.rows = []
        self.status = "deleted"

    def _finish(self, status):
        """錄製結束：記下狀態並開始 10 分鐘的保留計時（已被刪除的工作不再改狀態）。"""
        if self._discarded:
            return
        self.status = status
        self.REGISTRY.arm(self)

    def _run(self):
        try:
            psutil.cpu_percent(interval=None)  # 第一次呼叫先丟棄（psutil 暖機慣例）
            prev_net = psutil.net_io_counters()
            # 目標樣本數：至少 MIN_SAMPLES + 緩衝，避免 1 分鐘剛好卡在 60 的邊緣而失敗
            floor = MIN_SAMPLES + 5
            n_samples = max(int(round(self.duration_sec / self.interval_sec)), floor)
            for _ in range(n_samples):
                # 已達最低可用列數後，收到停止才真的停；未達門檻前繼續補，確保模組二有足夠資料
                if self._discarded:
                    return
                if self._stop_flag.is_set() and len(self.rows) >= floor:
                    self._finish("stopped")
                    return
                time.sleep(self.interval_sec)
                row, prev_net = _sample_once(prev_net, self.interval_sec)
                with self._rows_lock:
                    if self._discarded:
                        return
                    self.rows.append(row)
            self._finish("done")
        except Exception as e:  # noqa: BLE001
            self.error = str(e)
            self._finish("error")

    def progress(self):
        elapsed = min(len(self.rows) * self.interval_sec, self.duration_sec)
        return {
            "job_id": self.id,
            "status": self.status,
            "elapsed_sec": elapsed,
            "duration_sec": self.duration_sec,
            "samples": len(self.rows),
            "has_gpu": self.has_gpu,
            "uses_agent": self.uses_agent,
            "data_source": self.data_source,
            "error": self.error,
        }

    def to_dataframe(self):
        with self._rows_lock:
            return pd.DataFrame(list(self.rows))
