const departmentGrid = document.querySelector("#department-grid");
const departmentDialog = document.querySelector("#department-dialog");
const departmentForm = document.querySelector("#department-form");
const departmentSearch = document.querySelector("#department-search");
const departmentToast = document.querySelector("#department-toast");
const csrfToken = document.querySelector('meta[name="csrf-token"]').content;

let departments = [];
let editingDepartmentId = null;
let toastTimeout;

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
    const errors = result.errors ? Object.values(result.errors).flat().join(" ") : "";
    throw new Error(errors || result.error || "Something went wrong. Please try again.");
  }
  return response.status === 204 ? null : response.json();
}

function showToast(message) {
  departmentToast.textContent = message;
  departmentToast.classList.add("show");
  clearTimeout(toastTimeout);
  toastTimeout = setTimeout(() => departmentToast.classList.remove("show"), 3200);
}

function renderStats() {
  const totalEmployees = departments.reduce((total, department) => total + department.employeeCount, 0);
  const totalActive = departments.reduce((total, department) => total + department.activeCount, 0);
  const largest = departments.reduce((current, department) =>
    !current || department.employeeCount > current.employeeCount ? department : current, null);

  document.querySelector("#total-departments").textContent = departments.length;
  document.querySelector("#assigned-employees").textContent = totalEmployees;
  document.querySelector("#active-employees").textContent = totalActive;
  document.querySelector("#largest-team").textContent = largest && largest.employeeCount
    ? largest.name : "—";
  document.querySelector("#largest-team-count").textContent = largest && largest.employeeCount
    ? `${largest.employeeCount} team member${largest.employeeCount === 1 ? "" : "s"}`
    : "No team members yet";
  document.querySelector("#department-nav-count").textContent = departments.length;
}

function renderDepartments() {
  const query = departmentSearch.value.trim().toLowerCase();
  const visible = departments.filter((department) =>
    `${department.name} ${department.description}`.toLowerCase().includes(query));
  const noDepartments = departments.length === 0;
  document.querySelector("#department-count").textContent = visible.length;
  document.querySelector("#department-empty").hidden = !noDepartments;
  document.querySelector("#department-no-results").hidden = noDepartments || visible.length > 0;
  departmentGrid.hidden = noDepartments || visible.length === 0;
  departmentGrid.innerHTML = visible.map((department, index) => {
    const initials = department.name.split(/\s+/).slice(0, 2).map((part) => part[0] || "").join("").toUpperCase();
    const colorClass = `team-color-${index % 5}`;
    const description = department.description || "No description added yet.";
    return `<article class="department-card">
      <div class="department-card-top">
        <span class="department-avatar ${colorClass}">${escapeHtml(initials)}</span>
        <div class="department-card-actions">
          <button type="button" class="row-action" data-action="edit" data-id="${department.id}" aria-label="Edit ${escapeHtml(department.name)}">✎</button>
          <button type="button" class="row-action" data-action="delete" data-id="${department.id}" aria-label="Delete ${escapeHtml(department.name)}">×</button>
        </div>
      </div>
      <h3>${escapeHtml(department.name)}</h3>
      <p class="department-description">${escapeHtml(description)}</p>
      <div class="department-card-footer">
        <div class="member-stack" aria-hidden="true"><span>♙</span></div>
        <span><strong>${department.employeeCount}</strong> member${department.employeeCount === 1 ? "" : "s"}</span>
        <span class="active-members"><i></i>${department.activeCount} active</span>
      </div>
    </article>`;
  }).join("");
  renderStats();
}

function openDepartmentDialog(department = null) {
  editingDepartmentId = department ? department.id : null;
  departmentForm.reset();
  document.querySelector("#department-form-error").textContent = "";
  document.querySelector("#department-dialog-title").textContent = department ? "Edit department" : "Add department";
  document.querySelector("#save-department").textContent = department ? "Save changes" : "Save department";
  if (department) {
    departmentForm.elements.name.value = department.name;
    departmentForm.elements.description.value = department.description;
  }
  departmentDialog.showModal();
  departmentForm.elements.name.focus();
}

async function loadDepartments() {
  try {
    departments = await apiRequest("/api/departments/");
    renderDepartments();
  } catch (error) {
    showToast(error.message);
    document.querySelector("#department-empty").hidden = false;
    document.querySelector("#department-empty strong").textContent = "Could not load departments";
    document.querySelector("#department-empty p").textContent = "Check your connection and refresh the page.";
  }
}

document.querySelector("#add-department").addEventListener("click", () => openDepartmentDialog());
document.querySelector("#create-first-department").addEventListener("click", () => openDepartmentDialog());
document.querySelector("#department-dialog-close").addEventListener("click", () => departmentDialog.close());
document.querySelector("#cancel-department").addEventListener("click", () => departmentDialog.close());
departmentSearch.addEventListener("input", renderDepartments);

departmentGrid.addEventListener("click", async (event) => {
  const button = event.target.closest("[data-action]");
  if (!button) return;
  const department = departments.find((item) => item.id === Number(button.dataset.id));
  if (!department) return;

  if (button.dataset.action === "edit") {
    openDepartmentDialog(department);
    return;
  }

  if (window.confirm(`Delete the ${department.name} department?`)) {
    try {
      await apiRequest(`/api/departments/${department.id}/`, { method: "DELETE" });
      departments = departments.filter((item) => item.id !== department.id);
      renderDepartments();
      showToast(`${department.name} department deleted.`);
    } catch (error) {
      showToast(error.message);
    }
  }
});

departmentForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const saveButton = document.querySelector("#save-department");
  const formError = document.querySelector("#department-form-error");
  saveButton.disabled = true;
  formError.textContent = "";
  const payload = Object.fromEntries(new FormData(departmentForm).entries());

  try {
    const saved = await apiRequest(
      editingDepartmentId
        ? `/api/departments/${editingDepartmentId}/`
        : "/api/departments/",
      { method: editingDepartmentId ? "PUT" : "POST", body: JSON.stringify(payload) },
    );
    if (editingDepartmentId) {
      departments = departments.map((department) =>
        department.id === editingDepartmentId ? saved : department);
    } else {
      departments.push(saved);
    }
    renderDepartments();
    departmentDialog.close();
    showToast(editingDepartmentId ? "Department updated." : "Department created.");
  } catch (error) {
    formError.textContent = error.message;
  } finally {
    saveButton.disabled = false;
  }
});

loadDepartments();
