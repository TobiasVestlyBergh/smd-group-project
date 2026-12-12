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

function updateOverview(totals, petCount, ownerCount) {
  document.querySelector("#summary-monthly").textContent =
    formatCents(totals.monthly);

  document.querySelector("#summary-yearly").textContent =
    formatCents(totals.yearly);

  document.querySelector("#summary-pets").textContent =
    petCount;

  document.querySelector("#summary-owners").textContent =
    ownerCount;

  document.querySelector("#chart-total").textContent =
    formatCents(totals.monthly);

  const chart = document.querySelector("#expense-chart");

  const vetPercentage = totals.monthly
    ? totals.vet / totals.monthly * 100
    : 0;

  const healthPercentage = totals.monthly
    ? totals.health / totals.monthly * 100
    : 0;

  const medicationPercentage = totals.monthly
    ? totals.medications / totals.monthly * 100
    : 0;

  document.querySelector("#chart-vet").textContent =
    `${formatCents(totals.vet)} (${vetPercentage.toFixed(1)}%)`;

  document.querySelector("#chart-health").textContent =
    `${formatCents(totals.health)} (${healthPercentage.toFixed(1)}%)`;

  document.querySelector("#chart-medications").textContent =
    `${formatCents(totals.medications)} (${medicationPercentage.toFixed(1)}%)`;

  if (totals.monthly === 0) {
    chart.style.background = "#e4efe8";
  } else {
    chart.style.background = `conic-gradient(
      #34775a 0% ${vetPercentage}%,
      #92bea6 ${vetPercentage}% ${vetPercentage + healthPercentage}%,
      #d5ac71 ${vetPercentage + healthPercentage}% 100%
    )`;
  }
}

function clearOverview() {
  const fields = [
    "#summary-monthly",
    "#summary-yearly",
    "#summary-pets",
    "#summary-owners",
    "#chart-total",
    "#chart-vet",
    "#chart-health",
    "#chart-medications",
  ];

  for (const field of fields) {
    document.querySelector(field).textContent = "—";
  }

  document.querySelector("#expense-chart").style.background =
    "#e4efe8";
}

async function loadDashboard(year, month) {
  const pets = await callApi("/pets/");
  const owners = await callApi("/owners/");

  tableBody.replaceChildren();
  ownerBody.replaceChildren();

  const ownerTotals = {};

  const totals = {
    vet: 0,
    health: 0,
    medications: 0,
    monthly: 0,
    yearly: 0,
  };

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

    totals.vet += toCents(costs.monthly_vet);
    totals.health += toCents(costs.monthly_health);
    totals.medications += toCents(costs.monthly_medications);
    totals.monthly += toCents(costs.monthly_total);
    totals.yearly += toCents(costs.yearly_total);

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

  updateOverview(totals, pets.length, owners.length);
}

async function refreshDashboard() {
  const data = Object.fromEntries(new FormData(filterForm));
  const button = filterForm.querySelector("button");

  button.disabled = true;

  try {
    await loadDashboard(data.year, data.month);
    showMessage(`Expenses for ${data.month}/${data.year}`);
  } catch (error) {
    tableBody.replaceChildren();
    ownerBody.replaceChildren();
    clearOverview();
    showMessage(error.message, true);
  } finally {
    button.disabled = false;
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
