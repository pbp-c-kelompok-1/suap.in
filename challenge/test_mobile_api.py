from django.contrib.auth.models import User
from django.test import TestCase


class MobileAPITests(TestCase):
    def setUp(self):
        User.objects.create_user(username='mobile_user', password='pass12345')

    def test_data_membutuhkan_login(self):
        res = self.client.get('/challenge/m/data/')
        self.assertEqual(res.status_code, 401)
        self.assertFalse(res.json()['ok'])

    def test_data_memuat_semua_bagian(self):
        self.client.login(username='mobile_user', password='pass12345')
        res = self.client.get('/challenge/m/data/')
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertTrue(body['ok'])
        for key in ('user', 'game', 'quests', 'weekly', 'notifs', 'stats', 'badges', 'report'):
            self.assertIn(key, body)