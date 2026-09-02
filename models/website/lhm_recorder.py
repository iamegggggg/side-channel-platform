"""
直接對接 LibreHardwareMonitor 桌面程式的「Remote Web Server」功能讀取感測器資料。

這是跟訓練資料（用 record_fixed.py 錄的）完全一致的取值方式：連到 LHM 內建網頁
伺服器的 /data.json，用 SensorId 路徑比對感測器，解析數值字串裡的數字——
不做任何額外的單位換算或數學運算，抓到什麼數字就是什麼數字。

前置需求（跟錄訓練資料時一樣）：
1. 電腦上要有安裝並執行 LibreHardwareMonitor 桌面版程式本身（不是我們的
   hardware_agent，是官方 GUI 程式），在「Options > Remote Web Server > Run」
   把內建網頁伺服器打開（預設 port 8085）。
2. SENSOR_PATH_MAP 裡的 SensorId 路徑是「跟著硬體走」的：CPU 型號、GPU 型號、
   網卡的 Windows 裝置 GUID 都直接寫在路徑字串裡。換一台電腦、換一張網卡，
   這份對照表大概率要重新對應，不然對應不到就會補 0。
   找法：瀏覽器打開 http://localhost:8085/data.json，展開樹狀節點，
   找到你要的感測器（CPU Total、Upload Speed 等），複製它的 "SensorId" 欄位
   貼到下面這份表裡。
"""

import os

try:
    import requests
except ImportError:
    requests = None

LHM_URL = os.environ.get("LHM_URL", "http://localhost:8085/data.json")

# ⚠️ 這份 SensorId 對照表是照著錄訓練資料那台機器的硬體填的（record_fixed.py）。
# 換電腦、換網卡幾乎一定要照上面說明重新對應，否則會抓不到值、全部補 0。
SENSOR_PATH_MAP = {
    '/intelcpu/0/load/0':          'CPU Total',
    '/intelcpu/0/temperature/14':  'CPU Package',
    '/ram/data/0':                 'Memory Used',
    '/ram/load/0':                 'Memory',
    '/gpu-intel-integrated/%5C%5C%3F%5CPCI%23VEN_8086%26DEV_A7A0%26SUBSYS_17431043%26REV_04%233%2611583659%260%2610%23%7B1ca05180-a699-450a-9a0c-de4fbe3ddd89%7D/load/7':  'GPU Core',
    '/gpu-intel-integrated/%5C%5C%3F%5CPCI%23VEN_8086%26DEV_A7A0%26SUBSYS_17431043%26REV_04%233%2611583659%260%2610%23%7B1ca05180-a699-450a-9a0c-de4fbe3ddd89%7D/load/10': 'GPU Power',
    '/nic/%7BD1DB9288-54FC-4C92-871C-6A96EABF7041%7D/throughput/7': 'Upload Speed',
    '/nic/%7BD1DB9288-54FC-4C92-871C-6A96EABF7041%7D/throughput/8': 'Download Speed',
}

_available_checked = False
_available = False


def is_available():
    """檢查 LibreHardwareMonitor 的網頁伺服器有沒有在跑（只檢查一次，跟 hardware_agent 的 _check_agent 一樣的做法）。"""
    global _available_checked, _available
    if _available_checked:
        return _available
    _available_checked = True
    if requests is None:
        _available = False
        return False
    try:
        r = requests.get(LHM_URL, timeout=1)
        _available = r.status_code == 200
    except Exception:  # noqa: BLE001
        _available = False
    return _available


def fetch_sensors():
    """回傳 {特徵名稱: 數值}，解析方式完全比照 record_fixed.py 的 fetch_sensors()。"""
    resp = requests.get(LHM_URL, timeout=3)
    data = resp.json()

    results = {}

    def walk(node):
        sid = node.get("SensorId", "")
        val = node.get("Value", "")
        if sid in SENSOR_PATH_MAP:
            feat_name = SENSOR_PATH_MAP[sid]
            if feat_name not in results:
                try:
                    num = float(str(val).split()[0].replace(",", "."))
                    results[feat_name] = num
                except (ValueError, IndexError):
                    pass
        for child in node.get("Children", []):
            walk(child)

    walk(data)
    return results
