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
    padding: 4px 14px;
    margin-right: 2px;
    font-weight: normal;
    font-size: 11px;
}
QTabBar::tab:selected {
    background-color: #B4C7E7;
    color: #000080;
    border-bottom-color: #F0F0F0;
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
    primary_blue: bool = False,
) -> QtWidgets.QPushButton:
    """Gerçek Zirve Finansman 3D gümüş-gri (veya mavi-gümüş) metalik gradyan buton."""
    btn = QtWidgets.QPushButton(text)
    btn.setCursor(QtCore.Qt.PointingHandCursor)
    btn.setMinimumHeight(min_h)
    if primary_blue:
        grad = "stop:0 #F3F8FF, stop:0.48 #D5E5FA, stop:0.52 #B8D2F5, stop:1 #8FB6EB"
        border = "#4B73B1"
    else:
        grad = "stop:0 #FAFAFA, stop:0.48 #E4E4E4, stop:0.52 #D0D0D0, stop:1 #9A9A9A"
        border = "#7A7A7A"
    btn.setStyleSheet(
        f"QPushButton {{ "
        f"background: qlineargradient(x1:0, y1:0, x2:0, y2:1, {grad}); "
        f"border: 1px solid {border}; border-radius: 2px; padding: 3px 10px; "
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


ZIRVE_FORM_DIALOG_QSS = """
QDialog {
    background-color: #F0F0F0;
    color: #111111;
    font-family: "Tahoma", "DejaVu Sans", sans-serif;
    font-size: 11px;
}
QWidget {
    font-family: "Tahoma", "DejaVu Sans", sans-serif;
    font-size: 11px;
}
QLineEdit, QComboBox, QDateEdit, QTimeEdit, QDoubleSpinBox, QSpinBox, QTextEdit {
    background-color: #FFFFFF;
    color: #111111;
    border: 1px solid #A8A8A8;
    border-radius: 1px;
    padding: 2px 5px;
    min-height: 20px;
}
QLineEdit:focus, QComboBox:focus, QDateEdit:focus, QTimeEdit:focus, QDoubleSpinBox:focus, QSpinBox:focus {
    border: 1px solid #1E40AF;
    background-color: #FFFFF0;
}
QGroupBox {
    background-color: #F0F0F0;
    border: 1px solid #BDBDBD;
    margin-top: 8px;
    padding-top: 8px;
    font-weight: bold;
    color: #8B0000;
}
QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top center;
    padding: 0 6px;
    background-color: #F0F0F0;
    color: #8B0000;
}
QTabWidget::pane {
    border: 1px solid #C0C0C0;
    background-color: #F0F0F0;
}
QTabBar::tab {
    background-color: #E2E2E2;
    color: #111111;
    border: 1px solid #A8A8A8;
    padding: 4px 14px;
    margin-right: 1px;
    font-size: 11px;
    font-weight: normal;
}
QTabBar::tab:selected {
    background-color: #B4C7E7;
    color: #000080;
    border-bottom-color: #F0F0F0;
    font-weight: normal;
}
"""


def zirve_hline() -> QtWidgets.QFrame:
    """Gerçek Zirve iç formlarındaki klasik 1px yatay ayırıcı çizgi."""
    line = QtWidgets.QFrame()
    line.setFrameShape(QtWidgets.QFrame.HLine)
    line.setFrameShadow(QtWidgets.QFrame.Sunken)
    line.setStyleSheet("color: #BDBDBD; max-height: 2px; margin: 2px 0;")
    return line


def zirve_form_title(text: str) -> QtWidgets.QLabel:
    """Ortalanmış klasik Zirve bordo iç form başlığı."""
    lbl = QtWidgets.QLabel(text)
    lbl.setAlignment(QtCore.Qt.AlignCenter)
    lbl.setStyleSheet("font-size: 13pt; font-weight: bold; color: #8B0000; background: transparent;")
    return lbl


def zirve_field_label(text: str, tone: str = "black") -> QtWidgets.QLabel:
    """Klasik Zirve iç form alan etiketi (black / blue / maroon / red)."""
    colors = {
        "black": "#111111",
        "blue": "#000080",
        "maroon": "#8B0000",
        "red": "#CC0000",
    }
    lbl = QtWidgets.QLabel(text)
    lbl.setAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
    lbl.setStyleSheet(
        f"color: {colors.get(tone, '#111111')}; font-weight: bold; font-size: 11px; background: transparent;"
    )
    return lbl


def zirve_form_bottom_bar(
    save_text: str = "Kaydet / Çık (F2)",
    save_new_text: str = "Kaydet / Yeni Fiş (F6)",
    close_text: str = "Kapat (Esc)",
) -> tuple[QtWidgets.QHBoxLayout, QtWidgets.QPushButton, QtWidgets.QPushButton, QtWidgets.QPushButton]:
    """Gerçek Zirve iç formlarındaki 3 eşit genişlikte metalik alt işlem çubuğu."""
    row = QtWidgets.QHBoxLayout()
    row.setContentsMargins(24, 6, 24, 2)
    row.setSpacing(28)
    btn_save = zirve_metal_btn(save_text, text_color="#111111", min_h=27)
    btn_save_new = zirve_metal_btn(save_new_text, text_color="#111111", min_h=27)
    btn_close = zirve_metal_btn(close_text, text_color="#8B0000", min_h=27)
    row.addWidget(btn_save, 1)
    row.addWidget(btn_save_new, 1)
    row.addWidget(btn_close, 1)
    return row, btn_save, btn_save_new, btn_close


def apply_zirve_classic_to_widget(
    widget: QtWidgets.QWidget,
    primary_table: QtWidgets.QTableWidget | None = None,
    silver_tables: list[QtWidgets.QTableWidget] | None = None,
) -> None:
    """Bir modül sayfasına veya diyaloga gerçek Zirve Finansman klasik stilini uygular."""
    if isinstance(widget, QtWidgets.QDialog):
        widget.setStyleSheet(ZIRVE_FORM_DIALOG_QSS)
    else:
        widget.setStyleSheet(ZIRVE_CLASSIC_PAGE_CSS)

    if primary_table is not None:
        primary_table.setStyleSheet(ZIRVE_BLUE_GRID_CSS)

    if silver_tables is not None:
        for tbl in silver_tables:
            tbl.setStyleSheet(ZIRVE_SILVER_GRID_CSS)
    else:
        for tbl in widget.findChildren(QtWidgets.QTableWidget):
            if tbl is not primary_table:
                tbl.setStyleSheet(ZIRVE_SILVER_GRID_CSS)

    for tw in widget.findChildren(QtWidgets.QTabWidget):
        tw.setUsesScrollButtons(False)
        tw.tabBar().setExpanding(False)


class WindowMaximizeEventFilter(QtCore.QObject):
    """Tüm diyalog ve ana pencerelere büyütme/tam ekran (F11) desteği ekler."""

    _EXCLUDED_TYPES = (
        QtWidgets.QMessageBox,
        QtWidgets.QInputDialog,
        QtWidgets.QFileDialog,
        QtWidgets.QColorDialog,
        QtWidgets.QFontDialog,
        QtWidgets.QProgressDialog,
    )

    def eventFilter(self, obj: QtCore.QObject, event: QtCore.QEvent) -> bool:
        etype = event.type()
        if etype == QtCore.QEvent.Polish and isinstance(obj, (QtWidgets.QDialog, QtWidgets.QMainWindow)):
            if not isinstance(obj, self._EXCLUDED_TYPES):
                if (obj.maximumWidth() < 16777215 or obj.maximumHeight() < 16777215) and not getattr(
                    obj, "_keep_fixed_size", False
                ):
                    obj.setMaximumSize(16777215, 16777215)
                if not obj.isVisible():
                    cur_flags = obj.windowFlags()
                    new_flags = (
                        cur_flags
                        | QtCore.Qt.WindowMinimizeButtonHint
                        | QtCore.Qt.WindowMaximizeButtonHint
                        | QtCore.Qt.WindowCloseButtonHint
                    ) & ~QtCore.Qt.WindowContextHelpButtonHint
                    if isinstance(obj, QtWidgets.QDialog):
                        new_flags |= QtCore.Qt.Window
                        obj.setSizeGripEnabled(True)
                    if new_flags != cur_flags:
                        obj.setWindowFlags(new_flags)
        elif etype == QtCore.QEvent.KeyPress and isinstance(event, QtGui.QKeyEvent):
            if event.key() == QtCore.Qt.Key_F11:
                win = obj.window() if isinstance(obj, QtWidgets.QWidget) else None
                if isinstance(win, (QtWidgets.QMainWindow, QtWidgets.QDialog)) and not isinstance(
                    win, self._EXCLUDED_TYPES
                ):
                    if win.isFullScreen():
                        win.showNormal()
                    else:
                        win.showFullScreen()
                    return True
        return super().eventFilter(obj, event)


def install_window_maximize_support(app: QtWidgets.QApplication) -> WindowMaximizeEventFilter:
    """Uygulama genelinde pencerelerin büyütülebilmesini ve F11 tam ekran geçişini etkinleştirir."""
    existing = getattr(app, "_zirve_max_filter", None)
    if isinstance(existing, WindowMaximizeEventFilter):
        return existing
    flt = WindowMaximizeEventFilter(app)
    app.installEventFilter(flt)
    app._zirve_max_filter = flt
    return flt

