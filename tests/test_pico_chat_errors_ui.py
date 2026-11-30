"""皮可出錯時使用一般對話泡泡，常見問題只跟在最新錯誤後面。"""
from playwright.sync_api import expect

from lib import base, launch, sync_playwright

BASE = base()
RAW = 'googleapis.example INVALID_ARGUMENT {"credential":"fake-chat-credential"}'
MESSAGES = {
    "zh": (
        "皮可暫時連不上 AI 服務，你可以先點下面的常見問題，或稍後再問一次。",
        "現在問的人太多了，請稍後再試。",
        "鍵盤聲學旁通道攻擊",
    ),
    "en": (
        "Pico can't reach the AI service right now. Try a frequently asked question below or ask again later.",
        "Too many people are asking questions right now. Please try again later.",
        "Keyboard acoustic side-channel attacks",
    ),
}


def check_chat_errors(browser, lang):
    context = browser.new_context(viewport={"width": 1280, "height": 900}, reduced_motion="reduce")
    page = context.new_page()
    requests = []
    errors = []
    page.on("pageerror", lambda error: errors.append(error))

    def ask(route):
        requests.append(route.request)
        if len(requests) == 1:
            route.fulfill(status=503, json={"success": False, "code": "key", "error": RAW})
        elif len(requests) == 2:
            route.fulfill(status=429, json={"success": False, "code": "quota", "error": MESSAGES["zh"][1]})
        elif len(requests) == 3:
            route.fulfill(status=502, content_type="text/html", body=RAW)
        else:
            route.abort()

    page.route("**/api/chat/ask", ask)
    page.goto(f"{BASE}?lang={lang}#home")
    page.locator("#pico-launch").click()
    body = page.locator("#pico-body")
    chips = body.locator("#pico-chips")
    faq = chips.locator('[data-faq="what-is-sca"]')
    expect(faq).to_be_visible()
    chat_input = page.locator("#pico-input")
    bubbles = body.locator(".chat-msg.pico:not(.typing)")
    general, quota, faq_answer = MESSAGES[lang]

    def send(question, message):
        chat_input.fill(question)
        chat_input.press("Enter")
        expect(bubbles.last).to_have_text(message)
        expect(chips).to_have_count(1)
        expect(faq).to_be_visible()
        assert chips.evaluate("el => el.previousElementSibling.textContent") == message
        expect(body.locator(".chat-msg.error")).to_have_count(0)
        expect(body).not_to_contain_text("googleapis.example")
        expect(chat_input).to_be_enabled()

    send("Question 1", general)
    print(f"PASS {lang} 已過濾原始錯誤，並顯示一般皮可泡泡與常見問題")
    send("Question 2", quota)
    expect(bubbles).to_have_text([general, quota])
    print(f"PASS {lang} 連續出錯保留對話，常見問題只在最新一則下方")
    send("Question 3", general)
    send("Question 4", general)
    expect(bubbles).to_have_count(4)
    print(f"PASS {lang} 非 JSON 錯誤及連線失敗均使用安全提示")

    faq.click()
    expect(bubbles.last).to_contain_text(faq_answer)
    assert len(requests) == 4 and not errors
    print(f"PASS {lang} 點擊常見問題可看到既有回答")
    context.close()


with sync_playwright() as playwright:
    browser = launch(playwright)
    for lang in MESSAGES:
        check_chat_errors(browser, lang)
    browser.close()
