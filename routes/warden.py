from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from sqlalchemy import case, func
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import joinedload

from extensions import db
from models import (
    COMPLAINT_CATEGORIES,
    PRIORITY_LEVELS,
    STATUS_LEVELS,
    Complaint,
    User,
)
from utils import (
    apply_complaint_filters,
    normalize_room_number,
    roles_required,
    validate_complaint_form,
    validate_email,
    validate_password,
)

warden_bp = Blueprint("warden", __name__, url_prefix="/warden")


@warden_bp.route("/complaints")
@roles_required("WARDEN")
def all_complaints():
    base_query = Complaint.query.options(
        joinedload(Complaint.student),
        joinedload(Complaint.technician),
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
        page_title="All Complaints",
        page_subtitle="Monitor student maintenance requests, assign technicians, and manage resolutions.",
        complaints=complaints,
        search=search,
        status=status,
        priority=priority,
        statuses=STATUS_LEVELS,
        priorities=PRIORITY_LEVELS,
        categories=COMPLAINT_CATEGORIES,
        list_endpoint=url_for("warden.all_complaints"),
        is_warden_view=True,
    )


@warden_bp.route("/complaints/<int:complaint_id>/assign", methods=["GET", "POST"])
@roles_required("WARDEN")
def assign_technician(complaint_id: int):
    complaint = (
        Complaint.query.options(joinedload(Complaint.technician))
        .filter_by(id=complaint_id)
        .first()
    )
    if complaint is None:
        abort(404)

    if complaint.status == "RESOLVED":
        flash(
            f"Complaint {complaint.code} is already RESOLVED and cannot be reassigned.",
            "warning",
        )
        return redirect(url_for("main.complaint_details", complaint_id=complaint.id))

    technicians = User.query.filter_by(role="TECHNICIAN").order_by(User.name.asc()).all()

    # Fetch active workload counts per technician from PostgreSQL.
    workload_rows = (
        db.session.query(
            Complaint.technician_id,
            func.count(Complaint.id),
        )
        .filter(
            Complaint.technician_id.isnot(None),
            Complaint.status.in_(("ASSIGNED", "IN_PROGRESS")),
        )
        .group_by(Complaint.technician_id)
        .all()
    )
    workload_map = {tech_id: int(cnt) for tech_id, cnt in workload_rows}

    if request.method == "POST":
        raw_tech_id = (request.form.get("technician_id") or "").strip()
        if not raw_tech_id.isdigit():
            flash("Please select a valid technician from the dropdown.", "danger")
            return (
                render_template(
                    "assign_technician.html",
                    complaint=complaint,
                    technicians=technicians,
                    workload_map=workload_map,
                ),
                400,
            )

        technician = User.query.filter_by(id=int(raw_tech_id), role="TECHNICIAN").first()
        if technician is None:
            flash("Selected technician account was not found.", "danger")
            return (
                render_template(
                    "assign_technician.html",
                    complaint=complaint,
                    technicians=technicians,
                    workload_map=workload_map,
                ),
                400,
            )

        previous_tech_name = complaint.technician.name if complaint.technician else None
        complaint.technician_id = technician.id
        # Automatically set status to ASSIGNED upon technician assignment/reassignment.
        complaint.status = "ASSIGNED"

        try:
            db.session.commit()
        except SQLAlchemyError:
            db.session.rollback()
            flash("Failed to assign technician due to a database error.", "danger")
            return redirect(url_for("warden.assign_technician", complaint_id=complaint.id))

        if previous_tech_name and previous_tech_name != technician.name:
            flash(
                f"Complaint {complaint.code} reassigned from {previous_tech_name} to {technician.name}. Status set to ASSIGNED.",
                "success",
            )
        else:
            flash(
                f"Technician {technician.name} assigned to complaint {complaint.code}. Status updated to ASSIGNED.",
                "success",
            )
        return redirect(url_for("main.complaint_details", complaint_id=complaint.id))

    return render_template(
        "assign_technician.html",
        complaint=complaint,
        technicians=technicians,
        workload_map=workload_map,
    )


@warden_bp.route("/complaints/<int:complaint_id>/edit", methods=["GET", "POST"])
@roles_required("WARDEN")
def edit_complaint(complaint_id: int):
    complaint = (
        Complaint.query.options(joinedload(Complaint.technician))
        .filter_by(id=complaint_id)
        .first()
    )
    if complaint is None:
        abort(404)

    technicians = User.query.filter_by(role="TECHNICIAN").order_by(User.name.asc()).all()

    if request.method == "POST":
        student_name = (request.form.get("student_name") or "").strip()
        room_number = normalize_room_number(request.form.get("room_number") or "")
        category = (request.form.get("category") or "").strip()
        description = (request.form.get("description") or "").strip()
        priority = (request.form.get("priority") or "").strip().upper()
        resolution_note = (request.form.get("resolution_note") or "").strip() or None
        raw_tech_id = (request.form.get("technician_id") or "").strip()

        errors = validate_complaint_form(
            student_name, room_number, category, description, priority
        )
        if resolution_note and len(resolution_note) > 2000:
            errors.append("Resolution note must be 2000 characters or fewer.")

        selected_tech = None
        if raw_tech_id and complaint.status != "RESOLVED":
            if not raw_tech_id.isdigit():
                errors.append("Invalid technician selected.")
            else:
                selected_tech = User.query.filter_by(
                    id=int(raw_tech_id), role="TECHNICIAN"
                ).first()
                if selected_tech is None:
                    errors.append("Selected technician account was not found.")

        if errors:
            for err in errors:
                flash(err, "danger")
            return (
                render_template(
                    "edit_complaint.html",
                    complaint=complaint,
                    categories=COMPLAINT_CATEGORIES,
                    priorities=PRIORITY_LEVELS,
                    technicians=technicians,
                    form_data={
                        "student_name": student_name,
                        "room_number": room_number,
                        "category": category,
                        "description": description,
                        "priority": priority,
                        "resolution_note": resolution_note or "",
                        "technician_id": raw_tech_id,
                    },
                    is_warden_edit=True,
                    cancel_url=url_for("warden.all_complaints"),
                ),
                400,
            )

        complaint.student_name = student_name
        complaint.room_number = room_number
        complaint.category = category
        complaint.description = description
        complaint.priority = priority
        complaint.resolution_note = resolution_note

        # Respect workflow: assigning a technician on a non-resolved complaint sets ASSIGNED.
        if complaint.status != "RESOLVED" and selected_tech is not None:
            if complaint.technician_id != selected_tech.id or complaint.status == "PENDING":
                complaint.technician_id = selected_tech.id
                complaint.status = "ASSIGNED"

        try:
            db.session.commit()
        except SQLAlchemyError:
            db.session.rollback()
            flash("Unable to update complaint due to a database error.", "danger")
            return redirect(url_for("warden.edit_complaint", complaint_id=complaint.id))

        flash(f"Complaint {complaint.code} updated successfully.", "success")
        return redirect(url_for("main.complaint_details", complaint_id=complaint.id))

    return render_template(
        "edit_complaint.html",
        complaint=complaint,
        categories=COMPLAINT_CATEGORIES,
        priorities=PRIORITY_LEVELS,
        technicians=technicians,
        form_data={
            "student_name": complaint.student_name,
            "room_number": complaint.room_number,
            "category": complaint.category,
            "description": complaint.description,
            "priority": complaint.priority,
            "resolution_note": complaint.resolution_note or "",
            "technician_id": str(complaint.technician_id) if complaint.technician_id else "",
        },
        is_warden_edit=True,
        cancel_url=url_for("warden.all_complaints"),
    )


@warden_bp.route("/complaints/<int:complaint_id>/delete", methods=["POST"])
@roles_required("WARDEN")
def delete_complaint(complaint_id: int):
    complaint = db.session.get(Complaint, complaint_id)
    if complaint is None:
        abort(404)

    code = complaint.code
    try:
        db.session.delete(complaint)
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        flash("Could not delete complaint due to a database error.", "danger")
        return redirect(url_for("warden.all_complaints"))

    flash(f"Complaint {code} deleted permanently.", "success")
    return redirect(url_for("warden.all_complaints"))


@warden_bp.route("/technicians", methods=["GET"])
@roles_required("WARDEN")
def manage_technicians():
    technicians = (
        db.session.query(
            User,
            func.count(Complaint.id).label("total_assigned"),
            func.coalesce(
                func.sum(case((Complaint.status == "ASSIGNED", 1), else_=0)), 0
            ).label("assigned_count"),
            func.coalesce(
                func.sum(case((Complaint.status == "IN_PROGRESS", 1), else_=0)), 0
            ).label("in_progress_count"),
            func.coalesce(
                func.sum(case((Complaint.status == "RESOLVED", 1), else_=0)), 0
            ).label("resolved_count"),
        )
        .outerjoin(Complaint, Complaint.technician_id == User.id)
        .filter(User.role == "TECHNICIAN")
        .group_by(User.id)
        .order_by(User.name.asc())
        .all()
    )

    wardens = User.query.filter_by(role="WARDEN").order_by(User.name.asc()).all()

    return render_template(
        "manage_technicians.html",
        technicians=technicians,
        wardens=wardens,
    )


@warden_bp.route("/staff/create", methods=["POST"])
@roles_required("WARDEN")
def create_staff():
    name = (request.form.get("name") or "").strip()
    email = (request.form.get("email") or "").strip().lower()
    password = request.form.get("password") or ""
    role = (request.form.get("role") or "TECHNICIAN").strip().upper()

    errors: list[str] = []
    if not name or len(name) < 2:
        errors.append("Staff name is required (at least 2 characters).")
    elif len(name) > 120:
        errors.append("Staff name must be 120 characters or fewer.")

    email_err = validate_email(email)
    if email_err:
        errors.append(email_err)

    pwd_err = validate_password(password, min_length=8)
    if pwd_err:
        errors.append(pwd_err)

    if role not in ("TECHNICIAN", "WARDEN"):
        errors.append("Only TECHNICIAN or WARDEN staff accounts can be created here.")

    if not errors and User.query.filter_by(email=email).first() is not None:
        errors.append("An account with this email address already exists.")

    if errors:
        for err in errors:
            flash(err, "danger")
        return redirect(url_for("warden.manage_technicians"))

    staff = User(name=name, email=email, role=role)
    staff.set_password(password)

    try:
        db.session.add(staff)
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        flash("An account with this email address already exists.", "danger")
        return redirect(url_for("warden.manage_technicians"))
    except SQLAlchemyError:
        db.session.rollback()
        flash("Could not create staff account due to a database error.", "danger")
        return redirect(url_for("warden.manage_technicians"))

    flash(f"{role.title()} account for {staff.name} created successfully.", "success")
    return redirect(url_for("warden.manage_technicians"))
