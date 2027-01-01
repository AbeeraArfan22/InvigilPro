import copy, random
from structures import MinHeap, Queue, Stack
from data_store import ROOMS, state

PAIRING = {"Lecturer", "Assistant Professor", "Associate Professor"}

def ordered_slots():
    return sorted(state["slots"].values(), key=lambda s: (s["date"], s["start"], s["slot_number"]))

def label(s):
    return f'{s["date"]} {s["start"]}-{s["end"]}'

def duties(tid, rows=None):
    rows = state["assignments"] if rows is None else rows
    return [state["slots"][a["slot"]] for a in rows if a["teacher"] == tid]

def violations(t, s, rows, allow_extra=False):
    """Hard rules broken if t took a seat in s, on top of the duties in rows."""
    st, d, mine = state["settings"], s["date"], duties(t["id"], rows)
    checks = [
        (t["excluded"], "excluded"),
        (not st["start"] <= d <= st["end"] or d in st["blackouts"], "outside exam dates or blackout"),
        (bool(t["available_from"]) and d < t["available_from"], "before available_from"),
        (bool(t["available_until"]) and d > t["available_until"], "after available_until"),
        (s["day"] in t["unavailable_days"] or d in t["unavailable_dates"], "unavailable"),
        (t["id"] in s["blocked_teacher_ids"], "own paper in this slot"),
        (any(m["date"] == d and m["start"] < s["end"] and s["start"] < m["end"] for m in mine), "overlapping duty"),
        (len(mine) >= t["max_cap"] and not (allow_extra and can_take_extra(t)), "max cap reached"),
    ]
    return [why for bad, why in checks if bad]

def can_take_extra(teacher):
    return teacher["designation"] in ("Teaching Assistant", "Teaching Fellow") and teacher["max_cap"] > 0


def mark_extra(rows):
    """Flag duties beyond the cap, counting fixed duties first."""
    counts = {}
    for row in sorted(rows, key=lambda a: (not a["fixed"], state["slots"][a["slot"]]["date"],
                                           state["slots"][a["slot"]]["start"], a["room"], a["seat"])):
        tid = row["teacher"]
        teacher = state["teachers"][tid]
        count = counts.get(tid, 0)
        row["extra"] = can_take_extra(teacher) and count >= teacher["max_cap"]
        counts[tid] = count + 1


def heap_key(t, s, rows, rng):
    mine = duties(t["id"], rows)
    today = sum(m["date"] == s["date"] for m in mine)
    preferred = (s["day"] in t["preferred_days"] or s["date"] in t["preferred_dates"]
                 or s["slot_number"] in t["preferred_slot_numbers"])
    # Prefer a second shift over a third on the same day.
    daily_load = max(0, today - 1)
    day_spread = int(today == 0) if t["designation"] in PAIRING else 0
    return (len(mine) >= t["min_duties"], daily_load, day_spread, not preferred, len(mine) / t["max_cap"],
            len(mine), rng.random(), int(t["id"]))

def free_seats(s, rows):
    taken = {(a["room"], a["seat"]) for a in rows if a["slot"] == s["id"]}
    return [(r, n) for r in ROOMS[:s["rooms_needed"]] for n in (0, 1) if (r, n) not in taken]

def snapshot():
    history = Stack()
    history.items = state["history"]
    history.push(copy.deepcopy(state["assignments"]))
    del history.items[:-30]

def undo():
    history = Stack()
    history.items = state["history"]
    if history.is_empty():
        return False
    state["assignments"] = history.pop()
    return True

def assign_all(seed=None):
    """Rebuild the roster (also used for shuffle). Returns warnings."""
    rng, rows, warnings, queue = random.Random(seed), [], [], Queue()
    snapshot()
    for s in ordered_slots():  # fixed duties first
        for t in state["teachers"].values():
            if s["id"] not in t["fixed_slot_ids"]:
                continue
            why, seats = violations(t, s, rows), free_seats(s, rows)
            if why or not seats:
                warnings.append(f'Fixed duty not assigned: {t["name"]}, {label(s)} ({", ".join(why) or "slot full"})')
                continue
            rows.append({"slot": s["id"], "room": seats[0][0], "seat": seats[0][1], "teacher": t["id"], "fixed": True})
    for s in ordered_slots():
        queue.enqueue(s)
    while not queue.is_empty():
        s = queue.dequeue()
        for room, seat in free_seats(s, rows):
            heap = MinHeap()
            for t in state["teachers"].values():
                if not violations(t, s, rows):
                    heap.push(t["id"], heap_key(t, s, rows, rng))
            if not heap.is_empty():
                rows.append({"slot": s["id"], "room": room, "seat": seat, "teacher": heap.pop_min()[1], "fixed": False})
    # Reassign movable duties globally to recover capacity missed by the greedy pass.
    from roster_optimizer import optimize
    improved = optimize(ordered_slots(), state["teachers"], [a for a in rows if a["fixed"]], ROOMS, state["settings"])
    if improved is not None and len(improved) >= len(rows):
        rows = improved
    # Fill remaining seats with eligible TA/TF teachers even after their cap.
    for slot in ordered_slots():
        for room, seat in free_seats(slot, rows):
            candidates = [t for t in state["teachers"].values()
                          if can_take_extra(t) and not violations(t, slot, rows, allow_extra=True)]
            if candidates:
                teacher = min(candidates, key=lambda t: len(duties(t["id"], rows)) / t["max_cap"])
                rows.append({"slot": slot["id"], "room": room, "seat": seat,
                             "teacher": teacher["id"], "fixed": False})
    from workday_rules import spread_duties, warnings as workday_warnings
    spread_duties(rows)
    warnings.extend(workday_warnings(rows))
    mark_extra(rows)
    state["assignments"] = rows
    return warnings

def unfilled():
    return [{"slot": s, "room": r, "seat": n} for s in ordered_slots()
            for r, n in free_seats(s, state["assignments"])]

def capacity():
    needed = sum(2 * s["rooms_needed"] for s in state["slots"].values())
    total = sum(t["max_cap"] for t in state["teachers"].values() if not t["excluded"])
    return needed, total

def seat_key(row):
    return row["slot"], row["room"], row["seat"]

def seat_exists(key):
    sid, room, seat = key
    return (sid in state["slots"] and room in ROOMS[:state["slots"][sid]["rooms_needed"]]
            and seat in (0, 1))

def assignment_at(key):
    return next((a for a in state["assignments"] if seat_key(a) == key), None)

def transfer_reasons(key, teacher_id):
    if not seat_exists(key) or teacher_id not in state["teachers"]:
        return ["unknown seat or teacher"]
    current = assignment_at(key)
    if current and current["fixed"]:
        return ["fixed duties must be changed on the Teachers page"]
    if current and current["teacher"] == teacher_id:
        return ["teacher already holds this duty"]
    rows = [a for a in state["assignments"] if seat_key(a) != key]
    why = violations(state["teachers"][teacher_id], state["slots"][key[0]], rows, allow_extra=True)
    if why:
        return why
    from workday_rules import move_violations
    proposed = rows + [{"slot": key[0], "room": key[1], "seat": key[2], "teacher": teacher_id}]
    affected = [teacher_id] + ([current["teacher"]] if current else [])
    return move_violations(state["assignments"], proposed, affected)

def transfer(slot_id, room, seat, teacher_id):
    """Give a seat (filled or empty) to teacher_id. Returns reasons if refused."""
    key = (slot_id, room, seat)
    why = transfer_reasons(key, teacher_id)
    if not why:
        snapshot()
        rows = [a for a in state["assignments"] if seat_key(a) != key]
        state["assignments"] = rows + [{"slot": slot_id, "room": room, "seat": seat, "teacher": teacher_id, "fixed": False}]
        mark_extra(state["assignments"])
    return why

def switch_reasons(first, second):
    if not seat_exists(first) or not seat_exists(second) or first == second:
        return ["choose two different assigned seats"]
    a, b = assignment_at(first), assignment_at(second)
    if not a or not b or a["teacher"] == b["teacher"]:
        return ["choose duties held by two different teachers"]
    if a["fixed"] or b["fixed"]:
        return ["fixed duties cannot be switched"]
    remaining = [r for r in state["assignments"] if seat_key(r) not in (first, second)]
    why = (violations(state["teachers"][a["teacher"]], state["slots"][second[0]], remaining, allow_extra=True)
           + violations(state["teachers"][b["teacher"]], state["slots"][first[0]], remaining, allow_extra=True))
    if why:
        return why
    from workday_rules import move_violations
    proposed = remaining + [dict(a, teacher=b["teacher"]), dict(b, teacher=a["teacher"])]
    return move_violations(state["assignments"], proposed, [a["teacher"], b["teacher"]])

def switch_duties(first, second):
    why = switch_reasons(first, second)
    if why:
        return why
    a, b = assignment_at(first), assignment_at(second)
    snapshot()
    a["teacher"], b["teacher"] = b["teacher"], a["teacher"]
    mark_extra(state["assignments"])
    return []

def move_options(key, mode):
    """Return choices that pass the same checks used when saving a move."""
    if not seat_exists(key):
        return []
    options = []
    if mode == "transfer":
        for tid, teacher in sorted(state["teachers"].items(), key=lambda item: item[1]["name"].casefold()):
            if not transfer_reasons(key, tid):
                options.append({"value": tid, "label": f'{teacher["name"]} · {teacher["designation"]}'})
    elif mode == "switch":
        for row in state["assignments"]:
            other = seat_key(row)
            if not switch_reasons(key, other):
                teacher = state["teachers"][row["teacher"]]
                slot = state["slots"][row["slot"]]
                options.append({"value": list(other),
                                "label": f'{teacher["name"]} · {label(slot)} · {row["room"]} (seat {row["seat"] + 1})'})
        options.sort(key=lambda option: option["label"])
    return options

def verify():
    problems, rows, seen = [], state["assignments"], set()
    expected = [dict(a) for a in rows]
    mark_extra(expected)
    for i, a in enumerate(rows):
        s, t = state["slots"][a["slot"]], state["teachers"][a["teacher"]]
        why = violations(t, s, rows[:i] + rows[i + 1:], allow_extra=True)
        if bool(a.get("extra")) != bool(expected[i].get("extra")):
            problems.append(f'{t["name"]}: incorrect extra-duty label')
        if why:
            problems.append(f'{t["name"]}, {label(s)}: {", ".join(why)}')
        seat = (a["slot"], a["room"], a["seat"])
        if seat in seen or a["room"] not in ROOMS[:s["rooms_needed"]] or a["seat"] not in (0, 1):
            problems.append(f'{label(s)} {a["room"]}: extra or duplicate seat')
        seen.add(seat)
    for t in state["teachers"].values():
        for sid in t["fixed_slot_ids"]:
            if not any(a["teacher"] == t["id"] and a["slot"] == sid for a in rows):
                problems.append(f'Fixed duty missing: {t["name"]}, {label(state["slots"][sid])}')
    gaps = len(unfilled())
    if gaps:
        problems.append(f"{gaps} seats unfilled (every room needs 2)")
    return problems
