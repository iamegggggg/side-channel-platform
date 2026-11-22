"""
manager.py — 防禦 A / B 的啟停管理器
=====================================
集中管理兩個「真正的」防禦程式的執行實例，給後端 API 呼叫：

  A = 鍵盤聲學防禦（誘餌音）        → defenses/keystroke_runtime.py
  B = 資源使用填充（CPU/記憶體/網路）→ defenses/resource_padding.py

兩者都作用在「執行這個網站的那台電腦」上（本機執行時就是使用者自己的電腦）。
所有實例都存在這個模組層級的字典裡，確保整個 Flask 程式共用同一份狀態。
相依（sounddevice / pynput / soundfile 等）都在真正啟動時才載入，缺套件或
無音訊裝置時會丟出帶友善訊息的例外，交給 API 層回報，不會讓網站啟動失敗。
"""

from __future__ import annotations

import math
import threading

from .keystroke_runtime import DEFAULT_VOLUME, MAX_VOLUME, MIN_VOLUME, clamp_volume

_lock = threading.Lock()

# 目前執行中的防禦實例（None 代表未啟用）
_instances: dict[str, object] = {"A": None, "B": None}
# 記住 B 目前用的強度，方便判斷是否需要重啟以套用新強度
_b_intensity: str = "medium"
# 記住防禦 A 的誘餌音量：下次啟動沿用，沒在執行時 /api/defense/status 也能回報
_a_volume: float = DEFAULT_VOLUME

VALID_IDS = ("A", "B")


def parse_volume(value) -> float:
    """把 API 傳來的音量轉成數字並夾在 0.2–2.0。不是數字（字串、布林、NaN、無限大）丟 ValueError。"""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"volume 必須是數字（{MIN_VOLUME}–{MAX_VOLUME}）")
    v = float(value)
    if math.isnan(v) or math.isinf(v):
        raise ValueError(f"volume 必須是有限的數字（{MIN_VOLUME}–{MAX_VOLUME}）")
    return clamp_volume(v)


def _start_A(volume: float):
    from .keystroke_runtime import KeystrokeAcousticDefense
    inst = KeystrokeAcousticDefense(volume=volume)
    inst.start()
    return inst


def _start_B(intensity: str):
    from .resource_padding import ResourceDefense
    inst = ResourceDefense(intensity=intensity, components=["cpu", "mem", "net"])
    inst.start()
    return inst


def set_volume(volume: float) -> dict:
    """只調整防禦 A 的誘餌音量，不啟動也不停止。執行中就即時生效，沒執行就記住、下次啟動沿用。"""
    global _a_volume
    v = parse_volume(volume)
    with _lock:
        _a_volume = v
        if _instances["A"] is not None:
            _instances["A"].set_volume(v)
    return status()


def toggle(defense_id: str, enabled: bool, intensity: str = "medium", volume=None) -> dict:
    """啟動或停止指定防禦，回傳目前狀態。啟動失敗會 raise，由呼叫端處理。
    volume 只對防禦 A 有用：啟動時用這個音量；已經在執行時再送就是即時調整（不重啟）。"""
    global _b_intensity, _a_volume
    if defense_id not in VALID_IDS:
        raise ValueError(f"未知的防禦代號：{defense_id}")

    with _lock:
        if defense_id == "A":
            if volume is not None:
                _a_volume = parse_volume(volume)
            if enabled:
                if _instances["A"] is None:
                    _instances["A"] = _start_A(_a_volume)
                elif volume is not None:
                    _instances["A"].set_volume(_a_volume)
            else:
                if _instances["A"] is not None:
                    _instances["A"].stop()
                    _instances["A"] = None

        elif defense_id == "B":
            if enabled:
                intensity = intensity if intensity in ("low", "medium", "high") else "medium"
                # 已在執行但強度改了 → 先停再以新強度啟動
                if _instances["B"] is not None and intensity != _b_intensity:
                    _instances["B"].stop()
                    _instances["B"] = None
                if _instances["B"] is None:
                    _instances["B"] = _start_B(intensity)
                    _b_intensity = intensity
            else:
                if _instances["B"] is not None:
                    _instances["B"].stop()
                    _instances["B"] = None

    return status()


def _one_status(defense_id: str) -> dict:
    inst = _instances.get(defense_id)
    if inst is None:
        return {"running": False, **({"volume": _a_volume} if defense_id == "A" else {})}
    info = {"running": True}
    try:
        detail = inst.status()
        if isinstance(detail, dict):
            info["detail"] = detail
    except Exception:  # noqa: BLE001
        pass
    if defense_id == "A":
        info["volume"] = (info.get("detail") or {}).get("volume", _a_volume)
    if defense_id == "B":
        info["intensity"] = _b_intensity
    return info


def status() -> dict:
    return {
        "A": _one_status("A"),
        "B": _one_status("B"),
    }


def stop_all():
    """伺服器關閉時可呼叫，確保背景防禦與其子行程/子執行緒都收乾淨。"""
    with _lock:
        for key in VALID_IDS:
            if _instances[key] is not None:
                try:
                    _instances[key].stop()
                except Exception:  # noqa: BLE001
                    pass
                _instances[key] = None
