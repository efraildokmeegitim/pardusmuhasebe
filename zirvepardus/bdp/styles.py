"""GİB BDP Resmi Java Swing / Masaüstü Arayüz Stilleri."""

BDP_STYLE = """
/* GİB BDP Klasik Masaüstü Teması */
QMainWindow, QDialog {
    background-color: #ECE9D8;
    color: #000000;
    font-family: 'DejaVu Sans', 'Liberation Sans', Tahoma, sans-serif;
    font-size: 11px;
}

QMenuBar {
    background-color: #ECE9D8;
    border-bottom: 1px solid #ACA899;
    font-size: 11px;
}
QMenuBar::item {
    background: transparent;
    padding: 4px 10px;
}
QMenuBar::item:selected {
    background-color: #316AC5;
    color: #FFFFFF;
}

QMenu {
    background-color: #FFFFFF;
    border: 1px solid #ACA899;
}
QMenu::item {
    padding: 4px 20px 4px 20px;
}
QMenu::item:selected {
    background-color: #316AC5;
    color: #FFFFFF;
}

QToolBar {
    background-color: #ECE9D8;
    border-bottom: 1px solid #ACA899;
    spacing: 4px;
    padding: 3px;
}

QToolButton {
    background-color: #ECE9D8;
    border: 1px solid transparent;
    border-radius: 2px;
    padding: 4px 8px;
    font-weight: bold;
    color: #003366;
}
QToolButton:hover {
    background-color: #C1D2EE;
    border: 1px solid #316AC5;
}
QToolButton:pressed {
    background-color: #98B4EA;
    border: 1px solid #316AC5;
}

QTabWidget::pane {
    border: 1px solid #919B9C;
    background-color: #FFFFFF;
    top: -1px;
}

QTabBar::tab {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #FBFBFA, stop:1 #ECE9D8);
    border: 1px solid #919B9C;
    border-bottom-color: #919B9C;
    padding: 6px 14px;
    font-weight: bold;
    color: #333333;
    margin-right: 2px;
    border-top-left-radius: 3px;
    border-top-right-radius: 3px;
}
QTabBar::tab:selected {
    background: #FFFFFF;
    border-bottom-color: #FFFFFF;
    color: #003366;
}

QGroupBox {
    font-weight: bold;
    color: #003366;
    border: 1px solid #ACA899;
    border-radius: 4px;
    margin-top: 10px;
    padding-top: 10px;
    background-color: #FAFAFA;
}
QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top left;
    padding: 0 5px;
    background-color: #ECE9D8;
}

QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox {
    background-color: #FFFFFF;
    border: 1px solid #7F9DB9;
    padding: 3px 5px;
    border-radius: 2px;
    selection-background-color: #316AC5;
}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus {
    background-color: #FFFFE0; /* GİB BDP meşhur sarı odak rengi */
    border: 1px solid #003366;
}

QTableWidget {
    background-color: #FFFFFF;
    gridline-color: #D4D0C8;
    border: 1px solid #7F9DB9;
    selection-background-color: #316AC5;
    selection-color: #FFFFFF;
}
QHeaderView::section {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #FFFFFF, stop:1 #D4D0C8);
    border: 1px solid #919B9C;
    padding: 4px;
    font-weight: bold;
    color: #003366;
}

QPushButton {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #FFFFFF, stop:1 #D4D0C8);
    border: 1px solid #7F9DB9;
    padding: 5px 12px;
    border-radius: 3px;
    font-weight: bold;
    color: #003366;
}
QPushButton:hover {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #F0F4FC, stop:1 #B8CFE5);
    border-color: #316AC5;
}
QPushButton:pressed {
    background: #A0B8D0;
    border-color: #003366;
}

QStatusBar {
    background-color: #ECE9D8;
    border-top: 1px solid #ACA899;
    color: #333333;
    font-size: 10px;
}
"""
