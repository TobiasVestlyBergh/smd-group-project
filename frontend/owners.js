const message = document.querySelector("#message");
const tableBody = document.querySelector("#owners tbody");
const newForm = document.querySelector("#new-owner");
const updateForm = document.querySelector("#update-owner");
const summaryForm = document.querySelector("#summary");

function showMessage(text, isError = false) {
  message.textContent = text;
  message.className = isError ? "error" : "";
}

// The phone is optional: an empty box means "no phone", not an empty text.
function ownerFromForm(form) {
  const owner = Object.fromEntries(new FormData(form));
  if (owner.phone === "") {
    delete owner.phone;
  }
  return owner;
}

async function loadOwners() {
  const owners = await callApi("/owners/");
  tableBody.replaceChildren();

  for (const owner of owners) {
    const row = document.createElement("tr");

    for (const value of [owner.id, owner.name, owner.email, owner.phone ?? "—"]) {
      const cell = document.createElement("td");
      cell.textContent = value;
      row.append(cell);
    }

    const button = document.createElement("button");
    button.textContent = "Delete";
    button.addEventListener("click", () => deleteOwner(owner.id));

    const cell = document.createElement("td");
    cell.append(button);
    row.append(cell);

    tableBody.append(row);
  }
}

async function refresh() {
  try {
    await loadOwners();
  } catch (error) {
    showMessage(error.message, true);
  }
}

async function deleteOwner(id) {
  try {
    await callApi(`/owners/${id}`, { method: "DELETE" });
    showMessage(`Deleted owner ${id}`);
    await refresh();
  } catch (error) {
    showMessage(error.message, true);
  }
}

newForm.addEventListener("submit", async (event) => {
  event.preventDefault();

  try {
    const created = await callApi("/owners/", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(ownerFromForm(newForm)),
    });
    showMessage(`Added owner ${created.id}`);
    newForm.reset();
    await refresh();
  } catch (error) {
    showMessage(error.message, true);
  }
});

updateForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const owner = ownerFromForm(updateForm);
  const ownerId = owner.owner_id;
  delete owner.owner_id;

  try {
    const updated = await callApi(`/owners/${ownerId}`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(owner),
    });
    showMessage(`Updated owner ${updated.id}`);
    updateForm.reset();
    await refresh();
  } catch (error) {
    showMessage(error.message, true);
  }
});

summaryForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const data = Object.fromEntries(new FormData(summaryForm));
  const path = data.year
    ? `/owners/${data.owner_id}/summary?year=${data.year}`
    : `/owners/${data.owner_id}/summary`;

  document.querySelector("#pet-count").textContent = "—";
  document.querySelector("#total-spent").textContent = "—";

  try {
    const summary = await callApi(path);
    document.querySelector("#pet-count").textContent = summary.pet_count;
    document.querySelector("#total-spent").textContent = summary.total_spent;
    const period = summary.year ? `in ${summary.year}` : "in total";
    showMessage(`Spending of owner ${summary.owner_id} ${period}`);
  } catch (error) {
    showMessage(error.message, true);
  }
});

refresh();
