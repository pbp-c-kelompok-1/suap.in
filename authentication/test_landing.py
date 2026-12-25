import re
from pathlib import Path

from django.contrib.auth.models import User
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

# Akar repo, dihitung dari berkas ini, supaya tes yang membaca template dan
# CSS tidak bergantung pada direktori kerja saat dijalankan.
BASIS = Path(__file__).resolve().parent.parent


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


class LogoSatuSumberTests(TestCase):
    """Logo digambar dari satu partial, bukan disalin ke tiap tempat pakai.

    Sebelumnya ada tiga versi berbeda di satu halaman: bilah atas memakai
    huruf i biasa, hero memakai SVG dengan koordinat x dipatok ke lebar
    "Suap." dalam Fredoka, dan kaki halaman hanya memakai tandanya. Koordinat
    yang dipatok itu yang membuat sendoknya terlepas dan muncul celah panjang
    sebelum huruf n begitu fontnya belum termuat.
    """

    def setUp(self):
        self.url = reverse('gamification:dashboard')

    def test_tidak_ada_lagi_wordmark_svg_berkoordinat(self):
        isi = self.client.get(self.url).content.decode()
        self.assertNotIn('sambut-logo', isi)
        self.assertNotIn('sambut-kata">Suap.', isi)

    def test_wordmark_muncul_tiga_kali(self):
        """Bilah atas, hero, dan kaki halaman."""
        isi = self.client.get(self.url).content.decode()
        self.assertEqual(isi.count('class="kata '), 3)

    def test_tanda_dipakai_dua_kali(self):
        isi = self.client.get(self.url).content.decode()
        self.assertEqual(isi.count('class="tanda '), 2)


class BilahAtasTests(TestCase):
    """Bilah atas menyesuaikan keadaan pengguna."""

    def setUp(self):
        self.url = reverse('gamification:dashboard')

    def test_tamu_ditawari_masuk_dan_daftar(self):
        isi = self.client.get(self.url).content.decode()
        self.assertIn(reverse('authentication:login'), isi)
        self.assertIn(reverse('authentication:register'), isi)

    def test_tautan_masuk_benar_ke_halaman_login(self):
        """Tombolnya mengarah ke halaman login, bukan ke dasbor."""
        isi = self.client.get(self.url).content.decode()
        self.assertIn('class="atas-masuk" href="%s"' % reverse('authentication:login'), isi)
        respons = self.client.get(reverse('authentication:login'))
        self.assertEqual(respons.status_code, 200)
        self.assertTemplateUsed(respons, 'authentication/login.html')


class IkonModulTests(TestCase):
    """Tiap modul punya ikon, dipilih dari nama app Django-nya.

    Dipilih dari nama app, bukan dari urutan, supaya ikon dan modul tidak bisa
    jadi berpasangan salah diam-diam kalau daftarnya diubah urutannya.
    """

    fixtures = ['foods.json']

    def test_tiap_modul_punya_ikon(self):
        from authentication.views import _MODUL

        isi = self.client.get(reverse('gamification:dashboard')).content.decode()
        self.assertEqual(isi.count('class="ikon"'), len(_MODUL))
        for m in _MODUL:
            self.assertIn('>%s/</code>' % m['app'], isi)


class HalamanAuthSendiriTests(TestCase):
    """Masuk dan daftar punya kerangkanya sendiri, bukan cangkang dasbor.

    Keluhannya: menekan "Masuk" terasa seperti masuk ke dasbor. Penyebabnya
    halaman-halaman ini memakai base.html apa adanya, jadi ikut membawa
    sidebar berisi menu yang belum boleh dibuka orang yang belum masuk.
    """

    def test_login_tidak_memuat_sidebar(self):
        isi = self.client.get('/auth/login/').content.decode()
        self.assertNotIn('data-nav="misi"', isi)
        self.assertNotIn('Navigasi utama', isi)

    def test_register_tidak_memuat_sidebar(self):
        isi = self.client.get('/auth/register/').content.decode()
        self.assertNotIn('data-nav="misi"', isi)
        self.assertNotIn('Navigasi utama', isi)

    def test_semua_halaman_auth_memakai_kerangka_auth(self):
        for nama in ('login', 'register', 'forgot_password'):
            berkas = BASIS / 'authentication' / 'templates' / 'authentication' / f'{nama}.html'
            self.assertIn(
                "{% extends 'base_auth.html' %}",
                berkas.read_text(),
                f'{nama}.html harus memakai kerangka auth',
            )

    def test_label_bukan_identifier(self):
        isi = self.client.get('/auth/login/').content.decode()
        self.assertNotIn('Identifier', isi)
        self.assertIn('Username', isi)


class LogoSeluruhAplikasiTests(TestCase):
    """Satu logo, dipakai halaman depan maupun di dalam aplikasi."""

    def test_sidebar_memakai_partial_yang_sama(self):
        berkas = (BASIS / 'challenge' / 'templates' / 'challenge'
                  / 'partials' / 'sidebar.html').read_text()
        self.assertIn("merek/kata.html", berkas)
        self.assertIn("merek/tanda.html", berkas)

    def test_sidebar_tidak_lagi_menulis_huruf_i_biasa(self):
        berkas = (BASIS / 'challenge' / 'templates' / 'challenge'
                  / 'partials' / 'sidebar.html').read_text()
        self.assertNotIn('Suap.<span', berkas)

    def test_css_merek_dipasang_di_kerangka_dasar(self):
        self.assertIn("css/merek.css", (BASIS / 'templates' / 'base.html').read_text())


class VariabelCssTerdefinisiTests(TestCase):
    """Tiap var() yang dipakai landing.css harus punya nilai.

    var() tanpa nilai dan tanpa cadangan membuat seluruh deklarasinya tidak
    sah, dan browser membuangnya tanpa bersuara. Begitulah bilah atas
    tergambar bersudut siku padahal border-radius-nya tertulis.
    """

    def test_setiap_var_tanpa_cadangan_punya_definisi(self):
        css = (BASIS / 'authentication' / 'static' / 'authentication'
               / 'css' / 'landing.css').read_text()
        token = (BASIS / 'challenge' / 'static' / 'challenge'
                 / 'css' / 'tokens.css').read_text()
        # Sebagian variabel diisi per elemen lewat atribut style di template,
        # bukan di berkas CSS, jadi templatenya ikut dibaca.
        html = (BASIS / 'authentication' / 'templates' / 'authentication'
                / 'landing.html').read_text()
        didefinisikan = set(re.findall(r'(--[\w-]+)\s*:', css + token + html))
        dipakai = set(re.findall(r'var\((--[\w-]+)\s*\)', css))
        kurang = sorted(dipakai - didefinisikan)
        self.assertEqual(kurang, [], f'var() tanpa nilai dan tanpa cadangan: {kurang}')


class AngkaCssBulatTests(TestCase):
    """Nilai yang masuk ke custom property CSS harus bilangan bulat.

    Dengan LANGUAGE_CODE 'id' Django menulis pecahan memakai koma, dan
    "--l:92,7%" bukan CSS yang sah.
    """

    def test_persen_lokal_tidak_berkoma(self):
        isi = self.client.get('/').content.decode()
        for nilai in re.findall(r'--l:([^;"]+)', isi):
            self.assertNotIn(',', nilai, f'nilai --l berkoma: {nilai}')


class TagSvgTertutupTests(TestCase):
    """Tag di dalam SVG tidak boleh dipotong di antara "/" dan ">".

    Parser HTML tidak menganggap tag seperti itu tertutup, jadi elemen
    sesudahnya menjadi anaknya. Anak di dalam <rect> tidak pernah digambar,
    dan itu membuat mangkuk sendok di wordmark hilang tanpa pesan error apa
    pun: bentuknya cuma terbaca sebagai garis miring.
    """

    BERKAS = ('merek/kata.html', 'merek/tanda.html')

    def test_tidak_ada_tag_terpotong(self):
        for nama in self.BERKAS:
            isi = (BASIS / 'templates' / nama).read_text()
            self.assertIsNone(
                re.search(r'/\s*\n\s*>', isi),
                f'{nama}: ada "/" yang dipisahkan baris baru dari ">"',
            )

    def test_mangkuk_sendok_ada_di_halaman(self):
        isi = self.client.get('/').content.decode()
        # Jari-jari ini hanya dipakai mangkuk sendok di wordmark, jadi
        # menghitungnya tidak ikut mencacah motif latar yang juga memakai
        # <ellipse>. Tiga wordmark: bilah atas, hero, dan kaki halaman.
        self.assertEqual(isi.count('rx="5.4"'), 3, 'jumlah mangkuk tidak sesuai')
        # Mangkuknya harus bersaudara dengan gagangnya, bukan anaknya.
        self.assertIn('rx="1.6" /><ellipse', isi)


class AdeganLayarTegakTests(TestCase):
    """Panggung 3D jalan di semua lebar, dengan angka per bentuk layar."""

    def test_panggung_tidak_dibatasi_lebar_minimum(self):
        js = (BASIS / 'authentication' / 'static' / 'authentication'
              / 'js' / 'landing.js').read_text()
        self.assertNotIn('if (!cukupLebar.matches || hematGerak.matches', js)

    def test_ada_tiga_susunan_adegan(self):
        js = (BASIS / 'authentication' / 'static' / 'authentication'
              / 'js' / 'landing.js').read_text()
        for kunci in ('pZ:', 'pSkala:', 'pY:', 'hZ:', 'hY:', 'hSkala:'):
            self.assertEqual(js.count(kunci), 3, f'{kunci} harus ada di tiga susunan')


class LompatanTautanTests(TestCase):
    """Lompatan dari tautan menu harus berhenti di bawah bilah atas."""

    def test_scroll_margin_dipasang(self):
        css = (BASIS / 'authentication' / 'static' / 'authentication'
               / 'css' / 'landing.css').read_text()
        cocok = re.search(r'scroll-margin-top:\s*([^;}]+)', css)
        self.assertIsNotNone(cocok, 'scroll-margin-top tidak dipasang')
        self.assertIn('--tinggi-atas', cocok.group(1))


class LetakBabakTests(TestCase):
    """Keterangan babak bernomor di kolom kiri, babak awal di tengah.

    Aturan sebelumnya ditulis sebagai ".babak:not(:first-child) .babak-teks",
    padahal .babak-teks justru induk dari .babak. Selektor keturunan itu tidak
    pernah cocok dengan apa pun, jadi aturannya mati tanpa pesan apa pun dan
    semua keterangan kembali ke tengah.
    """

    def _css(self):
        return (BASIS / 'authentication' / 'static' / 'authentication'
                / 'css' / 'landing.css').read_text()

    def test_memakai_selektor_anak_bukan_keturunan(self):
        css = self._css()
        self.assertIn('.babak-teks>.babak{', css)
        self.assertNotIn('.babak:not(:first-child) .babak-teks', css)

    def test_babak_awal_dibedakan(self):
        css = self._css()
        self.assertIn('.babak-teks>.babak-awal{', css)

    def test_babak_awal_ada_di_markup(self):
        isi = self.client.get('/').content.decode()
        self.assertIn('class="babak babak-awal"', isi)


class SatuCallbackGarisWaktuTests(TestCase):
    """Garis waktu hanya boleh punya satu onUpdate.

    tl.eventCallback menyimpan satu callback per peristiwa: memanggilnya lagi
    dengan 'onUpdate' menimpa yang sebelumnya, bukan menambahkannya. Menambah
    callback kedua diam-diam mematikan yang pertama, dan di sini yang pertama
    itu yang mengatur muncul atau tidaknya ponsel.
    """

    def _js(self):
        return (BASIS / 'authentication' / 'static' / 'authentication'
                / 'js' / 'landing.js').read_text()

    def test_hanya_satu_onupdate(self):
        self.assertEqual(self._js().count("eventCallback('onUpdate'"), 1)

    def test_callback_mengurus_ponsel_dan_takarir(self):
        js = self._js()
        blok = js.split("eventCallback('onUpdate'")[1][:600]
        self.assertIn('ponselLuar.visible', blok)
        self.assertIn('visibility', blok)


class TakarirTidakSamarTests(TestCase):
    """Takarir tidak boleh tergambar di opasitas samar.

    Animasinya discrub, jadi tiap pita opasitas punya posisi gulir yang
    membekukannya di sana. Teks di opasitas rendah di atas foto piring terbaca
    sebagai noda, bukan sebagai teks yang sedang pergi, jadi di bawah ambang
    takarirnya disembunyikan betulan.
    """

    def test_ambang_cukup_tinggi(self):
        js = (BASIS / 'authentication' / 'static' / 'authentication'
              / 'js' / 'landing.js').read_text()
        cocok = re.search(r'AMBANG_TAMPAK\s*=\s*([\d.]+)', js)
        self.assertIsNotNone(cocok, 'ambang tidak ada')
        self.assertGreaterEqual(float(cocok.group(1)), 0.6)

    def test_serah_terima_tetap_pas(self):
        """Pergi harus habis tepat saat yang berikutnya datang."""
        js = (BASIS / 'authentication' / 'static' / 'authentication'
              / 'js' / 'landing.js').read_text()
        self.assertIn('(i + 1) - 0.02 - PERGI', js)
        datang = float(re.search(r'DATANG\s*=\s*([\d.]+)', js).group(1))
        pergi = float(re.search(r'PERGI\s*=\s*([\d.]+)', js).group(1))
        # Fade yang panjang memperlebar pita samar; ini batas atasnya.
        self.assertLessEqual(pergi, 0.08)
        self.assertLessEqual(datang, 0.10)


class BilahMenyingkirTests(TestCase):
    """Bilah atas menyingkir saat menggulir turun.

    Bilahnya mengambang di atas isi halaman. Di section "Semua ini sudah ada
    angkanya" jarak judul ke bilah cuma 10 piksel saat section itu pas di
    atas, jadi menggulir sedikit saja sudah menyembunyikan judulnya.
    """

    def test_kelas_ada_di_js_dan_css(self):
        js = (BASIS / 'authentication' / 'static' / 'authentication'
              / 'js' / 'landing.js').read_text()
        css = (BASIS / 'authentication' / 'static' / 'authentication'
               / 'css' / 'landing.css').read_text()
        self.assertIn("classList.toggle('atas-pergi'", js)
        self.assertIn('.atas.atas-pergi{', css)

    def test_selalu_tampak_di_bagian_atas(self):
        js = (BASIS / 'authentication' / 'static' / 'authentication'
              / 'js' / 'landing.js').read_text()
        self.assertIn('SELALU_TAMPAK', js)

    def test_gerak_hemat_tetap_menyingkirkan_bilah(self):
        """Yang dimatikan transisinya, bukan menyingkirnya."""
        css = (BASIS / 'authentication' / 'static' / 'authentication'
               / 'css' / 'landing.css').read_text()
        # Ada lebih dari satu blok prefers-reduced-motion di berkas ini, jadi
        # yang dicari blok yang menyebut .atas, bukan yang pertama ketemu.
        cocok = re.search(
            r'@media \(prefers-reduced-motion:reduce\)\{\s*\.atas\{([^}]*)\}', css)
        self.assertIsNotNone(cocok, 'blok gerak hemat untuk .atas tidak ada')
        self.assertIn('transition:none', cocok.group(1))
        self.assertNotIn('atas-pergi', cocok.group(1))

    def test_latar_bilah_cukup_pekat(self):
        """Terlalu tembus, dan teks yang lewat di belakangnya ikut terbaca."""
        css = (BASIS / 'authentication' / 'static' / 'authentication'
               / 'css' / 'landing.css').read_text()
        blok = css.split('.atas{')[1][:400]
        cocok = re.search(r'background:color-mix\(in srgb,var\(--surface\) (\d+)%', blok)
        self.assertIsNotNone(cocok)
        self.assertGreaterEqual(int(cocok.group(1)), 92)


class PanggungTidakMenindihTakarirTests(TestCase):
    """Di layar tegak piringnya berhenti di atas takarir, bukan di belakangnya.

    Terukur sebelumnya di 390x844 tepi bawah piring jatuh di y=647 sedangkan
    takarirnya mulai di y=626. Piring dan ponsel beda jaraknya ke kamera, jadi
    keduanya tidak bisa diangkat dengan satu angka yang sama.
    """

    def test_layar_tegak_mengangkat_piring_dan_ponsel(self):
        js = (BASIS / 'authentication' / 'static' / 'authentication'
              / 'js' / 'landing.js').read_text()
        blok = js.split('const A = sempit')[1][:320]
        tegak = re.findall(r'pY: (-?[\d.]+)', blok)
        hy = re.findall(r'hY: (-?[\d.]+)', blok)
        self.assertEqual(len(tegak), 3, 'harus tetap tiga susunan')
        # Pengangkatannya tidak lagi di sini, lihat AngkatAdeganDihitungTests.
        # Yang dijaga: kedua susunan tegak memakai dasar yang sama, supaya
        # tidak ada lagi angka hasil menyelesaikan satu ukuran layar saja.
        self.assertEqual(tegak[0], tegak[1], 'dua susunan tegak harus sedasar')
        self.assertEqual(hy[0], hy[1], 'dua susunan tegak harus sedasar')
        self.assertNotEqual(tegak[0], tegak[2], 'layar lebar punya dasar sendiri')


class SatuCangkangHalamanTests(TestCase):
    """Tidak boleh ada cangkang HTML kedua di samping base.html.

    base_challenge.html dulu salinan dari base.html yang lalu berbeda jalan.
    Yang tertinggal di salinannya antara lain merek.css, dan itu sebabnya logo
    di sidebar tergambar sebagai sendok raksasa: partial logonya ada, aturan
    ukurannya tidak ikut. Halaman masuk dan daftar dulu rusak karena hal yang
    sama persis.
    """

    def test_tidak_ada_base_challenge(self):
        self.assertFalse(
            (BASIS / 'challenge' / 'templates' / 'challenge'
             / 'base_challenge.html').exists(),
            'cangkang kedua muncul lagi',
        )

    def test_hanya_base_dan_base_auth_yang_punya_doctype(self):
        """Cangkang sah: base.html, base_auth.html, landing, dan coming_soon."""
        boleh = {'base.html', 'base_auth.html', 'landing.html', 'coming_soon.html'}
        nakal = []
        for berkas in BASIS.rglob('*.html'):
            if 'env' in berkas.parts or 'staticfiles' in berkas.parts:
                continue
            if berkas.name in boleh:
                continue
            if '<!DOCTYPE' in berkas.read_text()[:400]:
                nakal.append(berkas.name)
        self.assertEqual(nakal, [], f'cangkang tak terdaftar: {nakal}')


class BarAkunDiSemuaHalamanTests(TestCase):
    """Jalan keluar harus ada di tiap halaman, bukan dicari antar halaman."""

    def setUp(self):
        from django.contrib.auth import get_user_model
        U = get_user_model()
        self.orang = U.objects.create_user(username='uji_bar', password='rahasia-uji-2026')
        self.client.force_login(self.orang)

    def test_bar_disisipkan_sekali_di_cangkang(self):
        isi = (BASIS / 'templates' / 'base.html').read_text()
        self.assertEqual(isi.count("partials/auth_status.html"), 1)

    def test_halaman_tidak_menyisipkan_sendiri(self):
        """Kalau halaman menyisipkannya lagi, barnya tergambar dua kali."""
        ganda = []
        for berkas in BASIS.rglob('*.html'):
            if 'env' in berkas.parts or berkas.name == 'base.html':
                continue
            if 'auth_status.html' in berkas.read_text():
                ganda.append(berkas.name)
        self.assertEqual(ganda, [], f'masih menyisipkan sendiri: {ganda}')

    def test_halaman_punya_satu_bar_dan_satu_tombol_keluar(self):
        for jalan in ('/', '/challenge/', '/social/friends/', '/story/'):
            with self.subTest(jalan=jalan):
                isi = self.client.get(jalan).content.decode()
                self.assertEqual(isi.count('class="bar-akun"'), 1)
                self.assertEqual(isi.count('id="userMenuBtn"'), 1)
                # Satu tombol. Atributnya muncul sekali lagi di skrip
                # base.html yang mengikatnya, jadi yang dihitung elemennya.
                self.assertEqual(isi.count('<button type="button" data-theme-btn'), 1)

    def test_tombol_tema_tidak_lagi_di_sidebar(self):
        isi = (BASIS / 'challenge' / 'templates' / 'challenge' / 'partials'
               / 'sidebar.html').read_text()
        self.assertNotIn('data-theme-btn', isi)

    def test_tombol_tema_ada_di_kartu_akun(self):
        isi = (BASIS / 'templates' / 'partials' / 'auth_status.html').read_text()
        self.assertIn('data-theme-btn', isi)
        # Yang belum masuk juga tetap bisa memilih tampilan.
        self.assertEqual(isi.count('data-theme-btn'), 2)


class TransisiPiringTenangTests(SimpleTestCase):
    """Pergantian piring di bagian angka.

    Dulu seluruh figure diputar 150 derajat tiap kali piringnya berganti.
    figcaption ada di dalam figure, jadi nama makanannya ikut berputar. Tes
    ini menolak putaran itu kembali ke transisinya.
    """

    def setUp(self):
        self.css = (BASIS / 'authentication/static/authentication/css/landing.css').read_text()
        self.js = (BASIS / 'authentication/static/authentication/js/landing.js').read_text()

    def test_transisi_kartu_tidak_memutar(self):
        blok = re.search(r'\.piring-kartu\{(.*?)\}', self.css, re.S).group(1)
        self.assertIn('translateX', blok)
        self.assertNotIn('rotate', blok)

    def test_tidak_ada_lagi_variabel_putar(self):
        self.assertNotIn('--putar', self.css)

    def test_geseran_dipendekkan(self):
        for arah in ('maju', 'mundur'):
            with self.subTest(arah=arah):
                self.assertIn('[data-arah="%s"] .piring-kartu{--geser:' % arah, self.css)
        self.assertNotIn('--geser:-62%', self.css)

    def test_putaran_gulir_ditenangkan(self):
        laju = float(re.search(r'sudut \+= geser \* ([\d.]+);', self.js).group(1))
        self.assertLessEqual(laju, 0.15, 'putaran per piksel terlalu cepat')

    def test_piring_masuk_disetel_ke_sudut_berlaku(self):
        # Tanpa ini frame pertama piring baru memakai sisa transform lama.
        self.assertIn('const gambarBaru = kartu[ke].querySelector', self.js)


class AngkatAdeganDihitungTests(SimpleTestCase):
    """Piring tidak boleh tertindih takarir di ukuran layar mana pun.

    Angkanya dulu dipatok, hasil menyelesaikan dua ukuran tertentu, jadi
    meleset di ukuran lain. Sekarang diukur saat jalan.
    """

    def setUp(self):
        self.js = (BASIS / 'authentication/static/authentication/js/landing.js').read_text()

    def test_ada_fungsi_pengangkat(self):
        self.assertIn('function pasangAngkat()', self.js)

    def test_mengukur_takarir_sungguhan(self):
        blok = self.js.split('function pasangAngkat()')[1][:1400]
        self.assertIn("getElementById('babakTeks')", blok)
        self.assertIn('getBoundingClientRect().top', blok)

    def test_piring_dan_ponsel_punya_pengangkat_sendiri(self):
        # Jarak keduanya ke kamera berbeda, jadi satu nilai dunia yang sama
        # memindahkan ponselnya lebih jauh di layar.
        self.assertIn('angkatPiring.add', self.js.replace('angkatPiring.add(grupPiring)', 'angkatPiring.add'))
        self.assertIn('angkatPonsel.add(ponselLuar)', self.js)

    def test_dijalankan_ulang_saat_ukuran_berubah(self):
        blok = next(b for b in re.findall(r"addEventListener\('resize', \(\) => \{(.*?)\}\);", self.js, re.S)
                    if 'pasangAngkat()' in b)
        self.assertLess(blok.index('pasangKamera()'), blok.index('pasangAngkat()'),
                        'pasangAngkat membaca jarak kamera, jadi harus sesudah pasangKamera')

    def test_ditahan_supaya_ponsel_tidak_masuk_balik_bilah(self):
        blok = self.js.split('function pasangAngkat()')[1][:1400]
        self.assertIn('Math.min(naik', blok)
