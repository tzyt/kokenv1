"""Quiz question generation (5 modes), daily quiz, and answer checking."""

from __future__ import annotations

import datetime
import hashlib
import random
from typing import Any

from .models import tr_lower

YEAR_BUCKETS: tuple[str, ...] = (
    "11. yüzyıl ve öncesi",
    "12-14. yüzyıl",
    "15-16. yüzyıl",
    "17-18. yüzyıl",
    "19. yüzyıl",
    "20. yüzyıl",
)

ALL_QUIZ_MODES: tuple[str, ...] = ("origin", "year", "odd_one_out", "older")


def year_bucket(year: int) -> str:
    """Map an entry year into a historical quiz period bucket."""
    if year <= 1100:
        return YEAR_BUCKETS[0]
    if year <= 1400:
        return YEAR_BUCKETS[1]
    if year <= 1600:
        return YEAR_BUCKETS[2]
    if year <= 1800:
        return YEAR_BUCKETS[3]
    if year <= 1900:
        return YEAR_BUCKETS[4]
    return YEAR_BUCKETS[5]


def _word_summary(word: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": word["id"],
        "kelime": word["kelime"],
        "koken_dil": word["koken_dil"],
        "giris_yili": word.get("giris_yili"),
        "giris_donemi": word.get("giris_donemi"),
        "anlam": word["anlam"],
    }


def _build_origin_or_year(
    word: dict[str, Any],
    q_mode: str,
    all_languages: list[str],
    rng: random.Random,
    hide_answers: bool,
) -> dict[str, Any]:
    if q_mode == "year":
        if word.get("giris_yili") is None:
            raise ValueError("year modu icin giris_yili gereklidir.")
        correct = year_bucket(int(word["giris_yili"]))
        pool = [b for b in YEAR_BUCKETS if b != correct]
        distractors = rng.sample(pool, 3)
        prompt = f"'{word['kelime']}' kelimesi Türkçede ilk kez hangi dönemde görülmüştür?"
    else:
        q_mode = "origin"
        correct = word["koken_dil"]
        pool = [lang for lang in all_languages if lang != correct]
        if len(pool) < 3:
            pool = sorted({"Türkçe", "Arapça", "Farsça", "Fransızca", "İtalyanca", "Yunanca"} - {correct})
        distractors = rng.sample(pool, 3)
        prompt = f"'{word['kelime']}' kelimesi Türkçeye hangi dilden geçmiştir?"

    options = [correct, *distractors]
    rng.shuffle(options)

    return {
        "word_id": word["id"],
        "mode": q_mode,
        "prompt": prompt,
        "kelime": word["kelime"],
        "anlam": word["anlam"],
        "options": options,
        "correct_option": None if hide_answers else correct,
        "koken_dil": word["koken_dil"],
        "giris_yili": word.get("giris_yili"),
        "giris_donemi": word.get("giris_donemi"),
        "orijinal": word["orijinal"],
        "aciklama": word["aciklama"],
        "ornek_cumle": word.get("ornek_cumle", ""),
        "akraba_kelimeler": list(word.get("akraba_kelimeler", [])),
        "zorluk": word["zorluk"],
        "kategori": word["kategori"],
        "kaynak": word["kaynak"],
        "related_words": [],
    }


def _build_odd_one_out(
    odd_word: dict[str, Any],
    by_lang: dict[str, list[dict[str, Any]]],
    eligible_langs: list[str],
    rng: random.Random,
    hide_answers: bool,
) -> dict[str, Any] | None:
    other_langs = [lang for lang in eligible_langs if lang != odd_word["koken_dil"]]
    if not other_langs:
        return None

    major_lang = rng.choice(other_langs)
    peers = rng.sample(by_lang[major_lang], 3)
    group = [*peers, odd_word]
    rng.shuffle(group)

    options = [w["kelime"] for w in group]
    return {
        "word_id": odd_word["id"],
        "mode": "odd_one_out",
        "prompt": "Aşağıdaki 4 kelimeden hangisi köken dili bakımından diğerlerinden FARKLIDIR?",
        "kelime": odd_word["kelime"],
        "anlam": "3 kelime aynı köken dilinden, 1 kelime farklı bir dilden.",
        "options": options,
        "correct_option": None if hide_answers else odd_word["kelime"],
        "koken_dil": odd_word["koken_dil"],
        "giris_yili": odd_word.get("giris_yili"),
        "giris_donemi": odd_word.get("giris_donemi"),
        "orijinal": odd_word["orijinal"],
        "aciklama": (
            f"Diğer 3 kelime ({', '.join(p['kelime'] for p in peers)}) {major_lang} kökenlidir; "
            f"'{odd_word['kelime']}' ise {odd_word['koken_dil']} kökenlidir. {odd_word['aciklama']}"
        ),
        "ornek_cumle": odd_word.get("ornek_cumle", ""),
        "akraba_kelimeler": list(odd_word.get("akraba_kelimeler", [])),
        "zorluk": odd_word["zorluk"],
        "kategori": odd_word["kategori"],
        "kaynak": odd_word["kaynak"],
        "related_words": [_word_summary(w) for w in group],
    }


def _build_older(
    anchor_word: dict[str, Any],
    dated_words: list[dict[str, Any]],
    rng: random.Random,
    hide_answers: bool,
) -> dict[str, Any] | None:
    if anchor_word.get("giris_yili") is None or len(dated_words) < 4:
        return None

    anchor_id = anchor_word["id"]
    n_dated = len(dated_words)
    for _ in range(40):
        picks: list[dict[str, Any]] = [anchor_word]
        seen_ids = {anchor_id}
        while len(picks) < 4:
            cand = dated_words[rng.randrange(n_dated)]
            if cand["id"] not in seen_ids:
                seen_ids.add(cand["id"])
                picks.append(cand)
        years = [int(w["giris_yili"]) for w in picks]
        if len(set(years)) < 4:
            continue
        ordered = sorted(picks, key=lambda w: int(w["giris_yili"]))
        if int(ordered[1]["giris_yili"]) - int(ordered[0]["giris_yili"]) >= 50:
            oldest = ordered[0]
            group = list(picks)
            rng.shuffle(group)
            return {
                "word_id": oldest["id"],
                "mode": "older",
                "prompt": "Aşağıdaki 4 kelimeden hangisi Türkçeye EN ESKİ dönemde girmiştir?",
                "kelime": oldest["kelime"],
                "anlam": oldest["anlam"],
                "options": [w["kelime"] for w in group],
                "correct_option": None if hide_answers else oldest["kelime"],
                "koken_dil": oldest["koken_dil"],
                "giris_yili": oldest["giris_yili"],
                "giris_donemi": oldest["giris_donemi"],
                "orijinal": oldest["orijinal"],
                "aciklama": (
                    f"En eski kelime '{oldest['kelime']}' ({oldest['giris_yili']} — {oldest['giris_donemi']}). "
                    f"{oldest['aciklama']}"
                ),
                "ornek_cumle": oldest.get("ornek_cumle", ""),
                "akraba_kelimeler": list(oldest.get("akraba_kelimeler", [])),
                "zorluk": oldest["zorluk"],
                "kategori": oldest["kategori"],
                "kaynak": oldest["kaynak"],
                "related_words": [_word_summary(w) for w in ordered],
            }
    return None


def generate_quiz(
    words: list[dict[str, Any]],
    count: int = 10,
    mode: str = "origin",
    difficulty: int | None = None,
    exclude_ids: set[int] | None = None,
    hide_answers: bool = False,
    seed: int | None = None,
) -> list[dict[str, Any]]:
    """Generate unique multiple-choice etymology questions across 5 modes.

    Words without a verified giris_yili participate in 'origin' and 'odd_one_out'
    modes, while 'year' and 'older' modes strictly draw from dated words.
    """
    if mode not in (*ALL_QUIZ_MODES, "mixed"):
        raise ValueError("mode 'origin', 'year', 'odd_one_out', 'older' veya 'mixed' olmalidir.")

    excluded = exclude_ids or set()
    filtered = [
        w
        for w in words
        if (difficulty is None or int(w["zorluk"]) == int(difficulty))
        and int(w["id"]) not in excluded
    ]
    if not filtered:
        return []

    rng = random.Random(seed)
    by_lang: dict[str, list[dict[str, Any]]] = {}
    dated_words: list[dict[str, Any]] = []
    for w in words:
        by_lang.setdefault(w["koken_dil"], []).append(w)
        if w.get("giris_yili") is not None:
            dated_words.append(w)

    all_languages = sorted(by_lang.keys())
    eligible_langs = [lang for lang, group in by_lang.items() if len(group) >= 3]

    pool = list(filtered)
    rng.shuffle(pool)
    dated_pool = [w for w in pool if w.get("giris_yili") is not None]

    questions: list[dict[str, Any]] = []
    used_target_ids: set[int] = set()
    pool_idx = 0
    dated_idx = 0

    def next_unused(source: list[dict[str, Any]], start: int) -> tuple[dict[str, Any] | None, int]:
        i = start
        while i < len(source):
            cand = source[i]
            i += 1
            if int(cand["id"]) not in used_target_ids:
                return cand, i
        return None, i

    max_attempts = count * 4 + 20
    for step in range(max_attempts):
        if len(questions) >= count:
            break
        q_mode = ALL_QUIZ_MODES[len(questions) % len(ALL_QUIZ_MODES)] if mode == "mixed" else mode

        q: dict[str, Any] | None = None
        if q_mode in ("year", "older"):
            word, dated_idx = next_unused(dated_pool, dated_idx)
            if word is None:
                if mode != "mixed":
                    break
                # Fallback to origin when dated pool is exhausted in mixed mode
                word, pool_idx = next_unused(pool, pool_idx)
                if word is None:
                    break
                q = _build_origin_or_year(word, "origin", all_languages, rng, hide_answers)
            elif q_mode == "year":
                q = _build_origin_or_year(word, "year", all_languages, rng, hide_answers)
            else:
                q = _build_older(word, dated_words, rng, hide_answers)
        else:
            word, pool_idx = next_unused(pool, pool_idx)
            if word is None:
                break
            if q_mode == "origin":
                q = _build_origin_or_year(word, "origin", all_languages, rng, hide_answers)
            elif q_mode == "odd_one_out":
                q = _build_odd_one_out(word, by_lang, eligible_langs, rng, hide_answers)

        if q is None:
            continue
        if int(q["word_id"]) in used_target_ids:
            continue
        used_target_ids.add(int(q["word_id"]))
        questions.append(q)

    return questions


def generate_daily_quiz(
    words: list[dict[str, Any]],
    date_str: str | None = None,
    count: int = 10,
    mode: str = "mixed",
    hide_answers: bool = False,
) -> dict[str, Any]:
    """Generate a deterministic daily quiz for an ISO YYYY-MM-DD date."""
    if date_str is None:
        date_str = datetime.date.today().isoformat()
    else:
        datetime.date.fromisoformat(date_str)

    digest = hashlib.sha256(f"koken-daily-{date_str}-{mode}".encode("utf-8")).hexdigest()
    seed = int(digest[:16], 16)
    questions = generate_quiz(
        words,
        count=count,
        mode=mode,
        hide_answers=hide_answers,
        seed=seed,
    )
    return {
        "date": date_str,
        "mode": mode,
        "count": len(questions),
        "questions": questions,
    }


def check_answer(word: dict[str, Any], mode: str, answer: str) -> dict[str, Any]:
    """Evaluate a submitted answer for any of the quiz modes."""
    if mode not in ALL_QUIZ_MODES:
        raise ValueError("mode 'origin', 'year', 'odd_one_out' veya 'older' olmalidir.")

    if mode == "origin":
        expected = word["koken_dil"]
    elif mode == "year":
        if word.get("giris_yili") is None:
            raise ValueError("Bu kelimenin giris yili bilgisi bulunmuyor.")
        expected = year_bucket(int(word["giris_yili"]))
    else:
        expected = word["kelime"]

    is_correct = tr_lower(answer.strip()) == tr_lower(expected)
    return {
        "correct": is_correct,
        "correct_answer": expected,
        "word": word,
    }
