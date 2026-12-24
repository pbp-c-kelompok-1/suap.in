# PWS TIDAK membaca berkas ini. Perintah yang benar-benar dijalankan container
# PWS, dibaca dari /proc/1/cmdline:
#
#   gunicorn --bind 0.0.0.0:80 --workers 2 suap_in.wsgi:application
#
# PWS menjalankan `manage.py migrate` sendiri sebelum gunicorn, tapi tidak
# pernah menjalankan `collectstatic`.
#
# Penyetelan gunicorn sengaja TIDAK ditulis di sini. Flag di baris perintah
# menang atas variabel GUNICORN_CMD_ARGS, jadi menulisnya di dua tempat membuat
# nilai di Environs diam-diam tidak terpakai. Satu-satunya tempat menyetel
# gunicorn adalah GUNICORN_CMD_ARGS; nilai yang dipakai ada di .env.example dan
# penjelasannya di DEPLOY.md.
release: python manage.py migrate --noinput && python manage.py collectstatic --noinput
web: gunicorn suap_in.wsgi:application --bind 0.0.0.0:$PORT
