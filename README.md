# PetCare - SMD Group Project

## Project Description

PetCare is a financial and health management application where pet owners can manage their pets' health, vaccinations, vet appointments, medications and related expenses in one place.

The application will include a financial dashboard where owners can see how much they spend on each pet per month and per year.

Our group has 5 members, and each member is responsible for one module and one shared part of the application.

## Team Members and Responsibilities

| Member | GitHub Username | Module | Shared Responsibility |
|---|---|---|---|
| Tobias | @TobiasVestlyBergh | Pet Profiles | Frontend shell and dashboard |
| Reem | @reemmirza | Owners | Continuous integration |
| Javi | @JavIregui | Vaccinations & Health Records | Database |
| Daniela | @danielabachillerbracco | Vet Appointments | Cloud deployment |
| Yosua | @yoszgar | Medications & Reminders | Containers and configuration |

## Modules and Calculated Results

### 1. Pet Profiles

Allows users to register their pets and manage information such as name, age and breed.

**Calculated result:** Monthly and yearly expenses per pet by combining veterinary, health and medication costs (`GET /api/pets/{id}/expenses?year=2026&month=12`).

### 2. Owners

Manages information about pet owners and connects each owner to their pets.

**Calculated result:** Number of pets and total expenses per owner.

### 3. Vaccinations & Health Records

Keeps track of vaccinations, medical history and separately charged health expenses.

**Calculated result:** Monthly and yearly health expenses per pet and the next upcoming vaccination date (`GET /api/health/summary?pet_id=1&year=2026&month=12`). Costs are counted by `record_date`, and records without a cost are skipped. The next vaccination is the closest `next_due_date` from today on among the pet's `vaccination` records, or `null` if there is none. A health record's `cost` is only for expenses paid separately from a vet appointment (for example a vaccine bought at a pharmacy, or a lab test billed apart). If it was part of the appointment fee, `cost` stays empty, because Vet Appointments already counts it, so the same expense is not counted twice.

### 4. Vet Appointments

Manages upcoming and previous vet appointments, including appointment fees.

**Calculated result:** Number of appointments and total fees per pet (`GET /api/appointments/costs`), and the upcoming appointments from now on (`GET /api/appointments/upcoming`). Monthly and yearly fees per pet are calculated by Pet Profiles (`/api/pets/{id}/vet-costs`) from these appointments, so they are not duplicated here.

### 5. Medications & Reminders

Manages medications, purchase costs, purchase dates and reminders for upcoming treatments.

**Calculated result:** Total medication expenses per pet and the next scheduled medication dose.

Each module will include CRUD operations, automated tests, a calculated result and its own frontend page.

## Cross-module Feature

The financial dashboard will combine information from all five modules to display monthly and yearly expenses per pet, total expenses per owner and a breakdown of expenses by category. The same expense will not be counted twice.

## Shared Responsibilities

- **Tobias:** Common frontend layout, navigation and financial dashboard.
- **Reem:** GitHub Actions workflow running Ruff and pytest.
- **Javi:** Shared database, common Base, relationships and sample data.
- **Daniela:** Azure resources, cloud deployment and deployment costs.
- **Yosua:** Dockerfile, Docker Compose, environment variables and `.env.example`.

## Conventions agreement

**Stack:** Python 3.14, uv, FastAPI, SQLAlchemy and SQLite. Ruff checks the code and pytest runs the tests. Docker Compose, GitHub Actions and Azure will be used for integration and deployment.

**Package and files:** one package, `petcare`, in the folder `petcare/`, at the root of the repository.

| File | What it holds | Owner |
|---|---|---|
| `db.py` | Database connection and shared Base | Javi |
| `main.py` | FastAPI application and routers | Yosua |
| `pets.py` | Pet Profiles | Tobias |
| `owners.py` | Owners | Reem |
| `health.py` | Vaccinations & Health Records | Javi |
| `appointments.py` | Vet Appointments | Daniela |
| `medications.py` | Medications & Reminders | Yosua |

**API routes:** every module has its own router with endpoints under `/api/<module>/`.

| Module | Route |
|---|---|
| Pet Profiles | `/api/pets/` |
| Owners | `/api/owners/` |
| Vaccinations & Health Records | `/api/health/` |
| Vet Appointments | `/api/appointments/` |
| Medications & Reminders | `/api/medications/` |

**Database:** one shared SQLite database, `petcare.db`, created when the API starts. It is never committed (`*.db` is in `.gitignore`). Each module has its own table: `pets`, `owners`, `health_records`, `appointments`, `medications`.

**IDs and links:** every table has an integer `id` as its primary key. Foreign keys are named `<thing>_id`. Pets are connected to owners through `owner_id`. Health records, appointments and medications will be connected to pets through `pet_id`.

**Money:** all expenses are recorded in EUR, represented using `Decimal` in Python, stored as integer cents in the database and sent and received as decimal strings in the API. Never as a float.

**Dates:** ISO format. Dates use `YYYY-MM-DD` and dates with time use `YYYY-MM-DDTHH:MM:SS`. Monthly and yearly expenses are calculated using the relevant expense date.

**Errors:** following Session 8, Pydantic models use plain types without Field constraints or validators.

- `200`: Successful retrieval.
- `201`: Item created.
- `204`: Item deleted.
- `400`: Business rule violated.
- `404`: Resource not found.
- `422`: Missing field or incorrect data type.

## How we work in one repository

- Nobody pushes directly to `main`.
- Every change goes through a separate branch and pull request.
- Every pull request must be reviewed and approved by another member before merging using Create a merge commit.
- Each member works on their own module. Changes to shared files require approval from their owner.
- We use GitHub Issues and the project board to organize tasks.
- Ruff, formatting and automated tests must pass before merging.
- Changes affecting other modules are discussed in the team chat first.

## How to start the API

    uv sync
    uv run fastapi dev petcare/main.py

Open http://127.0.0.1:8000/docs to see and test the endpoints.

## How to run the checks

    uv run ruff check
    uv run ruff format --check
    uv run pytest

## Run the whole product with Docker

1. Copy the example settings: `cp .env.example .env`
2. Start everything: `docker compose up --build`
3. Open the app at http://localhost:8080 and the API docs at http://localhost:8000/docs
   The web container writes `config.js` at startup from `API_BASE` (set in `compose.yaml`), so the same image can point to another API address, for example in Azure.
4. Stop with `docker compose down`. Add `-v` to also delete the database volume.

Data is stored in the `petcare-data` Docker volume, so it survives restarts.

## Sample data

Adds 2 owners, 3 pets, and appointments, health records and medications with costs in November and December 2026. If the database already has owners, it adds nothing, so it is safe to run twice.

    # local
    uv run python -m petcare.seed

    # with Docker (while docker compose is running)
    docker compose exec api python -m petcare.seed

To start from an empty database, delete `petcare.db` (local) or run `docker compose down -v` (Docker).

## Azure

The team's Azure resources live in the resource group `rg-smd-g9` (created by the instructor in IE's subscription). The values come from `~/smd/azure.sh`, which is kept outside the repository:

    LOCATION=westeurope
    RG=rg-smd-g9
    ACR=petcareg9
    GH_REPO=TobiasVestlyBergh/smd-group-project

Load them in every new terminal with `source ~/smd/azure.sh`.

1. Sign in and check the subscription:

        az login --tenant 5ca2bc70-353c-4d1f-b7d7-7f2b2259df68
        az account show --output table

2. Check that the providers are registered (they were already registered in IE's subscription):

        for p in Microsoft.ContainerRegistry Microsoft.App Microsoft.OperationalInsights Microsoft.DBforPostgreSQL Microsoft.ManagedIdentity; do echo "$p: $(az provider show --namespace $p --query registrationState --output tsv)"; done

3. The resource group already exists, so check it instead of creating it:

        az group show --name "$RG" --output table

4. Create the registry (Basic tier, about USD 5 a month):

        az acr check-name --name "$ACR" --output table
        az acr create --resource-group "$RG" --name "$ACR" --sku Basic --output table

5. Sign in to the registry, then build the API image for `linux/amd64` and push it:

        az acr login --name "$ACR"
        docker build --platform linux/amd64 -t "$ACR.azurecr.io/petcare-api:manual" .
        docker push "$ACR.azurecr.io/petcare-api:manual"
        az acr repository show-tags --name "$ACR" --repository petcare-api --output table

## Remaining Milestones

**Milestone 3:** Updated financial theme, calculated results and shared responsibilities documented in the README. All modules integrated into one API and database, with `docker compose up` starting the application.

**Milestone 4:** Completed financial functionality, CRUD, tests, frontend pages and financial dashboard. Application deployed on Azure with an image built through GitHub Actions and a five-minute recorded backup demonstration.
