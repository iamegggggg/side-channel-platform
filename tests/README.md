# tests/：自動化測試

用法與安裝步驟寫在專案根目錄 [docs/DEVELOPMENT.md](../docs/DEVELOPMENT.md) 的「跑測試」。這份只列每支測試在測什麼。

```bat
venv\Scripts\python.exe tests\run.py                  REM 跑全部（預設不含 setup 測試）
venv\Scripts\python.exe tests\run.py about deck       REM 只跑檔名含 about 或 deck 的
venv\Scripts\python.exe tests\run.py --list           REM 列出全部
venv\Scripts\python.exe tests\test_about.py           REM 直接跑單一檔案也可以
```

## 共通規則

- 不需要 GPU、模型、`.env`、網路。伺服器由測試自己在 `127.0.0.1` 的空閒埠啟動；API 回應用 `page.route` 的固定回應模擬；瀏覽器封鎖所有外部網路（包含 Google 字型）。
- 每支測試印 `PASS`／`FAIL` 行與最後的統計，失敗時結束代碼不是 0；結束代碼 77 代表「略過」（缺少 Node.js 或 torch 這類環境條件，會印出原因）。
- 截圖預設不存；`python tests/run.py --shots` 才寫到 `tests/_out/`（已在 `.gitignore`）。
- 測試資料都是合成的（假 WAV、假 CSV），不放金鑰、個資與使用者錄音。
- **新增或修改測試**：共用的模擬回應在 `lib/detect_fx.py`、`lib/defense_fx.py`；啟動伺服器與瀏覽器用 `lib/harness.py` 的 `base()`、`launch(p)`。看 `test_faq.py` 這種短檔當範本。
- **動畫與計時類的檢查不要看真實時間**（#83）：電腦忙的時候真實時間會拖長、瀏覽器主執行緒也會停頓，量「100ms 內走多遠」「固定等 400ms」這類寫法會偶發失敗。做法：① 用 `page.clock` 控制頁面時間。**只 `install()` 不會停住時間**（假時鐘仍跟著真實時間走），要 `install(time=…)` 之後立刻 `pause_at(…)`，時間才只在 `run_for()` 時前進（Python 版的時間單位是秒）；② 頁面狀態靠網路回應或真實計時（模擬 API、CSS 過渡、Web Animations）改變的，不要用固定的 `wait_for_timeout`，改等狀態成立（`aria-checked`、class、computed style），再往下；③ 不能放寬門檻了事。範例：`test_defense_wave.py`（停住的假時鐘＋固定亂數種子）、`test_news_scroll.py`（假時鐘一格 16ms 推進，驗位置曲線貼著緩動曲線）、`test_news_deck.py` 的 `until()`。
- 版面類測試（卡片文字有沒有被截、換行）以 Noto Sans TC 為準；網站原本從 Google 載入，測試封鎖網路後只剩本機字型，沒裝的電腦會看到提醒，這類檢查的數字可能和實際網站不同。

## 每支測試在測什麼

### 網頁（Playwright）

| 檔案 | 內容 |
|---|---|
| `test_home_layout.py` | 首頁結構：沒有舊的簽名區、標誌與副標不變形、整頁沒有橫向捲軸 |
| `test_home_text.py` | 首頁按鈕與文字（中英）、SCA-Defense 名稱保留、英文版沒有殘留中文、皮可常見問題英文 |
| `test_about.py` | 首頁「關於我們」：開場白、製作動機、字級、皮可圖、中英 |
| `test_news_deck.py` | 新聞「發牌」：16 則內容、發牌／再發／收牌／篩選／翻牌／鍵盤／音效開關／減少動態效果 |
| `test_news_scroll.py` | 發牌時頁面跟著捲動並置中（1440×900、1280×720、390×844） |
| `test_news_cardfit.py` | 16 張新聞卡的文字沒被截斷或溢出（中英、三種寬度） |
| `test_motion.py` | 動態層：進場動畫、捲動進度條、數字跳動、選單底線；減少動態效果時關閉；偵探遊戲頁不套用 |
| `test_keyfx.py` | 背景大鍵盤：滑過會亮；卡片上、手機寬度、減少動態效果、發牌桌上不亮；另含皮可聊天的空白狀態 |
| `test_tour.py` | 網站導覽：自動播放條件（只在首頁、每次打開網站一次）、七步與跳頁、跳過與重播、「網站導覽」按鈕 |
| `test_faq.py` | 皮可常見問題按鈕 |
| `test_i18n.py` | 中英切換：各頁沒有殘留中文、數字與專有名詞不被翻、`?lang=en`、皮可對話英文化、手機沒有橫向捲軸 |
| `test_game.py` | 偵探遊戲頁：選單、iframe 載入／卸載、版面高度、警告標示、導覽 |
| `test_detect.py` | 偵測頁：上傳、風險區塊、無法評估、猜中猜錯、一鍵錄製各種情況 |
| `test_wrong_chars.py` | 猜錯的字元標示（紅字淡紅底、圖例） |
| `test_module3_off.py` | 沒有 CUDA／沒有 token 時，語言模型語意還原停用的畫面 |
| `test_defense.py` | 防禦頁：檢測流程、結果、錯誤與提早停止、實際類別選擇 |
| `test_defense_toggle.py` | 防禦 A、B 開關：網頁上沒有音量與強度控制、CPU／記憶體讀數、減少動態效果 |
| `test_defense_wave.py` | 防禦頁的波形示意動畫：沒按鍵時是平線、聲波連續震盪、捲動速度、開 B 後的紅色雜訊線 |
| `test_detect_defense_isolation.py` | 偵測頁與防禦頁的結果互不相通、不寫入瀏覽器儲存、PDF 鈕送出的內容 |
| `test_recording_ui.py` | 一鍵錄製的「刪除這次錄音」、10 分鐘自動刪除提示、離開網頁時刪除 |
| `test_layout_ia.py` | 結果卡的資訊架構（風險區塊在卡裡）、全站寬度 1280px、左緣對齊、長段落寬度 |
| `test_enterprise.py` | 商業方案頁：結構與關鍵字（標題、三個客群、四種收費方式、`#biz-*` 錨點、表單、手機）；IT 管理後台儀表板（#85）：展開捲動與焦點、各區塊、部門篩選、遠端開啟後數字更新、政策控制、狀態訊息、示範標示、斷點欄數、減少動態效果、不寫儲存不送 POST、英文版（含互動後動態文字）、手機 |
| `test_competition_rules.py` | 競賽規則：商業方案頁以外沒有商品化用語（中英） |

### 後端與腳本

| 檔案 | 內容 |
|---|---|
| `test_pdf.py` | `/api/report/pdf`：兩種報告、檔名、中文、特殊字元、錯誤處理、log 不含內容 |
| `test_recording_backend.py` | 一鍵錄製的錄音與資源紀錄只放記憶體：保留、過期、刪除、下載、暫存檔、log |
| `test_pipeline_backend.py` | 辨識管線：語言模型載入失敗時的行為（假的 transformers／peft，不下載模型）。需要 torch，沒有就略過 |
| `test_backend_keystroke_held.py` | **網頁後端版**防禦 A（`defenses/keystroke_runtime.py`）長按只觸發一次。**不是桌面版安裝檔**（`defense_acoustic.py` 不在這個 repo），桌面版的長按問題這支沒有涵蓋 |
| `test_backend_keystroke_volume.py` | **網頁後端版**防禦 A 的音量（執行層、管理器、API） |
| `test_install_torch.py` | `scripts/install_torch.py`：怎麼挑 torch 版本、失敗時退回 CPU 版（不會真的 pip install） |
| `test_check_gemini_key_script.py` | `scripts/check_gemini_key.py` 不會印出金鑰（成功、HTTP 錯誤、連線錯誤）；用假網路與假金鑰 |
| `test_engine.js`、`test_risk.js` | `static/js/engine.js` 的流程與 `static/js/risk.js` 的風險分級（Node.js；沒有 Node 就略過） |
| `test_setup_windows.py` | **預設不跑**，要加 `--include-setup`：用 cmd 實際執行「pip 換成 echo」的 `setup_windows.bat` 副本，並檢查真正的檔案位元組結構。只能在 Windows；cmd 讀含中文的批次檔偶爾自己出錯，這支最多重試 3 次 |
