
import os
import re
import time
import secrets
from functools import wraps
from datetime import timedelta, datetime

from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    session,
    flash,
    g,
    abort
)

from werkzeug.security import (
    generate_password_hash,
    check_password_hash
)

import database as db


# ==========================================
# KONFIGURASI
# ==========================================

USERNAME_RE = re.compile(r"^[A-Za-z0-9_]{3,30}$")

MAX_FAILED = 5
LOCK_SECONDS = 300

failed_attempts = {}

DUMMY_HASH = generate_password_hash("dummy-password")


def create_app():

    app = Flask(__name__)

    # ==========================================
    # SECURITY CONFIGURATION
    # ==========================================

    secret = os.environ.get("SECRET_KEY", "")

    if len(secret) < 32:
        raise RuntimeError(
            "SECRET_KEY wajib diisi dan minimal 32 karakter."
        )

    app.config.update(
        SECRET_KEY=secret,
        SESSION_COOKIE_NAME="tokokue_session",
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=(
            os.environ.get("COOKIE_SECURE", "0") == "1"
        ),
        PERMANENT_SESSION_LIFETIME=timedelta(minutes=30),
        MAX_CONTENT_LENGTH=2 * 1024 * 1024
    )

    db.init_db()

    app.teardown_appcontext(db.close_db)

    # ==========================================
    # DATABASE HELPER
    # ==========================================

    def get_connection():
        return db.get_db()

    def query(sql, args=(), one=False):

        conn = get_connection()

        rows = conn.execute(
            sql,
            args
        ).fetchall()

        if one:
            return rows[0] if rows else None

        return rows

    def execute(sql, args=()):

        conn = get_connection()

        cursor = conn.execute(
            sql,
            args
        )

        conn.commit()

        return cursor.lastrowid

    # ==========================================
    # AUDIT LOG
    # ==========================================

    def audit(action, detail=""):

        current_user = getattr(g, "user", None)

        username = (
            current_user["username"]
            if current_user else "anonymous"
        )

        ip = request.remote_addr or ""

        execute(
            """
            INSERT INTO audit_log
            (username, event, detail, ip)
            VALUES (?, ?, ?, ?)
            """,
            (
                username,
                action,
                detail[:250],
                ip
            )
        )

    # ==========================================
    # CSRF PROTECTION
    # ==========================================

    def csrf_token():

        if "_csrf" not in session:
            session["_csrf"] = secrets.token_urlsafe(32)

        return session["_csrf"]

    app.jinja_env.globals["csrf_token"] = csrf_token

    # ==========================================
    # TEMPLATE FILTER
    # ==========================================

    app.jinja_env.filters["rp"] = (
        lambda n: "Rp{:,.0f}".format(
            int(n)
        ).replace(",", ".")
    )

    app.jinja_env.filters["datetime"] = (
        lambda value: datetime.fromtimestamp(
            value
        ).strftime("%d-%m-%Y %H:%M")
        if value else "-"
    )

    # ==========================================
    # LOAD USER
    # ==========================================

    @app.before_request
    def load_user():

        g.user = None

        if session.get("uid"):

            g.user = query(
                """
                SELECT id, username, role
                FROM users
                WHERE id = ?
                """,
                (session["uid"],),
                one=True
            )

            if g.user is None:
                session.clear()

        # Semua request POST wajib memiliki CSRF token.
        # Mendukung _csrf dan csrf_token agar cocok
        # dengan template yang sudah ada.

        if request.method == "POST":

            sent = (
                request.form.get("_csrf", "")
                or request.form.get("csrf_token", "")
            )

            saved = session.get("_csrf", "")

            if (
                not sent
                or not saved
                or not secrets.compare_digest(sent, saved)
            ):
                abort(
                    400,
                    description="CSRF token tidak valid."
                )

    # ==========================================
    # SECURITY HEADERS
    # ==========================================

    @app.after_request
    def security_headers(response):

        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Cache-Control"] = "no-store"

        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data:; "
            "form-action 'self'; "
            "base-uri 'self'; "
            "object-src 'none'; "
            "frame-ancestors 'none'"
        )

        return response

    # ==========================================
    # AUTHENTICATION
    # ==========================================

    def login_required(function):

        @wraps(function)
        def wrapper(*args, **kwargs):

            if g.user is None:

                flash(
                    "Silakan login terlebih dahulu.",
                    "warning"
                )

                return redirect(
                    url_for("login")
                )

            return function(*args, **kwargs)

        return wrapper

    # ==========================================
    # ROLE BASED ACCESS CONTROL
    # ==========================================

    def role_required(*roles):

        def decorator(function):

            @wraps(function)
            @login_required
            def wrapper(*args, **kwargs):

                if g.user["role"] not in roles:

                    audit(
                        "ACCESS_DENIED",
                        request.method + " " + request.path
                    )

                    abort(403)

                return function(*args, **kwargs)

            return wrapper

        return decorator

    # ==========================================
    # HOME
    # ==========================================

    @app.route("/")
    def index():

        if g.user:
            return redirect(url_for("dashboard"))

        return redirect(url_for("login"))

    # ==========================================
    # REGISTER
    # ==========================================

    @app.route("/register", methods=["GET", "POST"])
    def register():

        if g.user:
            return redirect(url_for("dashboard"))

        if request.method == "POST":

            username = request.form.get(
                "username",
                ""
            ).strip()

            password = request.form.get("password", "")
            password2 = request.form.get("password2", "")

            if not USERNAME_RE.fullmatch(username):

                flash(
                    "Username harus 3-30 karakter, huruf, angka, atau underscore.",
                    "error"
                )

            elif not 8 <= len(password) <= 128:

                flash(
                    "Password harus minimal 8 karakter.",
                    "error"
                )

            elif password != password2:

                flash(
                    "Konfirmasi password tidak sama.",
                    "error"
                )

            elif query(
                "SELECT id FROM users WHERE username = ?",
                (username,),
                one=True
            ):

                flash(
                    "Username sudah digunakan.",
                    "error"
                )

            else:

                # Registrasi publik selalu mendapatkan role USER.

                user_id = execute(
                    """
                    INSERT INTO users
                    (username, password_hash, role, created_at)
                    VALUES (?, ?, 'user', ?)
                    """,
                    (
                        username,
                        generate_password_hash(password),
                        int(time.time())
                    )
                )

                audit(
                    "REGISTER",
                    "Akun user dibuat ID=" + str(user_id)
                )

                flash(
                    "Registrasi berhasil. Silakan login.",
                    "success"
                )

                return redirect(url_for("login"))

        return render_template("register.html")

    # ==========================================
    # LOGIN
    # ==========================================

    @app.route("/login", methods=["GET", "POST"])
    def login():

        if g.user:
            return redirect(url_for("dashboard"))

        if request.method == "POST":

            username = request.form.get(
                "username",
                ""
            ).strip()

            password = request.form.get("password", "")

            attempt_key = (
                f"{request.remote_addr}:{username}"
            )

            count, first = failed_attempts.get(
                attempt_key,
                (0, 0)
            )

            if (
                count >= MAX_FAILED
                and time.time() - first < LOCK_SECONDS
            ):

                flash(
                    "Terlalu banyak percobaan login. Coba beberapa menit lagi.",
                    "error"
                )

                return render_template(
                    "login.html"
                ), 429

            user = query(
                """
                SELECT *
                FROM users
                WHERE username = ?
                """,
                (username,),
                one=True
            )

            password_hash = (
                user["password_hash"]
                if user else DUMMY_HASH
            )

            valid = check_password_hash(
                password_hash,
                password
            )

            if user and valid:

                failed_attempts.pop(
                    attempt_key,
                    None
                )

                session.clear()
                session.permanent = True

                session["uid"] = user["id"]
                session["_csrf"] = secrets.token_urlsafe(32)

                g.user = query(
                    """
                    SELECT id, username, role
                    FROM users
                    WHERE id = ?
                    """,
                    (user["id"],),
                    one=True
                )

                audit(
                    "LOGIN_SUCCESS",
                    "role=" + user["role"]
                )

                return redirect(
                    url_for("dashboard")
                )

            if (
                count == 0
                or time.time() - first >= LOCK_SECONDS
            ):

                failed_attempts[attempt_key] = (
                    1,
                    time.time()
                )

            else:

                failed_attempts[attempt_key] = (
                    count + 1,
                    first
                )

            audit(
                "LOGIN_FAILED",
                "Login gagal"
            )

            flash(
                "Username atau password salah.",
                "error"
            )

            return render_template(
                "login.html"
            ), 401

        return render_template("login.html")

    # ==========================================
    # LOGOUT
    # ==========================================

    @app.route("/logout", methods=["POST"])
    @role_required("admin", "user")
    def logout():

        audit(
            "LOGOUT",
            "Pengguna keluar"
        )

        session.clear()

        flash(
            "Anda berhasil logout.",
            "success"
        )

        return redirect(url_for("login"))

    # ==========================================
    # DASHBOARD
    # ==========================================

    @app.route("/dashboard")
    @role_required("admin", "user")
    def dashboard():

        if g.user["role"] == "admin":

            total_products = query(
                """
                SELECT COUNT(*) AS total
                FROM cakes
                """,
                one=True
            )["total"]

            total_users = query(
                """
                SELECT COUNT(*) AS total
                FROM users
                WHERE role = 'user'
                """,
                one=True
            )["total"]

            total_orders = query(
                """
                SELECT COUNT(*) AS total
                FROM orders
                """,
                one=True
            )["total"]

            return render_template(
                "dashboard_admin.html",
                total_products=total_products,
                total_users=total_users,
                total_orders=total_orders
            )

        return redirect(url_for("products"))

    # ==========================================
    # KATALOG PRODUK
    # ==========================================

    @app.route("/products")
    @role_required("admin", "user")
    def products():

        cakes = query(
            """
            SELECT *
            FROM cakes
            WHERE available = 1
            ORDER BY name
            """
        )

        return render_template(
            "products.html",
            cakes=cakes
        )

    # ==========================================
    # USER: BUAT PESANAN
    # ==========================================

    @app.route("/orders/new", methods=["GET", "POST"])
    @role_required("user")
    def order_new():

        cakes = query(
            """
            SELECT *
            FROM cakes
            WHERE available = 1
            ORDER BY name
            """
        )

        if request.method == "POST":

            cake_id = request.form.get(
                "cake_id",
                type=int
            )

            quantity = request.form.get(
                "quantity",
                type=int
            )

            note = request.form.get(
                "note",
                ""
            ).strip()[:500]

            cake = None

            if cake_id:

                cake = query(
                    """
                    SELECT *
                    FROM cakes
                    WHERE id = ? AND available = 1
                    """,
                    (cake_id,),
                    one=True
                )

            if (
                not cake
                or not quantity
                or quantity < 1
                or quantity > 50
            ):

                flash(
                    "Produk tidak tersedia atau jumlah pesanan tidak valid.",
                    "error"
                )

                return render_template(
                    "order_new.html",
                    cakes=cakes
                )

            # Total harga dihitung dari database,
            # bukan dari input browser.

            total = int(cake["price"]) * quantity

            conn = get_connection()

            try:

                cursor = conn.execute(
                    """
                    INSERT INTO orders
                    (user_id, status, total, note, created_at)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        g.user["id"],
                        "Menunggu",
                        total,
                        note,
                        int(time.time())
                    )
                )

                order_id = cursor.lastrowid

                conn.execute(
                    """
                    INSERT INTO order_items
                    (order_id, cake_id, cake_name, price, quantity, subtotal)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        order_id,
                        cake["id"],
                        cake["name"],
                        cake["price"],
                        quantity,
                        total
                    )
                )

                conn.execute(
                    """
                    INSERT INTO status_history
                    (order_id, status, changed_by, created_at)
                    VALUES (?, ?, ?, ?)
                    """,
                    (
                        order_id,
                        "Menunggu",
                        g.user["id"],
                        int(time.time())
                    )
                )

                conn.commit()

            except Exception:
                conn.rollback()
                raise

            audit(
                "ORDER_CREATE",
                "Pesanan #" + str(order_id)
            )

            flash(
                "Pesanan berhasil dibuat.",
                "success"
            )

            return redirect(
                url_for("my_orders")
            )

        return render_template(
            "order_new.html",
            cakes=cakes
        )

    # ==========================================
    # USER: RIWAYAT PESANAN
    # ==========================================

    @app.route("/my-orders")
    @role_required("user")
    def my_orders():

        orders = query(
            """
            SELECT *
            FROM orders
            WHERE user_id = ?
            ORDER BY id DESC
            """,
            (g.user["id"],)
        )

        return render_template(
            "my_orders.html",
            orders=orders
        )

    # ==========================================
    # USER: DETAIL PESANAN
    # ==========================================

    @app.route("/my-orders/<int:order_id>")
    @role_required("user")
    def my_order_detail(order_id):

        # User hanya dapat melihat pesanan miliknya.

        order = query(
            """
            SELECT *
            FROM orders
            WHERE id = ? AND user_id = ?
            """,
            (
                order_id,
                g.user["id"]
            ),
            one=True
        )

        if order is None:
            abort(404)

        items = query(
            """
            SELECT *
            FROM order_items
            WHERE order_id = ?
            """,
            (order_id,)
        )

        history = query(
            """
            SELECT sh.*, u.username
            FROM status_history sh
            LEFT JOIN users u ON u.id = sh.changed_by
            WHERE sh.order_id = ?
            ORDER BY sh.id
            """,
            (order_id,)
        )

        return render_template(
            "order_detail.html",
            order=order,
            items=items,
            history=history
        )

    # ==========================================
    # VALIDASI PRODUK
    # ==========================================

    def validate_cake(form):

        name = form.get(
            "name",
            ""
        ).strip()

        description = form.get(
            "description",
            ""
        ).strip()

        price = form.get(
            "price",
            type=int
        )

        available = (
            1 if form.get("available") == "1" else 0
        )

        if (
            not name
            or len(name) > 100
            or len(description) > 1000
            or price is None
            or price < 1000
            or price > 10000000
        ):

            return None

        return (
            name,
            description,
            price,
            available
        )

    # ==========================================
    # ADMIN: KELOLA PRODUK
    # ==========================================

    @app.route("/admin/cakes")
    @role_required("admin")
    def admin_cakes():

        cakes = query(
            """
            SELECT *
            FROM cakes
            ORDER BY id DESC
            """
        )

        return render_template(
            "admin_cakes.html",
            cakes=cakes
        )

    # ==========================================
    # ADMIN: TAMBAH PRODUK
    # ==========================================

    @app.route(
        "/admin/cakes/new",
        methods=["GET", "POST"]
    )
    @role_required("admin")
    def cake_new():

        if request.method == "POST":

            data = validate_cake(request.form)

            if not data:

                flash(
                    "Periksa nama, deskripsi, dan harga produk.",
                    "error"
                )

            else:

                cake_id = execute(
                    """
                    INSERT INTO cakes
                    (name, description, price, available)
                    VALUES (?, ?, ?, ?)
                    """,
                    data
                )

                audit(
                    "CAKE_CREATE",
                    "Produk ID=" + str(cake_id)
                )

                flash(
                    "Produk berhasil ditambahkan.",
                    "success"
                )

                return redirect(
                    url_for("admin_cakes")
                )

        return render_template(
            "cake_form.html",
            cake=None
        )

    # ==========================================
    # ADMIN: EDIT PRODUK
    # ==========================================

    @app.route(
        "/admin/cakes/<int:cake_id>/edit",
        methods=["GET", "POST"]
    )
    @role_required("admin")
    def cake_edit(cake_id):

        cake = query(
            """
            SELECT *
            FROM cakes
            WHERE id = ?
            """,
            (cake_id,),
            one=True
        )

        if cake is None:
            abort(404)

        if request.method == "POST":

            data = validate_cake(request.form)

            if not data:

                flash(
                    "Periksa nama, deskripsi, dan harga produk.",
                    "error"
                )

            else:

                execute(
                    """
                    UPDATE cakes
                    SET name = ?,
                        description = ?,
                        price = ?,
                        available = ?
                    WHERE id = ?
                    """,
                    (*data, cake_id)
                )

                audit(
                    "CAKE_UPDATE",
                    "Produk ID=" + str(cake_id)
                )

                flash(
                    "Produk berhasil diperbarui.",
                    "success"
                )

                return redirect(
                    url_for("admin_cakes")
                )

        return render_template(
            "cake_form.html",
            cake=cake
        )

    # ==========================================
    # ADMIN: HAPUS PRODUK
    # ==========================================

    @app.route(
        "/admin/cakes/<int:cake_id>/delete",
        methods=["POST"]
    )
    @role_required("admin")
    def cake_delete(cake_id):

        cake = query(
            """
            SELECT id, name
            FROM cakes
            WHERE id = ?
            """,
            (cake_id,),
            one=True
        )

        if cake is None:
            abort(404)

        has_order = query(
            """
            SELECT id
            FROM order_items
            WHERE cake_id = ?
            LIMIT 1
            """,
            (cake_id,),
            one=True
        )

        if has_order:

            # Produk yang pernah dipesan dinonaktifkan
            # agar riwayat transaksi tetap aman.

            execute(
                """
                UPDATE cakes
                SET available = 0
                WHERE id = ?
                """,
                (cake_id,)
            )

        else:

            execute(
                """
                DELETE FROM cakes
                WHERE id = ?
                """,
                (cake_id,)
            )

        audit(
            "CAKE_DELETE",
            "Produk " + cake["name"]
        )

        flash(
            "Produk berhasil dihapus atau dinonaktifkan.",
            "success"
        )

        return redirect(
            url_for("admin_cakes")
        )

    # ==========================================
    # ADMIN: DAFTAR PESANAN
    # ==========================================

    @app.route("/admin/orders")
    @role_required("admin")
    def admin_orders():

        orders = query(
            """
            SELECT orders.*, users.username
            FROM orders
            JOIN users ON users.id = orders.user_id
            ORDER BY orders.id DESC
            """
        )

        return render_template(
            "admin_orders.html",
            orders=orders
        )

    # ==========================================
    # ADMIN: DETAIL DAN UPDATE PESANAN
    # ==========================================

    @app.route(
        "/admin/orders/<int:order_id>",
        methods=["GET", "POST"]
    )
    @role_required("admin")
    def admin_order_detail(order_id):

        order = query(
            """
            SELECT orders.*, users.username
            FROM orders
            JOIN users ON users.id = orders.user_id
            WHERE orders.id = ?
            """,
            (order_id,),
            one=True
        )

        if order is None:
            abort(404)

        if request.method == "POST":

            status = request.form.get("status")

            allowed_status = (
                "Menunggu",
                "Diproses",
                "Selesai",
                "Dibatalkan"
            )

            if status not in allowed_status:

                flash(
                    "Status pesanan tidak valid.",
                    "error"
                )

            else:

                conn = get_connection()

                try:

                    conn.execute(
                        """
                        UPDATE orders
                        SET status = ?
                        WHERE id = ?
                        """,
                        (status, order_id)
                    )

                    conn.execute(
                        """
                        INSERT INTO status_history
                        (order_id, status, changed_by, created_at)
                        VALUES (?, ?, ?, ?)
                        """,
                        (
                            order_id,
                            status,
                            g.user["id"],
                            int(time.time())
                        )
                    )

                    conn.commit()

                except Exception:
                    conn.rollback()
                    raise

                audit(
                    "ORDER_STATUS_UPDATE",
                    "Pesanan #" + str(order_id) + ": " + status
                )

                flash(
                    "Status pesanan berhasil diperbarui.",
                    "success"
                )

                return redirect(
                    url_for(
                        "admin_order_detail",
                        order_id=order_id
                    )
                )

        items = query(
            """
            SELECT *
            FROM order_items
            WHERE order_id = ?
            """,
            (order_id,)
        )

        history = query(
            """
            SELECT sh.*, u.username
            FROM status_history sh
            LEFT JOIN users u ON u.id = sh.changed_by
            WHERE sh.order_id = ?
            ORDER BY sh.id
            """,
            (order_id,)
        )

        return render_template(
            "admin_order_detail.html",
            order=order,
            items=items,
            history=history
        )

    # ==========================================
    # ADMIN: KELOLA USER
    # ==========================================

    @app.route("/admin/users")
    @role_required("admin")
    def admin_users():

        users = query(
            """
            SELECT id, username, role, created_at
            FROM users
            ORDER BY id
            """
        )

        logs = query(
            """
            SELECT *
            FROM audit_log
            ORDER BY id DESC
            LIMIT 30
            """
        )

        return render_template(
            "admin_users.html",
            users=users,
            logs=logs
        )

    # ==========================================
    # ADMIN: TAMBAH USER
    # ==========================================

    @app.route(
        "/admin/users/new",
        methods=["GET", "POST"]
    )
    @role_required("admin")
    def user_new():

        if request.method == "POST":

            username = request.form.get(
                "username",
                ""
            ).strip()

            password = request.form.get(
                "password",
                ""
            )

            role = request.form.get(
                "role",
                "user"
            )

            if (
                not USERNAME_RE.fullmatch(username)
                or not 8 <= len(password) <= 128
                or role not in ("admin", "user")
            ):

                flash(
                    "Data tidak valid. Periksa username, role, dan password.",
                    "error"
                )

            elif query(
                """
                SELECT id
                FROM users
                WHERE username = ?
                """,
                (username,),
                one=True
            ):

                flash(
                    "Username sudah digunakan.",
                    "error"
                )

            else:

                user_id = execute(
                    """
                    INSERT INTO users
                    (username, password_hash, role, created_at)
                    VALUES (?, ?, ?, ?)
                    """,
                    (
                        username,
                        generate_password_hash(password),
                        role,
                        int(time.time())
                    )
                )

                audit(
                    "USER_CREATE",
                    "Akun ID=" + str(user_id)
                )

                flash(
                    "Akun berhasil dibuat.",
                    "success"
                )

                return redirect(
                    url_for("admin_users")
                )

        return render_template(
            "user_form.html",
            user=None
        )

    # ==========================================
    # ADMIN: EDIT USER
    # ==========================================

    @app.route(
        "/admin/users/<int:user_id>/edit",
        methods=["GET", "POST"]
    )
    @role_required("admin")
    def user_edit(user_id):

        user = query(
            """
            SELECT id, username, role
            FROM users
            WHERE id = ?
            """,
            (user_id,),
            one=True
        )

        if user is None:
            abort(404)

        if user["id"] == g.user["id"]:

            flash(
                "Akun yang sedang digunakan tidak dapat diedit.",
                "warning"
            )

            return redirect(
                url_for("admin_users")
            )

        if request.method == "POST":

            username = request.form.get(
                "username",
                ""
            ).strip()

            password = request.form.get(
                "password",
                ""
            )

            role = request.form.get(
                "role",
                "user"
            )

            duplicate = query(
                """
                SELECT id
                FROM users
                WHERE username = ? AND id != ?
                """,
                (username, user_id),
                one=True
            )

            if (
                not USERNAME_RE.fullmatch(username)
                or role not in ("admin", "user")
                or duplicate
                or (password and not 8 <= len(password) <= 128)
            ):

                flash(
                    "Data tidak valid atau username sudah digunakan.",
                    "error"
                )

            else:

                if password:

                    execute(
                        """
                        UPDATE users
                        SET username = ?,
                            role = ?,
                            password_hash = ?
                        WHERE id = ?
                        """,
                        (
                            username,
                            role,
                            generate_password_hash(password),
                            user_id
                        )
                    )

                else:

                    execute(
                        """
                        UPDATE users
                        SET username = ?,
                            role = ?
                        WHERE id = ?
                        """,
                        (
                            username,
                            role,
                            user_id
                        )
                    )

                audit(
                    "USER_UPDATE",
                    "Akun ID=" + str(user_id)
                )

                flash(
                    "Akun berhasil diperbarui.",
                    "success"
                )

                return redirect(
                    url_for("admin_users")
                )

        return render_template(
            "user_form.html",
            user=user
        )

    # ==========================================
    # ADMIN: HAPUS USER
    # ==========================================

    @app.route(
        "/admin/users/<int:user_id>/delete",
        methods=["POST"]
    )
    @role_required("admin")
    def user_delete(user_id):

        user = query(
            """
            SELECT id, username, role
            FROM users
            WHERE id = ?
            """,
            (user_id,),
            one=True
        )

        if user is None:
            abort(404)

        # Admin tidak boleh menghapus dirinya sendiri
        # atau akun Admin lainnya.

        if (
            user["id"] == g.user["id"]
            or user["role"] == "admin"
        ):

            flash(
                "Akun Admin tidak dapat dihapus melalui fitur ini.",
                "error"
            )

            return redirect(
                url_for("admin_users")
            )

        # User yang mempunyai riwayat pesanan
        # tidak dapat dihapus.

        has_orders = query(
            """
            SELECT id
            FROM orders
            WHERE user_id = ?
            LIMIT 1
            """,
            (user_id,),
            one=True
        )

        if has_orders:

            flash(
                "Akun tidak dapat dihapus karena masih memiliki riwayat pesanan.",
                "error"
            )

            return redirect(
                url_for("admin_users")
            )

        execute(
            """
            DELETE FROM users
            WHERE id = ?
            """,
            (user_id,)
        )

        audit(
            "USER_DELETE",
            "Akun " + user["username"]
        )

        flash(
            "Akun User berhasil dihapus.",
            "success"
        )

        return redirect(
            url_for("admin_users")
        )

    # ==========================================
    # ERROR HANDLER
    # ==========================================

    @app.errorhandler(403)
    def forbidden(error):

        return render_template(
            "denied.html"
        ), 403

    @app.errorhandler(404)
    def not_found(error):

        return render_template(
            "error.html",
            code=404,
            message="Halaman atau data tidak ditemukan."
        ), 404

    @app.errorhandler(400)
    def bad_request(error):

        return render_template(
            "error.html",
            code=400,
            message=getattr(
                error,
                "description",
                "Permintaan tidak valid."
            )
        ), 400

    return app


# ==========================================
# RUN APPLICATION
# ==========================================

app = create_app()


if __name__ == "__main__":

    app.run(
        host="0.0.0.0",
        port=5000,
        debug=False
    )
