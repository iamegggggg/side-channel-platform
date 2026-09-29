"""
資源旁通道網站/應用辨識推論管線
輸入：一段資源監控時間序列（CPU / 記憶體 / GPU / 網路上下傳），CSV 格式
輸出：目前使用者最可能在使用的應用類型（Search / Video / Chat / Game）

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


# ─────────────────────────────────────────────
# 特徵佐證：從原始 CSV 的上傳/下載速度算出可解讀的特徵
#   1) 上傳／下載比例   2) 下載爆發次數   3) 週期性（自相關峰值，秒）
# 各類別的合理範圍以 CUR_DIR 內的標籤測試檔（test_*.csv）自動校準。
# ─────────────────────────────────────────────
_EVIDENCE_REF = None


def _evi_series(df):
    df = df.copy()
    df.columns = df.columns.str.strip()
    up = df["Upload Speed"].values.astype(float)
    dn = df["Download Speed"].values.astype(float)
    return up, dn


def _evi_feats(up, dn):
    ratio = float(up.mean() / dn.mean()) if dn.mean() > 0 else 0.0
    thr = dn.mean() + dn.std()
    above = dn > thr
    bursts = int(np.sum((~above[:-1]) & (above[1:]))) if len(dn) > 1 else 0
    x = dn - dn.mean()
    if np.allclose(x, 0):
        period = 0
    else:
        ac = np.correlate(x, x, mode="full")[len(x) - 1:]
        ac = ac / ac[0]
        hi = min(len(ac) - 1, 30)
        period = int(np.argmax(ac[1:hi]) + 1) if hi > 1 else 0
    return {"ratio": ratio, "bursts": bursts, "period": period}


# ── 顯示名稱 ──────────────────────────────────────────────────
# 左邊是模型訓練時固定的類別名（config.json 的 label_names，不能動），
# 右邊是介面與報告上要顯示的類型名。想改顯示文字只改這個字典就好：
# 模型權重、scaler、evidence 的參考範圍都不受影響。
DISPLAY_NAMES = {
    "Google":  "Search",
    "Netflix": "Video",
    "Teams":   "Chat",
    "Game":    "Game",
}


def display_name(label):
    """把模型的內部類別名轉成顯示用的類型名；沒對照到就原樣回傳。"""
    return DISPLAY_NAMES.get(label, label)


def _evi_label_of(fn):
    b = os.path.basename(fn).lower()
    for key, lab in [("google", "Google"), ("teams", "Teams"),
                     ("netflix", "Netflix"), ("game", "Game")]:
        if key in b:
            return lab
    return None


def _build_evidence_ref():
    """用標籤測試檔算出各類別各特徵的合理範圍（min/max 加緩衝）。"""
    global _EVIDENCE_REF
    if _EVIDENCE_REF is not None:
        return _EVIDENCE_REF
    import glob
    ref = {}
    for f in glob.glob(os.path.join(CUR_DIR, "test_*.csv")):
        lab = _evi_label_of(f)
        if not lab:
            continue
        try:
            fe = _evi_feats(*_evi_series(pd.read_csv(f)))
        except Exception:  # noqa: BLE001
            continue
        d = ref.setdefault(lab, {})
        for k, v in fe.items():
            d.setdefault(k, []).append(v)
    ranges = {}
    for lab, d in ref.items():
        ranges[lab] = {}
        for k, vals in d.items():
            lo, hi = min(vals), max(vals)
            span = hi - lo
            pad = max(span * 0.25, abs((lo + hi) / 2) * 0.30, 1e-6)
            ranges[lab][k] = (lo - pad, hi + pad)
    _EVIDENCE_REF = ranges
    return ranges


def compute_evidence(df, label):
    """回傳 [{label, value, tag}]，tag 依預測類別的校準範圍標「符合/偏離 X 範圍」。"""
    try:
        fe = _evi_feats(*_evi_series(df))
    except Exception:  # noqa: BLE001
        return []
    ranges = _build_evidence_ref().get(label, {})
    disp = {
        "ratio": ("上傳／下載比例", f"{fe['ratio']:.2f}"),
        "bursts": ("下載爆發次數", f"{fe['bursts']} 次"),
        "period": ("週期性（自相關峰值）", f"{fe['period']} 秒"),
    }
    out = []
    for k in ("ratio", "bursts", "period"):
        lbl, val = disp[k]
        tag = None
        if k in ranges:
            a, b = ranges[k]
            tag = ("符合 %s 範圍" if a <= fe[k] <= b else "偏離 %s 範圍") % display_name(label)
        out.append({"label": lbl, "value": val, "tag": tag})
    return out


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
    """延遲載入的資源旁通道網站辨識管線（單例，執行緒安全）。"""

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
                # label / all_scores 都已經是顯示名稱，前端與 PDF 直接用不需再轉換
                "label": display_name(pred_name),
                "label_raw": pred_name,          # 模型原始類別名，除錯與比對用
                "id": pred_id,
                "confidence": round(confidence, 4),
                "all_scores": {
                    display_name(n): round(float(p), 4)
                    for n, p in zip(self.label_names, avg_probs)
                },
            },
            "evidence": compute_evidence(df, pred_name),
        }
