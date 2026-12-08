from django.contrib.auth.models import User
from rest_framework.test import APITestCase


class ChallengeAPITests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user('annisa', password='pw12345')
        self.other = User.objects.create_user('lain', password='pw12345')

    def test_daily_quests(self):
        self.client.force_authenticate(self.user)
        res = self.client.get('/api/challenge/daily/')
        self.assertEqual(res.status_code, 200)
        self.assertIn('quests', res.data)