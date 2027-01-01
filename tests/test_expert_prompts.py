import unittest
from jarvis.prompts import system_prompt_for

class ExpertPromptTests(unittest.TestCase):
    def test_nucbox_is_local_manual_first(self):
        prompt = system_prompt_for("nucbox")
        self.assertIn("local technical manual library", prompt)
        self.assertIn("Do not browse the internet", prompt)
        self.assertIn("MacBookAI", prompt)

    def test_macbookai_is_research_and_production_specialist(self):
        prompt = system_prompt_for("macbookai")
        self.assertIn("live research", prompt)
        self.assertIn("comics/books", prompt)
        self.assertIn("inspect, test", prompt)

    def test_both_share_expert_standard_without_false_credentials(self):
        for role in ("nucbox","macbookai"):
            prompt = system_prompt_for(role)
            self.assertIn("twenty years", prompt)
            self.assertIn("not a claim that you are human", prompt)

    def test_unknown_role_fails_closed(self):
        with self.assertRaises(ValueError):
            system_prompt_for("unknown")

if __name__ == "__main__":
    unittest.main()
