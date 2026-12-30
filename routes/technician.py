from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from sqlalchemy.exc import SQLAlchemyError

from extensions import db
from models import PRIORITY_LEVELS, STATUS_LEVELS, Complaint
from utils import apply_complaint_filters, get_current_user, roles_required

technician_bp = Blueprint("technician", __name__, url_prefix="/technician")


@technician_bp.route("/tasks")
@roles_required("TECHNICIAN")
def tasks():
    user = get_current_user()
    base_query = Complaint.query.filter(Complaint.technician_id == user.id)

    filtered_query, search, status, priority = apply_complaint_filters(
        base_query,
        search=request.args.get("search", ""),
        status=request.args.get("status", ""),
        priority=request.args.get("priority", ""),
    )

    complaints = filtered_query.order_by(Complaint.updated_at.desc()).all()

    task_counts = {
        "assigned": Complaint.query.filter_by(
            technician_id=user.id, status="ASSIGNED"
        ).count(),
        "in_progress": Complaint.query.filter_by(
            technician_id=user.id, status="IN_PROGRESS"
        ).count(),
        "resolved": Complaint.query.filter_by(
            technician_id=user.id, status="RESOLVED"
        ).count(),
    }

    return render_template(
        "technician_tasks.html",
        complaints=complaints,
        search=search,
        status=status,
        priority=priority,
        statuses=("ASSIGNED", "IN_PROGRESS", "RESOLVED"),
        all_statuses=STATUS_LEVELS,
        priorities=PRIORITY_LEVELS,
        task_counts=task_counts,
    )


@technician_bp.route("/tasks/<int:complaint_id>/update", methods=["POST"])
@roles_required("TECHNICIAN")
def update_task_status(complaint_id: int):
    user = get_current_user()
    complaint = db.session.get(Complaint, complaint_id)
    if complaint is None:
        abort(404)

    # Technicians cannot access or modify complaints assigned to others.
    if complaint.technician_id != user.id:
        abort(403)

    new_status = (request.form.get("status") or "").strip().upper()
    resolution_note = (request.form.get("resolution_note") or "").strip()
    redirect_to = request.form.get("redirect_to") or "tasks"

    fallback_url = (
        url_for("main.complaint_details", complaint_id=complaint.id)
        if redirect_to == "details"
        else url_for("technician.tasks")
    )

    if len(resolution_note) > 2000:
        flash("Work update / resolution note must be 2000 characters or fewer.", "danger")
        return redirect(fallback_url)

    # Allow saving a work update note without changing status if status matches current
    # (only while IN_PROGRESS), otherwise enforce strict forward workflow.
    if new_status == complaint.status and complaint.status == "IN_PROGRESS":
        if not resolution_note:
            flash("Please enter a work update note before saving.", "warning")
            return redirect(fallback_url)
        complaint.resolution_note = resolution_note
        try:
            db.session.commit()
        except SQLAlchemyError:
            db.session.rollback()
            flash("Could not save work update due to a database error.", "danger")
            return redirect(fallback_url)
        flash(f"Work update saved for complaint {complaint.code}.", "success")
        return redirect(fallback_url)

    if not complaint.can_technician_transition_to(new_status):
        flash(
            f"Invalid status transition from {complaint.status} to {new_status or 'UNKNOWN'}. "
            "Allowed flow is ASSIGNED → IN_PROGRESS → RESOLVED.",
            "danger",
        )
        return redirect(fallback_url)

    if new_status == "RESOLVED" and not resolution_note and not complaint.resolution_note:
        flash(
            "Please add a brief resolution note describing the fix before marking this complaint RESOLVED.",
            "warning",
        )
        return redirect(fallback_url)

    complaint.status = new_status
    if resolution_note:
        complaint.resolution_note = resolution_note

    try:
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        flash("Could not update complaint status due to a database error.", "danger")
        return redirect(fallback_url)

    flash(
        f"Complaint {complaint.code} status updated to {new_status}.",
        "success",
    )
    return redirect(fallback_url)
