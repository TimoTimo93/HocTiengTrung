import os
from fastapi import FastAPI
from .migrations import ensure_schema
from .db import db_conn
from fastapi.middleware.cors import CORSMiddleware
from .routes.courses import router as courses_router
from .routes.units import router as units_router
from .routes.lessons import router as lessons_router
from .routes.vocab import router as vocab_router
from .routes.domains import router as domains_router
from .routes.dictionary import router as dictionary_router
from .routes.community import router as community_router
from .routes.quizzes import router as quizzes_router
from .routes.srs import router as srs_router
from .routes.settings import router as settings_router
from .routes.chengyu import router as chengyu_router
from .routes.auth import router as auth_router
from .routes.practice import router as practice_router
from .routes.goals import router as goals_router
from .routes.stats import router as stats_router
from .routes.challenges import router as challenges_router
from .routes.recommendations import router as recommendations_router
from .routes.coach import router as coach_router
from .routes.achievements import router as achievements_router
from .routes.placement import router as placement_router
from .routes.arena import router as arena_router

app = FastAPI(title="Chinese HSK Platform API", version="0.1.0")

origins = os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in origins if o.strip()],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("startup")
def _startup_migrations():
    with db_conn() as conn:
        ensure_schema(conn)

@app.get("/health")
def health():
    return {"ok": True}

app.include_router(courses_router)
app.include_router(units_router)
app.include_router(lessons_router)
app.include_router(vocab_router)
app.include_router(domains_router)
app.include_router(dictionary_router)
app.include_router(community_router)
app.include_router(auth_router)
app.include_router(practice_router)
app.include_router(goals_router)
app.include_router(stats_router)
app.include_router(challenges_router)
app.include_router(recommendations_router)
app.include_router(coach_router)
app.include_router(achievements_router)
app.include_router(placement_router)
app.include_router(arena_router)

app.include_router(quizzes_router)
app.include_router(settings_router)
app.include_router(srs_router)

app.include_router(chengyu_router)
