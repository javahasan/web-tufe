"""Günlük iş akışının "bugün toplama yapılsın mı?" kararı (.github/workflows/gunluk.yml, karar işi).

GitHub zamanlanmış işleri saatlerce geciktiriyor: 09:17 için kurulan tek tetikleyici Kasım-Aralık
2026'da 1,5-20 saat geç başladı. 01.12 ve 09.12'nin çalışmaları gece yarısından sonra, kaynak o günün
güncellemesini yapmadan başladı: kaynağın 01.12 ve 09.12 fiyatları 02.12 ve 10.12 klasörlerine yazıldı
(15.12.2026'da doğru günlere taşındı), kaynağın 02.12 ve 10.12 fiyatları hiç alınamadı. Bu yüzden iş
akışı her saat tetiklenir ve bu betik karar verir:

- İstanbul saatiyle bugünün tüm şehirleri depoda varsa ve EPDK il verisi tamamsa çalışmaz.
- Zamanlanmış tetikleyici 09:00'dan önce gelirse çalışmaz (gece toplanan fiyat sabahkiyle aynı gün
  sayılmasın; 09:00 eski Mac görevinin saati, GitHub planı 09:17'ydi).
- Daha önce başlamış ya da kuyrukta bekleyen başka bir çalışma varsa çalışmaz (o toplayacak; ikisi
  aynı anda toplamasın). TAKILMIS_SAAT'ten uzun süredir "sürüyor" görünen çalışma takılmış sayılır,
  beklenmez.
- Elle başlatmada saat sınırı yoktur; "zorla" seçilirse ya da erişim testi istenirse her zaman çalışır.
- config/ayarlar.yaml'da toplama.izinler.marketfiyati true değilse market adımı hiç çalışmaz (kapalı
  kaynak her saat başarısız bir çalışma ve e-posta üretmesin); EPDK sürer.

Bugünün klasöründe bazı şehirler eksikse çalışır: `webtufe topla` var olan şehir dosyalarını atlar,
yalnızca eksikleri toplar. Bir gün için en çok PAZAR_AZAMI_DENEME market denemesi yapılır, iki deneme
arasında en az PAZAR_ARALIK_SAAT saat olur (marketfiyati durum.json); kısa bir kesinti bütün hakları
yemesin. EPDK akaryakıt/LPG il verisinde bugün eksik il kaldıysa da çalışır; `webtufe akaryakit`
yalnızca eksik illeri sorar, en çok EPDK_AZAMI_DENEME çalışma (epdk durum.json). Yalnızca EPDK için
başlayan çalışmada market adımı atlanır (GITHUB_OUTPUT "pazar=false"). Sınırlar, sürekli hata veren bir
şehir ya da il yüzünden gün boyu her saat çalışılmasın diye.

Kaynağın güncellemesini bekleme (yalnızca GitHub'da, KARAR_BEKLE=1 iken; Mac tetikleyicisi bu betiği
KARAR_BEKLE olmadan çalıştırır: hiç beklemez, kaynağa istek atmaz). marketfiyati fiyatları günde bir kez
toplu bir güncellemeyle yeniler (Aralık 2026'da güncelleme 08:16-11:20 arasında başladı); ondan önce toplanan
fiyat bir önceki günündür. Market adımı çalışacaksa (mod "tam", eksik şehir var) kaynağa tek bir arama
isteği atılır ve sunulan fiyatların indexTime'ından kaynağın son güncellemesi okunur:
- güncelleme bugünse toplanır (en son indeks saatinden GUNCELLEME_PAYI_DK geçmediyse o süre dolana dek
  beklenir; aşağıdaki nota bakın);
- değilse yenilenme_aralik_dk dakikada bir yeniden bakılır, en geç yenilenme_son_saat'e kadar
  (config/ayarlar.yaml; işin zaman sınırı yüzünden başlangıçtan en çok AZAMI_BEKLEME_DK). O saate kadar
  güncellenmezse bu çalışmada market adımı atlanır (deneme sayılmaz); EPDK gerekiyorsa yine çalışılır.
  O saatten sonra gelen tetikleyiciler beklemeden birer kez bakar; kaynak o gün hiç güncellenmezse o gün
  market fiyatı eksik kalır;
- yoklama başarısızsa (ağ hatası, boş yanıt): daha önce başarılı bir yoklama "güncellenmedi" dediyse
  durum "bilinmiyor" sayılır, uyarı yazılır ve son başarılı yoklamaya göre sınıra dek beklenmeye devam
  edilir. Hiç başarılı yoklama yoksa ilk yoklama ILK_YOKLAMA_TEKRAR kez, birer dakika arayla yinelenir;
  yine olmazsa beklenmeden toplanır (uyarı);
- yanıtta ürün var ama hiçbirinin indexTime'ı okunamıyorsa (ya da yanıtın yapısı beklenenden farklıysa)
  API'nin yanıt biçimi değişmiştir, bu koruma kördür: "::error::" yazılır ve beklenmeden toplanır
  (toplayıcı da aynı durumda hata verir, e-posta gelir).
Not: yeni fiyatlar indeks saatinden 40-60 dk sonra ve toplama sürerken de sunulmaya başlayabiliyor
(15.12.2026: indeks saati 08:17-08:27, 09:08'de başlayan İstanbul toplamasının ilk 64/244 sorgusu 14.12'nin
fiyatını aldı). Yani yoklamanın "bugün" demesi her sorgunun yeni fiyatı aldığını göstermez ve 20 dakikalık
pay da bunu güvenceye almaz. Doğruluğu toplayıcı sağlar (webtufe/toplayicilar/marketfiyati.py): önceki
günün satırını içeren sorgular hemen bir kez yeniden sorulur, kalan eski satırlar kaydedilmez, bir şehrin
bütün satırları eskiyse o denemede sonraki şehirler toplanmaz. Yeniden sorma art arda başarısız olursa
(sunucu erişimi kesiyor olabilir) şehrin o ana dek toplanan satırları kaydedilir, sonraki şehirler
sorulmaz ve komut hata verir. Bu bekleme yalnızca boşa geçen denemeleri azaltır.

Elle yoklama: `.venv/bin/python scripts/gunluk_karar.py --yokla` kaynağa tek istek atar (GitHub jetonu
gerekmez; sertifika deposu olan herhangi bir Python 3 de olur, GitHub'daki python3 gibi),
son indeks saatini ve bugün (İstanbul) olup olmadığını yazar. Çıkış kodu: 0 bugün güncellendi,
1 güncellenmedi, 2 hata ya da bilinmiyor (ağ hatası, boş yanıt, okunamayan indexTime ya da yanıt yapısı,
okunamayan config, beklenmeyen hata).

Karar verilen gün GITHUB_OUTPUT'a "tarih" olarak da yazılır; toplama adımları bu tarihi kullanır.
Böylece gece yarısını geçen bir çalışma veriyi ertesi güne yazmaz (akaryakıt il servisi yalnızca o anki
fiyatı verdiği için o durumda akaryakıt anlık görüntüsü hiç alınmaz).

Yalnızca standart kütüphane kullanır (iş akışında Python paketleri kurulmadan çalışır). Depo durumu
GitHub API'sinden okunur: eylem başladığında kopyalanan commit eski olabilir, API main'in o anki halini
verir. Kararı GITHUB_OUTPUT'a "calis=true|false", "pazar=true|false" ve "tarih=YYYY-AA-GG" olarak
yazar; nedenini ekrana ve çalışmanın özet sayfasına (GITHUB_STEP_SUMMARY) basar.
"""

from __future__ import annotations

import json
import os
import re
import ssl
import sys
import time
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Callable, Mapping
from zoneinfo import ZoneInfo

TR = ZoneInfo("Europe/Istanbul")
KOK = Path(__file__).resolve().parent.parent
ILK_SAAT = 9
PAZAR_AZAMI_DENEME = 3
PAZAR_ARALIK_SAAT = 2
EPDK_AZAMI_DENEME = 4
EPDK_TURLERI = ("akaryakit", "lpg")
# Bundan uzun süredir "sürüyor" görünen çalışma takılmış sayılır. Karar işi kaynağı beklerken de
# çalışma "sürüyor" görünür: bekleme en geç 14:00'te biter (09:41'de başlayan için ~4,5 saat), ardından
# toplama ~1,5-2 saat. Sınır aşılsa da zarar küçük: toplama işleri aynı concurrency grubunda sıraya girer.
TAKILMIS_SAAT = 8

# Kaynak yoklaması: toplayıcının (webtufe/toplayicilar/marketfiyati.py) uç noktası ve açık kimliği
MARKET_API = "https://api.marketfiyati.org.tr/api/v2/search"
KIMLIK = "webtufe/0.1 (fiyat endeksi arastirmasi)"
YOKLAMA_BOYUTU = 10
YOKLAMA_ZAMAN_ASIMI = 30
# İndeks ~10 dk'da kurulur; en son görülen indeks saatinden bu kadar sonra bitmiş sayılır. Yeni fiyatlar
# indeks saatinden 40-60 dk sonra sunulmaya başladığı için pay pratikte hiç beklemeye yol açmaz; zararsız
# diye duruyor. Doğruluğu toplayıcının satır denetimi ve yeniden sorması sağlar (modül açıklaması).
GUNCELLEME_PAYI_DK = 20
VARSAYILAN_SON_SAAT = "14:00"
VARSAYILAN_ARALIK_DK = 15
ARALIK_SINIRLARI = (1, 60)
# Bekleme döngüsünde kaynağa bundan sık bakılmaz (son saate yaklaşırken kısalan beklemeler de)
ASGARI_UYKU_SN = 60
# Hiç başarılı yoklama yokken ilk yoklama bu kadar kez, bu aralıkla yinelenir
ILK_YOKLAMA_TEKRAR = 3
ILK_YOKLAMA_ARASI_SN = 60
# Karar işinin zaman sınırı 340 dk (.github/workflows/gunluk.yml); bekleme ondan önce bitmeli
AZAMI_BEKLEME_DK = 330


def epdk_eksik(durumlar: dict[str, dict | None]) -> list[str]:
    """Bugün eksik ili kalan ve deneme hakkı bitmemiş EPDK ürünleri. durum.json yoksa o gün hiç
    denenmemiş sayılır (toplayıcı durum.json'u her denemenin başında yazar)."""
    eksik = []
    for tur in EPDK_TURLERI:
        d = durumlar.get(tur)
        if d is None or (d.get("basarisiz") and int(d.get("deneme", 0)) < EPDK_AZAMI_DENEME):
            eksik.append(tur)
    return eksik


def engelleyenler(calismalar: list[dict], bu_calisma: int, simdi: datetime) -> list[int]:
    """Bu çalışmadan önce oluşturulmuş, süren ya da kuyrukta bekleyen çalışmalar (takılmışlar hariç)."""
    sinir = simdi - timedelta(hours=TAKILMIS_SAAT)
    sonuc = []
    for r in calismalar:
        if r["id"] >= bu_calisma:
            continue
        bas = r.get("run_started_at") or r.get("created_at")
        if bas and datetime.fromisoformat(bas.replace("Z", "+00:00")) < sinir:
            print(f"Uyarı: {r['id']} kimlikli çalışma {bas}'den beri sürüyor görünüyor; takılmış sayıldı, "
                  "GitHub'da iptal edilmeli.", file=sys.stderr)
            continue
        sonuc.append(r["id"])
    return sorted(set(sonuc))


def pazar_gerekli(eksik: list[str], simdi: datetime, pazar_deneme: int = 0,
                  pazar_son: datetime | None = None, izin: bool = True) -> tuple[bool, str]:
    """Bu çalışmada market toplaması yapılsın mı? pazar_son: son market denemesinin zamanı (durum.json);
    izin: config'teki toplama.izinler.marketfiyati."""
    if not eksik:
        return False, "market fiyatları tamam"
    if not izin:
        return False, ("market toplaması kapalı (config/ayarlar.yaml: toplama.izinler.marketfiyati true değil; "
                       "bkz. docs/KARARLAR.md)")
    if pazar_deneme >= PAZAR_AZAMI_DENEME:
        return False, f"eksik şehirler ({', '.join(eksik)}) {pazar_deneme} kez denendi; bugün yeniden denenmeyecek"
    if pazar_deneme and pazar_son and simdi - pazar_son < timedelta(hours=PAZAR_ARALIK_SAAT):
        sonra = pazar_son + timedelta(hours=PAZAR_ARALIK_SAAT)
        return False, (f"eksik şehirler ({', '.join(eksik)}) en son {pazar_son.astimezone(TR):%H:%M}'de denendi; "
                       f"yeniden deneme {sonra.astimezone(TR):%H:%M}'den sonra")
    return True, f"eksik şehirler toplanacak: {', '.join(eksik)}"


def karar(olay: str, simdi: datetime, toplanan: set[str], beklenen: list[str], eski_calisan: list[int],
          mod: str = "tam", zorla: bool = False, epdk: list[str] | None = None,
          pazar_deneme: int = 0, pazar_son: datetime | None = None, izin: bool = True) -> tuple[bool, str]:
    """olay: "schedule" | "workflow_dispatch"; simdi: İstanbul saati; toplanan: bugünün klasöründeki
    şehirler; beklenen: ayarlardaki şehirler; eski_calisan: engelleyen çalışmaların kimlikleri;
    epdk: bugün eksik ili kalan EPDK ürünleri (epdk_eksik); pazar_deneme / pazar_son: bugün market
    toplamasının kaç kez denendiği ve en son ne zaman (marketfiyati durum.json); izin: market
    toplaması açık mı (config)."""
    if olay == "workflow_dispatch" and mod == "erisim_testi":
        return True, "erişim testi istendi"
    if olay == "workflow_dispatch" and zorla:
        return True, "elle başlatıldı, zorla seçildi"
    if eski_calisan:
        return False, f"daha önce başlamış çalışma sürüyor ({', '.join(map(str, eski_calisan))}); o toplayacak"
    eksik = [k for k in beklenen if k not in toplanan]
    pazar, pazar_neden = pazar_gerekli(eksik, simdi, pazar_deneme, pazar_son, izin)
    if not pazar and not epdk:
        if eksik:
            return False, f"{simdi:%Y-%m-%d} {pazar_neden}"
        return False, f"{simdi:%Y-%m-%d} zaten toplanmış ({len(beklenen)} şehir, akaryakıt)"
    if olay == "schedule" and simdi.hour < ILK_SAAT:
        return False, f"saat {simdi:%H:%M}; zamanlanmış toplama {ILK_SAAT:02d}:00'dan önce başlamaz"
    if not pazar:
        return True, f"{simdi:%Y-%m-%d} {pazar_neden}; EPDK eksik iller toplanacak: {', '.join(epdk)}"
    if toplanan:
        return True, f"{simdi:%Y-%m-%d} için {pazar_neden}"
    return True, f"{simdi:%Y-%m-%d} henüz toplanmamış"


def pazar_adimi(olay: str, mod: str, zorla: bool, toplanan: set[str], beklenen: list[str], simdi: datetime,
                pazar_deneme: int = 0, pazar_son: datetime | None = None, izin: bool = True) -> bool:
    """Karar "çalış" ise market adımı da çalışsın mı? Elle "zorla" seçildiyse her zaman (toplanmış
    şehirler yine atlanır); market toplaması kapalıysa hiçbir zaman."""
    if not izin:
        return False
    if olay == "workflow_dispatch" and (zorla or mod == "erisim_testi"):
        return True
    return pazar_gerekli([k for k in beklenen if k not in toplanan], simdi, pazar_deneme, pazar_son)[0]


# --- config okuma: Actions'ın sistem Python'unda yaml olmayabilir; yoksa düzenli ifadeyle okunur ---

def _yaml():
    try:
        import yaml
        return yaml
    except ImportError:
        return None


def _blok(metin: str, anahtar: str) -> str:
    """yaml yokken: "anahtar:" satırının altındaki, ondan daha içeriden başlayan (ve boş/yorum) satırlar."""
    m = re.search(rf"^([ \t]*){anahtar}:[ \t]*(?:#.*)?\n((?:(?:\1[ \t]+\S.*|[ \t]*(?:#.*)?)\n)*)", metin, re.M)
    return m.group(2) if m else ""


def konumlar_oku(metin: str) -> list[dict]:
    """config/ayarlar.yaml'daki toplama.konumlar: [{ad, enlem, boylam}] (yorum satırları hariç)."""
    if yaml := _yaml():
        return [dict(k) for k in yaml.safe_load(metin)["toplama"]["konumlar"]]
    blok = re.search(r"^\s*konumlar:\s*\n((?:[ \t]*(?:-.*|#.*)?\n)+)", metin, re.M)
    sonuc = []
    for satir in re.findall(r"^[ \t]*-[ \t]*(\{.*)$", blok.group(1), re.M) if blok else []:
        if ad := re.match(r"\{\s*ad:\s*([\w-]+)", satir):
            konum = {"ad": ad.group(1)}
            for alan in ("enlem", "boylam"):
                if m := re.search(rf"\b{alan}:\s*(-?[\d.]+)", satir):
                    konum[alan] = float(m.group(1))
            sonuc.append(konum)
    return sonuc


def beklenen_konumlar(metin: str) -> list[str]:
    """config/ayarlar.yaml'daki toplama.konumlar listesinin şehir adları (Mac tetikleyicisi de kullanır)."""
    return [k["ad"] for k in konumlar_oku(metin)]


def _toplama(metin: str) -> dict | None:
    """yaml varsa toplama bölümü; yoksa None (çağıran düzenli ifadeyle okur)."""
    if yaml := _yaml():
        return yaml.safe_load(metin).get("toplama") or {}
    return None


def market_izni(metin: str) -> bool:
    """toplama.izinler.marketfiyati true mu?"""
    if (t := _toplama(metin)) is not None:
        return (t.get("izinler") or {}).get("marketfiyati") is True
    m = re.search(r"^[ \t]+marketfiyati:[ \t]*(\S+)", _blok(_blok(metin, "toplama"), "izinler"), re.M)
    return bool(m) and m.group(1).lower() == "true"


def _saat_metni(deger) -> str:
    """yenilenme_son_saat -> "SS:DD"; geçersizse uyarı ve VARSAYILAN_SON_SAAT.

    Tırnaksız 14:00'ü YAML 1.1 altmışlık sayı (840) okur: tam sayı gün içindeki dakika (0-1439) olarak
    kabul edilir. Tırnaksız 24:00 / 25:00 (1440 / 1500) ve saniyeli 14:00:00 (14*3600 = 50400) bu
    aralığın dışında kalır; denetlenmezse kaynagi_bekle ValueError ile düşer. Saniyeli biçim hiç kabul
    edilmez: tam sayıdan 12:30:00 (45000) ile 750:00'ı ayırmak mümkün değil. yaml'sız okuma aynı sayıları
    üretir (_yaml_skaler), iki okuma aynı sonucu verir."""
    if isinstance(deger, int) and not isinstance(deger, bool):
        if 0 <= deger < 24 * 60:
            return f"{deger // 60:02d}:{deger % 60:02d}"
    elif m := re.fullmatch(r"\s*(\d{1,2}):(\d{2})\s*", str(deger)):
        if int(m.group(1)) <= 23 and int(m.group(2)) <= 59:
            return f"{int(m.group(1)):02d}:{m.group(2)}"
    print(f"Uyarı: yenilenme_son_saat geçersiz ({deger!r}; 00:00-23:59 arası \"SS:DD\", tırnak içinde); "
          f"{VARSAYILAN_SON_SAAT} kullanılıyor.", file=sys.stderr)
    return VARSAYILAN_SON_SAAT


def _aralik_dk(deger) -> int:
    """yenilenme_aralik_dk: ARALIK_SINIRLARI içinde tam sayı; değilse (boş, negatif, ondalıklı, metin)
    uyarı ve VARSAYILAN_ARALIK_DK. Sıfır ya da çok büyük değer kaynağı yoklamayı anlamsızlaştırır."""
    if isinstance(deger, str) and re.fullmatch(r"\s*\d+\s*", deger):
        deger = int(deger)
    alt, ust = ARALIK_SINIRLARI
    if isinstance(deger, int) and not isinstance(deger, bool) and alt <= deger <= ust:
        return deger
    print(f"Uyarı: yenilenme_aralik_dk geçersiz ({deger!r}; {alt}-{ust} arası tam sayı olmalı); "
          f"{VARSAYILAN_ARALIK_DK} kullanılıyor.", file=sys.stderr)
    return VARSAYILAN_ARALIK_DK


def _deger(blok: str, anahtar: str) -> str | None:
    """yaml yokken: bloktaki "anahtar: değer" satırının değeri (sondaki yorum atılır, tırnaklar
    korunur: tırnaksız değeri YAML sayı okuyabilir, bkz. _yaml_skaler)."""
    m = re.search(rf"^[ \t]+{anahtar}:[ \t]*([^#\n]*?)[ \t]*(?:#.*)?$", blok, re.M)
    return m.group(1) if m else None


# PyYAML'ın (YAML 1.1) tam sayı biçimleri: ikilik, sekizlik, ondalık, altmışlık ("14:00"), onaltılık
_YAML_TAMSAYI = re.compile(r"[-+]?(?:0b[01_]+|0[0-7_]+|0|[1-9][0-9_]*(?::[0-5]?[0-9])*|0x[0-9a-fA-F_]+)")


def _yaml_skaler(metin: str) -> str | int:
    """yaml yokken tek satırlık değeri PyYAML'ın okuyacağı gibi çevirir: tırnaklı -> metin, tırnaksız tam
    sayı biçimi -> int (tırnaksız 14:00 -> 840, 24:00 -> 1440, 14:00:00 -> 50400, 010 -> 8), öteki her şey
    metin. Saat ve aralık iki okumada aynı denetimden geçsin; yoksa tırnaksız değerler farklı okunur."""
    metin = metin.strip()
    if len(metin) >= 2 and metin[0] == metin[-1] and metin[0] in "\"'":
        return metin[1:-1]
    if not _YAML_TAMSAYI.fullmatch(metin):
        return metin
    s = metin.replace("_", "")
    isaret = -1 if s[0] == "-" else 1
    s = s.lstrip("+-")
    try:
        if s[:2] in ("0b", "0x"):
            return isaret * int(s[2:], 2 if s[1] == "b" else 16)
        if len(s) > 1 and s[0] == "0":
            return isaret * int(s, 8)
        deger = 0
        for parca in s.split(":"):
            deger = deger * 60 + int(parca)
        return isaret * deger
    except ValueError:   # "0b_" gibi rakamsız biçim: metin kalsın, denetim reddeder
        return metin


def yenilenme_ayarlari(metin: str) -> tuple[str, int, float]:
    """(yenilenme_son_saat "SS:DD", yenilenme_aralik_dk, yaricap_km); yazılmamışsa varsayılanlar,
    geçersizse uyarı ve varsayılan."""
    if (t := _toplama(metin)) is not None:
        return (_saat_metni(t.get("yenilenme_son_saat", VARSAYILAN_SON_SAAT)),
                _aralik_dk(t.get("yenilenme_aralik_dk", VARSAYILAN_ARALIK_DK)), float(t.get("yaricap_km", 5)))
    blok = _blok(metin, "toplama")
    son, aralik = _deger(blok, "yenilenme_son_saat"), _deger(blok, "yenilenme_aralik_dk")
    yaricap = re.search(r"^[ \t]+yaricap_km:[ \t]*([\d.]+)", blok, re.M)
    return (VARSAYILAN_SON_SAAT if son is None else _saat_metni(_yaml_skaler(son)),
            VARSAYILAN_ARALIK_DK if aralik is None else _aralik_dk(_yaml_skaler(aralik)),
            float(yaricap.group(1)) if yaricap else 5.0)


def ilk_sorgu(metin: str) -> str | None:
    """config/eslestirme_marketfiyati.yaml'daki ilk sorgu (toplayıcının ilk araması)."""
    if yaml := _yaml():
        return next((str(k["sorgu"][0]) for k in yaml.safe_load(metin)["kurallar"] if k.get("sorgu")), None)
    m = re.search(r"^[ \t]*-[ \t]*\{.*?\bsorgu:[ \t]*\[[ \t]*([^,\]]+?)[ \t]*[,\]]", metin, re.M)
    return m.group(1).strip("\"'") if m else None


# --- kaynağın günlük güncellemesi ---

def indeks_zamani(metin) -> datetime | None:
    """Kaynağın indexTime alanı ("GG.AA.YYYY SS:DD", İstanbul saati)."""
    m = re.match(r"\s*(\d{2})\.(\d{2})\.(\d{4})\s+(\d{1,2}):(\d{2})", metin) if isinstance(metin, str) else None
    if not m:
        return None
    g, a, y, s, d = map(int, m.groups())
    try:
        return datetime(y, a, g, s, d, tzinfo=TR)
    except ValueError:
        return None


def _liste(deger) -> list:
    return deger if isinstance(deger, list) else []


def son_indeks_zamani(yanit) -> datetime | None:
    """Arama yanıtındaki şube fiyatlarının en yeni indexTime'ı (kaynağın son güncellemesi). Yapısı
    beklenmeyen parçalar (liste olmayan content ya da productDepotInfoList, sözlük olmayan öğe) atlanır:
    yanıt değişirse burada TypeError değil "okunamadı" (None) çıksın."""
    urunler = _liste(yanit.get("content")) if isinstance(yanit, dict) else []
    zamanlar = [z for u in urunler if isinstance(u, dict)
                for s in _liste(u.get("productDepotInfoList")) if isinstance(s, dict)
                if (z := indeks_zamani(s.get("indexTime")))]
    return max(zamanlar) if zamanlar else None


class IndeksOkunamadi(Exception):
    """Kaynak yanıt verdi ama güncelleme zamanı okunamadı: API'nin yanıt biçimi değişmiş, tazelik
    koruması kör. Ağ hatasından ayrı tutulur: beklemek ya da yinelemek düzeltmez, insan bakmalı."""


def yanit_zamani(veri) -> datetime | None:
    """Arama yanıtından kaynağın son güncelleme anı. Ürün yoksa None (bilinmiyor); ürün var ama
    hiçbirinde okunabilir indexTime yoksa ya da yanıtın yapısı beklenenden farklıysa IndeksOkunamadi.
    Yalnızca bu iki sonuç çıkar: kaynak_yokla bunu ağ hatalarını yakalayan try'ın dışında çağırır,
    beklenmeyen bir istisna kararı düşürmesin diye "yanıt biçimi değişti" sayılır."""
    try:
        urunler = veri.get("content") if isinstance(veri, dict) else None
        if not isinstance(veri, dict) or not isinstance(urunler, (list, type(None))):
            raise IndeksOkunamadi(f"yanıtın yapısı beklenenden farklı ({type(veri).__name__}, "
                                  f"content: {type(urunler).__name__})")
        if not urunler:
            print("Uyarı: kaynağın yanıtında ürün yok; güncelleme anı okunamadı.", file=sys.stderr)
            return None
        if (zaman := son_indeks_zamani(veri)) is None:
            raise IndeksOkunamadi(f"yanıttaki {len(urunler)} ürünün hiçbirinde okunabilir indexTime yok")
        return zaman
    except IndeksOkunamadi:
        raise
    except Exception as e:   # noqa: BLE001 - yanıt biçimi değişmiş; ağ hatası değil, beklemek düzeltmez
        raise IndeksOkunamadi(f"yanıtın yapısı değişmiş, okunurken hata: {e!r}") from e


def kaynak_yokla(konum: dict, sorgu: str | None, yaricap_km: float) -> datetime | None:
    """Toplayıcının arama uç noktasına, aynı gövde biçimi ve aynı açık kimlikle tek istek; kaynağın son
    güncelleme anı. Ağ/sunucu hatası, JSON olmayan ya da ürünsüz yanıt -> None (bilinmiyor). Ürün var
    ama indexTime okunamıyorsa IndeksOkunamadi yükselir (yanit_zamani).

    `depots` verilmez: şube listesi ayrı bir istek ister. Liste yoksa sunucu kendi sabit bölgesinin
    (İstanbul Üsküdar/Kadıköy) şubelerini döndürür; güncelleme bütün ürünler için tek seferde yapıldığı
    için o şubelerin indeks saati yeterli."""
    try:
        if not sorgu:
            raise ValueError("config/eslestirme_marketfiyati.yaml'da sorgu okunamadı")
        govde = {"keywords": sorgu, "pages": 0, "size": YOKLAMA_BOYUTU, "latitude": konum["enlem"],
                 "longitude": konum["boylam"], "distance": yaricap_km}
        istek = urllib.request.Request(MARKET_API, data=json.dumps(govde).encode(), method="POST",
                                       headers={"Content-Type": "application/json", "User-Agent": KIMLIK})
        with urllib.request.urlopen(istek, timeout=YOKLAMA_ZAMAN_ASIMI, context=_ssl_baglami()) as yanit:
            veri = json.load(yanit)
    except Exception as e:   # noqa: BLE001 - yoklama hiçbir durumda kararı düşürmemeli
        print(f"Uyarı: kaynak yoklanamadı: {e!r}", file=sys.stderr)
        return None
    return yanit_zamani(veri)


_BIRLER_EK = {0: "a", 1: "e", 2: "ye", 3: "e", 4: "e", 5: "e", 6: "ya", 7: "ye", 8: "e", 9: "a"}
_ONLAR_EK = {1: "a", 2: "ye", 3: "a", 4: "a", 5: "ye"}


def _saate(saat_metni: str) -> str:
    """Yönelme eki saatin okunuşuna göre: "14:00" -> "14:00'e" (on dörde), "12:30" -> "12:30'a"."""
    s, d = map(int, saat_metni.split(":"))
    n = d or s
    return f"{saat_metni}'{_BIRLER_EK[n % 10] if n % 10 or n == 0 else _ONLAR_EK[n // 10]}"


def kaynagi_bekle(gun: date, baslangic: datetime, yokla: Callable[[], datetime | None],
                  saat: Callable[[], datetime], uyku: Callable[[float], None],
                  son_saat: str = VARSAYILAN_SON_SAAT, aralik_dk: int = VARSAYILAN_ARALIK_DK) -> tuple[bool, str]:
    """Kaynak `gun` için güncellenene dek bekler. Dönüş: (market toplansın mı, açıklama).
    yokla: kaynağın son güncelleme anı, None (yoklama başarısız: durum bilinmiyor) ya da IndeksOkunamadi
    yükseltir; saat: şimdiki İstanbul saati; uyku: saniye (döngüde en az ASGARI_UYKU_SN).
    Sınır: son_saat ile baslangic + AZAMI_BEKLEME_DK'nın erkeni; sınırdan sonra bir kez bakılır.
    Başarısız yoklama beklemeyi bitirmez: önceden başarılı yoklama varsa onun sonucuyla sürülür. Hiç
    başarılı yoklama yoksa ilk yoklama ILK_YOKLAMA_TEKRAR kez ILK_YOKLAMA_ARASI_SN arayla yinelenir,
    yine olmazsa beklenmeden toplanır (toplayıcı eski satırları kendisi ayıklar)."""
    s, d = map(int, son_saat.split(":"))
    sinir = baslangic + timedelta(minutes=AZAMI_BEKLEME_DK)
    son = min(datetime(gun.year, gun.month, gun.day, s, d, tzinfo=TR), sinir)
    pay = timedelta(minutes=GUNCELLEME_PAYI_DK)
    ilk = saat()
    yoklama = hata = 0
    bilinen: datetime | None = None   # son başarılı yoklamanın sonucu

    def ozet(simdi: datetime) -> str:
        return (f"{yoklama} yoklama" + (f" ({hata} başarısız)" if hata else "")
                + f", {(simdi - ilk).total_seconds() / 60:.0f} dk beklendi")

    while True:
        yoklama += 1
        try:
            zaman = yokla()
        except IndeksOkunamadi as e:
            # Beklemek düzeltmez; toplayıcı da aynı durumda şehri kaydedip hata verir (e-posta)
            metin = (f"kaynağın yanıtında güncelleme zamanı okunamadı ({e}); API'nin yanıt biçimi değişmiş "
                     f"olabilir, tazelik koruması kör. Beklenmeden toplanıyor ({ozet(saat())})")
            print(f"::error::{metin}")
            return True, metin
        simdi = saat()
        bilinmiyor = zaman is None
        if bilinmiyor:
            hata += 1
            if bilinen is None:
                if hata <= ILK_YOKLAMA_TEKRAR:
                    print(f"{simdi:%H:%M} kaynak yoklanamadı; {ILK_YOKLAMA_ARASI_SN // 60} dk sonra yeniden "
                          f"denenecek ({hata}/{ILK_YOKLAMA_TEKRAR})", flush=True)
                    uyku(ILK_YOKLAMA_ARASI_SN)
                    continue
                metin = (f"kaynağın güncellemesi denetlenemedi; yine de toplanıyor, günü tutmayan satırları "
                         f"toplayıcı ayıklar ({ozet(simdi)})")
                print(f"::warning::{metin}")
                return True, metin
            # Geçici hata, son bilinen durumla sürülür: tek başarısız istek günün toplamasını eski
            # fiyatla başlatmasın
            print(f"::warning::{simdi:%H:%M} kaynak yoklanamadı, durumu bilinmiyor; son başarılı yoklamaya "
                  f"göre (son güncelleme {bilinen:%d.%m %H:%M}) beklemeye devam ediliyor")
            zaman = bilinen
        else:
            bilinen = zaman
        if zaman.date() == gun:
            kalan = min(pay - (simdi - zaman), pay)
            if kalan <= timedelta(0) or simdi + kalan > sinir:
                return True, f"kaynak bugün güncellendi (son indeks saati {zaman:%H:%M}; {ozet(simdi)})"
            uyku_sn = max(kalan.total_seconds(), ASGARI_UYKU_SN)
            print(f"{simdi:%H:%M} kaynak bugün güncellendi (son indeks saati {zaman:%H:%M}), güncelleme "
                  f"sürüyor olabilir; {uyku_sn / 60:.0f} dk beklenecek", flush=True)
            uyku(uyku_sn)
            continue
        if simdi >= son:
            metin = (f"kaynak {_saate(f'{son:%H:%M}')} kadar yenilenmedi; bu çalışmada market adımı atlandı, "
                     f"sonraki tetikleyiciler beklemeden birer kez bakar (kaynağın son güncellemesi "
                     f"{zaman:%d.%m %H:%M}" + ("; son yoklama başarısız" if bilinmiyor else "")
                     + f"; {ozet(simdi)})")
            print(f"::warning::{metin}")
            return False, metin
        uyku_sn = max(min(timedelta(minutes=aralik_dk), son - simdi).total_seconds(), ASGARI_UYKU_SN)
        print(f"{simdi:%H:%M} kaynak henüz güncellenmedi (son güncelleme {zaman:%d.%m %H:%M}); "
              f"{uyku_sn / 60:.0f} dk sonra yeniden bakılacak (en geç {son:%H:%M})", flush=True)
        uyku(uyku_sn)


def _ssl_baglami() -> ssl.SSLContext:
    # python.org kurulumlu Mac Python'unda sistem sertifikaları yoktur; varsa certifi'ninkini kullan
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        return ssl.create_default_context()


def _api(yol: str, jeton: str, ham: bool = False):
    """GitHub API yanıtı (JSON); ham=True ise dosyanın kendisi (JSON dosyaları için). 404 -> None."""
    istek = urllib.request.Request(
        f"https://api.github.com{yol}",
        headers={"Authorization": f"Bearer {jeton}",
                 "Accept": "application/vnd.github.raw+json" if ham else "application/vnd.github+json",
                 "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "webtufe-gunluk-karar"})
    try:
        with urllib.request.urlopen(istek, timeout=30, context=_ssl_baglami()) as yanit:
            return json.load(yanit)
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise


def main(ortam: Mapping[str, str] | None = None, api=_api, yokla: Callable[[], datetime | None] | None = None,
         saat: Callable[[], datetime] | None = None, uyku: Callable[[float], None] = time.sleep,
         kok: Path = KOK) -> int:
    """Ortam, GitHub API'si, kaynak yoklaması, saat ve uyku testlerde dışarıdan verilir."""
    ortam = os.environ if ortam is None else ortam
    saat = saat or (lambda: datetime.now(TR))
    depo = ortam["GITHUB_REPOSITORY"]
    jeton = ortam["GITHUB_TOKEN"]
    olay = ortam.get("GITHUB_EVENT_NAME", "schedule")
    bu_calisma = int(ortam.get("GITHUB_RUN_ID", "0"))
    mod = ortam.get("MOD") or "tam"
    zorla = (ortam.get("ZORLA") or "false").lower() == "true"
    simdi = saat()

    ayar_metni = (kok / "config" / "ayarlar.yaml").read_text(encoding="utf-8")
    konumlar = konumlar_oku(ayar_metni)
    beklenen = [k["ad"] for k in konumlar]
    if not beklenen:
        print("config/ayarlar.yaml'da şehir listesi okunamadı", file=sys.stderr)
        return 1
    izin = market_izni(ayar_metni)
    gun = f"{simdi:%Y-%m-%d}"
    dosyalar = api(f"/repos/{depo}/contents/data/ham/marketfiyati/tarih={gun}?ref=main", jeton) or []
    toplanan = {m.group(1) for d in dosyalar if (m := re.fullmatch(r"konum=(.+)\.parquet", d.get("name", "")))}
    pazar_durum = api(f"/repos/{depo}/contents/data/ham/marketfiyati/tarih={gun}/durum.json?ref=main", jeton,
                      ham=True) if any(d.get("name") == "durum.json" for d in dosyalar) else None
    calismalar = []
    for durum in ("in_progress", "queued"):
        yanit = api(f"/repos/{depo}/actions/workflows/gunluk.yml/runs?status={durum}&per_page=50", jeton)
        calismalar += (yanit or {}).get("workflow_runs", [])
    durumlar = {tur: api(f"/repos/{depo}/contents/data/ham/epdk/{tur}_il/tarih={gun}/durum.json?ref=main",
                         jeton, ham=True) for tur in EPDK_TURLERI}

    pazar_deneme = int((pazar_durum or {}).get("deneme", 0))
    pazar_son = datetime.fromisoformat(pazar_durum["guncelleme"]) if (pazar_durum or {}).get("guncelleme") else None
    epdk = epdk_eksik(durumlar)
    calis, neden = karar(olay, simdi, toplanan, beklenen, engelleyenler(calismalar, bu_calisma, simdi),
                         mod=mod, zorla=zorla, epdk=epdk, pazar_deneme=pazar_deneme, pazar_son=pazar_son,
                         izin=izin)
    pazar = calis and pazar_adimi(olay, mod, zorla, toplanan, beklenen, simdi, pazar_deneme, pazar_son, izin)

    # Kaynağın bugünkü güncellemesini bekle (yalnızca GitHub'daki karar adımı KARAR_BEKLE=1 verir)
    tazelik = ""
    if pazar and mod == "tam" and ortam.get("KARAR_BEKLE") == "1" and any(k not in toplanan for k in beklenen):
        son_saat, aralik_dk, yaricap_km = yenilenme_ayarlari(ayar_metni)
        print(f"Karar: {neden}. Market toplamasından önce kaynağın bugünkü güncellemesi denetleniyor "
              f"(en geç {_saate(son_saat)} kadar, {aralik_dk} dk arayla).", flush=True)
        if yokla is None:
            try:
                sorgu = ilk_sorgu((kok / "config" / "eslestirme_marketfiyati.yaml").read_text(encoding="utf-8"))
            except Exception as e:   # noqa: BLE001 - okunamazsa yoklama hata verir, toplama beklemeden başlar
                print(f"Uyarı: eşleme kuralları okunamadı: {e!r}", file=sys.stderr)
                sorgu = None
            yokla = lambda: kaynak_yokla(konumlar[0], sorgu, yaricap_km)   # noqa: E731
        pazar, tazelik = kaynagi_bekle(simdi.date(), simdi, yokla, saat, uyku, son_saat, aralik_dk)
        if not pazar:
            # EPDK eksikse (ya da elle "zorla" seçildiyse) çalışma market adımı olmadan sürer
            calis = bool(epdk) or (olay == "workflow_dispatch" and zorla)
            neden = f"{gun} {tazelik}" + (f"; EPDK eksik iller toplanacak: {', '.join(epdk)}" if epdk else "")

    print(f"{'Çalışılacak' if calis else 'Çalışılmayacak'}: {neden}")
    if tazelik in neden:   # market atlandıysa açıklama zaten nedende
        tazelik = ""
    if tazelik:
        print(f"Kaynak: {tazelik}")
    if cikti := ortam.get("GITHUB_OUTPUT"):
        with open(cikti, "a", encoding="utf-8") as f:
            f.write(f"calis={'true' if calis else 'false'}\npazar={'true' if pazar else 'false'}\ntarih={gun}\n")
    if ozet := ortam.get("GITHUB_STEP_SUMMARY"):
        with open(ozet, "a", encoding="utf-8") as f:
            f.write(f"**Karar:** {'Çalışılacak' if calis else 'Çalışılmayacak'}: {neden}\n\n")
            if tazelik:
                f.write(f"**Kaynak:** {tazelik}\n\n")
            if mod == "tam":
                f.write(f"Market adımı: {'çalışacak' if calis and pazar else 'atlanacak'}\n")
    return 0


def yokla_komutu(kok: Path = KOK, saat: Callable[[], datetime] | None = None) -> int:
    """--yokla: kaynağa tek istek; son indeks saatini ve bugün (İstanbul) olup olmadığını yazar.
    Çıkış: 0 bugün güncellendi, 1 güncellenmedi, 2 hata ya da bilinmiyor. GitHub jetonu gerekmez."""
    simdi = (saat or (lambda: datetime.now(TR)))()
    try:
        ayar = (kok / "config" / "ayarlar.yaml").read_text(encoding="utf-8")
        konum = konumlar_oku(ayar)[0]
        yaricap_km = yenilenme_ayarlari(ayar)[2]
        sorgu = ilk_sorgu((kok / "config" / "eslestirme_marketfiyati.yaml").read_text(encoding="utf-8"))
    except Exception as e:   # noqa: BLE001 - config okunamazsa "bilinmiyor"
        print(f"config okunamadı: {e!r}", file=sys.stderr)
        return 2
    try:
        zaman = kaynak_yokla(konum, sorgu, yaricap_km)
    except IndeksOkunamadi as e:
        print(f"Kaynağın yanıtında güncelleme zamanı okunamadı: {e}. API'nin yanıt biçimi değişmiş olabilir.",
              file=sys.stderr)
        return 2
    except Exception as e:   # noqa: BLE001 - beklenmeyen her hata "bilinmiyor" (çıkış 2), iz yığını değil
        print(f"Kaynak yoklanırken beklenmeyen hata: {e!r}; durum bilinmiyor.", file=sys.stderr)
        return 2
    if zaman is None:
        print("Kaynak yoklanamadı ya da yanıtta ürün yok (ayrıntı yukarıda); durum bilinmiyor.", file=sys.stderr)
        return 2
    bugun = zaman.date() == simdi.date()
    print(f"Kaynağın son indeks saati: {zaman:%d.%m.%Y %H:%M} (İstanbul)")
    print(f"Bugün ({simdi:%d.%m.%Y}): {'güncellendi' if bugun else 'henüz güncellenmedi'}")
    return 0 if bugun else 1


def calistir(argv: list[str] | None = None) -> int:
    import argparse
    p = argparse.ArgumentParser(description="Günlük iş akışının toplama kararı (ortam değişkenleri GitHub "
                                            "Actions'ınkiler; bkz. modül açıklaması).")
    p.add_argument("--yokla", action="store_true",
                   help="yalnızca kaynağa tek istek at, son güncellemesini yaz (çıkış 0: bugün güncellendi, "
                        "1: güncellenmedi, 2: hata/bilinmiyor); GitHub jetonu gerekmez")
    a = p.parse_args(argv)
    return yokla_komutu() if a.yokla else main()


if __name__ == "__main__":
    sys.exit(calistir())
