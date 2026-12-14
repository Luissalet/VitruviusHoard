(() => {
  const el = id => document.getElementById(id);
  const tracks = [...document.querySelectorAll(".track")];
  const keys = tracks.map(track => [...track.querySelectorAll(".pad")]);
  const presets = [
    { bpm: 112, swing: 12, mute: "0000",
      rows: ["2000001010000010", "0000200000012000", "1010201010102010", "0001000000100001"] },
    { bpm: 84, swing: 32, mute: "0000",
      rows: ["2001000000200100", "0000100100002000", "2010100120101001", "0010000000000010"] },
    { bpm: 132, swing: 0, mute: "0000",
      rows: ["2000100020001000", "0000200000002001", "0020002000200020", "1001001000100100"] },
  ];
  const equal = (a, b) => a.bpm === b.bpm && a.swing === b.swing && a.mute === b.mute &&
    a.rows.every((row, i) => row === b.rows[i]);
  const put = (row, index, value) => row.slice(0, index) + value + row.slice(index + 1);
  const notify = text => { el("status").textContent = text; };
  const undo = [], redo = [];
  let song = presets[0];
  let accent = false;
  let pcm, context, source, start, frame;
  let loading = 0;
  let playing = false;

  function scope() {
    const bars = [];
    for (let bar = 0; bar < 600; bar++) {
      let high = 0, low = 0;
      const end = Math.floor((bar + 1) * pcm.length / 600);
      for (let i = Math.floor(bar * pcm.length / 600); i < end; i++) {
        high = Math.max(high, pcm[i]);
        low = Math.min(low, pcm[i]);
      }
      bars.push("M" + (2 * bar + 1) + " " + (71 - Math.round(high / 455)) +
        "V" + (73 - Math.round(low / 455)));
    }
    el("peaks").setAttribute("d", bars.join(""));
    el("duration").textContent = (pcm.length / Percussion.rate).toFixed(2).replace(".", ",") + " s";
  }

  function progress() {
    const phase = ((context.currentTime - start) / source.buffer.duration) % 1;
    let step = 0;
    while (step < 15 && Percussion.position(step + 1, song.swing) <= phase) step++;
    el("cursor").style.left = (phase * 100) + "%";
    for (const lane of keys) lane.forEach((pad, i) => pad.toggleAttribute("data-current", i === step));
    frame = requestAnimationFrame(progress);
  }

  function stop() {
    playing = false;
    cancelAnimationFrame(frame);
    if (source) source.stop();
    source = null;
    el("cursor").hidden = true;
    document.querySelectorAll("[data-current]").forEach(node => node.removeAttribute("data-current"));
    el("play").setAttribute("aria-pressed", "false");
    el("play").querySelector("b").textContent = "Reproducir";
  }

  function loop() {
    const buffer = context.createBuffer(1, pcm.length, Percussion.rate);
    const channel = buffer.getChannelData(0);
    pcm.forEach((value, i) => { channel[i] = value / 32768; });
    const now = context.currentTime;
    const phase = source ? ((now - start) / source.buffer.duration) % 1 : 0;
    if (source) source.stop(now);
    source = context.createBufferSource();
    source.buffer = buffer;
    source.loop = true;
    source.connect(context.destination);
    start = now - phase * buffer.duration;
    source.start(now, phase * buffer.duration);
    cancelAnimationFrame(frame);
    el("cursor").hidden = false;
    progress();
  }

  el("play").addEventListener("click", async () => {
    if (playing) return stop();
    playing = true;
    el("play").setAttribute("aria-pressed", "true");
    el("play").querySelector("b").textContent = "Detener";
    try {
      context ??= new AudioContext();
      await context.resume();
      if (playing && !source) loop();
    } catch {
      stop();
      notify("No se pudo reproducir el audio. Puedes guardar el WAV.");
    }
  });
  document.addEventListener("visibilitychange", () => { if (document.hidden) stop(); });
  window.addEventListener("pagehide", stop);

  function render() {
    const preset = presets.findIndex(item => equal(item, song));
    el("pattern").value = preset < 0 ? "custom" : String(preset);
    el("bpm").value = song.bpm;
    el("swing").value = song.swing;
    el("settings").value = JSON.stringify(Percussion.validate(song));
    el("percent").textContent = song.swing + " %";
    el("undo").disabled = !undo.length;
    el("redo").disabled = !redo.length;
    let count = 0;
    tracks.forEach((track, row) => {
      const mute = track.querySelector(".mute");
      const name = mute.textContent.trim();
      const quiet = song.mute[row] === "1";
      mute.setAttribute("aria-pressed", String(quiet));
      mute.setAttribute("aria-label", "Silenciar " + name);
      mute.title = quiet ? "Activar " + name : "Silenciar " + name;
      track.toggleAttribute("data-muted", quiet);
      keys[row].forEach((pad, step) => {
        const level = Number(song.rows[row][step]);
        if (level && !quiet) count++;
        pad.setAttribute("aria-pressed", String(level !== 0));
        pad.setAttribute("aria-label", name + " · Paso " + (step + 1) + " · " + ["Vacío", "Golpe", "Acento"][level]);
        pad.toggleAttribute("data-accent", level === 2);
      });
    });
    el("count").textContent = count + (count === 1 ? " golpe" : " golpes");
    el("play").disabled = !count;
    el("clear").disabled = !song.rows.some(row => /[12]/.test(row));
    pcm = Percussion.mix(song);
    scope();
    if (!count) stop();
    else if (source) loop();
  }

  function change(next, message = "") {
    loading++;
    if (!equal(next, song)) {
      undo.push(song);
      if (undo.length > 80) undo.shift();
      redo.length = 0;
      song = next;
    }
    notify(message);
    render();
  }

  function restore(from, to) {
    if (!from.length) return;
    loading++;
    to.push(song);
    song = from.pop();
    notify("");
    render();
  }

  el("undo").onclick = () => restore(undo, redo);
  el("redo").onclick = () => restore(redo, undo);
  el("pattern").onchange = event => change(presets[Number(event.target.value)]);
  el("clear").onclick = () => change({ ...song, rows: song.rows.map(() => "0".repeat(16)) });
  el("accent").onclick = () => {
    accent = !accent;
    el("accent").setAttribute("aria-pressed", String(accent));
    notify(accent ? "Pulsa un paso para marcarlo. Vuelve a pulsar para quitar el acento." : "");
  };
  el("bpm").onchange = event => {
    const bpm = event.target.valueAsNumber;
    if (Number.isInteger(bpm) && bpm >= 60 && bpm <= 180) change({ ...song, bpm });
    else {
      event.target.value = song.bpm;
      notify("Elige un tempo entero entre 60 y 180 BPM.");
    }
  };
  el("swing").oninput = event => { el("percent").textContent = event.target.value + " %"; };
  el("swing").onchange = event => change({ ...song, swing: event.target.valueAsNumber });

  tracks.forEach((track, row) => {
    track.querySelector(".mute").onclick = () =>
      change({ ...song, mute: put(song.mute, row, song.mute[row] === "1" ? "0" : "1") });
    keys[row].forEach((pad, step) => {
      pad.onclick = () => {
        const rows = song.rows.slice();
        const value = rows[row][step];
        const next = accent ? (value === "2" ? "1" : "2") : (value === "0" ? "1" : "0");
        rows[row] = put(rows[row], step, next);
        change({ ...song, rows });
      };
      pad.onfocus = () => keys[row].forEach(key => { key.tabIndex = key === pad ? 0 : -1; });
      pad.onkeydown = event => {
        const jump = {ArrowLeft: [row, (step + 15) % 16], ArrowRight: [row, (step + 1) % 16],
          ArrowUp: [(row + 3) % 4, step], ArrowDown: [(row + 1) % 4, step], Home: [row, 0], End: [row, 15]}[event.key];
        if (!jump) return;
        event.preventDefault();
        keys[jump[0]][jump[1]].focus();
      };
    });
  });

  el("settings").onclick = event => event.target.select();
  el("settings").onfocus = event => event.target.select();
  el("save").onclick = () => {
    const link = document.createElement("a");
    link.href = URL.createObjectURL(new Blob([Percussion.wav(song, pcm)], { type: "audio/wav" }));
    link.download = "pulso-" + song.bpm + ".wav";
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 5000);
    notify("El WAV incluye el patrón editable.");
  };
  el("open").onclick = () => el("source").click();
  el("source").onchange = async event => {
    const file = event.target.files[0];
    event.target.value = "";
    if (!file) return;
    const ticket = ++loading;
    try {
      if (file.size > 400000) throw new Error("size");
      const next = Percussion.read(await file.arrayBuffer());
      if (loading === ticket) change(next, "Patrón recuperado del WAV.");
    } catch {
      if (loading === ticket) notify("Elige un WAV que hayas guardado aquí con su patrón editable.");
    }
  };
  try {
    const initial = JSON.parse(el("pulso-v1").textContent);
    if (JSON.stringify(initial) !== "{}") song = Percussion.validate(initial);
  } catch {
    notify("Patrón inicial no válido. Se ha cargado el primero.");
  }
  const saved = song;
  el("pulso-v1").vitruviusStart = () => ({ saved_settings: saved, start_settings: song });
  render();
})();
