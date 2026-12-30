from django.urls import path

from . import views


urlpatterns = [
    path("employees/", views.employee_collection, name="employee-collection"),
    path(
        "employees/<int:employee_id>/department/",
        views.employee_department_update,
        name="employee-department-update",
    ),
    path("employees/<int:employee_id>/", views.employee_detail, name="employee-detail"),
    path("departments/", views.department_collection, name="department-collection"),
    path("departments/<int:department_id>/", views.department_detail, name="department-detail"),
    path("attendance/", views.attendance_collection, name="attendance-collection"),
    path("attendance/<int:employee_id>/", views.attendance_update, name="attendance-update"),
    path("reports/attendance/", views.attendance_report, name="attendance-report"),
]
