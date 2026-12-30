import re
from functools import wraps
from urllib.parse import urljoin, urlparse

from flask import abort, flash, g, redirect, request, session, url_for
from sqlalchemy import func, or_

from extensions import db
from models import (
    COMPLAINT_CATEGORIES,
    PRIORITY_LEVELS,
    STATUS_LEVELS,
    Complaint,
    User,
)

EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")
ROOM_REGEX = re.compile(r"^[A-Za-z0-9][A-Za-z0-9\-\/ ]{0,19}$")


def get_current_user() -> User | None:
    """Load and cache the logged-in user for the current request."""
    if hasattr(g, "current_user"):
        return g.current_user

    user_id = session.get("user_id")
    if not user_id:
        g.current_user = None
        return None

    user = db.session.get(User, user_id)
    if user is None:
        session.clear()
    g.current_user = user
    return user


def login_required(view):
    """Require an authenticated session before accessing a view."""

    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if get_current_user() is None:
            flash("Please sign in to access this page.", "warning")
            return redirect(url_for("auth.login", next=request.path))
        return view(*args, **kwargs)

    return wrapped_view


def roles_required(*allowed_roles):
    """Restrict a route to specific user roles."""

    def decorator(view):
        @wraps(view)
        def wrapped_view(*args, **kwargs):
            user = get_current_user()
            if user is None:
                flash("Please sign in to access this page.", "warning")
                return redirect(url_for("auth.login", next=request.path))
            if user.role not in allowed_roles:
                abort(403)
            return view(*args, **kwargs)

        return wrapped_view

    return decorator


def is_safe_redirect_url(target: str | None) -> bool:
    """Prevent open redirects by allowing only same-origin relative URLs."""
    if not target:
        return False
    ref_url = urlparse(request.host_url)
    test_url = urlparse(urljoin(request.host_url, target))
    return test_url.scheme in ("http", "https") and ref_url.netloc == test_url.netloc


def validate_email(email: str) -> str | None:
    if not email:
        return "Email address is required."
    if len(email) > 150 or not EMAIL_REGEX.match(email):
        return "Please enter a valid email address."
    return None


def validate_password(password: str, min_length: int = 8) -> str | None:
    if not password:
        return "Password is required."
    if len(password) < min_length:
        return f"Password must be at least {min_length} characters long."
    if len(password) > 128:
        return "Password must be 128 characters or fewer."
    return None


def normalize_room_number(raw: str) -> str:
    """Normalize room number whitespace and casing."""
    return re.sub(r"\s+", " ", raw.strip()).upper()


def validate_complaint_form(
    student_name: str,
    room_number: str,
    category: str,
    description: str,
    priority: str,
) -> list[str]:
    """Validate complaint submission/edit inputs and return user-facing error messages."""
    errors: list[str] = []

    if not student_name or len(student_name) < 2:
        errors.append("Student name is required (at least 2 characters).")
    elif len(student_name) > 120:
        errors.append("Student name must be 120 characters or fewer.")

    if not room_number:
        errors.append("Room number is required.")
    elif not ROOM_REGEX.match(room_number) or not any(ch.isdigit() for ch in room_number):
        errors.append(
            "Enter a valid hostel room number containing digits (e.g., A-101, B204, 305)."
        )

    if category not in COMPLAINT_CATEGORIES:
        errors.append("Please select a valid complaint category.")

    if not description or len(description) < 10:
        errors.append("Description must be at least 10 characters explaining the issue.")
    elif len(description) > 2000:
        errors.append("Description must be 2000 characters or fewer.")

    if priority not in PRIORITY_LEVELS:
        errors.append("Please select a valid priority level (LOW, MEDIUM, or HIGH).")

    return errors


def apply_complaint_filters(query, search: str, status: str, priority: str):
    """Apply parameterized SQLAlchemy search and filter conditions."""
    search_clean = (search or "").strip()
    if search_clean:
        pattern = f"%{search_clean}%"
        query = query.filter(
            or_(
                Complaint.room_number.ilike(pattern),
                Complaint.category.ilike(pattern),
            )
        )

    status_clean = (status or "").strip().upper()
    if status_clean in STATUS_LEVELS:
        query = query.filter(Complaint.status == status_clean)

    priority_clean = (priority or "").strip().upper()
    if priority_clean in PRIORITY_LEVELS:
        query = query.filter(Complaint.priority == priority_clean)

    return query, search_clean, status_clean if status_clean in STATUS_LEVELS else "", priority_clean if priority_clean in PRIORITY_LEVELS else ""


def get_scoped_complaint_query(user: User):
    """Return a base Complaint query restricted strictly to what the user role may see."""
    query = Complaint.query
    if user.is_student:
        return query.filter(Complaint.student_id == user.id)
    if user.is_technician:
        return query.filter(Complaint.technician_id == user.id)
    return query


def build_dashboard_stats(user: User) -> dict:
    """Compute live dashboard statistics directly from PostgreSQL."""
    base_query = get_scoped_complaint_query(user)

    total = base_query.count()
    pending = base_query.filter(Complaint.status == "PENDING").count()
    assigned = base_query.filter(Complaint.status == "ASSIGNED").count()
    in_progress = base_query.filter(Complaint.status == "IN_PROGRESS").count()
    resolved = base_query.filter(Complaint.status == "RESOLVED").count()
    high_priority = base_query.filter(Complaint.priority == "HIGH").count()

    status_counts = {key: 0 for key in STATUS_LEVELS}
    for status_val, count in (
        base_query.with_entities(Complaint.status, func.count(Complaint.id))
        .group_by(Complaint.status)
        .all()
    ):
        if status_val in status_counts:
            status_counts[status_val] = int(count)

    priority_counts = {key: 0 for key in PRIORITY_LEVELS}
    for priority_val, count in (
        base_query.with_entities(Complaint.priority, func.count(Complaint.id))
        .group_by(Complaint.priority)
        .all()
    ):
        if priority_val in priority_counts:
            priority_counts[priority_val] = int(count)

    category_counts = {key: 0 for key in COMPLAINT_CATEGORIES}
    for cat_val, count in (
        base_query.with_entities(Complaint.category, func.count(Complaint.id))
        .group_by(Complaint.category)
        .all()
    ):
        if cat_val in category_counts:
            category_counts[cat_val] = int(count)

    return {
        "total": total,
        "pending": pending,
        "assigned": assigned,
        "in_progress": in_progress,
        "resolved": resolved,
        "high_priority": high_priority,
        "status_distribution": status_counts,
        "priority_distribution": priority_counts,
        "category_distribution": category_counts,
    }
