import tempfile
import unittest
from pathlib import Path
from jarvis.learning import Learning
from jarvis.store import TaskStore

class LearningMvpTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = TaskStore(Path(self.tmp.name) / "learning.sqlite3")
        self.store.initialize()
        self.learning = Learning(self.store)
        self.learning.initialize()
        self.owner = "operator"

    def tearDown(self):
        self.tmp.cleanup()

    def source(self, scope="shared", license="Apache-2.0"):
        return self.learning.register_source(self.owner, "manual", "Reference Manual",
            "https://docs.example/reference", "v1", license, "a"*64, scope)

    def approve(self, source):
        return self.learning.review_source(self.owner, source["id"], "approved",
                                           "Source provenance and usage terms reviewed.")

    def test_pending_and_unknown_license_sources_are_not_approved(self):
        pending = self.source(license="unknown")
        with self.assertRaises(ValueError):
            self.approve(pending)
        with self.assertRaises(ValueError):
            self.learning.add_lesson(self.owner, pending["id"], "JCL DD", "Mainframe",
                "DD statements", "expert", "DD statements define data sets.", "1")

    def test_approved_lesson_retrieval_is_scope_filtered(self):
        source = self.source("nucbox")
        self.approve(source)
        lesson = self.learning.add_lesson(self.owner, source["id"], "JCL DD",
            "Mainframe", "DD statements", "advanced",
            "A DD statement defines a data set for a job step.", "z/OS 3.1")
        self.learning.review_lesson(self.owner, lesson["id"], "approved",
                                    "Verified against the cited vendor manual.")
        self.assertEqual(len(self.learning.search(self.owner, "DD statement", "nucbox", 5)), 1)
        self.assertEqual(self.learning.search(self.owner, "DD statement", "macbookai", 5), [])

    def test_both_brains_need_three_90_percent_assessments(self):
        source = self.source()
        self.approve(source)
        lesson = self.learning.add_lesson(self.owner, source["id"], "SQL Joins",
            "Data", "Joins", "expert", "Inner joins return matching rows.", "1")
        self.learning.review_lesson(self.owner, lesson["id"], "approved",
                                    "Reviewed against the official SQL reference.")
        first = self.learning.record_assessment(lesson["id"], "nucbox",
            "jarvis-voice:14b", "practical", 10, 10, "Fixture suite passed 10/10.")
        self.assertFalse(first["demonstrated_by_both"])
        for brain, model in (("nucbox","jarvis-voice:14b"),("macbookai","jarvis-specialist:35b-q8")):
            for kind in ("written","practical","teach_back"):
                self.learning.record_assessment(lesson["id"], brain, model, kind,
                    10, 10, f"{kind} assessment evidence: 10/10.")
        self.assertTrue(self.learning.qualification(self.owner, lesson["id"])["demonstrated_by_both"])

    def test_89_percent_fails(self):
        source = self.source()
        self.approve(source)
        lesson = self.learning.add_lesson(self.owner, source["id"], "COBOL File Status",
            "Mainframe", "File handling", "professional", "File status codes report I/O outcomes.", "1")
        self.learning.review_lesson(self.owner, lesson["id"], "approved", "Source checked.")
        result = self.learning.record_assessment(lesson["id"], "nucbox",
            "jarvis-voice:14b", "written", 89, 100, "Written exam evidence.")
        self.assertFalse(result["passed"])

if __name__ == "__main__":
    unittest.main()
