// Background music ("Brick Breaker's Loop", from music-data.js) and synthesized effects, with Web Audio.
(function () {
  // freq: converts a note name such as "C#4" into its frequency in Hz (A4 = 440)
  const freq = name => {
    const [, n, octave] = name.match(/^([A-G]#?)(\d)$/);
    const index = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"].indexOf(n);
    return 440 * Math.pow(2, (index - 9) / 12 + Number(octave) - 4);
  };
  // effect: [wave, notes, seconds per note]
  const EFFECTS = {
    move: ["square", "C4", 0.03], rotate: ["square", "E4 A4", 0.03], hold: ["triangle", "G4 C4", 0.06],
    lock: ["triangle", "C3 G2", 0.05], drop: ["square", "G3 C3 G2", 0.035],
    clear: ["square", "C5 E5 G5 C6", 0.06], quad: ["square", "C5 G5 C6 E6 G6 E6 G6 C7", 0.07],
    level: ["square", "G4 C5 E5 G5 E5 G5", 0.09], over: ["triangle", "G4 F4 D#4 D4 C4 G3 C3", 0.16],
  };
  const VOLUME = 0.45, LOOP_START = 0.16; // the loop skips the opening silence

  let context, master, analyser, muted = false;
  let song, source, playing = false, position = 0, startedAt = 0;
  try { muted = localStorage.getItem("muted") === "1"; } catch { /* storage unavailable */ }

  // init: creates the audio graph once and decodes the background music
  function init() {
    if (context) return;
    context = new AudioContext();
    master = context.createGain();
    master.gain.value = muted ? 0 : 1;
    analyser = context.createAnalyser();
    master.connect(analyser).connect(context.destination);
    const bytes = Uint8Array.from(atob(window.MUSIC_MP3), c => c.charCodeAt(0));
    context.decodeAudioData(bytes.buffer).then(buffer => {
      song = buffer;
      if (playing) startSource(); // play was pressed while still decoding
    }, error => console.error("music:", error));
  }

  // tone: plays one synthesized note with a short fade in and fade out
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

  // startSource: starts the looping music from the saved position
  function startSource() {
    source = context.createBufferSource();
    source.buffer = song;
    source.loop = true;
    source.loopStart = LOOP_START;
    source.loopEnd = song.duration;
    const gain = context.createGain();
    gain.gain.value = VOLUME;
    source.connect(gain).connect(master);
    startedAt = context.currentTime - position;
    source.start(0, position);
  }

  // stopping keeps the position, so the song resumes where it paused
  // stopMusic: stops the music and remembers where it was
  function stopMusic() {
    playing = false;
    if (!source) return;
    position = context.currentTime - startedAt;
    if (position >= song.duration)
      position = LOOP_START + (position - LOOP_START) % (song.duration - LOOP_START);
    source.stop();
    source.disconnect();
    source = undefined;
  }

  // startMusic: starts or resumes the music; fromStart rewinds it
  function startMusic(fromStart) {
    init();
    context.resume();
    stopMusic();
    if (fromStart) position = 0;
    playing = true;
    if (song) startSource();
  }

  // play: plays a named sound effect as a sequence of notes
  function play(name) {
    init();
    const [wave, notes, length] = EFFECTS[name];
    notes.split(" ").forEach((n, i) =>
      tone(master, wave, freq(n), context.currentTime + i * length, length, wave === "square" ? 0.1 : 0.22));
  }

  // toggle: flips mute, saves the choice and returns the new value
  function toggle() {
    muted = !muted;
    if (master) master.gain.value = muted ? 0 : 1;
    try { localStorage.setItem("muted", muted ? "1" : "0"); } catch { /* storage unavailable */ }
    return muted;
  }

  // loudness of what is playing right now (used by the tests)
  // loudness: peak level of the current audio output
  function loudness() {
    if (!analyser) return 0;
    const data = new Float32Array(analyser.fftSize);
    analyser.getFloatTimeDomainData(data);
    return Math.max(...data.map(Math.abs));
  }

  init(); // decode the song before the first game

  window.Sound = {
    startMusic, stopMusic, play, toggle, loudness,
    get muted() { return muted; },
    get musicPlaying() { return playing; },
  };
})();
