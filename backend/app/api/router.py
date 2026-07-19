"""
Patshala AI — API Router Aggregator

Registers all domain routers under /api prefix.
Each domain router handles its own sub-routes.
"""

from fastapi import APIRouter

from app.api.auth.router import router as auth_router
from app.api.pdf.router import router as pdf_router
from app.api.courses.router import router as courses_router
from app.api.progress.router import router as progress_router
from app.api.sessions.router import router as sessions_router
from app.api.quizzes.router import router as quizzes_router
from app.api.chats.router import router as chats_router
from app.api.search.router import router as search_router
from app.api.dashboard.router import router as dashboard_router

api_router = APIRouter()

api_router.include_router(auth_router, prefix="/auth", tags=["auth"])
api_router.include_router(pdf_router, prefix="/pdf", tags=["pdf"])
api_router.include_router(courses_router, prefix="/courses", tags=["courses"])
api_router.include_router(progress_router, prefix="/progress", tags=["progress"])
api_router.include_router(sessions_router, prefix="/sessions", tags=["sessions"])
api_router.include_router(quizzes_router, prefix="", tags=["quizzes"])
api_router.include_router(chats_router, prefix="", tags=["chats"])
api_router.include_router(search_router, prefix="", tags=["search"])
api_router.include_router(dashboard_router, prefix="/dashboard", tags=["dashboard"])

