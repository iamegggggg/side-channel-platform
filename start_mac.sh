#!/bin/bash
# 每次要用系統的時候，執行：bash start_mac.sh
# 不用 source activate：venv 搬過資料夾後，activate 裡記的還是舊路徑。
# 直接呼叫這個資料夾裡的 venv/bin/python。

cd "$(dirname "$0")" || exit 1
VENV_PY="$PWD/venv/bin/python"

if [ ! -x "$VENV_PY" ]; then
    echo "還沒安裝過，請先執行：bash setup_mac.sh"
    exit 1
fi

echo "啟動中，請稍候（第一次辨識時載入模型會比較久）..."

# 嘗試自動打開瀏覽器（Mac 用 open，Linux 用 xdg-open）
( sleep 2 && (open http://localhost:5000 2>/dev/null || xdg-open http://localhost:5000 2>/dev/null || true) ) &

"$VENV_PY" app.py
