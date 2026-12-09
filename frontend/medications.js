const message = document.querySelector("#message");
const tableBody = document.querySelector("#medications tbody");
const remindersBody = document.querySelector("#reminders tbody");
const filterForm = document.querySelector("#filter");
const remindersForm = document.querySelector("#reminders-filter");
const newForm = document.querySelector("#new-medication");
const updateForm = document.querySelector("#update-medication");

function showMessage(text, isError = false) {
  message.textContent = text;
  message.className = isError ? "error" : "";
}

// Builds the JSON body from a form. Empty optional fields are left out, and
// the cost stays a decimal string such as "12.50" (never a number).
function medicationFromForm(form) {
  const data = Object.fromEntries(new FormData(form));
  data.pet_id = Number(data.pet_id);
  data.frequency_hours = Number(data.frequency_hours);
  for (const field of ["end_at", "notes", "purchase_cost", "purchase_date"]) {
    if (data[field] === "") {
      delete data[field];
    }
  }
  return data;
}

async function loadMedications(petId = "") {
  const path = petId ? `/medications/?pet_id=${petId}` : "/medications/";
  const medications = await callApi(path);
  tableBody.replaceChildren();
  for (const medication of medications) {
    const row = document.createElement("tr");
    const values = [
      medication.id,
      medication.pet_id,
      medication.name,
      medication.dosage,
      medication.frequency_hours,
      medication.start_at,
      medication.end_at ?? "—",
      medication.purchase_date ?? "—",
      medication.purchase_cost ? `€${medication.purchase_cost}` : "—",
      medication.notes ?? "—",
    ];
    values.forEach((value, index) => {
      const cell = document.createElement("td");
      cell.textContent = value;
      if (index === 8) {
        cell.className = "amount";
      }
      row.append(cell);
    });

    const button = document.createElement("button");
    button.textContent = "Delete";
    button.addEventListener("click", () => deleteMedication(medication.id));
    const actions = document.createElement("td");
    actions.append(button);
    row.append(actions);

    tableBody.append(row);
  }
}

async function loadReminders() {
  const data = Object.fromEntries(new FormData(remindersForm));
  const params = new URLSearchParams({ within_hours: data.within_hours });
  if (data.pet_id) {
    params.set("pet_id", data.pet_id);
  }
  const reminders = await callApi(`/medications/reminders?${params}`);
  remindersBody.replaceChildren();
  for (const reminder of reminders) {
    const row = document.createElement("tr");
    const values = [
      reminder.pet_id,
      reminder.name,
      reminder.dosage,
      reminder.due_at,
    ];
    for (const value of values) {
      const cell = document.createElement("td");
      cell.textContent = value;
      row.append(cell);
    }
    remindersBody.append(row);
  }
}

async function refresh() {
  try {
    await loadMedications(new FormData(filterForm).get("pet_id"));
    await loadReminders();
  } catch (error) {
    showMessage(error.message, true);
  }
}

async function deleteMedication(id) {
  try {
    await callApi(`/medications/${id}`, { method: "DELETE" });
    showMessage(`Deleted medication ${id}`);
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

remindersForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  try {
    await loadReminders();
    showMessage("Reminders updated");
  } catch (error) {
    remindersBody.replaceChildren();
    showMessage(error.message, true);
  }
});

newForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  try {
    const created = await callApi("/medications/", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(medicationFromForm(newForm)),
    });
    showMessage(`Added medication ${created.id}`);
    newForm.reset();
    await refresh();
  } catch (error) {
    showMessage(error.message, true);
  }
});

updateForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const medication = medicationFromForm(updateForm);
  const id = medication.medication_id;
  delete medication.medication_id;
  try {
    const updated = await callApi(`/medications/${id}`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(medication),
    });
    showMessage(`Updated medication ${updated.id}`);
    updateForm.reset();
    await refresh();
  } catch (error) {
    showMessage(error.message, true);
  }
});

refresh();