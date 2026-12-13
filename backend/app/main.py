"""Start the API."""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import settings
from app.db import create_tables, engine
from app.errors import AppError
from app.routes import documents, questions, quizzes, users

logging.basicConfig(level=logging.WARNING)
logging.getLogger("app").setLevel(logging.INFO)


@asynccontextmanager
async def lifespan(app: FastAPI):
    create_tables(engine)
    yield


app = FastAPI(title="Multimodal Study Assistant", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_url.rstrip("/")],
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(documents.router)
app.include_router(questions.router)
app.include_router(quizzes.router)
app.include_router(users.router)


@app.exception_handler(AppError)
def show_app_error(request: Request, error: AppError):
    return JSONResponse(status_code=error.status_code, content={"detail": error.message})


@app.exception_handler(RequestValidationError)
def show_input_error(request: Request, error: RequestValidationError):
    first = error.errors()[0]
    message = f"Please check the {first['loc'][-1]}: {first['msg'].rstrip('.')}."
    return JSONResponse(status_code=422, content={"detail": message})


@app.get("/health")
def health():
    return {"status": "ok"}
