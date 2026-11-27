"""Logo Tiger 3 Enterprise ve Mikro Jump/Fly v17 için profesyonel ERP UX bileşenleri:

- `ErpFunctionKeyBar`: Ekran altında tıklanabilir canlı fonksiyon tuşu şeridi (`Ins`, `F2`, `F4`, `F5`, `F8`, `Ctrl+E`, `Esc`).
- `export_table_to_csv`: QTableWidget içeriğini Türkçe Excel uyumlu UTF-8 BOM + noktalı virgül (;) CSV olarak dışa aktarır.
"""

from __future__ import annotations

import csv
from datetime import datetime
import html as _html
from pathlib import Path
from typing import Any, Callable

from PyQt5 import QtCore, QtGui, QtPrintSupport, QtWidgets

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


def build_table_print_html(
    table: QtWidgets.QTableWidget,
    title: str,
    firma_info: dict[str, Any] | None = None,
    profil: str = "LOGO_TIGER",
    summary_text: str = "",
) -> str:
    """QTableWidget verisinden kurumsal ERP baskı / PDF HTML belgesi üretir."""
    hdr_bg, acc_col, _, light_bg = _theme_colors(profil)
    f = firma_info or {}
    unvan = _html.escape(str(f.get("unvan") or "ZİRVE PARDUS ERP"))
    vkn = _html.escape(str(f.get("vergi_no") or f.get("tc_kimlik_no") or "-"))
    yil = _html.escape(str(f.get("donem_yili") or datetime.now().year))
    rapor_baslik = _html.escape(title)
    tarih_str = datetime.now().strftime("%d.%m.%Y %H:%M")

    ths: list[str] = []
    for c in range(table.columnCount()):
        hi = table.horizontalHeaderItem(c)
        ths.append(f"<th>{_html.escape(hi.text() if hi else f'Sütun {c + 1}')}</th>")

    trs: list[str] = []
    for r in range(table.rowCount()):
        tds: list[str] = []
        bg = light_bg if r % 2 == 1 else "#FFFFFF"
        for c in range(table.columnCount()):
            it = table.item(r, c)
            txt = _html.escape(it.text() if it else "")
            align = "right" if it and (int(it.textAlignment()) & int(QtCore.Qt.AlignRight)) else "left"
            bold = "font-weight:bold;" if it and it.font().bold() else ""
            tds.append(f'<td style="text-align:{align};{bold}">{txt}</td>')
        trs.append(f'<tr style="background:{bg};">{"".join(tds)}</tr>')

    ozet_html = (
        f'<div style="margin-top:10px;padding:7px 10px;background:{light_bg};'
        f'border-left:4px solid {acc_col};font-weight:bold;color:{hdr_bg};font-size:10pt;">'
        f"{_html.escape(summary_text)}</div>"
        if summary_text
        else ""
    )

    return f"""
    <html><head><meta charset="utf-8" />
    <style>
      body {{ font-family: 'DejaVu Sans', sans-serif; font-size: 9pt; color: #0F172A; }}
      .hdr {{ border-bottom: 3px solid {acc_col}; padding-bottom: 6px; margin-bottom: 10px; }}
      .ttl {{ font-size: 13pt; font-weight: bold; color: {hdr_bg}; }}
      .meta {{ font-size: 8.5pt; color: #475569; margin-top: 2px; }}
      table {{ width: 100%; border-collapse: collapse; margin-top: 6px; }}
      th {{ background: {hdr_bg}; color: #FFFFFF; padding: 5px 6px; font-size: 8.5pt; border: 1px solid #334155; text-align: left; }}
      td {{ padding: 4px 6px; border: 1px solid #CBD5E1; font-size: 8.5pt; }}
    </style></head><body>
      <div class="hdr">
        <div class="ttl">{unvan} — {rapor_baslik}</div>
        <div class="meta">VKN/TCKN: {vkn} &nbsp;|&nbsp; Mali Dönem: {yil} &nbsp;|&nbsp; Rapor Tarihi: {tarih_str}</div>
      </div>
      <table>
        <thead><tr>{"".join(ths)}</tr></thead>
        <tbody>{"".join(trs)}</tbody>
      </table>
      {ozet_html}
    </body></html>
    """


def _make_erp_printer(table: QtWidgets.QTableWidget, pdf_path: str | None = None) -> QtPrintSupport.QPrinter:
    printer = QtPrintSupport.QPrinter(QtPrintSupport.QPrinter.HighResolution)
    printer.setPageSize(QtPrintSupport.QPrinter.A4)
    if table.columnCount() >= 6:
        printer.setOrientation(QtPrintSupport.QPrinter.Landscape)
    else:
        printer.setOrientation(QtPrintSupport.QPrinter.Portrait)
    if pdf_path:
        printer.setOutputFormat(QtPrintSupport.QPrinter.PdfFormat)
        printer.setOutputFileName(pdf_path)
    return printer


def export_table_to_pdf(
    table: QtWidgets.QTableWidget,
    title: str,
    default_name: str = "rapor",
    firma_info: dict[str, Any] | None = None,
    profil: str = "LOGO_TIGER",
    summary_text: str = "",
    parent: QtWidgets.QWidget | None = None,
    file_path: str | None = None,
) -> str | None:
    """Tablo içeriğini kurumsal firma başlığıyla PDF dosyasına yazar."""
    target = file_path
    if not target:
        safe = "".join(ch if ch.isalnum() or ch in ("_", "-") else "_" for ch in default_name).strip("_") or "rapor"
        selected, _ = QtWidgets.QFileDialog.getSaveFileName(
            parent,
            "PDF Rapor Olarak Kaydet",
            f"{safe}.pdf",
            "PDF Dosyası (*.pdf);;Tüm Dosyalar (*)",
        )
        if not selected:
            return None
        target = selected if selected.lower().endswith(".pdf") else f"{selected}.pdf"

    out_path = Path(target)
    html_text = build_table_print_html(table, title, firma_info=firma_info, profil=profil, summary_text=summary_text)
    printer = _make_erp_printer(table, str(out_path))
    doc = QtGui.QTextDocument()
    doc.setHtml(html_text)
    doc.print_(printer)
    return str(out_path)


def preview_table_print(
    table: QtWidgets.QTableWidget,
    title: str,
    firma_info: dict[str, Any] | None = None,
    profil: str = "LOGO_TIGER",
    summary_text: str = "",
    parent: QtWidgets.QWidget | None = None,
) -> None:
    """Kurumsal baskı önizleme penceresini açar."""
    html_text = build_table_print_html(table, title, firma_info=firma_info, profil=profil, summary_text=summary_text)
    printer = _make_erp_printer(table)
    dlg = QtPrintSupport.QPrintPreviewDialog(printer, parent)
    dlg.setWindowTitle(f"Baskı Önizleme — {title}")
    dlg.resize(980, 680)

    def _paint(p: QtPrintSupport.QPrinter) -> None:
        doc = QtGui.QTextDocument()
        doc.setHtml(html_text)
        doc.print_(p)

    dlg.paintRequested.connect(_paint)
    dlg.exec_()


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


class ErpFirmaBilgileriWidget(QtWidgets.QWidget):
    """Logo Tiger 3 ve Mikro Jump (501100) için Zirve'den bağımsız Firma Tanıtım Kartı ekranı."""

    veri_degisti = QtCore.pyqtSignal()

    def __init__(
        self,
        repo: object,
        firma_id: int,
        close_cb: Callable[[], None],
        profil: str = "LOGO_TIGER",
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        from PyQt5 import QtGui
        from zirvepardus.ui.erp_forms.irsaliye_cek_modules import _erp_browser_banner, _erp_btn

        self.repo = repo
        self.firma_id = firma_id
        self.close_cb = close_cb
        self.profil = profil
        is_mikro = profil == "MIKRO"
        hdr_bg, acc_col, _, light_bg = _theme_colors(profil)

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(8)
        root.addWidget(_erp_browser_banner(profil, "501100", "Firma Tanıtım Kartı ve Dönem Parametreleri"))

        self.tabs = QtWidgets.QTabWidget()
        self.tabs.setStyleSheet(
            "QTabBar::tab { background: #E2E8F0; color: #1E293B; padding: 7px 18px; "
            "font-weight: bold; font-size: 11px; min-width: 145px; } "
            f"QTabBar::tab:selected {{ background: #FFFFFF; color: {hdr_bg}; border-top: 3px solid {acc_col}; }}"
        )

        # Sekme 1: Genel & Vergi
        t1 = QtWidgets.QWidget()
        f1 = QtWidgets.QFormLayout(t1)
        f1.setContentsMargins(16, 14, 16, 14)
        f1.setSpacing(10)
        self.txt_kisa_kod = QtWidgets.QLineEdit()
        self.txt_unvan = QtWidgets.QLineEdit()
        self.spn_yil = QtWidgets.QSpinBox()
        self.spn_yil.setRange(2000, 2100)
        self.cmb_defter = QtWidgets.QComboBox()
        for t in ("BILANCO", "ISLETME", "SERBEST"):
            self.cmb_defter.addItem(t, t)
        self.txt_vd = QtWidgets.QLineEdit()
        self.txt_vkn = QtWidgets.QLineEdit()
        self.txt_tckn = QtWidgets.QLineEdit()
        self.txt_mersis = QtWidgets.QLineEdit()
        self.txt_sgk = QtWidgets.QLineEdit()

        f1.addRow("Firma Kısa Kodu:", self.txt_kisa_kod)
        f1.addRow("Ticari Ünvanı:", self.txt_unvan)
        f1.addRow("Mali Yıl (Dönem):", self.spn_yil)
        f1.addRow("Defter Türü:", self.cmb_defter)
        f1.addRow("Vergi Dairesi:", self.txt_vd)
        f1.addRow("Vergi Numarası (VKN):", self.txt_vkn)
        f1.addRow("T.C. Kimlik No:", self.txt_tckn)
        f1.addRow("MERSİS No:", self.txt_mersis)
        f1.addRow("SGK İşyeri Sicil No:", self.txt_sgk)
        self.tabs.addTab(t1, "Genel ve Vergi")

        # Sekme 2: İletişim & Adres
        t2 = QtWidgets.QWidget()
        f2 = QtWidgets.QFormLayout(t2)
        f2.setContentsMargins(16, 14, 16, 14)
        f2.setSpacing(10)
        self.txt_adres = QtWidgets.QLineEdit()
        self.txt_il = QtWidgets.QLineEdit()
        self.txt_ilce = QtWidgets.QLineEdit()
        self.txt_tel = QtWidgets.QLineEdit()
        self.txt_eposta = QtWidgets.QLineEdit()
        self.txt_web = QtWidgets.QLineEdit()
        self.txt_kep = QtWidgets.QLineEdit()

        f2.addRow("Adres:", self.txt_adres)
        f2.addRow("İl:", self.txt_il)
        f2.addRow("İlçe:", self.txt_ilce)
        f2.addRow("Telefon:", self.txt_tel)
        f2.addRow("E-posta:", self.txt_eposta)
        f2.addRow("Web Sitesi:", self.txt_web)
        f2.addRow("KEP Adresi:", self.txt_kep)
        self.tabs.addTab(t2, "İletişim ve Adres")

        # Sekme 3: e-Devlet & SMMM
        t3 = QtWidgets.QWidget()
        f3 = QtWidgets.QFormLayout(t3)
        f3.setContentsMargins(16, 14, 16, 14)
        f3.setSpacing(10)
        self.txt_yetkili = QtWidgets.QLineEdit()
        self.txt_smmm_ad = QtWidgets.QLineEdit()
        self.txt_smmm_sicil = QtWidgets.QLineEdit()
        self.txt_efat_onek = QtWidgets.QLineEdit()
        self.txt_earsiv_onek = QtWidgets.QLineEdit()
        self.txt_ent = QtWidgets.QLineEdit()

        f3.addRow("Şirket Yetkilisi:", self.txt_yetkili)
        f3.addRow("SMMM Ad Soyad:", self.txt_smmm_ad)
        f3.addRow("SMMM Oda Sicil No:", self.txt_smmm_sicil)
        f3.addRow("e-Fatura Seri Öneki:", self.txt_efat_onek)
        f3.addRow("e-Arşiv Seri Öneki:", self.txt_earsiv_onek)
        f3.addRow("Özel Entegratör:", self.txt_ent)
        self.tabs.addTab(t3, "e-Devlet ve SMMM")

        root.addWidget(self.tabs, 1)

        self.lbl_info = QtWidgets.QLabel("Firma parametreleri ortak SQLite veritabanına anında kaydedilir.")
        self.lbl_info.setStyleSheet(
            f"background: {light_bg}; border: 1px solid #CBD5E1; border-left: 4px solid {acc_col}; "
            f"padding: 6px 12px; font-weight: bold; font-size: 11px; color: {hdr_bg};"
        )
        root.addWidget(self.lbl_info)

        act = QtWidgets.QHBoxLayout()
        act.addStretch(1)
        btn_save = _erp_btn("Alt+S • Sakla" if is_mikro else "Kaydet [F2]", profil, accent=True)
        btn_reload = _erp_btn("Yenile [F5]", profil)
        btn_close = _erp_btn("ESC • Çıkış" if is_mikro else "Kapat [Esc]", profil)
        btn_save.clicked.connect(self._on_save)
        btn_reload.clicked.connect(self.refresh_all)
        btn_close.clicked.connect(self.close_cb)
        act.addWidget(btn_save)
        act.addWidget(btn_reload)
        act.addWidget(btn_close)
        root.addLayout(act)

        for seq in ("F2", "Alt+S"):
            QtWidgets.QShortcut(QtGui.QKeySequence(seq), self, self._on_save)
        self.refresh_all()

    def refresh_all(self) -> None:
        f = self.repo.get_firma(self.firma_id) or {}
        self.txt_kisa_kod.setText(str(f.get("kisa_kod") or ""))
        self.txt_unvan.setText(str(f.get("unvan") or ""))
        self.spn_yil.setValue(int(f.get("donem_yili") or 2026))
        idx = self.cmb_defter.findData(str(f.get("defter_turu") or "BILANCO"))
        if idx >= 0:
            self.cmb_defter.setCurrentIndex(idx)
        self.txt_vd.setText(str(f.get("vergi_dairesi") or ""))
        self.txt_vkn.setText(str(f.get("vergi_no") or ""))
        self.txt_tckn.setText(str(f.get("tc_kimlik_no") or ""))
        self.txt_mersis.setText(str(f.get("mersis_no") or ""))
        self.txt_sgk.setText(str(f.get("sgk_sicil_no") or ""))

        self.txt_adres.setText(str(f.get("adres") or ""))
        self.txt_il.setText(str(f.get("il") or ""))
        self.txt_ilce.setText(str(f.get("ilce") or ""))
        self.txt_tel.setText(str(f.get("telefon") or ""))
        self.txt_eposta.setText(str(f.get("eposta") or ""))
        self.txt_web.setText(str(f.get("web_sitesi") or ""))
        self.txt_kep.setText(str(f.get("kep_adresi") or ""))

        self.txt_yetkili.setText(str(f.get("yetkili_ad_soyad") or ""))
        self.txt_smmm_ad.setText(str(f.get("smmm_ad_soyad") or ""))
        self.txt_smmm_sicil.setText(str(f.get("smmm_oda_sicil_no") or ""))
        self.txt_efat_onek.setText(str(f.get("efatura_onek") or ""))
        self.txt_earsiv_onek.setText(str(f.get("earsiv_onek") or ""))
        self.txt_ent.setText(str(f.get("ozel_entegrator") or ""))

    def _on_save(self) -> None:
        data = dict(self.repo.get_firma(self.firma_id) or {})
        data.update(
            {
                "kisa_kod": self.txt_kisa_kod.text().strip(),
                "unvan": self.txt_unvan.text().strip(),
                "donem_yili": int(self.spn_yil.value()),
                "defter_turu": str(self.cmb_defter.currentData()),
                "vergi_dairesi": self.txt_vd.text().strip(),
                "vergi_no": self.txt_vkn.text().strip(),
                "tc_kimlik_no": self.txt_tckn.text().strip(),
                "mersis_no": self.txt_mersis.text().strip(),
                "sgk_sicil_no": self.txt_sgk.text().strip(),
                "adres": self.txt_adres.text().strip(),
                "il": self.txt_il.text().strip(),
                "ilce": self.txt_ilce.text().strip(),
                "telefon": self.txt_tel.text().strip(),
                "eposta": self.txt_eposta.text().strip(),
                "web_sitesi": self.txt_web.text().strip(),
                "kep_adresi": self.txt_kep.text().strip(),
                "yetkili_ad_soyad": self.txt_yetkili.text().strip(),
                "smmm_ad_soyad": self.txt_smmm_ad.text().strip(),
                "smmm_oda_sicil_no": self.txt_smmm_sicil.text().strip(),
                "efatura_onek": self.txt_efat_onek.text().strip(),
                "earsiv_onek": self.txt_earsiv_onek.text().strip(),
                "ozel_entegrator": self.txt_ent.text().strip(),
            }
        )
        self.repo.update_firma(self.firma_id, data)
        self.lbl_info.setText(f"Kaydedildi: [{data['kisa_kod']}] {data['unvan']} ({data['donem_yili']})")
        self.veri_degisti.emit()
