// 結果畫面共用的片段：風險總覽（整體風險等級＋鍵盤聲洩漏＋使用行為洩漏）等。
// 偵測頁（第一次的結果）與防禦頁（再次檢測後的結果與前後比較）都用這裡，不要各寫一份。
// 風險等級、百分比的規則在 risk.js；這支只管組出畫面用的 HTML 字串。
(function () {
  "use strict";
  const R = window.SCA.risk;
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const IMG = (name) => `/static/img/pico/${name}.png`;
  const LV_CLASS = { high: "hi", mid: "mid", low: "lo" };
  const STATUS_TEXT = { down: "有效下降", same: "差異不大", up: "升高", na: "無法比較" };
  function verdictOf(cK, cW) {
    const s = [cK && cK.status, cW && cW.status].filter(Boolean);
    if (s.includes("down")) return "down";
    if (s.includes("up")) return "up";
    if (s.includes("same")) return "same";
    return "na";
  }
  const noAnswerReason = (a) => a.kind === "nogt" ? "這次沒有正確答案（沒有按鍵事件），算不出字元正確率"
    : a.kind === "few" ? `這次按鍵只有 ${a.total} 下（至少 ${R.MIN_KEYS} 下才計算正確率）`
    : "這次沒有打字聲資料";

  function overallPico(level, verdict, hasAfter) {
    if (hasAfter) return verdict === "down" ? "shield" : verdict === "na" ? "report" : "warn";
    return level === "unknown" ? "report" : level === "low" ? "shield" : "warn";
  }
  function tilesHtml(shown, an, showingAfter, opts) {
    // opts.note === false：不寫「等級門檻」說明（偵測頁的結果卡已經有，不重複）
    const showNote = !opts || opts.note !== false;
    an = an || {};
    const A = shown.A, W = shown.W, level = R.overallLevel(A);
    const was = (txt) => (showingAfter ? `<span class="rk-was">${txt}</span>` : "");
    // 鍵盤
    let t1;
    if (A.kind === "gt") {
      t1 = `<div class="rk"><div class="rk-h"><span>鍵盤聲洩漏</span><span class="pill ${LV_CLASS[level]}">${R.LEVEL_TEXT[level]}</span></div>` +
        `<p class="rk-t">打字內容被還原 <b>${esc(R.fmtPct(A.accuracy))}</b>（字元正確率，對照你實際打的）。</p>` +
        was(an.cK && an.cK.status !== "na" ? `未防禦時 ${esc(R.fmtPct(an.cK.before))}・${STATUS_TEXT[an.cK.status]}` : "") + "</div>";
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
      let wasTxt = "";
      if (showingAfter && an.cW && an.cW.status !== "na") wasTxt = `未防禦時：${an.cW.beforeHit ? "猜中" : "猜錯"}、實際類別信心 ${esc(R.fmtPct(an.cW.beforeConfidence))}・${STATUS_TEXT[an.cW.status]}`;
      t2 = `<div class="rk"><div class="rk-h"><span>使用行為洩漏</span><span class="pill">不單獨分級</span></div><p class="rk-t">${body}</p>${was(wasTxt)}</div>`;
    }
    const pico = overallPico(level, showingAfter ? verdictOf(an.cK, an.cW) : null, showingAfter);
    const lv = level === "unknown" ? "na" : LV_CLASS[level];
    const big = level === "unknown" ? "無法評估" : R.LEVEL_TEXT[level];
    const t3 = `<div class="rk lvl ${lv}"><img class="rk-pico" src="${IMG(pico)}" alt=""><span style="font-weight:700">整體風險等級</span><span class="big">${big}</span>` +
      (!showNote ? "" : level === "unknown" ? '<p class="rk-note">沒有正確答案時算不出風險等級；網站辨識不單獨分級。</p>'
        : `<p class="rk-note">等級門檻（示範門檻）：字元正確率 ≥ ${R.THRESHOLDS.high * 100}% 為高、${R.THRESHOLDS.mid * 100}–${R.THRESHOLDS.high * 100}% 為中、< ${R.THRESHOLDS.mid * 100}% 為低。</p>`) + "</div>";
    return `<div class="rk-grid">${t3}${t1}${t2}</div>`;
  }
  window.SCA.results = { IMG, STATUS_TEXT, verdictOf, noAnswerReason, overallPico, tilesHtml };
})();
