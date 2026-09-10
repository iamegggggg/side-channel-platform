"""
build_decoy_pool.py — 從現有錄音切出「假按鍵聲音庫」(給多重鍵盤音混淆防禦用)
================================================================
你手上沒有現成的單鍵假聲檔,只有整句錄音(test_v*.wav + test_v*.csv)。
這支腳本用 CSV 裡的按鍵時間點,把每一次敲鍵的聲音各自切成一個小 wav,
存成 decoy_sounds/{來源}_{鍵}_{序號}.wav,當作混淆防禦要疊上去的假訊號池。

命名格式對接原設計文件:{device}_{key}_{index}.wav
(這裡 device 用來源檔名 basename 代替,例如 test_v1_h_03.wav)

用法(在有 librosa/soundfile 的環境,例如 platform 的 venv):
  python build_decoy_pool.py --data-dir "C:/Users/iameg/Desktop/asca" --out decoy_sounds

  # 只切字母鍵(預設),要含 space 加 --include-space
  # 只取弱勢鍵(依報告 CNN 最弱的鍵)可加 --only-weak
"""

import argparse
import glob
import os
import re

import numpy as np
import pandas as pd

try:
    import librosa
    import soundfile as sf
except ImportError:
    raise SystemExit("需要 librosa 與 soundfile:pip install librosa soundfile")

# 依你 測試總結報告 的實際結果,CNN 最弱的鍵(疊這些最容易造成誤判)
WEAK_KEYS = ["p", "b", "m", "h", "d", "n", "q", "i", "t", "f"]


def main():
    ap = argparse.ArgumentParser(description="從整句錄音切出單鍵假聲池")
    ap.add_argument("--data-dir", required=True, help="放 test_v*.wav / test_v*.csv 的資料夾")
    ap.add_argument("--out", default="decoy_sounds", help="輸出資料夾")
    ap.add_argument("--sr", type=int, default=44100)
    ap.add_argument("--pre", type=float, default=0.02, help="每個鍵往前抓的秒數")
    ap.add_argument("--post", type=float, default=0.25, help="每個鍵往後抓的秒數")
    ap.add_argument("--include-space", action="store_true", help="也切 space 鍵")
    ap.add_argument("--only-weak", action="store_true", help="只切弱勢鍵(WEAK_KEYS)")
    ap.add_argument("--files", nargs="*", default=None, help="只處理這些 basename")
    args = ap.parse_args()

    os.makedirs(args.out, exist_ok=True)

    if args.files:
        bases = [os.path.join(args.data_dir, f) for f in args.files]
    else:
        wavs = glob.glob(os.path.join(args.data_dir, "test_v*.wav"))
        bases = sorted([os.path.splitext(w)[0] for w in wavs],
                       key=lambda s: int(re.sub(r"\D", "", os.path.basename(s)) or 0))
    if not bases:
        raise SystemExit(f"在 {args.data_dir} 找不到 test_v*.wav")

    total = 0
    per_key = {}
    for base in bases:
        wav_path, csv_path = base + ".wav", base + ".csv"
        if not (os.path.exists(wav_path) and os.path.exists(csv_path)):
            continue
        y, _ = librosa.load(wav_path, sr=args.sr)
        df = pd.read_csv(csv_path, skipinitialspace=True)
        df.columns = df.columns.str.strip()
        name = os.path.basename(base)

        counters = {}
        for _, r in df.iterrows():
            t = float(r["seconds_elapsed"])
            key = str(r["key"]).strip()
            if key == "space" and not args.include_space:
                continue
            if len(key) != 1 and key != "space":
                continue  # 跳過非單鍵(shift 等)
            if args.only_weak and key not in WEAK_KEYS:
                continue

            s = max(0, int((t - args.pre) * args.sr))
            e = min(len(y), int((t + args.post) * args.sr))
            clip = y[s:e]
            if len(clip) < args.sr * 0.05:  # 太短跳過
                continue
            # 淡入淡出避免爆音
            fade = int(0.005 * args.sr)
            if len(clip) > 2 * fade:
                win = np.ones(len(clip), dtype=np.float32)
                win[:fade] = np.linspace(0, 1, fade)
                win[-fade:] = np.linspace(1, 0, fade)
                clip = clip * win

            idx = counters.get(key, 0) + 1
            counters[key] = idx
            out_name = f"{name}_{key}_{idx:02d}.wav"
            sf.write(os.path.join(args.out, out_name), clip.astype(np.float32), args.sr)
            total += 1
            per_key[key] = per_key.get(key, 0) + 1

    print(f"\n完成:共切出 {total} 個假按鍵聲 → {os.path.abspath(args.out)}")
    print("各鍵數量:", dict(sorted(per_key.items(), key=lambda x: -x[1])))
    weak_have = [k for k in WEAK_KEYS if k in per_key]
    print(f"弱勢鍵覆蓋:{weak_have}")


if __name__ == "__main__":
    main()
