from sqlalchemy import text

from app.database.session import Base, engine
from app.models import Attendance, Complaint, ComplaintStatusHistory, WageRecord, Worker


def initialize_database() -> None:
    _ = Attendance, Complaint, ComplaintStatusHistory, WageRecord, Worker
    Base.metadata.create_all(bind=engine)


def check_database_connection() -> None:
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))
