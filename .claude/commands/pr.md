---
description: 推送目前分支並開 Pull Request
---

請依序：

1. 確認目前不在 `main`。在 main 的話停下來提醒使用者。
2. 先跑一次 `/check` 的檢查項目；有沒通過的，回報並等使用者決定。
3. 從分支名取出 issue 編號。
4. 還有未提交的變更就整理成 commit（格式：`<type>(<範圍>): <中文說明> (#<編號>)`），提交前把訊息給使用者看。
5. `git push -u origin <分支名>`。
6. 依 `.github/pull_request_template.md` 寫 PR 內文，一定要有 `Closes #<編號>`、改了什麼、怎麼驗證、截圖位置（需要截圖就提醒使用者補）。
   `gh pr create --title "<同 issue 標題>" --body-file <暫存檔> --base main`
7. 回報 PR 網址。**不要合併**，合併由使用者在 GitHub 上審查後操作。
