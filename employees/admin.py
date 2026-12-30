from django.contrib import admin

from .models import Attendance, Department, Employee


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ("name", "created_at", "updated_at")
    search_fields = ("name",)


@admin.register(Employee)
class EmployeeAdmin(admin.ModelAdmin):
    list_display = ("name", "email", "department", "role", "status", "join_date")
    list_filter = ("status", "department")
    search_fields = ("name", "email", "department__name", "role")


@admin.register(Attendance)
class AttendanceAdmin(admin.ModelAdmin):
    list_display = ("employee", "date", "status", "updated_at")
    list_filter = ("date", "status", "employee__department")
    search_fields = ("employee__name", "employee__email")
