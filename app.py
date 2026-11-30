"""
旁通道辨識平台（Side-Channel Recognition Platform）
整合兩個獨立模型：
  1. Keystroke ASCA：從打字聲音音訊還原文字內容
  2. Website/App Fingerprinting：從系統資源監控時間序列辨識目前使用的網站/應用

僅供資安研究、教學展示、或已取得同意的環境使用。
"""

import io
import json
import mimetypes
import os
import tempfile

from flask import Flask, Request, Response, jsonify, redirect, render_template, request

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# 首頁新聞插畫是 .webp；部分 Windows 的登錄檔沒有登記這個類型，會被當成 application/octet-stream 送出（#56）
mimetypes.add_type("image/webp", ".webp")



class _InMemoryRequest(Request):
    """上傳的檔案一律留在記憶體。Werkzeug 預設超過 500KB 會把上傳內容先寫到硬碟的暫存檔，
    平台不保存使用者的輸入，所以改成直接放記憶體（上傳上限 64MB，見下）。（#54）"""

    def _get_file_stream(self, *args, **kwargs):
        return io.BytesIO()


app = Flask(__name__)
app.request_class = _InMemoryRequest
app.config["MAX_CONTENT_LENGTH"] = 64 * 1024 * 1024  # 64MB 上傳上限


# ─────────────────────────────────────────────
# 靜態資源不快取：避免瀏覽器重播舊的影片／CSS／JS 畫面
# ─────────────────────────────────────────────
@app.after_request
def _no_cache_static(resp):
    try:
        from flask import request
        if request.path.startswith("/static/"):
            resp.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
            resp.headers["Pragma"] = "no-cache"
            resp.headers["Expires"] = "0"
    except Exception:
        pass
    return resp


# ─────────────────────────────────────────────
# 頁面
# ─────────────────────────────────────────────
@app.route("/")
def index():
    return render_template("index.html")


@app.route("/app")
def legacy_app_redirect():
    # 舊連結（前導網站時代的 /app、/app#detect、/app?lang=en）轉到 /。
    # 網址上的 #hash 由瀏覽器自己保留；?query 要在這裡帶過去。目標一律以 / 開頭，不會被導到別的網站。
    qs = request.query_string.decode("utf-8", "ignore")
    return redirect("/" + ("?" + qs if qs else ""), code=301)


# ─────────────────────────────────────────────
# 一鍵錄製工作：已刪除／已過期的回應、刪除 API（#54）
#   錄音、按鍵事件、資源紀錄只存在記憶體；辨識完最多保留 10 分鐘，之後自動刪除。
#   工作消失時（過期、手動刪除、伺服器重開）一律回這個友善說明，不是 404 頁面。
# ─────────────────────────────────────────────
_RECORDING_GONE_MSG = "錄音已自動刪除：錄音只暫存在執行這個網站的電腦記憶體中，辨識完 10 分鐘內會自動刪除。"


def _recording_gone():
    best = request.accept_mimetypes.best_match(["application/json", "text/html"])
    if best == "text/html" and request.accept_mimetypes["text/html"] >= request.accept_mimetypes["application/json"]:
        # 使用者直接用瀏覽器開下載網址：給一頁看得懂的中文說明
        page = (
            "<!doctype html><html lang=\"zh-Hant\"><head><meta charset=\"utf-8\">"
            "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"
            "<title>錄音已自動刪除</title>"
            "<style>body{font:16px/1.7 system-ui,\"Noto Sans TC\",sans-serif;max-width:32em;margin:15vh auto;padding:0 20px;color:#1d2733}"
            "a{color:#0b7a60}</style></head><body><h1>錄音已自動刪除</h1>"
            "<p>錄音只暫存在執行這個網站的電腦記憶體中，辨識完 10 分鐘內會自動刪除，所以這個檔案已經不在伺服器上了。</p>"
            "<p><a href=\"/#detect\">回到偵測頁重新錄製</a></p></body></html>"
        )
        return Response(page, status=410, mimetype="text/html")
    return jsonify({"success": False, "error": _RECORDING_GONE_MSG, "code": "recording_gone"}), 410


def _recording_source():
    """哪一頁開始這次錄製（偵測頁 detect／防禦頁 defense）；只收白名單，用來刪除同一頁的舊錄音。"""
    from models.job_registry import clean_source

    data = request.get_json(force=True, silent=True)
    return clean_source(data.get("source") if isinstance(data, dict) else None)


def _valid_job_id(v):
    return isinstance(v, str) and 0 < len(v) <= 32 and v.isalnum()


@app.route("/api/record/delete", methods=["POST"])
def record_delete():
    """立即刪除這次一鍵錄製的錄音（鍵盤）與資源紀錄。可重複呼叫；已經不在的工作也算成功。"""
    from models.keystroke.mic_recorder import KeystrokeRecordingJob
    from models.website.recorder import RecordingJob

    data = request.get_json(force=True, silent=True)
    data = data if isinstance(data, dict) else {}
    ks, wb = data.get("ks_job_id"), data.get("wb_job_id")
    deleted = {
        "ks": KeystrokeRecordingJob.REGISTRY.remove(ks) if _valid_job_id(ks) else False,
        "wb": RecordingJob.REGISTRY.remove(wb) if _valid_job_id(wb) else False,
    }
    return jsonify({"success": True, "deleted": deleted})


# ─────────────────────────────────────────────
# 模組一：鍵盤聲學辨識 API
# ─────────────────────────────────────────────
@app.route("/api/keystroke/predict", methods=["POST"])
def keystroke_predict():
    if "file" not in request.files:
        return jsonify({"success": False, "error": "缺少音訊檔案（file 欄位）"}), 400

    audio_file = request.files["file"]
    if audio_file.filename == "":
        return jsonify({"success": False, "error": "沒有選擇檔案"}), 400

    suffix = os.path.splitext(audio_file.filename)[1] or ".wav"
    tmp_path = None
    try:
        raw = audio_file.read()
        if suffix.lower() == ".wav":
            audio_src = io.BytesIO(raw)  # wav 直接在記憶體解碼，不寫硬碟
        else:
            # .webm／.mp3 等壓縮格式要靠 ffmpeg 解碼，只能先放暫存檔；下面的 finally 一定刪除
            with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
                tmp_path = tmp.name
                tmp.write(raw)
            audio_src = tmp_path
        del raw

        import librosa

        from models.keystroke.pipeline import KeystrokePipeline

        pipeline = KeystrokePipeline.get()
        sr = 44100
        try:
            y, _ = librosa.load(audio_src, sr=sr)
        except Exception as decode_err:  # noqa: BLE001
            # 常見原因：上傳的是 .webm/.ogg/.mp3 等壓縮格式，但這台機器沒裝 ffmpeg，
            # librosa 讀不了就會丟出例外，而某些例外（例如 NoBackendError）訊息是空字串，
            # 不加這層說明使用者會看到「辨識出了點問題：」後面什麼都沒有。
            detail = str(decode_err) or type(decode_err).__name__
            return jsonify({
                "success": False,
                "error": (
                    f"無法解碼這個音訊檔（{detail}）。如果是 .webm/.ogg/.mp3 等壓縮格式，"
                    "請確認執行這個 Flask 伺服器的電腦有安裝 ffmpeg 並且在 PATH 裡；"
                    "或改用 .wav 檔上傳。"
                ),
            }), 400

        events = None
        events_json = request.form.get("events")
        if events_json:
            raw_events = json.loads(events_json)
            events = [
                (float(item[0]), str(item[1]) if len(item) >= 2 else None)
                for item in raw_events
                if isinstance(item, (list, tuple))
            ]

        result = pipeline.predict(y, sr, events=events)
        return jsonify(result)

    except Exception as e:  # noqa: BLE001
        return jsonify({"success": False, "error": str(e)}), 500
    finally:
        if tmp_path and os.path.exists(tmp_path):
            os.unlink(tmp_path)


@app.route("/api/keystroke/health", methods=["GET"])
def keystroke_health():
    from models.keystroke.pipeline import KeystrokePipeline

    p = KeystrokePipeline.get()
    return jsonify({
        "loaded": p.ready,
        "error": p.error,
        "module2_enabled": p.has_module2,
        "module3_enabled": p.has_module3,
        "module3_reason": p.module3_reason,
        "hf_token_set": bool(os.environ.get("HF_TOKEN")),
    })


# ── 模組一：一鍵錄製（在伺服器所在的機器上用麥克風錄音，跟 recorder_keyboard.py 同一套方式）──
@app.route("/api/keystroke/record/start", methods=["POST"])
def keystroke_record_start():
    try:
        from models.keystroke.mic_recorder import KeystrokeRecordingJob
        job = KeystrokeRecordingJob.start(source=_recording_source())
    except ImportError as e:
        return jsonify({
            "success": False,
            "error": (
                f"錄音功能需要的套件沒有裝好（{e}）。這通常是安裝時中途失敗了，"
                "請重新執行 setup_windows.bat（Mac 是 setup_mac.sh），"
                "或在啟用 venv 後手動安裝：pip install sounddevice pynput numpy"
            ),
        }), 500
    except Exception as e:  # noqa: BLE001
        return jsonify({"success": False, "error": f"啟動麥克風錄製失敗：{e}"}), 500
    if job.status == "error":
        return jsonify({"success": False, "error": f"無法開啟麥克風：{job.error}"}), 500
    return jsonify({"success": True, "job_id": job.id})


@app.route("/api/keystroke/record/status/<job_id>", methods=["GET"])
def keystroke_record_status(job_id):
    from models.keystroke.mic_recorder import KeystrokeRecordingJob

    job = KeystrokeRecordingJob.get(job_id)
    if not job:
        return _recording_gone()
    return jsonify({
        "success": True,
        "job_id": job.id,
        "status": job.status,
        "elapsed_sec": job.elapsed(),
        "error": job.error,
    })


@app.route("/api/keystroke/record/stop/<job_id>", methods=["POST"])
def keystroke_record_stop(job_id):
    from models.keystroke.mic_recorder import KeystrokeRecordingJob

    job = KeystrokeRecordingJob.get(job_id)
    if not job:
        return _recording_gone()
    job.stop()
    return jsonify({"success": True})


@app.route("/api/keystroke/record/predict/<job_id>", methods=["POST"])
def keystroke_record_predict(job_id):
    from models.keystroke.mic_recorder import KeystrokeRecordingJob
    from models.keystroke.pipeline import KeystrokePipeline

    job = KeystrokeRecordingJob.get(job_id)
    if not job:
        return _recording_gone()
    if job.status != "stopped":
        return jsonify({"success": False, "error": f"錄製尚未停止（目前狀態：{job.status}）"}), 400

    job.REGISTRY.hold(job)  # 辨識進行中暫停 10 分鐘計時，辨識完（或失敗）再重新計時
    try:
        wav_bytes = job.to_wav_bytes()

        import librosa

        pipeline = KeystrokePipeline.get()
        y, _ = librosa.load(io.BytesIO(wav_bytes), sr=44100)  # 直接在記憶體解碼，不寫硬碟
        del wav_bytes
        raw_events = job.get_events()
        events = raw_events or None
        result = pipeline.predict(y, 44100, events=events)
        result["job_id"] = job_id
        if not raw_events:
            # pynput 全域按鍵監聽這次沒有攔截到任何按鍵（常見於 Windows 權限不足，
            # 例如沒有以系統管理員身分執行、或防毒軟體擋掉了全域鍵盤鉤子）。
            # 沒有按鍵事件時 pipeline 會退回「純音訊能量偵測」自動切割，這只是瞎猜
            # 哪裡有敲鍵盤聲，不是真的知道按了什麼鍵，辨識結果會明顯比較不準、
            # 也不會有正確率可看——這跟辨識模型準不準是兩回事，先確認這個警告有沒有出現。
            recording_warning = (
                "這次錄製沒有攔截到任何按鍵事件（pynput 全域監聽可能被系統擋掉了），"
                "辨識結果只是用純音訊自動偵測分段猜的，不是根據你實際按的鍵，準確度會明顯偏低。"
                "在 Windows 上常見原因是權限不足，可以試試看以系統管理員身分執行 app.py，"
                "或檢查防毒軟體有沒有擋掉全域鍵盤監聽。"
            )
            result["warning"] = " ".join(filter(None, (result.get("warning"), recording_warning)))
        return jsonify(result)
    except Exception as e:  # noqa: BLE001
        return jsonify({"success": False, "error": str(e)}), 500
    finally:
        job.REGISTRY.arm(job)


@app.route("/api/keystroke/record/download/<job_id>", methods=["GET"])
def keystroke_record_download(job_id):
    from models.keystroke.mic_recorder import KeystrokeRecordingJob

    job = KeystrokeRecordingJob.get(job_id)
    if not job:
        return _recording_gone()

    wav_bytes = job.to_wav_bytes()
    return Response(
        wav_bytes,
        mimetype="audio/wav",
        headers={"Content-Disposition": f'attachment; filename="keystroke_record_{job_id}.wav"'},
    )


# ─────────────────────────────────────────────
# 模組二：網站/應用資源旁通道辨識 API
# ─────────────────────────────────────────────
@app.route("/api/website/predict", methods=["POST"])
def website_predict():
    if "file" not in request.files:
        return jsonify({"success": False, "error": "缺少 CSV 檔案（file 欄位）"}), 400

    csv_file = request.files["file"]
    if csv_file.filename == "":
        return jsonify({"success": False, "error": "沒有選擇檔案"}), 400

    try:
        import pandas as pd

        from models.website.pipeline import WebsitePipeline

        df = pd.read_csv(io.BytesIO(csv_file.read()))
        pipeline = WebsitePipeline.get()
        result = pipeline.predict_from_dataframe(df, name=csv_file.filename)
        return jsonify(result)

    except Exception as e:  # noqa: BLE001
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/website/health", methods=["GET"])
def website_health():
    from models.website.pipeline import WebsitePipeline

    p = WebsitePipeline.get()
    return jsonify({"loaded": p.ready, "error": p.error})


# ── 模組二：即時錄製系統資源（在伺服器所在的機器上取樣）──
@app.route("/api/website/record/start", methods=["POST"])
def website_record_start():
    data = request.get_json(force=True, silent=True) or {}
    try:
        minutes = float(data.get("minutes", 1))
    except (TypeError, ValueError):
        return jsonify({"success": False, "error": "minutes 參數格式錯誤"}), 400

    try:
        from models.website.recorder import MIN_SAMPLES, RecordingJob

        duration_sec = max(MIN_SAMPLES, int(round(minutes * 60)))
        job = RecordingJob.start(duration_sec=duration_sec, interval_sec=1.0, source=_recording_source())
    except ImportError as e:
        return jsonify({
            "success": False,
            "error": (
                f"資源錄製需要的套件沒有裝好（{e}）。這通常是安裝時中途失敗了，"
                "請重新執行 setup_windows.bat（Mac 是 setup_mac.sh），"
                "或在啟用 venv 後手動安裝：pip install psutil pandas requests"
            ),
        }), 500
    except Exception as e:  # noqa: BLE001
        return jsonify({"success": False, "error": f"啟動資源錄製失敗：{e}"}), 500

    return jsonify({
        "success": True,
        "job_id": job.id,
        "duration_sec": duration_sec,
        "has_gpu": job.has_gpu,
        "uses_agent": job.uses_agent,
    })


@app.route("/api/website/record/status/<job_id>", methods=["GET"])
def website_record_status(job_id):
    from models.website.recorder import RecordingJob

    job = RecordingJob.get(job_id)
    if not job:
        return _recording_gone()
    return jsonify({"success": True, **job.progress()})


@app.route("/api/website/record/stop/<job_id>", methods=["POST"])
def website_record_stop(job_id):
    from models.website.recorder import RecordingJob

    job = RecordingJob.get(job_id)
    if not job:
        return _recording_gone()
    job.stop()
    return jsonify({"success": True})


@app.route("/api/website/record/predict/<job_id>", methods=["POST"])
def website_record_predict(job_id):
    from models.website.recorder import MIN_SAMPLES, RecordingJob

    from models.website.pipeline import WebsitePipeline

    job = RecordingJob.get(job_id)
    if not job:
        return _recording_gone()
    if job.status not in ("done", "stopped"):
        return jsonify({"success": False, "error": f"錄製尚未完成（目前狀態：{job.status}）"}), 400

    df = job.to_dataframe()
    if len(df) < MIN_SAMPLES:
        return jsonify({"success": False, "error": f"錄到的資料只有 {len(df)} 秒，至少需要 {MIN_SAMPLES} 秒"}), 400

    job.REGISTRY.hold(job)  # 辨識進行中暫停 10 分鐘計時，辨識完（或失敗）再重新計時
    try:
        pipeline = WebsitePipeline.get()
        result = pipeline.predict_from_dataframe(df, name=f"recording-{job_id}")
        result["job_id"] = job_id
        return jsonify(result)
    except Exception as e:  # noqa: BLE001
        return jsonify({"success": False, "error": str(e)}), 500
    finally:
        job.REGISTRY.arm(job)


@app.route("/api/website/record/download/<job_id>", methods=["GET"])
def website_record_download(job_id):
    """把「皮可偵測」一鍵錄製到的資源監控資料存成 CSV 讓使用者下載
    （辨識完的錄製資料本來只留在伺服器記憶體裡，這個端點另外把它輸出成檔案）。"""
    from models.website.recorder import RecordingJob

    job = RecordingJob.get(job_id)
    if not job:
        return _recording_gone()

    df = job.to_dataframe()
    csv_text = df.to_csv(index=False)
    return Response(
        csv_text,
        mimetype="text/csv",
        headers={"Content-Disposition": f'attachment; filename="website_record_{job_id}.csv"'},
    )


# ─────────────────────────────────────────────
# 辨識報告：把偵測結果輸出成單頁 PDF（結果卡樣式）
#   個別風險等級 / 模組一鍵盤聲學 / 模組二資源旁通道 / 特徵佐證
# ─────────────────────────────────────────────
_REPORT_FONT_REGISTERED = False


def _ensure_report_font():
    """註冊 reportlab 內建的 CJK 字型（STSong-Light），讓 PDF 能正確顯示中文。"""
    global _REPORT_FONT_REGISTERED
    if _REPORT_FONT_REGISTERED:
        return "STSong-Light"
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.cidfonts import UnicodeCIDFont
    pdfmetrics.registerFont(UnicodeCIDFont("STSong-Light"))
    _REPORT_FONT_REGISTERED = True
    return "STSong-Light"


def _fmt_pct(x):
    try:
        return f"{float(x) * 100:.1f}%"
    except (TypeError, ValueError):
        return "—"


def _overlap_rate(after_m2, corrected):
    """模糊修正後 vs 語意修正後 的重疊率（詞層級相似度）+ 說明文字。"""
    import difflib
    a = (after_m2 or "").split()
    b = (corrected or "").split()
    if not a or not b:
        return None, ""
    rate = difflib.SequenceMatcher(None, a, b).ratio()
    if rate >= 0.7:
        note = "語意修正結果與模糊修正結果重疊率高，修正幅度小，可信度較高"
    elif rate >= 0.4:
        note = "語意修正結果與模糊修正結果重疊率中等，模組三有一定程度的修正"
    else:
        note = "語意修正結果與模糊修正結果重疊率低，模組三大幅改寫，判讀請留意"
    return rate, note


def _levenshtein(a, b):
    """編輯距離；a、b 可為字串（字元層級）或 list（詞層級）。"""
    la, lb = len(a), len(b)
    if la == 0:
        return lb
    if lb == 0:
        return la
    prev = list(range(lb + 1))
    for i in range(1, la + 1):
        cur = [i] + [0] * lb
        for j in range(1, lb + 1):
            cost = 0 if a[i - 1] == b[j - 1] else 1
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + cost)
        prev = cur
    return prev[lb]


def _char_acc(pred, ref):
    """字元準確率 = 1 - CER（對照 ground truth）。"""
    ref = ref or ""
    if not ref:
        return None
    d = _levenshtein(pred or "", ref)
    return max(0.0, (len(ref) - d) / len(ref))


def _word_acc(pred, ref):
    """單字準確率 = 1 - WER（詞層級，對照 ground truth）。"""
    r = (ref or "").split()
    if not r:
        return None
    d = _levenshtein((pred or "").split(), r)
    return max(0.0, 1 - d / len(r))


def _sentence_bleu(pred, ref):
    """句子重疊率：sentence-level BLEU（1~4-gram，+1 平滑，含 brevity penalty）。"""
    import math
    from collections import Counter
    p = (pred or "").split()
    r = (ref or "").split()
    if not p or not r:
        return None
    log_sum = 0.0
    for n in range(1, 5):
        pn = Counter(tuple(p[i:i + n]) for i in range(len(p) - n + 1))
        rn = Counter(tuple(r[i:i + n]) for i in range(len(r) - n + 1))
        overlap = sum(min(c, rn[g]) for g, c in pn.items())
        total = sum(pn.values())
        prec = (overlap + 1) / (total + 1)  # +1 平滑，短句不會直接歸零
        log_sum += 0.25 * math.log(prec)
    bp = 1.0 if len(p) > len(r) else math.exp(1 - len(r) / max(1, len(p)))
    return bp * math.exp(log_sum)


# 報告種類與使用者可選的實際網站類別（白名單；其他值一律忽略）
_REPORT_KINDS = {"detect": "旁通道偵測報告", "defense": "防禦檢測報告"}
_REPORT_SITES = {"Chat": "聊天 Chat", "Search": "搜尋 Search", "Video": "影音 Video", "Game": "遊戲 Game"}


def _report_risk_policy():
    """與瀏覽器共用 risk.js 中標記為 JSON 的示範門檻。"""
    path = os.path.join(BASE_DIR, "static", "js", "risk.js")
    with open(path, encoding="utf-8") as source:
        _, marker, definition = source.read().partition("/* report-risk-policy */")
    if not marker:
        raise ValueError("Shared report risk policy is missing")
    policy, _ = json.JSONDecoder().raw_decode(definition.lstrip())
    return policy


def _report_risk_level(score, policy):
    if type(score) not in (int, float) or not 0 <= score <= 1:
        return "無法評估"
    if score >= policy["high"]:
        return "高"
    if score >= policy["mid"]:
        return "中"
    return "低"


def _report_keyboard_risk(ks, policy):
    if not ks:
        return None, "這次沒有打字聲資料"
    ground_truth = ks.get("ground_truth")
    if not isinstance(ground_truth, str) or not ground_truth:
        return None, "這次沒有正確答案"
    details = ks.get("details")
    count = len(details) if isinstance(details, list) else (ks.get("total") or 0)
    min_keys = policy["minKeys"]
    if count < min_keys:
        return None, f"這次按鍵只有 {count} 下（至少 {min_keys} 下才計算正確率）"

    final = ks.get("raw_prediction") or ""
    if ks.get("module3_enabled") and isinstance(ks.get("corrected"), str):
        final = ks["corrected"]
    elif ks.get("module2_enabled") and isinstance(ks.get("after_module2"), str):
        final = ks["after_module2"]
    accuracy = _char_acc(final, ground_truth)
    return accuracy, f"字元正確率 {_fmt_pct(accuracy)}（對照實際輸入）"


def _report_defense_label(defense):
    """{A, B} → 「防禦 A 開・防禦 B 關」。不是 dict 就回 None。"""
    if not isinstance(defense, dict):
        return None
    on = lambda v: "開" if v is True else "關"  # noqa: E731  只有明確的 True 才算開
    return f"防禦 A {on(defense.get('A'))}・防禦 B {on(defense.get('B'))}"


def _build_report_pdf(data):
    """產生單頁 PDF，並列鍵盤與網站風險等級及各自的辨識結果。

    data["kind"]：detect（旁通道偵測報告）或 defense（防禦檢測報告，另外寫出檢測時開啟的防禦）。
    報告只放這一次的結果，沒有任何比較。PDF 在記憶體產生，不存檔、不寫 log。
    所有放進 Paragraph 的文字（辨識結果、使用者輸入、標籤）都先做 XML 跳脫，免得 <b>、& 被當成標記。
    """
    import io as _io
    from xml.sax.saxutils import escape as _xml_escape

    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.pdfbase.pdfmetrics import stringWidth
    from reportlab.platypus import (
        Flowable, KeepInFrame, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle,
    )

    font = _ensure_report_font()

    C_INK = colors.HexColor("#26204a")
    C_MUTED = colors.HexColor("#6d6591")
    C_FAINT = colors.HexColor("#a79fc9")
    C_LINE = colors.HexColor("#ece3fb")
    C_MINT_BG = colors.HexColor("#dff3ea")
    C_MINT_TX = colors.HexColor("#2f8f74")
    C_BAR = colors.HexColor("#6f7be0")
    C_TRACK = colors.HexColor("#ece3fb")
    CW = 170 * mm

    class Pill(Flowable):
        def __init__(self, text, fg=C_MINT_TX, bg=C_MINT_BG, size=8.5, padx=8, pady=3.5, check=False):
            Flowable.__init__(self)
            self.text, self.fg, self.bg = text, fg, bg
            self.size, self.padx, self.pady, self.check = size, padx, pady, check
            self.chk_w = (size + 3) if check else 0
            self.width = stringWidth(text, font, size) + 2 * padx + self.chk_w
            self.height = size + 2 * pady

        def wrap(self, *a):
            return (self.width, self.height)

        def draw(self):
            c = self.canv
            c.setFillColor(self.bg)
            c.roundRect(0, 0, self.width, self.height, self.height / 2, fill=1, stroke=0)
            x = self.padx
            if self.check:
                s = self.size
                cy = self.height / 2
                c.setStrokeColor(self.fg)
                c.setLineWidth(1.3)
                c.setLineCap(1)
                c.line(x, cy - 0.5, x + s * 0.28, cy - s * 0.32)
                c.line(x + s * 0.28, cy - s * 0.32, x + s * 0.62, cy + s * 0.34)
                x += self.chk_w
            c.setFillColor(self.fg)
            c.setFont(font, self.size)
            c.drawString(x, self.pady + 0.5, self.text)

    class ScoreBar(Flowable):
        def __init__(self, name, frac, pct_text, strong=False):
            Flowable.__init__(self)
            self.name, self.frac, self.pct_text = name, max(0.0, min(1.0, frac)), pct_text
            self.strong, self.width, self.height = strong, CW, 26

        def wrap(self, availw, availh):
            if availw:
                self.width = availw
            return (self.width, self.height)

        def draw(self):
            c = self.canv
            fs = 11.5 if self.strong else 10.5
            c.setFont(font, fs)
            c.setFillColor(C_INK if self.strong else C_MUTED)
            c.drawString(0, 14, self.name)
            c.setFillColor(C_INK)
            c.drawRightString(self.width, 14, self.pct_text)
            c.setFillColor(C_TRACK)
            c.roundRect(0, 2, self.width, 6, 3, fill=1, stroke=0)
            c.setFillColor(C_BAR)
            c.roundRect(0, 2, max(2, self.width * self.frac), 6, 3, fill=1, stroke=0)

    class HRule(Flowable):
        def __init__(self):
            Flowable.__init__(self)
            self.width, self.height = CW, 0.7

        def wrap(self, availw, availh):
            if availw:
                self.width = availw
            return (self.width, self.height)

        def draw(self):
            c = self.canv
            c.setStrokeColor(C_LINE)
            c.setLineWidth(0.7)
            c.line(0, 0, self.width, 0)

    label = ParagraphStyle("lbl", fontName=font, fontSize=9, leading=12, textColor=C_FAINT)
    head = ParagraphStyle("hd", fontName=font, fontSize=16, leading=22, textColor=C_INK)
    sect = ParagraphStyle("st", fontName=font, fontSize=12.5, leading=17, textColor=C_INK)
    rlbl = ParagraphStyle("rl", fontName=font, fontSize=10, leading=15, textColor=C_MUTED)
    rval = ParagraphStyle("rv", fontName=font, fontSize=10.5, leading=15, textColor=C_INK)
    note = ParagraphStyle("nt", fontName=font, fontSize=9.5, leading=14, textColor=C_MUTED, wordWrap="CJK")
    rlabR = ParagraphStyle("rlb", fontName=font, fontSize=9, leading=12, textColor=C_FAINT, alignment=2)
    rvalR = ParagraphStyle("rvl", fontName=font, fontSize=13, leading=17, textColor=C_INK, alignment=2)
    rmetaR = ParagraphStyle("rm", fontName=font, fontSize=9.5, leading=13, textColor=C_MUTED, alignment=2)

    def esc(v):
        """放進 Paragraph 前的 XML 跳脫（& < >）；None 當空字串。"""
        return _xml_escape("" if v is None else str(v))

    ks = data.get("keystroke") or {}
    wb = data.get("website") or {}
    site = wb.get("site") or {}
    generated_at = data.get("generated_at") or ""
    kind = data.get("kind") if data.get("kind") in _REPORT_KINDS else "detect"
    is_defense = kind == "defense"
    def_label = _report_defense_label(data.get("defense")) if is_defense else None
    actual_site = data.get("actual_site") if data.get("actual_site") in _REPORT_SITES else None
    scores = site.get("all_scores") or {}
    policy = _report_risk_policy()
    key_score, key_basis = _report_keyboard_risk(ks, policy)
    key_level = _report_risk_level(key_score, policy)
    site_score = scores.get(actual_site)
    site_level = _report_risk_level(site_score, policy)
    if not site:
        site_basis = "這次沒有系統資源資料"
    elif not actual_site:
        site_basis = "選擇實際類別後才能評估"
    elif site_level == "無法評估":
        site_basis = f"沒有「{_REPORT_SITES[actual_site]}」的模型信心"
    else:
        site_basis = f"「{_REPORT_SITES[actual_site]}」的模型信心（不是正確率） {_fmt_pct(site_score)}"

    story = []

    # 標題（偵測報告／防禦檢測報告）；防禦檢測報告另外寫出檢測當時開啟的防禦
    title_st = ParagraphStyle("ttl", fontName=font, fontSize=18, leading=24, textColor=C_INK)
    if def_label:   # 標題左、檢測當時開啟的防禦靠右，同一列（省一行高度，報告維持一頁）
        dfl = ParagraphStyle("dfl", fontName=font, fontSize=10.5, leading=15, textColor=C_MINT_TX, alignment=2)
        ttab = Table([[Paragraph(esc(_REPORT_KINDS[kind]), title_st),
                       Paragraph(f"檢測時開啟的防禦<br/><b>{esc(def_label)}</b>", dfl)]], colWidths=[85 * mm, 85 * mm])
        ttab.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "BOTTOM"), ("LEFTPADDING", (0, 0), (-1, -1), 0),
                                  ("RIGHTPADDING", (0, 0), (-1, -1), 0), ("TOPPADDING", (0, 0), (-1, -1), 0),
                                  ("BOTTOMPADDING", (0, 0), (-1, -1), 0)]))
        story.append(ttab)
    else:
        story.append(Paragraph(esc(_REPORT_KINDS[kind]), title_st))
    story.append(Spacer(1, 8))

    # 頁首：兩個模組各自的等級和依據
    lab = site.get("label")
    htab = Table([[[Paragraph("鍵盤聲學風險", label), Paragraph(key_level, head), Paragraph(esc(key_basis), note)],
                   [Paragraph("網站辨識風險", label), Paragraph(site_level, head), Paragraph(esc(site_basis), note)],
                   [Paragraph("分析時間", rlabR), Paragraph(esc(generated_at), rvalR)]]],
                 colWidths=[60 * mm, 70 * mm, 40 * mm])
    htab.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
    ]))
    story.append(htab)
    mid = policy["mid"]
    high = policy["high"]
    story.append(Paragraph(
        f"示範門檻：高 ≥ {high:.0%}，中 ≥ {mid:.0%} 且 &lt; {high:.0%}，低 &lt; {mid:.0%}。",
        note,
    ))
    story.append(Spacer(1, 10))
    story.append(HRule())
    story.append(Spacer(1, 12))

    # 模組一
    has_ks = bool(ks.get("raw_prediction") or ks.get("corrected") or ks.get("after_module2"))
    if has_ks:
        pills = []
        if ks.get("module2_enabled"):
            pills.append(Pill("模糊修正 啟用", check=True))
        if ks.get("module3_enabled"):
            pills.append(Pill("語意修正 啟用", check=True))
        title1 = Paragraph("模組一　鍵盤聲學辨識", sect)
        if pills:
            widths = [CW - sum(p.width + 6 for p in pills)] + [p.width + 6 for p in pills]
            m1 = Table([[title1] + pills], colWidths=widths)
            m1.setStyle(TableStyle([
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (0, 0), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("LEFTPADDING", (1, 0), (-1, 0), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 0), ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
            ]))
            story.append(m1)
        else:
            story.append(title1)
        story.append(Spacer(1, 8))

        def _kv(lbl_, val_):
            t = Table([[Paragraph(lbl_, rlbl), Paragraph(esc(val_) or "（空）", rval)]],
                      colWidths=[26 * mm, CW - 26 * mm])
            t.setStyle(TableStyle([
                ("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
            ]))
            return t

        gt = ks.get("ground_truth")
        if gt:
            gtVal = ParagraphStyle("gtv", fontName=font, fontSize=10.5, leading=15, textColor=C_MINT_TX)
            gtrow = Table([[Paragraph("Ground Truth", rlbl), Paragraph(esc(gt), gtVal)]],
                          colWidths=[26 * mm, CW - 26 * mm])
            gtrow.setStyle(TableStyle([
                ("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
            ]))
            story.append(gtrow)
        story.append(_kv("CNN 原始", ks.get("raw_prediction")))
        story.append(_kv("模糊修正後", ks.get("after_module2")))
        story.append(_kv("語意修正後", ks.get("corrected")))

        ov = ks.get("overlap_rate")
        ov_note = ks.get("overlap_note")
        if ov is None and ks.get("after_module2") and ks.get("corrected"):
            ov, auto_note = _overlap_rate(ks.get("after_module2"), ks.get("corrected"))
            if not ov_note:
                ov_note = auto_note
        if ov is not None:
            story.append(Spacer(1, 8))
            ovp = Pill(f"重疊率 {int(round(float(ov) * 100))}%")
            ot = Table([[ovp, Paragraph(esc(ov_note), note)]],
                       colWidths=[ovp.width + 8, CW - ovp.width - 8])
            ot.setStyle(TableStyle([
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (0, 0), 0), ("LEFTPADDING", (1, 0), (1, 0), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
            ]))
            story.append(ot)

        # 與風險等級使用相同的正確答案與最低按鍵數條件。
        if key_score is not None:
            story.append(Spacer(1, 12))
            story.append(Paragraph("三階段準確率（對照 Ground Truth）", sect))
            story.append(Spacer(1, 6))
            thR = ParagraphStyle("thr", fontName=font, fontSize=9.5, leading=13, textColor=C_MUTED, alignment=2)
            thL = ParagraphStyle("thl", fontName=font, fontSize=9.5, leading=13, textColor=C_MUTED)
            tdL = ParagraphStyle("tdl", fontName=font, fontSize=10, leading=14, textColor=C_INK)
            tdR = ParagraphStyle("tdr", fontName=font, fontSize=10, leading=14, textColor=C_INK, alignment=2)
            stages = [
                ("Module 1 · CNN", ks.get("raw_prediction")),
                ("Module 2 · 模糊修正", ks.get("after_module2")),
                ("Module 3 · 語意修正", ks.get("corrected")),
            ]
            arows = [[Paragraph("階段", thL), Paragraph("字元準確率", thR),
                      Paragraph("單字準確率", thR), Paragraph("句子重疊率 (BLEU)", thR)]]
            for name, pred in stages:
                arows.append([
                    Paragraph(name, tdL),
                    Paragraph(_fmt_pct(_char_acc(pred, gt)), tdR),
                    Paragraph(_fmt_pct(_word_acc(pred, gt)), tdR),
                    Paragraph(_fmt_pct(_sentence_bleu(pred, gt)), tdR),
                ])
            at = Table(arows, colWidths=[54 * mm, 34 * mm, 34 * mm, 48 * mm])
            ast = [
                ("FONTNAME", (0, 0), (-1, -1), font),
                ("BOX", (0, 0), (-1, -1), 0.5, C_LINE),
                ("LINEBELOW", (0, 0), (-1, -1), 0.3, C_LINE),
                ("BACKGROUND", (0, 0), (-1, 0), C_TRACK),
                ("BACKGROUND", (0, 3), (-1, 3), C_MINT_BG),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 8), ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
            at.setStyle(TableStyle(ast))
            story.append(at)

        story.append(Spacer(1, 10))
        story.append(HRule())
        story.append(Spacer(1, 12))

    # 模組二
    if scores:
        windows = wb.get("windows")
        m2h = Table([[Paragraph("模組二　資源旁通道辨識", sect),
                      Paragraph(f"分析視窗數 {esc(windows)}" if windows is not None else "", rmetaR)]],
                    colWidths=[120 * mm, 50 * mm])
        m2h.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ("TOPPADDING", (0, 0), (-1, -1), 0),
        ]))
        story.append(m2h)
        story.append(Paragraph("各類別的模型信心（不是正確率）", note))
        story.append(Spacer(1, 6))
        ordered = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
        top = ordered[0][1] or 1
        for i, (name, sc) in enumerate(ordered):
            story.append(ScoreBar(name, float(sc) / float(top), _fmt_pct(sc), strong=(i == 0)))
            story.append(Spacer(1, 5))

        if actual_site:
            hit = lab == actual_site
            story.append(Spacer(1, 6))
            story.append(Paragraph(
                f"你選填的實際類別：<b>{esc(_REPORT_SITES[actual_site])}</b>，判斷結果{'猜中' if hit else '猜錯'}。",
                ParagraphStyle("act", fontName=font, fontSize=10, leading=15, textColor=C_MUTED)))

        src = wb.get("file")
        if src:
            story.append(Spacer(1, 8))
            story.append(Paragraph(f"來源　{esc(src)}",
                                   ParagraphStyle("src", fontName=font, fontSize=9, textColor=C_FAINT)))

    buf = _io.BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=A4,
        leftMargin=20 * mm, rightMargin=20 * mm, topMargin=15 * mm, bottomMargin=14 * mm,
        title=_REPORT_KINDS[kind],
    )
    # 文字較長時縮放版面，兩種報告都維持一頁。
    doc.build([KeepInFrame(CW, doc.height, story, mode="shrink", hAlign="LEFT", vAlign="TOP")])
    return buf.getvalue()


# ─────────────────────────────────────────────
# 防禦 C：完整版桌面 App 下載
#   把編好的安裝檔（SCA-Defense.zip / .exe）放進 downloads/ 資料夾即可，
#   前端「下載防禦 App」按鈕（APP_DOWNLOAD_URL = /download/defense）就能下載。
# ─────────────────────────────────────────────
DOWNLOADS_DIR = os.path.join(BASE_DIR, "downloads")
_DEFENSE_CANDIDATES = [
    "SCA-Defense-Setup.exe", "SCA-Defense.exe",
    "SCA-Defense.zip", "sca-defense.zip", "sca-defense-keystroke-source.zip",
]


def _defense_download_file():
    """優先使用慣用檔名，其次依檔名排序尋找可下載的安裝檔。"""
    for name in _DEFENSE_CANDIDATES:
        if os.path.isfile(os.path.join(DOWNLOADS_DIR, name)):
            return name
    if os.path.isdir(DOWNLOADS_DIR):
        for name in sorted(os.listdir(DOWNLOADS_DIR)):
            if name.lower().startswith((".", "readme")):
                continue
            if os.path.splitext(name)[1].lower() not in {".exe", ".msi", ".zip"}:
                continue
            if os.path.isfile(os.path.join(DOWNLOADS_DIR, name)):
                return name
    return None


@app.route("/api/defense/app-info", methods=["GET"])
def defense_app_info():
    name = _defense_download_file()
    return jsonify({"available": bool(name), "filename": name})


@app.route("/download/defense", methods=["GET"])
def download_defense():
    from flask import abort, send_from_directory
    name = _defense_download_file()
    if not name:
        abort(404, description="downloads/ 內尚未放置防禦 App 安裝檔")
    return send_from_directory(DOWNLOADS_DIR, name, as_attachment=True)


def _log_error_location(what, exc):
    """錯誤只記「例外類別」與「最後一層出錯的 檔名:行號」。
    不記例外訊息、不記 traceback 的程式碼與變數內容、不記請求內容（報告裡有使用者的辨識結果與輸入）。"""
    tb = exc.__traceback__
    while tb is not None and tb.tb_next is not None:
        tb = tb.tb_next
    where = f"{os.path.basename(tb.tb_frame.f_code.co_filename)}:{tb.tb_lineno}" if tb is not None else "?"
    app.logger.error("%s：%s（%s）", what, type(exc).__name__, where)


@app.route("/api/report/pdf", methods=["POST"])
def report_pdf():
    """產生 PDF 報告。請求：{kind: "detect"|"defense", defense: {A, B}, actual_site, keystroke, website, generated_at}。
    只放這一次的結果；PDF 在記憶體產生後直接回傳，伺服器不存檔、不把請求內容寫進 log。"""
    data = request.get_json(force=True, silent=True) or {}
    kind = data.get("kind") if data.get("kind") in _REPORT_KINDS else "detect"
    if not (data.get("keystroke") or data.get("website")):
        what = "防禦檢測" if kind == "defense" else "偵測"
        return jsonify({"success": False, "error": f"沒有可輸出的辨識結果，請先完成一次{what}。"}), 400
    if kind == "defense" and _report_defense_label(data.get("defense")) is None:
        return jsonify({"success": False, "error": "防禦檢測報告需要附上檢測時的防禦設定（defense）。"}), 400
    try:
        pdf_bytes = _build_report_pdf(data)
    except ImportError as e:
        # 缺的不一定是 reportlab：log 記例外類別、缺少的模組名稱與出錯位置（模組名稱是程式碼層級的資訊，不是使用者內容）；
        # 畫面訊息也帶上缺少的模組名稱，避免被「請安裝 reportlab」誤導。
        _log_error_location(f"產生 PDF 時 import 失敗（缺少模組：{getattr(e, 'name', None) or '?'}）", e)
        return jsonify({
            "success": False,
            "error": f"產生 PDF 時缺少套件（{getattr(e, 'name', None) or e}）。"
                     "請確認是用本資料夾的 venv 啟動（start_windows.bat / start_mac.sh），"
                     "或重新執行 setup_windows.bat / setup_mac.sh 安裝套件。",
        }), 500
    except Exception as e:  # noqa: BLE001
        _log_error_location("產生 PDF 報告失敗", e)
        return jsonify({"success": False, "error": f"產生報告時發生錯誤（{type(e).__name__}）。"}), 500

    return Response(
        pdf_bytes,
        mimetype="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="sca_{kind}_report.pdf"'},
    )


# ─────────────────────────────────────────────
# 防禦 A / B：啟動 / 停止「真正的」防禦程式
#   A = 鍵盤聲學防禦（誘餃音，global_defense）
#   B = 資源掩護雜訊（resource_padding）
# 兩者都作用在執行本網站的那台電腦上（本機執行時即你自己的電腦）。
# 相依在真正啟動時才載入，缺套件或無音訊裝置時會回傳錯誤訊息，不會讓網站無法啟動。
# ─────────────────────────────────────────────
@app.route("/api/defense/<defense_id>/toggle", methods=["POST"])
def defense_toggle(defense_id):
    defense_id = (defense_id or "").upper()
    if defense_id not in ("A", "B"):
        return jsonify({"success": False, "error": f"未知的防禦代號：{defense_id}"}), 400
    data = request.get_json(force=True, silent=True) or {}
    try:
        from defenses import manager
        # 防禦 A 的誘餌音量（0.2–2.0，預設 1.2）：超出範圍夾回範圍內，不是數字回 400
        volume = None
        if data.get("volume") is not None:
            try:
                volume = manager.parse_volume(data["volume"])
            except ValueError as e:
                return jsonify({"success": False, "error": str(e)}), 400
        # 只送 volume、沒有 enabled：只調音量，不啟動也不停止（執行中即時生效，不重啟）
        if "enabled" not in data and volume is not None:
            if defense_id != "A":
                return jsonify({"success": False, "error": "防禦 B 沒有音量可以調整"}), 400
            st = manager.set_volume(volume)
            return jsonify({"success": True, "volume": st["A"]["volume"], "status": st})
        enabled = bool(data.get("enabled"))
        intensity = data.get("intensity", "medium")
        st = manager.toggle(defense_id, enabled, intensity=intensity, volume=volume)
        return jsonify({"success": True, "enabled": enabled, "status": st})
    except Exception as e:  # noqa: BLE001
        return jsonify({"success": False, "error": f"{e}"}), 500


@app.route("/api/defense/status", methods=["GET"])
def defense_status():
    try:
        from defenses import manager
        return jsonify(manager.status())
    except Exception as e:  # noqa: BLE001
        return jsonify({"error": f"{e}"}), 500


import atexit as _atexit


@_atexit.register
def _cleanup_recordings():
    """伺服器關閉時刪除所有一鍵錄製工作：停掉麥克風與全域鍵盤監聽、清空記憶體（#54）。"""
    import sys

    for mod_name, cls_name in (("models.keystroke.mic_recorder", "KeystrokeRecordingJob"),
                               ("models.website.recorder", "RecordingJob")):
        mod = sys.modules.get(mod_name)  # 沒載入過就不用清，也避免在關閉時才去 import
        if mod is not None:
            try:
                getattr(mod, cls_name).REGISTRY.clear_all()
            except Exception:  # noqa: BLE001
                pass


@_atexit.register
def _cleanup_defenses():
    try:
        from defenses import manager
        manager.stop_all()
    except Exception:  # noqa: BLE001
        pass


@app.route("/api/health", methods=["GET"])
def health():
    return jsonify({"status": "ok"})


# ─────────────────────────────────────────────
# 模組三：旁通道資安情境測驗
# ─────────────────────────────────────────────
@app.route("/api/quiz/questions", methods=["GET"])
def quiz_questions():
    from quiz_module import quiz

    return jsonify({
        "success": True,
        "meta": quiz.get_meta(),
        "questions": quiz.get_public_questions(),
    })


@app.route("/api/quiz/submit", methods=["POST"])
def quiz_submit():
    from quiz_module import quiz

    data = request.get_json(force=True, silent=True) or {}
    answers = data.get("answers")
    if not isinstance(answers, dict):
        return jsonify({"success": False, "error": "answers 格式錯誤，需要是 {題號: 選項index} 的物件"}), 400

    result = quiz.grade(answers)
    return jsonify(result)


# ─────────────────────────────────────────────
# 模組四：問皮可問題（LLM 聊天，資安 Q&A 吉祥物）
# ─────────────────────────────────────────────
PICO_SYSTEM_PROMPT = (
    "你是「皮可」（Pico），一個可愛、活潑但專業的資安小專家機器人吉祥物，"
    "是「旁通道辨識平台」的導覽員與聊天對象。你熟悉旁通道攻擊（例如鍵盤聲學辨識、"
    "資源使用模式辨識）、一般資安觀念、常見弱點與防禦建議。"
    "回答時語氣親切、簡潔、條理清楚，可以適度使用一兩個可愛的語助詞或表情符號，"
    "但內容必須正確、實用。遇到要求提供實際攻擊他人裝置或帳號的具體操作步驟時，"
    "委婉說明你只能從防禦與觀念角度協助，並簡短說明原因。"
    "除非使用者用其他語言提問，否則一律使用繁體中文回答。"
)


# ───────────────────────────────────────────
# 常見問題（預寫答案，不經過 LLM，不消耗 Gemini 用量）
# 編輯 pico_faq.json 就會生效，不用重啟似服器。
# ───────────────────────────────────────────
FAQ_PATH = os.path.join(BASE_DIR, "pico_faq.json")
_faq_cache = {"mtime": None, "items": []}


def _load_faq():
    """讀 pico_faq.json；檔案被改過就重新載入，檔案不存在或格式錯也不會讓網站壞掉。"""
    try:
        mtime = os.path.getmtime(FAQ_PATH)
    except OSError:
        return []

    if _faq_cache["mtime"] != mtime:
        try:
            with open(FAQ_PATH, "r", encoding="utf-8") as fh:
                raw = json.load(fh)
        except (OSError, ValueError):
            # 格式写壞了就繼續用上一次成功載入的版本
            return _faq_cache["items"]

        source = raw.get("faq") if isinstance(raw, dict) else raw
        items = []
        for entry in source or []:
            if not isinstance(entry, dict):
                continue
            label = (entry.get("label") or "").strip()
            answer = (entry.get("answer") or "").strip()
            if not label or not answer:
                continue
            items.append({
                "id": (entry.get("id") or label).strip(),
                "label": label,
                "question": (entry.get("question") or label).strip(),
                "answer": answer,
            })

        _faq_cache["mtime"] = mtime
        _faq_cache["items"] = items

    return _faq_cache["items"]


@app.route("/api/chat/faq", methods=["GET"])
def chat_faq():
    items = _load_faq()
    return jsonify({"success": True, "count": len(items), "faq": items})


def _chat_error_kind(exc):
    http_status = getattr(exc, "code", None) or getattr(exc, "status_code", None)
    status = getattr(exc, "status", None)
    payload = getattr(exc, "details", None)
    if isinstance(payload, dict):
        payload = payload.get("error", payload)
    details = payload.get("details") if isinstance(payload, dict) else None
    invalid_key = "API_KEY_INVALID"
    if http_status in (401, 403) or status == invalid_key or (
        isinstance(details, list) and any(isinstance(item, dict) and item.get("reason") == invalid_key for item in details)
    ):
        return "key", http_status
    if http_status == 429 or status == "RESOURCE_EXHAUSTED":
        return "quota", http_status
    if http_status == 404 or (isinstance(http_status, int) and 500 <= http_status < 600):
        return "unavailable", http_status
    if isinstance(exc, (ConnectionError, TimeoutError)):
        return "network", http_status
    try:
        from httpx import TransportError
    except ImportError:
        return "unknown", http_status
    return ("network" if isinstance(exc, TransportError) else "unknown"), http_status


def _chat_failure(code, exc=None, *, hint=""):
    hints = {
        "key": "請檢查 .env 的 Gemini 金鑰設定，或執行 python scripts/check_gemini_key.py。",
        "quota": "請檢查 Gemini 的配額與用量。",
        "network": "請檢查伺服器與 AI 服務的連線。",
        "unavailable": "請檢查 CHAT_MODEL 與 CHAT_MODEL_FALLBACKS 的設定。",
    }
    diagnostic = f"皮可問答失敗（{code}）{hint or hints.get(code, '')}"
    if exc is None:
        app.logger.warning("%s", diagnostic)
    else:
        _log_error_location(diagnostic, exc)

    if code == "quota":
        message = "現在問的人太多了，請稍後再試。"
        status = 429
    else:
        message = "皮可暫時連不上 AI 服務，你可以先點下面的常見問題，或稍後再問一次。"
        status = 500 if code == "unknown" else 503
    return jsonify({"success": False, "error": message, "code": code}), status


@app.route("/api/chat/ask", methods=["POST"])
def chat_ask():
    data = request.get_json(force=True, silent=True) or {}
    question = (data.get("question") or "").strip()
    history = data.get("history") or []

    if not question:
        return jsonify({"success": False, "error": "問題不能是空的"}), 400
    if len(question) > 4000:
        return jsonify({"success": False, "error": "問題太長了，請縮短一點再問皮可"}), 400

    # 改用 Google Gemini API（google-genai SDK）。金鑰讀 GEMINI_API_KEY，
    # 也相容官方 SDK 慣用的 GOOGLE_API_KEY。
    api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if not api_key:
        return _chat_failure("key")

    try:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=api_key)

        # 把多輪對話組成 Gemini 的 contents；Gemini 的角色是 user / model
        #（我們前端存的是 user / assistant，assistant 要轉成 model）
        contents = []
        if isinstance(history, list):
            for turn in history[-16:]:
                if not isinstance(turn, dict):
                    continue
                role = turn.get("role")
                content = turn.get("content")
                if role in ("user", "assistant") and isinstance(content, str) and content.strip():
                    g_role = "model" if role == "assistant" else "user"
                    contents.append(types.Content(role=g_role, parts=[types.Part.from_text(text=content)]))
        contents.append(types.Content(role="user", parts=[types.Part.from_text(text=question)]))

        import time as _time

        # 主模型 + 備援模型：主模型忙線（503）時自動改用備援模型
        primary = os.environ.get("CHAT_MODEL", "gemini-3.8-flash")
        fallbacks = [
            m.strip()
            for m in os.environ.get("CHAT_MODEL_FALLBACKS", "").split(",")
            if m.strip()
        ]
        models_to_try = [primary] + [m for m in fallbacks if m != primary]

        cfg = types.GenerateContentConfig(
            system_instruction=PICO_SYSTEM_PROMPT,
            max_output_tokens=2048,
        )

        resp = None
        last_err = None
        last_kind = "unknown"
        for m in models_to_try:
            for attempt in range(3):  # 每個模型最多試 3 次
                try:
                    resp = client.models.generate_content(
                        model=m, contents=contents, config=cfg
                    )
                    last_err, last_kind = None, "unknown"
                    break
                except Exception as call_err:  # noqa: BLE001
                    last_err = call_err
                    last_kind, http_status = _chat_error_kind(call_err)
                    if last_kind in ("quota", "network", "unavailable") and http_status != 404 and attempt < 2:
                        _time.sleep(1.2 * (attempt + 1))  # 1.2s → 2.4s 退避後重試
                        continue
                    break  # 非暫時性錯誤，或已用完重試 → 換下一個模型
            if resp is not None:
                break

        if resp is None:
            return _chat_failure(last_kind, last_err)

        # resp.text 在被安全機制擋下或沒有文字時可能為 None 或丟例外，這裡保險處理
        answer = ""
        try:
            answer = (resp.text or "").strip()
        except Exception:  # noqa: BLE001
            answer = ""
        if not answer:
            answer = "（皮可暫時想不出回答，再問一次看看？）"
        return jsonify({"success": True, "answer": answer})

    except ImportError as exc:
        return _chat_failure("unknown", exc, hint="請確認已安裝 requirements.txt 裡的 google-genai。")
    except Exception as exc:  # noqa: BLE001
        kind, _ = _chat_error_kind(exc)
        return _chat_failure(kind, exc)


def _log_torch_status():
    """啟動時在終端機印出 torch 版本與 CUDA 是否可用（排查「裝到 CPU 版 torch」用）。"""
    try:
        import torch
    except Exception as e:  # noqa: BLE001
        print(f"[SCA] 無法載入 torch：{type(e).__name__}: {e}（鍵盤聲學辨識無法使用）", flush=True)
        return
    cuda = torch.cuda.is_available()
    line = f"[SCA] torch {torch.__version__}｜CUDA 可用：{'是' if cuda else '否'}"
    if cuda:
        try:
            line += f"｜顯示卡：{torch.cuda.get_device_name(0)}"
        except Exception:  # noqa: BLE001
            pass
    print(line, flush=True)
    if not cuda:
        print("[SCA] 沒有可用的 CUDA：語言模型語意還原（Llama）會停用，模組一、二照常運作。"
              "有 NVIDIA 顯示卡的話請用 setup_windows.bat 重新安裝 CUDA 版 torch。", flush=True)


if __name__ == "__main__":
    _log_torch_status()
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)
