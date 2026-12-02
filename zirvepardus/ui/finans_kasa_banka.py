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
        form_group: QtWidgets.QGroupBox,
        on_save_cb: Callable[[], bool],
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._title_prefix = title_prefix
        self._form_group = form_group
        self._on_save_cb = on_save_cb
        self._mode = "NEW"
        self.setModal(True)
        self.resize(480, 340)

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(8)

        from zirvepardus.ui.erp_adapter import attach_erp_dialog_header, get_active_erp_profile

        self._profil = get_active_erp_profile(parent)
        is_banka = "Banka" in title_prefix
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
        root.addWidget(self.lbl_mode)
        root.addWidget(self._form_group, 1)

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
        self.btn_save.setVisible(not ro)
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

        vbox = QtWidgets.QVBoxLayout(self)
        vbox.setContentsMargins(6, 6, 6, 4)
        vbox.setSpacing(6)

        # 1. Mini Finansal KPI Kartları (Nakit Kasa Özeti)
        kpi_row = QtWidgets.QHBoxLayout()
        kpi_row.setSpacing(8)

        self.kpi_mevcut = ZirveFinansMiniKpi("TOPLAM KASA MEVCUDU", "💰", "#ECFDF5", "#A7F3D0", "#065F46")
        self.kpi_tahsilat = ZirveFinansMiniKpi("DÖNEM TAHSİLAT (+)", "🟢", "#EFF6FF", "#BFDBFE", "#1E40AF")
        self.kpi_tediye = ZirveFinansMiniKpi("DÖNEM TEDİYE (-)", "🔴", "#FEF2F2", "#FECACA", "#991B1B")
        self.kpi_kasa_sayisi = ZirveFinansMiniKpi("TANIMLI KASA KARTI", "🏢", "#F8FAFC", "#E2E8F0", "#334155")

        self.lbl_kpi_mevcut = self.kpi_mevcut.lbl_val
        self.lbl_kpi_tahsilat = self.kpi_tahsilat.lbl_val
        self.lbl_kpi_tediye = self.kpi_tediye.lbl_val
        self.lbl_kpi_kasa_sayisi = self.kpi_kasa_sayisi.lbl_val

        kpi_row.addWidget(self.kpi_mevcut)
        kpi_row.addWidget(self.kpi_tahsilat)
        kpi_row.addWidget(self.kpi_tediye)
        kpi_row.addWidget(self.kpi_kasa_sayisi)
        vbox.addLayout(kpi_row)

        # 2. İki Sekmeli Çalışma Alanı
        self.tabs = QtWidgets.QTabWidget()
        self.tabs.setObjectName("KasaTabs")

        # SEKME 1: GÜNLÜK KASA DEFTERİ & HAREKETLER
        tab_defter = QtWidgets.QWidget()
        t1_layout = QtWidgets.QVBoxLayout(tab_defter)
        t1_layout.setContentsMargins(6, 6, 6, 6)
        t1_layout.setSpacing(6)

        # Filtre ve Kontrol Çubuğu
        flt_row = QtWidgets.QHBoxLayout()
        flt_row.setSpacing(6)

        flt_row.addWidget(QtWidgets.QLabel("Kasa:"))
        self.cmb_filtre_kasa = QtWidgets.QComboBox()
        self.cmb_filtre_kasa.setMinimumWidth(160)
        self.cmb_filtre_kasa.currentIndexChanged.connect(self.refresh_defter)
        flt_row.addWidget(self.cmb_filtre_kasa)

        flt_row.addWidget(QtWidgets.QLabel("Tarih:"))
        self.dt_baslangic = QtWidgets.QDateEdit(QtCore.QDate.currentDate().addDays(-30))
        self.dt_baslangic.setCalendarPopup(True)
        self.dt_baslangic.setDisplayFormat("yyyy-MM-dd")
        self.dt_bitis = QtWidgets.QDateEdit(QtCore.QDate.currentDate())
        self.dt_bitis.setCalendarPopup(True)
        self.dt_bitis.setDisplayFormat("yyyy-MM-dd")
        flt_row.addWidget(self.dt_baslangic)
        flt_row.addWidget(QtWidgets.QLabel("—"))
        flt_row.addWidget(self.dt_bitis)

        btn_t_bugun = QtWidgets.QPushButton("Bugün")
        btn_t_bugun.clicked.connect(self._set_today)
        btn_t_hafta = QtWidgets.QPushButton("Bu Hafta")
        btn_t_hafta.clicked.connect(self._set_this_week)
        btn_t_ay = QtWidgets.QPushButton("Bu Ay")
        btn_t_ay.clicked.connect(self._set_this_month)
        btn_t_all = QtWidgets.QPushButton("Tümü")
        btn_t_all.clicked.connect(self._set_all_dates)

        flt_row.addWidget(btn_t_bugun)
        flt_row.addWidget(btn_t_hafta)
        flt_row.addWidget(btn_t_ay)
        flt_row.addWidget(btn_t_all)

        btn_listele = QtWidgets.QPushButton("Listele [F5]")
        btn_listele.setObjectName("PrimaryBtn")
        btn_listele.clicked.connect(self.refresh_defter)
        flt_row.addWidget(btn_listele)

        btn_yeni_fis = QtWidgets.QPushButton("🧾 Yeni Kasa Fişi (Ayrı Form)")
        btn_yeni_fis.setObjectName("PrimaryBtn")
        btn_yeni_fis.setCursor(QtCore.Qt.PointingHandCursor)
        btn_yeni_fis.clicked.connect(lambda: self.open_yeni_fis_dialog("TAHSILAT"))
        flt_row.addWidget(btn_yeni_fis)

        self.txt_ara_kasa = QtWidgets.QLineEdit()
        self.txt_ara_kasa.setPlaceholderText("Açıklama / Makbuz ara [F3]...")
        self.txt_ara_kasa.textChanged.connect(self._apply_kasa_search)
        flt_row.addWidget(self.txt_ara_kasa, 1)

        t1_layout.addLayout(flt_row)

        # Hızlı Fiş Girişi
        grp_giris = QtWidgets.QGroupBox("Hızlı Kasa Tahsilat / Tediye Fişi Girişi [F2 Kaydet]")
        gl = QtWidgets.QGridLayout(grp_giris)
        gl.setContentsMargins(8, 6, 8, 6)
        gl.setSpacing(6)

        self.cmb_islem_kasa = QtWidgets.QComboBox()
        self.cmb_yon = QtWidgets.QComboBox()
        self.cmb_yon.addItem("Nakit Tahsilat — Kasaya Giriş (+)", "GIRIS")
        self.cmb_yon.addItem("Nakit Tediye — Kasadan Çıkış (-)", "CIKIS")

        self.dt_tarih = QtWidgets.QDateEdit(QtCore.QDate.currentDate())
        self.dt_tarih.setCalendarPopup(True)
        self.dt_tarih.setDisplayFormat("yyyy-MM-dd")
        self.txt_makbuz = QtWidgets.QLineEdit("KSA-001")
        self.txt_makbuz.setPlaceholderText("Makbuz No")
        self.txt_makbuz.setClearButtonEnabled(True)
        self.cmb_cari = QtWidgets.QComboBox()
        self.cmb_satici = QtWidgets.QComboBox()
        self._refresh_satici_combo()

        self.txt_karsi_muh = QtWidgets.QLineEdit()
        self.txt_karsi_muh.setPlaceholderText("Karşı hesap (Örn: 770.01 / 600.01)")
        self.txt_karsi_muh.setClearButtonEnabled(True)
        self.spn_tutar = QtWidgets.QDoubleSpinBox()
        self.spn_tutar.setRange(0.0, 999_999_999.0)
        self.spn_tutar.setDecimals(2)
        self.spn_tutar.setGroupSeparatorShown(True)
        self.spn_tutar.setSuffix(" ₺")
        self.txt_ack = QtWidgets.QLineEdit()
        self.txt_ack.setPlaceholderText("Kasa işlem açıklaması...")
        self.txt_ack.setClearButtonEnabled(True)
        self.chk_entegre = QtWidgets.QCheckBox("Muhasebe Fişi Kes (100 Kasa)")
        self.chk_entegre.setChecked(True)

        btn_kaydet = QtWidgets.QPushButton("Kasa İşlemini Kaydet [F2]")
        btn_kaydet.setObjectName("PrimaryBtn")
        btn_kaydet.setCursor(QtCore.Qt.PointingHandCursor)
        btn_kaydet.clicked.connect(self.save_hareket)

        gl.addWidget(QtWidgets.QLabel("Kasa:"), 0, 0)
        gl.addWidget(self.cmb_islem_kasa, 0, 1)
        gl.addWidget(QtWidgets.QLabel("İşlem Yönü:"), 0, 2)
        gl.addWidget(self.cmb_yon, 0, 3)
        gl.addWidget(QtWidgets.QLabel("Tarih / Makbuz:"), 0, 4)
        p_t = QtWidgets.QWidget()
        p_tl = QtWidgets.QHBoxLayout(p_t)
        p_tl.setContentsMargins(0, 0, 0, 0)
        p_tl.addWidget(self.dt_tarih)
        p_tl.addWidget(self.txt_makbuz)
        gl.addWidget(p_t, 0, 5)

        def _add_new_kasa_cari_action() -> Any:
            from zirvepardus.ui.cari_stok import open_new_cari_quick_dialog
            new_c = open_new_cari_quick_dialog(self.repo, self.firma_id, parent=self)
            if new_c:
                self.refresh_all()
                return new_c["id"]
            return None

        def _add_new_kasa_satici_action() -> Any:
            from zirvepardus.ui.main_window import ZirveSaticiYonetimiDialog
            dlg = ZirveSaticiYonetimiDialog(self.repo, self.firma_id, parent=self)
            dlg._clear_form()
            dlg.exec_()
            self._refresh_satici_combo()
            return getattr(dlg, "last_saved_satici_kod", None)

        gl.addWidget(QtWidgets.QLabel("Cari Hesap:"), 1, 0)
        gl.addWidget(
            attach_combo_picker(
                self.cmb_cari,
                "Cari Hesap Seçimi",
                ["Cari Kodu", "Cari Ünvanı", "Tür", "VKN / TCKN", "Bakiye"],
                lambda: [
                    (
                        c["id"],
                        [
                            c["kod"],
                            c["unvan"],
                            c["cari_tipi"],
                            c.get("vergi_no") or "",
                            f"{fmt_money(c['bakiye'])} {c['bakiye_yonu']}",
                        ],
                    )
                    for c in self.repo.list_cariler(self.firma_id)
                ],
                parent=self,
                on_add_new=_add_new_kasa_cari_action,
                add_new_label="➕ Yeni Cari Kartı [F3]",
            ),
            1,
            1,
        )
        gl.addWidget(QtWidgets.QLabel("Satıcı / Plasiyer:"), 1, 2)
        gl.addWidget(
            attach_combo_picker(
                self.cmb_satici,
                "Satıcı / Plasiyer Seçimi",
                ["Satıcı / Plasiyer"],
                parent=self,
                on_add_new=_add_new_kasa_satici_action,
                add_new_label="➕ Yeni Satıcı Kartı [F3]",
            ),
            1,
            3,
        )
        gl.addWidget(QtWidgets.QLabel("Karşı Muh. Kodu:"), 1, 4)
        gl.addWidget(attach_hesap_picker(self.txt_karsi_muh, self.repo, self.firma_id, self), 1, 5)

        gl.addWidget(QtWidgets.QLabel("Tutar (TL):"), 2, 0)
        gl.addWidget(self.spn_tutar, 2, 1)
        gl.addWidget(QtWidgets.QLabel("Açıklama:"), 2, 2)
        gl.addWidget(self.txt_ack, 2, 3)
        gl.addWidget(self.chk_entegre, 2, 4)
        gl.addWidget(btn_kaydet, 2, 5)

        t1_layout.addWidget(grp_giris)

        # Günlük Kasa Defteri Tablosu
        self.table = QtWidgets.QTableWidget(0, 8)
        self.table.setHorizontalHeaderLabels(
            ["Tarih", "Makbuz No", "Kasa", "İşlem Yönü", "Cari / Muhatap", "Açıklama", "Tahsilat (Giriş)", "Tediye (Çıkış)"]
        )
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setStyleSheet(
            "QHeaderView::section { background: #2E4D7B; color: #FFFFFF; font-weight: bold; "
            "padding: 5px 6px; border: 1px solid #3B5F93; font-size: 11px; }"
        )
        self.table.horizontalHeader().setSectionResizeMode(5, QtWidgets.QHeaderView.Stretch)
        self.table.setContextMenuPolicy(QtCore.Qt.ContextMenuPolicy.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self._on_hareket_context_menu)
        t1_layout.addWidget(self.table, 1)

        # Alt Özet ve İşlem Butonları
        bot_box = QtWidgets.QHBoxLayout()
        self.lbl_bakiye = QtWidgets.QLabel()
        self.lbl_bakiye.setWordWrap(True)
        self.lbl_bakiye.setStyleSheet(
            "background:#F0F6FC; border:1px solid #B6D0E8; color:#1E3A8A; padding:5px 10px; "
            "border-radius:3px; font-weight:bold; font-size:11.5px;"
        )
        bot_box.addWidget(self.lbl_bakiye, 1)

        btn_sil = QtWidgets.QPushButton("Seçili Hareketi Sil [Del]")
        btn_sil.setObjectName("DangerBtn")
        btn_sil.clicked.connect(self.delete_secili_hareket)
        bot_box.addWidget(btn_sil)

        btn_pdf = QtWidgets.QPushButton("Resmi Kasa Defteri Raporu [F8]")
        btn_pdf.setObjectName("SuccessBtn")
        btn_pdf.clicked.connect(self.print_kasa_defteri)
        bot_box.addWidget(btn_pdf)

        btn_csv = QtWidgets.QPushButton("CSV Dışa Aktar")
        btn_csv.clicked.connect(lambda: export_table_to_csv(self, self.table, "kasa_defteri.csv"))
        bot_box.addWidget(btn_csv)

        t1_layout.addLayout(bot_box)
        self.tabs.addTab(tab_defter, "💰 Günlük Kasa Defteri ve Hareketler")

        # SEKME 2: KASA KARTLARI VE ÇOKLU KASA YÖNETİMİ
        tab_kasalar = QtWidgets.QWidget()
        t2_layout = QtWidgets.QVBoxLayout(tab_kasalar)
        t2_layout.setContentsMargins(6, 6, 6, 6)
        t2_layout.setSpacing(6)

        kasa_act = QtWidgets.QHBoxLayout()
        kasa_act.setSpacing(6)
        btn_yeni_k = QtWidgets.QPushButton("➕ Yeni Kasa Kartı")
        btn_yeni_k.setObjectName("PrimaryBtn")
        btn_yeni_k.clicked.connect(self.open_new_kasa_dialog)
        kasa_act.addWidget(btn_yeni_k)

        btn_incele_k = QtWidgets.QPushButton("👁 İncele")
        btn_incele_k.clicked.connect(self.open_inspect_kasa_dialog)
        kasa_act.addWidget(btn_incele_k)

        btn_degistir_k = QtWidgets.QPushButton("✏️ Değiştir")
        btn_degistir_k.clicked.connect(self.open_edit_kasa_dialog)
        kasa_act.addWidget(btn_degistir_k)

        btn_sil_k = QtWidgets.QPushButton("🗑 Kasayı Sil")
        btn_sil_k.setObjectName("DangerBtn")
        btn_sil_k.clicked.connect(self.delete_kasa_karti)
        kasa_act.addWidget(btn_sil_k)
        kasa_act.addStretch()
        t2_layout.addLayout(kasa_act)

        # Tam Genişlik Kasa Listesi
        self.tbl_kasalar = QtWidgets.QTableWidget(0, 5)
        self.tbl_kasalar.setHorizontalHeaderLabels(
            ["Kasa Kodu", "Kasa Adı", "Para Birimi", "Muhasebe Kodu", "Güncel Bakiye (TL)"]
        )
        self.tbl_kasalar.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_kasalar.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_kasalar.setAlternatingRowColors(True)
        self.tbl_kasalar.verticalHeader().setVisible(False)
        self.tbl_kasalar.horizontalHeader().setSectionResizeMode(0, QtWidgets.QHeaderView.ResizeToContents)
        self.tbl_kasalar.horizontalHeader().setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
        self.tbl_kasalar.horizontalHeader().setSectionResizeMode(2, QtWidgets.QHeaderView.ResizeToContents)
        self.tbl_kasalar.horizontalHeader().setSectionResizeMode(3, QtWidgets.QHeaderView.ResizeToContents)
        self.tbl_kasalar.horizontalHeader().setSectionResizeMode(4, QtWidgets.QHeaderView.ResizeToContents)
        self.tbl_kasalar.itemSelectionChanged.connect(self._on_kasa_card_selected)
        self.tbl_kasalar.doubleClicked.connect(self.open_inspect_kasa_dialog)
        self.tbl_kasalar.setContextMenuPolicy(QtCore.Qt.ContextMenuPolicy.CustomContextMenu)
        self.tbl_kasalar.customContextMenuRequested.connect(self._on_kasa_card_context_menu)
        t2_layout.addWidget(self.tbl_kasalar, 1)

        # Ayrı Açılır Kasa Tanıtım / İnceleme / Düzenleme Formu
        grp_kform = QtWidgets.QGroupBox("Kasa Kartı Bilgileri")
        kfl = QtWidgets.QFormLayout(grp_kform)
        kfl.setSpacing(8)

        self.txt_kasa_kod = QtWidgets.QLineEdit()
        self.txt_kasa_kod.setPlaceholderText("Örn: 01, K02")
        self.txt_kasa_ad = QtWidgets.QLineEdit()
        self.txt_kasa_ad.setPlaceholderText("Örn: MERKEZ TL KASASI")
        self.cmb_kasa_pb = QtWidgets.QComboBox()
        self.cmb_kasa_pb.addItems(["TRY", "USD", "EUR"])
        self.txt_kasa_muh = QtWidgets.QLineEdit("100.01")

        kfl.addRow("Kasa Kodu:", self.txt_kasa_kod)
        kfl.addRow("Kasa Tanımı/Adı:", self.txt_kasa_ad)
        kfl.addRow("Para Birimi:", self.cmb_kasa_pb)
        kfl.addRow("Muhasebe Kodu:", attach_hesap_picker(self.txt_kasa_muh, self.repo, self.firma_id, self))

        self._kasa_dlg = _KartFormDialog("Kasa Kartı", grp_kform, self.save_kasa_karti, self)

        self.tabs.addTab(tab_kasalar, "🏢 Kasa Kartları ve Çoklu Kasa Yönetimi")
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
        from zirvepardus.ui.erp_forms import open_kasa_fisi_form

        default_kasa_id = self.cmb_islem_kasa.currentData()
        if open_kasa_fisi_form(
            self.repo,
            self.firma_id,
            parent=self,
            default_tur=default_tur,
            default_kasa_id=default_kasa_id,
        ):
            self.refresh_all()
            self.veri_degisti.emit()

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
        self.txt_kasa_kod.setText(self.tbl_kasalar.item(r, 0).text())
        self.txt_kasa_ad.setText(self.tbl_kasalar.item(r, 1).text())
        pb = self.tbl_kasalar.item(r, 2).text()
        idx = self.cmb_kasa_pb.findText(pb)
        if idx >= 0:
            self.cmb_kasa_pb.setCurrentIndex(idx)
        self.txt_kasa_muh.setText(self.tbl_kasalar.item(r, 3).text())

    def _clear_kasa_form(self) -> None:
        self.secili_kasa_id = None
        sayi = len(self.repo.list_kasalar(self.firma_id)) + 1
        self.txt_kasa_kod.setText(f"{sayi:02d}")
        self.txt_kasa_ad.clear()
        self.txt_kasa_muh.setText(f"100.{sayi:02d}")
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

        vbox = QtWidgets.QVBoxLayout(self)
        vbox.setContentsMargins(6, 6, 6, 4)
        vbox.setSpacing(6)

        # 1. Mini Finansal KPI Kartları (Banka Likidite Özeti)
        kpi_row = QtWidgets.QHBoxLayout()
        kpi_row.setSpacing(8)

        self.kpi_mevcut = ZirveFinansMiniKpi("TOPLAM BANKA MEVCUDU", "🏦", "#EFF6FF", "#BFDBFE", "#1E40AF")
        self.kpi_gelen = ZirveFinansMiniKpi("DÖNEM GELEN HAVALE / POS (+)", "🟢", "#ECFDF5", "#A7F3D0", "#065F46")
        self.kpi_giden = ZirveFinansMiniKpi("DÖNEM GİDEN HAVALE / MASRAF (-)", "🔴", "#FEF2F2", "#FECACA", "#991B1B")
        self.kpi_hesap_sayisi = ZirveFinansMiniKpi("TANIMLI BANKA HESABI", "💳", "#F8FAFC", "#E2E8F0", "#334155")

        self.lbl_kpi_banka_mevcut = self.kpi_mevcut.lbl_val
        self.lbl_kpi_gelen = self.kpi_gelen.lbl_val
        self.lbl_kpi_giden = self.kpi_giden.lbl_val
        self.lbl_kpi_hesap_sayisi = self.kpi_hesap_sayisi.lbl_val

        kpi_row.addWidget(self.kpi_mevcut)
        kpi_row.addWidget(self.kpi_gelen)
        kpi_row.addWidget(self.kpi_giden)
        kpi_row.addWidget(self.kpi_hesap_sayisi)
        vbox.addLayout(kpi_row)

        # 2. İki Sekmeli Çalışma Alanı
        self.tabs = QtWidgets.QTabWidget()
        self.tabs.setObjectName("BankaTabs")

        # SEKME 1: BANKA EKSTRESİ & DEKONT GİRİŞİ
        tab_ekstre = QtWidgets.QWidget()
        t1_layout = QtWidgets.QVBoxLayout(tab_ekstre)
        t1_layout.setContentsMargins(6, 6, 6, 6)
        t1_layout.setSpacing(6)

        # Filtre ve Kontrol Çubuğu
        flt_row = QtWidgets.QHBoxLayout()
        flt_row.setSpacing(6)

        flt_row.addWidget(QtWidgets.QLabel("Banka Hesabı:"))
        self.cmb_filtre_banka = QtWidgets.QComboBox()
        self.cmb_filtre_banka.setMinimumWidth(180)
        self.cmb_filtre_banka.currentIndexChanged.connect(self.refresh_ekstre)
        flt_row.addWidget(self.cmb_filtre_banka)

        flt_row.addWidget(QtWidgets.QLabel("Tarih:"))
        self.dt_banka_baslangic = QtWidgets.QDateEdit(QtCore.QDate.currentDate().addDays(-30))
        self.dt_banka_baslangic.setCalendarPopup(True)
        self.dt_banka_baslangic.setDisplayFormat("yyyy-MM-dd")
        self.dt_banka_bitis = QtWidgets.QDateEdit(QtCore.QDate.currentDate())
        self.dt_banka_bitis.setCalendarPopup(True)
        self.dt_banka_bitis.setDisplayFormat("yyyy-MM-dd")
        flt_row.addWidget(self.dt_banka_baslangic)
        flt_row.addWidget(QtWidgets.QLabel("—"))
        flt_row.addWidget(self.dt_banka_bitis)

        btn_b_bugun = QtWidgets.QPushButton("Bugün")
        btn_b_bugun.clicked.connect(self._set_banka_today)
        btn_b_ay = QtWidgets.QPushButton("Bu Ay")
        btn_b_ay.clicked.connect(self._set_banka_this_month)
        btn_b_yil = QtWidgets.QPushButton("Bu Yıl")
        btn_b_yil.clicked.connect(self._set_banka_this_year)
        btn_b_all = QtWidgets.QPushButton("Tümü")
        btn_b_all.clicked.connect(self._set_banka_all_dates)

        flt_row.addWidget(btn_b_bugun)
        flt_row.addWidget(btn_b_ay)
        flt_row.addWidget(btn_b_yil)
        flt_row.addWidget(btn_b_all)

        btn_listele = QtWidgets.QPushButton("Listele [F5]")
        btn_listele.setObjectName("PrimaryBtn")
        btn_listele.clicked.connect(self.refresh_ekstre)
        flt_row.addWidget(btn_listele)

        btn_yeni_bfis = QtWidgets.QPushButton("🏦 Yeni Banka Fişi (Ayrı Form)")
        btn_yeni_bfis.setObjectName("PrimaryBtn")
        btn_yeni_bfis.setCursor(QtCore.Qt.PointingHandCursor)
        btn_yeni_bfis.clicked.connect(lambda: self.open_yeni_fis_dialog("GIRIS"))
        flt_row.addWidget(btn_yeni_bfis)

        self.txt_ara_banka = QtWidgets.QLineEdit()
        self.txt_ara_banka.setPlaceholderText("Dekont / Cari / Açıklama ara [F3]...")
        self.txt_ara_banka.textChanged.connect(self._apply_banka_search)
        flt_row.addWidget(self.txt_ara_banka, 1)

        t1_layout.addLayout(flt_row)

        # Hızlı Dekont Giriş Grubu
        grp_giris = QtWidgets.QGroupBox("Banka Dekontu Girişi (Havale / EFT / POS / Çekilen-Yatırılan) [F2 Kaydet]")
        gl = QtWidgets.QGridLayout(grp_giris)
        gl.setContentsMargins(8, 6, 8, 6)
        gl.setSpacing(6)

        self.cmb_banka = QtWidgets.QComboBox()
        self.cmb_tur = QtWidgets.QComboBox()
        self.cmb_tur.addItem("Gelen Havale / EFT (+)", "GELEN_HAVALE")
        self.cmb_tur.addItem("Gönderilen Havale / EFT (-)", "GIDEN_HAVALE")
        self.cmb_tur.addItem("Kasadan Bankaya Yatırılan (+)", "YATIRILAN")
        self.cmb_tur.addItem("Bankadan Kasaya Çekilen (-)", "CEKILEN")
        self.cmb_tur.addItem("POS / Kredi Kartı Tahsilatı (+)", "POS_TAHSILAT")
        self.cmb_tur.addItem("Banka Komisyon / Masraf Kesintisi (-)", "MASRAF")

        self.dt_tarih = QtWidgets.QDateEdit(QtCore.QDate.currentDate())
        self.dt_tarih.setCalendarPopup(True)
        self.dt_tarih.setDisplayFormat("yyyy-MM-dd")
        self.txt_dekont = QtWidgets.QLineEdit("DK-001")
        self.txt_dekont.setClearButtonEnabled(True)
        self.cmb_cari = QtWidgets.QComboBox()
        self.cmb_banka_satici = QtWidgets.QComboBox()
        self._refresh_satici_combo()

        self.spn_tutar = QtWidgets.QDoubleSpinBox()
        self.spn_tutar.setRange(0.0, 999_999_999.0)
        self.spn_tutar.setDecimals(2)
        self.spn_tutar.setGroupSeparatorShown(True)
        self.spn_tutar.setSuffix(" ₺")
        self.txt_ack = QtWidgets.QLineEdit()
        self.txt_ack.setPlaceholderText("Dekont açıklaması...")
        self.txt_ack.setClearButtonEnabled(True)
        self.chk_entegre = QtWidgets.QCheckBox("Muhasebe Mahsup Fişi Kes (102 Banka)")
        self.chk_entegre.setChecked(True)

        btn_kaydet = QtWidgets.QPushButton("Banka Dekontu Kaydet [F2]")
        btn_kaydet.setObjectName("PrimaryBtn")
        btn_kaydet.setCursor(QtCore.Qt.PointingHandCursor)
        btn_kaydet.clicked.connect(self.save_hareket)

        gl.addWidget(QtWidgets.QLabel("Banka Hesabı:"), 0, 0)
        gl.addWidget(self.cmb_banka, 0, 1, 1, 2)
        gl.addWidget(QtWidgets.QLabel("İşlem Türü:"), 0, 3)
        gl.addWidget(self.cmb_tur, 0, 4)
        gl.addWidget(QtWidgets.QLabel("Tarih / Dekont:"), 0, 5)
        p_d = QtWidgets.QWidget()
        p_dl = QtWidgets.QHBoxLayout(p_d)
        p_dl.setContentsMargins(0, 0, 0, 0)
        p_dl.addWidget(self.dt_tarih)
        p_dl.addWidget(self.txt_dekont)
        gl.addWidget(p_d, 0, 6)

        def _add_new_banka_cari_action() -> Any:
            from zirvepardus.ui.cari_stok import open_new_cari_quick_dialog
            new_c = open_new_cari_quick_dialog(self.repo, self.firma_id, parent=self)
            if new_c:
                self.refresh_all()
                return new_c["id"]
            return None

        def _add_new_banka_satici_action() -> Any:
            from zirvepardus.ui.main_window import ZirveSaticiYonetimiDialog
            dlg = ZirveSaticiYonetimiDialog(self.repo, self.firma_id, parent=self)
            dlg._clear_form()
            dlg.exec_()
            self._refresh_satici_combo()
            return getattr(dlg, "last_saved_satici_kod", None)

        gl.addWidget(QtWidgets.QLabel("Cari Hesap:"), 1, 0)
        gl.addWidget(
            attach_combo_picker(
                self.cmb_cari,
                "Cari Hesap Seçimi",
                ["Cari Kodu", "Cari Ünvanı", "Tür", "VKN / TCKN", "Bakiye"],
                lambda: [
                    (
                        c["id"],
                        [
                            c["kod"],
                            c["unvan"],
                            c["cari_tipi"],
                            c.get("vergi_no") or "",
                            f"{fmt_money(c['bakiye'])} {c['bakiye_yonu']}",
                        ],
                    )
                    for c in self.repo.list_cariler(self.firma_id)
                ],
                parent=self,
                on_add_new=_add_new_banka_cari_action,
                add_new_label="➕ Yeni Cari Kartı [F3]",
            ),
            1,
            1,
        )
        gl.addWidget(QtWidgets.QLabel("Satıcı / Plasiyer:"), 1, 2)
        gl.addWidget(
            attach_combo_picker(
                self.cmb_banka_satici,
                "Satıcı / Plasiyer Seçimi",
                ["Satıcı / Plasiyer"],
                parent=self,
                on_add_new=_add_new_banka_satici_action,
                add_new_label="➕ Yeni Satıcı Kartı [F3]",
            ),
            1,
            3,
        )
        gl.addWidget(QtWidgets.QLabel("Tutar (TL):"), 1, 4)
        gl.addWidget(self.spn_tutar, 1, 5, 1, 2)

        gl.addWidget(QtWidgets.QLabel("Açıklama:"), 2, 0)
        gl.addWidget(self.txt_ack, 2, 1, 1, 3)
        gl.addWidget(self.chk_entegre, 2, 4, 1, 2)
        gl.addWidget(btn_kaydet, 2, 6)

        t1_layout.addWidget(grp_giris)

        # Banka Ekstresi Tablosu
        self.table = QtWidgets.QTableWidget(0, 8)
        self.table.setHorizontalHeaderLabels(
            ["Tarih", "Dekont No", "Banka Adı", "İşlem Türü", "Cari / Açıklama", "Yatan (Giriş)", "Çekilen (Çıkış)", "Hesap Bakiyesi"]
        )
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setStyleSheet(
            "QHeaderView::section { background: #2E4D7B; color: #FFFFFF; font-weight: bold; "
            "padding: 5px 6px; border: 1px solid #3B5F93; font-size: 11px; }"
        )
        self.table.horizontalHeader().setSectionResizeMode(4, QtWidgets.QHeaderView.Stretch)
        self.table.setContextMenuPolicy(QtCore.Qt.ContextMenuPolicy.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self._on_hareket_context_menu)
        t1_layout.addWidget(self.table, 1)

        # Alt Özet ve İşlem Butonları
        bot_box = QtWidgets.QHBoxLayout()
        self.lbl_bakiye = QtWidgets.QLabel()
        self.lbl_bakiye.setWordWrap(True)
        self.lbl_bakiye.setStyleSheet(
            "background:#F0F6FC; border:1px solid #B6D0E8; color:#1E3A8A; padding:5px 10px; "
            "border-radius:3px; font-weight:bold; font-size:11.5px;"
        )
        bot_box.addWidget(self.lbl_bakiye, 1)

        btn_sil = QtWidgets.QPushButton("Seçili Dekontu Sil [Del]")
        btn_sil.setObjectName("DangerBtn")
        btn_sil.clicked.connect(self.delete_secili_hareket)
        bot_box.addWidget(btn_sil)

        btn_pdf = QtWidgets.QPushButton("Resmi Banka Ekstresi [F8]")
        btn_pdf.setObjectName("SuccessBtn")
        btn_pdf.clicked.connect(self.print_banka_ekstresi)
        bot_box.addWidget(btn_pdf)

        btn_csv = QtWidgets.QPushButton("CSV Dışa Aktar")
        btn_csv.clicked.connect(lambda: export_table_to_csv(self, self.table, "banka_ekstresi.csv"))
        bot_box.addWidget(btn_csv)

        t1_layout.addLayout(bot_box)
        self.tabs.addTab(tab_ekstre, "🏦 Banka Hesap Ekstresi ve Dekont Girişi")

        # SEKME 2: BANKA HESAP KARTLARI YÖNETİMİ
        tab_bankalar = QtWidgets.QWidget()
        t2_layout = QtWidgets.QVBoxLayout(tab_bankalar)
        t2_layout.setContentsMargins(6, 6, 6, 6)
        t2_layout.setSpacing(6)

        banka_act = QtWidgets.QHBoxLayout()
        banka_act.setSpacing(6)
        btn_yeni_b = QtWidgets.QPushButton("➕ Yeni Banka Hesabı")
        btn_yeni_b.setObjectName("PrimaryBtn")
        btn_yeni_b.clicked.connect(self.open_new_banka_dialog)
        banka_act.addWidget(btn_yeni_b)

        btn_incele_b = QtWidgets.QPushButton("👁 İncele")
        btn_incele_b.clicked.connect(self.open_inspect_banka_dialog)
        banka_act.addWidget(btn_incele_b)

        btn_degistir_b = QtWidgets.QPushButton("✏️ Değiştir")
        btn_degistir_b.clicked.connect(self.open_edit_banka_dialog)
        banka_act.addWidget(btn_degistir_b)

        btn_sil_b = QtWidgets.QPushButton("🗑 Hesabı Sil")
        btn_sil_b.setObjectName("DangerBtn")
        btn_sil_b.clicked.connect(self.delete_banka_karti)
        banka_act.addWidget(btn_sil_b)
        banka_act.addStretch()
        t2_layout.addLayout(banka_act)

        # Tam Genişlik Banka Hesapları Tablosu
        self.tbl_bankalar = QtWidgets.QTableWidget(0, 7)
        self.tbl_bankalar.setHorizontalHeaderLabels(
            ["Kod", "Banka Adı", "Şube Adı", "Hesap No", "IBAN", "Muh. Kodu", "Güncel Bakiye (TL)"]
        )
        self.tbl_bankalar.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_bankalar.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_bankalar.setAlternatingRowColors(True)
        self.tbl_bankalar.verticalHeader().setVisible(False)
        self.tbl_bankalar.horizontalHeader().setSectionResizeMode(0, QtWidgets.QHeaderView.ResizeToContents)
        self.tbl_bankalar.horizontalHeader().setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
        self.tbl_bankalar.horizontalHeader().setSectionResizeMode(2, QtWidgets.QHeaderView.ResizeToContents)
        self.tbl_bankalar.horizontalHeader().setSectionResizeMode(3, QtWidgets.QHeaderView.ResizeToContents)
        self.tbl_bankalar.horizontalHeader().setSectionResizeMode(4, QtWidgets.QHeaderView.ResizeToContents)
        self.tbl_bankalar.horizontalHeader().setSectionResizeMode(5, QtWidgets.QHeaderView.ResizeToContents)
        self.tbl_bankalar.horizontalHeader().setSectionResizeMode(6, QtWidgets.QHeaderView.ResizeToContents)
        self.tbl_bankalar.itemSelectionChanged.connect(self._on_banka_card_selected)
        self.tbl_bankalar.doubleClicked.connect(self.open_inspect_banka_dialog)
        self.tbl_bankalar.setContextMenuPolicy(QtCore.Qt.ContextMenuPolicy.CustomContextMenu)
        self.tbl_bankalar.customContextMenuRequested.connect(self._on_banka_card_context_menu)
        t2_layout.addWidget(self.tbl_bankalar, 1)

        # Ayrı Açılır Banka Hesap Tanıtım / İnceleme / Düzenleme Formu
        grp_bform = QtWidgets.QGroupBox("Banka Hesap Kartı Bilgileri")
        bfl = QtWidgets.QFormLayout(grp_bform)
        bfl.setSpacing(8)

        self.txt_b_kod = QtWidgets.QLineEdit()
        self.txt_b_kod.setPlaceholderText("Örn: B01")
        self.txt_b_ad = QtWidgets.QLineEdit()
        self.txt_b_ad.setPlaceholderText("Örn: TÜRKİYE İŞ BANKASI")
        self.txt_b_sube = QtWidgets.QLineEdit()
        self.txt_b_sube.setPlaceholderText("Örn: KADIKÖY TİCARİ ŞUBESİ")
        self.txt_b_hesap = QtWidgets.QLineEdit()
        self.txt_b_hesap.setPlaceholderText("Örn: 1234-567890")
        self.txt_b_iban = QtWidgets.QLineEdit()
        self.txt_b_iban.setPlaceholderText("TR00 0000 0000 0000 0000 0000 00")
        self.txt_b_muh = QtWidgets.QLineEdit("102.01")

        bfl.addRow("Banka Kodu:", self.txt_b_kod)
        bfl.addRow("Banka Adı:", self.txt_b_ad)
        bfl.addRow("Şube Adı:", self.txt_b_sube)
        bfl.addRow("Hesap No:", self.txt_b_hesap)
        bfl.addRow("IBAN No:", self.txt_b_iban)
        bfl.addRow("Muhasebe Kodu:", attach_hesap_picker(self.txt_b_muh, self.repo, self.firma_id, self))

        self._banka_dlg = _KartFormDialog("Banka Hesap Kartı", grp_bform, self.save_banka_karti, self)

        self.tabs.addTab(tab_bankalar, "💳 Banka Hesap Kartları Yönetimi")
        self.tabs.addTab(self._build_pos_tab(), "💳 POS Hareketleri")
        self.tabs.addTab(self._build_kredi_tab(), "🏛️ Banka Kredileri")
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
        from zirvepardus.ui.erp_forms import open_banka_fisi_form

        default_banka_id = self.cmb_banka.currentData()
        if open_banka_fisi_form(
            self.repo,
            self.firma_id,
            parent=self,
            default_tur=default_tur,
            default_banka_id=default_banka_id,
        ):
            self.refresh_all()
            self.veri_degisti.emit()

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

    def _on_banka_card_selected(self) -> None:
        r = self.tbl_bankalar.currentRow()
        if r < 0:
            return
        bid = self.tbl_bankalar.item(r, 0).data(QtCore.Qt.UserRole)
        self.secili_banka_id = int(bid)
        self.txt_b_kod.setText(self.tbl_bankalar.item(r, 0).text())
        self.txt_b_ad.setText(self.tbl_bankalar.item(r, 1).text())
        self.txt_b_sube.setText(self.tbl_bankalar.item(r, 2).text())
        self.txt_b_hesap.setText(self.tbl_bankalar.item(r, 3).text())
        self.txt_b_iban.setText(self.tbl_bankalar.item(r, 4).text())
        self.txt_b_muh.setText(self.tbl_bankalar.item(r, 5).text())

    def _clear_banka_form(self) -> None:
        self.secili_banka_id = None
        sayi = len(self.repo.list_bankalar(self.firma_id)) + 1
        self.txt_b_kod.setText(f"B{sayi:02d}")
        self.txt_b_ad.clear()
        self.txt_b_sube.setText("MERKEZ ŞUBE")
        self.txt_b_hesap.clear()
        self.txt_b_iban.clear()
        self.txt_b_muh.setText(f"102.{sayi:02d}")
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

