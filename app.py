
from flask import Flask, render_template, request, redirect
import sqlite3
app = Flask(__name__)
def create_table():
    conn = sqlite3.connect("courtbook.db")
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS bookings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            court_name TEXT NOT NULL,
            booking_date TEXT NOT NULL,
            booking_time TEXT NOT NULL
        )
    """)

    conn.commit()
    conn.close()


create_table()
# Sample court information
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


@app.route("/")
def home():
    return render_template("index.html", courts=courts)
@app.route("/book/<court_name>")
def booking(court_name):
    return render_template("booking.html", court_name=court_name)
@app.route("/confirm_booking", methods=["POST"])
def confirm_booking():
    court_name = request.form["court_name"]
    booking_date = request.form["booking_date"]
    booking_time = request.form["booking_time"]

    conn = sqlite3.connect("courtbook.db")
    cursor = conn.cursor()

    cursor.execute(
        "INSERT INTO bookings (court_name, booking_date, booking_time) VALUES (?, ?, ?)",
        (court_name, booking_date, booking_time)
    )

    conn.commit()
    conn.close()

    return "Booking confirmed successfully!"
@app.route("/bookings")
def my_bookings():
    conn = sqlite3.connect("courtbook.db")
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM bookings ORDER BY id DESC")
    bookings = cursor.fetchall()

    conn.close()

    return render_template("bookings.html", bookings=bookings)
@app.route("/cancel_booking/<int:booking_id>", methods=["POST"])
def cancel_booking(booking_id):
    conn = sqlite3.connect("courtbook.db")
    cursor = conn.cursor()
    cursor.execute("DELETE FROM bookings WHERE id = ?", (booking_id,))
    conn.commit()
    conn.close()
    return redirect("/bookings")
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5001, debug=True)

