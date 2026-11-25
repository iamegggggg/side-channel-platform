// 首頁：新聞與論文的篩選與「看更多」。
// 卡片直接寫在 templates/index.html，依年份由新到舊；前 8 張之後的卡片帶 data-more。
// 「全部」預設只顯示前 8 張，按「看更多」展開其餘；選「新聞」或「論文」時顯示該類全部（不需要看更多）。
(function () {
"use strict";
var $$ = function (s) { return [].slice.call(document.querySelectorAll(s)); };
var filter = "all", open = false;
var more = document.getElementById("nf-more");

function apply() {
  $$("#nf-list .paper").forEach(function (c) {
    var show = filter === "all" ? (open || !c.hasAttribute("data-more")) : c.getAttribute("data-k") === filter;
    c.hidden = !show;
  });
  if (more) {
    more.parentNode.hidden = filter !== "all";
    more.textContent = open ? "收起" : "看更多";
    more.setAttribute("aria-expanded", open ? "true" : "false");
  }
}

$$(".nf button").forEach(function (btn) {
  btn.addEventListener("click", function () {
    $$(".nf button").forEach(function (x) { x.classList.toggle("on", x === btn); });
    filter = btn.getAttribute("data-f");
    apply();
  });
});
if (more) more.addEventListener("click", function () { open = !open; apply(); });
apply();
})();
