"""Pengujian fungsional + keamanan.  Jalankan: python -m unittest tests.test_security -v"""
import os
import re
import secrets
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

# Credential uji acak saat runtime -> tidak ada password di source code.
ADMIN_PW, USER_PW, USER2_PW = (secrets.token_urlsafe(12) for _ in range(3))
os.environ.update(SECRET_KEY=secrets.token_hex(16), ADMIN_PASSWORD=ADMIN_PW,
                  DB_PATH=os.path.join(tempfile.mkdtemp(), "test.db"))
import app as A  # noqa: E402


def token(c, path="/login"):
    return re.search(r'name="csrf_token" value="([^"]+)"', c.get(path).get_data(as_text=True)).group(1)


def login(c, u, p):
    return c.post("/login", data={"username": u, "password": p, "csrf_token": token(c)})


def register(c, u, p):
    return c.post("/register", data={"username": u, "password": p, "password2": p,
                                     "csrf_token": token(c, "/register")})


def place_order(c, extra=None):
    cake = A.db.get_connection().execute("SELECT id, price FROM cakes ORDER BY id").fetchone()
    data = {f"qty_{cake['id']}": 2, "recipient": "Siti", "phone": "081234567890",
            "address": "Jl. Merdeka No. 1, Bandung", "note": "Happy Birthday",
            "csrf_token": token(c, "/order/new")}
    data.update(extra or {})
    return c.post("/order/new", data=data), cake


def last_order_id():
    conn = A.db.get_connection()
    oid = conn.execute("SELECT MAX(id) FROM orders").fetchone()[0]
    conn.close()
    return oid


class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        A._failed.clear()
        register(A.app.test_client(), "siti", USER_PW)
        register(A.app.test_client(), "budi", USER2_PW)

    def setUp(self):
        A._failed.clear()
        self.c = A.app.test_client()

    # --- Test 1-5 dari instruksi ---
    def test1_login_success(self):
        self.assertEqual(login(self.c, "siti", USER_PW).status_code, 302)
        self.assertEqual(self.c.get("/").status_code, 200)

    def test2_wrong_password_rejected(self):
        self.assertEqual(login(self.c, "siti", "salah-banget").status_code, 401)
        self.assertEqual(self.c.get("/").status_code, 302)

    def test3_user_cannot_access_admin(self):
        login(self.c, "siti", USER_PW)
        for p in ("/admin", "/admin/orders", "/admin/cakes", "/admin/cakes/new"):
            self.assertEqual(self.c.get(p).status_code, 403, p)

    def test4_no_hardcoded_secret(self):
        for f in list(ROOT.glob("*.py")) + list(ROOT.glob("templates/*.html")) + [ROOT / "Dockerfile"]:
            t = f.read_text(encoding="utf-8")
            for pw in (ADMIN_PW, USER_PW, USER2_PW):
                self.assertNotIn(pw, t)
            self.assertIsNone(re.search(r"password\s*=\s*[\"'][^\"']+[\"']", t, re.I), f.name)
        conn = A.db.get_connection()
        self.assertTrue(all(r[0].startswith(("scrypt:", "pbkdf2:"))
                            for r in conn.execute("SELECT password_hash FROM users")))
        conn.close()

    def test5_container_non_root(self):
        users = re.findall(r"^USER\s+(\S+)", (ROOT / "Dockerfile").read_text(), re.M)
        self.assertTrue(users and users[-1] not in ("root", "0"))

    # --- fitur pesanan & status ---
    def test6_user_orders_and_total_computed_server_side(self):
        login(self.c, "siti", USER_PW)
        r, cake = place_order(self.c, {"price": "1", "total": "1"})  # coba manipulasi harga
        self.assertEqual(r.status_code, 302)
        conn = A.db.get_connection()
        total = conn.execute("SELECT total FROM orders WHERE id=?", (last_order_id(),)).fetchone()[0]
        conn.close()
        self.assertEqual(total, cake["price"] * 2)

    def test7_full_status_flow(self):
        login(self.c, "siti", USER_PW)
        place_order(self.c)
        oid = last_order_id()
        # user belum bisa konfirmasi sebelum dikirim
        t = token(self.c, f"/orders/{oid}")
        self.c.post(f"/orders/{oid}/receive", data={"csrf_token": t})
        self.assertEqual(self._status(oid), "menunggu")
        # user tidak bisa ubah status
        self.assertEqual(self.c.post(f"/admin/orders/{oid}/status",
                                     data={"status": "dikirim", "csrf_token": t}).status_code, 403)
        # admin: tidak boleh loncat menunggu -> dikirim
        a = A.app.test_client()
        login(a, "admin", ADMIN_PW)
        t = token(a, f"/orders/{oid}")
        a.post(f"/admin/orders/{oid}/status", data={"status": "dikirim", "csrf_token": t})
        self.assertEqual(self._status(oid), "menunggu")
        a.post(f"/admin/orders/{oid}/status", data={"status": "diproses", "csrf_token": t})
        a.post(f"/admin/orders/{oid}/status", data={"status": "dikirim", "csrf_token": t})
        self.assertEqual(self._status(oid), "dikirim")
        # admin tidak bisa menandai 'diterima'
        a.post(f"/admin/orders/{oid}/status", data={"status": "diterima", "csrf_token": t})
        self.assertEqual(self._status(oid), "dikirim")
        # user konfirmasi diterima
        t = token(self.c, f"/orders/{oid}")
        self.c.post(f"/orders/{oid}/receive", data={"csrf_token": t})
        self.assertEqual(self._status(oid), "diterima")

    def test8_idor_blocked(self):
        login(self.c, "siti", USER_PW)
        place_order(self.c)
        oid = last_order_id()
        other = A.app.test_client()
        login(other, "budi", USER2_PW)
        self.assertEqual(other.get(f"/orders/{oid}").status_code, 404)
        t = token(other, "/orders")
        other.post(f"/orders/{oid}/receive", data={"csrf_token": t})
        self.assertNotEqual(self._status(oid), "diterima")

    def test9_cannot_register_as_admin(self):
        c = A.app.test_client()
        c.post("/register", data={"username": "hacker", "password": "password123", "password2": "password123",
                                  "role": "admin", "csrf_token": token(c, "/register")})
        conn = A.db.get_connection()
        role = conn.execute("SELECT role FROM users WHERE username='hacker'").fetchone()[0]
        conn.close()
        self.assertEqual(role, "user")

    def test10_admin_cannot_place_order_and_unauth_redirects(self):
        a = A.app.test_client()
        login(a, "admin", ADMIN_PW)
        self.assertEqual(a.get("/order/new").status_code, 403)
        for p in ("/", "/orders", "/order/new", "/admin"):
            self.assertEqual(self.c.get(p).status_code, 302, p)

    def test11_csrf_and_validation_and_xss(self):
        login(self.c, "siti", USER_PW)
        self.assertEqual(self.c.post("/order/new", data={"recipient": "x"}).status_code, 400)  # tanpa CSRF
        r, _ = place_order(self.c, {"recipient": "<script>alert(1)</script>", "phone": "abc"})
        self.assertEqual(r.status_code, 400)
        self.assertNotIn("<script>alert(1)</script>", r.get_data(as_text=True))

    def test12_lockout_and_audit(self):
        for _ in range(A.MAX_FAILED):
            login(self.c, "budi", "salah")
        self.assertEqual(login(self.c, "budi", USER2_PW).status_code, 429)
        conn = A.db.get_connection()
        n = conn.execute("SELECT COUNT(*) FROM audit_log WHERE event IN ('LOGIN_LOCKED','ACCESS_DENIED','IDOR_BLOCKED')").fetchone()[0]
        conn.close()
        self.assertGreaterEqual(n, 1)

    @staticmethod
    def _status(oid):
        conn = A.db.get_connection()
        s = conn.execute("SELECT status FROM orders WHERE id=?", (oid,)).fetchone()[0]
        conn.close()
        return s


if __name__ == "__main__":
    unittest.main(verbosity=2)
