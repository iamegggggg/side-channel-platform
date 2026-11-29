# -*- coding: utf-8 -*-
"""
check_gemini_key.py — 檢查你的 Gemini 金鑰能不能用（不會印出金鑰本身，連開頭幾個字也不印）
這不是自動測試：它會連到 Google、用掉一次額度，所以不在 tests/ 裡，run.py 也不會跑它。
用法（在專案根目錄，要有 .env）：
    python scripts/check_gemini_key.py
只需要標準函式庫，不必先裝 google-genai。
支援新版 AQ. 金鑰（用 x-goog-api-key 標頭，非舊的 ?key= 參數）。
"""
import json
import os
import urllib.error
import urllib.request

DEFAULT_MODEL = "gemini-3.6-flash"


def _read_env_file():
    """讀專案根目錄的 .env，回傳 dict（不印任何值）。"""
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    env_path = os.path.join(here, ".env")
    d = {}
    if os.path.exists(env_path):
        with open(env_path, "r", encoding="utf-8-sig") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    d[k.strip()] = v.strip().strip('"').strip("'")
    return d


_ENV = _read_env_file()
MODEL = (
    os.environ.get("CHAT_MODEL")
    or _ENV.get("CHAT_MODEL")
    or DEFAULT_MODEL
)


def load_env_key():
    # 先看環境變數
    key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if key:
        return key.strip(), "環境變數"
    v = _ENV.get("GEMINI_API_KEY")
    if v:
        return v, ".env"
    return None, None


def scrub(text):
    """伺服器訊息或例外文字萬一帶到金鑰，印出前先遮掉。"""
    key, _ = load_env_key()
    return text.replace(key, "***") if key else text


def main():
    key, src = load_env_key()
    print("=" * 50)
    if not key:
        print("[結果] 找不到金鑰。請確認專案根目錄的 .env 裡有一行 GEMINI_API_KEY=你的金鑰")
        return

    print(f"[金鑰] 已從 {src} 讀到，長度 {len(key)}（不會印出金鑰內容）")
    if key.upper().startswith("AQ"):
        print("       → 這是新版 AQ. 格式金鑰")
    elif key.startswith("AIz"):
        print("       → 這是舊版 AIza 格式金鑰（也可用）")
    else:
        print("       → ⚠️ 開頭不是 AQ 也不是 AIza，可能不是 Gemini 金鑰")

    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"{MODEL}:generateContent"
    )
    body = json.dumps(
        {"contents": [{"parts": [{"text": "用繁體中文說一句『皮可測試成功』"}]}]}
    ).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={
            "Content-Type": "application/json",
            "x-goog-api-key": key,  # 新版金鑰的正確帶法
        },
        method="POST",
    )

    print(f"[測試] 呼叫模型 {MODEL} ...")
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        text = (
            data.get("candidates", [{}])[0]
            .get("content", {})
            .get("parts", [{}])[0]
            .get("text", "")
        )
        print("[結果] ✅ 成功！金鑰可以正常使用。")
        print("       模型回覆：", text.strip() or "(空回覆，但連線與金鑰正常)")
    except urllib.error.HTTPError as e:
        detail = scrub(e.read().decode("utf-8", "ignore"))[:500]
        print(f"[結果] ❌ 失敗：HTTP {e.code}")
        print("       伺服器訊息：", detail)
        print("-" * 50)
        if e.code == 400:
            print("       多半是金鑰無效／貼錯／有多餘空格。")
        elif e.code in (401, 403):
            print("       金鑰未授權，或地區/帳號權限問題。")
        elif e.code == 404:
            print(f"       找不到模型 '{MODEL}'，換個模型名再試（如 gemini-3.6-flash）。")
        elif e.code == 429:
            print("       免費額度用完了，等一下或明天再試。")
    except Exception as e:  # noqa: BLE001
        print(f"[結果] ❌ 連線錯誤：{type(e).__name__}: {scrub(str(e))}")
        print("       檢查網路，或公司/學校網路是否擋了 googleapis.com。")
    print("=" * 50)


if __name__ == "__main__":
    main()
