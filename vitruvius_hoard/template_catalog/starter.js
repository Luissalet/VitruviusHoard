// Blocks added on the canvas bring their own behaviour.
const own = (node) => !node.closest('[data-block]:not([data-block^="pieza-"])');
const all = (query) => [...document.querySelectorAll(query)].filter(own);
const select = (query) => all(query)[0] ?? null;
const byId = (id) => document.getElementById(id);
let cartCount = 0;

for (const input of all("[data-filter]")) {
  input.addEventListener("input", () => {
    const query = input.value.toLocaleLowerCase("es");
    for (const row of byId(input.dataset.filter).tBodies[0].rows) {
      row.hidden = !row.textContent.toLocaleLowerCase("es").includes(query);
    }
  });
}
for (const sort of all("[data-sort]")) {
  sort.addEventListener("click", () => {
    const body = byId(sort.dataset.sort).tBodies[0];
    const descending = sort.parentElement.getAttribute("aria-sort") === "ascending";
    sort.parentElement.setAttribute("aria-sort", descending ? "descending" : "ascending");
    const rows = [...body.rows].sort((a, b) => a.cells[0].textContent.localeCompare(b.cells[0].textContent, "es"));
    body.append(...(descending ? rows.reverse() : rows));
  });
}
for (const button of all("[data-cart]")) {
  button.onclick = () => { byId("cart").value = "Cesta (" + (++cartCount) + ")"; };
}
for (const button of all("[data-pin]")) {
  button.onclick = () => { byId("map-selection").value = button.dataset.pin; };
}
for (const button of all("[data-day]")) {
  button.onclick = () => {
    for (const day of all("[data-day]")) day.setAttribute("aria-pressed", String(day === button));
    const date = button.dataset.day;
    byId("agenda-title").textContent = date + " de junio";
    byId("agenda-detail").textContent = ({10: "10:00 · Revisión de planos", 14: "12:30 · Visita de obra", 26: "09:00 · Entrega"})[date] || "Sin citas";
  };
}
for (const button of all("[data-move]")) {
  button.onclick = () => {
    const next = button.dataset.move;
    byId(next).append(button.closest("article"));
    if (next === "done") {
      byId(next).querySelector("h2").tabIndex = -1;
      byId(next).querySelector("h2").focus();
      button.remove();
    } else {
      button.dataset.move = "done";
      button.textContent = "Completar";
      button.focus();
    }
  };
}
for (const field of all("[data-lesson]")) {
  field.onchange = () => { byId("lesson-progress").value = all("[data-lesson]:checked").length; };
}
select("[data-pricing]")?.addEventListener("change", (event) => {
  for (const cell of all("[data-month]")) cell.textContent = cell.dataset[event.target.value];
});
for (const form of all("[data-response]")) {
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    const {arrival, departure} = form.elements;
    const message = arrival && departure.value <= arrival.value
      ? "La salida debe ser posterior a la entrada."
      : form.dataset.response;
    form.querySelector("output").value = message;
  });
}
select("[data-message]")?.addEventListener("submit", (event) => {
  event.preventDefault();
  const field = event.target.elements.message;
  if (!field.value.trim()) return;
  const message = document.createElement("p");
  message.textContent = field.value;
  byId("messages").append(message);
  field.value = "";
  field.focus();
});
const settings = select("[data-settings]");
if (settings) {
  const key = "starter-settings:" + location.pathname;
  const fields = [...settings.elements].filter((field) => field.name);
  try {
    const saved = JSON.parse(localStorage.getItem(key) || "{}");
    for (const field of fields) {
      if (field.name in saved) field[field.type === "checkbox" ? "checked" : "value"] = saved[field.name];
    }
  } catch {}
  settings.addEventListener("submit", (event) => {
    event.preventDefault();
    const values = fields.map((field) => [field.name, field.type === "checkbox" ? field.checked : field.value]);
    localStorage.setItem(key, JSON.stringify(Object.fromEntries(values)));
    document.documentElement.style.fontSize = settings.elements.size.value === "Grande" ? "120%" : "";
    settings.querySelector("output").value = "Preferencias guardadas.";
  });
}
const wizard = select("[data-wizard]");
if (wizard) {
  let step = 0;
  const pages = [...wizard.querySelectorAll("fieldset")];
  const next = wizard.querySelector("[data-step='1']");
  const back = wizard.querySelector("[data-step='-1']");
  const submit = wizard.querySelector("[type='submit']");
  for (const button of [back, next]) {
    button.onclick = () => {
      if (button === next && ![...pages[step].querySelectorAll("input,select")].every((field) => field.reportValidity())) return;
      step += Number(button.dataset.step);
      pages.forEach((page, index) => {
        page.hidden = index !== step;
        page.disabled = index !== step;
      });
      byId("step-label").textContent = "Paso " + (step + 1) + " de " + pages.length;
      back.hidden = step === 0;
      next.hidden = step === pages.length - 1;
      submit.hidden = !next.hidden;
      (pages[step].querySelector("input,select") || submit).focus();
    };
  }
}
const editor = byId("text-editor");
if (editor) {
  const count = () => {
    const words = editor.value.trim().split(/\s+/).filter(Boolean).length;
    byId("text-stats").value = words + " palabras · " + editor.value.length + " caracteres";
  };
  count();
  editor.oninput = count;
  select("[data-copy]").onclick = async () => {
    try {
      await navigator.clipboard.writeText(editor.value);
      byId("text-stats").value += " · Copiado";
    } catch { editor.select(); }
  };
}
const cells = all("[data-cell]");
if (cells.length) {
  let moves = 0;
  const adjacent = (a, b) => Math.abs(a % 3 - b % 3) + Math.abs(Math.floor(a / 3) - Math.floor(b / 3)) <= 1;
  const status = byId("game-status");
  byId("reset-game").onclick = () => {
    moves = 0;
    cells.forEach((cell, index) => cell.setAttribute("aria-pressed", String(adjacent(index, 4))));
    status.value = "0 movimientos";
  };
  byId("reset-game").click();
  cells.forEach((button, index) => {
    button.onclick = () => {
      cells.forEach((cell, target) => {
        if (adjacent(index, target)) cell.setAttribute("aria-pressed", String(cell.getAttribute("aria-pressed") !== "true"));
      });
      const remaining = cells.some((cell) => cell.getAttribute("aria-pressed") === "true");
      status.value = (++moves) + " movimientos" + (remaining ? "" : " · Resuelto");
    };
  });
}
function makeTrack(frequency) {
  const count = 24000;
  const buffer = new ArrayBuffer(44 + count * 2);
  const bytes = new DataView(buffer);
  const word = (offset, text) => [...text].forEach((value, i) => bytes.setUint8(offset + i, value.charCodeAt(0)));
  word(0, "RIFF"); bytes.setUint32(4, buffer.byteLength - 8, true);
  word(8, "WAVEfmt "); bytes.setUint32(16, 16, true);
  bytes.setUint16(20, 1, true); bytes.setUint16(22, 1, true);
  bytes.setUint32(24, 8000, true); bytes.setUint32(28, 16000, true);
  bytes.setUint16(32, 2, true); bytes.setUint16(34, 16, true);
  word(36, "data"); bytes.setUint32(40, count * 2, true);
  for (let i = 0; i < count; i++) {
    const t = i / 8000;
    const wave = Math.sin(t * frequency * 2 * Math.PI) + .27 * Math.sin(t * frequency * 4 * Math.PI);
    bytes.setInt16(44 + 2 * i, wave * 4200 * Math.min(1, t * 9, (3 - t) * 2), true);
  }
  return URL.createObjectURL(new Blob([buffer], {type: "audio/wav"}));
}
const audio = byId("audio");
if (audio) {
  audio.src = makeTrack(196);
  for (const button of all("[data-track]")) {
    button.onclick = () => {
      URL.revokeObjectURL(audio.src);
      audio.src = makeTrack(Number(button.dataset.track));
      byId("track-title").textContent = button.textContent;
      audio.play().catch(() => {});
    };
  }
}
