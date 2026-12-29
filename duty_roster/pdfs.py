from io import BytesIO
from xml.sax.saxutils import escape
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table
import scheduler
from data_store import state, ROOMS, group_teachers

styles = getSampleStyleSheet()

styles.add(ParagraphStyle("DutyCell", fontName="Helvetica", fontSize=9, leading=11, spaceAfter=0))
styles.add(ParagraphStyle("TeacherHeading", fontName="Helvetica-Bold", fontSize=12, leading=15,
                          spaceBefore=8, spaceAfter=3, keepWithNext=True,
                          textColor=colors.HexColor("#244c40")))
styles.add(ParagraphStyle("TeacherNote", fontName="Helvetica", fontSize=9, leading=11,
                          spaceAfter=4, keepWithNext=True))
styles.add(ParagraphStyle("DesignationHeading", fontName="Helvetica-Bold", fontSize=15,
                          leading=18, spaceBefore=12, spaceAfter=5, keepWithNext=True))


def p(text, style="BodyText"):
    return Paragraph(escape(str(text)).replace("\n", "<br/>"), styles[style])

def table(rows, widths):
    return Table([[p(c) for c in r] for r in rows], colWidths=widths, repeatRows=1, style=[
        ("GRID", (0, 0), (-1, -1), .5, colors.grey), ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#EAF1EC"))])

def build(story):
    out = BytesIO()
    SimpleDocTemplate(out, pagesize=A4, leftMargin=36, rightMargin=36).build(story or [p("No data")])
    out.seek(0)
    return out

def roster():
    rows = [["Date", "Day", "Slot", "Time", "Class", "Invigilators"]]
    for slot in scheduler.ordered_slots():
        for room in ROOMS[:slot["rooms_needed"]]:
            seats = {a["seat"]: state["teachers"][a["teacher"]]["name"] + (" (Extra - cap full)" if a.get("extra") else "")
                     for a in state["assignments"]
                     if a["slot"] == slot["id"] and a["room"] == room}
            names = "\n".join(seats.get(seat, "UNASSIGNED") for seat in (0, 1))
            rows.append([slot["date"], slot["day"], slot["slot_number"],
                         f'{slot["start"]}-{slot["end"]}', room, names])
    return build([p("Duty Roster by Class", "Title"),
                  table(rows, [65, 58, 32, 76, 43, 249])])


def teachers(ids):
    story = [p("Teacher Duty Schedules", "Title")]
    assigned_ids = {a["teacher"] for a in state["assignments"]}
    groups = group_teachers(tid for tid in ids if tid in assigned_ids)
    for designation, teacher_ids in groups:
        story.append(p(designation, "DesignationHeading"))
        for tid in teacher_ids:
            teacher = state["teachers"][tid]
            duties = sorted((a for a in state["assignments"] if a["teacher"] == tid),
                            key=lambda a: (state["slots"][a["slot"]]["date"],
                                           state["slots"][a["slot"]]["start"], a["room"]))
            story.append(p(teacher["name"], "TeacherHeading"))
            story.append(p(f'Duties: {len(duties)} / {teacher["max_cap"]} | Extra: {sum(bool(d.get("extra")) for d in duties)}', "TeacherNote"))
            rows = [["Date", "Day", "Slot", "Time", "Class"]]
            for duty in duties:
                slot = state["slots"][duty["slot"]]
                rows.append([slot["date"], slot["day"], slot["slot_number"],
                             f'{slot["start"]}-{slot["end"]}', duty["room"] + (" (Extra)" if duty.get("extra") else "")])
            compact = Table([[p(c, "DutyCell") for c in row] for row in rows],
                            colWidths=[95, 95, 55, 150, 88], repeatRows=1, hAlign="LEFT",
                            style=[("GRID", (0, 0), (-1, -1), .35, colors.lightgrey),
                                   ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#EAF1EC")),
                                   ("TOPPADDING", (0, 0), (-1, -1), 2),
                                   ("BOTTOMPADDING", (0, 0), (-1, -1), 2)])
            story.append(compact)
    if not groups:
        story.append(p("No duties assigned."))
    return build(story)
