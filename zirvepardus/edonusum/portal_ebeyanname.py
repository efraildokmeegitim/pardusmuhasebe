"""GİB e-Beyanname Portalı (ebyn.gib.gov.tr) Simülatörü.

Paket yükleme, şematron kontrolü, onay bekleyenler, özel onay seçenekleri (DZT, KSS, PŞN)
ve resmi barkodlu GİB Tahakkuk Fişi üretimini gerçeğe uygun şekilde simüle eder.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from PyQt5 import QtCore, QtGui, QtWidgets

from zirvepardus.db.repository import Repository, fmt_money
from zirvepardus.edonusum.models import EDonusumManager
from zirvepardus.edonusum.styles import (
    PORTAL_COLORS,
    generate_gib_tahakkuk_html,
    generate_gib_beyanname_html,
)
from zirvepardus.ui.widgets import HtmlReportDialog, export_table_to_csv


class EBeyannamePortalWidget(QtWidgets.QWidget):
    """GİB e-Beyanname Sistemi web arayüzü tam simülasyonu."""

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

        # 1. GİB Resmi Bordo Banner Başlığı (ebyn.gib.gov.tr 1:1 Kimliği)
        vbox.addWidget(self._build_header_banner())

        # 2. Ana Sekmeler (GİB Klasik e-Beyanname Düğme Stili)
        self.tabs = QtWidgets.QTabWidget()
        self.tabs.setStyleSheet("""
            QTabWidget::pane {
                border: 1px solid #CBD5E1;
                background: #FFFFFF;
                top: -1px;
            }
            QTabBar::tab {
                background: #F1F5F9; color: #1E293B; font-weight: bold; font-size: 11.5px;
                padding: 8px 18px; border: 1px solid #CBD5E1; border-bottom: none;
                margin-right: 2px; border-top-left-radius: 4px; border-top-right-radius: 4px;
            }
            QTabBar::tab:hover {
                background: #FEF3C7; color: #8B0000;
            }
            QTabBar::tab:selected {
                background: #8B0000; color: #FFFFFF; border-color: #8B0000;
            }
        """)

        self.tab_onay_bekleyen = self._build_onay_bekleyen_tab()
        self.tab_paket_gonder = self._build_paket_gonder_tab()
        self.tab_onaylanan = self._build_onaylanan_tab()
        self.tab_duyurular = self._build_duyurular_tab()

        self.tabs.addTab(self.tab_onay_bekleyen, "🔍 Beyanname Ara & İşlemler (Gelen/Giden)")
        self.tabs.addTab(self.tab_paket_gonder, "📦 Paket Gönder (BDP / Zirve XML)")
        self.tabs.addTab(self.tab_onaylanan, "📑 Tahakkuk Fişleri ve Beyannameler")
        self.tabs.addTab(self.tab_duyurular, "📢 GİB Mesajlar ve Duyurular")
        vbox.addWidget(self.tabs, 1)

        self.refresh_all()

    def set_firma_id(self, firma_id: int) -> None:
        self.firma_id = firma_id
        self.refresh_all()

    def _build_header_banner(self) -> QtWidgets.QWidget:
        header = QtWidgets.QFrame()
        header.setStyleSheet("background: #800000; border-bottom: 3px solid #D4AF37; color: white;")
        layout = QtWidgets.QHBoxLayout(header)
        layout.setContentsMargins(15, 8, 15, 8)

        logo_lbl = QtWidgets.QLabel("🏛️")
        logo_lbl.setStyleSheet("font-size: 26px; margin-right: 4px;")
        layout.addWidget(logo_lbl)

        title_box = QtWidgets.QVBoxLayout()
        title_box.setSpacing(2)
        t1 = QtWidgets.QLabel("T.C. HAZİNE VE MALİYE BAKANLIĞI — GELİR İDARESİ BAŞKANLIĞI")
        t1.setStyleSheet("color: #FFFFFF; font-size: 13px; font-weight: bold; letter-spacing: 0.5px;")
        t2 = QtWidgets.QLabel("Elektronik Beyanname Gönderme ve Sorgulama Sistemi (ebyn.gib.gov.tr)")
        t2.setStyleSheet("color: #FDE047; font-size: 11px; font-weight: bold;")
        title_box.addWidget(t1)
        title_box.addWidget(t2)
        layout.addLayout(title_box, 1)

        user_box = QtWidgets.QVBoxLayout()
        user_box.setAlignment(QtCore.Qt.AlignRight)
        user_box.setSpacing(2)

        self.lbl_ebyn_smmm = QtWidgets.QLabel("👤 SMMM MUSTAFA YILMAZ (Oda Sicil: 06/12345)")
        self.lbl_ebyn_smmm.setStyleSheet("color: #FFFFFF; font-size: 11px; font-weight: bold;")
        self.lbl_ebyn_firma = QtWidgets.QLabel("Mükellef: Aktif Oturum Açık | e-İmza Hazır")
        self.lbl_ebyn_firma.setStyleSheet("color: #FEF08A; font-size: 10px;")

        user_box.addWidget(self.lbl_ebyn_smmm)
        user_box.addWidget(self.lbl_ebyn_firma)
        layout.addLayout(user_box)

        return header

    # ------------------------------------------------------------------
    # SEKME 1: PAKET GÖNDERME
    # ------------------------------------------------------------------
    def _build_paket_gonder_tab(self) -> QtWidgets.QWidget:
        page = QtWidgets.QWidget()
        vbox = QtWidgets.QVBoxLayout(page)
        vbox.setContentsMargins(15, 15, 15, 15)
        vbox.setSpacing(12)

        info = QtWidgets.QLabel(
            "ℹ️ <b>Öğrenci Bilgisi:</b> Beyanname Düzenleme Programında (BDP) veya Zirve Finansman'da hazırlanan "
            "e-Beyanname XML paketleri bu ekrandan sisteme yüklenir. GİB Şematron kontrolünden geçen geçerli paketler "
            "doğrudan onay bekleyenler listesine aktarılır."
        )
        info.setWordWrap(True)
        info.setStyleSheet("background: #EBF3FA; border: 1px solid #B0C4DE; padding: 8px 12px; border-radius: 4px; color: #003366;")
        vbox.addWidget(info)

        grp = QtWidgets.QGroupBox("Yeni Beyanname Paketi Yükleme")
        form = QtWidgets.QFormLayout(grp)
        form.setSpacing(8)

        self.cmb_beyan_turu = QtWidgets.QComboBox()
        self.cmb_beyan_turu.addItems([
            "KDV1 — Katma Değer Vergisi Beyannamesi 1 (0015)",
            "KDV2 — Tevkifatlı Katma Değer Vergisi Beyannamesi (0015.02)",
            "KDV4 — Hasılat Esaslı Kazanç KDV Beyannamesi (0015.04)",
            "MUHSGK — Muhtasar ve Prim Hizmet Beyannamesi (0003 & SGK)",
            "GECICI_GELIR — Geçici Vergi Beyannamesi (Gelir - 0032)",
            "GECICI_KURUM — Geçici Vergi Beyannamesi (Kurumlar - 0033)",
            "YILLIK_GELIR — Yıllık Gelir Vergisi Beyannamesi (0001 - YGV)",
            "YILLIK_KURUMLAR — Yıllık Kurumlar Vergisi Beyannamesi (0010 - KV)",
            "BABS — Form Ba ve Form Bs Mal/Hizmet Bildirim Paketi",
            "DAMGA — Damga Vergisi Beyannamesi (0040)",
            "OTV1 — Özel Tüketim Vergisi Beyannamesi (I Sayılı Liste - Petrol & Gaz)",
            "OTV2 — Özel Tüketim Vergisi Beyannamesi (II Sayılı Liste - Taşıtlar)",
            "OTV3 — Özel Tüketim Vergisi Beyannamesi (III Sayılı Liste - Alkol/Tütün)",
            "OTV4 — Özel Tüketim Vergisi Beyannamesi (IV Sayılı Liste - Dayanıklı Tüketim)",
            "KONAKLAMA — Konaklama Vergisi Beyannamesi (%2 - 0053)",
            "TURIZM — Turizm Payı Beyannamesi (0059)",
            "GEKAP — Geri Kazanım Katılım Payı Beyannamesi (0057)",
        ])
        form.addRow("Beyanname Türü:", self.cmb_beyan_turu)

        self.spn_ay = QtWidgets.QSpinBox()
        self.spn_ay.setRange(1, 12)
        self.spn_ay.setValue(date.today().month)
        self.spn_yil = QtWidgets.QSpinBox()
        self.spn_yil.setRange(2020, 2030)
        self.spn_yil.setValue(date.today().year)

        donem_box = QtWidgets.QHBoxLayout()
        donem_box.addWidget(QtWidgets.QLabel("Ay:"))
        donem_box.addWidget(self.spn_ay)
        donem_box.addWidget(QtWidgets.QLabel("Yıl:"))
        donem_box.addWidget(self.spn_yil)
        donem_box.addStretch(1)
        form.addRow("Vergilendirme Dönemi:", donem_box)

        self.spn_vergi = QtWidgets.QDoubleSpinBox()
        self.spn_vergi.setRange(0.0, 999999999.0)
        self.spn_vergi.setDecimals(2)
        self.spn_vergi.setValue(12500.0)
        self.spn_vergi.setSuffix(" TL")
        form.addRow("Ödenecek Vergi Tutarı:", self.spn_vergi)

        self.spn_damga = QtWidgets.QDoubleSpinBox()
        self.spn_damga.setRange(0.0, 100000.0)
        self.spn_damga.setDecimals(2)
        self.spn_damga.setValue(584.20)
        self.spn_damga.setSuffix(" TL")
        form.addRow("Damga Vergisi Tutarı:", self.spn_damga)

        vbox.addWidget(grp)

        btns = QtWidgets.QHBoxLayout()
        btn_zirve_cek = QtWidgets.QPushButton("⚡ Zirve Firma Verilerini Çek")
        btn_zirve_cek.setStyleSheet("background: #003366; color: white; font-weight: bold; padding: 8px 12px; border-radius: 4px;")
        btn_zirve_cek.clicked.connect(self._pull_from_zirve)
        btns.addWidget(btn_zirve_cek)

        btn_ac_bdp = QtWidgets.QPushButton("🖥️ GİB BDP Programını Başlat")
        btn_ac_bdp.setStyleSheet("background: #0284C7; color: white; font-weight: bold; padding: 8px 12px; border-radius: 4px;")
        btn_ac_bdp.clicked.connect(self._launch_bdp)
        btns.addWidget(btn_ac_bdp)

        btn_yukle = QtWidgets.QPushButton("📤 Paketi Kontrol Et ve Yükle (Şematron)")
        btn_yukle.setStyleSheet("background: #2E7D32; color: white; font-weight: bold; padding: 8px 14px; border-radius: 4px;")
        btn_yukle.clicked.connect(lambda: self._upload_package(hatali=False))
        btns.addWidget(btn_yukle)

        btn_hata = QtWidgets.QPushButton("⚠️ Hata Senaryosu (Eğitim)")
        btn_hata.setStyleSheet("background: #C62828; color: white; font-weight: bold; padding: 8px 12px; border-radius: 4px;")
        btn_hata.clicked.connect(lambda: self._upload_package(hatali=True))
        btns.addWidget(btn_hata)

        vbox.addLayout(btns)
        vbox.addStretch(1)
        return page

    def _launch_bdp(self) -> None:
        from zirvepardus.bdp.launcher import launch_bdp
        launch_bdp(prefer_official=True, firma_id=self.firma_id, repo=self.manager.repo, parent=self)

    # ------------------------------------------------------------------
    # SEKME 1: BEYANNAME ARA VE İŞLEMLER (GELEN / GİDEN KUTUSU)
    # ------------------------------------------------------------------
    def _build_onay_bekleyen_tab(self) -> QtWidgets.QWidget:
        page = QtWidgets.QWidget()
        vbox = QtWidgets.QVBoxLayout(page)
        vbox.setContentsMargins(12, 12, 12, 12)
        vbox.setSpacing(10)

        # GİB Klasik Arama Kriterleri Paneli (Real ebyn.gib.gov.tr Formu)
        grp_filtre = QtWidgets.QGroupBox("🔍 GİB e-Beyanname Sorgulama ve Arama Kriterleri")
        grp_filtre.setStyleSheet("""
            QGroupBox {
                background: #FDFBF7; border: 1px solid #CBD5E1; border-radius: 4px;
                margin-top: 10px; font-weight: bold; color: #8B0000; padding: 10px;
            }
            QGroupBox::title {
                subcontrol-origin: margin; left: 10px; padding: 0 4px;
            }
        """)
        gl = QtWidgets.QGridLayout(grp_filtre)
        gl.setContentsMargins(10, 12, 10, 8)
        gl.setSpacing(8)

        gl.addWidget(QtWidgets.QLabel("Vergi Kimlik No / TCKN:"), 0, 0)
        self.txt_filter_vkn = QtWidgets.QLineEdit()
        self.txt_filter_vkn.setPlaceholderText("Tümü veya VKN/TCKN giriniz...")
        gl.addWidget(self.txt_filter_vkn, 0, 1)

        gl.addWidget(QtWidgets.QLabel("Beyanname Türü:"), 0, 2)
        self.cmb_filter_tur = QtWidgets.QComboBox()
        self.cmb_filter_tur.addItem("TÜMÜ — (Tüm Beyanname Türleri)", "ALL")
        for tur in [
            "KDV1", "KDV2", "KDV4", "MUHSGK", "GECICI_GELIR", "GECICI_KURUM",
            "YILLIK_GELIR", "YILLIK_KURUMLAR", "BABS", "DAMGA", "OTV1", "OTV2",
            "OTV3", "OTV4", "KONAKLAMA", "TURIZM", "GEKAP"
        ]:
            self.cmb_filter_tur.addItem(tur, tur)
        self.cmb_filter_tur.currentIndexChanged.connect(self.refresh_all)
        gl.addWidget(self.cmb_filter_tur, 0, 3)

        gl.addWidget(QtWidgets.QLabel("Dönem (Yıl / Ay):"), 1, 0)
        donem_box = QtWidgets.QHBoxLayout()
        self.spn_filter_yil = QtWidgets.QSpinBox()
        self.spn_filter_yil.setRange(2020, 2030)
        self.spn_filter_yil.setValue(date.today().year)
        self.spn_filter_yil.valueChanged.connect(self.refresh_all)
        donem_box.addWidget(self.spn_filter_yil)

        self.cmb_filter_ay = QtWidgets.QComboBox()
        self.cmb_filter_ay.addItem("Tüm Aylar", 0)
        for m in range(1, 13):
            self.cmb_filter_ay.addItem(f"{m:02d}. Ay", m)
        self.cmb_filter_ay.currentIndexChanged.connect(self.refresh_all)
        donem_box.addWidget(self.cmb_filter_ay)
        gl.addLayout(donem_box, 1, 1)

        gl.addWidget(QtWidgets.QLabel("Durum:"), 1, 2)
        self.cmb_filter_durum = QtWidgets.QComboBox()
        self.cmb_filter_durum.addItem("TÜMÜ — (Onay Bekleyen, Onaylanan, Hatalı)", "ALL")
        self.cmb_filter_durum.addItem("⏳ Sadece Onay Bekleyenler", "BEKLEYEN")
        self.cmb_filter_durum.addItem("✔️ Sadece Onaylananlar (Tahakkuk Kesilen)", "ONAYLANDI")
        self.cmb_filter_durum.addItem("❌ Sadece Şematron Hatalı Paketler", "SEMATRON_HATALI")
        self.cmb_filter_durum.currentIndexChanged.connect(self.refresh_all)
        gl.addWidget(self.cmb_filter_durum, 1, 3)

        btn_row = QtWidgets.QHBoxLayout()
        btn_ara = QtWidgets.QPushButton("🔍 [F5] Listele / Sorgula")
        btn_ara.setStyleSheet("background: #8B0000; color: white; font-weight: bold; padding: 6px 16px; border-radius: 4px;")
        btn_ara.clicked.connect(self.refresh_all)
        btn_row.addWidget(btn_ara)

        btn_temizle = QtWidgets.QPushButton("🧹 Temizle")
        btn_temizle.clicked.connect(self._clear_filter)
        btn_row.addWidget(btn_temizle)
        gl.addLayout(btn_row, 1, 4)

        vbox.addWidget(grp_filtre)

        # Tablo
        self.tbl_onay_bekleyen = QtWidgets.QTableWidget(0, 9)
        self.tbl_onay_bekleyen.setHorizontalHeaderLabels([
            "ID", "Paket Adı", "Beyan Türü", "Dönem", "Durum", "Ödenecek Vergi", "Hata / Açıklama", "Beyanname", "Tahakkuk Fişi"
        ])
        self.tbl_onay_bekleyen.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_onay_bekleyen.setAlternatingRowColors(True)
        self.tbl_onay_bekleyen.verticalHeader().setDefaultSectionSize(28)
        self.tbl_onay_bekleyen.horizontalHeader().setStyleSheet(
            "QHeaderView::section { background: #800000; color: #FFFFFF; font-weight: bold; padding: 4px; border: 1px solid #5C0000; }"
        )
        self.tbl_onay_bekleyen.setColumnWidth(0, 45)
        self.tbl_onay_bekleyen.setColumnWidth(1, 160)
        self.tbl_onay_bekleyen.setColumnWidth(2, 90)
        self.tbl_onay_bekleyen.setColumnWidth(3, 85)
        self.tbl_onay_bekleyen.setColumnWidth(4, 120)
        self.tbl_onay_bekleyen.setColumnWidth(5, 120)
        self.tbl_onay_bekleyen.setColumnWidth(6, 220)
        self.tbl_onay_bekleyen.setColumnWidth(7, 100)
        self.tbl_onay_bekleyen.setColumnWidth(8, 120)
        self.tbl_onay_bekleyen.horizontalHeader().setStretchLastSection(True)
        self.tbl_onay_bekleyen.doubleClicked.connect(self._on_table_double_clicked)
        vbox.addWidget(self.tbl_onay_bekleyen, 1)

        # Onay Seçenekleri Barı (DZT, KSS, PŞN)
        opt_box = QtWidgets.QGroupBox("Özel Onay Seçenekleri (213 Sayılı VUK Hükümleri)")
        opt_box.setStyleSheet("font-weight: bold; color: #1E293B;")
        hl = QtWidgets.QHBoxLayout(opt_box)
        self.rb_normal = QtWidgets.QRadioButton("Kanuni Süresinde (Normal)")
        self.rb_normal.setChecked(True)
        self.rb_dzt = QtWidgets.QRadioButton("Düzeltme Beyannamesi (DZT)")
        self.rb_kss = QtWidgets.QRadioButton("Kanuni Süresinden Sonra (KSS)")
        self.rb_psn = QtWidgets.QRadioButton("Pişmanlık Talepli (PŞN - VUK 371)")
        hl.addWidget(self.rb_normal)
        hl.addWidget(self.rb_dzt)
        hl.addWidget(self.rb_kss)
        hl.addWidget(self.rb_psn)
        hl.addStretch(1)

        btn_onayla = QtWidgets.QPushButton("✅ [F2] Seçili Beyannameyi Onayla (e-İmza / Şifre)")
        btn_onayla.setStyleSheet("background: #166534; color: white; font-weight: bold; padding: 6px 14px; border-radius: 4px;")
        btn_onayla.clicked.connect(self._approve_selected)
        hl.addWidget(btn_onayla)

        btn_sil = QtWidgets.QPushButton("🗑️ Paketi İptal Et / Sil")
        btn_sil.setStyleSheet("background: #DC2626; color: white; padding: 6px 12px; border-radius: 4px;")
        btn_sil.clicked.connect(self._delete_selected)
        hl.addWidget(btn_sil)
        vbox.addWidget(opt_box)

        return page

    def _build_duyurular_tab(self) -> QtWidgets.QWidget:
        page = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(page)
        layout.setContentsMargins(15, 15, 15, 15)
        layout.setSpacing(10)

        lbl = QtWidgets.QLabel("<b>GİB e-Beyanname Portalı Güncel Duyurular ve Mesajlar:</b>")
        lbl.setStyleSheet("color: #8B0000; font-size: 13px; font-weight: bold;")
        layout.addWidget(lbl)

        tbl = QtWidgets.QTableWidget(4, 3)
        tbl.setHorizontalHeaderLabels(["Yayın Tarihi", "Duyuru Konusu", "Birim / Kaynak"])
        tbl.horizontalHeader().setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
        tbl.verticalHeader().setVisible(False)
        tbl.setAlternatingRowColors(True)

        duyurular = [
            ("08.11.2026", "2026/01 Dönemi KDV-1 ve MUHSGK Beyannameleri Verilme Süresi Hakkında VUK Sirküleri/168", "Gelir İdaresi Başkanlığı"),
            ("01.11.2026", "GİB Şematron v10.4 Güncellemesi ve Yeni Tevkifat Kodları Entegrasyonu", "Uygulama ve Veri Yönetimi Daire Bşk."),
            ("25.10.2026", "Geri Kazanım Katılım Payı (GEKAP) ve Konaklama Vergisi Beyan Sistemi Bakım Bildirimi", "Bilgi İşlem Daire Başkanlığı"),
            ("15.10.2026", "Elektronik İmza Kanunu Uyarınca Nitelikli Elektronik Sertifika (NES) Kullanım Zorunluluğu", "Mükellef Hizmetleri Daire Bşk."),
        ]
        for r, (t, b, k) in enumerate(duyurular):
            tbl.setItem(r, 0, QtWidgets.QTableWidgetItem(t))
            it_b = QtWidgets.QTableWidgetItem(b)
            it_b.setFont(QtGui.QFont("DejaVu Sans", 9, QtGui.QFont.Bold))
            tbl.setItem(r, 1, it_b)
            tbl.setItem(r, 2, QtWidgets.QTableWidgetItem(k))

        layout.addWidget(tbl, 1)
        return page

    def _clear_filter(self) -> None:
        self.txt_filter_vkn.clear()
        self.cmb_filter_tur.setCurrentIndex(0)
        self.cmb_filter_ay.setCurrentIndex(0)
        self.cmb_filter_durum.setCurrentIndex(0)
        self.refresh_all()

    def _on_table_double_clicked(self, idx: QtCore.QModelIndex) -> None:
        row = idx.row()
        col = idx.column()
        if col == 7:
            self._view_beyanname_row(row)
        elif col == 8:
            self._view_tahakkuk_row(row)


    # ------------------------------------------------------------------
    # SEKME 3: ONAYLANAN TAHAKKUK FİŞLERİ
    # ------------------------------------------------------------------
    def _build_onaylanan_tab(self) -> QtWidgets.QWidget:
        page = QtWidgets.QWidget()
        vbox = QtWidgets.QVBoxLayout(page)
        vbox.setContentsMargins(15, 15, 15, 15)
        vbox.setSpacing(10)

        vbox.addWidget(QtWidgets.QLabel("<b>GİB Onaylı Tahakkuk Fişleri ve Beyannameler Arşivi:</b>"))

        self.tbl_onaylanan = QtWidgets.QTableWidget(0, 8)
        self.tbl_onaylanan.setHorizontalHeaderLabels([
            "ID", "Tahakkuk No", "Beyan Türü", "Dönem", "Onay Türü", "Ödenecek Tutar", "Vade Tarihi", "Onay Zamanı"
        ])
        self.tbl_onaylanan.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_onaylanan.setAlternatingRowColors(True)
        self.tbl_onaylanan.horizontalHeader().setStretchLastSection(True)
        vbox.addWidget(self.tbl_onaylanan, 1)

        actions = QtWidgets.QHBoxLayout()
        btn_goruntule = QtWidgets.QPushButton("🖨️ Resmi GİB Tahakkuk Fişini Görüntüle / PDF (A4)")
        btn_goruntule.setStyleSheet("background: #003366; color: white; font-weight: bold; padding: 8px 14px; border-radius: 4px;")
        btn_goruntule.clicked.connect(self._view_tahakkuk)
        actions.addWidget(btn_goruntule)

        btn_csv = QtWidgets.QPushButton("📊 CSV Aktar")
        btn_csv.clicked.connect(lambda: export_table_to_csv(self, self.tbl_onaylanan, "gib_tahakkuk_listesi.csv"))
        actions.addWidget(btn_csv)
        actions.addStretch(1)
        vbox.addLayout(actions)

        return page

    # ------------------------------------------------------------------
    # İŞ AKIŞLARI VE MANTIKSAL METODLAR
    # ------------------------------------------------------------------
    def refresh_all(self) -> None:
        firma = self.manager.repo.get_firma(self.firma_id) or {}
        unvan = firma.get("unvan", "Mükellef")
        vkn = firma.get("vergi_no") or firma.get("tc_kimlik_no") or "-"
        vd = firma.get("vergi_dairesi") or "Vergi Dairesi"
        if hasattr(self, "lbl_ebyn_firma"):
            self.lbl_ebyn_firma.setText(f"Mükellef: {unvan} (VKN: {vkn}) | {vd} | e-İmza Hazır")

        paketler = self.manager.list_ebeyanname_paketler(self.firma_id)

        filter_tur = self.cmb_filter_tur.currentData() if hasattr(self, "cmb_filter_tur") else "ALL"
        filter_ay = self.cmb_filter_ay.currentData() if hasattr(self, "cmb_filter_ay") else 0
        filter_yil = self.spn_filter_yil.value() if hasattr(self, "spn_filter_yil") else date.today().year
        filter_durum = self.cmb_filter_durum.currentData() if hasattr(self, "cmb_filter_durum") else "ALL"
        filter_vkn = self.txt_filter_vkn.text().strip() if hasattr(self, "txt_filter_vkn") else ""

        # 1. Onay bekleyenler ve arama tablosu
        filtered_paketler = []
        for p in paketler:
            if filter_tur and filter_tur != "ALL" and p["beyan_turu"] != filter_tur:
                continue
            if filter_ay and filter_ay != 0 and p["donem_ay"] != filter_ay:
                continue
            if filter_durum == "BEKLEYEN" and p["durum"] not in ("ONAY_BEKLIYOR", "YUKLENDI"):
                continue
            elif filter_durum == "ONAYLANDI" and p["durum"] != "ONAYLANDI":
                continue
            elif filter_durum == "SEMATRON_HATALI" and p["durum"] != "SEMATRON_HATALI":
                continue
            filtered_paketler.append(p)

        self.tbl_onay_bekleyen.setRowCount(len(filtered_paketler))
        for r, p in enumerate(filtered_paketler):
            it_id = QtWidgets.QTableWidgetItem(str(p["id"]))
            it_ad = QtWidgets.QTableWidgetItem(p["paket_adi"])
            it_tur = QtWidgets.QTableWidgetItem(p["beyan_turu"])
            it_don = QtWidgets.QTableWidgetItem(f"{p['donem_yil']}/{p['donem_ay']:02d}")

            dur = p["durum"]
            it_dur = QtWidgets.QTableWidgetItem()
            if dur == "SEMATRON_HATALI":
                it_dur.setText("❌ Hatalı (Şematron)")
                it_dur.setForeground(QtGui.QBrush(QtGui.QColor("#DC2626")))
                it_dur.setBackground(QtGui.QBrush(QtGui.QColor("#FEF2F2")))
                it_dur.setFont(QtGui.QFont("DejaVu Sans", 9, QtGui.QFont.Bold))
            elif dur == "ONAYLANDI":
                it_dur.setText("✔️ Onaylandı")
                it_dur.setForeground(QtGui.QBrush(QtGui.QColor("#15803D")))
                it_dur.setBackground(QtGui.QBrush(QtGui.QColor("#F0FDF4")))
                it_dur.setFont(QtGui.QFont("DejaVu Sans", 9, QtGui.QFont.Bold))
            else:
                it_dur.setText("⏳ Onay Bekliyor")
                it_dur.setForeground(QtGui.QBrush(QtGui.QColor("#B45309")))
                it_dur.setBackground(QtGui.QBrush(QtGui.QColor("#FFFBEB")))
                it_dur.setFont(QtGui.QFont("DejaVu Sans", 9, QtGui.QFont.Bold))

            it_tut = QtWidgets.QTableWidgetItem(fmt_money(p["odenecek_vergi"]) + " TL")
            it_tut.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
            it_hat = QtWidgets.QTableWidgetItem(p.get("hata_mesaji") or "Paket geçerli. Onay bekliyor.")

            it_beyan = QtWidgets.QTableWidgetItem("📄 Beyanname")
            it_beyan.setForeground(QtGui.QBrush(QtGui.QColor("#1D4ED8")))
            it_beyan.setTextAlignment(QtCore.Qt.AlignCenter)

            it_thk = QtWidgets.QTableWidgetItem("🧾 Tahakkuk Fişi" if p.get("tahakkuk_no") else "-")
            if p.get("tahakkuk_no"):
                it_thk.setForeground(QtGui.QBrush(QtGui.QColor("#047857")))
                it_thk.setFont(QtGui.QFont("DejaVu Sans", 9, QtGui.QFont.Bold))
            it_thk.setTextAlignment(QtCore.Qt.AlignCenter)

            self.tbl_onay_bekleyen.setItem(r, 0, it_id)
            self.tbl_onay_bekleyen.setItem(r, 1, it_ad)
            self.tbl_onay_bekleyen.setItem(r, 2, it_tur)
            self.tbl_onay_bekleyen.setItem(r, 3, it_don)
            self.tbl_onay_bekleyen.setItem(r, 4, it_dur)
            self.tbl_onay_bekleyen.setItem(r, 5, it_tut)
            self.tbl_onay_bekleyen.setItem(r, 6, it_hat)
            self.tbl_onay_bekleyen.setItem(r, 7, it_beyan)
            self.tbl_onay_bekleyen.setItem(r, 8, it_thk)

        # 2. Onaylananlar
        onaylananlar = [p for p in paketler if p["durum"] == "ONAYLANDI"]
        self.tbl_onaylanan.setRowCount(len(onaylananlar))
        for r, p in enumerate(onaylananlar):
            it_id = QtWidgets.QTableWidgetItem(str(p["id"]))
            it_thk = QtWidgets.QTableWidgetItem(p["tahakkuk_no"])
            it_thk.setFont(QtGui.QFont("DejaVu Sans", 10, QtGui.QFont.Bold))
            it_tur = QtWidgets.QTableWidgetItem(p["beyan_turu"])
            it_don = QtWidgets.QTableWidgetItem(f"{p['donem_yil']}/{p['donem_ay']:02d}")
            it_onay = QtWidgets.QTableWidgetItem(p.get("onay_turu", "NORMAL"))
            it_tut = QtWidgets.QTableWidgetItem(fmt_money(p["toplam_tahakkuk"]) + " TL")
            it_tut.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
            it_vad = QtWidgets.QTableWidgetItem(p.get("vade_tarihi", ""))
            it_zam = QtWidgets.QTableWidgetItem(p.get("onay_zamani", ""))

            self.tbl_onaylanan.setItem(r, 0, it_id)
            self.tbl_onaylanan.setItem(r, 1, it_thk)
            self.tbl_onaylanan.setItem(r, 2, it_tur)
            self.tbl_onaylanan.setItem(r, 3, it_don)
            self.tbl_onaylanan.setItem(r, 4, it_onay)
            self.tbl_onaylanan.setItem(r, 5, it_tut)
            self.tbl_onaylanan.setItem(r, 6, it_vad)
            self.tbl_onaylanan.setItem(r, 7, it_zam)

    def _pull_from_zirve(self) -> None:
        """Zirve Pardus aktif firmasının son beyanname hesaplamasını forma doldurur."""
        firma = self.manager.repo.get_firma(self.firma_id)
        if not firma:
            return
        ay = date.today().month
        yil = date.today().year

        # KDV veya MUHSGK verisini kontrol et
        kdv_ozeti = self.manager.repo.get_kdv_ozet(self.firma_id)
        net_kdv = float(kdv_ozeti.get("odenecek_kdv", 14500.0))
        if net_kdv <= 0:
            net_kdv = 8900.0

        self.cmb_beyan_turu.setCurrentIndex(0)  # KDV1
        self.spn_ay.setValue(ay)
        self.spn_yil.setValue(yil)
        self.spn_vergi.setValue(net_kdv)

        QtWidgets.QMessageBox.information(
            self,
            "Zirve Entegrasyonu",
            f"'{firma.get('unvan')}' firmasının güncel hesaplanan KDV verileri başarıyla çekildi.\n"
            f"Ödenecek KDV Matrahı: {fmt_money(net_kdv)} TL",
        )

    def _upload_package(self, hatali: bool = False) -> None:
        firma = self.manager.repo.get_firma(self.firma_id) or {}
        tur_kodu = self.cmb_beyan_turu.currentText().split("—")[0].strip()
        ay = self.spn_ay.value()
        yil = self.spn_yil.value()
        vergi = self.spn_vergi.value()
        damga = self.spn_damga.value()
        kod = firma.get("kisa_kod", "FIRMA")
        paket_adi = f"{tur_kodu}_{kod}_{yil}{ay:02d}.zip"

        if hatali:
            hata_mesaji = (
                "ŞEMATRON DOĞRULAMA HATASI:\n"
                "- [Hata Kodu: 1042] Beyannamede 191 İndirilecek KDV satırı olmasına rağmen "
                "İndirimler Tablosunda detay matrah ayrımı girilmemiştir.\n"
                "- [Hata Kodu: 2005] VKN formatı veya mükellefiyet sicil türü uyumsuz."
            )
            self.manager.yukle_ebeyanname_paket(
                self.firma_id,
                paket_adi,
                ay,
                yil,
                tur_kodu,
                vergi,
                damga,
                sematron_hatasi_var_mi=True,
                hata_mesaji=hata_mesaji,
            )
            QtWidgets.QMessageBox.warning(
                self,
                "GİB Şematron Kontrol Hatası",
                f"Paket GİB Şematron kontrolünden geçemedi!\n\n{hata_mesaji}\n\n"
                "Paket 'SEMATRON_HATALI' olarak işaretlendi. Öğrencilerinizle birlikte hata raporunu inceleyebilirsiniz.",
            )
        else:
            self.manager.yukle_ebeyanname_paket(
                self.firma_id,
                paket_adi,
                ay,
                yil,
                tur_kodu,
                vergi,
                damga,
                sematron_hatasi_var_mi=False,
            )
            QtWidgets.QMessageBox.information(
                self,
                "Paket Başarıyla Gönderildi",
                f"'{paket_adi}' paketi GİB Şematron kontrolünü başarıyla geçti ve "
                "'Onay Bekleyenler' sekmesine aktarıldı.",
            )

        self.refresh_all()
        self.tabs.setCurrentIndex(1)  # Onay bekleyenlere geç

    def _approve_selected(self) -> None:
        row = self.tbl_onay_bekleyen.currentRow()
        if row < 0:
            QtWidgets.QMessageBox.warning(self, "Seçim Yapılmadı", "Lütfen onaylanacak beyanname paketini seçin.")
            return

        durum = self.tbl_onay_bekleyen.item(row, 4).text()
        if durum == "SEMATRON_HATALI":
            QtWidgets.QMessageBox.critical(
                self,
                "Hatalı Paket Onaylanamaz",
                "Şematron kontrolünden geçemeyen hatalı paketler GİB sisteminde onaylanamaz! "
                "Lütfen BDP veya Zirve üzerinden düzeltme yapıp yeniden yükleyin.",
            )
            return

        paket_id = int(self.tbl_onay_bekleyen.item(row, 0).text())
        onay_turu = "NORMAL"
        if self.rb_dzt.isChecked():
            onay_turu = "DZT"
        elif self.rb_kss.isChecked():
            onay_turu = "KSS"
        elif self.rb_psn.isChecked():
            onay_turu = "PSN"

        thk_no = self.manager.onayla_ebeyanname_paket(paket_id, onay_turu)
        QtWidgets.QMessageBox.information(
            self,
            "Beyanname Onaylandı",
            f"Beyanname başarıyla elektronik ortamda onaylanmıştır.\n\n"
            f"Tahakkuk Fiş No: {thk_no}\n"
            f"Onay Türü: {onay_turu}\n\n"
            "Tahakkuk fişi 'Tahakkuk Fişleri ve Beyannameler' sekmesine eklendi.",
        )
        self.refresh_all()
        self.tabs.setCurrentIndex(2)  # Onaylananlara geç

    def _delete_selected(self) -> None:
        row = self.tbl_onay_bekleyen.currentRow()
        if row < 0:
            return
        paket_id = int(self.tbl_onay_bekleyen.item(row, 0).text())
        if QtWidgets.QMessageBox.question(
            self,
            "Paket İptali",
            "Seçili beyanname paketini iptal etmek / sistemden silmek istediğinize emin misiniz?",
        ) == QtWidgets.QMessageBox.Yes:
            self.manager.sil_ebeyanname_paket(paket_id)
            self.refresh_all()

    def _view_tahakkuk(self) -> None:
        row = self.tbl_onaylanan.currentRow()
        if row < 0:
            QtWidgets.QMessageBox.warning(self, "Seçim Yapılmadı", "Lütfen görüntülenecek tahakkuk kaydını seçin.")
            return

        paket_id = int(self.tbl_onaylanan.item(row, 0).text())
        paketler = self.manager.list_ebeyanname_paketler(self.firma_id)
        paket = next((p for p in paketler if p["id"] == paket_id), None)
        if not paket:
            return

        firma = self.manager.repo.get_firma(self.firma_id) or {}
        html = generate_gib_tahakkuk_html(firma, paket)

        dlg = HtmlReportDialog(
            f"GİB Beyanname Tahakkuk Fişi ({paket.get('tahakkuk_no')})",
            html,
            default_pdf_name=f"gib_tahakkuk_{paket.get('tahakkuk_no')}.pdf",
            parent=self,
        )
        if QtWidgets.QApplication.platformName() != "offscreen":
            dlg.exec_()

    def _view_beyanname_row(self, row: int) -> None:
        if row < 0 or row >= self.tbl_onay_bekleyen.rowCount():
            return
        p_id = int(self.tbl_onay_bekleyen.item(row, 0).text())
        self._display_beyanname_dialog(p_id)

    def _view_tahakkuk_row(self, row: int) -> None:
        if row < 0 or row >= self.tbl_onay_bekleyen.rowCount():
            return
        p_id = int(self.tbl_onay_bekleyen.item(row, 0).text())
        self._display_tahakkuk_dialog(p_id)

    def _display_beyanname_dialog(self, paket_id: int) -> None:
        paketler = self.manager.list_ebeyanname_paketler(self.firma_id)
        paket = next((p for p in paketler if p["id"] == paket_id), None)
        if not paket:
            return
        firma = self.manager.repo.get_firma(self.firma_id) or {}
        html = generate_gib_beyanname_html(firma, paket)
        dlg = HtmlReportDialog(
            f"GİB Onaylı Beyanname ({paket.get('beyan_turu')})",
            html,
            default_pdf_name=f"gib_beyanname_{paket.get('beyan_turu')}_{paket.get('donem_yil')}.pdf",
            parent=self,
        )
        if QtWidgets.QApplication.platformName() != "offscreen":
            dlg.exec_()

    def _display_tahakkuk_dialog(self, paket_id: int) -> None:
        paketler = self.manager.list_ebeyanname_paketler(self.firma_id)
        paket = next((p for p in paketler if p["id"] == paket_id), None)
        if not paket:
            return
        if not paket.get("tahakkuk_no"):
            QtWidgets.QMessageBox.information(
                self,
                "Tahakkuk Henüz Oluşmadı",
                "Bu beyanname paketi henüz e-İmza ile onaylanmamıştır.\nLütfen önce 'Seçili Beyannameyi Onayla' butonunu kullanınız.",
            )
            return
        firma = self.manager.repo.get_firma(self.firma_id) or {}
        html = generate_gib_tahakkuk_html(firma, paket)
        dlg = HtmlReportDialog(
            f"GİB Beyanname Tahakkuk Fişi ({paket.get('tahakkuk_no')})",
            html,
            default_pdf_name=f"gib_tahakkuk_{paket.get('tahakkuk_no')}.pdf",
            parent=self,
        )
        if QtWidgets.QApplication.platformName() != "offscreen":
            dlg.exec_()

