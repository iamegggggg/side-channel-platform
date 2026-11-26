// 結果畫面共用的片段：風險總覽（整體風險等級＋鍵盤聲洩漏＋使用行為洩漏）等。
// 偵測頁（這次偵測的結果）與防禦頁（這次檢測的結果）都用這裡，不要各寫一份。兩頁各顯示自己的結果，沒有比較。
// 風險等級、百分比的規則在 risk.js；這支只管組出畫面用的 HTML 字串。
(function () {
  "use strict";
  const R = window.SCA.risk;
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const IMG = (name) => `/static/img/pico/${name}.png`;
  const LV_CLASS = { high: "hi", mid: "mid", low: "lo" };
  const noAnswerReason = (a) => a.kind === "nogt" ? "這次沒有正確答案（沒有按鍵事件），算不出字元正確率"
    : a.kind === "few" ? `這次按鍵只有 ${a.total} 下（至少 ${R.MIN_KEYS} 下才計算正確率）`
    : "這次沒有打字聲資料";

  function overallPico(level) {
    return level === "unknown" ? "report" : level === "low" ? "shield" : "warn";
  }
  function tilesHtml(shown, opts) {
    // opts.note === false：不寫「等級門檻」說明（偵測頁的結果卡已經有，不重複）
    const showNote = !opts || opts.note !== false;
    const A = shown.A, W = shown.W, level = R.overallLevel(A);
    // 鍵盤
    let t1;
    if (A.kind === "gt") {
      t1 = `<div class="rk"><div class="rk-h"><span>鍵盤聲洩漏</span><span class="pill ${LV_CLASS[level]}">${R.LEVEL_TEXT[level]}</span></div>` +
        `<p class="rk-t">打字內容被還原 <b>${esc(R.fmtPct(A.accuracy))}</b>（字元正確率，對照你實際打的）。</p></div>`;
    } else {
      t1 = `<div class="rk"><div class="rk-h"><span>鍵盤聲洩漏</span><span class="pill">${A.kind === "none" ? "無資料" : "無法評估"}</span></div>` +
        `<p class="rk-t">${A.kind === "none" ? "這次沒有打字聲資料。" : esc(noAnswerReason(A)) + "，只顯示還原出的句子。"}</p></div>`;
    }
    // 網站（不單獨分級）
    let t2;
    if (!W) t2 = '<div class="rk"><div class="rk-h"><span>使用行為洩漏</span><span class="pill">無資料</span></div><p class="rk-t">這次沒有系統資源資料。</p></div>';
    else {
      const body = W.actual
        ? `判斷你正在用<b>「${esc(W.labelZh)}」</b>；你選的是「${esc(W.actualZh)}」：<b>${W.hit ? "猜中" : "猜錯"}</b>，實際類別信心 <b>${esc(R.fmtPct(W.actualConfidence))}</b>。`
        : `判斷你正在用<b>「${esc(W.labelZh)}」</b>（模型信心 <b>${esc(R.fmtPct(W.modelConfidence))}</b>，不是正確率）。`;
      t2 = `<div class="rk"><div class="rk-h"><span>使用行為洩漏</span><span class="pill">不單獨分級</span></div><p class="rk-t">${body}</p></div>`;
    }
    const pico = overallPico(level);
    const lv = level === "unknown" ? "na" : LV_CLASS[level];
    const big = level === "unknown" ? "無法評估" : R.LEVEL_TEXT[level];
    const t3 = `<div class="rk lvl ${lv}"><img class="rk-pico" src="${IMG(pico)}" alt=""><span style="font-weight:700">整體風險等級</span><span class="big">${big}</span>` +
      (!showNote ? "" : level === "unknown" ? '<p class="rk-note">沒有正確答案時算不出風險等級；網站辨識不單獨分級。</p>'
        : `<p class="rk-note">等級門檻（示範門檻）：字元正確率 ≥ ${R.THRESHOLDS.high * 100}% 為高、${R.THRESHOLDS.mid * 100}–${R.THRESHOLDS.high * 100}% 為中、< ${R.THRESHOLDS.mid * 100}% 為低。</p>`) + "</div>";
    return `<div class="rk-grid">${t3}${t1}${t2}</div>`;
  }
  window.SCA.results = { IMG, noAnswerReason, overallPico, tilesHtml };
})();
