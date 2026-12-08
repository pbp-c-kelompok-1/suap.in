from unittest import TestCase

from .profile_rules import normalize_text, validate_bio, validate_name


class NameRules(TestCase):
    def test_valid(self):
        for ok in ['Budi', 'Siti Aisyah', 'Aku_Sehat', 'R2D2', 'Nami 🌱', 'Ödül', '王小明',
                   'wkwkwk', 'Heyyyyyy', 'abcdefghij' * 2 + 'klmn', '👨\u200d👩\u200d👧 Fam']:
            self.assertIsNone(validate_name(ok), ok)

    def test_empty_and_unreadable(self):
        for bad in ['', '   ', '\t\n', '\u00a0\u00a0', '\u3000', '.', '...', ',,', '#$%^%$', '- _ -',
                    '12345678', '🔥🔥', '\u200b', '\u200b\u200b\u200b', '\u3164', '\u2800\u2800',
                    '\u0000', '\u202e', 'a\u0000b', 'x']:
            self.assertIsNotNone(validate_name(bad), repr(bad))

    def test_anomalies(self):
        for bad in ['abcdefghij' * 2 + 'klmno', 'aaaaaaaa', '........', '<script>', 'a<b', 'http://x.co', 'www.spam',
                    'toko.com', 'Z\u0300\u0301\u0302\u0303\u0304\u0305', 'Аdmin',  # A kiril
                    'admin', 'ADMIN', 'Adm1n', '4dm!n', 'Suapin', 'S U A P I N',
                    '\u202ebudi']:
            self.assertIsNotNone(validate_name(bad), repr(bad))

    def test_length_counts_codepoints(self):
        self.assertIsNotNone(validate_name('🌱🌿' * 13))
        self.assertIsNone(validate_name('ab' + '🌱🌿' * 11))

    def test_whitespace_is_collapsed(self):
        self.assertEqual(normalize_text('  Budi \u00a0\u3000  Santoso\n'), 'Budi Santoso')
        self.assertIsNone(validate_name('  Budi \u3000 Santoso '))


class BioRules(TestCase):
    def test_optional_empty(self):
        for e in ['', '   ', '\n\t']:
            self.assertIsNone(validate_bio(e))

    def test_valid(self):
        for ok in ['Suka makan sayur', '100% vegan', 'Mahasiswa UI 🌿', 'abcdefghij' * 8]:
            self.assertIsNone(validate_bio(ok), ok)

    def test_bad(self):
        for bad in ['.', ',,,', '#$%^%$', '🔥🔥🔥', '\u200b\u200b', '\u3164', '<b>hi</b>', 'abcdefghij' * 8 + 'x',
                    'xxxxxxxxxx', 'cek https://spam.id', 'beli di toko.com']:
            self.assertIsNotNone(validate_bio(bad), repr(bad))