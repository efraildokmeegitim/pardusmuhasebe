"""Gerçek Zirve Finansman masaüstü görsel dili: 3D metalik butonlar ve klasik grid stilleri."""

from __future__ import annotations

from PyQt5 import QtCore, QtWidgets

ZIRVE_CLASSIC_PAGE_CSS = """
QWidget {
    background-color: #F0F0F0;
    color: #111111;
    font-family: "Tahoma", "DejaVu Sans", sans-serif;
    font-size: 11px;
}
QLineEdit, QComboBox, QDateEdit, QDoubleSpinBox, QSpinBox {
    background-color: #FFFFFF;
    color: #111111;
    border: 1px solid #8E8E8E;
    border-radius: 1px;
    padding: 2px 5px;
    min-height: 20px;
}
QLineEdit:focus, QComboBox:focus, QDateEdit:focus {
    border: 1px solid #2B547E;
    background-color: #FFFFF0;
}
QCheckBox {
    background: transparent;
    color: #111111;
    font-weight: normal;
}
QTabWidget::pane {
    border: 1px solid #8E8E8E;
    background-color: #F0F0F0;
}
QTabBar::tab {
    background-color: #E2E2E2;
    color: #111111;
    border: 1px solid #8E8E8E;
    padding: 4px 12px;
    margin-right: 2px;
    font-weight: bold;
    font-size: 11px;
}
QTabBar::tab:selected {
    background-color: #FFFFFF;
    border-bottom-color: #FFFFFF;
}
"""

ZIRVE_BLUE_GRID_CSS = """
QTableWidget {
    background-color: #FFFFEC;
    alternate-background-color: #EAF3FA;
    border: 1px solid #8E8E8E;
    gridline-color: #C8D2DC;
    font-size: 11px;
    color: #111111;
    selection-background-color: #FADAC1;
    selection-color: #000000;
}
QTableWidget::item:selected {
    background-color: #FADAC1;
    color: #000000;
    font-weight: bold;
}
QHeaderView::section {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #3C6A99, stop:1 #2B547E);
    color: #FFFFFF;
    font-weight: bold;
    padding: 4px 6px;
    border: 1px solid #1E3E5F;
    font-size: 11px;
}
"""

ZIRVE_SILVER_GRID_CSS = """
QTableWidget {
    background-color: #FFFFFF;
    alternate-background-color: #F7FAFC;
    border: 1px solid #8E8E8E;
    gridline-color: #D4D4D4;
    font-size: 11px;
    color: #111111;
    selection-background-color: #C6D8EC;
    selection-color: #000000;
}
QTableWidget::item:selected {
    background-color: #C6D8EC;
    color: #000000;
    font-weight: bold;
}
QHeaderView::section {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #F5F5F5, stop:1 #DCDCDC);
    color: #111111;
    font-weight: bold;
    padding: 4px 6px;
    border: 1px solid #9A9A9A;
    font-size: 11px;
}
"""


def zirve_metal_btn(
    text: str,
    text_color: str = "#111111",
    min_h: int = 25,
) -> QtWidgets.QPushButton:
    """Gerçek Zirve Finansman 3D gümüş-gri metalik gradyan buton."""
    btn = QtWidgets.QPushButton(text)
    btn.setCursor(QtCore.Qt.PointingHandCursor)
    btn.setMinimumHeight(min_h)
    btn.setStyleSheet(
        f"QPushButton {{ "
        f"background: qlineargradient(x1:0, y1:0, x2:0, y2:1, "
        f"stop:0 #FAFAFA, stop:0.48 #E4E4E4, stop:0.52 #D0D0D0, stop:1 #9A9A9A); "
        f"border: 1px solid #7A7A7A; border-radius: 2px; padding: 3px 10px; "
        f"font-weight: bold; font-size: 11px; color: {text_color}; }}"
        f"QPushButton:hover {{ "
        f"background: qlineargradient(x1:0, y1:0, x2:0, y2:1, "
        f"stop:0 #FFFFFF, stop:0.48 #EEF3F8, stop:0.52 #DCE6F2, stop:1 #B0C4DE); "
        f"border-color: #2B547E; }}"
        f"QPushButton:pressed {{ "
        f"background: qlineargradient(x1:0, y1:0, x2:0, y2:1, "
        f"stop:0 #B8B8B8, stop:1 #E8E8E8); }}"
    )
    return btn
