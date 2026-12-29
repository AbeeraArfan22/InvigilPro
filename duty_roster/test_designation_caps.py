import os
import tempfile
import unittest
from unittest.mock import patch

import app
import data_store as ds
import scheduler


class DesignationCapTests(unittest.TestCase):
    def setUp(self):
        ds.clear_all()
        self.addCleanup(ds.clear_all)
        self.client = app.app.test_client()

    def test_bulk_update_and_default_persist(self):
        a = ds.add_teacher("A", "Lecturer")
        b = ds.add_teacher("B", "Lecturer")
        other = ds.add_teacher("C", "Teaching Fellow")
        b["max_cap"] = 2
        with patch.object(app, "save") as save:
            response = self.client.post("/teachers/designation-cap", data={"designation": "Lecturer", "cap": "8"})
        self.assertEqual(response.status_code, 302)
        save.assert_called_once()
        self.assertEqual((a["max_cap"], b["max_cap"], other["max_cap"]), (8, 8, 18))
        self.assertEqual(ds.add_teacher("D", "Lecturer")["max_cap"], 8)
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "data.json")
            ds.save_to_json(path)
            ds.clear_all()
            ds.load_from_json(path)
        self.assertEqual(ds.CAPS["Lecturer"], 8)
        self.assertEqual(ds.add_teacher("E", "Lecturer")["max_cap"], 8)

    def test_invalid_cap_does_not_change_group(self):
        teacher = ds.add_teacher("A", "Lecturer")
        with patch.object(app, "save") as save:
            self.client.post("/teachers/designation-cap", data={"designation": "Lecturer", "cap": "-1"})
        save.assert_not_called()
        self.assertEqual(teacher["max_cap"], 6)

    def test_professor_can_take_duties_when_cap_is_positive(self):
        teacher = ds.add_teacher("Professor", "Professor")
        ds.set_designation_cap("Professor", 1)
        ds.state["slots"]["1"] = {"id": "1", "date": "2027-01-11", "day": "Monday",
                                    "start": "09:00", "end": "10:00", "slot_number": 1,
                                    "rooms_needed": 1, "blocked_teacher_ids": []}
        scheduler.assign_all(1)
        self.assertTrue(any(a["teacher"] == teacher["id"] for a in ds.state["assignments"]))


if __name__ == "__main__":
    unittest.main()
