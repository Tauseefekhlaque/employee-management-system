const rowsElement = document.querySelector("#employee-rows");
const searchInput = document.querySelector("#search-input");
const statusFilter = document.querySelector("#status-filter");
const departmentFilter = document.querySelector("#department-filter");
const employeeDialog = document.querySelector("#employee-dialog");
const employeeForm = document.querySelector("#employee-form");
const moveDepartmentDialog = document.querySelector("#move-department-dialog");
const moveDepartmentForm = document.querySelector("#move-department-form");
const toast = document.querySelector("#toast");
const csrfToken = document.querySelector('meta[name="csrf-token"]').content;

let employees = [];
let departments = [];
let editingId = null;
let movingEmployeeId = null;
let toastTimeout;

const avatarColors = ["", "color-1", "color-2", "color-3", "color-4"];

function escapeHtml(value) {
  return String(value).replace(/[&<>"']/g, (character) => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;",
  })[character]);
}

function initials(name) {
  return name.split(/\s+/).slice(0, 2).map((part) => part[0] || "").join("").toUpperCase();
}

function formatDate(dateString) {
  return new Intl.DateTimeFormat("en-US", { month: "short", day: "numeric", year: "numeric" })
    .format(new Date(`${dateString}T00:00:00`));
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
    const errors = result.errors ? Object.values(result.errors).flat().join(" ") : "";
    throw new Error(errors || result.error || "Something went wrong. Please try again.");
  }
  return response.status === 204 ? null : response.json();
}

function visibleEmployees() {
  const query = searchInput.value.trim().toLowerCase();
  const selectedStatus = statusFilter.value;
  const selectedDepartment = departmentFilter.value;
  return employees.filter((employee) => {
    const searchable = [employee.name, employee.email, employee.department, employee.role].join(" ").toLowerCase();
    return (!query || searchable.includes(query))
      && (!selectedStatus || employee.status === selectedStatus)
      && (!selectedDepartment || employee.department === selectedDepartment);
  });
}

function renderStats() {
  document.querySelector("#total-count").textContent = employees.length;
  document.querySelector("#active-count").textContent = employees.filter((item) => item.status === "Active").length;
  document.querySelector("#leave-count").textContent = employees.filter((item) => item.status === "On leave").length;
  document.querySelector("#department-count").textContent = departments.length;
  document.querySelector("#nav-count").textContent = employees.length;
  const selectedDepartment = departmentFilter.value;
  const departmentNames = departments.map((department) => department.name).sort();
  departmentFilter.innerHTML = '<option value="">All departments</option>'
    + departmentNames.map((department) => `<option value="${escapeHtml(department)}">${escapeHtml(department)}</option>`).join("");
  departmentFilter.value = departmentNames.includes(selectedDepartment) ? selectedDepartment : "";
  const employeeDepartment = employeeForm.elements.department;
  const selectedEmployeeDepartment = employeeDepartment.value;
  employeeDepartment.innerHTML = '<option value="">Choose a department</option>'
    + departments.map((department) => `<option value="${department.id}">${escapeHtml(department.name)}</option>`).join("");
  employeeDepartment.value = departments.some((department) => String(department.id) === selectedEmployeeDepartment)
    ? selectedEmployeeDepartment : "";
  const moveDepartmentSelect = moveDepartmentForm.elements.departmentId;
  const selectedMoveDepartment = moveDepartmentSelect.value;
  moveDepartmentSelect.innerHTML = departments
    .map((department) => `<option value="${department.id}">${escapeHtml(department.name)}</option>`)
    .join("");
  moveDepartmentSelect.value = departments.some((department) => String(department.id) === selectedMoveDepartment)
    ? selectedMoveDepartment : "";
  document.querySelector("#department-empty-help").hidden = departments.length > 0;
}

function renderEmployees() {
  const visible = visibleEmployees();
  document.querySelector("#table-count").textContent = visible.length;
  document.querySelector("#pagination-summary").textContent =
    `Showing ${visible.length} of ${employees.length} employee${employees.length === 1 ? "" : "s"}`;
  document.querySelector("#empty-state").hidden = visible.length > 0;
  rowsElement.innerHTML = visible.map((employee) => {
    const colorClass = avatarColors[Math.abs(employee.name.charCodeAt(0)) % avatarColors.length];
    const statusClass = employee.status.toLowerCase().replace(/\s+/g, "-");
    return `<tr>
      <td><label class="checkbox-wrap"><input type="checkbox" aria-label="Select ${escapeHtml(employee.name)}" /><span></span></label></td>
      <td><div class="employee-cell"><span class="employee-avatar ${colorClass}">${escapeHtml(initials(employee.name))}</span><span class="employee-name"><strong>${escapeHtml(employee.name)}</strong><span>${escapeHtml(employee.email)}</span></span></div></td>
      <td><span class="department-name">${escapeHtml(employee.department)}</span></td>
      <td><span class="status-pill status-${statusClass}">${escapeHtml(employee.status)}</span></td>
      <td>${escapeHtml(employee.role)}</td>
      <td>${escapeHtml(formatDate(employee.joinDate))}</td>
      <td><div class="row-actions"><button class="row-action" type="button" data-action="edit" data-id="${employee.id}" aria-label="Edit ${escapeHtml(employee.name)}">✎</button><button class="row-action" type="button" data-action="move" data-id="${employee.id}" aria-label="Change department for ${escapeHtml(employee.name)}" title="Change department">⇄</button><button class="row-action" type="button" data-action="delete" data-id="${employee.id}" aria-label="Delete ${escapeHtml(employee.name)}">×</button></div></td>
    </tr>`;
  }).join("");
  renderStats();
}

function showToast(message) {
  toast.textContent = message;
  toast.classList.add("show");
  clearTimeout(toastTimeout);
  toastTimeout = setTimeout(() => toast.classList.remove("show"), 2800);
}

function openDialog(employee = null) {
  editingId = employee ? employee.id : null;
  employeeForm.reset();
  document.querySelector("#form-error").textContent = "";
  document.querySelector("#dialog-title").textContent = employee ? "Edit employee" : "Add employee";
  document.querySelector("#save-employee").textContent = employee ? "Save changes" : "Save employee";

  if (employee) {
    employeeForm.elements.name.value = employee.name;
    employeeForm.elements.email.value = employee.email;
    employeeForm.elements.department.value = employee.departmentId;
    employeeForm.elements.role.value = employee.role;
    employeeForm.elements.status.value = employee.status;
    employeeForm.elements.salary.value = employee.salary;
    employeeForm.elements.joinDate.value = employee.joinDate;
  } else {
    employeeForm.elements.joinDate.value = new Date().toISOString().slice(0, 10);
  }
  employeeDialog.showModal();
  employeeForm.elements.name.focus();
}

function openMoveDepartmentDialog(employee) {
  movingEmployeeId = employee.id;
  moveDepartmentForm.reset();
  document.querySelector("#move-department-error").textContent = "";
  document.querySelector("#move-employee-name").textContent = employee.name;
  document.querySelector("#move-current-department").textContent = employee.department;
  moveDepartmentForm.elements.departmentId.value = employee.departmentId;
  moveDepartmentDialog.showModal();
  moveDepartmentForm.elements.departmentId.focus();
}

async function loadEmployees() {
  try {
    employees = await apiRequest("/api/employees/");
    renderEmployees();
  } catch (error) {
    showToast(error.message);
    document.querySelector("#empty-state").hidden = false;
    document.querySelector("#empty-state strong").textContent = "Could not load employees";
    document.querySelector("#empty-state p").textContent = "Check that the server is running and refresh the page.";
  }
}

async function loadDepartments() {
  departments = await apiRequest("/api/departments/");
}

document.querySelector("#add-employee").addEventListener("click", () => openDialog());
document.querySelector("#dialog-close").addEventListener("click", () => employeeDialog.close());
document.querySelector("#cancel-dialog").addEventListener("click", () => employeeDialog.close());
document.querySelector("#move-department-close").addEventListener("click", () => moveDepartmentDialog.close());
document.querySelector("#cancel-move-department").addEventListener("click", () => moveDepartmentDialog.close());
searchInput.addEventListener("input", renderEmployees);
statusFilter.addEventListener("change", renderEmployees);
departmentFilter.addEventListener("change", renderEmployees);
document.querySelector("#select-all").addEventListener("change", (event) => {
  rowsElement.querySelectorAll('input[type="checkbox"]').forEach((checkbox) => {
    checkbox.checked = event.target.checked;
  });
});
rowsElement.addEventListener("click", async (event) => {
  const button = event.target.closest("[data-action]");
  if (!button) return;
  const employee = employees.find((item) => item.id === Number(button.dataset.id));
  if (!employee) return;

  if (button.dataset.action === "edit") {
    openDialog(employee);
    return;
  }

  if (button.dataset.action === "move") {
    openMoveDepartmentDialog(employee);
    return;
  }

  if (window.confirm(`Delete ${employee.name} from the employee directory?`)) {
    try {
      await apiRequest(`/api/employees/${employee.id}/`, { method: "DELETE" });
      employees = employees.filter((item) => item.id !== employee.id);
      renderEmployees();
      showToast(`${employee.name} was removed.`);
    } catch (error) {
      showToast(error.message);
    }
  }
});

moveDepartmentForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const formError = document.querySelector("#move-department-error");
  const saveButton = document.querySelector("#save-move-department");
  const departmentId = Number(moveDepartmentForm.elements.departmentId.value);
  const employee = employees.find((item) => item.id === movingEmployeeId);
  if (!employee || !departmentId) return;
  if (employee.departmentId === departmentId) {
    moveDepartmentDialog.close();
    return;
  }

  saveButton.disabled = true;
  formError.textContent = "";
  try {
    const updated = await apiRequest(`/api/employees/${employee.id}/department/`, {
      method: "PATCH",
      body: JSON.stringify({ departmentId }),
    });
    employees = employees.map((item) => item.id === updated.id ? updated : item);
    renderEmployees();
    moveDepartmentDialog.close();
    showToast(`${employee.name} moved to ${updated.department}.`);
  } catch (error) {
    formError.textContent = error.message;
  } finally {
    saveButton.disabled = false;
  }
});

employeeForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const saveButton = document.querySelector("#save-employee");
  const formError = document.querySelector("#form-error");
  const formData = new FormData(employeeForm);
  const employee = Object.fromEntries(formData.entries());
  employee.salary = Number(employee.salary);
  employee.departmentId = employee.department;
  delete employee.department;
  saveButton.disabled = true;
  formError.textContent = "";

  try {
    const saved = await apiRequest(
      editingId ? `/api/employees/${editingId}/` : "/api/employees/",
      { method: editingId ? "PUT" : "POST", body: JSON.stringify(employee) },
    );
    if (editingId) {
      employees = employees.map((item) => item.id === editingId ? saved : item);
    } else {
      employees.unshift(saved);
    }
    renderEmployees();
    employeeDialog.close();
    showToast(editingId ? "Employee details updated." : "Employee added successfully.");
  } catch (error) {
    formError.textContent = error.message;
  } finally {
    saveButton.disabled = false;
  }
});

loadDepartments().then(loadEmployees).catch((error) => {
  showToast(error.message);
});
