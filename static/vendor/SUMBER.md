# Library pihak ketiga yang disimpan di repo

PWS melarang `package.json` dan `package-lock.json` ada di repo, jadi tidak ada
npm dan tidak ada bundler. Library frontend disimpan apa adanya di sini.

Tidak dimuat dari CDN. Demo ke dosen pernah gagal karena jaringan, dan CDN
menambah satu titik gagal yang bukan milik kita.

**Berkas di sini jangan diedit.** Kalau perlu versi lain, unduh ulang dan
perbarui tabel di bawah. Banner copyright di dalam berkas jangan dihapus:
lisensi GSAP melarangnya.

| Berkas | Versi | Sumber | Lisensi |
|---|---|---|---|
| `gsap/gsap.min.js` | 3.13.0 | https://cdn.jsdelivr.net/npm/gsap@3.13.0/dist/gsap.min.js | GSAP Standard License |
| `gsap/ScrollTrigger.min.js` | 3.13.0 | https://cdn.jsdelivr.net/npm/gsap@3.13.0/dist/ScrollTrigger.min.js | GSAP Standard License |

## Catatan lisensi GSAP, penting untuk pendaftaran HAKI

Dibaca dari https://gsap.com/standard-license dan https://gsap.com/pricing/
pada 24 Desember 2026:

- Gratis untuk pemakaian komersial. Halaman pricing menyebut GSAP
  "100% free for all users". Semua plugin yang dulu berbayar, ScrollTrigger
  termasuk, sekarang ikut gratis.
- Tidak ada kewajiban mencantumkan kredit.
- **GSAP tetap milik Webflow.** Lisensinya tidak memindahkan kepemilikan.

Poin terakhir yang perlu diperhatikan saat mengisi formulir HAKI: yang
didaftarkan sebagai ciptaan kelompok hanya kode dan desain buatan sendiri.
GSAP ikut terpakai di dalam situs, tapi bukan karya kita dan tidak boleh
diklaim begitu.

Ini bukan nasihat hukum. Kalau ragu saat mengisi formulir, tanyakan ke
konsultan kekayaan intelektual.


## three.js 0.188.0

Diambil 24 Desember 2026 dari
https://cdn.jsdelivr.net/npm/three@0.188.0/build/three.module.min.js
https://cdn.jsdelivr.net/npm/three@0.188.0/build/three.core.min.js

Lisensi MIT. Boleh dipakai komersial, boleh dimodifikasi, syaratnya pemberitahuan
hak cipta ikut disertakan. Banner lisensi di kepala kedua berkas tidak boleh
dihapus.

Satu perubahan dilakukan pada berkas yang diunduh: `three.module.min.js` dari
jsDelivr mengimpor `./three.core.js`, nama berkas versi tidak-minified, padahal
yang disimpan di sini adalah `three.core.min.js`. Dua baris impor itu diarahkan
ke nama berkas yang benar. Tidak ada perubahan lain.

Untuk pendaftaran HAKI: three.js bukan milik tim. Yang boleh didaftarkan adalah
kode adegan di `authentication/static/authentication/js/landing.js` dan desain
halamannya, bukan pustakanya.

## Foto piring di static/images/piring/

Lima berkas sumber diserahkan oleh pemilik proyek dalam `assets.zip`
(24 Desember 2026). Nama berkas aslinya berpola Freepik
(`creamy-chicken-curry-with-fluffy-white-rice_84443-75759`,
`delicious-spicy-chicken-rice-bowl-with-chili-cilantro_84443-64121`,
dan dua folder berisi PSD).

Yang dikerjakan di sini hanya teknis: latar checkerboard yang sudah tercetak di
dalam JPG dipotong jadi transparan, ukurannya dijadikan 640x640, dan formatnya
diubah ke WebP. Tidak ada gambar yang diambil sendiri dari internet.

PENTING untuk HAKI: lisensi keempat foto ini belum diperiksa. Sebelum berkas
pendaftaran disusun, pastikan dulu lisensi Freepik yang dipegang memang
mengizinkan pemakaian ini, atau ganti dengan foto yang diambil sendiri. Foto
pihak ketiga di dalam karya yang didaftarkan sebagai milik sendiri adalah
masalah, dan yang menanggung namanya adalah lima mahasiswa yang terdaftar.

## Logo Suap.in

static/images/logo-suapin.svg (wordmark), logo-suapin-tile.svg (lambang),
favicon.svg. Dibuat untuk proyek ini, tidak memakai aset pihak ketiga.
Berkas logo lama, static/images/logo.png, tidak dihapus.
