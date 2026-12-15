
  // ================================================================ manşet bandı ve veri durumu
  // Bant her kaynaktan son değeri alır; değeri olmayan manşet banda girmez. Liste değişmedikçe
  // yeniden kurulmaz (kayan şerit baştan başlamasın diye).
  const BANT = { imza: '' };
  function mansetler() {
    const l = [];
    const ekle = (kaynak, ad, deger, degisim, yon) => { if (deger != null && deger !== '—') l.push({ kaynak, ad, deger, degisim, yon }); };
    const yonOf = (v, artisKotu) => (yok(v) || Math.abs(v) < 1e-9 ? 'notr' : (v > 0) === artisKotu ? 'yukari' : 'asagi');
    // "Bugün"/"Günün" yerine verinin günü yazılır: sayfa her gün güncellenmeyebilir
    const gunlu = (t, metin) => (t ? gunMetin(t, true) + ' ' + metin : metin.charAt(0).toLocaleUpperCase('tr') + metin.slice(1));
    // Web TÜFE
    const w = webVeri();
    if (w) {
      ekle('web', 'Web TÜFE genel endeks', B.sayi(w.son.endeks), B.isaretli(w.son.gunluk_degisim) + ' son toplama', yonOf(w.son.gunluk_degisim, true));
      ekle('web', 'Web TÜFE, ' + gunMetin(w.ilk.tarih, true) + '’dan bu yana', B.isaretli(w.son.endeks - 100), null);
      const sd = (dosya('son_degisimler') || []).filter((r) => r.duzey === 'madde' && !yok(r.gunluk)).sort((a, b) => b.gunluk - a.gunluk);
      if (sd.length) {
        ekle('web', gunlu(sd[0].tarih, 'en çok artan madde: ') + sd[0].seri_adi, B.isaretli(sd[0].gunluk, 1), null, 'yukari');
        const d = sonEleman(sd);
        if (d.gunluk < 0) ekle('web', gunlu(d.tarih, 'en çok düşen madde: ') + d.seri_adi, B.isaretli(d.gunluk, 1), null, 'asagi');
      }
    }
    // Resmi
    const sonVe = (id) => { const s = evdsSatir(id); if (!s || !s.length) return null; return { son: sonEleman(s), once: s.length > 1 ? s[s.length - 2] : null }; };
    const t = sonVe('tufe_y');
    if (t) ekle('resmi', 'TÜFE yıllık · ' + ayMetin(t.son.tarih), B.yuzde(t.son.deger), t.once ? B.puan(t.son.deger - t.once.deger) : null, yonOf(t.once && t.son.deger - t.once.deger, true));
    const ta = sonVe('tufe_a');
    if (ta) ekle('resmi', 'TÜFE aylık', B.yuzde(ta.son.deger), null);
    const c = sonVe('c_y');
    if (c) ekle('resmi', 'Çekirdek C yıllık', B.yuzde(c.son.deger), c.once ? B.puan(c.son.deger - c.once.deger) : null, yonOf(c.once && c.son.deger - c.once.deger, true));
    const p = sonVe('pka_12');
    if (p) ekle('resmi', '12 ay sonrası enflasyon beklentisi', B.yuzde(p.son.deger), p.once ? B.puan(p.son.deger - p.once.deger) : null, yonOf(p.once && p.son.deger - p.once.deger, true));
    const pf = sonVe('politika');
    if (pf) ekle('resmi', 'Politika faizi', B.yuzde(pf.son.deger, 1), null);
    const u = sonVe('usd');
    if (u) ekle('resmi', 'ABD doları', B.sayi(u.son.deger, 4) + ' ₺', null);
    // Akaryakıt
    const y = yakitOzet();
    if (y && y.Benzin) ekle('yakit', 'Benzin ülke ortalaması', B.sayi(y.Benzin.fiyat) + ' TL/lt', y.Benzin.d30 != null ? B.isaretli(y.Benzin.d30, 1) + ' 30 gün' : null, yonOf(y.Benzin.d30, true));
    if (y && y.Motorin) ekle('yakit', 'Motorin ülke ortalaması', B.sayi(y.Motorin.fiyat) + ' TL/lt', y.Motorin.d30 != null ? B.isaretli(y.Motorin.d30, 1) + ' 30 gün' : null, yonOf(y.Motorin.d30, true));
    // Hareketlilik
    const h = dosya('mobilite_haftalik'), sa = dosya('mobilite_saatlik');
    const sonGun = sonEleman((sa || []).map((r) => r.tarih).filter(Boolean).sort());
    const hf = h && sonGun ? sonEleman(tamHaftalar(h, sonGun)) : null;
    if (hf && !yok(hf.istege_bagli_yillik_degisim)) ekle('trafik', 'İstanbul isteğe bağlı hareketlilik, yıllık', B.isaretli(hf.istege_bagli_yillik_degisim, 1), null, yonOf(hf.istege_bagli_yillik_degisim, false));
    // Elektrik
    const eh = dosya('elektrik_haftalik'), es = dosya('elektrik_saatlik');
    const esSon = sonEleman((es || []).map((r) => r.tarih).filter(Boolean).sort());
    const ef = eh && esSon ? tamHaftalar(eh, esSon).filter((x) => !yok(x.gun_toplam_yillik_degisim)).pop() : null;
    if (ef) ekle('elektrik', 'Elektrik tüketimi (Türkiye), haftalık yıllık', B.isaretli(ef.gun_toplam_yillik_degisim, 1), null);
    // Matris
    const r = matrisSatirlari();
    if (r && r.length) ekle('notr', 'Canlılık matrisi', sonEleman(r).bolge, 'fiyat ' + B.sigma(sonEleman(r).fiyat) + ', talep ' + B.sigma(sonEleman(r).talep));
    // Gerçek fiyatlardan manşetler (araya serpiştirilir)
    const g = [];
    (dosya('mansetler_gercek') || []).forEach((m) => {
      if (m.anahtar === 'en_pahali') g.push({ kaynak: 'gercek', ad: gunlu(m.tarih, 'en pahalı ürün: ') + m.urun + ' (' + m.zincir + ')', deger: B.tl(m.deger) });
      else if (m.anahtar === 'zincir_farki') g.push({ kaynak: 'gercek', ad: 'Aynı ürün, farklı fiyat: ' + m.urun + ', ' + m.zincir + ' ' + B.tl(m.deger2) + ', ' + m.zincir2, deger: B.tl(m.deger3), degisim: 'fark ' + B.yuzde(m.deger, 0) });
      else if (m.anahtar === 'en_cok_zamlanan') g.push({ kaynak: 'gercek', ad: 'En çok zamlanan: ' + m.urun + ' (' + m.zincir + ')', deger: B.tl(m.deger3), degisim: B.isaretli(m.deger, 1), yon: 'yukari' });
      else if (m.anahtar === 'en_cok_ucuzlayan') g.push({ kaynak: 'gercek', ad: 'En çok ucuzlayan: ' + m.urun + ' (' + m.zincir + ')', deger: B.tl(m.deger3), degisim: B.isaretli(m.deger, 1), yon: 'asagi' });
      else if (m.anahtar === 'birim_fiyat' && g.filter((x) => x.birim).length < 3) g.push({ kaynak: 'gercek', birim: true, ad: m.urun + ' ' + m.birim + ' ortanca', deger: B.tl(m.deger), degisim: 'en ucuz ' + B.tl(m.deger2) });
      else if (m.anahtar === 'gozlem') g.push({ kaynak: 'gercek', ad: gunlu(m.tarih, 'toplanan fiyat'), deger: F[0](m.deger), degisim: m.deger2 + ' zincir, ' + m.deger3 + ' şehir' });
    });
    const sonuc = [];
    for (let i = 0; i < Math.max(l.length, g.length * 2); i++) {
      if (l[i]) sonuc.push(l[i]);
      if (i % 2 === 1 && g[(i - 1) / 2]) sonuc.push(g[(i - 1) / 2]);
    }
    return sonuc;
  }
  const KAYNAK_KISA = { web: 'Web TÜFE', resmi: 'Resmi', yakit: 'EPDK', trafik: 'İBB', elektrik: 'EPİAŞ', gercek: 'Raf', notr: 'Analiz' };
  function bantCiz() {
    const liste = mansetler();
    const imza = JSON.stringify(liste);
    if (imza === BANT.imza) return;
    BANT.imza = imza;
    const serit = $('#bant-serit');
    if (!liste.length) { serit.classList.remove('akiyor'); serit.replaceChildren(el('div', { class: 'bant-liste' }, el('span', { class: 'manset' }, el('span', { class: 'manset-ad', text: 'Manşetler veri geldikçe burada döner.' })))); return; }
    const kur = (kopya) => el('div', { class: 'bant-liste', 'aria-hidden': kopya ? 'true' : null }, liste.map((m) => el('span', { class: 'manset' },
      el('span', { class: 'manset-kaynak ' + (m.kaynak === 'notr' ? 'gercek' : m.kaynak), text: KAYNAK_KISA[m.kaynak] }),
      el('span', { class: 'manset-ad', text: m.ad }),
      el('span', { class: 'manset-deger', text: m.deger }),
      m.degisim ? el('span', { class: 'manset-degisim ' + (m.yon || 'notr'), text: m.degisim }) : null)));
    serit.replaceChildren(kur(false), kur(true));
    requestAnimationFrame(() => {
      const gen = serit.firstChild ? serit.firstChild.scrollWidth : 0;
      serit.style.setProperty('--bant-sure', Math.max(30, Math.round(gen / 55)) + 's');
      serit.classList.toggle('akiyor', gen > 0);
    });
  }
  $('#bant-dugme').addEventListener('click', (e) => {
    const durdu = $('#bant').classList.toggle('durdu');
    e.currentTarget.setAttribute('aria-pressed', String(durdu));
    e.currentTarget.textContent = durdu ? 'Sürdür' : 'Durdur';
  });

  // Son toplama ya da son ölçüm bugünden (TR saati) bu kadar günden eskiyse çip sarı yanar ve
  // "X gündür güncellenmedi" yazar (sayfa yalnızca yükleyen bilgisayar açıkken güncellenir).
  const ESKI_GUN = 2;
  const eskiMetin = (n) => n + ' gündür güncellenmedi';
  function durumCiz() {
    // Metin yalnızca değişince yazılır: çipler aria-live alanında, aynı durum tekrar tekrar okunmasın
    const yaz = (id, sinif, metin) => {
      const c = $(id), s = 'durum ' + sinif;
      if (c.className !== s) c.className = s;
      if (c.lastElementChild.textContent !== metin) c.lastElementChild.textContent = metin;
    };
    const w = webVeri();
    if (w) {
      const n = gunFarki(w.son.tarih);
      yaz('#durum-web', n > ESKI_GUN ? 'uyari' : 'acik', 'Web TÜFE · son toplama ' + gunMetin(w.son.tarih, true) + (n > ESKI_GUN ? ' · ' + eskiMetin(n) : ''));
    } else {
      const d = dosyaDurumu('gunluk');
      const [s, m] = D.dbHazir && !D.cap.db ? ['kapali', 'Web TÜFE okunamıyor'] : D.guncelHata ? ['kapali', 'Veriler okunamadı']
        : d === 'hata' ? ['kapali', 'Web TÜFE okunamadı'] : d === 'yok' ? ['kapali', 'Web TÜFE yüklenmedi'] : d === 'hazir' ? ['kapali', 'Web TÜFE verisi yok'] : ['', 'Web TÜFE yükleniyor'];
      yaz('#durum-web', s, m);
    }
    const ev = Object.values(D.evds);
    const [es, em] = evdsYok() ? ['kapali', EVDS_IZLEYICI_COZER.has(evdsYokKodu()) ? 'EVDS bağlı değil' : 'EVDS kullanılamıyor'] : ev.some((k) => k.durum === 'hazir') ? ['acik', 'EVDS bağlı']
      : ev.some((k) => k.durum === 'izin') ? ['uyari', 'EVDS izni bekleniyor']
        : D.mcpHazir && ev.length && ev.every((k) => k.durum === 'hata' || k.durum === 'yok') ? ['kapali', 'EVDS okunamadı'] : ['', 'EVDS bekleniyor'];
    yaz('#durum-evds', es, em);
    const sa = dosya('mobilite_saatlik'), ak = dosya('akaryakit_ulke'), el2 = dosya('elektrik_saatlik');
    const sonSaat = sonEleman((sa || []).map((r) => r.zaman).filter(Boolean).sort());
    const sonYakit = sonEleman((ak || []).map((r) => r.tarih).filter(Boolean).sort());
    const sonElektrik = sonEleman((el2 || []).map((r) => r.zaman).filter(Boolean).sort());
    const parca = (ad, t, saatli) => {
      if (!t) return null;
      const n = gunFarki(t);
      return { eski: n > ESKI_GUN, metin: ad + ' ' + gunMetin(t, true) + (saatli ? ' ' + String(t).slice(11, 16) : '') + (n > ESKI_GUN ? ' (' + eskiMetin(n) + ')' : '') };
    };
    const l = [parca('Akaryakıt', sonYakit), parca('trafik', sonSaat, true), parca('elektrik', sonElektrik, true)].filter(Boolean);
    const izlemeDurum = ['mobilite_saatlik', 'akaryakit_ulke', 'elektrik_saatlik'].map(dosyaDurumu);
    if (l.length) yaz('#durum-izleme', l.some((p) => p.eski) ? 'uyari' : 'acik', l.map((p) => p.metin).join(' · '));
    else if (D.guncelHata || (D.dbHazir && !D.cap.db)) yaz('#durum-izleme', 'kapali', 'Akaryakıt, trafik ve elektrik okunamadı');
    else if (izlemeDurum.every((d) => d !== 'yukleniyor')) yaz('#durum-izleme', 'kapali', izlemeDurum.includes('hata') ? 'Akaryakıt, trafik ve elektrik okunamadı' : 'Akaryakıt, trafik ve elektrik verisi yok');
    else yaz('#durum-izleme', '', 'Akaryakıt, trafik ve elektrik yükleniyor');
  }
  // EVDS izin şeridi: bir seri izin bekliyorsa ya da 12 saniyede hiçbir resmi seri gelmediyse görünür
  function evdsIzinCiz() {
    const ev = Object.values(D.evds);
    const izin = ev.some((k) => k.durum === 'izin');
    const sessiz = !!D.cap.mcp && D.evdsBagli !== false && !ev.some((k) => k.durum === 'hazir') && ev.some((k) => k.durum === 'yukleniyor' || k.durum === 'hata') && D.mcpZaman && Date.now() - D.mcpZaman > 12000;
    $('#evds-izin').hidden = evdsYok() || !(izin || sessiz);
    evdsYokCiz();
  }
  // EVDS kullanılamıyorsa resmi serileri kullanan sekmelerde (akaryakıt ve mobilite dışında) tek bir
  // açıklama: neden ve, izleyici düzeltebiliyorsa, ne yapılacağı. Kutucuklar ve grafikler yalnızca kısa
  // bir not gösterir. Bağlayıcı sonradan eklense de bu oturum kendiliğinden toparlanmaz; bu yüzden
  // "sayfayı yenileyin" denir. Sayfa Claude dışında açıldıysa üstteki genel uyarı yeterlidir.
  const EVDS_EKLE_IZIN = 'Resmi seriler için Claude’da TCMB’nin EVDS bağlayıcısını ekleyin ve bu sayfaya izin verin, sonra sayfayı yenileyin.';
  function evdsYokAciklama(kod) {
    if (kod === 'not_in_manifest') return [EVDS_BILDIRIM_NEDEN, EVDS_BILDIRIM_COZUM];
    if (kod === 'mcp_yok') return ['bu sayfada bağlayıcı kullanımı kapalı ya da izin verilmedi.', EVDS_EKLE_IZIN];
    if (kod === 'not_granted') return ['bu sayfaya bağlayıcı izni verilmedi (not_granted).', EVDS_EKLE_IZIN];
    if (kod === 'server_not_connected') return ['EVDS bağlayıcısı Claude hesabınızda ekli ya da bağlı değil (server_not_connected).', EVDS_EKLE_IZIN];
    if (kod === 'needs_reauth') return ['EVDS bağlayıcısının oturumu sona ermiş (needs_reauth).', 'Claude’da Ayarlar → Bağlayıcılar’dan EVDS’yi yeniden bağlayın, sonra sayfayı yenileyin.'];
    // Kalanlar (blocked_by_policy, capability_disabled, server_not_found…) izleyicinin ayarıyla düzelmez
    return ['EVDS bu görünümde kullanılamıyor' + (kod ? ' (' + kod + ')' : '') + '.', ''];
  }
  const EVDS_YOK = { imza: '' };
  function evdsYokCiz() {
    const s = $('#evds-yok');
    const goster = claudeIcinde() && evdsYok() && D.sekme !== 'akaryakit-mobilite';
    s.hidden = !goster;
    if (!goster) return;
    const [neden, cozum] = evdsYokAciklama(evdsYokKodu());
    const imza = neden + cozum;
    if (imza === EVDS_YOK.imza) return;
    EVDS_YOK.imza = imza;
    s.replaceChildren(el('b', { text: 'Resmi seriler (TCMB EVDS) gösterilemiyor: ' }), neden,
      (cozum ? ' ' + cozum : '') + ' Web TÜFE, akaryakıt, hareketlilik ve elektrik bölümleri EVDS olmadan da çalışır.');
  }
  $('#evds-izin-dugme').addEventListener('click', async (e) => {
    const b = e.currentTarget, m = $('#evds-izin-metin');
    b.disabled = true;
    m.textContent = 'EVDS’ye bağlanılıyor; izin penceresi açılırsa onaylayın…';
    const hata = await evdsIzinIste();
    b.disabled = false;
    // Bağlayıcıyı denetleme önerisi yalnızca izleyicinin düzeltebileceği hatalarda
    m.textContent = !hata ? 'İzin verildi; resmi seriler yükleniyor…'
      : hata === 'not_in_manifest' ? 'EVDS bu sayfada kullanılamıyor: ' + EVDS_BILDIRIM_NEDEN + ' ' + EVDS_BILDIRIM_COZUM
        : EVDS_IZLEYICI_COZER.has(hata) ? 'Resmi seriler yüklenemedi (' + hata + '). Claude’da EVDS bağlayıcısının bağlı olduğunu kontrol edip yeniden deneyin.'
          : IZIN_KODU.has(hata) ? 'Onay verilmedi (' + hata + '). Resmi seriler için düğmeye yeniden basıp açılan pencerede onaylayın.'
            : 'Resmi seriler yüklenemedi (' + hata + '). Biraz sonra yeniden deneyin.';
  });

  // ================================================================ yöntem ve sınırlar notu (alt bilgi)
  // Notun sabit kısmı govde.html'de; baz günü, sepet yılı, kapsam ve kısmi baz uyarısı veriden doldurulur.
  function yontemCiz() {
    const yazMetin = (id, metin) => { const e = $(id); if (e && metin && e.textContent !== metin) e.textContent = metin; };
    const w = webVeri(), sb = sepetBilgisi();
    if (w) yazMetin('#yontem-baz', gunMetin(w.ilk.tarih));
    if (sb) {
      yazMetin('#yontem-sepet', sepetAdi(sb) + ' ağırlıkları' + (sb.geriDusme ? ' (' + sb.veriYili + ' ağırlıkları henüz yayımlanmadı; o yılın günleri ağırlıklar gelince yeniden hesaplanır)' : ''));
      if (sb.kapsam != null) yazMetin('#yontem-kapsam', '%' + F[1](sb.kapsam));
    }
    // Kısmi baz: önceki ayın yalnızca birkaç günü toplanmışken hesaplanan aylık ya da yıllık değişim
    const ay = dosya('aylik');
    if (ay && ay.length && ('aylik_kismi' in ay[0] || 'yillik_kismi' in ay[0])) {
      const genel = ay.filter((r) => r.seri_kodu === 'TUFE');
      const gun = (a) => { const r = genel.find((x) => x.ay === a); return r && !yok(r.gun) ? r.gun : null; };
      const l = [];
      genel.forEach((r) => {
        if (kismiMi(r.aylik_kismi)) { const g = gun(ayEkle(r.ay, -1)); l.push(ayMetin(r.ay) + ' aylık değişimi' + (g ? ' (önceki ay yalnızca ' + g + ' toplama günü)' : '')); }
        if (kismiMi(r.yillik_kismi)) { const g = gun(ayEkle(r.ay, -12)); l.push(ayMetin(r.ay) + ' yıllık değişimi' + (g ? ' (bir yıl önceki ay yalnızca ' + g + ' toplama günü)' : '')); }
      });
      if (l.length) yazMetin('#yontem-kismi', l.join(', ') + ' kısmi baza dayanır. Değer korunur ama gösterildiği her yerde “kısmi baz” diye işaretlenir.');
    }
  }
  herDaim.push(bantCiz, durumCiz, evdsIzinCiz, yontemCiz);
