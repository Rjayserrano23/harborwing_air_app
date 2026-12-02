"""
HarborWing Air - CRUD Web Application (Part 2)

Connects to the `harborwing_air` MySQL database from Part 1 (Midterm Drill).
Provides full Create, Read, Update, Delete, Search/Filter, and M:N Linking
without requiring employees to write SQL.
"""

from __future__ import annotations

import os
from datetime import datetime

from dotenv import load_dotenv
from flask import Flask, flash, redirect, render_template, request, url_for
from mysql.connector import Error as MySQLError

from db import db_cursor, friendly_mysql_error
from validators import (
    REFERENCE_CODES,
    optional_text,
    parse_date,
    parse_datetime_utc,
    parse_decimal,
    parse_optional_int,
    parse_positive_int,
    require_text,
    validate_airport_code,
    validate_email,
)

load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "dev-local-harborwing-secret")


@app.context_processor
def inject_globals():
    return {"reference_codes": REFERENCE_CODES}


def fmt_dt_input(dt: datetime | None) -> str:
    """Format a datetime for HTML <input type='datetime-local'>."""
    if not dt:
        return ""
    return dt.strftime("%Y-%m-%dT%H:%M")


app.jinja_env.filters["dt_input"] = fmt_dt_input


# ============================================================================
# Dashboard
# ============================================================================
@app.route("/")
def index():
    tables = [
        ("passengers", "passenger", "Passengers", "passengers"),
        ("agents", "booking_agent", "Booking Agents", "agents"),
        ("reservations", "reservation", "Reservations", "reservations"),
        ("payments", "payment", "Payments", "payments"),
        ("airports", "airport", "Airports", "airports"),
        ("schedules", "flight_schedule", "Flight Schedules", "schedules"),
        ("legs", "flight_leg", "Flight Legs", "legs"),
        ("costs", "flight_cost", "Flight Costs", "costs"),
        ("reference", "calendar_date", "Calendar Dates", "reference_view"),
    ]
    counts = []
    try:
        with db_cursor() as (_, cursor):
            for key, tbl, label, endpoint in tables:
                cursor.execute(f"SELECT COUNT(*) AS cnt FROM {tbl}")
                row = cursor.fetchone()
                counts.append({"key": key, "table": tbl, "label": label, "count": row["cnt"], "endpoint": endpoint})
    except MySQLError as err:
        flash(friendly_mysql_error(err, "database"), "danger")

    return render_template("index.html", counts=counts)


# ============================================================================
# 1. Passengers CRUD
# ============================================================================
@app.route("/passengers")
def passengers():
    q = (request.args.get("q") or "").strip()
    rows = []
    try:
        with db_cursor() as (_, cursor):
            if q:
                like = f"%{q}%"
                cursor.execute(
                    """
                    SELECT * FROM passenger
                    WHERE first_name LIKE %s OR last_name LIKE %s OR email_address LIKE %s OR city LIKE %s
                    ORDER BY passenger_id DESC
                    """,
                    (like, like, like, like),
                )
            else:
                cursor.execute("SELECT * FROM passenger ORDER BY passenger_id DESC LIMIT 200")
            rows = cursor.fetchall()
    except MySQLError as err:
        flash(friendly_mysql_error(err, "passenger"), "danger")
    return render_template("passengers.html", rows=rows, q=q)


@app.route("/passengers/new", methods=["GET", "POST"])
def passenger_new():
    if request.method == "POST":
        try:
            first_name = require_text(request.form.get("first_name"), "First name", 80)
            second_name = optional_text(request.form.get("second_name"), 80, "Second name")
            last_name = require_text(request.form.get("last_name"), "Last name", 80)
            phone = require_text(request.form.get("phone_number"), "Phone number", 30)
            email = validate_email(request.form.get("email_address"))
            addr1 = require_text(request.form.get("address_line_1"), "Address line 1", 150)
            addr2 = optional_text(request.form.get("address_line_2"), 150, "Address line 2")
            city = require_text(request.form.get("city"), "City", 80)
            state = optional_text(request.form.get("state_province_county"), 80, "State/Province/County")
            country = require_text(request.form.get("country"), "Country", 80)
            details = optional_text(request.form.get("other_details"), 1000, "Other details")

            with db_cursor() as (conn, cursor):
                cursor.execute(
                    """
                    INSERT INTO passenger (
                        first_name, second_name, last_name, phone_number, email_address,
                        address_line_1, address_line_2, city, state_province_county,
                        country, other_details
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (first_name, second_name, last_name, phone, email, addr1, addr2, city, state, country, details),
                )
                new_id = cursor.lastrowid
                conn.commit()
            flash(f"Passenger #{new_id} ({first_name} {last_name}) created.", "success")
            return redirect(url_for("passengers"))
        except ValueError as err:
            flash(str(err), "danger")
        except MySQLError as err:
            flash(friendly_mysql_error(err, "passenger"), "danger")
    return render_template("passenger_form.html", item=request.form if request.method == "POST" else None, mode="new")


@app.route("/passengers/<int:passenger_id>/edit", methods=["GET", "POST"])
def passenger_edit(passenger_id: int):
    try:
        with db_cursor() as (conn, cursor):
            cursor.execute("SELECT * FROM passenger WHERE passenger_id = %s", (passenger_id,))
            item = cursor.fetchone()
            if not item:
                flash(f"Passenger #{passenger_id} was not found.", "warning")
                return redirect(url_for("passengers"))

            if request.method == "POST":
                first_name = require_text(request.form.get("first_name"), "First name", 80)
                second_name = optional_text(request.form.get("second_name"), 80, "Second name")
                last_name = require_text(request.form.get("last_name"), "Last name", 80)
                phone = require_text(request.form.get("phone_number"), "Phone number", 30)
                email = validate_email(request.form.get("email_address"))
                addr1 = require_text(request.form.get("address_line_1"), "Address line 1", 150)
                addr2 = optional_text(request.form.get("address_line_2"), 150, "Address line 2")
                city = require_text(request.form.get("city"), "City", 80)
                state = optional_text(request.form.get("state_province_county"), 80, "State/Province/County")
                country = require_text(request.form.get("country"), "Country", 80)
                details = optional_text(request.form.get("other_details"), 1000, "Other details")

                cursor.execute(
                    """
                    UPDATE passenger
                    SET first_name=%s, second_name=%s, last_name=%s, phone_number=%s,
                        email_address=%s, address_line_1=%s, address_line_2=%s,
                        city=%s, state_province_county=%s, country=%s, other_details=%s
                    WHERE passenger_id=%s
                    """,
                    (first_name, second_name, last_name, phone, email, addr1, addr2, city, state, country, details, passenger_id),
                )
                conn.commit()
                flash(f"Passenger #{passenger_id} updated.", "success")
                return redirect(url_for("passengers"))
    except ValueError as err:
        flash(str(err), "danger")
        item = dict(request.form)
        item["passenger_id"] = passenger_id
    except MySQLError as err:
        flash(friendly_mysql_error(err, "passenger"), "danger")
        item = dict(request.form)
        item["passenger_id"] = passenger_id
    return render_template("passenger_form.html", item=item, mode="edit")


@app.route("/passengers/<int:passenger_id>/delete", methods=["POST"])
def passenger_delete(passenger_id: int):
    try:
        with db_cursor() as (conn, cursor):
            cursor.execute("DELETE FROM passenger WHERE passenger_id = %s", (passenger_id,))
            if cursor.rowcount == 0:
                flash(f"Passenger #{passenger_id} was not found.", "warning")
            else:
                conn.commit()
                flash(f"Passenger #{passenger_id} deleted.", "success")
    except MySQLError as err:
        flash(friendly_mysql_error(err, "passenger"), "danger")
    return redirect(url_for("passengers"))


# ============================================================================
# 2. Booking Agents CRUD
# ============================================================================
@app.route("/agents")
def agents():
    q = (request.args.get("q") or "").strip()
    rows = []
    try:
        with db_cursor() as (_, cursor):
            if q:
                like = f"%{q}%"
                cursor.execute("SELECT * FROM booking_agent WHERE agent_name LIKE %s OR agent_details LIKE %s ORDER BY agent_id DESC", (like, like))
            else:
                cursor.execute("SELECT * FROM booking_agent ORDER BY agent_id DESC LIMIT 200")
            rows = cursor.fetchall()
    except MySQLError as err:
        flash(friendly_mysql_error(err, "booking agent"), "danger")
    return render_template("agents.html", rows=rows, q=q)


@app.route("/agents/new", methods=["GET", "POST"])
def agent_new():
    if request.method == "POST":
        try:
            name = require_text(request.form.get("agent_name"), "Agent name", 120)
            details = optional_text(request.form.get("agent_details"), 1000, "Agent details")
            with db_cursor() as (conn, cursor):
                cursor.execute("INSERT INTO booking_agent (agent_name, agent_details) VALUES (%s, %s)", (name, details))
                new_id = cursor.lastrowid
                conn.commit()
            flash(f"Booking agent #{new_id} ({name}) created.", "success")
            return redirect(url_for("agents"))
        except ValueError as err:
            flash(str(err), "danger")
        except MySQLError as err:
            flash(friendly_mysql_error(err, "booking agent"), "danger")
    return render_template("agent_form.html", item=request.form if request.method == "POST" else None, mode="new")


@app.route("/agents/<int:agent_id>/edit", methods=["GET", "POST"])
def agent_edit(agent_id: int):
    try:
        with db_cursor() as (conn, cursor):
            cursor.execute("SELECT * FROM booking_agent WHERE agent_id = %s", (agent_id,))
            item = cursor.fetchone()
            if not item:
                flash(f"Booking agent #{agent_id} was not found.", "warning")
                return redirect(url_for("agents"))
            if request.method == "POST":
                name = require_text(request.form.get("agent_name"), "Agent name", 120)
                details = optional_text(request.form.get("agent_details"), 1000, "Agent details")
                cursor.execute("UPDATE booking_agent SET agent_name=%s, agent_details=%s WHERE agent_id=%s", (name, details, agent_id))
                conn.commit()
                flash(f"Booking agent #{agent_id} updated.", "success")
                return redirect(url_for("agents"))
    except ValueError as err:
        flash(str(err), "danger")
        item = dict(request.form)
        item["agent_id"] = agent_id
    except MySQLError as err:
        flash(friendly_mysql_error(err, "booking agent"), "danger")
        item = dict(request.form)
        item["agent_id"] = agent_id
    return render_template("agent_form.html", item=item, mode="edit")


@app.route("/agents/<int:agent_id>/delete", methods=["POST"])
def agent_delete(agent_id: int):
    try:
        with db_cursor() as (conn, cursor):
            cursor.execute("DELETE FROM booking_agent WHERE agent_id = %s", (agent_id,))
            if cursor.rowcount == 0:
                flash(f"Booking agent #{agent_id} was not found.", "warning")
            else:
                conn.commit()
                flash(f"Booking agent #{agent_id} deleted (linked reservations now show Direct Booking).", "success")
    except MySQLError as err:
        flash(friendly_mysql_error(err, "booking agent"), "danger")
    return redirect(url_for("agents"))


# ============================================================================
# 3. Airports CRUD
# ============================================================================
@app.route("/airports")
def airports():
    q = (request.args.get("q") or "").strip()
    rows = []
    try:
        with db_cursor() as (_, cursor):
            if q:
                like = f"%{q}%"
                cursor.execute(
                    "SELECT * FROM airport WHERE airport_code LIKE %s OR airport_name LIKE %s OR location LIKE %s ORDER BY airport_code",
                    (like, like, like),
                )
            else:
                cursor.execute("SELECT * FROM airport ORDER BY airport_code")
            rows = cursor.fetchall()
    except MySQLError as err:
        flash(friendly_mysql_error(err, "airport"), "danger")
    return render_template("airports.html", rows=rows, q=q)


@app.route("/airports/new", methods=["GET", "POST"])
def airport_new():
    if request.method == "POST":
        try:
            code = validate_airport_code(request.form.get("airport_code"))
            name = require_text(request.form.get("airport_name"), "Airport name", 120)
            location = require_text(request.form.get("location"), "Location", 150)
            details = optional_text(request.form.get("other_details"), 1000, "Other details")
            with db_cursor() as (conn, cursor):
                cursor.execute(
                    "INSERT INTO airport (airport_code, airport_name, location, other_details) VALUES (%s, %s, %s, %s)",
                    (code, name, location, details),
                )
                conn.commit()
            flash(f"Airport {code} ({name}) created.", "success")
            return redirect(url_for("airports"))
        except ValueError as err:
            flash(str(err), "danger")
        except MySQLError as err:
            flash(friendly_mysql_error(err, "airport"), "danger")
    return render_template("airport_form.html", item=request.form if request.method == "POST" else None, mode="new")


@app.route("/airports/<code>/edit", methods=["GET", "POST"])
def airport_edit(code: str):
    try:
        with db_cursor() as (conn, cursor):
            cursor.execute("SELECT * FROM airport WHERE airport_code = %s", (code,))
            item = cursor.fetchone()
            if not item:
                flash(f"Airport '{code}' was not found.", "warning")
                return redirect(url_for("airports"))
            if request.method == "POST":
                name = require_text(request.form.get("airport_name"), "Airport name", 120)
                location = require_text(request.form.get("location"), "Location", 150)
                details = optional_text(request.form.get("other_details"), 1000, "Other details")
                cursor.execute(
                    "UPDATE airport SET airport_name=%s, location=%s, other_details=%s WHERE airport_code=%s",
                    (name, location, details, code),
                )
                conn.commit()
                flash(f"Airport {code} updated.", "success")
                return redirect(url_for("airports"))
    except ValueError as err:
        flash(str(err), "danger")
        item = dict(request.form)
        item["airport_code"] = code
    except MySQLError as err:
        flash(friendly_mysql_error(err, "airport"), "danger")
        item = dict(request.form)
        item["airport_code"] = code
    return render_template("airport_form.html", item=item, mode="edit")


@app.route("/airports/<code>/delete", methods=["POST"])
def airport_delete(code: str):
    try:
        with db_cursor() as (conn, cursor):
            cursor.execute("DELETE FROM airport WHERE airport_code = %s", (code,))
            if cursor.rowcount == 0:
                flash(f"Airport '{code}' was not found.", "warning")
            else:
                conn.commit()
                flash(f"Airport {code} deleted.", "success")
    except MySQLError as err:
        flash(friendly_mysql_error(err, "airport"), "danger")
    return redirect(url_for("airports"))


# ============================================================================
# 4. Flight Schedules CRUD
# ============================================================================
@app.route("/schedules")
def schedules():
    q = (request.args.get("q") or "").strip()
    rows = []
    try:
        with db_cursor() as (_, cursor):
            if q:
                like = f"%{q}%"
                cursor.execute(
                    """
                    SELECT * FROM flight_schedule
                    WHERE flight_number LIKE %s OR origin_airport_code LIKE %s OR destination_airport_code LIKE %s
                    ORDER BY flight_number
                    """,
                    (like, like, like),
                )
            else:
                cursor.execute("SELECT * FROM flight_schedule ORDER BY flight_number")
            rows = cursor.fetchall()
    except MySQLError as err:
        flash(friendly_mysql_error(err, "flight schedule"), "danger")
    return render_template("schedules.html", rows=rows, q=q)


def _load_airport_choices(cursor) -> list[dict]:
    cursor.execute("SELECT airport_code, airport_name FROM airport ORDER BY airport_code")
    return cursor.fetchall()


@app.route("/schedules/new", methods=["GET", "POST"])
def schedule_new():
    airport_choices = []
    try:
        with db_cursor() as (conn, cursor):
            airport_choices = _load_airport_choices(cursor)
            if request.method == "POST":
                flight_num = require_text(request.form.get("flight_number"), "Flight number", 10).upper()
                airline = require_text(request.form.get("airline_code"), "Airline code", 10).upper()
                aircraft = require_text(request.form.get("usual_aircraft_type_code"), "Usual aircraft type", 10).upper()
                origin = validate_airport_code(request.form.get("origin_airport_code"), "Origin airport")
                dest = validate_airport_code(request.form.get("destination_airport_code"), "Destination airport")
                if origin == dest:
                    raise ValueError("Origin and destination airports must be different.")
                dep_utc = parse_datetime_utc(request.form.get("scheduled_departure_utc"), "Scheduled departure (UTC)")
                arr_utc = parse_datetime_utc(request.form.get("scheduled_arrival_utc"), "Scheduled arrival (UTC)")
                if arr_utc <= dep_utc:
                    raise ValueError("Scheduled arrival must be after scheduled departure.")

                cursor.execute(
                    """
                    INSERT INTO flight_schedule (
                        flight_number, airline_code, usual_aircraft_type_code,
                        origin_airport_code, destination_airport_code,
                        scheduled_departure_utc, scheduled_arrival_utc
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s)
                    """,
                    (flight_num, airline, aircraft, origin, dest, dep_utc, arr_utc),
                )
                conn.commit()
                flash(f"Flight schedule {flight_num} created.", "success")
                return redirect(url_for("schedules"))
    except ValueError as err:
        flash(str(err), "danger")
    except MySQLError as err:
        flash(friendly_mysql_error(err, "flight schedule"), "danger")
    return render_template(
        "schedule_form.html",
        item=request.form if request.method == "POST" else None,
        airport_choices=airport_choices,
        mode="new",
    )


@app.route("/schedules/<flight_number>/edit", methods=["GET", "POST"])
def schedule_edit(flight_number: str):
    airport_choices = []
    item = None
    try:
        with db_cursor() as (conn, cursor):
            airport_choices = _load_airport_choices(cursor)
            cursor.execute("SELECT * FROM flight_schedule WHERE flight_number = %s", (flight_number,))
            item = cursor.fetchone()
            if not item:
                flash(f"Flight schedule '{flight_number}' was not found.", "warning")
                return redirect(url_for("schedules"))

            if request.method == "POST":
                airline = require_text(request.form.get("airline_code"), "Airline code", 10).upper()
                aircraft = require_text(request.form.get("usual_aircraft_type_code"), "Usual aircraft type", 10).upper()
                origin = validate_airport_code(request.form.get("origin_airport_code"), "Origin airport")
                dest = validate_airport_code(request.form.get("destination_airport_code"), "Destination airport")
                if origin == dest:
                    raise ValueError("Origin and destination airports must be different.")
                dep_utc = parse_datetime_utc(request.form.get("scheduled_departure_utc"), "Scheduled departure (UTC)")
                arr_utc = parse_datetime_utc(request.form.get("scheduled_arrival_utc"), "Scheduled arrival (UTC)")
                if arr_utc <= dep_utc:
                    raise ValueError("Scheduled arrival must be after scheduled departure.")

                cursor.execute(
                    """
                    UPDATE flight_schedule
                    SET airline_code=%s, usual_aircraft_type_code=%s,
                        origin_airport_code=%s, destination_airport_code=%s,
                        scheduled_departure_utc=%s, scheduled_arrival_utc=%s
                    WHERE flight_number=%s
                    """,
                    (airline, aircraft, origin, dest, dep_utc, arr_utc, flight_number),
                )
                conn.commit()
                flash(f"Flight schedule {flight_number} updated.", "success")
                return redirect(url_for("schedules"))
    except ValueError as err:
        flash(str(err), "danger")
    except MySQLError as err:
        flash(friendly_mysql_error(err, "flight schedule"), "danger")
    return render_template("schedule_form.html", item=item, airport_choices=airport_choices, mode="edit")


@app.route("/schedules/<flight_number>/delete", methods=["POST"])
def schedule_delete(flight_number: str):
    try:
        with db_cursor() as (conn, cursor):
            cursor.execute("DELETE FROM flight_schedule WHERE flight_number = %s", (flight_number,))
            if cursor.rowcount == 0:
                flash(f"Flight schedule '{flight_number}' was not found.", "warning")
            else:
                conn.commit()
                flash(f"Flight schedule {flight_number} deleted.", "success")
    except MySQLError as err:
        flash(friendly_mysql_error(err, "flight schedule"), "danger")
    return redirect(url_for("schedules"))


# ============================================================================
# 5. Flight Legs CRUD
# ============================================================================
@app.route("/legs")
def legs():
    q = (request.args.get("q") or "").strip()
    rows = []
    try:
        with db_cursor() as (_, cursor):
            if q:
                like = f"%{q}%"
                cursor.execute(
                    """
                    SELECT * FROM flight_leg
                    WHERE flight_number LIKE %s OR origin_airport_code LIKE %s OR destination_airport_code LIKE %s
                    ORDER BY leg_id DESC
                    """,
                    (like, like, like),
                )
            else:
                cursor.execute("SELECT * FROM flight_leg ORDER BY leg_id DESC LIMIT 200")
            rows = cursor.fetchall()
    except MySQLError as err:
        flash(friendly_mysql_error(err, "flight leg"), "danger")
    return render_template("legs.html", rows=rows, q=q)


def _load_leg_choices(cursor) -> tuple[list[dict], list[dict]]:
    cursor.execute("SELECT flight_number, origin_airport_code, destination_airport_code FROM flight_schedule ORDER BY flight_number")
    schedules_list = cursor.fetchall()
    airports_list = _load_airport_choices(cursor)
    return schedules_list, airports_list


@app.route("/legs/new", methods=["GET", "POST"])
def leg_new():
    schedules_list, airports_list = [], []
    try:
        with db_cursor() as (conn, cursor):
            schedules_list, airports_list = _load_leg_choices(cursor)
            if request.method == "POST":
                flight_num = require_text(request.form.get("flight_number"), "Flight number", 10).upper()
                origin = validate_airport_code(request.form.get("origin_airport_code"), "Origin airport")
                dest = validate_airport_code(request.form.get("destination_airport_code"), "Destination airport")
                if origin == dest:
                    raise ValueError("Origin and destination airports must be different.")
                act_dep = parse_datetime_utc(request.form.get("actual_departure_utc"), "Actual departure (UTC)", required=False)
                act_arr = parse_datetime_utc(request.form.get("actual_arrival_utc"), "Actual arrival (UTC)", required=False)
                if act_dep and act_arr and act_arr < act_dep:
                    raise ValueError("Actual arrival cannot be earlier than actual departure.")

                cursor.execute(
                    """
                    INSERT INTO flight_leg (
                        flight_number, origin_airport_code, destination_airport_code,
                        actual_departure_utc, actual_arrival_utc
                    ) VALUES (%s, %s, %s, %s, %s)
                    """,
                    (flight_num, origin, dest, act_dep, act_arr),
                )
                new_id = cursor.lastrowid
                conn.commit()
                flash(f"Flight leg #{new_id} created.", "success")
                return redirect(url_for("legs"))
    except ValueError as err:
        flash(str(err), "danger")
    except MySQLError as err:
        flash(friendly_mysql_error(err, "flight leg"), "danger")
    return render_template(
        "leg_form.html",
        item=request.form if request.method == "POST" else None,
        schedules_list=schedules_list,
        airports_list=airports_list,
        mode="new",
    )


@app.route("/legs/<int:leg_id>/edit", methods=["GET", "POST"])
def leg_edit(leg_id: int):
    schedules_list, airports_list = [], []
    item = None
    try:
        with db_cursor() as (conn, cursor):
            schedules_list, airports_list = _load_leg_choices(cursor)
            cursor.execute("SELECT * FROM flight_leg WHERE leg_id = %s", (leg_id,))
            item = cursor.fetchone()
            if not item:
                flash(f"Flight leg #{leg_id} was not found.", "warning")
                return redirect(url_for("legs"))

            if request.method == "POST":
                flight_num = require_text(request.form.get("flight_number"), "Flight number", 10).upper()
                origin = validate_airport_code(request.form.get("origin_airport_code"), "Origin airport")
                dest = validate_airport_code(request.form.get("destination_airport_code"), "Destination airport")
                if origin == dest:
                    raise ValueError("Origin and destination airports must be different.")
                act_dep = parse_datetime_utc(request.form.get("actual_departure_utc"), "Actual departure (UTC)", required=False)
                act_arr = parse_datetime_utc(request.form.get("actual_arrival_utc"), "Actual arrival (UTC)", required=False)
                if act_dep and act_arr and act_arr < act_dep:
                    raise ValueError("Actual arrival cannot be earlier than actual departure.")

                cursor.execute(
                    """
                    UPDATE flight_leg
                    SET flight_number=%s, origin_airport_code=%s, destination_airport_code=%s,
                        actual_departure_utc=%s, actual_arrival_utc=%s
                    WHERE leg_id=%s
                    """,
                    (flight_num, origin, dest, act_dep, act_arr, leg_id),
                )
                conn.commit()
                flash(f"Flight leg #{leg_id} updated.", "success")
                return redirect(url_for("legs"))
    except ValueError as err:
        flash(str(err), "danger")
    except MySQLError as err:
        flash(friendly_mysql_error(err, "flight leg"), "danger")
    return render_template("leg_form.html", item=item, schedules_list=schedules_list, airports_list=airports_list, mode="edit")


@app.route("/legs/<int:leg_id>/delete", methods=["POST"])
def leg_delete(leg_id: int):
    try:
        with db_cursor() as (conn, cursor):
            cursor.execute("DELETE FROM flight_leg WHERE leg_id = %s", (leg_id,))
            if cursor.rowcount == 0:
                flash(f"Flight leg #{leg_id} was not found.", "warning")
            else:
                conn.commit()
                flash(f"Flight leg #{leg_id} deleted.", "success")
    except MySQLError as err:
        flash(friendly_mysql_error(err, "flight leg"), "danger")
    return redirect(url_for("legs"))


# ============================================================================
# 6. Flight Costs CRUD (Composite PK: flight_number, aircraft_type_code, valid_from_date)
# ============================================================================
@app.route("/costs")
def costs():
    q = (request.args.get("q") or "").strip()
    target_date = (request.args.get("on_date") or "").strip()
    rows = []
    try:
        with db_cursor() as (_, cursor):
            sql = "SELECT * FROM flight_cost WHERE 1=1"
            params: list = []
            if q:
                sql += " AND (flight_number LIKE %s OR aircraft_type_code LIKE %s)"
                params.extend([f"%{q}%", f"%{q}%"])
            if target_date:
                sql += " AND %s BETWEEN valid_from_date AND valid_to_date"
                params.append(target_date)
            sql += " ORDER BY flight_number, aircraft_type_code, valid_from_date DESC"
            cursor.execute(sql, tuple(params))
            rows = cursor.fetchall()
    except MySQLError as err:
        flash(friendly_mysql_error(err, "flight cost"), "danger")
    return render_template("costs.html", rows=rows, q=q, on_date=target_date)


@app.route("/costs/new", methods=["GET", "POST"])
def cost_new():
    schedules_list = []
    try:
        with db_cursor() as (conn, cursor):
            cursor.execute("SELECT flight_number FROM flight_schedule ORDER BY flight_number")
            schedules_list = cursor.fetchall()
            if request.method == "POST":
                flight_num = require_text(request.form.get("flight_number"), "Flight number", 10).upper()
                aircraft = require_text(request.form.get("aircraft_type_code"), "Aircraft type", 10).upper()
                vf = parse_date(request.form.get("valid_from_date"), "Valid-from date")
                vt = parse_date(request.form.get("valid_to_date"), "Valid-to date")
                if vt < vf:
                    raise ValueError("Valid-to date must not precede valid-from date.")
                amt = parse_decimal(request.form.get("cost_amount"), "Cost amount", allow_zero=True)

                cursor.execute(
                    """
                    INSERT INTO flight_cost (
                        flight_number, aircraft_type_code, valid_from_date, valid_to_date, cost_amount
                    ) VALUES (%s, %s, %s, %s, %s)
                    """,
                    (flight_num, aircraft, vf, vt, amt),
                )
                conn.commit()
                flash(f"Flight cost for {flight_num} ({aircraft}, from {vf}) created.", "success")
                return redirect(url_for("costs"))
    except ValueError as err:
        flash(str(err), "danger")
    except MySQLError as err:
        flash(friendly_mysql_error(err, "flight cost"), "danger")
    return render_template(
        "cost_form.html",
        item=request.form if request.method == "POST" else None,
        schedules_list=schedules_list,
        mode="new",
    )


@app.route("/costs/<flight_number>/<aircraft_type_code>/<valid_from_date>/edit", methods=["GET", "POST"])
def cost_edit(flight_number: str, aircraft_type_code: str, valid_from_date: str):
    item = None
    try:
        with db_cursor() as (conn, cursor):
            cursor.execute(
                """
                SELECT * FROM flight_cost
                WHERE flight_number=%s AND aircraft_type_code=%s AND valid_from_date=%s
                """,
                (flight_number, aircraft_type_code, valid_from_date),
            )
            item = cursor.fetchone()
            if not item:
                flash("Flight cost record was not found.", "warning")
                return redirect(url_for("costs"))

            if request.method == "POST":
                vf = parse_date(valid_from_date, "Valid-from date")
                vt = parse_date(request.form.get("valid_to_date"), "Valid-to date")
                if vt < vf:
                    raise ValueError("Valid-to date must not precede valid-from date.")
                amt = parse_decimal(request.form.get("cost_amount"), "Cost amount", allow_zero=True)

                cursor.execute(
                    """
                    UPDATE flight_cost
                    SET valid_to_date=%s, cost_amount=%s
                    WHERE flight_number=%s AND aircraft_type_code=%s AND valid_from_date=%s
                    """,
                    (vt, amt, flight_number, aircraft_type_code, vf),
                )
                conn.commit()
                flash(f"Flight cost for {flight_number} ({aircraft_type_code}, {valid_from_date}) updated.", "success")
                return redirect(url_for("costs"))
    except ValueError as err:
        flash(str(err), "danger")
    except MySQLError as err:
        flash(friendly_mysql_error(err, "flight cost"), "danger")
    return render_template("cost_form.html", item=item, schedules_list=[], mode="edit")


@app.route("/costs/<flight_number>/<aircraft_type_code>/<valid_from_date>/delete", methods=["POST"])
def cost_delete(flight_number: str, aircraft_type_code: str, valid_from_date: str):
    try:
        with db_cursor() as (conn, cursor):
            cursor.execute(
                """
                DELETE FROM flight_cost
                WHERE flight_number=%s AND aircraft_type_code=%s AND valid_from_date=%s
                """,
                (flight_number, aircraft_type_code, valid_from_date),
            )
            if cursor.rowcount == 0:
                flash("Flight cost record was not found.", "warning")
            else:
                conn.commit()
                flash(f"Flight cost for {flight_number} ({aircraft_type_code}, {valid_from_date}) deleted.", "success")
    except MySQLError as err:
        flash(friendly_mysql_error(err, "flight cost"), "danger")
    return redirect(url_for("costs"))


# ============================================================================
# 7. Payments CRUD
# ============================================================================
@app.route("/payments")
def payments():
    status = (request.args.get("status") or "").strip()
    rows = []
    try:
        with db_cursor() as (_, cursor):
            if status:
                cursor.execute("SELECT * FROM payment WHERE payment_status_code = %s ORDER BY payment_id DESC", (status,))
            else:
                cursor.execute("SELECT * FROM payment ORDER BY payment_id DESC LIMIT 200")
            rows = cursor.fetchall()
    except MySQLError as err:
        flash(friendly_mysql_error(err, "payment"), "danger")
    return render_template("payments.html", rows=rows, status=status)


@app.route("/payments/new", methods=["GET", "POST"])
def payment_new():
    if request.method == "POST":
        try:
            status = require_text(request.form.get("payment_status_code"), "Payment status", 15).upper()
            pay_dt = parse_datetime_utc(request.form.get("payment_date_utc"), "Payment date/time (UTC)")
            amt = parse_decimal(request.form.get("payment_amount"), "Payment amount", allow_zero=False)
            with db_cursor() as (conn, cursor):
                cursor.execute(
                    "INSERT INTO payment (payment_status_code, payment_date_utc, payment_amount) VALUES (%s, %s, %s)",
                    (status, pay_dt, amt),
                )
                new_id = cursor.lastrowid
                conn.commit()
            flash(f"Payment #{new_id} (${amt}) created.", "success")
            return redirect(url_for("payments"))
        except ValueError as err:
            flash(str(err), "danger")
        except MySQLError as err:
            flash(friendly_mysql_error(err, "payment"), "danger")
    return render_template("payment_form.html", item=request.form if request.method == "POST" else None, mode="new")


@app.route("/payments/<int:payment_id>/edit", methods=["GET", "POST"])
def payment_edit(payment_id: int):
    item = None
    try:
        with db_cursor() as (conn, cursor):
            cursor.execute("SELECT * FROM payment WHERE payment_id = %s", (payment_id,))
            item = cursor.fetchone()
            if not item:
                flash(f"Payment #{payment_id} was not found.", "warning")
                return redirect(url_for("payments"))
            if request.method == "POST":
                status = require_text(request.form.get("payment_status_code"), "Payment status", 15).upper()
                pay_dt = parse_datetime_utc(request.form.get("payment_date_utc"), "Payment date/time (UTC)")
                amt = parse_decimal(request.form.get("payment_amount"), "Payment amount", allow_zero=False)
                cursor.execute(
                    "UPDATE payment SET payment_status_code=%s, payment_date_utc=%s, payment_amount=%s WHERE payment_id=%s",
                    (status, pay_dt, amt, payment_id),
                )
                conn.commit()
                flash(f"Payment #{payment_id} updated.", "success")
                return redirect(url_for("payments"))
    except ValueError as err:
        flash(str(err), "danger")
    except MySQLError as err:
        flash(friendly_mysql_error(err, "payment"), "danger")
    return render_template("payment_form.html", item=item, mode="edit")


@app.route("/payments/<int:payment_id>/delete", methods=["POST"])
def payment_delete(payment_id: int):
    try:
        with db_cursor() as (conn, cursor):
            cursor.execute("DELETE FROM payment WHERE payment_id = %s", (payment_id,))
            if cursor.rowcount == 0:
                flash(f"Payment #{payment_id} was not found.", "warning")
            else:
                conn.commit()
                flash(f"Payment #{payment_id} deleted.", "success")
    except MySQLError as err:
        flash(friendly_mysql_error(err, "payment"), "danger")
    return redirect(url_for("payments"))


# ============================================================================
# 8. Reservations CRUD + Full Detail + Linking (Legs & Payments)
# ============================================================================
@app.route("/reservations")
def reservations():
    q = (request.args.get("q") or "").strip()
    status = (request.args.get("status") or "").strip()
    rows = []
    try:
        with db_cursor() as (_, cursor):
            sql = """
                SELECT
                    r.reservation_id, r.reservation_status_code, r.ticket_type_code,
                    r.travel_class_code, r.created_at_utc, r.party_size,
                    CONCAT(p.first_name, ' ', p.last_name) AS passenger_name,
                    COALESCE(ba.agent_name, 'Direct Booking') AS agent_name
                FROM reservation r
                JOIN passenger p ON r.main_passenger_id = p.passenger_id
                LEFT JOIN booking_agent ba ON r.booking_agent_id = ba.agent_id
                WHERE 1=1
            """
            params: list = []
            if q:
                like = f"%{q}%"
                sql += " AND (CAST(r.reservation_id AS CHAR) LIKE %s OR p.first_name LIKE %s OR p.last_name LIKE %s)"
                params.extend([like, like, like])
            if status:
                sql += " AND r.reservation_status_code = %s"
                params.append(status)
            sql += " ORDER BY r.reservation_id DESC LIMIT 200"
            cursor.execute(sql, tuple(params))
            rows = cursor.fetchall()
    except MySQLError as err:
        flash(friendly_mysql_error(err, "reservation"), "danger")
    return render_template("reservations.html", rows=rows, q=q, status=status)


def _load_reservation_form_choices(cursor) -> tuple[list[dict], list[dict]]:
    cursor.execute("SELECT passenger_id, first_name, last_name, email_address FROM passenger ORDER BY passenger_id DESC")
    pax = cursor.fetchall()
    cursor.execute("SELECT agent_id, agent_name FROM booking_agent ORDER BY agent_name")
    ag = cursor.fetchall()
    return pax, ag


@app.route("/reservations/new", methods=["GET", "POST"])
def reservation_new():
    pax_choices, agent_choices = [], []
    try:
        with db_cursor() as (conn, cursor):
            pax_choices, agent_choices = _load_reservation_form_choices(cursor)
            if request.method == "POST":
                main_pax = parse_positive_int(request.form.get("main_passenger_id"), "Main passenger")
                agent_id = parse_optional_int(request.form.get("booking_agent_id"), "Booking agent")
                status = require_text(request.form.get("reservation_status_code"), "Reservation status", 15).upper()
                ticket = require_text(request.form.get("ticket_type_code"), "Ticket type", 15).upper()
                t_class = require_text(request.form.get("travel_class_code"), "Travel class", 15).upper()
                created_at = parse_datetime_utc(request.form.get("created_at_utc"), "Creation date/time (UTC)")
                party_size = parse_positive_int(request.form.get("party_size"), "Party size")

                cursor.execute(
                    """
                    INSERT INTO reservation (
                        main_passenger_id, booking_agent_id, reservation_status_code,
                        ticket_type_code, travel_class_code, created_at_utc, party_size
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s)
                    """,
                    (main_pax, agent_id, status, ticket, t_class, created_at, party_size),
                )
                new_id = cursor.lastrowid
                conn.commit()
                flash(f"Reservation #{new_id} created.", "success")
                return redirect(url_for("reservation_detail", reservation_id=new_id))
    except ValueError as err:
        flash(str(err), "danger")
    except MySQLError as err:
        flash(friendly_mysql_error(err, "reservation"), "danger")
    return render_template(
        "reservation_form.html",
        item=request.form if request.method == "POST" else None,
        pax_choices=pax_choices,
        agent_choices=agent_choices,
        mode="new",
    )


@app.route("/reservations/<int:reservation_id>")
def reservation_detail(reservation_id: int):
    try:
        with db_cursor() as (_, cursor):
            cursor.execute(
                """
                SELECT
                    r.*,
                    p.first_name, p.second_name, p.last_name, p.email_address, p.phone_number,
                    ba.agent_name
                FROM reservation r
                JOIN passenger p ON r.main_passenger_id = p.passenger_id
                LEFT JOIN booking_agent ba ON r.booking_agent_id = ba.agent_id
                WHERE r.reservation_id = %s
                """,
                (reservation_id,),
            )
            res = cursor.fetchone()
            if not res:
                flash(f"Reservation #{reservation_id} was not found.", "warning")
                return redirect(url_for("reservations"))

            cursor.execute(
                """
                SELECT fl.*
                FROM reservation_leg rl
                JOIN flight_leg fl ON rl.leg_id = fl.leg_id
                WHERE rl.reservation_id = %s
                ORDER BY fl.leg_id
                """,
                (reservation_id,),
            )
            linked_legs = cursor.fetchall()

            cursor.execute(
                """
                SELECT p.*,
                    (SELECT COUNT(*) FROM reservation_payment rp2 WHERE rp2.payment_id = p.payment_id) AS shared_count
                FROM reservation_payment rp
                JOIN payment p ON rp.payment_id = p.payment_id
                WHERE rp.reservation_id = %s
                ORDER BY p.payment_id
                """,
                (reservation_id,),
            )
            linked_payments = cursor.fetchall()
            total_payments = sum(p["payment_amount"] for p in linked_payments)

            cursor.execute(
                """
                SELECT leg_id, flight_number, origin_airport_code, destination_airport_code, actual_departure_utc
                FROM flight_leg
                WHERE leg_id NOT IN (SELECT leg_id FROM reservation_leg WHERE reservation_id = %s)
                ORDER BY leg_id DESC LIMIT 100
                """,
                (reservation_id,),
            )
            available_legs = cursor.fetchall()

            cursor.execute(
                """
                SELECT payment_id, payment_status_code, payment_amount, payment_date_utc
                FROM payment
                WHERE payment_id NOT IN (SELECT payment_id FROM reservation_payment WHERE reservation_id = %s)
                ORDER BY payment_id DESC LIMIT 100
                """,
                (reservation_id,),
            )
            available_payments = cursor.fetchall()
    except MySQLError as err:
        flash(friendly_mysql_error(err, "reservation"), "danger")
        return redirect(url_for("reservations"))

    return render_template(
        "reservation_detail.html",
        res=res,
        linked_legs=linked_legs,
        linked_payments=linked_payments,
        total_payments=total_payments,
        available_legs=available_legs,
        available_payments=available_payments,
    )


@app.route("/reservations/<int:reservation_id>/edit", methods=["GET", "POST"])
def reservation_edit(reservation_id: int):
    pax_choices, agent_choices = [], []
    item = None
    try:
        with db_cursor() as (conn, cursor):
            pax_choices, agent_choices = _load_reservation_form_choices(cursor)
            cursor.execute("SELECT * FROM reservation WHERE reservation_id = %s", (reservation_id,))
            item = cursor.fetchone()
            if not item:
                flash(f"Reservation #{reservation_id} was not found.", "warning")
                return redirect(url_for("reservations"))

            if request.method == "POST":
                main_pax = parse_positive_int(request.form.get("main_passenger_id"), "Main passenger")
                agent_id = parse_optional_int(request.form.get("booking_agent_id"), "Booking agent")
                status = require_text(request.form.get("reservation_status_code"), "Reservation status", 15).upper()
                ticket = require_text(request.form.get("ticket_type_code"), "Ticket type", 15).upper()
                t_class = require_text(request.form.get("travel_class_code"), "Travel class", 15).upper()
                created_at = parse_datetime_utc(request.form.get("created_at_utc"), "Creation date/time (UTC)")
                party_size = parse_positive_int(request.form.get("party_size"), "Party size")

                cursor.execute(
                    """
                    UPDATE reservation
                    SET main_passenger_id=%s, booking_agent_id=%s, reservation_status_code=%s,
                        ticket_type_code=%s, travel_class_code=%s, created_at_utc=%s, party_size=%s
                    WHERE reservation_id=%s
                    """,
                    (main_pax, agent_id, status, ticket, t_class, created_at, party_size, reservation_id),
                )
                conn.commit()
                flash(f"Reservation #{reservation_id} updated.", "success")
                return redirect(url_for("reservation_detail", reservation_id=reservation_id))
    except ValueError as err:
        flash(str(err), "danger")
    except MySQLError as err:
        flash(friendly_mysql_error(err, "reservation"), "danger")
    return render_template("reservation_form.html", item=item, pax_choices=pax_choices, agent_choices=agent_choices, mode="edit")


@app.route("/reservations/<int:reservation_id>/delete", methods=["POST"])
def reservation_delete(reservation_id: int):
    try:
        with db_cursor() as (conn, cursor):
            cursor.execute("DELETE FROM reservation WHERE reservation_id = %s", (reservation_id,))
            if cursor.rowcount == 0:
                flash(f"Reservation #{reservation_id} was not found.", "warning")
            else:
                conn.commit()
                flash(f"Reservation #{reservation_id} and its link rows were deleted (payments and flight legs were preserved).", "success")
    except MySQLError as err:
        flash(friendly_mysql_error(err, "reservation"), "danger")
    return redirect(url_for("reservations"))


# --- Linking: Flight Legs <-> Reservation ---
@app.route("/reservations/<int:reservation_id>/legs/add", methods=["POST"])
def reservation_add_leg(reservation_id: int):
    try:
        leg_id = parse_positive_int(request.form.get("leg_id"), "Flight leg")
        with db_cursor() as (conn, cursor):
            cursor.execute(
                "SELECT 1 FROM reservation_leg WHERE reservation_id=%s AND leg_id=%s",
                (reservation_id, leg_id),
            )
            if cursor.fetchone():
                flash(f"Flight leg #{leg_id} is already linked to Reservation #{reservation_id}.", "warning")
            else:
                cursor.execute(
                    "INSERT INTO reservation_leg (reservation_id, leg_id) VALUES (%s, %s)",
                    (reservation_id, leg_id),
                )
                conn.commit()
                flash(f"Flight leg #{leg_id} linked to Reservation #{reservation_id}.", "success")
    except ValueError as err:
        flash(str(err), "danger")
    except MySQLError as err:
        flash(friendly_mysql_error(err, "flight leg link"), "danger")
    return redirect(url_for("reservation_detail", reservation_id=reservation_id))


@app.route("/reservations/<int:reservation_id>/legs/<int:leg_id>/remove", methods=["POST"])
def reservation_remove_leg(reservation_id: int, leg_id: int):
    try:
        with db_cursor() as (conn, cursor):
            cursor.execute(
                "DELETE FROM reservation_leg WHERE reservation_id=%s AND leg_id=%s",
                (reservation_id, leg_id),
            )
            conn.commit()
            flash(f"Removed link to Flight Leg #{leg_id} (the flight leg record itself was preserved).", "success")
    except MySQLError as err:
        flash(friendly_mysql_error(err, "flight leg link"), "danger")
    return redirect(url_for("reservation_detail", reservation_id=reservation_id))


# --- Linking: Payments <-> Reservation (Existing + Transactional Create & Link) ---
@app.route("/reservations/<int:reservation_id>/payments/add", methods=["POST"])
def reservation_add_payment(reservation_id: int):
    try:
        payment_id = parse_positive_int(request.form.get("payment_id"), "Payment")
        with db_cursor() as (conn, cursor):
            cursor.execute(
                "SELECT 1 FROM reservation_payment WHERE reservation_id=%s AND payment_id=%s",
                (reservation_id, payment_id),
            )
            if cursor.fetchone():
                flash(f"Payment #{payment_id} is already linked to Reservation #{reservation_id}.", "warning")
            else:
                cursor.execute(
                    "INSERT INTO reservation_payment (reservation_id, payment_id) VALUES (%s, %s)",
                    (reservation_id, payment_id),
                )
                conn.commit()
                flash(f"Payment #{payment_id} linked to Reservation #{reservation_id}.", "success")
    except ValueError as err:
        flash(str(err), "danger")
    except MySQLError as err:
        flash(friendly_mysql_error(err, "payment link"), "danger")
    return redirect(url_for("reservation_detail", reservation_id=reservation_id))


@app.route("/reservations/<int:reservation_id>/payments/create-and-link", methods=["POST"])
def reservation_create_and_link_payment(reservation_id: int):
    """Transactional operation: creates a payment and links it to the reservation atomically."""
    try:
        status = require_text(request.form.get("payment_status_code"), "Payment status", 15).upper()
        pay_dt = parse_datetime_utc(request.form.get("payment_date_utc"), "Payment date/time (UTC)")
        amt = parse_decimal(request.form.get("payment_amount"), "Payment amount", allow_zero=False)

        with db_cursor() as (conn, cursor):
            conn.start_transaction()
            cursor.execute(
                "INSERT INTO payment (payment_status_code, payment_date_utc, payment_amount) VALUES (%s, %s, %s)",
                (status, pay_dt, amt),
            )
            new_payment_id = cursor.lastrowid
            cursor.execute(
                "INSERT INTO reservation_payment (reservation_id, payment_id) VALUES (%s, %s)",
                (reservation_id, new_payment_id),
            )
            conn.commit()
            flash(f"Created Payment #{new_payment_id} (${amt}) and linked it to Reservation #{reservation_id}.", "success")
    except ValueError as err:
        flash(str(err), "danger")
    except MySQLError as err:
        flash(friendly_mysql_error(err, "payment"), "danger")
    return redirect(url_for("reservation_detail", reservation_id=reservation_id))


@app.route("/reservations/<int:reservation_id>/payments/<int:payment_id>/remove", methods=["POST"])
def reservation_remove_payment(reservation_id: int, payment_id: int):
    try:
        with db_cursor() as (conn, cursor):
            cursor.execute(
                "DELETE FROM reservation_payment WHERE reservation_id=%s AND payment_id=%s",
                (reservation_id, payment_id),
            )
            conn.commit()
            flash(f"Removed link to Payment #{payment_id} (the payment record itself was preserved).", "success")
    except MySQLError as err:
        flash(friendly_mysql_error(err, "payment link"), "danger")
    return redirect(url_for("reservation_detail", reservation_id=reservation_id))


# ============================================================================
# 9. Calendar Dates & Reference Codes (Read-Only Viewer)
# ============================================================================
@app.route("/reference")
def reference_view():
    month = (request.args.get("month") or "").strip()
    biz = (request.args.get("biz") or "").strip()
    dates = []
    try:
        with db_cursor() as (_, cursor):
            sql = "SELECT * FROM calendar_date WHERE 1=1"
            params: list = []
            if month:
                sql += " AND DATE_FORMAT(calendar_date, '%Y-%m') = %s"
                params.append(month)
            if biz in ("0", "1"):
                sql += " AND is_business_day = %s"
                params.append(int(biz))
            sql += " ORDER BY calendar_date LIMIT 100"
            cursor.execute(sql, tuple(params))
            dates = cursor.fetchall()
    except MySQLError as err:
        flash(friendly_mysql_error(err, "calendar date"), "danger")
    return render_template("reference.html", dates=dates, month=month, biz=biz)


if __name__ == "__main__":
    debug_mode = os.getenv("FLASK_DEBUG", "False").lower() == "true"
    app.run(host="127.0.0.1", port=5000, debug=debug_mode)
