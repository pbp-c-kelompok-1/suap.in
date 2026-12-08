"""Aturan nama tampilan & bio di Profil Challenge.

HARUS sama dengan lib/modules/challenge/utils/profile_validator.dart di app mobile.
Server adalah penjaga terakhir: validasi di klien bisa dilewati lewat request manual.
"""
import re
import unicodedata

NAME_MAX = 24
BIO_MAX = 80
BIO_OPTIONAL = True

_WS = re.compile(r'[\t\n\v\f\r \u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000]+')
_FILLERS = set('\u115f\u1160\u3164\uffa0\u2800\u034f')
_INVISIBLE_CATS = {'Cc', 'Cf', 'Co', 'Cs', 'Cn'}
_SAME_RUN = re.compile(r'(.)\1{7}', re.S)
_URL = re.compile(
    r'(https?://|www\.|\b[a-z0-9-]+\.(com|net|org|xyz|info|link|tk)\b)', re.I)
_LEET = {'0': 'o', '1': 'i', '3': 'e', '4': 'a', '5': 's', '7': 't', '@': 'a', '$': 's', '!': 'i'}
_RESERVED = {
    'admin', 'administrator', 'adminsuapin', 'moderator', 'mod', 'staff', 'system',
    'sistem', 'root', 'support', 'official', 'suapin', 'suapinofficial', 'suapinadmin',
    'suapinteam', 'null', 'undefined', 'anonymous', 'anonim',
}


def normalize_text(s):
    """Spasi aneh jadi satu spasi biasa, lalu dipangkas."""
    return _WS.sub(' ', str(s)).strip()


def _cat(ch):
    return unicodedata.category(ch)


def _has_invisible(s):
    return any(ch != '\u200d' and (_cat(ch) in _INVISIBLE_CATS or ch in _FILLERS) for ch in s)


def _has_mark_run(s, n=5):
    run = 0
    for ch in s:
        run = run + 1 if _cat(ch).startswith('M') else 0
        if run >= n:
            return True
    return False


def _script(ch):
    if not _cat(ch).startswith('L'):
        return None
    nm = unicodedata.name(ch, '')
    for sc in ('LATIN', 'CYRILLIC', 'GREEK'):
        if nm.startswith(sc):
            return sc
    return None


def _skeleton(s):
    out = ''.join(_LEET.get(c, c) for c in s.lower())
    return re.sub(r'[^a-z]', '', out)


def _common(s, label, mx):
    if len(s) > mx:
        return f'{label} kepanjangan nih, maksimal {mx} karakter ya.'
    if _has_invisible(s):
        return f'{label} ada karakter yang nggak kelihatan. Coba ketik ulang ya.'
    if '<' in s or '>' in s:
        return f'{label} belum bisa pakai tanda < atau >, ganti yang lain ya.'
    if _SAME_RUN.search(s):
        return f'Ada karakter yang diulang kebanyakan di {label}. Dikurangi dikit ya.'
    if _has_mark_run(s):
        return f'Tanda aksen di {label} kebanyakan, coba disederhanakan ya.'
    if _URL.search(s):
        return f'{label} belum boleh berisi link. Hapus dulu ya.'
    return None


def validate_name(raw):
    s = normalize_text(raw)
    if not s:
        return 'Namanya belum diisi nih, isi dulu ya.'
    err = _common(s, 'Nama', NAME_MAX)
    if err:
        return err
    if not any(_cat(c).startswith('L') for c in s):
        return 'Tambahin minimal satu huruf ya, biar namamu kebaca.'
    if sum(1 for c in s if _cat(c)[0] in 'LN') < 2:
        return 'Namanya kependekan, minimal 2 huruf atau angka ya.'
    scripts = {_script(c) for c in s}
    if 'LATIN' in scripts and scripts & {'CYRILLIC', 'GREEK'}:
        return 'Ada huruf yang mirip tapi dari alfabet lain (misal Kiril). Pakai huruf biasa dulu ya.'
    if _skeleton(s) in _RESERVED:
        return 'Nama itu dipakai sistem, coba nama lain ya.'
    return None


def validate_bio(raw):
    s = normalize_text(raw)
    if not s:
        return None if BIO_OPTIONAL else 'Bio-nya belum diisi nih, tulis sesuatu ya.'
    err = _common(s, 'Bio', BIO_MAX)
    if err:
        return err
    if not any(_cat(c)[0] in 'LN' for c in s):
        return 'Bio-nya belum ada huruf atau angkanya. Tulis sesuatu yang kebaca ya.'
    return None