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


class KeystrokeAcousticDefense:
    def __init__(
        self,
        decoy_dir: str | None = None,
        trigger_prob: float = 0.9,
        min_gap: float = 0.0,
        volume: float = 1.2,
        stack: int = 2,
        sr: int = 44100,
    ):
        base = os.path.dirname(__file__)
        self.decoy_dir = decoy_dir or os.path.join(base, "keystroke_defense", "decoy_sounds")
        self.trigger_prob = float(trigger_prob)
        self.min_gap = float(min_gap)
        self.volume = float(volume)
        self.stack = int(stack)
        self.sr = int(sr)

        self._pool = None
        self._mixer = None
        self._state = None
        self._listener = None
        self._running = False
        self._lock = threading.Lock()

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

            def on_press(key):  # noqa: ANN001
                # 只把「有按鍵」當觸發訊號去播音，不記錄按了什麼鍵、不寫檔（非側錄）
                try:
                    self._state.maybe_play()
                except Exception:  # noqa: BLE001
                    pass
                # 不回傳 False —— 回傳 False 會讓 Listener 停止；我們改由 stop() 控制

            # 非阻塞：Listener.start() 會自己起一條背景執行緒
            self._listener = keyboard.Listener(on_press=on_press)
            self._listener.start()
            self._running = True
            return self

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

    def status(self) -> dict:
        return {
            "running": self._running,
            "pool": (len(self._pool) if self._pool else 0),
            "triggered": (self._state.play_count if self._state else 0),
            "trigger_prob": self.trigger_prob,
            "volume": self.volume,
            "stack": self.stack,
        }
