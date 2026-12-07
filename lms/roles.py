from dataclasses import dataclass
from typing import Optional

from .models import Instructor, Student

DEMO_STUDENT_EMAIL = "admin.student@estudy.local"
DEMO_INSTRUCTOR_EMAIL = "admin.instructor@estudy.local"
VALID_ROLES = {"student", "instructor", "admin"}


@dataclass(frozen=True)
class RoleContext:
    role: Optional[str]
    is_admin: bool
    is_student: bool
    is_instructor: bool
    student: Optional[Student]
    instructor: Optional[Instructor]
    label: str


def get_student_for_user(user) -> Optional[Student]:
    if not user or not user.is_authenticated:
        return None
    if user.email:
        match = Student.objects.filter(email__iexact=user.email).first()
        if match:
            return match
    if user.is_superuser:
        return (
            Student.objects.filter(email__iexact=DEMO_STUDENT_EMAIL).first()
            or Student.objects.order_by("pk").first()
        )
    return None


def get_instructor_for_user(user) -> Optional[Instructor]:
    if not user or not user.is_authenticated:
        return None
    if user.email:
        match = Instructor.objects.filter(email__iexact=user.email).first()
        if match:
            return match
    if user.is_superuser:
        return (
            Instructor.objects.filter(email__iexact=DEMO_INSTRUCTOR_EMAIL).first()
            or Instructor.objects.order_by("pk").first()
        )
    return None


def resolve_user_role(request) -> RoleContext:
    user = getattr(request, "user", None)
    if not user or not user.is_authenticated:
        return RoleContext(None, False, False, False, None, None, "")

    session = getattr(request, "session", None)
    active_role = session.get("active_role") if session is not None else None

    if user.is_superuser and active_role in VALID_ROLES:
        if active_role == "student":
            return RoleContext(
                role="student",
                is_admin=False,
                is_student=True,
                is_instructor=False,
                student=get_student_for_user(user),
                instructor=None,
                label="Student",
            )
        if active_role == "instructor":
            return RoleContext(
                role="instructor",
                is_admin=False,
                is_student=False,
                is_instructor=True,
                student=None,
                instructor=get_instructor_for_user(user),
                label="Instructor",
            )
        return RoleContext("admin", True, False, False, None, None, "Administrator")

    if user.is_staff:
        return RoleContext("admin", True, False, False, None, None, "Administrator")

    student_record = get_student_for_user(user)
    if student_record:
        return RoleContext("student", False, True, False, student_record, None, "Student")

    instructor_record = get_instructor_for_user(user)
    if instructor_record:
        return RoleContext("instructor", False, False, True, None, instructor_record, "Instructor")

    return RoleContext("account", False, False, False, None, None, "Account")
