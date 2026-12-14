(() => {
  const byId = id => document.getElementById(id);
  const months = [...document.querySelectorAll("th[abbr]")].map(cell => cell.abbr);
  const format = value => value.toFixed(1).replace(/\.0$/, "").replace(".", ",");
  const percentage = value => format(value) + " %";
  let selected = -1, month = months.length - 1, angle = 0, sites = [];
  const picker = byId("station"), terrain = byId("terrain");
  let readings;
  const when = byId("when");
  when.replaceChildren(...months.map((name, i) => new Option(name, i)));

  function number(text, unit = "") {
    const value = text.trim();
    if (unit && !value.endsWith(unit)) return NaN;
    const digits = unit ? value.slice(0, -unit.length).trim() : value;
    return /^\d{1,6}([.,]\d{1,2})?$/.test(digits) ? Number(digits.replace(",", ".")) : NaN;
  }

  function readStation(row) {
    const name = row.querySelector(".site").textContent.trim();
    const capacity = number(row.querySelector(".capacity").textContent);
    const time = row.querySelector(".reading").textContent.trim();
    const cells = [...row.querySelectorAll("[data-rain]")];
    const levels = cells.map(cell => number(cell.textContent, "%"));
    const rain = cells.map(cell => number(cell.dataset.rain));
    if (!name || !(capacity > 0) || !/^([01]\d|2[0-3]):[0-5]\d$/.test(time) ||
        cells.length !== months.length || !levels.every(value => value >= 0 && value <= 100) ||
        !rain.every(value => value >= 0)) throw new Error(name || "Estación sin nombre");
    return {name, capacity, time, levels, rain};
  }

  function summary() {
    const group = selected === -1 ? sites : [sites[selected]];
    const sum = fn => group.reduce((total, item) => total + fn(item), 0);
    const capacity = sum(site => site.capacity);
    const volume = months.map((_, i) => sum(site => site.levels[i] * site.capacity / 100));
    const levels = volume.map(value => value / capacity * 100);
    const rainfall = sum(site => site.rain.slice(0, month + 1).reduce((a, b) => a + b, 0)) / group.length;
    return {levels, volume, rainfall};
  }

  const bars = months.map((name, index) => {
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = name.slice(0, 3);
    button.addEventListener("click", () => { month = index; paint(); });
    byId("months").append(button);
    return button;
  });

  function paint() {
    if (!sites.length) return;
    const {levels, volume, rainfall} = summary();
    const value = levels[month];
    const difference = value - levels[month - 1];
    const change = month === 0 ? "" : (difference > 0 ? "+" : "") + format(difference) + " pp";
    byId("level").textContent = percentage(value);
    byId("period").textContent = months[month];
    byId("delta").textContent = change;
    byId("delta").title = change ? "Puntos porcentuales respecto a " + months[month - 1].toLowerCase() : "";
    byId("stored").textContent = format(volume[month]) + " hm³";
    byId("rain").textContent = format(rainfall) + " mm";
    byId("rain").title = selected === -1 ? "Media acumulada de las estaciones desde enero" : "Acumulada desde enero";
    const points = levels.map((y, i) => (i * 100) + " " + (100 - y).toFixed(3));
    const line = "M" + points.join(" L");
    byId("line").setAttribute("d", line);
    byId("area").setAttribute("d", line + " V100 H0 Z");
    byId("plot").setAttribute("aria-label", months.map((name, i) => name + " " + percentage(levels[i])).join(", "));
    bars.forEach((button, i) => {
      button.style.setProperty("--fraction", levels[i] / 100);
      button.dataset.percent = percentage(levels[i]);
      button.setAttribute("aria-pressed", String(i === month));
      button.setAttribute("aria-label", months[i] + ", " + percentage(levels[i]));
      button.title = months[i] + " · " + percentage(levels[i]);
    });
    picker.value = selected;
    when.value = month;
    document.querySelectorAll("th[abbr]").forEach((cell, j) => cell.classList.toggle("current", month === j));
    byId("reset").disabled = selected === -1;
    readings.forEach((row, i) => {
      row.querySelector(".site").setAttribute("aria-pressed", String(selected === i));
      row.querySelectorAll("[data-rain]").forEach((cell, j) => cell.classList.toggle("current", month === j));
    });
    const name = selected === -1 ? "Cuenca sur" : sites[selected].name;
    terrain.setAttribute("aria-label", "Relieve ilustrativo de " + name + " al " + percentage(value));
    drawBasin(terrain, value, selected + 1, angle);
  }

  function refresh() {
    readings = [...document.querySelectorAll("#stations tbody tr")];
    if (selected >= readings.length) selected = -1;
    try {
      sites = readings.map(readStation);
      if (!sites.length) throw new Error("Sin estaciones");
      picker.replaceChildren(new Option("Toda la cuenca", "-1"), ...sites.map((site, i) => new Option(site.name, i)));
      byId("error").hidden = true;
    } catch (error) {
      sites = [];
      byId("error").textContent = error.message + ". Revisa nombre, capacidad, hora, lluvia y niveles entre 0 % y 100 %.";
      byId("error").hidden = false;
    }
    byId("download").disabled = picker.disabled = when.disabled = !sites.length;
    byId("stations").classList.toggle("invalid", !sites.length);
    document.querySelector(".overview").hidden = !sites.length;
    byId("reset").disabled = !sites.length;
    paint();
  }

  function choose(index) {
    selected = index;
    paint();
  }
  when.addEventListener("change", () => { month = Number(when.value); paint(); });
  picker.addEventListener("change", () => choose(Number(picker.value)));
  byId("reset").addEventListener("click", () => choose(-1));
  byId("rotate").addEventListener("click", () => {
    angle = (angle + 1) % 4;
    paint();
  });
  byId("stations").addEventListener("click", event => {
    const site = event.target.closest(".site");
    if (site && sites.length) choose(readings.indexOf(site.closest("tr")));
  });

  byId("download").addEventListener("click", () => {
    const lines = ["Estación;Lectura;Mes;Capacidad (hm³);Nivel (%);Reserva (hm³);Lluvia mensual (mm)"];
    const quote = value => '"' + (/^[=+@-]/.test(value) ? "'" : "") + value.replaceAll('"', '""') + '"';
    const decimal = value => String(value).replace(".", ",");
    for (const site of selected === -1 ? sites : [sites[selected]]) {
      months.forEach((name, i) => lines.push([quote(site.name), site.time, name, decimal(site.capacity),
        decimal(site.levels[i]), format(site.capacity * site.levels[i] / 100), decimal(site.rain[i])].join(";")));
    }
    const csv = new Blob(["\uFEFF" + lines.join("\r\n") + "\r\n"], {type: "text/csv;charset=utf-8"});
    const link = document.createElement("a");
    link.href = URL.createObjectURL(csv);
    link.download = "cuenca.csv";
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 5000);
  });
  window.addEventListener("vitruvius:preview-updated", refresh);
  refresh();
})();
