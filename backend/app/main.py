from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.admin_routes import admin_router
from app.api.auth_routes import auth_router
from app.api.routes import router
from app.api.ws_routes import ws_router
import os

from app.models.database import async_session_factory, init_db
from app.models.user import User
from app.services.auth import get_user_by_email, hash_password
from app.services.openrouter import get_client

ADMIN_EMAIL = os.environ.get("ADMIN_EMAIL", "admin@agenticidp.local")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "admin1234")


async def _seed_admin() -> None:
    async with async_session_factory() as session:
        existing = await get_user_by_email(session, ADMIN_EMAIL)
        if not existing:
            session.add(User(
                email=ADMIN_EMAIL,
                hashed_password=hash_password(ADMIN_PASSWORD),
                role="admin",
            ))
            await session.commit()
        elif existing.role != "admin":
            existing.role = "admin"
            await session.commit()


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    await _seed_admin()
    get_client()
    yield
    await get_client().close()


app = FastAPI(
    title="AgenticIDP",
    description="Self-Healing Multi-Agent Document Intelligence Platform",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(admin_router)
app.include_router(router)
app.include_router(ws_router)
