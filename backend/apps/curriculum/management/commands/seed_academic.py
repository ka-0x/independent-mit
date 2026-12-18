"""Seed Independent MIT with academic data and demo accounts.

Usage:
    python manage.py seed_academic               # idempotent: adds what is missing (local use)
    python manage.py seed_academic --reset-demo  # also resets the demo accounts' password
    python manage.py seed_academic --no-demo-users # academic data only; no known demo accounts

Production deployments use --no-demo-users so no account with a publicly
known password is ever created. Academic data stays separate from demo users.

All course and curriculum data is loaded from academic_data/ and is marked
UNVERIFIED — REQUIRES ACADEMIC REVIEW unless the source file says otherwise.
"""
import json
from datetime import date, datetime, time
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.ai_faculty.seed import ensure_agents
from apps.catalog.models import ClassMeeting, Course, CourseOffering, CourseVersion, CurriculumCourse, Prerequisite
from apps.catalog.views import import_catalog_payload
from apps.curriculum.models import (
    AcademicProgramme, AcademicTerm, CurriculumVersion, DegreeRequirement, Department, RequirementGroup,
)
from apps.identity.models import Role, StudentProfile, User

DATA_DIR = settings.PROJECT_ROOT / "academic_data"


class Command(BaseCommand):
    help = "Seed roles, AI agents, academic data, demo accounts and demo course content."

    def add_arguments(self, parser):
        parser.add_argument("--reset-demo", action="store_true", help="Reset the demo account passwords.")
        parser.add_argument("--no-demo-users", action="store_true", help="Do not create the student/faculty/admin demo accounts (use in production).")
        parser.add_argument("--no-content", action="store_true", help="Skip demo LMS/assessment content.")

    @transaction.atomic
    def handle(self, *args, **options):
        self.seed_roles()
        ensure_agents()
        catalog = self.seed_catalog()
        programme, version = self.seed_curriculum()
        # Demo accounts are opt-out. Production runs use --no-demo-users.
        if options["no_demo_users"]:
            accounts = []
            self.stdout.write("Demo accounts skipped (--no-demo-users).")
        else:
            accounts = self.seed_accounts(options["reset_demo"], programme)
        if not options["no_content"]:
            self.seed_content(version, include_demo=not options["no_demo_users"])
        self.stdout.write(self.style.SUCCESS(
            f"Seed complete: {catalog['created']} | programme {programme.code} v{version.version_code} | accounts: {', '.join(accounts) or 'none'}"
        ))

    def seed_roles(self):
        for slug, label in Role.Slug.choices:
            Role.objects.get_or_create(slug=slug, defaults={"name": label, "description": f"{label} role"})

    def seed_catalog(self):
        payload = json.loads((DATA_DIR / "courses" / "sample-catalog.json").read_text())
        result = import_catalog_payload(payload, actor=None)
        if result["errors"]:
            self.stdout.write(self.style.WARNING(f"Catalog import reported: {result['errors']}"))
        return result

    def seed_curriculum(self):
        spec = json.loads((DATA_DIR / "curricula" / "course-6-3.json").read_text())
        p = spec["programme"]
        v = spec["version"]
        programme, _ = AcademicProgramme.objects.update_or_create(code=p["code"], defaults={k: p[k] for k in ("name", "degree_type", "description", "source_reference")})
        version, _ = CurriculumVersion.objects.update_or_create(
            programme=programme, version_code=v["version_code"],
            defaults={"effective_year": v["effective_year"], "notes": v["notes"], "verification_status": v["verification_status"], "is_active": v.get("is_active", True)},
        )
        if v.get("is_active"):
            CurriculumVersion.objects.exclude(pk=version.pk).filter(programme=programme).update(is_active=False)
        for g in spec["groups"]:
            group, _ = RequirementGroup.objects.update_or_create(
                curriculum_version=version, code=g["code"],
                defaults={"name": g["name"], "category": g["category"], "min_units": g["min_units"], "description": g.get("description", ""), "sort_order": g.get("sort_order", 0)},
            )
            for r in g["requirements"]:
                DegreeRequirement.objects.update_or_create(
                    group=group, code=r["code"],
                    defaults={
                        "label": r["label"], "kind": r["kind"], "target_course_codes": r.get("target_course_codes", []),
                        "min_units": r.get("min_units", 0), "min_count": r.get("min_count", 1), "rules": r.get("rules", {}),
                        "sort_order": r.get("sort_order", 0), "is_placeholder": r.get("is_placeholder", False),
                    },
                )
            for code in [c for r in g["requirements"] for c in r.get("target_course_codes", [])]:
                course = Course.objects.filter(code=code).first()
                if course:
                    CurriculumCourse.objects.update_or_create(
                        curriculum_version=version, course=course,
                        defaults={"category": g["category"], "is_required": g["category"] == "mandatory"},
                    )
        return programme, version

    def seed_accounts(self, reset_demo, programme):
        created = []
        specs = [
            ("student", "StudentPass123!", "Student, Independent MIT", ["student"]),
            ("admin", "AdminPass123!", "Administrator", ["administrator"]),
            ("faculty", "FacultyPass123!", "Academic Staff", ["professor", "teaching_assistant", "grader", "laboratory_instructor", "academic_advisor"]),
        ]
        for username, password, name, roles in specs:
            user, was_created = User.objects.get_or_create(username=username, defaults={"display_name": name, "email": f"{username}@independent-mit.local"})
            if was_created or reset_demo:
                user.set_password(password)
                user.display_name = name
                user.save()
            for slug in roles:
                user.roles.add(slug)
            if user.has_role("student"):
                profile, _ = StudentProfile.objects.get_or_create(user=user, defaults={"student_number": f"IMIT-{user.pk:05d}"})
                profile.programme = programme
                term = AcademicTerm.objects.filter(is_current=True).first()
                if term:
                    profile.entry_term = profile.entry_term or term
                profile.save()
            created.append(username)
        return created

    def seed_content(self, version, include_demo=True):
        from apps.ai_faculty.models import KnowledgeSource
        from apps.assessment.models import Assessment, Rubric, RubricCriterion
        from apps.discussions.models import OfficeHourSlot
        from apps.laboratories.models import LabExercise
        from apps.learning.models import CourseModule, CourseAnnouncement, LearningActivity, Lecture, Reading
        from apps.records.models import LearningOutcome

        if CourseModule.objects.exists():
            self.stdout.write("Demo course content already exists — skipping content seed.")
            return

        c101 = Course.objects.get(code="6.101")
        c102 = Course.objects.get(code="6.102")
        c181 = Course.objects.get(code="18.06")
        c191 = Course.objects.get(code="6.191")
        c121 = Course.objects.get(code="6.121")

        # --- Learning outcomes ---
        outcomes = {
            c101: [("LO1", "Recursion: design recursive algorithms and argue termination"), ("LO2", "Data abstraction: choose and justify data representations"), ("LO3", "Efficiency: analyse time and space costs of programs")],
            c102: [("LO1", "Specifications and testing"), ("LO2", "Modular design and refactoring")],
            c121: [("LO1", "Algorithm design techniques and complexity analysis")],
            c181: [("LO1", "Linear algebra: vector spaces, eigenvalues and least squares")],
            c191: [("LO1", "Digital logic and processor execution")],
        }
        for course, rows in outcomes.items():
            for code, desc in rows:
                LearningOutcome.objects.get_or_create(course=course, code=code, defaults={"description": desc})

        # --- 6.101 modules, lectures, readings, activities ---
        m1 = CourseModule.objects.create(course=c101, week_number=1, title="Functional Abstraction", description="Functions as values, higher-order functions, scope and environments.", objectives=["Read and write higher-order functions", "Trace evaluation with environments"])
        m2 = CourseModule.objects.create(course=c101, week_number=2, title="Recursion", description="Recursive problem decomposition, base cases, termination arguments and recursive data.", objectives=["Design recursive algorithms from a specification", "Justify termination with a decreasing measure"])
        m3 = CourseModule.objects.create(course=c101, week_number=3, title="Data Abstraction and Efficiency", description="Abstract data types, asymptotic analysis and common pitfalls.", objectives=["Choose a data representation", "Estimate time and space costs"])

        lectures = [
            (c101, m1, "Lecture 1 — Functions as Values", "Higher-order functions, lambda, closures, and how environments determine what a function can see.", "Closures capture their defining environment. A function returned from another function keeps access to the names in that environment."),
            (c101, m2, "Lecture 2 — Recursion: Structure and Termination", "Defining a recursive function from a specification: base cases, smaller subproblems and a measure that decreases.", "A recursive function is correct when: (1) every base case satisfies the specification, (2) each recursive call is on a strictly smaller instance, and (3) combining results follows the specification. Termination follows from a strictly decreasing non-negative integer measure."),
            (c101, m2, "Lecture 3 — Recursion on Lists and Trees", "Recursive decomposition of lists and binary trees; divide-and-conquer; avoiding repeated work.", "For a binary tree, a structural recursion visits the root, the left subtree and the right subtree. The height of a tree is 1 + max(height(left), height(right)), with height(empty) = 0."),
            (c101, m3, "Lecture 4 — Growth of Functions", "Big-O notation, counting operations, and why two correct programs can differ enormously in cost.", "Big-O describes an upper bound on growth: f(n) is O(g(n)) if there are constants c and n0 such that f(n) <= c*g(n) for all n >= n0. Binary search on a sorted list of n items is O(log n); linear search is O(n)."),
        ]
        for course, module, title, summary, transcript in lectures:
            Lecture.objects.get_or_create(course=course, title=title, defaults={"module": module, "summary": summary, "transcript": transcript, "notes_url": "", "source_label": "Independent MIT lecture note"})

        readings = [
            (c101, m1, "Course notes: Functions and environments (Independent MIT)", "notes", "Independent MIT course notes, Week 1", True),
            (c101, m2, "Course notes: Recursion and termination (Independent MIT)", "notes", "Independent MIT course notes, Week 2", True),
            (c101, m2, "Practice set: Recursive list functions (Independent MIT)", "notes", "Independent MIT practice set, Week 2", False),
            (c101, m3, "Course notes: Asymptotic analysis (Independent MIT)", "notes", "Independent MIT course notes, Week 3", True),
        ]
        for course, module, title, rtype, ref, required in readings:
            Reading.objects.get_or_create(course=course, title=title, defaults={"module": module, "resource_type": rtype, "reference": ref, "required": required})

        activities = [
            (c101, m1, "lecture", "Watch Lecture 1 — Functions as Values", 45),
            (c101, m1, "reading", "Read: Functions and environments", 40),
            (c101, m1, "practice", "Practice: write three higher-order functions", 30),
            (c101, m2, "lecture", "Watch Lecture 2 — Recursion: Structure and Termination", 50),
            (c101, m2, "reading", "Read: Recursion and termination", 45),
            (c101, m2, "recitation", "Recitation 1: tracing recursive calls", 50),
            (c101, m2, "practice", "Practice: recursive list functions", 40),
            (c101, m2, "assignment", "Problem Set 1: Recursion and Iteration", 120),
            (c101, m2, "assignment", "Programming Assignment 1: Recursive Descent Calculator", 180),
            (c101, m3, "lecture", "Watch Lecture 4 — Growth of Functions", 45),
            (c101, m3, "reading", "Read: Asymptotic analysis", 40),
            (c101, m3, "practice", "Practice: compare growth rates", 30),
        ]
        order = 0
        for course, module, kind, title, mins in activities:
            order += 1
            LearningActivity.objects.get_or_create(course=course, title=title, defaults={"module": module, "kind": kind, "estimated_minutes": mins, "order": order})

        # --- 6.102 and 18.06 minimal modules ---
        m102 = CourseModule.objects.create(course=c102, week_number=1, title="Specifications and Testing", description="Writing precise specifications and testing against them.", objectives=["Write a specification", "Design test cases that target boundaries"])
        Lecture.objects.get_or_create(course=c102, title="Lecture 1 — Specifications", defaults={"module": m102, "summary": "Preconditions, postconditions and contracts.", "transcript": "A specification states what a function must do, not how. A precondition states what must be true of the inputs; a postcondition states what must be true of the output when the precondition holds. Tests check the implementation against the specification on chosen inputs."})
        LearningActivity.objects.get_or_create(course=c102, title="Watch Lecture 1 — Specifications", defaults={"module": m102, "kind": "lecture", "estimated_minutes": 45, "order": 1})
        m186 = CourseModule.objects.create(course=c181, week_number=1, title="Systems of Linear Equations", description="Gaussian elimination and the geometry of linear systems.", objectives=["Solve linear systems by elimination"])
        Lecture.objects.get_or_create(course=c181, title="Lecture 1 — Elimination and Matrices", defaults={"module": m186, "summary": "Elimination as a systematic method for solving linear systems.", "transcript": "Gaussian elimination applies row operations to a matrix until it is in row-echelon form. The number of pivots equals the rank; a square system has a unique solution exactly when its rank equals the number of unknowns."})
        LearningActivity.objects.get_or_create(course=c181, title="Watch Lecture 1 — Elimination and Matrices", defaults={"module": m186, "kind": "lecture", "estimated_minutes": 45, "order": 1})

        CourseAnnouncement.objects.create(course=c101, title="Welcome to 6.101 (Independent MIT)", body="This workspace holds original Independent MIT study material for 6.101. All content is UNVERIFIED for official MIT alignment. Start with Week 1, then submit Problem Set 1.", author_name="Course Professor Agent")
        CourseAnnouncement.objects.create(course=c101, title="How programming assignments are graded", body="Programming assignments run against automated tests in an isolated sandbox. Your grade is AI-assisted (automated tests + rubric heuristics), is labelled as such, and can be reviewed. It is not an official MIT grade.", author_name="Assessment Grader Agent")

        # --- Knowledge sources (original content, citable by AI agents) ---
        ks = [
            (c101, "6.101 Course Policy (Independent MIT)", "policy", "Assessment policy for this Independent MIT workspace. Problem sets may be submitted as PDF or text. Programming assignments run against automated tests in a sandbox. Grades from automated or AI-assisted grading are marked AI-assisted and are not final until finalized. Any grade can be reviewed by submitting a grade review. All grades are independent results, not official MIT grades. Late submissions are accepted with the penalty shown on the assessment.", "Original Independent MIT policy"),
            (c101, "Recursion: definition, base cases and termination", "lecture", "A recursive function calls itself on a smaller subproblem. Three obligations: base cases satisfy the specification; each recursive call is on a strictly smaller instance; the combination step matches the specification. Termination is proved by giving a well-founded measure that strictly decreases on every recursive call. Common errors: missing or unreachable base cases, failure to shrink the input, and repeated recomputation of the same subproblem (which is what memoisation addresses).", "Independent MIT lecture note — Week 2"),
            (c101, "Big-O and growth of functions", "notes", "Big-O: f(n) is O(g(n)) if there are constants c > 0 and n0 such that f(n) <= c*g(n) for all n >= n0. Constants and lower-order terms are ignored. Linear search is O(n); binary search on a sorted list is O(log n) because each comparison halves the search space. Nested loops over n items are typically O(n^2). Recursion that branches into two subproblems of size n/2 with linear work per call is O(n log n).", "Independent MIT lecture note — Week 3"),
            (c101, "Data abstraction and choosing representations", "notes", "An abstract data type is defined by its operations and their specifications, not by its representation. A dictionary maps keys to values with expected O(1) lookup, insertion and deletion using hashing. A list supports O(1) index access but O(n) membership testing. Choose a representation that makes the common operation cheap, and keep the representation private behind constructor and selector functions.", "Independent MIT lecture note — Week 3"),
            (c101, "Debugging and testing method", "notes", "Debugging method: reproduce the failure with a small input; state what you expected; find the first point where the actual behaviour differs from the expectation; form a hypothesis; change one thing; re-run the failing case and the other tests. Tests should cover normal cases, boundary cases (empty input, one element, maximum size) and invalid input.", "Independent MIT laboratory note"),
            (c102, "Specifications, preconditions and postconditions", "notes", "A specification states what a function must do. A precondition states what must be true of the inputs. A postcondition states what must be true of the output when the precondition holds. Tests are chosen to exercise the postcondition, especially at boundaries.", "Independent MIT lecture note"),
            (c181, "Gaussian elimination and rank", "notes", "Gaussian elimination uses row operations to reach row-echelon form. The number of pivots is the rank of the matrix. A square linear system has a unique solution exactly when the rank equals the number of unknowns; otherwise it has no solution or infinitely many.", "Independent MIT lecture note"),
        ]
        for course, title, kind, content, ref in ks:
            KnowledgeSource.objects.get_or_create(course=course, title=title, defaults={"kind": kind, "content": content, "source_reference": ref})

        # --- Rubrics and assessments for 6.101 ---
        r_prog = Rubric.objects.create(course=c101, title="Programming Assignment Rubric (Independent MIT)", description="Weighted criteria for programming assignments. Correctness is measured by automated tests; quality criteria are measured by explicit heuristics.")
        RubricCriterion.objects.bulk_create([
            RubricCriterion(rubric=r_prog, name="Correctness (automated tests)", kind="correctness", description="Proportion of automated tests passed.", max_points=60, weight=60, sort_order=1),
            RubricCriterion(rubric=r_prog, name="Edge-case handling", kind="edge_cases", description="Hidden edge-case tests passed.", max_points=15, weight=15, sort_order=2),
            RubricCriterion(rubric=r_prog, name="Code quality", kind="code_quality", description="Structure, documentation, readable line lengths.", max_points=15, weight=15, sort_order=3),
            RubricCriterion(rubric=r_prog, name="Efficiency", kind="efficiency", description="All tests finish within the time limit.", max_points=10, weight=10, sort_order=4),
        ])
        r_proof = Rubric.objects.create(course=c101, title="Proof and Problem-Set Rubric (Independent MIT)", description="Criteria for mathematical writing: correctness, reasoning, methodology, completeness.")
        RubricCriterion.objects.bulk_create([
            RubricCriterion(rubric=r_proof, name="Correctness of result", kind="correctness", description="Final answer or claim is correct.", max_points=40, weight=40, sort_order=1),
            RubricCriterion(rubric=r_proof, name="Reasoning and justification", kind="reasoning", description="Every step is justified; induction or termination argument is complete.", max_points=30, weight=30, sort_order=2),
            RubricCriterion(rubric=r_proof, name="Methodology", kind="methodology", description="Appropriate proof or problem-solving strategy is chosen.", max_points=15, weight=15, sort_order=3),
            RubricCriterion(rubric=r_proof, name="Completeness", kind="completeness", description="All parts are answered; base cases and edge cases handled.", max_points=15, weight=15, sort_order=4),
        ])

        now = timezone.now()
        from datetime import timedelta
        base = now + timedelta(days=3)
        Assessment.objects.create(
            course=c101, module=m2, title="Programming Assignment 1: Recursive Descent Calculator", kind="programming",
            description="Implement a recursive evaluator for arithmetic expressions with +, -, *, parentheses and integers.",
            instructions="Write a Python module that reads one expression per line from standard input and prints its integer value. Division is not required. Use recursion to parse expressions.\nExample: input '2 + 3 * (4 - 1)' must print 11.",
            max_points=100, due_at=base + timedelta(days=7), max_attempts=5, submission_types=["code"], rubric=r_prog,
            language="python", starter_code="def evaluate(expr: str) -> int:\n    # TODO: implement recursive descent parser\n    raise NotImplementedError\n",
            test_cases=[
                {"name": "Simple addition", "stdin": "2 + 3\n", "expected": "5", "comparison": "exact"},
                {"name": "Operator precedence", "stdin": "2 + 3 * 4\n", "expected": "14", "comparison": "exact"},
                {"name": "Parentheses", "stdin": "2 + 3 * (4 - 1)\n", "expected": "11", "comparison": "exact"},
                {"name": "Hidden: nested subtraction", "stdin": "10 - (2 - (3 - 1))\n", "expected": "10", "comparison": "exact", "hidden": True},
                {"name": "Hidden: long chain", "stdin": "1 + 2 * 3 + 4 * (5 - 1)\n", "expected": "23", "comparison": "exact", "hidden": True},
            ],
            created_by=User.objects.filter(username="faculty").first(),
        )
        Assessment.objects.create(
            course=c101, module=m2, title="Problem Set 1: Recursion, Termination and Big-O", kind="proof",
            description="Mathematical and written exercises on recursion, termination and asymptotic growth.",
            instructions="Answer all three questions. For proofs, state the claim, the proof strategy, and justify every step.\n1. Prove by induction that sum_{i=1..n} i = n(n+1)/2.\n2. Give a recursive function that computes the height of a binary tree and prove it terminates.\n3. Show that binary search on a sorted list of n items is O(log n).",
            max_points=100, due_at=base + timedelta(days=4), max_attempts=3, submission_types=["pdf", "text"], rubric=r_proof,
            created_by=User.objects.filter(username="faculty").first(),
        )
        Assessment.objects.create(
            course=c101, module=m2, title="Midterm Examination (Independent Mock)", kind="midterm",
            description="Timed written examination covering Weeks 1-3.",
            instructions="Closed book, 90 minutes, one attempt. Answer in the text box. This is an independent practice examination, not an official MIT examination.",
            max_points=100, due_at=base + timedelta(days=14), exam_date=None, time_limit_minutes=90, max_attempts=1,
            submission_types=["text"], rubric=r_proof, created_by=User.objects.filter(username="faculty").first(),
        )
        Assessment.objects.create(
            course=c102, module=m102, title="Programming Assignment 1: Specification and Tests", kind="programming",
            description="Write a specification and tests for a small library.", instructions="Submit Python source code for a function that returns the median of a list.", max_points=100,
            due_at=base + timedelta(days=10), submission_types=["code"], language="python",
            test_cases=[{"name": "odd length", "stdin": "import sys\nprint(median([3,1,2]))\n", "expected": "2"}],
            created_by=User.objects.filter(username="faculty").first(),
        )

        # --- Laboratory exercises ---
        lab_owner = User.objects.filter(username="faculty").first()
        labs = [
            (c101, "Laboratory 1: Python warm-up — factorial and fibonacci", "python", "Implement `factorial(n)` and `fib(n)` (iterative or recursive). Read n from stdin and print `factorial(n) fib(n)` separated by a space.", "def factorial(n):\n    pass\n\ndef fib(n):\n    pass\n\nimport sys\nn = int(sys.stdin.readline())\nprint(factorial(n), fib(n))\n", [
                {"name": "n = 0", "stdin": "0\n", "expected": "1 0"},
                {"name": "n = 5", "stdin": "5\n", "expected": "120 5"},
                {"name": "n = 10", "stdin": "10\n", "expected": "3628800 55"},
                {"name": "Hidden: n = 20", "stdin": "20\n", "expected": "2432902008176640000 6765", "hidden": True},
            ], "exercise", ""),
            (c101, "Laboratory 2: C — pointer swap and sum", "c", "Write a C program that reads n integers and prints their sum, then prints the values of a and b after calling `void swap(int*, int*)`. Output the sum.", "#include <stdio.h>\n\nint main(void) {\n    /* TODO: read n, then n integers, print their sum */\n    return 0;\n}\n", [
                {"name": "Sum of 3 numbers", "stdin": "3\n1 2 3\n", "expected": "6"},
                {"name": "Hidden: negatives", "stdin": "4\n-5 10 -2 1\n", "expected": "4", "hidden": True},
            ], "exercise", ""),
            (c101, "Laboratory 3: C++ — vector statistics", "cpp", "Write a C++ program that reads n integers into a std::vector, then prints the minimum, maximum and sum separated by spaces.", "#include <iostream>\n#include <vector>\n\nint main() {\n    // TODO\n    return 0;\n}\n", [
                {"name": "Basic statistics", "stdin": "5\n3 9 1 7 4\n", "expected": "1 9 24"},
                {"name": "Hidden: one element", "stdin": "1\n42\n", "expected": "42 42 42", "hidden": True},
            ], "exercise", "Compile and run in the sandbox with g++ (C++20)."),
            (c191, "Laboratory 4 (Simulation): RISC-V — integer addition", "riscv", "Simulated embedded laboratory. Write a RISC-V program that computes 17 + 25 and stores the result in register a0, then exits with the ecall 93 convention. Requires the riscv64-linux-gnu-gcc and qemu-riscv64 toolchain; this exercise reports that the toolchain is unavailable if it is not installed.", ".globl main\nmain:\n    # TODO: a0 = 17 + 25; exit\n", [], "simulation", "Simulation-based practical work: use when no physical ESP32-C3 board or RISC-V toolchain is available. The platform reports toolchain availability in Lab Settings."),
        ]
        for course, title, lang, instructions, starter, tests, kind, note in labs:
            LabExercise.objects.get_or_create(course=course, title=title, defaults={"instructions": instructions, "language": lang, "starter_code": starter, "test_cases": tests, "kind": kind, "hardware_note": note, "created_by": lab_owner, "description": "Independent MIT laboratory exercise."})

        # --- Office hours ---
        OfficeHourSlot.objects.get_or_create(course=c101, day_of_week=2, start_time=time(16, 0), defaults={"end_time": time(17, 30), "host_name": "Teaching Assistant Agent", "host_agent_slug": "teaching_assistant", "location": "Online — Independent MIT room", "mode": "online", "capacity": 4, "notes": "Bring attempted work and specific questions."})
        OfficeHourSlot.objects.get_or_create(course=c101, day_of_week=4, start_time=time(15, 0), defaults={"end_time": time(16, 0), "host_name": "Course Professor Agent", "host_agent_slug": "professor", "location": "Building 34, Room 101", "mode": "in_person", "capacity": 6, "notes": "Conceptual questions about lectures and readings."})
        OfficeHourSlot.objects.get_or_create(course=c181, day_of_week=1, start_time=time(16, 0), defaults={"end_time": time(17, 0), "host_name": "Teaching Assistant Agent", "host_agent_slug": "teaching_assistant", "location": "Online — Independent MIT room", "mode": "online", "capacity": 4})

        # --- Demo discussion thread (only when demo users are present) ---
        from apps.discussions.models import DiscussionMessage, DiscussionThread
        student = User.objects.filter(username="student").first() if include_demo else None
        if student:
            t = DiscussionThread.objects.create(course=c101, author=student, title="How do I prove that a recursive function terminates?", body="In Problem Set 1 question 2, I need to prove termination of a recursive tree-height function. What is the structure of a termination argument?", category="assignment", linked_item="Problem Set 1: Recursion, Termination and Big-O")
            DiscussionMessage.objects.create(thread=t, author=student, author_name=student.display_name, body="I think I need a measure that decreases, but I am not sure how to state it formally.")
