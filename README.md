PetCare - SMD Group Project

Project Description

PetCare is an application where pet owners can manage all the important information about their pets in one place.

The idea is to make it easier for pet owners to keep track of their pets health, vaccinations, vet appointments and medications. Instead of having the information in different places, they can have everything organized in one application.

Our group has 5 members, and each member will be responsible for developing one part of the application. We also have different responsibilities to make sure the project is organized and everyone contributes.

Team Members and Responsibilities

| Member | GitHub Username | Module | Shared Responsibility |
|---|---|---|---|
| Tobias | @TobiasVestlyBergh | Pet Profiles | GitHub repository and project board |
| Reem | @reemmirza | Owners | Documentation |
| Javi | @JavIregui | Vaccinations & Health Records | Database |
| Daniela | @danielabachillerbracco | Vet Appointments | Testing |
| Yosua | @yoszgar | Medications & Reminders | API integration |

1. Pet Profiles

This module will allow users to add their pets and manage their information, such as name, age, breed and other details.

2. Owners

This module will manage the information about the pet owners and connect each owner to their pets.

3. Vaccinations & Health Records

This module will allow users to keep track of their pets vaccinations, medical history and other important health information.

4. Vet Appointments

This module will help users keep track of their vet appointments, including upcoming and previous appointments.

5. Medications & Reminders

This module will allow users to keep track of their pets medications and when they need to take them. It will also help remind owners about upcoming treatments.

Project Organization

We will use GitHub to organize the project and keep track of our progress. Each member will work on their own module, but we will also work together to make sure everything works as one application.

We will use GitHub Issues and the project board to manage our tasks and see what still needs to be done.

## Conventions agreement

**Stack:** Python 3.14, uv, FastAPI, SQLAlchemy and SQLite. Ruff checks the code, and pytest will run the tests.

**Package and files:** one package, `petcare`, in the folder `petcare/`, at the root of the repository.

| File | What it holds | Owner |
|---|---|---|
| `db.py` | the database connection and the shared `Base` for all tables | Javi |
| `main.py` | the FastAPI app, which includes the router of every module | Yosua |
| `pets.py` | Pet Profiles | Tobias |
| `owners.py` | Owners | Reem |
| `health.py` | Vaccinations & Health Records | Javi |
| `appointments.py` | Vet Appointments | Daniela |
| `medications.py` | Medications & Reminders | Yosua |

**API routes:** every module has its own router under `/api/<module>/`, with at least `POST` (create one item, answers `201`) and `GET` (list the items, answers `200`):

| Module | Route |
|---|---|
| Pet Profiles | `/api/pets/` |
| Owners | `/api/owners/` |
| Vaccinations & Health Records | `/api/health/` |
| Vet Appointments | `/api/appointments/` |
| Medications & Reminders | `/api/medications/` |

**Database:** one shared SQLite database, `petcare.db`, created when the API starts. It is never committed (`*.db` is in `.gitignore`). Each module has its main entity as a table: `pets`, `owners`, `health_records`, `appointments`, `medications`.

**IDs and links:** every table has an integer `id` as its primary key. A link to another table is a foreign key named `<thing>_id`. Each pet has exactly one owner: the `pets` table has `owner_id`, a foreign key to `owners.id`. Health records, appointments and medications each have `pet_id`, which will become a foreign key to `pets.id`.

**Money:** stored as a whole number of cents (an integer), and sent and received in the API as a decimal string, such as `"45.00"`. Never as a float.

**Dates:** ISO format. A date is `YYYY-MM-DD` (`2026-12-01`), and a date with a time is `YYYY-MM-DDTHH:MM:SS` (`2026-12-01T10:30:00`).

**Errors:** we follow the two kinds of invalid request from Session 8. `422` means the data has the wrong shape: a missing field or a wrong type, such as a date written `31/03/2026`. Pydantic answers it automatically, so our Pydantic models use plain types only (`name: str`, `age: int`), with no `Field(...)` limits or validators. `400` means the data breaks a business rule, such as an empty name, a negative age or an end date before the start date: each module checks it in its own code and stops with `HTTPException(400, "message")`. `404` means something doesn't exist, such as an `owner_id` with no owner.

## How we work in one repository

- Nobody pushes to `main`. Every change goes through a pull request from its own branch: `feature/<module>` for a module, `docs/<topic>` for documentation.
- Each module arrives through its own pull request, opened by the owner of the module.
- Every pull request is reviewed and approved by at least one other member before it is merged, and it is merged with **Create a merge commit**.
- Each member changes only their own module's file. A change to a shared file (`db.py`, `main.py`, `pyproject.toml`, `uv.lock`) needs the approval of its owner.
- `uv run ruff check` must pass before a pull request is opened.
- Changes that affect another module (a new field, a renamed route) are discussed in the team chat first.

## How to start the API

    uv sync
    uv run fastapi dev petcare/main.py

Then open http://127.0.0.1:8000/docs to see and try every endpoint.
