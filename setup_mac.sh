#!/bin/bash
# 第一次拿到這個資料夾時，執行一次：bash setup_mac.sh
set -e

echo "============================================"
echo "  側通道辨識平台 - 安裝中，請稍候..."
echo "============================================"

if ! command -v python3 &> /dev/null; then
    echo "[錯誤] 找不到 python3，請先安裝 Python 3.10 以上版本"
    exit 1
fi

if [ ! -d venv ]; then
    echo "建立虛擬環境 venv ..."
    python3 -m venv venv
fi

source venv/bin/activate

echo "安裝套件（第一次會花幾分鐘，請耐心等待）..."
pip install --upgrade pip
pip install -r requirements.txt

if [ ! -f .env ]; then
    cp .env.example .env
    echo "已建立 .env，如果需要 Module 3（LLM 語意校正），"
    echo "請自己申請一組 Hugging Face token，填進 .env 的 HF_TOKEN。"
fi

echo "============================================"
echo "  安裝完成！之後要啟動系統，請執行：bash start_mac.sh"
echo "============================================"
