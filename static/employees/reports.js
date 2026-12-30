const reportForm = document.querySelector("#report-filters");
const reportToast = document.querySelector("#report-toast");
const csrfToken = document.querySelector('meta[name="csrf-token"]').content;

let reportData = null;
let toastTimeout;
const exportButton = document.querySelector("#export-report");

function escapeHtml(value) {
  return String(value).replace(/[&<>"']/g, (character) => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;",
  })[character]);
}

async function apiRequest(url) {
  const response = await fetch(url, {
    headers: { "X-CSRFToken": csrfToken },
  });
  if (!response.ok) {
    const result = await response.json().catch(() => ({}));
    throw new Error(result.error || "Could not load the report.");
  }
  return response.json();
}

function showToast(message) {
  reportToast.textContent = message;
  reportToast.classList.add("show");
  clearTimeout(toastTimeout);
  toastTimeout = setTimeout(() => reportToast.classList.remove("show"), 3000);
}

function formatDate(value, options = { month: "short", day: "numeric", year: "numeric" }) {
  return new Intl.DateTimeFormat("en-US", options).format(new Date(`${value}T00:00:00`));
}

function renderSummary(summary) {
  document.querySelector("#report-employee-count").textContent = summary.employeeCount;
  document.querySelector("#report-present").textContent = summary.present;
  document.querySelector("#report-absent").textContent = summary.absent;
  document.querySelector("#report-leave").textContent = summary.leave;
  document.querySelector("#report-present-rate").textContent = `${summary.presentRate}%`;
}

function renderDaily(daily) {
  const list = document.querySelector("#daily-report-list");
  const hasMarks = daily.some((day) => day.totalMarks > 0);
  document.querySelector("#daily-report-empty").hidden = hasMarks;
  list.hidden = !hasMarks;
  if (!hasMarks) {
    list.innerHTML = "";
    return;
  }

  const maxMarks = Math.max(...daily.map((day) => day.totalMarks), 1);
  list.innerHTML = daily.map((day) => {
    const presentWidth = day.present / maxMarks * 100;
    const absentWidth = day.absent / maxMarks * 100;
    const leaveWidth = day.leave / maxMarks * 100;
    return `<div class="daily-report-row">
      <time datetime="${day.date}">${escapeHtml(formatDate(day.date, { month: "short", day: "numeric" }))}</time>
      <div class="daily-report-track" role="img" aria-label="${day.present} present, ${day.absent} absent, ${day.leave} on leave">
        <span class="daily-bar-present" style="width:${presentWidth}%" title="${day.present} present"></span>
        <span class="daily-bar-absent" style="width:${absentWidth}%" title="${day.absent} absent"></span>
        <span class="daily-bar-leave" style="width:${leaveWidth}%" title="${day.leave} on leave"></span>
      </div>
      <strong>${day.totalMarks}</strong>
    </div>`;
  }).join("");
}

function renderDepartments(departments) {
  const rows = document.querySelector("#department-report-rows");
  document.querySelector("#department-report-empty").hidden = departments.length > 0;
  rows.innerHTML = departments.map((department) =>
    `<tr>
      <td><strong>${escapeHtml(department.name)}</strong></td>
      <td>${department.employeeCount}</td>
      <td><span class="report-rate">${department.presentRate}%</span><span class="rate-caption">${department.totalMarks} marks</span></td>
    </tr>`
  ).join("");
}

function renderEmployees(employees) {
  const rows = document.querySelector("#employee-report-rows");
  document.querySelector("#employee-report-count").textContent =
    `${employees.length} employee${employees.length === 1 ? "" : "s"}`;
  document.querySelector("#employee-report-empty").hidden = employees.length > 0;
  rows.innerHTML = employees.map((employee) => {
    const initials = employee.name.split(/\s+/).slice(0, 2).map((part) => part[0] || "").join("").toUpperCase();
    return `<tr>
      <td><div class="employee-cell"><span class="employee-avatar">${escapeHtml(initials)}</span><span class="employee-name"><strong>${escapeHtml(employee.name)}</strong><span>${escapeHtml(employee.email)}</span></span></div></td>
      <td>${escapeHtml(employee.department)}</td>
      <td><span class="report-status-number present-number">${employee.present}</span></td>
      <td><span class="report-status-number absent-number">${employee.absent}</span></td>
      <td><span class="report-status-number leave-number">${employee.leave}</span></td>
      <td><span class="report-rate">${employee.presentRate}%</span></td>
    </tr>`;
  }).join("");
}

function renderReport(data) {
  reportData = data;
  renderSummary(data.summary);
  renderDaily(data.daily);
  renderDepartments(data.departments);
  renderEmployees(data.employees);
  const period = `${formatDate(data.startDate)} – ${formatDate(data.endDate)}`;
  const department = data.department ? ` · ${data.department.name}` : " · All departments";
  document.querySelector("#report-period").textContent = `Attendance report: ${period}${department}`;
}

async function loadReport() {
  const start = document.querySelector("#report-start").value;
  const end = document.querySelector("#report-end").value;
  if (!start || !end) {
    showToast("Choose both a start and end date.");
    return;
  }
  const params = new URLSearchParams({ from: start, to: end });
  const department = document.querySelector("#report-department").value;
  if (department) params.set("department", department);
  const applyButton = document.querySelector(".report-apply");
  applyButton.disabled = true;
  exportButton.disabled = true;
  reportData = null;
  try {
    const data = await apiRequest(`/api/reports/attendance/?${params.toString()}`);
    renderReport(data);
    exportButton.disabled = false;
  } catch (error) {
    showToast(error.message);
    document.querySelector("#report-period").textContent = "Could not load this report.";
  } finally {
    applyButton.disabled = false;
  }
}

function csvCell(value) {
  const text = String(value);
  const safeText = /^[\u0000-\u0020]*[=+\-@]/.test(text) ? `'${text}` : text;
  return `"${safeText.replace(/"/g, '""')}"`;
}

function exportCsv() {
  if (!reportData) {
    showToast("Load a report before exporting.");
    return;
  }
  const rows = [
    ["Attendance report", reportData.startDate, reportData.endDate],
    [],
    ["Employee", "Email", "Department", "Present", "Absent", "Leave", "Total marks", "Present rate"],
    ...reportData.employees.map((employee) => [
      employee.name,
      employee.email,
      employee.department,
      employee.present,
      employee.absent,
      employee.leave,
      employee.totalMarks,
      `${employee.presentRate}%`,
    ]),
  ];
  const csv = rows.map((row) => row.map(csvCell).join(",")).join("\r\n");
  const url = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8" }));
  const link = document.createElement("a");
  link.href = url;
  link.download = `attendance-report-${reportData.startDate}-to-${reportData.endDate}.csv`;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

reportForm.addEventListener("submit", (event) => {
  event.preventDefault();
  loadReport();
});
document.querySelector("#export-report").addEventListener("click", exportCsv);

loadReport();
