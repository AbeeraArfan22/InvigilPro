from heapq import heappop, heappush


from itertools import combinations
from collections import Counter

CLUSTERED_DESIGNATIONS = {"Lecturer", "Assistant Professor", "Associate Professor"}


class MinCostFlow:
    def __init__(self):
        self.graph = []

    def node(self):
        self.graph.append([])
        return len(self.graph) - 1

    def edge(self, u, v, capacity, cost):
        forward = [v, len(self.graph[v]), capacity, cost]
        reverse = [u, len(self.graph[u]), 0, -cost]
        self.graph[u].append(forward)
        self.graph[v].append(reverse)
        return forward

    def solve(self, source, sink):
        potential = [0] * len(self.graph)
        total = 0
        while True:
            distance = [float("inf")] * len(self.graph)
            previous = [None] * len(self.graph)
            distance[source] = 0
            queue = [(0, source)]
            while queue:
                dist, u = heappop(queue)
                if dist != distance[u]:
                    continue
                for index, (v, _, capacity, cost) in enumerate(self.graph[u]):
                    candidate = dist + cost + potential[u] - potential[v]
                    if capacity and candidate < distance[v]:
                        distance[v] = candidate
                        previous[v] = (u, index)
                        heappush(queue, (candidate, v))
            if previous[sink] is None:
                return total
            for v, dist in enumerate(distance):
                if dist != float("inf"):
                    potential[v] += dist
            amount, v = float("inf"), sink
            while v != source:
                u, index = previous[v]
                amount = min(amount, self.graph[u][index][2])
                v = u
            v = sink
            while v != source:
                u, index = previous[v]
                edge = self.graph[u][index]
                edge[2] -= amount
                self.graph[v][edge[1]][2] += amount
                v = u
            total += amount


def _optimize(slots, teachers, fixed, rooms, settings, preferred_workdays=None):
    """Maximize filled seats, then prefer balanced utilization and saved preferences.

    Return None when overlapping intervals cannot be represented as time groups.
    """
    groups = []
    for slot in slots:
        if (not groups or groups[-1][0]["date"] != slot["date"]
                or max(s["end"] for s in groups[-1]) <= slot["start"]):
            groups.append([])
        groups[-1].append(slot)
    if any(max(s["start"] for s in group) >= min(s["end"] for s in group)
           for group in groups):
        return None

    slot_map = {s["id"]: s for s in slots}
    fixed_by_teacher = {}
    occupied = {}
    for a in fixed:
        fixed_by_teacher.setdefault(a["teacher"], []).append(slot_map[a["slot"]])
        occupied.setdefault(a["slot"], set()).add((a["room"], a["seat"]))

    flow = MinCostFlow()
    source, sink = flow.node(), flow.node()
    slot_nodes = {}
    for slot in slots:
        sid = slot["id"]
        available = [(room, seat) for room in rooms[:slot["rooms_needed"]] for seat in (0, 1)
                     if (room, seat) not in occupied.get(sid, set())]
        node = flow.node()
        slot_nodes[sid] = (node, available)
        flow.edge(node, sink, len(available), 0)

    choices = []
    for tid, teacher in teachers.items():
        if teacher["excluded"]:
            continue
        assigned = fixed_by_teacher.get(tid, [])
        fixed_days = Counter(s["date"] for s in assigned)
        day_nodes = {}
        remaining = teacher["max_cap"] - len(assigned)
        extra_allowed = teacher["designation"] in ("Teaching Assistant", "Teaching Fellow") and teacher["max_cap"] > 0
        if remaining <= 0 and not extra_allowed:
            continue
        teacher_node = flow.node()
        limit = len(groups) if extra_allowed else teacher["max_cap"]
        for count in range(len(assigned), limit):
            if count >= teacher["max_cap"]:
                cost = 10_000_000 + 1000 * (count - teacher["max_cap"])
            else:
                cost = 0 if count < teacher["min_duties"] else 100 + round(1000 * count / teacher["max_cap"])
                if preferred_workdays is not None and teacher["designation"] not in CLUSTERED_DESIGNATIONS:
                    cost += 20000
            flow.edge(source, teacher_node, 1, cost)
        for group in groups:
            possible = []
            for slot in group:
                if (not settings["start"] <= slot["date"] <= settings["end"]
                        or slot["date"] in settings["blackouts"]):
                    continue
                if teacher.get("available_from") and slot["date"] < teacher["available_from"]:
                    continue
                if teacher.get("available_until") and slot["date"] > teacher["available_until"]:
                    continue
                if (slot["day"] in teacher["unavailable_days"]
                        or slot["date"] in teacher["unavailable_dates"]
                        or tid in slot["blocked_teacher_ids"]):
                    continue
                if any(f["date"] == slot["date"] and f["start"] < slot["end"]
                       and slot["start"] < f["end"] for f in assigned):
                    continue
                if slot_nodes[slot["id"]][1]:
                    possible.append(slot)
            if not possible:
                continue
            day = group[0]["date"]
            if day not in day_nodes:
                day_nodes[day] = flow.node()
                # Two shifts per day are preferred. Additional shifts remain
                # available at increasing cost when coverage requires them.
                for n in range(fixed_days[day], sum(g[0]["date"] == day for g in groups)):
                    overflow = max(0, n - 1)
                    cost = 0 if not overflow else 6000 + 1000 * (overflow - 1)
                    flow.edge(teacher_node, day_nodes[day], 1, cost)
            group_node = flow.node()
            flow.edge(day_nodes[day], group_node, 1, 0)
            for slot in possible:
                preferred = (slot["day"] in teacher["preferred_days"]
                             or slot["date"] in teacher["preferred_dates"]
                             or slot["slot_number"] in teacher["preferred_slot_numbers"])
                day_cost = 0
                if (preferred_workdays is not None and tid in preferred_workdays
                        and slot["date"] not in preferred_workdays[tid]):
                    day_cost = 4000
                edge = flow.edge(group_node, slot_nodes[slot["id"]][0], 1,
                                 day_cost + (0 if preferred else 10))
                choices.append((edge, tid, slot["id"]))

    flow.solve(source, sink)
    result = list(fixed)
    available = {sid: iter(seats) for sid, (_, seats) in slot_nodes.items()}
    for edge, tid, sid in choices:
        if edge[2] == 0:
            room, seat = next(available[sid])
            result.append({"slot": sid, "room": room, "seat": seat, "teacher": tid, "fixed": False})
    return result


def _workday_score(rows, teachers, slots):
    """Compare coverage, priority workload, extra duties and days worked."""
    dates = {s["id"]: s["date"] for s in slots}
    counts, days, daily_counts = {}, {}, Counter()
    for row in rows:
        tid = row["teacher"]
        counts[tid] = counts.get(tid, 0) + 1
        days.setdefault(tid, set()).add(dates[row["slot"]])
        daily_counts[tid, dates[row["slot"]]] += 1
    priority = [t for t in teachers.values() if t["designation"] in CLUSTERED_DESIGNATIONS]
    priority_units = sum(min(counts.get(t["id"], 0), t["max_cap"]) for t in priority)
    complete = sum(t["max_cap"] > 0 and counts.get(t["id"], 0) >= t["max_cap"] for t in priority)
    extras = sum(max(0, n - teachers[tid]["max_cap"]) for tid, n in counts.items())
    worked_days = sum(len(days.get(t["id"], ())) for t in priority)
    one_day = sum(n >= 2 and len(days[tid]) < 2 for tid, n in counts.items())
    over_three = sum(max(0, len(days.get(t["id"], ())) - 3) for t in priority)
    overload = sum(max(0, n - 2) for n in daily_counts.values())
    return len(rows), priority_units, complete, -extras, -over_three, -one_day, -overload, -worked_days


def _preferred_workdays(rows, slots, teachers, settings, fixed):
    """Choose up to three feasible dates, using the first allocation as a guide."""
    slot_map = {s["id"]: s for s in slots}
    result = {}
    for tid, teacher in teachers.items():
        if teacher["designation"] not in CLUSTERED_DESIGNATIONS or teacher["max_cap"] <= 0:
            continue
        current = [slot_map[a["slot"]] for a in rows if a["teacher"] == tid]
        if not current:
            continue
        fixed_days = {slot_map[a["slot"]]["date"] for a in fixed if a["teacher"] == tid}
        by_date = {}
        for slot in slots:
            day = slot["date"]
            if (not settings["start"] <= day <= settings["end"] or day in settings["blackouts"]
                    or teacher.get("available_from") and day < teacher["available_from"]
                    or teacher.get("available_until") and day > teacher["available_until"]
                    or slot["day"] in teacher["unavailable_days"]
                    or day in teacher["unavailable_dates"] or tid in slot["blocked_teacher_ids"]):
                continue
            by_date.setdefault(day, []).append(slot)
        capacity = {}
        for day, day_slots in by_date.items():
            end, count = "", 0
            for slot in sorted(day_slots, key=lambda s: s["end"]):
                if slot["start"] >= end:
                    count += 1
                    end = slot["end"]
            capacity[day] = count
        target = min(len(current), teacher["max_cap"])
        candidates = (set(c) | fixed_days for size in range(1, min(3, len(capacity)) + 1)
                      for c in combinations(sorted(capacity), size))
        def rank(days):
            seats = sum(capacity.get(d, 0) for d in days)
            retained = sum(s["date"] in days for s in current)
            return (max(0, target - seats), max(0, min(2, target) - len(days)),
                    len(days), -retained, -seats, tuple(sorted(days)))
        best = min(candidates, key=rank, default=set())
        if best:
            result[tid] = best
    return result


def optimize(slots, teachers, fixed, rooms, settings):
    baseline = _optimize(slots, teachers, fixed, rooms, settings)
    if baseline is None:
        return None
    workdays = _preferred_workdays(baseline, slots, teachers, settings, fixed)
    if not workdays:
        return baseline
    clustered = _optimize(slots, teachers, fixed, rooms, settings, workdays)
    if _workday_score(clustered, teachers, slots) > _workday_score(baseline, teachers, slots):
        return clustered
    return baseline
