"""Who is making the request.

There is no login yet, so everyone is the demo user. Real login replaces this
file later, and the routes will not need to change.
"""

from sqlalchemy.orm import Session

from app.models import User

DEMO_USER_ID = 1


def create_demo_user(db: Session) -> None:
    if db.get(User, DEMO_USER_ID) is None:
        db.add(User(id=DEMO_USER_ID, email="demo@example.com"))
        db.commit()


def get_current_user_id() -> int:
    return DEMO_USER_ID
