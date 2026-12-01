"""Flask application factory."""

from flask import Flask
from flask_cors import CORS

from app.config import get_config
from app.errors import register_error_handlers
from app.extensions import db, jwt, limiter, migrate
from app.logging import configure_logging, register_request_logging


def _parse_cors_origins(value: str | list[str]) -> str | list[str]:
    """Normalize the configured CORS origins."""
    if isinstance(value, str):
        if value.strip() == "*":
            return "*"
        return [origin.strip() for origin in value.split(",") if origin.strip()]
    return value


def create_app(test_config: dict | None = None) -> Flask:
    """Create and configure the Flask application.

    Args:
        test_config: Extra settings for tests. They are applied after the
            environment configuration and take precedence over it.
    """
    app = Flask(__name__)

    config_name = "testing" if test_config and test_config.get("TESTING") else None
    app.config.from_object(get_config(config_name))
    if test_config:
        app.config.update(test_config)

    configure_logging(app)

    db.init_app(app)
    jwt.init_app(app)
    migrate.init_app(app, db)
    limiter.init_app(app)
    CORS(
        app,
        origins=_parse_cors_origins(app.config["CORS_ORIGINS"]),
        supports_credentials=True,
    )

    register_error_handlers(app)

    from app.api.auth.routes import auth_bp
    from app.api.tickets.routes import tickets_bp
    from app.api.users.routes import users_bp

    app.register_blueprint(auth_bp, url_prefix="/api/auth")
    app.register_blueprint(tickets_bp, url_prefix="/api/tickets")
    app.register_blueprint(users_bp, url_prefix="/api/users")

    register_request_logging(app)

    @app.route("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    # Only the in-memory test database uses this shortcut; dev and prod run migrations.
    if app.config.get("CREATE_TABLES"):
        with app.app_context():
            db.create_all()

    return app
