(() => {
  const designer = window.Pliego;
  const $ = id => document.getElementById(id);
  const fields = { title: $("headline"), caption: $("caption"), version: $("version"),
    density: $("density"), shape: $("shape") };
  const proof = $("proof");
  const status = text => { $("status").textContent = text; };
  const url = svg => URL.createObjectURL(new Blob([svg], { type: "image/svg+xml;charset=utf-8" }));
  function display(img, source) {
    const previous = img.src;
    img.src = url(source);
    if (previous.startsWith("blob:")) URL.revokeObjectURL(previous);
  }

  function sample(article) {
    const data = article?.dataset || {};
    function text(tag, field) {
      const original = article?.querySelector(tag)?.textContent || "";
      const value = original.trim().replace(/\s+/g, " ").slice(0, field.maxLength);
      return value.replace(/[\ud800-\udbff]$/, "");
    }
    return designer.recipe({
      pattern: data.pattern || "orbita", inks: data.inks || "tinta", shape: "print",
      title: text("h3", fields.title), caption: text("p", fields.caption),
      version: Number(data.version || fields.version.defaultValue),
      density: Number(data.density || fields.density.defaultValue),
    });
  }
  let initial = sample(document.querySelector(".examples article"));
  const history = [initial];
  let index = 0;
  let state = initial;
  let thumbnailKey;
  let svg;
  let reading = 0;

  function choice(parent, label, name, key, content) {
    const button = document.createElement("button");
    button.setAttribute("aria-label", label);
    button.title = label;
    button.dataset.value = key;
    button.append(content);
    button.onclick = () => update({ [name]: key });
    $(parent).append(button);
  }

  for (const [pattern, name] of Object.entries(designer.names)) {
    const img = new Image();
    img.alt = "";
    const item = document.createDocumentFragment();
    item.append(img, name);
    choice("patterns", name, "pattern", pattern, item);
  }
  for (const [key, [name, ...colors]] of Object.entries(designer.inks)) {
    const swatch = document.createElement("span");
    for (const ink of colors) {
      const strip = document.createElement("i");
      strip.style.backgroundColor = ink;
      swatch.append(strip);
    }
    choice("palettes", name, "inks", key, swatch);
  }

  function show(next) {
    state = next;
    svg = designer.print(state);
    display(proof, svg);
    const key = [state.inks, state.version, state.density].join("/");
    if (thumbnailKey !== key) {
      for (const button of $("patterns").children) {
        display(button.querySelector("img"), designer.artwork({ ...state, pattern: button.dataset.value }));
      }
      thumbnailKey = key;
    }
    proof.alt = [state.title, state.caption, designer.names[state.pattern], "variación " + state.version].filter(Boolean).join(" · ");
    proof.dataset.shape = state.shape;
    for (const [key, input] of Object.entries(fields)) {
      if (input.value !== String(state[key])) input.value = state[key];
    }
    for (const [parent, key] of [["patterns", "pattern"], ["palettes", "inks"]]) {
      for (const child of $(parent).children) child.setAttribute("aria-pressed", String(child.dataset.value === state[key]));
    }
    $("reading").textContent = state.density;
    $("ink-name").textContent = designer.inks[state.inks][0];
    updateButtons();
    describe();
    status("");
  }

  function describe() {
    const height = state.shape === "square" ? 800 : 1000;
    $("dimensions").textContent = $("format").value === "PNG" ?
      "PNG · 1600 × " + height * 2 + " px" : "SVG · 800 × " + height;
  }

  function updateButtons() {
    const editing = JSON.stringify(history[index]) !== JSON.stringify(state);
    $("undo").disabled = index === 0 && !editing;
    $("redo").disabled = editing || index === history.length - 1;
  }

  function commit() {
    if (JSON.stringify(history[index]) === JSON.stringify(state)) return;
    history.splice(++index, Infinity, state);
    if (history.length > 80) { history.shift(); index--; }
    updateButtons();
  }

  function update(changes) {
    reading++;
    show(designer.recipe({ ...state, ...changes }));
    commit();
  }

  // A run of keystrokes or a slider drag makes one history entry on change.
  for (const [key, input] of Object.entries(fields)) {
    input.addEventListener("input", () => {
      reading++;
      if (!input.validity.valid || (key === "version" && !input.value)) return;
      const value = ["version", "density"].includes(key) ? input.valueAsNumber : input.value;
      try { show(designer.recipe({ ...state, [key]: value })); }
      catch { status("Revisa el texto."); }
    });
    input.addEventListener("change", () => { input.value = state[key]; commit(); });
  }
  $("previous").onclick = () => update({ version: state.version === 1 ? 99 : state.version - 1 });
  $("next").onclick = () => update({ version: state.version % 99 + 1 });
  $("restore").onclick = () => update(initial);
  $("undo").onclick = () => { reading++; if (index > 0) show(history[--index]); };
  $("redo").onclick = () => { reading++; if (index < history.length - 1) show(history[++index]); };
  $("format").onchange = describe;

  $("open").onclick = () => $("source").click();
  $("source").onchange = async () => {
    const file = $("source").files[0];
    $("source").value = "";
    if (!file) return;
    const token = ++reading;
    try {
      if (file.size > 512 * 1024) throw new Error("Tamaño");
      const next = designer.read(await file.text());
      if (token !== reading) return;
      update(next);
      status("Cartel abierto");
    } catch {
      if (token === reading) status("Elige un SVG guardado en Pliego.");
    }
  };

  function download(src, name) {
    const link = document.createElement("a");
    link.href = src;
    link.download = name;
    link.click();
    setTimeout(() => URL.revokeObjectURL(src), 30000);
  }

  async function rasterize(source, height) {
    const image = new Image();
    image.src = url(source);
    try {
      await image.decode();
      const canvas = document.createElement("canvas");
      canvas.width = 1600;
      canvas.height = height;
      canvas.getContext("2d", { willReadFrequently: true }).drawImage(image, 0, 0, canvas.width, canvas.height);
      return await new Promise(resolve => canvas.toBlob(resolve, "image/png"));
    } finally { URL.revokeObjectURL(image.src); }
  }

  $("save").onclick = async () => {
    const name = "pliego-" + state.pattern + "-" + String(state.version).padStart(2, "0");
    if ($("format").value === "SVG") {
      download(url(svg), name + ".svg");
      return;
    }
    $("save").disabled = true;
    try {
      const blob = await rasterize(svg, state.shape === "square" ? 1600 : 2000);
      if (!blob) throw new Error("PNG");
      download(URL.createObjectURL(blob), name + ".png");
    } catch { status("No se pudo crear el PNG. Prueba SVG."); }
    finally { $("save").disabled = false; }
  };

  // The editable headings and captions below the studio are the source
  // for both the examples and the starting print. Preserve an in-progress edit.
  const cards = new WeakMap();
  function refresh() {
    const articles = document.querySelectorAll(".examples article");
    for (const article of articles) {
      const current = sample(article);
      if (JSON.stringify(cards.get(article)) === JSON.stringify(current)) continue;
      cards.set(article, current);
      const img = article.querySelector("img");
      if (img) display(img, designer.print(current));
      const button = article.querySelector("button");
      if (!button) continue;
      button.setAttribute("aria-label", "Usar cartel " + current.title);
      button.onclick = () => {
        update(current);
        window.scrollTo(0, 0);
        fields.title.focus({ preventScroll: true });
      };
    }
    const link = document.querySelector(".collection-link");
    if (link) link.hidden = !articles.length;
    const first = cards.get(articles[0]) || sample(null);
    if (JSON.stringify(initial) !== JSON.stringify(first)) {
      const clean = JSON.stringify(state) === JSON.stringify(initial);
      initial = first;
      if (clean) {
        history[index] = initial;
        show(initial);
      }
    }
  }

  window.addEventListener("vitruvius:preview-updated", refresh);
  refresh();
  show(initial);
})();
