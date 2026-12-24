/* =========================================================
   ADEGAN SCROLL LANDING PAGE

   Halaman ini sudah lengkap dan terbaca tanpa berkas ini. Yang ditambahkan di
   sini hanya gerakan. Karena itu setiap jalan keluar di bawah berakhir di
   halaman statis yang tetap benar, bukan di layar rusak: GSAP tidak termuat,
   browser lama, layar sempit, atau pengguna yang mematikan animasi.
   ========================================================= */
(function () {
  'use strict';

  var hematGerak = window.matchMedia('(prefers-reduced-motion: reduce)');

  // Panggung berdampingan butuh dua kolom. Di bawah 760px kolomnya tidak muat,
  // dan bagian setinggi empat layar yang di-pin terasa berat di ponsel, jadi di
  // sana ceritanya tampil sebagai teks berurutan biasa.
  var cukupLebar = window.matchMedia('(min-width: 760px)');

  if (!window.gsap || !window.ScrollTrigger || hematGerak.matches) return;

  var panjang = document.getElementById('ceritaPanjang');
  var piring = document.getElementById('adeganPiring');
  var hp = document.getElementById('adeganHp');
  var bingkai = document.getElementById('hpBingkai');
  var hasil = document.getElementById('hpHasil');
  var angka = document.getElementById('hpAngka');
  if (!panjang || !piring || !hp) return;

  gsap.registerPlugin(ScrollTrigger);

  var babak = gsap.utils.toArray('.babak-teks > .babak');
  var keping = gsap.utils.toArray('.xp-keping');

  /* ---------------------------------------------------------
     Adegan berpanggung, hanya di layar lebar
     --------------------------------------------------------- */
  function pasangAdegan() {
    // Penanda ini yang memberi .cerita-panjang tinggi empat layar dan membuat
    // panggungnya lengket. Dipasang dari sini supaya ruang kosong sepanjang itu
    // tidak pernah ada kalau berkas ini gagal dimuat.
    panjang.dataset.animasi = 'on';

    // Jalur tiap keping XP. Arahnya sengaja berbeda-beda dan sebagian melewati
    // kamera (z besar) supaya ada yang benar-benar keluar bingkai, bukan cuma
    // mengecil di tempat. Rentang x ditahan di sisi panggung: versi pertama
    // melempar keping sampai ke kolom teks dan menutupi kalimatnya.
    var jalurXp = [
      { x: -195, y: -175, z: 430, r: -22 },
      { x: 95, y: -205, z: 340, r: 17 },
      { x: -140, y: 140, z: 510, r: 12 },
      { x: 130, y: 95, z: 270, r: -14 },
      { x: -40, y: -250, z: 390, r: 8 }
    ];

    var nilai = { total: 0 };

    var tl = gsap.timeline({
      defaults: { ease: 'none' },
      scrollTrigger: {
        trigger: panjang,
        start: 'top top',
        end: 'bottom bottom',
        scrub: 0.6
      }
    });

    /* Babak 1: piring berputar, kamera turun ke setinggi meja. */
    tl.fromTo(piring,
      { rotateX: 52, rotateZ: 0, z: -90, xPercent: 0, yPercent: 0 },
      { rotateX: 24, rotateZ: 118, z: 40, duration: 1 }, 0);

    /* Babak 2: piring mundur ke kiri-belakang, ponsel masuk dari kanan-bawah
       sambil berputar tegak. */
    tl.to(piring, { xPercent: -34, yPercent: -16, z: -150, rotateX: 34, duration: 1 }, 1)
      .fromTo(hp,
        { xPercent: 40, yPercent: 30, rotateZ: 17, rotateY: -18, opacity: 0 },
        { xPercent: 4, yPercent: -10, rotateZ: 0, rotateY: 0, opacity: 1, duration: 1 }, 1)
      .fromTo(bingkai, { opacity: 0, scale: 1.35 }, { opacity: 1, scale: 1, duration: .55 }, 1.45);

    /* Babak 3: bingkai mengunci, hasil muncul, angka menghitung naik. */
    tl.to(bingkai, { opacity: 0, duration: .3 }, 2.1)
      .to(hasil, { opacity: 1, duration: .4 }, 2.15)
      .to(nilai, {
        total: 1280,
        duration: .9,
        onUpdate: function () {
          if (angka) angka.textContent = Math.round(nilai.total).toLocaleString('id-ID');
        }
      }, 2.2)
      .to(piring, { z: -260, opacity: .45, duration: 1 }, 2);

    /* Babak 4: XP terbang keluar, sebagian melewati kamera. */
    keping.forEach(function (k, i) {
      var j = jalurXp[i % jalurXp.length];
      tl.fromTo(k,
        { x: 0, y: 0, z: 0, rotateZ: 0, scale: .35, opacity: 0 },
        {
          x: j.x, y: j.y, z: j.z, rotateZ: j.r, scale: 1.25,
          opacity: 1, duration: .55, ease: 'power1.out'
        }, 3.05 + i * 0.07)
        .to(k, { opacity: 0, duration: .3 }, 3.55 + i * 0.07);
    });
    tl.to([hp, hasil], { yPercent: -14, opacity: .25, duration: .7 }, 3.3)
      .to({}, { duration: .3 }, 3.7);

    /* Teks babak: satu terlihat pada satu waktu.

       Dipasang di timeline yang sama dengan adegannya, bukan sebagai
       ScrollTrigger terpisah. Versi terpisah membuat keempat teks tampil
       bertumpuk, karena "top top+=25%" diukur dari posisi pemicu terhadap
       layar, bukan dari kemajuan timeline. */
    gsap.set(babak, { opacity: 0, y: 26 });
    babak.forEach(function (b, i) {
      tl.to(b, { opacity: 1, y: 0, duration: .28, ease: 'power2.out' }, i + 0.06);
      if (i < babak.length - 1) {
        tl.to(b, { opacity: 0, y: -26, duration: .24, ease: 'power2.in' }, i + 0.82);
      }
    });
  }

  if (cukupLebar.matches) pasangAdegan();

  /* ---------------------------------------------------------
     Bagian lain: muncul sekali saat masuk layar, tanpa scrub
     --------------------------------------------------------- */
  gsap.utils.toArray('.masalah, .isi > h2, .daftar li, .tutup > *').forEach(function (el) {
    gsap.from(el, {
      opacity: 0, y: 22, duration: .55, ease: 'power2.out',
      scrollTrigger: { trigger: el, start: 'top 88%', once: true }
    });
  });

  /* ---------------------------------------------------------
     Kembali ke halaman statis kalau pengguna menyalakan "kurangi gerak"
     saat halaman sedang terbuka
     --------------------------------------------------------- */
  function kembaliStatis(e) {
    if (!e.matches) return;
    ScrollTrigger.getAll().forEach(function (st) { st.kill(); });
    gsap.globalTimeline.clear();
    delete panjang.dataset.animasi;
    gsap.set([piring, hp, hasil, bingkai].concat(babak, keping), { clearProps: 'all' });
  }
  if (hematGerak.addEventListener) hematGerak.addEventListener('change', kembaliStatis);
})();
