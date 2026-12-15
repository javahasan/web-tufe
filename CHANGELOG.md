# Değişiklik günlüğü

Sürüm numaraları `pyproject.toml`'dadır. Kararlı veri arayüzü (`gunluk.parquet`, `gunluk_ozet.csv`,
`aylik.csv`; bkz. [veri sözlüğü](docs/VERI_SOZLUGU.md)) için sütun silme, yeniden adlandırma ya da
anlam değişikliği burada ayrıca yazılır. Kararların gerekçeleri: [docs/KARARLAR.md](docs/KARARLAR.md).

## 1.0.0 — yayımlanmadı

İlk kapanış sürümü: yöntemdeki sessiz noktalar görünür yapıldı, işletim belgelendi. Endeks yöntemi
değişmedi; kararlı arayüze yalnızca sütun eklendi. Ham kayıtlardaki düzeltmeler (iki günün doğru
güne taşınması, 18.11 İstanbul temizliği) yakın günleri küçükçe revize etti (aşağıda, "Veri"). Yeni
toplama korumalarının ilk gerçek çalışması 16.12.2026'dadır.

### Toplama

- Kaynağın günlük güncellemesi beklenir (K7): GitHub'daki karar işi market toplamasından önce kaynağa
  tek bir arama isteği atıp son güncellemeyi okur; güncellenmediyse 15 dakika arayla en geç 14:00'e
  kadar bekler (`config/ayarlar.yaml` → `toplama.yenilenme_son_saat`, `toplama.yenilenme_aralik_dk`).
  O saate kadar güncellenmezse o çalışmada market adımı atlanır ve deneme sayılmaz; 14:00'ten sonra
  gelen tetikleyici beklemeden bir kez bakar; kaynak o gün hiç güncellenmezse gün eksik kalır. İlk
  yoklama başarısızsa 1 dakika arayla 3 kez yinelenir, yine olmazsa beklemeden toplanır
  ("denetlenemedi" uyarısı); bekleme sırasında başarısız olan yoklama beklemeyi bitirmez ("durumu
  bilinmiyor" uyarısı). Yanıtta ürün var ama `indexTime` okunamıyorsa `::error::` yazılır ve
  beklemeden toplanır. Karar ve kaynak satırları çalışmanın özet sayfasına yazılır.
- Toplayıcı, kaynak toplama sürerken yenilenirse (bir şehirde önceki günün ve kayıt gününün satırları
  bir arada) önceki günün satırını içeren sorguları hemen ve bir kez yeniden sorar; aynı ürün-şube iki
  sorguda geldiyse kayıt gününün satırını tutar. Sonra kaynağın güncelleme günü (`indeks_zamani`)
  kayıt gününden farklı kalan satırları kaydetmez. Sonuç: geçmiş bir gün `webtufe topla --tarih` ile
  sonradan toplanamaz (hiçbir şey kaydedilmez).
- Bir şehrin bütün satırları eskiyse şehir kaydedilmez ve o deneme durur: sırası gelmemiş şehirler
  sorulmaz, hepsi başarısız sayılır, komut 1 koduyla biter. Önceden toplanmış şehirler artık başarısız
  yazılmaz.
- Yeniden sorma sırasında sunucu istekleri art arda reddederse (sunucu erişimi kesiyor olabilir) ana
  döngüdeki gibi durulur: şehrin o ana dek toplanan satırları (eskileri süzülerek) kaydedilir, kalan
  şehirler sorulmaz ve başarısız sayılır, komut 0 dışı kodla biter.
- Bir şehrin hiçbir satırında `indexTime` okunamazsa (API'nin biçimi değişmiş olabilir) şehir
  süzülmeden kaydedilir ama komut 1 koduyla biter; GitHub'daki iş başarısız olur ve e-postayla bildirir.
- Yeni: `.venv/bin/python scripts/gunluk_karar.py --yokla` kaynağa tek istek atıp son güncellemesini yazar
  (GitHub jetonu gerekmez; çıkış 0 bugün güncellendi, 1 güncellenmedi, 2 hata ya da bilinmiyor).
- Ayarların denetimi: `toplama.yenilenme_son_saat` "SS:DD" (00:00-23:59, tırnak içinde) olmalı,
  `toplama.yenilenme_aralik_dk` 1-60 arası tam sayı; geçersiz değer uyarıyla 14:00 ve 15'e düşer.
  PyYAML'lı ve PyYAML'sız okuma aynı sonucu verir.
- `toplama.izinler.marketfiyati` true değilse günlük iş market adımını atlar (`zorla` ile de), EPDK
  toplaması sürer; her saat başarısız çalışma ve e-posta üretilmez.
- Zaman sınırları: karar işi 5'ten 340 dakikaya (bekleme en çok 330 dakika), toplama işi 240'tan 340
  dakikaya; yeni adım sınırları Fiyatları topla 150, Testler 15, Endeksi hesapla 30, Manşetler 15 dakika;
  Akaryakıt 100 (değişmedi). Adım sınırlarının toplamı işin sınırına sığar (işin sınırı aşılırsa "Kaydet"
  çalışmaz); `tests/test_gunluk_is_akisi.py` denetler. Takılmış çalışma eşiği 5 saatten 8 saate.
- `scripts/gunluk.sh` "eski yerel betik, kullanılmıyor" diye işaretlendi; elle toplama için
  [docs/ISLETIM.md](docs/ISLETIM.md#elle-toplama).

### Veri

Revizyon değerleri 14.12.2026'ya kadarki günlerle, düzeltmeden önceki hesaba göredir.

- `tarih=2026-12-02` ve `tarih=2026-12-10` kayıtları kaynağın gerçek günleri olan 01.12 ve 09.12'ye
  taşındı (yalnızca `tarih` sütunu ve klasör; K8). Eksik market günleri artık 02.12 ve 10.12.
  Revizyon: genel endekste en çok 0,0045 puan; Aralık 2026 aylık değişimi 1,1724'ten 1,1767'ye
  (%1,17 → %1,18).
- 18.11.2026 İstanbul kaydından kaynağın 17.11 fiyatını taşıyan 2.223 satır (15.250 satırın %14,6'sı)
  çıkarıldı (K11). Revizyon: genel endekste en çok 0,0131 puan (18.11), sonraki günler ~0,01 puan aşağı;
  18.11 günlük değişimi %−0,25'ten %−0,26'ya; 766 serinin 52'si etkilendi, madde düzeyinde 0,67 puana
  kadar (01112 alt sınıfı ve 0111211 maddesi); Aralık 2026 aylık değişimi 1,1767'den 1,1750'ye.
- İkisi birlikte: genel endekste en çok 0,0131 puan, 14.12'de −0,0057; Aralık 2026 aylık değişimi
  1,1724'ten 1,1750'ye (iki basamakta %1,17, yuvarlama sınırında).
- 15.12.2026 İstanbul'un ilk kaydı (ilk 64/244 sorgu, 21.384 satırın 6.109'u, %28,6 kaynağın 14.12
  fiyatı) silindi; İstanbul aynı gün yeniden toplandı (K12).

### Endeks

- Kısmi ay: ay penceresinin (1-24) %60'ından azı gözlenen ay "kısmi" sayılır
  (`endeks.ay_asgari_gun_orani`, varsayılan 0,6). `aylik.csv`'ye `kismi`, `aylik_kismi` ve
  `yillik_kismi` sütunları eklendi. Aralık 2026 aylık değişimi kısmi Kasım bazına dayanır ve
  "kısmi baz" diye işaretlenir (K6).
- Sepet yılı: `gunluk.parquet` ve `gunluk_ozet.csv`'ye `sepet_yili` sütunu eklendi. Yılın TÜİK sepeti
  yokken önceki yılınkine düşmek artık UYARI'dır; `webtufe rapor` başlığında sepet yılı ve gerekirse
  "(UYARI: <yıl> sepeti yok)" yazar (K5).
- Uzun kesinti: ardışık toplama günleri arasında 7 günden uzun boşluk `webtufe hesapla`'da UYARI.
- Yeni komut `webtufe bakim [--bugun]`: ağ gerektirmeden tarihe bağlı işleri denetler (okul takvimi,
  sabit tatiller, yılın sepeti, eşleme kodları); çıkış 0 sorun yok, 3 dikkat. Yılın sepeti yoksa 9
  Şubat dahil yalnızca bilgi, 10 Şubat'tan itibaren (10 Şubat dahil) dikkat (K10).
- Testler depodaki takvime ve en son sepete bağlı değil: eşleme testi yalnızca yazım hatasını yakalar
  (her kural kodu depodaki sepetlerden birinde olmalı). En son sepette olmayan kural kodu testleri ve
  endeks hesabını durdurmaz; `webtufe bakim` ve `webtufe sepet-karsilastir` DİKKAT verir. Depodaki
  takvim testlerde değil, `webtufe bakim`da denetlenir.
- Yeni komut `webtufe sepet-karsilastir [--yil] [--onceki]`; `webtufe sepet --yil` varsayılanı içinde
  bulunulan yıl ve indirdikten sonra karşılaştırmayı kendiliğinden yazdırır.
- `webtufe mobilite hesapla` ve `webtufe elektrik hesapla`, okul takviminin bitişine 60 gün ya da daha
  az kalınca UYARI yazar.

### İşletim

- GitHub iş akışı: yeni yılın TÜİK sepeti her gün denenir, yoksa `::warning::`; kurulum
  `constraints.txt`'deki sabit sürümlerle (Python 3.14); testler kırılırsa endeks ve manşetler
  hesaplanmaz, yalnızca ham veri kaydedilir; en az yetki (`permissions: {}`, yazma yalnızca kayıt
  işinde); commit başlığı toplanan günü gösterir (`Veri: <gün>`, farklıysa kayıt saatiyle).
- Mac tetikleyicisi `local.webtufe.tetikle`: 09:05'te ve oturum açılınca (K4) GitHub'daki toplamayı
  başlatır; `scripts/tetikle_kur.sh` ile kurulur. gh oturumu düşerse, dünkü toplama eksikse ve
  `webtufe bakim` dikkat isterse bildirim gösterir.
- `webtufe.__version__` 1.0.0 (`pyproject.toml` ile aynı; test denetler); derleme arka ucu
  `setuptools==84.2.1` ile sabit (SPDX lisans alanı en az 77 ister; `pip -c` yalıtılmış derlemeye uygulanmaz).
- Toplama ve karar testleri depodaki config değerlerine bağlı değil: kendi ayar metinlerini geçici
  klasöre yazar; depodaki config yalnızca yapı (anahtarlar, okunabilirlik) için denetlenir. Testler ağa
  çıkmaz ve gerçekten beklemez.

### Platform

- Veri yaşı çipleri (2 günden eskiyse sarı), EVDS bağlayıcısı yoksa tek açıklama şeridi.
- Sepet yılı ve kapsam veriden okunur; önceki yılın sepeti kullanılıyorsa uyarı.
- Soru aracı "kısmi baz" işaretlerini taşır.
- Alt bilgiye bağımsızlık notu ve açılır "Yöntem ve sınırlar" bölümü (bilinen veri boşlukları dahil).
- Tanı kaydı yazıcısı kaldırıldı; artık kullanılmayan eski sayfalar (`pano/site`, `pano/taslak`,
  `pano/analiz`, `pano/depo`, `pano/index.html`) ve üreticileri silindi.
- `tests/test_platform.py`: `pano/platform/index.html`'in `birlestir.py` çıktısıyla aynı olduğunu ve
  yüklenen dosyaların sayfanın okuduklarıyla eşleştiğini denetler.
- Veri yaşı çipleri dar ekranda satır kırar (yatay kaydırma yok).
- EVDS kullanılamadığında şerit, çip ve "Resmi serileri yükle" düğmesi nedeni koda göre söyler
  (bağlayıcı ekli değil, izin verilmedi, oturum düştü, sayfa bildirimi eksik ya da izleyici EVDS'yi bu
  sayfa için kapatmış); ekleme/izin önerisi yalnızca kullanıcının düzeltebileceği durumlarda verilir.
- Kutucuklar "yükleniyor", "dosya okunamadı" ve "veri yok" durumlarını ayırır; iskelet yalnızca dosya
  gerçekten yüklenirken görünür. Kişisel Enflasyon'da grafik ve tutar hesaplayıcı özet boşken de çizilir.
- "Bilinen boşluklar" veri düzeltmelerine göre yeniden yazıldı (02.12 ve 10.12 boşlukları, 18.11
  İstanbul temizliği, 15.12 İstanbul'un yeniden toplanması, 16.12.2026'dan itibaren kaynağı bekleme);
  grafik notu "Market fiyatı alınamayan günler" der ve tek günlük boşluğu tek tarih olarak yazar.
- Yeniden üretilen `index.html` henüz platforma yayımlanmadı.

### Belgeler ve lisans

- README yeniden yazıldı: bağımsızlık notu (K2), fiyat tanımı, gözlem saati, kısmi baz, sepet geçişi,
  revizyonlar, veri boşlukları, kaynaklar ve lisanslar.
- Yeni: [docs/ISLETIM.md](docs/ISLETIM.md) (işletim el kitabı), [docs/KARARLAR.md](docs/KARARLAR.md),
  [docs/BAKIM_TAKVIMI.md](docs/BAKIM_TAKVIMI.md), [docs/VERI_SOZLUGU.md](docs/VERI_SOZLUGU.md).
- Kod MIT lisanslıdır (`LICENSE`); veriler her kaynağın kendi koşullarına tabidir (K3). Yeni:
  [data/README.md](data/README.md) (kaynak başına koşul ve kaynak gösterme).
- İşletim el kitabına kaynak yenilenmediğinde ne yapılacağı ve karar ile toplayıcının log satırları
  (madde 15), GitHub uzun süre çalışmazsa yalnızca ham veriyi gönderen elle toplama (madde 16, kaynak
  denetimi `--yokla` ile) ve izlenen dosyaları yazan komutların ayrı kopyada denenmesi ("Yerel
  denemeler") eklendi. Komutlar `.venv/bin/python` ile yazıldı.
- Ocak sepet geçişi: bir kural kodunu yeni koda taşımanın önceki yılı da revize ettiği ve güvenli
  seçenekler yazıldı; yıla göre madde kodu açık bir iyileştirme olarak bakım takvimine alındı.

## 1.0 öncesi

- **12.11.2026** — İlk toplama (3 şehir) ve endeksin bazı: 12.11.2026 = 100.
- **17.11.2026** — Manşet filtreleri: liste fiyatı, en az 2 zincir, "en pahalı" için 5 kat kuralı.
- **18.11.2026** — İlk commit; depo herkese açık GitHub'a taşındı, günlük toplama GitHub Actions'ta.
- **24.11.2026** — Pano gerçek veriye geçti; EPDK akaryakıt ve LPG toplaması; İBB trafik indeksi ve
  hareketlilik göstergeleri (Mac'ten gönderilir); TCMB EVDS serileri.
- **25.11.2026** — Canlılık matrisi ve senaryo kaydırıcıları; pano ve soru-yanıt sayfası tek sayfada:
  Web TÜFE Platformu.
- **08.12.2026** — EPİAŞ saatlik elektrik tüketimi; platform dosyalarını hazırlayan `pano_yukle.py
  hazirla` adımı; bayram haftalarının önceki yılın bayramıyla karşılaştırılması.
- **10.12.2026** — Platform yeni claude.ai hesabında; GitHub'da saatlik tetikleyici ve karar betiği;
  EPDK eksik illerin aynı gün yeniden denenmesi; akaryakıt il boşlukları için kesin çıkarım.
