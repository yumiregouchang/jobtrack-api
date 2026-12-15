# JobTrack API

![CI](https://github.com/yumiregouchang/jobtrack-api/actions/workflows/ci.yml/badge.svg)

A REST API for tracking my own job applications: status changes with history,
CSV import from my spreadsheet, and weekly statistics.

Built with Python 3.12, FastAPI, SQLAlchemy 2, PostgreSQL 16, Docker Compose,
pytest and GitHub Actions.

![API docs](docs/swagger.png)

## Run it

    docker compose up --build

Then open http://localhost:8000/docs.

## Develop and test

    docker compose up -d db
    python -m venv .venv
    .venv\Scripts\activate          # macOS/Linux: source .venv/bin/activate
    pip install -r requirements-dev.txt
    pytest --cov=app                # 85 tests, 100% coverage
    uvicorn app.main:app --reload

Tests use a separate `jobtrack_test` database and roll back after each test.

## API

| Method | Path | What it does |
| --- | --- | --- |
| POST | /applications | Create an application (409 if company + role already exists) |
| GET | /applications | List, filter by `status` and `company`, paginate with `limit` / `offset` |
| GET | /applications/{id} | One application with its status history |
| PATCH | /applications/{id} | Change only the fields you send |
| DELETE | /applications/{id} | Delete an application and its history |
| POST | /applications/{id}/status | Move to a new status (409 if the move is not allowed) |
| POST | /applications/import | Import a CSV file (all or nothing, duplicates skipped) |
| GET | /stats/summary | Count per status and response rate |
| GET | /stats/weekly?weeks=8 | Applications sent per week, empty weeks included |

## Design decisions

- **Status rules are a table.** `saved -> applied -> interview -> offer`, with `rejected`
  and `withdrawn` as final states. The check is a pure function with its own tests. The
  endpoint locks the row (`SELECT ... FOR UPDATE`), checks the move, writes the history
  and updates the status in one transaction.
- **Duplicates are stopped by the database.** A unique index on `lower(company), lower(role)`
  makes "Nokia" and "nokia" the same, even when two requests arrive at once.
- **CSV import is all or nothing.** Each row is validated with the same Pydantic schema as
  the API. One bad row means nothing is saved, and every error is reported with the row
  number Excel shows. Importing the same file twice changes nothing. Excel exports with a
  BOM, semicolons and Finnish dates (24.11.2026) are accepted.
- **Response rate** = (interview + offer + rejected) / (applied + interview + offer + rejected).
  Saved and withdrawn applications are left out.
- **Tests run against real PostgreSQL**, not SQLite, because the weekly query uses
  `generate_series` and `date_trunc`. Each test runs inside a transaction that is rolled back.
- **"Today" is a parameter** of the weekly query, so tests use a fixed date.

## Acknowledgements

Built with guidance from Claude (Anthropic), which helped with the step-by-step plan, explanations and debugging.

## Next steps

- Database migrations with Alembic instead of `create_all`
- Authentication, so more than one person can use it
- A small frontend
