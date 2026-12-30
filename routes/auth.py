from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from extensions import db
from models import User
from utils import (
    get_current_user,
    is_safe_redirect_url,
    validate_email,
    validate_password,
)

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if get_current_user() is not None:
        return redirect(url_for("main.dashboard"))

    if request.method == "POST":
        email = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""

        email_error = validate_email(email)
        if email_error:
            flash(email_error, "danger")
            return render_template("login.html", email=email), 400

        if not password:
            flash("Password is required.", "danger")
            return render_template("login.html", email=email), 400

        user = User.query.filter_by(email=email).first()
        if user is None or not user.check_password(password):
            flash("Invalid email or password. Please try again.", "danger")
            return render_template("login.html", email=email), 401

        session.clear()
        session.permanent = True
        session["user_id"] = user.id
        session["user_role"] = user.role

        flash(f"Welcome back, {user.name}!", "success")
        next_page = request.args.get("next") or request.form.get("next")
        if is_safe_redirect_url(next_page):
            return redirect(next_page)
        return redirect(url_for("main.dashboard"))

    return render_template("login.html", email="")


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if get_current_user() is not None:
        return redirect(url_for("main.dashboard"))

    form_data = {"name": "", "email": ""}

    if request.method == "POST":
        name = (request.form.get("name") or "").strip()
        email = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""
        confirm_password = request.form.get("confirm_password") or ""
        requested_role = (request.form.get("role") or "STUDENT").strip().upper()

        form_data = {"name": name, "email": email}
        errors: list[str] = []

        if not name or len(name) < 2:
            errors.append("Full name is required (at least 2 characters).")
        elif len(name) > 120:
            errors.append("Full name must be 120 characters or fewer.")

        email_error = validate_email(email)
        if email_error:
            errors.append(email_error)

        password_error = validate_password(password, min_length=8)
        if password_error:
            errors.append(password_error)
        elif password != confirm_password:
            errors.append("Password and confirm password do not match.")

        # Security requirement: self-registration is strictly limited to STUDENT.
        if requested_role != "STUDENT":
            errors.append(
                "Self-registration is only available for STUDENT accounts. "
                "Warden and Technician accounts must be created by an existing Warden."
            )

        if not errors and User.query.filter_by(email=email).first() is not None:
            errors.append("An account with this email address already exists.")

        if errors:
            for err in errors:
                flash(err, "danger")
            return render_template("register.html", form_data=form_data), 400

        new_user = User(name=name, email=email, role="STUDENT")
        new_user.set_password(password)

        try:
            db.session.add(new_user)
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            flash("An account with this email address already exists.", "danger")
            return render_template("register.html", form_data=form_data), 400
        except SQLAlchemyError:
            db.session.rollback()
            flash("Unable to create your account right now due to a database error.", "danger")
            return render_template("register.html", form_data=form_data), 500

        flash("Account created successfully! Please sign in with your credentials.", "success")
        return redirect(url_for("auth.login"))

    return render_template("register.html", form_data=form_data)


@auth_bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    flash("You have been signed out safely.", "info")
    return redirect(url_for("auth.login"))
