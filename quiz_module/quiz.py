"""
側通道資安情境測驗
==================
題庫存在 questions.json，方便之後直接編輯 JSON 加題/改題，不用動程式碼。

出題與計分都在後端做：
  - GET  /api/quiz/questions 只回傳題目與選項，不含正確答案，避免打開瀏覽器
    devtools 看 API 回應就直接看到答案。
  - POST /api/quiz/submit    後端比對正確答案並回傳分數與詳解，前端不需要
    也不應該自己算分。
"""

import json
import os
import threading

CUR_DIR = os.path.dirname(os.path.abspath(__file__))
QUESTIONS_PATH = os.path.join(CUR_DIR, "questions.json")

_lock = threading.Lock()
_cache = None


def _load():
    global _cache
    with _lock:
        if _cache is None:
            with open(QUESTIONS_PATH, encoding="utf-8") as f:
                _cache = json.load(f)
        return _cache


def get_meta():
    """回傳題庫標題/說明（不含題目本體）。"""
    data = _load()
    return {"title": data.get("title", ""), "description": data.get("description", "")}


def get_public_questions():
    """回傳給前端顯示用的題目列表：只有 id / scenario / options，沒有正確答案跟解說。"""
    data = _load()
    return [
        {"id": q["id"], "scenario": q["scenario"], "options": q["options"]}
        for q in data["questions"]
    ]


def grade(answers: dict):
    """
    answers: { "1": 0, "2": 3, ... }  題目 id（字串或數字皆可）→ 使用者選的選項 index

    回傳每一題的對錯、正確答案、解說，以及總分。
    """
    data = _load()
    questions = data["questions"]

    normalized = {}
    for k, v in (answers or {}).items():
        try:
            normalized[int(k)] = int(v)
        except (TypeError, ValueError):
            continue

    details = []
    correct_count = 0
    for q in questions:
        qid = q["id"]
        picked = normalized.get(qid)
        is_correct = picked is not None and picked == q["correct"]
        if is_correct:
            correct_count += 1
        details.append({
            "id": qid,
            "scenario": q["scenario"],
            "options": q["options"],
            "picked": picked,
            "correct": q["correct"],
            "is_correct": is_correct,
            "explanation": q["explanation"],
        })

    total = len(questions)
    return {
        "success": True,
        "score": correct_count,
        "total": total,
        "percentage": round(correct_count / total * 100, 1) if total else 0.0,
        "details": details,
    }
