// Native CSS handles ordinary anchors. This offset also follows positioned
// references later in the document and browsers without CSS anchor functions.
(() => {
  let frame = 0;
  const watched = new Set();
  const observer = new ResizeObserver(schedule);
  function schedule() {
    if (!frame) frame = requestAnimationFrame(update);
  }
  function update() {
    frame = 0;
    const visible = new Set();
    for (const element of document.querySelectorAll("[data-canvas-anchor]")) {
      const selector = element.dataset.canvasAnchor;
      let target;
      try {
        target = document.querySelector(selector);
      } catch {
        continue;
      }
      const edge = element.dataset.canvasEdge;
      if (!target || target === element || !["left", "right", "top", "bottom"].includes(edge)) continue;
      visible.add(element);
      visible.add(target);
      const vertical = edge === "top" || edge === "bottom";
      const far = edge === "bottom" || edge === "right";
      const parent = element.offsetParent || document.documentElement;
      const rect = element.getBoundingClientRect();
      const p = parent.getBoundingClientRect();
      const parentSize = vertical ? parent.offsetHeight : parent.offsetWidth;
      const scale = (parentSize && (vertical ? p.height : p.width) / parentSize) || 1;
      const delta = (target.getBoundingClientRect()[edge] - rect[edge]) / scale;
      if (Math.abs(delta) < 0.25) continue;
      let current = parseFloat(getComputedStyle(element)[edge]);
      if (!Number.isFinite(current)) {
        const offset = vertical ? element.offsetTop : element.offsetLeft;
        const size = vertical ? element.offsetHeight : element.offsetWidth;
        current = far ? (vertical ? parent.clientHeight : parent.clientWidth) - offset - size : offset;
      }
      element.style.setProperty("--canvas-anchor-offset", current + (far ? -delta : delta) + "px");
    }
    for (const node of watched)
      if (!visible.has(node)) {
        observer.unobserve(node);
        watched.delete(node);
      }
    for (const node of visible)
      if (!watched.has(node)) {
        observer.observe(node);
        watched.add(node);
      }
  }
  new MutationObserver(schedule).observe(document.documentElement, {
    subtree: true,
    childList: true,
    attributes: true,
    attributeFilter: ["style", "class", "data-canvas-anchor", "data-canvas-edge", "hidden"],
  });
  addEventListener("resize", schedule);
  addEventListener("scroll", schedule, true);
  document.fonts?.addEventListener("loadingdone", schedule);
  schedule();
})();
