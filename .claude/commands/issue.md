---
description: 把一個需求整理成 GitHub issue，確認後建立
argument-hint: <想做的事，例如：首頁改成改版 demo 的版型>
---

使用者想做的事：$ARGUMENTS

請依序：

1. 先讀相關的程式與 `docs/design/redesign-demo.html`（如果跟改版有關），弄清楚現在的狀況。不要改任何檔案。
2. 用 `.github/ISSUE_TEMPLATE/` 裡對應的格式（功能用 feature、錯誤用 bug）寫出 issue 草稿，包含：
   - 標題：`[功能] …` 或 `[錯誤] …`，20 字內
   - 背景：為什麼要做
   - 要做的事：條列，具體到檔案或頁面
   - 驗收標準：勾選清單，每一條都要能實際檢查
   - 不在這次範圍：明確列出，避免越做越多
3. 把草稿貼給使用者看，**等使用者說可以再建立**。
4. 建立：把內文存成暫存檔，執行
   `gh issue create --title "<標題>" --body-file <暫存檔> --label <feature 或 bug>`
   （標籤不存在就先不加標籤，並提醒使用者建立）
5. 回報 issue 編號與網址，並提示下一步可以用 `/start <編號>`。
