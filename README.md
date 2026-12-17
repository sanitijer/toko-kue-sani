# Toko Kue Online — Secure Containerized Application

Aplikasi pemesanan kue berbasis **Python, Flask, SQLite, dan Docker**. Proyek ini disusun mengikuti alur tugas: **Build → Containerize → Test → Secure → Document**.

## 1. Deskripsi aplikasi

Toko Kue Online memungkinkan pelanggan membuat akun, melihat katalog, memesan kue, dan melacak status pesanannya. Admin mengelola katalog serta memproses pesanan.

### Fitur utama

| Fitur | Pelanggan (`user`) | Admin (`admin`) |
|---|:---:|:---:|
| Registrasi akun | Ya | Tidak diperlukan |
| Login dan logout | Ya | Ya |
| Melihat dashboard | Pesanan sendiri | Ringkasan semua pesanan |
| Melihat katalog kue | Ya | Ya |
| Membuat pesanan | Ya | Tidak |
| Melihat detail/status pesanan | Pesanan sendiri | Semua pesanan |
| Konfirmasi pesanan diterima | Pesanan sendiri | Tidak |
| Mengubah status pesanan | Tidak | Ya, sesuai alur status |
| Menambah/mengubah kue | Tidak | Ya |
| Mengaktifkan/menonaktifkan kue | Tidak | Ya |
| Melihat daftar pengguna dan audit log | Tidak | Ya |

Alur status pesanan: `Menunggu → Diproses → Dikirim → Diterima`. Admin dapat membatalkan pesanan dari status Menunggu atau Diproses. Status Diterima hanya dapat dikonfirmasi pelanggan pemilik pesanan.

## 2. Struktur proyek

```text
toko-kue/
├── app.py                 # route, login, RBAC, validasi, audit log
├── database.py            # SQLite, tabel, data awal admin/katalog
├── requirements.txt
├── Dockerfile
├── docker-compose.yml
├── .dockerignore
├── .gitignore
├── .env.example           # contoh nama variabel, tanpa credential
├── templates/             # halaman HTML Flask/Jinja
├── tests/
│   ├── __init__.py
│   └── test_security.py   # pengujian fungsional dan keamanan
└── docs/
    ├── SECURITY.md        # assessment, hardening, Zero Trust
    └── LAPORAN.md         # kerangka laporan BAB 1–7
```

## 3. Persiapan

Pastikan Docker Desktop sudah berjalan. Buka terminal pada folder `toko-kue`.

Buat file `.env` dari contoh:

**Windows PowerShell**
```powershell
Copy-Item .env.example .env
python -c "import secrets; print(secrets.token_hex(32))"
```

**macOS/Linux**
```bash
cp .env.example .env
python -c "import secrets; print(secrets.token_hex(32))"
```

Masukkan hasil perintah ke `SECRET_KEY` pada `.env`, lalu isi `ADMIN_PASSWORD` dengan password admin yang kuat (minimal 8 karakter). Jangan mengunggah `.env` ke GitHub atau mengirimkannya dalam screenshot. `ADMIN_USERNAME` boleh diubah, dengan format 3–30 karakter huruf, angka, atau underscore.

Contoh format `.env` (gunakan nilai sendiri, jangan salin contoh credential):
```dotenv
SECRET_KEY=GANTI_DENGAN_RANDOM_SECRET_MINIMAL_32_KARAKTER
ADMIN_USERNAME=admin
ADMIN_PASSWORD=GANTI_DENGAN_PASSWORD_ADMIN_SENDIRI
COOKIE_SECURE=0
```

`COOKIE_SECURE=0` hanya untuk pengujian lokal melalui HTTP. Jika aplikasi ditempatkan di belakang HTTPS, ubah menjadi `1`.

## 4. Menjalankan dengan Docker Compose (disarankan)

```bash
docker compose up -d --build
docker images
docker ps
docker logs tokokue
```

Buka browser: <http://localhost:5000>

- Admin: login memakai `ADMIN_USERNAME` dan `ADMIN_PASSWORD` yang kamu isi di `.env`.
- Pelanggan: pada halaman login pilih **Daftar di sini**, isi username dan password, lalu login.
- Registrasi publik hanya membuat role `user`. Form tidak menyediakan pilihan role, dan backend menetapkan role `user` secara langsung.
- Admin awal dibuat dari `ADMIN_USERNAME` dan `ADMIN_PASSWORD` pada `.env`; akun admin tidak dibuat melalui registrasi publik.

Compose menerapkan port lokal, filesystem read-only, user non-root dari Dockerfile, volume persisten `/data`, `tmpfs` untuk `/tmp`, penghapusan Linux capabilities, dan `no-new-privileges`.

Perintah pemeriksaan:
```bash
docker inspect -f "User={{.Config.User}} ReadOnly={{.HostConfig.ReadonlyRootfs}}" tokokue
docker exec tokokue id
docker exec tokokue sh -c 'test -w /data && echo /data-writable'
docker exec tokokue sh -c 'test ! -w /app && echo /app-not-writable'
```

## 5. Menjalankan dengan Docker CLI (alternatif)

Pastikan `.env` sudah dibuat dan diisi.

```bash
docker build -t toko-kue:1.0 .
docker run -d --name tokokue -p 127.0.0.1:5000:5000 --env-file .env -v tokokue-data:/data --read-only --tmpfs /tmp:rw,noexec,nosuid,size=16m --cap-drop ALL --security-opt no-new-privileges:true toko-kue:1.0
docker images
docker ps
```

Jika container bernama `tokokue` sudah ada, hentikan dan hapus sebelum menjalankan ulang:
```bash
docker rm -f tokokue
```

## 6. Menjalankan tanpa Docker (opsional)

Gunakan Python 3.12 atau versi yang kompatibel. Buat virtual environment, instal dependency, lalu isi environment variable sebelum menjalankan aplikasi.

**PowerShell**
```powershell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:SECRET_KEY = "ISI_SECRET_RANDOM_MINIMAL_32_KARAKTER"
$env:ADMIN_USERNAME = "admin"
$env:ADMIN_PASSWORD = "ISI_PASSWORD_ADMIN_SENDIRI"
$env:DB_PATH = "tokokue.db"
python app.py
```

Aplikasi lokal tersedia di <http://127.0.0.1:5000>.

## 7. Pengujian otomatis

Setelah dependency terpasang:
```bash
python -m unittest discover -s tests -v
```

Pengujian mencakup login benar/salah, akses admin oleh user, secret tidak di-hard-code, container non-root (pemeriksaan Dockerfile), perhitungan total di server, alur status, IDOR, pencegahan registrasi admin, CSRF, validasi input, lockout, dan audit log.

## 8. Screenshot yang harus dikumpulkan

Ambil screenshot asli dari komputer saat implementasi. Jangan mengganti bukti dengan gambar ilustrasi.

1. Source code `app.py` di VS Code.
2. `Dockerfile` di VS Code.
3. Terminal saat `docker compose up -d --build` atau `docker build` berhasil.
4. Output `docker images`.
5. Output `docker ps`.
6. Aplikasi di browser.
7. Halaman login.
8. Dashboard setelah login berhasil.
9. Pesan login gagal.
10. Perbedaan menu/fitur admin dan pelanggan.
11. Pelanggan mengakses `/admin` dan memperoleh HTTP 403 / halaman akses ditolak.
12. Output `docker exec tokokue id` dan `docker inspect`.
13. Security Audit Matrix dari `docs/SECURITY.md` atau laporan.
14. Output pengujian otomatis.

Simpan gambar di folder `screenshots/` dan masukkan ke laporan. Pastikan `.env`, password, token sesi, dan data pribadi tidak terlihat.

## 9. Catatan penting

- Database SQLite berada di volume Docker `/data`, bukan di source code atau image.
- Password disimpan dalam bentuk hash, bukan plaintext.
- Admin awal dibuat saat database pertama kali diinisialisasi. Mengubah `ADMIN_PASSWORD` setelah akun admin sudah ada **tidak otomatis mengganti password lama**.
- Untuk reset database praktikum, hentikan aplikasi lalu hapus volume `tokokue-data`. Tindakan ini menghapus seluruh akun dan pesanan.
- Pembatasan login disimpan di memori dan hanya cocok untuk demonstrasi satu worker/satu container, bukan sistem produksi multi-instance.
- Aplikasi ini untuk praktikum lokal, belum merupakan sistem produksi. Baca `docs/SECURITY.md` dan lengkapi `docs/LAPORAN.md` dengan identitas, hasil aktual, dan screenshot milikmu.
