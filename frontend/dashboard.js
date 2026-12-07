const message = document.querySelector("#message");
const tableBody = document.querySelector("#dashboard tbody");
const filterForm = document.querySelector("#cost-filter");

function showMessage(text, isError = false) {
  message.textContent = text;
  message.className = isError ? "error" : "";
}

async function loadDashboard(year, month) {
  const pets = await callApi("/pets/");
  tableBody.replaceChildren();

  for (const pet of pets) {
    const costs = await callApi(
      `/pets/${pet.id}/vet-costs?year=${year}&month=${month}`
    );

    const row = document.createElement("tr");

    const values = [
      pet.name,
      `€${costs.monthly_cost}`,
      `€${costs.yearly_cost}`,
    ];

    for (const value of values) {
      const cell = document.createElement("td");
      cell.textContent = value;
      row.append(cell);
    }

    tableBody.append(row);
  }
}

filterForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const data = Object.fromEntries(new FormData(filterForm));

  try {
    await loadDashboard(data.year, data.month);
    showMessage(`Veterinary costs for ${data.month}/${data.year}`);
  } catch (error) {
    tableBody.replaceChildren();
    showMessage(error.message, true);
  }
});