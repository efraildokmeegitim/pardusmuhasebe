"""Gerçek Zirve Finansman masaüstü görsel dili: 3D metalik butonlar ve klasik grid stilleri."""

from __future__ import annotations

from typing import Any

from PyQt5 import QtCore, QtGui, QtWidgets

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
QCheckBox, QRadioButton {
    background: transparent;
    color: #111111;
    font-weight: normal;
    spacing: 5px;
}
QCheckBox::indicator {
    width: 13px;
    height: 13px;
    border: 1px solid #666666;
    background-color: #FFFFFF;
}
QCheckBox::indicator:checked {
    background-color: #1E3A8A;
    border: 1px solid #1E3A8A;
}
QRadioButton::indicator {
    width: 13px;
    height: 13px;
    border-radius: 7px;
    border: 1px solid #666666;
    background-color: #FFFFFF;
}
QRadioButton::indicator:checked {
    background-color: #1E3A8A;
    border: 2px solid #FFFFFF;
    outline: 1px solid #1E3A8A;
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
QCheckBox, QRadioButton {
    background: transparent;
    color: #111111;
    font-weight: normal;
    spacing: 5px;
}
QCheckBox::indicator {
    width: 13px;
    height: 13px;
    border: 1px solid #666666;
    background-color: #FFFFFF;
}
QCheckBox::indicator:checked {
    background-color: #1E3A8A;
    border: 1px solid #1E3A8A;
}
QRadioButton::indicator {
    width: 13px;
    height: 13px;
    border-radius: 7px;
    border: 1px solid #666666;
    background-color: #FFFFFF;
}
QRadioButton::indicator:checked {
    background-color: #1E3A8A;
    border: 2px solid #FFFFFF;
    outline: 1px solid #1E3A8A;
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
        "purple": "#6D28D9",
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
    try:
        if isinstance(widget, QtWidgets.QDialog):
            widget.setStyleSheet(ZIRVE_FORM_DIALOG_QSS)
        else:
            widget.setStyleSheet(ZIRVE_CLASSIC_PAGE_CSS)
    except RuntimeError:
        return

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
    """Tüm diyalog ve ana pencerelere büyütme/tam ekran (F11) ve Zirve kısayol tuşu desteği ekler."""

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
        elif etype == QtCore.QEvent.ShortcutOverride and isinstance(event, QtGui.QKeyEvent) and isinstance(
            obj, QtWidgets.QWidget
        ):
            if event.key() == QtCore.Qt.Key_F11:
                win = obj.window()
                if isinstance(win, (QtWidgets.QMainWindow, QtWidgets.QDialog)) and not isinstance(
                    win, self._EXCLUDED_TYPES
                ):
                    event.accept()
                    return True
            token = _event_to_shortcut_token(event)
            if token and not _is_text_edit_conflict(obj, token):
                win = obj.window()
                if (
                    isinstance(win, (QtWidgets.QMainWindow, QtWidgets.QDialog))
                    and win.isVisible()
                    and not isinstance(win, self._EXCLUDED_TYPES)
                ):
                    if _find_zirve_shortcut_target(win, token, obj) is not None:
                        event.accept()
                        return True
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
            token = _event_to_shortcut_token(event)
            if token:
                if _is_text_edit_conflict(obj, token):
                    return super().eventFilter(obj, event)
                win = obj.window() if isinstance(obj, QtWidgets.QWidget) else None
                if isinstance(win, (QtWidgets.QMainWindow, QtWidgets.QDialog)) and win.isVisible() and not isinstance(
                    win, self._EXCLUDED_TYPES
                ):
                    if _dispatch_zirve_shortcut(win, token, obj):
                        return True
        return super().eventFilter(obj, event)


_TR_UPPER = str.maketrans({"i": "İ", "ı": "I", "ş": "Ş", "ğ": "Ğ", "ü": "Ü", "ö": "Ö", "ç": "Ç"})


def _normalize_shortcut_expr(expr: str) -> str | None:
    s = expr.strip().translate(_TR_UPPER).upper()
    if not s:
        return None
    parts = [p.strip() for p in s.split("+") if p.strip()]
    if not parts:
        return None
    mods: list[str] = []
    key = ""
    for p in parts:
        if p in ("CTRL", "CONTROL"):
            if "CTRL" not in mods:
                mods.append("CTRL")
        elif p == "ALT":
            if "ALT" not in mods:
                mods.append("ALT")
        elif p == "SHIFT":
            if "SHIFT" not in mods:
                mods.append("SHIFT")
        else:
            key = p
    if not key:
        return None
    if key in ("DEL", "DELETE"):
        key = "DELETE"
    elif key in ("ESC", "ESCAPE"):
        key = "ESCAPE"
    elif key in ("RET", "RETURN", "ENTER"):
        key = "ENTER"
    elif key in ("INS", "INSERT"):
        key = "INSERT"
    valid_keys = {f"F{i}" for i in range(1, 13)} | {"ESCAPE", "DELETE", "ENTER", "INSERT"}
    if key not in valid_keys:
        if len(key) == 1 and (key.isalnum() or key in ("İ", "Ş", "Ğ", "Ü", "Ö", "Ç")) and mods:
            pass
        else:
            return None
    ordered_mods = [m for m in ("CTRL", "ALT", "SHIFT") if m in mods]
    return "+".join(ordered_mods + [key]) if ordered_mods else key


def _parse_shortcut_from_text(text: str) -> str | None:
    """Zirve buton ve menü metinlerinden kısayol ifadesini çıkarır."""
    import re
    if not text:
        return None
    if "\t" in text:
        tail = text.split("\t")[-1].strip()
        norm = _normalize_shortcut_expr(tail)
        if norm:
            return norm
    for m in re.finditer(r"[\(\[]([^()\[\]]+)[\)\]]", text):
        norm = _normalize_shortcut_expr(m.group(1))
        if norm:
            return norm
    m_end = re.search(
        r"(?:^|\s)((?:(?:CTRL|ALT|SHIFT)\s*\+\s*)*(?:F1[0-2]|F[1-9]|ESC(?:APE)?|DEL(?:ETE)?|CTRL\s*\+\s*DEL(?:ETE)?|[A-ZİİŞĞÜÖÇ]))\s*$",
        text.strip().translate(_TR_UPPER).upper(),
    )
    if m_end:
        return _normalize_shortcut_expr(m_end.group(1))
    return None


def _event_to_shortcut_token(event: QtGui.QKeyEvent) -> str | None:
    k = event.key()
    mods = event.modifiers()
    mod_list: list[str] = []
    if mods & QtCore.Qt.ControlModifier:
        mod_list.append("CTRL")
    if mods & QtCore.Qt.AltModifier:
        mod_list.append("ALT")
    if mods & QtCore.Qt.ShiftModifier:
        mod_list.append("SHIFT")

    key_name: str | None = None
    if QtCore.Qt.Key_F1 <= k <= QtCore.Qt.Key_F12:
        key_name = f"F{k - QtCore.Qt.Key_F1 + 1}"
    elif k == QtCore.Qt.Key_Escape:
        key_name = "ESCAPE"
    elif k == QtCore.Qt.Key_Delete:
        key_name = "DELETE"
    elif k == QtCore.Qt.Key_Insert:
        key_name = "INSERT"
    elif k in (QtCore.Qt.Key_Return, QtCore.Qt.Key_Enter):
        key_name = "ENTER"
    elif mod_list:
        if QtCore.Qt.Key_A <= k <= QtCore.Qt.Key_Z:
            key_name = chr(ord("A") + (k - QtCore.Qt.Key_A))
        elif QtCore.Qt.Key_0 <= k <= QtCore.Qt.Key_9:
            key_name = chr(ord("0") + (k - QtCore.Qt.Key_0))
        elif event.text():
            ch = event.text().strip().translate(_TR_UPPER).upper()
            if len(ch) == 1 and ch.isalnum():
                key_name = ch
    if not key_name:
        return None
    return "+".join(mod_list + [key_name]) if mod_list else key_name


def _is_text_edit_conflict(obj: QtCore.QObject, token: str) -> bool:
    if isinstance(obj, (QtWidgets.QLineEdit, QtWidgets.QTextEdit, QtWidgets.QPlainTextEdit, QtWidgets.QAbstractSpinBox, QtWidgets.QComboBox)):
        if token in ("CTRL+C", "CTRL+V", "CTRL+X", "CTRL+A", "CTRL+Z", "DELETE", "ENTER"):
            return True
    return False


def _resolve_shortcut_root(win: QtWidgets.QWidget) -> QtWidgets.QWidget:
    if isinstance(win, QtWidgets.QMainWindow):
        for attr in ("workspace_tabs", "tabs"):
            tabs = getattr(win, attr, None)
            if isinstance(tabs, QtWidgets.QTabWidget) and tabs.isVisible():
                cur = tabs.currentWidget()
                if cur is not None:
                    return cur
    return win


def _common_ancestor_depth(focus_obj: QtWidgets.QWidget, btn: QtWidgets.QWidget) -> int:
    target_parent = btn.parentWidget()
    if target_parent is None:
        return 9999
    cur: QtWidgets.QWidget | None = focus_obj
    depth = 0
    while cur is not None:
        if cur is target_parent:
            return depth
        cur = cur.parentWidget()
        depth += 1
    return 9999


def _find_zirve_shortcut_target(
    win: QtWidgets.QWidget,
    token: str,
    focus_obj: QtCore.QObject | None = None,
) -> tuple[str, Any] | None:
    search_root = _resolve_shortcut_root(win)
    buttons = [b for b in search_root.findChildren(QtWidgets.QPushButton) if b.isVisible() and b.isEnabled()]

    # Pass 1: Zirve metal/ana butonlar (FunctionKeyBar dışı, focus-aware öncelik)
    pass1: list[QtWidgets.QPushButton] = []
    for b in buttons:
        p = b.parentWidget()
        if p is not None and p.objectName() == "FunctionKeyBar":
            continue
        if _parse_shortcut_from_text(b.text()) == token:
            pass1.append(b)
    if pass1:
        if len(pass1) > 1 and isinstance(focus_obj, QtWidgets.QWidget):
            pass1.sort(key=lambda btn: _common_ancestor_depth(focus_obj, btn))
        return ("btn", pass1[0])

    # Pass 2: FunctionKeyBar butonları
    for b in buttons:
        p = b.parentWidget()
        if p is None or p.objectName() != "FunctionKeyBar":
            continue
        if _parse_shortcut_from_text(b.text()) == token:
            return ("btn", b)

    # Pass 3: Açılır menü aksiyonları (Ctrl+F1..Ctrl+F4, Ctrl+D, Ctrl+N vb.)
    for b in buttons:
        m = b.menu()
        if m is None:
            continue
        for act in m.actions():
            if act.isEnabled() and _parse_shortcut_from_text(act.text()) == token:
                return ("act", act)
    return None


def _dispatch_zirve_shortcut(
    win: QtWidgets.QWidget,
    token: str,
    focus_obj: QtCore.QObject | None = None,
) -> bool:
    target = _find_zirve_shortcut_target(win, token, focus_obj)
    if target is None:
        return False
    kind, obj = target
    if kind == "btn":
        if obj.menu() is not None:
            def _open_menu(btn: QtWidgets.QPushButton = obj) -> None:
                try:
                    if btn.isVisible() and btn.isEnabled() and btn.menu() is not None:
                        if QtWidgets.QApplication.platformName() == "offscreen":
                            btn.menu().popup(btn.mapToGlobal(QtCore.QPoint(0, btn.height())))
                        else:
                            btn.showMenu()
                except RuntimeError:
                    pass

            QtCore.QTimer.singleShot(0, _open_menu)
        else:
            obj.click()
        return True
    if kind == "act":
        obj.trigger()
        return True
    return False


def trigger_zirve_shortcut(widget: QtWidgets.QWidget, key_seq: str) -> bool:
    """Verilen pencere/modülde Zirve kısayolunu programatik olarak tetikler."""
    token = _normalize_shortcut_expr(key_seq)
    if not token:
        return False
    win = widget.window() if isinstance(widget, QtWidgets.QWidget) else widget
    focus_obj = QtWidgets.QApplication.focusWidget()
    return _dispatch_zirve_shortcut(win, token, focus_obj)


def install_window_maximize_support(app: QtWidgets.QApplication) -> WindowMaximizeEventFilter:
    """Uygulama genelinde pencerelerin büyütülebilmesini ve F11 tam ekran geçişini etkinleştirir."""
    existing = getattr(app, "_zirve_max_filter", None)
    if isinstance(existing, WindowMaximizeEventFilter):
        return existing
    flt = WindowMaximizeEventFilter(app)
    app.installEventFilter(flt)
    app._zirve_max_filter = flt
    return flt

