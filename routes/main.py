from flask import Blueprint, abort, jsonify, redirect, render_template, url_for
from sqlalchemy.orm import joinedload

from models import TECHNICIAN_ALLOWED_TRANSITIONS, Complaint, User
from utils import (
    build_dashboard_stats,
    get_current_user,
    get_scoped_complaint_query,
    login_required,
)

main_bp = Blueprint("main", __name__)


@main_bp.route("/")
def index():
    if get_current_user() is not None:
        return redirect(url_for("main.dashboard"))
    return redirect(url_for("auth.login"))


@main_bp.route("/dashboard")
@login_required
def dashboard():
    user = get_current_user()
    stats = build_dashboard_stats(user)

    recent_complaints = (
        get_scoped_complaint_query(user)
        .options(joinedload(Complaint.technician))
        .order_by(Complaint.created_at.desc())
        .limit(8)
        .all()
    )

    technician_count = 0
    if user.is_warden:
        technician_count = User.query.filter_by(role="TECHNICIAN").count()

    return render_template(
        "dashboard.html",
        stats=stats,
        recent_complaints=recent_complaints,
        technician_count=technician_count,
    )


@main_bp.route("/api/dashboard-stats")
@login_required
def api_dashboard_stats():
    """Return live JSON complaint statistics for dashboard cards and Chart.js."""
    user = get_current_user()
    stats = build_dashboard_stats(user)
    return jsonify(stats)


@main_bp.route("/complaints/<int:complaint_id>")
@login_required
def complaint_details(complaint_id: int):
    """Display full complaint details enforcing role-based visibility."""
    user = get_current_user()
    complaint = (
        Complaint.query.options(
            joinedload(Complaint.student),
            joinedload(Complaint.technician),
        )
        .filter_by(id=complaint_id)
        .first()
    )
    if complaint is None:
        abort(404)

    if user.is_student and complaint.student_id != user.id:
        abort(403)
    if user.is_technician and complaint.technician_id != user.id:
        abort(403)

    allowed_next_statuses = (
        TECHNICIAN_ALLOWED_TRANSITIONS.get(complaint.status, ())
        if user.is_technician
        else ()
    )

    return render_template(
        "complaint_details.html",
        complaint=complaint,
        allowed_next_statuses=allowed_next_statuses,
    )
