# Web TÜFE işletim el kitabı

Bu belge, projeyi geliştirme yapmadan işletmek içindir: her gün neye bakılır, bir şey bozulursa
nereye bakılır ve ne yapılır. Her arıza için sıra aynıdır: **belirti → nereye bakılır → ne
yapılır → Claude'a verilecek hazır istem**. Komutlar deponun Mac'teki asıl kopyasında (`~/web-tufe`)
çalıştırılır; Python her zaman `.venv/bin/python` ile çağrılır (bu Mac'te çıplak `python` yok),
`webtufe` de `.venv/bin/webtufe` demektir. Depoda izlenen dosyaları yazan komutlar (`hesapla`,
`mansetler`, `esle`, `sepet`, `topla`, `akaryakit`) asıl kopyada yalnızca bu belgede yazılı adımlarla
çalıştırılır: bkz. [madde 16](#elle-toplama) ve ["Yerel denemeler"](#yerel-denemeler).

İşin parçaları (ayrıntı: [README](../README.md#günlük-işletim)):

| Parça | Nerede | Ne zaman |
|---|---|---|
| Market fiyatları, EPDK, endeks hesabı, kayıt | GitHub Actions, "Günlük fiyat toplama" (`.github/workflows/gunluk.yml`) | Her saat tetiklenir; İstanbul saatiyle 09:00'dan sonra eksik varsa toplar. Market için önce kaynağın günlük güncellemesini bekler (15 dk arayla, en geç 14:00) |
| Mac tetikleyicisi `local.webtufe.tetikle` | Mac, launchd (`scripts/gunluk_tetikle.sh`) | 09:05'te ve oturum açılınca |
| `webtufe-pano-mansetleri-2` | Mac, Claude uygulamasının zamanlanmış görevi | Her gün 11:30 ve 15:30 |
| `webtufe-haftalik-gorunum-2` | Mac, Claude uygulamasının zamanlanmış görevi | Pazartesi 12:30 (yetişmezse salı) |
| Web TÜFE Platformu | claude.ai artifact'i, <https://claude.ai/artifact/3nZvE45PD4xhdVcAg51PgU> | Veriler 11:30/15:30 görevinde yüklenir |

Claude'a verilen istemler işi açıkça adlandırmalı (ör. "şu görevi şimdi çalıştır", "şu dosyayı
değiştir"): Claude, açıkça istenmeyen zamanlanmış görev çalıştırmayı ya da görev metni değişikliğini
yapmayabilir. Claude şifre, jeton ya da hesap bilgisi girmez; bunları siz girersiniz.

## Nereye bakılır

| Yer | Ne gösterir | Nasıl |
|---|---|---|
| GitHub Actions | Günlük işin çalışıp çalışmadığı, hangi adımda hata verdiği; çalışmanın özet sayfasında karar ("Karar: Çalışılacak/Çalışılmayacak: …"), kaynak ("Kaynak: kaynak bugün güncellendi …") ve "Market adımı: çalışacak/atlanacak" satırları, sarı uyarılar | <https://github.com/javahasan/web-tufe/actions> → "Günlük fiyat toplama"; terminalde `gh run list --workflow gunluk.yml -L 10`, hata ayrıntısı `gh run view <kimlik> --log-failed` |
| GitHub e-postası | İş başarısız oldu (market, akaryakıt ya da test hatası; "Hataları bildir" adımı) | Gelen kutusu |
| `logs/tetikle.log` | Mac tetikleyicisinin her çalışması: karar, başlatma, dünün denetimi, bakım, bildirimler | `tail -40 logs/tetikle.log` |
| `logs/launchd_tetikle.log` | launchd'nin yakaladığı çıktı ve hatalar | `tail logs/launchd_tetikle.log` |
| launchd durumu | Tetikleyici yüklü mü, kaç kez çalıştı, son çıkış kodu | `launchctl print gui/$(id -u)/local.webtufe.tetikle \| grep -E 'state\|runs\|last exit code'` |
| Görev özeti | Zamanlanmış görevin son çalışmasında ne yüklendi, trafik/elektrik gönderildi mi, ne atlandı | Claude uygulamasında görevin çalışma geçmişi |
| Platformdaki veri yaşı | Son toplama ve ölçüm günü; 2 günden eskiyse sarı ve "N gündür güncellenmedi" | Sayfanın üstündeki çipler |
| `webtufe bakim` | Tarihe bağlı işler (takvim, yılın sepeti, eşleme kodları) | `.venv/bin/webtufe bakim`; çıkış 0 sorun yok, 3 dikkat |
| `durum.json` dosyaları | Bir günün kaç kez denendiği ve hangi şehir/illerin eksik kaldığı | `data/ham/marketfiyati/tarih=<gün>/durum.json`, `data/ham/epdk/<tur>_il/tarih=<gün>/durum.json` |
| Git geçmişi | Gelen veri commit'leri: `Veri: <gün>` (GitHub), `Trafik ve elektrik verisi: <son saat>` (Mac) | `git fetch && git log --oneline -8 origin/main` |

Günlük kısa kontrol: platformdaki çipler sarı değilse ve Mac bildirim göstermediyse yapılacak bir şey
yoktur.

## Arızalar

### 1. Bir gün toplanmadı ya da şehir eksik

- **Belirti:** Mac bildirimi "Dün (<gün>) market fiyatları toplanmadı" ya da "… eksik: <şehirler>";
  GitHub'dan başarısız iş e-postası; platformda Web TÜFE çipi sarı.
- **Nereye bakılır:** Actions'ta o gün çalışma var mı, varsa özet sayfasındaki "Karar:" ve "Kaynak:"
  satırları ve "Fiyatları topla" adımı; `durum.json` (deneme sayısı, eksik şehirler);
  `logs/tetikle.log` (tetikleyici o gün çalıştı mı, karar ne dedi). Actions'ta o gün hiç "schedule"
  çalışması yoksa GitHub tetikleyicisi gelmemiştir. "kaynak 14:00'e kadar yenilenmedi" uyarısı,
  "kaynak yenilenmemiş" ya da "kalan şehirler (…) bu denemede toplanmadı" hatası varsa:
  [madde 15](#kaynak-guncellenmeden). "yeniden sorma üst üste başarısız" ya da "sorgu üst üste
  başarısız" hatası varsa: [madde 2](#engelleme). "Fiyatları topla" adımı 150 dakikalık sınırını
  aştıysa (zaman aşımı): tamamlanan şehirlerin dosyaları kaydedildi, yarıda kalan şehir ve sonrakiler
  eksik; `durum.json`'da deneme sayıldı ama `basarisiz` denemenin başındaki listede kaldı (son yazım
  yapılamadı). Karar işi eksik şehirleri dosyalara bakarak bulur ve deneme hakkı varsa sonraki
  tetikleyicide yeniden dener (2 saatlik ara bu durumda denemenin başından sayılır).
- **Ne yapılır:**
  - Gün bitmediyse (22:00'den önce): **Actions → Günlük fiyat toplama → Run workflow** (mod `tam`)
    ya da `gh workflow run gunluk.yml -R javahasan/web-tufe -f mod=tam`. Deneme hakkı bittiyse ya da
    son denemeden 2 saat geçmediyse `zorla` seçilir (`-f zorla=true`). Toplanmış şehirler atlanır.
    Saati düşünmek gerekmez: karar işi kaynağın o günkü güncellemesini kendisi bekler (en geç
    14:00); 14:00'ten sonra başlatılırsa beklemeden bir kez bakar ve kaynak güncellendiyse toplar.
  - Geçmiş bir günse **kurtarılamaz**: kaynak yalnızca son güncellemesini verir.
    `webtufe topla --tarih <geçmiş gün>` çalıştırmayın: toplayıcı günü tutmayan satırları attığı için
    hiçbir şey kaydedilmez; ilk şehirde ~30 dakika boşuna istek atılır, sonra kalan şehirler sorulmadan
    durur.
  - GitHub bir günden uzun süre çalışmıyorsa: [madde 16](#elle-toplama).
  - Boşluğu kaydedin: README'deki "Veri boşlukları" tablosu ve platformun yöntem notundaki "Bilinen
    boşluklar" listesi (`pano/platform/govde.html`), ardından `.venv/bin/python pano/platform/birlestir.py`,
    testler ve platformu yeniden yayımlama (madde 8'deki "Sayfayı güncelleme").
  - 7 günden uzun boşlukta aradaki fiyat değişimleri endekse yansımaz; `webtufe hesapla` bunu
    UYARI olarak yazar.
- **Hazır istem:**
  > Web TÜFE: <gün> market fiyatları toplanmamış. ~/web-tufe'de `gh run list --workflow gunluk.yml`
  > ve logs/tetikle.log'a bakıp nedenini söyle. Gün bugünse iş akışını elle başlat. Geçmiş bir günse
  > kurtarmaya çalışma; README'deki "Veri boşlukları" tablosuna ve pano/platform/govde.html'deki
  > "Bilinen boşluklar" listesine ekle, index.html'i birlestir.py ile yeniden üret, testleri çalıştır
  > ve değişikliği commit'lemeden bana göster.

<a id="engelleme"></a>

### 2. Market sitesi engelledi ya da API değişti

- **Belirti:**
  - Engelleme, "Fiyatları topla" adımında (hata e-postasıyla): "[şehir] 3 sorgu üst üste başarısız;
    sunucu erişimi kesiyor olabilir. Toplama durduruldu; istemci kimliğini değiştirerek tekrar
    denemeyin." (şehir kaydedilmez, kalan şehirler sorulmaz). Eski satırlı sorgular yeniden sorulurken
    olursa: "[şehir] 3 yeniden sorma üst üste başarısız; sunucu erişimi kesiyor olabilir. Toplama
    durduruldu; istemci kimliğini değiştirerek tekrar denemeyin. Şehrin o ana dek toplanan satırları
    kaydedildi; kalan şehirler (…) bu denemede sorulmadı ve başarısız sayıldı." ve adımın sonunda
    "Toplama durduruldu (<şehir>): … Toplanamayan konumlar: …". Ayrıca HTTP 403/429, "hiç veri gelmedi".
  - API değişikliği: "[şehir] hiçbir satırda kaynağın indeks zamanı (indexTime) okunamadı: API'nin
    yanıt biçimi değişmiş olabilir, fiyatların günü denetlenemedi. Şehir kaydediliyor; komut sonunda
    hata verecek"; karar adımında kırmızı "kaynağın yanıtında güncelleme zamanı okunamadı (…)"
    ([madde 15](#kaynak-guncellenmeden)); ya da toplama geçiyor ama gözlem sayısı birden düşüyor
    (`data/cikti/mansetler_gercek.csv`, `gozlem` satırı; normalde günde ~55 bin fiyat, 3 şehir, 7 zincir).
- **Nereye bakılır:** Actions'taki adım çıktısı; **Run workflow → mod `erisim_testi`** (siteye birkaç
  istek atar, satır ve zincir sayısını yazar, bir şey kaydetmez); kaynağın yanıtı için
  `.venv/bin/python scripts/gunluk_karar.py --yokla` (tek istek; çıkış 2 ve "Kaynağın yanıtında
  güncelleme zamanı okunamadı" API değişikliği demektir).
- **Ne yapılır:**
  - Engelleme: istemci kimliği değiştirilmez, hız artırılmaz (karar 12.11.2026). Toplayıcı o denemede
    başka istek atmaz; komut 0 dışı kodla biter, "Kaydet" o ana dek yazılan şehir dosyalarını kaydeder,
    iş başarısız olur (e-posta). Karar işi deneme hakkı varsa (günde en çok 3, aralarında en az 2
    saat) kalan şehirleri sonraki tetikleyicide kendiliğinden yeniden dener. Engel sürerse bir gün
    bekleyip erişim testini yineleyin; yine sürerse toplamayı durdurun (`config/ayarlar.yaml` →
    `toplama.izinler.marketfiyati: false`; commit'leyip gönderin) ve konuyu TÜBİTAK BİLGEM'e yazılacak
    izin talebiyle birlikte ele alın. Kapalıyken GitHub'daki iş market adımını atlar ("market
    toplaması kapalı …" nedeniyle; elle `zorla` ile de), EPDK toplaması sürer, hata e-postası gelmez;
    elle `webtufe topla` "marketfiyati toplaması config/ayarlar.yaml'da kapalı …" diyerek durur. Kaçan
    günler boşluk olarak kaydedilir.
  - API değişikliği (alan adları, yanıt biçimi, şube listesi uç noktası): toplayıcı uyarlanır; ham
    veri sütunları ([veri sözlüğü](VERI_SOZLUGU.md#ham-veri)) korunmalı, yoksa eşleme ve endeks bozulur.
    `indexTime` okunamadıysa tazelik koruması kördür: şehir süzülmeden kaydedildi, o gün yeniden
    toplanmaz ve fiyatlarının kaynaktaki günü denetlenmedi. Toplayıcı
    (`webtufe/toplayicilar/marketfiyati.py`) ve karar betiğinin yoklaması (`scripts/gunluk_karar.py`,
    `son_indeks_zamani`) birlikte uyarlanır; kaydedilen dosyanın günü elle incelenir (hazır istem).
  - Gözlem sayısında ani değişim kaynak tarafındaki bir değişiklik olabilir (03.12 ve 08.12.2026'da
    bir önceki kayda göre şehir başına %22-34 artış görüldü). Endeks yalnızca iki günde de görülen
    ürünlerin fiyat oranlarıyla çalıştığı için bu genellikle sorun değildir; not alın.
- **Hazır istem:**
  > Web TÜFE: GitHub'daki "Fiyatları topla" adımı <gün> şu hatayı verdi: <hata>. İstemci kimliğini ya
  > da istek hızını değiştirmeden nedenini bul: erişim engeli mi, API değişikliği mi? API değiştiyse
  > webtufe/toplayicilar/marketfiyati.py'yi ve scripts/gunluk_karar.py'deki yoklamayı ham veri
  > sütunlarını koruyarak uyarla, testleri çalıştır ve değişikliği commit'lemeden göster. indexTime
  > okunamadıysa o gün süzülmeden kaydedilen şehir dosyasındaki fiyatların kaynaktaki gününü
  > incele. Engelse ne yapmam gerektiğini söyle.

### 3. EPDK kesintisi

- **Belirti:** "Akaryakıt fiyatları (EPDK)" adımı başarısız ("Akaryakıt fiyatı toplama tamamlanamadı"
  e-postası); platformda akaryakıt kısmı sarı.
- **Nereye bakılır:** `data/ham/epdk/akaryakit_il/tarih=<gün>/durum.json` (`basarisiz`, `deneme`).
- **Ne yapılır:** Çoğu zaman hiçbir şey. Alınamayan iller aynı çalışmada 2, 5 ve 10 dakika sonra,
  sonra aynı gün sonraki tetikleyicilerde (en çok 4 çalışma) yeniden denenir. LPG'nin son 30 günü
  her çalışmada geri doldurulur. Akaryakıt il servisi yalnızca o anki fiyatı verdiği için gün biterse
  o günün il görüntüsü kaybolur; eksik il-günler için kesin çıkarım kendiliğinden
  `data/cikti/akaryakit/` altına yazılır. Gün içinde hızlandırmak için Run workflow (market tamamsa
  yalnızca EPDK eksikleri toplanır, kaynak beklenmez). EPDK market adımıyla aynı işte, ondan sonra
  çalışır: kaynağın beklendiği günlerde akaryakıt görüntüsü market toplaması bittikten sonra (çoğu gün
  11:00-16:00 arası) alınır; kaynak 14:00'e kadar yenilenmezse market adımı atlanır ve EPDK sınırdan
  hemen sonra çalışır. Gün eksik kaldıysa "Veri boşlukları"na eklenir (madde 1).
- **Hazır istem:**
  > Web TÜFE: EPDK akaryakıt toplaması <gün> eksik kaldı. durum.json'a ve Actions çıktısına bakıp
  > kaç ilin eksik olduğunu, aynı gün yeniden denenip denenmeyeceğini ve kesin çıkarımın neyi
  > doldurduğunu (data/cikti/akaryakit/il_cikarim_ozet.csv) söyle.

### 4. EPİAŞ girişi başarısız

- **Belirti:** Görev özetinde "EPİAŞ hesap bilgisi bulunamadı" ya da "EPİAŞ girişi başarısız (HTTP …).
  Kullanıcı adı ve şifreyi kontrol edin."; Mac commit'lerinin açıklamasındaki elektrik "son saat"i
  ilerlemiyor; platformda elektrik "(N gündür güncellenmedi)".
- **Nereye bakılır:** Görev özeti; terminalde `.venv/bin/webtufe elektrik topla`.
- **Ne yapılır:**
  - Kayıt var mı: `security find-generic-password -s webtufe-epias` (şifreyi göstermez).
  - Şifre değiştiyse ya da hesap kilitlendiyse önce EPİAŞ Şeffaflık Platformu'nda düzeltin, sonra
    kaydı güncelleyin: `security add-generic-password -U -s webtufe-epias -a <EPİAŞ kullanıcı adı> -w`
    (şifreyi sorar; şifreyi komut satırına yazmayın).
  - Deneyin: `.venv/bin/webtufe elektrik topla && .venv/bin/webtufe elektrik hesapla`; gönderim bir
    sonraki görevde ya da `scripts/trafik_gonder.sh` ile yapılır.
  - Veri kaybolmaz: servis geçmişi verir, kaçırılan saatler sonraki toplamada dolar.
- **Hazır istem:**
  > Web TÜFE: EPİAŞ elektrik toplaması giriş hatası veriyor. Anahtar Zinciri'nde webtufe-epias kaydının
  > olup olmadığını şifreyi göstermeden kontrol et ve ne yapmam gerektiğini söyle; şifreyi ben
  > gireceğim. Ben "tamam" deyince `webtufe elektrik topla` ile dene.

### 5. gh oturumu düştü

- **Belirti:** Mac bildirimi "GitHub oturumu bulunamadı …" ya da "GitHub oturumu geçersiz (HTTP 401) …
  Terminalde: gh auth login"; `logs/tetikle.log`'da "gh oturumu bulunamadı"; görev özetinde "Trafik ve
  elektrik verisi gönderilemedi; commit geri alındı".
- **Etkisi:** Mac sabah toplamayı başlatamaz (GitHub'ın saatlik tetikleyicisi yine çalışır, ama geç);
  trafik ve elektrik verisi gönderilemez (yerelde birikir, gönderim düzelince gider).
- **Ne yapılır:** Terminalde `gh auth status`, sonra `gh auth login` (GitHub.com, HTTPS, git için
  kimlik bilgisi kullanılsın: evet, tarayıcıyla giriş). Gönderim hâlâ reddediliyorsa
  `gh auth setup-git`. Ardından tetikleyiciyi bir kez elle çalıştırın: `scripts/gunluk_tetikle.sh`.
- **Hazır istem:**
  > gh auth login yaptım. Web TÜFE tetikleyicisini bir kez elle çalıştır (scripts/gunluk_tetikle.sh),
  > logs/tetikle.log'un sonunu göster ve trafik/elektrik verisinin GitHub'a gidip gitmediğini kontrol et.

### 6. EVDS bağlayıcısı yok

- **Belirti:** Platformun üstünde "Resmi seriler (TCMB EVDS) gösterilemiyor: <neden>" şeridi; EVDS
  çipi "EVDS bağlı değil" ya da "EVDS izni bekleniyor"; haftalık rapor resmi göstergeler
  olmadan yazılmış (2026-W49, W50 ve W51 raporları bu yüzden resmi göstergesiz).
- **Ne yapılır:**
  - claude.ai hesabının bağlayıcılarına TCMB'nin EVDS bağlayıcısını ekleyin (sunucu
    `mcp.tcmb.gov.tr`, adı "EVDS"; adında EVDS geçen başka bir sunucu kullanılmaz). Sayfayı açın,
    izin isterse verin, sayfayı yenileyin. Bağlayıcı her izleyicinin kendisinindir: sayfayı paylaşılan
    kişi de kendi bağlayıcısını eklemelidir.
  - Şerit "sayfanın EVDS izni tanımlı değil ya da bu sayfa için EVDS'yi kapattınız" diyorsa: sayfanın
    izin ayarlarından EVDS'yi yeniden açın, gerekirse sayfayı yenileyin. Kapatmadıysanız sayfa
    yayımlanırken `mcp` yeteneği eksik kalmıştır: sayfayı yeteneklerle yeniden yayımlayın (madde 8).
  - Haftalık görev EVDS'yi kendi oturumundan okur. Bağlayıcının zamanlanmış görev oturumunda da açık
    olduğunu doğrulayın; sorun hesap taşınmasından önce de (W49) vardı, yalnızca hesaba eklemek
    yetmeyebilir.
  - Eksik haftaların (W49-W51) yeniden üretilip üretilmeyeceği ayrı bir karardır.
- **Hazır istem:**
  > Bu oturumda TCMB EVDS bağlayıcısı (mcp.tcmb.gov.tr, adı EVDS) bağlı mı? Bağlıysa get_series_data
  > ile TP.DK.USD.A.YTL serisinin son 5 gününü oku. Sonra webtufe-haftalik-gorunum-2 görevinin son
  > çalışmasının özetinde EVDS'nin kullanılıp kullanılmadığını söyle.

### 7. Mac kapalı ya da oturum açık değil

- **Belirti:** Platformda çipler sarı (trafik, elektrik ve yüklenen her şey eski); `logs/tetikle.log`'da
  o günlere kayıt yok; GitHub toplaması öğleden sonra ya da akşam saatlerinde yapılmış.
- **Etkisi:** Fiyatlar GitHub'da toplanmaya devam eder ama GitHub'ın tetikleyicisi geç gelir ya da
  hiç gelmeyebilir (bir gün kaybolabilir). Trafik, elektrik, platform yüklemesi ve haftalık rapor durur.
- **Ne yapılır:** Mac'i açıp oturum açın: tetikleyici oturum açılınca çalışır. Claude uygulamasını
  açın: kaçırılan zamanlanmış görevler çalışır (aynı anda başlayabilirler; `scripts/git_guncelle.sh`
  git işlemlerini kilitle sıraya sokar). Trafik ve elektrik geçmişi kendiliğinden dolar. FileVault
  açıkken Mac yeniden başlarsa oturum açılana kadar hiçbir görev çalışmaz.
- **Hazır istem:**
  > Mac birkaç gün kapalıydı. Web TÜFE'nin durumunu çıkar: GitHub'da hangi günlerin market ve EPDK
  > verisi var, trafik ve elektrik en son hangi saate kadar gönderilmiş, platforma en son hangi
  > tarihin dosyaları yüklenmiş (data/cikti/pano_durum.json). Eksik varsa ne yapılacağını söyle.

<a id="platform-kayboldu"></a>

### 8. Platform kayboldu, hesap değişti ya da sayfa güncellenecek

**Sayfayı güncelleme (aynı adres).** `pano/platform/` altındaki bir parça değiştiyse:
`.venv/bin/python pano/platform/birlestir.py` → testler (`tests/test_platform.py` index.html'in güncel olduğunu
denetler) → commit → index.html'i aynı artifact'e yeni sürüm olarak yayımlama.

> pano/platform/index.html dosyasını Web TÜFE Platformu'na
> (https://claude.ai/artifact/3nZvE45PD4xhdVcAg51PgU) yeni sürüm olarak yayımla.

**Sayfa silindi ya da claude.ai hesabı değişti** (10.12.2026'da bir kez yaşandı):

- **Belirti:** Adres açılmıyor; günlük görev sayfayı okurken hata veriyor.
- **Ne yapılır:**
  1. `.venv/bin/python pano/platform/birlestir.py` ile index.html'i üretin, testleri çalıştırın.
  2. Yeni hesapta sayfayı yeni bir artifact olarak yayımlatın. Gereken yetenekler: `db`, EVDS için
     `mcp`, `sample`, `user`, `downloads` ve dosya yükleme (assets).
  3. Yeni adresi `scripts/pano_yukle.py`'deki `ANALIZ` sabitine yazın; testler; commit.
  4. Mac'te `data/cikti/pano_durum.json`'u yedekleyip kaldırın: yükleme kayıtları eski sayfanın dosya
     kimliklerini tutar, yeni sayfaya bütün dosyalar yeniden yüklenmelidir.
  5. İki zamanlanmış görevin metninde **hem sayfa adresini hem artifact kimliğini** (slug, UUID
     biçiminde; yükleme ve veritabanı araçları bununla çağrılır) güncelleyin; görev metinleri Claude
     uygulamasında, depoda değil. Depoda da adresi geçen yerleri güncelleyin: README ("Web TÜFE
     Platformu"), bu belge (giriş tablosu ve bu madde) ve `scripts/pano_yukle.py`
     (`grep -rn "claude.ai/artifact" README.md docs scripts`).
  6. Günlük görevi bir kez elle çalıştırın: 15 dosya yüklenir ve `veri/guncel` yazılır.
  7. EVDS bağlayıcısını yeni hesaba ekleyin (madde 6).
- **Kaybolanlar:** haftalık raporlar (`haftalik/*`) ve kullanıcı kayıtları (`data/users/*`) yalnızca
  eski sayfanın veritabanındaydı; depoda yedekleri yoktur. Önlem olarak arada bir dökümlerini
  depo dışındaki özel bir klasöre alın (raporlar EVDS verisi içerdiği için herkese açık depoya
  konmaz).
- **Hazır istem:**
  > Web TÜFE Platformu'nu bu hesapta yeniden kur: pano/platform/birlestir.py ile index.html'i üret,
  > testleri çalıştır, sayfayı yeni artifact olarak yayımla (db, mcp/EVDS, sample, user, downloads
  > yetenekleriyle). Yeni adresi scripts/pano_yukle.py'deki ANALIZ'e yaz ve testleri çalıştır.
  > data/cikti/pano_durum.json'u pano_durum.eski.json olarak yeniden adlandır. İki görev metninde
  > değişmesi gereken satırları (sayfa adresi ve artifact kimliği) ve depoda eski adresin geçtiği
  > yerleri bana göster; onaylarsam değiştir. Sonra günlük görevi bir kez çalıştır.

<a id="60-gun-kurali"></a>

### 9. GitHub zamanlanmış işi kapattı (60 gün kuralı)

- **Belirti:** Actions'ta "This scheduled workflow is disabled because there hasn't been activity in
  this repository for at least 60 days" uyarısı; saatlik çalışmalar durmuş.
- **Neden:** Herkese açık depolarda GitHub, 60 gün hiç etkinlik olmazsa zamanlanmış işleri kapatır.
  Günlük veri commit'leri etkinlik sayılır; bu ancak toplama uzun süre durursa olur.
- **Ne yapılır:** **Actions → Günlük fiyat toplama → Enable workflow** ya da
  `gh workflow enable gunluk.yml -R javahasan/web-tufe`; ardından Run workflow.
- **Hazır istem:**
  > Web TÜFE'nin GitHub iş akışı (gunluk.yml) kapalı mı? `gh workflow list` ile bak; kapalıysa
  > `gh workflow enable` ile aç ve bir kez elle başlat.

<a id="depo-buyumesi"></a>

### 10. Depo büyüyor

- **Ölçüm (15.12.2026):** `.git` ~61 MB (paketli 27 MiB + gevşek 33 MiB), `data/ham` 58 MB. Her
  `Veri:` commit'i ~2,4 MB yeni nesne ekliyor (çoğu 3 şehrin günlük parquet'i; ayrıca her gün baştan
  yazılan `sekiz_firma.csv`), her Mac commit'i ~0,55 MB (her seferinde baştan yazılan
  `tuketim_saatlik.csv` ve elektrik çıktıları). Yılda ~1 GB; GitHub depoların 1 GB'ın altında
  kalmasını öneriyor.
- **Ne yapılır:** Ayda bir ölçün: `git count-objects -vH` ve `du -sh .git data/ham`; sonucu
  [bakım takvimine](BAKIM_TAKVIMI.md) not edin. Karar 3-6 ay içinde verilecek: (a) ayın ham
  parquet'leri ay sonunda GitHub Releases'e ya da ayrı bir veri deposuna arşivlenip çalışma
  ağacından çıkarılsın mı, (b) gereksiz sütunlar kırpılsın ya da sıkıştırma artırılsın mı, (c) büyüyen
  CSV'ler aylık parçalara bölünsün mü. Git geçmişini yeniden yazmak yalnızca bu kararla yapılır.
- **Hazır istem:**
  > Web TÜFE deposunun boyutunu ölç (git count-objects -vH, du -sh .git data/ham), son ayın
  > büyümesini hesapla ve docs/BAKIM_TAKVIMI.md'deki ölçüm tablosuna bir satır ekle. Hiçbir şeyi silme.

<a id="ocak-sepet-gecisi"></a>

### 11. Ocak sepet geçişi

- **Belirti (beklenen):** 1 Ocak'tan TÜİK yeni yılın ağırlıklarını yayımlayana kadar (Ocak TÜFE'siyle,
  Şubat'ın ilk iş günlerinde) GitHub'da her çalışmada "<YIL> sepeti henüz yayımlanmamış ya da
  alınamadı; önceki yılın sepeti kullanılıyor" uyarısı; `webtufe rapor` başlığında "(UYARI: <YIL>
  sepeti yok)"; platformda "Uyarı: önceki yılın sepeti". `webtufe bakim` 9 Şubat dahil yalnızca
  bilgi satırı yazar ("tamam: <YIL> TÜİK sepeti henüz yok; iş akışı her gün dener …", çıkış 0); Mac
  bu dönemde bildirmez.
- **Sepet gelene kadar:** bir şey yapılmaz; iş akışı her toplama çalışmasında indirmeyi dener.
- **Sepet yayımlanınca:** TÜİK'in yayımlamasından sonraki ilk toplama çalışması (çoğunlukla ertesi
  sabah) onu indirir (`data/referans/sepet_<YIL>.csv`), "Yeni yılın TÜİK sepeti" adımında önceki yılla karşılaştırma
  raporunu yazdırır ve endeksi yeniden hesaplar: Ocak günleri yeni ağırlıklarla yeniden hesaplanır.
  Aynı gün istenirse **Actions → Run workflow** (`zorla`). Asıl kopyada `webtufe sepet`
  çalıştırmayın (izlenen `data/referans`'a yazar; bkz. "Yerel denemeler"). Sonra:
  1. Raporu okuyun: Actions'taki adım çıktısı ya da asıl kopyada, `scripts/git_guncelle.sh` ile sepet
     çekildikten sonra `.venv/bin/webtufe sepet-karsilastir --yil <YIL>` (dosya yazmaz).
  2. "DİKKAT" satırı varsa (eşleme kurallarındaki bir madde kodu yeni sepette yok): **testler ve endeks
     durmaz**. Madde yeni yılın endeksinden düşer (yeni yılın kapsamı o maddenin ağırlığı kadar
     azalır); `webtufe bakim` DİKKAT ile 3 döner ve Mac haftada bir bildirir. Raporun "Eklenen" ve
     "Çıkarılan maddeler" listelerinden TÜİK'in maddeyi mi çıkardığına, kodunu mu değiştirdiğine
     bakın. Bir kuralın madde kodu **bütün geçmişe** uygulanır (yıla göre kod yok); seçenekler:
     - **Eski kodu bırakmak** (güvenli varsayılan): önceki yıllar değişmez; madde yalnızca yeni
       yıldan itibaren endekse girmez; `bakim` ve `sepet-karsilastir` uyarmayı sürdürür.
     - **Kodu yeni koda taşımak:** madde yeni yılda endekse girer, ama önceki yılın sepetinde yeni kod
       olmadığı için madde **önceki yılın endeksinden de düşer** ve önceki yılın bütün günleri sessizce
       yeniden hesaplanır. Deneme (15.12.2026, geçici kopyada): pirinç kuralının kodu yalnızca yeni
       sepette bulunan bir koda taşınınca 2026 günlerinde 01 ana grubunun kapsamı 1,000'den 0,990'a
       indi, genel endeks 0,02 puana kadar değişti. Bu seçilirse revizyon büyüklüğüyle birlikte
       [KARARLAR.md](KARARLAR.md)'ye yazılır.
     - Kalıcı çözüm, yıla göre madde kodu (kural başına yıl→kod eşlemesi), açık bir yöntem
       iyileştirmesidir; uygulanmadı ([bakım takvimi](BAKIM_TAKVIMI.md)).

     Kural değişikliği ayrı bir kopyada denenir (`esle`, `hesapla`, testler, kapsam karşılaştırması;
     bkz. "Yerel denemeler"), sonra yalnızca `config/` değişikliği commit'lenip gönderilir.
  3. GitHub'daki sonraki hesaptan sonra `webtufe rapor`: başlıkta "TÜİK <YIL> sepeti" görünmeli;
     kapsamdaki değişime bakın. Hesap sepetler arasında hiyerarşi farkı uyarısı verirse
     `config/ozel_gostergeler.yaml`'daki öneklerin yeni sepette geçerli olduğunu kontrol edin.
  4. `webtufe bakim` 0 ile çıkmalı (eski kod bırakıldıysa kural kodu DİKKAT'i sürer); platform bir
     sonraki yüklemede yeni yılı gösterir.
- **10 Şubat'tan itibaren (10 Şubat dahil) hâlâ yoksa** `webtufe bakim` "<YIL> TÜİK sepeti hâlâ yok …"
  der ve 3 ile çıkar (Mac haftada bir bildirir): indirme çalışmıyor olabilir. Ayrı bir kopyada
  `webtufe sepet --yil <YIL>` deneyin; TÜİK veri akışı (`DF_TUFE_SDMX_TT04`) değişmiş olabilir.
- **Hazır istem:**
  > TÜİK <YIL> sepeti depoya geldi. `webtufe sepet-karsilastir --yil <YIL>` raporunu özetle. Eşleme
  > kurallarında yeni sepette olmayan kod varsa TÜİK'in maddeyi çıkardığını mı, kodunu değiştirdiğini
  > mi söyle; docs/ISLETIM.md madde 11'deki seçenekleri (eski kodu bırakmak ya da kodu taşıyıp önceki
  > yılı revize etmek) bu madde için kapsam ve endeks etkisiyle karşılaştır. Denemeyi ayrı bir
  > worktree'de yap, asıl kopyadaki data/ dosyalarını değiştirme. Hangisini seçeceğimi bana sor;
  > commit'lemeden önce göster.

<a id="takvim"></a>

### 12. Okul takvimi bitiyor (`takvim_son_gun`)

- **Belirti:** 26.04.2027'den itibaren `webtufe bakim` "Okul takvimi bitiyor (son gün 25.06.2027, N
  gün kaldı)" der; `webtufe mobilite hesapla` ve `webtufe elektrik hesapla` UYARI yazar. 25.06.2027'den
  sonra trafik ve elektriğin yıllık karşılaştırmaları boşalır.
- **Ne yapılır:** MEB 2027-2028 çalışma takvimi açıklanınca `config/takvim.yaml`'a ekleyin:
  `okul_tatili` (2027 yaz tatili, ara tatiller, yarıyıl, 2028 yazı), `takvim_son_gun` (2027-28 öğretim
  yılının son günü), `resmi_tatil` (2027'nin kalanı: 15 Temmuz, 30 Ağustos, 29 Ekim; 2028: 1 Ocak, 23
  Nisan, 1 Mayıs, 19 Mayıs ve Diyanet takvimine göre bayramlar) ve `yarim_gun` (arifeler, 28 Ekim).
  Ardından testler, `webtufe mobilite hesapla`, `webtufe elektrik hesapla` ve `webtufe bakim`: eksik
  sabit tarihli tatil ya da biten takvim yalnızca `bakim`da DİKKAT olarak görünür (testler depodaki
  takvimi okumaz). Takvim değişikliğini commit'leyip hemen gönderin (gönderilmemiş başka bir commit
  varken `scripts/trafik_gonder.sh` trafik verisini göndermez); yeniden hesaplanan mobilite ve
  elektrik çıktılarını Mac görevi bir sonraki çalışmasında gönderir. 2027 yarıyıl tatili
  (25.01–05.02.2027) tek kaynakta doğrulandı; MEB genelgesiyle kontrol edilmeli.
- **Hazır istem:**
  > MEB 2027-2028 çalışma takvimini ve Diyanet'in 2028 bayram tarihlerini resmi kaynaklarından bul,
  > kaynak adresleriyle göster. Onaylarsam config/takvim.yaml'a ekle (takvim_son_gun dahil), testleri,
  > `webtufe mobilite hesapla`, `webtufe elektrik hesapla` ve `webtufe bakim` çalıştır.

### 13. Testler ya da kurulum kırıldı

- **Belirti:** E-posta ve Actions'ta "Testler başarısız: endeks ve manşetler hesaplanmadı, yalnızca
  ham veri kaydedildi"; platformda Web TÜFE ilerlemiyor ama fiyatlar toplanıyor.
- **Ne yapılır:** `gh run view <kimlik> --log-failed`; yerelde `.venv/bin/python -m pytest -q`;
  düzeltme. Veri kaybı yoktur: ham fiyatlar kaydedildi, sonraki başarılı çalışma bütün çıktıları
  ham veriden yeniden üretir.
- **Kurulum adımı kırıldıysa** (sabit sürümlerden biri kurulamıyor): iş toplama yapmadan biter, o
  günün market fiyatı kaybolabilir. Aynı gün düzeltin: `constraints.txt`'deki sürümü güncelleyin
  (adımlar dosyanın başında), testler, commit, Run workflow.
- **"Veri 4 denemede gönderilemedi"**: o çalışmanın toplanan verisi GitHub'a gitmemiştir; sonraki
  tetikleyici eksik şehirleri yeniden toplar (gün bitmediyse).
- **İş zaman sınırını aştı** (toplama işi "cancelled", sınır 340 dakika): iş iptal olunca "Kaydet"
  çalışmaz, o çalışmanın toplanan verisi kaydedilmez; sonraki tetikleyici eksik şehirleri yeniden
  toplar (gün bitmediyse ve deneme hakkı varsa). Adım sınırları (Fiyatları topla 150, EPDK 100,
  Testler 15, Endeksi hesapla 30, Manşetler 15; toplam 310 dakika) işin sınırına sığacak biçimde
  seçildi ve `tests/test_gunluk_is_akisi.py` bunu denetler; bir adımın sınırı değişirse işin sınırı
  da gözden geçirilir (GitHub'ın üst sınırı 360 dakika). Bir adım kendi sınırını aşarsa o adım
  başarısız olur ama "Kaydet" yine çalışır ve o ana dek yazılanı kaydeder.
- **Hazır istem:**
  > Web TÜFE'nin GitHub işi <gün> "<hata>" ile kırıldı. `gh run view --log-failed` ile nedenini bul,
  > yerelde testleri çalıştır, düzeltmeyi öner; onaylarsam uygula ve iş akışını elle başlat.

### 14. Tetikleyici çalışmıyor ya da bildirim gelmiyor

- **Belirti:** `logs/tetikle.log`'da bugünün `=== ` satırı yok; launchd durumunda `runs = 0`.
- **Ne yapılır:** `scripts/tetikle_kur.sh` ile yeniden kurun (kurulumda bir kez hemen çalışır).
  Bildirim görünmüyorsa: Sistem Ayarları → Bildirimler → Betik Düzenleyicisi (Script Editor) için
  izin verin. Eski yerel toplama işi `local.webtufe.gunluk` kapalı kalmalıdır
  (`launchctl print-disabled gui/$(id -u) | grep webtufe`).
- **Hazır istem:**
  > Web TÜFE Mac tetikleyicisi çalışmıyor gibi. launchctl durumunu ve logs/tetikle.log ile
  > logs/launchd_tetikle.log'un sonunu göster, nedenini söyle. Gerekirse scripts/tetikle_kur.sh ile
  > yeniden kur.

<a id="kaynak-guncellenmeden"></a>

### 15. Kaynak yenilenmedi

Kaynak (marketfiyati) fiyatları günde bir kez, ~10 dakika süren toplu bir güncellemeyle yeniler
(Aralık 2026'da 08:16 ile 11:20 arasında başladı); ondan önce toplanan fiyat bir önceki günündür
(bkz. [README, "Kaynak güncellenmeden yapılan toplama"](../README.md#yöntem)). Yeni fiyatlar indeks
saatinden 40-60 dakika sonra ve toplama sürerken de sunulmaya başlayabiliyor: 18.11.2026 İstanbul'da
ilk 16/232 sorgu (15.250 satırın 2.223'ü, %14,6), 15.12.2026 İstanbul'da ilk 64/244 sorgu (21.384
satırın 6.109'u, %28,6) önceki günün fiyatını aldı. 16.12.2026'dan itibaren (sürüm 1.0.0):

- GitHub'daki karar işi market toplamasından önce kaynağın bugünkü güncellemesini bekler (15 dk arayla,
  en geç 14:00). Yoklamanın "bugün" demesi her sorgunun yeni fiyatı aldığını göstermez.
- Toplayıcı bir şehrin sorguları bitince önceki günün satırını içeren sorguları (kayıt gününün satırı
  da varsa) hemen ve bir kez yeniden sorar; yine eski kalan satırları kaydetmez.
- Bir şehrin bütün satırları eskiyse kaynak yenilenmemiştir: şehir kaydedilmez, o denemede sırası
  gelmemiş şehirler de sorulmaz, deneme başarısız sayılır ve komut 1 koduyla biter (e-posta).

- **Belirti ve anlamı** (SS:DD saat, GG.AA gün; "…" ayrıntı):

  | Nerede | Metin | Anlamı |
  |---|---|---|
  | Karar adımının çıktısı | "SS:DD kaynak henüz güncellenmedi (son güncelleme GG.AA SS:DD); N dk sonra yeniden bakılacak (en geç 14:00)" | Olağan bekleme; bir şey yapılmaz |
  | Karar adımının çıktısı | "SS:DD kaynak bugün güncellendi (son indeks saati SS:DD), güncelleme sürüyor olabilir; N dk beklenecek" | Güncellemenin üzerinden 20 dakika geçmedi; o süre beklenir |
  | Karar adımının çıktısı | "SS:DD kaynak yoklanamadı; 1 dk sonra yeniden denenecek (i/3)" (üstünde "Uyarı: kaynak yoklanamadı: …" ya da "Uyarı: kaynağın yanıtında ürün yok; …") | Henüz hiç başarılı yoklama yok; ilk yoklama 1 dk arayla 3 kez yinelenir |
  | Çalışma sayfasında sarı uyarı | "SS:DD kaynak yoklanamadı, durumu bilinmiyor; son başarılı yoklamaya göre (son güncelleme GG.AA SS:DD) beklemeye devam ediliyor" | Bekleme sırasında tek yoklama başarısız oldu; bekleme son başarılı yoklamanın sonucuyla sürüyor |
  | Çalışma sayfasında sarı uyarı | "kaynağın güncellemesi denetlenemedi; yine de toplanıyor, günü tutmayan satırları toplayıcı ayıklar (4 yoklama (4 başarısız), 3 dk beklendi)" | İlk yoklama ve 3 yinelemesi başarısız oldu (ağ ya da sunucu hatası, JSON olmayan ya da ürünsüz yanıt); toplama beklemeden yapıldı |
  | Çalışma sayfasında sarı uyarı | "kaynak 14:00'e kadar yenilenmedi; bu çalışmada market adımı atlandı, sonraki tetikleyiciler beklemeden birer kez bakar (kaynağın son güncellemesi GG.AA SS:DD; N yoklama, M dk beklendi)" (son yoklama başarısızsa "; son yoklama başarısız", başarısız yoklama varsa "N yoklama (k başarısız)") | O çalışmada market adımı atlandı, deneme sayılmadı; EPDK eksikse çalışma onunla sürdü. Kaynak o gün hiç yenilenmezse ertesi sabah Mac "Dün (<gün>) market fiyatları toplanmadı" bildirir |
  | Çalışma sayfasında kırmızı hata | "kaynağın yanıtında güncelleme zamanı okunamadı (…); API'nin yanıt biçimi değişmiş olabilir, tazelik koruması kör. Beklenmeden toplanıyor (…)" | Yanıtta ürün var ama `indexTime` okunamıyor ya da yanıtın yapısı değişti: [madde 2](#engelleme) |
  | Özet sayfası | "Kaynak: kaynak bugün güncellendi (son indeks saati SS:DD; N yoklama, M dk beklendi)" | Olağan; toplama başladı |
  | "Fiyatları topla" adımı (WARNING) | "[şehir] kaynak toplama sürerken yenilendi: K sorgudaki N satır önceki günün (M satır kayıt gününün); bu sorgular yeniden soruluyor" | Olağan: güncelleme toplama sırasında geldi, eski çıkan sorgular hemen yeniden soruluyor |
  | "Fiyatları topla" adımı (WARNING) | "[şehir] yeniden sorma: a/K sorgu yeniden soruldu; önceki günün satırları N -> n" (yarıdan çoğu eski kaldıysa sonuna "; çoğu hâlâ eski, çıkarılacak") | Yeniden sormanın sonucu; kalan n eski satır bir sonraki satırdaki gibi çıkarılır |
  | "Fiyatları topla" adımı (ERROR) | "[şehir] 'sorgu' yeniden sorulamadı: …" | O sorgunun eski satırları kaldı ve çıkarılır; 3 tanesi art arda olursa toplama durur ([madde 2](#engelleme)) |
  | "Fiyatları topla" adımı (WARNING) | "[şehir] N satır (%x) başka günün fiyatı (indeks günü …, kayıt günü …); çıkarıldı" | Şehir bu satırlar olmadan kaydedildi; dosya var olduğu için o gün yeniden toplanmaz |
  | "Fiyatları topla" adımı ve hata e-postası (ERROR) | "[şehir] kaynak yenilenmemiş (indeks günü …, kayıt günü …): N satırın hiçbiri kayıt gününün değil; şehir kaydedilmedi, bu deneme başarısız sayıldı" | Şehir kaydedilmedi; deneme sayıldı (günde en çok 3, aralarında en az 2 saat) |
  | "Fiyatları topla" adımı ve hata e-postası (ERROR) | "[şehir] kaynak henüz yenilenmemiş; kalan şehirler (a, b) bu denemede toplanmadı (onlar da önceki günün fiyatını alırdı) ve başarısız sayıldı" | Bir önceki satırla birlikte gelir: sırası gelmemiş şehirlere istek atılmadı, hepsi `durum.json`'da `basarisiz` |
  | "Fiyatları topla" adımı (WARNING) | "[şehir] N satırda indeks zamanı yok ya da okunamadı; tutuldu" | Günü denetlenemeyen satırlar tutulur; tek tük olursa sorun değildir. Bütün satırlarda olursa ERROR ve [madde 2](#engelleme) |
  | Hata e-postası ("Hataları bildir") | "Market fiyatı toplama tamamlanamadı: bazı şehirler eksik olabilir (…) ya da kaynağın indexTime alanı okunamadı (…). Ayrıntı 'Fiyatları topla' adımında." | "Fiyatları topla" 0 dışı kodla bitti; nedeni o adımın ERROR satırlarında |

- **Ne yapılır:**
  - "14:00'e kadar yenilenmedi": genellikle hiçbir şey. 14:00'ten sonra gelen her saatlik tetikleyici
    ve elle başlatma kaynağa beklemeden bir kez bakar (o yoklama başarısızsa 1 dk arayla 3 kez
    yinelenir); kaynak o gün geç güncellenirse toplar. Kaynak gün içinde hiç güncellenmezse o gün eksik
    market günüdür (K7): README'deki "Veri boşlukları" ve platformdaki "Bilinen boşluklar" (madde 1).
  - "durumu bilinmiyor" ara sıra görünüyorsa: hiçbir şey; bekleme sürer.
  - "denetlenemedi" her gün yineleniyorsa: `.venv/bin/python scripts/gunluk_karar.py --yokla` ile
    deneyin (madde 16, adım 1). Çıkış 2 ve "Kaynak yoklanamadı ya da yanıtta ürün yok" ise karar işinin
    yoklaması (`kaynak_yokla`; şube listesi olmadan tek arama) kaynak tarafında değişmiş ya da
    engellenmiş olabilir. Veri korunur (toplayıcı yeniden sorar ve süzer), ama kaynak güncellenmeden
    başlayan her deneme boşa gider ve e-posta gelir.
  - "güncelleme zamanı okunamadı" (kırmızı) ya da toplayıcının "indexTime okunamadı" hatası: API
    değişikliği, [madde 2](#engelleme).
  - "yeniden sorma" uyarıları: olağan; bir şey yapılmaz. "çoğu hâlâ eski, çıkarılacak" ya da büyük bir
    "başka günün fiyatı; çıkarıldı" oranı görülürse şehir o gün eksik ürünlerle kaydedilmiştir ve
    dosyası olduğu için o gün yeniden toplanmaz. Aynı gün tam veri istenirse şehir dosyası main'den
    silinip iş akışı `zorla` ile yeniden başlatılabilir (15.12.2026'da İstanbul için böyle yapıldı,
    K12); ham veri sildiği için yalnızca sizin kararınızla yapılır.
  - "kaynak yenilenmemiş" ve "kalan şehirler (…) bu denemede toplanmadı": deneme sayıldı; karar işi
    deneme hakkı varsa en az 2 saat sonra yeniden dener. Karar "kaynak bugün güncellendi" dedikten
    sonra geldiyse yoklamanın sorgusu (sunucunun sabit şubeleri) yeni fiyatı almış, toplayıcının
    şubeleri henüz almamış olabilir: inceleyin (hazır istem).
  - Saat sınırını değiştirmek: `config/ayarlar.yaml` → `toplama.yenilenme_son_saat` ("SS:DD",
    00:00-23:59, tırnak içinde; geçersiz değer, ör. "24:00" ya da saniyeli "14:00:00", uyarıyla 14:00
    olur) ve `toplama.yenilenme_aralik_dk` (1-60 arası tam sayı; geçersizse uyarıyla 15). Bekleme
    başlangıçtan en çok 330 dakika sürer (karar işinin zaman sınırı 340 dakika,
    `.github/workflows/gunluk.yml`).
  - Geçmiş günler düzeltilemez; kaynak geçmiş fiyat vermez.
- **Denetim:** `indeks_zamani` günü kayıt gününden farklı satırlar. Beklenen sonuç **boş tablodur**
  (15.12.2026'da 18.11 İstanbul'daki 2.223 eski satır çıkarıldı, 02.12 ve 10.12 kayıtları 01.12 ve
  09.12'ye taşındı, 15.12 İstanbul yeniden toplandı). Bir satır çıkarsa toplayıcının süzgeci çalışmıyor
  demektir; sorgu hata verirse bir kayıtta `indeks_zamani` biçimi değişmiştir ([madde 2](#engelleme)).
  ```bash
  .venv/bin/python -c "import duckdb; print(duckdb.sql(\"select tarih, konum, count(*) n, min(indeks_zamani) ilk from read_parquet('data/ham/marketfiyati/tarih=*/*.parquet', union_by_name=true, hive_partitioning=false) where strftime(strptime(indeks_zamani,'%d.%m.%Y %H:%M'),'%Y-%m-%d') <> tarih group by all order by 1\"))"
  ```
- **Hazır istem:**
  > Web TÜFE: GitHub'daki <kimlik> numaralı çalışmada kaynak yenilenmedi uyarısı/hatası var. Karar
  > adımının çıktısını ve özetindeki "Kaynak:" satırını, "Fiyatları topla" adımının şehir satırlarını
  > (yeniden sorma ve "başka günün fiyatı" satırları dahil) ve o günün durum.json'unu göster; ne
  > olduğunu ve bugün market fiyatı alınıp alınamayacağını söyle. Ham veride indeks_zamani günü
  > tarih'ten farklı satır var mı, say. Hiçbir dosyayı değiştirme.

<a id="elle-toplama"></a>

### 16. GitHub uzun süre çalışmazsa elle toplama

Market fiyatının kaçan günü sonradan toplanamaz. GitHub Actions bir günden uzun süre çalışmazsa
(GitHub kesintisi, iş akışı kapalı ve açılamıyor, hesap sorunu) o günün fiyatları Mac'te toplanır ve
**yalnızca ham veri** (`data/ham/marketfiyati`, `data/ham/epdk`) GitHub'a gönderilir; endeksi GitHub
dönünce ilk çalışma hesaplar (platform o zamana kadar eski endeksi gösterir).

- `scripts/gunluk.sh` kullanılmaz: commit/push etmez, EPDK toplamaz, kaynağı beklemez ve izlenen
  `data/cikti` dosyalarını yeniden yazar.
- Bu adımlar yalnızca `git push` çalışırken asıl kopyada yapılır. Gönderim de mümkün değilse asıl
  kopyada toplamayın: yerelde kalan commit ya da GitHub'ın sonradan ekleyeceği aynı gün dosyaları Mac
  görevlerinin `git pull --ff-only`'sini durdurur. O durumda aynı adımları ayrı bir kopyada
  ([Yerel denemeler](#yerel-denemeler); orada `webtufe` yerine
  `~/web-tufe/.venv/bin/python -m webtufe.cli`) çalıştırın ve GitHub dönünce oradan gönderin.
- Actions'ta süren bir çalışma olmamalı (`gh run list --workflow gunluk.yml -L 3`); ikisi aynı günü
  toplarsa gönderimleri çakışır.

1. **Kaynak bugün güncellendi mi?** Karar işinin yoklamasını bir kez yapar (toplayıcının uç noktası ve
   açık kimliği; tek istek, yinelemez; GitHub jetonu gerekmez):
   ```bash
   cd ~/web-tufe
   .venv/bin/python scripts/gunluk_karar.py --yokla; echo "çıkış: $?"
   ```
   Betik yalnızca standart kütüphaneyle de çalışır (`python3 scripts/gunluk_karar.py --yokla`);
   `.venv` sertifika paketini (certifi) de içerdiği için burada o kullanılır.
   Çıktı "Kaynağın son indeks saati: GG.AA.YYYY SS:DD (İstanbul)" ve "Bugün (GG.AA.YYYY): güncellendi"
   ya da "… henüz güncellenmedi". Çıkış kodu:
   - **0** bugün güncellendi: toplayabilirsiniz. Bu yalnızca yoklamanın sorgusunun (şube listesi
     olmadan, sunucunun sabit şubeleri) yeni fiyatı aldığını gösterir; başka sorgular ~1 saate kadar
     eski fiyat görebilir, toplayıcı onları hemen yeniden sorar.
   - **1** henüz güncellenmedi: 15 dakika sonra yeniden bakın.
   - **2** hata ya da bilinmiyor: "Kaynak yoklanamadı ya da yanıtta ürün yok (ayrıntı yukarıda); durum
     bilinmiyor." (birkaç dakika sonra yineleyin), "Kaynağın yanıtında güncelleme zamanı okunamadı: …"
     (API değişmiş olabilir, [madde 2](#engelleme)) ya da "config okunamadı: …".

   Kaynak güncellenmeden başlayan toplamada ilk şehrin bütün satırları eski çıkar: o şehir
   kaydedilmez, kalan şehirler sorulmaz, komut 1 koduyla biter ve deneme sayılır.
2. **Topla ve gönder:**
   ```bash
   cd ~/web-tufe && scripts/git_guncelle.sh       # önce GitHub'daki son durum
   GUN=$(TZ=Europe/Istanbul date +%F)
   .venv/bin/webtufe topla --tarih "$GUN"          # yalnızca data/ham/marketfiyati/tarih=$GUN/ (~1,5 saat)
   .venv/bin/webtufe akaryakit --tarih "$GUN"      # data/ham/epdk/; ayrıca data/cikti/akaryakit'i yazar
   git checkout -- data/cikti                      # çıkarımı geri al; GitHub dönünce yeniden üretir
   KILIT="${TMPDIR:-/tmp}/webtufe-git.kilit"       # Mac görevleriyle ortak kilit (scripts/git_guncelle.sh)
   until mkdir "$KILIT" 2>/dev/null; do            # 10 dk'dan eski kilit yarıda kalmıştır, kaldırılır
     find "$KILIT" -maxdepth 0 -mmin +10 -exec rmdir {} \; 2>/dev/null; sleep 5; done
   git add data/ham/marketfiyati data/ham/epdk
   git commit -m "Veri: $GUN (elle)" -- data/ham/marketfiyati data/ham/epdk \
     && git pull --rebase --autostash origin main && git push origin HEAD:main
   rmdir "$KILIT"
   git status --short                              # data/ham/marketfiyati ve data/ham/epdk satırı kalmamalı
   ```
   - `topla` var olan şehir dosyalarını atlar; eksik kalan şehir için 2. adım yeniden çalıştırılabilir.
     `akaryakit` aynı gün yeniden çalıştırılınca yalnızca eksik illeri sorar; il akaryakıt fiyatı
     yalnızca bugün için alınır.
   - `git status --short`'ta `data/ham/ibb_trafik` ya da `data/ham/epias` görünebilir: Mac görevinin
     henüz gönderemediği ham veridir, dokunmayın. (`git checkout -- data/cikti` görevin bekleyen
     mobilite ve elektrik çıktılarını da geri alır; görev onları bir sonraki çalışmada yeniden üretir.)
   - Gönderim başarısız olursa: yarım kalan rebase varsa `git rebase --abort`, birkaç dakika sonra
     kilitle `git pull --rebase --autostash origin main && git push origin HEAD:main` yeniden. Aynı gün
     gönderilemezse hazır istemi kullanın; gönderilmemiş commit trafik/elektrik gönderimini de durdurur.
- **Hazır istem:**
  > Web TÜFE: GitHub Actions <tarihten> beri çalışmıyor. docs/ISLETIM.md madde 16'ya göre bugünün
  > market ve EPDK fiyatlarını asıl kopyada toplamama yardım et: önce kaynağın bugün güncellendiğini
  > denetle, sonra yalnızca data/ham'a yazan komutları çalıştır, data/cikti'yi geri al ve yalnızca
  > data/ham/marketfiyati ile data/ham/epdk'yı ortak git kilidiyle commit'leyip gönder. Commit'ten önce
  > `git status` çıktısını göster. Gönderim çalışmıyorsa asıl kopyada hiçbir şey toplama, ne
  > yapacağımı söyle.

<a id="yerel-denemeler"></a>

## Yerel denemeler

Mac görevleri asıl kopyayı (`~/web-tufe`) `git pull --ff-only` ile günceller. Depoda izlenen dosyaları
yazan komutlar orada çalıştırılırsa kalan değişiklikler bu çekmeyi durdurur: platform güncellenmez,
trafik ve elektrik gönderilmez. Bu komutlar ve yazdıkları:

| Komut | Yazdığı izlenen dosyalar |
|---|---|
| `webtufe hesapla` | `data/cikti/` (`gunluk.parquet`, `aylik.csv`, `gunluk_ozet.csv`, `madde_gunluk_gozlem.csv`) |
| `webtufe mansetler` | `data/cikti/mansetler_gercek.csv` |
| `webtufe esle` | `data/cikti/eslesme_marketfiyati.csv`, `eslesmeyen_kategoriler_marketfiyati.csv` |
| `webtufe sepet` | `data/referans/sepet_<yıl>.csv` |
| `webtufe topla` | `data/ham/marketfiyati/` (yalnızca madde 16'daki adımlarla) |
| `webtufe akaryakit` | `data/ham/epdk/` (yalnızca madde 16'daki adımlarla); bütün illerle (`--il` olmadan) ayrıca `data/cikti/akaryakit/` |

Asıl kopyada güvenle çalışanlar: `webtufe bakim`, `rapor`, `sepet-karsilastir` ve
`scripts/gunluk_karar.py --yokla` (yalnızca okur), `webtufe pano` ve `pano/test/platform_olustur.py`
(depoya girmeyen dosyalar yazar).

**Ayrı kopyada (önerilen).** Git worktree aynı depoyu ikinci bir klasörde açar:

```bash
cd ~/web-tufe && scripts/git_guncelle.sh
git worktree add --detach ../web-tufe-deneme main
cd ../web-tufe-deneme
~/web-tufe/.venv/bin/python -m webtufe.cli hesapla     # bu kopyanın kodu ve verisiyle
~/web-tufe/.venv/bin/python -m pytest -q
cd ~/web-tufe && git worktree remove --force ../web-tufe-deneme
```

Ayrı kopyada `.venv/bin/webtufe` **kullanılmaz**: o komut asıl kopyadaki kodu ve `data/`'yı kullanır.
`~/web-tufe/.venv/bin/python -m webtufe.cli` ise bulunduğunuz klasördeki kodu ve veriyi kullanır
(kopyanın kökünden çalıştırın).

**Asıl kopyada denediyseniz** hemen geri alın:

```bash
git checkout -- data/cikti data/referans && git clean -fd -- data/referans
git checkout -- data/ham/epdk && git clean -fd -- data/ham/epdk     # akaryakit çalıştırdıysanız
git status --short    # yalnızca Mac görevinin data/ham/ibb_trafik ve data/ham/epias dosyaları kalabilir
```

Bu, Mac görevinin henüz gönderemediği mobilite ve elektrik çıktılarını da geri alır; görev onları
bir sonraki çalışmasında ham veriden yeniden üretir. `topla` asıl kopyada yalnızca madde 16'daki
adımlarla (commit'leyip göndererek) çalıştırılır; bu yüzden burada geri alınmaz. Madde 16'yı yarıda
bıraktıysanız `data/ham/epdk` satırını çalıştırmadan önce o adımları tamamlayın.

<a id="mac-kurulumu"></a>

## Mac kurulumu

Yeni bir Mac'te ya da sıfırdan kurulumda, sırasıyla:

1. **Depo ve Python ortamı** (asıl kopya; git worktree'den tetikleyici kurulmaz):
   ```bash
   git clone https://github.com/javahasan/web-tufe.git ~/web-tufe && cd ~/web-tufe
   python3.14 -m venv .venv && .venv/bin/pip install -c constraints.txt -e ".[dev]"
   .venv/bin/python -m pytest -q
   ```
2. **GitHub oturumu** (tetikleyici ve trafik/elektrik gönderimi için): gh'yi kurun (ör. Homebrew ile
   `brew install gh`), sonra `gh auth login` (GitHub.com, HTTPS, git için kimlik bilgisi: evet,
   tarayıcıyla) ve `gh auth status`. Tetikleyici gh'yi launchd'nin PATH'inde bulamazsa
   `~/.local/bin`, `/opt/homebrew/bin` ve `/usr/local/bin` altında arar.
3. **EPİAŞ hesabı** (elektrik toplaması için; hesap EPİAŞ Şeffaflık Platformu'nda açılır):
   ```bash
   security add-generic-password -s webtufe-epias -a <EPİAŞ kullanıcı adı> -w   # şifreyi sorar
   .venv/bin/webtufe elektrik topla
   ```
   Alternatif olarak `EPIAS_KULLANICI` ve `EPIAS_SIFRE` ortam değişkenleri okunur. Şifre depoya, bir
   `.env` dosyasına ya da görev metnine yazılmaz.
4. **Mac tetikleyicisi:**
   ```bash
   scripts/tetikle_kur.sh            # kurar ya da günceller; kurulumda bir kez hemen çalışır
   scripts/tetikle_kur.sh goster     # kurulacak plist'i yalnızca ekrana yazar
   scripts/tetikle_kur.sh kaldir     # görevi durdurur ve plist'i siler
   launchctl print gui/$(id -u)/local.webtufe.tetikle | grep -E 'state|runs|last exit code'
   ```
   Betik `scripts/launchd/local.webtufe.tetikle.plist.ornek` şablonundaki yer tutucuya deponun yolunu
   yazar ve `~/Library/LaunchAgents/local.webtufe.tetikle.plist` olarak kurar. Görev her sabah 09:05'te
   (Mac uykudaysa uyanınca) ve oturum açılınca çalışır. macOS ilk bildirimde Betik Düzenleyicisi için
   izin isteyebilir.
5. **Claude uygulaması ve zamanlanmış görevler:**
   - `webtufe-pano-mansetleri-2`: her gün 11:30 ve 15:30. Son veriyi çeker, trafik ve elektriği
     toplayıp gönderir, platform dosyalarını üretip yükler, `veri/guncel` belgesini yazar.
   - `webtufe-haftalik-gorunum-2`: pazartesi 12:30 (yetişmezse salı). Haftalık raporu yazıp
     platformun `haftalik/<YYYY-Www>` belgesine kaydeder.

   Görev metinleri depoda değildir; Claude uygulamasının zamanlanmış görevler klasöründedir
   (`~/.claude/scheduled-tasks/<görev adı>/SKILL.md`) ve bu Mac'e özgü yollar içerir. Görevler,
   oluşturuldukları oturumun çalışma klasöründe çalışır. Yükleme için kullanılan hazırlık klasörü de o
   çalışma klasörünün içindedir, yani depo dışındadır (Claude'un yükleme aracı yalnızca oturum
   klasöründeki dosyaları kabul ediyor); yolu günlük görevin metninde yazılıdır. Çalışma klasörü
   taşınır ya da silinirse yükleme durur: görevin metni ve hazırlık klasörü birlikte güncellenir.
6. **EVDS bağlayıcısı:** claude.ai hesabına TCMB EVDS bağlayıcısını ekleyin (madde 6) ve zamanlanmış
   görev oturumlarında da açık olduğunu doğrulayın.
7. **Koşullar:** görevler ve tetikleyici yalnızca Mac açıkken ve kullanıcı oturumu açıkken çalışır.
   FileVault açıkken yeniden başlatmadan sonra oturum açılana kadar hiçbir şey çalışmaz.
   Eski yerel toplama işi (`local.webtufe.gunluk`) kapalı kalmalıdır (bkz. `scripts/gunluk.sh`).
