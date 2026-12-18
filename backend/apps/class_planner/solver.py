"""Timetable conflict detection and conflict-free schedule generation."""
from itertools import product


def _minutes(t):
    return t.hour * 60 + t.minute


def entries_conflict(a, b):
    if a["day_of_week"] != b["day_of_week"]:
        return False
    return _minutes(a["start_time"]) < _minutes(b["end_time"]) and _minutes(b["start_time"]) < _minutes(a["end_time"])


def _as_dict(entry):
    if isinstance(entry, dict):
        return entry
    return {
        "id": getattr(entry, "id", None), "title": entry.title, "day_of_week": entry.day_of_week,
        "start_time": entry.start_time, "end_time": entry.end_time,
    }


def find_conflicts(entries):
    entries = [_as_dict(e) for e in entries]
    conflicts = []
    for i in range(len(entries)):
        for j in range(i + 1, len(entries)):
            if entries_conflict(entries[i], entries[j]):
                conflicts.append({
                    "a": {"id": entries[i].get("id"), "title": entries[i]["title"], "day_of_week": entries[i]["day_of_week"], "start_time": str(entries[i]["start_time"]), "end_time": str(entries[i]["end_time"])},
                    "b": {"id": entries[j].get("id"), "title": entries[j]["title"], "day_of_week": entries[j]["day_of_week"], "start_time": str(entries[j]["start_time"]), "end_time": str(entries[j]["end_time"])},
                    "message": f"'{entries[i]['title']}' overlaps '{entries[j]['title']}'.",
                })
    return conflicts


def option_combinations(offering, include_recitations=True, include_labs=True, max_recitations=1):
    """Return possible meeting sets for one offering.

    A lecture is mandatory when lectures exist. A student picks at most `max_recitations`
    recitation sections and at most one lab section.
    """
    meetings = list(offering.meetings.all())
    lectures = [m for m in meetings if m.kind == "lecture"]
    recitations = [m for m in meetings if m.kind == "recitation"] if include_recitations else []
    labs = [m for m in meetings if m.kind == "lab"] if include_labs else []

    rec_choices = [[]]
    if recitations:
        # Group recitations by section label so one recitation section is chosen as a unit.
        sections = {}
        for m in recitations:
            key = m.notes or f"section-{len(sections) + 1}"
            sections.setdefault(key, []).append(m)
        rec_choices += list(sections.values())

    lab_sections = {}
    for m in labs:
        key = m.notes or f"lab-{len(lab_sections) + 1}"
        lab_sections.setdefault(key, []).append(m)
    lab_choices = [[]] + list(lab_sections.values())

    lecture_choices = [lectures] if lectures else [[]]
    combos = []
    for lec, rec, lab in product(lecture_choices, rec_choices, lab_choices):
        combo = lec + rec + lab
        if combo:
            combos.append(combo)
    return combos


def generate_schedules(offerings, limit=10, existing_entries=None):
    """Backtracking search for conflict-free schedules.

    `offerings` is a list of CourseOffering objects with prefetched meetings.
    `existing_entries` are fixed entries (study sessions, exams) the schedule must respect.
    """
    existing_entries = list(existing_entries or [])
    if not offerings:
        return {"schedules": [], "count": 0, "message": "No offerings with scheduled meetings were selected. Asynchronous courses have no fixed times: add personal study sessions to your timetable instead."}
    per_offering = [(o, option_combinations(o)) for o in offerings]
    for o, combos in per_offering:
        if not combos:
            return {"schedules": [], "message": f"{o.course.code} has no scheduled meetings (asynchronous course). Define personal study sessions instead."}

    results = []
    chosen = []

    def as_dict(m):
        return {"day_of_week": m.day_of_week, "start_time": m.start_time, "end_time": m.end_time, "title": f"{m.offering.course.code} {m.get_kind_display()}"}

    def backtrack(index):
        if len(results) >= limit:
            return
        if index == len(per_offering):
            results.append([{"offering_id": o.id, "course_code": o.course.code, "course_title": o.course.title, "meetings": [{
                "id": m.id, "kind": m.kind, "kind_label": m.get_kind_display(), "day_of_week": m.day_of_week,
                "start_time": str(m.start_time), "end_time": str(m.end_time), "location": m.location, "online_url": m.online_url,
            } for m in combo]} for o, combo in chosen])
            return
        offering, combos = per_offering[index]
        for combo in combos:
            new_entries = [as_dict(m) for m in combo]
            current = [as_dict(m) for _, c in chosen for m in c] + existing_entries
            if any(entries_conflict(ne, ce) for ne in new_entries for ce in current):
                continue
            chosen.append((offering, combo))
            backtrack(index + 1)
            chosen.pop()
            if len(results) >= limit:
                return

    backtrack(0)
    return {"schedules": results, "count": len(results), "message": None if results else "No conflict-free schedule exists for this selection."}
