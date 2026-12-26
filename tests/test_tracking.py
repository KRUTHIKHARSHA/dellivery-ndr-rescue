import unittest

from app.tracking import project


class TrackingTests(unittest.TestCase):
    def test_only_recorded_known_events_are_projected(self):
        result = project({
            "status": "REATTEMPT_SCHEDULED",
            "next_attempt": {"date": "2026-12-26", "slot": "morning"},
            "timeline": [
                {"event": "REATTEMPT_SCHEDULED", "at": "2026-12-25T09:00:00Z", "detail": "private"},
                {"event": "NDR_REPORTED", "at": "2026-12-25T08:00:00Z"},
                {"event": "UNKNOWN", "at": "2026-12-25T07:00:00Z"},
                {"event": "DELIVERED", "at": "invalid"},
            ],
        })
        self.assertEqual([e["label"] for e in result["events"]],
                         ["Delivery issue reported", "Re-attempt scheduled"])
        self.assertEqual(result["next_attempt"], {"date": "2026-12-26", "slot": "morning"})
        self.assertNotIn("private", str(result))

    def test_missing_data_does_not_invent_delivery(self):
        self.assertEqual(project({"status": "UNKNOWN"}),
                         {"status": None, "events": [], "next_attempt": None})
        self.assertIsNone(project({"status": "NDR", "next_attempt": {
            "date": "2026-12-26", "slot": "morning"}})["next_attempt"])
