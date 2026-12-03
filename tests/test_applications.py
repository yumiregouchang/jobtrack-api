from datetime import date, timedelta

import pytest

from tests.helpers import VALID, create

# ---------- POST /applications ----------


def test_create_returns_201_and_the_saved_record(client):
    response = client.post("/applications", json=VALID)

    assert response.status_code == 201
    body = response.json()
    assert isinstance(body["id"], int)
    assert body["company"] == "Nokia"
    assert body["status"] == "saved"
    assert body["url"] == "https://jobs.example.com/nokia/123"


def test_create_records_the_first_status_event(client):
    created = create(client)

    detail = client.get(f"/applications/{created['id']}").json()

    assert [(e["from_status"], e["to_status"]) for e in detail["events"]] == [(None, "saved")]


def test_create_strips_surrounding_spaces(client):
    created = create(client, company="  Metso  ")

    assert created["company"] == "Metso"


@pytest.mark.parametrize(
    "changes, bad_field",
    [
        ({"company": None}, "company"),
        ({"company": "   "}, "company"),
        ({"role": "x" * 201}, "role"),
        ({"url": "not a url"}, "url"),
        ({"url": "ftp://example.com/file"}, "url"),
        ({"applied_on": str(date.today() + timedelta(days=1))}, "applied_on"),
        ({"status": "ghosted"}, "status"),
    ],
)
def test_create_rejects_invalid_input_with_422(client, changes, bad_field):
    response = client.post("/applications", json={**VALID, **changes})

    assert response.status_code == 422
    assert bad_field in response.json()["detail"][0]["loc"]


def test_create_duplicate_company_and_role_returns_409(client):
    create(client)

    response = client.post("/applications", json={**VALID, "company": "NOKIA"})

    assert response.status_code == 409


# ---------- GET /applications ----------


def test_list_is_newest_first(client):
    first = create(client, company="A")
    second = create(client, company="B")

    ids = [a["id"] for a in client.get("/applications").json()]

    assert ids == [second["id"], first["id"]]


def test_list_filters_by_status(client):
    create(client, company="A", status="applied")
    create(client, company="B")
    create(client, company="C", status="applied")

    companies = [a["company"] for a in client.get("/applications?status=applied").json()]

    assert companies == ["C", "A"]


def test_list_filters_by_company_ignoring_case(client):
    create(client, company="Nokia")
    create(client, company="Nordic Semiconductor")

    companies = [a["company"] for a in client.get("/applications?company=NOK").json()]

    assert companies == ["Nokia"]


def test_list_supports_limit_and_offset(client):
    for name in ["A", "B", "C"]:
        create(client, company=name)

    page = client.get("/applications?limit=2&offset=1").json()

    assert [a["company"] for a in page] == ["B", "A"]


def test_list_rejects_limit_over_200(client):
    assert client.get("/applications?limit=201").status_code == 422


# ---------- GET /applications/{id} ----------


def test_get_missing_application_returns_404(client):
    response = client.get("/applications/999999")

    assert response.status_code == 404
    assert response.json() == {"detail": "Application 999999 not found"}


# ---------- PATCH /applications/{id} ----------


def test_patch_changes_only_the_given_fields(client):
    created = create(client)

    response = client.patch(f"/applications/{created['id']}", json={"location": "Tampere"})

    assert response.status_code == 200
    body = response.json()
    assert body["location"] == "Tampere"
    assert body["role"] == VALID["role"]
    assert body["notes"] == VALID["notes"]


def test_patch_can_clear_an_optional_field(client):
    created = create(client)

    body = client.patch(f"/applications/{created['id']}", json={"notes": None}).json()

    assert body["notes"] is None


def test_patch_cannot_set_a_required_field_to_null(client):
    created = create(client)

    response = client.patch(f"/applications/{created['id']}", json={"company": None})

    assert response.status_code == 422


def test_patch_cannot_change_status(client):
    created = create(client)

    response = client.patch(f"/applications/{created['id']}", json={"status": "offer"})

    assert response.status_code == 422


def test_patch_into_a_duplicate_returns_409(client):
    create(client, company="A")
    other = create(client, company="B")

    response = client.patch(f"/applications/{other['id']}", json={"company": "a"})

    assert response.status_code == 409


def test_patch_missing_application_returns_404(client):
    assert client.patch("/applications/999999", json={"notes": "x"}).status_code == 404


# ---------- DELETE /applications/{id} ----------


def test_delete_returns_204_and_then_the_record_is_gone(client):
    created = create(client)

    response = client.delete(f"/applications/{created['id']}")

    assert response.status_code == 204
    assert response.content == b""
    assert client.get(f"/applications/{created['id']}").status_code == 404


def test_delete_missing_application_returns_404(client):
    assert client.delete("/applications/999999").status_code == 404
