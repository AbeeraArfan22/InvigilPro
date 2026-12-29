import unittest
import data_store as ds
import scheduler

class SchedulerTests(unittest.TestCase):
    def setUp(self):
        ds.clear_all()

    def slot(self, start, end, rooms=1):
        sid = ds.new_id("slot")
        ds.state["slots"][sid] = {"id": sid, "date": "2027-01-11", "start": start, "end": end,
                                  "rooms_needed": rooms, "blocked_teacher_ids": []}
        ds.renumber_slots()
        return sid

    def teacher(self):
        return ds.add_teacher("T", "Lecturer")

    def test_overlap(self):
        self.teacher(); self.teacher()
        self.slot("09:00", "10:30"); self.slot("09:00", "10:00")
        scheduler.assign_all(1)
        self.assertEqual(len(ds.state["assignments"]), 2)
        self.assertEqual(len(scheduler.unfilled()), 2)

    def test_fixed(self):
        a, b, c = self.teacher(), self.teacher(), self.teacher()
        sid = self.slot("09:00", "10:00")
        c["fixed_slot_ids"] = [sid]
        self.assertEqual(scheduler.assign_all(1), [])
        self.assertIn((c["id"], True), [(x["teacher"], x["fixed"]) for x in ds.state["assignments"]])
        c["excluded"] = True
        self.assertIn("excluded", scheduler.assign_all(1)[0])

    def test_exclusion(self):
        a, b, c = self.teacher(), self.teacher(), self.teacher()
        sid = self.slot("09:00", "10:00")
        a["excluded"] = True
        ds.state["slots"][sid]["blocked_teacher_ids"] = [b["id"]]
        scheduler.assign_all(1)
        self.assertEqual([x["teacher"] for x in ds.state["assignments"]], [c["id"]])

    def test_own_paper_blocks_only_that_slot(self):
        teacher = self.teacher()
        paper = self.slot("09:00", "10:00")
        other = self.slot("11:00", "12:00")
        ds.state["slots"][paper]["blocked_teacher_ids"] = [teacher["id"]]
        self.assertIn("own paper in this slot",
                      scheduler.violations(teacher, ds.state["slots"][paper], []))
        self.assertEqual(scheduler.violations(teacher, ds.state["slots"][other], []), [])
        scheduler.assign_all(1)
        self.assertEqual([a["slot"] for a in ds.state["assignments"]], [other])

    def test_unfilled_and_undo(self):
        self.teacher()
        self.slot("09:00", "10:00", rooms=2)
        scheduler.assign_all(1)
        self.assertEqual(len(scheduler.unfilled()), 3)
        self.assertTrue(any("unfilled" in p for p in scheduler.verify()))
        self.assertTrue(scheduler.undo())
        self.assertEqual(ds.state["assignments"], [])

if __name__ == "__main__":
    unittest.main()
