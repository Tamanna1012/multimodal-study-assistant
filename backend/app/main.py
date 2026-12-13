"""Start the API."""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.auth import create_demo_user
from app.config import settings
from app.db import SessionLocal, create_tables, engine
from app.errors import AppError
from app.routes import documents, questions

logging.basicConfig(level=logging.WARNING)
logging.getLogger("app").setLevel(logging.INFO)


@asynccontextmanager
async def lifespan(app: FastAPI):
    create_tables(engine)
    with SessionLocal() as db:
        create_demo_user(db)
    yield


app = FastAPI(title="Multimodal Study Assistant", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_url],
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(documents.router)
app.include_router(questions.router)


@app.exception_handler(AppError)
def show_app_error(request: Request, error: AppError):
    return JSONResponse(status_code=error.status_code, content={"detail": error.message})


@app.get("/health")
def health():
    return {"status": "ok"}
