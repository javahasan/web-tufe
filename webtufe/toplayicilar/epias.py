"""Saatlik elektrik tüketimi toplayıcısı (EPİAŞ Şeffaflık Platformu).

Kaynak: EPİAŞ Şeffaflık Platformu web servisi, "Gerçek Zamanlı Tüketim"
  POST https://seffaflik.epias.com.tr/electricity-service/v1/consumption/data/realtime-consumption
  gövde: {"startDate": "2026-11-01T00:00:00+03:00", "endDate": "2026-11-30T23:00:00+03:00"}
  yanıt: {"items": [{"date": "2026-11-01T00:00:00+03:00", "time": "00:00", "consumption": 31234.5}, ...]}
Türkiye geneli, saatlik, MWh; veri yaklaşık 2 saat gecikmeyle yayımlanır. İl ya da İstanbul
kırılımı yayımlanmaz.

Kimlik doğrulama: her çalışmada kullanıcı adı ve şifreyle 2 saat geçerli bir bilet (TGT) alınır
(POST https://giris.epias.com.tr/cas/v1/tickets, form alanları username ve password) ve
isteklerde "TGT" başlığıyla gönderilir. Bilet diske yazılmaz.

Hesap bilgileri koda ve depoya girmez. Sırasıyla şuralardan okunur:
  1. EPIAS_KULLANICI ve EPIAS_SIFRE ortam değişkenleri
  2. macOS Anahtar Zinciri'nde "webtufe-epias" adlı kayıt (hesap adı = EPİAŞ kullanıcı adı).
     Kullanıcı kendisi ekler:  security add-generic-password -s webtufe-epias -a <kullanıcı adı> -w

Çıktı (data/ham/epias/):
  tuketim_saatlik.csv   zaman (YYYY-AA-GG SS:00, İstanbul saati), tuketim_mwh
Zaman biçimi İBB trafik indeksiyle (data/ham/ibb_trafik/saatlik.csv) aynıdır; iki seri saat saat
birleştirilebilir. Türkiye 2016'dan beri yaz saati uygulamadığı için saatler +03:00'tür.
"""

from __future__ import annotations

import logging
import os
import re
import subprocess
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
import requests

from ..ayarlar import HAM

log = logging.getLogger(__name__)

KAYNAK = "epias"
BILET_URL = "https://giris.epias.com.tr/cas/v1/tickets"
TUKETIM_URL = "https://seffaflik.epias.com.tr/electricity-service/v1/consumption/data/realtime-consumption"
ISTEMCI = "webtufe/0.1 (fiyat endeksi arastirmasi; +https://github.com/javahasan/web-tufe)"
ANAHTAR_ZINCIRI = "webtufe-epias"
TR = ZoneInfo("Europe/Istanbul")
DIZIN = HAM / KAYNAK
ILK_GUN = date(2023, 1, 1)          # trafik verisinden (Eylül 2024) önceki bir yıl da yıllık karşılaştırma için
PARCA_GUN = 31                      # bir istekte en çok bu kadar gün
GERI_GUN = 3                        # son kayıttan önceki günler de yeniden istenir (gerçek zamanlı veri düzeltilebilir)
BEKLEME_SN = 1.5
SUTUNLAR = ["zaman", "tuketim_mwh"]


class HesapBilgisiYok(RuntimeError):
    pass


def hesap_bilgisi() -> tuple[str, str]:
    """(kullanıcı adı, şifre); önce ortam değişkenleri, sonra macOS Anahtar Zinciri."""
    k, s = os.environ.get("EPIAS_KULLANICI"), os.environ.get("EPIAS_SIFRE")
    if k and s:
        return k, s
    # EPIAS_KULLANICI tek başına verilirse Anahtar Zinciri'nde o hesap adıyla aranır (aynı servis
    # adıyla birden fazla kayıt varsa doğrusunu seçmek için)
    hesap = ["-a", k] if k else []
    try:
        bilgi = subprocess.run(["security", "find-generic-password", "-s", ANAHTAR_ZINCIRI, *hesap],
                               capture_output=True, text=True, timeout=20)
        m = re.search(r'"acct"<blob>="([^"]*)"', bilgi.stdout)
        sifre = subprocess.run(["security", "find-generic-password", "-s", ANAHTAR_ZINCIRI, *hesap, "-w"],
                               capture_output=True, text=True, timeout=20)
        if bilgi.returncode == 0 and sifre.returncode == 0 and m and sifre.stdout.strip():
            return (k or m.group(1)), sifre.stdout.rstrip("\n")
        if bilgi.returncode == 0 and sifre.returncode == 0 and not sifre.stdout.strip():
            raise HesapBilgisiYok(
                f"Anahtar Zinciri'ndeki \"{ANAHTAR_ZINCIRI}\" kaydının şifresi boş"
                + (f" (hesap adı: {m.group(1)})" if m else "") + ". Boş kaydı silin ya da şifreyi güncelleyin: "
                f"security add-generic-password -U -s {ANAHTAR_ZINCIRI} -a <EPİAŞ kullanıcı adı> -w")
    except (OSError, subprocess.SubprocessError):
        pass
    raise HesapBilgisiYok(
        "EPİAŞ hesap bilgisi bulunamadı. macOS Anahtar Zinciri'ne ekleyin: "
        f"security add-generic-password -s {ANAHTAR_ZINCIRI} -a <EPİAŞ kullanıcı adı> -w "
        "(şifre istenir), ya da EPIAS_KULLANICI ve EPIAS_SIFRE ortam değişkenlerini tanımlayın.")


def bilet_al(oturum: requests.Session | None = None) -> str:
    kullanici, sifre = hesap_bilgisi()
    r = (oturum or requests).post(BILET_URL, data={"username": kullanici, "password": sifre},
                                  headers={"Accept": "text/plain", "User-Agent": ISTEMCI}, timeout=60)
    if r.status_code not in (200, 201) or not r.text.strip().startswith("TGT-"):
        # Yanıt gövdesi yazdırılmaz (hesap bilgisi yankılanabilir); yalnızca durum kodu
        raise RuntimeError(f"EPİAŞ girişi başarısız (HTTP {r.status_code}). Kullanıcı adı ve şifreyi kontrol edin.")
    return r.text.strip()


def _zaman_metni(g: date, saat: int = 0) -> str:
    return f"{g.isoformat()}T{saat:02d}:00:00+03:00"


def seri_coz(yanit: dict) -> pd.DataFrame:
    """Servis yanıtı -> zaman (YYYY-AA-GG SS:00, İstanbul saati), tuketim_mwh."""
    kayitlar = (yanit or {}).get("items") or []
    if not kayitlar:
        return pd.DataFrame(columns=SUTUNLAR)
    df = pd.DataFrame(kayitlar)
    z = pd.to_datetime(df["date"], utc=True).dt.tz_convert(TR)
    out = pd.DataFrame({"zaman": z.dt.strftime("%Y-%m-%d %H:00"), "tuketim_mwh": pd.to_numeric(df["consumption"], errors="coerce")})
    return out.dropna().drop_duplicates("zaman", keep="last").sort_values("zaman").reset_index(drop=True)


def parca_cek(bas: date, son: date, bilet: str, oturum: requests.Session | None = None, deneme: int = 3) -> pd.DataFrame:
    govde = {"startDate": _zaman_metni(bas), "endDate": _zaman_metni(son, 23)}
    for i in range(1, deneme + 1):
        try:
            r = (oturum or requests).post(TUKETIM_URL, json=govde, timeout=120,
                                          headers={"TGT": bilet, "Accept": "application/json", "User-Agent": ISTEMCI})
            r.raise_for_status()
            return seri_coz(r.json())
        except requests.RequestException as e:
            if i == deneme:
                raise
            log.warning("EPİAŞ isteği başarısız (%s), %ss sonra tekrar: %s – %s", e, 2 ** i, bas, son)
            time.sleep(2 ** i)


def birlestir(eski: pd.DataFrame, yeni: pd.DataFrame) -> pd.DataFrame:
    """Aynı saatte yeni değer eskisinin yerine geçer."""
    df = pd.concat([eski, yeni], ignore_index=True).drop_duplicates("zaman", keep="last")
    return df.sort_values("zaman").reset_index(drop=True)


def _oku(yol: Path) -> pd.DataFrame:
    return pd.read_csv(yol, dtype={"zaman": str}) if yol.exists() else pd.DataFrame(columns=SUTUNLAR)


def _yaz_csv(df: pd.DataFrame, yol: Path) -> None:
    yol.parent.mkdir(parents=True, exist_ok=True)
    gecici = yol.with_suffix(".tmp")
    df.to_csv(gecici, index=False)
    gecici.replace(yol)


def araliklar(bas: date, son: date, gun: int = PARCA_GUN) -> list[tuple[date, date]]:
    out, g = [], bas
    while g <= son:
        s = min(son, g + timedelta(days=gun - 1))
        out.append((g, s))
        g = s + timedelta(days=1)
    return out


def topla(dizin: Path | None = None, ilk_gun: date | None = None) -> dict:
    """Son kayıttan (GERI_GUN gün öncesinden) bugüne kadar saatlik tüketimi çeker ve birleştirir.
    Dosya yoksa ILK_GUN'den başlar. Mac kapalı kaldığı günler bir sonraki çalışmada dolar."""
    dizin = dizin or DIZIN
    yol = dizin / "tuketim_saatlik.csv"
    eski = _oku(yol)
    bugun = datetime.now(TR).date()
    bas = (ilk_gun or ILK_GUN) if eski.empty else max(ILK_GUN, date.fromisoformat(eski["zaman"].max()[:10]) - timedelta(days=GERI_GUN))
    with requests.Session() as oturum:
        bilet = bilet_al(oturum)
        parcalar = []
        for i, (a, b) in enumerate(araliklar(bas, bugun)):
            if i:
                time.sleep(BEKLEME_SN)
            parcalar.append(parca_cek(a, b, bilet, oturum))
    yeni = pd.concat(parcalar, ignore_index=True) if parcalar else pd.DataFrame(columns=SUTUNLAR)
    df = birlestir(eski, yeni)
    _yaz_csv(df, yol)
    log.info("EPİAŞ saatlik tüketim: %s'den istendi, %d yeni saat; toplam %d (%s – %s)", bas,
             len(df) - len(eski), len(df), df["zaman"].min() if len(df) else None, df["zaman"].max() if len(df) else None)
    return {"yeni_saat": len(df) - len(eski), "toplam": len(df), "ilk": df["zaman"].min() if len(df) else None,
            "son": df["zaman"].max() if len(df) else None, "istek": len(parcalar)}
