#!/bin/zsh
# Mac açıkken GitHub'daki günlük toplamayı sabah hemen başlatır.
#
# GitHub zamanlanmış tetikleyicileri saatlerce geciktirebiliyor; elle başlatma (workflow_dispatch)
# ise saniyeler içinde başlıyor. launchd bu betiği her sabah 09:05'te çalıştırır (Mac uykudaysa
# uyandığında). Betik önce iş akışının kendi karar adımını (scripts/gunluk_karar.py) bu bilgisayarda
# çalıştırır: bugün zaten toplandıysa ya da GitHub'da bir çalışma sürüyorsa hiçbir şey yapmaz.
# Mac kapalı olduğu günlerde iş akışının saatlik tetikleyicisi toplamayı yine başlatır.
#
# Elle: scripts/gunluk_tetikle.sh      Kayıt: logs/tetikle.log

set -u
KOK="$(cd "$(dirname "$0")/.." && pwd)"
LOG="$KOK/logs/tetikle.log"
GH="$(command -v gh 2>/dev/null || echo "$HOME/.local/bin/gh")"
PY="$KOK/.venv/bin/python"; [[ -x "$PY" ]] || PY=/usr/bin/python3
DEPO=$(git -C "$KOK" remote get-url origin | sed -E 's#^(https://github\.com/|git@github\.com:)##; s#\.git$##')
mkdir -p "$KOK/logs"

tetikle() {
  local jeton cikti saat
  # Gece yarısına yakın başlatılan çalışmanın GitHub'daki kararı (elle başlatma, saat sınırı yok)
  # ertesi güne düşebilir ve ertesi günü gece toplar; geç saatte GitHub'ın saatlik tetikleyicisine bırakılır
  saat=$(TZ=Europe/Istanbul date +%H)
  if (( 10#$saat >= 22 )); then echo "Saat $saat:00'ı geçti; başlatılmadı (GitHub'ın saatlik tetikleyicisi devralır)."; return 0; fi
  jeton=$("$GH" auth token 2>/dev/null) || { echo "gh oturumu bulunamadı (gh auth login)"; return 2; }
  cikti=$(mktemp)
  # Çalışma kimliği en büyük sayı: GitHub'da süren her çalışma "daha önce başlamış" sayılır.
  # Olay "schedule" gibi değerlendirilir: Mac 09:00'dan önce uyanırsa (launchd kaçan görevi uyanınca
  # çalıştırır) toplama başlatılmaz.
  if ! GITHUB_TOKEN="$jeton" GITHUB_REPOSITORY="$DEPO" GITHUB_EVENT_NAME=schedule \
       GITHUB_RUN_ID=999999999999999 GITHUB_OUTPUT="$cikti" "$PY" "$KOK/scripts/gunluk_karar.py"; then
    rm -f "$cikti"; return 1
  fi
  if grep -qx "calis=true" "$cikti"; then
    rm -f "$cikti"
    "$GH" workflow run gunluk.yml -R "$DEPO" -f mod=tam && echo "GitHub'da günlük toplama başlatıldı."
    return $?
  fi
  rm -f "$cikti"
  return 0
}

{
  echo "=== $(date '+%F %T')"
  # Uyanıştan hemen sonra ağ hazır olmayabilir: üç kez dene
  for deneme in 1 2 3; do
    tetikle && break
    durum=$?
    [[ $durum -eq 2 || $deneme -eq 3 ]] && { echo "Başlatılamadı."; break; }
    echo "Deneme $deneme başarısız; 2 dakika sonra yeniden denenecek."
    sleep 120
  done
} >> "$LOG" 2>&1
