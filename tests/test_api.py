"""Dataset integrity (1,000 words) and FastAPI integration tests."""

from __future__ import annotations

import datetime
import json
from pathlib import Path
import tempfile
import unittest

from fastapi.testclient import TestClient

from app.main import create_app
from app.models import tr_lower

SEED_PATH = Path(__file__).resolve().parent.parent / "data" / "words.json"


class TestDataset1000(unittest.TestCase):
    def test_dataset_has_1000_unique_enriched_words(self) -> None:
        words = json.loads(SEED_PATH.read_text(encoding="utf-8"))
        self.assertEqual(len(words), 1000)
        self.assertEqual([w["id"] for w in words], list(range(1, 1001)))

        seen: set[str] = set()
        for w in words:
            kelime = w["kelime"]
            self.assertEqual(kelime, tr_lower(kelime))
            self.assertNotIn(kelime, seen)
            seen.add(kelime)

            self.assertTrue(600 <= int(w["giris_yili"]) <= 2026)
            self.assertIn(w["zorluk"], (1, 2, 3))
            for field in (
                "koken_dil",
                "giris_donemi",
                "orijinal",
                "anlam",
                "aciklama",
                "ornek_cumle",
                "kategori",
                "kaynak",
            ):
                self.assertIsInstance(w[field], str)
                self.assertTrue(w[field].strip(), f"Empty {field} for {kelime}")

            akraba = w["akraba_kelimeler"]
            self.assertIsInstance(akraba, list)
            self.assertGreaterEqual(len(akraba), 1)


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
        self.assertEqual(data["word_count"], 1000)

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
        self.assertIn("app.js?v=7", home.text)

        manifest = self.client.get("/manifest.webmanifest")
        self.assertEqual(manifest.status_code, 200)
        m_json = manifest.json()
        self.assertEqual(m_json["short_name"], "Köken")
        self.assertEqual(m_json["background_color"], "#f6f1e7")

        sw = self.client.get("/sw.js")
        self.assertEqual(sw.status_code, 200)
        self.assertIn("koken-pwa-v7", sw.text)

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

    def test_words_filter_turkish_lookup_export_and_admin_create(self) -> None:
        # Word list, lookup, and export require X-API-Key when ADMIN_API_KEY is configured
        self.assertEqual(self.client.get("/api/v1/words").status_code, 401)
        self.assertEqual(self.client.get("/api/v1/words/1").status_code, 401)
        self.assertEqual(self.client.get("/api/v1/export").status_code, 401)

        admin_hdr = {"X-API-Key": "test-secret"}
        res = self.client.get("/api/v1/words", params={"lang": "İtalyanca", "limit": 50}, headers=admin_hdr)
        self.assertEqual(res.status_code, 200)
        payload = res.json()
        self.assertGreaterEqual(payload["total"], 40)
        self.assertTrue(all(item["koken_dil"] == "İtalyanca" for item in payload["items"]))
        self.assertTrue(all(item["ornek_cumle"] and item["akraba_kelimeler"] for item in payload["items"]))

        res = self.client.get("/api/v1/words/İNTERNET", headers=admin_hdr)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["kelime"], "internet")

        langs = self.client.get("/api/v1/languages").json()
        self.assertEqual(sum(x["adet"] for x in langs), 1000)

        cats = self.client.get("/api/v1/categories").json()
        self.assertEqual(sum(x["adet"] for x in cats), 1000)

        exported = self.client.get("/api/v1/export", headers=admin_hdr).json()
        self.assertEqual(exported["count"], 1000)

        new_word = {
            "kelime": "deneme_sozcugu",
            "koken_dil": "Türkçe",
            "giris_yili": 1950,
            "giris_donemi": "20. yüzyıl (Cumhuriyet Dönemi)",
            "orijinal": "dene-me",
            "anlam": "Test amacıyla eklenen örnek sözcük.",
            "aciklama": "Test açıklaması.",
            "ornek_cumle": "Bu cümle test amacıyla yazıldı.",
            "akraba_kelimeler": ["deney", "denemek"],
            "zorluk": 1,
            "kategori": "Bilim & Teknoloji",
        }
        unauth = self.client.post("/api/v1/words", json=new_word)
        self.assertEqual(unauth.status_code, 401)

        created = self.client.post(
            "/api/v1/words",
            json=new_word,
            headers={"X-API-Key": "test-secret"},
        )
        self.assertEqual(created.status_code, 201)
        self.assertEqual(created.json()["id"], 1001)

        # PATCH partial update (requires API key)
        unauth_patch = self.client.patch("/api/v1/words/1001", json={"giris_yili": 1955})
        self.assertEqual(unauth_patch.status_code, 401)

        patched = self.client.patch(
            "/api/v1/words/deneme_sozcugu",
            json={"giris_yili": 1955, "anlam": "Güncellenmiş örnek tanım."},
            headers={"X-API-Key": "test-secret"},
        )
        self.assertEqual(patched.status_code, 200)
        self.assertEqual(patched.json()["giris_yili"], 1955)
        self.assertEqual(patched.json()["anlam"], "Güncellenmiş örnek tanım.")

        # Rename conflict returns 409
        conflict = self.client.patch(
            "/api/v1/words/1001",
            json={"kelime": "güneş"},
            headers={"X-API-Key": "test-secret"},
        )
        self.assertEqual(conflict.status_code, 409)

        # PUT full replacement
        full_update = dict(new_word)
        full_update["kelime"] = "deneme_v2"
        full_update["zorluk"] = 2
        put_res = self.client.put(
            "/api/v1/words/1001",
            json=full_update,
            headers={"X-API-Key": "test-secret"},
        )
        self.assertEqual(put_res.status_code, 200)
        self.assertEqual(put_res.json()["kelime"], "deneme_v2")
        self.assertEqual(put_res.json()["zorluk"], 2)

        # DELETE removes word
        del_res = self.client.delete(
            "/api/v1/words/deneme_v2",
            headers={"X-API-Key": "test-secret"},
        )
        self.assertEqual(del_res.status_code, 200)
        self.assertTrue(del_res.json()["deleted"])
        self.assertEqual(self.client.get("/api/v1/words/1001", headers=admin_hdr).status_code, 404)

    def test_all_five_quiz_modes_exclude_and_hide_answers(self) -> None:
        for mode in ("origin", "year", "odd_one_out", "older", "mixed"):
            res = self.client.get(
                "/api/v1/quiz/random",
                params={"count": 4, "mode": mode, "seed": 11},
            )
            self.assertEqual(res.status_code, 200)
            q_list = res.json()["questions"]
            self.assertEqual(len(q_list), 4)
            for q in q_list:
                self.assertEqual(len(q["options"]), 4)
                self.assertEqual(len(set(q["options"])), 4)
                self.assertIn(q["correct_option"], q["options"])
                if q["mode"] in ("odd_one_out", "older"):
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

        # hide_answers=true hides correct_option
        hidden = self.client.get(
            "/api/v1/quiz/random",
            params={"count": 3, "mode": "origin", "hide_answers": "true", "exclude_ids": "1,2,3"},
        ).json()
        for q in hidden["questions"]:
            self.assertIsNone(q["correct_option"])
            self.assertNotIn(q["word_id"], (1, 2, 3))

        # Daily deterministic quiz
        d1 = self.client.get("/api/v1/quiz/daily", params={"date": "2026-12-18", "count": 5}).json()
        d2 = self.client.get("/api/v1/quiz/daily", params={"date": "2026-12-18", "count": 5}).json()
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

        # Retroactive player name update syncs existing leaderboard scores
        rename = self.client.patch(
            "/api/v1/players/dev-ali/name",
            json={"player_name": "Ali Kâşif"},
        )
        self.assertEqual(rename.status_code, 200)
        self.assertEqual(rename.json()["updated_scores"], 2)
        lb_after = self.client.get("/api/v1/leaderboard", params={"mode": "daily", "period": "daily"}).json()
        self.assertEqual(lb_after["items"][1]["player_name"], "Ali Kâşif")


if __name__ == "__main__":
    unittest.main()
