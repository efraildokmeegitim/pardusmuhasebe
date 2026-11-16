"""GİB Dijital Vergi Dairesi / İnteraktif Vergi Dairesi (dijital.gib.gov.tr) Simülatörü.

e-Tebligat sistemi (5 günlük yasal tebliğ süresi simülasyonu), Vergi Borcu Sorgulama ve
Sanal POS ile ödeme, Barkodlu Vergi Levhası oluşturma ve mükellef dilekçeleri yönetimini simüle eder.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from PyQt5 import QtCore, QtGui, QtWidgets

from zirvepardus.db.repository import fmt_money
from zirvepardus.edonusum.models import EDonusumManager
from zirvepardus.edonusum.styles import PORTAL_COLORS, generate_gib_vergi_levhasi_html
from zirvepardus.ui.widgets import HtmlReportDialog, export_table_to_csv


class DijitalVergiDairesiWidget(QtWidgets.QWidget):
    """GİB Dijital Vergi Dairesi (ivd.gib.gov.tr) tam simülasyonu."""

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

        # 1. Kırmızı-Beyaz Modern Banner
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
                background: #F1F5F9; color: #1E293B; font-weight: bold; font-size: 11.5px;
                padding: 8px 16px; border: 1px solid #CBD5E1; border-bottom: none;
                margin-right: 2px; border-top-left-radius: 4px; border-top-right-radius: 4px;
            }
            QTabBar::tab:hover {
                background: #FEE2E2; color: #B71C1C;
            }
            QTabBar::tab:selected {
                background: #0F294A; color: #FFFFFF; border-color: #0F294A;
            }
        """)

        self.tab_anasayfa = self._build_anasayfa_tab()
        self.tab_tebligat = self._build_tebligat_tab()
        self.tab_borclar = self._build_borclar_tab()
        self.tab_levha = self._build_vergi_levhasi_tab()
        self.tab_dilekce = self._build_dilekce_tab()

        self.tabs.addTab(self.tab_anasayfa, "🏠 Ana Sayfa (Özet Gösterge)")
        self.tabs.addTab(self.tab_tebligat, "📬 e-Tebligatlarım")
        self.tabs.addTab(self.tab_borclar, "💳 Borç Bilgileri ve Ödeme")
        self.tabs.addTab(self.tab_levha, "🏢 Barkodlu Vergi Levhası")
        self.tabs.addTab(self.tab_dilekce, "📝 Dilekçelerim ve Taleplerim")
        vbox.addWidget(self.tabs, 1)

        self.refresh_all()

    def set_firma_id(self, firma_id: int) -> None:
        self.firma_id = firma_id
        self.refresh_all()

    def _build_header_banner(self) -> QtWidgets.QWidget:
        header = QtWidgets.QFrame()
        header.setStyleSheet("background: #0F294A; border-bottom: 3px solid #E30613; color: white;")
        layout = QtWidgets.QHBoxLayout(header)
        layout.setContentsMargins(15, 8, 15, 8)

        logo_lbl = QtWidgets.QLabel("🔴")
        logo_lbl.setStyleSheet("font-size: 24px; margin-right: 4px;")
        layout.addWidget(logo_lbl)

        title_box = QtWidgets.QVBoxLayout()
        title_box.setSpacing(2)
        t1 = QtWidgets.QLabel("T.C. HAZİNE VE MALİYE BAKANLIĞI — GELİR İDARESİ BAŞKANLIĞI")
        t1.setStyleSheet("color: #FFFFFF; font-size: 13px; font-weight: bold; letter-spacing: 0.5px;")
        t2 = QtWidgets.QLabel("DİJİTAL VERGİ DAİRESİ (dijital.gib.gov.tr)")
        t2.setStyleSheet("color: #F87171; font-size: 11px; font-weight: bold;")
        title_box.addWidget(t1)
        title_box.addWidget(t2)
        layout.addLayout(title_box, 1)

        user_box = QtWidgets.QVBoxLayout()
        user_box.setAlignment(QtCore.Qt.AlignRight)
        user_box.setSpacing(2)

        self.lbl_dvd_user = QtWidgets.QLabel("👤 Mükellef Portalı Aktif")
        self.lbl_dvd_user.setStyleSheet("color: #FFFFFF; font-size: 11px; font-weight: bold;")
        self.lbl_dvd_vd = QtWidgets.QLabel("Kızılbey Vergi Dairesi | Güvenli Oturum")
        self.lbl_dvd_vd.setStyleSheet("color: #CBD5E1; font-size: 10px;")

        user_box.addWidget(self.lbl_dvd_user)
        user_box.addWidget(self.lbl_dvd_vd)
        layout.addLayout(user_box)

        return header

    def _build_anasayfa_tab(self) -> QtWidgets.QWidget:
        page = QtWidgets.QWidget()
        vbox = QtWidgets.QVBoxLayout(page)
        vbox.setContentsMargins(15, 15, 15, 15)
        vbox.setSpacing(14)

        # Bilgilendirme başlığı
        info_lbl = QtWidgets.QLabel("<b>Dijital Vergi Dairesi Mükellef Özet Gösterge Paneli</b>")
        info_lbl.setStyleSheet("font-size: 13px; color: #0F294A;")
        vbox.addWidget(info_lbl)

        # 4 Büyük KPI Kartı (dijital.gib.gov.tr tarzı)
        cards_layout = QtWidgets.QHBoxLayout()
        cards_layout.setSpacing(12)

        # Kart 1: Vadesi Geçmiş Borç
        self.card_gecmis = self._create_kpi_card("Vadesi Geçmiş Borç", "0,00 TL", "Tebliğ Edilen / Takipte Borç Yoktur", "#16A34A")
        cards_layout.addWidget(self.card_gecmis)

        # Kart 2: Vadesi Gelmemiş Güncel Borç
        self.card_guncel = self._create_kpi_card("Vadesi Gelmemiş Borç", "3.820,50 TL", "Güncel Beyanname Tahakkukları", "#2563EB")
        cards_layout.addWidget(self.card_guncel)

        # Kart 3: Okunmamış e-Tebligatlar
        self.card_tebligat = self._create_kpi_card("Okunmamış e-Tebligat", "1 Adet", "Yasal Tebliğ Süresi İşlemektedir", "#DC2626")
        cards_layout.addWidget(self.card_tebligat)

        # Kart 4: Mükellefiyet Durumu
        self.card_durum = self._create_kpi_card("Mükellefiyet Durumu", "FAAL (Aktif)", "Gelir / Kurumlar Vergisi Mükellefi", "#0F294A")
        cards_layout.addWidget(self.card_durum)

        vbox.addLayout(cards_layout)

        # Hızlı İşlemler Grubu
        grp_hizli = QtWidgets.QGroupBox("⚡ Sık Kullanılan Dijital Vergi Dairesi İşlemleri")
        grp_hizli.setStyleSheet("font-weight: bold; color: #0F294A; margin-top: 10px;")
        hl = QtWidgets.QHBoxLayout(grp_hizli)
        hl.setSpacing(10)

        btn_ode = QtWidgets.QPushButton("💳 Vergi Borcu Öde (Sanal POS)")
        btn_ode.setStyleSheet("background: #0F294A; color: white; padding: 10px; font-weight: bold; border-radius: 4px;")
        btn_ode.clicked.connect(lambda: self.tabs.setCurrentIndex(2))
        hl.addWidget(btn_ode)

        btn_teb = QtWidgets.QPushButton("📬 e-Tebligat Oku (VUK 107/A)")
        btn_teb.setStyleSheet("background: #B71C1C; color: white; padding: 10px; font-weight: bold; border-radius: 4px;")
        btn_teb.clicked.connect(lambda: self.tabs.setCurrentIndex(1))
        hl.addWidget(btn_teb)

        btn_levha = QtWidgets.QPushButton("🏢 Barkodlu Vergi Levhası İndir")
        btn_levha.setStyleSheet("background: #0284C7; color: white; padding: 10px; font-weight: bold; border-radius: 4px;")
        btn_levha.clicked.connect(lambda: self.tabs.setCurrentIndex(3))
        hl.addWidget(btn_levha)

        btn_dlk = QtWidgets.QPushButton("📝 Dilekçe / Borcu Yoktur Talebi")
        btn_dlk.setStyleSheet("background: #059669; color: white; padding: 10px; font-weight: bold; border-radius: 4px;")
        btn_dlk.clicked.connect(lambda: self.tabs.setCurrentIndex(4))
        hl.addWidget(btn_dlk)

        vbox.addWidget(grp_hizli)
        vbox.addStretch(1)
        return page

    def _create_kpi_card(self, baslik: str, deger: str, aciklama: str, renk: str) -> QtWidgets.QFrame:
        card = QtWidgets.QFrame()
        card.setStyleSheet(f"""
            QFrame {{
                background: #FFFFFF; border: 1px solid #CBD5E1; border-top: 4px solid {renk};
                border-radius: 6px; padding: 10px;
            }}
        """)
        cl = QtWidgets.QVBoxLayout(card)
        cl.setContentsMargins(8, 6, 8, 6)
        cl.setSpacing(4)

        t_lbl = QtWidgets.QLabel(baslik)
        t_lbl.setStyleSheet("color: #64748B; font-size: 11px; font-weight: bold;")
        cl.addWidget(t_lbl)

        v_lbl = QtWidgets.QLabel(deger)
        v_lbl.setStyleSheet(f"color: {renk}; font-size: 18px; font-weight: bold;")
        cl.addWidget(v_lbl)
        card.lbl_val = v_lbl

        d_lbl = QtWidgets.QLabel(aciklama)
        d_lbl.setStyleSheet("color: #94A3B8; font-size: 10px;")
        cl.addWidget(d_lbl)
        card.lbl_desc = d_lbl

        return card

    # ------------------------------------------------------------------
    # SEKME 1: e-TEBLİGAT KUTUSU
    # ------------------------------------------------------------------
    def _build_tebligat_tab(self) -> QtWidgets.QWidget:
        page = QtWidgets.QWidget()
        vbox = QtWidgets.QVBoxLayout(page)
        vbox.setContentsMargins(15, 15, 15, 15)
        vbox.setSpacing(10)

        info = QtWidgets.QLabel(
            "ℹ️ <b>Mevzuat Notu (VUK 107/A):</b> Elektronik imzalı tebliğ evrakı, muhatabın e-Tebligat "
            "adresine ulaştığı tarihi izleyen <b>beşinci günün sonunda</b> tebliğ edilmiş sayılır. "
            "Dava açma ve uzlaşma süreleri bu tarihten itibaren işlemeye başlar."
        )
        info.setWordWrap(True)
        info.setStyleSheet("background: #FFEBEE; border: 1px solid #FFCDD2; padding: 8px 12px; border-radius: 4px; color: #B71C1C;")
        vbox.addWidget(info)

        self.tbl_tebligat = QtWidgets.QTableWidget(0, 6)
        self.tbl_tebligat.setHorizontalHeaderLabels([
            "ID", "Tebliğ Türü", "Konu", "Gönderen Vergi Dairesi", "Tebliğ Tarihi", "Durum"
        ])
        self.tbl_tebligat.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_tebligat.setAlternatingRowColors(True)
        self.tbl_tebligat.horizontalHeader().setStretchLastSection(True)
        self.tbl_tebligat.doubleClicked.connect(self._read_tebligat)
        vbox.addWidget(self.tbl_tebligat, 1)

        btns = QtWidgets.QHBoxLayout()
        btn_oku = QtWidgets.QPushButton("📄 Seçili Tebligatı Oku / İncele (5 Gün Sayacı Başlar)")
        btn_oku.setStyleSheet("background: #B71C1C; color: white; font-weight: bold; padding: 8px 14px; border-radius: 4px;")
        btn_oku.clicked.connect(self._read_tebligat)
        btns.addWidget(btn_oku)

        btn_yenile = QtWidgets.QPushButton("🔄 Yenile")
        btn_yenile.clicked.connect(self.refresh_all)
        btns.addWidget(btn_yenile)
        btns.addStretch(1)
        vbox.addLayout(btns)

        return page

    # ------------------------------------------------------------------
    # SEKME 2: BORÇ BİLGİLERİ VE SANAL ÖDEME
    # ------------------------------------------------------------------
    def _build_borclar_tab(self) -> QtWidgets.QWidget:
        page = QtWidgets.QWidget()
        vbox = QtWidgets.QVBoxLayout(page)
        vbox.setContentsMargins(15, 15, 15, 15)
        vbox.setSpacing(10)

        vbox.addWidget(QtWidgets.QLabel("<b>Vadesi Geçmiş ve Gelecek Vergi Borçları Listesi:</b>"))

        self.tbl_borclar = QtWidgets.QTableWidget(0, 8)
        self.tbl_borclar.setHorizontalHeaderLabels([
            "ID", "Vergi Kodu", "Vergi Açıklaması", "Dönem", "Vade Tarihi", "Asıl Tutar", "Gecikme Zammı", "Ödeme Durumu"
        ])
        self.tbl_borclar.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_borclar.setAlternatingRowColors(True)
        self.tbl_borclar.horizontalHeader().setStretchLastSection(True)
        vbox.addWidget(self.tbl_borclar, 1)

        actions = QtWidgets.QHBoxLayout()
        btn_ode = QtWidgets.QPushButton("💳 GİB Sanal POS ile Online Öde (Sanal Kredi Kartı)")
        btn_ode.setStyleSheet("background: #2E7D32; color: white; font-weight: bold; padding: 8px 16px; border-radius: 4px;")
        btn_ode.clicked.connect(self._pay_debt_simulation)
        actions.addWidget(btn_ode)

        btn_csv = QtWidgets.QPushButton("📊 CSV Aktar")
        btn_csv.clicked.connect(lambda: export_table_to_csv(self, self.tbl_borclar, "vergi_borclari.csv"))
        actions.addWidget(btn_csv)
        actions.addStretch(1)
        vbox.addLayout(actions)

        return page

    # ------------------------------------------------------------------
    # SEKME 3: VERGİ LEVHASI
    # ------------------------------------------------------------------
    def _build_vergi_levhasi_tab(self) -> QtWidgets.QWidget:
        page = QtWidgets.QWidget()
        vbox = QtWidgets.QVBoxLayout(page)
        vbox.setContentsMargins(15, 15, 15, 15)
        vbox.setSpacing(12)

        info = QtWidgets.QLabel(
            "ℹ️ <b>VUK Madde 5 Uyarınca:</b> Gelir ve Kurumlar Vergisi mükellefleri her yıl Mayıs ayı sonuna kadar "
            "GİB sistemi üzerinden barkodlu Vergi Levhalarını almak ve işyerlerinde/internet sitelerinde bulundurmak zorundadır."
        )
        info.setWordWrap(True)
        info.setStyleSheet("background: #E8F5E9; border: 1px solid #C8E6C9; padding: 8px 12px; border-radius: 4px; color: #1B5E20;")
        vbox.addWidget(info)

        ctrl_box = QtWidgets.QHBoxLayout()
        ctrl_box.addWidget(QtWidgets.QLabel("Vergilendirme Takvim Yılı:"))
        self.spn_levha_yil = QtWidgets.QSpinBox()
        self.spn_levha_yil.setRange(2020, 2030)
        self.spn_levha_yil.setValue(date.today().year - 1)
        ctrl_box.addWidget(self.spn_levha_yil)

        btn_uret = QtWidgets.QPushButton("🖨️ Barkodlu Resmi Vergi Levhasını Oluştur ve Görüntüle (PDF/A4)")
        btn_uret.setStyleSheet("background: #003366; color: white; font-weight: bold; padding: 8px 16px; border-radius: 4px;")
        btn_uret.clicked.connect(self._generate_vergi_levhasi)
        ctrl_box.addWidget(btn_uret)
        ctrl_box.addStretch(1)
        vbox.addLayout(ctrl_box)

        # Önizleme alanı
        self.txt_levha_preview = QtWidgets.QTextBrowser()
        self.txt_levha_preview.setStyleSheet("border: 1px solid #CBD5E1; background: #FFFFFF;")
        vbox.addWidget(self.txt_levha_preview, 1)

        return page

    # ------------------------------------------------------------------
    # SEKME 4: DİLEKÇELER VE BİLDİRİMLER
    # ------------------------------------------------------------------
    def _build_dilekce_tab(self) -> QtWidgets.QWidget:
        page = QtWidgets.QWidget()
        vbox = QtWidgets.QVBoxLayout(page)
        vbox.setContentsMargins(15, 15, 15, 15)
        vbox.setSpacing(12)

        grp = QtWidgets.QGroupBox("Vergi Dairesine Yeni Elektronik Dilekçe / Bildirim Gönder")
        form = QtWidgets.QFormLayout(grp)

        self.cmb_dilekce_turu = QtWidgets.QComboBox()
        self.cmb_dilekce_turu.addItems([
            "İşe Başlama / İşi Bırakma Bildirimi (VUK 168. Md)",
            "Şube / Depo Açılış ve Kapanış Bildirimi",
            "Vergi Borcu Mahsup ve İade Talep Dilekçesi",
            "Mükellefiyet Durum / Borcu Yoktur Yazısı Talebi",
            "Adres / Faaliyet / NACE Kodu Değişiklik Bildirimi",
        ])
        form.addRow("Dilekçe Türü:", self.cmb_dilekce_turu)

        self.txt_dilekce_metni = QtWidgets.QTextEdit()
        self.txt_dilekce_metni.setPlaceholderText("Vergi dairesine iletilecek talep metnini yazınız...")
        self.txt_dilekce_metni.setText(
            "Vergi Dairesi Müdürlüğünüze,\n\n"
            "Şirketimizin 2025/11 dönemi KDV iadesi alacağımızın cari dönem muhtasar vergi borcumuza "
            "mahsup edilmesini saygılarımızla arz ve talep ederiz."
        )
        form.addRow("Dilekçe Açıklaması:", self.txt_dilekce_metni)

        btn_dilekce_gonder = QtWidgets.QPushButton("📨 Dilekçeyi Vergi Dairesine Gönder (Elektronik Evrak Kaydı)")
        btn_dilekce_gonder.setStyleSheet("background: #B71C1C; color: white; font-weight: bold; padding: 8px 14px; border-radius: 4px;")
        btn_dilekce_gonder.clicked.connect(self._send_dilekce)
        form.addRow("", btn_dilekce_gonder)

        vbox.addWidget(grp)
        vbox.addStretch(1)
        return page

    # ------------------------------------------------------------------
    # VERİ YENİLEME VE İŞLEM YÖNETİMİ
    # ------------------------------------------------------------------
    def refresh_all(self) -> None:
        firma = self.manager.repo.get_firma(self.firma_id)
        if not firma:
            return

        unvan = firma.get("unvan", "Mükellef")
        vkn = firma.get("vergi_no", "-")
        vd = firma.get("vergi_dairesi", "Vergi Dairesi")
        self.lbl_dvd_user.setText(f"👤 {unvan} (VKN: {vkn})")
        self.lbl_dvd_vd.setText(f"{vd} Müdürlüğü | Güvenli Oturum")

        # 1. Tebligatları doldur
        tebligatlar = self.manager.list_dijital_vd_tebligatlar(self.firma_id)
        okunmamis_tebligat_sayisi = sum(1 for t in tebligatlar if t.get("durum") == "OKUNMADI")
        if hasattr(self, "card_tebligat") and hasattr(self.card_tebligat, "lbl_val"):
            self.card_tebligat.lbl_val.setText(f"{okunmamis_tebligat_sayisi} Adet")
            self.card_tebligat.lbl_desc.setText("Yasal Tebliğ Süresi İşlemektedir" if okunmamis_tebligat_sayisi > 0 else "Yeni Tebligat Bulunmamaktadır")

        self.tbl_tebligat.setRowCount(len(tebligatlar))
        for r, t in enumerate(tebligatlar):
            it_id = QtWidgets.QTableWidgetItem(str(t["id"]))
            it_tur = QtWidgets.QTableWidgetItem(t["belge_turu"])
            it_konu = QtWidgets.QTableWidgetItem(t["konu"])
            it_vd = QtWidgets.QTableWidgetItem(t["gonderen_vd"])
            it_tar = QtWidgets.QTableWidgetItem(t["teblig_tarihi"])
            it_dur = QtWidgets.QTableWidgetItem("🟢 Okundu" if t["durum"] == "OKUNDU" else "🔴 Okunmadı (Süre İşliyor)")
            if t["durum"] == "OKUNMADI":
                it_dur.setFont(QtGui.QFont("DejaVu Sans", 10, QtGui.QFont.Bold))
                it_dur.setForeground(QtGui.QBrush(QtGui.QColor("#C62828")))

            self.tbl_tebligat.setItem(r, 0, it_id)
            self.tbl_tebligat.setItem(r, 1, it_tur)
            self.tbl_tebligat.setItem(r, 2, it_konu)
            self.tbl_tebligat.setItem(r, 3, it_vd)
            self.tbl_tebligat.setItem(r, 4, it_tar)
            self.tbl_tebligat.setItem(r, 5, it_dur)

        # 2. Borçları doldur
        borclar = self.manager.list_dijital_vd_borclar(self.firma_id)
        odenmemis_toplam = sum(float(b["asli_tutar"]) + float(b.get("gecikme_zammi", 0)) for b in borclar if not b.get("odendi"))
        if hasattr(self, "card_guncel") and hasattr(self.card_guncel, "lbl_val"):
            self.card_guncel.lbl_val.setText(f"{fmt_money(odenmemis_toplam)} TL")
            self.card_guncel.lbl_desc.setText("Vadesi Bekleyen / Cari Dönem Borçları" if odenmemis_toplam > 0 else "Vadesi Gelmemiş Borç Yoktur")

        self.tbl_borclar.setRowCount(len(borclar))
        for r, b in enumerate(borclar):
            it_id = QtWidgets.QTableWidgetItem(str(b["id"]))
            it_kod = QtWidgets.QTableWidgetItem(b["vergi_kodu"])
            it_ad = QtWidgets.QTableWidgetItem(b["vergi_adi"])
            it_don = QtWidgets.QTableWidgetItem(b["donem"])
            it_vad = QtWidgets.QTableWidgetItem(b["vade_tarihi"])
            it_asli = QtWidgets.QTableWidgetItem(fmt_money(b["asli_tutar"]))
            it_asli.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
            it_zam = QtWidgets.QTableWidgetItem(fmt_money(b["gecikme_zammi"]))
            it_zam.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
            it_dur = QtWidgets.QTableWidgetItem("✅ ÖDENDİ" if b["odendi"] else "⏳ ÖDENMEDİ")
            if not b["odendi"]:
                it_dur.setForeground(QtGui.QBrush(QtGui.QColor("#C62828")))
                it_dur.setFont(QtGui.QFont("DejaVu Sans", 10, QtGui.QFont.Bold))

            self.tbl_borclar.setItem(r, 0, it_id)
            self.tbl_borclar.setItem(r, 1, it_kod)
            self.tbl_borclar.setItem(r, 2, it_ad)
            self.tbl_borclar.setItem(r, 3, it_don)
            self.tbl_borclar.setItem(r, 4, it_vad)
            self.tbl_borclar.setItem(r, 5, it_asli)
            self.tbl_borclar.setItem(r, 6, it_zam)
            self.tbl_borclar.setItem(r, 7, it_dur)

        # 3. Vergi levhası önizleme
        self._preview_vergi_levhasi()

    def _read_tebligat(self) -> None:
        row = self.tbl_tebligat.currentRow()
        if row < 0:
            QtWidgets.QMessageBox.warning(self, "Seçim Yapılmadı", "Lütfen okunacak tebligatı seçin.")
            return

        t_id = int(self.tbl_tebligat.item(row, 0).text())
        tebligatlar = self.manager.list_dijital_vd_tebligatlar(self.firma_id)
        t = next((x for x in tebligatlar if x["id"] == t_id), None)
        if not t:
            return

        self.manager.tebligat_oku(t_id)

        dlg = QtWidgets.QDialog(self)
        dlg.setWindowTitle(f"Resmi e-Tebligat Evrakı — {t['belge_turu']}")
        dlg.resize(680, 480)
        v = QtWidgets.QVBoxLayout(dlg)

        banner = QtWidgets.QLabel(f"<b>T.C. HAZİNE VE MALİYE BAKANLIĞI — {t['gonderen_vd']}</b>")
        banner.setStyleSheet("background: #B71C1C; color: white; padding: 8px; font-size: 12px;")
        v.addWidget(banner)

        meta = QtWidgets.QLabel(
            f"<b>Belge Türü:</b> {t['belge_turu']}<br>"
            f"<b>Tebliğ Tarihi:</b> {t['teblig_tarihi']}<br>"
            f"<b>Barkod No:</b> {t.get('barkod')}<br>"
            f"<b>Yasal Durum:</b> Elektronik imza ile teslim alınmıştır. 5 günlük yasal süre başlatılmıştır."
        )
        meta.setStyleSheet("background: #F1F5F9; border: 1px solid #CBD5E1; padding: 8px; border-radius: 4px;")
        v.addWidget(meta)

        browser = QtWidgets.QTextBrowser()
        browser.setHtml(t["icerik_html"])
        v.addWidget(browser, 1)

        btn_kapat = QtWidgets.QPushButton("Kapat")
        btn_kapat.clicked.connect(dlg.accept)
        v.addWidget(btn_kapat)

        self.refresh_all()
        if QtWidgets.QApplication.platformName() != "offscreen":
            dlg.exec_()

    def _pay_debt_simulation(self) -> None:
        row = self.tbl_borclar.currentRow()
        if row < 0:
            QtWidgets.QMessageBox.warning(self, "Seçim Yapılmadı", "Lütfen ödenecek vergi borcunu seçin.")
            return

        b_id = int(self.tbl_borclar.item(row, 0).text())
        borclar = self.manager.list_dijital_vd_borclar(self.firma_id)
        b = next((x for x in borclar if x["id"] == b_id), None)
        if not b or b["odendi"]:
            QtWidgets.QMessageBox.information(self, "Zaten Ödenmiş", "Bu vergi borcu zaten ödenmiş durumdadır.")
            return

        toplam = float(b["asli_tutar"]) + float(b["gecikme_zammi"])

        # Sanal POS Onay Penceresi
        res = QtWidgets.QMessageBox.question(
            self,
            "GİB Sanal POS ile Tahsilat Simülasyonu",
            f"Seçilen Vergi Borcu: {b['vergi_adi']} ({b['donem']})\n"
            f"Vergi Aslı: {fmt_money(b['asli_tutar'])} TL\n"
            f"Gecikme Zammı: {fmt_money(b['gecikme_zammi'])} TL\n"
            f"Ödenecek Toplam Tutar: {fmt_money(toplam)} TL\n\n"
            "Sanal Kredi Kartı / Banka Kartı ile ödeme işlemini onaylıyor musunuz?",
        )
        if res == QtWidgets.QMessageBox.Yes:
            makbuz_no = self.manager.borc_ode(b_id)
            QtWidgets.QMessageBox.information(
                self,
                "Ödeme Başarılı",
                f"Vergi borcunuz GİB Sanal POS üzerinden başarıyla tahsil edilmiştir.\n\n"
                f"Tahsilat Alındı Makbuz No: {makbuz_no}\n"
                f"İşlem Zamanı: {datetime.now().strftime('%d.%m.%Y %H:%M:%S')}",
            )
            self.refresh_all()

    def _preview_vergi_levhasi(self) -> None:
        firma = self.manager.repo.get_firma(self.firma_id) or {}
        html = generate_gib_vergi_levhasi_html(firma, self.spn_levha_yil.value())
        self.txt_levha_preview.setHtml(html)

    def _generate_vergi_levhasi(self) -> None:
        firma = self.manager.repo.get_firma(self.firma_id) or {}
        yil = self.spn_levha_yil.value()
        html = generate_gib_vergi_levhasi_html(firma, yil)
        dlg = HtmlReportDialog(
            f"GİB Onaylı Vergi Levhası — {yil}",
            html,
            default_pdf_name=f"vergi_levhasi_{yil}_{firma.get('kisa_kod')}.pdf",
            parent=self,
        )
        if QtWidgets.QApplication.platformName() != "offscreen":
            dlg.exec_()

    def _send_dilekce(self) -> None:
        tur = self.cmb_dilekce_turu.currentText()
        QtWidgets.QMessageBox.information(
            self,
            "Dilekçe Gönderildi",
            f"'{tur}' konulu dilekçeniz bağlı bulunduğunuz vergi dairesine elektronik evrak olarak "
            f"başarıyla iletilmiştir.\n\n"
            f"Evrak Takip No: GİB-EVR-{datetime.now().strftime('%Y%m%d%H%M')}\n"
            f"Sonuç e-Tebligat kutunuza bildirilecektir.",
        )
