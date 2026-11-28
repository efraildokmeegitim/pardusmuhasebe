"""Ortak Zirve Finansman tarzı masaüstü bileşenleri: Fonksiyon çubuğu, F1 Rehber, F4 Muavin, Yazdırma/PDF ve CSV araçları."""

from __future__ import annotations

from pathlib import Path
from typing import Callable
import csv

from PyQt5 import QtCore, QtGui, QtPrintSupport, QtWidgets

from zirvepardus.config import KDV_ORANLARI
from zirvepardus.db.repository import Repository, fmt_money
from zirvepardus.theme import COLORS


class FlowLayout(QtWidgets.QLayout):
    """Pencere daraldığında butonları otomatik alt satıra kaydıran esnek yerleşim."""

    def __init__(
        self,
        parent: QtWidgets.QWidget | None = None,
        margin: int = 0,
        h_spacing: int = 6,
        v_spacing: int = 4,
    ) -> None:
        super().__init__(parent)
        self._items: list[QtWidgets.QLayoutItem] = []
        self._h_space = h_spacing
        self._v_space = v_spacing
        self.setContentsMargins(margin, margin, margin, margin)

    def addItem(self, item: QtWidgets.QLayoutItem) -> None:
        self._items.append(item)

    def count(self) -> int:
        return len(self._items)

    def itemAt(self, index: int) -> QtWidgets.QLayoutItem | None:
        if 0 <= index < len(self._items):
            return self._items[index]
        return None

    def takeAt(self, index: int) -> QtWidgets.QLayoutItem | None:
        if 0 <= index < len(self._items):
            return self._items.pop(index)
        return None

    def expandingDirections(self) -> QtCore.Qt.Orientations:
        return QtCore.Qt.Orientations(0)

    def hasHeightForWidth(self) -> bool:
        return True

    def heightForWidth(self, width: int) -> int:
        return self._do_layout(QtCore.QRect(0, 0, width, 0), test_only=True)

    def setGeometry(self, rect: QtCore.QRect) -> None:
        super().setGeometry(rect)
        self._do_layout(rect, test_only=False)

    def sizeHint(self) -> QtCore.QSize:
        return self.minimumSize()

    def minimumSize(self) -> QtCore.QSize:
        size = QtCore.QSize()
        for item in self._items:
            size = size.expandedTo(item.minimumSize())
        l, t, r, b = self.getContentsMargins()
        size += QtCore.QSize(l + r, t + b)
        return size

    def _do_layout(self, rect: QtCore.QRect, test_only: bool) -> int:
        l, t, r, b = self.getContentsMargins()
        eff = rect.adjusted(l, t, -r, -b)
        x = eff.x()
        y = eff.y()
        line_height = 0
        for item in self._items:
            sz = item.sizeHint()
            next_x = x + sz.width() + self._h_space
            if next_x - self._h_space > eff.right() + 1 and line_height > 0:
                x = eff.x()
                y = y + line_height + self._v_space
                next_x = x + sz.width() + self._h_space
                line_height = 0
            if not test_only:
                item.setGeometry(QtCore.QRect(QtCore.QPoint(x, y), sz))
            x = next_x
            line_height = max(line_height, sz.height())
        return y + line_height - rect.y() + b


class FunctionKeyBar(QtWidgets.QFrame):
    """Zirve ekranlarının altındaki klasik [F1]..[ESC] kısayol buton şeridi."""

    def __init__(
        self,
        parent: QtWidgets.QWidget,
        actions: list[tuple[str, str, Callable[[], None]]],
    ) -> None:
        super().__init__(parent)
        self.setObjectName("FunctionKeyBar")
        layout = FlowLayout(self, margin=6, h_spacing=6, v_spacing=4)
        self.setLayout(layout)

        self._shortcuts: list[QtWidgets.QShortcut] = []
        for key_seq, label, callback in actions:
            btn = QtWidgets.QPushButton(f"[{key_seq}] {label}")
            btn.setObjectName("FnKeyBtn")
            btn.setCursor(QtCore.Qt.PointingHandCursor)
            btn.setSizePolicy(QtWidgets.QSizePolicy.Minimum, QtWidgets.QSizePolicy.Fixed)
            btn.clicked.connect(callback)
            layout.addWidget(btn)

            sc = QtWidgets.QShortcut(QtGui.QKeySequence(key_seq), parent)
            sc.setContext(QtCore.Qt.WidgetWithChildrenShortcut)
            sc.activated.connect(callback)
            self._shortcuts.append(sc)


class HesapRehberiDialog(QtWidgets.QDialog):
    """F1 / Alt+F1 ile açılan, sarı alt hesap vurgulu Tekdüzen Hesap Planı seçim ve hızlı alt hesap açma penceresi."""

    def __init__(
        self,
        repo: Repository,
        firma_id: int,
        baslangic_arama: str = "",
        sadece_detay_secilebilir: bool = True,
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.sadece_detay_secilebilir = sadece_detay_secilebilir
        self.secilen_hesap: dict | None = None

        self.setWindowTitle("Tekdüzen Hesap Planı Rehberi [F1]")
        self.resize(820, 560)

        vbox = QtWidgets.QVBoxLayout(self)

        top = QtWidgets.QHBoxLayout()
        top.addWidget(QtWidgets.QLabel("Hesap Kodu / Adı Ara:"))
        self.txt_ara = QtWidgets.QLineEdit(baslangic_arama)
        self.txt_ara.setPlaceholderText("Örn: 100, 153, 600, Kasa, Satıcılar...")
        self.txt_ara.textChanged.connect(self.refresh_table)
        top.addWidget(self.txt_ara, 1)

        self.chk_sadece_alt = QtWidgets.QCheckBox("Yalnızca Alt Hesapları (Detay: Evet) Göster")
        self.chk_sadece_alt.toggled.connect(self.refresh_table)
        top.addWidget(self.chk_sadece_alt)
        vbox.addLayout(top)

        self.table = QtWidgets.QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(
            ["Hesap Kodu", "Hesap Adı", "Detay", "KDV %", "Borç Toplamı", "Alacak Toplamı"]
        )
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QtWidgets.QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setStretchLastSection(False)
        self.table.horizontalHeader().setSectionResizeMode(0, QtWidgets.QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
        self.table.doubleClicked.connect(self._on_double_clicked)
        self.txt_ara.installEventFilter(self)
        self.table.installEventFilter(self)
        vbox.addWidget(self.table, 1)

        # Hızlı Alt Hesap Açma Kutusu (Zirve F3 pratikliği)
        grp = QtWidgets.QGroupBox("Hızlı Alt Hesap Ekle [F3] (Ana hesap altına sarı detay hesabı açar)")
        gl = QtWidgets.QHBoxLayout(grp)
        self.txt_yeni_kod = QtWidgets.QLineEdit()
        self.txt_yeni_kod.setPlaceholderText("Örn: 120.05")
        self.txt_yeni_kod.setMaximumWidth(120)
        self.txt_yeni_ad = QtWidgets.QLineEdit()
        self.txt_yeni_ad.setPlaceholderText("Yeni alt hesap adı (Örn: DEMİR TİCARET LTD.)")
        self.cmb_yeni_tip = QtWidgets.QComboBox()
        self.cmb_yeni_tip.addItems(["AKTIF", "PASIF", "GELIR", "GIDER", "MALIYET", "NAZIM"])
        self.cmb_yeni_kdv = QtWidgets.QComboBox()
        for o in KDV_ORANLARI:
            self.cmb_yeni_kdv.addItem(f"%{o}", o)
        btn_ekle = QtWidgets.QPushButton("Alt Hesap Aç ve Seç")
        btn_ekle.setObjectName("SuccessBtn")
        btn_ekle.setAutoDefault(False)
        btn_ekle.clicked.connect(self.quick_create_subaccount)

        gl.addWidget(QtWidgets.QLabel("Kod:"))
        gl.addWidget(self.txt_yeni_kod)
        gl.addWidget(QtWidgets.QLabel("Hesap Adı:"))
        gl.addWidget(self.txt_yeni_ad, 1)
        gl.addWidget(QtWidgets.QLabel("Tip:"))
        gl.addWidget(self.cmb_yeni_tip)
        gl.addWidget(QtWidgets.QLabel("KDV:"))
        gl.addWidget(self.cmb_yeni_kdv)
        gl.addWidget(btn_ekle)
        vbox.addWidget(grp)

        btns = QtWidgets.QHBoxLayout()
        info = QtWidgets.QLabel("İpucu: Sarı satırlar (Detay: Evet) fiş girişine uygun alt hesaplardır. Yukarı/Aşağı ok + Enter veya çift tıkla seçin.")
        info.setStyleSheet("color: #37474F; font-style: italic;")
        btns.addWidget(info, 1)
        self.btn_sec = QtWidgets.QPushButton("Seç ve Aktar [Enter]")
        self.btn_sec.setObjectName("PrimaryBtn")
        self.btn_sec.setDefault(True)
        self.btn_sec.setAutoDefault(True)
        self.btn_sec.clicked.connect(self.accept_selection)
        btn_kapat = QtWidgets.QPushButton("Vazgeç [ESC]")
        btn_kapat.setAutoDefault(False)
        btn_kapat.clicked.connect(self.reject)
        btns.addWidget(self.btn_sec)
        btns.addWidget(btn_kapat)
        vbox.addLayout(btns)

        QtWidgets.QShortcut(QtGui.QKeySequence("F3"), self, activated=lambda: self.txt_yeni_kod.setFocus())
        self.refresh_table()
        self.txt_ara.setFocus()
        self.txt_ara.selectAll()

    def eventFilter(self, obj: QtCore.QObject, event: QtCore.QEvent) -> bool:
        if event.type() == QtCore.QEvent.KeyPress and obj in (self.txt_ara, self.table):
            key = event.key()  # type: ignore[attr-defined]
            if key in (QtCore.Qt.Key_Return, QtCore.Qt.Key_Enter):
                self.accept_selection()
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

    def _on_double_clicked(self, index: QtCore.QModelIndex) -> None:
        if index.isValid():
            self.table.selectRow(index.row())
        self.accept_selection()

    def refresh_table(self) -> None:
        rows = self.repo.list_hesap_plani(
            self.firma_id,
            arama=self.txt_ara.text(),
            sadece_detay=self.chk_sadece_alt.isChecked(),
        )
        self.table.setRowCount(len(rows))
        sari = QtGui.QColor(COLORS["tdhp_alt_bg"])
        beyaz = QtGui.QColor(COLORS["tdhp_ana_bg"])
        kalin_font = QtGui.QFont("DejaVu Sans", 10, QtGui.QFont.Bold)

        for row_idx, h in enumerate(rows):
            detay_mi = int(h["detay"]) == 1
            bg = sari if detay_mi else beyaz
            vals = [
                h["kod"],
                ("   " + h["ad"]) if "." in h["kod"] else h["ad"],
                "Evet" if detay_mi else "Hayır",
                f"%{int(h['kdv_orani'])}",
                fmt_money(h["toplam_borc"]),
                fmt_money(h["toplam_alacak"]),
            ]
            for col_idx, text in enumerate(vals):
                item = QtWidgets.QTableWidgetItem(text)
                item.setBackground(bg)
                if not detay_mi:
                    item.setFont(kalin_font)
                if col_idx in (3, 4, 5):
                    item.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                if col_idx == 0:
                    item.setData(QtCore.Qt.UserRole, h)
                self.table.setItem(row_idx, col_idx, item)

        if rows:
            self.table.selectRow(0)

    def quick_create_subaccount(self) -> None:
        kod = self.txt_yeni_kod.text().strip()
        ad = self.txt_yeni_ad.text().strip()
        tip = self.cmb_yeni_tip.currentText()
        kdv = float(self.cmb_yeni_kdv.currentData())
        try:
            if kod and kod[0] in ("1", "2"):
                tip = "AKTIF"
            elif kod and kod[0] in ("3", "4", "5"):
                tip = "PASIF"
            elif kod and kod.startswith("60"):
                tip = "GELIR"
            elif kod and kod[0] == "7":
                tip = "MALIYET"
            self.repo.upsert_hesap(self.firma_id, kod, ad, tip, 1, kdv)
            self.secilen_hesap = self.repo.get_hesap(self.firma_id, kod)
            self.accept()
        except Exception as exc:
            QtWidgets.QMessageBox.warning(self, "Alt Hesap Uyarısı", str(exc))

    def accept_selection(self) -> None:
        row = self.table.currentRow()
        if row < 0:
            return
        item = self.table.item(row, 0)
        if not item:
            return
        hesap = item.data(QtCore.Qt.UserRole)
        if self.sadece_detay_secilebilir and int(hesap["detay"]) == 0:
            self.txt_yeni_kod.setText(f"{hesap['kod']}.01")
            self.txt_yeni_ad.setFocus()
            QtWidgets.QMessageBox.information(
                self,
                "Ana Hesap Seçildi",
                f"'{hesap['kod']} - {hesap['ad']}' bir Ana Hesaptır (Detay: Hayır).\n"
                "Lütfen altındaki sarı renkli alt hesaplardan birini seçin veya alt kısımdan yeni alt hesap açın.",
            )
            return
        self.secilen_hesap = hesap
        self.accept()


class MuavinDialog(QtWidgets.QDialog):
    """F4 ile açılan Muavin (Defter-i Kebir) hesap hareket dökümü penceresi."""

    fis_secildi = QtCore.pyqtSignal(int)

    def __init__(
        self,
        repo: Repository,
        firma_id: int,
        hesap_kodu: str,
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.hesap_kodu = hesap_kodu
        hesap = repo.get_hesap(firma_id, hesap_kodu)
        baslik = f"{hesap_kodu} - {hesap['ad']}" if hesap else hesap_kodu
        self.setWindowTitle(f"Muavin Defter Dökümü [F4] — {baslik}")
        self.resize(940, 520)

        vbox = QtWidgets.QVBoxLayout(self)
        lbl = QtWidgets.QLabel(f"Hesap Muavin Ekstresi: {baslik}")
        lbl.setStyleSheet("font-size: 14px; font-weight: bold; color: #16324F;")
        vbox.addWidget(lbl)

        self.table = QtWidgets.QTableWidget(0, 9)
        self.table.setHorizontalHeaderLabels(
            ["Tarih", "Fiş No", "Yevmiye", "Tür", "Evrak No", "Açıklama", "Borç", "Alacak", "Bakiye (B/A)"]
        )
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(5, QtWidgets.QHeaderView.Stretch)
        self.table.doubleClicked.connect(self._on_double_click)
        vbox.addWidget(self.table, 1)

        rows = repo.get_muavin(firma_id, hesap_kodu)
        self.table.setRowCount(len(rows))
        top_b = 0.0
        top_a = 0.0
        for idx, r in enumerate(rows):
            top_b += float(r["borc"])
            top_a += float(r["alacak"])
            vals = [
                r["tarih"],
                str(r["fis_no"]),
                str(r["yevmiye_no"]),
                r["fis_turu"],
                r["evrak_no"],
                r["aciklama"],
                fmt_money(r["borc"]),
                fmt_money(r["alacak"]),
                f"{fmt_money(r['bakiye'])} ({r['bakiye_yonu']})",
            ]
            for c_i, val in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(val)
                if c_i in (6, 7, 8):
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                if c_i == 0:
                    it.setData(QtCore.Qt.UserRole, int(r["fis_id"]))
                self.table.setItem(idx, c_i, it)

        alt = QtWidgets.QHBoxLayout()
        fark = round(top_b - top_a, 2)
        yon = "Borç Bakiyesi" if fark > 0 else ("Alacak Bakiyesi" if fark < 0 else "Kapalı (0,00)")
        ozet_lbl = QtWidgets.QLabel(
            f"Toplam Borç: {fmt_money(top_b)} TL  |  Toplam Alacak: {fmt_money(top_a)} TL  |  "
            f"Net: {fmt_money(abs(fark))} TL ({yon})"
        )
        ozet_lbl.setStyleSheet("font-weight: bold; color: #16324F;")
        alt.addWidget(ozet_lbl, 1)

        btn_csv = QtWidgets.QPushButton("CSV (LibreOffice) Aktar")
        btn_csv.clicked.connect(lambda: export_table_to_csv(self, self.table, f"muavin_{hesap_kodu}.csv"))
        btn_kapat = QtWidgets.QPushButton("Kapat [ESC]")
        btn_kapat.clicked.connect(self.close)
        alt.addWidget(btn_csv)
        alt.addWidget(btn_kapat)
        vbox.addLayout(alt)

    def _on_double_click(self) -> None:
        r = self.table.currentRow()
        if r >= 0 and self.table.item(r, 0):
            fis_id = int(self.table.item(r, 0).data(QtCore.Qt.UserRole))
            self.fis_secildi.emit(fis_id)
            self.accept()


class HtmlReportDialog(QtWidgets.QDialog):
    """Resmi defter, mizan, bilanço, e-Fatura ve beyanname çıktıları için Yazdır ve PDF önizleme penceresi."""

    def __init__(
        self,
        title: str,
        html_content: str,
        default_pdf_name: str = "rapor.pdf",
        extra_xml: tuple[str, str] | None = None,
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.html_content = html_content
        self.default_pdf_name = default_pdf_name
        self.extra_xml = extra_xml
        self.setWindowTitle(title)
        self.resize(920, 660)

        vbox = QtWidgets.QVBoxLayout(self)
        self.viewer = QtWidgets.QTextBrowser()
        self.viewer.setOpenExternalLinks(False)
        self.viewer.setHtml(html_content)
        vbox.addWidget(self.viewer, 1)

        btns = QtWidgets.QHBoxLayout()
        btns.addStretch(1)

        if extra_xml:
            btn_xml = QtWidgets.QPushButton("GİB UBL-TR XML İndir")
            btn_xml.setObjectName("SuccessBtn")
            btn_xml.clicked.connect(self.save_xml)
            btns.addWidget(btn_xml)

        btn_pdf = QtWidgets.QPushButton("PDF Olarak Kaydet")
        btn_pdf.setObjectName("PrimaryBtn")
        btn_pdf.clicked.connect(self.save_pdf)
        btns.addWidget(btn_pdf)

        btn_print = QtWidgets.QPushButton("Yazıcıdan Yazdır")
        btn_print.clicked.connect(self.print_doc)
        btns.addWidget(btn_print)

        btn_close = QtWidgets.QPushButton("Kapat [ESC]")
        btn_close.clicked.connect(self.close)
        btns.addWidget(btn_close)
        vbox.addLayout(btns)

    def exec_(self) -> int:
        if QtWidgets.QApplication.platformName() == "offscreen":
            self.show()
            return QtWidgets.QDialog.Accepted
        return super().exec_()

    def save_pdf(self) -> None:
        path, _ = QtWidgets.QFileDialog.getSaveFileName(
            self, "PDF Raporunu Kaydet", self.default_pdf_name, "PDF Dosyası (*.pdf)"
        )
        if not path:
            return
        if not path.lower().endswith(".pdf"):
            path += ".pdf"
        printer = QtPrintSupport.QPrinter(QtPrintSupport.QPrinter.HighResolution)
        printer.setOutputFormat(QtPrintSupport.QPrinter.PdfFormat)
        printer.setOutputFileName(path)
        doc = QtGui.QTextDocument()
        doc.setHtml(self.html_content)
        doc.print_(printer)
        QtWidgets.QMessageBox.information(self, "PDF Kaydedildi", f"Rapor başarıyla kaydedildi:\n{path}")

    def save_xml(self) -> None:
        if not self.extra_xml:
            return
        default_name, xml_body = self.extra_xml
        path, _ = QtWidgets.QFileDialog.getSaveFileName(
            self, "UBL-TR e-Fatura XML Kaydet", default_name, "XML Dosyası (*.xml)"
        )
        if not path:
            return
        Path(path).write_text(xml_body, encoding="utf-8")
        QtWidgets.QMessageBox.information(self, "XML Kaydedildi", f"e-Fatura XML dosyası kaydedildi:\n{path}")

    def print_doc(self) -> None:
        printer = QtPrintSupport.QPrinter(QtPrintSupport.QPrinter.HighResolution)
        preview = QtPrintSupport.QPrintPreviewDialog(printer, self)
        doc = QtGui.QTextDocument()
        doc.setHtml(self.html_content)
        preview.paintRequested.connect(doc.print_)
        preview.exec_()


class KdvCalculatorDialog(QtWidgets.QDialog):
    """Üst çubuktan her an açılabilen pratik KDV Dahil / Hariç ve Stopaj Hesap Makinesi."""

    def __init__(self, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Pratik Muhasebe & KDV Hesap Makinesi")
        self.resize(420, 310)
        form = QtWidgets.QFormLayout(self)

        self.spn_tutar = QtWidgets.QDoubleSpinBox()
        self.spn_tutar.setRange(0.0, 999_999_999.0)
        self.spn_tutar.setDecimals(2)
        self.spn_tutar.setValue(10000.0)
        self.spn_tutar.valueChanged.connect(self.recalc)

        self.cmb_oran = QtWidgets.QComboBox()
        for o in [1, 10, 20]:
            self.cmb_oran.addItem(f"%{o} KDV", o)
        self.cmb_oran.setCurrentIndex(2)
        self.cmb_oran.currentIndexChanged.connect(self.recalc)

        self.lbl_haric_kdv = QtWidgets.QLabel()
        self.lbl_haric_top = QtWidgets.QLabel()
        self.lbl_dahil_matrah = QtWidgets.QLabel()
        self.lbl_dahil_kdv = QtWidgets.QLabel()
        self.lbl_kira_brut = QtWidgets.QLabel()

        form.addRow("Girilen Tutar (TL):", self.spn_tutar)
        form.addRow("KDV Oranı:", self.cmb_oran)
        form.addRow(QtWidgets.QLabel("<b>--- Tutar KDV HARİÇ ise ---</b>"))
        form.addRow("Hesaplanan KDV:", self.lbl_haric_kdv)
        form.addRow("KDV Dahil Genel Toplam:", self.lbl_haric_top)
        form.addRow(QtWidgets.QLabel("<b>--- Tutar KDV DAHİL (İç Yüzde) ise ---</b>"))
        form.addRow("KDV Hariç Matrah:", self.lbl_dahil_matrah)
        form.addRow("İçinden Ayrılan KDV:", self.lbl_dahil_kdv)
        form.addRow(QtWidgets.QLabel("<b>--- Net Kira -> %20 Stopajlı Brüt Kira ---</b>"))
        form.addRow("Brüt Kira / %20 Stopaj:", self.lbl_kira_brut)

        btn = QtWidgets.QPushButton("Kapat [ESC]")
        btn.clicked.connect(self.close)
        form.addRow(btn)
        self.recalc()

    def recalc(self) -> None:
        t = self.spn_tutar.value()
        oran = float(self.cmb_oran.currentData())
        kdv_dis = round(t * oran / 100.0, 2)
        matrah_ic = round(t / (1.0 + oran / 100.0), 2)
        kdv_ic = round(t - matrah_ic, 2)
        brut_kira = round(t / 0.80, 2)
        stopaj = round(brut_kira * 0.20, 2)

        self.lbl_haric_kdv.setText(f"{fmt_money(kdv_dis)} TL")
        self.lbl_haric_top.setText(f"<b>{fmt_money(t + kdv_dis)} TL</b>")
        self.lbl_dahil_matrah.setText(f"<b>{fmt_money(matrah_ic)} TL</b>")
        self.lbl_dahil_kdv.setText(f"{fmt_money(kdv_ic)} TL")
        self.lbl_kira_brut.setText(f"Brüt: {fmt_money(brut_kira)} TL | Stopaj: {fmt_money(stopaj)} TL")


def export_table_to_csv(
    parent: QtWidgets.QWidget, table: QtWidgets.QTableWidget, default_filename: str
) -> None:
    """QTableWidget içeriğini Pardus LibreOffice Calc uyumlu UTF-8-BOM CSV olarak dışa aktarır."""
    if QtWidgets.QApplication.platformName() == "offscreen":
        return
    path, _ = QtWidgets.QFileDialog.getSaveFileName(
        parent, "Tabloyu CSV Olarak Dışa Aktar", default_filename, "CSV Dosyası (*.csv)"
    )
    if not path:
        return
    if not path.lower().endswith(".csv"):
        path += ".csv"
    headers = [
        table.horizontalHeaderItem(c).text() if table.horizontalHeaderItem(c) else f"Sutun_{c}"
        for c in range(table.columnCount())
    ]
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f, delimiter=";")
        writer.writerow(headers)
        for r in range(table.rowCount()):
            row_vals = [
                table.item(r, c).text() if table.item(r, c) else ""
                for c in range(table.columnCount())
            ]
            writer.writerow(row_vals)
    QtWidgets.QMessageBox.information(
        parent, "Dışa Aktarım Tamamlandı", f"Tablo LibreOffice Calc / Excel uyumlu olarak kaydedildi:\n{path}"
    )


def build_report_html(firma: dict, baslik: str, alt_baslik: str, govde_html: str) -> str:
    """Tüm resmi defter ve mali tablolar için kurumsal şablon."""
    return f"""
    <html>
    <head>
      <meta charset="utf-8">
      <style>
        body {{ font-family: 'DejaVu Sans', sans-serif; font-size: 11px; color: #1C2833; margin: 18px; }}
        .header {{ border-bottom: 2px solid #16324F; padding-bottom: 8px; margin-bottom: 12px; }}
        .firm {{ font-size: 14px; font-weight: bold; color: #16324F; }}
        .title {{ font-size: 16px; font-weight: bold; color: #B71C1C; margin-top: 4px; }}
        .meta {{ font-size: 10px; color: #455A64; margin-top: 3px; }}
        table {{ width: 100%; border-collapse: collapse; margin-top: 8px; }}
        th {{ background-color: #E3EAF2; color: #16324F; border: 1px solid #90A4AE; padding: 5px; text-align: left; font-size: 10px; }}
        td {{ border: 1px solid #CFD8DC; padding: 4px 6px; font-size: 10px; }}
        .num {{ text-align: right; font-family: 'DejaVu Sans Mono', monospace; }}
        .bold-row td {{ font-weight: bold; background-color: #F5F8FC; }}
        .total-row td {{ font-weight: bold; background-color: #FFF9C4; border-top: 2px solid #16324F; }}
      </style>
    </head>
    <body>
      <div class="header">
        <div class="firm">{firma.get('unvan', '')} [{firma.get('kisa_kod', '')}]</div>
        <div class="title">{baslik}</div>
        <div class="meta">
          Mali Dönem: {firma.get('donem_yili', '')} | Vergi Dairesi: {firma.get('vergi_dairesi', '-')} |
          VKN/TCKN: {firma.get('vergi_no') or firma.get('tc_kimlik_no') or '-'} | {alt_baslik}
        </div>
      </div>
      {govde_html}
    </body>
    </html>
    """


class ItemPickerDialog(QtWidgets.QDialog):
    """Genel amaçlı, canlı aramalı ve çok sütunlu Zirve Item Picker (Seçim Rehberi) penceresi."""

    def __init__(
        self,
        title: str,
        headers: list[str],
        items: list[tuple[Any, list[str]]],
        search_placeholder: str = "Kod veya ad ile ara...",
        parent: QtWidgets.QWidget | None = None,
        on_add_new: Callable[[], Any] | None = None,
        add_new_label: str = "➕ Yeni Ekle [F3]",
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(680, 440)
        self.setModal(True)
        self._items = list(items)
        self.selected_data: Any = None
        self._on_add_new = on_add_new

        vbox = QtWidgets.QVBoxLayout(self)
        vbox.setContentsMargins(10, 10, 10, 10)
        vbox.setSpacing(8)

        top = QtWidgets.QHBoxLayout()
        top.addWidget(QtWidgets.QLabel("🔎 Ara:"))
        self.txt_ara = QtWidgets.QLineEdit()
        self.txt_ara.setPlaceholderText(search_placeholder)
        self.txt_ara.setClearButtonEnabled(True)
        self.txt_ara.textChanged.connect(self._filter_rows)
        top.addWidget(self.txt_ara, 1)

        if self._on_add_new is not None:
            self.btn_add_new = QtWidgets.QPushButton(add_new_label)
            self.btn_add_new.setObjectName("SuccessBtn")
            self.btn_add_new.setCursor(QtCore.Qt.PointingHandCursor)
            self.btn_add_new.clicked.connect(self._trigger_add_new)
            top.addWidget(self.btn_add_new)
            QtWidgets.QShortcut(QtGui.QKeySequence("F3"), self, activated=self._trigger_add_new)

        vbox.addLayout(top)

        self.table = QtWidgets.QTableWidget(0, len(headers))
        self.table.setHorizontalHeaderLabels(headers)
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QtWidgets.QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        for ci in range(len(headers)):
            mode = QtWidgets.QHeaderView.Stretch if ci == 1 or len(headers) == 1 else QtWidgets.QHeaderView.ResizeToContents
            self.table.horizontalHeader().setSectionResizeMode(ci, mode)
        self.table.doubleClicked.connect(self._accept_current)
        vbox.addWidget(self.table, 1)

        btn_row = QtWidgets.QHBoxLayout()
        self.lbl_count = QtWidgets.QLabel("0 kayıt")
        self.lbl_count.setStyleSheet("font-size: 11px; font-weight: bold; color: #334155;")
        btn_row.addWidget(self.lbl_count)
        if self._on_add_new is not None:
            btn_add = QtWidgets.QPushButton(add_new_label)
            btn_add.clicked.connect(self._trigger_add_new)
            btn_row.addWidget(btn_add)
        btn_row.addStretch()
        btn_ok = QtWidgets.QPushButton("✔ Seç [Enter]")
        btn_ok.setObjectName("PrimaryBtn")
        btn_ok.setDefault(True)
        btn_ok.clicked.connect(self._accept_current)
        btn_cancel = QtWidgets.QPushButton("Vazgeç [Esc]")
        btn_cancel.clicked.connect(self.reject)
        btn_row.addWidget(btn_ok)
        btn_row.addWidget(btn_cancel)
        vbox.addLayout(btn_row)

        self.txt_ara.installEventFilter(self)
        self.table.installEventFilter(self)
        self._filter_rows("")
        self.txt_ara.setFocus()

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

    def _trigger_add_new(self) -> None:
        if self._on_add_new is None:
            return
        res = self._on_add_new()
        if res is not None:
            self.selected_data = res
            self.accept()

    def update_items(self, new_items: list[tuple[Any, list[str]]]) -> None:
        self._items = list(new_items)
        self._filter_rows(self.txt_ara.text())

    def _filter_rows(self, text: str) -> None:
        from zirvepardus.ui.erp_forms.pickers import smart_match

        q = text.strip()
        filtered = [
            (data, cols)
            for data, cols in self._items
            if smart_match(q, *cols)
        ]
        self.table.setRowCount(len(filtered))
        for r, (data, cols) in enumerate(filtered):
            for c, val in enumerate(cols):
                it = QtWidgets.QTableWidgetItem(str(val))
                if c == 0:
                    it.setData(QtCore.Qt.UserRole, data)
                self.table.setItem(r, c, it)
        if hasattr(self, "lbl_count"):
            self.lbl_count.setText(f"{len(filtered)} kayıt")
        if filtered:
            self.table.selectRow(0)

    def _accept_current(self) -> None:
        r = self.table.currentRow()
        if r < 0 or not self.table.item(r, 0):
            return
        self.selected_data = self.table.item(r, 0).data(QtCore.Qt.UserRole)
        self.accept()


def attach_hesap_picker(
    line_edit: QtWidgets.QLineEdit,
    repo: Repository,
    firma_id: int,
    parent: QtWidgets.QWidget | None = None,
) -> QtWidgets.QWidget:
    """QLineEdit yanına QCompleter + Canlı Hesap Adı doğrulamalı Tekdüzen Hesap Planı [🔍 / F1] seçici ekler."""
    box = QtWidgets.QWidget()
    hl = QtWidgets.QHBoxLayout(box)
    hl.setContentsMargins(0, 0, 0, 0)
    hl.setSpacing(4)
    hl.addWidget(line_edit, 1)

    hesaplar = repo.list_hesap_plani(firma_id, sadece_detay=True)
    comp_items = [f"{h['kod']} — {h['ad']}" for h in hesaplar]
    completer = QtWidgets.QCompleter(comp_items, line_edit)
    completer.setCaseSensitivity(QtCore.Qt.CaseInsensitive)
    completer.setFilterMode(QtCore.Qt.MatchContains)
    line_edit.setCompleter(completer)

    def _on_comp(text: str) -> None:
        kod = text.split(" — ")[0].strip()
        QtCore.QTimer.singleShot(0, lambda k=kod: line_edit.setText(k))

    completer.activated[str].connect(_on_comp)

    btn = QtWidgets.QPushButton("🔍")
    btn.setToolTip("Hesap Planından Seç [F1]")
    btn.setMaximumWidth(30)
    btn.setCursor(QtCore.Qt.PointingHandCursor)

    lbl_hesap_ad = QtWidgets.QLabel("")
    lbl_hesap_ad.setVisible(False)
    box.lbl_hesap_ad = lbl_hesap_ad  # type: ignore[attr-defined]

    def _sync_hesap_label(txt: str) -> None:
        kod = txt.strip()
        if not kod:
            lbl_hesap_ad.clear()
            lbl_hesap_ad.setVisible(False)
            return
        h = repo.get_hesap(firma_id, kod)
        if h:
            lbl_hesap_ad.setText(f"✓ {h['ad']}")
            lbl_hesap_ad.setStyleSheet(
                "background: #ECFDF5; color: #065F46; border: 1px solid #6EE7B7; "
                "border-radius: 3px; padding: 2px 6px; font-size: 10.5px; font-weight: bold;"
            )
        else:
            lbl_hesap_ad.setText("⚠ Tanımsız")
            lbl_hesap_ad.setStyleSheet(
                "background: #FEF2F2; color: #B91C1C; border: 1px solid #FCA5A5; "
                "border-radius: 3px; padding: 2px 6px; font-size: 10.5px; font-weight: bold;"
            )
        lbl_hesap_ad.setVisible(True)

    line_edit.textChanged.connect(_sync_hesap_label)
    _sync_hesap_label(line_edit.text())

    def _pick() -> None:
        if line_edit.isReadOnly() or not line_edit.isEnabled():
            return
        dlg = HesapRehberiDialog(
            repo,
            firma_id,
            baslangic_arama=line_edit.text().strip(),
            parent=parent or line_edit.window(),
        )
        if dlg.exec_() == QtWidgets.QDialog.Accepted and dlg.secilen_hesap:
            line_edit.setText(str(dlg.secilen_hesap.get("kod") or dlg.secilen_hesap.get("hesap_kodu") or ""))

    btn.clicked.connect(_pick)
    QtWidgets.QShortcut(QtGui.QKeySequence("F1"), line_edit, _pick, context=QtCore.Qt.WidgetShortcut)
    hl.addWidget(btn)
    hl.addWidget(lbl_hesap_ad)
    return box


def attach_combo_picker(
    combo: QtWidgets.QComboBox,
    title: str,
    headers: list[str] | None = None,
    rows_fn: Callable[[], list[tuple[Any, list[str]]]] | None = None,
    parent: QtWidgets.QWidget | None = None,
    on_add_new: Callable[[], Any] | None = None,
    add_new_label: str = "➕ Yeni Ekle [F3]",
) -> QtWidgets.QWidget:
    """QComboBox yanına aranabilir Item Picker [🔍 / F1] butonu ekler."""
    box = QtWidgets.QWidget()
    hl = QtWidgets.QHBoxLayout(box)
    hl.setContentsMargins(0, 0, 0, 0)
    hl.setSpacing(3)
    hl.addWidget(combo, 1)

    btn = QtWidgets.QPushButton("🔍")
    btn.setToolTip(f"{title} [F1]")
    btn.setMaximumWidth(30)
    btn.setCursor(QtCore.Qt.PointingHandCursor)

    def _pick() -> None:
        if not combo.isEnabled():
            return
        if rows_fn is not None:
            items = rows_fn()
            hdrs = headers or ["Kod", "Ad / Açıklama"]
        else:
            items = [(combo.itemData(i), [combo.itemText(i)]) for i in range(combo.count())]
            hdrs = headers or ["Seçenek"]
        dlg = ItemPickerDialog(
            title,
            hdrs,
            items,
            parent=parent or combo.window(),
            on_add_new=on_add_new,
            add_new_label=add_new_label,
        )
        if dlg.exec_() == QtWidgets.QDialog.Accepted:
            sel = dlg.selected_data
            if sel is not None:
                # Önce mevcut comboda ara
                idx = combo.findData(sel)
                if idx < 0 and isinstance(sel, dict) and "id" in sel:
                    for i in range(combo.count()):
                        d = combo.itemData(i)
                        if isinstance(d, dict) and d.get("id") == sel.get("id"):
                            idx = i
                            break
                        elif d == sel.get("id"):
                            idx = i
                            break
                elif idx < 0 and isinstance(sel, (int, str)):
                    for i in range(combo.count()):
                        d = combo.itemData(i)
                        if isinstance(d, dict) and (d.get("id") == sel or d.get("kod") == sel):
                            idx = i
                            break
                        elif d == sel:
                            idx = i
                            break

                if idx >= 0:
                    combo.setCurrentIndex(idx)
                elif rows_fn is not None:
                    # Yeni eklenen öğe combo'da yoksa listeyi yenileyip seç
                    combo.blockSignals(True)
                    combo.clear()
                    for c_val, c_cols in rows_fn():
                        combo.addItem(c_cols[0] if len(c_cols) == 1 else f"{c_cols[0]} - {c_cols[1]}", c_val)
                    combo.blockSignals(False)
                    # Tekrar ara
                    new_idx = combo.findData(sel)
                    if new_idx < 0 and isinstance(sel, dict) and "id" in sel:
                        for i in range(combo.count()):
                            d = combo.itemData(i)
                            if isinstance(d, dict) and d.get("id") == sel.get("id"):
                                new_idx = i
                                break
                            elif d == sel.get("id"):
                                new_idx = i
                                break
                    elif new_idx < 0 and isinstance(sel, (int, str)):
                        for i in range(combo.count()):
                            d = combo.itemData(i)
                            if isinstance(d, dict) and (d.get("id") == sel or d.get("kod") == sel):
                                new_idx = i
                                break
                            elif d == sel:
                                new_idx = i
                                break
                    if new_idx >= 0:
                        combo.setCurrentIndex(new_idx)
                        combo.currentIndexChanged.emit(new_idx)

                # Parent widget refresh_all / _on_cari_changed vb. varsa tetikle
                p_win = parent or combo.window()
                if p_win and hasattr(p_win, "_on_cari_changed") and "cari" in title.lower():
                    try:
                        p_win._on_cari_changed()
                    except Exception:
                        pass
                if p_win and hasattr(p_win, "refresh_all") and on_add_new is not None:
                    # Yeni kayıt eklendiyse ekran listelerini ve filtreleri yenile
                    try:
                        p_win.refresh_all()
                        # Eğer combo sıfırlandıysa tekrar seç
                        idx_after = combo.findData(sel)
                        if idx_after >= 0:
                            combo.setCurrentIndex(idx_after)
                    except Exception:
                        pass

    btn.clicked.connect(_pick)
    QtWidgets.QShortcut(QtGui.QKeySequence("F1"), combo, _pick, context=QtCore.Qt.WidgetShortcut)
    hl.addWidget(btn)
    return box

