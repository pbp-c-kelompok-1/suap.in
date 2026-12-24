# Catatan deploy PWS

Hasil penelusuran langsung di container produksi, 24 Desember 2026. Semua angka
dibaca dari container, bukan dari dokumentasi.

## Batas resource

```
/sys/fs/cgroup/memory.max   = 256000000  (244 MiB)
```

Pemakaian memori yang terukur:

| Keadaan | memory.current | memory.peak |
|---|---|---|
| Sebelum perbaikan, idle | 165 MiB | 168 MiB |
| Sesudah perbaikan, idle | 89 MiB | 91 MiB |
| Sesudah perbaikan, setelah 1.100 request (sampai 25 bersamaan) | - | 126 MiB |

`memory.events` tetap `oom_kill 0` dan `max 0` selama uji beban.

## Yang PWS lakukan dan tidak lakukan

PWS **tidak membaca Procfile**. Perintah yang dijalankan container, dibaca dari
`/proc/1/cmdline`:

```
/usr/local/bin/python3.13 /usr/local/bin/gunicorn --bind 0.0.0.0:80 --workers 2 suap_in.wsgi:application
```

- PWS menjalankan `manage.py migrate` otomatis sebelum gunicorn.
- PWS **tidak** menjalankan `collectstatic`. `staticfiles/` ada di `.gitignore`,
  jadi `STATIC_ROOT` di container selalu kosong dan log memuat
  `UserWarning: No directory at: /app/staticfiles/`. Karena itu
  `WHITENOISE_USE_FINDERS` harus tetap `True`; mematikannya membuat seluruh CSS
  dan JS jadi 404.
- Menyetel gunicorn hanya bisa lewat `GUNICORN_CMD_ARGS` di halaman Environs.
  argv milik PWS menang atas variabel itu, jadi `--workers` di sana tidak
  berpengaruh. Flag lain (`--threads`, `--timeout`, `--preload`,
  `--max-requests`) berlaku.
- Dokumentasi PWS melarang `package.json` dan `package-lock.json` ada di repo.
  Artinya tidak boleh ada npm, Vite, atau bundler apa pun. Library frontend
  harus di-vendor sebagai berkas statis yang di-commit.

## Variabel lingkungan yang wajib benar

| Variabel | Nilai | Kenapa |
|---|---|---|
| `DEBUG` | `False` | Dengan `True`, Django menyimpan setiap query SQL di `connection.queries` selama proses hidup. Memori naik terus. Juga membocorkan URLconf dan traceback ke pengunjung. |
| `SECRET_KEY` | acak, 50 karakter | Pernah berisi `your-secret-key-here`, nilai yang sama dengan `.env.example` yang publik. Session dan token reset bisa dipalsukan siapa pun. |
| `GUNICORN_CMD_ARGS` | lihat di atas | Tanpa `--preload`, setiap restart worker mengulang import Django dan aplikasi berhenti melayani selama beberapa detik. |

`settings.py` menolak jalan kalau `DEBUG=False` tapi `SECRET_KEY` masih nilai
contoh, supaya kesalahan ini tidak terulang diam-diam.

## Neon Postgres

`DATABASE_URL` menunjuk endpoint `-pooler`, yang memakai PgBouncer transaction
pooling. Di mode itu server-side cursor Django tidak bertahan antar statement,
dan log produksi memuat:

```
psycopg2.errors.InvalidCursorName: cursor "_django_curs_..." does not exist
```

Error ini muncul saat merender form dengan `ModelChoiceField`. `settings.py`
sekarang memasang `DISABLE_SERVER_SIDE_CURSORS: True` untuk semua koneksi
Postgres.

## Deploy

`git push pws master`, atau push ke `origin/master` yang memicu workflow
`Push to PWS`. Workflow itu sebelumnya tidak pernah berjalan karena secret
`PWS_URL` belum diisi; sekarang sudah.

Password git PWS hanya ditampilkan sekali. Kalau di-regenerate di halaman
Settings, password lama semua anggota langsung tidak berlaku dan masing-masing
perlu menyalin yang baru.
