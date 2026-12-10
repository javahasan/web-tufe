"""Akaryakıt il fiyatlarında eksik günler: kesin çıkarım (webtufe/akaryakit.py) ve panodaki il tablosu."""

from pathlib import Path

import pandas as pd

from webtufe.akaryakit import cikarim_yaz, gun_cikarimi, il_cikarimi
from webtufe.pano import akaryakit_pano_yaz


def _satir(firma, tarih, fiyat, yakit="Motorin"):
    return {"firma": firma, "yakit_tipi": yakit, "gecerlilik_tarihi": tarih, "fiyat": fiyat, "il": "ANKARA"}


def test_kesin_cikarim_kurallari():
    p = pd.DataFrame([_satir("A", "2026-11-20", 50.0), _satir("B", "2026-11-20", 50.0), _satir("C", "2026-11-20", 50.0),
                      _satir("D", "2026-11-20", 50.0), _satir("E", "2026-11-25", 52.0), _satir("F", "2026-11-20", 50.0),
                      _satir("G", "2026-11-20", 50.0), _satir("G", "2026-11-21", 51.0)])
    s = pd.DataFrame([
        _satir("A", "2026-11-20", 50.0),   # değişmemiş -> kesin
        _satir("B", "2026-11-26", 53.0),   # eksik günden (27) önce bildirilmiş değişiklik -> kesin, yeni fiyat
        _satir("C", "2026-11-27", 54.0),   # eksik gün bildirilmiş: o günkü görüntü bilinmez -> yok
        _satir("D", "2026-11-28", 55.0),   # sonra bildirilmiş: arada başka değişiklik olmuş olabilir -> yok
        _satir("E", "2026-11-20", 50.0),   # bildirim tarihi geri gitmiş (iptal) -> yok
        _satir("G", "2026-11-21", 51.0),   # P'de iki farklı satır -> belirsiz -> yok
        _satir("H", "2026-11-20", 50.0),   # yalnızca S'de -> yok   (F yalnızca P'de -> yok)
    ])
    kesin, kalan = gun_cikarimi(p, s, "2026-11-27")
    assert dict(zip(kesin["firma"], kesin["fiyat"])) == {"A": 50.0, "B": 53.0}
    assert kalan == 6        # C, D, E, F, G, H


def _ham_yaz(dizin: Path, tur: str, tarih: str, satirlar: list[dict]):
    yol = dizin / f"{tur}_il" / f"tarih={tarih}" / "iller.parquet"
    yol.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(satirlar).assign(tarih=tarih, toplama_zamani=f"{tarih}T10:00:00+03:00").to_parquet(yol, index=False)


def _akaryakit(il, ad, fiyat, gecerlilik="2026-11-20", yakit="Motorin", firma="OPET"):
    return {"il_kodu": il, "il_adi": ad, "gecerlilik_tarihi": gecerlilik, "yakit_tipi": yakit, "il": ad.upper(),
            "firma": firma, "fiyat": fiyat}


def _lpg(il, ad, fiyat):
    return {"il_kodu": il, "il_adi": ad, "urun": "Otogaz", "firma": "AYGAZ", "fiyat": fiyat}


def test_il_cikarimi_ve_ozet(tmp_path):
    a = [_akaryakit(6, "Ankara", 50.0), _akaryakit(35, "İzmir", 51.0)]
    _ham_yaz(tmp_path, "akaryakit", "2026-11-24", a)
    _ham_yaz(tmp_path, "akaryakit", "2026-11-25", a[:1])                 # İzmir eksik
    _ham_yaz(tmp_path, "akaryakit", "2026-11-25", a[:1] + a[:1])         # aynı satır iki kez (servis böyle döndürüyor)
    _ham_yaz(tmp_path, "akaryakit", "2026-11-27", a)                     # 26 hiç yok
    cikarim, ozet = il_cikarimi(tmp_path)
    assert sorted(zip(cikarim["tarih"], cikarim["il_kodu"])) == [("2026-11-25", 35), ("2026-11-26", 6), ("2026-11-26", 35)]
    assert (cikarim["kaynak"] == "cikarim").all() and (cikarim["fiyat"] == cikarim["il_kodu"].map({6: 50.0, 35: 51.0})).all()
    r = cikarim[(cikarim["tarih"] == "2026-11-25")].iloc[0]
    assert (r["onceki_gun"], r["sonraki_gun"], r["il_adi"]) == ("2026-11-24", "2026-11-27", "İzmir")
    assert ozet.set_index("tarih")["eksik_il"].to_dict() == {"2026-11-25": 1, "2026-11-26": 2}
    assert ozet["doldurulamayan_satir"].sum() == 0 and ozet["tam_il"].sum() == 3 and cikarim["il_tam"].all()
    s = cikarim_yaz(tmp_path, tmp_path / "cikti")
    assert (s["satir"], s["eksik_il_gun"], s["tam_il_gun"], s["kismi_il_gun"]) == (3, 3, 3, 0)
    assert (tmp_path / "cikti" / "il_cikarim.parquet").exists()


def test_kismi_ve_tarihsiz_cikarim(tmp_path):
    p = [_akaryakit(6, "Ankara", 50.0, firma="A"), _akaryakit(6, "Ankara", 50.0, firma="B"),
         _akaryakit(6, "Ankara", 50.0, firma="C", gecerlilik=None)]
    s = [_akaryakit(6, "Ankara", 50.0, firma="A"), _akaryakit(6, "Ankara", 55.0, firma="B", gecerlilik="2026-11-25"),
         _akaryakit(6, "Ankara", 50.0, firma="C", gecerlilik=None)]
    _ham_yaz(tmp_path, "akaryakit", "2026-11-24", p)
    _ham_yaz(tmp_path, "akaryakit", "2026-11-26", s)
    cikarim, ozet = il_cikarimi(tmp_path)
    # B: değişiklik eksik günde (25) bildirilmiş -> yok; C: bildirim tarihi boş -> yok; yalnızca A
    assert cikarim["firma"].tolist() == ["A"] and not cikarim["il_tam"].any()
    assert ozet[["tam_il", "kismi_il", "doldurulamayan_satir"]].iloc[0].tolist() == [0, 1, 2]


def test_bos_veride_cikarim(tmp_path):
    cikarim, ozet = il_cikarimi(tmp_path)
    assert cikarim.empty and ozet.empty


def test_pano_il_tablosu_eksik_ilde_en_yakin_gunu_kullanir(tmp_path):
    epdk = tmp_path / "epdk"
    benzin = "Kurşunsuz Benzin 95 Oktan"
    b = lambda il, ad, f: _akaryakit(il, ad, f, yakit=benzin)   # noqa: E731
    _ham_yaz(epdk, "akaryakit", "2026-10-25", [b(6, "Ankara", 40.0)])
    _ham_yaz(epdk, "akaryakit", "2026-11-26", [b(6, "Ankara", 50.0), b(35, "İzmir", 51.0)])
    _ham_yaz(epdk, "akaryakit", "2026-11-28", [b(6, "Ankara", 50.0)])            # son gün yarım: İzmir yok
    _ham_yaz(epdk, "lpg", "2026-11-27", [_lpg(6, "Ankara", 30.0), _lpg(35, "İzmir", 31.0)])
    _ham_yaz(epdk, "lpg", "2026-11-28", [_lpg(6, "Ankara", 30.5)])                # İzmir yok
    _ham_yaz(epdk, "lpg", "2026-11-20", [_lpg(41, "Kocaeli", 29.0)])              # 3 günden eski: gösterilmez
    ek = {"onceki_gun": "2026-10-20", "sonraki_gun": "2026-11-26", "kaynak": "cikarim"}
    cikarim = tmp_path / "cikarim.parquet"
    pd.DataFrame([
        {**b(6, "Ankara", 45.0), "tarih": "2026-10-27", "il_tam": True, **ek},     # ham 25'i varken kullanılmaz
        {**b(35, "İzmir", 44.0), "tarih": "2026-10-27", "il_tam": True, **ek},     # İzmir'in ham günü yok: kullanılır
        {**b(41, "Kocaeli", 43.0), "tarih": "2026-10-27", "il_tam": False, **ek},  # kısmi çıkarım: kullanılmaz
    ]).to_parquet(cikarim, index=False)
    akaryakit_pano_yaz(tmp_path / "pano", epdk, cikarim)
    d = pd.read_csv(tmp_path / "pano" / "akaryakit_il.csv", dtype={"tarih": str, "once_tarih": str})
    s = d.set_index(["yakit", "il_kodu"])
    assert (s.loc[("Benzin", 6), "tarih"], s.loc[("Benzin", 6), "ortanca"]) == ("2026-11-28", 50.0)
    assert (s.loc[("Benzin", 35), "tarih"], s.loc[("Benzin", 35), "ortanca"]) == ("2026-11-26", 51.0)
    assert (s.loc[("Otogaz", 35), "tarih"], s.loc[("Otogaz", 35), "ortanca"]) == ("2026-11-27", 31.0)
    assert ("Otogaz", 41) not in s.index
    # 30 gün önceyle karşılaştırma (hedef 29.10, 7 gün pencere) her il için ayrı gün
    assert (s.loc[("Benzin", 6), "once_tarih"], s.loc[("Benzin", 6), "degisim"]) == ("2026-10-25", 25.0)
    assert (s.loc[("Benzin", 35), "once_tarih"], s.loc[("Benzin", 35), "once_ortanca"]) == ("2026-10-27", 44.0)
    assert pd.isna(s.loc[("Otogaz", 6), "once_tarih"])


def test_pano_eski_cikarim_dosyasini_yok_sayar(tmp_path):
    epdk = tmp_path / "epdk"
    _ham_yaz(epdk, "akaryakit", "2026-11-28", [_akaryakit(6, "Ankara", 50.0, yakit="Motorin")])
    eski = tmp_path / "eski.parquet"
    pd.DataFrame([{**_akaryakit(35, "İzmir", 44.0), "tarih": "2026-11-27", "kaynak": "cikarim"}]).to_parquet(eski)
    akaryakit_pano_yaz(tmp_path / "pano", epdk, eski)
    assert pd.read_csv(tmp_path / "pano" / "akaryakit_il.csv")["il_kodu"].tolist() == [6]
