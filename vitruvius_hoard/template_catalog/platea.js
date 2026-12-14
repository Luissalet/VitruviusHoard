(() => {
  "use strict";
  const $ = id => document.getElementById(id);
  const rows = "ABCDEFGH";
  const seats = Array.from($("seats").querySelectorAll(".seat"));
  const ids = new Set(seats.map(b => b.id));
  const priceBands = ["A–C", "D–F", "G–H"];
  const band = id => Math.floor(rows.indexOf(id[0]) / 3);
  const money = n => n + " €";
  let prices, shows;
  try {
    const data = JSON.parse($("platea-v1").textContent);
    prices = data.prices;
    const valid = Array.isArray(prices) && prices.length === 3 &&
      prices.every(p => Number.isInteger(p) && p >= 0 && p <= 9999) &&
      Array.isArray(data.performances) && data.performances.length > 0 && data.performances.length <= 8;
    if (!valid) throw new Error();
    const seen = new Set();
    shows = data.performances.map(({ label, taken }) => {
      if (typeof label !== "string" || !label.trim() || label.length > 48 || seen.has(label.trim())) throw new Error();
      seen.add(label.trim());
      const blocked = new Set(taken.trim().split(/\s+/).filter(Boolean));
      for (const id of blocked) if (!ids.has(id)) throw new Error();
      return { label: label.trim(), blocked, picks: [], past: [], future: [] };
    });
  } catch {
    $("status").textContent = "Revisa las funciones, las butacas ocupadas y los precios de platea-v1 en layout.html.";
    document.querySelectorAll("main button, main select").forEach(control => control.disabled = true);
    return;
  }

  let show = shows[0];
  const price = id => prices[band(id)];
  const total = () => show.picks.reduce((sum, id) => sum + price(id), 0);
  const place = id => rows.indexOf(id[0]) * 10 + Number(id.slice(1)) - 1;
  const ordered = picks => [...picks].sort((a, b) => place(a) - place(b));
  const MAX = 6;
  function paint(message = "") {
    for (const [index, button] of Array.from($("shows").children).entries()) {
      button.setAttribute("aria-pressed", String(shows[index] === show));
    }
    let focus = seats.find(b => b.tabIndex === 0 && !show.blocked.has(b.id));
    if (!focus) focus = seats.find(b => !show.blocked.has(b.id));
    for (const b of seats) {
      b.disabled = show.blocked.has(b.id);
      b.tabIndex = b === focus ? 0 : -1;
      b.setAttribute("aria-pressed", String(show.picks.includes(b.id)));
      b.title = b.id + " · " + (b.disabled ? "Ocupada" : money(price(b.id)));
      b.setAttribute("aria-label", "Fila " + b.id[0] + ", butaca " + b.id.slice(1) +
        ", " + (b.disabled ? "ocupada" : money(price(b.id))));
    }
    $("picks").replaceChildren(...show.picks.map(id => {
      const button = document.createElement("button");
      button.type = "button";
      button.textContent = id + "  ×";
      button.setAttribute("aria-label", "Quitar " + id + " · " + money(price(id)));
      button.title = "Quitar " + id + " · " + money(price(id));
      button.onclick = () => {
        const index = show.picks.indexOf(id);
        toggle(id);
        ($("picks").children[index] || $("picks").lastElementChild || $("undo")).focus();
      };
      return button;
    }));
    const n = show.picks.length;
    const free = seats.length - show.blocked.size;
    $("free").textContent = free ? free + " libres" : "Agotada";
    $("count").textContent = n + (n === 1 ? " butaca" : " butacas");
    $("total").textContent = money(total());
    $("subtotal").textContent = n ? n + (n === 1 ? " elegida · " : " elegidas · ") + money(total()) : "";
    $("save").disabled = $("clear").disabled = !n;
    $("find").disabled = !free;
    $("undo").disabled = !show.past.length;
    $("redo").disabled = !show.future.length;
    $("status").textContent = message || (n ? show.label : free ? "Elige hasta seis butacas en el plano." : "Función agotada.");
  }

  function change(picks, message) {
    picks = ordered(picks);
    if (picks.join() !== show.picks.join()) {
      show.past.push(show.picks);
      if (show.past.length > 100) show.past.shift();
      show.future.length = 0;
      show.picks = picks;
    }
    paint(message);
  }
  function toggle(id) {
    if (show.blocked.has(id)) return;
    if (show.picks.includes(id)) change(show.picks.filter(p => p !== id));
    else if (show.picks.length < MAX) change([...show.picks, id]);
    else paint("Máximo de seis. Quita una antes de elegir otra.");
  }
  function travel(from, to) {
    if (!from.length) return;
    to.push(show.picks);
    show.picks = from.pop();
    paint();
  }

  // The two aisles divide every row into three independent runs of 2, 6 and 2 seats.
  function options() {
    const size = Number($("group").value);
    const zone = Number($("zone").value);
    const result = [];
    for (const row of rows) {
      if (zone !== -1 && zone !== band(row)) continue;
      for (const [left, right] of [[1, 2], [3, 8], [9, 10]]) {
        for (let first = left; first + size - 1 <= right; first++) {
          const picks = Array.from({ length: size }, (_, i) => row + (first + i));
          if (picks.some(id => show.blocked.has(id))) continue;
          const centre = Math.abs(first + (size - 1) / 2 - 5.5);
          result.push({ picks, score: centre * 2 + Math.abs(rows.indexOf(row) - 2) });
        }
      }
    }
    return result.sort((a, b) => a.score - b.score);
  }
  $("zone").add(new Option("Todas las filas", "-1"));
  priceBands.forEach((name, i) => {
    $("zone").add(new Option(name + " · " + money(prices[i]), String(i)));
    const note = document.createElement("span");
    note.textContent = name + " · " + money(prices[i]);
    $("tariffs").append(note);
  });
  function propose() {
    const choices = options();
    if (!choices.length) {
      paint("No hay suficientes butacas juntas. Prueba otras filas o reduce el grupo.");
      return;
    }
    const current = choices.findIndex(o => o.picks.join() === show.picks.join());
    const next = (current + 1) % choices.length;
    change(choices[next].picks, "Propuesta " + (next + 1) + " de " + choices.length + " · " + show.label);
  }
  $("find").onclick = propose;
  $("undo").onclick = () => travel(show.past, show.future);
  $("redo").onclick = () => travel(show.future, show.past);
  $("clear").onclick = () => change([]);
  for (const entry of shows) {
    const button = document.createElement("button");
    for (const part of entry.label.split(" · ")) {
      const span = document.createElement("span");
      span.textContent = part;
      button.append(span);
    }
    button.setAttribute("aria-label", entry.label);
    button.onclick = () => { show = entry; paint(); };
    $("shows").append(button);
  }

  const moves = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -10, ArrowDown: 10 };
  for (const b of seats) {
    b.onclick = () => toggle(b.id);
    b.onfocus = () => {
      seats.forEach(cell => cell.tabIndex = cell === b ? 0 : -1);
    };
    b.onkeydown = event => {
      const step = moves[event.key];
      if (!step) return;
      event.preventDefault();
      let index = place(b.id);
      while (seats[index += step]) {
        const target = seats[index];
        if (Math.abs(step) === 1 && target.id[0] !== b.id[0]) break;
        if (!target.disabled) {
          target.focus();
          break;
        }
      }
    };
  }

  // Create a static, self-contained diagram. Only text nodes carry editable labels.
  function diagram() {
    const ns = "http://www.w3.org/2000/svg";
    const svg = document.createElementNS(ns, "svg");
    svg.setAttribute("viewBox", "0 0 640 698");
    svg.setAttribute("width", "640");
    svg.setAttribute("height", "698");
    svg.setAttribute("font-family", "sans-serif");
    function add(tag, attrs, value) {
      const child = document.createElementNS(ns, tag);
      for (const [key, val] of Object.entries(attrs)) child.setAttribute(key, val);
      if (value) child.textContent = value;
      svg.appendChild(child);
    }
    const tokens = getComputedStyle(document.documentElement);
    const ink = (role, fallback) => {
      const value = tokens.getPropertyValue("--vt-" + role).trim();
      return /^#[0-9a-f]{6}$/i.test(value) ? value : fallback;
    };
    const bg = ink("bg", "#101e27"), fg = ink("fg", "#f3eee6"), panel = ink("panel", "#21313d");
    const accent = ink("primary", "#ff986f"), onAccent = ink("on-primary", "#121821");
    function line(y, text, size, color = fg) {
      const attrs = { x: 320, y, "text-anchor": "middle", "font-size": size, fill: color };
      if (size === 44) attrs["font-family"] = "Georgia, serif";
      if (text.length * size * .63 > 560) Object.assign(attrs, {textLength: 560, lengthAdjust: "spacingAndGlyphs"});
      add("text", attrs, text);
    }
    add("rect", { width: 640, height: 698, fill: bg });
    add("rect", { x: 16, y: 16, width: 608, height: 666, rx: 12, stroke: accent, fill: "none" });
    add("path", { d: "M32 538H608", stroke: fg, opacity: .5, "stroke-dasharray": "4 6" });
    for (const x of [49, 591]) {
      add("path", { d: "M0 -29L4 -5L18 0L4 5L0 29L-4 5L-18 0L-4 -5Z", fill: accent,
        transform: "translate(" + x + " 181)" });
    }
    line(49, $("venue").textContent.trim(), 18);
    line(99, document.querySelector("h1").textContent.trim(), 44, accent);
    line(136, show.label, 22);
    line(190, "E S C E N A R I O", 14);
    add("path", { d: "M105 214Q320 180 535 214", stroke: accent, fill: "none", "stroke-width": 3 });
    seats.forEach(({ id }, index) => {
      const col = index % 10, dist = Math.abs(col - 4.5);
      const x = 320 + (col - 4.5) * 47 + (col < 2 ? -32 : col > 7 ? 32 : 0);
      const y = 247 + Math.floor(index / 10) * 38 - Math.round(dist * dist * .8);
      const selected = show.picks.includes(id);
      add("rect", { x: x - 20, y: y - 15, width: 40, height: 30, rx: 7,
        stroke: selected ? accent : fg, "stroke-opacity": show.blocked.has(id) ? .12 : .55,
        fill: selected ? accent : show.blocked.has(id) ? bg : panel });
      add("text", { x, y: y + 5, "text-anchor": "middle", "font-size": 14, fill: selected ? onAccent : fg },
        show.blocked.has(id) ? "×" : id);
    });
    line(574, show.picks.join("   ·   "), 24, accent);
    line(613, show.picks.map(id => price(id)).join(" + ") + " = " + money(total()), 22);
    line(657, "Simulación local · Sin validez como entrada", 17);
    return new XMLSerializer().serializeToString(svg);
  }
  $("save").onclick = () => {
    const link = document.createElement("a");
    link.href = URL.createObjectURL(new Blob([diagram()], {type: "image/svg+xml;charset=utf-8"}));
    link.download = "Platea-" + (shows.indexOf(show) + 1) + "-" + show.picks.join("-") + ".svg";
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 5000);
  };
  if (options().length) propose();
  else paint();
})();
