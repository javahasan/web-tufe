"""marketfiyati: kaynağın güncelleme günü (indeks_zamani) kayıt gününü tutmayan satırlar kaydedilmez.

Kaynak günde bir kez günceller; güncellemeden önce yapılan toplama önceki günün fiyatını bugünün
tarihiyle kaydediyordu (02.12 ve 10.12.2026). Yeni fiyatlar toplama sürerken de sunulmaya başlayabiliyor
(15.12.2026 İstanbul: ilk 64/244 sorgu 14.12'nin fiyatı): o zaman eski satırlı sorgular hemen yeniden
sorulur. Satırlar ve API sentetik; ağa çıkılmaz, gerçekten beklenmez.
"""
import json
import logging

import pandas as pd
import pytest
import yaml

from webtufe import ayarlar as ayarlar_modulu
from webtufe import cli
from webtufe.ayarlar import ToplamaAyarlari, ayarlari_yukle
from webtufe.toplayicilar import marketfiyati as m

TARIH = "2026-12-15"
ESKI = "14.12.2026 10:55"
YENI = "15.12.2026 08:27"


def _satirlar(zamanlar: list) -> pd.DataFrame:
    return pd.DataFrame({"urun_id": [str(i) for i in range(len(zamanlar))], "fiyat": 10.0,
                         "indeks_zamani": zamanlar})


# --- kaynak_gunu_suz ---

def test_hepsi_bugunse_dokunulmaz():
    df = _satirlar(["15.12.2026 08:16", "15.12.2026 08:27"])
    assert m.kaynak_gunu_suz(df, TARIH, "ankara") is df


def test_hepsi_eskiyse_sehir_kaydedilmez(caplog):
    with caplog.at_level(logging.ERROR):
        assert m.kaynak_gunu_suz(_satirlar([ESKI] * 3), TARIH, "ankara") is None
    assert "[ankara] kaynak yenilenmemiş (indeks günü 14.12.2026" in caplog.text


def test_bir_kismi_eskiyse_o_satirlar_atilir(caplog):
    df = _satirlar([ESKI, "15.12.2026 08:16", "15.12.2026 08:20", "15.12.2026 08:21"])
    with caplog.at_level(logging.WARNING):
        sonuc = m.kaynak_gunu_suz(df, TARIH, "izmir")
    assert list(sonuc["urun_id"]) == ["1", "2", "3"] and list(sonuc.index) == [0, 1, 2]
    assert "1 satır (%25.0) başka günün fiyatı (indeks günü 14.12.2026" in caplog.text


def test_indeks_zamani_bos_satirlar_tutulur(caplog):
    with caplog.at_level(logging.WARNING):
        sonuc = m.kaynak_gunu_suz(_satirlar([None, "15.12.2026 08:16", "okunamaz", ESKI]), TARIH)
    assert list(sonuc["urun_id"]) == ["0", "1", "2"]
    assert "2 satırda indeks zamanı yok ya da okunamadı" in caplog.text
    # günü okunabilen satırların hepsi eskiyse boşlar şehri kurtarmaz
    assert m.kaynak_gunu_suz(_satirlar([None, ESKI]), TARIH) is None
    # hiçbirinin günü okunamıyorsa (ya da sütun yoksa) denetlenemez, tutulur
    assert len(m.kaynak_gunu_suz(_satirlar([None, None]), TARIH)) == 2
    df = pd.DataFrame({"urun_id": ["1"], "fiyat": [10.0]})
    assert m.kaynak_gunu_suz(df, TARIH) is df


def test_indeks_gunleri_tek_satir_okuyucusuyla_ayni():
    degerler = [YENI, ESKI, None, "", "okunamaz", " 15.12.2026 08:16", "2026-12-15"]
    assert [None if pd.isna(g) else g for g in m.indeks_gunleri(_satirlar(degerler))] == \
        [m._indeks_gunu(d) for d in degerler] == ["2026-12-15", "2026-12-14", None, None, None, "2026-12-15", None]


# --- topla: şehir sırası, deneme sonu, kör şehir (toplayıcı sahte) ---

class Sahte:
    """Şehir başına sentetik satırlar döndüren toplayıcı (ağa çıkmaz)."""
    satirlar: dict = {}
    hatali: set = set()
    sorulan: list = []

    def __init__(self, ayar):
        pass

    def konum_topla(self, konum, sorgular, tarih=None):
        self.sorulan.append(konum["ad"])
        if konum["ad"] in self.hatali:
            raise RuntimeError("bağlantı")
        return _satirlar(self.satirlar[konum["ad"]])


class Ayar:
    izinler = {"marketfiyati": True}
    konumlar = [{"ad": "istanbul_anadolu"}, {"ad": "ankara"}, {"ad": "izmir"}]


@pytest.fixture
def dizin(tmp_path, monkeypatch):
    monkeypatch.setattr(m, "HAM", tmp_path)
    monkeypatch.setattr(m, "MarketFiyatiToplayici", Sahte)
    monkeypatch.setattr(m, "kurallari_yukle", lambda k: None)
    monkeypatch.setattr(m, "sorgulari_cikar", lambda k: ["süt"])
    monkeypatch.setattr(Sahte, "sorulan", [])
    monkeypatch.setattr(Sahte, "hatali", set())
    return tmp_path / "marketfiyati" / f"tarih={TARIH}"


def _durum(dizin) -> dict:
    return json.loads((dizin / "durum.json").read_text(encoding="utf-8"))


def test_tamamen_eski_sehir_denemeyi_durdurur(dizin, monkeypatch, caplog):
    # İlk şehrin bütün satırları önceki günün: kaynak yenilenmemiş, kalan şehirler de eski olurdu.
    # Zaten toplanmış şehir (izmir) başarısız sayılmaz.
    dizin.mkdir(parents=True)
    _satirlar([YENI]).to_parquet(dizin / "konum=izmir.parquet")
    monkeypatch.setattr(Sahte, "satirlar", {"istanbul_anadolu": [ESKI] * 2, "ankara": [YENI]})
    with caplog.at_level(logging.ERROR):
        yazilan, basarisiz = m.topla(Ayar(), tarih=TARIH)
    assert yazilan == [] and basarisiz == ["istanbul_anadolu", "ankara"]
    assert Sahte.sorulan == ["istanbul_anadolu"]
    assert not (dizin / "konum=istanbul_anadolu.parquet").exists()
    assert not (dizin / "konum=ankara.parquet").exists()
    assert "kalan şehirler (ankara) bu denemede toplanmadı" in caplog.text
    assert (_durum(dizin)["deneme"], _durum(dizin)["basarisiz"]) == (1, ["istanbul_anadolu", "ankara"])


def test_kismen_eski_sehir_kaydedilir_ve_toplama_surer(dizin, monkeypatch):
    monkeypatch.setattr(Sahte, "satirlar", {"istanbul_anadolu": [ESKI, YENI], "ankara": [YENI], "izmir": [YENI]})
    yazilan, basarisiz = m.topla(Ayar(), tarih=TARIH)
    assert basarisiz == [] and len(yazilan) == 3
    assert list(pd.read_parquet(dizin / "konum=istanbul_anadolu.parquet")["indeks_zamani"]) == [YENI]


def test_son_sehir_tamamen_eskiyse_kalan_yok(dizin, monkeypatch, caplog):
    monkeypatch.setattr(Sahte, "satirlar", {"istanbul_anadolu": [YENI], "ankara": [YENI], "izmir": [ESKI]})
    with caplog.at_level(logging.ERROR):
        yazilan, basarisiz = m.topla(Ayar(), tarih=TARIH)
    assert len(yazilan) == 2 and basarisiz == ["izmir"]
    assert "kalan şehirler" not in caplog.text


def test_baglanti_hatasi_denemeyi_durdurmaz(dizin, monkeypatch):
    # Yalnızca "kaynak yenilenmemiş" durdurur; tek şehrin ağ hatası diğerlerini engellemez
    monkeypatch.setattr(Sahte, "satirlar", {"ankara": [YENI], "izmir": [YENI]})
    monkeypatch.setattr(Sahte, "hatali", {"istanbul_anadolu"})
    yazilan, basarisiz = m.topla(Ayar(), tarih=TARIH)
    assert basarisiz == ["istanbul_anadolu"] and len(yazilan) == 2


def test_indeks_zamani_hic_okunamayan_sehir_kaydedilir_komut_hata_verir(dizin, monkeypatch, caplog):
    # API'nin yanıt biçimi değişirse koruma kör kalır: veri kaybolmasın (kaydedilir), ama komut 0 dışı
    # kodla bitsin ki GitHub'daki iş e-postayla bildirsin
    monkeypatch.setattr(Sahte, "satirlar", {"istanbul_anadolu": [None, "bozuk"], "ankara": [YENI], "izmir": [YENI]})
    with caplog.at_level(logging.ERROR), pytest.raises(SystemExit) as e:
        m.topla(Ayar(), tarih=TARIH)
    assert isinstance(e.value.code, str) and "istanbul_anadolu" in e.value.code   # çıkış kodu 1
    assert "indexTime" in e.value.code and "Toplanamayan" not in e.value.code
    assert "[istanbul_anadolu] hiçbir satırda kaynağın indeks zamanı (indexTime) okunamadı" in caplog.text
    for ad in ("istanbul_anadolu", "ankara", "izmir"):
        assert (dizin / f"konum={ad}.parquet").exists(), ad
    assert _durum(dizin)["basarisiz"] == []
    # başarısız şehir de varsa iletide o da yazılır
    monkeypatch.setattr(Sahte, "hatali", {"ankara"})
    with pytest.raises(SystemExit) as e:
        m.topla(Ayar(), tarih=TARIH, konum_adlari=["istanbul_anadolu", "ankara"], yeniden=True)
    assert "Toplanamayan konumlar: ankara" in e.value.code


def test_kor_sehirde_topla_komutu_sifir_disi_kodla_biter(dizin, monkeypatch):
    monkeypatch.setattr(Sahte, "satirlar", {"istanbul_anadolu": [None], "ankara": [YENI], "izmir": [YENI]})
    monkeypatch.setattr(cli, "ayarlari_yukle", lambda: (None, Ayar()))
    with pytest.raises(SystemExit) as e:
        cli.main(["topla", "--tarih", TARIH])
    assert e.value.code not in (0, None)


def test_erisim_testinde_denetlenmez(dizin, monkeypatch):
    # Erişim testi sahte 1900-01-01 günüyle ve --sorgu-siniri ile çalışır; satırları atılmamalı, indeks
    # zamanı okunamasa da hata verilmez
    monkeypatch.setattr(m, "sorgulari_cikar", lambda k: ["süt", "ekmek"])
    for zamanlar in ([YENI], [None]):
        monkeypatch.setattr(Sahte, "satirlar", {"istanbul_anadolu": zamanlar})
        yazilan, basarisiz = m.topla(Ayar(), tarih="1900-01-01", konum_adlari=["istanbul_anadolu"], sorgu_siniri=2,
                                     yeniden=True)
        assert basarisiz == [] and len(yazilan) == 1


def test_izin_kapaliyken_mesaj_config_ve_kararlara_yonlendirir():
    class Kapali(Ayar):
        izinler = {"marketfiyati": False}

    with pytest.raises(SystemExit) as e:
        m.topla(Kapali())
    mesaj = str(e.value)
    assert "config/ayarlar.yaml" in mesaj and "toplama.izinler.marketfiyati" in mesaj
    assert "docs/KARARLAR.md" in mesaj and "yazılı izni" not in mesaj


# --- kaynak toplama sürerken yenilenince eski satırlı sorgular hemen yeniden sorulur (sahte API) ---

class SahteApi:
    """marketfiyati API'sinin sahtesi. `gecis`inci arama isteğinden sonra kaynak yeni günün fiyatını
    verir (15.12.2026'da İstanbul toplaması sürerken olduğu gibi); `hep_eski` sorgular hep eski gelir;
    `hatali` sorgular yeniden sorulurken HTTP 500 döner. Sorgu başına iki ürün, tek şube."""

    def __init__(self, gecis: int | None, hep_eski=(), hatali=()):
        self.gecis, self.hep_eski, self.hatali = gecis, set(hep_eski), set(hatali)
        self.headers: dict = {}
        self.istekler: list[tuple[str, str | None]] = []   # (uç nokta, sorgu)
        self.aramalar = 0

    def post(self, url, json, timeout):
        sorgu = json.get("keywords")
        self.istekler.append((url.rsplit("/", 1)[1], sorgu))
        if url == m.API_YAKIN:
            return Yanit([{"id": "s1", "marketName": "a101"}])
        self.aramalar += 1
        if sorgu in self.hatali and any(s == sorgu for _, s in self.istekler[:-1]):
            return Yanit(None, 500)
        yeni = self.gecis is not None and self.aramalar > self.gecis and sorgu not in self.hep_eski
        zaman = YENI if yeni else ESKI
        return Yanit({"numberOfFound": 2, "content": [
            {"id": f"{sorgu}-{i}", "title": f"{sorgu} {i}",
             "productDepotInfoList": [{"depotId": "s1", "marketAdi": "a101", "price": 10 + i, "indexTime": zaman}]}
            for i in range(2)]})


class Yanit:
    def __init__(self, veri, kod=200):
        self.veri, self.status_code = veri, kod

    def json(self):
        return self.veri

    def raise_for_status(self):
        pass


SORGULAR = ["pirinç", "süt", "ekmek", "çay", "yumurta"]


@pytest.fixture
def api(tmp_path, monkeypatch):
    """topla gerçek toplayıcıyla, sahte API'yle çalışır; uyku sayılır, gerçekten beklenmez."""
    uykular = []
    monkeypatch.setattr(m.time, "sleep", uykular.append)
    monkeypatch.setattr(m, "HAM", tmp_path)
    monkeypatch.setattr(m, "kurallari_yukle", lambda k: None)
    monkeypatch.setattr(m, "sorgulari_cikar", lambda k: list(SORGULAR))

    def kur(sahte: SahteApi, konumlar=("istanbul_anadolu",)):
        monkeypatch.setattr(m.requests, "Session", lambda: sahte)
        ayar = ToplamaAyarlari(istek_arasi_saniye=2.0, yeniden_deneme=1, azami_sayfa=1,
                               izinler={"marketfiyati": True},
                               konumlar=[{"ad": k, "enlem": 41.0, "boylam": 29.0} for k in konumlar])
        return ayar, uykular, tmp_path / "marketfiyati" / f"tarih={TARIH}"
    return kur


def test_toplama_sirasinda_yenilenince_eski_sorgular_yeniden_sorulur(api, caplog):
    sahte = SahteApi(gecis=2)   # ilk iki sorgu eski, kalanı yeni
    ayar, uykular, dizin = api(sahte)
    with caplog.at_level(logging.WARNING):
        yazilan, basarisiz = m.topla(ayar, tarih=TARIH)
    assert basarisiz == [] and len(yazilan) == 1
    aramalar = [s for uc, s in sahte.istekler if uc == "search"]
    assert aramalar == SORGULAR + ["pirinç", "süt"]   # yalnızca eski satırlı sorgular, bir kez
    df = pd.read_parquet(dizin / "konum=istanbul_anadolu.parquet")
    assert len(df) == 10 and set(df["indeks_zamani"]) == {YENI}
    assert set(df["sorgu"]) == set(SORGULAR)
    assert "2 sorgudaki 4 satır önceki günün (6 satır kayıt gününün); bu sorgular yeniden soruluyor" in caplog.text
    assert "2/2 sorgu yeniden soruldu; önceki günün satırları 4 -> 0" in caplog.text
    assert "başka günün fiyatı" not in caplog.text
    # yeniden sorma aynı istek aralığıyla: ilk istek dışında her istekten önce ~2 sn (sahte uyku)
    assert len(uykular) == len(sahte.istekler) - 1 and all(0 < u <= 2.0 for u in uykular)


def test_yeniden_sorulan_hala_eskiyse_atilir(api, caplog):
    sahte = SahteApi(gecis=2, hep_eski={"pirinç"})
    ayar, _, dizin = api(sahte)
    with caplog.at_level(logging.WARNING):
        yazilan, basarisiz = m.topla(ayar, tarih=TARIH)
    assert basarisiz == [] and len(yazilan) == 1
    df = pd.read_parquet(dizin / "konum=istanbul_anadolu.parquet")
    assert set(df["sorgu"]) == set(SORGULAR) - {"pirinç"} and set(df["indeks_zamani"]) == {YENI}
    assert "önceki günün satırları 4 -> 2" in caplog.text
    assert "2 satır (%20.0) başka günün fiyatı" in caplog.text


def test_yeniden_sorma_hatasi_sehri_dusurmez(api, caplog):
    sahte = SahteApi(gecis=2, hatali={"pirinç"})
    ayar, _, dizin = api(sahte)
    with caplog.at_level(logging.WARNING):
        yazilan, basarisiz = m.topla(ayar, tarih=TARIH)
    assert basarisiz == [] and len(yazilan) == 1
    df = pd.read_parquet(dizin / "konum=istanbul_anadolu.parquet")
    assert set(df["sorgu"]) == set(SORGULAR) - {"pirinç"} and set(df["indeks_zamani"]) == {YENI}
    assert "'pirinç' yeniden sorulamadı" in caplog.text and "1/2 sorgu yeniden soruldu" in caplog.text


def test_yeniden_sorma_art_arda_basarisizsa_sehir_kaydedilir_deneme_durur(api, caplog):
    # İlk üç sorgu eski; yeniden sorulurken üçü de reddedilir (ardisik_hata_siniri 3): sunucu erişimi
    # kesiyor olabilir. Ana döngüdeki ToplamaDurduruldu gibi durulur: şehrin taze satırları kaydedilir,
    # ikinci şehre hiç istek atılmaz ve başarısız sayılır, komut 0 dışı kodla biter (e-posta).
    sahte = SahteApi(gecis=3, hatali={"pirinç", "süt", "ekmek"})
    ayar, _, dizin = api(sahte, konumlar=("istanbul_anadolu", "ankara"))
    assert ayar.ardisik_hata_siniri == 3
    with caplog.at_level(logging.WARNING), pytest.raises(SystemExit) as e:
        m.topla(ayar, tarih=TARIH)
    # yalnızca ilk şehir: şube listesi, 5 sorgu ve 3 yeniden sorma; ankara'nın şube listesi bile sorulmaz
    assert sahte.istekler == [("nearest", None), *[("search", s) for s in SORGULAR],
                              ("search", "pirinç"), ("search", "süt"), ("search", "ekmek")]
    df = pd.read_parquet(dizin / "konum=istanbul_anadolu.parquet")
    assert set(df["sorgu"]) == {"çay", "yumurta"} and set(df["indeks_zamani"]) == {YENI} and len(df) == 4
    assert not (dizin / "konum=ankara.parquet").exists()
    assert (_durum(dizin)["deneme"], _durum(dizin)["basarisiz"]) == (1, ["ankara"])
    assert isinstance(e.value.code, str)   # çıkış kodu 1
    assert "Toplama durduruldu (istanbul_anadolu): 3 yeniden sorma üst üste başarısız" in e.value.code
    assert "istemci kimliğini değiştirerek tekrar denemeyin" in e.value.code
    assert e.value.code.endswith("Toplanamayan konumlar: ankara")
    hatalar = [r.getMessage() for r in caplog.records if r.levelno == logging.ERROR]
    assert any(h.startswith("[istanbul_anadolu] 3 yeniden sorma üst üste başarısız") and
               "kalan şehirler (ankara) bu denemede sorulmadı ve başarısız sayıldı" in h for h in hatalar)
    assert "6 satır (%60.0) başka günün fiyatı" in caplog.text


def test_yeniden_sorma_son_sehirde_durursa_da_komut_hata_verir(api, monkeypatch):
    # Kalan şehir olmasa da (başarısız şehir yok) sunucu erişimi kesiyor olabilir: komut 0 dışı kodla
    # bitmeli ki GitHub'daki iş e-postayla bildirsin
    sahte = SahteApi(gecis=3, hatali={"pirinç", "süt", "ekmek"})
    ayar, _, dizin = api(sahte)
    monkeypatch.setattr(cli, "ayarlari_yukle", lambda: (None, ayar))
    with pytest.raises(SystemExit) as e:
        cli.main(["topla", "--tarih", TARIH])
    assert e.value.code not in (0, None) and "Toplanamayan" not in e.value.code
    assert (dizin / "konum=istanbul_anadolu.parquet").exists() and _durum(dizin)["basarisiz"] == []
    # ToplamaDurduruldu'dan türer: onu yakalayan başka bir çağıran da durur
    assert issubclass(m.YenidenSormaDurduruldu, m.ToplamaDurduruldu)


def test_ayni_urun_eski_ve_yeni_sorguda_gelirse_yenisi_tutulur(api):
    # "pirinç" yeniden sorulsa da eski kalır; aynı ürün-şube "süt" sorgusunda yeni fiyatla da gelir:
    # tekilleştirme yeni satırı tutmalı, ürün kaybolmamalı. Satır sırası korunur.
    sahte = SahteApi(gecis=1, hep_eski={"pirinç"})
    asil = sahte.post

    def post(url, json, timeout):
        yanit = asil(url, json, timeout)
        if json.get("keywords") == "süt":
            yanit.veri["content"][1]["id"] = "pirinç-1"   # pirinç'in ikinci ürünü süt aramasında da çıkar
        return yanit

    sahte.post = post
    ayar, _, dizin = api(sahte)
    m.topla(ayar, tarih=TARIH)
    df = pd.read_parquet(dizin / "konum=istanbul_anadolu.parquet")
    assert list(df["urun_id"]) == ["süt-0", "pirinç-1", "ekmek-0", "ekmek-1", "çay-0", "çay-1", "yumurta-0",
                                   "yumurta-1"]
    assert set(df["indeks_zamani"]) == {YENI}


def test_kaynak_hic_yenilenmediyse_yeniden_sorulmaz_deneme_durur(api):
    sahte = SahteApi(gecis=None)
    ayar, _, _ = api(sahte, konumlar=("istanbul_anadolu", "ankara"))
    yazilan, basarisiz = m.topla(ayar, tarih=TARIH)
    assert yazilan == [] and basarisiz == ["istanbul_anadolu", "ankara"]
    # tek şehir: şube listesi + her sorgu bir kez; ikinci şehre hiç istek atılmaz
    assert len(sahte.istekler) == 1 + len(SORGULAR)


def test_hepsi_yeniyse_yeniden_sorulmaz(api):
    sahte = SahteApi(gecis=0)
    ayar, _, _ = api(sahte, konumlar=("istanbul_anadolu", "ankara"))
    yazilan, basarisiz = m.topla(ayar, tarih=TARIH)
    assert len(yazilan) == 2 and basarisiz == []
    assert len(sahte.istekler) == 2 * (1 + len(SORGULAR))


def test_erisim_testinde_yeniden_sorulmaz(api):
    sahte = SahteApi(gecis=1)
    ayar, _, _ = api(sahte)
    yazilan, basarisiz = m.topla(ayar, tarih="1900-01-01", sorgu_siniri=3)
    assert len(yazilan) == 1 and len(sahte.istekler) == 1 + 3


# --- ayarlar: config'in yenilenme anahtarları toplama ayarlarında tanınır ---

def test_yenilenme_ayarlari_toplama_ayarlarinda_taninir(tmp_path, monkeypatch):
    (tmp_path / "ayarlar.yaml").write_text(
        'toplama:\n  yenilenme_son_saat: "12:30"\n  yenilenme_aralik_dk: 10\n  konumlar: []\n', encoding="utf-8")
    monkeypatch.setattr(ayarlar_modulu, "CONFIG", tmp_path)
    _, toplama = ayarlari_yukle()
    assert (toplama.yenilenme_son_saat, toplama.yenilenme_aralik_dk) == ("12:30", 10)


def test_depodaki_config_anahtarlari_taninir():
    # Değerlere değil yapıya bakılır: config'teki geçerli bir değişiklik testi kırmamalı
    ham = yaml.safe_load((ayarlar_modulu.CONFIG / "ayarlar.yaml").read_text(encoding="utf-8"))
    assert set(ham["toplama"]) <= set(ToplamaAyarlari.__dataclass_fields__)
    _, toplama = ayarlari_yukle()
    assert toplama.konumlar and all({"ad", "enlem", "boylam"} <= set(k) for k in toplama.konumlar)
