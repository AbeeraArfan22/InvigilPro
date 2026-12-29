import unittest

import app
import data_store as ds
from roster_graphs import build_graph


class RosterGraphTests(unittest.TestCase):
    def setUp(self):
        ds.clear_all()
        self.addCleanup(ds.clear_all)
        a = ds.add_teacher("A", "Lecturer")["id"]
        b = ds.add_teacher("B", "Lecturer")["id"]
        c = ds.add_teacher("C", "Lecturer")["id"]
        for sid, day in (("1", "2027-01-11"), ("2", "2027-01-12")):
            ds.state["slots"][sid] = {"id": sid, "date": day, "start": "09:00", "end": "10:00",
                                     "slot_number": 1, "rooms_needed": 2}
        ds.state["assignments"] = [
            {"slot": sid, "room": ds.ROOMS[0], "seat": seat, "teacher": tid}
            for sid in ("1", "2") for seat, tid in enumerate((a, b))
        ] + [{"slot": "1", "room": ds.ROOMS[1], "seat": 0, "teacher": c}]

    def test_teacher_slot_edges(self):
        graph = build_graph("teacher-slot", "2027-01-11")
        self.assertEqual(len(graph["nodes"]), 4)
        self.assertEqual(len(graph["edges"]), 3)
        self.assertTrue(all(e["source"].startswith("t:") and e["target"].startswith("s:")
                            for e in graph["edges"]))

    def test_collaboration_is_undirected_and_weighted(self):
        graph = build_graph("collaboration")
        self.assertEqual(graph["edges"], [{"source": "t:1", "target": "t:2", "weight": 2}])
        self.assertEqual(build_graph("collaboration", "2027-01-11")["edges"][0]["weight"], 1)
        client = app.app.test_client()
        self.assertEqual(client.get("/graphs/collaboration").status_code, 200)
        self.assertEqual(client.get("/graphs/teacher-slot?date=bad").status_code, 400)
        self.assertEqual(client.get("/graphs/unknown").status_code, 404)


if __name__ == "__main__":
    unittest.main()
