# 協作流程：Codex 版（和 Claude Code 同時使用）

這份是給人看的。Codex 看的規則在根目錄的 `AGENTS.md`，和 `CLAUDE.md` 是同一套規則。

核心原則和 Claude 版一樣：**先寫 issue → 開分支 → 改 → 檢查 → 開 PR → 你審查後合併。** 不直接改 `main`。

---

## 一、為什麼要給 Codex 另一個資料夾

Claude 和 Codex 如果在**同一個資料夾**工作，任何一邊切換分支，另一邊改到一半的檔案就會被換掉（之前 Claude 處理衝突時，你同時在同一個資料夾下 git 指令，就發生過）。

解法是 `git worktree`：同一個 repo，多開一個資料夾，各自在不同分支上，互不干擾，commit 和分支是共用的。

| 資料夾 | 給誰 | 備註 |
|---|---|---|
| `Desktop\sca\sca` | Claude Code（和你平常測試） | 保留 `main`、venv、`.env`、`downloads\` 安裝檔 |
| `Desktop\sca\sca-codex` | Codex | 從遠端 main 開分支；網站用 5001 埠 |

## 二、第一次設定（做一次）

1. **確認 `AGENTS.md` 已經在 GitHub 的 main 上**（用一張 docs PR 送進去）。worktree 是從 git 取檔案，沒提交的檔案不會出現在新資料夾。
2. **建立 Codex 的資料夾**（在 `Desktop\sca\sca` 的 PowerShell）：
   ```powershell
   git fetch origin
   git worktree add --detach ..\sca-codex origin/main
   ```
   `--detach` 是因為 `main` 已經被原本的資料夾佔用，同一個分支不能同時在兩個資料夾打開。
3. **複製 `.env`**：手動把 `sca\.env` 複製到 `sca-codex\.env`（`.env` 不進 git，不會自動出現）。
4. **安裝並登入 Codex**：用 VS Code 的 Codex 擴充套件，或命令列版（需要 Node.js）：
   ```powershell
   npm install -g @openai/codex
   ```
   用 ChatGPT 帳號登入。安裝方式若有變，以 OpenAI 官方說明為準。
5. **用 VS Code 另開一個視窗**，開啟 `Desktop\sca\sca-codex`，在這個視窗使用 Codex。
6. **權限設定用「執行指令前先問我」**（不要開完全自動）。Claude 有 `.claude/settings.json` 擋掉危險指令；Codex 這邊的禁止事項只寫在 `AGENTS.md`，靠它自己遵守，所以你要看清楚它要執行的指令再同意，尤其是 `git push`。

## 三、每天的流程（在 Codex 對話框輸入）

| 步驟 | 對 Codex 說 | 會發生什麼 |
|---|---|---|
| 1. 開需求 | `開 issue：首頁加 ESG 區塊` | 讀程式 → 寫 issue 草稿 → 你確認 → 建立，拿到編號 |
| 2. 開工 | `開工 #57` | `git fetch` → 從 `origin/main` 開分支 → 列計畫給你確認 |
| 3. 實作 | 直接用中文說要改什麼 | 小步修改、小步 commit |
| 4. 檢查 | `檢查` | 機密、備份檔、用詞、數字、驗收標準 |
| 5. 送審 | `開 PR` | 推送分支、開 PR（內文帶 `Closes #57`） |
| 6. 合併 | 到 GitHub 審查 → Squash and merge | 跟 Claude 的 PR 一樣，由你合併 |
| 7. 收尾 | 見下方 | 清掉 Codex 資料夾的舊分支 |

**測 Codex 的 PR**：在 `sca-codex` 資料夾啟動網站，用 5001 埠，才不會跟 Claude 那邊的 5000 搶：

```powershell
cd ..\sca-codex
$env:PORT=5001; ..\sca\venv\Scripts\python.exe app.py
```

瀏覽器開 `http://localhost:5001`。

**合併後收尾**（在 `sca-codex`）：

```powershell
git fetch origin
git switch --detach origin/main
git branch -D <剛合併的分支名>
```

## 四、兩邊同時跑的約定

- **不要讓兩邊改同一批檔案。** 例如 Claude 在改首頁，Codex 就做偵測頁或文件。開工前請它們先 `gh pr list` 看有沒有撞到。
- **一張 issue 只交給一個 AI。**
- **合併順序**：先合併的 PR 沒事，後合併的可能會有衝突；照之前的做法，請那個 AI「把最新 main 合併進分支解衝突，一般 push，不要 force」。
- **改規則時 `AGENTS.md` 和 `CLAUDE.md` 要一起改**，兩份內容要一致。
- GitHub 上的自動審查（Claude GitHub App）對 Codex 開的 PR 一樣會跑。

## 五、不要做的事

- 不要在 `sca-codex` 裡 `git switch main`（會失敗，main 被另一個資料夾佔用）。
- 不要在兩個資料夾同時開伺服器用同一個埠。
- 不要刪掉 `sca-codex` 資料夾本身；不用時用 `git worktree remove ..\sca-codex`。
