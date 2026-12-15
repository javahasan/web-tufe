"""Saatlik elektrik tüketiminden (EPİAŞ, Türkiye geneli) hareketlilikle aynı düzende göstergeler.

Trafik indeksiyle karşılaştırılabilsin diye aynı takvim ve aynı saat pencereleri kullanılır
(webtufe.mobilite): gün tipi (iş günü, cumartesi, pazar, resmi tatil), "temiz" gün tanımı (tatil,
arife, bayram çevresi değil; okul durumu biliniyor) ve pencereler (iş günü 06-09, 10-15, 16-19,
20-23; hafta sonu 11-19, 20-23). Pencere değeri, penceredeki saatlik tüketimin ortalamasıdır
(MWh/saat). Bunlara ek olarak günün 24 saatlik toplamı ("gun_toplam", MWh) hesaplanır.

Karşılaştırmalar trafikteki gibidir:
  yillik_degisim  52 hafta önceki aynı haftanın günü ve ±1 haftasının (temiz, aynı okul durumu) ortancasına göre %
  kisa_sapma      son 8 haftadaki aynı haftanın günlerinin ortancasına göre %
  bayram_yillik_degisim  bayram günlerinin toplam tüketimi, geçen yılın aynı bayramının günlerine göre %
                         (bayram haftaları temiz günü olmadığı için ilk iki karşılaştırmadan düşer)

Sınırlar: tüketim Türkiye genelidir (trafik yalnızca İstanbul). Sıcaklık (ısıtma, soğutma) ve
sanayi üretimi tüketimi güçlü biçimde etkiler; hava düzeltmesi yoktur. Gerçek zamanlı tüketim
sonradan uzlaştırma verisiyle küçük farklar gösterebilir.

Çıktı (data/cikti/elektrik/):
  pencereler.csv  tarih, pencere, deger, yillik_degisim, kisa_sapma, gun tipi ve takvim bilgisi
  haftalik.csv    hafta, hafta_basi, gun_toplam_yillik_degisim, gun_toplam_kisa_sapma, <pencere>_yillik_degisim, temiz_gun
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pandas as pd

from . import mobilite as m
from .ayarlar import CIKTI, HAM

SAATLIK = HAM / "epias" / "tuketim_saatlik.csv"
CIKIS = CIKTI / "elektrik"
TOPLAM = "gun_toplam"


def gun_toplamlari(saatlik: pd.DataFrame, gunler: pd.DataFrame) -> pd.DataFrame:
    """Yalnızca 24 saati de olan günlerin toplam tüketimi (MWh)."""
    s = saatlik.copy()
    z = pd.to_datetime(s["zaman"])
    s["tarih"], s["saat"] = z.dt.date, z.dt.hour
    g = s.groupby("tarih").agg(deger=("indeks", "sum"), saat=("saat", "nunique"))
    g = g[(g["saat"] == 24) & g.index.isin(gunler.index)]
    tur = ["tatil" if gunler.at[t, "gun_tipi"] == "tatil" else "toplam" for t in g.index]
    return pd.DataFrame({"tarih": g.index, "pencere": TOPLAM, "tur": tur, "deger": g["deger"].round(1).values})


def haftalik_ozet(p: pd.DataFrame, gunler: pd.DataFrame) -> pd.DataFrame:
    """ISO haftası başına temiz günlerin ortalama yıllık değişimi (pencere pencere ve gün toplamı)."""
    d = p.merge(gunler[["temiz"]], left_on="tarih", right_index=True)
    d = d[d["temiz"] & (d["tur"] != "tatil")].copy()
    if d.empty:
        return pd.DataFrame()
    t = pd.to_datetime(d["tarih"])
    iso = t.dt.isocalendar()
    d["hafta"] = iso["year"].astype(str) + "-W" + iso["week"].astype(str).str.zfill(2)
    d["hafta_basi"] = (t - pd.to_timedelta(t.dt.day_of_week, unit="D")).dt.strftime("%Y-%m-%d")
    anahtar = ["hafta", "hafta_basi"]
    toplam = d[d["pencere"] == TOPLAM].groupby(anahtar)[["yillik_degisim", "kisa_sapma"]].mean()
    toplam.columns = [f"{TOPLAM}_{c}" for c in toplam.columns]
    pen = d[d["pencere"] != TOPLAM].pivot_table(index=anahtar, columns="pencere", values="yillik_degisim")
    pen.columns = [f"{c}_yillik_degisim" for c in pen.columns]
    o = toplam.join(pen, how="outer")
    o["temiz_gun"] = d[d["pencere"] == TOPLAM].groupby(anahtar)["tarih"].nunique()
    return o.round(2).reset_index()


def hesapla(saatlik_yol: Path | None = None, cikis: Path | None = None, takvim: m.Takvim | None = None,
            bugun: date | None = None) -> dict:
    saatlik = pd.read_csv(saatlik_yol or SAATLIK, dtype={"zaman": str}).rename(columns={"tuketim_mwh": "indeks"})
    takvim = takvim or m.takvim_yukle()
    m.takvim_uyar(takvim, bugun)     # trafikle aynı takvim: son gün geçince yıllık karşılaştırmalar boşalır
    gunler = m.gun_bilgisi(sorted(pd.to_datetime(saatlik["zaman"]).dt.date.unique()), takvim)
    p = pd.concat([m.pencere_degerleri(saatlik, gunler), gun_toplamlari(saatlik, gunler)], ignore_index=True)
    p = m.bazlari_ekle(p, gunler)
    h = m.bayram_ekle(haftalik_ozet(p, gunler), p, takvim, TOPLAM)            # bayram günlerinin toplam tüketimi
    p = p.merge(gunler.drop(columns=["haftanin_gunu"]), left_on="tarih", right_index=True).sort_values(["tarih", "pencere"])
    cikis = cikis or CIKIS
    cikis.mkdir(parents=True, exist_ok=True)
    p["tarih"] = p["tarih"].astype(str)
    p.to_csv(cikis / "pencereler.csv", index=False)
    h.to_csv(cikis / "haftalik.csv", index=False)
    return {"gun": len(gunler), "pencere_satiri": len(p), "hafta": len(h), "son_gun": p["tarih"].max() if len(p) else None}
