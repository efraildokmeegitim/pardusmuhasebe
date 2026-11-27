"""Logo Tiger 3 Enterprise ve Mikro Jump/Fly v17 için profesyonel ERP UX bileşenleri:

- `ErpFunctionKeyBar`: Ekran altında tıklanabilir canlı fonksiyon tuşu şeridi (`Ins`, `F2`, `F4`, `F5`, `F8`, `Ctrl+E`, `Esc`).
- `export_table_to_csv`: QTableWidget içeriğini Türkçe Excel uyumlu UTF-8 BOM + noktalı virgül (;) CSV olarak dışa aktarır.
"""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Callable

from PyQt5 import QtCore, QtWidgets

from zirvepardus.ui.erp_forms.pickers import _theme_colors


def export_table_to_csv(
    table: QtWidgets.QTableWidget,
    default_name: str = "rapor",
    parent: QtWidgets.QWidget | None = None,
    file_path: str | None = None,
) -> str | None:
    """Tabloyu UTF-8 BOM ve ';' ayırıcıyla CSV (Excel uyumlu) dosyasına aktarır."""
    target = file_path
    if not target:
        safe = "".join(ch if ch.isalnum() or ch in ("_", "-") else "_" for ch in default_name).strip("_") or "rapor"
        selected, _ = QtWidgets.QFileDialog.getSaveFileName(
            parent,
            "Excel / CSV Olarak Dışa Aktar",
            f"{safe}.csv",
            "CSV / Excel Dosyası (*.csv);;Tüm Dosyalar (*)",
        )
        if not selected:
            return None
        target = selected if selected.lower().endswith(".csv") else f"{selected}.csv"

    out_path = Path(target)
    headers: list[str] = []
    for col in range(table.columnCount()):
        hi = table.horizontalHeaderItem(col)
        headers.append(hi.text() if hi else f"Sutun_{col + 1}")

    with out_path.open("w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.writer(fh, delimiter=";")
        writer.writerow(headers)
        for row in range(table.rowCount()):
            vals: list[str] = []
            for col in range(table.columnCount()):
                it = table.item(row, col)
                vals.append(it.text() if it else "")
            writer.writerow(vals)

    return str(out_path)


class ErpFunctionKeyBar(QtWidgets.QFrame):
    """Piyasadaki Logo Tiger 3 ve Mikro Jump ekranlarının altındaki canlı fonksiyon tuşu şeridi."""

    def __init__(
        self,
        profil: str,
        keys: list[tuple[str, str, Callable[[], None]]],
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        hdr_bg, acc_col, _, _ = _theme_colors(profil)
        is_mikro = profil == "MIKRO"
        bar_bg = "#1E2932" if is_mikro else "#152B49"
        btn_bg = "#2B3A45" if is_mikro else "#20406B"

        self.setStyleSheet(
            f"QFrame {{ background: {bar_bg}; border-top: 2px solid {acc_col}; }}"
        )
        hl = QtWidgets.QHBoxLayout(self)
        hl.setContentsMargins(10, 4, 10, 4)
        hl.setSpacing(6)

        self.buttons: dict[str, QtWidgets.QPushButton] = {}
        for key_txt, label_txt, cb in keys:
            btn = QtWidgets.QPushButton(f"[{key_txt}] {label_txt}")
            btn.setCursor(QtCore.Qt.PointingHandCursor)
            btn.setStyleSheet(
                f"QPushButton {{ background: {btn_bg}; color: #F8FAFC; border: 1px solid #475569; "
                "border-radius: 3px; padding: 3px 9px; font-size: 10.5px; font-weight: bold; } "
                f"QPushButton:hover {{ background: {acc_col}; border-color: #FFFFFF; color: #FFFFFF; }}"
            )
            btn.clicked.connect(lambda _chk=False, fn=cb: fn())
            hl.addWidget(btn)
            self.buttons[key_txt] = btn

        hl.addStretch(1)
        lbl_mode = QtWidgets.QLabel(
            "MİKRO JUMP / FLY v17 • CTRL+E Excel/CSV" if is_mikro else "LOGO TIGER 3 ENTERPRISE • CTRL+E Excel/CSV"
        )
        lbl_mode.setStyleSheet("color: #CBD5E1; font-size: 10px; font-weight: bold; background: transparent; border: none;")
        hl.addWidget(lbl_mode)
