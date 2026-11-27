"""Logo Tiger 3 Enterprise için yerel Fatura ve Muhasebe Fişi Browser & Fiş Modülleri.

Zirve Finansman veya Mikro bileşeni içermez; tamamen Logo Tiger 3 görsel dili
(#1B365D lacivert, #E65100 turuncu), Logo tablo/browser düzeni ve Logo F2/Ins
kısayollarıyla çalışır.
"""

from __future__ import annotations

from typing import Any, Callable

from PyQt5 import QtCore, QtGui, QtWidgets

from zirvepardus.db.repository import Repository, fmt_money
from zirvepardus.ui.erp_forms.logo_tiger_forms import _LOGO_STYLE, _build_logo_header
from zirvepardus.ui.widgets import HesapRehberiDialog, attach_combo_picker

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
    """Logo Tiger 3 Enterprise Satış / Alış Fatura Fişi Formu."""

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

        self.setModal(True)
        self.setMinimumSize(860, 560)
        self.setStyleSheet(_LOGO_STYLE)
        self.setWindowTitle("Fatura Fişi — Logo Tiger 3 Enterprise")

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(_build_logo_header("SATIŞ / ALIŞ FATURASI", "F2 Kaydet  •  ESC Vazgeç"))

        body = QtWidgets.QWidget()
        bv = QtWidgets.QVBoxLayout(body)
        bv.setContentsMargins(14, 10, 14, 12)
        bv.setSpacing(10)

        # Başlık Bilgileri Kartı
        grp_hdr = QtWidgets.QGroupBox("Fatura Başlık Bilgileri")
        hg = QtWidgets.QGridLayout(grp_hdr)
        hg.setContentsMargins(12, 12, 12, 10)
        hg.setSpacing(8)

        self.cmb_tur = QtWidgets.QComboBox()
        self.cmb_tur.addItem("(08) Toptan / Perakende Satış Faturası", "SATIS")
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

        self.cmb_cari = QtWidgets.QComboBox()
        for c in self.repo.list_cariler(self.firma_id):
            self.cmb_cari.addItem(f"[{c['kod']}] {c['unvan']}", int(c["id"]))

        self.txt_ambar = QtWidgets.QLineEdit("MERKEZ")
        self.txt_ozel_kod = QtWidgets.QLineEdit()
        self.txt_ozel_kod.setPlaceholderText("Özel Kod")
        self.txt_aciklama = QtWidgets.QLineEdit()
        self.txt_aciklama.setPlaceholderText("Fatura genel açıklaması...")

        hg.addWidget(QtWidgets.QLabel("Fatura Türü:"), 0, 0)
        hg.addWidget(self.cmb_tur, 0, 1)
        hg.addWidget(QtWidgets.QLabel("Fiş No:"), 0, 2)
        hg.addWidget(self.txt_fis_no, 0, 3)
        hg.addWidget(QtWidgets.QLabel("Tarih:"), 0, 4)
        hg.addWidget(self.dt_tarih, 0, 5)

        hg.addWidget(QtWidgets.QLabel("Cari Hesap (*):"), 1, 0)
        hg.addWidget(
            attach_combo_picker(self.cmb_cari, "Cari Hesap Seçimi", ["Kod", "Ünvan"], parent=self),
            1,
            1,
            1,
            3,
        )
        hg.addWidget(QtWidgets.QLabel("Ambar / Özel Kod:"), 1, 4)
        w_ao = QtWidgets.QWidget()
        hl_ao = QtWidgets.QHBoxLayout(w_ao)
        hl_ao.setContentsMargins(0, 0, 0, 0)
        hl_ao.addWidget(self.txt_ambar)
        hl_ao.addWidget(self.txt_ozel_kod)
        hg.addWidget(w_ao, 1, 5)

        hg.addWidget(QtWidgets.QLabel("Açıklama:"), 2, 0)
        hg.addWidget(self.txt_aciklama, 2, 1, 1, 5)
        bv.addWidget(grp_hdr)

        # Satırlar Tablosu
        self._stoklar = self.repo.list_stoklar(self.firma_id)
        self.tbl = QtWidgets.QTableWidget(0, 6)
        self.tbl.setHorizontalHeaderLabels(["Malzeme / Stok", "Miktar", "Birim", "Birim Fiyat (TL)", "KDV %", "Satır Tutarı"])
        self.tbl.setStyleSheet(_LOGO_TABLE_CSS)
        self.tbl.verticalHeader().setVisible(False)
        self.tbl.horizontalHeader().setSectionResizeMode(0, QtWidgets.QHeaderView.Stretch)
        bv.addWidget(self.tbl, 1)

        sat_act = QtWidgets.QHBoxLayout()
        btn_add = _logo_btn("+ Satır Ekle")
        btn_del = _logo_btn("- Satır Sil")
        btn_add.clicked.connect(self._add_row)
        btn_del.clicked.connect(self._remove_row)
        sat_act.addWidget(btn_add)
        sat_act.addWidget(btn_del)
        sat_act.addStretch(1)
        self.lbl_totals = QtWidgets.QLabel("Ara Toplam: 0,00 ₺  |  KDV: 0,00 ₺  |  Genel Toplam: 0,00 ₺")
        self.lbl_totals.setStyleSheet(
            "background: #EEF3FA; border: 1px solid #9FB6D4; border-left: 4px solid #E65100; "
            "padding: 6px 12px; font-weight: bold; font-size: 11.5px; color: #1B365D;"
        )
        sat_act.addWidget(self.lbl_totals)
        bv.addLayout(sat_act)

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

        QtWidgets.QShortcut(QtGui.QKeySequence("F2"), self, self._on_save)
        self._add_row()

    def _add_row(self) -> None:
        r = self.tbl.rowCount()
        self.tbl.insertRow(r)
        cmb_s = QtWidgets.QComboBox()
        for s in self._stoklar:
            cmb_s.addItem(f"[{s['kod']}] {s['ad']}", s)
        spn_m = QtWidgets.QDoubleSpinBox()
        spn_m.setRange(0.01, 999_999.0)
        spn_m.setValue(1.0)
        lbl_b = QtWidgets.QLabel("Adet")
        lbl_b.setAlignment(QtCore.Qt.AlignCenter)
        spn_f = QtWidgets.QDoubleSpinBox()
        spn_f.setRange(0.0, 999_999_999.0)
        spn_f.setDecimals(2)
        cmb_k = QtWidgets.QComboBox()
        for k in (20.0, 10.0, 1.0, 0.0):
            cmb_k.addItem(f"%{k:.0f}", k)
        lbl_t = QtWidgets.QLabel("0,00 ₺")
        lbl_t.setAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)

        def _sync_stok() -> None:
            st = cmb_s.currentData()
            if isinstance(st, dict):
                lbl_b.setText(str(st.get("birim") or "Adet"))
                tur = self.cmb_tur.currentData()
                fiyat = st.get("alis_fiyati", 0.0) if tur in ("ALIS", "SATIS_IADE") else st.get("satis_fiyati", 0.0)
                spn_f.setValue(float(fiyat or 0.0))
                k_idx = cmb_k.findData(float(st.get("kdv_orani", 20.0)))
                if k_idx >= 0:
                    cmb_k.setCurrentIndex(k_idx)
            self._recalc()

        cmb_s.currentIndexChanged.connect(_sync_stok)
        spn_m.valueChanged.connect(self._recalc)
        spn_f.valueChanged.connect(self._recalc)
        cmb_k.currentIndexChanged.connect(self._recalc)

        self.tbl.setCellWidget(r, 0, cmb_s)
        self.tbl.setCellWidget(r, 1, spn_m)
        self.tbl.setCellWidget(r, 2, lbl_b)
        self.tbl.setCellWidget(r, 3, spn_f)
        self.tbl.setCellWidget(r, 4, cmb_k)
        self.tbl.setCellWidget(r, 5, lbl_t)
        _sync_stok()

    def _remove_row(self) -> None:
        r = self.tbl.currentRow()
        if r >= 0 and self.tbl.rowCount() > 1:
            self.tbl.removeRow(r)
            self._recalc()

    def _recalc(self) -> None:
        ara = 0.0
        kdv = 0.0
        for r in range(self.tbl.rowCount()):
            spn_m = self.tbl.cellWidget(r, 1)
            spn_f = self.tbl.cellWidget(r, 3)
            cmb_k = self.tbl.cellWidget(r, 4)
            lbl_t = self.tbl.cellWidget(r, 5)
            if not isinstance(spn_m, QtWidgets.QDoubleSpinBox) or not isinstance(spn_f, QtWidgets.QDoubleSpinBox):
                continue
            m = spn_m.value()
            f = spn_f.value()
            ko = float(cmb_k.currentData() or 0.0) if isinstance(cmb_k, QtWidgets.QComboBox) else 20.0
            matrah = round(m * f, 2)
            kt = round(matrah * ko / 100.0, 2)
            ara += matrah
            kdv += kt
            if isinstance(lbl_t, QtWidgets.QLabel):
                lbl_t.setText(f"{fmt_money(matrah + kt)} ₺")
        self.lbl_totals.setText(
            f"Ara Toplam: {fmt_money(ara)} ₺  |  KDV: {fmt_money(kdv)} ₺  |  Genel Toplam: {fmt_money(ara + kdv)} ₺"
        )

    def _on_save(self) -> None:
        cid = self.cmb_cari.currentData()
        if not cid:
            return
        kalemler: list[dict[str, Any]] = []
        for r in range(self.tbl.rowCount()):
            cmb_s = self.tbl.cellWidget(r, 0)
            spn_m = self.tbl.cellWidget(r, 1)
            spn_f = self.tbl.cellWidget(r, 3)
            cmb_k = self.tbl.cellWidget(r, 4)
            st = cmb_s.currentData() if isinstance(cmb_s, QtWidgets.QComboBox) else None
            if not isinstance(st, dict):
                continue
            kalemler.append(
                {
                    "stok_id": int(st["id"]),
                    "stok_kodu": st["kod"],
                    "stok_adi": st["ad"],
                    "miktar": spn_m.value(),
                    "birim": st.get("birim") or "Adet",
                    "birim_fiyat": spn_f.value(),
                    "kdv_orani": float(cmb_k.currentData() or 20.0),
                }
            )
        try:
            self.saved_fatura_id = self.repo.save_fatura(
                firma_id=self.firma_id,
                fatura_no=self.txt_fis_no.text().strip() or self.repo.next_fatura_no(self.firma_id, "LGT2026"),
                fatura_turu=self.cmb_tur.currentData(),
                tarih=self.dt_tarih.date().toString("yyyy-MM-dd"),
                cari_id=int(cid),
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
        self.cmb_filtre = QtWidgets.QComboBox()
        self.cmb_filtre.addItem("Tüm Faturalar", "TUMU")
        self.cmb_filtre.addItem("Satış Faturaları", "SATIS")
        self.cmb_filtre.addItem("Satınalma Faturaları", "ALIS")
        self.cmb_filtre.currentIndexChanged.connect(self.refresh_all)
        vbox.addWidget(_logo_banner("Faturalar (Satınalma & Satış)", self.cmb_filtre))

        self.table = QtWidgets.QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(["Tarih", "Fiş No", "Fatura Türü", "Cari Ünvanı", "Ara Toplam", "KDV", "Net Toplam"])
        self.table.setStyleSheet(_LOGO_TABLE_CSS)
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(3, QtWidgets.QHeaderView.Stretch)
        vbox.addWidget(self.table, 1)

        act = QtWidgets.QHBoxLayout()
        btn_s = _logo_btn("Yeni Satış Faturası [Ins]", accent=True)
        btn_a = _logo_btn("Yeni Alış Faturası")
        btn_d = _logo_btn("Faturayı Çıkar")
        btn_c = _logo_btn("Kapat [Esc]")

        btn_s.clicked.connect(lambda: self._open_fis("SATIS"))
        btn_a.clicked.connect(lambda: self._open_fis("ALIS"))
        btn_d.clicked.connect(self._delete_selected)
        btn_c.clicked.connect(self.close_cb)
        for b in (btn_s, btn_a, btn_d):
            act.addWidget(b)
        act.addStretch(1)
        act.addWidget(btn_c)
        vbox.addLayout(act)
        self.refresh_all()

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
        self.table.setRowCount(len(rows))
        for i, f in enumerate(rows):
            vals = [
                f.get("tarih") or "",
                f.get("fatura_no") or "",
                f.get("fatura_turu") or "",
                f"{f.get('cari_kodu', '')} - {f.get('cari_unvan', '')}",
                fmt_money(f.get("ara_toplam", 0.0)),
                fmt_money(f.get("kdv_toplam", 0.0)),
                fmt_money(f.get("genel_toplam", 0.0)),
            ]
            for j, v in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(str(v))
                if j == 0:
                    it.setData(QtCore.Qt.UserRole, int(f["id"]))
                if j >= 4:
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                self.table.setItem(i, j, it)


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
        self.setMinimumSize(820, 520)
        self.setStyleSheet(_LOGO_STYLE)
        self.setWindowTitle("Muhasebe Fişi — Logo Tiger 3 Enterprise")

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(_build_logo_header("MUHASEBE FİŞİ", "F1 Hesap Rehberi  •  F2 Kaydet  •  ESC Vazgeç"))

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
        self.tbl.horizontalHeader().setSectionResizeMode(2, QtWidgets.QHeaderView.Stretch)
        self.tbl.itemChanged.connect(self._recalc)
        bv.addWidget(self.tbl, 1)

        sat_bar = QtWidgets.QHBoxLayout()
        btn_add = _logo_btn("+ Satır Ekle")
        btn_f1 = _logo_btn("[F1] Hesap Seç")
        btn_add.clicked.connect(lambda: self.tbl.insertRow(self.tbl.rowCount()))
        btn_f1.clicked.connect(self._pick_hesap)
        sat_bar.addWidget(btn_add)
        sat_bar.addWidget(btn_f1)
        sat_bar.addStretch(1)
        self.lbl_balance = QtWidgets.QLabel("Borç: 0,00 ₺  |  Alacak: 0,00 ₺  |  Fark: 0,00 ₺")
        self.lbl_balance.setStyleSheet(
            "background: #EEF3FA; border: 1px solid #9FB6D4; border-left: 4px solid #E65100; "
            "padding: 6px 12px; font-weight: bold; color: #1B365D;"
        )
        sat_bar.addWidget(self.lbl_balance)
        bv.addLayout(sat_bar)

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

        QtWidgets.QShortcut(QtGui.QKeySequence("F1"), self, self._pick_hesap)
        QtWidgets.QShortcut(QtGui.QKeySequence("F2"), self, self._on_save)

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
        tb = 0.0
        ta = 0.0
        for r in range(self.tbl.rowCount()):
            try:
                b = float((self.tbl.item(r, 3).text() if self.tbl.item(r, 3) else "0").replace(",", ".") or 0.0)
            except ValueError:
                b = 0.0
            try:
                a = float((self.tbl.item(r, 4).text() if self.tbl.item(r, 4) else "0").replace(",", ".") or 0.0)
            except ValueError:
                a = 0.0
            tb += b
            ta += a
        self.lbl_balance.setText(f"Borç: {fmt_money(tb)} ₺  |  Alacak: {fmt_money(ta)} ₺  |  Fark: {fmt_money(tb - ta)} ₺")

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
        vbox.addWidget(_logo_banner("Muhasebe Fişleri (Mahsup / Tahsil / Tediye / Açılış)"))

        self.table = QtWidgets.QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(["Tarih", "Fiş No", "Fiş Türü", "Açıklama", "Borç Toplamı", "Alacak Toplamı"])
        self.table.setStyleSheet(_LOGO_TABLE_CSS)
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(3, QtWidgets.QHeaderView.Stretch)
        vbox.addWidget(self.table, 1)

        act = QtWidgets.QHBoxLayout()
        btn_m = _logo_btn("Yeni Mahsup Fişi [Ins]", accent=True)
        btn_t = _logo_btn("Yeni Tahsil Fişi")
        btn_d = _logo_btn("Fişi Çıkar")
        btn_c = _logo_btn("Kapat [Esc]")
        btn_m.clicked.connect(lambda: self._open_fis("MAHSUP"))
        btn_t.clicked.connect(lambda: self._open_fis("TAHSIL"))
        btn_d.clicked.connect(self._delete_selected)
        btn_c.clicked.connect(self.close_cb)
        for b in (btn_m, btn_t, btn_d):
            act.addWidget(b)
        act.addStretch(1)
        act.addWidget(btn_c)
        vbox.addLayout(act)
        self.refresh_all()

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
        rows = self.repo.list_muhasebe_fisleri(self.firma_id)
        self.table.setRowCount(len(rows))
        for i, f in enumerate(rows):
            vals = [
                f.get("tarih") or "",
                str(f.get("fis_no") or ""),
                f.get("fis_turu") or "",
                f.get("aciklama") or "",
                fmt_money(f.get("toplam_borc", 0.0)),
                fmt_money(f.get("toplam_alacak", 0.0)),
            ]
            for j, v in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(str(v))
                if j == 0:
                    it.setData(QtCore.Qt.UserRole, int(f["id"]))
                if j >= 4:
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                self.table.setItem(i, j, it)
