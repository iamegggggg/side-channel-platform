# 午夜訊號咖啡（偵探遊戲）

SCA Monitor 網站「偵探遊戲」頁裡的像素風旁通道資安遊戲。玩家先在遊戲內的像素電腦做一件日常操作，看到**遊戲模擬**的「輸入被重現」警告，再進咖啡廳找出可能洩漏資訊的七個地方，完成四把鑰匙的挑戰。

- 純 HTML／CSS／JavaScript，沒有後端、沒有外部服務、沒有框架。執行時不需要 Node。
- 遊戲裡的聲音與辨識結果都是**程式合成的示範**，不是專題的實測結果；玩家輸入的文字只留在頁面記憶體，不存檔、不送出。
- 網站用 iframe 載入建置好的遊戲（`static/games/piko-cafe/`），所以遊戲的像素樣式不會影響主站，主站也不會影響遊戲。

## 沒有 Node 的組員

直接照專案根目錄 `README.md` 啟動 Flask，打開網站的「偵探遊戲」分頁就能玩。建置好的檔案已經在 `static/games/piko-cafe/`（`index.html`、`night.png`、`lab.png`），是提交在 repo 裡的。

## 修改遊戲：建置與測試

需要 Node.js（`package.json` 的 `engines`：22.22.2+／24.15.0+／26+；交接時用 Node 26 驗證）。

```sh
cd games/piko-cafe
npm install        # 只裝測試用的 jsdom
npm run build      # 把來源檔組成 static/games/piko-cafe/index.html
npm test           # 先建置，再跑三個測試
npm run serve      # 單獨預覽遊戲：http://127.0.0.1:4173
```

**改了來源檔就要重新 `npm run build`，並把 `static/games/piko-cafe/` 的變更一起提交。** 不要直接改 `static/games/piko-cafe/index.html`，下次建置會被覆蓋。

| 路徑 | 說明 |
|---|---|
| `original-game.js`、`original-game.css` | 最初的七個線索、主線三關、音效、訊號、結局 |
| `theme.css`、`creative.js/.css`、`human.js/.css` | 咖啡廳視覺、雨夜／像素畫布／委託／筆記、六個情境與存檔續玩 |
| `detective.js/.css` | **最新設計**：電腦序章、事件警告、精簡情境圖；函式會覆寫前面的檔案，要以它為準 |
| `light-theme.css` | 淺色主題的補充樣式（#50）：和主站一致的淺粉紅背景、頁首、按鈕、遮罩；建置時接在所有樣式的**最後面** |
| `build.cjs` | 讀入上面的來源檔，調整文字與熱區，輸出到 `static/games/piko-cafe/` |
| `verify.cjs`、`verify-human.cjs`、`verify-prologue.cjs` | 三個 jsdom 測試：全流程、六個情境與存檔、序章三種操作與警告 |
| `tools/` | 測試入口、本機預覽伺服器，和 `recolor_light.py`（#50 把深色配色轉成淺色用的一次性工具，已套用，不要對已轉換的 CSS 再跑） |
| `docs/`、`content/`、`assets/` | 需求、流程文案、美術規格、架構說明、素材來源與色票（參考資料，建置不讀取） |
| `../../static/games/piko-cafe/` | 建置產物與兩張場景圖（`night.png`、`lab.png`，建置時直接讀取，也是素材原檔） |

`build.cjs` 用字串定位點把各來源檔接進遊戲：讀檔時一律先把 CRLF 轉成 LF；任何一個定位點找不到（或接完少了 `sideCases`、`showIncident`、`__PIKO_TEST_API__` 等標記）都會直接報錯、不產出檔案，不會再靜靜產出缺功能的壞檔。`.gitattributes` 也把本資料夾與 `static/games/piko-cafe/` 的文字檔固定成 LF。改 `build.cjs` 加定位點時請用 `rep(game, 舊, 新)`，不要直接用 `game.replace`。

`npm run build` 另外會在本資料夾產生 `game.js`（中間檔）和 `piko-cafe-demo.html`（圖片內嵌的單檔離線版），這兩個只在本機用，已被 `.gitignore` 排除，不提交。

測試只驗證 DOM 行為，**不是**版面、字體、音質或手機裝置的測試。網站整合的版面檢查（警告視窗在各視窗大小完整可見、iframe 高度、英文提示、導覽）由網站端的 Playwright 測試負責。

## 整合到網站的方式（#48）

- 網站的「偵探遊戲」分頁（`#game`）是一個 iframe。進這一頁才載入、離開就卸載（音效、計時器、序章輸入都會清掉；進度存在 `localStorage` 的 `piko-cafe-progress-v3`，回來可續玩，序章不存檔）。
- iframe 高度＝視窗高度減頁首，遊戲在 iframe 裡自己捲動。這一頁不顯示網站的背景鍵盤特效和右下角皮可小助手（遊戲裡有自己的皮可）。
- 遊戲目前只有中文。網站切成英文時，這一頁上方會顯示 `This game is currently available in Chinese only.`。

## 規則（改文案時請注意）

- 序章的警告一律標示「劇情模擬警告 · 非真實入侵」，只重現玩家在遊戲輸入框自己打的字，上限 120 字元，用文字節點顯示（不執行 HTML）。
- 遊戲裡的數字（8/10、4/10、2/10、網站機率等）是教材設定，畫面上要標「示範」，不可寫成專題實測。
- 文案不放成員姓名、學校名稱；不放商業用語；不寫展示網址或帳號。
- 研究連結（三篇公開論文）只是參考資料，不是遊戲數字的來源。
- 後端 `/api/quiz/*` 與 `quiz_module/` 是舊小測驗的，網頁已不再呼叫，暫時保留。
