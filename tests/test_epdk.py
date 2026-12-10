"""EPDK akaryakıt toplayıcısı: yanıt çözümleme, il toplama ve 8 firma bülteni doldurma."""

from datetime import date
from html import escape

import pandas as pd
import pytest

import webtufe.toplayicilar.epdk as e


def _soap(ic: str) -> str:
    return ('<?xml version="1.0" encoding="UTF-8"?><S:Envelope xmlns:S="http://schemas.xmlsoap.org/soap/envelope/">'
            '<S:Body><ns2:genelSorguResponse xmlns:ns2="http://genel.service.ws.epvys.g222.tubitak.gov.tr/">'
            f'<return>{escape(ic, quote=False)}</return></ns2:genelSorguResponse></S:Body></S:Envelope>')


IL_IC = """<PetrolPiyasasiIllereGoreAkaryakitFiyatlariResult>
  <PetrolPiyasasiIllereGoreAkaryakitFiyatlari><Tarih>2026-11-20 00:00:00.0</Tarih><YakitTipi>Motorin</YakitTipi>
    <Il>ANKARA</Il><FirmaMarkasi>OPET</FirmaMarkasi><Fiyat>88.81</Fiyat></PetrolPiyasasiIllereGoreAkaryakitFiyatlari>
  <PetrolPiyasasiIllereGoreAkaryakitFiyatlari><Tarih>2026-11-23 00:00:00.0</Tarih><YakitTipi>Kurşunsuz Benzin 95 Oktan</YakitTipi>
    <Il>ANKARA</Il><FirmaMarkasi>SHELL &amp; TURCAS</FirmaMarkasi><Fiyat>68.4</Fiyat></PetrolPiyasasiIllereGoreAkaryakitFiyatlari>
  <PetrolPiyasasiIllereGoreAkaryakitFiyatlari><Tarih>2016-06-10 00:00:00.0</Tarih><YakitTipi>Motorin</YakitTipi>
    <Il>ANKARA</Il><FirmaMarkasi>KAPANMIŞ FİRMA</FirmaMarkasi><Fiyat>3.82</Fiyat></PetrolPiyasasiIllereGoreAkaryakitFiyatlari>
</PetrolPiyasasiIllereGoreAkaryakitFiyatlariResult>"""

SEKIZ_IC = """<PetrolPiyasasiEnYuksekHacimliSekizFirmaninAkaryakitFiyatlariResult>
  <PetrolPiyasasiEnYuksekHacimliSekizFirmaninAkaryakitFiyatlari><YakitTipi>Motorin</YakitTipi><Birim>Litre</Birim>
    <Fiyat>88.82875</Fiyat></PetrolPiyasasiEnYuksekHacimliSekizFirmaninAkaryakitFiyatlari>
</PetrolPiyasasiEnYuksekHacimliSekizFirmaninAkaryakitFiyatlariResult>"""

LPG_IC = """<Results><Metadata><Column><number>1</number><name>yakitTuru</name><type>STRING</type></Column>
<Column><number>2</number><name>lisansUnvani</name><type>STRING</type></Column>
<Column><number>3</number><name>fiyat</name><type>DOUBLE</type></Column></Metadata>
<Table><Row><c1>Otogaz</c1><c2>AYGAZ ANONİM ŞİRKETİ</c2><c3>53.59</c3></Row>
<Row><c1>Tüplü LPG 12 KG</c1><c2>İPRAGAZ ANONİM ŞİRKETİ</c2><c3>1900.0</c3></Row></Table></Results>"""


def test_cozumleme():
    il = e.il_akaryakit_coz(e.zarf_ici(_soap(IL_IC)))
    assert il[0] == {"gecerlilik_tarihi": "2026-11-20", "yakit_tipi": "Motorin", "il": "ANKARA", "firma": "OPET",
                     "fiyat": 88.81}
    assert il[1]["firma"] == "SHELL & TURCAS"
    assert e.sekiz_firma_coz(e.zarf_ici(_soap(SEKIZ_IC))) == [{"yakit_tipi": "Motorin", "birim": "Litre", "fiyat": 88.82875}]
    lpg = e.lpg_coz(e.zarf_ici(_soap(LPG_IC)))
    assert lpg == [{"urun": "Otogaz", "firma": "AYGAZ ANONİM ŞİRKETİ", "fiyat": 53.59},
                   {"urun": "Tüplü LPG 12 KG", "firma": "İPRAGAZ ANONİM ŞİRKETİ", "fiyat": 1900.0}]
    assert e.il_akaryakit_coz("") == [] and e.lpg_coz("") == []


def test_soap_hatasi():
    hata = ('<soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"><soapenv:Body>'
            '<soapenv:Fault><faultcode>Client</faultcode><faultstring>EPR bulunamadı</faultstring></soapenv:Fault>'
            '</soapenv:Body></soapenv:Envelope>')
    with pytest.raises(ValueError, match="EPR"):
        e.zarf_ici(hata)


class SahteIstemci:
    """hatali_iller: her sorguda hata; gecici_hata: ilin ilk n sorgusu hata verir; durdur: ilk n sorgu
    ToplamaDurduruldu atar (servis tamamen yanıt vermiyor)."""

    def __init__(self, bos_iller=(), hatali_iller=(), gecici_hata=None, durdur=0):
        self.cagrilar = []
        self.bos, self.hatali = set(bos_iller), set(hatali_iller)
        self.gecici = dict(gecici_hata or {})
        self.durdur = durdur
        self.sifirlama = 0
        self.istek_sayisi = 0
        self.ardisik_hata = 0

    def sifirla(self):
        self.sifirlama += 1
        self.ardisik_hata = 0

    def _hata(self, il):
        self.istek_sayisi += 1
        if self.durdur > 0:
            self.durdur -= 1
            self.ardisik_hata = 5
            raise e.ToplamaDurduruldu("503")
        if il in self.hatali:
            raise ValueError("bozuk yanıt")
        if self.gecici.get(il, 0) > 0:
            self.gecici[il] -= 1
            raise ValueError("HTTP 503")

    def il_akaryakit(self, il):
        self.cagrilar.append(("akaryakit", il))
        self._hata(il)
        return [] if il in self.bos else e.il_akaryakit_coz(IL_IC)

    def il_lpg(self, gun, il):
        self.cagrilar.append(("lpg", il, gun))
        self._hata(il)
        return [] if il in self.bos else e.lpg_coz(LPG_IC)

    def sekiz_firma(self, gun):
        self.cagrilar.append(("sekiz", gun))
        return [{"yakit_tipi": "Motorin", "birim": "Litre", "fiyat": 80.0 + gun.day}]


@pytest.fixture
def dizin(tmp_path, monkeypatch):
    monkeypatch.setattr(e, "DIZIN", tmp_path)
    monkeypatch.setattr(e, "HAM", tmp_path)
    monkeypatch.setattr(e.time, "sleep", lambda s: None)
    monkeypatch.setattr(e, "bugun", lambda: date(2026, 11, 24))   # akaryakıt anlık görüntüsü yalnızca "bugün"
    return tmp_path


def test_il_topla(dizin):
    ist = SahteIstemci(bos_iller=[81], hatali_iller=[35])
    yol, basarisiz = e.il_topla(ist, date(2026, 11, 24), [6, 35, 81, 341], "akaryakit")
    assert basarisiz == [35]
    df = pd.read_parquet(yol)
    assert sorted(df["il_kodu"].unique()) == [6, 341]
    assert set(df["il_adi"]) == {"Ankara", "İstanbul (Anadolu)"} and (df["tarih"] == "2026-11-24").all()
    assert "KAPANMIŞ FİRMA" not in set(df["firma"]) and len(df) == 4   # 2016 tarihli eski fiyat kaydedilmez
    durum = e.durum_oku(yol)
    assert durum["bos"] == [81] and durum["basarisiz"] == [35] and durum["deneme"] == 1
    # aynı gün ikinci çalışma: alınmış iller atlanır
    assert e.il_topla(ist, date(2026, 11, 24), [6], "akaryakit") == (None, [])


def test_eksik_kalan_il_ayni_gun_sonraki_calismada_tamamlanir(dizin):
    gun = date(2026, 11, 24)
    ist = SahteIstemci(bos_iller=[81], hatali_iller=[35])
    e.il_topla(ist, gun, [6, 35, 81, 341], "akaryakit")
    ilk_zaman = pd.read_parquet(e.gun_dosyasi("akaryakit", gun))["toplama_zamani"].iloc[0]
    ist2 = SahteIstemci()
    yol, basarisiz = e.il_topla(ist2, gun, [6, 35, 81, 341], "akaryakit")
    assert ist2.cagrilar == [("akaryakit", 35)]          # yalnızca eksik il; boş dönen 81 sorulmaz
    assert basarisiz == []
    df = pd.read_parquet(yol)
    assert sorted(df["il_kodu"].unique()) == [6, 35, 341] and len(df) == 6
    assert (df.loc[df["il_kodu"] == 6, "toplama_zamani"] == ilk_zaman).all()   # var olan satırlar korunur
    durum = e.durum_oku(yol)
    assert durum["basarisiz"] == [] and durum["bos"] == [81] and durum["deneme"] == 2
    assert e.eksik_iller(yol, [6, 35, 81, 341]) == []


def test_alinamayan_iller_ayni_calismada_yeniden_denenir(dizin):
    ist = SahteIstemci(gecici_hata={35: 1, 41: 2})
    yol, basarisiz = e.il_topla(ist, date(2026, 11, 24), [6, 35, 41], "lpg", bekleme_dk=[2, 5])
    assert basarisiz == []
    assert [c[1] for c in ist.cagrilar] == [6, 35, 41, 35, 41, 41]
    assert sorted(pd.read_parquet(yol)["il_kodu"].unique()) == [6, 35, 41]
    # bekleme kalmadıysa eksik döner
    ist = SahteIstemci(gecici_hata={35: 5})
    _, basarisiz = e.il_topla(ist, date(2026, 11, 25), [6, 35], "lpg", bekleme_dk=[2])
    assert basarisiz == [35]


def test_servis_durunca_kalan_iller_sonraki_turda_denenir_ve_kesici_sifirlanir(dizin):
    ist = SahteIstemci(durdur=1)    # ilk sorgu: "art arda hata", tur yarıda kesilir
    yol, basarisiz = e.il_topla(ist, date(2026, 11, 24), [6, 35, 41], "akaryakit", bekleme_dk=[2])
    assert basarisiz == [] and ist.sifirlama == 2
    assert [c[1] for c in ist.cagrilar] == [6, 6, 35, 41]


def test_sure_siniri_asilacaksa_beklenmez(dizin):
    ist = SahteIstemci(gecici_hata={35: 1})
    _, basarisiz = e.il_topla(ist, date(2026, 11, 24), [6, 35], "lpg", bekleme_dk=[10],
                              son_an=e.time.monotonic() + 60)
    assert basarisiz == [35] and [c[1] for c in ist.cagrilar] == [6, 35]


def test_lpg_geri_doldurma(dizin):
    iller = [6, 35, 41]
    bugun = date(2026, 12, 10)
    ist = SahteIstemci()
    for g in (date(2026, 12, 5), date(2026, 12, 9)):           # tam günler
        e.il_topla(ist, g, iller, "lpg")
    e.il_topla(SahteIstemci(hatali_iller=[35, 41]), date(2026, 12, 8), iller, "lpg")   # yarım gün
    ist = SahteIstemci()
    s = e.lpg_geri_doldur(ist, e.EpdkAyarlari(lpg_geri_gun=30), bugun, iller)
    # 06-07 hiç yok (3+3 il), 08'de 2 il eksik; en yeniden başlanır; bugün (10) ve tam günler sorulmaz
    assert [(c[2].day, c[1]) for c in ist.cagrilar] == [(8, 35), (8, 41), (7, 6), (7, 35), (7, 41),
                                                         (6, 6), (6, 35), (6, 41)]
    assert s == {"gun": 3, "il": 8, "eksik_kalan": {}}
    for g in range(5, 10):
        assert e.eksik_iller(e.gun_dosyasi("lpg", date(2026, 12, g)), iller) == []
    # ikinci çalışma: yapacak iş yok
    ist = SahteIstemci()
    assert e.lpg_geri_doldur(ist, e.EpdkAyarlari(), bugun, iller)["gun"] == 0 and ist.cagrilar == []


def test_lpg_geri_doldurma_istek_siniri_ve_hata(dizin):
    iller = [6, 35, 41]
    bugun = date(2026, 12, 10)
    e.il_topla(SahteIstemci(), date(2026, 12, 1), iller, "lpg")
    ist = SahteIstemci()
    s = e.lpg_geri_doldur(ist, e.EpdkAyarlari(lpg_geri_azami_istek=4), bugun, iller)
    assert len(ist.cagrilar) == 4 and s["eksik_kalan"]["2026-12-08"] == 2
    # bir günde hata kalırsa daha eski günlere geçilir (sürekli hata veren bir il eskileri engellemesin)
    ist = SahteIstemci(hatali_iller=[35])
    s = e.lpg_geri_doldur(ist, e.EpdkAyarlari(), bugun, iller)
    assert {c[2].day for c in ist.cagrilar} == set(range(2, 9)) and len(s["eksik_kalan"]) == 7   # 09 tamam
    # servis art arda hata verip durursa (kesici) daha eski günler bu çalışmada denenmez
    ist = SahteIstemci(durdur=100)
    s = e.lpg_geri_doldur(ist, e.EpdkAyarlari(), bugun, iller)
    assert len(ist.cagrilar) == 1 and len(s["eksik_kalan"]) == 7


def test_akaryakit_anlik_goruntusu_baska_gune_yazilmaz(dizin, monkeypatch):
    monkeypatch.setattr(e, "EpdkIstemci", lambda ayar: SahteIstemci())
    s = e.topla(e.EpdkAyarlari(), gun=date(2020, 1, 1), iller=[6], sekiz_firma=False)
    assert s["akaryakit"] is None and s["lpg"] is not None
    assert not e.gun_dosyasi("akaryakit", date(2020, 1, 1)).exists()


def test_sekiz_firma_doldur(tmp_path):
    yol = tmp_path / "sekiz.csv"
    ayar = e.EpdkAyarlari(sekiz_firma_baslangic="2026-11-01", sekiz_firma_azami_gun=5)
    ist = SahteIstemci()
    # ilk çalışma: 10 eksik gün var, en yeni 5'i alınır
    assert e.sekiz_firma_doldur(ist, ayar, date(2026, 11, 10), yol) == 5
    d = pd.read_csv(yol)
    assert d["tarih"].tolist() == ["2026-11-06", "2026-11-07", "2026-11-08", "2026-11-09", "2026-11-10"]
    # ikinci çalışma: eski 5 gün doldurulur, son 2 gün tazelenir (azami 7)
    ayar.sekiz_firma_azami_gun = 7
    ist.cagrilar.clear()
    assert e.sekiz_firma_doldur(ist, ayar, date(2026, 11, 10), yol) == 7
    alinan = [c[1].day for c in ist.cagrilar]
    assert alinan == [1, 2, 3, 4, 5, 9, 10]
    d = pd.read_csv(yol)
    assert len(d) == 10 and d["tarih"].is_unique and d["tarih"].is_monotonic_increasing
    assert d.loc[d["tarih"] == "2026-11-10", "fiyat"].item() == 90.0


def test_deneme_basta_sayilir_calisma_yarida_kesilse_de(dizin):
    class Kesilen(SahteIstemci):
        def il_lpg(self, gun, il):
            if il == 35:
                raise SystemExit("adım zaman sınırı")
            return super().il_lpg(gun, il)
    with pytest.raises(SystemExit):
        e.il_topla(Kesilen(), date(2026, 11, 24), [6, 35, 41], "lpg")
    durum = e.durum_oku(e.gun_dosyasi("lpg", date(2026, 11, 24)))
    assert durum["deneme"] == 1 and durum["basarisiz"] == [6, 35, 41]


def test_gun_degisince_akaryakit_sorgusu_birakilir(dizin, monkeypatch):
    ist = SahteIstemci(gecici_hata={35: 1})
    gunler = iter([date(2026, 11, 24)] * 2 + [date(2026, 11, 25)] * 10)
    monkeypatch.setattr(e, "bugun", lambda: next(gunler))
    yol, basarisiz = e.il_topla(ist, date(2026, 11, 24), [6, 35, 41], "akaryakit", bekleme_dk=[2])
    assert [c[1] for c in ist.cagrilar] == [6, 35] and basarisiz == [35, 41]   # yeniden tur da yok
    assert sorted(pd.read_parquet(yol)["il_kodu"].unique()) == [6]


def test_sure_dolduysa_il_sorulmaz_ama_durum_yazilir(dizin):
    ist = SahteIstemci()
    yol, basarisiz = e.il_topla(ist, date(2026, 11, 24), [6, 35], "lpg", son_an=e.time.monotonic() - 1)
    assert yol is None and basarisiz == [6, 35] and ist.cagrilar == []
    assert e.durum_oku(e.gun_dosyasi("lpg", date(2026, 11, 24)))["deneme"] == 1


def test_istek_siniri_yeniden_denemeleri_de_sayar(dizin):
    class Pahali(SahteIstemci):
        def il_lpg(self, gun, il):
            self.istek_sayisi += 2          # her il 3 HTTP isteği (2 yeniden deneme) harcasın
            return super().il_lpg(gun, il)
    ist = Pahali()
    _, basarisiz = e.il_topla(ist, date(2026, 11, 24), [6, 35, 41], "lpg", azami_istek=4)
    assert [c[1] for c in ist.cagrilar] == [6, 35] and basarisiz == [41]


def test_eskimis_durum_tamam_gunde_duzeltilir(dizin):
    gun = date(2026, 11, 24)
    e.il_topla(SahteIstemci(), gun, [6, 35], "lpg")
    yol = e.gun_dosyasi("lpg", gun)
    e._durum_yaz(yol, gun, 2, [], [35], 2)            # dosyada 35 var ama durum "alınamadı" diyor
    assert e.il_topla(SahteIstemci(), gun, [6, 35], "lpg") == (None, [])
    d = e.durum_oku(yol)
    assert d["basarisiz"] == [] and d["deneme"] == 2
    # durum.json'u olmayan eski gün: tamam diye yazılır
    (yol.parent / "durum.json").unlink()
    e.il_topla(SahteIstemci(), gun, [6, 35], "lpg")
    assert e.durum_oku(yol)["basarisiz"] == []


def test_kismi_il_calismasi_diger_illerin_eksigini_korur(dizin):
    gun = date(2026, 11, 24)
    yol = e.gun_dosyasi("lpg", gun)
    e.il_topla(SahteIstemci(hatali_iller=[35, 41]), gun, [6, 35, 41], "lpg")
    assert e.durum_oku(yol)["basarisiz"] == [35, 41]
    # zaten alınmış bir il için elle çalışma: 35 ve 41 hâlâ eksik
    e.il_topla(SahteIstemci(), gun, [6], "lpg")
    d = e.durum_oku(yol)
    assert sorted(d["basarisiz"]) == [35, 41] and d["beklenen"] == 3
    # yalnızca 35 alınınca 41 eksik kalır
    e.il_topla(SahteIstemci(), gun, [35], "lpg")
    d = e.durum_oku(yol)
    assert d["basarisiz"] == [41] and d["beklenen"] == 3
    # hepsi alınınca tamam
    e.il_topla(SahteIstemci(), gun, [6, 35, 41], "lpg")
    assert e.durum_oku(yol)["basarisiz"] == []


def test_yeniden_kismi_il_digerlerini_silmez(dizin):
    gun = date(2026, 11, 24)
    yol = e.gun_dosyasi("lpg", gun)
    e.il_topla(SahteIstemci(bos_iller=[81]), gun, [6, 35, 81], "lpg")
    e.il_topla(SahteIstemci(), gun, [35], "lpg", yeniden=True)
    df = pd.read_parquet(yol)
    assert sorted(df["il_kodu"].unique()) == [6, 35] and (df["il_kodu"] == 35).sum() == (df["il_kodu"] == 6).sum()
    d = e.durum_oku(yol)
    assert d["bos"] == [81] and d["basarisiz"] == [] and d["beklenen"] == 3
