"""Authentication business logic."""

from datetime import datetime

from app.exceptions import ConflictError, NotFoundError
from app.extensions import db
from app.models import RefreshToken, User, utc_now


def register_user(email: str, password: str) -> User:
    """Create a user with the client role."""
    if User.query.filter_by(email=email).first():
        raise ConflictError("email already registered")

    user = User(email=email, role="client")
    user.set_password(password)

    db.session.add(user)
    db.session.commit()

    return user


def authenticate_user(email: str, password: str) -> User | None:
    """Return the user when the credentials are valid."""
    user = User.query.filter_by(email=email).first()

    if not user or not user.check_password(password):
        return None

    return user


def get_user(user_id: str | int) -> User:
    """Find a user by id or raise NotFoundError."""
    user = db.session.get(User, int(user_id))

    if not user:
        raise NotFoundError("user not found")

    return user


def store_refresh_token(jti: str, user_id: int, expires_at: datetime) -> None:
    """Record a freshly issued refresh token, dropping already expired ones."""
    RefreshToken.query.filter(RefreshToken.expires_at < utc_now()).delete()
    db.session.add(
        RefreshToken(jti=jti, user_id=user_id, expires_at=expires_at)
    )
    db.session.commit()


def get_refresh_token(jti: str) -> RefreshToken | None:
    """Return the stored refresh token with that jti, if any."""
    return RefreshToken.query.filter_by(jti=jti).first()


def revoke_refresh_token(token: RefreshToken) -> None:
    """Mark a single refresh token as no longer valid."""
    token.revoked_at = utc_now()
    db.session.commit()


def revoke_user_refresh_tokens(user_id: int) -> None:
    """Revoke every active refresh token for a user."""
    RefreshToken.query.filter_by(user_id=user_id, revoked_at=None).update(
        {"revoked_at": utc_now()}
    )
    db.session.commit()
