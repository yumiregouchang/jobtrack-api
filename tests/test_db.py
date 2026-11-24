from sqlalchemy import text

from app.db import engine, get_db


def test_can_connect_to_database():
    with engine.connect() as conn:
        assert conn.execute(text("SELECT 1")).scalar_one() == 1


def test_tests_use_the_test_database():
    with engine.connect() as conn:
        name = conn.execute(text("SELECT current_database()")).scalar_one()

        assert name == "jobtrack_test"


def test_get_db_gives_a_working_session():
    sessions = get_db()
    session = next(sessions)

    assert session.execute(text("SELECT 1")).scalar_one() == 1
    sessions.close()  # runs the "finally" block, which closes the session
