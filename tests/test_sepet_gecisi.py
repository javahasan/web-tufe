"""Yıl geçişi: yeni TÜİK sepetinin önceki yılla karşılaştırılması ve seri hiyerarşisi (sentetik sepetler)."""

from datetime import date

import pandas as pd
import pytest

from webtufe import cli, tuik
from webtufe.gostergeler import hiyerarsi_farklari, serileri_olustur


def _sepet(yil, satirlar):
    """satirlar: (madde_kodu, madde_adi, agirlik); üst kodlar önekten, adlar sabit."""
    df = pd.DataFrame(satirlar, columns=["madde_kodu", "madde_adi", "agirlik"])
    for k, n in [("alt_sinif", 5), ("sinif", 4), ("grup", 3), ("ana_grup", 2)]:
        df[f"{k}_kodu"] = df["madde_kodu"].str[:n]
        df[f"{k}_adi"] = df[f"{k}_kodu"].map(lambda kod, k=k: f"{k} {kod}")
    df.insert(0, "yil", yil)
    df["alt_sinif_agirlik"] = df["agirlik"]
    return df


S2026 = _sepet(2026, [("0111121", "Pirinç", 30.0), ("0111192", "Bulgur", 20.0),
                      ("0711101", "Otomobil", 40.0), ("0721101", "Benzin", 10.0)])
# 2027: bulgurun kodu değişti, benzin çıktı, yeni bir madde girdi; gıdanın payı arttı
S2027 = _sepet(2027, [("0111121", "Pirinç", 35.0), ("0111193", "Bulgur", 25.0),
                      ("0711101", "Otomobil", 35.0), ("0711102", "Elektrikli otomobil", 5.0)])


def test_sepet_karsilastir():
    k = tuik.sepet_karsilastir(S2026, S2027, kural_kodlari={"0111121", "0111192"})
    assert (k["onceki_yil"], k["yeni_yil"], k["madde_sayisi"]) == (2026, 2027, (4, 4))
    assert k["eklenen"]["madde_kodu"].tolist() == ["0111193", "0711102"]
    assert k["cikarilan"]["madde_kodu"].tolist() == ["0111192", "0721101"]
    assert k["kural_eksik"].to_dict("records") == [{"madde_kodu": "0111192", "madde_adi": "Bulgur"}]
    assert k["kural_agirlik"] == (50.0, 35.0)
    ana = k["ana_grup"].set_index("ana_grup_kodu")
    assert ana.loc["01", ["onceki", "yeni", "fark"]].tolist() == [50.0, 60.0, 10.0]
    assert ana.loc["07", ["onceki", "yeni"]].tolist() == [50.0, 40.0]
    assert k["toplam"] == (100.0, 100.0)
    # 072 grubu 2027'de yok: seri ağırlıksız kalır, hiyerarşi farkı olarak raporlanır
    assert any("grup: 2027 sepetinde olmayan kodlar 072" in f for f in k["hiyerarsi"])
    metin = tuik.karsilastirma_metni(k)
    assert "DİKKAT: eşleme kurallarındaki 1 madde kodu 2027 sepetinde yok" in metin
    assert "0111192 Bulgur" in metin and "Eklenen maddeler:" in metin


def test_karsilastirma_sorunsuz_metin():
    k = tuik.sepet_karsilastir(S2026, S2026.assign(yil=2027), kural_kodlari={"0111121"})
    metin = tuik.karsilastirma_metni(k)
    assert "bütün madde kodları 2027 sepetinde var" in metin and "Hiyerarşi farkı yok." in metin
    assert "DİKKAT" not in metin


def test_hiyerarsi_ad_degisince_tek_seri_ve_uyari(caplog):
    yeni = S2027.copy()
    yeni.loc[yeni["grup_kodu"] == "011", "grup_adi"] = "Gıda ürünleri"
    sepet = pd.concat([S2026, yeni])
    assert "grup 011: adı yıllara göre farklı" in hiyerarsi_farklari(sepet)
    with caplog.at_level("WARNING", logger="webtufe.gostergeler"):
        seriler = serileri_olustur(sepet)
    kodlar = [s.kod for s in seriler]
    assert len(kodlar) == len(set(kodlar))                  # aynı kodla iki seri yok
    g011 = next(s for s in seriler if s.kod == "011")
    assert g011.ad == "Gıda ürünleri" and g011.maddeler == {"0111121", "0111192", "0111193"}
    assert any("hiyerarşi farkı" in r.getMessage() for r in caplog.records)


def test_tek_yilda_hiyerarsi_uyarisi_yok(caplog):
    with caplog.at_level("WARNING", logger="webtufe.gostergeler"):
        serileri_olustur(S2026)
    assert hiyerarsi_farklari(S2026) == [] and not caplog.records


@pytest.fixture
def referans(tmp_path, monkeypatch):
    monkeypatch.setattr(tuik, "REFERANS", tmp_path)
    monkeypatch.setattr(cli, "REFERANS", tmp_path)
    monkeypatch.setattr(cli, "_kural_kodlari", lambda: {"0111121", "0111192"})
    S2026.to_csv(tmp_path / "sepet_2026.csv", index=False)
    return tmp_path


def test_sepet_yillari_ve_okuma(referans):
    (referans / "sepet_2026_eski.csv").write_text("x")     # adı uymayan dosya yok sayılır
    S2027.to_csv(referans / "sepet_2027.csv", index=False)
    assert tuik.sepet_yillari() == [2026, 2027]
    s = tuik.sepet_oku(2027)
    assert s["ana_grup_kodu"].iloc[0] == "01"               # baştaki sıfır korunur


def test_cli_sepet_karsilastir(referans, capsys):
    cli.main(["sepet-karsilastir"])                         # tek yıl: karşılaştırma yok, hata da yok
    assert "önceki bir yılın sepeti yok" in capsys.readouterr().out
    S2027.to_csv(referans / "sepet_2027.csv", index=False)
    cli.main(["sepet-karsilastir", "--yil", "2027"])
    cikti = capsys.readouterr().out
    assert "TÜİK sepeti karşılaştırması: 2026 -> 2027" in cikti and "0111192 Bulgur" in cikti
    assert "DİKKAT: eşleme kurallarındaki 1 madde kodu 2027 sepetinde yok" in cikti
    with pytest.raises(SystemExit, match="sepet_2028.csv yok"):
        cli.main(["sepet-karsilastir", "--yil", "2028"])


def test_sepet_indirince_karsilastirma_yazilir(referans, monkeypatch, capsys):
    def sahte_kaydet(yil):
        S2027.to_csv(referans / f"sepet_{yil}.csv", index=False)
        return S2027
    monkeypatch.setattr(tuik, "sepeti_kaydet", sahte_kaydet)
    cli.main(["sepet", "--yil", "2027"])
    cikti = capsys.readouterr().out
    assert "2027 sepeti: 4 madde" in cikti and "TÜİK sepeti karşılaştırması: 2026 -> 2027" in cikti

    # karşılaştırma hata verse de indirme başarılı sayılır (iş akışı çıkış koduna bakıyor)
    monkeypatch.setattr(tuik, "sepet_karsilastir", lambda *a, **k: 1 / 0)
    cli.main(["sepet", "--yil", "2027"])


def test_sepet_denetimi(referans):
    kural = {"0111121", "0111192"}
    d = tuik.sepet_denetimi(date(2026, 12, 15), kural_kodlari=kural)
    assert d == [(False, "2026 TÜİK sepeti var; 2027 sepeti Şubat başında Ocak TÜFE'siyle beklenir "
                         "(iş akışı kendisi indirir).")]
    # 10 Şubat'a kadar sepetin olmaması olağan (TÜİK Ocak TÜFE'siyle yayımlar): yalnızca bilgi
    for bugun in [date(2027, 1, 1), date(2027, 1, 20), date(2027, 2, 9)]:
        d = tuik.sepet_denetimi(bugun, kural_kodlari=kural)
        assert len(d) == 1 and d[0][0] is False, bugun
        assert "2027 TÜİK sepeti henüz yok; iş akışı her gün dener" in d[0][1]
        assert "2026 ağırlıkları kullanılıyor" in d[0][1]
    # 10 Şubat'tan sonra: indirme çalışmıyor olabilir
    for bugun in [date(2027, 2, 10), date(2027, 3, 5), date(2027, 12, 20)]:
        d = tuik.sepet_denetimi(bugun, kural_kodlari=kural)
        assert d[0][0] is True and "2027 TÜİK sepeti hâlâ yok" in d[0][1], bugun
    # yeni sepet geldi ama bir kural kodu yok: dikkat
    S2027.to_csv(referans / "sepet_2027.csv", index=False)
    d = tuik.sepet_denetimi(date(2027, 2, 10), kural_kodlari=kural)
    assert d[0] == (False, "2027 TÜİK sepeti var.")
    assert d[1][0] and "1 madde kodu 2027 sepetinde yok" in d[1][1]


def test_bakim_yeni_sepette_olmayan_kural_kodunu_bildirir(referans, monkeypatch, capsys):
    # test_eslestirme yalnızca yazım hatasını yakalar; yeni sepetten düşen kural kodu buradan duyulur
    S2027.to_csv(referans / "sepet_2027.csv", index=False)
    takvim = referans / "takvim.yaml"
    takvim.write_text("takvim_ilk_gun: 2026-09-14\ntakvim_son_gun: 2027-06-25\nresmi_tatil: [2026-10-29, "
                      "2027-01-01, 2027-04-23, 2027-05-01, 2027-05-19]\n", encoding="utf-8")
    gercek = cli.bakim_kalemleri
    monkeypatch.setattr(cli, "bakim_kalemleri", lambda bugun: gercek(bugun, takvim))
    with pytest.raises(SystemExit) as h:
        cli.main(["bakim", "--bugun", "2027-02-15"])
    assert h.value.code == cli.BAKIM_DIKKAT
    satirlar = capsys.readouterr().out.splitlines()
    assert satirlar[0] == "Web TÜFE bakım: 1 iş dikkat istiyor"
    assert any(s.startswith("DİKKAT: Eşleme kurallarındaki 1 madde kodu 2027 sepetinde yok") for s in satirlar)
