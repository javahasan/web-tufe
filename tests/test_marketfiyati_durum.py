"""marketfiyati durum.json: karar adımı bir gün için kaç kez denendiğine bakar (scripts/gunluk_karar.py)."""
import json

import pandas as pd
import pytest

from webtufe.toplayicilar import marketfiyati as m


class Sahte:
    hatali: set = set()

    def __init__(self, ayar):
        pass

    def konum_topla(self, konum, sorgular, tarih=None):
        if konum["ad"] in self.hatali:
            raise RuntimeError("bağlantı")
        return pd.DataFrame([{"urun_id": "1", "fiyat": 10.0, "indeks_zamani": "10.12.2026 08:16"}])


class Ayar:
    izinler = {"marketfiyati": True}
    konumlar = [{"ad": "ankara"}, {"ad": "istanbul"}]


@pytest.fixture
def dizin(tmp_path, monkeypatch):
    monkeypatch.setattr(m, "HAM", tmp_path)
    monkeypatch.setattr(m, "MarketFiyatiToplayici", Sahte)
    monkeypatch.setattr(m, "kurallari_yukle", lambda k: None)
    monkeypatch.setattr(m, "sorgulari_cikar", lambda k: ["süt"])
    return tmp_path / "marketfiyati" / "tarih=2026-12-10"


def test_deneme_ve_basarisiz_yazilir(dizin, monkeypatch):
    monkeypatch.setattr(Sahte, "hatali", {"istanbul"})
    m.topla(Ayar(), tarih="2026-12-10")
    d = json.loads((dizin / "durum.json").read_text(encoding="utf-8"))
    assert (d["tarih"], d["deneme"], d["basarisiz"]) == ("2026-12-10", 1, ["istanbul"])
    monkeypatch.setattr(Sahte, "hatali", set())
    m.topla(Ayar(), tarih="2026-12-10")
    d = json.loads((dizin / "durum.json").read_text(encoding="utf-8"))
    assert (d["deneme"], d["basarisiz"]) == (2, [])
    # her şehir tamamken çalışma deneme saymaz
    m.topla(Ayar(), tarih="2026-12-10")
    assert json.loads((dizin / "durum.json").read_text(encoding="utf-8"))["deneme"] == 2


def test_erisim_testi_durum_yazmaz(dizin):
    m.topla(Ayar(), tarih="2026-12-10", sorgu_siniri=1)
    assert not (dizin / "durum.json").exists()
