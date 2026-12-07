"""
Management command: create_superusers
Creates initial superuser accounts and demo Student/Instructor profiles for production deployment.
Superusers automatically get is_staff=True, and can sign in as Administrator, Student, or Instructor.
"""
from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

from lms.models import Course, Enrollment, Instructor, Lesson, LessonResource, LessonTracker, Payment, Student
from lms.roles import DEMO_INSTRUCTOR_EMAIL, DEMO_STUDENT_EMAIL


SUPERUSERS = [
    {
        "username": "admin",
        "password": "admin123",
        "email": "",
    },
]


def ensure_demo_profiles():
    demo_student, _ = Student.objects.get_or_create(
        email=DEMO_STUDENT_EMAIL,
        defaults={
            "first_name": "Admin",
            "last_name": "Student",
            "birth_year": date(2002, 1, 15),
            "gender": "M",
            "contact": "0700000001",
        },
    )
    demo_instructor, _ = Instructor.objects.get_or_create(
        email=DEMO_INSTRUCTOR_EMAIL,
        defaults={
            "first_name": "Admin",
            "last_name": "Instructor",
            "gender": "M",
            "contact": "0700000002",
            "qualification": "MSc Computer Science",
            "salary": Decimal("2500000.00"),
        },
    )
    demo_course, _ = Course.objects.get_or_create(
        Instructor_id=demo_instructor,
        course_name="Full-Stack Python & Django",
        defaults={
            "Category": "Programming",
            "Status": "Active",
            "Amount": Decimal("450000.00"),
        },
    )
    lesson_one, _ = Lesson.objects.get_or_create(
        Course_id=demo_course,
        Lesson_title="Django Models & Admin",
        defaults={"content": ""},
    )
    lesson_two, _ = Lesson.objects.get_or_create(
        Course_id=demo_course,
        Lesson_title="Views, Templates & Deployment",
        defaults={"content": ""},
    )
    LessonResource.objects.get_or_create(
        Lesson_id=lesson_one,
        title="Django Models Guide",
        defaults={"url": "https://docs.djangoproject.com/en/stable/topics/db/models/"},
    )
    LessonResource.objects.get_or_create(
        Lesson_id=lesson_two,
        title="Django Deployment Checklist",
        defaults={"url": "https://docs.djangoproject.com/en/stable/howto/deployment/checklist/"},
    )
    demo_enrollment, created = Enrollment.objects.get_or_create(
        Student_id=demo_student,
        Course_id=demo_course,
        defaults={"progress": 50, "status": "Active"},
    )
    if created or not demo_enrollment.payment_set.exists():
        Payment.objects.create(
            Enrollment_id=demo_enrollment,
            Payment_date=date(2026, 11, 17),
            payment_method="Card",
            Amount=demo_course.Amount,
            status="completed",
        )
    LessonTracker.objects.get_or_create(
        Enrollment_id=demo_enrollment,
        Lesson_id=lesson_one,
        defaults={"status": "Completed"},
    )
    if created and demo_enrollment.progress != 50:
        demo_enrollment.progress = 50
        demo_enrollment.save(update_fields=["progress"])


class Command(BaseCommand):
    help = "Create default superuser accounts and demo student/instructor profiles if missing."

    def handle(self, *args, **options):
        User = get_user_model()
        for data in SUPERUSERS:
            username = data["username"]
            password = data["password"]
            user = User.objects.filter(username=username).first()
            if user is None:
                User.objects.create_superuser(
                    username=username,
                    email=data.get("email", ""),
                    password=password,
                )
                self.stdout.write(self.style.SUCCESS(f"Superuser '{username}' created successfully."))
            else:
                changed_fields = []
                if not user.is_superuser:
                    user.is_superuser = True
                    changed_fields.append("is_superuser")
                if not user.is_staff:
                    user.is_staff = True
                    changed_fields.append("is_staff")
                if not user.is_active:
                    user.is_active = True
                    changed_fields.append("is_active")
                if not user.check_password(password):
                    user.set_password(password)
                    changed_fields.append("password")
                if changed_fields:
                    user.save(update_fields=changed_fields)
                    self.stdout.write(self.style.SUCCESS(f"Superuser '{username}' updated ({', '.join(changed_fields)})."))
                else:
                    self.stdout.write(f"Superuser '{username}' already exists – skipped.")

        ensure_demo_profiles()
        self.stdout.write(self.style.SUCCESS("Demo student and instructor profiles are ready."))