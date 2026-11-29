"""沒有 CUDA／沒有 token 時，偵測頁語言模型語意還原停用的畫面（中英）。"""
import os, re, sys
from lib import *

OUT = out_dir("module3_off")
D = load_prefix("detect")
ok = []
def check(name, cond, extra=""):
    ok.append(bool(cond)); print(("PASS " if cond else "FAIL ") + name + (("  → " + str(extra)) if (extra and not cond) else ""))
CJK = re.compile(r"[\u4e00-\u9fff]")

CUDA_R = "沒有可用的 CUDA（沒有 NVIDIA 顯示卡或裝的是 CPU 版 torch）"
CASES = [
    ("HF_TOKEN", "沒有設定 HF_TOKEN", "語言模型語意還原未啟用（沒有設定 HF_TOKEN）", "Language-model sentence restoration is off (HF_TOKEN is not set)"),
    ("CUDA", CUDA_R, f"語言模型語意還原未啟用（{CUDA_R}）", "Language-model sentence restoration is off (no usable CUDA (no NVIDIA GPU, or the CPU build of torch is installed))"),
    ("兩者", "沒有設定 HF_TOKEN，" + CUDA_R, f"語言模型語意還原未啟用（沒有設定 HF_TOKEN，{CUDA_R}）",
     "Language-model sentence restoration is off (HF_TOKEN is not set, no usable CUDA (no NVIDIA GPU, or the CPU build of torch is installed))"),
    ("KeyError", "載入失敗：KeyError: 'base_model.model.model.layers.3.input_layernorm.weight'",
     "語言模型語意還原未啟用（載入失敗：KeyError: 'base_model.model.model.layers.3.input_layernorm.weight'）",
     "Language-model sentence restoration is off (failed to load: KeyError: 'base_model.model.model.layers.3.input_layernorm.weight')"),
    ("無原因", None, "語言模型語意還原未啟用（原因不明）", "Language-model sentence restoration is off (reason unknown)"),
]

with sync_playwright() as p:
    b = launch(p)
    for tag, reason, zh, en in CASES:
        ctx, pg, errs = D["fresh"](b)
        body = D["ks"](gt="hello world", n=11, final="hello world", m3=False)
        if reason is not None: body["module3_reason"] = reason
        D["json_route"](pg, "**/api/keystroke/predict", body)
        pg.set_input_files("#dz-files", [D["WAV"], D["EVENTS"]]); pg.wait_for_timeout(300)
        D["run_and_wait"](pg)
        spans = pg.evaluate("[...document.querySelectorAll('#ks-meta span')].map(s=>s.textContent.trim())")
        check(f"{tag} 中文：顯示「{zh[:24]}…」", zh in spans, spans)
        check(f"{tag} 辨識沒有失敗：模組一、二結果照常顯示", "hello world" in pg.inner_text("#ks-final") and pg.is_visible("#ks-res"))
        pg.evaluate("window.SCA_setLang('en')"); pg.wait_for_timeout(500)
        spans = pg.evaluate("[...document.querySelectorAll('#ks-meta span')].map(s=>s.textContent.trim())")
        check(f"{tag} 英文版文字正確", en in spans, spans)
        check(f"{tag} 英文版 #ks-meta 沒有中文殘留", not CJK.search(pg.inner_text("#ks-meta")), pg.inner_text("#ks-meta"))
        if tag == "KeyError":
            pg.screenshot(path=f"{OUT}/en.png", full_page=True)
            pg.evaluate("window.SCA_setLang('zh')"); pg.wait_for_timeout(400)
            pg.screenshot(path=f"{OUT}/zh.png", full_page=True)
        check(f"{tag} 沒有 JS 錯誤", not errs, errs)
        ctx.close()

    # 啟用時：不出現未啟用字樣
    ctx, pg, errs = D["fresh"](b)
    D["json_route"](pg, "**/api/keystroke/predict", D["ks"](gt="hello world", n=11, final="hello world", m3=True))
    pg.set_input_files("#dz-files", [D["WAV"], D["EVENTS"]]); pg.wait_for_timeout(300)
    D["run_and_wait"](pg)
    t = pg.inner_text("#ks-meta")
    check("啟用：顯示「語言模型語意還原 啟用」、沒有未啟用字樣", "語言模型語意還原 啟用" in t and "未啟用" not in t and pg.evaluate("document.querySelectorAll('.m3-off').length") == 0, t)
    pg.evaluate("window.SCA_setLang('en')"); pg.wait_for_timeout(400)
    check("啟用：英文", "Language-model sentence restoration on" in pg.inner_text("#ks-meta"), pg.inner_text("#ks-meta"))
    ctx.close()

    # 手機寬度（長原因）
    ctx, pg, errs = D["fresh"](b, w=390, h=844)
    body = D["ks"](gt="hello world", n=11, final="hello world", m3=False); body["module3_reason"] = CASES[3][1]
    D["json_route"](pg, "**/api/keystroke/predict", body)
    pg.set_input_files("#dz-files", [D["WAV"], D["EVENTS"]]); pg.wait_for_timeout(300)
    D["run_and_wait"](pg)
    check("手機寬度：長原因不會撐出橫向捲動", pg.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth"),
          pg.evaluate("[document.documentElement.scrollWidth, document.documentElement.clientWidth]"))
    pg.screenshot(path=f"{OUT}/mobile.png", full_page=True)
    ctx.close()
    b.close()
print(f"{sum(ok)}/{len(ok)}")
sys.exit(0 if all(ok) else 1)
