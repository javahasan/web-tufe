"""Komut satırı: webtufe <komut>

  sepet     TÜİK sepetini ve ağırlıklarını indir (data/referans/sepet_<yıl>.csv); ardından
            önceki yılın sepetiyle karşılaştırmayı yazdırır
  sepet-karsilastir  İki yılın sepet farkı (ağ gerektirmez; yıl geçişi denetimi)
  topla     Bugünün fiyatlarını topla (data/ham/marketfiyati/tarih=.../)
  esle      Ham ürünleri TÜİK maddelerine eşle, eşleşme raporu yaz
  hesapla   Günlük ve aylık endeksleri hesapla (data/cikti/)
  rapor     Son durumu özetle
  mansetler Gerçek fiyatlardan günün manşetleri
  pano      Web TÜFE Platformu dosyaları (data/cikti/pano/)
  haftalik  Web TÜFE Platformu'nun haftalık görünümü için veri (JSON)
  akaryakit EPDK akaryakıt ve LPG fiyatlarını topla (data/ham/epdk/)
  mobilite  İstanbul trafik indeksi: topla (data/ham/ibb_trafik/) ya da hesapla (data/cikti/mobilite/)
  elektrik  EPİAŞ saatlik tüketim: topla (data/ham/epias/) ya da hesapla (data/cikti/elektrik/)
  bakim     Tarihe bağlı bakım işleri (ağ gerektirmez). Çıkış kodu: 0 sorun yok, 3 dikkat
            (stdout'un ilk satırı başlıktır), başka kod hata.
"""

from __future__ import annotations

import argparse
from datetime import date
from pathlib import Path
import logging
import sys

import pandas as pd

from .ayarlar import CIKTI, HAM, REFERANS, ayarlari_yukle

KAYNAK = "marketfiyati"
BAKIM_DIKKAT = 3   # `webtufe bakim` çıkış kodu: dikkat isteyen iş var (Mac tetikleyicisi bunu okur)
log = logging.getLogger(__name__)


def _ham_desen() -> str:
    return str(HAM / KAYNAK / "tarih=*" / "*.parquet")


def _sepetler() -> dict[int, pd.DataFrame]:
    from .tuik import sepet_oku, sepet_yillari
    sepetler = {yil: sepet_oku(yil) for yil in sepet_yillari()}
    if not sepetler:
        raise SystemExit(f"Sepet bulunamadı. Önce: webtufe sepet --yil {date.today().year}")
    return sepetler


def _kural_kodlari() -> set[str]:
    from .eslestirme import kurallari_yukle
    return {k.madde for k in kurallari_yukle(KAYNAK)}


def _esleme():
    from .eslestirme import esle, kurallari_yukle
    from .endeks import ham_urunler

    if not list(HAM.glob(f"{KAYNAK}/tarih=*/*.parquet")):
        raise SystemExit("Ham veri yok. Önce: webtufe topla")
    urunler = ham_urunler(_ham_desen())
    return esle(urunler, kurallari_yukle(KAYNAK))


def komut_sepet(a):
    from .tuik import sepeti_kaydet
    s = sepeti_kaydet(a.yil)
    print(f"{a.yil} sepeti: {len(s)} madde, {s['alt_sinif_kodu'].nunique()} alt sınıf -> {REFERANS / f'sepet_{a.yil}.csv'}")
    # Yıl geçişi denetimi. Sepet yazıldı; karşılaştırma hatası indirmeyi başarısız göstermesin
    # (iş akışı çıkış kodu sıfır değilse "yayımlanmamış" der).
    try:
        _karsilastirmayi_yaz(a.yil)
    except (Exception, SystemExit) as e:   # noqa: BLE001
        log.warning("Sepet karşılaştırması yapılamadı: %s", e)


def _karsilastirmayi_yaz(yil: int, onceki: int | None = None) -> None:
    from .tuik import karsilastirma_metni, sepet_karsilastir, sepet_oku, sepet_yillari
    yillar = sepet_yillari()
    if yil not in yillar:
        raise SystemExit(f"{REFERANS / f'sepet_{yil}.csv'} yok. Önce: webtufe sepet --yil {yil}")
    if onceki is None:
        onceki = max((y for y in yillar if y < yil), default=None)
        if onceki is None:
            print(f"\n{yil} sepetinden önceki bir yılın sepeti yok; karşılaştırma yapılmadı.")
            return
    elif onceki not in yillar:
        raise SystemExit(f"{REFERANS / f'sepet_{onceki}.csv'} yok.")
    k = sepet_karsilastir(sepet_oku(onceki), sepet_oku(yil), _kural_kodlari())
    print("\n" + karsilastirma_metni(k))


def komut_sepet_karsilastir(a):
    from .tuik import sepet_yillari
    yillar = sepet_yillari()
    if not yillar:
        raise SystemExit(f"Sepet bulunamadı. Önce: webtufe sepet --yil {date.today().year}")
    _karsilastirmayi_yaz(a.yil or yillar[-1], a.onceki)


def komut_topla(a):
    from .toplayicilar.marketfiyati import topla
    _, ayar = ayarlari_yukle()
    yazilan, basarisiz = topla(ayar, tarih=a.tarih, konum_adlari=a.konum, yeniden=a.yeniden,
                               sorgu_siniri=a.sorgu_siniri)
    print(f"{len(yazilan)} konum dosyası yazıldı.")
    if basarisiz:
        raise SystemExit(f"Toplanamayan konumlar: {', '.join(basarisiz)}")


def komut_esle(a):
    esleme = _esleme()
    sepet = pd.concat(_sepetler().values()).drop_duplicates("madde_kodu", keep="last")
    adlar = sepet.set_index("madde_kodu")["madde_adi"]
    CIKTI.mkdir(parents=True, exist_ok=True)
    esleme["madde_adi"] = esleme["madde_kodu"].map(adlar)
    esleme.sort_values(["madde_kodu", "baslik"]).to_csv(CIKTI / f"eslesme_{KAYNAK}.csv", index=False)
    eslesmeyen = esleme[esleme["madde_kodu"].isna()]
    eslesmeyen.groupby("ana_kategori").size().sort_values(ascending=False).to_csv(
        CIKTI / f"eslesmeyen_kategoriler_{KAYNAK}.csv", header=["urun_sayisi"])
    ozet = esleme.dropna(subset=["madde_kodu"]).groupby(["madde_kodu", "madde_adi"]).size().rename("urun_sayisi")
    print(f"{len(esleme)} tekil ürün, {esleme['madde_kodu'].notna().sum()} eşleşti, "
          f"{esleme['madde_kodu'].nunique()} madde kapsandı.")
    print(f"Eşleşme listesi: {CIKTI / f'eslesme_{KAYNAK}.csv'}")
    if a.ayrinti:
        print(ozet.to_string())


def komut_hesapla(a):
    from .endeks import hesapla, kaydet
    from .gostergeler import serileri_olustur

    endeks_ayar, _ = ayarlari_yukle()
    sepetler = _sepetler()
    esleme = _esleme()
    seriler = serileri_olustur(pd.concat(sepetler.values()))
    sonuc = hesapla(_ham_desen(), esleme, sepetler, seriler, endeks_ayar)
    kaydet(sonuc, CIKTI)
    g = sonuc["gunluk"]
    print(f"{g['tarih'].nunique()} gün, {g['seri_kodu'].nunique()} seri -> {CIKTI}")
    komut_rapor(a)


def komut_mansetler(a):
    from .mansetler import kaydet, mansetleri_uret
    df = mansetleri_uret(_esleme(), tarih=a.tarih)
    yol = kaydet(df)
    print(f"{len(df)} manşet -> {yol}")
    for _, r in df.iterrows():
        print(f"  {r['anahtar']:<18} {r['urun'] if pd.notna(r['urun']) else '':<60} {r['deger']}")


def komut_pano(a):
    from .eslestirme import kurallari_yukle
    from .pano import akaryakit_pano_yaz, elektrik_pano_yaz, madde_endeksleri_yaz, madde_fiyatlari, mobilite_pano_yaz, pano_yaz

    if not (CIKTI / "gunluk.parquet").exists():
        raise SystemExit("Önce: webtufe hesapla")
    sonuc = {
        "gunluk": pd.read_parquet(CIKTI / "gunluk.parquet"),
        "aylik": pd.read_csv(CIKTI / "aylik.csv", dtype={"seri_kodu": str}),
        "madde_ozet": pd.read_csv(CIKTI / "madde_gunluk_gozlem.csv", dtype={"madde_kodu": str}),
    }
    sepetler = _sepetler()
    sepet = sepetler[max(sepetler)]
    kurallar = {k.madde for k in kurallari_yukle(KAYNAK)}
    import os
    import shutil
    import tempfile

    pano = CIKTI / "pano"
    pano.mkdir(parents=True, exist_ok=True)
    # Dosyalar önce geçici klasöre yazılıp tek tek yerine taşınır: aynı anda çalışan bir görev
    # (ör. yükleme) yarım yazılmış bir dosya okumaz.
    gecici = Path(tempfile.mkdtemp(prefix=".pano-", dir=CIKTI))
    try:
        yazilan = pano_yaz(sonuc, sepet, gecici, kurallar)
        yazilan.append(madde_endeksleri_yaz(sonuc["gunluk"], gecici))
        adlar = pd.concat(sepetler.values()).drop_duplicates("madde_kodu", keep="last").set_index("madde_kodu")["madde_adi"]
        madde_fiyatlari(_ham_desen(), _esleme(), adlar).to_csv(gecici / "madde_fiyatlari.csv", index=False)
        yazilan.append(gecici / "madde_fiyatlari.csv")
        yazilan += mobilite_pano_yaz(gecici, HAM / "ibb_trafik" / "saatlik.csv", CIKTI / "mobilite")
        yazilan += akaryakit_pano_yaz(gecici, HAM / "epdk", CIKTI / "akaryakit" / "il_cikarim.parquet")
        yazilan += elektrik_pano_yaz(gecici, HAM / "epias" / "tuketim_saatlik.csv", CIKTI / "elektrik")
        for y in yazilan:
            os.replace(y, pano / y.name)
            print(f"  {y.name:<22}{(pano / y.name).stat().st_size / 1024:>8.0f} KB")
    finally:
        shutil.rmtree(gecici, ignore_errors=True)


def komut_haftalik(a):
    import json
    from .haftalik import haftalik_veri
    paket = haftalik_veri()
    with open(a.cikti, "w", encoding="utf-8") as f:
        json.dump(paket, f, ensure_ascii=False, indent=1)
    i = paket["istatistik"]
    print(f"{paket['hafta']}: {paket['baslangic']} – {paket['bitis']}, {len(paket['veriler'])} veri, "
          f"genel endeks {i['genel_endeks_son']} (haftalık {i['genel_haftalik_degisim_yuzde']}%) -> {a.cikti}")


def komut_akaryakit(a):
    from datetime import date

    from .toplayicilar.epdk import ayarlari_yukle as epdk_ayar, topla as epdk_topla
    ayar = epdk_ayar()
    if a.sekiz_firma_azami_gun is not None:
        ayar.sekiz_firma_azami_gun = a.sekiz_firma_azami_gun
    if a.bekleme_yok:
        ayar.yeniden_bekleme_dk = []
    sonuc = epdk_topla(ayar, gun=date.fromisoformat(a.tarih) if a.tarih else None,
                       iller=[int(x) for x in a.il] if a.il else None, yeniden=a.yeniden,
                       sekiz_firma=not a.sekiz_firma_yok, geri_doldur=not a.lpg_geri_yok)
    if sonuc.get("akaryakit_atlandi"):
        print(f"Akaryakıt (il): alınmadı (il servisi yalnızca o anki fiyatı verir; {sonuc['tarih']} bugün değil)")
    else:
        print(f"Akaryakıt (il): {sonuc.get('akaryakit') or 'yazılmadı (eksik il yok ya da alınamadı)'}")
    print(f"LPG (il): {sonuc.get('lpg') or 'yazılmadı (eksik il yok ya da alınamadı)'}")
    if "sekiz_firma_gun" in sonuc:
        print(f"8 firma bülteni: {sonuc['sekiz_firma_gun']} gün alındı")
    if g := sonuc.get("lpg_geri"):
        print(f"LPG geri doldurma: {g['gun']} gün, {g['il']} il"
              + (f"; sonraki çalışmaya kalan: {g['eksik_kalan']}" if g["eksik_kalan"] else ""))
    if not a.il:   # yalnızca tüm iller toplandığında: çıkarım eksik illeri bilmeli
        from .akaryakit import cikarim_yaz
        c = cikarim_yaz()
        print(f"Akaryakıt kesin çıkarımı: eksik il-gün {c['eksik_il_gun']}, tamamen doldurulan {c['tam_il_gun']}, "
              f"kısmen doldurulan {c['kismi_il_gun']}; {c['satir']} satır -> data/cikti/akaryakit/")
    if sonuc["basarisiz"]:
        raise SystemExit(f"Eksik kalanlar: {sonuc['basarisiz']}")


def komut_mobilite(a):
    if a.islem == "topla":
        from .toplayicilar.ibb_trafik import topla as trafik_topla
        sonuc = trafik_topla()
        print(f"Saatlik: {sonuc.get('saatlik')} yeni saat; 5 dk: {sonuc.get('5dk')} yeni kayıt; "
              f"arşiv: {sonuc.get('arsiv') or 'zaten var'}")
        if sonuc["hatalar"]:
            raise SystemExit(f"Toplanamayanlar: {sonuc['hatalar']}")
    else:
        from .mobilite import hesapla as mobilite_hesapla
        s = mobilite_hesapla()
        print(f"{s['gun']} gün, {s['pencere_satiri']} pencere satırı, {s['hafta']} hafta; son gün {s['son_gun']}")


def komut_elektrik(a):
    if a.islem == "topla":
        from .toplayicilar.epias import HesapBilgisiYok, topla as epias_topla
        try:
            s = epias_topla()
        except HesapBilgisiYok as e:
            raise SystemExit(str(e))
        print(f"Saatlik tüketim: {s['yeni_saat']} yeni saat, {s['istek']} istek; toplam {s['toplam']} ({s['ilk']} – {s['son']})")
    else:
        from .elektrik import hesapla as elektrik_hesapla
        s = elektrik_hesapla()
        print(f"{s['gun']} gün, {s['pencere_satiri']} pencere satırı, {s['hafta']} hafta; son gün {s['son_gun']}")


def komut_rapor(a):
    yol = CIKTI / "gunluk.parquet"
    if not yol.exists():
        raise SystemExit("Önce: webtufe hesapla")
    g = pd.read_parquet(yol)
    ay = pd.read_csv(CIKTI / "aylik.csv", dtype={"seri_kodu": str})
    son = g["tarih"].max()
    sepet = ""
    if "sepet_yili" in g.columns:   # eski çıktılarda yok
        sy, yil = int(g.loc[g["tarih"] == son, "sepet_yili"].iloc[0]), pd.Timestamp(son).year
        sepet = f" · TÜİK {sy} sepeti" + (f" (UYARI: {yil} sepeti yok)" if sy != yil else "")
    print(f"\n=== Web TÜFE · son veri günü {pd.Timestamp(son).date()} · {g['tarih'].nunique()} gün{sepet} ===")
    s = g[(g["tarih"] == son) & g["duzey"].isin(["genel", "ana_grup", "ozel"])].copy()
    s["sira"] = s["duzey"].map({"genel": 0, "ana_grup": 1, "ozel": 2})
    s = s.sort_values(["sira", "seri_kodu"])
    print(f"\n{'Seri':<52}{'Endeks':>9}{'Günlük %':>10}{'Kapsam %':>10}")
    for _, r in s.iterrows():
        endeks = "" if pd.isna(r["endeks"]) else f"{r['endeks']:.2f}"
        gd = "" if pd.isna(r["gunluk_degisim"]) else f"{r['gunluk_degisim']:+.2f}"
        print(f"{(r['seri_kodu'] + ' ' + r['seri_adi'])[:51]:<52}{endeks:>9}{gd:>10}{r['kapsam'] * 100:>10.1f}")

    son_ay = ay["ay"].max()
    t = ay[(ay["ay"] == son_ay) & (ay["seri_kodu"] == "TUFE")]
    if not t.empty:
        r = t.iloc[0]
        durum = "kesin" if r["kesin"] else "geçici"
        aylik = "henüz yok (önceki ay verisi gerekli)" if pd.isna(r["aylik_degisim"]) else f"%{r['aylik_degisim']:.2f}"
        if "aylik_kismi" in t.columns and str(r["aylik_kismi"]) == "True":
            onceki = str(pd.Period(son_ay, "M") - 1)
            n = ay.loc[(ay["ay"] == onceki) & (ay["seri_kodu"] == "TUFE"), "gun"]
            aylik += f" · kısmi baz: {onceki} ortalaması yalnızca {int(n.iloc[0])} günden" if len(n) else " · kısmi baz"
        print(f"\n{son_ay} aylık değişim ({durum}, {int(r['gun'])} gün): {aylik}")

    m = g[(g["duzey"] == "madde")].sort_values("tarih")
    ilk = m.groupby("seri_kodu").first()
    sonm = m.groupby("seri_kodu").last()
    d = ((sonm["endeks"] / ilk["endeks"] - 1) * 100).dropna()
    if len(d) and g["tarih"].nunique() > 1:
        ad = sonm["seri_adi"]
        print(f"\nBaşlangıçtan bu yana en çok artan maddeler:")
        for k, v in d.sort_values(ascending=False).head(10).items():
            print(f"  {ad[k][:45]:<46}{v:+7.2f}%")
        print(f"En çok düşen maddeler:")
        for k, v in d.sort_values().head(10).items():
            print(f"  {ad[k][:45]:<46}{v:+7.2f}%")


def bakim_kalemleri(bugun: date, takvim_yolu: Path | None = None, referans: Path | None = None,
                    kural_kodlari: set[str] | None = None) -> list[tuple[bool, str]]:
    """Tarihe bağlı bakım işleri: [(dikkat gerekiyor mu, kısa metin)]. Ağ ve EVDS gerektirmez."""
    from .mobilite import takvim_denetimi, takvim_yukle
    from .tuik import sepet_denetimi
    kural_kodlari = _kural_kodlari() if kural_kodlari is None else kural_kodlari
    return takvim_denetimi(takvim_yukle(takvim_yolu), bugun) + sepet_denetimi(bugun, referans, kural_kodlari)


def komut_bakim(a):
    kalemler = bakim_kalemleri(date.fromisoformat(a.bugun) if a.bugun else date.today())
    dikkat = [m for d, m in kalemler if d]
    # İlk satır başlık: tetikleyici bildirimde bunu gösterir
    print(f"Web TÜFE bakım: {len(dikkat)} iş dikkat istiyor" if dikkat else "Web TÜFE bakım: sorun yok")
    for d, m in kalemler:
        print(f"{'DİKKAT' if d else 'tamam'}: {m}")
    if dikkat:
        raise SystemExit(BAKIM_DIKKAT)


def main(argv=None):
    p = argparse.ArgumentParser(prog="webtufe", description="Web'den toplanan fiyatlarla günlük TÜFE")
    p.add_argument("-v", "--ayrintili-log", action="store_true")
    alt = p.add_subparsers(dest="komut", required=True)

    s = alt.add_parser("sepet", help="TÜİK sepetini indir")
    s.add_argument("--yil", type=int, default=date.today().year)
    s.set_defaults(f=komut_sepet)

    s = alt.add_parser("sepet-karsilastir", help="iki yılın TÜİK sepetini karşılaştır (ağ gerektirmez)")
    s.add_argument("--yil", type=int, help="yeni yıl (varsayılan: en son sepet)")
    s.add_argument("--onceki", type=int, help="karşılaştırılacak yıl (varsayılan: ondan önceki en son sepet)")
    s.set_defaults(f=komut_sepet_karsilastir)

    s = alt.add_parser("topla", help="fiyatları topla")
    s.add_argument("--tarih", help="YYYY-AA-GG (varsayılan bugün)")
    s.add_argument("--konum", nargs="*", help="yalnızca bu konumlar")
    s.add_argument("--yeniden", action="store_true", help="var olan konum dosyalarının üzerine yaz")
    s.add_argument("--sorgu-siniri", type=int, help="test için ilk N sorgu")
    s.set_defaults(f=komut_topla)

    s = alt.add_parser("esle", help="ürün-madde eşlemesi")
    s.add_argument("--ayrinti", action="store_true")
    s.set_defaults(f=komut_esle)

    s = alt.add_parser("hesapla", help="endeksleri hesapla")
    s.set_defaults(f=komut_hesapla)

    s = alt.add_parser("rapor", help="son durumu yazdır")
    s.set_defaults(f=komut_rapor)

    s = alt.add_parser("mansetler", help="gerçek fiyatlardan günün manşetleri")
    s.add_argument("--tarih", help="YYYY-AA-GG (varsayılan son toplama günü)")
    s.set_defaults(f=komut_mansetler)

    s = alt.add_parser("pano", help="Web TÜFE Platformu dosyaları")
    s.set_defaults(f=komut_pano)

    s = alt.add_parser("akaryakit", help="EPDK akaryakıt ve LPG fiyatları")
    s.add_argument("--tarih", help="YYYY-AA-GG (varsayılan bugün). Akaryakıt il servisi yalnızca o anki fiyatı "
                   "verdiği için bugünden başka bir günde akaryakıt il verisi alınmaz; LPG o günün tarihiyle sorulur")
    s.add_argument("--il", nargs="*", help="il trafik kodları (İstanbul: 341 Anadolu, 342 Avrupa)")
    s.add_argument("--yeniden", action="store_true", help="o günün il dosyalarının üzerine yaz (yoksa yalnızca eksik iller)")
    s.add_argument("--sekiz-firma-yok", action="store_true", help="8 firma bültenini doldurma")
    s.add_argument("--sekiz-firma-azami-gun", type=int, help="bir çalışmada doldurulacak en çok gün")
    s.add_argument("--lpg-geri-yok", action="store_true", help="LPG'nin geçmiş eksik gün/illerini doldurma")
    s.add_argument("--bekleme-yok", action="store_true", help="alınamayan illeri beklemeden bırak (erişim testi için)")
    s.set_defaults(f=komut_akaryakit)

    s = alt.add_parser("mobilite", help="İstanbul trafik indeksi ve hareketlilik göstergeleri")
    s.add_argument("islem", choices=["topla", "hesapla"])
    s.set_defaults(f=komut_mobilite)

    s = alt.add_parser("elektrik", help="EPİAŞ saatlik elektrik tüketimi ve göstergeleri")
    s.add_argument("islem", choices=["topla", "hesapla"])
    s.set_defaults(f=komut_elektrik)

    s = alt.add_parser("bakim", help="tarihe bağlı bakım işleri (çıkış kodu 0 sorun yok, 3 dikkat)")
    s.add_argument("--bugun", help="YYYY-AA-GG (deneme için; varsayılan bugün)")
    s.set_defaults(f=komut_bakim)

    s = alt.add_parser("haftalik", help="haftalık görünüm verisi")
    s.add_argument("--cikti", required=True, help="yazılacak JSON dosyası")
    s.set_defaults(f=komut_haftalik)

    a = p.parse_args(argv)
    logging.basicConfig(level=logging.DEBUG if a.ayrintili_log else logging.INFO,
                        format="%(asctime)s %(levelname)s %(message)s", stream=sys.stderr)
    a.f(a)


if __name__ == "__main__":
    main()
