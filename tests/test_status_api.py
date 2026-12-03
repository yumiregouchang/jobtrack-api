from datetime import date

from tests.helpers import create


def move(client, application_id, to, note=None):
    return client.post(f"/applications/{application_id}/status", json={"to": to, "note": note})


def test_valid_moves_update_status_and_history(client):
    app_id = create(client)["id"]

    move(client, app_id, "applied")
    response = move(client, app_id, "interview", note="Phone screen on Friday")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "interview"
    assert [(e["from_status"], e["to_status"]) for e in body["events"]] == [
        (None, "saved"),
        ("saved", "applied"),
        ("applied", "interview"),
    ]
    assert body["events"][-1]["note"] == "Phone screen on Friday"


def test_moving_to_applied_fills_in_todays_date(client):
    app_id = create(client)["id"]

    body = move(client, app_id, "applied").json()

    assert body["applied_on"] == date.today().isoformat()


def test_moving_to_applied_keeps_an_existing_date(client):
    app_id = create(client, applied_on="2026-11-02")["id"]

    body = move(client, app_id, "applied").json()

    assert body["applied_on"] == "2026-11-02"


def test_invalid_move_returns_409_and_changes_nothing(client):
    app_id = create(client)["id"]

    response = move(client, app_id, "offer")

    assert response.status_code == 409
    assert "Allowed: applied, withdrawn" in response.json()["detail"]
    detail = client.get(f"/applications/{app_id}").json()
    assert detail["status"] == "saved"
    assert len(detail["events"]) == 1


def test_unknown_status_returns_422(client):
    app_id = create(client)["id"]

    assert move(client, app_id, "ghosted").status_code == 422


def test_moving_a_missing_application_returns_404(client):
    assert move(client, 999999, "applied").status_code == 404
