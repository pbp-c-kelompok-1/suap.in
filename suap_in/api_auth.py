"""Autentikasi API (Django REST Framework) untuk aplikasi mobile Flutter.

Dipasang sebagai autentikasi bawaan semua endpoint DRF lewat REST_FRAMEWORK di settings.py.
"""
from rest_framework.authentication import SessionAuthentication


class MobileSessionAuthentication(SessionAuthentication):
    """Login lewat session cookie (sama dengan situs web), TANPA cek token CSRF.

    Aplikasi Flutter (pbp_django_auth / CookieRequest) mengirim cookie `sessionid` setelah login,
    tetapi tidak mengirim token CSRF seperti form HTML. SessionAuthentication bawaan DRF akan
    menolak setiap POST dari user yang sudah login (403 "CSRF Failed"), jadi pengecekan CSRF
    dimatikan HANYA untuk endpoint DRF. Halaman web biasa (views.py) tetap memakai CSRF.

    Kenapa tetap aman: cookie session Django memakai SameSite=Lax, sehingga browser tidak
    mengirim cookie itu dalam POST yang datang dari situs lain (inti serangan CSRF).
    """

    def enforce_csrf(self, request):
        return  # sengaja tidak melakukan apa-apa
