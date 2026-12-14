// Every coordinate is in print space. Nothing depends on the clock, viewport or device fonts.
window.Pliego = (() => {
  const inks = {
    tinta: ["Bermellón", "#f7edd6", "#19242a", "#f04420", "#edab2a"],
    azul: ["Ultramar", "#e4ecea", "#162fbd", "#ff692f", "#83bbd7"],
    bosque: ["Musgo", "#ebedd1", "#153d37", "#8dbe35", "#e69c52"],
    noche: ["Medianoche", "#201d36", "#e6dacd", "#ea78ac", "#6750df"],
    uva: ["Ciruela", "#ffdfd3", "#5a204d", "#ec5636", "#efa928"],
  };
  const names = { orbita: "Órbita", oleaje: "Oleaje", mosaico: "Mosaico" };
  const number = n => Number(n.toFixed(2));
  const pad = n => String(n).padStart(2, "0");

  function orbit({ version, density }, [paper, ink, accent, gold]) {
    const n = 20 + density * 5;
    const turn = (version * 47 + 57) % 360;
    let art = '<g transform="rotate(' + turn + ' 400 400)">';
    art += circle(551, 259, 182, accent) + circle(149, 603, 60, gold);
    // Offset ellipses precess around the same point. Thinner strokes keep
    // the centre legible as the number of loops increases.
    const pitch = 125 + version * 11 % 76;
    for (let i = 0; i < n; i++) {
      const angle = number(360 * i / n);
      art += '<ellipse cx="400" cy="298" rx="316" ry="' + pitch + '" transform="rotate(' +
        angle + ' 400 400)" stroke="' + ink + '" stroke-width="' + number(207 / n) + '" fill="none"/>';
    }
    return art + circle(400, 400, Math.max(12, pitch - 122), paper) + "</g>";
  }

  function circle(x, y, r, color) {
    return '<circle cx="' + x + '" cy="' + y + '" r="' + r + '" fill="' + color + '"/>';
  }

  function waves({ version, density }, [paper, ink, accent, gold]) {
    const rows = 10 + density * 4;
    const phase = version * 2.4;
    let art = circle(145 + (version * 73 % 520), 236, 205, accent);
    for (let i = 0; i <= rows; i++) {
      const t = i / rows;
      let path = "M-10 820";
      for (let x = -10; x <= 810; x += 5) {
        const a = x / 800;
        const y = 287 + 565 * t + (1 - t * .6) *
          (Math.sin(a * 6 + phase + t * 5) * 112 + Math.sin(a * 12 - phase + t * 6) * 65);
        path += "L" + x + " " + number(y);
      }
      const color = i === Math.floor(rows * .55) ? gold : ink;
      art += '<path d="' + path + 'V820Z" stroke="' + color + '" stroke-width="' +
        number(5 + 160 / rows) + '" fill="' + paper + '"/>';
    }
    return art;
  }

  function tiles({ version, density }, [paper, ink, accent, gold]) {
    const side = density + 2;
    const size = 800 / side;
    let seed = version;
    const next = limit => {
      seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
      return Math.floor(seed / 4294967296 * limit);
    };
    let art = "";
    for (let i = 0; i < side * side; i++) {
      const color = [ink, ink, ink, accent, gold][next(5)];
      const shape = next(5);
      const x = number((i % side) * size), y = number(Math.floor(i / side) * size);
      art += '<g transform="translate(' + x + " " + y + ") scale(" + (size / 100).toFixed(5) +
        ") rotate(" + (next(4) * 90) + ' 50 50)">';
      if (shape === 0) art += circle(50, 50, 49, color);
      else if (shape === 1) art += '<path d="M0 0H100L0 100Z" fill="' + color + '"/>';
      else {
        art += '<path d="M0 0H100A100 100 0 0 1 0 100Z" fill="' + color + '"/>';
        if (shape === 2) art += '<path d="M0 0H50A50 50 0 0 1 0 50Z" fill="' + paper + '"/>';
      }
      art += "</g>";
    }
    return art;
  }

  const render = { orbita: orbit, oleaje: waves, mosaico: tiles };
  function artwork(state) {
    const [, ...colors] = inks[state.inks];
    return '<svg width="800" height="800" viewBox="0 0 800 800" xmlns="http://www.w3.org/2000/svg" overflow="hidden">' +
      '<rect width="800" height="800" fill="' + colors[0] + '"/>' + render[state.pattern](state, colors) + "</svg>";
  }

  const validText = (value, limit) => typeof value === "string" && value.length <= limit &&
    !/[\u0000-\u001f\ud800-\udfff\ufffe\uffff]/u.test(value);

  function recipe(raw) {
    const { pattern, inks: set, version, density, shape, title, caption } = raw;
    if (!Object.hasOwn(names, pattern) || typeof pattern !== "string" ||
        !Object.hasOwn(inks, set) || typeof set !== "string" ||
        !["print", "square"].includes(shape) || !validText(title, 24) || !validText(caption, 58) ||
        !Number.isInteger(version) || version < 1 || version > 99 ||
        !Number.isInteger(density) || density < 1 || density > 9) throw new Error("Receta no válida");
    return { pattern, inks: set, version, density, shape, title, caption };
  }

  function read(source) {
    // Read only the bounded recipe. Never display or insert the supplied markup.
    const match = /<metadata id="pliego-v1">([^<]{1,2048})<\/metadata>/.exec(source);
    if (!match) throw new Error("Sin receta");
    return recipe(JSON.parse(decodeURIComponent(match[1])));
  }

  const escape = value => value.replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll(">", "&gt;");

  // Give the SVG explicit line lengths so substitute fonts stay inside the margins.
  function line(text, x, y, size, width, bold) {
    if (!text.trim()) return "";
    const em = [...text].reduce((sum, ch) => sum + (/[ilI¡!|.,: '·]/.test(ch) ? .26 :
      /[MWmw]|[^\u0000-\u024f]/u.test(ch) ? .86 : /[A-Z]/.test(ch) ? .71 : .54), 0);
    const font = Math.min(size, width / em);
    return '<text x="' + x + '" y="' + y + '" font-weight="' + (bold ? "700" : "400") +
      '" font-size="' + number(font) + '" textLength="' + number(font * em) +
      '" lengthAdjust="spacingAndGlyphs">' + escape(text) + "</text>";
  }

  function print(raw) {
    const state = recipe(raw);
    const [, paper, ink, accent, gold] = inks[state.inks];
    const square = state.shape === "square";
    const height = square ? 800 : 1000;
    const side = square ? 532 : 724;
    const rule = height - 79;
    const mark = names[state.pattern].toUpperCase() + "  /  " + pad(state.version);
    return '<svg xmlns="http://www.w3.org/2000/svg" width="800" height="' + height +
      '" viewBox="0 0 800 ' + height + '">' +
      '<metadata id="pliego-v1">' + encodeURIComponent(JSON.stringify(state)) + "</metadata>" +
      "<title>" + escape(state.title || names[state.pattern]) + "</title>" +
      '<rect width="800" height="' + height + '" fill="' + paper + '"/>' +
      '<g transform="translate(' + ((800 - side) / 2) + ' 32) scale(' + side / 800 + ')">' + artwork(state) + "</g>" +
      '<g font-family="Arial, Helvetica, sans-serif" fill="' + ink + '">' +
      line(state.title, 34, rule - 37, square ? 114 : 125, 730, true) +
      '<path d="M38 ' + rule + 'h724" stroke="' + ink + '" stroke-width="3"/>' +
      line(state.caption, 38, rule + 41, 22, 505, false) +
      line(mark, 570, rule + 41, 18, 137, true) +
      circle(731, rule + 34, 10, gold) + circle(752, rule + 34, 10, accent) +
      "</g></svg>\n";
  }

  return { names, inks, artwork, recipe, read, print };
})();
