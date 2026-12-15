"""scripts/gunluk_karar.py: saatlik tetikleyicide "bugün toplama yapılsın mı?" kararı."""

import importlib.util
import io
import json
import sys
import urllib.error
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

KOK = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("gunluk_karar", KOK / "scripts" / "gunluk_karar.py")
gk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gk)

TR = ZoneInfo("Europe/Istanbul")
SEHIRLER = ["istanbul_anadolu", "ankara", "izmir"]

# Testler kendi config metinleriyle çalışır: depodaki config'in değerleri (izin, saat, şehirler, ilk
# sorgu) meşru olarak değişebilir ve bu testleri kırmamalı. Depodaki config'e yalnızca yapı testleri.
AYAR = """toplama:
  izinler:
    marketfiyati: true   # yorum
  yaricap_km: 5
  yenilenme_son_saat: "14:00"
  yenilenme_aralik_dk: 15
  konumlar:
    - {ad: istanbul_anadolu, enlem: 40.99, boylam: 29.03}
    # - {ad: bursa, enlem: 40.18, boylam: 29.06}
    - {ad: ankara, enlem: 39.92, boylam: 32.85}
    - {ad: izmir, enlem: 38.42, boylam: 27.13}
epdk:
  yenilenme_aralik_dk: 3
"""
KURAL = """kurallar:
  - {madde: "0111121", sorgu: [pirinç, pilavlık], kategori: [Bakliyat]}
  - {madde: "0111192", sorgu: [bulgur]}
"""
KAPALI = AYAR.replace("marketfiyati: true", "marketfiyati: false")


def _depo(tmp_path, ayar: str = AYAR, kural: str | None = KURAL) -> Path:
    kok = tmp_path / "depo"
    (kok / "config").mkdir(parents=True, exist_ok=True)
    (kok / "config" / "ayarlar.yaml").write_text(ayar, encoding="utf-8")
    if kural is not None:
        (kok / "config" / "eslestirme_marketfiyati.yaml").write_text(kural, encoding="utf-8")
    return kok


def _saat(s, d=0):
    return datetime(2026, 12, 11, s, d, tzinfo=TR)


def test_sabah_ilk_tetikleyici_toplar():
    calis, neden = gk.karar("schedule", _saat(9, 41), set(), SEHIRLER, [])
    assert calis and "henüz toplanmamış" in neden


def test_dokuzdan_once_zamanlanmis_toplamaz():
    calis, _ = gk.karar("schedule", _saat(0, 41), set(), SEHIRLER, [])
    assert not calis
    calis, _ = gk.karar("schedule", _saat(8, 59), set(), SEHIRLER, [])
    assert not calis


def test_gece_yarisina_dek_toplar():
    calis, _ = gk.karar("schedule", _saat(23, 41), set(), SEHIRLER, [])
    assert calis


def test_bugun_toplandiysa_calismaz():
    calis, neden = gk.karar("schedule", _saat(14, 41), set(SEHIRLER), SEHIRLER, [])
    assert not calis and "zaten toplanmış" in neden


def test_eksik_sehir_varsa_tamamlar():
    calis, neden = gk.karar("schedule", _saat(14, 41), {"ankara"}, SEHIRLER, [])
    assert calis and "istanbul_anadolu" in neden and "izmir" in neden


def test_sehir_listesine_eklenen_konum_eksik_sayilir():
    calis, _ = gk.karar("schedule", _saat(10), set(SEHIRLER), SEHIRLER + ["bursa"], [])
    assert calis


def test_onceki_calisma_suruyorsa_beklemez_cikar():
    calis, neden = gk.karar("schedule", _saat(10, 41), set(), SEHIRLER, [123])
    assert not calis and "123" in neden


def test_elle_baslatmada_saat_siniri_yok_ama_toplanmissa_calismaz():
    assert gk.karar("workflow_dispatch", _saat(7), set(), SEHIRLER, [])[0]
    assert not gk.karar("workflow_dispatch", _saat(7), set(SEHIRLER), SEHIRLER, [])[0]


def test_zorla_ve_erisim_testi_her_zaman_calisir():
    assert gk.karar("workflow_dispatch", _saat(7), set(SEHIRLER), SEHIRLER, [5], zorla=True)[0]
    assert gk.karar("workflow_dispatch", _saat(7), set(SEHIRLER), SEHIRLER, [5], mod="erisim_testi")[0]
    # zamanlanmış tetikleyicide zorla/erişim testi yok sayılır (girdiler yalnızca elle başlatmada var)
    assert not gk.karar("schedule", _saat(10), set(SEHIRLER), SEHIRLER, [], zorla=True)[0]


def test_ayarlardan_sehir_listesi_yaml_ile_ve_yamlsiz_ayni(monkeypatch):
    metin = (KOK / "config" / "ayarlar.yaml").read_text(encoding="utf-8")
    yaml_ile = gk.beklenen_konumlar(metin)
    assert yaml_ile and all(isinstance(k, str) for k in yaml_ile)
    monkeypatch.setitem(sys.modules, "yaml", None)   # import yaml -> ImportError (Actions'ın sistem Python'ı)
    assert gk.beklenen_konumlar(metin) == yaml_ile


def test_yamlsiz_okuma_yorumdaki_konumlari_almaz(monkeypatch):
    monkeypatch.setitem(sys.modules, "yaml", None)
    metin = """toplama:
  konumlar:
    - {ad: istanbul_anadolu, enlem: 40.99, boylam: 29.03}
    # Ek konumlar:
    # - {ad: bursa, enlem: 40.18, boylam: 29.06}
    - {ad: ankara, enlem: 39.92, boylam: 32.85}
  bekleme_sn: 2
"""
    assert gk.beklenen_konumlar(metin) == ["istanbul_anadolu", "ankara"]


def test_market_tamam_akaryakit_eksikse_calisir():
    calis, neden = gk.karar("schedule", _saat(12, 41), set(SEHIRLER), SEHIRLER, [], epdk=["lpg"])
    assert calis and "lpg" in neden
    # saat sınırı EPDK için de geçerli
    assert not gk.karar("schedule", _saat(3), set(SEHIRLER), SEHIRLER, [], epdk=["lpg"])[0]
    # süren çalışma varsa beklenir
    assert not gk.karar("schedule", _saat(12), set(SEHIRLER), SEHIRLER, [7], epdk=["lpg"])[0]


def test_epdk_eksik_deneme_hakki():
    tamam = {"basarisiz": [], "deneme": 1}
    assert gk.epdk_eksik({"akaryakit": tamam, "lpg": tamam}) == []
    assert gk.epdk_eksik({"akaryakit": None, "lpg": tamam}) == ["akaryakit"]
    assert gk.epdk_eksik({"akaryakit": tamam, "lpg": {"basarisiz": [35], "deneme": 2}}) == ["lpg"]
    # hakkı biten gün için tekrar çalışılmaz
    assert gk.epdk_eksik({"akaryakit": tamam, "lpg": {"basarisiz": [35], "deneme": gk.EPDK_AZAMI_DENEME}}) == []


def test_market_deneme_siniri():
    calis, neden = gk.karar("schedule", _saat(13), {"ankara"}, SEHIRLER, [], pazar_deneme=gk.PAZAR_AZAMI_DENEME)
    assert not calis and "denendi" in neden
    assert gk.karar("schedule", _saat(13), {"ankara"}, SEHIRLER, [], pazar_deneme=gk.PAZAR_AZAMI_DENEME - 1)[0]
    # market hakkı bitse de EPDK eksikse yalnızca onun için çalışılır
    calis, neden = gk.karar("schedule", _saat(13), {"ankara"}, SEHIRLER, [], epdk=["lpg"],
                            pazar_deneme=gk.PAZAR_AZAMI_DENEME)
    assert calis and "EPDK" in neden


def test_engelleyen_calismalar():
    simdi = datetime(2026, 12, 11, 12, 0, tzinfo=TR)
    calismalar = [
        {"id": 10, "run_started_at": "2026-12-11T08:30:00Z"},   # 11:30 TR: sürüyor -> engeller
        {"id": 11, "created_at": "2026-12-11T08:55:00Z"},       # kuyrukta (başlamamış) -> engeller
        {"id": 5, "run_started_at": "2026-12-11T00:30:00Z"},    # 03:30 TR'den beri (8,5 saat): takılmış
        {"id": 20, "run_started_at": "2026-12-11T08:59:00Z"},   # bu çalışmadan sonra -> engellemez
        {"id": 10, "run_started_at": "2026-12-11T08:30:00Z"},   # iki listede birden
    ]
    assert gk.engelleyenler(calismalar, 15, simdi) == [10, 11]


def test_takilmis_sayilma_siniri_sekiz_saat():
    # Karar işi kaynağı saatlerce bekleyebilir: 5-8 saattir süren çalışma artık takılmış sayılmaz
    simdi = datetime(2026, 12, 11, 15, 0, tzinfo=TR)
    assert gk.TAKILMIS_SAAT == 8
    def engeller(bas):
        return gk.engelleyenler([{"id": 3, "run_started_at": bas}], 15, simdi) == [3]

    assert engeller("2026-12-11T06:41:00Z")       # 09:41 TR'den beri, 5 s 19 dk
    assert engeller("2026-12-11T04:00:00Z")       # tam 8 saat
    assert not engeller("2026-12-11T03:59:00Z")


def test_market_denemeleri_arasinda_iki_saat():
    son = _saat(9, 10)
    # son denemeden 1,5 saat sonra: market yok, EPDK de yoksa hiç çalışılmaz
    calis, neden = gk.karar("schedule", _saat(10, 41), {"ankara"}, SEHIRLER, [], pazar_deneme=1, pazar_son=son)
    assert not calis and "11:10'den sonra" in neden
    # 2 saati geçince yeniden denenir
    assert gk.karar("schedule", _saat(11, 41), {"ankara"}, SEHIRLER, [], pazar_deneme=1, pazar_son=son)[0]
    # beklerken EPDK eksikse yalnızca EPDK için çalışılır, market adımı atlanır
    calis, neden = gk.karar("schedule", _saat(10, 41), {"ankara"}, SEHIRLER, [], epdk=["lpg"],
                            pazar_deneme=1, pazar_son=son)
    assert calis and "EPDK" in neden and "denendi" in neden
    assert not gk.pazar_adimi("schedule", "tam", False, {"ankara"}, SEHIRLER, _saat(10, 41), 1, son)
    assert gk.pazar_adimi("schedule", "tam", False, {"ankara"}, SEHIRLER, _saat(11, 41), 1, son)


def test_market_adimi_hakki_bitince_atlanir():
    hepsi = set(SEHIRLER)
    assert not gk.pazar_adimi("schedule", "tam", False, hepsi, SEHIRLER, _saat(12))
    assert not gk.pazar_adimi("schedule", "tam", False, {"ankara"}, SEHIRLER, _saat(12), gk.PAZAR_AZAMI_DENEME)
    assert gk.pazar_adimi("schedule", "tam", False, {"ankara"}, SEHIRLER, _saat(12), gk.PAZAR_AZAMI_DENEME - 1)
    # elle "zorla": market adımı her zaman (toplanmış şehirler yine atlanır)
    assert gk.pazar_adimi("workflow_dispatch", "tam", True, hepsi, SEHIRLER, _saat(12), gk.PAZAR_AZAMI_DENEME)


def test_mac_tetikleyicisi_dokuzdan_once_hicbir_durumda_baslatmaz():
    # scripts/gunluk_tetikle.sh oturum açılınca da (RunAtLoad) çalışır ve kararı "schedule" olarak
    # verdirir: gece ya da sabah erken açılan oturum toplama başlatmamalı
    for saat in (_saat(0, 30), _saat(6), _saat(8, 59)):
        assert not gk.karar("schedule", saat, set(), SEHIRLER, [])[0]
        assert not gk.karar("schedule", saat, {"ankara"}, SEHIRLER, [], epdk=["akaryakit", "lpg"])[0]
    assert gk.karar("schedule", _saat(9), set(), SEHIRLER, [])[0]


# --- market toplaması kapalıysa (toplama.izinler.marketfiyati) ---

def test_izin_kapaliysa_market_adimi_yok_epdk_surer():
    calis, neden = gk.karar("schedule", _saat(10), set(), SEHIRLER, [], izin=False)
    assert not calis and "kapalı" in neden and "toplama.izinler.marketfiyati" in neden
    calis, neden = gk.karar("schedule", _saat(10), set(), SEHIRLER, [], epdk=["lpg"], izin=False)
    assert calis and "EPDK" in neden
    assert not gk.pazar_adimi("schedule", "tam", False, set(), SEHIRLER, _saat(10), izin=False)
    # elle "zorla" da kapalı kaynağı toplatmaz (toplayıcı SystemExit ile düşer, her saat e-posta gider)
    assert not gk.pazar_adimi("workflow_dispatch", "tam", True, set(), SEHIRLER, _saat(10), izin=False)


def test_izin_yaml_ile_ve_yamlsiz(monkeypatch):
    assert KAPALI != AYAR
    assert gk.market_izni(AYAR) and not gk.market_izni(KAPALI)
    monkeypatch.setitem(sys.modules, "yaml", None)
    assert gk.market_izni(AYAR) and not gk.market_izni(KAPALI)
    assert not gk.market_izni("toplama:\n  konumlar: []\n")
    # yorum satırındaki "marketfiyati: true" sayılmaz
    assert not gk.market_izni("toplama:\n  izinler:\n    # marketfiyati: true\n    marketfiyati: false\n")


# --- config: konumlar, yenilenme ayarları, ilk sorgu (Actions'ın sistem Python'unda yaml olmayabilir) ---

def test_config_yaml_ile_ve_yamlsiz_ayni(monkeypatch):
    yaml_ile = (gk.konumlar_oku(AYAR), gk.yenilenme_ayarlari(AYAR), gk.ilk_sorgu(KURAL), gk.market_izni(AYAR))
    assert yaml_ile == ([{"ad": "istanbul_anadolu", "enlem": 40.99, "boylam": 29.03},
                         {"ad": "ankara", "enlem": 39.92, "boylam": 32.85},
                         {"ad": "izmir", "enlem": 38.42, "boylam": 27.13}], ("14:00", 15, 5.0), "pirinç", True)
    monkeypatch.setitem(sys.modules, "yaml", None)
    assert (gk.konumlar_oku(AYAR), gk.yenilenme_ayarlari(AYAR), gk.ilk_sorgu(KURAL), gk.market_izni(AYAR)) == yaml_ile


def test_depodaki_config_yaml_ile_ve_yamlsiz_ayni_okunur(monkeypatch):
    # Depodaki config'e yalnızca yapı testi: Actions'ın yaml'sız Python'u da aynı değerleri okumalı ve
    # kararın okuduğu anahtarlar bulunmalı. Değerler sabitlenmez (meşru bir config değişikliği CI'ı ve
    # endeksi durdurmasın).
    ayar = (KOK / "config" / "ayarlar.yaml").read_text(encoding="utf-8")
    kural = (KOK / "config" / "eslestirme_marketfiyati.yaml").read_text(encoding="utf-8")
    yaml_ile = (gk.konumlar_oku(ayar), gk.yenilenme_ayarlari(ayar), gk.ilk_sorgu(kural), gk.market_izni(ayar))
    konumlar, (son_saat, aralik, yaricap), sorgu, _ = yaml_ile
    assert konumlar and all({"ad", "enlem", "boylam"} <= set(k) and isinstance(k["enlem"], float) for k in konumlar)
    assert len({k["ad"] for k in konumlar}) == len(konumlar)
    assert gk.indeks_zamani(f"15.12.2026 {son_saat}") and isinstance(aralik, int) and yaricap > 0
    assert isinstance(sorgu, str) and sorgu
    import yaml
    assert "marketfiyati" in (yaml.safe_load(ayar)["toplama"].get("izinler") or {})
    monkeypatch.setitem(sys.modules, "yaml", None)
    assert (gk.konumlar_oku(ayar), gk.yenilenme_ayarlari(ayar), gk.ilk_sorgu(kural), gk.market_izni(ayar)) == yaml_ile


def test_yenilenme_ayarlari_varsayilan_ve_tirnaksiz_saat(monkeypatch):
    assert gk.yenilenme_ayarlari("toplama:\n  konumlar: []\n") == ("14:00", 15, 5.0)
    # tırnaksız 12:30'u YAML altmışlık sayı (750) okur
    tirnaksiz = "toplama:\n  yenilenme_son_saat: 12:30\n  yenilenme_aralik_dk: 10\n"
    assert gk.yenilenme_ayarlari(tirnaksiz)[:2] == ("12:30", 10)
    monkeypatch.setitem(sys.modules, "yaml", None)
    assert gk.yenilenme_ayarlari(tirnaksiz)[:2] == ("12:30", 10)
    # başka bölümdeki aynı adlı anahtar okunmaz
    assert gk.yenilenme_ayarlari("toplama:\n  konumlar: []\nepdk:\n  yenilenme_aralik_dk: 3\n")[:2] == ("14:00", 15)
    assert gk.yenilenme_ayarlari('toplama:\n  yenilenme_son_saat: "25:00"\n')[0] == "14:00"


def test_yenilenme_araligi_denetlenir(monkeypatch, capsys):
    # 1-60 arası tam sayı; boş, negatif, sıfır, ondalıklı ya da metin -> uyarı ve 15. yaml'lı ve yaml'sız aynı.
    gecerli = {"1": 1, "60": 60, '"10"': 10, "10  # dk": 10}
    gecersiz = ["", "0", "-5", "61", "10.5", "abc", "true", "~"]
    for yaml_yok in (False, True):
        if yaml_yok:
            monkeypatch.setitem(sys.modules, "yaml", None)
        for deger, beklenen in gecerli.items():
            assert gk.yenilenme_ayarlari(f"toplama:\n  yenilenme_aralik_dk: {deger}\n")[1] == beklenen, deger
        assert "Uyarı" not in capsys.readouterr().err
        for deger in gecersiz:
            assert gk.yenilenme_ayarlari(f"toplama:\n  yenilenme_aralik_dk: {deger}\n")[1] == 15, (deger, yaml_yok)
            assert "yenilenme_aralik_dk geçersiz" in capsys.readouterr().err, (deger, yaml_yok)


def test_son_saat_aralik_disi_ya_da_saniyeliyse_uyari_ve_varsayilan(monkeypatch, capsys):
    # Tırnaksız 24:00 / 25:00 / 14:00:00'ı YAML altmışlık sayı okur (1440 / 1500 / 50400): denetlenmezse
    # kaynagi_bekle ValueError ile düşerdi. Gün içindeki dakika (0-1439) kabul edilir, gerisi uyarı ve
    # 14:00; saniyeli biçim (12:30:00 de) hiç kabul edilmez. yaml'lı ve yaml'sız aynı.
    gecerli = {"9:05": "09:05", "23:59": "23:59", "0:30": "00:30", "09:00": "09:00", '"12:30"': "12:30",
               "'7:15'": "07:15", "12:30  # yorum": "12:30"}
    gecersiz = ["24:00", "25:00", "14:00:00", "12:30:00", "-1:00", "60:00", "1440", '"24:00"', '"14:00:00"',
                "14:60", "true", "", "~", "abc", "12:30.5"]
    for yaml_yok in (False, True):
        if yaml_yok:
            monkeypatch.setitem(sys.modules, "yaml", None)
        for deger, beklenen in gecerli.items():
            assert gk.yenilenme_ayarlari(f"toplama:\n  yenilenme_son_saat: {deger}\n")[0] == beklenen, (deger, yaml_yok)
        assert "Uyarı" not in capsys.readouterr().err
        for deger in gecersiz:
            assert gk.yenilenme_ayarlari(f"toplama:\n  yenilenme_son_saat: {deger}\n")[0] == "14:00", (deger, yaml_yok)
            assert "yenilenme_son_saat geçersiz" in capsys.readouterr().err, (deger, yaml_yok)


def test_yamlsiz_okuma_pyyaml_gibi_cevirir():
    # yaml'sız okuma tırnaksız tam sayıları PyYAML (YAML 1.1) gibi çevirir; ötekiler metin kalır (ondalık,
    # mantıksal ve boş değeri denetim iki okumada da reddeder)
    import yaml
    for metin in ("14:00", "24:00", "25:00", "14:00:00", "9:05", "0:30", "09:00", "750", "010", "0x1F", "0b11",
                  "-1:00", "+15", "1_000", "0", '"14:00"', "'10'", "abc", "14:60", "10.5", "12:30.5", "true", "~"):
        pyyaml = yaml.safe_load(f"x: {metin}")["x"]
        if isinstance(pyyaml, (int, str)) and not isinstance(pyyaml, bool):
            assert gk._yaml_skaler(metin) == pyyaml, metin
        else:
            assert gk._yaml_skaler(metin) == metin, metin


# --- kaynağın günlük güncellemesini bekleme ---

DUN = datetime(2026, 12, 10, 11, 7, tzinfo=TR)


class Saat:
    """Sahte saat: uyku saati ileri alır, gerçekten beklenmez."""

    def __init__(self, bas: datetime):
        self.simdi = bas
        self.uykular: list[float] = []

    def __call__(self) -> datetime:
        return self.simdi

    def uyku(self, sn: float) -> None:
        assert sn >= gk.ASGARI_UYKU_SN   # kaynağa dakikada birden sık bakılmaz
        self.uykular.append(sn)
        self.simdi += timedelta(seconds=sn)


class Kaynak:
    """Sahte yoklama: `guncelleme` anından önce dünün indeks saatini, sonra o anı verir. `hatali`daki
    sıra numaralı yoklamalar (1'den) None döner (ağ hatası); hata=True ise hepsi. kor=True ise yanıtın
    indexTime'ı okunamaz (IndeksOkunamadi)."""

    def __init__(self, saat: Saat, guncelleme: datetime | None, hata: bool = False, hatali=(), kor: bool = False):
        self.saat, self.guncelleme, self.hata, self.hatali, self.kor, self.sayi = \
            saat, guncelleme, hata, set(hatali), kor, 0

    def __call__(self):
        self.sayi += 1
        if self.kor:
            raise gk.IndeksOkunamadi("yanıttaki 10 ürünün hiçbirinde okunabilir indexTime yok")
        if self.hata or self.sayi in self.hatali:
            return None
        return self.guncelleme if self.guncelleme and self.saat() >= self.guncelleme else DUN


def _bekle(bas: datetime, guncelleme: datetime | None, hata: bool = False, son_saat: str = "14:00",
           aralik_dk: int = 15, **kaynak):
    s = Saat(bas)
    k = Kaynak(s, guncelleme, hata, **kaynak)
    sonuc = gk.kaynagi_bekle(bas.date(), bas, k, s, s.uyku, son_saat, aralik_dk)
    return sonuc, s, k


def test_kaynak_guncellenmisse_beklemeden_toplanir():
    (pazar, metin), s, k = _bekle(_saat(9, 41), _saat(8, 16))
    assert pazar and "son indeks saati 08:16" in metin and s.uykular == [] and k.sayi == 1


def test_guncelleme_yeniyse_yirmi_dakikasi_dolana_dek_beklenir():
    (pazar, metin), s, k = _bekle(_saat(9, 41), _saat(9, 35))
    assert pazar and s.uykular == [14 * 60] and k.sayi == 2
    assert s.simdi == _saat(9, 55)


def test_guncellenmemisse_on_bes_dakikada_bir_bakilir(capsys):
    # 11:20'de güncellenen kaynak: 09:41'den 15 dk arayla bakılır; 11:26'da görülür, 11:40'ta toplanır
    (pazar, metin), s, k = _bekle(_saat(9, 41), _saat(11, 20))
    assert pazar and "11:20" in metin
    assert s.uykular == [15 * 60] * 7 + [14 * 60]
    assert s.simdi == _saat(11, 40) and k.sayi == 9
    assert "henüz güncellenmedi" in capsys.readouterr().out


def test_son_saate_kadar_guncellenmezse_market_atlanir(capsys):
    (pazar, metin), s, k = _bekle(_saat(9, 41), None)
    assert not pazar
    assert metin.startswith("kaynak 14:00'e kadar yenilenmedi; bu çalışmada market adımı atlandı, sonraki "
                            "tetikleyiciler beklemeden birer kez bakar (kaynağın son güncellemesi 10.12 11:07; ")
    assert "son yoklama başarısız" not in metin
    # son bekleme 14:00'e kısaltılır ve 14:00'te son bir kez bakılır
    assert s.simdi == _saat(14) and s.uykular[-1] == 4 * 60 and all(u <= 15 * 60 for u in s.uykular)
    assert k.sayi == len(s.uykular) + 1
    assert "::warning::kaynak 14:00'e kadar yenilenmedi" in capsys.readouterr().out


def test_hic_basarili_yoklama_yoksa_uc_kez_dakika_arayla_yinelenir_sonra_toplanir(capsys):
    (pazar, metin), s, k = _bekle(_saat(9, 41), None, hata=True)
    assert pazar and "denetlenemedi" in metin and "4 yoklama (4 başarısız)" in metin
    assert s.uykular == [gk.ILK_YOKLAMA_ARASI_SN] * gk.ILK_YOKLAMA_TEKRAR == [60] * 3
    assert k.sayi == 1 + gk.ILK_YOKLAMA_TEKRAR
    assert "::warning::kaynağın güncellemesi denetlenemedi" in capsys.readouterr().out


def test_ilk_yoklama_yinelemede_basarirsa_olagan_bekleme(capsys):
    # İlk iki yoklama başarısız, üçüncüsü "güncellenmedi": olağan 15 dk'lık beklemeye geçilir
    (pazar, metin), s, k = _bekle(_saat(9, 41), _saat(10, 30), hatali={1, 2})
    assert pazar and "son indeks saati 10:30" in metin
    assert s.uykular[:2] == [60, 60] and s.uykular[2] == 15 * 60
    assert "::warning::" not in capsys.readouterr().out


def test_basarili_yoklamadan_sonra_gecici_hata_beklemeyi_bitirmez(capsys):
    # 09:41 "güncellenmedi"; 09:56 ve 10:11 yoklamaları başarısız: bilinmiyor, beklemeye devam;
    # 10:26 güncelleme (10:20) görülür
    (pazar, metin), s, k = _bekle(_saat(9, 41), _saat(10, 20), hatali={2, 3})
    assert pazar and "son indeks saati 10:20" in metin and "(2 başarısız)" in metin
    assert s.uykular[:3] == [15 * 60] * 3
    cikti = capsys.readouterr().out
    assert cikti.count("::warning::") == 2 and "durumu bilinmiyor; son başarılı yoklamaya göre" in cikti
    assert "denetlenemedi" not in cikti


def test_basarili_yoklamadan_sonra_hatalar_sinira_dek_surerse_market_atlanir():
    (pazar, metin), s, k = _bekle(_saat(9, 41), None, hatali=set(range(2, 100)))
    assert not pazar and s.simdi == _saat(14)
    assert "kaynak 14:00'e kadar yenilenmedi" in metin and "son yoklama başarısız" in metin


def test_bugun_guncellendi_dedikten_sonra_hata_gelirse_toplanir():
    # 09:41'de 09:35 güncellemesi görülür (pay için 14 dk beklenir); 09:55 yoklaması başarısız: bilinen
    # durum "bugün güncellendi", pay doldu, toplanır
    (pazar, metin), s, k = _bekle(_saat(9, 41), _saat(9, 35), hatali={2})
    assert pazar and "son indeks saati 09:35" in metin and k.sayi == 2


def test_indeks_zamani_okunamazsa_hata_yazilir_beklenmeden_toplanir(capsys):
    (pazar, metin), s, k = _bekle(_saat(9, 41), None, kor=True)
    assert pazar and s.uykular == [] and k.sayi == 1
    assert "güncelleme zamanı okunamadı" in metin and "yanıt biçimi değişmiş" in metin
    assert "::error::kaynağın yanıtında güncelleme zamanı okunamadı" in capsys.readouterr().out


def test_dongude_dakikadan_kisa_uyunmaz():
    # Son saate 30 sn kala "güncellenmedi": 30 sn değil 60 sn uyunur, ardından son kez bakılır
    bas = _saat(13, 59) + timedelta(seconds=30)
    (pazar, _), s, k = _bekle(bas, None)
    assert not pazar and s.uykular == [60] and k.sayi == 2
    # payın bitmesine 30 sn kala görülen güncelleme: 60 sn uyunur
    (pazar, _), s, _ = _bekle(_saat(9, 41), _saat(9, 21) + timedelta(seconds=30))
    assert pazar and s.uykular == [60]
    # 1 dk aralık geçerli en küçük değer: 09:50'ye dek dakikada bir, sonra 20 dk'lık pay
    (pazar, _), s, _ = _bekle(_saat(9, 41), _saat(9, 50), aralik_dk=1)
    assert pazar and s.uykular == [60] * 9 + [20 * 60]


def test_son_saatten_sonra_tek_yoklama():
    (pazar, metin), s, k = _bekle(_saat(15, 10), None)
    assert not pazar and s.uykular == [] and k.sayi == 1
    # geç güncelleme (14:30) görülürse toplanır
    (pazar, _), s, k = _bekle(_saat(15, 10), _saat(14, 30))
    assert pazar and s.uykular == [] and k.sayi == 1


def test_bekleme_isin_zaman_sinirini_asmaz():
    # elle 07:00'de başlatma: sınır 14:00 değil, başlangıç + 330 dk = 12:30
    (pazar, metin), s, _ = _bekle(_saat(7), None)
    assert not pazar and "12:30'a kadar" in metin and s.simdi == _saat(12, 30)
    # sınıra 5 dk kala görülen yeni güncelleme için 20 dk beklenmez, toplanır
    bas = _saat(7)
    (pazar, _), s, _ = _bekle(bas, bas + timedelta(minutes=gk.AZAMI_BEKLEME_DK - 5), son_saat="23:00")
    assert pazar and s.simdi <= bas + timedelta(minutes=gk.AZAMI_BEKLEME_DK)


def test_saat_yonelme_eki():
    beklenen = {"14:00": "14:00'e", "12:30": "12:30'a", "12:00": "12:00'ye", "10:00": "10:00'a", "11:20": "11:20'ye",
                "13:45": "13:45'e", "09:06": "09:06'ya", "00:00": "00:00'a", "13:50": "13:50'ye"}
    assert {k: gk._saate(k) for k in beklenen} == beklenen


def test_indeks_zamani_okuma():
    assert gk.indeks_zamani("15.12.2026 08:16") == datetime(2026, 12, 15, 8, 16, tzinfo=TR)
    assert all(gk.indeks_zamani(x) is None for x in (None, "", "2026-12-15", "32.12.2026 08:16"))
    yanit = {"content": [
        {"productDepotInfoList": [{"indexTime": "15.12.2026 08:16"}, {"indexTime": "15.12.2026 08:24"}]},
        {"productDepotInfoList": [{"indexTime": None}, {"indexTime": "14.12.2026 10:55"}]},
        {"productDepotInfoList": None},
    ]}
    assert gk.son_indeks_zamani(yanit) == datetime(2026, 12, 15, 8, 24, tzinfo=TR)
    assert gk.son_indeks_zamani({"content": []}) is None


def test_yoklama_istegi_toplayiciyla_ayni(monkeypatch):
    from webtufe.toplayicilar import marketfiyati as m
    assert gk.KIMLIK == m.KIMLIK and gk.MARKET_API == m.API and gk.YOKLAMA_BOYUTU <= m.SAYFA_BOYUTU
    istekler = []

    def urlopen(istek, timeout, context):
        istekler.append((istek, timeout))
        return io.BytesIO(json.dumps({"content": [{"productDepotInfoList": [{"indexTime": "15.12.2026 09:02"}]}]})
                          .encode())

    monkeypatch.setattr(gk.urllib.request, "urlopen", urlopen)
    konum = {"ad": "istanbul_anadolu", "enlem": 40.99, "boylam": 29.03}
    assert gk.kaynak_yokla(konum, "pirinç", 5.0) == datetime(2026, 12, 15, 9, 2, tzinfo=TR)
    (istek, zaman_asimi), = istekler
    assert istek.full_url == m.API and istek.get_method() == "POST" and zaman_asimi == 30
    assert istek.get_header("User-agent") == "webtufe/0.1 (fiyat endeksi arastirmasi)"
    govde = json.loads(istek.data)
    assert govde == {"keywords": "pirinç", "pages": 0, "size": gk.YOKLAMA_BOYUTU, "latitude": 40.99,
                     "longitude": 29.03, "distance": 5.0}

    def hata(*a, **k):
        raise urllib.error.URLError("ağ yok")

    monkeypatch.setattr(gk.urllib.request, "urlopen", hata)
    assert gk.kaynak_yokla(konum, "pirinç", 5.0) is None
    assert gk.kaynak_yokla(konum, None, 5.0) is None


def _yanit(veri):
    """urlopen'ın sahtesi: verilen gövdeyi (JSON'a çevrilerek ya da bayt olarak) döndürür."""
    govde = veri if isinstance(veri, bytes) else json.dumps(veri).encode()
    return lambda istek, timeout, context: io.BytesIO(govde)


def test_indeks_zamani_okunamayan_yanit_ag_hatasindan_ayrilir(monkeypatch, capsys):
    konum = {"ad": "x", "enlem": 41.0, "boylam": 29.0}
    # ürün var, indexTime yok ya da okunamıyor: API'nin biçimi değişmiş, koruma kör
    for veri in ({"content": [{"productDepotInfoList": [{"indexTime": None}, {"zaman": "15.12.2026 09:02"}]}]},
                 {"content": [{"id": "1"}]},
                 {"content": [{"productDepotInfoList": [{"indexTime": "2026-12-15T09:02"}]}]},
                 {"content": {"urunler": []}}, ["liste"]):
        monkeypatch.setattr(gk.urllib.request, "urlopen", _yanit(veri))
        try:
            gk.kaynak_yokla(konum, "pirinç", 5.0)
        except gk.IndeksOkunamadi:
            pass
        else:
            raise AssertionError(f"IndeksOkunamadi bekleniyordu: {veri}")
    # ürünsüz yanıt ya da JSON olmayan gövde: bilinmiyor (None), ağ hatası gibi
    for veri in ({"content": []}, {"numberOfFound": 0}, b"<html>bakim</html>"):
        monkeypatch.setattr(gk.urllib.request, "urlopen", _yanit(veri))
        assert gk.kaynak_yokla(konum, "pirinç", 5.0) is None, veri
    assert "yanıtında ürün yok" in capsys.readouterr().err


def test_liste_olmayan_sube_listesi_typeerror_degil_indeks_okunamadi(monkeypatch):
    # productDepotInfoList liste değilse (sayı, mantıksal, sözlük, metin) o ürün atlanır; hiçbir üründen
    # okunamazsa IndeksOkunamadi (yanıt biçimi değişti). Eskiden 5 ya da True TypeError'du ve kaynak_yokla
    # bunu try'ın dışında çağırdığı için karar düşerdi.
    for bozuk in (5, True, {"indexTime": "15.12.2026 08:27"}, "15.12.2026 08:27"):
        veri = {"content": [{"productDepotInfoList": bozuk}]}
        assert gk.son_indeks_zamani(veri) is None, bozuk
        with pytest.raises(gk.IndeksOkunamadi):
            gk.yanit_zamani(veri)
        monkeypatch.setattr(gk.urllib.request, "urlopen", _yanit(veri))
        with pytest.raises(gk.IndeksOkunamadi):
            gk.kaynak_yokla({"ad": "x", "enlem": 41.0, "boylam": 29.0}, "pirinç", 5.0)
    # okunabilen ürün varsa bozuk olan yalnızca atlanır
    veri = {"content": [{"productDepotInfoList": 5}, *_urun("15.12.2026 08:27")["content"]]}
    assert gk.yanit_zamani(veri) == datetime(2026, 12, 15, 8, 27, tzinfo=TR)
    assert gk.son_indeks_zamani(["liste"]) is None and gk.son_indeks_zamani({"content": 5}) is None


def test_yanit_okunurken_beklenmeyen_hata_indeks_okunamadi_sayilir(monkeypatch):
    def patla(yanit):
        raise TypeError("'int' object is not iterable")

    monkeypatch.setattr(gk, "son_indeks_zamani", patla)
    with pytest.raises(gk.IndeksOkunamadi, match="yapısı değişmiş"):
        gk.yanit_zamani(_urun("15.12.2026 08:27"))
    # kaynak_yokla da ağ hatası dışında yalnızca IndeksOkunamadi yükseltir (kaynagi_bekle onu bekler)
    monkeypatch.setattr(gk.urllib.request, "urlopen", _yanit(_urun("15.12.2026 08:27")))
    with pytest.raises(gk.IndeksOkunamadi):
        gk.kaynak_yokla({"ad": "x", "enlem": 41.0, "boylam": 29.0}, "pirinç", 5.0)


# --- main: ortam, GitHub API'si, yoklama, saat ve uyku sahte ---

TAMAM = {"basarisiz": [], "deneme": 1}


def _api(dosyalar=(), epdk_tamam=True):
    def api(yol, jeton, ham=False):
        if "/actions/" in yol:
            return {"workflow_runs": []}
        if "/epdk/" in yol:
            return TAMAM if epdk_tamam else None
        if "marketfiyati" in yol and yol.endswith("durum.json?ref=main"):
            return None
        return [{"name": f"konum={k}.parquet"} for k in dosyalar]
    return api


def _main(tmp_path, bas, guncelleme=None, bekle=True, ayar=AYAR, epdk_tamam=True, kaynak=None, **ortam_ek):
    kok = _depo(tmp_path, ayar)
    cikti = tmp_path / "cikti.txt"
    ozet = tmp_path / "ozet.md"
    cikti.unlink(missing_ok=True)
    ozet.unlink(missing_ok=True)
    ortam = {"GITHUB_REPOSITORY": "ornek/depo", "GITHUB_TOKEN": "x", "GITHUB_EVENT_NAME": "schedule",
             "GITHUB_RUN_ID": "100", "GITHUB_OUTPUT": str(cikti), "GITHUB_STEP_SUMMARY": str(ozet), **ortam_ek}
    if bekle:
        ortam["KARAR_BEKLE"] = "1"
    s = Saat(bas)
    k = Kaynak(s, guncelleme, **(kaynak or {}))
    assert gk.main(ortam, api=_api(epdk_tamam=epdk_tamam), yokla=k, saat=s, uyku=s.uyku, kok=kok) == 0
    sonuc = dict(satir.split("=", 1) for satir in cikti.read_text(encoding="utf-8").split())
    return sonuc, k, s, ozet.read_text(encoding="utf-8")


def test_main_karar_bekle_yoksa_kaynaga_bakilmaz(tmp_path):
    # Mac tetikleyicisi KARAR_BEKLE vermez: beklemez, kaynağa istek atmaz
    sonuc, k, s, _ = _main(tmp_path, _saat(9, 5), bekle=False)
    assert sonuc == {"calis": "true", "pazar": "true", "tarih": "2026-12-11"}
    assert k.sayi == 0 and s.uykular == []


def test_main_kaynak_guncellenince_toplar(tmp_path):
    sonuc, k, s, ozet = _main(tmp_path, _saat(9, 41), guncelleme=_saat(10, 30))
    assert sonuc["calis"] == "true" and sonuc["pazar"] == "true" and sonuc["tarih"] == "2026-12-11"
    # 10:41'de görülür (güncellemeden 11 dk sonra), 9 dk daha beklenir
    assert k.sayi == 6 and s.simdi == _saat(10, 50)
    assert "**Kaynak:** kaynak bugün güncellendi (son indeks saati 10:30" in ozet


def test_main_kaynak_guncellenmezse_market_atlanir_epdk_surer(tmp_path):
    sonuc, _, s, ozet = _main(tmp_path, _saat(9, 41))
    assert sonuc == {"calis": "false", "pazar": "false", "tarih": "2026-12-11"} and s.simdi == _saat(14)
    assert "14:00'e kadar yenilenmedi" in ozet
    sonuc, *_ = _main(tmp_path, _saat(9, 41), epdk_tamam=False)
    assert sonuc["calis"] == "true" and sonuc["pazar"] == "false"


def test_main_erisim_testinde_ve_izin_kapaliyken_kaynaga_bakilmaz(tmp_path):
    sonuc, k, *_ = _main(tmp_path, _saat(9, 41), GITHUB_EVENT_NAME="workflow_dispatch", MOD="erisim_testi")
    assert sonuc["calis"] == "true" and k.sayi == 0
    sonuc, k, _, ozet = _main(tmp_path, _saat(9, 41), ayar=KAPALI)
    assert sonuc["calis"] == "false" and sonuc["pazar"] == "false" and k.sayi == 0
    assert "market toplaması kapalı" in ozet
    sonuc, k, *_ = _main(tmp_path, _saat(9, 41), ayar=KAPALI, epdk_tamam=False)
    assert sonuc["calis"] == "true" and sonuc["pazar"] == "false" and k.sayi == 0


def test_main_indeks_zamani_okunamazsa_hata_yazar_ve_toplar(tmp_path, capsys):
    sonuc, k, s, ozet = _main(tmp_path, _saat(9, 41), kaynak={"kor": True})
    assert sonuc == {"calis": "true", "pazar": "true", "tarih": "2026-12-11"} and k.sayi == 1 and s.uykular == []
    assert "**Kaynak:** kaynağın yanıtında güncelleme zamanı okunamadı" in ozet
    assert "::error::" in capsys.readouterr().out


def test_main_tirnaksiz_aralik_disi_son_saat_dusurmez(tmp_path, capsys):
    # Tırnaksız 24:00 (YAML'da 1440) eskiden kaynagi_bekle'de ValueError'du; şimdi uyarı ve 14:00
    sonuc, _, s, ozet = _main(tmp_path, _saat(9, 41), ayar=AYAR.replace('"14:00"', "24:00"))
    assert sonuc["pazar"] == "false" and s.simdi == _saat(14) and "14:00'e kadar yenilenmedi" in ozet
    assert "yenilenme_son_saat geçersiz (1440;" in capsys.readouterr().err


def test_main_yoklama_ilk_konum_ve_ilk_sorguyla(tmp_path, monkeypatch):
    kok = _depo(tmp_path)
    cagrilar = []

    def yokla(konum, sorgu, yaricap):
        cagrilar.append((konum["ad"], sorgu, yaricap))
        return _saat(8, 16)

    monkeypatch.setattr(gk, "kaynak_yokla", yokla)
    s = Saat(_saat(9, 41))
    ortam = {"GITHUB_REPOSITORY": "ornek/depo", "GITHUB_TOKEN": "x", "GITHUB_RUN_ID": "100", "KARAR_BEKLE": "1"}
    assert gk.main(ortam, api=_api(), saat=s, uyku=s.uyku, kok=kok) == 0
    assert cagrilar == [("istanbul_anadolu", "pirinç", 5.0)] and s.uykular == []


# --- elle yoklama: python3 scripts/gunluk_karar.py --yokla ---

def _yokla_komutu(tmp_path, monkeypatch, urlopen, simdi=datetime(2026, 12, 15, 10, 5, tzinfo=TR), **depo):
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)   # jeton gerekmez
    istekler = []

    def kaydeden(istek, timeout, context):
        istekler.append(istek)
        return urlopen(istek, timeout, context)

    monkeypatch.setattr(gk.urllib.request, "urlopen", kaydeden)
    kod = gk.yokla_komutu(kok=_depo(tmp_path, **depo), saat=lambda: simdi)
    return kod, istekler


def _urun(zaman):
    return {"content": [{"productDepotInfoList": [{"indexTime": zaman}]}]}


def test_yokla_bugun_guncellendiyse_0(tmp_path, monkeypatch, capsys):
    kod, istekler = _yokla_komutu(tmp_path, monkeypatch, _yanit(_urun("15.12.2026 08:27")))
    assert kod == 0 and len(istekler) == 1
    assert istekler[0].get_header("User-agent") == gk.KIMLIK and "Authorization" not in istekler[0].headers
    assert json.loads(istekler[0].data)["keywords"] == "pirinç"
    cikti = capsys.readouterr().out
    assert "Kaynağın son indeks saati: 15.12.2026 08:27 (İstanbul)" in cikti
    assert "Bugün (15.12.2026): güncellendi" in cikti


def test_yokla_guncellenmediyse_1(tmp_path, monkeypatch, capsys):
    kod, _ = _yokla_komutu(tmp_path, monkeypatch, _yanit(_urun("14.12.2026 08:19")))
    assert kod == 1 and "Bugün (15.12.2026): henüz güncellenmedi" in capsys.readouterr().out


def test_yokla_hata_ya_da_bilinmiyorsa_2(tmp_path, monkeypatch, capsys):
    def hata(*a, **k):
        raise urllib.error.URLError("ağ yok")

    assert _yokla_komutu(tmp_path, monkeypatch, hata)[0] == 2
    assert "durum bilinmiyor" in capsys.readouterr().err
    assert _yokla_komutu(tmp_path, monkeypatch, _yanit({"content": []}))[0] == 2
    assert _yokla_komutu(tmp_path, monkeypatch, _yanit(_urun(None)))[0] == 2
    assert "yanıt biçimi değişmiş" in capsys.readouterr().err
    # config okunamazsa istek atılmaz
    kod, istekler = _yokla_komutu(tmp_path / "bos", monkeypatch, _yanit(_urun("15.12.2026 08:27")), kural=None)
    assert kod == 2 and istekler == [] and "config okunamadı" in capsys.readouterr().err


def test_yokla_yanit_yapisi_ya_da_beklenmeyen_hata_2(tmp_path, monkeypatch, capsys):
    kod, _ = _yokla_komutu(tmp_path, monkeypatch, _yanit({"content": [{"productDepotInfoList": 5}]}))
    assert kod == 2 and "yanıt biçimi değişmiş" in capsys.readouterr().err

    def patla(*a):
        raise RuntimeError("beklenmeyen")

    monkeypatch.setattr(gk, "kaynak_yokla", patla)
    assert gk.yokla_komutu(kok=_depo(tmp_path), saat=lambda: datetime(2026, 12, 15, 10, 5, tzinfo=TR)) == 2
    assert "beklenmeyen hata: RuntimeError('beklenmeyen')" in capsys.readouterr().err


def test_komut_satiri_yokla_ve_karar(monkeypatch):
    monkeypatch.setattr(gk, "yokla_komutu", lambda: 7)
    monkeypatch.setattr(gk, "main", lambda: 0)
    assert gk.calistir(["--yokla"]) == 7
    assert gk.calistir([]) == 0
