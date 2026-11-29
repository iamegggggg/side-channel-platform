// static/js/risk.js 的風險等級規則（純函式，不需要瀏覽器）。用法：node tests/test_risk.js
const path = require("path");
const root = path.resolve(__dirname, "..");
const R = require(path.join(root, "static/js/risk.js"));
let fail = 0, pass = 0;
const eq = (name, got, want) => {
  const ok = JSON.stringify(got) === JSON.stringify(want);
  if (ok) pass++; else { fail++; console.log("FAIL", name, "got", JSON.stringify(got), "want", JSON.stringify(want)); }
};

// ── 2. 等級邊界 ──
eq("100%→高", R.levelOf(1), "high");
eq("80%→高（含）", R.levelOf(0.8), "high");
eq("79.99%→中", R.levelOf(0.7999), "mid");
eq("浮點 1-0.2 剛好 80%→高", R.levelOf(1 - 2 / 10), "high");
eq("50%→中（含）", R.levelOf(0.5), "mid");
eq("49.99%→低", R.levelOf(0.4999), "low");
eq("0%→低", R.levelOf(0), "low");
eq("null→unknown", R.levelOf(null), "unknown");

// ── 3. 正確率 ──
eq("相同→1", R.charAccuracy("hello", "hello"), 1);
eq("一字錯→0.8", R.charAccuracy("hallo", "hello"), 0.8);
eq("沒有答案→null（不是0）", R.charAccuracy("hello", ""), null);
eq("預測是空字串→0", R.charAccuracy("", "hello"), 0);
eq("中文", R.charAccuracy("你好嗎", "你好啊"), 2 / 3);

// ── 4. 鍵盤情況 ──
const ks = (o) => Object.assign({ module2_enabled: true, module3_enabled: true, raw_prediction: "hxllo", after_module2: "hallo", corrected: "hello", total: 10, details: new Array(10).fill({}) }, o);
eq("無資料→none", R.assessKeystroke(null).kind, "none");
eq("沒有 ground_truth→nogt", R.assessKeystroke(ks({})).kind, "nogt");
eq("nogt 不帶任何數字", "accuracy" in R.assessKeystroke(ks({})), false);
eq("nogt 等級是 unknown", R.assessKeystroke(ks({})).level, "unknown");
eq("nogt 帶 warning", R.assessKeystroke(ks({ warning: "沒攔到" })).warning, "沒攔到");
eq("有答案但 9 下→few", R.assessKeystroke(ks({ ground_truth: "hello", details: new Array(9).fill({}) })).kind, "few");
eq("few 沒有 accuracy", "accuracy" in R.assessKeystroke(ks({ ground_truth: "hello", details: new Array(9).fill({}) })), false);
eq("剛好 10 下→gt", R.assessKeystroke(ks({ ground_truth: "hello" })).kind, "gt");
const g = R.assessKeystroke(ks({ ground_truth: "hello" }));
eq("gt 用語意校正階段→100%→高", [g.stage, g.accuracy, g.level], ["corrected", 1, "high"]);
const g2 = R.assessKeystroke(ks({ ground_truth: "hello", module3_enabled: false }));
eq("沒啟用語意校正→用模糊修正 hallo→80%→高", [g2.stage, g2.accuracy, g2.level], ["after_module2", 0.8, "high"]);
const g3 = R.assessKeystroke(ks({ ground_truth: "hello", module3_enabled: false, module2_enabled: false }));
eq("都沒啟用→用 CNN 原始 hxllo→80%", [g3.stage, g3.accuracy], ["raw_prediction", 0.8]);

// ── 5. 網站 ──
const wb = (label, scores) => ({ site: { label, confidence: scores[label], all_scores: scores } });
const W = wb("Game", { Search: 0.1, Video: 0.1, Chat: 0.2, Game: 0.6 });
const w0 = R.assessWebsite(W, null);
eq("沒選類別：只有判斷與模型信心", [w0.labelZh, w0.modelConfidence, w0.actual, w0.hit, w0.actualConfidence], ["遊戲", 0.6, null, null, null]);
eq("選不想回答：同上", R.assessWebsite(W, "skip").hit, null);
const w1 = R.assessWebsite(W, "Chat");
eq("選聊天→猜錯、實際類別信心 0.2", [w1.hit, w1.actualConfidence, w1.actualZh], [false, 0.2, "聊天"]);
eq("選遊戲→猜中、實際類別信心 0.6", [R.assessWebsite(W, "Game").hit, R.assessWebsite(W, "Game").actualConfidence], [true, 0.6]);
eq("亂選的類別被忽略", R.assessWebsite(W, "Netflix").actual, null);
eq("沒資料→null", R.assessWebsite(null, "Chat"), null);
eq("網站依「實際類別的模型信心」分級：沒選→無法評估、選聊天(0.2)→低、選遊戲(0.6)→中", [w0.level, w1.level, R.assessWebsite(W, "Game").level], ["unknown", "low", "mid"]);
eq("沒選類別時 actualConfidence 是 null（不顯示假數字）", w0.actualConfidence, null);

// ── 6. 沒有前後比較（#52：平台不比較使用者的輸入）──
eq("compareKeystroke／compareWebsite 已移除", [typeof R.compareKeystroke, typeof R.compareWebsite], ["undefined", "undefined"]);
eq("有效下降的門檻常數已移除", [typeof R.ACC_DELTA, typeof R.SITE_DELTA], ["undefined", "undefined"]);

// ── 8. 顯示 ──
eq("fmtPct", R.fmtPct(0.9246), "92.5%");
eq("fmtPct null", R.fmtPct(null), "—");
eq("LEVEL_TEXT", [R.LEVEL_TEXT.high, R.LEVEL_TEXT.mid, R.LEVEL_TEXT.low, R.LEVEL_TEXT.unknown], ["高", "中", "低", "無法評估"]);
eq("門檻常數", [R.THRESHOLDS.high, R.THRESHOLDS.mid, R.MIN_KEYS], [0.8, 0.5, 10]);
eq("沒有整體等級（鍵盤與網站各自評估，#61）", typeof R.overallLevel, "undefined");

console.log(`\n${pass} passed, ${fail} failed`);
process.exit(fail ? 1 : 0);
