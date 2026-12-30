from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import joinedload

from extensions import db
from models import COMPLAINT_CATEGORIES, PRIORITY_LEVELS, STATUS_LEVELS, Complaint
from utils import (
    apply_complaint_filters,
    get_current_user,
    normalize_room_number,
    roles_required,
    validate_complaint_form,
)

student_bp = Blueprint("student", __name__, url_prefix="/student")


@student_bp.route("/complaints")
@roles_required("STUDENT")
def my_complaints():
    user = get_current_user()
    base_query = (
        Complaint.query.options(joinedload(Complaint.technician))
        .filter(Complaint.student_id == user.id)
    )

    filtered_query, search, status, priority = apply_complaint_filters(
        base_query,
        search=request.args.get("search", ""),
        status=request.args.get("status", ""),
        priority=request.args.get("priority", ""),
    )

    complaints = filtered_query.order_by(Complaint.created_at.desc()).all()

    return render_template(
        "complaints.html",
        page_title="My Complaints",
        page_subtitle="Track, search, and manage the maintenance requests you submitted.",
        complaints=complaints,
        search=search,
        status=status,
        priority=priority,
        statuses=STATUS_LEVELS,
        priorities=PRIORITY_LEVELS,
        categories=COMPLAINT_CATEGORIES,
        list_endpoint=url_for("student.my_complaints"),
        is_warden_view=False,
    )


@student_bp.route("/complaints/new", methods=["GET", "POST"])
@roles_required("STUDENT")
def add_complaint():
    user = get_current_user()
    form_data = {
        "student_name": user.name,
        "room_number": "",
        "category": "",
        "description": "",
        "priority": "MEDIUM",
    }

    if request.method == "POST":
        student_name = (request.form.get("student_name") or "").strip()
        room_number = normalize_room_number(request.form.get("room_number") or "")
        category = (request.form.get("category") or "").strip()
        description = (request.form.get("description") or "").strip()
        priority = (request.form.get("priority") or "").strip().upper()

        form_data = {
            "student_name": student_name,
            "room_number": room_number,
            "category": category,
            "description": description,
            "priority": priority,
        }

        errors = validate_complaint_form(
            student_name, room_number, category, description, priority
        )
        if errors:
            for err in errors:
                flash(err, "danger")
            return (
                render_template(
                    "add_complaint.html",
                    categories=COMPLAINT_CATEGORIES,
                    priorities=PRIORITY_LEVELS,
                    form_data=form_data,
                ),
                400,
            )

        complaint = Complaint(
            student_id=user.id,
            student_name=student_name,
            room_number=room_number,
            category=category,
            description=description,
            priority=priority,
            status="PENDING",
            technician_id=None,
            resolution_note=None,
        )

        try:
            db.session.add(complaint)
            db.session.commit()
        except SQLAlchemyError:
            db.session.rollback()
            flash("Could not submit your complaint due to a database error.", "danger")
            return (
                render_template(
                    "add_complaint.html",
                    categories=COMPLAINT_CATEGORIES,
                    priorities=PRIORITY_LEVELS,
                    form_data=form_data,
                ),
                500,
            )

        flash(
            f"Complaint {complaint.code} submitted successfully with status PENDING.",
            "success",
        )
        return redirect(url_for("student.my_complaints"))

    return render_template(
        "add_complaint.html",
        categories=COMPLAINT_CATEGORIES,
        priorities=PRIORITY_LEVELS,
        form_data=form_data,
    )


@student_bp.route("/complaints/<int:complaint_id>/edit", methods=["GET", "POST"])
@roles_required("STUDENT")
def edit_complaint(complaint_id: int):
    user = get_current_user()
    complaint = db.session.get(Complaint, complaint_id)
    if complaint is None:
        abort(404)
    if complaint.student_id != user.id:
        abort(403)

    if complaint.status != "PENDING":
        flash(
            f"Complaint {complaint.code} is already {complaint.status} and can no longer be edited by students.",
            "warning",
        )
        return redirect(url_for("main.complaint_details", complaint_id=complaint.id))

    if request.method == "POST":
        student_name = (request.form.get("student_name") or "").strip()
        room_number = normalize_room_number(request.form.get("room_number") or "")
        category = (request.form.get("category") or "").strip()
        description = (request.form.get("description") or "").strip()
        priority = (request.form.get("priority") or "").strip().upper()

        errors = validate_complaint_form(
            student_name, room_number, category, description, priority
        )
        if errors:
            for err in errors:
                flash(err, "danger")
            return (
                render_template(
                    "edit_complaint.html",
                    complaint=complaint,
                    categories=COMPLAINT_CATEGORIES,
                    priorities=PRIORITY_LEVELS,
                    form_data={
                        "student_name": student_name,
                        "room_number": room_number,
                        "category": category,
                        "description": description,
                        "priority": priority,
                    },
                    is_warden_edit=False,
                    cancel_url=url_for("student.my_complaints"),
                ),
                400,
            )

        complaint.student_name = student_name
        complaint.room_number = room_number
        complaint.category = category
        complaint.description = description
        complaint.priority = priority

        try:
            db.session.commit()
        except SQLAlchemyError:
            db.session.rollback()
            flash("Unable to update complaint due to a database error.", "danger")
            return redirect(url_for("student.edit_complaint", complaint_id=complaint.id))

        flash(f"Complaint {complaint.code} updated successfully.", "success")
        return redirect(url_for("main.complaint_details", complaint_id=complaint.id))

    return render_template(
        "edit_complaint.html",
        complaint=complaint,
        categories=COMPLAINT_CATEGORIES,
        priorities=PRIORITY_LEVELS,
        form_data={
            "student_name": complaint.student_name,
            "room_number": complaint.room_number,
            "category": complaint.category,
            "description": complaint.description,
            "priority": complaint.priority,
        },
        is_warden_edit=False,
        cancel_url=url_for("student.my_complaints"),
    )


@student_bp.route("/complaints/<int:complaint_id>/delete", methods=["POST"])
@roles_required("STUDENT")
def delete_complaint(complaint_id: int):
    user = get_current_user()
    complaint = db.session.get(Complaint, complaint_id)
    if complaint is None:
        abort(404)
    if complaint.student_id != user.id:
        abort(403)

    if complaint.status != "PENDING":
        flash(
            f"Only PENDING complaints can be deleted. Complaint {complaint.code} is currently {complaint.status}.",
            "warning",
        )
        return redirect(url_for("student.my_complaints"))

    code = complaint.code
    try:
        db.session.delete(complaint)
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        flash("Could not delete complaint due to a database error.", "danger")
        return redirect(url_for("student.my_complaints"))

    flash(f"Complaint {code} deleted successfully.", "success")
    return redirect(url_for("student.my_complaints"))
