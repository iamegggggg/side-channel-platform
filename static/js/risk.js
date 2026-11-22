// 風險等級與前後比較的規則（純函式，不碰畫面；node 也能載入來驗證）。
// 規則的來源與討論：#14 的留言與內文「風險等級規則」。重點：
//   - 只有「有正確答案」時才算得出字元正確率；沒有正確答案就不顯示任何百分比、等級是「無法評估」。
//   - 網站辨識沒有正確答案：只顯示模型判斷與「模型信心（不是正確率）」；使用者自己選了實際類別時，
//     才能顯示「猜中／猜錯」與「實際類別的信心」。網站不單獨分級。
//   - 字元正確率 = 1 − CER（Levenshtein），和後端 PDF 的 _char_acc 是同一個公式，頁面與 PDF 數字一致。
(function (root) {
  "use strict";

  // ── 示範門檻（畫面上要標「示範門檻」）──
  const THRESHOLDS = { high: 0.8, mid: 0.5 };   // ≥80% 高；50–80% 中；<50% 低
  const MIN_KEYS = 10;                          // 按鍵少於 10 下，正確率沒有參考價值
  const ACC_DELTA = 0.05;                       // 鍵盤：正確率變動 ≥ 5 個百分點才算有變化
  const SITE_DELTA = 0.10;                      // 網站：實際類別信心變動 ≥ 10 個百分點才算有變化

  const LEVELS = ["low", "mid", "high"];        // 由低到高，用來比較「降了一級」
  const LEVEL_TEXT = { high: "高", mid: "中", low: "低", unknown: "無法評估" };

  // 使用者可以選的網站類別：key 是後端 site.label / all_scores 用的顯示名稱（display_name 的結果）
  const SITES = [
    { key: "Chat", zh: "聊天" },
    { key: "Search", zh: "搜尋" },
    { key: "Video", zh: "影音" },
    { key: "Game", zh: "遊戲" },
  ];
  function siteZh(key) {
    const s = SITES.find((x) => x.key === key);
    return s ? s.zh : String(key);
  }

  // ── 字元正確率（與 app.py 的 _levenshtein / _char_acc 同一個定義）──
  function levenshtein(a, b) {
    const m = a.length, n = b.length;
    if (!m) return n;
    if (!n) return m;
    let prev = new Array(n + 1);
    for (let j = 0; j <= n; j++) prev[j] = j;
    for (let i = 1; i <= m; i++) {
      const cur = [i];
      for (let j = 1; j <= n; j++) {
        cur[j] = Math.min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
      }
      prev = cur;
    }
    return prev[n];
  }
  // 回傳 0–1；沒有參考答案（空字串）時回傳 null，絕不回傳假數字
  function charAccuracy(pred, ref) {
    ref = ref || "";
    if (!ref) return null;
    const d = levenshtein(Array.from(pred || ""), Array.from(ref));
    return Math.max(0, 1 - d / Array.from(ref).length);
  }
  const round4 = (x) => Math.round(x * 10000) / 10000;   // 避免 0.7999999 這種浮點誤差讓邊界判斷錯

  function levelOf(accuracy) {
    if (accuracy === null || accuracy === undefined || Number.isNaN(accuracy)) return "unknown";
    const a = round4(accuracy);
    if (a >= THRESHOLDS.high) return "high";
    if (a >= THRESHOLDS.mid) return "mid";
    return "low";
  }

  // 最終還原用哪個階段：語意校正有啟用就用它，否則用模糊修正，再不然用 CNN 原始結果
  function finalStage(ks) {
    if (ks.module3_enabled && typeof ks.corrected === "string") return { key: "corrected", text: ks.corrected };
    if (ks.module2_enabled && typeof ks.after_module2 === "string") return { key: "after_module2", text: ks.after_module2 };
    return { key: "raw_prediction", text: ks.raw_prediction || "" };
  }

  // ── 鍵盤：判斷是哪一種情況，並在情況 1 算出正確率與等級 ──
  //   kind: "none"（沒有資料）／"nogt"（沒有正確答案）／"few"（按鍵太少）／"gt"（有正確答案）
  function assessKeystroke(ks) {
    if (!ks) return { kind: "none", level: "unknown" };
    const stage = finalStage(ks);
    const base = { finalText: stage.text, stage: stage.key, warning: ks.warning || null };
    const total = Array.isArray(ks.details) ? ks.details.length : (ks.total || 0);
    const gt = typeof ks.ground_truth === "string" ? ks.ground_truth : "";
    if (!gt) return { ...base, kind: "nogt", total, level: "unknown" };
    if (total < MIN_KEYS) return { ...base, kind: "few", total, groundTruth: gt, level: "unknown" };
    const accuracy = charAccuracy(stage.text, gt);
    return { ...base, kind: "gt", total, groundTruth: gt, accuracy, level: levelOf(accuracy) };
  }

  // ── 網站：沒有正確答案，只在使用者自己選了實際類別時才有猜中／猜錯 ──
  //   actual：SITES 的 key（"Chat"…），或 null／"skip"（不想回答）
  function assessWebsite(wb, actual) {
    if (!wb || !wb.site) return null;
    const scores = wb.site.all_scores || {};
    const out = {
      label: wb.site.label,
      labelZh: siteZh(wb.site.label),
      modelConfidence: typeof wb.site.confidence === "number" ? wb.site.confidence : null,   // 模型信心，不是正確率
      scores: Object.keys(scores).map((k) => ({ key: k, zh: siteZh(k), score: scores[k] })),
      actual: null, actualZh: null, hit: null, actualConfidence: null,
    };
    if (actual && actual !== "skip" && SITES.some((s) => s.key === actual)) {
      out.actual = actual;
      out.actualZh = siteZh(actual);
      out.hit = wb.site.label === actual;
      out.actualConfidence = typeof scores[actual] === "number" ? scores[actual] : null;
    }
    return out;
  }

  // 整體風險等級：有鍵盤正確率（情況 1）就用鍵盤等級，沒有就「無法評估」（不拿網站編等級）
  function overallLevel(ksAssessment) {
    return ksAssessment && ksAssessment.kind === "gt" ? ksAssessment.level : "unknown";
  }

  // ── 前後比較（防禦前後）──
  //   status："down" 有效下降／"same" 差異不大／"up" 升高／"na" 無法比較（reason 說明原因）
  function compareKeystroke(before, after) {
    if (!before || !after || before.kind !== "gt" || after.kind !== "gt") {
      return { status: "na", reason: "兩次都要有正確答案才能比較字元正確率（建議兩次都用一鍵錄製）。" };
    }
    const dAcc = round4(after.accuracy) - round4(before.accuracy);
    const dTier = LEVELS.indexOf(after.level) - LEVELS.indexOf(before.level);
    const eps = 1e-9;
    let status = "same";
    if (dAcc <= -ACC_DELTA + eps || dTier < 0) status = "down";
    else if (dAcc >= ACC_DELTA - eps || dTier > 0) status = "up";
    return { status, deltaPoints: Math.round(dAcc * 1000) / 10, before: before.accuracy, after: after.accuracy,
             beforeLevel: before.level, afterLevel: after.level };
  }
  function compareWebsite(before, after) {
    if (!before || !after || !before.actual || !after.actual) {
      return { status: "na", reason: "兩次都要選「實際類別」才能比較（選「不想回答」就只比較模型的判斷）。" };
    }
    if (before.actual !== after.actual) {
      return { status: "na", reason: "兩次選的實際類別不一樣，無法比較。" };
    }
    const dConf = round4((after.actualConfidence || 0)) - round4((before.actualConfidence || 0));
    const eps = 1e-9;
    let status = "same";
    if ((before.hit && !after.hit) || dConf <= -SITE_DELTA + eps) status = "down";
    else if ((!before.hit && after.hit) || dConf >= SITE_DELTA - eps) status = "up";
    return { status, deltaPoints: Math.round(dConf * 1000) / 10, beforeHit: before.hit, afterHit: after.hit,
             beforeConfidence: before.actualConfidence, afterConfidence: after.actualConfidence };
  }

  // 顯示用：0–1 → "92.5%"（與後端 _fmt_pct 一樣一位小數）；null → "—"
  function fmtPct(x) {
    return typeof x === "number" && !Number.isNaN(x) ? (x * 100).toFixed(1) + "%" : "—";
  }

  const api = {
    THRESHOLDS, MIN_KEYS, ACC_DELTA, SITE_DELTA, LEVEL_TEXT, SITES,
    siteZh, levenshtein, charAccuracy, levelOf, finalStage,
    assessKeystroke, assessWebsite, overallLevel, compareKeystroke, compareWebsite, fmtPct,
  };
  root.SCA = root.SCA || {};
  root.SCA.risk = api;
  if (typeof module !== "undefined" && module.exports) module.exports = api;
})(typeof window !== "undefined" ? window : globalThis);
