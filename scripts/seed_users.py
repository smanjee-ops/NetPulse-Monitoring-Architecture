import os

from sqlalchemy import select

from app.db.database import SessionLocal, engine
from app.db.models import Base, UserRow
from app.security import hash_password


def seed_users(session, admin_password: str, viewer_password: str) -> tuple[int, int]:
    if any(len(password) < 12 or len(password) > 1024 for password in (admin_password, viewer_password)):
        raise ValueError("Both demo passwords must be between 12 and 1024 characters")
    inserted = 0
    for username, role, password in (("admin", "admin", admin_password), ("viewer", "viewer", viewer_password)):
        if session.scalar(select(UserRow).where(UserRow.username == username)) is None:
            session.add(UserRow(username=username, role=role, hashed_password=hash_password(password), is_active=True))
            inserted += 1
    session.commit()
    return inserted, 2 - inserted


def main() -> None:
    admin_password = os.getenv("DEMO_ADMIN_PASSWORD", "")
    viewer_password = os.getenv("DEMO_VIEWER_PASSWORD", "")
    if any(len(password) < 12 or len(password) > 1024 for password in (admin_password, viewer_password)):
        raise SystemExit("Set DEMO_ADMIN_PASSWORD and DEMO_VIEWER_PASSWORD locally (12-1024 characters each).")
    Base.metadata.create_all(engine)
    with SessionLocal() as session:
        inserted, skipped = seed_users(session, admin_password, viewer_password)
    print(f"Demo users: {inserted} inserted, {skipped} already present.")


if __name__ == "__main__":
    main()