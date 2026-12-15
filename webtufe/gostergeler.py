"""Endeks serilerinin (genel, COICOP düzeyleri, özel göstergeler) madde üyelikleri."""

from __future__ import annotations

import logging
from dataclasses import dataclass

import pandas as pd
import yaml

from .ayarlar import CONFIG

log = logging.getLogger(__name__)

# (düzey, kod sütunu, ad sütunu); COICOP kodları önekle iç içe (madde 7, alt sınıf 5, sınıf 4, grup 3, ana grup 2)
DUZEYLER = [
    ("ana_grup", "ana_grup_kodu", "ana_grup_adi"),
    ("grup", "grup_kodu", "grup_adi"),
    ("sinif", "sinif_kodu", "sinif_adi"),
    ("alt_sinif", "alt_sinif_kodu", "alt_sinif_adi"),
]


@dataclass
class Seri:
    kod: str
    ad: str
    duzey: str          # genel | ana_grup | grup | sinif | alt_sinif | ozel | madde
    maddeler: frozenset


def _kumede(kod: str, onekler: list[str]) -> bool:
    """Önek listesine üyelik; "!" ile başlayan önekler kümeden çıkarır."""
    arti = [o for o in onekler if not o.startswith("!")]
    eksi = [o[1:] for o in onekler if o.startswith("!")]
    return any(kod.startswith(o) for o in arti) and not any(kod.startswith(o) for o in eksi)


def hiyerarsi_farklari(sepet: pd.DataFrame) -> list[str]:
    """Sepet yılları arasındaki hiyerarşi farkları (`yil` sütunu gerekir; tek yılda boş liste).

    Bakılanlar: aynı maddenin üst kodları, aynı kodun adı ve bir yılda olup diğerinde olmayan üst
    düzey kodlar (o seri sepette olmadığı yıllarda ağırlıksız kalır ve düz devam eder).
    Eklenen/çıkarılan maddeler sepet değişikliğidir, burada sayılmaz (bkz. tuik.sepet_karsilastir).
    """
    if "yil" not in sepet.columns or sepet["yil"].nunique() < 2:
        return []
    yillar = sorted(sepet["yil"].unique())
    fark = []
    ust = [k for _, k, _ in DUZEYLER if k in sepet.columns]
    n = sepet.groupby("madde_kodu")[ust].nunique()
    for m in n[(n > 1).any(axis=1)].index:
        fark.append(f"madde {m}: üst kodları yıllara göre farklı")
    for duzey, k, a in [("madde", "madde_kodu", "madde_adi")] + DUZEYLER:
        if k not in sepet.columns or a not in sepet.columns:
            continue
        adlar = sepet.drop_duplicates(["yil", k]).groupby(k)[a].nunique()
        for kod in adlar[adlar > 1].index:
            fark.append(f"{duzey} {kod}: adı yıllara göre farklı")
        if duzey == "madde":
            continue
        kodlar = {y: set(sepet.loc[sepet["yil"] == y, k]) for y in yillar}
        for y in yillar:
            eksik = sorted(set().union(*kodlar.values()) - kodlar[y])
            if eksik:
                fark.append(f"{duzey}: {y} sepetinde olmayan kodlar {', '.join(map(str, eksik))}")
    return fark


def serileri_olustur(sepet: pd.DataFrame) -> list[Seri]:
    """sepet: tüm yılların sepetlerinin birleşimi [madde_kodu, madde_adi, ... ad sütunları].

    Yıllar arasında hiyerarşi değişirse (ad, üst kod ya da düzey kodu) UYARI yazılır; seriler son
    yılın adlarıyla kurulur.
    """
    if "yil" in sepet.columns:
        sepet = sepet.sort_values("yil", kind="stable")
    farklar = hiyerarsi_farklari(sepet)
    if farklar:
        log.warning("Sepet yılları arasında %d hiyerarşi farkı var; seriler son yılın adlarıyla kuruluyor "
                    "(ayrıntı: webtufe sepet-karsilastir). İlkleri: %s", len(farklar), "; ".join(farklar[:5]))
    s = sepet.drop_duplicates("madde_kodu", keep="last")
    tum = frozenset(s["madde_kodu"])
    seriler = [Seri("TUFE", "Genel endeks", "genel", tum)]

    for duzey, kod_sut, ad_sut in DUZEYLER:
        # Kodun adı son yılın sepetinden: adı değişen kod iki ayrı seri (aynı kodla) üretmesin
        son_ad = sepet.drop_duplicates(kod_sut, keep="last").set_index(kod_sut)[ad_sut]
        s_ad = s.assign(**{ad_sut: s[kod_sut].map(son_ad)})
        for (kod, ad), g in s_ad.groupby([kod_sut, ad_sut]):
            seriler.append(Seri(str(kod), str(ad), duzey, frozenset(g["madde_kodu"])))

    tanim = yaml.safe_load((CONFIG / "ozel_gostergeler.yaml").read_text(encoding="utf-8"))
    kumeler = tanim["kumeler"]
    for g in tanim["gostergeler"]:
        dahil = [kumeler[k] for k in g.get("dahil", [])]
        haric = [kumeler[k] for k in g.get("haric", [])]
        uyeler = frozenset(
            m for m in tum
            if (not dahil or any(_kumede(m, k) for k in dahil)) and not any(_kumede(m, k) for k in haric)
        )
        seriler.append(Seri(g["kod"], g["ad"], "ozel", uyeler))

    for _, r in s.iterrows():
        seriler.append(Seri(r["madde_kodu"], r["madde_adi"], "madde", frozenset([r["madde_kodu"]])))
    return seriler
