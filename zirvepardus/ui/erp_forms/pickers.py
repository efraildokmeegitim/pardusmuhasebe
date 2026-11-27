"""Logo Tiger 3 ve Mikro Jump / Fly için klavye odaklı profesyonel Stok ve Cari Rehber Diyalogları.

Arama kutusu odaktayken Yukarı/Aşağı ok, PageUp/PageDown ve Enter tuşlarıyla
doğrudan tablo satırları gezilebilir ve tek tuşla/çift tıkla seçim aktarılır.
"""

from __future__ import annotations

from typing import Any

from PyQt5 import QtCore, QtGui, QtWidgets

from zirvepardus.db.repository import Repository, fmt_money


def _theme_colors(profil: str) -> tuple[str, str, str, str]:
    """(header_bg, accent, sel_bg, light_bg) döndürür."""
    if profil == "MIKRO":
        return ("#263238", "#00838F", "#00838F", "#E0F2F1")
    return ("#1B365D", "#E65100", "#1B365D", "#EEF3FA")


class _BaseErpPickerDialog(QtWidgets.QDialog):
    """Ok tuşları + Enter + Çift Tıklama destekli ortak ERP rehber penceresi."""

    def __init__(
        self,
        title: str,
        badge_text: str,
        placeholder: str,
        headers: list[str],
        profil: str = "LOGO_TIGER",
        initial_query: str = "",
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setModal(True)
        self.resize(860, 520)
        self.setWindowTitle(title)
        hdr_bg, accent, sel_bg, light_bg = _theme_colors(profil)

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Üst Başlık Bandı
        top_bar = QtWidgets.QFrame()
        top_bar.setStyleSheet(
            f"QFrame {{ background: {hdr_bg}; border-bottom: 3px solid {accent}; }} "
            "QLabel { background: transparent; border: none; color: #FFFFFF; }"
        )
        hl = QtWidgets.QHBoxLayout(top_bar)
        hl.setContentsMargins(14, 8, 14, 8)
        b_lbl = QtWidgets.QLabel(badge_text)
        b_lbl.setStyleSheet(
            f"background: {accent}; color: #FFFFFF; font-weight: bold; font-size: 10px; "
            "padding: 3px 8px; border-radius: 3px;"
        )
        t_lbl = QtWidgets.QLabel(title)
        t_lbl.setStyleSheet("font-weight: bold; font-size: 13px; color: #FFFFFF;")
        h_lbl = QtWidgets.QLabel("↑↓ Gez  •  Enter / Çift Tık Seç  •  ESC Kapat")
        h_lbl.setStyleSheet("font-size: 10.5px; color: #CBD5E1; font-weight: bold;")
        hl.addWidget(b_lbl)
        hl.addWidget(t_lbl)
        hl.addStretch(1)
        hl.addWidget(h_lbl)
        root.addWidget(top_bar)

        body = QtWidgets.QWidget()
        body.setStyleSheet("background: #F8FAFC;")
        bv = QtWidgets.QVBoxLayout(body)
        bv.setContentsMargins(12, 10, 12, 10)
        bv.setSpacing(8)

        # Arama Satırı
        srch = QtWidgets.QHBoxLayout()
        lbl_s = QtWidgets.QLabel("Ara:")
        lbl_s.setStyleSheet(f"font-weight: bold; color: {hdr_bg};")
        self.txt_ara = QtWidgets.QLineEdit(initial_query)
        self.txt_ara.setPlaceholderText(placeholder)
        self.txt_ara.setClearButtonEnabled(True)
        self.txt_ara.setStyleSheet(
            f"background: #FFFFFF; border: 2px solid {accent}; border-radius: 3px; "
            "padding: 6px 10px; font-size: 12px; color: #0F172A;"
        )
        srch.addWidget(lbl_s)
        srch.addWidget(self.txt_ara, 1)
        bv.addLayout(srch)

        # Veri Tablosu
        self.table = QtWidgets.QTableWidget(0, len(headers))
        self.table.setHorizontalHeaderLabels(headers)
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QtWidgets.QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.setStyleSheet(
            f"QTableWidget {{ background: #FFFFFF; alternate-background-color: {light_bg}; "
            f"border: 1px solid #CBD5E1; font-size: 11.5px; selection-background-color: {sel_bg}; selection-color: #FFFFFF; }}"
            f"QHeaderView::section {{ background: {hdr_bg}; color: #FFFFFF; font-weight: bold; padding: 6px; border: 1px solid #334155; font-size: 11px; }}"
        )
        bv.addWidget(self.table, 1)

        # Alt Buton Barı
        btns = QtWidgets.QHBoxLayout()
        btns.addStretch(1)
        self.btn_ok = QtWidgets.QPushButton("Seç ve Aktar [Enter]")
        self.btn_ok.setDefault(True)
        self.btn_ok.setAutoDefault(True)
        self.btn_ok.setCursor(QtCore.Qt.PointingHandCursor)
        self.btn_ok.setStyleSheet(
            f"QPushButton {{ background: {accent}; color: #FFFFFF; font-weight: bold; "
            "padding: 7px 20px; border-radius: 3px; font-size: 11.5px; }"
        )
        self.btn_cancel = QtWidgets.QPushButton("Vazgeç [ESC]")
        self.btn_cancel.setAutoDefault(False)
        self.btn_cancel.setStyleSheet(
            "QPushButton { background: #FFFFFF; color: #334155; border: 1px solid #94A3B8; "
            "font-weight: bold; padding: 7px 16px; border-radius: 3px; }"
        )
        self.btn_ok.clicked.connect(self._accept_current)
        self.btn_cancel.clicked.connect(self.reject)
        btns.addWidget(self.btn_ok)
        btns.addWidget(self.btn_cancel)
        bv.addLayout(btns)
        root.addWidget(body, 1)

        self.txt_ara.textChanged.connect(self.refresh_rows)
        self.table.doubleClicked.connect(self._on_dbl_click)
        self.txt_ara.installEventFilter(self)
        self.table.installEventFilter(self)
        self.txt_ara.setFocus()
        self.txt_ara.selectAll()

    def eventFilter(self, obj: QtCore.QObject, event: QtCore.QEvent) -> bool:
        if event.type() == QtCore.QEvent.KeyPress and obj in (self.txt_ara, self.table):
            key = event.key()  # type: ignore[attr-defined]
            if key in (QtCore.Qt.Key_Return, QtCore.Qt.Key_Enter):
                self._accept_current()
                return True
            if obj is self.txt_ara and key in (
                QtCore.Qt.Key_Down,
                QtCore.Qt.Key_Up,
                QtCore.Qt.Key_PageDown,
                QtCore.Qt.Key_PageUp,
            ):
                rc = self.table.rowCount()
                if rc > 0:
                    cur = self.table.currentRow()
                    if cur < 0:
                        nxt = 0
                    elif key == QtCore.Qt.Key_Down:
                        nxt = min(rc - 1, cur + 1)
                    elif key == QtCore.Qt.Key_Up:
                        nxt = max(0, cur - 1)
                    elif key == QtCore.Qt.Key_PageDown:
                        nxt = min(rc - 1, cur + 10)
                    else:
                        nxt = max(0, cur - 10)
                    self.table.selectRow(nxt)
                    it = self.table.item(nxt, 0)
                    if it:
                        self.table.scrollToItem(it)
                return True
        return super().eventFilter(obj, event)

    def _on_dbl_click(self, idx: QtCore.QModelIndex) -> None:
        if idx.isValid():
            self.table.selectRow(idx.row())
        self._accept_current()

    def refresh_rows(self) -> None:  # pragma: no cover - alt sınıfta doldurulur
        raise NotImplementedError

    def _accept_current(self) -> None:  # pragma: no cover
        raise NotImplementedError


class ErpStokPickerDialog(_BaseErpPickerDialog):
    """Stok / Malzeme Kartı Rehberi [F1 / F10]."""

    def __init__(
        self,
        repo: Repository,
        firma_id: int,
        profil: str = "LOGO_TIGER",
        initial_query: str = "",
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        self.repo = repo
        self.firma_id = firma_id
        self.secilen_stok: dict[str, Any] | None = None
        super().__init__(
            title="Malzeme / Stok Kartı Seçim Rehberi",
            badge_text="MİKRO 011100" if profil == "MIKRO" else "LOGO TIGER 3",
            placeholder="Stok Kodu, Barkod veya Ürün Adı ile anlık filtrele...",
            headers=["Kodu", "Barkod", "Malzeme / Stok Adı", "Birim", "Alış Fiyatı", "Satış Fiyatı", "KDV %", "Mevcut"],
            profil=profil,
            initial_query=initial_query,
            parent=parent,
        )
        self.table.horizontalHeader().setSectionResizeMode(2, QtWidgets.QHeaderView.Stretch)
        self.refresh_rows()

    def refresh_rows(self) -> None:
        rows = self.repo.list_stoklar(self.firma_id, self.txt_ara.text().strip())
        self.table.setRowCount(len(rows))
        for i, s in enumerate(rows):
            vals = [
                s["kod"],
                s.get("barkod") or "",
                s["ad"],
                s.get("birim") or "Adet",
                fmt_money(s.get("alis_fiyati", 0.0)),
                fmt_money(s.get("satis_fiyati", 0.0)),
                f"%{int(float(s.get('kdv_orani', 20.0)))}",
                f"{float(s.get('mevcut_miktar', 0.0)):,.2f}",
            ]
            for j, v in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(str(v))
                if j == 0:
                    it.setData(QtCore.Qt.UserRole, s)
                    it.setFont(QtGui.QFont("DejaVu Sans", 10, QtGui.QFont.Bold))
                if j >= 4:
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                self.table.setItem(i, j, it)
        if rows:
            self.table.selectRow(0)

    def _accept_current(self) -> None:
        r = self.table.currentRow()
        if r < 0 or not self.table.item(r, 0):
            return
        self.secilen_stok = self.table.item(r, 0).data(QtCore.Qt.UserRole)
        self.accept()


class ErpCariPickerDialog(_BaseErpPickerDialog):
    """Cari Hesap Kartı Rehberi [F10]."""

    def __init__(
        self,
        repo: Repository,
        firma_id: int,
        profil: str = "LOGO_TIGER",
        initial_query: str = "",
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        self.repo = repo
        self.firma_id = firma_id
        self.secilen_cari: dict[str, Any] | None = None
        super().__init__(
            title="Cari Hesap Seçim Rehberi",
            badge_text="MİKRO 041110" if profil == "MIKRO" else "LOGO TIGER 3",
            placeholder="Cari Kodu, Ünvan veya VKN/TCKN ile anlık filtrele...",
            headers=["Cari Kodu", "Cari Ünvanı", "Tür", "VKN / TCKN", "Güncel Bakiye"],
            profil=profil,
            initial_query=initial_query,
            parent=parent,
        )
        self.table.horizontalHeader().setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
        self.refresh_rows()

    def refresh_rows(self) -> None:
        rows = self.repo.list_cariler(self.firma_id, self.txt_ara.text().strip())
        self.table.setRowCount(len(rows))
        for i, c in enumerate(rows):
            vals = [
                c["kod"],
                c["unvan"],
                c["cari_tipi"],
                c.get("vergi_no") or "",
                f"{fmt_money(c.get('bakiye', 0.0))} {c.get('bakiye_yonu', '')}",
            ]
            for j, v in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(str(v))
                if j == 0:
                    it.setData(QtCore.Qt.UserRole, c)
                    it.setFont(QtGui.QFont("DejaVu Sans", 10, QtGui.QFont.Bold))
                if j == 4:
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                self.table.setItem(i, j, it)
        if rows:
            self.table.selectRow(0)

    def _accept_current(self) -> None:
        r = self.table.currentRow()
        if r < 0 or not self.table.item(r, 0):
            return
        self.secilen_cari = self.table.item(r, 0).data(QtCore.Qt.UserRole)
        self.accept()


class ErpCariKodWidget(QtWidgets.QWidget):
    """QComboBox yerine gerçek ERP tarzı Cari Kodu + [F10] Rehber + Ünvan + [Temizle] bileşeni."""

    cari_degisti = QtCore.pyqtSignal(object)

    def __init__(
        self,
        repo: Repository,
        firma_id: int,
        profil: str = "LOGO_TIGER",
        allow_empty: bool = True,
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.profil = profil
        self.allow_empty = allow_empty
        self.secilen_cari: dict[str, Any] | None = None

        hl = QtWidgets.QHBoxLayout(self)
        hl.setContentsMargins(0, 0, 0, 0)
        hl.setSpacing(4)

        self.txt_kod = QtWidgets.QLineEdit()
        self.txt_kod.setFixedWidth(105)
        self.txt_kod.setPlaceholderText("Cari Kodu [F10]")
        self.txt_kod.returnPressed.connect(self._resolve_by_code)
        self.txt_kod.installEventFilter(self)

        self.btn_pick = QtWidgets.QPushButton("F10")
        self.btn_pick.setFixedWidth(38)
        self.btn_pick.setStyleSheet("padding: 3px 4px; font-weight: bold;")
        self.btn_pick.clicked.connect(self.open_picker)

        self.txt_unvan = QtWidgets.QLineEdit()
        self.txt_unvan.setReadOnly(True)
        self.txt_unvan.setPlaceholderText("Carisiz / Seçim Yok" if allow_empty else "Cari Hesap Ünvanı...")

        hl.addWidget(self.txt_kod)
        hl.addWidget(self.btn_pick)
        hl.addWidget(self.txt_unvan, 1)

        if allow_empty:
            btn_clr = QtWidgets.QPushButton("×")
            btn_clr.setFixedWidth(24)
            btn_clr.setToolTip("Cari seçimini temizle")
            btn_clr.setStyleSheet("padding: 2px 4px; font-weight: bold;")
            btn_clr.clicked.connect(self.clear)
            hl.addWidget(btn_clr)

    def eventFilter(self, obj: QtCore.QObject, event: QtCore.QEvent) -> bool:
        if obj is self.txt_kod and event.type() == QtCore.QEvent.KeyPress:
            if event.key() in (QtCore.Qt.Key_F1, QtCore.Qt.Key_F10):  # type: ignore[attr-defined]
                self.open_picker()
                return True
        return super().eventFilter(obj, event)

    def apply_cari(self, cari: dict[str, Any] | None) -> None:
        self.secilen_cari = cari
        if cari:
            self.txt_kod.setText(str(cari.get("kod") or ""))
            self.txt_unvan.setText(str(cari.get("unvan") or ""))
            self.txt_unvan.setCursorPosition(0)
        else:
            self.txt_kod.clear()
            self.txt_unvan.clear()
        self.cari_degisti.emit(cari)

    def clear(self) -> None:
        self.apply_cari(None)

    def current_cari_id(self) -> int | None:
        return int(self.secilen_cari["id"]) if self.secilen_cari else None

    def _resolve_by_code(self) -> None:
        q = self.txt_kod.text().strip().upper()
        if not q:
            if self.allow_empty:
                self.clear()
            else:
                self.open_picker()
            return
        match = next((c for c in self.repo.list_cariler(self.firma_id) if str(c["kod"]).upper() == q), None)
        if match:
            self.apply_cari(match)
        else:
            self.open_picker(q)

    def open_picker(self, initial_query: str = "") -> None:
        q = initial_query or self.txt_kod.text().strip()
        dlg = ErpCariPickerDialog(self.repo, self.firma_id, profil=self.profil, initial_query=q, parent=self)
        if dlg.exec_() == QtWidgets.QDialog.Accepted and dlg.secilen_cari:
            self.apply_cari(dlg.secilen_cari)
