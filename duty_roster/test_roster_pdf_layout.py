import unittest
from unittest.mock import patch

from reportlab.platypus import PageBreak, Table

import data_store as ds
import pdfs


class RosterLayoutTests(unittest.TestCase):
    def setUp(self):
        ds.clear_all()
        self.addCleanup(ds.clear_all)

    def test_slot_headings_and_spacious_three_column_tables(self):
        teacher = ds.add_teacher("Example Teacher", "Lecturer")
        for sid in ("1", "2"):
            ds.state["slots"][sid] = {"id": sid, "date": "2027-01-11", "day": "Monday",
                                     "start": "09:00" if sid == "1" else "11:00",
                                     "end": "10:00" if sid == "1" else "12:00",
                                     "slot_number": int(sid), "rooms_needed": 1}
        ds.state["assignments"] = [{"slot": "1", "room": ds.ROOMS[0], "seat": 0,
                                    "teacher": teacher["id"]}]
        with patch.object(pdfs, "build", side_effect=lambda story: story):
            story = pdfs.roster()
        tables = [item for item in story if isinstance(item, Table)]
        self.assertEqual(len(tables), 2)
        self.assertEqual(sum(isinstance(item, PageBreak) for item in story), 1)
        self.assertEqual(len(tables[0]._cellvalues[0]), 3)
        self.assertEqual(tables[0]._cellvalues[1][1].getPlainText(), "Example Teacher")
        self.assertEqual(tables[0]._cellvalues[1][2].getPlainText(), "Unassigned")
        self.assertTrue(pdfs.roster().read().startswith(b"%PDF"))


if __name__ == "__main__":
    unittest.main()
