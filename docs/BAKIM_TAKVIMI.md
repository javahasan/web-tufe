# Bakım takvimi

Projenin kendiliğinden çalışması bazı tarihlerde elle iş ister. Bu liste o işleri tek yerde toplar.
Ayrıntılı adımlar [işletim el kitabında](ISLETIM.md).

**Denetim komutu:** `.venv/bin/webtufe bakim [--bugun YYYY-AA-GG]` ağ gerektirmez ve dosya yazmaz.
Okul takviminin bitişini, takvimdeki sabit tarihli resmi tatilleri, bu yılın TÜİK sepetini ve eşleme
kurallarının en son sepette bulunup bulunmadığını denetler. Çıkış kodu 0 sorun yok, 3 dikkat (ilk
satır başlık, sonraki satırlar "DİKKAT: …" ya da "tamam: …"), başka kod hata. Yılın sepeti yoksa 9
Şubat dahil yalnızca bilgi satırı yazar, 10 Şubat'tan itibaren (10 Şubat dahil) dikkat ister. Mac
tetikleyicisi bunu her çalışmasında çalıştırır ve dikkat isteyen durumu haftada bir bildirim olarak
gösterir. Testler depodaki takvimi denetlemez; takvim eksikleri yalnızca burada görünür. Belirli bir
günü denemek için: `webtufe bakim --bugun 2027-05-20`.

## Tarihe bağlı işler

| Tarih | İş | Nasıl denetlenir |
|---|---|---|
| 16.12.2026 (bir kez) | Sürüm 1.0.0'ın ilk gerçek çalışması: kaynağı bekleme ve hemen yeniden sorma. Karar adımının özetinde "Kaynak: kaynak bugün güncellendi (son indeks saati SS:DD; N yoklama, M dk beklendi)" satırı görünmeli. Kaynak toplama sürerken yenilendiyse "Fiyatları topla"da "kaynak toplama sürerken yenilendi: … bu sorgular yeniden soruluyor" ve "yeniden sorma: a/K sorgu yeniden soruldu; önceki günün satırları N -> n" satırları beklenir. "kaynağın güncellemesi denetlenemedi" uyarısı (dört yoklamanın dördü de başarısız) çıkarsa karar işinin yoklaması kaynakta çalışmıyor olabilir (toplama yine yapılır, ama beklemeden): `.venv/bin/python scripts/gunluk_karar.py --yokla` ile deneyin. Kırmızı "kaynağın yanıtında güncelleme zamanı okunamadı" API değişikliğidir. "Fiyatları topla" adımının süresi 150 dakikalık sınırın altında kalmalı. | Actions → o günün çalışması → özet sayfası ve "Fiyatları topla" adımı; ham veride [ISLETIM.md, madde 15](ISLETIM.md#kaynak-guncellenmeden)'teki denetim sorgusu boş dönmeli |
| 01.01.2027 → TÜİK yayımlayana kadar (Şubat başı) | 2027 günleri 2026 sepetiyle hesaplanır. Bir şey yapılmaz: iş akışı her toplama çalışmasında 2027 sepetini indirmeyi dener. | GitHub'da her çalışmada `::warning::`; `webtufe rapor` başlığında "(UYARI: 2027 sepeti yok)"; `webtufe bakim` 0 ve bilgi satırı ("2027 TÜİK sepeti henüz yok; iş akışı her gün dener …"), Mac bildirmez |
| Ocak 2027 (en geç 2027 sepeti gelince) | **Açık yöntem iyileştirmesi, uygulanmadı:** yıla göre madde kodu (kural başına yıl→kod eşlemesi). Şu an bir eşleme kuralının madde kodu bütün geçmişe uygulanır; TÜİK bir kural maddesinin kodunu değiştirirse ya madde yeni yıldan düşer ya da kod taşınınca önceki yıl revize olur. 2027 sepeti bir kural kodunu değiştirmişse bu iyileştirmenin yapılıp yapılmayacağına karar verilir. | `webtufe sepet-karsilastir --yil 2027` DİKKAT satırı; [ISLETIM.md, madde 11](ISLETIM.md#ocak-sepet-gecisi) |
| 25.01.2027'den önce | 2027 yarıyıl tatili (25.01–05.02.2027) `config/takvim.yaml`'da tek kaynakla doğrulandı; MEB genelgesiyle kontrol edilmeli. | Elle |
| 24.01.2027 | Ocak 2027 aylık değişimi kesinleşir. Aralık 2026 penceresi en az 15 günle dolarsa bu, kısmi baza dayanmayan **ilk aylık değişimdir**. 2027 sepeti 24.01'den sonra gelirse Ocak değerleri sepet geldikten sonraki ilk hesapta yeniden hesaplanır. | `webtufe rapor`; `data/cikti/aylik.csv` (`kesin`, `aylik_kismi`) |
| TÜİK 2027 ağırlıklarını yayımladıktan sonra (Şubat 2027 başı, Ocak TÜFE'siyle) | Sepeti yayımlandıktan sonraki ilk toplama çalışması indirir (çoğunlukla ertesi sabah; aynı gün için Actions → Run workflow, `zorla`). Sepet geçişi: karşılaştırma raporunu oku; yeni sepette olmayan eşleme kodu varsa kodu bırakmak ile taşımak (önceki yılı revize eder) arasında karar ver; Ocak günlerinin yeniden hesaplandığını ve sepet yılının 2027 olduğunu doğrula. | `webtufe sepet-karsilastir --yil 2027`; `webtufe rapor`; `webtufe bakim` 0 olmalı (eski kod bırakıldıysa kural kodu DİKKAT'i sürer). Adımlar: [ISLETIM.md, madde 11](ISLETIM.md#ocak-sepet-gecisi) |
| Şubat 2027 başı (TÜİK Ocak TÜFE'sini açıkladığında) | Web TÜFE'nin Ocak 2027 aylık değişimini TÜİK'in Ocak verisiyle **yan yana** karşılaştır (birleştirmeden; Web TÜFE yalnızca market ürünlerini kapsar). | Platformdaki Enflasyon Takibi (EVDS bağlıyken); `webtufe rapor` |
| 10.02.2027 (bu gün dahil) | 2027 sepeti hâlâ yoksa indirme çalışmıyor olabilir. | `webtufe bakim` 3 ("2027 TÜİK sepeti hâlâ yok …"); Mac haftada bir bildirir |
| 26.04.2027 | Okul takviminin bitişine 60 gün kaldı: uyarılar başlar. | `webtufe bakim` "Okul takvimi bitiyor"; `webtufe mobilite hesapla` ve `webtufe elektrik hesapla` UYARI |
| MEB 2027-2028 takvimi açıklanınca (genelde yaz başı), en geç 25.06.2027 | `config/takvim.yaml`'ı uzat: okul tatilleri, `takvim_son_gun`, 2027'nin kalan ve 2028'in resmi tatilleri (Diyanet takvimine göre bayramlar), arifeler. | `webtufe bakim` 0 olmalı (eksik sabit tatil burada DİKKAT verir; testler depodaki takvimi denetlemez). Adımlar: [ISLETIM.md, madde 12](ISLETIM.md#takvim) |
| 25.06.2027 | `takvim_son_gun`. Uzatılmazsa sonraki günler baz olamaz; trafik ve elektriğin yıllık karşılaştırmaları boşalır. | `webtufe bakim` "Okul takvimi bitti" |
| Mart-Haziran 2027 (3-6 ay içinde) | Depo büyümesi kararı (yılda ~1 GB): ham parquet'ler arşivlensin mi, CSV'ler aylık bölünsün mü. | Aşağıdaki ölçüm tablosu; [ISLETIM.md, madde 10](ISLETIM.md#depo-buyumesi) |
| Kasım 2027 | Kasım 2027 yıllık değişimi kısmi baza dayanır (Kasım 2026'da 9 gün). Otomatik işaretlenir; yapılacak iş yok. | `aylik.csv` → `yillik_kismi` |
| 24.12.2027 | Aralık 2027 yıllık değişimi kesinleşir: kısmi baza dayanmayan **ilk yıllık değişim**. | `webtufe rapor`; `aylik.csv` |

## Her yıl

| Ne zaman | İş |
|---|---|
| Ocak → Şubat başı (9 Şubat dahil yalnızca bilgi; 10 Şubat'tan itibaren `webtufe bakim` dikkat ister) | Yeni yılın TÜİK sepeti ve geçiş adımları (yukarıdaki 2027 satırları her yıl yinelenir). |
| MEB yeni yıl takvimini açıklayınca (yaz başı) | `config/takvim.yaml`: okul tatilleri, `takvim_son_gun`. |
| Diyanet gelecek yılın takvimini açıklayınca | `config/takvim.yaml`: Ramazan ve Kurban bayramları, arifeler; sabit tarihli tatiller (1 Ocak, 23 Nisan, 1 Mayıs, 19 Mayıs, 15 Temmuz, 30 Ağustos, 29 Ekim). |
| Gerektiğinde (güvenlik düzeltmesi, Python sürümü değişimi) | `constraints.txt`'yi güncelle (adımlar dosyanın başında); GitHub'daki Python sürümünü yereldekiyle aynı tut. |

## Her ay

- Depo boyutunu ölç ve aşağıdaki tabloya yaz: `git count-objects -vH` (size-pack + size) ve
  `du -sh .git data/ham`.
- GitHub Actions'ta son çalışmalara ve platformdaki veri yaşına göz at; yeni bir veri boşluğu varsa
  README'deki "Veri boşlukları" tablosuna ve platformun "Bilinen boşluklar" listesine ekle.
- İsteğe bağlı: `webtufe esle` ile eşleme raporunu yenile (günlük iş bunu üretmez) ve
  `data/cikti/eslesmeyen_kategoriler_marketfiyati.csv`'de yeni kategori var mı bak. `esle` izlenen
  dosyalar yazdığı için ayrı bir kopyada çalıştırılır ([ISLETIM.md, "Yerel denemeler"](ISLETIM.md#yerel-denemeler)).

## Sürekli

- GitHub herkese açık depolarda 60 gün etkinlik olmazsa zamanlanmış işleri kapatır. Günlük veri
  commit'leri etkinlik sayılır; toplama uzun süre durursa iş akışını yeniden açın
  ([ISLETIM.md, madde 9](ISLETIM.md#60-gun-kurali)).

## Depo boyutu ölçümleri

| Tarih | `.git` | size-pack | gevşek nesneler | `data/ham` | Not |
|---|---|---|---|---|---|
| 15.12.2026 | ~61 MB | 27,3 MiB | 33,3 MiB | 58 MB | Her `Veri:` commit'i ~2,4 MB, her Mac commit'i ~0,55 MB yeni nesne |
