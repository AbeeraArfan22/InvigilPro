from io import BytesIO
from datetime import date
from xml.sax.saxutils import escape
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table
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
styles.add(ParagraphStyle("RosterTitle", fontName="Helvetica-Bold", fontSize=20, leading=24,
                          textColor=colors.HexColor("#244c40"), spaceAfter=14))
styles.add(ParagraphStyle("RosterDate", fontName="Helvetica-Bold", fontSize=15, leading=19,
                          spaceAfter=5, keepWithNext=True))
styles.add(ParagraphStyle("RosterSlot", fontName="Helvetica", fontSize=11, leading=15,
                          spaceAfter=14, keepWithNext=True))
styles.add(ParagraphStyle("RosterCell", fontName="Helvetica", fontSize=11, leading=15))
styles.add(ParagraphStyle("RosterColumn", fontName="Helvetica-Bold", fontSize=11, leading=15,
                          textColor=colors.HexColor("#244c40")))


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
    story = []
    for index, slot in enumerate(scheduler.ordered_slots()):
        if index:
            story.append(PageBreak())
        day = date.fromisoformat(slot["date"])
        story.append(p("Class Duty Roster", "RosterTitle"))
        story.append(p(day.strftime("%A, %d %B %Y"), "RosterDate"))
        story.append(p(f'Slot {slot["slot_number"]}  |  Time {slot["start"]}–{slot["end"]}', "RosterSlot"))
        rows = [[p(c, "RosterColumn") for c in ("Class Number", "Invigilator 1", "Invigilator 2")]]
        for room in ROOMS[:slot["rooms_needed"]]:
            seats = {a["seat"]: state["teachers"][a["teacher"]]["name"] + (" (Extra - cap full)" if a.get("extra") else "")
                     for a in state["assignments"]
                     if a["slot"] == slot["id"] and a["room"] == room}
            rows.append([p(room, "RosterCell"), p(seats.get(0, "Unassigned"), "RosterCell"),
                         p(seats.get(1, "Unassigned"), "RosterCell")])
        story.append(Table(rows, colWidths=[94, 205, 205], repeatRows=1, hAlign="LEFT", style=[
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#EAF1EC")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F6F8F6")]),
            ("GRID", (0, 0), (-1, -1), .5, colors.HexColor("#AAB8B1")),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 10),
            ("RIGHTPADDING", (0, 0), (-1, -1), 10),
            ("TOPPADDING", (0, 0), (-1, 0), 9),
            ("BOTTOMPADDING", (0, 0), (-1, 0), 9),
            ("TOPPADDING", (0, 1), (-1, -1), 11),
            ("BOTTOMPADDING", (0, 1), (-1, -1), 11),
        ]))
    return build(story or [p("Class Duty Roster", "RosterTitle"), p("No exam slots.")])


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
