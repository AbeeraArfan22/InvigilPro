import json, os
from datetime import date

DEFAULT_ROOMS = [f"N{i}" for i in range(1, 13)]
ROOMS = list(DEFAULT_ROOMS) 
ROOM_CAPACITY = 40
MAX_CAP = 25
CAPS = {"Professor": 0, "Associate Professor": 4, "Assistant Professor": 5,
        "Lecturer": 6, "Teaching Fellow": 18, "Teaching Assistant": 18}
DEFAULT_CAPS = dict(CAPS)
PREFS = ("unavailable_days", "unavailable_dates", "preferred_days",
         "preferred_dates", "preferred_slot_numbers", "fixed_slot_ids")
state = {}

def group_teachers(ids):
    """Group teacher IDs in designation order, then alphabetically by name."""
    groups = {}
    for tid in ids:
        teacher = state["teachers"][tid]
        groups.setdefault(teacher["designation"], []).append(tid)
    roles = list(CAPS) + sorted(set(groups) - set(CAPS))
    return [(role, sorted(groups[role], key=lambda tid: (state["teachers"][tid]["name"].casefold(), tid)))
            for role in roles if role in groups]

def clear_all():
    state.clear()
    ROOMS[:] = DEFAULT_ROOMS
    CAPS.update(DEFAULT_CAPS)
    state.update(rooms=list(ROOMS), teachers={}, slots={}, assignments=[], history=[],
                 designation_caps=dict(CAPS),
                 settings={"start": "2027-01-11", "end": "2027-01-21", "blackouts": []},
                 next_id={"teacher": 1, "slot": 1})

def set_designation_cap(designation, cap):
    """Update the default and all existing teachers in this designation."""
    if designation not in CAPS or not isinstance(cap, int) or not 0 <= cap <= MAX_CAP:
        raise ValueError(f"Choose a designation and a cap from 0 to {MAX_CAP}.")
    CAPS[designation] = cap
    state["designation_caps"][designation] = cap
    count = 0
    for teacher in state["teachers"].values():
        if teacher["designation"] == designation:
            teacher["max_cap"] = cap
            count += 1
    return count

def new_id(kind):
    n = state["next_id"][kind]
    state["next_id"][kind] = n + 1
    return str(n)

def clear_preferences(t):
    t.update({k: [] for k in PREFS})
    t.update(available_from="", available_until="", min_duties=0)

def add_teacher(name, designation):
    t = {"id": new_id("teacher"), "name": name, "designation": designation,
         "max_cap": CAPS[designation], "excluded": False}
    clear_preferences(t)
    state["teachers"][t["id"]] = t
    return t

def renumber_slots():
    """Set day, and slot_number restarting at 1 each date."""
    seen = {}
    for s in sorted(state["slots"].values(), key=lambda s: (s["date"], s["start"])):
        s["day"] = date.fromisoformat(s["date"]).strftime("%A")
        seen[s["date"]] = seen.get(s["date"], 0) + 1
        s["slot_number"] = seen[s["date"]]

def save_to_json(path="data.json"):
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2)
    os.replace(path + ".tmp", path)

def load_from_json(path="data.json"):
    with open(path, encoding="utf-8") as f:
        payload = json.load(f)
    clear_all()
    state.update(payload)
    saved_caps = payload.get("designation_caps", {})
    for role in CAPS:
        cap = saved_caps.get(role, DEFAULT_CAPS[role])
        if isinstance(cap, int) and 0 <= cap <= MAX_CAP:
            CAPS[role] = cap
    state["designation_caps"] = dict(CAPS)
    ROOMS[:] = state.get("rooms", DEFAULT_ROOMS)
    state["rooms"] = list(ROOMS)

clear_all()
