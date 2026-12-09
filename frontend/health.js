const message = document.querySelector("#message");
const tableBody = document.querySelector("#records tbody");
const newForm = document.querySelector("#new-record");
const updateForm = document.querySelector("#update-record");
const summaryForm = document.querySelector("#summary");

const OPTIONAL_FIELDS = ["next_due_date", "cost", "vet_name", "notes"];

function showMessage(text, isError = false) {
  message.textContent = text;
  message.className = isError ? "error" : "";
}

// Optional fields: an empty box means "not given", so it is not sent.
// The cost stays text ("35.00"): the API turns it into cents, never a float.
function recordFromForm(form) {
  const record = Object.fromEntries(new FormData(form));
  for (const field of OPTIONAL_FIELDS) {
    if (record[field] === "") {
      delete record[field];
    }
  }
  record.pet_id = Number(record.pet_id);
  return record;
}

async function loadRecords() {
  const records = await callApi("/health/");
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
      record.cost ?? "—", // shown exactly as the API sends it
      record.vet_name ?? "—",
    ];
    for (const value of values) {
      const cell = document.createElement("td");
      cell.textContent = value;
      row.append(cell);
    }

    const button = document.createElement("button");
    button.textContent = "Delete";
    button.addEventListener("click", () => deleteRecord(record.id));

    const cell = document.createElement("td");
    cell.append(button);
    row.append(cell);

    tableBody.append(row);
  }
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
  const recordId = record.record_id;
  delete record.record_id;

  try {
    const updated = await callApi(`/health/${recordId}`, {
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

summaryForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const data = Object.fromEntries(new FormData(summaryForm));
  const query = new URLSearchParams(data);

  document.querySelector("#monthly-cost").textContent = "—";
  document.querySelector("#yearly-cost").textContent = "—";
  document.querySelector("#next-vaccination").textContent = "—";

  try {
    const summary = await callApi(`/health/summary?${query}`);
    document.querySelector("#monthly-cost").textContent = summary.monthly_cost;
    document.querySelector("#yearly-cost").textContent = summary.yearly_cost;
    document.querySelector("#next-vaccination").textContent =
      summary.next_vaccination_due ?? "none";
    showMessage(
      `Health costs of pet ${summary.pet_id} for ${summary.month}/${summary.year}`,
    );
  } catch (error) {
    showMessage(error.message, true);
  }
});

refresh();
