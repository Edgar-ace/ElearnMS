from datetime import date
from decimal import Decimal
from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import Course, Enrollment, Instructor, Lesson, LessonResource, LessonTracker, Payment, Student


@override_settings(
    SECURE_SSL_REDIRECT=False,
    SESSION_COOKIE_SECURE=False,
    CSRF_COOKIE_SECURE=False,
    PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"],
)
class SuperuserMultiRoleAccessTests(TestCase):
    def setUp(self):
        call_command("create_superusers", stdout=StringIO())
        self.User = get_user_model()
        self.admin_user = self.User.objects.get(username="admin")

        self.regular_student = Student.objects.create(
            first_name="Regular",
            last_name="Learner",
            birth_year=date(2003, 5, 10),
            gender="F",
            email="regular.student@example.com",
            contact="0711111111",
        )
        self.regular_student_user = self.User.objects.create_user(
            username="regular_student",
            email="regular.student@example.com",
            password="pass12345",
        )

        self.regular_instructor = Instructor.objects.create(
            first_name="Regular",
            last_name="Teacher",
            email="regular.instructor@example.com",
            gender="M",
            contact="0722222222",
            qualification="MSc IT",
            salary=Decimal("1800000.00"),
        )
        self.regular_instructor_user = self.User.objects.create_user(
            username="regular_instructor",
            email="regular.instructor@example.com",
            password="pass12345",
        )

        self.extra_course = Course.objects.create(
            Instructor_id=self.regular_instructor,
            course_name="Cloud Foundations",
            Category="Tech",
            Status="Active",
            Amount=Decimal("350000.00"),
        )

    def _login_as(self, username, password, role):
        return self.client.post(
            reverse("login"),
            {"username": username, "password": password, "role": role},
            follow=True,
        )

    def test_create_superusers_is_idempotent(self):
        initial_students = Student.objects.count()
        initial_instructors = Instructor.objects.count()
        initial_courses = Course.objects.count()

        call_command("create_superusers", stdout=StringIO())

        self.assertEqual(Student.objects.count(), initial_students)
        self.assertEqual(Instructor.objects.count(), initial_instructors)
        self.assertEqual(Course.objects.count(), initial_courses)
        self.assertTrue(self.admin_user.check_password("admin123"))

    def test_admin_can_login_as_administrator_and_navigate_all_pages(self):
        response = self._login_as("admin", "admin123", "admin")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "SYSTEM OVERVIEW")
        self.assertContains(response, "Signed in as admin (Administrator)")

        for url_name in ("student", "instructor", "course", "enrollment", "payment", "lesson", "lesson_tracker"):
            page = self.client.get(reverse(url_name))
            self.assertEqual(page.status_code, 200, f"Failed on admin page {url_name}")

        student_page = self.client.get(reverse("student"))
        self.assertContains(student_page, "Add Student")
        self.assertContains(student_page, "All Student Records")

    def test_admin_can_login_as_student_and_navigate_student_workflow(self):
        response = self._login_as("admin", "admin123", "student")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "YOUR LEARNING SPACE")
        self.assertContains(response, "Signed in as admin (Student)")

        # Student profile page shows demo student details linked to admin
        details = self.client.get(reverse("student"))
        self.assertEqual(details.status_code, 200)
        self.assertContains(details, "My Student Record")
        self.assertContains(details, "Admin")

        # Cannot view admin-only instructor records or instructor resource manager
        self.assertRedirects(self.client.get(reverse("instructor")), reverse("dashboard"))
        self.assertRedirects(self.client.get(reverse("lesson_resources")), reverse("lesson"))

        # Courses page shows Enroll button and allows enrolling + submitting payment
        course_page = self.client.get(reverse("course"))
        self.assertEqual(course_page.status_code, 200)
        self.assertContains(course_page, "Enroll")
        self.assertNotContains(course_page, "Add Course")

        enroll_resp = self.client.post(
            reverse("enroll_in_course", args=[self.extra_course.pk]),
            follow=True,
        )
        self.assertEqual(enroll_resp.status_code, 200)
        self.assertContains(enroll_resp, "Payment for Cloud Foundations")

        new_enrollment = Enrollment.objects.get(Course_id=self.extra_course)
        pay_resp = self.client.post(
            reverse("pay_enrollment", args=[new_enrollment.pk]),
            {"payment_method": "Mobile Money"},
            follow=True,
        )
        self.assertEqual(pay_resp.status_code, 200)
        self.assertTrue(Payment.objects.filter(Enrollment_id=new_enrollment, status="pending").exists())

        # Lessons page lists active lessons and opening a resource updates progress
        lessons_page = self.client.get(reverse("lesson"))
        self.assertEqual(lessons_page.status_code, 200)
        self.assertContains(lessons_page, "Django Models &amp; Admin")

        second_resource = LessonResource.objects.get(title="Django Deployment Checklist")
        open_resp = self.client.get(reverse("open_lesson_resource", args=[second_resource.pk]))
        self.assertEqual(open_resp.status_code, 302)
        self.assertEqual(open_resp["Location"], second_resource.url)

        tracker_page = self.client.get(reverse("lesson_tracker"))
        self.assertEqual(tracker_page.status_code, 200)
        self.assertContains(tracker_page, "100%")

    def test_admin_can_login_as_instructor_and_navigate_instructor_workflow(self):
        response = self._login_as("admin", "admin123", "instructor")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "INSTRUCTOR WORKSPACE")
        self.assertContains(response, "Signed in as admin (Instructor)")

        # My Details shows instructor record
        details = self.client.get(reverse("student"))
        self.assertEqual(details.status_code, 200)
        self.assertContains(details, "My Instructor Record")
        self.assertContains(details, "MSc Computer Science")

        # Cannot access admin instructor management or student payments
        self.assertRedirects(self.client.get(reverse("instructor")), reverse("dashboard"))
        self.assertRedirects(self.client.get(reverse("payment")), reverse("dashboard"))

        # Enrollments, Lessons, and Lesson Tracker show instructor-scoped data
        enrollment_page = self.client.get(reverse("enrollment"))
        self.assertEqual(enrollment_page.status_code, 200)
        self.assertContains(enrollment_page, "Full-Stack Python &amp; Django")

        lessons_page = self.client.get(reverse("lesson"))
        self.assertEqual(lessons_page.status_code, 200)
        self.assertContains(lessons_page, "Manage Lesson Resources")

        tracker_page = self.client.get(reverse("lesson_tracker"))
        self.assertEqual(tracker_page.status_code, 200)
        self.assertContains(tracker_page, "Your Students' Progress")

        # Can add a resource to own lesson
        own_lesson = Lesson.objects.get(Lesson_title="Django Models & Admin")
        res_resp = self.client.post(
            reverse("lesson_resources"),
            {
                "Lesson_id": own_lesson.pk,
                "title": "Extra Reading",
                "url": "https://docs.djangoproject.com/en/stable/",
            },
            follow=True,
        )
        self.assertEqual(res_resp.status_code, 200)
        self.assertTrue(LessonResource.objects.filter(Lesson_id=own_lesson, title="Extra Reading").exists())

    def test_regular_users_cannot_cross_login_roles_and_logout_resets_session(self):
        bad_admin = self._login_as("regular_student", "pass12345", "admin")
        self.assertContains(bad_admin, "These credentials are not registered for the selected account type.")

        bad_instructor = self._login_as("regular_student", "pass12345", "instructor")
        self.assertContains(bad_instructor, "These credentials are not registered for the selected account type.")

        # Admin logs in as student, then logs out, then logs in as instructor
        self._login_as("admin", "admin123", "student")
        self.assertEqual(self.client.session.get("active_role"), "student")
        self.client.post(reverse("logout"))
        self.assertIsNone(self.client.session.get("active_role"))
        self._login_as("admin", "admin123", "instructor")
        self.assertEqual(self.client.session.get("active_role"), "instructor")
