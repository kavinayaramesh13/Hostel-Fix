import os
from flask import Flask, flash, redirect, render_template, request, url_for
from flask_wtf.csrf import CSRFError
from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from config import Config
from extensions import csrf, db
from routes.auth import auth_bp
from routes.main import main_bp
from routes.student import student_bp
from routes.technician import technician_bp
from routes.warden import warden_bp
from utils import get_current_user


def create_app(config_class=Config) -> Flask:
    """Application factory for HostelFix."""
    app = Flask(__name__)
    app.config.from_object(config_class)

    db.init_app(app)
    csrf.init_app(app)

    # Register blueprints
    app.register_blueprint(auth_bp)
    app.register_blueprint(main_bp)
    app.register_blueprint(student_bp)
    app.register_blueprint(warden_bp)
    app.register_blueprint(technician_bp)

    @app.context_processor
    def inject_globals():
        return {"current_user": get_current_user()}

    @app.after_request
    def apply_security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        return response

    @app.errorhandler(CSRFError)
    def handle_csrf_error(error):
        flash("Your form session expired or was invalid. Please try again.", "warning")
        return redirect(request.referrer or url_for("auth.login"))

    @app.errorhandler(403)
    def forbidden(_error):
        return render_template("errors/403.html"), 403

    @app.errorhandler(404)
    def not_found(_error):
        return render_template("errors/404.html"), 404

    @app.errorhandler(500)
    def internal_error(_error):
        db.session.rollback()
        return render_template("errors/500.html"), 500

    with app.app_context():
        try:
            db.session.execute(text("SELECT 1"))
            db.create_all()
        except OperationalError as exc:
            app.logger.error(
                "Could not connect to PostgreSQL (%s). Ensure PostgreSQL is running and "
                "hostelfix_db credentials in .env are correct. Details: %s",
                app.config["SQLALCHEMY_DATABASE_URI"].split("@")[-1],
                exc,
            )

    return app


app = create_app()

if __name__ == "__main__":
    host = os.getenv("FLASK_HOST", "127.0.0.1")
    port = int(os.getenv("FLASK_PORT", "5000"))
    app.run(host=host, port=port, debug=app.config["DEBUG"])
