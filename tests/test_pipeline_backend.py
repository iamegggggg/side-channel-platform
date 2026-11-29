"""語言模型（Module 3）載入失敗時，辨識管線的行為。不下載 Llama：transformers／peft 換成假的；
CNN 用 repo 內建的權重。需要 torch（requirements.txt 有），沒有就略過。"""
import os, sys, logging, io, types
from pathlib import Path
ROOT = str(Path(__file__).resolve().parents[1])
os.chdir(ROOT); sys.path.insert(0, ROOT)
os.environ.pop("HF_TOKEN", None)
try:
    import numpy as np, torch
    import models.keystroke.pipeline as PL
except ImportError as e:
    print("SKIP 缺少套件（" + str(e) + "），請先 pip install -r requirements.txt"); sys.exit(77)

ok = []
def check(name, cond, extra=""):
    ok.append(bool(cond)); print(("PASS " if cond else "FAIL ") + name + (("  → " + str(extra)) if (extra and not cond) else ""))

buf = io.StringIO(); h = logging.StreamHandler(buf); PL.log.addHandler(h); PL.log.setLevel(logging.INFO)
print("torch", torch.__version__, "cuda:", torch.cuda.is_available())
REAL_CUDA = torch.cuda.is_available()

def fresh():
    buf.truncate(0); buf.seek(0)
    return PL.KeystrokePipeline()

# 假的 transformers / peft（不下載 6GB 模型）
import transformers, peft
class FakeTok:
    eos_token = "<eos>"; pad_token = None
    @classmethod
    def from_pretrained(cls, *a, **k): return cls()
def patch(base_exc=None, peft_exc=None, tok_exc=None):
    class FakeTokenizer(FakeTok):
        @classmethod
        def from_pretrained(cls, *a, **k):
            if tok_exc: raise tok_exc
            return cls()
    class FakeLM:
        @classmethod
        def from_pretrained(cls, *a, **k):
            if base_exc: raise base_exc
            return cls()
    class FakePeft:
        @classmethod
        def from_pretrained(cls, base, path):
            if peft_exc: raise peft_exc
            o = cls(); o.eval = lambda: o; return o
    sys.modules['transformers'] = types.SimpleNamespace(AutoTokenizer=FakeTokenizer, AutoModelForCausalLM=FakeLM)
    sys.modules['peft'] = types.SimpleNamespace(PeftModel=FakePeft)

KEY = KeyError("base_model.model.model.layers.3.input_layernorm.weight")
real_avail = torch.cuda.is_available

# 1. 沒有 HF_TOKEN
p = fresh(); p._load_module3()
check("1 沒有 token：停用、原因寫明、不丟例外", not p.has_module3 and "HF_TOKEN" in (p.module3_reason or ""), p.module3_reason)

# 2. 有 token 但沒有 CUDA（CPU 版 torch）
os.environ["HF_TOKEN"] = "x"
torch.cuda.is_available = lambda: False
called = []
patch()
sys.modules['transformers'].AutoModelForCausalLM.from_pretrained = classmethod(lambda cls, *a, **k: called.append(1))
p = fresh(); p._load_module3()
check("2 沒有 CUDA：停用、原因含 CUDA、完全沒碰 Llama", not p.has_module3 and "CUDA" in p.module3_reason and not called, (p.module3_reason, called))
check("2b log 有原因、torch 版本與 CUDA 狀態", "未啟用" in buf.getvalue() and torch.__version__ in buf.getvalue() and "False" in buf.getvalue(), buf.getvalue())

# 2c. 沒 token 又沒 CUDA：兩個原因都列
os.environ.pop("HF_TOKEN"); p = fresh(); p._load_module3()
check("2c 兩個原因都列出", "HF_TOKEN" in p.module3_reason and "CUDA" in p.module3_reason, p.module3_reason)
os.environ["HF_TOKEN"] = "x"

# 3. 有 CUDA（假裝）但載入 Llama 丟 KeyError（accelerate 卸載到磁碟的情況）
torch.cuda.is_available = lambda: True
torch.cuda.empty_cache = lambda: None
for label, kw in (("Llama 載入", dict(base_exc=KEY)), ("LoRA 載入（PeftModel）", dict(peft_exc=KEY)), ("tokenizer", dict(tok_exc=OSError("401 gated repo")))):
    patch(**kw); p = fresh()
    try:
        p._load_module3(); raised = None
    except BaseException as e:  # noqa: BLE001
        raised = e
    check(f"3 {label}失敗：不丟例外、停用、原因含例外名稱", raised is None and not p.has_module3 and p.module3_reason.startswith("載入失敗：") and
          (("KeyError" in p.module3_reason) if "exc" in str(kw) and "tok" not in str(kw) else True), (raised, p.module3_reason))
    check(f"3b {label}失敗：log 有 traceback", "Traceback" in buf.getvalue() and "載入失敗" in buf.getvalue())
    check(f"3c {label}失敗：沒留下半套模型（llm_model、tokenizer 都是 None）", p.llm_model is None and p.tokenizer is None)
p = fresh(); patch(base_exc=KEY); p._load_module3()
check("3d 原因文字有 KeyError 與那個 key", "KeyError" in p.module3_reason and "layers.3.input_layernorm.weight" in p.module3_reason, p.module3_reason)
patch(base_exc=RuntimeError("x" * 500)); p = fresh(); p._load_module3()
check("3e 超長例外訊息被截短（畫面上不爆版）", len(p.module3_reason) <= 175, len(p.module3_reason))

# 4. 載入成功
patch(); p = fresh(); p._load_module3()
check("4 載入成功：啟用、沒有原因", p.has_module3 and p.module3_reason is None and p.llm_model is not None and p.tokenizer is not None)

# 5. 整條 load()+predict()：Llama 載入失敗時，模組一、二照常，回應帶原因
patch(base_exc=KEY)
torch.cuda.is_available = real_avail
os.environ["HF_TOKEN"] = "x"
PL.KeystrokePipeline._instance = None
pipe = PL.KeystrokePipeline.get()           # 先用真實的 CUDA 狀態建立（CNN 在 CPU 或 GPU 上載入都行，沒有 NVIDIA 顯示卡也能跑這個測試）
torch.cuda.is_available = lambda: True      # 只在載入語言模型這一步假裝有 CUDA，讓它走到「載入 Llama」
try:
    pipe.load(); raised = None
except BaseException as e:  # noqa: BLE001
    raised = e
check("5a load()：Llama 失敗不再讓整條管線失敗（ready=True、error=None）", raised is None and pipe.ready and pipe.error is None, (raised, pipe.error))
sr = 44100; y = (np.random.RandomState(0).randn(sr * 4) * 0.002).astype("float32")
events = []
for i, (t, k) in enumerate([(0.5, "h"), (1.0, "e"), (1.5, "l"), (2.0, "l"), (2.5, "o")]):
    s = int(t * sr); y[s:s + 800] += np.random.RandomState(i).randn(800).astype("float32") * 0.5 * np.hanning(800); events.append((t, k))
torch.cuda.is_available = real_avail   # predict 內的 CNN 用 self.device，不受影響
res = pipe.predict(y, sr, events=events)
check("5b predict()：成功、module3_enabled=False、帶 module3_reason", res["success"] and res["module3_enabled"] is False and "KeyError" in (res["module3_reason"] or ""), {k: res.get(k) for k in ("success", "module3_enabled", "module3_reason")})
check("5c 模組一有結果、corrected 等於模組二輸出（沒有 LLM 就原樣）", res["raw_prediction"] and res["corrected"] == res["after_module2"], res)
check("5d 模組二狀態照常回報", "module2_enabled" in res)
print("   raw:", res["raw_prediction"], "| m2:", res["after_module2"], "| m2 enabled:", res["module2_enabled"])
print(f"{sum(ok)}/{len(ok)}")
sys.exit(0 if all(ok) else 1)
