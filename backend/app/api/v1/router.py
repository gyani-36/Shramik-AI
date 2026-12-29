from fastapi import APIRouter

from app.api.v1.auth import router as auth_router
from app.api.v1.attendance import router as attendance_router
from app.api.v1.complaints import router as complaints_router
from app.api.v1.wages import router as wages_router
from app.api.v1.workers import router as workers_router

router = APIRouter()
router.include_router(auth_router)
router.include_router(workers_router)
router.include_router(attendance_router)
router.include_router(wages_router)
router.include_router(complaints_router)
