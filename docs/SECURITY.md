# Security Assessment & Security Hardening

Dokumen ini menjelaskan penilaian keamanan aplikasi Toko Kue Online berdasarkan kode proyek. Status `Fixed` berarti kontrol telah diterapkan pada ruang lingkup praktikum, bukan jaminan bahwa risiko hilang sepenuhnya.

## 1. Ruang lingkup dan aset

| Aset | Data/contoh | Alasan dilindungi |
|---|---|---|
| Akun pengguna | Username, password hash, role | Mencegah pengambilalihan akun dan penyalahgunaan hak akses |
| Data pelanggan | Nama penerima, telepon, alamat, catatan | Mengandung data pribadi pelanggan |
| Data pesanan | Item, jumlah, harga, total, status | Menjaga kerahasiaan dan integritas transaksi |
| Katalog | Nama kue, deskripsi, harga, ketersediaan | Mencegah perubahan harga/katalog tanpa izin |
| Database | SQLite di `/data/tokokue.db` | Menyimpan seluruh data aplikasi |
| Secret aplikasi | `SECRET_KEY`, `ADMIN_PASSWORD` | Melindungi sesi dan akun administrator |
| Container/image | Aplikasi dan dependency | Mengurangi dampak jika aplikasi mengalami kompromi |
| Audit log | Aktivitas login, akses ditolak, perubahan data | Membantu penelusuran aktivitas |

## 2. Threat yang relevan

1. **Credential attack:** pihak lain mencoba menebak password pengguna/admin.
2. **Privilege escalation:** pelanggan mencoba menjalankan fungsi administrator.
3. **IDOR (Insecure Direct Object Reference):** pelanggan mengubah ID URL agar dapat membaca pesanan pelanggan lain.
4. **Data/price tampering:** pengguna mengirim harga atau total palsu melalui form.
5. **CSRF:** browser pengguna yang sudah login dipancing mengirim permintaan perubahan tanpa persetujuan.
6. **XSS/input abuse:** input berbahaya dimasukkan ke nama, alamat, atau catatan.
7. **Secret leakage:** password atau secret ikut tersimpan dalam source code, repository, atau Docker image.
8. **Container privilege abuse:** proses aplikasi berjalan sebagai root atau memiliki capability yang tidak diperlukan.
9. **Unauthorized database access:** file database dapat dibaca/diubah pihak yang tidak berwenang.
10. **Insufficient monitoring:** aktivitas mencurigakan tidak tercatat.

## 3. Security Audit Matrix

| No | Asset | Threat | Vulnerability awal/risiko yang dinilai | Risk | Security Control yang diterapkan | Status |
|---:|---|---|---|---|---|---|
| 1 | Akun pengguna | Brute force / credential theft | Percobaan login berulang dan password lemah | High | Password minimal 8 karakter, hash Werkzeug, pesan error generik, lockout 5 percobaan selama 5 menit per kombinasi IP-username | Fixed (praktikum) |
| 2 | Fitur admin | Privilege escalation | Tidak ada pemisahan hak akses | High | RBAC melalui `role_required('admin')`; role registrasi selalu `user` | Fixed |
| 3 | Data pesanan | IDOR / unauthorized access | ID pesanan dapat ditebak atau diubah | High | `get_order_or_404()` memeriksa pemilik pesanan di sisi server; akses orang lain menghasilkan 404 dan audit event | Fixed |
| 4 | Secret aplikasi | Credential leakage | Secret ditulis langsung pada source code atau image | High | `SECRET_KEY` dan `ADMIN_PASSWORD` dibaca dari environment variable; `.env` dikecualikan dari Git dan Docker build context | Fixed |
| 5 | Container | Privilege escalation | Container berjalan dengan root | High | `USER 10001:10001`, filesystem read-only, `cap_drop: ALL`, `no-new-privileges` | Fixed |
| 6 | Harga dan transaksi | Parameter tampering | Harga/total dari browser dipercaya server | High | Harga dan total dihitung ulang dari database di server; parameter harga dari client diabaikan | Fixed |
| 7 | Form transaksi | CSRF | Request POST tidak membuktikan asal sesi | Medium | Token CSRF acak pada setiap form POST dan diverifikasi dengan `compare_digest` | Fixed |
| 8 | Input pelanggan | XSS / input abuse | Input bebas dan tidak divalidasi | Medium | Validasi server-side, Jinja autoescape, Content Security Policy | Mitigated |
| 9 | Database | Unauthorized database access | Database berada di direktori aplikasi atau image | Medium | Database ditempatkan pada volume `/data`; hanya direktori data yang writable oleh user aplikasi | Mitigated |
| 10 | Aktivitas aplikasi | Serangan tidak terdeteksi | Tidak ada pencatatan kejadian penting | Medium | Tabel `audit_log`, log aplikasi ke stdout, dapat dilihat melalui `docker logs` | Fixed (dasar) |
| 11 | Sesi pengguna | Session theft / session fixation | Cookie sesi tidak memiliki perlindungan | Medium | Cookie `HttpOnly`, `SameSite=Lax`, sesi dibersihkan saat login, masa sesi 30 menit; `Secure` diaktifkan pada HTTPS | Mitigated |
| 12 | Koneksi jaringan | Sniffing | HTTP lokal tidak mengenkripsi lalu lintas | Medium | Port Compose hanya bind ke `127.0.0.1`; untuk deployment HTTPS wajib menggunakan reverse proxy/TLS dan `COOKIE_SECURE=1` | Residual risk |

## 4. Authentication dan Authorization

### Authentication

Authentication adalah proses memastikan identitas pengguna. Aplikasi menyediakan registrasi pelanggan dan login. Password tidak disimpan sebagai plaintext, melainkan menggunakan `generate_password_hash()` dan diverifikasi dengan `check_password_hash()`. Jika login gagal, aplikasi memberikan pesan generik agar tidak membocorkan apakah username terdaftar.

### Authorization / RBAC

Authorization menentukan tindakan yang boleh dilakukan setelah identitas diketahui. Aplikasi mempunyai dua role:

- **Admin:** melihat semua pesanan, mengubah status sesuai transisi, mengelola katalog kue, melihat pengguna, dan melihat audit log.
- **User/Pelanggan:** membuat pesanan, melihat pesanan miliknya sendiri, dan mengonfirmasi penerimaan pesanan yang sudah dikirim.

Role pelanggan ditetapkan di sisi server saat registrasi. Aplikasi tidak mengambil role dari form registrasi. Route admin dilindungi decorator `role_required('admin')`.

## 5. Least Privilege

Prinsip least privilege diterapkan pada dua lapisan:

1. **Aplikasi:** pelanggan hanya memperoleh izin yang diperlukan untuk mengelola pesanan miliknya; admin memiliki fungsi pengelolaan. Kepemilikan data diperiksa per pesanan, bukan hanya berdasarkan apakah pengguna sudah login.
2. **Container:** proses berjalan dengan UID/GID `10001`, bukan root. Compose mengaktifkan `read_only`, `cap_drop: ALL`, `no-new-privileges`, dan hanya volume `/data` yang digunakan untuk penyimpanan persisten. Direktori `/tmp` menggunakan tmpfs.

## 6. Secret Management

Secret yang digunakan:

| Variable | Fungsi | Sumber |
|---|---|---|
| `SECRET_KEY` | Menandatangani session Flask | File `.env` lokal / environment runtime |
| `ADMIN_USERNAME` | Username admin awal | Environment variable |
| `ADMIN_PASSWORD` | Password admin awal, lalu di-hash ke database | Environment variable |
| `COOKIE_SECURE` | Mengaktifkan atribut Secure pada cookie jika HTTPS | Environment variable |
| `DB_PATH` | Lokasi database SQLite | Default container `/data/tokokue.db` |

File `.env` tidak dimasukkan ke repository dan build context. `.env.example` hanya berisi nama variabel dan nilai kosong/contoh non-rahasia. Secret tidak boleh ditampilkan pada screenshot, commit, Dockerfile, atau README.

## 7. Container Security

| Kontrol | Implementasi | Bukti yang dapat diambil |
|---|---|---|
| Base image minimal | `python:3.12-slim` | Baris `FROM` Dockerfile |
| Non-root | `USER 10001:10001` | `docker exec tokokue id` |
| Read-only root filesystem | `read_only: true` pada Compose | `docker inspect` |
| Writable area dibatasi | Volume `/data`, tmpfs `/tmp` | `docker inspect` dan uji `test -w` |
| Drop capabilities | `cap_drop: ALL` | `docker inspect` |
| No privilege escalation | `no-new-privileges:true` | `docker inspect` |
| Secret tidak di-image | `.env` di `.dockerignore`, env runtime | Periksa `.dockerignore` dan konfigurasi container tanpa menampilkan nilainya |
| Dependency dipatok versinya | Versi eksplisit di `requirements.txt` | File `requirements.txt` |

## 8. Pengujian keamanan

Jalankan pengujian otomatis:

```bash
python -m unittest discover -s tests -v
```

| No | Test | Langkah | Hasil yang diharapkan |
|---:|---|---|---|
| 1 | Login berhasil | Username dan password benar | Redirect ke dashboard |
| 2 | Password salah | Username benar, password salah | Login ditolak (HTTP 401) |
| 3 | Authorization | Login sebagai user lalu buka `/admin` | HTTP 403 / akses ditolak |
| 4 | Secret | Periksa source code dan file konfigurasi contoh | Tidak ada credential asli yang di-hard-code |
| 5 | Non-root | Jalankan `docker exec tokokue id` | UID bukan 0 (root) |
| 6 | Manipulasi harga | Kirim nilai `price`/`total` palsu | Total tetap dihitung dari database |
| 7 | IDOR | User B membuka ID pesanan User A | HTTP 404 |
| 8 | CSRF | Kirim POST tanpa token | HTTP 400 |
| 9 | Registrasi role | Kirim parameter `role=admin` saat registrasi | Akun tetap role `user` |
| 10 | Lockout | Lakukan 5 login gagal lalu coba lagi | Percobaan berikutnya ditolak sementara |
| 11 | Alur status | Coba loncat status pesanan | Perubahan tidak dilakukan |
| 12 | Audit log | Lakukan login gagal/akses ditolak | Event tercatat di database/log |

Pengujian container manual:

```bash
docker inspect -f "User={{.Config.User}} ReadOnly={{.HostConfig.ReadonlyRootfs}}" tokokue
docker exec tokokue id
docker exec tokokue sh -c 'test -w /data && echo writable'
docker exec tokokue sh -c 'test ! -w /app && echo not-writable'
```

## 9. Zero Trust Mini Analysis

Zero Trust menerapkan prinsip **never trust, always verify**. Artinya, pengguna atau request tidak otomatis dipercaya hanya karena sudah berada di dalam aplikasi.

- **Authentication:** pengguna harus login dengan kredensial valid sebelum membuka dashboard atau fitur internal.
- **Authorization:** setiap route memeriksa role. Akses data pesanan juga memeriksa kepemilikan pesanan.
- **Least privilege:** pelanggan hanya dapat melakukan aktivitas yang dibutuhkan; container berjalan non-root dan capability yang tidak diperlukan dihapus.
- **Verification:** identitas pengguna diambil kembali dari database pada setiap request; token CSRF, validasi input, harga, dan transisi status diperiksa di server.
- **Monitoring/logging:** login berhasil/gagal, akses ditolak, percobaan IDOR, dan perubahan data dicatat pada audit log serta log aplikasi.

Alur:

```text
User
  ↓
Authentication
  ↓
Authorization (role + kepemilikan data)
  ↓
Least Privilege
  ↓
Application (validasi setiap request)
  ↓
Database (akses melalui aplikasi)
  ↓
Audit Log / Monitoring
```

## 10. Keterbatasan dan pengembangan

- Lockout login disimpan dalam memori proses; hanya untuk demonstrasi satu worker/container. Untuk sistem multi-instance dibutuhkan penyimpanan bersama seperti Redis dan pembatasan berbasis IP/akun yang lebih matang.
- Belum tersedia MFA, pemulihan password, verifikasi email, dan notifikasi.
- Aplikasi lokal menggunakan HTTP. Deployment publik memerlukan HTTPS, reverse proxy, konfigurasi host tepercaya, backup, dan monitoring.
- SQLite sesuai untuk praktikum sederhana. Beban pengguna lebih besar dapat menggunakan database server dengan pengaturan akses terpisah.
- Belum dilakukan vulnerability scanning dalam dokumen ini. Jika tersedia, mahasiswa dapat menjalankan `docker scout cves toko-kue:1.0` atau `trivy image toko-kue:1.0`, lalu melaporkan hasil aktual. Jangan menulis hasil scan jika belum dijalankan.
- Kontrol keamanan yang dibuat merupakan hardening dasar untuk tugas, bukan sertifikasi keamanan atau jaminan bebas kerentanan.
