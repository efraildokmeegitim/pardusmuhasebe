"""Resmî GİB BDP form tanımlarını (sekmeler, alanlar, konumlar) Qt'de birebir çizen bileşen.

``resmi_formlar/<TUR>.json`` dosyaları, resmî BDP'nin (beydef.jar) Java Swing form
sınıflarından çıkarılmış bileşen ağaçlarıdır (sekme başlıkları, etiketler, alanlar,
koordinatlar, yazı tipleri, renkler, tablolar). Bu sınıf aynı ağacı mutlak
konumlandırma ile yeniden kurar.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from PyQt5 import QtCore, QtGui, QtWidgets

FORM_DIR = Path(__file__).resolve().parent / "resmi_formlar"

# Java SwingConstants -> Qt hizalama
_HALIGN = {0: QtCore.Qt.AlignHCenter, 2: QtCore.Qt.AlignLeft, 4: QtCore.Qt.AlignRight,
           10: QtCore.Qt.AlignLeft, 11: QtCore.Qt.AlignRight}


def form_dosyasi(tur: str) -> Path:
    return FORM_DIR / f"{tur}.json"


def form_var_mi(tur: str) -> bool:
    return form_dosyasi(tur).exists()


def yukle(tur: str) -> dict[str, Any] | None:
    p = form_dosyasi(tur)
    if not p.exists():
        return None
    with p.open(encoding="utf-8") as fh:
        return json.load(fh)


def _font(node: dict[str, Any], default_bold: bool = False) -> QtGui.QFont:
    f = node.get("f") or ["Dialog", 12, 0]
    qf = QtGui.QFont("DejaVu Sans")
    qf.setPixelSize(int(f[1]) if f[1] else 12)
    style = int(f[2])
    qf.setBold(bool(style & 1))
    qf.setItalic(bool(style & 2))
    return qf


class _Panel(QtWidgets.QFrame):
    """JPanel: arka plan + Java kenarlık türleri (Etched, Titled, Line, Bevel)."""

    def __init__(self, node: dict[str, Any], parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self._node = node
        self._opaque = bool(node.get("op", True))
        self._bg = QtGui.QColor(node.get("bg") or "#EEEEEE")
        self._bd = node.get("bd", "")
        self._title = node.get("bdt", "")
        self._font_t = _font(node)
        self._font_t.setBold(False)

    def paintEvent(self, ev: QtGui.QPaintEvent) -> None:  # noqa: N802
        p = QtGui.QPainter(self)
        r = self.rect()
        if self._opaque:
            p.fillRect(r, self._bg)
        bd = self._bd
        if bd == "TitledBorder":
            p.setFont(self._font_t)
            fm = p.fontMetrics()
            top = fm.height() // 2
            p.setPen(QtGui.QColor("#FFFFFF"))
            p.drawRect(1, top + 1, r.width() - 2, r.height() - top - 2)
            p.setPen(QtGui.QColor("#99A8B4"))
            p.drawRect(0, top, r.width() - 2, r.height() - top - 2)
            if self._title:
                tw = fm.horizontalAdvance(self._title)
                p.fillRect(QtCore.QRect(8, 0, tw + 4, fm.height()), self._bg if self._opaque else QtGui.QColor("#EEEEEE"))
                p.setPen(QtGui.QColor("#000000"))
                p.drawText(10, fm.ascent(), self._title)
        elif bd == "EtchedBorder":
            p.setPen(QtGui.QColor("#FFFFFF"))
            p.drawRect(1, 1, r.width() - 2, r.height() - 2)
            p.setPen(QtGui.QColor("#99A8B4"))
            p.drawRect(0, 0, r.width() - 2, r.height() - 2)
        elif bd == "LineBorder":
            p.setPen(QtGui.QColor(self._node.get("bdc") or "#000000"))
            p.drawRect(0, 0, r.width() - 1, r.height() - 1)
        elif bd in ("BevelBorder", "SoftBevelBorder"):
            p.setPen(QtGui.QColor("#FFFFFF"))
            p.drawLine(0, 0, r.width() - 1, 0)
            p.drawLine(0, 0, 0, r.height() - 1)
            p.setPen(QtGui.QColor("#6F7D8C"))
            p.drawLine(0, r.height() - 1, r.width() - 1, r.height() - 1)
            p.drawLine(r.width() - 1, 0, r.width() - 1, r.height() - 1)
        p.end()


_FIELD_CSS = (
    "QLineEdit {{ background: {bg}; color: #000000; border: 1px solid #7A8A99; "
    "padding: 0px 2px; selection-background-color: #B8CFE5; selection-color: #000000; }}"
    "QLineEdit:focus {{ background: #FFFFE0; border: 1px solid #1B4F8F; }}"
    "QLineEdit:disabled {{ background: #E0E0E0; color: #000000; }}"
)

_COMBO_CSS = (
    "QComboBox {{ background: {bg}; color: #000000; border: 1px solid #7A8A99; padding: 0px 2px; }}"
    "QComboBox::drop-down {{ width: 16px; border-left: 1px solid #7A8A99; background: #C8D5E3; }}"
    "QComboBox QAbstractItemView {{ background: #FFFFFF; selection-background-color: #B8CFE5; selection-color: #000000; }}"
)


class OfficialFormWidget(QtWidgets.QWidget):
    """Resmî BDP formunu (sekmeli) gösteren ve değerleri toplayan bileşen."""

    values_changed = QtCore.pyqtSignal()

    def __init__(self, tur: str, donem_tip: str = "AYLIK", parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self.tur = tur
        self.donem_tip = donem_tip
        self._inputs: dict[str, QtWidgets.QWidget] = {}
        self._loading = False
        self._tab_depth = 0
        self.label_paths: dict[str, list[str]] = {}
        data = yukle(tur) or {}
        self.meta = {k: v for k, v in data.items() if k != "form"}
        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        root = data.get("form")
        self.tabs: QtWidgets.QTabWidget | None = None
        if root:
            kids = root.get("kids", [])
            tabs_node = kids[0] if len(kids) == 1 and kids[0].get("t") == "JTabbedPane" else None
            top = self._build(tabs_node or root, None, is_root=tabs_node is None)
            if top is not None:
                if tabs_node is not None:
                    top.setMinimumSize(0, 0)
                    top.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Expanding)
                lay.addWidget(top)

    # ------------------------------------------------------------------ build
    def _build(self, node: dict[str, Any], parent: QtWidgets.QWidget | None, is_root: bool = False) -> QtWidgets.QWidget | None:
        t = node.get("t", "")
        if t == "JTabbedPane":
            return self._build_tabs(node, parent)
        if t in ("JScrollPane",):
            return self._build_scroll(node, parent)
        if t == "JLabel":
            return self._label(node, parent)
        if t in ("FormattedEdit", "JTextField", "JPasswordField", "CSTextField") or t.endswith("Edit"):
            return self._line(node, parent)
        if t in ("JTextArea", "JEditorPane", "JTextPane"):
            return self._textarea(node, parent)
        if t in ("CSComboBox", "JComboBox"):
            return self._combo(node, parent)
        if t == "JCheckBox":
            return self._check(node, parent)
        if t == "JRadioButton":
            return self._radio(node, parent)
        if t in ("JButton", "NoFocusButton", "JToggleButton"):
            return self._button(node, parent)
        if t == "JTable":
            return self._table(node, parent)
        return self._panel(node, parent, is_root)

    def _place(self, w: QtWidgets.QWidget, node: dict[str, Any]) -> None:
        x, y, ww, hh = node.get("b", [0, 0, 100, 20])
        w.setGeometry(x, y, max(ww, 1), max(hh, 1))
        if not node.get("vis", True):
            w.hide()
        if not node.get("en", True):
            w.setEnabled(False)

    def _panel(self, node: dict[str, Any], parent: QtWidgets.QWidget | None, is_root: bool) -> QtWidgets.QWidget:
        w = _Panel(node, parent)
        self._place(w, node)
        kids = self._resolve_overlaps(node.get("kids", []))
        for k in kids:
            c = self._build(k, w)
            if c is not None:
                c.setParent(w)
                c.show() if k.get("vis", True) else c.hide()
        self._map_labels(kids)
        if is_root:
            w.setMinimumSize(node["b"][2], node["b"][3])
        return w

    def _map_labels(self, kids: list[dict[str, Any]]) -> None:
        """Etiket metni -> yanındaki giriş alanı yolu (veri aktarımı için)."""
        inputs = [k for k in kids if k.get("p") in self._inputs and k.get("vis", True)]
        for lab in kids:
            if lab.get("t") != "JLabel" or not lab.get("text"):
                continue
            ly = lab["b"][1] + lab["b"][3] / 2
            best = None
            for k in inputs:
                ky = k["b"][1] + k["b"][3] / 2
                if k["b"][0] >= lab["b"][0] and abs(ky - ly) <= 12:
                    if best is None or k["b"][0] < best["b"][0]:
                        best = k
            if best is not None:
                key = lab["text"].strip().lower()
                self.label_paths.setdefault(key, []).append(best["p"])

    def value_of(self, label: str, index: int = 0) -> Any:
        paths = self.label_paths.get(label.strip().lower(), [])
        if index >= len(paths):
            return None
        w = self._inputs.get(paths[index])
        if isinstance(w, QtWidgets.QLineEdit):
            return w.text()
        if isinstance(w, QtWidgets.QComboBox):
            return w.currentIndex()
        return None

    def prefill(self, label: str, value: Any, index: int = 0) -> bool:
        """Etiketin yanındaki alanı (boşsa) doldurur."""
        paths = self.label_paths.get(label.strip().lower(), [])
        if index >= len(paths):
            return False
        w = self._inputs.get(paths[index])
        self._loading = True
        try:
            if isinstance(w, QtWidgets.QLineEdit):
                if not w.text():
                    w.setText(str(value))
                return True
            if isinstance(w, QtWidgets.QComboBox) and isinstance(value, int) and 0 <= value < w.count():
                w.setCurrentIndex(value)
                return True
        finally:
            self._loading = False
        return False

    def _resolve_overlaps(self, kids: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Aynı konumdaki dönem panellerinden beyanname dönem tipine uygun olanı seçer."""
        groups: dict[tuple, list[dict[str, Any]]] = {}
        for k in kids:
            if k.get("t") == "JPanel" and not k.get("bd") and k.get("kids"):
                key = (k["b"][0], k["b"][1], k["b"][2])
                groups.setdefault(key, []).append(k)
        drop: set[int] = set()
        for g in groups.values():
            if len(g) < 2:
                continue
            chosen = self._pick_period(g)
            chosen["vis"] = True
            for k in g:
                if k is not chosen:
                    drop.add(id(k))
        return [k for k in kids if id(k) not in drop]

    def _labels(self, k: dict[str, Any]) -> list[str]:
        return [c.get("text", "") for c in k.get("kids", []) if c.get("t") == "JLabel"]

    def _pick_period(self, group: list[dict[str, Any]]) -> dict[str, Any]:
        tip = self.donem_tip
        for k in group:
            lab = self._labels(k)
            n_combo = sum(1 for c in k.get("kids", []) if c.get("t") in ("CSComboBox", "JComboBox"))
            if tip == "AYLIK" and lab[:2] == ["Ay", "Yıl"] and n_combo == 1:
                return k
            if tip == "YILLIK" and lab[:1] == ["Yıl"] and n_combo == 0:
                return k
            if tip == "CEYREK" and ("Dilim" in lab or (lab[:1] == ["Dönem"] and "Yılı" in lab)):
                return k
        return group[0]

    def _label(self, node: dict[str, Any], parent: QtWidgets.QWidget | None) -> QtWidgets.QWidget:
        text = node.get("text", "")
        lb = QtWidgets.QLabel(text, parent)
        lb.setFont(_font(node))
        fg = node.get("fg") or "#000000"
        pal = lb.palette()
        pal.setColor(QtGui.QPalette.WindowText, QtGui.QColor(fg))
        lb.setPalette(pal)
        ha = _HALIGN.get(node.get("ha", 2), QtCore.Qt.AlignLeft)
        va = QtCore.Qt.AlignVCenter
        if node.get("va") == 1:
            va = QtCore.Qt.AlignTop
        lb.setAlignment(ha | va)
        lb.setWordWrap(node["b"][3] > 34 and len(text) > 20)
        lb.setTextFormat(QtCore.Qt.RichText if text.lstrip().lower().startswith("<html>") else QtCore.Qt.PlainText)
        if node.get("op"):
            lb.setAutoFillBackground(True)
            pal.setColor(QtGui.QPalette.Window, QtGui.QColor(node.get("bg") or "#EEEEEE"))
            lb.setPalette(pal)
        self._place(lb, node)
        return lb

    def _line(self, node: dict[str, Any], parent: QtWidgets.QWidget | None) -> QtWidgets.QWidget:
        e = QtWidgets.QLineEdit(node.get("text", ""), parent)
        e.setFont(_font(node))
        bg = node.get("bg") or "#FFFFFF"
        e.setStyleSheet(_FIELD_CSS.format(bg=bg))
        ha = node.get("ha", 2)
        if ha == 4:
            e.setAlignment(QtCore.Qt.AlignRight)
        elif ha == 0:
            e.setAlignment(QtCore.Qt.AlignHCenter)
        if not node.get("ed", True):
            e.setReadOnly(True)
        self._place(e, node)
        self._inputs[node["p"]] = e
        e.textChanged.connect(self._changed)
        return e

    def _textarea(self, node: dict[str, Any], parent: QtWidgets.QWidget | None) -> QtWidgets.QWidget:
        e = QtWidgets.QPlainTextEdit(node.get("text", ""), parent)
        e.setFont(_font(node))
        e.setStyleSheet("QPlainTextEdit { background: #FFFFFF; border: 1px solid #7A8A99; }")
        self._place(e, node)
        self._inputs[node["p"]] = e
        e.textChanged.connect(self._changed)
        return e

    def _combo(self, node: dict[str, Any], parent: QtWidgets.QWidget | None) -> QtWidgets.QWidget:
        c = QtWidgets.QComboBox(parent)
        c.setFont(_font(node))
        c.addItems(["" if i.startswith("com.cs.") else i for i in node.get("items", [])])
        si = node.get("si", -1)
        c.setCurrentIndex(si if si is not None and si >= 0 else (0 if c.count() else -1))
        c.setStyleSheet(_COMBO_CSS.format(bg="#FFFFFF" if node.get("en", True) else "#E0E0E0"))
        self._place(c, node)
        self._inputs[node["p"]] = c
        c.currentIndexChanged.connect(self._changed)
        return c

    def _check(self, node: dict[str, Any], parent: QtWidgets.QWidget | None) -> QtWidgets.QWidget:
        c = QtWidgets.QCheckBox(node.get("text", ""), parent)
        c.setFont(_font(node))
        c.setChecked(bool(node.get("sel")))
        self._place(c, node)
        self._inputs[node["p"]] = c
        c.toggled.connect(self._changed)
        return c

    def _radio(self, node: dict[str, Any], parent: QtWidgets.QWidget | None) -> QtWidgets.QWidget:
        c = QtWidgets.QRadioButton(node.get("text", ""), parent)
        c.setFont(_font(node))
        c.setChecked(bool(node.get("sel")))
        self._place(c, node)
        self._inputs[node["p"]] = c
        c.toggled.connect(self._changed)
        return c

    def _button(self, node: dict[str, Any], parent: QtWidgets.QWidget | None) -> QtWidgets.QWidget:
        b = QtWidgets.QPushButton(node.get("text", ""), parent)
        b.setFont(_font(node))
        b.setStyleSheet(
            "QPushButton { background: #C8D5E3; border: 1px solid #5A6B7B; padding: 0px; color: #000000; }"
            "QPushButton:pressed { background: #9FB3C9; }"
        )
        self._place(b, node)
        return b

    def _table(self, node: dict[str, Any], parent: QtWidgets.QWidget | None) -> QtWidgets.QWidget:
        cols = node.get("cols", [])
        data = node.get("data", [])
        rows = max(int(node.get("rows", 0)), len(data))
        t = QtWidgets.QTableWidget(rows, len(cols), parent)
        t.setFont(_font(node))
        t.setHorizontalHeaderLabels([c.get("h", "") for c in cols])
        for i, c in enumerate(cols):
            t.setColumnWidth(i, max(int(c.get("w", 75)), 30))
        hf = _font(node)
        hf.setBold(True)
        t.horizontalHeader().setFont(hf)
        t.horizontalHeader().setFixedHeight(22)
        t.horizontalHeader().setDefaultAlignment(QtCore.Qt.AlignCenter)
        t.verticalHeader().setVisible(False)
        t.verticalHeader().setDefaultSectionSize(max(int(node.get("rh", 16)), 16))
        t.horizontalHeader().setStretchLastSection(False)
        t.setStyleSheet(
            "QTableWidget { background: #FFFFFF; gridline-color: #C0C8D0; border: 1px solid #7A8A99; "
            "selection-background-color: #B8CFE5; selection-color: #000000; }"
            "QHeaderView::section { background: #C8D5E3; border: 1px solid #99A8B4; padding: 1px 2px; color: #000000; }"
        )
        for r, row in enumerate(data):
            for c, v in enumerate(row):
                if v:
                    t.setItem(r, c, QtWidgets.QTableWidgetItem(v))
        self._place(t, node)
        self._inputs[node["p"]] = t
        t.itemChanged.connect(self._changed)
        if self._tab_depth > 0 and parent is not None:
            self._table_toolbar(t, parent, node)
        return t

    def _table_toolbar(self, t: QtWidgets.QTableWidget, parent: QtWidgets.QWidget, node: dict[str, Any]) -> None:
        """Resmî BDP tablo araç çubuğu (tabletoolbarbean): satır ekle/sil, Excel, satıra git, tümünü sil."""
        x, y, w, _h = node["b"]
        icon_dir = FORM_DIR / "ikonlar"
        items = (
            ("add.gif", "Tabloya Satır Ekle", lambda: self._row_add(t)),
            ("remove.gif", "Tabloda Seçilmiş Satırı Sil", lambda: self._row_remove(t)),
            ("excelimport.gif", "Excel'den Veri Al", lambda: self._row_import(t)),
            ("goto.gif", "Satıra Git", lambda: self._row_goto(t)),
            ("r_all.gif", "Bütün Satırları Sil", lambda: self._row_clear(t)),
        )
        for i, (icon, tip, fn) in enumerate(items):
            b = QtWidgets.QToolButton(parent)
            b.setIcon(QtGui.QIcon(str(icon_dir / icon)))
            b.setToolTip(tip)
            b.setAutoRaise(False)
            b.setFocusPolicy(QtCore.Qt.NoFocus)
            b.setStyleSheet("QToolButton { background: #C9D2EE; border: 1px solid #7A8A99; padding: 0px; }"
                            "QToolButton:pressed { background: #9FB3C9; }")
            b.setGeometry(x + w + 1, y + i * 15, 15, 16)
            b.clicked.connect(lambda _=False, f=fn: f())
            b.setVisible(node.get("vis", True))

    def _row_add(self, t: QtWidgets.QTableWidget) -> None:
        r = t.rowCount()
        t.insertRow(r)
        t.setCurrentCell(r, 0)
        t.scrollToBottom()
        self._changed()

    def _row_remove(self, t: QtWidgets.QTableWidget) -> None:
        rows = sorted({i.row() for i in t.selectedIndexes()}, reverse=True)
        if not rows and t.currentRow() >= 0:
            rows = [t.currentRow()]
        for r in rows:
            t.removeRow(r)
        self._changed()

    def _row_clear(self, t: QtWidgets.QTableWidget) -> None:
        if t.rowCount() and QtWidgets.QMessageBox.question(
            self, "Beyanname Düzenleme Programı", "Bütün satırlar silinecek. Emin misiniz?"
        ) == QtWidgets.QMessageBox.Yes:
            t.setRowCount(0)
            self._changed()

    def _row_goto(self, t: QtWidgets.QTableWidget) -> None:
        if not t.rowCount():
            return
        n, ok = QtWidgets.QInputDialog.getInt(self, "Satıra Git", "Satır no:", 1, 1, t.rowCount())
        if ok:
            t.setCurrentCell(n - 1, 0)

    def _row_import(self, t: QtWidgets.QTableWidget) -> None:
        path, _ = QtWidgets.QFileDialog.getOpenFileName(
            self, "Excel'den Veri Al", "", "CSV / Metin (*.csv *.txt);;Tüm Dosyalar (*)"
        )
        if not path:
            return
        import csv
        try:
            with open(path, encoding="utf-8-sig", newline="") as fh:
                sample = fh.read(2048)
                fh.seek(0)
                delim = ";" if sample.count(";") >= sample.count(",") else ","
                for row in csv.reader(fh, delimiter=delim):
                    r = t.rowCount()
                    t.insertRow(r)
                    for c, v in enumerate(row[: t.columnCount()]):
                        t.setItem(r, c, QtWidgets.QTableWidgetItem(v))
        except (OSError, UnicodeDecodeError) as exc:
            QtWidgets.QMessageBox.warning(self, "Excel'den Veri Al", f"Dosya okunamadı: {exc}")
        self._changed()

    def _build_scroll(self, node: dict[str, Any], parent: QtWidgets.QWidget | None) -> QtWidgets.QWidget:
        kids = node.get("kids", [])
        if len(kids) == 1 and kids[0].get("t") == "JTable":
            tnode = dict(kids[0])
            tnode["b"] = list(node["b"])
            tnode["vis"] = node.get("vis", True)
            return self._table(tnode, parent)
        sa = QtWidgets.QScrollArea(parent)
        sa.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self._place(sa, node)
        if kids:
            inner = self._build(kids[0], None)
            if inner is not None:
                sa.setWidget(inner)
        return sa

    def _build_tabs(self, node: dict[str, Any], parent: QtWidgets.QWidget | None) -> QtWidgets.QWidget:
        tw = QtWidgets.QTabWidget(parent)
        tw.setObjectName("resmiSekmeler")
        tabs_list = node.get("tabs", [])
        pane_bg = (tabs_list[0]["c"].get("bg") if tabs_list else None) or "#EEEEEE"
        tw.setFont(_font({"f": ["Dialog", 12, 1]}))
        tw.setStyleSheet(
            "QTabWidget::pane { border: 1px solid #6F7D8C; background: " + pane_bg + "; top: -1px; }"
            "QTabBar::tab { background: #D2DEEA; border: 1px solid #6F7D8C; border-bottom: none; "
            "padding: 3px 9px; margin-right: 1px; color: #000000; }"
            "QTabBar::tab:selected { background: " + pane_bg + "; font-weight: bold; }"
        )
        self._tab_depth += 1
        for tab in node.get("tabs", []):
            page_node = tab["c"]
            inner = self._build(page_node, None, is_root=True)
            sa = QtWidgets.QScrollArea()
            sa.setFrameShape(QtWidgets.QFrame.NoFrame)
            sa.setWidgetResizable(False)
            if inner is not None:
                bw, bh = page_node["b"][2], page_node["b"][3]
                # içerik panelinin gerçek yüksekliği (alt çocukların en altı)
                inner.resize(bw, max(bh, self._content_height(page_node)))
                inner.setGeometry(0, 0, inner.width(), inner.height())
                sa.setWidget(inner)
            page_bg = page_node.get("bg") or "#EEEEEE"
            sa.setStyleSheet("QScrollArea { background: " + page_bg + "; }")
            sa.viewport().setAutoFillBackground(True)
            vp = sa.viewport().palette()
            vp.setColor(QtGui.QPalette.Window, QtGui.QColor(page_bg))
            sa.viewport().setPalette(vp)
            tw.addTab(sa, tab.get("title", "").strip())
        self._tab_depth -= 1
        if self._tab_depth == 0 and self.tabs is None:
            self.tabs = tw
        if not node.get("vis", True):
            tw.hide()
        return tw

    @staticmethod
    def _content_height(node: dict[str, Any]) -> int:
        bottom = 0
        stack = [(node, 0)]
        while stack:
            n, off = stack.pop()
            b = n.get("b", [0, 0, 0, 0])
            bottom = max(bottom, off + b[1] + b[3])
            for k in n.get("kids", []):
                if k.get("t") == "JPanel" and k.get("vis", True):
                    stack.append((k, off + b[1]))
        return bottom + 10

    # ------------------------------------------------------------------ values
    def _changed(self, *_: Any) -> None:
        if not self._loading:
            self.values_changed.emit()

    def get_values(self) -> dict[str, Any]:
        out: dict[str, Any] = {}
        for key, w in self._inputs.items():
            if isinstance(w, QtWidgets.QLineEdit):
                if w.text():
                    out[key] = w.text()
            elif isinstance(w, QtWidgets.QPlainTextEdit):
                if w.toPlainText():
                    out[key] = w.toPlainText()
            elif isinstance(w, QtWidgets.QComboBox):
                out[key] = w.currentIndex()
            elif isinstance(w, (QtWidgets.QCheckBox, QtWidgets.QRadioButton)):
                out[key] = w.isChecked()
            elif isinstance(w, QtWidgets.QTableWidget):
                rows = []
                for r in range(w.rowCount()):
                    row = [(w.item(r, c).text() if w.item(r, c) else "") for c in range(w.columnCount())]
                    rows.append(row)
                if any(any(c for c in r) for r in rows):
                    out[key] = rows
        return out

    def set_values(self, values: dict[str, Any]) -> None:
        self._loading = True
        try:
            for key, w in self._inputs.items():
                if key not in values:
                    continue
                v = values[key]
                if isinstance(w, QtWidgets.QLineEdit):
                    w.setText(str(v))
                elif isinstance(w, QtWidgets.QPlainTextEdit):
                    w.setPlainText(str(v))
                elif isinstance(w, QtWidgets.QComboBox):
                    if isinstance(v, int) and v < w.count():
                        w.setCurrentIndex(v)
                elif isinstance(w, (QtWidgets.QCheckBox, QtWidgets.QRadioButton)):
                    w.setChecked(bool(v))
                elif isinstance(w, QtWidgets.QTableWidget) and isinstance(v, list):
                    for r, row in enumerate(v):
                        if r >= w.rowCount():
                            break
                        for c, txt in enumerate(row):
                            if c < w.columnCount():
                                w.setItem(r, c, QtWidgets.QTableWidgetItem(txt))
        finally:
            self._loading = False

    def icerik_boyutu(self) -> tuple[int, int]:
        """Sekmesiz (iletişim kutusu) formların gerçek içerik boyutu."""
        kids = ((yukle(self.tur) or {}).get("form") or {}).get("kids", [])
        sag = max((k["b"][0] + k["b"][2] for k in kids if k.get("vis", True)), default=480)
        alt = max((k["b"][1] + k["b"][3] for k in kids if k.get("vis", True)), default=520)
        return sag + 10, alt + 12

    def tab_titles(self) -> list[str]:
        if not self.tabs:
            return []
        return [self.tabs.tabText(i) for i in range(self.tabs.count())]
