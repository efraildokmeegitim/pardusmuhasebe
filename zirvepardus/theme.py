"""Zirve Finansman tarzı klasik masaüstü ERP görsel teması ve vektörel ikon üreticisi."""

import math

from PyQt5 import QtCore, QtGui

# Klasik Zirve kurumsal lacivert / çelik mavisi / açık gri ERP renk paleti
COLORS = {
    "header_dark": "#16324F",
    "header_mid": "#1E4976",
    "header_accent": "#E09F3E",
    "sidebar_bg": "#EEF2F7",
    "panel_bg": "#F7F9FC",
    "card_bg": "#FFFFFF",
    "border": "#C5D1DE",
    "grid_alt": "#F3F7FB",
    "tdhp_ana_bg": "#FFFFFF",
    "tdhp_alt_bg": "#FFF9C4",  # Zirve'nin meşhur sarı alt hesap (detay: evet) rengi
    "borc_fg": "#0D47A1",
    "alacak_fg": "#1B5E20",
    "danger_fg": "#C62828",
    "danger_bg": "#FFEBEE",
    "success_fg": "#2E7D32",
    "success_bg": "#E8F5E9",
    "warning_bg": "#FFF8E1",
    "fn_bar_bg": "#E3EAF2",
}


APP_STYLESHEET = """
QWidget {
    font-family: "DejaVu Sans", "Liberation Sans", sans-serif;
    font-size: 11px;
}

QMainWindow, QDialog, QMessageBox {
    background-color: #EDF2F8;
    color: #1C2833;
}

QMenuBar {
    background-color: #E6ECF2;
    color: #16324F;
    border-bottom: 1px solid #B0C2D4;
    font-size: 11px;
    font-weight: bold;
    padding: 2px 4px;
}

QMenuBar::item {
    background: transparent;
    padding: 4px 10px;
    border-radius: 3px;
}

QMenuBar::item:selected {
    background-color: #2E4D7B;
    color: #FFFFFF;
}

QMenu {
    background-color: #FFFFFF;
    border: 1px solid #5B9BD5;
    color: #16324F;
    font-size: 11px;
    padding: 4px;
}

QMenu::item {
    padding: 5px 24px 5px 12px;
    border-radius: 2px;
}

QMenu::item:selected {
    background-color: #2E4D7B;
    color: #FFFFFF;
}

QMenu::separator {
    height: 1px;
    background: #D0DCE8;
    margin: 4px 6px;
}

QFrame#TopHeaderBar {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                                stop:0 #132A46, stop:0.6 #1E4976, stop:1 #16375B);
    border-bottom: 2px solid #E09F3E;
}

QLabel#HeaderTitle {
    color: #FFFFFF;
    font-size: 14px;
    font-weight: bold;
}

QLabel#HeaderFirmBadge {
    background-color: rgba(255, 255, 255, 0.14);
    color: #FFFDE7;
    border: 1px solid rgba(224, 159, 62, 0.75);
    border-radius: 4px;
    padding: 4px 10px;
    font-size: 11px;
    font-weight: bold;
}

QPushButton#HeaderBtn {
    background-color: rgba(255, 255, 255, 0.12);
    color: #FFFFFF;
    border: 1px solid rgba(255, 255, 255, 0.28);
    border-radius: 4px;
    padding: 4px 9px;
    font-weight: bold;
    font-size: 11px;
}

QPushButton#HeaderBtn:hover {
    background-color: #E09F3E;
    color: #132A46;
    border-color: #E09F3E;
}

QTabWidget#MainWorkspaceTabs::pane {
    border: 1px solid #B5C4D4;
    background: #EFF3F8;
    top: -1px;
}

QTabWidget#MainWorkspaceTabs > QTabBar::tab {
    background: #DCE4EE;
    color: #243746;
    border: 1px solid #B5C4D4;
    border-bottom: none;
    border-top-left-radius: 3px;
    border-top-right-radius: 3px;
    padding: 6px 14px;
    margin-right: 2px;
    font-size: 11px;
    font-weight: bold;
}

QTabWidget#MainWorkspaceTabs > QTabBar::tab:selected {
    background: #EFF3F8;
    color: #132A46;
    border-top: 3px solid #2E4D7B;
}

QTabWidget::pane {
    border: 1px solid #9CB6D0;
    background: #FFFFFF;
    top: -1px;
}

QTabBar::tab {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                                stop:0 #F3F7FB, stop:1 #DFE8F3);
    color: #243746;
    border: 1px solid #9CB6D0;
    border-bottom: none;
    border-top-left-radius: 3px;
    border-top-right-radius: 3px;
    padding: 6px 16px;
    margin-right: 2px;
    font-size: 11px;
}

QTabBar::tab:hover {
    background: #F4F8FD;
    color: #16324F;
}

QTabBar::tab:selected {
    background: #FFFFFF;
    color: #1E40AF;
    border: 1px solid #5B9BD5;
    border-top: 3px solid #2E4D7B;
    border-bottom: 1px solid #FFFFFF;
}

QGroupBox {
    background-color: #FFFFFF;
    border: 1px solid #5B9BD5;
    border-radius: 4px;
    margin-top: 12px;
    padding-top: 14px;
    font-weight: bold;
    color: #1E40AF;
    font-size: 11px;
}

QGroupBox::title {
    subcontrol-origin: margin;
    left: 10px;
    padding: 0 6px;
    background-color: #FFFFFF;
    color: #1E40AF;
}

QTableWidget, QTableView, QTreeWidget, QListWidget {
    background-color: #FFFFFF;
    alternate-background-color: #F4F8FC;
    gridline-color: #D6E2EE;
    border: 1px solid #9CB6D0;
    border-radius: 2px;
    selection-background-color: #2E4D7B;
    selection-color: #FFFFFF;
    font-size: 11px;
}

QHeaderView::section {
    background-color: #2E4D7B;
    color: #FFFFFF;
    font-weight: bold;
    border: none;
    border-right: 1px solid #3B5F93;
    border-bottom: 1px solid #1E3557;
    padding: 5px 7px;
    font-size: 11px;
}

QTableCornerButton::section {
    background-color: #2E4D7B;
    border: none;
    border-right: 1px solid #3B5F93;
    border-bottom: 1px solid #1E3557;
}

QLineEdit, QComboBox, QDateEdit, QDoubleSpinBox, QSpinBox, QPlainTextEdit, QTextEdit {
    background-color: #FFFFFF;
    border: 1px solid #A8BFD6;
    border-radius: 3px;
    padding: 3px 7px;
    color: #1E293B;
    min-height: 23px;
}

QLineEdit:hover, QComboBox:hover, QDateEdit:hover, QDoubleSpinBox:hover, QSpinBox:hover,
QPlainTextEdit:hover, QTextEdit:hover {
    border-color: #5B9BD5;
}

QLineEdit:focus, QComboBox:focus, QDateEdit:focus, QDoubleSpinBox:focus, QSpinBox:focus,
QPlainTextEdit:focus, QTextEdit:focus {
    border: 1.5px solid #2E4D7B;
    background-color: #FFFCE6;
}

QLineEdit:read-only, QDateEdit:read-only, QDoubleSpinBox:read-only, QSpinBox:read-only,
QPlainTextEdit:read-only, QTextEdit:read-only {
    background-color: #F8FAFC;
    color: #334155;
    border-color: #CBD5E1;
}

QLineEdit:disabled, QComboBox:disabled, QDateEdit:disabled, QDoubleSpinBox:disabled, QSpinBox:disabled {
    background-color: #F1F5F9;
    color: #64748B;
    border-color: #CBD5E1;
}

QComboBox QAbstractItemView {
    background-color: #FFFFFF;
    border: 1px solid #5B9BD5;
    selection-background-color: #2E4D7B;
    selection-color: #FFFFFF;
}

QCheckBox, QRadioButton {
    color: #1E293B;
    spacing: 6px;
}

QPushButton, QToolButton {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                                stop:0 #FFFFFF, stop:1 #E6EEF8);
    border: 1px solid #8FB1D6;
    border-radius: 3px;
    padding: 5px 11px;
    color: #16324F;
    font-size: 11px;
    font-weight: bold;
}

QPushButton:hover, QToolButton:hover {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                                stop:0 #F4F9FF, stop:1 #D2E3F7);
    border-color: #2E4D7B;
    color: #0F2942;
}

QPushButton:pressed, QToolButton:pressed {
    background-color: #C5DAF2;
}

QToolButton::menu-indicator {
    width: 0px;
}

QPushButton#PrimaryBtn {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                                stop:0 #2E5A94, stop:1 #1E4070);
    color: #FFFFFF;
    border: 1px solid #16324F;
    border-radius: 3px;
    padding: 5px 12px;
}

QPushButton#PrimaryBtn:hover {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                                stop:0 #386DB2, stop:1 #26518C);
}

QPushButton#SuccessBtn {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                                stop:0 #1D7A40, stop:1 #156031);
    color: #FFFFFF;
    border: 1px solid #14532D;
    border-radius: 3px;
    padding: 5px 12px;
}

QPushButton#SuccessBtn:hover {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                                stop:0 #228E4B, stop:1 #187039);
}

QPushButton#DangerBtn {
    background-color: #FEF2F2;
    color: #991B1B;
    border: 1px solid #FCA5A5;
    border-radius: 3px;
    padding: 5px 12px;
}

QPushButton#DangerBtn:hover {
    background-color: #FEE2E2;
    border-color: #EF4444;
}

QFrame#FunctionKeyBar {
    background-color: #E4ECF5;
    border-top: 1px solid #9CB6D0;
    min-height: 34px;
}

QPushButton#FnKeyBtn {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                                stop:0 #FFFFFF, stop:1 #E8EFF7);
    border: 1px solid #8FB1D6;
    border-bottom: 2px solid #2E4D7B;
    border-radius: 3px;
    padding: 4px 9px;
    font-size: 10.5px;
    color: #16324F;
    font-weight: bold;
}

QPushButton#FnKeyBtn:hover {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                                stop:0 #F4F9FF, stop:1 #D2E3F7);
    border-color: #1E40AF;
    color: #1E40AF;
}

QSplitter::handle {
    background-color: #C8D6E5;
}

QScrollBar:vertical {
    background: #E8EFF7;
    width: 11px;
    margin: 0px;
}

QScrollBar::handle:vertical {
    background: #9BB2CB;
    min-height: 24px;
    border-radius: 3px;
}

QScrollBar::handle:vertical:hover {
    background: #6B8CAE;
}

QScrollBar:horizontal {
    background: #E8EFF7;
    height: 11px;
    margin: 0px;
}

QScrollBar::handle:horizontal {
    background: #9BB2CB;
    min-width: 24px;
    border-radius: 3px;
}

QScrollBar::handle:horizontal:hover {
    background: #6B8CAE;
}

QScrollBar::add-line, QScrollBar::sub-line {
    height: 0px;
    width: 0px;
}

QPushButton#ModuleTileBtn {
    background-color: #FFFFFF;
    border: 1px solid #C5D1DE;
    border-radius: 6px;
    padding: 8px 10px;
    text-align: left;
    color: #16324F;
    font-size: 11px;
    font-weight: bold;
}

QPushButton#ModuleTileBtn:hover {
    background-color: #F0F6FF;
    border: 2px solid #1E4976;
}

QFrame#KpiCard {
    background-color: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 8px;
}

QFrame#KpiCard:hover {
    background-color: #F8FAFC;
    border-color: #94A3B8;
}

QPushButton#QuickActionBtn {
    background-color: #FFFFFF;
    color: #1E293B;
    border: 1px solid #CBD5E1;
    border-radius: 6px;
    padding: 6px 12px;
    font-size: 11px;
    font-weight: bold;
}

QPushButton#QuickActionBtn:hover {
    background-color: #EFF6FF;
    color: #1D4ED8;
    border-color: #93C5FD;
}

QPushButton#FilterBtn {
    background-color: #F1F5F9;
    color: #475569;
    border: 1px solid #CBD5E1;
    border-radius: 6px;
    padding: 5px 14px;
    font-size: 11px;
    font-weight: bold;
}

QPushButton#FilterBtn:checked {
    background-color: #1E4976;
    color: #FFFFFF;
    border-color: #1E4976;
}

QPushButton#FilterBtn:hover:!checked {
    background-color: #E2E8F0;
    color: #1E293B;
}

QLineEdit#SearchInput {
    background-color: #FFFFFF;
    border: 1.5px solid #CBD5E1;
    border-radius: 6px;
    padding: 6px 12px;
    font-size: 11.5px;
    color: #0F172A;
}

QLineEdit#SearchInput:focus {
    border: 2px solid #2563EB;
    background-color: #FFFFFF;
}

QPushButton#ZirveTileBtn {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                                stop:0 #FFFFFF, stop:0.6 #F7FAFD, stop:1 #E4EDF7);
    border: 1px solid #A2B6CC;
    border-radius: 4px;
    padding: 7px 10px;
    text-align: left;
    color: #16324F;
    font-size: 11px;
    font-weight: bold;
}

QPushButton#ZirveTileBtn:hover {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                                stop:0 #FFFDE7, stop:1 #FFF9C4);
    border: 2px solid #E09F3E;
    color: #0D233A;
}

QPushButton#ZirveTileBtn:pressed {
    background: #FFE082;
}

QStatusBar {
    background-color: #16324F;
    color: #FFFFFF;
    font-weight: bold;
    font-size: 11px;
}
"""


def make_badge_icon(code_text: str, bg_hex: str, fg_hex: str = "#FFFFFF", size: int = 40) -> QtGui.QIcon:
    """Modül butonları için net rozet ikonu oluşturur."""
    pix = QtGui.QPixmap(size, size)
    pix.fill(QtCore.Qt.transparent)
    painter = QtGui.QPainter(pix)
    painter.setRenderHint(QtGui.QPainter.Antialiasing, True)

    rect = QtCore.QRectF(2, 2, size - 4, size - 4)
    base_color = QtGui.QColor(bg_hex)

    painter.setBrush(QtGui.QBrush(base_color))
    painter.setPen(QtGui.QPen(base_color.darker(120), 1))
    painter.drawRoundedRect(rect, 4, 4)

    font = QtGui.QFont("DejaVu Sans", max(8, int(size * 0.28)), QtGui.QFont.Bold)
    painter.setFont(font)
    painter.setPen(QtGui.QColor(fg_hex))
    painter.drawText(rect, QtCore.Qt.AlignCenter, code_text)
    painter.end()
    return QtGui.QIcon(pix)


def make_zirve_toolbar_icon(name: str, color_hex: str = "#7A869A", size: int = 24) -> QtGui.QIcon:
    """Üst beyaz şeritteki resmi Zirve v10 düz gri vektörel araç çubuğu ikonlarını çizer."""
    pix = QtGui.QPixmap(size, size)
    pix.fill(QtCore.Qt.transparent)
    p = QtGui.QPainter(pix)
    p.setRenderHint(QtGui.QPainter.Antialiasing, True)
    p.scale(size / 24.0, size / 24.0)

    col = QtGui.QColor(color_hex)
    pen = QtGui.QPen(col, 1.7, QtCore.Qt.SolidLine, QtCore.Qt.RoundCap, QtCore.Qt.RoundJoin)
    p.setPen(pen)
    p.setBrush(QtCore.Qt.NoBrush)

    n = name.lower()
    if n == "warning":
        p.drawPolygon(QtGui.QPolygonF([
            QtCore.QPointF(12, 4), QtCore.QPointF(21, 19), QtCore.QPointF(3, 19)
        ]))
        p.drawLine(12, 10, 12, 14)
        p.drawPoint(12, 17)
    elif n == "globe":
        p.drawEllipse(4, 4, 16, 16)
        p.drawLine(4, 12, 20, 12)
        p.drawEllipse(8, 4, 8, 16)
    elif n == "archive":
        p.drawRoundedRect(4, 5, 16, 14, 2, 2)
        p.drawLine(4, 10, 20, 10)
        p.drawLine(9, 14, 15, 14)
    elif n == "bell":
        p.setBrush(QtGui.QBrush(col))
        p.drawChord(6, 5, 12, 14, 0, 180 * 16)
        p.drawRect(6, 11, 12, 5)
        p.drawLine(4, 16, 20, 16)
        p.setBrush(QtCore.Qt.NoBrush)
        p.drawArc(10, 16, 4, 4, 0, -180 * 16)
    elif n == "cash":
        p.drawRoundedRect(3, 6, 18, 12, 1.5, 1.5)
        p.drawEllipse(9, 9, 6, 6)
        p.drawLine(6, 9, 6, 15)
        p.drawLine(18, 9, 18, 15)
    elif n == "book":
        p.setBrush(QtGui.QBrush(col))
        p.drawRoundedRect(6, 4, 12, 16, 1.5, 1.5)
        p.setPen(QtGui.QPen(QtGui.QColor("#FFFFFF"), 1.5))
        p.drawLine(9, 8, 15, 8)
        p.drawLine(9, 12, 13, 12)
    elif n == "pin":
        p.setBrush(QtGui.QBrush(col))
        p.drawEllipse(8, 4, 8, 8)
        p.drawPolygon(QtGui.QPolygonF([
            QtCore.QPointF(8, 9), QtCore.QPointF(16, 9), QtCore.QPointF(12, 19)
        ]))
        p.setBrush(QtGui.QBrush(QtGui.QColor("#FFFFFF")))
        p.setPen(QtCore.Qt.NoPen)
        p.drawEllipse(QtCore.QRectF(10.5, 6.5, 3.0, 3.0))
    elif n == "download":
        p.drawLine(12, 4, 12, 15)
        p.drawLine(8, 11, 12, 15)
        p.drawLine(16, 11, 12, 15)
        p.drawLine(6, 19, 18, 19)
    elif n == "cloud":
        p.setBrush(QtGui.QBrush(col))
        p.drawEllipse(5, 10, 7, 7)
        p.drawEllipse(9, 7, 8, 9)
        p.drawEllipse(14, 11, 6, 6)
        p.drawRect(8, 12, 9, 5)
    elif n == "keyboard":
        p.drawRoundedRect(3, 6, 18, 12, 2, 2)
        for kx in (7, 10, 13, 16):
            p.drawPoint(kx, 10)
            p.drawPoint(kx, 13)
        p.drawLine(8, 15, 16, 15)
    elif n == "info":
        p.setBrush(QtGui.QBrush(col))
        p.drawEllipse(4, 4, 16, 16)
        p.setPen(QtGui.QPen(QtGui.QColor("#FFFFFF"), 2.0))
        p.drawLine(12, 11, 12, 16)
        p.drawPoint(12, 8)
    elif n == "chat":
        p.setBrush(QtGui.QBrush(col))
        p.drawRoundedRect(4, 5, 16, 11, 2, 2)
        p.drawPolygon(QtGui.QPolygonF([
            QtCore.QPointF(7, 16), QtCore.QPointF(11, 16), QtCore.QPointF(6, 20)
        ]))
    elif n == "edit":
        p.drawRoundedRect(5, 5, 13, 14, 2, 2)
        p.drawLine(12, 13, 19, 6)
    elif n == "help":
        p.setBrush(QtGui.QBrush(col))
        p.drawEllipse(4, 4, 16, 16)
        p.setPen(QtGui.QColor("#FFFFFF"))
        p.setFont(QtGui.QFont("DejaVu Sans", 11, QtGui.QFont.Bold))
        p.drawText(QtCore.QRectF(4, 4, 16, 16), QtCore.Qt.AlignCenter, "?")

    p.end()
    return QtGui.QIcon(pix)


def make_zirve_icon(icon_type: str, color_hex: str = "#8AB4F8", size: int = 40, active: bool = False) -> QtGui.QIcon:
    """Zirve masaüstü v10 kurumsal açık mavi/beyaz hatlı vektör ikon çizici (ölçeklenebilir 40x40 koordinat uzayı)."""
    pix = QtGui.QPixmap(size, size)
    pix.fill(QtCore.Qt.transparent)
    p = QtGui.QPainter(pix)
    p.setRenderHint(QtGui.QPainter.Antialiasing, True)

    t = icon_type.lower()

    # Özel geniş marka logoları (MevzuatTR ve Zirve Drive) - ölçeklemeden bağımsız tam kutu çizimi
    if t in ("mevzuat",):
        col_txt = QtGui.QColor("#FFFFFF" if active else "#85B2EE")
        p.setPen(col_txt)
        font_m = QtGui.QFont("DejaVu Sans", max(8, int(size * 0.30)), QtGui.QFont.Bold)
        p.setFont(font_m)
        p.drawText(QtCore.QRectF(0, 0, pix.width(), pix.height()), QtCore.Qt.AlignLeft | QtCore.Qt.AlignVCenter, "MevzuatTR")
        p.end()
        return QtGui.QIcon(pix)

    if t in ("drive",):
        col_cloud = QtGui.QColor("#FFFFFF" if active else "#85B2EE")
        p.setPen(QtCore.Qt.NoPen)
        p.setBrush(QtGui.QBrush(col_cloud))
        # Bulut kümesi
        s = size / 32.0
        p.drawEllipse(QtCore.QRectF(2 * s, 12 * s, 10 * s, 8 * s))
        p.drawEllipse(QtCore.QRectF(7 * s, 8 * s, 12 * s, 11 * s))
        p.drawEllipse(QtCore.QRectF(14 * s, 12 * s, 9 * s, 8 * s))
        p.drawRect(QtCore.QRectF(6 * s, 15 * s, 13 * s, 5 * s))
        # Sağında 'pardus' ve 'Drive'
        p.setPen(QtGui.QColor("#FFFFFF" if active else "#94A3B8"))
        p.setFont(QtGui.QFont("DejaVu Sans", max(6, int(size * 0.20)), QtGui.QFont.Bold))
        p.drawText(QtCore.QRectF(25 * s, 4 * s, 55 * s, 10 * s), QtCore.Qt.AlignLeft | QtCore.Qt.AlignVCenter, "pardus")
        p.setPen(col_cloud)
        p.setFont(QtGui.QFont("DejaVu Sans", max(8, int(size * 0.34)), QtGui.QFont.Bold))
        p.drawText(QtCore.QRectF(25 * s, 11 * s, 65 * s, 16 * s), QtCore.Qt.AlignLeft | QtCore.Qt.AlignVCenter, "Drive")
        p.end()
        return QtGui.QIcon(pix)

    # Standart 40x40 koordinat sistemini istenen boyuta ölçekle
    p.scale(size / 40.0, size / 40.0)

    col = QtGui.QColor("#FFFFFF" if active else color_hex)
    pen = QtGui.QPen(col, 2.2, QtCore.Qt.SolidLine, QtCore.Qt.RoundCap, QtCore.Qt.RoundJoin)
    p.setPen(pen)
    p.setBrush(QtCore.Qt.NoBrush)

    def draw_e_badge(bx: float, by: float) -> None:
        font_e = QtGui.QFont("DejaVu Sans", 10, QtGui.QFont.Bold)
        p.setFont(font_e)
        p.drawText(QtCore.QRectF(bx, by, 14, 14), QtCore.Qt.AlignCenter, "e")

    if t in ("firma", "firma_bilgileri"):
        p.drawRect(5, 10, 10, 9)
        p.drawLine(19, 11, 33, 11)
        p.drawLine(19, 16, 33, 16)
        p.drawLine(5, 23, 33, 23)
        p.drawLine(5, 28, 26, 28)
    elif t in ("fatura", "ftr"):
        # Üstü tırtıklı fatura yaprağı
        p.drawPolyline(QtGui.QPolygonF([
            QtCore.QPointF(7, 32), QtCore.QPointF(7, 8),
            QtCore.QPointF(11, 11), QtCore.QPointF(15, 8),
            QtCore.QPointF(19, 11), QtCore.QPointF(23, 8),
            QtCore.QPointF(27, 11), QtCore.QPointF(27, 32),
            QtCore.QPointF(7, 32)
        ]))
        p.drawLine(12, 17, 22, 17)
        p.drawLine(12, 22, 22, 22)
        p.drawLine(12, 27, 18, 27)
        p.drawRoundedRect(27, 22, 6, 9, 2, 2)
    elif t in ("irsaliye", "irs"):
        p.drawRoundedRect(6, 9, 22, 20, 2, 2)
        p.drawLine(11, 14, 23, 14)
        p.drawLine(11, 19, 23, 19)
        p.drawLine(11, 24, 19, 24)
        p.drawArc(24, 16, 9, 13, -90 * 16, 180 * 16)
    elif t in ("siparis", "sip"):
        # Sekmeli pano (Clipboard)
        p.drawRoundedRect(8, 9, 22, 25, 2, 2)
        p.drawRoundedRect(14, 6, 10, 5, 1.5, 1.5)
        p.drawLine(13, 17, 25, 17)
        p.drawLine(13, 22, 25, 22)
        p.drawLine(13, 27, 21, 27)
    elif t in ("stok", "stk"):
        # İzometrik koli
        p.drawPolygon(QtGui.QPolygonF([
            QtCore.QPointF(20, 6), QtCore.QPointF(33, 13),
            QtCore.QPointF(33, 27), QtCore.QPointF(20, 34),
            QtCore.QPointF(7, 27), QtCore.QPointF(7, 13),
        ]))
        p.drawLine(20, 20, 33, 13)
        p.drawLine(20, 20, 7, 13)
        p.drawLine(20, 20, 20, 34)
        p.drawLine(QtCore.QPointF(13.5, 9.5), QtCore.QPointF(26.5, 16.5))
    elif t in ("cari", "cri"):
        # Rehber / Fihrist defteri
        p.drawRoundedRect(7, 7, 22, 26, 2, 2)
        p.drawLine(12, 7, 12, 33)
        p.drawRect(16, 13, 9, 6)
        p.drawLine(29, 12, 32, 12)
        p.drawLine(29, 19, 32, 19)
        p.drawLine(29, 26, 32, 26)
    elif t in ("kasa", "ksa"):
        # Çelik kasa
        p.drawRoundedRect(6, 8, 28, 24, 2, 2)
        p.drawRect(10, 12, 20, 16)
        p.drawEllipse(17, 17, 6, 6)
        p.drawLine(15, 15, 25, 25)
        p.drawLine(25, 15, 15, 25)
    elif t in ("banka", "bnk"):
        p.drawPolygon(QtGui.QPolygonF([
            QtCore.QPointF(20, 6), QtCore.QPointF(34, 14), QtCore.QPointF(6, 14),
        ]))
        p.drawLine(10, 15, 10, 28)
        p.drawLine(17, 15, 17, 28)
        p.drawLine(23, 15, 23, 28)
        p.drawLine(30, 15, 30, 28)
        p.drawLine(5, 29, 35, 29)
        p.drawLine(4, 33, 36, 33)
    elif t in ("cek_senet", "cek"):
        p.drawRoundedRect(5, 10, 26, 18, 2, 2)
        p.drawLine(10, 15, 26, 15)
        p.drawLine(10, 20, 22, 20)
        p.drawArc(27, 15, 8, 13, -90 * 16, 180 * 16)
    elif t in ("gider", "gelir_gider", "gdr"):
        # Gider: Belge kutusu + yukarı çıkan ok
        p.drawRoundedRect(6, 16, 28, 16, 2, 2)
        p.drawLine(12, 24, 28, 24)
        p.drawLine(20, 18, 20, 6)
        p.drawLine(15, 11, 20, 6)
        p.drawLine(25, 11, 20, 6)
    elif t in ("gelir", "glr"):
        # Gelir: Belge kutusu + içeri giren ok
        p.drawRoundedRect(6, 16, 28, 16, 2, 2)
        p.drawLine(12, 26, 28, 26)
        p.drawLine(20, 6, 20, 19)
        p.drawLine(15, 14, 20, 19)
        p.drawLine(25, 14, 20, 19)
    elif t in ("ticari_raporlar", "rapor"):
        # Sunum tahtası (dolu ekran)
        p.setBrush(QtGui.QBrush(col))
        p.drawRoundedRect(7, 8, 26, 16, 2, 2)
        p.setBrush(QtCore.Qt.NoBrush)
        p.drawLine(20, 24, 20, 33)
        p.drawLine(20, 27, 13, 34)
        p.drawLine(20, 27, 27, 34)
    elif t in ("e-arsiv", "earsiv", "earsiv_fatura", "earsiv_int", "e-mustahsil", "emustahsil", "mustahsil", "e-irsaliye", "eirsaliye"):
        # Belge + sağ altta belirgin 'e' harfi
        p.drawRoundedRect(6, 7, 20, 25, 2, 2)
        p.drawLine(10, 13, 21, 13)
        p.drawLine(10, 18, 19, 18)
        p.drawLine(10, 23, 16, 23)
        draw_e_badge(21, 18)
    elif t in ("e-fatura", "efatura"):
        # Tırtıklı fatura + 'e' harfi
        p.drawPolyline(QtGui.QPolygonF([
            QtCore.QPointF(6, 31), QtCore.QPointF(6, 8),
            QtCore.QPointF(10, 11), QtCore.QPointF(14, 8),
            QtCore.QPointF(18, 11), QtCore.QPointF(22, 8),
            QtCore.QPointF(26, 11), QtCore.QPointF(26, 18)
        ]))
        p.drawLine(6, 31, 20, 31)
        draw_e_badge(20, 18)
    elif t in ("editor", "dilekce"):
        p.drawRoundedRect(7, 7, 20, 26, 2, 2)
        p.drawLine(11, 13, 22, 13)
        p.drawLine(11, 18, 22, 18)
        p.drawLine(11, 23, 17, 23)
        # Kalem
        p.drawLine(23, 29, 33, 19)
        p.drawLine(25, 31, 35, 21)
    elif t in ("servis",):
        # İngiliz anahtarı (Wrench)
        p.drawArc(20, 6, 13, 13, -45 * 16, 270 * 16)
        p.drawLine(22, 17, 9, 30)
        p.drawLine(25, 20, 12, 33)
        p.drawArc(7, 28, 6, 6, 135 * 16, 180 * 16)
    elif t in ("devir",):
        p.drawEllipse(7, 7, 26, 26)
        p.drawLine(13, 20, 26, 20)
        p.drawLine(21, 15, 26, 20)
        p.drawLine(21, 25, 26, 20)
    elif t in ("ayarlar", "ticari_ayarlar"):
        path = QtGui.QPainterPath()
        for i in range(16):
            angle = i * (2 * math.pi / 16.0)
            r = 12.5 if i % 2 == 0 else 9.2
            px = 20.0 + r * math.cos(angle)
            py = 20.0 + r * math.sin(angle)
            if i == 0:
                path.moveTo(px, py)
            else:
                path.lineTo(px, py)
        path.closeSubpath()
        p.drawPath(path)
        p.drawEllipse(16, 16, 8, 8)
    elif t in ("entegrasyon",):
        # Kıvrık köşeli belge + tik işareti
        p.drawPolygon(QtGui.QPolygonF([
            QtCore.QPointF(8, 6), QtCore.QPointF(24, 6),
            QtCore.QPointF(30, 12), QtCore.QPointF(30, 34),
            QtCore.QPointF(8, 34),
        ]))
        p.drawLine(24, 6, 24, 12)
        p.drawLine(24, 12, 30, 12)
        p.drawLine(14, 21, 18, 25)
        p.drawLine(18, 25, 25, 17)
    elif t in ("finansal", "finansal_servisler"):
        # Bulut + Büyüme grafiği
        p.drawArc(6, 12, 12, 12, 30 * 16, 200 * 16)
        p.drawArc(13, 7, 15, 14, 0 * 16, 180 * 16)
        p.drawArc(22, 12, 12, 12, -50 * 16, 180 * 16)
        p.drawLine(11, 29, 11, 22)
        p.drawLine(17, 29, 17, 19)
        p.drawLine(23, 29, 23, 24)
        p.drawLine(29, 29, 29, 16)
    elif t in ("genel_muhasebe", "muh", "gmh"):
        p.drawRoundedRect(8, 6, 24, 28, 2, 2)
        p.drawLine(12, 12, 28, 12)
        p.drawLine(12, 17, 28, 17)
        p.drawLine(12, 22, 22, 22)
        p.drawLine(12, 27, 26, 27)
    elif t in ("isletme_defteri", "isletme", "isl"):
        p.drawRoundedRect(5, 8, 30, 24, 2, 2)
        p.drawLine(20, 8, 20, 32)
        p.drawLine(9, 14, 16, 14)
        p.drawLine(9, 19, 16, 19)
        p.drawLine(24, 14, 31, 14)
        p.drawLine(24, 19, 31, 19)
    elif t in ("personel_bordro", "bordro", "brd"):
        p.drawEllipse(12, 8, 9, 9)
        p.drawArc(7, 19, 19, 13, 0, 180 * 16)
        p.drawEllipse(23, 11, 7, 7)
        p.drawArc(20, 20, 14, 10, 0, 150 * 16)
    elif t in ("mizan_mali", "mizan", "mzn"):
        p.drawLine(9, 9, 31, 9)
        p.drawLine(20, 7, 20, 31)
        p.drawLine(13, 31, 27, 31)
        p.drawPolygon(QtGui.QPolygonF([QtCore.QPointF(12, 9), QtCore.QPointF(7, 20), QtCore.QPointF(17, 20)]))
        p.drawPolygon(QtGui.QPolygonF([QtCore.QPointF(28, 9), QtCore.QPointF(23, 20), QtCore.QPointF(33, 20)]))
    elif t in ("demirbas", "dmb"):
        p.drawRoundedRect(11, 6, 18, 9, 2, 2)
        p.drawRect(7, 15, 26, 6)
        p.drawLine(10, 21, 10, 32)
        p.drawLine(30, 21, 30, 32)
    elif t in ("kira_entegrasyonu", "kira", "kra"):
        p.drawPolygon(QtGui.QPolygonF([
            QtCore.QPointF(20, 6), QtCore.QPointF(33, 17), QtCore.QPointF(7, 17),
        ]))
        p.drawRect(10, 17, 20, 15)
        p.drawRect(17, 23, 6, 9)
    elif t in ("smm", "serbest_meslek"):
        p.drawRoundedRect(7, 6, 26, 28, 2, 2)
        p.drawLine(11, 12, 29, 12)
        p.drawLine(11, 17, 23, 17)
        font_s = QtGui.QFont("DejaVu Sans", 7, QtGui.QFont.Bold)
        p.setFont(font_s)
        p.drawText(QtCore.QRectF(7, 20, 26, 12), QtCore.Qt.AlignCenter, "SMM")
    elif t in ("gib_ebelge", "ebelge", "express"):
        p.drawPolygon(QtGui.QPolygonF([
            QtCore.QPointF(22, 6), QtCore.QPointF(12, 20),
            QtCore.QPointF(20, 20), QtCore.QPointF(17, 34),
            QtCore.QPointF(29, 18), QtCore.QPointF(21, 18),
        ]))
    elif t in ("sinav_firmasi", "sinav", "snv"):
        p.drawPolygon(QtGui.QPolygonF([
            QtCore.QPointF(20, 8), QtCore.QPointF(35, 15),
            QtCore.QPointF(20, 22), QtCore.QPointF(5, 15),
        ]))
        p.drawArc(11, 18, 18, 11, 0, -180 * 16)
        p.drawLine(33, 15, 33, 27)
    elif t in ("edonusum_sim", "edonusum", "edn"):
        p.drawEllipse(7, 7, 26, 26)
        p.drawLine(7, 20, 33, 20)
        p.drawEllipse(13, 7, 14, 26)
    elif t in ("beyannameler", "beyan", "byn"):
        p.drawRoundedRect(8, 6, 24, 28, 2, 2)
        p.drawEllipse(12, 11, 16, 16)
        font_g = QtGui.QFont("DejaVu Sans", 6, QtGui.QFont.Bold)
        p.setFont(font_g)
        p.drawText(QtCore.QRectF(8, 11, 24, 16), QtCore.Qt.AlignCenter, "GİB")
    else:
        p.drawRoundedRect(8, 6, 24, 28, 2, 2)
        p.drawLine(12, 12, 24, 12)
        p.drawLine(12, 18, 24, 18)
        p.drawLine(12, 24, 20, 24)

    p.end()
    return QtGui.QIcon(pix)


LOGO_TIGER_OVERRIDE_QSS = """
QFrame#TopHeaderBar {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #142B47, stop:1 #1B365D);
    border-bottom: 3px solid #E65100;
}
QTabBar::tab:selected {
    color: #1B365D;
    border-top: 3px solid #E65100;
}
QHeaderView::section, QTableCornerButton::section {
    background-color: #1B365D;
    border-right: 1px solid #2A4B7C;
}
QGroupBox {
    border: 1px solid #8FA8C8;
    color: #1B365D;
}
QGroupBox::title {
    color: #1B365D;
}
QFrame#LogoNavPanel {
    background-color: #F4F6FA;
    border-right: 2px solid #C5D1DE;
}
QTreeWidget#LogoModuleTree {
    background-color: #FFFFFF;
    border: 1px solid #B0C4DE;
    selection-background-color: #E65100;
    selection-color: #FFFFFF;
}
"""

MIKRO_OVERRIDE_QSS = """
QFrame#TopHeaderBar {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #1C262B, stop:1 #263238);
    border-bottom: 3px solid #00838F;
}
QTabBar::tab:selected {
    color: #006064;
    border-top: 3px solid #00838F;
}
QHeaderView::section, QTableCornerButton::section {
    background-color: #263238;
    border-right: 1px solid #37474F;
}
QGroupBox {
    border: 1px solid #80CBC4;
    color: #006064;
}
QGroupBox::title {
    color: #006064;
}
QFrame#MikroCodeBar {
    background-color: #ECEFF1;
    border-bottom: 1px solid #B0BEC5;
}
"""


def get_profile_stylesheet(profil_kodu: str = "KLASIK") -> str:
    """Seçilen ERP arayüz profiline göre QSS stil metnini döndürür."""
    kod = (profil_kodu or "KLASIK").strip().upper()
    if kod == "LOGO_TIGER":
        return APP_STYLESHEET + "\n" + LOGO_TIGER_OVERRIDE_QSS
    if kod == "MIKRO":
        return APP_STYLESHEET + "\n" + MIKRO_OVERRIDE_QSS
    return APP_STYLESHEET


