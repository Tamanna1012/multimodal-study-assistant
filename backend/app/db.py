"""Database connection."""

import ssl

from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.config import settings


class Base(DeclarativeBase):
    pass


def build_engine(database_url: str):
    if not database_url:
        raise RuntimeError("DATABASE_URL is missing. Copy .env.example to .env and fill it in.")

    url = make_url(database_url)
    if url.get_backend_name() == "sqlite":
        return create_engine(url, connect_args={"check_same_thread": False})

    # Neon gives a link ending in ?sslmode=require. The pg8000 driver does not
    # read that option, so we remove it and turn on verified SSL ourselves.
    url = url.set(drivername="postgresql+pg8000", query={})
    return create_engine(
        url,
        connect_args={"ssl_context": ssl.create_default_context()},
        pool_pre_ping=True,  # Neon sleeps when idle, so check before each use.
    )


engine = build_engine(settings.database_url)
SessionLocal = sessionmaker(bind=engine)


def get_db():
    with SessionLocal() as db:
        yield db
