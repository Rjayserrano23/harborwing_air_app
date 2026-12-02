# HarborWing Air — CRUD Web Application (Part 2)

A Python **Flask** CRUD web application connected to the **HarborWing Air** MySQL 8.0 database created in Part 1 (Midterm Drill), enabling employees to manage passengers, booking agents, reservations, payments, airports, flight schedules, flight legs, flight costs, and M:N links without writing SQL.

---

## Connection to Midterm Drill (Database Dependency)

- **Midterm Drill Repository:** https://github.com/Rjayserrano23/harborwing_air (`main` branch)
- **Database Name:** `harborwing_air` (MySQL 8.0 / InnoDB, 11 core tables)
- **Schema Changes:** None required. All 11 tables, foreign keys, composite keys, and `CHECK` constraints from the Midterm Drill are preserved as-is.

---

## Project Structure

```text
harborwing-air-app/
├── app.py                 # Flask routes for CRUD, search/filter, and transactional linking
├── db.py                  # Configurable MySQL connection helper & friendly error translation
├── validators.py          # Server-side input validation & externally managed reference codes
├── templates/             # Bootstrap 5 HTML templates for all entities & reservation detail view
├── .env.example           # Environment variable template (no real credentials)
├── .gitignore             # Excludes .env and Python cache files
├── requirements.txt       # Flask, mysql-connector-python, python-dotenv
└── README.md              # Setup, architecture, code trace, and known limitations
```

---

## Setup & Startup Instructions

### 1. Set Up the Database (from Midterm Drill)
If you haven't already set up `harborwing_air` from the Midterm Drill repository:
1. Run `sql/01_schema.sql` in MySQL Workbench or MySQL CLI.
2. Run `python scripts/seed_data.py --seed 42` to populate all 11 tables with synthetic data.

### 2. Install Application Dependencies
```powershell
cd C:\Users\Admin\.gemini\antigravity\scratch\harborwing-air-app
python -m pip install -r requirements.txt
```

### 3. Configure Database Credentials (Outside Source Code)
Copy `.env.example` to `.env` and fill in your local MySQL password:
```powershell
Copy-Item .env.example .env
```
Edit `.env`:
```ini
DB_HOST=127.0.0.1
DB_PORT=3306
DB_USER=root
DB_PASSWORD=your_actual_mysql_password
DB_NAME=harborwing_air
FLASK_SECRET_KEY=replace-with-a-random-local-secret
FLASK_DEBUG=True
```
> `.env` is listed in `.gitignore` and is **never** committed to GitHub.

### 4. Start the Application
```powershell
python app.py
```
Open your browser to **http://127.0.0.1:5000**.

---

## Features

- **Full CRUD + Search/Filter** for all 8 operational entities:
  - `passenger`, `booking_agent`, `reservation`, `payment`, `airport`, `flight_schedule`, `flight_leg`, `flight_cost` (supporting its 3-column composite primary key)
- **Reservation Detail View (`/reservations/<id>`)**:
  - Displays main passenger, booking agent (or Direct Booking), linked flight legs, and linked payments with an accurate non-inflated payment total.
  - **Add / Remove Flight Leg Links** (`reservation_leg`) without deleting the underlying `flight_leg`.
  - **Link Existing Payment / Create & Link New Payment (Transactional) / Remove Payment Link** (`reservation_payment`) without deleting the underlying `payment`.
- **Calendar & Reference Codes Viewer (`/reference`)**:
  - Read-only view of `calendar_date` (filterable by month and business-day status) and the externally managed reference code lists.
- **Security & Data Integrity**:
  - 100% parameterized queries (`%s` placeholders via `mysql-connector-python`).
  - Server-side validation in `validators.py` (required fields, positive `party_size` & `payment_amount`, non-negative `cost_amount`, distinct origin/destination airports, valid UTC date/time ordering).
  - Explicit transactions (`conn.start_transaction()`, `conn.commit()`, `conn.rollback()`) for multi-step operations like **Create & Link Payment**.
  - Safe deletion handling: MySQL foreign-key errors (`1451`) are caught by `friendly_mysql_error()` in `db.py` and displayed as clear explanations (e.g., preventing deletion of an `airport` used by a `flight_schedule`).

---

## How a User Action Flows to the Database (Code Example)

Example: **Creating and linking a payment** from `/reservations/<id>` (`reservation_create_and_link_payment` in `app.py`):
1. **UI Form (`templates/reservation_detail.html`)**: Employee submits `payment_status_code`, `payment_amount`, and `payment_date_utc` via `POST`.
2. **Validation (`validators.py`)**: `require_text()`, `parse_datetime_utc()`, and `parse_decimal(..., allow_zero=False)` validate the inputs before touching the database.
3. **Transaction (`db.py` + `app.py`)**: `db_cursor()` opens a connection; `conn.start_transaction()` begins an atomic unit of work.
4. **Parameterized SQL**:
   - `INSERT INTO payment (payment_status_code, payment_date_utc, payment_amount) VALUES (%s, %s, %s)`
   - `INSERT INTO reservation_payment (reservation_id, payment_id) VALUES (%s, %s)` using `cursor.lastrowid`.
5. **Commit / Rollback**: `conn.commit()` saves both rows together; if either fails, `db_cursor()` rolls back both changes and `friendly_mysql_error()` shows a clear alert.

---

## Known Limitations

- **Shared payment allocation**: `reservation_payment` intentionally has no allocation-amount column, so the UI shows the full linked payment amount and notes when a payment is shared across multiple reservations.
- **Party size vs. individual travelers**: Only `main_passenger_id` and `party_size` are stored; companion traveler names are not tracked individually.
- **Overlapping cost validity windows**: `flight_cost` enforces unique `(flight_number, aircraft_type_code, valid_from_date)`, so overlapping date ranges are allowed by the schema and require an operational policy.
