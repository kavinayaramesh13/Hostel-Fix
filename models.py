from datetime import datetime, timezone
from sqlalchemy import CheckConstraint, Index
from werkzeug.security import check_password_hash, generate_password_hash

from extensions import db

VALID_ROLES = ("STUDENT", "WARDEN", "TECHNICIAN")

COMPLAINT_CATEGORIES = (
    "Electrical",
    "Plumbing",
    "Cleaning",
    "Furniture",
    "Fan / AC",
    "Water Supply",
    "Other",
)

PRIORITY_LEVELS = ("LOW", "MEDIUM", "HIGH")

STATUS_LEVELS = ("PENDING", "ASSIGNED", "IN_PROGRESS", "RESOLVED")

# Strict complaint status workflow for technicians:
# PENDING -> ASSIGNED (handled automatically by warden technician assignment)
# ASSIGNED -> IN_PROGRESS -> RESOLVED (handled by assigned technician)
TECHNICIAN_ALLOWED_TRANSITIONS = {
    "ASSIGNED": ("IN_PROGRESS",),
    "IN_PROGRESS": ("RESOLVED",),
}


def utc_now() -> datetime:
    """Return the current UTC timestamp."""
    return datetime.now(timezone.utc)


class User(db.Model):
    """Represents a student, warden, or technician account."""

    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint(
            "role IN ('STUDENT', 'WARDEN', 'TECHNICIAN')",
            name="ck_users_valid_role",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, index=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utc_now)

    submitted_complaints = db.relationship(
        "Complaint",
        foreign_keys="Complaint.student_id",
        back_populates="student",
        lazy="dynamic",
        cascade="all, delete-orphan",
    )
    assigned_complaints = db.relationship(
        "Complaint",
        foreign_keys="Complaint.technician_id",
        back_populates="technician",
        lazy="dynamic",
    )

    def set_password(self, raw_password: str) -> None:
        self.password_hash = generate_password_hash(raw_password)

    def check_password(self, raw_password: str) -> bool:
        return check_password_hash(self.password_hash, raw_password)

    @property
    def is_student(self) -> bool:
        return self.role == "STUDENT"

    @property
    def is_warden(self) -> bool:
        return self.role == "WARDEN"

    @property
    def is_technician(self) -> bool:
        return self.role == "TECHNICIAN"

    def __repr__(self) -> str:
        return f"<User {self.id} {self.email} ({self.role})>"


class Complaint(db.Model):
    """Represents a hostel maintenance complaint tracked through its lifecycle."""

    __tablename__ = "complaints"
    __table_args__ = (
        CheckConstraint(
            "category IN ('Electrical', 'Plumbing', 'Cleaning', 'Furniture', 'Fan / AC', 'Water Supply', 'Other')",
            name="ck_complaints_valid_category",
        ),
        CheckConstraint(
            "priority IN ('LOW', 'MEDIUM', 'HIGH')",
            name="ck_complaints_valid_priority",
        ),
        CheckConstraint(
            "status IN ('PENDING', 'ASSIGNED', 'IN_PROGRESS', 'RESOLVED')",
            name="ck_complaints_valid_status",
        ),
        Index("ix_complaints_status_priority", "status", "priority"),
        Index("ix_complaints_room_category", "room_number", "category"),
    )

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    student_name = db.Column(db.String(120), nullable=False)
    room_number = db.Column(db.String(20), nullable=False, index=True)
    category = db.Column(db.String(50), nullable=False, index=True)
    description = db.Column(db.Text, nullable=False)
    priority = db.Column(db.String(10), nullable=False, index=True)
    status = db.Column(db.String(20), nullable=False, default="PENDING", index=True)
    technician_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    resolution_note = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
    )

    student = db.relationship(
        "User",
        foreign_keys=[student_id],
        back_populates="submitted_complaints",
    )
    technician = db.relationship(
        "User",
        foreign_keys=[technician_id],
        back_populates="assigned_complaints",
    )

    @property
    def next_technician_status(self) -> str | None:
        allowed = TECHNICIAN_ALLOWED_TRANSITIONS.get(self.status, ())
        return allowed[0] if allowed else None

    @property
    def code(self) -> str:
        return f"HF-{self.id:04d}"

    def can_technician_transition_to(self, new_status: str) -> bool:
        return new_status in TECHNICIAN_ALLOWED_TRANSITIONS.get(self.status, ())

    def to_summary_dict(self) -> dict:
        return {
            "id": self.id,
            "code": self.code,
            "student_name": self.student_name,
            "room_number": self.room_number,
            "category": self.category,
            "description": self.description,
            "priority": self.priority,
            "status": self.status,
            "technician_name": self.technician.name if self.technician else None,
            "resolution_note": self.resolution_note,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }

    def __repr__(self) -> str:
        return f"<Complaint {self.code} {self.room_number} {self.status}>"
