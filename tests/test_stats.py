from datetime import date, timedelta

from app.models import Application, Status
from app.routers.stats import weekly_applied_counts

S = Status


def add(db_session, company, status=S.saved, applied_on=None):
    """Insert a row directly, skipping the API, to set up exact test data quickly."""
    application = Application(company=company, role="Trainee", status=status, applied_on=applied_on)
    db_session.add(application)


# ---------- /stats/summary ----------


def test_summary_of_an_empty_database(client):
    body = client.get("/stats/summary").json()

    assert body["total"] == 0
    assert body["by_status"] == {s.value: 0 for s in Status}
    assert body["response_rate"] is None  # no division by zero


def test_summary_counts_and_response_rate(client, db_session):
    add(db_session, "A", S.saved)
    add(db_session, "B", S.applied)
    add(db_session, "C", S.applied)
    add(db_session, "D", S.interview)
    add(db_session, "E", S.rejected)
    add(db_session, "F", S.withdrawn)
    db_session.commit()

    body = client.get("/stats/summary").json()

    assert body["total"] == 6
    assert body["by_status"]["applied"] == 2
    assert body["by_status"]["offer"] == 0
    # sent = applied 2 + interview 1 + rejected 1 = 4; answered = interview + rejected = 2
    assert body["response_rate"] == 0.5


# ---------- weekly_applied_counts (fixed "today", so the result never changes) ----------

TODAY = date(2026, 11, 25)  # a Wednesday; its week starts Monday 2026-11-23


def test_weekly_counts_group_by_monday(db_session):
    add(db_session, "This Monday", S.applied, date(2026, 11, 23))
    add(db_session, "Today", S.applied, date(2026, 11, 25))
    add(db_session, "Last Monday", S.applied, date(2026, 11, 16))
    add(db_session, "Last Sunday", S.applied, date(2026, 11, 22))
    add(db_session, "Too old", S.applied, date(2026, 10, 1))
    add(db_session, "Never sent", S.saved, None)
    db_session.commit()

    result = weekly_applied_counts(db_session, TODAY, weeks=3)

    assert [(w.week_start, w.applied) for w in result] == [
        (date(2026, 11, 9), 0),  # empty weeks are still listed
        (date(2026, 11, 16), 2),
        (date(2026, 11, 23), 2),
    ]


def test_weekly_counts_with_no_data_are_all_zero(db_session):
    result = weekly_applied_counts(db_session, TODAY, weeks=2)

    assert [w.applied for w in result] == [0, 0]


# ---------- /stats/weekly ----------


def test_weekly_endpoint_uses_the_current_week(client):
    body = client.get("/stats/weekly?weeks=1").json()

    this_monday = date.today() - timedelta(days=date.today().weekday())
    assert body == [{"week_start": this_monday.isoformat(), "applied": 0}]


def test_weekly_endpoint_defaults_to_8_weeks(client):
    assert len(client.get("/stats/weekly").json()) == 8


def test_weekly_endpoint_rejects_bad_week_counts(client):
    assert client.get("/stats/weekly?weeks=0").status_code == 422
    assert client.get("/stats/weekly?weeks=53").status_code == 422
