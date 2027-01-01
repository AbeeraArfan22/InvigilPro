"""Improve duty-day distribution without changing anyone's duty count."""
from collections import Counter, defaultdict

import scheduler
from data_store import state


def penalties(tid, count, day_count):
    priority = state["teachers"][tid]["designation"] in scheduler.PAIRING
    return (max(0, day_count - 3) if priority else 0,
            int(count >= 2 and day_count < 2))


def load_penalty(counts):
    return sum(max(0, n - 2) for n in counts.values())


def warnings(rows):
    dates = defaultdict(list)
    for row in rows:
        dates[row["teacher"]].append(state["slots"][row["slot"]]["date"])
    messages = []
    for tid, days in dates.items():
        over, under = penalties(tid, len(days), len(set(days)))
        name = state["teachers"][tid]["name"]
        if under:
            messages.append(f"{name}: {len(days)} duties on one day; needs at least two days.")
        if over:
            messages.append(f"{name}: duties span {len(set(days))} days; priority limit is three.")
    return sorted(messages)


def move_violations(before, after, teachers):
    """Reject moves that introduce or worsen a day-rule violation."""
    def score(rows, tid):
        dates = [state["slots"][r["slot"]]["date"] for r in rows if r["teacher"] == tid]
        return penalties(tid, len(dates), len(set(dates)))

    messages = []
    for tid in set(teachers):
        old, new = score(before, tid), score(after, tid)
        if new[0] > old[0]:
            messages.append("priority duties must stay within three days")
        if new[1] > old[1]:
            messages.append("two or more duties must span at least two days")
    return list(dict.fromkeys(messages))


def spread_duties(rows):
    """Swap movable duties to reduce day violations and heavy days."""
    slots = state["slots"]
    eligible = {}
    for row in rows:
        tid, sid = row["teacher"], row["slot"]
        if (tid, sid) not in eligible:
            eligible[tid, sid] = not scheduler.violations(
                state["teachers"][tid], slots[sid], [], allow_extra=True)

    def allowed(tid, sid, removed):
        if (tid, sid) not in eligible:
            eligible[tid, sid] = not scheduler.violations(
                state["teachers"][tid], slots[sid], [], allow_extra=True)
        if not eligible[tid, sid]:
            return False
        target = slots[sid]
        return not any(i != removed and slots[rows[i]["slot"]]["date"] == target["date"]
                       and slots[rows[i]["slot"]]["start"] < target["end"]
                       and target["start"] < slots[rows[i]["slot"]]["end"]
                       for i in indexes[tid])

    while True:
        indexes, days = defaultdict(list), defaultdict(Counter)
        for i, row in enumerate(rows):
            tid = row["teacher"]
            indexes[tid].append(i)
            days[tid][slots[row["slot"]]["date"]] += 1
        def score(tid):
            return (*penalties(tid, len(indexes[tid]), len(days[tid])), load_penalty(days[tid]))

        problems = {tid for tid in indexes if any(score(tid))}
        if not problems:
            break

        def changed(tid, old, new):
            counts = days[tid]
            day_count = len(counts) - int(counts[old] == 1) + int(new not in counts)
            load = (load_penalty(counts) - int(counts[old] > 2)
                    + int(counts.get(new, 0) >= 2))
            return (*penalties(tid, len(indexes[tid]), day_count), load)

        best, best_gain = None, (0, 0, 0)
        for tid in sorted(problems):
            before_a = score(tid)
            for i in indexes[tid]:
                a = rows[i]
                if a["fixed"]:
                    continue
                day_a = slots[a["slot"]]["date"]
                for j, b in enumerate(rows):
                    other = b["teacher"]
                    day_b = slots[b["slot"]]["date"]
                    if b["fixed"] or other == tid or day_a == day_b:
                        continue
                    before_b = score(other)
                    after_a = changed(tid, day_a, day_b)
                    after_b = changed(other, day_b, day_a)
                    if (any(x > y for x, y in zip(after_a[:2], before_a[:2]))
                            or any(x > y for x, y in zip(after_b[:2], before_b[:2]))):
                        continue
                    gain = tuple(x + y - z - w for x, y, z, w in zip(before_a, before_b, after_a, after_b))
                    if gain > best_gain and allowed(tid, b["slot"], i) and allowed(other, a["slot"], j):
                        best, best_gain = (i, j), gain
        if best is None:
            break
        i, j = best
        rows[i]["teacher"], rows[j]["teacher"] = rows[j]["teacher"], rows[i]["teacher"]
    return rows
