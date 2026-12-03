from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Application, Status
from app.schemas import StatsSummary, WeeklyCount

router = APIRouter(prefix="/stats", tags=["stats"])

DbSession = Annotated[Session, Depends(get_db)]

SENT = {Status.applied, Status.interview, Status.offer, Status.rejected}
ANSWERED = {Status.interview, Status.offer, Status.rejected}


@router.get("/summary", response_model=StatsSummary)
def summary(db: DbSession) -> StatsSummary:
    rows = db.execute(select(Application.status, func.count()).group_by(Application.status)).all()
    by_status = {s: 0 for s in Status}  # start every status at 0
    for status_value, count in rows:
        by_status[status_value] = count

    sent = sum(by_status[s] for s in SENT)
    answered = sum(by_status[s] for s in ANSWERED)
    return StatsSummary(
        total=sum(by_status.values()),
        by_status=by_status,
        response_rate=round(answered / sent, 3) if sent else None,
    )


WEEKLY_SQL = text(
    """
    WITH weeks AS (
        SELECT generate_series(
            date_trunc('week', CAST(:today AS date))
                - (CAST(:weeks AS integer) - 1) * interval '1 week',
            date_trunc('week', CAST(:today AS date)),
            interval '1 week'
        )::date AS week_start
    )
    SELECT w.week_start, count(a.id) AS applied
    FROM weeks AS w
    LEFT JOIN applications AS a
        ON a.applied_on >= w.week_start
       AND a.applied_on < w.week_start + 7
    GROUP BY w.week_start
    ORDER BY w.week_start
    """
)


def weekly_applied_counts(db: Session, today: date, weeks: int) -> list[WeeklyCount]:
    rows = db.execute(WEEKLY_SQL, {"today": today, "weeks": weeks}).all()
    return [WeeklyCount(week_start=row.week_start, applied=row.applied) for row in rows]


@router.get("/weekly", response_model=list[WeeklyCount])
def weekly(db: DbSession, weeks: Annotated[int, Query(ge=1, le=52)] = 8) -> list[WeeklyCount]:
    return weekly_applied_counts(db, date.today(), weeks)
