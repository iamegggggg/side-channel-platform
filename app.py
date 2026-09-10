"""
側通道辨識平台（Side-Channel Recognition Platform）
整合兩個獨立模型：
  1. Keystroke ASCA：從打字聲音音訊還原文字內容
  2. Website/App Fingerprinting：從系統資源監控時間序列辨識目前使用的網站/應用

僅供資安研究、教學展示、或已取得同意的環境使用。
"""

import io
import json
import os
import tempfile

from flask import (
    Flask, Response, abort, jsonify, render_template, request, send_from_directory,
)

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 64 * 1024 * 1024  # 64MB 上傳上限


# ─────────────────────────────────────────────
# 頁面
# ─────────────────────────────────────────────
@app.route("/")
def index():
    return render_template("index.html")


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
        with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
            tmp_path = tmp.name
            audio_file.save(tmp_path)

        import librosa

        from models.keystroke.pipeline import KeystrokePipeline

        pipeline = KeystrokePipeline.get()
        sr = 44100
        try:
            y, _ = librosa.load(tmp_path, sr=sr)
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
        "hf_token_set": bool(os.environ.get("HF_TOKEN")),
    })


# ── 模組一：一鍵錄製（在伺服器所在的機器上用麥克風錄音，跟 recorder_keyboard.py 同一套方式）──
@app.route("/api/keystroke/record/start", methods=["POST"])
def keystroke_record_start():
    try:
        from models.keystroke.mic_recorder import KeystrokeRecordingJob
        job = KeystrokeRecordingJob.start()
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
        return jsonify({"success": False, "error": "找不到這個錄製工作"}), 404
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
        return jsonify({"success": False, "error": "找不到這個錄製工作"}), 404
    job.stop()
    return jsonify({"success": True})


@app.route("/api/keystroke/record/predict/<job_id>", methods=["POST"])
def keystroke_record_predict(job_id):
    from models.keystroke.mic_recorder import KeystrokeRecordingJob
    from models.keystroke.pipeline import KeystrokePipeline

    job = KeystrokeRecordingJob.get(job_id)
    if not job:
        return jsonify({"success": False, "error": "找不到這個錄製工作"}), 404
    if job.status != "stopped":
        return jsonify({"success": False, "error": f"錄製尚未停止（目前狀態：{job.status}）"}), 400

    tmp_path = None
    try:
        wav_bytes = job.to_wav_bytes()
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
            tmp_path = tmp.name
            tmp.write(wav_bytes)

        import librosa

        pipeline = KeystrokePipeline.get()
        y, _ = librosa.load(tmp_path, sr=44100)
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
            result["warning"] = (
                "這次錄製沒有攔截到任何按鍵事件（pynput 全域監聽可能被系統擋掉了），"
                "辨識結果只是用純音訊自動偵測分段猜的，不是根據你實際按的鍵，準確度會明顯偏低。"
                "在 Windows 上常見原因是權限不足，可以試試看以系統管理員身分執行 app.py，"
                "或檢查防毒軟體有沒有擋掉全域鍵盤監聽。"
            )
        return jsonify(result)
    except Exception as e:  # noqa: BLE001
        return jsonify({"success": False, "error": str(e)}), 500
    finally:
        if tmp_path and os.path.exists(tmp_path):
            os.unlink(tmp_path)


@app.route("/api/keystroke/record/download/<job_id>", methods=["GET"])
def keystroke_record_download(job_id):
    from models.keystroke.mic_recorder import KeystrokeRecordingJob

    job = KeystrokeRecordingJob.get(job_id)
    if not job:
        return jsonify({"success": False, "error": "找不到這個錄製工作"}), 404

    wav_bytes = job.to_wav_bytes()
    return Response(
        wav_bytes,
        mimetype="audio/wav",
        headers={"Content-Disposition": f'attachment; filename="keystroke_record_{job_id}.wav"'},
    )


# ─────────────────────────────────────────────
# 模組二：網站/應用資源側通道辨識 API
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
        job = RecordingJob.start(duration_sec=duration_sec, interval_sec=1.0)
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
        return jsonify({"success": False, "error": "找不到這個錄製工作"}), 404
    return jsonify({"success": True, **job.progress()})


@app.route("/api/website/record/stop/<job_id>", methods=["POST"])
def website_record_stop(job_id):
    from models.website.recorder import RecordingJob

    job = RecordingJob.get(job_id)
    if not job:
        return jsonify({"success": False, "error": "找不到這個錄製工作"}), 404
    job.stop()
    return jsonify({"success": True})


@app.route("/api/website/record/predict/<job_id>", methods=["POST"])
def website_record_predict(job_id):
    from models.website.recorder import MIN_SAMPLES, RecordingJob

    from models.website.pipeline import WebsitePipeline

    job = RecordingJob.get(job_id)
    if not job:
        return jsonify({"success": False, "error": "找不到這個錄製工作"}), 404
    if job.status not in ("done", "stopped"):
        return jsonify({"success": False, "error": f"錄製尚未完成（目前狀態：{job.status}）"}), 400

    df = job.to_dataframe()
    if len(df) < MIN_SAMPLES:
        return jsonify({"success": False, "error": f"錄到的資料只有 {len(df)} 秒，至少需要 {MIN_SAMPLES} 秒"}), 400

    try:
        pipeline = WebsitePipeline.get()
        result = pipeline.predict_from_dataframe(df, name=f"recording-{job_id}")
        result["job_id"] = job_id
        return jsonify(result)
    except Exception as e:  # noqa: BLE001
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/website/record/download/<job_id>", methods=["GET"])
def website_record_download(job_id):
    """把「皮可偵測」一鍵錄製到的資源監控資料存成 CSV 讓使用者下載
    （辨識完的錄製資料本來只留在伺服器記憶體裡，這個端點另外把它輸出成檔案）。"""
    from models.website.recorder import RecordingJob

    job = RecordingJob.get(job_id)
    if not job:
        return jsonify({"success": False, "error": "找不到這個錄製工作"}), 404

    df = job.to_dataframe()
    csv_text = df.to_csv(index=False)
    return Response(
        csv_text,
        mimetype="text/csv",
        headers={"Content-Disposition": f'attachment; filename="website_record_{job_id}.csv"'},
    )


@app.route("/api/health", methods=["GET"])
def health():
    return jsonify({"status": "ok"})


# ─────────────────────────────────────────────
# 模組三：側通道資安情境測驗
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
    "是「側通道辨識平台」的導覽員與聊天對象。你熟悉側通道攻擊（例如鍵盤聲學辨識、"
    "資源使用模式辨識）、一般資安觀念、常見弱點與防禦建議。"
    "回答時語氣親切、簡潔、條理清楚，可以適度使用一兩個可愛的語助詞或表情符號，"
    "但內容必須正確、實用。遇到要求提供實際攻擊他人裝置或帳號的具體操作步驟時，"
    "委婉說明你只能從防禦與觀念角度協助，並簡短說明原因。"
    "除非使用者用其他語言提問，否則一律使用繁體中文回答。"
)


@app.route("/api/chat/ask", methods=["POST"])
def chat_ask():
    data = request.get_json(force=True, silent=True) or {}
    question = (data.get("question") or "").strip()
    history = data.get("history") or []

    if not question:
        return jsonify({"success": False, "error": "問題不能是空的"}), 400
    if len(question) > 4000:
        return jsonify({"success": False, "error": "問題太長了，請縮短一點再問皮可"}), 400

    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        return jsonify({
            "success": False,
            "error": "尚未設定 ANTHROPIC_API_KEY。請複製 .env.example 為 .env，"
                     "填入你的 Anthropic API 金鑰後重新啟動伺服器。",
        }), 400

    try:
        import anthropic

        client = anthropic.Anthropic(api_key=api_key)

        messages = []
        if isinstance(history, list):
            for turn in history[-16:]:
                if not isinstance(turn, dict):
                    continue
                role = turn.get("role")
                content = turn.get("content")
                if role in ("user", "assistant") and isinstance(content, str) and content.strip():
                    messages.append({"role": role, "content": content})
        messages.append({"role": "user", "content": question})

        model = os.environ.get("CHAT_MODEL", "claude-sonnet-5")
        resp = client.messages.create(
            model=model,
            max_tokens=1024,
            system=PICO_SYSTEM_PROMPT,
            messages=messages,
        )
        answer = "".join(
            block.text for block in resp.content if getattr(block, "type", None) == "text"
        ).strip()
        if not answer:
            answer = "（皮可暫時想不出回答，再問一次看看？）"
        return jsonify({"success": True, "answer": answer})

    except ImportError:
        return jsonify({
            "success": False,
            "error": "尚未安裝 anthropic 套件，請執行 pip install anthropic（或 pip install -r requirements.txt）。",
        }), 500
    except Exception as e:  # noqa: BLE001
        return jsonify({"success": False, "error": f"呼叫 AI 服務時發生錯誤：{e}"}), 500


# ─────────────────────────────────────────────
# 防禦工具下載（SCA-Defense）
# 檔案放在 platform/downloads/ 底下。放整包 zip 或安裝包皆可。
# ─────────────────────────────────────────────
DOWNLOADS_DIR = os.path.join(BASE_DIR, "downloads")
DEFENSE_CANDIDATES = [
    "SCA-Defense-Setup.exe",
    "SCA-Defense-Setup-0.2.0.exe",
    "SCA-Defense-Setup-0.1.0.exe",
    "SCA-Defense.zip",
]


def _defense_file():
    for name in DEFENSE_CANDIDATES:
        if os.path.isfile(os.path.join(DOWNLOADS_DIR, name)):
            return name
    return None


@app.route("/api/defense/info", methods=["GET"])
def defense_info():
    name = _defense_file()
    if not name:
        return jsonify({"available": False})
    size = os.path.getsize(os.path.join(DOWNLOADS_DIR, name))
    return jsonify({
        "available": True,
        "filename": name,
        "size_mb": round(size / 1024 / 1024, 1),
    })


@app.route("/download/defense", methods=["GET"])
def download_defense():
    name = _defense_file()
    if not name:
        abort(404, description="尚未放置防禦工具下載檔（platform/downloads/）")
    return send_from_directory(DOWNLOADS_DIR, name, as_attachment=True)


# ─────────────────────────────────────────────
# 模組一防禦:多重鍵盤音混淆（情境 A 喇叭播放版 demo）
# 一鍵開啟後,打字時隨機播放假按鍵聲,汙染攻擊者錄到的音訊。
# ─────────────────────────────────────────────
import random as _random

DECOY_SOUND_DIR = os.path.join(BASE_DIR, "decoy_sounds")
_WEAK_KEYS = {"p", "b", "m", "h", "d", "n", "q", "i", "t", "f"}


@app.route("/defense-demo")
def defense_demo():
    return render_template("defense_demo.html")


@app.route("/api/keystroke/decoy-list")
def decoy_list():
    """回傳一組假按鍵聲 URL（弱勢鍵加權的隨機子集），前端載入後隨機播放。"""
    if not os.path.isdir(DECOY_SOUND_DIR):
        return jsonify({"sounds": [], "error": "找不到 decoy_sounds 資料夾，請先執行 build_decoy_pool.py"})
    files = [f for f in os.listdir(DECOY_SOUND_DIR) if f.endswith(".wav")]
    weak = [f for f in files if len(f.split("_")) >= 2 and f.split("_")[-2] in _WEAK_KEYS]
    other = [f for f in files if f not in weak]
    _random.shuffle(weak)
    _random.shuffle(other)
    picked = weak[:40] + other[:20]  # 弱勢鍵優先，取約 60 個當前端音源
    _random.shuffle(picked)
    return jsonify({"sounds": ["/decoy_sounds/" + f for f in picked]})


@app.route("/decoy_sounds/<path:filename>")
def serve_decoy_sound(filename):
    return send_from_directory(DECOY_SOUND_DIR, filename)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)
