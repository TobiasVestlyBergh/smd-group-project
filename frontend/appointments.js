const message = document.querySelector("#message");
const tableBody = document.querySelector("#appointments tbody");
const filterForm = document.querySelector("#filter");
const newForm = document.querySelector("#new-appointment");
const updateForm = document.querySelector("#update-appointment");
const upcomingBody = document.querySelector("#upcoming tbody");
const costsBody = document.querySelector("#costs tbody");

function showMessage(text, isError = false) {
  message.textContent = text;
  message.className = isError ? "error" : "";
}

async function loadAppointments(petId = "") {
  const path = petId ? `/appointments/?pet_id=${petId}` : "/appointments/";
  const appointments = await callApi(path);
  tableBody.replaceChildren();
  for (const appointment of appointments) {
    const row = document.createElement("tr");
    const values = [
      appointment.id,
      appointment.pet_id,
      appointment.scheduled_at,
      appointment.vet_name,
      appointment.reason,
      appointment.cost ?? "—",
    ];
    for (const value of values) {
      const cell = document.createElement("td");
      cell.textContent = value;
      row.append(cell);
    }
    row.lastChild.className = "amount";

    const button = document.createElement("button");
    button.textContent = "Delete";
    button.addEventListener("click", () => deleteAppointment(appointment.id));
    const actions = document.createElement("td");
    actions.append(button);
    row.append(actions);

    tableBody.append(row);
  }
}

function addRow(body, values, amountColumns) {
  const row = document.createElement("tr");
  values.forEach((value, index) => {
    const cell = document.createElement("td");
    cell.textContent = value;
    if (amountColumns.includes(index)) {
      cell.className = "amount";
    }
    row.append(cell);
  });
  body.append(row);
}

function addEmptyRow(body, columns, text) {
  const row = document.createElement("tr");
  const cell = document.createElement("td");
  cell.colSpan = columns;
  cell.textContent = text;
  row.append(cell);
  body.append(row);
}

async function loadUpcoming(petId = "") {
  const path = petId
    ? `/appointments/upcoming?pet_id=${petId}`
    : "/appointments/upcoming";
  const appointments = await callApi(path);
  upcomingBody.replaceChildren();
  if (appointments.length === 0) {
    addEmptyRow(upcomingBody, 5, "No upcoming appointments");
  }
  for (const appointment of appointments) {
    const values = [
      appointment.scheduled_at,
      appointment.pet_id,
      appointment.vet_name,
      appointment.reason,
      appointment.cost ?? "—",
    ];
    addRow(upcomingBody, values, [4]);
  }
}

async function loadCosts() {
  const costs = await callApi("/appointments/costs");
  costsBody.replaceChildren();
  if (costs.length === 0) {
    addEmptyRow(costsBody, 3, "No appointments yet");
  }
  for (const pet of costs) {
    addRow(costsBody, [pet.pet_id, pet.appointments, pet.total], [1, 2]);
  }
}

async function refresh() {
  try {
    const petId = new FormData(filterForm).get("pet_id");
    await loadAppointments(petId);
    await loadUpcoming(petId);
    await loadCosts();
  } catch (error) {
    showMessage(error.message, true);
  }
}

async function deleteAppointment(id) {
  try {
    await callApi(`/appointments/${id}`, { method: "DELETE" });
    showMessage(`Deleted appointment ${id}`);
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

newForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const appointment = Object.fromEntries(new FormData(newForm));
  if (appointment.cost === "") {
    delete appointment.cost;
  }
  try {
    const created = await callApi("/appointments/", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(appointment),
    });
    showMessage(`Added appointment ${created.id}`);
    newForm.reset();
    await refresh();
  } catch (error) {
    showMessage(error.message, true);
  }
});

updateForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const appointment = Object.fromEntries(new FormData(updateForm));
  const id = appointment.appointment_id;
  delete appointment.appointment_id;
  if (appointment.cost === "") {
    delete appointment.cost;
  }
  try {
    const updated = await callApi(`/appointments/${id}`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(appointment),
    });
    showMessage(`Updated appointment ${updated.id}`);
    updateForm.reset();
    await refresh();
  } catch (error) {
    showMessage(error.message, true);
  }
});

refresh();
