"""【網頁後端版】防禦 A 長按只觸發一次（單元測試，不掛全域鍵盤鉤子、不開喇叭）。

測的是 defenses/keystroke_runtime.py 的 KeystrokeAcousticDefense._on_press／_on_release，
也就是「執行 Flask 網站的那台電腦」上由網頁開關啟動的防禦 A。
**不是桌面版安裝檔**：桌面版（defense_acoustic.py）不在這個 repo，它的長按問題這支測試沒有涵蓋，也不代表已修好。"""
import io, sys, threading, contextlib
from pathlib import Path
ROOT = str(Path(__file__).resolve().parents[1])
sys.path.insert(0, ROOT)
try:
    import numpy as np
    from pynput.keyboard import Key, KeyCode
    from defenses import keystroke_runtime as kr
except ImportError as e:   # 例如沒有圖形介面的 Linux 載入不了 pynput
    print('SKIP 缺少套件或環境（' + str(e)[:80] + '）'); sys.exit(77)
from defenses.keystroke_runtime import KeystrokeAcousticDefense, _key_id
from defenses.keystroke_defense.global_defense import DefenseState

results = []
def check(name, cond, extra=""):
    results.append(bool(cond)); print(("PASS " if cond else "FAIL ") + name + (("  → " + str(extra)) if (extra and not cond) else ""))

class FakeState:
    def __init__(self): self.n = 0
    def maybe_play(self): self.n += 1
def make(state=None):
    d = KeystrokeAcousticDefense(); d._state = state or FakeState(); d._running = True; return d
A = KeyCode.from_char("a"); B = KeyCode.from_char("b")

# 1. 長按（自動重複）只觸發一次
d = make()
for _ in range(50): d._on_press(A)
check("1 長按 a（50 次自動重複的 on_press）只觸發 1 次", d._state.n == 1, d._state.n)
d._on_release(A); d._on_press(A)
check("2 放開再按才再觸發（共 2 次）", d._state.n == 2, d._state.n)
for _ in range(30): d._on_press(A)
check("3 再長按又只算 1 次（共 2 次）", d._state.n == 2, d._state.n)

# 4. 多個鍵同時按著：各自獨立
d = make()
d._on_press(A); d._on_press(B)
for _ in range(10): d._on_press(A); d._on_press(B)
check("4 a、b 同時按著：各觸發 1 次、自動重複都不再觸發（共 2 次）", d._state.n == 2, d._state.n)
d._on_release(A)
for _ in range(5): d._on_press(B)
check("5 放開 a 之後 b 仍按著：b 的自動重複照樣不觸發", d._state.n == 2, d._state.n)
d._on_press(A)
check("6 a 放開後再按：觸發（共 3 次）", d._state.n == 3, d._state.n)

# 7. Shift：按著 Shift 按 A（char='A'），放開時變成小寫（char='a'），vk 相同 → 對得上
d = make()
shiftA = KeyCode(vk=65, char="A"); plainA = KeyCode(vk=65, char="a")
check("7a 同一顆實體鍵（vk 65）不論大小寫，識別相同", _key_id(shiftA) == _key_id(plainA) == 65, (_key_id(shiftA), _key_id(plainA)))
for _ in range(10): d._on_press(shiftA)
d._on_release(plainA)       # 放開時 Shift 已經先放開，pynput 給的是小寫
d._on_press(plainA)
check("7b 按著 Shift 按 A、放開時變小寫：不會卡住，再按會觸發（共 2 次）", d._state.n == 2 and len(d._held) == 1, (d._state.n, d._held))

# 8. 特殊鍵（Key 列舉）
d = make()
for _ in range(10): d._on_press(Key.space)
d._on_release(Key.space); d._on_press(Key.space)
check("8 特殊鍵（空白鍵）也一樣：長按 1 次、放開再按 1 次（共 2 次）", d._state.n == 2, d._state.n)
check("8b Key 列舉的識別是虛擬鍵碼（整數）", isinstance(_key_id(Key.space), int), _key_id(Key.space))

# 9. 隱私：記錄的只有虛擬鍵碼與時間，放開就移除；不印出任何東西
d = make()
buf_out, buf_err = io.StringIO(), io.StringIO()
with contextlib.redirect_stdout(buf_out), contextlib.redirect_stderr(buf_err):
    for k in (shiftA, B, Key.space, Key.shift): d._on_press(k)
held_keys = list(d._held.keys())
check("9a 記憶體裡只有虛擬鍵碼（整數），沒有字元", all(isinstance(k, int) for k in held_keys), held_keys)
check("9b 處理按鍵時不印出任何東西", buf_out.getvalue() == "" and buf_err.getvalue() == "", (buf_out.getvalue(), buf_err.getvalue()))
for k in (shiftA, B, Key.space, Key.shift): d._on_release(k)
check("9c 全部放開後記憶體是空的（放開即移除）", d._held == {}, d._held)
d._on_release(KeyCode.from_char("z"))
check("9d 放開一個沒按過的鍵不會出錯", True)

# 10. 保險：漏掉放開事件（超過 2 秒沒有該鍵的事件）→ 視為已放開
clock = [100.0]
real_mono = kr.time.monotonic; kr.time.monotonic = lambda: clock[0]
try:
    d = make()
    d._on_press(A)                                   # t=100
    for i in range(1, 21): clock[0] = 100 + i * 0.5; d._on_press(A)   # 按住 10 秒，每 0.5 秒一次自動重複
    check("10a 按住 10 秒（每 0.5 秒自動重複）：全程只觸發 1 次", d._state.n == 1, d._state.n)
    clock[0] += 1.9; d._on_press(A)
    check("10b 距離上一次事件 1.9 秒：仍視為按著，不觸發", d._state.n == 1, d._state.n)
    clock[0] += 2.5; d._on_press(A)                  # 漏掉了放開，之後 2.5 秒都沒事件
    check("10c 漏掉放開事件、2.5 秒後再按同一個鍵：視為已放開，會觸發（共 2 次）", d._state.n == 2, d._state.n)
    clock[0] += 0.3; d._on_press(A)
    check("10d 觸發之後又恢復「按著不重複」", d._state.n == 2, d._state.n)
finally:
    kr.time.monotonic = real_mono

# 11. 狀態被清掉（stop 之後）不會出錯
d = make(); d._state = None
d._on_press(A); d._on_release(A)
check("11 防禦已停止（_state 為 None）時收到按鍵不會出錯", True)

# 12. 多執行緒同時送事件
d = make(); N = 4; per = 2000
def worker(i):
    k = KeyCode.from_vk(100 + i)
    for _ in range(per): d._on_press(k)
ts = [threading.Thread(target=worker, args=(i,)) for i in range(N)]
[t.start() for t in ts]; [t.join() for t in ts]
check(f"12 {N} 個執行緒各長按不同的鍵 {per} 次：每個鍵只觸發 1 次（共 {N} 次）", d._state.n == N, d._state.n)

# 13. 配上真的 DefenseState：長按只丟一次進混音（每次觸發疊 stack 個）
class FakeMixer:
    def __init__(self): self.played = []
    def play(self, data): self.played.append(data)
pool = [("x.wav", np.ones(64, dtype=np.float32))]
mixer = FakeMixer()
real = DefenseState(pool, mixer, trigger_prob=1.0, min_gap=0.0, volume=1.0, stack=2)
d = make(real)
with contextlib.redirect_stdout(io.StringIO()):
    for _ in range(40): d._on_press(A)
    first = len(mixer.played)
    d._on_release(A); d._on_press(A)
check(f"13 真的 DefenseState：長按 40 次自動重複只播 1 次（疊 2 個假聲＝{first} 段），放開再按才再播一次", first == 2 and len(mixer.played) == 4, (first, len(mixer.played)))

print(f"\n{sum(results)} passed, {len(results)-sum(results)} failed"); sys.exit(0 if all(results) else 1)
