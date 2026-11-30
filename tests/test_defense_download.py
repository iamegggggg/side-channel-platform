"""SCA-Defense 安裝檔挑選與下載路由（使用暫存目錄）。"""
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["PYTHON_DOTENV_DISABLED"] = "1"
import app as app_module

results = []


def check(name, passed):
    results.append(passed)
    print(("PASS " if passed else "FAIL ") + name)


client = app_module.app.test_client()
app_info = "/api/defense/app-info"
download = "/download/defense"
missing = {"available": False, "filename": None}

with TemporaryDirectory() as tempdir, patch.object(app_module, "DOWNLOADS_DIR", tempdir):
    folder = Path(tempdir)
    (folder / "放這裡_README.txt").write_text("安裝檔放置說明", encoding="utf-8")
    with client.get(app_info) as response:
        check("只有 README 時回傳 available: false", response.status_code == 200 and response.json == missing)
    with client.get(download) as response:
        check("只有 README 時直接下載回傳 404", response.status_code == 404)

    for name in ("README.zip", "readme.md", "說明.txt", ".hidden.exe", "update.bin"):
        (folder / name).touch()
    (folder / "installer.zip").mkdir()
    check("略過 README、說明檔、隱藏檔、無效副檔名和目錄", client.get(app_info).json == missing)

    payload = b"test installer bytes"
    for name in ("custom-installer.EXE", "custom-installer.msi", "custom-installer.zip"):
        installer = folder / name
        installer.write_bytes(payload)
        info = client.get(app_info).json
        check(f"{name} 可作為備用安裝檔", info == {"available": True, "filename": name})
        with client.get(download) as response:
            disposition = response.headers.get("Content-Disposition", "")
            check(f"{name} 可用附件下載", response.status_code == 200 and response.data == payload
                  and disposition.startswith("attachment;") and f"filename={name}" in disposition)
        installer.unlink()

    (folder / "00-custom.exe").write_bytes(b"fallback")
    (folder / "SCA-Defense.exe").write_bytes(b"second choice")
    (folder / "SCA-Defense-Setup.exe").write_bytes(payload)
    check("慣用檔名優先於排序較前的備用檔，並維持既有順序",
          client.get(app_info).json == {"available": True, "filename": "SCA-Defense-Setup.exe"})
    with client.get(download) as response:
        check("下載端點回傳慣用檔的內容", response.status_code == 200 and response.data == payload)

print(f"{sum(results)}/{len(results)} 通過")
sys.exit(0 if all(results) else 1)
