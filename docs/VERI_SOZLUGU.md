# Veri sözlüğü

Depodaki veri dosyalarının sütunları. Bilgiler 15.12.2026'daki koddan ve dosyalardan alındı.

**Kararlı arayüz** olarak işaretli üç dosya (`gunluk.parquet`, `gunluk_ozet.csv`, `aylik.csv`) dışarıdan
kullanılmak içindir. Bunlarda bir sütun silinmez, yeniden adlandırılmaz ve anlamı değiştirilmez;
böyle bir değişiklik ancak [CHANGELOG](../CHANGELOG.md)'a yazılarak ve sürüm numarası artırılarak
yapılır. Yeni sütun eklenebilir ve sütun sırası değişebilir: sütunları **adıyla** okuyun. Diğer bütün
çıktılar **iç**tir; sayfa ve raporlar için üretilir, haber verilmeden değişebilir.

Genel kurallar:

- Endeks değerleri günlük olarak her gün ham veriden **baştan** hesaplanır; geçmiş günler küçükçe
  değişebilir (README, "Revizyonlar").
- Kod sütunlarını (`seri_kodu`, `madde_kodu`, `alt_sinif_kodu`) **metin** olarak okuyun: baştaki
  sıfırlar anlamlıdır (`01`, `0111`). Örnek: `pd.read_csv(yol, dtype={"seri_kodu": str})`.
- Tarihler İstanbul saatiyle günlerdir (`YYYY-AA-GG`). Endeks çıktılarında yalnızca toplama
  yapılan günler vardır; toplanmayan gün satırı yoktur (boşluklar: README, "Veri boşlukları").
- Yüzde değişimler yüzde puanı değil yüzdedir (`1.25` = %1,25).
- Depodaki `data/cikti` dosyaları sürüm 1.0.0'ın yeni sütunlarını (`sepet_yili`, `kismi`,
  `aylik_kismi`, `yillik_kismi`) ve 15.12.2026 veri düzeltmelerini (01.12 ve 09.12 günleri var, 02.12
  ve 10.12 yok; 18.11 İstanbul'un eski satırları çıkarıldı) GitHub'daki bir sonraki `webtufe
  hesapla`'dan sonra yansıtır; ondan önce yazılmış kopyalarda bu sütunlar yoktur ve eski değerler
  görünür.
- Veri lisansı: MIT lisansı verileri kapsamaz; her kaynağın koşulları ve kaynak gösterme yükümlülüğü
  [data/README.md](../data/README.md)'de.

## Endeks çıktıları (`data/cikti/`)

### `gunluk.parquet` — kararlı arayüz

Her toplama günü × her seri için bir satır (15.12.2026'da 766 seri). `webtufe hesapla` yazar.

| Sütun | Tür | Anlam |
|---|---|---|
| `tarih` | tarih | Toplama günü |
| `seri_kodu` | metin | Seri kodu (aşağıda) |
| `endeks` | ondalık | 12.11.2026 = 100. Seri o gün hesaplanamadıysa boş |
| `kapsam` | ondalık (0-1) | Serinin o yılki sepet ağırlığının o gün endekse giren payı. Genel endekste ~0,277 |
| `seri_adi` | metin | TÜİK adı ya da özel gösterge adı |
| `duzey` | metin | `genel`, `ana_grup`, `grup`, `sinif`, `alt_sinif`, `madde`, `ozel` |
| `gunluk_degisim` | ondalık (%) | Bir önceki **toplama gününe** göre değişim (arada eksik gün varsa birden çok günü kapsar) |
| `sepet_yili` | tam sayı | O günün ağırlıklarının alındığı TÜİK sepetinin yılı. Günün yılından küçükse o yılın sepeti henüz yoktur ve önceki yılınki kullanılmıştır (sürüm 1.0.0'da eklendi) |

Seri kodları:

| Düzey | Biçim | Örnek |
|---|---|---|
| `genel` | `TUFE` | Web TÜFE genel endeksi |
| `ana_grup` | 2 hane | `01` Gıda ve alkolsüz içecekler … `13` |
| `grup` | 3 hane | `011` |
| `sinif` | 4 hane | `0111` |
| `alt_sinif` | 5 hane | `01111` |
| `madde` | 7 hane | `0111121` |
| `ozel` | ad | `MALLAR`, `HIZMET`, `ENERJI`, `GIDA`, `TAZE_MS`, `ISLENMEMIS_GIDA`, `ISLENMIS_GIDA`, `TEMEL_MALLAR`, `TUFE_B`, `TUFE_C`, `TUFE_D`, `TUFE_E`, `MEVSIMLIK_HARIC` (tanımlar `config/ozel_gostergeler.yaml`; yaklaşık) |

### `gunluk_ozet.csv` — kararlı arayüz

`gunluk.parquet` ile aynı sütunlar; yalnızca `genel`, `ana_grup` ve `ozel` düzeyleri. CSV olduğu için
tablolama programlarıyla açmak içindir.

### `aylik.csv` — kararlı arayüz

Her seri × her ay için bir satır. Aylık değer, ayın 1-24 günlerinde gözlenen günlerin geometrik
ortalamasıdır (`config/ayarlar.yaml` → `endeks.aylik_son_gun`, `endeks.aylik_ortalama`).

| Sütun | Tür | Anlam |
|---|---|---|
| `seri_kodu` | metin | Seri kodu |
| `ay` | metin | `YYYY-AA` |
| `gun` | tam sayı | Pencerede (1-24) gözlenen gün sayısı |
| `son_gun` | tarih | Penceredeki son gözlem günü |
| `endeks` | ondalık | Aylık endeks |
| `aylik_degisim` | ondalık (%) | Önceki aya göre; önceki ay yoksa boş |
| `yillik_degisim` | ondalık (%) | 12 ay önceye göre; o ay yoksa boş (ilk değer Kasım 2027) |
| `kismi` | mantıksal | Pencerenin %60'ından azı (24 günün 15'inden azı) gözlendi (`endeks.ay_asgari_gun_orani`). Süren ay da 15 gün dolana kadar `True`. Kasım 2026 kalıcı olarak `True` (9 gün) |
| `aylik_kismi` | mantıksal | `aylik_degisim` var ve önceki ay kısmi: değişim **kısmi baza** dayanıyor. Aralık 2026 için `True` |
| `yillik_kismi` | mantıksal | `yillik_degisim` var ve 12 ay önceki ay kısmi (Kasım 2027 için `True` olacak) |
| `kesin` | mantıksal | Ayın 24'ü ya da sonrası toplanmış; aylık değer artık yeni günle değişmez (revizyonlar hariç) |
| `seri_adi` | metin | Seri adı |
| `duzey` | metin | Düzey |

`kismi`, `aylik_kismi` ve `yillik_kismi` sürüm 1.0.0'da eklendi.

### İç çıktılar

| Dosya | Sütunlar | Not |
|---|---|---|
| `madde_gunluk_gozlem.csv` | `tarih`, `madde_kodu`, `n_birim` (o gün gözlenen konum × zincir × ürün birimi), `n_eslesen` (önceki fiyatıyla eşleşip aykırı olmayan), `n_aykiri` (\|ln oran\| > ln 2,5 diye atılan), `ort_log_oran` (eşleşenlerin ortalama log fiyat oranı; Jevons) | `webtufe hesapla`. Maddenin günlük tanısı |
| `eslesme_marketfiyati.csv` | `urun_id`, `baslik`, `ana_kategori`, `marka`, `miktar`, `gun_sayisi`, `madde_kodu`, `kural_no`, `madde_adi` | Yalnızca elle `webtufe esle` ile yenilenir; günlük iş üretmez. Endeks eşlemeyi her hesapta kendisi yapar |
| `eslesmeyen_kategoriler_marketfiyati.csv` | `ana_kategori`, `urun_sayisi` | `webtufe esle`. Kural yazılmamış kategoriler |
| `mansetler_gercek.csv` | `anahtar`, `tarih`, `urun`, `deger`, `deger2`, `deger3`, `birim`, `zincir`, `zincir2`, `konum`, `onceki_tarih` | `webtufe mansetler`. `anahtar`: `gozlem` (`deger` fiyat, `deger2` zincir, `deger3` şehir sayısı), `en_pahali`, `zincir_farki`, `birim_fiyat`, `en_cok_zamlanan`, `en_cok_ucuzlayan`. Diğer alanların anlamı anahtara göre değişir |
| `akaryakit/il_cikarim.parquet` | `tarih`, `il_kodu`, `il_adi`, `gecerlilik_tarihi`, `yakit_tipi`, `il`, `firma`, `fiyat`, `onceki_gun`, `sonraki_gun`, `il_tam`, `kaynak` | `webtufe akaryakit` her çalışmanın sonunda yazar. EPDK il görüntüsü eksik günler için **kesin çıkarım**: `onceki_gun`/`sonraki_gun` çıkarımın dayandığı görüntüler, `il_tam` o ilin o günkü bütün satırları dolduruldu mu, `kaynak` = `cikarim`. Ham veriye yazılmaz |
| `akaryakit/il_cikarim_ozet.csv` | `tarih`, `eksik_il`, `tam_il`, `kismi_il`, `doldurulan_satir`, `doldurulamayan_satir` | Gün başına çıkarım özeti |
| `mobilite/pencereler.csv` | `tarih`, `pencere`, `tur`, `deger`, `yillik_baz`, `yillik_baz_gun`, `kisa_baz`, `kisa_baz_gun`, `yillik_degisim`, `kisa_sapma`, `gun_tipi`, `resmi_tatil`, `yarim_gun`, `bayram_cevresi`, `okul_tatili`, `temiz` | `webtufe mobilite hesapla` (Mac). İBB trafik indeksinin gün × saat penceresi değerleri; `yillik_baz` 52 hafta önceki aynı gün ±1 hafta, `kisa_baz` son 8 haftanın aynı günü (yalnızca `temiz` ve okul durumu aynı günler); `tur`: `zorunlu`, `karma`, `istege_bagli`, `istege_bagli_zayif`, `tatil` |
| `mobilite/haftalik.csv` | `hafta`, `hafta_basi`, `{istege_bagli, istege_bagli_zayif, karma, zorunlu}_yillik_degisim` ve `_kisa_sapma`, altı pencerenin `_yillik_degisim`'i, `temiz_gun`, `bayram_yillik_degisim`, `bayram_gun`, `bayram_baslangic`, `bayram_onceki_baslangic` | Temiz günlerin haftalık ortalaması; bayram haftaları önceki yılın bayramıyla karşılaştırılır |
| `elektrik/pencereler.csv` | Mobilite ile aynı sütunlar | `webtufe elektrik hesapla` (Mac). EPİAŞ saatlik tüketimi; ek olarak `gun_toplam` penceresi (`tur` = `toplam` ya da tatilde `tatil`) |
| `elektrik/haftalik.csv` | `hafta`, `hafta_basi`, `gun_toplam_yillik_degisim`, `gun_toplam_kisa_sapma`, altı pencerenin `_yillik_degisim`'i, `temiz_gun`, `bayram_*` | |
| `pano/*.csv` | Sayfaya özgü | `webtufe pano` her gün 16 dosya üretir; depoya girmez (`.gitignore`). Platforma 15 dosya yüklenir (`scripts/pano_yukle.py` → `HEDEFLER`): `pano/` altındaki 14'ü ve `mansetler_gercek.csv`. `pano/gozlem.csv` ve `pano/mobilite_gunluk.csv` yüklenmez |
| `pano_durum.json` | Hedef → yüklenen dosya kimliği ve veri sürümü | Mac'e özgü yükleme kaydı; depoya girmez |

<a id="ham-veri"></a>

## Ham veri (`data/ham/`)

Ham veri değiştirilmez; bütün çıktılar bundan yeniden üretilir. İstisnalar, 15.12.2026'da kullanıcı
kararıyla yapılan üç düzeltmedir ([KARARLAR.md](KARARLAR.md)): 02.12 ve 10.12 kayıtlarının 01.12 ve
09.12'ye taşınması (K8), 18.11 İstanbul kaydından kaynağın 17.11 fiyatını taşıyan satırların
çıkarılması (K11) ve 15.12 İstanbul'un ilk kaydının silinip aynı gün yeniden toplanması (K12).
Sütunlar toplayıcıların yazdığı şekliyle korunmalıdır (eşleme ve endeks bunlara dayanır).

### `marketfiyati/tarih=<gün>/konum=<şehir>.parquet`

Bir satır = bir ürünün bir şubedeki fiyatı. Şehirler: `istanbul_anadolu`, `ankara`, `izmir`.

**Tazelik kuralı (16.12.2026'dan itibaren, sürüm 1.0.0).** Kaynak fiyatları günde bir kez günceller;
yeni fiyatlar indeks saatinden 40-60 dakika sonra ve toplama sürerken de sunulmaya başlayabiliyor.
GitHub'daki karar işi toplamadan önce bu güncellemeyi bekler (en geç 14:00). Toplayıcı bir şehirde hem
önceki günün hem `tarih`'in satırlarını görürse önceki günün satırını içeren sorguları hemen bir kez
yeniden sorar (sorgunun satırları yenileriyle değişir; aynı ürün-şube iki sorguda geldiyse `tarih`'in
satırı tutulur). Ardından `indeks_zamani` günü `tarih`'ten farklı kalan satırları kaydetmez. Bir
şehrin bütün satırları başka güne aitse şehir hiç kaydedilmez, o denemede sırası gelmemiş şehirler de
sorulmaz ve hepsi `durum.json`'da `basarisiz` sayılır. `indeks_zamani`'sı boş ya da okunamayan satırlar
tutulur; bir şehrin **hiçbir** satırında okunamıyorsa (API'nin biçimi değişmiş olabilir) şehir
süzülmeden kaydedilir ve komut hata verir. Sonuç: her dosyada `indeks_zamani` günü = `tarih`
(okunamayanlar hariç). Önceki kayıtlar 15.12.2026'da aynı kurala getirildi: 18.11 İstanbul'daki 2.223
eski satır (15.250 satırın %14,6'sı) çıkarıldı, kayıtta 13.027 satır kaldı; 01.12 ve 09.12 kayıtları
başlangıçta `tarih=2026-12-02` ve `tarih=2026-12-10` klasörlerine yazılmıştı, kaynağın gerçek günlerine
taşındı (yalnızca `tarih` değişti); 15.12 İstanbul'un ilk kaydı (21.384 satırın 6.109'u, %28,6 eski)
silinip aynı gün yeniden toplandı.

| Sütun | Anlam |
|---|---|
| `tarih` | Kayıt günü: GitHub'daki karar adımının verdiği ve `webtufe topla --tarih` ile geçirilen gün (karar anındaki İstanbul günü; elle `--tarih` verilmezse komutun başladığı gün). Toplama gece yarısını geçse de değişmez. Tazelik kuralıyla kaynağın güncelleme günüdür |
| `konum` | Şehir |
| `urun_id` | Kaynağın ürün kimliği (zincirler arasında ortak) |
| `baslik`, `marka`, `miktar` | Ürün adı, marka, ambalaj miktarı (`1 KG`, `2.5 KG`) |
| `ana_kategori`, `menu_kategori`, `kategoriler` | Kaynağın kategorileri (`kategoriler` `\|` ile ayrılmış). Eşleme kuralları bunlara ve başlığa bakar |
| `zincir` | `a101`, `bim`, `carrefour`, `hakmar`, `migros`, `sok`, `tarim_kredi` (14.12.2026) |
| `sube_id`, `sube_adi` | Şube |
| `fiyat` | Rafta geçerli fiyat (indirim varsa **indirimli**). Endekse giren fiyat |
| `indirimsiz_fiyat` | İndirim varsa liste fiyatı, yoksa boş. Endekste kullanılmaz; manşetlerde kullanılır |
| `indirim` | İndirim var mı |
| `birim_fiyat`, `birim_fiyat_metin` | Kaynağın birim fiyatı (₺/kg, ₺/l…) |
| `promosyon` | Kampanya metni (varsa) |
| `indeks_zamani` | Kaynağın bu fiyatı güncellediği an (`GG.AA.YYYY SS:DD`, İstanbul saati). Kaynak günde bir kez, bütün ürünler için ~10 dakikada günceller. Günü `tarih`'e eşittir (yukarıdaki tazelik kuralı) |
| `sorgu` | Ürünü getiren arama terimi |
| `toplama_zamani` | Şehrin toplamasının **bittiği** an (şehir başına tek değer; ISO 8601, saat dilimiyle). `tarih`'ten sonraki güne düşebilir: 01.12 kaydı 02.12 sabahı, 09.12 kaydı 10.12 gecesi toplandı |

`marketfiyati/tarih=<gün>/durum.json`: `tarih`, `deneme` (o gün kaç kez denendi; denemenin başında
artar), `basarisiz` (eksik kalan şehirler: toplanamayanlar, kaynak yenilenmediği için kaydedilmeyenler
ve aynı denemede bu yüzden ya da sunucu istekleri art arda reddettiği için sorulmayanlar; `indexTime`'ı
okunamadan kaydedilen şehir sayılmaz), `guncelleme` (son yazım anı). Denemenin başında o an eksik
şehirlerle yazılır, sonunda sonuçla güncellenir; çalışma yarıda kesilirse (ör. adımın zaman sınırı)
baştaki liste kalır. Karar betiği deneme sınırları için okur; eksik şehirleri ise dosyalardan bulur.
11.12.2026'dan beri yazılır; önceki günlerde yoktur.

### `epdk/`

| Dosya | Sütunlar | Not |
|---|---|---|
| `akaryakit_il/tarih=<gün>/iller.parquet` | `tarih`, `il_kodu`, `il_adi`, `gecerlilik_tarihi`, `yakit_tipi`, `il`, `firma`, `fiyat`, `toplama_zamani` | O anki il × firma × yakıt fiyatları; `gecerlilik_tarihi` fiyatın bildirildiği gün. Geçmişi alınamaz |
| `lpg_il/tarih=<gün>/iller.parquet` | `tarih`, `il_kodu`, `il_adi`, `urun`, `firma`, `fiyat`, `toplama_zamani` | Tarihle sorgulanır; son 30 gün her çalışmada doldurulur |
| `*/tarih=<gün>/durum.json` | `tarih`, `deneme`, `basarisiz`, `guncelleme` | Eksik iller ve deneme sayısı |
| `sekiz_firma.csv` | `tarih`, `yakit_tipi`, `birim`, `fiyat` | 8 firma ülke ortalaması, 2023'ten; her çalışmada baştan yazılır |

### `ibb_trafik/` ve `epias/`

| Dosya | Sütunlar | Not |
|---|---|---|
| `ibb_trafik/saatlik.csv` | `zaman`, `indeks` | İstanbul trafik indeksi, saatlik, Eylül 2024'ten |
| `ibb_trafik/5dk/<YYYY-AA>.csv` | `zaman`, `indeks` | 5 dakikalık indeks, aylık dosyalar |
| `ibb_trafik/gunluk_arsiv.csv` | `tarih`, `en_dusuk`, `en_yuksek`, `ortalama` | Günlük arşiv, 2015-2024 |
| `epias/tuketim_saatlik.csv` | `zaman`, `tuketim_mwh` | Türkiye gerçek zamanlı tüketim (EPİAŞ Şeffaflık Platformu), saatlik, 2023'ten; son 3 gün her toplamada yeniden istenir (kaynak düzeltebilir) |

## Referans (`data/referans/`)

`sepet_<yıl>.csv`: TÜİK'in o yılki madde sepeti ve ağırlıkları (`webtufe sepet --yil <yıl>`, veri akışı
`DF_TUFE_SDMX_TT04`). 2026 sepetinde 428 madde, 174 alt sınıf; ağırlıklar toplamı 100.
