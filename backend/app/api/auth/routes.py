"""Authentication routes."""

from datetime import UTC, datetime, timedelta

from flask import Blueprint, current_app, jsonify, request
from flask_jwt_extended import (
    create_access_token,
    create_refresh_token,
    decode_token,
    get_jwt,
    get_jwt_identity,
    jwt_required,
    set_refresh_cookies,
    unset_refresh_cookies,
)
from flask_jwt_extended.exceptions import JWTExtendedException

from app.api.auth import service
from app.api.auth.schemas import LoginSchema, RegisterSchema
from app.api.dependencies import current_user
from app.extensions import limiter

auth_bp = Blueprint("auth", __name__)

# Per-IP limits that keep credential stuffing and account farming expensive
# without getting in the way of a person who mistypes a password.
LOGIN_RATE_LIMIT = "10 per minute"
REGISTER_RATE_LIMIT = "5 per minute"
REFRESH_RATE_LIMIT = "60 per minute"


def _refresh_cookie_max_age() -> int:
    """Return the refresh cookie lifetime in seconds."""
    expires = current_app.config["JWT_REFRESH_TOKEN_EXPIRES"]
    if isinstance(expires, timedelta):
        return int(expires.total_seconds())
    return int(expires)


def _issue_refresh_token(user_id: str) -> str:
    """Create a refresh token and remember its jti for rotation."""
    token = create_refresh_token(identity=user_id)
    claims = decode_token(token)
    service.store_refresh_token(
        claims["jti"],
        int(user_id),
        datetime.fromtimestamp(claims["exp"], UTC),
    )

    return token


def _presented_refresh_jti() -> str | None:
    """Return the jti of the refresh cookie, ignoring missing or bad tokens."""
    token = request.cookies.get(current_app.config["JWT_REFRESH_COOKIE_NAME"])
    if not token:
        return None

    try:
        return decode_token(token, allow_expired=True).get("jti")
    except JWTExtendedException:
        return None


@auth_bp.route("/register", methods=["POST"])
@limiter.limit(REGISTER_RATE_LIMIT)
def register():
    data = RegisterSchema().load(request.get_json(silent=True) or {})
    user = service.register_user(**data)

    return jsonify(
        {
            "message": "User created successfully",
            "user": user.to_dict(),
        }
    ), 201


@auth_bp.route("/login", methods=["POST"])
@limiter.limit(LOGIN_RATE_LIMIT)
def login():
    data = LoginSchema().load(request.get_json(silent=True) or {})
    user = service.authenticate_user(**data)

    if not user:
        return jsonify({"error": "invalid credentials"}), 401

    access_token = create_access_token(identity=str(user.id))
    refresh_token = _issue_refresh_token(str(user.id))
    response = jsonify(
        {
            "access_token": access_token,
            "user": user.to_dict(),
        }
    )
    set_refresh_cookies(response, refresh_token, max_age=_refresh_cookie_max_age())

    return response, 200


@auth_bp.route("/refresh", methods=["POST"])
@limiter.limit(REFRESH_RATE_LIMIT)
@jwt_required(refresh=True, locations=["cookies"])
def refresh():
    identity = get_jwt_identity()
    jti = get_jwt()["jti"]
    stored = service.get_refresh_token(jti)

    if stored is None:
        return jsonify({"error": "invalid token"}), 401

    if stored.revoked_at is not None:
        # A rotated or logged-out token came back: treat it as stolen and end
        # every session for that user.
        service.revoke_user_refresh_tokens(stored.user_id)
        response = jsonify({"error": "invalid token"})
        unset_refresh_cookies(response)
        return response, 401

    service.revoke_refresh_token(stored)
    refresh_token = _issue_refresh_token(identity)
    access_token = create_access_token(identity=identity)
    response = jsonify({"access_token": access_token})
    set_refresh_cookies(response, refresh_token, max_age=_refresh_cookie_max_age())

    return response, 200


@auth_bp.route("/logout", methods=["POST"])
def logout():
    jti = _presented_refresh_jti()
    if jti:
        stored = service.get_refresh_token(jti)
        if stored and stored.revoked_at is None:
            service.revoke_refresh_token(stored)

    response = jsonify({"message": "Signed out"})
    unset_refresh_cookies(response)

    return response, 200


@auth_bp.route("/me", methods=["GET"])
@jwt_required()
def get_current_user():
    user = current_user()

    return jsonify({"user": user.to_dict()}), 200
