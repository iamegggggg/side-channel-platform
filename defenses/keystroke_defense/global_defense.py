"""
global_defense.py — 全域鍵盤觸發假按鍵聲防禦（背景常駐版）
================================================================
不管你在哪個視窗打字（LINE、瀏覽器、記事本、Word...），只要按下任何一個鍵，
就從 decoy_sounds/ 假聲池隨機挑一個播放出來，汙染攻擊者可能錄到的音訊。

跟網頁版 defense_demo.html 的差別：
  網頁版 → 只監聽該網頁 <input> 元素的 keydown（瀏覽器沙盒限制，切到別的程式就沒用）
  這一版 → 用 pynput 做全系統鍵盤鉤子（keyboard hook），不管哪個視窗都會觸發

用法：
  在跟 decoy_sounds/ 同一層資料夾（也就是「鍵盤聲學防禦_demo包」裡）執行：
    pip install pynput sounddevice soundfile numpy
    python global_defense.py

  可調參數：
    --trigger-prob 0.6      每次按鍵有多少機率播放假聲（預設 0.6，即 60%）
    --min-gap 0.05          兩次假聲播放之間至少間隔幾秒，避免太吵/重疊爆音
    --volume 0.5            播放音量（0~1）
    --decoy-dir decoy_sounds

按 ESC 結束程式。

注意事項（務必先讀）：
  1. Windows 上「全域鍵盤鉤子」有時會被防毒軟體或權限機制擋掉。若程式跑起來但按鍵
     完全沒反應、也沒有任何錯誤，先試試用「以系統管理員身分執行」開的終端機再跑一次。
  2. 這支工具會記錄「有沒有按鍵事件發生」但不會記錄按了什麼鍵、也不會寫檔存下來，
     純粹是拿事件當觸發訊號去播音檔；不做鍵盤側錄。
  3. 這是概念展示等級的防禦（跟 demo 包 README 講的一樣），不是完整資安產品。
"""

import argparse
import os
import random
import sys
import threading
import time

try:
    import numpy as np
    import sounddevice as sd
    import soundfile as sf
    from pynput import keyboard
except ImportError as e:
    # 原本是 raise SystemExit（獨立執行用）；整合進網站時改成 ImportError，
    # 讓上層 API 能攔截並回傳友善訊息，而不是直接中止請求。
    raise ImportError(
        f"缺少套件：{e}，請先執行：pip install pynput sounddevice soundfile numpy"
    )

WEAK_KEYS_HINT_COUNT = 40  # 弱勢鍵在池子裡加權取樣的參考數量（沿用 demo 的 60 個左右子集概念）


def load_decoy_pool(decoy_dir, sr=44100, target_peak=0.95):
    """把 decoy_sounds/ 底下所有 wav 讀進記憶體，回傳 [(檔名, np.array), ...]。
    每個檔案會做「峰值正規化」：把最大振幅拉到 target_peak，避免原始錄音音量
    參差不齊導致有些假聲太小聲聽不到。"""
    if not os.path.isdir(decoy_dir):
        raise SystemExit(f"找不到假聲資料夾：{decoy_dir}（請確認在 demo 包資料夾底下執行，或用 --decoy-dir 指定路徑）")

    files = [f for f in os.listdir(decoy_dir) if f.lower().endswith(".wav")]
    if not files:
        raise SystemExit(f"{decoy_dir} 底下沒有 .wav 檔，請先跑 build_decoy_pool.py 產生假聲池")

    pool = []
    print(f"載入假聲池中（{len(files)} 個檔案）...")
    for f in files:
        path = os.path.join(decoy_dir, f)
        try:
            data, file_sr = sf.read(path, dtype="float32")
            if data.ndim > 1:  # 立體聲轉單聲道
                data = data.mean(axis=1)
            if file_sr != sr:
                # 簡單線性重採樣，避免額外依賴 librosa
                duration = len(data) / file_sr
                new_len = int(duration * sr)
                data = np.interp(
                    np.linspace(0, len(data) - 1, new_len),
                    np.arange(len(data)),
                    data,
                ).astype(np.float32)
            peak = np.max(np.abs(data))
            if peak > 1e-6:
                data = data * (target_peak / peak)
            pool.append((f, data.astype(np.float32)))
        except Exception as e:  # noqa: BLE001
            print(f"  跳過無法讀取的檔案 {f}：{e}")

    if not pool:
        raise SystemExit("假聲池讀取失敗，沒有任何可用音檔")
    print(f"假聲池就緒：{len(pool)} 個可用音檔（已統一正規化音量峰值到 {target_peak}）\n")
    return pool


class Mixer:
    """常駐一條音訊輸出串流，用 callback 即時混音。

    之前每次觸發都重新開一條 OutputStream，光是「開裝置」這個動作在 Windows 上
    就可能要幾百毫秒甚至到一秒，這就是延遲的來源。改成這樣：程式啟動時只開
    一次串流，之後每次觸發只是把要播的音檔「丟進待播清單」，音效卡的 callback
    每隔幾毫秒(由 blocksize 決定)就會自動撈出來混音播放，延遲大幅壓低。
    """

    def __init__(self, sr, blocksize=128):
        self.sr = sr
        self.active = []  # 每個元素: [data(np.array), pos(int)]
        self.lock = threading.Lock()
        self.stream = sd.OutputStream(
            samplerate=sr, channels=1, blocksize=blocksize,
            latency="low", dtype="float32", callback=self._callback,
        )
        self.stream.start()

    def _callback(self, outdata, frames, time_info, status):  # noqa: ARG002
        outdata[:] = 0.0
        with self.lock:
            still_active = []
            for clip in self.active:
                data, pos = clip
                remain = len(data) - pos
                n = min(remain, frames)
                if n > 0:
                    outdata[:n, 0] += data[pos:pos + n]
                pos += n
                if pos < len(data):
                    still_active.append([data, pos])
            self.active = still_active
        np.clip(outdata, -1.0, 1.0, out=outdata)

    def play(self, data):
        """把一段音檔加進混音佇列，下一個 audio block 就會開始播（幾毫秒等級延遲）。"""
        with self.lock:
            self.active.append([data, 0])

    def close(self):
        self.stream.stop()
        self.stream.close()


class DefenseState:
    def __init__(self, pool, mixer, trigger_prob, min_gap, volume, stack):
        self.pool = pool
        self.mixer = mixer
        self.trigger_prob = trigger_prob
        self.min_gap = min_gap
        self.volume = volume  # 可以 > 1.0 來加大音量（超過會削峰但更大聲）
        self.stack = max(1, stack)  # 每次觸發同時丟進混音佇列幾個假聲
        self.last_play_time = 0.0
        self.lock = threading.Lock()
        self.play_count = 0

    def maybe_play(self):
        now = time.time()
        with self.lock:
            if self.min_gap > 0 and now - self.last_play_time < self.min_gap:
                return
            if random.random() > self.trigger_prob:
                return
            self.last_play_time = now
            self.play_count += 1
            count = self.play_count

        # 直接丟進常駐串流的混音佇列，不開新裝置、不開新執行緒，延遲最低
        for _ in range(self.stack):
            _, data = self.pool[random.randrange(len(self.pool))]
            self.mixer.play(data * self.volume)
        print(f"\r🔊 已觸發 {count} 次（每次疊 {self.stack} 個假聲）", end="", flush=True)


def main():
    ap = argparse.ArgumentParser(description="全域鍵盤觸發假按鍵聲防禦")
    ap.add_argument("--decoy-dir", default="decoy_sounds", help="假聲池資料夾路徑")
    ap.add_argument("--trigger-prob", type=float, default=0.9, help="每次按鍵觸發播放的機率 0~1")
    ap.add_argument("--min-gap", type=float, default=0.0, help="兩次播放間最小間隔秒數（0 代表不限制，密度最大）")
    ap.add_argument("--volume", type=float, default=1.2, help="播放音量倍率，1.0=正規化後原始音量，可以 >1 更大聲（過大會爆音）")
    ap.add_argument("--stack", type=int, default=2, help="每次觸發同時疊播幾個假聲，數字越大聽起來密度越高")
    ap.add_argument("--sr", type=int, default=44100)
    args = ap.parse_args()

    pool = load_decoy_pool(args.decoy_dir, sr=args.sr)
    mixer = Mixer(args.sr)
    state = DefenseState(pool, mixer, args.trigger_prob, args.min_gap, args.volume, args.stack)

    print("=" * 50)
    print("🛡️  全域鍵盤聲學防禦已啟動")
    print(f"    觸發機率：{args.trigger_prob*100:.0f}%　音量倍率：{args.volume}　疊播數：{args.stack}")
    print("    在任何視窗打字都會觸發假按鍵聲")
    print("    按 ESC 結束")
    print("=" * 50)

    def on_press(key):
        if key == keyboard.Key.esc:
            print("\n\n偵測到 ESC，結束防禦程式。")
            return False  # 停止監聽
        state.maybe_play()

    try:
        with keyboard.Listener(on_press=on_press) as listener:
            listener.join()
    except KeyboardInterrupt:
        print("\n\n手動中斷，結束防禦程式。")
    finally:
        mixer.close()


if __name__ == "__main__":
    main()