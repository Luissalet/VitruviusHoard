(() => {
  const id = name => document.getElementById(name);
  const all = selector => [...document.querySelectorAll(selector)];
  const routes = () => all(".route[data-route]");
  const profile = key => all("[data-profile]").find(section => section.dataset.profile === key);
  const keyOf = button => button.dataset.route;
  const keys = routes().map(keyOf);
  const storage = "veredas:" + location.pathname + ":" + keys.join("/");
  const km = value => Math.floor(value / 10) + "," + value % 10 + " km";
  const time = minutes => minutes < 60 ? minutes + " min" :
    Math.floor(minutes / 60) + " h" + (minutes % 60 ? " " + minutes % 60 + " min" : "");
  let active = keys[0];
  let plan = [];
  let removed = null;

  try {
    const saved = JSON.parse(sessionStorage.getItem(storage));
    if (keys.includes(saved?.active)) active = saved.active;
    if (Array.isArray(saved?.plan)) plan = [...new Set(saved.plan.filter(key => keys.includes(key)))];
  } catch { /* Session storage is optional. */ }

  function read(button) {
    const key = keyOf(button);
    const text = selector => button.querySelector(selector)?.textContent.trim() || "";
    const name = text(".name");
    const length = /^(\d{1,4})(?:[,.](\d))?\s*km$/i.exec(text(".distance"));
    const duration = /^(\d{1,4})\s*min$/i.exec(text(".time"));
    const distance = length ? Number(length[1]) * 10 + Number(length[2] || 0) : 0;
    const minutes = duration ? Number(duration[1]) : 0;
    const heights = (profile(key)?.dataset.heights || "").trim().split(/\s+/).map(Number);
    const climb = heights.length >= 2 && heights.every(Number.isSafeInteger)
      ? heights.slice(1).reduce((sum, h, i) => sum + Math.max(0, h - heights[i]), 0) : NaN;
    const valid = Boolean(name && distance && minutes && Number.isSafeInteger(climb) && climb >= 0);
    const note = all("[data-note]").find(p => p.dataset.note === key)?.textContent.trim() || "";
    return { key, name, distance, minutes, climb, valid, heights, note };
  }

  function summary({ distance, minutes, climb }) {
    return [km(distance), time(minutes), "+" + climb + " m"].join(" · ");
  }

  function drawProfile({ key, heights, distance }) {
    const section = profile(key);
    const track = document.querySelector(".trails .active .trace");
    const slider = section.querySelector("input");
    const marker = id("position");
    const low = Math.min(...heights);
    const high = Math.max(...heights);
    const y = value => 65 - 58 * (value - low) / Math.max(200, high - low);
    const last = heights.length - 1;
    const points = heights.map((value, i) => (400 * i / last) + "," + y(value)).join(" ");
    section.querySelector("polyline").setAttribute("points", points);
    section.querySelector("polygon").setAttribute("points", "0,74 " + points + " 400,74");
    section.querySelector(".extent").textContent = low + " – " + high + " m";
    const length = track.getTotalLength();
    slider.oninput = () => {
      const t = slider.valueAsNumber / 100;
      const i = Math.min(Math.floor(t * last), last - 1);
      const altitude = heights[i] + (heights[i + 1] - heights[i]) * (t * last - i);
      const location = track.getPointAtLength(length * t);
      marker.style.left = location.x / 8.6 + "%";
      marker.style.top = location.y / 6.8 + "%";
      const cursor = section.querySelector(".cursor");
      cursor.style.left = slider.value + "%";
      cursor.style.top = y(altitude) / .74 + "%";
      const offset = distance ? (distance * t / 10).toFixed(2).replace(".", ",") + " km" : "—";
      const label = offset + " · " + Math.round(altitude) + " m";
      section.querySelector(".point").textContent = label;
      slider.setAttribute("aria-valuetext", label);
    };
    slider.oninput();
  }

  function draw() {
    const current = routes().map(read);
    const find = key => current.find(item => item.key === key);
    const route = find(active) || current[0];
    if (!route) return;
    active = route.key;
    plan = plan.filter(find);
    try { sessionStorage.setItem(storage, JSON.stringify({ active, plan })); } catch {}
    for (const button of all("button[data-route]")) {
      const row = find(keyOf(button));
      button.setAttribute("aria-pressed", String(keyOf(button) === active));
      const gain = button.querySelector(".gain");
      if (gain) gain.textContent = Number.isFinite(row.climb) ? "+" + row.climb + " m" : "—";
    }
    for (const line of all("[data-track]")) {
      const selected = line.dataset.track === active;
      line.classList.toggle("active", selected);
      if (selected) {
        const bounds = line.getBBox();
        document.querySelector(".sheet").style.setProperty("--anchor",
          (bounds.x + bounds.width / 2) / 8.6 + "% " + (bounds.y + bounds.height / 2) / 6.8 + "%");
      }
    }
    for (const note of all("[data-note]")) note.hidden = note.dataset.note !== active;
    for (const section of all("[data-profile]")) section.hidden = section.dataset.profile !== active;
    const measured = Number.isFinite(route.climb) && !!document.querySelector(".trails .active .trace");
    id("position").hidden = !measured;
    if (measured) drawProfile(route);
    else if (profile(active)) profile(active).hidden = true;
    id("map-selection").value = route.name;
    const included = plan.includes(active);
    id("add").textContent = included ? "Ver en mi cuaderno" : "Añadir al cuaderno";
    id("add").disabled = !route.valid && !included;
    id("issue").textContent = route.valid ? "" : "Revisa el nombre, la distancia en km, los minutos y el perfil de esta ruta.";
    id("count").textContent = plan.length;
    id("empty").hidden = plan.length > 0;
    id("restore").hidden = !removed || !find(removed.key);
    const rows = plan.map(find);
    const invalid = rows.some(item => !item.valid);
    const total = { distance: 0, minutes: 0, climb: 0 };
    id("saved").replaceChildren();
    for (const item of rows) {
      const li = document.createElement("li");
      const label = document.createElement("strong");
      label.textContent = item.name || "Sin nombre";
      const values = document.createElement("small");
      values.textContent = item.valid ? summary(item) : "Datos incompletos";
      label.append(values);
      const remove = document.createElement("button");
      remove.type = "button";
      remove.textContent = "Quitar";
      remove.setAttribute("aria-label", "Quitar " + item.name);
      remove.onclick = () => {
        removed = { key: item.key, index: plan.indexOf(item.key) };
        plan.splice(removed.index, 1);
        draw();
        id("restore").focus();
      };
      li.append(label, remove);
      id("saved").append(li);
      for (const key of Object.keys(total)) total[key] += item[key];
    }
    id("total").value = invalid ? "—" : summary(total);
    id("problem").textContent = invalid ? "Corrige o quita las rutas incompletas antes de descargar." : "";
    id("download").disabled = invalid || !rows.length;
    return rows;
  }

  function openBook() {
    draw();
    id("book").showModal();
  }

  document.addEventListener("click", event => {
    const target = event.target.closest("[data-route], [data-track]");
    if (!target) return;
    active = target.dataset.route || target.dataset.track;
    draw();
  });
  id("zoom").onclick = () => {
    const closeup = document.querySelector(".map").classList.toggle("closeup");
    id("zoom").setAttribute("aria-pressed", String(closeup));
    id("zoom").textContent = closeup ? "Mapa completo" : "Acercar ruta";
  };
  id("add").onclick = () => {
    if (!plan.includes(active)) {
      plan.push(active);
      if (removed?.key === active) removed = null;
    }
    openBook();
  };
  id("notebook").onclick = openBook;
  id("close").onclick = () => id("book").close();
  id("restore").onclick = () => {
    if (!removed) return;
    plan.splice(removed.index, 0, removed.key);
    removed = null;
    draw();
    id("close").focus();
  };
  id("download").onclick = () => {
    const rows = draw();
    if (id("download").disabled) return;
    const lines = [document.querySelector("h1").textContent, "Recorridos ficticios", ""];
    for (const item of rows) lines.push(item.name, summary(item), item.note, "");
    lines.push("Total " + id("total").value, "");
    const link = document.createElement("a");
    link.href = URL.createObjectURL(new Blob([lines.join("\n")], { type: "text/plain;charset=utf-8" }));
    link.download = "itinerario.txt";
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 1500);
  };
  window.addEventListener("vitruvius:preview-updated", draw);
  draw();
})();
