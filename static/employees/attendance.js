const attendanceRows = document.querySelector("#attendance-rows");
const attendanceDate = document.querySelector("#attendance-date");
const attendanceSearch = document.querySelector("#attendance-search");
const attendanceStatusFilter = document.querySelector("#attendance-status-filter");
const attendanceToast = document.querySelector("#attendance-toast");
const csrfToken = document.querySelector('meta[name="csrf-token"]').content;

let employees = [];
let toastTimeout;

const attendanceStatuses = [
  { value: "Present", label: "Present", className: "present" },
  { value: "Absent", label: "Absent", className: "absent" },
  { value: "Leave", label: "Leave", className: "leave" },
];

function escapeHtml(value) {
  return String(value).replace(/[&<>"']/g, (character) => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;",
  })[character]);
}

async function apiRequest(url, options = {}) {
  const response = await fetch(url, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      "X-CSRFToken": csrfToken,
      ...options.headers,
    },
  });
  if (!response.ok) {
    const result = await response.json().catch(() => ({}));
    throw new Error(result.error || "Something went wrong. Please try again.");
  }
  return response.status === 204 ? null : response.json();
}

function showToast(message) {
  attendanceToast.textContent = message;
  attendanceToast.classList.add("show");
  clearTimeout(toastTimeout);
  toastTimeout = setTimeout(() => attendanceToast.classList.remove("show"), 2800);
}

function visibleEmployees() {
  const query = attendanceSearch.value.trim().toLowerCase();
  const status = attendanceStatusFilter.value;
  return employees.filter((employee) => {
    const searchable = [employee.name, employee.email, employee.department, employee.role].join(" ").toLowerCase();
    return (!query || searchable.includes(query)) && (!status || employee.status === status);
  });
}

function renderSummary(summary) {
  document.querySelector("#present-count").textContent = summary.present;
  document.querySelector("#absent-count").textContent = summary.absent;
  document.querySelector("#leave-count").textContent = summary.leave;
  document.querySelector("#unmarked-count").textContent = summary.unmarked;
  document.querySelector("#attendance-total").textContent = summary.total;
  document.querySelector("#attendance-summary").textContent =
    `${summary.total} employee${summary.total === 1 ? "" : "s"} · ${summary.present} present · ${summary.absent} absent · ${summary.leave} on leave`;
  const formattedDate = new Intl.DateTimeFormat("en-US", {
    weekday: "long",
    month: "long",
    day: "numeric",
    year: "numeric",
  }).format(new Date(`${attendanceDate.value}T00:00:00`));
  document.querySelector("#attendance-date-label").textContent = `Attendance for ${formattedDate}`;
}

function renderEmployees() {
  const visible = visibleEmployees();
  document.querySelector("#attendance-empty").hidden = visible.length > 0;
  attendanceRows.innerHTML = visible.map((employee) => {
    const statusClass = employee.status.toLowerCase().replace(/\s+/g, "-");
    const actions = attendanceStatuses.map(({ value, label, className }) =>
      `<button type="button" class="attendance-option attendance-${className}${employee.status === value ? " selected" : ""}" data-status="${value}" data-employee-id="${employee.employeeId}" aria-pressed="${employee.status === value}">${label}</button>`
    ).join("");
    const clearButton = employee.status !== "Not marked"
      ? `<button type="button" class="attendance-clear" data-status="Not marked" data-employee-id="${employee.employeeId}" aria-label="Clear attendance for ${escapeHtml(employee.name)}">Clear</button>`
      : "";
    const initials = employee.name.split(/\s+/).slice(0, 2).map((part) => part[0] || "").join("").toUpperCase();
    return `<tr data-employee-id="${employee.employeeId}">
      <td><div class="attendance-person"><span class="employee-avatar">${escapeHtml(initials)}</span><span class="employee-name"><strong>${escapeHtml(employee.name)}</strong><span>${escapeHtml(employee.email)}</span></span></div></td>
      <td><span class="department-name">${escapeHtml(employee.department)}</span></td>
      <td><span class="attendance-pill attendance-pill-${statusClass}">${escapeHtml(employee.status)}</span></td>
      <td><div class="attendance-options">${actions}${clearButton}</div></td>
    </tr>`;
  }).join("");
}

async function loadAttendance() {
  const params = new URLSearchParams({ date: attendanceDate.value });
  try {
    const result = await apiRequest(`/api/attendance/?${params.toString()}`);
    employees = result.employees;
    renderSummary(result.summary);
    renderEmployees();
  } catch (error) {
    showToast(error.message);
    document.querySelector("#attendance-summary").textContent = "Could not load attendance.";
  }
}

attendanceRows.addEventListener("click", async (event) => {
  const button = event.target.closest("[data-status]");
  if (!button) return;
  const employeeId = Number(button.dataset.employeeId);
  const employee = employees.find((item) => item.employeeId === employeeId);
  if (!employee || employee.status === button.dataset.status) return;

  const row = button.closest("tr");
  row.querySelectorAll("button").forEach((item) => { item.disabled = true; });
  try {
    await apiRequest(`/api/attendance/${employeeId}/`, {
      method: "PUT",
      body: JSON.stringify({ date: attendanceDate.value, status: button.dataset.status }),
    });
    await loadAttendance();
    showToast(`${employee.name}: ${button.dataset.status === "Not marked" ? "attendance cleared" : button.dataset.status}.`);
  } catch (error) {
    row.querySelectorAll("button").forEach((item) => { item.disabled = false; });
    showToast(error.message);
  }
});

attendanceDate.addEventListener("change", loadAttendance);
attendanceSearch.addEventListener("input", renderEmployees);
attendanceStatusFilter.addEventListener("change", renderEmployees);

loadAttendance();
