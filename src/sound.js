// Original 8-bit style music and effects, synthesized with Web Audio (no audio files).
(function () {
  const freq = name => {
    const [, n, octave] = name.match(/^([A-G]#?)(\d)$/);
    const index = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"].indexOf(n);
    return 440 * Math.pow(2, (index - 9) / 12 + Number(octave) - 4);
  };
  // "C4 E4:2 -" -> [note or null, length in steps]
  const parse = text => text.trim().split(/\s+/).map(token => {
    const [n, length] = token.split(":");
    return [n === "-" ? null : freq(n), Number(length || 1)];
  });
  const TRACKS = [
    { wave: "square", volume: 0.07, notes: parse(`
      C5 E5 G5:2 F5 E5 D5:2  A4 C5 F5:2 E5 D5 C5:2  G4 C5 E5 G5 A5:2 G5:2  F5 D5 B4 D5 C5:4
      A5:2 G5 E5 F5:2 E5 C5  D5 E5 F5 A5 G5:4  E5 G5 C6:2 B5 G5 A5:2  F5 E5 D5 B4 C5:4`) },
    { wave: "triangle", volume: 0.16, notes: parse(`
      C3:2 G3:2 C3:2 G3:2  F2:2 C3:2 F2:2 C3:2  C3:2 G3:2 A2:2 E3:2  G2:2 D3:2 C3:2 G3:2
      F2:2 C3:2 A2:2 E3:2  D3:2 A2:2 G2:2 D3:2  C3:2 G3:2 F2:2 C3:2  G2:2 D3:2 C3:4`) },
  ];
  // effect: [wave, notes, seconds per note]
  const EFFECTS = {
    move: ["square", "C4", 0.03], rotate: ["square", "E4 A4", 0.03], hold: ["triangle", "G4 C4", 0.06],
    lock: ["triangle", "C3 G2", 0.05], drop: ["square", "G3 C3 G2", 0.035],
    clear: ["square", "C5 E5 G5 C6", 0.06], quad: ["square", "C5 G5 C6 E6 G6 E6 G6 C7", 0.07],
    level: ["square", "G4 C5 E5 G5 E5 G5", 0.09], over: ["triangle", "G4 F4 D#4 D4 C4 G3 C3", 0.16],
  };
  const STEP = 0.14; // seconds

  let context, master, musicBus, analyser, timer, muted = false;
  let cursors, tempo = 1;
  try { muted = localStorage.getItem("muted") === "1"; } catch { /* storage unavailable */ }

  function init() {
    if (context) return;
    context = new AudioContext();
    master = context.createGain();
    master.gain.value = muted ? 0 : 1;
    analyser = context.createAnalyser();
    master.connect(analyser).connect(context.destination);
  }

  function tone(bus, wave, hz, start, length, volume) {
    const osc = context.createOscillator(), gain = context.createGain();
    osc.type = wave;
    osc.frequency.value = hz;
    gain.gain.setValueAtTime(0, start);
    gain.gain.linearRampToValueAtTime(volume, start + 0.005);
    gain.gain.setValueAtTime(volume, start + length * 0.7);
    gain.gain.linearRampToValueAtTime(0, start + length);
    osc.connect(gain).connect(bus);
    osc.start(start);
    osc.stop(start + length);
  }

  // schedules the notes that begin in the next fraction of a second
  function schedule() {
    TRACKS.forEach((track, i) => {
      const cursor = cursors[i];
      while (cursor.time < context.currentTime + 0.2) {
        const [hz, steps] = track.notes[cursor.index];
        const length = steps * STEP / tempo;
        if (hz) tone(musicBus, track.wave, hz, cursor.time, length, track.volume);
        cursor.time += length;
        cursor.index = (cursor.index + 1) % track.notes.length;
      }
    });
  }

  function stopMusic() {
    clearInterval(timer);
    timer = undefined;
    if (musicBus) musicBus.disconnect(); // silences notes already scheduled
    musicBus = undefined;
  }

  function startMusic(fromStart) {
    init();
    context.resume();
    stopMusic();
    musicBus = context.createGain();
    musicBus.connect(master);
    if (fromStart || !cursors) cursors = TRACKS.map(() => ({ index: 0, time: 0 }));
    // after a pause both voices restart together from the top of the tune
    else cursors.forEach(c => { c.index = 0; });
    cursors.forEach(c => { c.time = context.currentTime + 0.05; });
    schedule();
    timer = setInterval(schedule, 40);
  }

  function play(name) {
    init();
    const [wave, notes, length] = EFFECTS[name];
    notes.split(" ").forEach((n, i) =>
      tone(master, wave, freq(n), context.currentTime + i * length, length, wave === "square" ? 0.1 : 0.22));
  }

  function toggle() {
    muted = !muted;
    if (master) master.gain.value = muted ? 0 : 1;
    try { localStorage.setItem("muted", muted ? "1" : "0"); } catch { /* storage unavailable */ }
    return muted;
  }

  // loudness of what is playing right now (used by the tests)
  function loudness() {
    if (!analyser) return 0;
    const data = new Float32Array(analyser.fftSize);
    analyser.getFloatTimeDomainData(data);
    return Math.max(...data.map(Math.abs));
  }

  window.Sound = {
    startMusic, stopMusic, play, toggle, loudness,
    setLevel(level) { tempo = Math.min(1.6, 1 + (level - 1) * 0.05); },
    get muted() { return muted; },
    get musicPlaying() { return timer !== undefined; },
  };
})();
