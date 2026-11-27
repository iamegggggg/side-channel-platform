// 偵測頁與防禦頁共用的鍵盤、網站風險呈現。
// 偵測頁（這次偵測的結果）與防禦頁（這次檢測的結果）都用這裡，不要各寫一份。兩頁各顯示自己的結果，沒有比較。
// 風險等級、百分比的規則在 risk.js；這支只管組出畫面用的 HTML 字串。
(function () {
  "use strict";
  const R = window.SCA.risk;
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const IMG = (name) => `/static/img/pico/${name}.png`;
  const LV_CLASS = { high: "hi", mid: "mid", low: "lo", unknown: "na" };
  const PICO = { high: "warn", mid: "warn", low: "shield", unknown: "report" };
  const noAnswerReason = (a) => a.kind === "nogt" ? "這次沒有正確答案（沒有按鍵事件），算不出字元正確率"
    : a.kind === "few" ? `這次按鍵只有 ${a.total} 下（至少 ${R.MIN_KEYS} 下才計算正確率）`
    : "這次沒有打字聲資料";

  // 共用單張表情的地方只取圖檔，兩個模組的等級仍各自顯示。
  function picoForResults({ A, W }) {
    const faces = [PICO[A.level], PICO[W?.level ?? "unknown"]];
    if (faces.includes("warn")) return "warn";
    if (faces.includes("shield")) return "shield";
    return "report";
  }

  function websiteBasis(w) {
    if (!w) return "這次沒有系統資源資料。";
    if (!w.actual) return "選擇實際類別後才能評估。";
    if (w.actualConfidence === null) return `沒有「${w.actualZh}」的模型信心。`;
    return `「${w.actualZh}」的模型信心（不是正確率） ${R.fmtPct(w.actualConfidence)}（${w.hit ? "猜中" : "猜錯"}）。`;
  }

  function modules({ A, W }) {
    return [
      {
        name: "鍵盤聲學風險",
        level: A.level,
        basis: A.kind === "gt" ? `字元正確率 ${R.fmtPct(A.accuracy)}（對照實際輸入）。` : `${noAnswerReason(A)}。`,
      },
      { name: "網站辨識風險", level: W?.level ?? "unknown", basis: websiteBasis(W) },
    ];
  }

  function summaryHtml(shown, showBasis = false) {
    return modules(shown).map(({ name, level, basis }) =>
      `<div><span class="result-risk-name">${name}</span> <span class="pill ${LV_CLASS[level]}">${R.LEVEL_TEXT[level]}</span>` +
      (showBasis ? `<p class="muted">${esc(basis)}</p>` : "") + "</div>"
    ).join("");
  }

  const high = R.THRESHOLDS.high * 100;
  const mid = R.THRESHOLDS.mid * 100;
  const thresholds = `示範門檻：高 ≥ ${high}%，中 ≥ ${mid}% 且 < ${high}%，低 < ${mid}%。`;

  function tilesHtml(shown) {
    const tiles = modules(shown).map(({ name, level, basis }) =>
      `<article class="rk lvl ${LV_CLASS[level]}">` +
      `<div class="rk-top"><div><h3>${name}</h3><div class="big">${R.LEVEL_TEXT[level]}</div></div>` +
      `<img class="rk-pico" src="${IMG(PICO[level])}" alt=""></div>` +
      `<p class="rk-t">${esc(basis)}</p><p class="rk-note">${esc(thresholds)}</p></article>`
    );
    return `<div class="rk-grid">${tiles.join("")}</div>`;
  }
  window.SCA.results = { IMG, noAnswerReason, picoForResults, summaryHtml, tilesHtml };
})();
