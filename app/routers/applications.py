from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, File, HTTPException, Query, Response, UploadFile, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import settings
from app.csv_import import CsvFormatError, parse_csv
from app.db import get_db
from app.models import Application, Status, StatusEvent
from app.schemas import (
    ApplicationCreate,
    ApplicationDetail,
    ApplicationRead,
    ApplicationUpdate,
    ImportReport,
    StatusChange,
)
from app.status_flow import InvalidTransition, check_transition

router = APIRouter(prefix="/applications", tags=["applications"])

DbSession = Annotated[Session, Depends(get_db)]


def get_application_or_404(db: Session, application_id: int, lock: bool = False) -> Application:
    # lock=True runs SELECT ... FOR UPDATE: other requests wait until we commit.
    application = db.get(Application, application_id)
    if application is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"Application {application_id} not found")
    return application


def commit_or_409(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT, "An application for this company and role already exists"
        ) from None


@router.post("", response_model=ApplicationRead, status_code=status.HTTP_201_CREATED)
def create_application(payload: ApplicationCreate, db: DbSession) -> Application:
    application = Application(**payload.model_dump())
    application.events.append(
        StatusEvent(from_status=None, to_status=application.status, note="created")
    )
    db.add(application)
    commit_or_409(db)
    db.refresh(application)
    return application


@router.get("", response_model=list[ApplicationRead])
def list_applications(
    db: DbSession,
    status_filter: Annotated[Status | None, Query(alias="status")] = None,
    company: Annotated[str | None, Query(max_length=200)] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[Application]:
    query = select(Application).order_by(Application.id.desc())
    if status_filter is not None:
        query = query.where(Application.status == status_filter)
    if company:
        query = query.where(Application.company.ilike(f"%{company}%"))
    return list(db.scalars(query.limit(limit).offset(offset)))


@router.get("/{application_id}", response_model=ApplicationDetail)
def get_application(application_id: int, db: DbSession) -> Application:
    return get_application_or_404(db, application_id)


@router.patch("/{application_id}", response_model=ApplicationRead)
def update_application(
    application_id: int, payload: ApplicationUpdate, db: DbSession
) -> Application:
    application = get_application_or_404(db, application_id)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(application, field, value)
    commit_or_409(db)
    db.refresh(application)
    return application


@router.delete("/{application_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_application(application_id: int, db: DbSession) -> None:
    application = get_application_or_404(db, application_id)
    db.delete(application)
    db.commit()


@router.post("/{application_id}/status", response_model=ApplicationDetail)
def change_status(application_id: int, payload: StatusChange, db: DbSession) -> Application:
    application = get_application_or_404(db, application_id, lock=True)
    try:
        check_transition(application.status, payload.to)
    except InvalidTransition as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from None

    application.events.append(
        StatusEvent(from_status=application.status, to_status=payload.to, note=payload.note)
    )
    if payload.to == Status.applied and application.applied_on is None:
        application.applied_on = date.today()
    application.status = payload.to
    db.commit()
    db.refresh(application)
    return application


@router.post("/import", response_model=ImportReport)
def import_csv(
    file: Annotated[UploadFile, File(description="CSV with at least company and role")],
    db: DbSession,
    response: Response,
) -> ImportReport:
    data = file.file.read(settings.max_upload_bytes + 1)
    if len(data) > settings.max_upload_bytes:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "File is larger than 1 MB")
    try:
        parsed = parse_csv(data)
    except CsvFormatError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from None

    # All or nothing: if any row is invalid, save no rows and report every problem.
    if parsed.errors:
        response.status_code = status.HTTP_422_UNPROCESSABLE_CONTENT
        return ImportReport(created=0, skipped=0, errors=parsed.errors)

    existing = {
        (company.lower(), role.lower())
        for company, role in db.execute(select(Application.company, Application.role))
    }
    created = skipped = 0
    for row in parsed.rows:
        key = (row.company.lower(), row.role.lower())
        if key in existing:  # already in the database, or earlier in this file
            skipped += 1
            continue
        existing.add(key)
        application = Application(**row.model_dump())
        application.events.append(
            StatusEvent(from_status=None, to_status=application.status, note="imported")
        )
        db.add(application)
        created += 1
    commit_or_409(db)  # a request that slipped in between still cannot create a duplicate
    return ImportReport(created=created, skipped=skipped, errors=[])
