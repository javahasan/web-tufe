"""Günlük iş akışının "bugün toplama yapılsın mı?" kararı (.github/workflows/gunluk.yml, karar işi).

GitHub zamanlanmış işleri saatlerce geciktiriyor: 09:17 için kurulan tek tetikleyici Kasım-Aralık
2026'da 1,5-20 saat geç başladı; gece yarısını geçen bir çalışma o günü atlatıp veriyi ertesi güne
yazdı (01.12 ve 09.12 hiç toplanmadı). Bu yüzden iş akışı her saat tetiklenir ve bu betik karar verir:

- İstanbul saatiyle bugünün tüm şehirleri depoda varsa ve EPDK il verisi tamamsa çalışmaz.
- Zamanlanmış tetikleyici 09:00'dan önce gelirse çalışmaz (gece toplanan fiyat sabahkiyle aynı gün
  sayılmasın; 09:00 eski Mac görevinin saati, GitHub planı 09:17'ydi).
- Daha önce başlamış ya da kuyrukta bekleyen başka bir çalışma varsa çalışmaz (o toplayacak; ikisi
  aynı anda toplamasın). 5 saatten uzun süredir "sürüyor" görünen çalışma takılmış sayılır, beklenmez.
- Elle başlatmada saat sınırı yoktur; "zorla" seçilirse ya da erişim testi istenirse her zaman çalışır.

Bugünün klasöründe bazı şehirler eksikse çalışır: `webtufe topla` var olan şehir dosyalarını atlar,
yalnızca eksikleri toplar. Bir gün için en çok PAZAR_AZAMI_DENEME market denemesi yapılır, iki deneme
arasında en az PAZAR_ARALIK_SAAT saat olur (marketfiyati durum.json); kısa bir kesinti bütün hakları
yemesin. EPDK akaryakıt/LPG il verisinde bugün eksik il kaldıysa da çalışır; `webtufe akaryakit`
yalnızca eksik illeri sorar, en çok EPDK_AZAMI_DENEME çalışma (epdk durum.json). Yalnızca EPDK için
başlayan çalışmada market adımı atlanır (GITHUB_OUTPUT "pazar=false"). Sınırlar, sürekli hata veren bir
şehir ya da il yüzünden gün boyu her saat çalışılmasın diye.

Karar verilen gün GITHUB_OUTPUT'a "tarih" olarak da yazılır; toplama adımları bu tarihi kullanır.
Böylece gece yarısını geçen bir çalışma veriyi ertesi güne yazmaz (akaryakıt il servisi yalnızca o anki
fiyatı verdiği için o durumda akaryakıt anlık görüntüsü hiç alınmaz).

Yalnızca standart kütüphane kullanır (iş akışında Python kurulmadan çalışır). Depo durumu GitHub
API'sinden okunur: eylem başladığında kopyalanan commit eski olabilir, API main'in o anki halini verir.
Kararı GITHUB_OUTPUT'a "calis=true|false", "pazar=true|false" ve "tarih=YYYY-AA-GG" olarak yazar,
nedenini ekrana basar.
"""

from __future__ import annotations

import json
import os
import re
import ssl
import sys
import urllib.error
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

TR = ZoneInfo("Europe/Istanbul")
KOK = Path(__file__).resolve().parent.parent
ILK_SAAT = 9
PAZAR_AZAMI_DENEME = 3
PAZAR_ARALIK_SAAT = 2
EPDK_AZAMI_DENEME = 4
EPDK_TURLERI = ("akaryakit", "lpg")
# Bundan uzun süredir "sürüyor" görünen çalışma takılmış sayılır (işlerin zaman sınırı 5 + 240 dk)
TAKILMIS_SAAT = 5


def epdk_eksik(durumlar: dict[str, dict | None]) -> list[str]:
    """Bugün eksik ili kalan ve deneme hakkı bitmemiş EPDK ürünleri. durum.json yoksa o gün hiç
    denenmemiş sayılır (toplayıcı durum.json'u her denemenin başında yazar)."""
    eksik = []
    for tur in EPDK_TURLERI:
        d = durumlar.get(tur)
        if d is None or (d.get("basarisiz") and int(d.get("deneme", 0)) < EPDK_AZAMI_DENEME):
            eksik.append(tur)
    return eksik


def engelleyenler(calismalar: list[dict], bu_calisma: int, simdi: datetime) -> list[int]:
    """Bu çalışmadan önce oluşturulmuş, süren ya da kuyrukta bekleyen çalışmalar (takılmışlar hariç)."""
    sinir = simdi - timedelta(hours=TAKILMIS_SAAT)
    sonuc = []
    for r in calismalar:
        if r["id"] >= bu_calisma:
            continue
        bas = r.get("run_started_at") or r.get("created_at")
        if bas and datetime.fromisoformat(bas.replace("Z", "+00:00")) < sinir:
            print(f"Uyarı: {r['id']} kimlikli çalışma {bas}'den beri sürüyor görünüyor; takılmış sayıldı, "
                  "GitHub'da iptal edilmeli.", file=sys.stderr)
            continue
        sonuc.append(r["id"])
    return sorted(set(sonuc))


def pazar_gerekli(eksik: list[str], simdi: datetime, pazar_deneme: int = 0,
                 pazar_son: datetime | None = None) -> tuple[bool, str]:
    """Bu çalışmada market toplaması yapılsın mı? pazar_son: son market denemesinin zamanı (durum.json)."""
    if not eksik:
        return False, "market fiyatları tamam"
    if pazar_deneme >= PAZAR_AZAMI_DENEME:
        return False, f"eksik şehirler ({', '.join(eksik)}) {pazar_deneme} kez denendi; bugün yeniden denenmeyecek"
    if pazar_deneme and pazar_son and simdi - pazar_son < timedelta(hours=PAZAR_ARALIK_SAAT):
        sonra = pazar_son + timedelta(hours=PAZAR_ARALIK_SAAT)
        return False, (f"eksik şehirler ({', '.join(eksik)}) en son {pazar_son.astimezone(TR):%H:%M}'de denendi; "
                       f"yeniden deneme {sonra.astimezone(TR):%H:%M}'den sonra")
    return True, f"eksik şehirler toplanacak: {', '.join(eksik)}"


def karar(olay: str, simdi: datetime, toplanan: set[str], beklenen: list[str], eski_calisan: list[int],
          mod: str = "tam", zorla: bool = False, epdk: list[str] | None = None,
          pazar_deneme: int = 0, pazar_son: datetime | None = None) -> tuple[bool, str]:
    """olay: "schedule" | "workflow_dispatch"; simdi: İstanbul saati; toplanan: bugünün klasöründeki
    şehirler; beklenen: ayarlardaki şehirler; eski_calisan: engelleyen çalışmaların kimlikleri;
    epdk: bugün eksik ili kalan EPDK ürünleri (epdk_eksik); pazar_deneme / pazar_son: bugün market
    toplamasının kaç kez denendiği ve en son ne zaman (marketfiyati durum.json)."""
    if olay == "workflow_dispatch" and mod == "erisim_testi":
        return True, "erişim testi istendi"
    if olay == "workflow_dispatch" and zorla:
        return True, "elle başlatıldı, zorla seçildi"
    if eski_calisan:
        return False, f"daha önce başlamış çalışma sürüyor ({', '.join(map(str, eski_calisan))}); o toplayacak"
    eksik = [k for k in beklenen if k not in toplanan]
    pazar, pazar_neden = pazar_gerekli(eksik, simdi, pazar_deneme, pazar_son)
    if not pazar and not epdk:
        if eksik:
            return False, f"{simdi:%Y-%m-%d} {pazar_neden}"
        return False, f"{simdi:%Y-%m-%d} zaten toplanmış ({len(beklenen)} şehir, akaryakıt)"
    if olay == "schedule" and simdi.hour < ILK_SAAT:
        return False, f"saat {simdi:%H:%M}; zamanlanmış toplama {ILK_SAAT:02d}:00'dan önce başlamaz"
    if not pazar:
        return True, f"{simdi:%Y-%m-%d} {pazar_neden}; EPDK eksik iller toplanacak: {', '.join(epdk)}"
    if toplanan:
        return True, f"{simdi:%Y-%m-%d} için {pazar_neden}"
    return True, f"{simdi:%Y-%m-%d} henüz toplanmamış"


def pazar_adimi(olay: str, mod: str, zorla: bool, toplanan: set[str], beklenen: list[str], simdi: datetime,
                pazar_deneme: int = 0, pazar_son: datetime | None = None) -> bool:
    """Karar "çalış" ise market adımı da çalışsın mı? Elle "zorla" seçildiyse her zaman (toplanmış
    şehirler yine atlanır)."""
    if olay == "workflow_dispatch" and (zorla or mod == "erisim_testi"):
        return True
    return pazar_gerekli([k for k in beklenen if k not in toplanan], simdi, pazar_deneme, pazar_son)[0]


def beklenen_konumlar(metin: str) -> list[str]:
    """config/ayarlar.yaml'daki toplama.konumlar listesinin şehir adları (yorum satırları hariç)."""
    try:
        import yaml
        return [k["ad"] for k in yaml.safe_load(metin)["toplama"]["konumlar"]]
    except ImportError:
        pass
    blok = re.search(r"^\s*konumlar:\s*\n((?:[ \t]*(?:-.*|#.*)?\n)+)", metin, re.M)
    return re.findall(r"^\s*-\s*\{\s*ad:\s*([\w-]+)", blok.group(1), re.M) if blok else []


def _ssl_baglami() -> ssl.SSLContext:
    # python.org kurulumlu Mac Python'unda sistem sertifikaları yoktur; varsa certifi'ninkini kullan
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        return ssl.create_default_context()


def _api(yol: str, jeton: str, ham: bool = False):
    """GitHub API yanıtı (JSON); ham=True ise dosyanın kendisi (JSON dosyaları için). 404 -> None."""
    istek = urllib.request.Request(
        f"https://api.github.com{yol}",
        headers={"Authorization": f"Bearer {jeton}",
                 "Accept": "application/vnd.github.raw+json" if ham else "application/vnd.github+json",
                 "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "webtufe-gunluk-karar"})
    try:
        with urllib.request.urlopen(istek, timeout=30, context=_ssl_baglami()) as yanit:
            return json.load(yanit)
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise


def main() -> int:
    depo = os.environ["GITHUB_REPOSITORY"]
    jeton = os.environ["GITHUB_TOKEN"]
    olay = os.environ.get("GITHUB_EVENT_NAME", "schedule")
    bu_calisma = int(os.environ.get("GITHUB_RUN_ID", "0"))
    mod = os.environ.get("MOD") or "tam"
    zorla = (os.environ.get("ZORLA") or "false").lower() == "true"
    simdi = datetime.now(TR)

    beklenen = beklenen_konumlar((KOK / "config" / "ayarlar.yaml").read_text(encoding="utf-8"))
    if not beklenen:
        print("config/ayarlar.yaml'da şehir listesi okunamadı", file=sys.stderr)
        return 1
    gun = f"{simdi:%Y-%m-%d}"
    dosyalar = _api(f"/repos/{depo}/contents/data/ham/marketfiyati/tarih={gun}?ref=main", jeton) or []
    toplanan = {m.group(1) for d in dosyalar if (m := re.fullmatch(r"konum=(.+)\.parquet", d.get("name", "")))}
    pazar_durum = _api(f"/repos/{depo}/contents/data/ham/marketfiyati/tarih={gun}/durum.json?ref=main", jeton,
                       ham=True) if any(d.get("name") == "durum.json" for d in dosyalar) else None
    calismalar = []
    for durum in ("in_progress", "queued"):
        yanit = _api(f"/repos/{depo}/actions/workflows/gunluk.yml/runs?status={durum}&per_page=50", jeton)
        calismalar += (yanit or {}).get("workflow_runs", [])
    durumlar = {tur: _api(f"/repos/{depo}/contents/data/ham/epdk/{tur}_il/tarih={gun}/durum.json?ref=main",
                          jeton, ham=True) for tur in EPDK_TURLERI}

    pazar_deneme = int((pazar_durum or {}).get("deneme", 0))
    pazar_son = datetime.fromisoformat(pazar_durum["guncelleme"]) if (pazar_durum or {}).get("guncelleme") else None
    calis, neden = karar(olay, simdi, toplanan, beklenen, engelleyenler(calismalar, bu_calisma, simdi),
                         mod=mod, zorla=zorla, epdk=epdk_eksik(durumlar),
                         pazar_deneme=pazar_deneme, pazar_son=pazar_son)
    pazar = calis and pazar_adimi(olay, mod, zorla, toplanan, beklenen, simdi, pazar_deneme, pazar_son)
    print(f"{'Çalışılacak' if calis else 'Çalışılmayacak'}: {neden}")
    if cikti := os.environ.get("GITHUB_OUTPUT"):
        with open(cikti, "a", encoding="utf-8") as f:
            f.write(f"calis={'true' if calis else 'false'}\npazar={'true' if pazar else 'false'}\ntarih={gun}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
