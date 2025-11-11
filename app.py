from flask import Flask, render_template, request, redirect, url_for, session, flash, g, jsonify
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3, os, datetime

BASE_DIR = os.path.dirname(__file__)
DB_PATH = os.path.join(BASE_DIR, "data", "safa_pg_premium.db")

app = Flask(__name__)
app.secret_key = "replace_this_with_a_secure_random_key_premium_final"


# -------------------- Database Connection --------------------
def get_db():
    conn = sqlite3.connect(DB_PATH, detect_types=sqlite3.PARSE_DECLTYPES | sqlite3.PARSE_COLNAMES)
    conn.row_factory = sqlite3.Row
    return conn


# -------------------- Before Request --------------------
@app.before_request
def load_user():
    g.user = None
    if "user_id" in session:
        conn = get_db()
        g.user = conn.execute("SELECT * FROM users WHERE id=?", (session["user_id"],)).fetchone()
        conn.close()


# -------------------- Auth Decorators --------------------
def login_required(fn):
    from functools import wraps
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not g.user:
            return redirect(url_for("login", next=request.path))
        return fn(*args, **kwargs)
    return wrapper


def admin_required(fn):
    from functools import wraps
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not g.user or g.user["is_admin"] != 1:
            flash("Admin access required", "danger")
            return redirect(url_for("index"))
        return fn(*args, **kwargs)
    return wrapper


# -------------------- Template Filter --------------------
@app.template_filter('days_left')
def days_left_filter(due_date):
    try:
        if not due_date:
            return "No due date"
        due = datetime.datetime.fromisoformat(due_date)
        delta = (due - datetime.datetime.utcnow()).days
        return f"{delta} days left" if delta >= 0 else f"Overdue by {-delta} days"
    except Exception:
        return due_date


# -------------------- Public Routes --------------------
@app.route("/")
def index():
    conn = get_db()
    vacancies = conn.execute("SELECT * FROM vacancies ORDER BY id DESC LIMIT 4").fetchall()
    menu = conn.execute("SELECT * FROM menu ORDER BY date DESC LIMIT 1").fetchall()
    conn.close()
    return render_template("index.html", vacancies=vacancies, menu=menu)


# -------------------- Register --------------------
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name")
        mobile = request.form.get("mobile")
        email = request.form.get("email")
        room_no = request.form.get("room_no") or ""
        password = request.form.get("password")

        if not (name and mobile and email and password):
            flash("Please fill required fields", "warning")
            return redirect(url_for("register"))

        pw_hash = generate_password_hash(password)
        conn = get_db()
        try:
            conn.execute("INSERT INTO users (name, mobile, email, room_no, password_hash, is_admin) VALUES (?,?,?,?,?,0)",
                         (name, mobile, email, room_no, pw_hash))
            conn.commit()
            flash("Registered successfully. Please login.", "success")
        except Exception as e:
            flash("Error: " + str(e), "danger")
        finally:
            conn.close()
        return redirect(url_for("login"))
    return render_template("register.html")


# -------------------- Login / Logout --------------------
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email")
        password = request.form.get("password")

        conn = get_db()
        user = conn.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        conn.close()

        if user and check_password_hash(user["password_hash"], password):
            session["user_id"] = user["id"]
            flash("Logged in successfully", "success")
            next_page = request.args.get("next") or (url_for("student_dashboard") if user["is_admin"] == 0 else url_for("admin_dashboard"))
            return redirect(next_page)

        flash("Invalid email or password", "danger")

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("Logged out", "info")
    return redirect(url_for("index"))


# -------------------- Student Routes --------------------
@app.route("/student")
@login_required
def student_dashboard():
    conn = get_db()
    payments = conn.execute("SELECT * FROM payments WHERE user_id=? ORDER BY id DESC", (g.user["id"],)).fetchall()
    vacancies = conn.execute("SELECT * FROM vacancies ORDER BY id DESC").fetchall()
    menu = conn.execute("SELECT * FROM menu ORDER BY date DESC, id DESC").fetchall()
    queries = conn.execute("SELECT * FROM queries WHERE user_id=? ORDER BY id DESC", (g.user["id"],)).fetchall()
    conn.close()

    return render_template("student_dashboard.html", payments=payments, vacancies=vacancies, queries=queries, menu=menu)


@app.route("/student/profile", methods=["GET", "POST"])
@login_required
def student_profile():
    if request.method == "POST":
        name = request.form.get("name")
        mobile = request.form.get("mobile")
        room_no = request.form.get("room_no")
        conn = get_db()
        conn.execute("UPDATE users SET name=?, mobile=?, room_no=? WHERE id=?", (name, mobile, room_no, g.user["id"]))
        conn.commit()
        conn.close()
        flash("Profile updated successfully", "success")
        return redirect(url_for("student_dashboard"))
    return render_template("edit_profile.html")


@app.route("/payment/submit", methods=["POST"])
@login_required
def payment_submit():
    amount = request.form.get("amount")
    txn_id = request.form.get("txn_id")
    payment_date = request.form.get("payment_date") or datetime.datetime.utcnow().isoformat()
    note = request.form.get("note") or ""

    try:
        pd = datetime.datetime.fromisoformat(payment_date)
    except Exception:
        pd = datetime.datetime.utcnow()

    next_due = (pd + datetime.timedelta(days=30)).isoformat()
    conn = get_db()
    conn.execute("""
        INSERT INTO payments (user_id, amount, txn_id, status, payment_date, next_due_date, created_at, note)
        VALUES (?,?,?,?,?,?,?,?)
    """, (g.user["id"], amount, txn_id, "Pending", pd.isoformat(), next_due, datetime.datetime.utcnow().isoformat(), note))
    conn.commit()
    conn.close()
    flash("Payment submitted and is pending approval", "success")
    return redirect(url_for("student_dashboard"))


@app.route("/query/submit", methods=["POST"])
@login_required
def query_submit():
    title = request.form.get("title")
    message = request.form.get("message")
    conn = get_db()
    conn.execute("INSERT INTO queries (user_id, title, message, created_at) VALUES (?,?,?,?)",
                 (g.user["id"], title, message, datetime.datetime.utcnow().isoformat()))
    conn.commit()
    conn.close()
    flash("Query submitted successfully", "success")
    return redirect(url_for("student_dashboard"))


# -------------------- Admin Dashboard --------------------
@app.route("/admin")
@admin_required
def admin_dashboard():
    conn = get_db()
    total_students = conn.execute("SELECT COUNT(*) AS c FROM users WHERE is_admin=0").fetchone()["c"]
    pending_payments = conn.execute("SELECT COUNT(*) AS c FROM payments WHERE status='Pending'").fetchone()["c"]
    available_rooms = conn.execute("SELECT SUM(count) AS s FROM vacancies").fetchone()["s"] or 0

    students = conn.execute("SELECT * FROM users WHERE is_admin=0 ORDER BY id DESC").fetchall()
    payments = conn.execute("""
        SELECT p.*, u.name, u.email 
        FROM payments p 
        JOIN users u ON p.user_id = u.id 
        ORDER BY p.created_at DESC
    """).fetchall()
    queries = conn.execute("""
        SELECT q.*, u.name, u.email 
        FROM queries q 
        JOIN users u ON q.user_id = u.id 
        ORDER BY q.created_at DESC
    """).fetchall()
    vacancies = conn.execute("SELECT * FROM vacancies ORDER BY id DESC").fetchall()
    menu = conn.execute("SELECT * FROM menu ORDER BY date DESC").fetchall()
    conn.close()

    return render_template("admin_dashboard.html", students=students, payments=payments, queries=queries,
                           vacancies=vacancies, menu=menu, total_students=total_students,
                           pending_payments=pending_payments, available_rooms=available_rooms)


# -------------------- Admin Management Routes --------------------
@app.route("/admin/payment/<int:pid>/update", methods=["POST"])
@admin_required
def admin_update_payment(pid):
    status = request.form.get("status")
    conn = get_db()
    conn.execute("UPDATE payments SET status=? WHERE id=?", (status, pid))
    conn.commit()
    conn.close()
    flash("Payment status updated successfully", "success")
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/query/<int:qid>/reply", methods=["POST"])
@admin_required
def admin_reply(qid):
    reply = request.form.get("reply")
    conn = get_db()
    conn.execute("UPDATE queries SET admin_reply=?, replied_at=? WHERE id=?",
                 (reply, datetime.datetime.utcnow().isoformat(), qid))
    conn.commit()
    conn.close()
    flash("Query replied successfully", "success")
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/student/<int:uid>/delete", methods=["POST"])
@admin_required
def admin_delete_student(uid):
    conn = get_db()
    conn.execute("DELETE FROM payments WHERE user_id=?", (uid,))
    conn.execute("DELETE FROM queries WHERE user_id=?", (uid,))
    conn.execute("DELETE FROM users WHERE id=?", (uid,))
    conn.commit()
    conn.close()
    flash("Student deleted successfully", "info")
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/vacancy/add", methods=["POST"])
@admin_required
def admin_add_vacancy():
    title = request.form.get("title")
    count = int(request.form.get("count") or 0)
    conn = get_db()
    conn.execute("INSERT INTO vacancies (title, count, created_at) VALUES (?,?,?)",
                 (title, count, datetime.datetime.utcnow().isoformat()))
    conn.commit()
    conn.close()
    flash("Vacancy added successfully", "success")
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/vacancy/<int:vid>/update", methods=["POST"])
@admin_required
def admin_update_vacancy(vid):
    title = request.form.get("title")
    count = request.form.get("count")
    conn = get_db()
    conn.execute("UPDATE vacancies SET title=?, count=? WHERE id=?", (title, count, vid))
    conn.commit()
    conn.close()
    flash("Vacancy updated successfully", "success")
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/vacancy/<int:vid>/delete", methods=["POST"])
@admin_required
def admin_delete_vacancy(vid):
    conn = get_db()
    conn.execute("DELETE FROM vacancies WHERE id=?", (vid,))
    conn.commit()
    conn.close()
    flash("Vacancy deleted successfully", "info")
    return redirect(url_for("admin_dashboard"))


# -------------------- Menu Management --------------------
@app.route("/admin/menu/add", methods=["POST"])
@admin_required
def admin_add_menu():
    content = request.form.get("menu_text")
    date = datetime.date.today().isoformat()
    conn = get_db()
    conn.execute("INSERT INTO menu (date, content) VALUES (?,?)", (date, content))
    conn.commit()
    conn.close()
    flash("Menu added successfully", "success")
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/menu/<int:mid>/update", methods=["POST"])
@admin_required
def admin_update_menu(mid):
    content = request.form.get("menu_text")
    date = datetime.date.today().isoformat()
    conn = get_db()
    conn.execute("UPDATE menu SET content=?, date=? WHERE id=?", (content, date, mid))
    conn.commit()
    conn.close()
    flash("Menu updated successfully", "success")
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/menu/<int:mid>/delete", methods=["POST"])
@admin_required
def admin_delete_menu(mid):
    conn = get_db()
    conn.execute("DELETE FROM menu WHERE id=?", (mid,))
    conn.commit()
    conn.close()
    flash("Menu deleted successfully", "info")
    return redirect(url_for("admin_dashboard"))


# -------------------- API for Dashboard Summary --------------------
@app.route("/api/summary")
def api_summary():
    conn = get_db()
    total_students = conn.execute("SELECT COUNT(*) as c FROM users WHERE is_admin=0").fetchone()["c"]
    pending = conn.execute("SELECT COUNT(*) as c FROM payments WHERE status='Pending'").fetchone()["c"]
    vacant = conn.execute("SELECT SUM(count) as s FROM vacancies").fetchone()["s"] or 0
    conn.close()
    return jsonify({"total_students": total_students, "pending_payments": pending, "vacant_rooms": vacant})


# -------------------- Main --------------------
if __name__ == "__main__":
    app.run(debug=True)
