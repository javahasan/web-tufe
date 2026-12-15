
  // ================================================================ akaryakıt ve mobilite
  const I = { aralik: 365, sira: 'benzin', ara: '' };
  const ortanca = (a) => { const s = a.slice().sort((x, y) => x - y); const m = Math.floor(s.length / 2); return s.length ? (s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2) : null; };
  const izlemeBekliyor = (ad, ne) => veriHataMetni() || (dosyaDurumu(ad) === 'hata' ? ne + ' dosyası okunamadı.' : D.guncel && !(D.guncel.dosyalar || {})[ad] ? ne + ' verisi henüz yüklenmedi.' : dosyaDurumu(ad) === 'hazir' ? ne + ' verisi yok.' : ne + ' verisi yükleniyor…');
  // Kutucuk grubunun boş hâli: iskelet yalnızca dosyalardan biri hâlâ yüklenirken; kesin durumda "—" ve
  // nedeni (ilk hazır olmayan dosyanınki), sonsuza dek yükleniyor görünmesin
  const izlemeKpiBos = (kaynak, etiketler, adlar, ne) => {
    const bekliyor = dosyaYukleniyor(...adlar), metin = izlemeBekliyor(adlar.find((a) => dosyaDurumu(a) !== 'hazir') || adlar[0], ne);
    return etiketler.map((e) => kpi({ kaynak, etiket: e, bekliyor, deger: '—', alt: metin, altBekliyor: metin }));
  };

  const gunAraligi = (a) => (!a ? gunMetin(null) : a[0] === a[1] ? gunMetin(a[1]) : gunMetin(a[0], a[0].slice(0, 4) === a[1].slice(0, 4)) + ' – ' + gunMetin(a[1]));

  function yakitOzet() {
    const ulke = dosya('akaryakit_ulke'), il = dosya('akaryakit_il');
    if (!ulke && !il) return null;
    const o = {};
    ['Benzin', 'Motorin'].forEach((y) => {
      const s = (ulke || []).filter((r) => r.yakit === y && !yok(r.fiyat)).sort((a, b) => (a.tarih < b.tarih ? -1 : 1));
      const son = sonEleman(s);
      if (!son) return;
      const once = s.filter((r) => r.tarih <= gunEkle(son.tarih, -30)).pop();
      const yil = s.filter((r) => r.tarih <= gunEkle(son.tarih, -365)).pop();
      o[y] = { fiyat: son.fiyat, tarih: son.tarih, d30: once ? (son.fiyat / once.fiyat - 1) * 100 : null, d365: yil ? (son.fiyat / yil.fiyat - 1) * 100 : null, seri: s };
    });
    const oto = (il || []).filter((r) => r.yakit === 'Otogaz' && !yok(r.ortanca)).map((r) => r.ortanca);
    const benzin = (il || []).filter((r) => r.yakit === 'Benzin' && !yok(r.ortanca)).sort((a, b) => a.ortanca - b.ortanca);
    o.otogaz = oto.length ? ortanca(oto) : null;
    o.otogazIl = oto.length;
    // İl satırları kendi gününü taşır: son gün yarım kaldıysa bazı iller birkaç gün önceki fiyatla gelir
    const aralik = (satirlar) => { const t = satirlar.map((r) => r.tarih).filter(Boolean).sort(); return t.length ? [t[0], t[t.length - 1]] : null; };
    o.ilTarih = aralik(il || []);
    o.otogazTarih = aralik((il || []).filter((r) => r.yakit === 'Otogaz' && !yok(r.ortanca)));
    if (benzin.length > 1) { o.pahali = sonEleman(benzin); o.ucuz = benzin[0]; }
    return o;
  }

  function yakitCiz() {
    const o = yakitOzet();
    const kap = $('#yakit-kpi');
    if (!o) { kap.replaceChildren(...izlemeKpiBos('yakit', ['Benzin', 'Motorin', 'Otogaz', 'Benzinde il farkı'], ['akaryakit_ulke', 'akaryakit_il'], 'Akaryakıt')); }
    else {
      const yk = (ad) => {
        const x = o[ad];
        if (!x) return kpi({ kaynak: 'yakit', etiket: ad + ', ülke ortalaması', deger: '—', alt: 'Veri yok' });
        return kpi({ kaynak: 'yakit', etiket: ad + ', ülke ortalaması', deger: B.sayi(x.fiyat), birim: 'TL/lt', degisim: x.d30 != null ? B.isaretli(x.d30) + ' 30 günde' : null, sinif: yonSinif(x.d30, false),
          alt: [gunMetin(x.tarih), x.d365 != null ? 'yıllık ' + B.isaretli(x.d365, 1) : null], spark: x.seri.slice(-90).map((r) => r.fiyat) });
      };
      kap.replaceChildren(yk('Benzin'), yk('Motorin'),
        kpi({ kaynak: 'yakit', etiket: 'Otogaz, il ortancası', deger: B.sayi(o.otogaz), birim: 'TL/lt', alt: o.otogazIl ? o.otogazIl + ' il · ' + gunAraligi(o.otogazTarih) : 'Veri yok' }),
        kpi({ kaynak: 'yakit', etiket: 'Benzinde il farkı', deger: o.pahali ? B.sayi(o.pahali.ortanca - o.ucuz.ortanca) : '—', birim: 'TL/lt',
          alt: o.pahali ? 'En pahalı ' + o.pahali.il_adi + ' (' + B.sayi(o.pahali.ortanca) + '), en ucuz ' + o.ucuz.il_adi + ' (' + B.sayi(o.ucuz.ortanca) + ')' : 'Veri yok' }));
    }
    // seyir
    $$('#yakit-aralik button').forEach((b) => b.setAttribute('aria-pressed', String(Number(b.dataset.deger) === I.aralik)));
    const g = $('#yakit-grafik');
    if (!o || !o.Benzin) bosYaz(g, izlemeBekliyor('akaryakit_ulke', 'Akaryakıt'));
    else {
      const sinir = I.aralik ? gunEkle(o.Benzin.tarih, -I.aralik) : '0000';
      const seri = (ad, renk, kalin) => ({ ad, renk, kalin, noktalar: (o[ad] ? o[ad].seri : []).filter((r) => r.tarih >= sinir).map((r) => ({ x: tarih(r.tarih), y: r.fiyat })) });
      cizgiGrafik(g, { etiket: 'Benzin ve motorin ülke ortalaması, TL/litre', ipBicim: (v) => B.sayi(v) + ' TL', yBicim: (v) => B.sayi(v, 0), ipTolerans: 12,
        seriler: [seri('Motorin', 'var(--s1)', 1.8), seri('Benzin', 'var(--yakit)', 2.4)] });
    }
    // il tablosu
    const t = $('#yakit-il-tablo');
    const il = dosya('akaryakit_il');
    if (!il || !il.length) { bosYaz(t, izlemeBekliyor('akaryakit_il', 'İl fiyatları')); return; }
    const m = new Map();
    il.forEach((r) => {
      const k = String(r.il_kodu);
      if (!m.has(k)) m.set(k, { il: r.il_adi, benzin: null, motorin: null, otogaz: null, degisim: null, firma: 0 });
      const x = m.get(k), y = kucuk(r.yakit);
      if (y in x) x[y] = r.ortanca;
      if (y === 'benzin') x.degisim = r.degisim;
      x.firma = Math.max(x.firma, r.firma || 0);
    });
    let satirlar = [...m.values()];
    const ara = kucuk(I.ara).trim();
    if (ara) satirlar = satirlar.filter((r) => kucuk(r.il).includes(ara));
    if (I.sira === 'il') satirlar.sort((a, b) => a.il.localeCompare(b.il, 'tr'));
    else satirlar.sort((a, b) => (b[I.sira] ?? -1) - (a[I.sira] ?? -1));
    const ref = I.sira === 'il' ? 'benzin' : I.sira;
    const deg = [...m.values()].map((r) => r[ref]).filter((v) => !yok(v));
    const [alt, ust] = [Math.min(...deg), Math.max(...deg)];
    $('#yakit-il-not').textContent = 'Firma ortancası, TL/litre · ' + gunAraligi(o && o.ilTarih) +
      (o && o.ilTarih && o.ilTarih[0] !== o.ilTarih[1] ? ' (son gün bazı illerde eksik; o iller en yakın günün fiyatıyla)' : '');
    t.replaceChildren(el('table', { class: 'veri' },
      el('thead', {}, el('tr', {}, el('th', { text: 'İl' }), el('th', { class: 'say', text: 'Benzin' }), el('th', { class: 'say', text: 'Motorin' }), el('th', { class: 'say', text: 'Otogaz' }), el('th', { class: 'say', text: 'Firma' }))),
      el('tbody', {}, satirlar.length ? satirlar.map((r) => el('tr', {},
        el('td', { text: r.il }),
        ...['benzin', 'motorin', 'otogaz'].map((y) => {
          const v = r[y];
          const td = el('td', { class: 'say' });
          if (y === ref && !yok(v) && ust > alt) { const c = el('span', { class: 'cubukcuk' }); c.style.setProperty('--kaynak', 'var(--yakit)'); c.append(el('i', { style: { width: Math.max(4, Math.round((v - alt) / (ust - alt) * 100)) + '%' } })); td.append(c); }
          td.append(B.sayi(v));
          return td;
        }),
        el('td', { class: 'say', text: r.firma ? F[0](r.firma) : '—' }))) : el('tr', {}, el('td', { colspan: '5', class: 'bos-durum', text: 'Bu adla il bulunamadı.' })))));
  }
  $$('#yakit-aralik button').forEach((b) => b.addEventListener('click', () => { I.aralik = Number(b.dataset.deger); yakitCiz(); }));
  $('#yakit-il-sira').addEventListener('change', (e) => { I.sira = e.target.value; yakitCiz(); });
  $('#yakit-il-ara').addEventListener('input', (e) => { I.ara = e.target.value; yakitCiz(); });

  // ---------------------------------------------------------------- hareketlilik
  const MOB_ASGARI_TEMIZ = 4;
  function tamHaftalar(rows, sonGun) {
    const sinir = sonGun || bugunTR();
    return (rows || []).filter((x) => x.hafta_basi && x.temiz_gun >= MOB_ASGARI_TEMIZ && gunEkle(x.hafta_basi, 6) < sinir).sort((a, b) => (a.hafta_basi < b.hafta_basi ? -1 : 1));
  }
  // Bayram karşılaştırması: bayram, geçen yılın aynı bayramıyla kıyaslanır (haftalık özette ayrı sütun);
  // grafikte, gösterilen dönemin içindeki ve bitmiş bayramlar halka olarak çizilir.
  function bayramNoktalari(haftalik, ilkHafta, sonGun) {
    return (haftalik || []).filter((x) => !yok(x.bayram_yillik_degisim) && x.hafta_basi >= ilkHafta && gunEkle(x.hafta_basi, 6) < sonGun)
      .map((x) => ({ x: tarih(x.hafta_basi), y: x.bayram_yillik_degisim }));
  }

  const MOB_PENCERELER = [
    ['hafta_sonu_gunduz', 'Hafta sonu 11–19'], ['hafta_sonu_gece', 'Hafta sonu 20–23'], ['is_gunu_gece', 'İş günü 20–23'],
    ['is_gunu_ogle', 'İş günü 10–15'], ['karma_aksam', 'İş günü 16–19 (karma)'], ['zorunlu_sabah', 'İş günü 06–09 (zorunlu)'],
  ];
  function mobiliteCiz() {
    const saatlik = dosya('mobilite_saatlik'), haftalik = dosya('mobilite_haftalik');
    const s = (saatlik || []).filter((r) => !yok(r.indeks)).sort((a, b) => (a.zaman < b.zaman ? -1 : 1));
    const son = sonEleman(s);
    const hafta = haftalik && son ? sonEleman(tamHaftalar(haftalik, son.tarih)) : null;
    const kap = $('#mobilite-kpi');
    if (!haftalik || !son) kap.replaceChildren(...izlemeKpiBos('trafik', ['İsteğe bağlı', 'Zorunlu', 'Hafta sonu gündüz', 'Son ölçüm'], ['mobilite_haftalik', 'mobilite_saatlik'], 'Trafik'));
    else {
      const tamlar = tamHaftalar(haftalik, son.tarih);
      const aralik = (h) => gunMetin(h.hafta_basi, true) + '–' + gunMetin(gunEkle(h.hafta_basi, 6));
      // Bir göstergenin son tam haftada karşılaştırması yoksa (geçen yılın aynı haftası tatil) bir önceki haftası gösterilir
      const hk = (alan, etiket) => {
        const h = tamlar.filter((r) => !yok(r[alan])).pop();
        return kpi({ kaynak: 'trafik', etiket: etiket + ', yıllık', deger: h ? B.isaretli(h[alan]) : '—', sinif: h ? yonSinif(h[alan], true) : 'notr',
          alt: h ? (h === hafta ? 'Son tam hafta ' : 'Hafta ') + aralik(h) : 'Karşılaştırma yok', spark: tamlar.slice(-26).map((r) => r[alan]) });
      };
      const fark = !yok(son.normal) && son.normal ? (son.indeks / son.normal - 1) * 100 : null;
      kap.replaceChildren(hk('istege_bagli_yillik_degisim', 'İsteğe bağlı hareketlilik'), hk('zorunlu_yillik_degisim', 'Zorunlu hareketlilik'), hk('hafta_sonu_gunduz_yillik_degisim', 'Hafta sonu gündüz'),
        kpi({ kaynak: 'trafik', etiket: 'Son ölçüm, trafik indeksi', deger: '%' + F[0](son.indeks), degisim: fark != null ? 'normal %' + F[0](son.normal) : null, sinif: 'notr', alt: gunMetin(son.tarih) + ' ' + String(son.saat).padStart(2, '0') + ':00' }));
    }
    const sg = $('#mobilite-saatlik-grafik');
    if (!s.length) bosYaz(sg, izlemeBekliyor('mobilite_saatlik', 'Trafik'));
    else {
      cizgiGrafik(sg, { etiket: 'İstanbul trafik indeksi, son 21 gün, saatlik', sifir: true, ipTolerans: 6, yBicim: (v) => '%' + F[0](v), ipBicim: (v) => '%' + F[0](v), sonEtiket: false,
        ipBaslik: (d) => d.getUTCDate() + ' ' + AY[d.getUTCMonth()] + ', ' + String(d.getUTCHours()).padStart(2, '0') + ':00',
        seriler: [{ ad: 'Normal (önceki 8 hafta)', renk: 'var(--faint)', kalin: 1.2, noktalar: s.map((r) => ({ x: tarih(r.zaman), y: r.normal })) },
          { ad: 'Trafik indeksi', renk: 'var(--trafik)', kalin: 1.6, noktalar: s.map((r) => ({ x: tarih(r.zaman), y: r.indeks })) }] });
    }
    const hg = $('#mobilite-haftalik-grafik');
    const tamlar = haftalik && son ? tamHaftalar(haftalik, son.tarih).filter((x) => !yok(x.istege_bagli_yillik_degisim)) : [];
    if (!tamlar.length) bosYaz(hg, haftalik ? 'Yıllık karşılaştırma için en az bir yıllık veri gerekiyor.' : izlemeBekliyor('mobilite_haftalik', 'Trafik'));
    else {
      const n = (alan) => tamlar.map((x) => ({ x: tarih(x.hafta_basi), y: x[alan] }));
      cizgiGrafik(hg, { yuzde: true, etiket: 'Haftalık hareketliliğin yıllık değişimi', ipBicim: (v) => B.isaretli(v, 1), ipBaslik: (d) => gunMetin(d) + ' haftası', ipTolerans: 10, referanslar: [{ y: 0 }], bosluk: 8 * 864e5,
        seriler: [{ ad: 'Zorunlu (iş günü 06–09)', renk: 'var(--faint)', kalin: 1.3, noktalar: n('zorunlu_yillik_degisim') },
          { ad: 'Hafta sonu gündüz', renk: 'var(--s1)', kalin: 1.5, noktalar: n('hafta_sonu_gunduz_yillik_degisim') },
          { ad: 'İsteğe bağlı (bileşik)', renk: 'var(--trafik)', kalin: 2.4, noktalar: n('istege_bagli_yillik_degisim') },
          { ad: 'Bayram günleri 11–19, geçen yılın bayramına göre', renk: 'var(--trafik)', sadeceNokta: true, noktalar: bayramNoktalari(haftalik, tamlar[0].hafta_basi, son.tarih) }] });
    }
    const ik = $('#mobilite-isi');
    const hs = haftalik && son ? tamHaftalar(haftalik, son.tarih).filter((x) => MOB_PENCERELER.some(([p]) => !yok(x[p + '_yillik_degisim']))).slice(-10) : [];
    if (!hs.length) { bosYaz(ik, haftalik ? 'Yıllık karşılaştırma için en az bir yıllık veri gerekiyor.' : izlemeBekliyor('mobilite_haftalik', 'Trafik')); return; }
    ik.replaceChildren(el('table', { class: 'isi-tablo', 'aria-label': 'Saat pencerelerine göre haftalık yıllık değişim' },
      el('thead', {}, el('tr', {}, el('th', { class: 'ad' }), hs.map((h) => el('th', { text: gunMetin(h.hafta_basi, true) })))),
      el('tbody', {}, MOB_PENCERELER.map(([p, ad]) => el('tr', {}, el('th', { class: 'ad', text: ad }), hs.map((h) => {
        const v = h[p + '_yillik_degisim'];
        if (yok(v)) return el('td', { text: '·', title: 'Karşılaştırma yok' });
        const yog = Math.round(Math.min(1, Math.abs(v) / 20) * 62) + 8;
        return el('td', { text: isaret(v, 0) + F[0](Math.abs(v)), title: ad + ', ' + gunMetin(h.hafta_basi) + ' haftası: ' + B.isaretli(v),
          style: { background: 'color-mix(in srgb, ' + (v >= 0 ? 'var(--ok)' : 'var(--bad)') + ' ' + yog + '%, transparent)' } });
      }))))));
  }

  // ---------------------------------------------------------------- elektrik tüketimi (EPİAŞ, Türkiye)
  // Trafikle aynı takvim ve pencereler: haftalık özetlerde aynı ISO haftası, saatlik dosyada aynı saat.
  function elektrikCiz() {
    const saatlik = dosya('elektrik_saatlik'), haftalik = dosya('elektrik_haftalik');
    const s = (saatlik || []).filter((r) => !yok(r.tuketim_mwh)).sort((a, b) => (a.zaman < b.zaman ? -1 : 1));
    const son = sonEleman(s);
    const tamlar = haftalik && son ? tamHaftalar(haftalik, son.tarih) : [];
    const kap = $('#elektrik-kpi');
    if (!haftalik || !son) kap.replaceChildren(...izlemeKpiBos('elektrik', ['Günlük tüketim', 'İş günü 06–09', 'Hafta sonu 11–19', 'Son ölçüm'], ['elektrik_haftalik', 'elektrik_saatlik'], 'Elektrik'));
    else {
      const aralik = (h) => gunMetin(h.hafta_basi, true) + '–' + gunMetin(gunEkle(h.hafta_basi, 6));
      const enSon = sonEleman(tamlar);
      const hk = (alan, etiket) => {
        const h = tamlar.filter((r) => !yok(r[alan])).pop();
        return kpi({ kaynak: 'elektrik', etiket: etiket + ', yıllık', deger: h ? B.isaretli(h[alan]) : '—', sinif: 'notr',
          alt: h ? (h === enSon ? 'Son tam hafta ' : 'Hafta ') + aralik(h) : 'Karşılaştırma yok', spark: tamlar.slice(-26).map((r) => r[alan]) });
      };
      const fark = !yok(son.normal) && son.normal ? (son.tuketim_mwh / son.normal - 1) * 100 : null;
      kap.replaceChildren(hk('gun_toplam_yillik_degisim', 'Günlük tüketim'), hk('zorunlu_sabah_yillik_degisim', 'İş günü 06–09'), hk('hafta_sonu_gunduz_yillik_degisim', 'Hafta sonu 11–19'),
        kpi({ kaynak: 'elektrik', etiket: 'Son ölçüm, saatlik tüketim', deger: F[0](son.tuketim_mwh), birim: 'MWh', degisim: fark != null ? 'normale göre ' + B.isaretli(fark, 1) : null, sinif: 'notr',
          alt: gunMetin(son.tarih) + ' ' + String(son.saat).padStart(2, '0') + ':00' }));
    }
    const sg = $('#elektrik-saatlik-grafik');
    if (!s.length) bosYaz(sg, izlemeBekliyor('elektrik_saatlik', 'Elektrik'));
    else {
      cizgiGrafik(sg, { etiket: 'Türkiye saatlik elektrik tüketimi, son 21 gün; ve aynı gün ve saatin önceki 8 haftalık ortancası', ipTolerans: 6, sonEtiket: false,
        yBicim: (v) => F[0](v / 1000) + ' bin', ipBicim: (v) => F[0](v) + ' MWh',
        ipBaslik: (d) => d.getUTCDate() + ' ' + AY[d.getUTCMonth()] + ', ' + String(d.getUTCHours()).padStart(2, '0') + ':00',
        seriler: [{ ad: 'Normal (önceki 8 hafta)', renk: 'var(--faint)', kalin: 1.2, noktalar: s.map((r) => ({ x: tarih(r.zaman), y: r.normal })) },
          { ad: 'Tüketim', renk: 'var(--elektrik)', kalin: 1.6, noktalar: s.map((r) => ({ x: tarih(r.zaman), y: r.tuketim_mwh })) }] });
    }
    const hg = $('#elektrik-haftalik-grafik');
    const yillik = tamlar.filter((x) => !yok(x.gun_toplam_yillik_degisim));
    if (!yillik.length) bosYaz(hg, haftalik ? 'Yıllık karşılaştırma için en az bir yıllık veri gerekiyor.' : izlemeBekliyor('elektrik_haftalik', 'Elektrik'));
    else {
      const n = (alan) => yillik.map((x) => ({ x: tarih(x.hafta_basi), y: x[alan] }));
      cizgiGrafik(hg, { yuzde: true, etiket: 'Haftalık elektrik tüketiminin yıllık değişimi', ipBicim: (v) => B.isaretli(v, 1), ipBaslik: (d) => gunMetin(d) + ' haftası', ipTolerans: 10, referanslar: [{ y: 0 }], bosluk: 8 * 864e5,
        seriler: [{ ad: 'İş günü 06–09', renk: 'var(--s1)', kalin: 1.3, noktalar: n('zorunlu_sabah_yillik_degisim') },
          { ad: 'Hafta sonu 11–19', renk: 'var(--s3)', kalin: 1.3, noktalar: n('hafta_sonu_gunduz_yillik_degisim') },
          { ad: 'Günlük toplam', renk: 'var(--elektrik)', kalin: 2.4, noktalar: n('gun_toplam_yillik_degisim') },
          { ad: 'Bayram günleri, geçen yılın bayramına göre', renk: 'var(--elektrik)', sadeceNokta: true, noktalar: bayramNoktalari(haftalik, yillik[0].hafta_basi, son.tarih) }] });
    }
    karsilastirmaCiz(tamlar);
  }

  // Trafik ve elektrik aynı ISO haftalarında, ayrı panellerde ve ortak zaman ekseninde
  function karsilastirmaCiz(elektrikHaftalar) {
    const kap = $('#karsilastirma-icerik');
    const mh = dosya('mobilite_haftalik'), ms = dosya('mobilite_saatlik');
    const msSon = sonEleman((ms || []).map((r) => r.tarih).filter(Boolean).sort());
    const trafik = mh && msSon ? tamHaftalar(mh, msSon).filter((x) => !yok(x.istege_bagli_yillik_degisim)) : [];
    const elektrik = (elektrikHaftalar || []).filter((x) => !yok(x.gun_toplam_yillik_degisim));
    if (!trafik.length || !elektrik.length) { bosYaz(kap, !mh || !dosya('elektrik_haftalik') ? 'Trafik ve elektrik verisi yükleniyor…' : 'Ortak hafta yok.'); return; }
    const ilk = Math.max(+tarih(trafik[0].hafta_basi), +tarih(elektrik[0].hafta_basi));
    const sonT = Math.max(+tarih(sonEleman(trafik).hafta_basi), +tarih(sonEleman(elektrik).hafta_basi));
    const aralik = [new Date(ilk), new Date(sonT)];
    const icinde = (l) => l.filter((x) => +tarih(x.hafta_basi) >= ilk);
    const ortak = icinde(trafik).filter((x) => elektrik.some((e) => e.hafta === x.hafta)).length;
    const ust = el('div', { class: 'grafik' }), alt = el('div', { class: 'grafik' });
    kap.replaceChildren(el('span', { class: 'panel-etiket trafik', text: 'İstanbul isteğe bağlı hareketlilik · İBB' }), ust,
      el('span', { class: 'panel-etiket elektrik', text: 'Elektrik tüketimi, günlük toplam · EPİAŞ (Türkiye)' }), alt,
      el('p', { class: 'kart-ayak', text: ortak + ' ortak hafta. Birlikte hareket nedensellik göstermez: hava, bayramlar, okul takvimi ve sanayi üretimi ikisini birden etkileyebilir.' }));
    const ortakSecenek = { yukseklik: 170, yuzde: true, xAralik: aralik, ipBicim: (v) => B.isaretli(v, 1), ipBaslik: (d) => gunMetin(d) + ' haftası', ipTolerans: 10, referanslar: [{ y: 0 }], bosluk: 8 * 864e5 };
    const ilkHafta = new Date(ilk).toISOString().slice(0, 10);
    cizgiGrafik(ust, { ...ortakSecenek, etiket: 'İstanbul isteğe bağlı hareketliliğin yıllık değişimi',
      seriler: [{ ad: 'İsteğe bağlı hareketlilik', renk: 'var(--trafik)', kalin: 2, noktalar: icinde(trafik).map((x) => ({ x: tarih(x.hafta_basi), y: x.istege_bagli_yillik_degisim })) },
        { ad: 'Bayram, geçen yılın bayramına göre', renk: 'var(--trafik)', sadeceNokta: true, noktalar: bayramNoktalari(mh, ilkHafta, msSon) }] });
    const esSon = sonEleman((dosya('elektrik_saatlik') || []).map((r) => r.tarih).filter(Boolean).sort()) || msSon;
    cizgiGrafik(alt, { ...ortakSecenek, etiket: 'Türkiye elektrik tüketiminin yıllık değişimi',
      seriler: [{ ad: 'Elektrik tüketimi', renk: 'var(--elektrik)', kalin: 2, noktalar: icinde(elektrik).map((x) => ({ x: tarih(x.hafta_basi), y: x.gun_toplam_yillik_degisim })) },
        { ad: 'Bayram, geçen yılın bayramına göre', renk: 'var(--elektrik)', sadeceNokta: true, noktalar: bayramNoktalari(dosya('elektrik_haftalik'), ilkHafta, esSon) }] });
  }

  cizimler['akaryakit-mobilite'] = () => { yakitCiz(); mobiliteCiz(); elektrikCiz(); };
