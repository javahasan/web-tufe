"""EPİAŞ saatlik tüketim toplayıcısı ve trafikle aynı düzendeki elektrik göstergeleri."""

from datetime import date, timedelta

import pandas as pd
import pytest

from webtufe import elektrik as e
from webtufe import mobilite as m
from webtufe.toplayicilar import epias


def test_seri_coz_trafikle_ayni_saat_bicimi():
    y = {"items": [{"date": "2026-11-24T10:00:00+03:00", "time": "10:00", "consumption": 38000.5},
                   {"date": "2026-11-24T09:00:00+03:00", "time": "09:00", "consumption": 36000.0},
                   {"date": "2026-11-24T07:00:00Z", "time": "10:00", "consumption": 38100.0}]}
    s = epias.seri_coz(y)
    # 07:00Z = 10:00 İstanbul; aynı saatin son değeri kalır
    assert s["zaman"].tolist() == ["2026-11-24 09:00", "2026-11-24 10:00"]
    assert s["tuketim_mwh"].tolist() == [36000.0, 38100.0]
    assert epias.seri_coz({"items": []}).empty and epias.seri_coz(None).empty


def test_araliklar_ve_birlestir():
    a = epias.araliklar(date(2026, 1, 1), date(2026, 3, 5), 31)
    assert a[0] == (date(2026, 1, 1), date(2026, 1, 31)) and a[-1][1] == date(2026, 3, 5)
    assert all(a[i + 1][0] == a[i][1] + timedelta(days=1) for i in range(len(a) - 1))   # boşluksuz, örtüşmesiz
    eski = pd.DataFrame({"zaman": ["2026-11-24 08:00", "2026-11-24 09:00"], "tuketim_mwh": [1.0, 2.0]})
    yeni = pd.DataFrame({"zaman": ["2026-11-24 09:00", "2026-11-24 10:00"], "tuketim_mwh": [2.5, 3.0]})
    assert epias.birlestir(eski, yeni)["tuketim_mwh"].tolist() == [1.0, 2.5, 3.0]


def test_hesap_bilgisi_ortam_degiskeni(monkeypatch):
    monkeypatch.setenv("EPIAS_KULLANICI", "k")
    monkeypatch.setenv("EPIAS_SIFRE", "s")
    assert epias.hesap_bilgisi() == ("k", "s")


def test_bilet_hatasi_govdeyi_yazdirmaz(monkeypatch):
    monkeypatch.setenv("EPIAS_KULLANICI", "k")
    monkeypatch.setenv("EPIAS_SIFRE", "gizli-sifre")

    class Yanit:
        status_code, text = 401, "hata: gizli-sifre"

    class Oturum:
        def post(self, *a, **k):
            return Yanit()

    with pytest.raises(RuntimeError) as h:
        epias.bilet_al(Oturum())
    assert "gizli-sifre" not in str(h.value) and "401" in str(h.value)


@pytest.fixture
def takvim():
    return m.Takvim(resmi_tatil={date(2026, 4, 23)}, yarim_gun=set(), okul_tatili=[], ilk_gun=date(2024, 9, 9), son_gun=date(2027, 6, 25))


def test_hesapla_pencereler_ve_gun_toplami(tmp_path, takvim):
    # 2025-03-01'den 2026-05-31'e her saat: iş günü 100, hafta sonu 80; 2026'da %10 fazla
    saat = pd.date_range("2025-03-01", "2026-05-31 23:00", freq="h")
    deger = [(80 if z.weekday() >= 5 else 100) * (1.1 if z.year == 2026 else 1.0) for z in saat]
    yol = tmp_path / "tuketim_saatlik.csv"
    pd.DataFrame({"zaman": saat.strftime("%Y-%m-%d %H:00"), "tuketim_mwh": deger}).to_csv(yol, index=False)
    s = e.hesapla(yol, tmp_path / "cikti", takvim)
    p = pd.read_csv(tmp_path / "cikti" / "pencereler.csv", dtype={"tarih": str})
    t = p[(p["tarih"] == "2026-05-12") & (p["pencere"] == e.TOPLAM)].iloc[0]
    assert t["deger"] == pytest.approx(2640.0) and t["yillik_degisim"] == pytest.approx(10.0)
    sabah = p[(p["tarih"] == "2026-05-12") & (p["pencere"] == "zorunlu_sabah")].iloc[0]
    assert sabah["deger"] == pytest.approx(110.0) and sabah["yillik_degisim"] == pytest.approx(10.0)
    assert p[(p["tarih"] == "2026-04-23") & (p["pencere"] == e.TOPLAM)]["yillik_degisim"].isna().all()   # tatil
    h = pd.read_csv(tmp_path / "cikti" / "haftalik.csv")
    son = h[h["hafta"] == "2026-W20"].iloc[0]
    assert son["gun_toplam_yillik_degisim"] == pytest.approx(10.0) and son["temiz_gun"] == 7
    assert s["son_gun"] == "2026-05-31"


def test_bayram_bayramla_kiyaslanir(tmp_path):
    # 2025 Kurban (6-9 Haziran, Cum-Pzt) ile 2026 Kurban (27-30 Mayıs, Çrş-Cmt): 355 gün arayla eşleşir
    tk = m.Takvim(resmi_tatil={date(2025, 6, 6) + timedelta(days=k) for k in range(4)} | {date(2026, 5, 27) + timedelta(days=k) for k in range(4)},
                  yarim_gun=set(), okul_tatili=[], ilk_gun=date(2024, 9, 9), son_gun=date(2027, 6, 25))
    assert m.bayram_bloklari(tk) == [(date(2025, 6, 6), date(2025, 6, 9)), (date(2026, 5, 27), date(2026, 5, 30))]
    saat = pd.date_range("2025-03-01", "2026-06-07 23:00", freq="h")
    deger = [(80 if z.weekday() >= 5 else 100) * (1.1 if z.year == 2026 else 1.0) for z in saat]
    yol = tmp_path / "tuketim_saatlik.csv"
    pd.DataFrame({"zaman": saat.strftime("%Y-%m-%d %H:00"), "tuketim_mwh": deger}).to_csv(yol, index=False)
    e.hesapla(yol, tmp_path / "cikti", tk)
    h = pd.read_csv(tmp_path / "cikti" / "haftalik.csv")
    b = h.dropna(subset=["bayram_yillik_degisim"])
    assert b["hafta"].tolist() == ["2025-W23", "2026-W22"][1:]          # 2025'in geçen yılki karşılığı yok
    r = b.iloc[0]
    # 2026: Çrş, Prş, Cum 110, Cmt 88 -> ort. 104,5; 2025: Cum 100, Cmt 80, Paz 80, Pzt 100 -> ort. 90
    assert r["bayram_yillik_degisim"] == pytest.approx((104.5 / 90 - 1) * 100, abs=0.01)
    assert r["temiz_gun"] == 0 and r["bayram_onceki_baslangic"] == "2025-06-06" and r["bayram_gun"] == 4
