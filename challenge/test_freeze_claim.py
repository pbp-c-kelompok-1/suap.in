"""Klaim streak freeze harus dijaga database, bukan session.

Penjaga lama memakai request.session. Web dan aplikasi Flutter memegang
session yang berbeda, jadi satu user bisa klaim sekali lewat web lalu sekali
lagi lewat aplikasi di hari yang sama. Satu-satunya batas yang tersisa adalah
2 klaim per minggu, sehingga jatah seminggu bisa habis dalam sehari.
"""
from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from challenge.models import FreezeClaim
from challenge.services import build_notifications, freeze_claim_availability
from gamification.models import GameProfile


def _all_quests_done(user, today):
    """Misi harian dianggap selesai semua, supaya syarat klaim terpenuhi."""
    return (
        [{'id': 'q1', 'title': 'Misi', 'val': 1, 'goal': 1, 'xp': 10}],
        1,
        0,
        2000,
    )


class FreezeClaimGuardTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user('freezer', password='Password123!')
        self.web = Client()
        self.app = Client()
        self.web.force_login(self.user)
        self.app.force_login(self.user)

    def _claim(self, client, mobile=False):
        url = reverse('challenge:mobile_claim_freeze' if mobile else 'challenge:claim_freeze')
        return client.post(url, content_type='application/json')

    @patch('challenge.views.todays_quests', side_effect=_all_quests_done)
    def test_web_claim_succeeds_once(self, _mock):
        res = self._claim(self.web)
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.json()['ok'])
        self.assertEqual(FreezeClaim.objects.filter(user=self.user).count(), 1)

    @patch('challenge.views.todays_quests', side_effect=_all_quests_done)
    def test_second_claim_same_session_is_rejected(self, _mock):
        self._claim(self.web)
        res = self._claim(self.web)
        self.assertEqual(res.status_code, 400)
        self.assertFalse(res.json()['ok'])

    @patch('challenge.views.todays_quests', side_effect=_all_quests_done)
    def test_mobile_cannot_claim_again_after_web(self, _mock):
        """Inti perbaikannya: session berbeda tidak lagi memberi jatah kedua."""
        first = self._claim(self.web)
        self.assertTrue(first.json()['ok'])

        second = self._claim(self.app, mobile=True)
        self.assertEqual(second.status_code, 400, 'aplikasi masih bisa klaim dobel')
        self.assertFalse(second.json()['ok'])

        profile = GameProfile.objects.get(user=self.user)
        self.assertEqual(profile.streak_freezes, 1, 'freeze bertambah dua kali dalam sehari')
        self.assertEqual(FreezeClaim.objects.filter(user=self.user).count(), 1)

    @patch('challenge.views.todays_quests', side_effect=_all_quests_done)
    def test_claim_allowed_again_on_a_different_day(self, _mock):
        self._claim(self.web)
        # Pindahkan catatan ke kemarin supaya hari ini bebas lagi.
        FreezeClaim.objects.filter(user=self.user).update(
            date=timezone.localdate() - timedelta(days=1),
        )
        res = self._claim(self.web)
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.json()['ok'])

    @patch('challenge.views.todays_quests', side_effect=_all_quests_done)
    def test_weekly_cap_does_not_consume_the_day(self, _mock):
        """Kalau jatah mingguan habis, catatan hari ini ikut dibatalkan.

        Tanpa rollback, user kehilangan hari itu tanpa mendapat freeze.
        """
        GameProfile.objects.update_or_create(
            user=self.user,
            defaults={'streak_freezes': 2, 'freezes_claimed_this_week': 2,
                      'freeze_week_start': timezone.localdate() - timedelta(
                          days=timezone.localdate().weekday())},
        )
        res = self._claim(self.web)
        self.assertEqual(res.status_code, 400)
        self.assertEqual(FreezeClaim.objects.filter(user=self.user).count(), 0)


class FreezeClaimAvailabilityTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user('freeze-status', password='Password123!')
        self.today = timezone.localdate()
        self.week_start = self.today - timedelta(days=self.today.weekday())

    def test_weekly_limit_disables_chest_and_updates_mission_notification(self):
        profile = GameProfile.objects.create(
            user=self.user,
            freezes_claimed_this_week=2,
            freeze_week_start=self.week_start,
        )
        can_claim, message = freeze_claim_availability(profile, self.today)
        self.assertFalse(can_claim)
        self.assertEqual(message, 'Kamu bisa klaim peti hadiah lagi minggu depan.')

        quests = [{'id': 'q1', 'title': 'Misi', 'val': 1, 'goal': 1, 'xp': 10}]
        notifications = build_notifications(self.user, profile, 1, quests)
        chest_notification = next(n for n in notifications if n['key'].startswith('misi-done-'))
        self.assertIn('minggu depan', chest_notification['body'])

    def test_next_week_resets_claim_limit(self):
        profile = GameProfile.objects.create(
            user=self.user,
            freezes_claimed_this_week=2,
            freeze_week_start=self.week_start - timedelta(days=7),
        )
        self.assertEqual(freeze_claim_availability(profile, self.today), (True, ''))

    def test_full_freeze_inventory_disables_chest(self):
        profile = GameProfile.objects.create(user=self.user, streak_freezes=2)
        can_claim, message = freeze_claim_availability(profile, self.today)
        self.assertFalse(can_claim)
        self.assertIn('freeze kamu penuh', message)
