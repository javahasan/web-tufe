"""Web TÜFE Platformu (pano/platform/): depodaki sayfa, parçaları ve yüklenen dosyalar birbirini tutar.

- index.html parçalardan birleştirilenle aynı (bir parça değişip sayfa yeniden üretilmediyse yakalar),
- sayfanın okuduğu her veri dosyası scripts/pano_yukle.py HEDEFLER'inde var ve HEDEFLER'de sayfanın
  okumadığı dosya yok (okunmayan dosya her gün boşuna yüklenir; eksik dosya sayfada "yok" görünür),
- betiklerin seçtiği öğeler govde.html'de var,
- node kuruluysa betikler sözdizimi denetiminden geçer.
"""

import importlib.util
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parent.parent
PLATFORM = KOK / "pano" / "platform"


def _modul(ad, yol):
    spec = importlib.util.spec_from_file_location(ad, yol)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


birlestir = _modul("birlestir", PLATFORM / "birlestir.py")
pano_yukle = _modul("pano_yukle", KOK / "scripts" / "pano_yukle.py")

JS = {p.name: p.read_text(encoding="utf-8") for p in birlestir.betikler()}
TUM_JS = "".join(JS.values())

# Veri dosyasını adıyla okuyan çağrılar: dosya('gunluk'), T('aylik'), dosyaBekle('…'), dosyaDurumu('…')...
CAGRI = re.compile(r"\b(?:dosya|T|dosyaBekle|dosyaYukle|dosyaDurumu|dosyaYukleniyor|webBekliyorMetin)\(\s*'([a-z_]+)'")
# Ad listesiyle okunanlar: TEMBEL_DOSYA = new Set([...]) ve ['a', 'b'].map(dosyaDurumu) gibi
TEMBEL = re.compile(r"TEMBEL_DOSYA\s*=\s*new Set\(\[([^\]]*)\]")
LISTE = re.compile(r"\[([^\[\]]*)\]\.(?:map|forEach|some|every|filter)\((?:dosya|dosyaDurumu|dosyaBekle|dosyaYukle)\)")


def _okunan_dosyalar():
    adlar = set(CAGRI.findall(TUM_JS))
    for liste in TEMBEL.findall(TUM_JS) + LISTE.findall(TUM_JS):
        adlar |= set(re.findall(r"'([a-z_]+)'", liste))
    return adlar


def test_index_parcalardan_uretilenle_ayni():
    depodaki = (PLATFORM / "index.html").read_text(encoding="utf-8")
    assert birlestir.birlestir() == depodaki, (
        "pano/platform/index.html parçalarla uyuşmuyor: .venv/bin/python pano/platform/birlestir.py ile yeniden üretin"
    )


def test_okunan_dosyalar_ve_yuklenen_dosyalar_ayni():
    hedefler = {ad.split(":", 1)[1] for ad in pano_yukle.HEDEFLER}
    okunan = _okunan_dosyalar()
    assert len(okunan) > 10, okunan  # desen bozulursa test boşa geçmesin
    assert okunan - hedefler == set(), "sayfa okuyor ama pano_yukle.HEDEFLER yüklemiyor"
    assert hedefler - okunan == set(), "pano_yukle.HEDEFLER yüklüyor ama sayfa okumuyor"


def test_hedefler_yalnizca_analiz_belgesine():
    # Sayfa dosya adreslerini tek bir belgeden (veri/guncel) okur; başka artifact'e yükleme kalmadı
    assert {ad.split(":", 1)[0] for ad in pano_yukle.HEDEFLER} == {"analiz"}
    assert {a for a, _ in pano_yukle.HEDEFLER.values()} == {pano_yukle.ANALIZ}
    # Sürüm tablosu da yalnızca yüklenen dosyaları anar (kaldırılan dosya orada unutulmasın)
    yuklenen = {Path(y).name for _, y in pano_yukle.HEDEFLER.values()}
    assert set(pano_yukle.SURUM) <= yuklenen
    assert {k for k, _ in pano_yukle.SURUM.values()} <= yuklenen


def test_betiklerin_sectigi_ogeler_govdede_var():
    govde = (PLATFORM / "govde.html").read_text(encoding="utf-8")
    var = set(re.findall(r'\bid="([^"]+)"', govde)) | set(re.findall(r"\bid:\s*'([A-Za-z0-9_-]+)'", TUM_JS))
    secilen = set(re.findall(r"\$\(\s*'#([A-Za-z0-9_-]+)'\s*\)", TUM_JS))
    assert secilen - var == set()


def test_durum_cipleri_dar_ekranda_satir_kirar():
    # Eskime uyarısı ("… gündür güncellenmedi") eklenince çip metni uzar; nowrap ile 375 px'te sayfa
    # yatay kayardı. Çip satır kırabilmeli ve kapsayıcısından geniş olmamalı.
    stil = (PLATFORM / "stil.css").read_text(encoding="utf-8")
    kural = re.search(r"^\.durum \{([^}]*)\}", stil, re.M)
    assert kural, ".durum kuralı bulunamadı"
    govde = kural.group(1)
    assert "nowrap" not in govde
    assert re.search(r"white-space:\s*normal", govde) and re.search(r"max-width:\s*100%", govde)


@pytest.mark.skipif(shutil.which("node") is None, reason="node kurulu değil")
def test_evds_yok_aciklamasi_koda_gore(tmp_path):
    # "Bağlayıcıyı ekleyin, izin verin, yenileyin" önerisi yalnızca izleyicinin düzeltebileceği
    # durumlarda; not_in_manifest ayrı metin alır: sayfanın bildiriminde EVDS yoktur ya da izleyici bu
    # sayfa için EVDS'yi kapatmıştır (ilk izin sorusunu reddetmek de bunu yapar), ikisi birden söylenir.
    js = JS["07_bant.js"]
    tanimlar = [
        re.search(r"^  const EVDS_BILDIRIM_NEDEN = .*;$", JS["00_temel.js"], re.M).group(0),
        re.search(r"^  const EVDS_BILDIRIM_COZUM = .*;$", JS["00_temel.js"], re.M).group(0),
        re.search(r"^  const EVDS_EKLE_IZIN = .*;$", js, re.M).group(0),
        re.search(r"^  function evdsYokAciklama\(kod\) \{.*?^  \}$", js, re.M | re.S).group(0),
    ]
    kodlar = ["not_in_manifest", "mcp_yok", "not_granted", "server_not_connected", "needs_reauth",
              "blocked_by_policy", "capability_disabled", "server_not_found", None]
    p = tmp_path / "aciklama.js"
    p.write_text("\n".join(tanimlar) + "\nconsole.log(JSON.stringify(" + json.dumps(kodlar)
                 + ".map((k) => evdsYokAciklama(k))));\n", encoding="utf-8")
    r = subprocess.run(["node", str(p)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    sonuc = dict(zip(map(str, kodlar), json.loads(r.stdout)))
    assert sonuc["not_in_manifest"] == [
        "sayfanın EVDS izni tanımlı değil ya da bu sayfa için EVDS’yi kapattınız.",
        "Kapattıysanız sayfanın izin ayarlarından yeniden açın; değilse sayfa sahibinin yetenek bildirimini "
        "güncellemesi gerekir. İzni açtıktan sonra gerekirse sayfayı yenileyin."]
    assert "ekleyin" not in "".join(sonuc["not_in_manifest"])
    for kod in ("mcp_yok", "not_granted", "server_not_connected", "needs_reauth"):
        assert "sayfayı yenileyin" in sonuc[kod][1], kod
    for kod in ("blocked_by_policy", "capability_disabled", "server_not_found", "None"):
        assert sonuc[kod][1] == "" and "ekleyin" not in sonuc[kod][0], kod


def test_sayfada_kurum_ya_da_kisi_izi_yok():
    # Depo ve sayfa herkese açık: soru penceresinin istemi ve sayfa metni bir işvereni, sektörü ya da
    # kişiyi ima etmez (istemdeki rol tarafsızdır), yerel yol ya da e-posta adresi içermez.
    metin = TUM_JS + (PLATFORM / "govde.html").read_text(encoding="utf-8")
    assert not re.search(r"bankası|ekonomi ekibi", metin, re.I)
    # Büyük/küçük harf duyarlı: sayfanın kendi kayıt yolu data/users/… ev dizini değildir
    assert not re.search(r"/Users/|/home/|[\w.+-]+@[\w-]+\.[a-z]{2,}", metin)
    assert "Türkiye’de fiyatları ve enflasyonu izleyen bir ekonomi analistisin." in JS["08_sohbet.js"]


def test_yontem_notu_market_bosluklari_ve_lisans():
    govde = (PLATFORM / "govde.html").read_text(encoding="utf-8")
    # Market boşluklarının bütün cümleleri tek bir span'de: sonraki düzeltme tek yerden yapılır
    bosluk = re.findall(r'<span id="yontem-market-bosluk">(.*?)</span>', govde, re.S)
    assert len(bosluk) == 1
    # 18 Kasım'ın eski fiyatlı satırları çıkarıldı (15.12.2026); "kısmen 17 Kasım" cümlesi artık doğru değil
    assert ("18 Kasım İstanbul kaydından kaynağın 17 Kasım fiyatlarını taşıyan satırlar (%14,6) çıkarıldı; "
            "15 Aralık İstanbul kaydı aynı gün yeniden toplandı.") in bosluk[0]
    assert "kısmen 17 Kasım" not in govde
    assert ("16 Aralık 2026’dan itibaren toplama, kaynağın günlük yenilenmesini bekler; yenileme toplama "
            "sırasında gelirse eski çıkan sorgular hemen yeniden sorulur.") in bosluk[0]
    assert "Sürüm 1.0.0’dan beri" not in govde
    assert "12 Kasım elle toplandı" in bosluk[0] and "Akaryakıt" not in bosluk[0]
    # Lisans cümlesi yalnızca kodu kapsar (K3); veri kaynakların koşullarına bırakılır
    assert "Kod MIT lisanslıdır; veriler her kaynağın kendi koşullarına tabidir." in govde
    assert govde.count("MIT") == 1


def test_tani_kaydi_yok():
    # Sayfa kullanıcının klasörüne tanı kaydı yazmaz (o klasör yalnızca sepet ve raporlar içindir)
    assert not re.search(r"\btani(Kaydet)?\(|/tani'|tur: 'tani'", TUM_JS)


@pytest.mark.skipif(shutil.which("node") is None, reason="node kurulu değil")
@pytest.mark.parametrize("ad", sorted(JS))
def test_betik_sozdizimi(ad, tmp_path):
    p = tmp_path / ad
    p.write_text(JS[ad], encoding="utf-8")
    r = subprocess.run(["node", "--check", str(p)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr


@pytest.mark.skipif(shutil.which("node") is None, reason="node kurulu değil")
def test_sayfa_betigi_sozdizimi(tmp_path):
    # Betikler tek kapsamda birleşir: aynı adın iki kez tanımlanması ancak birleşik hâlde yakalanır
    html = birlestir.birlestir()
    betik = html[html.rindex("<script>") + len("<script>"): html.rindex("</script>")]
    p = tmp_path / "sayfa.js"
    p.write_text(betik, encoding="utf-8")
    r = subprocess.run(["node", "--check", str(p)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
