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


def _kpis_and_sig_html(
    f: dict[str, Any],
    hdr_bg: str,
    acc_col: str,
    kpis: list[tuple[str, str]] | None = None,
    include_signature: bool = False,
) -> tuple[str, str]:
    kpi_html = ""
    if kpis:
        kpi_cells = []
        w_pct = int(100 // max(len(kpis), 1))
        for k_lbl, k_val in kpis:
            kpi_cells.append(
                f'<td width="{w_pct}%" style="border:1px solid #CBD5E1;border-top:3px solid {acc_col};'
                f'background:#F8FAFC;padding:6px 8px;">'
                f'<div style="font-size:7pt;color:#475569;font-weight:bold;">{_html.escape(k_lbl)}</div>'
                f'<div style="font-size:10.5pt;color:{hdr_bg};font-weight:bold;margin-top:2px;">{_html.escape(k_val)}</div>'
                f"</td>"
            )
        kpi_html = f'<table class="kpi" width="100%" cellspacing="6" cellpadding="0"><tr>{"".join(kpi_cells)}</tr></table>'

    sig_html = ""
    if include_signature:
        smmm = _html.escape(str(f.get("smmm_ad_soyad") or "SMMM / Mali Müşavir"))
        yetkili = _html.escape(str(f.get("yetkili_ad_soyad") or "Firma Yetkilisi"))
        yetkili_unv = _html.escape(str(f.get("yetkili_unvan") or "Şirket Yetkilisi"))
        sig_html = f"""
        <table class="sig" width="100%" cellspacing="0" cellpadding="6" style="margin-top:14px;">
          <tr>
            <td width="50%" style="border:1px solid #CBD5E1;vertical-align:top;padding:8px 12px;">
              <div style="font-size:7.5pt;color:#475569;font-weight:bold;">DÜZENLEYEN / SMMM</div>
              <div style="font-size:9pt;color:#0F172A;font-weight:bold;margin-top:4px;">{smmm}</div>
              <div style="font-size:7.5pt;color:#64748B;margin-top:16px;">Tarih / Kaşe / İmza</div>
            </td>
            <td width="50%" style="border:1px solid #CBD5E1;vertical-align:top;padding:8px 12px;">
              <div style="font-size:7.5pt;color:#475569;font-weight:bold;">FİRMA YETKİLİSİ ({yetkili_unv})</div>
              <div style="font-size:9pt;color:#0F172A;font-weight:bold;margin-top:4px;">{yetkili}</div>
              <div style="font-size:7.5pt;color:#64748B;margin-top:16px;">Tarih / Kaşe / İmza</div>
            </td>
          </tr>
        </table>
        """
    return kpi_html, sig_html


def build_table_print_html(
    table: QtWidgets.QTableWidget,
    title: str,
    firma_info: dict[str, Any] | None = None,
    profil: str = "LOGO_TIGER",
    summary_text: str = "",
    kpis: list[tuple[str, str]] | None = None,
    include_signature: bool = False,
) -> str:
    """QTableWidget verisinden kurumsal ERP baskı / PDF HTML belgesi üretir."""
    hdr_bg, acc_col, _, light_bg = _theme_colors(profil)
    f = firma_info or {}
    unvan = _html.escape(str(f.get("unvan") or "ZİRVE PARDUS ERP"))
    vkn = _html.escape(str(f.get("vergi_no") or f.get("tc_kimlik_no") or "-"))
    yil = _html.escape(str(f.get("donem_yili") or datetime.now().year))
    rapor_baslik = _html.escape(title)
    tarih_str = datetime.now().strftime("%d.%m.%Y %H:%M")

    ths, trs = _table_rows_html(table, light_bg)
    kpi_html, sig_html = _kpis_and_sig_html(f, hdr_bg, acc_col, kpis=kpis, include_signature=include_signature)

    ozet_html = (
        f'<div style="margin-top:10px;padding:7px 10px;background:{light_bg};'
        f'border-left:4px solid {acc_col};font-weight:bold;color:{hdr_bg};font-size:9.5pt;">'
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
      table.kpi, table.sig {{ width: 100%; border: none; }}
      table.data {{ width: 100%; border-collapse: collapse; margin-top: 6px; }}
      table.data th {{ background: {hdr_bg}; color: #FFFFFF; padding: 5px 6px; font-size: 8.5pt; border: 1px solid #334155; text-align: left; }}
      table.data td {{ padding: 4px 6px; border: 1px solid #CBD5E1; font-size: 8.5pt; }}
    </style></head><body>
      <div class="hdr">
        <div class="ttl">{unvan} — {rapor_baslik}</div>
        <div class="meta">VKN/TCKN: {vkn} &nbsp;|&nbsp; Mali Dönem: {yil} &nbsp;|&nbsp; Rapor Tarihi: {tarih_str}</div>
      </div>
      {kpi_html}
      <table class="data" width="100%">
        <thead><tr>{ths}</tr></thead>
        <tbody>{trs}</tbody>
      </table>
      {ozet_html}
      {sig_html}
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
    kpis: list[tuple[str, str]] | None = None,
    include_signature: bool = False,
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
    html_text = build_table_print_html(
        table,
        title,
        firma_info=firma_info,
        profil=profil,
        summary_text=summary_text,
        kpis=kpis,
        include_signature=include_signature,
    )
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


class ErpEvrakDetayDialog(QtWidgets.QDialog):
    """Fatura veya Muhasebe Fişini tüm kalem/satır detaylarıyla inceleme ve PDF yazdırma penceresi."""

    def __init__(
        self,
        repo: Any,
        firma_id: int,
        evrak_tipi: str,
        evrak_id: int,
        profil: str = "LOGO_TIGER",
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        from zirvepardus.db.repository import fmt_money
        from zirvepardus.ui.erp_forms.irsaliye_cek_modules import _erp_btn, _erp_header, _erp_table_css

        self.repo = repo
        self.firma_id = firma_id
        self.evrak_tipi = evrak_tipi.upper()
        self.evrak_id = evrak_id
        self.profil = profil
        self._fmt_money = fmt_money

        is_mikro = profil == "MIKRO"
        hdr_bg, acc_col, _, light_bg = _theme_colors(profil)
        self.setModal(True)
        self.resize(940, 560)

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        if self.evrak_tipi == "FATURA":
            data = self.repo.get_fatura_detay(evrak_id) or {}
            evrak_no = str(data.get("fatura_no") or f"#{evrak_id}")
            self._title = f"Fatura Evrak Detayı — {evrak_no}"
            badge_kod = "061100"
            info_text = (
                f"<b>Belge No:</b> {evrak_no}  |  <b>Tarih:</b> {data.get('tarih', '')}  |  "
                f"<b>Tür:</b> {data.get('fatura_turu', '')}  |  <b>Cari:</b> [{data.get('cari_kodu', '')}] {data.get('cari_unvan', '')}  |  "
                f"<b>Ödeme:</b> {data.get('odeme_tipi', 'ACIK')}"
            )
            cols = ["Stok Kodu", "Açıklama", "Miktar", "Birim", "Birim Fiyat", "KDV %", "Satır Toplamı"]
            satirlar = data.get("kalemler") or []
            summary_txt = (
                f"Kalem: {len(satirlar)}  |  Ara Toplam: {fmt_money(data.get('ara_toplam', 0.0))} ₺  |  "
                f"KDV: {fmt_money(data.get('kdv_toplam', 0.0))} ₺  |  Genel Toplam: {fmt_money(data.get('genel_toplam', 0.0))} ₺"
            )
        else:
            data = self.repo.get_muhasebe_fisi(evrak_id) or {}
            evrak_no = str(data.get("fis_no") or evrak_id)
            self._title = f"Muhasebe Fiş Detayı — Fiş #{evrak_no}"
            badge_kod = "081000"
            info_text = (
                f"<b>Fiş No:</b> #{evrak_no}  |  <b>Yevmiye No:</b> {data.get('yevmiye_no', 0)}  |  "
                f"<b>Tarih:</b> {data.get('tarih', '')}  |  <b>Tür:</b> {data.get('fis_turu', '')}  |  "
                f"<b>Açıklama:</b> {data.get('aciklama', '')}"
            )
            cols = ["Hesap Kodu", "Hesap Adı", "Satır Açıklaması", "Borç (TL)", "Alacak (TL)"]
            satirlar = data.get("satirlar") or []
            summary_txt = (
                f"Satır: {len(satirlar)}  |  Borç Toplamı: {fmt_money(data.get('toplam_borc', 0.0))} ₺  |  "
                f"Alacak Toplamı: {fmt_money(data.get('toplam_alacak', 0.0))} ₺"
            )

        self.setWindowTitle(self._title)
        root.addWidget(_erp_header(profil, badge_kod, self._title, "Ctrl+P PDF / Yazdır  •  Ctrl+E Excel/CSV  •  ESC Kapat"))

        body = QtWidgets.QWidget()
        body.setStyleSheet("background: #F4F6F9;")
        bv = QtWidgets.QVBoxLayout(body)
        bv.setContentsMargins(14, 10, 14, 12)
        bv.setSpacing(8)

        hdr_card = QtWidgets.QFrame()
        hdr_card.setStyleSheet(
            f"QFrame {{ background: #FFFFFF; border: 1px solid #CBD5E1; border-left: 4px solid {acc_col}; border-radius: 4px; }}"
            "QLabel { background: transparent; border: none; }"
        )
        hl = QtWidgets.QHBoxLayout(hdr_card)
        hl.setContentsMargins(12, 8, 12, 8)
        lbl_info = QtWidgets.QLabel(info_text)
        lbl_info.setStyleSheet(f"color: {hdr_bg}; font-size: 11.5px;")
        lbl_info.setWordWrap(True)
        hl.addWidget(lbl_info)
        bv.addWidget(hdr_card)

        self.table = QtWidgets.QTableWidget(len(satirlar), len(cols))
        self.table.setHorizontalHeaderLabels(cols)
        self.table.setStyleSheet(_erp_table_css(profil))
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)

        hh = self.table.horizontalHeader()
        if self.evrak_tipi == "FATURA":
            hh.setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
            self.table.setColumnWidth(0, 120)
            self.table.setColumnWidth(2, 80)
            self.table.setColumnWidth(3, 68)
            self.table.setColumnWidth(4, 105)
            self.table.setColumnWidth(5, 65)
            self.table.setColumnWidth(6, 120)
            for i, k in enumerate(satirlar):
                vals = [
                    str(k.get("stok_kodu") or ""),
                    str(k.get("stok_adi") or k.get("aciklama") or ""),
                    f"{float(k.get('miktar') or 0.0):,.2f}",
                    str(k.get("birim") or "Adet"),
                    fmt_money(k.get("birim_fiyat") or 0.0),
                    f"% {float(k.get('kdv_orani') or 0.0):.0f}",
                    fmt_money(k.get("toplam_tutar") or k.get("genel_toplam") or k.get("matrah") or 0.0),
                ]
                for j, val in enumerate(vals):
                    it = QtWidgets.QTableWidgetItem(val)
                    if j in (2, 4, 5, 6):
                        it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                    self.table.setItem(i, j, it)
        else:
            hh.setSectionResizeMode(2, QtWidgets.QHeaderView.Stretch)
            self.table.setColumnWidth(0, 120)
            self.table.setColumnWidth(1, 210)
            self.table.setColumnWidth(3, 125)
            self.table.setColumnWidth(4, 125)
            for i, s in enumerate(satirlar):
                vals = [
                    str(s.get("hesap_kodu") or ""),
                    str(s.get("hesap_adi") or ""),
                    str(s.get("aciklama") or ""),
                    fmt_money(s.get("borc") or 0.0),
                    fmt_money(s.get("alacak") or 0.0),
                ]
                for j, val in enumerate(vals):
                    it = QtWidgets.QTableWidgetItem(val)
                    if j >= 3:
                        it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                    self.table.setItem(i, j, it)
        bv.addWidget(self.table, 1)

        self.lbl_ozet = QtWidgets.QLabel(summary_txt)
        self.lbl_ozet.setStyleSheet(
            f"background: {light_bg}; border: 1px solid #CBD5E1; border-left: 4px solid {acc_col}; "
            f"padding: 7px 12px; font-weight: bold; color: {hdr_bg};"
        )
        bv.addWidget(self.lbl_ozet)

        act = QtWidgets.QHBoxLayout()
        act.addStretch(1)
        btn_pdf = _erp_btn("PDF / Yazdır [Ctrl+P]", profil, accent=True)
        btn_csv = _erp_btn("Excel / CSV [Ctrl+E]", profil)
        btn_cls = _erp_btn("ESC • Kapat" if is_mikro else "Kapat [Esc]", profil)
        btn_pdf.clicked.connect(self.preview_pdf)
        btn_csv.clicked.connect(lambda: self.export_csv())
        btn_cls.clicked.connect(self.reject)
        act.addWidget(btn_pdf)
        act.addWidget(btn_csv)
        act.addWidget(btn_cls)
        bv.addLayout(act)
        root.addWidget(body, 1)

        QtWidgets.QShortcut(QtGui.QKeySequence("Ctrl+P"), self, self.preview_pdf)
        QtWidgets.QShortcut(QtGui.QKeySequence("Ctrl+E"), self, self.export_csv)

    def export_csv(self, file_path: str | None = None) -> str | None:
        return export_table_to_csv(self.table, f"evrak_{self.evrak_tipi.lower()}_{self.evrak_id}", parent=self, file_path=file_path)

    def export_pdf(self, file_path: str | None = None) -> str | None:
        firma = self.repo.get_firma(self.firma_id) or {}
        return export_table_to_pdf(
            self.table,
            self._title,
            default_name=f"evrak_{self.evrak_tipi.lower()}_{self.evrak_id}",
            firma_info=firma,
            profil=self.profil,
            summary_text=self.lbl_ozet.text(),
            parent=self,
            file_path=file_path,
        )

    def preview_pdf(self) -> None:
        firma = self.repo.get_firma(self.firma_id) or {}
        preview_table_print(
            self.table, self._title, firma_info=firma, profil=self.profil, summary_text=self.lbl_ozet.text(), parent=self
        )


class ErpKisayolRehberiDialog(QtWidgets.QDialog):
    """Öğrenciler için Logo Tiger 3 ve Mikro Jump klavye kısayolları ve menü kodları rehberi."""

    def __init__(self, profil: str = "LOGO_TIGER", parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        from zirvepardus.ui.erp_forms.irsaliye_cek_modules import _erp_btn, _erp_header, _erp_table_css

        is_mikro = profil == "MIKRO"
        title = "Mikro Jump / Fly v17 — Kısayol ve Menü Kodları Rehberi" if is_mikro else "Logo Tiger 3 Enterprise — Klavye Kısayolları Rehberi"
        self.setModal(True)
        self.resize(780, 520)
        self.setWindowTitle(title)

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(_erp_header(profil, "YARDIM", title, "ESC Kapat"))

        body = QtWidgets.QWidget()
        bv = QtWidgets.QVBoxLayout(body)
        bv.setContentsMargins(14, 12, 14, 12)
        bv.setSpacing(8)

        rows: list[tuple[str, str, str]] = [
            ("F1", "Tekdüzen Hesap Planı Rehberi", "Muhasebe fişi içinde hesap kodu seçimi açar."),
            ("F2" if not is_mikro else "Alt+S / F2", "Kaydet / Değiştir", "Açık kart veya fişi veritabanına kaydeder."),
            ("Ins" if not is_mikro else "F4", "Yeni Kart / Evrak Ekle", "Aktif tarayıcıda yeni kart veya evrak açar."),
            ("F5", "Listeyi Yenile", "Aktif ekran verilerini günceller."),
            ("F8", "Ekstre / Hareket Föyü", "Seçili Cari (041210) veya Stok (012100) hareket föyünü açar."),
            ("F10", "Stok / Cari Rehberi" if not is_mikro else "Menü Kodu / Rehber", "Fatura ve evraklarda kod arama veya menü kodu odağı."),
            ("Alt+D", "Fişi Otomatik Dengele", "Muhasebe fişinde Borç/Alacak farkını aktif satıra yazar."),
            ("Ctrl+E", "Excel / CSV Dışa Aktar", "Aktif tabloyu UTF-8 BOM + ';' formatında Excel CSV yapar."),
            ("Ctrl+P", "Baskı Önizleme / PDF", "Aktif listeyi veya raporu firma başlığıyla PDF/yazıcıya döker."),
            ("Esc", "Vazgeç / Sekmeyi Kapat", "Açık diyalogu veya aktif çalışma sekmesini kapatır."),
        ]
        if is_mikro:
            rows.extend([
                ("011100 / 041110", "Stok & Cari Kartları", "Stok tanıtım ve Cari hesap kartı browser'ları."),
                ("061100 / 062100", "Fatura & İrsaliye", "Alış/Satış faturaları ve irsaliye evrakları."),
                ("072100 / 074100 / 082100", "Kasa, Çek/Senet, Banka", "Finans evrakları ve bordro işlemleri."),
                ("081000 / 085100 / 087000", "Muhasebe, Mizan, Demirbaş", "Fişler, Mizan/Bilanço/Gelir Tablosu ve Sabit Kıymetler."),
                ("111100 / 181000 / 191000 / 501100", "Bordro, e-Belge, Beyanname, Firma", "İK, GİB e-Belge, Beyanname Merkezi ve Firma Tanıtım."),
            ])

        self.table = QtWidgets.QTableWidget(len(rows), 3)
        self.table.setHorizontalHeaderLabels(["Tuş / Menü Kodu", "İşlem / Modül", "Kullanım Açıklaması"])
        self.table.setStyleSheet(_erp_table_css(profil))
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(2, QtWidgets.QHeaderView.Stretch)
        self.table.setColumnWidth(0, 175)
        self.table.setColumnWidth(1, 215)
        bold_f = QtGui.QFont()
        bold_f.setBold(True)
        for i, (k, m, d) in enumerate(rows):
            it0 = QtWidgets.QTableWidgetItem(k)
            it0.setFont(bold_f)
            self.table.setItem(i, 0, it0)
            self.table.setItem(i, 1, QtWidgets.QTableWidgetItem(m))
            self.table.setItem(i, 2, QtWidgets.QTableWidgetItem(d))
        bv.addWidget(self.table, 1)

        btn_row = QtWidgets.QHBoxLayout()
        btn_row.addStretch(1)
        btn_cls = _erp_btn("Kapat [Esc]", profil, accent=True)
        btn_cls.clicked.connect(self.accept)
        btn_row.addWidget(btn_cls)
        bv.addLayout(btn_row)
        root.addWidget(body, 1)


def _table_rows_html(table: QtWidgets.QTableWidget, light_bg: str) -> tuple[str, str]:
    ths: list[str] = []
    for c in range(table.columnCount()):
        hi = table.horizontalHeaderItem(c)
        ths.append(f"<th>{_html.escape(hi.text() if hi else f'Sütun {c + 1}')}</th>")
    trs: list[str] = []
    for r in range(table.rowCount()):
        tds: list[str] = []
        first_it = table.item(r, 0)
        if first_it and first_it.background().style() != QtCore.Qt.NoBrush:
            bg = first_it.background().color().name()
        else:
            bg = light_bg if r % 2 == 1 else "#FFFFFF"
        for c in range(table.columnCount()):
            it = table.item(r, c)
            txt = _html.escape(it.text() if it else "")
            align = "right" if it and (int(it.textAlignment()) & int(QtCore.Qt.AlignRight)) else "left"
            bold = "font-weight:bold;" if it and it.font().bold() else ""
            fg_css = ""
            if it and it.foreground().style() != QtCore.Qt.NoBrush:
                fg_css = f"color:{it.foreground().color().name()};"
            tds.append(f'<td style="text-align:{align};{bold}{fg_css}">{txt}</td>')
        trs.append(f'<tr style="background:{bg};">{"".join(tds)}</tr>')
    return "".join(ths), "".join(trs)


def export_bilanco_to_pdf(
    tbl_aktif: QtWidgets.QTableWidget,
    tbl_pasif: QtWidgets.QTableWidget,
    title: str = "Aktif / Pasif Bilanço",
    firma_info: dict[str, Any] | None = None,
    profil: str = "LOGO_TIGER",
    summary_text: str = "",
    kpis: list[tuple[str, str]] | None = None,
    parent: QtWidgets.QWidget | None = None,
    file_path: str | None = None,
) -> str | None:
    """Aktif ve Pasif tablolarını yan yana tam sayfa resmi A4 yatay PDF Bilanço olarak üretir."""
    target = file_path
    if not target:
        selected, _ = QtWidgets.QFileDialog.getSaveFileName(
            parent,
            "Tam Bilanço PDF Kaydet",
            "bilanco_aktif_pasif.pdf",
            "PDF Dosyası (*.pdf);;Tüm Dosyalar (*)",
        )
        if not selected:
            return None
        target = selected if selected.lower().endswith(".pdf") else f"{selected}.pdf"

    hdr_bg, acc_col, _, light_bg = _theme_colors(profil)
    f = firma_info or {}
    unvan = _html.escape(str(f.get("unvan") or "ZİRVE PARDUS ERP"))
    vkn = _html.escape(str(f.get("vergi_no") or f.get("tc_kimlik_no") or "-"))
    yil = _html.escape(str(f.get("donem_yili") or datetime.now().year))
    smmm = _html.escape(str(f.get("smmm_ad_soyad") or "SMMM / Mali Müşavir"))
    yetkili = _html.escape(str(f.get("yetkili_ad_soyad") or "Firma Yetkilisi"))
    yetkili_unv = _html.escape(str(f.get("yetkili_unvan") or "Şirket Yetkilisi"))
    tarih_str = datetime.now().strftime("%d.%m.%Y %H:%M")

    ah, ab = _table_rows_html(tbl_aktif, light_bg)
    ph, pb = _table_rows_html(tbl_pasif, light_bg)

    kpi_html = ""
    if kpis:
        kpi_cells = []
        w_pct = int(100 // max(len(kpis), 1))
        for k_lbl, k_val in kpis:
            kpi_cells.append(
                f'<td width="{w_pct}%" style="border:1px solid #CBD5E1;border-top:3px solid {acc_col};'
                f'background:#F8FAFC;padding:6px 8px;">'
                f'<div style="font-size:7pt;color:#475569;font-weight:bold;">{_html.escape(k_lbl)}</div>'
                f'<div style="font-size:10.5pt;color:{hdr_bg};font-weight:bold;margin-top:2px;">{_html.escape(k_val)}</div>'
                f"</td>"
            )
        kpi_html = f'<table class="kpi" width="100%" cellspacing="6" cellpadding="0"><tr>{"".join(kpi_cells)}</tr></table>'

    ozet_html = (
        f'<div style="margin-top:10px;padding:7px 10px;background:{light_bg};'
        f'border-left:4px solid {acc_col};font-weight:bold;color:{hdr_bg};font-size:9pt;">'
        f"{_html.escape(summary_text)}</div>"
        if summary_text
        else ""
    )

    sig_html = f"""
    <table class="sig" width="100%" cellspacing="0" cellpadding="6" style="margin-top:14px;">
      <tr>
        <td width="50%" style="border:1px solid #CBD5E1;vertical-align:top;padding:8px 12px;">
          <div style="font-size:7.5pt;color:#475569;font-weight:bold;">DÜZENLEYEN / SMMM</div>
          <div style="font-size:9pt;color:#0F172A;font-weight:bold;margin-top:4px;">{smmm}</div>
          <div style="font-size:7.5pt;color:#64748B;margin-top:16px;">Tarih / Kaşe / İmza</div>
        </td>
        <td width="50%" style="border:1px solid #CBD5E1;vertical-align:top;padding:8px 12px;">
          <div style="font-size:7.5pt;color:#475569;font-weight:bold;">FİRMA YETKİLİSİ ({yetkili_unv})</div>
          <div style="font-size:9pt;color:#0F172A;font-weight:bold;margin-top:4px;">{yetkili}</div>
          <div style="font-size:7.5pt;color:#64748B;margin-top:16px;">Tarih / Kaşe / İmza</div>
        </td>
      </tr>
    </table>
    """

    html_doc = f"""
    <html><head><meta charset="utf-8" />
    <style>
      body {{ font-family: 'DejaVu Sans', sans-serif; font-size: 8.5pt; color: #0F172A; }}
      .hdr {{ border-bottom: 3px solid {acc_col}; padding-bottom: 6px; margin-bottom: 8px; }}
      .ttl {{ font-size: 13pt; font-weight: bold; color: {hdr_bg}; }}
      .meta {{ font-size: 8.5pt; color: #475569; margin-top: 2px; }}
      table.outer, table.kpi, table.sig {{ width: 100%; border: none; }}
      table.side {{ width: 100%; border-collapse: collapse; }}
      table.side th {{ background: {hdr_bg}; color: #FFFFFF; padding: 5px 6px; font-size: 8.5pt; border: 1px solid #334155; text-align: left; }}
      table.side td {{ padding: 4px 6px; border: 1px solid #CBD5E1; font-size: 8pt; }}
    </style></head><body>
      <div class="hdr">
        <div class="ttl">{unvan} — {_html.escape(title)}{"" if "VUK" in title.upper() else " (TDHP / VUK)"}</div>
        <div class="meta">VKN/TCKN: {vkn} &nbsp;|&nbsp; Mali Dönem: {yil} &nbsp;|&nbsp; Rapor Tarihi: {tarih_str}</div>
      </div>
      {kpi_html}
      <table class="outer" width="100%" cellspacing="0" cellpadding="0"><tr>
        <td width="49%" valign="top" style="padding-right:6px;">
          <table class="side" width="100%"><thead><tr>{ah}</tr></thead><tbody>{ab}</tbody></table>
        </td>
        <td width="2%"></td>
        <td width="49%" valign="top" style="padding-left:6px;">
          <table class="side" width="100%"><thead><tr>{ph}</tr></thead><tbody>{pb}</tbody></table>
        </td>
      </tr></table>
      {ozet_html}
      {sig_html}
    </body></html>
    """

    printer = QtPrintSupport.QPrinter(QtPrintSupport.QPrinter.HighResolution)
    printer.setPageSize(QtPrintSupport.QPrinter.A4)
    printer.setOrientation(QtPrintSupport.QPrinter.Landscape)
    printer.setOutputFormat(QtPrintSupport.QPrinter.PdfFormat)
    printer.setOutputFileName(str(target))
    doc = QtGui.QTextDocument()
    doc.setHtml(html_doc)
    doc.print_(printer)
    return str(target)


class ErpYeniFirmaDialog(QtWidgets.QDialog):
    """Logo Tiger 3 ve Mikro Jump (501000) içinden yeni çalışma şirketi oluşturma sihirbazı."""

    def __init__(
        self,
        repo: Any,
        profil: str = "LOGO_TIGER",
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        from zirvepardus.ui.erp_forms.irsaliye_cek_modules import _erp_btn, _erp_header

        self.repo = repo
        self.profil = profil
        self.created_firma_id: int | None = None
        is_mikro = profil == "MIKRO"
        title = "501000 - Yeni Firma / Veri Tabanı Oluştur" if is_mikro else "YENİ FİRMA / ŞİRKET OLUŞTUR"
        hint = "Alt+S Oluştur  •  ESC İptal" if is_mikro else "F2 Kaydet  •  ESC Vazgeç"
        hdr_bg, acc_col, _, light_bg = _theme_colors(profil)

        self.setModal(True)
        self.setMinimumWidth(620)
        self.setWindowTitle(title)

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(_erp_header(profil, "501000", title, hint))

        body = QtWidgets.QWidget()
        body.setStyleSheet("background: #F4F6F9;")
        bv = QtWidgets.QVBoxLayout(body)
        bv.setContentsMargins(14, 12, 14, 12)
        bv.setSpacing(10)

        grp = QtWidgets.QGroupBox("Yeni Çalışma Firması Parametreleri")
        grp.setStyleSheet(
            f"QGroupBox {{ background: #FFFFFF; border: 1px solid #CBD5E1; border-radius: 4px; "
            f"margin-top: 8px; padding-top: 10px; font-weight: bold; color: {hdr_bg}; }}"
        )
        form = QtWidgets.QFormLayout(grp)
        form.setContentsMargins(14, 14, 14, 12)
        form.setSpacing(8)

        self.txt_kod = QtWidgets.QLineEdit()
        self.txt_kod.setPlaceholderText("Örn: 02_OGRENCI")
        self.txt_unvan = QtWidgets.QLineEdit()
        self.txt_unvan.setPlaceholderText("Örn: ÖRNEK UYGULAMA TİC. LTD. ŞTİ.")
        self.spn_yil = QtWidgets.QSpinBox()
        self.spn_yil.setRange(2000, 2100)
        self.spn_yil.setValue(datetime.now().year)
        self.cmb_defter = QtWidgets.QComboBox()
        for t in ("BILANCO", "ISLETME", "SERBEST"):
            self.cmb_defter.addItem(t, t)
        self.txt_vd = QtWidgets.QLineEdit()
        self.txt_vkn = QtWidgets.QLineEdit()
        self.chk_tdhp = QtWidgets.QCheckBox("Standart Tekdüzen Hesap Planı (TDHP) Hazır Yüklensin")
        self.chk_tdhp.setChecked(True)

        form.addRow("Firma Kısa Kodu (*):", self.txt_kod)
        form.addRow("Ticari Ünvanı (*):", self.txt_unvan)
        form.addRow("Mali Yıl:", self.spn_yil)
        form.addRow("Defter Türü:", self.cmb_defter)
        form.addRow("Vergi Dairesi:", self.txt_vd)
        form.addRow("Vergi Numarası (VKN):", self.txt_vkn)
        form.addRow("", self.chk_tdhp)
        bv.addWidget(grp)

        note = QtWidgets.QLabel("Oluşturulan firmaya otomatik geçiş yapılır ve tüm muhasebe modülleri hazırlanır.")
        note.setStyleSheet(
            f"background: {light_bg}; border: 1px solid #CBD5E1; border-left: 4px solid {acc_col}; "
            f"padding: 6px 10px; font-weight: bold; font-size: 11px; color: {hdr_bg};"
        )
        bv.addWidget(note)

        btns = QtWidgets.QHBoxLayout()
        btns.addStretch(1)
        btn_ok = _erp_btn("Alt+S • Oluştur" if is_mikro else "Oluştur [F2]", profil, accent=True)
        btn_no = _erp_btn("ESC • Çıkış" if is_mikro else "Vazgeç [Esc]", profil)
        btn_ok.clicked.connect(self._on_save)
        btn_no.clicked.connect(self.reject)
        btns.addWidget(btn_ok)
        btns.addWidget(btn_no)
        bv.addLayout(btns)
        root.addWidget(body, 1)

        for seq in ("F2", "Alt+S"):
            QtWidgets.QShortcut(QtGui.QKeySequence(seq), self, self._on_save)

    def _on_save(self) -> None:
        kod = self.txt_kod.text().strip().upper()
        unvan = self.txt_unvan.text().strip()
        if not kod or not unvan:
            QtWidgets.QMessageBox.warning(self, "Eksik Bilgi", "Firma Kısa Kodu ve Ticari Ünvanı zorunludur.")
            return
        try:
            self.created_firma_id = int(
                self.repo.create_firma(
                    kisa_kod=kod,
                    unvan=unvan,
                    donem_yili=int(self.spn_yil.value()),
                    defter_turu=str(self.cmb_defter.currentData()),
                    vergi_dairesi=self.txt_vd.text().strip(),
                    vergi_no=self.txt_vkn.text().strip(),
                    hazir_alt_hesaplar=self.chk_tdhp.isChecked(),
                )
            )
        except Exception as exc:
            QtWidgets.QMessageBox.warning(self, "Hata", str(exc))
            return
        self.accept()
