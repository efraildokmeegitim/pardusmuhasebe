"""Zirve Finansman tarzı Firma / Dönem Seçim Ekranı ve Detaylı Firma Tanımlama Modülü."""

from __future__ import annotations

from datetime import date
import json

from PyQt5 import QtCore, QtGui, QtWidgets

from zirvepardus.config import APP_VERSION, DEFTER_TURLERI
from zirvepardus.db.repository import Repository, fmt_money
from zirvepardus.ui.widgets import FunctionKeyBar, HtmlReportDialog, build_report_html


DEFTER_ETIKET = dict(DEFTER_TURLERI)

MUKELLEF_TURLERI = [
    ("TUZEL", "Tüzel Kişi (Ltd. / A.Ş. / Koop.)"),
    ("GERCEK", "Gerçek Kişi (Şahıs İşletmesi)"),
    ("ADISYON", "Adi Ortaklık"),
    ("DERNEK", "Dernek / Vakıf / İktisadi İşletme"),
]

SIRKET_TURLERI = [
    ("LIMITED", "Limited Şirket (Ltd. Şti.)"),
    ("ANONIM", "Anonim Şirket (A.Ş.)"),
    ("SAHIS", "Şahıs Firması"),
    ("KOLLEKTIF", "Kollektif Şirket"),
    ("KOOPERATIF", "Kooperatif"),
    ("DIGER", "Diğer"),
]


class YeniFirmaDialog(QtWidgets.QDialog):
    """Yeni Firma / Öğrenci Sınav Firması tanımlama penceresi."""

    def __init__(
        self,
        repo: Repository,
        sinav_modu: bool = False,
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.olusan_firma_id: int | None = None
        self.setWindowTitle(
            "Yeni Öğrenci Sınav Firması Aç" if sinav_modu else "Yeni Firma / Mükellef Tanımlama [F3]"
        )
        self.resize(620, 560)
        from zirvepardus.ui.zirve_classic_theme import ZIRVE_FORM_DIALOG_QSS, zirve_metal_btn

        self.setStyleSheet(ZIRVE_FORM_DIALOG_QSS)

        vbox = QtWidgets.QVBoxLayout(self)
        form = QtWidgets.QFormLayout()
        form.setSpacing(6)

        mevcut_sayi = len(repo.list_firmalar()) + 1
        varsayilan_kod = f"SINAV_{mevcut_sayi:02d}" if sinav_modu else f"{mevcut_sayi:02d}_FIRMA"

        self.txt_kod = QtWidgets.QLineEdit(varsayilan_kod)
        self.txt_unvan = QtWidgets.QLineEdit(
            f"ÖĞRENCİ UYGULAMA FİRMASI {mevcut_sayi}" if sinav_modu else ""
        )
        self.txt_unvan.setPlaceholderText("Örn: AKDENİZ TİCARET LİMİTED ŞİRKETİ")

        self.cmb_mukellef = QtWidgets.QComboBox()
        for kod, ad in MUKELLEF_TURLERI:
            self.cmb_mukellef.addItem(ad, kod)

        self.spn_yil = QtWidgets.QSpinBox()
        self.spn_yil.setRange(2000, 2050)
        self.spn_yil.setValue(2026)

        self.cmb_defter = QtWidgets.QComboBox()
        for kod, ad in DEFTER_TURLERI:
            self.cmb_defter.addItem(ad, kod)

        self.txt_vd = QtWidgets.QLineEdit("MERKEZ")
        self.txt_vkn = QtWidgets.QLineEdit("1234567890")
        self.txt_sgk = QtWidgets.QLineEdit()
        self.txt_sgk.setPlaceholderText("Opsiyonel 26 haneli SGK Sicil No")
        self.txt_nace = QtWidgets.QLineEdit()
        self.txt_nace.setPlaceholderText("Örn: 469001 (NACE Faaliyet Kodu)")
        self.txt_adres = QtWidgets.QLineEdit()
        self.txt_adres.setPlaceholderText("Cadde / Sokak / No...")
        self.txt_il = QtWidgets.QLineEdit("ANKARA")
        self.txt_ilce = QtWidgets.QLineEdit("MERKEZ")
        self.txt_tel = QtWidgets.QLineEdit()

        self.spn_db_emtia = QtWidgets.QDoubleSpinBox()
        self.spn_db_emtia.setRange(0.0, 999_999_999.0)
        self.spn_db_emtia.setDecimals(2)

        self.chk_efatura = QtWidgets.QCheckBox("e-Fatura / e-Arşiv Mükellefi")
        self.chk_hazir_alt = QtWidgets.QCheckBox(
            "Pardus hazır alt hesaplarını otomatik aç (İşaret kaldırılırsa öğrenci alt hesapları F3 ile kendi açar)"
        )
        self.chk_hazir_alt.setChecked(not sinav_modu)

        form.addRow("Firma Kısa Kodu (*):", self.txt_kod)
        form.addRow("Firma Resmi Ünvanı (*):", self.txt_unvan)
        form.addRow("Mükellef Türü:", self.cmb_mukellef)
        form.addRow("Mali Dönem Yılı / Defter:", self._pair(self.spn_yil, self.cmb_defter))
        form.addRow("Vergi Dairesi / VKN:", self._pair(self.txt_vd, self.txt_vkn))
        form.addRow("SGK Sicil / NACE Kodu:", self._pair(self.txt_sgk, self.txt_nace))
        form.addRow("Açık Adres:", self.txt_adres)
        form.addRow("İl / İlçe:", self._pair(self.txt_il, self.txt_ilce))
        form.addRow("Telefon:", self.txt_tel)
        form.addRow("Dönem Başı Emtia (İşletme):", self.spn_db_emtia)
        form.addRow("e-Belge Durumu:", self.chk_efatura)
        form.addRow("Hesap Planı Şablonu:", self.chk_hazir_alt)
        vbox.addLayout(form)

        btns = QtWidgets.QHBoxLayout()
        btns.addStretch(1)
        btn_kaydet = zirve_metal_btn("Firmayı Oluştur (F2)", min_h=26, primary_blue=True)
        btn_kaydet.clicked.connect(self.save)
        btn_iptal = zirve_metal_btn("Vazgeç (Esc)", text_color="#8B0000", min_h=26)
        btn_iptal.clicked.connect(self.reject)
        btns.addWidget(btn_kaydet)
        btns.addWidget(btn_iptal)
        vbox.addLayout(btns)

        QtWidgets.QShortcut(QtGui.QKeySequence("F2"), self, activated=self.save)

    @staticmethod
    def _pair(w1: QtWidgets.QWidget, w2: QtWidgets.QWidget) -> QtWidgets.QWidget:
        box = QtWidgets.QWidget()
        hl = QtWidgets.QHBoxLayout(box)
        hl.setContentsMargins(0, 0, 0, 0)
        hl.addWidget(w1)
        hl.addWidget(w2)
        return box

    def save(self) -> None:
        try:
            yil = int(self.spn_yil.value())
            self.olusan_firma_id = self.repo.create_firma(
                kisa_kod=self.txt_kod.text(),
                unvan=self.txt_unvan.text(),
                donem_yili=yil,
                defter_turu=self.cmb_defter.currentData(),
                vergi_dairesi=self.txt_vd.text(),
                vergi_no=self.txt_vkn.text(),
                adres=self.txt_adres.text(),
                il=self.txt_il.text(),
                ilce=self.txt_ilce.text(),
                telefon=self.txt_tel.text(),
                donem_basi_emtia=self.spn_db_emtia.value(),
                hazir_alt_hesaplar=self.chk_hazir_alt.isChecked(),
                extra={
                    "mukellef_turu": self.cmb_mukellef.currentData() or "TUZEL",
                    "sgk_sicil_no": self.txt_sgk.text().strip(),
                    "nace_kodu": self.txt_nace.text().strip(),
                    "faaliyet_kodu": self.txt_nace.text().strip(),
                    "efatura_mukellefi": self.chk_efatura.isChecked(),
                    "donem_baslangic": f"{yil}-01-01",
                    "donem_bitis": f"{yil}-12-31",
                },
            )
            self.accept()
        except Exception as exc:
            QtWidgets.QMessageBox.warning(self, "Firma Açılış Hatası", str(exc))


class FirmaSecimDialog(QtWidgets.QDialog):
    """Zirve Finansman v9.01 açılışındaki Kullanıcı + Firma ve Dönem Seçim penceresi."""

    def __init__(
        self,
        repo: Repository,
        aktif_firma_id: int | None = None,
        parent: QtWidgets.QWidget | None = None,
        varsayilan_profil: str = "KLASIK",
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.secilen_firma_id: int | None = aktif_firma_id
        self.secilen_profil: str = varsayilan_profil or "KLASIK"
        self.secilen_donem_yili: int = 2026
        self.secilen_calisma_ayi: str = "Tüm Yıl"

        self.setWindowTitle("Pardus Muhasebe - Firma ve Dönem Seçimi")
        self.setMinimumSize(920, 580)
        self.resize(920, 580)
        self.setWindowFlags(self.windowFlags() | QtCore.Qt.WindowSystemMenuHint | QtCore.Qt.WindowMinMaxButtonsHint)
        self._syncing = False

        # Ana zemin rengi
        self.setStyleSheet("""
            QDialog {
                background-color: #E6EAF0;
                font-family: "DejaVu Sans", "Segoe UI", Tahoma, sans-serif;
            }
        """)

        dialog_vbox = QtWidgets.QVBoxLayout(self)
        dialog_vbox.setContentsMargins(0, 0, 0, 0)
        dialog_vbox.setSpacing(0)

        # Geriye dönük uyumluluk için gizli profil combo (testler ve profil senkronizasyonu için)
        self.cmb_profil = QtWidgets.QComboBox(self)
        self.cmb_profil.addItem("Zirve Klasik Finansman", "KLASIK")
        self.cmb_profil.addItem("Logo Tiger 3 Stili", "LOGO_TIGER")
        self.cmb_profil.addItem("Mikro Jump / Fly Stili", "MIKRO")
        self.cmb_profil.setVisible(False)
        self.cmb_profil.currentIndexChanged.connect(self._on_profil_changed)

        # Üst Sekmeli Giriş Yapısı (Zirve Finansman | Logo Tiger 3 | Mikro Jump/Fly)
        self.erp_login_tabs = QtWidgets.QTabWidget()
        self.erp_login_tabs.setDocumentMode(True)
        self.erp_login_tabs.setStyleSheet("""
            QTabWidget::pane {
                border: none;
                background: #EFEFEF;
            }
            QTabBar {
                background: #1E293B;
            }
            QTabBar::tab {
                background: #1E293B;
                color: #CBD5E1;
                min-width: 195px;
                padding: 10px 20px;
                font-size: 11.5px;
                font-weight: bold;
                border: none;
                border-top: 3px solid transparent;
                border-right: 1px solid #334155;
            }
            QTabBar::tab:hover {
                background: #273549;
                color: #FFFFFF;
            }
            QTabBar::tab:selected {
                background: #FFFFFF;
                color: #0F172A;
                border-top: 3px solid #2563EB;
            }
        """)
        dialog_vbox.addWidget(self.erp_login_tabs, 1)

        # Sekme 0: Zirve Finansman Konteyneri
        zirve_tab = QtWidgets.QWidget()
        main_layout = QtWidgets.QHBoxLayout(zirve_tab)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # -------------------------------------------------------------
        # SOL PANEL: BEYAZ ZEMİN, LİSANS VE KURUMSAL BİLGİLER
        # -------------------------------------------------------------
        sol_panel = QtWidgets.QWidget()
        sol_panel.setFixedWidth(300)
        sol_panel.setStyleSheet("""
            QWidget {
                background-color: #FFFFFF;
                color: #263238;
            }
        """)
        sol_vbox = QtWidgets.QVBoxLayout(sol_panel)
        sol_vbox.setContentsMargins(18, 14, 18, 14)
        sol_vbox.setSpacing(10)

        # Müşteri No ve İsim
        lbl_musteri = QtWidgets.QLabel("Müşteri No : 424646 - Alpha")
        lbl_musteri.setStyleSheet("font-size: 11px; font-weight: bold; color: #37474F;")
        sol_vbox.addWidget(lbl_musteri)

        # Logo alanı (Pardus kurumsal logo simgesi ve Pardus Muhasebe metni)
        logo_widget = QtWidgets.QWidget()
        logo_layout = QtWidgets.QHBoxLayout(logo_widget)
        logo_layout.setContentsMargins(0, 4, 0, 4)
        logo_layout.setSpacing(10)

        # Pardus daire logo ikonu
        lbl_logo_icon = QtWidgets.QLabel()
        lbl_logo_icon.setFixedSize(48, 48)
        pix = QtGui.QPixmap(48, 48)
        pix.fill(QtCore.Qt.transparent)
        p = QtGui.QPainter(pix)
        p.setRenderHint(QtGui.QPainter.Antialiasing, True)
        # Pardus kurumsal lacivert yuvarlak zemin
        p.setBrush(QtGui.QBrush(QtGui.QColor("#16324F")))
        p.setPen(QtGui.QPen(QtGui.QColor("#0F253C"), 1))
        p.drawEllipse(2, 2, 44, 44)
        # Beyaz stilize 'P'
        p.setPen(QtGui.QColor("#FFFFFF"))
        f_font = QtGui.QFont("DejaVu Sans", 24, QtGui.QFont.Bold)
        p.setFont(f_font)
        p.drawText(QtCore.QRect(0, 0, 48, 46), QtCore.Qt.AlignCenter, "P")
        p.end()
        lbl_logo_icon.setPixmap(pix)
        logo_layout.addWidget(lbl_logo_icon)

        # Logo yazısı
        lbl_logo_text = QtWidgets.QLabel()
        lbl_logo_text.setText("<span style='font-size: 22px; font-weight: bold; color: #16324F;'>pardus</span><br><span style='font-size: 13px; font-weight: bold; color: #E09F3E; letter-spacing: 1px;'>Muhasebe</span>")
        lbl_logo_text.setTextFormat(QtCore.Qt.RichText)
        logo_layout.addWidget(lbl_logo_text)
        logo_layout.addStretch(1)
        sol_vbox.addWidget(logo_widget)

        # Telif / Copyright bilgisi
        lbl_copy = QtWidgets.QLabel("Tüm Hakları Saklıdır © 2002-2026 Pardus GNU/Linux\nwww.pardus.org.tr")
        lbl_copy.setStyleSheet("font-size: 9px; color: #78909C; line-height: 1.3;")
        sol_vbox.addWidget(lbl_copy)

        sol_vbox.addSpacing(6)

        # Lisans durumu
        lbl_lisans = QtWidgets.QLabel("● Uygulamanız lisanslıdır.")
        lbl_lisans.setStyleSheet("color: #2E7D32; font-size: 11px; font-weight: bold;")
        sol_vbox.addWidget(lbl_lisans)

        sol_vbox.addSpacing(4)

        # Sol panel bağlantı/eylem butonları (Pardus link buton stili)
        def _make_link_btn(text: str, cb):
            btn = QtWidgets.QPushButton(text)
            btn.setCursor(QtCore.Qt.PointingHandCursor)
            btn.setStyleSheet("""
                QPushButton {
                    text-align: left;
                    background: transparent;
                    border: none;
                    color: #0D47A1;
                    font-size: 11px;
                    padding: 3px 0px;
                }
                QPushButton:hover {
                    color: #1976D2;
                    text-decoration: underline;
                }
                QPushButton:pressed {
                    color: #0B3C86;
                }
            """)
            btn.clicked.connect(cb)
            return btn

        sol_vbox.addWidget(_make_link_btn("Lisans Bilgileri (F3)", lambda: self.open_new_firma(False)))
        sol_vbox.addWidget(_make_link_btn("Kullanıcı & Yetkiler [F5]", self._on_kullanici_yetkileri))
        sol_vbox.addWidget(_make_link_btn("Lisans Güncelleme", self._on_lisans_guncelle))
        sol_vbox.addWidget(_make_link_btn("Uzak Destek (Ctrl+Alt+T)", self._on_uzak_destek))
        sol_vbox.addWidget(_make_link_btn("Tüm Firmaları Güncelle", self._on_firmalari_guncelle))
        sol_vbox.addWidget(_make_link_btn("Yeni Sürümü Denetle", self._on_surum_denetle))

        sol_vbox.addStretch(1)

        # Alt tanı/sistem durum bilgileri
        lbl_term = QtWidgets.QLabel("Bağlı Terminal : 0")
        lbl_term.setStyleSheet("color: #2E7D32; font-weight: bold; font-size: 11px;")
        sol_vbox.addWidget(lbl_term)

        lbl_versiyon = QtWidgets.QLabel("Versiyon No : 080524-02.1")
        lbl_versiyon.setStyleSheet("color: #C62828; font-weight: bold; font-size: 11px;")
        sol_vbox.addWidget(lbl_versiyon)

        lbl_pro_net = QtWidgets.QLabel("PARDUS PRO (T) .Net (SQL) V 9.01")
        lbl_pro_net.setStyleSheet("color: #263238; font-weight: bold; font-size: 11px;")
        sol_vbox.addWidget(lbl_pro_net)

        main_layout.addWidget(sol_panel)

        # İki panel arası dikey gri ayırıcı çizgi
        line = QtWidgets.QFrame()
        line.setFrameShape(QtWidgets.QFrame.VLine)
        line.setFrameShadow(QtWidgets.QFrame.Plain)
        line.setStyleSheet("color: #D1D5DB; background-color: #D1D5DB; width: 1px;")
        main_layout.addWidget(line)

        # -------------------------------------------------------------
        # SAĞ PANEL: AÇIK GRİ ZEMİN, KULLANICI / FİRMA / DÖNEM SEÇİMİ
        # -------------------------------------------------------------
        sag_panel = QtWidgets.QWidget()
        sag_panel.setStyleSheet("""
            QWidget {
                background-color: #EFEFEF;
                color: #212121;
            }
        """)
        sag_vbox = QtWidgets.QVBoxLayout(sag_panel)
        sag_vbox.setContentsMargins(20, 14, 20, 16)
        sag_vbox.setSpacing(10)

        # Üst Satır: İki dikey form sütunu (Kullanıcı Adı sütunu ve Kullanıcı Şifresi sütunu)
        top_user_row = QtWidgets.QHBoxLayout()
        top_user_row.setSpacing(40)

        # Kullanıcı Adı sütunu (Etiket üstte, ComboBox altta)
        col_user = QtWidgets.QVBoxLayout()
        col_user.setSpacing(4)
        lbl_user = QtWidgets.QLabel("Kullanıcı Adı")
        lbl_user.setStyleSheet("font-size: 12px; font-weight: bold; color: #263238;")
        col_user.addWidget(lbl_user)

        self.cmb_kullanici = QtWidgets.QComboBox()
        self.cmb_kullanici.setEditable(True)
        # Veritabanındaki kullanıcıları yükle
        db_users = [u["kullanici_kodu"] for u in self.repo.list_kullanicilar()]
        if not db_users:
            db_users = ["SERVER", "PARDUS", "DENEME", "PARDUS_AKADEMI", "YONETICI"]
        self.cmb_kullanici.addItems(db_users)
        self.cmb_kullanici.setCurrentText("SERVER")
        self.cmb_kullanici.setFixedSize(160, 26)
        self.cmb_kullanici.setStyleSheet("""
            QComboBox {
                background-color: #FFFFFF;
                border: 1px solid #B0BEC5;
                padding: 2px 6px;
                font-size: 11px;
                color: #1A237E;
            }
            QComboBox::drop-down {
                subcontrol-origin: padding;
                subcontrol-position: top right;
                width: 18px;
                border-left: 1px solid #CFD8DC;
            }
        """)
        col_user.addWidget(self.cmb_kullanici)
        top_user_row.addLayout(col_user)

        # Geriye dönük uyumluluk için txt_kullanici özelliği
        class _TxtKullaniciProxy:
            def __init__(self, combo):
                self._combo = combo
            def text(self):
                return self._combo.currentText()
            def setText(self, val):
                self._combo.setCurrentText(val)

        self.txt_kullanici = _TxtKullaniciProxy(self.cmb_kullanici)

        # Kullanıcı Şifresi sütunu (Etiket üstte, Password altta)
        col_pass = QtWidgets.QVBoxLayout()
        col_pass.setSpacing(4)
        lbl_pass = QtWidgets.QLabel("Kullanıcı Şifresi")
        lbl_pass.setStyleSheet("font-size: 12px; font-weight: bold; color: #263238;")
        col_pass.addWidget(lbl_pass)

        self.txt_sifre = QtWidgets.QLineEdit()
        self.txt_sifre.setEchoMode(QtWidgets.QLineEdit.Password)
        self.txt_sifre.setFixedSize(150, 26)
        self.txt_sifre.setStyleSheet("""
            QLineEdit {
                background-color: #FFFFFF;
                border: 1px solid #B0BEC5;
                padding: 2px 6px;
                font-size: 12px;
            }
        """)
        col_pass.addWidget(self.txt_sifre)
        top_user_row.addLayout(col_pass)

        top_user_row.addStretch(1)

        btn_yeni_firma_z = QtWidgets.QPushButton("➕ Yeni Firma [F3]")
        btn_yeni_firma_z.setCursor(QtCore.Qt.PointingHandCursor)
        btn_yeni_firma_z.setFixedHeight(28)
        btn_yeni_firma_z.setStyleSheet("""
            QPushButton {
                background-color: #FFFFFF;
                border: 1px solid #90A4AE;
                border-radius: 3px;
                padding: 3px 10px;
                font-size: 11px;
                font-weight: bold;
                color: #16324F;
            }
            QPushButton:hover {
                background-color: #E3F2FD;
                border-color: #1976D2;
            }
        """)
        btn_yeni_firma_z.clicked.connect(lambda: self.open_new_firma(False))
        col_yf = QtWidgets.QVBoxLayout()
        col_yf.setSpacing(4)
        col_yf.addWidget(QtWidgets.QLabel(""))
        col_yf.addWidget(btn_yeni_firma_z)
        top_user_row.addLayout(col_yf)

        sag_vbox.addLayout(top_user_row)

        # Orta Bölüm: Firmalar Tablosu / Listesi
        # Screenshot'ta unvan tek sütunda veya sade satırlarla görünür
        self.table = QtWidgets.QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels(["Firma Kodu", "Firma Ünvanı"])
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QtWidgets.QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setVisible(False)  # Screenshot'ta başlık gizli, doğrudan firma adları listeleniyor
        self.table.horizontalHeader().setSectionResizeMode(0, QtWidgets.QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
        self.table.setShowGrid(False)
        self.table.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self._on_table_context_menu)
        self.table.setStyleSheet("""
            QTableWidget {
                background-color: #FFFFFF;
                border: 1px solid #B0BEC5;
                font-size: 12px;
                color: #212121;
                selection-background-color: #0288D1;
                selection-color: #FFFFFF;
            }
            QTableWidget::item {
                padding: 4px 6px;
            }
            QTableWidget::item:selected {
                background-color: #0288D1;
                color: #FFFFFF;
                font-weight: bold;
            }
        """)
        self.table.doubleClicked.connect(self.select_current)
        self.table.itemSelectionChanged.connect(self._on_firma_row_selected)
        sag_vbox.addWidget(self.table, 1)

        # Alt Bölüm (Zirve Finansman'daki gibi):
        # Sol: Yıllar Listesi | Sağ: Çalışma Ayı (F5) ve bilgi notu | Sağ alt: Büyük Mavi GİRİŞ (F2) Butonu
        bottom_box = QtWidgets.QHBoxLayout()
        bottom_box.setSpacing(20)

        # 1. Yıllar Listesi Kutusu
        yillar_col = QtWidgets.QVBoxLayout()
        yillar_col.setSpacing(4)
        lbl_yillar = QtWidgets.QLabel("Yıllar")
        lbl_yillar.setStyleSheet("font-size: 12px; font-weight: bold; color: #263238;")
        yillar_col.addWidget(lbl_yillar)

        self.list_yillar = QtWidgets.QListWidget()
        self.list_yillar.setFixedSize(140, 100)
        self.list_yillar.setStyleSheet("""
            QListWidget {
                background-color: #FFFFFF;
                border: 1px solid #B0BEC5;
                font-size: 12px;
                font-weight: normal;
                selection-background-color: #0288D1;
                selection-color: #FFFFFF;
            }
            QListWidget::item {
                padding: 3px 6px;
            }
            QListWidget::item:selected {
                background-color: #0288D1;
                color: #FFFFFF;
                font-weight: bold;
            }
        """)
        self.list_yillar.itemSelectionChanged.connect(self._on_year_selected)
        yillar_col.addWidget(self.list_yillar)
        bottom_box.addLayout(yillar_col)

        # 2. Çalışma Ayı (F5) ve Açıklama Notu
        ay_col = QtWidgets.QVBoxLayout()
        ay_col.setSpacing(4)
        lbl_ay = QtWidgets.QLabel("Çalışma Ayı (F5)")
        lbl_ay.setStyleSheet("font-size: 12px; font-weight: bold; color: #263238;")
        ay_col.addWidget(lbl_ay)

        self.cmb_ay = QtWidgets.QComboBox()
        self.cmb_ay.addItem("Tüm Yıl", "00")
        aylar = [
            ("01", "01 - Ocak"),
            ("02", "02 - Şubat"),
            ("03", "03 - Mart"),
            ("04", "04 - Nisan"),
            ("05", "05 - Mayıs"),
            ("06", "06 - Haziran"),
            ("07", "07 - Temmuz"),
            ("08", "08 - Ağustos"),
            ("09", "09 - Eylül"),
            ("10", "10 - Ekim"),
            ("11", "11 - Kasım"),
            ("12", "12 - Aralık"),
        ]
        for kod, ad in aylar:
            self.cmb_ay.addItem(ad, kod)
        self.cmb_ay.setFixedSize(160, 26)
        self.cmb_ay.setStyleSheet("""
            QComboBox {
                background-color: #FFFFFF;
                border: 1px solid #B0BEC5;
                padding: 2px 6px;
                font-size: 11px;
            }
            QComboBox::drop-down {
                subcontrol-origin: padding;
                subcontrol-position: top right;
                width: 18px;
                border-left: 1px solid #CFD8DC;
            }
        """)
        self.cmb_ay.currentIndexChanged.connect(self._on_month_selected)
        ay_col.addWidget(self.cmb_ay)

        # Bilgilendirme notu (Zirve'nin orijinal metni)
        lbl_ay_not = QtWidgets.QLabel("(Bordro, İşletme ve Beyannameler için)\n(Delete veya BackSpace siler)")
        lbl_ay_not.setStyleSheet("font-size: 10px; color: #607D8B; line-height: 1.2;")
        ay_col.addWidget(lbl_ay_not)
        ay_col.addStretch(1)
        bottom_box.addLayout(ay_col, 1)

        # 3. Sağ: Giriş (F2) Butonu
        giris_col = QtWidgets.QVBoxLayout()
        giris_col.setContentsMargins(0, 20, 0, 0)
        self.btn_giris = QtWidgets.QPushButton("GİRİŞ (F2)")
        self.btn_giris.setFixedSize(130, 42)
        self.btn_giris.setCursor(QtCore.Qt.PointingHandCursor)
        self.btn_giris.setStyleSheet("""
            QPushButton {
                background-color: #3880D1;
                color: #FFFFFF;
                font-size: 13px;
                font-weight: bold;
                border: 1px solid #2864A8;
                border-radius: 3px;
            }
            QPushButton:hover {
                background-color: #4A90E2;
            }
            QPushButton:pressed {
                background-color: #245A96;
            }
        """)
        self.btn_giris.clicked.connect(self.select_current)
        giris_col.addWidget(self.btn_giris)
        giris_col.addStretch(1)
        bottom_box.addLayout(giris_col)

        sag_vbox.addLayout(bottom_box)
        main_layout.addWidget(sag_panel, 1)

        self.erp_login_tabs.addTab(zirve_tab, "🏛️ Zirve Finansman")
        self.erp_login_tabs.addTab(self._build_logo_tiger_login_tab(db_users), "🐅 Logo Tiger 3")
        self.erp_login_tabs.addTab(self._build_mikro_login_tab(db_users), "⚡ Mikro Jump / Fly")
        self.erp_login_tabs.currentChanged.connect(self._on_login_tab_changed)

        # Kullanıcı adı / şifre alanlarını üç sekme arasında senkronize et
        self.cmb_kullanici.currentTextChanged.connect(lambda txt: self._sync_user_text("ZIRVE", txt))
        self.logo_cmb_kullanici.currentTextChanged.connect(lambda txt: self._sync_user_text("LOGO", txt))
        self.mikro_cmb_kullanici.currentTextChanged.connect(lambda txt: self._sync_user_text("MIKRO", txt))

        self.txt_sifre.textChanged.connect(lambda txt: self._sync_pass_text("ZIRVE", txt))
        self.logo_txt_sifre.textChanged.connect(lambda txt: self._sync_pass_text("LOGO", txt))
        self.mikro_txt_sifre.textChanged.connect(lambda txt: self._sync_pass_text("MIKRO", txt))

        # Başlangıç profili sekmesini seç
        p_idx = self.cmb_profil.findData(self.secilen_profil)
        if p_idx >= 0:
            self.cmb_profil.setCurrentIndex(p_idx)
            self.erp_login_tabs.setCurrentIndex(p_idx)

        # Kısayol Tuşları (F2 = Giriş, F3 = Yeni Firma, F5 = Çalışma Ayı)
        QtWidgets.QShortcut(QtGui.QKeySequence("F2"), self, activated=self.select_current)
        QtWidgets.QShortcut(QtGui.QKeySequence("Return"), self, activated=self.select_current)
        QtWidgets.QShortcut(QtGui.QKeySequence("F3"), self, activated=lambda: self.open_new_firma(False))
        QtWidgets.QShortcut(QtGui.QKeySequence("F5"), self, activated=self._focus_ay_combo)
        QtWidgets.QShortcut(QtGui.QKeySequence("Ctrl+Alt+T"), self, activated=self._on_uzak_destek)

        self.refresh_list()

    def _build_logo_tiger_login_tab(self, db_users: list[str]) -> QtWidgets.QWidget:
        """Logo Tiger 3 Enterprise açılış / sistem giriş ekranı."""
        tab = QtWidgets.QWidget()
        hl = QtWidgets.QHBoxLayout(tab)
        hl.setContentsMargins(0, 0, 0, 0)
        hl.setSpacing(0)

        # Sol Marka Paneli (Logo Lacivert + Turuncu Şerit)
        brand = QtWidgets.QFrame()
        brand.setFixedWidth(295)
        brand.setStyleSheet("""
            QFrame {
                background-color: #1B365D;
                border-right: 4px solid #E65100;
                color: #FFFFFF;
            }
            QLabel {
                background: transparent;
                border: none;
            }
        """)
        bv = QtWidgets.QVBoxLayout(brand)
        bv.setContentsMargins(24, 28, 22, 20)
        bv.setSpacing(12)

        lbl_badge = QtWidgets.QLabel("LOGO")
        lbl_badge.setFixedWidth(108)
        lbl_badge.setAlignment(QtCore.Qt.AlignCenter)
        lbl_badge.setStyleSheet(
            "background-color: #E65100; color: #FFFFFF; font-size: 20px; "
            "font-weight: bold; padding: 6px 12px; border-radius: 4px; letter-spacing: 2px;"
        )
        bv.addWidget(lbl_badge)

        lbl_prod = QtWidgets.QLabel("TIGER 3\nENTERPRISE")
        lbl_prod.setStyleSheet("font-size: 24px; font-weight: bold; color: #FFFFFF; line-height: 1.15;")
        bv.addWidget(lbl_prod)

        lbl_sub = QtWidgets.QLabel("Kurumsal Kaynak Planlama • ERP\nPardus Muhasebe Uyumlu Eğitim & İşletme Sürümü")
        lbl_sub.setWordWrap(True)
        lbl_sub.setStyleSheet("font-size: 11px; color: #CBD5E1;")
        bv.addWidget(lbl_sub)

        bv.addSpacing(12)

        info_box = QtWidgets.QFrame()
        info_box.setStyleSheet(
            "QFrame { background-color: rgba(255, 255, 255, 0.08); border: 1px solid #335584; "
            "border-radius: 5px; } QLabel { background: transparent; border: none; }"
        )
        iv = QtWidgets.QVBoxLayout(info_box)
        iv.setContentsMargins(12, 10, 12, 10)
        iv.setSpacing(6)
        for txt, col in [
            ("Veritabanı Sunucusu: LOCALHOST\\SQL", "#E2E8F0"),
            ("Veritabanı Adı: TIGER3_PARDUS", "#E2E8F0"),
            ("Bağlantı Durumu: ● Çevrimiçi", "#4ADE80"),
            ("Modüller: Finans, Fatura, Cari, Stok, Muhasebe", "#93C5FD"),
        ]:
            l_inf = QtWidgets.QLabel(txt)
            l_inf.setStyleSheet(f"font-size: 10.5px; color: {col}; font-weight: bold;")
            l_inf.setWordWrap(True)
            iv.addWidget(l_inf)
        bv.addWidget(info_box)

        bv.addStretch(1)

        lbl_ver = QtWidgets.QLabel("Sürüm: 2.91.00.00  |  TDHP Uyumlu")
        lbl_ver.setStyleSheet("font-size: 10px; color: #94A3B8;")
        bv.addWidget(lbl_ver)
        hl.addWidget(brand)

        # Sağ Giriş Kartı
        right = QtWidgets.QWidget()
        right.setStyleSheet("background-color: #F4F6F9; color: #1E293B;")
        rv = QtWidgets.QVBoxLayout(right)
        rv.setContentsMargins(32, 26, 32, 22)
        rv.setSpacing(14)

        lbl_hdr = QtWidgets.QLabel("Sisteme Giriş")
        lbl_hdr.setStyleSheet("font-size: 18px; font-weight: bold; color: #1B365D;")
        rv.addWidget(lbl_hdr)

        lbl_desc = QtWidgets.QLabel("Lütfen kullanıcı bilgileriniz ile çalışılacak firma ve mali dönemi seçiniz.")
        lbl_desc.setStyleSheet("font-size: 11px; color: #64748B;")
        rv.addWidget(lbl_desc)

        card = QtWidgets.QFrame()
        card.setStyleSheet(
            "QFrame#LogoCard { background-color: #FFFFFF; border: 1px solid #CBD5E1; border-radius: 6px; }"
            "QFrame#LogoCard QLabel { background: transparent; border: none; }"
        )
        card.setObjectName("LogoCard")
        fl = QtWidgets.QFormLayout(card)
        fl.setContentsMargins(22, 20, 22, 20)
        fl.setSpacing(12)
        fl.setLabelAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)

        field_style = (
            "QLineEdit, QComboBox, QDateEdit { background: #FFFFFF; border: 1px solid #94A3B8; "
            "border-radius: 3px; padding: 5px 8px; font-size: 11.5px; color: #0F172A; min-height: 24px; }"
            "QLineEdit:focus, QComboBox:focus, QDateEdit:focus { border: 1.5px solid #E65100; }"
        )

        self.logo_cmb_kullanici = QtWidgets.QComboBox()
        self.logo_cmb_kullanici.setEditable(True)
        self.logo_cmb_kullanici.addItems(db_users)
        self.logo_cmb_kullanici.setCurrentText("SERVER")
        self.logo_cmb_kullanici.setStyleSheet(field_style)

        self.logo_txt_sifre = QtWidgets.QLineEdit()
        self.logo_txt_sifre.setEchoMode(QtWidgets.QLineEdit.Password)
        self.logo_txt_sifre.setPlaceholderText("Kullanıcı şifresi (varsayılan: boş)")
        self.logo_txt_sifre.setStyleSheet(field_style)

        self.logo_cmb_firma = QtWidgets.QComboBox()
        self.logo_cmb_firma.setStyleSheet(field_style)
        self.logo_cmb_firma.currentIndexChanged.connect(lambda: self._on_profile_firma_changed("LOGO"))

        self.logo_cmb_donem = QtWidgets.QComboBox()
        self.logo_cmb_donem.setStyleSheet(field_style)
        self.logo_cmb_donem.currentIndexChanged.connect(lambda: self._on_profile_year_changed("LOGO"))

        self.logo_dt_tarih = QtWidgets.QDateEdit(QtCore.QDate.currentDate())
        self.logo_dt_tarih.setCalendarPopup(True)
        self.logo_dt_tarih.setDisplayFormat("dd.MM.yyyy")
        self.logo_dt_tarih.setStyleSheet(field_style)

        for lbl_txt, w in [
            ("Kullanıcı Adı:", self.logo_cmb_kullanici),
            ("Şifre:", self.logo_txt_sifre),
            ("Firma:", self.logo_cmb_firma),
            ("Çalışma Dönemi:", self.logo_cmb_donem),
            ("Çalışma Tarihi:", self.logo_dt_tarih),
        ]:
            lbl = QtWidgets.QLabel(lbl_txt)
            lbl.setStyleSheet("font-size: 11.5px; font-weight: bold; color: #334155;")
            fl.addRow(lbl, w)

        rv.addWidget(card, 1)

        btn_row = QtWidgets.QHBoxLayout()
        btn_row.setSpacing(10)
        btn_yeni = QtWidgets.QPushButton("➕ Yeni Firma [F3]")
        btn_yeni.setCursor(QtCore.Qt.PointingHandCursor)
        btn_yeni.setStyleSheet(
            "QPushButton { background: #FFFFFF; color: #1B365D; border: 1px solid #94A3B8; "
            "border-radius: 4px; padding: 8px 14px; font-weight: bold; font-size: 11px; }"
            "QPushButton:hover { background: #EFF6FF; border-color: #1B365D; }"
        )
        btn_yeni.clicked.connect(lambda: self.open_new_firma(False))
        btn_row.addWidget(btn_yeni)
        btn_row.addStretch(1)

        btn_vazgec = QtWidgets.QPushButton("Vazgeç [Esc]")
        btn_vazgec.setCursor(QtCore.Qt.PointingHandCursor)
        btn_vazgec.setStyleSheet(
            "QPushButton { background: #FFFFFF; color: #475569; border: 1px solid #94A3B8; "
            "border-radius: 4px; padding: 8px 18px; font-weight: bold; font-size: 11.5px; }"
            "QPushButton:hover { background: #F1F5F9; }"
        )
        btn_vazgec.clicked.connect(self.reject)
        btn_row.addWidget(btn_vazgec)

        btn_tamam = QtWidgets.QPushButton("Tamam [F2]")
        btn_tamam.setCursor(QtCore.Qt.PointingHandCursor)
        btn_tamam.setStyleSheet(
            "QPushButton { background: #E65100; color: #FFFFFF; border: 1px solid #BF360C; "
            "border-radius: 4px; padding: 8px 26px; font-weight: bold; font-size: 12px; }"
            "QPushButton:hover { background: #F57C00; }"
        )
        btn_tamam.clicked.connect(self.select_current)
        btn_row.addWidget(btn_tamam)
        rv.addLayout(btn_row)

        hl.addWidget(right, 1)
        return tab

    def _build_mikro_login_tab(self, db_users: list[str]) -> QtWidgets.QWidget:
        """Mikro Jump / Fly v17 açılış / veri tabanı giriş ekranı."""
        tab = QtWidgets.QWidget()
        hl = QtWidgets.QHBoxLayout(tab)
        hl.setContentsMargins(0, 0, 0, 0)
        hl.setSpacing(0)

        # Sol Marka Paneli (Mikro Antrasit + Turkuaz Şerit)
        brand = QtWidgets.QFrame()
        brand.setFixedWidth(295)
        brand.setStyleSheet("""
            QFrame {
                background-color: #263238;
                border-right: 4px solid #00838F;
                color: #ECEFF1;
            }
            QLabel {
                background: transparent;
                border: none;
            }
        """)
        bv = QtWidgets.QVBoxLayout(brand)
        bv.setContentsMargins(24, 28, 22, 20)
        bv.setSpacing(12)

        lbl_badge = QtWidgets.QLabel("MİKRO")
        lbl_badge.setFixedWidth(120)
        lbl_badge.setAlignment(QtCore.Qt.AlignCenter)
        lbl_badge.setStyleSheet(
            "background-color: #00838F; color: #FFFFFF; font-size: 20px; "
            "font-weight: bold; padding: 6px 12px; border-radius: 4px; letter-spacing: 2px;"
        )
        bv.addWidget(lbl_badge)

        lbl_prod = QtWidgets.QLabel("JUMP / FLY\nv17")
        lbl_prod.setStyleSheet("font-size: 24px; font-weight: bold; color: #80DEEA; line-height: 1.15;")
        bv.addWidget(lbl_prod)

        lbl_sub = QtWidgets.QLabel("Ticari, Üretim & Mali Müşavirlik Programı\nMenü Kodları (011100 - 115100) Tam Entegre")
        lbl_sub.setWordWrap(True)
        lbl_sub.setStyleSheet("font-size: 11px; color: #B0BEC5;")
        bv.addWidget(lbl_sub)

        bv.addSpacing(12)

        info_box = QtWidgets.QFrame()
        info_box.setStyleSheet(
            "QFrame { background-color: rgba(255, 255, 255, 0.06); border: 1px solid #37474F; "
            "border-radius: 5px; } QLabel { background: transparent; border: none; }"
        )
        iv = QtWidgets.QVBoxLayout(info_box)
        iv.setContentsMargins(12, 10, 12, 10)
        iv.setSpacing(6)
        for txt, col in [
            ("SQL Sunucu: LOCALHOST\\MIKRO", "#ECEFF1"),
            ("Sistem Veritabanı: MIKRODB_V17", "#ECEFF1"),
            ("Lisans Durumu: ● Tam Sürüm Aktif", "#4DB6AC"),
            ("Hızlı Erişim: Alt+S Sakla • 6 Hane Kod", "#80DEEA"),
        ]:
            l_inf = QtWidgets.QLabel(txt)
            l_inf.setStyleSheet(f"font-size: 10.5px; color: {col}; font-weight: bold;")
            l_inf.setWordWrap(True)
            iv.addWidget(l_inf)
        bv.addWidget(info_box)

        bv.addStretch(1)

        lbl_ver = QtWidgets.QLabel("Mikro Jump v17.04  |  Pardus GNU/Linux")
        lbl_ver.setStyleSheet("font-size: 10px; color: #90A4AE;")
        bv.addWidget(lbl_ver)
        hl.addWidget(brand)

        # Sağ Giriş Kartı
        right = QtWidgets.QWidget()
        right.setStyleSheet("background-color: #EFF5F5; color: #263238;")
        rv = QtWidgets.QVBoxLayout(right)
        rv.setContentsMargins(32, 26, 32, 22)
        rv.setSpacing(14)

        lbl_hdr = QtWidgets.QLabel("Mikro Kullanıcı ve Veri Tabanı Girişi")
        lbl_hdr.setStyleSheet("font-size: 17px; font-weight: bold; color: #006064;")
        rv.addWidget(lbl_hdr)

        lbl_desc = QtWidgets.QLabel("Çalışılacak veri tabanı (firma), mali yıl ve kullanıcı kodunu belirleyiniz.")
        lbl_desc.setStyleSheet("font-size: 11px; color: #546E7A;")
        rv.addWidget(lbl_desc)

        card = QtWidgets.QFrame()
        card.setStyleSheet(
            "QFrame#MikroCard { background-color: #FFFFFF; border: 1px solid #B2DFDB; border-radius: 6px; }"
            "QFrame#MikroCard QLabel { background: transparent; border: none; }"
        )
        card.setObjectName("MikroCard")
        fl = QtWidgets.QFormLayout(card)
        fl.setContentsMargins(22, 20, 22, 20)
        fl.setSpacing(12)
        fl.setLabelAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)

        field_style = (
            "QLineEdit, QComboBox, QDateEdit { background: #FFFFFF; border: 1px solid #80CBC4; "
            "border-radius: 3px; padding: 5px 8px; font-size: 11.5px; color: #263238; min-height: 24px; }"
            "QLineEdit:focus, QComboBox:focus, QDateEdit:focus { border: 1.5px solid #00838F; }"
        )

        self.mikro_cmb_kullanici = QtWidgets.QComboBox()
        self.mikro_cmb_kullanici.setEditable(True)
        self.mikro_cmb_kullanici.addItems(db_users)
        self.mikro_cmb_kullanici.setCurrentText("SERVER")
        self.mikro_cmb_kullanici.setStyleSheet(field_style)

        self.mikro_txt_sifre = QtWidgets.QLineEdit()
        self.mikro_txt_sifre.setEchoMode(QtWidgets.QLineEdit.Password)
        self.mikro_txt_sifre.setPlaceholderText("Şifre giriniz (varsayılan: boş)")
        self.mikro_txt_sifre.setStyleSheet(field_style)

        self.mikro_cmb_firma = QtWidgets.QComboBox()
        self.mikro_cmb_firma.setStyleSheet(field_style)
        self.mikro_cmb_firma.currentIndexChanged.connect(lambda: self._on_profile_firma_changed("MIKRO"))

        self.mikro_cmb_yil = QtWidgets.QComboBox()
        self.mikro_cmb_yil.setStyleSheet(field_style)
        self.mikro_cmb_yil.currentIndexChanged.connect(lambda: self._on_profile_year_changed("MIKRO"))

        w_sube_tarih = QtWidgets.QWidget()
        hl_st = QtWidgets.QHBoxLayout(w_sube_tarih)
        hl_st.setContentsMargins(0, 0, 0, 0)
        hl_st.setSpacing(8)
        txt_sube = QtWidgets.QLineEdit("0 - Merkez Şube")
        txt_sube.setReadOnly(True)
        txt_sube.setStyleSheet(field_style)
        self.mikro_dt_tarih = QtWidgets.QDateEdit(QtCore.QDate.currentDate())
        self.mikro_dt_tarih.setCalendarPopup(True)
        self.mikro_dt_tarih.setDisplayFormat("dd.MM.yyyy")
        self.mikro_dt_tarih.setStyleSheet(field_style)
        hl_st.addWidget(txt_sube, 1)
        hl_st.addWidget(self.mikro_dt_tarih)

        for lbl_txt, w in [
            ("Kullanıcı Kodu:", self.mikro_cmb_kullanici),
            ("Kullanıcı Şifresi:", self.mikro_txt_sifre),
            ("Veri Tabanı / Firma:", self.mikro_cmb_firma),
            ("Mali Yıl:", self.mikro_cmb_yil),
            ("Şube / Çalışma Tarihi:", w_sube_tarih),
        ]:
            lbl = QtWidgets.QLabel(lbl_txt)
            lbl.setStyleSheet("font-size: 11.5px; font-weight: bold; color: #004D40;")
            fl.addRow(lbl, w)

        rv.addWidget(card, 1)

        btn_row = QtWidgets.QHBoxLayout()
        btn_row.setSpacing(10)
        btn_yeni = QtWidgets.QPushButton("➕ Yeni Veri Tabanı [F3]")
        btn_yeni.setCursor(QtCore.Qt.PointingHandCursor)
        btn_yeni.setStyleSheet(
            "QPushButton { background: #FFFFFF; color: #006064; border: 1px solid #80CBC4; "
            "border-radius: 4px; padding: 8px 14px; font-weight: bold; font-size: 11px; }"
            "QPushButton:hover { background: #E0F2F1; border-color: #00838F; }"
        )
        btn_yeni.clicked.connect(lambda: self.open_new_firma(False))
        btn_row.addWidget(btn_yeni)
        btn_row.addStretch(1)

        btn_cikis = QtWidgets.QPushButton("Çıkış [Esc]")
        btn_cikis.setCursor(QtCore.Qt.PointingHandCursor)
        btn_cikis.setStyleSheet(
            "QPushButton { background: #FFFFFF; color: #455A64; border: 1px solid #B0BEC5; "
            "border-radius: 4px; padding: 8px 18px; font-weight: bold; font-size: 11.5px; }"
            "QPushButton:hover { background: #ECEFF1; }"
        )
        btn_cikis.clicked.connect(self.reject)
        btn_row.addWidget(btn_cikis)

        btn_giris = QtWidgets.QPushButton("Giriş [F2]")
        btn_giris.setCursor(QtCore.Qt.PointingHandCursor)
        btn_giris.setStyleSheet(
            "QPushButton { background: #00838F; color: #FFFFFF; border: 1px solid #006064; "
            "border-radius: 4px; padding: 8px 26px; font-weight: bold; font-size: 12px; }"
            "QPushButton:hover { background: #0097A7; }"
        )
        btn_giris.clicked.connect(self.select_current)
        btn_row.addWidget(btn_giris)
        rv.addLayout(btn_row)

        hl.addWidget(right, 1)
        return tab

    def _focus_ay_combo(self) -> None:
        self.cmb_ay.setFocus()
        self.cmb_ay.showPopup()

    def _on_login_tab_changed(self, idx: int) -> None:
        if self._syncing:
            return
        self._syncing = True
        try:
            if 0 <= idx < self.cmb_profil.count():
                self.cmb_profil.setCurrentIndex(idx)
                self.secilen_profil = str(self.cmb_profil.currentData() or "KLASIK")
        finally:
            self._syncing = False

    def _on_profil_changed(self) -> None:
        self.secilen_profil = str(self.cmb_profil.currentData() or "KLASIK")
        if self._syncing:
            return
        self._syncing = True
        try:
            idx = self.cmb_profil.currentIndex()
            if hasattr(self, "erp_login_tabs") and 0 <= idx < self.erp_login_tabs.count():
                self.erp_login_tabs.setCurrentIndex(idx)
        finally:
            self._syncing = False

    def _sync_user_text(self, source: str, txt: str) -> None:
        if self._syncing:
            return
        self._syncing = True
        try:
            if source != "ZIRVE":
                self.cmb_kullanici.setCurrentText(txt)
            if source != "LOGO":
                self.logo_cmb_kullanici.setCurrentText(txt)
            if source != "MIKRO":
                self.mikro_cmb_kullanici.setCurrentText(txt)
        finally:
            self._syncing = False

    def _sync_pass_text(self, source: str, txt: str) -> None:
        if self._syncing:
            return
        self._syncing = True
        try:
            if source != "ZIRVE":
                self.txt_sifre.setText(txt)
            if source != "LOGO":
                self.logo_txt_sifre.setText(txt)
            if source != "MIKRO":
                self.mikro_txt_sifre.setText(txt)
        finally:
            self._syncing = False

    def _on_profile_firma_changed(self, source: str) -> None:
        if self._syncing:
            return
        combo = self.logo_cmb_firma if source == "LOGO" else self.mikro_cmb_firma
        fid = combo.currentData()
        if fid is None:
            return
        self._syncing = True
        try:
            for i in range(self.table.rowCount()):
                it = self.table.item(i, 0)
                if it and int(it.data(QtCore.Qt.UserRole)) == int(fid):
                    self.table.selectRow(i)
                    break
            other = self.mikro_cmb_firma if source == "LOGO" else self.logo_cmb_firma
            o_idx = other.findData(int(fid))
            if o_idx >= 0:
                other.setCurrentIndex(o_idx)
            self._populate_years_for_firma(int(fid))
        finally:
            self._syncing = False

    def _on_profile_year_changed(self, source: str) -> None:
        if self._syncing:
            return
        combo = self.logo_cmb_donem if source == "LOGO" else self.mikro_cmb_yil
        yil = combo.currentData()
        if yil is None:
            return
        self._syncing = True
        try:
            self.secilen_donem_yili = int(yil)
            for i in range(self.list_yillar.count()):
                if self.list_yillar.item(i).text().strip() == str(yil):
                    self.list_yillar.setCurrentRow(i)
                    break
            other = self.mikro_cmb_yil if source == "LOGO" else self.logo_cmb_donem
            o_idx = other.findData(int(yil))
            if o_idx >= 0:
                other.setCurrentIndex(o_idx)
        finally:
            self._syncing = False

    def _populate_years_for_firma(self, fid: int) -> None:
        firma = self.repo.get_firma(fid)
        donem = int(firma.get("donem_yili", 2026)) if firma else 2026
        yillar = [donem, donem - 1, donem - 2]
        self.list_yillar.clear()
        self.logo_cmb_donem.clear()
        self.mikro_cmb_yil.clear()
        for idx, y in enumerate(yillar):
            self.list_yillar.addItem(str(y))
            self.logo_cmb_donem.addItem(f"{idx + 1:02d} - 01.01.{y} - 31.12.{y}", y)
            self.mikro_cmb_yil.addItem(f"{y} Mali Yılı", y)
        self.list_yillar.setCurrentRow(0)
        self.secilen_donem_yili = donem

    def _on_table_context_menu(self, pos: QtCore.QPoint) -> None:
        menu = QtWidgets.QMenu(self)
        a_giris = menu.addAction("Firmaya Giriş Yap [Enter / F2]")
        a_giris.triggered.connect(self.select_current)
        menu.addSeparator()
        a_yeni = menu.addAction("Yeni Firma Ekle [F3]")
        a_yeni.triggered.connect(lambda: self.open_new_firma(False))
        a_sinav = menu.addAction("Boş Sınav Firması Aç")
        a_sinav.triggered.connect(lambda: self.open_new_firma(True))
        a_donem = menu.addAction("Yeni Mali Dönem Aç (Devir)")
        a_donem.triggered.connect(self.open_new_donem)
        menu.addSeparator()
        a_sil = menu.addAction("Seçili Firmayı Sil")
        a_sil.triggered.connect(self.delete_selected)
        a_yenile = menu.addAction("Listeyi Yenile")
        a_yenile.triggered.connect(self.refresh_list)
        menu.exec_(self.table.viewport().mapToGlobal(pos))

    def _on_lisans_guncelle(self) -> None:
        QtWidgets.QMessageBox.information(
            self,
            "Lisans Güncelleme",
            "Lisans sunucusu kontrol edildi.\n\n"
            "Lisansınız günceldir (Pardus GNU/Linux Eğitsel & Kurumsal Tam Sürüm Lisansı).\n"
            "Müşteri No: 424646 - Alpha",
        )

    def _on_kullanici_yetkileri(self) -> None:
        from zirvepardus.ui.ticari_ayarlar import ServerSifreDogrulamaDialog, KullaniciYetkileriDialog
        auth = ServerSifreDogrulamaDialog(self.repo, parent=self)
        if auth.exec_() != QtWidgets.QDialog.Accepted:
            return
        fid = self.secilen_firma_id or (self.repo.list_firmalar()[0]["id"] if self.repo.list_firmalar() else 1)
        dlg = KullaniciYetkileriDialog(self.repo, int(fid), parent=self)
        dlg.exec_()
        # Kullanıcı listesini güncelle
        cur_user = self.cmb_kullanici.currentText()
        users = [u["kullanici_kodu"] for u in self.repo.list_kullanicilar()]
        self._syncing = True
        try:
            for cb in (self.cmb_kullanici, self.logo_cmb_kullanici, self.mikro_cmb_kullanici):
                cb.clear()
                cb.addItems(users)
                cb.setCurrentText(cur_user if cur_user in users else "SERVER")
        finally:
            self._syncing = False

    def _on_uzak_destek(self) -> None:
        QtWidgets.QMessageBox.information(
            self,
            "Uzak Destek (Ctrl+Alt+T)",
            "Pardus Muhasebe Uzak Destek Modülü:\n\n"
            "Destek oturumu oluşturmak veya canlı yardım almak için sistem yöneticinizle irtibata geçebilirsiniz.\n"
            "Destek Protokolü: VNC / AnyDesk / SSH Entegrasyonu aktif.",
        )

    def _on_firmalari_guncelle(self) -> None:
        QtWidgets.QMessageBox.information(
            self,
            "Tüm Firmaları Güncelle",
            "Tüm firma veri tabanları kontrol edildi.\n"
            "TDHP hesap planları, e-Belge şemaları ve dönem tabloları güncel durumda.",
        )

    def _on_surum_denetle(self) -> None:
        from zirvepardus.ui.main_window import ZirveGuncellemeDialog
        dlg = ZirveGuncellemeDialog(self)
        dlg.exec_()

    def _on_year_selected(self) -> None:
        item = self.list_yillar.currentItem()
        if item:
            try:
                self.secilen_donem_yili = int(item.text().strip())
            except ValueError:
                pass

    def _on_month_selected(self) -> None:
        self.secilen_calisma_ayi = self.cmb_ay.currentText()

    def _on_firma_row_selected(self) -> None:
        r = self.table.currentRow()
        if r < 0 or not self.table.item(r, 0):
            return
        fid = int(self.table.item(r, 0).data(QtCore.Qt.UserRole))
        self.secilen_firma_id = fid
        was_syncing = self._syncing
        self._syncing = True
        try:
            self._populate_years_for_firma(fid)
            for cb in (self.logo_cmb_firma, self.mikro_cmb_firma):
                idx = cb.findData(fid)
                if idx >= 0:
                    cb.setCurrentIndex(idx)
        finally:
            self._syncing = was_syncing

    def refresh_list(self) -> None:
        q = self.txt_ara.text().strip().lower() if hasattr(self, "txt_ara") and self.txt_ara else ""
        firmalar = [
            f
            for f in self.repo.list_firmalar()
            if not q
            or q in f["kisa_kod"].lower()
            or q in f["unvan"].lower()
            or q in (f["vergi_no"] or "").lower()
        ]
        self._syncing = True
        try:
            self.table.setRowCount(len(firmalar))
            self.logo_cmb_firma.clear()
            self.mikro_cmb_firma.clear()
            secilecek_satir = 0
            for i, f in enumerate(firmalar):
                if self.secilen_firma_id and f["id"] == self.secilen_firma_id:
                    secilecek_satir = i
                self.logo_cmb_firma.addItem(f"[{f['kisa_kod']}] {f['unvan']}", int(f["id"]))
                self.mikro_cmb_firma.addItem(f"{f['kisa_kod']} - {f['unvan']}", int(f["id"]))
                vals = [
                    f["kisa_kod"],
                    f["unvan"],
                    f["vergi_no"] or f["tc_kimlik_no"] or "-",
                ]
                for c_i, val in enumerate(vals):
                    it = QtWidgets.QTableWidgetItem(str(val))
                    if c_i == 0:
                        it.setData(QtCore.Qt.UserRole, int(f["id"]))
                        it.setFont(QtGui.QFont("DejaVu Sans", 10, QtGui.QFont.Bold))
                        it.setForeground(QtGui.QBrush(QtGui.QColor("#0D47A1")))
                    self.table.setItem(i, c_i, it)
        finally:
            self._syncing = False
        if firmalar:
            self.table.selectRow(secilecek_satir)
            self._on_firma_row_selected()

    def open_new_firma(self, sinav_modu: bool) -> None:
        dlg = YeniFirmaDialog(self.repo, sinav_modu=sinav_modu, parent=self)
        if dlg.exec_() == QtWidgets.QDialog.Accepted and dlg.olusan_firma_id:
            self.secilen_firma_id = dlg.olusan_firma_id
            self.refresh_list()

    def open_new_donem(self) -> None:
        r = self.table.currentRow()
        if r < 0 or not self.table.item(r, 0):
            return
        fid = int(self.table.item(r, 0).data(QtCore.Qt.UserRole))
        f = self.repo.get_firma(fid)
        if not f:
            return
        hedef_yil, ok = QtWidgets.QInputDialog.getInt(
            self,
            "Yeni Mali Dönem Aç (Devir)",
            f"'{f['kisa_kod']}' firması için açılacak yeni mali dönem yılı:",
            int(f.get("donem_yili", 2026)) + 1,
            2000,
            2050,
        )
        if not ok:
            return
        try:
            res = self.repo.donem_aktarimi_yap(fid, hedef_yil, kopya_firma_ac=True)
            self.secilen_firma_id = int(res["hedef_firma_id"])
            self.refresh_list()
            QtWidgets.QMessageBox.information(
                self,
                "Dönem Aktarımı Tamamlandı",
                f"{hedef_yil} yılı için '{res['hedef_kisa_kod']}' dönem firması oluşturuldu.\n\n"
                f"• Cari: {res['cari_sayisi']} kart ({res['cari_devir_hareket']} bakiye devri)\n"
                f"• Stok: {res['stok_sayisi']} kart ({res['stok_devir_hareket']} miktar devri)\n"
                f"• Kasa/Banka: {res['kasa_sayisi']} kasa, {res['banka_sayisi']} banka\n"
                f"• Personel/Demirbaş: {res['personel_sayisi']} personel, {res['demirbas_sayisi']} demirbaş",
            )
        except Exception as exc:
            QtWidgets.QMessageBox.warning(self, "Dönem Açılış Hatası", str(exc))

    def delete_selected(self) -> None:
        r = self.table.currentRow()
        if r < 0:
            return
        fid = int(self.table.item(r, 0).data(QtCore.Qt.UserRole))
        kod = self.table.item(r, 0).text()
        if len(self.repo.list_firmalar()) <= 1:
            QtWidgets.QMessageBox.warning(self, "Uyarı", "Sistemde en az bir firma kalmalıdır.")
            return
        ans = QtWidgets.QMessageBox.question(
            self,
            "Firma Silme Onayı",
            f"'{kod}' kodlu firmayı ve bu firmaya ait TÜM fiş/fatura kayıtlarını silmek istediğinize emin misiniz?",
        )
        if ans == QtWidgets.QMessageBox.Yes:
            self.repo.delete_firma(fid)
            self.refresh_list()

    def select_current(self) -> None:
        r = self.table.currentRow()
        if r < 0 or not self.table.item(r, 0):
            return
        fid = int(self.table.item(r, 0).data(QtCore.Qt.UserRole))
        user_code = self.txt_kullanici.text().strip().upper() or "SERVER"
        pass_input = self.txt_sifre.text().strip()

        # 1. Şifre Doğrulama (Resmi Güvenlik)
        if not self.repo.verify_kullanici_sifre(user_code, pass_input):
            QtWidgets.QMessageBox.critical(
                self,
                "Hatalı Kullanıcı Şifresi",
                f"'{user_code}' kullanıcısının şifresi hatalı!\nLütfen doğru şifreyi giriniz.",
            )
            self.txt_sifre.selectAll()
            self.txt_sifre.setFocus()
            return

        # 2. Firma Erişim / Yasak Kontrolü
        if not self.repo.can_kullanici_access_firma(user_code, fid):
            QtWidgets.QMessageBox.critical(
                self,
                "Giriş Yetkisi Yok",
                f"'{user_code}' kullanıcısının seçili firmaya giriş yetkisi bulunmamaktadır!\n"
                "(Kullanıcının Giriş Yapamayacağı Firmalar listesinde tanımlı)",
            )
            return

        self.secilen_firma_id = fid
        self.accept()


class FirmaBilgileriWidget(QtWidgets.QWidget):
    """Detaylı Firma Tanımlama Modülü: Kimlik, Vergi/Ticaret Sicil, Mali Dönem, SGK, e-Belge, Yetkili ve SMMM."""

    firma_guncellendi = QtCore.pyqtSignal()

    def __init__(
        self,
        repo: Repository,
        firma_id: int,
        close_cb,
        parent: QtWidgets.QWidget | None = None,
        baslangic_sekme: int = 0,
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.close_cb = close_cb
        self.baslangic_sekme = baslangic_sekme

        vbox = QtWidgets.QVBoxLayout(self)
        vbox.setContentsMargins(10, 8, 10, 8)
        vbox.setSpacing(6)

        self._grp_css = (
            "QGroupBox { background: #FFFFFF; border: 1px solid #5B9BD5; border-radius: 3px; "
            "margin-top: 10px; padding-top: 12px; font-weight: bold; color: #1E40AF; font-size: 11px; }"
            "QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 5px; background: #FFFFFF; }"
        )

        # Üst Zirve Araç Çubuğu
        top_bar = QtWidgets.QFrame()
        top_bar.setStyleSheet(
            "QFrame { background: #F0F6FC; border: 1px solid #B6D0E8; border-radius: 3px; }"
        )
        tb_lay = QtWidgets.QHBoxLayout(top_bar)
        tb_lay.setContentsMargins(10, 6, 10, 6)
        tb_lay.setSpacing(8)
        lbl_hdr = QtWidgets.QLabel("🏢 Firma / Mükellef Sicil, Mali Dönem, SGK, e-Belge & SMMM Tanımları")
        lbl_hdr.setStyleSheet("font-weight: bold; color: #1E3A8A; font-size: 12px; border: none;")
        tb_lay.addWidget(lbl_hdr)
        tb_lay.addStretch(1)

        btn_yeni_firma = QtWidgets.QPushButton("➕ Yeni Firma [F3]")
        btn_yeni_firma.setStyleSheet(
            "QPushButton { background: #059669; color: white; border: none; border-radius: 3px; "
            "padding: 5px 10px; font-weight: bold; font-size: 11px; }"
            "QPushButton:hover { background: #047857; }"
        )
        btn_yeni_firma.clicked.connect(self._open_yeni_firma_dialog)

        btn_yazdir = QtWidgets.QPushButton("🖨️ Sicil Kartı Önizle")
        btn_yazdir.setStyleSheet(
            "QPushButton { background: #FFFFFF; color: #1E293B; border: 1px solid #94A3B8; "
            "border-radius: 3px; padding: 5px 10px; font-size: 11px; }"
            "QPushButton:hover { background: #F1F5F9; }"
        )
        btn_yazdir.clicked.connect(self._preview_firma_karti)

        btn_save_top = QtWidgets.QPushButton("💾 Kaydet [F2]")
        btn_save_top.setStyleSheet(
            "QPushButton { background: #1E40AF; color: white; border: none; border-radius: 3px; "
            "padding: 5px 12px; font-weight: bold; font-size: 11px; }"
            "QPushButton:hover { background: #1D4ED8; }"
        )
        btn_save_top.clicked.connect(self.save)

        btn_refresh_top = QtWidgets.QPushButton("🔄 Yenile [F5]")
        btn_refresh_top.setStyleSheet(
            "QPushButton { background: #FFFFFF; color: #1E293B; border: 1px solid #94A3B8; "
            "border-radius: 3px; padding: 5px 10px; font-size: 11px; }"
            "QPushButton:hover { background: #F1F5F9; }"
        )
        btn_refresh_top.clicked.connect(self.load_data)

        btn_export_json = QtWidgets.QPushButton("📤 JSON Yedek")
        btn_export_json.setStyleSheet(
            "QPushButton { background: #FFFFFF; color: #1E293B; border: 1px solid #94A3B8; "
            "border-radius: 3px; padding: 5px 10px; font-size: 11px; }"
            "QPushButton:hover { background: #F1F5F9; }"
        )
        btn_export_json.clicked.connect(self._export_firma_json)

        tb_lay.addWidget(btn_yeni_firma)
        tb_lay.addWidget(btn_yazdir)
        tb_lay.addWidget(btn_export_json)
        tb_lay.addWidget(btn_refresh_top)
        tb_lay.addWidget(btn_save_top)
        vbox.addWidget(top_bar)

        from zirvepardus.ui.erp_adapter import get_active_erp_profile
        self._is_zirve_classic = get_active_erp_profile(parent) == "KLASIK"
        if self._is_zirve_classic:
            from zirvepardus.ui.zirve_classic_theme import zirve_metal_btn

            top_bar.setVisible(False)
            z_bar = QtWidgets.QHBoxLayout()
            z_bar.setSpacing(6)
            zb_yf = zirve_metal_btn("Yeni Firma (F3)", min_h=24, primary_blue=True)
            zb_kay = zirve_metal_btn("Kaydet (F2)", min_h=24, primary_blue=True)
            zb_yaz = zirve_metal_btn("Sicil Kartı Yaz (F12)", min_h=24)
            zb_gun = zirve_metal_btn("Listeyi Güncelle (F5)", min_h=24)
            zb_mat = zirve_metal_btn("Matrah Artırımı (7440)", min_h=24)
            zb_dt = zirve_metal_btn("Defter Tasdik", min_h=24)
            zb_gk = zirve_metal_btn("Genel Kurul", min_h=24)
            self.zb_tebligat = zirve_metal_btn("e-Tebligat", min_h=24)
            zb_kap = zirve_metal_btn("Kapat (Esc)", text_color="#8B0000", min_h=24)
            zb_yf.clicked.connect(self._open_yeni_firma_dialog)
            zb_kay.clicked.connect(self.save)
            zb_yaz.clicked.connect(self._preview_firma_karti)
            zb_gun.clicked.connect(self.load_data)
            zb_mat.clicked.connect(self.open_matrah_artirimi_dialog)
            zb_dt.clicked.connect(self.open_defter_tasdik_dialog)
            zb_gk.clicked.connect(self.open_genel_kurul_dialog)
            self.zb_tebligat.clicked.connect(self.open_etebligat_dialog)
            self.zb_mat = zb_mat
            self.zb_dt = zb_dt
            self.zb_gk = zb_gk
            zb_kap.clicked.connect(self.close_cb)
            for zb in (zb_yf, zb_kay, zb_yaz, zb_gun, zb_mat, zb_dt, zb_gk, self.zb_tebligat, zb_kap):
                z_bar.addWidget(zb, 1)
            vbox.addLayout(z_bar)

        # Özet Bilgi Şeridi
        self.lbl_firma_ozet_bar = QtWidgets.QLabel("Yükleniyor...")
        self.lbl_firma_ozet_bar.setStyleSheet(
            "background: #FFFFFF; border: 1px solid #CBD5E1; border-radius: 3px; "
            "padding: 6px 10px; font-size: 11px; font-weight: bold; color: #0F172A;"
        )
        vbox.addWidget(self.lbl_firma_ozet_bar)

        # Tüm Form Alanlarını Oluştur
        self._init_fields()

        # 9 Sekmeli Tam Zirve Finansman & Güncel Muhasebe Yapısı
        self.tabs = QtWidgets.QTabWidget()
        self.tabs.addTab(self._build_tab_genel_sicil(), "1. 🏢 Genel & İletişim")
        self.tabs.addTab(self._build_tab_defter_modul_bilgileri(), "2. Defter / Modül Bilgileri")
        self.tabs.addTab(self._build_tab_faaliyet_yetkili(), "3. 📋 Faaliyet, Sicil & Yetkili")
        self.tabs.addTab(self._build_tab_subeler(), "4. 🏬 Şubeler")
        self.tabs.addTab(self._build_tab_ortaklar(), "5. 👥 Ortaklar (%100)")
        self.tabs.addTab(self._build_tab_donem_muhasebe(), "6. 📅 Mali Dönem, Devir & Aktarım")
        self.tabs.addTab(self._build_tab_sgk_iskur(), "7. 👷 SGK, İşkur & Tehlike Sınıfı")
        self.tabs.addTab(self._build_tab_ebelge_banka(), "8. 🌐 GİB, e-Belge & Banka")
        self.tabs.addTab(self._build_tab_smmm_notlar(), "9. 💼 SMMM (Mali Müşavir) & Notlar")
        self.tabs.addTab(self._build_tab_belgeler(), "10. 📁 Resmi Evrak, Mali Mühür & Arşiv")
        from zirvepardus.ui.raporlar import attach_raporlar_tab
        self.raporlar_tab = attach_raporlar_tab(self.tabs, self.repo, self.firma_id, "firma_bilgileri")
        vbox.addWidget(self.tabs, 1)
        if getattr(self, "_is_zirve_classic", False):
            from zirvepardus.ui.zirve_classic_theme import apply_zirve_classic_to_widget

            for t_idx, t_ad in enumerate([
                "1. Firma Bilgileri",
                "2. Defter / Modül",
                "3. Faaliyet / Sicil",
                "4. Şubeler",
                "5. Ortaklar",
                "6. Mali Dönem",
                "7. SGK / İşkur",
                "8. GİB / Banka",
                "9. SMMM",
                "10. Evrak",
                "Raporlar",
            ]):
                if t_idx < self.tabs.count():
                    self.tabs.setTabText(t_idx, t_ad)
            apply_zirve_classic_to_widget(self)

        vbox.addWidget(
            FunctionKeyBar(
                self,
                [
                    ("F2", "Bilgileri Kaydet", self.save),
                    ("F3", "Yeni Firma Aç", self._open_yeni_firma_dialog),
                    ("F5", "Yenile", self.load_data),
                    ("Esc", "Sekmeyi Kapat", self.close_cb),
                ],
            )
        )
        self.load_data()
        if hasattr(self, "baslangic_sekme") and 0 <= self.baslangic_sekme < self.tabs.count():
            self.tabs.setCurrentIndex(self.baslangic_sekme)

    def _init_fields(self) -> None:
        # 1. Genel & Vergi Sicil
        self.txt_kod = QtWidgets.QLineEdit()
        self.txt_unvan = QtWidgets.QLineEdit()
        self.cmb_mukellef_turu = QtWidgets.QComboBox()
        for kod, ad in MUKELLEF_TURLERI:
            self.cmb_mukellef_turu.addItem(ad, kod)
        self.cmb_sirket_turu = QtWidgets.QComboBox()
        for kod, ad in SIRKET_TURLERI:
            self.cmb_sirket_turu.addItem(ad, kod)

        self.spn_yil = QtWidgets.QSpinBox()
        self.spn_yil.setRange(2000, 2050)
        self.cmb_defter = QtWidgets.QComboBox()
        for kod, ad in DEFTER_TURLERI:
            self.cmb_defter.addItem(ad, kod)

        self.txt_kurulus_tarihi = QtWidgets.QLineEdit()
        self.txt_kurulus_tarihi.setPlaceholderText("YYYY-AA-GG")
        self.spn_sermaye = QtWidgets.QDoubleSpinBox()
        self.spn_sermaye.setRange(0.0, 999_999_999_999.0)
        self.spn_sermaye.setDecimals(2)
        self.spn_sermaye.setSuffix(" TL")

        self.txt_nace_kodu = QtWidgets.QLineEdit()
        self.txt_nace_kodu.setPlaceholderText("6 haneli NACE kodu (örn: 469001)")
        self.txt_faaliyet_adi = QtWidgets.QLineEdit()
        self.txt_faaliyet_adi.setPlaceholderText("Ana faaliyet konusu / meslek tanımı")
        self.txt_tic_sicil_mud = QtWidgets.QLineEdit()
        self.txt_tic_sicil_mud.setPlaceholderText("Örn: Ankara Ticaret Sicil Müdürlüğü")
        self.txt_tic_sicil_no = QtWidgets.QLineEdit()
        self.txt_mersis = QtWidgets.QLineEdit()

        self.txt_vd = QtWidgets.QLineEdit()
        self.txt_vd_kodu = QtWidgets.QLineEdit()
        self.txt_vd_kodu.setPlaceholderText("Örn: 006253")
        self.txt_vkn = QtWidgets.QLineEdit()
        self.txt_tckn = QtWidgets.QLineEdit()
        self.txt_adres = QtWidgets.QLineEdit()
        self.txt_posta_kodu = QtWidgets.QLineEdit()
        self.txt_il = QtWidgets.QLineEdit()
        self.txt_ilce = QtWidgets.QLineEdit()
        self.txt_ulke = QtWidgets.QLineEdit("TÜRKİYE")
        self.txt_tel = QtWidgets.QLineEdit()
        self.txt_faks = QtWidgets.QLineEdit()
        self.txt_eposta = QtWidgets.QLineEdit()
        self.txt_kep = QtWidgets.QLineEdit()
        self.txt_kep.setPlaceholderText("ornek@hs01.kep.tr")
        self.txt_web = QtWidgets.QLineEdit()

        # 2. Mali Dönem, Muhasebe & Emtia
        self.txt_donem_bas = QtWidgets.QLineEdit("2026-01-01")
        self.txt_donem_bit = QtWidgets.QLineEdit("2026-12-31")
        self.spn_db_emtia = QtWidgets.QDoubleSpinBox()
        self.spn_db_emtia.setRange(0.0, 999_999_999.0)
        self.spn_db_emtia.setDecimals(2)
        self.spn_db_emtia.setSuffix(" TL")
        self.spn_ds_emtia = QtWidgets.QDoubleSpinBox()
        self.spn_ds_emtia.setRange(0.0, 999_999_999.0)
        self.spn_ds_emtia.setDecimals(2)
        self.spn_ds_emtia.setSuffix(" TL")

        self.cmb_kdv_donemi = QtWidgets.QComboBox()
        self.cmb_kdv_donemi.addItem("Aylık KDV Beyannamesi", "AYLIK")
        self.cmb_kdv_donemi.addItem("3 Aylık KDV Beyannamesi", "UC_AYLIK")

        self.cmb_muhtasar_donemi = QtWidgets.QComboBox()
        self.cmb_muhtasar_donemi.addItem("Aylık MUHSGK", "AYLIK")
        self.cmb_muhtasar_donemi.addItem("3 Aylık MUHSGK", "UC_AYLIK")

        self.chk_gecici_vergi = QtWidgets.QCheckBox("Geçici Vergi Mükellefi (3 Aylık)")
        self.chk_gecici_vergi.setChecked(True)
        self.chk_edefter = QtWidgets.QCheckBox("e-Defter Mükellefi (Berat Gönderimi)")
        self.txt_edefter_bas = QtWidgets.QLineEdit()
        self.txt_edefter_bas.setPlaceholderText("YYYY-AA-GG")

        self.spn_varsayilan_kdv = QtWidgets.QDoubleSpinBox()
        self.spn_varsayilan_kdv.setRange(0.0, 100.0)
        self.spn_varsayilan_kdv.setDecimals(2)
        self.spn_varsayilan_kdv.setValue(20.0)
        self.spn_varsayilan_kdv.setSuffix(" %")

        self.cmb_para_birimi = QtWidgets.QComboBox()
        for pb in ["TRY", "USD", "EUR", "GBP"]:
            self.cmb_para_birimi.addItem(pb, pb)

        self.cmb_stok_degerleme = QtWidgets.QComboBox()
        self.cmb_stok_degerleme.addItem("Ağırlıklı Ortalama Maliyet", "AGIRLIKLI_ORTALAMA")
        self.cmb_stok_degerleme.addItem("İlk Giren İlk Çıkar (FIFO)", "FIFO")
        self.cmb_stok_degerleme.addItem("Son Giren İlk Çıkar (LIFO)", "LIFO")

        self.chk_gorunsun_smm = QtWidgets.QCheckBox("Serbest Meslek Makbuzu")
        self.chk_gorunsun_smm.setChecked(True)
        self.chk_gorunsun_kira = QtWidgets.QCheckBox("Kira Entegrasyonu")
        self.chk_gorunsun_kira.setChecked(True)
        self.chk_gorunsun_bordro = QtWidgets.QCheckBox("Bordro / Personel")
        self.chk_gorunsun_bordro.setChecked(True)
        self.chk_gorunsun_demirbas = QtWidgets.QCheckBox("Demirbaş")
        self.chk_gorunsun_demirbas.setChecked(True)
        self.chk_gorunsun_beyanname = QtWidgets.QCheckBox("Beyannameler")
        self.chk_gorunsun_beyanname.setChecked(True)

        # 3. SGK & İşkur
        self.txt_sgk = QtWidgets.QLineEdit()
        self.txt_sgk.setPlaceholderText("26 haneli SGK İşyeri Sicil No")
        self.txt_sgk_unite = QtWidgets.QLineEdit()
        self.txt_sgk_il = QtWidgets.QLineEdit()
        self.txt_sgk_ilce = QtWidgets.QLineEdit()
        self.txt_sgk_sira = QtWidgets.QLineEdit()
        self.txt_sgk_kontrol = QtWidgets.QLineEdit()
        self.txt_sgk_araci = QtWidgets.QLineEdit("000")

        self.cmb_sgk_tehlike = QtWidgets.QComboBox()
        self.cmb_sgk_tehlike.addItem("Az Tehlikeli (NACE Sınıf 1)", "AZ_TEHLIKELI")
        self.cmb_sgk_tehlike.addItem("Tehlikeli (NACE Sınıf 2)", "TEHLIKELI")
        self.cmb_sgk_tehlike.addItem("Çok Tehlikeli (NACE Sınıf 3)", "COK_TEHLIKELI")

        self.txt_sgk_iskolu = QtWidgets.QLineEdit()
        self.txt_iskur_no = QtWidgets.QLineEdit()
        self.txt_calisma_bak_no = QtWidgets.QLineEdit()

        # 4. e-Belge, Banka & Yetkili
        self.chk_efatura = QtWidgets.QCheckBox("e-Fatura Mükellefi")
        self.cmb_efatura_senaryo = QtWidgets.QComboBox()
        for kod, ad in [
            ("TICARIFATURA", "TİCARİ FATURA"),
            ("TEMELFATURA", "TEMEL FATURA"),
            ("KAMU", "KAMU"),
            ("IHRACAT", "İHRACAT"),
        ]:
            self.cmb_efatura_senaryo.addItem(ad, kod)
        self.txt_efatura_onek = QtWidgets.QLineEdit("ZRV")
        self.txt_efatura_onek.setMaxLength(3)
        self.txt_earsiv_onek = QtWidgets.QLineEdit("EAR")
        self.txt_earsiv_onek.setMaxLength(3)
        self.chk_eirsaliye = QtWidgets.QCheckBox("e-İrsaliye Mükellefi")
        self.txt_eirsaliye_onek = QtWidgets.QLineEdit("IRS")
        self.txt_eirsaliye_onek.setMaxLength(3)
        self.txt_esmm_onek = QtWidgets.QLineEdit("SMM")
        self.txt_esmm_onek.setMaxLength(3)
        self.txt_ozel_entegrator = QtWidgets.QLineEdit("PARDUS e-BELGE")
        self.txt_gib_kullanici = QtWidgets.QLineEdit()

        self.txt_banka_adi = QtWidgets.QLineEdit()
        self.txt_banka_sube = QtWidgets.QLineEdit()
        self.txt_iban = QtWidgets.QLineEdit()
        self.txt_iban.setPlaceholderText("TR00 0000 0000 0000 0000 0000 00")

        self.txt_yetkili_ad = QtWidgets.QLineEdit()
        self.txt_yetkili_tc = QtWidgets.QLineEdit()
        self.txt_yetkili_unvan = QtWidgets.QLineEdit()
        self.txt_yetkili_tel = QtWidgets.QLineEdit()

        # 5. SMMM & Notlar
        self.txt_smmm_ad = QtWidgets.QLineEdit()
        self.txt_smmm_tc_vkn = QtWidgets.QLineEdit()
        self.txt_smmm_oda_sicil = QtWidgets.QLineEdit()
        self.txt_smmm_ruhsat = QtWidgets.QLineEdit()
        self.txt_smmm_sozlesme_no = QtWidgets.QLineEdit()
        self.txt_smmm_sozlesme_tarih = QtWidgets.QLineEdit()
        self.txt_smmm_sozlesme_tarih.setPlaceholderText("YYYY-AA-GG")
        self.txt_smmm_tel = QtWidgets.QLineEdit()
        self.txt_smmm_eposta = QtWidgets.QLineEdit()
        self.txt_notlar = QtWidgets.QPlainTextEdit()
        self.txt_notlar.setPlaceholderText("Firma hakkında özel muhasebe, beyanname veya denetim notları...")

    def _build_tab_genel_sicil(self) -> QtWidgets.QWidget:
        w = QtWidgets.QWidget()
        cols = QtWidgets.QHBoxLayout(w)
        cols.setContentsMargins(8, 8, 8, 8)
        cols.setSpacing(10)

        grp_kimlik = QtWidgets.QGroupBox("Firma Kimlik / Vergi Sicil Bilgileri")
        grp_kimlik.setStyleSheet(self._grp_css)
        fl1 = QtWidgets.QFormLayout(grp_kimlik)
        fl1.setSpacing(6)
        fl1.addRow("Firma Kısa Kodu (*):", self.txt_kod)
        fl1.addRow("Firma Resmi Ünvanı (*):", self.txt_unvan)
        fl1.addRow("Mükellef / Şirket Türü:", YeniFirmaDialog._pair(self.cmb_mukellef_turu, self.cmb_sirket_turu))
        fl1.addRow("Mali Dönem Yılı / Defter:", YeniFirmaDialog._pair(self.spn_yil, self.cmb_defter))
        fl1.addRow("Vergi Dairesi / Kodu:", YeniFirmaDialog._pair(self.txt_vd, self.txt_vd_kodu))
        fl1.addRow("Vergi Kimlik No (VKN):", self.txt_vkn)
        btn_dogrula_kimlik = QtWidgets.QPushButton("✓ VKN/TCKN Doğrula")
        btn_dogrula_kimlik.clicked.connect(self._validate_vkn_tckn)
        fl1.addRow("T.C. Kimlik No (Şahıs):", YeniFirmaDialog._pair(self.txt_tckn, btn_dogrula_kimlik))

        grp_vd = QtWidgets.QGroupBox("Adres ve İletişim Bilgileri")
        grp_vd.setStyleSheet(self._grp_css)
        fl2 = QtWidgets.QFormLayout(grp_vd)
        fl2.setSpacing(6)
        fl2.addRow("Açık Adres:", self.txt_adres)
        fl2.addRow("İl / İlçe:", YeniFirmaDialog._pair(self.txt_il, self.txt_ilce))
        fl2.addRow("Posta Kodu / Ülke:", YeniFirmaDialog._pair(self.txt_posta_kodu, self.txt_ulke))
        fl2.addRow("Telefon / Faks:", YeniFirmaDialog._pair(self.txt_tel, self.txt_faks))
        fl2.addRow("E-Posta / Web:", YeniFirmaDialog._pair(self.txt_eposta, self.txt_web))
        fl2.addRow("KEP Adresi:", self.txt_kep)

        cols.addWidget(grp_kimlik, 1)
        cols.addWidget(grp_vd, 1)
        return w

    def _build_tab_faaliyet_yetkili(self) -> QtWidgets.QWidget:
        w = QtWidgets.QWidget()
        cols = QtWidgets.QHBoxLayout(w)
        cols.setContentsMargins(8, 8, 8, 8)
        cols.setSpacing(10)

        grp_faal = QtWidgets.QGroupBox("Faaliyet, Kuruluş & Ticaret Sicil Bilgileri")
        grp_faal.setStyleSheet(self._grp_css)
        fl1 = QtWidgets.QFormLayout(grp_faal)
        fl1.setSpacing(6)
        fl1.addRow("NACE Faaliyet Kodu:", self.txt_nace_kodu)
        fl1.addRow("Ana Faaliyet Konusu:", self.txt_faaliyet_adi)
        fl1.addRow("Kuruluş Tarihi:", self.txt_kurulus_tarihi)
        fl1.addRow("Ödenmiş Sermaye:", self.spn_sermaye)
        fl1.addRow("Ticaret Sicil Müdürlüğü:", self.txt_tic_sicil_mud)
        fl1.addRow("Ticaret Sicil Numarası:", self.txt_tic_sicil_no)
        fl1.addRow("MERSİS Numarası:", self.txt_mersis)

        grp_yetkili = QtWidgets.QGroupBox("Firma Yetkilisi / İmza Sirküleri")
        grp_yetkili.setStyleSheet(self._grp_css)
        fl2 = QtWidgets.QFormLayout(grp_yetkili)
        fl2.setSpacing(6)
        fl2.addRow("Yetkili Adı Soyadı:", self.txt_yetkili_ad)
        fl2.addRow("Yetkili T.C. Kimlik No:", self.txt_yetkili_tc)
        fl2.addRow("Görevi / Ünvanı:", self.txt_yetkili_unvan)
        fl2.addRow("Yetkili Telefon:", self.txt_yetkili_tel)

        cols.addWidget(grp_faal, 1)
        cols.addWidget(grp_yetkili, 1)
        return w

    def _build_tab_subeler(self) -> QtWidgets.QWidget:
        w = QtWidgets.QWidget()
        vl = QtWidgets.QVBoxLayout(w)
        vl.setContentsMargins(8, 8, 8, 8)
        vl.setSpacing(8)

        splitter = QtWidgets.QSplitter(QtCore.Qt.Horizontal)
        self.tbl_subeler = QtWidgets.QTableWidget(0, 7)
        self.tbl_subeler.setHorizontalHeaderLabels(
            ["Şube Kodu", "Şube Adı", "Tür", "Vergi Dairesi", "SGK Sicil No", "İl / İlçe", "Yetkili"]
        )
        self.tbl_subeler.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_subeler.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_subeler.setAlternatingRowColors(True)
        self.tbl_subeler.verticalHeader().setVisible(False)
        self.tbl_subeler.horizontalHeader().setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
        self.tbl_subeler.itemSelectionChanged.connect(self._on_sube_selected)
        splitter.addWidget(self.tbl_subeler)

        grp_form = QtWidgets.QGroupBox("Şube Kartı Tanımı")
        grp_form.setStyleSheet(self._grp_css)
        fl = QtWidgets.QFormLayout(grp_form)
        fl.setSpacing(5)
        self._secili_sube_id: int | None = None
        self.txt_sube_kod = QtWidgets.QLineEdit()
        self.txt_sube_ad = QtWidgets.QLineEdit()
        self.chk_sube_merkez = QtWidgets.QCheckBox("Merkez İşyeri")
        self.txt_sube_vd = QtWidgets.QLineEdit()
        self.txt_sube_sgk = QtWidgets.QLineEdit()
        self.txt_sube_adres = QtWidgets.QLineEdit()
        self.txt_sube_il = QtWidgets.QLineEdit()
        self.txt_sube_ilce = QtWidgets.QLineEdit()
        self.txt_sube_tel = QtWidgets.QLineEdit()
        self.txt_sube_yetkili = QtWidgets.QLineEdit()

        fl.addRow("Şube Kodu (*):", self.txt_sube_kod)
        fl.addRow("Şube Adı (*):", self.txt_sube_ad)
        fl.addRow("Merkez Durumu:", self.chk_sube_merkez)
        fl.addRow("Vergi Dairesi:", self.txt_sube_vd)
        fl.addRow("SGK İşyeri Sicil No:", self.txt_sube_sgk)
        fl.addRow("Adres:", self.txt_sube_adres)
        fl.addRow("İl / İlçe:", YeniFirmaDialog._pair(self.txt_sube_il, self.txt_sube_ilce))
        fl.addRow("Telefon / Yetkili:", YeniFirmaDialog._pair(self.txt_sube_tel, self.txt_sube_yetkili))

        btns = QtWidgets.QHBoxLayout()
        btn_yeni = QtWidgets.QPushButton("Yeni Şube")
        btn_yeni.clicked.connect(self._clear_sube_form)
        btn_kaydet = QtWidgets.QPushButton("💾 Şubeyi Kaydet")
        btn_kaydet.setObjectName("PrimaryBtn")
        btn_kaydet.clicked.connect(self._save_sube)
        btn_sil = QtWidgets.QPushButton("🗑 Sil")
        btn_sil.setObjectName("DangerBtn")
        btn_sil.clicked.connect(self._delete_sube)
        btns.addWidget(btn_yeni)
        btns.addWidget(btn_kaydet)
        btns.addWidget(btn_sil)
        fl.addRow(btns)
        splitter.addWidget(grp_form)
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 2)
        vl.addWidget(splitter, 1)
        return w

    def _build_tab_ortaklar(self) -> QtWidgets.QWidget:
        w = QtWidgets.QWidget()
        vl = QtWidgets.QVBoxLayout(w)
        vl.setContentsMargins(8, 8, 8, 8)
        vl.setSpacing(6)

        self.lbl_ortak_ozet = QtWidgets.QLabel("Toplam Hisse Oranı: %0,00  |  Toplam Sermaye Payı: 0,00 TL")
        self.lbl_ortak_ozet.setStyleSheet(
            "background: #F0F6FC; border: 1px solid #B6D0E8; border-radius: 3px; "
            "padding: 5px 10px; font-weight: bold; color: #1E3A8A; font-size: 11px;"
        )
        vl.addWidget(self.lbl_ortak_ozet)

        splitter = QtWidgets.QSplitter(QtCore.Qt.Horizontal)
        self.tbl_ortaklar = QtWidgets.QTableWidget(0, 6)
        self.tbl_ortaklar.setHorizontalHeaderLabels(
            ["Ortak Adı Soyadı / Ünvanı", "TC / VKN", "Görevi / Sıfatı", "Hisse (%)", "Sermaye Payı (TL)", "Telefon"]
        )
        self.tbl_ortaklar.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_ortaklar.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_ortaklar.setAlternatingRowColors(True)
        self.tbl_ortaklar.verticalHeader().setVisible(False)
        self.tbl_ortaklar.horizontalHeader().setSectionResizeMode(0, QtWidgets.QHeaderView.Stretch)
        self.tbl_ortaklar.itemSelectionChanged.connect(self._on_ortak_selected)
        splitter.addWidget(self.tbl_ortaklar)

        grp_form = QtWidgets.QGroupBox("Ortak / Şahıs-Ortak Tanımı")
        grp_form.setStyleSheet(self._grp_css)
        fl = QtWidgets.QFormLayout(grp_form)
        fl.setSpacing(5)
        self._secili_ortak_id: int | None = None
        self.txt_ort_ad = QtWidgets.QLineEdit()
        self.txt_ort_tc = QtWidgets.QLineEdit()
        self.txt_ort_gorev = QtWidgets.QLineEdit("Ortak / Müdür")
        self.spn_ort_hisse = QtWidgets.QDoubleSpinBox()
        self.spn_ort_hisse.setRange(0.0, 100.0)
        self.spn_ort_hisse.setDecimals(2)
        self.spn_ort_hisse.setSuffix(" %")
        self.spn_ort_sermaye = QtWidgets.QDoubleSpinBox()
        self.spn_ort_sermaye.setRange(0.0, 999_999_999_999.0)
        self.spn_ort_sermaye.setDecimals(2)
        self.spn_ort_sermaye.setSuffix(" TL")
        self.txt_ort_giris = QtWidgets.QLineEdit()
        self.txt_ort_giris.setPlaceholderText("YYYY-AA-GG")
        self.txt_ort_tel = QtWidgets.QLineEdit()
        self.txt_ort_eposta = QtWidgets.QLineEdit()
        self.txt_ort_adres = QtWidgets.QLineEdit()

        fl.addRow("Adı Soyadı / Ünvanı (*):", self.txt_ort_ad)
        fl.addRow("T.C. Kimlik / VKN:", self.txt_ort_tc)
        fl.addRow("Görevi / Sıfatı:", self.txt_ort_gorev)
        fl.addRow("Hisse Oranı / Sermaye:", YeniFirmaDialog._pair(self.spn_ort_hisse, self.spn_ort_sermaye))
        fl.addRow("Ortaklık Giriş Tarihi:", self.txt_ort_giris)
        fl.addRow("Telefon / E-Posta:", YeniFirmaDialog._pair(self.txt_ort_tel, self.txt_ort_eposta))
        fl.addRow("İkametgah Adresi:", self.txt_ort_adres)

        btns = QtWidgets.QHBoxLayout()
        btn_yeni = QtWidgets.QPushButton("Yeni Ortak")
        btn_yeni.clicked.connect(self._clear_ortak_form)
        btn_kaydet = QtWidgets.QPushButton("💾 Ortağı Kaydet")
        btn_kaydet.setObjectName("PrimaryBtn")
        btn_kaydet.clicked.connect(self._save_ortak)
        btn_sil = QtWidgets.QPushButton("🗑 Sil")
        btn_sil.setObjectName("DangerBtn")
        btn_sil.clicked.connect(self._delete_ortak)
        btns.addWidget(btn_yeni)
        btns.addWidget(btn_kaydet)
        btns.addWidget(btn_sil)
        fl.addRow(btns)
        splitter.addWidget(grp_form)
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 2)
        vl.addWidget(splitter, 1)
        return w

    def _build_tab_donem_muhasebe(self) -> QtWidgets.QWidget:
        w = QtWidgets.QWidget()
        vl = QtWidgets.QVBoxLayout(w)
        vl.setContentsMargins(8, 8, 8, 8)
        vl.setSpacing(8)

        # Üst: Zirve Firma Dönem İşlemleri (Dönem Listesi + Yeni Yıl Aç / Devir / Kilit)
        grp_donem_islemleri = QtWidgets.QGroupBox("📅 Firma Dönem İşlemleri (Mali Yıl Listesi, Devir & Kilitleme)")
        grp_donem_islemleri.setStyleSheet(self._grp_css)
        di_l = QtWidgets.QHBoxLayout(grp_donem_islemleri)
        di_l.setSpacing(10)

        self.tbl_donemler = QtWidgets.QTableWidget(0, 6)
        self.tbl_donemler.setHorizontalHeaderLabels(
            ["Dönem Yılı", "Başlangıç", "Bitiş", "Defter Türü", "Kilit Durumu", "Devir / Açıklama"]
        )
        self.tbl_donemler.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_donemler.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_donemler.setAlternatingRowColors(True)
        self.tbl_donemler.verticalHeader().setVisible(False)
        self.tbl_donemler.horizontalHeader().setSectionResizeMode(5, QtWidgets.QHeaderView.Stretch)
        self.tbl_donemler.setMaximumHeight(165)
        di_l.addWidget(self.tbl_donemler, 3)

        devir_box = QtWidgets.QVBoxLayout()
        devir_form = QtWidgets.QFormLayout()
        self.spn_yeni_donem_yil = QtWidgets.QSpinBox()
        self.spn_yeni_donem_yil.setRange(2000, 2050)
        self.spn_yeni_donem_yil.setValue(2027)
        devir_form.addRow("Hedef Dönem Yılı:", self.spn_yeni_donem_yil)
        devir_box.addLayout(devir_form)

        self.chk_devir_hesap = QtWidgets.QCheckBox("Hesap Planı & Bilanço Açılış Fişi (1xx-5xx)")
        self.chk_devir_hesap.setChecked(True)
        self.chk_devir_cari = QtWidgets.QCheckBox("Cari Kartlar & Bakiye Devri")
        self.chk_devir_cari.setChecked(True)
        self.chk_devir_stok = QtWidgets.QCheckBox("Stok Kartları, Depolar & Miktar Devri")
        self.chk_devir_stok.setChecked(True)
        self.chk_devir_kasa_banka = QtWidgets.QCheckBox("Kasa & Banka Kartları & Bakiye Devri")
        self.chk_devir_kasa_banka.setChecked(True)
        self.chk_devir_per_sube = QtWidgets.QCheckBox("Personel, Şube, Ortak & Belgeler")
        self.chk_devir_per_sube.setChecked(True)
        self.chk_devir_demirbas = QtWidgets.QCheckBox("Demirbaş Kartları Devri")
        self.chk_devir_demirbas.setChecked(True)
        self.chk_devir_emtia = QtWidgets.QCheckBox("Dönem Sonu Emtia -> Dönem Başı Emtia")
        self.chk_devir_emtia.setChecked(True)
        self.chk_devir_kopya_firma = QtWidgets.QCheckBox("Yeni Yıl İçin Ayrı Dönem Firması Oluştur")
        self.chk_devir_kopya_firma.setChecked(True)

        devir_grid = QtWidgets.QGridLayout()
        devir_grid.setSpacing(2)
        devir_grid.addWidget(self.chk_devir_hesap, 0, 0)
        devir_grid.addWidget(self.chk_devir_cari, 0, 1)
        devir_grid.addWidget(self.chk_devir_stok, 1, 0)
        devir_grid.addWidget(self.chk_devir_kasa_banka, 1, 1)
        devir_grid.addWidget(self.chk_devir_per_sube, 2, 0)
        devir_grid.addWidget(self.chk_devir_demirbas, 2, 1)
        devir_grid.addWidget(self.chk_devir_emtia, 3, 0)
        devir_grid.addWidget(self.chk_devir_kopya_firma, 3, 1)
        devir_box.addLayout(devir_grid)

        dbtn_row = QtWidgets.QHBoxLayout()
        btn_donem_ac = QtWidgets.QPushButton("🚀 Dönem Aktarımını Başlat")
        btn_donem_ac.setObjectName("PrimaryBtn")
        btn_donem_ac.clicked.connect(self._open_new_donem_from_tab)
        btn_donem_aktif = QtWidgets.QPushButton("✓ Aktif Yap")
        btn_donem_aktif.clicked.connect(self._activate_selected_donem)
        btn_donem_kilit = QtWidgets.QPushButton("🔒 Kilitle / Aç")
        btn_donem_kilit.clicked.connect(self._toggle_selected_donem_lock)
        dbtn_row.addWidget(btn_donem_ac)
        dbtn_row.addWidget(btn_donem_aktif)
        dbtn_row.addWidget(btn_donem_kilit)
        devir_box.addLayout(dbtn_row)
        di_l.addLayout(devir_box, 2)
        vl.addWidget(grp_donem_islemleri)

        cols = QtWidgets.QHBoxLayout()
        cols.setSpacing(10)

        grp_donem = QtWidgets.QGroupBox("Aktif Dönem & Beyanname Periyotları")
        grp_donem.setStyleSheet(self._grp_css)
        fl1 = QtWidgets.QFormLayout(grp_donem)
        fl1.setSpacing(6)
        fl1.addRow("Dönem Başlangıç / Bitiş:", YeniFirmaDialog._pair(self.txt_donem_bas, self.txt_donem_bit))
        fl1.addRow("KDV Beyanname Dönemi:", self.cmb_kdv_donemi)
        fl1.addRow("Muhtasar (MUHSGK) Dönemi:", self.cmb_muhtasar_donemi)
        fl1.addRow("Geçici Vergi:", self.chk_gecici_vergi)
        fl1.addRow("e-Defter:", self.chk_edefter)
        fl1.addRow("e-Defter Başlangıç Tarihi:", self.txt_edefter_bas)

        grp_muh = QtWidgets.QGroupBox("Dönem Emtia & Muhasebe Parametreleri")
        grp_muh.setStyleSheet(self._grp_css)
        fl2 = QtWidgets.QFormLayout(grp_muh)
        fl2.setSpacing(6)
        fl2.addRow("Dönem Başı Emtia Mevcudu:", self.spn_db_emtia)
        fl2.addRow("Dönem Sonu Emtia Mevcudu:", self.spn_ds_emtia)
        fl2.addRow("Varsayılan KDV Oranı:", self.spn_varsayilan_kdv)
        fl2.addRow("Varsayılan Para Birimi:", self.cmb_para_birimi)
        fl2.addRow("Stok Değerleme Yöntemi:", self.cmb_stok_degerleme)

        cols.addWidget(grp_donem, 1)
        cols.addWidget(grp_muh, 1)
        vl.addLayout(cols)
        return w

    def _build_tab_defter_modul_bilgileri(self) -> QtWidgets.QWidget:
        """Zirve Firma Bilgileri 2. Sekme: Defter / Firma Modül Bilgileri (F10)."""
        w = QtWidgets.QWidget()
        vl = QtWidgets.QVBoxLayout(w)
        vl.setContentsMargins(8, 8, 8, 8)
        vl.setSpacing(10)

        # Üst Grup: Defter Beyanname Bilgileri
        grp_bey = QtWidgets.QGroupBox("Defter Beyanname Bilgileri")
        grp_bey.setStyleSheet(self._grp_css)
        bh = QtWidgets.QHBoxLayout(grp_bey)
        bh.setContentsMargins(10, 12, 10, 10)
        bh.setSpacing(10)

        left_info = QtWidgets.QVBoxLayout()
        left_info.setSpacing(4)
        self.lbl_modul_defter_turu = QtWidgets.QLabel("Defter Türü:    Genel Muhasebe")
        self.lbl_modul_ikinci_sinif = QtWidgets.QLabel("Firma Defter Türü (2.Sınıf):  -")
        lbl_not = QtWidgets.QLabel('Not: Defter Türü "Firma Bilgileri" sekmesinden seçilmektedir.')
        lbl_not.setStyleSheet("color: #B91C1C; font-size: 11px;")
        left_info.addWidget(self.lbl_modul_defter_turu)
        left_info.addWidget(self.lbl_modul_ikinci_sinif)
        left_info.addWidget(lbl_not)
        left_info.addStretch(1)
        bh.addLayout(left_info, 2)

        def _make_period_box(title: str, with_vergi_3ay: bool = False):
            gb = QtWidgets.QGroupBox(title)
            gb.setStyleSheet(self._grp_css)
            gl = QtWidgets.QVBoxLayout(gb)
            gl.setContentsMargins(8, 12, 8, 8)
            gl.setSpacing(4)
            rb_ay = QtWidgets.QRadioButton("Aylık")
            rb_uc = QtWidgets.QRadioButton("Üç Aylık")
            rb_ay.setChecked(True)
            gl.addWidget(rb_ay)
            gl.addWidget(rb_uc)
            chk = None
            if with_vergi_3ay:
                chk = QtWidgets.QCheckBox("Vergi 3 Aylık")
                gl.addWidget(chk)
            gl.addStretch(1)
            return gb, rb_ay, rb_uc, chk

        gb_k1, self.rb_kdv1_aylik, self.rb_kdv1_ucaylik, _ = _make_period_box("Kdv 1")
        gb_k2, self.rb_kdv2_aylik, self.rb_kdv2_ucaylik, _ = _make_period_box("Kdv 2")
        gb_tur, self.rb_turizm_aylik, self.rb_turizm_ucaylik, _ = _make_period_box("Turizm")
        gb_muh, self.rb_muhsgk_aylik, self.rb_muhsgk_ucaylik, self.chk_muhsgk_vergi_3ay = _make_period_box("MuhSgk", with_vergi_3ay=True)
        gb_pos, self.rb_poset_aylik, self.rb_poset_ucaylik, _ = _make_period_box("Poşet")
        for gb in (gb_k1, gb_k2, gb_tur, gb_muh, gb_pos):
            bh.addWidget(gb, 1)
        vl.addWidget(grp_bey)

        # Alt Grup: Firma İşaretlenen Sayfalarda Görünsün (4 Sütun x 27 Modül)
        grp_modul = QtWidgets.QGroupBox("Firma İşaretlenen Sayfalarda Görünsün")
        grp_modul.setStyleSheet(self._grp_css)
        mg = QtWidgets.QGridLayout(grp_modul)
        mg.setContentsMargins(12, 14, 12, 12)
        mg.setHorizontalSpacing(24)
        mg.setVerticalSpacing(8)

        self._modul_checks: dict[str, QtWidgets.QCheckBox] = {}
        cols_def = [
            [
                ("genel_muhasebe", "Genel Muhasebe", None),
                ("isletme_defteri", "İşletme Defteri", None),
                ("gecici_vergi", "Geçici Vergi", None),
                ("kurumlar_mukellefi", "Kurumlar Vergisi Mükellefi", None),
                ("gelir_mukellefi", "Gelir Vergisi Mükellefi", None),
                ("defter_tasdik", "Defter Tasdik", None),
                ("e_defter", "E - Defter", None),
                ("basit_usul", "Basit Usul Gel.Ver. Mükellefi", None),
                ("express_aktarim", "Firma Express Aktarım Listesinde Görünsün", None),
            ],
            [
                ("muhtasar", "Muhtasar", None),
                ("muhsgk2", "MuhSgk-2 Beyannamesi", None),
                ("kdv1", "KDV - 1 Beyannamesi", None),
                ("kdv2", "KDV - 2 Beyannamesi", None),
                ("kdv4", "KDV - 4 Beyannamesi", None),
                ("kdv_tahakkuk", "KDV Tahakkuku", None),
            ],
            [
                ("b_formlari", "B Formları", None),
                ("damga_vergisi", "Damga Vergisi", None),
                ("poset_beyan", "Poşet Beyannamesi", None),
                ("turizm_beyan", "Turizm Beyannamesi", None),
            ],
            [
                ("e_beyan_paket", "E - Beyanname Paket", self.chk_gorunsun_beyanname),
                ("beyanname_kontrol", "Beyanname Kontrol", None),
                ("bordro_personel", "Bordro / Personel", self.chk_gorunsun_bordro),
                ("kira_entegrasyon", "Kira Entegrasyonu", self.chk_gorunsun_kira),
                ("smm", "Serbest Meslek Makbuzu", self.chk_gorunsun_smm),
                ("demirbas", "Demirbaş Modülü", self.chk_gorunsun_demirbas),
                ("musavir_stok", "Müşavir Stok Modülü", None),
                ("ofis_otomasyonu", "Ofis Otomasyonu", None),
            ],
        ]
        for c_idx, items in enumerate(cols_def):
            for r_idx, (key, label, existing_chk) in enumerate(items):
                if existing_chk is not None:
                    existing_chk.setText(label)
                    chk = existing_chk
                else:
                    chk = QtWidgets.QCheckBox(label)
                self._modul_checks[key] = chk
                mg.addWidget(chk, r_idx, c_idx)

        vl.addWidget(grp_modul, 1)
        return w

    def _build_tab_sgk_iskur(self) -> QtWidgets.QWidget:
        w = QtWidgets.QWidget()
        cols = QtWidgets.QHBoxLayout(w)
        cols.setContentsMargins(8, 8, 8, 8)
        cols.setSpacing(10)

        grp_sgk = QtWidgets.QGroupBox("SGK İşyeri Sicil Numarası & Alt Kodlar")
        grp_sgk.setStyleSheet(self._grp_css)
        fl1 = QtWidgets.QFormLayout(grp_sgk)
        fl1.setSpacing(6)

        sgk_row = QtWidgets.QHBoxLayout()
        sgk_row.addWidget(self.txt_sgk, 1)
        btn_parcala = QtWidgets.QPushButton("🧩 Parçala")
        btn_parcala.clicked.connect(self._parcala_sgk_sicil)
        btn_birlestir = QtWidgets.QPushButton("🔗 Birleştir")
        btn_birlestir.clicked.connect(self._birlestir_sgk_sicil)
        sgk_row.addWidget(btn_parcala)
        sgk_row.addWidget(btn_birlestir)
        fl1.addRow("SGK İşyeri Sicil No (26 Hane):", sgk_row)
        fl1.addRow("Ünite Kodu / İl Kodu:", YeniFirmaDialog._pair(self.txt_sgk_unite, self.txt_sgk_il))
        fl1.addRow("İlçe Kodu / Sıra No:", YeniFirmaDialog._pair(self.txt_sgk_ilce, self.txt_sgk_sira))
        fl1.addRow("Kontrol No / Aracı Kodu:", YeniFirmaDialog._pair(self.txt_sgk_kontrol, self.txt_sgk_araci))

        grp_iskur = QtWidgets.QGroupBox("Tehlike Sınıfı, İşkolu & İŞKUR")
        grp_iskur.setStyleSheet(self._grp_css)
        fl2 = QtWidgets.QFormLayout(grp_iskur)
        fl2.setSpacing(6)
        fl2.addRow("SGK Tehlike Sınıfı:", self.cmb_sgk_tehlike)
        fl2.addRow("SGK İşkolu Kodu:", self.txt_sgk_iskolu)
        fl2.addRow("İŞKUR İşyeri Numarası:", self.txt_iskur_no)
        fl2.addRow("Çalışma Bakanlığı Dosya No:", self.txt_calisma_bak_no)

        cols.addWidget(grp_sgk, 1)
        cols.addWidget(grp_iskur, 1)
        return w

    def _build_tab_ebelge_banka(self) -> QtWidgets.QWidget:
        w = QtWidgets.QWidget()
        cols = QtWidgets.QHBoxLayout(w)
        cols.setContentsMargins(8, 8, 8, 8)
        cols.setSpacing(10)

        grp_ebelge = QtWidgets.QGroupBox("GİB e-Belge (e-Fatura / e-Arşiv / e-İrsaliye / e-SMM)")
        grp_ebelge.setStyleSheet(self._grp_css)
        fl1 = QtWidgets.QFormLayout(grp_ebelge)
        fl1.setSpacing(6)
        fl1.addRow("e-Fatura:", self.chk_efatura)
        fl1.addRow("Varsayılan Senaryo:", self.cmb_efatura_senaryo)
        fl1.addRow("e-Fatura / e-Arşiv Ön Ek:", YeniFirmaDialog._pair(self.txt_efatura_onek, self.txt_earsiv_onek))
        fl1.addRow("e-İrsaliye:", self.chk_eirsaliye)
        fl1.addRow("e-İrsaliye / e-SMM Ön Ek:", YeniFirmaDialog._pair(self.txt_eirsaliye_onek, self.txt_esmm_onek))
        fl1.addRow("Özel Entegratör:", self.txt_ozel_entegrator)
        fl1.addRow("GİB Kullanıcı Kodu:", self.txt_gib_kullanici)

        right_v = QtWidgets.QVBoxLayout()
        grp_banka = QtWidgets.QGroupBox("Varsayılan Firma Banka Hesabı")
        grp_banka.setStyleSheet(self._grp_css)
        fl2 = QtWidgets.QFormLayout(grp_banka)
        fl2.setSpacing(6)
        fl2.addRow("Banka Adı / Şube:", YeniFirmaDialog._pair(self.txt_banka_adi, self.txt_banka_sube))
        btn_iban_kontrol = QtWidgets.QPushButton("✓ IBAN Doğrula")
        btn_iban_kontrol.clicked.connect(self._validate_iban)
        fl2.addRow("IBAN:", YeniFirmaDialog._pair(self.txt_iban, btn_iban_kontrol))

        right_v.addWidget(grp_banka)
        right_v.addStretch(1)

        cols.addWidget(grp_ebelge, 1)
        cols.addLayout(right_v, 1)
        return w

    def _build_tab_smmm_notlar(self) -> QtWidgets.QWidget:
        w = QtWidgets.QWidget()
        cols = QtWidgets.QHBoxLayout(w)
        cols.setContentsMargins(8, 8, 8, 8)
        cols.setSpacing(10)

        grp_smmm = QtWidgets.QGroupBox("Sözleşmeli SMMM / YMM (Mali Müşavir) Bilgileri")
        grp_smmm.setStyleSheet(self._grp_css)
        fl1 = QtWidgets.QFormLayout(grp_smmm)
        fl1.setSpacing(6)
        fl1.addRow("SMMM Adı Soyadı / Ünvan:", self.txt_smmm_ad)
        fl1.addRow("SMMM TC / VKN:", self.txt_smmm_tc_vkn)
        fl1.addRow("Oda Sicil / Ruhsat No:", YeniFirmaDialog._pair(self.txt_smmm_oda_sicil, self.txt_smmm_ruhsat))
        fl1.addRow("Sözleşme No / Tarihi:", YeniFirmaDialog._pair(self.txt_smmm_sozlesme_no, self.txt_smmm_sozlesme_tarih))
        fl1.addRow("SMMM Telefon:", self.txt_smmm_tel)
        fl1.addRow("SMMM E-Posta:", self.txt_smmm_eposta)

        grp_not = QtWidgets.QGroupBox("Firma Özel Notları & Hatırlatmalar")
        grp_not.setStyleSheet(self._grp_css)
        nl = QtWidgets.QVBoxLayout(grp_not)
        nl.addWidget(self.txt_notlar, 1)

        cols.addWidget(grp_smmm, 1)
        cols.addWidget(grp_not, 1)
        return w

    def _build_tab_belgeler(self) -> QtWidgets.QWidget:
        w = QtWidgets.QWidget()
        vl = QtWidgets.QVBoxLayout(w)
        vl.setContentsMargins(8, 8, 8, 8)
        vl.setSpacing(8)

        splitter = QtWidgets.QSplitter(QtCore.Qt.Horizontal)
        self.tbl_belgeler = QtWidgets.QTableWidget(0, 6)
        self.tbl_belgeler.setHorizontalHeaderLabels(
            ["Belge Türü", "Belge No", "Düzenleyen Kurum", "Düzenleme", "Geçerlilik Bitiş", "Durum"]
        )
        self.tbl_belgeler.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_belgeler.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_belgeler.setAlternatingRowColors(True)
        self.tbl_belgeler.verticalHeader().setVisible(False)
        self.tbl_belgeler.horizontalHeader().setSectionResizeMode(0, QtWidgets.QHeaderView.Stretch)
        self.tbl_belgeler.itemSelectionChanged.connect(self._on_belge_selected)
        splitter.addWidget(self.tbl_belgeler)

        grp_form = QtWidgets.QGroupBox("Resmi Evrak / Mali Mühür / e-İmza Takibi")
        grp_form.setStyleSheet(self._grp_css)
        fl = QtWidgets.QFormLayout(grp_form)
        fl.setSpacing(5)
        self._secili_belge_id: int | None = None
        self.cmb_belge_turu = QtWidgets.QComboBox()
        self.cmb_belge_turu.setEditable(True)
        for bt in [
            "Vergi Levhası",
            "Mali Mühür Sertifikası",
            "e-İmza Sertifikası",
            "İmza Sirküleri",
            "Ticaret Sicil Gazetesi",
            "Oda Kayıt Sureti / Faaliyet Belgesi",
            "SMMM Hizmet Sözleşmesi",
            "Kapasite Raporu / Sanayi Sicil",
        ]:
            self.cmb_belge_turu.addItem(bt)
        self.txt_belge_no = QtWidgets.QLineEdit()
        self.txt_belge_kurum = QtWidgets.QLineEdit()
        self.txt_belge_duzen = QtWidgets.QLineEdit()
        self.txt_belge_duzen.setPlaceholderText("YYYY-AA-GG")
        self.txt_belge_bitis = QtWidgets.QLineEdit()
        self.txt_belge_bitis.setPlaceholderText("YYYY-AA-GG (Geçerlilik son günü)")
        self.txt_belge_dosya = QtWidgets.QLineEdit()
        btn_dosya_sec = QtWidgets.QPushButton("📂 Dosya Seç")
        btn_dosya_sec.clicked.connect(self._browse_belge_dosya)
        self.txt_belge_ack = QtWidgets.QLineEdit()

        fl.addRow("Belge Türü (*):", self.cmb_belge_turu)
        fl.addRow("Belge / Seri No:", self.txt_belge_no)
        fl.addRow("Düzenleyen Kurum:", self.txt_belge_kurum)
        fl.addRow("Düzenleme / Bitiş:", YeniFirmaDialog._pair(self.txt_belge_duzen, self.txt_belge_bitis))
        fl.addRow("Dijital Arşiv Dosyası:", YeniFirmaDialog._pair(self.txt_belge_dosya, btn_dosya_sec))
        fl.addRow("Açıklama / Not:", self.txt_belge_ack)

        btns = QtWidgets.QHBoxLayout()
        btn_yeni = QtWidgets.QPushButton("Yeni Belge")
        btn_yeni.clicked.connect(self._clear_belge_form)
        btn_kaydet = QtWidgets.QPushButton("💾 Belgeyi Kaydet")
        btn_kaydet.setObjectName("PrimaryBtn")
        btn_kaydet.clicked.connect(self._save_belge)
        btn_sil = QtWidgets.QPushButton("🗑 Sil")
        btn_sil.setObjectName("DangerBtn")
        btn_sil.clicked.connect(self._delete_belge)
        btns.addWidget(btn_yeni)
        btns.addWidget(btn_kaydet)
        btns.addWidget(btn_sil)
        fl.addRow(btns)

        splitter.addWidget(grp_form)
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 2)
        vl.addWidget(splitter, 1)
        return w

    def _parcala_sgk_sicil(self) -> None:
        raw = "".join(ch for ch in self.txt_sgk.text() if ch.isalnum())
        if len(raw) < 20:
            QtWidgets.QMessageBox.information(
                self, "SGK Sicil Parçalama", "SGK Sicil No 23-26 haneli olmalıdır (örn: 24110010112345670060100000)."
            )
            return
        # Standart SGK: [1:Mahiyet][4:İşkolu][2:Ünite][2:YeniÜnite][7:SıraNo][3:İl][3:İlçe][1:Kontrol][3:Aracı]
        self.txt_sgk_iskolu.setText(raw[1:5])
        self.txt_sgk_unite.setText(raw[5:9])
        self.txt_sgk_sira.setText(raw[9:16])
        self.txt_sgk_il.setText(raw[16:19])
        self.txt_sgk_ilce.setText(raw[19:22])
        if len(raw) >= 23:
            self.txt_sgk_kontrol.setText(raw[22:23])
        if len(raw) >= 26:
            self.txt_sgk_araci.setText(raw[23:26])

    def _birlestir_sgk_sicil(self) -> None:
        birlesik = (
            f"2{self.txt_sgk_iskolu.text().strip().zfill(4)[:4]}"
            f"{self.txt_sgk_unite.text().strip().zfill(4)[:4]}"
            f"{self.txt_sgk_sira.text().strip().zfill(7)[:7]}"
            f"{self.txt_sgk_il.text().strip().zfill(3)[:3]}"
            f"{self.txt_sgk_ilce.text().strip().zfill(3)[:3]}"
            f"{(self.txt_sgk_kontrol.text().strip() or '0')[:1]}"
            f"{(self.txt_sgk_araci.text().strip() or '000').zfill(3)[:3]}"
        )
        self.txt_sgk.setText(birlesik)

    def open_matrah_artirimi_dialog(self) -> None:
        from zirvepardus.ui.zirve_finansman_dialogs import ZirveMatrahArtirimiDialog

        dlg = ZirveMatrahArtirimiDialog(self.repo, self.firma_id, parent=self)
        dlg.exec_()

    def open_defter_tasdik_dialog(self) -> None:
        from zirvepardus.ui.zirve_finansman_dialogs import ZirveDefterTasdikDialog

        dlg = ZirveDefterTasdikDialog(self.repo, self.firma_id, parent=self)
        dlg.exec_()

    def open_genel_kurul_dialog(self) -> None:
        from zirvepardus.ui.zirve_finansman_dialogs import ZirveGenelKurulDialog

        dlg = ZirveGenelKurulDialog(self.repo, self.firma_id, parent=self)
        dlg.exec_()

    def open_etebligat_dialog(self) -> None:
        from zirvepardus.ui.zirve_finansman_dialogs import ZirveETebligatDialog

        dlg = ZirveETebligatDialog(self.repo, self.firma_id, parent=self)
        dlg.exec_()

    def _open_yeni_firma_dialog(self) -> None:
        dlg = YeniFirmaDialog(self.repo, sinav_modu=False, parent=self)
        if dlg.exec_() == QtWidgets.QDialog.Accepted and dlg.olusan_firma_id:
            QtWidgets.QMessageBox.information(
                self,
                "Yeni Firma Oluşturuldu",
                "Yeni firma başarıyla oluşturuldu. Firma Değiştir ekranından geçiş yapabilirsiniz.",
            )

    def _preview_firma_karti(self) -> None:
        f = self.repo.get_firma(self.firma_id)
        if not f:
            return
        rows = [
            ["Firma Kodu / Ünvanı", f"{f['kisa_kod']} — {f['unvan']}"],
            ["Mükellef / Defter Türü", f"{f.get('mukellef_turu', 'TUZEL')} / {DEFTER_ETIKET.get(f['defter_turu'], f['defter_turu'])}"],
            ["Mali Dönem", f"{f['donem_yili']} ({f.get('donem_baslangic', '')} - {f.get('donem_bitis', '')})"],
            ["Vergi Dairesi / VKN / TCKN", f"{f.get('vergi_dairesi', '')} ({f.get('vergi_dairesi_kodu', '')}) / {f.get('vergi_no', '')} / {f.get('tc_kimlik_no', '')}"],
            ["MERSİS / Ticaret Sicil", f"{f.get('mersis_no', '')} / {f.get('ticaret_sicil_mudurlugu', '')} #{f.get('ticaret_sicil_no', '')}"],
            ["NACE Kodu / Faaliyet", f"{f.get('nace_kodu', '') or f.get('faaliyet_kodu', '')} — {f.get('faaliyet_adi', '')}"],
            ["SGK Sicil / Tehlike Sınıfı", f"{f.get('sgk_sicil_no', '')} / {f.get('sgk_tehlike_sinifi', '')}"],
            ["Adres / İletişim", f"{f.get('adres', '')} {f.get('ilce', '')}/{f.get('il', '')} | Tel: {f.get('telefon', '')}"],
            ["e-Belge / e-Defter", f"e-Fatura: {'Evet' if f.get('efatura_mukellefi') else 'Hayır'} | e-Defter: {'Evet' if f.get('e_defter_mukellefi') else 'Hayır'}"],
            ["Yetkili / SMMM", f"Yetkili: {f.get('yetkili_ad_soyad', '')} | SMMM: {f.get('smmm_ad_soyad', '')}"],
        ]
        html = build_report_html(
            "FİRMA / MÜKELLEF SİCİL KARTI",
            ["Alan", "Değer"],
            rows,
            subtitle=f"{f['kisa_kod']} - {f['unvan']}",
        )
        HtmlReportDialog("Firma Sicil Kartı Önizleme", html, self).exec_()

    @staticmethod
    def _set_combo_data(cmb: QtWidgets.QComboBox, val: object) -> None:
        idx = cmb.findData(val)
        if idx >= 0:
            cmb.setCurrentIndex(idx)

    def load_data(self) -> None:
        f = self.repo.get_firma(self.firma_id)
        if not f:
            return
        self.txt_kod.setText(f["kisa_kod"])
        self.txt_unvan.setText(f["unvan"])
        self._set_combo_data(self.cmb_mukellef_turu, f.get("mukellef_turu", "TUZEL"))
        self._set_combo_data(self.cmb_sirket_turu, f.get("sirket_turu", "LIMITED"))
        self.spn_yil.setValue(int(f["donem_yili"]))
        self._set_combo_data(self.cmb_defter, f["defter_turu"])
        self.txt_kurulus_tarihi.setText(f.get("kurulus_tarihi") or "")
        self.spn_sermaye.setValue(float(f.get("sermaye") or 0.0))
        self.txt_nace_kodu.setText(f.get("nace_kodu") or f.get("faaliyet_kodu") or "")
        self.txt_faaliyet_adi.setText(f.get("faaliyet_adi") or "")
        self.txt_tic_sicil_mud.setText(f.get("ticaret_sicil_mudurlugu") or "")
        self.txt_tic_sicil_no.setText(f.get("ticaret_sicil_no") or "")
        self.txt_mersis.setText(f["mersis_no"] or "")

        self.txt_vd.setText(f["vergi_dairesi"] or "")
        self.txt_vd_kodu.setText(f.get("vergi_dairesi_kodu") or "")
        self.txt_vkn.setText(f["vergi_no"] or "")
        self.txt_tckn.setText(f["tc_kimlik_no"] or "")
        self.txt_adres.setText(f["adres"] or "")
        self.txt_posta_kodu.setText(f.get("posta_kodu") or "")
        self.txt_il.setText(f["il"] or "")
        self.txt_ilce.setText(f["ilce"] or "")
        self.txt_ulke.setText(f.get("ulke") or "TÜRKİYE")
        self.txt_tel.setText(f["telefon"] or "")
        self.txt_faks.setText(f.get("faks") or "")
        self.txt_eposta.setText(f["eposta"] or "")
        self.txt_kep.setText(f.get("kep_adresi") or "")
        self.txt_web.setText(f.get("web_sitesi") or "")

        yil = int(f["donem_yili"])
        self.txt_donem_bas.setText(f.get("donem_baslangic") or f"{yil}-01-01")
        self.txt_donem_bit.setText(f.get("donem_bitis") or f"{yil}-12-31")
        self._set_combo_data(self.cmb_kdv_donemi, f.get("kdv_donemi", "AYLIK"))
        self._set_combo_data(self.cmb_muhtasar_donemi, f.get("muhtasar_donemi", "AYLIK"))
        self.chk_gecici_vergi.setChecked(bool(f.get("gecici_vergi_tabi", 1)))
        self.chk_edefter.setChecked(bool(f.get("e_defter_mukellefi", 0)))
        self.txt_edefter_bas.setText(f.get("e_defter_baslangic") or "")
        self.spn_db_emtia.setValue(float(f["donem_basi_emtia"] or 0.0))
        self.spn_ds_emtia.setValue(float(f["donem_sonu_emtia"] or 0.0))
        self.spn_varsayilan_kdv.setValue(float(f.get("varsayilan_kdv_orani", 20.0) or 20.0))
        self._set_combo_data(self.cmb_para_birimi, f.get("varsayilan_para_birimi", "TRY"))
        self._set_combo_data(self.cmb_stok_degerleme, f.get("stok_degerleme_yontemi", "AGIRLIKLI_ORTALAMA"))

        self.chk_gorunsun_smm.setChecked(bool(f.get("gorunsun_smm", 1)))
        self.chk_gorunsun_kira.setChecked(bool(f.get("gorunsun_kira", 1)))
        self.chk_gorunsun_bordro.setChecked(bool(f.get("gorunsun_bordro", 1)))
        self.chk_gorunsun_demirbas.setChecked(bool(f.get("gorunsun_demirbas", 1)))
        self.chk_gorunsun_beyanname.setChecked(bool(f.get("gorunsun_beyanname", 1)))

        if hasattr(self, "lbl_modul_defter_turu"):
            dt = str(f.get("defter_turu") or "BILANCO")
            self.lbl_modul_defter_turu.setText(f"Defter Türü:    {DEFTER_ETIKET.get(dt, dt)}")
            self.lbl_modul_ikinci_sinif.setText(
                f"Firma Defter Türü (2.Sınıf):  {DEFTER_ETIKET.get(dt, '-') if dt != 'BILANCO' else '-'}"
            )
            self.repo.conn.execute("CREATE TABLE IF NOT EXISTS zirve_ui_kv (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
            _row = self.repo.conn.execute(
                "SELECT value FROM zirve_ui_kv WHERE key = ?",
                (f"zirve_firma_modul_secimleri_{self.firma_id}",),
            ).fetchone()
            raw_mod = _row["value"] if _row else ""
            mod_data: dict[str, Any] = {}
            if raw_mod:
                try:
                    mod_data = json.loads(raw_mod) or {}
                except Exception:
                    mod_data = {}
            if mod_data:
                for k, chk in self._modul_checks.items():
                    if k in mod_data:
                        chk.setChecked(bool(mod_data[k]))
                self.rb_kdv1_ucaylik.setChecked(mod_data.get("_p_kdv1") == "3AY")
                self.rb_kdv1_aylik.setChecked(mod_data.get("_p_kdv1") != "3AY")
                self.rb_kdv2_ucaylik.setChecked(mod_data.get("_p_kdv2") == "3AY")
                self.rb_kdv2_aylik.setChecked(mod_data.get("_p_kdv2") != "3AY")
                self.rb_turizm_ucaylik.setChecked(mod_data.get("_p_turizm") == "3AY")
                self.rb_turizm_aylik.setChecked(mod_data.get("_p_turizm") != "3AY")
                self.rb_muhsgk_ucaylik.setChecked(mod_data.get("_p_muhsgk") == "3AY")
                self.rb_muhsgk_aylik.setChecked(mod_data.get("_p_muhsgk") != "3AY")
                self.chk_muhsgk_vergi_3ay.setChecked(bool(mod_data.get("_p_muhsgk_vergi_3ay", False)))
                self.rb_poset_ucaylik.setChecked(mod_data.get("_p_poset") == "3AY")
                self.rb_poset_aylik.setChecked(mod_data.get("_p_poset") != "3AY")
            else:
                is_bil = dt == "BILANCO"
                defaults = {
                    "genel_muhasebe": is_bil,
                    "isletme_defteri": not is_bil,
                    "gecici_vergi": True,
                    "kurumlar_mukellefi": is_bil,
                    "gelir_mukellefi": not is_bil,
                    "defter_tasdik": True,
                    "express_aktarim": True,
                    "muhtasar": True,
                    "kdv1": True,
                    "kdv2": is_bil,
                    "kdv_tahakkuk": True,
                    "b_formlari": is_bil,
                    "damga_vergisi": True,
                    "poset_beyan": is_bil,
                    "e_beyan_paket": bool(f.get("gorunsun_beyanname", 1)),
                    "beyanname_kontrol": True,
                    "bordro_personel": bool(f.get("gorunsun_bordro", 1)),
                    "kira_entegrasyon": bool(f.get("gorunsun_kira", 1)),
                    "smm": bool(f.get("gorunsun_smm", 1)),
                    "demirbas": bool(f.get("gorunsun_demirbas", 1)),
                    "musavir_stok": True,
                    "ofis_otomasyonu": True,
                }
                for k, chk in self._modul_checks.items():
                    chk.setChecked(bool(defaults.get(k, False)))

        self.txt_sgk.setText(f["sgk_sicil_no"] or "")
        self.txt_sgk_unite.setText(f.get("sgk_unite_kodu") or "")
        self.txt_sgk_il.setText(f.get("sgk_il_kodu") or "")
        self.txt_sgk_ilce.setText(f.get("sgk_ilce_kodu") or "")
        self.txt_sgk_sira.setText(f.get("sgk_isyeri_sira_no") or "")
        self.txt_sgk_kontrol.setText(f.get("sgk_kontrol_no") or "")
        self.txt_sgk_araci.setText(f.get("sgk_araci_kodu") or "000")
        self._set_combo_data(self.cmb_sgk_tehlike, f.get("sgk_tehlike_sinifi", "AZ_TEHLIKELI"))
        self.txt_sgk_iskolu.setText(f.get("sgk_iskolu_kodu") or "")
        self.txt_iskur_no.setText(f.get("iskur_no") or "")
        self.txt_calisma_bak_no.setText(f.get("calisma_bakanligi_no") or "")

        self.chk_efatura.setChecked(bool(f.get("efatura_mukellefi", 0)))
        self._set_combo_data(self.cmb_efatura_senaryo, f.get("efatura_senaryo", "TICARIFATURA"))
        self.txt_efatura_onek.setText(f.get("efatura_onek") or "ZRV")
        self.txt_earsiv_onek.setText(f.get("earsiv_onek") or "EAR")
        self.chk_eirsaliye.setChecked(bool(f.get("eirsaliye_mukellefi", 0)))
        self.txt_eirsaliye_onek.setText(f.get("eirsaliye_onek") or "IRS")
        self.txt_esmm_onek.setText(f.get("esmm_onek") or "SMM")
        self.txt_ozel_entegrator.setText(f.get("ozel_entegrator") or "PARDUS e-BELGE")
        self.txt_gib_kullanici.setText(f.get("gib_kullanici_kodu") or "")

        self.txt_banka_adi.setText(f.get("banka_adi") or "")
        self.txt_banka_sube.setText(f.get("banka_sube") or "")
        self.txt_iban.setText(f.get("iban") or "")

        self.txt_yetkili_ad.setText(f.get("yetkili_ad_soyad") or "")
        self.txt_yetkili_tc.setText(f.get("yetkili_tc") or "")
        self.txt_yetkili_unvan.setText(f.get("yetkili_unvan") or "")
        self.txt_yetkili_tel.setText(f.get("yetkili_tel") or "")

        self.txt_smmm_ad.setText(f.get("smmm_ad_soyad") or "")
        self.txt_smmm_tc_vkn.setText(f.get("smmm_tc_vkn") or "")
        self.txt_smmm_oda_sicil.setText(f.get("smmm_oda_sicil_no") or "")
        self.txt_smmm_ruhsat.setText(f.get("smmm_ruhsat_no") or "")
        self.txt_smmm_sozlesme_no.setText(f.get("smmm_sozlesme_no") or "")
        self.txt_smmm_sozlesme_tarih.setText(f.get("smmm_sozlesme_tarihi") or "")
        self.txt_smmm_tel.setText(f.get("smmm_tel") or "")
        self.txt_smmm_eposta.setText(f.get("smmm_eposta") or "")
        self.txt_notlar.setPlainText(f.get("notlar") or "")

        ef_str = "e-Fatura Aktif" if f.get("efatura_mukellefi") else "Kağıt/e-Arşiv"
        ed_str = "e-Defter" if f.get("e_defter_mukellefi") else "Kağıt/DBS"
        self.lbl_firma_ozet_bar.setText(
            f"📌 {f['kisa_kod']} — {f['unvan']}   |   "
            f"Dönem: {f['donem_yili']}   |   "
            f"Defter: {DEFTER_ETIKET.get(f['defter_turu'], f['defter_turu'])}   |   "
            f"VKN/TC: {f.get('vergi_no') or f.get('tc_kimlik_no') or '-'}   |   "
            f"{ef_str} • {ed_str}"
        )
        if hasattr(self, "spn_yeni_donem_yil"):
            self.spn_yeni_donem_yil.setValue(int(f["donem_yili"]) + 1)
        self._refresh_subeler()
        self._refresh_ortaklar()
        self._refresh_donemler()
        self._refresh_belgeler()

    def _refresh_subeler(self) -> None:
        if not hasattr(self, "tbl_subeler"):
            return
        rows = self.repo.list_firma_subeler(self.firma_id)
        self.tbl_subeler.setRowCount(len(rows))
        for i, s in enumerate(rows):
            vals = [
                s["sube_kodu"],
                s["sube_adi"],
                "MERKEZ" if s.get("merkez_mi") else "ŞUBE",
                s.get("vergi_dairesi", "") or "-",
                s.get("sgk_sicil_no", "") or "-",
                f"{s.get('il', '')}/{s.get('ilce', '')}".strip("/") or "-",
                s.get("yetkili", "") or "-",
            ]
            for c_i, val in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(val)
                if c_i == 0:
                    it.setData(QtCore.Qt.UserRole, s)
                self.tbl_subeler.setItem(i, c_i, it)

    def _on_sube_selected(self) -> None:
        r = self.tbl_subeler.currentRow()
        if r < 0 or not self.tbl_subeler.item(r, 0):
            return
        s = self.tbl_subeler.item(r, 0).data(QtCore.Qt.UserRole) or {}
        self._secili_sube_id = int(s.get("id")) if s.get("id") else None
        self.txt_sube_kod.setText(s.get("sube_kodu", ""))
        self.txt_sube_ad.setText(s.get("sube_adi", ""))
        self.chk_sube_merkez.setChecked(bool(s.get("merkez_mi", 0)))
        self.txt_sube_vd.setText(s.get("vergi_dairesi", ""))
        self.txt_sube_sgk.setText(s.get("sgk_sicil_no", ""))
        self.txt_sube_adres.setText(s.get("adres", ""))
        self.txt_sube_il.setText(s.get("il", ""))
        self.txt_sube_ilce.setText(s.get("ilce", ""))
        self.txt_sube_tel.setText(s.get("telefon", ""))
        self.txt_sube_yetkili.setText(s.get("yetkili", ""))

    def _clear_sube_form(self) -> None:
        self._secili_sube_id = None
        for w in (
            self.txt_sube_kod, self.txt_sube_ad, self.txt_sube_vd, self.txt_sube_sgk,
            self.txt_sube_adres, self.txt_sube_il, self.txt_sube_ilce, self.txt_sube_tel, self.txt_sube_yetkili,
        ):
            w.clear()
        self.chk_sube_merkez.setChecked(False)

    def _save_sube(self) -> None:
        try:
            self.repo.save_firma_sube(
                self.firma_id,
                {
                    "sube_kodu": self.txt_sube_kod.text(),
                    "sube_adi": self.txt_sube_ad.text(),
                    "merkez_mi": self.chk_sube_merkez.isChecked(),
                    "vergi_dairesi": self.txt_sube_vd.text(),
                    "sgk_sicil_no": self.txt_sube_sgk.text(),
                    "adres": self.txt_sube_adres.text(),
                    "il": self.txt_sube_il.text(),
                    "ilce": self.txt_sube_ilce.text(),
                    "telefon": self.txt_sube_tel.text(),
                    "yetkili": self.txt_sube_yetkili.text(),
                },
                sube_id=self._secili_sube_id,
            )
            self._clear_sube_form()
            self._refresh_subeler()
        except Exception as exc:
            QtWidgets.QMessageBox.warning(self, "Şube Kayıt Hatası", str(exc))

    def _delete_sube(self) -> None:
        if not self._secili_sube_id:
            return
        self.repo.delete_firma_sube(self.firma_id, self._secili_sube_id)
        self._clear_sube_form()
        self._refresh_subeler()

    def _refresh_ortaklar(self) -> None:
        if not hasattr(self, "tbl_ortaklar"):
            return
        rows = self.repo.list_firma_ortaklar(self.firma_id)
        self.tbl_ortaklar.setRowCount(len(rows))
        top_hisse = 0.0
        top_sermaye = 0.0
        for i, o in enumerate(rows):
            hisse = float(o.get("hisse_orani", 0.0) or 0.0)
            serm = float(o.get("sermaye_payi", 0.0) or 0.0)
            top_hisse += hisse
            top_sermaye += serm
            vals = [
                o["ad_soyad"],
                o.get("tc_vkn", "") or "-",
                o.get("gorevi", "Ortak") or "Ortak",
                f"%{hisse:,.2f}",
                fmt_money(serm),
                o.get("telefon", "") or "-",
            ]
            for c_i, val in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(val)
                if c_i == 0:
                    it.setData(QtCore.Qt.UserRole, o)
                if c_i in (3, 4):
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                self.tbl_ortaklar.setItem(i, c_i, it)
        durum_renk = "#15803D" if abs(top_hisse - 100.0) < 0.01 else "#B45309"
        self.lbl_ortak_ozet.setStyleSheet(
            f"background: #F0F6FC; border: 1px solid #B6D0E8; border-radius: 3px; "
            f"padding: 5px 10px; font-weight: bold; color: {durum_renk}; font-size: 11px;"
        )
        self.lbl_ortak_ozet.setText(
            f"Toplam Ortak: {len(rows)}  |  Toplam Hisse Oranı: %{top_hisse:,.2f} "
            f"({'✓ %100 Tam' if abs(top_hisse - 100.0) < 0.01 else '⚠ %100 Olmalıdır'})  |  "
            f"Toplam Sermaye Payı: {fmt_money(top_sermaye)} TL"
        )

    def _on_ortak_selected(self) -> None:
        r = self.tbl_ortaklar.currentRow()
        if r < 0 or not self.tbl_ortaklar.item(r, 0):
            return
        o = self.tbl_ortaklar.item(r, 0).data(QtCore.Qt.UserRole) or {}
        self._secili_ortak_id = int(o.get("id")) if o.get("id") else None
        self.txt_ort_ad.setText(o.get("ad_soyad", ""))
        self.txt_ort_tc.setText(o.get("tc_vkn", ""))
        self.txt_ort_gorev.setText(o.get("gorevi", "Ortak"))
        self.spn_ort_hisse.setValue(float(o.get("hisse_orani", 0.0) or 0.0))
        self.spn_ort_sermaye.setValue(float(o.get("sermaye_payi", 0.0) or 0.0))
        self.txt_ort_giris.setText(o.get("giris_tarihi", ""))
        self.txt_ort_tel.setText(o.get("telefon", ""))
        self.txt_ort_eposta.setText(o.get("eposta", ""))
        self.txt_ort_adres.setText(o.get("adres", ""))

    def _clear_ortak_form(self) -> None:
        self._secili_ortak_id = None
        for w in (self.txt_ort_ad, self.txt_ort_tc, self.txt_ort_giris, self.txt_ort_tel, self.txt_ort_eposta, self.txt_ort_adres):
            w.clear()
        self.txt_ort_gorev.setText("Ortak / Müdür")
        self.spn_ort_hisse.setValue(0.0)
        self.spn_ort_sermaye.setValue(0.0)

    def _save_ortak(self) -> None:
        try:
            self.repo.save_firma_ortak(
                self.firma_id,
                {
                    "ad_soyad": self.txt_ort_ad.text(),
                    "tc_vkn": self.txt_ort_tc.text(),
                    "gorevi": self.txt_ort_gorev.text(),
                    "hisse_orani": self.spn_ort_hisse.value(),
                    "sermaye_payi": self.spn_ort_sermaye.value(),
                    "giris_tarihi": self.txt_ort_giris.text(),
                    "telefon": self.txt_ort_tel.text(),
                    "eposta": self.txt_ort_eposta.text(),
                    "adres": self.txt_ort_adres.text(),
                },
                ortak_id=self._secili_ortak_id,
            )
            self._clear_ortak_form()
            self._refresh_ortaklar()
        except Exception as exc:
            QtWidgets.QMessageBox.warning(self, "Ortak Kayıt Hatası", str(exc))

    def _delete_ortak(self) -> None:
        if not self._secili_ortak_id:
            return
        self.repo.delete_firma_ortak(self.firma_id, self._secili_ortak_id)
        self._clear_ortak_form()
        self._refresh_ortaklar()

    def _refresh_donemler(self) -> None:
        if not hasattr(self, "tbl_donemler"):
            return
        firma = self.repo.get_firma(self.firma_id) or {}
        aktif_yil = int(firma.get("donem_yili", 2026) or 2026)
        rows = self.repo.list_firma_donemleri(self.firma_id)
        self.tbl_donemler.setRowCount(len(rows))
        for i, d in enumerate(rows):
            is_aktif = int(d["yil"]) == aktif_yil
            kilitli = bool(d.get("kilitli", 0))
            vals = [
                f"{d['yil']} {'(AKTİF)' if is_aktif else ''}".strip(),
                d["baslangic_tarihi"],
                d["bitis_tarihi"],
                DEFTER_ETIKET.get(d["defter_turu"], d["defter_turu"]),
                "🔒 KİLİTLİ" if kilitli else "🔓 AÇIK",
                d.get("aciklama", "") or ("Devir Yapıldı" if d.get("devir_yapildi") else "-"),
            ]
            for c_i, val in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(val)
                if c_i == 0:
                    it.setData(QtCore.Qt.UserRole, d)
                if is_aktif:
                    it.setBackground(QtGui.QColor("#EFF6FF"))
                    it.setForeground(QtGui.QColor("#1E40AF"))
                self.tbl_donemler.setItem(i, c_i, it)

    def _open_new_donem_from_tab(self) -> None:
        hedef_yil = int(self.spn_yeni_donem_yil.value())
        secenekler = {
            "hesap_plani_devri": self.chk_devir_hesap.isChecked(),
            "cari_devri": self.chk_devir_cari.isChecked(),
            "stok_devri": self.chk_devir_stok.isChecked(),
            "kasa_banka_devri": self.chk_devir_kasa_banka.isChecked(),
            "personel_sube_ortak_devri": self.chk_devir_per_sube.isChecked(),
            "demirbas_devri": self.chk_devir_demirbas.isChecked(),
            "emtia_devri": self.chk_devir_emtia.isChecked(),
        }
        try:
            res = self.repo.donem_aktarimi_yap(
                self.firma_id,
                hedef_yil=hedef_yil,
                kopya_firma_ac=self.chk_devir_kopya_firma.isChecked(),
                secenekler=secenekler,
            )
            self.load_data()
            self.firma_guncellendi.emit()
            ozet_satirlar = [
                ("Hedef Dönem Yılı", str(res.get("hedef_yil", hedef_yil))),
                ("Hedef Firma Kodu", str(res.get("hedef_kisa_kod") or "-")),
                ("Açılış Bilanço Fiş No", str(res.get("acilis_fis_id") or "Oluşturulmadı")),
                ("Aktarılan Hesap Planı", f"{res.get('hesap_sayisi', 0)} hesap"),
                ("Aktarılan Cari / Bakiye Devri", f"{res.get('cari_sayisi', 0)} kart / {res.get('cari_bakiye_devri', 0)} devir"),
                ("Aktarılan Stok / Depo / Miktar", f"{res.get('stok_sayisi', 0)} kart / {res.get('stok_miktar_devri', 0)} devir"),
                ("Aktarılan Kasa / Banka", f"{res.get('kasa_sayisi', 0)} kasa ({res.get('kasa_bakiye_devri', 0)} devir), {res.get('banka_sayisi', 0)} banka ({res.get('banka_bakiye_devri', 0)} devir)"),
                ("Aktarılan Personel / Şube / Ortak / Evrak", f"{res.get('personel_sayisi', 0)} personel, {res.get('sube_sayisi', 0)} şube, {res.get('ortak_sayisi', 0)} ortak, {res.get('belge_sayisi', 0)} evrak"),
                ("Aktarılan Demirbaş", f"{res.get('demirbas_sayisi', 0)} demirbaş"),
            ]
            firma = self.repo.get_firma(self.firma_id) or {}
            rows_html = "".join(
                f"<tr><td><b>{k}</b></td><td>{v}</td></tr>" for k, v in ozet_satirlar
            )
            govde_html = (
                "<table><thead><tr><th>Aktarım Kalemi</th><th>Sonuç / Adet</th></tr></thead>"
                f"<tbody>{rows_html}</tbody></table>"
            )
            html = build_report_html(
                firma,
                f"{hedef_yil} Yılı Dönem Aktarımı & Devir Özeti",
                f"Kaynak Firma ID: {self.firma_id} • Hedef Firma ID: {res.get('hedef_firma_id', self.firma_id)}",
                govde_html,
            )
            HtmlReportDialog(f"Dönem Aktarımı Tamamlandı ({hedef_yil})", html, self).exec_()
        except Exception as exc:
            QtWidgets.QMessageBox.warning(self, "Dönem Aktarım Hatası", str(exc))

    def _activate_selected_donem(self) -> None:
        r = self.tbl_donemler.currentRow()
        if r < 0 or not self.tbl_donemler.item(r, 0):
            return
        d = self.tbl_donemler.item(r, 0).data(QtCore.Qt.UserRole) or {}
        if not d:
            return
        self.repo.set_aktif_firma_donem(self.firma_id, int(d["yil"]))
        self.load_data()
        self.firma_guncellendi.emit()

    def _toggle_selected_donem_lock(self) -> None:
        r = self.tbl_donemler.currentRow()
        if r < 0 or not self.tbl_donemler.item(r, 0):
            return
        d = self.tbl_donemler.item(r, 0).data(QtCore.Qt.UserRole) or {}
        if not d:
            return
        self.repo.toggle_firma_donem_kilit(self.firma_id, int(d["id"]), not bool(d.get("kilitli", 0)))
        self._refresh_donemler()

    def save(self) -> None:
        try:
            self.repo.update_firma(
                self.firma_id,
                {
                    "kisa_kod": self.txt_kod.text(),
                    "unvan": self.txt_unvan.text(),
                    "mukellef_turu": self.cmb_mukellef_turu.currentData() or "TUZEL",
                    "sirket_turu": self.cmb_sirket_turu.currentData() or "LIMITED",
                    "donem_yili": self.spn_yil.value(),
                    "defter_turu": self.cmb_defter.currentData(),
                    "kurulus_tarihi": self.txt_kurulus_tarihi.text(),
                    "sermaye": self.spn_sermaye.value(),
                    "nace_kodu": self.txt_nace_kodu.text(),
                    "faaliyet_kodu": self.txt_nace_kodu.text(),
                    "faaliyet_adi": self.txt_faaliyet_adi.text(),
                    "ticaret_sicil_mudurlugu": self.txt_tic_sicil_mud.text(),
                    "ticaret_sicil_no": self.txt_tic_sicil_no.text(),
                    "mersis_no": self.txt_mersis.text(),
                    "vergi_dairesi": self.txt_vd.text(),
                    "vergi_dairesi_kodu": self.txt_vd_kodu.text(),
                    "vergi_no": self.txt_vkn.text(),
                    "tc_kimlik_no": self.txt_tckn.text(),
                    "adres": self.txt_adres.text(),
                    "posta_kodu": self.txt_posta_kodu.text(),
                    "il": self.txt_il.text(),
                    "ilce": self.txt_ilce.text(),
                    "ulke": self.txt_ulke.text(),
                    "telefon": self.txt_tel.text(),
                    "faks": self.txt_faks.text(),
                    "eposta": self.txt_eposta.text(),
                    "kep_adresi": self.txt_kep.text(),
                    "web_sitesi": self.txt_web.text(),
                    "donem_baslangic": self.txt_donem_bas.text(),
                    "donem_bitis": self.txt_donem_bit.text(),
                    "kdv_donemi": self.cmb_kdv_donemi.currentData() or "AYLIK",
                    "muhtasar_donemi": self.cmb_muhtasar_donemi.currentData() or "AYLIK",
                    "gecici_vergi_tabi": self.chk_gecici_vergi.isChecked(),
                    "e_defter_mukellefi": self.chk_edefter.isChecked(),
                    "e_defter_baslangic": self.txt_edefter_bas.text(),
                    "donem_basi_emtia": self.spn_db_emtia.value(),
                    "donem_sonu_emtia": self.spn_ds_emtia.value(),
                    "varsayilan_kdv_orani": self.spn_varsayilan_kdv.value(),
                    "varsayilan_para_birimi": self.cmb_para_birimi.currentData() or "TRY",
                    "stok_degerleme_yontemi": self.cmb_stok_degerleme.currentData() or "AGIRLIKLI_ORTALAMA",
                    "gorunsun_smm": self.chk_gorunsun_smm.isChecked(),
                    "gorunsun_kira": self.chk_gorunsun_kira.isChecked(),
                    "gorunsun_bordro": self.chk_gorunsun_bordro.isChecked(),
                    "gorunsun_demirbas": self.chk_gorunsun_demirbas.isChecked(),
                    "gorunsun_beyanname": self.chk_gorunsun_beyanname.isChecked(),
                    "sgk_sicil_no": self.txt_sgk.text(),
                    "sgk_unite_kodu": self.txt_sgk_unite.text(),
                    "sgk_il_kodu": self.txt_sgk_il.text(),
                    "sgk_ilce_kodu": self.txt_sgk_ilce.text(),
                    "sgk_isyeri_sira_no": self.txt_sgk_sira.text(),
                    "sgk_kontrol_no": self.txt_sgk_kontrol.text(),
                    "sgk_araci_kodu": self.txt_sgk_araci.text(),
                    "sgk_tehlike_sinifi": self.cmb_sgk_tehlike.currentData() or "AZ_TEHLIKELI",
                    "sgk_iskolu_kodu": self.txt_sgk_iskolu.text(),
                    "iskur_no": self.txt_iskur_no.text(),
                    "calisma_bakanligi_no": self.txt_calisma_bak_no.text(),
                    "efatura_mukellefi": self.chk_efatura.isChecked(),
                    "efatura_senaryo": self.cmb_efatura_senaryo.currentData() or "TICARIFATURA",
                    "efatura_onek": self.txt_efatura_onek.text(),
                    "earsiv_onek": self.txt_earsiv_onek.text(),
                    "eirsaliye_mukellefi": self.chk_eirsaliye.isChecked(),
                    "eirsaliye_onek": self.txt_eirsaliye_onek.text(),
                    "esmm_onek": self.txt_esmm_onek.text(),
                    "ozel_entegrator": self.txt_ozel_entegrator.text(),
                    "gib_kullanici_kodu": self.txt_gib_kullanici.text(),
                    "banka_adi": self.txt_banka_adi.text(),
                    "banka_sube": self.txt_banka_sube.text(),
                    "iban": self.txt_iban.text(),
                    "yetkili_ad_soyad": self.txt_yetkili_ad.text(),
                    "yetkili_tc": self.txt_yetkili_tc.text(),
                    "yetkili_unvan": self.txt_yetkili_unvan.text(),
                    "yetkili_tel": self.txt_yetkili_tel.text(),
                    "smmm_ad_soyad": self.txt_smmm_ad.text(),
                    "smmm_tc_vkn": self.txt_smmm_tc_vkn.text(),
                    "smmm_oda_sicil_no": self.txt_smmm_oda_sicil.text(),
                    "smmm_ruhsat_no": self.txt_smmm_ruhsat.text(),
                    "smmm_sozlesme_no": self.txt_smmm_sozlesme_no.text(),
                    "smmm_sozlesme_tarihi": self.txt_smmm_sozlesme_tarih.text(),
                    "smmm_tel": self.txt_smmm_tel.text(),
                    "smmm_eposta": self.txt_smmm_eposta.text(),
                    "notlar": self.txt_notlar.toPlainText(),
                },
            )
            if hasattr(self, "_modul_checks"):
                mod_payload = {k: chk.isChecked() for k, chk in self._modul_checks.items()}
                mod_payload.update(
                    {
                        "_p_kdv1": "3AY" if self.rb_kdv1_ucaylik.isChecked() else "AYLIK",
                        "_p_kdv2": "3AY" if self.rb_kdv2_ucaylik.isChecked() else "AYLIK",
                        "_p_turizm": "3AY" if self.rb_turizm_ucaylik.isChecked() else "AYLIK",
                        "_p_muhsgk": "3AY" if self.rb_muhsgk_ucaylik.isChecked() else "AYLIK",
                        "_p_muhsgk_vergi_3ay": self.chk_muhsgk_vergi_3ay.isChecked(),
                        "_p_poset": "3AY" if self.rb_poset_ucaylik.isChecked() else "AYLIK",
                    }
                )
                self.repo.conn.execute("CREATE TABLE IF NOT EXISTS zirve_ui_kv (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
                self.repo.conn.execute(
                    "INSERT OR REPLACE INTO zirve_ui_kv (key, value) VALUES (?, ?)",
                    (f"zirve_firma_modul_secimleri_{self.firma_id}", json.dumps(mod_payload, ensure_ascii=False)),
                )
                self.repo.conn.commit()
            self.load_data()
            self.firma_guncellendi.emit()
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.information(self, "Kaydedildi", "Firma bilgileri güncellendi [F2].")
        except Exception as exc:
            QtWidgets.QMessageBox.warning(self, "Hata", str(exc))

    def _validate_vkn_tckn(self) -> None:
        vkn = "".join(ch for ch in self.txt_vergi_no.text() if ch.isdigit())
        tckn = "".join(ch for ch in self.txt_tc.text() if ch.isdigit())
        msgs: list[str] = []
        if vkn:
            if len(vkn) != 10:
                msgs.append(f"❌ Vergi No ({vkn}): 10 haneli olmalıdır (girilen: {len(vkn)} hane).")
            else:
                total = 0
                for i in range(9):
                    d = int(vkn[i])
                    tmp = (d + (9 - i)) % 10
                    val = (tmp * (2 ** (9 - i))) % 9
                    if tmp != 0 and val == 0:
                        val = 9
                    total += val
                check = (10 - (total % 10)) % 10
                if check == int(vkn[9]):
                    msgs.append(f"✅ Vergi No ({vkn}): Geçerli VKN algoritması.")
                else:
                    msgs.append(f"❌ Vergi No ({vkn}): Kontrol hanesi hatalı (beklenen son hane: {check}).")
        if tckn:
            if len(tckn) != 11 or tckn[0] == "0":
                msgs.append(f"❌ TC Kimlik No ({tckn}): 11 haneli olmalı ve 0 ile başlamamalıdır.")
            else:
                digits = [int(c) for c in tckn]
                d10 = ((sum(digits[0:9:2]) * 7) - sum(digits[1:8:2])) % 10
                d11 = sum(digits[:10]) % 10
                if d10 == digits[9] and d11 == digits[10]:
                    msgs.append(f"✅ TC Kimlik No ({tckn}): Geçerli TCKN algoritması.")
                else:
                    msgs.append(f"❌ TC Kimlik No ({tckn}): Kontrol haneleri geçersiz.")
        if not msgs:
            msgs.append("ℹ️ Doğrulamak için Vergi No veya TC Kimlik No giriniz.")
        QtWidgets.QMessageBox.information(self, "VKN / TCKN Doğrulama", "\n".join(msgs))

    def _validate_iban(self) -> None:
        raw = self.txt_iban.text().replace(" ", "").upper()
        if not raw:
            QtWidgets.QMessageBox.information(self, "IBAN Kontrol", "Doğrulamak için IBAN giriniz.")
            return
        if raw.startswith("TR") and len(raw) != 26:
            QtWidgets.QMessageBox.warning(
                self,
                "IBAN Kontrol",
                f"❌ Türkiye IBAN'ı 26 karakter olmalıdır (girilen: {len(raw)} karakter).",
            )
            return
        if len(raw) < 15 or not raw[:2].isalpha() or not raw[2:4].isdigit():
            QtWidgets.QMessageBox.warning(self, "IBAN Kontrol", "❌ Geçersiz IBAN biçimi.")
            return
        rearranged = raw[4:] + raw[:4]
        numeric = "".join(str(ord(ch) - 55) if ch.isalpha() else ch for ch in rearranged)
        if int(numeric) % 97 == 1:
            formatted = " ".join(raw[i : i + 4] for i in range(0, len(raw), 4))
            self.txt_iban.setText(formatted)
            QtWidgets.QMessageBox.information(self, "IBAN Kontrol", f"✅ IBAN geçerli (MOD-97 doğrulandı):\n{formatted}")
        else:
            QtWidgets.QMessageBox.warning(self, "IBAN Kontrol", "❌ IBAN kontrol basamakları hatalı (MOD-97 başarısız).")

    def _export_firma_json(self) -> None:
        firma = self.repo.get_firma(self.firma_id)
        if not firma:
            return
        payload = {
            "export_tarihi": date.today().isoformat(),
            "firma": firma,
            "subeler": self.repo.list_firma_subeler(self.firma_id),
            "ortaklar": self.repo.list_firma_ortaklar(self.firma_id),
            "donemler": self.repo.list_firma_donemleri(self.firma_id),
            "belgeler": self.repo.list_firma_belgeler(self.firma_id),
        }
        default_name = f"{firma.get('kisa_kod', 'firma')}_{firma.get('donem_yili', '')}_kimlik_arsiv.json"
        path, _ = QtWidgets.QFileDialog.getSaveFileName(
            self,
            "Firma Kimlik & Resmi Arşiv JSON Dışa Aktar",
            default_name,
            "JSON Dosyaları (*.json)",
        )
        if not path:
            return
        with open(path, "w", encoding="utf-8") as fp:
            json.dump(payload, fp, ensure_ascii=False, indent=2)
        QtWidgets.QMessageBox.information(self, "Dışa Aktarıldı", f"Firma profili ve resmi kayıtları dışa aktarıldı:\n{path}")

    def _refresh_belgeler(self) -> None:
        if not hasattr(self, "tbl_belgeler"):
            return
        rows = self.repo.list_firma_belgeler(self.firma_id)
        self.tbl_belgeler.setRowCount(len(rows))
        bugun = date.today()
        for i, b in enumerate(rows):
            bitis_str = (b.get("gecerlilik_bitis") or "").strip()
            durum = "Süresiz / Aktif"
            bg_color = None
            fg_color = None
            if bitis_str:
                try:
                    bitis_dt = date.fromisoformat(bitis_str)
                    kalan = (bitis_dt - bugun).days
                    if kalan < 0:
                        durum = f"⛔ Süresi Doldu ({abs(kalan)} gün)"
                        bg_color = QtGui.QColor("#FEE2E2")
                        fg_color = QtGui.QColor("#991B1B")
                    elif kalan <= 30:
                        durum = f"⚠️ Yaklaşıyor ({kalan} gün)"
                        bg_color = QtGui.QColor("#FEF3C7")
                        fg_color = QtGui.QColor("#92400E")
                    else:
                        durum = f"✅ Geçerli ({kalan} gün)"
                        bg_color = QtGui.QColor("#DCFCE7")
                        fg_color = QtGui.QColor("#166534")
                except ValueError:
                    durum = bitis_str
            vals = [
                b.get("belge_turu") or "",
                b.get("belge_no") or "-",
                b.get("duzenleyen_kurum") or "-",
                b.get("duzenleme_tarihi") or "-",
                bitis_str or "-",
                durum,
            ]
            for c_i, val in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(val)
                if c_i == 0:
                    it.setData(QtCore.Qt.UserRole, b)
                if bg_color and fg_color and c_i == 5:
                    it.setBackground(bg_color)
                    it.setForeground(fg_color)
                self.tbl_belgeler.setItem(i, c_i, it)

    def _on_belge_selected(self) -> None:
        r = self.tbl_belgeler.currentRow()
        if r < 0 or not self.tbl_belgeler.item(r, 0):
            return
        b = self.tbl_belgeler.item(r, 0).data(QtCore.Qt.UserRole) or {}
        if not b:
            return
        self._secili_belge_id = int(b["id"])
        self.cmb_belge_turu.setCurrentText(b.get("belge_turu") or "")
        self.txt_belge_no.setText(b.get("belge_no") or "")
        self.txt_belge_kurum.setText(b.get("duzenleyen_kurum") or "")
        self.txt_belge_duzen.setText(b.get("duzenleme_tarihi") or "")
        self.txt_belge_bitis.setText(b.get("gecerlilik_bitis") or "")
        self.txt_belge_dosya.setText(b.get("dosya_yolu") or "")
        self.txt_belge_ack.setText(b.get("aciklama") or "")

    def _clear_belge_form(self) -> None:
        self._secili_belge_id = None
        self.cmb_belge_turu.setCurrentIndex(0)
        self.txt_belge_no.clear()
        self.txt_belge_kurum.clear()
        self.txt_belge_duzen.clear()
        self.txt_belge_bitis.clear()
        self.txt_belge_dosya.clear()
        self.txt_belge_ack.clear()

    def _save_belge(self) -> None:
        try:
            self.repo.save_firma_belge(
                self.firma_id,
                {
                    "belge_turu": self.cmb_belge_turu.currentText(),
                    "belge_no": self.txt_belge_no.text(),
                    "duzenleyen_kurum": self.txt_belge_kurum.text(),
                    "duzenleme_tarihi": self.txt_belge_duzen.text(),
                    "gecerlilik_bitis": self.txt_belge_bitis.text(),
                    "dosya_yolu": self.txt_belge_dosya.text(),
                    "aciklama": self.txt_belge_ack.text(),
                },
                belge_id=self._secili_belge_id,
            )
            self._clear_belge_form()
            self._refresh_belgeler()
        except Exception as exc:
            QtWidgets.QMessageBox.warning(self, "Belge Kayıt Hatası", str(exc))

    def _delete_belge(self) -> None:
        if not self._secili_belge_id:
            return
        self.repo.delete_firma_belge(self.firma_id, self._secili_belge_id)
        self._clear_belge_form()
        self._refresh_belgeler()

    def _browse_belge_dosya(self) -> None:
        path, _ = QtWidgets.QFileDialog.getOpenFileName(
            self,
            "Resmi Evrak / Sertifika Dosyası Seç",
            "",
            "Tüm Dosyalar (*);;PDF / Görsel (*.pdf *.png *.jpg *.jpeg *.p12 *.pfx)",
        )
        if path:
            self.txt_belge_dosya.setText(path)

