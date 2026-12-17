# LAPORAN TUGAS PERSONAL
# SECURE CONTAINERIZED APPLICATION

> Kerangka laporan. Lengkapi bagian bertanda **[ISI ...]** berdasarkan implementasi dan bukti aktual. Jangan mengarang output Docker, hasil pengujian, atau screenshot.

**Nama:** [ISI NAMA]  
**NIM:** [ISI NIM]  
**Kelas:** [ISI KELAS]  
**Mata Kuliah:** [ISI MATA KULIAH]  
**Dosen:** [ISI NAMA DOSEN]  
**Tahun Akademik:** 2026/2027

---

## BAB 1 — PENDAHULUAN

### 1.1 Latar Belakang

Aplikasi web perlu dikembangkan tidak hanya dengan memperhatikan fungsi, tetapi juga cara aplikasi dijalankan dan diamankan. Containerization menggunakan Docker membantu mengemas aplikasi beserta dependency agar dapat dijalankan secara konsisten. Namun, aplikasi yang telah berjalan di dalam container tetap memiliki risiko, seperti akses tanpa izin, kebocoran credential, dan penggunaan hak akses yang berlebihan.

Berdasarkan hal tersebut, dibuat Toko Kue Online menggunakan Python Flask dan SQLite. Aplikasi kemudian dijalankan menggunakan Docker serta dilengkapi kontrol keamanan dasar berupa authentication, authorization berbasis role, pengelolaan secret melalui environment variable, dan konfigurasi container non-root.

### 1.2 Tujuan

1. Membuat aplikasi web sederhana menggunakan Python Flask.
2. Mengemas dan menjalankan aplikasi melalui Docker.
3. Memahami proses source code, Dockerfile, image, container, hingga aplikasi web.
4. Mengidentifikasi risiko keamanan aplikasi.
5. Menerapkan authentication, authorization/RBAC, dan least privilege.
6. Mengelola secret menggunakan environment variable.
7. Melakukan pengujian keamanan dan mendokumentasikan hasilnya.

### 1.3 Deskripsi Aplikasi

Toko Kue Online merupakan aplikasi pemesanan kue. Pelanggan dapat melakukan registrasi, login, melihat katalog, membuat pesanan, dan memantau status pesanan miliknya. Admin dapat melihat seluruh pesanan, mengelola katalog, memperbarui status pesanan sesuai alur, serta melihat daftar pengguna dan audit log.

## BAB 2 — PERANCANGAN APLIKASI

### 2.1 Teknologi

| Komponen | Teknologi |
|---|---|
| Bahasa pemrograman | Python |
| Framework web | Flask |
| Database | SQLite |
| Web server | Gunicorn |
| Container | Docker |
| Antarmuka | HTML, CSS, Jinja Template |
| Editor | Visual Studio Code |

### 2.2 Arsitektur

```text
Browser
   ↓ HTTP localhost:5000
Docker Container
   ↓
Gunicorn → Flask Application
              ↓
       Authentication / RBAC
              ↓
       Business Logic & Validation
              ↓
       SQLite Database (/data)
              ↓
          Audit Log
```

### 2.3 Fitur Aplikasi

Jelaskan fitur pelanggan dan admin sesuai implementasi. Sertakan screenshot dashboard, katalog, form pesanan, daftar pesanan, dan halaman admin.

**[MASUKKAN SCREENSHOT FITUR APLIKASI]**

### 2.4 Perancangan Database

Database SQLite menggunakan tabel `users`, `cakes`, `orders`, `order_items`, `status_history`, dan `audit_log`.

| Tabel | Kegunaan |
|---|---|
| users | Menyimpan username, password hash, dan role |
| cakes | Menyimpan katalog kue, harga, dan ketersediaan |
| orders | Menyimpan informasi pesanan dan pemilik pesanan |
| order_items | Menyimpan detail item pesanan dan harga saat transaksi |
| status_history | Menyimpan riwayat perubahan status |
| audit_log | Mencatat aktivitas keamanan dan aktivitas penting |

**[MASUKKAN ERD / SCREENSHOT STRUKTUR DATABASE JIKA ADA]**

### 2.5 Alur Aplikasi

Pelanggan melakukan registrasi, login, memilih kue, mengisi data penerima, lalu membuat pesanan. Admin memproses pesanan dan memperbarui status. Setelah pesanan dikirim, pelanggan dapat mengonfirmasi bahwa pesanan telah diterima.

## BAB 3 — CONTAINERIZATION

### 3.1 Dockerfile

Dockerfile menggunakan image dasar `python:3.12-slim`, menetapkan direktori kerja `/app`, menyalin dan menginstal dependency, menyalin source code, membuat direktori data, lalu menjalankan proses menggunakan UID/GID `10001:10001`.

| Instruksi | Fungsi |
|---|---|
| FROM | Menentukan base image Python |
| WORKDIR | Menentukan direktori kerja dalam image |
| COPY | Menyalin file aplikasi dan dependency |
| RUN | Menjalankan perintah instalasi/pembuatan direktori saat build |
| EXPOSE | Mendokumentasikan port aplikasi 5000 |
| USER | Menjalankan proses dengan user non-root |
| CMD | Menentukan perintah Gunicorn saat container berjalan |

**[MASUKKAN SCREENSHOT DOCKERFILE]**

### 3.2 Build Docker Image

Perintah yang digunakan:

```bash
docker compose up -d --build
```

Atau build manual:

```bash
docker build -t toko-kue:1.0 .
```

**[MASUKKAN SCREENSHOT PROSES BUILD BERHASIL]**

### 3.3 Menjalankan Container

```bash
docker ps
docker images
```

**[MASUKKAN SCREENSHOT OUTPUT DOCKER PS DAN DOCKER IMAGES]**

### 3.4 Pengujian Aplikasi

Aplikasi diakses melalui browser pada alamat `http://localhost:5000`. Database disimpan pada Docker volume `/data` agar data tetap tersedia ketika container dibuat ulang.

**[MASUKKAN SCREENSHOT APLIKASI DI BROWSER]**

### 3.5 Alur Containerization

```text
Source Code
    ↓
Dockerfile + requirements.txt
    ↓ docker build
Docker Image (toko-kue:1.0)
    ↓ docker run / docker compose
Docker Container (tokokue)
    ↓ port mapping 5000
Web Application (Browser)
```

## BAB 4 — SECURITY ASSESSMENT

### 4.1 Aset

Aset utama meliputi akun pengguna, data pelanggan, data pesanan, katalog dan harga, database SQLite, secret aplikasi, container, serta audit log.

### 4.2 Threat dan Vulnerability

Ancaman yang dianalisis meliputi brute force, privilege escalation, IDOR, manipulasi harga, CSRF, XSS, secret leakage, penyalahgunaan hak akses container, akses database tanpa izin, dan aktivitas yang tidak terpantau.

### 4.3 Security Audit Matrix

Gunakan tabel pada `docs/SECURITY.md` sebagai matriks audit. Salin tabel tersebut ke laporan dan jelaskan sekurang-kurangnya lima temuan, tingkat risiko, kontrol, serta statusnya.

**[MASUKKAN SCREENSHOT/TABEL SECURITY AUDIT MATRIX]**

## BAB 5 — SECURITY HARDENING

### 5.1 Authentication

Login memverifikasi username dan password. Password disimpan dalam bentuk hash menggunakan Werkzeug. Pengguna yang belum login diarahkan ke halaman login.

### 5.2 Authorization / RBAC

Terdapat dua role, yaitu admin dan user. Admin dapat mengelola pesanan dan katalog. User hanya dapat membuat dan melihat pesanan miliknya. Route admin dilindungi pemeriksaan role di sisi server.

### 5.3 Least Privilege

Hak akses diberikan sesuai kebutuhan. User tidak dapat mengelola katalog atau mengubah status pesanan sebagai admin. Container juga tidak berjalan sebagai root dan hanya direktori `/data` yang digunakan untuk penyimpanan persisten.

### 5.4 Secret Management

`SECRET_KEY` dan `ADMIN_PASSWORD` disimpan melalui environment variable pada file `.env` lokal. File `.env` dikecualikan dari Git dan Docker build context. Credential tidak ditulis langsung pada source code maupun Dockerfile.

### 5.5 Container Security

Hardening container yang digunakan meliputi base image slim, user non-root, filesystem read-only, tmpfs untuk `/tmp`, penghapusan seluruh Linux capabilities, dan `no-new-privileges`.

**[MASUKKAN SCREENSHOT KONFIGURASI CONTAINER DAN BUKTI UID NON-ROOT]**

## BAB 6 — PENGUJIAN

### 6.1 Skenario Pengujian

| No | Skenario | Hasil yang diharapkan | Hasil aktual |
|---:|---|---|---|
| 1 | Login dengan username dan password benar | Login berhasil | [ISI] |
| 2 | Login dengan password salah | Login ditolak | [ISI] |
| 3 | User membuka halaman `/admin` | Akses ditolak / HTTP 403 | [ISI] |
| 4 | Pemeriksaan source code dan `.env.example` | Tidak ada secret asli yang di-hard-code | [ISI] |
| 5 | Pemeriksaan identitas proses container | UID bukan root | [ISI] |
| 6 | User mencoba membuka pesanan milik user lain | Akses ditolak | [ISI] |
| 7 | POST tanpa token CSRF | Request ditolak | [ISI] |
| 8 | Manipulasi harga dari browser | Total tetap dihitung server | [ISI] |

### 6.2 Pengujian Otomatis

Jalankan:

```bash
python -m unittest discover -s tests -v
```

**[MASUKKAN SCREENSHOT OUTPUT PENGUJIAN AKTUAL]**

### 6.3 Analisis Hasil

Jelaskan apakah setiap skenario berhasil sesuai hasil yang diharapkan. Jika terdapat pengujian yang gagal atau belum dilakukan, tuliskan secara jujur dan jelaskan penyebabnya.

### 6.4 Zero Trust Mini Analysis

Prinsip Zero Trust diterapkan dengan tidak langsung mempercayai pengguna maupun request. Aplikasi memverifikasi identitas melalui authentication, memeriksa role dan kepemilikan data melalui authorization, membatasi izin dengan least privilege, memvalidasi request dan data pada setiap proses, serta mencatat aktivitas melalui audit log.

## BAB 7 — KESIMPULAN

### 7.1 Kesimpulan

Tuliskan kesimpulan berdasarkan hasil implementasi aktual: fitur aplikasi, keberhasilan containerization, kontrol keamanan yang diterapkan, dan hasil pengujian. Hindari menyatakan seluruh risiko telah hilang; jelaskan bahwa hardening yang dilakukan merupakan keamanan dasar untuk kebutuhan praktikum.

### 7.2 Keterbatasan

Keterbatasan aplikasi antara lain lockout login masih disimpan dalam memori proses, belum menggunakan MFA, belum memiliki fitur pemulihan password, dan belum dikonfigurasi untuk deployment publik dengan HTTPS. SQLite digunakan untuk kebutuhan praktikum sederhana.

### 7.3 Pengembangan Selanjutnya

Pengembangan dapat mencakup MFA, reset password, HTTPS melalui reverse proxy, penyimpanan rate limit terpusat, backup database, vulnerability scanning, dan penggunaan database server untuk kebutuhan skala lebih besar.

---

## DAFTAR SCREENSHOT WAJIB

Beri nomor dan caption pada setiap gambar:

1. Source code aplikasi.
2. Dockerfile.
3. Proses `docker build`.
4. Output `docker images`.
5. Output `docker ps`.
6. Aplikasi berjalan melalui browser.
7. Halaman login.
8. Login berhasil.
9. Login gagal.
10. Perbedaan akses admin dan user.
11. Akses user ke `/admin` ditolak.
12. Konfigurasi keamanan container dan bukti non-root.
13. Security Audit Matrix.
14. Hasil security testing.
