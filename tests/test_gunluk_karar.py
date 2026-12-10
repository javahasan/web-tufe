"""scripts/gunluk_karar.py: saatlik tetikleyicide "bugün toplama yapılsın mı?" kararı."""

import importlib.util
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

KOK = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("gunluk_karar", KOK / "scripts" / "gunluk_karar.py")
gk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gk)

TR = ZoneInfo("Europe/Istanbul")
SEHIRLER = ["istanbul_anadolu", "ankara", "izmir"]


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
        {"id": 5, "run_started_at": "2026-12-11T01:00:00Z"},    # 04:00 TR'den beri: takılmış -> yok sayılır
        {"id": 20, "run_started_at": "2026-12-11T08:59:00Z"},   # bu çalışmadan sonra -> engellemez
        {"id": 10, "run_started_at": "2026-12-11T08:30:00Z"},   # iki listede birden
    ]
    assert gk.engelleyenler(calismalar, 15, simdi) == [10, 11]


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
