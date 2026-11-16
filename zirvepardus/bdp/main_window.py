"""GİB Beyanname Düzenleme Programı (BDP) Ana Penceresi."""

from __future__ import annotations

from datetime import date, datetime
import json
import os
from pathlib import Path
from typing import Any

from PyQt5 import QtCore, QtGui, QtWidgets

from zirvepardus.bdp.models import (
    BEYANNAME_TURLERI,
    BdpDeclaration,
    BdpManager,
    BdpPackage,
    yukle_beyanname_kod_listeleri,
)
from zirvepardus.bdp.official_form import OfficialFormWidget, form_var_mi
from zirvepardus.bdp.packaging_dialog import BdpPackagingDialog
from zirvepardus.bdp.styles import BDP_STYLE
from zirvepardus.db.repository import Repository, fmt_money
from zirvepardus.ui.widgets import HtmlReportDialog


def _donem_metni(decl: BdpDeclaration) -> str:
    if decl.donem_tip == "AYLIK":
        return f"{decl.donem_yil}/{decl.donem_ay:02d}"
    if decl.donem_tip == "CEYREK":
        return f"{decl.donem_yil} Q{decl.donem_ceyrek}"
    return str(decl.donem_yil)


def _load_yayim_tarihleri() -> dict[str, str]:
    """gecerliBeyannameler.xml içerisinden aktif beyannamelerin yayım tarihlerini okur."""
    dates: dict[str, str] = {}
    for base in [Path("ebyn"), Path("/opt/ebyn"), Path(__file__).resolve().parent.parent.parent / "ebyn"]:
        xml_p = base / "gecerliBeyannameler.xml"
        if xml_p.exists():
            try:
                import xml.etree.ElementTree as ET
                tree = ET.parse(xml_p)
                for el in tree.getroot():
                    k = (el.findtext("kod") or "").strip()
                    y = (el.findtext("yayimTarihi") or "").strip()
                    kald = (el.findtext("kaldirilisTarihi") or "").strip()
                    if kald:
                        continue
                    if k and k not in dates:
                        dates[k] = y
                if dates:
                    break
            except Exception:
                pass
    return dates


class BdpNewDeclarationDialog(QtWidgets.QDialog):
    """Yeni Beyanname Açma Seçim Penceresi.

    Resmî GİB BDP 'BeyannameTipleriListesiDlg' ekranının birebir aynısıdır:
    - 604x420 piksel boyut
    - Kodu, Kullanıma Başlama Tarihi, Adı sütunlu JTable tablosu
    - Çift tıklama ile seçim
    - Alt panelde dönem ve aktarım ayarları
    """

    def __init__(self, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Lütfen Beyanname Tipini Seçiniz")
        self.setStyleSheet(BDP_STYLE)
        self.setWindowModality(QtCore.Qt.WindowModal if parent else QtCore.Qt.ApplicationModal)
        self.resize(604, 420)
        self.setMinimumWidth(500)
        self.setMinimumHeight(360)

        vbox = QtWidgets.QVBoxLayout(self)
        vbox.setContentsMargins(8, 8, 8, 8)
        vbox.setSpacing(6)

        # Tablo: Resmî GİB BDP BeyannameTipleriTableModel (Kodu, Kullanıma Başlama Tarihi, Adı)
        self.tbl_tipler = QtWidgets.QTableWidget(0, 3)
        self.tbl_tipler.setHorizontalHeaderLabels([
            "Kodu",
            "Kullanıma Başlama Tarihi",
            "Adı",
        ])
        self.tbl_tipler.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_tipler.setSelectionMode(QtWidgets.QAbstractItemView.SingleSelection)
        self.tbl_tipler.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_tipler.setAlternatingRowColors(True)
        self.tbl_tipler.verticalHeader().setVisible(False)
        self.tbl_tipler.verticalHeader().setDefaultSectionSize(22)
        self.tbl_tipler.horizontalHeader().setStretchLastSection(True)
        self.tbl_tipler.setColumnWidth(0, 95)
        self.tbl_tipler.setColumnWidth(1, 160)
        self.tbl_tipler.itemDoubleClicked.connect(self._on_table_double_clicked)
        self.tbl_tipler.itemSelectionChanged.connect(self._on_table_selection_changed)
        vbox.addWidget(self.tbl_tipler, 1)

        # Hızlı Arama Kutusu (kullanıcı kolaylığı)
        search_box = QtWidgets.QHBoxLayout()
        search_box.setSpacing(6)
        lbl_ara = QtWidgets.QLabel("Beyanname Ara / Filtrele:")
        lbl_ara.setStyleSheet("font-weight: bold; color: #003366;")
        self.txt_ara = QtWidgets.QLineEdit()
        self.txt_ara.setPlaceholderText("Kod veya ad ile süzün...")
        self.txt_ara.textChanged.connect(self._filter_table)
        search_box.addWidget(lbl_ara)
        search_box.addWidget(self.txt_ara, 1)
        vbox.addLayout(search_box)

        # Dönem ve Aktarım Seçenekleri Paneli
        grp_donem = QtWidgets.QGroupBox("Dönem ve Aktarım Seçenekleri")
        grp_donem_layout = QtWidgets.QVBoxLayout(grp_donem)
        grp_donem_layout.setContentsMargins(8, 6, 8, 6)

        form = QtWidgets.QFormLayout()
        form.setContentsMargins(0, 0, 0, 0)
        form.setHorizontalSpacing(10)
        form.setVerticalSpacing(4)
        self._period_form = form

        # cmb_tur: Test ve API uyumluluğu için mevcut tutulur, seçim tablosuyla senkronizedir
        self.cmb_tur = QtWidgets.QComboBox()
        self.cmb_tur.setMaxVisibleItems(20)
        self.cmb_tur.setMinimumContentsLength(44)
        self.cmb_tur.setSizeAdjustPolicy(QtWidgets.QComboBox.AdjustToMinimumContentsLengthWithIcon)
        for k, v in BEYANNAME_TURLERI.items():
            self.cmb_tur.addItem(f"{v['kod']} — {v['ad']} ({v['versiyon']})", k)
        self.cmb_tur.currentIndexChanged.connect(self._on_cmb_tur_changed)
        form.addRow("Seçilen Beyanname:", self.cmb_tur)

        # Dönem yılı, ayı, çeyrek
        period_row = QtWidgets.QHBoxLayout()
        self.spn_yil = QtWidgets.QSpinBox()
        self.spn_yil.setRange(2020, 2035)
        self.spn_yil.setValue(date.today().year)
        self.spn_yil.setFixedWidth(75)

        self.cmb_ay = QtWidgets.QComboBox()
        for i in range(1, 13):
            self.cmb_ay.addItem(
                f"{i:02d} — {['Ocak','Şubat','Mart','Nisan','Mayıs','Haziran','Temmuz','Ağustos','Eylül','Ekim','Kasım','Aralık'][i-1]}",
                i,
            )
        self.cmb_ay.setCurrentIndex(max(0, date.today().month - 1))

        self.cmb_ceyrek = QtWidgets.QComboBox()
        for i in range(1, 5):
            self.cmb_ceyrek.addItem(f"{i}. Çeyrek (Q{i})", i)
        self.cmb_ceyrek.setCurrentIndex(max(0, (date.today().month - 1) // 3))

        period_row.addWidget(QtWidgets.QLabel("Yıl:"))
        period_row.addWidget(self.spn_yil)
        self.lbl_ay = QtWidgets.QLabel("Ay:")
        period_row.addWidget(self.lbl_ay)
        period_row.addWidget(self.cmb_ay)
        self.lbl_ceyrek = QtWidgets.QLabel("Dönem:")
        period_row.addWidget(self.lbl_ceyrek)
        period_row.addWidget(self.cmb_ceyrek)
        period_row.addStretch(1)
        form.addRow("Vergilendirme Dönemi:", period_row)

        self.chk_auto_import = QtWidgets.QCheckBox("Muhasebe verilerini otomatik aktar (Zirve Pardus Entegrasyonu)")
        self.chk_auto_import.setToolTip(
            "İşaretliyken form, Zirve Pardus muhasebe veritabanındaki bilgilerle doldurulur."
        )
        self.chk_auto_import.setChecked(True)
        form.addRow("", self.chk_auto_import)

        grp_donem_layout.addLayout(form)
        vbox.addWidget(grp_donem)

        # Alt Buton Paneli (Resmî GİB BDP BaseDialog stili: OK, Cancel)
        btns = QtWidgets.QHBoxLayout()
        btns.addStretch(1)
        self.btn_ok = QtWidgets.QPushButton("OK")
        self.btn_ok.setFixedWidth(85)
        self.btn_ok.setDefault(True)
        self.btn_ok.clicked.connect(self.accept)
        self.btn_cancel = QtWidgets.QPushButton("Cancel")
        self.btn_cancel.setFixedWidth(85)
        self.btn_cancel.clicked.connect(self.reject)
        btns.addWidget(self.btn_ok)
        btns.addWidget(self.btn_cancel)
        vbox.addLayout(btns)

        # Tabloyu doldur
        self._populate_table()
        self._update_period_controls()

    def windowTitle(self) -> str:
        # Test uyumluluğu ve resmî başlık desteği
        return super().windowTitle()

    def minimumWidth(self) -> int:
        return max(super().minimumWidth(), 500)

    def _populate_table(self) -> None:
        dates = _load_yayim_tarihleri()
        self.tbl_tipler.setRowCount(0)
        # Kodlara göre sırala
        sorted_keys = sorted(BEYANNAME_TURLERI.keys())
        for row, k in enumerate(sorted_keys):
            info = BEYANNAME_TURLERI[k]
            kod = info.get("kod", k)
            yayim = dates.get(kod, "01.01.2026")
            ad = info.get("ad", "")

            self.tbl_tipler.insertRow(row)
            item_kod = QtWidgets.QTableWidgetItem(kod)
            item_kod.setData(QtCore.Qt.UserRole, k)
            item_tarih = QtWidgets.QTableWidgetItem(yayim)
            item_ad = QtWidgets.QTableWidgetItem(ad)

            self.tbl_tipler.setItem(row, 0, item_kod)
            self.tbl_tipler.setItem(row, 1, item_tarih)
            self.tbl_tipler.setItem(row, 2, item_ad)

        # İlk satırı seçili yap
        if self.tbl_tipler.rowCount() > 0:
            self.tbl_tipler.selectRow(0)

    def _filter_table(self, query: str) -> None:
        q = query.strip().lower()
        for r in range(self.tbl_tipler.rowCount()):
            kod = (self.tbl_tipler.item(r, 0).text() if self.tbl_tipler.item(r, 0) else "").lower()
            ad = (self.tbl_tipler.item(r, 2).text() if self.tbl_tipler.item(r, 2) else "").lower()
            match = not q or (q in kod or q in ad)
            self.tbl_tipler.setRowHidden(r, not match)

    def _on_table_selection_changed(self) -> None:
        selected = self.tbl_tipler.selectedItems()
        if not selected:
            return
        row = selected[0].row()
        item_kod = self.tbl_tipler.item(row, 0)
        if item_kod:
            tur_key = item_kod.data(QtCore.Qt.UserRole) or item_kod.text()
            idx = self.cmb_tur.findData(tur_key)
            if idx >= 0 and self.cmb_tur.currentIndex() != idx:
                self.cmb_tur.blockSignals(True)
                self.cmb_tur.setCurrentIndex(idx)
                self.cmb_tur.blockSignals(False)
                self._update_period_controls()

    def _on_cmb_tur_changed(self) -> None:
        tur_key = self.cmb_tur.currentData()
        for r in range(self.tbl_tipler.rowCount()):
            item = self.tbl_tipler.item(r, 0)
            if item and (item.data(QtCore.Qt.UserRole) == tur_key or item.text() == tur_key):
                self.tbl_tipler.blockSignals(True)
                self.tbl_tipler.selectRow(r)
                self.tbl_tipler.blockSignals(False)
                break
        self._update_period_controls()

    def _on_table_double_clicked(self, item: QtWidgets.QTableWidgetItem) -> None:
        self.accept()

    def _update_period_controls(self) -> None:
        tur = self.cmb_tur.currentData()
        donem_tip = BEYANNAME_TURLERI.get(tur, {}).get("donem_tip", "AYLIK")
        is_aylik = donem_tip == "AYLIK"
        is_ceyrek = donem_tip == "CEYREK"

        self.cmb_ay.setVisible(is_aylik)
        self.lbl_ay.setVisible(is_aylik)
        self.cmb_ceyrek.setVisible(is_ceyrek)
        self.lbl_ceyrek.setVisible(is_ceyrek)



class BdpOfficialDialog(QtWidgets.QDialog):
    """Resmî BDP iletişim kutusunu (Mükellefler, Düzenleyen) resmî yerleşimle gösterir."""

    def __init__(self, form_adi: str, baslik: str, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(baslik)
        self.setStyleSheet(BDP_STYLE)
        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.form = OfficialFormWidget(form_adi)
        lay.addWidget(self.form)
        genislik, yukseklik = self.form.icerik_boyutu()
        self.setFixedSize(genislik, yukseklik)


class BdpGenericDataEditor(QtWidgets.QWidget):
    """Genel beyanname taslak alanlarını anahtar-değer tablosunda düzenler."""

    def __init__(self, baslik: str, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QtWidgets.QVBoxLayout(self)
        layout.addWidget(QtWidgets.QLabel(
            "Bu genel alanlar yerel taslak içindir. Beyanname türüne özgü resmi alan ve şema "
            "doğrulaması bu tür için henüz tanımlı değildir."
        ))

        self.table = QtWidgets.QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels(["Alan anahtarı", "Değer"])
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.table.setEditTriggers(
            QtWidgets.QAbstractItemView.DoubleClicked
            | QtWidgets.QAbstractItemView.EditKeyPressed
            | QtWidgets.QAbstractItemView.AnyKeyPressed
        )
        group = QtWidgets.QGroupBox(baslik)
        group_layout = QtWidgets.QVBoxLayout(group)
        group_layout.addWidget(self.table)

        buttons = QtWidgets.QHBoxLayout()
        add_button = QtWidgets.QPushButton("Alan Ekle")
        add_button.clicked.connect(self._add_row)
        remove_button = QtWidgets.QPushButton("Seçili Alanı Sil")
        remove_button.clicked.connect(self._remove_rows)
        buttons.addWidget(add_button)
        buttons.addWidget(remove_button)
        buttons.addStretch(1)
        group_layout.addLayout(buttons)
        layout.addWidget(group)

    def set_data(self, data: dict[str, Any]) -> None:
        self.table.setRowCount(0)
        for key, value in data.items():
            row = self.table.rowCount()
            self.table.insertRow(row)
            self.table.setItem(row, 0, QtWidgets.QTableWidgetItem(str(key)))
            self.table.setItem(row, 1, QtWidgets.QTableWidgetItem(json.dumps(value, ensure_ascii=False)))

    def get_data(self) -> dict[str, Any]:
        data: dict[str, Any] = {}
        for row in range(self.table.rowCount()):
            key_item = self.table.item(row, 0)
            value_item = self.table.item(row, 1)
            key = key_item.text().strip() if key_item else ""
            if not key:
                continue
            raw_value = value_item.text().strip() if value_item else ""
            try:
                value = json.loads(raw_value)
            except json.JSONDecodeError:
                value = raw_value
            data[key] = value
        return data

    def _add_row(self) -> None:
        row = self.table.rowCount()
        self.table.insertRow(row)
        self.table.setItem(row, 0, QtWidgets.QTableWidgetItem(""))
        self.table.setItem(row, 1, QtWidgets.QTableWidgetItem(""))
        self.table.setCurrentCell(row, 0)
        self.table.editItem(self.table.item(row, 0))

    def _remove_rows(self) -> None:
        for row in sorted({index.row() for index in self.table.selectedIndexes()}, reverse=True):
            self.table.removeRow(row)


class BdpAnnexEditor(QtWidgets.QWidget):
    """Ek ve kod seçimi satırlarını düzenler."""

    def __init__(self, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QtWidgets.QVBoxLayout(self)
        layout.addWidget(QtWidgets.QLabel(
            "Bu seçimler taslağa eklenir; eklerin XML yapısı GİB şemasıyla doğrulanmaz."
        ))
        self.table = QtWidgets.QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["Kod listesi", "Seçilen kod", "Alanlar (JSON)"])
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        layout.addWidget(self.table)

        buttons = QtWidgets.QHBoxLayout()
        add_button = QtWidgets.QPushButton("Satır Ekle")
        add_button.clicked.connect(self._add_row)
        remove_button = QtWidgets.QPushButton("Seçili Satırı Sil")
        remove_button.clicked.connect(self._remove_rows)
        buttons.addWidget(add_button)
        buttons.addWidget(remove_button)
        buttons.addStretch(1)
        layout.addLayout(buttons)

    def set_data(self, entries: list[dict[str, Any]]) -> None:
        self.table.setRowCount(0)
        for entry in entries:
            row = self.table.rowCount()
            self.table.insertRow(row)
            code = entry.get("kod", "")
            details = {key: value for key, value in entry.items() if key != "kod"}
            self.table.setItem(row, 0, QtWidgets.QTableWidgetItem(str(entry.get("liste", ""))))
            self.table.setItem(row, 1, QtWidgets.QTableWidgetItem(str(code)))
            self.table.setItem(row, 2, QtWidgets.QTableWidgetItem(json.dumps(details, ensure_ascii=False)))

    def get_data(self) -> list[dict[str, Any]]:
        entries: list[dict[str, Any]] = []
        for row in range(self.table.rowCount()):
            liste = self.table.item(row, 0)
            kod = self.table.item(row, 1)
            ayrintilar = self.table.item(row, 2)
            liste_text = liste.text().strip() if liste else ""
            kod_text = kod.text().strip() if kod else ""
            ayrinti_text = ayrintilar.text().strip() if ayrintilar else ""
            if not any((liste_text, kod_text, ayrinti_text)):
                continue
            try:
                details = json.loads(ayrinti_text) if ayrinti_text else {}
            except json.JSONDecodeError:
                details = {"deger": ayrinti_text}
            entry: dict[str, Any] = {"liste": liste_text, "kod": kod_text}
            if isinstance(details, dict):
                entry.update(details)
            else:
                entry["deger"] = details
            entries.append(entry)
        return entries

    def add_lookup_choice(self, group: str, record: dict[str, str]) -> None:
        code = next(
            (value for key, value in record.items() if key.lower() in {"kod", "id", "turkodu", "oran"}),
            "",
        )
        row = self.table.rowCount()
        self.table.insertRow(row)
        self.table.setItem(row, 0, QtWidgets.QTableWidgetItem(group))
        self.table.setItem(row, 1, QtWidgets.QTableWidgetItem(code))
        self.table.setItem(row, 2, QtWidgets.QTableWidgetItem(json.dumps(record, ensure_ascii=False)))

    def _add_row(self) -> None:
        row = self.table.rowCount()
        self.table.insertRow(row)
        for column in range(self.table.columnCount()):
            self.table.setItem(row, column, QtWidgets.QTableWidgetItem(""))
        self.table.setCurrentCell(row, 0)
        self.table.editItem(self.table.item(row, 0))

    def _remove_rows(self) -> None:
        for row in sorted({index.row() for index in self.table.selectedIndexes()}, reverse=True):
            self.table.removeRow(row)


class BdpLookupEditor(QtWidgets.QWidget):
    """Beyanname sürümünün resmî kod listelerinde arama ve seçim sağlar."""

    choice_selected = QtCore.pyqtSignal(str, dict)

    def __init__(self, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QtWidgets.QVBoxLayout(self)
        self.cmb_group = QtWidgets.QComboBox()
        self.txt_search = QtWidgets.QLineEdit()
        self.txt_search.setPlaceholderText("Kod veya açıklamada ara")
        filters = QtWidgets.QHBoxLayout()
        filters.addWidget(self.cmb_group, 1)
        filters.addWidget(self.txt_search, 2)
        layout.addLayout(filters)

        self.table = QtWidgets.QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["Kod", "Açıklama", "Kayıt"])
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.table.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.table)

        self.btn_add = QtWidgets.QPushButton("Seçili Kodu Ekler'e Ekle")
        layout.addWidget(self.btn_add)
        self.cmb_group.currentIndexChanged.connect(self._refresh_table)
        self.txt_search.textChanged.connect(self._refresh_table)
        self.btn_add.clicked.connect(self._emit_selected)
        self.table.itemDoubleClicked.connect(self._emit_selected)
        self._groups: dict[str, list[dict[str, str]]] = {}

    def set_lists(self, groups: dict[str, list[dict[str, str]]]) -> None:
        self._groups = groups
        self.cmb_group.blockSignals(True)
        self.cmb_group.clear()
        self.cmb_group.addItems(list(groups))
        self.cmb_group.blockSignals(False)
        self.cmb_group.setEnabled(bool(groups))
        self.txt_search.setEnabled(bool(groups))
        self.btn_add.setEnabled(bool(groups))
        self._refresh_table()

    def _refresh_table(self) -> None:
        group = self.cmb_group.currentText()
        needle = self.txt_search.text().casefold().strip()
        records = self._groups.get(group, [])
        self.table.setRowCount(0)
        for record in records:
            rendered = json.dumps(record, ensure_ascii=False)
            if needle and needle not in rendered.casefold():
                continue
            code = next(
                (value for key, value in record.items() if key.lower() in {"kod", "id", "turkodu", "oran"}),
                "",
            )
            description = next(
                (
                    value
                    for key, value in record.items()
                    if key.lower() in {"ad", "adi", "aciklama", "tanimi", "text"}
                ),
                "",
            )
            row = self.table.rowCount()
            self.table.insertRow(row)
            self.table.setItem(row, 0, QtWidgets.QTableWidgetItem(code))
            self.table.setItem(row, 1, QtWidgets.QTableWidgetItem(description))
            details_item = QtWidgets.QTableWidgetItem(rendered)
            details_item.setData(QtCore.Qt.UserRole, record)
            self.table.setItem(row, 2, details_item)

    def _emit_selected(self) -> None:
        row = self.table.currentRow()
        group = self.cmb_group.currentText()
        if row < 0 or not group:
            return
        details_item = self.table.item(row, 2)
        if not details_item:
            return
        record = details_item.data(QtCore.Qt.UserRole)
        if not isinstance(record, dict):
            return
        self.choice_selected.emit(group, record)


class BdpMainWindow(QtWidgets.QMainWindow):
    """GİB Beyanname Düzenleme Programı (BDP) Ana Pencere Uygulaması."""

    def __init__(self, repo: Repository | None = None, firma_id: int | None = None, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self.repo = repo or Repository()
        self.manager = BdpManager(self.repo)

        if firma_id is not None:
            self.firma_id = firma_id
        else:
            firmalar = self.repo.list_firmalar()
            self.firma_id = firmalar[0]["id"] if firmalar else 1

        self.setWindowTitle("Beyanname Düzenleme Programı — Eğitim Simülatörü")
        self.resize(1280, 800)
        self.setMinimumSize(900, 600)
        self.setStyleSheet(BDP_STYLE)

        self._build_menu()
        self._build_central_ui()
        self._build_statusbar()

        # Başlangıçta aktif beyanname varsa yükle, yoksa karşılama ekranı göster
        self._show_welcome_or_editor()

    def set_firma_id(self, firma_id: int) -> None:
        self.firma_id = firma_id
        if self.manager.active_declaration:
            self.manager.active_declaration.firma_id = firma_id

    # ------------------------------------------------------------------
    # MENÜ
    # ------------------------------------------------------------------
    def _build_menu(self) -> None:
        mb = self.menuBar()

        # Resmî BDP (bdp_mf) menü yapısı: Dosya / Kayıtlar / Paketleme / Yardım
        m_dosya = mb.addMenu("&Dosya")
        m_dosya.addAction("&Yeni", self._action_new, QtGui.QKeySequence("Ctrl+N"))
        m_dosya.addAction("Yeni (7440 Matrah Artırımı)", lambda: self._action_unavailable_new("7440 Matrah Artırımı"))
        m_stok = m_dosya.addMenu("Yeni (7440 Stok Beyanı)")
        for etiket in ("18 No'lu Stok Beyanı", "21 No'lu Stok Beyanı", "22 No'lu Stok Beyanı"):
            m_stok.addAction(etiket, lambda _=False, e=etiket: self._action_unavailable_new(e))
        m_dosya.addAction("Yeni (Süresi Geçmiş Beyannameler)", lambda: self._action_unavailable_new("Süresi geçmiş beyanname"))
        m_dosya.addSeparator()
        m_dosya.addAction("&Aç...", self._action_open, QtGui.QKeySequence("Ctrl+O"))
        self.menu_reopen = m_dosya.addMenu("Yeniden Aç")
        self.menu_reopen.aboutToShow.connect(self._fill_reopen_menu)
        m_dosya.addAction("Kapat", self._action_close)
        m_dosya.addSeparator()
        m_dosya.addAction("&Kaydet", self._action_save, QtGui.QKeySequence("Ctrl+S"))
        m_dosya.addSeparator()
        m_dosya.addAction("Çıkış", self.close, QtGui.QKeySequence("Ctrl+Q"))

        m_kayitlar = mb.addMenu("&Kayıtlar")
        m_kayitlar.addAction("Mükellefler", self._action_mukellefler)
        m_kayitlar.addAction("Düzenleyen", self._action_duzenleyen)

        m_paketleme = mb.addMenu("&Paketleme")
        m_paketleme.addAction("Paketleme", self._action_package, QtGui.QKeySequence("Ctrl+P"))

        m_yardim = mb.addMenu("&Yardım")
        m_yardim.addAction("Yardım", self._action_help_guide)

        # Simülatöre özgü eylemler: resmî menüde yer almaz, form alanında sağ tuş menüsüne taşındı.
        self._sim_actions: list[QtWidgets.QAction] = []
        for etiket, slot, key in (
            ("Formu Sıfırla", self._action_reset_form, None),
            ("Örnek Senaryo Yükle", self._action_load_sample, "F9"),
            ("Zirve Pardus'tan Doldur", self._action_import_zirve, "F8"),
            ("Yerel Ön Kontrol", self._action_validate, "F7"),
            ("Taslak XML'i Göster", self._action_view_xml, None),
            ("Taslağı JSON Olarak Dışa Aktar...", self._action_export_draft_json, None),
            ("Taslak XML'i Dışa Aktar...", self._action_export_draft_xml, None),
            ("Yerel e-Beyanname Simülasyonunu Aç", self._action_open_ebeyanname, None),
            ("Dijital Vergi Dairesi Simülasyonu", self._action_open_dvd, None),
            ("Resmî Java BDP'yi Aç", self._action_launch_official_bdp, None),
            ("Hakkında", self._action_about, None),
        ):
            act = QtWidgets.QAction(etiket, self)
            act.triggered.connect(lambda _=False, f=slot: f())
            if key:
                act.setShortcut(QtGui.QKeySequence(key))
            self.addAction(act)
            self._sim_actions.append(act)

    def contextMenuEvent(self, event: QtGui.QContextMenuEvent) -> None:  # noqa: N802
        menu = QtWidgets.QMenu(self)
        for act in self._sim_actions:
            if act.text() == "Taslak XML'i Göster":
                menu.addSeparator()
            menu.addAction(act)
        menu.exec_(event.globalPos())

    def _action_unavailable_new(self, ad: str) -> None:
        QtWidgets.QMessageBox.information(
            self, "Beyanname Düzenleme Programı",
            f"'{ad}' beyannamesi bu eğitim simülatöründe tanımlı değildir.\n"
            "Lütfen Dosya > Yeni menüsünden bir beyanname tipi seçiniz.",
        )

    def _fill_reopen_menu(self) -> None:
        self.menu_reopen.clear()
        decls = self.manager.list_saved_declarations()
        if not decls:
            empty = self.menu_reopen.addAction("(Boş)")
            empty.setEnabled(False)
            return
        for decl in decls[:30]:
            etiket = f"{decl.dosya_adi or decl.beyan_turu} — {decl.unvan or decl.ad} ({_donem_metni(decl)})"
            self.menu_reopen.addAction(etiket, lambda _=False, d=decl: self._open_declaration_object(d))

    def _open_declaration_object(self, decl: BdpDeclaration) -> None:
        self.manager.active_declaration = decl
        self._show_welcome_or_editor()

    def _action_mukellefler(self) -> None:
        BdpOfficialDialog("_dlg_mukellef", "Mükellef Bilgileri", self).exec_()

    def _action_duzenleyen(self) -> None:
        BdpOfficialDialog("_dlg_duzenleyen", "Düzenleyen Bilgileri", self).exec_()

    def _build_statusbar(self) -> None:
        sb = self.statusBar()
        self.lbl_sb_info = QtWidgets.QLabel("Hazır")
        firma = self.repo.get_firma(self.firma_id) or {}
        firma_unvan = firma.get("unvan") or firma.get("ad") or "Mükellef seçilmedi"
        self.lbl_sb_firma = QtWidgets.QLabel(firma_unvan[:22])
        self.lbl_sb_firma.setToolTip(firma_unvan)
        self.lbl_sb_durum = QtWidgets.QLabel("Kontrol: Bekliyor")
        for label in (self.lbl_sb_firma, self.central_stack_warning, self.lbl_sb_durum):
            label.setContentsMargins(4, 0, 4, 0)
        self.lbl_sb_durum.setStyleSheet("color: #6B4E16;")
        self.central_stack_warning.setText("Eğitim simülatörü")
        self.central_stack_warning.setToolTip(
            "Resmî GİB BDP değildir. XML ve yerel kontroller GİB şema/şematronu "
            "ile doğrulanmaz; gönderim gerçek GİB portalına yapılmaz."
        )
        self.central_stack_warning.setStyleSheet("color: #6B4E16;")

        sb.addWidget(self.lbl_sb_info, 1)
        sb.addPermanentWidget(self.lbl_sb_firma)
        sb.addPermanentWidget(self.central_stack_warning)
        sb.addPermanentWidget(self.lbl_sb_durum)

    # ------------------------------------------------------------------
    # MERKEZİ ARAYÜZ (KARŞILAMA & BEYANNAME DÜZENLEME EKRANI)
    # ------------------------------------------------------------------
    def _build_central_ui(self) -> None:
        self.central_stack = QtWidgets.QStackedWidget()

        warning = QtWidgets.QLabel(
            "EĞİTİM SİMÜLATÖRÜ — Resmî GİB BDP değildir. XML ve kurallar GİB şeması/şematronu "
            "ile doğrulanmaz; portal işlemleri yerel simülasyondur."
        )
        warning.setWordWrap(False)
        warning.setToolTip(
            "Bu eğitim simülatörü resmî GİB BDP değildir. Taslak XML ve yerel kontroller "
            "GİB şema/şematronu ile doğrulanmaz."
        )
        warning.setText("Eğitim simülatörü — Resmî GİB BDP değildir")
        self.central_stack_warning = warning
        self.central_stack_container = QtWidgets.QWidget()
        central_layout = QtWidgets.QVBoxLayout(self.central_stack_container)
        central_layout.setContentsMargins(0, 0, 0, 0)
        central_layout.addWidget(self.central_stack, 1)
        self.setCentralWidget(self.central_stack_container)

        # Sayfa 0: Karşılama Ekranı
        self.page_welcome = self._build_welcome_page()
        self.central_stack.addWidget(self.page_welcome)

        # Sayfa 1: Beyanname Düzenleme Ekranı
        self.page_editor = self._build_editor_page()
        self.central_stack.addWidget(self.page_editor)

    def _build_welcome_page(self) -> QtWidgets.QWidget:
        page = QtWidgets.QWidget()
        page.setStyleSheet("background-color: #86A7CF;")
        layout = QtWidgets.QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setAlignment(QtCore.Qt.AlignCenter)

        # Resmî GİB BDP bdp_bg.jpg arka planı
        bg_path = None
        for p in [Path("ebyn/bdp_bg.jpg"), Path("/opt/ebyn/bdp_bg.jpg"), Path(__file__).resolve().parent.parent.parent / "ebyn" / "bdp_bg.jpg"]:
            if p.exists():
                bg_path = p
                break

        if bg_path and bg_path.exists():
            bg_label = QtWidgets.QLabel()
            bg_label.setAlignment(QtCore.Qt.AlignCenter)
            pix = QtGui.QPixmap(str(bg_path.resolve()))
            if not pix.isNull():
                bg_label.setPixmap(pix)
            layout.addWidget(bg_label)
        else:
            layout.setSpacing(4)
            title = QtWidgets.QLabel("e-Beyanname")
            title.setAlignment(QtCore.Qt.AlignCenter)
            title.setStyleSheet(
                "color: #243F91; font-family: 'Liberation Serif', serif; "
                "font-size: 38px; font-weight: bold; font-style: italic;"
            )
            layout.addWidget(title)

            subtitle = QtWidgets.QLabel("Beyanname Düzenleme Programı")
            subtitle.setAlignment(QtCore.Qt.AlignCenter)
            subtitle.setStyleSheet(
                "color: #243F91; font-family: 'Liberation Serif', serif; "
                "font-size: 25px; font-weight: bold; font-style: italic;"
            )
            layout.addWidget(subtitle)

        simulator_note = QtWidgets.QLabel("GİB BDP Simülatörü — Eğitim Ortamı")
        simulator_note.setAlignment(QtCore.Qt.AlignCenter)
        simulator_note.setStyleSheet("color: #1A365D; font-size: 11px; margin-top: 8px; font-weight: bold;")
        layout.addWidget(simulator_note)
        return page

    def _build_editor_page(self) -> QtWidgets.QWidget:
        page = QtWidgets.QWidget()
        vbox = QtWidgets.QVBoxLayout(page)
        vbox.setContentsMargins(6, 6, 6, 6)
        vbox.setSpacing(6)

        # Beyanname Başlık Şeridi
        self.hdr_beyan = QtWidgets.QFrame()
        self.hdr_beyan.setStyleSheet("background: #003366; color: white; border-radius: 3px; padding: 6px;")
        hl = QtWidgets.QHBoxLayout(self.hdr_beyan)
        hl.setContentsMargins(8, 2, 8, 2)

        self.lbl_aktif_beyan = QtWidgets.QLabel("BEYANNAME: KDV-1 Katma Değer Vergisi Beyannamesi 1 (Versiyon: KDV1_40)")
        self.lbl_aktif_beyan.setStyleSheet("font-weight: bold; font-size: 12px; color: #FFFFFF;")
        hl.addWidget(self.lbl_aktif_beyan)

        self.lbl_aktif_donem = QtWidgets.QLabel("Dönem: 2026 / 01 (Aylık)")
        self.lbl_aktif_donem.setStyleSheet("font-weight: bold; color: #FFA726;")
        hl.addWidget(self.lbl_aktif_donem)
        hl.addStretch(1)

        btn_kapat_hdr = QtWidgets.QPushButton("✖ Kapat")
        btn_kapat_hdr.setStyleSheet("background: #991B1B; color: white; padding: 2px 8px; font-size: 10px;")
        btn_kapat_hdr.clicked.connect(self._action_close)
        hl.addWidget(btn_kapat_hdr)

        vbox.addWidget(self.hdr_beyan)

        # Beyanname Alt Sekmeleri
        self.tabs_form = QtWidgets.QTabWidget()
        vbox.addWidget(self.tabs_form, 1)

        # Resmî BDP form görünümü (sekmeler/alanlar resmî uygulamadan çıkarılmıştır)
        self.official_form: OfficialFormWidget | None = None
        self.official_host = QtWidgets.QWidget()
        self.official_host_layout = QtWidgets.QVBoxLayout(self.official_host)
        self.official_host_layout.setContentsMargins(0, 0, 0, 0)
        self.official_host.hide()
        vbox.addWidget(self.official_host, 1)

        # Sekme 1: Genel Bilgiler
        self.tab_genel = self._build_tab_genel()
        self.tabs_form.addTab(self.tab_genel, "Genel Bilgiler")

        # Sekme 2: Matrah & Vergi
        self.tab_matrah = self._build_tab_matrah()
        self.tabs_form.addTab(self.tab_matrah, "Matrah")

        # Sekme 3: İndirimler
        self.tab_indirim = self._build_tab_indirimler()
        self.tabs_form.addTab(self.tab_indirim, "İndirimler")

        # Sekme 4: Sonuç Hesapları
        self.tab_sonuc = self._build_tab_sonuc()
        self.tabs_form.addTab(self.tab_sonuc, "Sonuç Hesapları")

        self.tab_genel_veri = QtWidgets.QWidget()
        generic_layout = QtWidgets.QVBoxLayout(self.tab_genel_veri)
        self.genel_matrah_editor = BdpGenericDataEditor("Matrah / Beyanname Alanları")
        self.genel_indirim_editor = BdpGenericDataEditor("İndirim / Mahsup Alanları")
        self.genel_data_group = QtWidgets.QWidget()
        generic_data_layout = QtWidgets.QVBoxLayout(self.genel_data_group)
        generic_data_layout.setContentsMargins(0, 0, 0, 0)
        generic_data_layout.addWidget(self.genel_matrah_editor)
        generic_data_layout.addWidget(self.genel_indirim_editor)
        generic_layout.addWidget(self.genel_data_group)
        self.ekler_group = QtWidgets.QGroupBox("Beyanname Ekleri")
        ekler_layout = QtWidgets.QVBoxLayout(self.ekler_group)
        self.ekler_editor = BdpAnnexEditor()
        ekler_layout.addWidget(self.ekler_editor)
        generic_layout.addWidget(self.ekler_group)
        self.kod_listeleri_group = QtWidgets.QGroupBox("Bu beyanname sürümü için GİB kod listeleri")
        kod_layout = QtWidgets.QVBoxLayout(self.kod_listeleri_group)
        self.kod_listeleri_editor = BdpLookupEditor()
        self.kod_listeleri_editor.choice_selected.connect(self.ekler_editor.add_lookup_choice)
        kod_layout.addWidget(self.kod_listeleri_editor)
        generic_layout.addWidget(self.kod_listeleri_group, 1)
        self.tabs_form.addTab(self.tab_genel_veri, "Ekler ve Kod Listeleri")

        # Alt Buton Çubuğu
        act_box = QtWidgets.QHBoxLayout()
        btn_val = QtWidgets.QPushButton("[F7] Yerel Ön Kontrol")
        btn_val.clicked.connect(self._action_validate)
        act_box.addWidget(btn_val)

        btn_sav = QtWidgets.QPushButton("[Ctrl+S] Kaydet")
        btn_sav.clicked.connect(self._action_save)
        act_box.addWidget(btn_sav)

        btn_pkg = QtWidgets.QPushButton("[Ctrl+P] Paketleme")
        btn_pkg.clicked.connect(self._action_package)
        act_box.addWidget(btn_pkg)

        btn_snd = QtWidgets.QPushButton("Yerel Portal Simülasyonuna Kaydet")
        btn_snd.clicked.connect(self._action_send_direct)
        act_box.addWidget(btn_snd)

        act_box.addStretch(1)
        vbox.addLayout(act_box)

        return page

    # ------------------------------------------------------------------
    # FORM SEKMELERİ
    # ------------------------------------------------------------------
    def _build_tab_genel(self) -> QtWidgets.QWidget:
        page = QtWidgets.QWidget()
        vbox = QtWidgets.QVBoxLayout(page)
        vbox.setSpacing(10)

        # İdari Bilgiler
        grp_idari = QtWidgets.QGroupBox("İdari Bilgiler")
        f_idari = QtWidgets.QFormLayout(grp_idari)
        self.txt_vergi_dairesi = QtWidgets.QLineEdit("Kızılbey Vergi Dairesi")
        self.txt_donem = QtWidgets.QLineEdit("2026 / 01")
        f_idari.addRow("Vergi Dairesi Müdürlüğü:", self.txt_vergi_dairesi)
        f_idari.addRow("Vergilendirme Dönemi:", self.txt_donem)
        vbox.addWidget(grp_idari)

        # Mükellef Bilgileri
        grp_mukellef = QtWidgets.QGroupBox("Mükellefin Kimlik ve Adres Bilgileri")
        f_muk = QtWidgets.QFormLayout(grp_mukellef)
        self.txt_vkn = QtWidgets.QLineEdit("1234567890")
        self.txt_tckn = QtWidgets.QLineEdit("")
        self.txt_unvan = QtWidgets.QLineEdit("EĞİTİM TİCARET A.Ş.")
        self.txt_tic_sicil = QtWidgets.QLineEdit("123456")
        self.txt_eposta = QtWidgets.QLineEdit("muhasebe@sirket.com.tr")
        self.txt_telefon = QtWidgets.QLineEdit("0312 123 45 67")

        f_muk.addRow("Vergi Kimlik Numarası (VKN):", self.txt_vkn)
        f_muk.addRow("T.C. Kimlik Numarası (TCKN):", self.txt_tckn)
        f_muk.addRow("Soyadı (Unvanı):", self.txt_unvan)
        f_muk.addRow("Ticaret Sicil No:", self.txt_tic_sicil)
        f_muk.addRow("E-posta Adresi:", self.txt_eposta)
        f_muk.addRow("İrtibat Telefonu:", self.txt_telefon)
        vbox.addWidget(grp_mukellef)

        # Düzenleyen SMMM / YMM Bilgileri
        grp_smmm = QtWidgets.QGroupBox("Beyannameyi Düzenleyen / Yeminli Mali Müşavir Bilgileri")
        f_smmm = QtWidgets.QFormLayout(grp_smmm)
        self.txt_duz_ad = QtWidgets.QLineEdit("SMMM MUSTAFA YILMAZ")
        self.txt_duz_vkn = QtWidgets.QLineEdit("9876543210")
        self.txt_duz_oda = QtWidgets.QLineEdit("06/12345")
        f_smmm.addRow("Meslek Mensubu Adı Soyadı:", self.txt_duz_ad)
        f_smmm.addRow("Vergi / TC Kimlik No:", self.txt_duz_vkn)
        f_smmm.addRow("Oda Sicil Numarası:", self.txt_duz_oda)
        vbox.addWidget(grp_smmm)

        vbox.addStretch(1)
        return page

    def _build_tab_matrah(self) -> QtWidgets.QWidget:
        page = QtWidgets.QWidget()
        vbox = QtWidgets.QVBoxLayout(page)
        vbox.setSpacing(10)

        grp = QtWidgets.QGroupBox("Tevkifat Uygulanmayan İşlemler (Teslim ve Hizmetler)")
        fl = QtWidgets.QFormLayout(grp)

        self.spn_m20 = QtWidgets.QDoubleSpinBox()
        self.spn_m20.setRange(0.0, 999999999.0)
        self.spn_m20.setValue(100000.0)
        self.spn_m20.setSuffix(" TL")
        self.spn_m20.valueChanged.connect(self._on_values_changed)
        self.lbl_k20 = QtWidgets.QLabel("20.000,00 TL")
        self.lbl_k20.setStyleSheet("font-weight: bold; color: #003366;")

        h20 = QtWidgets.QHBoxLayout()
        h20.addWidget(self.spn_m20, 1)
        h20.addWidget(QtWidgets.QLabel("Hesaplanan KDV (%20):"))
        h20.addWidget(self.lbl_k20)
        fl.addRow("Genel Orana Tabi İşlemler (%20):", h20)

        self.spn_m10 = QtWidgets.QDoubleSpinBox()
        self.spn_m10.setRange(0.0, 999999999.0)
        self.spn_m10.setValue(0.0)
        self.spn_m10.setSuffix(" TL")
        self.spn_m10.valueChanged.connect(self._on_values_changed)
        self.lbl_k10 = QtWidgets.QLabel("0,00 TL")
        self.lbl_k10.setStyleSheet("font-weight: bold; color: #003366;")

        h10 = QtWidgets.QHBoxLayout()
        h10.addWidget(self.spn_m10, 1)
        h10.addWidget(QtWidgets.QLabel("Hesaplanan KDV (%10):"))
        h10.addWidget(self.lbl_k10)
        fl.addRow("İndirimli Orana Tabi İşlemler (%10):", h10)

        self.spn_m1 = QtWidgets.QDoubleSpinBox()
        self.spn_m1.setRange(0.0, 999999999.0)
        self.spn_m1.setValue(0.0)
        self.spn_m1.setSuffix(" TL")
        self.spn_m1.valueChanged.connect(self._on_values_changed)
        self.lbl_k1 = QtWidgets.QLabel("0,00 TL")
        self.lbl_k1.setStyleSheet("font-weight: bold; color: #003366;")

        h1 = QtWidgets.QHBoxLayout()
        h1.addWidget(self.spn_m1, 1)
        h1.addWidget(QtWidgets.QLabel("Hesaplanan KDV (%1):"))
        h1.addWidget(self.lbl_k1)
        fl.addRow("Temel Gıda / Tarım İşlemleri (%1):", h1)

        vbox.addWidget(grp)

        # Toplam Satırı
        grp_tot = QtWidgets.QGroupBox("Matrah ve Hesaplanan KDV Toplamları")
        fl_tot = QtWidgets.QFormLayout(grp_tot)
        self.lbl_top_matrah = QtWidgets.QLabel("100.000,00 TL")
        self.lbl_top_matrah.setStyleSheet("font-size: 13px; font-weight: bold; color: #003366;")
        self.lbl_top_hesap = QtWidgets.QLabel("20.000,00 TL")
        self.lbl_top_hesap.setStyleSheet("font-size: 13px; font-weight: bold; color: #C62828;")

        fl_tot.addRow("Toplam Teslim ve Hizmet Bedeli (Matrah):", self.lbl_top_matrah)
        fl_tot.addRow("Toplam Hesaplanan Katma Değer Vergisi:", self.lbl_top_hesap)
        vbox.addWidget(grp_tot)

        vbox.addStretch(1)
        return page

    def _build_tab_indirimler(self) -> QtWidgets.QWidget:
        page = QtWidgets.QWidget()
        vbox = QtWidgets.QVBoxLayout(page)
        vbox.setSpacing(10)

        grp = QtWidgets.QGroupBox("Bu Döneme Ait İndirilecek KDV ve Önceki Dönem Devirleri")
        fl = QtWidgets.QFormLayout(grp)

        self.spn_onceki_devir = QtWidgets.QDoubleSpinBox()
        self.spn_onceki_devir.setRange(0.0, 999999999.0)
        self.spn_onceki_devir.setValue(5000.0)
        self.spn_onceki_devir.setSuffix(" TL")
        self.spn_onceki_devir.valueChanged.connect(self._on_values_changed)
        fl.addRow("Önceki Dönemden Devreden İndirilecek KDV (190):", self.spn_onceki_devir)

        self.spn_bu_donem_indir = QtWidgets.QDoubleSpinBox()
        self.spn_bu_donem_indir.setRange(0.0, 999999999.0)
        self.spn_bu_donem_indir.setValue(8000.0)
        self.spn_bu_donem_indir.setSuffix(" TL")
        self.spn_bu_donem_indir.valueChanged.connect(self._on_values_changed)
        fl.addRow("Bu Döneme Ait İndirilecek KDV (191):", self.spn_bu_donem_indir)

        self.lbl_top_indirim = QtWidgets.QLabel("13.000,00 TL")
        self.lbl_top_indirim.setStyleSheet("font-size: 13px; font-weight: bold; color: #16A34A;")
        fl.addRow("İndirimler Toplamı:", self.lbl_top_indirim)

        vbox.addWidget(grp)
        vbox.addStretch(1)
        return page

    def _build_tab_sonuc(self) -> QtWidgets.QWidget:
        page = QtWidgets.QWidget()
        vbox = QtWidgets.QVBoxLayout(page)
        vbox.setSpacing(10)

        grp = QtWidgets.QGroupBox("GİB Tahakkuk ve Sonuç Hesapları (Resmi Tarife)")
        fl = QtWidgets.QFormLayout(grp)

        self.lbl_sonuc_hesap = QtWidgets.QLabel("20.000,00 TL")
        self.lbl_sonuc_indirim = QtWidgets.QLabel("13.000,00 TL")
        self.lbl_sonuc_odenecek = QtWidgets.QLabel("7.000,00 TL")
        self.lbl_sonuc_odenecek.setStyleSheet("font-size: 15px; font-weight: bold; color: #C62828;")

        self.lbl_sonuc_devreden = QtWidgets.QLabel("0,00 TL")
        self.lbl_sonuc_devreden.setStyleSheet("font-size: 14px; font-weight: bold; color: #0284C7;")

        self.lbl_sonuc_damga = QtWidgets.QLabel("584,20 TL")
        self.lbl_sonuc_damga.setStyleSheet("font-weight: bold;")

        self.lbl_sonuc_toplam = QtWidgets.QLabel("7.584,20 TL")
        self.lbl_sonuc_toplam.setStyleSheet("font-size: 16px; font-weight: bold; color: #C62828; background: #FFF9C4; padding: 4px;")

        fl.addRow("Hesaplanan KDV:", self.lbl_sonuc_hesap)
        fl.addRow("İndirimler Toplamı:", self.lbl_sonuc_indirim)
        fl.addRow("👉 ÖDENMESİ GEREKEN KDV:", self.lbl_sonuc_odenecek)
        fl.addRow("👉 SONRAKİ DÖNEME DEVREDEN KDV:", self.lbl_sonuc_devreden)
        fl.addRow("Damga Vergisi (Beyanname Harcı):", self.lbl_sonuc_damga)
        fl.addRow("ÖDENECEK TOPLAM TAHAKKUK:", self.lbl_sonuc_toplam)

        vbox.addWidget(grp)
        vbox.addStretch(1)
        return page

    # ------------------------------------------------------------------
    # CANLI HESAPLAMA VE DEĞİŞİKLİKLER
    # ------------------------------------------------------------------
    def _on_values_changed(self) -> None:
        decl = self.manager.active_declaration
        if not decl or decl.beyan_turu != "KDV1":
            return

        m20 = self.spn_m20.value()
        m10 = self.spn_m10.value()
        m1 = self.spn_m1.value()

        decl.matrah_data["matrah_20"] = m20
        decl.matrah_data["matrah_10"] = m10
        decl.matrah_data["matrah_1"] = m1

        decl.indirim_data["onceki_devir"] = self.spn_onceki_devir.value()
        decl.indirim_data["bu_donem_indirilecek"] = self.spn_bu_donem_indir.value()

        decl.calculate_results()
        self._update_editor_labels(decl)

    def _update_editor_labels(self, decl: BdpDeclaration) -> None:
        k20 = decl.matrah_data.get("kdv_20", 0.0)
        k10 = decl.matrah_data.get("kdv_10", 0.0)
        k1 = decl.matrah_data.get("kdv_1", 0.0)

        self.lbl_k20.setText(f"{fmt_money(k20)} TL")
        self.lbl_k10.setText(f"{fmt_money(k10)} TL")
        self.lbl_k1.setText(f"{fmt_money(k1)} TL")

        self.lbl_top_matrah.setText(f"{fmt_money(decl.matrah_data.get('toplam_matrah', 0.0))} TL")
        self.lbl_top_hesap.setText(f"{fmt_money(decl.matrah_data.get('hesaplanan_kdv', 0.0))} TL")

        self.lbl_top_indirim.setText(f"{fmt_money(decl.indirim_data.get('toplam_indirim', 0.0))} TL")

        self.lbl_sonuc_hesap.setText(f"{fmt_money(decl.sonuc_data.get('hesaplanan_kdv', 0.0))} TL")
        self.lbl_sonuc_indirim.setText(f"{fmt_money(decl.sonuc_data.get('toplam_indirim', 0.0))} TL")
        self.lbl_sonuc_odenecek.setText(f"{fmt_money(decl.sonuc_data.get('odenecek_vergi', 0.0))} TL")
        self.lbl_sonuc_devreden.setText(f"{fmt_money(decl.sonuc_data.get('devreden_vergi', 0.0))} TL")
        self.lbl_sonuc_damga.setText(f"{fmt_money(decl.sonuc_data.get('damga_vergisi', 584.20))} TL")
        self.lbl_sonuc_toplam.setText(f"{fmt_money(decl.sonuc_data.get('toplam_tahakkuk', 0.0))} TL")

    def _sync_fields_from_declaration(self, decl: BdpDeclaration) -> None:
        """Model verilerini arayüz giriş kutularına yansıtır."""
        metadata = BEYANNAME_TURLERI.get(decl.beyan_turu, {})
        self.lbl_aktif_beyan.setText(
            f"BEYANNAME: {decl.beyan_turu} — {metadata.get('ad', '')} (Versiyon: {decl.versiyon})"
        )
        donem = _donem_metni(decl)
        self.lbl_aktif_donem.setText(f"Dönem: {donem} ({decl.donem_tip})")
        is_kdv1_editor = decl.beyan_turu == "KDV1"
        for index in range(4):
            self.tabs_form.setTabVisible(index, is_kdv1_editor)
        self.tabs_form.setTabVisible(4, True)
        self.genel_data_group.setVisible(not is_kdv1_editor)
        self.ekler_group.setVisible(True)
        self.kod_listeleri_group.setVisible(True)

        self.txt_vergi_dairesi.setText(decl.vergi_dairesi)
        self.txt_donem.setText(donem)
        self.txt_vkn.setText(decl.vergi_no)
        self.txt_tckn.setText(decl.tc_kimlik_no)
        self.txt_unvan.setText(decl.unvan)
        self.txt_tic_sicil.setText(decl.ticaret_sicil_no)
        self.txt_eposta.setText(decl.eposta)
        self.txt_telefon.setText(decl.telefon)

        self.txt_duz_ad.setText(decl.duzenleyen_ad_soyad)
        self.txt_duz_vkn.setText(decl.duzenleyen_vkn)
        self.txt_duz_oda.setText(decl.duzenleyen_oda_sicil)

        self.genel_matrah_editor.set_data(decl.matrah_data)
        self.genel_indirim_editor.set_data(decl.indirim_data)
        self.ekler_editor.set_data(decl.ekler_data)
        kod_listeleri = yukle_beyanname_kod_listeleri(decl.beyan_turu, decl.versiyon)
        self.kod_listeleri_editor.set_lists(kod_listeleri)
        self.kod_listeleri_group.setTitle(
            "Bu beyanname sürümü için GİB kod listeleri"
            if kod_listeleri
            else "Bu sürüm için yerel kod listesi bulunamadı"
        )
        self.spn_m20.setValue(float(decl.matrah_data.get("matrah_20", 0.0)))
        self.spn_m10.setValue(float(decl.matrah_data.get("matrah_10", 0.0)))
        self.spn_m1.setValue(float(decl.matrah_data.get("matrah_1", 0.0)))

        self.spn_onceki_devir.setValue(float(decl.indirim_data.get("onceki_devir", 0.0)))
        self.spn_bu_donem_indir.setValue(float(decl.indirim_data.get("bu_donem_indirilecek", 0.0)))

        decl.calculate_results()
        self._update_editor_labels(decl)
        self._load_official_form(decl)

    def _load_official_form(self, decl: BdpDeclaration) -> None:
        """Beyanname türünün resmî BDP formunu (varsa) yükler ve eski düzenleyicinin yerine gösterir."""
        if self.official_form is not None:
            self.official_host_layout.removeWidget(self.official_form)
            self.official_form.deleteLater()
            self.official_form = None
        if not form_var_mi(decl.beyan_turu):
            self.official_host.hide()
            self.hdr_beyan.show()
            self.tabs_form.show()
            return
        form = OfficialFormWidget(decl.beyan_turu, decl.donem_tip)
        form.set_values(decl.resmi_form)
        if not decl.resmi_form:
            self._prefill_official(form, decl)
        self.official_form = form
        self.official_host_layout.addWidget(form)
        self.official_host.show()
        self.hdr_beyan.hide()
        self.tabs_form.hide()

    @staticmethod
    def _prefill_official(form: OfficialFormWidget, decl: BdpDeclaration) -> None:
        form.prefill("Vergi Kimlik No", decl.vergi_no)
        form.prefill("Vergi Kimlik Numarası", decl.vergi_no)
        form.prefill("T.C. Kimlik No", decl.tc_kimlik_no)
        form.prefill("Soyadı (Unvanı)", decl.unvan)
        form.prefill("Adı (Unvanın Devamı)", decl.ad)
        form.prefill("Ticaret Sicil No", decl.ticaret_sicil_no)
        form.prefill("E-Posta Adresi", decl.eposta)
        form.prefill("Yıl", str(decl.donem_yil))
        if decl.donem_tip == "AYLIK":
            form.prefill("Ay", max(decl.donem_ay - 1, 0))

    def _official_to_decl(self, decl: BdpDeclaration) -> None:
        form = self.official_form
        if form is None:
            return
        decl.resmi_form = form.get_values()
        for label, attr in (
            ("Vergi Kimlik No", "vergi_no"), ("Vergi Kimlik Numarası", "vergi_no"),
            ("T.C. Kimlik No", "tc_kimlik_no"), ("Soyadı (Unvanı)", "unvan"),
            ("Adı (Unvanın Devamı)", "ad"), ("Ticaret Sicil No", "ticaret_sicil_no"),
            ("E-Posta Adresi", "eposta"),
        ):
            value = form.value_of(label)
            if isinstance(value, str) and value.strip():
                setattr(decl, attr, value.strip())

    def _sync_declaration_from_fields(self) -> BdpDeclaration | None:
        decl = self.manager.active_declaration
        if not decl:
            return None

        decl.vergi_dairesi = self.txt_vergi_dairesi.text().strip()
        decl.vergi_no = self.txt_vkn.text().strip()
        decl.tc_kimlik_no = self.txt_tckn.text().strip()
        decl.unvan = self.txt_unvan.text().strip()
        decl.ticaret_sicil_no = self.txt_tic_sicil.text().strip()
        decl.eposta = self.txt_eposta.text().strip()
        decl.telefon = self.txt_telefon.text().strip()

        decl.duzenleyen_ad_soyad = self.txt_duz_ad.text().strip()
        decl.duzenleyen_vkn = self.txt_duz_vkn.text().strip()
        decl.duzenleyen_oda_sicil = self.txt_duz_oda.text().strip()

        if decl.beyan_turu == "KDV1":
            decl.matrah_data["matrah_20"] = self.spn_m20.value()
            decl.matrah_data["matrah_10"] = self.spn_m10.value()
            decl.matrah_data["matrah_1"] = self.spn_m1.value()

            decl.indirim_data["onceki_devir"] = self.spn_onceki_devir.value()
            decl.indirim_data["bu_donem_indirilecek"] = self.spn_bu_donem_indir.value()
        else:
            decl.matrah_data = self.genel_matrah_editor.get_data()
            decl.indirim_data = self.genel_indirim_editor.get_data()
        decl.ekler_data = self.ekler_editor.get_data()
        self._official_to_decl(decl)

        decl.calculate_results()
        return decl

    def _show_welcome_or_editor(self) -> None:
        if self.manager.active_declaration:
            self.central_stack.setCurrentIndex(1)
            self._sync_fields_from_declaration(self.manager.active_declaration)
        else:
            self.central_stack.setCurrentIndex(0)

    # ------------------------------------------------------------------
    # MENÜ VE BUTON EYLEMLERİ
    # ------------------------------------------------------------------
    def _action_new(self) -> None:
        dlg = BdpNewDeclarationDialog(self)
        if dlg.exec_() == QtWidgets.QDialog.Accepted:
            tur = dlg.cmb_tur.currentData()
            yil = dlg.spn_yil.value()
            ceyrek = dlg.cmb_ceyrek.currentData()
            donem_tip = BEYANNAME_TURLERI[tur]["donem_tip"]
            ay = dlg.cmb_ay.currentData() if donem_tip == "AYLIK" else (
                (ceyrek - 1) * 3 + 1 if donem_tip == "CEYREK" else 1
            )

            if dlg.chk_auto_import.isChecked():
                decl = self.manager.import_from_zirve(self.firma_id, tur, yil, ay, ceyrek)
            else:
                decl = self.manager.create_new_declaration(self.firma_id, tur, yil, ay, ceyrek)
            self.manager.active_declaration = decl
            self._show_welcome_or_editor()
            self.lbl_sb_info.setText(
                f"BDP — Yeni {tur} Beyannamesi Açıldı. (Dönem: {_donem_metni(decl)})"
            )
            self.lbl_sb_durum.setText("Kontrol: Bekliyor")

    def _action_open(self) -> None:
        decls = self.manager.list_saved_declarations()
        open_from_file = "Dosyadan taslak aç..."
        items = [open_from_file] + [
            f"{index + 1}. {decl.beyan_turu} — {decl.unvan or decl.ad} ({_donem_metni(decl)})"
            for index, decl in enumerate(decls)
        ]
        item, ok = QtWidgets.QInputDialog.getItem(
            self,
            "Taslak Aç",
            "Yerel taslak veya dosya seçin:",
            items,
            0,
            False,
        )
        if not ok or not item:
            return

        if item == open_from_file:
            file_path, _ = QtWidgets.QFileDialog.getOpenFileName(
                self,
                "BDP Eğitim Taslağı Aç",
                str(self.manager.beyan_dir),
                "BDP taslak dosyaları (*.bdp *.json);;Tüm dosyalar (*)",
            )
            if not file_path:
                return
            try:
                decl = self.manager.load_declaration(file_path)
            except ValueError as exc:
                QtWidgets.QMessageBox.warning(self, "Taslak Açılamadı", str(exc))
                return
        else:
            decl = decls[items.index(item) - 1]
            self.manager.active_declaration = decl
        self._show_welcome_or_editor()
        self.lbl_sb_info.setText(
            f"Taslak açıldı: {decl.beyan_turu} — {_donem_metni(decl)}"
        )

    def _action_save(self) -> None:
        decl = self._sync_declaration_from_fields()
        if not decl:
            return

        fpath = self.manager.save_declaration(decl)
        self.lbl_sb_info.setText(f"Beyanname kaydedildi: {os.path.basename(fpath)}")
        if QtWidgets.QApplication.platformName() != "offscreen":
            QtWidgets.QMessageBox.information(
                self,
                "BDP Beyanname Kaydedildi",
                f"Beyanname başarıyla kaydedildi:\n\n"
                f"Dosya: {fpath}\n\n"
                f"Artık [Paketleme] menüsünden pakete ekleyebilirsiniz.",
            )

    def _action_export_draft_json(self) -> None:
        decl = self._sync_declaration_from_fields()
        if not decl:
            QtWidgets.QMessageBox.information(self, "Taslak Yok", "Önce dışa aktarılacak bir taslak açın.")
            return

        default_name = (
            f"{decl.beyan_turu}_{decl.donem_yil}_{decl.donem_ay:02d}_"
            f"{decl.vergi_no or decl.tc_kimlik_no}.json"
        )
        file_path, _ = QtWidgets.QFileDialog.getSaveFileName(
            self,
            "Taslak JSON Yedeğini Dışa Aktar",
            default_name,
            "JSON yedek dosyası (*.json);;BDP eğitim taslağı (*.bdp)",
        )
        if not file_path:
            return
        if not Path(file_path).suffix:
            file_path = f"{file_path}.json"

        try:
            path = self.manager.export_draft_json(decl, file_path)
        except OSError as exc:
            QtWidgets.QMessageBox.critical(self, "Dışa Aktarma Hatası", f"JSON taslağı yazılamadı:\n{exc}")
            return
        self.lbl_sb_info.setText(f"Taslak JSON dışa aktarıldı: {path}")

    def _action_export_draft_xml(self) -> None:
        decl = self._sync_declaration_from_fields()
        if not decl:
            QtWidgets.QMessageBox.information(self, "Taslak Yok", "Önce dışa aktarılacak bir taslak açın.")
            return

        default_name = f"{decl.beyan_turu}_{decl.donem_yil}_{decl.donem_ay:02d}_taslak.xml"
        file_path, _ = QtWidgets.QFileDialog.getSaveFileName(
            self,
            "Eğitim Simülatörü Taslak XML'ini Dışa Aktar",
            default_name,
            "XML taslak dosyası (*.xml)",
        )
        if not file_path:
            return
        if not Path(file_path).suffix:
            file_path = f"{file_path}.xml"

        try:
            path = self.manager.export_draft_xml(decl, file_path)
        except (OSError, ValueError, TypeError) as exc:
            QtWidgets.QMessageBox.critical(self, "Dışa Aktarma Hatası", f"Taslak XML yazılamadı:\n{exc}")
            return
        self.lbl_sb_info.setText(f"Taslak XML dışa aktarıldı (resmî GİB dosyası değildir): {path}")
        if QtWidgets.QApplication.platformName() != "offscreen":
            QtWidgets.QMessageBox.information(
                self,
                "Taslak XML Dışa Aktarıldı",
                f"Dosya: {path}\n\nBu XML eğitim simülatörü taslağıdır; resmî GİB XML formatı değildir.",
            )

    def _action_close(self) -> None:
        self.manager.active_declaration = None
        self._show_welcome_or_editor()
        self.lbl_sb_info.setText("BDP — Beyanname Kapatıldı. Hazır.")

    def _action_launch_official_bdp(self) -> None:
        from zirvepardus.bdp.launcher import launch_bdp

        result = launch_bdp(
            prefer_official=True,
            parent=self,
            allow_simulator_fallback=False,
        )
        if result != 0 and QtWidgets.QApplication.platformName() != "offscreen":
            QtWidgets.QMessageBox.critical(
                self,
                "Resmî BDP Başlatılamadı",
                "Resmî GİB BDP başlatılamadı. Kurulumu denetlemek için "
                "`python3 bdp_main.py --check` komutunu, başlatma seçenekleri için "
                "`python3 bdp_main.py --help` komutunu kullanın.",
            )

    def _action_validate(self) -> bool:
        decl = self._sync_declaration_from_fields()
        if not decl:
            return False

        hatalar = decl.validate_local()
        if hatalar:
            h_text = "\n• " + "\n• ".join(hatalar)
            self.lbl_sb_durum.setText(f"Kontrol: {len(hatalar)} hata")
            self.lbl_sb_durum.setStyleSheet("color: #DC2626; font-weight: bold;")
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.critical(
                    self,
                    "Yerel Ön Kontrol",
                    f"Simülatör kontrolleri başarısız:\n{h_text}\n\n"
                    "Bu kontroller resmî GİB şematron doğrulaması değildir.",
                )
            return False
        else:
            self.lbl_sb_durum.setText("Kontrol: Tamam")
            self.lbl_sb_durum.setStyleSheet("color: #92400E; font-weight: bold;")
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.information(
                    self,
                    "Yerel Ön Kontrol Tamamlandı",
                    "Temel yerel alan kontrolleri geçti. Bu sonuç GİB şema/şematron uygunluğu "
                    "veya gönderime hazır olma anlamına gelmez.",
                )
            return True

    def _action_package(self) -> None:
        decl = self._sync_declaration_from_fields()
        if decl:
            self.manager.save_declaration(decl)

        dlg = BdpPackagingDialog(self.manager, self.firma_id, parent=self)
        if QtWidgets.QApplication.platformName() != "offscreen":
            dlg.exec_()
        else:
            dlg._create_package_only()

    def _action_send_direct(self) -> None:
        decl = self._sync_declaration_from_fields()
        if not decl:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Beyanname Yok", "Önce bir beyanname açmalı veya oluşturmalısınız.")
            return

        if not self._action_validate():
            return

        if QtWidgets.QApplication.platformName() != "offscreen":
            confirmation = QtWidgets.QMessageBox.warning(
                self,
                "Eğitim Simülasyonu",
                "Bu işlem GİB'e gönderim yapmaz; yalnızca yerel eğitim simülasyonuna kayıt ekler. "
                "Devam etmek istiyor musunuz?",
                QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No,
                QtWidgets.QMessageBox.No,
            )
            if confirmation != QtWidgets.QMessageBox.Yes:
                return

        self.manager.save_declaration(decl)
        p_adi = f"{decl.beyan_turu}_{decl.donem_yil}{decl.donem_ay:02d}_{decl.vergi_no or '1234567890'}.bxml"
        pkg = self.manager.create_package([decl], p_adi)

        try:
            p_id = self.manager.send_package_to_ebeyanname(pkg, self.firma_id)
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.information(
                    self,
                    "Yerel Eğitim Simülasyonuna Kaydedildi",
                    f"{decl.beyan_turu} taslağı yerel uygulama veritabanına kaydedildi.\n\n"
                    f"Simülasyon kayıt no: #{p_id}\n"
                    "Bu işlem GİB'e veri göndermedi ve gerçek portalda onay bekleyen bir paket oluşturmadı.",
                )
        except Exception as e:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.critical(self, "Hata", f"Gönderim sırasında hata oluştu:\n{e}")

    def _action_import_zirve(self) -> None:
        decl = self.manager.import_from_zirve(self.firma_id, "KDV1", date.today().year, date.today().month)
        self.manager.active_declaration = decl
        self._show_welcome_or_editor()
        if QtWidgets.QApplication.platformName() != "offscreen":
            QtWidgets.QMessageBox.information(
                self,
                "Zirve Pardus Entegrasyonu",
                f"Aktif firmanın Zirve Pardus kayıtlarındaki KDV matrah ve indirim verileri "
                f"başarıyla BDP formuna aktarıldı!",
            )

    def _action_load_sample(self) -> None:
        decl = self.manager.create_new_declaration(self.firma_id, "KDV1", 2026, 1)
        decl.matrah_data = {"matrah_20": 150000.0, "matrah_10": 20000.0, "matrah_1": 0.0}
        decl.indirim_data = {"onceki_devir": 12000.0, "bu_donem_indirilecek": 14000.0}
        decl.calculate_results()
        self.manager.active_declaration = decl
        self._show_welcome_or_editor()

    def _action_reset_form(self) -> None:
        decl = self.manager.active_declaration
        if decl:
            decl.matrah_data = {}
            decl.indirim_data = {}
            decl.sonuc_data = {}
            self._sync_fields_from_declaration(decl)

    def _action_view_xml(self) -> None:
        decl = self._sync_declaration_from_fields()
        if not decl:
            return
        xml = decl.to_xml()

        dlg = QtWidgets.QDialog(self)
        dlg.setWindowTitle(f"Eğitim Simülatörü Taslak XML — {decl.beyan_turu}")
        dlg.resize(650, 480)
        v = QtWidgets.QVBoxLayout(dlg)
        txt = QtWidgets.QPlainTextEdit(xml)
        txt.setReadOnly(True)
        txt.setStyleSheet("font-family: monospace; font-size: 11px;")
        v.addWidget(txt)
        btn = QtWidgets.QPushButton("Kapat")
        btn.clicked.connect(dlg.accept)
        v.addWidget(btn)
        if QtWidgets.QApplication.platformName() != "offscreen":
            dlg.exec_()

    def _action_open_ebeyanname(self) -> None:
        from zirvepardus.edonusum.main_window import EDonusumMainWindow

        win = EDonusumMainWindow(self.repo, firma_id=self.firma_id)
        win.switch_portal(0)
        win.show()
        if QtWidgets.QApplication.platformName() != "offscreen":
            win.raise_()
            win.activateWindow()

    def _action_open_dvd(self) -> None:
        from zirvepardus.edonusum.main_window import EDonusumMainWindow

        win = EDonusumMainWindow(self.repo, firma_id=self.firma_id)
        win.switch_portal(1)
        win.show()
        if QtWidgets.QApplication.platformName() != "offscreen":
            win.raise_()
            win.activateWindow()

    def _action_help_guide(self) -> None:
        rehber_html = """
        <!DOCTYPE html>
        <html>
        <head><meta charset="utf-8">
        <style>
          body { font-family: 'Liberation Sans', sans-serif; font-size: 12px; margin: 15px; color: #111; line-height: 1.5; }
          h2 { color: #003366; border-bottom: 2px solid #003366; padding-bottom: 6px; }
          .step-box { background: #F1F5F9; border-left: 4px solid #003366; padding: 10px; margin-bottom: 12px; border-radius: 3px; }
          .step-num { font-weight: bold; color: #003366; font-size: 13px; }
          .highlight { background: #FEF08A; padding: 2px 4px; font-weight: bold; }
        </style>
        </head>
        <body>
        <h2>🎓 BDP Eğitim Simülatörü — Öğrenci & Staj Kılavuzu</h2>
        
        <p>Bu ekran eğitim amacıyla hazırlanmış bir simülatördür; resmî GİB işlemi veya beyanname gönderimi yapmaz.
        Gerçek işlemler için <b>Araçlar → Resmî Java BDP'yi Aç</b> seçeneğini kullanın.</p>

        <div class="step-box">
          <div class="step-num">1. Adım: Beyannamenin Düzenlenmesi (Veri Girişi)</div>
          <p>BDP'de <b>[Yeni] (Ctrl+N)</b> butonuna basarak ilgili beyanname türünü (KDV1, MUHSGK, vb.) ve dönemi seçin. 
          Muhasebe fişlerinizden veya <span class="highlight">[Zirve'den Çek] (F8)</span> tuşuyla matrah ve indirim tutarlarını forma doldurun.</p>
        </div>

        <div class="step-box">
          <div class="step-num">2. Adım: Yerel Ön Kontrol</div>
          <p><b>[Yerel Ön Kontrol] (F7)</b> yalnızca temel alanları kontrol eder. GİB şema/şematron doğrulaması yapmaz.</p>
        </div>

        <div class="step-box">
          <div class="step-num">3. Adım: Beyannamenin Kaydedilmesi</div>
          <p>Taslağı <b>[Kaydet] (Ctrl+S)</b> ile yerel simülatör veritabanına kaydedin.</p>
        </div>

        <div class="step-box">
          <div class="step-num">4. Adım: Paketleme (.bxml Paketi Oluşturma)</div>
          <p>BDP menüsünden <b>[Paketleme] (Ctrl+P)</b> penceresini açın. Kaydettiğiniz beyannameleri <b>[Ekle >>]</b> ile paket listesine dahil edin. 
          <b>[Paket Oluştur]</b> ile eğitim amaçlı taslak paket dosyası üretin; bu dosya resmî BDP paketi değildir.</p>
        </div>

        <div class="step-box">
          <div class="step-num">5. Adım: Yerel Portal Simülasyonu</div>
          <p>Portal simülasyonu yalnızca yerel veritabanına kayıt ekler. Gerçek GİB gönderimi, e-İmza ve tahakkuk işlemleri için resmî Java BDP ve GİB portalını kullanın.</p>
        </div>
        </body>
        </html>
        """
        dlg = HtmlReportDialog("BDP Eğitim Simülatörü Kullanım Kılavuzu", rehber_html, parent=self)
        if QtWidgets.QApplication.platformName() != "offscreen":
            dlg.exec_()

    def _action_about(self) -> None:
        QtWidgets.QMessageBox.information(
            self,
            "BDP Eğitim Simülatörü Hakkında",
            "T.C. Gelir İdaresi Başkanlığı\n"
            "Beyanname Düzenleme Programı (BDP) Simülatörü\n"
            "Sürüm: 2026.1 (Pardus / Linux Uyumlu)\n\n"
            "Mesleki eğitim, stajyer SMMM hazırlığı ve okul muhasebe laboratuvarları için tasarlanmıştır.\n"
            "Resmî GİB ürünü değildir; şema/şematron doğrulaması veya gerçek GİB gönderimi yapmaz.\n"
            "Gerçek BDP'yi Araçlar menüsünden açabilirsiniz.",
        )
