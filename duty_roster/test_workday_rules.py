import unittest

import data_store as ds
import scheduler
from collections import Counter
from workday_rules import spread_duties, warnings


class WorkdayRulesTests(unittest.TestCase):
    def setUp(self):
        ds.clear_all()
        self.addCleanup(ds.clear_all)

    def slot(self, day, start, end):
        sid = ds.new_id("slot")
        ds.state["slots"][sid] = {"id": sid, "date": day, "start": start, "end": end,
                                 "rooms_needed": 1, "blocked_teacher_ids": []}
        ds.renumber_slots()
        return sid

    def test_spreads_all_designations_without_losing_duties(self):
        a = ds.add_teacher("A", "Lecturer")["id"]
        b = ds.add_teacher("B", "Teaching Fellow")["id"]
        slots = [self.slot(day, start, end) for day in ("2027-01-11", "2027-01-12")
                 for start, end in (("09:00", "10:00"), ("11:00", "12:00"))]
        rows = [{"slot": sid, "room": ds.ROOMS[0], "seat": 0, "teacher": a if i < 2 else b,
                 "fixed": False} for i, sid in enumerate(slots)]
        self.assertEqual(len(warnings(rows)), 2)
        spread_duties(rows)
        self.assertEqual(warnings(rows), [])
        self.assertEqual(sum(r["teacher"] == a for r in rows), 2)
        self.assertEqual(sum(r["teacher"] == b for r in rows), 2)

    def test_priority_three_day_limit(self):
        a = ds.add_teacher("A", "Assistant Professor")["id"]
        rows = [{"slot": self.slot(f"2027-01-{day}", "09:00", "10:00"),
                 "room": ds.ROOMS[0], "seat": 0, "teacher": a, "fixed": True}
                for day in range(11, 15)]
        self.assertIn("priority limit is three", warnings(rows)[0])
        spread_duties(rows)
        self.assertTrue(all(r["teacher"] == a for r in rows))

    def test_manual_transfer_cannot_create_one_day_workload(self):
        a = ds.add_teacher("A", "Lecturer")["id"]
        b = ds.add_teacher("B", "Lecturer")["id"]
        first = self.slot("2027-01-11", "09:00", "10:00")
        second = self.slot("2027-01-11", "11:00", "12:00")
        ds.state["assignments"] = [{"slot": first, "room": ds.ROOMS[0], "seat": 0, "teacher": a, "fixed": False}]
        self.assertIn("two or more duties must span at least two days",
                      scheduler.transfer_reasons((second, ds.ROOMS[0], 0), a))

    def test_balances_daily_shifts_when_staff_is_available(self):
        for i in range(4):
            teacher = ds.add_teacher(str(i), "Lecturer")
            teacher["max_cap"] = 4
        for day in ("2027-01-11", "2027-01-12"):
            for start, end in (("08:00", "09:00"), ("09:00", "10:00"),
                               ("11:00", "12:00"), ("13:00", "14:00")):
                self.slot(day, start, end)
        scheduler.assign_all(1)
        rows = ds.state["assignments"]
        daily = Counter((r["teacher"], ds.state["slots"][r["slot"]]["date"]) for r in rows)
        self.assertEqual(len(rows), 16)
        self.assertLessEqual(max(daily.values()), 2)
        self.assertEqual(warnings(rows), [])

    def test_allows_heavier_days_when_staff_is_scarce(self):
        for i in range(2):
            teacher = ds.add_teacher(str(i), "Lecturer")
            teacher["max_cap"] = 8
        for day in ("2027-01-11", "2027-01-12"):
            for start, end in (("08:00", "09:00"), ("09:00", "10:00"),
                               ("11:00", "12:00"), ("13:00", "14:00")):
                self.slot(day, start, end)
        scheduler.assign_all(1)
        self.assertEqual(len(ds.state["assignments"]), 16)
        self.assertEqual(warnings(ds.state["assignments"]), [])


if __name__ == "__main__":
    unittest.main()
