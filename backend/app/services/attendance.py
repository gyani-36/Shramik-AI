from datetime import date

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.core.auth import Principal, Role
from app.core.errors import ApiError
from app.models.attendance import Attendance
from app.models.worker import Worker
from app.schemas.attendance import AttendanceCreate
from app.schemas.common import AttendanceStatus


def create_attendance(
    db: Session,
    request: AttendanceCreate,
    principal: Principal,
) -> Attendance:
    worker = db.get(Worker, request.worker_id)
    if worker is None:
        raise ApiError(404, "NOT_FOUND", "Worker not found.")
    project_id = request.project_id or worker.project_id
    if principal.role == Role.SITE_SUPERVISOR and project_id not in principal.project_ids:
        raise ApiError(403, "FORBIDDEN", "The worker is outside your project scope.")

    record = Attendance(
        worker_id=worker.id,
        project_id=project_id,
        project=worker.project if project_id == worker.project_id else None,
        date=request.date,
        status=request.status.value,
        check_in=request.check_in,
        check_out=request.check_out,
        source="admin" if principal.role == Role.ADMIN else "supervisor",
        note=request.note,
    )
    db.add(record)
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise ApiError(
            409,
            "CONFLICT",
            "An attendance record already exists for this worker and date.",
        ) from error
    return get_attendance(db, record.id)


def get_attendance(db: Session, attendance_id: str) -> Attendance:
    record = db.scalar(
        select(Attendance)
        .options(joinedload(Attendance.worker))
        .where(Attendance.id == attendance_id)
    )
    if record is None:
        raise ApiError(404, "NOT_FOUND", "Attendance record not found.")
    return record


def list_attendance(
    db: Session,
    *,
    page: int,
    page_size: int,
    worker_id: str | None,
    project_id: str | None,
    from_date: date | None,
    to_date: date | None,
    status: AttendanceStatus | None,
    project_ids: frozenset[str] | None,
) -> tuple[list[Attendance], int]:
    filters = []
    if worker_id:
        filters.append(Attendance.worker_id == worker_id)
    if project_id:
        filters.append(Attendance.project_id == project_id)
    if from_date:
        filters.append(Attendance.date >= from_date)
    if to_date:
        filters.append(Attendance.date <= to_date)
    if status:
        filters.append(Attendance.status == status.value)
    if project_ids is not None:
        filters.append(Attendance.project_id.in_(project_ids))

    total = db.scalar(
        select(func.count()).select_from(Attendance).where(*filters)
    ) or 0
    records = db.scalars(
        select(Attendance)
        .options(joinedload(Attendance.worker))
        .where(*filters)
        .order_by(Attendance.date.desc(), Attendance.id)
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return list(records), total
