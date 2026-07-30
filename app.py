import os
import uuid
from datetime import datetime

from flask import Flask, request, jsonify, send_from_directory
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

from database import get_db, init_db, DB_PATH
import ai_module as ai

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads")
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "webp"}

os.makedirs(UPLOAD_FOLDER, exist_ok=True)

app = Flask(__name__)
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024 * 1024  # 16 MB


@app.after_request
def add_cors_headers(response):
    """Manual CORS handling (avoids requiring the flask-cors package)."""
    response.headers["Access-Control-Allow-Origin"] = "*"
    response.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, DELETE, OPTIONS"
    response.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization"
    return response


@app.route("/api/<path:_any>", methods=["OPTIONS"])
def cors_preflight(_any):
    return "", 204


def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def row_to_dict(row):
    return dict(row) if row else None


# ---------------------------------------------------------------------------
# AUTH
# ---------------------------------------------------------------------------
@app.route("/api/register", methods=["POST"])
def register():
    data = request.get_json(force=True)
    name = data.get("name", "").strip()
    email = data.get("email", "").strip().lower()
    password = data.get("password", "")

    if not name or not email or not password:
        return jsonify({"error": "name, email and password are required"}), 400

    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT id FROM users WHERE email=?", (email,))
    if cur.fetchone():
        conn.close()
        return jsonify({"error": "Email already registered"}), 409

    pw_hash = generate_password_hash(password)
    cur.execute(
        "INSERT INTO users (name, email, password_hash, role) VALUES (?,?,?,?)",
        (name, email, pw_hash, "citizen"),
    )
    conn.commit()
    user_id = cur.lastrowid
    conn.close()

    return jsonify({"message": "Registered successfully", "user_id": user_id}), 201


@app.route("/api/login", methods=["POST"])
def login():
    data = request.get_json(force=True)
    email = data.get("email", "").strip().lower()
    password = data.get("password", "")

    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT * FROM users WHERE email=?", (email,))
    user = cur.fetchone()
    conn.close()

    if not user or not check_password_hash(user["password_hash"], password):
        return jsonify({"error": "Invalid email or password"}), 401

    user_dict = row_to_dict(user)
    user_dict.pop("password_hash", None)
    return jsonify({"message": "Login successful", "user": user_dict}), 200


# ---------------------------------------------------------------------------
# COMPLAINTS
# ---------------------------------------------------------------------------
@app.route("/api/complaints", methods=["POST"])
def create_complaint():
    """Citizen submits a new complaint (multipart/form-data: image + fields)."""
    user_id = request.form.get("user_id")
    description = request.form.get("description", "")
    lat = request.form.get("lat")
    lng = request.form.get("lng")

    if not user_id:
        return jsonify({"error": "user_id is required"}), 400

    lat = float(lat) if lat not in (None, "", "null") else None
    lng = float(lng) if lng not in (None, "", "null") else None

    image_path = None
    saved_filename = None
    if "image" in request.files:
        file = request.files["image"]
        if file and file.filename and allowed_file(file.filename):
            ext = file.filename.rsplit(".", 1)[1].lower()
            saved_filename = f"{uuid.uuid4().hex}.{ext}"
            image_path = os.path.join(app.config["UPLOAD_FOLDER"], saved_filename)
            file.save(image_path)

    # --- AI classification ---
    category, confidence = ai.classify_image(image_path, description)
    priority = ai.predict_priority(category, description)
    department = ai.get_department(category)

    # --- Duplicate detection ---
    conn = get_db()
    cur = conn.cursor()
    cur.execute(
        "SELECT id, lat, lng, category FROM complaints "
        "WHERE category=? AND status != 'Resolved' AND lat IS NOT NULL AND lng IS NOT NULL",
        (category,),
    )
    existing = [dict(r) for r in cur.fetchall()]
    dup_id = ai.is_duplicate(lat, lng, category, existing) if (lat and lng) else None

    cur.execute(
        """INSERT INTO complaints
           (user_id, description, image_path, category, confidence, priority,
            department, lat, lng, status, duplicate_of)
           VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
        (
            user_id, description, saved_filename, category, confidence, priority,
            department, lat, lng,
            "Merged as Duplicate" if dup_id else "Pending",
            dup_id,
        ),
    )
    conn.commit()
    complaint_id = cur.lastrowid

    # Notification
    msg = (f"Your complaint #{complaint_id} was classified as '{category}' "
           f"({priority} priority) and routed to {department}.")
    if dup_id:
        msg = (f"Your complaint #{complaint_id} matches an existing report (#{dup_id}) "
               f"in this area and has been merged to avoid duplication.")
    cur.execute(
        "INSERT INTO notifications (user_id, complaint_id, message) VALUES (?,?,?)",
        (user_id, complaint_id, msg),
    )
    conn.commit()
    conn.close()

    return jsonify({
        "message": "Complaint submitted",
        "complaint_id": complaint_id,
        "category": category,
        "confidence": confidence,
        "priority": priority,
        "department": department,
        "duplicate_of": dup_id,
    }), 201


@app.route("/api/complaints", methods=["GET"])
def list_complaints():
    """Supports filters: user_id, department, status."""
    user_id = request.args.get("user_id")
    department = request.args.get("department")
    status = request.args.get("status")

    query = """SELECT c.*, u.name as citizen_name, o.name as officer_name
               FROM complaints c
               LEFT JOIN users u ON c.user_id = u.id
               LEFT JOIN users o ON c.officer_id = o.id
               WHERE 1=1"""
    params = []
    if user_id:
        query += " AND c.user_id = ?"
        params.append(user_id)
    if department:
        query += " AND c.department = ?"
        params.append(department)
    if status:
        query += " AND c.status = ?"
        params.append(status)
    query += " ORDER BY c.created_at DESC"

    conn = get_db()
    cur = conn.cursor()
    cur.execute(query, params)
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return jsonify(rows), 200


@app.route("/api/complaints/<int:complaint_id>", methods=["GET"])
def get_complaint(complaint_id):
    conn = get_db()
    cur = conn.cursor()
    cur.execute(
        """SELECT c.*, u.name as citizen_name, o.name as officer_name
           FROM complaints c
           LEFT JOIN users u ON c.user_id = u.id
           LEFT JOIN users o ON c.officer_id = o.id
           WHERE c.id=?""",
        (complaint_id,),
    )
    row = cur.fetchone()
    conn.close()
    if not row:
        return jsonify({"error": "Not found"}), 404
    return jsonify(dict(row)), 200


@app.route("/api/complaints/<int:complaint_id>/status", methods=["PUT"])
def update_status(complaint_id):
    """Officer updates complaint status."""
    data = request.get_json(force=True)
    status = data.get("status")
    officer_id = data.get("officer_id")

    if status not in ("Pending", "In Progress", "Resolved"):
        return jsonify({"error": "Invalid status"}), 400

    conn = get_db()
    cur = conn.cursor()
    cur.execute(
        "UPDATE complaints SET status=?, officer_id=?, updated_at=? WHERE id=?",
        (status, officer_id, datetime.utcnow().isoformat(), complaint_id),
    )
    conn.commit()

    cur.execute("SELECT user_id FROM complaints WHERE id=?", (complaint_id,))
    row = cur.fetchone()
    if row:
        cur.execute(
            "INSERT INTO notifications (user_id, complaint_id, message) VALUES (?,?,?)",
            (row["user_id"], complaint_id, f"Complaint #{complaint_id} status updated to '{status}'."),
        )
        conn.commit()
    conn.close()
    return jsonify({"message": "Status updated"}), 200


@app.route("/api/uploads/<path:filename>")
def serve_upload(filename):
    return send_from_directory(app.config["UPLOAD_FOLDER"], filename)


# ---------------------------------------------------------------------------
# NOTIFICATIONS
# ---------------------------------------------------------------------------
@app.route("/api/notifications/<int:user_id>", methods=["GET"])
def get_notifications(user_id):
    conn = get_db()
    cur = conn.cursor()
    cur.execute(
        "SELECT * FROM notifications WHERE user_id=? ORDER BY created_at DESC LIMIT 50",
        (user_id,),
    )
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return jsonify(rows), 200


# ---------------------------------------------------------------------------
# FEEDBACK
# ---------------------------------------------------------------------------
@app.route("/api/feedback", methods=["POST"])
def submit_feedback():
    data = request.get_json(force=True)
    conn = get_db()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO feedback (complaint_id, user_id, rating, comment) VALUES (?,?,?,?)",
        (data.get("complaint_id"), data.get("user_id"), data.get("rating"), data.get("comment")),
    )
    conn.commit()
    conn.close()
    return jsonify({"message": "Feedback submitted"}), 201


# ---------------------------------------------------------------------------
# CHATBOT
# ---------------------------------------------------------------------------
@app.route("/api/chatbot", methods=["POST"])
def chatbot():
    data = request.get_json(force=True)
    reply = ai.chatbot_reply(data.get("message", ""))
    return jsonify({"reply": reply}), 200


# ---------------------------------------------------------------------------
# DEPARTMENTS / OFFICERS
# ---------------------------------------------------------------------------
@app.route("/api/departments", methods=["GET"])
def list_departments():
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT * FROM departments ORDER BY name")
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return jsonify(rows), 200


@app.route("/api/officers", methods=["GET"])
def list_officers():
    department = request.args.get("department")
    conn = get_db()
    cur = conn.cursor()
    if department:
        cur.execute("SELECT id, name, email, department FROM users WHERE role='officer' AND department=?",
                     (department,))
    else:
        cur.execute("SELECT id, name, email, department FROM users WHERE role='officer'")
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return jsonify(rows), 200


# ---------------------------------------------------------------------------
# ADMIN DASHBOARD / ANALYTICS
# ---------------------------------------------------------------------------
@app.route("/api/admin/stats", methods=["GET"])
def admin_stats():
    conn = get_db()
    cur = conn.cursor()

    cur.execute("SELECT COUNT(*) as c FROM complaints")
    total = cur.fetchone()["c"]

    cur.execute("SELECT status, COUNT(*) as c FROM complaints GROUP BY status")
    by_status = {r["status"]: r["c"] for r in cur.fetchall()}

    cur.execute("SELECT department, COUNT(*) as c FROM complaints GROUP BY department")
    by_department = {r["department"]: r["c"] for r in cur.fetchall()}

    cur.execute("SELECT category, COUNT(*) as c FROM complaints GROUP BY category")
    by_category = {r["category"]: r["c"] for r in cur.fetchall()}

    cur.execute("SELECT priority, COUNT(*) as c FROM complaints GROUP BY priority")
    by_priority = {r["priority"]: r["c"] for r in cur.fetchall()}

    cur.execute("""SELECT DATE(created_at) as day, COUNT(*) as c
                   FROM complaints GROUP BY DATE(created_at) ORDER BY day DESC LIMIT 30""")
    trend = [dict(r) for r in cur.fetchall()]

    cur.execute("""SELECT AVG( (julianday(updated_at) - julianday(created_at)) * 24 ) as avg_hours
                   FROM complaints WHERE status='Resolved'""")
    avg_row = cur.fetchone()
    avg_resolution_hours = round(avg_row["avg_hours"], 1) if avg_row["avg_hours"] else None

    conn.close()
    return jsonify({
        "total_complaints": total,
        "by_status": by_status,
        "by_department": by_department,
        "by_category": by_category,
        "by_priority": by_priority,
        "daily_trend": trend,
        "avg_resolution_hours": avg_resolution_hours,
    }), 200


@app.route("/api/health", methods=["GET"])
def health():
    return jsonify({"status": "ok"}), 200


if __name__ == "__main__":
    if not os.path.exists(DB_PATH):
        init_db()
    app.run(debug=True, host="0.0.0.0", port=5000)
