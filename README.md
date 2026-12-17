# 🍰 Toko Kue Sani

**Freshly Baked, Made with Love**

Toko Kue Sani merupakan aplikasi web pemesanan kue berbasis Python Flask dan SQLite yang dijalankan menggunakan Docker. Aplikasi ini dikembangkan dengan menerapkan konsep keamanan aplikasi web dan *Secure Containerization*.

## 📌 Fitur Aplikasi

### User
- Registrasi dan login akun.
- Melihat katalog produk kue.
- Melakukan pemesanan kue.
- Melihat riwayat dan status pesanan.

### Admin
- Dashboard admin.
- Mengelola data produk kue (Create, Read, Update, Delete).
- Mengelola pesanan pelanggan.
- Mengelola pengguna.
- Melihat audit log aktivitas.

## 🛠️ Teknologi yang Digunakan

- **Python** – Bahasa pemrograman.
- **Flask** – Framework pengembangan web.
- **SQLite** – Database aplikasi.
- **HTML & CSS** – Tampilan antarmuka.
- **Docker** – Containerization aplikasi.
- **Docker Compose** – Pengelolaan container.

## 🔐 Implementasi Keamanan

Aplikasi menerapkan beberapa mekanisme keamanan, antara lain:

- Authentication dan Role-Based Access Control (RBAC).
- Password hashing.
- CSRF protection.
- Input validation.
- SQL parameterized queries.
- Session security dan login lockout.
- Audit logging.
- Security headers.
- Pengelolaan secret menggunakan environment variable.
- Container hardening menggunakan non-root user.
- Read-only filesystem.
- Linux capabilities restriction.
- No-new-privileges.

## 📂 Struktur Project

```text
toko-kue-sani/
├── app.py
├── database.py
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
├── .dockerignore
├── .gitignore
├── .env.example
├── templates/
├── static/
└── tests/
```

## 🚀 Cara Menjalankan Aplikasi

### 1. Clone Repository

```bash
git clone https://github.com/sanitijer/toko-kue-sani.git
```

### 2. Masuk ke Direktori Project

```bash
cd toko-kue-sani
```

### 3. Siapkan Environment Variable

Salin `.env.example` menjadi `.env`, kemudian isi konfigurasi sesuai kebutuhan aplikasi.

Jangan membagikan file `.env` karena berisi informasi rahasia.

### 4. Build dan Jalankan Docker

```bash
docker compose up -d --build
```

### 5. Akses Aplikasi

Buka browser dan akses:

```text
http://127.0.0.1:5000
```

## 🧪 Pengujian

Pengujian keamanan dapat dilakukan menggunakan perintah:

```bash
python -m unittest tests.test_security -v
```

Pastikan dependensi project sudah terpasang sebelum menjalankan pengujian.

## 🎯 Tujuan Project

Project ini dibuat sebagai implementasi pembelajaran Cloud Computing dan Secure Containerized Application, dengan tujuan memahami proses pengembangan aplikasi web, pengelolaan container, serta penerapan keamanan pada aplikasi dan lingkungan container.

---

**Developed by Savrida Yahrosani**