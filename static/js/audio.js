/* 1600s Ottoman / Classical Turkish Instrumental (Hicaz Makâmı) + Crisp SFX Engine */
(function (global) {
  let ctx = null;
  let masterGain = null;
  let limiter = null;
  let musicBus = null;
  let sfxBus = null;
  let reverbNode = null;
  let reverbFilter = null;
  let reverbSend = null;
  let musicReverbSend = null;
  let sfxReverbSend = null;

  let musicWanted = false;
  let musicVolume = 0.22;
  let sfxEnabled = true;

  let schedulerTimer = null;
  let nextNoteTime = 0;
  let stepIndex = 0;
  let droneNodes = null;

  // Hicaz Makâmı frequencies around Dügâh (D3 = 146.83 Hz) with subtle koma inflection
  const PITCH = {
    D2: 73.42,
    A2: 110.0,
    D3: 146.83,
    Eb3: 154.2,   // Dik Kürdi / Segâh-inflected flat (~ -15 cents)
    Fs3: 185.6,   // Eviç / Dik Hicaz (+5 cents)
    G3: 196.0,
    A3: 220.0,
    Bb3: 233.08,
    C4: 261.63,
    D4: 293.66,
    Eb4: 308.4,
    Fs4: 371.2,
    G4: 392.0,
    A4: 440.0,
    D5: 587.33,
    Fs5: 740.0,
  };

  // 4-phrase Peşrev / Saz Semaisi motif in serene 76 BPM (each step = 1/2 beat = ~0.395s)
  // [note, durationBeats, instrument: 'ud' | 'kanun' | 'ney' | null]
  const SCORE = [
    // Phrase 1: Dügâh'tan açılış (Ud & Kanun)
    ['D3', 1.0, 'ud'], ['Eb3', 0.5, 'ud'], ['Fs3', 0.5, 'kanun'],
    ['G3', 1.0, 'ud'], ['A3', 1.0, 'kanun'],
    ['Fs3', 0.5, 'ud'], ['G3', 0.5, 'ud'], ['Eb3', 1.0, 'kanun'],
    ['D3', 1.5, 'ud'], [null, 0.5, null],

    // Phrase 2: Nevâ & Hicaz seyri (Ney eşlikli)
    ['A3', 1.5, 'ney'], ['G3', 0.5, 'ud'],
    ['Fs3', 1.0, 'kanun'], ['G3', 0.5, 'ud'], ['A3', 0.5, 'ud'],
    ['Bb3', 1.0, 'ney'], ['A3', 0.5, 'kanun'], ['G3', 0.5, 'ud'],
    ['Fs3', 1.5, 'ud'], [null, 0.5, null],

    // Phrase 3: Gerdaniye'ye çıkış (Kanun & Ney)
    ['A3', 0.5, 'ud'], ['Bb3', 0.5, 'ud'], ['C4', 1.0, 'kanun'],
    ['D4', 1.5, 'ney'], ['C4', 0.5, 'kanun'],
    ['Bb3', 1.0, 'ud'], ['A3', 0.5, 'kanun'], ['G3', 0.5, 'ud'],
    ['A3', 1.5, 'ud'], [null, 0.5, null],

    // Phrase 4: Hicaz kararı (Dügâh'a yumuşak iniş)
    ['G3', 1.0, 'ney'], ['Fs3', 0.5, 'kanun'], ['Eb3', 0.5, 'ud'],
    ['Fs3', 1.0, 'ud'], ['Eb3', 0.5, 'kanun'], ['D3', 0.5, 'ud'],
    ['Eb3', 1.0, 'ney'], ['D3', 2.0, 'ud'],
    [null, 1.0, null],
  ];

  const STEP_SECONDS = 0.395; // ~76 BPM eighth-note pace

  function ensureContext() {
    const AC = global.AudioContext || global.webkitAudioContext;
    if (!AC) return null;
    if (!ctx) {
      ctx = new AC();
      limiter = ctx.createDynamicsCompressor();
      limiter.threshold.value = -14;
      limiter.knee.value = 18;
      limiter.ratio.value = 6;
      limiter.attack.value = 0.005;
      limiter.release.value = 0.15;

      masterGain = ctx.createGain();
      masterGain.gain.value = 0.85;
      limiter.connect(masterGain);
      masterGain.connect(ctx.destination);

      musicBus = ctx.createGain();
      musicBus.gain.value = 0.0;
      musicBus.connect(limiter);

      sfxBus = ctx.createGain();
      sfxBus.gain.value = 0.62;
      sfxBus.connect(limiter);

      // Warm 1.6s Ottoman chamber reverb (bus-level send + high-cut to avoid hiss/clipping)
      reverbNode = createImpulseReverb(ctx, 1.6, 2.8);
      reverbFilter = ctx.createBiquadFilter();
      reverbFilter.type = 'lowpass';
      reverbFilter.frequency.value = 2100;

      reverbSend = ctx.createGain();
      reverbSend.gain.value = 0.24;
      reverbNode.connect(reverbFilter);
      reverbFilter.connect(reverbSend);
      reverbSend.connect(limiter);

      musicReverbSend = ctx.createGain();
      musicReverbSend.gain.value = 0.55;
      musicBus.connect(musicReverbSend);
      musicReverbSend.connect(reverbNode);

      sfxReverbSend = ctx.createGain();
      sfxReverbSend.gain.value = 0.25;
      sfxBus.connect(sfxReverbSend);
      sfxReverbSend.connect(reverbNode);
    }
    return ctx;
  }

  function createImpulseReverb(audioCtx, duration, decay) {
    const rate = audioCtx.sampleRate;
    const len = Math.floor(rate * duration);
    const impulse = audioCtx.createBuffer(2, len, rate);
    for (let ch = 0; ch < 2; ch++) {
      const data = impulse.getChannelData(ch);
      let prev = 0;
      for (let i = 0; i < len; i++) {
        const env = Math.pow(1 - i / len, decay);
        prev = prev * 0.65 + (Math.random() * 2 - 1) * 0.35;
        data[i] = prev * env * 0.5;
      }
    }
    const convolver = audioCtx.createConvolver();
    convolver.buffer = impulse;
    return convolver;
  }

  function playUdOrKanun(freq, startTime, durSec, kind) {
    if (!ctx || !musicBus) return;
    const isKanun = kind === 'kanun';
    const osc1 = ctx.createOscillator();
    const osc2 = ctx.createOscillator();
    const filter = ctx.createBiquadFilter();
    const gain = ctx.createGain();

    osc1.type = isKanun ? 'sawtooth' : 'triangle';
    osc2.type = 'triangle';
    osc1.frequency.setValueAtTime(freq, startTime);
    osc2.frequency.setValueAtTime(freq * 1.0028, startTime); // double-course string warmth

    filter.type = 'lowpass';
    filter.frequency.setValueAtTime(isKanun ? 2400 : 1650, startTime);
    filter.frequency.exponentialRampToValueAtTime(isKanun ? 520 : 320, startTime + Math.min(durSec, 0.45));

    const peak = isKanun ? 0.14 : 0.2;
    const tail = Math.max(0.75, durSec * 1.25);
    gain.gain.setValueAtTime(0.0001, startTime);
    gain.gain.linearRampToValueAtTime(peak, startTime + 0.012);
    gain.gain.exponentialRampToValueAtTime(0.0008, startTime + tail);
    gain.gain.linearRampToValueAtTime(0.0, startTime + tail + 0.03);

    osc1.connect(filter);
    osc2.connect(filter);
    filter.connect(gain);
    gain.connect(musicBus);

    osc1.start(startTime);
    osc2.start(startTime);
    osc1.stop(startTime + tail + 0.05);
    osc2.stop(startTime + tail + 0.05);
  }

  function playNey(freq, startTime, durSec) {
    if (!ctx || !musicBus) return;
    const osc = ctx.createOscillator();
    const overtone = ctx.createOscillator();
    const vib = ctx.createOscillator();
    const vibGain = ctx.createGain();
    const gain = ctx.createGain();

    osc.type = 'sine';
    overtone.type = 'sine';
    osc.frequency.setValueAtTime(freq, startTime);
    overtone.frequency.setValueAtTime(freq * 2, startTime);

    // Subtle expressive vibrato
    vib.type = 'sine';
    vib.frequency.setValueAtTime(4.3, startTime);
    vibGain.gain.setValueAtTime(freq * 0.006, startTime);
    vib.connect(vibGain);
    vibGain.connect(osc.frequency);

    const overGain = ctx.createGain();
    overGain.gain.value = 0.18;

    const totalDur = Math.max(0.6, durSec * 1.15);
    gain.gain.setValueAtTime(0.0001, startTime);
    gain.gain.linearRampToValueAtTime(0.13, startTime + 0.22);
    gain.gain.linearRampToValueAtTime(0.11, startTime + totalDur * 0.65);
    gain.gain.exponentialRampToValueAtTime(0.0008, startTime + totalDur);
    gain.gain.linearRampToValueAtTime(0.0, startTime + totalDur + 0.03);

    osc.connect(gain);
    overtone.connect(overGain);
    overGain.connect(gain);
    gain.connect(musicBus);

    osc.start(startTime);
    overtone.start(startTime);
    vib.start(startTime);
    osc.stop(startTime + totalDur + 0.05);
    overtone.stop(startTime + totalDur + 0.05);
    vib.stop(startTime + totalDur + 0.05);
  }

  function startTanburDem() {
    if (!ctx || !musicBus || droneNodes) return;
    const d2 = ctx.createOscillator();
    const a2 = ctx.createOscillator();
    const dGain = ctx.createGain();
    const aGain = ctx.createGain();

    d2.type = 'sine';
    a2.type = 'sine';
    d2.frequency.value = PITCH.D2;
    a2.frequency.value = PITCH.A2;
    const now = ctx.currentTime;
    dGain.gain.setValueAtTime(0.0001, now);
    dGain.gain.linearRampToValueAtTime(0.085, now + 0.18);
    aGain.gain.setValueAtTime(0.0001, now);
    aGain.gain.linearRampToValueAtTime(0.04, now + 0.18);

    d2.connect(dGain);
    a2.connect(aGain);
    dGain.connect(musicBus);
    aGain.connect(musicBus);
    d2.start(now);
    a2.start(now);
    droneNodes = { d2, a2, dGain, aGain };
  }

  function stopTanburDem() {
    if (!droneNodes) return;
    const nodes = droneNodes;
    droneNodes = null;
    try {
      if (ctx) {
        const now = ctx.currentTime;
        nodes.dGain.gain.cancelScheduledValues(now);
        nodes.aGain.gain.cancelScheduledValues(now);
        nodes.dGain.gain.setValueAtTime(nodes.dGain.gain.value, now);
        nodes.aGain.gain.setValueAtTime(nodes.aGain.gain.value, now);
        nodes.dGain.gain.linearRampToValueAtTime(0.0, now + 0.045);
        nodes.aGain.gain.linearRampToValueAtTime(0.0, now + 0.045);
        nodes.d2.stop(now + 0.05);
        nodes.a2.stop(now + 0.05);
        setTimeout(() => {
          try {
            nodes.d2.disconnect();
            nodes.a2.disconnect();
          } catch (_) {}
        }, 80);
        return;
      }
      nodes.d2.stop();
      nodes.a2.stop();
      nodes.d2.disconnect();
      nodes.a2.disconnect();
    } catch (_) {}
  }

  function schedulerTick() {
    if (!ctx || !musicWanted || ctx.state !== 'running') return;
    if (nextNoteTime < ctx.currentTime - 0.12) {
      nextNoteTime = ctx.currentTime + 0.03;
    }
    const horizon = ctx.currentTime + 0.28;
    while (nextNoteTime < horizon) {
      const [note, beats, inst] = SCORE[stepIndex % SCORE.length];
      const durSec = beats * STEP_SECONDS;
      if (note && PITCH[note]) {
        if (inst === 'ney') playNey(PITCH[note], nextNoteTime, durSec);
        else playUdOrKanun(PITCH[note], nextNoteTime, durSec, inst);
      }
      nextNoteTime += durSec;
      stepIndex = (stepIndex + 1) % SCORE.length;
    }
  }

  async function startMusic() {
    musicWanted = true;
    const c = ensureContext();
    if (!c) return false;
    try {
      if (c.state === 'suspended') {
        await c.resume();
      }
    } catch (_) {
      return false;
    }
    if (c.state !== 'running') return false;

    startTanburDem();
    const now = c.currentTime;
    musicBus.gain.cancelScheduledValues(now);
    musicBus.gain.setValueAtTime(musicBus.gain.value, now);
    musicBus.gain.linearRampToValueAtTime(musicVolume, now + 1.0);

    if (!schedulerTimer) {
      nextNoteTime = now + 0.08;
      schedulerTimer = setInterval(schedulerTick, 100);
    }
    return true;
  }

  function stopMusic() {
    musicWanted = false;
    if (schedulerTimer) {
      clearInterval(schedulerTimer);
      schedulerTimer = null;
    }
    if (ctx && musicBus) {
      const now = ctx.currentTime;
      musicBus.gain.cancelScheduledValues(now);
      musicBus.gain.setValueAtTime(musicBus.gain.value, now);
      musicBus.gain.linearRampToValueAtTime(0.0001, now + 0.35);
    }
    setTimeout(() => {
      if (!musicWanted) stopTanburDem();
    }, 400);
  }

  function setMusicVolume(vol) {
    musicVolume = Math.max(0.02, Math.min(0.6, Number(vol) || 0.22));
    if (ctx && musicBus && musicWanted) {
      const now = ctx.currentTime;
      musicBus.gain.cancelScheduledValues(now);
      musicBus.gain.setTargetAtTime(musicVolume, now, 0.08);
    }
  }

  function setSfxEnabled(enabled) {
    sfxEnabled = Boolean(enabled);
  }

  function isMusicPlaying() {
    return Boolean(musicWanted && ctx && ctx.state === 'running');
  }

  function _sfxNote(freq, startOffset, dur, type, peakGain, filterFreq) {
    if (!ctx || !sfxBus) return;
    const now = ctx.currentTime + startOffset;
    const osc = ctx.createOscillator();
    const filt = ctx.createBiquadFilter();
    const g = ctx.createGain();
    osc.type = type;
    osc.frequency.setValueAtTime(freq, now);

    filt.type = 'lowpass';
    filt.frequency.setValueAtTime(filterFreq || 3200, now);
    filt.frequency.exponentialRampToValueAtTime(750, now + dur);

    g.gain.setValueAtTime(0.0001, now);
    g.gain.linearRampToValueAtTime(peakGain, now + 0.01);
    g.gain.exponentialRampToValueAtTime(0.0008, now + dur);
    g.gain.linearRampToValueAtTime(0.0, now + dur + 0.025);

    osc.connect(filt);
    filt.connect(g);
    g.connect(sfxBus);

    osc.start(now);
    osc.stop(now + dur + 0.04);
  }

  function playCorrect(streak = 1) {
    if (!sfxEnabled) return;
    const c = ensureContext();
    if (!c) return;
    if (c.state === 'suspended') c.resume().catch(() => {});

    // Crisp ascending Kanun/Ud Hicaz arpeggio (D4 -> F#4 -> A4 -> D5)
    _sfxNote(PITCH.D4, 0.0, 0.32, 'triangle', 0.32, 3400);
    _sfxNote(PITCH.Fs4, 0.055, 0.34, 'triangle', 0.34, 3600);
    _sfxNote(PITCH.A4, 0.11, 0.38, 'triangle', 0.36, 3800);
    _sfxNote(PITCH.D5, 0.165, 0.52, 'sine', 0.34, 4200);
    if (streak >= 2) {
      // Extra shimmering harmonic sparkle for streak
      _sfxNote(PITCH.Fs5, 0.22, 0.45, 'sine', 0.24, 4600);
    }
  }

  function playWrong() {
    if (!sfxEnabled) return;
    const c = ensureContext();
    if (!c) return;
    if (c.state === 'suspended') c.resume().catch(() => {});

    // Muted bendir thump + descending minor-second Ud pluck (Eb3 -> D3)
    const now = c.currentTime;
    const drum = c.createOscillator();
    const drumGain = c.createGain();
    drum.type = 'sine';
    drum.frequency.setValueAtTime(105, now);
    drum.frequency.exponentialRampToValueAtTime(46, now + 0.24);
    drumGain.gain.setValueAtTime(0.001, now);
    drumGain.gain.linearRampToValueAtTime(0.42, now + 0.012);
    drumGain.gain.exponentialRampToValueAtTime(0.001, now + 0.28);
    drumGain.gain.linearRampToValueAtTime(0.0, now + 0.295);
    drum.connect(drumGain);
    drumGain.connect(sfxBus);
    drum.start(now);
    drum.stop(now + 0.3);

    _sfxNote(PITCH.Eb3, 0.0, 0.22, 'sawtooth', 0.22, 1100);
    _sfxNote(PITCH.D3, 0.13, 0.38, 'triangle', 0.28, 900);
  }

  function playHint() {
    if (!sfxEnabled) return;
    const c = ensureContext();
    if (!c) return;
    if (c.state === 'suspended') c.resume().catch(() => {});
    _sfxNote(PITCH.A4, 0.0, 0.18, 'sine', 0.22, 3200);
    _sfxNote(PITCH.D5, 0.07, 0.24, 'sine', 0.22, 3600);
  }

  function playFanfare(ratio = 1) {
    if (!sfxEnabled) return;
    const c = ensureContext();
    if (!c) return;
    if (c.state === 'suspended') c.resume().catch(() => {});

    if (ratio >= 0.7) {
      _sfxNote(PITCH.D4, 0.0, 0.35, 'triangle', 0.28, 3200);
      _sfxNote(PITCH.Fs4, 0.09, 0.35, 'triangle', 0.28, 3400);
      _sfxNote(PITCH.A4, 0.18, 0.4, 'triangle', 0.3, 3600);
      _sfxNote(PITCH.D5, 0.27, 0.65, 'sine', 0.34, 4200);
      _sfxNote(PITCH.Fs5, 0.38, 0.7, 'sine', 0.24, 4500);
    } else {
      _sfxNote(PITCH.A3, 0.0, 0.3, 'triangle', 0.24, 2200);
      _sfxNote(PITCH.Fs3, 0.12, 0.3, 'triangle', 0.24, 2000);
      _sfxNote(PITCH.D3, 0.24, 0.55, 'triangle', 0.28, 1800);
    }
  }

  document.addEventListener('visibilitychange', () => {
    if (!ctx) return;
    if (document.hidden) {
      ctx.suspend().catch(() => {});
    } else if (musicWanted) {
      ctx.resume().then(() => {
        nextNoteTime = ctx.currentTime + 0.08;
      }).catch(() => {});
    }
  });

  global.KokenAudio = {
    startMusic,
    stopMusic,
    setMusicVolume,
    setSfxEnabled,
    isMusicPlaying,
    playCorrect,
    playWrong,
    playHint,
    playFanfare,
  };
})(window);
