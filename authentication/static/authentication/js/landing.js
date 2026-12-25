/* Halaman depan Suap.in.
   Tiga bagian yang berdiri sendiri, supaya satu yang gagal tidak menjatuhkan
   dua lainnya: bilah atas, hiasan latar, pemilih piring, dan panggung 3D.
   Hanya panggung yang butuh WebGL. */

const hematGerak = matchMedia('(prefers-reduced-motion: reduce)');
const cukupLebar = matchMedia('(min-width: 761px)');

/* ========================================================
   Bilah atas
   ======================================================== */
(function kepala() {
  const atas = document.getElementById('atas');
  if (!atas) return;
  const cek = () => { atas.dataset.lengket = scrollY > 12 ? 'ya' : 'tidak'; };
  cek();
  addEventListener('scroll', cek, { passive: true });
})();

/* ========================================================
   Hiasan latar
   Tiap bentuk bergeser dengan laju sendiri saat halaman digulir. Lajunya
   berbeda-beda, dan itu yang membuat latarnya terbaca punya kedalaman,
   bukan satu bidang warna yang diam.
   ======================================================== */
(function hiasan() {
  const wadah = document.getElementById('hias');
  if (!wadah || hematGerak.matches) return;

  const bentuk = [...wadah.querySelectorAll('.hias-bentuk')].map((el) => ({
    el,
    laju: parseFloat(el.dataset.laju) || 0.2,
    awal: parseFloat(el.style.getPropertyValue('--y')) || 50,
    lalu: null,
  }));
  if (!bentuk.length) return;

  // Jarak aman di atas dan di bawah layar. Bentuk terbesar 64px, jadi 140px
  // membuat lompatan putarnya terjadi jauh di luar pandangan.
  const TEPI = 140;
  let tinggi = innerHeight;
  let putaran = tinggi + TEPI * 2;

  function ukurUlang() {
    tinggi = innerHeight;
    putaran = tinggi + TEPI * 2;
  }

  function gambar() {
    menunggu = false;
    const y = scrollY;
    for (const b of bentuk) {
      // Posisi berputar, bukan geseran lurus. Versi sebelumnya memakai
      // -scrollY * laju begitu saja, jadi di halaman setinggi belasan ribu
      // piksel semua bentuknya sudah jauh di luar layar sejak section kedua
      // dan sisa halaman kehilangan latarnya.
      const dasar = b.awal / 100 * tinggi;
      let pos = (dasar - y * b.laju + TEPI) % putaran;
      if (pos < 0) pos += putaran;
      const geser = pos - TEPI - dasar;
      // Dibulatkan ke sepersepuluh piksel: menulis nilai yang sama berulang
      // tetap membuat browser menghitung ulang lapisannya.
      const bulat = Math.round(geser * 10) / 10;
      if (bulat !== b.lalu) {
        b.el.style.setProperty('--geser', bulat + 'px');
        b.lalu = bulat;
      }
    }
  }

  let menunggu = false;
  function minta() {
    if (menunggu) return;
    menunggu = true;
    requestAnimationFrame(gambar);
  }

  addEventListener('scroll', minta, { passive: true });
  addEventListener('resize', () => { ukurUlang(); minta(); }, { passive: true });
  gambar();
})();

/* ========================================================
   Pemilih piring
   Tidak memakai 3D sama sekali, jadi tetap jalan di ponsel, tanpa WebGL,
   dan tanpa panggung.
   ======================================================== */
(function pemilihPiring() {
  const seret = document.getElementById('cobaSeret');
  const tombol = document.getElementById('cobaTombol');
  const hasil = document.getElementById('cobaHasil');
  if (!seret || !tombol || !hasil) return;

  const kartu = [...seret.querySelectorAll('.piring-kartu')];
  const titik = [...tombol.querySelectorAll('.titik')];
  const panel = [...hasil.querySelectorAll('.hasil')];
  const kiri = document.getElementById('cobaKiri');
  const kanan = document.getElementById('cobaKanan');
  if (kartu.length < 2) return;

  let kini = 0;

  function pindah(ke, arah) {
    ke = (ke + kartu.length) % kartu.length;
    if (ke === kini) return;

    // Arah menentukan dari sisi mana piring baru masuk dan ke sisi mana yang
    // lama keluar. Tanpa ini pergantiannya selalu terasa ke satu arah,
    // termasuk saat pengguna jelas-jelas menggeser ke arah sebaliknya.
    seret.dataset.arah = arah === -1 ? 'mundur' : 'maju';

    const lama = kartu[kini];
    lama.classList.add('keluar');
    lama.classList.remove('aktif');
    // Kelas keluar dilepas setelah transisinya selesai, supaya piring itu
    // kembali ke posisi tunggu dan siap dipakai lagi nanti.
    setTimeout(() => lama.classList.remove('keluar'), 640);

    kartu[ke].classList.add('aktif');

    titik[kini].classList.remove('aktif');
    titik[kini].setAttribute('aria-selected', 'false');
    titik[ke].classList.add('aktif');
    titik[ke].setAttribute('aria-selected', 'true');

    panel[kini].classList.remove('aktif');
    panel[kini].hidden = true;
    panel[ke].classList.add('aktif');
    panel[ke].hidden = false;

    /* Gambar yang masuk disetel ke sudut yang sedang berlaku sekarang juga.
       Gelung gambarnya hanya menulis ke .aktif img, jadi tanpa baris ini
       frame pertama piring baru masih memakai sisa transform dari terakhir
       kali ia aktif, dan terlihat sebagai lompatan di awal transisi. */
    const gambarBaru = kartu[ke].querySelector('img');
    if (gambarBaru) gambarBaru.style.transform = 'rotate(' + (sudut % 360).toFixed(2) + 'deg)';

    kini = ke;
    document.dispatchEvent(new CustomEvent('piring:ganti', { detail: { indeks: ke } }));
  }

  kiri?.addEventListener('click', () => pindah(kini - 1, -1));
  kanan?.addEventListener('click', () => pindah(kini + 1, 1));
  titik.forEach((t, i) => t.addEventListener('click', () => pindah(i, i > kini ? 1 : -1)));

  tombol.addEventListener('keydown', (e) => {
    if (e.key === 'ArrowRight') { pindah(kini + 1, 1); titik[kini].focus(); e.preventDefault(); }
    if (e.key === 'ArrowLeft') { pindah(kini - 1, -1); titik[kini].focus(); e.preventDefault(); }
  });

  // Geser dengan jari atau tetikus. Ambangnya 55px supaya ketukan biasa dan
  // gulir vertikal tidak ikut terhitung sebagai geseran.
  let mulaiX = null;
  seret.addEventListener('pointerdown', (e) => { mulaiX = e.clientX; });
  seret.addEventListener('pointerup', (e) => {
    if (mulaiX === null) return;
    const beda = e.clientX - mulaiX;
    mulaiX = null;
    if (Math.abs(beda) < 55) return;
    pindah(kini + (beda < 0 ? 1 : -1), beda < 0 ? 1 : -1);
  });
  seret.addEventListener('pointercancel', () => { mulaiX = null; });

  /* ----- parallax bagian angka -----
     Bagian ini sebelumnya diam: gulir melewatinya begitu saja dan pergantian
     piring hanya terjadi kalau tombolnya ditekan. Sekarang bagiannya ditahan
     di layar, dan gulirlah yang menjalankan pergantiannya sampai keempat
     piring pernah tampil, baru gulir diteruskan ke bagian berikutnya.

     Panjang tahanannya 92vh per piring. Lebih pendek dari itu, pergantiannya
     beruntun terlalu cepat untuk sempat dibaca angkanya; lebih panjang, bagian
     ini terasa menyandera gulir.

     Animasi masuk-keluar kartunya tetap yang sama persis dengan yang dipakai
     tombol panah, jadi digulir atau ditekan hasilnya satu perilaku, bukan dua.

     Tombol panah tetap hidup selama ditahan. Kalau pengguna menekan panah,
     gulir berikutnya akan menarik indeksnya kembali ke yang sesuai posisi
     gulir; itu disengaja, karena posisi gulir adalah keadaan yang terlihat di
     bilah gulir dan tidak boleh berbohong. */
  /* ----- putaran piring -----

     Sebelumnya putarannya animasi CSS yang durasinya diubah-ubah mengikuti
     laju gulir. Itu sumber glitch-nya: mengganti animation-duration di
     tengah jalan membuat browser menghitung ulang posisi animasi terhadap
     durasi yang baru, jadi gambarnya melompat mundur atau maju tiap kali
     angkanya berubah, dan saat gulir angkanya berubah tiap frame.

     Sekarang satu sudut disimpan di JavaScript dan digambar sendiri tiap
     frame. Selama posisi gulir berubah, sudutnya bertambah sebanyak
     pergeseran gulir itu, jadi menggulir balik memutar piringnya balik
     juga. Begitu gulirnya diam, putaran pelan melanjutkan dari sudut yang
     sedang berlaku, jadi tidak ada lompatan di titik peralihan.

     Pergeseran dibaca dari scrollY tiap frame, bukan dari onUpdate milik
     ScrollTrigger, karena yang perlu diketahui hanyalah apakah halaman
     sedang bergerak, dan scrollY sudah menjawab itu tanpa bergantung pada
     kapan GSAP memilih memanggil balik. */
  let sudut = 0;
  let gulirLalu = scrollY;
  let waktuLalu = performance.now();

  function putarPiring(t) {
    const gambar = seret.querySelector('.piring-kartu.aktif img');
    if (gambar) {
      const geser = scrollY - gulirLalu;
      gulirLalu = scrollY;
      if (Math.abs(geser) > 0.5) {
        /* 0,12 derajat per piksel. Sebelumnya 0,25, dan di bagian yang
           ditahan itu berarti sekitar 194 derajat tiap kali pirangnya
           berganti: terlalu cepat untuk diikuti, dan bertumpuk dengan
           putaran transisinya yang sekarang sudah dibuang. Dengan 0,12 satu
           pergantian memutar sekitar 93 derajat, masih jelas terlihat. */
        sudut += geser * 0.12;
      } else {
        sudut += (t - waktuLalu) * 0.0072;  // 7,2 derajat per detik saat diam
      }
      gambar.style.transform = 'rotate(' + (sudut % 360).toFixed(2) + 'deg)';
    }
    waktuLalu = t;
    requestAnimationFrame(putarPiring);
  }
  if (!hematGerak.matches) requestAnimationFrame(putarPiring);

  const bagian = document.getElementById('coba');
  const cukupLebar = matchMedia('(min-width: 761px)');
  if (bagian && window.gsap && window.ScrollTrigger && !hematGerak.matches && cukupLebar.matches) {
    gsap.registerPlugin(ScrollTrigger);

    ScrollTrigger.create({
      trigger: bagian,
      start: 'center center',
      end: () => '+=' + Math.round(innerHeight * 0.92 * (kartu.length - 1) + innerHeight * 0.45),
      pin: true,
      pinSpacing: true,
      scrub: 0.5,
      invalidateOnRefresh: true,
      onUpdate(diri) {
        // Indeks dari kemajuan gulir. Dikali jumlah kartu lalu dibatasi, bukan
        // dibagi rata per kartu: dengan pembagian rata, kartu terakhir hanya
        // tampil sekejap di ujung dan tidak sempat terbaca.
        const n = kartu.length;
        const ke = Math.min(n - 1, Math.max(0, Math.floor(diri.progress * n)));
        if (ke !== kini) pindah(ke, ke > kini ? 1 : -1);

      },
    });
  }
})();

/* ========================================================
   Panggung 3D
   ======================================================== */
function adaWebGL() {
  try {
    const c = document.createElement('canvas');
    return !!(c.getContext('webgl2') || c.getContext('webgl'));
  } catch (e) { return false; }
}

function bentukBulat(l, t, r) {
  const s = new THREE_.Shape();
  const x = -l / 2, y = -t / 2;
  s.moveTo(x + r, y);
  s.lineTo(x + l - r, y);
  s.quadraticCurveTo(x + l, y, x + l, y + r);
  s.lineTo(x + l, y + t - r);
  s.quadraticCurveTo(x + l, y + t, x + l - r, y + t);
  s.lineTo(x + r, y + t);
  s.quadraticCurveTo(x, y + t, x, y + t - r);
  s.lineTo(x, y + r);
  s.quadraticCurveTo(x, y, x + r, y);
  return s;
}

let THREE_ = null;

async function pasangPanggung() {
  const kanvas = document.getElementById('pentas');
  const panjang = document.getElementById('ceritaPanjang');
  const panggung = document.getElementById('panggung');
  const simpanan = document.getElementById('dataPiring');
  const jalur = document.getElementById('jalurPiring');
  if (!kanvas || !panjang || !panggung || !simpanan || !jalur) return;
  if (!window.gsap || !window.ScrollTrigger) return;
  // Panggungnya juga jalan di layar sempit. Sebelumnya dimatikan di bawah
  // 761px, jadi di ponsel yang tampil cuma versi cadangan tanpa animasi:
  // gambar piring kecil dan daftar teks, tanpa ponsel sama sekali.
  if (hematGerak.matches || !adaWebGL()) return;

  let daftar, dasar;
  try {
    daftar = JSON.parse(simpanan.textContent);
    dasar = JSON.parse(jalur.textContent).dasar;
  } catch (e) { return; }
  if (!daftar || !daftar.length) return;

  // Penanda dipasang sebelum pustakanya diunduh, supaya susunan halaman sudah
  // benar sejak layar pertama dan tidak berubah bentuk di tengah jalan.
  panjang.dataset.animasi = 'on';

  try {
    THREE_ = await import('three');
  } catch (e) {
    delete panjang.dataset.animasi;
    return;
  }
  const THREE = THREE_;

  const babak = gsap.utils.toArray('.babak-teks > .babak');
  gsap.registerPlugin(ScrollTrigger);

  /* ----- dasar scene ----- */
  const adegan = new THREE.Scene();
  const warnaBg = new THREE.Color(
    getComputedStyle(document.body).backgroundColor || '#EAF7F1'
  );

  const kamera = new THREE.PerspectiveCamera(42, innerWidth / innerHeight, 0.1, 100);
  /* Jarak kamera dihitung dari lebar adegan yang harus muat.

     Rumus lamanya, 6 x max(1, 1,35/rasio), dibuat untuk layar mendatar. Di
     layar tegak rasionya sekitar 0,46, jadi kameranya mundur sampai z 17,5
     dan semua isinya mengecil jadi seperempat ukuran yang masuk akal. Itu
     yang membuat piring dan ponsel nyaris tidak terlihat di ponsel.

     SETENGAH_LEBAR 1,55 satuan adalah setengah lebar adegan terlebarnya:
     piring pada skala 1,02 berdiameter 2,96 satuan, ditambah sedikit margin.
     Jaraknya tidak pernah lebih dekat dari 6 supaya di layar lebar
     perilakunya persis sama seperti sebelumnya. */
  const SETENGAH_LEBAR = 1.55;
  function pasangKamera() {
    kamera.aspect = innerWidth / innerHeight;
    const tan = Math.tan((kamera.fov / 2) * Math.PI / 180);
    kamera.position.z = Math.max(6, SETENGAH_LEBAR / (tan * kamera.aspect));
    kamera.updateProjectionMatrix();
  }
  pasangKamera();

  const perender = new THREE.WebGLRenderer({
    canvas: kanvas, alpha: true, antialias: true,
  });
  perender.setPixelRatio(Math.min(devicePixelRatio || 1, innerWidth < 761 ? 1.5 : 2));
  perender.setSize(innerWidth, innerHeight, false);
  perender.setClearColor(0x000000, 0);
  if ('outputColorSpace' in perender) perender.outputColorSpace = THREE.SRGBColorSpace;

  adegan.add(new THREE.AmbientLight(0xffffff, 1.5));
  const lampuUtama = new THREE.DirectionalLight(0xffffff, 2.3);
  lampuUtama.position.set(-2.4, 3.4, 4.2);
  adegan.add(lampuUtama);
  const lampuIsi = new THREE.DirectionalLight(0xDFF3EC, 1.0);
  lampuIsi.position.set(3.6, -1.4, 2.0);
  adegan.add(lampuIsi);

  const akar = new THREE.Group();
  adegan.add(akar);

  /* Angka adegan untuk layar tegak.

     Di layar lebar keterangan babak duduk di kolom kiri, jadi panggungnya
     boleh memakai tinggi penuh. Di bawah 1100px keterangannya kembali ke
     bawah dan panggungnya hanya kebagian ruang di atasnya; di 768x1024 itu
     684px, sementara ponsel saja sudah 555px dan piringnya 502px lagi.

     Yang dikecilkan bukan cuma ukurannya, tapi juga jarak kedalamannya.
     Ponsel di z 2,25 dan piring di z -1,9 berjarak 4,15 satuan, dan dengan
     selisih sejauh itu menggeser panggung ke atas menggeser ponsel jauh
     lebih banyak daripada piring, karena ponselnya lebih dekat ke kamera.
     Jadi tidak ada satu pun pergeseran yang membuat keduanya muat sekaligus.
     Dengan kedalaman yang dirapatkan, keduanya bergerak hampir seiring dan
     komposisinya bisa ditata seperti tata letak datar. */
  let ponselLuarSkala;
  const tegak = innerWidth < 1100;
  const sempit = innerWidth < 520;
  /* Tiga susunan, bukan dua. Di ponsel bingkainya paling tegak, jadi
     kameranya paling jauh dan ruang tegaknya justru paling lega relatif
     terhadap lebarnya; piring dan ponselnya boleh lebih besar di sana
     daripada di tablet, yang bingkainya lebih persegi. */
  /* Angka di sini posisi dasar adegan. Pengangkatan supaya piringnya tidak
     tertindih takarir TIDAK ada di sini: ia dihitung saat jalan di
     pasangAngkat(), dari tinggi takarir yang sebenarnya.

     Sebelumnya angkanya dipatok, hasil menyelesaikan dua ukuran layar
     tertentu, 390x844 dan 768x1024. Itu salah: tinggi takarir berubah
     mengikuti lebar layar dan berapa baris judulnya terlipat, jadi angka
     yang pas di satu ukuran meleset di ukuran lain, dan di layar yang lebih
     jangkung piringnya tetap tertindih sementara ruang atasnya menganggur. */
  const A = sempit
    ? { pZ: -1.0, pSkala: 0.88, pY: -0.72, hZ: 1.15, hY: 0.46, hSkala: 0.84 }
    : tegak
    ? { pZ: -1.0, pSkala: 0.80, pY: -0.72, hZ: 1.15, hY: 0.46, hSkala: 0.78 }
    : { pZ: -1.9, pSkala: 1.02, pY: -1.05, hZ: 2.25, hY: 0.29, hSkala: 0.84 };
  ponselLuarSkala = A.hSkala;

  /* ----- piring -----
     Fotonya diambil tegak lurus dari atas, jadi ia selalu menghadap kamera.
     Dimiringkan di sumbu X atau Y, ia langsung terbaca sebagai lembaran
     kertas setipis nol, dan itu merusak seluruh adegan. Yang boleh berubah
     cuma perputarannya di bidang layar, posisinya, dan ukurannya. */
  /* Dua grup pengangkat, satu untuk piring dan satu untuk ponsel.

     Garis waktu menganimasikan grup di dalamnya dengan angka dasar, dan
     pengangkatan dipasang di induknya. Jadi angkanya bisa dihitung ulang
     kapan saja, termasuk saat layar diputar, tanpa membongkar garis waktu
     yang sudah terlanjur dibangun.

     Harus dua, bukan satu, karena piring di z -1 dan ponsel di z 1,15
     berbeda jaraknya ke kamera: satu nilai dunia yang sama memindahkan
     ponselnya lebih jauh di layar. */
  const angkatPiring = new THREE.Group();
  akar.add(angkatPiring);
  const grupPiring = new THREE.Group();
  angkatPiring.add(grupPiring);
  const putaranPiring = new THREE.Group();
  grupPiring.add(putaranPiring);

  const bayangKanvas = document.createElement('canvas');
  bayangKanvas.width = bayangKanvas.height = 256;
  const bk = bayangKanvas.getContext('2d');
  const gradBayang = bk.createRadialGradient(128, 128, 10, 128, 128, 126);
  gradBayang.addColorStop(0, 'rgba(10,60,52,0.30)');
  gradBayang.addColorStop(0.62, 'rgba(10,60,52,0.13)');
  gradBayang.addColorStop(1, 'rgba(10,60,52,0)');
  bk.fillStyle = gradBayang;
  bk.fillRect(0, 0, 256, 256);
  const bayang = new THREE.Mesh(
    new THREE.CircleGeometry(2.0, 48),
    new THREE.MeshBasicMaterial({
      map: new THREE.CanvasTexture(bayangKanvas),
      transparent: true, depthWrite: false,
    })
  );
  bayang.position.set(0.1, -0.16, -0.06);
  putaranPiring.add(bayang);

  const muatTekstur = new THREE.TextureLoader();
  function ambilTekstur(berkas, saatSiap) {
    return muatTekstur.load(dasar + berkas + '.webp', (t) => {
      if ('colorSpace' in t) t.colorSpace = THREE.SRGBColorSpace;
      if (saatSiap) saatSiap(t);
    });
  }

  const bahanPiring = new THREE.MeshBasicMaterial({ transparent: true });
  bahanPiring.map = ambilTekstur(daftar[0].berkas, () => {
    kanvas.dataset.siap = 'ya';
    panjang.dataset.siap = 'ya';
  });
  const piring = new THREE.Mesh(new THREE.CircleGeometry(1.45, 64), bahanPiring);
  putaranPiring.add(piring);

  /* ----- ponsel -----
     Ukurannya memakai perbandingan ponsel sungguhan: tinggi 2,077 kali lebar,
     tebal 0,117 kali lebar, dan jari-jari sudut 16,5 persen lebar. Layarnya
     memakai bentuk bersudut bulat yang sama, dikecilkan setebal bingkainya,
     bukan persegi lancip di dalam badan yang tumpul. */
  const L_HP = 0.98;
  const T_HP = L_HP * 2.077;
  const D_HP = L_HP * 0.117;
  const R_HP = L_HP * 0.165;
  const BINGKAI = L_HP * 0.028;
  const R_LAYAR = R_HP - BINGKAI;
  const L_LAYAR = L_HP - BINGKAI * 2;
  const T_LAYAR = T_HP - BINGKAI * 2;

  const ponselLuar = new THREE.Group();
  ponselLuar.scale.setScalar(ponselLuarSkala);
  ponselLuar.visible = false;
  /* Posisi awalnya disetel di sini, sama persis dengan titik mulai tween-nya
     di bawah. Tanpa ini ponselnya berdiri di 0,0,0, yaitu tengah layar, dan
     karena visible dinyalakan sedikit lebih dulu daripada tween-nya mulai,
     ada jeda saat ponselnya terlihat menggantung di tengah bingkai sebelum
     melompat ke bawah layar untuk memulai gerakan masuknya. */
  ponselLuar.position.set(0.1, -2.9, A.hZ + 0.05);
  ponselLuar.rotation.set(0.1, -0.8, 0.4);
  const angkatPonsel = new THREE.Group();
  akar.add(angkatPonsel);
  angkatPonsel.add(ponselLuar);
  const grupPonsel = new THREE.Group();
  ponselLuar.add(grupPonsel);

  const badan = new THREE.Mesh(
    new THREE.ExtrudeGeometry(bentukBulat(L_HP, T_HP, R_HP), {
      depth: D_HP - 0.03, bevelEnabled: true,
      bevelThickness: 0.015, bevelSize: 0.015, bevelSegments: 4,
      curveSegments: 20,
    }),
    new THREE.MeshStandardMaterial({ color: 0x1B2A26, roughness: 0.42, metalness: 0.62 })
  );
  badan.position.z = -D_HP / 2;
  grupPonsel.add(badan);

  // Rangka samping dengan kilau lebih tinggi. Tanpa ini badannya terbaca
  // seperti satu balok plastik; garis terang di tepinya yang membuatnya
  // terbaca sebagai perangkat.
  const rangka = new THREE.Mesh(
    new THREE.ExtrudeGeometry(bentukBulat(L_HP + 0.012, T_HP + 0.012, R_HP + 0.006), {
      depth: D_HP * 0.44, bevelEnabled: true,
      bevelThickness: 0.006, bevelSize: 0.006, bevelSegments: 3,
      curveSegments: 20,
    }),
    new THREE.MeshStandardMaterial({ color: 0x9FB3AD, roughness: 0.22, metalness: 0.95 })
  );
  rangka.position.z = -D_HP * 0.22;
  grupPonsel.add(rangka);

  function geometriLayar(l, t, r) {
    const g = new THREE.ShapeGeometry(bentukBulat(l, t, r), 20);
    const pos = g.attributes.position;
    const uv = [];
    for (let i = 0; i < pos.count; i++) {
      uv.push((pos.getX(i) + l / 2) / l, (pos.getY(i) + t / 2) / t);
    }
    g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
    return g;
  }

  /* Jendela bidik yang sebenarnya.
     Layarnya bukan gambar tempelan: ada kamera kedua yang dipasang di modul
     kamera di punggung ponsel, menghadap ke arah yang sama dengan punggung
     itu. Apa yang dilihatnya dirender ke tekstur, dan tekstur itulah yang
     dipasang di layar. Jadi kalau ponselnya berputar, isi layarnya ikut
     bergeser, karena memang benar-benar melihat piringnya. */
  const sasaran = new THREE.WebGLRenderTarget(440, 940, {
    minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter,
  });
  if ('colorSpace' in sasaran.texture) sasaran.texture.colorSpace = THREE.SRGBColorSpace;

  const kameraBidik = new THREE.PerspectiveCamera(64, L_LAYAR / T_LAYAR, 0.1, 60);
  kameraBidik.position.set(-L_HP * 0.22, T_HP * 0.3, -D_HP);
  grupPonsel.add(kameraBidik);

  // Tiap bingkai kamera ini diarahkan ke piring. Menyetelnya sekali saja
  // tidak cukup: ponselnya bergerak dan berputar sepanjang adegan, dan kalau
  // arahnya tidak ikut, piringnya keluar dari bidikan di tengah jalan.
  const titikPiring = new THREE.Vector3();
  function arahkanBidik() {
    grupPiring.getWorldPosition(titikPiring);
    kameraBidik.lookAt(titikPiring);
  }

  const layar = new THREE.Mesh(
    geometriLayar(L_LAYAR, T_LAYAR, R_LAYAR),
    new THREE.MeshBasicMaterial({ map: sasaran.texture })
  );
  layar.position.z = D_HP / 2 + 0.002;
  grupPonsel.add(layar);

  // Lapisan antarmuka di atas jendela bidik: bingkai bidik, garis sapuan,
  // lalu panel hasil. Transparan, jadi jendela bidiknya tetap terlihat.
  const kanvasUI = document.createElement('canvas');
  kanvasUI.width = 440; kanvasUI.height = 940;
  const ui = kanvasUI.getContext('2d');
  const teksturUI = new THREE.CanvasTexture(kanvasUI);
  if ('colorSpace' in teksturUI) teksturUI.colorSpace = THREE.SRGBColorSpace;

  const lapisUI = new THREE.Mesh(
    geometriLayar(L_LAYAR, T_LAYAR, R_LAYAR),
    new THREE.MeshBasicMaterial({ map: teksturUI, transparent: true })
  );
  lapisUI.position.z = D_HP / 2 + 0.004;
  grupPonsel.add(lapisUI);

  // Poni dan modul kamera di punggung.
  const poni = new THREE.Mesh(
    geometriLayar(L_HP * 0.34, L_HP * 0.1, L_HP * 0.05),
    new THREE.MeshBasicMaterial({ color: 0x0B1512 })
  );
  poni.position.set(0, T_HP * 0.395, D_HP / 2 + 0.006);
  grupPonsel.add(poni);

  const modul = new THREE.Mesh(
    new THREE.ExtrudeGeometry(bentukBulat(L_HP * 0.54, L_HP * 0.54, L_HP * 0.16), {
      depth: 0.03, bevelEnabled: true, bevelThickness: 0.006,
      bevelSize: 0.006, bevelSegments: 2, curveSegments: 14,
    }),
    new THREE.MeshStandardMaterial({ color: 0x24332E, roughness: 0.35, metalness: 0.7 })
  );
  modul.position.set(-L_HP * 0.22, T_HP * 0.3, -D_HP - 0.03);
  modul.rotation.y = Math.PI;
  grupPonsel.add(modul);

  const kacaLensa = new THREE.MeshStandardMaterial({
    color: 0x0A1210, roughness: 0.08, metalness: 0.9,
  });
  const cincinLensa = new THREE.MeshStandardMaterial({
    color: 0x7E918C, roughness: 0.25, metalness: 0.95,
  });
  [[-0.12, 0.11], [0.11, 0.11], [-0.005, -0.12]].forEach(([lx, ly]) => {
    const cincin = new THREE.Mesh(new THREE.CylinderGeometry(0.095, 0.095, 0.03, 24), cincinLensa);
    cincin.rotation.x = Math.PI / 2;
    cincin.position.set(-L_HP * 0.22 + lx, T_HP * 0.3 + ly, -D_HP - 0.05);
    grupPonsel.add(cincin);
    const kaca = new THREE.Mesh(new THREE.CylinderGeometry(0.062, 0.062, 0.034, 24), kacaLensa);
    kaca.rotation.x = Math.PI / 2;
    kaca.position.set(-L_HP * 0.22 + lx, T_HP * 0.3 + ly, -D_HP - 0.056);
    grupPonsel.add(kaca);
  });

  /* ----- antarmuka layar ----- */
  const keadaan = { tahap: 'bidik', sapu: 0, angka: 0, indeks: 0 };

  function sudutBulat(c, x, y, l, t, r) {
    c.beginPath();
    c.moveTo(x + r, y);
    c.arcTo(x + l, y, x + l, y + t, r);
    c.arcTo(x + l, y + t, x, y + t, r);
    c.arcTo(x, y + t, x, y, r);
    c.arcTo(x, y, x + l, y, r);
    c.closePath();
  }

  function gambarUI() {
    const W = kanvasUI.width, H = kanvasUI.height;
    ui.clearRect(0, 0, W, H);

    if (keadaan.tahap === 'bidik' || keadaan.tahap === 'pindai') {
      const m = 54, p = 74;
      ui.strokeStyle = '#2FE3CE';
      ui.lineWidth = 7;
      ui.lineCap = 'round';
      [[m, m, 1, 1], [W - m, m, -1, 1], [m, H - m, 1, -1], [W - m, H - m, -1, -1]]
        .forEach(([x, y, sx, sy]) => {
          ui.beginPath();
          ui.moveTo(x + sx * p, y);
          ui.lineTo(x, y);
          ui.lineTo(x, y + sy * p);
          ui.stroke();
        });

      if (keadaan.tahap === 'pindai') {
        const y = m + keadaan.sapu * (H - m * 2);
        const g = ui.createLinearGradient(0, y - 90, 0, y + 90);
        g.addColorStop(0, 'rgba(47,227,206,0)');
        g.addColorStop(0.5, 'rgba(47,227,206,0.5)');
        g.addColorStop(1, 'rgba(47,227,206,0)');
        ui.fillStyle = g;
        ui.fillRect(m, y - 90, W - m * 2, 180);
        ui.strokeStyle = '#2FE3CE';
        ui.lineWidth = 5;
        ui.beginPath(); ui.moveTo(m, y); ui.lineTo(W - m, y); ui.stroke();
      }

      ui.fillStyle = 'rgba(8,22,19,0.72)';
      sudutBulat(ui, W / 2 - 160, H - 196, 320, 62, 31);
      ui.fill();
      ui.fillStyle = '#EAFBF7';
      ui.font = '500 27px Poppins, sans-serif';
      ui.textAlign = 'center';
      ui.fillText(keadaan.tahap === 'pindai' ? 'Membaca piring...' : 'Arahkan ke piring',
        W / 2, H - 156);
      return;
    }

    // Tahap hasil: layar penuh, angka besar, tiap lauk satu baris.
    const d = daftar[keadaan.indeks];
    ui.fillStyle = '#FFFFFF';
    sudutBulat(ui, 0, 0, W, H, 54);
    ui.fill();

    /* Isi layar mulai di bawah poni.

       Poni digambar di y = T_HP*0,395 setinggi L_HP*0,1; terhadap kanvas
       layar setinggi 940 itu menempati 65px sampai 112px dari atas. Baris
       pertama dulu digambar di garis dasar 92px, jadi tulisannya tertutup
       poni. ATAS_AMAN memberi jarak sekaligus mencatat angkanya, supaya
       perubahan ukuran ponsel nanti tidak diam-diam menabrak lagi. */
    const ATAS_AMAN = 150;

    ui.textAlign = 'left';
    ui.fillStyle = '#6B7F7A';
    ui.font = '500 23px Poppins, sans-serif';
    ui.fillText('Hasil scan', 44, ATAS_AMAN + 18);

    ui.fillStyle = '#0A857C';
    ui.font = '700 86px Fredoka, Poppins, sans-serif';
    ui.fillText(Math.round(keadaan.angka).toLocaleString('id-ID'), 44, ATAS_AMAN + 112);
    ui.fillStyle = '#6B7F7A';
    ui.font = '500 27px Poppins, sans-serif';
    ui.fillText('g CO2', 44, ATAS_AMAN + 154);

    let y = ATAS_AMAN + 216;
    ui.font = '500 27px Poppins, sans-serif';
    for (const it of d.item) {
      ui.fillStyle = '#132522';
      ui.fillText(it.nama, 44, y);
      ui.textAlign = 'right';
      ui.fillStyle = '#445A55';
      ui.fillText(it.gram + ' g', W - 44, y);
      ui.textAlign = 'left';
      ui.strokeStyle = '#E4EFEC';
      ui.lineWidth = 2;
      ui.beginPath(); ui.moveTo(44, y + 24); ui.lineTo(W - 44, y + 24); ui.stroke();
      y += 70;
    }

    if (d.saran_teks) {
      ui.font = '500 24px Poppins, sans-serif';
      const baris = [];
      let kini = '';
      for (const k of d.saran_teks.split(' ')) {
        if (kini && ui.measureText(kini + k).width > W - 136) { baris.push(kini); kini = ''; }
        kini += k + ' ';
      }
      if (kini.trim()) baris.push(kini);

      const tinggi = baris.length * 34 + 36;
      ui.fillStyle = '#E2F6F2';
      sudutBulat(ui, 44, y + 14, W - 88, tinggi, 22);
      ui.fill();
      ui.fillStyle = '#064D47';
      baris.forEach((b, i) => ui.fillText(b.trim(), 68, y + 54 + i * 34));
    }
    teksturUI.needsUpdate = true;
  }

  function perbaruiUI() { gambarUI(); teksturUI.needsUpdate = true; }
  perbaruiUI();

  /* ----- label dan keping ----- */
  function kanvasLabel(nama, gram) {
    const c = document.createElement('canvas');
    const x = c.getContext('2d');
    x.font = '600 30px Fredoka, Poppins, sans-serif';
    const l1 = x.measureText(nama).width;
    x.font = '700 34px Fredoka, Poppins, sans-serif';
    const l2 = x.measureText(gram + ' g CO2').width;
    c.width = Math.ceil(Math.max(l1, l2)) + 64;
    c.height = 122;
    const g = c.getContext('2d');
    g.fillStyle = '#FFFFFF';
    sudutBulat(g, 0, 0, c.width, c.height, 26);
    g.fill();
    g.fillStyle = '#132522';
    g.font = '600 30px Fredoka, Poppins, sans-serif';
    g.fillText(nama, 32, 48);
    g.fillStyle = '#0A857C';
    g.font = '700 34px Fredoka, Poppins, sans-serif';
    g.fillText(gram + ' g CO2', 32, 94);
    return c;
  }

  function kanvasKeping(teks) {
    const c = document.createElement('canvas');
    const x = c.getContext('2d');
    x.font = '700 42px Fredoka, Poppins, sans-serif';
    c.width = Math.ceil(x.measureText(teks).width) + 70;
    c.height = 96;
    const g = c.getContext('2d');
    g.fillStyle = '#F0A92B';
    sudutBulat(g, 0, 0, c.width, c.height, 48);
    g.fill();
    g.fillStyle = '#4A2E05';
    g.font = '700 42px Fredoka, Poppins, sans-serif';
    g.textAlign = 'center';
    g.fillText(teks, c.width / 2, 63);
    return c;
  }

  function sprite(kanvasSumber, tinggi) {
    const t = new THREE.CanvasTexture(kanvasSumber);
    if ('colorSpace' in t) t.colorSpace = THREE.SRGBColorSpace;
    const s = new THREE.Sprite(new THREE.SpriteMaterial({
      map: t, transparent: true, opacity: 0, depthTest: false,
    }));
    s.scale.set(tinggi * (kanvasSumber.width / kanvasSumber.height), tinggi, 1);
    return s;
  }

  const label = daftar[0].item.slice(0, 3).map((it) => {
    const s = sprite(kanvasLabel(it.nama, it.gram), 0.52);
    akar.add(s);
    return s;
  });

  const keping = Array.from({ length: 6 }, () => {
    const s = sprite(kanvasKeping('+12 XP'), 0.28);
    akar.add(s);
    return s;
  });

  /* ----- garis waktu -----
     Panjangnya 6,3 satuan. Enam satuan pertama satu babak masing-masing,
     sisanya untuk mengosongkan panggung sebelum bagian berikutnya naik. */
  const TOTAL = 6.3;

  akar.position.y = 0.3;
  grupPiring.position.set(0, 0, 0);
  grupPiring.scale.setScalar(0.86);

  const tl = gsap.timeline({
    scrollTrigger: {
      trigger: panjang, start: 'top top', end: 'bottom bottom',
      scrub: 0.65, invalidateOnRefresh: true,
    },
  });

  // Babak 0 ke 1: piring berputar di tempat dan sedikit membesar.
  tl.to(grupPiring.rotation, { z: -0.9, duration: 1, ease: 'none' }, 0)
    .to(grupPiring.scale, { x: 0.98, y: 0.98, z: 0.98, duration: 1, ease: 'power1.inOut' }, 0)
    .to(akar.position, { y: 0.02, duration: 1, ease: 'power1.inOut' }, 0);

  // Babak 1 ke 2: piring mundur ke kiri-belakang, ponsel naik dari bawah
  // bingkai sambil berputar tegak dan berhenti di depan piring.
  tl.to(grupPiring.rotation, { z: -2.2, duration: 1.1, ease: 'none' }, 1)
    .to(grupPiring.position, { x: 0, y: A.pY, z: A.pZ, duration: 1.1, ease: 'power2.inOut' }, 1)
    .to(grupPiring.scale, { x: A.pSkala, y: A.pSkala, z: A.pSkala, duration: 1.1, ease: 'power2.inOut' }, 1);

  /* Satu-satunya onUpdate garis waktu ini.

     tl.eventCallback hanya menyimpan satu callback per peristiwa: memanggilnya
     lagi dengan 'onUpdate' akan menimpa yang ini, bukan menambahkannya. Jadi
     apa pun yang perlu diturunkan dari posisi gulir harus ikut di sini.

     1. Terlihat atau tidaknya ponsel. Dengan callback sekali jalan, menggulir
        balik melewati titik itu tidak mengembalikan keadaannya, jadi ponselnya
        tetap tergambar di bagian hero dan melintasi taglinenya. onUpdate
        dipanggil ke dua arah, jadi keadaannya selalu cocok dengan yang dilihat.

     2. Takarir di bawah ambang disembunyikan betulan, bukan dibiarkan memudar
        sampai nol. Teks di opasitas 0,05 sampai 0,1 di atas foto piring tidak
        terbaca sebagai teks yang sedang pergi, melainkan sebagai noda; dan
        karena animasinya discrub, selalu ada posisi gulir yang membekukannya
        di sana. visibility:hidden juga melepas lapisan kompositnya, sehingga
        tidak ada sisa gambar yang bisa tertinggal saat gulirannya melambat.

        Ambangnya tinggi dengan sengaja. Dicoba di 0,15 dulu dan masih jelek:
        apa pun di antara 0,15 dan 0,3 tetap tergambar, dan di atas foto piring
        pita itu persis yang terbaca sebagai noda. Di 0,7 takarirnya selalu
        jelas ada atau jelas tidak, tidak pernah di antaranya.

        Yang membuat potongan setinggi itu tidak terasa adalah fade-nya yang
        cuma 0,05 satuan: dari 1 ke 0,7 lalu putus memakan sekitar 15 piksel
        guliran, dan gerakan tegaknya menutupi sisanya. */
  const AMBANG_TAMPAK = 0.7;
  tl.eventCallback('onUpdate', () => {
    const adaPonsel = tl.time() >= 1.05;
    if (ponselLuar.visible !== adaPonsel) ponselLuar.visible = adaPonsel;
    for (const b of babak) {
      const mau = +getComputedStyle(b).opacity >= AMBANG_TAMPAK ? 'visible' : 'hidden';
      if (b.style.visibility !== mau) b.style.visibility = mau;
    }
  });
  /* Ponsel berhenti di atas piring, bukan di sebelahnya.

     Susunan sebelumnya menaruh piring di kiri dan ponsel di kanan, sejajar,
     dan di layar ponsel itu muncul piringnya. Yang terbaca: dua benda
     berdampingan, dan entah kenapa salah satunya menampilkan yang lain.
     Tidak ada yang terbaca sebagai memindai.

     Sekarang piringnya di bawah tengah dan ponselnya melayang di depan-atas
     piring, badannya didongakkan 0,34 radian sehingga punggungnya, tempat
     modul kameranya, menghadap turun ke piring. Layarnya tetap menghadap
     penonton supaya angkanya terbaca. Itu posisi orang memotret makanan di
     meja, dan yang terlihat di layar memang yang sedang dilihat kameranya. */
  tl.fromTo(ponselLuar.position,
    { x: 0.1, y: -2.9, z: A.hZ + 0.05 },
    { x: 0.04, y: A.hY, z: A.hZ, duration: 1.05, ease: 'power2.out' }, 1.05);
  tl.fromTo(ponselLuar.rotation,
    { x: 0.1, y: -0.8, z: 0.4 },
    { x: -0.34, y: 0.03, z: 0, duration: 1.05, ease: 'power2.out' }, 1.05);

  // Babak 2 ke 3: tiap lauk terbang keluar dari piring.
  const tujuanLabel = [
    { x: 2.46, y: -0.18 }, { x: 2.46, y: -1.08 }, { x: 2.46, y: -1.98 },
  ];
  label.forEach((s, i) => {
    const t = tujuanLabel[i] || tujuanLabel[0];
    tl.fromTo(s.position,
      { x: 0, y: A.pY + 0.03, z: A.pZ + 0.3 },
      { x: t.x, y: t.y, z: 0.8, duration: 0.6, ease: 'back.out(1.5)' }, 2.95 + i * 0.16)
      .fromTo(s.material, { opacity: 0 }, { opacity: 1, duration: 0.3 }, 2.95 + i * 0.16);
  });

  // Babak 3 ke 4: ponsel maju sedikit sambil hasilnya muncul.
  tl.to(ponselLuar.position, { x: 0.02, y: A.hY - 0.07, z: A.hZ + 0.25, duration: 0.9, ease: 'power2.inOut' }, 3.95)
    .to(ponselLuar.rotation, { x: -0.16, y: 0, duration: 0.9, ease: 'power2.inOut' }, 3.95);

  // Label menepi supaya tidak menumpuk dengan keping XP.
  label.forEach((s, i) => {
    tl.to(s.material, { opacity: 0, duration: 0.3 }, 4.6 + i * 0.05);
  });

  // Babak 4 ke 5: keping XP meledak ke arah kamera. Tujuannya dihitung dari
  // bingkai kamera: setengah tinggi yang terlihat pada jarak z adalah
  // (jarak kamera - z) * tan(21 derajat), dikurangi tinggi akar dan setengah
  // tinggi kepingnya sendiri.
  const jalurKeping = [
    { x: -1.95, y: -0.1, z: 2.4 }, { x: 1.98, y: 0.02, z: 2.1 },
    { x: -1.7, y: -1.12, z: 2.6 }, { x: 1.78, y: -1.0, z: 1.9 },
    { x: -1.2, y: 0.84, z: 2.8 }, { x: 1.28, y: 0.92, z: 2.2 },
  ];
  keping.forEach((s, i) => {
    const j = jalurKeping[i % jalurKeping.length];
    tl.fromTo(s.position,
      { x: 0.04, y: A.hY - 0.09, z: A.hZ - 0.15 },
      { x: j.x, y: j.y, z: j.z, duration: 0.55, ease: 'power1.out' }, 5.0 + i * 0.05)
      .fromTo(s.material, { opacity: 0 }, { opacity: 1, duration: 0.22 }, 5.0 + i * 0.05)
      .to(s.material, { opacity: 0, duration: 0.3 }, 5.46 + i * 0.05);
  });

  /* Penutup adegan: piring menyerbu lensa sampai menutup layar.

     Dua versi sebelumnya salah dengan cara yang berlawanan. Yang pertama
     meninggalkan piring dan ponsel diam di tengah lalu bagian berikutnya naik
     menutupi keduanya. Yang kedua membuang keduanya keluar bingkai, dan
     layarnya jadi kosong melompong beberapa ratus piksel sebelum bagian
     berikutnya datang.

     Sekarang ponselnya saja yang pergi, tugasnya memang sudah selesai, dan
     piringnya maju ke arah kamera sampai lingkarannya lebih besar daripada
     diagonal bingkai. Jadi di detik bagian berikutnya mulai naik, layarnya
     penuh piring, bukan ruang kosong.

     Ukurannya dihitung, bukan dikira: pada z 4,6 setengah tinggi bingkai
     adalah (6 - 4,6) x tan 21 derajat = 0,54, setengah lebarnya 0,80 pada
     rasio 1,49, jadi setengah diagonalnya 0,96. Jari-jari piring 1,45 kali
     skala, maka skala 0,67 sudah cukup menutup. Dipakai 3,2 supaya tetap
     menutup di layar yang jauh lebih lebar sekalipun. */
  tl.to(ponselLuar.position, { x: 1.6, y: 4.2, z: 1.0, duration: 0.5, ease: 'power2.in' }, 5.62)
    .to(ponselLuar.rotation, { y: -1.1, z: -0.34, duration: 0.5, ease: 'power2.in' }, 5.62)
    .to(ponselLuar.scale, { x: 0.52, y: 0.52, z: 0.52, duration: 0.5, ease: 'power2.in' }, 5.62);

  tl.to(grupPiring.position, { x: 0, y: -0.1, z: 4.6, duration: 0.5, ease: 'power2.in' }, 5.68)
    .to(grupPiring.scale, { x: 2.2, y: 2.2, z: 2.2, duration: 0.5, ease: 'power2.in' }, 5.68)
    // Bayangannya dipadamkan: pada jarak sedekat itu ia jadi bidang gelap
    // selebar layar di belakang piringnya.
    .to(bayang.material, { opacity: 0, duration: 0.3, ease: 'power2.in' }, 5.68);

  // Setelah menutup, piringnya larut ke warna halaman. Teksturnya 640 piksel,
  // dan selebar layar ia jadi bubur. Menutup lalu larut berarti layarnya tidak
  // pernah kosong, tapi juga tidak pernah berhenti di gambar yang pecah.
  tl.to(bahanPiring, { opacity: 0, duration: 0.24, ease: 'power1.inOut' }, 6.06);

  // Takarir ikut garis waktu yang sama, bukan pemicu sendiri-sendiri.
  // Dengan pemicu terpisah, start-nya diukur terhadap layar, bukan terhadap
  // kemajuan garis waktu, jadi keenamnya menyala berbarengan.
  gsap.set(babak, { opacity: 0, y: 24 });
  // Babak pertama sudah terbaca sejak layar pertama, tidak perlu menunggu
  // digulir: ia bagian dari layar pembuka, bukan babak yang datang kemudian.
  gsap.set(babak[0], { opacity: 1, y: 0 });
  /* Perpindahannya dibuat pendek, dan ini soal keterbacaan, bukan selera.

     Animasi ini discrub: posisi garis waktunya ditentukan posisi gulir, jadi
     pengguna bisa berhenti di mana saja dan diam di sana. Di mana pun fade
     masih berjalan, ada posisi gulir yang membekukan takarir di opasitas
     rendah. Dengan fade 0,18 satuan, terukur ada posisi yang menahannya di
     0,05: teksnya tidak hilang dan tidak terbaca, cuma mengambang samar di
     atas foto piring seperti noda.

     Jalan keluarnya memperpendek fade-nya, bukan mengubah lengkungnya.
     Pita samar itu sebanding dengan lamanya fade, jadi 0,18 jadi 0,09
     memangkasnya setengah, dan sisanya terlalu sempit untuk diparkiri.

     Serah-terimanya tetap pas bertemu: takarir i-1 pergi di (i-1)+0,89 selama
     0,09 dan habis tepat di i-0,02, saat takarir i mulai datang. Kalau
     salah satu angka diubah, ketiganya harus ikut. */
  const DATANG = 0.07;
  const PERGI = 0.05;
  babak.forEach((b, i) => {
    if (i > 0) tl.to(b, { opacity: 1, y: 0, duration: DATANG, ease: 'power2.out' }, i - 0.02);
    const keluar = i === babak.length - 1 ? 5.85 : (i + 1) - 0.02 - PERGI;
    tl.to(b, { opacity: 0, y: -24, duration: PERGI, ease: 'power2.in' }, keluar);
  });

  /* Pengangkatan adegan, dihitung dari takarir yang sebenarnya.

     Tinggi takarir tidak tetap: judul yang terlipat dua baris lebih tinggi
     daripada yang satu baris, dan berapa barisnya tergantung lebar layar.
     Jadi satu angka yang dipatok selalu meleset di sebagian ukuran. Di sini
     tepi atas .babak-teks diukur langsung, lalu dihitung berapa dunia yang
     perlu digeser supaya tepi bawah piring berhenti di atasnya.

     Di layar lebar takarirnya ada di kolom kiri, jadi tidak ada yang perlu
     diangkat dan nilainya nol.

     Pengangkatannya ditahan supaya ujung atas ponsel tidak masuk ke balik
     bilah: kalau takarirnya sangat tinggi, yang mengalah jaraknya ke
     takarir, bukan ponselnya yang hilang separuh. */
  const JARI_PIRING = 1.45;
  const SISA_TAKARIR = 24;
  const SISA_BILAH = 16;

  function pasangAngkat() {
    if (!tegak) {
      angkatPiring.position.y = 0;
      angkatPonsel.position.y = 0;
      return;
    }
    const teks = document.getElementById('babakTeks');
    const bilah = document.querySelector('.atas');
    if (!teks) return;

    const H = innerHeight;
    const tan = Math.tan((kamera.fov / 2) * Math.PI / 180);
    const dP = kamera.position.z - A.pZ;
    const dH = kamera.position.z - A.hZ;
    const keLayar = (y, d) => H / 2 * (1 - y / (tan * d));
    const keDunia = (px, d) => px * 2 * tan * d / H;

    const bawahPiring = keLayar(A.pY - JARI_PIRING * A.pSkala, dP);
    let naik = bawahPiring - (teks.getBoundingClientRect().top - SISA_TAKARIR);
    if (naik <= 0) {
      angkatPiring.position.y = 0;
      angkatPonsel.position.y = 0;
      return;
    }

    const atasPonsel = keLayar(A.hY + T_HP / 2 * A.hSkala, dH);
    const bawahBilah = bilah ? bilah.getBoundingClientRect().bottom : 0;
    naik = Math.min(naik, Math.max(0, atasPonsel - bawahBilah - SISA_BILAH));

    angkatPiring.position.y = keDunia(naik, dP);
    angkatPonsel.position.y = keDunia(naik, dH);
  }

  pasangAngkat();

  const petunjuk = document.getElementById('petunjuk');
  if (petunjuk) tl.to(petunjuk, { opacity: 0, duration: 0.2 }, 0.1);

  tl.totalDuration(TOTAL);

  /* ----- gelung gambar ----- */
  let jalan = false;
  let jam = 0;

  function perlubidik() {
    return ponselLuar.visible && keadaan.tahap !== 'hasil';
  }

  const MULAI_PINDAI = 2.05;
  const MULAI_HASIL = 3.95;

  function tahapDariWaktu() {
    const w = tl.time();
    let tahap, sapu = 0, angka = 0;

    if (w < MULAI_PINDAI) {
      tahap = 'bidik';
    } else if (w < MULAI_HASIL) {
      tahap = 'pindai';
      sapu = Math.min(1, Math.max(0, (w - 2.1) / 0.85));
    } else {
      tahap = 'hasil';
      const maju = Math.min(1, Math.max(0, (w - 3.98) / 0.9));
      // Melambat di ujung, seperti penghitung yang mengunci di angka akhir.
      angka = daftar[keadaan.indeks].total * (1 - (1 - maju) * (1 - maju));
    }

    // Digambar ulang hanya saat ada yang benar-benar berubah. Menggambar tiap
    // bingkai berarti menulis ulang tekstur 440x940 enam puluh kali sedetik
    // untuk hasil yang sama persis.
    const berubah =
      tahap !== keadaan.tahap ||
      Math.abs(sapu - keadaan.sapu) > 0.004 ||
      Math.abs(angka - keadaan.angka) > 0.5;
    if (!berubah) return;

    keadaan.tahap = tahap;
    keadaan.sapu = sapu;
    keadaan.angka = angka;
    perbaruiUI();
  }

  function gambar(t) {
    if (!jalan) return;
    requestAnimationFrame(gambar);
    const dt = Math.min((t - jam) / 1000 || 0, 0.05);
    jam = t;

    // Gerak kecil yang jalan sendiri, di atas gerak yang dikendalikan gulir.
    // Keduanya ada: yang besar ikut gulir, yang halus terus hidup.
    tahapDariWaktu();

    putaranPiring.rotation.z = -t / 1000 * 0.055;
    grupPonsel.position.y = Math.sin(t / 1100) * 0.028;
    grupPonsel.rotation.z = Math.sin(t / 1700) * 0.012;

    if (perlubidik()) {
      // Ponsel disembunyikan selama render jendela bidik, kalau tidak ia
      // menutupi pandangannya sendiri ke piring. Label dan keping juga, kalau
      // tidak tulisan melayang itu ikut terfoto oleh kameranya.
      arahkanBidik();
      ponselLuar.visible = false;
      for (const s2 of label) s2.visible = false;
      for (const s2 of keping) s2.visible = false;
      adegan.background = warnaBg;
      perender.setRenderTarget(sasaran);
      perender.render(adegan, kameraBidik);
      perender.setRenderTarget(null);
      adegan.background = null;
      ponselLuar.visible = true;
      for (const s2 of label) s2.visible = true;
      for (const s2 of keping) s2.visible = true;
    }

    perender.render(adegan, kamera);
  }

  const pengamat = new IntersectionObserver((baris) => {
    const terlihat = baris.some((b) => b.isIntersecting);
    kanvas.style.visibility = terlihat ? 'visible' : 'hidden';
    if (terlihat && !jalan) { jalan = true; jam = performance.now(); requestAnimationFrame(gambar); }
    if (!terlihat) jalan = false;
  }, { rootMargin: '120px' });
  pengamat.observe(panjang);

  addEventListener('resize', () => {
    pasangKamera();
    // Sesudah pasangKamera, bukan sebelumnya: pasangAngkat membaca jarak
    // kamera yang baru untuk mengubah piksel jadi satuan dunia.
    pasangAngkat();
    perender.setSize(innerWidth, innerHeight, false);
    ScrollTrigger.refresh();
  });

  // Piring di bagian bawah halaman dan piring di panggung memakai gambar yang
  // sama. Kalau pembaca menggantinya di bawah lalu menggulir balik ke atas,
  // yang di panggung ikut berganti.
  document.addEventListener('piring:ganti', (e) => {
    const i = e.detail.indeks;
    if (!daftar[i]) return;
    keadaan.indeks = i;
    bahanPiring.map = ambilTekstur(daftar[i].berkas);
    bahanPiring.needsUpdate = true;
    perbaruiUI();
  });

  if (cukupLebar.matches) ScrollTrigger.refresh();
}

if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', pasangPanggung);
} else {
  pasangPanggung();
}


/* Bilah atas menyingkir saat menggulir turun, kembali saat menggulir naik.

   Bilahnya mengambang di atas isi halaman, jadi apa pun yang lewat di
   belakangnya tertutup. Di section "Semua ini sudah ada angkanya" itu terasa:
   jarak judulnya ke bilah cuma 10 piksel saat section itu pas di atas, jadi
   menggulir sedikit saja sudah menyembunyikan judulnya, dan yang tersisa di
   layar cuma paragraf yang terpenggal.

   Menambah padding section tidak menyelesaikannya, karena masalahnya bukan di
   satu posisi melainkan di sepanjang guliran. Yang menyelesaikan adalah
   bilahnya tidak ada di sana saat pengguna sedang membaca ke bawah.

   Ambang 10 piksel menyaring guncangan kecil, dan di bawah 140 piksel
   bilahnya selalu ada supaya bagian atas halaman tidak pernah kehilangan
   tombol masuk dan daftar. */
(function bilahMenyingkir() {
  const bilah = document.querySelector('.atas');
  if (!bilah) return;
  const AMBANG = 10;
  const SELALU_TAMPAK = 140;
  let terakhir = scrollY;
  let menunggu = false;

  function periksa() {
    menunggu = false;
    const y = scrollY;
    const beda = y - terakhir;
    if (Math.abs(beda) < AMBANG) return;
    terakhir = y;
    bilah.classList.toggle('atas-pergi', beda > 0 && y > SELALU_TAMPAK);
  }

  addEventListener('scroll', () => {
    if (menunggu) return;
    menunggu = true;
    requestAnimationFrame(periksa);
  }, { passive: true });
})();
