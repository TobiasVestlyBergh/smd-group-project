const message = document.querySelector("#message");
const tableBody = document.querySelector("#dashboard tbody");
const ownerBody = document.querySelector("#owner-dashboard tbody");
const filterForm = document.querySelector("#cost-filter");

function showMessage(text, isError = false) {
  message.textContent = text;
  message.className = isError ? "error" : "";
}

function toCents(amount) {
  const [euros, cents = ""] = amount.split(".");
  return Number(euros) * 100 + Number(cents.padEnd(2, "0"));
}

function formatCents(amount) {
  const digits = String(amount).padStart(3, "0");
  return `€${digits.slice(0, -2)}.${digits.slice(-2)}`;
}

function addRow(body, values) {
  const row = document.createElement("tr");

  for (const value of values) {
    const cell = document.createElement("td");
    cell.textContent = value;
    row.append(cell);
  }

  body.append(row);
}

async function loadDashboard(year, month) {
  const pets = await callApi("/pets/");
  const owners = await callApi("/owners/");

  tableBody.replaceChildren();
  ownerBody.replaceChildren();

  const ownerTotals = {};

  for (const owner of owners) {
    ownerTotals[owner.id] = {
      name: owner.name,
      pets: 0,
      monthly: 0,
      yearly: 0,
    };
  }

  for (const pet of pets) {
    const costs = await callApi(
      `/pets/${pet.id}/expenses?year=${year}&month=${month}`
    );

    const owner = ownerTotals[pet.owner_id];

    owner.pets += 1;
    owner.monthly += toCents(costs.monthly_total);
    owner.yearly += toCents(costs.yearly_total);

    addRow(tableBody, [
      pet.name,
      owner.name,
      `€${costs.monthly_vet}`,
      `€${costs.monthly_health}`,
      `€${costs.monthly_medications}`,
      `€${costs.monthly_total}`,
      `€${costs.yearly_total}`,
    ]);
  }

  for (const owner of Object.values(ownerTotals)) {
    addRow(ownerBody, [
      owner.name,
      owner.pets,
      formatCents(owner.monthly),
      formatCents(owner.yearly),
    ]);
  }
}

async function refreshDashboard() {
  const data = Object.fromEntries(new FormData(filterForm));

  try {
    await loadDashboard(data.year, data.month);
    showMessage(`Expenses for ${data.month}/${data.year}`);
  } catch (error) {
    tableBody.replaceChildren();
    ownerBody.replaceChildren();
    showMessage(error.message, true);
  }
}

filterForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  await refreshDashboard();
});

const today = new Date();
filterForm.elements.year.value = today.getFullYear();
filterForm.elements.month.value = today.getMonth() + 1;

refreshDashboard();