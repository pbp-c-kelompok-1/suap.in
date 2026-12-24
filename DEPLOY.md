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
- PWS **tidak** menjalankan `collectstatic`, dan tidak membaca Procfile.

### Berkas statis dan kompresi

Karena PWS tidak pernah menjalankan `collectstatic`, dulu `STATIC_ROOT` selalu
kosong dan WhiteNoise menyajikan dari finders. Finders tidak punya versi `.gz`,
jadi semua berkas statis terkirim mentah. Diukur di produksi: `tokens.css`
1.478 byte dikirim utuh 1.478 byte, tanpa `Content-Encoding`.

Diuji dengan gunicorn lokal:

| finders | STATIC_ROOT | hasil |
|---|---|---|
| ON | kosong | 1.478 byte, tanpa kompresi |
| ON | terisi | 1.478 byte, tanpa kompresi |
| OFF | terisi | **667 byte, `Content-Encoding: gzip`** |

Finders tidak bisa menyala bersamaan dengan kompresi: WhiteNoise menimpa entri
dari `STATIC_ROOT` dengan entri finders, dan entri finders tidak punya `.gz`.

Penanganannya ada di dua tempat:

1. **`deploy.yml` menjalankan `collectstatic`** lalu meng-commit `staticfiles/`
   ke commit deploy saja, tepat sebelum push ke PWS. Hasilnya tidak pernah
   masuk ke GitHub, jadi keluaran build tidak menumpuk di repo.
2. **`settings.py` memilih sendiri.** `WHITENOISE_USE_FINDERS` tidak lagi
   disetel manual, tapi dihitung dari apakah `STATIC_ROOT` terisi. Kalau
   terisi, kompresi menyala. Kalau kosong (misalnya ada yang `git push pws`
   langsung dari laptop), finders menyala dan situsnya tetap utuh, cuma tanpa
   kompresi.

Jangan ganti itu jadi nilai tetap. Nilai tetap `True` berarti kompresi tidak
pernah menyala; nilai tetap `False` berarti satu push manual membuat seluruh
CSS dan JS jadi 404.

Kalau push ke PWS manual dan mau tetap dapat kompresi, jalankan dulu:

```
python manage.py collectstatic --noinput
git add -f staticfiles && git commit -m "chore(deploy): berkas statis"
git push --force pws HEAD:master
```

Commit itu jangan di-push ke GitHub.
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
