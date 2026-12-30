from django.db import migrations, models
import django.db.models.deletion


def move_employee_departments(apps, schema_editor):
    Department = apps.get_model("employees", "Department")
    Employee = apps.get_model("employees", "Employee")
    database = schema_editor.connection.alias
    departments = {}

    for employee in Employee.objects.using(database).all().iterator():
        name = (employee.department or "").strip() or "Unassigned"
        normalized_name = name.casefold()
        if normalized_name not in departments:
            department, _ = Department.objects.using(database).get_or_create(
                name__iexact=name,
                defaults={"name": name},
            )
            departments[normalized_name] = department.pk
        employee.department_relation_id = departments[normalized_name]
        employee.save(using=database, update_fields=["department_relation"])


def restore_employee_departments(apps, schema_editor):
    Employee = apps.get_model("employees", "Employee")
    database = schema_editor.connection.alias
    for employee in Employee.objects.using(database).select_related("department_relation").iterator():
        employee.department = employee.department_relation.name
        employee.save(using=database, update_fields=["department"])


class Migration(migrations.Migration):
    dependencies = [
        ("employees", "0001_initial"),
    ]

    operations = [
        migrations.CreateModel(
            name="Department",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=60, unique=True)),
                ("description", models.TextField(blank=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
            options={"ordering": ["name", "id"]},
        ),
        migrations.AddField(
            model_name="employee",
            name="department_relation",
            field=models.ForeignKey(
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="employees",
                to="employees.department",
            ),
        ),
        migrations.AlterField(
            model_name="employee",
            name="department",
            field=models.CharField(max_length=60, null=True),
        ),
        migrations.RunPython(move_employee_departments, restore_employee_departments),
        migrations.RemoveField(
            model_name="employee",
            name="department",
        ),
        migrations.RenameField(
            model_name="employee",
            old_name="department_relation",
            new_name="department",
        ),
        migrations.AlterField(
            model_name="employee",
            name="department",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT,
                related_name="employees",
                to="employees.department",
            ),
        ),
    ]
