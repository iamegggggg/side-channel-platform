@echo off
chcp 65001 >nul
REM 每次要用系統的時候，雙擊這個檔案就會啟動並自動打開瀏覽器。
REM No activate: a moved venv keeps its old path in activate.bat. Call venv python directly.

cd /d "%~dp0"
set "VENV_PY=%~dp0venv\Scripts\python.exe"

if not exist "%VENV_PY%" (
    echo 還沒安裝過，請先雙擊 setup_windows.bat
    pause
    exit /b 1
)

echo 啟動中，請稍候（第一次辨識時載入模型會比較久）...
start "" http://localhost:5000
"%VENV_PY%" app.py

pause
