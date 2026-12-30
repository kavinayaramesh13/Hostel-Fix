# HostelFix — Hostel Complaint & Maintenance Tracker

HostelFix is a centralized web-based hostel complaint and maintenance management application built with **Python (Flask)**, **SQLAlchemy ORM**, **PostgreSQL**, and **Bootstrap 5**.

It replaces verbal reporting and paper registers with a transparent workflow connecting **Students**, **Wardens**, and **Technicians**:

`PENDING → ASSIGNED → IN_PROGRESS → RESOLVED`

---

## 1. Key Features

- **Role-Based Access Control (RBAC)** with secure Flask sessions and Werkzeug password hashing.
- **CSRF Protection** across every state-changing form (login, register, logout, CRUD, assignment, status update).
- **Student Portal**: Submit complaints, view/search/filter personal complaints, edit or delete `PENDING` complaints with confirmation dialogs.
- **Warden Portal**: Monitor all hostel complaints, search by room number or category, filter by status/priority, assign or reassign technicians (automatically setting status to `ASSIGNED`), edit/delete complaints, and manage/create Technician & Warden accounts.
- **Technician Portal**: Access *only* assigned complaints, follow the strict `ASSIGNED → IN_PROGRESS → RESOLVED` workflow, and record work updates/resolution notes.
- **Live Dashboard Analytics**: Four dynamic KPI cards (Total, Pending, Resolved, High-Priority) and Chart.js visualizations (Status & Priority distributions) fetched directly from PostgreSQL.

---

## 2. Technology Stack

- **Frontend:** HTML5, CSS3, JavaScript, Bootstrap 5, Bootstrap Icons, Chart.js
- **Backend:** Python 3, Flask, Flask-WTF (CSRF), python-dotenv, Werkzeug
- **Database:** PostgreSQL (`hostelfix_db`), Flask-SQLAlchemy, SQLAlchemy ORM, psycopg2-binary

---

## 3. Prerequisites

Install the following on your machine before running HostelFix:

1. **Python 3.10+** (check with `python --version`)
2. **PostgreSQL 13+** (including `psql` or pgAdmin)
3. **VS Code** (recommended with the Python extension)

---

## 4. Project Structure

```text
hostelfix/
├── app.py                     # Application factory, blueprints, error handlers, DB init
├── config.py                  # Environment-based PostgreSQL & Flask security config
├── extensions.py              # Shared SQLAlchemy & CSRFProtect instances
├── models.py                  # User & Complaint ORM models, constraints, workflow rules
├── utils.py                   # Decorators, validators, parameterized filtering & stats
├── seed.py                    # Idempotent demo accounts & sample complaints seeder
├── requirements.txt           # Pinned Python dependencies
├── .env.example               # Template environment variables
├── .gitignore
├── README.md
│
├── routes/
│   ├── __init__.py
│   ├── auth.py                # Login, student-only registration, POST logout
│   ├── main.py                # Dashboard, /api/dashboard-stats, complaint details
│   ├── student.py             # Student CRUD (edit/delete PENDING only)
│   ├── warden.py              # Warden management, technician assignment & staff creation
│   └── technician.py          # Technician assigned tasks & strict status transitions
│
├── templates/
│   ├── base.html
│   ├── login.html
│   ├── register.html
│   ├── dashboard.html
│   ├── complaints.html
│   ├── add_complaint.html
│   ├── edit_complaint.html
│   ├── complaint_details.html
│   ├── assign_technician.html
│   ├── technician_tasks.html
│   ├── manage_technicians.html
│   ├── partials/_badges.html
│   └── errors/
│       ├── 403.html
│       ├── 404.html
│       └── 500.html
│
└── static/
    ├── css/style.css
    └── js/dashboard.js
```

---

## 5. PostgreSQL Database Creation

Open **pgAdmin** or the **PostgreSQL SQL Shell (`psql`)** and create the database:

```sql
CREATE DATABASE hostelfix_db;
```

Verify that the database exists:

```sql
\l
```

If you prefer creating a dedicated database user instead of `postgres`:

```sql
CREATE USER hostelfix_user WITH PASSWORD 'StrongPasswordHere';
GRANT ALL PRIVILEGES ON DATABASE hostelfix_db TO hostelfix_user;
\c hostelfix_db
GRANT ALL ON SCHEMA public TO hostelfix_user;
```

---

## 6. Python Virtual Environment Setup (VS Code)

Open the `hostelfix` folder in VS Code and launch the integrated terminal.

### Windows (PowerShell / Command Prompt)

```bash
python -m venv venv
venv\Scripts\activate
```

### macOS / Linux

```bash
python3 -m venv venv
source venv/bin/activate
```

---

## 7. Install Dependencies

With the virtual environment activated:

```bash
pip install -r requirements.txt
```

---

## 8. Environment Variable Configuration

Copy `.env.example` to `.env`:

### Windows (PowerShell)

```powershell
Copy-Item .env.example .env
```

### macOS / Linux

```bash
cp .env.example .env
```

Update `.env` with your PostgreSQL password and a long random `SECRET_KEY`:

```env
SECRET_KEY=replace-with-a-random-64-char-hex-string
FLASK_DEBUG=True
FLASK_HOST=127.0.0.1
FLASK_PORT=5000
SESSION_COOKIE_SECURE=False

DATABASE_URL=postgresql://postgres:YOUR_POSTGRES_PASSWORD@localhost:5432/hostelfix_db
```

> Generate a secure secret key quickly with:
> `python -c "import secrets; print(secrets.token_hex(32))"`

*(You can alternatively leave `DATABASE_URL` blank and fill in `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, and `DB_PASSWORD`.)*

---

## 9. Database Initialization & Demo Account Creation

Run the seed script once. It creates the `users` and `complaints` tables (with constraints and indexes) and populates demo accounts plus sample complaints safely (idempotent):

```bash
python seed.py
```

---

## 10. Run the Application

Start the Flask development server:

```bash
python app.py
```

Open your browser at:

`http://127.0.0.1:5000`

---

## 11. Demo Login Credentials

Default demo accounts created by `python seed.py` (can be customized in `.env`):

| Role | Name | Email | Password |
|------|------|-------|----------|
| **Student** | Aarav Sharma | `student@hostelfix.edu` | `Student@123` |
| **Warden** | Dr. Meera Nair | `warden@hostelfix.edu` | `Warden@123` |
| **Technician 1** | Rajesh Kumar | `electrician@hostelfix.edu` | `Tech@1234` |
| **Technician 2** | Vikram Patel | `plumber@hostelfix.edu` | `Tech@1234` |

> **Security Note:** Public registration on `/register` strictly creates **STUDENT** accounts only. New **WARDEN** or **TECHNICIAN** accounts must be created by a logged-in Warden under **Manage Technicians**.

---

## 12. Module Overview

- **`config.py`:** Loads PostgreSQL URI and Flask session/CSRF security settings from `.env`.
- **`extensions.py`:** Holds shared `db` (SQLAlchemy) and `csrf` (Flask-WTF) instances to prevent circular imports.
- **`models.py`:** Defines `users` and `complaints` tables, foreign keys, `CHECK` constraints, search indexes (`room_number`, `category`, `status`, `priority`), password hashing methods, and `TECHNICIAN_ALLOWED_TRANSITIONS`.
- **`utils.py`:** Provides `login_required`, `roles_required`, safe redirect validation, email/password/room/complaint validators, parameterized SQLAlchemy search/filter helpers, and dynamic dashboard aggregation.
- **`routes/auth.py`:** Handles sign-in, student-only sign-up, and CSRF-protected POST logout.
- **`routes/main.py`:** Serves `/dashboard`, live JSON API `/api/dashboard-stats`, and role-checked `/complaints/<id>`.
- **`routes/student.py`:** Handles student complaint submission, `My Complaints` search/filtering, and `PENDING`-only edit/delete.
- **`routes/warden.py`:** Handles `All Complaints`, technician assignment/reassignment (`→ ASSIGNED`), edit/delete, and `Manage Technicians` staff provisioning.
- **`routes/technician.py`:** Handles `Technician Tasks` (strictly scoped to assigned tickets) and `ASSIGNED → IN_PROGRESS → RESOLVED` updates with work/resolution notes.
- **`static/js/dashboard.js`:** Fetches live statistics from `/api/dashboard-stats`, renders Chart.js doughnut and bar charts, wires the responsive sidebar toggle, and populates the delete confirmation modal.

---

## 13. Troubleshooting Common Errors

| Issue | Solution |
|-------|----------|
| `psycopg2.OperationalError: password authentication failed` | Verify `DB_PASSWORD` / `DATABASE_URL` in `.env` matches your PostgreSQL user password. URL-encode special characters in passwords (`@`, `:`, `#`) or use the separate `DB_*` variables. |
| `database "hostelfix_db" does not exist` | Run `CREATE DATABASE hostelfix_db;` inside `psql` or pgAdmin before running `python seed.py`. |
| `connection refused on port 5432` | Start the PostgreSQL service (`sudo service postgresql start` on Linux/macOS, or Services → `postgresql-x64-*` on Windows). |
| `Your form session expired or was invalid` | Ensure cookies are enabled, avoid opening old cached login tabs after restarting with a new random `SECRET_KEY`, and set a fixed `SECRET_KEY` in `.env`. |
| `ModuleNotFoundError: No module named 'flask'` | Confirm your virtual environment is activated (`venv\Scripts\activate` on Windows or `source venv/bin/activate` on macOS/Linux) and re-run `pip install -r requirements.txt`. |
| `403 Access Denied` | Each role is restricted to its permitted routes (e.g., Students cannot access `/warden/*`, Technicians cannot open complaints assigned to other technicians). |
