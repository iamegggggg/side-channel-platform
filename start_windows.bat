@echo off
chcp 65001 >nul
REM 每次要用系統的時候，雙擊這個檔案就會啟動並自動打開瀏覽器。

if not exist venv (
    echo 還沒安裝過，請先雙擊 setup_windows.bat
    pause
    exit /b 1
)

call venv\Scripts\activate.bat

echo 啟動中，請稍候（第一次辨識時載入模型會比較久）...
start "" http://localhost:5000
python app.py

pause
