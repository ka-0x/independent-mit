"""AI Faculty orchestration.

All six agents share one orchestration path with separate prompts, permissions
and context builders. When an external model is configured, replies come from
that model with retrieved course sources. When no model is configured (the
default local-first setup), agents answer in offline knowledge-base mode:
they extract and cite the most relevant course sources and give role-appropriate
study guidance, and they say clearly when they cannot answer.
"""
import math
import re

from django.conf import settings

from integrations.ai_providers.client import AIUnavailable, chat, provider_status
from .models import AgentMessage, AgentSession, AIAgent, KnowledgeSource

STOPWORDS = set("a an the and or but if then else of to in on for with as by at from is are was were be been being this that these those it its you your i me my we our they them their he she his her not no do does did done can could should would will shall may might must have has had how what why when where which who whom about into over under than too very just also more most less least such some any each every all both few many much own same so only own".split())


def _tokens(text):
    return [w for w in re.findall(r"[a-z0-9_+#]+", (text or "").lower()) if w not in STOPWORDS and len(w) > 1]


def _score(query_tokens, text):
    tokens = _tokens(text)
    if not tokens or not query_tokens:
        return 0.0
    counts = {}
    for t in tokens:
        counts[t] = counts.get(t, 0) + 1
    score = 0.0
    for q in set(query_tokens):
        tf = counts.get(q, 0)
        if tf:
            score += 1 + math.log(tf)
    return score


def retrieve_sources(course, query, limit=4):
    """Search course knowledge sources, lectures, readings, syllabus and objectives."""
    query_tokens = _tokens(query)
    candidates = []
    qs = KnowledgeSource.objects.all()
    if course is not None:
        qs = qs.filter(course=course)
    for ks in qs.select_related("course"):
        text = f"{ks.title}\n{ks.content}"
        candidates.append({
            "title": ks.title, "kind": ks.kind, "course": ks.course.code if ks.course else None,
            "reference": ks.source_reference, "text": ks.content, "score": _score(query_tokens, text) * 1.2,
        })
    if course is not None:
        base = [f"Syllabus: {course.syllabus}", f"Objectives: {' '.join(course.learning_objectives or [])}", f"Description: {course.description}"]
        for label, text in zip(["Course syllabus", "Learning objectives", "Course description"], base):
            if text.strip() and not text.endswith(": "):
                candidates.append({"title": f"{course.code} — {label}", "kind": "syllabus", "course": course.code, "reference": course.source_reference, "text": text, "score": _score(query_tokens, text)})
        for lec in course.lectures.all()[:40]:
            text = f"{lec.title}\n{lec.summary}\n{lec.transcript}"
            candidates.append({"title": f"{course.code} Lecture: {lec.title}", "kind": "lecture", "course": course.code, "reference": lec.source_label or "Independent MIT lecture note", "text": text, "score": _score(query_tokens, text)})
        for rd in course.readings.all()[:40]:
            text = f"{rd.title}\n{rd.reference}"
            candidates.append({"title": f"{course.code} Reading: {rd.title}", "kind": "reading", "course": course.code, "reference": rd.reference or rd.get_resource_type_display(), "text": text, "score": _score(query_tokens, text) * 0.8})
    for c in candidates:
        for q in set(query_tokens):
            if q in (c["title"] or "").lower():
                c["score"] += 1.5
    candidates = [c for c in candidates if c["score"] > 0]
    candidates.sort(key=lambda c: -c["score"])
    return candidates[:limit]


def _agent_context(agent, user, course):
    """Collect only the data this agent is permitted to see."""
    from apps.degree_audit.engine import run_audit

    ctx = {}
    perms = set(agent.permissions or [])
    if "degree_audit" in perms:
        audit = run_audit(user)
        ctx["degree_audit_summary"] = {
            "programme": (audit.get("programme") or {}).get("name"),
            "progress_percent": audit["summary"].get("progress_percent"),
            "completed_units": audit["summary"].get("completed_units"),
            "remaining_units": audit["summary"].get("remaining_units"),
            "outstanding": [o["requirement"] for o in audit["summary"].get("outstanding", [])][:12],
            "violations": [v["message"] for v in audit.get("violations", [])][:8],
        }
    if "grades" in perms:
        from apps.assessment.models import Submission
        grades = Submission.objects.filter(student=user, grade__isnull=False).select_related("assessment__course", "grade").order_by("-submitted_at")[:15]
        ctx["recent_grades"] = [
            {"course": g.assessment.course.code, "assessment": g.assessment.title, "percentage": float(g.grade.percentage), "letter": g.grade.letter, "finalized": g.grade.is_finalized}
            for g in grades
        ]
    if "exams" in perms and course is not None:
        from apps.assessment.models import Assessment
        ctx["examinations"] = [
            {"title": a.title, "kind": a.kind, "exam_date": a.exam_date.isoformat() if a.exam_date else None, "time_limit_minutes": a.time_limit_minutes}
            for a in Assessment.objects.filter(course=course, kind__in=["midterm", "final", "quiz", "practical"], published=True)
        ]
    if "enrolments" in perms:
        from apps.learning.models import Enrolment
        ctx["current_courses"] = [e.offering.course.code for e in Enrolment.objects.filter(student=user).select_related("offering__course")]
    return ctx


def _sources_block(sources):
    if not sources:
        return "No matching course sources were found in the knowledge base."
    lines = []
    for i, s in enumerate(sources, 1):
        lines.append(f"[{i}] {s['title']} ({s['reference']}) — course {s['course'] or 'general'}\n{(s['text'] or '')[:1200]}")
    return "\n\n".join(lines)


def _citations(sources):
    return [{"index": i, "title": s["title"], "kind": s["kind"], "course": s["course"], "reference": s["reference"]} for i, s in enumerate(sources, 1)]


def _offline_reply(agent, course, message, sources):
    head = (
        f"**Offline knowledge-base mode.** No external AI model is configured on this server, so I cannot generate a full explanation. "
        f"I can only show the most relevant material from the course knowledge base.\n"
    )
    if not sources:
        return head + "\nI found no matching material for your question" + (f" in {course.code}" if course else "") + ". Add a knowledge source for this topic, or configure an AI provider in `.env` to enable full answers."
    parts = [head]
    if agent.slug == "teaching_assistant":
        parts.append("As your TA, I will not give a full solution. Start by reading the sources below, then try the first step yourself and describe where you get stuck.")
    elif agent.slug == "professor":
        parts.append("As your professor, study the definitions and arguments in these sources before attempting exercises.")
    elif agent.slug == "lab_instructor":
        parts.append("As your laboratory instructor, check the procedure and requirements in these sources before you run or submit code.")
    elif agent.slug == "academic_advisor":
        parts.append("As your academic advisor, base your planning decisions on the facts below.")
    elif agent.slug == "exam_officer":
        parts.append("As examination officer, I can only report examination rules and schedules recorded in the system.")
    elif agent.slug == "grader":
        parts.append("As the grader, I report only the rubric and the recorded grading results.")
    for i, s in enumerate(sources, 1):
        snippet = re.sub(r"\s+", " ", s["text"] or "").strip()
        if len(snippet) > 420:
            snippet = snippet[:420].rsplit(" ", 1)[0] + " …"
        parts.append(f"\n**[{i}] {s['title']}** — {s['reference']}\n> {snippet}")
    parts.append("\nConfigure an AI model in `.env` (`AI_PROVIDER=openai_compatible`, `AI_API_KEY`, `AI_BASE_URL`, `AI_MODEL`) to get full explanations generated from these sources.")
    return "\n".join(parts)


def generate_reply(session, user_text):
    """Produce the agent's reply and store both messages. Returns the assistant message."""
    agent = session.agent
    user = session.user
    course = session.course
    sources = retrieve_sources(course, user_text)
    context = _agent_context(agent, user, course)
    history = list(session.messages.exclude(role="assistant", mode="").order_by("-created_at")[:8])[::-1]
    user_msg = AgentMessage.objects.create(session=session, role=AgentMessage.Role.USER, content=user_text)

    status = provider_status()
    if status["configured"]:
        course_block = f"Course: {course.code} {course.title}. Description: {course.description[:800]}. Objectives: {course.learning_objectives}" if course else "No specific course is selected."
        context_block = f"\n\nAuthorised records for this student:\n{context}" if context else ""
        system = (
            agent.system_prompt
            + "\n\nRules:\n- Use only the course sources and authorised records provided plus general, well-established knowledge.\n"
            "- Cite sources as [1], [2] matching the numbered sources.\n- Never invent official MIT policies, official solutions, official grades or faculty feedback.\n"
            "- Make clear that Independent MIT is independent and not an official MIT programme.\n"
            "- If the sources do not cover the question, say so.\n"
            "- Reply in concise Markdown."
        )
        messages = [{"role": "system", "content": system},
                    {"role": "user", "content": f"{course_block}\n\nCourse sources:\n{_sources_block(sources)}{context_block}\n\nStudent message:\n{user_text}"}]
        for m in history[-6:]:
            messages.append({"role": "assistant" if m.role == "assistant" else "user", "content": m.content[:2000]})
        try:
            result = chat(messages, temperature=agent.temperature, max_tokens=1200)
            reply = AgentMessage.objects.create(session=session, role=AgentMessage.Role.ASSISTANT, content=result["text"], citations=_citations(sources), model_used=result["model"], mode="external-model")
            session.save(update_fields=["updated_at"])
            return reply
        except AIUnavailable as exc:
            text = _offline_reply(agent, course, user_text, sources) + f"\n\n_(The configured model provider failed: {exc}. Falling back to offline knowledge-base mode.)_"
            reply = AgentMessage.objects.create(session=session, role=AgentMessage.Role.ASSISTANT, content=text, citations=_citations(sources), model_used="", mode="offline-kb")
            session.save(update_fields=["updated_at"])
            return reply
    text = _offline_reply(agent, course, user_text, sources)
    reply = AgentMessage.objects.create(session=session, role=AgentMessage.Role.ASSISTANT, content=text, citations=_citations(sources), model_used="", mode="offline-kb")
    session.save(update_fields=["updated_at"])
    return reply
