#!/usr/bin/env bash
set -euo pipefail

# ZirvePardus Finansman — Kullanıcı Bazlı Hızlı Pardus Masaüstü Kurulum Betiği (sudo gerektirmez)
PROJE_DIZINI="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BIN_DIZINI="${HOME}/.local/bin"
APP_DIZINI="${HOME}/.local/share/applications"
IKON_DIZINI="${HOME}/.local/share/icons/hicolor/scalable/apps"

mkdir -p "${BIN_DIZINI}" "${APP_DIZINI}" "${IKON_DIZINI}"

chmod +x "${PROJE_DIZINI}/main.py"

cat > "${BIN_DIZINI}/zirvepardus" <<EOF
#!/usr/bin/env bash
export PYTHONPATH="${PROJE_DIZINI}:\${PYTHONPATH:-}"
exec python3 -m zirvepardus "\$@"
EOF
chmod +x "${BIN_DIZINI}/zirvepardus"

cp "${PROJE_DIZINI}/assets/zirvepardus.svg" "${IKON_DIZINI}/zirvepardus.svg"

DESKTOP_ICERIK="[Desktop Entry]
Version=1.0
Type=Application
Name=ZirvePardus Finansman
GenericName=Ön Muhasebe, İşletme Defteri ve Genel Muhasebe
Comment=Pardus için Zirve Finansman iş akışı uyumlu muhasebe ve eğitim paketi
Exec=${BIN_DIZINI}/zirvepardus
Icon=${IKON_DIZINI}/zirvepardus.svg
Terminal=false
Categories=Office;Finance;Education;
StartupNotify=true
"

echo "${DESKTOP_ICERIK}" > "${APP_DIZINI}/zirvepardus.desktop"
chmod +x "${APP_DIZINI}/zirvepardus.desktop"

# Masaüstü klasörü varsa kısayol bırak (Pardus Türkçe veya İngilizce dizin)
for MASAUSTU in "${HOME}/Masaüstü" "${HOME}/Desktop"; do
    if [ -d "${MASAUSTU}" ]; then
        echo "${DESKTOP_ICERIK}" > "${MASAUSTU}/zirvepardus.desktop"
        chmod +x "${MASAUSTU}/zirvepardus.desktop"
    fi
done

echo "================================================================"
echo " ZirvePardus Finansman masaüstü kısayolu başarıyla kuruldu!"
echo " Çalıştırmak için: ${BIN_DIZINI}/zirvepardus"
echo " veya Pardus Uygulama Menüsü -> Ofis / Eğitim -> ZirvePardus Finansman"
echo "================================================================"
