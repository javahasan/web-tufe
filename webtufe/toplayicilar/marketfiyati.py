"""marketfiyati.org.tr toplayıcısı.

Ticaret Bakanlığı / TÜBİTAK BİLGEM'in Market Fiyatı sitesi; A101, BİM,
CarrefourSA, Hakmar, Migros ve Tarım Kredi gibi zincirlerin şube fiyatlarını
yayımlar. v2/search, verilen konumun yarıçapındaki her zincirin en yakın
şubesindeki fiyatı döndürür (ürün başına bir veya birkaç şube).

KULLANIM İZNİ: robots.txt tüm yollara izin veriyor; sitenin kullanım koşulları ise
içeriğin TÜBİTAK BİLGEM'in yazılı izni olmadan kopyalanmasını, işlenmesini ve
kullanılmasını yasaklıyor. Kullanıcı koşulları okuyup toplamayı 12.11.2026'da onayladı
(config/ayarlar.yaml: `izinler.marketfiyati: true`; değer true değilse toplayıcı
çalışmaz). Ham verinin herkese açık depoda yayımlanması 15.12.2026'da bilinçli bir
karar olarak kaydedildi (docs/KARARLAR.md). TÜBİTAK BİLGEM'den yazılı izin isteniyor.

Sunucu yoğun toplamada istemcimizi bir kez engelledi (12.11.2026). İstemci kimliği
(User-Agent) her zaman açıkça "webtufe" olarak gönderilir; engellenirsek kimliğimizi
gizlemeyiz, dururuz.

Kaynak fiyatları günde bir kez toplu bir güncellemeyle yeniler; ondan önce toplanan
fiyat bir önceki günündür. Yeni fiyatlar indeks saatinden (indexTime) 40-60 dk sonra
ve toplama sürerken de sunulmaya başlayabiliyor:
- 15.12.2026: indeks saati 08:17-08:27 iken 09:08'de başlayan İstanbul toplamasının
  ilk 64/244 sorgusu (6.109/21.384 satır, %28,6) 14.12'nin fiyatını aldı. Kayıt
  silindi, İstanbul aynı gün yeniden toplandı.
- 18.11.2026 İstanbul kaydının ilk 16 sorgusu (2.223/15.250 satır, %14,6) 17.11'in
  fiyatını taşıyordu; bu satırlar 15.12.2026'da çıkarıldı.
Doğruluğu satır bazında toplayıcı sağlar:
- Bir şehirde hem önceki günün hem kayıt gününün satırları varsa (kaynak toplama
  sürerken yenilendi), önceki günün satırını içeren sorgular hemen bir kez yeniden
  sorulur (aynı şubeler, aynı istek aralığı) ve sonuçları eskilerinin yerine konur.
  Yeniden sorma art arda ardisik_hata_siniri kez başarısız olursa (sunucu erişimi
  kesiyor olabilir) ana döngüdeki gibi durulur: şehrin o ana dek toplanan satırları
  (eskiler süzülerek) kaydedilir, kalan şehirler sorulmaz ve başarısız sayılır, komut
  0 dışı kodla biter.
- Ardından indeks günü kayıt gününden farklı satırlar kaydedilmez (kaynak_gunu_suz);
  indeks zamanı boş ya da okunamayan satırlar tutulur.
- Bir şehrin bütün satırları önceki günün ise kaynak henüz yenilenmemiştir: şehir
  kaydedilmez, bu denemede kalan şehirler de sorulmaz (onlar da eski olurdu; şehir
  başına ~30 dk boşa istek) ve hepsi başarısız sayılır.
- Bir şehrin hiçbir satırında indeks zamanı okunamıyorsa (API'nin yanıt biçimi
  değişmiş olabilir, tazelik denetlenemez) şehir kaydedilir ama komut sonunda hata
  verir; GitHub'daki iş başarısız olur ve e-postayla bildirir.
GitHub'daki karar adımı da toplamadan önce kaynağın bugün güncellendiğine bakar
(scripts/gunluk_karar.py); bu yalnızca boşa geçen denemeleri azaltır, doğruluğu sağlamaz.

Ham gözlem satırı = (tarih, konum, ürün, şube). Eşleme ve endeks hesabı sonradan
yapılır; böylece eşleme kuralları değiştiğinde geçmiş veri yeniden işlenebilir.
"""

from __future__ import annotations

import json
import logging
import re
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
import requests

from ..ayarlar import HAM, ToplamaAyarlari
from ..eslestirme import kurallari_yukle, sorgulari_cikar

log = logging.getLogger(__name__)

KAYNAK = "marketfiyati"
API = "https://api.marketfiyati.org.tr/api/v2/search"
# Arama, gövdedeki koordinatları değil `depots` listesini kullanır; liste verilmezse
# sunucu sabit bir bölgenin (İstanbul Üsküdar/Kadıköy) şubelerini döndürür. Site de
# önce en yakın şubeleri bu uç noktadan alıp aramaya ekliyor.
API_YAKIN = "https://api.marketfiyati.org.tr/api/v2/nearest"
SAYFA_BOYUTU = 25  # API sayfa boyutunu 25 ile sınırlıyor
# Açık istemci kimliği; GitHub'daki karar adımının kaynak yoklaması da aynısını gönderir
# (scripts/gunluk_karar.py, KIMLIK)
KIMLIK = "webtufe/0.1 (fiyat endeksi arastirmasi)"
TR = ZoneInfo("Europe/Istanbul")
# indeks_zamani "GG.AA.YYYY SS:DD" (İstanbul saati); günü okunur
_INDEKS_GUNU = r"^\s*(\d{2})\.(\d{2})\.(\d{4})"


def bugun() -> str:
    return datetime.now(TR).strftime("%Y-%m-%d")


class ToplamaDurduruldu(RuntimeError):
    """Sunucu art arda istekleri reddetti; toplama tümüyle durduruldu."""


class YenidenSormaDurduruldu(ToplamaDurduruldu):
    """Eski satırlı sorgular yeniden sorulurken sunucu art arda istekleri reddetti. Şehrin o ana dek
    toplanan satırları `df`'te: topla onları (eskileri süzerek) kaydeder, sonra ToplamaDurduruldu gibi
    durur. ToplamaDurduruldu'dan türer: onu yakalayan başka bir çağıran da durur."""

    def __init__(self, mesaj: str, df: pd.DataFrame):
        super().__init__(mesaj)
        self.df = df


class MarketFiyatiToplayici:
    def __init__(self, ayar: ToplamaAyarlari):
        self.ayar = ayar
        self.oturum = requests.Session()
        self.oturum.headers.update({"Content-Type": "application/json", "User-Agent": KIMLIK})
        self._son_istek = 0.0

    def _post(self, govde: dict, url: str = API):
        for deneme in range(1, self.ayar.yeniden_deneme + 1):
            bekle = self.ayar.istek_arasi_saniye - (time.monotonic() - self._son_istek)
            if bekle > 0:
                time.sleep(bekle)
            self._son_istek = time.monotonic()
            try:
                r = self.oturum.post(url, json=govde, timeout=self.ayar.zaman_asimi_saniye)
                if r.status_code == 429 or r.status_code >= 500:
                    raise requests.HTTPError(f"HTTP {r.status_code}")
                r.raise_for_status()
                return r.json()
            except (requests.RequestException, ValueError) as e:
                if deneme == self.ayar.yeniden_deneme:
                    raise
                uyku = 2 ** deneme
                log.warning("İstek hatası (%s), %ss sonra tekrar: %s", e, uyku, govde.get("keywords"))
                time.sleep(uyku)
        raise RuntimeError("ulaşılamaz")

    def yakin_subeler(self, konum: dict) -> list[dict]:
        """Konumun yarıçapındaki şubeler (zincir başına en yakın birkaçı)."""
        d = self._post({"latitude": konum["enlem"], "longitude": konum["boylam"],
                        "distance": self.ayar.yaricap_km}, url=API_YAKIN)
        if not isinstance(d, list) or not d:
            raise RuntimeError(f"[{konum['ad']}] yakın şube bulunamadı")
        return d

    def sorgu_topla(self, sorgu: str, konum: dict, subeler: list[str]) -> list[dict]:
        satirlar = []
        for sayfa in range(self.ayar.azami_sayfa):
            govde = {
                "keywords": sorgu,
                "pages": sayfa,
                "size": SAYFA_BOYUTU,
                "latitude": konum["enlem"],
                "longitude": konum["boylam"],
                "distance": self.ayar.yaricap_km,
                "depots": subeler,
            }
            d = self._post(govde)
            icerik = d.get("content") or []
            for u in icerik:
                for s in u.get("productDepotInfoList") or []:
                    satirlar.append(
                        {
                            "urun_id": u.get("id"),
                            "baslik": u.get("title"),
                            "marka": u.get("brand"),
                            "miktar": u.get("refinedVolumeOrWeight"),
                            "ana_kategori": u.get("main_category"),
                            "menu_kategori": u.get("menu_category"),
                            "kategoriler": "|".join(u.get("categories") or []),
                            "zincir": s.get("marketAdi"),
                            "sube_id": s.get("depotId"),
                            "sube_adi": s.get("depotName"),
                            "fiyat": s.get("price"),
                            "indirimsiz_fiyat": s.get("discountlessPrice"),
                            "indirim": s.get("discount"),
                            "birim_fiyat": s.get("unitPriceValue"),
                            "birim_fiyat_metin": s.get("unitPrice"),
                            "promosyon": s.get("promotionText"),
                            "indeks_zamani": s.get("indexTime"),
                            "sorgu": sorgu,
                        }
                    )
            toplam = d.get("numberOfFound") or 0
            if not icerik or (sayfa + 1) * SAYFA_BOYUTU >= toplam:
                break
        return satirlar

    def konum_topla(self, konum: dict, sorgular: list[str], tarih: str | None = None) -> pd.DataFrame:
        """tarih (kayıt günü) verilirse kaynak toplama sürerken yenilendiğinde önceki günün satırını
        içeren sorgular bir kez yeniden sorulur (_eskileri_yeniden_sor). Ana sorgularda art arda hata:
        ToplamaDurduruldu (satır yok); yeniden sormada art arda hata: YenidenSormaDurduruldu (satırlarla)."""
        subeler = self.yakin_subeler(konum)
        sube_idleri = [s["id"] for s in subeler]
        log.info("[%s] %d şube: %s", konum["ad"], len(subeler),
                 ", ".join(sorted({s.get("marketName", "?") for s in subeler})))
        # Sorgu başına satırlar: yeniden sorulan sorgunun satırları bütünüyle yenisiyle değişir
        sonuclar: dict[str, list[dict]] = {}
        ardisik_hata = 0
        for i, sorgu in enumerate(sorgular, 1):
            try:
                sonuclar[sorgu] = self.sorgu_topla(sorgu, konum, sube_idleri)
                ardisik_hata = 0
            except Exception as e:  # tek sorgu hatası tüm konumu düşürmesin
                ardisik_hata += 1
                log.error("[%s] '%s' sorgusu başarısız: %s", konum["ad"], sorgu, e)
                if ardisik_hata >= self.ayar.ardisik_hata_siniri:
                    raise ToplamaDurduruldu(
                        f"{ardisik_hata} sorgu üst üste başarısız; sunucu erişimi kesiyor olabilir. "
                        "Toplama durduruldu; istemci kimliğini değiştirerek tekrar denemeyin."
                    ) from e
            if i % 25 == 0:
                log.info("[%s] %d/%d sorgu, %d satır", konum["ad"], i, len(sorgular),
                         sum(map(len, sonuclar.values())))
        durdurma = self._eskileri_yeniden_sor(konum, sonuclar, sube_idleri, tarih) if tarih else None
        df = _tablo(sonuclar, sube_idleri, tarih, konum["ad"])
        if durdurma:
            raise YenidenSormaDurduruldu(durdurma, df)
        return df

    def _eskileri_yeniden_sor(self, konum: dict, sonuclar: dict[str, list[dict]], sube_idleri: list[str],
                              tarih: str) -> str | None:
        """Kaynak toplama sürerken yenilendiyse (önceki günün ve kayıt gününün satırları bir arada),
        önceki günün satırını içeren sorguları hemen bir kez yeniden sorar ve satırlarını yenileriyle
        değiştirir (sonuclar yerinde güncellenir). Yeni sonuçlarda kalan eski satırları sonra
        kaynak_gunu_suz atar. Hiç kayıt günü satırı yoksa kaynak yenilenmemiştir: yeniden sormak boşa
        istek olur, sorulmaz. Dönüş: yeniden sorma art arda ardisik_hata_siniri kez başarısız olduysa
        durdurma nedeni (çağıran denemeyi durdurur), değilse None."""
        ad = konum["ad"]
        eski_once, taze, eski_sorgular = _tazelik_sayimi(sonuclar, tarih)
        if not eski_once or not taze:
            return None
        log.warning("[%s] kaynak toplama sürerken yenilendi: %d sorgudaki %d satır önceki günün (%d satır kayıt "
                    "gününün); bu sorgular yeniden soruluyor", ad, len(eski_sorgular), eski_once, taze)
        sorulan = ardisik_hata = 0
        durdurma = None
        for sorgu in eski_sorgular:
            try:
                sonuclar[sorgu] = self.sorgu_topla(sorgu, konum, sube_idleri)
                sorulan += 1
                ardisik_hata = 0
            except Exception as e:  # eski satırlar kalır, süzgeç atar; şehrin geri kalanı kaybolmasın
                ardisik_hata += 1
                log.error("[%s] '%s' yeniden sorulamadı: %s", ad, sorgu, e)
                if ardisik_hata >= self.ayar.ardisik_hata_siniri:
                    # Ana döngüdeki gibi: sunucu erişimi kesiyor olabilir, bu denemede başka istek atılmaz
                    durdurma = (f"{ardisik_hata} yeniden sorma üst üste başarısız; sunucu erişimi kesiyor "
                                "olabilir. Toplama durduruldu; istemci kimliğini değiştirerek tekrar denemeyin.")
                    break
        eski_sonra = _tazelik_sayimi(sonuclar, tarih)[0]
        log.warning("[%s] yeniden sorma: %d/%d sorgu yeniden soruldu; önceki günün satırları %d -> %d%s", ad,
                    sorulan, len(eski_sorgular), eski_once, eski_sonra,
                    "; çoğu hâlâ eski, çıkarılacak" if eski_sonra * 2 > eski_once else "")
        return durdurma


def _tablo(sonuclar: dict[str, list[dict]], sube_idleri: list[str], tarih: str | None, ad: str) -> pd.DataFrame:
    """Sorgu sonuçlarından şehrin tablosu: ürün-şube tekilleştirilir, sayısal sütunlar çevrilir."""
    df = pd.DataFrame([s for satirlar in sonuclar.values() for s in satirlar])
    if df.empty:
        return df
    if tarih:
        # Aynı ürün-şube iki sorguda geldiyse kayıt gününün satırı tutulsun: eski kopya ilk sırada
        # kalırsa süzgeç onu atar ve ürün, yeni fiyatı varken kaybolur
        gun = indeks_gunleri(df)
        df = df.loc[(gun.notna() & (gun != tarih)).fillna(False).astype(bool).sort_values(kind="stable").index]
    df = df.drop_duplicates(subset=["urun_id", "sube_id"]).sort_index().reset_index(drop=True)
    # Konum dışından şube geldiyse (sunucu listeyi yok saydıysa) uyar
    yabanci = ~df["sube_id"].isin(sube_idleri)
    if yabanci.any():
        log.warning("[%s] %d gözlem istenen şubelerin dışından geldi", ad, int(yabanci.sum()))
    df["fiyat"] = pd.to_numeric(df["fiyat"], errors="coerce")
    df["indirimsiz_fiyat"] = pd.to_numeric(df["indirimsiz_fiyat"], errors="coerce")
    df["birim_fiyat"] = pd.to_numeric(df["birim_fiyat"], errors="coerce")
    df["indirim"] = df["indirim"].astype("boolean")
    return df


def _tazelik_sayimi(sonuclar: dict[str, list[dict]], tarih: str) -> tuple[int, int, list[str]]:
    """(önceki günün satır sayısı, kayıt gününün satır sayısı, önceki günün satırını içeren sorgular)."""
    eski = taze = 0
    sorgular = []
    for sorgu, satirlar in sonuclar.items():
        gunler = [_indeks_gunu(s.get("indeks_zamani")) for s in satirlar]
        n_eski = sum(1 for g in gunler if g and g != tarih)
        eski += n_eski
        taze += sum(1 for g in gunler if g == tarih)
        if n_eski:
            sorgular.append(sorgu)
    return eski, taze, sorgular


def _indeks_gunu(metin) -> str | None:
    """Tek satırın indeks günü ("YYYY-AA-GG"); boş ya da okunamıyorsa None."""
    m = re.match(_INDEKS_GUNU, metin) if isinstance(metin, str) else None
    return f"{m[3]}-{m[2]}-{m[1]}" if m else None


def indeks_gunleri(df: pd.DataFrame) -> pd.Series:
    """Satırların indeks günü ("YYYY-AA-GG"); boş, okunamayan ya da sütun yoksa NA."""
    if "indeks_zamani" not in df.columns:
        return pd.Series(pd.NA, index=df.index, dtype="string")
    p = df["indeks_zamani"].astype("string").str.extract(_INDEKS_GUNU)
    return p[2] + "-" + p[1] + "-" + p[0]


def topla(ayar: ToplamaAyarlari, tarih: str | None = None, konum_adlari: list[str] | None = None,
          yeniden: bool = False, sorgu_siniri: int | None = None) -> tuple[list[Path], list[str]]:
    """(yazılan dosyalar, başarısız şehirler). Şu durumlarda şehir kaydedilir ama sonunda SystemExit
    (komut 0 dışı kodla biter, GitHub'daki iş e-postayla bildirir): şehrin hiçbir satırında indeks zamanı
    okunamadı; ya da yeniden sorma art arda başarısız oldu (sunucu erişimi kesiyor olabilir; kalan
    şehirler sorulmaz, başarısız sayılır)."""
    if not ayar.izinler.get(KAYNAK, False):
        raise SystemExit(
            "marketfiyati toplaması config/ayarlar.yaml'da kapalı (toplama.izinler.marketfiyati true değil). "
            "Kullanım koşulları ve izin durumu: docs/KARARLAR.md."
        )
    tarih = tarih or bugun()
    kurallar = kurallari_yukle(KAYNAK)
    sorgular = sorgulari_cikar(kurallar)
    if sorgu_siniri:
        sorgular = sorgular[:sorgu_siniri]
    konumlar = [k for k in ayar.konumlar if not konum_adlari or k["ad"] in konum_adlari]
    hedef_dizin = HAM / KAYNAK / f"tarih={tarih}"
    hedef_dizin.mkdir(parents=True, exist_ok=True)
    toplayici = MarketFiyatiToplayici(ayar)
    yazilan = []
    basarisiz = []
    kor = []   # indeks zamanı hiç okunamayan (tazeliği denetlenemeyen) ama kaydedilen şehirler
    engel = None   # yeniden sormada sunucu art arda reddetti: (şehir, neden); deneme orada durdu
    eksik = [k["ad"] for k in konumlar if yeniden or not (hedef_dizin / f"konum={k['ad']}.parquet").exists()]
    if eksik and not sorgu_siniri:
        # durum.json: GitHub'daki karar adımı bir gün için kaç kez denendiğine bakar (gunluk_karar.py).
        # Denemenin başında yazılır; çalışma yarıda kesilse de deneme sayılır.
        _durum_yaz(hedef_dizin, eksik)
    log.info("%s: %d konum x %d sorgu", tarih, len(konumlar), len(sorgular))
    for i, konum in enumerate(konumlar):
        yol = hedef_dizin / f"konum={konum['ad']}.parquet"
        if yol.exists() and not yeniden:
            log.info("[%s] zaten toplanmış, atlanıyor (%s)", konum["ad"], yol.name)
            continue
        # Bu denemede sırası gelmemiş, toplanacak şehirler (zaten toplanmışlar hariç)
        kalan = [k["ad"] for k in konumlar[i + 1:] if k["ad"] in eksik]
        bas = time.monotonic()
        durdurma = False
        try:
            # Erişim testi (--sorgu-siniri) 1900-01-01 gibi sahte bir günle çalışır; orada denetlenmez
            df = toplayici.konum_topla(konum, sorgular, tarih=None if sorgu_siniri else tarih)
        except YenidenSormaDurduruldu as e:
            # Şehrin o ana dek toplanan satırları aşağıda (eskileri süzülerek) kaydedilir, sonra durulur
            df, durdurma, engel = e.df, True, (konum["ad"], str(e))
        except ToplamaDurduruldu as e:
            log.error("[%s] %s", konum["ad"], e)
            basarisiz.extend([konum["ad"], *kalan])
            break
        except Exception as e:
            log.error("[%s] toplanamadı: %s", konum["ad"], e)
            basarisiz.append(konum["ad"])
            continue
        if df.empty:
            log.error("[%s] hiç veri gelmedi", konum["ad"])
            basarisiz.append(konum["ad"])
        else:
            if not sorgu_siniri:
                if indeks_gunleri(df).isna().all():
                    log.error("[%s] hiçbir satırda kaynağın indeks zamanı (indexTime) okunamadı: API'nin yanıt "
                              "biçimi değişmiş olabilir, fiyatların günü denetlenemedi. Şehir kaydediliyor; komut "
                              "sonunda hata verecek", konum["ad"])
                    kor.append(konum["ad"])
                else:
                    df = kaynak_gunu_suz(df, tarih, konum["ad"])
                if df is None:
                    basarisiz.append(konum["ad"])
                    if kalan:
                        log.error("[%s] kaynak henüz yenilenmemiş; kalan şehirler (%s) bu denemede toplanmadı "
                                  "(onlar da önceki günün fiyatını alırdı) ve başarısız sayıldı", konum["ad"],
                                  ", ".join(kalan))
                        basarisiz.extend(kalan)
                    break
            df.insert(0, "konum", konum["ad"])
            df.insert(0, "tarih", tarih)
            df["toplama_zamani"] = datetime.now(TR).isoformat(timespec="seconds")
            gecici = yol.with_suffix(".tmp")
            df.to_parquet(gecici, index=False)
            gecici.rename(yol)
            yazilan.append(yol)
            log.info("[%s] %d gözlem, %d ürün, %.0f sn -> %s", konum["ad"], len(df), df["urun_id"].nunique(),
                     time.monotonic() - bas, yol.name)
        if durdurma:
            # Ana döngüdeki ToplamaDurduruldu gibi: bu denemede başka istek atılmaz
            log.error("[%s] %s Şehrin o ana dek toplanan satırları %s%s.", konum["ad"], engel[1],
                      "kaydedildi" if yol in yazilan else "kaydedilemedi",
                      f"; kalan şehirler ({', '.join(kalan)}) bu denemede sorulmadı ve başarısız sayıldı"
                      if kalan else "")
            basarisiz.extend(kalan)
            break
    if eksik and not sorgu_siniri:
        _durum_yaz(hedef_dizin, basarisiz, yeni_deneme=False)
    if kor or engel:
        # Veri kaydedildi ama koruma kör ya da sunucu erişimi kesiyor olabilir: komut hata versin ki
        # GitHub'daki iş e-postayla bildirsin (ham veri yine "Kaydet" adımında kaydedilir)
        log.info("%d konum dosyası yazıldı.", len(yazilan))
        mesaj = []
        if engel:
            mesaj.append(f"Toplama durduruldu ({engel[0]}): {engel[1]}")
        if kor:
            mesaj.append(f"Kaynağın indeks zamanı (indexTime) okunamadı: {', '.join(kor)}. API'nin yanıt biçimi "
                         "değişmiş olabilir; bu şehirler fiyatların günü denetlenmeden kaydedildi.")
        if basarisiz:
            mesaj.append(f"Toplanamayan konumlar: {', '.join(basarisiz)}")
        raise SystemExit(" ".join(mesaj))
    return yazilan, basarisiz


def kaynak_gunu_suz(df: pd.DataFrame, tarih: str, ad: str = "") -> pd.DataFrame | None:
    """Kaynağın güncelleme günü (indeks_zamani, "GG.AA.YYYY SS:DD") `tarih`ten farklı satırları ayıklar.

    Kaynak günde bir kez günceller; güncellemeden önce toplanan fiyat bir önceki günündür ve bugünün
    tarihiyle kaydedilmemeli (02.12 ve 10.12.2026'da oldu). Günü okunabilen satırların hepsi başka
    güne aitse kaynak henüz yenilenmemiştir: None döner, şehir kaydedilmez ve bu deneme başarısız
    sayılır (karar adımı deneme hakkı varsa sonra yeniden dener). Yalnızca bir kısmı başka güne
    aitse (güncelleme toplama sürerken yapıldı; o sorgular önce yeniden sorulur, bkz.
    _eskileri_yeniden_sor) kalan eski satırlar atılır. indeks_zamani boş ya da okunamayan satırlar
    tutulur."""
    gun = indeks_gunleri(df)
    bilinmeyen = gun.isna()
    if bilinmeyen.any():
        log.warning("[%s] %d satırda indeks zamanı yok ya da okunamadı; tutuldu", ad, int(bilinmeyen.sum()))
    eski = (~bilinmeyen & (gun != tarih)).fillna(False).astype(bool)
    if not eski.any():
        return df
    gunler = ", ".join(f"{g[8:10]}.{g[5:7]}.{g[:4]}" for g in sorted(gun[eski].unique()))
    if eski.sum() == (~bilinmeyen).sum():
        log.error("[%s] kaynak yenilenmemiş (indeks günü %s, kayıt günü %s): %d satırın hiçbiri kayıt gününün "
                  "değil; şehir kaydedilmedi, bu deneme başarısız sayıldı", ad, gunler, tarih, int(eski.sum()))
        return None
    log.warning("[%s] %d satır (%%%.1f) başka günün fiyatı (indeks günü %s, kayıt günü %s); çıkarıldı",
                ad, int(eski.sum()), 100 * eski.mean(), gunler, tarih)
    return df[~eski].reset_index(drop=True)


def _durum_yaz(dizin: Path, basarisiz: list[str], yeni_deneme: bool = True) -> None:
    yol = dizin / "durum.json"
    onceki = json.loads(yol.read_text(encoding="utf-8")) if yol.exists() else {}
    deneme = int(onceki.get("deneme", 0)) + (1 if yeni_deneme else 0)
    gecici = yol.with_suffix(".tmp")
    gecici.write_text(json.dumps({"tarih": dizin.name.split("=", 1)[1], "deneme": deneme, "basarisiz": basarisiz,
                                  "guncelleme": datetime.now(TR).isoformat(timespec="seconds")},
                                 ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    gecici.replace(yol)
