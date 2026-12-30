"""Database initialization and idempotent demo seed script for HostelFix.

Creates PostgreSQL tables and populates initial demo accounts:
- 1 Student account
- 1 Warden account
- 2 Technician accounts
Plus realistic sample complaints across all statuses and priorities so charts
and workflows can be demonstrated immediately.

Demo credentials can be overridden via environment variables in `.env`.
"""

import os
from datetime import timedelta

from dotenv import load_dotenv

load_dotenv()

from app import create_app  # noqa: E402
from extensions import db  # noqa: E402
from models import Complaint, User, utc_now  # noqa: E402


def get_or_create_user(name: str, email: str, password: str, role: str) -> tuple[User, bool]:
    existing = User.query.filter_by(email=email.lower()).first()
    if existing is not None:
        return existing, False

    user = User(name=name, email=email.lower(), role=role)
    user.set_password(password)
    db.session.add(user)
    db.session.flush()
    return user, True


def seed_database() -> None:
    app = create_app()
    with app.app_context():
        db.create_all()

        demo_accounts = [
            (
                "Aarav Sharma",
                os.getenv("DEMO_STUDENT_EMAIL", "student@hostelfix.edu"),
                os.getenv("DEMO_STUDENT_PASSWORD", "Student@123"),
                "STUDENT",
            ),
            (
                "Dr. Meera Nair",
                os.getenv("DEMO_WARDEN_EMAIL", "warden@hostelfix.edu"),
                os.getenv("DEMO_WARDEN_PASSWORD", "Warden@123"),
                "WARDEN",
            ),
            (
                "Rajesh Kumar",
                os.getenv("DEMO_TECH1_EMAIL", "electrician@hostelfix.edu"),
                os.getenv("DEMO_TECH1_PASSWORD", "Tech@1234"),
                "TECHNICIAN",
            ),
            (
                "Vikram Patel",
                os.getenv("DEMO_TECH2_EMAIL", "plumber@hostelfix.edu"),
                os.getenv("DEMO_TECH2_PASSWORD", "Tech@1234"),
                "TECHNICIAN",
            ),
        ]

        created_users = {}
        print("Seeding HostelFix demo accounts...")
        for name, email, password, role in demo_accounts:
            user, created = get_or_create_user(name, email, password, role)
            created_users[role if role != "TECHNICIAN" else email.lower()] = user
            status_label = "CREATED" if created else "EXISTS"
            print(f"  [{status_label}] {role:<10} | {name:<15} | {email}")

        student = created_users["STUDENT"]
        tech_electrician = created_users[
            os.getenv("DEMO_TECH1_EMAIL", "electrician@hostelfix.edu").lower()
        ]
        tech_plumber = created_users[
            os.getenv("DEMO_TECH2_EMAIL", "plumber@hostelfix.edu").lower()
        ]

        now = utc_now()

        # Only insert sample complaints if the complaints table is empty.
        if Complaint.query.count() == 0:
            sample_complaints = [
                Complaint(
                    student_id=student.id,
                    student_name=student.name,
                    room_number="A-204",
                    category="Fan / AC",
                    description="Ceiling fan regulator makes sparking sound and runs only at full speed.",
                    priority="HIGH",
                    status="PENDING",
                    technician_id=None,
                    resolution_note=None,
                    created_at=now - timedelta(hours=3),
                    updated_at=now - timedelta(hours=3),
                ),
                Complaint(
                    student_id=student.id,
                    student_name=student.name,
                    room_number="A-204",
                    category="Furniture",
                    description="Study chair backrest hinge is loose and wobbles when leaning back.",
                    priority="LOW",
                    status="PENDING",
                    technician_id=None,
                    resolution_note=None,
                    created_at=now - timedelta(hours=9),
                    updated_at=now - timedelta(hours=9),
                ),
                Complaint(
                    student_id=student.id,
                    student_name=student.name,
                    room_number="A-204",
                    category="Electrical",
                    description="Power socket near the left study desk has stopped supplying electricity.",
                    priority="HIGH",
                    status="ASSIGNED",
                    technician_id=tech_electrician.id,
                    resolution_note=None,
                    created_at=now - timedelta(days=1, hours=2),
                    updated_at=now - timedelta(hours=20),
                ),
                Complaint(
                    student_id=student.id,
                    student_name=student.name,
                    room_number="B-112",
                    category="Plumbing",
                    description="Washbasin drain pipe is leaking slowly under the sink creating a puddle.",
                    priority="MEDIUM",
                    status="IN_PROGRESS",
                    technician_id=tech_plumber.id,
                    resolution_note="Inspected trap seal; replacement rubber gasket ordered from store.",
                    created_at=now - timedelta(days=2),
                    updated_at=now - timedelta(hours=5),
                ),
                Complaint(
                    student_id=student.id,
                    student_name=student.name,
                    room_number="B-112",
                    category="Water Supply",
                    description="Overhead hot water line pressure dropped on the second floor corridor.",
                    priority="HIGH",
                    status="ASSIGNED",
                    technician_id=tech_plumber.id,
                    resolution_note=None,
                    created_at=now - timedelta(days=1, hours=10),
                    updated_at=now - timedelta(hours=14),
                ),
                Complaint(
                    student_id=student.id,
                    student_name=student.name,
                    room_number="C-305",
                    category="Electrical",
                    description="Tube light in room entry flickers continuously after switching on.",
                    priority="MEDIUM",
                    status="RESOLVED",
                    technician_id=tech_electrician.id,
                    resolution_note="Replaced faulty LED batten driver and tested switch contacts.",
                    created_at=now - timedelta(days=4),
                    updated_at=now - timedelta(days=2, hours=12),
                ),
                Complaint(
                    student_id=student.id,
                    student_name=student.name,
                    room_number="A-108",
                    category="Cleaning",
                    description="Corridor dustbin area near stairwell requires deep cleaning and sanitization.",
                    priority="LOW",
                    status="RESOLVED",
                    technician_id=tech_plumber.id,
                    resolution_note="Coordinated with housekeeping; area cleaned and disinfected.",
                    created_at=now - timedelta(days=5),
                    updated_at=now - timedelta(days=3),
                ),
            ]
            db.session.add_all(sample_complaints)
            print(f"  [CREATED] Inserted {len(sample_complaints)} sample complaints.")
        else:
            print("  [SKIPPED] Complaints table already has records.")

        db.session.commit()
        print("Seeding complete.")


if __name__ == "__main__":
    seed_database()
