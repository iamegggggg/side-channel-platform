# SCA Monitor 隔牆有耳

**旁通道攻擊風險防護平台**：讓一般人在自己的電腦上，親眼看到「打字聲」和「系統資源」會洩漏多少資訊，再親手把洩漏降下來。

*A hands-on side-channel security platform: record your own typing sound and system usage, see what an attacker could recover, then switch on defenses and measure the difference.*

![平台首頁](docs/readme/home.jpg)

---

## 為什麼做這個

旁通道攻擊（Side-Channel Attack）不直接入侵系統，而是從聲音、耗電、執行時間、系統資源這些「副作用」推回機密資訊。它不留下痕跡，防毒軟體也察覺不到。深度學習和大型語言模型讓這類攻擊的門檻越來越低，但相關研究大多停在論文裡，一般人很難想像它實際發生的樣子。

SCA Monitor 想讓旁通道攻擊 **看得見、測得出、防得住**。

## 功能

| 頁面 | 內容 |
|---|---|
| **首頁** | 16 則旁通道攻擊的真實新聞與論文，用「發牌」方式翻看；防禦前後的實測對照 |
| **偵探遊戲** | 像素風小遊戲《午夜訊號咖啡》，在咖啡廳場景找出七個資訊洩漏點 |
| **偵測** | 一鍵同時錄下打字聲與系統資源（或上傳檔案），兩個辨識模型還原打字內容、判斷正在用哪類網站，並給出風險等級 |
| **防禦** | 一鍵開關防禦 A（打字聲遮蔽）、防禦 B（資源掩護雜訊），在目前的防禦設定下重新檢測；可下載檢測報告 PDF |
| **商業方案** | 個人、企業、硬體廠商三種方案構想與企業管理後台構想畫面 |

另外還有：AI 助手「皮可」（Google Gemini）、7 步驟網站導覽、中英切換、手機版版面。

## 怎麼運作

**模組一・鍵盤聲學辨識**：打字聲 `.wav` → CNN（CoAtNetLite）逐鍵辨識 → 模糊字典修正（rapidfuzz）→ Llama 3.2 Instruct（QLoRA 微調）依上下文還原整句。例如 CNN 聽出 `pusswird`，最後還原成 `password`。

**模組二・網站指紋辨識**：每秒讀取 8 項系統資源（CPU、GPU、記憶體、網路上下傳速度），切成 60 秒的視窗，從時序、頻域、統計三種特徵判斷正在用的網站類別：搜尋、影音、聊天、遊戲。

**防禦 A・打字聲遮蔽**：每按一個鍵，喇叭就從 1,007 個真實錄製的按鍵聲中隨機挑一個播放，讓攻擊者錄到的聲音真假混雜。只把「有按鍵」當觸發，不記錄按了哪個鍵。

**防禦 B・資源掩護雜訊**：在背景製造間隔隨機、強度可調的假負載，蓋掉不同網站的資源使用特徵。

![前端架構](docs/readme/arch.jpg)

## 實測結果

以下是專題實測數字（同一台裝置、單一打字者、安靜環境下錄製的資料）：

| 項目 | 結果 |
|---|---|
| 鍵盤：字元正確率（CNN → 模糊修正 → 語言模型） | 88.41% → 89.53% → **92.46%** |
| 鍵盤：單字正確率 | 54.31% → **87.22%** |
| 鍵盤：整句完全正確 | 2.5% → **57.5%** |
| 網站辨識：準確率（Macro-F1） | **97.93%**（0.98） |
| 網站辨識：換到沒看過的電腦 | 93.28% |
| 鍵盤：改用手機錄音 | 12%–20% |

開啟防禦後：

| 防禦 | 指標 | 防禦前 | 防禦後 |
|---|---|---|---|
| 防禦 A | 字元正確率 | 92.46% | **64.60%** |
| 防禦 A | BLEU（0–100 分） | 75.27 | **39.53** |
| 防禦 B | 網站辨識準確率（Macro-F1） | 97.93%（0.98） | **44.23%**（0.34） |

## 畫面

| 偵測結果 | 開啟防禦後重新檢測 |
|---|---|
| ![偵測結果](docs/readme/detect.jpg) | ![防禦檢測](docs/readme/defense.jpg) |

| 偵探遊戲《午夜訊號咖啡》 |
|---|
| ![偵探遊戲](docs/readme/game.jpg) |

> 截圖中的辨識數值是示範資料，不是實測結果。

## 快速開始（Windows 10／11）

需要 Python 3.10 以上。

1. 下載專案：`git clone https://github.com/iamegggggg/side-channel-platform.git`
2. 雙擊 `setup_windows.bat`：建立虛擬環境並安裝套件，會依有沒有 NVIDIA 顯示卡自動選 GPU 或 CPU 版 PyTorch（只需要跑一次）。
3. 把 `.env.example` 複製成 `.env`，填入自己的金鑰（選填）：
   - `HF_TOKEN`：Hugging Face token，並到 Meta Llama 3.2 的頁面同意使用條款。沒填的話會跳過語言模型那一步，前兩階段照常。
   - `GEMINI_API_KEY`：皮可的自由提問。沒填的話只能用常見問題。
4. 雙擊 `start_windows.bat`，瀏覽器會開啟 `http://localhost:5000`。

語言模型需要 NVIDIA 顯示卡；沒有的話平台會自動停用這一步，並在畫面上說明原因。要即時錄製系統資源，需另外開啟 [LibreHardwareMonitor](https://github.com/LibreHardwareMonitor/LibreHardwareMonitor) 的 Remote Web Server。

完整的安裝、資料來源設定、API 與開發說明在 **[docs/DEVELOPMENT.md](docs/DEVELOPMENT.md)**。

## 技術

| 層級 | 使用技術 |
|---|---|
| 前端 | 原生 HTML／CSS／JavaScript（單頁式、hash 路由，不需建置） |
| 後端 | Python、Flask |
| AI 模型 | PyTorch（CNN、Llama 3.2 + QLoRA）、TensorFlow／Keras（網站辨識） |
| 錄製 | sounddevice、pynput、LibreHardwareMonitor、psutil |
| AI 助手 | Google Gemini API |
| 測試 | Playwright 瀏覽器自動化、Python 與 Node.js 單元測試（`python tests/run.py`，不需要 GPU、模型或網路） |

## 隱私設計

- 錄音前要先閱讀並同意使用須知。
- 錄音、按鍵與資源紀錄只放在伺服器記憶體，不寫硬碟；辨識完 10 分鐘自動刪除，也可以隨時按「刪除這次錄音」。
- 偵測與防禦結果只留在網頁記憶體，重新整理就清空。
- 沒有正確答案時不顯示正確率；網站辨識的百分比一律標示為「模型信心（不是正確率）」。

## 限制

- 訓練資料來自單一打字者與安靜環境，多打字者、嘈雜環境與不同麥克風的表現仍有限（手機錄音只有 12%–20%）。
- 即時錄製讀的是「執行伺服器的那台電腦」，所以要在自己的電腦上執行，無法架成公開網站給別人用。
- 一鍵錄製期間會監聽整台電腦的按鍵，錄製時不要在其他視窗輸入密碼。
- 伺服器預設對區域網路開放（`0.0.0.0`），請只在信任的網路中使用。

## 使用倫理

本專案是旁通道攻擊的研究與教育平台，只能用在研究、教學展示，或你自己、已取得同意的裝置與資料上。請勿在未經同意的情況下監控他人的打字內容或網路使用行為。

## 作者

**曾允忱**：平台系統整合與前後端開發、偵探遊戲《午夜訊號咖啡》、SCA-Defense 桌面版、跨裝置測試資料錄製、開發流程與測試。

本專案為大學專題團隊作品。辨識模型的訓練、防禦演算法設計與主要訓練資料集由其他組員完成。

## 第三方元件

- [LibreHardwareMonitor](https://github.com/LibreHardwareMonitor/LibreHardwareMonitor)（MPL-2.0，原始碼與授權在 `hardware_agent/vendor/`）
- [Meta Llama 3.2](https://huggingface.co/meta-llama)（依 Llama 3.2 Community License 使用）
- Google Gemini API
