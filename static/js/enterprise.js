// 企業方案頁：意見表單。
// 企業版還在構想階段，表單不會把資料送到任何地方（沒有呼叫任何 API，也不存任何東西）。
(function () {
  "use strict";
  var send = document.getElementById("f-send");
  if (!send) return;
  send.addEventListener("click", function () {
    var v = function (id) { return (document.getElementById(id) || {}).value || ""; };
    var ok = v("f-co").trim() && v("f-p").trim() && /.+@.+\..+/.test(v("f-m"));
    document.getElementById("f-msg").textContent = ok
      ? "感謝你的意見！目前是構想階段，示範版不會真的送出資料。"
      : "請填寫單位名稱、聯絡人與有效的 Email。";
  });
})();
