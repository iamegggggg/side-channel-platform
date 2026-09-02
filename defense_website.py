"""
defense_website.py — 模組二(資源側通道網站辨識)防禦實驗腳本
================================================================
【與組員 SCA-Defense 的分工】
組員的 SCA-Defense 走「主動干擾 / 背景填充」路線(對 CPU/記憶體/網路/GPU 疊加假負載
把真實訊號淹掉)。這支腳本刻意【不做背景填充】,改測另一類完全不同、且互補的防禦——
「降低暴露(reduced exposure)」:攻擊之所以成立,是因為系統把資源讀數暴露得太細
(每秒、高精度)。這裡測「如果暴露出去的資料本來就比較粗,攻擊還成不成立」,屬於
OS / 權限層的 defense-by-design 論點,而不是使用者端跑一支常駐程式。

兩種防禦(都不涉及背景填充,與組員工作不重疊):
  quantize   — 數值量化(降精度):把每個欄位的讀數 round 到較粗的級距,
               對應「不要把感測器讀數暴露得太細」。level = 量化級數(越小越粗)。
  downsample — 降取樣 + 保持(降時間解析度):每 k 秒才更新一次數值、中間沿用,
               對應「降低感測器對外的取樣頻率」。level = 降取樣倍率 k。

評估方式:對每個測試 CSV 套用防禦後,丟進你現成的攻擊 pipeline(WebsitePipeline),
比較有防禦 vs 無防禦(level=0/1)下的攻擊正確率與信心。
Ground truth 由檔名推斷:test_google1.csv → google,對照模型的 label_names。
4 類分類的「亂猜」基準約 25%,信心/正確率被壓到接近這條線就代表防禦有效。

--------------------------------------------------------------
用法(在 platform 的 venv 底下,把本檔放進 platform/ 跟 app.py 同層):
  python defense_website.py                              # 兩種防禦各自預設檔位全跑
  python defense_website.py --defense quantize   --levels 0 32 16 8 4
  python defense_website.py --defense downsample --levels 1 2 3 5 10
  python defense_website.py --data-dir models/website   # 指定測試資料夾

輸出:終端機表格 + defense_website_results.csv(給你畫防禦曲線)
"""

import argparse
import glob
import os
import re
import sys
import warnings

warnings.filterwarnings("ignore")

import numpy as np
import pandas as pd

FEATURES = [
    "CPU Total", "CPU Package", "Memory Used", "Memory",
    "GPU Core", "GPU Power", "Upload Speed", "Download Speed",
]


def infer_truth(filename, label_names):
    """從 test_google1.csv 之類的檔名推斷真實 label,對照模型的 label_names。"""
    stem = os.path.splitext(os.path.basename(filename))[0]
    stem = re.sub(r"^test[_-]?", "", stem, flags=re.I)
    stem = re.sub(r"\d+$", "", stem).strip("_- ").lower()
    for lab in label_names:
        ll = lab.lower()
        if stem == ll or stem in ll or ll in stem:
            return lab
    return None  # 對不到就當未知(仍會記錄預測,只是不計入正確率)


# ── 兩種「降低暴露」防禦(都不做背景填充) ──────────────
def defend_quantize(data, level, rng):
    """把每欄 round 到 level 個級距(跨該欄 min~max)。level=0/None 等於不防禦。
    語意:降低感測器讀數對外暴露的精度(bit 數)。"""
    if not level or level <= 0:
        return data
    out = data.copy()
    for j in range(out.shape[1]):
        lo, hi = out[:, j].min(), out[:, j].max()
        if hi - lo < 1e-9:
            continue
        step = (hi - lo) / level
        out[:, j] = lo + np.round((out[:, j] - lo) / step) * step
    return out


def defend_downsample(data, level, rng):
    """每 k 列才取一次值、中間沿用(forward-fill),降低時間解析度。k=1 等於不防禦。
    語意:降低感測器對外的取樣頻率(每 k 秒才更新一次)。"""
    k = int(round(level))
    if k <= 1:
        return data
    out = data.copy()
    n = out.shape[0]
    for start in range(0, n, k):
        out[start:start + k] = out[start]  # 這段沿用區塊起點的值
    return out


DEFENSES = {"quantize": defend_quantize, "downsample": defend_downsample}
DEFAULT_LEVELS = {
    "quantize": [0, 32, 16, 8, 4],
    "downsample": [1, 2, 3, 5, 10],
}
# combo:先量化(q)再降取樣(k),兩軸一起砍。格式 "q:k",q=量化級數、k=降取樣倍率。
DEFAULT_COMBO = ["0:1", "8:5", "4:10", "4:20", "2:20", "2:60"]


def apply_combo(data, q, k, rng):
    """先數值降精度(quantize q)、再降取樣(downsample k),同時破壞數值精度與時間動態。"""
    return defend_downsample(defend_quantize(data, q, rng), k, rng)


def main():
    ap = argparse.ArgumentParser(description="資源側通道網站辨識防禦實驗(降低暴露,不含背景填充)")
    ap.add_argument("--platform-dir", default=os.path.dirname(os.path.abspath(__file__)),
                    help="platform 資料夾(要能 import models.website),預設本檔所在目錄")
    ap.add_argument("--data-dir", default=None,
                    help="放 test_*.csv 的資料夾,預設 <platform-dir>/models/website")
    ap.add_argument("--defense", choices=list(DEFENSES) + ["all", "combo"], default="all",
                    help="要測的防禦類型:quantize / downsample / combo(兩軸一起砍)/ all(前兩者都跑)")
    ap.add_argument("--levels", nargs="*", type=float, default=None,
                    help="防禦強度檔位(第一個通常放 0/1 當無防禦基準)。省略用各防禦預設")
    ap.add_argument("--combo", nargs="*", default=None,
                    help='combo 檔位,格式 "q:k"(量化級數:降取樣倍率),例:0:1 4:10 2:60。省略用預設')
    ap.add_argument("--files", nargs="*", default=None,
                    help="只測這些 CSV(檔名或路徑),省略則測 data-dir 下所有 test_*.csv")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out", default="defense_website_results.csv")
    args = ap.parse_args()

    sys.path.insert(0, args.platform_dir)
    rng = np.random.default_rng(args.seed)

    try:
        from models.website.pipeline import WebsitePipeline
    except Exception as e:
        print(f"[錯誤] 無法 import WebsitePipeline:{e}")
        print("      請確認 --platform-dir 指到含有 models/website 的 platform 資料夾。")
        return

    pipe = WebsitePipeline.get()
    pipe.load()
    label_names = pipe.label_names
    print(f"模型載入完成。類別:{label_names}")
    print("防禦策略:降低暴露(quantize 降精度 / downsample 降取樣頻率)——不含背景填充\n")

    data_dir = args.data_dir or os.path.join(args.platform_dir, "models", "website")
    if args.files:
        csvs = [f if os.path.exists(f) else os.path.join(data_dir, f) for f in args.files]
    else:
        csvs = sorted(glob.glob(os.path.join(data_dir, "test_*.csv")))
    if not csvs:
        print(f"[錯誤] 在 {os.path.abspath(data_dir)} 找不到 test_*.csv")
        return
    print(f"測試檔:{[os.path.basename(c) for c in csvs]}\n")

    loaded = []
    for c in csvs:
        df = pd.read_csv(c)
        df.columns = df.columns.str.strip()
        missing = [f for f in FEATURES if f not in df.columns]
        if missing:
            print(f"  [跳過 {os.path.basename(c)}] 缺欄位 {missing}")
            continue
        data = df[FEATURES].values.astype(np.float32)
        truth = infer_truth(c, label_names)
        loaded.append((os.path.basename(c), data, truth))

    if args.defense == "all":
        defenses = list(DEFENSES)
    else:
        defenses = [args.defense]
    rows = []

    def predict_matrix(data, name):
        df = pd.DataFrame(data, columns=FEATURES)
        res = pipe.predict_from_dataframe(df, name=name)
        site = res["site"]
        return site["label"], site["confidence"], site["all_scores"]

    # 把每種防禦攤成 (顯示名, 檔位標籤, 轉換函式) 的清單,combo 與單一防禦統一處理
    def build_jobs(dname):
        if dname == "combo":
            pairs = args.combo if args.combo is not None else DEFAULT_COMBO
            jobs = []
            for p in pairs:
                q_str, _, k_str = p.partition(":")
                q, k = float(q_str), float(k_str or 1)
                jobs.append((str(p), (lambda d, q=q, k=k: apply_combo(d, q, k, rng))))
            return jobs
        fn = DEFENSES[dname]
        levels = args.levels if args.levels is not None else DEFAULT_LEVELS[dname]
        return [(lv, (lambda d, lv=lv: fn(d, lv, rng))) for lv in levels]

    for dname in defenses:
        print(f"═══ 防禦:{dname} ═══")
        for lv, transform in build_jobs(dname):
            correct = 0
            counted = 0
            pred_confs = []
            true_confs = []
            for name, data, truth in loaded:
                defended = transform(data)
                try:
                    pred, conf, scores = predict_matrix(defended, f"{name}|{dname}={lv}")
                except Exception as e:
                    print(f"    [跳過 {name} @ {dname}={lv}] {e}")
                    continue
                pred_confs.append(conf)
                if truth is not None:
                    counted += 1
                    correct += int(pred == truth)
                    true_confs.append(scores.get(truth, 0.0))
            if counted == 0 and not pred_confs:
                continue
            acc = correct / counted if counted else float("nan")
            rows.append({
                "defense": dname, "level": lv,
                "n_files": len(loaded), "n_labeled": counted,
                "attack_accuracy": round(acc, 4) if counted else None,
                "mean_pred_confidence": round(float(np.mean(pred_confs)), 4) if pred_confs else None,
                "mean_true_class_confidence": round(float(np.mean(true_confs)), 4) if true_confs else None,
            })
            acc_s = f"{acc*100:5.1f}%" if counted else "  n/a"
            tc_s = f"{np.mean(true_confs)*100:5.1f}%" if true_confs else "  n/a"
            print(f"  level={lv:<6} 攻擊正確率 {acc_s} | 平均預測信心 {np.mean(pred_confs)*100:5.1f}% "
                  f"| 真實類別平均信心 {tc_s}")
        print()

    if not rows:
        print("沒有可用結果。")
        return

    out_df = pd.DataFrame(rows)
    out_df.to_csv(args.out, index=False, encoding="utf-8-sig")
    print(f"已存成 {args.out}")
    print("\n提醒:4 類分類亂猜基準約 25%。攻擊正確率掉到接近 25%、且『真實類別平均信心』被壓低,"
          "就代表『把暴露出去的資料變粗』這條防禦讓攻擊者無法再可靠辨識——這是跟組員背景填充"
          "不同層次、可互補對照的防禦論點。")


if __name__ == "__main__":
    main()
