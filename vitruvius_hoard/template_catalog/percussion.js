// One PCM buffer drives the display, playback and export. No sample downloads.
const Percussion = (() => {
  const rate = 44100;
  const tau = Math.PI * 2;
  const length = song => Math.round(rate * 240 / song.bpm);
  const position = (step, swing) => (step + (step % 2) * swing / 100) / 16;

  function validate(value) {
    const { bpm, swing, rows, mute } = value;
    if (!Number.isInteger(bpm) || bpm < 60 || bpm > 180 ||
        !Number.isInteger(swing) || swing < 0 || swing > 60 ||
        !Array.isArray(rows) || rows.length !== 4 ||
        !rows.every(row => typeof row === "string" && /^[012]{16}$/.test(row)) ||
        typeof mute !== "string" || !/^[01]{4}$/.test(mute)) throw new Error("pattern");
    return { bpm, swing, rows: rows.slice(), mute };
  }

  // Precompute four short voices. The noise source starts at the same seed on every load.
  function voice(track) {
    const samples = new Float32Array(Math.round(rate * [.42, .24, .12, .14][track]));
    let seed = 4721 + track;
    let last = 0;
    for (let i = 0; i < samples.length; i++) {
      const t = i / rate;
      seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
      const noise = seed / 2147483648 - 1;
      const high = noise - last;
      last = noise;
      let v;
      if (track === 0) {
        v = Math.sin(tau * (52 * t + 2.8 * (1 - Math.exp(-65 * t)))) * Math.exp(-12 * t);
      } else if (track === 1) {
        v = .42 * Math.sin(tau * 178 * t) * Math.exp(-37 * t) + .58 * noise * Math.exp(-21 * t);
      } else if (track === 2) {
        v = .24 * high * Math.exp(-44 * t);
      } else {
        v = (.38 * Math.sin(tau * 816 * t) + .18 * Math.sin(tau * 1255 * t)) * Math.exp(-40 * t);
      }
      samples[i] = v * Math.min(1, i / 22, (samples.length - i - 1) / 160);
    }
    return samples;
  }

  const voices = [0, 1, 2, 3].map(voice);

  function mix(song) {
    const output = new Float32Array(length(song));
    song.rows.forEach((row, track) => {
      if (song.mute[track] === "1") return;
      const sound = voices[track];
      for (let step = 0; step < 16; step++) {
        if (row[step] === "0") continue;
        const gain = row[step] === "2" ? 1 : .62;
        const offset = Math.round(position(step, song.swing) * output.length);
        for (let i = 0; i < sound.length; i++) {
          // Carry the decay of the last beat into the start of the next bar.
          output[(offset + i) % output.length] += gain * sound[i];
        }
      }
    });
    const pcm = new Int16Array(output.length);
    for (let i = 0; i < pcm.length; i++) pcm[i] = Math.round(31000 * Math.tanh(output[i]));
    return pcm;
  }

  // A private RIFF chunk follows the audio. Ordinary WAV players skip it.
  function wav(song, pcm) {
    const meta = new TextEncoder().encode(JSON.stringify({version: 1, song: validate(song)}));
    const offset = 44 + pcm.byteLength;
    const bytes = new Uint8Array(offset + 8 + meta.length + meta.length % 2);
    const view = new DataView(bytes.buffer);
    const tag = (n, text) => bytes.set(new TextEncoder().encode(text), n);
    const word = (n, value) => view.setUint32(n, value, true);
    tag(0, "RIFF"); word(4, bytes.length - 8); tag(8, "WAVEfmt "); word(16, 16);
    view.setUint16(20, 1, true); view.setUint16(22, 1, true);
    word(24, rate); word(28, rate * 2);
    view.setUint16(32, 2, true); view.setUint16(34, 16, true);
    tag(36, "data"); word(40, pcm.byteLength);
    pcm.forEach((sample, i) => view.setInt16(44 + 2 * i, sample, true));
    tag(offset, "plso"); word(offset + 4, meta.length);
    bytes.set(meta, offset + 8);
    return bytes;
  }

  function read(buffer) {
    const bytes = new Uint8Array(buffer);
    const view = new DataView(buffer);
    const word = n => view.getUint32(n, true);
    const text = (n, size) => new TextDecoder().decode(bytes.subarray(n, n + size));
    const offset = 44 + word(40);
    if (text(0, 4) !== "RIFF" || word(4) !== bytes.length - 8 || text(8, 8) !== "WAVEfmt " ||
        text(36, 4) !== "data" || text(offset, 4) !== "plso") throw new Error("wav");
    const size = word(offset + 4);
    if (size > 512 || offset + 8 + size + size % 2 !== bytes.length) throw new Error("size");
    const settings = JSON.parse(text(offset + 8, size));
    if (settings.version !== 1) throw new Error("version");
    const song = validate(settings.song);
    const short = n => view.getUint16(n, true);
    if (length(song) * 2 !== word(40) || word(16) !== 16 || short(20) !== 1 || short(22) !== 1 ||
        word(24) !== rate || word(28) !== rate * 2 || short(32) !== 2 || short(34) !== 16) {
      throw new Error("format");
    }
    return song;
  }

  return { rate, position, validate, mix, wav, read };
})();
