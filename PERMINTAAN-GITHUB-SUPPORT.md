# Permintaan ke GitHub Support

Kirim dari akun `syahidarkan` lewat https://support.github.com/request
Pilih kategori **Account or profile** → **Something else**.

Ini perlu dikirim kamu sendiri, karena GitHub hanya melayani permintaan dari
pemilik atau admin repo, lewat akun yang sudah login.

---

## Kenapa ini perlu

History di `master` sudah bersih. Tapi GitHub menyimpan ref khusus untuk tiap
pull request, `refs/pull/<nomor>/head`, yang tetap menunjuk commit **sebelum**
history ditulis ulang. Ref itu tidak bisa dihapus lewat `git push`, tidak bisa
dihapus dengan menutup atau menghapus PR-nya, dan tidak hilang sendiri.

Akibatnya tiga commit lama masih bisa dibuka lewat URL langsung, lengkap dengan
trailer `Co-Authored-By`:

| Commit | Judul |
|---|---|
| `8131d25` | feat(ui): add SVG favicon with leaf brand mark |
| `c62f82c` | feat(social): merge feat/social + fix challenge JS compatibility |
| `fd0183d` | fix(challenge): fix renderRank to use new rank {items,empty} format |

Yang menahannya hidup: ref PR nomor **10, 14, 17, 18, 19**.

Hanya GitHub yang bisa menghapusnya, lewat garbage collection di sisi mereka.

---

## Teks yang dikirim

Salin apa adanya:

---

Hi,

I force-pushed a rewritten history to my repository
`pbp-c-kelompok-1/suap.in` to remove incorrect `Co-Authored-By` trailers from
the commit messages. The default branch `master` is now clean.

However, the pre-rewrite commits are still reachable through the pull request
refs (`refs/pull/N/head`), so they remain accessible by direct URL and still
appear in some cached views.

The affected commits are:

- 8131d25
- c62f82c
- fd0183d

They are held by the refs for pull requests #10, #14, #17, #18 and #19.

Could you please run garbage collection on this repository and purge the
cached views, so these unreachable commits are no longer accessible?

I am an owner of the repository and this is my own request. There is no
sensitive credential involved; the trailers were simply incorrect attribution
that we need removed before registering this work.

Thank you.

---

## Yang perlu kamu tahu sebelum mengirim

- **Gratis**, tidak perlu akun berbayar.
- Biasanya dibalas dalam beberapa hari kerja.
- Mereka mungkin minta konfirmasi bahwa kamu sadar commit itu akan hilang
  permanen. Jawab ya.
- Setelah dijalankan, URL `github.com/pbp-c-kelompok-1/suap.in/commit/8131d25`
  dan dua lainnya akan menjadi 404.
- Pull request-nya sendiri tetap ada. Yang hilang hanya objek commit lamanya,
  jadi diff di dalam PR lama bisa ikut kosong. Itu konsekuensi yang tidak bisa
  dihindari.

---

## Alternatif, kalau tidak mau menunggu

Hapus repo lalu buat ulang dengan nama sama dan push history yang sudah bersih.
Hasilnya instan dan pasti.

Tapi yang ikut hilang: **19 pull request, semua issue, review, dan komentar.**
Untuk proyek kelompok PBP, riwayat PR itu sering jadi bagian dari penilaian
kolaborasi. Saya tidak menyarankannya kecuali kamu sudah memastikan ke dosen
bahwa riwayat PR tidak dinilai.

Repo mobile tidak perlu diapa-apakan. Sudah saya periksa, nol jejak di semua
ref termasuk ref pull request.
