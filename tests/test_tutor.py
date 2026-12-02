import csv
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

import app as tutor
from evaluation import grade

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


if __name__ == "__main__":
    unittest.main()
