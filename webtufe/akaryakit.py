"""Akaryakıt il fiyatlarında eksik günler için kesin çıkarım.

EPDK'nın il servisi (sorguNo 72) yalnızca o anki fiyatları verir; toplanamayan bir günün il fiyatları
sonradan kaynaktan alınamaz. Ama her satır, fiyatın bildirildiği tarihi (gecerlilik_tarihi) taşır.
Eksik gün D'nin bir ildeki fiyatı, o ilin D'den önceki (P) ve sonraki (S) en yakın anlık görüntüsünden
yalnızca şu iki durumda KESİN olarak bilinir (firma x yakıt türü bazında):

  1. P ile S aynı bildirim tarihini ve aynı fiyatı gösteriyor: P ile S arasında fiyat değişmemiş.
  2. S'nin bildirim tarihi P'ninkinden sonra ve D'den önce: değişiklik D'den önce bildirilmiş, D'deki
     görüntü S'yi gösterirdi.

Diğer durumlar doldurulmaz: değişiklik D'de ya da sonra bildirilmiş (D'deki görüntünün hangisini
gösterdiği bilinmez), bildirim tarihi geriye gitmiş (bildirim iptal edilmiş), bildirim tarihi boş,
firma yalnızca bir tarafta var. Kullanıcı 10.12.2026'da yalnızca kesin olanların türetilmesini seçti.

Sınır: "kesin", P ile S arasında yapılıp S'den önce iptal edilen bir bildirim olmadığı varsayımına
dayanır; iki görüntü böyle bir bildirimi göremez. 10.12.2026'da gerçek veride her ara gün tek tek
çıkarılıp yeniden türetildi (11 gün, 67.447 satır): 514 satır (%0,76) yanlış çıktı, hepsi tek durumdan.
08.12 çıkarılınca P = 06.12, S = 10.12 oluyor; LUKOIL'in 07.12 bildirimi 10.12'den önce iptal edildiği
için iki görüntüde de görünmüyor, 74 ilde 08.12'nin fiyatı eski fiyatla dolduruluyor. Diğer 10 günde
yanlış satır yok.

Çıkarım ham veriye (data/ham, değiştirilmez) yazılmaz: data/cikti/akaryakit/il_cikarim.parquet
(kaynak = "cikarim", hangi iki günden çıkarıldığıyla; il_tam = o ilin o günkü bütün firma x yakıt
satırları dolduruldu mu) ve gün bazında özet il_cikarim_ozet.csv. Bütün yakıt türleri için yapılır
(panoda benzin, motorin kullanılır). Her çalışmada ham veriden baştan hesaplanır.
"""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

import pandas as pd

from .ayarlar import CIKTI, HAM

EPDK_DIZIN = HAM / "epdk"
CIKARIM_DIZIN = CIKTI / "akaryakit"
CIKARIM_DOSYASI = CIKARIM_DIZIN / "il_cikarim.parquet"
OZET_DOSYASI = CIKARIM_DIZIN / "il_cikarim_ozet.csv"
SUTUNLAR = ["tarih", "il_kodu", "il_adi", "gecerlilik_tarihi", "yakit_tipi", "il", "firma", "fiyat",
            "onceki_gun", "sonraki_gun", "il_tam", "kaynak"]
# tam_il: bütün satırları doldurulan il; kismi_il: bir kısmı doldurulan il
OZET_SUTUNLAR = ["tarih", "eksik_il", "tam_il", "kismi_il", "doldurulan_satir", "doldurulamayan_satir"]
ANAHTAR = ["firma", "yakit_tipi"]


def _ham_oku(epdk_dizin: Path) -> pd.DataFrame:
    yollar = sorted((epdk_dizin / "akaryakit_il").glob("tarih=*/iller.parquet"))
    if not yollar:
        return pd.DataFrame(columns=SUTUNLAR[:8])
    df = pd.concat([pd.read_parquet(y) for y in yollar], ignore_index=True)
    df["il_kodu"] = df["il_kodu"].astype(int)
    # Servis bazı satırları iki kez döndürüyor (birebir aynı); çıkarımda bir kez sayılır
    return df[SUTUNLAR[:8]].drop_duplicates(ignore_index=True)


def _tekil(g: pd.DataFrame) -> pd.DataFrame:
    """firma x yakıt başına tek (bildirim tarihi, fiyat); birden çok farklı satırı olan anahtar atılır."""
    sayi = g.groupby(ANAHTAR)["fiyat"].transform("size")
    return g[sayi == 1].set_index(ANAHTAR)


def gun_cikarimi(onceki: pd.DataFrame, sonraki: pd.DataFrame, gun: str) -> tuple[pd.DataFrame, int]:
    """Bir ilin P (onceki) ve S (sonraki) görüntülerinden gun için kesin satırlar ve doldurulamayan
    firma x yakıt sayısı. Satırların gecerlilik_tarihi ve tarih alanları YYYY-AA-GG metnidir."""
    p, s = _tekil(onceki), _tekil(sonraki)
    tum = p.index.union(s.index)
    ortak = p.index.intersection(s.index)
    p, s = p.loc[ortak], s.loc[ortak]
    pt, st = p["gecerlilik_tarihi"].fillna(""), s["gecerlilik_tarihi"].fillna("")
    tarihli = (pt != "") & (st != "")          # bildirim tarihi boşsa değişip geri dönmüş olabilir
    degismedi = tarihli & (pt == st) & (p["fiyat"] == s["fiyat"])
    once_degisti = tarihli & (pt < st) & (st < gun)
    kesin = s[degismedi | once_degisti].reset_index()
    return kesin, len(tum) - len(kesin)


def il_cikarimi(epdk_dizin: Path = EPDK_DIZIN) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Ham akaryakıt il verisindeki eksik (gün, il) çiftleri için kesin çıkarım ve gün özeti."""
    ham = _ham_oku(epdk_dizin)
    if ham.empty:
        return pd.DataFrame(columns=SUTUNLAR), pd.DataFrame(columns=OZET_SUTUNLAR)
    ilk, son = date.fromisoformat(ham["tarih"].min()), date.fromisoformat(ham["tarih"].max())
    takvim = [(ilk + timedelta(days=i)).isoformat() for i in range((son - ilk).days + 1)]
    parcalar, ozet = [], {}
    for il, g in ham.groupby("il_kodu"):
        gunler = sorted(g["tarih"].unique())
        var = set(gunler)
        il_adi = g["il_adi"].iloc[0]
        for gun in takvim:
            if gun in var:
                continue
            o = ozet.setdefault(gun, {"eksik_il": 0, "tam_il": 0, "kismi_il": 0, "doldurulan_satir": 0,
                                      "doldurulamayan_satir": 0})
            o["eksik_il"] += 1
            if gun < gunler[0] or gun > gunler[-1]:
                continue                      # bir tarafta görüntü yok: çıkarım yapılamaz
            p_gun = max(x for x in gunler if x < gun)
            s_gun = min(x for x in gunler if x > gun)
            kesin, kalan = gun_cikarimi(g[g["tarih"] == p_gun], g[g["tarih"] == s_gun], gun)
            o["doldurulamayan_satir"] += kalan
            if kesin.empty:
                continue
            o["tam_il" if kalan == 0 else "kismi_il"] += 1
            o["doldurulan_satir"] += len(kesin)
            parcalar.append(kesin.assign(tarih=gun, il_kodu=il, il_adi=il_adi, onceki_gun=p_gun,
                                         sonraki_gun=s_gun, il_tam=kalan == 0, kaynak="cikarim"))
    cikarim = (pd.concat(parcalar, ignore_index=True)[SUTUNLAR].sort_values(["tarih", "il_kodu", "yakit_tipi", "firma"])
               .reset_index(drop=True) if parcalar else pd.DataFrame(columns=SUTUNLAR))
    ozet_df = pd.DataFrame([{"tarih": k, **v} for k, v in sorted(ozet.items())], columns=OZET_SUTUNLAR)
    return cikarim, ozet_df


def cikarim_yaz(epdk_dizin: Path = EPDK_DIZIN, cikti_dizin: Path = CIKARIM_DIZIN) -> dict:
    cikarim, ozet = il_cikarimi(epdk_dizin)
    cikti_dizin.mkdir(parents=True, exist_ok=True)
    for df, ad, yaz in ((cikarim, CIKARIM_DOSYASI.name, "parquet"), (ozet, OZET_DOSYASI.name, "csv")):
        yol = cikti_dizin / ad
        gecici = yol.with_suffix(".tmp")
        df.to_parquet(gecici, index=False) if yaz == "parquet" else df.to_csv(gecici, index=False)
        gecici.replace(yol)
    topla = lambda c: int(ozet[c].sum()) if len(ozet) else 0   # noqa: E731
    return {"satir": len(cikarim), "eksik_il_gun": topla("eksik_il"), "tam_il_gun": topla("tam_il"),
            "kismi_il_gun": topla("kismi_il")}
