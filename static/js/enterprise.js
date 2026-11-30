// 商業方案頁的角色導覽、示範表單與 IT 管理後台（#85：儀表板示範，全部是示範資料，不存任何東西、不呼叫 API）。
(function () {
  "use strict";
  const page = document.getElementById("v-enterprise");
  if (!page) return;

  const $ = (id) => document.getElementById(id);
  const panel = page.closest(".panel");
  const header = document.querySelector("header.top");
  const nav = page.querySelector(".biz-nav");
  const track = nav.querySelector(".biz-nav-track");
  const roleLinks = [...track.querySelectorAll("a")].map((link) => ({
    link,
    section: $(link.hash.slice(1)),
  }));
  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
  let headerHeight = 0;
  let navHeight = 0;
  let active = null;
  let frame = 0;

  function measureOffsets() {
    if (!panel.classList.contains("active")) return;
    const inset = parseFloat(getComputedStyle(header).top) || 0;
    headerHeight = Math.ceil(header.getBoundingClientRect().height + inset);
    navHeight = Math.ceil(nav.getBoundingClientRect().height);
    page.style.setProperty("--biz-header-height", headerHeight + "px");
    page.style.setProperty("--biz-nav-height", navHeight + "px");
    scheduleHighlight();
  }

  function highlightRole() {
    frame = 0;
    if (!panel.classList.contains("active")) return;
    const line = headerHeight + navHeight + 20;
    let current = null;
    for (const { link, section } of roleLinks) {
      if (section.getBoundingClientRect().top <= line) current = link;
    }
    if (window.scrollY + window.innerHeight >= document.documentElement.scrollHeight - 2) {
      current = roleLinks.at(-1).link;
    }
    if (current === active) return;
    active?.removeAttribute("aria-current");
    active = current;
    if (!active) return;

    active.setAttribute("aria-current", "location");
    // 手機只移動導覽列內的橫向捲動位置。
    const trackBox = track.getBoundingClientRect();
    const linkBox = active.getBoundingClientRect();
    if (linkBox.right > trackBox.right) track.scrollLeft += linkBox.right - trackBox.right + 6;
    else if (linkBox.left < trackBox.left) track.scrollLeft += linkBox.left - trackBox.left - 6;
  }

  function scheduleHighlight() {
    if (!frame) frame = requestAnimationFrame(highlightRole);
  }

  function reveal(target, smooth = true) {
    measureOffsets();
    target.scrollIntoView({ behavior: smooth && !reducedMotion.matches ? "smooth" : "auto", block: "start" });
  }

  const form = $("contact-form");
  const roles = [...form.querySelectorAll('input[name="role"]')];
  const organization = $("f-co");
  const email = $("f-m");
  const need = $("f-need");
  const count = $("f-n");

  function setRole(value, fromLink = false) {
    for (const role of roles) role.checked = role.value === value;
    organization.required = value !== "me";
    $("biz-org-optional").hidden = organization.required;
    count.disabled = value !== "biz";
    $("biz-computer-count").hidden = count.disabled;
    if (fromLink || value !== "biz" || need.value !== "edu") need.value = value;
  }

  for (const role of roles) {
    role.addEventListener("change", () => setRole(role.value));
  }
  setRole(roles.find((role) => role.checked).value);
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    const hasEmail = /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.value.trim());
    const hasName = Boolean($("f-p").value.trim());
    const hasOrganization = !organization.required || Boolean(organization.value.trim());
    const message = $("f-msg");
    if (hasEmail && hasName && hasOrganization) {
      message.textContent = "已送出（示範版不會真的寄出資料）。";
    } else {
      message.textContent = organization.required
        ? "請填寫單位名稱、聯絡人與有效的 Email。"
        : "請填寫聯絡人與有效的 Email。";
    }
  });

  const consoleBox = $("ent-console");
  const toggle = $("ent-toggle");

  function setConsole(open) {
    consoleBox.hidden = !open;
    toggle.setAttribute("aria-expanded", String(open));
    toggle.textContent = open ? "收合後台構想 ↑" : "展開後台構想 ↓";
  }

  toggle.addEventListener("click", () => {
    const open = consoleBox.hidden;
    setConsole(open);
    if (open) {
      // 展開鈕在右欄、後台在兩欄下方：捲到後台開頭，焦點移到後台標題（讀屏會從標題開始念）。
      reveal(consoleBox);
      $("ent-title").focus({ preventScroll: true });
    }
  });
  $("ent-close").addEventListener("click", () => {
    setConsole(false);
    reveal(toggle);
    toggle.focus({ preventScroll: true });
  });

  // ── 後台儀表板（示範）：資料都是虛構的，只存在這個頁面的記憶體裡 ──
  const DEPT = { rd: "研發部", sa: "業務部", ad: "行政部" };
  const devices = [
    { id: "RD-PC-014", dept: "rd", a: true, b: true, seen: "2 分鐘前" },
    { id: "RD-PC-022", dept: "rd", a: true, b: false, seen: "5 分鐘前" },
    { id: "RD-NB-031", dept: "rd", a: true, b: true, seen: "1 分鐘前" },
    { id: "SA-NB-003", dept: "sa", a: false, b: false, seen: "12 分鐘前" },
    { id: "SA-NB-007", dept: "sa", a: true, b: true, seen: "3 天前", offline: true },
    { id: "SA-NB-011", dept: "sa", a: false, b: true, seen: "8 分鐘前" },
    { id: "AD-PC-002", dept: "ad", a: false, b: false, seen: "20 分鐘前" },
    { id: "AD-PC-005", dept: "ad", a: true, b: true, seen: "4 分鐘前" },
  ];
  let dept = "all";
  const statusLine = $("ent-status");
  const devBody = $("ent-dev-body");

  // 狀態訊息是後台右下角的浮動提示：不佔版面、約 3 秒後淡出（減少動態效果時直接出現與消失）；
  // 提示框本身一直在頁面上（role="status"），讀屏才讀得到文字的變化。
  let hideTimer = 0;
  let clearTimer = 0;
  function say(text) {
    clearTimeout(hideTimer);
    clearTimeout(clearTimer);
    // 先清空再寫入，同一句話連按兩次，讀屏也會再念一次。
    statusLine.textContent = "";
    statusLine.textContent = text;
    statusLine.classList.add("ent-show");
    hideTimer = setTimeout(() => {
      statusLine.classList.remove("ent-show");
      clearTimer = setTimeout(() => { statusLine.textContent = ""; }, reducedMotion.matches ? 0 : 400);
    }, 3000);
  }
  function node(tag, className, text) {
    const el = document.createElement(tag);
    if (className) el.className = className;
    if (text != null) el.textContent = text;
    return el;
  }
  function stateOf(d) {
    if (d.offline) return ["ent-st-idle", "離線"];
    if (d.a && d.b) return ["ok", "已防護"];
    if (d.a || d.b) return ["part", "部分防護"];
    return ["no", "未防護"];
  }
  function onOff(value) {
    return node("span", value ? "ent-on" : "ent-off", value ? "開啟" : "關閉");
  }
  function withSmall(parent, value, unit) {
    parent.textContent = "";
    parent.append(String(value));
    parent.append(node("small", "", unit));
  }

  function renderDashboard(flashId) {
    const rows = devices.filter((d) => dept === "all" || d.dept === dept);
    devBody.textContent = "";
    for (const d of rows) {
      const [cls, label] = stateOf(d);
      const tr = node("tr");
      if (d.id === flashId) tr.className = "ent-flash";
      const first = node("td", "ent-dev", d.id);
      first.append(node("small", "", DEPT[d.dept]));
      const st = node("td");
      st.append(node("span", "st " + cls, label));
      const act = node("td", "ent-act");
      if (!d.offline && !(d.a && d.b)) {
        const fix = node("button", "btn mini", "遠端開啟");
        fix.type = "button";
        fix.dataset.fix = d.id;
        act.append(fix);
      }
      const a = node("td"); a.append(onOff(d.a));
      const b = node("td"); b.append(onOff(d.b));
      tr.append(first, a, b, node("td", "ent-seen", d.seen), st, act);
      devBody.append(tr);
      if (d.id === flashId) { tr.tabIndex = -1; tr.focus({ preventScroll: true }); }
    }
    $("ent-dev-count").textContent = rows.length + " 台";

    const live = devices.filter((d) => !d.offline);
    const full = live.filter((d) => d.a && d.b).length;
    const none = live.filter((d) => !d.a && !d.b).length;
    const part = live.length - full - none;
    withSmall($("ent-k-cov"), full, "/ " + devices.length + " 台");
    $("ent-k-covbar").style.width = (full / devices.length * 100) + "%";
    withSmall($("ent-k-no"), none, "台");
    $("ent-k-nosub").textContent = part ? "另有 " + part + " 台部分防護" : "沒有部分防護的裝置";
    const offline = devices.length - live.length;
    $("ent-online").textContent = live.length + " 台在線・" + offline + " 台離線";
  }

  const volume = $("ent-p-vol");
  function syncVolume() {
    $("ent-p-volv").textContent = volume.value + "%";
    volume.style.setProperty("--ent-v", ((volume.value - volume.min) / (volume.max - volume.min) * 100) + "%");
  }
  volume.addEventListener("input", syncVolume);

  consoleBox.addEventListener("click", (event) => {
    const button = event.target.closest("button");
    if (!button) return;
    if (button.dataset.dept) {
      dept = button.dataset.dept;
      for (const other of button.parentNode.children) other.setAttribute("aria-pressed", String(other === button));
      renderDashboard();
    } else if (button.dataset.fix) {
      const device = devices.find((d) => d.id === button.dataset.fix);
      device.a = true; device.b = true; device.seen = "剛剛";
      renderDashboard(device.id);
      say("示範：已遠端開啟 " + device.id + " 的防禦 A、B。");
    } else if (button.closest(".ent-lvl")) {
      for (const other of button.parentNode.children) other.setAttribute("aria-pressed", String(other === button));
    } else if (button.getAttribute("role") === "switch") {
      button.setAttribute("aria-checked", String(button.getAttribute("aria-checked") !== "true"));
    } else if (button.id === "ent-export") {
      say("示範版不產生月報 PDF。");
    } else if (button.id === "ent-remind") {
      say("示範：已寄送提醒給 3 個部門中尚未完成的員工。");
    } else if (button.id === "ent-apply") {
      const online = devices.filter((d) => !d.offline).length;
      const offline = devices.length - online;
      say(offline
        ? "示範：政策已套用到 " + online + " 台在線裝置（離線的 " + offline + " 台會在下次連線時套用）。"
        : "示範：政策已套用到 " + online + " 台在線裝置。");
    }
  });
  renderDashboard();
  syncVolume();

  page.addEventListener("click", (event) => {
    if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    const link = event.target.closest('a[href^="#"]');
    const target = link && $(link.hash.slice(1));
    if (!target || !page.contains(target)) return;
    event.preventDefault();
    if (link.dataset.bizRole) setRole(link.dataset.bizRole, true);
    if (location.hash !== link.hash) history.pushState(null, "", link.hash);
    reveal(target);
  });

  function alignFromHash() {
    if (!panel.classList.contains("active")) return;
    const target = $(location.hash.slice(1));
    if (!target || !page.contains(target)) {
      measureOffsets();
      return;
    }
    if (target === consoleBox) setConsole(true);
    reveal(target, false);
  }

  window.addEventListener("hashchange", alignFromHash);
  window.addEventListener("scroll", scheduleHighlight, { passive: true });
  window.addEventListener("resize", measureOffsets);
  if (window.ResizeObserver) {
    const sizes = new ResizeObserver(measureOffsets);
    sizes.observe(header);
    sizes.observe(nav);
  }
  alignFromHash();
  // 初次載入時，讓頁首字型與高度確定後再校正深層連結的位置。
  const openingHash = location.hash;
  document.fonts?.ready.then(() => {
    if (location.hash === openingHash) alignFromHash();
  });
})();
