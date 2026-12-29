import json
import unittest
from unittest.mock import patch

import app
import data_store as ds
import scheduler


class MoveTests(unittest.TestCase):
    def setUp(self):
        ds.clear_all()
        self.addCleanup(ds.clear_all)
        self.a = ds.add_teacher("A", "Lecturer")
        self.b = ds.add_teacher("B", "Lecturer")
        self.a["max_cap"] = self.b["max_cap"] = 1
        for sid, start, end in (("1", "09:00", "10:00"), ("2", "11:00", "12:00")):
            ds.state["slots"][sid] = {"id": sid, "date": "2027-01-11", "day": "Monday",
                                     "start": start, "end": end, "slot_number": int(sid),
                                     "rooms_needed": 1, "blocked_teacher_ids": []}
        self.first = ("1", ds.ROOMS[0], 0)
        self.second = ("2", ds.ROOMS[0], 0)
        ds.state["assignments"] = [
            {"slot": "1", "room": ds.ROOMS[0], "seat": 0, "teacher": self.a["id"], "fixed": False},
            {"slot": "2", "room": ds.ROOMS[0], "seat": 0, "teacher": self.b["id"], "fixed": False},
        ]
        self.client = app.app.test_client()

    def test_transfer_filters_cap_and_switch_validates_both(self):
        self.assertEqual(scheduler.move_options(self.first, "transfer"), [])
        options = scheduler.move_options(self.first, "switch")
        self.assertEqual([o["value"] for o in options], [list(self.second)])
        ds.state["slots"]["1"]["blocked_teacher_ids"] = [self.b["id"]]
        self.assertEqual(scheduler.move_options(self.first, "switch"), [])
        self.assertTrue(scheduler.switch_duties(self.first, self.second))

    def test_switch_and_undo(self):
        self.assertEqual(scheduler.switch_duties(self.first, self.second), [])
        self.assertEqual(scheduler.assignment_at(self.first)["teacher"], self.b["id"])
        self.assertTrue(scheduler.undo())
        self.assertEqual(scheduler.assignment_at(self.first)["teacher"], self.a["id"])

    def test_fixed_and_endpoint(self):
        ds.state["assignments"][1]["fixed"] = True
        response = self.client.get("/assign/move-options", query_string={
            "seat": json.dumps(self.first), "mode": "switch"})
        self.assertEqual(response.json["options"], [])
        with patch.object(app, "save"):
            self.client.post("/assign/move", data={"mode": "switch", "seat": json.dumps(self.first),
                                                  "other": json.dumps(self.second)})
        self.assertEqual(scheduler.assignment_at(self.first)["teacher"], self.a["id"])
        self.assertEqual(self.client.get("/assign/move-options?seat=bad&mode=switch").status_code, 400)
        self.assertEqual(self.client.get("/assign").status_code, 200)

    def test_transfer_to_available_teacher(self):
        c = ds.add_teacher("C", "Lecturer")
        options = scheduler.move_options(self.first, "transfer")
        self.assertEqual([o["value"] for o in options], [c["id"]])
        with patch.object(app, "save"):
            self.client.post("/assign/move", data={"mode": "transfer", "seat": json.dumps(self.first),
                                                  "teacher": c["id"]})
        self.assertEqual(scheduler.assignment_at(self.first)["teacher"], c["id"])


if __name__ == "__main__":
    unittest.main()
