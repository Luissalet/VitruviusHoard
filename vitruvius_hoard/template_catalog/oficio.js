// Read the visible labels and prices, including edits made on the canvas.
(() => {
  const get = selector => document.querySelector(selector);
  const grid = get(".pieces"), bag = get("#bag"), detail = get("#detail");
  const order = get("#order"), download = get("#download"), recover = get("#recover");
  const text = node => node?.textContent.trim().replace(/\s+/g, " ") || "";
  const pieces = () => [...grid.querySelectorAll("article[data-piece]")];
  const initial = pieces().map(node => node.dataset.piece);
  const counts = new Map();
  const storage = "oficio:" + location.pathname + ":" + initial.join("/");
  const money = n => Math.floor(n / 100) + "," + String(n % 100).padStart(2, "0") + " €";
  let removed, selected;

  function read(node) {
    const raw = text(node.querySelector(".price"));
    const match = /^(\d{1,6})(?:[,.](\d{1,2}))?\s*€$/.exec(raw);
    const cents = match && Number(match[1]) * 100 + Number((match[2] || "").padEnd(2, "0"));
    const id = node.dataset.piece;
    const name = text(node.querySelector("h3"));
    return { id, name, cents, node, raw, finish: text(node.querySelector(".finish")),
      valid: Boolean(id && name && cents && pieces().filter(n => n.dataset.piece === id).length === 1) };
  }

  function find(id) {
    const node = pieces().find(item => item.dataset.piece === id);
    return node && read(node);
  }

  function picture(item) {
    const source = item.node.querySelector("img");
    const img = document.createElement("img");
    if (source?.src) img.src = source.src;
    img.alt = source?.alt || item.name;
    return img;
  }

  try {
    const saved = JSON.parse(sessionStorage.getItem(storage));
    if (Array.isArray(saved)) for (const pair of saved) {
      if (!Array.isArray(pair)) continue;
      const [id, quantity] = pair;
      if (initial.includes(id) && Number.isInteger(quantity) && quantity > 0 && quantity <= 99) counts.set(id, quantity);
    }
  } catch { /* The cart also works in a storage-free preview. */ }

  function lines() {
    return [...counts].map(([id, quantity]) => {
      const item = find(id);
      return item && { ...item, quantity, amount: item.cents * quantity };
    }).filter(Boolean).sort((a, b) => initial.indexOf(a.id) - initial.indexOf(b.id));
  }

  function element(tag, value) {
    const node = document.createElement(tag);
    if (value !== undefined) node.textContent = value;
    return node;
  }

  function lineControl(item, action, label, icon) {
    const button = element("button", icon);
    button.type = "button";
    button.className = action;
    button.setAttribute("aria-label", label + " " + item.name);
    button.disabled = action === "plus" && (!item.valid || item.quantity === 99);
    button.onclick = () => {
      const qty = action === "remove" ? 0 : item.quantity + (action === "plus" ? 1 : -1);
      if (qty) counts.set(item.id, qty);
      else {
        removed = item;
        counts.delete(item.id);
      }
      refresh(qty ? "" : item.name + " se ha retirado.");
      const row = [...get("#items").children].find(li => li.dataset.line === item.id);
      const next = row?.querySelector("." + action + ":enabled") || row?.querySelector(".minus") || recover;
      next.focus();
    };
    return button;
  }

  function row(item) {
    const li = element("li");
    li.dataset.line = item.id;
    const info = element("div"), caption = element("div"), adjust = element("div");
    caption.className = "caption";
    adjust.className = "adjust";
    caption.append(element("strong", item.name), element("span", item.valid ? money(item.amount) : "—"));
    adjust.append(lineControl(item, "minus", "Restar una unidad de", "−"),
      element("span", item.quantity), lineControl(item, "plus", "Sumar una unidad de", "+"),
      lineControl(item, "remove", "Quitar", "Quitar"));
    info.append(caption, element("small", item.raw + " / ud."), adjust);
    li.append(picture(item), info);
    return li;
  }

  function refresh(message = "") {
    for (const id of counts.keys()) if (!find(id)) counts.delete(id);
    try { sessionStorage.setItem(storage, JSON.stringify([...counts])); } catch {}
    const cart = lines();
    const invalid = cart.some(item => !item.valid);
    const units = cart.reduce((n, item) => n + item.quantity, 0);
    get("#cart").textContent = "Cesta (" + units + ")";
    get("#items").replaceChildren(...cart.map(row));
    get("#message").textContent = invalid ? "Revisa las fichas y los precios antes de descargar el resumen."
      : message || (!units ? "Tu cesta está vacía." : "");
    get("#total").textContent = invalid ? "—" : money(cart.reduce((n, item) => n + item.amount, 0));
    download.disabled = invalid || !units;
    recover.hidden = !removed || counts.has(removed.id) || !find(removed.id)?.valid;
    let issues = false;
    for (const node of pieces()) {
      const item = read(node), button = node.querySelector("[data-cart]");
      if (button) button.disabled = !item.valid || counts.get(item.id) === 99;
      if (!item.valid) issues = true;
    }
    get("#warning").textContent = issues ? "Revisa los nombres, identificadores y precios en euros de las piezas." : "";
  }

  function show(item) {
    selected = item.id;
    get("#photo").replaceChildren(picture(item));
    get("#item").textContent = item.name;
    detail.querySelector(".cost").textContent = item.raw;
    detail.querySelector(".finish").textContent = item.finish;
    const problem = !item.valid ? "Revisa el nombre, el identificador y el precio de esta pieza."
      : counts.get(item.id) === 99 ? "Ya tienes el máximo de 99 unidades en la cesta." : "";
    detail.querySelector(".problem").textContent = problem;
    detail.querySelector(".add").disabled = Boolean(problem);
    if (!detail.open) detail.showModal();
  }

  function add(id) {
    const item = find(id), quantity = counts.get(id) || 0;
    if (!item?.valid || quantity >= 99) return refresh();
    counts.set(id, quantity + 1);
    if (removed?.id === id) removed = null;
    if (detail.open) detail.close();
    refresh();
    bag.showModal();
  }

  grid.addEventListener("click", event => {
    const button = event.target.closest("button");
    const piece = button?.closest("article[data-piece]");
    if (!piece) return;
    if (button.matches(".view")) show(read(piece));
    if (button.matches("[data-cart]")) add(piece.dataset.piece);
  });
  order.onchange = () => {
    const sorted = pieces().map(read).sort((a, b) => {
      if (order.value === "studio") return initial.indexOf(a.id) - initial.indexOf(b.id);
      if (!a.valid || !b.valid) return Number(b.valid) - Number(a.valid);
      return (a.cents - b.cents) * (order.value === "low" ? 1 : -1) || initial.indexOf(a.id) - initial.indexOf(b.id);
    });
    grid.append(...sorted.map(item => item.node));
  };
  get("#basket").onclick = () => { refresh(); bag.showModal(); };
  for (const close of document.querySelectorAll("dialog .close, dialog .more")) close.onclick = () => close.closest("dialog").close();
  detail.querySelector(".add").onclick = () => add(selected);
  recover.onclick = () => {
    if (!removed || counts.has(removed.id) || !find(removed.id)?.valid) return;
    counts.set(removed.id, removed.quantity);
    removed = null;
    refresh("Pieza recuperada.");
    download.focus();
  };
  download.onclick = () => {
    refresh();
    if (download.disabled) return;
    const summary = [text(get(".wordmark")), text(get("h1")), "",
      ...lines().map(item => item.quantity + " × " + item.name + " · " + money(item.cents) + " = " + money(item.amount)),
      "", "Total " + text(get("#total")), text(get(".note")), ""].join("\n");
    const a = element("a");
    a.download = "cesta.txt";
    a.href = URL.createObjectURL(new Blob([summary], { type: "text/plain;charset=utf-8" }));
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1500);
  };
  window.addEventListener("vitruvius:preview-updated", () => {
    if (order.value !== "studio") order.onchange();
    refresh();
    if (detail.open) {
      const item = find(selected);
      if (item) show(item);
      else detail.close();
    }
  });
  refresh();
})();
