"""Zirve Finansman Eğitim, Sınav Modu ve Veri Güvenliği Yönetim Merkezi."""

from __future__ import annotations

from datetime import date, datetime
from pathlib import Path
from typing import Any

from PyQt5 import QtCore, QtGui, QtWidgets

from zirvepardus.config import DEFTER_TURLERI
from zirvepardus.db.repository import Repository, fmt_money
from zirvepardus.ui.widgets import (
    FunctionKeyBar,
    HtmlReportDialog,
    build_report_html,
)


class SinavEgitimMerkeziDialog(QtWidgets.QDialog):
    """MEB Meslek Liseleri, Üniversiteler ve Stajyerler için Sınav, Notlandırma ve Veri Güvenliği Merkezi."""

    firma_degisti = QtCore.pyqtSignal(int)

    def __init__(
        self,
        repo: Repository,
        aktif_firma_id: int,
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = aktif_firma_id
        self.setWindowTitle("🎓 Eğitim, Sınav ve Veri Güvenliği Yönetim Merkezi")
        self.resize(920, 640)

        vbox = QtWidgets.QVBoxLayout(self)
        vbox.setContentsMargins(8, 8, 8, 8)
        vbox.setSpacing(6)

        # Sekmeli Yapı
        self.tabs = QtWidgets.QTabWidget()
        self.tabs.currentChanged.connect(self._on_tab_changed)

        self._build_sinav_ac_tab()
        self._build_degerlendirme_tab()
        self._build_guvenlik_tab()

        vbox.addWidget(self.tabs, 1)

        # Alt Kısayol Barı
        vbox.addWidget(
            FunctionKeyBar(
                self,
                [
                    ("F2", "Sınav Firmasını Başlat", self.create_sinav_firmasi),
                    ("F5", "Değerlendirmeyi Yenile", self.refresh_degerlendirme),
                    ("F8", "Not Tutanağı Yazdır", self.print_sinav_tutanagi),
                    ("Esc", "Kapat", self.accept),
                ],
            )
        )

        self.refresh_degerlendirme()

    # ------------------------------------------------------------------
    # SEKME 1: ÖĞRENCİ SINAV FİRMASI AÇ
    # ------------------------------------------------------------------
    def _build_sinav_ac_tab(self) -> None:
        page = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(page)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(10)

        info = QtWidgets.QLabel(
            "<b>MEB Muhasebe ve Finansman Alanı / Üniversite Sınav Standardı:</b><br/>"
            "Öğrencinin adı ve okul numarasıyla boş bir sınav firması açılır. "
            "Öğrenci sınav süresince genel muhasebe fişlerini, faturalarını ve işletme kayıtlarını bu firma altında tamamlar."
        )
        info.setStyleSheet("background:#EFF6FF; border:1px solid #BFDBFE; border-radius:6px; padding:10px; color:#1E40AF;")
        layout.addWidget(info)

        grp = QtWidgets.QGroupBox("Öğrenci ve Sınav Bilgileri")
        fl = QtWidgets.QFormLayout(grp)
        fl.setSpacing(10)

        mevcut_sayi = len(self.repo.list_firmalar()) + 1
        self.txt_ogrenci_ad = QtWidgets.QLineEdit()
        self.txt_ogrenci_ad.setPlaceholderText("Örn: AHMET YILMAZ")

        self.txt_okul_no = QtWidgets.QLineEdit()
        self.txt_okul_no.setPlaceholderText("Örn: 1024 - 11/A")

        self.txt_sinav_konu = QtWidgets.QLineEdit("1. Dönem Muhasebe ve Finansman Uygulama Sınavı")

        self.txt_sinav_kod = QtWidgets.QLineEdit(f"SINAV_{mevcut_sayi:02d}")
        self.txt_sinav_kod.setMaximumWidth(120)

        self.cmb_defter_turu = QtWidgets.QComboBox()
        for kod, ad in DEFTER_TURLERI:
            self.cmb_defter_turu.addItem(ad, kod)

        self.chk_bos_tdhp = QtWidgets.QCheckBox(
            "Boş Tekdüzen Hesap Planı ile başlat (Öğrenci sarı renkli alt hesapları F3 ile kendisi açar - Sınav Formatı)"
        )
        self.chk_bos_tdhp.setChecked(True)

        fl.addRow("Öğrenci Adı Soyadı (*):", self.txt_ogrenci_ad)
        fl.addRow("Okul No / Şube (*):", self.txt_okul_no)
        fl.addRow("Sınav Konusu:", self.txt_sinav_konu)
        fl.addRow("Firma Kısa Kodu:", self.txt_sinav_kod)
        fl.addRow("Defter Türü (*):", self.cmb_defter_turu)
        fl.addRow("Hesap Planı Formatı:", self.chk_bos_tdhp)

        layout.addWidget(grp)

        btn_box = QtWidgets.QHBoxLayout()
        btn_box.addStretch(1)
        btn_baslat = QtWidgets.QPushButton("🚀 Sınav Firmasını Başlat ve Aktif Et [F2]")
        btn_baslat.setObjectName("PrimaryBtn")
        btn_baslat.setMinimumHeight(36)
        btn_baslat.clicked.connect(self.create_sinav_firmasi)
        btn_box.addWidget(btn_baslat)
        layout.addLayout(btn_box)

        layout.addStretch(1)
        self.tabs.addTab(page, "1. 🎓 Öğrenci Sınav Firması Aç")

    def create_sinav_firmasi(self) -> None:
        ad = self.txt_ogrenci_ad.text().strip().upper()
        no = self.txt_okul_no.text().strip()
        kod = self.txt_sinav_kod.text().strip().upper()
        defter = self.cmb_defter_turu.currentData() or "BILANCO"

        if not ad:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Eksik Bilgi", "Lütfen Öğrenci Adı Soyadı alanını doldurunuz.")
            return

        unvan = f"SINAV: {ad} ({no})" if no else f"SINAV: {ad}"

        try:
            olusan_id = self.repo.create_firma(
                kisa_kod=kod,
                unvan=unvan,
                donem_yili=date.today().year,
                defter_turu=defter,
                vergi_dairesi="SINAV KOMİSYONU",
                vergi_no="1111111111",
                adres=f"Sınav Konusu: {self.txt_sinav_konu.text().strip()}",
                hazir_alt_hesaplar=not self.chk_bos_tdhp.isChecked(),
            )
            self.firma_id = olusan_id
            self.firma_degisti.emit(olusan_id)
            self.refresh_degerlendirme()
            self.tabs.setCurrentIndex(1)
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.information(
                    self,
                    "Sınav Firması Başlatıldı [F2]",
                    f"'{unvan}' başarıyla oluşturuldu ve aktif çalışma firması yapıldı.\n\n"
                    "Öğrenci uygulama işlemlerine başlayabilir.",
                )
        except Exception as exc:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Hata", str(exc))

    # ------------------------------------------------------------------
    # SEKME 2: SINAV DEĞERLENDİRME & PUANLAMA RAPORU
    # ------------------------------------------------------------------
    def _build_degerlendirme_tab(self) -> None:
        page = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(page)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)

        # Üst Özet Bilgi Kartı
        top_card = QtWidgets.QFrame()
        top_card.setStyleSheet("background:#F8FAFC; border:1px solid #CBD5E1; border-radius:6px; padding:10px;")
        thl = QtWidgets.QHBoxLayout(top_card)

        self.lbl_aktif_firma_bilgi = QtWidgets.QLabel("Firma Bilgisi")
        self.lbl_aktif_firma_bilgi.setStyleSheet("font-size:12px; font-weight:bold; color:#1E293B;")
        thl.addWidget(self.lbl_aktif_firma_bilgi, 1)

        self.lbl_puan_kart = QtWidgets.QLabel("TOPLAM PUAN: 0 / 100")
        self.lbl_puan_kart.setStyleSheet(
            "background:#ECFDF5; border:2px solid #059669; border-radius:6px; padding:6px 14px; font-size:16px; font-weight:bold; color:#047857;"
        )
        thl.addWidget(self.lbl_puan_kart)

        btn_yenile = QtWidgets.QPushButton("[F5] Değerlendir")
        btn_yenile.clicked.connect(self.refresh_degerlendirme)
        thl.addWidget(btn_yenile)

        btn_tut_pdf = QtWidgets.QPushButton("[F8] Not Tutanağı (PDF)")
        btn_tut_pdf.setObjectName("PrimaryBtn")
        btn_tut_pdf.clicked.connect(self.print_sinav_tutanagi)
        thl.addWidget(btn_tut_pdf)

        layout.addWidget(top_card)

        # Kriter Puanlama Tablosu
        self.tbl_puanlama = QtWidgets.QTableWidget(5, 4)
        self.tbl_puanlama.setHorizontalHeaderLabels(["Değerlendirme Kriteri", "Maksimum Puan", "Alınan Puan", "İnceleme Verisi"])
        self.tbl_puanlama.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_puanlama.verticalHeader().setVisible(False)
        self.tbl_puanlama.horizontalHeader().setSectionResizeMode(0, QtWidgets.QHeaderView.Stretch)
        self.tbl_puanlama.horizontalHeader().setSectionResizeMode(3, QtWidgets.QHeaderView.ResizeToContents)
        layout.addWidget(self.tbl_puanlama, 1)

        # Öğretmen Değerlendirme Notu
        ogretmen_grp = QtWidgets.QGroupBox("Ders Öğretmeni / Sınav Komisyonu Değerlendirme Notu")
        og_l = QtWidgets.QVBoxLayout(ogretmen_grp)
        self.txt_ogretmen_notu = QtWidgets.QLineEdit("Öğrenci sınav kapsamındaki muhasebe ve dönem sonu kayıtlarını başarıyla tamamlamıştır.")
        og_l.addWidget(self.txt_ogretmen_notu)
        layout.addWidget(ogretmen_grp)

        self.tabs.addTab(page, "2. 📊 Sınav Değerlendirme & Puanlama Tutanağı")

    def refresh_degerlendirme(self) -> None:
        deg = self.repo.get_sinav_degerlendirme(self.firma_id)
        firma = deg["firma"]

        self.lbl_aktif_firma_bilgi.setText(
            f"<b>İncelenen Sınav Firması:</b> [{firma['kisa_kod']}] {firma['unvan']}<br/>"
            f"<span style='color:#64748B;'>Defter Türü: {firma['defter_turu']} | Dönem: {firma['donem_yili']}</span>"
        )

        puan = deg["toplam_puan"]
        self.lbl_puan_kart.setText(f"TOPLAM PUAN: {puan:.0f} / 100")
        if puan >= 70:
            self.lbl_puan_kart.setStyleSheet(
                "background:#ECFDF5; border:2px solid #059669; border-radius:6px; padding:6px 14px; font-size:16px; font-weight:bold; color:#047857;"
            )
        elif puan >= 50:
            self.lbl_puan_kart.setStyleSheet(
                "background:#FFFBEB; border:2px solid #F59E0B; border-radius:6px; padding:6px 14px; font-size:16px; font-weight:bold; color:#B45309;"
            )
        else:
            self.lbl_puan_kart.setStyleSheet(
                "background:#FEF2F2; border:2px solid #DC2626; border-radius:6px; padding:6px 14px; font-size:16px; font-weight:bold; color:#991B1B;"
            )

        kriterler = deg["kriterler"]
        self.tbl_puanlama.setRowCount(len(kriterler))
        for i, k in enumerate(kriterler):
            self.tbl_puanlama.setItem(i, 0, QtWidgets.QTableWidgetItem(k["kriter"]))
            it_max = QtWidgets.QTableWidgetItem(str(k["max_puan"]))
            it_max.setTextAlignment(QtCore.Qt.AlignCenter)
            self.tbl_puanlama.setItem(i, 1, it_max)

            it_al = QtWidgets.QTableWidgetItem(f"{k['alinan_puan']:.1f}")
            it_al.setTextAlignment(QtCore.Qt.AlignCenter)
            it_al.setFont(QtGui.QFont("DejaVu Sans", 9, QtGui.QFont.Bold))
            if k["alinan_puan"] == k["max_puan"]:
                it_al.setForeground(QtGui.QColor("#059669"))
            elif k["alinan_puan"] == 0:
                it_al.setForeground(QtGui.QColor("#DC2626"))
            self.tbl_puanlama.setItem(i, 2, it_al)

            self.tbl_puanlama.setItem(i, 3, QtWidgets.QTableWidgetItem(k["durum"]))

    def _generate_sinav_tutanagi_html(self) -> str:
        deg = self.repo.get_sinav_degerlendirme(self.firma_id)
        firma = deg["firma"]
        puan = deg["toplam_puan"]

        trs = "".join(
            f"<tr><td>{k['kriter']}</td><td style='text-align:center;'>{k['max_puan']}</td><td style='text-align:center; font-weight:bold;'>{k['alinan_puan']:.1f}</td><td>{k['durum']}</td></tr>"
            for k in deg["kriterler"]
        )

        govde = f"""
        <table style="width:100%; border:none; margin-bottom:12px;">
          <tr>
            <td style="border:none;">
              <b>Sınav Uygulama Firması:</b> [{firma['kisa_kod']}] {firma['unvan']}<br/>
              <b>Defter ve Sistem Türü:</b> {firma['defter_turu']} (Tekdüzen Muhasebe Sistemi)<br/>
              <b>İnceleme Tarihi:</b> {datetime.now().strftime('%Y-%m-%d %H:%M')}
            </td>
            <td style="border:none; text-align:right;">
              <div style="display:inline-block; border:2px solid #059669; background:#ECFDF5; padding:8px 16px; border-radius:6px; text-align:center;">
                <span style="font-size:11px; color:#065F46; font-weight:bold;">SINAV DEĞERLENDİRME NOTU</span><br/>
                <span style="font-size:26px; font-weight:bold; color:#047857;">{puan:.0f} / 100</span>
              </div>
            </td>
          </tr>
        </table>

        <h3>MEB / ÜNİVERSİTE MUHASEBE UYGULAMA PUANLAMA TABLOSU</h3>
        <table>
          <thead>
            <tr>
              <th>Değerlendirme Kriteri</th>
              <th style="width:90px; text-align:center;">Maks. Puan</th>
              <th style="width:90px; text-align:center;">Alınan Puan</th>
              <th>Öğrenci Kayıt Verisi / Durum</th>
            </tr>
          </thead>
          <tbody>
            {trs}
            <tr class="total-row">
              <td>GENEL TOPLAM VE BAŞARI NOTU</td>
              <td style="text-align:center;">100</td>
              <td style="text-align:center; font-size:13px;">{puan:.0f}</td>
              <td>{'BAŞARILI (GEÇTİ)' if puan >= 50 else 'BAŞARISIZ (KALDI)'}</td>
            </tr>
          </tbody>
        </table>

        <br/>
        <div style="background:#F8FAFC; border:1px solid #CBD5E1; border-radius:4px; padding:10px;">
          <b>DERS ÖĞRETMENİ / SINAV KOMİSYONU GÖRÜŞÜ:</b><br/>
          {self.txt_ogretmen_notu.text().strip()}
        </div>

        <br/><br/>
        <table style="width:100%; border:none; margin-top:20px;">
          <tr>
            <td style="border:none; text-align:center; width:50%;">
              <b>SINAVA GİREN ÖĞRENCİ</b><br/><br/><br/>
              .............................................<br/>
              İmza
            </td>
            <td style="border:none; text-align:center; width:50%;">
              <b>DERS ÖĞRETMENİ / SINAV KOMİSYONU</b><br/><br/><br/>
              .............................................<br/>
              Kaşe / İmza
            </td>
          </tr>
        </table>
        """
        return build_report_html(
            firma,
            "RESMİ SINAV VE EĞİTİM DEĞERLENDİRME TUTANAĞI",
            f"Firma: {firma['kisa_kod']} — {firma['unvan']}",
            govde,
        )

    def print_sinav_tutanagi(self) -> None:
        html = self._generate_sinav_tutanagi_html()
        HtmlReportDialog("Sınav Değerlendirme Tutanağı", html, "sinav_degerlendirme_tutanagi.pdf", parent=self).exec_()

    # ------------------------------------------------------------------
    # SEKME 3: VERİ GÜVENLİĞİ, YEDEKLEME VE SIFIRLAMA
    # ------------------------------------------------------------------
    def _build_guvenlik_tab(self) -> None:
        page = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(page)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(12)

        # 1. Yedekleme Paneli
        grp_b = QtWidgets.QGroupBox("1. Tam Veritabanı Yedeği Al (Backup)")
        bl = QtWidgets.QVBoxLayout(grp_b)
        bl.addWidget(QtWidgets.QLabel(
            "Tüm firmaları, TDHP hesap planlarını, fatura ve yevmiye kayıtlarını tek bir bağımsız SQLite dosyasında yedekler."
        ))
        btn_yedek = QtWidgets.QPushButton("💾 Veritabanı Yedeği Al (Backup)")
        btn_yedek.setObjectName("PrimaryBtn")
        btn_yedek.clicked.connect(self.backup_database)
        bl.addWidget(btn_yedek)
        layout.addWidget(grp_b)

        # 2. Geri Yükleme Paneli
        grp_r = QtWidgets.QGroupBox("2. Yedekten Geri Yükle (Restore)")
        rl = QtWidgets.QVBoxLayout(grp_r)
        rl.addWidget(QtWidgets.QLabel(
            "Daha önce alınmış bir `.sqlite3` veya `.zpbackup` yedek dosyasından tüm sistemi geri yükler."
        ))
        btn_restore = QtWidgets.QPushButton("🔄 Yedekten Geri Yükle (Restore)")
        btn_restore.clicked.connect(self.restore_database)
        rl.addWidget(btn_restore)
        layout.addWidget(grp_r)

        # 3. Temiz Sayfa / Sıfırlama Paneli
        grp_c = QtWidgets.QGroupBox("3. Aktif Firma Hareketlerini Sıfırla (Temiz Sayfa Aç)")
        cl = QtWidgets.QVBoxLayout(grp_c)
        cl.addWidget(QtWidgets.QLabel(
            "<b>Dikkat:</b> Bu işlem aktif firmanın kart ve hesap planı tanımlarını korur, fakat tüm fatura, fiş, kasa, "
            "banka ve bordro hareketlerini temizleyerek yeni bir sınav veya uygulama için tertemiz bir sayfa açar."
        ))
        btn_clear = QtWidgets.QPushButton("🧹 Aktif Firma Hareketlerini Sıfırla")
        btn_clear.setStyleSheet("background:#EF4444; color:#FFFFFF; font-weight:bold; padding:6px;")
        btn_clear.clicked.connect(self.clear_active_firma)
        cl.addWidget(btn_clear)
        layout.addWidget(grp_c)

        layout.addStretch(1)
        self.tabs.addTab(page, "3. 💾 Veri Güvenliği, Yedekleme ve Sıfırlama")

    def backup_database(self) -> None:
        firma = self.repo.get_firma(self.firma_id) or {"kisa_kod": "ZIRVE"}
        varsayilan = str(Path.home() / f"zirvepardus_yedek_{firma['kisa_kod']}_{date.today().strftime('%Y%m%d')}.sqlite3")
        hedef, _ = QtWidgets.QFileDialog.getSaveFileName(
            self,
            "Veritabanı Yedeği Kaydet",
            varsayilan,
            "SQLite Yedek Dosyası (*.sqlite3 *.db *.zpbackup)",
        )
        if not hedef:
            return
        try:
            self.repo.backup_to(hedef)
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.information(
                    self, "Yedekleme Tamamlandı", f"Tüm veritabanı başarıyla yedeklendi:\n{hedef}"
                )
        except Exception as exc:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Yedekleme Hatası", str(exc))

    def restore_database(self) -> None:
        kaynak, _ = QtWidgets.QFileDialog.getOpenFileName(
            self,
            "Yedekten Geri Yükle",
            str(Path.home()),
            "SQLite Yedek Dosyası (*.sqlite3 *.db *.zpbackup)",
        )
        if not kaynak:
            return
        ans = QtWidgets.QMessageBox.Yes
        if QtWidgets.QApplication.platformName() != "offscreen":
            ans = QtWidgets.QMessageBox.question(
                self,
                "Geri Yükleme Onayı",
                "Mevcut veritabanı seçilen yedek ile tamamen değiştirilecektir. Devam edilsin mi?",
            )
        if ans == QtWidgets.QMessageBox.Yes:
            try:
                self.repo.restore_from(kaynak)
                firmalar = self.repo.list_firmalar()
                if firmalar:
                    self.firma_id = int(firmalar[0]["id"])
                    self.firma_degisti.emit(self.firma_id)
                self.refresh_degerlendirme()
                if QtWidgets.QApplication.platformName() != "offscreen":
                    QtWidgets.QMessageBox.information(self, "Başarılı", "Yedek veritabanı başarıyla geri yüklendi.")
            except Exception as exc:
                if QtWidgets.QApplication.platformName() != "offscreen":
                    QtWidgets.QMessageBox.warning(self, "Geri Yükleme Hatası", str(exc))

    def clear_active_firma(self) -> None:
        firma = self.repo.get_firma(self.firma_id) or {}
        ans = QtWidgets.QMessageBox.Yes
        if QtWidgets.QApplication.platformName() != "offscreen":
            ans = QtWidgets.QMessageBox.question(
                self,
                "Hareket Sıfırlama Onayı",
                f"[{firma.get('kisa_kod')}] {firma.get('unvan')} firmasının TÜM hareket kayıtları (fişler, faturalar, hareketler) kalıcı olarak silinecektir.\n"
                "Firma kartı ve hesap planı korunacaktır.\n\nEmin misiniz?",
            )
        if ans == QtWidgets.QMessageBox.Yes:
            try:
                self.repo.clear_firma_hareketleri(self.firma_id)
                self.refresh_degerlendirme()
                if QtWidgets.QApplication.platformName() != "offscreen":
                    QtWidgets.QMessageBox.information(self, "Temizlendi", "Firma hareketleri başarıyla sıfırlandı.")
            except Exception as exc:
                if QtWidgets.QApplication.platformName() != "offscreen":
                    QtWidgets.QMessageBox.warning(self, "Hata", str(exc))

    def _on_tab_changed(self, idx: int) -> None:
        if idx == 1:
            self.refresh_degerlendirme()
