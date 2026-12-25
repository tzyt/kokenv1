"""Extract 9,000 verified Turkish etymology entries from Kaikki Wiktionary dumps.

Preserves the 1,000 handcrafted entries in data/batches/01..10 and generates
data/batches/11_wiktionary_expanded.json so data/words.json reaches 10,000
unique words.

Only explicitly verified historical years are populated; entries without an
attested year keep giris_yili=None and giris_donemi=None so timeline/year
quiz modes never display fabricated dates.

Usage:
    python3 scripts/expand_from_wiktionary.py \
        --en-jsonl /path/to/enwikt_tr.jsonl.gz \
        --tr-jsonl /path/to/trwikt_tr.jsonl.gz \
        --target-new 9000
"""

from __future__ import annotations

import argparse
from collections import Counter
import gzip
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parent.parent
BATCHES_DIR = ROOT / "data" / "batches"
OUT_PATH = BATCHES_DIR / "11_wiktionary_expanded.json"

VALID_WORD_RE = re.compile(r"^[a-zçğıöşüâîû]{2,22}$")
MIN_LANG_TOTAL_NEW = 7  # keep languages well-represented in quiz distractors

ALLOWED_LANGS = {
    "Türkçe",
    "Arapça",
    "Farsça",
    "Fransızca",
    "İngilizce",
    "İtalyanca",
    "Yunanca",
    "Almanca",
    "Rusça",
    "Moğolca",
    "Ermenice",
    "İspanyolca",
    "Latince",
    "Bulgarca",
    "Macarca",
    "Rumence",
    "Arnavutça",
    "Gürcüce",
    "Kürtçe",
    "Süryanice",
    "Çince",
    "Japonca",
    "Slavca",
    "Soğdca",
}

MINORITY_BONUS_LANGS = {
    "Farsça",
    "İngilizce",
    "İtalyanca",
    "Yunanca",
    "Almanca",
    "Rusça",
    "Moğolca",
    "Ermenice",
    "İspanyolca",
    "Latince",
    "Bulgarca",
    "Macarca",
    "Japonca",
    "Çince",
    "Slavca",
    "Kürtçe",
    "Soğdca",
}

EN_LANG_PATTERNS: list[tuple[str, str]] = [
    ("Ottoman Turkish", "_OTA_"),
    ("Old Anatolian Turkish", "_TRK_"),
    ("Old Turkic", "_TRK_"),
    ("Old Uyghur", "_TRK_"),
    ("Middle Turkic", "_TRK_"),
    ("Proto-Common Turkic", "_TRK_"),
    ("Proto-Turkic", "_TRK_"),
    ("Common Turkic", "_TRK_"),
    ("Karakhanid", "_TRK_"),
    ("Chagatai", "_TRK_"),
    ("Kipchak", "_TRK_"),
    ("Oghuz", "_TRK_"),
    ("Azerbaijani", "Türkçe"),
    ("Turkmen", "Türkçe"),
    ("Kazakh", "Türkçe"),
    ("Uzbek", "Türkçe"),
    ("Tatar", "Türkçe"),
    ("Crimean Tatar", "Türkçe"),
    ("Turkish", "_TRK_"),
    ("Classical Persian", "Farsça"),
    ("Middle Persian", "Farsça"),
    ("Early New Persian", "Farsça"),
    ("New Persian", "Farsça"),
    ("Old Persian", "Farsça"),
    ("Iranian Persian", "Farsça"),
    ("Persian", "Farsça"),
    ("North Levantine Arabic", "Arapça"),
    ("South Levantine Arabic", "Arapça"),
    ("Classical Arabic", "Arapça"),
    ("Egyptian Arabic", "Arapça"),
    ("Levantine Arabic", "Arapça"),
    ("Iraqi Arabic", "Arapça"),
    ("Gulf Arabic", "Arapça"),
    ("Hijazi Arabic", "Arapça"),
    ("Moroccan Arabic", "Arapça"),
    ("Arabic", "Arapça"),
    ("Middle French", "Fransızca"),
    ("Old French", "Fransızca"),
    ("French", "Fransızca"),
    ("Medieval Greek", "Yunanca"),
    ("Byzantine Greek", "Yunanca"),
    ("Ancient Greek", "Yunanca"),
    ("Koine Greek", "Yunanca"),
    ("Pontic Greek", "Yunanca"),
    ("Cappadocian Greek", "Yunanca"),
    ("Greek", "Yunanca"),
    ("Venetian", "İtalyanca"),
    ("Ligurian", "İtalyanca"),
    ("Genoese", "İtalyanca"),
    ("Sicilian", "İtalyanca"),
    ("Neapolitan", "İtalyanca"),
    ("Old Italian", "İtalyanca"),
    ("Italian", "İtalyanca"),
    ("American English", "İngilizce"),
    ("British English", "İngilizce"),
    ("Middle English", "İngilizce"),
    ("Old English", "İngilizce"),
    ("English", "İngilizce"),
    ("Middle High German", "Almanca"),
    ("Low German", "Almanca"),
    ("German", "Almanca"),
    ("Middle Mongol", "Moğolca"),
    ("Classical Mongolian", "Moğolca"),
    ("Mongolian", "Moğolca"),
    ("Old Armenian", "Ermenice"),
    ("Middle Armenian", "Ermenice"),
    ("Western Armenian", "Ermenice"),
    ("Armenian", "Ermenice"),
    ("Russian", "Rusça"),
    ("Old East Slavic", "Rusça"),
    ("Spanish", "İspanyolca"),
    ("Ladino", "İspanyolca"),
    ("Judaeo-Spanish", "İspanyolca"),
    ("Medieval Latin", "Latince"),
    ("New Latin", "Latince"),
    ("Late Latin", "Latince"),
    ("Vulgar Latin", "Latince"),
    ("Ecclesiastical Latin", "Latince"),
    ("Latin", "Latince"),
    ("Bulgarian", "Bulgarca"),
    ("Hungarian", "Macarca"),
    ("Romanian", "Rumence"),
    ("Albanian", "Arnavutça"),
    ("Georgian", "Gürcüce"),
    ("Northern Kurdish", "Kürtçe"),
    ("Kurmanji", "Kürtçe"),
    ("Kurdish", "Kürtçe"),
    ("Classical Syriac", "Süryanice"),
    ("Syriac", "Süryanice"),
    ("Middle Chinese", "Çince"),
    ("Mandarin", "Çince"),
    ("Cantonese", "Çince"),
    ("Chinese", "Çince"),
    ("Japanese", "Japonca"),
    ("Sogdian", "Soğdca"),
    ("Proto-Slavic", "Slavca"),
    ("Old Church Slavonic", "Slavca"),
    ("Slavic", "Slavca"),
]
_LANG_ALT = "|".join(re.escape(name) for name, _ in EN_LANG_PATTERNS)
_LANG_MAP_LOWER = {k.lower(): v for k, v in EN_LANG_PATTERNS}
_STEP_RE = re.compile(
    rf"(?:\b(?:inherited from|borrowed from|unadapted borrowing from|learned borrowing from|"
    rf"semi-learned borrowing from|orthographic borrowing from|adapted borrowing from|"
    rf"derived from|ultimately from|from|via|through)\s+|,\s*)"
    rf"({_LANG_ALT})\b(?:\s+([^.,;()\n]{{1,55}}))?(?:\s*\(([^)\n]{{1,85}})\))?",
    re.IGNORECASE,
)

TR_LANG_PREFIXES: list[tuple[str, str]] = [
    ("Osmanlı Türkçesi", "_OTA_"),
    ("Eski Anadolu Türkçesi", "_TRK_"),
    ("Eski Türkçe", "_TRK_"),
    ("Ana Türkçe", "_TRK_"),
    ("Orta Türkçe", "_TRK_"),
    ("Çağatayca", "_TRK_"),
    ("Türkçe", "_TRK_"),
    ("Klasik Farsça", "Farsça"),
    ("Orta Farsça", "Farsça"),
    ("Farsça", "Farsça"),
    ("Arapça", "Arapça"),
    ("Fransızca", "Fransızca"),
    ("İtalyanca", "İtalyanca"),
    ("Venedikçe", "İtalyanca"),
    ("Cenevizce", "İtalyanca"),
    ("Eski Yunanca", "Yunanca"),
    ("Orta Yunanca", "Yunanca"),
    ("Bizans Yunancası", "Yunanca"),
    ("Yunanca", "Yunanca"),
    ("İngilizce", "İngilizce"),
    ("Almanca", "Almanca"),
    ("Rusça", "Rusça"),
    ("Orta Moğolca", "Moğolca"),
    ("Moğolca", "Moğolca"),
    ("Ermenice", "Ermenice"),
    ("İspanyolca", "İspanyolca"),
    ("Latince", "Latince"),
    ("Bulgarca", "Bulgarca"),
    ("Macarca", "Macarca"),
    ("Rumence", "Rumence"),
    ("Arnavutça", "Arnavutça"),
    ("Gürcüce", "Gürcüce"),
    ("Kürtçe", "Kürtçe"),
    ("Süryanice", "Süryanice"),
    ("Çince", "Çince"),
    ("Japonca", "Japonca"),
    ("Slavca", "Slavca"),
    ("Soğdca", "Soğdca"),
]
_TR_LANG_ALT = "|".join(re.escape(k) for k, _ in TR_LANG_PREFIXES)
_TR_LANG_MAP = dict(TR_LANG_PREFIXES)
_TR_STEP_RE = re.compile(rf"\b({_TR_LANG_ALT})(?:dan|den|tan|ten|ya|ye|nın|nin)?\b")

# Map semantic topics / keywords to Köken's 11 categories
CATEGORY_KEYWORDS: list[tuple[str, tuple[str, ...]]] = [
    (
        "Yemek & İçecek",
        (
            "mutfak", "yiyecek", "içecek", "yemek", "tatlı", "meyve", "sebze", "baharat",
            "gıda", "ekmek", "çorba", "peynir", "süt", "şarap", "kahve", "çay", "hamur",
            "pişir", "fırın", "et ", "balık yemeği", "pasta", "reçel", "şerbet", "lokma",
        ),
    ),
    (
        "Sağlık & İnsan",
        (
            "tıp", "anatomi", "hastalık", "organ", "vücut", "beden", "hekim", "ilaç",
            "sağlık", "cerrahi", "psikoloji", "ruh bilim", "duygu", "ağrı", "kan ",
            "kemik", "kas ", "damar", "beyin", "sinir", "tedavi", "mikrop", "virüs",
            "akrabalık", "insan", "göz", "kulak", "kalp", "akciğer", "mide",
        ),
    ),
    (
        "Bilim & Teknoloji",
        (
            "bilim", "fizik", "kimya", "matematik", "biyoloji", "astronomi", "gök bilim",
            "bilişim", "bilgisayar", "teknoloji", "elektrik", "elektronik", "mühendislik",
            "jeoloji", "geometri", "atom", "molekül", "enerji", "makine", "cihaz",
            "aygıt", "yazılım", "donanım", "optik", "deney", "laboratuvar", "ölçü birimi",
            "element", "maden", "metal", "mineral", "kimyasal",
        ),
    ),
    (
        "Denizcilik & Ulaşım",
        (
            "denizcilik", "gemi", "tekne", "liman", "yelken", "kaptan", "deniz ",
            "ulaşım", "taşıt", "araba", "otomobil", "tren", "demiryolu", "uçak",
            "havacılık", "trafik", "yolculuk", "sefer", "vapur", "kayık", "iskele",
            "motor", "tekerlek", "fren", "vites", "köprü",
        ),
    ),
    (
        "Hukuk & Yönetim",
        (
            "hukuk", "yasa", "kanun", "mahkeme", "yargı", "suç", "ceza", "siyaset",
            "politika", "devlet", "yönetim", "idare", "askerlik", "ordu", "savaş",
            "silah", "diplomasi", "meclis", "bakan", "belediye", "vergi", "anayasa",
            "sözleşme", "dava", "hakim", "savcı", "avukat", "tüzük", "kararname",
            "bürokrasi", "memur", "rütbe", "komutan",
        ),
    ),
    (
        "Ticaret & Ekonomi",
        (
            "ekonomi", "iktisat", "ticaret", "finans", "banka", "para", "borsa",
            "muhasebe", "sigorta", "kredi", "faiz", "fiyat", "ücret", "maaş",
            "pazar", "satış", "alım", "şirket", "sermaye", "kâr", "zarar", "bütçe",
            "fatura", "gümrük", "ihracat", "ithalat", "tüccar", "esnaf", "müşteri",
            "borç", "alacak", "kira", "mülk",
        ),
    ),
    (
        "Sanat & Edebiyat",
        (
            "sanat", "edebiyat", "müzik", "musiki", "şiir", "roman", "tiyatro",
            "sinema", "resim", "heykel", "mimarlık", "mimari", "fotoğraf", "dans",
            "nota", "çalgı", "enstrüman", "şarkı", "türkü", "beste", "yazar", "şair",
            "sahne", "dil bilgisi", "dil bilimi", "gramer", "harf",
            "alfabe", "yazı", "kitap", "gazete", "dergi", "basın", "matbaa", "estetik",
        ),
    ),
    (
        "Spor & Eğlence",
        (
            "spor", "futbol", "basketbol", "tenis", "güreş", "yüzme", "atletizm",
            "satranç", "tavla", "iskambil", "oyuncak", "eğlence", "yarış", "turnuva",
            "hakem", "takım", "antrenman", "stadyum", "avcılık", "oyunu", "dans",
            "şenlik", "bayram", "panayır", "kumar",
        ),
    ),
    (
        "Doğa",
        (
            "doğa", "hayvan", "kuş", "balık", "böcek", "memeli", "sürüngen",
            "bitki", "botanik", "ağaç", "çiçek", "ot ", "orman", "dağ", "nehir",
            "ırmak", "göl", "ova", "vadi", "kaya", "taş", "toprak", "iklim",
            "hava durumu", "rüzgâr", "yağmur", "kar ", "fırtına", "coğrafya",
            "yeryüzü", "gökyüzü", "yıldız", "gezegen", "mevsim", "zooloji",
        ),
    ),
    (
        "Toplum & Kültür",
        (
            "din", "islam", "hristiyan", "mitoloji", "felsefe", "tarih", "sosyoloji",
            "toplum", "kültür", "gelenek", "görenek", "töre", "ahlak", "eğitim",
            "okul", "üniversite", "öğretmen", "öğrenci", "meslek", "inanç", "ibadet",
            "cami", "kilise", "tapınak", "tasavvuf", "tarikat", "halk", "millet",
            "aile", "evlilik", "düğün", "cenaze", "tören",
        ),
    ),
]

TRIVIAL_SUFFIXES = (
    "cılık", "cilik", "culuk", "cülük", "çılık", "çilik", "çuluk", "çülük",
    "sızlık", "sizlik", "suzluk", "süzlük",
    "laşmak", "leşmek", "lanmak", "lenmek",
    "lılık", "lilik", "luluk", "lülük",
    "lık", "lik", "luk", "lük",
    "sız", "siz", "suz", "süz",
)

# Words/glosses to exclude (vulgar, meta-linguistic placeholders, etc.)
BAD_GLOSS_TERMS = (
    "çekimi", "biçimi", "hâli", "çoğulu", "yazılışı", "kısaltması",
    "simgesi", "eş anlamlısı", "bkz.", "bakınız", "küfür", "argo", "kaba",
    "müstehcen", "cinsel organ",
)


def tr_lower(text: str) -> str:
    return text.replace("İ", "i").replace("I", "ı").lower()


def tr_capitalize(text: str) -> str:
    if not text:
        return text
    first = text[0]
    if first == "i":
        first = "İ"
    elif first == "ı":
        first = "I"
    else:
        first = first.upper()
    return first + text[1:]


def strip_etym_tree(text: str) -> str:
    if not text:
        return ""
    lines = text.splitlines()
    if lines and lines[0].strip().lower() == "etymology tree":
        for idx in range(1, len(lines)):
            s = lines[idx].strip()
            if re.match(
                r"^(Inherited|Borrowed|Unadapted|Learned|Semi-learned|From|Derived|Coined|Equivalent|By surface|Compound|Calque|Internationalism|Clipping|Back-formation|Blend|Shortening|Onomatopoeic)",
                s,
                re.IGNORECASE,
            ):
                return " ".join(lines[idx:])
        return lines[-1]
    return " ".join(lines)


def _clean_etymon(form: str, paren: str) -> str | None:
    if paren:
        t_part = re.split(r"[,;“\"(]", paren, maxsplit=1)[0].strip(" '\"*")
        # Keep asterisk if reconstructed Proto-Turkic
        if paren.strip().startswith("*") and t_part:
            t_part = "*" + t_part
        if (
            t_part
            and 1 < len(t_part) <= 40
            and not t_part.lower().startswith(("lit.", "literally", "plural", "compare", "see ", "i.e.", "from "))
        ):
            return t_part
    clean_form = form.strip(" ,;:\"“”'()")
    if (
        clean_form
        and 1 < len(clean_form) <= 40
        and not clean_form.lower().startswith(("the ", "a ", "an ", "word ", "noun ", "verb ", "language "))
    ):
        return clean_form
    return None


def parse_en_etym(etym_text: str) -> tuple[str | None, str | None, bool, bool]:
    """Return (koken_dil, orijinal, via_ota, via_persian_arabic)."""
    prose = strip_etym_tree(etym_text).strip()
    if not prose:
        return None, None, False, False

    core = re.split(
        r"(?:\.\s+|;\s+)(?:Cognate|Compare|Doublet|Related|See also|Akin|Also|Attested|First attested|The\s|Displaced|Replaced|Not to be|For the)",
        prose,
        maxsplit=1,
    )[0]
    core = re.split(r"\b(?:Compare|Cognate with|Doublet of)\b", core, maxsplit=1)[0]

    if re.search(
        r"\b(?:calque of|coined during the language reform|coined by the Turkish Language Association)\b",
        core,
        re.IGNORECASE,
    ):
        if re.search(
            r"\b(?:Old Turkic|Proto-Turkic|by surface analysis|from\s+[a-zçğıöşüâîû]+mak|\+\s*-)",
            core,
            re.IGNORECASE,
        ):
            return "Türkçe", None, False, False

    if re.match(r"^(?:By surface analysis|Equivalent to|From\s+[a-zçğıöşüâîû\-]+\s*\+|Coined by)", core, re.IGNORECASE):
        if not _STEP_RE.match(core):
            # Only trust pure surface-analysis as Türkçe when explicitly marked as Turkish coinage/native or simple -mak/-mek verb
            if re.search(r"\b(?:coined|Old Turkic|Proto-Turkic|Turkish suffix)\b", core, re.IGNORECASE):
                return "Türkçe", None, False, False
            # Defer to Turkish Wiktionary or root check (avoid tagging Persian/Arabic compounds like lafügüzaf as Türkçe)
            return "_SURFACE_", None, False, False

    core_nocalque = re.sub(
        r",?\s*(?:a\s+)?(?:calque|semantic loan|loan translation)\s+of\b[^.;]*",
        "",
        core,
        flags=re.IGNORECASE,
    )

    steps = list(_STEP_RE.finditer(core_nocalque))
    if not steps:
        if re.search(r"\b(?:onomatopoeic|onomatopoeia|imitative|sound-symbolic)\b", core, re.IGNORECASE):
            return "Türkçe", None, False, False
        return None, None, False, False

    chain: list[tuple[str, str | None]] = []
    for m in steps:
        mapped = _LANG_MAP_LOWER.get(m.group(1).lower())
        if not mapped:
            continue
        etymon = _clean_etymon(m.group(2) or "", m.group(3) or "")
        chain.append((mapped, etymon))

    saw_ota = False
    saw_trk = False
    trk_etymon = None
    for idx, (lang, etymon) in enumerate(chain):
        if lang == "_OTA_":
            saw_ota = True
            if etymon and not trk_etymon:
                trk_etymon = etymon
            continue
        if lang == "_TRK_":
            saw_trk = True
            if etymon:
                trk_etymon = etymon
            continue
        if lang == "Farsça" and idx + 1 < len(chain) and chain[idx + 1][0] == "Arapça":
            return "Arapça", chain[idx + 1][1] or etymon, saw_ota, True
        if lang in ALLOWED_LANGS:
            return lang, etymon, saw_ota, False
        return None, None, saw_ota, False

    if saw_trk:
        return "Türkçe", trk_etymon, saw_ota, False
    return None, None, saw_ota, False


def parse_tr_etym(etym_text: str, cats: set[str]) -> tuple[str | None, str | None]:
    """Return (koken_dil, extracted_etymon) from Turkish Wiktionary."""
    if etym_text:
        core = re.split(r"\.\s+(?:Ayrıca|Karşılaştır|Kökteş|Bkz)", etym_text, maxsplit=1)[0]
        core = re.sub(r"[^.,;]*öykünme[^.,;]*", "", core, flags=re.IGNORECASE)
        hits = []
        for m in _TR_STEP_RE.finditer(core):
            mapped = _TR_LANG_MAP.get(m.group(1))
            if mapped:
                hits.append((mapped, m.end()))
        saw_trk = False
        for idx, (lang, pos_end) in enumerate(hits):
            if lang == "_OTA_":
                continue
            if lang == "_TRK_":
                saw_trk = True
                continue
            # Extract word right after language name
            after = core[pos_end:pos_end + 45].strip()
            et_m = re.match(r"^([^\s.,;()\"“”]+)", after)
            etymon = et_m.group(1).strip(" '\"") if et_m else None
            if etymon and (len(etymon) <= 1 or etymon.lower() in ("sözcüğünden", "kelimesinden", "kökenli", "kökenlidir", "ve", "veya", "ile", "bir", "bu")):
                etymon = None
            if lang == "Farsça" and idx + 1 < len(hits) and hits[idx + 1][0] == "Arapça":
                return "Arapça", etymon
            if lang in ALLOWED_LANGS:
                return lang, etymon
            return None, None
        if saw_trk:
            return "Türkçe", None

    bor_langs = []
    origin_langs = []
    for c in cats:
        m = re.match(r"^(.+?)(?:dan|den|tan|ten)\s+(?:nakledilen|alınan|ödünçlenen)\s+Türkçe sözcükler$", c)
        if m and m.group(1) in _TR_LANG_MAP:
            v = _TR_LANG_MAP[m.group(1)]
            if v in ALLOWED_LANGS:
                bor_langs.append(v)
        m2 = re.match(r"^(.+?)\s+kökenli Türkçe sözcükler$", c)
        if m2 and m2.group(1) in _TR_LANG_MAP:
            v = _TR_LANG_MAP[m2.group(1)]
            if v in ALLOWED_LANGS:
                origin_langs.append(v)
    if len(set(bor_langs)) == 1:
        return bor_langs[0], None
    if "Arapça" in origin_langs and set(origin_langs) <= {"Arapça", "Farsça"}:
        return "Arapça", None
    if len(set(origin_langs)) == 1:
        return origin_langs[0], None
    return None, None


def clean_tr_etym_text(raw: str, lang: str) -> str | None:
    """Clean Turkish Wiktionary etymology prose if it is readable and consistent."""
    if not raw:
        return None
    txt = re.sub(r"\s+", " ", raw).strip()
    # Remove wiki lang code tags like (en), (fr), (el), (ar), (ota), (tr)
    txt = re.sub(r"\s*\([a-z]{2,4}(?:-[a-z]{2,4})?\)", "", txt)
    # Remove stray wiki markup or asterisks
    txt = txt.replace("Bu da * ", "Bu da ").replace("\"'", "'").replace("'\"", "'")
    txt = re.sub(r"\s+", " ", txt).strip()
    if len(txt) < 28 or "[" in txt or "{" in txt or "http" in txt.lower():
        return None
    # Require a proper Turkish etymology verb/phrase (skip terse fragments like "Arapça baha:ra:t")
    low = tr_lower(txt)
    if not any(
        tok in low
        for tok in (
            "sözcüğünden", "kelimesinden", "kökünden", "devralındı", "nakledildi",
            "alıntı", "geçmiştir", "türetil", "gelir", "gelmektedir", "oluşmuş",
            "kökenli", "birleşmesiyle", "kısaltması",
        )
    ):
        return None
    # Keep first 1-2 sentences up to 240 chars
    sentences = re.split(r"(?<=[.!?])\s+", txt)
    out = sentences[0]
    if len(out) < 90 and len(sentences) > 1 and len(out) + len(sentences[1]) <= 230:
        out = f"{out} {sentences[1]}"
    if len(out) > 240:
        out = out[:237].rsplit(" ", 1)[0].rstrip(",;:") + "."
    if not out.endswith("."):
        out += "."
    # Ensure it does not contradict the classified origin language
    if lang != "Türkçe" and tr_lower(lang[:4]) not in tr_lower(out):
        return None
    return out


def build_tr_explanation(
    kelime: str,
    lang: str,
    orijinal: str | None,
    via_ota: bool,
    via_fa_ar: bool,
    tr_etym_raw: str | None,
) -> str:
    """Return a natural, factually accurate Turkish etymology explanation."""
    cleaned_tr = clean_tr_etym_text(tr_etym_raw or "", lang)
    if cleaned_tr:
        return cleaned_tr

    clean_orig = orijinal if (orijinal and orijinal != "—" and tr_lower(orijinal) != kelime) else None
    if lang == "Türkçe":
        if clean_orig:
            return f"Eski Türkçe '{clean_orig}' biçiminden gelişerek günümüz Türkçesine ulaşmış öz Türkçe bir sözcüktür."
        if via_ota:
            return "Osmanlı Türkçesi ve Eski Türkçe köklerinden günümüze ulaşan Türkçe kökenli bir sözcüktür."
        return "Türkçe kök ve yapım ekleriyle oluşmuş Türkçe kökenli bir sözcüktür."

    if via_fa_ar:
        if clean_orig:
            return f"Arapça '{clean_orig}' sözcüğünden Farsça ve Osmanlı Türkçesi üzerinden Türkçeye geçmiştir."
        return "Arapça kökenli olup Farsça ve Osmanlı Türkçesi üzerinden Türkçeye geçmiştir."

    if via_ota:
        if clean_orig:
            return f"Osmanlı Türkçesi üzerinden {lang} '{clean_orig}' sözcüğünden Türkçeye geçmiştir."
        return f"Osmanlı Türkçesi döneminde {lang} kökeninden Türkçeye geçmiş bir sözcüktür."

    if clean_orig:
        return f"{lang} '{clean_orig}' sözcüğünden Türkçeye alıntılanmıştır."
    return f"{lang} kökenli olup Türkçeye alıntı olarak geçmiş bir sözcüktür."


# Precompile category keyword regexes using word boundaries so e.g. 'et' never matches 'devlet' or 'yazı' matches 'alınyazısı'
_CAT_REGEXES: list[tuple[str, re.Pattern[str]]] = [
    (
        cat_name,
        re.compile(
            r"(?<!\w)(?:" + "|".join(re.escape(kw.strip()) for kw in keywords) + r")(?:[a-zçğıöşü]*)(?!\w)"
        ),
    )
    for cat_name, keywords in CATEGORY_KEYWORDS
]


def classify_category(gloss: str, cats: set[str]) -> str:
    # Filter out generic morphological/etymology Wiktionary categories
    semantic_cats = [
        c
        for c in cats
        if not any(
            meta in c.lower()
            for meta in (
                "türkçe sözcükler",
                "türkçe adlar",
                "türkçe eylemler",
                "türkçe sıfatlar",
                "türkçe belirteçler",
                "heceli sözcükler",
                "kökenli türkçe",
                "nakledilen türkçe",
                "alınan türkçe",
                "çekimleme",
                "alfabe",
            )
        )
    ]
    hay = tr_lower(gloss + " " + " ".join(semantic_cats))
    for cat_name, pattern in _CAT_REGEXES:
        if pattern.search(hay):
            return cat_name
    return "Günlük Yaşam"


def clean_gloss(raw: str) -> str:
    g = re.sub(r"\s+", " ", raw).strip()
    # Remove leading punctuation/colons and leading short parenthetical domain tags like "(tıp) "
    g = re.sub(r"^[:;\-–—•\s]+", "", g).strip()
    g = re.sub(r"^\([^)]{2,24}\)\s*", "", g).strip()
    g = re.sub(r"^[:;\-–—•\s]+", "", g).strip()
    if g:
        g = tr_capitalize(g)
    if len(g) > 220:
        g = g[:217].rsplit(" ", 1)[0].rstrip(",;:") + "."
    if g and not g.endswith((".", "!", "?")):
        g += "."
    return g


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--en-jsonl", type=Path, required=True)
    parser.add_argument("--tr-jsonl", type=Path, required=True)
    parser.add_argument("--target-new", type=int, default=9000)
    args = parser.parse_args()

    # Load existing handcrafted words (batches 01..10)
    existing: set[str] = set()
    for path in sorted(BATCHES_DIR.glob("*.json")):
        if path.name == OUT_PATH.name:
            continue
        for item in json.loads(path.read_text(encoding="utf-8")):
            existing.add(tr_lower(item["kelime"].strip()))
    print(f"Mevcut el yapimi kelime sayisi: {len(existing)}")

    # 1. Read Turkish Wiktionary for glosses, examples, TR etymology, categories, relatives
    tr_gloss: dict[str, str] = {}
    tr_sense_count: Counter[str] = Counter()
    tr_etym: dict[str, str] = {}
    tr_cats: dict[str, set[str]] = {}
    tr_ex: dict[str, str] = {}
    tr_rels: dict[str, list[str]] = {}
    all_tr_vocab: set[str] = set()

    with gzip.open(args.tr_jsonl, "rt", encoding="utf-8") as f:
        for line in f:
            d = json.loads(line)
            if d.get("lang_code") != "tr":
                continue
            pos = d.get("pos", "")
            if pos not in ("noun", "adj", "verb", "adv", "intj", "conj", "postp", "pron", "num"):
                continue
            w = d.get("word", "").strip()
            if not w or w != tr_lower(w) or not VALID_WORD_RE.match(w):
                continue
            all_tr_vocab.add(w)
            if w in existing:
                continue

            senses = d.get("senses", [])
            tr_sense_count[w] += len(senses)
            if w not in tr_gloss:
                for s in senses:
                    tags = set(s.get("tags", []))
                    if tags & {"form-of", "alt-of", "obsolete", "archaic", "vulgar", "offensive", "slang", "derogatory"}:
                        continue
                    glosses = s.get("glosses") or []
                    if not glosses:
                        continue
                    g_raw = glosses[0].strip()
                    gl = tr_lower(g_raw)
                    if len(g_raw) < 8 or len(g_raw) > 260:
                        continue
                    if any(bad in gl for bad in BAD_GLOSS_TERMS):
                        continue
                    tr_gloss[w] = clean_gloss(g_raw)
                    for ex in s.get("examples", []):
                        t = re.sub(r"\s+", " ", (ex.get("text") or "").strip())
                        if 18 <= len(t) <= 170 and w[:4] in tr_lower(t):
                            tr_ex[w] = t
                            break
                    break

            et = d.get("etymology_texts") or ([d["etymology_text"]] if d.get("etymology_text") else [])
            if et and w not in tr_etym:
                tr_etym[w] = et[0].strip()
            if d.get("categories"):
                tr_cats.setdefault(w, set()).update(d["categories"])
            for rk in ("derived", "related"):
                for item in d.get(rk, []):
                    rw = tr_lower((item.get("word") or "").strip())
                    if rw and rw != w and 2 <= len(rw) <= 24 and VALID_WORD_RE.match(rw.replace(" ", "")):
                        tr_rels.setdefault(w, []).append(rw)

    print(f"TR Wiktionary temiz anlamli aday: {len(tr_gloss)}")

    # 2. Read English Wiktionary for structured etymology & relatives
    en_data: dict[str, dict] = {}
    en_rels: dict[str, list[str]] = {}
    with gzip.open(args.en_jsonl, "rt", encoding="utf-8") as f:
        for line in f:
            d = json.loads(line)
            pos = d.get("pos", "")
            if pos not in ("noun", "adj", "verb", "adv", "intj", "conj", "postp", "pron", "num"):
                continue
            w = d.get("word", "").strip()
            if w not in tr_gloss:
                continue
            if d.get("etymology_text") and w not in en_data:
                en_data[w] = d
            for rk in ("derived", "related"):
                for item in d.get(rk, []):
                    rw = tr_lower((item.get("word") or "").strip())
                    if rw and rw != w and 2 <= len(rw) <= 24 and VALID_WORD_RE.match(rw.replace(" ", "")):
                        en_rels.setdefault(w, []).append(rw)

    # Pre-index stem prefix map from all_tr_vocab to find real morphological relatives when Wiktionary lacks them
    stem_index: dict[str, list[str]] = {}
    for vw in sorted(all_tr_vocab):
        if len(vw) >= 5:
            stem_index.setdefault(vw[:4], []).append(vw)

    GOOD_REL_SUFFIXES = (
        "cı", "ci", "cu", "cü", "çı", "çi", "çu", "çü",
        "cılık", "cilik", "culuk", "cülük", "çılık", "çilik", "çuluk", "çülük",
        "lık", "lik", "luk", "lük",
        "lı", "li", "lu", "lü",
        "sız", "siz", "suz", "süz",
        "sal", "sel", "cık", "cik", "cuk", "cük",
        "lamak", "lemek", "laşmak", "leşmek", "lanmak", "lenmek",
    )

    def find_relatives(word: str) -> list[str]:
        rels: list[str] = []
        seen_r: set[str] = {word}
        for src in (tr_rels.get(word, []), en_rels.get(word, [])):
            for r in src:
                if r not in seen_r and " " not in r and not r.endswith(("ken", "ler", "lar")):
                    seen_r.add(r)
                    rels.append(r)
                    if len(rels) >= 4:
                        return rels
        if len(rels) < 2 and len(word) >= 4:
            bucket = stem_index.get(word[:4], [])
            for cand in bucket:
                if cand not in seen_r and cand.startswith(word):
                    suffix = cand[len(word):]
                    if suffix in GOOD_REL_SUFFIXES:
                        seen_r.add(cand)
                        rels.append(cand)
                        if len(rels) >= 3:
                            break
        return rels[:4]

    # 3. Build scored candidates
    candidates: list[tuple[float, dict]] = []
    lang_prelim = Counter()
    raw_items: list[tuple[float, str, dict]] = []

    # First pass: build stem->lang lookup from unambiguous entries so _SURFACE_ derivatives can inherit/verify cleanly
    prelim_lang: dict[str, str] = {}
    parsed_cache: dict[str, tuple[str | None, str | None, bool, bool, str | None, str | None]] = {}
    for w in tr_gloss:
        if w in en_data:
            el, eorig, via_ota, via_fa_ar = parse_en_etym(en_data[w]["etymology_text"])
        else:
            el, eorig, via_ota, via_fa_ar = None, None, False, False
        tl, torig = parse_tr_etym(tr_etym.get(w, ""), tr_cats.get(w, set()))
        parsed_cache[w] = (el, eorig, via_ota, via_fa_ar, tl, torig)
        if el and el != "_SURFACE_" and (not tl or tl == el):
            prelim_lang[w] = el
        elif not el and tl:
            prelim_lang[w] = tl

    for w, gloss in tr_gloss.items():
        el, eorig, via_ota, via_fa_ar, tl, torig = parsed_cache[w]

        # Resolve _SURFACE_ carefully: use TR Wiktionary if present, else only keep as Türkçe if it has a verified Turkish stem or is a native Turkish verb/formation
        if el == "_SURFACE_":
            if tl:
                el = None  # let TR Wiktionary classify it
            else:
                # Check if base stem is a known foreign word; if so, skip ambiguous hybrid derivative
                en_core = strip_etym_tree(en_data[w]["etymology_text"])
                base_m = re.search(r"(?:surface analysis,|Equivalent to|From)\s+([a-zçğıöşüâîû]+)", en_core, re.IGNORECASE)
                base_word = tr_lower(base_m.group(1)) if base_m else ""
                base_lang = prelim_lang.get(base_word)
                if base_lang == "Türkçe":
                    el = "Türkçe"
                elif base_lang and base_lang != "Türkçe":
                    continue  # skip foreign root + Turkish suffix hybrids
                elif re.search(r"(?:mak|mek)\b", en_core) and "ü" not in w:
                    el = "Türkçe"
                else:
                    continue

        if el and tl:
            if el != tl:
                continue  # skip ambiguous conflicts
            lang = el
            both_agree = True
        elif el:
            lang = el
            both_agree = False
        elif tl:
            lang = tl
            both_agree = False
        else:
            continue

        if lang not in ALLOWED_LANGS:
            continue

        orijinal = eorig or torig or (w if lang == "Türkçe" else "—")
        orijinal = re.sub(r"\s+", " ", orijinal).strip()
        if len(orijinal) > 80:
            orijinal = orijinal[:77] + "..."

        aciklama = build_tr_explanation(
            kelime=w,
            lang=lang,
            orijinal=orijinal,
            via_ota=via_ota,
            via_fa_ar=via_fa_ar,
            tr_etym_raw=tr_etym.get(w),
        )
        cats = tr_cats.get(w, set())
        kategori = classify_category(gloss, cats)
        akraba = find_relatives(w)
        ornek = tr_ex.get(w, "")

        # Compute quality score (higher = cleaner, more educational, more distinct)
        score = 0.0
        if both_agree:
            score += 45.0
        if w in tr_etym and clean_tr_etym_text(tr_etym[w], lang):
            score += 18.0
        if orijinal != "—":
            score += 15.0
        if ornek:
            score += 10.0
        if akraba:
            score += 8.0
        if kategori != "Günlük Yaşam":
            score += 6.0
        if lang in MINORITY_BONUS_LANGS:
            score += 30.0
        if tr_sense_count[w] >= 2:
            score += min(12.0, tr_sense_count[w] * 3.0)
        if 3 <= len(w) <= 10:
            score += 8.0
        elif len(w) > 14:
            score -= 10.0

        # Penalize trivial productive suffix derivatives if their base stem is in vocab
        for suf in TRIVIAL_SUFFIXES:
            if w.endswith(suf) and len(w) - len(suf) >= 3:
                stem = w[: -len(suf)]
                if stem in all_tr_vocab or stem in existing:
                    score -= 28.0
                    break

        # Difficulty heuristic: 1=Kolay, 2=Orta, 3=Zor
        if (
            lang in ("Türkçe", "Arapça", "Farsça", "Fransızca", "İngilizce")
            and len(w) <= 8
            and (tr_sense_count[w] >= 2 or len(akraba) >= 2 or bool(ornek))
        ):
            zorluk = 1
        elif lang in ("Türkçe", "Arapça", "Farsça", "Fransızca", "İngilizce", "İtalyanca", "Yunanca") and len(w) <= 12:
            zorluk = 2
        else:
            zorluk = 3

        kaynak = "Wiktionary (TR/EN)" if both_agree else ("Wiktionary (EN)" if el else "Wiktionary (TR)")

        entry = {
            "kelime": w,
            "koken_dil": lang,
            "giris_yili": None,
            "giris_donemi": None,
            "orijinal": orijinal,
            "anlam": gloss,
            "aciklama": aciklama,
            "ornek_cumle": ornek,
            "akraba_kelimeler": akraba,
            "zorluk": zorluk,
            "kategori": kategori,
            "kaynak": kaynak,
        }
        lang_prelim[lang] += 1
        raw_items.append((score, lang, entry))

    # Filter out ultra-rare languages with < MIN_LANG_TOTAL_NEW entries
    kept_langs = {l for l, cnt in lang_prelim.items() if cnt >= MIN_LANG_TOTAL_NEW}
    candidates = [(sc, entry) for sc, l, entry in raw_items if l in kept_langs]
    candidates.sort(key=lambda x: (-x[0], x[1]["kelime"]))

    if len(candidates) < args.target_new:
        print(
            f"HATA: Hedef {args.target_new} yeni kelime ama sadece {len(candidates)} aday bulundu.",
            file=sys.stderr,
        )
        return 1

    selected = [entry for _, entry in candidates[: args.target_new]]
    OUT_PATH.write_text(
        json.dumps(selected, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    print(f"Yazildi: {OUT_PATH} ({len(selected)} yeni kelime)")
    print("Dil dagilimi (yeni 9000):", Counter(e["koken_dil"] for e in selected).most_common())
    print("Kategori dagilimi (yeni 9000):", Counter(e["kategori"] for e in selected).most_common())
    print("Zorluk dagilimi (yeni 9000):", Counter(e["zorluk"] for e in selected).most_common())
    print("Akrabali kelime:", sum(1 for e in selected if e["akraba_kelimeler"]))
    print("Ornek cumleli:", sum(1 for e in selected if e["ornek_cumle"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
