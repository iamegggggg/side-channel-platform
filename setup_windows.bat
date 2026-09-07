@echo off
setlocal
REM Run this once (double-click, or run from a terminal in this folder).
REM It FORCES Python 3.12 (or 3.11) to build the venv, so it will not
REM accidentally use 3.14 (tensorflow / torch do not support it yet).

echo ============================================
echo   Side-Channel Platform - Installing, please wait...
echo ============================================

REM -- Pick Python: prefer 3.12, then 3.11 --
set "PYCMD="
py -3.12 --version >nul 2>nul
if not errorlevel 1 set "PYCMD=py -3.12"
if not defined PYCMD (
    py -3.11 --version >nul 2>nul
    if not errorlevel 1 set "PYCMD=py -3.11"
)

if not defined PYCMD (
    echo [ERROR] Python 3.12 or 3.11 not found.
    echo This project needs 3.10-3.13 ^(recommended 3.12^). Your 3.14 is too new.
    echo Install Python 3.12 from python.org, then run this file again.
    pause
    exit /b 1
)

echo Using this Python to build the environment:
%PYCMD% --version

REM -- If a venv exists but is the wrong version (e.g. built with 3.14), delete it --
if exist venv (
    venv\Scripts\python.exe --version 2>nul | findstr /C:"3.12" /C:"3.11" >nul
    if errorlevel 1 (
        echo Old venv has the wrong Python version. Deleting and rebuilding...
        rmdir /s /q venv
    )
)

if not exist venv (
    echo Creating virtual environment venv ...
    %PYCMD% -m venv venv
    if errorlevel 1 (
        echo [ERROR] Failed to create venv. Send the messages above for help.
        pause
        exit /b 1
    )
)

call venv\Scripts\activate.bat

echo venv Python version (should be 3.12 or 3.11):
python --version

echo Installing packages ^(first time is slow: torch / tensorflow are large^)...
python -m pip install --upgrade pip
pip install -r requirements.txt
if errorlevel 1 (
    echo.
    echo [WARNING] Some packages failed to install. Scroll up to see which one,
    echo           and send those red lines for help.
    echo.
)

if not exist .env (
    copy .env.example .env >nul
    echo Created .env. For Module 3 (LLM), put your Hugging Face token in HF_TOKEN.
)

echo ============================================
echo   Done! To start the system, double-click start_windows.bat
echo ============================================
pause
