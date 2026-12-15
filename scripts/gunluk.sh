#!/bin/zsh
# ESKİ YEREL BETİK, KULLANILMIYOR. Günlük toplama 18.11.2026'dan beri GitHub Actions'ta yapılır
# (.github/workflows/gunluk.yml); bu betiği her gün çalıştıran eski launchd işi
# (local.webtufe.gunluk) kapalıdır ve yeniden açılmamalıdır.
#
# Yalnızca market toplaması + endeks hesabı + manşetler yapar; o yılın TÜİK sepeti
# (data/referans/sepet_<yıl>.csv) yoksa önce 'webtufe sepet' çalıştırır ve data/referans'a yazar.
# GitHub'daki işten farkları:
# - commit/push etmez; toplanan veri GitHub'a kendiliğinden gitmez;
# - EPDK akaryakıt/LPG fiyatlarını toplamaz;
# - kaynağın günlük güncellemesini beklemez: güncellemeden önce çalışırsa toplayıcı ilk şehri
#   kaydetmez ve kalan şehirleri hiç sormaz (toplama sürerken gelen güncellemede eski satırlı
#   sorgular yeniden sorulur);
# - depoda izlenen data/cikti dosyalarını yeniden yazar: canlı kopyada (scripts/git_guncelle.sh'in
#   güncellediği klasör) çalıştırılırsa kalan yerel değişiklikler sonraki 'git pull --ff-only'yi
#   durdurur, pano güncellenmez.
# GitHub uzun süre çalışmazsa bunun yerine docs/ISLETIM.md'deki elle toplama adımlarını izleyin.

set -u
KOK="$(cd "$(dirname "$0")/.." && pwd)"
CLI="$KOK/.venv/bin/webtufe"
TARIH=$(TZ=Europe/Istanbul date +%Y-%m-%d)
YIL=$(TZ=Europe/Istanbul date +%Y)
LOG="$KOK/logs/gunluk_$TARIH.log"
KILIT="$KOK/logs/.gunluk.kilit"

mkdir -p "$KOK/logs"
cd "$KOK" || exit 1

bildir() {
  /usr/bin/osascript -e "display notification \"$1\" with title \"Web TÜFE\"" >/dev/null 2>&1 || true
}

# Aynı anda iki çalışma olmasın
if ! mkdir "$KILIT" 2>/dev/null; then
  echo "$(date '+%F %T') Başka bir çalışma sürüyor, çıkılıyor." >> "$LOG"
  exit 0
fi
trap 'rmdir "$KILIT" 2>/dev/null' EXIT

{
  echo "=== $(date '+%F %T') başladı ==="

  # Yeni yılın sepeti henüz yoksa TÜİK'ten almayı dene (TÜİK Ocak/Şubat'ta yayımlar)
  if [[ ! -f "$KOK/data/referans/sepet_$YIL.csv" ]]; then
    "$CLI" sepet --yil "$YIL" || echo "$YIL sepeti henüz yayımlanmamış; önceki yılın sepeti kullanılacak."
  fi

  # Toplama sürerken Mac uykuya geçmesin
  if ! /usr/bin/caffeinate -i "$CLI" topla; then
    echo "!!! Toplama hata verdi."
    bildir "Fiyat toplama hata verdi. Ayrıntı: logs/gunluk_$TARIH.log"
  fi

  if ! "$CLI" hesapla; then
    echo "!!! Endeks hesabı hata verdi."
    bildir "Endeks hesabı hata verdi. Ayrıntı: logs/gunluk_$TARIH.log"
    exit 1
  fi

  # Gerçek fiyatlardan günün manşetleri (data/cikti/mansetler_gercek.csv)
  "$CLI" mansetler || echo "!!! Manşetler üretilemedi."

  echo "=== $(date '+%F %T') bitti ==="
} >> "$LOG" 2>&1
