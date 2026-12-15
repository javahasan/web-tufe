"""Web TÜFE Platformu'na günlük dosya yüklemesi için yardımcı.

Zamanlanmış Claude görevi ("webtufe-pano-mansetleri-2") bunu kullanır; haftalık görev
("webtufe-haftalik-gorunum-2") yalnızca `webtufe pano` çıktısını okur, bu betiği kullanmaz.

  .venv/bin/python scripts/pano_yukle.py durum
      Hangi dosyalar yüklenmeye hazır? JSON yazar: hazir, neden, dosyalar[...]
  .venv/bin/python scripts/pano_yukle.py kaydet <hedef> <yeni_varlik_id> <tarih>
      Yüklenen dosyanın kimliğini ve tarihini kaydeder (hedef ör. "analiz:gunluk").
  .venv/bin/python scripts/pano_yukle.py analiz-belgesi <cikti.json>
      Platformun "veri/guncel" belgesini kayıtlı varlık kimliklerinden yazar.
  .venv/bin/python scripts/pano_yukle.py hazirla <klasör>
      Yüklenmeye hazır dosyaları <klasör>'e kopyalar (önce oradaki .csv'leri siler) ve "durum"
      çıktısına her dosya için "yukleme_dosyasi" yolunu ekler. Claude'un yükleme aracı yalnızca
      oturumun kendi klasöründeki dosyaları kabul ettiği için zamanlanmış görev dosyaları kendi
      klasöründeki bu ayrı alt klasörden yükler.

Hedefler "analiz:<dosya adı>" biçimindedir (önek, platformun eski adı "Analiz Masası"ndan kalma;
pano_durum.json kayıtları bu adlarla tutulduğu için değiştirilmedi). Dosyaların adresleri
platformun "veri/guncel" belgesinde tutulur. (Eski "pano:" kayıtları pano_durum.json'da kalabilir;
artık kullanılmaz.) HEDEFLER yalnızca sayfanın okuduğu dosyaları içerir; tests/test_platform.py
bunu sayfanın betikleriyle karşılaştırır.

Bir dosya, verisi o hedefe en son yüklenen veriden daha yeniyse ya da aynı günün verisi yüklendikten
sonra değiştiyse (içerik imzası; eksik şehir/il gün içinde tamamlanınca) hazırdır. (GitHub zamanlanmış
toplamayı saatlerce geciktirebildiği ve Mac her gün açık olmadığı için "bugünün verisi" şartı
aranmaz; gecikmiş ya da birkaç günlük birikmiş veri de ilk fırsatta yüklenir.) Görev önce
`scripts/git_guncelle.sh` ve `webtufe pano` çalıştırır; yükleme kayıtları yalnızca bu bilgisayarda,
data/cikti/pano_durum.json dosyasında tutulur.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

KOK = Path(__file__).resolve().parent.parent
CIKTI = KOK / "data" / "cikti"
PANO_DIZIN = CIKTI / "pano"
DURUM = CIKTI / "pano_durum.json"
HAM = KOK / "data" / "ham" / "marketfiyati"
# Web TÜFE Platformu. 10.12.2026'da yeni claude.ai hesabında yeniden yayımlandı; yükleme kayıtları
# (pano_durum.json) o gün sıfırlandı. Eski hesaptaki sayfalar ve eski pano artık yok.
ANALIZ = "https://claude.ai/artifact/3nZvE45PD4xhdVcAg51PgU"

# hedef -> (artifact, dosya)
# Bütün sekmeler (enflasyon, kişisel enflasyon, makro, akaryakıt ve mobilite, ekonomik analiz, soru
# penceresi) tek sayfadadır. gozlem.csv ve mobilite_gunluk.csv `webtufe pano` ile hâlâ üretilir ama
# sayfa onları okumadığı için yüklenmez (15.12.2026).
HEDEFLER = {
    "analiz:mansetler_gercek": (ANALIZ, CIKTI / "mansetler_gercek.csv"),
    "analiz:akaryakit_ulke": (ANALIZ, PANO_DIZIN / "akaryakit_ulke.csv"),
    "analiz:akaryakit_il": (ANALIZ, PANO_DIZIN / "akaryakit_il.csv"),
    "analiz:mobilite_saatlik": (ANALIZ, PANO_DIZIN / "mobilite_saatlik.csv"),
    "analiz:elektrik_saatlik": (ANALIZ, PANO_DIZIN / "elektrik_saatlik.csv"),
    "analiz:elektrik_gunluk": (ANALIZ, PANO_DIZIN / "elektrik_gunluk.csv"),
    "analiz:elektrik_haftalik": (ANALIZ, PANO_DIZIN / "elektrik_haftalik.csv"),
    "analiz:gunluk": (ANALIZ, PANO_DIZIN / "gunluk.csv"),
    "analiz:aylik": (ANALIZ, PANO_DIZIN / "aylik.csv"),
    "analiz:son_degisimler": (ANALIZ, PANO_DIZIN / "son_degisimler.csv"),
    "analiz:madde_endeksleri": (ANALIZ, PANO_DIZIN / "madde_endeksleri.csv"),
    "analiz:madde_fiyatlari": (ANALIZ, PANO_DIZIN / "madde_fiyatlari.csv"),
    "analiz:agirliklar": (ANALIZ, PANO_DIZIN / "agirliklar.csv"),
    "analiz:mobilite_haftalik": (ANALIZ, PANO_DIZIN / "mobilite_haftalik.csv"),
    "analiz:mobilite_pencereler": (ANALIZ, PANO_DIZIN / "mobilite_pencereler.csv"),
}
# Bir dosyanın "sürümü" (yüklenenden yeni mi?) hangi dosyanın hangi sütununun en büyük değeri.
# Tarih sütunu olmayan dosyalar, birlikte üretildikleri dosyaya bakar. Trafik dosyaları saatlik
# güncellendiği için son ölçüm saatini kullanır; böylece 15:30'daki görev de yeni saatleri yükler.
SURUM = {
    "aylik.csv": ("gunluk.csv", "tarih"),
    "agirliklar.csv": ("gunluk.csv", "tarih"),
    "mobilite_saatlik.csv": ("mobilite_saatlik.csv", "zaman"),
    "mobilite_haftalik.csv": ("mobilite_saatlik.csv", "zaman"),
    "mobilite_pencereler.csv": ("mobilite_saatlik.csv", "zaman"),
    "elektrik_saatlik.csv": ("elektrik_saatlik.csv", "zaman"),
    "elektrik_gunluk.csv": ("elektrik_saatlik.csv", "zaman"),
    "elektrik_haftalik.csv": ("elektrik_saatlik.csv", "zaman"),
}


def _bugun() -> str:
    return datetime.now(ZoneInfo("Europe/Istanbul")).strftime("%Y-%m-%d")


def _kayitlar() -> dict:
    if not DURUM.exists():
        return {"veri_setleri": {}}
    k = json.loads(DURUM.read_text(encoding="utf-8"))
    if "veri_setleri" not in k:          # en eski biçim: yalnızca manşet dosyası
        eski = {a: k[a] for a in ("varlik_id", "tarih", "yuklenme") if a in k}
        k = {"veri_setleri": {"gercek_mansetler": eski} if eski else {}}
    # önceki biçim: önek yoktu, hepsi panonundu
    k["veri_setleri"] = {(a if ":" in a else "pano:" + a): v for a, v in k["veri_setleri"].items()}
    return k


def _dosya_tarihi(yol: Path) -> str | None:
    ad, sutun = SURUM.get(yol.name, (yol.name, "tarih"))
    kaynak = yol.parent / ad
    if not yol.exists() or not kaynak.exists():
        return None
    df = pd.read_csv(kaynak, dtype=str)
    if df.empty or sutun not in df or df[sutun].dropna().empty:
        return None
    return str(df[sutun].dropna().max())


def _imza(yol: Path) -> str | None:
    """Dosya içeriğinin kısa özeti: aynı günün verisi gün içinde tamamlanırsa (eksik şehir ya da il
    sonradan toplandı) tarih değişmez ama imza değişir."""
    return hashlib.sha256(yol.read_bytes()).hexdigest()[:16] if yol.exists() else None


def durum() -> dict:
    bugun = _bugun()
    kayit = _kayitlar()["veri_setleri"]
    gunler = sorted(p.name.split("=", 1)[1] for p in HAM.glob("tarih=*") if any(p.glob("*.parquet")))
    sonuc = {"bugun": bugun, "son_toplama": gunler[-1] if gunler else None, "analiz": ANALIZ, "dosyalar": []}
    for hedef, (artifact, yol) in HEDEFLER.items():
        tarih = _dosya_tarihi(yol)
        imza = _imza(yol)
        eski = kayit.get(hedef, {})
        d = {"hedef": hedef, "sayfa": hedef.split(":")[0], "veri_seti": hedef.split(":", 1)[1], "artifact": artifact,
             "dosya": str(yol), "tarih": tarih, "eski_varlik": eski.get("varlik_id"), "eski_tarih": eski.get("tarih"),
             "yuklenecek": False}
        if tarih is None:
            d["neden"] = "Dosya yok ya da boş (webtufe pano çalıştırıldı mı?)."
        elif eski.get("tarih") and tarih == eski["tarih"] and eski.get("imza") and imza != eski["imza"]:
            d["yuklenecek"] = True
            d["neden"] = f"{tarih} verisi yüklendikten sonra değişti (eksik şehir ya da il sonradan tamamlandı)."
        elif eski.get("tarih") and tarih <= eski["tarih"]:
            d["neden"] = f"{tarih} verisi zaten yüklenmiş; daha yeni toplama yok."
        else:
            d["yuklenecek"] = True
            d["neden"] = "Yüklemeye hazır."
        sonuc["dosyalar"].append(d)
    yuklenecek = [d["hedef"] for d in sonuc["dosyalar"] if d["yuklenecek"]]
    sonuc["hazir"] = bool(yuklenecek)
    sonuc["neden"] = (f"Yüklenecek: {', '.join(yuklenecek)}" if yuklenecek
                      else "Yüklenecek dosya yok (yüklenenden daha yeni veri yok).")
    return sonuc


def hazirla(klasor: str) -> dict:
    d = durum()
    dizin = Path(klasor).expanduser().resolve()
    dizin.mkdir(parents=True, exist_ok=True)
    for eski in dizin.glob("*.csv"):        # yalnızca bu yükleme klasörünün önceki kopyaları
        eski.unlink()
    for x in d["dosyalar"]:
        if x["yuklenecek"]:
            hedef = dizin / (x["veri_seti"] + ".csv")
            shutil.copy2(x["dosya"], hedef)
            x["yukleme_dosyasi"] = str(hedef)
    d["yukleme_klasoru"] = str(dizin)
    return d


def kaydet(hedef: str, varlik_id: str, tarih: str) -> dict:
    if ":" not in hedef:                   # önek verilmediyse platformun hedefi
        hedef = "analiz:" + hedef
    if hedef not in HEDEFLER:
        raise SystemExit(f"Bilinmeyen hedef: {hedef}")
    k = _kayitlar()
    k["veri_setleri"][hedef] = {
        "varlik_id": varlik_id, "tarih": tarih, "imza": _imza(HEDEFLER[hedef][1]),
        "yuklenme": datetime.now(ZoneInfo("Europe/Istanbul")).isoformat(timespec="seconds")}
    DURUM.parent.mkdir(parents=True, exist_ok=True)
    DURUM.write_text(json.dumps(k, ensure_ascii=False, indent=2), encoding="utf-8")
    return k["veri_setleri"][hedef]


def analiz_belgesi(cikti: str) -> dict:
    """Platformun veri/guncel belgesi: her dosyanın en son yüklenen varlığı (yalnızca HEDEFLER'dekiler;
    listeden çıkarılan dosyaların eski kayıtları belgeye girmez)."""
    kayit = _kayitlar()["veri_setleri"]
    dosyalar, tarihler = {}, []
    for hedef in HEDEFLER:
        if not hedef.startswith("analiz:") or hedef not in kayit:
            continue
        dosyalar[hedef.split(":", 1)[1]] = "/_blob/" + kayit[hedef]["varlik_id"]
        if hedef.split(":", 1)[1] in ("gunluk", "aylik", "son_degisimler", "madde_endeksleri"):  # belgenin tarihi Web TÜFE'nin son günüdür
            tarihler.append(kayit[hedef]["tarih"])
    belge = {"tarih": max(tarihler) if tarihler else None,
             "guncelleme": datetime.now(ZoneInfo("Europe/Istanbul")).isoformat(timespec="seconds"),
             "kaynak": "Web TÜFE (marketfiyati.org.tr fiyatları, bu proje); mobilite_* İBB trafik indeksi; akaryakit_* EPDK; elektrik_* EPİAŞ",
             "dosyalar": dosyalar}
    Path(cikti).write_text(json.dumps(belge, ensure_ascii=False, indent=2), encoding="utf-8")
    return belge


if __name__ == "__main__":
    if len(sys.argv) >= 2 and sys.argv[1] == "durum":
        print(json.dumps(durum(), ensure_ascii=False, indent=2))
    elif len(sys.argv) == 5 and sys.argv[1] == "kaydet":
        print(json.dumps(kaydet(sys.argv[2], sys.argv[3], sys.argv[4]), ensure_ascii=False, indent=2))
    elif len(sys.argv) == 3 and sys.argv[1] == "analiz-belgesi":
        print(json.dumps(analiz_belgesi(sys.argv[2]), ensure_ascii=False, indent=2))
    elif len(sys.argv) == 3 and sys.argv[1] == "hazirla":
        print(json.dumps(hazirla(sys.argv[2]), ensure_ascii=False, indent=2))
    else:
        sys.exit("Kullanım: pano_yukle.py durum | hazirla <klasör> | kaydet <hedef> <varlik_id> <tarih> | analiz-belgesi <cikti.json>")
