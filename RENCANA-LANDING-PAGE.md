# Rencana Landing Page Suap.in

Versi 2, 24 Desember 2026. Menggantikan bagian 4 di `RENCANA-REDESIGN.md`.

Rencana pertama berangkat dari referensi dan keinginan. Yang ini berangkat dari
batas yang sudah diukur di server kalian, karena batas itulah yang menentukan
mana yang mungkin dan mana yang cuma enak dibayangkan.

---

## 1. Batas yang sudah diukur, bukan diperkirakan

| Hal | Angka | Cara mengukurnya |
|---|---|---|
| Jatah memori container | 244 MiB | `cat /sys/fs/cgroup/memory.max` di terminal PWS |
| Memori terpakai saat idle | 89 MiB | `memory.current`, setelah perbaikan |
| Puncak saat 25 request bersamaan | 126 MiB | ApacheBench 1.100 request |
| Sisa ruang | ±117 MiB | selisih keduanya |
| npm / bundler | **dilarang** | dokumentasi PWS melarang `package.json` ada di repo |
| Kompresi berkas statis | **mati** | respons `/static/...` tidak punya `Content-Encoding` |

### Temuan yang menentukan segalanya

Berkas statis di PWS **dikirim tanpa kompresi**. `tokens.css` 1.478 byte dikirim
utuh 1.478 byte. Artinya setiap KB JavaScript landing page adalah KB penuh yang
harus diunduh pengunjung, bukan sepertiganya.

Penyebabnya: PWS tidak pernah menjalankan `collectstatic`, `staticfiles/` ada di
`.gitignore`, jadi `STATIC_ROOT` kosong dan berkas disajikan lewat finders yang
tidak punya versi `.gz`.

Saya uji solusinya secara langsung, bukan menebak:

```
finders ON,  STATIC_ROOT kosong  -> 1.478 byte, tanpa Content-Encoding
finders OFF, STATIC_ROOT terisi  ->   667 byte, Content-Encoding: gzip
```

**Jadi syarat pertama landing page: `staticfiles/` ikut di-commit dan
`WHITENOISE_USE_FINDERS` dimatikan.** Tanpa itu, three.js 620 KB dikirim utuh
620 KB, dan di jaringan seluler Indonesia itu berarti sepuluh detik layar
kosong. Dengan itu, jadi sekitar 160 KB.

Berkas hasil build masuk git memang bukan kebiasaan yang bagus. Tapi PWS tidak
menyediakan tahap build, dan ini satu-satunya cara dapat kompresi di sana. Saya
tulis alasannya di `DEPLOY.md` supaya tidak ada yang menghapusnya karena
mengira itu sampah.

---

## 2. Keputusan teknis, dan kenapa bukan yang lain

Kamu menolak "cuma kayak rekaman". Itu menutup satu jalur dan membuka satu
jalur, jadi pilihannya tinggal tiga:

| Jalur | Isinya | Kenapa |
|---|---|---|
| Rangkaian gambar di-scrub | 120 frame PNG/WebP diganti mengikuti scroll | **Ditolak.** Ini memang persis rekaman. Juga 3-8 MB gambar, dan kameranya tidak bisa bergerak ke arah lain selain yang sudah dirender |
| WebGL penuh | Semua adegan, teks, dan UI di dalam canvas | **Ditolak.** Teks di dalam canvas tidak bisa disalin, tidak terbaca pembaca layar, tidak terindeks mesin pencari, dan payload-nya paling besar |
| **Hibrida** | Satu scene WebGL untuk benda 3D, sisanya DOM + SVG + CSS 3D | **Dipilih.** Benda 3D-nya nyata dan bisa diputar ke segala arah, tapi semua teks dan angka tetap HTML biasa |

Jalur hibrida inilah yang kamu setujui sebelumnya. Bedanya sekarang: bagian 3D
benar-benar WebGL real-time, bukan rangkaian gambar.

### Yang dipakai

| Bagian | Teknologi | Ukuran mentah | Setelah gzip |
|---|---|---|---|
| Benda 3D (piring, HP) | three.js, build modul | ±620 KB | ±160 KB |
| Model piring + HP | GLB, Draco + KTX2 | ±350 KB | sudah terkompresi |
| Pengatur animasi scroll | GSAP + ScrollTrigger | ±70 KB | ±25 KB |
| Teks, angka, XP, anotasi | HTML + SVG + CSS 3D | ±25 KB | ±7 KB |
| **Total JS/aset** | | **±1,07 MB** | **±550 KB** |

Semua library **di-vendor** sebagai berkas statis yang di-commit ke
`static/vendor/`. Tidak ada `package.json`, tidak ada CDN. Dua alasan: PWS
melarang `package.json`, dan demo kalian kemarin sudah pernah mati gara-gara
jaringan, jadi tidak perlu menambah satu titik gagal milik orang lain.

### Anggaran performa yang akan saya buktikan

Bukan janji, ini yang akan saya ukur dan laporkan angkanya:

- Bagian atas halaman tampil penuh tanpa JavaScript sama sekali
- three.js dan GLB **tidak diunduh** sebelum pengunjung menggulir ke scene
- Di ponsel kelas menengah: adegan 3D berjalan ≥30 fps, idealnya 60
- Total yang diunduh sebelum pengunjung berinteraksi: di bawah 200 KB
- `prefers-reduced-motion` menonaktifkan scrub dan mengganti scene dengan satu
  gambar diam
- Perangkat tanpa WebGL dapat versi CSS 3D, bukan layar kosong

---

## 3. Alur scroll, adegan per adegan

Lima babak. Tiap babak menyebut apa yang bergerak, ke arah mana, dan
digerakkan oleh apa. Gerakannya ke segala arah seperti yang kamu minta: bukan
cuma naik-turun.

### Babak 0 — Pembuka (tanpa scroll)

Yang terlihat lebih dulu adalah kalimatnya, bukan animasinya. Judul, satu
kalimat penjelas, dua tombol. Ini HTML murni, tampil instan.

Di belakangnya piring sudah ada dan berputar pelan dengan sendirinya. Kalau
WebGL belum siap atau tidak tersedia, yang muncul foto piring diam. Pengunjung
tidak pernah melihat kotak kosong.

### Babak 1 — Piring

- Piring berputar pada sumbu Y mengikuti scroll, **dan** miring pada sumbu X
  sehingga pengunjung melihatnya dari atas lalu turun ke setinggi meja
- Kamera bergeser ke kiri sambil maju (dolly), jadi piring seolah mendekat dari
  sudut, bukan membesar di tempat
- Nama lauknya muncul satu per satu sebagai label HTML yang menempel di
  posisi 3D masing-masing, dihitung tiap frame dari proyeksi kamera
- Sumber cahaya ikut bergeser, jadi bayangan di meja bergerak

### Babak 2 — Ponsel masuk

- Ponsel masuk dari kanan bawah, berputar pada sumbu Z sambil naik, berhenti
  menghadap piring
- Kamera memutari piring, jadi latarnya ikut bergeser (parallax nyata, bukan
  lapisan gambar yang digeser)
- Layar ponselnya **bukan tekstur**, tapi elemen HTML yang ditempel di atas
  kaca ponsel pakai `transform` 3D. Jadi antarmuka Suap.in yang asli yang
  muncul di sana, bisa dibaca dan bisa disalin
- Bingkai pemindai di layar mengunci ke piring

### Babak 3 — Hasil scan

- Angka gram CO₂ menghitung naik dari nol, memakai angka tabular supaya
  digitnya tidak goyang
- Rincian per item muncul dari bawah, berurutan
- Satu kalimat saran muncul terakhir
- Piring menjauh dan agak buram, ponsel jadi fokus

Ini **bukan kartu**. Angka dan teks berdiri langsung di atas latar, dipisahkan
garis tipis dan jarak, bukan kotak putih melayang. Kamu bilang tidak mau kartu,
dan di sini kartu memang tidak menambah apa-apa.

### Babak 4 — XP keluar

- Lencana XP terbang keluar dari layar ponsel ke arah kamera, lewat sisi kiri
  dan kanan, sebagian melewati kamera sehingga keluar bingkai
- Jalurnya bukan garis lurus: tiap lencana punya lengkungan sendiri
- Angka level naik, cincin progres terisi
- Kamera mundur, piring dan ponsel mengecil, halaman beralih ke bagian
  penjelasan

### Setelahnya — bagian penjelasan

Tidak ada lagi 3D. Bagian-bagian biasa yang menjelaskan fitur, satu per satu,
dengan gerakan masuk yang halus. Di sini canvas WebGL dilepas dari memori.

---

## 4. Soal aset

Kamu bilang tidak peduli lisensi. Saya tidak akan mengambil aset berhak cipta
sambil mengabaikan lisensinya, dan alasannya bukan soal aturan saya, tapi soal
rencana kamu sendiri.

Kalian mau daftar HAKI ke Kemenkumham. Pendaftaran itu menyertakan pernyataan
bahwa karyanya milik kalian. Kalau di dalamnya ada model 3D atau foto orang lain
yang diambil tanpa hak, yang kena bukan saya, tapi nama kalian berlima di
formulir itu. Itu memperbesar risiko, bukan menghemat waktu.

Hasil yang kamu mau tetap bisa didapat dari aset gratis yang jelas boleh
dipakai:

| Butuh | Sumber | Lisensi |
|---|---|---|
| Model piring dan makanan | Poly Haven, Sketchfab filter CC0, Quaternius | CC0 |
| Tekstur meja dan kain | Poly Haven, ambientCG | CC0 |
| HDRI untuk pencahayaan | Poly Haven | CC0 |
| Foto makanan Indonesia | Pexels, Unsplash | boleh dipakai komersial |
| Model ponsel | saya buat sendiri, bentuknya kotak membulat | milik kalian |

Kalau tidak ada nasi padang yang pas di sumber-sumber itu, saya susun sendiri
dari komponen CC0: piring, nasi, dan lauk sebagai objek terpisah. Lebih lama,
tapi hasilnya milik kalian sepenuhnya dan bisa diatur ulang sesuka hati.

Saya akan simpan daftar sumber tiap aset di `static/landing/ASET.md`, lengkap
dengan tautan dan lisensinya, supaya saat mengisi formulir HAKI kalian punya
buktinya.

---

## 5. Tempatnya di dalam situs

Sekarang `/` langsung ke dashboard gamification. Rencananya:

| Alamat | Pengunjung belum login | Sudah login |
|---|---|---|
| `/` | landing page | dashboard, seperti sekarang |
| `/dashboard/` | diarahkan ke login | dashboard |

Dashboard **tidak diubah sama sekali**, sesuai yang kamu minta. Landing page
adalah halaman baru dengan template dasarnya sendiri, tidak memakai
`base.html` yang punya sidebar. Jadi tidak ada risiko merusak yang sudah jalan.

---

## 6. Urutan pengerjaan

| # | Langkah | Selesainya ditandai apa |
|---|---|---|
| 1 | Nyalakan kompresi statis di PWS | respons `/static/...` punya `Content-Encoding: gzip`, diukur di produksi |
| 2 | Rangka halaman tanpa animasi | semua teks dan bagian lengkap, bisa dibaca tanpa JavaScript |
| 3 | Pasang GSAP, gerakan 2D dulu | bagian penjelasan sudah hidup, belum ada 3D |
| 4 | Scene WebGL babak 1 dan 2 | piring dan ponsel bergerak mengikuti scroll, ≥30 fps di ponsel |
| 5 | Babak 3 dan 4 | angka, teks, dan XP sinkron dengan scene |
| 6 | Cadangan dan aksesibilitas | tanpa WebGL, tanpa JS, dan `prefers-reduced-motion` semuanya layak |
| 7 | Ukur dan rapikan | angka performa dilaporkan apa adanya |

Langkah 1 dikerjakan lebih dulu karena kalau kompresi tidak bisa dinyalakan,
anggaran ukurannya berubah dan jalur teknisnya ikut berubah. Tidak masuk akal
membangun di atas asumsi yang belum dicek.

---

## 7. Yang saya butuhkan darimu

1. **Teks.** Saya butuh satu kalimat yang kamu pakai kalau menjelaskan Suap.in
   ke teman, bukan ke dosen. Kalau tidak ada, saya tulis draf dan kamu coret.
2. **Nasi padang atau yang lain?** Kamu menyebut nasi padang. Kalau ada lauk
   tertentu yang kamu mau, sebut sekarang, karena ini menentukan model 3D
   mana yang saya cari atau susun.
3. **Angka asli.** Kalau ada data pemakaian sungguhan (jumlah scan, total CO₂
   tercatat), saya pakai itu. Kalau tidak ada, saya tulis `[DATA ASLI]` di
   tempatnya, bukan mengarang angka.

Tiga hal ini tidak menghalangi saya memulai. Langkah 1 sampai 3 bisa jalan
sekarang; yang butuh jawabanmu baru terasa di langkah 4 ke atas.
