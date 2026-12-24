/* =========================================================
   HALAMAN DEPAN SUAP.IN — PANGGUNG 3D DAN PEMILIH PIRING

   Berkas ini menambahkan dua hal, dan keduanya terpisah supaya satu yang
   gagal tidak menjatuhkan yang lain:

   1. Pemilih piring di bagian "coba sendiri". Ringan, tanpa 3D, jalan di
      mana saja.
   2. Panggung 3D bergulir dengan three.js. Hanya dipasang di layar lebar,
      saat WebGL tersedia, dan saat pengguna tidak meminta pengurangan gerak.

   Tanpa berkas ini halaman tetap lengkap: keenam babak tampil berurutan,
   keempat piring dan angkanya tampil sebagai daftar.
   ========================================================= */

const hematGerak = window.matchMedia('(prefers-reduced-motion: reduce)');
const cukupLebar = window.matchMedia('(min-width: 760px)');

/* =========================================================
   Kepala halaman: latar muncul setelah digulir
   ========================================================= */
(function kepala() {
  const atas = document.getElementById('atas');
  if (!atas) return;
  const perbarui = () => {
    atas.dataset.lengket = window.scrollY > 24 ? 'ya' : 'tidak';
  };
  perbarui();
  addEventListener('scroll', perbarui, { passive: true });
})();

/* =========================================================
   Pemilih piring

   Bisa digeser dengan jari atau tetikus, dan bisa dipakai lewat titik-titik
   di bawahnya yang merupakan tombol sungguhan, jadi keyboard tetap bisa.
   ========================================================= */
(function pemilihPiring() {
  const seret = document.getElementById('cobaSeret');
  const barisTombol = document.getElementById('cobaTombol');
  if (!seret || !barisTombol) return;

  const kartu = [...seret.querySelectorAll('.piring-kartu')];
  const tombol = [...barisTombol.querySelectorAll('.titik')];
  const hasil = [...document.querySelectorAll('.coba-hasil .hasil')];
  if (kartu.length < 2) return;

  let aktif = 0;

  function pilih(i) {
    aktif = (i + kartu.length) % kartu.length;
    kartu.forEach((k, n) => k.classList.toggle('aktif', n === aktif));
    hasil.forEach((h, n) => h.classList.toggle('aktif', n === aktif));
    tombol.forEach((t, n) => {
      t.classList.toggle('aktif', n === aktif);
      t.setAttribute('aria-pressed', String(n === aktif));
    });
  }

  tombol.forEach((t, n) => t.addEventListener('click', () => pilih(n)));

  /* Geser. Ambang 55 piksel dipilih supaya ketukan biasa dan gulir vertikal
     di ponsel tidak terbaca sebagai geseran; touch-action:pan-y di CSS yang
     menyerahkan gulir vertikal ke browser. */
  let mulaiX = null, sudahPindah = false;

  seret.addEventListener('pointerdown', (e) => {
    mulaiX = e.clientX;
    sudahPindah = false;
    seret.setPointerCapture(e.pointerId);
  });

  seret.addEventListener('pointermove', (e) => {
    if (mulaiX === null || sudahPindah) return;
    const dx = e.clientX - mulaiX;
    if (Math.abs(dx) > 55) {
      pilih(aktif + (dx < 0 ? 1 : -1));
      sudahPindah = true;
    }
  });

  const lepas = (e) => {
    mulaiX = null;
    if (e.pointerId !== undefined && seret.hasPointerCapture?.(e.pointerId)) {
      seret.releasePointerCapture(e.pointerId);
    }
  };
  seret.addEventListener('pointerup', lepas);
  seret.addEventListener('pointercancel', lepas);

  seret.addEventListener('keydown', (e) => {
    if (e.key === 'ArrowRight') { pilih(aktif + 1); e.preventDefault(); }
    if (e.key === 'ArrowLeft') { pilih(aktif - 1); e.preventDefault(); }
  });

  pilih(0);
})();

/* =========================================================
   Panggung 3D
   ========================================================= */
function adaWebGL() {
  try {
    const c = document.createElement('canvas');
    return !!(window.WebGLRenderingContext &&
      (c.getContext('webgl2') || c.getContext('webgl')));
  } catch (e) {
    return false;
  }
}

async function pasangPanggung() {
  const kanvas = document.getElementById('pentas');
  const panjang = document.getElementById('ceritaPanjang');
  const petunjuk = document.getElementById('petunjuk');
  const dataEl = document.getElementById('dataPiring');
  const jalurEl = document.getElementById('jalurPiring');
  if (!kanvas || !panjang || !dataEl || !jalurEl) return;
  if (!window.gsap || !window.ScrollTrigger) return;

  let piring;
  try {
    piring = JSON.parse(dataEl.textContent)[0];
    if (!piring) return;
  } catch (e) {
    return;
  }
  const dasar = JSON.parse(jalurEl.textContent).dasar;

  panjang.dataset.animasi = 'on';

  let THREE;
  try {
    THREE = await import('three');
  } catch (e) {
    delete panjang.dataset.animasi;
    return;
  }

  const babak = gsap.utils.toArray('.babak-teks > .babak');
  gsap.registerPlugin(ScrollTrigger);

  /* -------------------------------------------------------
     Dasar three.js
     ------------------------------------------------------- */
  const renderer = new THREE.WebGLRenderer({
    canvas: kanvas, alpha: true, antialias: true, powerPreference: 'low-power',
  });
  // Di layar 3x, membayar piksel ketiga tidak terlihat bedanya pada foto
  // tapi melipatgandakan beban isi layar.
  renderer.setPixelRatio(Math.min(devicePixelRatio || 1, 2));

  const scene = new THREE.Scene();
  const kamera = new THREE.PerspectiveCamera(42, 1, 0.1, 100);
  kamera.position.set(0, 0, 6);

  scene.add(new THREE.HemisphereLight(0xffffff, 0xBFD8CF, 1.15));
  const matahari = new THREE.DirectionalLight(0xffffff, 1.5);
  matahari.position.set(2.5, 4, 3.5);
  scene.add(matahari);

  function ukur() {
    const w = kanvas.clientWidth || innerWidth;
    const h = kanvas.clientHeight || innerHeight;
    renderer.setSize(w, h, false);
    kamera.aspect = w / h;
    // Di layar sempit-tinggi benda akan terpotong kalau jarak kameranya tetap,
    // karena bidang pandang vertikal yang dipatok. Kamera mundur sebanding
    // dengan seberapa sempit layarnya.
    kamera.position.z = 6 * Math.max(1, 1.35 / kamera.aspect);
    kamera.updateProjectionMatrix();
  }

  /* -------------------------------------------------------
     Piring
     ------------------------------------------------------- */
  // Seluruh benda duduk di satu grup yang digeser ke atas. Takarirnya memakai
  // sepertiga bawah layar; tanpa geseran ini piring dan ponsel jatuh tepat di
  // atas kalimatnya dan dua-duanya jadi susah dibaca.
  const akar = new THREE.Group();
  akar.position.y = 0.72;
  scene.add(akar);

  const grupPiring = new THREE.Group();
  akar.add(grupPiring);

  const tekstur = new THREE.TextureLoader().load(dasar + piring.berkas + '.webp', () => {
    kanvas.dataset.siap = 'ya';
    panjang.dataset.siap = 'ya';
  });
  tekstur.colorSpace = THREE.SRGBColorSpace;
  tekstur.anisotropy = Math.min(8, renderer.capabilities.getMaxAnisotropy());

  // Foto piringnya sudah punya pencahayaan sendiri, jadi materialnya tidak
  // ikut disinari lampu scene: kalau ikut, warnanya jadi dua kali tercahayai
  // dan nasi putihnya hangus.
  const mesPiring = new THREE.Mesh(
    new THREE.CircleGeometry(1.45, 72),
    new THREE.MeshBasicMaterial({ map: tekstur, transparent: true })
  );
  grupPiring.add(mesPiring);

  // Bayangan lembut supaya piringnya duduk di sesuatu, bukan mengambang.
  const bayangan = new THREE.Mesh(
    new THREE.CircleGeometry(1.6, 48),
    new THREE.MeshBasicMaterial({
      map: teksturBayangan(), transparent: true, depthWrite: false, opacity: 0,
    })
  );
  bayangan.position.z = -0.02;
  grupPiring.add(bayangan);

  function teksturBayangan() {
    const c = document.createElement('canvas');
    c.width = c.height = 128;
    const g = c.getContext('2d');
    const r = g.createRadialGradient(64, 64, 8, 64, 64, 62);
    r.addColorStop(0, 'rgba(90,140,120,.5)');
    r.addColorStop(1, 'rgba(90,140,120,0)');
    g.fillStyle = r;
    g.fillRect(0, 0, 128, 128);
    const t = new THREE.CanvasTexture(c);
    t.colorSpace = THREE.SRGBColorSpace;
    return t;
  }

  /* -------------------------------------------------------
     Ponsel: badan bersudut bulat yang benar-benar punya tebal
     ------------------------------------------------------- */
  const grupPonsel = new THREE.Group();
  grupPonsel.visible = false;
  akar.add(grupPonsel);

  const LEBAR_HP = 1.0, TINGGI_HP = 2.05, SUDUT_HP = 0.16;

  function bentukKotakBulat(w, h, r) {
    const s = new THREE.Shape();
    s.moveTo(-w / 2 + r, -h / 2);
    s.lineTo(w / 2 - r, -h / 2);
    s.quadraticCurveTo(w / 2, -h / 2, w / 2, -h / 2 + r);
    s.lineTo(w / 2, h / 2 - r);
    s.quadraticCurveTo(w / 2, h / 2, w / 2 - r, h / 2);
    s.lineTo(-w / 2 + r, h / 2);
    s.quadraticCurveTo(-w / 2, h / 2, -w / 2, h / 2 - r);
    s.lineTo(-w / 2, -h / 2 + r);
    s.quadraticCurveTo(-w / 2, -h / 2, -w / 2 + r, -h / 2);
    return s;
  }

  const geoBadan = new THREE.ExtrudeGeometry(
    bentukKotakBulat(LEBAR_HP, TINGGI_HP, SUDUT_HP),
    { depth: 0.07, bevelEnabled: true, bevelThickness: 0.012, bevelSize: 0.014, bevelSegments: 3, curveSegments: 14 }
  );
  geoBadan.center();
  grupPonsel.add(new THREE.Mesh(geoBadan, new THREE.MeshStandardMaterial({
    color: 0x16231F, roughness: 0.34, metalness: 0.55,
  })));

  // Layar
  const kLayar = document.createElement('canvas');
  kLayar.width = 460; kLayar.height = 940;
  const gLayar = kLayar.getContext('2d');
  const tekLayar = new THREE.CanvasTexture(kLayar);
  tekLayar.colorSpace = THREE.SRGBColorSpace;

  const mesLayar = new THREE.Mesh(
    new THREE.PlaneGeometry(LEBAR_HP - 0.085, TINGGI_HP - 0.085),
    new THREE.MeshBasicMaterial({ map: tekLayar })
  );
  mesLayar.position.z = 0.056;
  grupPonsel.add(mesLayar);

  /* -------------------------------------------------------
     Apa yang digambar di layar ponsel
     ------------------------------------------------------- */
  const keadaan = { tahap: 'kamera', pindai: 0, angka: 0, terakhir: '' };

  function layarPerluDigambar() {
    const kunci = keadaan.tahap + '|' + keadaan.pindai.toFixed(2) + '|' + Math.round(keadaan.angka);
    if (kunci === keadaan.terakhir) return false;
    keadaan.terakhir = kunci;
    return true;
  }

  function gambarLayar() {
    const W = kLayar.width, H = kLayar.height;
    const g = gLayar;
    g.clearRect(0, 0, W, H);

    if (keadaan.tahap === 'hasil') {
      g.fillStyle = '#FFFFFF';
      g.fillRect(0, 0, W, H);

      g.fillStyle = '#5B6B66';
      g.font = '600 26px Nunito, sans-serif';
      g.fillText('Hasil scan', 34, 74);

      g.fillStyle = '#0A857C';
      g.font = '700 108px Fredoka, Nunito, sans-serif';
      g.fillText(Math.round(keadaan.angka).toLocaleString('id-ID'), 32, 186);
      g.fillStyle = '#5B6B66';
      g.font = '600 28px Nunito, sans-serif';
      g.fillText('g CO2', 34, 228);

      let y = 290;
      g.font = '400 27px Nunito, sans-serif';
      for (const it of piring.item) {
        g.strokeStyle = '#E4E9E8';
        g.lineWidth = 2;
        g.beginPath(); g.moveTo(32, y - 32); g.lineTo(W - 32, y - 32); g.stroke();
        g.fillStyle = '#12201D';
        g.fillText(it.nama, 34, y);
        g.fillStyle = '#12201D';
        g.font = '700 27px Nunito, sans-serif';
        const t = it.gram + ' g';
        g.fillText(t, W - 34 - g.measureText(t).width, y);
        g.font = '400 27px Nunito, sans-serif';
        y += 64;
      }

      if (piring.saran) {
        g.fillStyle = '#E6FBFA';
        bulat(g, 28, y - 10, W - 56, 128, 22); g.fill();
        g.fillStyle = '#064D47';
        g.font = '700 25px Nunito, sans-serif';
        bungkus(g, 'Tukar ' + piring.saran.dari.toLowerCase() + ' dengan ' +
          piring.saran.ke.toLowerCase() + ': hemat ' + piring.saran.hemat + ' g.',
          50, y + 32, W - 100, 34);
      }
      tekLayar.needsUpdate = true;
      return;
    }

    // Jendela bidik: gelap, dengan empat sudut bingkai.
    g.fillStyle = '#0E1815';
    g.fillRect(0, 0, W, H);
    g.fillStyle = 'rgba(234,247,241,.1)';
    g.fillRect(0, 0, W, H);

    const m = 58, p = 74;
    g.strokeStyle = '#30D5C8';
    g.lineWidth = 9;
    g.lineCap = 'round';
    const sudut = [[m, m, 1, 1], [W - m, m, -1, 1], [m, H - m, 1, -1], [W - m, H - m, -1, -1]];
    for (const [x, y, sx, sy] of sudut) {
      g.beginPath();
      g.moveTo(x + sx * p, y); g.lineTo(x, y); g.lineTo(x, y + sy * p);
      g.stroke();
    }

    if (keadaan.tahap === 'pindai') {
      const y = m + (H - m * 2) * keadaan.pindai;
      const grad = g.createLinearGradient(0, y - 70, 0, y + 70);
      grad.addColorStop(0, 'rgba(48,213,200,0)');
      grad.addColorStop(.5, 'rgba(48,213,200,.55)');
      grad.addColorStop(1, 'rgba(48,213,200,0)');
      g.fillStyle = grad;
      g.fillRect(m, y - 70, W - m * 2, 140);
      g.strokeStyle = '#30D5C8'; g.lineWidth = 4;
      g.beginPath(); g.moveTo(m, y); g.lineTo(W - m, y); g.stroke();
    }

    g.fillStyle = '#EAF7F1';
    g.font = '600 26px Nunito, sans-serif';
    const l = keadaan.tahap === 'pindai' ? 'Membaca piring...' : 'Arahkan ke piring';
    g.fillText(l, (W - g.measureText(l).width) / 2, H - 92);

    tekLayar.needsUpdate = true;
  }

  function bulat(g, x, y, w, h, r) {
    g.beginPath();
    g.moveTo(x + r, y);
    g.arcTo(x + w, y, x + w, y + h, r);
    g.arcTo(x + w, y + h, x, y + h, r);
    g.arcTo(x, y + h, x, y, r);
    g.arcTo(x, y, x + w, y, r);
    g.closePath();
  }

  function bungkus(g, teks, x, y, lebar, tinggiBaris) {
    const kata = teks.split(' ');
    let baris = '';
    for (const k of kata) {
      const coba = baris ? baris + ' ' + k : k;
      if (g.measureText(coba).width > lebar && baris) {
        g.fillText(baris, x, y); y += tinggiBaris; baris = k;
      } else baris = coba;
    }
    if (baris) g.fillText(baris, x, y);
  }

  /* -------------------------------------------------------
     Label tiap lauk, dan keping XP
     ------------------------------------------------------- */
  function sprite(gambar, lebarDunia) {
    const t = new THREE.CanvasTexture(gambar);
    t.colorSpace = THREE.SRGBColorSpace;
    const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: t, transparent: true, depthTest: false }));
    s.scale.set(lebarDunia, lebarDunia * gambar.height / gambar.width, 1);
    s.material.opacity = 0;
    return s;
  }

  function kanvasLabel(judul, nilai) {
    const c = document.createElement('canvas');
    const g = c.getContext('2d');
    g.font = '700 30px Nunito, sans-serif';
    const w1 = g.measureText(judul).width;
    g.font = '700 30px Fredoka, Nunito, sans-serif';
    const w2 = g.measureText(nilai).width;
    c.width = Math.ceil(Math.max(w1, w2)) + 62;
    c.height = 116;
    const h = c.getContext('2d');
    h.fillStyle = '#FFFFFF';
    bulat(h, 3, 3, c.width - 6, c.height - 6, 26); h.fill();
    h.fillStyle = '#12201D';
    h.font = '700 30px Nunito, sans-serif';
    h.fillText(judul, 31, 48);
    h.fillStyle = '#0A857C';
    h.font = '700 30px Fredoka, Nunito, sans-serif';
    h.fillText(nilai, 31, 90);
    return c;
  }

  function kanvasKeping(teks) {
    const c = document.createElement('canvas');
    c.width = 190; c.height = 92;
    const g = c.getContext('2d');
    g.fillStyle = '#F5A623';
    bulat(g, 3, 3, 184, 86, 43); g.fill();
    g.fillStyle = '#4A3307';
    g.font = '700 38px Fredoka, Nunito, sans-serif';
    g.fillText(teks, (190 - g.measureText(teks).width) / 2, 60);
    return c;
  }

  // Satu label per lauk, maksimal tiga supaya tidak menutupi piringnya.
  const label = piring.item.slice(0, 3).map((it) => {
    const s = sprite(kanvasLabel(it.nama, it.gram + ' g CO2'), 1.2);
    akar.add(s);
    return s;
  });
  // Titik tujuan tiap label, mengelilingi piring.
  const tujuanLabel = [
    { x: -2.25, y: 0.5 }, { x: -2.35, y: -0.52 }, { x: -2.1, y: -1.45 },
  ];

  const keping = Array.from({ length: 6 }, () => {
    const s = sprite(kanvasKeping('+12 XP'), 0.72);
    akar.add(s);
    return s;
  });
  const jalurKeping = [
    { x: -1.55, y:  0.26, z: 2.4 }, { x:  1.50, y:  0.38, z: 2.1 },
    { x: -1.30, y: -0.90, z: 2.6 }, { x:  1.60, y: -0.70, z: 1.9 },
    { x:  0.10, y:  0.10, z: 2.8 }, { x: -0.35, y: -1.05, z: 2.2 },
  ];

  /* -------------------------------------------------------
     Gulir menggerakkan semuanya

     Satu timeline yang di-scrub, enam babak, satu babak satu satuan waktu.
     Teksnya ikut di timeline yang sama, bukan sebagai pemicu terpisah:
     pemicu terpisah diukur dari posisi elemen terhadap layar, dan pada bagian
     setinggi tujuh layar keenamnya menyala berbarengan.
     ------------------------------------------------------- */
  const tl = gsap.timeline({
    defaults: { ease: 'none' },
    scrollTrigger: { trigger: panjang, start: 'top top', end: 'bottom bottom', scrub: 0.65 },
  });

  // Babak 0: piring menghadap kamera, berputar pelan.
  grupPiring.rotation.set(0, 0, 0);
  grupPiring.position.set(0, 0, 0);
  tl.fromTo(grupPiring.rotation, { x: 0, z: 0 }, { x: -0.12, z: 0.85, duration: 1 }, 0)
    .fromTo(grupPiring.position, { y: 0.15, z: 0 }, { y: 0.4, z: 0.4, duration: 1 }, 0)
    .fromTo(bayangan.material, { opacity: 0 }, { opacity: 0.55, duration: .6 }, 0.1);

  // Babak 1: meja dilihat menyerong, piring terus berputar.
  tl.to(grupPiring.rotation, { x: -0.62, z: 2.3, duration: 1 }, 1)
    .to(grupPiring.position, { y: 0.55, z: -0.5, duration: 1 }, 1);

  // Babak 2: ponsel naik dari bawah layar sambil berputar tegak.
  tl.to(grupPiring.position, { x: -1.05, y: 0.35, z: -1.9, duration: 1 }, 2)
    .to(grupPiring.rotation, { x: -0.5, z: 3.1, duration: 1 }, 2)
    .set(grupPonsel, { visible: true }, 2)
    .fromTo(grupPonsel.position,
      { x: 1.75, y: -3.0, z: 0.4 },
      { x: 1.45, y: -0.05, z: 0.6, duration: 1, ease: 'power2.out' }, 2)
    .fromTo(grupPonsel.rotation,
      { x: 0.55, y: -1.15, z: 0.42 }, { x: -0.06, y: -0.34, z: 0.02, duration: 1 }, 2);

  // Babak 3: pemindaian. Garis menyapu layar, lalu tiap lauk terbang keluar.
  tl.to(keadaan, { pindai: 1, duration: .7, onUpdate: tandaiTahap('pindai') }, 3)
    .to(grupPonsel.rotation, { y: -0.2, duration: 1 }, 3)
    .to(grupPiring.position, { x: -0.95, z: -2.6, duration: 1 }, 3);

  label.forEach((s, i) => {
    const t = tujuanLabel[i % tujuanLabel.length];
    tl.fromTo(s.position,
      { x: -0.95, y: 0.35, z: -2.2 },
      { x: t.x, y: t.y, z: 0.8, duration: .55, ease: 'power2.out' }, 3.5 + i * 0.12)
      .fromTo(s.material, { opacity: 0 }, { opacity: 1, duration: .3 }, 3.5 + i * 0.12);
  });

  // Babak 4: hasil dan angkanya naik.
  tl.add(() => { keadaan.tahap = 'hasil'; }, 4.05)
    .to(keadaan, { angka: piring.total, duration: .85, onUpdate: tandaiTahap('hasil') }, 4.1)
    .to(grupPonsel.position, { x: 0.2, y: -0.05, duration: 1 }, 4)
    .to(grupPonsel.rotation, { y: -0.08, duration: 1 }, 4)
    .to(grupPiring.position, { x: -2.5, z: -4.2, duration: 1 }, 4);

  label.forEach((s, i) => {
    tl.to(s.material, { opacity: 0, duration: .3 }, 4.2 + i * 0.07)
      .to(s.position, { x: 0.2, y: -0.05, z: 0.4, duration: .5 }, 4.2 + i * 0.07);
  });

  // Babak 5: keping XP meledak ke arah kamera, sebagian melewatinya.
  keping.forEach((s, i) => {
    const j = jalurKeping[i % jalurKeping.length];
    tl.fromTo(s.position,
      { x: 0.2, y: -0.05, z: 0.6 },
      { x: j.x, y: j.y, z: j.z, duration: .55, ease: 'power1.out' }, 4.95 + i * 0.055)
      .fromTo(s.material, { opacity: 0 }, { opacity: 1, duration: .22 }, 4.95 + i * 0.055)
      .to(s.material, { opacity: 0, duration: .28 }, 5.42 + i * 0.055);
  });
  tl.to(grupPonsel.position, { y: -0.22, duration: .8 }, 5.2)
    .to(grupPonsel.rotation, { x: -0.22, duration: .8 }, 5.2);

  function tandaiTahap(t) {
    return function () { keadaan.tahap = t; };
  }

  // Teks babak: satu terlihat pada satu waktu.
  gsap.set(babak, { opacity: 0, y: 24 });
  babak.forEach((b, i) => {
    tl.to(b, { opacity: 1, y: 0, duration: .26, ease: 'power2.out' }, i + 0.08);
    if (i < babak.length - 1) {
      tl.to(b, { opacity: 0, y: -24, duration: .22, ease: 'power2.in' }, i + 0.80);
    }
  });

  if (petunjuk) {
    gsap.to(petunjuk, {
      opacity: 0, duration: .3,
      scrollTrigger: { trigger: panjang, start: 'top top-=60', toggleActions: 'play none none reverse' },
    });
  }

  /* -------------------------------------------------------
     Menggambar

     Hanya berjalan saat bagian ceritanya terlihat. Di luar itu kanvasnya
     diam: tidak ada gunanya membakar GPU untuk sesuatu yang tidak di layar.
     ------------------------------------------------------- */
  let jalan = false;
  let bingkai = 0;

  function gambar() {
    if (!jalan) return;
    bingkai = requestAnimationFrame(gambar);
    if (layarPerluDigambar()) gambarLayar();
    renderer.render(scene, kamera);
  }

  const pengamat = new IntersectionObserver(([e]) => {
    jalan = e.isIntersecting;
    kanvas.style.visibility = jalan ? 'visible' : 'hidden';
    if (jalan && !bingkai) gambar();
    if (!jalan) { cancelAnimationFrame(bingkai); bingkai = 0; }
  }, { rootMargin: '120px' });
  pengamat.observe(document.querySelector('.cerita'));

  addEventListener('resize', () => { ukur(); ScrollTrigger.refresh(); });
  ukur();
  gambarLayar();

  /* Kalau pengguna menyalakan "kurangi gerak" saat halaman terbuka, semuanya
     dibongkar dan halaman kembali jadi dokumen diam. */
  hematGerak.addEventListener?.('change', (e) => {
    if (!e.matches) return;
    ScrollTrigger.getAll().forEach((s) => s.kill());
    tl.kill();
    jalan = false;
    cancelAnimationFrame(bingkai);
    kanvas.remove();
    delete panjang.dataset.animasi;
    gsap.set(babak, { clearProps: 'all' });
    renderer.dispose();
  });
}

/* =========================================================
   Pasang panggung hanya kalau memang layak
   ========================================================= */
if (cukupLebar.matches && !hematGerak.matches && adaWebGL()) {
  // Tunggu GSAP yang dimuat dengan defer. Modul ini jalan sebelum skrip defer
  // selesai, jadi window.gsap belum tentu ada saat baris ini dibaca.
  if (document.readyState === 'loading') {
    addEventListener('DOMContentLoaded', pasangPanggung, { once: true });
  } else {
    pasangPanggung();
  }
}
