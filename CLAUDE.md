# SCA Monitor — 給 AI 助手的專案說明

> 這份檔案會在每次對話開始時自動載入。請先讀完再動手。
> 人類版的完整流程說明在 `docs/WORKFLOW.md`。
> Codex 的規則在 AGENTS.md，改規則時兩份要一起改

## 這是什麼

旁通道（side-channel）資安教育平台，資管系畢業專題，參加競賽用。
Flask 後端 + 單頁前端，兩個辨識模組、兩種網頁版防禦，另有桌面防護程式 SCA-Defense（不在這個 repo）。

- 模組一・鍵盤聲學辨識：`.wav` → CoAtNetLite CNN 逐鍵辨識 → rapidfuzz 模糊字典修正 → Llama-3.2-3B QLoRA 語意還原
- 模組二・資源旁通道辨識：60 列 LHM 資源紀錄（CPU/記憶體/GPU/網速）→ Keras 模型 → 搜尋/影音/聊天/遊戲
- 防禦 A：誘餌按鍵聲（1007 個 wav）；防禦 B：資源掩護雜訊
- 皮可聊天：Google Gemini（`/api/chat/ask`），常見問題在 `pico_faq.json`

## 怎麼跑

```bat
REM Windows（第一次：setup_windows.bat；之後：start_windows.bat）
venv\Scripts\python.exe app.py   REM http://localhost:5000（不用 activate：venv 搬過資料夾後 activate 會指到舊路徑）
```

- 自動化測試在 `tests/`：`python tests/run.py` 跑全部，`python tests/run.py about deck` 只跑指定的（不需要 GPU、模型、`.env`、網路；第一次要 `pip install -r tests/requirements.txt`，詳見 docs/DEVELOPMENT.md「跑測試」）。改完還是要 `python -m py_compile app.py`，再開瀏覽器手動走一遍改到的頁面。
- 模型載入很慢、需要 GPU 才會快；只改前端時不必等模型。
- 沒有 CUDA（裝到 CPU 版 torch、沒有 NVIDIA 顯示卡）、沒有 `HF_TOKEN`、或 Llama 載入失敗時，語言模型語意還原（模組一第三階段）會自動停用，模組一、二照常；原因在回應的 `module3_reason`、偵測頁與伺服器 log。`setup_windows.bat` 會依 `nvidia-smi` 裝 CUDA／CPU 版 torch（`scripts/install_torch.py`）。

## 檔案地圖

| 位置 | 內容 |
|---|---|
| `app.py` | Flask 路由與全部 API（`/api/keystroke/*`、`/api/website/*`、`/api/defense/*`、`/api/report/pdf`、`/api/chat/*`、`/api/quiz/*`） |
| `templates/index.html` | 主平台單頁（hash 路由切換分頁） |
| `static/js/script.js` | 路由（網址 hash 切換分頁、`#report` 導到防禦頁）、皮可聊天 |
| `static/js/risk.js` | **鍵盤與網站的分級規則**。畫面直接使用此檔的示範門檻，PDF 讀同一份 JSON 設定 |
| `static/js/engine.js` | 偵測引擎（檔案分類、上傳辨識、一鍵錄製，不碰畫面）與兩頁共用的「下載報告 PDF」。**不保存任何結果**（不寫 sessionStorage／localStorage），載入時刪除舊版的 `sca.state.v1` |
| `static/js/results.js` | 偵測頁與防禦頁共用的鍵盤、網站風險總覽和皮可表情 |
| `static/js/detect.js`、`defense.js` | 偵測頁（上傳、一鍵錄製、這次偵測的結果：模組一、模組二、風險總覽、「下載偵測報告 PDF」）、防禦頁（防禦 A、B 開關、「在目前的防禦設定下檢測」、這次檢測的結果、「下載防禦檢測報告 PDF」）。**兩頁各自把結果放在自己的記憶體，互不讀取、不保存、不比較**（重新整理就清空；平台不想存取使用者自己的輸入）。網頁版沒有音量與雜訊強度的控制項（調整功能只在 SCA-Defense 桌面版提供），後端 API 的 `volume`、`intensity` 參數保留給桌面版 |
| `static/js/home.js`、`enterprise.js` | 首頁新聞與論文的「發牌」展示（#56：16 則內容放在 `index.html` 的 `<template id="nd-src">`，`data-id` 對應 `static/img/news/<id>.webp`；一次發 8 張（桌面寬度 ≥1100px 固定一排 4 張）、再發／收牌／篩選；Web Audio 合成音效；發牌與收牌時頁面自己捲到這批牌／牌堆（rAF 緩動，使用者操作即停止，減少動態效果時直接定位）；樣式類別一律 `nd-` 前綴，放在 `pages.css` 末段）、商業方案表單。新增新聞：在 template 加一則、補一張 720×480 的 webp、補字典英文 |
| `games/piko-cafe/` | **偵探遊戲《午夜訊號咖啡》的原始碼、測試與說明**（純前端，不呼叫 API）。`npm run build` 輸出到 `static/games/piko-cafe/`（建置產物，要提交）；網站的「偵探遊戲」頁用 iframe 載入它（`script.js` 進頁才載入、離開就卸載），樣式與主站隔離。遊戲文案規則與建置、測試方法看 `games/piko-cafe/README.md` |
| `static/js/motion.js`、`keyfx.js` | 動態層（進場、數字跳動、長條成長、捲動進度、選單底線；減少動態效果時關閉）、背景大鍵盤（滑鼠經過的鍵亮起；手機寬度與減少動態效果時不觸發） |
| `static/js/i18n.js`、`i18n-dict.js` | 中英切換：引擎用 MutationObserver 即時換掉畫面上的文字節點與屬性；字典 `i18n-dict.js`（逐個文字節點比對，含數字的句子用 patterns）。**新增畫面文字要同步補英文**；常見問題用 id 對照；Gemini 回答、使用者輸入不翻 |
| `static/js/tour.js` | 網站導覽（7 步，聚光燈＋皮可說明卡）：只在首頁自動播、每次打開網站（新分頁）播一次（`sessionStorage`）；`?tour`、頁首「網站導覽」鈕、皮可常見問題第一顆可重看；導覽文字的英文在 `i18n-dict.js` |
| `static/css/theme.css`、`shell.css`、`pages.css` | 改版的色彩變數、外框（頁首／頁尾／皮可）、首頁／偵探遊戲頁外框／商業方案的樣式。色彩變數與樣式都放在 `.v2` 範圍（不放 `:root`；新元素要包在 `<div class="v2">` 裡）。內容寬度全站統一 1280px（`.v2 .wrap`，頁首、頁尾、各頁左緣對齊；長段落自己限制約 40em）。設計稿裡與常見名稱相衝的類別（`card`、`hint`、`mono`、`panel`、`bars`、`verdict`、`stage`）在新版改名為 `v2-xxx` |
| `tests/` | **自動化測試**（Playwright 走瀏覽器、後端單元測試、Node 測試）。`python tests/run.py` 一個指令跑全部；伺服器由測試自己起、API 用固定回應模擬、不連網。截圖與暫存放 `tests/_out/`（不提交）。每支測試的說明在 `tests/README.md` |
| `scripts/` | 安裝與檢查用的小工具：`install_torch.py`（挑 torch 版本）、`check_gemini_key.py`（檢查 Gemini 金鑰能不能用；會連網，不是測試） |
| `models/keystroke/`、`models/website/` | 兩個模組的 pipeline 與權重（直接放在 repo 裡，**沒有使用 Git LFS**；最大的 `keystroke_cnn_v20.pth` 約 48 MB） |
| `models/job_registry.py` | **一鍵錄製工作的登記簿**（#54）：錄音、按鍵事件、資源紀錄**只放記憶體、不寫硬碟**，辨識完 10 分鐘自動刪除、可立即刪除（`POST /api/record/delete`）、同一頁開始新錄製時刪舊的、關閉伺服器全清。新增任何會留下使用者輸入的功能，都要走這套規則；log 不准記錄音、按鍵、資源數值 |
| `defenses/` | 防禦 A、B 的實作。`defenses/keystroke_defense/decoy_sounds/` 的 1007 個誘餌音 wav **要進 git**（`.gitignore` 對這個資料夾有例外，其他 wav 仍排除；不要把錄音檔放進去） |
| `quiz_module/` | 舊小測驗題庫（網頁已改成偵探遊戲，不再呼叫 `/api/quiz/*`，暫時保留） |
| `docs/design/redesign-demo.html` | **改版的設計規格**：新平台長相與互動都以這份 demo 為準 |
| `docs/WORKFLOW.md` | 人類看的協作流程 |

## 工作流程（一定要照做）

1. **先有 issue 才動工。** 沒有 issue 編號就先用 `/issue` 寫一張，讓使用者確認後建立。
2. **從 issue 開分支，不准直接改 `main`。** 用 `/start <issue 編號>`。分支名：`feat/<編號>-<簡述>`、`fix/…`、`docs/…`、`chore/…`、`style/…`。
3. **小步提交。** commit 訊息格式：`<type>(<範圍>): <中文說明> (#<編號>)`，例：`feat(home): 新增防禦前後對照卡片 (#12)`。
4. **提交前驗證。** 用 `/check`。
5. **開 PR，由人合併。** 用 `/pr`，內文要有 `Closes #<編號>`。**不要自己 merge、不要 force push、不要 `reset --hard`。**
6. 一個 issue 只做一件事。做到一半發現別的問題，開新 issue，不要順手改。

## 絕對規則

- **機密**：不要讀、印出或提交 `.env`（裡面有 GEMINI_API_KEY、HF_TOKEN）。需要設定值時看 `.env.example`。
- **測試（`tests/`，#78）**：
  1. 改到畫面或行為的 PR，要同步更新 `tests/`（新增、修改，或刪掉已經不存在的功能的測試）。
  2. 開 PR 前跑全部測試（`python tests/run.py`），把結果（幾個檔案、幾項通過、用時、有略過的項目）寫在 PR 說明。
  3. 「本來就失敗」不是理由：要嘛修好，要嘛在 issue 說明原因並取得使用者同意暫時略過；同意的略過要寫在 PR。
  4. 即使使用者說「做完直接合併」，也只開 PR，由使用者自己合併。
- **不要再產生 `*.bak` 備份檔**（專案裡已經有一堆）。git 就是備份；要保留舊版就開分支。
- **鍵盤與網站分開評估。** 鍵盤有正確答案且至少 10 下按鍵時依字元正確率分級，其餘顯示「無法評估」與原因，不顯示正確率。網站用使用者選填的實際類別分級，依據一律標「模型信心（不是正確率）」。未選或不想回答時顯示「無法評估」，並提示「選擇實際類別後才能評估」。示範門檻統一放在 `static/js/risk.js`，改規則前先問。
- **數據不能捏造。** 畫面或文件上的實測數字只能用下面「已核實數字」。示範用的假資料一定要在畫面上標「示範」。
- **競賽規則**：
  - 作品不得已商品化：不要寫「購買、訂閱、價格、試用、立即下單」這類字眼，用「規劃中」「企業版構想」。
    - **例外**：商業方案頁（`#v-enterprise`）的用字依使用者決定，版面與文案依 `_handoff/enterprise-plans/business-page-demo-v2.html`。此頁可使用商品化用語。
  - 不得使用中國或中資的模型與服務（目前用 Meta Llama、Google Gemini，換模型前先問）。
  - 不要放成員姓名、學校、指導老師（匿名審查）。
- **字級一律用變數，不要寫死 `font-size`**（#70）：`theme.css` 的 `.v2` 定義了 `--fs-body` 17px（內文）、`--fs-sub` 16px（卡片說明、灰字描述）、`--fs-note` 14.5px（註記：示範門檻、出處、狀態訊息）、`--fs-tag` 13.5px（膠囊、小標籤）、`--fs-h3` 20px（小標題）、`--fs-h2` 22px（區塊標題），`--fs-lead` 24px（開場白大字；手機 20px），行高 `--lh-body` 1.7；手機（≤640px）各小 1px（tag 取 13px；lead 例外，直接 20px）。新增文字（CSS、`index.html` 的 inline style、JS 產生的 HTML）一律用這些變數；最小 13px；純裝飾文字（牌背 `SCA MONITOR`、背景鍵盤的鍵帽字）例外，要在註解說明。粗體大標題（h1、hero、各頁大標）沿用原本的 `clamp()`。偵探遊戲（iframe 內）不適用。
- 主選單在 `shell.css` 的 `nav.main` 使用 `--fs-nav`。寬版桌面為 18px，寬度 ≤1180px 時為 17px。
- **介面文字用繁體中文**，語氣白話、簡短；英文只用在專有名詞或語言切換的英文版。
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

文獻數字可以引用，但必須標出處，不能寫成專題實測。

## 改版（三個階段都已完成）

第一階段（外觀）、第二階段（偵測與防禦頁接上 API）、第三階段（導覽、中英切換、背景鍵盤特效、動畫，#15）都已完成。以下是設計規格摘要，之後改動前端時仍以它為準：

前端要改成 `docs/design/redesign-demo.html`（草案 v22，已定案）的樣子，細節看 `docs/design/README.md`：
- 淺色主題（淺紅漸層背景、白卡片、深青綠強調色）、背景大鍵盤特效
- 選單：首頁、偵探遊戲（原小測驗，網址仍是 `#game`）、偵測、防禦、商業方案；沒有獨立的「檢測報告」頁：偵測頁與防禦頁各自有自己的報告 PDF，兩頁的結果互不相通（#52）
- 九種皮可表情圖在 `static/img/pico/`，用法見 `docs/design/README.md`
- 右下角皮可聊天（保留現有 Gemini 串接）、網站導覽、中英切換

做法：**一頁一個 issue**，把 demo 裡的版面搬進 `templates/` 與 `static/`，並把 demo 的模擬資料換成真正的 API 回傳。demo 裡的模擬邏輯（`simulate`、`siteProbs`）只是示意，不要搬進正式版。
