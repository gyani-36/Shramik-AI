from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.models.wage_record import WageRecord
from app.models.worker import Worker
from app.schemas.common import RegistrationStatus
from app.schemas.worker import WorkerCreate, WorkerRead


def create_worker(db: Session, request: WorkerCreate) -> Worker:
    worker = Worker(
        **request.model_dump(exclude={"language"}),
        language=request.language.value,
        registration_status=RegistrationStatus.PENDING_VERIFICATION.value,
    )
    db.add(worker)
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise ApiError(
            409,
            "CONFLICT",
            "A worker with this phone number already exists.",
        ) from error
    db.refresh(worker)
    return worker


def get_worker(db: Session, worker_id: str) -> Worker:
    worker = db.get(Worker, worker_id)
    if worker is None:
        raise ApiError(404, "NOT_FOUND", "Worker not found.")
    return worker


def list_workers(
    db: Session,
    *,
    page: int,
    page_size: int,
    search: str | None,
    project_id: str | None,
    registration_status: RegistrationStatus | None,
    project_ids: frozenset[str] | None = None,
) -> tuple[list[WorkerRead], int]:
    filters = []
    if search:
        pattern = f"%{search.strip()}%"
        filters.append(
            or_(
                Worker.id.ilike(pattern),
                Worker.name.ilike(pattern),
                Worker.phone.ilike(pattern),
                Worker.project.ilike(pattern),
            )
        )
    if project_id:
        filters.append(Worker.project_id == project_id)
    if registration_status:
        filters.append(Worker.registration_status == registration_status.value)
    if project_ids is not None:
        filters.append(Worker.project_id.in_(project_ids))

    total = db.scalar(select(func.count()).select_from(Worker).where(*filters)) or 0
    workers = db.scalars(
        select(Worker)
        .where(*filters)
        .order_by(Worker.created_at.desc(), Worker.id)
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return _worker_responses(db, workers), total


def worker_response(db: Session, worker: Worker) -> WorkerRead:
    return _worker_responses(db, [worker])[0]


def _worker_responses(db: Session, workers: list[Worker]) -> list[WorkerRead]:
    if not workers:
        return []

    worker_ids = [worker.id for worker in workers]
    pending_rows = db.execute(
        select(
            WageRecord.worker_id,
            func.coalesce(func.sum(WageRecord.amount_pending_paise), 0),
        )
        .where(WageRecord.worker_id.in_(worker_ids))
        .group_by(WageRecord.worker_id)
    ).all()
    pending_by_worker = {
        worker_id: int(amount_pending_paise) / 100
        for worker_id, amount_pending_paise in pending_rows
    }
    return [
        WorkerRead(
            id=worker.id,
            name=worker.name,
            phone=worker.phone,
            project=worker.project,
            project_id=worker.project_id,
            role=worker.role,
            employment_type=worker.employment_type,
            joined=worker.joined,
            language=worker.language,
            attendance=None,
            daily_wage=None,
            pending_wage=pending_by_worker.get(worker.id, 0),
            registration_status=worker.registration_status,
            created_at=worker.created_at,
            updated_at=worker.updated_at,
        )
        for worker in workers
    ]
