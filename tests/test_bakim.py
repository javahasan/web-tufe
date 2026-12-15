"""`webtufe bakim`: tarihe bağlı bakım işleri. Tarih hep dışarıdan verilir; testler takvime göre kırılmaz."""

from datetime import date

import pandas as pd
import pytest

from webtufe import cli, elektrik as e, mobilite as m


def _takvim(son_gun=date(2027, 6, 25), tatiller=None):
    ilk = date(2026, 9, 14)
    if tatiller is None:
        tatiller = {date(y, a, g) for y in (2026, 2027) for a, g in m.SABIT_TATILLER if ilk <= date(y, a, g) <= son_gun}
    return m.Takvim(resmi_tatil=tatiller, yarim_gun=set(), okul_tatili=[], ilk_gun=ilk, son_gun=son_gun)


@pytest.mark.parametrize("bugun,dikkat,parca", [
    (date(2026, 12, 15), False, "192 gün var"),
    (date(2027, 4, 25), False, "61 gün var"),
    (date(2027, 4, 26), True, "bitiyor (son gün 25.06.2027, 60 gün kaldı)"),
    (date(2027, 6, 25), True, "0 gün kaldı"),
    (date(2027, 6, 26), True, "bitti (son gün 25.06.2027, 1 gün önce)"),
])
def test_takvim_son_gun_denetimi(bugun, dikkat, parca):
    d = m.takvim_denetimi(_takvim(), bugun)
    assert len(d) == 1 and d[0][0] is dikkat and parca in d[0][1]


def test_sabit_tatil_eksikleri():
    t = _takvim(tatiller=set())
    assert m.sabit_tatil_eksikleri(t) == [date(2026, 10, 29), date(2027, 1, 1), date(2027, 4, 23),
                                          date(2027, 5, 1), date(2027, 5, 19)]
    d = m.takvim_denetimi(t, date(2026, 12, 15))
    assert d[1][0] and "2026-10-29" in d[1][1]


# Depodaki config/takvim.yaml burada denetlenmez: testler GitHub'da endeks hesabından önce çalışır ve
# yalnızca Mac'te kullanılan takvimdeki bir eksik günlük endeksi durdurmamalı. Eksik sabit tatil ve
# bitmek üzere olan takvim `webtufe bakim`ta DİKKAT olarak görünür (aşağıdaki testler).

def _bakim_dosyalari(tmp_path, tatiller="2026-10-29, 2027-01-01, 2027-04-23, 2027-05-01, 2027-05-19"):
    yol = tmp_path / "takvim.yaml"
    yol.write_text(f"takvim_ilk_gun: 2026-09-14\ntakvim_son_gun: 2027-06-25\nresmi_tatil: [{tatiller}]\n",
                   encoding="utf-8")
    referans = tmp_path / "referans"
    referans.mkdir()
    pd.DataFrame({"yil": [2026], "madde_kodu": ["0111121"]}).to_csv(referans / "sepet_2026.csv", index=False)
    return yol, referans


def test_bakim_kalemleri(tmp_path):
    yol, referans = _bakim_dosyalari(tmp_path)
    k = cli.bakim_kalemleri(date(2026, 12, 15), yol, referans, {"0111121"})
    assert [d for d, _ in k] == [False, False]
    k = cli.bakim_kalemleri(date(2027, 1, 20), yol, referans, {"0111121"})
    assert [d for d, _ in k] == [False, False]                # 2027 sepeti yok ama 10 Şubat'tan önce: bilgi
    k = cli.bakim_kalemleri(date(2027, 5, 10), yol, referans, {"0111121"})
    assert [d for d, _ in k] == [True, True]                  # takvim bitiyor, 2027 sepeti hâlâ yok


def test_bakim_takvimde_eksik_sabit_tatil_dikkat(tmp_path):
    yol, referans = _bakim_dosyalari(tmp_path, tatiller="2026-10-29, 2027-01-01, 2027-04-23, 2027-05-01")
    k = cli.bakim_kalemleri(date(2026, 12, 15), yol, referans, {"0111121"})
    assert [d for d, _ in k] == [False, True, False]
    assert k[1][1] == "Takvimde eksik sabit resmi tatiller: 2027-05-19"


@pytest.mark.parametrize("bugun,kod,satir", [
    ("2027-01-20", 0, "tamam: 2027 TÜİK sepeti henüz yok; iş akışı her gün dener."),
    ("2027-02-09", 0, "tamam: 2027 TÜİK sepeti henüz yok; iş akışı her gün dener."),
    ("2027-02-10", 3, "DİKKAT: 2027 TÜİK sepeti hâlâ yok; 2026 ağırlıkları kullanılıyor."),
])
def test_bakim_komutu_ocakta_sepet_bilgi_satiri(tmp_path, monkeypatch, capsys, bugun, kod, satir):
    # TÜİK yeni ağırlıkları Ocak TÜFE'siyle Şubat başında yayımlar: Mac tetikleyicisi Ocak boyunca bildirmesin
    yol, referans = _bakim_dosyalari(tmp_path)
    gercek = cli.bakim_kalemleri
    monkeypatch.setattr(cli, "bakim_kalemleri", lambda b: gercek(b, yol, referans, {"0111121"}))
    assert _cikis_kodu(["bakim", "--bugun", bugun]) == kod
    satirlar = capsys.readouterr().out.splitlines()
    assert satirlar[0] == ("Web TÜFE bakım: sorun yok" if kod == 0 else "Web TÜFE bakım: 1 iş dikkat istiyor")
    assert any(s.startswith(satir) for s in satirlar), satirlar


def _cikis_kodu(argv):
    try:
        cli.main(argv)
    except SystemExit as h:
        return h.code
    return 0


def test_bakim_komutu_cikis_kodu_ve_baslik(monkeypatch, capsys):
    gelen = {}

    def sahte(bugun):
        gelen["bugun"] = bugun
        return [(False, "Okul takvimi tanımlı."), (True, "2027 TÜİK sepeti hâlâ yok.")]
    monkeypatch.setattr(cli, "bakim_kalemleri", sahte)
    assert _cikis_kodu(["bakim", "--bugun", "2027-02-20"]) == cli.BAKIM_DIKKAT == 3
    assert gelen["bugun"] == date(2027, 2, 20)
    satirlar = capsys.readouterr().out.splitlines()
    assert satirlar[0] == "Web TÜFE bakım: 1 iş dikkat istiyor"
    assert satirlar[1:] == ["tamam: Okul takvimi tanımlı.", "DİKKAT: 2027 TÜİK sepeti hâlâ yok."]

    monkeypatch.setattr(cli, "bakim_kalemleri", lambda bugun: [(False, "Okul takvimi tanımlı.")])
    assert _cikis_kodu(["bakim"]) == 0
    assert capsys.readouterr().out.splitlines()[0] == "Web TÜFE bakım: sorun yok"


def _saatlik_yaz(yol, sutun):
    saat = pd.date_range("2027-04-01", "2027-04-03 23:00", freq="h")
    pd.DataFrame({"zaman": saat.strftime("%Y-%m-%d %H:00"), sutun: 100.0}).to_csv(yol, index=False)
    return yol


@pytest.mark.parametrize("bugun,uyari", [(date(2027, 3, 1), False), (date(2027, 5, 1), True), (date(2027, 7, 1), True)])
def test_mobilite_ve_elektrik_hesabi_takvim_uyarisi(tmp_path, caplog, bugun, uyari):
    with caplog.at_level("WARNING", logger="webtufe.mobilite"):
        m.hesapla(_saatlik_yaz(tmp_path / "trafik.csv", "indeks"), tmp_path / "mobilite", _takvim(), bugun=bugun)
        e.hesapla(_saatlik_yaz(tmp_path / "elektrik.csv", "tuketim_mwh"), tmp_path / "elektrik", _takvim(), bugun=bugun)
    uyarilar = [r.getMessage() for r in caplog.records if r.levelname == "WARNING" and "Okul takvimi" in r.getMessage()]
    assert len(uyarilar) == (2 if uyari else 0)
