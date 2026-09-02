"""
資源側通道網站/應用辨識推論管線
輸入：一段資源監控時間序列（CPU / 記憶體 / GPU / 網路上下傳），CSV 格式
輸出：目前使用者最可能在使用的網站或應用（Google / Netflix / Teams / Game）

包成延遲載入的 WebsitePipeline 單例，供 app.py 呼叫。
"""

import json
import os
import pickle
import threading

import numpy as np
import pandas as pd
from scipy.stats import skew, kurtosis

CUR_DIR = os.path.dirname(os.path.abspath(__file__))
MODEL_DIR = os.path.join(CUR_DIR, "saved_model_site")

FEATURES = [
    "CPU Total", "CPU Package", "Memory Used", "Memory",
    "GPU Core", "GPU Power", "Upload Speed", "Download Speed",
]


def extract_fft(window, window_size):
    fft_vals = np.abs(np.fft.rfft(window, axis=0))[1:]
    return fft_vals[:window_size // 2].astype(np.float32)


def extract_stat_features(window):
    stats = []
    ROLL = 15
    for col in window.T:
        stats.extend([col.mean(), col.std(), col.max(), col.min(), skew(col), kurtosis(col)])
        diff = np.diff(col)
        stats.extend([np.abs(diff).mean(), diff.std(), diff.max(), diff.min()])
        s = pd.Series(col)
        roll_mean = s.rolling(ROLL).mean().dropna().values
        roll_std = s.rolling(ROLL).std().dropna().values
        stats.extend([roll_mean.mean(), roll_mean.std(), roll_std.mean(), float((col == 0).mean())])
        q25 = float(np.percentile(col, 25))
        q75 = float(np.percentile(col, 75))
        burst = float((col > col.mean() + col.std()).mean())
        stats.extend([q25, q75, q75 - q25, burst])

    gpu_power_col = window[:, 5]
    cpu_total_col = window[:, 0]
    gpu_core_col = window[:, 4]
    stats.extend([
        float((gpu_power_col > 0).mean()),
        float((gpu_core_col > 1).mean()),
        float(np.percentile(cpu_total_col, 25)),
        float(np.percentile(gpu_power_col, 75)),
    ])
    return np.array(stats, dtype=np.float32)


def build_windows(data, window_size=60, stride=5):
    Xt, Xf, Xs = [], [], []
    n = len(data)
    if n < window_size:
        raise ValueError(f"資料只有 {n} 行，至少需要 {window_size} 行")
    for start in range(0, n - window_size + 1, stride):
        seg = data[start:start + window_size]
        Xt.append(seg)
        Xf.append(extract_fft(seg, window_size))
        Xs.append(extract_stat_features(seg))
    return (np.array(Xt, np.float32), np.array(Xf, np.float32), np.array(Xs, np.float32))


class WebsitePipeline:
    """延遲載入的資源側通道網站辨識管線（單例，執行緒安全）。"""

    _instance = None
    _lock = threading.Lock()

    def __init__(self):
        self.ready = False
        self.error = None

    @classmethod
    def get(cls):
        with cls._lock:
            if cls._instance is None:
                cls._instance = WebsitePipeline()
        return cls._instance

    def load(self):
        if self.ready or self.error:
            return
        with self._lock:
            if self.ready or self.error:
                return
            try:
                import tensorflow as tf

                with open(os.path.join(MODEL_DIR, "config.json"), encoding="utf-8") as f:
                    self.config = json.load(f)
                with open(os.path.join(MODEL_DIR, "scaler.pkl"), "rb") as f:
                    self.scaler = pickle.load(f)
                self.model = tf.keras.models.load_model(os.path.join(MODEL_DIR, "model.keras"))
                self.label_names = self.config["label_names"]
                self.window_size = self.config["window_size"]
                self.ready = True
            except Exception as e:  # noqa: BLE001
                self.error = str(e)
                raise

    def predict_from_dataframe(self, df: pd.DataFrame, name: str = "input"):
        self.load()
        df = df.copy()
        df.columns = df.columns.str.strip()
        missing = [c for c in FEATURES if c not in df.columns]
        if missing:
            raise ValueError(f"CSV 缺少欄位：{missing}；需要欄位：{FEATURES}")

        data = df[FEATURES].values.astype(np.float32)
        scaled = self.scaler.transform(data)
        Xt, Xf, Xs = build_windows(scaled, self.window_size)
        probs = self.model.predict({"time_input": Xt, "freq_input": Xf, "stat_input": Xs}, verbose=0)
        avg_probs = probs.mean(axis=0)
        pred_id = int(np.argmax(avg_probs))
        pred_name = self.label_names[pred_id]
        confidence = float(avg_probs[pred_id])

        return {
            "success": True,
            "file": name,
            "windows": len(Xt),
            "site": {
                "label": pred_name,
                "id": pred_id,
                "confidence": round(confidence, 4),
                "all_scores": {n: round(float(p), 4) for n, p in zip(self.label_names, avg_probs)},
            },
        }
