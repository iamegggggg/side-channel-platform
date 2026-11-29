"""防禦 A 音量（後端）測試：執行層、管理器、Flask API。不開喇叭、不掛鍵盤鉤子。

【網頁後端版】測的是 defenses/keystroke_runtime.py 與 defenses/manager.py 的音量控制，不是桌面版安裝檔。"""
import contextlib, io, json, sys
from pathlib import Path
ROOT = str(Path(__file__).resolve().parents[1]); sys.path.insert(0, ROOT)
try:
    import numpy as np
    from defenses import keystroke_runtime as kr, manager
    from defenses.keystroke_runtime import KeystrokeAcousticDefense
    from defenses.keystroke_defense.global_defense import DefenseState
    from pynput.keyboard import KeyCode
except ImportError as e:   # 例如沒有圖形介面的 Linux 載入不了 pynput
    print('SKIP 缺少套件或環境（' + str(e)[:80] + '）'); sys.exit(77)

results = []
def check(name, cond, extra=""):
    results.append(bool(cond)); print(("PASS " if cond else "FAIL ") + name + (("  → " + str(extra)) if (extra and not cond) else ""))

# ===== 1. 執行層：即時調音量 =====
class FakeMixer:
    def __init__(self): self.played = []
    def play(self, data): self.played.append(np.asarray(data))
d = KeystrokeAcousticDefense()
check("1a 預設音量 1.2", d.volume == 1.2 and kr.DEFAULT_VOLUME == 1.2 and (kr.MIN_VOLUME, kr.MAX_VOLUME) == (0.2, 2.0))
check("1b 建構時超出範圍也會夾回（5 → 2.0、0 → 0.2）", KeystrokeAcousticDefense(volume=5).volume == 2.0 and KeystrokeAcousticDefense(volume=0).volume == 0.2)
mixer = FakeMixer()
state = DefenseState([("x.wav", np.ones(32, dtype=np.float32))], mixer, trigger_prob=1.0, min_gap=0.0, volume=1.0, stack=1)
d._state = state; d._running = True; d._mixer = mixer
with contextlib.redirect_stdout(io.StringIO()):
    d._on_press(KeyCode.from_vk(65)); d._on_release(KeyCode.from_vk(65))
amp_before = float(np.max(np.abs(mixer.played[-1])))
state_obj = d._state
ret = d.set_volume(0.5)
with contextlib.redirect_stdout(io.StringIO()):
    d._on_press(KeyCode.from_vk(65)); d._on_release(KeyCode.from_vk(65))
amp_after = float(np.max(np.abs(mixer.played[-1])))
check(f"1c 即時調整：下一次誘餌聲的音量從 {amp_before:.2f} 變成 {amp_after:.2f}（不重啟，同一個 DefenseState）", amp_before == 1.0 and amp_after == 0.5 and d._state is state_obj and state.volume == 0.5 and ret == 0.5, (amp_before, amp_after))
check("1d set_volume 夾回範圍（9 → 2.0、-3 → 0.2）並直接更新 DefenseState.volume", d.set_volume(9) == 2.0 and state.volume == 2.0 and d.set_volume(-3) == 0.2 and state.volume == 0.2)
d.set_volume(1.4)
check("1e status() 回報目前音量（來自 DefenseState）", d.status()["volume"] == 1.4)
d._state = None
check("1f 沒在執行時 set_volume 只記住、不會出錯，status 回報記住的音量", d.set_volume(0.8) == 0.8 and d.status()["volume"] == 0.8)

# ===== 2. 管理器 =====
class FakeA:
    instances = 0
    def __init__(self, volume): FakeA.instances += 1; self.volume = volume; self.running = True; self.set_calls = []
    def stop(self): self.running = False
    def status(self): return {"running": True, "pool": 1007, "triggered": 0, "trigger_prob": 0.9, "volume": self.volume, "stack": 2}
    def set_volume(self, v): self.volume = v; self.set_calls.append(v); return v
class FakeB:
    def __init__(self, intensity): self.intensity = intensity
    def stop(self): pass
    def status(self): return {"cpu_percent": 55, "mem_percent": 60}
def reset():
    for k in ("A", "B"):
        if manager._instances[k] is not None: manager._instances[k].stop(); manager._instances[k] = None
    manager._a_volume = kr.DEFAULT_VOLUME; manager._b_intensity = "medium"; FakeA.instances = 0
manager._start_A = lambda volume: FakeA(volume)
manager._start_B = lambda intensity: FakeB(intensity)

reset()
check("2a 沒在執行時 status：A 回報預設音量 1.2、B 的格式不變", manager.status() == {"A": {"running": False, "volume": 1.2}, "B": {"running": False}}, manager.status())
manager.toggle("A", True)
check("2b 啟動沒給 volume：用 1.2", manager._instances["A"].volume == 1.2 and manager.status()["A"]["volume"] == 1.2)
reset(); manager.toggle("A", True, volume=1.7)
check("2c 啟動時給 volume：用這個音量啟動", manager._instances["A"].volume == 1.7 and manager.status()["A"]["volume"] == 1.7)
inst = manager._instances["A"]
manager.toggle("A", True, volume=0.6)
check("2d 已在執行時再送 volume：即時調整，沒有重啟（還是同一個實例、只啟動過 1 次）", manager._instances["A"] is inst and FakeA.instances == 1 and inst.volume == 0.6 and inst.set_calls == [0.6], (FakeA.instances, inst.set_calls))
manager.toggle("A", True)
check("2e 已在執行時再送 enabled:true 但沒給 volume：音量不變", inst.volume == 0.6 and FakeA.instances == 1)
st = manager.set_volume(1.9)
check("2f set_volume（只調音量）：執行中即時生效，且不會停止防禦", inst.volume == 1.9 and manager._instances["A"] is inst and st["A"]["running"] and st["A"]["volume"] == 1.9)
manager.toggle("A", False)
check("2g 停止後記住音量（status 仍回報 1.9）", manager._instances["A"] is None and manager.status()["A"] == {"running": False, "volume": 1.9}, manager.status())
manager.set_volume(0.3)
check("2h 沒在執行時只調音量：記住，不會啟動", manager._instances["A"] is None and manager.status()["A"]["volume"] == 0.3 and FakeA.instances == 1)
manager.toggle("A", True)
check("2i 下次啟動沿用記住的音量（0.3）", manager._instances["A"].volume == 0.3)
reset()
vals = {5: 2.0, 0.01: 0.2, 1: 1.0, 1.25: 1.25, 2.0: 2.0, 0.2: 0.2, -1: 0.2}
check("2j parse_volume：超出範圍夾回 0.2–2.0（整數也可）", all(manager.parse_volume(k) == v for k, v in vals.items()), {k: manager.parse_volume(k) for k in vals})
bad = []
for v in ("1.5", True, False, None, [1], {"a": 1}, float("nan"), float("inf"), float("-inf")):
    try: manager.parse_volume(v); bad.append(v)
    except ValueError: pass
check("2k parse_volume：字串、布林、None、清單、NaN、無限大都丟 ValueError", not bad, bad)
manager.toggle("B", True, intensity="high", volume=1.9)
check("2l 防禦 B：音量參數被忽略，強度照常、不影響 A 的音量", manager._instances["B"].intensity == "high" and manager.status()["A"]["volume"] == 1.2 and manager.status()["B"]["intensity"] == "high")

# ===== 3. Flask API =====
from app import app
c = app.test_client()
def post(did, body, raw=None):
    r = c.post(f"/api/defense/{did}/toggle", data=raw if raw is not None else json.dumps(body), content_type="application/json")
    return r.status_code, r.get_json()
reset()
code, j = post("A", {"enabled": True})
check("3a 啟動 A（沒給 volume）：200，status 的 A 回報 1.2", code == 200 and j["status"]["A"]["running"] and j["status"]["A"]["volume"] == 1.2, (code, j))
inst = manager._instances["A"]
code, j = post("A", {"enabled": True, "volume": 1.7})
check("3b 執行中送 {enabled:true, volume:1.7}：200、即時調整、不重啟", code == 200 and inst.volume == 1.7 and FakeA.instances == 1 and j["status"]["A"]["volume"] == 1.7, (code, FakeA.instances))
code, j = post("A", {"volume": 0.5})
check("3c 只送 {volume:0.5}（沒有 enabled）：只調音量，防禦不會被停掉", code == 200 and manager._instances["A"] is inst and inst.volume == 0.5 and j["volume"] == 0.5 and j["status"]["A"]["running"], (code, j))
code, j = post("A", {"volume": 9})
check("3d volume 超出範圍：夾回 2.0（200，不是錯誤）", code == 200 and j["volume"] == 2.0 and inst.volume == 2.0, (code, j))
code, j = post("A", {"volume": -4})
check("3e volume 太小：夾回 0.2", code == 200 and j["volume"] == 0.2)
for label, body, raw in (("字串 \"x\"", {"volume": "x"}, None), ("字串 \"1.5\"", {"volume": "1.5"}, None), ("布林 true", {"volume": True}, None), ("NaN", None, '{"volume": NaN}'), ("清單", {"volume": [1]}, None)):
    code, j = post("A", body, raw)
    check(f"3f volume 是 {label}：400 與說明", code == 400 and j["success"] is False and "volume" in j["error"], (code, j))
check("3g 400 之後音量沒被改、A 還在跑", inst.volume == 0.2 and manager._instances["A"] is inst)
code, j = post("A", {"enabled": False})
check("3h 停止 A：200；之後 status 仍回報記住的音量", code == 200 and manager._instances["A"] is None and c.get("/api/defense/status").get_json()["A"] == {"running": False, "volume": 0.2}, c.get("/api/defense/status").get_json())
code, j = post("A", {"enabled": True})
check("3i 再啟動沒給 volume：沿用記住的 0.2", code == 200 and manager._instances["A"].volume == 0.2)
code, j = post("B", {"volume": 1.0})
check("3j 防禦 B 只送 volume：400「沒有音量可以調整」", code == 400 and "防禦 B" in j["error"], (code, j))
code, j = post("B", {"enabled": True, "intensity": "low", "volume": 1.5})
check("3k 防禦 B 啟動時帶 volume：照常啟動、忽略 volume", code == 200 and manager._instances["B"].intensity == "low" and manager.status()["A"]["volume"] == 0.2)
s = c.get("/api/defense/status").get_json()
check("3l /api/defense/status 的 A 有 volume、B 的格式（running、detail、intensity）不變", "volume" in s["A"] and s["B"]["running"] and s["B"]["intensity"] == "low" and s["B"]["detail"]["cpu_percent"] == 55, s)
code, j = post("C", {"enabled": True})
check("3m 未知的防禦代號仍回 400", code == 400)
code, j = post("A", {})
check("3n 舊的呼叫方式（空內容）行為不變：視為停止", code == 200 and manager._instances["A"] is None)
reset()
print(f"\n{sum(results)} passed, {len(results)-sum(results)} failed"); sys.exit(0 if all(results) else 1)
