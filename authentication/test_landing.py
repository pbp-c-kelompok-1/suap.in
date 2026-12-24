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


class RentangEmisiTests(TestCase):
    """Bagian "Jaraknya sejauh ini" membaca sebarannya dari basis data.

    Fixture yang sama dipakai tes lain, jadi angkanya di sini angka sungguhan,
    bukan data khusus tes.
    """

    fixtures = ['foods.json']

    def setUp(self):
        self.url = reverse('gamification:dashboard')

    def test_lebar_batang_bilangan_bulat(self):
        """Lebar batang tidak boleh pecahan.

        LANGUAGE_CODE proyek ini 'id', jadi Django menulis pecahan dengan
        koma. "--lebar:4,6%" bukan CSS yang sah: browser membuang seluruh
        aturan itu, lebar batangnya kembali ke otomatis, dan semuanya
        tergambar penuh. Grafiknya tetap muncul, tapi isinya bohong, dan
        tidak ada yang error. Itu sebabnya ini diuji.
        """
        from authentication.views import _rentang_emisi

        rentang = _rentang_emisi()
        self.assertIsNotNone(rentang)
        for baris in rentang['bawah'] + rentang['atas']:
            self.assertIsInstance(baris['lebar'], int, baris['nama'])
            self.assertGreaterEqual(baris['lebar'], 0)
            self.assertLessEqual(baris['lebar'], 100)

    def test_lebar_tidak_dilokalkan_di_halaman(self):
        isi = self.client.get(self.url).content.decode()
        self.assertIn('--lebar:', isi)
        for potong in isi.split('--lebar:')[1:]:
            nilai = potong.split('%')[0]
            self.assertNotIn(',', nilai, f'lebar batang dilokalkan: {nilai}')

    def test_yang_terberat_memenuhi_batang(self):
        from authentication.views import _rentang_emisi

        rentang = _rentang_emisi()
        self.assertEqual(rentang['atas'][0]['lebar'], 100)
        self.assertLess(rentang['bawah'][0]['lebar'], rentang['atas'][0]['lebar'])

    def test_angka_ditulis_cara_indonesia(self):
        from authentication.views import _angka_id

        self.assertEqual(_angka_id(3150), '3.150')
        self.assertEqual(_angka_id(0.3, 1), '0,3')
        self.assertEqual(_angka_id(10500), '10.500')


class SaranPiringTests(TestCase):
    """Kalimat saran disusun di view, bukan di dua tempat terpisah.

    Template dan adegan 3D sama-sama memakainya. Waktu kalimatnya masih
    disusun sendiri-sendiri, adegan 3D memanggil .split() pada objek saran
    dan seluruh gelung gambarnya berhenti tiap bingkai.
    """

    fixtures = ['foods.json']

    def test_saran_berupa_kalimat_siap_pakai(self):
        from authentication.views import _susun_piring_depan

        piring = _susun_piring_depan()
        self.assertTrue(piring)
        for p in piring:
            self.assertIsInstance(p['saran_teks'], str, p['berkas'])
            if p['saran']:
                self.assertIn('hemat', p['saran_teks'])
                self.assertIn(str(p['saran']['hemat']), p['saran_teks'])

    def test_tiap_baris_punya_nama_dan_gram(self):
        from authentication.views import _susun_piring_depan

        for p in _susun_piring_depan():
            for baris in p['item']:
                self.assertIn('nama', baris)
                self.assertIn('gram', baris)
                self.assertGreater(baris['gram'], 0)
