from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.core.security import decode_access_token
from app.db.session import get_db
from app.models import User
from app.models.enums import UserRole

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")
optional_oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login", auto_error=False)

STAFF_ROLES = (UserRole.ADMIN, UserRole.HR_MANAGER, UserRole.RECRUITER)
MANAGER_ROLES = (UserRole.ADMIN, UserRole.HR_MANAGER)


def user_from_token(db: Session, token: str | None) -> User:
    credentials_error = HTTPException(
        status_code=401,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if not token:
        raise credentials_error
    payload = decode_access_token(token)
    if not payload or not str(payload.get("sub", "")).isdigit():
        raise credentials_error
    user = db.get(User, int(payload["sub"]))
    if user is None or not user.is_active:
        raise credentials_error
    return user


def get_current_user(
    token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)
) -> User:
    return user_from_token(db, token)


def require_roles(*roles: UserRole):
    """Role-based access control. The role is read from the DB, not from the token,
    so demoting/deactivating a user takes effect immediately."""

    def checker(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(status_code=403, detail="You do not have permission to do this")
        return user

    return checker


require_staff = require_roles(*STAFF_ROLES)
require_managers = require_roles(*MANAGER_ROLES)
