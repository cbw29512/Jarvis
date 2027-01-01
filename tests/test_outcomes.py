"""Isolated tests: no production database or network access."""
import sqlite3
import tempfile
import unittest
from pathlib import Path

from jarvis.outcomes import measure


class OutcomeTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.db = Path(temp.name) / "tasks.sqlite3"
        with sqlite3.connect(self.db) as conn:
            conn.execute("PRAGMA user_version=2")
            conn.execute("CREATE TABLE tasks (id TEXT PRIMARY KEY, state TEXT)")
            conn.executemany("INSERT INTO tasks VALUES (?, ?)", [
                ("a", "succeeded"), ("b", "succeeded"),
                ("c", "failed"), ("d", "running"), ("e", "cancelled")])

    @staticmethod
    def review(task, verdict="pass", evidence="artifact sha256"):
        return {"task_id": task, "verdict": verdict,
                "verifier": "independent-test", "evidence": evidence}

    def test_verified_not_worker_success(self):
        result = measure(self.db, [self.review("a"), self.review("c", "fail")])
        self.assertEqual(result["verified_successes"], 1)
        self.assertEqual(result["attempted_terminal"], 4)
        self.assertEqual(result["verified_completion_rate_pct"], 25)
        self.assertEqual(result["unverified_worker_successes"], 1)

    def test_missing_evidence(self):
        with self.assertRaises(ValueError):
            measure(self.db, [self.review("a", evidence="")])

    def test_unknown_and_nonterminal(self):
        for task in ("missing", "d", "e"):
            with self.subTest(task=task), self.assertRaises(ValueError):
                measure(self.db, [self.review(task)])

    def test_duplicate(self):
        with self.assertRaises(ValueError):
            measure(self.db, [self.review("a"), self.review("a")])

    def test_no_claimed_success(self):
        result = measure(self.db, [])
        self.assertEqual(result["verified_successes"], 0)
        self.assertEqual(result["verified_completion_rate_pct"], 0)


if __name__ == "__main__":
    unittest.main()
