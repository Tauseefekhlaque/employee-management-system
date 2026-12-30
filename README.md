# Employee Management System

A full-stack employee directory using **Python, Django, SQLite, HTML, CSS, and JavaScript**. Django renders the interface and provides a JSON REST API; employee records persist in a local SQLite database.

## Requirements

- Python 3.10 or newer
- pip

## Run locally (Windows PowerShell)

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000). Optionally create an administrator with `python manage.py createsuperuser`; the Django admin is available at `/admin/`.
The first visit redirects to sign-in. Choose **Create an account** on the sign-in page to register, then you will be signed in automatically.

## Features

- User registration, password-based sign-in, session authentication, and sign-out
- Employee dashboard and JSON API protected behind authentication
- Department directory with create, edit, search, headcount, and safe delete
- Sales, IT, and BPO departments are available by default; employees can also be assigned to other managed departments
- Change an employee's department from the employee edit form
- Daily attendance tracking by date: Present, Absent, Leave, or clear a mark
- Attendance dashboard with date selection, status filters, and daily totals
- Attendance reports by date range and department, with CSV export
- Responsive employee dashboard with summary statistics
- Search employees and filter by status
- Add, edit, and delete employee records
- Capture annual salary as a non-negative number with two decimal places
- Django form and model validation, CSRF protection, and JSON API
- SQLite persistence and Django admin

## API

Create an account at `/accounts/register/` or sign in at `/accounts/login/`. Sign-out is a CSRF-protected `POST` action from the dashboard.

| Method | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/api/employees/` | List employees; optional `search` and `status` query parameters |
| `POST` | `/api/employees/` | Create an employee |
| `GET` | `/api/employees/<id>/` | Retrieve an employee |
| `PUT` | `/api/employees/<id>/` | Update an employee |
| `PATCH` | `/api/employees/<id>/department/` | Change only an employee's department (`{"departmentId": 2}`) |
| `DELETE` | `/api/employees/<id>/` | Delete an employee |
| `GET` | `/api/departments/` | List departments with employee and active-member counts |
| `POST` | `/api/departments/` | Create a department |
| `GET` | `/api/departments/<id>/` | Retrieve a department |
| `PUT` | `/api/departments/<id>/` | Update a department |
| `DELETE` | `/api/departments/<id>/` | Delete an empty department |
| `GET` | `/api/attendance/?date=YYYY-MM-DD` | Get daily attendance and summary counts |
| `PUT` | `/api/attendance/<employee_id>/` | Mark Present, Absent, Leave, or Not marked for a date |
| `GET` | `/api/reports/attendance/?from=YYYY-MM-DD&to=YYYY-MM-DD` | Attendance trends and employee/department breakdown |

Employees use a department ID (`departmentId`) when creating or updating records. The employee directory also has a per-row **Change department** action. Departments that still have employees cannot be deleted; move the employees to another department first.
Employee API payloads must send `salary` as a JSON number (not a quoted string); values are stored with two decimal places and cannot be negative.
Attendance is stored separately for each employee and date. The daily page shows only employees who joined by that date and are not marked inactive.
Reports can optionally be filtered by department; the date range is limited to 366 days. The report page can export the employee breakdown as CSV.
