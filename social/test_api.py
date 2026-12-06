# =====================================================================================
# TEST API Django REST Framework modul Social (dipakai aplikasi mobile Flutter).
#
# Jalankan: python manage.py test social.test_api
# APIClient = "aplikasi palsu" dari DRF untuk mengirim request JSON ke endpoint.
# Pola tiap test tetap Arrange -> Act -> Assert (lihat penjelasan di tests.py).
# =====================================================================================
import base64
import io
import shutil
import tempfile
from datetime import timedelta

from django.contrib.auth.models import User
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image
from rest_framework.test import APIClient

from scanner.models import FoodLog

from .models import CampusMembership, Canteen, CommunityPost, Friendship, University
from .tests import scan

API_MEDIA = tempfile.mkdtemp()   # folder foto sementara khusus test API


def photo_b64(size=(1600, 1200), data_url=True):
    """Foto JPEG palsu dalam bentuk base64, seperti yang dikirim aplikasi Flutter."""
    buf = io.BytesIO()
    Image.new('RGB', size, 'orange').save(buf, format='JPEG')
    encoded = base64.b64encode(buf.getvalue()).decode()
    return 'data:image/jpeg;base64,' + encoded if data_url else encoded


class ApiTestCase(TestCase):
    """Data dasar yang dipakai semua test API: 3 user, 2 kampus."""

    def setUp(self):
        cache.clear()  # kuota rate limit mulai dari nol
        self.client = APIClient()
        self.ui = University.objects.create(name='Universitas Indonesia', short_name='UI', city='Depok')
        self.itb = University.objects.create(name='Institut Teknologi Bandung', short_name='ITB', city='Bandung')
        self.iqbal = User.objects.create_user('iqbal', password='pass12345x')
        self.nami = User.objects.create_user('nami', password='pass12345x')
        self.acan = User.objects.create_user('acan', password='pass12345x')

    # Helper: GET / POST lalu kembalikan (status, json).
    def get(self, name, params=None, args=None):
        res = self.client.get(reverse(f'social:{name}', args=args), params or {})
        return res.status_code, res.json()

    def post(self, name, data=None, args=None):
        res = self.client.post(reverse(f'social:{name}', args=args), data or {}, format='json')
        return res.status_code, res.json()


class LeaderboardApiTests(ApiTestCase):
    def test_national_tab_for_guest(self):
        # Arrange: nami 300 g, iqbal 900 g, acan baru 2 scan (belum masuk peringkat).
        scan(self.nami, 300, times=3)
        scan(self.iqbal, 900, times=3)
        scan(self.acan, 100, times=2)
        CampusMembership.objects.create(user=self.nami, university=self.ui)
        # Act
        code, data = self.get('api_leaderboard')
        # Assert: urutan, bentuk JSON, dan tamu tidak punya baris "is_me".
        self.assertEqual(code, 200)
        self.assertEqual(data['tab'], 'national')
        self.assertEqual([(r['pos'], r['username'], r['avg_co2']) for r in data['results']],
                         [(1, 'nami', 300), (2, 'iqbal', 900)])
        self.assertEqual(data['results'][0]['campus'], 'UI')
        self.assertIsNone(data['results'][1]['campus'])
        self.assertEqual(data['min_scans'], 3)
        self.assertEqual([t['key'] for t in data['tabs']], ['friends', 'campus', 'national'])
        self.assertFalse(any(r['is_me'] for r in data['results']))

    def test_reasons_and_my_progress(self):
        # Tamu membuka tab kampus -> reason login; tab aneh -> national.
        self.assertEqual(self.get('api_leaderboard', {'tab': 'campus'})[1]['reason'], 'login')
        self.assertEqual(self.get('api_leaderboard', {'tab': 'galaksi'})[1]['tab'], 'national')
        # Login tanpa kampus & teman.
        self.client.force_authenticate(self.iqbal)
        scan(self.iqbal, 400)
        self.assertEqual(self.get('api_leaderboard', {'tab': 'campus'})[1]['reason'], 'campus')
        data = self.get('api_leaderboard')[1]       # tab nasional: baru 1 scan -> butuh 2 lagi
        self.assertEqual((data['my_scans'], data['scans_needed'], data['results']), (1, 2, []))
        self.assertEqual(self.get('api_leaderboard', {'tab': 'friends'})[1]['reason'], 'no_friends')

    def test_friends_tab_marks_my_row(self):
        Friendship.objects.create(from_user=self.iqbal, to_user=self.nami, status=Friendship.ACCEPTED)
        for user in (self.iqbal, self.nami, self.acan):
            scan(user, 500, times=3)
        self.client.force_authenticate(self.iqbal)
        data = self.get('api_leaderboard', {'tab': 'friends'})[1]
        self.assertEqual({r['username'] for r in data['results']}, {'iqbal', 'nami'})
        self.assertEqual([r['username'] for r in data['results'] if r['is_me']], ['iqbal'])


class CampusApiTests(ApiTestCase):
    def test_campus_war_and_universities(self):
        CampusMembership.objects.create(user=self.iqbal, university=self.ui)
        scan(self.iqbal, 300, times=3)
        code, data = self.get('api_campus_war')
        self.assertEqual(code, 200)
        self.assertIsNone(data['my_campus'])          # tamu
        first, second = data['results']
        self.assertEqual((first['short_name'], first['pos'], first['avg_co2']), ('UI', 1, 300))
        self.assertEqual((second['short_name'], second['pos'], second['avg_co2']), ('ITB', None, None))
        self.client.force_authenticate(self.iqbal)
        self.assertEqual(self.get('api_campus_war')[1]['my_campus']['short_name'], 'UI')
        self.assertEqual([u['short_name'] for u in self.get('api_universities')[1]], ['ITB', 'UI'])

    def test_choose_campus_create_update_and_errors(self):
        self.assertEqual(self.post('api_choose_campus', {'university': self.ui.pk})[0], 403)  # wajib login
        self.client.force_authenticate(self.iqbal)
        code, data = self.post('api_choose_campus', {'university': self.ui.pk})
        self.assertEqual((code, data['message'], data['campus']['short_name']), (200, 'Kampusmu sekarang UI.', 'UI'))
        self.post('api_choose_campus', {'university': self.itb.pk})
        self.assertEqual(CampusMembership.objects.get().university, self.itb)  # update, bukan baris baru
        self.assertEqual(self.post('api_choose_campus', {'university': 999}), (400, {'ok': False, 'message': 'Kampus tidak ditemukan.'}))
        self.assertEqual(self.post('api_choose_campus', {})[1]['message'], 'Pilih kampus dulu.')


class FriendApiTests(ApiTestCase):
    def test_requires_login(self):
        self.assertEqual(self.get('api_friends')[0], 403)
        self.assertEqual(self.post('api_friend_request', {'username': 'nami'})[0], 403)

    def test_full_flow_send_accept_list_unfriend(self):
        # Kirim
        self.client.force_authenticate(self.iqbal)
        code, data = self.post('api_friend_request', {'username': 'nami'})
        self.assertEqual((code, data['ok']), (200, True))
        pending = Friendship.objects.get()
        out = self.get('api_friends')[1]['outgoing']
        self.assertEqual((out[0]['id'], out[0]['user']['username']), (pending.pk, 'nami'))
        # Terima oleh nami
        self.client.force_authenticate(self.nami)
        incoming = self.get('api_friends')[1]['incoming']
        self.assertEqual(incoming[0]['user']['username'], 'iqbal')
        code, data = self.post('api_friend_respond', {'action': 'accept'}, args=[pending.pk])
        self.assertEqual((code, data['message']), (200, 'Kamu sekarang berteman dengan iqbal!'))
        # Daftar teman + pencarian
        friends = self.get('api_friends', {'q': 'a'})[1]
        self.assertEqual([(f['user']['username'], f['xp'], f['friendship_id']) for f in friends['friends']],
                         [('iqbal', 0, pending.pk)])
        self.assertEqual([(r['user']['username'], r['status']) for r in friends['results']],
                         [('acan', 'none'), ('iqbal', 'friends')])
        # Unfriend
        self.assertEqual(self.post('api_friend_delete', args=[pending.pk])[0], 200)
        self.assertFalse(Friendship.objects.exists())

    def test_validation_and_ownership_errors(self):
        self.client.force_authenticate(self.iqbal)
        self.assertEqual(self.post('api_friend_request', {'username': 'hantu'})[1]['message'], 'User "hantu" tidak ditemukan.')
        self.assertEqual(self.post('api_friend_request', {'username': 'iqbal'})[1]['message'],
                         'Kamu tidak bisa menambahkan dirimu sendiri.')
        self.assertEqual(self.post('api_friend_request', {})[1]['message'], 'Username wajib diisi.')
        self.post('api_friend_request', {'username': 'nami'})
        code, data = self.post('api_friend_request', {'username': 'nami'})            # dobel
        self.assertEqual((code, data['ok']), (400, False))
        f = Friendship.objects.get()
        self.assertEqual(self.post('api_friend_respond', {'action': 'accept'}, args=[f.pk])[0], 400)  # pengirim
        self.client.force_authenticate(self.nami)
        self.assertEqual(self.post('api_friend_respond', {'action': 'hapus'}, args=[f.pk])[1]['message'],
                         'Pilihan harus terima atau tolak.')
        self.client.force_authenticate(self.acan)
        self.assertEqual(self.post('api_friend_delete', args=[f.pk])[0], 400)          # orang luar
        self.assertEqual(self.post('api_friend_delete', args=[999])[0], 404)
        self.assertEqual(self.client.get(reverse('social:api_friend_request')).status_code, 405)

    def test_rate_limit(self):
        self.client.force_login(self.iqbal)
        for i in range(10):
            User.objects.create_user(f'teman{i}')
            self.post('api_friend_request', {'username': f'teman{i}'})
        code, data = self.post('api_friend_request', {'username': 'nami'})
        self.assertEqual((code, data['ok']), (429, False))


class MobileIntegrationTests(ApiTestCase):
    """Meniru aplikasi Flutter: login lewat session cookie, POST JSON tanpa token CSRF."""

    def test_session_cookie_post_without_csrf_token(self):
        client = APIClient(enforce_csrf_checks=True)   # cek CSRF aktif seperti server sungguhan
        client.force_login(self.iqbal)                 # menghasilkan cookie sessionid
        res = client.post(reverse('social:api_friend_request'), {'username': 'nami'}, format='json')
        self.assertEqual(res.status_code, 200)

    def test_web_form_still_requires_csrf(self):
        client = APIClient(enforce_csrf_checks=True)
        client.force_login(self.iqbal)
        res = client.post(reverse('social:friend_request_send'), {'username': 'nami'})
        self.assertEqual(res.status_code, 403)         # halaman web tetap terlindungi CSRF

    def test_cors_allows_flutter_web_on_localhost_only(self):
        url = reverse('social:api_leaderboard')
        res = self.client.get(url, HTTP_ORIGIN='http://localhost:54321')
        self.assertEqual(res['Access-Control-Allow-Origin'], 'http://localhost:54321')
        self.assertEqual(res['Access-Control-Allow-Credentials'], 'true')
        self.assertNotIn('Access-Control-Allow-Origin', self.client.get(url, HTTP_ORIGIN='https://jahat.example'))


@override_settings(MEDIA_ROOT=API_MEDIA)
class CommunityApiTests(ApiTestCase):
    """Peta Community: pin, panel foto, kantin terdekat, bagikan foto, hapus foto."""

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(API_MEDIA, ignore_errors=True)
        super().tearDownClass()

    def setUp(self):
        super().setUp()
        self.kancil = Canteen.objects.create(name='Kancil', faculty='Fasilkom', university=self.ui,
                                             latitude='-6.370254', longitude='106.827638')
        self.kantek = Canteen.objects.create(name='Kantek', faculty='Teknik', university=self.ui,
                                             latitude='-6.363214', longitude='106.824636')
        self.nasi = FoodLog.objects.create(user=self.iqbal, custom_name='Nasi putih', co2_grams=240)
        self.ayam = FoodLog.objects.create(user=self.iqbal, custom_name='Ayam goreng', co2_grams=890)

    def share(self, **extra):
        data = {'photo': photo_b64(), 'log_ids': [self.nasi.pk, self.ayam.pk], 'canteen': str(self.kancil.pk),
                'food_name': 'Nasi ayam', 'price': 15000}
        data.update(extra)
        return self.post('api_community_share', data)

    def test_pins_filters_and_faculties(self):
        CommunityPost.objects.create(user=self.nami, canteen=self.kancil, total_co2_grams=400, is_shared=True)
        CommunityPost.objects.create(user=self.nami, canteen=self.kancil, total_co2_grams=9999, is_hidden=True,
                                     is_shared=True)
        code, data = self.get('api_community_canteens', {'range': 'tahun'})   # range aneh -> all
        self.assertEqual((code, data['range']), (200, 'all'))
        self.assertEqual(data['faculties'], ['Fasilkom', 'Teknik'])
        pins = {p['name']: p for p in data['canteens']}
        self.assertEqual((pins['Kancil']['post_count'], pins['Kancil']['status']), (1, 'green'))
        self.assertEqual((pins['Kantek']['avg_co2'], pins['Kantek']['status']), (None, 'none'))
        only = self.get('api_community_canteens', {'faculty': 'Teknik'})[1]['canteens']
        self.assertEqual([p['name'] for p in only], ['Kantek'])

    def test_share_then_panel_then_delete(self):
        self.client.force_authenticate(self.iqbal)
        code, data = self.share()
        self.assertEqual((code, data['ok']), (201, True))
        post = CommunityPost.objects.get()
        self.assertEqual((post.total_co2_grams, post.price, post.canteen), (1130, 15000, self.kancil))
        self.assertEqual(post.food_logs.count(), 2)
        with Image.open(post.photo.path) as img:
            self.assertLessEqual(max(img.size), 1080)            # foto dikompres
        panel = self.get('api_community_posts', args=[self.kancil.pk])[1]
        self.assertEqual(panel['summary'], {'post_count': 1, 'avg_co2': 1130, 'avg_price': 15000})
        item = panel['posts'][0]
        self.assertTrue(item['photo_url'].startswith('http://testserver/social/api/community/posts/'))
        self.assertTrue(item['is_mine'])
        photo = self.client.get(item['photo_url'])
        self.assertEqual((photo.status_code, photo['Content-Type']), (200, 'image/jpeg'))
        # Log yang sudah dibagikan ditandai dan tidak bisa dibagikan lagi.
        logs = self.get('api_community_my_logs')[1]
        self.assertTrue(all(log['shared'] for log in logs))
        self.assertEqual(self.share()[1]['message'], 'Makanan ini sudah pernah dibagikan ke Community.')
        # Orang lain tidak bisa menghapus, pemilik bisa.
        self.client.force_authenticate(self.nami)
        self.assertEqual(self.get('api_community_posts', args=[self.kancil.pk])[1]['posts'][0]['is_mine'], False)
        self.assertEqual(self.post('api_community_delete', args=[post.pk])[0], 403)
        self.client.force_authenticate(self.iqbal)
        self.assertEqual(self.post('api_community_delete', args=[post.pk])[0], 200)
        self.assertFalse(CommunityPost.objects.exists())

    def test_share_validation(self):
        self.assertEqual(self.share()[0], 403)                   # wajib login
        self.client.force_authenticate(self.iqbal)
        cases = [
            ({'photo': ''}, 'Pilih foto makanannya dulu.'),
            ({'photo': 'bukan-base64!!'}, 'Foto tidak bisa dibaca. Coba pilih foto lain.'),
            ({'photo': base64.b64encode(b'halo ini teks').decode()}, 'File yang dipilih bukan gambar.'),
            ({'log_ids': []}, 'Pilih minimal satu makanan dari log scan kamu.'),
            ({'log_ids': [999]}, 'Ada makanan yang tidak ditemukan di log scan kamu.'),
            ({'canteen': '999'}, 'Kantin tidak ditemukan.'),
            ({'canteen': 'other', 'custom_location': '  '}, 'Tulis nama lokasinya, misal "warung dekat kos".'),
            ({'price': 0}, 'Harga minimal Rp1.'),
            ({'price': 2000000}, 'Harga maksimal Rp1.000.000.'),
            ({'price': 'abc'}, 'Harga harus berupa angka.'),
            ({'food_name': 'x' * 101}, 'Nama makanan maksimal 100 karakter.'),
        ]
        for extra, message in cases:
            cache.clear()   # supaya batas 10 kiriman per menit tidak ikut terpakai
            code, data = self.share(**extra)
            self.assertEqual((code, data['message']), (400, message), extra)
        # Log milik orang lain tidak boleh dipakai.
        other = FoodLog.objects.create(user=self.nami, custom_name='Bakso', co2_grams=780)
        self.assertEqual(self.share(log_ids=[other.pk])[0], 400)
        self.assertFalse(CommunityPost.objects.exists())

    def test_share_to_other_location_with_default_name(self):
        self.client.force_authenticate(self.iqbal)
        code, _ = self.share(canteen='other', custom_location='Warung dekat kos', food_name='', price=None,
                             photo=photo_b64(data_url=False))
        self.assertEqual(code, 201)
        post = CommunityPost.objects.get()
        self.assertEqual((post.canteen, post.custom_location, post.food_name, post.price),
                         (None, 'Warung dekat kos', 'Nasi putih, Ayam goreng', None))

    def test_my_logs_only_recent_and_own(self):
        old = FoodLog.objects.create(user=self.iqbal, custom_name='Lama', co2_grams=100)
        FoodLog.objects.filter(pk=old.pk).update(scanned_at=timezone.now() - timedelta(days=10))
        FoodLog.objects.create(user=self.nami, custom_name='Punya Nami', co2_grams=100)
        self.assertEqual(self.get('api_community_my_logs')[0], 403)
        self.client.force_authenticate(self.iqbal)
        names = [log['name'] for log in self.get('api_community_my_logs')[1]]
        self.assertEqual(sorted(names), ['Ayam goreng', 'Nasi putih'])

    def test_nearest_and_edge_cases(self):
        code, data = self.post('api_community_nearest', {'lat': -6.363214, 'lng': 106.824636, 'accuracy': 20})
        self.assertEqual((code, data['recommended'], data['reason']), (200, self.kantek.pk, ''))
        self.assertEqual(self.post('api_community_nearest', {'lat': 'abc', 'lng': 1})[1]['message'],
                         'lat dan lng wajib berupa angka.')
        self.assertEqual(self.post('api_community_nearest', {'lat': 95, 'lng': 1})[1]['message'], 'Koordinat tidak valid.')
        far = self.post('api_community_nearest', {'lat': -6.40, 'lng': 106.80})[1]
        self.assertEqual(far['reason'], 'far')
        self.kancil.is_active = False
        self.kancil.save()
        self.assertEqual(self.get('api_community_posts', args=[self.kancil.pk])[0], 404)
        self.assertEqual(self.client.get(reverse('social:api_post_photo', args=[999])).status_code, 404)
