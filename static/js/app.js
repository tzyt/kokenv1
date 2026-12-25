/* Main PWA controller for Köken */
(function () {
  const LS_DEVICE = 'koken_device_id';
  const LS_NAME = 'koken_player_name';
  const LS_PREFS = 'koken_prefs_v1';
  const LS_SEEN = 'koken_seen_ids_v1';
  const LS_DAILY_DONE = 'koken_daily_done_v1';
  const LS_SAVED_QUIZ = 'koken_saved_quiz_v1';
  const LS_NAME_PROMPTED = 'koken_name_prompted_v1';

  const MODE_LABELS = {
    origin: 'KÖKEN DİLİ',
    year: 'GİRİŞ DÖNEMİ',
    odd_one_out: 'FARKLI OLAN',
    older: 'HANGİSİ DAHA ESKİ',
    mixed: 'KARIŞIK MARATON',
    timed: 'ZAMANA KARŞI · 10 SN',
    daily: 'GÜNÜN YARIŞMASI',
  };
  const TIMED_LIMIT_MS = 10000;

  const LANG_META = {
    'Osmanlı Türkçesi': { flag: '📜', color: '#7c4a12' },
    'Eski Anadolu Türkçesi': { flag: '🇹🇷', color: '#b91c1c' },
    'Eski Türkçe': { flag: '🇹🇷', color: '#b91c1c' },
    'Ana Türkçe': { flag: '🇹🇷', color: '#b91c1c' },
    'Orta Türkçe': { flag: '🇹🇷', color: '#b91c1c' },
    'Türkçe': { flag: '🇹🇷', color: '#b91c1c' },
    'Arapça': { flag: '🇸🇦', color: '#006d5b' },
    'Klasik Farsça': { flag: '🇮🇷', color: '#6b21a8' },
    'Orta Farsça': { flag: '🇮🇷', color: '#6b21a8' },
    'Farsça': { flag: '🇮🇷', color: '#6b21a8' },
    'Fransızca': { flag: '🇫🇷', color: '#0055a4' },
    'İngilizce': { flag: '🇬🇧', color: '#1d3557' },
    'Venedikçe': { flag: '🇮🇹', color: '#007a3d' },
    'Cenevizce': { flag: '🇮🇹', color: '#007a3d' },
    'İtalyanca': { flag: '🇮🇹', color: '#007a3d' },
    'Eski Yunanca': { flag: '🏛️', color: '#0072b2' },
    'Orta Yunanca': { flag: '🇬🇷', color: '#0072b2' },
    'Yunanca': { flag: '🇬🇷', color: '#0072b2' },
    'Latince': { flag: '🏛️', color: '#882255' },
    'Almanca': { flag: '🇩🇪', color: '#8a5a00' },
    'Rusça': { flag: '🇷🇺', color: '#9b1c31' },
    'Orta Moğolca': { flag: '🇲🇳', color: '#00509e' },
    'Moğolca': { flag: '🇲🇳', color: '#00509e' },
    'Ermenice': { flag: '🇦🇲', color: '#b45309' },
    'İspanyolca': { flag: '🇪🇸', color: '#aa151b' },
    'Macarca': { flag: '🇭🇺', color: '#1b6e4b' },
    'Bulgarca': { flag: '🇧🇬', color: '#00704a' },
    'Japonca': { flag: '🇯🇵', color: '#bc002d' },
    'Çince': { flag: '🇨🇳', color: '#a61c1c' },
    'Slavca': { flag: '📜', color: '#332288' },
    'Kürtçe': { flag: '☀️', color: '#9a5b00' },
    'Soğdca': { flag: '🏛️', color: '#5b21b6' },
    'Süryanice': { flag: '📜', color: '#0f5257' },
    'Aramice': { flag: '📜', color: '#0f5257' },
    'İbranice': { flag: '🇮🇱', color: '#0038b8' },
    'Sanskritçe': { flag: '🇮🇳', color: '#b45309' },
    'Portekizce': { flag: '🇵🇹', color: '#006600' },
    'Felemenkçe': { flag: '🇳🇱', color: '#c2410c' },
    'Rumence': { flag: '🇷🇴', color: '#002b7f' },
    'Arnavutça': { flag: '🇦🇱', color: '#a50021' },
    'Gürcüce': { flag: '🇬🇪', color: '#b91c1c' },
    'Sırpça': { flag: '🇷🇸', color: '#1e3a8a' },
  };

  const LANG_HIGHLIGHT_RE = new RegExp(
    '(' + Object.keys(LANG_META).sort((a, b) => b.length - a.length).join('|') + ')(ye|de|den|si|sine|miz|mize|dan|tan|ten)?',
    'g'
  );

  function escapeHtml(str) {
    return String(str || '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  function langMeta(lang) {
    return LANG_META[lang] || { flag: '🌐', color: '#8c3b2b' };
  }

  function renderLangInline(base, label) {
    const meta = langMeta(base);
    return `<span class="lang-inline" style="--lang-c:${meta.color};"><span class="lang-flag" aria-hidden="true">${meta.flag}</span>${label}</span>`;
  }

  function highlightLanguagesHtml(text) {
    return escapeHtml(text).replace(LANG_HIGHLIGHT_RE, (full, base, suffix) => {
      // Do not decorate "Türkçeye / Türkçede / Türkçesine" when merely stating a loanword entered Turkish
      if (base === 'Türkçe' && suffix && (suffix === 'ye' || suffix === 'de' || suffix === 'sine' || suffix === 'mize')) {
        return full;
      }
      return renderLangInline(base, full);
    });
  }

  function getOrCreateDeviceId() {
    let id = localStorage.getItem(LS_DEVICE);
    if (!id) {
      id = (crypto && crypto.randomUUID)
        ? crypto.randomUUID()
        : `dev-${Date.now()}-${Math.random().toString(16).slice(2, 10)}`;
      localStorage.setItem(LS_DEVICE, id);
    }
    return id;
  }

  function todayIso() {
    const d = new Date();
    const y = d.getFullYear();
    const m = String(d.getMonth() + 1).padStart(2, '0');
    const day = String(d.getDate()).padStart(2, '0');
    return `${y}-${m}-${day}`;
  }

  const state = {
    deviceId: getOrCreateDeviceId(),
    playerName: localStorage.getItem(LS_NAME) || 'Misafir',
    prefs: Object.assign({ sound: true, vibrate: true, music: true, musicVolume: 0.22 }, JSON.parse(localStorage.getItem(LS_PREFS) || '{}')),
    difficulty: '',
    lbMode: 'daily',
    lbPeriod: 'daily',
    deferredPrompt: null,
    quiz: null,
    timerId: null,
    timerDeadline: 0,
    lastSummary: null,
  };

  function stopQuestionTimer() {
    if (state.timerId != null) {
      clearInterval(state.timerId);
      state.timerId = null;
    }
    state.timerDeadline = 0;
  }

  function startQuestionTimer() {
    stopQuestionTimer();
    const bar = document.getElementById('quizTimerBar');
    const fill = document.getElementById('timerFill');
    const label = document.getElementById('timerLabel');
    const qz = state.quiz;
    if (!bar || !fill || !label) return;
    if (!qz || qz.mode !== 'timed') {
      bar.classList.add('hidden');
      bar.classList.remove('urgent');
      return;
    }

    bar.classList.remove('hidden', 'urgent');
    state.timerDeadline = Date.now() + TIMED_LIMIT_MS;

    const tick = () => {
      if (!state.quiz || state.quiz.answered || state.quiz.mode !== 'timed') {
        stopQuestionTimer();
        return;
      }
      const remMs = Math.max(0, state.timerDeadline - Date.now());
      const pct = (remMs / TIMED_LIMIT_MS) * 100;
      const secs = Math.ceil(remMs / 1000);
      fill.style.width = `${pct}%`;
      label.textContent = `⏱ ${secs} sn`;
      bar.classList.toggle('urgent', remMs <= 3500);
      if (remMs <= 0) {
        stopQuestionTimer();
        handleTimeOut();
      }
    };

    tick();
    state.timerId = setInterval(tick, 100);
  }

  function updateMusicButton() {
    const btn = document.getElementById('musicBtn');
    if (!btn) return;
    const playing = state.prefs.music && window.KokenAudio && window.KokenAudio.isMusicPlaying();
    btn.classList.toggle('playing', playing);
    btn.textContent = state.prefs.music ? '♪' : '♪̸';
  }

  async function toggleMusic() {
    state.prefs.music = !state.prefs.music;
    localStorage.setItem(LS_PREFS, JSON.stringify(state.prefs));
    if (window.KokenAudio) {
      window.KokenAudio.setMusicVolume(state.prefs.musicVolume);
      if (state.prefs.music) {
        await window.KokenAudio.startMusic();
        showToast("1600'ler Türk Musikisi başlatıldı");
      } else {
        window.KokenAudio.stopMusic();
        showToast('Müzik durduruldu');
      }
    }
    const mt = document.getElementById('musicToggle');
    if (mt) mt.checked = Boolean(state.prefs.music);
    updateMusicButton();
  }
  window.toggleMusic = toggleMusic;

  function onMusicVolumeChange() {
    const el = document.getElementById('musicVol');
    if (!el) return;
    state.prefs.musicVolume = Number(el.value) / 100;
    localStorage.setItem(LS_PREFS, JSON.stringify(state.prefs));
    if (window.KokenAudio) window.KokenAudio.setMusicVolume(state.prefs.musicVolume);
  }
  window.onMusicVolumeChange = onMusicVolumeChange;

  function haptic(pattern) {
    if (state.prefs.vibrate && navigator.vibrate) {
      try { navigator.vibrate(pattern); } catch (_) {}
    }
  }

  function showToast(msg) {
    const el = document.getElementById('toast');
    el.textContent = msg;
    el.classList.remove('hidden');
    clearTimeout(showToast._t);
    showToast._t = setTimeout(() => el.classList.add('hidden'), 2600);
  }

  function updateConnectionBadge() {
    const el = document.getElementById('connBadge');
    const online = navigator.onLine;
    el.textContent = online ? 'Çevrimiçi' : 'Çevrimdışı';
    el.className = `conn-badge ${online ? 'online' : 'offline'}`;
  }

  function switchTab(tab) {
    stopQuestionTimer();
    document.body.classList.remove('in-quiz');
    const viewMap = {
      home: 'viewHome',
      leader: 'viewLeader',
      profile: 'viewProfile',
    };
    document.querySelectorAll('.view').forEach((v) => v.classList.remove('active'));
    document.getElementById(viewMap[tab] || 'viewHome').classList.add('active');
    document.querySelectorAll('.nav-btn').forEach((b) => {
      b.classList.toggle('active', b.dataset.tab === tab);
    });
    if (tab === 'home') {
      refreshResumeCard();
      refreshDailyBanner();
    }
    if (tab === 'leader') loadLeaderboard();
    if (tab === 'profile') loadProfile();
  }
  window.switchTab = switchTab;

  function renderPlayerPill() {
    const pill = document.getElementById('playerPill');
    if (!pill) return;
    const isGuest = !state.playerName || state.playerName === 'Misafir';
    pill.textContent = isGuest ? '✎ Adını Yaz' : state.playerName;
    pill.classList.toggle('guest', isGuest);
  }

  async function applyPlayerName(newName) {
    const clean = String(newName || '').trim();
    if (!clean) return false;
    state.playerName = clean;
    localStorage.setItem(LS_NAME, clean);
    localStorage.setItem(LS_NAME_PROMPTED, '1');
    renderPlayerPill();
    const profInput = document.getElementById('nicknameInput');
    if (profInput) profInput.value = clean;

    if (navigator.onLine) {
      try {
        await fetch(`/api/v1/players/${encodeURIComponent(state.deviceId)}/name`, {
          method: 'PATCH',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ player_name: clean }),
        });
      } catch (_) {}
    }
    return true;
  }

  function openNameModal() {
    const modal = document.getElementById('nameModal');
    const inp = document.getElementById('modalNameInput');
    if (!modal || !inp) return;
    inp.value = state.playerName && state.playerName !== 'Misafir' ? state.playerName : '';
    modal.classList.remove('hidden');
    setTimeout(() => inp.focus(), 60);
  }
  window.openNameModal = openNameModal;

  function pickNameSuggestion(name) {
    const inp = document.getElementById('modalNameInput');
    if (inp) {
      inp.value = name;
      inp.focus();
    }
  }
  window.pickNameSuggestion = pickNameSuggestion;

  async function submitModalName() {
    const inp = document.getElementById('modalNameInput');
    const val = inp ? inp.value.trim() : '';
    if (!val) {
      showToast('Lütfen bir ad yazın veya önerilerden seçin.');
      return;
    }
    await applyPlayerName(val);
    document.getElementById('nameModal').classList.add('hidden');
    showToast(`Hoş geldin, ${val}!`);
  }
  window.submitModalName = submitModalName;

  function skipNameModal() {
    localStorage.setItem(LS_NAME_PROMPTED, '1');
    const modal = document.getElementById('nameModal');
    if (modal) modal.classList.add('hidden');
  }
  window.skipNameModal = skipNameModal;

  async function claimSummaryName() {
    const inp = document.getElementById('sumNameInput');
    const val = inp ? inp.value.trim() : '';
    if (!val) {
      showToast('Lütfen bir oyuncu adı yazın.');
      return;
    }
    await applyPlayerName(val);
    document.getElementById('summaryNamePrompt').classList.add('hidden');
    const note = document.getElementById('sumSaveNotice');
    if (note) {
      note.textContent = `${val} adına güncellendi — sıralamada bu adla görüneceksin!`;
    }
    showToast(`Adın ${val} olarak kaydedildi!`);
  }
  window.claimSummaryName = claimSummaryName;

  // Save & Resume helpers
  function loadSavedQuiz() {
    try {
      const raw = localStorage.getItem(LS_SAVED_QUIZ);
      if (!raw) return null;
      const saved = JSON.parse(raw);
      if (!saved || !Array.isArray(saved.questions) || !saved.questions.length) return null;
      if (saved.mode === 'daily' && saved.quizDate !== todayIso()) {
        localStorage.removeItem(LS_SAVED_QUIZ);
        return null;
      }
      return saved;
    } catch (_) {
      return null;
    }
  }

  function saveQuizProgress() {
    const qz = state.quiz;
    if (!qz) return;
    const now = Date.now();
    qz.elapsedMs = (qz.elapsedMs || 0) + Math.max(0, now - (qz.segmentStartedAt || now));
    qz.segmentStartedAt = now;
    const payload = {
      mode: qz.mode,
      quizDate: qz.quizDate,
      questions: qz.questions,
      index: qz.index,
      score: qz.score,
      streak: qz.streak,
      maxStreak: qz.maxStreak,
      correctCount: qz.correctCount,
      answered: qz.answered,
      results: qz.results,
      elapsedMs: qz.elapsedMs,
    };
    try {
      localStorage.setItem(LS_SAVED_QUIZ, JSON.stringify(payload));
    } catch (_) {}
  }

  function clearSavedQuiz() {
    localStorage.removeItem(LS_SAVED_QUIZ);
    refreshResumeCard();
  }

  function refreshResumeCard() {
    const card = document.getElementById('resumeCard');
    if (!card) return;
    const saved = loadSavedQuiz();
    if (!saved) {
      card.classList.add('hidden');
      return;
    }
    const nextStep = Math.min(
      saved.questions.length,
      saved.answered ? saved.index + 2 : saved.index + 1
    );
    document.getElementById('resumeBadge').textContent = MODE_LABELS[saved.mode] || 'YARIM KALAN OYUN';
    document.getElementById('resumeTitle').textContent = 'Kaldığın Yerden Devam Et';
    document.getElementById('resumeMeta').textContent =
      `Soru ${nextStep} / ${saved.questions.length} · ${saved.score} puan`;
    card.classList.remove('hidden');
  }

  function resumeSavedQuiz() {
    const saved = loadSavedQuiz();
    if (!saved) {
      refreshResumeCard();
      return;
    }
    if (saved.answered) {
      if (saved.index + 1 < saved.questions.length) {
        saved.index += 1;
        saved.answered = false;
      } else {
        state.quiz = Object.assign(saved, { segmentStartedAt: Date.now() });
        finishQuiz();
        return;
      }
    }
    state.quiz = Object.assign(saved, { segmentStartedAt: Date.now() });
    saveQuizProgress();
    document.body.classList.add('in-quiz');
    document.querySelectorAll('.view').forEach((v) => v.classList.remove('active'));
    document.getElementById('viewQuiz').classList.add('active');
    renderCurrentQuestion();
  }
  window.resumeSavedQuiz = resumeSavedQuiz;

  function discardSavedQuiz() {
    clearSavedQuiz();
    refreshDailyBanner();
    showToast('Kayıtlı oyun temizlendi.');
  }
  window.discardSavedQuiz = discardSavedQuiz;

  // Daily status display
  function refreshDailyBanner() {
    const today = todayIso();
    document.getElementById('dailyDateBadge').textContent = today;
    const done = JSON.parse(localStorage.getItem(LS_DAILY_DONE) || 'null');
    const saved = loadSavedQuiz();
    const startBtn = document.getElementById('dailyStartBtn');
    const shareBtn = document.getElementById('dailyShareBtn');
    const desc = document.getElementById('dailyStatusText');

    if (saved && saved.mode === 'daily' && saved.quizDate === today) {
      const step = Math.min(saved.questions.length, saved.answered ? saved.index + 2 : saved.index + 1);
      desc.textContent = `Günlük yarışman yarıda kaldı (Soru ${step}/${saved.questions.length} · ${saved.score} puan).`;
      startBtn.textContent = 'Devam Et →';
      shareBtn.classList.add('hidden');
    } else if (done && done.date === today) {
      desc.textContent = `Bugünkü yarışmayı tamamladın: ${done.correct}/10 doğru (${done.score} puan).`;
      startBtn.textContent = 'Tekrar Çöz';
      shareBtn.classList.remove('hidden');
    } else {
      desc.textContent = 'Köken dilleri, giriş dönemleri ve etimoloji hikâyeleriyle günlük serini başlat.';
      startBtn.textContent = 'Günlük Yarışmayı Başlat';
      shareBtn.classList.add('hidden');
    }
  }

  function getSeenIds() {
    try { return JSON.parse(localStorage.getItem(LS_SEEN) || '[]'); } catch (_) { return []; }
  }
  function addSeenId(id) {
    const seen = getSeenIds();
    if (!seen.includes(id)) {
      seen.push(id);
      if (seen.length > 2000) seen.splice(0, seen.length - 2000);
      localStorage.setItem(LS_SEEN, JSON.stringify(seen));
    }
  }

  function updatePendingCount() {
    const el = document.getElementById('stPending');
    if (el) el.textContent = String(window.KokenOffline.getPendingScores().length);
  }

  async function flushPendingScores() {
    if (!navigator.onLine) return;
    const pending = window.KokenOffline.getPendingScores();
    if (!pending.length) return;
    const remaining = [];
    for (const item of pending) {
      try {
        const res = await fetch('/api/v1/scores', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(item),
        });
        if (!res.ok) remaining.push(item);
      } catch (_) {
        remaining.push(item);
      }
    }
    window.KokenOffline.setPendingScores(remaining);
    updatePendingCount();
  }

  // Start Quiz
  async function startDailyQuiz() {
    const today = todayIso();
    const saved = loadSavedQuiz();
    if (saved && saved.mode === 'daily' && saved.quizDate === today) {
      resumeSavedQuiz();
      return;
    }
    if (!navigator.onLine) {
      showToast('Sorular için internet bağlantısı gerekir.');
      return;
    }
    let questions = [];
    try {
      const res = await fetch(`/api/v1/quiz/daily?date=${encodeURIComponent(today)}&count=10&mode=mixed`);
      if (res.ok) {
        const data = await res.json();
        questions = data.questions || [];
      }
    } catch (_) {}
    if (!questions.length) {
      showToast('Günlük sorular yüklenemedi.');
      return;
    }
    beginQuizSession('daily', questions, today);
  }
  window.startDailyQuiz = startDailyQuiz;

  async function startFreeQuiz(mode) {
    if (!navigator.onLine) {
      showToast('Sorular için internet bağlantısı gerekir.');
      return;
    }
    let questions = [];
    const seen = getSeenIds().slice(-250);
    const apiMode = mode === 'timed' ? 'mixed' : mode;
    try {
      const params = new URLSearchParams({ count: '10', mode: apiMode });
      if (state.difficulty) params.set('difficulty', state.difficulty);
      if (seen.length) params.set('exclude_ids', seen.join(','));
      const res = await fetch(`/api/v1/quiz/random?${params.toString()}`);
      if (res.ok) {
        const data = await res.json();
        questions = data.questions || [];
      }
    } catch (_) {}
    if (!questions.length) {
      showToast('Bu filtrede soru bulunamadı.');
      return;
    }
    beginQuizSession(mode, questions, todayIso());
  }
  window.startFreeQuiz = startFreeQuiz;

  function beginQuizSession(mode, questions, quizDate) {
    state.quiz = {
      mode,
      quizDate,
      questions,
      index: 0,
      score: 0,
      streak: 0,
      maxStreak: 0,
      correctCount: 0,
      answered: false,
      results: [],
      elapsedMs: 0,
      segmentStartedAt: Date.now(),
    };
    saveQuizProgress();
    document.body.classList.add('in-quiz');
    document.querySelectorAll('.view').forEach((v) => v.classList.remove('active'));
    document.getElementById('viewQuiz').classList.add('active');
    renderCurrentQuestion();
  }

  function abortQuiz() {
    stopQuestionTimer();
    saveQuizProgress();
    document.body.classList.remove('in-quiz');
    state.quiz = null;
    switchTab('home');
    showToast('Oyunun kaydedildi; dilediğinde devam edebilirsin.');
  }
  window.abortQuiz = abortQuiz;

  function renderCurrentQuestion() {
    const qz = state.quiz;
    if (!qz) return;
    const q = qz.questions[qz.index];
    qz.answered = false;

    document.getElementById('quizModeLabel').textContent = MODE_LABELS[qz.mode] || MODE_LABELS[q.mode] || 'YARIŞMA';
    document.getElementById('quizStepLabel').textContent = `${qz.index + 1} / ${qz.questions.length}`;
    document.getElementById('progressFill').style.width = `${((qz.index) / qz.questions.length) * 100}%`;
    document.getElementById('quizScoreLabel').textContent = String(qz.score);
    document.getElementById('quizStreakLabel').textContent = qz.streak > 1 ? `Seri x${qz.streak}` : '';

    const heroEl = document.getElementById('questionHero');
    const wordEl = document.getElementById('qWord');
    const promptEl = document.getElementById('qPrompt');
    const singleWord = q.mode === 'origin' || q.mode === 'year';

    if (singleWord) {
      wordEl.textContent = q.kelime;
      wordEl.classList.remove('is-question');
      promptEl.textContent = q.mode === 'year'
        ? 'Türkçeye ne zaman girdi?'
        : 'Hangi dilden geldi?';
      promptEl.classList.remove('hidden');
    } else {
      wordEl.textContent = q.mode === 'odd_one_out'
        ? 'Hangisinin kökeni farklı?'
        : 'Hangisi daha eski?';
      wordEl.classList.add('is-question');
      promptEl.textContent = '';
      promptEl.classList.add('hidden');
    }

    if (heroEl) {
      heroEl.classList.remove('q-pop');
      void heroEl.offsetWidth;
      heroEl.classList.add('q-pop');
    }

    document.getElementById('etymologyCard').classList.add('hidden');
    const optsEl = document.getElementById('qOptions');
    optsEl.innerHTML = '';
    q.options.forEach((opt, i) => {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'opt-btn';
      btn.dataset.value = opt;
      btn.innerHTML = `<span class="opt-num">${i + 1}</span><span class="opt-label">${escapeHtml(opt)}</span>`;
      btn.onclick = () => submitOption(btn, opt);
      optsEl.appendChild(btn);
    });
    startQuestionTimer();
  }

  function revealAnswerCard(q, isCorrect, correctAns, verdictText) {
    const qz = state.quiz;
    document.getElementById('quizScoreLabel').textContent = String(qz.score);
    document.getElementById('quizStreakLabel').textContent = qz.streak > 1 ? `Seri x${qz.streak}` : '';

    const verdict = document.getElementById('etymVerdict');
    verdict.textContent = verdictText;
    verdict.className = `verdict-pill ${isCorrect ? 'ok' : 'err'}`;
    const meta = langMeta(q.koken_dil);
    const origPart = q.orijinal && q.orijinal !== '—' ? ` (${escapeHtml(q.orijinal)})` : '';
    const yearPart = q.giris_yili ? ` · ${escapeHtml(q.giris_yili)}` : '';
    document.getElementById('etymSummary').innerHTML =
      `<span class="lang-pill" style="--lang-c:${meta.color};"><span class="lang-flag" aria-hidden="true">${meta.flag}</span>${escapeHtml(q.koken_dil)}</span>${origPart}${yearPart}`;
    document.getElementById('etymDesc').innerHTML = highlightLanguagesHtml(q.aciklama);

    const relWrap = document.getElementById('etymRelatives');
    const rels = q.akraba_kelimeler || [];
    relWrap.innerHTML = rels.length
      ? '<span>Akrabalar:</span>' + rels.map((r) => `<span class="rel-chip">${escapeHtml(r)}</span>`).join('')
      : '';

    const compWrap = document.getElementById('etymComparison');
    if (q.related_words && q.related_words.length > 0) {
      compWrap.innerHTML = q.related_words
        .map((r) => {
          const yr = r.giris_yili ? `, ${escapeHtml(r.giris_yili)}` : '';
          return `<span><strong>${escapeHtml(r.kelime)}</strong>: ${renderLangInline(r.koken_dil, escapeHtml(r.koken_dil))}${yr}</span>`;
        })
        .join('');
      compWrap.classList.remove('hidden');
    } else {
      compWrap.classList.add('hidden');
    }

    const nextBtn = document.getElementById('nextQuestionBtn');
    nextBtn.textContent = qz.index + 1 >= qz.questions.length ? 'Sonucu Gör →' : 'Sonraki Soru →';
    document.getElementById('etymologyCard').classList.remove('hidden');
    saveQuizProgress();
  }

  function handleTimeOut() {
    const qz = state.quiz;
    if (!qz || qz.answered) return;
    qz.answered = true;

    const q = qz.questions[qz.index];
    addSeenId(q.word_id);
    qz.streak = 0;
    qz.results.push(false);
    if (window.KokenAudio) window.KokenAudio.playWrong();
    haptic([45, 30, 45]);

    const correctAns = q.correct_option || '';
    document.querySelectorAll('#qOptions .opt-btn').forEach((b) => {
      b.disabled = true;
      if (window.KokenOffline.trLower(b.dataset.value) === window.KokenOffline.trLower(correctAns)) {
        b.classList.add('correct');
      }
    });

    revealAnswerCard(q, false, correctAns, '⏱ Süre Doldu!');
  }

  async function submitOption(clickedBtn, answer) {
    const qz = state.quiz;
    if (!qz || qz.answered) return;
    qz.answered = true;
    const remainingSec = qz.mode === 'timed' && state.timerDeadline
      ? Math.max(0, Math.ceil((state.timerDeadline - Date.now()) / 1000))
      : 0;
    stopQuestionTimer();

    const q = qz.questions[qz.index];
    addSeenId(q.word_id);

    let isCorrect = window.KokenOffline.trLower(answer) === window.KokenOffline.trLower(q.correct_option || '');
    let correctAns = q.correct_option || '';

    if (navigator.onLine) {
      try {
        const res = await fetch('/api/v1/quiz/check', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ word_id: q.word_id, mode: q.mode, answer }),
        });
        if (res.ok) {
          const data = await res.json();
          isCorrect = data.correct;
          correctAns = data.correct_answer;
        }
      } catch (_) {}
    }

    let speedBonus = 0;
    if (isCorrect) {
      qz.correctCount += 1;
      qz.streak += 1;
      qz.maxStreak = Math.max(qz.maxStreak, qz.streak);
      const bonus = Math.min(50, (qz.streak - 1) * 10);
      speedBonus = qz.mode === 'timed' ? remainingSec * 10 : 0;
      qz.score += 100 + bonus + speedBonus;
      if (window.KokenAudio) window.KokenAudio.playCorrect(qz.streak);
      haptic(25);
    } else {
      qz.streak = 0;
      if (window.KokenAudio) window.KokenAudio.playWrong();
      haptic([35, 30, 35]);
    }
    qz.results.push(isCorrect);

    document.querySelectorAll('#qOptions .opt-btn').forEach((b) => {
      b.disabled = true;
      if (window.KokenOffline.trLower(b.dataset.value) === window.KokenOffline.trLower(correctAns)) {
        b.classList.add('correct');
      } else if (b === clickedBtn && !isCorrect) {
        b.classList.add('wrong');
      }
    });

    const verdictText = isCorrect
      ? (speedBonus > 0 ? `✓ Doğru! (+${speedBonus} hız)` : '✓ Doğru!')
      : '✕ Yanlış!';
    revealAnswerCard(q, isCorrect, correctAns, verdictText);
  }

  function nextQuestion() {
    const qz = state.quiz;
    if (!qz) return;
    stopQuestionTimer();
    if (qz.index + 1 < qz.questions.length) {
      qz.index += 1;
      qz.answered = false;
      saveQuizProgress();
      renderCurrentQuestion();
    } else {
      finishQuiz();
    }
  }
  window.nextQuestion = nextQuestion;

  async function finishQuiz() {
    stopQuestionTimer();
    const qz = state.quiz;
    const now = Date.now();
    const durationMs = Math.max(
      1000,
      (qz.elapsedMs || 0) + Math.max(0, now - (qz.segmentStartedAt || now))
    );
    clearSavedQuiz();
    const total = qz.questions.length;
    const emojis = qz.results.map((ok) => (ok ? '🟩' : '🟥')).join('');

    state.lastSummary = {
      mode: qz.mode,
      quizDate: qz.quizDate,
      score: qz.score,
      correctCount: qz.correctCount,
      totalCount: total,
      maxStreak: qz.maxStreak,
      emojis,
    };

    if (qz.mode === 'daily') {
      localStorage.setItem(LS_DAILY_DONE, JSON.stringify({
        date: qz.quizDate,
        score: qz.score,
        correct: qz.correctCount,
        emojis,
      }));
      refreshDailyBanner();
    }

    document.getElementById('sumModeBadge').textContent = MODE_LABELS[qz.mode] || 'TAMAMLANDI';
    document.getElementById('sumHeadline').textContent =
      qz.correctCount >= 8 ? 'Harika Bir Etimoloji Bilgini!' :
      qz.correctCount >= 5 ? 'Güzel Tur!' : 'Kelime Hazinen Genişliyor!';
    document.getElementById('sumScore').textContent = String(qz.score);
    document.getElementById('sumCorrect').textContent = `${qz.correctCount}/${total}`;
    document.getElementById('sumStreak').textContent = String(qz.maxStreak);
    document.getElementById('sumEmojiGrid').textContent = emojis;
    if (window.KokenAudio) window.KokenAudio.playFanfare(qz.correctCount / Math.max(1, total));

    const saveNote = document.getElementById('sumSaveNotice');
    const scorePayload = {
      device_id: state.deviceId,
      player_name: state.playerName,
      mode: qz.mode === 'daily' ? 'daily' : (qz.mode === 'mixed' ? 'mixed' : qz.mode),
      score: qz.score,
      correct_count: qz.correctCount,
      total_count: total,
      duration_ms: durationMs,
      quiz_date: qz.quizDate,
    };

    if (navigator.onLine) {
      try {
        const res = await fetch('/api/v1/scores', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(scorePayload),
        });
        if (res.ok) {
          const saved = await res.json();
          saveNote.textContent = `Skor kaydedildi • Sıralama: #${saved.rank} • Güncel Seri: ${saved.current_streak} gün`;
        } else {
          throw new Error('save error');
        }
      } catch (_) {
        window.KokenOffline.queueScore(scorePayload);
        saveNote.textContent = 'Skor çevrimdışı kuyruğa alındı; internet gelince gönderilecek.';
      }
    } else {
      window.KokenOffline.queueScore(scorePayload);
      saveNote.textContent = 'Çevrimdışı skor kuyruğa alındı; internet gelince gönderilecek.';
    }
    updatePendingCount();

    const sumNamePrompt = document.getElementById('summaryNamePrompt');
    const sumNameInput = document.getElementById('sumNameInput');
    if (sumNamePrompt) {
      const isGuest = !state.playerName || state.playerName === 'Misafir';
      sumNamePrompt.classList.toggle('hidden', !isGuest);
      if (isGuest && sumNameInput) sumNameInput.value = '';
    }

    document.body.classList.remove('in-quiz');
    document.querySelectorAll('.view').forEach((v) => v.classList.remove('active'));
    document.getElementById('viewSummary').classList.add('active');
    state.quiz = null;
    refreshResumeCard();
  }

  function replayQuiz() {
    if (!state.lastSummary) return switchTab('home');
    if (state.lastSummary.mode === 'daily') startDailyQuiz();
    else startFreeQuiz(state.lastSummary.mode);
  }
  window.replayQuiz = replayQuiz;

  function shareText(text) {
    if (navigator.share) {
      navigator.share({ title: 'Köken Yarışması', text }).catch(() => {});
    } else if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(() => showToast('Sonuç panoya kopyalandı!'));
    } else {
      showToast(text);
    }
  }

  function shareSummary() {
    if (!state.lastSummary) return;
    const s = state.lastSummary;
    const label = MODE_LABELS[s.mode] || 'Köken';
    shareText(`Köken — ${label} (${s.quizDate})\nSkor: ${s.score} (${s.correctCount}/${s.totalCount})\n${s.emojis}`);
  }
  window.shareSummary = shareSummary;

  function shareDailyResult() {
    const done = JSON.parse(localStorage.getItem(LS_DAILY_DONE) || 'null');
    if (!done) return;
    shareText(`Köken Günlük Yarışma (${done.date})\nSkor: ${done.score} (${done.correct}/10)\n${done.emojis}`);
  }
  window.shareDailyResult = shareDailyResult;

  // Leaderboard
  async function loadLeaderboard() {
    const listEl = document.getElementById('leaderList');
    if (!navigator.onLine) {
      listEl.innerHTML = '<p class="muted-p" style="margin-top:12px;">Liderlik tablosu için internet bağlantısı gerekir.</p>';
      return;
    }
    try {
      const params = new URLSearchParams({ mode: state.lbMode, period: state.lbPeriod, limit: '25' });
      const res = await fetch(`/api/v1/leaderboard?${params.toString()}`);
      const data = await res.json();
      if (!data.items.length) {
        listEl.innerHTML = '<p class="muted-p" style="margin-top:12px;">Bu filtrede henüz skor yok. İlk skoru sen kaydet!</p>';
        return;
      }
      listEl.innerHTML = '';
      data.items.forEach((row) => {
        const div = document.createElement('div');
        div.className = `leader-row ${row.device_id === state.deviceId ? 'me' : ''}`;
        div.innerHTML = `
          <div class="rank-badge">${row.rank}</div>
          <div class="leader-info">
            <strong>${row.player_name}</strong>
            <small>${row.correct_count}/${row.total_count} doğru • ${row.quiz_date}</small>
          </div>
          <div class="leader-score">${row.score}</div>
        `;
        listEl.appendChild(div);
      });
    } catch (_) {
      listEl.innerHTML = '<p class="muted-p" style="margin-top:12px;">Sıralama şu an yüklenemedi.</p>';
    }
  }
  window.loadLeaderboard = loadLeaderboard;

  // Profile
  async function saveNickname() {
    const val = document.getElementById('nicknameInput').value.trim();
    if (!val) return;
    await applyPlayerName(val);
    showToast('Oyuncu adı güncellendi ve sıralamaya işlendi.');
  }
  window.saveNickname = saveNickname;

  function savePrefs() {
    const mt = document.getElementById('musicToggle');
    if (mt) state.prefs.music = mt.checked;
    state.prefs.sound = document.getElementById('soundToggle').checked;
    state.prefs.vibrate = document.getElementById('vibrateToggle').checked;
    localStorage.setItem(LS_PREFS, JSON.stringify(state.prefs));
    if (window.KokenAudio) {
      window.KokenAudio.setSfxEnabled(state.prefs.sound);
      window.KokenAudio.setMusicVolume(state.prefs.musicVolume);
      if (state.prefs.music) {
        window.KokenAudio.startMusic().then(updateMusicButton);
      } else {
        window.KokenAudio.stopMusic();
        updateMusicButton();
      }
    }
  }
  window.savePrefs = savePrefs;

  async function loadProfile() {
    document.getElementById('nicknameInput').value = state.playerName;
    const mt = document.getElementById('musicToggle');
    if (mt) mt.checked = Boolean(state.prefs.music);
    const mv = document.getElementById('musicVol');
    if (mv) mv.value = String(Math.round((state.prefs.musicVolume || 0.22) * 100));
    document.getElementById('soundToggle').checked = Boolean(state.prefs.sound);
    document.getElementById('vibrateToggle').checked = Boolean(state.prefs.vibrate);
    updatePendingCount();

    if (navigator.onLine) {
      try {
        const res = await fetch(`/api/v1/players/${encodeURIComponent(state.deviceId)}/stats`);
        if (res.ok) {
          const st = await res.json();
          document.getElementById('stGames').textContent = String(st.games_played);
          document.getElementById('stBest').textContent = String(st.best_score);
          document.getElementById('stAcc').textContent = `%${st.accuracy_pct}`;
          document.getElementById('stCurStreak').textContent = String(st.current_streak);
          document.getElementById('stBestStreak').textContent = String(st.best_streak);
        }
      } catch (_) {}
    }
    loadPushState();
  }

  // Live catalog badge (word count & language count)
  async function loadCatalogBadge() {
    const el = document.getElementById('catalogBadge');
    if (!el || !navigator.onLine) return;
    try {
      const [hRes, lRes] = await Promise.all([
        fetch('/health'),
        fetch('/api/v1/languages'),
      ]);
      if (!hRes.ok) return;
      const health = await hRes.json();
      const langs = lRes.ok ? await lRes.json() : [];
      const wc = Number(health.word_count || 0).toLocaleString('tr-TR');
      el.textContent = langs.length ? `${wc} kelime · ${langs.length} dil` : `${wc} kelime`;
      el.classList.remove('hidden');
    } catch (_) {}
  }

  // Web Push (strictly once-daily reminder)
  function urlBase64ToUint8Array(base64String) {
    const padding = '='.repeat((4 - (base64String.length % 4)) % 4);
    const base64 = (base64String + padding).replace(/-/g, '+').replace(/_/g, '/');
    const rawData = atob(base64);
    const out = new Uint8Array(rawData.length);
    for (let i = 0; i < rawData.length; i++) out[i] = rawData.charCodeAt(i);
    return out;
  }

  function detectTimezone() {
    try {
      return Intl.DateTimeFormat().resolvedOptions().timeZone || 'Europe/Istanbul';
    } catch (_) {
      return 'Europe/Istanbul';
    }
  }

  function formatHour(h) {
    return `${String(Number(h) || 10).padStart(2, '0')}:00`;
  }

  async function loadPushState() {
    const toggle = document.getElementById('pushToggle');
    const hourSel = document.getElementById('pushHourSelect');
    const note = document.getElementById('pushStatusNote');
    const testBtn = document.getElementById('pushTestBtn');
    if (!toggle || !hourSel || !note) return;

    if (isIosSafari()) {
      toggle.checked = false;
      toggle.disabled = true;
      hourSel.disabled = true;
      if (testBtn) testBtn.classList.add('hidden');
      note.textContent = 'iPhone / iPad\'de günlük bildirim için önce Safari\'de Paylaş → “Ana Ekrana Ekle” ile uygulamayı kurup ana ekrandan açmalısın.';
      return;
    }

    if (!('serviceWorker' in navigator) || !('PushManager' in window) || !('Notification' in window)) {
      toggle.checked = false;
      toggle.disabled = true;
      hourSel.disabled = true;
      if (testBtn) testBtn.classList.add('hidden');
      note.textContent = 'Bu tarayıcı Web Push bildirimlerini desteklemiyor (veya HTTPS bağlantısı gerekli).';
      return;
    }

    if (Notification.permission === 'denied') {
      toggle.checked = false;
      toggle.disabled = true;
      hourSel.disabled = true;
      if (testBtn) testBtn.classList.add('hidden');
      note.textContent = 'Tarayıcıda bildirim izni engellenmiş. Site ayarlarından bildirimlere izin verdikten sonra tekrar açabilirsin.';
      return;
    }

    toggle.disabled = false;
    hourSel.disabled = false;

    if (!navigator.onLine) {
      note.textContent = 'Bildirim ayarlarını değiştirmek için internet bağlantısı gerekir.';
      return;
    }

    try {
      const [keyRes, stRes] = await Promise.all([
        fetch('/api/v1/push/vapid-public-key'),
        fetch(`/api/v1/push/status/${encodeURIComponent(state.deviceId)}`),
      ]);
      const keyData = keyRes.ok ? await keyRes.json() : { enabled: false };
      if (!keyData.enabled || !keyData.public_key) {
        toggle.checked = false;
        toggle.disabled = true;
        if (testBtn) testBtn.classList.add('hidden');
        note.textContent = 'Sunucuda Web Push servisi henüz etkinleştirilmemiş.';
        return;
      }

      const st = stRes.ok ? await stRes.json() : { subscribed: false, enabled: false, preferred_hour: 10 };
      const reg = await navigator.serviceWorker.ready;
      const browserSub = await reg.pushManager.getSubscription();
      const active = Boolean(st.subscribed && st.enabled && browserSub);

      toggle.checked = active;
      hourSel.value = String(st.preferred_hour != null ? st.preferred_hour : 10);
      if (testBtn) testBtn.classList.toggle('hidden', !active);
      note.textContent = active
        ? `Aktif — her gün ${formatHour(st.preferred_hour)} sonrası en fazla 1 kez hatırlatma gönderilir.`
        : 'Kapalı — açtığında günde yalnızca 1 kez günlük yarışma hatırlatması alırsın.';
    } catch (_) {
      note.textContent = 'Bildirim durumu şu an kontrol edilemedi.';
    }
  }

  async function subscribeCurrentDevice(preferredHour) {
    const keyRes = await fetch('/api/v1/push/vapid-public-key');
    if (!keyRes.ok) throw new Error('VAPID anahtarı alınamadı');
    const keyData = await keyRes.json();
    if (!keyData.enabled || !keyData.public_key) {
      throw new Error('Sunucuda Web Push aktif değil');
    }

    const perm = await Notification.requestPermission();
    if (perm !== 'granted') {
      throw new Error('Bildirim izni verilmedi');
    }

    const reg = await navigator.serviceWorker.ready;
    let sub = await reg.pushManager.getSubscription();
    if (!sub) {
      sub = await reg.pushManager.subscribe({
        userVisibleOnly: true,
        applicationServerKey: urlBase64ToUint8Array(keyData.public_key),
      });
    }
    const subJson = sub.toJSON();
    const res = await fetch('/api/v1/push/subscribe', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        device_id: state.deviceId,
        endpoint: subJson.endpoint,
        keys: {
          p256dh: subJson.keys.p256dh,
          auth: subJson.keys.auth,
        },
        timezone: detectTimezone(),
        preferred_hour: Number(preferredHour),
      }),
    });
    if (!res.ok) throw new Error('Abonelik kaydedilemedi');
    return res.json();
  }

  async function onPushToggleChange() {
    const toggle = document.getElementById('pushToggle');
    const hourSel = document.getElementById('pushHourSelect');
    const testBtn = document.getElementById('pushTestBtn');
    const note = document.getElementById('pushStatusNote');
    if (!toggle || !hourSel) return;

    toggle.disabled = true;
    try {
      if (toggle.checked) {
        const saved = await subscribeCurrentDevice(hourSel.value);
        if (testBtn) testBtn.classList.remove('hidden');
        if (note) {
          note.textContent = `Aktif — her gün ${formatHour(saved.preferred_hour)} sonrası en fazla 1 kez hatırlatma gönderilir.`;
        }
        showToast('Günlük bildirim açıldı (günde en fazla 1).');
      } else {
        const reg = await navigator.serviceWorker.ready;
        const sub = await reg.pushManager.getSubscription();
        const endpoint = sub ? sub.endpoint : null;
        if (sub) {
          try { await sub.unsubscribe(); } catch (_) {}
        }
        await fetch('/api/v1/push/unsubscribe', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ device_id: state.deviceId, endpoint }),
        });
        if (testBtn) testBtn.classList.add('hidden');
        if (note) note.textContent = 'Kapalı — bildirim aboneliğin kaldırıldı.';
        showToast('Günlük bildirim kapatıldı.');
      }
    } catch (err) {
      toggle.checked = false;
      if (testBtn) testBtn.classList.add('hidden');
      showToast(err && err.message ? err.message : 'Bildirim ayarı güncellenemedi.');
      await loadPushState();
    } finally {
      toggle.disabled = false;
    }
  }
  window.onPushToggleChange = onPushToggleChange;

  async function onPushHourChange() {
    const toggle = document.getElementById('pushToggle');
    const hourSel = document.getElementById('pushHourSelect');
    if (!toggle || !toggle.checked || !hourSel) return;
    try {
      const saved = await subscribeCurrentDevice(hourSel.value);
      const note = document.getElementById('pushStatusNote');
      if (note) {
        note.textContent = `Aktif — her gün ${formatHour(saved.preferred_hour)} sonrası en fazla 1 kez hatırlatma gönderilir.`;
      }
      showToast(`Hatırlatma saati ${formatHour(saved.preferred_hour)} olarak güncellendi.`);
    } catch (_) {
      showToast('Saat güncellenemedi.');
    }
  }
  window.onPushHourChange = onPushHourChange;

  async function sendTestPush() {
    const btn = document.getElementById('pushTestBtn');
    if (btn) btn.disabled = true;
    try {
      const res = await fetch('/api/v1/push/test', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ device_id: state.deviceId }),
      });
      const data = await res.json();
      showToast(data.detail || (res.ok ? 'Test bildirimi gönderildi!' : 'Gönderilemedi.'));
    } catch (_) {
      showToast('Test bildirimi gönderilemedi.');
    } finally {
      if (btn) btn.disabled = false;
    }
  }
  window.sendTestPush = sendTestPush;

  // Install prompt & iOS guidance
  function isIosSafari() {
    const ua = navigator.userAgent || '';
    const isIos = /iPad|iPhone|iPod/.test(ua);
    const isStandalone = window.matchMedia('(display-mode: standalone)').matches || window.navigator.standalone;
    return isIos && !isStandalone;
  }

  function triggerInstallPrompt() {
    if (state.deferredPrompt) {
      state.deferredPrompt.prompt();
      state.deferredPrompt.userChoice.finally(() => {
        state.deferredPrompt = null;
        document.getElementById('installBanner').classList.add('hidden');
        document.getElementById('profileInstallBtn').classList.add('hidden');
      });
    } else if (isIosSafari()) {
      switchTab('profile');
      showToast('Safari: Paylaş → Ana Ekrana Ekle adımlarını izleyin.');
    }
  }
  window.triggerInstallPrompt = triggerInstallPrompt;

  function dismissInstallBanner() {
    document.getElementById('installBanner').classList.add('hidden');
  }
  window.dismissInstallBanner = dismissInstallBanner;

  // Bind chip selectors & keyboard shortcuts
  function setupEvents() {
    renderPlayerPill();

    const modalInput = document.getElementById('modalNameInput');
    if (modalInput) {
      modalInput.addEventListener('keydown', (e) => {
        if (e.key === 'Enter') {
          e.preventDefault();
          submitModalName();
        }
      });
    }

    window.addEventListener('pagehide', saveQuizProgress);
    document.addEventListener('visibilitychange', () => {
      if (document.hidden) saveQuizProgress();
    });

    document.querySelectorAll('#diffChips .chip').forEach((c) => {
      c.onclick = () => {
        document.querySelectorAll('#diffChips .chip').forEach((x) => x.classList.remove('active'));
        c.classList.add('active');
        state.difficulty = c.dataset.diff || '';
      };
    });

    document.querySelectorAll('#lbModeChips .chip').forEach((c) => {
      c.onclick = () => {
        document.querySelectorAll('#lbModeChips .chip').forEach((x) => x.classList.remove('active'));
        c.classList.add('active');
        state.lbMode = c.dataset.lbmode;
        loadLeaderboard();
      };
    });

    document.querySelectorAll('#lbPeriodChips .chip').forEach((c) => {
      c.onclick = () => {
        document.querySelectorAll('#lbPeriodChips .chip').forEach((x) => x.classList.remove('active'));
        c.classList.add('active');
        state.lbPeriod = c.dataset.lbperiod;
        loadLeaderboard();
      };
    });

    window.addEventListener('online', () => {
      updateConnectionBadge();
      flushPendingScores();
    });
    window.addEventListener('offline', updateConnectionBadge);

    window.addEventListener('beforeinstallprompt', (e) => {
      e.preventDefault();
      state.deferredPrompt = e;
      document.getElementById('installBanner').classList.remove('hidden');
      document.getElementById('profileInstallBtn').classList.remove('hidden');
      document.getElementById('installActionBtn').onclick = triggerInstallPrompt;
    });

    if (isIosSafari()) {
      document.getElementById('iosInstallHint').classList.remove('hidden');
    }

    window.addEventListener('keydown', (e) => {
      if (!state.quiz) return;
      if (['1', '2', '3', '4'].includes(e.key) && !state.quiz.answered) {
        const idx = Number(e.key) - 1;
        const btns = document.querySelectorAll('#qOptions .opt-btn');
        if (btns[idx] && !btns[idx].disabled) btns[idx].click();
      } else if ((e.key === 'Enter' || e.key === ' ') && state.quiz.answered) {
        e.preventDefault();
        nextQuestion();
      }
    });
  }

  async function boot() {
    setupEvents();
    updateConnectionBadge();
    refreshResumeCard();
    refreshDailyBanner();

    const isGuest = !state.playerName || state.playerName === 'Misafir';
    if (isGuest && !localStorage.getItem(LS_NAME_PROMPTED)) {
      setTimeout(openNameModal, 250);
    }

    if (window.KokenAudio) {
      window.KokenAudio.setSfxEnabled(state.prefs.sound);
      window.KokenAudio.setMusicVolume(state.prefs.musicVolume);
      if (state.prefs.music) {
        const started = await window.KokenAudio.startMusic();
        updateMusicButton();
        if (!started) {
          const unlock = async () => {
            if (state.prefs.music && !window.KokenAudio.isMusicPlaying()) {
              await window.KokenAudio.startMusic();
              updateMusicButton();
            }
          };
          window.addEventListener('pointerdown', unlock, { once: true });
          window.addEventListener('keydown', unlock, { once: true });
        }
      } else {
        updateMusicButton();
      }
    }

    if ('serviceWorker' in navigator) {
      navigator.serviceWorker.register('/sw.js').then((reg) => {
        if (reg && reg.update) reg.update().catch(() => {});
      }).catch(() => {});
    }

    if (window.indexedDB && window.indexedDB.deleteDatabase) {
      try { window.indexedDB.deleteDatabase('koken-offline-db'); } catch (_) {}
    }

    if (navigator.onLine) {
      flushPendingScores();
      loadCatalogBadge();
    }
  }

  boot();
})();
