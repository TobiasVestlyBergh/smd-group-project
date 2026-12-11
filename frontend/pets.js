const message = document.querySelector("#message");
const tableBody = document.querySelector("#pets tbody");
const newForm = document.querySelector("#new-pet");
const updateForm = document.querySelector("#update-pet");
const costsForm = document.querySelector("#vet-costs");

function showMessage(text, isError = false) {
  message.textContent = text;
  message.className = isError ? "error" : "";
}

async function loadPets() {
  const pets = await callApi("/pets/");
  tableBody.replaceChildren();

  for (const pet of pets) {
    const row = document.createElement("tr");

    for (const value of [
      pet.id,
      pet.name,
      pet.age,
      pet.breed,
      pet.owner_id,
    ]) {
      const cell = document.createElement("td");
      cell.textContent = value;
      row.append(cell);
    }

    const button = document.createElement("button");
    button.textContent = "Delete";
    button.addEventListener("click", () => deletePet(pet.id));

    const cell = document.createElement("td");
    cell.append(button);
    row.append(cell);

    tableBody.append(row);
  }
}

async function refresh() {
  try {
    await loadPets();
  } catch (error) {
    showMessage(error.message, true);
  }
}

async function deletePet(id) {
  try {
    await callApi(`/pets/${id}`, { method: "DELETE" });
    showMessage(`Deleted pet ${id}`);
    await refresh();
  } catch (error) {
    showMessage(error.message, true);
  }
}

newForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const pet = Object.fromEntries(new FormData(newForm));

  try {
    const created = await callApi("/pets/", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(pet),
    });

    showMessage(`Added pet ${created.id}`);
    newForm.reset();
    await refresh();
  } catch (error) {
    showMessage(error.message, true);
  }
});

updateForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const pet = Object.fromEntries(new FormData(updateForm));
  const petId = pet.pet_id;
  delete pet.pet_id;

  try {
    const updated = await callApi(`/pets/${petId}`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(pet),
    });

    showMessage(`Updated pet ${updated.id}`);
    updateForm.reset();
    await refresh();
  } catch (error) {
    showMessage(error.message, true);
  }
});

costsForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const data = Object.fromEntries(new FormData(costsForm));

  document.querySelector("#monthly-vet").textContent = "—";
  document.querySelector("#monthly-health").textContent = "—";
  document.querySelector("#monthly-medications").textContent = "—";
  document.querySelector("#monthly-cost").textContent = "—";
  document.querySelector("#yearly-cost").textContent = "—";

  try {
    const costs = await callApi(
      `/pets/${data.pet_id}/expenses?year=${data.year}&month=${data.month}`
    );

    document.querySelector("#monthly-vet").textContent =
      costs.monthly_vet;
    document.querySelector("#monthly-health").textContent =
      costs.monthly_health;
    document.querySelector("#monthly-medications").textContent =
      costs.monthly_medications;
    document.querySelector("#monthly-cost").textContent =
      costs.monthly_total;
    document.querySelector("#yearly-cost").textContent =
      costs.yearly_total;

    showMessage(`Expenses for pet ${data.pet_id}`);
  } catch (error) {
    showMessage(error.message, true);
  }
});

const today = new Date();
costsForm.elements.year.value = today.getFullYear();
costsForm.elements.month.value = today.getMonth() + 1;

refresh();