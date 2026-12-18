from fastapi import APIRouter

from app.api.routes import account, auth, chat, exams, exercises, feedback, languages, placement, profile, reports, system, teacher, vocab, week10, week12

# API nghiệp vụ có phiên bản.
api_router = APIRouter(prefix="/api/v1")
api_router.include_router(auth.router)
api_router.include_router(profile.router)
api_router.include_router(profile.me_router)
api_router.include_router(account.router)
api_router.include_router(languages.router)
api_router.include_router(chat.router)
api_router.include_router(placement.router)
api_router.include_router(system.router)
api_router.include_router(exercises.router)
api_router.include_router(exams.router)
api_router.include_router(feedback.router)
api_router.include_router(week10.router)
api_router.include_router(vocab.router)
api_router.include_router(week12.router)
api_router.include_router(teacher.router)
api_router.include_router(reports.router)
