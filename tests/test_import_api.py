from pathlib import Path

from app.config import settings
from tests.helpers import create

FIXTURE = Path(__file__).parent / "fixtures" / "applications.csv"


def upload(client, data: bytes, name: str = "applications.csv"):
    return client.post("/applications/import", files={"file": (name, data, "text/csv")})


def test_import_creates_every_row(client):
    response = upload(client, FIXTURE.read_bytes())

    assert response.status_code == 200
    assert response.json() == {"created": 3, "skipped": 0, "errors": []}
    listed = client.get("/applications").json()
    assert {a["company"] for a in listed} == {"Nokia", "Metso", "Danfoss Drives"}


def test_imported_rows_get_an_imported_event(client):
    upload(client, FIXTURE.read_bytes())
    nokia = client.get("/applications?company=nokia").json()[0]

    events = client.get(f"/applications/{nokia['id']}").json()["events"]

    assert [(e["to_status"], e["note"]) for e in events] == [("applied", "imported")]


def test_importing_the_same_file_twice_skips_everything(client):
    upload(client, FIXTURE.read_bytes())

    response = upload(client, FIXTURE.read_bytes())

    assert response.json() == {"created": 0, "skipped": 3, "errors": []}
    assert len(client.get("/applications").json()) == 3


def test_duplicates_are_matched_ignoring_case(client):
    create(client, company="Nokia", role="Trainee")
    data = b"company,role\nNOKIA,trainee\nMetso,Trainee\nmetso,TRAINEE\n"

    response = upload(client, data)

    assert response.json() == {"created": 1, "skipped": 2, "errors": []}


def test_one_bad_row_means_nothing_is_saved(client):
    data = b"company,role,status\nNokia,Trainee,applied\nMetso,Trainee,ghosted\n"

    response = upload(client, data)

    assert response.status_code == 422
    body = response.json()
    assert body["created"] == 0
    assert body["errors"][0]["row"] == 3
    assert client.get("/applications").json() == []


def test_file_without_required_columns_returns_422(client):
    response = upload(client, b"company,location\nNokia,Espoo\n")

    assert response.status_code == 422
    assert response.json() == {"detail": "Missing required column(s): role"}


def test_file_over_the_size_limit_returns_413(client, monkeypatch):
    monkeypatch.setattr(settings, "max_upload_bytes", 20)

    response = upload(client, b"company,role\n" + b"A,B\n" * 10)

    assert response.status_code == 413


def test_request_without_a_file_returns_422(client):
    assert client.post("/applications/import").status_code == 422
