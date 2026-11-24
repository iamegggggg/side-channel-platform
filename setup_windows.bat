@echo off
chcp 65001 >nul
REM 第一次拿到這個資料夾時，雙擊這個檔案跑一次就好。
REM 會自動建立虛擬環境、安裝套件、準備 .env 檔案。
REM No activate: always call venv python directly, so a venv moved from another path still works.

cd /d "%~dp0"
set "VENV_PY=%~dp0venv\Scripts\python.exe"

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

if not exist "%VENV_PY%" (
    echo 建立虛擬環境 venv ...
    python -m venv venv
)

if not exist "%VENV_PY%" (
    echo [錯誤] 虛擬環境建立失敗
    pause
    exit /b 1
)

"%VENV_PY%" -m pip install --upgrade pip

REM PyTorch first: CUDA build if there is an NVIDIA GPU (nvidia-smi), else CPU build.
"%VENV_PY%" scripts\install_torch.py

echo 安裝其他套件（第一次會花幾分鐘，請耐心等待）...
"%VENV_PY%" -m pip install -r requirements.txt

if not exist .env (
    copy .env.example .env
    echo 已建立 .env，如果需要 Module 3（LLM 語意校正），
    echo 請自己申請一組 Hugging Face token，填進 .env 的 HF_TOKEN。
)

echo.
echo 檢查 torch（CUDA 可用 = True 才會啟用語言模型語意還原）：
"%VENV_PY%" -c "import torch; print('torch', torch.__version__, ', torch.cuda.is_available() =', torch.cuda.is_available())"

echo ============================================
echo   安裝完成！之後要啟動系統，請雙擊 start_windows.bat
echo ============================================
pause
exit /b 0
