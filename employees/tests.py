import json
from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from .models import Attendance, Department, Employee


class EmployeeDirectoryTests(TestCase):
    def setUp(self) -> None:
        self.department = Department.objects.create(
            name="Design",
            description="Product and brand design.",
        )
        self.engineering = Department.objects.create(name="Engineering")
        self.employee = Employee.objects.create(
            name="Olivia Rhye",
            email="olivia@example.com",
            department=self.department,
            role="Product Designer",
            status=Employee.Status.ACTIVE,
            salary="92000.00",
            join_date=date(2022, 3, 14),
        )
        self.user = get_user_model().objects.create_user(
            username="teamadmin",
            email="admin@example.com",
            password="Secure-test-passphrase-47!",
        )
        self.client.force_login(self.user)

    def test_directory_renders(self) -> None:
        response = self.client.get(reverse("employee-directory"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Employees")
        self.assertContains(response, "Change department")
        self.assertContains(response, 'id="move-department-dialog"')

    def test_departments_page_renders_for_authenticated_users(self) -> None:
        response = self.client.get(reverse("departments-page"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Departments")

    def test_attendance_page_renders(self) -> None:
        response = self.client.get(reverse("attendance-page"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Present")
        self.assertContains(response, "Absent")
        self.assertContains(response, "Leave")

    def test_reports_page_renders_with_department_filter(self) -> None:
        response = self.client.get(reverse("reports-page"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Daily attendance")
        self.assertContains(response, "Design")

    def test_authenticated_pages_show_a_post_logout_button(self) -> None:
        for page_name in (
            "employee-directory",
            "departments-page",
            "attendance-page",
            "reports-page",
        ):
            with self.subTest(page=page_name):
                response = self.client.get(reverse(page_name))
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, 'action="/accounts/logout/"')
                self.assertContains(response, "Log out")

    def test_employee_api_lists_records_and_filters(self) -> None:
        response = self.client.get(reverse("employee-collection"), {"search": "design"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()[0]["id"], self.employee.pk)

    def test_employee_api_creates_updates_and_deletes_record(self) -> None:
        payload = {
            "name": "Alex Morgan",
            "email": "alex@example.com",
            "departmentId": self.engineering.pk,
            "role": "Developer",
            "status": "Active",
            "salary": 85000.5,
            "joinDate": "2024-01-15",
        }
        created = self.client.post(
            reverse("employee-collection"),
            data=json.dumps(payload),
            content_type="application/json",
        )
        self.assertEqual(created.status_code, 201)
        self.assertIsInstance(created.json()["salary"], float)
        self.assertEqual(created.json()["salary"], 85000.5)
        self.assertEqual(Employee.objects.get(pk=created.json()["id"]).salary, Decimal("85000.50"))
        employee_id = created.json()["id"]

        payload["role"] = "Senior Developer"
        updated = self.client.put(
            reverse("employee-detail", args=[employee_id]),
            data=json.dumps(payload),
            content_type="application/json",
        )
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.json()["role"], "Senior Developer")

        deleted = self.client.delete(reverse("employee-detail", args=[employee_id]))
        self.assertEqual(deleted.status_code, 204)
        self.assertFalse(Employee.objects.filter(pk=employee_id).exists())

    def test_employee_api_rejects_invalid_email(self) -> None:
        response = self.client.post(
            reverse("employee-collection"),
            data=json.dumps({
                "name": "Invalid Email",
                "email": "not-an-email",
                "department": "Design",
                "role": "Designer",
                "status": "Active",
                "salary": 50000,
                "joinDate": "2024-01-15",
            }),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("email", response.json()["errors"])

    def test_employee_api_rejects_negative_salary(self) -> None:
        response = self.client.post(
            reverse("employee-collection"),
            data=json.dumps({
                "name": "Negative Salary",
                "email": "negative@example.com",
                "departmentId": self.department.pk,
                "role": "Designer",
                "status": "Active",
                "salary": -1,
                "joinDate": "2024-01-15",
            }),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("salary", response.json()["errors"])

    def test_employee_api_requires_salary_as_a_json_number(self) -> None:
        response = self.client.post(
            reverse("employee-collection"),
            data=json.dumps({
                "name": "String Salary",
                "email": "string-salary@example.com",
                "departmentId": self.department.pk,
                "role": "Designer",
                "status": "Active",
                "salary": "50000",
                "joinDate": "2024-01-15",
            }),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("Salary must be provided as a number.", response.json()["errors"]["salary"])

    def test_api_requires_csrf_token_for_mutations(self) -> None:
        client = Client(enforce_csrf_checks=True)
        page = client.get(reverse("employee-directory"))
        self.assertEqual(page.status_code, 302)
        login_page = client.get(reverse("login"))
        self.assertEqual(login_page.status_code, 200)
        self.assertIsNotNone(client.cookies.get("csrftoken"))

    def test_employee_api_returns_json_for_missing_employee(self) -> None:
        response = self.client.get(reverse("employee-detail", args=[99999]))
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json(), {"error": "Employee not found."})

    def test_department_api_lists_counts_and_creates_updates_and_deletes(self) -> None:
        listed = self.client.get(reverse("department-collection"))
        self.assertEqual(listed.status_code, 200)
        design = next(item for item in listed.json() if item["id"] == self.department.pk)
        self.assertEqual(design["employeeCount"], 1)
        self.assertEqual(design["activeCount"], 1)

        payload = {"name": "People Operations", "description": "Hiring and support."}
        created = self.client.post(
            reverse("department-collection"),
            data=json.dumps(payload),
            content_type="application/json",
        )
        self.assertEqual(created.status_code, 201)
        department_id = created.json()["id"]

        payload["description"] = "People and culture."
        updated = self.client.put(
            reverse("department-detail", args=[department_id]),
            data=json.dumps(payload),
            content_type="application/json",
        )
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.json()["description"], "People and culture.")

        deleted = self.client.delete(reverse("department-detail", args=[department_id]))
        self.assertEqual(deleted.status_code, 204)
        self.assertFalse(Department.objects.filter(pk=department_id).exists())

    def test_sales_it_and_bpo_departments_are_available_by_default(self) -> None:
        names = set(Department.objects.values_list("name", flat=True))

        self.assertTrue({"Sales", "IT", "BPO"}.issubset(names))

    def test_department_with_employees_cannot_be_deleted(self) -> None:
        response = self.client.delete(reverse("department-detail", args=[self.department.pk]))
        self.assertEqual(response.status_code, 409)
        self.assertTrue(Department.objects.filter(pk=self.department.pk).exists())

    def test_department_api_rejects_case_insensitive_duplicate_names(self) -> None:
        response = self.client.post(
            reverse("department-collection"),
            data=json.dumps({"name": "design", "description": ""}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("name", response.json()["errors"])

    def test_employee_department_can_be_changed_to_another_department(self) -> None:
        payload = {
            "name": self.employee.name,
            "email": self.employee.email,
            "departmentId": self.engineering.pk,
            "role": self.employee.role,
            "status": self.employee.status,
            "salary": float(self.employee.salary),
            "joinDate": self.employee.join_date.isoformat(),
        }
        response = self.client.put(
            reverse("employee-detail", args=[self.employee.pk]),
            data=json.dumps(payload),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["department"], "Engineering")
        self.assertEqual(response.json()["departmentId"], self.engineering.pk)

    def test_employee_department_patch_changes_only_the_department(self) -> None:
        response = self.client.patch(
            reverse("employee-department-update", args=[self.employee.pk]),
            data=json.dumps({"departmentId": self.engineering.pk}),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["department"], "Engineering")
        self.assertEqual(response.json()["departmentId"], self.engineering.pk)
        self.employee.refresh_from_db()
        self.assertEqual(self.employee.department, self.engineering)
        self.assertEqual(self.employee.salary, Decimal("92000.00"))
        self.assertEqual(self.employee.email, "olivia@example.com")

    def test_employee_department_patch_rejects_missing_or_invalid_departments(self) -> None:
        url = reverse("employee-department-update", args=[self.employee.pk])
        for payload in ({}, {"departmentId": True}, {"departmentId": "invalid"}):
            with self.subTest(payload=payload):
                response = self.client.patch(
                    url,
                    data=json.dumps(payload),
                    content_type="application/json",
                )
                self.assertEqual(response.status_code, 400)
                self.assertEqual(response.json(), {"error": "Choose a valid department."})

        response = self.client.patch(
            url,
            data=json.dumps({"departmentId": 99999}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json(), {"error": "Department not found."})
        self.employee.refresh_from_db()
        self.assertEqual(self.employee.department, self.department)

    def test_employee_department_patch_requires_authentication(self) -> None:
        self.client.logout()

        response = self.client.patch(
            reverse("employee-department-update", args=[self.employee.pk]),
            data=json.dumps({"departmentId": self.engineering.pk}),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json(), {"error": "Authentication required."})

    def test_attendance_can_be_marked_updated_and_cleared_per_date(self) -> None:
        attendance_date = "2026-08-12"
        listed = self.client.get(reverse("attendance-collection"), {"date": attendance_date})
        self.assertEqual(listed.status_code, 200)
        self.assertEqual(listed.json()["summary"]["unmarked"], 1)
        self.assertEqual(listed.json()["employees"][0]["status"], "Not marked")

        payload = {"date": attendance_date, "status": Attendance.Status.PRESENT}
        for status in (Attendance.Status.PRESENT, Attendance.Status.ABSENT, Attendance.Status.LEAVE):
            payload["status"] = status
            response = self.client.put(
                reverse("attendance-update", args=[self.employee.pk]),
                data=json.dumps(payload),
                content_type="application/json",
            )
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()["status"], status)

        self.assertEqual(Attendance.objects.filter(employee=self.employee).count(), 1)
        summary = self.client.get(reverse("attendance-collection"), {"date": attendance_date}).json()["summary"]
        self.assertEqual(summary["leave"], 1)
        self.assertEqual(summary["unmarked"], 0)

        cleared = self.client.put(
            reverse("attendance-update", args=[self.employee.pk]),
            data=json.dumps({"date": attendance_date, "status": "Not marked"}),
            content_type="application/json",
        )
        self.assertEqual(cleared.status_code, 200)
        self.assertEqual(cleared.json()["status"], "Not marked")
        self.assertFalse(Attendance.objects.filter(employee=self.employee).exists())
        other_day = self.client.get(
            reverse("attendance-collection"),
            {"date": "2026-08-13"},
        ).json()
        self.assertEqual(other_day["summary"]["unmarked"], 1)

    def test_attendance_rejects_bad_date_and_status(self) -> None:
        invalid_date = self.client.get(
            reverse("attendance-collection"),
            {"date": "not-a-date"},
        )
        self.assertEqual(invalid_date.status_code, 400)
        invalid_status = self.client.put(
            reverse("attendance-update", args=[self.employee.pk]),
            data=json.dumps({"date": "2026-08-12", "status": "Holiday"}),
            content_type="application/json",
        )
        self.assertEqual(invalid_status.status_code, 400)
        before_join_date = self.client.put(
            reverse("attendance-update", args=[self.employee.pk]),
            data=json.dumps({"date": "2021-08-12", "status": Attendance.Status.PRESENT}),
            content_type="application/json",
        )
        self.assertEqual(before_join_date.status_code, 400)

    def test_inactive_employees_cannot_be_marked_for_attendance(self) -> None:
        inactive = Employee.objects.create(
            name="Inactive Member",
            email="inactive@example.com",
            department=self.department,
            role="Former Designer",
            status=Employee.Status.INACTIVE,
            salary="0",
            join_date=date(2020, 1, 1),
        )
        response = self.client.put(
            reverse("attendance-update", args=[inactive.pk]),
            data=json.dumps({"date": "2026-08-12", "status": Attendance.Status.PRESENT}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertFalse(Attendance.objects.filter(employee=inactive).exists())

    def test_attendance_report_aggregates_date_and_department_totals(self) -> None:
        Attendance.objects.create(
            employee=self.employee,
            date=date(2026, 8, 12),
            status=Attendance.Status.PRESENT,
        )
        Attendance.objects.create(
            employee=self.employee,
            date=date(2026, 8, 14),
            status=Attendance.Status.LEAVE,
        )
        response = self.client.get(reverse("attendance-report"), {
            "from": "2026-08-12",
            "to": "2026-08-14",
            "department": self.department.pk,
        })
        self.assertEqual(response.status_code, 200)
        result = response.json()
        self.assertEqual(result["summary"]["employeeCount"], 1)
        self.assertEqual(result["summary"]["present"], 1)
        self.assertEqual(result["summary"]["leave"], 1)
        self.assertEqual(result["summary"]["presentRate"], 50)
        self.assertEqual(len(result["daily"]), 3)
        self.assertEqual(result["daily"][1]["totalMarks"], 0)
        self.assertEqual(result["departments"][0]["name"], "Design")
        self.assertEqual(result["employees"][0]["totalMarks"], 2)

    def test_attendance_report_rejects_reversed_and_oversized_ranges(self) -> None:
        reversed_range = self.client.get(reverse("attendance-report"), {
            "from": "2026-08-14",
            "to": "2026-08-12",
        })
        self.assertEqual(reversed_range.status_code, 400)
        oversized_range = self.client.get(reverse("attendance-report"), {
            "from": "2025-01-01",
            "to": "2026-01-02",
        })
        self.assertEqual(oversized_range.status_code, 400)

    def test_dashboard_redirects_anonymous_users_to_login(self) -> None:
        self.client.logout()
        response = self.client.get(reverse("employee-directory"))
        self.assertRedirects(response, f"{reverse('login')}?next={reverse('employee-directory')}")

    def test_employee_api_returns_401_to_anonymous_users(self) -> None:
        self.client.logout()
        response = self.client.get(reverse("employee-collection"))
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json(), {"error": "Authentication required."})

    def test_attendance_page_redirects_anonymous_users_to_login(self) -> None:
        self.client.logout()
        response = self.client.get(reverse("attendance-page"))
        self.assertRedirects(response, f"{reverse('login')}?next={reverse('attendance-page')}")

    def test_registration_creates_user_and_signs_them_in(self) -> None:
        self.client.logout()
        response = self.client.post(reverse("register"), {
            "username": "newmember",
            "email": "newmember@example.com",
            "password1": "Strong-test-passphrase-82!",
            "password2": "Strong-test-passphrase-82!",
        })
        self.assertRedirects(response, reverse("employee-directory"))
        self.assertTrue(self.client.session.get("_auth_user_id"))
        self.assertTrue(get_user_model().objects.filter(username="newmember").exists())

    def test_login_and_post_logout(self) -> None:
        self.client.logout()
        response = self.client.post(reverse("login"), {
            "username": self.user.username,
            "password": "Secure-test-passphrase-47!",
        })
        self.assertRedirects(response, reverse("employee-directory"))
        logout_response = self.client.post(reverse("logout"))
        self.assertRedirects(logout_response, reverse("login"))

    def test_registration_rejects_duplicate_email(self) -> None:
        self.client.logout()
        response = self.client.post(reverse("register"), {
            "username": "anothermember",
            "email": self.user.email,
            "password1": "Strong-test-passphrase-82!",
            "password2": "Strong-test-passphrase-82!",
        })
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "An account with this email already exists.")
