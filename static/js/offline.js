/* IndexedDB offline cache & local 5-mode quiz generator for Köken PWA */
(function (global) {
  const DB_NAME = 'koken-offline-db';
  const DB_VERSION = 1;
  const STORE_WORDS = 'words';
  const STORE_META = 'meta';
  const PENDING_SCORES_KEY = 'koken_pending_scores_v1';

  const YEAR_BUCKETS = [
    '11. yüzyıl ve öncesi',
    '12-14. yüzyıl',
    '15-16. yüzyıl',
    '17-18. yüzyıl',
    '19. yüzyıl',
    '20. yüzyıl',
  ];
  const ALL_MODES = ['origin', 'year', 'odd_one_out', 'older'];

  function trLower(str) {
    return String(str || '').replace(/İ/g, 'i').replace(/I/g, 'ı').toLowerCase();
  }

  function yearBucket(year) {
    if (year <= 1100) return YEAR_BUCKETS[0];
    if (year <= 1400) return YEAR_BUCKETS[1];
    if (year <= 1600) return YEAR_BUCKETS[2];
    if (year <= 1800) return YEAR_BUCKETS[3];
    if (year <= 1900) return YEAR_BUCKETS[4];
    return YEAR_BUCKETS[5];
  }

  function openDb() {
    return new Promise((resolve, reject) => {
      if (!global.indexedDB) {
        reject(new Error('IndexedDB desteklenmiyor'));
        return;
      }
      const req = indexedDB.open(DB_NAME, DB_VERSION);
      req.onupgradeneeded = (e) => {
        const db = e.target.result;
        if (!db.objectStoreNames.contains(STORE_WORDS)) {
          db.createObjectStore(STORE_WORDS, { keyPath: 'id' });
        }
        if (!db.objectStoreNames.contains(STORE_META)) {
          db.createObjectStore(STORE_META, { keyPath: 'key' });
        }
      };
      req.onsuccess = () => resolve(req.result);
      req.onerror = () => reject(req.error);
    });
  }

  async function saveWords(words, version) {
    const db = await openDb();
    return new Promise((resolve, reject) => {
      const tx = db.transaction([STORE_WORDS, STORE_META], 'readwrite');
      const ws = tx.objectStore(STORE_WORDS);
      ws.clear();
      for (const w of words) ws.put(w);
      tx.objectStore(STORE_META).put({
        key: 'export_info',
        version: version || '2.0.0',
        count: words.length,
        updatedAt: new Date().toISOString(),
      });
      tx.oncomplete = () => resolve(words.length);
      tx.onerror = () => reject(tx.error);
    });
  }

  async function getAllWords() {
    try {
      const db = await openDb();
      return await new Promise((resolve, reject) => {
        const tx = db.transaction(STORE_WORDS, 'readonly');
        const req = tx.objectStore(STORE_WORDS).getAll();
        req.onsuccess = () => resolve(req.result || []);
        req.onerror = () => reject(req.error);
      });
    } catch (_) {
      return [];
    }
  }

  async function getCacheInfo() {
    try {
      const db = await openDb();
      return await new Promise((resolve) => {
        const tx = db.transaction(STORE_META, 'readonly');
        const req = tx.objectStore(STORE_META).get('export_info');
        req.onsuccess = () => resolve(req.result || null);
        req.onerror = () => resolve(null);
      });
    } catch (_) {
      return null;
    }
  }

  function makeRng(seedNum) {
    let s = (seedNum >>> 0) || (Date.now() >>> 0);
    return function () {
      s = (s + 0x6D2B79F5) | 0;
      let t = Math.imul(s ^ (s >>> 15), 1 | s);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  function hashStr(str) {
    let h = 2166136261;
    for (let i = 0; i < str.length; i++) {
      h ^= str.charCodeAt(i);
      h = Math.imul(h, 16777619);
    }
    return h >>> 0;
  }

  function shuffle(arr, rng) {
    const out = arr.slice();
    for (let i = out.length - 1; i > 0; i--) {
      const j = Math.floor(rng() * (i + 1));
      const tmp = out[i];
      out[i] = out[j];
      out[j] = tmp;
    }
    return out;
  }

  function sample(arr, n, rng) {
    return shuffle(arr, rng).slice(0, n);
  }

  function buildOriginOrYear(word, qMode, allLangs, rng) {
    let correct, pool, prompt;
    if (qMode === 'year') {
      correct = yearBucket(word.giris_yili);
      pool = YEAR_BUCKETS.filter((b) => b !== correct);
      prompt = `'${word.kelime}' kelimesi Türkçede ilk kez hangi dönemde görülmüştür?`;
    } else {
      qMode = 'origin';
      correct = word.koken_dil;
      pool = allLangs.filter((l) => l !== correct);
      prompt = `'${word.kelime}' kelimesi Türkçeye hangi dilden geçmiştir?`;
    }
    const options = shuffle([correct, ...sample(pool, 3, rng)], rng);
    return {
      word_id: word.id,
      mode: qMode,
      prompt,
      kelime: word.kelime,
      anlam: word.anlam,
      options,
      correct_option: correct,
      koken_dil: word.koken_dil,
      giris_yili: word.giris_yili,
      giris_donemi: word.giris_donemi,
      orijinal: word.orijinal,
      aciklama: word.aciklama,
      ornek_cumle: word.ornek_cumle,
      akraba_kelimeler: word.akraba_kelimeler || [],
      zorluk: word.zorluk,
      kategori: word.kategori,
      kaynak: word.kaynak,
      related_words: [],
    };
  }

  function buildOddOneOut(oddWord, allWords, rng) {
    const byLang = {};
    for (const w of allWords) {
      if (w.koken_dil !== oddWord.koken_dil) {
        (byLang[w.koken_dil] = byLang[w.koken_dil] || []).push(w);
      }
    }
    const langs = Object.keys(byLang).filter((l) => byLang[l].length >= 3);
    if (!langs.length) return null;
    const major = langs[Math.floor(rng() * langs.length)];
    const peers = sample(byLang[major], 3, rng);
    const group = shuffle([...peers, oddWord], rng);
    return {
      word_id: oddWord.id,
      mode: 'odd_one_out',
      prompt: 'Aşağıdaki 4 kelimeden hangisi köken dili bakımından diğerlerinden FARKLIDIR?',
      kelime: oddWord.kelime,
      anlam: '3 kelime aynı köken dilinden, 1 kelime farklı bir dilden.',
      options: group.map((w) => w.kelime),
      correct_option: oddWord.kelime,
      koken_dil: oddWord.koken_dil,
      giris_yili: oddWord.giris_yili,
      giris_donemi: oddWord.giris_donemi,
      orijinal: oddWord.orijinal,
      aciklama: `Diğer 3 kelime (${peers.map((p) => p.kelime).join(', ')}) ${major} kökenlidir; '${oddWord.kelime}' ise ${oddWord.koken_dil} kökenlidir. ${oddWord.aciklama}`,
      ornek_cumle: oddWord.ornek_cumle,
      akraba_kelimeler: oddWord.akraba_kelimeler || [],
      zorluk: oddWord.zorluk,
      kategori: oddWord.kategori,
      kaynak: oddWord.kaynak,
      related_words: group.map((w) => ({
        id: w.id,
        kelime: w.kelime,
        koken_dil: w.koken_dil,
        giris_yili: w.giris_yili,
        giris_donemi: w.giris_donemi,
        anlam: w.anlam,
      })),
    };
  }

  function buildOlder(anchor, datedWords, rng) {
    if (anchor.giris_yili == null) return null;
    const others = datedWords.filter((w) => w.id !== anchor.id);
    if (others.length < 3) return null;
    for (let attempt = 0; attempt < 35; attempt++) {
      const grp = [anchor, ...sample(others, 3, rng)];
      const years = new Set(grp.map((w) => w.giris_yili));
      if (years.size < 4) continue;
      const ordered = grp.slice().sort((a, b) => a.giris_yili - b.giris_yili);
      if (ordered[1].giris_yili - ordered[0].giris_yili >= 50) {
        const oldest = ordered[0];
        const mixed = shuffle(grp, rng);
        return {
          word_id: oldest.id,
          mode: 'older',
          prompt: 'Aşağıdaki 4 kelimeden hangisi Türkçeye EN ESKİ dönemde girmiştir?',
          kelime: oldest.kelime,
          anlam: oldest.anlam,
          options: mixed.map((w) => w.kelime),
          correct_option: oldest.kelime,
          koken_dil: oldest.koken_dil,
          giris_yili: oldest.giris_yili,
          giris_donemi: oldest.giris_donemi,
          orijinal: oldest.orijinal,
          aciklama: `En eski kelime '${oldest.kelime}' (${oldest.giris_yili} — ${oldest.giris_donemi}). ${oldest.aciklama}`,
          ornek_cumle: oldest.ornek_cumle,
          akraba_kelimeler: oldest.akraba_kelimeler || [],
          zorluk: oldest.zorluk,
          kategori: oldest.kategori,
          kaynak: oldest.kaynak,
          related_words: ordered.map((w) => ({
            id: w.id,
            kelime: w.kelime,
            koken_dil: w.koken_dil,
            giris_yili: w.giris_yili,
            giris_donemi: w.giris_donemi,
            anlam: w.anlam,
          })),
        };
      }
    }
    return null;
  }

  function generateQuizLocal(words, opts = {}) {
    const count = opts.count || 10;
    const mode = opts.mode || 'origin';
    const diff = opts.difficulty ? Number(opts.difficulty) : null;
    const exclude = new Set(opts.excludeIds || []);
    const rng = makeRng(opts.seed != null ? opts.seed : Math.floor(Math.random() * 1e9));
    const filtered = words.filter(
      (w) => (!diff || Number(w.zorluk) === diff) && !exclude.has(Number(w.id))
    );
    const pool = shuffle(filtered, rng);
    const datedWords = words.filter((w) => w.giris_yili != null);
    const datedPool = pool.filter((w) => w.giris_yili != null);
    const allLangs = Array.from(new Set(words.map((w) => w.koken_dil))).sort();
    const questions = [];
    const usedIds = new Set();
    let pIdx = 0;
    let dIdx = 0;

    function nextUnused(src, idx) {
      while (idx < src.length) {
        const cand = src[idx++];
        if (!usedIds.has(cand.id)) return [cand, idx];
      }
      return [null, idx];
    }

    for (let step = 0; step < count * 4 + 20 && questions.length < count; step++) {
      const qMode = mode === 'mixed' ? ALL_MODES[questions.length % ALL_MODES.length] : mode;
      let q = null;
      if (qMode === 'year' || qMode === 'older') {
        let w;
        [w, dIdx] = nextUnused(datedPool, dIdx);
        if (!w) {
          if (mode !== 'mixed') break;
          [w, pIdx] = nextUnused(pool, pIdx);
          if (!w) break;
          q = buildOriginOrYear(w, 'origin', allLangs, rng);
        } else if (qMode === 'year') {
          q = buildOriginOrYear(w, 'year', allLangs, rng);
        } else {
          q = buildOlder(w, datedWords, rng);
        }
      } else {
        let w;
        [w, pIdx] = nextUnused(pool, pIdx);
        if (!w) break;
        if (qMode === 'odd_one_out') q = buildOddOneOut(w, words, rng);
        else q = buildOriginOrYear(w, 'origin', allLangs, rng);
      }
      if (!q || usedIds.has(q.word_id)) continue;
      usedIds.add(q.word_id);
      questions.push(q);
    }
    return questions;
  }

  function generateDailyLocal(words, dateStr) {
    const seed = hashStr(`koken-offline-daily-${dateStr}`);
    return {
      date: dateStr,
      mode: 'mixed',
      questions: generateQuizLocal(words, { count: 10, mode: 'mixed', seed }),
    };
  }

  function filterWordsLocal(words, { q, lang, difficulty, limit = 20, offset = 0 }) {
    const ql = q ? trLower(q.trim()) : '';
    const ll = lang ? trLower(lang.trim()) : '';
    const diff = difficulty ? Number(difficulty) : null;
    const filtered = words.filter((w) => {
      if (ll && trLower(w.koken_dil) !== ll) return false;
      if (diff && Number(w.zorluk) !== diff) return false;
      if (ql) {
        const hay = `${trLower(w.kelime)} ${trLower(w.anlam)} ${trLower(w.ornek_cumle)}`;
        if (!hay.includes(ql)) return false;
      }
      return true;
    });
    return {
      total: filtered.length,
      items: filtered.slice(offset, offset + limit),
    };
  }

  function getPendingScores() {
    try {
      return JSON.parse(localStorage.getItem(PENDING_SCORES_KEY) || '[]');
    } catch (_) {
      return [];
    }
  }

  function queueScore(scoreObj) {
    const list = getPendingScores();
    list.push(scoreObj);
    localStorage.setItem(PENDING_SCORES_KEY, JSON.stringify(list));
  }

  function setPendingScores(list) {
    localStorage.setItem(PENDING_SCORES_KEY, JSON.stringify(list));
  }

  global.KokenOffline = {
    trLower,
    yearBucket,
    saveWords,
    getAllWords,
    getCacheInfo,
    generateQuizLocal,
    generateDailyLocal,
    filterWordsLocal,
    getPendingScores,
    queueScore,
    setPendingScores,
  };
})(window);
