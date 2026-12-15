""".github/workflows/gunluk.yml, constraints.txt ve launchd şablonunun yapısı.

İş akışı yalnızca GitHub'da çalıştığı için adım sırası ve koşulları burada dosyadan denetlenir: market
fiyatlarının kaçan günü sonradan toplanamaz, bu yüzden toplama testlere bağlı olmamalı ve ham veri her
durumda kaydedilmeli.
"""

import importlib.util
import plistlib
import re
import tomllib
from pathlib import Path

import yaml
from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

KOK = Path(__file__).resolve().parent.parent
IS_AKISI = yaml.safe_load((KOK / ".github" / "workflows" / "gunluk.yml").read_text(encoding="utf-8"))
ADIMLAR = IS_AKISI["jobs"]["gunluk"]["steps"]
_spec = importlib.util.spec_from_file_location("gunluk_karar", KOK / "scripts" / "gunluk_karar.py")
gk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gk)


def _adim(ad: str) -> dict:
    return next(s for s in ADIMLAR if s.get("name") == ad)


def _sira(ad: str) -> int:
    return next(i for i, s in enumerate(ADIMLAR) if s.get("name") == ad)


def _kosul(ad: str) -> str:
    return str(_adim(ad).get("if", ""))


def test_toplama_testlerden_once_ve_testlerden_bagimsiz():
    assert _sira("Kurulum") < _sira("Fiyatları topla") < _sira("Akaryakıt fiyatları (EPDK)") < _sira("Testler")
    assert _sira("Testler") < _sira("Endeksi hesapla") < _sira("Manşetler") < _sira("Kaydet") < _sira("Hataları bildir")
    for ad in ("Fiyatları topla", "Akaryakıt fiyatları (EPDK)", "Testler"):
        assert _adim(ad).get("continue-on-error") is True, ad
    assert _adim("Testler")["id"] == "testler"
    assert "steps.testler.outcome == 'success'" in _kosul("Endeksi hesapla")
    assert "steps.hesapla.outcome == 'success'" in _kosul("Manşetler")


def test_kayit_her_durumda_test_hatasinda_yalnizca_ham_veri():
    assert "!cancelled()" in _kosul("Kaydet")
    kaydet = _adim("Kaydet")
    assert kaydet["env"]["HESAP"] == "${{ steps.hesapla.outcome }}"
    calistir = kaydet["run"]
    assert "git add data/ham data/cikti data/referans" in calistir
    assert "git add data/ham data/referans" in calistir
    # commit başlığı karar gününü yazar (gece yarısını geçen çalışma ertesi güne etiketlenmesin)
    assert kaydet["env"]["KARAR_TARIH"] == "${{ needs.karar.outputs.tarih }}"
    assert 'MESAJ="Veri: ${KARAR_TARIH' in calistir and "(kayıt: " in calistir
    assert "for i in 1 2 3 4" in calistir   # itme dört kez denenir


def test_test_hatasi_isi_en_sonda_basarisiz_yapar():
    son = ADIMLAR[-1]
    assert son["name"] == "Hataları bildir"
    assert "!cancelled()" in son["if"] and "steps.testler.outcome == 'failure'" in son["if"]
    assert "steps.topla.outcome == 'failure'" in son["if"] and "steps.akaryakit.outcome == 'failure'" in son["if"]
    assert "::error::" in son["run"] and son["run"].rstrip().endswith("exit 1")
    # erişim testinde hiçbir şey kaydedilmez: "yalnızca ham veri kaydedildi" denmemeli
    assert son["env"]["MOD"] == "${{ inputs.mod }}"
    assert 'if [ "$MOD" = "erisim_testi" ]' in son["run"] and "kayıt yapılmadı (erişim testi)" in son["run"]


def test_toplama_hatasi_ham_veriyi_kaydettirir_ve_bildirir():
    # Toplayıcı 0 dışı kodla biterse (şehir toplanamadı, kaynak yenilenmediği için kaydedilmedi ya da
    # indexTime okunamadı) adım "failure" olur ama iş sürer: "Kaydet" ham veriyi kaydeder, ardından
    # "Hataları bildir" işi başarısız yapar ve GitHub e-postayla bildirir
    topla = _adim("Fiyatları topla")
    assert topla["id"] == "topla" and topla["continue-on-error"] is True
    assert _sira("Fiyatları topla") < _sira("Kaydet") < _sira("Hataları bildir")
    assert "!cancelled()" in _kosul("Kaydet") and "steps.topla" not in _kosul("Kaydet")
    assert "git add data/ham data/referans" in _adim("Kaydet")["run"]
    bildir = _adim("Hataları bildir")
    assert bildir["env"]["TOPLA"] == "${{ steps.topla.outcome }}"
    assert 'if [ "$TOPLA" = "failure" ]' in bildir["run"] and "indexTime" in bildir["run"]


def test_karar_isi_kaynagi_bekleyebilir():
    karar = IS_AKISI["jobs"]["karar"]
    adim = next(s for s in karar["steps"] if s.get("id") == "karar")
    assert adim["env"]["KARAR_BEKLE"] == "1"
    assert adim["run"] == "python3 scripts/gunluk_karar.py"
    # Mac tetikleyicisi aynı betiği beklemeden ve kaynağa istek atmadan çalıştırır
    assert "KARAR_BEKLE" not in (KOK / "scripts" / "gunluk_tetikle.sh").read_text(encoding="utf-8")
    # bekleme işin zaman sınırından önce bitmeli (yoklama ve API istekleri için birkaç dk pay)
    assert karar["timeout-minutes"] == 340
    assert karar["timeout-minutes"] >= gk.AZAMI_BEKLEME_DK + 5
    # yoklamanın okuduğu config dosyaları (ayarlar, eşleme kuralları) seyrek checkout'ta
    checkout = next(s for s in karar["steps"] if str(s.get("uses", "")).startswith("actions/checkout"))
    assert "config" in checkout["with"]["sparse-checkout"].split()


def test_uzun_suren_adimlarin_zaman_siniri():
    assert IS_AKISI["jobs"]["gunluk"]["timeout-minutes"] == 340
    sinirlar = {"Fiyatları topla": 150, "Akaryakıt fiyatları (EPDK)": 100, "Testler": 15, "Endeksi hesapla": 30,
                "Manşetler": 15}
    assert {ad: _adim(ad).get("timeout-minutes") for ad in sinirlar} == sinirlar
    # Sınırı aşan toplama adımı başarısız olur ama iş sürer; "Kaydet" yazılan şehirleri kaydeder
    for ad in ("Fiyatları topla", "Akaryakıt fiyatları (EPDK)"):
        assert _adim(ad).get("continue-on-error") is True, ad


def test_adim_sinirlari_isin_sinirina_sigar():
    # İşin sınırı aşılırsa iş iptal olur, "Kaydet" (!cancelled()) çalışmaz ve toplanan veri kaybolur. Adım
    # sınırlarının toplamı + ~15 dk (checkout, kurulum, kayıt gibi sınırsız adımlar) işin sınırına
    # sığmalı; GitHub'ın barındırılan çalıştırıcılarında iş sınırı en çok 360 dk.
    is_siniri = IS_AKISI["jobs"]["gunluk"]["timeout-minutes"]
    adim_toplami = sum(s.get("timeout-minutes", 0) for s in ADIMLAR)
    assert adim_toplami + 15 <= is_siniri <= 360
    assert IS_AKISI["jobs"]["karar"]["timeout-minutes"] <= 360


def test_eski_kararla_yeniden_baslatma_korumasi_duruyor():
    assert _sira("Karar gününü denetle") < _sira("Kurulum")
    assert "GITHUB_RUN_ATTEMPT" in _adim("Karar gününü denetle")["run"]
    for ad in ("Fiyatları topla", "Akaryakıt fiyatları (EPDK)"):
        assert '--tarih "${{ needs.karar.outputs.tarih }}"' in _adim(ad)["run"], ad


def test_en_az_yetki():
    assert IS_AKISI["permissions"] == {}
    assert IS_AKISI["jobs"]["karar"]["permissions"] == {"contents": "read", "actions": "read"}
    assert IS_AKISI["jobs"]["gunluk"]["permissions"] == {"contents": "write"}


def test_kurulum_sabit_surumlerle_ve_yereldeki_python():
    assert 'pip install -c constraints.txt -e ".[dev]"' in _adim("Kurulum")["run"]
    python = next(s for s in ADIMLAR if str(s.get("uses", "")).startswith("actions/setup-python"))
    assert python["with"]["python-version"] == "3.14"
    assert "constraints.txt" in python["with"]["cache-dependency-path"]


def test_erisim_testi_modu_kayit_yapmaz():
    assert _kosul("Erişim testi") == "inputs.mod == 'erisim_testi'"
    for ad in ("Fiyatları topla", "Akaryakıt fiyatları (EPDK)", "Endeksi hesapla", "Manşetler", "Kaydet",
               "Yeni yılın TÜİK sepeti", "Karar gününü denetle"):
        assert "inputs.mod != 'erisim_testi'" in _kosul(ad), ad


def test_sepet_yoksa_uyari_gorunur():
    assert "::warning::" in _adim("Yeni yılın TÜİK sepeti")["run"]


def test_sabit_surumler_pyproject_alt_sinirlarini_karsilar():
    proje = tomllib.loads((KOK / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    sabit = {}
    for satir in (KOK / "constraints.txt").read_text(encoding="utf-8").splitlines():
        if satir.strip() and not satir.lstrip().startswith("#"):
            ad, surum = re.fullmatch(r"([A-Za-z0-9_.-]+)==(\S+)", satir.strip()).groups()
            sabit[canonicalize_name(ad)] = surum
    gereken = proje["dependencies"] + proje["optional-dependencies"]["dev"]
    for gerek in map(Requirement, gereken):
        ad = canonicalize_name(gerek.name)
        assert ad in sabit, f"{ad} constraints.txt'de sabitlenmemiş"
        assert gerek.specifier.contains(sabit[ad]), f"{ad}=={sabit[ad]} pyproject'teki {gerek.specifier} ile çelişiyor"


def test_launchd_sablonu():
    sablon = (KOK / "scripts" / "launchd" / "local.webtufe.tetikle.plist.ornek").read_text(encoding="utf-8")
    assert "__KOK__" in sablon
    p = plistlib.loads(sablon.replace("__KOK__", "/ornek/web-tufe").encode())
    assert p["Label"] == "local.webtufe.tetikle"
    assert p["RunAtLoad"] is True
    assert p["StartCalendarInterval"] == {"Hour": 9, "Minute": 5}
    assert p["ProgramArguments"] == ["/bin/zsh", "/ornek/web-tufe/scripts/gunluk_tetikle.sh"]
    assert p["StandardOutPath"].startswith("/ornek/web-tufe/logs/")
    assert p["WorkingDirectory"] == "/ornek/web-tufe"


def test_surum_pyproject_ile_ayni():
    import webtufe
    proje = tomllib.loads((KOK / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    assert webtufe.__version__ == proje["version"]
