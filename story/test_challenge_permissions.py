"""Tantangan 1v1: salah pencet tombol harus memberi pesan yang menjelaskan.

accept_challenge dan refresh_challenge melempar PermissionDenied, tapi view-nya
hanya menangkap DoesNotExist dan ValidationError. Akibatnya Django membalas
halaman 403 HTML, fetch di challenges.js melihat response.ok bernilai false,
dan user cuma melihat "Status belum bisa dimuat" yang tidak menjelaskan apa pun.
"""
from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from .models import FriendChallenge


class ChallengePermissionMessageTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.sender = User.objects.create_user('penantang', password='Password123!')
        self.receiver = User.objects.create_user('penerima', password='Password123!')
        self.outsider = User.objects.create_user('orang-lain', password='Password123!')

        self.challenge = FriendChallenge.objects.create(
            challenger=self.sender,
            opponent=self.receiver,
            duration_days=3,
        )
        self.accept_url = reverse('story:challenge_accept', args=[self.challenge.pk])
        self.refresh_url = reverse('story:challenge_refresh', args=[self.challenge.pk])

    def _client_for(self, user):
        client = Client()
        client.force_login(user)
        return client

    def test_sender_accepting_own_challenge_gets_a_readable_message(self):
        client = self._client_for(self.sender)
        res = client.post(self.accept_url, HTTP_ACCEPT='application/json')

        self.assertEqual(res.status_code, 200, 'masih membalas halaman error, bukan JSON')
        body = res.json()
        self.assertIn('message', body)
        self.assertIn('penerima', body['message'].lower())

        self.challenge.refresh_from_db()
        self.assertEqual(self.challenge.status, 'pending')

    def test_outsider_refreshing_gets_a_readable_message(self):
        client = self._client_for(self.outsider)
        res = client.post(self.refresh_url, HTTP_ACCEPT='application/json')

        self.assertEqual(res.status_code, 200)
        self.assertIn('peserta', res.json()['message'].lower())

    def test_receiver_can_still_accept(self):
        client = self._client_for(self.receiver)
        res = client.post(self.accept_url, HTTP_ACCEPT='application/json')

        self.assertEqual(res.status_code, 200)
        self.challenge.refresh_from_db()
        self.assertEqual(self.challenge.status, 'active')

    def test_accept_recognises_a_browser_style_accept_header(self):
        """fetch() mengirim daftar, bukan satu nilai persis 'application/json'."""
        client = self._client_for(self.receiver)
        res = client.post(
            self.accept_url,
            HTTP_ACCEPT='application/json, text/plain, */*',
        )
        self.assertEqual(res.status_code, 200)
        self.assertIn('html', res.json())
