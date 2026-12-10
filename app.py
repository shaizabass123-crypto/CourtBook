
from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash

import psycopg2
from datetime import date
import os

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "local-dev-only")

DATABASE_URL = os.environ.get("DATABASE_URL")

TIME_SLOTS = [
    f"{hour:02d}:00"
    for hour in range(8, 22)
]


def get_db():
    if not DATABASE_URL:
        raise RuntimeError("DATABASE_URL is not configured.")
    return psycopg2.connect(DATABASE_URL)


def create_table():
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id BIGSERIAL PRIMARY KEY,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            is_admin BOOLEAN DEFAULT FALSE
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS bookings (
            id BIGSERIAL PRIMARY KEY,
            court_name TEXT NOT NULL,
            booking_date TEXT NOT NULL,
            booking_time TEXT NOT NULL,
            user_id BIGINT REFERENCES users(id)
        )
    """)

    cursor.execute("""
        CREATE UNIQUE INDEX IF NOT EXISTS unique_court_slot
        ON bookings (court_name, booking_date, booking_time)
    """)

    conn.commit()
    cursor.close()
    conn.close()


create_table()

courts = [
    {
        "name": "Premium Badminton Court",
        "sport": "Badminton",
        "location": "Berlin",
        "price": 20
    },
    {
        "name": "City Tennis Court",
        "sport": "Tennis",
        "location": "Berlin",
        "price": 25
    },
    {
        "name": "Elite Basketball Court",
        "sport": "Basketball",
        "location": "Berlin",
        "price": 30
    },
    {
        "name": "Champions Football Pitch",
        "sport": "Football",
        "location": "Berlin",
        "price": 40
    }
]


def get_booked_times(court_name, booking_date):
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT booking_time
        FROM bookings
        WHERE court_name = %s AND booking_date = %s
    """, (court_name, booking_date))

    booked = [row[0] for row in cursor.fetchall()]
    conn.close()

    return booked

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not name or not email or not password:
            flash("Please fill in all fields.")
            return redirect(url_for("register"))

        if len(password) < 8:
            flash("Password must be at least 8 characters.")
            return redirect(url_for("register"))

        conn = get_db()
        cursor = conn.cursor()

        try:
            cursor.execute(
                "INSERT INTO users (name, email, password) VALUES (%s, %s, %s)",
                (name, email, generate_password_hash(password))
            )
            conn.commit()
        except psycopg2.IntegrityError:
            flash("This email is already registered.")
            return redirect(url_for("register"))
        finally:
            conn.close()

        flash("Account created! Please log in.")
        return redirect(url_for("login"))

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM users WHERE email = %s", (email,))
        user = cursor.fetchone()
        conn.close()

        if user and check_password_hash(user[3], password):
            session.clear()
            session["user_id"] = user[0]
            session["user_name"] = user[1]
             session["is_admin"] = user[4]

            return redirect(url_for("admin_dashboard") if user[4] == 1 else url_for("home"))

        flash("Invalid email or password.")

    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.")
    return redirect(url_for("home"))
@app.route("/admin/booking/<int:booking_id>")
def admin_booking_details(booking_id):
    if "user_id" not in session or not session.get("is_admin"):
        return "Access denied. Admins only.", 403

    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT bookings.id, bookings.court_name,
               bookings.booking_date, bookings.booking_time,
               users.name, users.email
        FROM bookings
        LEFT JOIN users ON bookings.user_id = users.id
        WHERE bookings.id = %s
    """, (booking_id,))

    booking = cursor.fetchone()
    conn.close()

    if booking is None:
        return "Booking not found.", 404

    return render_template("admin_booking_details.html", booking=booking)
@app.route("/admin/customers")
def admin_customers():
    if "user_id" not in session or not session.get("is_admin"):
        return "Access denied. Admins only.", 403

    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT users.id, users.name, users.email,
               COUNT(bookings.id)
        FROM users
        LEFT JOIN bookings ON users.id = bookings.user_id
        GROUP BY users.id
        ORDER BY users.id DESC
    """)

    customers = cursor.fetchall()
    conn.close()

    return render_template(
        "admin_customers.html",
        customers=customers
    )    
@app.route("/admin")
def admin_dashboard():
    if "user_id" not in session or not session.get("is_admin"):
        return "Access denied. Admins only.", 403

    search = request.args.get("search", "").strip()
    booking_date = request.args.get("booking_date", "").strip()

    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT bookings.id, bookings.court_name,
               bookings.booking_date, bookings.booking_time,
               users.name, users.email
        FROM bookings
        LEFT JOIN users ON bookings.user_id = users.id
        WHERE
            (users.name LIKE %s OR users.email LIKE %s OR %s = '')
            AND (bookings.booking_date = %s OR %s = '')
        ORDER BY bookings.id DESC
    """, (
        f"%{search}%",
        f"%{search}%",
        search,
        booking_date,
        booking_date
    ))

    bookings = cursor.fetchall()

    cursor.execute("SELECT id, name, email FROM users ORDER BY id DESC")
    users = cursor.fetchall()

    cursor.execute("SELECT COUNT(*) FROM bookings")
    total_bookings = cursor.fetchone()[0]
    total_users = len(users)

    conn.close()
    return render_template(
        "admin.html",
        bookings=bookings,
        users=users,
        total_bookings=total_bookings,
        total_users=total_users
    )
@app.route("/")
def home():
    return render_template("index.html", courts=courts)


@app.route("/book/<court_name>")
def booking(court_name):
    if not any(court["name"] == court_name for court in courts):
        return "Court not found", 404

    selected_date = request.args.get(
        "date", date.today().isoformat()
    )

    try:
        chosen_date = date.fromisoformat(selected_date)
        if chosen_date < date.today():
            selected_date = date.today().isoformat()
    except ValueError:
        selected_date = date.today().isoformat()

    booked_times = get_booked_times(court_name, selected_date)

    return render_template(
        "booking.html",
        court_name=court_name,
        selected_date=selected_date,
        time_slots=TIME_SLOTS,
        booked_times=booked_times,
        today=date.today().isoformat()
    )


@app.route("/confirm_booking", methods=["POST"])
def confirm_booking():
    if "user_id" not in session:
        flash("Please log in before booking a court.")
        return redirect(url_for("login"))

    court_name = request.form.get("court_name")
    booking_date = request.form.get("booking_date")
    booking_time = request.form.get("booking_time")
    user_id = session["user_id"]

    if not any(court["name"] == court_name for court in courts):
        return "Invalid court", 400

    try:
        chosen_date = date.fromisoformat(booking_date)
    except (ValueError, TypeError):
        return "Invalid booking date", 400

    if chosen_date < date.today():
        return "You cannot book a date in the past.", 400

    if booking_time not in TIME_SLOTS:
        return "Invalid booking time", 400

    conn = get_db()
    cursor = conn.cursor()

    try:
        cursor.execute("""
            INSERT INTO bookings
            (court_name, booking_date, booking_time, user_id)
            VALUES (%s, %s, %s, %s)
            ON CONFLICT (court_name, booking_date, booking_time)
            DO NOTHING
            RETURNING id
        """, (court_name, booking_date, booking_time, user_id))

        if cursor.fetchone() is None:
            conn.rollback()
            return "Sorry! This time slot has already been booked."

        conn.commit()

    except psycopg2.Error:
        conn.rollback()
        return "Booking could not be completed. Please try again.", 500

    finally:
        conn.close()
    return """
        <h1>Booking Confirmed!</h1>
        <p>Your court has been successfully booked.</p>
        <a href="/">Return to CourtBook</a>
        <br><br>
        <a href="/bookings">View My Bookings</a>
    """
@app.route("/bookings")
def my_bookings():
    if "user_id" not in session:
        flash("Please log in to view your bookings.")
        return redirect(url_for("login"))

    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT * FROM bookings
        WHERE user_id = %s
        ORDER BY id DESC
    """, (session["user_id"],))

    bookings = cursor.fetchall()
    conn.close()

    return render_template("bookings.html", bookings=bookings)
@app.route("/admin/cancel_booking/<int:booking_id>", methods=["POST"])
def admin_cancel_booking(booking_id):
    if "user_id" not in session or not session.get("is_admin"):
        return "Access denied. Admins only.", 403
    search = request.args.get("search", "").strip()
    booking_date = request.args.get("booking_date", "").strip()
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute(
        "DELETE FROM bookings WHERE id = %s",
        (booking_id,)
    )

    conn.commit()
    conn.close()

    return redirect(url_for("admin_dashboard"))
@app.route("/cancel_booking/<int:booking_id>", methods=["POST"])
@app.route("/cancel_booking/<int:booking_id>", methods=["POST"])
def cancel_booking(booking_id):
    if "user_id" not in session:
        flash("Please log in to cancel a booking.")
        return redirect(url_for("login"))

    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("""
        DELETE FROM bookings
        WHERE id = %s AND user_id = %s
    """, (booking_id, session["user_id"]))

    conn.commit()
    conn.close()

    return redirect(url_for("my_bookings"))

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5001, debug=True)
