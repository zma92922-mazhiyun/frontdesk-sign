import unittest

from app import build_request, categorize, extract_text, make_ticket


class TicketTest(unittest.TestCase):
    def test_categories(self):
        self.assertEqual(categorize("I need help, I fell"), "Urgent help")
        self.assertEqual(categorize("appointment with the doctor"), "Appointment")
        self.assertEqual(categorize("pick up my prescription"), "Pickup")
        self.assertEqual(categorize("where is the bathroom"), "Directions")
        self.assertEqual(categorize("hello there"), "General request")

    def test_ticket_marks_source_and_priority(self):
        t = make_ticket("  I need   help ", "demo")
        self.assertEqual(t["text"], "I need help")
        self.assertEqual(t["source"], "demo")
        self.assertEqual(t["priority"], "high")

    def test_empty_rejected(self):
        with self.assertRaises(ValueError):
            make_ticket("   ", "demo")

    def test_request_shape(self):
        req = build_request({"url": "https://example.com/clip.mp4"})
        self.assertTrue(req["model"].startswith("iris.5."))
        self.assertEqual(req["input"]["url"], "https://example.com/clip.mp4")

    def test_extract_text_nested(self):
        payload = {"job": {"result": {"segments": [{"text": "Hello"}, {"text": "doctor"}]}}}
        self.assertEqual(extract_text(payload), "Hello doctor")


if __name__ == "__main__":
    unittest.main()
