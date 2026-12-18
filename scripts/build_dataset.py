"""Validate batch JSON files and build the 1,000-word master data/words.json."""

from __future__ import annotations

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
BATCHES_DIR = ROOT / "data" / "batches"
OUTPUT_PATH = ROOT / "data" / "words.json"

REQUIRED_STR_FIELDS = (
    "kelime",
    "koken_dil",
    "giris_donemi",
    "orijinal",
    "anlam",
    "aciklama",
    "ornek_cumle",
    "kategori",
    "kaynak",
)


def tr_lower(text: str) -> str:
    return text.replace("İ", "i").replace("I", "ı").lower()


def main() -> int:
    batch_files = sorted(BATCHES_DIR.glob("*.json"))
    if not batch_files:
        print("Hata: data/batches/ altinda hic JSON dosyasi bulunamadi.", file=sys.stderr)
        return 1

    all_words: list[dict] = []
    seen: dict[str, str] = {}
    duplicates: list[tuple[str, str, str]] = []

    for path in batch_files:
        entries = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(entries, list):
            raise ValueError(f"{path.name}: liste bekleniyordu.")
        print(f"Okundu: {path.name} -> {len(entries)} kayit")
        for idx, raw in enumerate(entries):
            for field in REQUIRED_STR_FIELDS:
                val = raw.get(field)
                if not isinstance(val, str) or not val.strip():
                    raise ValueError(f"{path.name}[{idx}]: '{field}' bos/gecersiz.")
            kelime_norm = tr_lower(raw["kelime"].strip())
            if kelime_norm in seen:
                duplicates.append((kelime_norm, seen[kelime_norm], path.name))
                continue

            year = int(raw["giris_yili"])
            if not (600 <= year <= 2026):
                raise ValueError(f"{path.name}[{idx}] ({kelime_norm}): giris_yili={year} aralik disi.")

            zorluk = int(raw["zorluk"])
            if zorluk not in (1, 2, 3):
                raise ValueError(f"{path.name}[{idx}] ({kelime_norm}): zorluk={zorluk} gecersiz.")

            akraba = raw.get("akraba_kelimeler")
            if (
                not isinstance(akraba, list)
                or len(akraba) < 1
                or not all(isinstance(x, str) and x.strip() for x in akraba)
            ):
                raise ValueError(f"{path.name}[{idx}] ({kelime_norm}): akraba_kelimeler gecersiz.")

            seen[kelime_norm] = path.name
            all_words.append(
                {
                    "id": len(all_words) + 1,
                    "kelime": kelime_norm,
                    "koken_dil": raw["koken_dil"].strip(),
                    "giris_yili": year,
                    "giris_donemi": raw["giris_donemi"].strip(),
                    "orijinal": raw["orijinal"].strip(),
                    "anlam": raw["anlam"].strip(),
                    "aciklama": raw["aciklama"].strip(),
                    "ornek_cumle": raw["ornek_cumle"].strip(),
                    "akraba_kelimeler": [x.strip() for x in akraba[:4]],
                    "zorluk": zorluk,
                    "kategori": raw["kategori"].strip(),
                    "kaynak": raw["kaynak"].strip(),
                }
            )

    if duplicates:
        print(f"UYARI: {len(duplicates)} tekrar eden kelime atlandi: {duplicates[:15]}")

    print(f"Toplam benzersiz kelime: {len(all_words)}")
    if len(all_words) != 1000:
        print(
            f"HATA: Tam 1000 benzersiz kelime gerekli, su an {len(all_words)} adet var.",
            file=sys.stderr,
        )
        return 1

    OUTPUT_PATH.write_text(
        json.dumps(all_words, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"Basariyla olusturuldu: {OUTPUT_PATH} (1000 kelime)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
