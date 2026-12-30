from django.db import migrations


DEFAULT_DEPARTMENTS = (
    ("Sales", "Sales team."),
    ("IT", "Information technology team."),
    ("BPO", "Business process outsourcing team."),
)


def create_default_departments(apps, schema_editor):
    Department = apps.get_model("employees", "Department")
    database = schema_editor.connection.alias

    for name, description in DEFAULT_DEPARTMENTS:
        Department.objects.using(database).get_or_create(
            name__iexact=name,
            defaults={"name": name, "description": description},
        )


class Migration(migrations.Migration):
    dependencies = [
        ("employees", "0004_alter_employee_salary"),
    ]

    operations = [
        migrations.RunPython(create_default_departments, migrations.RunPython.noop),
    ]
