#!/bin/zsh
# Mac tetikleyicisini (launchd görevi local.webtufe.tetikle) kurar ya da günceller.
#
# scripts/launchd/local.webtufe.tetikle.plist.ornek şablonundaki __KOK__ yerine bu deponun yolunu
# yazar, ~/Library/LaunchAgents'a koyar ve görevi yeniden yükler (launchctl bootout/bootstrap).
# Görev her sabah 09:05'te (Mac uykudaysa uyandığında) ve oturum açılınca scripts/gunluk_tetikle.sh'yi
# çalıştırır. RunAtLoad yüzünden kurulum anında da bir kez çalışır: bugün toplanmadıysa ve saat
# 09:00-22:00 arasıysa GitHub'daki toplamayı başlatır, değilse yalnızca uyarıları denetler.
#
# Kullanım (deponun asıl kopyasında; worktree'den kurulmaz, görev o klasörü gösterirdi):
#   scripts/tetikle_kur.sh           kur ya da güncelle
#   scripts/tetikle_kur.sh goster    kurulacak plist'i yalnızca ekrana yaz
#   scripts/tetikle_kur.sh kaldir    görevi durdur ve plist'i sil

set -eu
KOK="$(cd "$(dirname "$0")/.." && pwd)"
ETIKET=local.webtufe.tetikle
ORNEK="$KOK/scripts/launchd/$ETIKET.plist.ornek"
HEDEF="$HOME/Library/LaunchAgents/$ETIKET.plist"
ALAN="gui/$(id -u)"

# Yol XML'e yazılır: &, < ve > kaçışlanır
kok_xml=${KOK//&/&amp;}; kok_xml=${kok_xml//</&lt;}; kok_xml=${kok_xml//>/&gt;}

olustur() {
  local sablon
  sablon=$(<"$ORNEK")
  print -r -- "${sablon//__KOK__/$kok_xml}"
}

kur() {
  local gecici hata i
  if [[ -f "$KOK/.git" ]]; then
    echo "Bu klasör bir git worktree'si ($KOK); tetikleyiciyi deponun asıl kopyasından kurun." >&2
    exit 1
  fi
  [[ -x "$KOK/.venv/bin/python" ]] || echo "Uyarı: $KOK/.venv yok; tetikleyici /usr/bin/python3 ile çalışır, bakım denetimi yapılamaz."
  mkdir -p "$KOK/logs" "${HEDEF:h}"
  gecici=$(mktemp)
  olustur > "$gecici"
  if ! plutil -lint -s "$gecici"; then
    rm -f "$gecici"
    echo "Oluşan plist geçersiz; kurulmadı." >&2
    exit 1
  fi
  chmod 644 "$gecici"
  mv "$gecici" "$HEDEF"
  launchctl bootout "$ALAN/$ETIKET" 2>/dev/null || true
  # Daha önce "launchctl disable" ile kapatıldıysa bootstrap reddeder
  launchctl enable "$ALAN/$ETIKET" 2>/dev/null || true
  # bootout hemen bitmeyebilir: bootstrap birkaç kez denenir
  for i in 1 2 3 4 5; do
    hata=$(launchctl bootstrap "$ALAN" "$HEDEF" 2>&1) && break
    if (( i == 5 )); then echo "launchctl bootstrap başarısız: $hata" >&2; exit 1; fi
    sleep 1
  done
  echo "Kuruldu: $HEDEF"
  echo "Her sabah 09:05'te ve oturum açılınca çalışır; şimdi de bir kez çalıştı. Kayıt: logs/tetikle.log"
  launchctl print "$ALAN/$ETIKET" | grep -E '^[[:space:]]*(state|runs|last exit code) =' || true
}

case "${1:-kur}" in
  kur) kur ;;
  goster) olustur ;;
  kaldir)
    launchctl bootout "$ALAN/$ETIKET" 2>/dev/null || true
    rm -f "$HEDEF"
    echo "Kaldırıldı: $ETIKET"
    ;;
  *)
    echo "Kullanım: scripts/tetikle_kur.sh [kur|goster|kaldir]" >&2
    exit 2
    ;;
esac
