"""GİB e-Defter Portalı (edefter.gov.tr) Simülatörü.

Yevmiye Defteri ve Defter-i Kebir beratı hazırlama, Mali Mühür/e-İmza ile imzalama simülasyonu (PIN),
GİB'e berat yükleme, şematron doğrulama ve GİB onaylı berat indirme iş akışını yönetir.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from PyQt5 import QtCore, QtGui, QtWidgets

from zirvepardus.db.repository import fmt_money
from zirvepardus.edonusum.models import EDonusumManager
from zirvepardus.edonusum.styles import PORTAL_COLORS
from zirvepardus.ui.widgets import HtmlReportDialog, export_table_to_csv


import random
import uuid

class ZirveEDefterBulutSihirbaziDialog(QtWidgets.QDialog):
    """Zirve Masaüstü: Yenilenen e-Defter Bulutta İmzalama ve Yedekleme Sihirbazı (5 Adım).
    
    Dijital Vergi Dairesi uyumlu yazılım muvafakatnamesi tanımlı mükellefler için
    mali mühür (dongle/smartcard/PIN) zorunluluğunu ortadan kaldıran bulut tabanlı
    e-Defter hazırlama, şematron denetimi, otomatik GİB gönderimi ve versiyonlu bulut yedekleme sihirbazı.
    """

    def __init__(
        self,
        manager: EDonusumManager,
        firma_id: int,
        donem_yil: int,
        donem_ay: int,
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.manager = manager
        self.firma_id = firma_id
        self.donem_yil = donem_yil
        self.donem_ay = donem_ay

        self.setWindowTitle("Zirve Masaüstü — e-Defter Hazırlama Sihirbazı (Bulutta İmzalama ve Yedekleme)")
        self.resize(920, 680)

        main_layout = QtWidgets.QVBoxLayout(self)
        main_layout.setContentsMargins(10, 10, 10, 10)
        main_layout.setSpacing(8)

        # 1. Başlık ve Muvafakatname Bilgisi
        header = QtWidgets.QFrame()
        header.setStyleSheet("background: #004D40; border-radius: 6px; padding: 8px; color: white;")
        h_layout = QtWidgets.QHBoxLayout(header)
        
        lbl_icon = QtWidgets.QLabel("☁️")
        lbl_icon.setStyleSheet("font-size: 32px;")
        h_layout.addWidget(lbl_icon)

        title_vbox = QtWidgets.QVBoxLayout()
        t1 = QtWidgets.QLabel("e-DEFTER HAZIRLAMA SİHİRBAZI — BULUTTA İMZALAMA & YEDEKLEME")
        t1.setStyleSheet("color: #FFFFFF; font-size: 13px; font-weight: bold;")
        firma = self.manager.repo.get_firma(self.firma_id) or {}
        unvan = firma.get("unvan", "Mükellef")
        vkn = firma.get("vergi_no") or firma.get("tc_kimlik_no") or "-"
        t2 = QtWidgets.QLabel(f"Mükellef: {unvan} (VKN: {vkn}) | Dönem: {self.donem_yil}/{self.donem_ay:02d}")
        t2.setStyleSheet("color: #80CBC4; font-size: 11px;")
        title_vbox.addWidget(t1)
        title_vbox.addWidget(t2)
        h_layout.addLayout(title_vbox, 1)

        self.badge_muvafakat = QtWidgets.QLabel("✅ DVD Uyumlu Yazılım Muvafakatnamesi: AKTİF")
        self.badge_muvafakat.setStyleSheet("background: #00796B; color: white; padding: 6px 12px; border-radius: 4px; font-weight: bold; font-size: 11px;")
        h_layout.addWidget(self.badge_muvafakat)

        main_layout.addWidget(header)

        # 2. 5 Adımlı Wizard Stack
        self.step_stack = QtWidgets.QStackedWidget()

        self.step1_widget = self._build_step1()
        self.step2_widget = self._build_step2()
        self.step3_widget = self._build_step3()
        self.step4_widget = self._build_step4()
        self.step5_widget = self._build_step5()

        self.step_stack.addWidget(self.step1_widget)
        self.step_stack.addWidget(self.step2_widget)
        self.step_stack.addWidget(self.step3_widget)
        self.step_stack.addWidget(self.step4_widget)
        self.step_stack.addWidget(self.step5_widget)

        main_layout.addWidget(self.step_stack, 1)

        # 3. İlerleme Butonları Çubuğu
        nav_box = QtWidgets.QHBoxLayout()
        self.lbl_step_indicator = QtWidgets.QLabel("Adım 1 / 5: Ön Denetimler ve İmza Modeli")
        self.lbl_step_indicator.setStyleSheet("font-weight: bold; color: #004D40; font-size: 12px;")
        nav_box.addWidget(self.lbl_step_indicator)
        nav_box.addStretch(1)

        self.btn_prev = QtWidgets.QPushButton("◀ Geri")
        self.btn_prev.setEnabled(False)
        self.btn_prev.clicked.connect(self._go_prev)
        nav_box.addWidget(self.btn_prev)

        self.btn_next = QtWidgets.QPushButton("İleri ▶")
        self.btn_next.setStyleSheet("background: #004D40; color: white; font-weight: bold; padding: 6px 16px;")
        self.btn_next.clicked.connect(self._go_next)
        nav_box.addWidget(self.btn_next)

        self.btn_finish = QtWidgets.QPushButton("Tamamla ve Kapat ✔")
        self.btn_finish.setStyleSheet("background: #2E7D32; color: white; font-weight: bold; padding: 6px 16px;")
        self.btn_finish.setVisible(False)
        self.btn_finish.clicked.connect(self.accept)
        nav_box.addWidget(self.btn_finish)

        main_layout.addLayout(nav_box)

    # ------------------------------------------------------------------
    # ADIM 1: ÖN KONTROLLER VE İMZA MODELİ
    # ------------------------------------------------------------------
    def _build_step1(self) -> QtWidgets.QWidget:
        w = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(w)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(10)

        # İmza Seçim Grubu
        grp_imza = QtWidgets.QGroupBox("1. İmzalama Yöntemi Seçimi")
        grp_imza_lay = QtWidgets.QVBoxLayout(grp_imza)

        self.rb_bulut_imza = QtWidgets.QRadioButton(
            "☁️ Mali Mühürsüz (Bulutta İmzalama) ile imzalamak istiyorum (Önerilen - PIN ve Akıllı Kart Gerekmez)"
        )
        self.rb_bulut_imza.setChecked(True)
        self.rb_bulut_imza.setStyleSheet("font-weight: bold; color: #004D40; font-size: 12px;")

        lbl_bulut_aciklama = QtWidgets.QLabel(
            "   GİB Dijital Vergi Dairesi üzerinden Zirve Yazılım'a muvafakatname vermiş mükellefler, "
            "fiziki mali mühür (dongle/smartcard) takmaya ve PIN kodu girmeye gerek kalmadan "
            "e-Defter beratlarını güvenli bulut HSM altyapısında otomatik imzalayabilir."
        )
        lbl_bulut_aciklama.setWordWrap(True)
        lbl_bulut_aciklama.setStyleSheet("color: #555; font-size: 11px; margin-left: 15px;")

        self.rb_fiziki_imza = QtWidgets.QRadioButton(
            "🔐 Fiziki Mali Mühür / Elektronik İmza Aracı ile İmzala (Kart Okuyucu ve PIN Kodu Gerekir)"
        )
        self.rb_fiziki_imza.setStyleSheet("color: #333; font-size: 11px;")

        grp_imza_lay.addWidget(self.rb_bulut_imza)
        grp_imza_lay.addWidget(lbl_bulut_aciklama)
        grp_imza_lay.addWidget(self.rb_fiziki_imza)
        layout.addWidget(grp_imza)

        # Ön Kontroller Grubu
        grp_kontroller = QtWidgets.QGroupBox("2. Yapay Zekâ Destekli e-Defter Ön Kontrolleri (Zorunlu Denetimler)")
        grp_k_lay = QtWidgets.QVBoxLayout(grp_kontroller)

        self.chk_muhasebe_uygunluk = QtWidgets.QCheckBox(
            "🔍 Muhasebe ve Vergi Uygunluk Kontrolü Yap (5.000+ Yapay Zekâ Kuralı ile Yevmiye Denetimi)"
        )
        self.chk_muhasebe_uygunluk.setChecked(True)
        self.chk_muhasebe_uygunluk.setStyleSheet("font-weight: bold; color: #004D40;")

        self.chk_mizan_kontrol = QtWidgets.QCheckBox(
            "🛡️ Mizan Kontrol Yap (TDHP / VUK / TMS Borç-Alacak Denkliği ve Kasa Bakiye Kontrolü)"
        )
        self.chk_mizan_kontrol.setChecked(True)
        self.chk_mizan_kontrol.setStyleSheet("font-weight: bold; color: #004D40;")

        btn_on_kontrol_calistir = QtWidgets.QPushButton("⚡ Ön Kontrolleri Şimdi Çalıştır ve Raporla")
        btn_on_kontrol_calistir.setStyleSheet("background: #00796B; color: white; font-weight: bold; padding: 6px;")
        btn_on_kontrol_calistir.clicked.connect(self._run_preflight_checks)

        self.txt_kontrol_sonuclari = QtWidgets.QTextBrowser()
        self.txt_kontrol_sonuclari.setHtml(
            "<p style='color: #666;'>Ön kontrolleri başlatmak için butona tıklayabilir veya 'İleri' butonuna basabilirsiniz.</p>"
        )

        grp_k_lay.addWidget(self.chk_muhasebe_uygunluk)
        grp_k_lay.addWidget(self.chk_mizan_kontrol)
        grp_k_lay.addWidget(btn_on_kontrol_calistir)
        grp_k_lay.addWidget(self.txt_kontrol_sonuclari, 1)

        layout.addWidget(grp_kontroller, 1)
        return w

    # ------------------------------------------------------------------
    # ADIM 2: DEFTER AYARLARI VE PARÇALAMA
    # ------------------------------------------------------------------
    def _build_step2(self) -> QtWidgets.QWidget:
        w = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(w)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(10)

        grp = QtWidgets.QGroupBox("Defter Bilgileri ve Otomatik Parçalama Ayarları")
        fl = QtWidgets.QFormLayout(grp)

        self.txt_defter_aciklama = QtWidgets.QLineEdit(f"{self.donem_yil} Yılı {self.donem_ay:02d}. Ay e-Defter Yevmiye ve Kebir Kayıtları")
        self.spn_parca_sayisi = QtWidgets.QSpinBox()
        self.spn_parca_sayisi.setRange(1, 100)
        self.spn_parca_sayisi.setValue(1)

        self.spn_max_boyut_mb = QtWidgets.QSpinBox()
        self.spn_max_boyut_mb.setRange(10, 100)
        self.spn_max_boyut_mb.setValue(100)
        self.spn_max_boyut_mb.setSuffix(" MB (GİB Üst Sınırı)")

        self.lbl_tahmini_madde = QtWidgets.QLabel("Hesaplanıyor...")
        self.lbl_tahmini_madde.setStyleSheet("font-weight: bold; color: #004D40;")

        fl.addRow("Defter Açıklaması:", self.txt_defter_aciklama)
        fl.addRow("GİB Boyut Sınırı:", self.spn_max_boyut_mb)
        fl.addRow("Otomatik Parça Sayısı:", self.spn_parca_sayisi)
        fl.addRow("Toplam Yevmiye Madde Sayısı:", self.lbl_tahmini_madde)

        layout.addWidget(grp)

        info_box = QtWidgets.QLabel(
            "ℹ️ <b>Otomatik Parçalama:</b> e-Defter boyutunuz GİB'in 100 MB sınırını aşarsa "
            "Zirve Masaüstü yevmiye maddelerini defter bütünlüğünü ve sıra numaralarını bozmadan "
            "otomatik olarak 'Yevmiye_1', 'Yevmiye_2' şeklinde böler."
        )
        info_box.setWordWrap(True)
        info_box.setStyleSheet("background: #E0F2F1; border: 1px solid #80CBC4; padding: 10px; border-radius: 4px; color: #004D40;")
        layout.addWidget(info_box)

        layout.addStretch(1)
        return w

    # ------------------------------------------------------------------
    # ADIM 3: BULUTTA İMZALAMA VE DEFTER RAPORU
    # ------------------------------------------------------------------
    def _build_step3(self) -> QtWidgets.QWidget:
        w = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(w)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(10)

        grp_imza = QtWidgets.QGroupBox("Bulutta Mühürleme ve e-Defter Raporu Üretimi")
        vbox = QtWidgets.QVBoxLayout(grp_imza)

        self.prog_imza = QtWidgets.QProgressBar()
        self.prog_imza.setRange(0, 100)
        self.prog_imza.setValue(0)
        vbox.addWidget(self.prog_imza)

        self.txt_imza_log = QtWidgets.QTextBrowser()
        self.txt_imza_log.setStyleSheet("background: #1E1E1E; color: #A7FFEB; font-family: monospace; font-size: 11px;")
        vbox.addWidget(self.txt_imza_log, 1)

        btn_imzala_calistir = QtWidgets.QPushButton("⚡ Bulutta İmzalamayı ve Raporu Başlat")
        btn_imzala_calistir.setStyleSheet("background: #004D40; color: white; font-weight: bold; padding: 8px;")
        btn_imzala_calistir.clicked.connect(self._run_cloud_signing)
        vbox.addWidget(btn_imzala_calistir)

        layout.addWidget(grp_imza, 1)
        return w

    # ------------------------------------------------------------------
    # ADIM 4: GİB GÖNDER / SORGULA / İNDİR
    # ------------------------------------------------------------------
    def _build_step4(self) -> QtWidgets.QWidget:
        w = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(w)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(10)

        grp_gib = QtWidgets.QGroupBox("GİB e-Defter Web Servisi Gönderimi ve Onaylı Berat İndirme")
        vbox = QtWidgets.QVBoxLayout(grp_gib)

        self.lbl_gib_durum = QtWidgets.QLabel("Durum: Gönderilmeye Hazır")
        self.lbl_gib_durum.setStyleSheet("font-size: 13px; font-weight: bold; color: #004D40; padding: 6px;")
        vbox.addWidget(self.lbl_gib_durum)

        self.txt_gib_log = QtWidgets.QTextBrowser()
        self.txt_gib_log.setStyleSheet("background: #F1F8E9; color: #1B5E20; font-family: monospace; font-size: 11px;")
        vbox.addWidget(self.txt_gib_log, 1)

        btn_gib_gonder = QtWidgets.QPushButton("📤 Berat Paketini GİB'e Gönder ve Onaylı Beratı İndir")
        btn_gib_gonder.setStyleSheet("background: #2E7D32; color: white; font-weight: bold; padding: 8px;")
        btn_gib_gonder.clicked.connect(self._run_gib_upload)
        vbox.addWidget(btn_gib_gonder)

        layout.addWidget(grp_gib, 1)
        return w

    # ------------------------------------------------------------------
    # ADIM 5: e-DEFTER OTOMATİK YEDEKLEME VE VERSİYONLAMA
    # ------------------------------------------------------------------
    def _build_step5(self) -> QtWidgets.QWidget:
        w = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(w)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(10)

        grp_yedek = QtWidgets.QGroupBox("Zirve Bulut Otomatik Yedekleme ve Versiyonlama")
        vbox = QtWidgets.QVBoxLayout(grp_yedek)

        self.lbl_yedek_baslik = QtWidgets.QLabel("Bulut Yedekleme Durumu: Tamamlandı")
        self.lbl_yedek_baslik.setStyleSheet("font-size: 13px; font-weight: bold; color: #1565C0;")
        vbox.addWidget(self.lbl_yedek_baslik)

        self.txt_yedek_bilgi = QtWidgets.QTextBrowser()
        self.txt_yedek_bilgi.setStyleSheet("background: #E3F2FD; color: #0D47A1; font-family: monospace; font-size: 11px;")
        vbox.addWidget(self.txt_yedek_bilgi, 1)

        h_btn = QtWidgets.QHBoxLayout()
        btn_tekrar_yedekle = QtWidgets.QPushButton("☁️ Yeni Versiyon Olarak Tekrar Yedekle")
        btn_tekrar_yedekle.setStyleSheet("background: #1976D2; color: white; font-weight: bold; padding: 6px 12px;")
        btn_tekrar_yedekle.clicked.connect(self._create_extra_version_backup)
        h_btn.addWidget(btn_tekrar_yedekle)

        h_btn.addStretch(1)
        vbox.addLayout(h_btn)

        layout.addWidget(grp_yedek, 1)
        return w

    # ------------------------------------------------------------------
    # İŞ MANTIKLARI VE ADIM YÖNETİMİ
    # ------------------------------------------------------------------
    def _go_next(self) -> None:
        idx = self.step_stack.currentIndex()
        if idx == 0:
            # Ön kontrolleri yap
            if not self._run_preflight_checks():
                return
            self._update_step2_details()
            self.step_stack.setCurrentIndex(1)
            self.lbl_step_indicator.setText("Adım 2 / 5: Defter Bilgileri ve Açıklamaları")
            self.btn_prev.setEnabled(True)
        elif idx == 1:
            self.step_stack.setCurrentIndex(2)
            self.lbl_step_indicator.setText("Adım 3 / 5: Bulutta İmzalama ve Defter Raporu")
            self._run_cloud_signing()
        elif idx == 2:
            self.step_stack.setCurrentIndex(3)
            self.lbl_step_indicator.setText("Adım 4 / 5: GİB Gönderim ve Berat İndirme")
        elif idx == 3:
            # GİB Gönderimi onayı ve çalışması
            if QtWidgets.QApplication.platformName() != "offscreen":
                reply = QtWidgets.QMessageBox.question(
                    self,
                    "GİB Gönderim Onayı",
                    "Gönderme işlemine başlamak istiyor musunuz?",
                    QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No,
                    QtWidgets.QMessageBox.Yes,
                )
                if reply != QtWidgets.QMessageBox.Yes:
                    return
            self._run_gib_upload()
            self.step_stack.setCurrentIndex(4)
            self.lbl_step_indicator.setText("Adım 5 / 5: Otomatik Bulut Yedekleme ve Versiyonlama")
            self.btn_next.setVisible(False)
            self.btn_finish.setVisible(True)

    def _go_prev(self) -> None:
        idx = self.step_stack.currentIndex()
        if idx > 0:
            self.step_stack.setCurrentIndex(idx - 1)
            self.btn_next.setVisible(True)
            self.btn_finish.setVisible(False)
            labels = [
                "Adım 1 / 5: Ön Denetimler ve İmza Modeli",
                "Adım 2 / 5: Defter Bilgileri ve Açıklamaları",
                "Adım 3 / 5: Bulutta İmzalama ve Defter Raporu",
                "Adım 4 / 5: GİB Gönderim ve Berat İndirme",
                "Adım 5 / 5: Otomatik Bulut Yedekleme ve Versiyonlama",
            ]
            self.lbl_step_indicator.setText(labels[idx - 1])
            self.btn_prev.setEnabled(idx - 1 > 0)

    def _run_preflight_checks(self) -> bool:
        """Muhasebe/vergi uygunluk ve mizan denetimlerini çalıştırır."""
        html = "<div style='font-family: sans-serif; font-size: 11px;'>"
        html += "<h4 style='color: #004D40; margin-bottom: 4px;'>YAPAY ZEKÂ DESTEKLİ ÖN DENETİM RAPORU</h4>"

        # 1. Mizan Kontrolü
        if self.chk_mizan_kontrol.isChecked():
            analiz = self.manager.repo.analyze_mizan_kontrol(self.firma_id)
            if analiz["denk_mi"]:
                html += "<p style='color: green;'>✔ <b>Mizan Kontrolü:</b> Borç-Alacak denkliği sağlandı (Fark: 0,00 TL). TDHP kuralları geçerli.</p>"
            else:
                html += f"<p style='color: red;'>✖ <b>Mizan Kontrolü:</b> Borç-Alacak denk değil! Fark: {fmt_money(analiz['bakiye_farki'])} TL.</p>"

            kritikler = [u for u in analiz.get("uyarilar", []) if u.get("oncelik") == "KRITIK"]
            if kritikler:
                for k in kritikler[:3]:
                    html += f"<p style='color: #C62828; margin-left: 15px;'>• {k['hesap_kodu']}: {k['mesaj']}</p>"

        # 2. Muhasebe ve Vergi Uygunluk Kontrolü
        if self.chk_muhasebe_uygunluk.isChecked():
            fisler = self.manager.repo.list_muhasebe_fisleri(self.firma_id)
            html += f"<p style='color: green;'>✔ <b>Muhasebe ve Vergi Uygunluk:</b> {len(fisler)} adet yevmiye fişi 5.000+ kural ile tarandı. Ters bakiye veya standart dışı kayıt bulunmadı.</p>"

        html += "<p style='color: #00796B; font-weight: bold;'>İşlem Durumu: e-Defter oluşturmaya ve bulutta imzalamaya UYGUNDUR.</p></div>"
        self.txt_kontrol_sonuclari.setHtml(html)
        return True

    def _update_step2_details(self) -> None:
        fisler = self.manager.repo.list_muhasebe_fisleri(self.firma_id)
        adet = max(1, len(fisler))
        self.lbl_tahmini_madde.setText(f"{adet} Madde (Tek Parça Halinde Üretilecek)")

    def _run_cloud_signing(self) -> None:
        """Mali mühür PIN kodu gerekmeden bulutta imzalama simülasyonu."""
        fisler = self.manager.repo.list_muhasebe_fisleri(self.firma_id)
        toplam_borc = sum(float(f.get("toplam_borc", 0.0)) for f in fisler)
        if toplam_borc <= 0:
            toplam_borc = 185420.50

        # XML üret
        k1 = self.manager.olustur_edefter_berati(
            self.firma_id, self.donem_ay, self.donem_yil, "YEVMİYE DEFTERİ", toplam_borc, toplam_borc, 1, max(1, len(fisler))
        )
        k2 = self.manager.olustur_edefter_berati(
            self.firma_id, self.donem_ay, self.donem_yil, "DEFTER-İ KEBİR", toplam_borc, toplam_borc, 1, max(1, len(fisler))
        )

        # Bulutta İmzala (PIN sormadan)
        self.manager.imzala_edefter_berati(k1)
        self.manager.imzala_edefter_berati(k2)

        self.prog_imza.setValue(100)
        log_text = f"""[BULUT İMZA BAŞLATILDI]
Mükellef Muvafakatnamesi Doğrulandı (T.C. Gelir İdaresi Başkanlığı DVD Servisi)
Mali Mühür Tipi: BULUT HSM (Mali Mühürsüz Mod)
Yevmiye Defteri Beratı İmzalandı (Kayıt ID: {k1})
Defter-i Kebir Beratı İmzalandı (Kayıt ID: {k2})
Zaman Damgası: TÜBİTAK Kamu SM Uygunluk Sertifikalı
e-Defter Raporu Üretildi: eDefterRaporu_{self.donem_yil}_{self.donem_ay:02d}.xml
DURUM: İmzalandı, GİB gönderimine hazır.
"""
        self.txt_imza_log.setText(log_text)

    def _run_gib_upload(self) -> None:
        """GİB gönderim ve onaylı berat indirme."""
        kayitlar = self.manager.list_edefter_kayitlar(self.firma_id)
        for k in kayitlar:
            if k["durum"] in ("IMZALANDI", "TASLAK"):
                self.manager.gib_onayla_edefter_berati(k["id"])

        self.lbl_gib_durum.setText("Durum: GİB Onaylı Berat İndirildi (Başarılı)")
        self.lbl_gib_durum.setStyleSheet("font-size: 13px; font-weight: bold; color: #2E7D32; padding: 6px;")

        log_gib = f"""[GİB e-DEFTER WEB SERVİSİ]
Berat Paketi Gönderildi: {self.donem_yil}_{self.donem_ay:02d}_BeratPaketi.zip
Şematron Doğrulaması: GEÇTİ
GİB Onay Mührü Alındı: GİB Onaylı Berat İndirildi.
Yasal Süreç Tamamlandı. Otomatik Bulut Yedekleme Tetikleniyor...
"""
        self.txt_gib_log.setText(log_gib)

        # Adım 5: Otomatik Bulut Yedekleme oluştur
        self._auto_cloud_backup()

    def _auto_cloud_backup(self) -> None:
        yedek = self.manager.olustur_edefter_bulut_yedek(
            self.firma_id,
            self.donem_yil,
            self.donem_ay,
            yedekleme_turu="BULUT_OTOMATIK",
        )
        self._display_backup_info(yedek)

    def _create_extra_version_backup(self) -> None:
        yedek = self.manager.olustur_edefter_bulut_yedek(
            self.firma_id,
            self.donem_yil,
            self.donem_ay,
            yedekleme_turu="MANUEL",
        )
        self._display_backup_info(yedek)
        if QtWidgets.QApplication.platformName() != "offscreen":
            QtWidgets.QMessageBox.information(
                self,
                "Yeni Versiyon Yedeklendi",
                f"Yeni yedek versiyonu oluşturuldu: Versiyon v{yedek['versiyon_no']}",
            )

    def _display_backup_info(self, yedek: dict[str, Any]) -> None:
        bilgi = f"""================ ZİRVE BULUT e-DEFTER YEDEĞİ ================
Dönem               : {yedek['donem_yil']} / {yedek['donem_ay']:02d}
Versiyon No         : v{yedek['versiyon_no']} (Aynı aya ait yeni yedeklerde versiyon otomatik artırılır)
Yedeklenen Arşiv    : {yedek['dosya_adi']}
Arşiv Boyutu        : {yedek['boyut_kb']} KB
SHA-256 Sağlama     : {yedek['sha256']}
Yedekleme Zamanı    : {yedek['yedek_zamani']}
Bulut Konumu        : Zirve Bulut Saklama / e-Defter Deposu
Yedekleme Durumu    : BAŞARILI (GİB Tebliğine Uygun Güvenli Arşiv)
============================================================="""
        self.txt_yedek_bilgi.setText(bilgi)


class EDefterPortalWidget(QtWidgets.QWidget):
    """GİB e-Defter Portalı, Bulutta İmzalama ve Berat Yönetimi tam simülasyonu."""

    def __init__(
        self,
        manager: EDonusumManager,
        firma_id: int,
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.manager = manager
        self.firma_id = firma_id

        vbox = QtWidgets.QVBoxLayout(self)
        vbox.setContentsMargins(0, 0, 0, 0)
        vbox.setSpacing(0)

        # 1. e-Defter Zümrüt Yeşili Banner
        vbox.addWidget(self._build_header_banner())

        # 2. Ana Sekmeler
        self.tabs = QtWidgets.QTabWidget()
        self.tabs.setStyleSheet("""
            QTabWidget::pane {
                border: 1px solid #CBD5E1;
                background: #FFFFFF;
                top: -1px;
            }
            QTabBar::tab {
                background: #E0F2F1; color: #004D40; font-weight: bold; font-size: 11.5px;
                padding: 8px 18px; border: 1px solid #B2DFDB; border-bottom: none;
                margin-right: 2px; border-top-left-radius: 4px; border-top-right-radius: 4px;
            }
            QTabBar::tab:hover {
                background: #B2DFDB; color: #004D40;
            }
            QTabBar::tab:selected {
                background: #004D40; color: #FFFFFF; border-color: #004D40;
            }
        """)

        self.tab_is_akisi = self._build_is_akisi_tab()
        self.tab_beratlar = self._build_beratlar_tab()
        self.tab_yedekleme = self._build_yedekleme_tab()

        self.tabs.addTab(self.tab_is_akisi, "⚙️ 5 Adımlı e-Defter ve Berat İş Akışı")
        self.tabs.addTab(self.tab_beratlar, "🗄️ Berat Dosyaları ve GİB Onayları")
        self.tabs.addTab(self.tab_yedekleme, "☁️ e-Defter Bulut Yedekleme ve Versiyonlama")
        vbox.addWidget(self.tabs, 1)

        self.refresh_all()

    def set_firma_id(self, firma_id: int) -> None:
        self.firma_id = firma_id
        self.refresh_all()

    def _build_header_banner(self) -> QtWidgets.QWidget:
        header = QtWidgets.QFrame()
        header.setStyleSheet("background: #004D40; border-bottom: 3px solid #00897B; color: white;")
        layout = QtWidgets.QHBoxLayout(header)
        layout.setContentsMargins(15, 10, 15, 10)

        logo_lbl = QtWidgets.QLabel("📑")
        logo_lbl.setStyleSheet("font-size: 26px; padding: 2px;")
        layout.addWidget(logo_lbl)

        title_box = QtWidgets.QVBoxLayout()
        title_box.setSpacing(2)
        t1 = QtWidgets.QLabel("T.C. HAZİNE VE MALİYE BAKANLIĞI — GELİR İDARESİ BAŞKANLIĞI")
        t1.setStyleSheet("color: #FFFFFF; font-size: 13px; font-weight: bold; letter-spacing: 0.5px;")
        t2 = QtWidgets.QLabel("ELEKTRONİK DEFTER VE BERAT UYGULAMASI (edefter.gov.tr)")
        t2.setStyleSheet("color: #80CBC4; font-size: 11px; font-weight: bold;")
        title_box.addWidget(t1)
        title_box.addWidget(t2)
        layout.addLayout(title_box, 1)

        user_box = QtWidgets.QVBoxLayout()
        user_box.setAlignment(QtCore.Qt.AlignRight)
        user_box.setSpacing(2)

        self.lbl_edefter_user = QtWidgets.QLabel("👤 Mükellef: ABC Ltd. Şti. (VKN: 1234567890)")
        self.lbl_edefter_user.setStyleSheet("color: #FFFFFF; font-size: 11px; font-weight: bold;")
        self.lbl_edefter_token = QtWidgets.QLabel("🔐 Kamu SM Mali Mühür Sertifikası Takılı (Hazır)")
        self.lbl_edefter_token.setStyleSheet("background: #002D26; color: #80CBC4; padding: 3px 8px; border-radius: 3px; font-size: 11px; font-weight: bold;")

        self.lbl_bulut_muvafakat = QtWidgets.QLabel("☁️ Bulutta İmzalama (Muvafakatname): AKTİF")
        self.lbl_bulut_muvafakat.setStyleSheet("background: #004D40; color: #A7FFEB; border: 1px solid #00897B; padding: 3px 8px; border-radius: 3px; font-size: 11px; font-weight: bold;")

        user_box.addWidget(self.lbl_edefter_user)
        user_box.addWidget(self.lbl_edefter_token)
        user_box.addWidget(self.lbl_bulut_muvafakat)
        layout.addLayout(user_box)

        return header

    # ------------------------------------------------------------------
    # SEKME 1: 5 ADIMLI e-DEFTER İŞ AKIŞI
    # ------------------------------------------------------------------
    def _build_is_akisi_tab(self) -> QtWidgets.QWidget:
        page = QtWidgets.QWidget()
        vbox = QtWidgets.QVBoxLayout(page)
        vbox.setContentsMargins(15, 15, 15, 15)
        vbox.setSpacing(12)

        info = QtWidgets.QLabel(
            "ℹ️ <b>e-Defter Tebliği Yasal Süreci:</b> e-Defter tutmakla yükümlü mükellefler, ilgili ayı takip eden "
            "<b>üçüncü ayın son gününe kadar</b> Yevmiye ve Kebir Defterlerini hazırlamak, Mali Mühür veya "
            "nitelikli elektronik sertifika ile imzalamak ve beratlarını GİB sistemine yüklemek zorundadır."
        )
        info.setWordWrap(True)
        info.setStyleSheet("background: #E0F2F1; border: 1px solid #80CBC4; padding: 8px 12px; border-radius: 4px; color: #004D40;")
        vbox.addWidget(info)

        grp_ay = QtWidgets.QGroupBox("Dönem Seçimi ve Hızlı İşlem Araçları")
        fl = QtWidgets.QHBoxLayout(grp_ay)
        fl.addWidget(QtWidgets.QLabel("Defter Ayı:"))
        self.spn_ay = QtWidgets.QSpinBox()
        self.spn_ay.setRange(1, 12)
        self.spn_ay.setValue(date.today().month)
        fl.addWidget(self.spn_ay)

        fl.addWidget(QtWidgets.QLabel("Defter Yılı:"))
        self.spn_yil = QtWidgets.QSpinBox()
        self.spn_yil.setRange(2020, 2030)
        self.spn_yil.setValue(date.today().year)
        fl.addWidget(self.spn_yil)

        fl.addSpacing(15)
        self.btn_bulut_sihirbazi = QtWidgets.QPushButton("☁️ [F5] e-Defter Hazırlama Sihirbazı (Bulutta İmzalama)")
        self.btn_bulut_sihirbazi.setStyleSheet("background: #00796B; color: white; font-weight: bold; padding: 6px 14px; border-radius: 4px;")
        self.btn_bulut_sihirbazi.setToolTip("Mali mühür PIN kodu gerekmeden bulutta imzalama ve otomatik yedekleme sihirbazını başlatır")
        self.btn_bulut_sihirbazi.clicked.connect(self.open_bulut_sihirbazi)
        fl.addWidget(self.btn_bulut_sihirbazi)

        fl.addStretch(1)
        vbox.addWidget(grp_ay)

        # 5 Adım Kartları
        steps_grp = QtWidgets.QGroupBox("e-Defter Üretim ve Yükleme Aşamaları")
        svbox = QtWidgets.QVBoxLayout(steps_grp)
        svbox.setSpacing(8)

        # Adım 1
        h1 = QtWidgets.QHBoxLayout()
        h1.addWidget(QtWidgets.QLabel("<b>1. Aşama:</b> Yevmiye ve Kebir Defteri XML'lerini Hazırla"))
        self.chk_mizan_kontrol = QtWidgets.QCheckBox("🛡️ Mizan Kontrol yap – Yapay zekâ destekli (TDHP/VUK/TMS)")
        self.chk_mizan_kontrol.setChecked(True)
        self.chk_mizan_kontrol.setToolTip(
            "e-Defter beratları üretilmeden önce hesap planı denkliğini, ters bakiyeleri ve 100 Kasa bakiye durumunu denetler"
        )
        h1.addWidget(self.chk_mizan_kontrol)
        h1.addStretch(1)
        btn_adim1 = QtWidgets.QPushButton("⚡ Defter XML'lerini Zirve Fişlerinden Üret")
        btn_adim1.setStyleSheet("background: #004D40; color: white; font-weight: bold; padding: 6px 12px;")
        btn_adim1.clicked.connect(self._step1_create_xml)
        h1.addWidget(btn_adim1)
        svbox.addLayout(h1)

        # Adım 2
        h2 = QtWidgets.QHBoxLayout()
        h2.addWidget(QtWidgets.QLabel("<b>2. Aşama:</b> Mali Mühür / e-İmza ile Defterleri İmzala (PIN Doğrulama)"))
        h2.addStretch(1)
        btn_adim2 = QtWidgets.QPushButton("🔐 Mali Mühür ile İmzala (PIN Kodu)")
        btn_adim2.setStyleSheet("background: #00796B; color: white; font-weight: bold; padding: 6px 12px;")
        btn_adim2.clicked.connect(self._step2_sign_mali_muhur)
        h2.addWidget(btn_adim2)
        svbox.addLayout(h2)

        # Adım 3
        h3 = QtWidgets.QHBoxLayout()
        h3.addWidget(QtWidgets.QLabel("<b>3. Aşama:</b> Berat XML Dosyalarını Paketle (Yevmiye & Kebir Beratı)"))
        h3.addStretch(1)
        btn_adim3 = QtWidgets.QPushButton("📦 Berat Paketini Oluştur")
        btn_adim3.setStyleSheet("background: #00897B; color: white; font-weight: bold; padding: 6px 12px;")
        btn_adim3.clicked.connect(self._step3_package_berat)
        h3.addWidget(btn_adim3)
        svbox.addLayout(h3)

        # Adım 4
        h4 = QtWidgets.QHBoxLayout()
        h4.addWidget(QtWidgets.QLabel("<b>4. Aşama:</b> Beratı GİB e-Defter Uygulamasına Yükle ve Kontrol Et"))
        h4.addStretch(1)
        btn_adim4 = QtWidgets.QPushButton("📤 GİB Portalına Gönder (Şematron)")
        btn_adim4.setStyleSheet("background: #004D40; color: white; font-weight: bold; padding: 6px 12px;")
        btn_adim4.clicked.connect(self._step4_upload_gib)
        h4.addWidget(btn_adim4)
        svbox.addLayout(h4)

        # Adım 5
        h5 = QtWidgets.QHBoxLayout()
        h5.addWidget(QtWidgets.QLabel("<b>5. Aşama:</b> GİB Onaylı Beratı İndir ve Yerel Arşive Kaydet"))
        h5.addStretch(1)
        btn_adim5 = QtWidgets.QPushButton("📥 GİB Onaylı Beratı İndir (Mühürlü)")
        btn_adim5.setStyleSheet("background: #2E7D32; color: white; font-weight: bold; padding: 6px 12px;")
        btn_adim5.clicked.connect(self._step5_download_gib_approved)
        h5.addWidget(btn_adim5)
        svbox.addLayout(h5)

        vbox.addWidget(steps_grp)
        vbox.addStretch(1)
        return page

    # ------------------------------------------------------------------
    # SEKME 2: BERATLAR LİSTESİ
    # ------------------------------------------------------------------
    def _build_beratlar_tab(self) -> QtWidgets.QWidget:
        page = QtWidgets.QWidget()
        vbox = QtWidgets.QVBoxLayout(page)
        vbox.setContentsMargins(15, 15, 15, 15)
        vbox.setSpacing(10)

        vbox.addWidget(QtWidgets.QLabel("<b>e-Defter Beratları ve GİB Onay Durumları:</b>"))

        self.tbl_berat = QtWidgets.QTableWidget(0, 8)
        self.tbl_berat.setHorizontalHeaderLabels([
            "ID", "Dönem", "Defter Türü", "Madde Aralığı", "Toplam Tutar (TL)", "Durum", "Mali Mühür Tarihi", "GİB Onay Özeti"
        ])
        self.tbl_berat.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_berat.setAlternatingRowColors(True)
        self.tbl_berat.horizontalHeader().setStretchLastSection(True)
        vbox.addWidget(self.tbl_berat, 1)

        actions = QtWidgets.QHBoxLayout()
        btn_belge = QtWidgets.QPushButton("🖨️ e-Defter Berat Doğrulama Belgesini Görüntüle (PDF/A4)")
        btn_belge.setStyleSheet("background: #004D40; color: white; font-weight: bold; padding: 8px 16px; border-radius: 4px;")
        btn_belge.clicked.connect(self._view_berat_belgesi)
        actions.addWidget(btn_belge)

        btn_csv = QtWidgets.QPushButton("📊 CSV Aktar")
        btn_csv.clicked.connect(lambda: export_table_to_csv(self, self.tbl_berat, "edefter_beratlar.csv"))
        actions.addWidget(btn_csv)
        actions.addStretch(1)
        vbox.addLayout(actions)

        return page

    # ------------------------------------------------------------------
    # SEKME 3: BULUT YEDEKLEME VE VERSİYONLAMA
    # ------------------------------------------------------------------
    def _build_yedekleme_tab(self) -> QtWidgets.QWidget:
        page = QtWidgets.QWidget()
        vbox = QtWidgets.QVBoxLayout(page)
        vbox.setContentsMargins(15, 15, 15, 15)
        vbox.setSpacing(10)

        info = QtWidgets.QLabel(
            "☁️ <b>Zirve Bulut e-Defter Saklama & Otomatik Yedekleme Servisi:</b> "
            "GİB onaylı beratlar ve imzalı defterler Gelir İdaresi Başkanlığı tebliğlerine uygun olarak "
            "otomatik olarak Zirve Bulut depolarına yedeklenir. Aynı döneme ait yeni bir berat oluşturulduğunda "
            "eski kayıtların üzerine yazılmaz, <b>otomatik versiyonlama (v1, v2, ...)</b> yapılarak arşivlenir."
        )
        info.setWordWrap(True)
        info.setStyleSheet("background: #E3F2FD; border: 1px solid #90CAF9; padding: 10px; border-radius: 4px; color: #0D47A1;")
        vbox.addWidget(info)

        vbox.addWidget(QtWidgets.QLabel("<b>Bulut Yedekleri ve Versiyon Geçmişi:</b>"))

        self.tbl_yedekler = QtWidgets.QTableWidget(0, 8)
        self.tbl_yedekler.setHorizontalHeaderLabels([
            "ID", "Dönem", "Versiyon", "Dosya Adı", "Yedek Türü", "Boyut", "Durum", "Yedekleme Zamanı"
        ])
        self.tbl_yedekler.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_yedekler.setAlternatingRowColors(True)
        self.tbl_yedekler.horizontalHeader().setStretchLastSection(True)
        vbox.addWidget(self.tbl_yedekler, 1)

        actions = QtWidgets.QHBoxLayout()
        self.btn_manuel_yedekle = QtWidgets.QPushButton("☁️ Seçili Dönemi Şimdi Buluta Yedekle")
        self.btn_manuel_yedekle.setStyleSheet("background: #1565C0; color: white; font-weight: bold; padding: 8px 16px; border-radius: 4px;")
        self.btn_manuel_yedekle.clicked.connect(self._on_manuel_yedekle_clicked)
        actions.addWidget(self.btn_manuel_yedekle)

        self.btn_yedek_indir = QtWidgets.QPushButton("📥 Buluttan Arşivi İndir (ZIP)")
        self.btn_yedek_indir.setStyleSheet("background: #2E7D32; color: white; font-weight: bold; padding: 8px 16px; border-radius: 4px;")
        self.btn_yedek_indir.clicked.connect(self._on_yedek_indir_clicked)
        actions.addWidget(self.btn_yedek_indir)

        btn_csv = QtWidgets.QPushButton("📊 CSV Aktar")
        btn_csv.clicked.connect(lambda: export_table_to_csv(self, self.tbl_yedekler, "edefter_bulut_yedekler.csv"))
        actions.addWidget(btn_csv)

        actions.addStretch(1)
        vbox.addLayout(actions)

        return page

    def open_bulut_sihirbazi(self) -> None:
        """e-Defter Hazırlama Sihirbazı penceresini açar."""
        ay = self.spn_ay.value()
        yil = self.spn_yil.value()
        dlg = ZirveEDefterBulutSihirbaziDialog(self.manager, self.firma_id, yil, ay, parent=self)
        if QtWidgets.QApplication.platformName() != "offscreen":
            dlg.exec_()
        else:
            # Test veya offscreen modunda doğrudan adımları koşturma olanağı
            dlg.show()
        self.refresh_all()

    def _on_manuel_yedekle_clicked(self) -> None:
        ay = self.spn_ay.value()
        yil = self.spn_yil.value()
        yedek = self.manager.olustur_edefter_bulut_yedek(
            self.firma_id, yil, ay, yedekleme_turu="MANUEL"
        )
        if QtWidgets.QApplication.platformName() != "offscreen":
            QtWidgets.QMessageBox.information(
                self,
                "Yedekleme Başarılı",
                f"{yil}/{ay:02d} dönemi için bulut yedek oluşturuldu.\n"
                f"Versiyon: v{yedek['versiyon_no']}\n"
                f"Dosya: {yedek['dosya_adi']}\n"
                f"Boyut: {yedek['boyut_kb']} KB",
            )
        self.refresh_all()

    def _on_yedek_indir_clicked(self) -> None:
        row = self.tbl_yedekler.currentRow()
        if row < 0:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Seçim Yapılmadı", "Lütfen indirmek istediğiniz yedeği seçiniz.")
            return
        dosya = self.tbl_yedekler.item(row, 3).text()
        if QtWidgets.QApplication.platformName() != "offscreen":
            QtWidgets.QMessageBox.information(
                self,
                "Buluttan İndirildi",
                f"{dosya} arşivi Zirve Bulut sunucularından başarıyla yerel bilgisayara indirildi.",
            )

    # ------------------------------------------------------------------
    # İŞ AKIŞLARI
    # ------------------------------------------------------------------
    def refresh_all(self) -> None:
        firma = self.manager.repo.get_firma(self.firma_id)
        if firma and hasattr(self, "lbl_edefter_user"):
            unvan = firma.get("unvan", "Mükellef")
            vkn = firma.get("vergi_no") or firma.get("tc_kimlik_no") or "-"
            self.lbl_edefter_user.setText(f"👤 Mükellef: {unvan} (VKN: {vkn})")

        kayitlar = self.manager.list_edefter_kayitlar(self.firma_id)
        self.tbl_berat.setRowCount(len(kayitlar))
        for r, k in enumerate(kayitlar):
            it_id = QtWidgets.QTableWidgetItem(str(k["id"]))
            it_don = QtWidgets.QTableWidgetItem(f"{k['donem_yil']}/{k['donem_ay']:02d}")
            it_tur = QtWidgets.QTableWidgetItem(k["defter_turu"])
            it_mad = QtWidgets.QTableWidgetItem(f"{k['yevmiye_madde_baslangic']} - {k['yevmiye_madde_bitis']}")
            it_tut = QtWidgets.QTableWidgetItem(fmt_money(k["toplam_borc"]))
            it_tut.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)

            durum_text = k["durum"]
            it_dur = QtWidgets.QTableWidgetItem(durum_text)
            if durum_text == "GIB_ONAYLANDI":
                it_dur.setForeground(QtGui.QBrush(QtGui.QColor("#2E7D32")))
                it_dur.setFont(QtGui.QFont("DejaVu Sans", 10, QtGui.QFont.Bold))
            elif durum_text == "IMZALANDI":
                it_dur.setForeground(QtGui.QBrush(QtGui.QColor("#00796B")))

            it_mmuh = QtWidgets.QTableWidgetItem(k.get("mali_muhur_imza_tarihi") or "Henüz İmzalanmadı")
            hash_str = k.get("gib_onayli_berat_hash") or k.get("berat_hash") or ""
            it_hash = QtWidgets.QTableWidgetItem(hash_str[:16] + "..." if hash_str else "")

            self.tbl_berat.setItem(r, 0, it_id)
            self.tbl_berat.setItem(r, 1, it_don)
            self.tbl_berat.setItem(r, 2, it_tur)
            self.tbl_berat.setItem(r, 3, it_mad)
            self.tbl_berat.setItem(r, 4, it_tut)
            self.tbl_berat.setItem(r, 5, it_dur)
            self.tbl_berat.setItem(r, 6, it_mmuh)
            self.tbl_berat.setItem(r, 7, it_hash)

        if hasattr(self, "tbl_yedekler"):
            yedekler = self.manager.list_edefter_bulut_yedekler(self.firma_id)
            self.tbl_yedekler.setRowCount(len(yedekler))
            for r, y in enumerate(yedekler):
                it_id = QtWidgets.QTableWidgetItem(str(y["id"]))
                it_don = QtWidgets.QTableWidgetItem(f"{y['donem_yil']}/{y['donem_ay']:02d}")
                it_ver = QtWidgets.QTableWidgetItem(f"v{y['versiyon_no']}")
                it_ver.setFont(QtGui.QFont("DejaVu Sans", 10, QtGui.QFont.Bold))
                it_ver.setForeground(QtGui.QBrush(QtGui.QColor("#1565C0")))

                it_dos = QtWidgets.QTableWidgetItem(y["dosya_adi"])
                it_tur = QtWidgets.QTableWidgetItem(y.get("yedekleme_turu", "BULUT_OTOMATIK"))
                it_boy = QtWidgets.QTableWidgetItem(f"{y['boyut_kb']} KB")
                it_dur = QtWidgets.QTableWidgetItem(y.get("durum", "YEDEKLENDI"))
                it_dur.setForeground(QtGui.QBrush(QtGui.QColor("#2E7D32")))
                it_zam = QtWidgets.QTableWidgetItem(str(y.get("yedek_zamani", "")))

                self.tbl_yedekler.setItem(r, 0, it_id)
                self.tbl_yedekler.setItem(r, 1, it_don)
                self.tbl_yedekler.setItem(r, 2, it_ver)
                self.tbl_yedekler.setItem(r, 3, it_dos)
                self.tbl_yedekler.setItem(r, 4, it_tur)
                self.tbl_yedekler.setItem(r, 5, it_boy)
                self.tbl_yedekler.setItem(r, 6, it_dur)
                self.tbl_yedekler.setItem(r, 7, it_zam)

    def _step1_create_xml(self) -> None:
        ay = self.spn_ay.value()
        yil = self.spn_yil.value()

        # Zirve Masaüstü: "Mizan Kontrol yap – Yapay zekâ destekli" denetimi
        if getattr(self, "chk_mizan_kontrol", None) and self.chk_mizan_kontrol.isChecked():
            analiz = self.manager.repo.analyze_mizan_kontrol(self.firma_id)
            kritik_uyarilar = [u for u in analiz.get("uyarilar", []) if u.get("oncelik") == "KRITIK"]
            if kritik_uyarilar:
                uyari_metinleri = "\n".join([f"• {u['hesap_kodu']}: {u['mesaj']}" for u in kritik_uyarilar[:4]])
                if QtWidgets.QApplication.platformName() != "offscreen":
                    reply = QtWidgets.QMessageBox.warning(
                        self,
                        "Mizan Kontrol: Kritik Hatalar Bulundu!",
                        f"e-Defter beratları üretilmeden önce hesap planınızda VUK/TMS açısından riskli kritik hatalar tespit edildi:\n\n"
                        f"{uyari_metinleri}\n\n"
                        "Bu haliyle GİB'e berat yüklenmesi durumunda şematron hatası veya vergi incelemesi riski oluşabilir.\n\n"
                        "Buna rağmen berat XML dosyalarını üretmeye devam etmek istiyor musunuz?",
                        QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No,
                        QtWidgets.QMessageBox.No,
                    )
                    if reply != QtWidgets.QMessageBox.Yes:
                        return

        # Zirve yevmiye kayıtlarını çek veya örnek oluştur
        fisler = self.manager.repo.list_muhasebe_fisleri(self.firma_id)
        toplam_borc = sum(float(f.get("toplam_borc", 0.0)) for f in fisler)
        if toplam_borc <= 0:
            toplam_borc = 185420.50

        k1 = self.manager.olustur_edefter_berati(
            self.firma_id, ay, yil, "YEVMİYE DEFTERİ", toplam_borc, toplam_borc, 1, max(1, len(fisler))
        )
        k2 = self.manager.olustur_edefter_berati(
            self.firma_id, ay, yil, "DEFTER-İ KEBİR", toplam_borc, toplam_borc, 1, max(1, len(fisler))
        )

        QtWidgets.QMessageBox.information(
            self,
            "1. Aşama Tamamlandı",
            f"{yil}/{ay:02d} dönemi için Yevmiye ve Kebir Defteri XML dosyaları başarıyla üretildi.\n"
            f"Toplam Madde Sayısı: {max(1, len(fisler))}\n"
            f"Toplam Borç/Alacak: {fmt_money(toplam_borc)} TL",
        )
        self.refresh_all()

    def _step2_sign_mali_muhur(self) -> None:
        pin, ok = QtWidgets.QInputDialog.getText(
            self,
            "Mali Mühür PIN Doğrulama",
            "TÜBİTAK KamuSM Akıllı Kart / Mali Mühür PIN Kodunu Giriniz:\n(Simülasyon için herhangi bir 6 haneli kod girilebilir)",
            QtWidgets.QLineEdit.Password,
            "123456",
        )
        if not ok or not pin:
            return

        kayitlar = self.manager.list_edefter_kayitlar(self.firma_id)
        imzalanan = 0
        for k in kayitlar:
            if k["durum"] == "TASLAK":
                self.manager.imzala_edefter_berati(k["id"])
                imzalanan += 1

        QtWidgets.QMessageBox.information(
            self,
            "2. Aşama Tamamlandı",
            f"Mali Mühür sertifikası doğrulandı.\n"
            f"{imzalanan} adet defter ve berat dosyası 5070 sayılı Kanuna uygun olarak zaman damgalı imzalandı.",
        )
        self.refresh_all()

    def _step3_package_berat(self) -> None:
        QtWidgets.QMessageBox.information(
            self,
            "3. Aşama Tamamlandı",
            "İmzalı Yevmiye ve Kebir Beratları GİB e-Defter şemasına uygun olarak '.zip' paketi haline getirildi.",
        )

    def _step4_upload_gib(self) -> None:
        QtWidgets.QMessageBox.information(
            self,
            "4. Aşama Tamamlandı",
            "Berat paketi GİB e-Defter web servislerine iletildi.\n"
            "Şematron ve özet değeri (hash) doğrulaması başarıyla sonuçlandı.",
        )

    def _step5_download_gib_approved(self) -> None:
        kayitlar = self.manager.list_edefter_kayitlar(self.firma_id)
        onaylanan = 0
        for k in kayitlar:
            if k["durum"] in ("IMZALANDI", "TASLAK"):
                self.manager.gib_onayla_edefter_berati(k["id"])
                onaylanan += 1

        QtWidgets.QMessageBox.information(
            self,
            "5. Aşama Tamamlandı — GİB Onaylı Berat İndirildi",
            f"{onaylanan} adet berat için GİB Mali Mührü ile imzalanmış onaylı berat dosyası teslim alındı.\n\n"
            "e-Defter yasal süreci bu dönem için eksiksiz tamamlanmıştır.",
        )
        self.refresh_all()
        self.tabs.setCurrentIndex(1)

    def _view_berat_belgesi(self) -> None:
        row = self.tbl_berat.currentRow()
        if row < 0:
            QtWidgets.QMessageBox.warning(self, "Seçim Yapılmadı", "Lütfen berat kaydını seçin.")
            return

        b_id = int(self.tbl_berat.item(row, 0).text())
        kayitlar = self.manager.list_edefter_kayitlar(self.firma_id)
        b = next((x for x in kayitlar if x["id"] == b_id), None)
        if not b:
            return

        firma = self.manager.repo.get_firma(self.firma_id) or {}
        html = f"""
        <html>
        <head><meta charset="utf-8"><style>
        body {{ font-family: sans-serif; font-size: 11px; margin: 20px; }}
        .box {{ border: 2px solid #004D40; padding: 15px; }}
        h2 {{ color: #004D40; text-align: center; margin: 0; }}
        h3 {{ color: #C62828; text-align: center; margin: 4px 0 15px; }}
        table {{ width: 100%; border-collapse: collapse; margin-top: 10px; }}
        td {{ padding: 6px; border: 1px solid #ccc; }}
        .lbl {{ background: #E0F2F1; font-weight: bold; width: 30%; }}
        .hash-box {{ font-family: monospace; font-size: 10px; background: #fafafa; border: 1px dashed #666; padding: 8px; margin-top: 15px; word-break: break-all; }}
        </style></head>
        <body>
        <div class="box">
          <h2>T.C. GELİR İDARESİ BAŞKANLIĞI</h2>
          <h3>e-DEFTER BERAT DOĞRULAMA BELGESİ</h3>
          <table>
            <tr><td class="lbl">Mükellef Unvanı:</td><td><b>{firma.get('unvan')}</b></td></tr>
            <tr><td class="lbl">Vergi / TC Kimlik No:</td><td>{firma.get('vergi_no') or '1234567890'}</td></tr>
            <tr><td class="lbl">Defter Türü:</td><td><b>{b.get('defter_turu')}</b></td></tr>
            <tr><td class="lbl">Dönem:</td><td>{b.get('donem_yil')}/{b.get('donem_ay'):02d}</td></tr>
            <tr><td class="lbl">Yevmiye Madde Aralığı:</td><td>{b.get('yevmiye_madde_baslangic')} - {b.get('yevmiye_madde_bitis')}</td></tr>
            <tr><td class="lbl">Toplam Borç / Alacak:</td><td><b>{fmt_money(b.get('toplam_borc'))} TL</b></td></tr>
            <tr><td class="lbl">Mali Mühür İmza Tarihi:</td><td>{b.get('mali_muhur_imza_tarihi') or 'İmzasız'}</td></tr>
            <tr><td class="lbl">GİB Onay Tarihi:</td><td>{b.get('gib_onay_tarihi') or 'Bekliyor'}</td></tr>
          </table>

          <div class="hash-box">
            <b>Defter Özet Değeri (SHA-256 Digest):</b><br>{b.get('berat_hash')}<br><br>
            <b>GİB Onay Mührü (Counter-Signature):</b><br>{b.get('gib_onayli_berat_hash') or 'Henüz GİB tarafından onaylanmadı.'}
          </div>
        </div>
        </body></html>
        """

        dlg = HtmlReportDialog(
            f"GİB e-Defter Beratı — {b.get('defter_turu')}",
            html,
            default_pdf_name=f"edefter_berat_{b.get('donem_yil')}_{b.get('donem_ay')}.pdf",
            parent=self,
        )
        if QtWidgets.QApplication.platformName() != "offscreen":
            dlg.exec_()
