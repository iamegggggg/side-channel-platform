"""
Keystroke Acoustic Side-Channel 推論管線
Module 1（CNN 按鍵分類）+ Module 2（rapidfuzz 修正）+ Module 3（LLM QLoRA 語意校正）

這個檔案把原本 Inference_api_full_v20.py 的邏輯包成一個可延遲載入（lazy-load）
的類別 KeystrokePipeline，供 app.py 呼叫，不會在 import 階段就把模型載進記憶體。

── v9 更新（本次改動，只動下面三處，其餘完全不變）──
1. LLM_ADAPTER_PATH：my_asca_model_v24 → my_asca_model_v9_expanded_data
2. LLM_BASE_MODEL：Llama-3.2-1B-Instruct → Llama-3.2-3B-Instruct
   （v9的adapter是疊加在3B上訓練的，1B跟3B架構層數/維度不同，
   adapter沒辦法套用在錯誤大小的base model上，會直接shape mismatch報錯）
3. apply_module3() 的 prompt 格式：改成跟訓練/評估v9時完全一致的
   instruction文字 + 2組固定few-shot範例（跟colab_eval_pipeline_v10.py
   裡實際拿到114句測試集67.59% BLEU的prompt逐字一致，不是隨便寫的）。
   沒改這裡的話，即使adapter/base model都换對了，模型會看到跟訓練時
   不同分布的輸入格式，實際表現會低於114句測試集量出來的分數。
"""

import gc
import logging
import os
import threading

import numpy as np
import torch
import torch.nn as nn

log = logging.getLogger("sca.keystroke")

CUR_DIR = os.path.dirname(os.path.abspath(__file__))

CNN_MODEL_PATH = os.path.join(CUR_DIR, "keystroke_cnn_v20.pth")
LLM_ADAPTER_PATH = os.path.join(CUR_DIR, "my_asca_model_v9_expanded_data")
LLM_BASE_MODEL = "meta-llama/Llama-3.2-3B-Instruct"
MODULE3_RESTART_HINT = "關閉其他使用顯示卡的程式後重新啟動伺服器即可恢復"


# ─────────────────────────────────────────────
# Module 1：CNN 模型架構（與訓練時完全一致，不可更動）
# ─────────────────────────────────────────────
def drop_path(x, drop_prob, training):
    if drop_prob == 0.0 or not training:
        return x
    keep_prob = 1 - drop_prob
    mask = torch.rand((x.shape[0],) + (1,) * (x.ndim - 1), dtype=x.dtype, device=x.device)
    return x / keep_prob * torch.floor(mask + keep_prob)


class DropPath(nn.Module):
    def __init__(self, p=0.0):
        super().__init__()
        self.p = p

    def forward(self, x):
        return drop_path(x, self.p, self.training)


class SEBlock(nn.Module):
    def __init__(self, c, r=16):
        super().__init__()
        self.pool = nn.AdaptiveAvgPool2d(1)
        self.fc = nn.Sequential(
            nn.Linear(c, max(c // r, 4), bias=False), nn.ReLU(),
            nn.Linear(max(c // r, 4), c, bias=False), nn.Sigmoid(),
        )

    def forward(self, x):
        b, c, _, _ = x.shape
        w = self.fc(self.pool(x).view(b, c)).view(b, c, 1, 1)
        return x * w


class MBConvBlock(nn.Module):
    def __init__(self, in_ch, out_ch, stride=1, expand_ratio=4, drop_path_prob=0.0):
        super().__init__()
        mid = in_ch * expand_ratio
        self.use_res = (in_ch == out_ch and stride == 1)
        self.conv = nn.Sequential(
            nn.Conv2d(in_ch, mid, 1, bias=False), nn.BatchNorm2d(mid), nn.GELU(),
            nn.Conv2d(mid, mid, 3, stride=stride, padding=1, groups=mid, bias=False),
            nn.BatchNorm2d(mid), nn.GELU(), SEBlock(mid, 4),
            nn.Conv2d(mid, out_ch, 1, bias=False), nn.BatchNorm2d(out_ch),
        )
        self.dp = DropPath(drop_path_prob)
        self.shortcut = nn.Sequential(
            nn.Conv2d(in_ch, out_ch, 1, stride=stride, bias=False), nn.BatchNorm2d(out_ch)
        ) if not self.use_res else nn.Identity()

    def forward(self, x):
        out = self.conv(x)
        return self.dp(out) + x if self.use_res else out + self.shortcut(x)


class RelativeAttention2D(nn.Module):
    def __init__(self, dim, num_heads=8, drop_path_prob=0.0):
        super().__init__()
        self.nh = num_heads
        self.hd = dim // num_heads
        self.scale = self.hd ** -0.5
        self.norm = nn.LayerNorm(dim)
        self.qkv = nn.Linear(dim, dim * 3, bias=False)
        self.proj = nn.Linear(dim, dim)
        self.dp = DropPath(drop_path_prob)
        self.ffn = nn.Sequential(nn.LayerNorm(dim), nn.Linear(dim, dim * 4), nn.GELU(), nn.Linear(dim * 4, dim))
        self.ffn_dp = DropPath(drop_path_prob)

    def forward(self, x):
        B, C, H, W = x.shape
        N = H * W
        xf = x.flatten(2).transpose(1, 2)
        res = xf
        q, k, v = self.qkv(self.norm(xf)).reshape(B, N, 3, self.nh, self.hd).permute(2, 0, 3, 1, 4).unbind(0)
        out = (q @ k.transpose(-2, -1) * self.scale).softmax(-1) @ v
        xf = res + self.dp(self.proj(out.transpose(1, 2).reshape(B, N, C)))
        return (xf + self.ffn_dp(self.ffn(xf))).transpose(1, 2).reshape(B, C, H, W)


class CoAtNetLite(nn.Module):
    def __init__(self, num_classes, dims=None, depths=None, drop_path_rate=0.1, in_channels=3):
        super().__init__()
        if dims is None:
            dims = [64, 128, 256, 512]
        if depths is None:
            depths = [2, 3, 5, 2]
        dp = [x.item() for x in torch.linspace(0, drop_path_rate, sum(depths))]
        self.stem = nn.Sequential(
            nn.Conv2d(in_channels, dims[0], 3, padding=1, bias=False), nn.BatchNorm2d(dims[0]), nn.GELU()
        )
        idx = 0
        layers = [MBConvBlock(dims[0], dims[0], stride=2, drop_path_prob=dp[idx])]
        for i in range(1, depths[0]):
            layers.append(MBConvBlock(dims[0], dims[0], drop_path_prob=dp[idx + i]))
        self.s1 = nn.Sequential(*layers)
        idx += depths[0]
        layers = [MBConvBlock(dims[0], dims[1], stride=2, drop_path_prob=dp[idx])]
        for i in range(1, depths[1]):
            layers.append(MBConvBlock(dims[1], dims[1], drop_path_prob=dp[idx + i]))
        self.s2 = nn.Sequential(*layers)
        idx += depths[1]
        self.s3_down = nn.Sequential(nn.Conv2d(dims[1], dims[2], 3, stride=2, padding=1, bias=False), nn.BatchNorm2d(dims[2]))
        self.s3_attn = nn.ModuleList([RelativeAttention2D(dims[2], 8, dp[idx + i]) for i in range(depths[2])])
        idx += depths[2]
        self.s4_down = nn.Sequential(nn.Conv2d(dims[2], dims[3], 3, stride=2, padding=1, bias=False), nn.BatchNorm2d(dims[3]))
        self.s4_attn = nn.ModuleList([RelativeAttention2D(dims[3], 16, dp[idx + i]) for i in range(depths[3])])
        self.gap = nn.AdaptiveAvgPool2d(1)
        self.classifier = nn.Sequential(
            nn.Flatten(), nn.LayerNorm(dims[3]),
            nn.Linear(dims[3], 256), nn.GELU(),
            nn.Dropout(0.3), nn.Linear(256, num_classes),
        )

    def forward(self, x):
        x = self.stem(x)
        x = self.s1(x)
        x = self.s2(x)
        x = self.s3_down(x)
        for a in self.s3_attn:
            x = a(x)
        x = self.s4_down(x)
        for a in self.s4_attn:
            x = a(x)
        return self.classifier(self.gap(x))


class KeystrokePipeline:
    """延遲載入的鍵盤聲學辨識管線（單例，執行緒安全）。"""

    _instance = None
    _lock = threading.Lock()

    def __init__(self):
        self.ready = False
        self.error = None
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.has_module2 = False
        self.has_module3 = False
        self.module3_reason = None  # 語言模型語意還原沒啟用的原因（啟用時為 None）
        self._module3_warning = None
        self._module3_lock = threading.RLock()
        self.tokenizer = self.llm_model = None

    @classmethod
    def get(cls):
        with cls._lock:
            if cls._instance is None:
                cls._instance = KeystrokePipeline()
        return cls._instance

    def load(self):
        """真正把模型載進記憶體，只在第一次呼叫 /predict 時執行一次。"""
        if self.ready or self.error:
            return
        with self._lock:
            if self.ready or self.error:
                return
            try:
                self._load_module1()
                self._load_module2()
                self._load_module3()
                self.ready = True
            except Exception as e:  # noqa: BLE001
                self.error = str(e)
                raise

    def _load_module1(self):
        import librosa  # noqa: F401  (确保依赖存在，提早报错)
        import cv2  # noqa: F401

        ckpt = torch.load(CNN_MODEL_PATH, map_location=self.device, weights_only=False)
        self.norm_stats = ckpt["norm_stats"]
        self.classes = ckpt["classes"]
        self.cfg = ckpt.get("config", {})
        model = CoAtNetLite(num_classes=len(self.classes), in_channels=3).to(self.device)
        model.load_state_dict(ckpt["model_state"])
        model.eval()
        self.cnn_model = model

    def _load_module2(self):
        try:
            from .module2_fuzzy_match import fuzzy_match, load_word_list  # type: ignore
            self.fuzzy_match = fuzzy_match
            self.word_list = load_word_list()
            self.has_module2 = True
        except Exception:
            self.has_module2 = False

    def _load_module3(self):
        """載入 Module 3（Llama + LoRA）。

        這一步只是「加分」：沒有 CUDA、沒有 token、或載入途中出任何錯，都只記錄原因並停用
        Module 3（has_module3=False），模組一、二照常運作，不讓整個辨識失敗。
        （例：CPU 版 torch 時 accelerate 會把 Llama 卸載到磁碟，PeftModel 載入 LoRA 會
        KeyError 'base_model.model.model.layers.3.input_layernorm.weight'。）
        """
        self.has_module3 = False
        self.module3_reason = None
        self._module3_warning = None

        # Module 3 需要 Hugging Face 授權 token 才能下載 Llama-3.2-3B-Instruct。
        # Token 一律從環境變數讀取，絕對不要寫死在程式碼或檔案裡。
        hf_token = os.environ.get("HF_TOKEN")
        reasons = []
        if not hf_token:
            reasons.append("沒有設定 HF_TOKEN")
        if not torch.cuda.is_available():
            reasons.append("沒有可用的 CUDA（沒有 NVIDIA 顯示卡或裝的是 CPU 版 torch）")
        if reasons:
            self.module3_reason = "，".join(reasons)
            log.warning("語言模型語意還原（Module 3）未啟用：%s（torch %s，CUDA 可用：%s）",
                        self.module3_reason, torch.__version__, torch.cuda.is_available())
            return

        tokenizer = base = model = None
        try:
            from transformers import AutoTokenizer, AutoModelForCausalLM
            from peft import PeftModel

            tokenizer = AutoTokenizer.from_pretrained(LLM_ADAPTER_PATH, token=hf_token)
            tokenizer.pad_token = tokenizer.eos_token
            base = AutoModelForCausalLM.from_pretrained(
                LLM_BASE_MODEL,
                token=hf_token,
                device_map="auto",
                torch_dtype=torch.float16,
            )
            device_map = getattr(base, "hf_device_map", None) or {}
            if any(str(device).split(":", 1)[0] in {"cpu", "disk"} for device in device_map.values()):
                tokenizer = base = None
                self._disable_module3("顯示卡記憶體不足（可能有其他程式或另一個伺服器正在使用顯示卡）")
                return
            model = PeftModel.from_pretrained(base, LLM_ADAPTER_PATH)
            model.eval()
        except Exception as e:  # noqa: BLE001
            detail = f"{type(e).__name__}: {e}"
            self.module3_reason = "載入失敗：" + (detail if len(detail) <= 160 else detail[:157] + "...")
            log.warning("語言模型語意還原（Module 3）載入失敗，已停用，模組一、二照常運作：%s", detail, exc_info=True)
        else:
            self.tokenizer = tokenizer
            self.llm_model = model
            self.has_module3 = True
            log.info("語言模型語意還原（Module 3）已啟用")
            return

        tokenizer = base = model = None
        self._release_module3()

    def _release_module3(self):
        self.tokenizer = self.llm_model = None
        gc.collect()
        try:
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
        except Exception as error:  # noqa: BLE001
            log.warning("無法清理語言模型的 CUDA 快取（%s）", type(error).__name__)

    def _disable_module3(self, reason):
        self.has_module3 = False
        self.module3_reason = f"{reason}。{MODULE3_RESTART_HINT}"
        self._module3_warning = f"這次未使用語言模型語意還原。{self.module3_reason}"
        self._release_module3()
        log.warning("語言模型語意還原（Module 3）已停用：%s", self.module3_reason)

    # ── Module 1：特徵擷取 / 切割 ──────────────────────
    def extract_feature(self, y):
        import cv2
        import librosa

        cfg = self.cfg
        sr = cfg.get("sr", 44100)
        n_mels = cfg.get("n_mels", 64)
        n_fft = cfg.get("n_fft", 1024)
        hop_length = cfg.get("hop_length", 256)
        img_size = cfg.get("img_size", 64)
        n_mfcc = cfg.get("n_mfcc", 40)
        target_sec = cfg.get("target_sec", 0.40)
        tl = int(target_sec * sr)
        y = np.pad(y, (0, max(0, tl - len(y))))[:tl]
        mel = librosa.feature.melspectrogram(y=y, sr=sr, n_mels=n_mels, n_fft=n_fft, hop_length=hop_length)
        log_mel = cv2.resize(librosa.power_to_db(mel, ref=np.max), (img_size, img_size)).astype(np.float32)
        mfcc = librosa.feature.mfcc(y=y, sr=sr, n_mfcc=n_mfcc, n_fft=n_fft, hop_length=hop_length)
        mfcc_img = cv2.resize(mfcc, (img_size, img_size)).astype(np.float32)
        delta_img = cv2.resize(librosa.feature.delta(mfcc), (img_size, img_size)).astype(np.float32)
        ns = self.norm_stats
        log_mel = (log_mel - ns["mel_mean"]) / (ns["mel_std"] + 1e-8)
        mfcc_img = (mfcc_img - ns["mfcc_mean"]) / (ns["mfcc_std"] + 1e-8)
        delta_img = (delta_img - ns["delta_mean"]) / (ns["delta_std"] + 1e-8)
        return np.stack([log_mel, mfcc_img, delta_img], axis=0)

    def cut_segment(self, y, t):
        cfg = self.cfg
        sr = cfg.get("sr", 44100)
        pre = cfg.get("pre_sec", 0.02)
        post = cfg.get("post_sec", 0.25)
        s = max(0, int((t - pre) * sr))
        e = min(len(y), int((t + post) * sr))
        seg = y[s:e]
        return seg if len(seg) >= cfg.get("n_fft", 1024) * 2 else None

    def detect_keystrokes_by_energy(self, y, sr=44100, threshold_ratio=0.3, min_gap=0.1):
        frame_len = 512
        hop = 256
        energy = np.array([np.sum(y[i:i + frame_len] ** 2) for i in range(0, len(y) - frame_len, hop)])
        threshold = energy.max() * threshold_ratio
        times, last_t = [], -min_gap
        for i, e in enumerate(energy):
            t = i * hop / sr
            if e > threshold and (t - last_t) >= min_gap:
                times.append(t)
                last_t = t
        return times

    # ── Module 2：fuzzy 修正 ──────────────────────
    def apply_module2(self, noisy_sentence: str) -> str:
        if not self.has_module2:
            return noisy_sentence
        words = noisy_sentence.split()
        result = []
        for word in words:
            if len(word) < 3:
                result.append(word)
                continue
            candidates = self.fuzzy_match(word, self.word_list, top_n=1, min_confidence=0.6, verbose=False)  # 不把使用者打的字印到 log
            if candidates and candidates[0]["word"] != word:
                result.append(candidates[0]["word"])
            else:
                result.append(word)
        return " ".join(result)

    # ── Module 3：LLM 修正 ──────────────────────
    # v9更新：跟colab_eval_pipeline_v10.py的apply_module3()逐字一致
    # （這是實際拿到114句測試集67.59% BLEU時用的prompt格式），
    # 固定2組few-shot範例＋保守修正的instruction文字，缺一不可。
    _FEWSHOT_EXAMPLES = [
        ("i m nkt suee if i can dovit", "i m not sure if i can do it"),
        ("the weathee is nice todya", "the weather is nice today"),
    ]

    def apply_module3(self, noisy_text: str) -> str:
        with self._module3_lock:
            if not self.has_module3:
                return noisy_text
            try:
                return self._generate_module3(noisy_text)
            except Exception as error:  # noqa: BLE001
                reason = f"語言模型語意還原失敗（{type(error).__name__}）"

            # 離開 except 後再釋放，避免 traceback 持有生成中的模型與張量。
            self._disable_module3(reason)
            return noisy_text

    def _generate_module3(self, noisy_text: str) -> str:
        lines = [
            "### Instruction:",
            "The following is the output of a keyboard acoustic side-channel system.",
            "It contains spaces but may have letter recognition errors, missing letters, "
            "or missing spaces that cause two words to run together.",
            "Correct the letter errors and restore missing spaces. "
            "Make the smallest possible edit that produces a valid English sentence — "
            "if the input is already close to correct, keep the wording and meaning "
            "unchanged and only fix clear errors. Do not rewrite the sentence or change "
            "its meaning. Output only the corrected English sentence with no punctuation or extra text.",
            "",
        ]
        for ex_noisy, ex_correct in self._FEWSHOT_EXAMPLES:
            lines.append(f"### Input:\n{ex_noisy}")
            lines.append(f"### Output:\n{ex_correct}\n")
        lines.append(f"### Input:\n{noisy_text}")
        lines.append("### Output:\n")
        prompt = "\n".join(lines)

        inputs = self.tokenizer(prompt, return_tensors="pt", truncation=True, max_length=512)
        inputs = {k: v.to(self.device) for k, v in inputs.items()}
        input_len = inputs["input_ids"].shape[1]
        noisy_len = len(self.tokenizer.encode(noisy_text))

        with torch.no_grad():
            outputs = self.llm_model.generate(
                **inputs,
                max_new_tokens=noisy_len + 5,
                min_new_tokens=max(noisy_len - 5, 1),
                num_beams=4,
                do_sample=False,
                length_penalty=0.8,
                repetition_penalty=1.3,
                early_stopping=True,
                eos_token_id=self.tokenizer.eos_token_id,
                pad_token_id=self.tokenizer.eos_token_id,
            )
        new_tokens = outputs[0][input_len:]
        result = self.tokenizer.decode(new_tokens, skip_special_tokens=True)
        return result.split("\n")[0].strip()

    # ── 對外主要入口 ──────────────────────
    def predict(self, y, sr, events=None):
        """
        y: np.ndarray 音訊波形（librosa 讀進來的）
        sr: 取樣率
        events: [(time_sec, key_or_None), ...]；沒有的話用能量偵測自動切割
        """
        self.load()

        if not events:
            times = self.detect_keystrokes_by_energy(y, sr=sr)
            events = [(t, None) for t in times]
        if not events:
            raise ValueError("找不到任何按鍵事件，請確認音訊有清楚的敲鍵聲")

        segs, valid_events = [], []
        for t, key in events:
            seg = self.cut_segment(y, t)
            if seg is not None:
                segs.append(seg)
                valid_events.append((t, key))
        if not segs:
            raise ValueError("所有片段太短，無法提取特徵")

        feats = np.array([self.extract_feature(seg) for seg in segs])
        X = torch.tensor(feats).to(self.device)
        with torch.no_grad():
            logits = self.cnn_model(X)
            probs = torch.softmax(logits, dim=1).cpu().numpy()
            preds = logits.argmax(1).cpu().numpy()

        details = []
        tokens = []
        for i, (t, true_key) in enumerate(valid_events):
            pred_key = self.classes[preds[i]]
            confidence = float(probs[i].max())
            top3_idx = probs[i].argsort()[::-1][:3]
            top3 = [[self.classes[j], round(float(probs[i][j]), 4)] for j in top3_idx]
            entry = {"time": round(t, 4), "predicted": pred_key, "confidence": round(confidence, 4), "top3": top3}
            if true_key is not None:
                entry["ground_truth"] = true_key
                entry["correct"] = (pred_key == true_key)
            details.append(entry)
            tokens.append(" " if pred_key == "space" else pred_key)

        raw_prediction = "".join(tokens).strip()
        after_module2 = self.apply_module2(raw_prediction)
        with self._module3_lock:
            corrected = self.apply_module3(after_module2)
            # 在解鎖前保留這次的狀態，避免被下一個請求停用模型後覆蓋。
            module3_enabled = self.has_module3
            module3_reason = self.module3_reason
            module3_warning = self._module3_warning

        response = {
            "success": True,
            "total": len(details),
            "raw_prediction": raw_prediction,
            "after_module2": after_module2,
            "corrected": corrected,
            "module2_enabled": self.has_module2,
            "module3_enabled": module3_enabled,
            "module3_reason": module3_reason,
            "details": details,
        }
        if module3_warning:
            response["warning"] = module3_warning
        if details and all(r.get("ground_truth") is not None for r in details):
            correct_count = sum(1 for r in details if r.get("correct"))
            response["cnn_accuracy"] = round(correct_count / len(details), 4)
            # 由實際按鍵組成 ground truth 句子（給結果頁與報告書比對用）
            gt_tokens = [" " if r["ground_truth"] == "space" else r["ground_truth"] for r in details]
            response["ground_truth"] = "".join(gt_tokens).strip()
        return response
