import csv, io, os, json
from datetime import date, datetime
from flask import Flask, abort, flash, jsonify, redirect, render_template, request, send_file, url_for
import data_store as ds
import pdfs, scheduler
import roster_graphs
from seed import seed

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "local-only")
DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data.json")
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
state = ds.state

def save():
    ds.save_to_json(DATA)

def iso(value):
    return date.fromisoformat(value).isoformat() if value else ""

def get(kind, key):
    return state[kind].get(key) or abort(404)

@app.context_processor
def helpers():
    names = {"index": "Dashboard", "edit_teacher": "Edit Teacher"}
    title = names.get(request.endpoint, (request.endpoint or "").replace("_", " ").title())
    return dict(page_title=title, S=state, DAYS=DAYS, ROOMS=ds.ROOMS, CAPS=ds.CAPS, MAX_CAP=ds.MAX_CAP, label=scheduler.label,
                slots_sorted=scheduler.ordered_slots())

@app.route("/")
def index():
    cadres = []
    for role in ds.CAPS:
        group = [t for t in state["teachers"].values() if t["designation"] == role]
        cadres.append({"name": role, "count": len(group), "cap": sum(t["max_cap"] for t in group),
                       "used": sum(len(scheduler.duties(t["id"])) for t in group)})
    return render_template("index.html", cadres=cadres)

@app.get("/graphs/<kind>")
def roster_graph(kind):
    day = request.args.get("date", "")
    if kind not in ("teacher-slot", "collaboration"):
        abort(404)
    if day and day not in {s["date"] for s in state["slots"].values()}:
        return jsonify(error="Unknown exam date"), 400
    return jsonify(roster_graphs.build_graph(kind, day))

@app.route("/rooms", methods=["GET", "POST"])
def rooms():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        if not name or len(name) > 40:
            flash("Enter a room name of up to 40 characters.")
        elif any(r.casefold() == name.casefold() for r in ds.ROOMS):
            flash("A room with that name already exists.")
        else:
            ds.ROOMS.append(name)
            state["rooms"] = list(ds.ROOMS)
            save()
            flash("Room added.")
        return redirect(url_for("rooms"))
    return render_template("rooms.html")

@app.post("/rooms/<path:name>/delete")
def delete_room(name):
    if name not in ds.ROOMS:
        abort(404)
    if len(ds.ROOMS) <= 1:
        flash("Keep at least one room.")
        return redirect(url_for("rooms"))
    ds.ROOMS.remove(name)
    state["rooms"] = list(ds.ROOMS)
    removed = sum(a["room"] == name for a in state["assignments"])
    state["assignments"] = [a for a in state["assignments"] if a["room"] != name]
    state["history"].clear()
    for slot in state["slots"].values():
        slot["rooms_needed"] = min(slot["rooms_needed"], len(ds.ROOMS))
    save()
    flash(f"Room deleted. {removed} associated assignments removed. Review the roster.")
    return redirect(url_for("rooms"))

@app.route("/report")
def report():
    return render_template("report.html", counts={i: len(scheduler.duties(i)) for i in state["teachers"]})

@app.route("/teacher-schedule")
def teacher_schedule():
    query, matches = request.args.get("q", "").strip(), []
    for i, t in state["teachers"].items():
        if not query or query.lower() not in t["name"].lower():
            continue
        rows = []
        for a in state["assignments"]:
            if a["teacher"] == i:
                partner = next((state["teachers"][b["teacher"]]["name"] for b in state["assignments"]
                                if (b["slot"], b["room"]) == (a["slot"], a["room"]) and b["seat"] != a["seat"]), "Unassigned")
                rows.append((state["slots"][a["slot"]], a["room"], partner))
        rows.sort(key=lambda r: (r[0]["date"], r[0]["start"]))
        matches.append((i, t, rows))
    return render_template("teacher_schedule.html", query=query, matches=matches)

@app.route("/export/csv")
def export_csv():
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["Date", "Day", "Time", "Room", "Invigilator", "Slot"])
    for s in scheduler.ordered_slots():
        # Write the full calendar date on every row, including unfilled seats.
        exam_date = date.fromisoformat(s["date"])
        prefix = [exam_date.isoformat(), exam_date.strftime("%A"), f'{s["start"]}-{s["end"]}']
        for a in state["assignments"]:
            if a["slot"] == s["id"]:
                writer.writerow(prefix + [a["room"],
                    state["teachers"][a["teacher"]]["name"] + (" (Extra - cap full)" if a.get("extra") else ""),
                    s["slot_number"]])
        for room, _ in scheduler.free_seats(s, state["assignments"]):
            writer.writerow(prefix + [room, "UNFILLED", s["slot_number"]])
    return pdf_or_file(io.BytesIO(out.getvalue().encode("utf-8-sig")), "text/csv", "roster.csv")

@app.route("/teachers", methods=["GET", "POST"])
def teachers():
    if request.method == "POST":
        name, role = request.form["name"].strip(), request.form["designation"]
        if name and role in ds.CAPS:
            ds.add_teacher(name, role)
            save()
        return redirect(url_for("teachers"))
    query = request.args.get("q", "").strip()
    matches = sorted(((i, t) for i, t in state["teachers"].items()
                      if query.casefold() in t["name"].casefold()),
                     key=lambda item: item[1]["name"].casefold())
    counts = {i: len(scheduler.duties(i)) for i, _ in matches}
    groups = [(role, [(i, state["teachers"][i]) for i in ids])
              for role, ids in ds.group_teachers(i for i, _ in matches)]
    return render_template("teachers.html", counts=counts, groups=groups, query=query)

@app.post("/teachers/designation-cap")
def designation_cap():
    role = request.form.get("designation", "")
    try:
        cap = int(request.form.get("cap", ""))
        count = ds.set_designation_cap(role, cap)
        save()
        flash(f"{role}: cap set to {cap} for {count} teacher(s) and new entries. Run Assignment to apply to the roster.")
    except ValueError:
        flash(f"Choose a designation and a cap from 0 to {ds.MAX_CAP}.")
    return redirect(url_for("teachers"))

@app.post("/teachers/<tid>/exclude")
def exclude(tid):
    get("teachers", tid)["excluded"] = "excluded" in request.form
    save()
    return redirect(url_for("teachers"))

@app.route("/teachers/<tid>", methods=["GET", "POST"])
def edit_teacher(tid):
    t, f = get("teachers", tid), request.form
    if request.method == "POST":
        try:
            role = f["designation"]
            if role not in ds.CAPS or not f["name"].strip():
                raise ValueError("name and designation are required")
            cap = int(f["max_cap"])
            if role != t["designation"] and cap == t["max_cap"]:
                cap = ds.CAPS[role]
            start, end = iso(f["available_from"]), iso(f["available_until"])
            if start and end and start > end:
                raise ValueError("available from is after available until")
            new = {"name": f["name"].strip(), "designation": role,
                   "max_cap": max(0, min(cap, ds.MAX_CAP)),
                   "min_duties": max(0, int(f["min_duties"] or 0)), "excluded": "excluded" in f,
                   "available_from": start, "available_until": end}
            for key in ("unavailable_days", "preferred_days"):
                new[key] = [d for d in f.getlist(key) if d in DAYS]
            for key in ("unavailable_dates", "preferred_dates"):
                new[key] = sorted({iso(d) for d in f.getlist(key) if d})
            new["preferred_slot_numbers"] = [int(n) for n in f.getlist("preferred_slot_numbers")]
            new["fixed_slot_ids"] = [s for s in f.getlist("fixed_slot_ids") if s in state["slots"]]
            t.update(new)
            save()
            flash("Saved. Run Assign again to apply.")
            return redirect(url_for("teachers"))
        except ValueError as error:
            flash(f"Not saved: {error}")
    numbers = sorted({s["slot_number"] for s in state["slots"].values()} | set(t["preferred_slot_numbers"]))
    return render_template("teacher_edit.html", t=t, numbers=numbers)

@app.post("/teachers/<tid>/<action>")
def teacher_action(tid, action):
    t = get("teachers", tid)
    if action == "clear":
        ds.clear_preferences(t)
    elif action == "delete":
        del state["teachers"][tid]
        state["assignments"] = [a for a in state["assignments"] if a["teacher"] != tid]
        state["history"].clear()
        for s in state["slots"].values():
            s["blocked_teacher_ids"] = [i for i in s["blocked_teacher_ids"] if i != tid]
    else:
        abort(404)
    save()
    return redirect(url_for("teachers"))

@app.route("/slots", methods=["GET", "POST"])
@app.route("/slots/<sid>", methods=["GET", "POST"])
def slots(sid=None):
    slot = get("slots", sid) if sid else None
    if request.method == "POST":
        f = request.form
        try:
            start, end = (datetime.strptime(f[k], "%H:%M").strftime("%H:%M") for k in ("start", "end"))
            if start >= end:
                raise ValueError("end must be after start")
            day, rooms = date.fromisoformat(f["date"]).isoformat(), int(f["rooms_needed"])
            new_id = sid or ds.new_id("slot")
            state["slots"][new_id] = {
                "id": new_id, "date": day, "start": start, "end": end,
                "rooms_needed": max(1, min(rooms, len(ds.ROOMS))),
                "blocked_teacher_ids": [i for i in f.getlist("blocked") if i in state["teachers"]]}
            ds.renumber_slots()
            save()
            return redirect(url_for("slots"))
        except ValueError as error:
            flash(f"Not saved: {error}")
    return render_template("slots.html", slot=slot)

@app.post("/slots/<sid>/delete")
def delete_slot(sid):
    get("slots", sid)
    del state["slots"][sid]
    state["assignments"] = [a for a in state["assignments"] if a["slot"] != sid]
    state["history"].clear()
    for t in state["teachers"].values():
        t["fixed_slot_ids"] = [i for i in t["fixed_slot_ids"] if i != sid]
    ds.renumber_slots()
    save()
    return redirect(url_for("slots"))

@app.post("/settings")
def settings():
    f = request.form
    try:
        start, end = iso(f["start"]), iso(f["end"])
        if not start or not end or start > end:
            raise ValueError("check the exam dates")
        state["settings"] = {"start": start, "end": end,
                             "blackouts": sorted({iso(d) for d in f.getlist("blackouts") if d})}
        save()
    except ValueError as error:
        flash(f"Not saved: {error}")
    return redirect(url_for("slots"))

@app.route("/assign")
def assign():
    from workday_rules import warnings as workday_warnings
    needed, total = scheduler.capacity()
    seats = {(a["slot"], a["room"], a["seat"]): a for a in state["assignments"]}
    return render_template("assign.html", needed=needed, total=total, seats=seats,
                           gaps=scheduler.unfilled(), problems=scheduler.verify() + workday_warnings(state["assignments"]))

def parse_seat(value):
    key = json.loads(value)
    if (not isinstance(key, list) or len(key) != 3 or not isinstance(key[0], str)
            or not isinstance(key[1], str) or type(key[2]) is not int):
        raise ValueError("Invalid seat")
    return tuple(key)

@app.get("/assign/move-options")
def move_options():
    try:
        key = parse_seat(request.args.get("seat", ""))
        mode = request.args.get("mode", "")
        if mode not in ("transfer", "switch") or not scheduler.seat_exists(key):
            raise ValueError("Invalid selection")
        return jsonify(options=scheduler.move_options(key, mode))
    except (ValueError, TypeError):
        return jsonify(options=[], error="Invalid selection"), 400

@app.post("/assign/<action>")
def assign_action(action):
    if action in ("run", "shuffle"):
        for warning in scheduler.assign_all():
            flash(warning)
    elif action == "undo":
        flash("Undone." if scheduler.undo() else "Nothing to undo.")
    elif action == "transfer":
        try:
            sid, room, seat = request.form["seat"].split("|")
            why = scheduler.transfer(sid, room, int(seat), request.form["teacher"])
            flash("Refused: " + ", ".join(why) if why else "Transferred.")
        except (KeyError, ValueError):
            flash("Choose a seat and a teacher.")
    elif action == "move":
        try:
            key = parse_seat(request.form.get("seat", ""))
            mode = request.form.get("mode")
            if mode == "transfer":
                why = scheduler.transfer(*key, request.form["teacher"])
            elif mode == "switch":
                why = scheduler.switch_duties(key, parse_seat(request.form.get("other", "")))
            else:
                raise ValueError("Invalid move type")
            flash("Refused: " + ", ".join(dict.fromkeys(why)) if why else
                  ("Transferred." if mode == "transfer" else "Duties switched."))
        except (KeyError, ValueError, TypeError):
            flash("Choose a valid duty and an available option.")
    else:
        abort(404)
    save()
    return redirect(url_for("assign"))

@app.post("/data/<action>")
def data(action):
    if action == "save":
        save()
    elif action == "load" and os.path.exists(DATA):
        ds.load_from_json(DATA)
    flash(f"Data {action} done.")
    return redirect(url_for("teachers"))

def pdf_or_file(buffer, mimetype, name):
    return send_file(buffer, mimetype=mimetype, as_attachment=True, download_name=name)

def pdf(buffer, name):
    return send_file(buffer, mimetype="application/pdf", download_name=name)

@app.route("/pdf/roster")
def pdf_roster():
    return pdf(pdfs.roster(), "roster.pdf")

@app.route("/pdf/teacher/<tid>")
def pdf_teacher(tid):
    get("teachers", tid)
    return pdf(pdfs.teachers([tid]), f"teacher_{tid}.pdf")

@app.route("/pdf/teachers")
def pdf_teachers():
    return pdf(pdfs.teachers(list(state["teachers"])), "teachers.pdf")

if os.path.exists(DATA):
    ds.load_from_json(DATA)
else:
    seed()

if __name__ == "__main__":
    app.run()
