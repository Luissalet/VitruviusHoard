// A small orthographic diorama. Geometry and planting depend on the station, never on the clock.
function drawBasin(canvas, percent, station, quarterTurns) {
  // Prefer a stable software raster for repeatable captures of the small terrain facets.
  const ctx = canvas.getContext("2d", {willReadFrequently: true});
  const { sin, cos, abs, max, min, exp, floor } = Math;
  const n = 64;
  const water = percent * .0042 + .042;
  const random = (x, y) => {
    const value = sin(x * 127.1 + y * 311.7 + station * 42.7) * 43758.5453;
    return value - floor(value);
  };
  const hill = (x, y, width, depth) => exp(-((x / width) ** 2 + (y / depth) ** 2));
  function point(i, j) {
    for (let t = 0; t < quarterTurns; t++) [i, j] = [n - j, i];
    const x = (i + (i && i !== n ? .46 * (random(i, j) - .5) : 0)) / n;
    const y = (j + (j && j !== n ? .46 * (random(j, i) - .5) : 0)) / n;
    let u = x, v = y;
    for (let t = 0; t < quarterTurns; t++) [u, v] = [v, 1 - u];
    const bend = .5 + sin(y * 6.4 + station * .45) * .145 + cos(16 * y) * .04;
    const width = .075 + .165 * hill(0, y - .59, 1, .265) + .022 * sin(y * 23);
    const bank = abs(x - bend) / width;
    const ridge = .61 * hill(x - .18, y - .21, .29, .3) +
      .48 * hill(x - .84, y - .13, .18, .24) + .15 * sin(x * 18 + y * 11) * cos(y * 16);
    const rock = .043 * (sin(41 * x - 17 * y) + cos(38 * y)) + .05 * random(i, j);
    const altitude = .057 + min(1, bank ** 1.55 * .47) * (.57 + ridge + rock)
      + .105 * sin(13 * x + 7 * y) * sin(23 * y) * min(1, bank);
    return {u, v, h: max(.048, altitude), tree: random(i + 8, j), size: random(j, i)};
  }
  const project = ({u, v, h}) => [580 + (u - v) * 536, 337 + (u + v) * 238 - h * 258];
  const rgb = values => "rgb(" + values.map(value => Math.round(min(255, max(0, value)))).join(",") + ")";
  function polygon(vertices, color) {
    ctx.beginPath();
    for (const vertex of vertices) ctx.lineTo(...project(vertex));
    ctx.closePath();
    ctx.fillStyle = ctx.strokeStyle = color;
    ctx.fill();
    ctx.stroke();
  }
  // Clip each sloping face at the waterline so the lake has a horizontal surface.
  function shore(vertices, dry) {
    const result = [];
    let a = vertices.at(-1);
    for (const b of vertices) {
      if ((a.h >= water) !== (b.h >= water)) {
        const f = (water - a.h) / (b.h - a.h);
        result.push({u: a.u + f * (b.u - a.u), v: a.v + f * (b.v - a.v), h: water});
      }
      if ((b.h >= water) === dry) result.push(dry ? b : {...b, h: water});
      a = b;
    }
    return result;
  }
  function face(a, b, c) {
    const height = (a.h + b.h + c.h) / 3;
    const light = min(1.24, max(.6, 1 + (c.h - b.h) * 2.45));
    const vertices = [a, b, c];
    const land = shore(vertices, true);
    if (land.length) {
      const base = height < water + .048 ? [236, 212, 153] : height < .46 ? [159, 186, 128] :
        height < .59 ? [111, 158, 120] : height < .74 ? [85, 133, 111] :
        height < .92 ? [130, 148, 143] : height < 1 ? [170, 182, 180] : [232, 241, 238];
      polygon(land, rgb(base.map(value => value * light)));
    }
    const lake = shore(vertices, false);
    if (lake.length) {
      const depth = min(1, max(0, (water - height) * 4));
      const glint = 4 * sin(100 * (a.u + a.v));
      polygon(lake, rgb([52 - 43 * depth, 199 - 76 * depth + glint, 201 - 41 * depth + glint]));
    }
  }
  function strata(a, b, dark) {
    const surface = p => ({...p, h: max(water, p.h)});
    let top = [surface(a), surface(b)];
    const layers = [[.1, "#b98556", "#dbaf78"], [.29, "#8c644d", "#b58b66"], [.34, "#cea272", "#ebc698"],
      [.61, "#886a59", "#aa8a6c"], [.68, "#735748", "#99785f"], [1, "#5f534e", "#8c7869"]];
    for (const [part, left, right] of layers) {
      const bottom = [a, b].map(p => ({...p, h: p.h * (1 - part) - .17 * part}));
      polygon([...top, bottom[1], bottom[0]], dark ? left : right);
      top = bottom;
    }
    if (a.h < water || b.h < water) polygon([surface(a), surface(b), b, a], dark ? "#06648a" : "#1288a7");
  }

  ctx.clearRect(0, 0, canvas.width, canvas.height);
  ctx.lineWidth = 1;
  ctx.lineJoin = "round";
  const mesh = Array.from({length: n + 1}, (_, i) => Array.from({length: n + 1}, (_, j) => point(i, j)));
  for (let row = 0; row <= 2 * n - 2; row++) {
    for (let i = max(0, row - n + 1); i <= min(row, n - 1); i++) {
      const j = row - i;
      const a = mesh[i][j], b = mesh[i + 1][j], c = mesh[i][j + 1], d = mesh[i + 1][j + 1];
      if (quarterTurns % 2) {
        face(b, d, a);
        face(c, d, a);
      } else {
        face(a, b, c);
        face(d, b, c);
      }
      if (j === n - 1) strata(c, d, true);
      if (i === n - 1) strata(b, d, false);
      if (d.h < water - .05 && random(i, j) > .91) {
        const [x, y] = project({...d, h: water});
        ctx.fillStyle = "rgba(235,255,255,.62)";
        ctx.fillRect(x - 9, y - 2, 12, 1.6);
      } else if (d.h > water + .065 && d.h < .78 && d.tree > .61) {
        const [x, y] = project(d), size = 10 + 16 * d.size;
        ctx.fillStyle = "#215447";
        ctx.beginPath();
        ctx.moveTo(x, y - size);
        ctx.lineTo(x + size * .25, y);
        ctx.lineTo(x - size * .25, y);
        ctx.fill();
        ctx.fillStyle = "#438466";
        ctx.beginPath();
        ctx.moveTo(x, y - size);
        ctx.lineTo(x, y - 2);
        ctx.lineTo(x - size * .25, y);
        ctx.fill();
      }
    }
  }
}
