# SCA Monitor 開發說明

> 專案介紹與快速開始在根目錄的 [README.md](../README.md)。這份是給開發者與組員的完整說明：安裝、資料來源、測試與 API。

SCA Monitor 的辨識平台：將兩個側通道辨識模型整合成一個可以用瀏覽器操作的網站，並提供對應的防禦模組。

| 模組 | 輸入 | 輸出 | 來源 |
|---|---|---|---|
| 模組 1：鍵盤聲學辨識 | 打字聲音 `.wav` | 還原出的文字（CNN → 模糊比對 → LLM 語意校正） | `2026717.zip` |
| 模組 2：資源側通道網站辨識 | 系統資源監控 `.csv`（CPU/記憶體/GPU/網速） | 目前最可能使用的網站/應用（Google/Netflix/Teams/Game） | `網頁辨識V3.zip` |

兩個模組各自獨立運作，共用同一個 Flask 後端與同一個網頁前端（首頁／偵探遊戲／偵測／防禦／商業方案五個分頁，用網址 hash 切換）。

```
platform/
├── app.py                      ← Flask 後端，兩組 API
├── requirements.txt
├── .env.example                ← 複製成 .env 並填入你的 HF_TOKEN
├── setup_windows.bat / setup_mac.sh   ← 組員第一次用，雙擊/執行一次
├── start_windows.bat / start_mac.sh   ← 組員之後每次啟動用
├── templates/index.html        ← 前端頁面（單頁，五個分頁，用網址 hash 切換）
├── static/css/theme.css, shell.css, pages.css   ← 色彩變數、外框、各頁樣式
├── static/js/script.js         ← 分頁路由、皮可聊天
├── static/js/risk.js, engine.js, detect.js, defense.js   ← 風險等級規則、偵測引擎、偵測頁、防禦頁
├── static/js/home.js, enterprise.js                      ← 首頁、商業方案頁
├── games/piko-cafe/                                      ← 偵探遊戲的原始碼與測試（建置到 static/games/piko-cafe/）
├── static/js/motion.js, keyfx.js                         ← 動態層（進場、數字跳動、捲動進度、選單底線）、背景鍵盤特效
├── static/js/i18n.js, i18n-dict.js                       ← 中英切換（引擎）與中英字典
├── static/js/tour.js                                     ← 網站導覽
├── hardware_agent/              ← （選填）C# 小程式，讀真實硬體感測器
│   ├── HardwareAgent.csproj
│   ├── Program.cs
│   ├── app.manifest
│   ├── publish_windows.bat      ← 你執行一次，打包成免裝 SDK 的 .exe
│   └── vendor/LibreHardwareMonitorLib/  ← 你提供的 0.9.6 原始碼（ProjectReference）
└── models/
    ├── keystroke/               ← 模組 1：CNN + fuzzy + LLM adapter
    │   ├── pipeline.py
    │   ├── mic_recorder.py      ← 一鍵錄製：伺服器端麥克風錄音＋全域按鍵擷取（跟 recorder_simple.py 同一套）
    │   ├── keystroke_cnn_v20.pth
    │   ├── module2_fuzzy_match.py
    │   ├── top10k_words.txt
    │   └── my_asca_model_v24/   ← LoRA adapter（只保留最終版本，訓練 checkpoint 已移除）
    ├── job_registry.py          ← 一鍵錄製工作的共用登記簿：只放記憶體、10 分鐘到期自動刪除、可立即刪除（#54）
    └── website/                 ← 模組 2：Keras 模型
        ├── pipeline.py
        ├── lhm_recorder.py      ← 優先資料來源：直接連 LibreHardwareMonitor 網頁伺服器（跟訓練資料一致）
        ├── recorder.py          ← 即時錄製（優先用 lhm_recorder，再 hardware_agent，最後 psutil）
        └── saved_model_site/
```

## 給組員：怎麼在自己電腦上跑起來

因為「即時錄製系統資源」這個功能本來就是要抓**使用者自己電腦**的資源狀況，
所以沒辦法架一台伺服器讓大家連過去用——那樣錄到的會是伺服器的資源，不是
組員自己電腦的。**每個人還是要在自己電腦上跑一份**，但我把安裝跟啟動都包
成腳本了，組員不用打指令，用雙擊的就好：

**Windows：**
1. 把整個 `platform` 資料夾傳給組員
2. 組員雙擊 `setup_windows.bat`（只需要跑這一次）
3. 之後每次要用，雙擊 `start_windows.bat`，會自動開瀏覽器到 `localhost:5000`

**Mac / Linux：**
1. 把整個 `platform` 資料夾傳給組員
2. 開終端機執行一次：`bash setup_mac.sh`
3. 之後每次要用執行：`bash start_mac.sh`

如果要用「即時錄製系統資源」，還需要另外啟動 `hardware_agent`（見下面
HardwareAgent 那段）。只用 CSV 上傳或鍵盤聲學辨識的話，不需要這一步。

**組員第一次使用，先確認三件事：**
- **防禦 A 的誘餌音已經在 repo 裡**：`defenses/keystroke_defense/decoy_sounds/` 的 1007 個 wav（約 25 MB）
  clone 下來就有，不用另外拿。（`.gitignore` 只對這個資料夾放行 wav；其他 wav 是錄音檔，仍然排除，**不要提交**。）
- **桌面版 SCA-Defense 安裝檔不在 repo 裡**：要放進 `downloads/` 資料夾，頁面上「下載 SCA-Defense」按鈕才會有檔案；
  安裝檔要另外向負責人拿，沒有放的話按鈕會換成說明。
- **HF token 要自己申請**：模組一第三階段（語言模型語意還原）需要自己的 Hugging Face token，
  並到 `meta-llama/Llama-3.2-1B-Instruct` 頁面同意使用條款，填進自己的 `.env`（見下面「手動安裝」的 `HF_TOKEN`）；
  不要用別人的 token、也不要提交 `.env`。沒有設定時系統會自動跳過這一步，其他功能照常。

### 讓組員不用裝 .NET SDK 也能跑 HardwareAgent

正常情況下組員要跑 `hardware_agent` 得自己裝 .NET SDK。想省掉這一步的話，
**你自己**在你的 Windows 電腦上執行一次：

```powershell
cd hardware_agent
publish_windows.bat
```

會產生一支 `hardware_agent\publish\HardwareAgent.exe`，這支檔案本身就包含
所有需要的東西，把它傳給組員，他們**不用裝 .NET SDK**，直接雙擊執行就好
（一樣要「以系統管理員身分執行」）。

⚠️ 這個 exe 是編給 Windows x64 用的，組員如果是 Mac 就沒辦法用這支 exe，
只能自己裝 .NET SDK 跑 `dotnet run`（Mac 上大部分感測器讀不到 vendor 數值，
GPU 也大多讀不到，實用性有限，主要還是設計給 Windows 用的）。

### 如果只是想讓大家「看同一份 demo」，不是要各自測資源

如果你們有場合是想要一次讓大家在自己的手機/筆電上，看同一份「已經錄好的
結果」（不是各自即時錄自己電腦），可以把 Flask 服務跑在你的電腦上，改成
區網分享：

```bash
python app.py
```
把 `app.py` 最後的 `app.run(host="0.0.0.0", ...)` 保持不變（本來就是這樣設定
的），然後找到你電腦在區網內的 IP（Windows 用 `ipconfig`、Mac 用
`ifconfig` 看 `192.168.x.x` 那組），组員只要跟你在同一個 Wi-Fi/區網下，
瀏覽器打 `http://你的IP:5000` 就能連上，不用自己裝任何東西。但這種情況下
「即時錄製系統資源」錄到的一樣是**你的電腦**，不是組員的，僅適合展示用途。



## 手動安裝（進階 / 開發用）

上面的腳本背後其實就是做這件事，如果你想自己手動控制每一步：

```bash
cd platform
python3 -m venv venv
venv/bin/python scripts/install_torch.py             # 只有 Windows 需要：依有沒有 NVIDIA 顯示卡裝 CUDA／CPU 版 torch
                                                     # （Windows: venv\Scripts\python.exe scripts\install_torch.py）
venv/bin/python -m pip install -r requirements.txt   # Windows: venv\Scripts\python.exe -m pip install -r requirements.txt
cp .env.example .env
```

> 不用 `activate`：venv 如果是在別的路徑建立、後來才搬過來，`activate` 裡記的還是舊路徑，
> 會跑到別的環境。直接呼叫這個資料夾裡的 `venv` 的 python 最穩。

編輯 `.env`：

- `HF_TOKEN`：如果要啟用模組 1 的第三階段（LLM 語意校正），需要一個有同意
  `meta-llama/Llama-3.2-1B-Instruct` 使用條款的 Hugging Face token。**沒有
  設定的話系統會自動跳過這一步，仍可正常顯示 CNN + 模糊比對的結果，只是少了
  最後一層修正。**
- 硬體建議：有 NVIDIA GPU（4-6GB VRAM 以上）才會啟用 LLM 那一步；沒有 NVIDIA GPU 也能辨識
  （CNN ＋ 模糊修正），只是少了最後一層語意還原，詳見下一節。

### CPU 版／GPU 版 torch（語言模型語意還原需要 CUDA）

- 語言模型語意還原（Llama，模組一第三階段）**需要 NVIDIA 顯示卡（CUDA）**。以下任一情況，系統會
  自動停用這一步、不讓辨識失敗：沒有 CUDA（沒有 NVIDIA 顯示卡，或裝到 CPU 版 torch）、沒有設定
  `HF_TOKEN`、Llama 載入失敗（例如 VRAM 不夠）。模組一的 CNN 與模組二的模糊修正照常運作，偵測頁
  會寫「語言模型語意還原未啟用（原因）」，伺服器終端機也會印出原因。
- `setup_windows.bat` 會自動判斷：有 `nvidia-smi` → 依驅動支援的 CUDA 版本，從
  `download.pytorch.org` 對應的 index（`cu128`、`cu126`、`cu124`、`cu121`）安裝 CUDA 版 torch；
  沒有 → 安裝 CPU 版。驅動需要支援 CUDA 12.1 以上，裝不起來會自動退回 CPU 版。
- 檢查目前 venv 裝的是哪一版（用 venv 的 python 跑）：

  ```bat
  venv\Scripts\python.exe -c "import torch; print(torch.cuda.is_available())"
  ```

  印出 `True` 是 CUDA 版而且顯示卡可用；`False` 是 CPU 版（或驅動有問題）。啟動 `app.py` 時，
  終端機也會印出 torch 版本與 CUDA 是否可用。
- 原本裝的是 CPU 版、想換成 CUDA 版：重新執行 `setup_windows.bat`。想自己指定 index，先設
  `set SCA_TORCH_INDEX=cu126` 再執行。

## 啟動

```bash
venv/bin/python app.py              # Windows: venv\Scripts\python.exe app.py
```

打開瀏覽器到 `http://localhost:5000`，會直接進到平台，頁首有五個分頁
（用網址 hash 切換，`http://localhost:5000/#detect` 這種網址可以直接開到指定分頁）：

- **首頁**：「防禦前後，實測對照」表、真實新聞與論文的「發牌」展示（16 張，依年份由新到舊；一開始只有牌堆，
  按「發牌」一次發 8 張，可再發、收牌、篩選新聞／論文；點一下翻到背面看說明與原文連結；
  每張有專屬插畫，放在 `static/img/news/<id>.webp`；有合成的發牌音效，可關閉）、商業方案入口與「關於我們」（開場白與製作動機）。
- **偵探遊戲**：像素風小遊戲《午夜訊號咖啡》（建議開聲音）。先在遊戲內的電腦做一件日常操作，看到
  明確標示為「劇情模擬」的警告，再進咖啡廳找出七個洩漏點、完成四把鑰匙。遊戲在 iframe 裡執行，
  不呼叫後端 API，聲音與辨識結果都是示範，不是實測。目前只有中文，英文模式會顯示提示。
  沒有 Node 也能玩（建置好的檔案在 `static/games/piko-cafe/`）；要改遊戲請看 `games/piko-cafe/README.md`。
- **偵測**：把音訊或資料交給皮可，兩個模組合在同一頁，皮可會依檔案類型自動選模組，也可以
  一次丟多個檔案；這次偵測的結果（模組一、模組二）和風險總覽都在偵測頁，結果區上方可下載「偵測報告 PDF」，按「去開啟防禦」到防禦頁。
  **結果只留在這一頁的記憶體**，重新整理就清空，不寫任何瀏覽器儲存，也不會帶到防禦頁。
  **沒有正確答案時畫面上不會出現任何百分比**（見下面的風險等級說明）。
  - **鍵盤聲學辨識**：上傳 `.wav`，可選填手動按鍵時間點（或直接上傳 `seconds_elapsed,key`
    格式的按鍵事件 CSV，會自動偵測並優先使用），否則用能量偵測自動切割。有按鍵事件時才有
    正確答案（ground truth），辨識結果才會算出這次的字元正確率；只上傳音訊時只能顯示還原出
    的句子。
  - **資源側通道網站辨識**：上傳含指定欄位的 CSV（至少 60 列），可以直接用
    `models/website/test_*.csv` 測試。網站辨識沒有正確答案，只顯示模型的判斷與「模型信心
    （不是正確率）」；辨識後（一鍵錄製結束後、或上傳 CSV 時選填）可以選「你剛剛主要在用哪類
    網站」（聊天／搜尋／影音／遊戲），選了才會顯示猜中／猜錯與實際類別的信心。
  - **一鍵錄製**：點「開始一鍵錄製」，在**執行這個 Flask 伺服器的機器上**同時錄音訊與系統
    資源（1–15 分鐘，開始前會先出現使用須知確認視窗）。音訊的錄法跟你的
    `recorder_simple.py` 一樣，用 `sounddevice` 錄音 + `pynput` 全域按鍵監聽，不是瀏覽器的
    `getUserMedia`；因為有真正按了什麼鍵當 ground truth，辨識結果會直接算出這次的正確率。
    辨識完可以下載這次的錄音音檔、按鍵事件 CSV（含每個按鍵的預測結果、信心分數、跟實際
    按的鍵是否一致），以及這次錄到的資源監控 CSV。
  - **錄音不留在伺服器**（#54）：錄音、按鍵事件與資源紀錄**只暫存在執行網站那台電腦的記憶體**，
    不寫硬碟；**辨識完 10 分鐘內自動刪除**，也可以按結果區的「刪除這次錄音」立即刪除
    （下載連結會收起來並顯示「已從伺服器刪除」）。同一頁開始新的一鍵錄製時舊的立即刪除、
    重新整理或關掉網頁時也會請伺服器刪除、關閉伺服器時全部清除。過期後再下載會看到
    「錄音已自動刪除」的說明（HTTP 410），不是 404 頁面。保留時間預設 600 秒，可用環境變數
    `SCA_RECORDING_TTL_SEC` 調整（測試用）。上傳的檔案也只在記憶體解碼；只有需要 ffmpeg 解碼的
    壓縮格式（.webm、.mp3 等）才會用暫存檔，處理完一定刪除。
  - **手機寬度**：版面是單欄；一鍵錄製要在電腦上使用（手機上會顯示提示），上傳照常。
  - **風險等級**（規則在 `static/js/risk.js`）：只有「有正確答案」（一鍵錄製、或上傳音訊並附
    按鍵事件 CSV，且按鍵 ≥ 10 下）才算字元正確率，並依示範門檻分級：≥ 80% 高、50–80% 中、
    < 50% 低。沒有正確答案、或按鍵太少時，等級是「無法評估」（不是低風險）。網站辨識不單獨
    分級。
- **防禦**（舊網址 `#report` 會導到這裡；這一頁**獨立檢測**，不需要先偵測，也不讀偵測頁的結果）：
  - 防禦 A（打字聲遮蔽，1007 個誘餌音）與防禦 B（資源掩護雜訊）
    都能一鍵啟用，**作用在執行這個 Flask 伺服器的那台電腦上**（本機執行時就是你自己的
    電腦）；啟用 A 記得開喇叭。開關依後端真實狀態顯示，B 執行時顯示這台電腦的真實 CPU／記憶體
    讀數；波形動畫只是示意。每張卡片的「說明原理」會讓皮可解釋。
  - 網頁版沒有音量與雜訊強度的控制項：啟動 A 時不送 `volume`（後端沿用記住的值，重開後為預設
    1.2 倍），啟動 B 時不送 `intensity`（預設 medium）。**調整功能只在 SCA-Defense 桌面版提供**；
    後端 API 仍保留這兩個參數（`POST /api/defense/A/toggle` 帶 `volume`，只送 `volume` 就只調
    音量、不改啟停；`POST /api/defense/B/toggle` 帶 `intensity`；`GET /api/defense/status` 會回報
    目前值），給桌面版使用。
  - 長按一個鍵時誘餌聲只會觸發一次，放開再按才再觸發（Windows 的按鍵自動重複不會讓聲音連續
    播放）；程式只在記憶體裡比對「是不是同一顆鍵」，不記錄、不寫檔、不印出按了什麼。
  - 「在目前的防禦設定下檢測」：用這一頁自己的錄製長度（1–15 分鐘，最少 1 分鐘）一鍵錄製，
    結果只顯示**這一次檢測**的模組一、模組二與風險總覽，並標示檢測當時開了哪些防禦（例如
    「防禦 A 開・防禦 B 關」）；檢測後又改了開關會提示「設定已和這次檢測不同」。**不做任何前後
    比較**，結果只留在這一頁的記憶體（重新整理就清空）。手機寬度不能一鍵錄製。
  - 「下載防禦檢測報告 PDF」只輸出這一頁這次的結果，並寫出當時開啟的防禦。
  - **報告 PDF**（`POST /api/report/pdf`）：請求帶 `kind`（`detect`＝旁通道偵測報告、`defense`＝防禦檢測報告）、
    `defense`（`{A, B}`，防禦報告必填）、`actual_site`（選填，只收 Chat／Search／Video／Game）與這一次的
    `keystroke`、`website`；檔名 `sca_detect_report.pdf`、`sca_defense_report.pdf`。伺服器只在記憶體產生並回傳，
    不存檔，錯誤 log 只記例外類別與出錯的「檔名:行號」，不記請求內容；放進報告的文字都做了 XML 跳脫。
  - 防禦 C 是完整的系統級防禦，只有桌面 App 版才有；頁面下方「讓防禦常駐」的「下載
    SCA-Defense」按鈕會下載放在 `downloads/` 資料夾的安裝檔；沒放安裝檔時按鈕會換成說明
    （`/api/defense/app-info` 可以查有沒有安裝檔，`/download/defense` 沒檔案時仍回 404）。
- **商業方案**：硬體廠商、個人使用者與企業的方案、流程和示範預約表單。企業區提供 IT 常見問題與管理後台構想。
  「看管理後台」按鈕才展開管理後台構想，畫面的數字是虛構的，標了「示範資料」；預約表單不會把資料送到任何地方。

右下角的**皮可**小助手在每一頁都有（偵探遊戲頁除外，遊戲裡自己有皮可）：聊天用 Google
Gemini，需要在 `.env` 設定 `GEMINI_API_KEY`（範本見 `.env.example`）；「常見問題」按鈕的
預寫答案放在 `pico_faq.json`，改完不用重啟伺服器，也不會用到 Gemini 額度。
想確認金鑰能不能用：`python scripts/check_gemini_key.py`（會連到 Google、用掉一次額度，不會印出金鑰；它不是自動測試，不在 `tests/` 裡）。

**中英切換**：頁首右上角的「EN／中文」按鈕；網址加 `?lang=en` 直接開英文版，選擇會記在瀏覽器（`localStorage` 的 `sca-lang`），重新整理與換頁都保留。英文版是用字典即時換掉畫面上的字（`static/js/i18n.js` 引擎、`static/js/i18n-dict.js` 字典），數字與「示範」「專題實測」等標籤不會被改動。皮可常見問題 6 題的英文用 `pico_faq.json` 的 id 對照；Gemini 的回答、使用者自己輸入的字維持原文，PDF 報告內容也維持中文。**新增畫面文字時，要在 `i18n-dict.js` 補上英文**，再切到英文版逐頁檢查有沒有殘留中文。

**網站導覽**：只在「首頁」（沒有 hash 或 `#home`）自動播放，而且**每次打開網站**（新分頁、重開瀏覽器）播一次；同一個分頁重新整理或換頁不會重播，從 `/#defense` 這類連結進來不播。導覽中鎖住捲動，選單步驟會直接跳到該頁（手機也走偵測、防禦頁）。頁首的「網站導覽」鈕、皮可常見問題的第一顆「網站導覽」都能重看；網址加 `?tour` 每次都播。「看過了」只記在瀏覽器的 `sessionStorage`（`sca-tour-done`，關掉分頁就清掉）。導覽文字的英文也在 `i18n-dict.js`。

因為音訊跟系統資源現在都是在伺服器端錄製，「開始一鍵錄製」不會跳瀏覽器的麥克風權限
視窗，但第一次執行可能需要允許終端機/Python 存取麥克風（Mac 要在「系統設定 >
隱私權與安全性 > 麥克風」允許；Windows 通常第一次會自動跳出系統的麥克風權限提示）。
麥克風錄音需要系統有裝 PortAudio（`sounddevice` 的相依套件）：Windows/Mac 的
`sounddevice` wheel 已經內建，不用另外裝；Linux 系統套件管理員可能要另外
`apt install libportaudio2`。

**⚠️ 按鍵監聽是系統全域的，請注意隱私**：一鍵錄製期間會用 `pynput` 開一個全域鍵盤
監聽，記錄的是「這台機器上所有的按鍵」，不是只有瀏覽器分頁裡打的字——跟你在終端機
執行 `recorder_simple.py` 時的行為完全一樣。**錄音期間請不要在其他視窗打密碼等敏感
內容**。Mac 上 `pynput` 要監聽全域按鍵，可能需要額外允許「系統設定 > 隱私權與安全性
> 輔助使用」給執行的終端機/Python，否則錄音會成功但按鍵記錄不到（`key_events` 是空的，
辨識結果就不會有正確率）。

### 關於「即時錄製系統資源」的重要限制

這個功能是在**伺服器端**（也就是跑 `python app.py` 的那台機器）取樣，不是在
瀏覽器裡取樣 —— 瀏覽器的 JavaScript 本來就沒有讀取 CPU/GPU 使用率的權限，
所以沒辦法做成純前端功能。這代表：

- 如果你在自己電腦上跑 `python app.py`，然後用同一台電腦的瀏覽器打開
  `localhost:5000`，「開始錄製」錄到的就是這台電腦當下的資源使用狀況，符合預期。
- 如果之後把這個 Flask 服務部署到別的伺服器上，「開始錄製」錄到的會是
  **那台伺服器**的資源狀況，不是使用者自己電腦的狀況。

### 取樣資料來源：LibreHardwareMonitor 網頁伺服器（優先）→ HardwareAgent → psutil 近似值

`recorder.py` 會依序嘗試三種資料來源：

**1. LibreHardwareMonitor 網頁伺服器（`models/website/lhm_recorder.py`，優先，跟訓練資料完全一致）**

原始訓練資料就是用 `record_fixed.py` 直接連 **LibreHardwareMonitor 桌面版程式**
內建的「Remote Web Server」錄的：連到 `http://localhost:8085/data.json`，
用感測器的 `SensorId` 路徑比對，解析數值字串裡的數字——**沒有做任何額外的
單位換算**，抓到什麼數字就是什麼數字。`lhm_recorder.py` 完全比照這個方式，
是跟訓練資料最一致的取值來源，**建議優先設定這個**。

啟動方式：
1. 安裝並開啟 [LibreHardwareMonitor](https://github.com/LibreHardwareMonitor/LibreHardwareMonitor) 桌面版
2. 選單 `Options > Remote Web Server > Run`，把內建網頁伺服器打開（預設 port 8085）
3. 瀏覽器打開 `http://localhost:8085/data.json` 應該要看到一大包 JSON，代表成功

⚠️ **`SENSOR_PATH_MAP` 裡的 `SensorId` 路徑是跟著硬體走的**：CPU 型號、GPU 型號、
網卡的 Windows 裝置 GUID 都直接寫在路徑字串裡（例如 `/nic/{裝置GUID}/throughput/8`）。
換一台電腦、換一張網卡，這份對照表大概率要重新對應，對不到就會補 0。找法：
瀏覽器打開 `http://localhost:8085/data.json`，展開樹狀節點找到你要的感測器
（CPU Total、Upload Speed 等），把它的 `"SensorId"` 欄位複製過去
`models/website/lhm_recorder.py` 裡的 `SENSOR_PATH_MAP`。

Port 不是 8085 的話，在 `.env` 裡設定 `LHM_URL=http://localhost:你的port/data.json`。

**2. HardwareAgent（`hardware_agent/`，備援）**

如果沒開 LibreHardwareMonitor 的網頁伺服器，會退回嘗試這個：用 C# +
`LibreHardwareMonitorLib` 包成的小型 HTTP 服務，一樣是讀真實硬體感測器數值。
**注意**：這是另一套獨立實作（直接呼叫函式庫，不是連 LHM 桌面程式本身），
取值方式不保證跟第 1 項完全一致，只在第 1 項不可用時當備援用。

啟動方式（需要先安裝 [.NET 8 SDK](https://dotnet.microsoft.com/download)）：

```powershell
cd hardware_agent
dotnet run
```

看到 `[HardwareAgent] 監聽中：http://localhost:8585/sample` 就代表啟動成功。

`hardware_agent/vendor/LibreHardwareMonitorLib/` 裡放的就是 LibreHardwareMonitor
0.9.6 的原始碼（MPL-2.0 授權，附完整 LICENSE），`HardwareAgent.csproj` 直接
用 `ProjectReference` 參照這個資料夾，跟它一起編譯，**不是**去 NuGet 抓一個
版本號用猜的套件。

⚠️ 這不代表完全不用連網路：`LibreHardwareMonitorLib` 自己還是有幾個
NuGet 相依套件（`HidSharp`、`System.Management`、`DiskInfoToolkit` 等），
第一次 `dotnet run` 一樣需要能連到 NuGet 才能把這些子相依套件還原下來，
之後就會被快取，離線也能用。

⚠️ **Windows 上請用「以系統管理員身分執行」的終端機來跑**，否則大部分感測器
（尤其是 CPU Package 功耗）讀不到，回傳的值會是 0。

`hardware_agent/` 是完全獨立的 .NET 專案，跟 Python 的 Flask 服務是分開執行的
兩支程式：先啟動 HardwareAgent，再啟動 `python app.py`（順序不影響，
Flask 那邊會自動偵測 agent 有沒有在跑）。如果你想改用別的埠號：

```powershell
dotnet run -- 9000
```

然後在 `.env` 裡把 `HARDWARE_AGENT_URL` 改成 `http://127.0.0.1:9000`。

**3. psutil / pynvml 近似值（最後手段的 fallback，不需要額外安裝任何東西）**

前兩個都沒有的話，`python app.py` 才會退回這個方式自己算：

- GPU 數據只支援 NVIDIA（透過 `pynvml`）。沒有 NVIDIA GPU 或沒裝 `nvidia-ml-py`
  的話，GPU 欄位會補 0，可能影響辨識準確率。
- `CPU Package` 沒有 vendor-specific 感測器可讀，這裡直接用整體 CPU 使用率
  代替，跟訓練資料的實際功耗數值不是同一種東西。
- `Upload Speed`/`Download Speed` 是用 `psutil` 的位元組計數器自己算出來的
  （MB/s），跟第 1、2 項「直接讀硬體感測器原始數值」的邏輯完全不同，
  數值量級對不上訓練資料是正常的，不是 bug——**這只是最後沒辦法的近似值**，
  如果辨識結果跟預期有落差，優先確認第 1 項（LibreHardwareMonitor 網頁伺服器）
  有沒有正確設定並跑起來，比較容易解決問題。
- 可以先用 `models/website/test_*.csv` 驗證模型本身沒問題。

一鍵錄製回傳的 `data_source` 欄位（`lhm` / `agent` / `psutil`）可以用來確認
目前實際用的是哪一種資料來源。

模型是延遲載入的（lazy-load）：第一次呼叫某個模組的 API 時才會真的把權重載進
記憶體，之後的請求會重複使用已載入的模型，不用每次都重新載入。

## 跑測試

自動化測試在 `tests/`（Playwright 走瀏覽器，加上後端與 Node 的單元測試）。**不需要 GPU、模型、`.env`、網路**：測試自己在 `127.0.0.1` 的空閒埠啟動伺服器（不會佔用 5000，也不影響你正在跑的網站），API 回應用固定的假資料，瀏覽器封鎖所有外部網路。

**安裝（每台電腦一次）**

先照上面「手動安裝」把專案本身裝好（要有 `venv` 和 `requirements.txt` 的套件），再多裝測試用的兩個套件：

```bat
venv\Scripts\python.exe -m pip install -r tests\requirements.txt
```

（Mac／Linux：`venv/bin/python -m pip install -r tests/requirements.txt`）

瀏覽器：電腦上有 Google Chrome 就不用另外裝；沒有的話執行一次 `venv\Scripts\python.exe -m playwright install chromium`。後端測試要用到 `pynput` 與 `torch`（`requirements.txt` 已有）；沒有 Node.js 時 `test_engine.js`、`test_risk.js` 會明確標示「略過」。

**跑**

```bat
venv\Scripts\python.exe tests\run.py                  REM 跑全部（同時 2 個）
venv\Scripts\python.exe tests\run.py about deck       REM 只跑檔名含 about 或 deck 的（test_about.py、test_news_deck.py）
venv\Scripts\python.exe tests\test_about.py           REM 直接跑單一檔案
venv\Scripts\python.exe tests\run.py -j 4             REM 同時跑 4 個（電腦夠力的話更快）
venv\Scripts\python.exe tests\run.py --list           REM 列出所有測試
venv\Scripts\python.exe tests\run.py --repeat 5 i18n  REM 同一支連跑 5 次（查偶發問題）
venv\Scripts\python.exe tests\run.py --shots          REM 順便把截圖存到 tests\_out\（預設不存；已在 .gitignore）
```

跑完會印每個檔案的結果與最後的統計；有失敗時結束代碼是 1。瀏覽器分頁崩潰時會自動重試一次，並在統計裡標明「重試過」（請寫進 PR，偶發崩潰要追查）。

**全部跑完要多久**：在作者的電腦（Windows 11）上，預設的 `-j 2` 約 10 分鐘（578 秒，32 個檔案、1316 項檢查），`-j 4` 約 6 分鐘（346 秒）；最慢的是 `test_i18n.py`（約 3.5 分鐘）、`test_tour.py`、`test_news_scroll.py`（各約 2 分鐘）、`test_news_deck.py`（約 1.7 分鐘），其餘大多在一分鐘內。同時跑得越多，每個檔案越慢，電腦較舊的話用 `-j 1`。

**預設不跑的測試**

`test_setup_windows.py` 會用 cmd 實際執行一份 `setup_windows.bat` 的副本（pip 與 torch 安裝換成 echo、在暫存資料夾，不會真的安裝東西），只能在 Windows 跑，所以要加 `--include-setup` 才會執行（cmd 讀含中文的批次檔偶爾會自己出錯，這支最多重試 3 次，印出是第幾次乾淨）：`venv\Scripts\python.exe tests\run.py --include-setup`。

**關於防禦 A 的兩支測試（`test_backend_keystroke_held.py`、`test_backend_keystroke_volume.py`）**

它們測的是**網頁後端版**的防禦 A（`defenses/keystroke_runtime.py`，也就是執行 Flask 網站的那台電腦上由網頁開關啟動的誘餌音）。**桌面版安裝檔（`defense_acoustic.py`）不在這個 repo**，它的長按問題這兩支測試沒有涵蓋，也不代表桌面版已經修好。

**字型**

網站原本從 Google 載入 Noto Sans TC；測試封鎖網路，只會用電腦裡的字型量版面。沒裝 Noto Sans TC（或 Noto Sans CJK）的電腦會看到一行提醒，卡片文字有沒有被截斷這類版面檢查的結果可能和實際網站不同。

改了畫面或行為，記得同步更新 `tests/`，開 PR 前跑全部並把結果寫在 PR 裡（規則見 `CLAUDE.md`、`docs/WORKFLOW.md`）。每支測試在測什麼見 [`tests/README.md`](../tests/README.md)。

## API

| Method | Path | 說明 |
|---|---|---|
| POST | `/api/keystroke/predict` | `file`（wav）+ 選填 `events`（JSON 字串） |
| GET | `/api/keystroke/health` | 模組 1 載入狀態 |
| POST | `/api/keystroke/record/start` | 開始一鍵錄製麥克風＋全域按鍵擷取（跟 recorder_simple.py 同一套）；選填 `source`（`detect`／`defense`），同一來源的舊錄音會立即刪除 |
| GET | `/api/keystroke/record/status/<job_id>` | 查詢錄製狀態、已錄秒數 |
| POST | `/api/keystroke/record/stop/<job_id>` | 停止錄製 |
| POST | `/api/keystroke/record/predict/<job_id>` | 用錄到的音訊辨識 |
| GET | `/api/keystroke/record/download/<job_id>` | 下載這次錄到的音檔（.wav）；已刪除或過期回 410 |
| POST | `/api/website/predict` | `file`（csv） |
| GET | `/api/website/health` | 模組 2 載入狀態 |
| POST | `/api/website/record/start` | 開始一鍵錄製系統資源，`minutes`；選填 `source` 同上 |
| GET | `/api/website/record/status/<job_id>` | 查詢錄製進度 |
| POST | `/api/website/record/stop/<job_id>` | 提早停止錄製 |
| POST | `/api/website/record/predict/<job_id>` | 用錄到的資料辨識 |
| GET | `/api/website/record/download/<job_id>` | 下載這次錄到的資源監控 CSV；已刪除或過期回 410 |
| POST | `/api/record/delete` | `ks_job_id`、`wb_job_id`（都選填）：立即刪除這次錄音與資源紀錄（錄製中會先停麥克風與監聽）；可重複呼叫 |

---

## ⚠️ 重要：關於你原本 zip 裡的 `token.txt`

`2026717.zip` 裡有一個 `token.txt`，裡面是**明文的 Hugging Face token 和 Groq
API key**。這兩把金鑰已經隨著檔案分享出去了，等於已經外洩，**建議你現在就去
Hugging Face 和 Groq 的後台把這兩把 key 刪掉／重新產生**，不要繼續使用同一把。
之後這類金鑰請一律放在 `.env`（已加進 `.gitignore`，不會被提交或分享），程式
用 `os.environ.get("HF_TOKEN")` 讀取，就像這個專案裡示範的做法。這個新專案裡
沒有放任何金鑰，也沒有複製 `token.txt` 進來。

## 使用倫理提醒

你自己的手冊裡也提到這是側通道攻擊研究系統。這個平台只適合用在：
研究、教學展示、或你自己／已取得同意的裝置與測試資料上。不要用來在未取得
同意的情況下監控他人打字內容或網路使用行為。
