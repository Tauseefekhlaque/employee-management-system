import json
import math
from datetime import timedelta
from functools import wraps
from json import JSONDecodeError
from typing import Callable

from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q
from django.forms import BaseForm
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.views.decorators.http import require_http_methods, require_safe

from .forms import DepartmentForm, EmployeeForm, RegistrationForm
from .models import Attendance, Department, Employee


def api_login_required(view: Callable):
    @wraps(view)
    def wrapped(request: HttpRequest, *args, **kwargs):
        if not request.user.is_authenticated:
            return JsonResponse({"error": "Authentication required."}, status=401)
        return view(request, *args, **kwargs)

    return wrapped


def employee_data(employee: Employee) -> dict[str, object]:
    return {
        "id": employee.pk,
        "name": employee.name,
        "email": employee.email,
        "department": employee.department.name,
        "departmentId": employee.department_id,
        "role": employee.role,
        "status": employee.status,
        "salary": float(employee.salary),
        "joinDate": employee.join_date.isoformat(),
    }


def form_errors(form: BaseForm) -> dict[str, list[str]]:
    return {
        field: [str(message) for message in messages]
        for field, messages in form.errors.items()
    }


def parse_json_object(request: HttpRequest) -> dict | None:
    try:
        payload = json.loads(request.body)
    except (JSONDecodeError, UnicodeDecodeError):
        return None
    return payload if isinstance(payload, dict) else None


def employee_form(request: HttpRequest, instance: Employee | None = None) -> EmployeeForm | None:
    payload = parse_json_object(request)
    if payload is None:
        return None
    department = payload.get("departmentId", payload.get("department"))
    if isinstance(department, str) and not department.isdecimal():
        department = Department.objects.filter(name__iexact=department.strip()).values_list("pk", flat=True).first()
    salary = payload.get("salary")
    valid_salary_number = (
        isinstance(salary, (int, float))
        and not isinstance(salary, bool)
        and (not isinstance(salary, float) or math.isfinite(salary))
    )
    data = {
        "name": payload.get("name"),
        "email": payload.get("email"),
        "department": department,
        "role": payload.get("role"),
        "status": payload.get("status"),
        "salary": salary if valid_salary_number else "",
        "join_date": payload.get("joinDate"),
    }
    form = EmployeeForm(data, instance=instance)
    if not valid_salary_number:
        form.add_error("salary", "Salary must be provided as a number.")
    return form


@require_safe
@login_required
def employee_directory(request: HttpRequest):
    return render(request, "employees/directory.html")


@require_safe
@login_required
def departments_page(request: HttpRequest):
    return render(request, "employees/departments.html")


@require_safe
@login_required
def attendance_page(request: HttpRequest):
    return render(
        request,
        "employees/attendance.html",
        {"today": timezone.localdate().isoformat()},
    )


@require_safe
@login_required
def reports_page(request: HttpRequest):
    today = timezone.localdate()
    return render(
        request,
        "employees/reports.html",
        {
            "today": today.isoformat(),
            "default_start": (today - timedelta(days=29)).isoformat(),
            "departments": Department.objects.all(),
        },
    )


@require_http_methods(["GET", "POST"])
def register(request: HttpRequest):
    if request.user.is_authenticated:
        return redirect("employee-directory")

    form = RegistrationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        return redirect("employee-directory")
    return render(request, "registration/register.html", {"form": form})


@require_http_methods(["GET", "POST"])
@api_login_required
def employee_collection(request: HttpRequest) -> JsonResponse:
    if request.method == "GET":
        employees = Employee.objects.all()
        search = request.GET.get("search", "").strip()
        status = request.GET.get("status", "").strip()
        if search:
            employees = employees.filter(
                Q(name__icontains=search)
                | Q(email__icontains=search)
                | Q(department__name__icontains=search)
                | Q(role__icontains=search)
            )
        if status:
            employees = employees.filter(status=status)
        return JsonResponse([employee_data(employee) for employee in employees], safe=False)

    form = employee_form(request)
    if form is None:
        return JsonResponse({"error": "Request body must be a valid JSON object."}, status=400)
    if not form.is_valid():
        return JsonResponse({"errors": form_errors(form)}, status=400)
    employee = form.save()
    return JsonResponse(employee_data(employee), status=201)


@require_http_methods(["PATCH"])
@api_login_required
def employee_department_update(request: HttpRequest, employee_id: int) -> JsonResponse:
    employee = Employee.objects.filter(pk=employee_id).select_related("department").first()
    if employee is None:
        return JsonResponse({"error": "Employee not found."}, status=404)
    payload = parse_json_object(request)
    if payload is None:
        return JsonResponse({"error": "Request body must be a valid JSON object."}, status=400)

    department_id = payload.get("departmentId")
    if isinstance(department_id, bool) or not str(department_id).isdecimal():
        return JsonResponse({"error": "Choose a valid department."}, status=400)
    department = Department.objects.filter(pk=int(department_id)).first()
    if department is None:
        return JsonResponse({"error": "Department not found."}, status=404)

    employee.department = department
    employee.save(update_fields=["department", "updated_at"])
    return JsonResponse(employee_data(employee))


@require_http_methods(["GET", "PUT", "DELETE"])
@api_login_required
def employee_detail(request: HttpRequest, employee_id: int) -> JsonResponse:
    employee = Employee.objects.filter(pk=employee_id).first()
    if employee is None:
        return JsonResponse({"error": "Employee not found."}, status=404)
    if request.method == "GET":
        return JsonResponse(employee_data(employee))
    if request.method == "DELETE":
        employee.delete()
        return HttpResponse(status=204)

    form = employee_form(request, instance=employee)
    if form is None:
        return JsonResponse({"error": "Request body must be a valid JSON object."}, status=400)
    if not form.is_valid():
        return JsonResponse({"errors": form_errors(form)}, status=400)
    return JsonResponse(employee_data(form.save()))


def department_data(department: Department) -> dict[str, object]:
    employee_count = getattr(department, "employee_count", None)
    if employee_count is None:
        employee_count = department.employees.count()
    active_count = getattr(department, "active_count", None)
    if active_count is None:
        active_count = department.employees.filter(status=Employee.Status.ACTIVE).count()
    return {
        "id": department.pk,
        "name": department.name,
        "description": department.description,
        "employeeCount": employee_count,
        "activeCount": active_count,
    }


@require_http_methods(["GET", "POST"])
@api_login_required
def department_collection(request: HttpRequest) -> JsonResponse:
    if request.method == "GET":
        departments = Department.objects.annotate(
            employee_count=Count("employees"),
            active_count=Count(
                "employees",
                filter=Q(employees__status=Employee.Status.ACTIVE),
            ),
        )
        return JsonResponse([department_data(department) for department in departments], safe=False)

    payload = parse_json_object(request)
    if payload is None:
        return JsonResponse({"error": "Request body must be a valid JSON object."}, status=400)
    form = DepartmentForm(payload)
    if not form.is_valid():
        return JsonResponse({"errors": form_errors(form)}, status=400)
    return JsonResponse(department_data(form.save()), status=201)


@require_http_methods(["GET", "PUT", "DELETE"])
@api_login_required
def department_detail(request: HttpRequest, department_id: int) -> JsonResponse:
    department = Department.objects.filter(pk=department_id).first()
    if department is None:
        return JsonResponse({"error": "Department not found."}, status=404)
    if request.method == "GET":
        return JsonResponse(department_data(department))
    if request.method == "DELETE":
        if department.employees.exists():
            return JsonResponse(
                {"error": "Move or delete this department's employees before deleting the department."},
                status=409,
            )
        department.delete()
        return HttpResponse(status=204)

    payload = parse_json_object(request)
    if payload is None:
        return JsonResponse({"error": "Request body must be a valid JSON object."}, status=400)
    form = DepartmentForm(payload, instance=department)
    if not form.is_valid():
        return JsonResponse({"errors": form_errors(form)}, status=400)
    return JsonResponse(department_data(form.save()))


def parse_attendance_date(value: object):
    if value is None or value == "":
        return timezone.localdate()
    if not isinstance(value, str):
        return None
    parsed = parse_date(value)
    if parsed is None or parsed.isoformat() != value:
        return None
    return parsed


def attendance_record_data(employee: Employee, record: Attendance | None) -> dict[str, object]:
    return {
        "employeeId": employee.pk,
        "name": employee.name,
        "email": employee.email,
        "department": employee.department.name,
        "role": employee.role,
        "status": record.status if record else "Not marked",
        "attendanceId": record.pk if record else None,
    }


@require_safe
@api_login_required
def attendance_collection(request: HttpRequest) -> JsonResponse:
    selected_date = parse_attendance_date(request.GET.get("date"))
    if selected_date is None:
        return JsonResponse(
            {"error": "Date must use the YYYY-MM-DD format."},
            status=400,
        )

    employees = list(
        Employee.objects.filter(join_date__lte=selected_date)
        .exclude(status=Employee.Status.INACTIVE)
        .select_related("department")
    )
    records = {
        record.employee_id: record
        for record in Attendance.objects.filter(date=selected_date, employee__in=employees)
    }
    all_rows = [
        attendance_record_data(employee, records.get(employee.pk))
        for employee in employees
    ]
    summary = {
        "total": len(all_rows),
        "present": sum(row["status"] == Attendance.Status.PRESENT for row in all_rows),
        "absent": sum(row["status"] == Attendance.Status.ABSENT for row in all_rows),
        "leave": sum(row["status"] == Attendance.Status.LEAVE for row in all_rows),
        "unmarked": sum(row["status"] == "Not marked" for row in all_rows),
    }

    query = request.GET.get("search", "").strip().casefold()
    status_filter = request.GET.get("status", "").strip()
    visible_rows = [
        row for row in all_rows
        if (not query or query in " ".join(
            str(row[field]) for field in ("name", "email", "department", "role")
        ).casefold())
        and (not status_filter or row["status"] == status_filter)
    ]
    return JsonResponse({
        "date": selected_date.isoformat(),
        "summary": summary,
        "employees": visible_rows,
    })


@require_http_methods(["PUT"])
@api_login_required
def attendance_update(request: HttpRequest, employee_id: int) -> JsonResponse:
    employee = Employee.objects.filter(pk=employee_id).select_related("department").first()
    if employee is None:
        return JsonResponse({"error": "Employee not found."}, status=404)
    if employee.status == Employee.Status.INACTIVE:
        return JsonResponse({"error": "Attendance cannot be marked for an inactive employee."}, status=400)

    payload = parse_json_object(request)
    if payload is None:
        return JsonResponse({"error": "Request body must be a valid JSON object."}, status=400)
    selected_date = parse_attendance_date(payload.get("date"))
    if selected_date is None:
        return JsonResponse({"error": "Date must use the YYYY-MM-DD format."}, status=400)
    if selected_date < employee.join_date:
        return JsonResponse({"error": "Attendance cannot be marked before the employee's join date."}, status=400)
    status = payload.get("status")
    allowed_statuses = [*Attendance.Status.values, "Not marked"]
    if status not in allowed_statuses:
        return JsonResponse(
            {"error": "Status must be Present, Absent, Leave, or Not marked."},
            status=400,
        )

    if status == "Not marked":
        Attendance.objects.filter(employee=employee, date=selected_date).delete()
    else:
        Attendance.objects.update_or_create(
            employee=employee,
            date=selected_date,
            defaults={"status": status},
        )
    record = Attendance.objects.filter(employee=employee, date=selected_date).first()
    return JsonResponse(attendance_record_data(employee, record))


@require_safe
@api_login_required
def attendance_report(request: HttpRequest) -> JsonResponse:
    today = timezone.localdate()
    start_date = parse_attendance_date(
        request.GET.get("from") or (today - timedelta(days=29)).isoformat()
    )
    end_date = parse_attendance_date(request.GET.get("to") or today.isoformat())
    if start_date is None or end_date is None:
        return JsonResponse(
            {"error": "Report dates must use the YYYY-MM-DD format."},
            status=400,
        )
    if start_date > end_date:
        return JsonResponse({"error": "Start date must be on or before end date."}, status=400)
    if (end_date - start_date).days > 365:
        return JsonResponse({"error": "Report date range cannot exceed 366 days."}, status=400)

    department_id = request.GET.get("department", "").strip()
    department = None
    if department_id:
        if not department_id.isdecimal():
            return JsonResponse({"error": "Department selection is invalid."}, status=400)
        department = Department.objects.filter(pk=int(department_id)).first()
        if department is None:
            return JsonResponse({"error": "Department not found."}, status=404)

    present_filter = Q(
        attendance_records__date__range=(start_date, end_date),
        attendance_records__status=Attendance.Status.PRESENT,
    )
    absent_filter = Q(
        attendance_records__date__range=(start_date, end_date),
        attendance_records__status=Attendance.Status.ABSENT,
    )
    leave_filter = Q(
        attendance_records__date__range=(start_date, end_date),
        attendance_records__status=Attendance.Status.LEAVE,
    )
    employees_query = (
        Employee.objects.filter(join_date__lte=end_date)
        .exclude(status=Employee.Status.INACTIVE)
        .select_related("department")
    )
    if department is not None:
        employees_query = employees_query.filter(department=department)

    employee_rows = list(
        employees_query.annotate(
            present_count=Count("attendance_records", filter=present_filter, distinct=True),
            absent_count=Count("attendance_records", filter=absent_filter, distinct=True),
            leave_count=Count("attendance_records", filter=leave_filter, distinct=True),
        ).order_by("name", "id")
    )
    report_employees = []
    department_summary: dict[int, dict[str, object]] = {}
    summary = {
        "employeeCount": len(employee_rows),
        "present": 0,
        "absent": 0,
        "leave": 0,
    }

    for employee in employee_rows:
        present = employee.present_count
        absent = employee.absent_count
        leave = employee.leave_count
        marked = present + absent + leave
        summary["present"] += present
        summary["absent"] += absent
        summary["leave"] += leave
        report_employees.append({
            "id": employee.pk,
            "name": employee.name,
            "email": employee.email,
            "department": employee.department.name,
            "present": present,
            "absent": absent,
            "leave": leave,
            "totalMarks": marked,
            "presentRate": round(present / marked * 100, 1) if marked else 0,
        })

        team = department_summary.setdefault(employee.department_id, {
            "id": employee.department_id,
            "name": employee.department.name,
            "employeeCount": 0,
            "present": 0,
            "absent": 0,
            "leave": 0,
        })
        team["employeeCount"] += 1
        team["present"] += present
        team["absent"] += absent
        team["leave"] += leave

    for team in department_summary.values():
        total_marks = team["present"] + team["absent"] + team["leave"]
        team["totalMarks"] = total_marks
        team["presentRate"] = round(team["present"] / total_marks * 100, 1) if total_marks else 0

    daily_query = Attendance.objects.filter(
        date__range=(start_date, end_date),
        employee__join_date__lte=end_date,
    ).exclude(employee__status=Employee.Status.INACTIVE)
    if department is not None:
        daily_query = daily_query.filter(employee__department=department)
    daily_totals = {
        item["date"]: item
        for item in daily_query.values("date").annotate(
            present=Count("id", filter=Q(status=Attendance.Status.PRESENT)),
            absent=Count("id", filter=Q(status=Attendance.Status.ABSENT)),
            leave=Count("id", filter=Q(status=Attendance.Status.LEAVE)),
        )
    }
    daily = []
    current_date = start_date
    while current_date <= end_date:
        values = daily_totals.get(current_date, {"present": 0, "absent": 0, "leave": 0})
        daily.append({
            "date": current_date.isoformat(),
            "present": values["present"],
            "absent": values["absent"],
            "leave": values["leave"],
            "totalMarks": values["present"] + values["absent"] + values["leave"],
        })
        current_date += timedelta(days=1)

    summary["totalMarks"] = summary["present"] + summary["absent"] + summary["leave"]
    summary["presentRate"] = (
        round(summary["present"] / summary["totalMarks"] * 100, 1)
        if summary["totalMarks"] else 0
    )
    return JsonResponse({
        "startDate": start_date.isoformat(),
        "endDate": end_date.isoformat(),
        "department": {"id": department.pk, "name": department.name} if department else None,
        "summary": summary,
        "daily": daily,
        "departments": sorted(department_summary.values(), key=lambda item: item["name"]),
        "employees": report_employees,
    })
