"""
鍵盤聲學一鍵錄製的伺服器端麥克風錄音 + 按鍵事件擷取。

跟你的 recorder_simple.py 用同一套方式：
  - sounddevice 開一個 InputStream，callback 把樣本堆進 buffer，
    停止後用 wave 模組存成標準 16-bit PCM wav（跟 audio_callback / save_wav 一樣）。
  - pynput 開一個全域鍵盤監聽（on_press），記錄每一次按鍵的時間點跟按鍵名稱：
    空格記成 "space"，其他一般字元用 key.char.lower()，特殊鍵（shift/ctrl/enter 等）忽略，
    按 Esc 會直接停止錄製（跟終端機腳本一樣的行為）。

注意：pynput 的監聽是「系統全域」的，只要這個工作在錄音中，不管你在哪個視窗打字都會被記錄
（不是只有瀏覽器裡打的字），跟 recorder_simple.py 在終端機執行時的行為完全一樣。
"""

import io
import threading
import time
import uuid
import wave

import numpy as np
import sounddevice as sd

from models.job_registry import JobRegistry

SR = 44100
CHANNELS = 1
MAX_DURATION_SEC = 15 * 60  # 安全上限，避免忘記停止就一直錄下去


class KeystrokeRecordingJob:
    """一次麥克風錄製工作。只放在記憶體（REGISTRY），錄製結束後最多保留 10 分鐘就自動刪除（#54）。"""

    REGISTRY = JobRegistry()

    def __init__(self, source="other"):
        self.id = uuid.uuid4().hex[:12]
        self.source = source  # 哪一頁開始的（detect／defense），開始新錄製時用來刪同一來源的舊工作
        self.buffer = []  # float32 的 numpy 區塊（一個回呼一塊），比逐點存 Python 浮點數省約 10 倍記憶體
        self.key_events = []
        self.status = "recording"  # recording | stopped | error | deleted
        self.error = None
        self.start_time = None
        self._stream = None
        self._listener = None
        self._buf_lock = threading.Lock()
        self._events_lock = threading.Lock()
        self._stop_timer = None

    # ── 跟 recorder_simple.py 的 audio_callback 完全一樣的邏輯 ──
    def _audio_callback(self, indata, frames, time_info, status):
        if self.status == "recording":
            with self._buf_lock:
                # 一定要複製：sounddevice 回呼結束後會重用 indata 的記憶體
                self.buffer.append(np.array(indata[:, 0], dtype=np.float32))

    # ── 跟 recorder_simple.py 的 on_press 完全一樣的邏輯 ──
    def _on_press(self, key):
        from pynput import keyboard  # 延遲載入：避免沒有顯示環境時連 import 這個模組都失敗

        if self.status != "recording":
            return
        if key == keyboard.Key.esc:
            self.stop()
            return False
        if self.start_time is None:
            return
        t = time.time() - self.start_time
        if key == keyboard.Key.space:
            with self._events_lock:
                self.key_events.append((round(t, 6), "space"))
            return
        try:
            key_name = key.char.lower()
            with self._events_lock:
                self.key_events.append((round(t, 6), key_name))
        except AttributeError:
            pass  # shift / ctrl / enter 等特殊鍵忽略

    @classmethod
    def start(cls, source="other"):
        # 同一來源的舊錄音立即刪除（同時釋放它的麥克風與監聽）
        cls.REGISTRY.drop_source(source)
        job = cls(source)
        try:
            job._stream = sd.InputStream(
                channels=CHANNELS, samplerate=SR, blocksize=2048,
                dtype="float32", callback=job._audio_callback,
            )
            job._stream.start()
            job.start_time = time.time()

            from pynput import keyboard  # 延遲載入：避免沒有顯示環境時連 import 這個模組都失敗

            job._listener = keyboard.Listener(on_press=job._on_press)
            job._listener.start()

            # 安全上限：太久沒手動停止就自動停掉，避免錄音無限跑下去佔記憶體
            job._stop_timer = threading.Timer(MAX_DURATION_SEC, job.stop)
            job._stop_timer.daemon = True
            job._stop_timer.start()
        except Exception as e:  # noqa: BLE001
            job.status = "error"
            job.error = str(e)
            if job._stream is not None:
                try:
                    job._stream.stop()
                    job._stream.close()
                except Exception:  # noqa: BLE001
                    pass
        cls.REGISTRY.add(job)
        if job.status == "error":
            cls.REGISTRY.arm(job)
        return job

    @classmethod
    def get(cls, job_id):
        return cls.REGISTRY.get(job_id)

    def _halt(self):
        """停掉計時器、麥克風與全域鍵盤監聽（stop 與 discard 共用）。"""
        if self._stop_timer is not None:
            self._stop_timer.cancel()
        if self._stream is not None:
            try:
                self._stream.stop()
                self._stream.close()
            except Exception:  # noqa: BLE001
                pass
        if self._listener is not None:
            try:
                self._listener.stop()
            except Exception:  # noqa: BLE001
                pass

    def stop(self):
        self._halt()
        if self.status == "recording":
            self.status = "stopped"
            self.REGISTRY.arm(self)  # 錄製結束，從現在起保留 10 分鐘

    def discard(self):
        """真的刪除：先停麥克風與監聽，再清空錄音與按鍵事件。可重複呼叫。"""
        self.status = "deleted"  # 先改狀態，回呼與按鍵監聽看到就不會再寫入
        self._halt()
        with self._buf_lock:
            self.buffer = []
        with self._events_lock:
            self.key_events = []

    def elapsed(self):
        if self.start_time is None:
            return 0.0
        return time.time() - self.start_time

    # ── 跟 recorder_simple.py 的 save_wav 完全一樣的邏輯，只是輸出到記憶體而不是檔案 ──
    def to_wav_bytes(self):
        with self._buf_lock:
            chunks = list(self.buffer)
        data = np.concatenate(chunks) if chunks else np.zeros(0, dtype=np.float32)
        arr = np.clip(data, -1.0, 1.0)
        buf = io.BytesIO()
        with wave.open(buf, "w") as f:
            f.setnchannels(1)
            f.setsampwidth(2)
            f.setframerate(SR)
            f.writeframes((arr * 32767).astype(np.int16).tobytes())
        return buf.getvalue()

    def get_events(self):
        """回傳 recorder_simple.py 存進 CSV 那組 (seconds_elapsed, key) 事件。"""
        with self._events_lock:
            return list(self.key_events)

