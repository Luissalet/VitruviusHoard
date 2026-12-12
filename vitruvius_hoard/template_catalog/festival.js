// Read the edited programme itself, including changes made on the canvas.
(() => {
  const days = [...document.querySelectorAll(".day")];
  const filters = [...document.querySelectorAll("button[data-day]")];
  const shows = days.flatMap(day => [...day.querySelectorAll("article")]);
  const download = document.getElementById("download");
  const text = (node, selector) => node.querySelector(selector)?.textContent.trim() || "";
  const dayOf = show => show.closest(".day");
  const artist = show => text(show, "h4");
  const label = show => text(dayOf(show), "h3");
  const time = show => text(show, ".slot");
  const status = document.getElementById("status");
  const hint = status?.textContent;
  const count = document.getElementById("count");
  const actions = new Map(shows.map(show => [show, text(show, ".pick span")]));
  const key = "lineup:" + location.pathname + ":" + shows.map(artist).join("|");
  const chosen = new Set();
  let view = "all";

  try {
    const ids = JSON.parse(sessionStorage.getItem(key));
    if (Array.isArray(ids)) shows.forEach(show => { if (ids.includes(show.id) && show.querySelector(".pick")) chosen.add(show); });
  } catch { /* Storage is optional in embedded previews. */ }

  function range(show) {
    const pair = [...show.querySelectorAll("time")].map(node => node.textContent.trim());
    if (pair.length === 2 && pair.every(s => /^([01]\d|2[0-3]):[0-5]\d$/.test(s)) && pair[0] < pair[1]) return pair;
    return null;
  }

  function conflict(show, route) {
    const span = range(show);
    if (!span) return "Revisa las horas de este concierto.";
    const others = route.filter(item => {
      if (item === show || dayOf(item) !== dayOf(show)) return false;
      const other = range(item);
      return other && span[0] < other[1] && other[0] < span[1];
    });
    return others.length ? "Coincide con " + others.map(artist).join(", ") + "." : "";
  }

  function schedule() {
    return shows.filter(show => chosen.has(show)).sort((a, b) =>
      days.indexOf(dayOf(a)) - days.indexOf(dayOf(b)) || time(a).localeCompare(time(b), "es"));
  }

  function refresh() {
    const route = schedule();
    const warnings = route.filter(show => conflict(show, route)).length;
    filters.forEach(button => button.setAttribute("aria-pressed", String(button.dataset.day === view)));
    for (const show of shows) {
      const picked = chosen.has(show);
      const button = show.querySelector(".pick");
      const warning = show.querySelector(".clash");
      show.hidden = view === "mine" ? !picked : view !== "all" && dayOf(show) !== days[Number(view)];
      button?.setAttribute("aria-pressed", String(picked));
      const action = button?.querySelector("span");
      if (action) action.textContent = picked ? "Quitar" : actions.get(show);
      if (warning) {
        warning.textContent = picked ? conflict(show, route) : "";
        warning.hidden = !warning.textContent;
      }
    }
    days.forEach(day => { day.hidden = !day.querySelector("article:not([hidden])"); });
    if (download) download.disabled = !route.length;
    if (count) count.textContent = route.length;
    if (status) status.textContent = route.length
      ? (route.length === 1 ? "1 concierto guardado." : route.length + " conciertos guardados.") +
        (warnings ? " Revisa los horarios señalados en Mi ruta." : "")
      : view === "mine" ? "Tu ruta está vacía. Elige Todo para añadir conciertos." : hint;
  }

  filters.forEach(button => button.addEventListener("click", () => {
    view = button.dataset.day;
    refresh();
  }));

  for (const show of shows) {
    show.querySelector(".pick")?.addEventListener("click", () => {
      const wasChosen = chosen.delete(show);
      if (!wasChosen) chosen.add(show);
      try { sessionStorage.setItem(key, JSON.stringify([...chosen].map(item => item.id))); }
      catch { /* Keep the route in memory for this page. */ }
      refresh();
      if (show.hidden) filters.find(button => button.dataset.day === "mine")?.focus();
    });
  }

  download?.addEventListener("click", () => {
    const route = schedule();
    if (!route.length) return;
    const lines = [text(document, "h1"), text(document, "#dates"), text(document, "#venue")];
    for (const show of route) {
      lines.push("", label(show) + " · " + time(show), artist(show) + " · " + text(show, ".stage"));
      const warning = conflict(show, route);
      if (warning) lines.push(warning);
    }
    const link = document.createElement("a");
    link.href = URL.createObjectURL(new Blob([lines.join("\n") + "\n"], { type: "text/plain;charset=utf-8" }));
    link.download = "mi-ruta.txt";
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 5000);
  });
  refresh();
})();
