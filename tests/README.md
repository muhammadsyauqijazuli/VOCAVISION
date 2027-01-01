# Pengujian integrasi VOCAVISION

Jalankan dari root proyek dengan Python pada lingkungan backend yang sudah memiliki `pytest` dan dependensi proyek.

```powershell
& .\backend\.venv\venv312\Scripts\python.exe tests/run_integration.py --disable-warnings --tb=short
```

Runner membuat MySQL sementara di port lokal acak dan menghapusnya setelah pengujian. Build Next menggunakan salinan sumber dan backend Flask sementara. Data dan server aplikasi yang sedang berjalan tidak digunakan. MySQL Laragon dideteksi otomatis. Atur `MYSQLD_EXE` jika lokasinya berbeda. Atur `NODE_EXE` untuk memakai Node selain versi lokal di `.runtime`.

Untuk pengujian backend saja, tambahkan `-k 'not next and not role_pages and not sign_in'`.

Pengujian mencakup autentikasi, hak akses, pengguna, siswa, prediksi dan SHAP, dataset CSV/XLSX, intervensi, notifikasi, ekspor PDF/Excel, Socket.IO, API Next, serta respons halaman tiap peran. Pengujian HTTP halaman belum memeriksa tampilan visual atau interaksi JavaScript di browser.

Beberapa pemeriksaan pembatasan data orang tua saat ini gagal. Periksa hasil pengujian sebelum merilis perubahan akses data.
