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


def test_eski_hedefler_ve_eski_adres_yok(monkeypatch, tmp_path):
    """Sayfanın okumadığı dosyalar yüklenmez; silinmiş eski sayfanın adresi çıktıda yok."""
    assert "analiz:gozlem" not in py.HEDEFLER and "analiz:mobilite_gunluk" not in py.HEDEFLER
    assert all(h.startswith("analiz:") for h in py.HEDEFLER)
    assert not hasattr(py, "PANO")
    monkeypatch.setattr(py, "DURUM", tmp_path / "pano_durum.json")
    d = py.durum()
    assert "pano" not in d and d["analiz"].endswith("3nZvE45PD4xhdVcAg51PgU")


def test_belge_yalnizca_hedefleri_yazar(monkeypatch, tmp_path):
    """pano_durum.json'da kalan eski kayıtlar (gozlem, pano:...) veri/guncel belgesine girmez."""
    dosya = tmp_path / "gunluk.csv"
    dosya.write_text("tarih\n2026-12-14\n", encoding="utf-8")
    monkeypatch.setattr(py, "HEDEFLER", {"analiz:gunluk": ("x", dosya)})
    monkeypatch.setattr(py, "DURUM", tmp_path / "pano_durum.json")
    py.DURUM.write_text('{"veri_setleri": {"analiz:gozlem": {"varlik_id": "eski", "tarih": "2026-12-14"},'
                        ' "pano:gunluk": {"varlik_id": "pano", "tarih": "2026-12-01"}}}', encoding="utf-8")
    py.kaydet("gunluk", "yeni", "2026-12-14")          # öneksiz hedef platformun hedefidir
    belge = py.analiz_belgesi(str(tmp_path / "belge.json"))
    assert belge["dosyalar"] == {"gunluk": "/_blob/yeni"} and belge["tarih"] == "2026-12-14"
