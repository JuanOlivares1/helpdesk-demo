"""Authentication routes."""

from datetime import timedelta

from flask import Blueprint, current_app, jsonify, request
from flask_jwt_extended import (
    create_access_token,
    create_refresh_token,
    get_jwt_identity,
    jwt_required,
    set_refresh_cookies,
    unset_refresh_cookies,
)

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
    refresh_token = create_refresh_token(identity=str(user.id))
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
    access_token = create_access_token(identity=get_jwt_identity())

    return jsonify({"access_token": access_token}), 200


@auth_bp.route("/logout", methods=["POST"])
def logout():
    response = jsonify({"message": "Signed out"})
    unset_refresh_cookies(response)

    return response, 200


@auth_bp.route("/me", methods=["GET"])
@jwt_required()
def get_current_user():
    user = current_user()

    return jsonify({"user": user.to_dict()}), 200
