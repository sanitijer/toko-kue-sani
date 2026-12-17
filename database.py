
import os
import sqlite3

from flask import g
from werkzeug.security import generate_password_hash


# ==========================================
# DATA PRODUK AWAL
# ==========================================

SAMPLE_CAKES = [
    (
        "Brownies Coklat",
        "Brownies fudgy dengan rasa cokelat yang lezat.",
        85000
    ),
    (
        "Red Velvet Cake",
        "Kue red velvet dengan cream cheese frosting.",
        220000
    ),
    (
        "Cheesecake Blueberry",
        "Cheesecake lembut dengan topping blueberry.",
        195000
    ),
    (
        "Bolu Pandan",
        "Bolu pandan lembut dengan aroma khas pandan.",
        65000
    ),
    (
        "Chocolate Cupcake",
        "Cupcake cokelat dengan topping cream.",
        25000
    )
]


# ==========================================
# KONEKSI DATABASE
# ==========================================

def get_connection():

    database_path = os.environ.get(
        "DB_PATH",
        "tokokue.db"
    )

    # Pastikan folder database tersedia
    folder = os.path.dirname(database_path)

    if folder:
        os.makedirs(folder, exist_ok=True)

    conn = sqlite3.connect(
        database_path,
        timeout=30
    )

    conn.row_factory = sqlite3.Row

    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 30000")

    return conn


# ==========================================
# KONEKSI DATABASE FLASK
# ==========================================

def get_db():

    if "db" not in g:
        g.db = get_connection()

    return g.db


def close_db(error=None):

    connection = g.pop("db", None)

    if connection is not None:
        connection.close()


# ==========================================
# INISIALISASI DATABASE
# ==========================================

def init_db():

    conn = get_connection()

    try:

        conn.executescript("""

            -- =========================
            -- TABEL USERS
            -- =========================

            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'user'
                    CHECK (role IN ('admin', 'user')),
                created_at INTEGER
            );


            -- =========================
            -- TABEL CAKES
            -- =========================

            CREATE TABLE IF NOT EXISTS cakes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                description TEXT NOT NULL DEFAULT '',
                price INTEGER NOT NULL CHECK (price > 0),
                available INTEGER NOT NULL DEFAULT 1
            );


            -- =========================
            -- TABEL AUDIT LOG
            -- =========================

            CREATE TABLE IF NOT EXISTS audit_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ts TEXT NOT NULL DEFAULT (datetime('now')),
                username TEXT,
                event TEXT NOT NULL,
                detail TEXT,
                ip TEXT
            );


            -- =========================
            -- TABEL ORDERS
            -- =========================

            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                status TEXT NOT NULL DEFAULT 'Menunggu',
                total INTEGER NOT NULL DEFAULT 0,
                note TEXT DEFAULT '',
                created_at INTEGER,

                FOREIGN KEY (user_id)
                    REFERENCES users(id)
            );


            -- =========================
            -- TABEL ORDER ITEMS
            -- =========================

            CREATE TABLE IF NOT EXISTS order_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                order_id INTEGER NOT NULL,
                cake_id INTEGER,
                cake_name TEXT NOT NULL,
                price INTEGER NOT NULL,
                quantity INTEGER NOT NULL,
                subtotal INTEGER NOT NULL,

                FOREIGN KEY (order_id)
                    REFERENCES orders(id)
                    ON DELETE CASCADE,

                FOREIGN KEY (cake_id)
                    REFERENCES cakes(id)
                    ON DELETE SET NULL
            );


            -- =========================
            -- TABEL STATUS HISTORY
            -- =========================

            CREATE TABLE IF NOT EXISTS status_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                order_id INTEGER NOT NULL,
                status TEXT NOT NULL,
                changed_by INTEGER,
                created_at INTEGER,

                FOREIGN KEY (order_id)
                    REFERENCES orders(id)
                    ON DELETE CASCADE,

                FOREIGN KEY (changed_by)
                    REFERENCES users(id)
                    ON DELETE SET NULL
            );


            -- =========================
            -- INDEX DATABASE
            -- =========================

            CREATE INDEX IF NOT EXISTS idx_orders_user
            ON orders(user_id);

            CREATE INDEX IF NOT EXISTS idx_order_items_order
            ON order_items(order_id);

            CREATE INDEX IF NOT EXISTS idx_status_history_order
            ON status_history(order_id);

        """)

        # Kompatibilitas database lama
        user_columns = [
            row["name"]
            for row in conn.execute(
                "PRAGMA table_info(users)"
            ).fetchall()
        ]

        if "created_at" not in user_columns:

            conn.execute(
                """
                ALTER TABLE users
                ADD COLUMN created_at INTEGER
                """
            )

        conn.commit()

        # Buat akun Admin default
        create_default_admin(conn)

        # Masukkan produk contoh jika katalog kosong
        insert_sample_products(conn)

    finally:
        conn.close()


# ==========================================
# MEMBUAT ADMIN DEFAULT
# ==========================================

def create_default_admin(conn):

    admin_username = os.environ.get(
        "ADMIN_USERNAME",
        "admin"
    )

    admin_password = os.environ.get(
        "ADMIN_PASSWORD"
    )

    if not admin_password:

        raise RuntimeError(
            "ADMIN_PASSWORD wajib diisi melalui file .env."
        )

    if len(admin_password) < 8:

        raise RuntimeError(
            "ADMIN_PASSWORD minimal 8 karakter."
        )

    existing_admin = conn.execute(
        """
        SELECT id
        FROM users
        WHERE username = ?
        """,
        (admin_username,)
    ).fetchone()

    if existing_admin is None:

        password_hash = generate_password_hash(
            admin_password
        )

        conn.execute(
            """
            INSERT INTO users (
                username,
                password_hash,
                role,
                created_at
            )
            VALUES (?, ?, 'admin', strftime('%s','now'))
            """,
            (
                admin_username,
                password_hash
            )
        )

        conn.commit()


# ==========================================
# MEMASUKKAN PRODUK CONTOH
# ==========================================

def insert_sample_products(conn):

    product_count = conn.execute(
        """
        SELECT COUNT(*)
        FROM cakes
        """
    ).fetchone()[0]

    if product_count == 0:

        conn.executemany(
            """
            INSERT INTO cakes (
                name,
                description,
                price,
                available
            )
            VALUES (?, ?, ?, 1)
            """,
            SAMPLE_CAKES
        )

        conn.commit()
