import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.models import Application, Status, StatusEvent


def test_new_application_gets_defaults(db_session):
    application = Application(company="Nokia", role="Summer Trainee")
    db_session.add(application)
    db_session.commit()

    assert application.id is not None
    assert application.status == Status.saved
    assert application.created_at is not None


def test_company_and_role_must_be_unique_ignoring_case(db_session):
    db_session.add(Application(company="Nokia", role="Summer Trainee"))
    db_session.commit()

    db_session.add(Application(company="NOKIA", role="summer trainee"))
    with pytest.raises(IntegrityError):
        db_session.commit()


def test_same_company_with_another_role_is_allowed(db_session):
    db_session.add_all(
        [
            Application(company="Nokia", role="Summer Trainee"),
            Application(company="Nokia", role="Test Automation Trainee"),
        ]
    )
    db_session.commit()

    assert len(db_session.scalars(select(Application)).all()) == 2


def test_deleting_an_application_deletes_its_events(db_session):
    application = Application(company="Metso", role="Software Trainee")
    application.events.append(StatusEvent(from_status=None, to_status=Status.saved))
    db_session.add(application)
    db_session.commit()

    db_session.delete(application)
    db_session.commit()

    assert db_session.scalars(select(StatusEvent)).all() == []


def test_each_test_starts_with_empty_tables(db_session):
    # The tests above added rows. If rollback works, none of them are left.
    assert db_session.scalars(select(Application)).all() == []
