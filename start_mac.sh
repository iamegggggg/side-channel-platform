#!/bin/bash
# 每次要用系統的時候，執行：bash start_mac.sh

if [ ! -d venv ]; then
    echo "還沒安裝過，請先執行：bash setup_mac.sh"
    exit 1
fi

source venv/bin/activate

echo "啟動中，請稍候（第一次辨識時載入模型會比較久）..."

# 嘗試自動打開瀏覽器（Mac 用 open，Linux 用 xdg-open）
( sleep 2 && (open http://localhost:5000 2>/dev/null || xdg-open http://localhost:5000 2>/dev/null || true) ) &

python3 app.py
