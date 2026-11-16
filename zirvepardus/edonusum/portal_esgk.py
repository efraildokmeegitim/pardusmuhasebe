"""SGK İşveren Sistemi (e-Sigorta / sgk.gov.tr) Simülatörü.

Sigortalı İşe Giriş Bildirgesi (1 gün öncesi kuralı, ISCO-08 meslek kodu),
Sigortalı İşten Ayrılış Bildirgesi (10 gün kuralı, SGK çıkış kodları),
ve MUHSGK SGK Prim Tahakkuk Fişi ile Hizmet Listesi simülasyonunu yönetir.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any

from PyQt5 import QtCore, QtGui, QtWidgets

from zirvepardus.db.repository import fmt_money
from zirvepardus.edonusum.models import EDonusumManager
from zirvepardus.edonusum.styles import (
    PORTAL_COLORS,
    generate_sgk_ise_giris_html,
    generate_sgk_isten_ayrilis_html,
    generate_sgk_tahakkuk_html,
)
from zirvepardus.ui.widgets import HtmlReportDialog, export_table_to_csv


class EsgkPortalWidget(QtWidgets.QWidget):
    """SGK e-Sigorta İşveren Portalı tam simülasyonu."""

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

        # 1. SGK Resmi Mavi Banner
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
                background: #EDF5FA; color: #005696; font-weight: bold; font-size: 11.5px;
                padding: 8px 18px; border: 1px solid #BCE0FD; border-bottom: none;
                margin-right: 2px; border-top-left-radius: 4px; border-top-right-radius: 4px;
            }
            QTabBar::tab:hover {
                background: #DBEAFE; color: #1E40AF;
            }
            QTabBar::tab:selected {
                background: #005696; color: #FFFFFF; border-color: #005696;
            }
        """)

        self.tab_giris = self._build_ise_giris_tab()
        self.tab_cikis = self._build_isten_ayrilis_tab()
        self.tab_tahakkuk = self._build_muhsgk_tab()
        self.tab_arsiv = self._build_arsiv_tab()

        self.tabs.addTab(self.tab_giris, "👤 Sigortalı İşe Giriş Bildirgesi")
        self.tabs.addTab(self.tab_cikis, "🚪 Sigortalı İşten Ayrılış Bildirgesi")
        self.tabs.addTab(self.tab_tahakkuk, "📑 MUHSGK Prim Tahakkuku ve Hizmet Listesi")
        self.tabs.addTab(self.tab_arsiv, "🗄️ SGK Bildirgeleri Arşivi")
        vbox.addWidget(self.tabs, 1)

        self.refresh_all()

    def set_firma_id(self, firma_id: int) -> None:
        self.firma_id = firma_id
        self.refresh_all()

    def _build_header_banner(self) -> QtWidgets.QWidget:
        header = QtWidgets.QFrame()
        header.setStyleSheet("background: #003366; border-bottom: 3px solid #F59E0B; color: white;")
        layout = QtWidgets.QHBoxLayout(header)
        layout.setContentsMargins(15, 10, 15, 10)

        logo_lbl = QtWidgets.QLabel("🛡️")
        logo_lbl.setStyleSheet("font-size: 26px; padding: 2px;")
        layout.addWidget(logo_lbl)

        title_box = QtWidgets.QVBoxLayout()
        title_box.setSpacing(2)
        t1 = QtWidgets.QLabel("T.C. SOSYAL GÜVENLİK KURUMU BAŞKANLIĞI — SİGORTA PRİMLERİ GENEL MÜDÜRLÜĞÜ")
        t1.setStyleSheet("color: #FFFFFF; font-size: 13px; font-weight: bold; letter-spacing: 0.5px;")
        t2 = QtWidgets.QLabel("e-Sigorta İşveren Sistemi ve Sigortalı Tescil Portalı (uyg.sgk.gov.tr/IsverenSistemi)")
        t2.setStyleSheet("color: #FCD34D; font-size: 11px; font-weight: bold;")
        title_box.addWidget(t1)
        title_box.addWidget(t2)
        layout.addLayout(title_box, 1)

        user_box = QtWidgets.QVBoxLayout()
        user_box.setAlignment(QtCore.Qt.AlignRight)
        user_box.setSpacing(2)

        self.lbl_sgk_user = QtWidgets.QLabel("👤 e-Bildirge Yetkilisi: Ahmet Yılmaz (SMMM)")
        self.lbl_sgk_user.setStyleSheet("color: #FFFFFF; font-size: 11px; font-weight: bold;")
        self.lbl_sgk_sicil = QtWidgets.QLabel("İşyeri Sicil No: 2.6920.01.01.1234567.034.01-44.000")
        self.lbl_sgk_sicil.setStyleSheet("background: #002244; color: #93C5FD; padding: 3px 8px; border-radius: 3px; font-family: monospace; font-size: 11px;")

        user_box.addWidget(self.lbl_sgk_user)
        user_box.addWidget(self.lbl_sgk_sicil)
        layout.addLayout(user_box)

        return header

    # ------------------------------------------------------------------
    # SEKME 1: SİGORTALI İŞE GİRİŞ BİLDİRGESİ
    # ------------------------------------------------------------------
    def _build_ise_giris_tab(self) -> QtWidgets.QWidget:
        page = QtWidgets.QWidget()
        vbox = QtWidgets.QVBoxLayout(page)
        vbox.setContentsMargins(15, 15, 15, 15)
        vbox.setSpacing(12)

        info = QtWidgets.QLabel(
            "ℹ️ <b>Mevzuat Uyarısı (5510 S.K. 8. Md):</b> İşe giriş bildirgesi, sigortalının çalışmaya başlayacağı tarihten "
            "<b>en geç 1 gün önce</b> verilmek zorundadır. (İnşaat, balıkçılık, tarım ve ilk defa tescil edilen işyerlerinde aynı gün verilebilir). "
            "Süresinden sonra verilmesi halinde <b>1 brüt asgari ücret tutarında İPC</b> (İdari Para Cezası) uygulanır."
        )
        info.setWordWrap(True)
        info.setStyleSheet("background: #E3F2FD; border: 1px solid #BBDEFB; padding: 8px 12px; border-radius: 4px; color: #0D47A1;")
        vbox.addWidget(info)

        grp = QtWidgets.QGroupBox("Yeni Sigortalı İşe Giriş Bildirgesi Girişi")
        form = QtWidgets.QFormLayout(grp)
        form.setSpacing(8)

        # Zirve Personel Çekme
        hl_zirve = QtWidgets.QHBoxLayout()
        self.cmb_zirve_personel = QtWidgets.QComboBox()
        btn_personel_doldur = QtWidgets.QPushButton("⚡ Zirve Personel Kartından Doldur")
        btn_personel_doldur.clicked.connect(self._fill_from_zirve_personel)
        hl_zirve.addWidget(self.cmb_zirve_personel, 1)
        hl_zirve.addWidget(btn_personel_doldur)
        form.addRow("Zirve Personel Seçimi:", hl_zirve)

        self.txt_giris_tc = QtWidgets.QLineEdit("12345678901")
        self.txt_giris_ad = QtWidgets.QLineEdit("Ahmet Yılmaz")
        form.addRow("T.C. Kimlik Numarası:", self.txt_giris_tc)
        form.addRow("Sigortalının Adı Soyadı:", self.txt_giris_ad)

        # İşe başlama tarihi (Varsayılan yarın - mevzuata uygun)
        yarin = (date.today() + timedelta(days=1)).strftime("%Y-%m-%d")
        self.txt_giris_tarih = QtWidgets.QLineEdit(yarin)
        form.addRow("İşe Başlama Tarihi (YYYY-AA-GG):", self.txt_giris_tarih)

        self.cmb_sigorta_kolu = QtWidgets.QComboBox()
        self.cmb_sigorta_kolu.addItems([
            "01-Tüm Sigorta Kolları (Zorunlu)",
            "07-Çırak ve Stajyer Öğrenciler",
            "19-Sosyal Güvenlik Destek Primi (Emekli Çalışanlar)",
            "20-Yabancı Uyruklu Sigortalılar",
        ])
        form.addRow("Sigortalılık Türü / Kolu:", self.cmb_sigorta_kolu)

        self.cmb_meslek = QtWidgets.QComboBox()
        self.cmb_meslek.addItems([
            "4311.01 — Muhasebeci / Muhasebe Meslek Elemanı",
            "3313.02 — Muhasebe ve Finansman Uzmanı",
            "2411.02 — Mali Müşavir (SMMM)",
            "5223.14 — Kasiyer / Tezgahtar",
            "8322.01 — Sevkiyat / Kargo Şoförü",
            "7231.01 — Makine Bakım ve Onarım Ustası",
        ])
        form.addRow("Meslek Kodu (ISCO-08):", self.cmb_meslek)

        self.spn_giris_ucret = QtWidgets.QDoubleSpinBox()
        self.spn_giris_ucret.setRange(0.0, 9999999.0)
        self.spn_giris_ucret.setValue(26005.50)  # 2026 Brüt Asgari Ücret Tahmini
        self.spn_giris_ucret.setSuffix(" TL")
        form.addRow("İlk Girişteki Brüt Ücret:", self.spn_giris_ucret)

        vbox.addWidget(grp)

        btns = QtWidgets.QHBoxLayout()
        btn_giris_onayla = QtWidgets.QPushButton("✅ Sigortalı İşe Giriş Bildirgesini Onayla ve Barkod Üret")
        btn_giris_onayla.setStyleSheet("background: #005696; color: white; font-weight: bold; padding: 8px 16px; border-radius: 4px;")
        btn_giris_onayla.clicked.connect(self._submit_ise_giris)
        btns.addWidget(btn_giris_onayla)
        btns.addStretch(1)
        vbox.addLayout(btns)

        vbox.addStretch(1)
        return page

    # ------------------------------------------------------------------
    # SEKME 2: SİGORTALI İŞTEN AYRILIŞ BİLDİRGESİ
    # ------------------------------------------------------------------
    def _build_isten_ayrilis_tab(self) -> QtWidgets.QWidget:
        page = QtWidgets.QWidget()
        vbox = QtWidgets.QVBoxLayout(page)
        vbox.setContentsMargins(15, 15, 15, 15)
        vbox.setSpacing(12)

        info = QtWidgets.QLabel(
            "ℹ️ <b>Mevzuat Uyarısı (5510 S.K. 9. Md):</b> İşten ayrılış bildirgesi, sigortalılığın sona erdiği "
            "tarihi takip eden <b>en geç 10 gün içinde</b> Kuruma verilmek zorundadır. "
            "Çıkış kodu (Örn: 04, 05, 29) kıdem ve ihbar tazminatı ile işsizlik ödeneği hakkını doğrudan belirler."
        )
        info.setWordWrap(True)
        info.setStyleSheet("background: #FFEBEE; border: 1px solid #FFCDD2; padding: 8px 12px; border-radius: 4px; color: #C62828;")
        vbox.addWidget(info)

        grp = QtWidgets.QGroupBox("Sigortalı İşten Ayrılış Bildirgesi Girişi")
        form = QtWidgets.QFormLayout(grp)
        form.setSpacing(8)

        self.txt_cikis_tc = QtWidgets.QLineEdit("12345678901")
        self.txt_cikis_ad = QtWidgets.QLineEdit("Mehmet Demir")
        form.addRow("T.C. Kimlik No:", self.txt_cikis_tc)
        form.addRow("Sigortalının Adı Soyadı:", self.txt_cikis_ad)

        bugun = date.today().strftime("%Y-%m-%d")
        self.txt_cikis_tarih = QtWidgets.QLineEdit(bugun)
        form.addRow("İşten Ayrılış Tarihi (YYYY-AA-GG):", self.txt_cikis_tarih)

        self.cmb_cikis_kodu = QtWidgets.QComboBox()
        self.cmb_cikis_kodu.addItems([
            "04 — Belirsiz süreli iş sözleşmesinin işveren tarafından haklı sebep bildirilmeden feshi (Kıdem+İhbar+İşsizlik)",
            "05 — Belirli süreli iş sözleşmesinin sona ermesi",
            "03 — Belirsiz süreli iş sözleşmesinin işçi tarafından feshi (İstifa)",
            "14 — Emeklilik (Yaşlılık) veya toptan ödeme nedeniyle",
            "29 — İşveren tarafından işçinin ahlak ve iyi niyet kurallarına aykırı davranışı (Tazminatsız Fesih)",
            "36 — KHK ile işyerinin kapatılması / Tasfiye",
        ])
        form.addRow("SGK İşten Ayrılış Nedeni Kodu:", self.cmb_cikis_kodu)

        self.cmb_eksik_gun = QtWidgets.QComboBox()
        self.cmb_eksik_gun.addItems([
            "0 — Eksik Gün Yok",
            "01 — İstirahat (Rapor)",
            "03 — Disiplin Cezası",
            "05 — Gözaltına Alınma",
            "12 — Birden Fazla Neden",
            "21 — Diğer Ücretsiz İzin",
        ])
        form.addRow("Son Ay Eksik Gün Nedeni:", self.cmb_eksik_gun)

        vbox.addWidget(grp)

        btns = QtWidgets.QHBoxLayout()
        btn_cikis_onayla = QtWidgets.QPushButton("✅ Sigortalı İşten Ayrılış Bildirgesini Onayla")
        btn_cikis_onayla.setStyleSheet("background: #C62828; color: white; font-weight: bold; padding: 8px 16px; border-radius: 4px;")
        btn_cikis_onayla.clicked.connect(self._submit_isten_ayrilis)
        btns.addWidget(btn_cikis_onayla)
        btns.addStretch(1)
        vbox.addLayout(btns)

        vbox.addStretch(1)
        return page

    # ------------------------------------------------------------------
    # SEKME 3: MUHSGK PRIM TAHAKKUKU VE HİZMET LİSTESİ
    # ------------------------------------------------------------------
    def _build_muhsgk_tab(self) -> QtWidgets.QWidget:
        page = QtWidgets.QWidget()
        vbox = QtWidgets.QVBoxLayout(page)
        vbox.setContentsMargins(15, 15, 15, 15)
        vbox.setSpacing(10)

        top = QtWidgets.QHBoxLayout()
        btn_hesapla = QtWidgets.QPushButton("⚡ Zirve Personel Bordrolarından MUHSGK Tahakkuku Hesapla")
        btn_hesapla.setStyleSheet("background: #003366; color: white; font-weight: bold; padding: 8px 14px; border-radius: 4px;")
        btn_hesapla.clicked.connect(self._calculate_muhsgk_from_zirve)
        top.addWidget(btn_hesapla)

        btn_view_thk = QtWidgets.QPushButton("📄 Resmi SGK Prim Tahakkuk Fişini Aç (A4 / Barkodlu)")
        btn_view_thk.setStyleSheet("background: #059669; color: white; font-weight: bold; padding: 8px 14px; border-radius: 4px;")
        btn_view_thk.clicked.connect(self._view_selected_muhsgk)
        top.addWidget(btn_view_thk)

        top.addStretch(1)
        vbox.addLayout(top)

        self.tbl_muhsgk = QtWidgets.QTableWidget(0, 9)
        self.tbl_muhsgk.setHorizontalHeaderLabels([
            "ID", "Dönem", "Kişi Sayısı", "PEK Matrahı", "İşçi Payı (%14)", "İşveren Payı (%20.5)",
            "5510 Teşviki (%5)", "Net Ödenecek SGK", "Tahakkuk Fiş No"
        ])
        self.tbl_muhsgk.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_muhsgk.setAlternatingRowColors(True)
        self.tbl_muhsgk.horizontalHeader().setStretchLastSection(True)
        self.tbl_muhsgk.cellDoubleClicked.connect(lambda r, c: self._view_selected_muhsgk())
        vbox.addWidget(self.tbl_muhsgk, 1)

        return page

    # ------------------------------------------------------------------
    # SEKME 4: BİLDİRGELER ARŞİVİ
    # ------------------------------------------------------------------
    def _build_arsiv_tab(self) -> QtWidgets.QWidget:
        page = QtWidgets.QWidget()
        vbox = QtWidgets.QVBoxLayout(page)
        vbox.setContentsMargins(15, 15, 15, 15)
        vbox.setSpacing(10)

        vbox.addWidget(QtWidgets.QLabel("<b>Onaylı SGK İşe Giriş ve İşten Ayrılış Bildirgeleri Arşivi:</b> (Çift tıklayarak açabilirsiniz)"))

        self.tbl_arsiv = QtWidgets.QTableWidget(0, 7)
        self.tbl_arsiv.setHorizontalHeaderLabels([
            "ID", "İşlem Türü", "TC Kimlik No", "Adı Soyadı", "İşlem Tarihi", "Meslek / Çıkış Kodu", "Barkod No"
        ])
        self.tbl_arsiv.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_arsiv.setAlternatingRowColors(True)
        self.tbl_arsiv.horizontalHeader().setStretchLastSection(True)
        self.tbl_arsiv.cellDoubleClicked.connect(lambda r, c: self._print_selected_bildirge())
        vbox.addWidget(self.tbl_arsiv, 1)

        actions = QtWidgets.QHBoxLayout()
        btn_yazdir = QtWidgets.QPushButton("🖨️ Resmi SGK Bildirgesini Aç / PDF (Barkodlu A4)")
        btn_yazdir.setStyleSheet("background: #003366; color: white; font-weight: bold; padding: 8px 16px; border-radius: 4px;")
        btn_yazdir.clicked.connect(self._print_selected_bildirge)
        actions.addWidget(btn_yazdir)

        btn_csv = QtWidgets.QPushButton("📊 CSV Aktar")
        btn_csv.clicked.connect(lambda: export_table_to_csv(self, self.tbl_arsiv, "sgk_bildirgeler.csv"))
        actions.addWidget(btn_csv)
        actions.addStretch(1)
        vbox.addLayout(actions)

        return page

    # ------------------------------------------------------------------
    # VERİ İŞLEMLERİ
    # ------------------------------------------------------------------
    def refresh_all(self) -> None:
        firma = self.manager.repo.get_firma(self.firma_id)
        if not firma:
            return

        unvan = firma.get("unvan", "İşveren")
        sicil = firma.get("sgk_sicil_no") or "2.6920.01.01.1234567.034.01-44.000"
        yetkili = firma.get("yetkili") or "Ahmet Yılmaz (SMMM)"

        if hasattr(self, "lbl_sgk_sicil"):
            self.lbl_sgk_sicil.setText(f"İşyeri Sicil: {sicil}")
        if hasattr(self, "lbl_sgk_user"):
            self.lbl_sgk_user.setText(f"👤 {unvan} | Yetkili: {yetkili}")

        # 1. Zirve personellerini doldur
        personeller = self.manager.repo.list_personeller(self.firma_id)
        self.cmb_zirve_personel.clear()
        for p in personeller:
            tc_val = p.get("tc_no") or p.get("tc_kimlik_no") or ""
            self.cmb_zirve_personel.addItem(f"{p['ad_soyad']} ({tc_val})", p["id"])

        # 2. Bildirgeler arşivini doldur
        kayitlar = self.manager.list_esgk_kayitlar(self.firma_id)
        self.tbl_arsiv.setRowCount(len(kayitlar))
        for r, k in enumerate(kayitlar):
            it_id = QtWidgets.QTableWidgetItem(str(k["id"]))
            tur_ad = "🟢 İŞE GİRİŞ" if k["islem_turu"] == "ISE_GIRIS" else "🔴 İŞTEN AYRILIŞ"
            it_tur = QtWidgets.QTableWidgetItem(tur_ad)
            it_tc = QtWidgets.QTableWidgetItem(k["tc_kimlik_no"])
            it_ad = QtWidgets.QTableWidgetItem(k["ad_soyad"])
            it_tar = QtWidgets.QTableWidgetItem(k["islem_tarihi"])
            kod = k["meslek_kodu"] if k["islem_turu"] == "ISE_GIRIS" else k.get("cikis_nedeni_kodu", "")
            it_kod = QtWidgets.QTableWidgetItem(str(kod))
            it_bar = QtWidgets.QTableWidgetItem(k["barkod"])

            self.tbl_arsiv.setItem(r, 0, it_id)
            self.tbl_arsiv.setItem(r, 1, it_tur)
            self.tbl_arsiv.setItem(r, 2, it_tc)
            self.tbl_arsiv.setItem(r, 3, it_ad)
            self.tbl_arsiv.setItem(r, 4, it_tar)
            self.tbl_arsiv.setItem(r, 5, it_kod)
            self.tbl_arsiv.setItem(r, 6, it_bar)

        # 3. MUHSGK tahakkuklarını doldur
        thk_list = self.manager.list_esgk_muhsgk_tahakkuklar(self.firma_id)
        self.tbl_muhsgk.setRowCount(len(thk_list))
        for r, t in enumerate(thk_list):
            it_id = QtWidgets.QTableWidgetItem(str(t["id"]))
            it_don = QtWidgets.QTableWidgetItem(f"{t['donem_yil']}/{t['donem_ay']:02d}")
            it_say = QtWidgets.QTableWidgetItem(str(t["toplam_sigortali_sayisi"]))
            it_say.setTextAlignment(QtCore.Qt.AlignCenter)
            it_pek = QtWidgets.QTableWidgetItem(fmt_money(t["pek_tutari"]))
            it_pek.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
            it_isc = QtWidgets.QTableWidgetItem(fmt_money(t["sgk_isci_payi"]))
            it_isc.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
            it_isv = QtWidgets.QTableWidgetItem(fmt_money(t["sgk_isveren_payi"]))
            it_isv.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
            it_tes = QtWidgets.QTableWidgetItem(fmt_money(t["hazine_indirimi_5510"]))
            it_tes.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
            it_net = QtWidgets.QTableWidgetItem(fmt_money(t["net_odenecek_sgk"]))
            it_net.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
            it_fis = QtWidgets.QTableWidgetItem(t["tahakkuk_fis_no"])

            self.tbl_muhsgk.setItem(r, 0, it_id)
            self.tbl_muhsgk.setItem(r, 1, it_don)
            self.tbl_muhsgk.setItem(r, 2, it_say)
            self.tbl_muhsgk.setItem(r, 3, it_pek)
            self.tbl_muhsgk.setItem(r, 4, it_isc)
            self.tbl_muhsgk.setItem(r, 5, it_isv)
            self.tbl_muhsgk.setItem(r, 6, it_tes)
            self.tbl_muhsgk.setItem(r, 7, it_net)
            self.tbl_muhsgk.setItem(r, 8, it_fis)

    def _fill_from_zirve_personel(self) -> None:
        p_id = self.cmb_zirve_personel.currentData()
        if not p_id:
            return
        personeller = self.manager.repo.list_personeller(self.firma_id)
        p = next((x for x in personeller if x["id"] == p_id), None)
        if not p:
            return
        tc_val = p.get("tc_no") or p.get("tc_kimlik_no") or ""
        self.txt_giris_tc.setText(tc_val)
        self.txt_giris_ad.setText(p.get("ad_soyad", ""))
        giris_tar = p.get("ise_giris_tarihi") or (date.today() + timedelta(days=1)).strftime("%Y-%m-%d")
        self.txt_giris_tarih.setText(giris_tar)
        self.spn_giris_ucret.setValue(float(p.get("brut_ucret", 26005.50)))

    def _submit_ise_giris(self) -> None:
        tc = self.txt_giris_tc.text().strip()
        ad = self.txt_giris_ad.text().strip()
        tar = self.txt_giris_tarih.text().strip()
        ucret = self.spn_giris_ucret.value()
        kol = self.cmb_sigorta_kolu.currentText()
        meslek_text = self.cmb_meslek.currentText()
        meslek_kodu = meslek_text.split("—")[0].strip()
        meslek_adi = meslek_text.split("—")[1].strip() if "—" in meslek_text else "Personel"

        # 1 Gün öncesi kontrolü simülasyonu
        try:
            giris_d = datetime.strptime(tar, "%Y-%m-%d").date()
            if giris_d <= date.today():
                QtWidgets.QMessageBox.warning(
                    self,
                    "Mevzuat Hatırlatması (5510 S.K.)",
                    "⚠️ DİKKAT: İşe başlama tarihi bugün veya geçmiş bir tarih olarak seçildi!\n\n"
                    "5510 sayılı Kanunun 8 inci maddesi uyarınca işe giriş bildirgesi çalışmaya başlamadan "
                    "en geç 1 gün önce elektronik ortamda Kuruma verilmelidir.\n"
                    "Eğitim amacıyla bildirge onaylanmıştır ancak gerçek hayatta 1 asgari ücret tutarında İPC uygulanır.",
                )
        except Exception:
            pass

        k_id = self.manager.kaydet_esgk_bildirge(
            firma_id=self.firma_id,
            islem_turu="ISE_GIRIS",
            tc_kimlik_no=tc,
            ad_soyad=ad,
            islem_tarihi=tar,
            sigorta_kolu=kol,
            meslek_kodu=meslek_kodu,
            meslek_adi=meslek_adi,
            ucret=ucret,
        )

        QtWidgets.QMessageBox.information(
            self,
            "SGK İşe Giriş Bildirgesi Onaylandı",
            f"Sigortalı {ad} için Sigortalı İşe Giriş Bildirgesi elektronik ortamda Kuruma teslim edilmiştir.\n\n"
            f"Belge 'SGK Bildirgeleri Arşivi' sekmesine kaydedildi.",
        )
        self.refresh_all()
        self.tabs.setCurrentIndex(3)

    def _submit_isten_ayrilis(self) -> None:
        tc = self.txt_cikis_tc.text().strip()
        ad = self.txt_cikis_ad.text().strip()
        tar = self.txt_cikis_tarih.text().strip()
        cikis_text = self.cmb_cikis_kodu.currentText()
        cikis_kodu = cikis_text.split("—")[0].strip()
        cikis_ad = cikis_text.split("—")[1].strip() if "—" in cikis_text else ""
        eksik = self.cmb_eksik_gun.currentText()

        self.manager.kaydet_esgk_bildirge(
            firma_id=self.firma_id,
            islem_turu="ISTEN_AYRILIS",
            tc_kimlik_no=tc,
            ad_soyad=ad,
            islem_tarihi=tar,
            cikis_nedeni_kodu=cikis_kodu,
            cikis_nedeni_aciklama=cikis_ad,
            eksik_gun_nedeni=eksik,
        )

        QtWidgets.QMessageBox.information(
            self,
            "SGK İşten Ayrılış Bildirgesi Onaylandı",
            f"Sigortalı {ad} için İşten Ayrılış Bildirgesi (Kod: {cikis_kodu}) elektronik ortamda onaylanmıştır.\n\n"
            f"Barkodlu resmi belge 'SGK Bildirgeleri Arşivi' sekmesine eklendi.",
        )
        self.refresh_all()
        self.tabs.setCurrentIndex(3)

    def _calculate_muhsgk_from_zirve(self) -> None:
        personeller = self.manager.repo.list_personeller(self.firma_id)
        if not personeller:
            QtWidgets.QMessageBox.warning(self, "Personel Yok", "Aktif firmada kayıtlı personel bulunamadı.")
            return

        toplam_brut = sum(float(p.get("brut_ucret", 26005.50)) for p in personeller)
        ay = date.today().month
        yil = date.today().year

        self.manager.olustur_esgk_muhsgk_tahakkuk(
            firma_id=self.firma_id,
            donem_ay=ay,
            donem_yil=yil,
            sigortali_sayisi=len(personeller),
            pek_tutari=toplam_brut,
        )

        QtWidgets.QMessageBox.information(
            self,
            "MUHSGK Tahakkuku Oluşturuldu",
            f"{len(personeller)} personelin toplam {fmt_money(toplam_brut)} TL PEK matrahı üzerinden "
            f"%5 Hazine teşvik indirimi uygulanarak SGK Tahakkuk Fişi üretilmiştir.",
        )
        self.refresh_all()

    def _print_selected_bildirge(self) -> None:
        row = self.tbl_arsiv.currentRow()
        if row < 0:
            QtWidgets.QMessageBox.warning(self, "Seçim Yapılmadı", "Lütfen yazdırılacak bildirgeyi seçin.")
            return

        k_id = int(self.tbl_arsiv.item(row, 0).text())
        kayitlar = self.manager.list_esgk_kayitlar(self.firma_id)
        kayit = next((x for x in kayitlar if x["id"] == k_id), None)
        if not kayit:
            return

        firma = self.manager.repo.get_firma(self.firma_id) or {}
        if kayit["islem_turu"] == "ISE_GIRIS":
            html = generate_sgk_ise_giris_html(firma, kayit)
            baslik = f"SGK Sigortalı İşe Giriş Bildirgesi — {kayit['ad_soyad']}"
        else:
            html = generate_sgk_isten_ayrilis_html(firma, kayit)
            baslik = f"SGK Sigortalı İşten Ayrılış Bildirgesi — {kayit['ad_soyad']}"

        dlg = HtmlReportDialog(
            baslik,
            html,
            default_pdf_name=f"sgk_bildirge_{kayit.get('barkod')}.pdf",
            parent=self,
        )
        if QtWidgets.QApplication.platformName() != "offscreen":
            dlg.exec_()

    def _view_selected_muhsgk(self) -> None:
        row = self.tbl_muhsgk.currentRow()
        if row < 0:
            if self.tbl_muhsgk.rowCount() > 0:
                row = 0
            else:
                QtWidgets.QMessageBox.warning(self, "Kayıt Yok", "Görüntülenecek SGK MUHSGK Tahakkuku bulunmamaktadır.")
                return

        thk_id = int(self.tbl_muhsgk.item(row, 0).text())
        thk_list = self.manager.list_esgk_muhsgk_tahakkuklar(self.firma_id)
        thk = next((x for x in thk_list if x["id"] == thk_id), None)
        if not thk:
            return

        firma = self.manager.repo.get_firma(self.firma_id) or {}
        html = generate_sgk_tahakkuk_html(firma, thk)
        donem = f"{thk.get('donem_yil')}-{thk.get('donem_ay'):02d}"
        dlg = HtmlReportDialog(
            f"Resmi SGK Prim Tahakkuk Fişi — Dönem: {donem}",
            html,
            default_pdf_name=f"sgk_tahakkuk_{donem}_{firma.get('kisa_kod')}.pdf",
            parent=self,
        )
        if QtWidgets.QApplication.platformName() != "offscreen":
            dlg.exec_()
