export function isModuleHash(path) {
  return typeof path === "string" && /^#\/[a-z][a-z/-]*(?:\/[\w.%~-]+)*(?:\?[^\r\n]*)?$/i.test(path);
}

export function markFamilyArrival(target, title, lang, scrollTarget = target) {
  if (!target || !title) return;
  const status = document.createElement("span");
  status.className = "family-arrival-status";
  status.setAttribute("role", "status");
  document.body.append(status);
  const oldTabIndex = target.getAttribute("tabindex");
  target.tabIndex = -1;
  target.setAttribute("data-hoard-arrived", "");
  scrollTarget.scrollIntoView({
    block: "center",
    behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "instant" : "smooth",
  });
  target.focus({ preventScroll: true });
  const announce = window.requestAnimationFrame(() => {
    status.textContent = lang === "es" ? "Abierto desde la familia: " + title : "Opened from the family: " + title;
  });
  const expire = () => target.removeAttribute("data-hoard-arrived");
  const timer = window.setTimeout(expire, 4000);
  return () => {
    window.clearTimeout(timer);
    window.cancelAnimationFrame(announce);
    expire();
    status.remove();
    if (oldTabIndex === null) target.removeAttribute("tabindex");
    else target.setAttribute("tabindex", oldTabIndex);
  };
}
