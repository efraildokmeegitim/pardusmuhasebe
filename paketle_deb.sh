#!/usr/bin/env bash
set -euo pipefail

# ZirvePardus Finansman — Okul Laboratuvarı Dağıtımı İçin Pardus / Debian (.deb) Paket Üreticisi
PROJE_DIZINI="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SURUM="2026.1"
PAKET_ADI="zirvepardus_${SURUM}_all"
DERLEME_KOK="${PROJE_DIZINI}/build_deb/${PAKET_ADI}"
CIKTI_DIZINI="${PROJE_DIZINI}/dist"

rm -rf "${PROJE_DIZINI}/build_deb"
mkdir -p "${DERLEME_KOK}/DEBIAN"
mkdir -p "${DERLEME_KOK}/opt/zirvepardus"
mkdir -p "${DERLEME_KOK}/usr/bin"
mkdir -p "${DERLEME_KOK}/usr/share/applications"
mkdir -p "${DERLEME_KOK}/usr/share/icons/hicolor/scalable/apps"
mkdir -p "${CIKTI_DIZINI}"

cp "${PROJE_DIZINI}/main.py" "${DERLEME_KOK}/opt/zirvepardus/"
cp "${PROJE_DIZINI}/edonusum_main.py" "${DERLEME_KOK}/opt/zirvepardus/"
cp "${PROJE_DIZINI}/bdp_main.py" "${DERLEME_KOK}/opt/zirvepardus/"
cp -r "${PROJE_DIZINI}/zirvepardus" "${DERLEME_KOK}/opt/zirvepardus/"
if [ -d "${PROJE_DIZINI}/ebyn" ]; then
    echo "GİB BDP (ebyn) dosyaları pakete ekleniyor..."
    cp -r "${PROJE_DIZINI}/ebyn" "${DERLEME_KOK}/opt/zirvepardus/"
    chmod +x "${DERLEME_KOK}/opt/zirvepardus/ebyn/bdp.sh" 2>/dev/null || true
fi
find "${DERLEME_KOK}/opt/zirvepardus" -name "__pycache__" -type d -exec rm -rf {} +
find "${DERLEME_KOK}/opt/zirvepardus" -name "*.pyc" -delete

# Sistem ikonu
cp "${PROJE_DIZINI}/assets/zirvepardus.svg" "${DERLEME_KOK}/usr/share/icons/hicolor/scalable/apps/zirvepardus.svg"

# /usr/bin/zirvepardus çalıştırıcısı
cat > "${DERLEME_KOK}/usr/bin/zirvepardus" <<'EOF'
#!/usr/bin/env bash
export PYTHONPATH="/opt/zirvepardus:${PYTHONPATH:-}"
exec python3 -m zirvepardus "$@"
EOF
chmod 0755 "${DERLEME_KOK}/usr/bin/zirvepardus"
chmod 0755 "${DERLEME_KOK}/opt/zirvepardus/main.py"

# /usr/bin/edonusum-simulator çalıştırıcısı
cat > "${DERLEME_KOK}/usr/bin/edonusum-simulator" <<'EOF'
#!/usr/bin/env bash
export PYTHONPATH="/opt/zirvepardus:${PYTHONPATH:-}"
exec python3 -m zirvepardus.edonusum "$@"
EOF
chmod 0755 "${DERLEME_KOK}/usr/bin/edonusum-simulator"
chmod 0755 "${DERLEME_KOK}/opt/zirvepardus/edonusum_main.py"

# /usr/bin/gib-bdp çalıştırıcısı
cat > "${DERLEME_KOK}/usr/bin/gib-bdp" <<'EOF'
#!/usr/bin/env bash
export PYTHONPATH="/opt/zirvepardus:${PYTHONPATH:-}"
exec python3 /opt/zirvepardus/bdp_main.py "$@"
EOF
chmod 0755 "${DERLEME_KOK}/usr/bin/gib-bdp"
chmod 0755 "${DERLEME_KOK}/opt/zirvepardus/bdp_main.py"

# Sistem geneli Pardus menü girişi (tüm öğrenci hesaplarında görünür)
cat > "${DERLEME_KOK}/usr/share/applications/zirvepardus.desktop" <<'EOF'
[Desktop Entry]
Version=1.0
Type=Application
Name=Pardus Muhasebe
GenericName=Ön Muhasebe, İşletme Defteri ve Genel Muhasebe
Comment=Pardus için Zirve Finansman iş akışı uyumlu muhasebe ve eğitim uygulaması
Exec=/usr/bin/zirvepardus
Icon=zirvepardus
Terminal=false
Categories=Office;Finance;Education;
StartupNotify=true
EOF

# e-Dönüşüm Simülatörü menü girişi
cat > "${DERLEME_KOK}/usr/share/applications/edonusum-simulator.desktop" <<'EOF'
[Desktop Entry]
Version=1.0
Type=Application
Name=e-Dönüşüm Portalları Simülatörü
GenericName=GİB, SGK, Defter-Beyan, e-Defter ve e-Arşiv Simülasyonu
Comment=GİB e-Beyanname, Dijital Vergi Dairesi, SGK e-Sigorta, DBS, e-Defter ve e-Arşiv Fatura eğitim simülatörü
Exec=/usr/bin/edonusum-simulator
Icon=zirvepardus
Terminal=false
Categories=Office;Finance;Education;
StartupNotify=true
EOF

# GİB BDP Programı menü girişi
cat > "${DERLEME_KOK}/usr/share/applications/gib-bdp.desktop" <<'EOF'
[Desktop Entry]
Version=1.0
Type=Application
Name=GİB Beyanname Düzenleme Programı (BDP)
GenericName=e-Beyanname Düzenleme ve Paketleme Programı
Comment=Gelir İdaresi Başkanlığı BDP resmi beyanname düzenleme ve paketleme simülatörü
Exec=/usr/bin/gib-bdp
Icon=zirvepardus
Terminal=false
Categories=Office;Finance;Education;
StartupNotify=true
EOF

# Debian paket kontrol dosyası
cat > "${DERLEME_KOK}/DEBIAN/control" <<EOF
Package: zirvepardus
Version: ${SURUM}
Section: education
Priority: optional
Architecture: all
Depends: ebyn, python3 (>= 3.9), python3-pyqt5
Recommends: default-jre | openjdk-8-jre | openjdk-11-jre | openjdk-17-jre | openjdk-21-jre
Maintainer: ZirvePardus Egitim Projesi <egitim@localhost>
Description: Pardus icin Zirve Finansman ve e-Donusum Kamu Portallari Simulatoru
 Meslek liseleri muhasebe-finansman laboratuvarlari ve SMMM staj egitimi icin
 gelistirilmis yerli muhasebe ve e-donusum egitim paketi.
 Icerir:
 1. Zirve Finansman masaustu muhasebe programi (Cari, Stok, Fatura, Kasa, Banka,
    Cek/Senet, Isletme Defteri, Genel Muhasebe TDHP, Bordro, Beyannameler).
 2. e-Donusum ve Kamu Portallari Simulatoru (GIB e-Beyanname, Dijital Vergi Dairesi,
    e-Tebligat, SGK Isveren Sistemi Ise Giris/Cikis, Defter-Beyan Sistemi,
    GIB e-Defter ve Berat Yonetimi, GIB 5000/30000 e-Arsiv Fatura).
EOF

chmod -R u+rwX,go+rX,go-w "${DERLEME_KOK}"
chmod 0755 "${DERLEME_KOK}/DEBIAN" "${DERLEME_KOK}/usr/bin/zirvepardus" "${DERLEME_KOK}/opt/zirvepardus/main.py"

dpkg-deb --root-owner-group --build "${DERLEME_KOK}" "${CIKTI_DIZINI}/${PAKET_ADI}.deb"
rm -rf "${PROJE_DIZINI}/build_deb"

echo "================================================================"
echo " Pardus .deb kurulum paketi hazır:"
echo "   ${CIKTI_DIZINI}/${PAKET_ADI}.deb"
echo ""
echo " Laboratuvar bilgisayarlarına kurmak için:"
echo "   sudo apt install ./dist/${PAKET_ADI}.deb"
echo "================================================================"
