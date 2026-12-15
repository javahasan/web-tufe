# Web TÜFE

Market raflarından her gün toplanan fiyatlarla hesaplanan **günlük**, deneysel bir tüketici fiyat
endeksi. Amaç, resmi aylık TÜFE'nin yanında her gün güncellenen bir fiyat göstergesi ve deflatör
elde etmek.

> **Bağımsızlık notu.** Bu proje [webtufe.com](https://www.webtufe.com) ile bağlantılı değildir:
> onun yayımlanmış yönteminden uyarlanmış bağımsız ve deneysel bir hesaplamadır. **TÜİK'in resmi
> TÜFE'si değildir** ve resmi TÜFE ile hiçbir yerde birleştirilmez. Kapsam şimdilik yalnızca market
> ürünleridir (TÜİK sepet ağırlığının %27,7'si).

Belgeler: [işletim el kitabı](docs/ISLETIM.md) · [kararlar](docs/KARARLAR.md) ·
[bakım takvimi](docs/BAKIM_TAKVIMI.md) · [veri sözlüğü](docs/VERI_SOZLUGU.md) ·
[veri lisansları](data/README.md) · [değişiklikler](CHANGELOG.md)

## Durum (15 Aralık 2026, sürüm 1.0.0)

| Parça | Durum | Nerede, nasıl |
|---|---|---|
| Market fiyatları (marketfiyati.org.tr) | 12.11.2026'dan beri; 3 şehir (İstanbul Anadolu, Ankara, İzmir), 7 zincir, günde ~55 bin fiyat | GitHub Actions, günde bir kez, kaynağın o günkü güncellemesinden sonra. Kaçan günler: "Veri boşlukları" |
| TÜİK sepeti ve ağırlıkları | 2026 sepeti (428 madde, 174 alt sınıf). 2027 sepeti Şubat 2027 başında, Ocak TÜFE'siyle beklenir | GitHub Actions, yılın sepeti yoksa her toplama çalışmasında dener (`webtufe sepet`) |
| Eşleme kuralları | 164 madde; sepet ağırlığının %27,7'si (gıdanın tamamı, 13 ana gruptan 4'ü) | `config/eslestirme_marketfiyati.yaml` |
| Endeks | Zincirleme Jevons + yıllık zincirlenen Laspeyres + aylık ortalama; ana gruplar, COICOP düzeyleri, özel göstergeler (yaklaşık) | GitHub Actions, her toplamadan sonra (`webtufe hesapla`) |
| Akaryakıt ve LPG (EPDK) | 24.11.2026'dan beri 81 il; 8 firma ülke ortalaması 2023'ten. Endekse girmez | GitHub Actions, market toplamasından sonra |
| İstanbul trafik indeksi (İBB) | Saatlik seri Eylül 2024'ten, günlük arşiv 2015-2024. Endekse girmez | Mac'te, Claude zamanlanmış görevinde (servis GitHub'dan erişilemiyor) |
| Elektrik tüketimi (EPİAŞ) | Türkiye geneli, saatlik, 2023'ten. Endekse girmez | Mac'te, aynı görevde (hesap bilgisi Mac'in Anahtar Zinciri'nde) |
| Web TÜFE Platformu | Tek sayfa, beş sekme, soru penceresi; resmi seriler izleyicinin TCMB EVDS bağlayıcısıyla | claude.ai artifact'i; veriler Mac'teki görevle yüklenir |
| Zamanlama | GitHub'da saatlik tetikleyici + karar betiği; Mac'te 09:05'te ve oturum açılışında tetikleyici; Claude görevleri 11:30, 15:30 ve pazartesi 12:30 | "Günlük işletim" |
| Testler | `.venv/bin/python -m pytest -q` | `tests/`; GitHub'da her toplamadan sonra da çalışır |
| Diğer kaynaklar (giyim, enerji, ulaştırma, hizmetler…) | Yok; v1.0 kapsamı dışında | |

## Yöntem

Kaynaklar: Gedik Yatırım, *Enflasyon Görünümü Kasım 2025* (Web TÜFE metodoloji kutusu); Web TÜFE,
*PCE Metodolojisi ile Uyarlanması* teknik dokümanı (Mayıs 2026); E. Ocakverdi, *Enflasyondaki
yavaşlamayı günlük fiyatlardan takip etmek* (Eylül 2026).

| Adım | Web TÜFE | Bu proje |
|---|---|---|
| Sepet | TÜİK sepetindeki maddeler; web'den derlenebilen 337/407 madde, ağırlıklar 100'e tamamlanır | Yılın TÜİK sepeti (2026: 428 madde). Kapsanmayan maddelerin ağırlığı kapsananlara orantılı dağıtılır; kapsam oranı her seri ve gün için yazılır (`kapsam`) |
| Ağırlık | 2022 madde ağırlıkları + 2025 temel başlık ağırlıkları | TÜİK **alt sınıf** ağırlıkları (resmi). TÜİK madde ağırlığı yayımlamıyor; alt sınıf ağırlığı maddelere **eşit** dağıtılır (isteğe bağlı `config/madde_agirliklari.csv` ile değiştirilebilir; depoda yok) |
| Madde endeksi | Her gün fiyatlar önceki güne oranlanır, madde içinde **geometrik ortalama** alınır | Aynı (zincirleme Jevons). Gözlem birimi = şehir × zincir × ürün. Ürün en çok 7 gün önceki son fiyatıyla eşleşir. 2,5 katından fazla artan ya da 2,5'te birinden aza düşen fiyat oranı aykırı sayılıp atılır |
| Üst düzey | Zincirleme **Laspeyres**; Ocak'ta yeni ağırlıklar, 31 Aralık bağlantı günü | Aynı. Yıl içinde kapsama giren madde, girdiği güne kadar serinin seyrini izlemiş sayılır (seri kırılmaz) |
| Baz | 31.12.2024 = 100 | İlk toplama günü (12.11.2026) = 100 (geçmiş fiyat çekilemiyor) |
| Aylık | Ayın ilk 24 gününün geometrik ortalaması, ayın 24'ünde kesinleşir | Aynı (`config/ayarlar.yaml` → `aylik_son_gun`, `aylik_ortalama`). Az günle hesaplanan ay "kısmi" diye işaretlenir (aşağıda) |
| Kaynaklar | Online süpermarketler, fiyat karşılaştırma siteleri, e-ticaret, kamu ve belediye siteleri, hizmet uygulamaları; günde 1 milyondan fazla fiyat | Yalnızca marketfiyati.org.tr (3 şehir, 7 zincir). EPDK, İBB ve EPİAŞ verisi kaydedilir ama endekse girmez |
| Çekirdek göstergeler | B, C, D, E, F, mevsimlik ürünler hariç | B, C, D, E, mevsimlik hariç, mallar/hizmet, enerji, işlenmiş/işlenmemiş gıda. **Yaklaşık**: TÜİK COICOP 2018 için madde listesini yayımlamadı. F (yönetilen fiyatlar) yok. Kapsam düşük olduğu için bazı göstergeler fiilen Genel endeksle aynı maddelerden oluşur |

**Fiyat tanımı.** Endekse giren fiyat, kaynağın her şube için verdiği `fiyat` alanıdır: o gün rafta
geçerli satış fiyatı, **indirim varsa indirimli fiyat**. Aynı gün aynı şehirde aynı zincirin birden
fazla şubesi aynı ürünü veriyorsa ortancası alınır (`webtufe/endeks.py`, `madde_gunluk_ozet`).
İndirimsiz fiyat (`indirimsiz_fiyat`) ham veride saklanır ama endekste kullanılmaz; bu yüzden bir
kampanyanın başlaması ve bitmesi endekste geçici bir düşüş ve geri dönüş olarak görünür. Yalnızca
günün "en çok zamlanan / ucuzlayan" manşetleri liste (indirimsiz) fiyatları karşılaştırır ve
değişimin en az iki farklı zincirde aynı yönde görülmesini ister.

**Gözlem zamanı.** Kaynak fiyatları günde bir kez, bütün ürünler için ~10 dakika süren toplu bir
güncellemeyle yeniler; ham verideki `indeks_zamani` (kaynağın `indexTime` alanı) bu güncellemenin
saatidir. 12.11–14.12.2026 arasında güncelleme 07:36 ile 12:11 arasında yapıldı (Aralık'ta 08:16 ile
11:20 arasında başladı; 12 günün 10'unda 09:05'ten sonra). Yeni fiyatlar bu saatten 40-60 dakika sonra
sunulmaya başlıyor ve geçiş toplama sürerken de olabiliyor (15.12.2026: indeks saati 08:17-08:27,
geçiş ~09:15). 16.12.2026'dan itibaren (sürüm 1.0.0) toplama kaynağın o günkü güncellemesini
**bekler**, geçiş toplama sırasında gelirse eski çıkan sorguları hemen yeniden sorar (aşağıda ve
"Günlük işletim"); bir günün gözlemi, kaynağın o günkü güncellemesidir. Gün içinde başlayıp biten bir
kampanya bu yüzden hiç görünmeyebilir. `toplama_zamani` ise şehrin toplaması **bittiğinde** yazılan
tek bir damgadır (bir şehir ~30 dakika, 3 şehir ~1,5 saat sürer).

**Kaynak güncellenmeden yapılan toplama.** Toplama kaynağın o günkü güncellemesinden önce yapılırsa
bir önceki günün fiyatları alınır. Bilinen durumlar, hepsi 15.12.2026'da düzeltildi (revizyon:
aşağıda, "Revizyonlar"; kararlar: [docs/KARARLAR.md](docs/KARARLAR.md), K8, K11, K12):

- 01.12 ve 09.12'nin çalışmaları gece yarısından sonra, kaynak güncellenmeden başladı ve kaynağın 01.12
  ve 09.12 fiyatlarını `tarih=2026-12-02` ve `tarih=2026-12-10` klasörlerine yazdı. Kayıtlar kaynağın
  gerçek günlerine (01.12 ve 09.12) taşındı; kaynağın 02.12 ve 10.12 fiyatları hiç alınmadı (bkz.
  "Veri boşlukları").
- 18.11 İstanbul kaydında kaynak toplama sürerken yenilenmişti: 15.250 satırın 2.223'ü (%14,6; ilk
  16/232 sorgu) kaynağın 17.11 fiyatıydı. Bu satırlar çıkarıldı; kayıtta 18.11'in 13.027 satırı kaldı.
- 15.12 İstanbul'un 09:08'de başlayan ilk toplamasında ilk 64/244 sorgu (21.384 satırın 6.109'u,
  %28,6) kaynağın 14.12 fiyatını aldı. Kayıt silindi, İstanbul aynı gün yeniden toplandı. Ankara ve
  İzmir'in 15.12 kayıtları temizdi.

16.12.2026'dan itibaren (sürüm 1.0.0) üç koruma var:

- GitHub'daki karar işi market toplamasından önce kaynağın bugün güncellendiğine bakar; güncellenmediyse
  15 dakika arayla en geç 14:00'e kadar bekler. O saate kadar güncellenmezse o çalışmada market adımı
  atlanır; sonraki tetikleyiciler beklemeden birer kez bakar, kaynak o gün hiç güncellenmezse gün eksik
  kalır.
- Toplayıcı bir şehirde hem önceki günün hem kayıt gününün satırlarını görürse (kaynak toplama
  sürerken yenilendi) önceki günün satırını içeren sorguları hemen ve bir kez yeniden sorar.
- Toplayıcı, `indeks_zamani` günü kayıt gününden (`tarih`) farklı kalan satırları kaydetmez. Bir şehrin
  bütün satırları öyleyse kaynak henüz yenilenmemiştir: şehir kaydedilmez, o denemede sırası gelmemiş
  şehirler de sorulmaz ve deneme başarısız sayılır.

Denetim ve ne yapılacağı: [docs/ISLETIM.md, madde 15](docs/ISLETIM.md#kaynak-guncellenmeden).

**Ay penceresi ve "kısmi baz".** Aylık endeks, ayın 1-24 günlerinde gözlenen günlerin geometrik
ortalamasıdır. Bu pencerenin %60'ından azı (24 günün 15'inden azı; ayar `endeks.ay_asgari_gun_orani`)
gözlenmişse ay **kısmi** sayılır (`aylik.csv` → `kismi`; süren ay da günler dolana kadar kısmi
görünür). Değer silinmez; ona dayanan değişim işaretlenir: `aylik_kismi` (önceki ay kısmi) ve
`yillik_kismi` (12 ay önceki ay kısmi). Toplama 12.11.2026'da başladığı için Kasım 2026'da yalnızca
9 gün var: **Aralık 2026 aylık değişimi kısmi baza dayanır** ve gösterildiği her yerde "kısmi baz"
diye yazılır (`webtufe rapor`, platformdaki soru aracı ve yöntem notu). Aynı nedenle Kasım 2027
yıllık değişimi de kısmi baza dayanacak. Aralık 2026 penceresi en az 15 günle dolarsa ilk kısmi
olmayan aylık değişim Ocak 2027'ninki (24.01.2027'de kesinleşir), ilk kısmi olmayan yıllık değişim
Aralık 2027'ninki olur.

**Yıl geçişi ve sepet yılı.** Her yılın günleri o yılın TÜİK ağırlıklarıyla hesaplanır; bağlantı
günü önceki yılın son günüdür. TÜİK yeni yılın ağırlıklarını Şubat başında, Ocak TÜFE'siyle
yayımlar; o zamana kadar önceki yılın sepeti kullanılır. Bu sessiz değildir:

- `webtufe hesapla` UYARI yazar ve çalıştırılacak komutu söyler; GitHub'daki iş her çalışmada
  `::warning::` verir. `webtufe bakim` 9 Şubat dahil bunu yalnızca bilgi satırı olarak yazar
  (çıkış 0, Mac bildirmez); 10 Şubat'tan itibaren (10 Şubat dahil) sepet hâlâ yoksa 3 koduyla çıkar ve
  Mac haftada bir bildirir (indirme çalışmıyor olabilir).
- Günlük çıktıların `sepet_yili` sütunu o günün ağırlıklarının hangi yılın sepetinden geldiğini
  gösterir. `webtufe rapor` başlığında "TÜİK <yıl> sepeti" yazar, önceki yıla düşülmüşse
  "(UYARI: <yıl> sepeti yok)" ekler. Platform sepet yılını ve kapsamı veriden gösterir ve önceki
  yılın sepeti kullanılıyorsa uyarı verir.
- TÜİK yayımladıktan sonraki **ilk toplama çalışması** (çoğunlukla ertesi sabah) sepeti indirir,
  önceki yılla karşılaştırma raporunu yazdırır ve bütün seri her gün yeniden hesaplandığı için
  **Ocak günleri yeni ağırlıklarla yeniden hesaplanır** (değerleri değişebilir). Aynı gün istenirse:
  Actions → Run workflow (`zorla`).
- Bir eşleme kuralının madde kodu **bütün geçmişe** uygulanır; yıla göre kod yoktur. Yeni sepette
  olmayan kural kodu testleri ve endeksi durdurmaz: `webtufe bakim` (DİKKAT, çıkış 3) ve
  `webtufe sepet-karsilastir` (DİKKAT satırı) bildirir, madde yeni yılın endeksinden düşer. Kodu
  yeni koda taşımak ise **önceki yılı da değiştirir**: önceki yılın sepetinde yeni kod olmadığı için
  madde önceki yılın endeksinden de düşer (denemede bir gıda maddesiyle 2026'da 01 ana grubunun
  kapsamı 1,000'den 0,990'a indi). Seçenekler ve adımlar:
  [docs/ISLETIM.md, madde 11](docs/ISLETIM.md#ocak-sepet-gecisi).

**Revizyonlar: geçmiş değerler neden değişebilir.** `webtufe hesapla` her gün bütün seriyi ham
veriden yeniden hesaplar. Bir ürünün hangi maddeye girdiği her hesapta ürünün **en son görülen**
adına ve kategorisine göre belirlenir ve bu karar ürünün bütün geçmiş fiyatlarına uygulanır
(`webtufe/endeks.py`, `ham_urunler`). Örnek: "Tipitip 27 Gr" adı "Tipitip Sakız 27 Gr" olunca ürünün
geçmişi şekerlemeden sakız maddesine geçti.

- Ölçek (10.12.2026): 23.829 üründen 1.371'inin adı en az bir kez değişti; 71 ürünün maddesi hangi
  adın kullanıldığına göre farklı çıkıyor.
- Etki: genel endekste ardışık hesaplar arasında genellikle 0,0001-0,002 puan, en çok 0,01 puan;
  madde düzeyinde 3,4 puana kadar.
- Revizyon yaratmayanlar: eksik günler, 7 günlük eşleşme penceresi, aykırı değer süzgeci, baz günü.
- Karar (10.12.2026): yöntem değiştirilmedi, bu küçük revizyonlar bilinçli olarak kabul edildi.
- Veri düzeltmeleri (15.12.2026; değerler 14.12'ye kadarki günlerle):
  - Taşıma (02.12 ve 10.12 kayıtları 01.12 ve 09.12'ye, K8): genel endeks ortak günlerde en çok
    0,0045 puan değişti; Aralık 2026 aylık değişimi 1,1724'ten 1,1767'ye (%1,17 → %1,18).
  - 18.11 İstanbul temizliği (2.223 satır, K11): genel endeks en çok 0,0131 puan değişti (18.11:
    100,1664 → 100,1533), sonraki günler ~0,01 puan aşağı kaydı; 18.11 günlük değişimi %−0,25'ten
    %−0,26'ya. 766 serinin 52'si etkilendi: ana gruplarda en çok 01 Gıda (0,0148), madde düzeyinde
    0,67 puana kadar. Aralık 2026 aylık değişimi 1,1767'den 1,1750'ye (%1,18 → %1,17).
  - İkisi birlikte, düzeltmeden önceki hesaba göre: genel endekste en çok 0,0131 puan, 14.12'de
    −0,0057; Aralık 2026 aylık değişimi 1,1724'ten 1,1750'ye (iki basamakta yine %1,17, ama yuvarlama
    sınırında; ay sürdükçe değişir).
- Bütün geçmişi yeniden yazan değişiklikler: `config/eslestirme_marketfiyati.yaml` (bir kuralın madde
  kodunu değiştirmek dahil), sepet (Ocak geçişi dahil) ya da `endeks` ayarları. Bu yüzden "kesin"
  (`kesin = True`) bir aylık değer de sonradan küçükçe değişebilir; yayımlanan değerlerin ayrı bir
  arşivi yoktur.
- Belirli bir günün o gün hesaplanan değeri git geçmişindedir: o günün ham verisini ekleyen commit
  (`git log --diff-filter=A -- data/ham/marketfiyati/tarih=…`) ve aynı günün sonraki kayıtları.
  Taşınan 01.12 ve 09.12'nin ilk kaydı eski klasör adlarındadır (`tarih=2026-12-02`,
  `tarih=2026-12-10`). 16.12.2026'dan itibaren (sürüm 1.0.0) commit başlığı (`Veri: <gün>`)
  toplanan günü gösterir; daha önceki commit'lerde kaydın yapıldığı günü gösterir (ör. 07.12 verisi
  "Veri: 2026-12-08" başlıklı commit'te).

**Uzun kesinti.** Ardışık iki toplama günü arasında 7 günden uzun boşluk olursa hiçbir fiyat önceki
fiyatıyla eşleşmez ve aradaki değişim endekse yansımaz. Yöntem bunun için değiştirilmedi;
`webtufe hesapla` durumu UYARI olarak yazar.

Henüz olmayanlar: mevsimlik madde giriş-çıkışı (ör. Kasım'da sepete giren nar, kivi),
mevsimsellikten arındırma, F göstergesi, TÜİK alt sınıf (TT02) ve özel gösterge (TT06)
karşılaştırma raporu, şehir ve zincir ağırlıkları.

## Veri boşlukları

Kaynağın geçmişi vermediği günler sonradan toplanamaz. Aynı liste platformun yöntem notunda da
var (`pano/platform/govde.html`, elle tutulur); yeni bir boşlukta ikisi birlikte güncellenir.

| Kaynak | Eksik günler | Neden | Kurtarılabilir mi |
|---|---|---|---|
| Market (marketfiyati) | 13–16.11.2026 | Otomatik toplama henüz kurulmamıştı (12.11 elle toplandı) | Hayır (kaynak geçmiş fiyat vermiyor) |
| Market (marketfiyati) | 02.12.2026, 10.12.2026 | 01.12 ve 09.12'nin çalışmaları gece yarısından sonra, kaynağın günlük güncellemesinden önce başladı. Kayıtları kaynağın 01.12 ve 09.12 fiyatlarıydı ve 15.12.2026'da o günlere taşındı; kaynağın 02.12 ve 10.12 fiyatları hiç alınmadı (yukarıda, "Kaynak güncellenmeden yapılan toplama") | Hayır |
| Market (marketfiyati), kısmi | 18.11.2026, İstanbul | Kaydın 2.223 satırı (15.250 satırın %14,6'sı; ilk 16/232 sorgu) kaynağın 17.11 fiyatıydı; bu satırlar 15.12.2026'da çıkarıldı. O gün İstanbul'da bu satırların ürün-şube gözlemleri yoktur | Hayır |
| Akaryakıt il fiyatları (EPDK) | 28.11 (kısmi: yalnızca 21/82 il), 29.11, 01.12, 07.12, 09.12.2026 | Servis kesintisi (HTTP 503) ve gecikmeli çalışmalar | Hayır; bazı il-günler için **kesin çıkarım** `data/cikti/akaryakit/` altında (28.11 ve 29.11 tamamen; 01.12, 07.12 ve 09.12 kısmen) |
| LPG il fiyatları (EPDK) | Yok | Servis tarihle sorgulanır; son 30 gün her çalışmada geri doldurulur | Evet (kendiliğinden) |
| İBB trafik, EPİAŞ elektrik | Yok | Servisler geçmişi verir; Mac açılınca kaçırılan günler dolar | Evet (kendiliğinden; Mac kapalıyken gecikir) |

Boşluk olmayan düzeltme: 15.12.2026 İstanbul'un ilk kaydında 21.384 satırın 6.109'u (%28,6) kaynağın
14.12 fiyatıydı; kayıt silindi ve İstanbul aynı gün yeniden toplandı.

## Günlük işletim

Ayrıntı, arızalar ve Mac kurulumu: **[docs/ISLETIM.md](docs/ISLETIM.md)**.

**GitHub Actions** (`.github/workflows/gunluk.yml`, "Günlük fiyat toplama") **her saat** tetiklenir
(`41 * * * *`). İlk iş ("karar", `scripts/gunluk_karar.py`) bugünün durumuna bakar: İstanbul saatiyle
09:00'u geçtiyse ve bugünün market şehirlerinden biri ya da EPDK il verisinde eksik varsa toplamayı
başlatır, yoksa birkaç saniyede biter. Market toplanacaksa önce kaynağın günlük güncellemesini bekler
(aşağıda). GitHub zamanlanmış tetikleyicileri seyrek ve geç ulaştırıyor: 10-15.12.2026 arasında 5
günde yaklaşık 6 tetikleyici geldi, toplamalar 09:37 ile 19:04 arasında başladı. Mac tetikleyicisi bu
yüzden önemlidir.

**Kaynağın güncellemesini bekleme** (16.12.2026'dan itibaren, sürüm 1.0.0; yalnızca GitHub'daki karar
işinde):

- Karar işi kaynağa her yoklamada tek bir arama isteği atar (toplayıcının uç noktası ve açık kimliği)
  ve ürünlerin en yeni `indexTime`'ından kaynağın son güncellemesini okur.
- Güncelleme bugün yapıldıysa ve üzerinden 20 dakika geçtiyse hemen toplar; daha yeniyse o süre
  dolana kadar bekler (güncelleme ~10 dakika sürüyor).
- Güncellenmediyse 15 dakikada bir yeniden bakar, en geç 14:00'e kadar (başlangıçtan en çok 330
  dakika; karar işinin sınırı 340 dakika). 14:00'e kadar güncellenmezse o çalışmada market adımı atlanır
  ("kaynak 14:00'e kadar yenilenmedi" uyarısı); bu deneme sayılmaz, EPDK eksikse çalışma onunla sürer.
  14:00'ten sonra gelen her tetikleyici beklemeden bir kez bakar: kaynak güncellenmişse toplar. Kaynak o
  gün hiç güncellenmezse o günün market fiyatı eksik kalır.
- İlk yoklama başarısız olursa (ağ ya da sunucu hatası, JSON olmayan ya da ürünsüz yanıt) 1 dakika
  arayla 3 kez yinelenir; dördü de başarısızsa beklemeden toplar ("kaynağın güncellemesi denetlenemedi"
  uyarısı; günü tutmayan satırları toplayıcı ayıklar). Bekleme sürerken başarısız olan yoklama beklemeyi
  bitirmez: "durumu bilinmiyor" uyarısı yazılır ve son başarılı yoklamanın sonucuyla sürülür.
- Yanıtta ürün var ama hiçbirinin `indexTime`'ı okunamıyorsa (ya da yanıtın yapısı değişmişse) API'nin
  biçimi değişmiş olabilir ve koruma kördür: karar `::error::` yazar ve beklemeden toplar; toplayıcı da
  aynı durumda şehri süzmeden kaydeder ve hata verir (e-posta).
- Yoklamanın "bugün" demesi her sorgunun yeni fiyatı aldığını göstermez (yeni fiyatlar 40-60 dakika
  sonra ve toplama sürerken de gelebiliyor). Doğruluğu toplayıcı sağlar: eski çıkan sorguları hemen
  yeniden sorar, yine eski kalan satırları kaydetmez.
- Karar işi beklerken çalışma "sürüyor" görünür; sonraki saatlik tetikleyiciler ve Mac tetikleyicisi
  "daha önce başlamış çalışma sürüyor" deyip biter. EPDK aynı işte market adımından sonra çalışır:
  kaynağın beklendiği günlerde akaryakıt görüntüsü market toplaması bittikten sonra (çoğu gün 11:00-16:00
  arası) alınır; 14:00 sınırına kalan günde market adımı atlanır ve EPDK sınırdan hemen sonra çalışır.
  Toplama ~1,5-2 saat sürdüğünden günün verisi platforma çoğu gün 15:30 görevinde gelir.
- Ayarlar: `config/ayarlar.yaml` → `toplama.yenilenme_son_saat` ("14:00"; "SS:DD", 00:00-23:59, tırnak
  içinde; geçersizse uyarıyla 14:00) ve `toplama.yenilenme_aralik_dk` (15; 1-60 arası tam sayı,
  geçersizse uyarıyla 15). Karar ve kaynak satırları çalışmanın özet sayfasında görünür.
- Elle yoklama (GitHub jetonu gerekmez, tek istek): `.venv/bin/python scripts/gunluk_karar.py --yokla`; çıkış 0
  bugün güncellendi, 1 güncellenmedi, 2 hata ya da bilinmiyor.

Toplama işinin adımları (işin zaman sınırı 340 dakika):

1. Karar gününü denetler (eski bir çalışmanın yeniden başlatılması bugünün fiyatını dünkü güne yazmasın).
2. Python 3.14 ve `constraints.txt`'deki sabit sürümlerle kurar.
3. Yılın TÜİK sepeti yoksa indirmeyi dener; alınamazsa `::warning::` verir (Ocak'tan TÜİK
   yayımlayana kadar).
4. Market fiyatlarını toplar (`webtufe topla --tarih <karar günü>`; 3 şehir, ~1,5 saat; adımın sınırı
   150 dakika). Kaynak toplama sürerken yenilenirse önceki günün satırını içeren sorguları hemen bir kez
   yeniden sorar; kaynağın güncelleme günü karar gününden farklı kalan satırları kaydetmez. Bir şehrin
   bütün satırları eskiyse ya da sunucu istekleri art arda reddederse o denemede kalan şehirleri sormaz.
   Her şehir bitince dosyası yazılır: adım sınırı aşılırsa tamamlanan şehirler kaydedilir.
5. EPDK akaryakıt ve LPG fiyatlarını toplar (`webtufe akaryakit`; sınır 100 dakika), eksik il-günler
   için kesin çıkarımı yazar.
6. Testleri çalıştırır. **Toplama testlere bağlı değildir**: kaçan market günü geri gelmez.
7. Testler geçtiyse endeksi ve manşetleri hesaplar (`webtufe hesapla`, `webtufe mansetler`).
8. Kaydeder: hesap başarılıysa `data/ham`, `data/cikti` ve `data/referans`; değilse yalnızca
   `data/ham` ve `data/referans` (çıktılar sonraki başarılı çalışmada yeniden üretilir). Commit
   başlığı `Veri: <karar günü>`; Mac'in gönderdiği trafik verisiyle çakışırsa çekip 4 kez dener. İşin
   340 dakikalık sınırı aşılırsa iş iptal olur ve bu adım çalışmaz; adım sınırları bu yüzden işin
   sınırına sığacak biçimde seçildi.
9. Market, akaryakıt ya da test hatası varsa işi en sonda başarısız yapar (GitHub e-postayla bildirir).

Bir gün için en çok 3 market denemesi yapılır (aralarında en az 2 saat), EPDK eksikleri için en çok
4 çalışma. Kaynak güncellenmediği için kaydedilmeyen şehir deneme sayılır; 14:00 sınırı yüzünden
atlanan market adımı sayılmaz. Elle başlatma: **Actions → Günlük fiyat toplama → Run workflow**
(09:00 sınırı yok; kaynak yine beklenir; `zorla` deneme sınırlarını atlar; `erisim_testi` modu
yalnızca erişimi dener, kayıt yapmaz). `config/ayarlar.yaml`'da `toplama.izinler.marketfiyati` true
değilse karar işi market adımını hiç çalıştırmaz (`zorla` ile de), EPDK toplaması sürer; her saat
başarısız çalışma ve e-posta üretilmez. Yetkiler en azdır: karar işi yalnızca okur, kayıt işi yalnızca
`contents: write` alır.

**Mac tetikleyicisi.** launchd görevi `local.webtufe.tetikle` her sabah 09:05'te (Mac uykudaysa
uyanınca) ve **oturum açılınca** `scripts/gunluk_tetikle.sh`'yi çalıştırır. Betik karar adımını Mac'te
çalıştırır ve gerekiyorsa iş akışını elle başlatır (`gh workflow run`); elle başlatılan çalışma
gecikmeden başlar. Mac kaynağı beklemez ve kaynağa istek atmaz; kaynağı başlattığı GitHub
çalışmasının karar işi bekler. 09:00'dan önce, 22:00'den sonra, bugün toplanmışsa ya da GitHub'da
süren bir çalışma varsa bir şey başlatmaz; günde birkaç kez çalışması zararsızdır. macOS bildirimi de
gösterir: gh oturumu yoksa ya da geçersizse (günde bir), dünün market fiyatları GitHub'da yoksa ya da
eksikse (o gün için bir), `webtufe bakim` dikkat isterse (haftada bir). Şablon depoda
(`scripts/launchd/local.webtufe.tetikle.plist.ornek`), kurulum `scripts/tetikle_kur.sh`, kayıt
`logs/tetikle.log`.

**Claude zamanlanmış görevleri** (Mac'teki Claude uygulamasında; görev metinleri depoda değil):

| Görev | Ne zaman | Ne yapar |
|---|---|---|
| `webtufe-pano-mansetleri-2` | Her gün 11:30 ve 15:30 | GitHub'daki son veriyi alır (`scripts/git_guncelle.sh`); İBB trafik ve EPİAŞ elektrik verisini toplayıp hesaplar ve `scripts/trafik_gonder.sh` ile ayrı commit'lerle gönderir; `webtufe pano` ile sayfa dosyalarını üretir, `scripts/pano_yukle.py hazirla <klasör>` ile yüklenecekleri hazırlar, platforma yükler ve `veri/guncel` belgesini yazar |
| `webtufe-haftalik-gorunum-2` | Pazartesi 12:30 (yetişmezse salı) | `webtufe haftalik` ile haftanın Web TÜFE verisini hazırlar, EVDS bağlıysa resmi göstergeleri ekler, kısa raporu yazar ve platformun `haftalik/<YYYY-Www>` belgesine kaydeder |

Görevler yalnızca Mac açıkken ve kullanıcı oturumu açıkken çalışır. Mac kapalı olduğu günler
fiyatlar GitHub'da toplanmaya devam eder; platform, trafik ve elektrik Mac açılınca güncellenir.

**Mac'teki asıl kopyada** (`~/web-tufe`; Mac görevleri onu `git pull --ff-only` ile günceller) depoda
izlenen dosyaları yazan komutlar (`webtufe hesapla`, `mansetler`, `esle`, `sepet`, `topla`,
`akaryakit`) ve eski yerel betik `scripts/gunluk.sh` çalıştırılmaz: kalan değişiklikler sonraki çekmeyi
durdurur, platform güncellenmez. Denemeler ayrı bir kopyada yapılır; GitHub uzun süre çalışmazsa
yalnızca ham veriyi gönderen elle toplama adımları izlenir:
[docs/ISLETIM.md, "Elle toplama" ve "Yerel denemeler"](docs/ISLETIM.md#elle-toplama).

## Web TÜFE Platformu

<https://claude.ai/artifact/3nZvE45PD4xhdVcAg51PgU> — claude.ai'da yayımlanan tek sayfa (artifact;
yalnızca sahibine ve paylaştığı kişilere açık). 10.12.2026'da yeni claude.ai hesabında yeniden
yayımlandı; eski adresler kapandı, yükleme kayıtları sıfırlandı.

- **Sekmeler:** Enflasyon Takibi, Kişisel Enflasyon, Makro Göstergeler, Akaryakıt ve Mobilite,
  Ekonomik Analiz (haftalık görünüm ve canlılık matrisi); sağ altta soru penceresi. Alt bilgideki
  "Yöntem ve sınırlar" bölümü baz, sepet yılı, kısmi baz, revizyon, bilinen boşluklar ve
  bağımsızlık notunu verir.
- **Kaynak dosyalar:** `pano/platform/` → `stil.css`, `govde.html`, `js/00_temel.js` … `js/09_baslat.js`.
  Yayımlanan dosya `pano/platform/index.html`; `.venv/bin/python pano/platform/birlestir.py` ile üretilir.
  `tests/test_platform.py`, index.html parçalardan üretilenle aynı değilse başarısız olur: bir parça
  değişince index.html yeniden üretilip birlikte kaydedilir.
- **Yayımlama:** index.html, Claude'un artifact araçlarıyla aynı adrese yeni sürüm olarak yayımlanır
  (Claude'a: "pano/platform/index.html dosyasını Web TÜFE Platformu'na yeni sürüm olarak yayımla").
  Adres değişirse `scripts/pano_yukle.py`'deki `ANALIZ` sabiti, iki görev metnindeki sayfa adresi ve
  artifact kimliği (slug, UUID biçiminde) ve README ile belgelerdeki adresler güncellenir; adımlar
  [docs/ISLETIM.md](docs/ISLETIM.md#platform-kayboldu).
- **Veriler:** `webtufe pano` 16 dosyayı `data/cikti/pano/` altına üretir (depoya kaydedilmez).
  Platforma 15 dosya yüklenir (`scripts/pano_yukle.py` → `HEDEFLER`): bunlardan 14'ü ve
  `data/cikti/mansetler_gercek.csv`; `gozlem.csv` ve `mobilite_gunluk.csv` yüklenmez.
  Günlük görev yenilerini sayfaya dosya (asset) olarak yükler ve adreslerini veritabanındaki
  `veri/guncel` belgesine yazar; yükleme kayıtları yalnızca Mac'te, `data/cikti/pano_durum.json`'da
  tutulur. Claude'un yükleme aracı yalnızca oturum klasöründeki dosyaları kabul ettiği için dosyalar
  önce görevin kendi çalışma klasöründeki bir hazırlık klasörüne kopyalanır; bu klasör depo dışındadır
  ve yolu görev metninde yazılıdır.
- **Veritabanı belgeleri:** `veri/guncel` (dosya adresleri; günlük görev yazar), `haftalik/<YYYY-Www>`
  (haftalık raporlar), `data/users/<kimlik>/sepet` (kişisel sepet) ve `data/users/<kimlik>/r<zaman>`
  (soru penceresi raporları; yalnızca o kişiye görünür). Bu belgelerin depoda yedeği yoktur.
- **Yetenekler:** `db` (yukarıdaki belgeler), `mcp` (EVDS araçları), `sample` (soru penceresi;
  soruyu soranın Claude hesabıyla yanıtlanır), `user` (kişisel kayıtlar için kimlik), `downloads`
  (raporu HTML olarak indirme) ve yüklenen veri dosyaları (assets).
- **EVDS bağlayıcısı gerekir.** Resmi seriler (TÜİK TÜFE ve özel göstergeler, piyasa katılımcıları
  beklentileri, politika faizi, ağırlıklı ortalama fonlama maliyeti, dolar kuru, tüketici güveni…)
  sayfayı açan kişinin kendi TCMB EVDS bağlayıcısıyla her açılışta canlı okunur (claude.ai
  bağlayıcısı "EVDS", `mcp.tcmb.gov.tr`). Bağlayıcı yoksa ya da sayfaya izin verilmediyse üstte tek
  bir şerit nedenini söyler ve resmi bölümler boş kalır; Web TÜFE, akaryakıt, hareketlilik ve
  elektrik bölümleri çalışır. Haftalık görev de EVDS'yi kendi oturumundaki bağlayıcıdan okur:
  2026-W49, W50 ve W51 raporları bağlayıcı olmadığı için resmi göstergesiz yazıldı. Sorguların bitiş
  tarihi her açılışta gelecek yılın sonu olarak hesaplanır; elle uzatma gerekmez.
- **Veri yaşı:** üstteki çipler son toplamanın ya da ölçümün gününü gösterir; 2 günden eski veri sarı
  yanar ("N gündür güncellenmedi"). Veri belgesi okunamaz ya da 10 saniyede gelmezse bölümler aynı
  hata metnini gösterir.
- **Ayrım kuralı:** Web TÜFE ile resmi seriler (TÜİK TÜFE dahil) hiçbir yerde tek seride
  birleştirilmez, zincirlenmez ya da ortalanmaz; aynı grafiğe düşerlerse ayrı panellerde, kendi
  ölçekleriyle çizilir. Soru penceresinde grafikler yalnızca araçların döndürdüğü veriden çizilir;
  araç sonucu "kısmi baz" işaretliyse yanıt bunu belirtir.
- **Yerel deneme:** önce `webtufe pano`, sonra `.venv/bin/python pano/test/platform_olustur.py [evds.json [haftalik_dizini]]`
  → `pano/test/platform_test.html` (taklit Claude ortamı). Hata durumları adres parametreleriyle
  denenir: `?evds=yok`, `?evds=manifest`, `?mcp=yok`, `?guncel=hata`, `?guncel=yok`,
  `?haftalik=hata`, `?izin=1`.

## Akaryakıt fiyatları (EPDK)

`webtufe akaryakit` (`webtufe/toplayicilar/epdk.py`), EPDK'nın herkese açık XML web servislerinden
üç veri toplar; GitHub'daki günlük iş bunu market toplamasından sonra çalıştırır. Veri depoya
kaydedilir ama **endekse girmez**.

| Dosya | İçerik | Tarihçe |
|---|---|---|
| `data/ham/epdk/akaryakit_il/tarih=…/iller.parquet` | 81 ilde (İstanbul Anadolu 341, Avrupa 342 ayrı) her dağıtım firmasının her yakıt türü için geçerli bayi satış fiyatı ve geçerlilik tarihi | Her gün alınan anlık görüntü; geçmiş bir gün sonradan sorgulanamaz |
| `data/ham/epdk/lpg_il/tarih=…/iller.parquet` | 81 ilde LPG firmalarının otogaz, tüplü ve dökme LPG fiyatları | Her gün; son 30 günün eksikleri geri doldurulur |
| `data/ham/epdk/sekiz_firma.csv` | En yüksek hacimli 8 firmanın ülke ortalaması bayi satış fiyatı | 1.1.2023'ten; eksik günler doldurulur |
| `data/ham/epdk/<tur>_il/tarih=…/durum.json` | O gün boş dönen ve alınamayan iller, deneme sayısı | Her gün |
| `data/cikti/akaryakit/il_cikarim.parquet`, `il_cikarim_ozet.csv` | Toplanamamış günlerde akaryakıt il fiyatlarının **kesin çıkarımı** | Her çalışmada ham veriden baştan |

- Fiyatlar dağıtım şirketlerinin EPDK'ya bildirdiği tavan/tavsiye bayi satış fiyatlarıdır; pompa
  fiyatına çok yakındır ama birebir aynı olmayabilir. Geçerlilik tarihi bir yıldan eski satırlar
  kaydedilmez.
- Kesinti yönetimi: servis art arda 5 hata verirse o tur durur; alınamayan iller aynı çalışmada 2, 5
  ve 10 dakika sonra yeniden denenir; 75 dakika dolunca yeni il sorulmaz. Eksik kalan illeri karar
  adımı aynı gün sonraki tetikleyicide yeniden toplatır (en çok 4 çalışma).
- **Kesin çıkarım** (karar 10.12.2026): toplanamamış bir günde firma × yakıt türü fiyatı yalnızca iki
  durumda doldurulur: eksik günün öncesindeki ve sonrasındaki görüntü aynı bildirim tarihini ve aynı
  fiyatı gösteriyorsa ya da sonraki görüntüdeki değişiklik eksik günden önce bildirilmişse. Ham
  veriye yazılmaz. Sınırı: iki görüntü arasında yapılıp iptal edilen bildirim görülemez;
  bırakma-bir-dışarıda denemesinde 67.447 satırın 514'ü (%0,76) yanlış çıktı, hepsi tek bir iptal
  edilmiş bildirimden.
- Opet de il ve ilçe fiyatı veriyor, ama kullanım koşulları kopyalamayı ve başka platformda
  yayımlamayı yasakladığı için kullanılmadı.

## Trafik hareketliliği (İBB)

Amaç, tüketimle ilişkili isteğe bağlı hareketliliği işe ve okula gidiş gibi zorunlu
hareketlilikten ayırmak. Kaynak İBB'nin İstanbul trafik indeksi web servisi.

- `webtufe mobilite topla` (`webtufe/toplayicilar/ibb_trafik.py`): saatlik seri (`saatlik.csv`,
  Eylül 2024'ten), 5 dakikalık seri (`5dk/YYYY-AA.csv`) ve 2015-2024 günlük özet arşivi.
- `webtufe mobilite hesapla` (`webtufe/mobilite.py`): saatlik indeks gün tipine ve saat penceresine
  göre ayrılır; takvim `config/takvim.yaml` (resmi tatil, arife, bayram, MEB okul tatilleri).

| Pencere | Gün | Saat | Tür |
|---|---|---|---|
| zorunlu_sabah | iş günü | 06-09 | zorunlu (işe ve okula gidiş) |
| karma_aksam | iş günü | 16-19 | karma (eve dönüş ve akşam alışverişi) |
| is_gunu_ogle | iş günü | 10-15 | zayıf isteğe bağlı |
| is_gunu_gece | iş günü | 20-23 | isteğe bağlı |
| hafta_sonu_gunduz | Cmt-Paz | 11-19 | isteğe bağlı (en temiz sinyal) |
| hafta_sonu_gece | Cmt-Paz | 20-23 | isteğe bağlı |

Her pencere için yıllık değişim (52 hafta önceki aynı gün ±1 hafta) ve kısa vadeli sapma (son 8
haftanın aynı günleri) hesaplanır. Baz günleri resmi tatil, arife ve bayram çevresi olmamalı ve okul
durumu aynı olmalıdır; bayram haftaları geçen yılın aynı bayramıyla ayrıca kıyaslanır.
**Takvim bakımı:** `takvim_son_gun` (şu an 25.06.2027) sonrasındaki günlerin okul durumu bilinmez ve
yıllık değişimler boşalır; son güne 60 gün kala `webtufe mobilite hesapla`, `webtufe elektrik
hesapla` ve `webtufe bakim` uyarır.

Toplama yeri: `api.ibb.gov.tr` GitHub sunucularından erişilemiyor (24.11.2026 erişim testi); bu
yüzden trafik Mac'teki günlük görevde toplanır. Servis son 800 günü verdiği için kaçırılan günler
sonradan dolar. Sınırlar: indeks tıkanıklıktır, araç sayısı değil; akşam zirvesinde tavana yaklaşır,
gece pencerelerinde yüzde değişimler oynaktır, hava düzeltmesi yoktur, yalnızca İstanbul.

## Elektrik tüketimi (EPİAŞ)

`webtufe elektrik topla` (`webtufe/toplayicilar/epias.py`) EPİAŞ Şeffaflık Platformu'nun "Gerçek
Zamanlı Tüketim" servisinden Türkiye geneli saatlik tüketimi (MWh) 2023 başından toplar; veri
yaklaşık 2 saat gecikmeyle yayımlanır, il kırılımı yoktur. `webtufe elektrik hesapla`
(`webtufe/elektrik.py`) trafikle aynı takvimi ve saat pencerelerini kullanır; ek olarak günün 24
saatlik toplamı (`gun_toplam`) hesaplanır.

- **Kimlik doğrulama:** her çalışmada kullanıcı adı ve şifreyle 2 saat geçerli bir bilet alınır;
  bilet diske yazılmaz. Hesap bilgisi koda ve depoya girmez: önce `EPIAS_KULLANICI` ve `EPIAS_SIFRE`
  ortam değişkenleri, yoksa macOS Anahtar Zinciri'nde `webtufe-epias` adlı kayıt okunur (kurulum:
  [docs/ISLETIM.md](docs/ISLETIM.md#mac-kurulumu)).
- **Toplama yeri:** hesap bilgisi Mac'te durduğu için GitHub'da değil, trafikle aynı Mac görevinde
  toplanır ve aynı commit'lerle gönderilir ("Trafik ve elektrik verisi: <son saat>"). Servis geçmişi
  verdiği için kaçırılan günler sonradan dolar.
- **Sınırlar:** tüketim Türkiye genelidir (trafik yalnızca İstanbul); sıcaklık ve sanayi üretimi
  tüketimi güçlü etkiler, hava düzeltmesi yoktur; gerçek zamanlı tüketim sonradan uzlaştırma
  verisiyle küçük farklar gösterebilir.

## Kaynaklar ve lisanslar

Kod MIT lisanslıdır ([LICENSE](LICENSE)); veriler **her kaynağın kendi koşullarına tabidir**: `data/`
altındaki veriler MIT lisansına girmez (kaynak gösterme yükümlülükleri: [data/README.md](data/README.md)).
Her kaynak için önce `robots.txt` ve kullanım koşulları okunur; izin gerektiren kaynak
`config/ayarlar.yaml` → `toplama.izinler` altında açılmadan çalışmaz (marketfiyati kapatılırsa
GitHub'daki günlük iş market adımını atlar, EPDK toplaması sürer).

| Kaynak | Ne alınır | Koşul ve karar | Depoda ham veri |
|---|---|---|---|
| marketfiyati.org.tr (Ticaret Bakanlığı / TÜBİTAK BİLGEM) | Zincir şubelerinin raf fiyatları | robots.txt tüm yollara izin veriyor; kullanım koşulları içeriğin BİLGEM'in yazılı izni olmadan kopyalanmasını, işlenmesini ve kullanılmasını yasaklıyor. Kullanıcı koşulları okuyup toplamayı 12.11.2026'da onayladı; ham verinin herkese açık depoda kalması 15.12.2026'da **bilinçli karar** olarak kaydedildi (K1). TÜBİTAK BİLGEM'den yazılı izin istenecek | Evet (`data/ham/marketfiyati`) |
| EPDK akaryakıt ve LPG web servisleri | Bayi satış fiyatları | Kurum servisleri makineyle okunmak üzere herkese açık yayımlıyor; robots.txt ya da kullanım kısıtı bulunmadı. Kaynak: EPDK | Evet (`data/ham/epdk`) |
| İBB Açık Veri Portalı, İstanbul Trafik İndeksi | Saatlik ve 5 dakikalık indeks, günlük arşiv | İBB Açık Veri Lisansı: ticari kullanım dahil serbest, **kaynak gösterilerek** (CC BY 4.0 uyumlu). Sayfada ve belgelerde kaynak adıyla anılır (İBB Açık Veri Portalı, İstanbul Trafik İndeksi) | Evet (`data/ham/ibb_trafik`) |
| EPİAŞ Şeffaflık Platformu | Saatlik elektrik tüketimi | Kayıtlı hesapla erişilir; verinin depoda yayımlanması 08.12.2026'da kararlaştırıldı. Kullanım koşullarının incelenme sonucu henüz yazılmadı. Kaynak: EPİAŞ | Evet (`data/ham/epias`) |
| TÜİK veri portalı (databrowser2.tuik.gov.tr) | TÜFE sepeti ve alt sınıf ağırlıkları | Kaynak gösterilir ("Kaynak: TÜİK"); kullanım koşulu notu henüz yazılmadı | Evet (`data/referans/sepet_<yıl>.csv`) |
| TCMB EVDS | Resmi seriler (yalnızca platformda ve haftalık raporda) | Sayfayı açan kişinin kendi EVDS bağlayıcısıyla okunur; TCMB yalnızca veri sağlayıcıdır | Hayır |

Reddedilen kaynaklar: Opet fiyat servisi (koşulları kopyalamayı ve yeniden yayımlamayı yasaklıyor),
TomTom trafik (koşulları türetilmiş veritabanını yasaklıyor), geçmiş İstanbulkart turnike verisi.

Toplama kuralları:

- İstemci kimliği (User-Agent) her zaman açıkça `webtufe/0.1 (…)` olarak gönderilir. Sunucu
  engellerse kimlik değiştirilmez, toplama durur.
- İstekler arası bekleme kaynak başınadır: marketfiyati, EPDK ve İBB 2 sn; EPİAŞ 1,5 sn.
- Art arda hata sınırı: marketfiyati 3 sorgu (toplama tümüyle durur; eski satırlı sorgular yeniden
  sorulurken olursa şehrin o ana dek toplanan satırları kaydedilir, kalan şehirler sorulmaz), EPDK 5
  hata (o tur durur).
- marketfiyati günde bir kez toplanır ve kaynağın o günkü güncellemesi beklenir (bekleme sırasında 15
  dakikada bir tek istek). Toplama sürerken kaynak yenilenirse önceki günün satırını içeren sorgular
  hemen bir kez yeniden sorulur; kaynağın güncelleme günü kayıt gününden farklı kalan satırlar
  kaydedilmez.

## Kurulum ve komutlar

```bash
git clone https://github.com/javahasan/web-tufe.git ~/web-tufe && cd ~/web-tufe
python3.14 -m venv .venv && .venv/bin/pip install -c constraints.txt -e ".[dev]"
.venv/bin/webtufe bakim
```

Mac'te tetikleyici, gh oturumu ve EPİAŞ hesabı için: [docs/ISLETIM.md](docs/ISLETIM.md#mac-kurulumu).

| Komut | Ne yapar | Ağ |
|---|---|---|
| `webtufe sepet [--yil Y]` | TÜİK sepetini indirir (`data/referans/sepet_<yıl>.csv`; varsayılan bu yıl), ardından önceki yılla karşılaştırmayı yazar | Evet |
| `webtufe sepet-karsilastir [--yil Y] [--onceki X]` | İki yılın sepet farkı: eklenen/çıkarılan maddeler, yeni sepette olmayan eşleme kodları (DİKKAT), ana grup ağırlıkları, hiyerarşi farkları | Hayır |
| `webtufe topla [--tarih G] [--konum …]` | Market fiyatlarını toplar (`data/ham/marketfiyati/tarih=…/`). Toplama sürerken kaynak yenilenirse eski çıkan sorguları bir kez yeniden sorar; kaynağın güncelleme günü `G`'den farklı kalan satırları kaydetmez, bu yüzden geçmiş bir gün sonradan toplanamaz | Evet |
| `webtufe esle [--ayrinti]` | Eşleme raporu: `data/cikti/eslesme_marketfiyati.csv` | Hayır |
| `webtufe hesapla` | Endeksleri hesaplar (`data/cikti/gunluk.parquet`, `aylik.csv` …) ve raporu yazar | Hayır |
| `webtufe rapor` | Son durum: sepet yılı, seriler, aylık değişim ("kısmi baz" notuyla), en çok artan/düşen maddeler | Hayır |
| `webtufe mansetler` | Gerçek fiyatlardan günün manşetleri (`data/cikti/mansetler_gercek.csv`) | Hayır |
| `webtufe pano` | Platform dosyaları (`data/cikti/pano/`, 16 dosya; depoya girmez) | Hayır |
| `webtufe haftalik --cikti x.json` | Haftalık görünümün Web TÜFE verisi | Hayır |
| `webtufe akaryakit [--tarih G] [--il …]` | EPDK akaryakıt ve LPG fiyatları (`data/ham/epdk/`); bütün illerle çalışınca kesin çıkarımı da yazar (`data/cikti/akaryakit/`). İl akaryakıt fiyatı yalnızca bugün için alınır | Evet |
| `webtufe mobilite topla\|hesapla` | İBB trafik indeksi ve hareketlilik göstergeleri | yalnızca topla |
| `webtufe elektrik topla\|hesapla` | EPİAŞ saatlik tüketim ve göstergeleri | yalnızca topla |
| `webtufe bakim [--bugun G]` | Tarihe bağlı bakım işleri; çıkış kodu 0 sorun yok, 3 dikkat, başka kod hata | Hayır |

Kaynağın bugün güncellenip güncellenmediği: `.venv/bin/python scripts/gunluk_karar.py --yokla` (yalnızca
standart kütüphane; Mac'te venv'in Python'u kullanılır, çünkü sistem python3'ünde sertifika
deposu olmayabilir; kaynağa tek istek, GitHub jetonu gerekmez; çıkış 0 bugün güncellendi, 1
güncellenmedi, 2 hata ya da bilinmiyor).

`webtufe bakim` şunlara bakar: `takvim_son_gun`e 60 gün ya da daha az kaldı mı (ya da geçti mi),
takvim aralığında sabit tarihli resmi tatiller eksik mi, bu yılın TÜİK sepeti var mı (yoksa 9
Şubat dahil yalnızca bilgi, 10 Şubat'tan itibaren dikkat), en son sepette olmayan eşleme kuralı kodu
var mı. İlk satır başlıktır ("Web TÜFE bakım: sorun yok" ya da "Web TÜFE bakım: N iş dikkat
istiyor"); sonraki satırlar "DİKKAT: …" ya da "tamam: …". Mac tetikleyicisi başlığı bildirim olarak
gösterir.

`webtufe bakim`, `rapor`, `sepet-karsilastir` ve `pano` asıl kopyada güvenle çalışır. Depoda izlenen
dosyaları yazanlar (`hesapla`, `mansetler`, `esle`, `sepet`, `topla`, `akaryakit`) ayrı bir kopyada
denenir: [docs/ISLETIM.md, "Yerel denemeler"](docs/ISLETIM.md#yerel-denemeler).

## Geliştirme

- Geliştirme ve denemeler asıl kopyada değil, ayrı bir kopyada (git worktree) yapılır; orada komutlar
  asıl kopyanın ortamıyla, kopyanın kökünden `~/web-tufe/.venv/bin/python -m webtufe.cli …` olarak
  çalıştırılır ([docs/ISLETIM.md](docs/ISLETIM.md#yerel-denemeler)).
- Testler: `.venv/bin/python -m pytest -q`. GitHub'da her toplamadan sonra da çalışır; kırılırsa
  endeks hesaplanmaz ama ham veri kaydedilir. Testler ham veriyi ve depodaki takvimi okumaz; eşleme
  kurallarında yalnızca her kodun depodaki sepetlerden birinde bulunduğu (yazım hatası) denetlenir.
  Takvim, sepet ve kural kodu durumunu `webtufe bakim` bildirir.
  `tests/test_gunluk_tetikle.py` yalnızca macOS'ta çalışır.
- Bağımlılıklar: `pyproject.toml` yalnızca alt sınırları, `constraints.txt` GitHub'ın kurduğu tam
  sürümleri tutar (Python 3.14). Derleme arka ucu (setuptools) `pyproject.toml`'un `[build-system]`
  bölümünde sabittir; pinleri güncellerken onu da güncelleyin. Güncellemek için (adımlar `constraints.txt`'nin başında da yazılı):
  ```bash
  .venv/bin/pip install -U -e ".[dev]" && .venv/bin/python -m pytest -q
  { sed -n '/^#/p' constraints.txt; .venv/bin/pip freeze --exclude-editable; } > c.tmp && mv c.tmp constraints.txt
  ```
  GitHub'daki Python sürümü (`gunluk.yml`) yereldeki `.venv` ile aynı tutulur.
- Platform: bir parça değişince `.venv/bin/python pano/platform/birlestir.py`, testler, sonra yayımlama.
- Sentetik veri (deneme ve test için): `.venv/bin/python scripts/sentetik_veri.py`. TÜİK 2026
  sepetindeki her madde için 3 ürün × 2 zincir × 2 konum, 31.12.2024–11.11.2026 arası günlük fiyat
  üretir (yapışkan fiyatlar, indirimler, mevsimsellik, dönemsel zamlar, hatalı fiyatlar, eksik
  günler). Çıktılar `data/sentetik/` altına yazılır ve depoya kaydedilmez.

## Dizinler

```
.github/workflows/gunluk.yml     GitHub'daki günlük iş (saatlik tetikleyici + karar + toplama)
config/
  ayarlar.yaml                   endeks ve toplama ayarları, şehirler, kaynak izinleri, EPDK
  eslestirme_marketfiyati.yaml   ürün adı/kategorisi -> TÜİK maddesi kuralları
  ozel_gostergeler.yaml          B, C, D, E vb. tanımları (yaklaşık)
  takvim.yaml                    resmi tatiller, arifeler, MEB okul tatilleri (takvim_son_gun)
data/
  README.md                      verilerin lisansı ve kaynak gösterme (MIT veriyi kapsamaz)
  referans/sepet_<yıl>.csv       TÜİK sepeti ve ağırlıklar
  ham/marketfiyati/tarih=…/      market fiyatları, şehir başına bir dosya + durum.json (değiştirilmez)
  ham/epdk/                      akaryakıt ve LPG fiyatları
  ham/ibb_trafik/                İstanbul trafik indeksi
  ham/epias/                     saatlik elektrik tüketimi
  cikti/                         endeksler, eşleme raporu, manşetler (bkz. docs/VERI_SOZLUGU.md)
  cikti/akaryakit/               akaryakıt il fiyatlarının kesin çıkarımı
  cikti/mobilite/, cikti/elektrik/   hareketlilik ve elektrik göstergeleri
  cikti/pano/                    platform dosyaları (depoya kaydedilmez)
docs/                            işletim el kitabı, kararlar, bakım takvimi, veri sözlüğü
pano/platform/                   Web TÜFE Platformu: stil.css, govde.html, js/, birlestir.py -> index.html
pano/test/platform_olustur.py    platformun yerel test sayfası
scripts/
  gunluk_karar.py                "bugün toplansın mı?" kararı (GitHub ve Mac tetikleyicisi); --yokla
  gunluk_tetikle.sh              Mac tetikleyicisi: iş akışını başlatır, bildirim gösterir
  tetikle_kur.sh, launchd/       Mac tetikleyicisinin kurulumu ve plist şablonu
  git_guncelle.sh                GitHub'daki son veriyi kilitle çeker (Mac görevleri)
  trafik_gonder.sh               trafik ve elektrik verisini commit'leyip gönderir (Mac görevi)
  pano_yukle.py                  yüklenecek dosyalar, yükleme kayıtları, veri/guncel belgesi
  gunluk.sh                      eski yerel betik (kullanılmaz; elle toplama: docs/ISLETIM.md)
  sentetik_veri.py               sentetik deneme verisi
webtufe/
  cli.py, ayarlar.py             komutlar ve ayarlar
  tuik.py                        TÜİK veri portalı; sepet karşılaştırması ve denetimi
  toplayicilar/                  marketfiyati, epdk, ibb_trafik, epias
  eslestirme.py, metin.py        eşleme ve Türkçe metin normalleştirme
  endeks.py                      madde endeksi, Laspeyres zincirleme, aylık endeks ve kısmi ay
  gostergeler.py                 seriler ve özel göstergeler
  mansetler.py                   gerçek fiyatlardan günün manşetleri
  akaryakit.py                   akaryakıt kesin çıkarımı
  mobilite.py, elektrik.py       trafik ve elektrikten göstergeler, takvim denetimi
  pano.py, haftalik.py           platform dosyaları ve haftalık görünüm verisi
tests/
constraints.txt                  GitHub'ın kurduğu sabit sürümler
```

## Lisans

Kod MIT lisanslıdır ([LICENSE](LICENSE)); veriler (`data/`) her kaynağın kendi koşullarına tabidir
(bkz. "Kaynaklar ve lisanslar" ve [data/README.md](data/README.md)); MIT lisansı verileri kapsamaz.
