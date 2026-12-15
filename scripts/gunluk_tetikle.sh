#!/bin/zsh
# Mac açıkken GitHub'daki günlük toplamayı sabah hemen başlatır; kaçan gün ve bakım uyarılarını
# macOS bildirimiyle gösterir.
#
# GitHub zamanlanmış tetikleyicileri saatlerce geciktirebiliyor; elle başlatma (workflow_dispatch)
# ise saniyeler içinde başlıyor. launchd bu betiği her sabah 09:05'te (Mac uykudaysa uyandığında) ve
# oturum açılınca (RunAtLoad) çalıştırır: Mac 09:05'te kapalıysa ya da gece yeniden başlatıldıktan
# sonra oturum geç açıldıysa da tetiklenir. Kurulum: scripts/tetikle_kur.sh. Günde birkaç kez
# çalışması zararsızdır:
# - 09:00'dan önce, bugün zaten toplandıysa ya da GitHub'da süren/kuyrukta bir çalışma varsa hiçbir
#   şey başlatmaz: iş akışının kendi karar adımını (scripts/gunluk_karar.py) bu bilgisayarda
#   "schedule" olayı olarak çalıştırır, karar 09:00 sınırını ve bugünün klasörünü kendisi denetler.
# - 22:00'den sonra başlatmaz: gece yarısına yakın başlatılan çalışma ertesi günü gece toplayabilir;
#   o saatlerde GitHub'ın saatlik tetikleyicisi devralır.
# Mac kapalı olduğu günlerde iş akışının saatlik tetikleyicisi toplamayı yine başlatır.
#
# Uyarılar ("Web TÜFE" başlıklı bildirim; aynı uyarı logs/tetikle_bildirim.durum sayesinde
# tekrarlanmaz):
# - gh oturumu yok ya da jeton geçersiz (HTTP 401): günde bir kez. Toplama buradan başlatılamaz,
#   trafik/elektrik gönderimi de aynı jetonu kullanır.
# - Dünün market fiyatları GitHub'da yok ya da eksik şehir var: o gün için bir kez. 06:00'dan önce
#   denetlenmez (gece yarısını geçen gecikmeli çalışma 06:00'ya kadar sürebilir).
# - `webtufe bakim` 3 ile çıkarsa (dikkat), çıktısının ilk satırı: haftada bir kez. Komut yoksa ya da
#   başka bir kodla çıkarsa sessizce geçilir.
# Ağ yoksa başlatma üç kez denenir, dünün denetimi atlanır; bu durumlar için bildirim gösterilmez.
# Bildirimler osascript ile gösterilir; macOS ilk seferde Betik Düzenleyicisi (Script Editor) için
# bildirim izni isteyebilir.
#
# Elle: scripts/gunluk_tetikle.sh      Kayıt: logs/tetikle.log

set -u
KOK="$(cd "$(dirname "$0")/.." && pwd)"
LOG="$KOK/logs/tetikle.log"
DURUM="$KOK/logs/tetikle_bildirim.durum"
# launchd'nin PATH'inde (/usr/bin:/bin:/usr/sbin:/sbin) gh yok: bilinen kurulum yerlerine de bakılır
GH=$(command -v gh 2>/dev/null) || GH=""
for aday in "$HOME/.local/bin/gh" /opt/homebrew/bin/gh /usr/local/bin/gh; do
  [[ -z $GH && -x $aday ]] && GH=$aday
done
GH=${GH:-gh}
PY="$KOK/.venv/bin/python"; [[ -x "$PY" ]] || PY=/usr/bin/python3
DEPO=$(git -C "$KOK" remote get-url origin 2>/dev/null | sed -E 's#^(https://github\.com/|git@github\.com:)##; s#\.git$##')
# İstanbul saatiyle; bildirimlerin "günde bir / haftada bir" dönemleri de bunlar
read -r SAAT BUGUN HAFTA <<< "$(TZ=Europe/Istanbul date '+%H %F %G-W%V')"
DUN=$(TZ=Europe/Istanbul date -v-1d +%F)
jeton=""
mkdir -p "$KOK/logs"

# Aynı anahtarlı uyarı aynı dönemde (gün ya da hafta) bir kez gösterilir. Gösterilemezse işaretlenmez,
# sonraki çalışma yeniden dener.
bildir() {  # anahtar dönem mesaj
  local anahtar=$1 donem=$2 mesaj=$3
  if grep -qxF "$anahtar=$donem" "$DURUM" 2>/dev/null; then
    echo "Bildirim bu dönem gösterildi, yinelenmedi: $mesaj"
    return 0
  fi
  # Mesaj argüman olarak geçer: içindeki tırnaklar AppleScript'i bozmasın
  if ! osascript -e 'on run argv' -e 'display notification (item 1 of argv) with title "Web TÜFE"' \
       -e 'end run' "$mesaj" >/dev/null 2>&1; then
    echo "Bildirim gösterilemedi: $mesaj"
    return 0
  fi
  echo "Bildirim: $mesaj"
  { grep -v "^$anahtar=" "$DURUM" 2>/dev/null; echo "$anahtar=$donem"; } > "$DURUM.tmp" && mv "$DURUM.tmp" "$DURUM"
}

# Dönüş: 0 tamam (başlatıldı ya da gerek yok), 1 geçici hata (yeniden denenir), 3 jeton geçersiz
tetikle() {
  local cikti yanit kod
  if (( 10#$SAAT >= 22 )); then
    echo "Saat $SAAT:00'ı geçti; başlatılmadı (GitHub'ın saatlik tetikleyicisi devralır)."
    return 0
  fi
  cikti=$(mktemp)
  # Çalışma kimliği en büyük sayı: GitHub'da süren her çalışma "daha önce başlamış" sayılır.
  # Olay "schedule": 09:00'dan önce (uyanış ya da oturum açılışı) toplama başlatılmaz.
  yanit=$(GITHUB_TOKEN="$jeton" GITHUB_REPOSITORY="$DEPO" GITHUB_EVENT_NAME=schedule \
          GITHUB_RUN_ID=999999999999999 GITHUB_OUTPUT="$cikti" "$PY" "$KOK/scripts/gunluk_karar.py" 2>&1)
  kod=$?
  [[ -n $yanit ]] && print -r -- "$yanit"
  if (( kod != 0 )); then
    rm -f "$cikti"
    [[ $yanit == *"HTTP Error 401"* ]] && return 3
    return 1
  fi
  if ! grep -qx "calis=true" "$cikti"; then
    rm -f "$cikti"
    return 0
  fi
  rm -f "$cikti"
  yanit=$("$GH" workflow run gunluk.yml -R "$DEPO" -f mod=tam 2>&1)
  kod=$?
  [[ -n $yanit ]] && print -r -- "$yanit"
  if (( kod == 0 )); then
    echo "GitHub'da günlük toplama başlatıldı."
    return 0
  fi
  [[ $yanit == *"HTTP 401"* ]] && return 3
  return 1
}

# Dünün klasöründeki şehirler: "tamam", "toplanmadı" ya da "eksik: <şehirler>". Ağ ya da API hatasında
# 0 dışı kodla çıkar. Karar betiğinin API ve şehir listesi okuyucusu kullanılır.
dun_sorgu() {
  GITHUB_TOKEN="$jeton" "$PY" - "$KOK" "$DEPO" "$DUN" <<'PYEOF'
import importlib.util
import os
import sys

kok, depo, gun = sys.argv[1:4]
spec = importlib.util.spec_from_file_location("gunluk_karar", f"{kok}/scripts/gunluk_karar.py")
gk = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gk)
with open(f"{kok}/config/ayarlar.yaml", encoding="utf-8") as f:
    beklenen = gk.beklenen_konumlar(f.read())
if not beklenen:
    sys.exit("config/ayarlar.yaml'da şehir listesi okunamadı")
dosyalar = gk._api(f"/repos/{depo}/contents/data/ham/marketfiyati/tarih={gun}?ref=main",
                   os.environ["GITHUB_TOKEN"]) or []
adlar = {d.get("name") for d in dosyalar}
eksik = [k for k in beklenen if f"konum={k}.parquet" not in adlar]
if not eksik:
    print("tamam")
elif len(eksik) == len(beklenen):
    print("toplanmadı")
else:
    print("eksik: " + ", ".join(eksik))
PYEOF
}

dun_denetle() {
  local sonuc
  if (( 10#$SAAT < 6 )); then
    echo "Dünün denetimi 06:00'dan sonra (gecikmeli çalışma sürüyor olabilir)."
    return 0
  fi
  if ! sonuc=$(dun_sorgu) || [[ -z $sonuc ]]; then
    echo "Dünün ($DUN) market verisi denetlenemedi; geçildi."
    return 0
  fi
  if [[ $sonuc == tamam ]]; then
    echo "Dünün ($DUN) market fiyatları tam."
    return 0
  fi
  echo "Uyarı: dün ($DUN) market fiyatları $sonuc."
  bildir dun "$DUN" "Dün ($DUN) market fiyatları $sonuc. Kaçan gün sonradan toplanamaz; ayrıntı GitHub Actions'ta."
}

# webtufe bakim: 0 sorun yok, 3 dikkat (ilk satır başlık). Başka kod ya da komut yoksa sessizce geçilir.
bakim_denetle() {
  local cikti kod
  cikti=$(cd "$KOK" && "$PY" -m webtufe.cli bakim 2>/dev/null)
  kod=$?
  case $kod in
    0) echo "Bakım: sorun yok." ;;
    3) echo "Bakım: dikkat."
       print -r -- "$cikti"
       bildir bakim "$HAFTA" "${${cikti%%$'\n'*}:-Bakım denetimi dikkat istiyor (webtufe bakim)}" ;;
    *) echo "Bakım denetimi yapılamadı (çıkış $kod); geçildi." ;;
  esac
}

{
  echo "=== $(date '+%F %T')"
  if ! jeton=$("$GH" auth token 2>/dev/null) || [[ -z $jeton ]]; then
    jeton=""
    echo "gh oturumu bulunamadı (gh auth login); toplama başlatılamadı."
    bildir gh "$BUGUN" "GitHub oturumu bulunamadı; toplama buradan başlatılamıyor. Terminalde: gh auth login"
  else
    # Uyanıştan ya da oturum açılışından hemen sonra ağ hazır olmayabilir: üç kez dene
    for deneme in 1 2 3; do
      tetikle
      durum=$?
      (( durum == 0 )) && break
      if (( durum == 3 )); then
        echo "GitHub jetonu geçersiz (HTTP 401); başlatılamadı."
        bildir gh "$BUGUN" "GitHub oturumu geçersiz (HTTP 401); toplama buradan başlatılamıyor. Terminalde: gh auth login"
        jeton=""
        break
      fi
      if (( deneme == 3 )); then echo "Başlatılamadı."; break; fi
      echo "Deneme $deneme başarısız; 2 dakika sonra yeniden denenecek."
      sleep 120
    done
  fi
  [[ -n $jeton ]] && dun_denetle
  bakim_denetle
} >> "$LOG" 2>&1
