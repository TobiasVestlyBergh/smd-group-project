const message = document.querySelector("#message");
const tableBody = document.querySelector("#records tbody");
const summaryBody = document.querySelector("#summary tbody");
const filterForm = document.querySelector("#filter");
const summaryForm = document.querySelector("#summary-filter");
const newForm = document.querySelector("#new-record");
const updateForm = document.querySelector("#update-record");

function showMessage(text, isError = false) {
  message.textContent = text;
  message.className = isError ? "error" : "";
}

// Builds the JSON body from a form. Empty optional fields are left out, and
// the cost stays a decimal string such as "35.00" (never a number).
function recordFromForm(form) {
  const data = Object.fromEntries(new FormData(form));
  data.pet_id = Number(data.pet_id);
  for (const field of ["next_due_date", "vet_name", "notes", "cost"]) {
    if (data[field] === "") {
      delete data[field];
    }
  }
  return data;
}

async function loadRecords() {
  const filter = Object.fromEntries(new FormData(filterForm));
  const params = new URLSearchParams();
  if (filter.pet_id) {
    params.set("pet_id", filter.pet_id);
  }
  if (filter.record_type) {
    params.set("record_type", filter.record_type);
  }
  const query = params.toString();
  const records = await callApi(query ? `/health/?${query}` : "/health/");
  tableBody.replaceChildren();
  for (const record of records) {
    const row = document.createElement("tr");
    const values = [
      record.id,
      record.pet_id,
      record.record_type,
      record.title,
      record.record_date,
      record.next_due_date ?? "—",
      record.vet_name ?? "—",
      record.cost ? `€${record.cost}` : "—",
      record.notes ?? "—",
    ];
    values.forEach((value, index) => {
      const cell = document.createElement("td");
      cell.textContent = value;
      if (index === 7) {
        cell.className = "amount";
      }
      row.append(cell);
    });

    const button = document.createElement("button");
    button.textContent = "Delete";
    button.addEventListener("click", () => deleteRecord(record.id));
    const actions = document.createElement("td");
    actions.append(button);
    row.append(actions);

    tableBody.append(row);
  }
}

async function loadSummary() {
  const data = Object.fromEntries(new FormData(summaryForm));
  const [year, month] = data.month.split("-");
  const params = new URLSearchParams({
    pet_id: data.pet_id,
    year: year,
    month: Number(month),
  });
  const summary = await callApi(`/health/summary?${params}`);
  const row = document.createElement("tr");
  const values = [
    summary.pet_id,
    `${summary.year}-${String(summary.month).padStart(2, "0")}`,
    `€${summary.monthly_cost}`,
    `€${summary.yearly_cost}`,
    summary.next_vaccination_due ?? "—",
  ];
  values.forEach((value, index) => {
    const cell = document.createElement("td");
    cell.textContent = value;
    if (index === 2 || index === 3) {
      cell.className = "amount";
    }
    row.append(cell);
  });
  summaryBody.replaceChildren(row);
}

async function refresh() {
  try {
    await loadRecords();
  } catch (error) {
    showMessage(error.message, true);
  }
}

async function deleteRecord(id) {
  try {
    await callApi(`/health/${id}`, { method: "DELETE" });
    showMessage(`Deleted health record ${id}`);
    await refresh();
  } catch (error) {
    showMessage(error.message, true);
  }
}

filterForm.addEventListener("submit", (event) => {
  event.preventDefault();
  refresh();
});

document.querySelector("#show-all").addEventListener("click", () => {
  filterForm.reset();
  refresh();
});

summaryForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  try {
    await loadSummary();
    showMessage("Summary updated");
  } catch (error) {
    summaryBody.replaceChildren();
    showMessage(error.message, true);
  }
});

newForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  try {
    const created = await callApi("/health/", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(recordFromForm(newForm)),
    });
    showMessage(`Added health record ${created.id}`);
    newForm.reset();
    await refresh();
  } catch (error) {
    showMessage(error.message, true);
  }
});

updateForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const record = recordFromForm(updateForm);
  const id = record.record_id;
  delete record.record_id;
  try {
    const updated = await callApi(`/health/${id}`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(record),
    });
    showMessage(`Updated health record ${updated.id}`);
    updateForm.reset();
    await refresh();
  } catch (error) {
    showMessage(error.message, true);
  }
});

summaryForm.elements.month.value = new Date().toISOString().slice(0, 7);
refresh();
