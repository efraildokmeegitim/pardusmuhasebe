"""Logo Tiger 3 Enterprise ve Mikro Jump/Fly v17 için yerel İK/Bordro (111100),
GİB e-Belge Merkezi (181000) ve Vergi Beyannameleri (191000) modülleri.
"""

from __future__ import annotations

from typing import Callable

from PyQt5 import QtCore, QtGui, QtWidgets

from zirvepardus.db.repository import Repository, fmt_money
from zirvepardus.ui.erp_forms.irsaliye_cek_modules import (
    _erp_browser_banner,
    _erp_btn,
    _erp_header,
    _erp_kpi_strip,
    _erp_table_css,
)
from zirvepardus.ui.erp_forms.personel_module import (
    ErpPersonelBordroWidget,
    ErpPersonelKartDialog,
    export_ucret_pusulasi_pdf,
)
from zirvepardus.ui.erp_forms.pickers import _theme_colors

__all__ = [
    "ErpBeyannameMerkeziWidget",
    "ErpGibEBelgeWidget",
    "ErpPersonelBordroWidget",
    "ErpPersonelKartDialog",
    "export_ucret_pusulasi_pdf",
]


class ErpGibEBelgeWidget(QtWidgets.QWidget):
    """Logo Tiger 3 ve Mikro Jump için bağımsız GİB e-Fatura / e-Arşiv / e-Belge Merkezi."""

    veri_degisti = QtCore.pyqtSignal()

    def __init__(
        self,
        repo: Repository,
        firma_id: int,
        close_cb: Callable[[], None],
        profil: str = "LOGO_TIGER",
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.close_cb = close_cb
        self.profil = profil
        self.is_mikro = profil == "MIKRO"
        hdr_bg, acc_col, _, light_bg = _theme_colors(profil)
        self._hdr_bg = hdr_bg
        self._acc_col = acc_col
        self._light_bg = light_bg

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(8)

        flt_w = QtWidgets.QWidget()
        fl = QtWidgets.QHBoxLayout(flt_w)
        fl.setContentsMargins(0, 0, 0, 0)
        fl.setSpacing(6)
        self.txt_ara = QtWidgets.QLineEdit()
        self.txt_ara.setPlaceholderText("Belge no, VKN veya ünvan ara...")
        self.txt_ara.setMinimumWidth(185)
        self.txt_ara.textChanged.connect(self.refresh_all)
        self.cmb_yon = QtWidgets.QComboBox()
        for t, d in (("Tümü", "TUMU"), ("Gelen", "GELEN"), ("Giden", "GIDEN")):
            self.cmb_yon.addItem(t, d)
        self.cmb_durum = QtWidgets.QComboBox()
        for t, d in (("Tümü", "TUMU"), ("Kaydedildi", "KAYDEDILDI"), ("Muhasebeleşti", "MUHASEBELESTIRILDI")):
            self.cmb_durum.addItem(t, d)
        self.cmb_yon.currentIndexChanged.connect(self.refresh_all)
        self.cmb_durum.currentIndexChanged.connect(self.refresh_all)
        fl.addWidget(self.txt_ara)
        fl.addWidget(QtWidgets.QLabel("Yön:"))
        fl.addWidget(self.cmb_yon)
        fl.addWidget(QtWidgets.QLabel("Durum:"))
        fl.addWidget(self.cmb_durum)

        root.addWidget(_erp_browser_banner(profil, "181000", "GİB e-Fatura / e-Arşiv / e-Belge Merkezi", flt_w))

        kpi_row, self._gib_kpi = _erp_kpi_strip(
            [
                ("adet", "TOPLAM e-BELGE", self._hdr_bg),
                ("matrah", "MATRAH TOPLAMI", self._acc_col),
                ("kdv", "TOPLAM KDV", "#0F766E"),
                ("genel", "GENEL TOPLAM", "#1D4ED8"),
            ]
        )
        root.addLayout(kpi_row)

        self.table = QtWidgets.QTableWidget(0, 8)
        self.table.setHorizontalHeaderLabels(
            ["Tarih", "Belge No", "Tür", "Yön", "VKN / TCKN", "Ünvan", "Toplam (TL)", "Durum"]
        )
        self.table.setStyleSheet(_erp_table_css(profil))
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(5, QtWidgets.QHeaderView.Stretch)
        self.table.setColumnWidth(0, 90)
        self.table.setColumnWidth(1, 130)
        self.table.setColumnWidth(2, 85)
        self.table.setColumnWidth(3, 70)
        self.table.setColumnWidth(4, 110)
        self.table.setColumnWidth(6, 120)
        self.table.setColumnWidth(7, 135)
        root.addWidget(self.table, 1)

        self.lbl_ozet = QtWidgets.QLabel("e-Belge özetleri yükleniyor...")
        self.lbl_ozet.setStyleSheet(
            f"background: {light_bg}; border: 1px solid #CBD5E1; border-left: 4px solid {acc_col}; "
            f"padding: 6px 12px; font-weight: bold; font-size: 11px; color: {hdr_bg};"
        )
        root.addWidget(self.lbl_ozet)

        act = QtWidgets.QHBoxLayout()
        btn_muh = _erp_btn("Seçili e-Belgeyi Muhasebeleştir", profil, accent=True)
        btn_pdf = _erp_btn("PDF / Yazdır [Ctrl+P]", profil)
        btn_csv = _erp_btn("Excel / CSV [Ctrl+E]", profil)
        btn_yenile = _erp_btn("Yenile [F5]", profil)
        btn_kapat = _erp_btn("ESC • Çıkış" if self.is_mikro else "Kapat [Esc]", profil)

        btn_muh.clicked.connect(self._muhasebelestir)
        btn_pdf.clicked.connect(lambda: self.export_pdf())
        btn_csv.clicked.connect(lambda: self.export_csv())
        btn_yenile.clicked.connect(self.refresh_all)
        btn_kapat.clicked.connect(self.close_cb)

        for b in (btn_muh, btn_pdf, btn_csv, btn_yenile):
            act.addWidget(b)
        act.addStretch(1)
        act.addWidget(btn_kapat)
        root.addLayout(act)

        QtWidgets.QShortcut(QtGui.QKeySequence("F5"), self, self.refresh_all)
        QtWidgets.QShortcut(QtGui.QKeySequence("Ctrl+P"), self, self.export_pdf)
        QtWidgets.QShortcut(QtGui.QKeySequence("Ctrl+E"), self, self.export_csv)
        QtWidgets.QShortcut(QtGui.QKeySequence("Escape"), self, self.close_cb)
        self.refresh_all()

    def _muhasebelestir(self) -> None:
        r = self.table.currentRow()
        if r < 0 or not self.table.item(r, 0):
            QtWidgets.QMessageBox.warning(self, "Uyarı", "Muhasebeleştirilecek e-Belgeyi seçiniz.")
            return
        eid = self.table.item(r, 0).data(QtCore.Qt.UserRole)
        if not eid:
            return
        try:
            self.repo.muhasebelestir_gib_ebelge(int(eid))
        except Exception as exc:
            QtWidgets.QMessageBox.warning(self, "Hata", str(exc))
            return
        self.refresh_all()
        self.veri_degisti.emit()

    def refresh_all(self) -> None:
        yon = str(self.cmb_yon.currentData())
        durum = str(self.cmb_durum.currentData())
        rows = self.repo.list_gib_ebelgeler(self.firma_id, durum=durum, yon=yon)
        q = self.txt_ara.text().strip().lower()
        if q:
            rows = [
                r
                for r in rows
                if q in str(r.get("belge_no") or "").lower()
                or q in str(r.get("vkn_tckn") or "").lower()
                or q in str(r.get("unvan") or "").lower()
            ]
        self.table.setRowCount(len(rows))
        tot_matrah = tot_kdv = tot_genel = 0.0
        for i, row in enumerate(rows):
            tot_matrah += float(row.get("matrah") or 0.0)
            tot_kdv += float(row.get("kdv_tutari") or 0.0)
            toplam = float(row.get("toplam_tutar") or 0.0)
            tot_genel += toplam
            vals = [
                str(row.get("tarih") or ""),
                str(row.get("belge_no") or ""),
                str(row.get("belge_turu") or ""),
                str(row.get("yon") or ""),
                str(row.get("vkn_tckn") or ""),
                str(row.get("unvan") or ""),
                fmt_money(toplam),
                str(row.get("durum") or ""),
            ]
            for j, val in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(val)
                if j == 0:
                    it.setData(QtCore.Qt.UserRole, int(row["id"]))
                if j == 6:
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                self.table.setItem(i, j, it)

        self._gib_kpi["adet"].setText(f"{len(rows)} Adet")
        self._gib_kpi["matrah"].setText(f"{fmt_money(tot_matrah)} ₺")
        self._gib_kpi["kdv"].setText(f"{fmt_money(tot_kdv)} ₺")
        self._gib_kpi["genel"].setText(f"{fmt_money(tot_genel)} ₺")

        self.lbl_ozet.setText(
            f"e-Belge Adedi: {len(rows)}  |  Matrah Toplamı: {fmt_money(tot_matrah)} ₺  |  "
            f"KDV Toplamı: {fmt_money(tot_kdv)} ₺  |  Genel Toplam: {fmt_money(tot_genel)} ₺"
        )

    def export_pdf(self, file_path: str | None = None) -> str | None:
        from zirvepardus.ui.erp_forms.erp_ux_helpers import export_table_to_pdf

        firma = self.repo.get_firma(self.firma_id) or {}
        kpis = [
            ("e-Belge Adedi", self._gib_kpi["adet"].text()),
            ("Matrah Toplamı", self._gib_kpi["matrah"].text()),
            ("KDV Toplamı", self._gib_kpi["kdv"].text()),
            ("Genel Toplam", self._gib_kpi["genel"].text()),
        ]
        return export_table_to_pdf(
            self.table,
            "GİB e-Fatura / e-Arşiv / e-Belge Listesi",
            default_name="gib_ebelge_listesi",
            firma_info=firma,
            profil=self.profil,
            summary_text=self.lbl_ozet.text(),
            kpis=kpis,
            include_signature=True,
            parent=self,
            file_path=file_path,
        )

    def export_csv(self, file_path: str | None = None) -> str | None:
        from zirvepardus.ui.erp_forms.erp_ux_helpers import export_table_to_csv

        return export_table_to_csv(self.table, default_name="gib_ebelge", parent=self, file_path=file_path)


class ErpBeyannameMerkeziWidget(QtWidgets.QWidget):
    """Logo Tiger 3 ve Mikro Jump için bağımsız Vergi Beyannameleri (KDV-1, MUHSGK, Geçici Vergi, Ba/Bs) ekranı."""

    veri_degisti = QtCore.pyqtSignal()

    def __init__(
        self,
        repo: Repository,
        firma_id: int,
        close_cb: Callable[[], None],
        profil: str = "LOGO_TIGER",
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.close_cb = close_cb
        self.profil = profil
        self.is_mikro = profil == "MIKRO"
        hdr_bg, acc_col, _, light_bg = _theme_colors(profil)
        self._hdr_bg = hdr_bg
        self._acc_col = acc_col
        self._light_bg = light_bg

        firma = self.repo.get_firma(self.firma_id) or {}
        yil = int(firma.get("donem_yili") or QtCore.QDate.currentDate().year())

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(8)

        flt_w = QtWidgets.QWidget()
        fl = QtWidgets.QHBoxLayout(flt_w)
        fl.setContentsMargins(0, 0, 0, 0)
        fl.setSpacing(6)
        self.cmb_ay = QtWidgets.QComboBox()
        self.cmb_ay.addItem("Tüm Yıl", None)
        for a in range(1, 13):
            self.cmb_ay.addItem(f"{a:02d}. Ay", a)
        self.cmb_ay.currentIndexChanged.connect(self.refresh_all)
        self.spn_yil = QtWidgets.QSpinBox()
        self.spn_yil.setRange(2000, 2100)
        self.spn_yil.setValue(yil)
        self.spn_yil.valueChanged.connect(self.refresh_all)
        fl.addWidget(QtWidgets.QLabel("Dönem:"))
        fl.addWidget(self.cmb_ay)
        fl.addWidget(QtWidgets.QLabel("Yıl:"))
        fl.addWidget(self.spn_yil)

        root.addWidget(
            _erp_browser_banner(profil, "191000", "Vergi Beyannameleri (KDV-1, MUHSGK, Geçici Vergi, Ba/Bs)", flt_w)
        )

        # Canlı Vergi & Prim Yükü KPI Şeridi
        kpi_row = QtWidgets.QHBoxLayout()
        kpi_row.setSpacing(8)
        self._bey_kpi: dict[str, QtWidgets.QLabel] = {}
        for key, baslik, border_col in (
            ("kdv_durum", "KDV-1 DURUMU", self._hdr_bg),
            ("muhsgk", "MUHSGK (GV + DV + SGK)", self._acc_col),
            ("gecici", "ÖDENECEK GEÇİCİ VERGİ", "#0F766E"),
            ("toplam_vergi", "TOPLAM VERGİ / PRİM YÜKÜ", "#1D4ED8"),
        ):
            card = QtWidgets.QFrame()
            card.setStyleSheet(
                f"QFrame {{ background: #FFFFFF; border: 1px solid #CBD5E1; "
                f"border-left: 4px solid {border_col}; border-radius: 4px; }}"
            )
            cv = QtWidgets.QVBoxLayout(card)
            cv.setContentsMargins(10, 6, 10, 6)
            cv.setSpacing(2)
            lbl_t = QtWidgets.QLabel(baslik)
            lbl_t.setStyleSheet(
                "font-size: 8pt; font-weight: bold; color: #475569; border: none; background: transparent;"
            )
            lbl_v = QtWidgets.QLabel("0,00 ₺")
            lbl_v.setStyleSheet(
                f"font-size: 12pt; font-weight: bold; color: {border_col}; border: none; background: transparent;"
            )
            cv.addWidget(lbl_t)
            cv.addWidget(lbl_v)
            self._bey_kpi[key] = lbl_v
            kpi_row.addWidget(card, 1)
        root.addLayout(kpi_row)

        self.tabs = QtWidgets.QTabWidget()
        self.tabs.setStyleSheet(
            "QTabBar::tab { background: #E2E8F0; color: #1E293B; padding: 7px 18px; "
            "font-weight: bold; font-size: 11px; min-width: 155px; } "
            f"QTabBar::tab:selected {{ background: #FFFFFF; color: {hdr_bg}; border-top: 3px solid {acc_col}; }}"
        )

        # Sekme 0: KDV-1 & Geçici Vergi Özeti
        self.tbl_kdv = QtWidgets.QTableWidget(0, 2)
        self.tbl_kdv.setHorizontalHeaderLabels(["Beyanname Satırı / Kalem", "Tutar (TL)"])
        self.tbl_kdv.setStyleSheet(_erp_table_css(profil))
        self.tbl_kdv.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_kdv.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_kdv.setAlternatingRowColors(True)
        self.tbl_kdv.verticalHeader().setVisible(False)
        self.tbl_kdv.horizontalHeader().setSectionResizeMode(0, QtWidgets.QHeaderView.Stretch)
        self.tbl_kdv.setColumnWidth(1, 180)
        self.tabs.addTab(self.tbl_kdv, "KDV-1 ve Geçici Vergi")

        # Sekme 1: MUHSGK
        tab_muh = QtWidgets.QWidget()
        vm = QtWidgets.QVBoxLayout(tab_muh)
        vm.setContentsMargins(6, 8, 6, 6)
        vm.setSpacing(8)
        self.tbl_muhsgk = QtWidgets.QTableWidget(0, 8)
        self.tbl_muhsgk.setHorizontalHeaderLabels(
            ["Sicil No", "T.C. No", "Ad Soyad", "Prim Gün", "SPEK Kazanç", "SGK İşçi", "SGK İşveren", "Toplam Prim"]
        )
        self.tbl_muhsgk.setStyleSheet(_erp_table_css(profil))
        self.tbl_muhsgk.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_muhsgk.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_muhsgk.setAlternatingRowColors(True)
        self.tbl_muhsgk.verticalHeader().setVisible(False)
        mhh = self.tbl_muhsgk.horizontalHeader()
        mhh.setSectionResizeMode(2, QtWidgets.QHeaderView.Stretch)
        self.tbl_muhsgk.setColumnWidth(0, 90)
        self.tbl_muhsgk.setColumnWidth(1, 115)
        self.tbl_muhsgk.setColumnWidth(3, 80)
        self.tbl_muhsgk.setColumnWidth(4, 115)
        self.tbl_muhsgk.setColumnWidth(5, 105)
        self.tbl_muhsgk.setColumnWidth(6, 110)
        self.tbl_muhsgk.setColumnWidth(7, 115)
        vm.addWidget(self.tbl_muhsgk, 1)
        self.lbl_muhsgk_ozet = QtWidgets.QLabel("MUHSGK özetleri yükleniyor...")
        self.lbl_muhsgk_ozet.setStyleSheet(
            f"background: {light_bg}; border: 1px solid #CBD5E1; border-left: 4px solid {acc_col}; "
            f"padding: 6px 12px; font-weight: bold; font-size: 11px; color: {hdr_bg};"
        )
        vm.addWidget(self.lbl_muhsgk_ozet)
        self.tabs.addTab(tab_muh, "MUHSGK (Muhtasar ve Prim)")

        # Sekme 2: Form Ba / Form Bs
        tab_babs = QtWidgets.QWidget()
        vbabs = QtWidgets.QVBoxLayout(tab_babs)
        vbabs.setContentsMargins(6, 8, 6, 6)
        vbabs.setSpacing(8)
        splitter = QtWidgets.QSplitter(QtCore.Qt.Horizontal)

        self.tbl_ba = QtWidgets.QTableWidget(0, 4)
        self.tbl_ba.setHorizontalHeaderLabels(["Form Ba — Satıcı Ünvanı", "VKN", "Belge", "KDV Hariç (TL)"])
        self.tbl_ba.setStyleSheet(_erp_table_css(profil))
        self.tbl_ba.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_ba.verticalHeader().setVisible(False)
        self.tbl_ba.horizontalHeader().setSectionResizeMode(0, QtWidgets.QHeaderView.Stretch)
        self.tbl_ba.setColumnWidth(1, 105)
        self.tbl_ba.setColumnWidth(2, 60)
        self.tbl_ba.setColumnWidth(3, 120)

        self.tbl_bs = QtWidgets.QTableWidget(0, 4)
        self.tbl_bs.setHorizontalHeaderLabels(["Form Bs — Alıcı Ünvanı", "VKN", "Belge", "KDV Hariç (TL)"])
        self.tbl_bs.setStyleSheet(_erp_table_css(profil))
        self.tbl_bs.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_bs.verticalHeader().setVisible(False)
        self.tbl_bs.horizontalHeader().setSectionResizeMode(0, QtWidgets.QHeaderView.Stretch)
        self.tbl_bs.setColumnWidth(1, 105)
        self.tbl_bs.setColumnWidth(2, 60)
        self.tbl_bs.setColumnWidth(3, 120)

        splitter.addWidget(self.tbl_ba)
        splitter.addWidget(self.tbl_bs)
        vbabs.addWidget(splitter, 1)
        self.lbl_babs_ozet = QtWidgets.QLabel("Form Ba / Bs özetleri yükleniyor...")
        self.lbl_babs_ozet.setStyleSheet(
            f"background: {light_bg}; border: 1px solid #CBD5E1; border-left: 4px solid {acc_col}; "
            f"padding: 6px 12px; font-weight: bold; font-size: 11px; color: {hdr_bg};"
        )
        vbabs.addWidget(self.lbl_babs_ozet)
        self.tabs.addTab(tab_babs, "Form Ba / Form Bs")

        root.addWidget(self.tabs, 1)

        act = QtWidgets.QHBoxLayout()
        btn_pdf = _erp_btn("PDF / Yazdır [Ctrl+P]", profil)
        btn_csv = _erp_btn("Excel / CSV [Ctrl+E]", profil)
        btn_yenile = _erp_btn("F5 • Yenile" if self.is_mikro else "Yenile [F5]", profil, accent=True)
        btn_kapat = _erp_btn("ESC • Çıkış" if self.is_mikro else "Kapat [Esc]", profil)
        btn_pdf.clicked.connect(lambda: self.export_pdf())
        btn_csv.clicked.connect(lambda: self.export_csv())
        btn_yenile.clicked.connect(self.refresh_all)
        btn_kapat.clicked.connect(self.close_cb)
        act.addWidget(btn_pdf)
        act.addWidget(btn_csv)
        act.addStretch(1)
        act.addWidget(btn_yenile)
        act.addWidget(btn_kapat)
        root.addLayout(act)

        QtWidgets.QShortcut(QtGui.QKeySequence("F5"), self, self.refresh_all)
        QtWidgets.QShortcut(QtGui.QKeySequence("Ctrl+P"), self, self.export_pdf)
        QtWidgets.QShortcut(QtGui.QKeySequence("Ctrl+E"), self, self.export_csv)
        QtWidgets.QShortcut(QtGui.QKeySequence("Escape"), self, self.close_cb)
        self.refresh_all()

    def _fill_babs(self, tbl: QtWidgets.QTableWidget, rows: list[dict]) -> None:
        tbl.setRowCount(len(rows))
        for i, r in enumerate(rows):
            vals = [
                str(r.get("unvan") or ""),
                str(r.get("vergi_no") or ""),
                str(r.get("belge_sayisi") or 0),
                fmt_money(r.get("kdv_haric_toplam") or 0.0),
            ]
            for j, val in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(val)
                if j >= 2:
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                tbl.setItem(i, j, it)

    def refresh_all(self) -> None:
        ay = self.cmb_ay.currentData()
        yil = int(self.spn_yil.value())
        ozet = self.repo.get_beyanname_ozetleri(self.firma_id, donem_ay=ay, donem_yil=yil)

        satirlar = [
            ("KDV Matrahı (Teslim ve Hizmet Bedeli)", ozet.get("matrah_toplam", 0.0)),
            ("Hesaplanan KDV (391)", ozet.get("hesaplanan_kdv", 0.0)),
            ("İndirilecek KDV (191)", ozet.get("indirilecek_kdv", 0.0)),
            ("Önceki Dönemden Devreden KDV (190)", ozet.get("onceki_devreden_kdv", 0.0)),
            ("Ödenecek KDV", ozet.get("odenecek_kdv", 0.0)),
            ("Sonraki Döneme Devreden KDV", ozet.get("sonraki_devreden_kdv", 0.0)),
            ("Ticari Kâr / Zarar", ozet.get("ticari_kar", 0.0)),
            ("Geçici Vergi Matrahı", ozet.get("gecici_vergi_matrahi", 0.0)),
            ("Hesaplanan Geçici Vergi", ozet.get("hesaplanan_gecici_vergi", 0.0)),
            ("Ödenecek Geçici Vergi", ozet.get("odenecek_gecici_vergi", 0.0)),
        ]
        bold_font = QtGui.QFont()
        bold_font.setBold(True)
        tot_bg = QtGui.QColor(self._hdr_bg)
        tot_fg = QtGui.QColor("#FFFFFF")
        soft_bg = QtGui.QColor(self._light_bg)
        soft_fg = QtGui.QColor(self._hdr_bg)

        self.tbl_kdv.setRowCount(len(satirlar))
        for i, (ad, val) in enumerate(satirlar):
            fval = float(val or 0.0)
            vstr = f"-{fmt_money(abs(fval))}" if fval < -0.004 else fmt_money(fval)
            it0 = QtWidgets.QTableWidgetItem(ad)
            it1 = QtWidgets.QTableWidgetItem(vstr)
            it1.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
            if ad in ("Ödenecek KDV", "Ödenecek Geçici Vergi"):
                for it in (it0, it1):
                    it.setFont(bold_font)
                    it.setBackground(tot_bg)
                    it.setForeground(tot_fg)
            elif ad in ("Sonraki Döneme Devreden KDV", "Ticari Kâr / Zarar"):
                for it in (it0, it1):
                    it.setFont(bold_font)
                    it.setBackground(soft_bg)
                    it.setForeground(soft_fg)
            self.tbl_kdv.setItem(i, 0, it0)
            self.tbl_kdv.setItem(i, 1, it1)

        sgk_rows = ozet.get("muhsgk_sgk_satirlari") or []
        self.tbl_muhsgk.setRowCount(len(sgk_rows))
        for i, s in enumerate(sgk_rows):
            vals = [
                str(s.get("sicil_no") or ""),
                str(s.get("tc_no") or ""),
                str(s.get("ad_soyad") or ""),
                str(s.get("prim_gun") or 0),
                fmt_money(s.get("spek_kazanc") or 0.0),
                fmt_money(float(s.get("sgk_isci") or 0.0) + float(s.get("issizlik_isci") or 0.0)),
                fmt_money(float(s.get("sgk_isveren") or 0.0) + float(s.get("issizlik_isveren") or 0.0)),
                fmt_money(s.get("toplam_prim") or 0.0),
            ]
            for j, val in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(val)
                if j >= 3:
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                self.tbl_muhsgk.setItem(i, j, it)

        muh_gv = float(ozet.get("muhtasar_genel_gv_toplami", 0.0))
        muh_dv = float(ozet.get("muhtasar_dv", 0.0))
        sgk_top = float(ozet.get("sgk_toplam_prim", 0.0))
        self.lbl_muhsgk_ozet.setText(
            f"Bordro: {ozet.get('bordro_sayisi', 0)}  |  Muhtasar GV: {fmt_money(muh_gv)} ₺  |  "
            f"Damga Vergisi: {fmt_money(muh_dv)} ₺  |  Toplam SGK Primi: {fmt_money(sgk_top)} ₺"
        )

        ba_rows = ozet.get("form_ba") or []
        bs_rows = ozet.get("form_bs") or []
        self._fill_babs(self.tbl_ba, ba_rows)
        self._fill_babs(self.tbl_bs, bs_rows)
        self.lbl_babs_ozet.setText(
            f"Form Ba (>=5.000 TL): {len(ba_rows)} | Diğer Ba: {ozet.get('diger_ba_adet', 0)} "
            f"({fmt_money(ozet.get('diger_ba_tutar', 0.0))} ₺)   ||   "
            f"Form Bs (>=5.000 TL): {len(bs_rows)} | Diğer Bs: {ozet.get('diger_bs_adet', 0)} "
            f"({fmt_money(ozet.get('diger_bs_tutar', 0.0))} ₺)"
        )

        od_kdv = float(ozet.get("odenecek_kdv", 0.0))
        dev_kdv = float(ozet.get("sonraki_devreden_kdv", 0.0))
        muh_tot = round(muh_gv + muh_dv + sgk_top, 2)
        od_gec = float(ozet.get("odenecek_gecici_vergi", 0.0))
        tot_yuk = round(od_kdv + muh_tot + od_gec, 2)
        self._bey_kpi["kdv_durum"].setText(
            f"{fmt_money(od_kdv)} ₺ (Ödenecek)" if od_kdv > 0.004 else f"{fmt_money(dev_kdv)} ₺ (Devreden)"
        )
        self._bey_kpi["muhsgk"].setText(f"{fmt_money(muh_tot)} ₺")
        self._bey_kpi["gecici"].setText(f"{fmt_money(od_gec)} ₺")
        self._bey_kpi["toplam_vergi"].setText(f"{fmt_money(tot_yuk)} ₺")

    def _current_kpis(self) -> list[tuple[str, str]]:
        return [
            ("KDV-1 Durumu", self._bey_kpi["kdv_durum"].text()),
            ("MUHSGK (GV+DV+SGK)", self._bey_kpi["muhsgk"].text()),
            ("Ödenecek Geçici Vergi", self._bey_kpi["gecici"].text()),
            ("Toplam Vergi / Prim", self._bey_kpi["toplam_vergi"].text()),
        ]

    def export_pdf(self, file_path: str | None = None) -> str | None:
        from zirvepardus.ui.erp_forms.erp_ux_helpers import export_bilanco_to_pdf, export_table_to_pdf

        firma = self.repo.get_firma(self.firma_id) or {}
        idx = self.tabs.currentIndex()
        kpis = self._current_kpis()
        donem_lbl = f"{self.cmb_ay.currentText()} / {self.spn_yil.value()}"
        if idx == 2:
            return export_bilanco_to_pdf(
                self.tbl_ba,
                self.tbl_bs,
                title=f"Form Ba / Form Bs Bildirimi (VUK 396 — {donem_lbl})",
                firma_info=firma,
                profil=self.profil,
                summary_text=self.lbl_babs_ozet.text(),
                kpis=kpis,
                parent=self,
                file_path=file_path,
            )
        if idx == 1:
            return export_table_to_pdf(
                self.tbl_muhsgk,
                f"MUHSGK Bildirimi ({donem_lbl})",
                default_name="muhsgk_bildirimi",
                firma_info=firma,
                profil=self.profil,
                summary_text=self.lbl_muhsgk_ozet.text(),
                kpis=kpis,
                include_signature=True,
                parent=self,
                file_path=file_path,
            )
        return export_table_to_pdf(
            self.tbl_kdv,
            f"KDV-1 ve Geçici Vergi Özeti ({donem_lbl})",
            default_name="kdv_gecici_vergi",
            firma_info=firma,
            profil=self.profil,
            summary_text=f"Dönem: {donem_lbl}  |  Toplam Vergi ve Prim Yükü: {self._bey_kpi['toplam_vergi'].text()}",
            kpis=kpis,
            include_signature=True,
            parent=self,
            file_path=file_path,
        )

    def export_csv(self, file_path: str | None = None) -> str | None:
        from zirvepardus.ui.erp_forms.erp_ux_helpers import export_table_to_csv

        idx = self.tabs.currentIndex()
        tbl_map = {
            0: (self.tbl_kdv, "kdv_gecici_vergi"),
            1: (self.tbl_muhsgk, "muhsgk_sgk"),
            2: (self.tbl_ba, "form_ba"),
        }
        tbl, ad = tbl_map.get(idx, (self.tbl_kdv, "beyanname"))
        return export_table_to_csv(tbl, default_name=ad, parent=self, file_path=file_path)
