# CATATAN: PWS TIDAK memakai berkas ini.
#
# Perintah yang benar-benar dijalankan container PWS (dibaca dari /proc/1/cmdline):
#   /usr/local/bin/python3.13 /usr/local/bin/gunicorn \
#     --bind 0.0.0.0:80 --workers 2 suap_in.wsgi:application
#
# PWS juga menjalankan `manage.py migrate` sendiri sebelum gunicorn, tapi tidak
# pernah menjalankan `collectstatic`.
#
# Satu-satunya cara menyetel gunicorn di PWS adalah variabel GUNICORN_CMD_ARGS di
# halaman Environs. Perhatikan: argv PWS menang atas GUNICORN_CMD_ARGS, jadi
# --workers di sana tidak berpengaruh; flag lain berlaku.
#
# Baris di bawah dipakai untuk menjalankan secara lokal atau di platform lain.
web: python manage.py collectstatic --noinput && gunicorn suap_in.wsgi --bind 0.0.0.0:${PORT:-8000} --worker-class gthread --workers 2 --threads 4 --timeout 60 --graceful-timeout 30 --preload --max-requests 2000 --max-requests-jitter 200
