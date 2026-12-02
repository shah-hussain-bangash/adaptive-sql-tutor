from concurrent.futures import ThreadPoolExecutor
import csv
from http.client import HTTPException
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

import app as tutor
from evaluation import grade
from hint_model import choose_hint
from pilot_invites import digest

INNER = "SELECT c.name,o.item FROM customers c JOIN orders o ON c.id=o.customer_id AND o.status='paid'"
WHERE = "SELECT c.name,o.item FROM customers c LEFT JOIN orders o ON c.id=o.customer_id WHERE o.status='paid'"
CORRECT = "SELECT c.name,o.item FROM customers c LEFT JOIN orders o ON c.id=o.customer_id AND o.status='paid'"
PRE = "SELECT m.name,l.title FROM members m LEFT JOIN loans l ON m.id=l.member_id AND l.status='open'"
POST = "SELECT p.name,s.label FROM products p LEFT JOIN shipments s ON p.id=s.product_id AND s.status='verified'"


class TutorTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        config = patch.object(tutor, "DATABASE", self.folder / "pilot.sqlite3")
        config.start()
        self.addCleanup(config.stop)
        self.client = TestClient(tutor.app)
        self.addCleanup(self.client.close)

    def start(self, mode):
        result = self.client.post(f"/api/sessions/{mode}")
        self.assertEqual(result.status_code, 201)
        return result.json()["id"]

    def attempt(self, sid, stage, query):
        result = self.client.post(f"/api/session/{sid}/attempt", json={"stage": stage, "query": query})
        self.assertEqual(result.status_code, 200)
        return result.json()

    def test_adaptive_distinct_hints_and_escalation(self):
        sid = self.start("demo")
        a = self.attempt(sid, "practice", INNER)["feedback"]["hint"]
        b = self.attempt(sid, "practice", WHERE)["feedback"]["hint"]
        c = self.attempt(sid, "practice", WHERE)["feedback"]["hint"]
        self.assertIn("Which join", a)
        self.assertIn("WHERE", b)
        self.assertIn("ON clause", c)
        self.assertTrue(self.attempt(sid, "practice", CORRECT)["feedback"]["correct"])

    def test_fixed_arm_unaided_assessments_and_export(self):
        self.start("demo")
        for arm in ("fixed", "adaptive"):
            with patch.object(tutor, "choice", return_value=arm):
                sid = self.start("pilot")
            first = self.attempt(sid, "pre", PRE)
            self.assertNotIn("feedback", first)
            self.assertNotIn("arm", first["session"])
            hints = [self.attempt(sid, "practice", query)["feedback"]["hint"] for query in (INNER, WHERE)]
            self.assertEqual(hints[0] == hints[1], arm == "fixed")
            self.assertEqual(self.client.post(f"/api/session/{sid}/advance").json()["stage"], "post")
            last = self.attempt(sid, "post", POST)
            self.assertNotIn("feedback", last)
            self.assertEqual(last["session"]["stage"], "done")
            repeat = self.client.post(f"/api/session/{sid}/attempt", json={"stage": "post", "query": POST})
            self.assertEqual(repeat.status_code, 409)
        output = self.folder / "results.csv"
        tutor.export_pilot(output)
        with output.open() as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual([row["arm"] for row in rows], ["fixed", "adaptive"])
        self.assertTrue(all(row["pre_correct"] == row["post_correct"] == "1" for row in rows))

    def test_equivalent_queries_and_duplicate_rows(self):
        alternative = ("WITH paid AS (SELECT * FROM orders WHERE status='paid') "
                       "SELECT c.name,p.item FROM customers c LEFT JOIN paid p ON p.customer_id=c.id "
                       "ORDER BY c.name DESC")
        self.assertTrue(grade("practice", alternative)["correct"])
        self.assertFalse(grade("practice", CORRECT.replace("SELECT", "SELECT DISTINCT"))["correct"])

    def test_read_only_and_bounded_results(self):
        for query in ("DELETE FROM customers", "SELECT name FROM sqlite_master",
                      "SELECT 1; SELECT 2", "SELECT randomblob(25)", "SELECT 1e999",
                      "WITH RECURSIVE n(i) AS (VALUES(0) UNION ALL SELECT i+1 FROM n) SELECT max(i) FROM n"):
            with self.subTest(query=query):
                self.assertEqual(grade("practice", query)["diagnosis"], "invalid")

    def test_lesson_and_frontend_assets_are_served(self):
        for endpoint in ("/", "/static/style.css", "/static/tutor.js"):
            self.assertEqual(self.client.get(endpoint).status_code, 200)
        data = self.client.get("/api/session/" + self.start("demo")).json()
        self.assertEqual([table["name"] for table in data["lesson"]["tables"]], ["customers", "orders"])

    def test_second_scenario_persists_and_uses_its_own_hints(self):
        catalog = self.client.get("/api/practice-scenarios").json()
        self.assertEqual([entry["id"] for entry in catalog], ["customers", "inventory"])
        response = self.client.post("/api/sessions/demo?scenario=inventory")
        self.assertEqual(response.status_code, 201)
        sid = response.json()["id"]
        data = self.client.get(f"/api/session/{sid}").json()
        self.assertEqual([table["name"] for table in data["lesson"]["tables"]], ["catalog", "stock"])
        base = "SELECT c.name,s.warehouse FROM catalog c LEFT JOIN stock s ON c.id=s.product_id"
        bad = self.attempt(sid, "practice", base + " WHERE s.status='available'")
        self.assertIn("stock.status", bad["feedback"]["hint"])
        good = self.attempt(sid, "practice", base + " AND s.status='available'")
        self.assertTrue(good["feedback"]["correct"])
        self.assertIn(["Pencil", None], good["feedback"]["rows"])
        self.assertEqual(self.client.post("/api/sessions/demo?scenario=missing").status_code, 404)
        self.assertEqual(self.client.post("/api/sessions/pilot?scenario=inventory").status_code, 422)

    def test_existing_session_database_keeps_default_scenario(self):
        sid = self.start("demo")
        with sqlite3.connect(tutor.DATABASE) as database:
            database.execute("ALTER TABLE sessions DROP COLUMN scenario")
        response = self.client.get(f"/api/session/{sid}")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["lesson"]["title"], "Customers and paid orders")
        self.assertTrue(self.attempt(sid, "practice", CORRECT)["feedback"]["correct"])

    def test_readiness_reports_database_failure(self):
        self.assertEqual(self.client.get("/healthz").json(), {"status": "ok"})
        self.assertEqual(self.client.get("/readyz").json(), {"status": "ready"})
        with patch.object(tutor, "DATABASE", self.folder / "missing" / "tutor.sqlite3"):
            response = self.client.get("/readyz")
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json(), {"detail": "Session database unavailable."})

    def test_model_demo_keeps_pilot_and_grading_deterministic(self):
        query = INNER + " -- learner content"
        with patch.dict("os.environ", {"TUTOR_OLLAMA_MODEL": "test-model"}):
            with patch("hint_model.request_choice", return_value=1) as model:
                sid = self.start("demo")
                with self.assertLogs(tutor.LOGGER, level="INFO") as captured:
                    result = self.attempt(sid, "practice", query)
                self.assertEqual(result["feedback"]["hint"], tutor.CONTENT["alternate_hints"]["inner_join"][0])
                self.assertNotIn("learner content", str(model.call_args))
                self.assertNotIn(sid, captured.output[0])
                self.assertNotIn("learner content", captured.output[0])
                self.assertIn("hint_path=model", captured.output[0])
                self.assertTrue(self.attempt(sid, "practice", CORRECT)["feedback"]["correct"])
                with patch.object(tutor, "choice", return_value="adaptive"):
                    sid = self.start("pilot")
                self.assertNotIn("feedback", self.attempt(sid, "pre", PRE))
                result = self.attempt(sid, "practice", INNER)
                self.assertEqual(result["feedback"]["hint"], tutor.HINTS["inner_join"][0])
                model.assert_called_once()

    def test_invite_can_be_redeemed_only_once_even_concurrently(self):
        code = "A" * 24
        allowlist = self.folder / "invite-digests.txt"
        allowlist.write_text(digest(code) + "\n", encoding="ascii")
        with patch.dict("os.environ", {"TUTOR_PILOT_INVITE_FILE": str(allowlist)}):
            self.assertEqual(self.client.get("/api/pilot-enrollment").json(), {"invite_required": True})
            self.assertEqual(self.client.post("/api/sessions/pilot").status_code, 403)
            self.assertEqual(self.client.post("/api/sessions/pilot", headers={"X-Pilot-Invite": "B" * 24}).status_code, 403)
            with ThreadPoolExecutor(max_workers=2) as workers:
                outcomes = list(workers.map(
                    lambda _: self.client.post("/api/sessions/pilot", headers={"X-Pilot-Invite": code}), range(2)
                ))
            self.assertEqual(sorted(response.status_code for response in outcomes), [201, 403])
            created = next(response.json() for response in outcomes if response.status_code == 201)
            self.assertEqual(created["stage"], "pre")
            self.assertEqual(self.client.get("/api/session/" + created["id"]).status_code, 200)
            self.assertEqual(self.client.post("/api/sessions/demo").status_code, 201)
            self.assertEqual(self.client.post("/api/sessions/pilot", headers={"X-Pilot-Invite": code}).status_code, 403)
        with tutor.database() as db:
            self.assertEqual(db.execute("SELECT count(*) FROM sessions WHERE mode = 'pilot'").fetchone()[0], 1)

    def test_bad_invite_file_stops_pilot_and_readiness(self):
        allowlist = self.folder / "invite-digests.txt"
        allowlist.write_text("not-a-digest\n", encoding="ascii")
        with patch.dict("os.environ", {"TUTOR_PILOT_INVITE_FILE": str(allowlist)}):
            self.assertEqual(self.client.get("/readyz").status_code, 503)
            self.assertEqual(self.client.post("/api/sessions/pilot").status_code, 503)
            self.assertEqual(self.client.post("/api/sessions/demo").status_code, 201)

    def test_model_transport_validates_selection_and_falls_back(self):
        with patch.dict("os.environ", {"TUTOR_OLLAMA_MODEL": "test-model"}):
            with patch("hint_model.HTTPConnection") as connect:
                response = connect.return_value.getresponse.return_value
                response.status = 200
                for payload, expected in [
                    ('{"index":1}', ("alternate", "model")),
                    ('{"index":true}', ("default", "model_fallback")),
                    ('{"index":2}', ("default", "model_fallback")),
                    ('{"index":1,"text":"unexpected"}', ("default", "model_fallback")),
                ]:
                    response.read.return_value = json.dumps({"response": payload, "done": True}).encode()
                    self.assertEqual(choose_hint("inner_join", 0, "default", "alternate"), expected)
                connect.assert_called_with("127.0.0.1", 11434, timeout=2)
                method, path, body, _headers = connect.return_value.request.call_args.args
                self.assertEqual((method, path), ("POST", "/api/generate"))
                self.assertFalse(json.loads(body)["stream"])
                connect.return_value.getresponse.side_effect = HTTPException("test failure")
                self.assertEqual(choose_hint("inner_join", 0, "default", "alternate"),
                                 ("default", "model_fallback"))


if __name__ == "__main__":
    unittest.main()
