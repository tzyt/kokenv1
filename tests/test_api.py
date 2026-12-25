"""Dataset integrity (10,000 words) and FastAPI integration tests."""

from __future__ import annotations

import datetime
import json
from pathlib import Path
import sqlite3
import tempfile
import time
import unittest

from fastapi.testclient import TestClient

from app.main import create_app
from app.models import tr_lower

SEED_PATH = Path(__file__).resolve().parent.parent / "data" / "words.json"


class TestDataset10000(unittest.TestCase):
    def test_dataset_has_10000_unique_enriched_words(self) -> None:
        words = json.loads(SEED_PATH.read_text(encoding="utf-8"))
        self.assertEqual(len(words), 10000)
        self.assertEqual([w["id"] for w in words], list(range(1, 10001)))

        seen: set[str] = set()
        dated_count = 0
        for w in words:
            kelime = w["kelime"]
            self.assertEqual(kelime, tr_lower(kelime))
            self.assertNotIn(kelime, seen)
            seen.add(kelime)

            if w["giris_yili"] is not None:
                self.assertTrue(600 <= int(w["giris_yili"]) <= 2026)
                self.assertIsInstance(w["giris_donemi"], str)
                self.assertTrue(w["giris_donemi"].strip())
                dated_count += 1
            else:
                self.assertIsNone(w["giris_donemi"])

            self.assertIn(w["zorluk"], (1, 2, 3))
            for field in (
                "koken_dil",
                "orijinal",
                "anlam",
                "aciklama",
                "kategori",
                "kaynak",
            ):
                self.assertIsInstance(w[field], str)
                self.assertTrue(w[field].strip(), f"Empty {field} for {kelime}")

            self.assertIsInstance(w["ornek_cumle"], str)
            akraba = w["akraba_kelimeler"]
            self.assertIsInstance(akraba, list)

        self.assertGreaterEqual(dated_count, 1000)


class TestFastAPIEndpoints(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        db_path = Path(self._tmpdir.name) / "test.db"
        self.app = create_app(
            database_url=f"sqlite:///{db_path}",
            seed_file=SEED_PATH,
            admin_api_key="test-secret",
        )
        self._ctx = TestClient(self.app)
        self.client = self._ctx.__enter__()

    def tearDown(self) -> None:
        self._ctx.__exit__(None, None, None)
        self._tmpdir.cleanup()

    def test_health_docs_and_aged_paper_playground(self) -> None:
        res = self.client.get("/health")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["status"], "ok")
        self.assertEqual(data["word_count"], 10000)

        docs = self.client.get("/docs")
        self.assertEqual(docs.status_code, 200)
        self.assertIn("SwaggerUIBundle", docs.text)

        redoc = self.client.get("/redoc")
        self.assertEqual(redoc.status_code, 200)

        home = self.client.get("/")
        self.assertEqual(home.status_code, 200)
        self.assertIn("manifest.webmanifest", home.text)
        self.assertIn("Lora", home.text)
        self.assertIn("Source+Sans+3", home.text)
        self.assertNotIn("hintBtn", home.text)
        self.assertNotIn("50:50", home.text)
        self.assertNotIn("viewDict", home.text)
        self.assertNotIn("/playground", home.text)
        self.assertNotIn("etymQuote", home.text)
        self.assertIn("question-hero", home.text)
        self.assertIn("resumeCard", home.text)
        self.assertIn("nameModal", home.text)
        self.assertIn("summaryNamePrompt", home.text)
        self.assertIn("app.js?v=8", home.text)

        manifest = self.client.get("/manifest.webmanifest")
        self.assertEqual(manifest.status_code, 200)
        m_json = manifest.json()
        self.assertEqual(m_json["short_name"], "Köken")
        self.assertEqual(m_json["background_color"], "#f6f1e7")

        sw = self.client.get("/sw.js")
        self.assertEqual(sw.status_code, 200)
        self.assertIn("koken-pwa-v8", sw.text)

        css = self.client.get("/static/css/app.css")
        self.assertEqual(css.status_code, 200)
        self.assertIn("#f6f1e7", css.text)

        for js_path in ("/static/js/app.js", "/static/js/offline.js", "/static/js/audio.js"):
            js_res = self.client.get(js_path)
            self.assertEqual(js_res.status_code, 200)
        self.assertIn("KokenAudio", self.client.get("/static/js/audio.js").text)

        for icon_path in ("/static/icons/icon-192.png", "/static/icons/icon-512.png"):
            ico = self.client.get(icon_path)
            self.assertEqual(ico.status_code, 200)
            self.assertTrue(ico.content.startswith(b"\x89PNG\r\n\x1a\n"))

        pg = self.client.get("/playground")
        self.assertEqual(pg.status_code, 200)
        self.assertIn("#f6f1e7", pg.text)
        self.assertIn("10.000", pg.text)

    def test_words_filter_turkish_lookup_export_and_admin_create(self) -> None:
        self.assertEqual(self.client.get("/api/v1/words").status_code, 401)
        self.assertEqual(self.client.get("/api/v1/words/1").status_code, 401)
        self.assertEqual(self.client.get("/api/v1/export").status_code, 401)

        admin_hdr = {"X-API-Key": "test-secret"}
        res = self.client.get("/api/v1/words", params={"lang": "İtalyanca", "limit": 50}, headers=admin_hdr)
        self.assertEqual(res.status_code, 200)
        payload = res.json()
        self.assertGreaterEqual(payload["total"], 200)
        self.assertTrue(all(item["koken_dil"] == "İtalyanca" for item in payload["items"]))

        res = self.client.get("/api/v1/words/İNTERNET", headers=admin_hdr)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["kelime"], "internet")

        langs = self.client.get("/api/v1/languages").json()
        self.assertEqual(sum(x["adet"] for x in langs), 10000)

        cats = self.client.get("/api/v1/categories").json()
        self.assertEqual(sum(x["adet"] for x in cats), 10000)

        exported = self.client.get("/api/v1/export", headers=admin_hdr).json()
        self.assertEqual(exported["count"], 10000)

        new_word = {
            "kelime": "deneme_sozcugu",
            "koken_dil": "Türkçe",
            "giris_yili": None,
            "giris_donemi": None,
            "orijinal": "dene-me",
            "anlam": "Test amacıyla eklenen örnek sözcük.",
            "aciklama": "Test açıklaması.",
            "ornek_cumle": "",
            "akraba_kelimeler": [],
            "zorluk": 1,
            "kategori": "Bilim & Teknoloji",
        }
        unauth = self.client.post("/api/v1/words", json=new_word)
        self.assertEqual(unauth.status_code, 401)

        created = self.client.post(
            "/api/v1/words",
            json=new_word,
            headers=admin_hdr,
        )
        self.assertEqual(created.status_code, 201)
        new_id = created.json()["id"]
        self.assertEqual(new_id, 10001)
        self.assertIsNone(created.json()["giris_yili"])

        # Year check on a null-year word returns 400 cleanly
        bad_chk = self.client.post(
            "/api/v1/quiz/check",
            json={"word_id": new_id, "mode": "year", "answer": "20. yüzyıl"},
        )
        self.assertEqual(bad_chk.status_code, 400)

        # Cache invalidated on create -> export reflects 10001
        self.assertEqual(self.client.get("/api/v1/export", headers=admin_hdr).json()["count"], 10001)

        # PATCH partial update
        unauth_patch = self.client.patch(f"/api/v1/words/{new_id}", json={"giris_yili": 1955})
        self.assertEqual(unauth_patch.status_code, 401)

        patched = self.client.patch(
            "/api/v1/words/deneme_sozcugu",
            json={"giris_yili": 1955, "giris_donemi": "20. yüzyıl", "anlam": "Güncellenmiş örnek tanım."},
            headers=admin_hdr,
        )
        self.assertEqual(patched.status_code, 200)
        self.assertEqual(patched.json()["giris_yili"], 1955)
        self.assertEqual(patched.json()["anlam"], "Güncellenmiş örnek tanım.")

        # Rename conflict returns 409
        conflict = self.client.patch(
            f"/api/v1/words/{new_id}",
            json={"kelime": "güneş"},
            headers=admin_hdr,
        )
        self.assertEqual(conflict.status_code, 409)

        # PUT full replacement
        full_update = dict(new_word)
        full_update["kelime"] = "deneme_v2"
        full_update["zorluk"] = 2
        put_res = self.client.put(
            f"/api/v1/words/{new_id}",
            json=full_update,
            headers=admin_hdr,
        )
        self.assertEqual(put_res.status_code, 200)
        self.assertEqual(put_res.json()["kelime"], "deneme_v2")
        self.assertEqual(put_res.json()["zorluk"], 2)

        # DELETE removes word and invalidates cache
        del_res = self.client.delete(
            "/api/v1/words/deneme_v2",
            headers=admin_hdr,
        )
        self.assertEqual(del_res.status_code, 200)
        self.assertTrue(del_res.json()["deleted"])
        self.assertEqual(self.client.get(f"/api/v1/words/{new_id}", headers=admin_hdr).status_code, 404)
        self.assertEqual(self.client.get("/api/v1/export", headers=admin_hdr).json()["count"], 10000)

    def test_all_five_quiz_modes_dated_rules_and_cache_speed(self) -> None:
        for mode in ("origin", "year", "odd_one_out", "older", "mixed"):
            res = self.client.get(
                "/api/v1/quiz/random",
                params={"count": 10, "mode": mode, "seed": 11},
            )
            self.assertEqual(res.status_code, 200)
            q_list = res.json()["questions"]
            self.assertEqual(len(q_list), 10)
            for q in q_list:
                self.assertEqual(len(q["options"]), 4)
                self.assertEqual(len(set(q["options"])), 4)
                self.assertIn(q["correct_option"], q["options"])
                if q["mode"] in ("year", "older"):
                    self.assertIsNotNone(q["giris_yili"], f"{q['mode']} question must have verified giris_yili")
                if q["mode"] == "older":
                    self.assertEqual(len(q["related_words"]), 4)
                    self.assertTrue(all(r["giris_yili"] is not None for r in q["related_words"]))
                elif q["mode"] == "odd_one_out":
                    self.assertEqual(len(q["related_words"]), 4)

                chk = self.client.post(
                    "/api/v1/quiz/check",
                    json={
                        "word_id": q["word_id"],
                        "mode": q["mode"],
                        "answer": q["correct_option"],
                    },
                )
                self.assertEqual(chk.status_code, 200)
                self.assertTrue(chk.json()["correct"])

        # Origin mode draws from the expanded 10,000-word pool (word_id > 1000)
        origin_sample = self.client.get(
            "/api/v1/quiz/random",
            params={"count": 30, "mode": "origin", "seed": 42},
        ).json()["questions"]
        self.assertTrue(any(q["word_id"] > 1000 for q in origin_sample))

        # Cached quiz generation stays fast even with 10,000 words
        t0 = time.perf_counter()
        for i in range(10):
            r = self.client.get("/api/v1/quiz/random", params={"count": 10, "mode": "mixed", "seed": i})
            self.assertEqual(r.status_code, 200)
        elapsed_ms = (time.perf_counter() - t0) * 1000
        self.assertLess(elapsed_ms, 1500.0, f"10 mixed quiz requests took {elapsed_ms:.1f}ms")

        # hide_answers=true hides correct_option
        hidden = self.client.get(
            "/api/v1/quiz/random",
            params={"count": 3, "mode": "origin", "hide_answers": "true", "exclude_ids": "1,2,3"},
        ).json()
        for q in hidden["questions"]:
            self.assertIsNone(q["correct_option"])
            self.assertNotIn(q["word_id"], (1, 2, 3))

        # Daily deterministic quiz
        d1 = self.client.get("/api/v1/quiz/daily", params={"date": "2026-12-25", "count": 10}).json()
        d2 = self.client.get("/api/v1/quiz/daily", params={"date": "2026-12-25", "count": 10}).json()
        self.assertEqual(d1, d2)

    def test_scores_leaderboard_and_player_streaks(self) -> None:
        today = datetime.date.today()
        yesterday = (today - datetime.timedelta(days=1)).isoformat()
        today_str = today.isoformat()

        r1 = self.client.post(
            "/api/v1/scores",
            json={
                "device_id": "dev-ali",
                "player_name": "Ali",
                "mode": "daily",
                "score": 800,
                "correct_count": 8,
                "total_count": 10,
                "duration_ms": 42000,
                "quiz_date": yesterday,
            },
        )
        self.assertEqual(r1.status_code, 201)

        r2 = self.client.post(
            "/api/v1/scores",
            json={
                "device_id": "dev-ali",
                "player_name": "Ali",
                "mode": "daily",
                "score": 950,
                "correct_count": 9,
                "total_count": 10,
                "duration_ms": 38000,
                "quiz_date": today_str,
            },
        )
        self.assertEqual(r2.status_code, 201)
        self.assertEqual(r2.json()["current_streak"], 2)

        r3 = self.client.post(
            "/api/v1/scores",
            json={
                "device_id": "dev-ayse",
                "player_name": "Ayşe",
                "mode": "daily",
                "score": 1000,
                "correct_count": 10,
                "total_count": 10,
                "duration_ms": 30000,
                "quiz_date": today_str,
            },
        )
        self.assertEqual(r3.status_code, 201)
        self.assertEqual(r3.json()["rank"], 1)

        lb = self.client.get("/api/v1/leaderboard", params={"mode": "daily", "period": "daily"}).json()
        self.assertEqual(len(lb["items"]), 2)
        self.assertEqual(lb["items"][0]["player_name"], "Ayşe")
        self.assertEqual(lb["items"][1]["player_name"], "Ali")

        stats = self.client.get("/api/v1/players/dev-ali/stats").json()
        self.assertEqual(stats["games_played"], 2)
        self.assertEqual(stats["best_score"], 950)
        self.assertEqual(stats["current_streak"], 2)
        self.assertEqual(stats["best_streak"], 2)
        self.assertEqual(stats["accuracy_pct"], 85.0)

        rename = self.client.patch(
            "/api/v1/players/dev-ali/name",
            json={"player_name": "Ali Kâşif"},
        )
        self.assertEqual(rename.status_code, 200)
        self.assertEqual(rename.json()["updated_scores"], 2)
        lb_after = self.client.get("/api/v1/leaderboard", params={"mode": "daily", "period": "daily"}).json()
        self.assertEqual(lb_after["items"][1]["player_name"], "Ali Kâşif")


class TestLegacyMigration(unittest.TestCase):
    def test_sqlite_legacy_notnull_table_migrates_and_seeds_10000(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "legacy.db"
            con = sqlite3.connect(db_path)
            con.execute(
                """
                CREATE TABLE words (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    kelime VARCHAR(120) NOT NULL,
                    kelime_lower VARCHAR(120) NOT NULL UNIQUE,
                    koken_dil VARCHAR(64) NOT NULL,
                    giris_yili INTEGER NOT NULL,
                    giris_donemi VARCHAR(160) NOT NULL,
                    orijinal VARCHAR(200) NOT NULL,
                    anlam TEXT NOT NULL,
                    aciklama TEXT NOT NULL,
                    ornek_cumle TEXT NOT NULL,
                    akraba_kelimeler JSON NOT NULL,
                    zorluk INTEGER NOT NULL,
                    kategori VARCHAR(100) NOT NULL,
                    kaynak VARCHAR(120) NOT NULL
                )
                """
            )
            con.execute(
                """
                INSERT INTO words (kelime, kelime_lower, koken_dil, giris_yili, giris_donemi,
                    orijinal, anlam, aciklama, ornek_cumle, akraba_kelimeler, zorluk, kategori, kaynak)
                VALUES ('güneş', 'güneş', 'Türkçe', 735, '8. yüzyıl (Orhun Yazıtları)',
                    'kün', 'Gök cismi.', 'Eski Türkçe.', 'Güneş doğdu.', '["gün"]', 1, 'Doğa', 'TDK')
                """
            )
            con.commit()
            con.close()

            app = create_app(database_url=f"sqlite:///{db_path}", seed_file=SEED_PATH)
            with TestClient(app) as client:
                res = client.get("/health")
                self.assertEqual(res.status_code, 200)
                self.assertEqual(res.json()["word_count"], 10000)


if __name__ == "__main__":
    unittest.main()
