"""Endeks matematiği testleri (sentetik veri)."""

import math

import numpy as np
import pandas as pd
import pytest

from webtufe.ayarlar import EndeksAyarlari
from webtufe.endeks import aylik, hesapla, kaynak_kesintileri, madde_endeksleri, madde_gunluk_ozet, toplulastir
from webtufe.gostergeler import Seri


def _ham_yaz(tmp_path, satirlar):
    df = pd.DataFrame(satirlar, columns=["tarih", "konum", "zincir", "urun_id", "fiyat"])
    df["baslik"] = df["urun_id"]
    df["ana_kategori"] = "x"
    df["marka"] = ""
    df["miktar"] = ""
    for t, g in df.groupby("tarih"):
        d = tmp_path / f"tarih={t}"
        d.mkdir(parents=True, exist_ok=True)
        g.to_parquet(d / "konum=a.parquet", index=False)
    return str(tmp_path / "*" / "*.parquet")


def test_jevons_madde_ici_geometrik_ortalama(tmp_path):
    ayar = EndeksAyarlari()
    desen = _ham_yaz(tmp_path, [
        ("2026-01-01", "a", "z1", "u1", 10.0),
        ("2026-01-01", "a", "z1", "u2", 20.0),
        ("2026-01-02", "a", "z1", "u1", 11.0),   # +%10
        ("2026-01-02", "a", "z1", "u2", 24.2),   # +%21
    ])
    esleme = pd.DataFrame({"urun_id": ["u1", "u2"], "madde_kodu": ["m1", "m1"]})
    ozet = madde_gunluk_ozet(desen, esleme, ayar)
    tarihler, maddeler, I, aktif = madde_endeksleri(ozet, ayar)
    beklenen = 100 * math.sqrt(1.10 * 1.21)
    assert I[1, 0] == pytest.approx(beklenen)
    assert aktif.all()


def test_aykiri_oran_atilir(tmp_path):
    ayar = EndeksAyarlari(aykiri_oran_siniri=2.5)
    desen = _ham_yaz(tmp_path, [
        ("2026-01-01", "a", "z1", "u1", 10.0),
        ("2026-01-01", "a", "z1", "u2", 10.0),
        ("2026-01-02", "a", "z1", "u1", 11.0),
        ("2026-01-02", "a", "z1", "u2", 100.0),  # x10: hatalı fiyat
    ])
    esleme = pd.DataFrame({"urun_id": ["u1", "u2"], "madde_kodu": ["m1", "m1"]})
    ozet = madde_gunluk_ozet(desen, esleme, ayar)
    _, _, I, _ = madde_endeksleri(ozet, ayar)
    assert I[1, 0] == pytest.approx(110.0)
    assert ozet.loc[ozet["tarih"] == pd.Timestamp("2026-01-02"), "n_aykiri"].item() == 1


def test_eksik_gun_son_fiyatla_eslesir(tmp_path):
    ayar = EndeksAyarlari(eslesme_penceresi_gun=7)
    desen = _ham_yaz(tmp_path, [
        ("2026-01-01", "a", "z1", "u1", 10.0),
        ("2026-01-01", "a", "z1", "u2", 10.0),
        ("2026-01-02", "a", "z1", "u2", 10.0),
        ("2026-01-03", "a", "z1", "u1", 12.0),   # 2 gün sonra döndü: +%20 bugüne yazılır
        ("2026-01-03", "a", "z1", "u2", 10.0),
    ])
    esleme = pd.DataFrame({"urun_id": ["u1", "u2"], "madde_kodu": ["m1", "m1"]})
    ozet = madde_gunluk_ozet(desen, esleme, ayar)
    _, _, I, _ = madde_endeksleri(ozet, ayar)
    assert I[1, 0] == pytest.approx(100.0)
    assert I[2, 0] == pytest.approx(100 * math.sqrt(1.2))


def _seri(kod, maddeler):
    return Seri(kod, kod, "test", frozenset(maddeler))


def test_laspeyres_sabit_agirlik():
    ayar = EndeksAyarlari()
    tarihler = pd.DatetimeIndex(["2026-01-01", "2026-01-02", "2026-01-03"])
    I = np.array([[100.0, 100.0], [110.0, 100.0], [121.0, 90.0]])
    aktif = np.ones_like(I, dtype=bool)
    sepet = {2026: pd.Series({"a": 75.0, "b": 25.0})}
    A, kapsam = toplulastir(tarihler, ["a", "b"], I, aktif, sepet, [_seri("T", ["a", "b"])], ayar)
    # Laspeyres: sum w * I_i,t / I_i,0 / sum w
    assert A[1, 0] == pytest.approx(0.75 * 110 + 0.25 * 100)
    assert A[2, 0] == pytest.approx(0.75 * 121 + 0.25 * 90)
    assert kapsam[2, 0] == pytest.approx(1.0)


def test_kapsanmayan_madde_agirligi_dagitilir_ve_kapsam_raporlanir():
    ayar = EndeksAyarlari()
    tarihler = pd.DatetimeIndex(["2026-01-01", "2026-01-02"])
    I = np.array([[100.0], [110.0]])
    aktif = np.ones_like(I, dtype=bool)
    sepet = {2026: pd.Series({"a": 40.0, "c": 60.0})}   # c için hiç veri yok
    A, kapsam = toplulastir(tarihler, ["a"], I, aktif, sepet, [_seri("T", ["a", "c"])], ayar)
    assert A[1, 0] == pytest.approx(110.0)
    assert kapsam[1, 0] == pytest.approx(0.4)


def test_yil_icinde_giren_madde_seriyi_kirmaz():
    ayar = EndeksAyarlari()
    tarihler = pd.DatetimeIndex(["2026-03-01", "2026-03-02", "2026-03-03"])
    # b maddesi 2. gün kapsama giriyor; o gün kendi bazı 100
    I = np.array([[100.0, np.nan], [110.0, 100.0], [110.0, 120.0]])
    aktif = ~np.isnan(I)
    sepet = {2026: pd.Series({"a": 50.0, "b": 50.0})}
    A, _ = toplulastir(tarihler, ["a", "b"], I, aktif, sepet, [_seri("T", ["a", "b"])], ayar)
    assert A[1, 0] == pytest.approx(110.0)           # giriş günü sıçrama yok
    # 3. gün: a sabit, b +%20; b'nin payı a ile eşit (girişte seriyi izlemiş sayılır)
    assert A[2, 0] == pytest.approx(110.0 * (0.5 * 1.0 + 0.5 * 1.2))


def test_yil_degisiminde_yeni_agirliklarla_zincirleme():
    ayar = EndeksAyarlari()
    tarihler = pd.DatetimeIndex(["2025-12-30", "2025-12-31", "2026-01-01"])
    I = np.array([[100.0, 100.0], [120.0, 100.0], [120.0, 110.0]])
    aktif = np.ones_like(I, dtype=bool)
    sepet = {2025: pd.Series({"a": 50.0, "b": 50.0}), 2026: pd.Series({"a": 20.0, "b": 80.0})}
    A, _ = toplulastir(tarihler, ["a", "b"], I, aktif, sepet, [_seri("T", ["a", "b"])], ayar)
    assert A[1, 0] == pytest.approx(110.0)
    # 1 Ocak: 31 Aralık'a göre değişim yeni ağırlıklarla (a sabit, b +%10)
    assert A[2, 0] == pytest.approx(110.0 * (0.2 * 1.0 + 0.8 * 1.1))


def test_aylik_ilk_24_gun_geometrik_ortalama():
    ayar = EndeksAyarlari()
    gunler = pd.date_range("2026-01-01", "2026-02-28", freq="D")
    deger = np.where(gunler.month == 1, 100.0, 110.0)
    deger[(gunler.month == 1) & (gunler.day > 24)] = 999.0   # 24'ünden sonrası dikkate alınmaz
    g = pd.DataFrame({"tarih": gunler, "seri_kodu": "T", "endeks": deger})
    a = aylik(g, ayar)
    oca, sub = a.iloc[0], a.iloc[1]
    assert oca["endeks"] == pytest.approx(100.0)
    assert sub["aylik_degisim"] == pytest.approx(10.0)
    assert bool(oca["kesin"]) and bool(sub["kesin"])


# --------------------------------------------------------------------------- #
# Yıl geçişi (K5), kısmi ay (K6) ve uzun kesinti uyarısı
# --------------------------------------------------------------------------- #

def test_onceki_yil_sepeti_kullanilinca_yil_basina_bir_uyari(caplog):
    ayar = EndeksAyarlari()
    tarihler = pd.DatetimeIndex(["2026-12-31", "2027-01-01", "2027-01-02"])
    I = np.array([[100.0], [110.0], [121.0]])
    aktif = np.ones_like(I, dtype=bool)
    with caplog.at_level("WARNING", logger="webtufe.endeks"):
        A, _ = toplulastir(tarihler, ["a"], I, aktif, {2026: pd.Series({"a": 1.0})}, [_seri("T", ["a"])], ayar)
    uyarilar = [r for r in caplog.records if r.levelname == "WARNING"]
    assert len(uyarilar) == 1
    assert "2027 yılı için TÜİK sepeti yok; 2026 sepetinin" in uyarilar[0].getMessage()
    assert A[2, 0] == pytest.approx(121.0)            # yöntem aynı: yalnızca uyarı


def _kucuk_sepet(yil, agirlik):
    return pd.DataFrame({"yil": yil, "madde_kodu": list(agirlik), "agirlik": list(agirlik.values())})


def test_hesapla_sepet_yili_sutunu(tmp_path, caplog):
    ayar = EndeksAyarlari()
    desen = _ham_yaz(tmp_path, [(t, "a", "z1", "u1", f) for t, f in
                                [("2026-12-30", 10.0), ("2026-12-31", 11.0), ("2027-01-01", 12.0), ("2027-01-02", 12.0)]])
    esleme = pd.DataFrame({"urun_id": ["u1"], "madde_kodu": ["m1"]})
    seriler = [_seri("T", ["m1"])]
    s26 = _kucuk_sepet(2026, {"m1": 100.0})
    with caplog.at_level("WARNING", logger="webtufe.endeks"):
        g = hesapla(desen, esleme, {2026: s26}, seriler, ayar)["gunluk"]
    assert g["sepet_yili"].dtype == "int64"
    assert g["sepet_yili"].tolist() == [2026] * 4      # 2027 sepeti yok: önceki yılınki, görünür biçimde
    assert any("2027 yılı için TÜİK sepeti yok" in r.getMessage() for r in caplog.records)

    g = hesapla(desen, esleme, {2026: s26, 2027: _kucuk_sepet(2027, {"m1": 100.0})}, seriler, ayar)["gunluk"]
    assert g.sort_values("tarih")["sepet_yili"].tolist() == [2026, 2026, 2027, 2027]
    # yeni sütun sona eklenir; var olan sütunlar ve sıraları değişmez
    assert list(g.columns) == ["tarih", "seri_kodu", "endeks", "kapsam", "seri_adi", "duzey", "gunluk_degisim",
                               "sepet_yili"]


def _gunluk(gunler, deger=100.0):
    return pd.DataFrame({"tarih": pd.DatetimeIndex(gunler), "seri_kodu": "T", "endeks": deger})


def test_kasim_2026_kismi_baz_aralik_isaretlenir():
    ayar = EndeksAyarlari()
    # Gerçek veri gibi: Kasım 2026'da 9 gün (12'si ve 17-24), Aralık'ta 2 ve 10 hariç 1-24 (kaynak
    # güncellenmeden toplanan 02.12 ve 10.12 kayıtları gerçek kaynak günlerine, 01.12 ve 09.12'ye taşındı)
    kasim = ["2026-11-12"] + [f"2026-11-{d}" for d in range(17, 25)]
    aralik = [f"2026-12-{d:02d}" for d in range(1, 25) if d not in (2, 10)]
    a = aylik(_gunluk(kasim + aralik), ayar).set_index("ay")
    assert a.loc["2026-11", "gun"] == 9 and bool(a.loc["2026-11", "kismi"])
    assert not bool(a.loc["2026-11", "aylik_kismi"])               # Kasım'ın aylık değişimi yok
    assert not bool(a.loc["2026-12", "kismi"])                     # 24 günün 22'si
    assert bool(a.loc["2026-12", "aylik_kismi"])                   # baz Kasım kısmi
    assert not bool(a.loc["2026-12", "yillik_kismi"])
    assert a.loc["2026-12", "aylik_degisim"] == pytest.approx(0.0)  # değer silinmez


def test_yillik_kismi_baz_ve_esik():
    ayar = EndeksAyarlari()     # 0.6 x 24 = 14,4 -> en az 15 gün
    gunler = [f"2026-11-{d}" for d in range(17, 25)]                # 8 gün: kısmi
    gunler += [str(t.date()) for t in pd.date_range("2026-12-01", "2027-12-31") if t.day <= 24]
    g = _gunluk(gunler)
    g = g[~((g["tarih"].dt.to_period("M") == "2027-02") & (g["tarih"].dt.day > 15))]   # Şubat 2027: 15 gün
    g = g[~((g["tarih"].dt.to_period("M") == "2027-03") & (g["tarih"].dt.day > 14))]   # Mart 2027: 14 gün
    a = aylik(g, ayar).set_index("ay")
    assert bool(a.loc["2027-11", "yillik_kismi"]) and not bool(a.loc["2027-12", "yillik_kismi"])
    assert not bool(a.loc["2027-02", "kismi"]) and bool(a.loc["2027-03", "kismi"])
    assert bool(a.loc["2027-04", "aylik_kismi"]) and not bool(a.loc["2027-03", "aylik_kismi"])
    # eşik ayarlanabilir
    a = aylik(g, EndeksAyarlari(ay_asgari_gun_orani=0.3)).set_index("ay")
    assert not a["kismi"].any()


def test_uzun_kaynak_kesintisi_uyarilir(tmp_path, caplog):
    ayar = EndeksAyarlari(eslesme_penceresi_gun=7)
    tarihler = pd.DatetimeIndex(["2026-12-01", "2026-12-02", "2026-12-09", "2026-12-18"])
    # 2 -> 9 Aralık 7 gün: eşleşir; 9 -> 18 Aralık 9 gün: eşleşmez
    assert kaynak_kesintileri(tarihler, 7) == [(pd.Timestamp("2026-12-09"), pd.Timestamp("2026-12-18"))]
    desen = _ham_yaz(tmp_path, [(str(t.date()), "a", "z1", "u1", f) for t, f in zip(tarihler, [10.0, 10.0, 10.0, 15.0])])
    with caplog.at_level("WARNING", logger="webtufe.endeks"):
        g = hesapla(desen, pd.DataFrame({"urun_id": ["u1"], "madde_kodu": ["m1"]}),
                    {2026: _kucuk_sepet(2026, {"m1": 100.0})}, [_seri("T", ["m1"])], ayar)["gunluk"]
    uyarilar = [r.getMessage() for r in caplog.records if r.levelname == "WARNING"]
    assert len(uyarilar) == 1 and "2026-12-09 ile 2026-12-18 arası 9 gün" in uyarilar[0]
    assert g["endeks"].iloc[-1] == pytest.approx(100.0)   # yöntem değişmedi: %50 artış kayboluyor
