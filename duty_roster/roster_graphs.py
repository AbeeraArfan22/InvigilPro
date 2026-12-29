"""Read-only teacher/slot and teacher collaboration networks."""
from collections import Counter, defaultdict
from itertools import combinations

import scheduler
from data_store import state


def build_graph(kind, day=""):
    slots = {s["id"]: s for s in scheduler.ordered_slots() if not day or s["date"] == day}
    rows = [a for a in state["assignments"] if a["slot"] in slots]
    teachers = state["teachers"]
    used = {a["teacher"] for a in rows if a["teacher"] in teachers}

    def teacher_node(tid):
        t = teachers[tid]
        return {"id": "t:" + tid, "label": t["name"], "role": t["designation"], "type": "teacher"}

    if kind == "teacher-slot":
        nodes = [teacher_node(tid) for tid in sorted(used, key=lambda i: teachers[i]["name"].casefold())]
        nodes += [{"id": "s:" + sid, "label": scheduler.label(s), "type": "slot"}
                  for sid, s in slots.items()]
        pairs = sorted({("t:" + a["teacher"], "s:" + a["slot"]) for a in rows if a["teacher"] in teachers})
        return {"nodes": nodes, "edges": [{"source": a, "target": b, "weight": 1} for a, b in pairs]}

    rooms = defaultdict(set)
    for a in rows:
        if a["teacher"] in teachers:
            rooms[(a["slot"], a["room"])].add(a["teacher"])
    weights = Counter()
    for group in rooms.values():
        for a, b in combinations(sorted(group), 2):
            weights[(a, b)] += 1
    nodes = [teacher_node(tid) for tid in sorted(used, key=lambda i: teachers[i]["name"].casefold())]
    return {"nodes": nodes, "edges": [{"source": "t:" + a, "target": "t:" + b, "weight": weight}
                                     for (a, b), weight in sorted(weights.items())]}
