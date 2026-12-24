from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse


class LandingPageTests(TestCase):
    """`/` menyajikan halaman berbeda untuk tamu dan untuk yang sudah login.

    Sebelumnya tamu selalu mendapat template dashboard dengan konteks kosong,
    jadi yang terlihat kerangka dashboard tanpa isi.
    """

    def setUp(self):
        self.url = reverse('gamification:dashboard')

    def test_tamu_mendapat_landing(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'authentication/landing.html')

    def test_user_login_tetap_mendapat_dashboard(self):
        User.objects.create_user(username='uji_landing', password='kata-sandi-uji-0001')
        self.client.login(username='uji_landing', password='kata-sandi-uji-0001')
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'gamification/dashboard.html')

    def test_landing_menautkan_daftar_dan_masuk(self):
        response = self.client.get(self.url)
        isi = response.content.decode()
        self.assertIn(reverse('authentication:register'), isi)
        self.assertIn(reverse('authentication:login'), isi)

    def test_landing_tidak_memuat_sidebar_dashboard(self):
        """Landing page punya kerangka sendiri, bukan base.html bersidebar."""
        response = self.client.get(self.url)
        self.assertNotContains(response, 'class="side"')
