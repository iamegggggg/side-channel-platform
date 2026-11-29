// 用假的 fetch／sessionStorage 在 node 裡驗證 engine.js 的流程（不碰真的伺服器）
const path = require("path");
const root = path.resolve(__dirname, "..");
const calls = [];
let script = {};
const mem = {}, lmem = {};
let writes = 0;   // 任何寫入瀏覽器儲存的動作都算（engine.js 不該寫）
mem["sca.state.v1"] = '{"before":{"ks":{"corrected":"LEGACY"}}}'; lmem["sca.state.v1"] = "{}";   // 舊版留下的資料
globalThis.sessionStorage = { getItem: (k) => (k in mem ? mem[k] : null), setItem: (k, v) => { writes++; mem[k] = String(v); }, removeItem: (k) => { delete mem[k]; } };
globalThis.localStorage = { getItem: (k) => (k in lmem ? lmem[k] : null), setItem: (k, v) => { writes++; lmem[k] = String(v); }, removeItem: (k) => { delete lmem[k]; } };
globalThis.fetch = async (url, init) => {
  calls.push((init && init.method || "GET") + " " + url);
  const r = script[url];
  if (r === "throw") throw new Error("network down");
  if (r === "html") return { status: 502, json: async () => { throw new Error("not json"); } };
  if (typeof r === "function") return { status: 200, json: async () => r() };
  return { status: 200, json: async () => r };
};
require(path.join(root, "static/js/engine.js"));
const E = globalThis.SCA.engine, S = globalThis.SCA.store;
let pass = 0, fail = 0;
const eq = (n, g, w) => { const ok = JSON.stringify(g) === JSON.stringify(w); ok ? pass++ : (fail++, console.log("FAIL", n, JSON.stringify(g), "want", JSON.stringify(w))); };

(async () => {
  // 上傳辨識：成功／後端回 success:false／網路失敗／回不是 JSON
  script["/api/keystroke/predict"] = { success: true, total: 3, corrected: "abc" };
  const f = new Blob(["x"]); f.name = "a.wav";
  let r = await E.predictKeystrokeFile(f, "[[0.1,\"a\"]]");
  eq("鍵盤上傳成功", [r.ok, r.data.corrected], [true, "abc"]);
  script["/api/keystroke/predict"] = { success: false, error: "無法解碼" };
  r = await E.predictKeystrokeFile(f, null);
  eq("後端回錯誤→ok:false 帶訊息", [r.ok, r.error], [false, "無法解碼"]);
  script["/api/website/predict"] = "throw";
  r = await E.predictWebsiteFile(f);
  eq("網路失敗", [r.ok, r.error], [false, "請求失敗：network down"]);
  script["/api/website/predict"] = "html";
  r = await E.predictWebsiteFile(f);
  eq("回非 JSON", [r.ok, r.error], [false, "伺服器回應 502"]);

  // 一鍵錄製：兩邊都成功
  script["/api/keystroke/record/start"] = { success: true, job_id: "k1" };
  script["/api/website/record/start"] = { success: true, job_id: "w1" };
  let s = await E.startRecording(1);
  eq("兩邊啟動", [s.micOk, s.resOk, s.session.ksJobId, s.session.wbJobId, s.session.minutes], [true, true, "k1", "w1", 1]);
  // 只有麥克風失敗
  script["/api/keystroke/record/start"] = { success: false, error: "找不到麥克風" };
  s = await E.startRecording(2);
  eq("麥克風失敗、資源成功", [s.micOk, s.resOk, s.errors.ks, s.session.ksJobId, s.session.wbJobId], [false, true, "找不到麥克風", null, "w1"]);
  // 兩邊都失敗
  script["/api/website/record/start"] = { success: false, error: "缺套件" };
  s = await E.startRecording(1);
  eq("兩邊都失敗", [s.micOk, s.resOk, s.errors], [false, false, { ks: "找不到麥克風", wb: "缺套件" }]);

  // 停止、輪詢、辨識
  script["/api/keystroke/record/start"] = { success: true, job_id: "k1" };
  script["/api/website/record/start"] = { success: true, job_id: "w1" };
  s = await E.startRecording(1);
  calls.length = 0;
  await E.stopRecording(s.session);
  eq("停止會呼叫兩邊", calls.sort(), ["POST /api/keystroke/record/stop/k1", "POST /api/website/record/stop/w1"]);

  let n = 0;
  script["/api/website/record/status/w1"] = () => (++n < 2 ? { success: true, status: "recording" } : { success: true, status: "stopped" });
  const t0 = Date.now();
  const w = await E.waitResourceDone(s.session);
  eq("輪詢到 stopped 為止（至少一次重試）", [w, n >= 2, Date.now() - t0 >= 1000], [{}, true, true]);
  script["/api/website/record/status/w1"] = { success: true, status: "error", error: "取樣失敗" };
  eq("輪詢遇到 error", await E.waitResourceDone(s.session), { error: "取樣失敗" });
  eq("沒有資源工作→直接結束", await E.waitResourceDone({ wbJobId: null }), {});

  script["/api/keystroke/record/predict/k1"] = { success: true, total: 12, ground_truth: "hello world", corrected: "hello world" };
  script["/api/website/record/predict/w1"] = { success: true, site: { label: "Chat", confidence: 0.8, all_scores: { Chat: 0.8 } } };
  const events = [];
  const a = await E.analyzeRecording(s.session, { onStart: (k) => events.push("start:" + k), onDone: (k, r) => events.push("done:" + k + ":" + r.ok) });
  eq("辨識結果帶 jobId", [a.ks.ok, a.ks.data.jobId, a.wb.ok, a.wb.data.jobId], [true, "k1", true, "w1"]);
  eq("hooks 兩邊都被呼叫", events.sort(), ["done:ks:true", "done:wb:true", "start:ks", "start:wb"]);
  // 一邊沒有錄製工作
  const a2 = await E.analyzeRecording({ ksJobId: "k1", wbJobId: null }, {});
  eq("沒有資源工作→wb 是 null", [a2.ks.ok, a2.wb], [true, null]);
  // 一邊失敗
  script["/api/website/record/predict/w1"] = { success: false, error: "錄到的資料只有 20 秒，至少需要 60 秒" };
  const a3 = await E.analyzeRecording(s.session, {});
  eq("單邊失敗不影響另一邊", [a3.ks.ok, a3.wb.ok, a3.wb.error], [true, false, "錄到的資料只有 20 秒，至少需要 60 秒"]);

  // 結果不保存（#52）
  eq("SCA.store 已移除", S, undefined);
  eq("載入時刪除舊版的 sca.state.v1（sessionStorage 與 localStorage）", ["sca.state.v1" in mem, "sca.state.v1" in lmem], [false, false]);
  eq("整段流程沒有寫入任何瀏覽器儲存", writes, 0);
  eq("reportSite：只接受四個類別", [E.reportSite("Chat"), E.reportSite("Game"), E.reportSite("skip"), E.reportSite(null), E.reportSite("<b>"), E.reportSite(undefined)], ["Chat", "Game", null, null, null, null]);
  script["/api/report/pdf"] = { success: false, error: "沒有可輸出的辨識結果" };
  let msg = null; try { await E.downloadReportPdf({ kind: "detect" }, "x.pdf"); } catch (e) { msg = e.message; }
  eq("downloadReportPdf：伺服器回錯誤 → 丟出帶訊息的錯誤", msg, "沒有可輸出的辨識結果");
  eq("downloadReportPdf：POST 到 /api/report/pdf", calls[calls.length - 1], "POST /api/report/pdf");

  console.log(`\n${pass} passed, ${fail} failed`);
  process.exit(fail ? 1 : 0);
})();
