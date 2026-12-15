# Veriler ve lisansları

Kod MIT lisanslıdır (deponun kökündeki [LICENSE](../LICENSE)); veriler **her kaynağın kendi
koşullarına tabidir**. MIT lisansı bu klasördeki (`data/`) verileri kapsamaz. Veriyi yeniden
kullanmadan ya da yayımlamadan önce kaynağın güncel koşullarını okuyun ve kaynağı gösterin.
Bu dosya bir lisans metni değildir; kaynakların koşulları ve projedeki kararlar özetlenmiştir
(ayrıntı: [README, "Kaynaklar ve lisanslar"](../README.md#kaynaklar-ve-lisanslar),
[docs/KARARLAR.md](../docs/KARARLAR.md)). Sütunlar: [docs/VERI_SOZLUGU.md](../docs/VERI_SOZLUGU.md).

| Klasör | Kaynak | Koşul | Kaynak gösterme |
|---|---|---|---|
| `ham/marketfiyati/` | marketfiyati.org.tr (T.C. Ticaret Bakanlığı; TÜBİTAK BİLGEM) | Kullanım koşulları içeriğin TÜBİTAK BİLGEM'in yazılı izni olmadan kopyalanmasını, işlenmesini ve kullanılmasını yasaklıyor. Ham verinin bu herkese açık depoda tutulması bilinçli bir karardır (K1, 15.12.2026); TÜBİTAK BİLGEM'den yazılı izin istenecek, sonucu [KARARLAR.md](../docs/KARARLAR.md)'ye eklenecek. Bu veriyi yeniden kullanmak için kaynağın izni gerekir | "Kaynak: marketfiyati.org.tr" |
| `ham/epdk/` | EPDK (Enerji Piyasası Düzenleme Kurumu) akaryakıt ve LPG fiyat web servisleri | Servisler makineyle okunmak üzere herkese açık yayımlanıyor; robots.txt ya da kullanım kısıtı bulunmadı | "Kaynak: EPDK" |
| `ham/ibb_trafik/` | İBB Açık Veri Portalı, İstanbul Trafik İndeksi | İBB Açık Veri Lisansı: ticari kullanım dahil serbest, **kaynak gösterilerek** (CC BY 4.0 uyumlu) | "Kaynak: İBB Açık Veri Portalı, İstanbul Trafik İndeksi" |
| `ham/epias/` | EPİAŞ Şeffaflık Platformu, Gerçek Zamanlı Tüketim | Kayıtlı hesapla erişilir; verinin depoda yayımlanması 08.12.2026'da kararlaştırıldı. Kullanım koşullarının incelemesi henüz yazılmadı (bekleyen karar) | "Kaynak: EPİAŞ Şeffaflık Platformu" |
| `referans/sepet_<yıl>.csv` | TÜİK veri portalı, TÜFE sepeti ve alt sınıf ağırlıkları | Kullanım koşulu notu henüz yazılmadı (bekleyen karar) | "Kaynak: TÜİK" |
| `cikti/` | Bu depoda yukarıdaki verilerden hesaplanan türev çıktılar: Web TÜFE endeksleri, manşetler ve eşleme raporu (marketfiyati ve TÜİK), akaryakıt kesin çıkarımı (EPDK), hareketlilik (İBB) ve elektrik (EPİAŞ) göstergeleri | Dayandıkları kaynağın koşulları geçerlidir; marketfiyati'na dayananlar için yukarıdaki izin koşulu da | Dayanılan kaynak; Web TÜFE bağımsız ve deneysel bir hesaplamadır, TÜİK'in resmi TÜFE'si değildir |

TCMB EVDS serileri depoda tutulmaz: platformda ve haftalık raporda sayfayı açan kişinin kendi EVDS
bağlayıcısıyla okunur.
