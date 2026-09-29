@echo off
chcp 65001 >nul
REM 第一次拿到這個資料夾時，雙擊這個檔案跑一次就好。
REM 會自動建立虛擬環境、安裝套件、準備 .env 檔案。

echo ============================================
echo   側通道辨識平台 - 安裝中，請稍候...
echo ============================================

where python >nul 2>nul
if errorlevel 1 (
    echo [錯誤] 找不到 python，請先安裝 Python 3.10 以上版本：
    echo https://www.python.org/downloads/
    pause
    exit /b 1
)

if not exist venv (
    echo 建立虛擬環境 venv ...
    python -m venv venv
)

call venv\Scripts\activate.bat

echo 安裝套件（第一次會花幾分鐘，請耐心等待）...
pip install --upgrade pip
pip install -r requirements.txt

if not exist .env (
    copy .env.example .env
    echo 已建立 .env，如果需要 Module 3（LLM 語意校正），
    echo 請自己申請一組 Hugging Face token，填進 .env 的 HF_TOKEN。
)

echo ============================================
echo   安裝完成！之後要啟動系統，請雙擊 start_windows.bat
echo ============================================
pause
