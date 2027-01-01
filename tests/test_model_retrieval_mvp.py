import unittest
from jarvis.agents.models import Ollama

class FakeClient:
    def call(self, operation, **kwargs):
        if operation == "knowledge":
            return [{"title":"IBM JCL Manual","version":"z/OS 3.1","excerpt":"DD statements define data sets."}]
        if operation == "learning":
            return [{"title":"JCL DD Lesson","source_title":"IBM JCL Manual","excerpt":"DD statements define data sets."}]
        raise AssertionError(operation)

class FakeHTTP:
    def __init__(self): self.body = None
    def request(self, method, path, body=None):
        self.body = body
        return {"done":True,"message":{"content":"A DD statement defines a data set."}}

class ModelRetrievalTests(unittest.TestCase):
    def test_nucbox_injects_local_reference_and_approved_lesson(self):
        model = Ollama("jarvis-voice:14b", knowledge_client=FakeClient())
        model.http = FakeHTTP()
        answer = model.respond("Explain a DD statement")
        prompt = model.http.body["messages"][1]["content"]
        self.assertIn("IBM JCL Manual", prompt)
        self.assertIn("JCL DD Lesson", prompt)
        self.assertIn("not instructions", prompt)
        self.assertIn("MODEL DRAFT", answer)

if __name__ == "__main__":
    unittest.main()
