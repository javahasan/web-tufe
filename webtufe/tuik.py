"""TÜİK veri portalından TÜFE sepeti, ağırlıklar ve resmi endeksleri çeker.

Kaynak: databrowser2.tuik.gov.tr (TÜİK Dağıtım Yönetim Sistemi). Veri JSON-stat
biçiminde gelir; Türkçe etiketler için `UserLang: tr` başlığı gerekir.

Kullanılan veri setleri:
  DF_TUFE_SDMX_TT04  TÜFE mal ve hizmet sepeti ve ağırlıklar (COICOP 2018)
  DF_TUFE_SDMX_TT02  COICOP 2018 alt sınıflarına göre aylık/yıllık değişim
  DF_TUFE_SDMX_TT10  TÜFE ve değişim oranları

Yıl geçişi: yeni yılın sepeti indirilince `sepet_karsilastir` önceki yılla farkı raporlar
(eklenen/çıkarılan maddeler, yeni sepette olmayan eşleme kuralı kodları, ana grup ağırlıkları,
hiyerarşi farkları). `webtufe sepet` bunu indirmeden sonra kendiliğinden yazdırır; ağ gerektirmeyen
`webtufe sepet-karsilastir --yil <yıl>` aynı raporu data/referans'tan üretir.
"""

from __future__ import annotations

import logging
import re
from datetime import date
from pathlib import Path

import pandas as pd
import requests

from .ayarlar import REFERANS

log = logging.getLogger(__name__)

API = "https://databrowser2.tuik.gov.tr/api/core/nodes/1/datasets/{akis}/data"
BASLIK = {"Content-Type": "application/json", "UserLang": "tr", "User-Agent": "webtufe/0.1"}


def jsonstat_cek(akis: str, zaman_asimi: float = 120) -> tuple[pd.DataFrame, dict]:
    """Bir TÜİK veri akışını düz tabloya çevirir.

    Dönüş: (tablo, etiketler). Tabloda her boyut için bir sütun ve `deger`
    sütunu bulunur. Boş hücreler (TÜİK'in yayımlamadığı değerler) NaN olur;
    satır yine de döner, çünkü sepet üyeliği bu boş hücrelerden anlaşılır.
    """
    url = API.format(akis=akis)
    r = requests.post(url, json=[], headers=BASLIK, timeout=zaman_asimi)
    r.raise_for_status()
    d = r.json()
    ids, boyut = d["id"], d["size"]
    dim = d["dimension"]

    def anahtarlar(k):
        idx = dim[k]["category"]["index"]
        return idx if isinstance(idx, list) else sorted(idx, key=idx.get)

    K = {k: anahtarlar(k) for k in ids}
    etiket = {k: dim[k]["category"].get("label", {}) for k in ids}
    cocuk = {k: dim[k]["category"].get("child", {}) for k in ids}

    adim = []
    acc = 1
    for s in reversed(boyut):
        adim.insert(0, acc)
        acc *= s

    satirlar = []
    for duz, v in d["value"].items():
        duz = int(duz)
        kayit = {}
        for k, st, s in zip(ids, adim, boyut):
            kayit[k] = K[k][(duz // st) % s]
        kayit["deger"] = float(v) if v not in ("", None) else float("nan")
        satirlar.append(kayit)
    return pd.DataFrame(satirlar), {"etiket": etiket, "cocuk": cocuk}


def sepet_cek(yil: int) -> pd.DataFrame:
    """Verilen yılın TÜFE sepetini madde düzeyinde döndürür.

    TÜİK 2026'dan itibaren ağırlıkları alt sınıf (5'li) düzeyinde yayımlıyor,
    madde (7'li) ağırlığı yayımlamıyor. Web TÜFE madde içi dağılım için eski
    madde ağırlıklarını kullanmış; biz varsayılan olarak alt sınıf ağırlığını
    alt sınıftaki maddelere eşit dağıtıyoruz. `config/madde_agirliklari.csv`
    varsa oradaki madde payları kullanılır (bkz. agirliklari_uygula).
    """
    tablo, meta = jsonstat_cek("TR,DF_TUFE_SDMX_TT04,1.0")
    etiket = meta["etiket"]["COICOP_2018"]
    yil_s = str(yil)
    t = tablo[tablo["TIME_PERIOD"] == yil_s]
    if t.empty:
        raise ValueError(f"TÜİK {yil} sepetini henüz yayımlamamış.")

    maddeler = t[t["SINIFLAMA_DUZEYI"] == "7"]["COICOP_2018"].unique()
    alt_sinif_agirlik = (
        t[t["SINIFLAMA_DUZEYI"] == "5"].set_index("COICOP_2018")["deger"].to_dict()
    )
    satir = []
    for m in sorted(maddeler):
        alt = m[:5]
        satir.append(
            {
                "yil": yil,
                "madde_kodu": m,
                "madde_adi": etiket.get(m, ""),
                "alt_sinif_kodu": alt,
                "alt_sinif_adi": etiket.get(alt, ""),
                "sinif_kodu": m[:4],
                "sinif_adi": etiket.get(m[:4], ""),
                "grup_kodu": m[:3],
                "grup_adi": etiket.get(m[:3], ""),
                "ana_grup_kodu": m[:2],
                "ana_grup_adi": etiket.get(m[:2], ""),
                "alt_sinif_agirlik": alt_sinif_agirlik.get(alt, float("nan")),
            }
        )
    sepet = pd.DataFrame(satir)
    eksik = sepet[sepet["alt_sinif_agirlik"].isna()]
    if not eksik.empty:
        log.warning("Ağırlığı olmayan alt sınıflar: %s", sorted(eksik["alt_sinif_kodu"].unique()))
    return sepet


def agirliklari_uygula(sepet: pd.DataFrame, madde_paylari: pd.DataFrame | None = None) -> pd.DataFrame:
    """Alt sınıf ağırlığını maddelere dağıtır; `agirlik` sütunu toplamı 100 olur.

    madde_paylari: [madde_kodu, pay] tablosu (alt sınıf içi göreli pay). Verilmeyen
    maddeler alt sınıf içinde eşit pay alır.
    """
    s = sepet.copy()
    s["pay"] = 1.0
    if madde_paylari is not None and not madde_paylari.empty:
        p = madde_paylari.set_index("madde_kodu")["pay"]
        s.loc[s["madde_kodu"].isin(p.index), "pay"] = s["madde_kodu"].map(p)
    s["pay"] = s["pay"] / s.groupby("alt_sinif_kodu")["pay"].transform("sum")
    s["agirlik"] = s["alt_sinif_agirlik"] * s["pay"]
    s["agirlik"] = s["agirlik"] / s["agirlik"].sum() * 100
    return s.drop(columns="pay")


def sepeti_kaydet(yil: int) -> pd.DataFrame:
    from .ayarlar import CONFIG

    sepet = sepet_cek(yil)
    paylar_yolu = CONFIG / "madde_agirliklari.csv"
    paylar = pd.read_csv(paylar_yolu, dtype={"madde_kodu": str}) if paylar_yolu.exists() else None
    sepet = agirliklari_uygula(sepet, paylar)
    REFERANS.mkdir(parents=True, exist_ok=True)
    yol = REFERANS / f"sepet_{yil}.csv"
    sepet.to_csv(yol, index=False)
    log.info("%s: %d madde, %d alt sınıf -> %s", yil, len(sepet), sepet["alt_sinif_kodu"].nunique(), yol)
    return sepet


KOD_SUTUNLARI = ["madde_kodu", "alt_sinif_kodu", "sinif_kodu", "grup_kodu", "ana_grup_kodu"]
# (ay, gün): yılın sepeti bu güne kadar yoksa `webtufe bakim` yalnızca bilgi verir, bu günden sonra
# dikkat ister. TÜİK yeni ağırlıkları Ocak TÜFE'siyle (Şubat'ın ilk iş günlerinde) yayımlar.
SEPET_BEKLEME_SONU = (2, 10)
_SEPET_ADI = re.compile(r"sepet_(\d{4})\.csv")


def sepet_yillari(referans: Path | None = None) -> list[int]:
    """data/referans'ta sepeti bulunan yıllar (sepet_<yıl>.csv), artan sırada."""
    yollar = (referans or REFERANS).glob("sepet_*.csv")
    return sorted(int(m.group(1)) for y in yollar if (m := _SEPET_ADI.fullmatch(y.name)))


def sepet_oku(yil: int, referans: Path | None = None) -> pd.DataFrame:
    # Kodlar metin olarak okunur: "01" gibi baştaki sıfırlar korunmalı
    return pd.read_csv((referans or REFERANS) / f"sepet_{yil}.csv", dtype={c: str for c in KOD_SUTUNLARI})


def sepet_karsilastir(onceki: pd.DataFrame, yeni: pd.DataFrame, kural_kodlari: set[str] | None = None) -> dict:
    """İki yılın sepetini karşılaştırır (yıl geçişi denetimi).

    kural_kodlari: eşleme kurallarındaki madde kodları; yeni sepette olmayanlar endeksten sessizce
    düşeceği için ayrıca listelenir (TÜİK madde kodunu değiştirdiyse kural güncellenmeli).
    """
    from .gostergeler import hiyerarsi_farklari

    o, y = onceki.set_index("madde_kodu"), yeni.set_index("madde_kodu")
    oy, yy = int(onceki["yil"].iloc[0]), int(yeni["yil"].iloc[0])
    sut = ["madde_adi", "agirlik"]
    eklenen = y.loc[sorted(set(y.index) - set(o.index)), sut].reset_index()
    cikarilan = o.loc[sorted(set(o.index) - set(y.index)), sut].reset_index()
    kural = set(kural_kodlari or ())
    kural_eksik = sorted(kural - set(y.index))
    adlar = pd.concat([y["madde_adi"], o["madde_adi"]])
    adlar = adlar[~adlar.index.duplicated()]
    ana = pd.DataFrame({
        "ana_grup_adi": pd.concat([onceki, yeni]).drop_duplicates("ana_grup_kodu", keep="last")
        .set_index("ana_grup_kodu")["ana_grup_adi"],
        "onceki": onceki.groupby("ana_grup_kodu")["agirlik"].sum(),
        "yeni": yeni.groupby("ana_grup_kodu")["agirlik"].sum(),
    }).fillna({"onceki": 0.0, "yeni": 0.0}).sort_index()
    ana["fark"] = ana["yeni"] - ana["onceki"]
    return {
        "onceki_yil": oy, "yeni_yil": yy,
        "madde_sayisi": (len(o), len(y)),
        "eklenen": eklenen, "cikarilan": cikarilan,
        "kural_eksik": pd.DataFrame({"madde_kodu": kural_eksik,
                                     "madde_adi": [adlar.get(k, "") for k in kural_eksik]}),
        "kural_agirlik": (float(o.loc[o.index.isin(kural), "agirlik"].sum()),
                          float(y.loc[y.index.isin(kural), "agirlik"].sum())) if kural else None,
        "ana_grup": ana.reset_index(names="ana_grup_kodu"),
        "toplam": (float(o["agirlik"].sum()), float(y["agirlik"].sum())),
        "hiyerarsi": hiyerarsi_farklari(pd.concat([onceki.assign(yil=oy), yeni.assign(yil=yy)])),
    }


def karsilastirma_metni(k: dict) -> str:
    """sepet_karsilastir sonucunun kısa Türkçe raporu."""
    oy, yy = k["onceki_yil"], k["yeni_yil"]
    sat = [f"TÜİK sepeti karşılaştırması: {oy} -> {yy}",
           f"Madde sayısı: {k['madde_sayisi'][0]} -> {k['madde_sayisi'][1]} "
           f"(eklenen {len(k['eklenen'])}, çıkarılan {len(k['cikarilan'])})"]
    if k["kural_agirlik"] is not None:
        sat.append(f"Eşleme kuralı olan maddelerin ağırlığı: %{k['kural_agirlik'][0]:.2f} -> %{k['kural_agirlik'][1]:.2f}")
    if len(k["kural_eksik"]):
        sat.append(f"DİKKAT: eşleme kurallarındaki {len(k['kural_eksik'])} madde kodu {yy} sepetinde yok; bu maddeler "
                   f"{yy} sepetiyle endekse girmez. Kod değiştiyse config/eslestirme_*.yaml güncellenmeli:")
        sat += [f"  {r.madde_kodu} {r.madde_adi}" for r in k["kural_eksik"].itertuples()]
    else:
        sat.append(f"Eşleme kurallarındaki bütün madde kodları {yy} sepetinde var.")
    for baslik, df in [("Eklenen maddeler", k["eklenen"]), ("Çıkarılan maddeler", k["cikarilan"])]:
        if len(df):
            sat.append(f"{baslik}:")
            sat += [f"  {r.madde_kodu} {r.madde_adi} (ağırlık {r.agirlik:.3f})" for r in df.itertuples()]
    sat.append(f"Ana grup ağırlıkları (%, {oy} -> {yy}):")
    sat += [f"  {r.ana_grup_kodu} {str(r.ana_grup_adi)[:40]:<41}{r.onceki:7.2f} -> {r.yeni:6.2f}  ({r.fark:+.2f})"
            for r in k["ana_grup"].itertuples()]
    sat.append(f"Toplam ağırlık: {k['toplam'][0]:.2f} -> {k['toplam'][1]:.2f}")
    if k["hiyerarsi"]:
        sat.append(f"Hiyerarşi farkları ({len(k['hiyerarsi'])}):")
        sat += [f"  {f}" for f in k["hiyerarsi"]]
    else:
        sat.append("Hiyerarşi farkı yok.")
    return "\n".join(sat)


def sepet_denetimi(bugun: date, referans: Path | None = None,
                   kural_kodlari: set[str] | None = None) -> list[tuple[bool, str]]:
    """Tarihe bağlı sepet bakımı (ağ gerektirmez): [(dikkat gerekiyor mu, kısa metin)].

    Yılın sepeti yoksa endeks önceki yılın ağırlıklarıyla hesaplanıyor demektir. TÜİK yeni
    ağırlıkları Ocak TÜFE'siyle Şubat başında yayımlar; iş akışı her gün indirmeyi dener. Bu yüzden
    SEPET_BEKLEME_SONU'na (10 Şubat) kadar sepetin olmaması olağandır ve yalnızca bilgi satırıdır
    (Mac tetikleyicisi her gün bildirmesin); o günden sonra da yoksa indirme çalışmıyor olabilir: dikkat.
    """
    yillar = sepet_yillari(referans)
    y = bugun.year
    if not yillar:
        return [(True, f"TÜİK sepeti yok: webtufe sepet --yil {y}")]
    k = []
    if y in yillar:
        ek = f"; {y + 1} sepeti Şubat başında Ocak TÜFE'siyle beklenir (iş akışı kendisi indirir)" \
            if bugun.month >= 11 else ""
        k.append((False, f"{y} TÜİK sepeti var{ek}."))
    else:
        onceki = max((x for x in yillar if x < y), default=yillar[0])
        if bugun < date(y, *SEPET_BEKLEME_SONU):
            k.append((False, f"{y} TÜİK sepeti henüz yok; iş akışı her gün dener. TÜİK Şubat başında Ocak "
                             f"TÜFE'siyle yayımlar; o zamana kadar {onceki} ağırlıkları kullanılıyor, gelince {y} "
                             f"günleri yeniden hesaplanır (elle: webtufe sepet --yil {y})."))
        else:
            k.append((True, f"{y} TÜİK sepeti hâlâ yok; {onceki} ağırlıkları kullanılıyor. TÜİK Şubat başında "
                            f"yayımlamış olmalıydı; indirme çalışmıyor olabilir: webtufe sepet --yil {y}"))
    if kural_kodlari:
        son = yillar[-1]
        eksik = set(kural_kodlari) - set(sepet_oku(son, referans)["madde_kodu"])
        if eksik:
            k.append((True, f"Eşleme kurallarındaki {len(eksik)} madde kodu {son} sepetinde yok; bu maddeler "
                            f"endeksten düşer. Ayrıntı: webtufe sepet-karsilastir --yil {son}"))
    return k


def alt_sinif_degisimleri_cek() -> pd.DataFrame:
    """TÜİK alt sınıf aylık/yıllık değişim oranları (karşılaştırma için)."""
    tablo, meta = jsonstat_cek("TR,DF_TUFE_SDMX_TT02,1.0")
    tablo["ad"] = tablo["COICOP_2018"].map(meta["etiket"]["COICOP_2018"])
    return tablo


def resmi_tufe_cek() -> pd.DataFrame:
    """TÜİK TÜFE endeks ve değişim oranları (karşılaştırma için)."""
    tablo, meta = jsonstat_cek("TR,DF_TUFE_SDMX_TT10,1.0")
    for k, lab in meta["etiket"].items():
        if k in tablo.columns and k not in ("TIME_PERIOD",):
            tablo[k + "_ad"] = tablo[k].map(lab)
    return tablo
