"""Logo Tiger 3 Enterprise için yerel Fatura ve Muhasebe Fişi Browser & Fiş Modülleri.

Zirve Finansman veya Mikro bileşeni içermez; tamamen Logo Tiger 3 görsel dili
(#1B365D lacivert, #E65100 turuncu), Logo tablo/browser düzeni ve Logo F2/Ins
kısayollarıyla çalışır.
"""

from __future__ import annotations

from typing import Any, Callable

from PyQt5 import QtCore, QtGui, QtWidgets

from zirvepardus.db.repository import Repository, fmt_money
from zirvepardus.ui.erp_forms.logo_tiger_forms import (
    _LOGO_STYLE,
    _build_logo_header,
    build_tiger_command_bar,
    build_tiger_status_bar,
)
from zirvepardus.ui.erp_forms.pickers import ErpCariPickerDialog, ErpStokPickerDialog
from zirvepardus.ui.widgets import HesapRehberiDialog

_LOGO_TABLE_CSS = """
QTableWidget {
    background-color: #FFFFFF;
    alternate-background-color: #F8FAFC;
    border: 1px solid #9FB6D4;
    gridline-color: #E2E8F0;
    font-size: 11px;
    selection-background-color: #1B365D;
    selection-color: #FFFFFF;
}
QHeaderView::section {
    background-color: #1B365D;
    color: #FFFFFF;
    font-weight: bold;
    padding: 5px 7px;
    border: 1px solid #2A4A78;
    font-size: 11px;
}
"""


def _logo_banner(title: str, right_widget: QtWidgets.QWidget | None = None) -> QtWidgets.QFrame:
    bar = QtWidgets.QFrame()
    bar.setStyleSheet(
        "QFrame { background: #EEF3FA; border: 1px solid #9FB6D4; border-left: 4px solid #E65100; border-radius: 3px; }"
        "QLabel { background: transparent; border: none; }"
    )
    hl = QtWidgets.QHBoxLayout(bar)
    hl.setContentsMargins(10, 6, 10, 6)
    b = QtWidgets.QLabel("LOGO TIGER 3")
    b.setStyleSheet(
        "background: #1B365D; color: #FFFFFF; font-weight: bold; font-size: 10px; padding: 2px 8px; border-radius: 3px;"
    )
    hl.addWidget(b)
    t = QtWidgets.QLabel(title)
    t.setStyleSheet("color: #1B365D; font-weight: bold; font-size: 12px;")
    hl.addWidget(t)
    hl.addStretch(1)
    if right_widget is not None:
        hl.addWidget(right_widget)
    return bar


def _logo_btn(text: str, accent: bool = False) -> QtWidgets.QPushButton:
    btn = QtWidgets.QPushButton(text)
    btn.setCursor(QtCore.Qt.PointingHandCursor)
    if accent:
        btn.setStyleSheet(
            "QPushButton { background: #E65100; color: #FFFFFF; border: 1px solid #BF360C; "
            "border-radius: 3px; padding: 5px 12px; font-weight: bold; font-size: 11px; }"
            "QPushButton:hover { background: #F57C00; }"
        )
    else:
        btn.setStyleSheet(
            "QPushButton { background: #FFFFFF; color: #1B365D; border: 1px solid #9FB6D4; "
            "border-radius: 3px; padding: 5px 12px; font-weight: bold; font-size: 11px; }"
            "QPushButton:hover { background: #FFF3E0; border-color: #E65100; }"
        )
    return btn


class LogoFaturaFisiDialog(QtWidgets.QDialog):
    """Logo Tiger 3 Enterprise Satış / Alış Fatura Fişi Formu (Profesyonel 8 Sütunlu Fatura Izgarası)."""

    def __init__(
        self,
        repo: Repository,
        firma_id: int,
        default_tur: str = "SATIS",
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.saved_fatura_id: int | None = None
        self._secili_cari: dict[str, Any] | None = None
        self._updating_grid = False

        self.setModal(True)
        self.setMinimumSize(1020, 640)
        self.setStyleSheet(_LOGO_STYLE)
        self.setWindowTitle("Fatura Fişi — Logo Tiger 3 Enterprise")

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(_build_logo_header("SATIŞ / ALIŞ FATURASI", "F1/F10 Malzeme Rehberi  •  F2 Kaydet  •  ESC Vazgeç", module_code="05"))
        root.addWidget(
            build_tiger_command_bar(
                [
                    ("F2 • Kaydet", self._on_save, True),
                    ("[F10] Malzeme Seç", self._open_stok_picker_for_current, False),
                    ("+ Satır", self._append_empty_row, False),
                    ("Vazgeç [Esc]", self.reject, False),
                ]
            )
        )

        body = QtWidgets.QWidget()
        bv = QtWidgets.QVBoxLayout(body)
        bv.setContentsMargins(14, 10, 14, 12)
        bv.setSpacing(10)

        # Başlık Bilgileri Kartı (Logo tarzı Cari Kodu [...] + Ünvanı)
        grp_hdr = QtWidgets.QGroupBox("Fatura Başlık Bilgileri")
        hg = QtWidgets.QGridLayout(grp_hdr)
        hg.setContentsMargins(12, 12, 12, 10)
        hg.setSpacing(8)

        self.cmb_tur = QtWidgets.QComboBox()
        self.cmb_tur.addItem("(08) Toptan Satış Faturası", "SATIS")
        self.cmb_tur.addItem("(01) Satınalma Faturası", "ALIS")
        self.cmb_tur.addItem("(03) Satıştan İade Faturası", "SATIS_IADE")
        self.cmb_tur.addItem("(06) Satınalma İade Faturası", "ALIS_IADE")
        idx_t = self.cmb_tur.findData(default_tur)
        if idx_t >= 0:
            self.cmb_tur.setCurrentIndex(idx_t)

        self.txt_fis_no = QtWidgets.QLineEdit(self.repo.next_fatura_no(self.firma_id, prefix="LGT2026"))
        self.dt_tarih = QtWidgets.QDateEdit(QtCore.QDate.currentDate())
        self.dt_tarih.setCalendarPopup(True)
        self.dt_tarih.setDisplayFormat("dd.MM.yyyy")

        self.txt_cari_kod = QtWidgets.QLineEdit()
        self.txt_cari_kod.setPlaceholderText("Cari Kodu / Ad [F10]")
        self.txt_cari_kod.setFixedWidth(120)
        self.txt_cari_kod.returnPressed.connect(self._resolve_cari_by_code)
        self.txt_cari_kod.installEventFilter(self)

        self._cari_comp_map: dict[str, dict[str, Any]] = {}
        comp_items: list[str] = []
        for c_item in self.repo.list_cariler(self.firma_id):
            c_lbl = f"{c_item['kod']} — {c_item['unvan']}"
            comp_items.append(c_lbl)
            self._cari_comp_map[c_lbl] = c_item
        self._cari_completer = QtWidgets.QCompleter(comp_items, self.txt_cari_kod)
        self._cari_completer.setCaseSensitivity(QtCore.Qt.CaseInsensitive)
        self._cari_completer.setFilterMode(QtCore.Qt.MatchContains)
        self._cari_completer.activated[str].connect(
            lambda txt: QtCore.QTimer.singleShot(
                0, lambda t=txt: self._apply_cari(self._cari_comp_map[t]) if t in self._cari_comp_map else None
            )
        )
        self.txt_cari_kod.setCompleter(self._cari_completer)

        btn_cari_pick = QtWidgets.QPushButton("F10")
        btn_cari_pick.setFixedWidth(40)
        btn_cari_pick.setStyleSheet("padding: 3px 4px; font-weight: bold;")
        btn_cari_pick.setToolTip("Cari Hesap Seç [F10]")
        btn_cari_pick.clicked.connect(self._open_cari_picker)

        self.txt_cari_unvan = QtWidgets.QLineEdit()
        self.txt_cari_unvan.setReadOnly(True)
        self.txt_cari_unvan.setPlaceholderText("Cari hesap ünvanı...")
        self.txt_cari_unvan.setStyleSheet("background: #F8FAFC; color: #1B365D; font-weight: bold;")

        self.lbl_cari_bakiye = QtWidgets.QLabel("Bakiye: 0,00 ₺")
        self.lbl_cari_bakiye.setStyleSheet(
            "background: #EEF3FA; border: 1px solid #9FB6D4; border-radius: 3px; "
            "padding: 2px 7px; font-size: 10.5px; font-weight: bold; color: #1B365D;"
        )

        w_cari = QtWidgets.QWidget()
        hl_c = QtWidgets.QHBoxLayout(w_cari)
        hl_c.setContentsMargins(0, 0, 0, 0)
        hl_c.setSpacing(4)
        hl_c.addWidget(self.txt_cari_kod)
        hl_c.addWidget(btn_cari_pick)
        hl_c.addWidget(self.txt_cari_unvan, 1)
        hl_c.addWidget(self.lbl_cari_bakiye)

        self.txt_ambar = QtWidgets.QLineEdit("MERKEZ")
        self.txt_ozel_kod = QtWidgets.QLineEdit()
        self.txt_ozel_kod.setPlaceholderText("Özel Kod")
        self.txt_aciklama = QtWidgets.QLineEdit()
        self.txt_aciklama.setPlaceholderText("Fatura genel açıklaması...")

        self.cmb_doviz = QtWidgets.QComboBox()
        self.cmb_doviz.addItems(["TRY", "USD", "EUR"])
        self.spn_kur = QtWidgets.QDoubleSpinBox()
        self.spn_kur.setRange(0.0001, 9999.0)
        self.spn_kur.setDecimals(4)
        self.spn_kur.setValue(1.0)
        self.dt_vade = QtWidgets.QDateEdit(QtCore.QDate.currentDate().addDays(30))
        self.dt_vade.setCalendarPopup(True)
        self.dt_vade.setDisplayFormat("dd.MM.yyyy")
        self.cmb_efat_senaryo = QtWidgets.QComboBox()
        self.cmb_efat_senaryo.addItem("TICARIFATURA", "TICARIFATURA")
        self.cmb_efat_senaryo.addItem("TEMELFATURA", "TEMELFATURA")
        self.cmb_efat_senaryo.addItem("EARSIV", "EARSIV")
        self.spn_genel_isk = QtWidgets.QDoubleSpinBox()
        self.spn_genel_isk.setRange(0.0, 99.0)
        self.spn_genel_isk.setSuffix(" %")
        self.spn_genel_isk.valueChanged.connect(self._recalc_totals)

        hg.addWidget(QtWidgets.QLabel("Fatura Türü:"), 0, 0)
        hg.addWidget(self.cmb_tur, 0, 1)
        hg.addWidget(QtWidgets.QLabel("Fiş No:"), 0, 2)
        hg.addWidget(self.txt_fis_no, 0, 3)
        hg.addWidget(QtWidgets.QLabel("Tarih:"), 0, 4)
        hg.addWidget(self.dt_tarih, 0, 5)

        hg.addWidget(QtWidgets.QLabel("Cari Hesap (*):"), 1, 0)
        hg.addWidget(w_cari, 1, 1, 1, 3)
        hg.addWidget(QtWidgets.QLabel("Ambar / Özel Kod:"), 1, 4)
        w_ao = QtWidgets.QWidget()
        hl_ao = QtWidgets.QHBoxLayout(w_ao)
        hl_ao.setContentsMargins(0, 0, 0, 0)
        hl_ao.addWidget(self.txt_ambar)
        hl_ao.addWidget(self.txt_ozel_kod)
        hg.addWidget(w_ao, 1, 5)

        hg.addWidget(QtWidgets.QLabel("Döviz / Kur:"), 2, 0)
        w_dk = QtWidgets.QWidget()
        hl_dk = QtWidgets.QHBoxLayout(w_dk)
        hl_dk.setContentsMargins(0, 0, 0, 0)
        hl_dk.setSpacing(4)
        hl_dk.addWidget(self.cmb_doviz)
        hl_dk.addWidget(self.spn_kur)
        hg.addWidget(w_dk, 2, 1)
        hg.addWidget(QtWidgets.QLabel("Vade / Senaryo:"), 2, 2)
        w_vs = QtWidgets.QWidget()
        hl_vs = QtWidgets.QHBoxLayout(w_vs)
        hl_vs.setContentsMargins(0, 0, 0, 0)
        hl_vs.setSpacing(4)
        hl_vs.addWidget(self.dt_vade)
        hl_vs.addWidget(self.cmb_efat_senaryo)
        hg.addWidget(w_vs, 2, 3)
        hg.addWidget(QtWidgets.QLabel("Genel İsk. %:"), 2, 4)
        hg.addWidget(self.spn_genel_isk, 2, 5)

        hg.addWidget(QtWidgets.QLabel("Açıklama:"), 3, 0)
        hg.addWidget(self.txt_aciklama, 3, 1, 1, 5)
        hg.setColumnStretch(1, 2)
        hg.setColumnStretch(3, 2)
        hg.setColumnStretch(5, 1)
        bv.addWidget(grp_hdr)

        # İlk cariyi varsayılan yükle
        cariler = self.repo.list_cariler(self.firma_id)
        if cariler:
            self._apply_cari(cariler[0])

        # Saf ERP Fatura Satır Izgarası (QComboBox / SpinBox yok!)
        self.tbl = QtWidgets.QTableWidget(0, 8)
        self.tbl.setHorizontalHeaderLabels(
            ["Malzeme Kodu [F10]", "Malzeme Açıklaması", "Miktar", "Birim", "Birim Fiyat", "İsk. %", "KDV %", "Satır Tutarı"]
        )
        self.tbl.setStyleSheet(_LOGO_TABLE_CSS)
        self.tbl.verticalHeader().setVisible(False)
        self.tbl.horizontalHeader().setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
        self.tbl.setColumnWidth(0, 140)
        self.tbl.setColumnWidth(2, 75)
        self.tbl.setColumnWidth(3, 65)
        self.tbl.setColumnWidth(4, 105)
        self.tbl.setColumnWidth(5, 65)
        self.tbl.setColumnWidth(6, 65)
        self.tbl.setColumnWidth(7, 115)
        self.tbl.itemChanged.connect(self._on_cell_changed)
        self.tbl.installEventFilter(self)
        bv.addWidget(self.tbl, 1)

        # Alt Aksiyonlar + Sağ Alt Profesyonel Toplam Kartı
        bottom_row = QtWidgets.QHBoxLayout()
        left_acts = QtWidgets.QVBoxLayout()
        act_btns = QtWidgets.QHBoxLayout()
        btn_pick = _logo_btn("[F10] Malzeme Seç", accent=True)
        btn_add = _logo_btn("+ Satır Ekle")
        btn_del = _logo_btn("- Satır Sil")
        btn_pick.clicked.connect(self._open_stok_picker_for_current)
        btn_add.clicked.connect(self._append_empty_row)
        btn_del.clicked.connect(self._remove_current_row)
        act_btns.addWidget(btn_pick)
        act_btns.addWidget(btn_add)
        act_btns.addWidget(btn_del)
        act_btns.addStretch(1)
        left_acts.addLayout(act_btns)

        lbl_hint = QtWidgets.QLabel(
            "İpucu: Malzeme Kodu hücresine doğrudan kod/barkod yazıp Enter'a basın veya F1/F10 ile rehberden seçin."
        )
        lbl_hint.setWordWrap(True)
        lbl_hint.setStyleSheet("font-size: 10.5px; color: #475569; font-style: italic;")
        left_acts.addWidget(lbl_hint)
        left_acts.addStretch(1)
        bottom_row.addLayout(left_acts, 1)

        # Sağ Alt Toplam Özeti (Brüt / İskonto / KDV / Net Toplam)
        tot_card = QtWidgets.QFrame()
        tot_card.setFixedWidth(340)
        tot_card.setStyleSheet(
            "QFrame { background: #FFFFFF; border: 1px solid #9FB6D4; border-left: 4px solid #E65100; border-radius: 4px; }"
            "QLabel { background: transparent; border: none; font-size: 11px; color: #1E293B; }"
        )
        tfl = QtWidgets.QFormLayout(tot_card)
        tfl.setContentsMargins(12, 8, 12, 8)
        tfl.setSpacing(4)
        self.lbl_brut = QtWidgets.QLabel("0,00 ₺")
        self.lbl_isk = QtWidgets.QLabel("0,00 ₺")
        self.lbl_kdv = QtWidgets.QLabel("0,00 ₺")
        self.lbl_net = QtWidgets.QLabel("0,00 ₺")
        for l_v in (self.lbl_brut, self.lbl_isk, self.lbl_kdv, self.lbl_net):
            l_v.setAlignment(QtCore.Qt.AlignRight)
        self.lbl_net.setStyleSheet("font-size: 13px; font-weight: bold; color: #E65100;")
        tfl.addRow("Brüt Toplam:", self.lbl_brut)
        tfl.addRow("Toplam İskonto:", self.lbl_isk)
        tfl.addRow("KDV Toplamı:", self.lbl_kdv)
        tfl.addRow("NET GENEL TOPLAM:", self.lbl_net)
        bottom_row.addWidget(tot_card)
        bv.addLayout(bottom_row)

        btn_row = QtWidgets.QHBoxLayout()
        btn_row.addStretch(1)
        btn_save = _logo_btn("Kaydet [F2]", accent=True)
        btn_cancel = _logo_btn("Vazgeç [Esc]")
        btn_save.clicked.connect(self._on_save)
        btn_cancel.clicked.connect(self.reject)
        btn_row.addWidget(btn_save)
        btn_row.addWidget(btn_cancel)
        bv.addLayout(btn_row)
        root.addWidget(body, 1)
        root.addWidget(build_tiger_status_bar("Satış / Alış Faturası  •  F1/F10 Rehber  •  F2 Kaydet"))

        QtWidgets.QShortcut(QtGui.QKeySequence("F2"), self, self._on_save)
        QtWidgets.QShortcut(QtGui.QKeySequence("F10"), self, self._open_stok_picker_for_current)
        for _ in range(4):
            self._append_empty_row()
        self.tbl.setCurrentCell(0, 0)

    def eventFilter(self, obj: QtCore.QObject, event: QtCore.QEvent) -> bool:
        if obj is getattr(self, "txt_cari_kod", None) and event.type() == QtCore.QEvent.KeyPress:
            if event.key() in (QtCore.Qt.Key_F1, QtCore.Qt.Key_F10):  # type: ignore[attr-defined]
                self._open_cari_picker()
                return True
        if obj is getattr(self, "tbl", None) and event.type() == QtCore.QEvent.KeyPress:
            k = event.key()  # type: ignore[attr-defined]
            if k in (QtCore.Qt.Key_F1, QtCore.Qt.Key_F10):
                self._open_stok_picker_for_current()
                return True
            if k in (QtCore.Qt.Key_Return, QtCore.Qt.Key_Enter):
                r = self.tbl.currentRow()
                c = self.tbl.currentColumn()
                if r == self.tbl.rowCount() - 1 and c >= 2:
                    self._append_empty_row()
                    self.tbl.setCurrentCell(r + 1, 0)
                    return True
        return super().eventFilter(obj, event)

    def _apply_cari(self, c: dict[str, Any]) -> None:
        self._secili_cari = c
        self.txt_cari_kod.setText(str(c.get("kod") or ""))
        self.txt_cari_unvan.setText(str(c.get("unvan") or ""))
        self.txt_cari_unvan.setCursorPosition(0)
        if hasattr(self, "lbl_cari_bakiye"):
            bak = float(c.get("bakiye") or 0.0)
            yon = c.get("bakiye_yonu") or ""
            risk = float(c.get("risk_limiti") or 0.0)
            asildi = risk > 0 and yon == "(B)" and bak > risk
            self.lbl_cari_bakiye.setText(f"Bakiye: {fmt_money(bak)} ₺ {yon}".strip())
            if asildi:
                self.lbl_cari_bakiye.setStyleSheet(
                    "background: #FEF2F2; border: 1px solid #FCA5A5; border-radius: 3px; "
                    "padding: 2px 7px; font-size: 10.5px; font-weight: bold; color: #B91C1C;"
                )
            else:
                self.lbl_cari_bakiye.setStyleSheet(
                    "background: #EEF3FA; border: 1px solid #9FB6D4; border-radius: 3px; "
                    "padding: 2px 7px; font-size: 10.5px; font-weight: bold; color: #1B365D;"
                )

    def _resolve_cari_by_code(self) -> None:
        from zirvepardus.ui.erp_forms.pickers import smart_match

        q = self.txt_cari_kod.text().strip()
        if not q:
            self._open_cari_picker()
            return
        cariler = self.repo.list_cariler(self.firma_id)
        match = next((c for c in cariler if str(c["kod"]).upper() == q.upper()), None)
        if match:
            self._apply_cari(match)
            return
        fuzzy = [c for c in cariler if smart_match(q, c.get("kod"), c.get("unvan"), c.get("vergi_no"))]
        if len(fuzzy) == 1:
            self._apply_cari(fuzzy[0])
        else:
            self._open_cari_picker(q)

    def _open_cari_picker(self, initial_q: str = "") -> None:
        dlg = ErpCariPickerDialog(self.repo, self.firma_id, profil="LOGO_TIGER", initial_query=initial_q, parent=self)
        if dlg.exec_() == QtWidgets.QDialog.Accepted and dlg.secilen_cari:
            self._apply_cari(dlg.secilen_cari)

    def _open_stok_picker_for_current(self) -> None:
        r = max(0, self.tbl.currentRow())
        cur_txt = self.tbl.item(r, 0).text().strip() if self.tbl.item(r, 0) else ""
        dlg = ErpStokPickerDialog(self.repo, self.firma_id, profil="LOGO_TIGER", initial_query=cur_txt, parent=self)
        if dlg.exec_() == QtWidgets.QDialog.Accepted and dlg.secilen_stok:
            self._apply_stok_to_row(r, dlg.secilen_stok)
            self.tbl.setCurrentCell(r, 2)

    def _append_empty_row(self) -> None:
        self._updating_grid = True
        r = self.tbl.rowCount()
        self.tbl.insertRow(r)
        for c_i in range(8):
            it = QtWidgets.QTableWidgetItem("")
            if c_i in (2, 4, 5, 6, 7):
                it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
            if c_i in (1, 3, 7):
                it.setFlags(it.flags() & ~QtCore.Qt.ItemIsEditable)
            self.tbl.setItem(r, c_i, it)
        self._updating_grid = False

    def _remove_current_row(self) -> None:
        r = self.tbl.currentRow()
        if r >= 0 and self.tbl.rowCount() > 1:
            self.tbl.removeRow(r)
            self._recalc_totals()

    def _apply_stok_to_row(self, r: int, st: dict[str, Any]) -> None:
        self._updating_grid = True
        try:
            tur = self.cmb_tur.currentData()
            fiyat = float(st.get("alis_fiyati", 0.0) if tur in ("ALIS", "SATIS_IADE") else st.get("satis_fiyati", 0.0) or 0.0)
            kdv = float(st.get("kdv_orani", 20.0) or 20.0)
            mevcut_mik = self.tbl.item(r, 2).text().strip() if self.tbl.item(r, 2) else ""
            mik = mevcut_mik or "1"

            it_kod = self.tbl.item(r, 0)
            if it_kod is None:
                it_kod = QtWidgets.QTableWidgetItem()
                self.tbl.setItem(r, 0, it_kod)
            it_kod.setText(str(st["kod"]))
            it_kod.setData(QtCore.Qt.UserRole, st)
            self.tbl.item(r, 1).setText(str(st["ad"]))
            self.tbl.item(r, 2).setText(mik)
            self.tbl.item(r, 3).setText(str(st.get("birim") or "Adet"))
            self.tbl.item(r, 4).setText(f"{fiyat:.2f}")
            if not self.tbl.item(r, 5).text().strip():
                self.tbl.item(r, 5).setText("0")
            self.tbl.item(r, 6).setText(f"{kdv:.0f}")
        finally:
            self._updating_grid = False
        self._recalc_row(r)

    def _on_cell_changed(self, item: QtWidgets.QTableWidgetItem) -> None:
        if self._updating_grid:
            return
        r = item.row()
        c = item.column()
        if c == 0:
            q = item.text().strip()
            if q:
                stoklar = self.repo.list_stoklar(self.firma_id)
                st = next(
                    (
                        s
                        for s in stoklar
                        if str(s["kod"]).upper() == q.upper() or str(s.get("barkod") or "").upper() == q.upper()
                    ),
                    None,
                )
                if not st:
                    from zirvepardus.ui.erp_forms.pickers import smart_match

                    fuzzy = [s for s in stoklar if smart_match(q, s.get("kod"), s.get("barkod"), s.get("ad"))]
                    if len(fuzzy) == 1:
                        st = fuzzy[0]
                if st:
                    self._apply_stok_to_row(r, st)
                    return
        if c in (2, 4, 5, 6):
            self._recalc_row(r)

    @staticmethod
    def _num(item: QtWidgets.QTableWidgetItem | None, default: float = 0.0) -> float:
        if not item:
            return default
        txt = item.text().strip().replace("₺", "").replace("%", "").replace(",", ".")
        try:
            return float(txt) if txt else default
        except ValueError:
            return default

    def _recalc_row(self, r: int) -> None:
        self._updating_grid = True
        try:
            m = self._num(self.tbl.item(r, 2), 0.0)
            f = self._num(self.tbl.item(r, 4), 0.0)
            isk = self._num(self.tbl.item(r, 5), 0.0)
            kdv = self._num(self.tbl.item(r, 6), 20.0)
            brut = round(m * f, 2)
            isk_t = round(brut * isk / 100.0, 2)
            matrah = round(brut - isk_t, 2)
            kt = round(matrah * kdv / 100.0, 2)
            if self.tbl.item(r, 7):
                self.tbl.item(r, 7).setText(fmt_money(matrah + kt) if m > 0 or f > 0 else "")
        finally:
            self._updating_grid = False
        self._recalc_totals()

    def _recalc_totals(self) -> None:
        brut_sum = 0.0
        isk_sum = 0.0
        kdv_sum = 0.0
        for r in range(self.tbl.rowCount()):
            st = self.tbl.item(r, 0).data(QtCore.Qt.UserRole) if self.tbl.item(r, 0) else None
            m = self._num(self.tbl.item(r, 2), 0.0)
            f = self._num(self.tbl.item(r, 4), 0.0)
            if not st and m <= 0 and f <= 0:
                continue
            isk = self._num(self.tbl.item(r, 5), 0.0)
            kdv = self._num(self.tbl.item(r, 6), 20.0)
            b = round(m * f, 2)
            it = round(b * isk / 100.0, 2)
            mt = round(b - it, 2)
            kt = round(mt * kdv / 100.0, 2)
            brut_sum += b
            isk_sum += it
            kdv_sum += kt
        gen_isk_oran = float(self.spn_genel_isk.value()) if hasattr(self, "spn_genel_isk") else 0.0
        ara_toplam = round(brut_sum - isk_sum, 2)
        if gen_isk_oran > 0 and ara_toplam > 0:
            gen_isk_tutar = round(ara_toplam * gen_isk_oran / 100.0, 2)
            carpan = max(0.0, 1.0 - gen_isk_oran / 100.0)
            isk_sum = round(isk_sum + gen_isk_tutar, 2)
            kdv_sum = round(kdv_sum * carpan, 2)
        net = round(brut_sum - isk_sum + kdv_sum, 2)
        self.lbl_brut.setText(f"{fmt_money(brut_sum)} ₺")
        self.lbl_isk.setText(f"{fmt_money(isk_sum)} ₺")
        self.lbl_kdv.setText(f"{fmt_money(kdv_sum)} ₺")
        self.lbl_net.setText(f"{fmt_money(net)} ₺")

    def _on_save(self) -> None:
        if not self._secili_cari:
            self._resolve_cari_by_code()
        if not self._secili_cari:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Cari Seçilmedi", "Lütfen geçerli bir Cari Hesap seçiniz.")
            return
        kalemler: list[dict[str, Any]] = []
        for r in range(self.tbl.rowCount()):
            kod = self.tbl.item(r, 0).text().strip() if self.tbl.item(r, 0) else ""
            st = self.tbl.item(r, 0).data(QtCore.Qt.UserRole) if self.tbl.item(r, 0) else None
            m = self._num(self.tbl.item(r, 2), 0.0)
            if not kod or m <= 0:
                continue
            kalemler.append(
                {
                    "stok_id": int(st["id"]) if isinstance(st, dict) else None,
                    "stok_kodu": kod,
                    "stok_adi": (self.tbl.item(r, 1).text().strip() if self.tbl.item(r, 1) else "") or kod,
                    "miktar": m,
                    "birim": (self.tbl.item(r, 3).text().strip() if self.tbl.item(r, 3) else "") or "Adet",
                    "birim_fiyat": self._num(self.tbl.item(r, 4), 0.0),
                    "iskonto_orani": self._num(self.tbl.item(r, 5), 0.0),
                    "kdv_orani": self._num(self.tbl.item(r, 6), 20.0),
                }
            )
        try:
            self.saved_fatura_id = self.repo.save_fatura(
                firma_id=self.firma_id,
                fatura_no=self.txt_fis_no.text().strip() or self.repo.next_fatura_no(self.firma_id, "LGT2026"),
                fatura_turu=self.cmb_tur.currentData(),
                tarih=self.dt_tarih.date().toString("yyyy-MM-dd"),
                cari_id=int(self._secili_cari["id"]),
                kalemler=kalemler,
                aciklama=self.txt_aciklama.text().strip() or "Logo Fatura Fişi",
                depo_kodu=self.txt_ambar.text().strip() or "MERKEZ",
            )
            self.accept()
        except Exception as exc:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Fatura Hatası", str(exc))


class LogoFaturaBrowser(QtWidgets.QWidget):
    """Logo Tiger 3 Faturalar Browser Ekranı."""

    veri_degisti = QtCore.pyqtSignal()

    def __init__(self, repo: Repository, firma_id: int, close_cb: Callable[[], None], parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.close_cb = close_cb

        vbox = QtWidgets.QVBoxLayout(self)
        vbox.setContentsMargins(8, 8, 8, 8)
        vbox.setSpacing(6)
        flt_w = QtWidgets.QWidget()
        fl = QtWidgets.QHBoxLayout(flt_w)
        fl.setContentsMargins(0, 0, 0, 0)
        fl.setSpacing(6)
        self.txt_ara = QtWidgets.QLineEdit()
        self.txt_ara.setPlaceholderText("Fatura No / Cari ara...")
        self.txt_ara.setFixedWidth(210)
        self.txt_ara.textChanged.connect(self.refresh_all)
        self.cmb_filtre = QtWidgets.QComboBox()
        self.cmb_filtre.addItem("Tüm Faturalar", "TUMU")
        self.cmb_filtre.addItem("Satış Faturaları", "SATIS")
        self.cmb_filtre.addItem("Satınalma Faturaları", "ALIS")
        self.cmb_filtre.currentIndexChanged.connect(self.refresh_all)
        fl.addWidget(self.txt_ara)
        fl.addWidget(self.cmb_filtre)
        vbox.addWidget(_logo_banner("Faturalar (Satınalma & Satış)", flt_w))

        from zirvepardus.ui.erp_forms.irsaliye_cek_modules import _erp_kpi_strip

        kpi_row, self._fat_kpi = _erp_kpi_strip(
            [
                ("satis_toplam", "SATIŞ FATURALARI", "#1B365D"),
                ("alis_toplam", "ALIŞ FATURALARI", "#E65100"),
                ("kdv_toplam", "TOPLAM KDV", "#0F766E"),
                ("evrak_adedi", "TOPLAM FATURA ADEDİ", "#1D4ED8"),
            ]
        )
        vbox.addLayout(kpi_row)

        self.table = QtWidgets.QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(["Tarih", "Fiş No", "Fatura Türü", "Cari Ünvanı", "Ara Toplam", "KDV", "Net Toplam"])
        self.table.setStyleSheet(_LOGO_TABLE_CSS)
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(3, QtWidgets.QHeaderView.Stretch)
        self.table.doubleClicked.connect(self._inspect_selected)
        self.table.itemSelectionChanged.connect(self._update_fatura_detay)
        self.table.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self._on_context_menu)
        vbox.addWidget(self.table, 1)

        self.lbl_fatura_detay = QtWidgets.QLabel("Seçili Fatura: Henüz satır seçilmedi.")
        self.lbl_fatura_detay.setStyleSheet(
            "background: #F8FAFC; border: 1px solid #CBD5E1; border-left: 4px solid #1B365D; "
            "padding: 5px 12px; font-size: 11px; color: #1E293B;"
        )
        vbox.addWidget(self.lbl_fatura_detay)

        self.lbl_ozet = QtWidgets.QLabel("Fatura özetleri yükleniyor...")
        self.lbl_ozet.setStyleSheet(
            "background: #EEF2F6; border: 1px solid #CBD5E1; border-left: 4px solid #E65100; "
            "padding: 6px 12px; font-weight: bold; font-size: 11px; color: #1B365D;"
        )
        vbox.addWidget(self.lbl_ozet)

        act = QtWidgets.QHBoxLayout()
        btn_s = _logo_btn("Yeni Satış Faturası [Ins]", accent=True)
        btn_a = _logo_btn("Yeni Alış Faturası")
        btn_tah = _logo_btn("Hızlı Tahsilat / Ödeme")
        btn_xml = _logo_btn("e-Fatura UBL XML")
        btn_pdf = _logo_btn("PDF / Yazdır [Ctrl+P]")
        btn_csv = _logo_btn("Excel / CSV [Ctrl+E]")
        btn_d = _logo_btn("Faturayı Çıkar")
        btn_c = _logo_btn("Kapat [Esc]")

        btn_s.clicked.connect(lambda: self._open_fis("SATIS"))
        btn_a.clicked.connect(lambda: self._open_fis("ALIS"))
        btn_tah.clicked.connect(self.open_tahsilat_for_selected)
        btn_xml.clicked.connect(lambda: self.export_ubl_xml())
        btn_pdf.clicked.connect(lambda: self.export_pdf())
        btn_csv.clicked.connect(lambda: self.export_csv())
        btn_d.clicked.connect(self._delete_selected)
        btn_c.clicked.connect(self.close_cb)
        for b in (btn_s, btn_a, btn_tah, btn_xml, btn_pdf, btn_csv, btn_d):
            act.addWidget(b)
        act.addStretch(1)
        act.addWidget(btn_c)
        vbox.addLayout(act)
        self.refresh_all()

    def export_ubl_xml(self, file_path: str | None = None) -> str | None:
        from pathlib import Path

        r = self.table.currentRow()
        if r < 0 or not self.table.item(r, 0):
            if self.table.rowCount() == 0 or not self.table.item(0, 0):
                return None
            r = 0
        fid = self.table.item(r, 0).data(QtCore.Qt.UserRole)
        if not fid:
            return None
        xml_text = self.repo.generate_ubl_xml(int(fid))
        target = file_path
        if not target:
            fno = str(self.table.item(r, 1).text() if self.table.item(r, 1) else f"fatura_{fid}")
            selected, _ = QtWidgets.QFileDialog.getSaveFileName(
                self, "e-Fatura UBL-TR XML Kaydet", f"{fno}.xml", "XML Dosyası (*.xml);;Tüm Dosyalar (*)"
            )
            if not selected:
                return None
            target = selected if selected.lower().endswith(".xml") else f"{selected}.xml"
        Path(target).write_text(xml_text, encoding="utf-8")
        return str(target)

    def export_pdf(self, file_path: str | None = None) -> str | None:
        from zirvepardus.ui.erp_forms.erp_ux_helpers import export_table_to_pdf

        firma = self.repo.get_firma(self.firma_id) or {}
        kpis = [
            ("Satış Faturaları", self._fat_kpi["satis_toplam"].text()),
            ("Alış Faturaları", self._fat_kpi["alis_toplam"].text()),
            ("Toplam KDV", self._fat_kpi["kdv_toplam"].text()),
            ("Evrak Adedi", self._fat_kpi["evrak_adedi"].text()),
        ]
        return export_table_to_pdf(
            self.table,
            "Faturalar Listesi (Satınalma ve Satış)",
            default_name="logo_faturalar",
            firma_info=firma,
            profil="LOGO_TIGER",
            summary_text=self.lbl_ozet.text(),
            kpis=kpis,
            include_signature=True,
            parent=self,
            file_path=file_path,
        )

    def export_csv(self, file_path: str | None = None) -> str | None:
        from zirvepardus.ui.erp_forms.erp_ux_helpers import export_table_to_csv

        return export_table_to_csv(self.table, "logo_faturalar", parent=self, file_path=file_path)

    def _inspect_selected(self) -> None:
        r = self.table.currentRow()
        if r < 0 or not self.table.item(r, 0):
            return
        fid = self.table.item(r, 0).data(QtCore.Qt.UserRole)
        if not fid:
            return
        from zirvepardus.ui.erp_forms.erp_ux_helpers import ErpEvrakDetayDialog

        ErpEvrakDetayDialog(self.repo, self.firma_id, "FATURA", int(fid), profil="LOGO_TIGER", parent=self).exec_()

    def _on_context_menu(self, pos: QtCore.QPoint) -> None:
        m = QtWidgets.QMenu(self)
        m.addAction("İncele / Detay Göster", self._inspect_selected)
        m.addAction("Hızlı Tahsilat / Ödeme Fişi", self.open_tahsilat_for_selected)
        m.addAction("Yeni Satış Faturası [Ins]", lambda: self._open_fis("SATIS"))
        m.addAction("Yeni Alış Faturası", lambda: self._open_fis("ALIS"))
        m.addSeparator()
        m.addAction("Yenile [F5]", self.refresh_all)
        m.addAction("Excel / CSV Dışa Aktar [Ctrl+E]", self.export_csv)
        m.addAction("Faturayı Çıkar", self._delete_selected)
        m.exec_(self.table.viewport().mapToGlobal(pos))

    def _update_fatura_detay(self) -> None:
        r = self.table.currentRow()
        if r < 0 or not self.table.item(r, 0):
            self.lbl_fatura_detay.setText("Seçili Fatura: Henüz satır seçilmedi.")
            return
        fno = self.table.item(r, 1).text() if self.table.item(r, 1) else "-"
        ftur = self.table.item(r, 2).text() if self.table.item(r, 2) else "-"
        cari = self.table.item(r, 3).text() if self.table.item(r, 3) else "-"
        net = self.table.item(r, 6).text() if self.table.item(r, 6) else "0,00"
        self.lbl_fatura_detay.setText(f"Seçili Fatura: [{fno}] ({ftur})  •  Cari: {cari}  •  Net Toplam: {net} ₺")

    def open_tahsilat_for_selected(self) -> None:
        r = self.table.currentRow()
        if r < 0 or not self.table.item(r, 0):
            return
        fid = self.table.item(r, 0).data(QtCore.Qt.UserRole)
        if not fid:
            return
        fat = self.repo.get_fatura_detay(int(fid))
        if not fat:
            return
        from zirvepardus.ui.erp_forms.logo_tiger_forms import LogoKasaFisiForm

        ftur = str(fat.get("fatura_turu") or "").upper()
        kasa_tur = "TAHSILAT" if "SATIS" in ftur else "TEDIYE"
        dlg = LogoKasaFisiForm(self.repo, self.firma_id, parent=self, default_tur=kasa_tur)
        if fat.get("cari_id"):
            for c in self.repo.list_cariler(self.firma_id):
                if int(c["id"]) == int(fat["cari_id"]):
                    dlg.w_cari.apply_cari(c)
                    break
        dlg.spn_tutar.setValue(float(fat.get("genel_toplam") or 0.0))
        dlg.txt_ack.setText(f"{fat.get('fatura_no', '')} nolu fatura mahsubu")
        if dlg.exec_() == QtWidgets.QDialog.Accepted:
            self.refresh_all()
            self.veri_degisti.emit()

    def _open_fis(self, tur: str) -> None:
        dlg = LogoFaturaFisiDialog(self.repo, self.firma_id, default_tur=tur, parent=self)
        if dlg.exec_() == QtWidgets.QDialog.Accepted:
            self.refresh_all()
            self.veri_degisti.emit()

    def _delete_selected(self) -> None:
        r = self.table.currentRow()
        if r < 0 or not self.table.item(r, 0):
            return
        fid = self.table.item(r, 0).data(QtCore.Qt.UserRole)
        if fid:
            self.repo.delete_fatura(int(fid))
            self.refresh_all()
            self.veri_degisti.emit()

    def refresh_all(self) -> None:
        rows = self.repo.list_faturalar(self.firma_id, fatura_turu=self.cmb_filtre.currentData())
        q = self.txt_ara.text().strip().lower()
        if q:
            rows = [
                f for f in rows
                if q in str(f.get("fatura_no") or "").lower()
                or q in str(f.get("cari_kodu") or "").lower()
                or q in str(f.get("cari_unvan") or "").lower()
            ]
        self.table.setSortingEnabled(False)
        self.table.setRowCount(len(rows))
        satis_tot = alis_tot = kdv_tot = 0.0
        for i, f in enumerate(rows):
            ftur = str(f.get("fatura_turu") or "").upper()
            gtot = float(f.get("genel_toplam", 0.0))
            kdv = float(f.get("kdv_toplam", 0.0))
            kdv_tot += kdv
            if "SATIS" in ftur:
                satis_tot += gtot
            else:
                alis_tot += gtot
            vals = [
                f.get("tarih") or "",
                f.get("fatura_no") or "",
                f.get("fatura_turu") or "",
                f"{f.get('cari_kodu', '')} - {f.get('cari_unvan', '')}",
                fmt_money(f.get("ara_toplam", 0.0)),
                fmt_money(kdv),
                fmt_money(gtot),
            ]
            for j, v in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(str(v))
                if j == 0:
                    it.setData(QtCore.Qt.UserRole, int(f["id"]))
                if j >= 4:
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                self.table.setItem(i, j, it)
        self.table.setSortingEnabled(True)
        self._fat_kpi["satis_toplam"].setText(f"{fmt_money(satis_tot)} ₺")
        self._fat_kpi["alis_toplam"].setText(f"{fmt_money(alis_tot)} ₺")
        self._fat_kpi["kdv_toplam"].setText(f"{fmt_money(kdv_tot)} ₺")
        self._fat_kpi["evrak_adedi"].setText(f"{len(rows)} Adet")
        self.lbl_ozet.setText(
            f"Fatura: {len(rows)}  |  Satış: {fmt_money(satis_tot)} ₺  |  "
            f"Alış: {fmt_money(alis_tot)} ₺  |  Toplam KDV: {fmt_money(kdv_tot)} ₺"
        )


class LogoMuhasebeFisiDialog(QtWidgets.QDialog):
    """Logo Tiger 3 Muhasebe Fişi (Mahsup / Tahsil / Tediye / Açılış)."""

    def __init__(
        self,
        repo: Repository,
        firma_id: int,
        default_tur: str = "MAHSUP",
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.saved_fis_id: int | None = None

        self.setModal(True)
        self.setMinimumSize(900, 540)
        self.setStyleSheet(_LOGO_STYLE)
        self.setWindowTitle("Muhasebe Fişi — Logo Tiger 3 Enterprise")

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(_build_logo_header("MUHASEBE FİŞİ", "F1 Hesap Rehberi  •  F2 Kaydet  •  ESC Vazgeç", module_code="08"))
        root.addWidget(
            build_tiger_command_bar(
                [
                    ("F2 • Kaydet", self._on_save, True),
                    ("F1 • Hesap Rehberi", self._pick_hesap, False),
                    ("F6 • Şablon Uygula", self.apply_selected_template, False),
                    ("Vazgeç [Esc]", self.reject, False),
                ]
            )
        )

        body = QtWidgets.QWidget()
        bv = QtWidgets.QVBoxLayout(body)
        bv.setContentsMargins(14, 10, 14, 12)
        bv.setSpacing(10)

        grp = QtWidgets.QGroupBox("Fiş Başlık")
        hg = QtWidgets.QGridLayout(grp)
        hg.setContentsMargins(12, 12, 12, 10)
        hg.setSpacing(8)
        self.cmb_tur = QtWidgets.QComboBox()
        for kod, ad in [("MAHSUP", "Mahsup Fişi"), ("TAHSIL", "Tahsil Fişi"), ("TEDIYE", "Tediye Fişi"), ("ACILIS", "Açılış Fişi")]:
            self.cmb_tur.addItem(ad, kod)
        idx = self.cmb_tur.findData(default_tur)
        if idx >= 0:
            self.cmb_tur.setCurrentIndex(idx)
        self.spn_fis_no = QtWidgets.QSpinBox()
        self.spn_fis_no.setRange(1, 999_999)
        self.spn_fis_no.setValue(self.repo.next_fis_no(self.firma_id))
        self.dt_tarih = QtWidgets.QDateEdit(QtCore.QDate.currentDate())
        self.dt_tarih.setCalendarPopup(True)
        self.dt_tarih.setDisplayFormat("dd.MM.yyyy")
        self.txt_ack = QtWidgets.QLineEdit()
        self.txt_ack.setPlaceholderText("Fiş genel açıklaması...")

        hg.addWidget(QtWidgets.QLabel("Fiş Türü:"), 0, 0)
        hg.addWidget(self.cmb_tur, 0, 1)
        hg.addWidget(QtWidgets.QLabel("Fiş No:"), 0, 2)
        hg.addWidget(self.spn_fis_no, 0, 3)
        hg.addWidget(QtWidgets.QLabel("Tarih:"), 0, 4)
        hg.addWidget(self.dt_tarih, 0, 5)
        hg.addWidget(QtWidgets.QLabel("Açıklama:"), 1, 0)
        hg.addWidget(self.txt_ack, 1, 1, 1, 5)
        bv.addWidget(grp)

        self.tbl = QtWidgets.QTableWidget(2, 5)
        self.tbl.setHorizontalHeaderLabels(["Hesap Kodu [F1]", "Hesap Adı", "Satır Açıklaması", "Borç (TL)", "Alacak (TL)"])
        self.tbl.setStyleSheet(_LOGO_TABLE_CSS)
        self.tbl.verticalHeader().setVisible(False)
        hh = self.tbl.horizontalHeader()
        hh.setSectionResizeMode(2, QtWidgets.QHeaderView.Stretch)
        self.tbl.setColumnWidth(0, 145)
        self.tbl.setColumnWidth(1, 185)
        self.tbl.setColumnWidth(3, 125)
        self.tbl.setColumnWidth(4, 125)
        self.tbl.itemChanged.connect(self._on_tbl_item_changed)
        bv.addWidget(self.tbl, 1)

        sat_bar = QtWidgets.QHBoxLayout()
        btn_add = _logo_btn("+ Satır")
        btn_del_row = _logo_btn("- Satır")
        btn_dup = _logo_btn("Kopyala [F4]")
        btn_f1 = _logo_btn("Hesap [F1]")
        self.cmb_kdv_oran = QtWidgets.QComboBox()
        for k_lbl, k_val in [("%20", 20.0), ("%10", 10.0), ("%1", 1.0)]:
            self.cmb_kdv_oran.addItem(k_lbl, k_val)
        self.cmb_kdv_oran.setFixedWidth(68)
        btn_kdv = _logo_btn("KDV Ayır [Ctrl+K]")
        btn_denge = _logo_btn("Dengele [Alt+D]")
        btn_ters = _logo_btn("Ters Çevir [Ctrl+T]")
        btn_add.clicked.connect(lambda: self.tbl.insertRow(self.tbl.rowCount()))
        btn_del_row.clicked.connect(self._remove_row)
        btn_dup.clicked.connect(self.duplicate_current_row)
        btn_f1.clicked.connect(self._pick_hesap)
        btn_kdv.clicked.connect(lambda: self.split_kdv_current_row())
        btn_denge.clicked.connect(self._dengele_satir)
        btn_ters.clicked.connect(self.reverse_all_rows)
        for w_item in (btn_add, btn_del_row, btn_dup, btn_f1, self.cmb_kdv_oran, btn_kdv, btn_denge, btn_ters):
            sat_bar.addWidget(w_item)
        sat_bar.addStretch(1)
        bv.addLayout(sat_bar)

        from zirvepardus.ui.erp_forms.smmm_fis_tools import SMMM_SABLONLAR

        sab_bar = QtWidgets.QHBoxLayout()
        sab_bar.addWidget(QtWidgets.QLabel("SMMM Fiş Şablonu:"))
        self.cmb_sablon = QtWidgets.QComboBox()
        self.cmb_sablon.setMinimumWidth(250)
        for s_kod, s_ad, _, _ in SMMM_SABLONLAR:
            self.cmb_sablon.addItem(s_ad, s_kod)
        sab_bar.addWidget(self.cmb_sablon)
        sab_bar.addWidget(QtWidgets.QLabel("Tutar:"))
        self.spn_sablon_tutar = QtWidgets.QDoubleSpinBox()
        self.spn_sablon_tutar.setRange(1.0, 99999999.0)
        self.spn_sablon_tutar.setDecimals(2)
        self.spn_sablon_tutar.setValue(12000.0)
        self.spn_sablon_tutar.setSuffix(" ₺")
        self.spn_sablon_tutar.setFixedWidth(135)
        sab_bar.addWidget(self.spn_sablon_tutar)
        btn_sab = _logo_btn("Şablonu Uygula [F6]", accent=True)
        btn_sab.clicked.connect(self.apply_selected_template)
        sab_bar.addWidget(btn_sab)
        sab_bar.addStretch(1)
        bv.addLayout(sab_bar)

        self.lbl_audit = QtWidgets.QLabel("SMMM Denetim: Fiş satırları bekleniyor.")
        self.lbl_audit.setStyleSheet(
            "background: #F8FAFC; border: 1px solid #CBD5E1; border-left: 4px solid #64748B; "
            "padding: 5px 10px; font-size: 11px; color: #334155;"
        )
        bv.addWidget(self.lbl_audit)

        btn_row = QtWidgets.QHBoxLayout()
        self.lbl_balance = QtWidgets.QLabel("Borç: 0,00 ₺  |  Alacak: 0,00 ₺  |  Fark: 0,00 ₺")
        self.lbl_balance.setStyleSheet(
            "background: #EEF3FA; border: 1px solid #9FB6D4; border-left: 4px solid #E65100; "
            "padding: 6px 12px; font-weight: bold; color: #1B365D;"
        )
        btn_row.addWidget(self.lbl_balance)
        btn_row.addStretch(1)
        btn_save = _logo_btn("Kaydet [F2]", accent=True)
        btn_cancel = _logo_btn("Vazgeç [Esc]")
        btn_save.clicked.connect(self._on_save)
        btn_cancel.clicked.connect(self.reject)
        btn_row.addWidget(btn_save)
        btn_row.addWidget(btn_cancel)
        bv.addLayout(btn_row)
        root.addWidget(body, 1)
        root.addWidget(build_tiger_status_bar("Muhasebe Fişi  •  F1 Hesap Rehberi  •  F2 Kaydet  •  F6 SMMM Şablon"))

        QtWidgets.QShortcut(QtGui.QKeySequence("F1"), self, self._pick_hesap)
        QtWidgets.QShortcut(QtGui.QKeySequence("F2"), self, self._on_save)
        QtWidgets.QShortcut(QtGui.QKeySequence("F4"), self, self.duplicate_current_row)
        QtWidgets.QShortcut(QtGui.QKeySequence("F6"), self, self.apply_selected_template)
        QtWidgets.QShortcut(QtGui.QKeySequence("Ctrl+K"), self, lambda: self.split_kdv_current_row())
        QtWidgets.QShortcut(QtGui.QKeySequence("Ctrl+T"), self, self.reverse_all_rows)
        QtWidgets.QShortcut(QtGui.QKeySequence("Alt+D"), self, self._dengele_satir)
        QtWidgets.QShortcut(QtGui.QKeySequence("Ctrl+B"), self, self._dengele_satir)
        self._recalc()

    def _on_tbl_item_changed(self, item: QtWidgets.QTableWidgetItem) -> None:
        if item.column() == 0:
            kod = item.text().strip()
            if kod:
                h = self.repo.get_hesap(self.firma_id, kod)
                ad_txt = str(h["ad"]) if h else "Tanımsız Hesap!"
                self.tbl.blockSignals(True)
                self.tbl.setItem(item.row(), 1, QtWidgets.QTableWidgetItem(ad_txt))
                self.tbl.blockSignals(False)
        self._recalc()

    def apply_selected_template(self) -> int:
        from zirvepardus.ui.erp_forms.smmm_fis_tools import build_smmm_template_rows

        kod = str(self.cmb_sablon.currentData() or "OFIS")
        tutar = float(self.spn_sablon_tutar.value())
        res = build_smmm_template_rows(self.repo, self.firma_id, kod, tutar=tutar)
        rows = res["satirlar"]
        idx_tur = self.cmb_tur.findData(res["fis_turu"])
        if idx_tur >= 0:
            self.cmb_tur.setCurrentIndex(idx_tur)
        if not self.txt_ack.text().strip() or self.txt_ack.text().strip().startswith("Aylık") or self.txt_ack.text().strip().startswith("KDV"):
            self.txt_ack.setText(res["aciklama"])
        self.tbl.blockSignals(True)
        self.tbl.setRowCount(len(rows))
        for i, row in enumerate(rows):
            self.tbl.setItem(i, 0, QtWidgets.QTableWidgetItem(row["hesap_kodu"]))
            self.tbl.setItem(i, 1, QtWidgets.QTableWidgetItem(row["hesap_adi"]))
            self.tbl.setItem(i, 2, QtWidgets.QTableWidgetItem(row["aciklama"]))
            b = float(row["borc"])
            a = float(row["alacak"])
            self.tbl.setItem(i, 3, QtWidgets.QTableWidgetItem(f"{b:.2f}" if b > 0 else ""))
            self.tbl.setItem(i, 4, QtWidgets.QTableWidgetItem(f"{a:.2f}" if a > 0 else ""))
        self.tbl.blockSignals(False)
        self._recalc()
        return len(rows)

    def reverse_all_rows(self) -> int:
        cnt = 0
        self.tbl.blockSignals(True)
        for r in range(self.tbl.rowCount()):
            b_txt = self.tbl.item(r, 3).text() if self.tbl.item(r, 3) else ""
            a_txt = self.tbl.item(r, 4).text() if self.tbl.item(r, 4) else ""
            if b_txt or a_txt:
                self.tbl.setItem(r, 3, QtWidgets.QTableWidgetItem(a_txt))
                self.tbl.setItem(r, 4, QtWidgets.QTableWidgetItem(b_txt))
                cnt += 1
        self.tbl.blockSignals(False)
        self._recalc()
        return cnt

    def duplicate_current_row(self) -> int:
        r = self.tbl.currentRow()
        if r < 0:
            r = 0
        if self.tbl.rowCount() == 0:
            return 0
        self.tbl.blockSignals(True)
        new_r = r + 1
        self.tbl.insertRow(new_r)
        for c in range(self.tbl.columnCount()):
            src = self.tbl.item(r, c)
            self.tbl.setItem(new_r, c, QtWidgets.QTableWidgetItem(src.text() if src else ""))
        self.tbl.blockSignals(False)
        self._recalc()
        return new_r

    def split_kdv_current_row(self, kdv_orani: float | None = None) -> bool:
        if kdv_orani is None or isinstance(kdv_orani, bool):
            kdv_orani = float(self.cmb_kdv_oran.currentData() or 20.0)
        r = self.tbl.currentRow()
        if r < 0:
            r = 0
        if r >= self.tbl.rowCount():
            return False
        try:
            brut = float((self.tbl.item(r, 3).text() if self.tbl.item(r, 3) else "0").replace(",", ".") or 0.0)
        except ValueError:
            brut = 0.0
        if brut <= 0:
            return False
        matrah = round(brut / (1.0 + kdv_orani / 100.0), 2)
        kdv = round(brut - matrah, 2)
        oran_int = int(round(kdv_orani))
        kdv_kod = f"191.{oran_int:02d}"
        from zirvepardus.ui.erp_forms.smmm_fis_tools import ensure_smmm_account

        hesap = ensure_smmm_account(self.repo, self.firma_id, kdv_kod)
        kdv_ad = str(hesap["ad"]) if hesap else f"%{oran_int} İndirilecek KDV"
        self.tbl.blockSignals(True)
        self.tbl.setItem(r, 3, QtWidgets.QTableWidgetItem(f"{matrah:.2f}"))
        nr = r + 1
        self.tbl.insertRow(nr)
        self.tbl.setItem(nr, 0, QtWidgets.QTableWidgetItem(kdv_kod))
        self.tbl.setItem(nr, 1, QtWidgets.QTableWidgetItem(kdv_ad))
        self.tbl.setItem(nr, 2, QtWidgets.QTableWidgetItem(f"Otomatik Ayrılan %{oran_int} KDV"))
        self.tbl.setItem(nr, 3, QtWidgets.QTableWidgetItem(f"{kdv:.2f}"))
        self.tbl.setItem(nr, 4, QtWidgets.QTableWidgetItem(""))
        self.tbl.blockSignals(False)
        self._recalc()
        return True

    def _remove_row(self) -> None:
        r = self.tbl.currentRow()
        if r >= 0 and self.tbl.rowCount() > 1:
            self.tbl.removeRow(r)
            self._recalc()

    def _dengele_satir(self) -> None:
        tb = ta = 0.0
        for row in range(self.tbl.rowCount()):
            try:
                tb += float((self.tbl.item(row, 3).text() if self.tbl.item(row, 3) else "0").replace(",", ".") or 0.0)
            except ValueError:
                pass
            try:
                ta += float((self.tbl.item(row, 4).text() if self.tbl.item(row, 4) else "0").replace(",", ".") or 0.0)
            except ValueError:
                pass
        fark = round(tb - ta, 2)
        if abs(fark) < 0.005:
            return
        if self.tbl.rowCount() == 0:
            self.tbl.insertRow(0)
        r = self.tbl.currentRow()
        if r < 0:
            r = self.tbl.rowCount() - 1
        col = 4 if fark > 0 else 3
        try:
            cur = float((self.tbl.item(r, col).text() if self.tbl.item(r, col) else "0").replace(",", ".") or 0.0)
        except ValueError:
            cur = 0.0
        yeni = round(cur + abs(fark), 2)
        self.tbl.blockSignals(True)
        self.tbl.setItem(r, col, QtWidgets.QTableWidgetItem(f"{yeni:.2f}"))
        self.tbl.blockSignals(False)
        self._recalc()

    def _pick_hesap(self) -> None:
        r = max(0, self.tbl.currentRow())
        cur_txt = self.tbl.item(r, 0).text().strip() if self.tbl.item(r, 0) else ""
        dlg = HesapRehberiDialog(self.repo, self.firma_id, baslangic_arama=cur_txt, parent=self)
        if dlg.exec_() == QtWidgets.QDialog.Accepted and dlg.secilen_hesap:
            self.tbl.blockSignals(True)
            self.tbl.setItem(r, 0, QtWidgets.QTableWidgetItem(dlg.secilen_hesap["kod"]))
            self.tbl.setItem(r, 1, QtWidgets.QTableWidgetItem(dlg.secilen_hesap["ad"]))
            self.tbl.blockSignals(False)

    def _recalc(self) -> None:
        from zirvepardus.ui.erp_forms.smmm_fis_tools import audit_voucher_rows

        rows_data: list[dict[str, Any]] = []
        for r in range(self.tbl.rowCount()):
            kod = self.tbl.item(r, 0).text().strip() if self.tbl.item(r, 0) else ""
            try:
                b = float((self.tbl.item(r, 3).text() if self.tbl.item(r, 3) else "0").replace(",", ".") or 0.0)
            except ValueError:
                b = 0.0
            try:
                a = float((self.tbl.item(r, 4).text() if self.tbl.item(r, 4) else "0").replace(",", ".") or 0.0)
            except ValueError:
                a = 0.0
            rows_data.append({"hesap_kodu": kod, "borc": b, "alacak": a})
        audit = audit_voucher_rows(self.repo, self.firma_id, rows_data)
        tb = audit["toplam_borc"]
        ta = audit["toplam_alacak"]
        self.lbl_balance.setText(f"Borç: {fmt_money(tb)} ₺  |  Alacak: {fmt_money(ta)} ₺  |  Fark: {fmt_money(tb - ta)} ₺")
        if hasattr(self, "lbl_audit"):
            self.lbl_audit.setText(audit["ozet"])
            if audit["durum"] == "error":
                self.lbl_audit.setStyleSheet(
                    "background: #FEF2F2; border: 1px solid #FCA5A5; border-left: 4px solid #DC2626; "
                    "padding: 5px 10px; font-size: 11px; font-weight: bold; color: #991B1B;"
                )
            elif audit["durum"] == "warning":
                self.lbl_audit.setStyleSheet(
                    "background: #FFFBEB; border: 1px solid #FCD34D; border-left: 4px solid #D97706; "
                    "padding: 5px 10px; font-size: 11px; font-weight: bold; color: #92400E;"
                )
            else:
                self.lbl_audit.setStyleSheet(
                    "background: #ECFDF5; border: 1px solid #6EE7B7; border-left: 4px solid #059669; "
                    "padding: 5px 10px; font-size: 11px; font-weight: bold; color: #065F46;"
                )

    def _on_save(self) -> None:
        satirlar: list[dict[str, Any]] = []
        for r in range(self.tbl.rowCount()):
            kod = self.tbl.item(r, 0).text().strip() if self.tbl.item(r, 0) else ""
            ack = self.tbl.item(r, 2).text().strip() if self.tbl.item(r, 2) else ""
            try:
                b = float((self.tbl.item(r, 3).text() if self.tbl.item(r, 3) else "0").replace(",", ".") or 0.0)
            except ValueError:
                b = 0.0
            try:
                a = float((self.tbl.item(r, 4).text() if self.tbl.item(r, 4) else "0").replace(",", ".") or 0.0)
            except ValueError:
                a = 0.0
            if kod or b or a:
                satirlar.append({"hesap_kodu": kod, "aciklama": ack, "borc": b, "alacak": a})
        try:
            self.saved_fis_id = self.repo.save_muhasebe_fisi(
                firma_id=self.firma_id,
                fis_turu=self.cmb_tur.currentData(),
                tarih=self.dt_tarih.date().toString("yyyy-MM-dd"),
                aciklama=self.txt_ack.text().strip() or "Logo Muhasebe Fişi",
                satirlar=satirlar,
                fis_no=int(self.spn_fis_no.value()),
            )
            self.accept()
        except Exception as exc:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Muhasebe Fişi Hatası", str(exc))


class LogoMuhasebeBrowser(QtWidgets.QWidget):
    """Logo Tiger 3 Muhasebe Fişleri Browser Ekranı."""

    veri_degisti = QtCore.pyqtSignal()

    def __init__(self, repo: Repository, firma_id: int, close_cb: Callable[[], None], parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.close_cb = close_cb

        vbox = QtWidgets.QVBoxLayout(self)
        vbox.setContentsMargins(8, 8, 8, 8)
        vbox.setSpacing(6)

        flt_w = QtWidgets.QWidget()
        flt_l = QtWidgets.QHBoxLayout(flt_w)
        flt_l.setContentsMargins(0, 0, 0, 0)
        flt_l.setSpacing(6)
        self.txt_ara = QtWidgets.QLineEdit()
        self.txt_ara.setPlaceholderText("Fiş No / Açıklama ara...")
        self.txt_ara.setClearButtonEnabled(True)
        self.txt_ara.setFixedWidth(210)
        self.txt_ara.textChanged.connect(self.refresh_all)
        self.cmb_tur_filtre = QtWidgets.QComboBox()
        for lbl, val in [
            ("Tüm Fiş Türleri", ""),
            ("MAHSUP", "MAHSUP"),
            ("TAHSIL", "TAHSIL"),
            ("TEDIYE", "TEDIYE"),
            ("ACILIS", "ACILIS"),
            ("KAPANIS", "KAPANIS"),
        ]:
            self.cmb_tur_filtre.addItem(lbl, val)
        self.cmb_tur_filtre.currentIndexChanged.connect(self.refresh_all)
        flt_l.addWidget(self.txt_ara)
        flt_l.addWidget(self.cmb_tur_filtre)
        vbox.addWidget(_logo_banner("Muhasebe Fişleri (Mahsup / Tahsil / Tediye / Açılış)", flt_w))

        from zirvepardus.ui.erp_forms.irsaliye_cek_modules import _erp_kpi_strip

        kpi_row, self._muh_kpi = _erp_kpi_strip(
            [
                ("fis_adedi", "TOPLAM MUHASEBE FİŞİ", "#1B365D"),
                ("borc_toplam", "TOPLAM BORÇ", "#0F766E"),
                ("alacak_toplam", "TOPLAM ALACAK", "#1D4ED8"),
                ("denge", "YEVMİYE DENGESİ", "#15803D"),
            ]
        )
        vbox.addLayout(kpi_row)

        self.table = QtWidgets.QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(["Tarih", "Fiş No", "Fiş Türü", "Açıklama", "Borç Toplamı", "Alacak Toplamı"])
        self.table.setStyleSheet(_LOGO_TABLE_CSS)
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(3, QtWidgets.QHeaderView.Stretch)
        self.table.doubleClicked.connect(self._inspect_selected)
        self.table.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self._on_context_menu)
        vbox.addWidget(self.table, 1)

        self.lbl_ozet = QtWidgets.QLabel("Muhasebe fişi özetleri yükleniyor...")
        self.lbl_ozet.setStyleSheet(
            "background: #EEF2F6; border: 1px solid #CBD5E1; border-left: 4px solid #E65100; "
            "padding: 6px 12px; font-weight: bold; font-size: 11px; color: #1B365D;"
        )
        vbox.addWidget(self.lbl_ozet)

        act = QtWidgets.QHBoxLayout()
        btn_m = _logo_btn("Yeni Mahsup Fişi [Ins]", accent=True)
        btn_t = _logo_btn("Tahsil Fişi")
        btn_td = _logo_btn("Tediye Fişi")
        btn_inc = _logo_btn("İncele")
        btn_ters = _logo_btn("Ters Kayıt (İptal)")
        btn_pdf = _logo_btn("PDF / Yazdır [Ctrl+P]")
        btn_csv = _logo_btn("Excel / CSV [Ctrl+E]")
        btn_d = _logo_btn("Fişi Çıkar")
        btn_c = _logo_btn("Kapat [Esc]")
        btn_m.clicked.connect(lambda: self._open_fis("MAHSUP"))
        btn_t.clicked.connect(lambda: self._open_fis("TAHSIL"))
        btn_td.clicked.connect(lambda: self._open_fis("TEDIYE"))
        btn_inc.clicked.connect(self._inspect_selected)
        btn_ters.clicked.connect(self.create_ters_kayit_selected)
        btn_pdf.clicked.connect(lambda: self.export_pdf())
        btn_csv.clicked.connect(lambda: self.export_csv())
        btn_d.clicked.connect(self._delete_selected)
        btn_c.clicked.connect(self.close_cb)
        for b in (btn_m, btn_t, btn_td, btn_inc, btn_ters, btn_pdf, btn_csv, btn_d):
            act.addWidget(b)
        act.addStretch(1)
        act.addWidget(btn_c)
        vbox.addLayout(act)
        QtWidgets.QShortcut(QtGui.QKeySequence("Insert"), self, lambda: self._open_fis("MAHSUP"))
        QtWidgets.QShortcut(QtGui.QKeySequence("Ctrl+P"), self, self.export_pdf)
        QtWidgets.QShortcut(QtGui.QKeySequence("Ctrl+E"), self, self.export_csv)
        QtWidgets.QShortcut(QtGui.QKeySequence("F5"), self, self.refresh_all)
        self.refresh_all()

    def export_csv(self, file_path: str | None = None) -> str | None:
        from zirvepardus.ui.erp_forms.erp_ux_helpers import export_table_to_csv

        return export_table_to_csv(self.table, "logo_muhasebe_fisleri", parent=self, file_path=file_path)

    def export_pdf(self, file_path: str | None = None) -> str | None:
        from zirvepardus.ui.erp_forms.erp_ux_helpers import export_table_to_pdf

        firma = self.repo.get_firma(self.firma_id) or {}
        kpis = [
            ("Toplam Fiş", self._muh_kpi["fis_adedi"].text()),
            ("Toplam Borç", self._muh_kpi["borc_toplam"].text()),
            ("Toplam Alacak", self._muh_kpi["alacak_toplam"].text()),
            ("Yevmiye Dengesi", self._muh_kpi["denge"].text()),
        ]
        return export_table_to_pdf(
            self.table,
            "Genel Muhasebe Yevmiye Fişleri Listesi",
            default_name="logo_muhasebe_fisleri",
            firma_info=firma,
            profil="LOGO_TIGER",
            summary_text=self.lbl_ozet.text(),
            kpis=kpis,
            include_signature=True,
            parent=self,
            file_path=file_path,
        )

    def _inspect_selected(self) -> None:
        r = self.table.currentRow()
        if r < 0 or not self.table.item(r, 0):
            return
        fid = self.table.item(r, 0).data(QtCore.Qt.UserRole)
        if not fid:
            return
        from zirvepardus.ui.erp_forms.erp_ux_helpers import ErpEvrakDetayDialog

        ErpEvrakDetayDialog(self.repo, self.firma_id, "MUHASEBE", int(fid), profil="LOGO_TIGER", parent=self).exec_()

    def _on_context_menu(self, pos: QtCore.QPoint) -> None:
        m = QtWidgets.QMenu(self)
        m.addAction("Fişi İncele / Detay Göster", self._inspect_selected)
        m.addAction("Ters Kayıt Oluştur (İptal Mahsubu)", self.create_ters_kayit_selected)
        m.addAction("Yeni Mahsup Fişi [Ins]", lambda: self._open_fis("MAHSUP"))
        m.addAction("Yeni Tahsil Fişi", lambda: self._open_fis("TAHSIL"))
        m.addAction("Yeni Tediye Fişi", lambda: self._open_fis("TEDIYE"))
        m.addSeparator()
        m.addAction("Yenile [F5]", self.refresh_all)
        m.addAction("PDF / Yazdır [Ctrl+P]", self.export_pdf)
        m.addAction("Excel / CSV Dışa Aktar [Ctrl+E]", self.export_csv)
        m.addAction("Fişi Çıkar", self._delete_selected)
        m.exec_(self.table.viewport().mapToGlobal(pos))

    def create_ters_kayit_selected(self) -> int | None:
        r = self.table.currentRow()
        if r < 0 or not self.table.item(r, 0):
            return None
        fid = self.table.item(r, 0).data(QtCore.Qt.UserRole)
        if not fid:
            return None
        from zirvepardus.ui.erp_forms.smmm_fis_tools import create_ters_kayit_fisi

        yeni_id = create_ters_kayit_fisi(self.repo, self.firma_id, int(fid))
        self.refresh_all()
        self.veri_degisti.emit()
        return yeni_id

    def _open_fis(self, tur: str) -> None:
        dlg = LogoMuhasebeFisiDialog(self.repo, self.firma_id, default_tur=tur, parent=self)
        if dlg.exec_() == QtWidgets.QDialog.Accepted:
            self.refresh_all()
            self.veri_degisti.emit()

    def _delete_selected(self) -> None:
        r = self.table.currentRow()
        if r < 0 or not self.table.item(r, 0):
            return
        fid = self.table.item(r, 0).data(QtCore.Qt.UserRole)
        if fid:
            self.repo.delete_muhasebe_fisi(int(fid))
            self.refresh_all()
            self.veri_degisti.emit()

    def refresh_all(self) -> None:
        tur_f = str(self.cmb_tur_filtre.currentData() or "") if hasattr(self, "cmb_tur_filtre") else ""
        rows = self.repo.list_muhasebe_fisleri(self.firma_id, arama=self.txt_ara.text().strip())
        if tur_f:
            rows = [f for f in rows if (f.get("fis_turu") or "").upper() == tur_f.upper()]
        self.table.setSortingEnabled(False)
        self.table.setRowCount(len(rows))
        tot_b = tot_a = 0.0
        for i, f in enumerate(rows):
            b_val = float(f.get("toplam_borc", 0.0))
            a_val = float(f.get("toplam_alacak", 0.0))
            tot_b += b_val
            tot_a += a_val
            vals = [
                f.get("tarih") or "",
                str(f.get("fis_no") or ""),
                f.get("fis_turu") or "",
                f.get("aciklama") or "",
                fmt_money(b_val),
                fmt_money(a_val),
            ]
            for j, v in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(str(v))
                if j == 0:
                    it.setData(QtCore.Qt.UserRole, int(f["id"]))
                if j >= 4:
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                self.table.setItem(i, j, it)
        self.table.setSortingEnabled(True)
        fark = round(tot_b - tot_a, 2)
        denge_txt = "DENGELİ ✓" if abs(fark) < 0.005 else f"FARK: {fmt_money(fark)} ₺"
        self._muh_kpi["fis_adedi"].setText(f"{len(rows)} Fiş")
        self._muh_kpi["borc_toplam"].setText(f"{fmt_money(tot_b)} ₺")
        self._muh_kpi["alacak_toplam"].setText(f"{fmt_money(tot_a)} ₺")
        self._muh_kpi["denge"].setText(denge_txt)
        self.lbl_ozet.setText(
            f"Muhasebe Fişi: {len(rows)}  |  Toplam Borç: {fmt_money(tot_b)} ₺  |  "
            f"Toplam Alacak: {fmt_money(tot_a)} ₺  |  Yevmiye Dengesi: {denge_txt}"
        )
