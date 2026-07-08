import csv
import io
import logging
import secrets
import time
from datetime import datetime
from typing import Optional

from flask import Blueprint, Response, current_app, flash, jsonify, redirect, render_template, request, session, url_for

from models import (
    authenticate_user,
    create_emergency_alert,
    create_user,
    delete_user,
    get_audit_logs,
    get_all_users,
    get_emergency_alerts,
    get_stats,
    get_user_by_id,
    get_weather_history,
    log_audit_event,
    log_weather_search,
    update_emergency_status,
    update_user_profile,
)
from utils import fetch_weather_data, generate_safety_recommendation, resolve_location_from_ip, suggest_rescue_center, reverse_geocode_coordinates

logger = logging.getLogger(__name__)
bp = Blueprint("main", __name__)


@bp.before_request
def enforce_session_and_csrf() -> Optional[tuple]:
    if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
        token = request.form.get("csrf_token") or request.headers.get("X-CSRFToken")
        if token != session.get("csrf_token"):
            flash("Invalid request. Please try again.", "error")
            return redirect(url_for("main.dashboard"))

    if session.get("user_id"):
        now = time.time()
        last_seen = session.get("last_seen", now)
        if now - last_seen > 1800:
            session.clear()
            flash("Your session timed out. Please log in again.", "warning")
            return redirect(url_for("main.login"))
        session["last_seen"] = now


def ensure_csrf_token() -> str:
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_hex(16)
    return session["csrf_token"]


@bp.context_processor
def inject_context():
    return {
        "current_user": get_user_by_id(session.get("user_id")) if session.get("user_id") else None,
        "csrf_token": ensure_csrf_token,
    }


def emit_live_alert(alert_type: str, data: dict) -> None:
    socketio = current_app.extensions.get("socketio")
    if socketio is not None:
        socketio.emit("new_alert", {"type": alert_type, **data}, broadcast=True)


@bp.route("/")
def index():
    return render_template("index.html")


@bp.route("/login", methods=["GET", "POST"])
def login():
    if session.get("user_id"):
        return redirect(url_for("main.dashboard"))
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        remember = request.form.get("remember") == "on"
        user = authenticate_user(username, password)
        if user:
            session.clear()
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            session["role"] = user["role"]
            session["last_seen"] = time.time()
            if remember:
                session.permanent = True
            log_audit_event(user["id"], "login", "Successful login")
            flash("Login successful.", "success")
            return redirect(url_for("main.dashboard"))
        flash("Invalid login details.", "error")
    return render_template("login.html")


@bp.route("/register", methods=["GET", "POST"])
def register():
    if session.get("user_id"):
        return redirect(url_for("main.dashboard"))
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")
        role = request.form.get("role", "Fisherman")

        if not username or not email or not password:
            flash("Please complete every field.", "error")
            return render_template("register.html")
        if password != confirm:
            flash("Passwords do not match.", "error")
            return render_template("register.html")
        if role not in {"Fisherman", "Administrator"}:
            flash("Invalid role selected.", "error")
            return render_template("register.html")

        user = create_user(username, email, password, role)
        if user:
            log_audit_event(user["id"], "register", "New account created")
            flash("Registration successful. You can now log in.", "success")
            return redirect(url_for("main.login"))
        flash("That username or email is already taken.", "error")
    return render_template("register.html")


@bp.route("/logout", methods=["GET", "POST"])
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("main.login"))


@bp.route("/dashboard")
def dashboard():
    if not session.get("user_id"):
        flash("Please log in to continue.", "warning")
        return redirect(url_for("main.login"))
    user = get_user_by_id(session["user_id"])
    return render_template("dashboard.html", user=user)


@bp.route("/profile", methods=["GET", "POST"])
def profile():
    if not session.get("user_id"):
        flash("Please log in to continue.", "warning")
        return redirect(url_for("main.login"))
    user = get_user_by_id(session["user_id"])
    if request.method == "POST":
        payload = {
            "profile_photo": request.form.get("profile_photo", ""),
            "boat_name": request.form.get("boat_name", "").strip(),
            "harbor": request.form.get("harbor", "").strip(),
            "emergency_contact_name": request.form.get("emergency_contact_name", "").strip(),
            "emergency_contact_phone": request.form.get("emergency_contact_phone", "").strip(),
            "fishing_experience": request.form.get("fishing_experience", "").strip(),
            "location_preference": request.form.get("location_preference", "").strip(),
            "dark_mode": request.form.get("dark_mode", "1"),
            "accessibility_mode": request.form.get("accessibility_mode", "standard"),
        }
        updated_user = update_user_profile(session["user_id"], payload)
        if updated_user:
            log_audit_event(session["user_id"], "profile_update", "Profile updated")
            flash("Profile updated successfully.", "success")
            user = updated_user
        else:
            flash("Unable to update profile right now.", "error")
    return render_template("profile.html", user=user)


@bp.route("/history")
def history():
    if not session.get("user_id"):
        flash("Please log in to continue.", "warning")
        return redirect(url_for("main.login"))
    rows = get_weather_history(session["user_id"])
    return render_template("history.html", history=rows)


@bp.route("/emergency", methods=["GET", "POST"])
def emergency():
    if not session.get("user_id"):
        flash("Please log in to continue.", "warning")
        return redirect(url_for("main.login"))

    if request.method == "POST":
        user_name = request.form.get("user_name", "").strip()
        location = request.form.get("location", "").strip()
        reason = request.form.get("reason", "").strip()
        time_value = request.form.get("time", "")
        latitude = request.form.get("latitude", "")
        longitude = request.form.get("longitude", "")
        rescue_center = request.form.get("rescue_center", "") or suggest_rescue_center(location)
        notes = request.form.get("notes", "").strip()
        if not user_name or not location or not reason or not time_value:
            flash("All emergency fields are required.", "error")
            return render_template("emergency.html")

        create_emergency_alert(
            session["user_id"],
            user_name,
            time_value,
            location,
            reason,
            latitude=float(latitude) if latitude else None,
            longitude=float(longitude) if longitude else None,
            rescue_center=rescue_center,
            notes=notes,
        )
        log_audit_event(session["user_id"], "emergency_alert", f"SOS at {location}")
        emit_live_alert(
            "emergency",
            {
                "title": "SOS Alert Triggered",
                "message": f"{user_name} reported an emergency near {location}.",
                "time": datetime.utcnow().strftime("%H:%M")
            },
        )
        flash("SOS alert submitted successfully.", "success")
        return redirect(url_for("main.emergency"))

    return render_template("emergency.html")


@bp.route("/admin")
def admin():
    if not session.get("user_id"):
        flash("Please log in to continue.", "warning")
        return redirect(url_for("main.login"))
    if session.get("role") != "Administrator":
        flash("You do not have permission to view this page.", "error")
        return redirect(url_for("main.dashboard"))
    users = get_all_users()
    alerts = get_emergency_alerts()
    history = get_weather_history()
    stats = get_stats()
    audit_logs = get_audit_logs(20)
    return render_template("admin.html", users=users, alerts=alerts, history=history, stats=stats, audit_logs=audit_logs)


@bp.route("/admin/delete_user/<int:user_id>", methods=["POST"])
def delete_user_route(user_id: int):
    if session.get("role") != "Administrator":
        flash("You do not have permission to perform that action.", "error")
        return redirect(url_for("main.dashboard"))
    deleted = delete_user(user_id)
    if deleted:
        log_audit_event(session["user_id"], "delete_user", f"Deleted user {user_id}")
        flash("User deleted successfully.", "success")
    else:
        flash("User not found.", "error")
    return redirect(url_for("main.admin"))


@bp.route("/api/location", methods=["GET", "POST"])
def api_location():
    payload = request.get_json(silent=True) if request.is_json else {}
    lat = request.args.get("lat") or payload.get("lat")
    lon = request.args.get("lon") or payload.get("lon")

    if lat is not None and lon is not None:
        try:
            location = reverse_geocode_coordinates(lat, lon)
            return jsonify({
                "city": location.get("city") or "Current location",
                "display_name": location.get("display_name") or "Current location",
                "latitude": float(lat),
                "longitude": float(lon),
            })
        except Exception as exc:
            logger.exception("Location lookup failed for coordinates %s,%s", lat, lon)
            return jsonify({"error": "Unable to resolve your location right now."}), 502

    try:
        location = resolve_location_from_ip()
        return jsonify({
            "city": location.get("city") or "Current location",
            "display_name": location.get("city") or "Current location",
            "latitude": location.get("latitude"),
            "longitude": location.get("longitude"),
        })
    except Exception as exc:
        logger.exception("IP-based location lookup failed")
        return jsonify({"error": "Unable to resolve your location right now."}), 502


@bp.route("/api/weather", methods=["GET", "POST"])
def api_weather():
    payload = request.get_json(silent=True) if request.is_json else {}
    city = (request.args.get("city") or payload.get("city") or "").strip()
    lat = request.args.get("lat") or payload.get("lat")
    lon = request.args.get("lon") or payload.get("lon")

    try:
        weather = fetch_weather_data(city=city, lat=lat, lon=lon)
    except Exception as exc:
        logger.exception("Weather request failed for city=%s lat=%s lon=%s", city, lat, lon)
        return jsonify({"error": "Weather service is unavailable right now. Please try again shortly."}), 502

    user = get_user_by_id(session["user_id"]) if session.get("user_id") else None
    weather["recommendation"] = generate_safety_recommendation(weather, user)
    weather["last_updated"] = datetime.utcnow().isoformat()
    weather["harbors"] = [
        {"name": "Chennai Port", "lat": 13.083, "lon": 80.287},
        {"name": "Kochi Harbor", "lat": 9.931, "lon": 76.267},
        {"name": "Mumbai Dock", "lat": 18.946, "lon": 72.835},
    ]
    weather["danger_zones"] = [
        {"name": "Cyclone Corridor", "lat": 14.5, "lon": 82.2, "radius": 70000},
        {"name": "Storm Belt", "lat": 11.8, "lon": 74.1, "radius": 60000},
    ]
    weather["alerts"] = [
        {"level": "warning", "message": "Cyclone watch remains active along the eastern coast."},
        {"level": "info", "message": "Coastal visibility is improving after morning fog."},
    ]

    if session.get("user_id"):
        log_weather_search(
            session["user_id"],
            weather.get("location", {}).get("name") or weather.get("location", {}).get("display_name") or "Current location",
            weather.get("current", {}).get("temperature", 0),
            weather.get("current", {}).get("weather_description", "Unknown"),
            weather.get("current", {}).get("wind_speed", 0),
            weather.get("sea_status"),
            weather.get("recommendation", {}).get("summary"),
        )

    return jsonify(weather)


@bp.route("/api/history")
def api_history():
    if not session.get("user_id"):
        return jsonify([])
    rows = get_weather_history(session["user_id"])
    return jsonify([
        {
            "location": row["location"],
            "temperature": row["temperature"],
            "weather": row["weather"],
            "wind": row["wind"],
            "alert_level": row["alert_level"],
            "recommendation": row["recommendation"],
        }
        for row in rows
    ])


@bp.route("/api/analytics")
def api_analytics():
    if not session.get("user_id"):
        return jsonify({"error": "Unauthorized"}), 401
    history_rows = get_weather_history(session["user_id"])
    alert_rows = get_emergency_alerts()
    labels = []
    temps = []
    for row in history_rows[:7]:
        labels.append(row["location"])
        temps.append(float(row["temperature"]))
    return jsonify(
        {
            "labels": labels or ["Current"],
            "temps": temps or [0],
            "alerts": len(alert_rows),
            "searches": len(history_rows),
            "trend": "Stable" if temps and sum(temps) / len(temps) > 24 else "Rising",
        }
    )


@bp.route("/api/recommendation")
def api_recommendation():
    if not session.get("user_id"):
        return jsonify({"error": "Unauthorized"}), 401
    weather = fetch_weather_data(city="Chennai")
    user = get_user_by_id(session["user_id"])
    return jsonify(generate_safety_recommendation(weather, user))


@bp.route("/api/alerts")
def api_alerts():
    alerts = get_emergency_alerts()[:5]
    return jsonify([
        {
            "id": row["id"],
            "user_name": row["user_name"],
            "location": row["location"],
            "reason": row["reason"],
            "status": row["status"],
            "created_at": row["created_at"],
        }
        for row in alerts
    ])


@bp.route("/api/reports/weather.csv")
def weather_csv_report():
    if not session.get("user_id"):
        return jsonify({"error": "Unauthorized"}), 401
    rows = get_weather_history(session["user_id"])
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Date", "Location", "Temperature", "Weather", "Wind", "Alert Level", "Recommendation"])
    for row in rows:
        writer.writerow([row["created_at"], row["location"], row["temperature"], row["weather"], row["wind"], row["alert_level"], row["recommendation"]])
    response = Response(output.getvalue(), mimetype="text/csv")
    response.headers["Content-Disposition"] = "attachment; filename=seaguard-weather-history.csv"
    return response


@bp.route("/api/reports/emergency.csv")
def emergency_csv_report():
    if session.get("role") != "Administrator":
        return jsonify({"error": "Unauthorized"}), 401
    rows = get_emergency_alerts()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Date", "User", "Location", "Reason", "Status", "Rescue Center"])
    for row in rows:
        writer.writerow([row["created_at"], row["user_name"], row["location"], row["reason"], row["status"], row["rescue_center"]])
    response = Response(output.getvalue(), mimetype="text/csv")
    response.headers["Content-Disposition"] = "attachment; filename=seaguard-emergency-report.csv"
    return response


@bp.route("/api/reports/weather.pdf")
def weather_pdf_report():
    if not session.get("user_id"):
        return jsonify({"error": "Unauthorized"}), 401
    rows = get_weather_history(session["user_id"])
    pdf_lines = ["SeaGuard Weather Report", "====================", f"Generated: {datetime.utcnow().strftime('%Y-%m-%d %H:%M')}"]
    for row in rows[:10]:
        pdf_lines.append(f"- {row['created_at']} | {row['location']} | {row['temperature']}°C | {row['weather']}")
    payload = "\n".join(pdf_lines)
    response = Response(payload, mimetype="application/pdf")
    response.headers["Content-Disposition"] = "attachment; filename=seaguard-weather-history.pdf"
    return response


@bp.route("/api/reports/emergency.pdf")
def emergency_pdf_report():
    if session.get("role") != "Administrator":
        return jsonify({"error": "Unauthorized"}), 401
    rows = get_emergency_alerts()[:10]
    pdf_lines = ["SeaGuard Emergency Report", "========================", f"Generated: {datetime.utcnow().strftime('%Y-%m-%d %H:%M')}"]
    for row in rows:
        pdf_lines.append(f"- {row['created_at']} | {row['user_name']} | {row['location']} | {row['status']}")
    payload = "\n".join(pdf_lines)
    response = Response(payload, mimetype="application/pdf")
    response.headers["Content-Disposition"] = "attachment; filename=seaguard-emergency-report.pdf"
    return response
