# 協作流程：VS Code + Claude Code + GitHub

這份是給人看的。AI 看的規則在根目錄的 `CLAUDE.md`，兩份內容一致。

Codex 的規則在 AGENTS.md，改規則時兩份要一起改

核心原則只有一句：**先寫 issue → 開分支 → 改 → 檢查 → 開 PR → 審查後合併。** 不直接改 `main`。

---

## 一、第一次設定（每台電腦做一次）

1. **安裝工具**（PowerShell）
   ```powershell
   winget install Git.Git
   winget install GitHub.cli
   winget install Microsoft.VisualStudioCode
   ```
2. **登入 GitHub CLI**
   ```powershell
   gh auth login        # 選 GitHub.com → HTTPS → 用瀏覽器登入
   gh auth status       # 確認已登入
   ```
3. **設定 git 身分**（用 GitHub 帳號的名稱與 noreply 信箱，避免公開個人信箱）
   ```powershell
   git config --global user.name "你的 GitHub 名稱"
   git config --global user.email "你的帳號@users.noreply.github.com"
   ```
4. **VS Code 裝 Claude Code 擴充套件**：左側 Extensions 搜尋「Claude Code」（發行者 Anthropic）→ 安裝 → 依提示登入 Claude 帳號。
5. **打開專案**：VS Code →「開啟資料夾」→ 你本機的專案資料夾。
   組員第一次：`gh repo clone iamegggggg/side-channel-platform`，再照 README 跑 `setup_windows.bat`，並自己建立 `.env`（向負責人要金鑰，**不要用 LINE 或 GitHub 傳**）。

## 二、GitHub 網站上的設定（負責人做一次）

1. **建立標籤**（issue 範本會用到）
   ```powershell
   gh label create feature --color 1D76DB --description "新功能 / 改版"
   gh label create bug     --color D73A4A --description "錯誤"
   gh label create docs    --color 0E8A16 --description "文件"
   ```
2. **保護 main 分支**：repo → Settings → Branches → Add rule → `main` →
   勾「Require a pull request before merging」。這樣誰都不能直接推到 main。
3. **合併方式**：Settings → General → Pull Requests → 只留「Allow squash merging」，一個 PR 在 main 上就是一個乾淨的 commit。

## 三、每天的流程

在 VS Code 打開 Claude Code 面板，用這四個指令（定義在 `.claude/commands/`）：

| 步驟 | 在 Claude 面板輸入 | 會發生什麼 |
|---|---|---|
| 1. 開需求 | `/issue 首頁改成改版 demo 的版型` | Claude 讀程式後寫 issue 草稿 → 你確認 → 建立，拿到編號（例 #12） |
| 2. 開工 | `/start 12` | 切回最新 main → 開 `feat/12-…` 分支 → 列出計畫給你確認 |
| 3. 實作 | 直接用中文跟 Claude 說要改什麼 | 小步修改、小步 commit（每次 commit 會先問你） |
| 4. 檢查 | `/check` | 檢查機密、備份檔、用詞、數字、驗收標準 |
| 5. 送審 | `/pr` | 推送分支、開 PR（內文自動帶 `Closes #12`） |
| 6. 合併 | 到 GitHub 看 PR → Files changed → 沒問題按「Squash and merge」 | issue #12 會自動關閉 |
| 7. 收尾 | 終端機 `git switch main` 再 `git pull` | 本機 main 更新到最新 |

不想用指令也可以直接用 GitHub 網站：Issues → New issue → 選「功能 / 改版」或「錯誤回報」範本填寫。

### 跑測試

第一次：`venv\Scripts\python.exe -m pip install -r tests\requirements.txt`（Mac 用 `venv/bin/python`）。之後：

```bat
venv\Scripts\python.exe tests\run.py            REM 跑全部
venv\Scripts\python.exe tests\run.py about deck REM 只跑檔名含 about 或 deck 的
```

不需要 GPU、模型、`.env`、網路。更多用法與每支測試的說明見 `tests/README.md` 與 docs/DEVELOPMENT.md 的「跑測試」。

### 命名規則

- 分支：`feat/12-home-redesign`、`fix/15-pico-timeout`、`docs/18-workflow`、`chore/20-cleanup-bak`、`style/22-dark-theme`
- commit：`feat(home): 新增防禦前後對照卡片 (#12)`
  - type：`feat` 新功能、`fix` 修錯、`style` 只改樣式、`refactor` 重構不改行為、`docs` 文件、`chore` 雜項
- PR 標題：跟 issue 標題相同

## 四、團隊約定

- 一個 issue 只做一件事；做到一半發現別的問題，開新 issue。
- **測試（`tests/`）**：
  1. 改到畫面或行為的 PR，要同步更新 `tests/`（新增、修改，或刪掉已經不存在的功能的測試）。
  2. 開 PR 前跑全部測試（`python tests/run.py`），把結果（幾個檔案、幾項通過、用時、有略過的項目）寫在 PR 說明。
  3. 「本來就失敗」不是理由：要嘛修好，要嘛在 issue 說明原因並取得使用者同意暫時略過；同意的略過要寫在 PR。
  4. 即使使用者說「做完直接合併」，也只開 PR，由使用者自己合併。
- **不要再存 `.bak` 備份檔**，git 歷史就是備份。想試新做法就開分支，失敗就刪分支。
- `.env` 永遠不進 git；如果不小心推上去，立刻換掉金鑰（GitHub 上刪檔案不夠，歷史裡還在）。
- 畫面上的實測數字只能用 `CLAUDE.md` 列的已核實數字；示範資料要標「示範」。
- 競賽限制：不寫商品化用語、不用中國或中資模型、不放成員姓名與學校。

## 五、改版怎麼拆 issue（建議順序）

設計規格在 `docs/design/redesign-demo.html`，用瀏覽器直接打開就能看。建議一頁一張 issue：

1. 共用外框：淺色主題與色彩變數、背景大鍵盤、頁首（選單、網站導覽、語言切換）、頁尾、右下角皮可小助手
2. 首頁：防禦前後對照表、旁通道攻擊真實新聞、企業方案區、關於我們
3. 偵測頁：接上現有 `/api/keystroke/*`、`/api/website/*`，加入皮可表情（上傳、偵測、思考）
4. 防禦頁：A、B 可視化，接上 `/api/defense/*`、獨立的「在目前的防禦設定下檢測」（不讀偵測頁的結果、不比較）、`/api/report/pdf`（`kind=defense`；偵測頁用 `kind=detect`）。兩頁的結果都只放在記憶體（#52）
5. 網站導覽與動態效果
6. 中英切換
7. 偵探遊戲《午夜訊號咖啡》（取代原本的小測驗；遊戲放在 iframe，原始碼在 `games/piko-cafe/`）
8. 企業方案頁（內容依使用者決定照參考稿，此頁用字不列為商品化違規；其他頁面不得有商品化用語）

## 六、第一次練習

這份文件、`CLAUDE.md`、`.claude/`、`.github/` 範本本身，就用這套流程送進 repo：

1. GitHub 網站開 issue：「[功能] 建立 AI 協作流程與 GitHub 範本」，記下編號 N
2. 終端機：
   ```powershell
   git switch -c chore/N-ai-workflow
   git add CLAUDE.md .claude/settings.json .claude/commands .github docs .gitignore
   git commit -m "chore: 建立 AI 協作流程與 GitHub 範本 (#N)"
   git push -u origin chore/N-ai-workflow
   gh pr create --fill --base main
   ```
3. 到 GitHub 審查、合併，完成。
