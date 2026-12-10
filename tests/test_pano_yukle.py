"""scripts/pano_yukle.py: aynı günün verisi gün içinde tamamlanınca dosya yeniden yüklenir."""

import importlib.util
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("pano_yukle", KOK / "scripts" / "pano_yukle.py")
py = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(py)


def _durum(monkeypatch, tmp_path):
    dosya = tmp_path / "akaryakit_il.csv"
    monkeypatch.setattr(py, "HEDEFLER", {"analiz:akaryakit_il": ("x", dosya)})
    monkeypatch.setattr(py, "DURUM", tmp_path / "pano_durum.json")
    return dosya, lambda: py.durum()["dosyalar"][0]


def test_ayni_gun_degisen_dosya_yeniden_yuklenir(monkeypatch, tmp_path):
    dosya, durum = _durum(monkeypatch, tmp_path)
    dosya.write_text("tarih,il_kodu\n2026-12-10,6\n2026-12-09,35\n", encoding="utf-8")
    assert durum()["yuklenecek"]
    py.kaydet("analiz:akaryakit_il", "v1", durum()["tarih"])
    assert not durum()["yuklenecek"]
    # aynı gün eksik il tamamlandı: tarih aynı, içerik farklı
    dosya.write_text("tarih,il_kodu\n2026-12-10,6\n2026-12-10,35\n", encoding="utf-8")
    d = durum()
    assert d["tarih"] == "2026-12-10" and d["yuklenecek"] and "değişti" in d["neden"]
    py.kaydet("analiz:akaryakit_il", "v2", d["tarih"])
    assert not durum()["yuklenecek"]


def test_imzasiz_eski_kayit_yeniden_yuklenmez(monkeypatch, tmp_path):
    dosya, durum = _durum(monkeypatch, tmp_path)
    dosya.write_text("tarih,il_kodu\n2026-12-10,6\n", encoding="utf-8")
    py.DURUM.write_text('{"veri_setleri": {"analiz:akaryakit_il": {"varlik_id": "v0", "tarih": "2026-12-10"}}}',
                        encoding="utf-8")
    assert not durum()["yuklenecek"]
