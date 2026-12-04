from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import get_current_user, unauthorized
from app.db.database import get_session
from app.db.models import UserRow
from app.schemas import LoginRequest, TokenResponse, UserResponse
from app.security import DUMMY_HASH, create_access_token, verify_password


router = APIRouter(prefix="/auth", tags=["authentication"])


@router.post("/login", response_model=TokenResponse)
def login(credentials: LoginRequest, session: Session = Depends(get_session)) -> TokenResponse:
    user = session.scalar(select(UserRow).where(UserRow.username == credentials.username))
    valid = verify_password(credentials.password.get_secret_value(), user.hashed_password if user else DUMMY_HASH)
    if not user or not valid or not user.is_active:
        raise unauthorized()
    return TokenResponse(access_token=create_access_token(user.id))


@router.get("/me", response_model=UserResponse)
def profile(user: UserRow = Depends(get_current_user)) -> UserRow:
    return user