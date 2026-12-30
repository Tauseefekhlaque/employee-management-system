from django.urls import path

from . import views


urlpatterns = [
    path("", views.employee_directory, name="employee-directory"),
    path("departments/", views.departments_page, name="departments-page"),
    path("attendance/", views.attendance_page, name="attendance-page"),
    path("reports/", views.reports_page, name="reports-page"),
]
