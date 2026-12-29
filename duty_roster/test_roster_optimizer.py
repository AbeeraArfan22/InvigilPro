import unittest
import data_store as ds
import scheduler
from roster_optimizer import optimize

class OptimizerTests(unittest.TestCase):
    def setUp(self):
        ds.clear_all()

    def slot(self, start, end, day="2027-01-11"):
        sid=ds.new_id("slot")
        ds.state["slots"][sid]={"id":sid,"date":day,"start":start,"end":end,
                                "rooms_needed":1,"blocked_teacher_ids":[]}
        ds.renumber_slots()
        return sid

    def test_paper_cap_and_fixed(self):
        a=ds.add_teacher("A","Teaching Assistant")
        b=ds.add_teacher("B","Teaching Assistant")
        c=ds.add_teacher("C","Teaching Assistant")
        for teacher in (a,b,c):
            teacher["max_cap"]=1
        first=self.slot("09:00","10:00")
        second=self.slot("11:00","12:00")
        ds.state["slots"][first]["blocked_teacher_ids"]=[a["id"]]
        a["fixed_slot_ids"]=[second]
        scheduler.assign_all(1)
        rows=ds.state["assignments"]
        self.assertEqual(len(rows),4)
        self.assertEqual(sum(bool(r.get("extra")) for r in rows),1)
        self.assertTrue(any(r["teacher"]==a["id"] and r["slot"]==second and r["fixed"] for r in rows))
        self.assertFalse(any(r["teacher"]==a["id"] and r["slot"]==first for r in rows))
        self.assertTrue(all("unfilled" in p for p in scheduler.verify()))

    def test_overlapping_slots_and_blackout(self):
        a=ds.add_teacher("A","Teaching Assistant")
        self.slot("09:00","10:30")
        self.slot("09:00","10:00")
        self.slot("11:00","12:00","2027-01-12")
        ds.state["settings"]["blackouts"]=["2027-01-12"]
        scheduler.assign_all(1)
        self.assertEqual(len(ds.state["assignments"]),1)

    def test_ta_extra_is_labeled_without_overlap(self):
        teacher=ds.add_teacher("A","Teaching Assistant")
        teacher["max_cap"]=1
        self.slot("09:00","10:00")
        self.slot("11:00","12:00")
        scheduler.assign_all(1)
        rows=ds.state["assignments"]
        self.assertEqual(len(rows),2)
        self.assertEqual(sum(bool(r.get("extra")) for r in rows),1)
        self.assertTrue(all("unfilled" in p for p in scheduler.verify()))

    def test_nonclique_falls_back(self):
        self.slot("09:00","10:00")
        self.slot("09:30","10:30")
        self.slot("10:00","11:00")
        self.assertIsNone(optimize(scheduler.ordered_slots(),ds.state["teachers"],[],ds.ROOMS,ds.state["settings"]))

    def test_priority_designations_cluster_without_losing_coverage(self):
        for role in ("Lecturer", "Assistant Professor", "Associate Professor"):
            with self.subTest(role=role):
                ds.clear_all()
                priority = ds.add_teacher("Priority", role)
                priority["max_cap"] = 4
                ds.add_teacher("Assistant", "Teaching Assistant")
                for day in range(11, 15):
                    self.slot("09:00", "10:00", f"2027-01-{day}")
                    self.slot("11:00", "12:00", f"2027-01-{day}")
                rows = optimize(scheduler.ordered_slots(), ds.state["teachers"], [], ds.ROOMS, ds.state["settings"])
                duties = [r for r in rows if r["teacher"] == priority["id"]]
                self.assertEqual(len(rows), 12)
                self.assertEqual(len(duties), 4)
                self.assertLessEqual(len({ds.state["slots"][r["slot"]]["date"] for r in duties}), 2)
