"""Sign up and log in."""

from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.auth import check_login, create_token, get_current_user, hash_password
from app.errors import AppError
from app.models import User
from app.routes.documents import Db

router = APIRouter(prefix="/users", tags=["users"])


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class SignUpIn(LoginIn):
    password: str = Field(min_length=8, max_length=128)


class SessionOut(BaseModel):
    email: str
    token: str


class UserOut(BaseModel):
    email: str


def start_session(user: User) -> SessionOut:
    return SessionOut(email=user.email, token=create_token(user.id))


@router.post("", status_code=201, response_model=SessionOut)
def sign_up(body: SignUpIn, db: Db):
    user = User(email=body.email.lower(), password_hash=hash_password(body.password))
    db.add(user)
    try:
        db.commit()
    except IntegrityError as error:  # The database allows each email only once.
        raise AppError(409, "This email already has an account. Please log in.") from error
    return start_session(user)


@router.post("/login", response_model=SessionOut)
def log_in(body: LoginIn, db: Db):
    email = body.email.lower()
    user = db.scalar(select(User).where(User.email == email))
    check_login(user, email, body.password)
    return start_session(user)


@router.get("/me", response_model=UserOut)
def who_am_i(user: Annotated[User, Depends(get_current_user)]):
    return user
