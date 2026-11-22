"""
keystroke_runtime.py — 把「鍵盤聲學防禦（誘餌音）」包成可 start()/stop() 的常駐服務
================================================================================
原始的 global_defense.py 是一支獨立 CLI：它會 pynput 全域監聽鍵盤，按 ESC 才結束
（listener.join() 會一直卡住）。整合進網站時我們不希望它卡住請求，所以這裡改成：

  - start()：載入誘餌音池 → 開常駐混音串流(Mixer) → 用非阻塞的 pynput Listener
             在背景執行緒監聽全域鍵盤，按鍵時就從音池隨機播放誘餌音。
  - stop() ：停止鍵盤監聽、關閉混音串流。

實際運作在「執行這個網站的那台電腦」上（本機執行時就是你自己的電腦），
會透過該電腦的喇叭播放誘餌鍵盤聲，汙染攻擊者可能錄到的打字音訊。

沿用 global_defense.py 裡既有的 load_decoy_pool / Mixer / DefenseState，
不重寫演算法，只補一層非阻塞的啟停控制。
"""

from __future__ import annotations

import os
import threading
import time

# 長按時，系統會一直送「按下」事件（Windows 的按鍵自動重複）。同一個鍵放開之前只觸發一次；
# 萬一漏掉「放開」事件（例如 UAC 安全桌面吞掉），超過這麼久沒有收到該鍵的事件，就視為已經放開，
# 避免那個鍵卡住、之後都不再觸發。自動重複的間隔遠小於這個時間（最慢的「長」延遲設定約 1 秒）。
HELD_STALE_S = 2.0

# 誘餌聲音量倍率的範圍與預設（1.0 = 正規化後的原始音量，可以 > 1 更大聲，過大會削峰）
MIN_VOLUME, MAX_VOLUME, DEFAULT_VOLUME = 0.2, 2.0, 1.2


def clamp_volume(v) -> float:
    """把音量夾在 MIN_VOLUME～MAX_VOLUME。"""
    return max(MIN_VOLUME, min(MAX_VOLUME, float(v)))


def _key_id(key):
    """按鍵的識別，只用來在記憶體裡比對「是不是同一顆鍵」，不會被記錄或寫出去。

    優先用虛擬鍵碼 vk：同一顆實體鍵不論 Shift 狀態都一樣（按著 Shift 按 A、放開時變成小寫 a 也對得上）；
    沒有 vk 時退回 hash(key)：永遠是整數，不會把字元留在記憶體裡（字串的雜湊每次啟動都不同）。"""
    vk = getattr(key, "vk", None)
    if vk is None:
        vk = getattr(getattr(key, "value", None), "vk", None)
    return vk if vk is not None else hash(key)


class KeystrokeAcousticDefense:
    def __init__(
        self,
        decoy_dir: str | None = None,
        trigger_prob: float = 0.9,
        min_gap: float = 0.0,
        volume: float = DEFAULT_VOLUME,
        stack: int = 2,
        sr: int = 44100,
    ):
        base = os.path.dirname(__file__)
        self.decoy_dir = decoy_dir or os.path.join(base, "keystroke_defense", "decoy_sounds")
        self.trigger_prob = float(trigger_prob)
        self.min_gap = float(min_gap)
        self.volume = clamp_volume(volume)
        self.stack = int(stack)
        self.sr = int(sr)

        self._pool = None
        self._mixer = None
        self._state = None
        self._listener = None
        self._running = False
        self._lock = threading.Lock()
        # 目前按著的鍵 → 最後一次收到該鍵事件的時間。只存在記憶體、只用來比對；放開就移除，不寫檔、不記錄。
        self._held: dict = {}
        self._held_lock = threading.Lock()

    @property
    def running(self) -> bool:
        return self._running

    def start(self):
        with self._lock:
            if self._running:
                return self
            # 這些相依只有真的要啟動防禦時才載入；缺套件/無音訊裝置時回報清楚的錯誤，
            # 而不是讓整個網站啟動失敗。
            try:
                from .keystroke_defense.global_defense import (
                    DefenseState,
                    Mixer,
                    load_decoy_pool,
                )
                from pynput import keyboard
            except SystemExit as e:  # 保險：舊版 global_defense 可能仍以 SystemExit 報缺套件
                raise RuntimeError(str(e))
            except ImportError as e:
                raise RuntimeError(
                    f"鍵盤聲學防禦需要的套件未安裝：{e}。"
                    "請安裝 soundfile / sounddevice / pynput / numpy。"
                )

            # 載入誘餌音池（約 1007 個 wav，載入需數秒、佔用數十 MB 記憶體）
            self._pool = load_decoy_pool(self.decoy_dir, sr=self.sr)
            # 開常駐混音輸出串流（需要可用的音訊輸出裝置；伺服器無音效卡會在這裡報錯）
            self._mixer = Mixer(self.sr)
            self._state = DefenseState(
                self._pool, self._mixer,
                self.trigger_prob, self.min_gap, self.volume, self.stack,
            )

            # 不回傳 False —— 回傳 False 會讓 Listener 停止；我們改由 stop() 控制
            with self._held_lock:
                self._held.clear()
            # 非阻塞：Listener.start() 會自己起一條背景執行緒
            self._listener = keyboard.Listener(on_press=self._on_press, on_release=self._on_release)
            self._listener.start()
            self._running = True
            return self

    def _on_press(self, key):  # noqa: ANN001
        """有按鍵就播誘餌聲；但長按時的自動重複不重複觸發（同一個鍵放開之前只觸發一次）。
        只把「有按鍵」當觸發訊號，不記錄按了什麼鍵、不寫檔（非側錄）。"""
        kid = _key_id(key)
        now = time.monotonic()
        with self._held_lock:
            last = self._held.get(kid)
            self._held[kid] = now            # 每次收到事件都更新「最後看到」的時間
            if last is not None and now - last < HELD_STALE_S:
                return                       # 同一個鍵還按著（自動重複），不重複觸發
        state = self._state
        if state is None:
            return
        try:
            state.maybe_play()
        except Exception:  # noqa: BLE001
            pass

    def _on_release(self, key):  # noqa: ANN001
        with self._held_lock:
            self._held.pop(_key_id(key), None)   # 放開就移除，下次再按才會再觸發

    def set_volume(self, v) -> float:
        """即時調整誘餌聲音量，不用重啟。直接更新 DefenseState.volume，下一次誘餌聲就用新音量
        （maybe_play 每次播放才讀 volume；單一浮點數的指定在 CPython 是原子操作，不需要鎖）。"""
        v = clamp_volume(v)
        self.volume = v
        state = self._state
        if state is not None:
            state.volume = v
        return v

    def stop(self):
        with self._lock:
            if not self._running:
                return
            try:
                if self._listener is not None:
                    self._listener.stop()
            except Exception:  # noqa: BLE001
                pass
            finally:
                self._listener = None
            try:
                if self._mixer is not None:
                    self._mixer.close()
            except Exception:  # noqa: BLE001
                pass
            finally:
                self._mixer = None
            self._state = None
            self._running = False
            with self._held_lock:
                self._held.clear()

    def status(self) -> dict:
        return {
            "running": self._running,
            "pool": (len(self._pool) if self._pool else 0),
            "triggered": (self._state.play_count if self._state else 0),
            "trigger_prob": self.trigger_prob,
            "volume": (self._state.volume if self._state else self.volume),
            "stack": self.stack,
        }
