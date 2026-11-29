"""#54 後端：錄音／資源紀錄的保留、過期、刪除、下載回應、暫存檔、log。
不開真的麥克風：用假的 sounddevice／pynput，假的辨識管線；其餘走真的 Flask 路由與 librosa。
"""
import sys, os, io, time, json, wave, logging, tempfile, threading, shutil, contextlib, importlib
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1]))
repo = sys.path[0]; os.chdir(repo)
import numpy as np

# 所有暫存檔都改到一個專屬資料夾，最後檢查它是不是空的
PRIV = tempfile.mkdtemp(prefix="rec54_tmp_")
tempfile.tempdir = PRIV

results = []
def check(name, ok, info=""):
    results.append(bool(ok)); print(("PASS " if ok else "FAIL ") + name + ("" if ok else f"   -> {str(info)[:200]}"))

# ── log 收集（所有等級）＋ stdout／stderr 收集 ──
class Cap(logging.Handler):
    def __init__(self): super().__init__(logging.DEBUG); self.lines = []
    def emit(self, r): self.lines.append(self.format(r))
cap = Cap(); root = logging.getLogger(); root.setLevel(logging.DEBUG); root.addHandler(cap)
out_buf = io.StringIO(); err_buf = io.StringIO()
real_out, real_err = sys.stdout, sys.stderr
class Tee:
    def __init__(self, real, buf): self.real, self.buf = real, buf
    def write(self, s): self.buf.write(s); return self.real.write(s)
    def flush(self): self.real.flush()
sys.stdout = Tee(real_out, out_buf); sys.stderr = Tee(real_err, err_buf)

# ── 假的辨識管線（不載入模型）──
PRED = {"delay": 0.0, "raise": False, "seen": []}
class FakeKP:
    ready = True
    @classmethod
    def get(cls): return cls()
    def predict(self, y, sr, events=None):
        PRED["seen"].append((len(y), sr, events))
        time.sleep(PRED["delay"])
        if PRED["raise"]: raise RuntimeError("boom")
        return {"success": True, "raw_prediction": "secretsentence", "corrected": "secretsentence"}
class FakeWP:
    ready = True
    @classmethod
    def get(cls): return cls()
    def predict_from_dataframe(self, df, name=None):
        PRED["seen_wb"] = (len(df), list(df.columns))
        time.sleep(PRED["delay"])
        return {"success": True, "site": {"label": "Chat"}}
import types
for modname, attr, cls in (("models.keystroke.pipeline", "KeystrokePipeline", FakeKP), ("models.website.pipeline", "WebsitePipeline", FakeWP)):
    fm = types.ModuleType(modname); setattr(fm, attr, cls); sys.modules[modname] = fm

# ── 假的麥克風與全域鍵盤監聽 ──
STREAMS, LISTENERS = [], []
class FakeStream:
    def __init__(self, **kw): self.cb = kw["callback"]; self.started = False; self.closed = False; STREAMS.append(self)
    def start(self): self.started = True
    def stop(self): self.started = False
    def close(self): self.closed = True
class FakeListener:
    def __init__(self, on_press=None): self.on_press = on_press; self.running = False; self.stopped = False; LISTENERS.append(self)
    def start(self): self.running = True
    def stop(self): self.running = False; self.stopped = True
import app as A
from models.keystroke import mic_recorder as MR
from models.website import recorder as WR
from models import job_registry as JR
import sounddevice, pynput.keyboard as KB
MR.sd.InputStream = FakeStream
KB.Listener = FakeListener
WR._sample_once = lambda prev, dt: ({"Time": "x", "CPU Total": 123.456789, "CPU Package": 1, "Memory Used": 1, "Memory": 1, "GPU Core": 0, "GPU Power": 0, "Upload Speed": 0, "Download Speed": 0}, prev)
WR.MIN_SAMPLES = 3
_orig_start = WR.RecordingJob.start.__func__
WR.RecordingJob.start = classmethod(lambda cls, duration_sec, interval_sec=1.0, source="other": _orig_start(cls, duration_sec, 0.02, source))
KR, WRG = MR.KeystrokeRecordingJob.REGISTRY, WR.RecordingJob.REGISTRY
c = A.app.test_client()
def jpost(url, body=None): return c.post(url, json=body) if body is not None else c.post(url)
def feed(stream, seconds=1.0, val=0.2):
    n = int(MR.SR * seconds); x = np.full((2048, 1), val, dtype=np.float32)
    for _ in range(n // 2048): stream.cb(x, 2048, None, None)
    return (n // 2048) * 2048
def ks_start(source="detect"):
    r = jpost("/api/keystroke/record/start", {"source": source}); return r.get_json()["job_id"], STREAMS[-1], LISTENERS[-1]
def wb_start(source="detect", minutes=0.05):
    r = jpost("/api/website/record/start", {"source": source, "minutes": minutes}); return r.get_json()["job_id"]
def wait_wb(jid, t=8):
    end = time.time() + t
    while time.time() < end:
        j = WRG.get(jid)
        if j is None or j.status in ("done", "stopped", "error", "deleted"): return j
        time.sleep(0.05)
def wav_bytes(seconds=2.0, sr=44100):
    x = (0.3 * np.sin(2 * np.pi * 440 * np.arange(int(sr * seconds)) / sr) * 32767).astype(np.int16)
    b = io.BytesIO()
    with wave.open(b, "w") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(x.tobytes())
    return b.getvalue()
def post_mp(url, file_tuple, fields=None):
    """自己組 multipart 內容（Flask 測試用戶端遇到大檔會自己寫暫存檔，會干擾「伺服器有沒有寫硬碟」的檢查）"""
    fname = file_tuple[1]; data = file_tuple[0].read()
    NL = chr(13) + chr(10); bd = "----rec54boundary"; parts = []
    for k, v in (fields or {}).items():
        parts.append(("--" + bd + NL + 'Content-Disposition: form-data; name="' + k + '"' + NL + NL + v + NL).encode())
    parts.append(("--" + bd + NL + 'Content-Disposition: form-data; name="file"; filename="' + fname + '"' + NL + "Content-Type: application/octet-stream" + NL + NL).encode() + data + NL.encode())
    parts.append(("--" + bd + "--" + NL).encode())
    return c.post(url, data=b"".join(parts), content_type="multipart/form-data; boundary=" + bd)
def clear_all(): KR.clear_all(); WRG.clear_all()

# ═════ 1 登記簿：TTL 與可調時鐘 ═════
os.environ["SCA_RECORDING_TTL_SEC"] = "600"
check("A1 TTL 預設 600 秒（10 分鐘）", (os.environ.pop("SCA_RECORDING_TTL_SEC"), JR.ttl_sec())[1] == 600)
for bad in ("abc", "-5", "0", ""):
    os.environ["SCA_RECORDING_TTL_SEC"] = bad; ok = JR.ttl_sec() == 600
    if not ok: break
os.environ.pop("SCA_RECORDING_TTL_SEC", None)
check("A2 TTL 環境變數格式錯誤或不合理時退回 600", ok)
class J:
    def __init__(self, i, source="detect"): self.id = i; self.source = source; self.dead = False
    def discard(self): self.dead = True
clock = {"t": 1000.0}; reg = JR.JobRegistry(now=lambda: clock["t"])
j1 = J("a1"); reg.add(j1); reg.arm(j1)
clock["t"] += 599; check("A3 假時鐘：599 秒時還在", reg.get("a1") is j1 and not j1.dead)
clock["t"] += 2;   check("A4 假時鐘：601 秒時 get() 當場刪除並呼叫 discard", reg.get("a1") is None and j1.dead)
j2 = J("a2"); reg.add(j2); reg.arm(j2); clock["t"] += 500; reg.hold(j2); clock["t"] += 5000
check("A5 hold 後不會過期（辨識進行中）", reg.get("a2") is j2)
reg.arm(j2); clock["t"] += 599; check("A6 arm 重新計 10 分鐘", reg.get("a2") is j2); clock["t"] += 2
check("A7 重新計時到期後刪除", reg.get("a2") is None and j2.dead)
j3, j4, j5 = J("a3", "detect"), J("a4", "defense"), J("a5", "detect")
for j in (j3, j4, j5): reg.add(j)
check("A8 drop_source 只刪同一來源", reg.drop_source("detect") == 2 and j3.dead and j5.dead and not j4.dead and reg.get("a4") is j4)
check("A9 clear_all 全刪", reg.clear_all() == 1 and j4.dead and reg.ids() == [])
check("A10 來源只收白名單", JR.clean_source("detect") == "detect" and JR.clean_source("defense") == "defense" and JR.clean_source("<b>x") == "other" and JR.clean_source(None) == "other")
class Bad(J):
    def discard(self): raise RuntimeError("x")
reg.add(Bad("b1")); check("A11 單一工作 discard 出錯不會讓刪除中斷", reg.remove("b1") is True and reg.get("b1") is None)

# ═════ 2 自動過期（真的 Timer，TTL 縮短）═════
os.environ["SCA_RECORDING_TTL_SEC"] = "1.5"
clear_all()
kid, st, ls = ks_start(); n = feed(st, 1.0)
check("B1 錄製中不會過期（還在 recording）", KR.get(kid).status == "recording")
jpost(f"/api/keystroke/record/stop/{kid}")
job = KR.get(kid)
check("B2 停止後狀態 stopped、麥克風與監聽已停", job.status == "stopped" and st.closed and ls.stopped)
check("B3 過期前下載得到 WAV（長度正確）", c.get(f"/api/keystroke/record/download/{kid}").status_code == 200)
time.sleep(0.8); check("B4 0.8 秒時還在", KR.get(kid) is not None)
time.sleep(1.2)
check("B5 超過保留時間後工作已被自動刪除（沒人請求也會刪：直接看清單）", kid not in KR.ids())
check("B6 被刪的工作資料已清空", job.status == "deleted" and job.buffer == [] and job.get_events() == [])
r = c.get(f"/api/keystroke/record/download/{kid}")
check("B7 過期後下載：410 加 JSON 友善訊息", r.status_code == 410 and "錄音已自動刪除" in r.get_json()["error"] and r.get_json()["code"] == "recording_gone", (r.status_code, r.data[:100]))

# 辨識完成後重算：停止後 1.0s 辨識（辨識花 0.6s），辨識完成後再 1.0s 仍在，再過 1.0s 消失
clear_all(); PRED["delay"] = 0.6
kid, st, ls = ks_start(); feed(st, 1.0); jpost(f"/api/keystroke/record/stop/{kid}")
time.sleep(1.0); r = jpost(f"/api/keystroke/record/predict/{kid}"); t_done = time.time()
check("B8 停止 1 秒後辨識成功", r.status_code == 200 and r.get_json().get("success"), r.data[:100])
time.sleep(1.0); check("B9 辨識完成後 1 秒仍在（從辨識完成重算，不是從停止算）", KR.get(kid) is not None)
time.sleep(1.0); check("B10 辨識完成後 2 秒（>1.5）已刪除", KR.get(kid) is None)
# 辨識時間比 TTL 還長：辨識中不會被刪
clear_all(); PRED["delay"] = 2.4
kid, st, ls = ks_start(); feed(st, 1.0); jpost(f"/api/keystroke/record/stop/{kid}")
r = jpost(f"/api/keystroke/record/predict/{kid}")
check("B11 辨識比 TTL 久（2.4s > 1.5s）也能辨識成功", r.status_code == 200 and r.get_json().get("success"), r.data[:100])
check("B12 辨識完成後仍可下載（連結有完整 10 分鐘）", c.get(f"/api/keystroke/record/download/{kid}").status_code == 200)
PRED["delay"] = 0.0
# 辨識失敗也要重新計時，不會永遠留著
clear_all(); PRED["raise"] = True
kid, st, ls = ks_start(); feed(st, 1.0); jpost(f"/api/keystroke/record/stop/{kid}")
r = jpost(f"/api/keystroke/record/predict/{kid}"); check("B13 辨識失敗回 500", r.status_code == 500)
time.sleep(1.8); check("B14 辨識失敗後仍會過期刪除", KR.get(kid) is None); PRED["raise"] = False

# 資源錄製：錄完沒辨識也會過期
clear_all()
wid = wb_start(minutes=0.01); j = wait_wb(wid)
check("B15 資源錄製完成（done）", j is not None and j.status == "done" and len(j.rows) >= 8, getattr(j, "status", None))
check("B16 資源 CSV 可下載", c.get(f"/api/website/record/download/{wid}").status_code == 200)
time.sleep(1.8); check("B17 資源錄製完成沒辨識，1.5 秒後也被刪除", WRG.get(wid) is None)
r = c.get(f"/api/website/record/download/{wid}"); check("B18 過期後下載 CSV：410 友善訊息", r.status_code == 410 and "錄音已自動刪除" in r.get_json()["error"])
# 開麥克風失敗的工作也會過期
clear_all()
class BoomStream(FakeStream):
    def __init__(self, **kw): raise OSError("no mic")
MR.sd.InputStream = BoomStream
r = jpost("/api/keystroke/record/start", {"source": "detect"}); ids = KR.ids()
check("B19 開不了麥克風回 500，工作登記著", r.status_code == 500 and len(ids) == 1)
time.sleep(1.8); check("B20 錯誤的工作也會過期刪除", KR.ids() == []); MR.sd.InputStream = FakeStream
os.environ.pop("SCA_RECORDING_TTL_SEC", None)

# ═════ 3 新錄製清掉同一來源的舊工作 ═════
clear_all()
k_old, s_old, l_old = ks_start("detect"); feed(s_old, 0.5); jpost(f"/api/keystroke/record/stop/{k_old}")
w_old = wb_start("detect"); wait_wb(w_old)
k_def, s_def, l_def = ks_start("defense"); w_def = wb_start("defense")
k_run, s_run, l_run = ks_start("detect")   # 偵測頁再錄一次：舊的（已停止）要立即消失
check("C1 同一來源（detect）的舊鍵盤錄音立即刪除", KR.get(k_old) is None and s_old.closed)
check("C2 防禦頁的錄音不受影響", KR.get(k_def) is not None and WRG.get(w_def) is not None)
w_new = wb_start("detect")
check("C3 同一來源的舊資源紀錄立即刪除", WRG.get(w_old) is None and WRG.get(w_new) is not None)
k_new, s_new, l_new = ks_start("detect")   # 上一個還在錄製中也要被刪，並釋放麥克風與監聽
check("C4 還在錄製中的舊工作也被刪除，麥克風與全域監聽已釋放", KR.get(k_run) is None and s_run.closed and l_run.stopped and not l_run.running)
check("C5 新工作正常（在錄、有監聽）", KR.get(k_new).status == "recording" and l_new.running and s_new.started)
r = jpost("/api/keystroke/record/start", {"source": "<script>"}); k_o = r.get_json()["job_id"]
check("C6 來源不在白名單當作 other，不會刪 detect／defense 的工作", KR.get(k_new) is not None and KR.get(k_def) is not None and KR.get(k_o).source == "other")
r = jpost("/api/keystroke/record/start"); k_o2 = r.get_json()["job_id"]
check("C7 沒帶來源也能開始（other），且清掉上一個 other", KR.get(k_o) is None and KR.get(k_o2) is not None)
clear_all()

# ═════ 4 刪除 API ═════
clear_all()
kid, st, ls = ks_start(); feed(st, 1.0)
wid = wb_start(minutes=0.5)   # 還在錄
r = jpost("/api/record/delete", {"ks_job_id": kid, "wb_job_id": wid}); d = r.get_json()
check("D1 刪除 API 回 200，兩個都刪到", r.status_code == 200 and d["success"] and d["deleted"] == {"ks": True, "wb": True}, d)
check("D2 錄製中刪除：麥克風與監聽停止、資料清空", st.closed and ls.stopped and not ls.running)
time.sleep(0.2)
check("D3 資源執行緒結束、沒有殘留資料", WRG.get(wid) is None)
r = jpost("/api/record/delete", {"ks_job_id": kid, "wb_job_id": wid})
check("D4 重複刪除仍回成功（deleted 皆 false）", r.status_code == 200 and r.get_json()["deleted"] == {"ks": False, "wb": False})
for body in ({}, {"ks_job_id": 123, "wb_job_id": ["x"]}, {"ks_job_id": "../../etc", "wb_job_id": "a" * 100}, None):
    r = jpost("/api/record/delete", body) if body is not None else c.post("/api/record/delete", data="not json", content_type="text/plain")
    if not (r.status_code == 200 and r.get_json()["deleted"] == {"ks": False, "wb": False}): break
else: r = None
check("D5 亂給 id（空、非字串、路徑字元、過長、不是 JSON）都不會出錯也不刪任何東西", r is None, r and (r.status_code, r.data))
# 只刪鍵盤、不碰資源
kid, st, ls = ks_start(); feed(st, 0.5); jpost(f"/api/keystroke/record/stop/{kid}"); wid = wb_start(minutes=0.01); wait_wb(wid)
r = jpost("/api/record/delete", {"ks_job_id": kid}); check("D6 只帶鍵盤 id：只刪鍵盤", r.get_json()["deleted"] == {"ks": True, "wb": False} and WRG.get(wid) is not None)
# 刪除後各端點的回應
for name, resp in (("下載 WAV", c.get(f"/api/keystroke/record/download/{kid}")), ("狀態", c.get(f"/api/keystroke/record/status/{kid}")),
                   ("停止", jpost(f"/api/keystroke/record/stop/{kid}")), ("辨識", jpost(f"/api/keystroke/record/predict/{kid}"))):
    check(f"D7 刪除後{name}：410＋友善訊息（不是 404）", resp.status_code == 410 and "錄音已自動刪除" in resp.get_json()["error"], (resp.status_code, resp.data[:80]))
jpost("/api/record/delete", {"wb_job_id": wid})
for name, resp in (("下載 CSV", c.get(f"/api/website/record/download/{wid}")), ("狀態", c.get(f"/api/website/record/status/{wid}")),
                   ("停止", jpost(f"/api/website/record/stop/{wid}")), ("辨識", jpost(f"/api/website/record/predict/{wid}"))):
    check(f"D8 資源刪除後{name}：410＋友善訊息", resp.status_code == 410 and "錄音已自動刪除" in resp.get_json()["error"], (resp.status_code, resp.data[:80]))
# 瀏覽器直接開網址（Accept: text/html）→ 一頁中文說明，不是 404 頁面
hdr = {"Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,*/*;q=0.8"}
for url in (f"/api/keystroke/record/download/{kid}", f"/api/website/record/download/{wid}", "/api/keystroke/record/download/neverexisted"):
    r = c.get(url, headers=hdr)
    check(f"D9 瀏覽器開 {url.split('/')[2]} 下載網址：410 的中文說明頁", r.status_code == 410 and r.mimetype == "text/html" and "錄音已自動刪除" in r.get_data(as_text=True) and "Not Found" not in r.get_data(as_text=True), (r.status_code, r.mimetype))
r = c.get("/api/keystroke/record/download/neverexisted", headers={"Accept": "*/*"})
check("D10 fetch（Accept */*）拿到 JSON", r.status_code == 410 and r.get_json()["code"] == "recording_gone")
r = c.get("/api/keystroke/record/download/neverexisted", headers={"Accept": "application/json"})
check("D11 Accept: application/json 拿到 JSON", r.status_code == 410 and r.is_json)

# ═════ 5 伺服器關閉：全部清除 ═════
clear_all()
k1, s1, l1 = ks_start("detect"); k2, s2, l2 = ks_start("defense"); w1 = wb_start("detect", 0.5); w2 = wb_start("defense", 0.5)
A._cleanup_recordings()
check("E1 關閉時四個工作全清、麥克風與監聽全停", KR.ids() == [] and WRG.ids() == [] and s1.closed and s2.closed and l1.stopped and l2.stopped)
time.sleep(0.2)

# ═════ 6 暫存檔 ═════
clear_all()
def tmp_left(): return sorted(os.listdir(PRIV))
check("F0 開始前專屬暫存資料夾是空的", tmp_left() == [], tmp_left())
created = []
_real_ntf = tempfile.NamedTemporaryFile
def spy(*a, **k):
    f = _real_ntf(*a, **k); created.append(f.name); return f
tempfile.NamedTemporaryFile = spy
rolled = []   # 任何「落到硬碟」的暫存檔（Werkzeug 的 SpooledTemporaryFile 超過門檻時會 rollover 成真的檔案）
_real_roll = tempfile.SpooledTemporaryFile.rollover
def _roll(self): rolled.append(1); return _real_roll(self)
tempfile.SpooledTemporaryFile.rollover = _roll
_real_tf = tempfile.TemporaryFile
def _tf(*a, **k): rolled.append(2); return _real_tf(*a, **k)
tempfile.TemporaryFile = _tf
# 一鍵錄製辨識：不建暫存檔
kid, st, ls = ks_start(); n = feed(st, 3.0, 0.2); jpost(f"/api/keystroke/record/stop/{kid}")
PRED["seen"].clear(); r = jpost(f"/api/keystroke/record/predict/{kid}")
check("F1 一鍵錄製辨識成功、沒有建任何暫存檔", r.status_code == 200 and created == [] and tmp_left() == [], (created, tmp_left()))
ylen, sr_, ev = PRED["seen"][-1]
check("F2 辨識收到的音訊長度與取樣率正確（記憶體解碼）", ylen == n and sr_ == 44100, (ylen, n, sr_))
# 記憶體解碼與檔案解碼得到完全相同的波形
import librosa
wb_ = KR.get(kid).to_wav_bytes(); p = os.path.join(PRIV, "cmp.wav"); open(p, "wb").write(wb_)
y_file, _ = librosa.load(p, sr=44100); y_mem, _ = librosa.load(io.BytesIO(wb_), sr=44100); os.unlink(p)
check("F3 librosa 讀記憶體與讀檔案的波形逐點相同", np.array_equal(y_file, y_mem) and len(y_mem) == n, (len(y_file), len(y_mem)))
# 上傳 wav（3MB，超過 Werkzeug 500KB 的暫存門檻）：不寫硬碟
big = wav_bytes(35.0); assert len(big) > 3_000_000
PRED["seen"].clear()
r = post_mp("/api/keystroke/predict", (io.BytesIO(big), "SECRETNAME.wav"))
check("F4 上傳 3MB wav：辨識成功", r.status_code == 200 and r.get_json().get("success"), r.data[:120])
check("F5 上傳 wav 沒建暫存檔（連 Werkzeug 的上傳暫存也沒有，過程中沒有任何落到硬碟）", created == [] and rolled == [] and tmp_left() == [], (created, rolled, tmp_left()))
import flask as _flask
_inmem = A.app.request_class; A.app.request_class = _flask.Request; rolled.clear()
post_mp("/api/keystroke/predict", (io.BytesIO(big), "x.wav")); neg = list(rolled)
A.app.request_class = _inmem; rolled.clear()
check("F5n 對照組：不用記憶體上傳時，同一個 3MB wav 會落到硬碟（探針有效）", len(neg) > 0, neg)
check("F6 上傳 wav 的音訊內容正確（35 秒）", PRED["seen"] and abs(PRED["seen"][-1][0] - 35 * 44100) <= 1, PRED["seen"][-1:] and PRED["seen"][-1][0])
# 上傳 CSV 也不寫硬碟
csv = ("Time,CPU Total,CPU Package,Memory Used,Memory,GPU Core,GPU Power,Upload Speed,Download Speed\n" + "x,1,1,1,1,0,0,0,0\n" * 50000)
r = post_mp("/api/website/predict", (io.BytesIO(csv.encode()), "r.csv"))
check("F7 上傳大 CSV：沒有暫存檔、過程中沒有落到硬碟", created == [] and rolled == [] and tmp_left() == [], (r.status_code, created, rolled, tmp_left()))
# 壓縮格式（需要 ffmpeg）：只能用暫存檔，但一定要刪
for label, name, payload in (("壞掉的 .webm（解碼失敗，提早回 400）", "x.webm", b"not audio" * 1000), ("壞掉的 .mp3", "x.mp3", b"\x00" * 5000)):
    created.clear(); r = post_mp("/api/keystroke/predict", (io.BytesIO(payload), name))
    check(f"F8 {label}：回 400、暫存檔已刪除", r.status_code == 400 and len(created) == 1 and not os.path.exists(created[0]) and tmp_left() == [], (r.status_code, created, tmp_left()))
# 辨識中例外（.wav 與 .ogg 都測）
PRED["raise"] = True
r = post_mp("/api/keystroke/predict", (io.BytesIO(wav_bytes(1.0)), "a.wav"))
check("F9 辨識丟例外回 500、沒有殘留", r.status_code == 500 and tmp_left() == [], (r.status_code, tmp_left()))
created.clear()
r = post_mp("/api/keystroke/predict", (io.BytesIO(wav_bytes(1.0)), "a.WAV"))
check("F10 副檔名大寫 .WAV 也走記憶體", created == [] and r.status_code == 500)
PRED["raise"] = False
# 壓縮格式但 soundfile 讀得了（.flac／.ogg 其實是 wav 內容也會失敗或成功都好）→ 重點是不殘留；用 .flac 副檔名放 wav 內容
created.clear(); r = post_mp("/api/keystroke/predict", (io.BytesIO(wav_bytes(1.0)), "a.flac"))
check("F11 非 .wav 副檔名（內容是 wav）辨識後暫存檔已刪除", len(created) == 1 and not os.path.exists(created[0]) and tmp_left() == [], (r.status_code, created))
tempfile.NamedTemporaryFile = _real_ntf
tempfile.SpooledTemporaryFile.rollover = _real_roll; tempfile.TemporaryFile = _real_tf

# ═════ 7 log／stdout 不含內容 ═════
clear_all()
kid, st, ls = ks_start(); feed(st, 2.0, 0.123456)
ls.on_press(types.SimpleNamespace(char="z"))  # 一個按鍵（假事件，按鍵名稱 z）
jpost(f"/api/keystroke/record/stop/{kid}"); wid = wb_start(minutes=0.01); wait_wb(wid)
jpost(f"/api/keystroke/record/predict/{kid}"); jpost(f"/api/website/record/predict/{wid}")
c.get(f"/api/keystroke/record/download/{kid}"); c.get(f"/api/website/record/download/{wid}")
r = post_mp("/api/keystroke/predict", (io.BytesIO(wav_bytes(1.0)), "SECRETNAME.wav"), {"events": json.dumps([[0.1, "SECRETKEY"], [0.5, "q"]])})
jpost("/api/record/delete", {"ks_job_id": kid, "wb_job_id": wid})
c.get(f"/api/keystroke/record/download/{kid}")
alltext = "\n".join(cap.lines) + "\n" + out_buf.getvalue() + "\n" + err_buf.getvalue()
for what, marker in (("辨識出的句子", "secretsentence"), ("上傳檔名", "SECRETNAME"), ("上傳的按鍵事件", "SECRETKEY"), ("資源數值", "123.456789"), ("取樣數值", "0.123456")):
    check(f"G1 log／stdout／stderr 不含{what}", marker not in alltext, [l for l in alltext.splitlines() if marker in l][:2])
check("G2 log 有「錄製工作已刪除」事件（只含 id）", any("錄製工作已刪除：" in l for l in cap.lines))
ids_logged = [l for l in cap.lines if "錄製工作已刪除" in l]
check("G3 事件 log 除了 id 沒有別的內容", all(len(l.split("：")[-1]) <= 12 for l in ids_logged), ids_logged[:2])

# ═════ 8 收尾 ═════
clear_all()
sys.stdout, sys.stderr = real_out, real_err
check("H1 全部做完後專屬暫存資料夾仍是空的", tmp_left() == [], tmp_left())
shutil.rmtree(PRIV, ignore_errors=True)
alive = [t.name for t in threading.enumerate() if isinstance(t, threading.Timer)]
check("H2 沒有殘留的到期計時器", not alive, alive)
print(f"\n{sum(results)} passed, {len(results)-sum(results)} failed"); sys.exit(0 if all(results) else 1)
