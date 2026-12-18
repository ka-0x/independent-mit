"""Configurable curriculum rules engine for the Degree Audit.

Requirement satisfaction is always computed from rules stored in the database.
Nothing is hard-coded to a specific programme or graduation length.
"""
from collections import OrderedDict
from decimal import Decimal

from apps.catalog.models import CurriculumCourse
from apps.records.models import AcademicRecord


def _dec(value):
    return Decimal(str(value or 0))


def _passes_grade(record, rules):
    min_grade = rules.get("min_grade")
    if min_grade is None:
        return True
    if record.score is None:
        return False
    return _dec(record.score) >= _dec(min_grade)


def _completed_for(student, curriculum_version):
    """Completed records that count. A course satisfies the curriculum only through its rules."""
    records = list(
        AcademicRecord.objects.filter(student=student)
        .select_related("course", "term")
        .order_by("term__start_date", "created_at")
    )
    return records


def detect_prerequisite_violations(student):
    """Find completed/in-progress courses whose prerequisites were not finished earlier."""
    violations = []
    records = list(
        AcademicRecord.objects.filter(student=student)
        .select_related("course", "term")
        .prefetch_related("course__prerequisite_links__prerequisite")
        .order_by("term__start_date", "created_at")
    )
    completed_dates = {}
    for r in records:
        links = r.course.prerequisite_links.all()
        for link in links:
            if link.kind != "prerequisite":
                continue
            prior = [p for p in records if p.course_id == link.prerequisite_id and p.status == "completed"]
            earlier = [p for p in prior if p.term and r.term and p.term.start_date < r.term.start_date]
            if not earlier and r.course_id != link.prerequisite_id:
                violations.append({
                    "course": r.course.code,
                    "course_title": r.course.title,
                    "missing_prerequisite": link.prerequisite.code,
                    "prerequisite_title": link.prerequisite.title,
                    "term": r.term.code if r.term else None,
                    "message": f"{r.course.code} requires {link.prerequisite.code} ({link.prerequisite.title}) before or with {r.course.code}.",
                })
    return violations


def evaluate_requirement(req, completed, in_progress, category_map):
    """Evaluate one DegreeRequirement. Returns a dict describing satisfaction and evidence."""
    codes = list(req.target_course_codes or [])
    completed_by_code = OrderedDict()
    for rec in completed:
        completed_by_code.setdefault(rec.course.code, rec)
    in_progress_by_code = {}
    for rec in in_progress:
        in_progress_by_code.setdefault(rec.course.code, rec)
    rules = req.rules or {}
    min_grade = rules.get("min_grade")

    def passing(rec):
        return rec.status == "completed" and _passes_grade(rec, rules) and (rec.units or 0) > 0

    result = {
        "requirement_code": req.code,
        "label": req.label,
        "kind": req.kind,
        "min_units": float(req.min_units),
        "target_course_codes": codes,
        "satisfied": False,
        "partial": False,
        "earned_units": 0.0,
        "detail": [],
        "notes": [],
    }
    if req.is_placeholder:
        result["notes"].append("UNVERIFIED — REQUIRES ACADEMIC REVIEW. This requirement is a structural placeholder until official curriculum data is entered.")

    if req.kind == "all_courses":
        missing = []
        for code in codes:
            rec = completed_by_code.get(code)
            if rec and passing(rec):
                result["detail"].append({"course": code, "title": rec.course.title, "status": "satisfied", "units": float(rec.units)})
                result["earned_units"] += float(rec.units)
            elif code in in_progress_by_code:
                missing.append(code)
                result["detail"].append({"course": code, "title": in_progress_by_code[code].course.title, "status": "in_progress"})
            else:
                missing.append(code)
                result["detail"].append({"course": code, "status": "outstanding"})
        result["satisfied"] = not missing
        result["outstanding_courses"] = missing

    elif req.kind == "any_course":
        satisfied_codes = [c for c in codes if c in completed_by_code and passing(completed_by_code[c])]
        for code in codes:
            rec = completed_by_code.get(code)
            status = "satisfied" if rec and passing(rec) else ("in_progress" if code in in_progress_by_code else "outstanding")
            result["detail"].append({"course": code, "status": status, "units": float(rec.units) if rec else 0})
        result["earned_units"] = sum(float(completed_by_code[c].units) for c in satisfied_codes)
        result["satisfied"] = len(satisfied_codes) >= max(1, req.min_count)
        result["outstanding_courses"] = [c for c in codes if c not in satisfied_codes]

    elif req.kind == "units_from_set":
        pool = [r for r in completed if passing(r) and (not codes or r.course.code in codes)]
        earned = sum((_dec(r.units) for r in pool), Decimal("0"))
        for r in pool:
            result["detail"].append({"course": r.course.code, "title": r.course.title, "units": float(r.units), "term": r.term.code if r.term else None})
        result["earned_units"] = float(earned)
        result["satisfied"] = earned >= _dec(req.min_units)
        result["partial"] = 0 < earned < _dec(req.min_units)

    elif req.kind == "elective_units":
        allowed_categories = rules.get("categories") or ["free_elective"]
        excluded = set(rules.get("exclude_courses", []))
        pool = []
        for r in completed:
            if not passing(r) or r.course.code in excluded:
                continue
            cats = {category_map.get((r.course_id, c)) for c in (rules.get("curricula") or [])} if rules.get("curricula") else set()
            cat = category_map.get(r.course_id, {}).get("category") if isinstance(category_map.get(r.course_id), dict) else category_map.get(r.course_id)
            if cat in allowed_categories or (not cat and "free_elective" in allowed_categories):
                pool.append(r)
        earned = sum((_dec(r.units) for r in pool), Decimal("0"))
        for r in pool:
            result["detail"].append({"course": r.course.code, "title": r.course.title, "units": float(r.units)})
        result["earned_units"] = float(earned)
        result["satisfied"] = earned >= _dec(req.min_units)
        result["partial"] = 0 < earned < _dec(req.min_units)

    elif req.kind == "total_units":
        pool = [r for r in completed if passing(r)]
        earned = sum((_dec(r.units) for r in pool), Decimal("0"))
        result["earned_units"] = float(earned)
        result["satisfied"] = earned >= _dec(req.min_units)
        result["partial"] = 0 < earned < _dec(req.min_units)
        result["detail"].append({"summary": f"{float(earned):g} of {float(req.min_units):g} units completed"})

    if min_grade is not None:
        result["notes"].append(f"Minimum grade required: {min_grade}%.")
    return result


def run_audit(student, curriculum_version=None):
    from apps.curriculum.models import AcademicProgramme, CurriculumVersion

    profile = getattr(student, "profile", None)
    programme = None
    if curriculum_version is not None:
        programme = curriculum_version.programme
    elif profile and profile.programme_id:
        programme = profile.programme
        curriculum_version = programme.versions.filter(is_active=True).first() or programme.versions.first()
    else:
        curriculum_version = CurriculumVersion.objects.filter(is_active=True).select_related("programme").first()
    if curriculum_version is None:
        return {"programme": None, "curriculum_version": None, "groups": [], "summary": {"message": "No curriculum version is configured."}, "violations": []}
    programme = programme or curriculum_version.programme

    records = _completed_for(student, curriculum_version)
    completed = [r for r in records if r.status == "completed"]
    in_progress = [r for r in records if r.status == "in_progress"]

    links = CurriculumCourse.objects.filter(curriculum_version=curriculum_version)
    category_map = {l.course_id: {"category": l.category, "is_required": l.is_required} for l in links}

    groups_out = []
    total_required_units = Decimal("0")
    total_earned_units = Decimal("0")
    req_total = 0
    req_satisfied = 0
    outstanding = []
    for group in curriculum_version.groups.prefetch_related("requirements").all():
        group_out = {
            "code": group.code, "name": group.name, "category": group.category,
            "category_label": group.get_category_display(), "min_units": float(group.min_units),
            "description": group.description, "requirements": [], "earned_units": 0.0, "satisfied": False,
        }
        for req in group.requirements.all():
            ev = evaluate_requirement(req, completed, in_progress, category_map)
            group_out["requirements"].append(ev)
            group_out["earned_units"] += ev["earned_units"]
            req_total += 1
            req_satisfied += int(ev["satisfied"])
            if not ev["satisfied"]:
                outstanding.append({"group": group.name, "category": group.category, "requirement": req.label, "requirement_code": req.code, "outstanding_courses": ev.get("outstanding_courses", []), "remaining_units": max(0.0, round(ev["min_units"] - ev["earned_units"], 2))})
        group_units_ok = group_out["earned_units"] >= group.min_units if group.min_units else True
        group_reqs_ok = all(r["satisfied"] for r in group_out["requirements"]) if group_out["requirements"] else True
        group_out["satisfied"] = bool(group_units_ok and group_reqs_ok)
        if group.category != "supplementary":
            for req_out in group_out["requirements"]:
                if req_out["kind"] in ("units_from_set", "elective_units", "total_units"):
                    total_required_units += _dec(req_out["min_units"])
                    total_earned_units += min(_dec(req_out["earned_units"]), _dec(req_out["min_units"]))
                else:
                    total_earned_units += _dec(req_out["earned_units"])
            total_required_units += _dec(group.min_units)
        groups_out.append(group_out)

    total_completed_units = sum((_dec(r.units) for r in completed), Decimal("0"))
    progress_pct = round(100 * req_satisfied / req_total, 1) if req_total else 0.0
    return {
        "programme": {"id": programme.id, "code": programme.code, "name": programme.name, "degree_type": programme.degree_type, "source_reference": programme.source_reference},
        "curriculum_version": {"id": curriculum_version.id, "version_code": curriculum_version.version_code, "effective_year": curriculum_version.effective_year, "verification_status": curriculum_version.verification_status},
        "groups": groups_out,
        "summary": {
            "requirements_total": req_total,
            "requirements_satisfied": req_satisfied,
            "progress_percent": progress_pct,
            "completed_units": float(total_completed_units),
            "required_units": float(total_required_units),
            "remaining_units": float(max(Decimal("0"), total_required_units - total_earned_units)),
            "completed_courses": [{"code": r.course.code, "title": r.course.title, "units": float(r.units), "score": float(r.score) if r.score is not None else None, "term": r.term.code if r.term else None, "record_type": r.record_type} for r in completed],
            "in_progress_courses": [{"code": r.course.code, "title": r.course.title, "units": float(r.units), "term": r.term.code if r.term else None} for r in in_progress],
            "outstanding": outstanding,
        },
        "violations": detect_prerequisite_violations(student),
        "available_curriculum_versions": [{"id": v.id, "version_code": v.version_code, "effective_year": v.effective_year, "is_active": v.is_active} for v in AcademicProgramme.objects.get(pk=programme.pk).versions.all()],
    }
