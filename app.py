
import os
import sqlite3
import json
from datetime import datetime
from flask import send_from_directory
from zoneinfo import ZoneInfo
from urllib.request import urlopen
from urllib.parse import urlencode


from apscheduler.schedulers.background import BackgroundScheduler
from pywebpush import webpush, WebPushException
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash
from flask import (
    Flask, render_template, request, redirect,
    url_for, session, flash, jsonify
)


app = Flask(__name__)

# Secret key: set SECRET_KEY in Render
app.secret_key = os.environ.get(
    "SECRET_KEY",
    "plantcare-local-development-key"
)

# Database and uploads
DATABASE = os.environ.get(
    "DATABASE_PATH",
    os.path.join(app.root_path, "plantcare.db")
)

UPLOAD_FOLDER = os.environ.get(
    "UPLOAD_FOLDER",
    os.path.join(app.root_path, "static/uploads")
)

ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}

app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER

# VAPID private key
app.config["VAPID_PRIVATE_KEY"] = os.environ.get(
    "VAPID_PRIVATE_KEY_PATH",
    os.path.join(app.root_path, "vapid_private.pem")
)

# VAPID public key
app.config["VAPID_PUBLIC_KEY"] = (
    "BAPI4ldy0Qa6MFh28UFSrjzOwdbrchuiEXdjKzfI8b2hc0h7d7SIgO3-v2Gh6LApp8dy1ZSurulZPfNZgQDVGyk"
)

app.config["VAPID_CLAIMS"] = {
    "sub": "mailto:sanvivenkatesh2007@gmail.com"
}

os.makedirs(UPLOAD_FOLDER, exist_ok=True)

TIMEZONE = ZoneInfo("Asia/Kolkata")



# ==========================================
# DATABASE
# ==========================================

def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS plants (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            plant_type TEXT NOT NULL,
            water TEXT NOT NULL,
            emoji TEXT DEFAULT '🌿',
            health TEXT DEFAULT 'Healthy',
            sunlight TEXT DEFAULT '',
            soil TEXT DEFAULT '',
            temperature TEXT DEFAULT '',
            photo TEXT DEFAULT '',
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS reminders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            plant_id INTEGER NOT NULL,
            reminder_type TEXT NOT NULL,
            reminder_date TEXT NOT NULL,
            reminder_time TEXT NOT NULL,
            notes TEXT DEFAULT '',
            completed INTEGER DEFAULT 0,
            notification_sent INTEGER DEFAULT 0,
            FOREIGN KEY (user_id) REFERENCES users(id),
            FOREIGN KEY (plant_id) REFERENCES plants(id)
        )
    """)

    # Update older databases safely
    columns = {
        row["name"]
        for row in conn.execute(
            "PRAGMA table_info(plants)"
        ).fetchall()
    }

    for name in ["sunlight", "soil", "temperature", "photo"]:
        if name not in columns:
            conn.execute(
                f"ALTER TABLE plants ADD COLUMN {name} TEXT DEFAULT ''"
            )

    columns = {
        row["name"]
        for row in conn.execute(
            "PRAGMA table_info(reminders)"
        ).fetchall()
    }

    if "notification_sent" not in columns:
        conn.execute("""
            ALTER TABLE reminders
            ADD COLUMN notification_sent INTEGER DEFAULT 0
        """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS push_subscriptions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            subscription TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    """)
    # ==========================================
    # USER REWARD SYSTEM
    # ==========================================

    conn.execute("""
    CREATE TABLE IF NOT EXISTS user_rewards (
        user_id INTEGER PRIMARY KEY,
        completed_count INTEGER DEFAULT 0,
        coins INTEGER DEFAULT 0,
        FOREIGN KEY (user_id) REFERENCES users(id)
        )
    """)
    conn.commit()
    conn.close()


# ==========================================
# FILE VALIDATION
# ==========================================

def allowed_file(filename):
    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS
    )


# ==========================================
# SEND PUSH NOTIFICATION
# ==========================================

def send_push_notification(user_id, title, body):

    conn = get_db()

    subscriptions = conn.execute("""
        SELECT id, subscription
        FROM push_subscriptions
        WHERE user_id = ?
    """, (user_id,)).fetchall()

    conn.close()

    if not subscriptions:
        print("No push subscriptions found for user:", user_id)
        return False

    sent = False

    for sub in subscriptions:

        try:
            webpush(
                subscription_info=json.loads(sub["subscription"]),
                data=json.dumps({
                    "title": title,
                    "body": body,
                    "url": "/dashboard"
                }),
                vapid_private_key=app.config["VAPID_PRIVATE_KEY"],
                vapid_claims=app.config["VAPID_CLAIMS"]
            )

            print("Push notification sent successfully!")
            sent = True

        except WebPushException as error:

            print("Push notification error:", error)

            status_code = getattr(
                getattr(error, "response", None),
                "status_code",
                None
            )

            if status_code in (404, 410):
                conn = get_db()

                conn.execute("""
                    DELETE FROM push_subscriptions
                    WHERE id = ?
                """, (sub["id"],))

                conn.commit()
                conn.close()

        except Exception as error:
            print("Unexpected push error:", error)

    return sent


# ==========================================
# AUTOMATIC REMINDER CHECKER
# ==========================================

def check_reminders():

    now = datetime.now(TIMEZONE)

    current_date = now.strftime("%Y-%m-%d")
    current_time = now.strftime("%H:%M")

    conn = get_db()

    reminders = conn.execute("""
        SELECT reminders.*, plants.name AS plant_name
        FROM reminders
        JOIN plants ON reminders.plant_id = plants.id
        WHERE reminders.completed = 0
          AND reminders.notification_sent = 0
          AND (
              reminders.reminder_date < ?
              OR (
                  reminders.reminder_date = ?
                  AND reminders.reminder_time <= ?
              )
          )
    """, (
        current_date,
        current_date,
        current_time
    )).fetchall()

    conn.close()

    for reminder in reminders:

        title = "🌱 PlantCare Reminder"

        body = (
            f"Time to care for {reminder['plant_name']}! "
            f"Task: {reminder['reminder_type']}."
        )

        if reminder["notes"]:
            body += f" Note: {reminder['notes']}"

        try:
            sent = send_push_notification(
                reminder["user_id"],
                title,
                body
            )

            if sent:
                conn = get_db()

                conn.execute("""
                    UPDATE reminders
                    SET notification_sent = 1
                    WHERE id = ?
                """, (reminder["id"],))

                conn.commit()
                conn.close()

                print(
                    "Reminder notification processed:",
                    reminder["plant_name"]
                )

        except Exception as error:
            print("Reminder processing error:", error)


# ==========================================
# SCHEDULER
# ==========================================

scheduler = BackgroundScheduler(timezone=TIMEZONE)


def start_scheduler():

    if not scheduler.running:

        scheduler.add_job(
            check_reminders,
            trigger="interval",
            seconds=30,
            id="plant_reminder_checker",
            replace_existing=True,
            max_instances=1
        )

        scheduler.start()

        print("PlantCare reminder scheduler started!")


# ==========================================
# WELCOME PAGE
# ==========================================

@app.route("/")
def welcome():

    if "user_id" in session:
        return redirect(url_for("dashboard"))

    return render_template("welcome.html")


# ==========================================
# PLANT DETAILS
# ==========================================

@app.route("/plant/<int:plant_id>")
def plant_details(plant_id):

    if "user_id" not in session:
        return redirect(url_for("login"))

    conn = get_db()

    plant = conn.execute("""
        SELECT * FROM plants
        WHERE id = ? AND user_id = ?
    """, (plant_id, session["user_id"])).fetchone()

    conn.close()

    if plant is None:
        flash("Plant not found.")
        return redirect(url_for("dashboard"))

    return render_template("plant_details.html", plant=plant)


# ==========================================
# SIGN UP
# ==========================================

@app.route("/signup", methods=["GET", "POST"])
def signup():

    if request.method == "POST":

        name = request.form["name"].strip()
        email = request.form["email"].strip().lower()
        password = request.form["password"]
        confirm_password = request.form["confirm_password"]

        if not name or not email or not password:
            flash("Please fill in all fields.")
            return redirect(url_for("signup"))

        if password != confirm_password:
            flash("Passwords do not match.")
            return redirect(url_for("signup"))

        if len(password) < 8:
            flash("Password must contain at least 8 characters.")
            return redirect(url_for("signup"))

        conn = get_db()

        try:
            conn.execute("""
                INSERT INTO users (name, email, password)
                VALUES (?, ?, ?)
            """, (
                name,
                email,
                generate_password_hash(password)
            ))

            conn.commit()
            flash("Account created successfully!")

        except sqlite3.IntegrityError:
            conn.close()
            flash("This email is already registered.")
            return redirect(url_for("signup"))

        conn.close()

        return redirect(url_for("login"))

    return render_template("signup.html")


# ==========================================
# SIGN IN
# ==========================================

@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        email = request.form["email"].strip().lower()
        password = request.form["password"]

        conn = get_db()

        user = conn.execute("""
            SELECT * FROM users WHERE email = ?
        """, (email,)).fetchone()

        conn.close()

        if user and check_password_hash(user["password"], password):

            session.clear()
            session["user_id"] = user["id"]
            session["user_name"] = user["name"]

            return redirect(url_for("dashboard"))

        flash("Invalid email or password.")

    return render_template("login.html")


# ==========================================
# DASHBOARD
# ==========================================

@app.route("/dashboard")
def dashboard():

    if "user_id" not in session:
        return redirect(url_for("login"))

    return render_template(
        "index.html",
        user_name=session.get("user_name", "Plant Lover")
    )


# ==========================================
# PLANTCARE WEATHER ASSISTANT
# ==========================================

@app.route("/api/weather")
def get_weather():

    if "user_id" not in session:
        return jsonify({"error": "Please sign in"}), 401

    area = request.args.get("area", "").strip()

    if not area:
        return jsonify({"error": "Please enter your area"}), 400

    try:
        # FIND LOCATION
        geo_url = (
            "https://geocoding-api.open-meteo.com/v1/search?"
            + urlencode({
                "name": area,
                "count": 1,
                "language": "en",
                "format": "json"
            })
        )

        with urlopen(geo_url, timeout=10) as response:
            location_data = json.loads(response.read().decode())

        locations = location_data.get("results", [])

        if not locations:
            return jsonify({
                "error": "Area not found. Please check the spelling."
            }), 404

        location = locations[0]

        latitude = location["latitude"]
        longitude = location["longitude"]

        # GET WEATHER FORECAST
        weather_url = (
            "https://api.open-meteo.com/v1/forecast?"
            + urlencode({
                "latitude": latitude,
                "longitude": longitude,
                "current": (
                    "temperature_2m,"
                    "relative_humidity_2m,"
                    "precipitation,"
                    "weather_code,"
                    "wind_speed_10m"
                ),
                "daily": (
                    "precipitation_sum,"
                    "precipitation_probability_max,"
                    "temperature_2m_max"
                ),
                "forecast_days": 1,
                "timezone": "auto"
            })
        )

        with urlopen(weather_url, timeout=10) as response:
            weather_data = json.loads(response.read().decode())

        current = weather_data["current"]
        daily = weather_data["daily"]

        temperature = current["temperature_2m"]
        rain = daily["precipitation_sum"][0] or 0
        rain_probability = (
            daily["precipitation_probability_max"][0] or 0
        )

        weather_code = current["weather_code"]

        # WEATHER DESCRIPTION
        descriptions = {
            0: "Clear Sky ☀️",
            1: "Mainly Clear 🌤️",
            2: "Partly Cloudy ⛅",
            3: "Cloudy ☁️",
            45: "Foggy 🌫️",
            48: "Foggy 🌫️",
            51: "Light Drizzle 🌦️",
            53: "Drizzle 🌦️",
            55: "Heavy Drizzle 🌧️",
            61: "Light Rain 🌧️",
            63: "Moderate Rain 🌧️",
            65: "Heavy Rain 🌧️",
            71: "Light Snow ❄️",
            73: "Snow ❄️",
            75: "Heavy Snow ❄️",
            80: "Rain Showers 🌦️",
            81: "Rain Showers 🌧️",
            82: "Heavy Rain Showers 🌧️",
            95: "Thunderstorm ⛈️",
            96: "Thunderstorm with Hail ⛈️",
            99: "Severe Thunderstorm ⛈️"
        }

        description = descriptions.get(
            weather_code, "Variable Weather"
        )

        # WATERING ADVICE
        if rain >= 2 or rain_probability >= 70:
            watering = "SKIP OR CHECK SOIL"
            watering_advice = (
                "Rain is expected. Check the soil before watering. "
                "Skip today's watering if the soil is already moist."
            )

        elif temperature >= 35:
            watering = "CHECK SOIL"
            watering_advice = (
                "It is very hot today. Check soil moisture and "
                "water if needed, preferably during the cooler hours."
            )

        else:
            watering = "WATER IF NEEDED"
            watering_advice = (
                "No strong rain signal is forecast. Check the top "
                "layer of soil and water if your plant needs it."
            )

        # FERTILIZER ADVICE
        if temperature >= 35 or rain >= 10 or weather_code >= 95:
            fertilizer = "POSTPONE IF POSSIBLE"
            fertilizer_advice = (
                "Weather conditions may stress plants or wash away "
                "fertilizer. Consider postponing until conditions improve."
            )
        else:
            fertilizer = "CHECK PLANT SCHEDULE"
            fertilizer_advice = (
                "Weather looks reasonably suitable, but fertilize "
                "only if your plant's normal care schedule requires it."
            )

        return jsonify({
            "location": location["name"],
            "country": location.get("country", ""),
            "temperature": temperature,
            "humidity": current["relative_humidity_2m"],
            "wind": current["wind_speed_10m"],
            "description": description,
            "rain": rain,
            "rain_probability": rain_probability,
            "watering": watering,
            "watering_advice": watering_advice,
            "fertilizer": fertilizer,
            "fertilizer_advice": fertilizer_advice
        })

    except Exception as error:
        print("Weather API error:", error)

        return jsonify({
            "error": "Unable to fetch weather. Please try again."
        }), 502

# ==========================================
# GET PLANTS
# ==========================================

@app.route("/api/plants", methods=["GET"])
def get_plants():

    if "user_id" not in session:
        return jsonify({"error": "Please sign in"}), 401

    conn = get_db()

    plants = conn.execute("""
        SELECT * FROM plants
        WHERE user_id = ?
        ORDER BY id DESC
    """, (session["user_id"],)).fetchall()

    conn.close()

    return jsonify([dict(p) for p in plants])


# ==========================================
# ADD PLANT
# ==========================================

@app.route("/api/plants", methods=["POST"])
def add_plant():

    if "user_id" not in session:
        return jsonify({"error": "Please sign in"}), 401

    name = request.form.get("name", "").strip()
    plant_type = request.form.get("type", "Indoor Plant")
    water = request.form.get("water", "Daily")
    sunlight = request.form.get("sunlight", "")
    soil = request.form.get("soil", "")
    temperature = request.form.get("temperature", "")
    emoji = request.form.get("emoji", "🌿")

    if not name:
        return jsonify({"error": "Plant name is required"}), 400

    photo = ""
    file = request.files.get("photo")

    if file and file.filename:

        if not allowed_file(file.filename):
            return jsonify({"error": "Invalid image format"}), 400

        filename = secure_filename(file.filename)
        filename = (
            f"{session['user_id']}_"
            f"{datetime.now().strftime('%Y%m%d%H%M%S%f')}_"
            f"{filename}"
        )

        file.save(os.path.join(UPLOAD_FOLDER, filename))
        photo = filename

    conn = get_db()

    cursor = conn.execute("""
        INSERT INTO plants (
            user_id, name, plant_type, water, emoji,
            health, sunlight, soil, temperature, photo
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        session["user_id"], name, plant_type, water,
        emoji, "Healthy", sunlight, soil, temperature, photo
    ))

    plant_id = cursor.lastrowid
    conn.commit()

    plant = conn.execute("""
        SELECT * FROM plants WHERE id = ?
    """, (plant_id,)).fetchone()

    conn.close()

    return jsonify(dict(plant)), 201


# ==========================================
# EDIT PLANT
# ==========================================

@app.route("/api/plants/<int:plant_id>", methods=["PUT"])
def edit_plant(plant_id):

    if "user_id" not in session:
        return jsonify({"error": "Please sign in"}), 401

    if request.is_json:
        data = request.get_json(silent=True) or {}
        get_value = data.get
    else:
        get_value = request.form.get

    name = get_value("name", "").strip()
    plant_type = get_value("type", "Indoor Plant")
    water = get_value("water", "Daily")
    emoji = get_value("emoji", "🌿")
    sunlight = get_value("sunlight", "")
    soil = get_value("soil", "")
    temperature = get_value("temperature", "")

    if not name:
        return jsonify({"error": "Plant name is required"}), 400

    conn = get_db()

    existing = conn.execute("""
        SELECT * FROM plants
        WHERE id = ? AND user_id = ?
    """, (plant_id, session["user_id"])).fetchone()

    if existing is None:
        conn.close()
        return jsonify({"error": "Plant not found"}), 404

    photo = existing["photo"] or ""
    file = request.files.get("photo")

    if file and file.filename:

        if not allowed_file(file.filename):
            conn.close()
            return jsonify({"error": "Invalid image format"}), 400

        filename = secure_filename(file.filename)
        filename = (
            f"{session['user_id']}_"
            f"{datetime.now().strftime('%Y%m%d%H%M%S%f')}_"
            f"{filename}"
        )

        file.save(os.path.join(UPLOAD_FOLDER, filename))
        photo = filename

    conn.execute("""
        UPDATE plants
        SET name = ?, plant_type = ?, water = ?,
            emoji = ?, sunlight = ?, soil = ?,
            temperature = ?, photo = ?
        WHERE id = ? AND user_id = ?
    """, (
        name, plant_type, water, emoji,
        sunlight, soil, temperature, photo,
        plant_id, session["user_id"]
    ))

    conn.commit()

    plant = conn.execute("""
        SELECT * FROM plants
        WHERE id = ? AND user_id = ?
    """, (plant_id, session["user_id"])).fetchone()

    conn.close()

    return jsonify(dict(plant))


# ==========================================
# DELETE PLANT
# ==========================================

@app.route("/api/plants/<int:plant_id>", methods=["DELETE"])
def delete_plant(plant_id):

    if "user_id" not in session:
        return jsonify({"error": "Please sign in"}), 401

    conn = get_db()

    plant = conn.execute("""
        SELECT photo FROM plants
        WHERE id = ? AND user_id = ?
    """, (plant_id, session["user_id"])).fetchone()

    if plant is None:
        conn.close()
        return jsonify({"error": "Plant not found"}), 404

    conn.execute("""
        DELETE FROM reminders
        WHERE plant_id = ? AND user_id = ?
    """, (plant_id, session["user_id"]))

    conn.execute("""
        DELETE FROM plants
        WHERE id = ? AND user_id = ?
    """, (plant_id, session["user_id"]))

    conn.commit()
    conn.close()

    if plant["photo"]:
        path = os.path.join(UPLOAD_FOLDER, plant["photo"])

        if os.path.isfile(path):
            os.remove(path)

    return jsonify({"message": "Plant deleted successfully"})


# ==========================================
# GET REMINDERS
# ==========================================

@app.route("/api/reminders", methods=["GET"])
def get_reminders():

    if "user_id" not in session:
        return jsonify({"error": "Please sign in"}), 401

    conn = get_db()

    reminders = conn.execute("""
        SELECT reminders.*, plants.name AS plant_name
        FROM reminders
        JOIN plants ON reminders.plant_id = plants.id
        WHERE reminders.user_id = ?
        ORDER BY reminders.reminder_date, reminders.reminder_time
    """, (session["user_id"],)).fetchall()

    conn.close()

    return jsonify([dict(r) for r in reminders])


# ==========================================
# ADD REMINDER
# ==========================================

@app.route("/api/reminders", methods=["POST"])
def add_reminder():

    if "user_id" not in session:
        return jsonify({"error": "Please sign in"}), 401

    data = request.get_json(silent=True) or {}

    plant_id = data.get("plant_id")
    reminder_type = data.get("reminder_type")
    reminder_date = data.get("reminder_date")
    reminder_time = data.get("reminder_time")
    notes = data.get("notes", "")

    if not all([
        plant_id, reminder_type,
        reminder_date, reminder_time
    ]):
        return jsonify({"error": "Please fill in all required fields"}), 400

    if reminder_type not in ["Watering", "Fertilizer"]:
        return jsonify({"error": "Invalid reminder type"}), 400

    try:
        plant_id = int(plant_id)
        datetime.strptime(reminder_date, "%Y-%m-%d")
        datetime.strptime(reminder_time, "%H:%M")
    except (ValueError, TypeError):
        return jsonify({"error": "Invalid plant, date or time"}), 400

    conn = get_db()

    plant = conn.execute("""
        SELECT id FROM plants
        WHERE id = ? AND user_id = ?
    """, (plant_id, session["user_id"])).fetchone()

    if plant is None:
        conn.close()
        return jsonify({"error": "Plant not found"}), 404

    cursor = conn.execute("""
        INSERT INTO reminders (
            user_id, plant_id, reminder_type,
            reminder_date, reminder_time, notes
        )
        VALUES (?, ?, ?, ?, ?, ?)
    """, (
        session["user_id"], plant_id, reminder_type,
        reminder_date, reminder_time, notes
    ))

    reminder_id = cursor.lastrowid
    conn.commit()

    reminder = conn.execute("""
        SELECT reminders.*, plants.name AS plant_name
        FROM reminders
        JOIN plants ON reminders.plant_id = plants.id
        WHERE reminders.id = ?
    """, (reminder_id,)).fetchone()

    conn.close()

    return jsonify(dict(reminder)), 201


# ==========================================
# COMPLETE REMINDER
# ==========================================

@app.route("/api/reminders/<int:reminder_id>", methods=["PATCH"])
def complete_reminder(reminder_id):

    if "user_id" not in session:
        return jsonify({"error": "Please sign in"}), 401

    user_id = session["user_id"]

    conn = get_db()

    try:
        # Check whether this reminder belongs to the user
        reminder = conn.execute("""
            SELECT id, completed
            FROM reminders
            WHERE id = ? AND user_id = ?
        """, (reminder_id, user_id)).fetchone()

        if reminder is None:
            return jsonify({"error": "Reminder not found"}), 404

        if reminder["completed"]:
            return jsonify({
                "message": "Already completed",
                "already_completed": True
            })

        # Mark reminder completed
        conn.execute("""
            UPDATE reminders
            SET completed = 1
            WHERE id = ? AND user_id = ? AND completed = 0
        """, (reminder_id, user_id))

        # Create reward record if it doesn't exist
        conn.execute("""
            INSERT OR IGNORE INTO user_rewards
            (user_id, completed_count, coins)
            VALUES (?, 0, 0)
        """, (user_id,))

        # Increase completed reminder count
        conn.execute("""
            UPDATE user_rewards
            SET completed_count = completed_count + 1
            WHERE user_id = ?
        """, (user_id,))

        reward = conn.execute("""
            SELECT completed_count, coins
            FROM user_rewards
            WHERE user_id = ?
        """, (user_id,)).fetchone()

        completed_count = reward["completed_count"]

        # Award 10 coins for every 21 reminders
        if completed_count % 21 == 0:

            conn.execute("""
                UPDATE user_rewards
                SET coins = coins + 10
                WHERE user_id = ?
            """, (user_id,))

            coins_earned = 10

        else:
            coins_earned = 0

        conn.commit()

        updated_reward = conn.execute("""
            SELECT completed_count, coins
            FROM user_rewards
            WHERE user_id = ?
        """, (user_id,)).fetchone()

        return jsonify({
            "message": "Reminder completed!",
            "completed_count": updated_reward["completed_count"],
            "coins": updated_reward["coins"],
            "coins_earned": coins_earned
        })

    except Exception as error:
        conn.rollback()
        print("Reward error:", error)
        return jsonify({"error": "Unable to complete reminder"}), 500

    finally:
        conn.close()



@app.route("/api/rewards", methods=["GET"])
def get_rewards():

    if "user_id" not in session:
        return jsonify({"error": "Please sign in"}), 401

    user_id = session["user_id"]

    conn = get_db()

    conn.execute("""
        INSERT OR IGNORE INTO user_rewards
        (user_id, completed_count, coins)
        VALUES (?, 0, 0)
    """, (user_id,))

    conn.commit()

    reward = conn.execute("""
        SELECT completed_count, coins
        FROM user_rewards
        WHERE user_id = ?
    """, (user_id,)).fetchone()

    conn.close()

    completed = reward["completed_count"]

    return jsonify({
        "completed_count": completed,
        "coins": reward["coins"],
        "next_milestone": ((completed // 21) + 1) * 21,
        "progress": completed % 21
    })


# ==========================================
# DELETE REMINDER
# ==========================================

@app.route("/api/reminders/<int:reminder_id>", methods=["DELETE"])
def delete_reminder(reminder_id):

    if "user_id" not in session:
        return jsonify({"error": "Please sign in"}), 401

    conn = get_db()

    cursor = conn.execute("""
        DELETE FROM reminders
        WHERE id = ? AND user_id = ?
    """, (reminder_id, session["user_id"]))

    conn.commit()
    conn.close()

    if cursor.rowcount == 0:
        return jsonify({"error": "Reminder not found"}), 404

    return jsonify({"message": "Reminder deleted successfully"})


# ==========================================
# SAVE PUSH SUBSCRIPTION
# ==========================================

@app.route("/api/subscribe", methods=["POST"])
def save_subscription():

    if "user_id" not in session:
        return jsonify({"error": "Please sign in"}), 401

    subscription = request.get_json(silent=True)

    if not subscription or "endpoint" not in subscription:
        return jsonify({"error": "Invalid subscription"}), 400

    conn = get_db()

    existing = conn.execute("""
        SELECT id FROM push_subscriptions
        WHERE user_id = ? AND subscription = ?
    """, (
        session["user_id"],
        json.dumps(subscription)
    )).fetchone()

    if not existing:
        conn.execute("""
            INSERT INTO push_subscriptions (user_id, subscription)
            VALUES (?, ?)
        """, (
            session["user_id"],
            json.dumps(subscription)
        ))

        conn.commit()

    conn.close()

    return jsonify({
        "message": "Subscription saved successfully!"
    }), 201


# ==========================================
# LOGOUT
# ==========================================

@app.route("/logout")
def logout():

    session.clear()
    return redirect(url_for("welcome"))


# ==========================================
# RUN APPLICATION
# ==========================================


@app.route("/service-worker.js")
def service_worker():
    return send_from_directory(
        os.path.join(app.root_path, "static"),
        "service-worker.js",
        mimetype="application/javascript"
    )


print("\n========== PLANTCARE DEBUG ==========")
print("APP FILE:", os.path.abspath(__file__))
print("REWARDS ROUTE:", app.url_map)
print("=====================================\n")


if __name__ == "__main__":
    init_db()
    start_scheduler()

    app.run(
        debug=True,
        use_reloader=False
    )