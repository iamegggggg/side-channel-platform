"""皮可 Gemini 錯誤分類、備援與紀錄。使用假金鑰和 SDK 測試替身。"""
import builtins
import io
import logging
import os
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import httpx
from google import genai
from google.genai import errors

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["PYTHON_DOTENV_DISABLED"] = "1"
from app import app

GENERAL = "皮可暫時連不上 AI 服務，你可以先點下面的常見問題，或稍後再問一次。"
QUOTA = "現在問的人太多了，請稍後再試。"
FAKE_KEY = "fake-chat-credential"
RAW = f'googleapis.example INVALID_ARGUMENT {{"credential":"{FAKE_KEY}"}}'
ENV = {"GEMINI_API_KEY": FAKE_KEY, "GOOGLE_API_KEY": "", "CHAT_MODEL": "main", "CHAT_MODEL_FALLBACKS": ""}
VALID_REQUEST = {"question": "皮可你好"}
client = app.test_client()
log_buffer = io.StringIO()
log_handler = logging.StreamHandler(log_buffer)


def gemini_error(code, status, reason=None):
    error = {"code": code, "status": status, "message": RAW}
    if reason:
        error["details"] = [{"@type": "type.googleapis.com/google.rpc.ErrorInfo", "reason": reason}]
    error_type = errors.ServerError if code >= 500 else errors.ClientError
    return error_type(code, {"error": error})


def assert_error(response, code, status):
    message = QUOTA if code == "quota" else GENERAL
    assert response.status_code == status, response.status_code
    assert response.json == {"success": False, "code": code, "error": message}
    logs = log_buffer.getvalue()
    for forbidden in (FAKE_KEY, "googleapis", "INVALID_ARGUMENT", "{"):
        assert forbidden not in response.json["error"] and forbidden not in logs, "錯誤內容外洩"
    assert f"皮可問答失敗（{code}）" in logs
    log_buffer.seek(0)
    log_buffer.truncate()
    return logs


def ask_with_sdk(generate):
    fake_client = SimpleNamespace(models=SimpleNamespace(generate_content=generate))
    with patch.object(genai, "Client", return_value=fake_client), patch("time.sleep"):
        return client.post("/api/chat/ask", json=VALID_REQUEST)


app.logger.addHandler(log_handler)
try:
    with patch.dict(os.environ, {**ENV, "GEMINI_API_KEY": ""}):
        response = client.post("/api/chat/ask", json=VALID_REQUEST)
        assert "python scripts/check_gemini_key.py" in assert_error(response, "key", 503)
        print("PASS 缺少金鑰時回傳 key，設定提示保留在伺服器紀錄")

    with patch.dict(os.environ, ENV):
        cases = (
            ("金鑰無效的 ErrorInfo", gemini_error(400, "INVALID_ARGUMENT", "API_KEY_INVALID"), "key", 503, 1),
            ("HTTP 401", gemini_error(401, "UNAUTHENTICATED"), "key", 503, 1),
            ("HTTP 403", gemini_error(403, "PERMISSION_DENIED"), "key", 503, 1),
            ("HTTP 429", gemini_error(429, "RESOURCE_EXHAUSTED"), "quota", 429, 3),
            ("RESOURCE_EXHAUSTED 狀態", gemini_error(400, "RESOURCE_EXHAUSTED"), "quota", 429, 3),
            ("連線失敗", httpx.ConnectError(RAW), "network", 503, 3),
            ("連線逾時", TimeoutError(RAW), "network", 503, 3),
            ("未知錯誤", RuntimeError(RAW), "unknown", 500, 1),
        )
        for description, error, code, status, attempts in cases:
            generate = Mock(side_effect=error)
            assert_error(ask_with_sdk(generate), code, status)
            assert generate.call_count == attempts, generate.call_count
            print(f"PASS {description} 分類為 {code}，回應與紀錄無原始內容")

        real_import = builtins.__import__

        def missing_sdk(name, globals=None, locals=None, fromlist=(), level=0):
            if name == "google" and "genai" in (fromlist or ()):
                raise ImportError(RAW)
            return real_import(name, globals, locals, fromlist, level)

        with patch.object(builtins, "__import__", side_effect=missing_sdk):
            response = client.post("/api/chat/ask", json=VALID_REQUEST)
        assert "requirements.txt" in assert_error(response, "unknown", 500)
        print("PASS 缺少 SDK 時使用友善訊息，安裝提示保留在紀錄")

    with patch.dict(os.environ, {**ENV, "CHAT_MODEL_FALLBACKS": "backup,secondary"}):
        missing_model = gemini_error(404, "NOT_FOUND")
        busy = gemini_error(503, "UNAVAILABLE")
        generate = Mock(side_effect=[missing_model, busy, busy, busy, missing_model])
        assert "CHAT_MODEL_FALLBACKS" in assert_error(ask_with_sdk(generate), "unavailable", 503)
        assert [call.kwargs["model"] for call in generate.call_args_list] == [
            "main", "backup", "backup", "backup", "secondary",
        ]
        print("PASS 404 切換備援，5xx 重試，所有模型失敗後回傳 unavailable")

        generate = Mock(side_effect=[missing_model, SimpleNamespace(text="備援回答")])
        response = ask_with_sdk(generate)
        assert response.status_code == 200 and response.json == {"success": True, "answer": "備援回答"}
        assert [call.kwargs["model"] for call in generate.call_args_list] == ["main", "backup"]
        print("PASS 備援模型可以正常回答，成功回應格式不變")
finally:
    app.logger.removeHandler(log_handler)
    log_handler.close()
