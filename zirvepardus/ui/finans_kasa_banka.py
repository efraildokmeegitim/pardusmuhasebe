"""Zirve Finansman tarzı Kasa, Banka, Çek/Senet Portföyü ve Hızlı Gelir-Gider Modülleri."""

from __future__ import annotations

from datetime import date
from typing import Any, Callable

from PyQt5 import QtCore, QtGui, QtWidgets

from zirvepardus.config import KDV_ORANLARI
from zirvepardus.db.repository import Repository, fmt_money
from zirvepardus.ui.widgets import (
    FunctionKeyBar,
    HtmlReportDialog,
    attach_combo_picker,
    attach_hesap_picker,
    build_report_html,
    export_table_to_csv,
)


class ZirveFinansMiniKpi(QtWidgets.QFrame):
    """Zirve Finansman modern özet gösterge KPI kartı."""

    def __init__(
        self,
        title: str,
        icon: str,
        bg_color: str = "#F8FAFC",
        border_color: str = "#CBD5E1",
        val_color: str = "#0F172A",
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setStyleSheet(
            f"""
            QFrame {{
                background-color: #FFFFFF;
                border: 1px solid #CBD5E1;
                border-top: 3px solid {val_color};
                border-radius: 4px;
            }}
            """
        )
        layout = QtWidgets.QHBoxLayout(self)
        layout.setContentsMargins(10, 6, 10, 6)
        layout.setSpacing(10)

        lbl_icon = QtWidgets.QLabel(icon)
        lbl_icon.setStyleSheet("font-size: 20px; border: none; background: transparent;")
        layout.addWidget(lbl_icon, 0, QtCore.Qt.AlignVCenter)

        v = QtWidgets.QVBoxLayout()
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(1)
        lbl_t = QtWidgets.QLabel(title)
        lbl_t.setStyleSheet("font-size: 9.5px; font-weight: bold; color: #64748B; border: none; background: transparent; letter-spacing: 0.3px;")
        self.lbl_val = QtWidgets.QLabel("0,00 ₺")
        self.lbl_val.setStyleSheet(f"font-size: 13.5px; font-weight: bold; color: {val_color}; border: none; background: transparent;")
        v.addWidget(lbl_t)
        v.addWidget(self.lbl_val)
        layout.addLayout(v, 1)


class _KartFormDialog(QtWidgets.QDialog):
    """Kasa ve Banka Kartları için Ayrı Açılır Yeni / İncele / Değiştir Dialogu."""

    def __init__(
        self,
        title_prefix: str,
        form_group: QtWidgets.QWidget,
        on_save_cb: Callable[[], bool],
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._title_prefix = title_prefix
        self._form_group = form_group
        self._on_save_cb = on_save_cb
        self._mode = "NEW"
        self.setModal(True)
        is_banka = "Banka" in title_prefix
        self.resize(900, 470) if is_banka else self.resize(540, 360)

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(10, 8, 10, 10)
        root.setSpacing(6)

        from zirvepardus.ui.erp_adapter import attach_erp_dialog_header, get_active_erp_profile
        from zirvepardus.ui.zirve_classic_theme import (
            ZIRVE_FORM_DIALOG_QSS,
            zirve_form_bottom_bar,
            zirve_hline,
            zirve_metal_btn,
        )

        self._profil = get_active_erp_profile(parent)
        if self._profil == "KLASIK":
            self.setStyleSheet(ZIRVE_FORM_DIALOG_QSS)
        else:
            attach_erp_dialog_header(
                self,
                root,
                module_key="banka" if is_banka else "kasa",
                title_klasik=title_prefix,
                title_logo=f"{'BANKA HESAP KARTI' if is_banka else 'KASA KARTI'} (Tanımlama)",
                title_mikro=f"{'Banka Tanıtım Kartı' if is_banka else 'Kasa Tanıtım Kartı'}",
                mikro_kod="081100" if is_banka else "071100",
                on_save=self._on_save,
                profil=self._profil,
            )

        self.lbl_mode = QtWidgets.QLabel("")
        if self._profil == "KLASIK":
            self.lbl_mode.setVisible(False)
        root.addWidget(self.lbl_mode)
        root.addWidget(self._form_group, 1)

        if self._profil == "KLASIK":
            root.addWidget(zirve_hline())
            btn_row, self.btn_save, self.btn_save_new, btn_close = zirve_form_bottom_bar(
                "Kaydet / Çık (F2)", "Kaydet / Yeni Kart (F6)", "Kapat (Esc)"
            )
            self.btn_switch_edit = zirve_metal_btn("Değiştir Moduna Geç", min_h=27)
            self.btn_switch_edit.clicked.connect(lambda: self.set_mode("EDIT"))
            btn_row.insertWidget(0, self.btn_switch_edit)
            self.btn_save.clicked.connect(self._on_save)
            self.btn_save_new.clicked.connect(self._on_save_new)
            btn_close.clicked.connect(self.reject)
            root.addLayout(btn_row)
            QtWidgets.QShortcut(QtGui.QKeySequence("F6"), self, self._on_save_new)
        else:
            btn_row = QtWidgets.QHBoxLayout()
            btn_row.setSpacing(6)
            self.btn_switch_edit = QtWidgets.QPushButton("✏️ Değiştir Moduna Geç")
            self.btn_switch_edit.clicked.connect(lambda: self.set_mode("EDIT"))
            btn_row.addWidget(self.btn_switch_edit)
            btn_row.addStretch()

            save_txt = "💾 Sakla [Alt+S]" if self._profil == "MIKRO" else "💾 Kaydet [F2]"
            self.btn_save = QtWidgets.QPushButton(save_txt)
            self.btn_save.setObjectName("PrimaryBtn")
            self.btn_save.clicked.connect(self._on_save)
            btn_row.addWidget(self.btn_save)
            self.btn_save_new = None

            btn_close = QtWidgets.QPushButton("Kapat [Esc]")
            btn_close.clicked.connect(self.reject)
            btn_row.addWidget(btn_close)
            root.addLayout(btn_row)

        QtWidgets.QShortcut(QtGui.QKeySequence("F2"), self, self._on_save)

    def _on_save(self) -> None:
        if self._mode == "INSPECT":
            return
        if self._on_save_cb():
            self.accept()

    def _on_save_new(self) -> None:
        if self._mode == "INSPECT":
            return
        if self._on_save_cb():
            for w in self._form_group.findChildren(QtWidgets.QLineEdit):
                if not w.isReadOnly():
                    w.clear()
            self.set_mode("NEW")

    def set_mode(self, mode: str) -> None:
        self._mode = mode
        ro = mode == "INSPECT"
        if mode == "NEW":
            self.setWindowTitle(f"Yeni {self._title_prefix}")
            self.lbl_mode.setText(f"➕ YENİ {self._title_prefix.upper()} TANIMLAMA")
            self.lbl_mode.setStyleSheet(
                "background: #EFF6FF; border: 1px solid #BFDBFE; border-radius: 4px; "
                "padding: 6px 10px; font-weight: bold; color: #1E3A8A;"
            )
        elif mode == "INSPECT":
            self.setWindowTitle(f"{self._title_prefix} İnceleme (Salt Okunur)")
            self.lbl_mode.setText(f"👁 {self._title_prefix.upper()} İNCELEME MODU (Salt Okunur)")
            self.lbl_mode.setStyleSheet(
                "background: #FEF3C7; border: 1px solid #F59E0B; border-radius: 4px; "
                "padding: 6px 10px; font-weight: bold; color: #92400E;"
            )
        else:
            self.setWindowTitle(f"{self._title_prefix} Değiştirme / Güncelleme")
            self.lbl_mode.setText(f"✏️ {self._title_prefix.upper()} DÜZENLEME MODU")
            self.lbl_mode.setStyleSheet(
                "background: #ECFDF5; border: 1px solid #10B981; border-radius: 4px; "
                "padding: 6px 10px; font-weight: bold; color: #065F46;"
            )

        for w in self._form_group.findChildren(QtWidgets.QLineEdit):
            w.setReadOnly(ro)
        for w in self._form_group.findChildren(QtWidgets.QComboBox):
            w.setEnabled(not ro)
        for w in self._form_group.findChildren(QtWidgets.QDoubleSpinBox):
            w.setReadOnly(ro)
        for w in self._form_group.findChildren(QtWidgets.QTextEdit):
            w.setReadOnly(ro)
        self.btn_save.setVisible(not ro)
        if getattr(self, "btn_save_new", None) is not None:
            self.btn_save_new.setVisible(not ro)
        self.btn_switch_edit.setVisible(ro)


class KasaModuleWidget(QtWidgets.QWidget):
    """Zirve Finansman Profesyonel Kasa, Günlük Kasa Defteri ve Çoklu Kasa Yönetim Modülü."""

    veri_degisti = QtCore.pyqtSignal()

    def __init__(
        self, repo: Repository, firma_id: int, close_cb: Callable[[], None], parent: QtWidgets.QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.close_cb = close_cb

        from zirvepardus.ui.zirve_classic_theme import (
            ZIRVE_CLASSIC_PAGE_CSS,
            ZIRVE_SILVER_GRID_CSS,
            zirve_metal_btn,
        )

        self.setStyleSheet(ZIRVE_CLASSIC_PAGE_CSS)

        vbox = QtWidgets.QVBoxLayout(self)
        vbox.setContentsMargins(6, 5, 6, 4)
        vbox.setSpacing(4)

        # 1. Uyumluluk için KPI kartları (gizli; testler tarafından okunur)
        kpi_host = QtWidgets.QWidget()
        kpi_host.setVisible(False)
        kpi_row = QtWidgets.QHBoxLayout(kpi_host)
        self.kpi_mevcut = ZirveFinansMiniKpi("TOPLAM KASA MEVCUDU", "💰", "#ECFDF5", "#A7F3D0", "#065F46")
        self.kpi_tahsilat = ZirveFinansMiniKpi("DÖNEM TAHSİLAT (+)", "🟢", "#EFF6FF", "#BFDBFE", "#1E40AF")
        self.kpi_tediye = ZirveFinansMiniKpi("DÖNEM TEDİYE (-)", "🔴", "#FEF2F2", "#FECACA", "#991B1B")
        self.kpi_kasa_sayisi = ZirveFinansMiniKpi("TANIMLI KASA KARTI", "🏢", "#F8FAFC", "#E2E8F0", "#334155")
        self.lbl_kpi_mevcut = self.kpi_mevcut.lbl_val
        self.lbl_kpi_tahsilat = self.kpi_tahsilat.lbl_val
        self.lbl_kpi_tediye = self.kpi_tediye.lbl_val
        self.lbl_kpi_kasa_sayisi = self.kpi_kasa_sayisi.lbl_val
        for kw in (self.kpi_mevcut, self.kpi_tahsilat, self.kpi_tediye, self.kpi_kasa_sayisi):
            kpi_row.addWidget(kw)
        vbox.addWidget(kpi_host)

        # 2. Klasik Zirve Kasa Tek Ekran Master-Detail (KASA .png ile birebir)
        self.tabs = QtWidgets.QTabWidget()
        self.tabs.setObjectName("KasaTabs")
        self.tabs.tabBar().setVisible(False)

        tab_defter = QtWidgets.QWidget()
        t1_layout = QtWidgets.QVBoxLayout(tab_defter)
        t1_layout.setContentsMargins(2, 2, 2, 2)
        t1_layout.setSpacing(4)

        # Üst 5'li Metalik Buton Barı
        top_bar = QtWidgets.QHBoxLayout()
        top_bar.setSpacing(6)
        btn_yeni_k = zirve_metal_btn("Yeni Kasa Kartı (F3)")
        btn_yeni_k.clicked.connect(self.open_new_kasa_dialog)
        btn_duz_k = zirve_metal_btn("Kart İncele - Düzelt (F4)")
        btn_duz_k.clicked.connect(self.open_edit_kasa_dialog)
        btn_sil_k = zirve_metal_btn("Kart Sil (Ctrl+Del)")
        btn_sil_k.clicked.connect(self.delete_kasa_karti)
        btn_odm_tah = zirve_metal_btn("Ödeme / Tahsilat")
        btn_odm_tah.clicked.connect(lambda: self.open_yeni_fis_dialog("TAHSILAT"))
        btn_kpt = zirve_metal_btn("Kapat (Esc)", text_color="#8B0000")
        btn_kpt.clicked.connect(self.close_cb)
        for b in (btn_yeni_k, btn_duz_k, btn_sil_k, btn_odm_tah, btn_kpt):
            top_bar.addWidget(b, 1)
        t1_layout.addLayout(top_bar)

        splitter = QtWidgets.QSplitter(QtCore.Qt.Vertical)

        # Üst Master Tablo: Kasa Kartları
        self.tbl_kasalar = QtWidgets.QTableWidget(0, 5)
        self.tbl_kasalar.setHorizontalHeaderLabels(
            ["Kasa Kodu", "Kasa Adı", "Para Birimi", "Muhasebe Kodu", "Bakiye (TL)"]
        )
        self.tbl_kasalar.setStyleSheet(ZIRVE_SILVER_GRID_CSS)
        self.tbl_kasalar.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_kasalar.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_kasalar.setAlternatingRowColors(True)
        self.tbl_kasalar.verticalHeader().setVisible(False)
        self.tbl_kasalar.horizontalHeader().setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
        self.tbl_kasalar.itemSelectionChanged.connect(self._on_kasa_card_selected)
        self.tbl_kasalar.doubleClicked.connect(self.open_inspect_kasa_dialog)
        self.tbl_kasalar.setContextMenuPolicy(QtCore.Qt.ContextMenuPolicy.CustomContextMenu)
        self.tbl_kasalar.customContextMenuRequested.connect(self._on_kasa_card_context_menu)
        splitter.addWidget(self.tbl_kasalar)

        # Alt Detail Alanı: Orta İşlem Şeridi + Hareketler Tablosu + Alt Rapor Barı
        bottom_w = QtWidgets.QWidget()
        bv = QtWidgets.QVBoxLayout(bottom_w)
        bv.setContentsMargins(0, 2, 0, 0)
        bv.setSpacing(4)

        mid_grid = QtWidgets.QGridLayout()
        mid_grid.setSpacing(4)
        b_kfis = zirve_metal_btn("Kasa Fiş İşlemleri (Ctrl+F5)", min_h=23)
        kfis_menu = QtWidgets.QMenu(b_kfis)
        kfis_menu.addAction("Kasa Tahsilat Fişi", lambda: self.open_yeni_fis_dialog("TAHSILAT"))
        kfis_menu.addAction("Kasa Ödeme Fişi", lambda: self.open_yeni_fis_dialog("ODEME"))
        kfis_menu.addSeparator()
        kfis_menu.addAction("Kasa Virman Fişi", self.open_kasa_virman_dialog)
        kfis_menu.addAction("Kasa Açılış Fişi", self.open_kasa_acilis_dialog)
        kfis_menu.addSeparator()
        kfis_menu.addAction("Ödeme / Tahsilat Tablosu", self.open_odeme_tahsilat_tablosu)
        b_kfis.setMenu(kfis_menu)
        self.b_kfis = b_kfis
        b_cfis = zirve_metal_btn("Cari Fiş İşlemleri (F8)", min_h=23)
        cfis_menu = QtWidgets.QMenu(b_cfis)
        cfis_menu.addAction("Cari Ödeme Fişi", lambda: self.open_cari_odeme_tahsilat_dialog("ODEME"))
        cfis_menu.addAction("Cari Tahsilat Fişi", lambda: self.open_cari_odeme_tahsilat_dialog("TAHSILAT"))
        cfis_menu.addAction("Cari Dekont", self.open_cari_dekont_dialog)
        b_cfis.setMenu(cfis_menu)
        self.b_cfis = b_cfis

        b_bfis = zirve_metal_btn("Banka Fiş İşlemleri (F9)", min_h=23)
        b_bfis.clicked.connect(self.open_banka_fisi_dialog)
        self.b_bfis = b_bfis

        b_csen = zirve_metal_btn("Çek / Senet İşlemleri (F6)", min_h=23)
        b_csen.clicked.connect(self.open_cek_senet_durum_dialog)
        self.b_csen = b_csen

        b_evr = zirve_metal_btn("Evrak Bul (Alt + B)", min_h=23)
        b_evr.clicked.connect(self.find_evrak_dialog)
        self.b_evr = b_evr

        b_inc = zirve_metal_btn("Fiş İncele (Alt + N)", min_h=23)
        b_inc.clicked.connect(lambda: self.open_yeni_fis_dialog("TAHSILAT"))
        b_fdz = zirve_metal_btn("Fiş Düzelt (F7)", min_h=23)
        b_fdz.clicked.connect(lambda: self.open_yeni_fis_dialog("ODEME"))
        b_fsil = zirve_metal_btn("Fiş Sil (Ctrl + Del)", min_h=23)
        b_fsil.clicked.connect(self.delete_secili_hareket)

        b_har = zirve_metal_btn("Hareketler", text_color="#8B0000", min_h=23)
        b_har.clicked.connect(self.refresh_defter)
        self.dt_baslangic = QtWidgets.QDateEdit(QtCore.QDate(2026, 1, 1))
        self.dt_baslangic.setCalendarPopup(True)
        self.dt_baslangic.setDisplayFormat("dd.MM.yyyy")
        self.dt_bitis = QtWidgets.QDateEdit(QtCore.QDate(2026, 12, 31))
        self.dt_bitis.setCalendarPopup(True)
        self.dt_bitis.setDisplayFormat("dd.MM.yyyy")
        self.dt_baslangic.dateChanged.connect(self.refresh_defter)
        self.dt_bitis.dateChanged.connect(self.refresh_defter)

        mid_grid.addWidget(b_kfis, 0, 0)
        mid_grid.addWidget(b_cfis, 0, 1)
        mid_grid.addWidget(b_bfis, 0, 2)
        mid_grid.addWidget(b_csen, 0, 3)

        mid_grid.addWidget(b_evr, 1, 0)
        mid_grid.addWidget(b_inc, 1, 1)
        mid_grid.addWidget(b_fdz, 1, 2)
        mid_grid.addWidget(b_fsil, 1, 3)

        w_tar = QtWidgets.QWidget()
        ht = QtWidgets.QHBoxLayout(w_tar)
        ht.setContentsMargins(0, 0, 0, 0)
        ht.setSpacing(6)
        ht.addWidget(QtWidgets.QLabel("Başlangıç Tarihi"))
        ht.addWidget(self.dt_baslangic)
        ht.addWidget(QtWidgets.QLabel("Bitiş Tarihi"))
        ht.addWidget(self.dt_bitis)
        ht.addStretch(1)
        mid_grid.addWidget(b_har, 2, 0)
        mid_grid.addWidget(w_tar, 2, 1, 1, 3)
        bv.addLayout(mid_grid)

        self.table = QtWidgets.QTableWidget(0, 8)
        self.table.setHorizontalHeaderLabels(
            ["Tarih", "Makbuz No", "Kasa", "İşlem Türü", "Cari / Muhatap", "Açıklama", "Tahsilat (+)", "Ödeme (-)"]
        )
        self.table.setStyleSheet(ZIRVE_SILVER_GRID_CSS)
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(5, QtWidgets.QHeaderView.Stretch)
        self.table.setContextMenuPolicy(QtCore.Qt.ContextMenuPolicy.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self._on_hareket_context_menu)
        bv.addWidget(self.table, 1)

        self.lbl_bakiye = QtWidgets.QLabel("Genel Toplam")
        self.lbl_bakiye.setAlignment(QtCore.Qt.AlignCenter)
        self.lbl_bakiye.setStyleSheet(
            "background: #EAEAEA; border: 1px solid #C0C0C0; color: #8B0000; padding: 3px 10px; "
            "font-weight: bold; font-size: 11px;"
        )
        bv.addWidget(self.lbl_bakiye)

        bot_bar = QtWidgets.QHBoxLayout()
        bot_bar.setSpacing(6)
        b_ek_yaz = zirve_metal_btn("Ekstre Yazdır (Alt+Y)", text_color="#8B0000", min_h=24)
        b_ek_yaz.clicked.connect(self.print_kasa_defteri)
        b_fis_yaz = zirve_metal_btn("Fiş Yazdır (Alt+F)", text_color="#8B0000", min_h=24)
        b_fis_yaz.clicked.connect(self.print_kasa_defteri)
        self.b_fis_yaz = b_fis_yaz
        b_rapor = zirve_metal_btn("Raporlar (F5)", text_color="#8B0000", min_h=24)
        b_rapor.clicked.connect(lambda: self.tabs.setCurrentIndex(2 if self.tabs.currentIndex() == 0 else 0))
        chk_flt = QtWidgets.QCheckBox("Filtre Seçenekleri Görünsün")
        bot_bar.addWidget(b_ek_yaz, 1)
        bot_bar.addWidget(b_fis_yaz, 1)
        bot_bar.addWidget(b_rapor, 1)
        bot_bar.addWidget(chk_flt)
        bv.addLayout(bot_bar)

        splitter.addWidget(bottom_w)
        splitter.setSizes([180, 380])
        t1_layout.addWidget(splitter, 1)
        self.tabs.addTab(tab_defter, "💰 Günlük Kasa Defteri ve Hareketler")

        # Gizli Uyumluluk Konteyneri (mevcut testler & hızlı form alanları)
        compat_host = QtWidgets.QWidget()
        compat_host.setVisible(False)
        cl = QtWidgets.QVBoxLayout(compat_host)
        self.cmb_filtre_kasa = QtWidgets.QComboBox()
        self.cmb_filtre_kasa.currentIndexChanged.connect(self.refresh_defter)
        self.txt_ara_kasa = QtWidgets.QLineEdit()
        self.txt_ara_kasa.textChanged.connect(self._apply_kasa_search)
        self.cmb_islem_kasa = QtWidgets.QComboBox()
        self.cmb_yon = QtWidgets.QComboBox()
        self.cmb_yon.addItem("Nakit Tahsilat — Kasaya Giriş (+)", "GIRIS")
        self.cmb_yon.addItem("Nakit Tediye — Kasadan Çıkış (-)", "CIKIS")
        self.dt_tarih = QtWidgets.QDateEdit(QtCore.QDate.currentDate())
        self.dt_tarih.setDisplayFormat("yyyy-MM-dd")
        self.txt_makbuz = QtWidgets.QLineEdit("KSA-001")
        self.cmb_cari = QtWidgets.QComboBox()
        self.cmb_satici = QtWidgets.QComboBox()
        self._refresh_satici_combo()
        self.txt_karsi_muh = QtWidgets.QLineEdit()
        self.spn_tutar = QtWidgets.QDoubleSpinBox()
        self.spn_tutar.setRange(0.0, 999_999_999.0)
        self.txt_ack = QtWidgets.QLineEdit()
        self.chk_entegre = QtWidgets.QCheckBox()
        self.chk_entegre.setChecked(True)
        for cw in (
            self.cmb_filtre_kasa, self.txt_ara_kasa, self.cmb_islem_kasa, self.cmb_yon,
            self.dt_tarih, self.txt_makbuz, self.cmb_cari, self.cmb_satici,
            self.txt_karsi_muh, self.spn_tutar, self.txt_ack, self.chk_entegre,
        ):
            cl.addWidget(cw)
        vbox.addWidget(compat_host)

        # SEKME 2: KASA KARTLARI (Uyumluluk sekmesi)
        from zirvepardus.ui.zirve_classic_theme import zirve_field_label

        tab_kasalar = QtWidgets.QWidget()
        grp_kform = QtWidgets.QGroupBox("Kasa Kartı Bilgileri")
        kfl = QtWidgets.QGridLayout(grp_kform)
        kfl.setContentsMargins(12, 14, 12, 12)
        kfl.setHorizontalSpacing(10)
        kfl.setVerticalSpacing(7)
        self.txt_kasa_kod = QtWidgets.QLineEdit()
        self.txt_kasa_ad = QtWidgets.QLineEdit()
        self.txt_kasa_aciklama = QtWidgets.QLineEdit()
        self.txt_kasa_muh = QtWidgets.QLineEdit("100.01")
        self.txt_kasa_ent_kodu = QtWidgets.QLineEdit("1")
        self.cmb_kasa_pb = QtWidgets.QComboBox()
        self.cmb_kasa_pb.addItems(["TRY", "USD", "EUR", "GBP"])
        self.txt_kasa_ozel_kod = QtWidgets.QLineEdit()

        kasa_rows = [
            ("Kasa Kodu :", self.txt_kasa_kod),
            ("Kasa Adı :", self.txt_kasa_ad),
            ("Kasa Açıklaması :", self.txt_kasa_aciklama),
            ("Muh. Kodu (F1) :", attach_hesap_picker(self.txt_kasa_muh, self.repo, self.firma_id, self)),
            ("Ent. Kodu :", self.txt_kasa_ent_kodu),
            ("Döviz Cinsi :", self.cmb_kasa_pb),
            ("Özel Kod :", self.txt_kasa_ozel_kod),
        ]
        for r_idx, (lbl_t, w_ctrl) in enumerate(kasa_rows):
            kfl.addWidget(zirve_field_label(lbl_t, "blue"), r_idx, 0)
            kfl.addWidget(w_ctrl, r_idx, 1)
        kfl.setColumnStretch(1, 1)
        self._kasa_dlg = _KartFormDialog("Kasa Kartı", grp_kform, self.save_kasa_karti, self)

        self.tabs.addTab(tab_kasalar, "🏢 Kasa Kartları")
        from zirvepardus.ui.raporlar import attach_raporlar_tab
        self.raporlar_tab = attach_raporlar_tab(self.tabs, self.repo, self.firma_id, "kasa")
        vbox.addWidget(self.tabs, 1)

        # 3. Alt Fonksiyon Tuş Çubuğu
        vbox.addWidget(
            FunctionKeyBar(
                self,
                [
                    ("F2", "Kasa Fişini Kaydet", self.save_hareket),
                    ("F3", "Arama", lambda: self.txt_ara_kasa.setFocus()),
                    ("F5", "Yenile", self.refresh_all),
                    ("F8", "Günlük Kasa Defteri Raporu", self.print_kasa_defteri),
                    ("Esc", "Modülü Kapat", self.close_cb),
                ],
            )
        )

        from zirvepardus.ui.erp_adapter import attach_erp_strip
        attach_erp_strip(
            self,
            vbox,
            "kasa",
            on_new=lambda: self.open_yeni_fis_dialog("TAHSILAT"),
            on_save=self.save_hareket,
            on_guide=lambda: self.tabs.setCurrentIndex(1),
            f9_actions=[
                ("🧾 Yeni Kasa Fişi (Ayrı Pencere)", lambda: self.open_yeni_fis_dialog("TAHSILAT")),
                ("Kasa Fişini Kaydet", self.save_hareket),
                ("Kasa Kartları", lambda: self.tabs.setCurrentIndex(1)),
                ("Günlük Kasa Defteri", self.print_kasa_defteri),
            ],
            show_evrak_seri=True,
        )

        self.secili_kasa_id: int | None = None
        self._current_kasa_rows: list[dict[str, Any]] = []
        self.refresh_all()

    def open_yeni_fis_dialog(self, default_tur: str = "TAHSILAT") -> None:
        from zirvepardus.ui.erp_adapter import get_active_erp_profile

        default_kasa_id = self.cmb_islem_kasa.currentData()
        if get_active_erp_profile(self) == "KLASIK":
            from zirvepardus.ui.zirve_finansman_dialogs import ZirveKasaFisiDialog

            dlg = ZirveKasaFisiDialog(
                self.repo,
                self.firma_id,
                default_tur=default_tur,
                default_kasa_id=default_kasa_id,
                parent=self,
            )
            if dlg.exec_() == QtWidgets.QDialog.Accepted or dlg.saved_ids:
                self.refresh_all()
                self.veri_degisti.emit()
            return

        from zirvepardus.ui.erp_forms import open_kasa_fisi_form

        if open_kasa_fisi_form(
            self.repo,
            self.firma_id,
            parent=self,
            default_tur=default_tur,
            default_kasa_id=default_kasa_id,
        ):
            self.refresh_all()
            self.veri_degisti.emit()

    def open_kasa_virman_dialog(self) -> None:
        from zirvepardus.ui.zirve_finansman_dialogs import ZirveKasaVirmanDialog

        dlg = ZirveKasaVirmanDialog(self.repo, self.firma_id, default_kasa_id=self.secili_kasa_id, parent=self)
        if dlg.exec_() == QtWidgets.QDialog.Accepted or dlg.saved_ids:
            self.refresh_all()
            self.veri_degisti.emit()

    def open_kasa_acilis_dialog(self) -> None:
        from zirvepardus.ui.zirve_finansman_dialogs import ZirveKasaAcilisDialog

        dlg = ZirveKasaAcilisDialog(self.repo, self.firma_id, default_kasa_id=self.secili_kasa_id, parent=self)
        if dlg.exec_() == QtWidgets.QDialog.Accepted or dlg.saved_ids:
            self.refresh_all()
            self.veri_degisti.emit()

    def open_odeme_tahsilat_tablosu(self) -> None:
        from zirvepardus.ui.zirve_finansman_dialogs import ZirveOdemeTahsilatTablosuDialog

        dlg = ZirveOdemeTahsilatTablosuDialog(self.repo, self.firma_id, parent=self)
        dlg.exec_()

    def open_cari_odeme_tahsilat_dialog(self, islem_tipi: str = "ODEME") -> None:
        from zirvepardus.ui.zirve_finansman_dialogs import ZirveCariOdemeTahsilatDialog

        dlg = ZirveCariOdemeTahsilatDialog(self.repo, self.firma_id, islem_tipi=islem_tipi, parent=self)
        if dlg.exec_() == QtWidgets.QDialog.Accepted or dlg.saved_ids:
            self.refresh_all()
            self.veri_degisti.emit()

    def open_cari_dekont_dialog(self) -> None:
        from zirvepardus.ui.zirve_finansman_dialogs import ZirveCariDekontDialog

        dlg = ZirveCariDekontDialog(self.repo, self.firma_id, parent=self)
        if dlg.exec_() == QtWidgets.QDialog.Accepted or dlg.saved_ids:
            self.refresh_all()
            self.veri_degisti.emit()

    def open_banka_fisi_dialog(self) -> None:
        from zirvepardus.ui.zirve_finansman_dialogs import ZirveBankaFisiDialog

        dlg = ZirveBankaFisiDialog(self.repo, self.firma_id, parent=self)
        if dlg.exec_() == QtWidgets.QDialog.Accepted or dlg.saved_ids:
            self.refresh_all()
            self.veri_degisti.emit()

    def open_cek_senet_durum_dialog(self) -> None:
        from zirvepardus.ui.zirve_finansman_dialogs import ZirveCekSenetDurumDegistirDialog

        dlg = ZirveCekSenetDurumDegistirDialog(self.repo, self.firma_id, parent=self)
        if dlg.exec_() == QtWidgets.QDialog.Accepted or dlg.updated_count:
            self.refresh_all()
            self.veri_degisti.emit()

    def find_evrak_dialog(self) -> None:
        txt, ok = QtWidgets.QInputDialog.getText(self, "Evrak Bul", "Evrak No veya Açıklama:")
        if not ok or not txt.strip():
            return
        q = txt.strip().upper()
        for r in range(self.table.rowCount()):
            row_txt = " ".join(self.table.item(r, c).text().upper() if self.table.item(r, c) else "" for c in range(self.table.columnCount()))
            if q in row_txt:
                self.table.selectRow(r)
                return
        QtWidgets.QMessageBox.information(self, "Evrak Bul", f"'{txt}' ile eşleşen hareket bulunamadı.")

    # Tarih Hızlı Filtreleri
    def _set_today(self) -> None:
        bugun = QtCore.QDate.currentDate()
        self.dt_baslangic.setDate(bugun)
        self.dt_bitis.setDate(bugun)
        self.refresh_defter()

    def _set_this_week(self) -> None:
        bugun = QtCore.QDate.currentDate()
        pzt = bugun.addDays(-(bugun.dayOfWeek() - 1))
        self.dt_baslangic.setDate(pzt)
        self.dt_bitis.setDate(bugun)
        self.refresh_defter()

    def _set_this_month(self) -> None:
        bugun = QtCore.QDate.currentDate()
        self.dt_baslangic.setDate(QtCore.QDate(bugun.year(), bugun.month(), 1))
        self.dt_bitis.setDate(bugun)
        self.refresh_defter()

    def _set_all_dates(self) -> None:
        self.dt_baslangic.setDate(QtCore.QDate(2020, 1, 1))
        self.dt_bitis.setDate(QtCore.QDate.currentDate().addYears(1))
        self.refresh_defter()

    def refresh_all(self) -> None:
        self.refresh_kasa_listesi()
        self.refresh_defter()

    def refresh_kasa_listesi(self) -> None:
        kasalar = self.repo.list_kasalar(self.firma_id)

        # Kullanıcı Kasa Yetki Kısıtlaması (Resmi Zirve / Pardus Kasa İzni)
        aktif_user = getattr(self.parent(), "kullanici_adi", "SERVER") if self.parent() else "SERVER"
        if aktif_user.upper() != "SERVER":
            kasa_izinler = self.repo.get_kullanici_kasa_yetkileri(aktif_user, self.firma_id)
            kasalar = [k for k in kasalar if kasa_izinler.get(int(k["id"]), True)]

        # Kartlar tablosu
        self.tbl_kasalar.setRowCount(len(kasalar))
        for i, k in enumerate(kasalar):
            self.tbl_kasalar.setItem(i, 0, QtWidgets.QTableWidgetItem(k["kod"]))
            self.tbl_kasalar.setItem(i, 1, QtWidgets.QTableWidgetItem(k["ad"]))
            self.tbl_kasalar.setItem(i, 2, QtWidgets.QTableWidgetItem(k.get("para_birimi", "TRY")))
            self.tbl_kasalar.setItem(i, 3, QtWidgets.QTableWidgetItem(k.get("muhasebe_kodu", "100.01")))
            it_b = QtWidgets.QTableWidgetItem(fmt_money(k["bakiye"]))
            it_b.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
            self.tbl_kasalar.setItem(i, 4, it_b)
            self.tbl_kasalar.item(i, 0).setData(QtCore.Qt.UserRole, int(k["id"]))

        # Açılır kutular
        cur_islem_data = self.cmb_islem_kasa.currentData()
        cur_flt_data = self.cmb_filtre_kasa.currentData()

        self.cmb_islem_kasa.clear()
        self.cmb_filtre_kasa.clear()
        self.cmb_filtre_kasa.addItem("★ Tüm Kasalar", None)

        for k in kasalar:
            txt = f"{k['kod']} - {k['ad']} ({fmt_money(k['bakiye'])} TL)"
            self.cmb_islem_kasa.addItem(txt, k["id"])
            self.cmb_filtre_kasa.addItem(f"{k['kod']} - {k['ad']}", k["id"])

        if cur_islem_data:
            idx = self.cmb_islem_kasa.findData(cur_islem_data)
            if idx >= 0:
                self.cmb_islem_kasa.setCurrentIndex(idx)
        if cur_flt_data:
            idx = self.cmb_filtre_kasa.findData(cur_flt_data)
            if idx >= 0:
                self.cmb_filtre_kasa.setCurrentIndex(idx)

        # Cari açılır kutusu
        self.cmb_cari.clear()
        self.cmb_cari.addItem("-- Cari Seçilmedi (Doğrudan Masraf / Gelir) --", None)
        for c in self.repo.list_cariler(self.firma_id):
            self.cmb_cari.addItem(f"{c['kod']} - {c['unvan']}", c["id"])

        self._refresh_satici_combo()

        # KPI: Kasa Sayısı ve Mevcut
        top_mevcut = sum(k["bakiye"] for k in kasalar)
        self.lbl_kpi_mevcut.setText(f"₺ {fmt_money(top_mevcut)}")
        self.lbl_kpi_kasa_sayisi.setText(f"{len(kasalar)} Adet Kasa")

    def refresh_defter(self) -> None:
        kasa_id = self.cmb_filtre_kasa.currentData()
        d_bas = self.dt_baslangic.date().toString("yyyy-MM-dd")
        d_bit = self.dt_bitis.date().toString("yyyy-MM-dd")

        res = self.repo.get_gunluk_kasa_defteri(
            firma_id=self.firma_id,
            kasa_id=kasa_id,
            baslangic_tarihi=d_bas,
            bitis_tarihi=d_bit,
        )

        self._current_kasa_rows = res["hareketler"]
        self.lbl_kpi_tahsilat.setText(f"₺ {fmt_money(res['toplam_giris'])}")
        self.lbl_kpi_tediye.setText(f"₺ {fmt_money(res['toplam_cikis'])}")

        self.lbl_bakiye.setText(
            f"Önceki Devir: {fmt_money(res['devir_bakiye'])} TL   |   "
            f"Dönem Tahsilatı (+): {fmt_money(res['toplam_giris'])} TL   |   "
            f"Dönem Tediyesi (-): {fmt_money(res['toplam_cikis'])} TL   |   "
            f"GÜNCEL KASA BAKİYESİ: {fmt_money(res['kapanis_bakiye'])} TL"
        )

        self._render_table(self._current_kasa_rows)

    def _render_table(self, rows: list[dict[str, Any]]) -> None:
        self.table.setRowCount(len(rows))
        for i, r in enumerate(rows):
            yon_lbl = "Giriş (Tahsilat)" if r["islem_yonu"] == "GIRIS" else "Çıkış (Tediye)"
            vals = [
                r["tarih"],
                r["makbuz_no"],
                r.get("kasa_adi", ""),
                yon_lbl,
                r.get("cari_unvan") or "-",
                r["aciklama"],
                fmt_money(r["giris"]) if float(r["giris"]) > 0 else "",
                fmt_money(r["cikis"]) if float(r["cikis"]) > 0 else "",
            ]
            for c_i, val in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(val)
                if c_i == 0:
                    it.setData(QtCore.Qt.UserRole, int(r["id"]))
                if c_i in (6, 7):
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                    if c_i == 6 and val:
                        it.setForeground(QtGui.QBrush(QtGui.QColor("#15803D")))
                    elif c_i == 7 and val:
                        it.setForeground(QtGui.QBrush(QtGui.QColor("#B91C1C")))
                self.table.setItem(i, c_i, it)

    def _apply_kasa_search(self, q: str) -> None:
        q = q.strip().lower()
        if not q:
            self._render_table(self._current_kasa_rows)
            return
        filt = [
            r
            for r in self._current_kasa_rows
            if q in r.get("makbuz_no", "").lower()
            or q in r.get("aciklama", "").lower()
            or q in (r.get("cari_unvan") or "").lower()
            or q in r.get("kasa_adi", "").lower()
        ]
        self._render_table(filt)

    def _refresh_satici_combo(self) -> None:
        if not hasattr(self, "cmb_satici"):
            return
        cur = self.cmb_satici.currentData() or ""
        self.cmb_satici.clear()
        self.cmb_satici.addItem("--- Satıcı Yok ---", "")
        for s in self.repo.list_saticilar(self.firma_id, sadece_aktif=True):
            self.cmb_satici.addItem(f"[{s['kod']}] {s['ad_soyad']}", s["kod"])
        idx = self.cmb_satici.findData(cur)
        if idx >= 0:
            self.cmb_satici.setCurrentIndex(idx)

    def save_hareket(self) -> None:
        kasa_id = self.cmb_islem_kasa.currentData()
        if not kasa_id:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Kasa Seçilmedi", "Lütfen işlem yapılacak kasayı seçiniz.")
            return

        tutar = self.spn_tutar.value()
        if tutar <= 0:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Geçersiz Tutar", "Lütfen sıfırdan büyük bir tutar giriniz.")
            return

        try:
            sat_kod = self.cmb_satici.currentData() if hasattr(self, "cmb_satici") else ""
            self.repo.save_kasa_hareketi(
                firma_id=self.firma_id,
                kasa_id=int(kasa_id),
                tarih=self.dt_tarih.date().toString("yyyy-MM-dd"),
                makbuz_no=self.txt_makbuz.text(),
                islem_yonu=self.cmb_yon.currentData(),
                tutar=tutar,
                aciklama=self.txt_ack.text() or "Kasa İşlemi",
                cari_id=self.cmb_cari.currentData(),
                karsi_muh_kodu=self.txt_karsi_muh.text(),
                entegre_et=self.chk_entegre.isChecked(),
                satici_kodu=sat_kod or "",
            )
            self.spn_tutar.setValue(0.0)
            self.txt_ack.clear()
            # Makbuz numarasını otomatik artır
            cur_m = self.txt_makbuz.text().strip()
            if "-" in cur_m:
                prefix, num = cur_m.rsplit("-", 1)
                if num.isdigit():
                    self.txt_makbuz.setText(f"{prefix}-{int(num) + 1:03d}")

            self.refresh_all()
            self.veri_degisti.emit()
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.information(self, "Kayıt Başarılı", "Kasa işlemi başarıyla kaydedildi.")
        except Exception as exc:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Kasa Hatası", str(exc))

    def delete_secili_hareket(self) -> None:
        r = self.table.currentRow()
        if r < 0:
            return
        hid = self.table.item(r, 0).data(QtCore.Qt.UserRole)
        if not hid:
            return

        if QtWidgets.QApplication.platformName() == "offscreen":
            onay = True
        else:
            onay = (
                QtWidgets.QMessageBox.question(
                    self,
                    "Fişi Sil",
                    "Seçili kasa hareketi ve ilgili muhasebe/cari kayıtları silinecektir. Onaylıyor musunuz?",
                    QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No,
                )
                == QtWidgets.QMessageBox.Yes
            )

        if onay:
            self.repo.delete_kasa_hareketi(int(hid))
            self.refresh_all()
            self.veri_degisti.emit()

    def _on_kasa_card_selected(self) -> None:
        r = self.tbl_kasalar.currentRow()
        if r < 0:
            return
        kid = self.tbl_kasalar.item(r, 0).data(QtCore.Qt.UserRole)
        self.secili_kasa_id = int(kid)
        kod = self.tbl_kasalar.item(r, 0).text()
        self.txt_kasa_kod.setText(kod)
        self.txt_kasa_ad.setText(self.tbl_kasalar.item(r, 1).text())
        pb = self.tbl_kasalar.item(r, 2).text()
        idx = self.cmb_kasa_pb.findText(pb)
        if idx >= 0:
            self.cmb_kasa_pb.setCurrentIndex(idx)
        self.txt_kasa_muh.setText(self.tbl_kasalar.item(r, 3).text())

        from zirvepardus.ui.zirve_finansman_dialogs import _load_kv_json

        ek_map = _load_kv_json(self.repo, f"zirve_kasa_ek_{self.firma_id}", {})
        ek = ek_map.get(kod.upper(), {}) if isinstance(ek_map, dict) else {}
        self.txt_kasa_aciklama.setText(str(ek.get("aciklama") or ""))
        self.txt_kasa_ent_kodu.setText(str(ek.get("ent_kodu") or "1"))
        self.txt_kasa_ozel_kod.setText(str(ek.get("ozel_kod") or ""))

    def _clear_kasa_form(self) -> None:
        self.secili_kasa_id = None
        sayi = len(self.repo.list_kasalar(self.firma_id)) + 1
        self.txt_kasa_kod.setText(f"{sayi:02d}")
        self.txt_kasa_ad.clear()
        self.txt_kasa_aciklama.clear()
        self.txt_kasa_muh.setText(f"100.{sayi:02d}")
        self.txt_kasa_ent_kodu.setText("1")
        self.txt_kasa_ozel_kod.clear()
        self.txt_kasa_ad.setFocus()

    def open_new_kasa_dialog(self) -> None:
        self._clear_kasa_form()
        self._kasa_dlg.set_mode("NEW")
        self._kasa_dlg.exec_()

    def open_inspect_kasa_dialog(self) -> None:
        if not self.secili_kasa_id:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.information(self, "Bilgi", "Lütfen incelemek istediğiniz kasa kartını seçiniz.")
            return
        self._on_kasa_card_selected()
        self._kasa_dlg.set_mode("INSPECT")
        self._kasa_dlg.exec_()

    def open_edit_kasa_dialog(self) -> None:
        if not self.secili_kasa_id:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.information(self, "Bilgi", "Lütfen değiştirmek istediğiniz kasa kartını seçiniz.")
            return
        self._on_kasa_card_selected()
        self._kasa_dlg.set_mode("EDIT")
        self._kasa_dlg.exec_()

    def save_kasa_karti(self) -> bool:
        kod = self.txt_kasa_kod.text().strip().upper()
        ad = self.txt_kasa_ad.text().strip()
        pb = self.cmb_kasa_pb.currentText()
        muh = self.txt_kasa_muh.text().strip() or "100.01"

        if not kod or not ad:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Eksik Bilgi", "Lütfen Kasa Kodu ve Kasa Adı alanlarını doldurunuz.")
            return False

        try:
            self.repo.upsert_kasa(self.firma_id, kod, ad, pb, muh)
            from zirvepardus.ui.zirve_finansman_dialogs import _load_kv_json, _save_kv_json

            ek_map = _load_kv_json(self.repo, f"zirve_kasa_ek_{self.firma_id}", {})
            if not isinstance(ek_map, dict):
                ek_map = {}
            ek_map[kod] = {
                "aciklama": self.txt_kasa_aciklama.text().strip(),
                "ent_kodu": self.txt_kasa_ent_kodu.text().strip() or "1",
                "ozel_kod": self.txt_kasa_ozel_kod.text().strip(),
            }
            _save_kv_json(self.repo, f"zirve_kasa_ek_{self.firma_id}", ek_map)
            self.refresh_all()
            self.veri_degisti.emit()
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.information(self, "Kasa Kartı", "Kasa kartı başarıyla kaydedildi.")
            return True
        except Exception as exc:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Kasa Kartı Hatası", str(exc))
            return False

    def delete_kasa_karti(self) -> None:
        if not self.secili_kasa_id:
            return
        if QtWidgets.QApplication.platformName() == "offscreen":
            onay = True
        else:
            onay = (
                QtWidgets.QMessageBox.question(
                    self,
                    "Kasayı Sil",
                    "Seçili kasa kartı silinecektir. Onaylıyor musunuz?",
                    QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No,
                )
                == QtWidgets.QMessageBox.Yes
            )
        if onay:
            try:
                self.repo.delete_kasa(self.secili_kasa_id)
                self._clear_kasa_form()
                self.refresh_all()
                self.veri_degisti.emit()
            except Exception as exc:
                if QtWidgets.QApplication.platformName() != "offscreen":
                    QtWidgets.QMessageBox.warning(self, "Kasa Silinemez", str(exc))

    def print_kasa_defteri(self) -> None:
        firma = self.repo.get_firma(self.firma_id) or {}
        kasa_id = self.cmb_filtre_kasa.currentData()
        d_bas = self.dt_baslangic.date().toString("yyyy-MM-dd")
        d_bit = self.dt_bitis.date().toString("yyyy-MM-dd")

        res = self.repo.get_gunluk_kasa_defteri(self.firma_id, kasa_id, d_bas, d_bit)
        kasa_adi = self.cmb_filtre_kasa.currentText()

        trs = [
            f"<tr><td>{r['tarih']}</td><td>{r['makbuz_no']}</td><td>{r.get('kasa_adi', '')}</td>"
            f"<td>{r.get('cari_unvan') or '-'}</td><td>{r['aciklama']}</td>"
            f"<td class='num'>{fmt_money(r['giris']) if r['giris'] > 0 else '-'}</td>"
            f"<td class='num'>{fmt_money(r['cikis']) if r['cikis'] > 0 else '-'}</td>"
            f"<td class='num'><b>{fmt_money(r['bakiye'])}</b></td></tr>"
            for r in res["hareketler"]
        ]

        govde = f"""
        <div style="background:#F1F5F9; border:1px solid #CBD5E1; border-radius:6px; padding:10px 14px; margin-bottom:14px;">
            <table style="width:100%; border:none; margin:0;">
                <tr>
                    <td style="border:none;"><b>Kasa Kartı:</b> {kasa_adi}</td>
                    <td style="border:none;"><b>Dönem:</b> {d_bas} — {d_bit}</td>
                    <td style="border:none; text-align:right;"><b>Rapor Tarihi:</b> {date.today()}</td>
                </tr>
            </table>
        </div>

        <table style="margin-bottom: 16px;">
            <thead>
                <tr style="background:#E2E8F0;">
                    <th>Önceki Dönem Devir Bakiyesi</th>
                    <th>Dönem Tahsilatları Toplamı (+)</th>
                    <th>Dönem Tediyeleri Toplamı (-)</th>
                    <th>Kapanış / Güncel Kasa Mevcudu</th>
                </tr>
            </thead>
            <tbody>
                <tr>
                    <td class="num">₺ {fmt_money(res['devir_bakiye'])}</td>
                    <td class="num" style="color:#15803D;"><b>₺ {fmt_money(res['toplam_giris'])}</b></td>
                    <td class="num" style="color:#B91C1C;"><b>₺ {fmt_money(res['toplam_cikis'])}</b></td>
                    <td class="num" style="font-size:13px; color:#1E40AF;"><b>₺ {fmt_money(res['kapanis_bakiye'])}</b></td>
                </tr>
            </tbody>
        </table>

        <table>
            <thead>
                <tr>
                    <th>Tarih</th><th>Makbuz No</th><th>Kasa</th><th>Cari / Muhatap</th><th>Açıklama</th>
                    <th>Tahsilat (Giriş)</th><th>Tediye (Çıkış)</th><th>Kasa Bakiyesi</th>
                </tr>
            </thead>
            <tbody>{''.join(trs) if trs else '<tr><td colspan=\"8\" style=\"text-align:center; padding:16px;\">Seçili dönemde kasa hareketi bulunamadı.</td></tr>'}</tbody>
        </table>

        <table style="width:100%; margin-top:40px; border:none;">
            <tr>
                <td style="width:50%; text-align:center; border:none;">
                    <b>Kasa Yetkilisi / Veznedar</b><br><br><br>
                    ............................................................<br>
                    Kaşe / İmza
                </td>
                <td style="width:50%; text-align:center; border:none;">
                    <b>Mali İşler / Şirket Müdürü</b><br><br><br>
                    ............................................................<br>
                    İmza
                </td>
            </tr>
        </table>
        """

        html = build_report_html(firma, "RESMİ GÜNLÜK KASA DEFTERİ DÖKÜMÜ", f"Kasa: {kasa_adi} | Dönem: {d_bas} - {d_bit}", govde)
        HtmlReportDialog("Resmi Günlük Kasa Defteri", html, f"kasa_defteri_{date.today()}.pdf", parent=self).exec_()

    def _on_hareket_context_menu(self, pos: QtCore.QPoint) -> QtWidgets.QMenu:
        row = self.table.rowAt(pos.y())
        if row >= 0:
            self.table.selectRow(row)
        menu = QtWidgets.QMenu(self)

        act_print = menu.addAction("🖨️ Resmi Kasa Defteri Yazdır / PDF [F8]")
        act_print.triggered.connect(self.print_kasa_defteri)

        menu.addSeparator()
        act_tahsilat = menu.addAction("➕ Nakit Tahsilat Fişi Girişi (Kasaya Giriş)")
        act_tahsilat.triggered.connect(lambda: (self.cmb_yon.setCurrentIndex(0), self.spn_tutar.setFocus()))

        act_tediye = menu.addAction("➖ Nakit Tediye Fişi Girişi (Kasadan Çıkış)")
        act_tediye.triggered.connect(lambda: (self.cmb_yon.setCurrentIndex(1), self.spn_tutar.setFocus()))

        menu.addSeparator()
        act_csv = menu.addAction("📊 Kasa Defterini CSV / Excel'e Aktar")
        act_csv.triggered.connect(lambda: export_table_to_csv(self, self.table, "kasa_defteri.csv"))

        menu.addSeparator()
        act_sil = menu.addAction("🗑️ Seçili Kasa Hareketi Sil [Del]")
        act_sil.triggered.connect(self.delete_secili_hareket)

        if QtWidgets.QApplication.platformName() != "offscreen":
            menu.exec_(self.table.viewport().mapToGlobal(pos))
        return menu

    def _on_kasa_card_context_menu(self, pos: QtCore.QPoint) -> QtWidgets.QMenu:
        row = self.tbl_kasalar.rowAt(pos.y())
        if row >= 0:
            self.tbl_kasalar.selectRow(row)
        menu = QtWidgets.QMenu(self)

        act_inspect = menu.addAction("👁 Kasa Kartını İncele (Çift Tık)")
        act_inspect.triggered.connect(self.open_inspect_kasa_dialog)

        act_edit = menu.addAction("✏️ Kasa Kartını Değiştir")
        act_edit.triggered.connect(self.open_edit_kasa_dialog)

        act_hareket = menu.addAction("🔍 Kasa Hareketlerine Git")
        act_hareket.triggered.connect(lambda: self.tabs.setCurrentIndex(0))

        menu.addSeparator()
        act_yeni = menu.addAction("➕ Yeni Kasa Kartı Tanımla")
        act_yeni.triggered.connect(self.open_new_kasa_dialog)

        menu.addSeparator()
        act_csv = menu.addAction("📊 Kasa Listesini CSV / Excel'e Aktar")
        act_csv.triggered.connect(lambda: export_table_to_csv(self, self.tbl_kasalar, "kasa_kartlari_listesi.csv"))

        if QtWidgets.QApplication.platformName() != "offscreen":
            menu.exec_(self.tbl_kasalar.viewport().mapToGlobal(pos))
        return menu


class BankaModuleWidget(QtWidgets.QWidget):
    """Zirve Finansman Profesyonel Banka Hesapları, Ekstre, Havale/EFT ve POS Yönetim Modülü."""

    veri_degisti = QtCore.pyqtSignal()

    def __init__(
        self, repo: Repository, firma_id: int, close_cb: Callable[[], None], parent: QtWidgets.QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.close_cb = close_cb

        from zirvepardus.ui.zirve_classic_theme import (
            ZIRVE_CLASSIC_PAGE_CSS,
            ZIRVE_SILVER_GRID_CSS,
            zirve_metal_btn,
        )

        self.setStyleSheet(ZIRVE_CLASSIC_PAGE_CSS)

        vbox = QtWidgets.QVBoxLayout(self)
        vbox.setContentsMargins(6, 5, 6, 4)
        vbox.setSpacing(4)

        # 1. Uyumluluk için KPI kartları (gizli; testler tarafından okunur)
        kpi_host = QtWidgets.QWidget()
        kpi_host.setVisible(False)
        kpi_row = QtWidgets.QHBoxLayout(kpi_host)
        self.kpi_mevcut = ZirveFinansMiniKpi("TOPLAM BANKA MEVCUDU", "🏦", "#EFF6FF", "#BFDBFE", "#1E40AF")
        self.kpi_gelen = ZirveFinansMiniKpi("DÖNEM GELEN HAVALE / POS (+)", "🟢", "#ECFDF5", "#A7F3D0", "#065F46")
        self.kpi_giden = ZirveFinansMiniKpi("DÖNEM GİDEN HAVALE / MASRAF (-)", "🔴", "#FEF2F2", "#FECACA", "#991B1B")
        self.kpi_hesap_sayisi = ZirveFinansMiniKpi("TANIMLI BANKA HESABI", "💳", "#F8FAFC", "#E2E8F0", "#334155")
        self.lbl_kpi_banka_mevcut = self.kpi_mevcut.lbl_val
        self.lbl_kpi_gelen = self.kpi_gelen.lbl_val
        self.lbl_kpi_giden = self.kpi_giden.lbl_val
        self.lbl_kpi_hesap_sayisi = self.kpi_hesap_sayisi.lbl_val
        for kw in (self.kpi_mevcut, self.kpi_gelen, self.kpi_giden, self.kpi_hesap_sayisi):
            kpi_row.addWidget(kw)
        vbox.addWidget(kpi_host)

        # 2. Klasik Zirve Banka Tek Ekran Master-Detail (114413.png ile birebir)
        self.tabs = QtWidgets.QTabWidget()
        self.tabs.setObjectName("BankaTabs")
        self.tabs.tabBar().setVisible(False)

        tab_ekstre = QtWidgets.QWidget()
        t1_layout = QtWidgets.QVBoxLayout(tab_ekstre)
        t1_layout.setContentsMargins(2, 2, 2, 2)
        t1_layout.setSpacing(4)

        # Üst 5'li Metalik Buton Barı
        top_bar = QtWidgets.QHBoxLayout()
        top_bar.setSpacing(6)
        btn_yeni_b = zirve_metal_btn("Yeni Banka Kartı (F3)")
        btn_yeni_b.clicked.connect(self.open_new_banka_dialog)
        btn_duz_b = zirve_metal_btn("Kart İncele - Düzelt (F4)")
        btn_duz_b.clicked.connect(self.open_edit_banka_dialog)
        btn_sil_b = zirve_metal_btn("Kart Sil (Ctrl+Del)")
        btn_sil_b.clicked.connect(self.delete_banka_karti)
        btn_online = zirve_metal_btn("Online Hesabım", text_color="#6A1B9A")
        btn_online.clicked.connect(
            lambda: QtWidgets.QMessageBox.information(
                self, "Online Hesabım", "Açık bankacılık / hesap hareketi senkronizasyonu çevrimdışı modda hazır."
            )
        )
        self.btn_online = btn_online
        btn_kpt = zirve_metal_btn("Kapat (Esc)", text_color="#8B0000")
        btn_kpt.clicked.connect(self.close_cb)
        for b in (btn_yeni_b, btn_duz_b, btn_sil_b, btn_online, btn_kpt):
            top_bar.addWidget(b, 1)
        t1_layout.addLayout(top_bar)

        splitter = QtWidgets.QSplitter(QtCore.Qt.Vertical)

        # Üst Master Tablo: Banka Kartları
        self.tbl_bankalar = QtWidgets.QTableWidget(0, 7)
        self.tbl_bankalar.setHorizontalHeaderLabels(
            ["Banka Kodu", "Banka Adı", "Şubesi", "Hesap No", "IBAN", "Muh. Kodu", "Bakiye"]
        )
        self.tbl_bankalar.setStyleSheet(ZIRVE_SILVER_GRID_CSS)
        self.tbl_bankalar.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_bankalar.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_bankalar.setAlternatingRowColors(True)
        self.tbl_bankalar.verticalHeader().setVisible(False)
        self.tbl_bankalar.horizontalHeader().setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
        self.tbl_bankalar.itemSelectionChanged.connect(self._on_banka_card_selected)
        self.tbl_bankalar.doubleClicked.connect(self.open_inspect_banka_dialog)
        self.tbl_bankalar.setContextMenuPolicy(QtCore.Qt.ContextMenuPolicy.CustomContextMenu)
        self.tbl_bankalar.customContextMenuRequested.connect(self._on_banka_card_context_menu)
        splitter.addWidget(self.tbl_bankalar)

        # Alt Alan: Orta İşlem Şeridi + 3 Sekmeli Hareket Alanı + Alt Rapor Barı
        bottom_w = QtWidgets.QWidget()
        bv = QtWidgets.QVBoxLayout(bottom_w)
        bv.setContentsMargins(0, 2, 0, 0)
        bv.setSpacing(4)

        mid_grid = QtWidgets.QGridLayout()
        mid_grid.setSpacing(4)
        b_bdek = zirve_metal_btn("Banka Dekontları (F9)", min_h=23)
        bdek_menu = QtWidgets.QMenu(b_bdek)
        bdek_menu.addAction("Bankaya Yatırılan\tCtrl+Y", lambda: self.open_yeni_fis_dialog("GIRIS"))
        bdek_menu.addAction("Bankadan Çekilen\tCtrl+C", lambda: self.open_yeni_fis_dialog("CIKIS"))
        bdek_menu.addSeparator()
        bdek_menu.addAction("Açılış Fişi\tCtrl+A", self.open_banka_acilis_dialog)
        bdek_menu.addAction("Virman Fişi\tCtrl+V", self.open_banka_virman_dialog)
        bdek_menu.addSeparator()
        bdek_menu.addAction("Gelir Fişi\tCtrl+E", lambda: self.open_yeni_fis_dialog("FAIZ_GELIRI"))
        bdek_menu.addAction("Gider Fişi\tCtrl+R", lambda: self.open_yeni_fis_dialog("CIKIS"))
        b_bdek.setMenu(bdek_menu)

        b_cfis = zirve_metal_btn("Cari İşlemleri (F8)", min_h=23)
        cfis_menu = QtWidgets.QMenu(b_cfis)
        cfis_menu.addAction("Gelen Havale / EFT", lambda: self.open_yeni_fis_dialog("HAVALE_GELEN"))
        cfis_menu.addAction("Gönderilen Havale / EFT", lambda: self.open_yeni_fis_dialog("HAVALE_GIDEN"))
        b_cfis.setMenu(cfis_menu)

        b_csen = zirve_metal_btn("Çek / Senet İşlemleri (F6)", min_h=23)
        csen_menu = QtWidgets.QMenu(b_csen)
        csen_menu.addAction("Çek / Senet Tahsili\tCtrl+S", lambda: self.open_yeni_fis_dialog("GIRIS"))
        csen_menu.addAction("Çek Ödemesi\tCtrl+I", lambda: self.open_yeni_fis_dialog("CIKIS"))
        b_csen.setMenu(csen_menu)

        b_evr = zirve_metal_btn("Evrak Bul (Alt + B)", min_h=23)
        b_evr.clicked.connect(self.find_banka_evrak_dialog)
        self.b_evr = b_evr
        b_inc = zirve_metal_btn("Fiş İncele (Alt + N)", min_h=23)
        b_inc.clicked.connect(lambda: self.open_yeni_fis_dialog("GIRIS"))
        b_fdz = zirve_metal_btn("Fiş Düzelt (F7)", min_h=23)
        b_fdz.clicked.connect(lambda: self.open_yeni_fis_dialog("CIKIS"))
        b_fsil = zirve_metal_btn("Fiş Sil (Ctrl + Del)", min_h=23)
        b_fsil.clicked.connect(self.delete_secili_hareket)

        b_har = zirve_metal_btn("Hareketler", text_color="#8B0000", min_h=23)
        b_har.clicked.connect(self.refresh_ekstre)
        self.dt_banka_baslangic = QtWidgets.QDateEdit(QtCore.QDate(2026, 1, 1))
        self.dt_banka_baslangic.setCalendarPopup(True)
        self.dt_banka_baslangic.setDisplayFormat("dd.MM.yyyy")
        self.dt_banka_bitis = QtWidgets.QDateEdit(QtCore.QDate(2026, 12, 31))
        self.dt_banka_bitis.setCalendarPopup(True)
        self.dt_banka_bitis.setDisplayFormat("dd.MM.yyyy")
        self.dt_banka_baslangic.dateChanged.connect(self.refresh_ekstre)
        self.dt_banka_bitis.dateChanged.connect(self.refresh_ekstre)

        mid_grid.addWidget(b_bdek, 0, 0)
        mid_grid.addWidget(b_cfis, 0, 1)
        mid_grid.addWidget(b_csen, 0, 2)
        mid_grid.addWidget(QtWidgets.QWidget(), 0, 3)

        mid_grid.addWidget(b_evr, 1, 0)
        mid_grid.addWidget(b_inc, 1, 1)
        mid_grid.addWidget(b_fdz, 1, 2)
        mid_grid.addWidget(b_fsil, 1, 3)

        w_btar = QtWidgets.QWidget()
        hbt = QtWidgets.QHBoxLayout(w_btar)
        hbt.setContentsMargins(0, 0, 0, 0)
        hbt.setSpacing(6)
        hbt.addWidget(QtWidgets.QLabel("Başlangıç Tarihi"))
        hbt.addWidget(self.dt_banka_baslangic)
        hbt.addWidget(QtWidgets.QLabel("Bitiş Tarihi"))
        hbt.addWidget(self.dt_banka_bitis)
        hbt.addStretch(1)
        mid_grid.addWidget(b_har, 2, 0)
        mid_grid.addWidget(w_btar, 2, 1, 1, 3)
        bv.addLayout(mid_grid)

        # Alt 3 Sekmeli Alan: Banka Hareketleri | Pos Hareketleri | Banka Kredileri
        self.bottom_tabs = QtWidgets.QTabWidget()
        self.bottom_tabs.setStyleSheet("QTabBar::tab { min-width: 120px; padding: 5px 14px; }")
        self.table = QtWidgets.QTableWidget(0, 8)
        self.table.setHorizontalHeaderLabels(
            ["Tarih", "Dekont No", "Banka Adı", "İşlem Türü", "Cari / Açıklama", "Yatan", "Çekilen", "Bakiye"]
        )
        self.table.setStyleSheet(ZIRVE_SILVER_GRID_CSS)
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(4, QtWidgets.QHeaderView.Stretch)
        self.table.setContextMenuPolicy(QtCore.Qt.ContextMenuPolicy.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self._on_hareket_context_menu)
        self.bottom_tabs.addTab(self.table, "Banka Hareketleri")
        self.bottom_tabs.addTab(self._build_pos_tab(), "Pos Hareketleri")
        self.bottom_tabs.addTab(self._build_kredi_tab(), "Banka Kredileri")
        self.bottom_tabs.addTab(self._build_sirket_kk_tab(), "Şirket Kredi Kartları")
        bv.addWidget(self.bottom_tabs, 1)

        self.lbl_bakiye = QtWidgets.QLabel("Genel Toplam")
        self.lbl_bakiye.setAlignment(QtCore.Qt.AlignCenter)
        self.lbl_bakiye.setStyleSheet(
            "background: #EAEAEA; border: 1px solid #C0C0C0; color: #8B0000; padding: 3px 10px; "
            "font-weight: bold; font-size: 11px;"
        )
        bv.addWidget(self.lbl_bakiye)

        bot_bar = QtWidgets.QHBoxLayout()
        bot_bar.setSpacing(6)
        b_ek_yaz = zirve_metal_btn("Ekstre Yazdır (Alt+Y)", text_color="#8B0000", min_h=24)
        b_ek_yaz.clicked.connect(self.print_banka_ekstresi)
        b_fis_yaz = zirve_metal_btn("Fiş Yazdır (Alt+F)", text_color="#8B0000", min_h=24)
        b_fis_yaz.clicked.connect(self.print_banka_ekstresi)
        self.b_fis_yaz = b_fis_yaz
        b_rapor = zirve_metal_btn("Raporlar (F5)", text_color="#8B0000", min_h=24)
        b_rapor.clicked.connect(lambda: self.tabs.setCurrentIndex(2 if self.tabs.currentIndex() == 0 else 0))
        chk_flt = QtWidgets.QCheckBox("Filtre Seçenekleri Görünsün")
        bot_bar.addWidget(b_ek_yaz, 1)
        bot_bar.addWidget(b_fis_yaz, 1)
        bot_bar.addWidget(b_rapor, 1)
        bot_bar.addWidget(chk_flt)
        bv.addLayout(bot_bar)

        splitter.addWidget(bottom_w)
        splitter.setSizes([180, 380])
        t1_layout.addWidget(splitter, 1)
        self.tabs.addTab(tab_ekstre, "🏦 Banka Ekstresi ve Hareketler")

        # Gizli Uyumluluk Konteyneri (mevcut testler & hızlı dekont alanları)
        compat_host = QtWidgets.QWidget()
        compat_host.setVisible(False)
        cl = QtWidgets.QVBoxLayout(compat_host)
        self.cmb_filtre_banka = QtWidgets.QComboBox()
        self.cmb_filtre_banka.currentIndexChanged.connect(self.refresh_ekstre)
        self.txt_ara_banka = QtWidgets.QLineEdit()
        self.txt_ara_banka.textChanged.connect(self._apply_banka_search)
        self.cmb_banka = QtWidgets.QComboBox()
        self.cmb_tur = QtWidgets.QComboBox()
        self.cmb_tur.addItem("Gelen Havale / EFT (+)", "GELEN_HAVALE")
        self.cmb_tur.addItem("Gönderilen Havale / EFT (-)", "GIDEN_HAVALE")
        self.cmb_tur.addItem("Kasadan Bankaya Yatırılan (+)", "YATIRILAN")
        self.cmb_tur.addItem("Bankadan Kasaya Çekilen (-)", "CEKILEN")
        self.cmb_tur.addItem("POS / Kredi Kartı Tahsilatı (+)", "POS_TAHSILAT")
        self.cmb_tur.addItem("Banka Komisyon / Masraf Kesintisi (-)", "MASRAF")
        self.dt_tarih = QtWidgets.QDateEdit(QtCore.QDate.currentDate())
        self.dt_tarih.setDisplayFormat("yyyy-MM-dd")
        self.txt_dekont = QtWidgets.QLineEdit("DK-001")
        self.cmb_cari = QtWidgets.QComboBox()
        self.cmb_banka_satici = QtWidgets.QComboBox()
        self._refresh_satici_combo()
        self.spn_tutar = QtWidgets.QDoubleSpinBox()
        self.spn_tutar.setRange(0.0, 999_999_999.0)
        self.txt_ack = QtWidgets.QLineEdit()
        self.chk_entegre = QtWidgets.QCheckBox()
        self.chk_entegre.setChecked(True)
        for cw in (
            self.cmb_filtre_banka, self.txt_ara_banka, self.cmb_banka, self.cmb_tur,
            self.dt_tarih, self.txt_dekont, self.cmb_cari, self.cmb_banka_satici,
            self.spn_tutar, self.txt_ack, self.chk_entegre,
        ):
            cl.addWidget(cw)
        vbox.addWidget(compat_host)

        # SEKME 2: BANKA KARTLARI (Gerçek Zirve 4 Sekmeli Banka Kartı Düzeni)
        from zirvepardus.ui.zirve_classic_theme import zirve_field_label, zirve_metal_btn

        tab_bankalar = QtWidgets.QWidget()
        b_tabs = QtWidgets.QTabWidget()
        b_tabs.setUsesScrollButtons(False)
        b_tabs.tabBar().setExpanding(False)

        tab_bkart = QtWidgets.QWidget()
        bk_main = QtWidgets.QHBoxLayout(tab_bkart)
        bk_main.setContentsMargins(10, 10, 10, 10)
        bk_main.setSpacing(12)

        # Sol Blok: Banka Kimlik ve Hesap Bilgileri
        left_box = QtWidgets.QGroupBox("")
        left_box.setStyleSheet("QGroupBox { border: 1px solid #BDBDBD; margin-top: 2px; padding-top: 6px; }")
        lg = QtWidgets.QGridLayout(left_box)
        lg.setContentsMargins(10, 10, 10, 10)
        lg.setHorizontalSpacing(8)
        lg.setVerticalSpacing(6)

        self.txt_b_kod = QtWidgets.QLineEdit()
        self.cmb_b_ent = QtWidgets.QComboBox()
        self.cmb_b_ent.addItems(["1", "2"])
        self.cmb_b_ent.setFixedWidth(54)
        self.txt_b_ad = QtWidgets.QLineEdit()
        self.txt_b_sube = QtWidgets.QLineEdit()
        self.txt_b_sube_kod = QtWidgets.QLineEdit()
        self.txt_b_sube_kod.setFixedWidth(72)
        self.cmb_b_hesap_tur = QtWidgets.QComboBox()
        self.cmb_b_hesap_tur.addItems(["TİCARİ", "MEVDUAT", "POS", "KREDİ"])
        self.cmb_b_doviz = QtWidgets.QComboBox()
        self.cmb_b_doviz.addItems(["TL", "USD", "EUR"])
        self.txt_b_hesap_ad = QtWidgets.QLineEdit()
        self.txt_b_hesap = QtWidgets.QLineEdit()
        self.txt_b_iban = QtWidgets.QLineEdit()
        self.spn_b_kredi_limit = QtWidgets.QDoubleSpinBox()
        self.spn_b_kredi_limit.setRange(0.0, 999_999_999.0)
        self.spn_b_kredi_limit.setDecimals(2)
        self.spn_b_kredi_limit.setGroupSeparatorShown(True)
        self.txt_b_ozel_kod = QtWidgets.QLineEdit()

        lg.addWidget(zirve_field_label("Banka Kodu :"), 0, 0)
        lg.addWidget(self.txt_b_kod, 0, 1)
        lg.addWidget(zirve_field_label("Ent. Kodu :"), 0, 2)
        lg.addWidget(self.cmb_b_ent, 0, 3)

        lg.addWidget(zirve_field_label("Banka Adı :"), 1, 0)
        lg.addWidget(self.txt_b_ad, 1, 1, 1, 3)

        lg.addWidget(zirve_field_label("Şube Adı / Kodu :"), 2, 0)
        w_sube = QtWidgets.QWidget()
        h_sube = QtWidgets.QHBoxLayout(w_sube)
        h_sube.setContentsMargins(0, 0, 0, 0)
        h_sube.setSpacing(6)
        h_sube.addWidget(self.txt_b_sube, 1)
        h_sube.addWidget(self.txt_b_sube_kod)
        lg.addWidget(w_sube, 2, 1, 1, 3)

        lg.addWidget(zirve_field_label("Hesap Türü :"), 3, 0)
        lg.addWidget(self.cmb_b_hesap_tur, 3, 1)
        lg.addWidget(zirve_field_label("Döviz Cinsi :"), 3, 2)
        lg.addWidget(self.cmb_b_doviz, 3, 3)

        lg.addWidget(zirve_field_label("Hesap Adı :"), 4, 0)
        lg.addWidget(self.txt_b_hesap_ad, 4, 1, 1, 3)

        lg.addWidget(zirve_field_label("Hesap No :"), 5, 0)
        lg.addWidget(self.txt_b_hesap, 5, 1, 1, 3)

        lg.addWidget(zirve_field_label("IBAN Numarası :"), 6, 0)
        lg.addWidget(self.txt_b_iban, 6, 1, 1, 3)

        lg.addWidget(zirve_field_label("Kullanılabilir Kredi Tutarı :"), 7, 0)
        lg.addWidget(self.spn_b_kredi_limit, 7, 1, 1, 2)

        lg.addWidget(zirve_metal_btn("Özel Kod", min_h=22), 8, 0)
        lg.addWidget(self.txt_b_ozel_kod, 8, 1, 1, 2)
        lg.setColumnStretch(1, 1)
        lg.setRowStretch(9, 1)
        bk_main.addWidget(left_box, 1)

        # Sağ Blok: Banka Muhasebe Hesap Kodları (7 adet F1) + Banka İletişim Bilgileri
        right_col = QtWidgets.QVBoxLayout()
        right_col.setSpacing(8)

        grp_muh = QtWidgets.QGroupBox("Banka Muhasebe Hesap Kodları")
        mg = QtWidgets.QGridLayout(grp_muh)
        mg.setContentsMargins(10, 12, 10, 10)
        mg.setHorizontalSpacing(8)
        mg.setVerticalSpacing(5)

        self.txt_b_muh = QtWidgets.QLineEdit("102.01")
        self.txt_b_kk_muh = QtWidgets.QLineEdit("108.01")
        self.txt_b_vcek_muh = QtWidgets.QLineEdit("103.01")
        self.txt_b_tcek_muh = QtWidgets.QLineEdit("101.02")
        self.txt_b_tsenet_muh = QtWidgets.QLineEdit("121.02")
        self.txt_b_temcek_muh = QtWidgets.QLineEdit("101.03")
        self.txt_b_temsenet_muh = QtWidgets.QLineEdit("121.03")

        muh_fields = [
            ("Banka Muhasebe Hesap Kodu (F1) :", self.txt_b_muh),
            ("Kredi Kartı Hesap Kodu (F1) :", self.txt_b_kk_muh),
            ("Verilen Çekler Hesap Kodu (F1) :", self.txt_b_vcek_muh),
            ("Tahsil Çekleri Hesap Kodu (F1) :", self.txt_b_tcek_muh),
            ("Tahsil Senetleri Hesap Kodu (F1) :", self.txt_b_tsenet_muh),
            ("Teminat Çekleri Hesap Kodu (F1) :", self.txt_b_temcek_muh),
            ("Teminat Senetleri Hesap Kodu (F1) :", self.txt_b_temsenet_muh),
        ]
        for row_i, (lbl_txt, edit_w) in enumerate(muh_fields):
            edit_w.setMinimumWidth(78)
            mg.addWidget(zirve_field_label(lbl_txt, "blue"), row_i, 0)
            mg.addWidget(attach_hesap_picker(edit_w, self.repo, self.firma_id, self), row_i, 1)
        mg.setColumnStretch(1, 1)
        right_col.addWidget(grp_muh)

        grp_ilet = QtWidgets.QGroupBox("Banka İletişim Bilgileri")
        ig = QtWidgets.QGridLayout(grp_ilet)
        ig.setContentsMargins(10, 12, 10, 10)
        ig.setHorizontalSpacing(8)
        ig.setVerticalSpacing(5)
        self.txt_b_ilgili = QtWidgets.QLineEdit()
        self.txt_b_tel = QtWidgets.QLineEdit()
        self.txt_b_adres = QtWidgets.QLineEdit()
        ig.addWidget(zirve_field_label("İlgili Kişi :"), 0, 0)
        ig.addWidget(self.txt_b_ilgili, 0, 1)
        ig.addWidget(zirve_field_label("Telefon :"), 1, 0)
        ig.addWidget(self.txt_b_tel, 1, 1)
        ig.addWidget(zirve_field_label("Adres :"), 2, 0)
        ig.addWidget(self.txt_b_adres, 2, 1)
        ig.setColumnStretch(1, 1)
        right_col.addWidget(grp_ilet)

        bk_main.addLayout(right_col, 1)
        b_tabs.addTab(tab_bkart, "Kart Bilgileri")

        tab_notlar = QtWidgets.QWidget()
        nl = QtWidgets.QVBoxLayout(tab_notlar)
        self.txt_b_notlar = QtWidgets.QTextEdit()
        self.txt_b_notlar.setPlaceholderText("Banka hesabı ile ilgili özel notlar...")
        nl.addWidget(self.txt_b_notlar)
        b_tabs.addTab(tab_notlar, "Notlar")

        tab_yetkili = QtWidgets.QWidget()
        yl = QtWidgets.QFormLayout(tab_yetkili)
        self.txt_b_yetkili2 = QtWidgets.QLineEdit()
        self.txt_b_eposta = QtWidgets.QLineEdit()
        yl.addRow("Şube Müdürü / Müşteri Temsilcisi:", self.txt_b_yetkili2)
        yl.addRow("E-Posta:", self.txt_b_eposta)
        b_tabs.addTab(tab_yetkili, "Banka Yetkilileri")

        tab_kk = QtWidgets.QWidget()
        from zirvepardus.ui.zirve_classic_theme import ZIRVE_BLUE_GRID_CSS, zirve_metal_btn

        kkl = QtWidgets.QVBoxLayout(tab_kk)
        kkl.setContentsMargins(10, 10, 10, 10)
        kkl.setSpacing(8)

        grp_kk_ust = QtWidgets.QGroupBox("POS / Kredi Kartı Muhasebe ve Gider Kodları")
        kkg = QtWidgets.QGridLayout(grp_kk_ust)
        kkg.setContentsMargins(10, 12, 10, 10)
        kkg.setHorizontalSpacing(10)
        kkg.setVerticalSpacing(6)

        self.txt_b_pos_terminal = QtWidgets.QLineEdit()
        self.spn_b_pos_komisyon = QtWidgets.QDoubleSpinBox()
        self.spn_b_pos_komisyon.setRange(0.0, 25.0)
        self.spn_b_pos_komisyon.setSuffix(" %")
        self.txt_b_komisyon_muh = QtWidgets.QLineEdit("780.01")
        self.txt_b_promosyon_muh = QtWidgets.QLineEdit("760.01")
        self.txt_b_hizmet_muh = QtWidgets.QLineEdit("770.01")

        kkg.addWidget(zirve_field_label("POS / Üye İşyeri No :", "blue"), 0, 0)
        kkg.addWidget(self.txt_b_pos_terminal, 0, 1)
        kkg.addWidget(zirve_field_label("Varsayılan POS Komisyonu :", "blue"), 0, 2)
        kkg.addWidget(self.spn_b_pos_komisyon, 0, 3)

        kkg.addWidget(zirve_field_label("Komisyon Gider Kodu (F1) :", "blue"), 1, 0)
        kkg.addWidget(attach_hesap_picker(self.txt_b_komisyon_muh, self.repo, self.firma_id, self), 1, 1)
        kkg.addWidget(zirve_field_label("Promosyon Gider Kodu (F1) :", "blue"), 1, 2)
        kkg.addWidget(attach_hesap_picker(self.txt_b_promosyon_muh, self.repo, self.firma_id, self), 1, 3)

        kkg.addWidget(zirve_field_label("Hizmet Gider Kodu (F1) :", "blue"), 2, 0)
        kkg.addWidget(attach_hesap_picker(self.txt_b_hizmet_muh, self.repo, self.firma_id, self), 2, 1)
        kkg.setColumnStretch(1, 1)
        kkg.setColumnStretch(3, 1)
        kkl.addWidget(grp_kk_ust)

        pos_bar = QtWidgets.QHBoxLayout()
        pos_bar.setSpacing(6)
        self.btn_pos_satir_ekle = zirve_metal_btn("+ Taksit Satırı Ekle", text_color="#0F5132", min_h=24)
        self.btn_pos_satir_ekle.clicked.connect(self._add_pos_row)
        self.btn_pos_satir_sil = zirve_metal_btn("Satır Sil", text_color="#8B0000", min_h=24)
        self.btn_pos_satir_sil.clicked.connect(self._delete_pos_row)
        pos_bar.addWidget(self.btn_pos_satir_ekle)
        pos_bar.addWidget(self.btn_pos_satir_sil)
        pos_bar.addStretch(1)
        kkl.addLayout(pos_bar)

        self.tbl_b_pos_plan = QtWidgets.QTableWidget(0, 6)
        self.tbl_b_pos_plan.setHorizontalHeaderLabels(
            ["Taksit Sayısı", "Bloke Gün", "Komisyon (%)", "Promosyon (%)", "Hizmet (%)", "Açıklama"]
        )
        self.tbl_b_pos_plan.setStyleSheet(ZIRVE_BLUE_GRID_CSS)
        self.tbl_b_pos_plan.setAlternatingRowColors(True)
        self.tbl_b_pos_plan.verticalHeader().setVisible(False)
        self.tbl_b_pos_plan.horizontalHeader().setSectionResizeMode(5, QtWidgets.QHeaderView.Stretch)
        self._populate_pos_table(self._default_pos_rows())
        kkl.addWidget(self.tbl_b_pos_plan, 1)

        b_tabs.addTab(tab_kk, "Kredi Kartı Bilgileri")

        self._banka_dlg = _KartFormDialog("Banka Hesap Kartı", b_tabs, self.save_banka_karti, self)

        self.tabs.addTab(tab_bankalar, "💳 Banka Hesap Kartları")
        from zirvepardus.ui.raporlar import attach_raporlar_tab
        self.raporlar_tab = attach_raporlar_tab(self.tabs, self.repo, self.firma_id, "banka")
        vbox.addWidget(self.tabs, 1)

        # 3. Alt Fonksiyon Tuş Çubuğu
        vbox.addWidget(
            FunctionKeyBar(
                self,
                [
                    ("F2", "Banka Dekontunu Kaydet", self.save_hareket),
                    ("F3", "Arama", lambda: self.txt_ara_banka.setFocus()),
                    ("F5", "Yenile", self.refresh_all),
                    ("F8", "Resmi Banka Ekstresi", self.print_banka_ekstresi),
                    ("Esc", "Modülü Kapat", self.close_cb),
                ],
            )
        )

        from zirvepardus.ui.erp_adapter import attach_erp_strip
        attach_erp_strip(
            self,
            vbox,
            "banka",
            on_new=lambda: self.open_yeni_fis_dialog("GIRIS"),
            on_save=self.save_hareket,
            on_guide=lambda: self.tabs.setCurrentIndex(1),
            f9_actions=[
                ("🏦 Yeni Banka Fişi (Ayrı Pencere)", lambda: self.open_yeni_fis_dialog("GIRIS")),
                ("Banka Dekontunu Kaydet", self.save_hareket),
                ("Banka Hesapları", lambda: self.tabs.setCurrentIndex(1)),
                ("Resmi Banka Ekstresi", self.print_banka_ekstresi),
            ],
            show_evrak_seri=True,
        )

        self.secili_banka_id: int | None = None
        self._current_banka_rows: list[dict[str, Any]] = []
        self.refresh_all()

    def open_yeni_fis_dialog(self, default_tur: str = "GIRIS") -> None:
        from zirvepardus.ui.erp_adapter import get_active_erp_profile

        default_banka_id = self.cmb_banka.currentData()
        if get_active_erp_profile(self) == "KLASIK":
            from zirvepardus.ui.zirve_finansman_dialogs import ZirveBankaFisiDialog

            dlg = ZirveBankaFisiDialog(
                self.repo,
                self.firma_id,
                default_tur=default_tur,
                default_banka_id=default_banka_id,
                parent=self,
            )
            if dlg.exec_() == QtWidgets.QDialog.Accepted or dlg.saved_ids:
                self.refresh_all()
                self.veri_degisti.emit()
            return

        from zirvepardus.ui.erp_forms import open_banka_fisi_form

        if open_banka_fisi_form(
            self.repo,
            self.firma_id,
            parent=self,
            default_tur=default_tur,
            default_banka_id=default_banka_id,
        ):
            self.refresh_all()
            self.veri_degisti.emit()

    def open_banka_virman_dialog(self) -> None:
        from zirvepardus.ui.zirve_finansman_dialogs import ZirveBankaVirmanDialog

        dlg = ZirveBankaVirmanDialog(self.repo, self.firma_id, default_banka_id=self.secili_banka_id, parent=self)
        if dlg.exec_() == QtWidgets.QDialog.Accepted or dlg.saved_ids:
            self.refresh_all()
            self.veri_degisti.emit()

    def open_banka_acilis_dialog(self) -> None:
        from zirvepardus.ui.zirve_finansman_dialogs import ZirveBankaAcilisDialog

        dlg = ZirveBankaAcilisDialog(self.repo, self.firma_id, default_banka_id=self.secili_banka_id, parent=self)
        if dlg.exec_() == QtWidgets.QDialog.Accepted or dlg.saved_ids:
            self.refresh_all()
            self.veri_degisti.emit()

    def find_banka_evrak_dialog(self) -> None:
        txt, ok = QtWidgets.QInputDialog.getText(self, "Evrak Bul", "Dekont No veya Açıklama:")
        if not ok or not txt.strip():
            return
        q = txt.strip().upper()
        for r in range(self.table.rowCount()):
            row_txt = " ".join(self.table.item(r, c).text().upper() if self.table.item(r, c) else "" for c in range(self.table.columnCount()))
            if q in row_txt:
                self.table.selectRow(r)
                return
        QtWidgets.QMessageBox.information(self, "Evrak Bul", f"'{txt}' ile eşleşen banka hareketi bulunamadı.")

    # Tarih Hızlı Filtreleri
    def _set_banka_today(self) -> None:
        bugun = QtCore.QDate.currentDate()
        self.dt_banka_baslangic.setDate(bugun)
        self.dt_banka_bitis.setDate(bugun)
        self.refresh_ekstre()

    def _set_banka_this_month(self) -> None:
        bugun = QtCore.QDate.currentDate()
        self.dt_banka_baslangic.setDate(QtCore.QDate(bugun.year(), bugun.month(), 1))
        self.dt_banka_bitis.setDate(bugun)
        self.refresh_ekstre()

    def _set_banka_this_year(self) -> None:
        bugun = QtCore.QDate.currentDate()
        self.dt_banka_baslangic.setDate(QtCore.QDate(bugun.year(), 1, 1))
        self.dt_banka_bitis.setDate(bugun)
        self.refresh_ekstre()

    def _set_banka_all_dates(self) -> None:
        self.dt_banka_baslangic.setDate(QtCore.QDate(2020, 1, 1))
        self.dt_banka_bitis.setDate(QtCore.QDate.currentDate().addYears(1))
        self.refresh_ekstre()

    def refresh_all(self) -> None:
        self.refresh_banka_listesi()
        self.refresh_ekstre()
        if hasattr(self, "tbl_pos"):
            self.refresh_pos_hareketleri()

    def _build_pos_tab(self) -> QtWidgets.QWidget:
        w = QtWidgets.QWidget()
        v = QtWidgets.QVBoxLayout(w)
        v.setContentsMargins(6, 6, 6, 6)
        v.setSpacing(6)

        top = QtWidgets.QHBoxLayout()
        self.spn_pos_brut = QtWidgets.QDoubleSpinBox()
        self.spn_pos_brut.setRange(1.0, 999_999_999.0)
        self.spn_pos_brut.setValue(1000.0)
        self.spn_pos_brut.setSuffix(" ₺")
        self.spn_pos_komisyon = QtWidgets.QDoubleSpinBox()
        self.spn_pos_komisyon.setRange(0.0, 25.0)
        self.spn_pos_komisyon.setValue(2.5)
        self.spn_pos_komisyon.setSuffix(" %")
        btn_pos_add = QtWidgets.QPushButton("➕ POS Tahsilatı Ekle")
        btn_pos_add.setObjectName("SuccessBtn")
        btn_pos_add.clicked.connect(self._add_pos_tahsilat)
        top.addWidget(QtWidgets.QLabel("POS Brüt Tutar:"))
        top.addWidget(self.spn_pos_brut)
        top.addWidget(QtWidgets.QLabel("Komisyon Oranı:"))
        top.addWidget(self.spn_pos_komisyon)
        top.addWidget(btn_pos_add)
        top.addStretch(1)
        v.addLayout(top)

        self.tbl_pos = QtWidgets.QTableWidget(0, 6)
        self.tbl_pos.setHorizontalHeaderLabels(["Tarih", "Dekont No", "Banka", "Açıklama", "Brüt (TL)", "Tahmini Net (TL)"])
        self.tbl_pos.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_pos.setAlternatingRowColors(True)
        self.tbl_pos.verticalHeader().setVisible(False)
        self.tbl_pos.horizontalHeader().setSectionResizeMode(3, QtWidgets.QHeaderView.Stretch)
        v.addWidget(self.tbl_pos, 1)
        return w

    def _add_pos_tahsilat(self) -> None:
        bankalar = self.repo.list_bankalar(self.firma_id)
        if not bankalar:
            return
        bid = int(bankalar[0]["id"])
        brut = float(self.spn_pos_brut.value())
        kom_oran = float(self.spn_pos_komisyon.value())
        net = round(brut * (1.0 - kom_oran / 100.0), 2)
        self.repo.save_banka_hareketi(
            firma_id=self.firma_id,
            banka_id=bid,
            tarih=QtCore.QDate.currentDate().toString("yyyy-MM-dd"),
            dekont_no=f"POS-{self.tbl_pos.rowCount() + 1:04d}",
            islem_turu="POS_TAHSILAT",
            tutar=net,
            aciklama=f"POS Tahsilatı (Brüt {fmt_money(brut)} ₺, %{kom_oran:.2f} komisyon)",
            entegre_et=False,
        )
        self.refresh_all()
        self.veri_degisti.emit()

    def refresh_pos_hareketleri(self) -> None:
        rows = [
            h
            for h in self.repo.list_banka_hareketleri(self.firma_id)
            if "POS" in str(h.get("islem_turu") or "").upper() or "POS" in str(h.get("aciklama") or "").upper()
        ]
        self.tbl_pos.setRowCount(len(rows))
        for i, h in enumerate(rows):
            tutar = float(h.get("giris") or 0.0)
            vals = [
                h.get("tarih") or "",
                h.get("dekont_no") or "",
                h.get("banka_adi") or "",
                h.get("aciklama") or "",
                fmt_money(tutar),
                fmt_money(tutar),
            ]
            for j, val in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(str(val))
                if j >= 4:
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                self.tbl_pos.setItem(i, j, it)

    def _build_kredi_tab(self) -> QtWidgets.QWidget:
        w = QtWidgets.QWidget()
        v = QtWidgets.QVBoxLayout(w)
        v.setContentsMargins(6, 6, 6, 6)
        v.setSpacing(6)

        frm = QtWidgets.QHBoxLayout()
        self.spn_kredi_anapara = QtWidgets.QDoubleSpinBox()
        self.spn_kredi_anapara.setRange(100.0, 999_999_999.0)
        self.spn_kredi_anapara.setValue(120000.0)
        self.spn_kredi_anapara.setSuffix(" ₺")
        self.spn_kredi_faiz = QtWidgets.QDoubleSpinBox()
        self.spn_kredi_faiz.setRange(0.0, 20.0)
        self.spn_kredi_faiz.setValue(3.5)
        self.spn_kredi_faiz.setSuffix(" % (Aylık)")
        self.spn_kredi_vade = QtWidgets.QSpinBox()
        self.spn_kredi_vade.setRange(1, 120)
        self.spn_kredi_vade.setValue(12)
        self.spn_kredi_vade.setSuffix(" Ay")
        btn_hesapla = QtWidgets.QPushButton("📅 Taksit Planı Oluştur")
        btn_hesapla.setObjectName("PrimaryBtn")
        btn_hesapla.clicked.connect(self.hesapla_kredi_plani)
        frm.addWidget(QtWidgets.QLabel("Kredi Anapara:"))
        frm.addWidget(self.spn_kredi_anapara)
        frm.addWidget(QtWidgets.QLabel("Faiz:"))
        frm.addWidget(self.spn_kredi_faiz)
        frm.addWidget(QtWidgets.QLabel("Vade:"))
        frm.addWidget(self.spn_kredi_vade)
        frm.addWidget(btn_hesapla)
        self.btn_yeni_kredi = QtWidgets.QPushButton("Yeni Kredi")
        self.btn_yeni_kredi.clicked.connect(self.open_banka_kredisi_dialog)
        frm.addWidget(self.btn_yeni_kredi)
        frm.addStretch(1)
        v.addLayout(frm)

        self.tbl_kredi_plan = QtWidgets.QTableWidget(0, 6)
        self.tbl_kredi_plan.setHorizontalHeaderLabels(["Taksit No", "Vade Tarihi", "Taksit Tutarı", "Anapara", "Faiz", "Kalan Anapara"])
        self.tbl_kredi_plan.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_kredi_plan.setAlternatingRowColors(True)
        self.tbl_kredi_plan.verticalHeader().setVisible(False)
        self.tbl_kredi_plan.horizontalHeader().setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
        v.addWidget(self.tbl_kredi_plan, 1)
        self.hesapla_kredi_plani()
        return w

    def _build_sirket_kk_tab(self) -> QtWidgets.QWidget:
        from zirvepardus.ui.zirve_classic_theme import (
            ZIRVE_BLUE_GRID_CSS,
            ZIRVE_SILVER_GRID_CSS,
            zirve_metal_btn,
        )

        w = QtWidgets.QWidget()
        v = QtWidgets.QVBoxLayout(w)
        v.setContentsMargins(6, 6, 6, 6)
        v.setSpacing(6)

        bar = QtWidgets.QHBoxLayout()
        bar.setSpacing(5)
        self.btn_skk_yeni = zirve_metal_btn("Yeni Şirket Kartı", text_color="#0F5132", min_h=24)
        self.btn_skk_yeni.clicked.connect(self._open_yeni_sirket_kk_dialog)
        self.btn_skk_harcama = zirve_metal_btn("Harcama Ekle", min_h=24)
        self.btn_skk_harcama.clicked.connect(lambda: self._open_sirket_kk_islem_dialog("HARCAMA"))
        self.btn_skk_odeme = zirve_metal_btn("Ekstre Ödemesi", min_h=24)
        self.btn_skk_odeme.clicked.connect(lambda: self._open_sirket_kk_islem_dialog("ODEME"))
        self.btn_skk_sil = zirve_metal_btn("Kart Sil", text_color="#8B0000", min_h=24)
        self.btn_skk_sil.clicked.connect(self._delete_selected_sirket_kk)

        for b in (self.btn_skk_yeni, self.btn_skk_harcama, self.btn_skk_odeme, self.btn_skk_sil):
            bar.addWidget(b)
        bar.addStretch(1)
        v.addLayout(bar)

        self.tbl_sirket_kk = QtWidgets.QTableWidget(0, 9)
        self.tbl_sirket_kk.setHorizontalHeaderLabels(
            [
                "Kart Kodu",
                "Kart Adı / Banka",
                "Kart No (Son 4)",
                "Limit (TL)",
                "Kullanılan (TL)",
                "Kalan Limit (TL)",
                "Hesap Kesim",
                "Son Ödeme",
                "Muh. Kodu",
            ]
        )
        self.tbl_sirket_kk.setStyleSheet(ZIRVE_BLUE_GRID_CSS)
        self.tbl_sirket_kk.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_sirket_kk.setSelectionMode(QtWidgets.QAbstractItemView.SingleSelection)
        self.tbl_sirket_kk.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_sirket_kk.setAlternatingRowColors(True)
        self.tbl_sirket_kk.verticalHeader().setVisible(False)
        self.tbl_sirket_kk.horizontalHeader().setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
        self.tbl_sirket_kk.setColumnWidth(2, 118)
        self.tbl_sirket_kk.setColumnWidth(5, 122)
        self.tbl_sirket_kk.itemSelectionChanged.connect(self._refresh_sirket_kk_hareketler)
        v.addWidget(self.tbl_sirket_kk, 2)

        self.tbl_sirket_kk_har = QtWidgets.QTableWidget(0, 6)
        self.tbl_sirket_kk_har.setHorizontalHeaderLabels(
            ["Tarih", "Evrak No", "İşlem Türü", "Açıklama", "Taksit", "Tutar (TL)"]
        )
        self.tbl_sirket_kk_har.setStyleSheet(ZIRVE_SILVER_GRID_CSS)
        self.tbl_sirket_kk_har.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_sirket_kk_har.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_sirket_kk_har.setAlternatingRowColors(True)
        self.tbl_sirket_kk_har.verticalHeader().setVisible(False)
        self.tbl_sirket_kk_har.horizontalHeader().setSectionResizeMode(3, QtWidgets.QHeaderView.Stretch)
        v.addWidget(self.tbl_sirket_kk_har, 2)

        self._refresh_sirket_kk_tables()
        return w

    def _load_sirket_kk_data(self) -> list[dict[str, Any]]:
        from zirvepardus.ui.zirve_finansman_dialogs import _load_kv_json

        data = _load_kv_json(self.repo, f"zirve_sirket_kk_{self.firma_id}", [])
        return data if isinstance(data, list) else []

    def _save_sirket_kk_data(self, data: list[dict[str, Any]]) -> None:
        from zirvepardus.ui.zirve_finansman_dialogs import _save_kv_json

        _save_kv_json(self.repo, f"zirve_sirket_kk_{self.firma_id}", data)

    def add_sirket_kk(
        self,
        kod: str,
        ad: str,
        son4: str = "0000",
        limit: float = 50000.0,
        kesim_gunu: int = 15,
        son_odeme_gunu: int = 25,
        muh_kodu: str = "309.01",
    ) -> dict[str, Any]:
        kartlar = self._load_sirket_kk_data()
        kart = {
            "kod": kod.strip().upper(),
            "ad": ad.strip(),
            "son4": son4.strip()[-4:] or "0000",
            "limit": round(float(limit), 2),
            "kesim_gunu": int(kesim_gunu),
            "son_odeme_gunu": int(son_odeme_gunu),
            "muh_kodu": muh_kodu.strip() or "309.01",
            "hareketler": [],
        }
        kartlar.append(kart)
        self._save_sirket_kk_data(kartlar)
        self._refresh_sirket_kk_tables()
        return kart

    def add_sirket_kk_hareket(
        self,
        kart_kodu: str,
        islem_turu: str,
        tutar: float,
        aciklama: str = "",
        evrak_no: str = "",
        taksit: int = 1,
        tarih: str | None = None,
    ) -> dict[str, Any] | None:
        kartlar = self._load_sirket_kk_data()
        target = next((k for k in kartlar if str(k.get("kod", "")).upper() == kart_kodu.strip().upper()), None)
        if target is None:
            return None
        hareket = {
            "tarih": tarih or QtCore.QDate.currentDate().toString("dd.MM.yyyy"),
            "evrak_no": evrak_no.strip() or f"KK-{len(target.get('hareketler', [])) + 1:03d}",
            "islem_turu": islem_turu.upper(),
            "aciklama": aciklama.strip(),
            "taksit": max(1, int(taksit)),
            "tutar": round(float(tutar), 2),
        }
        target.setdefault("hareketler", []).append(hareket)
        self._save_sirket_kk_data(kartlar)
        self._refresh_sirket_kk_tables()
        return hareket

    def _refresh_sirket_kk_tables(self) -> None:
        if not hasattr(self, "tbl_sirket_kk"):
            return
        kartlar = self._load_sirket_kk_data()
        prev_row = self.tbl_sirket_kk.currentRow()
        self.tbl_sirket_kk.blockSignals(True)
        self.tbl_sirket_kk.setRowCount(len(kartlar))
        for i, k in enumerate(kartlar):
            harcamalar = sum(
                float(h.get("tutar") or 0.0)
                for h in k.get("hareketler", [])
                if str(h.get("islem_turu", "")).upper() == "HARCAMA"
            )
            odemeler = sum(
                float(h.get("tutar") or 0.0)
                for h in k.get("hareketler", [])
                if str(h.get("islem_turu", "")).upper() == "ODEME"
            )
            kullanilan = max(0.0, harcamalar - odemeler)
            limit = float(k.get("limit") or 0.0)
            kalan = limit - kullanilan
            vals = [
                str(k.get("kod", "")),
                str(k.get("ad", "")),
                str(k.get("son4", "")),
                fmt_money(limit),
                fmt_money(kullanilan),
                fmt_money(kalan),
                f"Ayın {k.get('kesim_gunu', 15)}'i",
                f"Ayın {k.get('son_odeme_gunu', 25)}'i",
                str(k.get("muh_kodu", "309.01")),
            ]
            for c_i, val in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(val)
                if c_i in (3, 4, 5):
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                self.tbl_sirket_kk.setItem(i, c_i, it)
        self.tbl_sirket_kk.blockSignals(False)
        if kartlar:
            sel = prev_row if 0 <= prev_row < len(kartlar) else 0
            self.tbl_sirket_kk.selectRow(sel)
        self._refresh_sirket_kk_hareketler()

    def _refresh_sirket_kk_hareketler(self) -> None:
        if not hasattr(self, "tbl_sirket_kk_har"):
            return
        kartlar = self._load_sirket_kk_data()
        row = self.tbl_sirket_kk.currentRow()
        if row < 0 or row >= len(kartlar):
            self.tbl_sirket_kk_har.setRowCount(0)
            return
        hareketler = kartlar[row].get("hareketler", [])
        self.tbl_sirket_kk_har.setRowCount(len(hareketler))
        for i, h in enumerate(hareketler):
            vals = [
                str(h.get("tarih", "")),
                str(h.get("evrak_no", "")),
                str(h.get("islem_turu", "")),
                str(h.get("aciklama", "")),
                str(h.get("taksit", 1)),
                fmt_money(float(h.get("tutar") or 0.0)),
            ]
            for c_i, val in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(val)
                if c_i in (4, 5):
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                self.tbl_sirket_kk_har.setItem(i, c_i, it)

    def _open_yeni_sirket_kk_dialog(self) -> None:
        from zirvepardus.ui.zirve_classic_theme import ZIRVE_FORM_DIALOG_QSS, zirve_metal_btn

        dlg = QtWidgets.QDialog(self)
        dlg.setWindowTitle("Yeni Şirket Kredi Kartı")
        dlg.setStyleSheet(ZIRVE_FORM_DIALOG_QSS)
        dlg.resize(400, 270)
        fl = QtWidgets.QFormLayout(dlg)
        fl.setContentsMargins(12, 12, 12, 12)
        fl.setSpacing(8)

        kartlar = self._load_sirket_kk_data()
        ed_kod = QtWidgets.QLineEdit(f"SKK-{len(kartlar) + 1:02d}")
        ed_ad = QtWidgets.QLineEdit()
        ed_son4 = QtWidgets.QLineEdit("0000")
        spn_lim = QtWidgets.QDoubleSpinBox()
        spn_lim.setRange(0.0, 99_999_999.0)
        spn_lim.setValue(50000.0)
        spn_kesim = QtWidgets.QSpinBox()
        spn_kesim.setRange(1, 31)
        spn_kesim.setValue(15)
        spn_son = QtWidgets.QSpinBox()
        spn_son.setRange(1, 31)
        spn_son.setValue(25)
        ed_muh = QtWidgets.QLineEdit("309.01")

        fl.addRow("Kart Kodu:", ed_kod)
        fl.addRow("Kart Adı / Banka:", ed_ad)
        fl.addRow("Kart Son 4 Hane:", ed_son4)
        fl.addRow("Kart Limiti (TL):", spn_lim)
        fl.addRow("Hesap Kesim Günü:", spn_kesim)
        fl.addRow("Son Ödeme Günü:", spn_son)
        fl.addRow("Muhasebe Kodu:", ed_muh)

        btns = QtWidgets.QHBoxLayout()
        b_ok = zirve_metal_btn("Kaydet (F2)", text_color="#0F5132", min_h=25)
        b_ok.clicked.connect(dlg.accept)
        b_cancel = zirve_metal_btn("Vazgeç", min_h=25)
        b_cancel.clicked.connect(dlg.reject)
        btns.addStretch(1)
        btns.addWidget(b_ok)
        btns.addWidget(b_cancel)
        fl.addRow(btns)

        if dlg.exec_() == QtWidgets.QDialog.Accepted and ed_kod.text().strip() and ed_ad.text().strip():
            self.add_sirket_kk(
                kod=ed_kod.text(),
                ad=ed_ad.text(),
                son4=ed_son4.text(),
                limit=spn_lim.value(),
                kesim_gunu=spn_kesim.value(),
                son_odeme_gunu=spn_son.value(),
                muh_kodu=ed_muh.text(),
            )

    def _open_sirket_kk_islem_dialog(self, islem_turu: str) -> None:
        from zirvepardus.ui.zirve_classic_theme import ZIRVE_FORM_DIALOG_QSS, zirve_metal_btn

        kartlar = self._load_sirket_kk_data()
        row = self.tbl_sirket_kk.currentRow()
        if row < 0 or row >= len(kartlar):
            QtWidgets.QMessageBox.information(self, "Bilgi", "Lütfen önce bir Şirket Kredi Kartı seçiniz.")
            return
        kart = kartlar[row]

        dlg = QtWidgets.QDialog(self)
        dlg.setWindowTitle("Şirket Kartı Harcaması" if islem_turu == "HARCAMA" else "Şirket Kartı Ekstre Ödemesi")
        dlg.setStyleSheet(ZIRVE_FORM_DIALOG_QSS)
        dlg.resize(380, 210)
        fl = QtWidgets.QFormLayout(dlg)
        fl.setContentsMargins(12, 12, 12, 12)
        fl.setSpacing(8)

        dt_islem = QtWidgets.QDateEdit(QtCore.QDate.currentDate())
        dt_islem.setCalendarPopup(True)
        dt_islem.setDisplayFormat("dd.MM.yyyy")
        ed_evrak = QtWidgets.QLineEdit(f"KK-{len(kart.get('hareketler', [])) + 1:03d}")
        spn_tutar = QtWidgets.QDoubleSpinBox()
        spn_tutar.setRange(0.01, 99_999_999.0)
        spn_tutar.setValue(1000.0)
        spn_taksit = QtWidgets.QSpinBox()
        spn_taksit.setRange(1, 36)
        ed_ack = QtWidgets.QLineEdit()

        fl.addRow("Tarih:", dt_islem)
        fl.addRow("Evrak No:", ed_evrak)
        fl.addRow("Tutar (TL):", spn_tutar)
        fl.addRow("Taksit:", spn_taksit)
        fl.addRow("Açıklama:", ed_ack)

        btns = QtWidgets.QHBoxLayout()
        b_ok = zirve_metal_btn("Kaydet (F2)", text_color="#0F5132", min_h=25)
        b_ok.clicked.connect(dlg.accept)
        b_cancel = zirve_metal_btn("Vazgeç", min_h=25)
        b_cancel.clicked.connect(dlg.reject)
        btns.addStretch(1)
        btns.addWidget(b_ok)
        btns.addWidget(b_cancel)
        fl.addRow(btns)

        if dlg.exec_() == QtWidgets.QDialog.Accepted:
            self.add_sirket_kk_hareket(
                kart_kodu=str(kart.get("kod", "")),
                islem_turu=islem_turu,
                tutar=spn_tutar.value(),
                aciklama=ed_ack.text(),
                evrak_no=ed_evrak.text(),
                taksit=spn_taksit.value(),
                tarih=dt_islem.date().toString("dd.MM.yyyy"),
            )

    def _delete_selected_sirket_kk(self) -> None:
        kartlar = self._load_sirket_kk_data()
        row = self.tbl_sirket_kk.currentRow()
        if row < 0 or row >= len(kartlar):
            return
        del kartlar[row]
        self._save_sirket_kk_data(kartlar)
        self._refresh_sirket_kk_tables()

    def open_banka_kredisi_dialog(self) -> None:
        from zirvepardus.ui.zirve_finansman_dialogs import ZirveBankaKredisiDialog

        dlg = ZirveBankaKredisiDialog(self.repo, self.firma_id, parent=self)
        dlg.exec_()

    def hesapla_kredi_plani(self) -> int:
        anapara = float(self.spn_kredi_anapara.value())
        r = float(self.spn_kredi_faiz.value()) / 100.0
        n = int(self.spn_kredi_vade.value())
        if r > 0:
            taksit = anapara * (r * (1 + r) ** n) / (((1 + r) ** n) - 1)
        else:
            taksit = anapara / max(1, n)
        kalan = anapara
        bas = QtCore.QDate.currentDate()
        self.tbl_kredi_plan.setRowCount(n)
        for i in range(n):
            faiz_t = round(kalan * r, 2)
            ana_t = round(taksit - faiz_t, 2) if i < n - 1 else round(kalan, 2)
            taksit_t = round(ana_t + faiz_t, 2)
            kalan = max(0.0, round(kalan - ana_t, 2))
            vade_str = bas.addMonths(i + 1).toString("dd.MM.yyyy")
            vals = [str(i + 1), vade_str, fmt_money(taksit_t), fmt_money(ana_t), fmt_money(faiz_t), fmt_money(kalan)]
            for j, val in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(val)
                if j >= 2:
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                self.tbl_kredi_plan.setItem(i, j, it)
        return n

    def refresh_banka_listesi(self) -> None:
        bankalar = self.repo.list_bankalar(self.firma_id)

        # Kullanıcı Banka Yetki Kısıtlaması (Resmi Zirve / Pardus Banka İzni)
        aktif_user = getattr(self.parent(), "kullanici_adi", "SERVER") if self.parent() else "SERVER"
        if aktif_user.upper() != "SERVER":
            banka_izinler = self.repo.get_kullanici_banka_yetkileri(aktif_user, self.firma_id)
            bankalar = [b for b in bankalar if banka_izinler.get(int(b["id"]), True)]

        # Kartlar tablosu
        self.tbl_bankalar.setRowCount(len(bankalar))
        for i, b in enumerate(bankalar):
            self.tbl_bankalar.setItem(i, 0, QtWidgets.QTableWidgetItem(b["kod"]))
            self.tbl_bankalar.setItem(i, 1, QtWidgets.QTableWidgetItem(b["banka_adi"]))
            self.tbl_bankalar.setItem(i, 2, QtWidgets.QTableWidgetItem(b.get("sube_adi", "")))
            self.tbl_bankalar.setItem(i, 3, QtWidgets.QTableWidgetItem(b.get("hesap_no", "")))
            self.tbl_bankalar.setItem(i, 4, QtWidgets.QTableWidgetItem(b.get("iban", "")))
            self.tbl_bankalar.setItem(i, 5, QtWidgets.QTableWidgetItem(b.get("muhasebe_kodu", "102.01")))
            it_b = QtWidgets.QTableWidgetItem(fmt_money(b["bakiye"]))
            it_b.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
            self.tbl_bankalar.setItem(i, 6, it_b)
            self.tbl_bankalar.item(i, 0).setData(QtCore.Qt.UserRole, int(b["id"]))

        # Açılır kutular
        cur_islem_data = self.cmb_banka.currentData()
        cur_flt_data = self.cmb_filtre_banka.currentData()

        self.cmb_banka.clear()
        self.cmb_filtre_banka.clear()
        self.cmb_filtre_banka.addItem("★ Tüm Bankalar", None)

        for b in bankalar:
            txt = f"{b['kod']} - {b['banka_adi']} ({fmt_money(b['bakiye'])} TL)"
            self.cmb_banka.addItem(txt, b["id"])
            self.cmb_filtre_banka.addItem(f"{b['kod']} - {b['banka_adi']}", b["id"])

        if cur_islem_data:
            idx = self.cmb_banka.findData(cur_islem_data)
            if idx >= 0:
                self.cmb_banka.setCurrentIndex(idx)
        if cur_flt_data:
            idx = self.cmb_filtre_banka.findData(cur_flt_data)
            if idx >= 0:
                self.cmb_filtre_banka.setCurrentIndex(idx)

        # Cari açılır kutusu
        self.cmb_cari.clear()
        self.cmb_cari.addItem("-- Cari Seçilmedi --", None)
        for c in self.repo.list_cariler(self.firma_id):
            self.cmb_cari.addItem(f"{c['kod']} - {c['unvan']}", c["id"])

        self._refresh_satici_combo()

        # KPI: Hesap Sayısı ve Toplam Likidite
        top_mevcut = sum(b["bakiye"] for b in bankalar)
        self.lbl_kpi_banka_mevcut.setText(f"₺ {fmt_money(top_mevcut)}")
        self.lbl_kpi_hesap_sayisi.setText(f"{len(bankalar)} Adet Hesap")

    def _refresh_satici_combo(self) -> None:
        if not hasattr(self, "cmb_banka_satici"):
            return
        cur = self.cmb_banka_satici.currentData() or ""
        self.cmb_banka_satici.clear()
        self.cmb_banka_satici.addItem("--- Satıcı Yok ---", "")
        for s in self.repo.list_saticilar(self.firma_id, sadece_aktif=True):
            self.cmb_banka_satici.addItem(f"[{s['kod']}] {s['ad_soyad']}", s["kod"])
        idx = self.cmb_banka_satici.findData(cur)
        if idx >= 0:
            self.cmb_banka_satici.setCurrentIndex(idx)

    def refresh_ekstre(self) -> None:
        banka_id = self.cmb_filtre_banka.currentData()
        d_bas = self.dt_banka_baslangic.date().toString("yyyy-MM-dd")
        d_bit = self.dt_banka_bitis.date().toString("yyyy-MM-dd")

        res = self.repo.get_banka_ekstre(
            firma_id=self.firma_id,
            banka_id=banka_id,
            baslangic_tarihi=d_bas,
            bitis_tarihi=d_bit,
        )

        self._current_banka_rows = res["hareketler"]
        self.lbl_kpi_gelen.setText(f"₺ {fmt_money(res['toplam_giris'])}")
        self.lbl_kpi_giden.setText(f"₺ {fmt_money(res['toplam_cikis'])}")

        self.lbl_bakiye.setText(
            f"Önceki Devir: {fmt_money(res['devir_bakiye'])} TL   |   "
            f"Dönem Yatan (+): {fmt_money(res['toplam_giris'])} TL   |   "
            f"Dönem Çekilen (-): {fmt_money(res['toplam_cikis'])} TL   |   "
            f"GÜNCEL BANKA BAKİYESİ: {fmt_money(res['kapanis_bakiye'])} TL"
        )

        self._render_ekstre_table(self._current_banka_rows)

    def _render_ekstre_table(self, rows: list[dict[str, Any]]) -> None:
        self.table.setRowCount(len(rows))
        for i, r in enumerate(rows):
            ack = f"{r['cari_unvan']} - {r['aciklama']}" if r.get("cari_unvan") else r["aciklama"]
            vals = [
                r["tarih"],
                r["dekont_no"],
                r.get("banka_adi", ""),
                r["islem_turu"],
                ack,
                fmt_money(r["giris"]) if float(r["giris"]) > 0 else "",
                fmt_money(r["cikis"]) if float(r["cikis"]) > 0 else "",
                fmt_money(r.get("bakiye", 0.0)),
            ]
            for c_i, val in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(val)
                if c_i == 0:
                    it.setData(QtCore.Qt.UserRole, int(r["id"]))
                if c_i in (5, 6, 7):
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                    if c_i == 5 and val:
                        it.setForeground(QtGui.QBrush(QtGui.QColor("#15803D")))
                    elif c_i == 6 and val:
                        it.setForeground(QtGui.QBrush(QtGui.QColor("#B91C1C")))
                    elif c_i == 7:
                        it.setFont(QtGui.QFont("", -1, QtGui.QFont.Bold))
                self.table.setItem(i, c_i, it)

    def _apply_banka_search(self, q: str) -> None:
        q = q.strip().lower()
        if not q:
            self._render_ekstre_table(self._current_banka_rows)
            return
        filt = [
            r
            for r in self._current_banka_rows
            if q in r.get("dekont_no", "").lower()
            or q in r.get("aciklama", "").lower()
            or q in (r.get("cari_unvan") or "").lower()
            or q in r.get("banka_adi", "").lower()
            or q in r.get("islem_turu", "").lower()
        ]
        self._render_ekstre_table(filt)

    def save_hareket(self) -> None:
        bid = self.cmb_banka.currentData()
        if not bid:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Banka Seçilmedi", "Lütfen bir banka hesabı seçiniz.")
            return

        tutar = self.spn_tutar.value()
        if tutar <= 0:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Geçersiz Tutar", "Lütfen sıfırdan büyük bir tutar giriniz.")
            return

        try:
            sat_kod = self.cmb_banka_satici.currentData() if hasattr(self, "cmb_banka_satici") else ""
            self.repo.save_banka_hareketi(
                firma_id=self.firma_id,
                banka_id=int(bid),
                tarih=self.dt_tarih.date().toString("yyyy-MM-dd"),
                dekont_no=self.txt_dekont.text(),
                islem_turu=self.cmb_tur.currentData(),
                tutar=tutar,
                aciklama=self.txt_ack.text() or "Banka Dekontu",
                cari_id=self.cmb_cari.currentData(),
                entegre_et=self.chk_entegre.isChecked(),
                satici_kodu=sat_kod or "",
            )
            self.spn_tutar.setValue(0.0)
            self.txt_ack.clear()

            cur_d = self.txt_dekont.text().strip()
            if "-" in cur_d:
                prefix, num = cur_d.rsplit("-", 1)
                if num.isdigit():
                    self.txt_dekont.setText(f"{prefix}-{int(num) + 1:03d}")

            self.refresh_all()
            self.veri_degisti.emit()
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.information(self, "Kayıt Başarılı", "Banka dekontu başarıyla işlendi.")
        except Exception as exc:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Banka Hatası", str(exc))

    def delete_secili_hareket(self) -> None:
        r = self.table.currentRow()
        if r < 0:
            return
        hid = self.table.item(r, 0).data(QtCore.Qt.UserRole)
        if not hid:
            return

        if QtWidgets.QApplication.platformName() == "offscreen":
            onay = True
        else:
            onay = (
                QtWidgets.QMessageBox.question(
                    self,
                    "Dekontu Sil",
                    "Seçili banka dekontu ve muhasebe/cari yansımaları silinecektir. Onaylıyor musunuz?",
                    QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No,
                )
                == QtWidgets.QMessageBox.Yes
            )

        if onay:
            self.repo.delete_banka_hareketi(int(hid))
            self.refresh_all()
            self.veri_degisti.emit()

    def _default_pos_rows(self) -> list[list[str]]:
        return [
            ["1 (Tek Çekim)", "1", "1.85", "0.00", "0.00", "Tek Çekim POS"],
            ["2 Taksit", "30", "2.40", "0.00", "0.00", "2 Taksit Kampanya"],
            ["3 Taksit", "30", "3.10", "0.00", "0.00", "3 Taksit Kampanya"],
            ["4 Taksit", "30", "3.80", "0.00", "0.00", "4 Taksit"],
            ["5 Taksit", "30", "4.50", "0.00", "0.00", "5 Taksit"],
            ["6 Taksit", "30", "5.20", "0.00", "0.00", "6 Taksit"],
        ]

    def _populate_pos_table(self, rows: list[list[str]]) -> None:
        self.tbl_b_pos_plan.setRowCount(len(rows))
        for r_i, row_vals in enumerate(rows):
            for c_i in range(6):
                val = str(row_vals[c_i]) if c_i < len(row_vals) else ""
                it = QtWidgets.QTableWidgetItem(val)
                if c_i in (1, 2, 3, 4):
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                self.tbl_b_pos_plan.setItem(r_i, c_i, it)

    def _collect_pos_rows(self) -> list[list[str]]:
        rows: list[list[str]] = []
        for r_i in range(self.tbl_b_pos_plan.rowCount()):
            row_vals: list[str] = []
            for c_i in range(6):
                it = self.tbl_b_pos_plan.item(r_i, c_i)
                row_vals.append(it.text().strip() if it else "")
            rows.append(row_vals)
        return rows

    def _add_pos_row(self) -> None:
        r = self.tbl_b_pos_plan.rowCount()
        self.tbl_b_pos_plan.insertRow(r)
        defaults = [f"{r + 1} Taksit", "30", "0.00", "0.00", "0.00", ""]
        for c_i, val in enumerate(defaults):
            it = QtWidgets.QTableWidgetItem(val)
            if c_i in (1, 2, 3, 4):
                it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
            self.tbl_b_pos_plan.setItem(r, c_i, it)

    def _delete_pos_row(self) -> None:
        r = self.tbl_b_pos_plan.currentRow()
        if r >= 0:
            self.tbl_b_pos_plan.removeRow(r)

    def _on_banka_card_selected(self) -> None:
        r = self.tbl_bankalar.currentRow()
        if r < 0:
            return
        bid = self.tbl_bankalar.item(r, 0).data(QtCore.Qt.UserRole)
        self.secili_banka_id = int(bid)
        kod = self.tbl_bankalar.item(r, 0).text()
        self.txt_b_kod.setText(kod)
        self.txt_b_ad.setText(self.tbl_bankalar.item(r, 1).text())
        self.txt_b_sube.setText(self.tbl_bankalar.item(r, 2).text())
        self.txt_b_hesap.setText(self.tbl_bankalar.item(r, 3).text())
        self.txt_b_iban.setText(self.tbl_bankalar.item(r, 4).text())
        self.txt_b_muh.setText(self.tbl_bankalar.item(r, 5).text())

        from zirvepardus.ui.zirve_finansman_dialogs import _load_kv_json

        kk_map = _load_kv_json(self.repo, f"zirve_banka_kk_{self.firma_id}", {})
        kk = kk_map.get(kod.upper(), {}) if isinstance(kk_map, dict) else {}
        if kk:
            self.txt_b_pos_terminal.setText(str(kk.get("pos_terminal") or ""))
            self.spn_b_pos_komisyon.setValue(float(kk.get("pos_komisyon") or 0.0))
            self.txt_b_komisyon_muh.setText(str(kk.get("komisyon_muh") or "780.01"))
            self.txt_b_promosyon_muh.setText(str(kk.get("promosyon_muh") or "760.01"))
            self.txt_b_hizmet_muh.setText(str(kk.get("hizmet_muh") or "770.01"))
            rows = kk.get("pos_rows")
            if isinstance(rows, list) and rows:
                self._populate_pos_table(rows)

    def _clear_banka_form(self) -> None:
        self.secili_banka_id = None
        sayi = len(self.repo.list_bankalar(self.firma_id)) + 1
        self.txt_b_kod.setText(f"B{sayi:02d}")
        self.txt_b_ad.clear()
        self.txt_b_sube.setText("MERKEZ ŞUBE")
        self.txt_b_hesap.clear()
        self.txt_b_iban.clear()
        self.txt_b_muh.setText(f"102.{sayi:02d}")
        self.txt_b_pos_terminal.clear()
        self.spn_b_pos_komisyon.setValue(0.0)
        self.txt_b_komisyon_muh.setText("780.01")
        self.txt_b_promosyon_muh.setText("760.01")
        self.txt_b_hizmet_muh.setText("770.01")
        self._populate_pos_table(self._default_pos_rows())
        self.txt_b_ad.setFocus()

    def open_new_banka_dialog(self) -> None:
        self._clear_banka_form()
        self._banka_dlg.set_mode("NEW")
        self._banka_dlg.exec_()

    def open_inspect_banka_dialog(self) -> None:
        if not self.secili_banka_id:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.information(self, "Bilgi", "Lütfen incelemek istediğiniz banka hesabını seçiniz.")
            return
        self._on_banka_card_selected()
        self._banka_dlg.set_mode("INSPECT")
        self._banka_dlg.exec_()

    def open_edit_banka_dialog(self) -> None:
        if not self.secili_banka_id:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.information(self, "Bilgi", "Lütfen değiştirmek istediğiniz banka hesabını seçiniz.")
            return
        self._on_banka_card_selected()
        self._banka_dlg.set_mode("EDIT")
        self._banka_dlg.exec_()

    def save_banka_karti(self) -> bool:
        kod = self.txt_b_kod.text().strip().upper()
        ad = self.txt_b_ad.text().strip()
        sube = self.txt_b_sube.text().strip()
        hesap = self.txt_b_hesap.text().strip()
        iban = self.txt_b_iban.text().strip()
        muh = self.txt_b_muh.text().strip() or "102.01"

        if not kod or not ad:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Eksik Bilgi", "Lütfen Banka Kodu ve Banka Adı alanlarını doldurunuz.")
            return False

        try:
            self.repo.upsert_banka(self.firma_id, kod, ad, sube, hesap, iban, muh)
            from zirvepardus.ui.zirve_finansman_dialogs import _load_kv_json, _save_kv_json

            kk_map = _load_kv_json(self.repo, f"zirve_banka_kk_{self.firma_id}", {})
            if not isinstance(kk_map, dict):
                kk_map = {}
            kk_map[kod] = {
                "pos_terminal": self.txt_b_pos_terminal.text().strip(),
                "pos_komisyon": float(self.spn_b_pos_komisyon.value()),
                "komisyon_muh": self.txt_b_komisyon_muh.text().strip(),
                "promosyon_muh": self.txt_b_promosyon_muh.text().strip(),
                "hizmet_muh": self.txt_b_hizmet_muh.text().strip(),
                "pos_rows": self._collect_pos_rows(),
            }
            _save_kv_json(self.repo, f"zirve_banka_kk_{self.firma_id}", kk_map)
            self.refresh_all()
            self.veri_degisti.emit()
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.information(self, "Banka Kartı", "Banka hesabı başarıyla kaydedildi.")
            return True
        except Exception as exc:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Banka Kartı Hatası", str(exc))
            return False

    def delete_banka_karti(self) -> None:
        if not self.secili_banka_id:
            return
        if QtWidgets.QApplication.platformName() == "offscreen":
            onay = True
        else:
            onay = (
                QtWidgets.QMessageBox.question(
                    self,
                    "Hesabı Sil",
                    "Seçili banka hesabı silinecektir. Onaylıyor musunuz?",
                    QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No,
                )
                == QtWidgets.QMessageBox.Yes
            )
        if onay:
            try:
                self.repo.delete_banka(self.secili_banka_id)
                self._clear_banka_form()
                self.refresh_all()
                self.veri_degisti.emit()
            except Exception as exc:
                if QtWidgets.QApplication.platformName() != "offscreen":
                    QtWidgets.QMessageBox.warning(self, "Banka Silinemez", str(exc))

    def add_bank_dialog(self) -> None:
        self.tabs.setCurrentIndex(1)
        self._clear_banka_form()

    def print_banka_ekstresi(self) -> None:
        firma = self.repo.get_firma(self.firma_id) or {}
        banka_id = self.cmb_filtre_banka.currentData()
        d_bas = self.dt_banka_baslangic.date().toString("yyyy-MM-dd")
        d_bit = self.dt_banka_bitis.date().toString("yyyy-MM-dd")

        res = self.repo.get_banka_ekstre(self.firma_id, banka_id, d_bas, d_bit)
        banka_adi = self.cmb_filtre_banka.currentText()

        trs = [
            f"<tr><td>{r['tarih']}</td><td>{r['dekont_no']}</td><td>{r.get('banka_adi', '')}</td>"
            f"<td>{r['islem_turu']}</td><td>{r['cari_unvan'] + ' - ' + r['aciklama'] if r.get('cari_unvan') else r['aciklama']}</td>"
            f"<td class='num'>{fmt_money(r['giris']) if r['giris'] > 0 else '-'}</td>"
            f"<td class='num'>{fmt_money(r['cikis']) if r['cikis'] > 0 else '-'}</td>"
            f"<td class='num'><b>{fmt_money(r['bakiye'])}</b></td></tr>"
            for r in res["hareketler"]
        ]

        govde = f"""
        <div style="background:#F1F5F9; border:1px solid #CBD5E1; border-radius:6px; padding:10px 14px; margin-bottom:14px;">
            <table style="width:100%; border:none; margin:0;">
                <tr>
                    <td style="border:none;"><b>Banka Hesabı:</b> {banka_adi}</td>
                    <td style="border:none;"><b>Dönem:</b> {d_bas} — {d_bit}</td>
                    <td style="border:none; text-align:right;"><b>Rapor Tarihi:</b> {date.today()}</td>
                </tr>
            </table>
        </div>

        <table style="margin-bottom: 16px;">
            <thead>
                <tr style="background:#E2E8F0;">
                    <th>Önceki Dönem Devir Bakiyesi</th>
                    <th>Dönem Yatan / Tahsilat Toplamı (+)</th>
                    <th>Dönem Çekilen / Ödeme Toplamı (-)</th>
                    <th>Kapanış / Güncel Banka Bakiyesi</th>
                </tr>
            </thead>
            <tbody>
                <tr>
                    <td class="num">₺ {fmt_money(res['devir_bakiye'])}</td>
                    <td class="num" style="color:#15803D;"><b>₺ {fmt_money(res['toplam_giris'])}</b></td>
                    <td class="num" style="color:#B91C1C;"><b>₺ {fmt_money(res['toplam_cikis'])}</b></td>
                    <td class="num" style="font-size:13px; color:#1E40AF;"><b>₺ {fmt_money(res['kapanis_bakiye'])}</b></td>
                </tr>
            </tbody>
        </table>

        <table>
            <thead>
                <tr>
                    <th>Tarih</th><th>Dekont No</th><th>Banka</th><th>İşlem Türü</th><th>Açıklama / Muhatap</th>
                    <th>Yatan (Giriş)</th><th>Çekilen (Çıkış)</th><th>Hesap Bakiyesi</th>
                </tr>
            </thead>
            <tbody>{''.join(trs) if trs else '<tr><td colspan=\"8\" style=\"text-align:center; padding:16px;\">Seçili dönemde banka hareketi bulunamadı.</td></tr>'}</tbody>
        </table>

        <table style="width:100%; margin-top:40px; border:none;">
            <tr>
                <td style="width:50%; text-align:center; border:none;">
                    <b>Banka / Muhasebe Sorumlusu</b><br><br><br>
                    ............................................................<br>
                    Kaşe / İmza
                </td>
                <td style="width:50%; text-align:center; border:none;">
                    <b>Şirket Yetkilisi</b><br><br><br>
                    ............................................................<br>
                    İmza
                </td>
            </tr>
        </table>
        """

        html = build_report_html(firma, "RESMİ BANKA HESAP EKSTRESİ DÖKÜMÜ", f"Banka: {banka_adi} | Dönem: {d_bas} - {d_bit}", govde)
        HtmlReportDialog("Resmi Banka Ekstresi", html, f"banka_ekstresi_{date.today()}.pdf", parent=self).exec_()

    def _on_hareket_context_menu(self, pos: QtCore.QPoint) -> QtWidgets.QMenu:
        row = self.table.rowAt(pos.y())
        if row >= 0:
            self.table.selectRow(row)
        menu = QtWidgets.QMenu(self)

        act_print = menu.addAction("🖨️ Banka Hesap Ekstresi Yazdır / PDF [F8]")
        act_print.triggered.connect(self.print_banka_ekstresi)

        menu.addSeparator()
        act_gelen = menu.addAction("➕ Gelen Havale / EFT Girişi (Hesaba Giriş)")
        act_gelen.triggered.connect(lambda: (self.cmb_yon.setCurrentIndex(0), self.spn_tutar.setFocus()))

        act_giden = menu.addAction("➖ Gönderilen Havale / EFT Girişi (Hesaptan Çıkış)")
        act_giden.triggered.connect(lambda: (self.cmb_yon.setCurrentIndex(1), self.spn_tutar.setFocus()))

        menu.addSeparator()
        act_csv = menu.addAction("📊 Banka Hareketlerini CSV / Excel'e Aktar")
        act_csv.triggered.connect(lambda: export_table_to_csv(self, self.table, "banka_hareketleri.csv"))

        menu.addSeparator()
        act_sil = menu.addAction("🗑️ Seçili Banka Dekontunu Sil [Del]")
        act_sil.triggered.connect(self.delete_secili_hareket)

        if QtWidgets.QApplication.platformName() != "offscreen":
            menu.exec_(self.table.viewport().mapToGlobal(pos))
        return menu

    def _on_banka_card_context_menu(self, pos: QtCore.QPoint) -> QtWidgets.QMenu:
        row = self.tbl_bankalar.rowAt(pos.y())
        if row >= 0:
            self.tbl_bankalar.selectRow(row)
        menu = QtWidgets.QMenu(self)

        act_inspect = menu.addAction("👁 Banka Hesabını İncele (Çift Tık)")
        act_inspect.triggered.connect(self.open_inspect_banka_dialog)

        act_edit = menu.addAction("✏️ Banka Hesabını Değiştir")
        act_edit.triggered.connect(self.open_edit_banka_dialog)

        act_hareket = menu.addAction("🔍 Banka Hareketlerine Git")
        act_hareket.triggered.connect(lambda: self.tabs.setCurrentIndex(0))

        menu.addSeparator()
        act_yeni = menu.addAction("➕ Yeni Banka Hesabı Tanımla")
        act_yeni.triggered.connect(self.open_new_banka_dialog)

        menu.addSeparator()
        act_csv = menu.addAction("📊 Banka Listesini CSV / Excel'e Aktar")
        act_csv.triggered.connect(lambda: export_table_to_csv(self, self.tbl_bankalar, "banka_hesaplari_listesi.csv"))

        if QtWidgets.QApplication.platformName() != "offscreen":
            menu.exec_(self.tbl_bankalar.viewport().mapToGlobal(pos))
        return menu


from zirvepardus.ui.cek_senet import CekSenetModuleWidget


class GelirGiderWidget(QtWidgets.QWidget):
    """Ön muhasebe hızlı işletme masrafı ve ek gelir giriş modülü."""

    veri_degisti = QtCore.pyqtSignal()

    def __init__(
        self, repo: Repository, firma_id: int, close_cb, parent: QtWidgets.QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.close_cb = close_cb
        self._editing_gg_id: int | None = None
        self._view_mode: str = "NEW"  # "NEW", "INSPECT", "EDIT"

        vbox = QtWidgets.QVBoxLayout(self)
        vbox.setContentsMargins(6, 6, 6, 4)

        # İnceleme / Değiştirme Modu Bilgi Çubuğu
        self.mode_banner = QtWidgets.QFrame()
        self.mode_banner.setVisible(False)
        mb_lay = QtWidgets.QHBoxLayout(self.mode_banner)
        mb_lay.setContentsMargins(10, 4, 10, 4)
        mb_lay.setSpacing(8)
        self.lbl_mode_banner = QtWidgets.QLabel("")
        self.lbl_mode_banner.setStyleSheet("font-weight: bold; border: none;")
        mb_lay.addWidget(self.lbl_mode_banner, 1)

        self.btn_switch_edit = QtWidgets.QPushButton("✏️ Değiştir Moduna Geç")
        self.btn_switch_edit.setObjectName("PrimaryBtn")
        self.btn_switch_edit.clicked.connect(lambda: self._set_mode("EDIT"))
        mb_lay.addWidget(self.btn_switch_edit)

        self.btn_switch_inspect = QtWidgets.QPushButton("👁 İnceleme Moduna Dön")
        self.btn_switch_inspect.clicked.connect(lambda: self._set_mode("INSPECT"))
        mb_lay.addWidget(self.btn_switch_inspect)

        self.btn_cancel_mode = QtWidgets.QPushButton("🆕 Yeni Fiş")
        self.btn_cancel_mode.clicked.connect(self.reset_form)
        mb_lay.addWidget(self.btn_cancel_mode)
        vbox.addWidget(self.mode_banner)

        self.grp_giris = QtWidgets.QGroupBox("Hızlı Gelir / Gider (Masraf Fişi) Girişi — Otomatik Muhasebe / İşletme Entegrasyonlu")
        gl = QtWidgets.QGridLayout(self.grp_giris)

        self.cmb_tur = QtWidgets.QComboBox()
        self.cmb_tur.addItem("İşletme Gideri / Masraf (-)", "GIDER")
        self.cmb_tur.addItem("Ek İşletme Geliri (+)", "GELIR")
        self.dt_tarih = QtWidgets.QDateEdit(QtCore.QDate.currentDate())
        self.dt_tarih.setCalendarPopup(True)
        self.dt_tarih.setDisplayFormat("yyyy-MM-dd")
        self.txt_belge = QtWidgets.QLineEdit("MSR-001")
        self.cmb_kategori = QtWidgets.QComboBox()
        self.cmb_kategori.setEditable(True)
        self.cmb_kategori.addItems(
            [
                "Elektrik / Su / Doğalgaz Faturası",
                "Telefon ve İnternet Gideri",
                "Personel Yemek ve Ulaşım Gideri",
                "Ofis Kırtasiye ve Bakım Gideri",
                "İşyeri Kira Ödemesi",
                "Akaryakıt ve Nakliye Gideri",
            ]
        )
        self.cmb_odeme = QtWidgets.QComboBox()
        self.cmb_odeme.addItems(["KASA", "BANKA"])
        self.txt_muh = QtWidgets.QLineEdit("770.20")
        self.txt_muh.setMinimumWidth(95)
        self.txt_muh.setClearButtonEnabled(True)
        self.cmb_kdv = QtWidgets.QComboBox()
        for o in KDV_ORANLARI:
            self.cmb_kdv.addItem(f"%{o} KDV", float(o))
        self.cmb_kdv.setCurrentIndex(3)
        self.spn_matrah = QtWidgets.QDoubleSpinBox()
        self.spn_matrah.setRange(0.0, 99_999_999.0)
        self.spn_matrah.setDecimals(2)
        self.spn_matrah.setGroupSeparatorShown(True)
        self.spn_matrah.setSuffix(" ₺")
        self.txt_ack = QtWidgets.QLineEdit()
        self.txt_ack.setPlaceholderText("Fiş / masraf detayı...")
        self.txt_ack.setClearButtonEnabled(True)

        self.btn_kaydet = QtWidgets.QPushButton("Gelir/Gider Kaydet [F2]")
        self.btn_kaydet.setObjectName("PrimaryBtn")
        self.btn_kaydet.clicked.connect(self.save_item)

        self.lbl_canli_toplam = QtWidgets.QLabel("🧮 Matrah: 0,00 ₺ + KDV: 0,00 ₺ = Genel Toplam: 0,00 ₺")
        self.lbl_canli_toplam.setStyleSheet(
            "background: #F0F6FC; border: 1px solid #B6D0E8; border-radius: 3px; "
            "padding: 4px 10px; font-weight: bold; color: #1E3A8A; font-size: 11px;"
        )

        def _update_canli_toplam() -> None:
            m = self.spn_matrah.value()
            o = float(self.cmb_kdv.currentData() or 0.0)
            kv = round(m * o / 100.0, 2)
            tot = round(m + kv, 2)
            self.lbl_canli_toplam.setText(
                f"🧮 Matrah: {fmt_money(m)} ₺ + KDV (%{o:.0f}): {fmt_money(kv)} ₺ = Genel Toplam: {fmt_money(tot)} ₺"
            )

        self.spn_matrah.valueChanged.connect(lambda *_: _update_canli_toplam())
        self.cmb_kdv.currentIndexChanged.connect(lambda *_: _update_canli_toplam())

        gl.addWidget(QtWidgets.QLabel("Tür:"), 0, 0)
        gl.addWidget(self.cmb_tur, 0, 1)
        gl.addWidget(QtWidgets.QLabel("Tarih:"), 0, 2)
        gl.addWidget(self.dt_tarih, 0, 3)
        gl.addWidget(QtWidgets.QLabel("Belge No:"), 0, 4)
        gl.addWidget(self.txt_belge, 0, 5)

        gl.addWidget(QtWidgets.QLabel("Masraf/Gelir Kalemi:"), 1, 0)
        gl.addWidget(self.cmb_kategori, 1, 1, 1, 2)
        gl.addWidget(QtWidgets.QLabel("Ödeme Yeri:"), 1, 3)
        gl.addWidget(self.cmb_odeme, 1, 4)
        gl.addWidget(QtWidgets.QLabel("Muh. Kodu:"), 1, 5)
        gl.addWidget(attach_hesap_picker(self.txt_muh, self.repo, self.firma_id, self), 1, 6)

        gl.addWidget(QtWidgets.QLabel("KDV Hariç Tutar:"), 2, 0)
        gl.addWidget(self.spn_matrah, 2, 1)
        gl.addWidget(QtWidgets.QLabel("KDV Oranı:"), 2, 2)
        gl.addWidget(self.cmb_kdv, 2, 3)
        gl.addWidget(QtWidgets.QLabel("Açıklama:"), 2, 4)
        gl.addWidget(self.txt_ack, 2, 5)
        gl.addWidget(self.btn_kaydet, 2, 6)
        gl.addWidget(self.lbl_canli_toplam, 3, 0, 1, 7)
        vbox.addWidget(self.grp_giris)

        # Filtre Şeridi + İncele / Değiştir / Sil
        f_bar = QtWidgets.QHBoxLayout()
        f_bar.setSpacing(6)
        f_bar.addWidget(QtWidgets.QLabel("🔎 Filtre:"))
        self.cmb_filtre_tur = QtWidgets.QComboBox()
        self.cmb_filtre_tur.addItem("★ Tümü", "")
        self.cmb_filtre_tur.addItem("İşletme Gideri (-)", "GIDER")
        self.cmb_filtre_tur.addItem("Ek İşletme Geliri (+)", "GELIR")
        self.cmb_filtre_tur.currentIndexChanged.connect(self.refresh_all)
        f_bar.addWidget(self.cmb_filtre_tur)

        self.txt_filtre_ara = QtWidgets.QLineEdit()
        self.txt_filtre_ara.setPlaceholderText("Belge no, kategori veya ödeme yeri ara...")
        self.txt_filtre_ara.textChanged.connect(self.refresh_all)
        f_bar.addWidget(self.txt_filtre_ara, 1)

        btn_incele = QtWidgets.QPushButton("👁 İncele [F4]")
        btn_incele.clicked.connect(self.inspect_selected_item)
        f_bar.addWidget(btn_incele)

        btn_gg_rapor = QtWidgets.QPushButton("📊 Raporlar")
        btn_gg_rapor.clicked.connect(
            lambda: __import__("zirvepardus.ui.raporlar", fromlist=["ModulRaporlarDialog"]).ModulRaporlarDialog(self.repo, self.firma_id, "gelir_gider", self).exec_()
        )
        f_bar.addWidget(btn_gg_rapor)

        btn_degistir = QtWidgets.QPushButton("✏️ Değiştir")
        btn_degistir.setObjectName("PrimaryBtn")
        btn_degistir.clicked.connect(self.edit_selected_item)
        f_bar.addWidget(btn_degistir)

        btn_sil = QtWidgets.QPushButton("🗑 Sil")
        btn_sil.setObjectName("DangerBtn")
        btn_sil.clicked.connect(self.delete_selected_item)
        f_bar.addWidget(btn_sil)

        btn_yeni = QtWidgets.QPushButton("🆕 Yeni Fiş")
        btn_yeni.clicked.connect(self.reset_form)
        f_bar.addWidget(btn_yeni)

        vbox.addLayout(f_bar)

        self.table = QtWidgets.QTableWidget(0, 8)
        self.table.setHorizontalHeaderLabels(
            ["Tarih", "Belge No", "Tür", "Kategori", "Ödeme Yeri", "Matrah", "KDV", "Toplam Tutar"]
        )
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(3, QtWidgets.QHeaderView.Stretch)
        for col_idx, col_w in [(0, 95), (1, 100), (2, 70), (4, 95), (5, 105), (6, 90), (7, 115)]:
            self.table.setColumnWidth(col_idx, col_w)
        self.table.setContextMenuPolicy(QtCore.Qt.ContextMenuPolicy.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self._on_table_context_menu)
        self.table.doubleClicked.connect(lambda *_: self.inspect_selected_item())
        vbox.addWidget(self.table, 1)

        self.lbl_ozet = QtWidgets.QLabel("Toplam 0 Fiş | Gelir: 0,00 TL | Gider: 0,00 TL")
        self.lbl_ozet.setStyleSheet(
            "background:#F0F6FC; border:1px solid #B6D0E8; border-radius:3px; padding:5px 10px; "
            "font-weight:bold; color:#1E3A8A; font-size:11.5px;"
        )
        vbox.addWidget(self.lbl_ozet)

        vbox.addWidget(
            FunctionKeyBar(
                self,
                [
                    ("F2", "Kaydet", self.save_item),
                    ("F4", "İncele", self.inspect_selected_item),
                    ("F5", "Yenile", self.refresh_all),
                    ("Esc", "Modülü Kapat", self.close_cb),
                ],
            )
        )
        QtWidgets.QShortcut(QtGui.QKeySequence("F4"), self, activated=self.inspect_selected_item)
        from zirvepardus.ui.erp_adapter import attach_erp_strip
        attach_erp_strip(
            self,
            vbox,
            "gelir_gider",
            on_new=self.reset_form,
            on_save=self.save_item,
            on_guide=self.inspect_selected_item,
            f9_actions=[
                ("Masraf / Gelir Kaydet", self.save_item),
                ("Seçili Fişi İncele", self.inspect_selected_item),
                ("Yeni Fiş", self.reset_form),
            ],
            show_evrak_seri=True,
        )
        from zirvepardus.ui.erp_adapter import get_active_erp_profile
        if get_active_erp_profile(parent) == "KLASIK":
            from zirvepardus.ui.zirve_classic_theme import apply_zirve_classic_to_widget, zirve_metal_btn

            z_top = QtWidgets.QHBoxLayout()
            z_top.setSpacing(6)
            self.zb_gg_yeni = zirve_metal_btn("Yeni Gider / Gelir (F3)", min_h=24)
            self.zb_gg_duzelt = zirve_metal_btn("Düzelt (F4)", min_h=24)
            self.zb_gg_sil = zirve_metal_btn("Sil (Ctrl+Del)", min_h=24)
            self.zb_gg_rapor = zirve_metal_btn("Raporlar (F5)", min_h=24)
            self.zb_gg_kapat = zirve_metal_btn("Kapat (Esc)", text_color="#8B0000", min_h=24)
            self.zb_gg_yeni.clicked.connect(self.reset_form)
            self.zb_gg_duzelt.clicked.connect(self.edit_selected_item)
            self.zb_gg_sil.clicked.connect(self.delete_selected_item)
            self.zb_gg_rapor.clicked.connect(
                lambda: __import__("zirvepardus.ui.raporlar", fromlist=["ModulRaporlarDialog"]).ModulRaporlarDialog(self.repo, self.firma_id, "gelir_gider", self).exec_()
            )
            self.zb_gg_kapat.clicked.connect(self.close_cb)
            for zb in (self.zb_gg_yeni, self.zb_gg_duzelt, self.zb_gg_sil, self.zb_gg_rapor, self.zb_gg_kapat):
                z_top.addWidget(zb, 1)
            vbox.insertLayout(0, z_top)
            apply_zirve_classic_to_widget(self, primary_table=self.table)
        self.refresh_all()

    def _set_mode(self, mode: str) -> None:
        self._view_mode = mode
        is_inspect = mode == "INSPECT"
        is_edit = mode == "EDIT"

        self.cmb_tur.setEnabled(not is_inspect)
        self.dt_tarih.setReadOnly(is_inspect)
        self.txt_belge.setReadOnly(is_inspect)
        self.cmb_kategori.setEnabled(not is_inspect)
        self.cmb_odeme.setEnabled(not is_inspect)
        self.txt_muh.setReadOnly(is_inspect)
        self.cmb_kdv.setEnabled(not is_inspect)
        self.spn_matrah.setReadOnly(is_inspect)
        self.txt_ack.setReadOnly(is_inspect)
        self.btn_kaydet.setEnabled(not is_inspect)

        if mode == "NEW":
            self.mode_banner.setVisible(False)
            self.grp_giris.setTitle("Hızlı Gelir / Gider (Masraf Fişi) Girişi — Otomatik Muhasebe / İşletme Entegrasyonlu")
            self.btn_kaydet.setText("Gelir/Gider Kaydet [F2]")
        elif is_inspect:
            self.mode_banner.setVisible(True)
            self.mode_banner.setStyleSheet(
                "QFrame { background: #E0F2FE; border: 1px solid #0284C7; border-radius: 3px; }"
            )
            self.lbl_mode_banner.setText(
                f"👁 İNCELEME MODU (Salt Okunur) — Belge No: {self.txt_belge.text()} | Değişiklik için 'Değiştir Moduna Geç'e tıklayın."
            )
            self.lbl_mode_banner.setStyleSheet("font-weight: bold; color: #0369A1; border: none;")
            self.btn_switch_edit.setVisible(True)
            self.btn_switch_inspect.setVisible(False)
            self.grp_giris.setTitle("Gelir / Gider Fişi [İNCELEME MODU - Salt Okunur]")
            self.btn_kaydet.setText("Gelir/Gider Kaydet [F2]")
        elif is_edit:
            self.mode_banner.setVisible(True)
            self.mode_banner.setStyleSheet(
                "QFrame { background: #FEF3C7; border: 1px solid #D97706; border-radius: 3px; }"
            )
            self.lbl_mode_banner.setText(
                f"✏️ DEĞİŞTİRME MODU — Belge No: {self.txt_belge.text()} | Düzenlemeyi tamamlayınca 'Değişiklikleri Kaydet [F2]'ye basın."
            )
            self.lbl_mode_banner.setStyleSheet("font-weight: bold; color: #92400E; border: none;")
            self.btn_switch_edit.setVisible(False)
            self.btn_switch_inspect.setVisible(True)
            self.grp_giris.setTitle("Gelir / Gider Fişi [DEĞİŞTİRME MODU]")
            self.btn_kaydet.setText("Değişiklikleri Kaydet [F2]")

    def reset_form(self) -> None:
        self._editing_gg_id = None
        self._set_mode("NEW")
        self.dt_tarih.setDate(QtCore.QDate.currentDate())
        self.txt_belge.setText("MSR-001")
        self.spn_matrah.setValue(0.0)
        self.txt_ack.clear()

    def _selected_gg_row(self) -> dict[str, Any] | None:
        r = self.table.currentRow()
        if r < 0 or not self.table.item(r, 0):
            return None
        data = self.table.item(r, 0).data(QtCore.Qt.UserRole)
        return data if isinstance(data, dict) else None

    def load_item(self, rec: dict[str, Any], mode: str = "INSPECT") -> None:
        self._editing_gg_id = int(rec["id"])
        self._set_mode("EDIT")

        idx_tur = self.cmb_tur.findData(rec.get("tur"))
        if idx_tur >= 0:
            self.cmb_tur.setCurrentIndex(idx_tur)
        qd = QtCore.QDate.fromString(str(rec.get("tarih") or ""), "yyyy-MM-dd")
        if qd.isValid():
            self.dt_tarih.setDate(qd)
        self.txt_belge.setText(str(rec.get("belge_no") or ""))
        self.cmb_kategori.setCurrentText(str(rec.get("kategori") or ""))
        idx_odeme = self.cmb_odeme.findText(str(rec.get("odeme_yeri") or "KASA"))
        if idx_odeme >= 0:
            self.cmb_odeme.setCurrentIndex(idx_odeme)
        self.txt_muh.setText(str(rec.get("muhasebe_kodu") or "770.20"))
        kdv_val = float(rec.get("kdv_orani") or 20.0)
        for i in range(self.cmb_kdv.count()):
            if abs(float(self.cmb_kdv.itemData(i) or 0.0) - kdv_val) < 0.01:
                self.cmb_kdv.setCurrentIndex(i)
                break
        self.spn_matrah.setValue(float(rec.get("matrah") or 0.0))
        self.txt_ack.setText(str(rec.get("aciklama") or ""))
        self._set_mode(mode)

    def inspect_selected_item(self) -> None:
        rec = self._selected_gg_row()
        if not rec:
            QtWidgets.QMessageBox.information(self, "Seçim Yok", "İncelemek için listeden bir fiş seçin.")
            return
        self.load_item(rec, mode="INSPECT")

    def edit_selected_item(self) -> None:
        rec = self._selected_gg_row()
        if not rec:
            QtWidgets.QMessageBox.information(self, "Seçim Yok", "Değiştirmek için listeden bir fiş seçin.")
            return
        self.load_item(rec, mode="EDIT")

    def delete_selected_item(self) -> None:
        rec = self._selected_gg_row()
        if not rec:
            QtWidgets.QMessageBox.information(self, "Seçim Yok", "Silmek için listeden bir fiş seçin.")
            return
        belge_no = rec.get("belge_no") or rec["id"]
        if (
            QtWidgets.QMessageBox.question(
                self,
                "Fiş Sil",
                f"'{belge_no}' numaralı gelir/gider fişini silmek istediğinize emin misiniz?",
            )
            != QtWidgets.QMessageBox.Yes
        ):
            return
        try:
            self.repo.delete_gelir_gider(int(rec["id"]))
            if self._editing_gg_id == int(rec["id"]):
                self.reset_form()
            self.refresh_all()
            self.veri_degisti.emit()
        except Exception as exc:
            QtWidgets.QMessageBox.warning(self, "Silme Hatası", str(exc))

    def refresh_all(self) -> None:
        rows = self.repo.list_gelir_gider(self.firma_id)
        tur_f = self.cmb_filtre_tur.currentData() if hasattr(self, "cmb_filtre_tur") else ""
        ara_f = self.txt_filtre_ara.text().strip().lower() if hasattr(self, "txt_filtre_ara") else ""

        filtered = []
        tot_gelir = 0.0
        tot_gider = 0.0
        for r in rows:
            if tur_f and r["tur"] != tur_f:
                continue
            if ara_f:
                hay = f"{r['belge_no']} {r['kategori']} {r['odeme_yeri']} {r.get('aciklama', '')}".lower()
                if ara_f not in hay:
                    continue
            filtered.append(r)
            if r["tur"] == "GELIR":
                tot_gelir += float(r["toplam_tutar"])
            else:
                tot_gider += float(r["toplam_tutar"])

        self.table.setRowCount(len(filtered))
        for i, r in enumerate(filtered):
            vals = [
                r["tarih"],
                r["belge_no"],
                r["tur"],
                r["kategori"],
                r["odeme_yeri"],
                fmt_money(r["matrah"]),
                fmt_money(r["kdv_tutari"]),
                fmt_money(r["toplam_tutar"]),
            ]
            for c_i, val in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(val)
                if c_i == 0:
                    it.setData(QtCore.Qt.UserRole, dict(r))
                if c_i >= 5:
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                self.table.setItem(i, c_i, it)

        if hasattr(self, "lbl_ozet"):
            net = tot_gelir - tot_gider
            self.lbl_ozet.setText(
                f"Gösterilen: {len(filtered)} Fiş | Toplam Gelir (+): {fmt_money(tot_gelir)} TL | "
                f"Toplam Gider (-): {fmt_money(tot_gider)} TL | Net Fark: {fmt_money(net)} TL"
            )

    def save_item(self) -> None:
        if getattr(self, "_view_mode", "NEW") == "INSPECT":
            QtWidgets.QMessageBox.information(
                self,
                "İnceleme Modu",
                "Fiş şu anda salt okunur İnceleme Modunda.\nDeğişiklik yapmak için üstteki 'Değiştir Moduna Geç' butonunu kullanın.",
            )
            return

        try:
            is_update = getattr(self, "_editing_gg_id", None) is not None
            if is_update:
                self.repo.update_gelir_gider(
                    gg_id=int(self._editing_gg_id),
                    firma_id=self.firma_id,
                    tarih=self.dt_tarih.date().toString("yyyy-MM-dd"),
                    belge_no=self.txt_belge.text(),
                    tur=self.cmb_tur.currentData(),
                    kategori=self.cmb_kategori.currentText(),
                    aciklama=self.txt_ack.text(),
                    odeme_yeri=self.cmb_odeme.currentText(),
                    muhasebe_kodu=self.txt_muh.text(),
                    kdv_orani=float(self.cmb_kdv.currentData()),
                    matrah=self.spn_matrah.value(),
                    entegre_et=True,
                )
            else:
                self.repo.save_gelir_gider(
                    firma_id=self.firma_id,
                    tarih=self.dt_tarih.date().toString("yyyy-MM-dd"),
                    belge_no=self.txt_belge.text(),
                    tur=self.cmb_tur.currentData(),
                    kategori=self.cmb_kategori.currentText(),
                    aciklama=self.txt_ack.text(),
                    odeme_yeri=self.cmb_odeme.currentText(),
                    muhasebe_kodu=self.txt_muh.text(),
                    kdv_orani=float(self.cmb_kdv.currentData()),
                    matrah=self.spn_matrah.value(),
                    entegre_et=True,
                )
            self.reset_form()
            self.refresh_all()
            self.veri_degisti.emit()
        except Exception as exc:
            QtWidgets.QMessageBox.warning(self, "Hata", str(exc))

    def _on_table_context_menu(self, pos: QtCore.QPoint) -> QtWidgets.QMenu:
        row = self.table.rowAt(pos.y())
        if row >= 0:
            self.table.selectRow(row)
        menu = QtWidgets.QMenu(self)

        act_inspect = menu.addAction("👁 Fişi İncele (Salt Okunur) [F4 / Çift Tık]")
        act_inspect.triggered.connect(self.inspect_selected_item)

        act_edit = menu.addAction("✏️ Fişi Değiştir (Düzenle)")
        act_edit.triggered.connect(self.edit_selected_item)

        menu.addSeparator()
        act_save = menu.addAction("💾 Fişi Kaydet [F2]")
        act_save.triggered.connect(self.save_item)

        act_csv = menu.addAction("📊 Listeyi CSV / Excel'e Aktar")
        act_csv.triggered.connect(lambda: export_table_to_csv(self, self.table, "gelir_gider_listesi.csv"))

        menu.addSeparator()
        act_sil = menu.addAction("🗑 Seçili Fişi Sil")
        act_sil.triggered.connect(self.delete_selected_item)

        if QtWidgets.QApplication.platformName() != "offscreen":
            menu.exec_(self.table.viewport().mapToGlobal(pos))
        return menu

