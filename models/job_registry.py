"""
一鍵錄製工作的共用登記簿（#54）。

平台不保存使用者的輸入：錄音（WAV）、按鍵事件、資源紀錄只放在執行這個網站那台電腦的記憶體裡，
不寫硬碟，而且有下面三種清除方式：

  1. 到期自動刪除：錄製結束後最多保留 TTL_SEC（預設 10 分鐘）；辨識完成後重新計時一次，
     讓下載連結有完整的時間可用。
  2. 同一來源（偵測頁／防禦頁）開始新的一鍵錄製時，該來源的舊工作立即刪除。
  3. 使用者按「刪除這次錄音」，或伺服器關閉時，全部立即刪除。

「刪除」一定是真的刪：先停掉麥克風與全域鍵盤監聽，再清空資料（見各工作的 discard()）。

工作物件需要提供：id、source、discard()（可重複呼叫）。
"""

import logging
import os
import threading
import time

log = logging.getLogger("sca.recording")  # 只記事件（工作 id、刪除原因），不記錄音、按鍵、資源數值

DEFAULT_TTL_SEC = 600  # 10 分鐘
SOURCES = ("detect", "defense")


def ttl_sec():
    """保留秒數。環境變數 SCA_RECORDING_TTL_SEC 可調整（測試用）；沒設或格式錯誤就用預設值。"""
    try:
        v = float(os.environ.get("SCA_RECORDING_TTL_SEC", DEFAULT_TTL_SEC))
        return v if v > 0 else DEFAULT_TTL_SEC
    except (TypeError, ValueError):
        return DEFAULT_TTL_SEC


def clean_source(value):
    """請求帶來的來源名稱只收白名單，其他一律當作 other。"""
    return value if value in SOURCES else "other"


class JobRegistry:
    """一種工作（鍵盤錄音或資源錄製）的記憶體內清單。時鐘可替換（now），方便測試。"""

    def __init__(self, now=time.monotonic):
        self._jobs = {}
        self._timers = {}
        self._expires = {}
        self._lock = threading.RLock()
        self.now = now

    # ── 登記／查詢 ──
    def add(self, job):
        with self._lock:
            self._jobs[job.id] = job

    def get(self, job_id):
        """取得工作；已過期的當場刪掉並回傳 None（不必等 Timer）。"""
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None:
                return None
            exp = self._expires.get(job_id)
            if exp is not None and self.now() >= exp:
                self._remove_locked(job_id)
                return None
            return job

    def ids(self):
        with self._lock:
            return list(self._jobs)

    # ── 到期計時 ──
    def arm(self, job):
        """錄製結束或辨識完成時呼叫：從現在起保留 ttl_sec 秒，時間到自動刪除。已不在清單裡就不做事。"""
        ttl = ttl_sec()
        with self._lock:
            if job.id not in self._jobs:
                return
            self._cancel_timer_locked(job.id)
            self._expires[job.id] = self.now() + ttl
            t = threading.Timer(ttl, self.remove, args=(job.id,))
            t.daemon = True
            self._timers[job.id] = t
            t.start()

    def hold(self, job):
        """辨識進行中先暫停計時，避免辨識到一半被刪掉；辨識結束後要再呼叫 arm。"""
        with self._lock:
            self._cancel_timer_locked(job.id)
            self._expires.pop(job.id, None)

    # ── 刪除 ──
    def remove(self, job_id):
        """立即刪除一個工作（停麥克風與監聽、清空資料）。回傳原本是否存在。"""
        with self._lock:
            return self._remove_locked(job_id)

    def drop_source(self, source):
        """刪除某個來源的全部工作（開始新錄製前呼叫）。回傳刪掉幾個。"""
        with self._lock:
            ids = [i for i, j in self._jobs.items() if getattr(j, "source", None) == source]
            for i in ids:
                self._remove_locked(i)
            return len(ids)

    def clear_all(self):
        with self._lock:
            ids = list(self._jobs)
            for i in ids:
                self._remove_locked(i)
            return len(ids)

    def _cancel_timer_locked(self, job_id):
        t = self._timers.pop(job_id, None)
        if t is not None:
            t.cancel()

    def _remove_locked(self, job_id):
        self._cancel_timer_locked(job_id)
        self._expires.pop(job_id, None)
        job = self._jobs.pop(job_id, None)
        if job is None:
            return False
        log.info("錄製工作已刪除：%s", job_id)
        try:
            job.discard()
        except Exception:  # noqa: BLE001  刪除不能因為單一工作出錯而中斷
            pass
        return True
