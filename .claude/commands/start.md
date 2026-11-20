---
description: 從 issue 開一條新分支，準備開始工作
argument-hint: <issue 編號>
---

要開始處理的 issue：#$ARGUMENTS

請依序：

1. `gh issue view $ARGUMENTS`，讀懂要做什麼與驗收標準。
2. `git status`。如果有未提交的變更，**停下來**，列出是哪些檔案，問使用者要先提交、暫存還是放棄，不要自己決定。
3. 切回最新的 main：`git switch main`，`git pull`。
4. 依 issue 類型取分支名：`feat/`、`fix/`、`docs/`、`chore/`、`style/` 開頭，接 `<編號>-<英文簡述>`，例：`feat/12-home-redesign`。
   建立並切換：`git switch -c <分支名>`。
5. 列出你的實作計畫（要改哪些檔案、分幾個 commit），請使用者確認後再開始改。
