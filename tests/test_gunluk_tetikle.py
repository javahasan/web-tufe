"""scripts/gunluk_tetikle.sh (Mac tetikleyicisi): başlatma kararı ve bildirimler.

Betik geçici bir depo kopyasında sahte gh, osascript, date, sleep, karar betiği ve `webtufe bakim` ile
çalıştırılır; ağa çıkılmaz, gerçek bildirim gösterilmez. Betik yalnızca Mac'te çalıştığı için
(osascript, launchd, BSD date) testler de yalnızca macOS'ta koşar.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parent.parent

pytestmark = pytest.mark.skipif(sys.platform != "darwin" or not Path("/bin/zsh").exists(),
                                reason="Mac tetikleyicisi (zsh, osascript, BSD date)")

SAHTELER = {
    "gh": """#!/bin/sh
echo "gh $*" >> "$SAHTE_KAYIT"
case "$1" in
  auth) [ -n "$SAHTE_JETON" ] || exit 1; echo "$SAHTE_JETON" ;;
  workflow) if [ "${SAHTE_GH_401:-}" = 1 ]; then echo "HTTP 401: Bad credentials" >&2; exit 1; fi ;;
esac
""",
    "osascript": """#!/bin/sh
for a; do son=$a; done
echo "bildirim: $son" >> "$SAHTE_KAYIT"
""",
    "sleep": """#!/bin/sh
echo "sleep $*" >> "$SAHTE_KAYIT"
""",
    # Betiğin kullandığı iki biçim sabit; günlüğün zaman damgası gerçek date'ten
    "date": """#!/bin/sh
case "$*" in
  *-v-1d*) echo "$SAHTE_DUN" ;;
  *"+%H %F %G-W%V"*) echo "$SAHTE_SAAT $SAHTE_GUN $SAHTE_HAFTA" ;;
  *) exec /bin/date "$@" ;;
esac
""",
}

SAHTE_KARAR = '''import json, os, sys

def beklenen_konumlar(metin):
    return ["istanbul_anadolu", "ankara", "izmir"]

def _api(yol, jeton, ham=False):
    if os.environ.get("SAHTE_AG") == "yok":
        raise OSError("ağ yok")
    return json.loads(os.environ["SAHTE_DUN_DOSYALAR"])

if __name__ == "__main__":
    durum = os.environ["SAHTE_KARAR"]
    if durum == "ag":
        raise SystemExit("urlopen error: ağ yok")
    if durum == "401":
        raise SystemExit("urllib.error.HTTPError: HTTP Error 401: Unauthorized")
    with open(os.environ["GITHUB_OUTPUT"], "a") as f:
        f.write(f"calis={'true' if durum == 'calis' else 'false'}\\n")
    print("Çalışılacak: sahte" if durum == "calis" else "Çalışılmayacak: sahte")
'''

SAHTE_CLI = '''import os, sys
if __name__ == "__main__":
    kod = int(os.environ["SAHTE_BAKIM"])
    if kod == 2:
        print("invalid choice: 'bakim'", file=sys.stderr)
    else:
        print(os.environ.get("SAHTE_BAKIM_CIKTI", ""))
    sys.exit(kod)
'''

TAM = [{"name": f"konum={k}.parquet"} for k in ("istanbul_anadolu", "ankara", "izmir")] + [{"name": "durum.json"}]


class Ortam:
    def __init__(self, tmp: Path):
        self.kok = tmp / "depo"
        (self.kok / "scripts").mkdir(parents=True)
        (self.kok / "config").mkdir()
        (self.kok / "webtufe").mkdir()
        (self.kok / ".venv" / "bin").mkdir(parents=True)
        (self.kok / "scripts" / "gunluk_tetikle.sh").write_text(
            (KOK / "scripts" / "gunluk_tetikle.sh").read_text(encoding="utf-8"), encoding="utf-8")
        (self.kok / "scripts" / "gunluk_karar.py").write_text(SAHTE_KARAR, encoding="utf-8")
        (self.kok / "config" / "ayarlar.yaml").write_text("toplama: {}\n", encoding="utf-8")
        (self.kok / "webtufe" / "__init__.py").write_text("", encoding="utf-8")
        (self.kok / "webtufe" / "cli.py").write_text(SAHTE_CLI, encoding="utf-8")
        (self.kok / ".venv" / "bin" / "python").symlink_to(sys.executable)
        subprocess.run(["git", "init", "-q", str(self.kok)], check=True)
        subprocess.run(["git", "-C", str(self.kok), "remote", "add", "origin",
                        "https://github.com/ornek/depo.git"], check=True)
        self.bin = tmp / "bin"
        self.bin.mkdir()
        for ad, icerik in SAHTELER.items():
            (self.bin / ad).write_text(icerik, encoding="utf-8")
            (self.bin / ad).chmod(0o755)
        self.kayit = tmp / "kayit.txt"
        self.ev = tmp / "ev"
        self.ev.mkdir()
        self.degisken = {
            "SAHTE_JETON": "jeton", "SAHTE_SAAT": "10", "SAHTE_GUN": "2026-12-15", "SAHTE_DUN": "2026-12-14",
            "SAHTE_HAFTA": "2026-W51", "SAHTE_KARAR": "calisma", "SAHTE_DUN_DOSYALAR": json.dumps(TAM),
            "SAHTE_BAKIM": "0",
        }

    def calistir(self, **degisken) -> tuple[str, list[str]]:
        """Betiği çalıştırır; bu çalışmanın günlüğü ve sahte komut kayıtları."""
        self.degisken.update(degisken)
        log = self.kok / "logs" / "tetikle.log"
        once = log.read_text(encoding="utf-8") if log.exists() else ""
        self.kayit.write_text("", encoding="utf-8")
        env = {"PATH": f"{self.bin}:/usr/bin:/bin:/usr/sbin:/sbin", "HOME": str(self.ev),
               "SAHTE_KAYIT": str(self.kayit), **self.degisken}
        subprocess.run(["/bin/zsh", str(self.kok / "scripts" / "gunluk_tetikle.sh")], env=env, check=True,
                       timeout=60)
        return log.read_text(encoding="utf-8")[len(once):], self.kayit.read_text(encoding="utf-8").splitlines()


def _bildirimler(kayit):
    return [s for s in kayit if s.startswith("bildirim: ")]


@pytest.fixture
def ortam(tmp_path):
    return Ortam(tmp_path)


def test_toplanmamissa_baslatir_toplanmissa_baslatmaz(ortam):
    log, kayit = ortam.calistir(SAHTE_KARAR="calis")
    assert "gh workflow run gunluk.yml -R ornek/depo -f mod=tam" in kayit
    assert "başlatıldı" in log and not _bildirimler(kayit)
    log, kayit = ortam.calistir(SAHTE_KARAR="calisma")
    assert not any(s.startswith("gh workflow") for s in kayit)
    assert "Dünün (2026-12-14) market fiyatları tam" in log and "Bakım: sorun yok" in log


def test_saat_22den_sonra_baslatmaz(ortam):
    log, kayit = ortam.calistir(SAHTE_KARAR="calis", SAHTE_SAAT="22")
    assert not any(s.startswith("gh workflow") for s in kayit)
    assert "22:00'ı geçti" in log


def test_jeton_yoksa_gunde_bir_bildirir(ortam):
    log, kayit = ortam.calistir(SAHTE_JETON="")
    assert "gh oturumu bulunamadı" in log
    assert len(_bildirimler(kayit)) == 1 and "GitHub oturumu bulunamadı" in _bildirimler(kayit)[0]
    assert not any(s.startswith("gh workflow") for s in kayit)
    _, kayit = ortam.calistir()
    assert not _bildirimler(kayit)
    _, kayit = ortam.calistir(SAHTE_JETON="", SAHTE_GUN="2026-12-16")
    assert len(_bildirimler(kayit)) == 1


def test_gecersiz_jeton_bildirilir_yeniden_denenmez(ortam):
    log, kayit = ortam.calistir(SAHTE_KARAR="401")
    assert "geçersiz (HTTP 401)" in _bildirimler(kayit)[0]
    assert not any(s.startswith("sleep") for s in kayit)
    assert "Dünün" not in log   # aynı jetonla dünün denetimi de yapılamaz
    _, kayit = ortam.calistir(SAHTE_KARAR="calis", SAHTE_GH_401="1", SAHTE_GUN="2026-12-16")
    assert "geçersiz (HTTP 401)" in _bildirimler(kayit)[0]


def test_ag_yoksa_uc_deneme_ve_bildirim_yok(ortam):
    log, kayit = ortam.calistir(SAHTE_KARAR="ag", SAHTE_AG="yok")
    assert [s for s in kayit if s.startswith("sleep")] == ["sleep 120", "sleep 120"]
    assert "Başlatılamadı." in log and "denetlenemedi" in log
    assert not _bildirimler(kayit)


def test_dun_eksikse_o_gun_icin_bir_kez_bildirir(ortam):
    dosyalar = json.dumps([{"name": "konum=ankara.parquet"}, {"name": "konum=izmir.parquet"}])
    _, kayit = ortam.calistir(SAHTE_DUN_DOSYALAR=dosyalar)
    assert _bildirimler(kayit) == [
        "bildirim: Dün (2026-12-14) market fiyatları eksik: istanbul_anadolu. "
        "Kaçan gün sonradan toplanamaz; ayrıntı GitHub Actions'ta."]
    _, kayit = ortam.calistir()
    assert not _bildirimler(kayit)
    # ertesi gün başka bir "dün"
    _, kayit = ortam.calistir(SAHTE_GUN="2026-12-16", SAHTE_DUN="2026-12-15", SAHTE_DUN_DOSYALAR="null")
    assert "Dün (2026-12-15) market fiyatları toplanmadı" in _bildirimler(kayit)[0]


def test_dun_altidan_once_denetlenmez(ortam):
    log, kayit = ortam.calistir(SAHTE_SAAT="05", SAHTE_DUN_DOSYALAR="null")
    assert not _bildirimler(kayit) and "06:00'dan sonra" in log


def test_bakim_dikkat_haftada_bir_bildirilir(ortam):
    cikti = "Platform 3 gündür güncellenmedi\nayrıntı satırı"
    log, kayit = ortam.calistir(SAHTE_BAKIM="3", SAHTE_BAKIM_CIKTI=cikti)
    assert _bildirimler(kayit) == ["bildirim: Platform 3 gündür güncellenmedi"]
    assert "ayrıntı satırı" in log
    _, kayit = ortam.calistir(SAHTE_GUN="2026-12-16")
    assert not _bildirimler(kayit)
    _, kayit = ortam.calistir(SAHTE_HAFTA="2026-W52")
    assert len(_bildirimler(kayit)) == 1


def test_bakim_komutu_yoksa_sessiz(ortam):
    log, kayit = ortam.calistir(SAHTE_BAKIM="2")
    assert not _bildirimler(kayit) and "Bakım denetimi yapılamadı (çıkış 2)" in log
    assert "invalid choice" not in log
