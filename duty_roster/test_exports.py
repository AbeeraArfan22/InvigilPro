import csv
import io
import unittest
from unittest.mock import patch

import app
import data_store as ds
import pdfs


class ExportTests(unittest.TestCase):
    def setUp(self):
        self.fixture = {
            "teachers": {
                "1": {"id": "1", "name": "Zara", "designation": "Lecturer", "max_cap": 6, "min_duties": 0},
                "2": {"id": "2", "name": "Ali", "designation": "Assistant Professor", "max_cap": 5, "min_duties": 0},
                "3": {"id": "3", "name": "No Duty", "designation": "Lecturer", "max_cap": 6, "min_duties": 0},
            },
            "slots": {"1": {"id": "1", "date": "2027-01-11", "day": "Monday", "start": "09:00",
                            "end": "10:30", "slot_number": 1, "rooms_needed": 1}},
            "assignments": [{"slot": "1", "room": ds.ROOMS[0], "seat": 0, "teacher": "1"},
                            {"slot": "1", "room": ds.ROOMS[0], "seat": 1, "teacher": "2"}],
        }
        self.patcher = patch.dict(ds.state, self.fixture, clear=True)
        self.patcher.start()
        self.addCleanup(self.patcher.stop)
        self.client = app.app.test_client()

    def test_teacher_pdf_groups_only_assigned_teachers(self):
        with patch.object(pdfs, "build", side_effect=lambda story: story):
            story = pdfs.teachers(["1", "2", "3"])
        headings = [item.getPlainText() for item in story if hasattr(item, "getPlainText")]
        self.assertIn("Ali", headings)
        self.assertIn("Zara", headings)
        self.assertNotIn("No Duty", headings)
        self.assertLess(headings.index("Assistant Professor"), headings.index("Ali"))
        self.assertLess(headings.index("Ali"), headings.index("Lecturer"))
        self.assertTrue(pdfs.teachers(["3"]).read().startswith(b"%PDF"))

    def test_csv_dates_on_assigned_and_unfilled_rows(self):
        ds.state["assignments"].pop()
        response = self.client.get("/export/csv")
        self.assertEqual(response.status_code, 200)
        rows = list(csv.DictReader(io.StringIO(response.data.decode("utf-8-sig"))))
        self.assertEqual(len(rows), 2)
        self.assertTrue(all(row["Date"] == "2027-01-11" and row["Day"] == "Monday" for row in rows))
        self.assertEqual(rows[1]["Invigilator"], "UNFILLED")

    def test_panel_groups_and_keeps_unassigned_teachers(self):
        response = self.client.get("/teachers")
        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertIn("No Duty", html)
        self.assertLess(html.index("Assistant Professor <span"), html.index("Lecturer <span"))


if __name__ == "__main__":
    unittest.main()
