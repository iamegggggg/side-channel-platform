"""
defense_keystroke_masking.py — 多重鍵盤音混淆防禦 效度實驗
================================================================
把「假按鍵聲」依觸發邏輯疊到真實打字錄音上,再丟你現成的攻擊管線
(M1 CNN → M2 模糊字典 → M3 LLM)還原,比較「無防禦 vs 混淆後」的還原準確率,
畫出「觸發密度 vs 防禦強度」曲線。改寫自原設計文件,對接你的真實檔案格式。

【與原文件的兩個務實修正】
1. 檔案格式:用你的 test_v*.wav + test_v*.csv(seconds_elapsed,key),不是 events_json。
2. 攻擊者視角:用管線的「能量偵測自動切割」(events=None),讓假聲能製造出
   多餘的假按鍵事件——這才是混淆防禦真正的作用(在辨識序列裡插入雜訊),
   若餵真實按鍵時間點反而會低估防禦效果。準確率用編輯距離(可容納插入/刪除),
   與 run_all_tests.py 一致。

前置:先用 build_decoy_pool.py 產生 decoy_sounds/ 假聲池。

用法(在 platform 的 venv,腳本放 platform 資料夾):
  python defense_keystroke_masking.py \
      --data-dir "C:/Users/iameg/Desktop/asca" \
      --decoy-dir decoy_sounds \
      --densities 0 0.2 0.35 0.5

輸出:終端機表格 + defense_masking_results.csv
"""

import argparse
import glob
import os
import random
import re
import sys
import warnings

warnings.filterwarnings("ignore")
import numpy as np
import pandas as pd

WEAK_KEYS = ["p", "b", "m", "h", "d", "n", "q", "i", "t", "f"]


# ── 準確率(與 run_all_tests.py 一致) ──
def edit_distance(a, b):
    n, m = len(a), len(b)
    if n == 0: return m
    if m == 0: return n
    prev = list(range(m + 1))
    for i in range(1, n + 1):
        cur = [i] + [0] * m
        for j in range(1, m + 1):
            cost = 0 if a[i - 1] == b[j - 1] else 1
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + cost)
        prev = cur
    return prev[m]

def char_acc(pred, gt):
    if len(gt) == 0: return 1.0 if len(pred) == 0 else 0.0
    return max(0.0, 1.0 - edit_distance(pred, gt) / len(gt))

def word_acc(pred, gt):
    gw, pw = gt.split(), pred.split()
    if len(gw) == 0: return 1.0 if len(pw) == 0 else 0.0
    return max(0.0, 1.0 - edit_distance(pw, gw) / len(gw))


def load_decoys(decoy_dir, sr):
    """載入假聲池,回傳 [(source_basename, key, np.array), ...],弱勢鍵複製多份以提高權重。"""
    import librosa
    pool = []
    for f in sorted(glob.glob(os.path.join(decoy_dir, "*.wav"))):
        base = os.path.basename(f)
        parts = base[:-4].split("_")
        key = parts[-2] if len(parts) >= 2 else "?"
        src = "_".join(parts[:-2]) if len(parts) >= 3 else base
        y, _ = librosa.load(f, sr=sr)
        reps = 3 if key in WEAK_KEYS else 1  # 弱勢鍵權重 x3
        for _ in range(reps):
            pool.append((src, key, y))
    return pool


def apply_masking(clean, key_times, decoy_pool, sr, exclude_src, trigger_prob,
                  max_delay_ms=250, double_prob=0.2, rng=random):
    """在每個真實按鍵附近,依機率插入隨機假聲(排除來源同檔的假聲)。
    回傳 (混淆後音訊, 假聲插入的時間點清單) —— 插入時間會被當成攻擊者多偵測到的假按鍵事件。"""
    out = clean.copy()
    decoy_times = []
    usable = [d for d in decoy_pool if d[0] != exclude_src] or decoy_pool

    def insert_one(t):
        _, _, dy = usable[rng.randrange(len(usable))]
        vol = 0.4 + rng.random() * 0.3
        dy = dy * vol
        start = int(t * sr)
        end = min(start + len(dy), len(out))
        n = end - start
        if n > 0:
            out[start:end] += dy[:n]
            decoy_times.append(t)

    for t in key_times:
        if rng.random() < trigger_prob:
            insert_one(t + rng.random() * max_delay_ms / 1000)
            if rng.random() < double_prob:
                insert_one(t + rng.uniform(0.08, 0.18))
    return np.clip(out, -1.0, 1.0).astype(np.float32), decoy_times


def gt_string(csv_path, valid):
    """回傳 (ground-truth 字串, 真實按鍵事件[(time,key)], 按鍵時間清單)。"""
    df = pd.read_csv(csv_path, skipinitialspace=True)
    df.columns = df.columns.str.strip()
    toks, events, times = [], [], []
    for _, r in df.iterrows():
        key = str(r["key"]).strip()
        t = float(r["seconds_elapsed"])
        times.append(t)
        events.append((t, key))
        if key in valid:
            toks.append(" " if key == "space" else key)
    return "".join(toks).strip(), events, times


def main():
    ap = argparse.ArgumentParser(description="多重鍵盤音混淆防禦效度實驗")
    ap.add_argument("--platform-dir", default=os.path.dirname(os.path.abspath(__file__)),
                    help="platform 資料夾(要能 import models.keystroke)")
    ap.add_argument("--data-dir", required=True, help="放 test_v*.wav / test_v*.csv 的資料夾")
    ap.add_argument("--decoy-dir", default="decoy_sounds", help="假聲池資料夾")
    ap.add_argument("--densities", nargs="*", type=float, default=[0, 0.2, 0.35, 0.5],
                    help="要測的觸發密度(0=無防禦基準)")
    ap.add_argument("--files", nargs="*", default=None, help="只測這些 basename")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out", default="defense_masking_results.csv")
    args = ap.parse_args()

    rng = random.Random(args.seed)
    sys.path.insert(0, args.platform_dir)

    # 讀取 .env 讓 HF_TOKEN 進到 os.environ(M3 LLM 需要)。
    # 自己解析,不依賴 python-dotenv(venv 可能沒裝),確保一定生效。
    for envpath in (os.path.join(args.platform_dir, ".env"), ".env"):
        if os.path.isfile(envpath):
            for line in open(envpath, encoding="utf-8"):
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                k, v = k.strip(), v.strip().strip('"').strip("'")
                if k and not os.environ.get(k):
                    os.environ[k] = v
    print("HF_TOKEN 已載入:" + ("是" if os.environ.get("HF_TOKEN") else "否"))

    try:
        import types
        import torch
        import librosa
        from models.keystroke import pipeline as kp
        from models.keystroke.pipeline import KeystrokePipeline
    except Exception as e:
        raise SystemExit(f"import 失敗:{e}\n請確認 --platform-dir 指到含 models/keystroke 的資料夾,且在 venv 裡跑")

    pipe = KeystrokePipeline.get()

    # 修正 M3 載入:原版用 device_map="auto",RAM 不足的 CPU 會把層卸載到硬碟導致 PEFT KeyError。
    # 有 CUDA → 整個放 GPU(fp16,4070 12GB 綽綽有餘,快幾十倍);沒有 → bfloat16 全放 CPU。
    def _load_module3_fixed(self):
        hf_token = os.environ.get("HF_TOKEN")
        if not hf_token:
            self.has_module3 = False
            return
        from transformers import AutoTokenizer, AutoModelForCausalLM
        from peft import PeftModel
        self.tokenizer = AutoTokenizer.from_pretrained(kp.LLM_ADAPTER_PATH, token=hf_token)
        self.tokenizer.pad_token = self.tokenizer.eos_token
        if torch.cuda.is_available():
            print("[M3] 使用 GPU:", torch.cuda.get_device_name(0))
            base = AutoModelForCausalLM.from_pretrained(
                kp.LLM_BASE_MODEL, token=hf_token, dtype=torch.float16, device_map={"": 0},
            )
        else:
            print("[M3] 使用 CPU(無 CUDA,會較慢)")
            base = AutoModelForCausalLM.from_pretrained(
                kp.LLM_BASE_MODEL, token=hf_token, dtype=torch.bfloat16, low_cpu_mem_usage=True,
            )
        self.llm_model = PeftModel.from_pretrained(base, kp.LLM_ADAPTER_PATH)
        self.llm_model.eval()
        self.has_module3 = True
    pipe._load_module3 = types.MethodType(_load_module3_fixed, pipe)

    pipe.load()
    valid = set(pipe.classes)
    sr = pipe.cfg.get("sr", 44100)
    print(f"模型載入完成。module2={pipe.has_module2} module3(LLM)={pipe.has_module3}")

    decoy_pool = load_decoys(args.decoy_dir, sr)
    if not decoy_pool:
        raise SystemExit(f"{args.decoy_dir} 裡沒有假聲,請先跑 build_decoy_pool.py")
    print(f"假聲池:{len(decoy_pool)} 個(含弱勢鍵加權)\n")

    if args.files:
        bases = [os.path.join(args.data_dir, f) for f in args.files]
    else:
        wavs = glob.glob(os.path.join(args.data_dir, "test_v*.wav"))
        bases = sorted([os.path.splitext(w)[0] for w in wavs],
                       key=lambda s: int(re.sub(r"\D", "", os.path.basename(s)) or 0))

    rows = []
    for dens in args.densities:
        tag = "baseline" if dens == 0 else f"{dens:g}"
        agg = {"cer_raw": [], "cer_m2": [], "cer_m3": [], "wer": [], "exact": 0, "n": 0}
        for base in bases:
            wav_path, csv_path = base + ".wav", base + ".csv"
            if not (os.path.exists(wav_path) and os.path.exists(csv_path)):
                continue
            name = os.path.basename(base)
            y, _ = librosa.load(wav_path, sr=sr)
            gt, real_events, times = gt_string(csv_path, valid)

            if dens == 0:
                audio, decoy_times = y, []
            else:
                audio, decoy_times = apply_masking(
                    y, times, decoy_pool, sr, exclude_src=name, trigger_prob=dens, rng=rng)

            # 攻擊者切割 = 真實按鍵(已知時間,baseline ~94%) + 假聲被誤偵測成的多餘按鍵事件
            events = sorted(real_events + [(t, None) for t in decoy_times], key=lambda e: e[0])

            try:
                res = pipe.predict(audio, sr, events=events)
            except Exception as e:
                print(f"    [跳過 {name} @ {tag}] {e}")
                continue
            raw = res.get("raw_prediction", "")
            m2 = res.get("after_module2", raw)
            m3 = res.get("corrected", m2)

            agg["cer_raw"].append(char_acc(raw, gt))
            agg["cer_m2"].append(char_acc(m2, gt))
            agg["cer_m3"].append(char_acc(m3, gt))
            agg["wer"].append(word_acc(m3, gt))
            agg["exact"] += int(m3.strip() == gt.strip())
            agg["n"] += 1

        if agg["n"] == 0:
            continue
        row = {
            "trigger_density": dens, "n": agg["n"],
            "char_acc_cnn": round(float(np.mean(agg["cer_raw"])), 4),
            "char_acc_fuzzy": round(float(np.mean(agg["cer_m2"])), 4),
            "char_acc_llm": round(float(np.mean(agg["cer_m3"])), 4),
            "word_acc_llm": round(float(np.mean(agg["wer"])), 4),
            "sentence_exact": round(agg["exact"] / agg["n"], 4),
        }
        rows.append(row)
        print(f"  [{tag:>8}] 字元 CNN {row['char_acc_cnn']*100:4.0f}% → 模糊 {row['char_acc_fuzzy']*100:4.0f}% "
              f"→ LLM {row['char_acc_llm']*100:4.0f}% | 單詞 {row['word_acc_llm']*100:4.0f}% | 整句全對 {row['sentence_exact']*100:4.0f}%")

    if not rows:
        raise SystemExit("沒有可用結果。")

    pd.DataFrame(rows).to_csv(args.out, index=False, encoding="utf-8-sig")
    print(f"\n已存成 {args.out}")

    base = rows[0]
    worst = min(rows, key=lambda r: r["char_acc_llm"])
    print("\n── 防禦增益(對照無防禦,看 LLM 後最終還原)──")
    print(f"  無防禦        :LLM後字元 {base['char_acc_llm']*100:.1f}% / 整句全對 {base['sentence_exact']*100:.1f}%")
    print(f"  最強混淆(密度{worst['trigger_density']}):LLM後字元 {worst['char_acc_llm']*100:.1f}% / 整句全對 {worst['sentence_exact']*100:.1f}%")
    print(f"  → 防禦增益(字元準確率下降){(base['char_acc_llm']-worst['char_acc_llm'])*100:.1f} 個百分點")
    print("  提醒:混淆防禦作用在 M1,效果透過錯誤傳遞影響 M2/M3;判讀看『LLM 後』最終欄位。")


if __name__ == "__main__":
    main()
