from datetime import date

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.core.errors import ApiError
from app.models.base import utc_now
from app.models.wage_record import WageRecord
from app.models.worker import Worker
from app.schemas.common import WageStatus, WageTotals
from app.schemas.wage_record import WageRecordCreate, WageRecordRead


def create_wage_record(db: Session, request: WageRecordCreate) -> WageRecord:
    worker = db.get(Worker, request.worker_id)
    if worker is None:
        raise ApiError(404, "NOT_FOUND", "Worker not found.")

    status = _payment_status(
        request.amount_paid_paise,
        request.amount_pending_paise,
    )
    record = WageRecord(
        worker_id=worker.id,
        project_id=request.project_id,
        project=worker.project if request.project_id == worker.project_id else None,
        period_start=request.period_start,
        period_end=request.period_end,
        days_worked=request.days_worked,
        gross_amount_paise=request.gross_amount_paise,
        deductions_paise=request.deductions_paise,
        net_amount_paise=request.net_amount_paise,
        amount_paid_paise=request.amount_paid_paise,
        amount_pending_paise=request.amount_pending_paise,
        currency=request.currency,
        status=status.value,
        paid_at=utc_now() if status == WageStatus.PAID and request.amount_paid_paise else None,
    )
    db.add(record)
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise ApiError(409, "CONFLICT", "The wage record conflicts with stored data.") from error
    return get_wage_record(db, record.id)


def get_wage_record(db: Session, wage_id: str) -> WageRecord:
    record = db.scalar(
        select(WageRecord)
        .options(joinedload(WageRecord.worker))
        .where(WageRecord.id == wage_id)
    )
    if record is None:
        raise ApiError(404, "NOT_FOUND", "Wage record not found.")
    return record


def list_wage_records(
    db: Session,
    *,
    page: int,
    page_size: int,
    worker_id: str | None,
    project_id: str | None,
    period_start: date | None,
    period_end: date | None,
    status: WageStatus | None,
) -> tuple[list[WageRecordRead], int, WageTotals]:
    filters = []
    if worker_id:
        filters.append(WageRecord.worker_id == worker_id)
    if project_id:
        filters.append(WageRecord.project_id == project_id)
    if period_start:
        filters.append(WageRecord.period_end >= period_start)
    if period_end:
        filters.append(WageRecord.period_start <= period_end)
    if status:
        filters.append(WageRecord.status == status.value)

    total = db.scalar(
        select(func.count()).select_from(WageRecord).where(*filters)
    ) or 0
    records = db.scalars(
        select(WageRecord)
        .options(joinedload(WageRecord.worker))
        .where(*filters)
        .order_by(WageRecord.period_end.desc(), WageRecord.id)
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    totals_row = db.execute(
        select(
            func.coalesce(func.sum(WageRecord.gross_amount_paise), 0),
            func.coalesce(func.sum(WageRecord.net_amount_paise), 0),
            func.coalesce(func.sum(WageRecord.amount_paid_paise), 0),
            func.coalesce(func.sum(WageRecord.amount_pending_paise), 0),
        ).where(*filters)
    ).one()
    totals = WageTotals(
        gross_amount_paise=int(totals_row[0]),
        net_amount_paise=int(totals_row[1]),
        amount_paid_paise=int(totals_row[2]),
        amount_pending_paise=int(totals_row[3]),
    )
    return [wage_record_response(record) for record in records], total, totals


def _payment_status(amount_paid_paise: int, amount_pending_paise: int) -> WageStatus:
    if amount_pending_paise == 0:
        return WageStatus.PAID
    if amount_paid_paise > 0:
        return WageStatus.PARTIALLY_PAID
    return WageStatus.PENDING


def wage_record_response(record: WageRecord) -> WageRecordRead:
    daily_wage = (
        record.gross_amount_paise / record.days_worked / 100
        if record.days_worked
        else None
    )
    return WageRecordRead(
        id=record.id,
        worker_id=record.worker_id,
        worker=record.worker.name,
        project_id=record.project_id,
        project=record.project,
        period_start=record.period_start,
        period_end=record.period_end,
        days_worked=record.days_worked,
        daily_wage=daily_wage,
        gross_amount_paise=record.gross_amount_paise,
        deductions_paise=record.deductions_paise,
        net_amount_paise=record.net_amount_paise,
        amount_paid_paise=record.amount_paid_paise,
        amount_pending_paise=record.amount_pending_paise,
        pending_wage=record.amount_pending_paise / 100,
        currency=record.currency,
        status=record.status,
        paid_at=record.paid_at,
        created_at=record.created_at,
        updated_at=record.updated_at,
    )
