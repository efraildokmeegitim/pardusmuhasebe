"""ZirvePardus Çek ve Senet Bordro Yönetim Modülü.

Bir bordro içerisinde birden fazla çek, birden fazla senet veya karma
(hem çek hem senet) giriş ve çıkış işlemlerini, ağırlıklı ortalama vade
hesabını, cari ve genel muhasebe entegrasyonunu ve resmi A4/PDF bordro
dökümünü sağlar.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any

from PyQt5 import QtCore, QtGui, QtWidgets

from zirvepardus.db.repository import Repository, fmt_money
from zirvepardus.ui.fatura_irsaliye import para_yaziyla
from zirvepardus.ui.widgets import FunctionKeyBar, HtmlReportDialog, build_report_html


EVRAK_TIPLERI = [
    ("MUSTERI_CEKI", "Müşteri Çeki"),
    ("MUSTERI_SENEDI", "Müşteri Senedi"),
    ("FIRMA_CEKI", "Firma Çeki (Kendi)"),
    ("BORC_SENEDI", "Borç Senedi (Kendi)"),
]

BORDRO_TURLERI = [
    ("GIRIS", "Müşteri Çek / Senet Giriş Bordrosu"),
    ("CIKIS_CARI", "Cariye Çıkış / Ciro Bordrosu"),
    ("KENDI_EVRAKIMIZ", "Kendi Çek / Senet Çıkış Bordrosu"),
    ("CIKIS_BANKA_TAHSIL", "Bankaya Tahsil Bordrosu"),
    ("CIKIS_BANKA_TEMINAT", "Bankaya Teminat Bordrosu"),
]


class CekSenetModuleWidget(QtWidgets.QWidget):
    """Zirve Çek ve Senet Bordro & Portföy Yönetim Modülü."""

    veri_degisti = QtCore.pyqtSignal()

    def __init__(
        self,
        repo: Repository,
        firma_id: int,
        close_cb,
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.close_cb = close_cb
        self.secili_bordro_id: int | None = None

        vbox = QtWidgets.QVBoxLayout(self)
        vbox.setContentsMargins(6, 6, 6, 4)
        vbox.setSpacing(6)

        # 1. Mini KPI Kartları
        self._build_kpi_bar(vbox)

        # 2. 3 Sekmeli Mimari
        self.tabs = QtWidgets.QTabWidget()
        self.tabs.currentChanged.connect(self._on_tab_changed)

        self._build_bordro_liste_tab()
        self._build_bordro_giris_tab()
        self._build_portfoy_tab()
        from zirvepardus.ui.raporlar import attach_raporlar_tab
        self.raporlar_tab = attach_raporlar_tab(self.tabs, self.repo, self.firma_id, "cek_senet")

        vbox.addWidget(self.tabs, 1)

        # 3. Kısayol Tuşları Barı
        vbox.addWidget(
            FunctionKeyBar(
                self,
                [
                    ("F2", "Bordroyu Kaydet", self.save_bordro),
                    ("F3", "Satır Ekle", lambda: self.add_kalem_row("MUSTERI_CEKI")),
                    ("F4", "Bordro Düzenle", self.edit_selected_bordro),
                    ("F5", "Yenile", self.refresh_all),
                    ("F8", "Bordro Yazdır", self.print_selected_bordro),
                    ("Esc", "Modülü Kapat", self.close_cb),
                ],
            )
        )

        from zirvepardus.ui.erp_adapter import attach_erp_strip
        attach_erp_strip(
            self,
            vbox,
            "cek_senet",
            on_new=lambda: self.add_kalem_row("MUSTERI_CEKI"),
            on_save=self.save_bordro,
            on_guide=self.edit_selected_bordro,
            f9_actions=[
                ("Bordroyu Kaydet", self.save_bordro),
                ("Portföy Listesi", lambda: self.tabs.setCurrentIndex(2)),
                ("Bordro Yazdır", self.print_selected_bordro),
            ],
            show_evrak_seri=True,
        )

        from zirvepardus.ui.erp_adapter import get_active_erp_profile
        if get_active_erp_profile(parent) == "KLASIK":
            from zirvepardus.ui.zirve_classic_theme import apply_zirve_classic_to_widget, zirve_metal_btn

            # Modern KPI kartlarını gizle (referansları koruyarak)
            for kpi_d in (self.lbl_kpi_cek, self.lbl_kpi_senet, self.lbl_kpi_tahsil, self.lbl_kpi_ciro):
                kpi_d["widget"].setVisible(False)

            # Sekme başlıklarındaki emojileri temizle
            for t_idx, t_ad in enumerate([
                "1. Çek / Senet Bordroları",
                "2. Yeni Bordro Girişi (Çoklu Çek/Senet)",
                "3. Bireysel Çek / Senet Portföyü",
                "Raporlar",
            ]):
                if t_idx < self.tabs.count():
                    self.tabs.setTabText(t_idx, t_ad)

            z_grid = QtWidgets.QGridLayout()
            z_grid.setHorizontalSpacing(8)
            z_grid.setVerticalSpacing(4)
            b_gir = zirve_metal_btn("Çek / Senet Girişi (F4)", min_h=24, primary_blue=True)
            b_cik = zirve_metal_btn("Çek / Senet Çıkışı (F7)", min_h=24)
            b_dur = zirve_metal_btn("Durum Değiştirme (F11)", min_h=24)
            b_kap = zirve_metal_btn("Kapat (Esc)", text_color="#8B0000", min_h=24)
            b_bul = zirve_metal_btn("Bordro Bul", min_h=24)
            b_inc = zirve_metal_btn("Bordro İncele", min_h=24)
            b_duz = zirve_metal_btn("Bordro Düzelt", min_h=24)
            b_sil = zirve_metal_btn("Bordro Sil (Ctrl+Del)", min_h=24)

            b_gir.clicked.connect(lambda: (self.tabs.setCurrentIndex(1), self.add_kalem_row("MUSTERI_CEKI")))
            b_cik.clicked.connect(lambda: self.tabs.setCurrentIndex(1))
            b_dur.clicked.connect(self.open_durum_degistirme_dialog)
            self.b_dur = b_dur
            b_kap.clicked.connect(self.close_cb)
            b_bul.clicked.connect(lambda: self.tabs.setCurrentIndex(0))
            b_inc.clicked.connect(self.edit_selected_bordro)
            b_duz.clicked.connect(self.edit_selected_bordro)
            b_sil.clicked.connect(self.refresh_all)
            for c_i, b in enumerate((b_gir, b_cik, b_dur, b_kap)):
                z_grid.addWidget(b, 0, c_i)
            for c_i, b in enumerate((b_bul, b_inc, b_duz, b_sil)):
                z_grid.addWidget(b, 1, c_i)
            vbox.insertLayout(0, z_grid)

            # En alt 3'lü klasik Zirve kırmızı buton şeridi (yt_moduller/ceksenet/f1.png)
            z_bot = QtWidgets.QHBoxLayout()
            z_bot.setSpacing(12)
            self.zb_cs_yazdir = zirve_metal_btn("Çek / Senet Yazdır (F12)", text_color="#8B0000", min_h=24)
            self.zb_bordro_yaz = zirve_metal_btn("Bordro Yaz (Alt+Y)", text_color="#8B0000", min_h=24)
            self.zb_raporlar = zirve_metal_btn("Raporlar (F5)", text_color="#8B0000", min_h=24)
            self.zb_cs_yazdir.clicked.connect(self.print_selected_bordro)
            self.zb_bordro_yaz.clicked.connect(self.print_selected_bordro)
            self.zb_raporlar.clicked.connect(lambda: self.tabs.setCurrentIndex(3))
            for zb in (self.zb_cs_yazdir, self.zb_bordro_yaz, self.zb_raporlar):
                z_bot.addWidget(zb, 1)
            vbox.addLayout(z_bot)

            apply_zirve_classic_to_widget(self, primary_table=self.tbl_bordrolar)

        self.refresh_all()

    # ------------------------------------------------------------------
    # ÜST KPI KARTLARI
    # ------------------------------------------------------------------
    def _build_kpi_bar(self, layout: QtWidgets.QVBoxLayout) -> None:
        grid = QtWidgets.QHBoxLayout()
        grid.setSpacing(6)

        self.lbl_kpi_cek = self._create_kpi_card("💳 PORTFÖYDEKİ ÇEKLER (101)", "0,00 ₺", "0 Adet", "#0284C7")
        self.lbl_kpi_senet = self._create_kpi_card("📜 PORTFÖYDEKİ SENETLER (121)", "0,00 ₺", "0 Adet", "#7C3AED")
        self.lbl_kpi_tahsil = self._create_kpi_card("🏦 TAHSİLDEKİ EVRAKLAR", "0,00 ₺", "0 Adet", "#D97706")
        self.lbl_kpi_ciro = self._create_kpi_card("🔄 CİRO / ÖDENENLER", "0,00 ₺", "0 Adet", "#059669")

        grid.addWidget(self.lbl_kpi_cek["widget"])
        grid.addWidget(self.lbl_kpi_senet["widget"])
        grid.addWidget(self.lbl_kpi_tahsil["widget"])
        grid.addWidget(self.lbl_kpi_ciro["widget"])

        layout.addLayout(grid)

    def _create_kpi_card(self, title: str, val: str, sub: str, color: str) -> dict[str, Any]:
        w = QtWidgets.QFrame()
        w.setObjectName("ZirveCekKpi")
        w.setStyleSheet(
            f"QFrame#ZirveCekKpi {{ background: #FFFFFF; border: 1px solid #C2CEDB; border-top: 3px solid {color}; border-radius: 3px; }}"
        )
        l = QtWidgets.QVBoxLayout(w)
        l.setContentsMargins(10, 6, 10, 6)
        l.setSpacing(2)

        t_lbl = QtWidgets.QLabel(title)
        t_lbl.setStyleSheet("border: none; background: transparent; font-size: 10px; font-weight: bold; color: #475569;")

        v_lbl = QtWidgets.QLabel(val)
        v_lbl.setStyleSheet(f"border: none; background: transparent; font-size: 14px; font-weight: bold; color: {color};")

        s_lbl = QtWidgets.QLabel(sub)
        s_lbl.setStyleSheet("border: none; background: transparent; font-size: 10px; color: #64748B;")

        l.addWidget(t_lbl)
        l.addWidget(v_lbl)
        l.addWidget(s_lbl)
        return {"widget": w, "val": v_lbl, "sub": s_lbl}

    # ------------------------------------------------------------------
    # SEKME 1: ÇEK / SENET BORDROLARI (LİSTE)
    # ------------------------------------------------------------------
    def _build_bordro_liste_tab(self) -> None:
        page = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(page)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(6)

        # Üst Araç Çubuğu
        tb = QtWidgets.QHBoxLayout()
        tb.setSpacing(6)

        tb.addWidget(QtWidgets.QLabel("Bordro Türü:"))
        self.cmb_filter_tur = QtWidgets.QComboBox()
        self.cmb_filter_tur.addItem("★ Tümü (Giriş & Çıkış)", "TUMU")
        for k, v in BORDRO_TURLERI:
            self.cmb_filter_tur.addItem(v, k)
        self.cmb_filter_tur.currentIndexChanged.connect(self.refresh_bordrolar)
        tb.addWidget(self.cmb_filter_tur)

        tb.addWidget(QtWidgets.QLabel("Arama:"))
        self.txt_ara_bordro = QtWidgets.QLineEdit()
        self.txt_ara_bordro.setPlaceholderText("Bordro No veya Cari Ünvan ara... [F3]")
        self.txt_ara_bordro.textChanged.connect(self._filter_bordro_table)
        tb.addWidget(self.txt_ara_bordro)

        btn_yeni = QtWidgets.QPushButton("➕ Yeni Bordro [F2]")
        btn_yeni.setObjectName("PrimaryBtn")
        btn_yeni.clicked.connect(self.new_bordro_form)
        tb.addWidget(btn_yeni)

        btn_incele = QtWidgets.QPushButton("🔍 İncele / Düzenle [F4]")
        btn_incele.clicked.connect(self.edit_selected_bordro)
        tb.addWidget(btn_incele)

        btn_yazdir = QtWidgets.QPushButton("🖨️ Yazdır (A4/PDF) [F8]")
        btn_yazdir.clicked.connect(self.print_selected_bordro)
        tb.addWidget(btn_yazdir)

        btn_sil = QtWidgets.QPushButton("🗑️ Bordro Sil")
        btn_sil.setObjectName("DangerBtn")
        btn_sil.clicked.connect(self.delete_selected_bordro)
        tb.addWidget(btn_sil)

        tb.addStretch(1)
        layout.addLayout(tb)

        # Bordro Tablosu
        self.tbl_bordrolar = QtWidgets.QTableWidget(0, 9)
        self.tbl_bordrolar.setHorizontalHeaderLabels([
            "Bordro No", "Tarih", "Bordro Türü", "Cari Hesap",
            "Çek Sayısı", "Senet Sayısı", "Toplam Evrak", "Ortalama Vade", "Toplam Tutar (TL)"
        ])
        self.tbl_bordrolar.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_bordrolar.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_bordrolar.setAlternatingRowColors(True)
        self.tbl_bordrolar.verticalHeader().setVisible(False)
        self.tbl_bordrolar.horizontalHeader().setMinimumSectionSize(80)
        self.tbl_bordrolar.horizontalHeader().setSectionResizeMode(3, QtWidgets.QHeaderView.Stretch)
        for col_idx, col_w in [(0, 100), (1, 95), (2, 130), (4, 85), (5, 90), (6, 95), (7, 105), (8, 135)]:
            self.tbl_bordrolar.setColumnWidth(col_idx, col_w)
        self.tbl_bordrolar.doubleClicked.connect(self.edit_selected_bordro)
        self.tbl_bordrolar.setContextMenuPolicy(QtCore.Qt.ContextMenuPolicy.CustomContextMenu)
        self.tbl_bordrolar.customContextMenuRequested.connect(self._on_bordrolar_context_menu)
        layout.addWidget(self.tbl_bordrolar, 1)

        self.tabs.addTab(page, "📋 1. Çek / Senet Bordroları")

    # ------------------------------------------------------------------
    # SEKME 2: ÇOKLU ÇEK & SENET BORDRO GİRİŞİ
    # ------------------------------------------------------------------
    def _build_bordro_giris_tab(self) -> None:
        page = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(page)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(6)

        # Başlık Bilgileri Grubu
        grp_hdr = QtWidgets.QGroupBox("Bordro Üst Bilgileri")
        gl = QtWidgets.QGridLayout(grp_hdr)
        gl.setContentsMargins(8, 8, 8, 8)
        gl.setSpacing(8)

        self.txt_bordro_no = QtWidgets.QLineEdit()
        self.txt_bordro_no.setPlaceholderText("Otomatik Üretilir (Örn: BRD-2026-0001)")
        self.txt_bordro_no.setClearButtonEnabled(True)

        self.cmb_bordro_turu = QtWidgets.QComboBox()
        for k, v in BORDRO_TURLERI:
            self.cmb_bordro_turu.addItem(v, k)
        self.cmb_bordro_turu.currentIndexChanged.connect(self._on_bordro_turu_changed)

        self.dt_bordro_tarih = QtWidgets.QDateEdit(QtCore.QDate.currentDate())
        self.dt_bordro_tarih.setCalendarPopup(True)
        self.dt_bordro_tarih.setDisplayFormat("yyyy-MM-dd")
        self.dt_bordro_tarih.dateChanged.connect(self.recalc_bordro_summary)

        self.cmb_bordro_cari = QtWidgets.QComboBox()
        self.cmb_bordro_cari.setEditable(True)
        self.cmb_bordro_cari.setMinimumWidth(260)

        # Zirve Finansman: Satıcı (Plasiyer) Takibi
        self.cmb_bordro_satici = QtWidgets.QComboBox()
        self._refresh_satici_combo()

        self.txt_bordro_aciklama = QtWidgets.QLineEdit()
        self.txt_bordro_aciklama.setPlaceholderText("Bordro açıklaması...")
        self.txt_bordro_aciklama.setClearButtonEnabled(True)

        gl.addWidget(QtWidgets.QLabel("Bordro No:"), 0, 0)
        gl.addWidget(self.txt_bordro_no, 0, 1)
        gl.addWidget(QtWidgets.QLabel("Bordro Türü (*):"), 0, 2)
        gl.addWidget(self.cmb_bordro_turu, 0, 3)
        gl.addWidget(QtWidgets.QLabel("Tarih (*):"), 0, 4)
        gl.addWidget(self.dt_bordro_tarih, 0, 5)

        gl.addWidget(QtWidgets.QLabel("Cari Hesap (*):"), 1, 0)
        gl.addWidget(self.cmb_bordro_cari, 1, 1, 1, 2)
        gl.addWidget(QtWidgets.QLabel("Satıcı / Plasiyer:"), 1, 3)
        gl.addWidget(self.cmb_bordro_satici, 1, 4)
        gl.addWidget(QtWidgets.QLabel("Genel Açıklama:"), 2, 0)
        gl.addWidget(self.txt_bordro_aciklama, 2, 1, 1, 5)

        layout.addWidget(grp_hdr)

        # Tablo Üstü Hızlı Butonlar
        bar_kalem = QtWidgets.QHBoxLayout()
        lbl_info = QtWidgets.QLabel("<b>Bordro Evrak Tablosu</b> — Bir bordroda birden fazla çek, birden fazla senet veya karma (çek+senet) girilebilir:")
        lbl_info.setStyleSheet("color: #1E3A8A;")
        bar_kalem.addWidget(lbl_info)
        bar_kalem.addStretch(1)

        btn_add_cek = QtWidgets.QPushButton("💳 + Çek Ekle [F3]")
        btn_add_cek.setStyleSheet("background:#EFF6FF; color:#1E40AF; font-weight:bold; padding:4px 10px;")
        btn_add_cek.clicked.connect(lambda: self.add_kalem_row("MUSTERI_CEKI"))
        bar_kalem.addWidget(btn_add_cek)

        btn_add_senet = QtWidgets.QPushButton("📜 + Senet Ekle")
        btn_add_senet.setStyleSheet("background:#F5F3FF; color:#6D28D9; font-weight:bold; padding:4px 10px;")
        btn_add_senet.clicked.connect(lambda: self.add_kalem_row("MUSTERI_SENEDI"))
        bar_kalem.addWidget(btn_add_senet)

        btn_del_row = QtWidgets.QPushButton("➖ Satır Sil")
        btn_del_row.clicked.connect(self.delete_selected_kalem_row)
        bar_kalem.addWidget(btn_del_row)

        btn_clear = QtWidgets.QPushButton("🧹 Temizle")
        btn_clear.clicked.connect(self.clear_kalem_table)
        bar_kalem.addWidget(btn_clear)

        layout.addLayout(bar_kalem)

        # Kalem Tablosu (Editable Grid)
        self.tbl_kalemler = QtWidgets.QTableWidget(0, 9)
        self.tbl_kalemler.setHorizontalHeaderLabels([
            "Evrak Türü (*)", "Portföy No", "Evrak / Seri No (*)", "Vade Tarihi (*)",
            "Tutar (TL) (*)", "Banka / Ödeme Yeri", "Şube Adı", "Hesap / IBAN No", "Borçlu / Keşideci"
        ])
        self.tbl_kalemler.setAlternatingRowColors(True)
        self.tbl_kalemler.verticalHeader().setDefaultSectionSize(28)
        self.tbl_kalemler.horizontalHeader().setSectionResizeMode(5, QtWidgets.QHeaderView.Stretch)
        self.tbl_kalemler.horizontalHeader().setSectionResizeMode(8, QtWidgets.QHeaderView.Stretch)
        self.tbl_kalemler.setContextMenuPolicy(QtCore.Qt.ContextMenuPolicy.CustomContextMenu)
        self.tbl_kalemler.customContextMenuRequested.connect(self._on_kalemler_context_menu)
        layout.addWidget(self.tbl_kalemler, 1)

        # Canlı Özet Paneli (Alt Kısım)
        grp_summary = QtWidgets.QFrame()
        grp_summary.setStyleSheet("background:#F8FAFC; border:1px solid #CBD5E1; border-radius:6px; padding:6px;")
        hl_sum = QtWidgets.QHBoxLayout(grp_summary)
        hl_sum.setSpacing(12)

        self.lbl_sum_cek = QtWidgets.QLabel("💳 <b>Çekler:</b> 0 Adet — 0,00 ₺")
        self.lbl_sum_cek.setStyleSheet("color:#0284C7; font-size:12px;")

        self.lbl_sum_senet = QtWidgets.QLabel("📜 <b>Senetler:</b> 0 Adet — 0,00 ₺")
        self.lbl_sum_senet.setStyleSheet("color:#7C3AED; font-size:12px;")

        self.lbl_sum_ort_vade = QtWidgets.QLabel("⏳ <b>Ağırlıklı Ort. Vade:</b> — (0 Gün)")
        self.lbl_sum_ort_vade.setStyleSheet("color:#D97706; font-size:12px; font-weight:bold;")

        self.lbl_sum_genel = QtWidgets.QLabel("🔢 <b>GENEL TOPLAM:</b> 0,00 ₺ (0 Belge)")
        self.lbl_sum_genel.setStyleSheet("color:#0F172A; font-size:13px; font-weight:bold;")

        hl_sum.addWidget(self.lbl_sum_cek)
        hl_sum.addWidget(self.lbl_sum_senet)
        hl_sum.addWidget(self.lbl_sum_ort_vade)
        hl_sum.addStretch(1)
        hl_sum.addWidget(self.lbl_sum_genel)

        layout.addWidget(grp_summary)

        # Kaydet ve Temizle Butonları
        bar_actions = QtWidgets.QHBoxLayout()
        bar_actions.addStretch(1)

        btn_vazgec = QtWidgets.QPushButton("İptal / Listeye Dön")
        btn_vazgec.clicked.connect(lambda: self.tabs.setCurrentIndex(0))
        bar_actions.addWidget(btn_vazgec)

        btn_kaydet_bordro = QtWidgets.QPushButton("🚀 Bordroyu Kaydet ve Muhasebeleştir [F2]")
        btn_kaydet_bordro.setObjectName("PrimaryBtn")
        btn_kaydet_bordro.setMinimumHeight(34)
        btn_kaydet_bordro.clicked.connect(self.save_bordro)
        bar_actions.addWidget(btn_kaydet_bordro)

        layout.addLayout(bar_actions)

        self.tabs.addTab(page, "✍️ 2. Yeni Bordro Girişi (Çoklu Çek/Senet)")

    # ------------------------------------------------------------------
    # SEKME 3: BİREYSEL ÇEK / SENET PORTFÖYÜ
    # ------------------------------------------------------------------
    def _build_portfoy_tab(self) -> None:
        page = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(page)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(6)

        # Üst Araç Çubuğu
        tb = QtWidgets.QHBoxLayout()
        tb.setSpacing(6)

        tb.addWidget(QtWidgets.QLabel("Durum:"))
        self.cmb_filter_durum = QtWidgets.QComboBox()
        self.cmb_filter_durum.addItem("★ Tümü", "TUMU")
        self.cmb_filter_durum.addItem("Portföyde", "PORTFOYDE")
        self.cmb_filter_durum.addItem("Ciro Edildi", "CIROLU")
        self.cmb_filter_durum.addItem("Tahsilde", "TAHSILDE")
        self.cmb_filter_durum.addItem("Tahsil Edildi", "TAHSIL_EDILDI")
        self.cmb_filter_durum.addItem("Ödendi", "ODENDI")
        self.cmb_filter_durum.currentIndexChanged.connect(self.refresh_portfoy)
        tb.addWidget(self.cmb_filter_durum)

        tb.addWidget(QtWidgets.QLabel("Tür:"))
        self.cmb_filter_evrak_tur = QtWidgets.QComboBox()
        self.cmb_filter_evrak_tur.addItem("★ Tümü (Çek & Senet)", "TUMU")
        self.cmb_filter_evrak_tur.addItem("Sadece Çekler", "CEK")
        self.cmb_filter_evrak_tur.addItem("Sadece Senetler", "SENET")
        self.cmb_filter_evrak_tur.currentIndexChanged.connect(self.refresh_portfoy)
        tb.addWidget(self.cmb_filter_evrak_tur)

        tb.addWidget(QtWidgets.QLabel("Arama:"))
        self.txt_ara_portfoy = QtWidgets.QLineEdit()
        self.txt_ara_portfoy.setPlaceholderText("Portföy no, seri, banka, cari... [F3]")
        self.txt_ara_portfoy.textChanged.connect(self._filter_portfoy_table)
        tb.addWidget(self.txt_ara_portfoy)

        tb.addStretch(1)
        layout.addLayout(tb)

        # Hızlı Portföy İşlem Butonları
        bar_act = QtWidgets.QHBoxLayout()
        bar_act.setSpacing(6)
        bar_act.addWidget(QtWidgets.QLabel("<b>Seçili Evrak İçin Hızlı İşlem:</b>"))

        self.cmb_ciro_cari = QtWidgets.QComboBox()
        self.cmb_ciro_cari.setMinimumWidth(180)
        bar_act.addWidget(self.cmb_ciro_cari)

        btn_ciro = QtWidgets.QPushButton("Seçili Cariye Ciro Et")
        btn_ciro.clicked.connect(self.ciro_et)
        bar_act.addWidget(btn_ciro)

        btn_tahsile_ver = QtWidgets.QPushButton("Bankaya Tahsile Ver")
        btn_tahsile_ver.clicked.connect(lambda: self.durum_guncelle("TAHSILDE"))
        bar_act.addWidget(btn_tahsile_ver)

        btn_tahsil = QtWidgets.QPushButton("Tahsil Edildi (102 Banka)")
        btn_tahsil.setObjectName("SuccessBtn")
        btn_tahsil.clicked.connect(lambda: self.durum_guncelle("TAHSIL_EDILDI"))
        bar_act.addWidget(btn_tahsil)

        btn_ode = QtWidgets.QPushButton("Ödendi Olarak İşle")
        btn_ode.clicked.connect(lambda: self.durum_guncelle("ODENDI"))
        bar_act.addWidget(btn_ode)

        bar_act.addStretch(1)
        layout.addLayout(bar_act)

        # Portföy Tablosu
        self.tbl_portfoy = QtWidgets.QTableWidget(0, 9)
        self.tbl_portfoy.setHorizontalHeaderLabels([
            "Portföy No", "Tür", "Durum", "Kayıt Tarihi", "Vade Tarihi",
            "Cari Ünvanı", "Banka / Ödeme Yeri", "Evrak / Seri No", "Tutar (TL)"
        ])
        self.tbl_portfoy.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_portfoy.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_portfoy.setAlternatingRowColors(True)
        self.tbl_portfoy.verticalHeader().setVisible(False)
        self.tbl_portfoy.horizontalHeader().setSectionResizeMode(5, QtWidgets.QHeaderView.Stretch)
        self.tbl_portfoy.setContextMenuPolicy(QtCore.Qt.ContextMenuPolicy.CustomContextMenu)
        self.tbl_portfoy.customContextMenuRequested.connect(self._on_portfoy_context_menu)
        layout.addWidget(self.tbl_portfoy, 1)

        self.tabs.addTab(page, "🔍 3. Bireysel Çek / Senet Portföyü")

    # ------------------------------------------------------------------
    # YENİLEME VE VERİ DOLDURMA
    # ------------------------------------------------------------------
    def open_durum_degistirme_dialog(self) -> None:
        from zirvepardus.ui.zirve_finansman_dialogs import ZirveCekSenetDurumDegistirDialog

        dlg = ZirveCekSenetDurumDegistirDialog(self.repo, self.firma_id, parent=self)
        if dlg.exec_() == QtWidgets.QDialog.Accepted or dlg.updated_count:
            self.refresh_all()
            self.veri_degisti.emit()

    def refresh_all(self) -> None:
        self._refresh_kpis()
        self._populate_cariler()
        self.refresh_bordrolar()
        self.refresh_portfoy()

    def _on_tab_changed(self, index: int) -> None:
        if index == 0:
            self.refresh_bordrolar()
        elif index == 2:
            self.refresh_portfoy()

    def _refresh_kpis(self) -> None:
        kpis = self.repo.get_cek_senet_kpis(self.firma_id)
        self.lbl_kpi_cek["val"].setText(fmt_money(kpis["cek_toplam"]) + " ₺")
        self.lbl_kpi_cek["sub"].setText(f"{kpis['cek_sayi']} Adet Portföyde")

        self.lbl_kpi_senet["val"].setText(fmt_money(kpis["senet_toplam"]) + " ₺")
        self.lbl_kpi_senet["sub"].setText(f"{kpis['senet_sayi']} Adet Portföyde")

        self.lbl_kpi_tahsil["val"].setText(fmt_money(kpis["tahsilde_toplam"]) + " ₺")
        self.lbl_kpi_tahsil["sub"].setText(f"{kpis['tahsilde_sayi']} Adet Bankada")

        self.lbl_kpi_ciro["val"].setText(fmt_money(kpis["ciro_toplam"]) + " ₺")
        self.lbl_kpi_ciro["sub"].setText(f"{kpis['ciro_sayi']} Adet Ciro/Ödenen")

    def _populate_cariler(self) -> None:
        cariler = self.repo.list_cariler(self.firma_id)
        self.cmb_bordro_cari.clear()
        self.cmb_ciro_cari.clear()
        for c in cariler:
            item_text = f"[{c['kod']}] {c['unvan']}"
            self.cmb_bordro_cari.addItem(item_text, c["id"])
            self.cmb_ciro_cari.addItem(item_text, c["id"])
        self._refresh_satici_combo()

    def _on_bordro_turu_changed(self) -> None:
        bt = self.cmb_bordro_turu.currentData() or "GIRIS"
        for r in range(self.tbl_kalemler.rowCount()):
            cmb = self.tbl_kalemler.cellWidget(r, 0)
            if isinstance(cmb, QtWidgets.QComboBox):
                if bt == "KENDI_EVRAKIMIZ" and "MUSTERI" in cmb.currentData():
                    cmb.setCurrentIndex(2)

    # ------------------------------------------------------------------
    # BORDRO LİSTESİ YÖNETİMİ
    # ------------------------------------------------------------------
    def refresh_bordrolar(self) -> None:
        tur = self.cmb_filter_tur.currentData()
        bordrolar = self.repo.list_cek_senet_bordrolar(self.firma_id, bordro_turu=tur)
        self.tbl_bordrolar.setRowCount(len(bordrolar))

        tur_ad_map = dict(BORDRO_TURLERI)
        for i, b in enumerate(bordrolar):
            it_no = QtWidgets.QTableWidgetItem(b["bordro_no"])
            it_no.setData(QtCore.Qt.UserRole, b["id"])
            it_no.setFont(QtGui.QFont("DejaVu Sans", 9, QtGui.QFont.Bold))
            self.tbl_bordrolar.setItem(i, 0, it_no)

            self.tbl_bordrolar.setItem(i, 1, QtWidgets.QTableWidgetItem(b["tarih"]))

            t_ad = tur_ad_map.get(b["bordro_turu"], b["bordro_turu"])
            it_tur = QtWidgets.QTableWidgetItem(t_ad)
            if b["bordro_turu"] == "GIRIS":
                it_tur.setForeground(QtGui.QColor("#0284C7"))
            elif b["bordro_turu"] == "CIKIS_CARI":
                it_tur.setForeground(QtGui.QColor("#7C3AED"))
            elif b["bordro_turu"] == "KENDI_EVRAKIMIZ":
                it_tur.setForeground(QtGui.QColor("#DC2626"))
            self.tbl_bordrolar.setItem(i, 2, it_tur)

            cari_text = f"[{b['cari_kod']}] {b['cari_unvan']}" if b.get("cari_unvan") else "—"
            self.tbl_bordrolar.setItem(i, 3, QtWidgets.QTableWidgetItem(cari_text))

            it_cek = QtWidgets.QTableWidgetItem(f"{b['cek_adedi']} Çek ({fmt_money(b['cek_toplam'])} ₺)")
            it_cek.setTextAlignment(QtCore.Qt.AlignCenter)
            self.tbl_bordrolar.setItem(i, 4, it_cek)

            it_sen = QtWidgets.QTableWidgetItem(f"{b['senet_adedi']} Senet ({fmt_money(b['senet_toplam'])} ₺)")
            it_sen.setTextAlignment(QtCore.Qt.AlignCenter)
            self.tbl_bordrolar.setItem(i, 5, it_sen)

            it_top_b = QtWidgets.QTableWidgetItem(f"{b['belge_adedi']} Adet")
            it_top_b.setTextAlignment(QtCore.Qt.AlignCenter)
            self.tbl_bordrolar.setItem(i, 6, it_top_b)

            vade_str = f"{b['ortalama_vade_tarih']} ({b['ortalama_vade_gun']} Gün)" if b.get("ortalama_vade_tarih") else "—"
            it_vade = QtWidgets.QTableWidgetItem(vade_str)
            it_vade.setTextAlignment(QtCore.Qt.AlignCenter)
            self.tbl_bordrolar.setItem(i, 7, it_vade)

            it_tut = QtWidgets.QTableWidgetItem(fmt_money(b["toplam_tutar"]) + " ₺")
            it_tut.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
            it_tut.setFont(QtGui.QFont("DejaVu Sans", 9, QtGui.QFont.Bold))
            it_tut.setForeground(QtGui.QColor("#059669"))
            self.tbl_bordrolar.setItem(i, 8, it_tut)

        self._filter_bordro_table()

    def _filter_bordro_table(self) -> None:
        q = self.txt_ara_bordro.text().strip().lower()
        for r in range(self.tbl_bordrolar.rowCount()):
            no = (self.tbl_bordrolar.item(r, 0).text() if self.tbl_bordrolar.item(r, 0) else "").lower()
            cari = (self.tbl_bordrolar.item(r, 3).text() if self.tbl_bordrolar.item(r, 3) else "").lower()
            visible = (q in no or q in cari) if q else True
            self.tbl_bordrolar.setRowHidden(r, not visible)

    def new_bordro_form(self) -> None:
        self.secili_bordro_id = None
        sayi = self.repo.conn.execute(
            "SELECT COUNT(*) AS c FROM cek_senet_bordrolar WHERE firma_id = ?", (self.firma_id,)
        ).fetchone()["c"] + 1
        self.txt_bordro_no.setText(f"BRD-{datetime.now().year}-{sayi:04d}")
        self.dt_bordro_tarih.setDate(QtCore.QDate.currentDate())
        self.txt_bordro_aciklama.setText("")
        self.clear_kalem_table()
        # Varsayılan 2 satır: 1 çek, 1 senet (çoklu ve karma evrak girişi)
        self.add_kalem_row("MUSTERI_CEKI")
        self.add_kalem_row("MUSTERI_SENEDI")
        self.tabs.setCurrentIndex(1)

    def edit_selected_bordro(self) -> None:
        r = self.tbl_bordrolar.currentRow()
        if r < 0:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.information(self, "Seçim Yapılmadı", "Lütfen incelenecek bordroyu seçiniz.")
            return

        b_id = int(self.tbl_bordrolar.item(r, 0).data(QtCore.Qt.UserRole))
        bordro = self.repo.get_cek_senet_bordro(b_id)
        if not bordro:
            return

        self.secili_bordro_id = b_id
        self.txt_bordro_no.setText(bordro["bordro_no"])
        self.dt_bordro_tarih.setDate(QtCore.QDate.fromString(bordro["tarih"], "yyyy-MM-dd"))
        self.txt_bordro_aciklama.setText(bordro.get("aciklama", ""))

        idx = self.cmb_bordro_turu.findData(bordro["bordro_turu"])
        if idx >= 0:
            self.cmb_bordro_turu.setCurrentIndex(idx)

        c_idx = self.cmb_bordro_cari.findData(bordro.get("cari_id"))
        if c_idx >= 0:
            self.cmb_bordro_cari.setCurrentIndex(c_idx)

        self.clear_kalem_table()
        for k in bordro.get("kalemler", []):
            self.add_kalem_row(
                evrak_tipi=k["evrak_tipi"],
                portfoy_no=k["portfoy_no"],
                evrak_no=k["evrak_no"],
                vade_tarihi=k["vade_tarihi"],
                tutar=float(k["tutar"]),
                banka_adi=k.get("banka_adi", ""),
                sube_adi=k.get("sube_adi", ""),
                hesap_no=k.get("hesap_no", ""),
                kesideci=k.get("kesideci", ""),
            )

        self.recalc_bordro_summary()
        self.tabs.setCurrentIndex(1)

    def delete_selected_bordro(self) -> None:
        r = self.tbl_bordrolar.currentRow()
        if r < 0:
            return
        b_id = int(self.tbl_bordrolar.item(r, 0).data(QtCore.Qt.UserRole))
        b_no = self.tbl_bordrolar.item(r, 0).text()

        if QtWidgets.QApplication.platformName() != "offscreen":
            cevap = QtWidgets.QMessageBox.question(
                self,
                "Bordro Sil Onayı",
                f"'{b_no}' numaralı Çek/Senet Bordrosunu, altındaki evrakları ve muhasebe/cari hareketlerini silmek istediğinize emin misiniz?",
                QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No,
            )
            if cevap != QtWidgets.QMessageBox.Yes:
                return

        self.repo.delete_cek_senet_bordro(b_id)
        self.refresh_all()
        self.veri_degisti.emit()

    # ------------------------------------------------------------------
    # ÇOKLU KALEM TABLOSU (ÇEK VE SENET SATIRLARI)
    # ------------------------------------------------------------------
    def add_kalem_row(
        self,
        evrak_tipi: str = "MUSTERI_CEKI",
        portfoy_no: str = "",
        evrak_no: str = "",
        vade_tarihi: str = "",
        tutar: float = 0.0,
        banka_adi: str = "",
        sube_adi: str = "",
        hesap_no: str = "",
        kesideci: str = "",
    ) -> None:
        row = self.tbl_kalemler.rowCount()
        self.tbl_kalemler.insertRow(row)

        # 0: Evrak Türü (Açılır Kutu)
        cmb_tur = QtWidgets.QComboBox()
        for k, v in EVRAK_TIPLERI:
            cmb_tur.addItem(v, k)
        t_idx = cmb_tur.findData(evrak_tipi)
        if t_idx >= 0:
            cmb_tur.setCurrentIndex(t_idx)
        cmb_tur.currentIndexChanged.connect(self.recalc_bordro_summary)
        self.tbl_kalemler.setCellWidget(row, 0, cmb_tur)

        # 1: Portföy No
        txt_pno = QtWidgets.QLineEdit(portfoy_no)
        txt_pno.setPlaceholderText("Otomatik")
        self.tbl_kalemler.setCellWidget(row, 1, txt_pno)

        # 2: Evrak / Seri No
        txt_eno = QtWidgets.QLineEdit(evrak_no)
        txt_eno.setPlaceholderText("Seri No...")
        self.tbl_kalemler.setCellWidget(row, 2, txt_eno)

        # 3: Vade Tarihi
        dt_vade = QtWidgets.QDateEdit()
        dt_vade.setCalendarPopup(True)
        dt_vade.setDisplayFormat("yyyy-MM-dd")
        if vade_tarihi:
            dt_vade.setDate(QtCore.QDate.fromString(vade_tarihi, "yyyy-MM-dd"))
        else:
            dt_vade.setDate(QtCore.QDate.currentDate().addDays(30 + row * 15))
        dt_vade.dateChanged.connect(self.recalc_bordro_summary)
        self.tbl_kalemler.setCellWidget(row, 3, dt_vade)

        # 4: Tutar (TL)
        spn_tut = QtWidgets.QDoubleSpinBox()
        spn_tut.setRange(0.0, 999_999_999.0)
        spn_tut.setDecimals(2)
        spn_tut.setValue(tutar)
        spn_tut.setAlignment(QtCore.Qt.AlignRight)
        spn_tut.valueChanged.connect(self.recalc_bordro_summary)
        self.tbl_kalemler.setCellWidget(row, 4, spn_tut)

        # 5: Banka / Ödeme Yeri
        txt_bnk = QtWidgets.QLineEdit(banka_adi or ("İŞ BANKASI" if "CEK" in evrak_tipi else "İSTANBUL"))
        self.tbl_kalemler.setCellWidget(row, 5, txt_bnk)

        # 6: Şube Adı
        txt_sube = QtWidgets.QLineEdit(sube_adi)
        self.tbl_kalemler.setCellWidget(row, 6, txt_sube)

        # 7: Hesap / IBAN
        txt_iban = QtWidgets.QLineEdit(hesap_no)
        self.tbl_kalemler.setCellWidget(row, 7, txt_iban)

        # 8: Borçlu / Keşideci
        txt_kes = QtWidgets.QLineEdit(kesideci)
        txt_kes.setPlaceholderText("Asıl Borçlu / Keşideci...")
        self.tbl_kalemler.setCellWidget(row, 8, txt_kes)

        self.recalc_bordro_summary()

    def delete_selected_kalem_row(self) -> None:
        r = self.tbl_kalemler.currentRow()
        if r >= 0:
            self.tbl_kalemler.removeRow(r)
            self.recalc_bordro_summary()

    def clear_kalem_table(self) -> None:
        self.tbl_kalemler.setRowCount(0)
        self.recalc_bordro_summary()

    def get_kalemler_from_table(self) -> list[dict[str, Any]]:
        kalemler = []
        for r in range(self.tbl_kalemler.rowCount()):
            cmb_tur = self.tbl_kalemler.cellWidget(r, 0)
            txt_pno = self.tbl_kalemler.cellWidget(r, 1)
            txt_eno = self.tbl_kalemler.cellWidget(r, 2)
            dt_vade = self.tbl_kalemler.cellWidget(r, 3)
            spn_tut = self.tbl_kalemler.cellWidget(r, 4)
            txt_bnk = self.tbl_kalemler.cellWidget(r, 5)
            txt_sube = self.tbl_kalemler.cellWidget(r, 6)
            txt_iban = self.tbl_kalemler.cellWidget(r, 7)
            txt_kes = self.tbl_kalemler.cellWidget(r, 8)

            evrak_tipi = cmb_tur.currentData() if isinstance(cmb_tur, QtWidgets.QComboBox) else "MUSTERI_CEKI"
            portfoy_no = txt_pno.text().strip() if isinstance(txt_pno, QtWidgets.QLineEdit) else ""
            evrak_no = txt_eno.text().strip() if isinstance(txt_eno, QtWidgets.QLineEdit) else ""
            vade_tarihi = dt_vade.date().toString("yyyy-MM-dd") if isinstance(dt_vade, QtWidgets.QDateEdit) else ""
            tutar = spn_tut.value() if isinstance(spn_tut, QtWidgets.QDoubleSpinBox) else 0.0
            banka_adi = txt_bnk.text().strip() if isinstance(txt_bnk, QtWidgets.QLineEdit) else ""
            sube_adi = txt_sube.text().strip() if isinstance(txt_sube, QtWidgets.QLineEdit) else ""
            hesap_no = txt_iban.text().strip() if isinstance(txt_iban, QtWidgets.QLineEdit) else ""
            kesideci = txt_kes.text().strip() if isinstance(txt_kes, QtWidgets.QLineEdit) else ""

            if tutar > 0:
                kalemler.append({
                    "evrak_tipi": evrak_tipi,
                    "portfoy_no": portfoy_no,
                    "evrak_no": evrak_no,
                    "vade_tarihi": vade_tarihi,
                    "tutar": tutar,
                    "banka_adi": banka_adi,
                    "sube_adi": sube_adi,
                    "hesap_no": hesap_no,
                    "kesideci": kesideci,
                })
        return kalemler

    def recalc_bordro_summary(self) -> None:
        kalemler = self.get_kalemler_from_table()
        cek_adedi = sum(1 for k in kalemler if "CEK" in str(k["evrak_tipi"]).upper())
        cek_toplam = sum(k["tutar"] for k in kalemler if "CEK" in str(k["evrak_tipi"]).upper())

        senet_adedi = sum(1 for k in kalemler if "SENED" in str(k["evrak_tipi"]).upper())
        senet_toplam = sum(k["tutar"] for k in kalemler if "SENED" in str(k["evrak_tipi"]).upper())

        genel_toplam = cek_toplam + senet_toplam
        belge_sayisi = len(kalemler)

        b_date = self.dt_bordro_tarih.date().toPyDate()
        toplam_gun_carpim = 0.0
        for k in kalemler:
            try:
                v_date = datetime.strptime(k["vade_tarihi"], "%Y-%m-%d").date()
                gun = (v_date - b_date).days
            except Exception:
                gun = 0
            toplam_gun_carpim += gun * k["tutar"]

        ort_gun = int(round(toplam_gun_carpim / genel_toplam)) if genel_toplam > 0 else 0
        ort_tarih = (b_date + timedelta(days=ort_gun)).strftime("%Y-%m-%d")

        self.lbl_sum_cek.setText(f"💳 <b>Çekler:</b> {cek_adedi} Adet — {fmt_money(cek_toplam)} ₺")
        self.lbl_sum_senet.setText(f"📜 <b>Senetler:</b> {senet_adedi} Adet — {fmt_money(senet_toplam)} ₺")
        if genel_toplam > 0:
            self.lbl_sum_ort_vade.setText(f"⏳ <b>Ağırlıklı Ort. Vade:</b> {ort_tarih} ({ort_gun} Gün)")
        else:
            self.lbl_sum_ort_vade.setText("⏳ <b>Ağırlıklı Ort. Vade:</b> — (0 Gün)")
        self.lbl_sum_genel.setText(f"🔢 <b>GENEL TOPLAM:</b> {fmt_money(genel_toplam)} ₺ ({belge_sayisi} Belge)")

    def _refresh_satici_combo(self) -> None:
        if not hasattr(self, "cmb_bordro_satici"):
            return
        cur = self.cmb_bordro_satici.currentData() or ""
        self.cmb_bordro_satici.clear()
        self.cmb_bordro_satici.addItem("--- Satıcı Yok ---", "")
        for s in self.repo.list_saticilar(self.firma_id, sadece_aktif=True):
            self.cmb_bordro_satici.addItem(f"[{s['kod']}] {s['ad_soyad']}", s["kod"])
        idx = self.cmb_bordro_satici.findData(cur)
        if idx >= 0:
            self.cmb_bordro_satici.setCurrentIndex(idx)

    # ------------------------------------------------------------------
    # BORDRO KAYIT İŞLEMİ
    # ------------------------------------------------------------------
    def save_bordro(self) -> None:
        cari_id = self.cmb_bordro_cari.currentData()
        if not cari_id:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Eksik Bilgi", "Lütfen bir Cari Hesap seçiniz.")
            return

        kalemler = self.get_kalemler_from_table()
        if not kalemler:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Evrak Yok", "Bordroya en az 1 adet çek veya senet girmelisiniz.")
            return

        b_no = self.txt_bordro_no.text().strip()
        b_tur = self.cmb_bordro_turu.currentData() or "GIRIS"
        b_tarih = self.dt_bordro_tarih.date().toString("yyyy-MM-dd")
        b_ack = self.txt_bordro_aciklama.text().strip()
        sat_kod = self.cmb_bordro_satici.currentData() if hasattr(self, "cmb_bordro_satici") else ""

        try:
            b_id = self.repo.save_cek_senet_bordrosu(
                firma_id=self.firma_id,
                bordro_no=b_no,
                bordro_turu=b_tur,
                tarih=b_tarih,
                cari_id=int(cari_id),
                aciklama=b_ack,
                kalemler=kalemler,
                entegre_et=True,
                bordro_id=self.secili_bordro_id,
                satici_kodu=sat_kod or "",
            )
            self.secili_bordro_id = b_id
            self.refresh_all()
            self.veri_degisti.emit()

            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.information(
                    self,
                    "Bordro Kaydedildi",
                    f"'{b_no}' numaralı Çek/Senet Bordrosu ({len(kalemler)} adet evrak) başarıyla kaydedildi ve genel muhasebe/cari hareketleri güncellendi.",
                )
            self.tabs.setCurrentIndex(0)
        except Exception as exc:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.critical(self, "Kayıt Hatası", str(exc))
            else:
                raise

    # ------------------------------------------------------------------
    # BİREYSEL PORTFÖY YÖNETİMİ
    # ------------------------------------------------------------------
    def refresh_portfoy(self) -> None:
        durum_filter = self.cmb_filter_durum.currentData()
        tur_filter = self.cmb_filter_evrak_tur.currentData()
        all_rows = self.repo.list_cek_senetler(self.firma_id)

        filtered = []
        for r in all_rows:
            if durum_filter and durum_filter != "TUMU" and r["durum"] != durum_filter:
                continue
            if tur_filter == "CEK" and "CEK" not in r["evrak_tipi"]:
                continue
            if tur_filter == "SENET" and "SENED" not in r["evrak_tipi"]:
                continue
            filtered.append(r)

        self.tbl_portfoy.setRowCount(len(filtered))
        durum_renk_map = {
            "PORTFOYDE": ("Portföyde", "#0284C7"),
            "CIROLU": ("Ciro Edildi", "#7C3AED"),
            "TAHSILDE": ("Tahsilde", "#D97706"),
            "TAHSIL_EDILDI": ("Tahsil Edildi", "#059669"),
            "ODENDI": ("Ödendi", "#10B981"),
            "VERILDI": ("Verildi", "#EA580C"),
            "PROTESTOLU": ("Protestolu", "#DC2626"),
        }

        tip_ad_map = dict(EVRAK_TIPLERI)
        for i, r in enumerate(filtered):
            it_pno = QtWidgets.QTableWidgetItem(r["portfoy_no"])
            it_pno.setData(QtCore.Qt.UserRole, r["id"])
            it_pno.setFont(QtGui.QFont("DejaVu Sans", 9, QtGui.QFont.Bold))
            self.tbl_portfoy.setItem(i, 0, it_pno)

            t_ad = tip_ad_map.get(r["evrak_tipi"], r["evrak_tipi"])
            self.tbl_portfoy.setItem(i, 1, QtWidgets.QTableWidgetItem(t_ad))

            durum_str, durum_color = durum_renk_map.get(r["durum"], (r["durum"], "#475569"))
            it_durum = QtWidgets.QTableWidgetItem(durum_str)
            it_durum.setForeground(QtGui.QColor(durum_color))
            it_durum.setFont(QtGui.QFont("DejaVu Sans", 9, QtGui.QFont.Bold))
            self.tbl_portfoy.setItem(i, 2, it_durum)

            self.tbl_portfoy.setItem(i, 3, QtWidgets.QTableWidgetItem(r["kayit_tarihi"]))
            self.tbl_portfoy.setItem(i, 4, QtWidgets.QTableWidgetItem(r["vade_tarihi"]))
            self.tbl_portfoy.setItem(i, 5, QtWidgets.QTableWidgetItem(r["cari_unvan"] or "—"))
            self.tbl_portfoy.setItem(i, 6, QtWidgets.QTableWidgetItem(r["banka_adi"] or "—"))
            self.tbl_portfoy.setItem(i, 7, QtWidgets.QTableWidgetItem(r["evrak_no"] or "—"))

            it_tut = QtWidgets.QTableWidgetItem(fmt_money(r["tutar"]) + " ₺")
            it_tut.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
            it_tut.setFont(QtGui.QFont("DejaVu Sans", 9, QtGui.QFont.Bold))
            self.tbl_portfoy.setItem(i, 8, it_tut)

        self._filter_portfoy_table()

    def _filter_portfoy_table(self) -> None:
        q = self.txt_ara_portfoy.text().strip().lower()
        for r in range(self.tbl_portfoy.rowCount()):
            pno = (self.tbl_portfoy.item(r, 0).text() if self.tbl_portfoy.item(r, 0) else "").lower()
            cari = (self.tbl_portfoy.item(r, 5).text() if self.tbl_portfoy.item(r, 5) else "").lower()
            bnk = (self.tbl_portfoy.item(r, 6).text() if self.tbl_portfoy.item(r, 6) else "").lower()
            eno = (self.tbl_portfoy.item(r, 7).text() if self.tbl_portfoy.item(r, 7) else "").lower()
            visible = (q in pno or q in cari or q in bnk or q in eno) if q else True
            self.tbl_portfoy.setRowHidden(r, not visible)

    def ciro_et(self) -> None:
        r = self.tbl_portfoy.currentRow()
        hedef = self.cmb_ciro_cari.currentData()
        if r < 0 or not hedef:
            return
        cs_id = int(self.tbl_portfoy.item(r, 0).data(QtCore.Qt.UserRole))
        self.repo.cek_senet_islem_yap(cs_id, "CIROLU", date.today().isoformat(), ciro_cari_id=int(hedef))
        self.refresh_all()
        self.veri_degisti.emit()

    def durum_guncelle(self, durum: str) -> None:
        r = self.tbl_portfoy.currentRow()
        if r < 0:
            return
        cs_id = int(self.tbl_portfoy.item(r, 0).data(QtCore.Qt.UserRole))
        self.repo.cek_senet_islem_yap(cs_id, durum, date.today().isoformat())
        self.refresh_all()
        self.veri_degisti.emit()

    # ------------------------------------------------------------------
    # RESMİ BORDRO ÇIKTISI (A4 / PDF)
    # ------------------------------------------------------------------
    def print_selected_bordro(self) -> None:
        r = self.tbl_bordrolar.currentRow()
        if r < 0:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.information(self, "Seçim Yapılmadı", "Lütfen yazdırılacak bordroyu seçiniz.")
            return

        b_id = int(self.tbl_bordrolar.item(r, 0).data(QtCore.Qt.UserRole))
        html = self._generate_bordro_html(b_id)
        HtmlReportDialog("Resmi Çek / Senet Bordrosu", html, f"cek_senet_bordrosu_{b_id}.pdf", parent=self).exec_()

    def _generate_bordro_html(self, bordro_id: int) -> str:
        bordro = self.repo.get_cek_senet_bordro(bordro_id)
        if not bordro:
            return ""

        firma = self.repo.get_firma(self.firma_id)
        tur_ad_map = dict(BORDRO_TURLERI)
        tur_ad = tur_ad_map.get(bordro["bordro_turu"], bordro["bordro_turu"])
        tip_ad_map = dict(EVRAK_TIPLERI)

        trs = ""
        for idx, k in enumerate(bordro.get("kalemler", []), start=1):
            e_ad = tip_ad_map.get(k["evrak_tipi"], k["evrak_tipi"])
            trs += f"""
            <tr>
              <td style="text-align:center;">{idx}</td>
              <td><b>{e_ad}</b></td>
              <td>{k['portfoy_no']}</td>
              <td>{k['evrak_no']}</td>
              <td style="text-align:center;">{k['vade_tarihi']}</td>
              <td>{k.get('banka_adi', '')} / {k.get('sube_adi', '')}</td>
              <td>{k.get('kesideci', '')}</td>
              <td style="text-align:right; font-weight:bold;">{fmt_money(k['tutar'])} ₺</td>
            </tr>
            """

        yaziyla = para_yaziyla(bordro["toplam_tutar"])

        govde = f"""
        <table style="width:100%; border:none; margin-bottom:12px;">
          <tr>
            <td style="border:none; width:55%;">
              <b>Bordro No:</b> {bordro['bordro_no']}<br/>
              <b>Bordro Türü:</b> {tur_ad}<br/>
              <b>Bordro Tarihi:</b> {bordro['tarih']}<br/>
              <b>Açıklama:</b> {bordro.get('aciklama', '—')}
            </td>
            <td style="border:none; width:45%; text-align:right;">
              <b>İlgili Cari:</b> [{bordro.get('cari_kod', '')}] {bordro.get('cari_unvan', '—')}<br/>
              <b>Ağırlıklı Ortalama Vade:</b> {bordro.get('ortalama_vade_tarih', '—')} ({bordro.get('ortalama_vade_gun', 0)} Gün)<br/>
              <b>Toplam Evrak Sayısı:</b> {bordro['belge_adedi']} Adet ({bordro['cek_adedi']} Çek, {bordro['senet_adedi']} Senet)
            </td>
          </tr>
        </table>

        <h3>BORDRO KAPSAMINDAKİ ÇEK VE SENET LİSTESİ</h3>
        <table>
          <thead>
            <tr>
              <th style="width:30px; text-align:center;">Sıra</th>
              <th style="width:110px;">Evrak Türü</th>
              <th style="width:90px;">Portföy No</th>
              <th style="width:90px;">Seri No</th>
              <th style="width:85px; text-align:center;">Vade</th>
              <th>Banka / Şube / Ödeme Yeri</th>
              <th>Borçlu / Keşideci</th>
              <th style="width:100px; text-align:right;">Tutar (TL)</th>
            </tr>
          </thead>
          <tbody>
            {trs}
            <tr class="total-row">
              <td colspan="7" style="text-align:right; font-weight:bold;">ÇEKLER TOPLAMI ({bordro['cek_adedi']} ADET):</td>
              <td style="text-align:right; font-weight:bold;">{fmt_money(bordro['cek_toplam'])} ₺</td>
            </tr>
            <tr class="total-row">
              <td colspan="7" style="text-align:right; font-weight:bold;">SENETLER TOPLAMI ({bordro['senet_adedi']} ADET):</td>
              <td style="text-align:right; font-weight:bold;">{fmt_money(bordro['senet_toplam'])} ₺</td>
            </tr>
            <tr class="total-row" style="background:#E2E8F0; font-size:13px;">
              <td colspan="7" style="text-align:right; font-weight:bold;">BORDRO GENEL TOPLAMI ({bordro['belge_adedi']} EVRAK):</td>
              <td style="text-align:right; font-weight:bold; color:#0F172A;">{fmt_money(bordro['toplam_tutar'])} ₺</td>
            </tr>
          </tbody>
        </table>

        <br/>
        <div style="background:#F1F5F9; border:1px solid #CBD5E1; padding:8px 12px; font-weight:bold; font-size:12px; border-radius:4px;">
          {yaziyla}
        </div>

        <br/><br/>
        <table style="width:100%; border:none; margin-top:30px;">
          <tr>
            <td style="border:none; text-align:center; width:50%;">
              <b>TESLİM EDEN</b><br/>
              (Müşteri / Cari Hesap Yetkilisi)<br/><br/><br/>
              İmza / Kaşe
            </td>
            <td style="border:none; text-align:center; width:50%;">
              <b>TESLİM ALAN</b><br/>
              (Firma Yetkilisi / Muhasebe)<br/><br/><br/>
              İmza / Kaşe
            </td>
          </tr>
        </table>
        """

        return build_report_html(
            firma,
            f"RESMİ ÇEK / SENET {tur_ad.upper()}",
            f"Bordro No: {bordro['bordro_no']} — Tarih: {bordro['tarih']}",
            govde,
        )

    def new_giris_bordrosu(self) -> None:
        self.new_bordro_form()
        idx = self.cmb_b_tur.findData("GIRIS")
        if idx >= 0:
            self.cmb_b_tur.setCurrentIndex(idx)

    def new_cikis_bordrosu(self) -> None:
        self.new_bordro_form()
        idx = self.cmb_b_tur.findData("CIKIS")
        if idx >= 0:
            self.cmb_b_tur.setCurrentIndex(idx)

    def kopyala_secili_kalem(self) -> None:
        r = self.tbl_kalemler.currentRow()
        if r < 0:
            return
        tur = self.tbl_kalemler.cellWidget(r, 0).currentData() if self.tbl_kalemler.cellWidget(r, 0) else "CEK"
        evr_no = self.tbl_kalemler.item(r, 2).text() if self.tbl_kalemler.item(r, 2) else ""
        vade = self.tbl_kalemler.cellWidget(r, 3).date().toString("yyyy-MM-dd") if self.tbl_kalemler.cellWidget(r, 3) else ""
        tutar = self.tbl_kalemler.cellWidget(r, 4).value() if self.tbl_kalemler.cellWidget(r, 4) else 0.0
        banka = self.tbl_kalemler.item(r, 5).text() if self.tbl_kalemler.item(r, 5) else ""
        sube = self.tbl_kalemler.item(r, 6).text() if self.tbl_kalemler.item(r, 6) else ""
        iban = self.tbl_kalemler.item(r, 7).text() if self.tbl_kalemler.item(r, 7) else ""
        kesideci = self.tbl_kalemler.item(r, 8).text() if self.tbl_kalemler.item(r, 8) else ""

        self.add_kalem_row({
            "evrak_turu": tur,
            "portfoy_no": "",
            "evrak_no": f"{evr_no}-KOPYA",
            "vade_tarihi": vade,
            "tutar": tutar,
            "banka_adi": banka,
            "sube_adi": sube,
            "hesap_no": iban,
            "kesideci": kesideci,
        })
        self.recalc_bordro_summary()

    def print_portfoy_raporu(self) -> None:
        firma = self.repo.get_firma(self.firma_id) or {}
        rows = self.repo.list_cek_senet_portfoy(self.firma_id)
        trs = []
        toplam = 0.0
        for r in rows:
            tut = float(r.get("tutar") or 0.0)
            toplam += tut
            trs.append(
                f"<tr>"
                f"<td>{r.get('portfoy_no', '')}</td>"
                f"<td>{'Çek' if r.get('evrak_turu') == 'CEK' else 'Senet'}</td>"
                f"<td>{r.get('durum', '')}</td>"
                f"<td>{r.get('vade_tarihi', '')}</td>"
                f"<td>{r.get('cari_unvan', '') or '—'}</td>"
                f"<td>{r.get('banka_adi', '') or '—'}</td>"
                f"<td>{r.get('evrak_no', '') or '—'}</td>"
                f"<td style='text-align:right;'>{fmt_money(tut)} TL</td>"
                f"</tr>"
            )
        govde = f"""
        <table style="width:100%; border-collapse:collapse; margin-top:15px;">
          <thead>
            <tr style="background:#1E4976; color:#FFF;">
              <th>Portföy No</th><th>Tür</th><th>Durum</th><th>Vade</th><th>Cari Ünvanı</th><th>Banka</th><th>Evrak No</th><th style="text-align:right;">Tutar</th>
            </tr>
          </thead>
          <tbody>{''.join(trs) if trs else '<tr><td colspan=\"8\" style=\"text-align:center;\">Portföyde evrak bulunmamaktadır.</td></tr>'}</tbody>
          <tfoot>
            <tr style="font-weight:bold; background:#F8FAFC;">
              <td colspan="7" style="text-align:right;">TOPLAM PORTFÖY TUTARI:</td>
              <td style="text-align:right; color:#1E4976;">{fmt_money(toplam)} TL</td>
            </tr>
          </tfoot>
        </table>
        """
        html = build_report_html(firma, "ÇEK / SENET PORTFÖY LİSTESİ RAPORU", f"Tarih: {date.today()}", govde)
        HtmlReportDialog("Portföy Raporu", html, f"portfoy_raporu_{date.today()}.pdf", parent=self).exec_()

    def _on_bordrolar_context_menu(self, pos: QtCore.QPoint) -> QtWidgets.QMenu:
        row = self.tbl_bordrolar.rowAt(pos.y())
        if row >= 0:
            self.tbl_bordrolar.selectRow(row)
        menu = QtWidgets.QMenu(self)

        act_edit = menu.addAction("🔍 Bordroyu İncele / Formda Aç [F4 / Çift Tık]")
        act_edit.triggered.connect(self.edit_selected_bordro)

        act_print = menu.addAction("🖨️ Çek / Senet Bordrosunu Resmi Yazdır (A4) [F8]")
        act_print.triggered.connect(self.print_selected_bordro)

        menu.addSeparator()
        act_giris = menu.addAction("➕ Yeni Müşteri Çek / Senet Giriş Bordrosu [F3]")
        act_giris.triggered.connect(self.new_giris_bordrosu)

        act_cikis = menu.addAction("➕ Yeni Çıkış (Ciro / Takas) Bordrosu [F3]")
        act_cikis.triggered.connect(self.new_cikis_bordrosu)

        menu.addSeparator()
        act_csv = menu.addAction("📊 Bordro Listesini CSV / Excel'e Aktar")
        act_csv.triggered.connect(lambda: export_table_to_csv(self, self.tbl_bordrolar, "cek_senet_bordrolari.csv"))

        menu.addSeparator()
        act_sil = menu.addAction("🗑️ Seçili Bordroyu Sil [Del]")
        act_sil.triggered.connect(self.delete_selected_bordro)

        if QtWidgets.QApplication.platformName() != "offscreen":
            menu.exec_(self.tbl_bordrolar.viewport().mapToGlobal(pos))
        return menu

    def _on_kalemler_context_menu(self, pos: QtCore.QPoint) -> QtWidgets.QMenu:
        row = self.tbl_kalemler.rowAt(pos.y())
        if row >= 0:
            self.tbl_kalemler.selectRow(row)
        menu = QtWidgets.QMenu(self)

        act_add = menu.addAction("➕ Yeni Çek / Senet Satırı Ekle [Ins]")
        act_add.triggered.connect(lambda: self.add_kalem_row())

        act_kopya = menu.addAction("📋 Seçili Evrakı Kopyala / Çoğalt")
        act_kopya.triggered.connect(self.kopyala_secili_kalem)

        menu.addSeparator()
        act_del = menu.addAction("🗑️ Seçili Evrakı Bordrodan Çıkar [Del]")
        act_del.triggered.connect(self.delete_selected_kalem_row)

        if QtWidgets.QApplication.platformName() != "offscreen":
            menu.exec_(self.tbl_kalemler.viewport().mapToGlobal(pos))
        return menu

    def _on_portfoy_context_menu(self, pos: QtCore.QPoint) -> QtWidgets.QMenu:
        row = self.tbl_portfoy.rowAt(pos.y())
        if row >= 0:
            self.tbl_portfoy.selectRow(row)
        menu = QtWidgets.QMenu(self)

        sub_durum = menu.addMenu("🏷️ Evrak Durumunu Değiştir")
        act_takas = sub_durum.addAction("✅ Tahsile Verildi (Bankaya Takas)")
        act_takas.triggered.connect(lambda: self.durum_guncelle("TAHSILE_VERILDI"))

        act_tahsil = sub_durum.addAction("💰 Tahsil Edildi (Kasaya/Bankaya)")
        act_tahsil.triggered.connect(lambda: self.durum_guncelle("TAHSIL_EDILDI"))

        act_ciro = sub_durum.addAction("🔄 Ciro Edildi (Satıcıya Verildi)")
        act_ciro.triggered.connect(lambda: self.durum_guncelle("CIRO_EDILDI"))

        act_karsiliksiz = sub_durum.addAction("⚠️ Karşılıksız / Protestolu")
        act_karsiliksiz.triggered.connect(lambda: self.durum_guncelle("KARSILIKSIZ"))

        act_iade = sub_durum.addAction("↩️ İade Edildi (Müşteriye İade)")
        act_iade.triggered.connect(lambda: self.durum_guncelle("IADE_EDILDI"))

        menu.addSeparator()
        act_print = menu.addAction("🖨️ Portföy Listesini Yazdır / PDF [F8]")
        act_print.triggered.connect(self.print_portfoy_raporu)

        act_csv = menu.addAction("📊 Portföyü CSV / Excel'e Aktar")
        act_csv.triggered.connect(lambda: export_table_to_csv(self, self.tbl_portfoy, "cek_senet_portfoyu.csv"))

        if QtWidgets.QApplication.platformName() != "offscreen":
            menu.exec_(self.tbl_portfoy.viewport().mapToGlobal(pos))
        return menu

