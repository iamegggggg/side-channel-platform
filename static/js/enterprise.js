// 商業方案頁的角色導覽、示範表單與 IT 管理後台。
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
    if (open) reveal(consoleBox);
  });
  $("ent-close").addEventListener("click", () => {
    setConsole(false);
    reveal(toggle);
    toggle.focus({ preventScroll: true });
  });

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
