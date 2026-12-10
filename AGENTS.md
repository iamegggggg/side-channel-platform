# SCA Monitor — 給 Codex 的專案說明

> Codex 每次開工前會讀這份檔案，請先讀完再動手。
> 這份和 `CLAUDE.md`（給 Claude Code）講的是同一套規則；**改規則時兩份要一起改**。
> 人類版的流程說明在 `docs/WORKFLOW.md`（Claude）與 `docs/WORKFLOW-codex.md`（Codex）。

## 這是什麼

旁通道（side-channel）資安教育平台，資管系畢業專題，參加競賽用。
Flask 後端 + 單頁前端，兩個辨識模組、兩種網頁版防禦，另有桌面防護程式 SCA-Defense（不在這個 repo）。

- 模組一・鍵盤聲學辨識：`.wav` → CoAtNetLite CNN 逐鍵辨識 → rapidfuzz 模糊字典修正 → Llama-3.2-3B QLoRA 語意還原
- 模組二・資源旁通道辨識：60 列 LHM 資源紀錄（CPU/記憶體/GPU/網速）→ Keras 模型 → 搜尋/影音/聊天/遊戲
- 防禦 A：誘餌按鍵聲；防禦 B：資源掩護雜訊
- 皮可聊天：Google Gemini（`/api/chat/ask`），常見問題在 `pico_faq.json`

## 和 Claude Code 一起工作（很重要）

這個 repo 同時有 Claude Code 在工作。為了不互相干擾：

1. **Codex 只在自己的資料夾工作**：使用者會用 `git worktree` 另外開一個資料夾（例如 `sca-codex`）給你。**不要切換、修改或刪除不是你開的分支**，也不要去動另一個資料夾。
2. **`main` 在另一個資料夾被佔用，所以你不能 `git switch main`。** 開新分支一律從遠端最新的 main 開：
   `git fetch origin` → `git switch -c <分支名> origin/main`。
3. **啟動網站用 5001 埠**，避免和另一邊的 5000 搶：PowerShell `$env:PORT=5001; ..\sca\venv\Scripts\python.exe app.py`（worktree 裡沒有 venv，借用主資料夾的；路徑依使用者實際資料夾調整）。
4. 開工前先 `gh pr list` 看有沒有別人正在改同一批檔案；有的話先告訴使用者。

## 怎麼跑

```bat
REM 主資料夾（第一次：setup_windows.bat；之後：start_windows.bat）
venv\Scripts\python.exe app.py   REM http://localhost:5000
```

- 改完至少要：`python -m py_compile app.py`，再開瀏覽器手動走一遍改到的頁面。
- 模型載入很慢、需要 GPU 才會快；只改前端時不必等模型。
- 沒有 CUDA、沒有 `HF_TOKEN`、或 Llama 載入失敗時，模組一第三階段（語言模型語意還原）會自動停用，模組一、二照常；原因在回應的 `module3_reason`。
- 自動化測試在 `tests/`：`python tests/run.py` 跑全部，`python tests/run.py about deck` 只跑指定的（不需要 GPU、模型、`.env`、網路；第一次要 `pip install -r tests/requirements.txt`，詳見 docs/DEVELOPMENT.md「跑測試」）。結果寫在 PR 說明裡。

## 檔案地圖

| 位置 | 內容 |
|---|---|
| `app.py` | Flask 路由與全部 API（`/api/keystroke/*`、`/api/website/*`、`/api/record/delete`、`/api/defense/*`、`/api/report/pdf`、`/api/chat/*`） |
| `models/job_registry.py` | 一鍵錄製工作的登記與自動刪除（錄製結束後保留 10 分鐘，`SCA_RECORDING_TTL_SEC` 可調） |
| `templates/index.html` | 主平台單頁（hash 路由切換分頁） |
| `static/js/script.js` | 路由、皮可聊天 |
| `static/js/risk.js` | **鍵盤與網站的分級規則**。畫面直接使用此檔的示範門檻，PDF 讀同一份 JSON 設定 |
| `static/js/engine.js` | 偵測引擎（檔案分類、上傳辨識、一鍵錄製）與報告 PDF。**不保存任何結果**（不寫 sessionStorage／localStorage） |
| `static/js/results.js` | 結果畫面共用的片段；偵測頁與防禦頁都用，不要各寫一份 |
| `static/js/detect.js`、`defense.js` | 偵測頁、防禦頁。**兩頁各自把結果放在記憶體，互不讀取、不保存、不比較**；各有自己的 PDF（`kind=detect`／`kind=defense`）與「刪除這次錄音」 |
| `static/js/home.js`、`enterprise.js` | 首頁新聞區、商業方案表單 |
| `games/piko-cafe/` | 偵探遊戲《午夜訊號咖啡》原始碼與測試；`npm run build` 輸出到 `static/games/piko-cafe/`（要提交），網站用 iframe 載入。規則看 `games/piko-cafe/README.md` |
| `static/js/motion.js`、`keyfx.js` | 動態層、背景大鍵盤（減少動態效果時關閉） |
| `static/js/i18n.js`、`i18n-dict.js` | 中英切換。**新增畫面文字要同步補英文**；含數字的句子用 patterns |
| `static/js/tour.js` | 網站導覽（7 步）；導覽文字的英文在 `i18n-dict.js` |
| `static/css/theme.css`、`shell.css`、`pages.css` | 樣式都放在 `.v2` 範圍（新元素要包在 `<div class="v2">` 裡）。內容寬度全站 1280px。避免 `card`、`hint`、`mono`、`panel` 這類常見類別名稱，加前綴 |
| `tests/` | **自動化測試**（Playwright 走瀏覽器、後端單元測試、Node 測試）。`python tests/run.py` 一個指令跑全部；伺服器由測試自己起、API 用固定回應模擬、不連網。截圖與暫存放 `tests/_out/`（不提交）。每支測試的說明在 `tests/README.md` |
| `scripts/` | 安裝與檢查用的小工具：`install_torch.py`（挑 torch 版本）、`check_gemini_key.py`（檢查 Gemini 金鑰能不能用；會連網，不是測試） |
| `models/keystroke/`、`models/website/` | 兩個模組的 pipeline 與權重（直接放在 repo 裡，**沒有使用 Git LFS**；最大的 `keystroke_cnn_v20.pth` 約 48 MB） |
| `defenses/` | 防禦 A、B 的實作。`defenses/keystroke_defense/decoy_sounds/` 的 1007 個誘餌音 wav **要進 git**（`.gitignore` 對這個資料夾有例外，其他 wav 仍排除；不要把錄音檔放進去） |
| `downloads/` | 桌面版安裝檔（`*.exe` 不進 git） |
| `docs/design/redesign-demo.html` | 改版的設計規格 |

## 工作流程（一定要照做）

使用者會用下面這些說法叫你做事。照對應的步驟做，**每一步要等使用者確認的地方一定要停下來等**。

### 「開 issue：〈要做的事〉」

1. 先讀相關程式，弄清楚現況。**不要改任何檔案。**
2. 依 `.github/ISSUE_TEMPLATE/` 的格式寫草稿：標題（`[功能] …` 或 `[錯誤] …`，20 字內）、背景、要做的事（具體到檔案或頁面）、驗收標準（可實際檢查的勾選清單）、不在這次範圍。
3. 把草稿給使用者看，**等使用者說可以再建立**。
4. 內文存成暫存檔，`gh issue create --title "<標題>" --body-file <暫存檔> --label <feature 或 bug>`。
5. 回報 issue 編號與網址。

### 「開工 #〈編號〉」

1. `gh issue view <編號>`，讀懂要做什麼與驗收標準。
2. `git status`。有未提交的變更就**停下來**問使用者，不要自己決定。
3. `git fetch origin`，從 `origin/main` 開分支：`git switch -c <分支名> origin/main`。
   分支名：`feat/`、`fix/`、`docs/`、`chore/`、`style/` 開頭，接 `<編號>-<英文簡述>`。
4. 列出實作計畫（改哪些檔案、分幾個 commit），**等使用者確認後才開始改**。

### 實作中

- 小步提交，commit 訊息：`<type>(<範圍>): <中文說明> (#<編號>)`，例：`feat(home): 新聞區改成發牌展示 (#56)`。
- 只 `git add` 這次改到的檔案，**不要用 `git add -A` 或 `git add .`**。
- 一個 issue 只做一件事；發現別的問題，回報給使用者，建議另開 issue，不要順手改。

### 「檢查」

只檢查與回報，不改檔案：

1. `git status`、`git diff --stat origin/main...HEAD`：確認沒有不相關的變更。
2. 不該進版控的：`.env`、`*.bak*`、`*.wav`、`venv/`、`uploads_tmp/`、`_handoff/`、大型模型檔。
3. 機密：在 diff 搜尋 `API_KEY`、`TOKEN`、`hf_`、`AIza`，有就立刻停下回報。
4. 改到的 `.py` 跑 `python -m py_compile`。
   改到畫面或行為的話，跑全部測試 `python tests/run.py`，並確認 `tests/` 有同步更新（見「絕對規則」的測試規則）。
5. 競賽用詞：搜尋「購買、訂閱、價格、試用、下單」並列出位置（商業方案頁 `#v-enterprise` 例外，見下方）。
6. 數字：畫面文字裡的實測數字逐一對照下方「已核實數字」。
7. 對照 issue 驗收標準逐條說明；需要人用瀏覽器確認的，寫出要點哪裡、看什麼。

### 「開 PR」

1. 確認不在 `main`。
2. 先做一次「檢查」；有沒通過的，回報並等使用者決定。
3. `git push -u origin <分支名>`。
4. 依 `.github/pull_request_template.md` 寫內文，一定要有 `Closes #<編號>`、改了什麼、怎麼驗證、沒驗證到的地方。
   `gh pr create --title "<同 issue 標題>" --body-file <暫存檔> --base main`
5. 回報 PR 網址。**不要合併。**

## 絕對規則

- **不准**：直接改或推 `main`、`git push --force`／`-f`、`git reset --hard`、`gh pr merge`、刪除不是你開的分支。合併一律由使用者在 GitHub 上做。
- **機密**：不要讀、印出或提交 `.env`（裡面有 GEMINI_API_KEY、HF_TOKEN）。需要設定值時看 `.env.example`。
- **測試（`tests/`，#78）**：
  1. 改到畫面或行為的 PR，要同步更新 `tests/`（新增、修改，或刪掉已經不存在的功能的測試）。
  2. 開 PR 前跑全部測試（`python tests/run.py`），把結果（幾個檔案、幾項通過、用時、有略過的項目）寫在 PR 說明。
  3. 「本來就失敗」不是理由：要嘛修好，要嘛在 issue 說明原因並取得使用者同意暫時略過；同意的略過要寫在 PR。
  4. 即使使用者說「做完直接合併」，也只開 PR，由使用者自己合併。
- **不要產生 `*.bak` 備份檔**。git 就是備份。
- **不保存使用者的輸入**：結果只放記憶體；錄音只暫存在伺服器記憶體、會自動刪除；log 不記錄辨識文字、按鍵、資源數值。
- **鍵盤與網站分開評估。** 鍵盤有正確答案且至少 10 下按鍵時依字元正確率分級，其餘顯示「無法評估」與原因，不顯示正確率。網站用使用者選填的實際類別分級，依據一律標「模型信心（不是正確率）」。未選或不想回答時顯示「無法評估」，並提示「選擇實際類別後才能評估」。示範門檻統一放在 `static/js/risk.js`，改規則前先問。
- **數據不能捏造。** 實測數字只能用下方「已核實數字」；示範用的假資料要在畫面上標「示範」。文獻數字可以引用，但要標出處，不能寫成專題實測。
- **競賽規則**：
  - 作品不得商品化：不寫「購買、訂閱、價格、試用、立即下單」，用「規劃中」「企業版構想」。
    - **例外**：商業方案頁（`#v-enterprise`）的用字依使用者決定，版面與文案依 `_handoff/enterprise-plans/business-page-demo-v2.html`。此頁可使用商品化用語。
  - 不得使用中國或中資的模型與服務（目前用 Meta Llama、Google Gemini，換模型前先問）。
  - 不放成員姓名、學校、指導老師（匿名審查）。
- **字級一律用變數，不要寫死 `font-size`**（#70）：`theme.css` 的 `.v2` 定義了 `--fs-body` 17px（內文）、`--fs-sub` 16px（卡片說明、灰字描述）、`--fs-note` 14.5px（註記：示範門檻、出處、狀態訊息）、`--fs-tag` 13.5px（膠囊、小標籤）、`--fs-h3` 20px（小標題）、`--fs-h2` 22px（區塊標題），`--fs-lead` 24px（開場白大字；手機 20px），行高 `--lh-body` 1.7；手機（≤640px）各小 1px（tag 取 13px；lead 例外，直接 20px）。新增文字（CSS、`index.html` 的 inline style、JS 產生的 HTML）一律用這些變數；最小 13px；純裝飾文字（牌背 `SCA MONITOR`、背景鍵盤的鍵帽字）例外，要在註解說明。粗體大標題（h1、hero、各頁大標）沿用原本的 `clamp()`。偵探遊戲（iframe 內）不適用。
- 主選單在 `shell.css` 的 `nav.main` 使用 `--fs-nav`。寬版桌面為 18px，寬度 ≤1180px 時為 17px。
- **介面文字用繁體中文**，語氣白話、簡短；英文只用在專有名詞或英文版。
- 不確定需求時先問，不要猜。

## 已核實的實測數字（只能引用這些）

| 項目 | 數字 |
|---|---|
| 鍵盤：字元正確率（CNN → 模糊修正 → LLM） | 88.41% → 89.53% → 92.46% |
| 鍵盤：單字正確率 | 54.31% → 87.22% |
| 鍵盤：整句完全正確 | 2.5% → 57.5% |
| 防禦 A：字元正確率 | 92.46% → 64.60% |
| 防禦 A：BLEU（0–100 分，不是 %） | 75.27 → 39.53 |
| 網站辨識準確率 / Macro-F1 | 97.93%（0.98） |
| 防禦 B：網站辨識 / Macro-F1 | 44.23%（0.34），防禦後模型多半猜成「遊戲」 |
| 網站辨識跨電腦 | 93.28% |
| 手機錄音的鍵盤辨識 | 12–20% |
| 鍵盤跨裝置 | 文件中有 73% 與 78.92% 兩種說法，**未確認，不要引用** |
