"""Web TÜFE Platformu sayfasını parçalarından birleştirir: pano/platform/index.html.

Sayfa, claude.ai'da yayımlanan düz bir artifact'tir (Claude'a soru sorma için `sample`,
veriler için `db`, resmi seriler için EVDS bağlayıcısı `mcp`). Parçalar: stil.css (görsel
dil), govde.html (iskelet) ve js/ altındaki betikler (sırayla tek bir kapsamda birleştirilir).

Çıktı tam bir HTML belgesidir (<!DOCTYPE html> ile başlar): artifact sunucusu yalnızca tam belge
kabul eder. Dış kabuk (charset, viewport, güvenli alan boşlukları, [hidden] kuralı) eski
sunucunun sayfayı sararken eklediği kabukla aynıdır; böylece görünüm değişmez.

Kullanım: .venv/bin/python pano/platform/birlestir.py
(tests/test_platform.py, depodaki index.html'in parçalardan yeniden üretilenle aynı olduğunu denetler;
parçalardan biri değişince bu komutla index.html yeniden üretilip birlikte kaydedilmelidir.)
"""
from pathlib import Path

KOK = Path(__file__).resolve().parent

KABUK = (
    ":root{color-scheme:light;box-sizing:border-box;padding-top:env(safe-area-inset-top,0px);"
    "padding-bottom:env(safe-area-inset-bottom,0px)}html{scroll-padding-top:env(safe-area-inset-top,0px)}"
    "body{margin:0;padding:0;font:14px -apple-system,BlinkMacSystemFont,sans-serif;background:#fff;color:#000}"
    "img{max-width:100%}[hidden]:not([hidden=until-found i]){display:none!important}"
)


def betikler(kok: Path = KOK) -> list[Path]:
    """Sayfaya giren betikler, birleştirme sırasıyla (dosya adındaki 00-09 öneki)."""
    return sorted((kok / "js").glob("*.js"))


def birlestir(kok: Path = KOK) -> str:
    """Parçalardan sayfanın tam HTML'ini döndürür (dosyaya yazmaz)."""
    stil = (kok / "stil.css").read_text(encoding="utf-8")
    govde = (kok / "govde.html").read_text(encoding="utf-8")
    js = "".join(p.read_text(encoding="utf-8") for p in betikler(kok))
    return (
        '<!DOCTYPE html>\n<html lang="tr">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">\n'
        "<title>Web TÜFE Platformu</title>\n"
        '<meta name="claude:search" content="Market raf fiyatlarından her gün hesaplanan deneysel Web TÜFE endeksini '
        "resmi TÜFE, makro göstergeler, akaryakıt fiyatları, trafik ve elektrik tüketimiyle yan yana gösteren sekmeli bir "
        "izleme sayfası. Grafikler incelenir, kişisel sepet kurulur, haftalık görünüm raporları okunur ve sağ alttaki "
        'pencereden veriye dair soru sorulur. Ekonomi bülteni ya da enflasyon panosu gibidir.">\n'
        '<meta name="claude:viewport-fit-sides" content="cover">\n'
        "<style>" + KABUK + "</style>\n"
        '<link rel="preconnect" href="https://fonts.googleapis.com">\n'
        '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>\n'
        '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500'
        "&family=IBM+Plex+Sans:wght@400;500;600&family=IBM+Plex+Serif:ital,wght@0,400;0,600;1,400&display=swap\">\n"
        "<style>\n" + stil + "</style>\n"
        '<script src="https://cdnjs.cloudflare.com/ajax/libs/d3/7.9.0/d3.min.js"></script>\n'
        "</head>\n<body>\n"
        + govde
        + "\n<script>\n(() => {\n" + js + "})();\n</script>\n</body>\n</html>\n"
    )


if __name__ == "__main__":
    html = birlestir()
    (KOK / "index.html").write_text(html, encoding="utf-8")
    print(len(html.encode()), "bayt;", len(betikler()), "betik")
