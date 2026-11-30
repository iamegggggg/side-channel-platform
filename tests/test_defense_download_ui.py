"""用實際 Flask 路由驗證商業方案頁的安裝檔下載與回退連結。"""
import os
import sys
from collections import Counter
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from unittest.mock import patch

from playwright.sync_api import expect
from werkzeug.serving import make_server

from lib import launch, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["PYTHON_DOTENV_DISABLED"] = "1"
import app as app_module

APP_INFO = "/api/defense/app-info"
DOWNLOAD = "/download/defense"
INSTALLER = "SCA-Defense-Setup.exe"
PAYLOAD = b"test installer bytes"


@contextmanager
def serve_downloads(folder):
    requests = Counter()

    def count_requests(environ, start_response):
        requests[environ["PATH_INFO"]] += 1
        return app_module.app(environ, start_response)

    with patch.object(app_module, "DOWNLOADS_DIR", str(folder)):
        with make_server("127.0.0.1", 0, count_requests) as server:
            worker = Thread(target=server.serve_forever, daemon=True)
            worker.start()
            try:
                yield f"http://127.0.0.1:{server.server_port}/", requests
            finally:
                server.shutdown()
                worker.join()


def open_business(browser, base_url, initial_page, lang="zh", width=1280):
    context = browser.new_context(viewport={"width": width, "height": 844}, reduced_motion="reduce")
    page = context.new_page()
    with page.expect_response(f"**{APP_INFO}", timeout=10000) as app_info:
        page.goto(f"{base_url}?lang={lang}#{initial_page}")
    if initial_page == "home":
        expect(page.locator("#panel-home")).to_be_visible()
        page.locator('nav.main a[data-tab="enterprise"]').click()
    expect(page.locator("#panel-enterprise")).to_be_visible()
    expect(page.locator("#panel-defense")).to_be_hidden()
    return context, page, app_info.value.json()


with TemporaryDirectory() as tempdir, serve_downloads(tempdir) as (base_url, requests), sync_playwright() as playwright:
    folder = Path(tempdir)
    (folder / "放這裡_README.txt").write_text("安裝檔放置說明", encoding="utf-8")
    browser = launch(playwright)

    context, page, info = open_business(browser, base_url, "home", "en", width=390)
    assert info == {"available": False, "filename": None}, info
    link = page.locator("#biz-defense-download")
    expect(link).to_have_attribute("href", "#df-cta")
    assert link.get_attribute("download") is None
    link.click()
    page.wait_for_url(lambda url: url.endswith("#df-cta"), timeout=5000)
    expect(page.locator("#panel-defense")).to_be_visible()
    assert requests[DOWNLOAD] == 0, requests[DOWNLOAD]
    print("PASS 只有 README 時從商業方案頁前往防禦頁下載區")

    note = page.locator("#df-cta-note")
    expect(note).to_contain_text("The desktop installer is not available yet")
    expect(note).to_be_in_viewport(ratio=1)
    header = page.locator("header.top").bounding_box()
    assert note.bounding_box()["y"] >= header["y"] + header["height"] - 1
    expect(page.locator("#df-cta-btn")).to_be_hidden()
    assert requests[APP_INFO] == 1, requests[APP_INFO]
    print("PASS 390px 顯示既有英文說明，兩頁共用一次查詢")
    context.close()

    (folder / INSTALLER).write_bytes(PAYLOAD)
    for initial_page, lang in (("home", "zh"), ("enterprise", "en")):
        previous_info = requests[APP_INFO]
        previous_downloads = requests[DOWNLOAD]
        context, page, info = open_business(browser, base_url, initial_page, lang)
        assert info == {"available": True, "filename": INSTALLER}, info
        link = page.locator("#biz-defense-download")
        expect(link).to_have_text("下載 SCA-Defense" if lang == "zh" else "Download SCA-Defense")
        expect(link).to_have_attribute("href", DOWNLOAD)
        expect(link).to_have_attribute("download", "")
        with page.expect_download(timeout=10000) as download_event:
            link.click()
        download = download_event.value
        assert download.suggested_filename == INSTALLER and download.path().read_bytes() == PAYLOAD
        assert page.url.endswith("#enterprise") and requests[DOWNLOAD] == previous_downloads + 1
        print(f"PASS 從 {initial_page} 開啟後可在商業方案頁直接下載正確內容 ({lang})")

        page.locator('nav.main a[data-tab="defense"]').click()
        expect(page.locator("#df-cta-btn")).to_be_visible()
        expect(page.locator("#df-cta-note")).to_be_hidden()
        assert requests[APP_INFO] == previous_info + 1, requests[APP_INFO]
        print(f"PASS 網站載入時只查詢一次，兩頁共用狀態 ({lang})")
        context.close()
    browser.close()
