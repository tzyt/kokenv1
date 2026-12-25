"""Warm aged-paper HTML playground UI for KökenAPI v2."""

PLAYGROUND_HTML = """<!DOCTYPE html>
<html lang="tr">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>KökenAPI v2 — Türkçe Kelime Kökeni Bilgi Yarışması API</title>
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@500&family=Lora:wght@600;700&family=Source+Sans+3:wght@400;600;700&display=swap" rel="stylesheet" />
  <style>
    :root {
      --bg: #f6f1e7;
      --card: #fffdf8;
      --surface: #f1eadc;
      --border: #dfd6c3;
      --text: #1f1b16;
      --muted: #5a5247;
      --accent: #8c3b2b;
      --good: #1f6b48;
      --good-bg: #e6f3ec;
      --bad: #b42318;
      --bad-bg: #fdeceb;
      --ochre: #8a5a14;
      --ochre-bg: #f8efe0;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      background: var(--bg);
      color: var(--text);
      font-family: 'Source Sans 3', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
      font-size: 15px;
      line-height: 1.6;
      padding: 28px 16px 56px;
    }
    .container { max-width: 1120px; margin: 0 auto; }
    header {
      display: flex;
      justify-content: space-between;
      align-items: center;
      flex-wrap: wrap;
      gap: 12px;
      margin-bottom: 24px;
      padding-bottom: 16px;
      border-bottom: 1px solid var(--border);
    }
    h1, h2 {
      font-family: 'Lora', Georgia, serif;
      color: var(--text);
    }
    h1 { margin: 0; font-size: 32px; letter-spacing: -0.01em; color: var(--accent); }
    .sub { color: var(--muted); font-size: 15px; margin-top: 4px; }
    .pills { display: flex; gap: 8px; flex-wrap: wrap; }
    .pill {
      background: var(--card);
      border: 1px solid var(--border);
      color: var(--accent);
      padding: 7px 14px;
      border-radius: 999px;
      font-size: 13px;
      font-weight: 700;
      text-decoration: none;
      transition: background 0.15s, border-color 0.15s;
    }
    .pill:hover {
      background: var(--surface);
      border-color: var(--accent);
    }
    .grid {
      display: grid;
      grid-template-columns: 1.15fr 0.85fr;
      gap: 20px;
    }
    @media (max-width: 900px) { .grid { grid-template-columns: 1fr; } }
    .card {
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 20px;
      box-shadow: 0 2px 10px rgba(31, 27, 22, 0.05);
    }
    .card h2 { margin: 0 0 14px; font-size: 20px; }
    .endpoints { font-size: 13px; display: flex; flex-direction: column; gap: 8px; }
    .ep {
      display: flex;
      align-items: center;
      gap: 8px;
      background: var(--surface);
      padding: 8px 11px;
      border-radius: 8px;
      border: 1px solid var(--border);
      flex-wrap: wrap;
    }
    .method {
      font-weight: 700;
      font-size: 11px;
      padding: 2px 8px;
      border-radius: 5px;
      background: var(--good-bg);
      color: var(--good);
    }
    .method.post { background: var(--ochre-bg); color: var(--ochre); }
    code {
      font-family: 'IBM Plex Mono', ui-monospace, SFMono-Regular, monospace;
      color: var(--text);
      font-size: 12px;
      font-weight: 500;
    }
    .ep span.desc { color: var(--muted); margin-left: auto; font-size: 12.5px; }
    .quiz-prompt { color: var(--muted); font-size: 15px; line-height: 1.5; }
    .quiz-word {
      font-family: 'Lora', Georgia, serif;
      font-size: 30px;
      font-weight: 700;
      color: var(--accent);
      margin: 6px 0 4px;
    }
    .quiz-meaning { color: var(--text); font-size: 15px; margin-bottom: 14px; }
    .options { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
    button {
      font-family: inherit;
      background: var(--surface);
      color: var(--text);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 10px 13px;
      font-weight: 600;
      cursor: pointer;
      font-size: 14.5px;
      transition: background 0.15s, border-color 0.15s;
    }
    button:hover:not(:disabled) {
      background: #e7decb;
      border-color: #c9bca2;
    }
    button:disabled { cursor: default; opacity: 0.92; }
    button.correct { background: var(--good-bg); border-color: var(--good); color: var(--good); }
    button.wrong { background: var(--bad-bg); border-color: var(--bad); color: var(--bad); }
    .note {
      margin-top: 14px;
      padding: 12px 14px;
      border-radius: 8px;
      background: var(--surface);
      border: 1px solid var(--border);
      font-size: 14px;
      line-height: 1.55;
      display: none;
    }
    .note-desc { color: var(--muted); display: block; margin-top: 6px; }
    .controls { display: flex; gap: 10px; margin-bottom: 14px; flex-wrap: wrap; align-items: center; }
    input, select {
      font-family: inherit;
      background: var(--card);
      color: var(--text);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 8px 11px;
      font-size: 14px;
    }
    input:focus, select:focus {
      outline: 2px solid rgba(140, 59, 43, 0.25);
      border-color: var(--accent);
    }
    table { width: 100%; border-collapse: collapse; font-size: 14px; }
    th, td { text-align: left; padding: 10px 9px; border-bottom: 1px solid var(--border); vertical-align: top; }
    th {
      color: var(--muted);
      font-size: 12px;
      text-transform: uppercase;
      letter-spacing: 0.07em;
      background: var(--surface);
    }
    tbody tr:hover { background: #f8f4ea; }
    .tag {
      background: var(--surface);
      border: 1px solid var(--border);
      color: var(--accent);
      padding: 2px 9px;
      border-radius: 999px;
      font-size: 12px;
      font-weight: 700;
      white-space: nowrap;
      display: inline-block;
    }
    .pager {
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin-top: 14px;
      flex-wrap: wrap;
      gap: 10px;
      color: var(--muted);
      font-size: 14px;
    }
    .mini-meta { font-size: 12.5px; color: var(--muted); margin-top: 3px; }
  </style>
</head>
<body>
  <div class="container">
    <header>
      <div>
        <h1>KökenAPI</h1>
        <div class="sub">10.000 Kelimelik Türkçe Etimoloji, Giriş Yılı ve Bilgi Yarışması API'si (FastAPI + PostgreSQL)</div>
      </div>
      <div class="pills">
        <a class="pill" href="/">Oyunu Aç (PWA)</a>
        <a class="pill" href="/docs" target="_blank">Swagger UI (/docs)</a>
        <a class="pill" href="/redoc" target="_blank">ReDoc (/redoc)</a>
        <a class="pill" href="/openapi.json" target="_blank">OpenAPI JSON</a>
        <a class="pill" href="/api/v1/export" target="_blank">Export JSON</a>
      </div>
    </header>

    <div class="grid">
      <div class="card">
        <h2>Canlı Bilgi Yarışması Testi</h2>
        <div class="controls">
          <select id="quizMode" onchange="loadQuestion()">
            <option value="origin">Mod: Köken Dili Tahmini</option>
            <option value="year">Mod: Giriş Dönemi Tahmini</option>
            <option value="odd_one_out">Mod: Farklı Olanı Bul</option>
            <option value="older">Mod: Hangisi Daha Eski?</option>
            <option value="mixed">Mod: Karışık</option>
          </select>
          <button type="button" onclick="loadQuestion()">Yeni Soru</button>
        </div>
        <div id="quizPrompt" class="quiz-prompt"></div>
        <div class="quiz-word" id="quizWord">...</div>
        <div class="quiz-meaning" id="quizMeaning"></div>
        <div class="options" id="quizOptions"></div>
        <div class="note" id="quizNote"></div>
      </div>

      <div style="display:flex; flex-direction:column; gap:20px;">
        <div class="card">
          <h2>Günlük Liderlik Tablosu</h2>
          <table>
            <thead>
              <tr><th>#</th><th>Oyuncu</th><th>Skor</th><th>Doğru</th></tr>
            </thead>
            <tbody id="leaderRows">
              <tr><td colspan="4" style="color:var(--muted);">Henüz skor kaydedilmedi.</td></tr>
            </tbody>
          </table>
        </div>

        <div class="card">
          <h2>Başlıca API Uç Noktaları</h2>
          <div class="endpoints">
            <div class="ep"><span class="method">GET</span><code>/api/v1/words</code><span class="desc">Filtrele &amp; ara</span></div>
            <div class="ep"><span class="method">GET</span><code>/api/v1/quiz/random</code><span class="desc">5 modda soru üret</span></div>
            <div class="ep"><span class="method">GET</span><code>/api/v1/quiz/daily</code><span class="desc">Günün 10 sorusu</span></div>
            <div class="ep"><span class="method post">POST</span><code>/api/v1/quiz/check</code><span class="desc">Cevap doğrula</span></div>
            <div class="ep"><span class="method post">POST</span><code>/api/v1/scores</code><span class="desc">Skor kaydet</span></div>
            <div class="ep"><span class="method">GET</span><code>/api/v1/leaderboard</code><span class="desc">Sıralama</span></div>
            <div class="ep"><span class="method">GET</span><code>/api/v1/players/{id}/stats</code><span class="desc">Oyuncu serisi</span></div>
          </div>
        </div>
      </div>
    </div>

    <div class="card" style="margin-top:20px;">
      <h2>Kelime Veri Seti Gezgini (<span id="totalCount">0</span> kelime)</h2>
      <div class="controls">
        <input id="searchInput" placeholder="Kelime, anlam veya örnek ara..." oninput="resetAndLoad()" style="min-width:240px;" />
        <select id="langFilter" onchange="resetAndLoad()">
          <option value="">Tüm Diller</option>
        </select>
        <select id="diffFilter" onchange="resetAndLoad()">
          <option value="">Tüm Zorluklar</option>
          <option value="1">Kolay (1)</option>
          <option value="2">Orta (2)</option>
          <option value="3">Zor (3)</option>
        </select>
      </div>
      <div style="overflow-x:auto;">
        <table>
          <thead>
            <tr>
              <th>#</th>
              <th>Kelime</th>
              <th>Köken Dil</th>
              <th>Giriş</th>
              <th>Anlam &amp; Örnek Cümle</th>
              <th>Akraba Kelimeler</th>
            </tr>
          </thead>
          <tbody id="wordRows"></tbody>
        </table>
      </div>
      <div class="pager">
        <span id="pageInfo">Sayfa 1</span>
        <div style="display:flex; gap:8px;">
          <button type="button" id="prevBtn" onclick="changePage(-1)">← Önceki</button>
          <button type="button" id="nextBtn" onclick="changePage(1)">Sonraki →</button>
        </div>
      </div>
    </div>
  </div>

  <script>
    let currentQuestion = null;
    let currentOffset = 0;
    const PAGE_SIZE = 20;
    let lastTotal = 0;

    async function loadLanguages() {
      const res = await fetch('/api/v1/languages');
      const data = await res.json();
      const sel = document.getElementById('langFilter');
      data.forEach(item => {
        const opt = document.createElement('option');
        opt.value = item.dil;
        opt.textContent = `${item.dil} (${item.adet})`;
        sel.appendChild(opt);
      });
    }

    function resetAndLoad() {
      currentOffset = 0;
      loadWords();
    }

    function changePage(dir) {
      const next = currentOffset + dir * PAGE_SIZE;
      if (next < 0 || next >= lastTotal) return;
      currentOffset = next;
      loadWords();
    }

    async function loadWords() {
      const q = document.getElementById('searchInput').value.trim();
      const lang = document.getElementById('langFilter').value;
      const diff = document.getElementById('diffFilter').value;
      const params = new URLSearchParams({ limit: String(PAGE_SIZE), offset: String(currentOffset) });
      if (q) params.set('q', q);
      if (lang) params.set('lang', lang);
      if (diff) params.set('difficulty', diff);

      const res = await fetch(`/api/v1/words?${params.toString()}`);
      const data = await res.json();
      lastTotal = data.total;
      document.getElementById('totalCount').textContent = data.total;
      const tbody = document.getElementById('wordRows');
      tbody.innerHTML = '';
      data.items.forEach(w => {
        const tr = document.createElement('tr');
        const relatives = (w.akraba_kelimeler || []).join(', ');
        const yearCell = w.giris_yili != null
          ? `<strong>${w.giris_yili}</strong><div class="mini-meta">${w.giris_donemi || ''}</div>`
          : `<span class="mini-meta">—</span>`;
        const exCell = w.ornek_cumle ? `<div class="mini-meta">“${w.ornek_cumle}”</div>` : '';
        tr.innerHTML = `
          <td>${w.id}</td>
          <td><strong>${w.kelime}</strong><div class="mini-meta">${w.orijinal}</div></td>
          <td><span class="tag">${w.koken_dil}</span></td>
          <td>${yearCell}</td>
          <td>${w.anlam}${exCell}</td>
          <td>${relatives || '—'}</td>
        `;
        tbody.appendChild(tr);
      });

      const page = Math.floor(currentOffset / PAGE_SIZE) + 1;
      const totalPages = Math.max(1, Math.ceil(lastTotal / PAGE_SIZE));
      document.getElementById('pageInfo').textContent = `Sayfa ${page} / ${totalPages}`;
      document.getElementById('prevBtn').disabled = currentOffset === 0;
      document.getElementById('nextBtn').disabled = (currentOffset + PAGE_SIZE) >= lastTotal;
    }

    async function loadLeaderboard() {
      const res = await fetch('/api/v1/leaderboard?mode=daily&limit=5');
      const data = await res.json();
      const tbody = document.getElementById('leaderRows');
      if (!data.items || data.items.length === 0) {
        tbody.innerHTML = '<tr><td colspan="4" style="color:var(--muted);">Henüz skor kaydedilmedi.</td></tr>';
        return;
      }
      tbody.innerHTML = '';
      data.items.forEach(row => {
        const tr = document.createElement('tr');
        tr.innerHTML = `
          <td><strong>${row.rank}</strong></td>
          <td>${row.player_name}</td>
          <td><strong>${row.score}</strong></td>
          <td>${row.correct_count}/${row.total_count}</td>
        `;
        tbody.appendChild(tr);
      });
    }

    async function loadQuestion() {
      const mode = document.getElementById('quizMode').value;
      const res = await fetch(`/api/v1/quiz/random?count=1&mode=${encodeURIComponent(mode)}`);
      const data = await res.json();
      currentQuestion = data.questions[0];
      document.getElementById('quizPrompt').textContent = currentQuestion.prompt;
      const showSingleWord = currentQuestion.mode === 'origin' || currentQuestion.mode === 'year';
      document.getElementById('quizWord').textContent = showSingleWord ? currentQuestion.kelime : '4 Kelimeyi Karşılaştır';
      document.getElementById('quizMeaning').textContent = showSingleWord
        ? `Anlam: ${currentQuestion.anlam}`
        : (currentQuestion.mode === 'odd_one_out' ? currentQuestion.anlam : 'Aşağıdaki kelimelerden en eski olanı seçin.');
      const note = document.getElementById('quizNote');
      note.style.display = 'none';
      note.innerHTML = '';
      const opts = document.getElementById('quizOptions');
      opts.innerHTML = '';
      currentQuestion.options.forEach(opt => {
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.textContent = opt;
        btn.onclick = () => answerQuestion(btn, opt);
        opts.appendChild(btn);
      });
    }

    async function answerQuestion(clickedBtn, answer) {
      if (!currentQuestion) return;
      const res = await fetch('/api/v1/quiz/check', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          word_id: currentQuestion.word_id,
          mode: currentQuestion.mode,
          answer,
        }),
      });
      const result = await res.json();
      const buttons = document.querySelectorAll('#quizOptions button');
      buttons.forEach(b => {
        b.disabled = true;
        if (b.textContent === result.correct_answer) b.classList.add('correct');
        else if (b === clickedBtn && !result.correct) b.classList.add('wrong');
      });
      const note = document.getElementById('quizNote');
      const w = result.word;
      const relatives = (w.akraba_kelimeler || []).join(', ');
      let extra = '';
      if (currentQuestion.related_words && currentQuestion.related_words.length > 0) {
        extra = '<div style="margin-top:8px;"><strong>Seçenekler:</strong> ' +
          currentQuestion.related_words.map(r => `${r.kelime} (${r.koken_dil}${r.giris_yili != null ? `, ${r.giris_yili}` : ''})`).join(' · ') +
          '</div>';
      }
      const yearPart = w.giris_yili != null ? ` • Giriş: <strong>${w.giris_yili}</strong> (${w.giris_donemi || ''})` : '';
      const exPart = w.ornek_cumle ? `<span class="note-desc"><strong>Örnek:</strong> “${w.ornek_cumle}”</span>` : '';
      const relPart = relatives ? `<span class="note-desc"><strong>Akraba Kelimeler:</strong> ${relatives}</span>` : '';
      note.innerHTML = `
        <strong>${result.correct ? 'Doğru!' : 'Yanlış!'}</strong>
        <strong>${w.kelime}</strong> ← ${w.koken_dil} (${w.orijinal})${yearPart}
        <span class="note-desc">${currentQuestion.aciklama}</span>
        ${exPart}
        ${relPart}
        ${extra}
      `;
      note.style.display = 'block';
    }

    loadLanguages();
    loadWords();
    loadLeaderboard();
    loadQuestion();
  </script>
</body>
</html>
"""
