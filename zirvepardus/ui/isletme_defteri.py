"""Zirve Finansman standartlarında İşletme Defteri Modülü (2. Sınıf Tacir / Defter-Beyan Sistemi).

Resmi Zirve Yazılım Kılavuzu standartlarına tam uyumlu:
- Sütun Sıralaması:
  Kod | Hesap Kodu | Evrak Tarihi | Evrak No | Gider/Gelir Açıklama | KDV% | Alınan Mal/Masraf (Satılan Mal/Hizmet) | İnd.KDV (Hesap.KDV) | Toplam | Stok Kodu | Miktar | Vergi / TC No
- Kod sütununda açılır liste ile Zirve standart kodları ve numaraları:
  Gider: ML (MAL ALIŞ) (1), MS (MASRAFLAR) (2), Mİ (MAL SATIŞ İADESİ) (3), KR (KİRA ÖDEMESİ) (4),
         MU (MUHASEBECİ ÖDEMESİ) (5), ÜC (ÜCRET ÖDEMELERİ) (6), DB (DEMİRBAŞ KDV'Sİ) (7),
         DA (DEMİRBAŞ AMORTİSMANI) (8), DZ (DEMİRBAŞ SATIŞ ZARARI) (9), Dİ (DİĞER) (0),
         DE (DEVİR - DÖNEM BAŞI STOK), MM (TARIM MÜSTAHSİL TESCİLLİ) (093),
         MZ (TARIM MÜSTAHSİL TESCİLSİZ) (094), TT (HAYVANCILIK MÜSTAHSİL TESCİLLİ) (091),
         TZ (HAYVANCILIK MÜSTAHSİL TESCİLSİZ) (092), VÖ (VERGİ ÖDEMELERİ)
  Gelir: ML (MAL SATIŞ PEŞİN) (1), HZ (HİZMET SATIŞ PEŞİN) (2), Mİ (MAL ALIŞ İADESİ) (3),
         MK (MAL SATIŞ KREDİLİ) (4), HK (HİZMET SATIŞ KREDİLİ) (5), İS (İSTİSNA) (6),
         İA (İADE) (7), DS (DEMİRBAŞ SATIŞ) (8), DK (DEMİRBAŞ SATIŞ KARI) (9),
         Dİ (DİĞER) (0), DV (DEMİRBAŞ SATIŞ KDV'Sİ), FA (FAİZ VE FİNANSMAN GELİRLERİ)
- Tutar alanlarında klavyeden [D] tuşuna basıldığında KDV Dahil (İç Yüzde) ve KDV Hariç arasında anında geçiş.
- DB (Demirbaş KDV) kodunda sadece KDV satırına giriş desteği.
- VUK Madde 194 İşletme Hesabı Özeti ve Aylık KDV Kontrol Tablosu.
"""

from __future__ import annotations

from datetime import date
from typing import Any

from PyQt5 import QtCore, QtGui, QtWidgets

from zirvepardus.config import BELGE_TURLERI, KDV_ORANLARI
from zirvepardus.db.repository import Repository, fmt_money
from zirvepardus.db.tdhp_data import ISLETME_HAZIR_KODLAR
from zirvepardus.theme import COLORS
from zirvepardus.ui.widgets import (
    FunctionKeyBar,
    HtmlReportDialog,
    build_report_html,
    export_table_to_csv,
)

AYLAR = [
    (0, "Tüm Yıl"),
    (1, "01-Ocak"),
    (2, "02-Şubat"),
    (3, "03-Mart"),
    (4, "04-Nisan"),
    (5, "05-Mayıs"),
    (6, "06-Haziran"),
    (7, "07-Temmuz"),
    (8, "08-Ağustos"),
    (9, "09-Eylül"),
    (10, "10-Ekim"),
    (11, "11-Kasım"),
    (12, "12-Aralık"),
]

# Zirve blog kılavuzundaki birebir işlem kodları, açıklamaları ve tuş numaraları
ZIRVE_GIDER_KOD_LISTESI: list[tuple[str, str, str, str, float]] = [
    ("ML", "MAL ALIŞ", "1", "MAL_ALIS", 20.0),
    ("MS", "MASRAFLAR", "2", "GIDER", 20.0),
    ("Mİ", "MAL SATIŞ İADESİ", "3", "MAL_ALIS", 20.0),
    ("KR", "KİRA ÖDEMESİ", "4", "GIDER", 0.0),
    ("MU", "MUHASEBECİ ÖDEMESİ", "5", "GIDER", 20.0),
    ("ÜC", "ÜCRET ÖDEMELERİ", "6", "GIDER", 0.0),
    ("DB", "DEMİRBAŞ KDV'Sİ", "7", "SABIT_KIYMET", 20.0),
    ("DA", "DEMİRBAŞ AMORTİSMANI", "8", "SABIT_KIYMET", 0.0),
    ("DZ", "DEMİRBAŞ SATIŞ ZARARI", "9", "GIDER", 0.0),
    ("Dİ", "DİĞER", "0", "GIDER", 0.0),
    ("DE", "DEVİR - DÖNEM BAŞI STOK", "", "MAL_ALIS", 0.0),
    ("MM", "TARIM MÜSTAHSİL TESCİLLİ", "093", "MAL_ALIS", 1.0),
    ("MZ", "TARIM MÜSTAHSİL TESCİLSİZ", "094", "MAL_ALIS", 1.0),
    ("TT", "HAYVANCILIK MÜSTAHSİL TESCİLLİ", "091", "MAL_ALIS", 1.0),
    ("TZ", "HAYVANCILIK MÜSTAHSİL TESCİLSİZ", "092", "MAL_ALIS", 1.0),
    ("VÖ", "VERGİ ÖDEMELERİ", "", "GIDER", 0.0),
]

ZIRVE_GELIR_KOD_LISTESI: list[tuple[str, str, str, str, float]] = [
    ("ML", "MAL SATIŞ PEŞİN", "1", "MAL_SATIS", 20.0),
    ("HZ", "HİZMET SATIŞ PEŞİN", "2", "HIZMET_GELIR", 20.0),
    ("Mİ", "MAL ALIŞ İADESİ", "3", "MAL_SATIS", 20.0),
    ("MK", "MAL SATIŞ KREDİLİ", "4", "MAL_SATIS", 20.0),
    ("HK", "HİZMET SATIŞ KREDİLİ", "5", "HIZMET_GELIR", 20.0),
    ("İS", "İSTİSNA", "6", "MAL_SATIS", 0.0),
    ("İA", "İADE", "7", "DIGER_GELIR", 20.0),
    ("DS", "DEMİRBAŞ SATIŞ", "8", "DIGER_GELIR", 20.0),
    ("DK", "DEMİRBAŞ SATIŞ KARI", "9", "DIGER_GELIR", 0.0),
    ("Dİ", "DİĞER", "0", "DIGER_GELIR", 0.0),
    ("DV", "DEMİRBAŞ SATIŞ KDV'Sİ", "", "DIGER_GELIR", 20.0),
    ("FA", "FAİZ VE FİNANSMAN GELİRLERİ", "", "DIGER_GELIR", 0.0),
]


def _parse_float(text: str) -> float:
    if not text:
        return 0.0
    t = text.strip().replace("TL", "").strip()
    if "," in t and "." in t:
        t = t.replace(".", "").replace(",", ".")
    elif "," in t:
        t = t.replace(",", ".")
    try:
        return round(float(t), 2)
    except ValueError:
        return 0.0


# ----------------------------------------------------------------------
# ZİRVE KOD SEÇİMİ DELEGATE (Hücreye tıklandığında açılan tam liste)
# ----------------------------------------------------------------------
class ZirveKodDelegate(QtWidgets.QStyledItemDelegate):
    """Zirve blog kılavuzundaki gibi Kod hücresinde geniş ve rahat okunabilir açılır liste sunan delegate."""

    def __init__(self, sayfa_turu: str, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self.sayfa_turu = sayfa_turu
        self.items = (
            ZIRVE_GIDER_KOD_LISTESI if sayfa_turu == "GIDER" else ZIRVE_GELIR_KOD_LISTESI
        )

    def createEditor(
        self, parent: QtWidgets.QWidget, option: QtWidgets.QStyleOptionViewItem, index: QtCore.QModelIndex
    ) -> QtWidgets.QWidget:
        cb = QtWidgets.QComboBox(parent)
        cb.setEditable(True)
        cb.setStyleSheet(
            "QComboBox { background: #FFFDE7; font-weight: bold; border: 1.5px solid #E09F3E; font-size: 11px; padding: 1px 3px; }"
            "QComboBox QAbstractItemView { background: #FFFFFF; color: #1E293B; selection-background-color: #1E4976; selection-color: #FFFFFF; font-size: 11.5px; padding: 4px; border: 1.5px solid #1E4976; outline: none; }"
            "QComboBox QAbstractItemView::item { min-height: 26px; padding: 3px 8px; border-bottom: 1px solid #F1F5F9; }"
            "QComboBox QAbstractItemView::item:hover { background-color: #E2E8F0; color: #0F172A; }"
        )
        for kod, ad, tus, _alt, _kdv in self.items:
            tus_str = f" [Kısayol: {tus}]" if tus else ""
            label = f"{kod} — {ad}{tus_str}"
            cb.addItem(label, kod)

        # Açılır menü listesinin minimum genişliğini ayarla (hücre dar olsa bile menü en az 420px açılır)
        cb.view().setMinimumWidth(420)
        cb.view().setTextElideMode(QtCore.Qt.ElideNone)
        cb.view().setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAsNeeded)

        # Çift tıklandığında açılır listenin hemen belirmesi için
        QtCore.QTimer.singleShot(0, cb.showPopup)
        return cb

    def setEditorData(self, editor: QtWidgets.QWidget, index: QtCore.QModelIndex) -> None:
        if isinstance(editor, QtWidgets.QComboBox):
            cur_kod = str(index.data(QtCore.Qt.DisplayRole) or "").strip()
            found = -1
            for i in range(editor.count()):
                data_val = str(editor.itemData(i) or "")
                item_text = editor.itemText(i)
                if data_val == cur_kod or item_text.startswith(cur_kod + " —") or item_text.startswith(cur_kod + " ("):
                    found = i
                    break
            if found >= 0:
                editor.setCurrentIndex(found)
            else:
                editor.setEditText(cur_kod)

    def setModelData(
        self, editor: QtWidgets.QWidget, model: QtCore.QAbstractItemModel, index: QtCore.QModelIndex
    ) -> None:
        if isinstance(editor, QtWidgets.QComboBox):
            idx = editor.currentIndex()
            if idx >= 0 and editor.itemData(idx):
                kod = str(editor.itemData(idx))
            else:
                raw = editor.currentText().strip().upper()
                kod = raw.split()[0].split("—")[0].strip() if raw else "ML"
            model.setData(index, kod, QtCore.Qt.EditRole)


# ----------------------------------------------------------------------
# ZİRVE TUTAR ALANI DELEGATE ([D] Tuşu ile KDV Dahil / Hariç Geçişi)
# ----------------------------------------------------------------------
class ZirveTutarDelegate(QtWidgets.QStyledItemDelegate):
    """Tutar alanlarında [D] tuşuna basıldığında KDV Dahil/Hariç geçişi tetikleyen delegate."""

    def __init__(self, grid: _ZirveLedgerGrid, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self.grid = grid

    def createEditor(
        self, parent: QtWidgets.QWidget, option: QtWidgets.QStyleOptionViewItem, index: QtCore.QModelIndex
    ) -> QtWidgets.QWidget:
        line_edit = QtWidgets.QLineEdit(parent)
        line_edit.setAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
        line_edit.setStyleSheet(
            "QLineEdit { background: #FFFFFF; border: 2px solid #1E4976; font-weight: bold; font-family: monospace; font-size: 12px; }"
        )
        line_edit.installEventFilter(self)
        return line_edit

    def eventFilter(self, watched: QtCore.QObject, event: QtCore.QEvent) -> bool:
        if event.type() == QtCore.QEvent.KeyPress:
            key_event = QtGui.QKeyEvent(event)
            # [D] veya [d] tuşuna basıldığında KDV Dahil/Hariç modunu değiştir
            if key_event.key() == QtCore.Qt.Key_D and not (
                key_event.modifiers() & (QtCore.Qt.ControlModifier | QtCore.Qt.AltModifier)
            ):
                if isinstance(watched, QtWidgets.QLineEdit):
                    txt = watched.text().strip()
                    val = _parse_float(txt)
                    row = self.grid.table.currentRow()
                    self.grid.toggle_kdv_mode(row=row, entered_val=val)
                    cur_it = self.grid.table.item(row, self.grid.COL_TUTAR)
                    if cur_it:
                        watched.setText(cur_it.text())
                        watched.selectAll()
                    return True  # 'D' harfinin metne yazılmasını engelle
        return super().eventFilter(watched, event)


# ----------------------------------------------------------------------
# ZİRVE TABLO WIDGET ([D] Tuşunu Tablo Gezinimindeyken de Yakalar)
# ----------------------------------------------------------------------
class _ZirveTableWidget(QtWidgets.QTableWidget):
    """Klavye kısayollarını (D tuşu, rakamla kod seçimi) yakalayan tablo."""

    def __init__(self, grid: _ZirveLedgerGrid, rows: int, cols: int, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(rows, cols, parent)
        self.grid = grid

    def keyPressEvent(self, event: QtGui.QKeyEvent) -> None:
        # Tutar sütunlarındayken [D] tuşuna basılırsa KDV Dahil/Hariç geçişi yap
        if event.key() == QtCore.Qt.Key_D and not (
            event.modifiers() & (QtCore.Qt.ControlModifier | QtCore.Qt.AltModifier)
        ):
            col = self.currentColumn()
            if col in (self.grid.COL_TUTAR, self.grid.COL_KDV, self.grid.COL_TOPLAM):
                row = self.currentRow()
                self.grid.toggle_kdv_mode(row=row)
                event.accept()
                return

        # Kod sütunundayken 1..9 veya 0 tuşuna basıldığında Zirve gibi kodu seç
        if self.currentColumn() == self.grid.COL_KOD and not (
            event.modifiers() & (QtCore.Qt.ControlModifier | QtCore.Qt.AltModifier)
        ):
            text = event.text().strip()
            if text in ("0", "1", "2", "3", "4", "5", "6", "7", "8", "9"):
                kod_list = (
                    ZIRVE_GIDER_KOD_LISTESI
                    if self.grid.sayfa_turu == "GIDER"
                    else ZIRVE_GELIR_KOD_LISTESI
                )
                match = next((k for k, _ad, num, _alt, _kd in kod_list if num == text), None)
                if match:
                    r = self.currentRow()
                    it = self.item(r, self.grid.COL_KOD)
                    if it:
                        it.setText(match)
                        self.grid._on_kod_applied(r, match)
                        self.setCurrentCell(r, self.grid.COL_ACIKLAMA)
                        event.accept()
                        return

        # Son satır işlenip Aşağı (Down) tuşuna basıldığında yeni satır ekle ve tutar hariç üst satırı kopyala
        if event.key() == QtCore.Qt.Key_Down and not (
            event.modifiers() & (QtCore.Qt.ControlModifier | QtCore.Qt.AltModifier)
        ):
            r = self.currentRow()
            if r >= 0 and r == self.rowCount() - 1 and self.grid.is_row_processed(r):
                col = max(0, self.currentColumn())
                new_r = self.grid.add_row_cloned_from(r)
                self.setCurrentCell(new_r, col)
                event.accept()
                return

        super().keyPressEvent(event)


# ----------------------------------------------------------------------
# ZİRVE İŞLETME DEFTERİ SAYFASI (GİDER / GELİR)
# ----------------------------------------------------------------------
class _ZirveLedgerGrid(QtWidgets.QWidget):
    """Zirve blog kılavuzundaki ekran görüntülerine birebir uygun İşletme Defteri Izgarası."""

    veri_degisti = QtCore.pyqtSignal()

    # Zirve blog kılavuzundaki birebir sütun sıralaması:
    # 0: Kod | 1: Hesap Kodu | 2: Evrak Tarihi | 3: Evrak No | 4: Açıklama
    # 5: KDV% | 6: Alınan Mal/Masraf (veya Satılan Mal/Hizmet) | 7: İnd.KDV (veya Hesap.KDV)
    # 8: Toplam | 9: Stok Kodu | 10: Miktar | 11: Vergi / TC No
    COL_KOD = 0
    COL_HESAP_KODU = 1
    COL_EVRAK_TARIHI = 2
    COL_EVRAK_NO = 3
    COL_ACIKLAMA = 4
    COL_KDV_ORAN = 5
    COL_TUTAR = 6
    COL_KDV = 7
    COL_TOPLAM = 8
    COL_STOK_KODU = 9
    COL_MIKTAR = 10
    COL_VERGI_NO = 11

    def __init__(
        self,
        repo: Repository,
        firma_id: int,
        sayfa_turu: str,
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.sayfa_turu = sayfa_turu  # "GIDER" veya "GELIR"
        self.secili_ay: int = 0       # 0: Tüm Yıl, 1..12: Ocak..Aralık
        self.kdv_dahil: bool = False  # False: Hariç, True: Dahil (D tuşu ile değişir)
        self._updating_cells = False

        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(4)

        # 1. Üst Eylem Araç Çubuğu (Kaydet F2, Sil Ctrl+Delete, vb.)
        layout.addLayout(self._build_top_action_bar())

        # 2. Zirve Filtreleme ve Arama Şeridi (Kayıtları Göster: Seçilen Ayı / Tüm Yılı vb.)
        layout.addLayout(self._build_filter_bar())

        # 3. Ana Tablo (Zirve sütun sıralaması ile)
        self.table = _ZirveTableWidget(self, 0, 12)
        headers = (
            [
                "Kod",
                "Hesap Kodu",
                "Evrak Tarihi",
                "Evrak No",
                "Gider Açıklama",
                "KDV%",
                "Alınan Mal/Masraf",
                "İnd.KDV",
                "Toplam",
                "Stok Kodu",
                "Miktar",
                "Vergi / TC No",
            ]
            if sayfa_turu == "GIDER"
            else [
                "Kod",
                "Hesap Kodu",
                "Evrak Tarihi",
                "Evrak No",
                "Gelir Açıklama",
                "KDV %",
                "Satılan Mal/Hizmet",
                "Hesap.KDV",
                "Toplam",
                "Stok Kodu",
                "Miktar",
                "Vergi / TC No",
            ]
        )
        self.table.setHorizontalHeaderLabels(headers)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)

        # Sütun Genişlikleri
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(self.COL_KOD, QtWidgets.QHeaderView.ResizeToContents)
        header.setSectionResizeMode(self.COL_HESAP_KODU, QtWidgets.QHeaderView.ResizeToContents)
        header.setSectionResizeMode(self.COL_EVRAK_TARIHI, QtWidgets.QHeaderView.ResizeToContents)
        header.setSectionResizeMode(self.COL_EVRAK_NO, QtWidgets.QHeaderView.ResizeToContents)
        header.setSectionResizeMode(self.COL_ACIKLAMA, QtWidgets.QHeaderView.Stretch)
        header.setSectionResizeMode(self.COL_KDV_ORAN, QtWidgets.QHeaderView.ResizeToContents)
        header.setSectionResizeMode(self.COL_TUTAR, QtWidgets.QHeaderView.ResizeToContents)
        header.setSectionResizeMode(self.COL_KDV, QtWidgets.QHeaderView.ResizeToContents)
        header.setSectionResizeMode(self.COL_TOPLAM, QtWidgets.QHeaderView.ResizeToContents)
        header.setSectionResizeMode(self.COL_STOK_KODU, QtWidgets.QHeaderView.ResizeToContents)
        header.setSectionResizeMode(self.COL_MIKTAR, QtWidgets.QHeaderView.ResizeToContents)
        header.setSectionResizeMode(self.COL_VERGI_NO, QtWidgets.QHeaderView.ResizeToContents)

        self.table.setColumnWidth(self.COL_KOD, 85)
        self.table.setColumnWidth(self.COL_TUTAR, 120)
        self.table.setColumnWidth(self.COL_KDV, 100)
        self.table.setColumnWidth(self.COL_TOPLAM, 120)

        # Delegateler
        self.kod_delegate = ZirveKodDelegate(sayfa_turu, self)
        self.tutar_delegate = ZirveTutarDelegate(self, self)
        self.table.setItemDelegateForColumn(self.COL_KOD, self.kod_delegate)
        self.table.setItemDelegateForColumn(self.COL_TUTAR, self.tutar_delegate)
        self.table.setItemDelegateForColumn(self.COL_KDV, self.tutar_delegate)
        self.table.setItemDelegateForColumn(self.COL_TOPLAM, self.tutar_delegate)

        self.table.itemChanged.connect(self._on_cell_changed)
        self.table.setContextMenuPolicy(QtCore.Qt.ContextMenuPolicy.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self._on_table_context_menu)
        layout.addWidget(self.table, 1)

        # 4. Alt Toplam ve KDV Dahil/Hariç Şeridi (Zirve Alt Barı)
        layout.addWidget(self._build_footer_bar())

        self.load_from_db()

    # ------------------------------------------------------------------
    # 1. ÜST EYLEM ARAÇ ÇUBUĞU
    # ------------------------------------------------------------------
    def _build_top_action_bar(self) -> QtWidgets.QHBoxLayout:
        bar = QtWidgets.QHBoxLayout()
        bar.setSpacing(6)

        btn_save = QtWidgets.QPushButton("Kaydet F2")
        btn_save.setObjectName("PrimaryBtn")
        btn_save.clicked.connect(self.save_to_db)
        bar.addWidget(btn_save)

        btn_del = QtWidgets.QPushButton("Sil Ctrl+Delete")
        btn_del.setObjectName("DangerBtn")
        btn_del.clicked.connect(self.delete_selected_row)
        bar.addWidget(btn_del)

        btn_add = QtWidgets.QPushButton("[F3] Satır Ekle")
        btn_add.setObjectName("SuccessBtn")
        btn_add.clicked.connect(self.add_empty_row)
        bar.addWidget(btn_add)

        btn_kod = QtWidgets.QPushButton("Kod Rehberi [F1]")
        btn_kod.clicked.connect(self.open_kod_rehberi)
        bar.addWidget(btn_kod)

        # Ortada Belirgin Başlık (Zirve Kılavuzu gibi kırmızı / mavi)
        bar.addStretch(1)
        baslik_renk = "#C62828" if self.sayfa_turu == "GIDER" else "#1565C0"
        baslik_metin = "Gider Sayfası" if self.sayfa_turu == "GIDER" else "Gelir Sayfası"
        lbl_title = QtWidgets.QLabel(baslik_metin)
        lbl_title.setStyleSheet(f"font-size: 17px; font-weight: bold; color: {baslik_renk};")
        bar.addWidget(lbl_title)
        bar.addStretch(1)

        btn_csv = QtWidgets.QPushButton("Excel / CSV Aktar")
        btn_csv.clicked.connect(
            lambda: export_table_to_csv(
                self, self.table, f"isletme_{self.sayfa_turu.lower()}_defteri.csv"
            )
        )
        bar.addWidget(btn_csv)
        return bar

    # ------------------------------------------------------------------
    # 2. ZİRVE FİLTRELEME VE ARAMA ŞERİDİ
    # ------------------------------------------------------------------
    def _build_filter_bar(self) -> QtWidgets.QHBoxLayout:
        bar = QtWidgets.QHBoxLayout()
        bar.setSpacing(8)

        lbl_goster = QtWidgets.QLabel("Kayıtları Göster:")
        lbl_goster.setStyleSheet("font-weight: bold; color: #16324F;")
        bar.addWidget(lbl_goster)

        self.rb_filtre_ay = QtWidgets.QRadioButton("Seçilen Ayı")
        self.rb_filtre_tum = QtWidgets.QRadioButton("Tüm Yılı")
        self.rb_filtre_tum.setChecked(True)
        self.rb_filtre_ay.toggled.connect(self._on_filtre_radio_toggled)
        bar.addWidget(self.rb_filtre_ay)
        bar.addWidget(self.rb_filtre_tum)

        self.cb_ay = QtWidgets.QComboBox()
        for no, ad in AYLAR[1:]:
            self.cb_ay.addItem(ad, no)
        self.cb_ay.setEnabled(False)
        self.cb_ay.currentIndexChanged.connect(self._on_ay_changed)
        bar.addWidget(self.cb_ay)

        bar.addSpacing(12)

        bar.addWidget(QtWidgets.QLabel("Evrak No:"))
        self.txt_flt_evrak = QtWidgets.QLineEdit()
        self.txt_flt_evrak.setPlaceholderText("Ara...")
        self.txt_flt_evrak.setMaximumWidth(110)
        self.txt_flt_evrak.textChanged.connect(self._apply_text_filters)
        bar.addWidget(self.txt_flt_evrak)

        bar.addWidget(QtWidgets.QLabel("Vergi/TC No:"))
        self.txt_flt_vkn = QtWidgets.QLineEdit()
        self.txt_flt_vkn.setPlaceholderText("Ara...")
        self.txt_flt_vkn.setMaximumWidth(110)
        self.txt_flt_vkn.textChanged.connect(self._apply_text_filters)
        bar.addWidget(self.txt_flt_vkn)

        bar.addWidget(QtWidgets.QLabel("Açıklama:"))
        self.txt_flt_aciklama = QtWidgets.QLineEdit()
        self.txt_flt_aciklama.setPlaceholderText("Açıklama veya Ünvan...")
        self.txt_flt_aciklama.textChanged.connect(self._apply_text_filters)
        bar.addWidget(self.txt_flt_aciklama, 1)

        return bar

    # ------------------------------------------------------------------
    # 3. ZİRVE ALT TOPLAM VE KDV MODU ŞERİDİ
    # ------------------------------------------------------------------
    def _build_footer_bar(self) -> QtWidgets.QFrame:
        frame = QtWidgets.QFrame()
        frame.setStyleSheet(
            "QFrame { background: #FFFFFF; border: 1px solid #B0C4DE; border-top: 2px solid #1E4976; border-radius: 4px; padding: 4px; }"
        )
        hl = QtWidgets.QHBoxLayout(frame)
        hl.setContentsMargins(8, 4, 8, 4)
        hl.setSpacing(12)

        # Sol taraf: KDV Dahil / Hariç Radyo Butonları ve Durum Rozeti
        kdv_grp = QtWidgets.QHBoxLayout()
        lbl_kdv_title = QtWidgets.QLabel("KDV:")
        lbl_kdv_title.setStyleSheet("font-weight: bold; color: #16324F;")
        kdv_grp.addWidget(lbl_kdv_title)

        self.rb_kdv_haric = QtWidgets.QRadioButton("Hariç")
        self.rb_kdv_dahil = QtWidgets.QRadioButton("Dahil")
        self.rb_kdv_haric.setChecked(True)
        self.rb_kdv_haric.toggled.connect(self._on_kdv_radio_toggled)
        kdv_grp.addWidget(self.rb_kdv_haric)
        kdv_grp.addWidget(self.rb_kdv_dahil)

        self.lbl_kdv_badge = QtWidgets.QLabel("KDV (Hariç) [D Tuşu]")
        self.lbl_kdv_badge.setStyleSheet(
            "background: #E3F2FD; color: #0D47A1; font-weight: bold; padding: 3px 8px; border-radius: 3px; font-size: 11px; border: 1px solid #90CAF9;"
        )
        kdv_grp.addWidget(self.lbl_kdv_badge)
        hl.addLayout(kdv_grp)

        self.lbl_sira_cnt = QtWidgets.QLabel("Kayıt: 0")
        self.lbl_sira_cnt.setStyleSheet("font-weight: bold; color: #546E7A; padding-left: 8px;")
        hl.addWidget(self.lbl_sira_cnt)

        hl.addStretch(1)

        # Sağ taraf: Zirve Toplamları
        label_emtia = "Alınan Mal:" if self.sayfa_turu == "GIDER" else "Satılan Mal:"
        label_masraf = "Masraflar:" if self.sayfa_turu == "GIDER" else "Hizmet/Diğer:"
        label_kdv = "İnd.KDV:" if self.sayfa_turu == "GIDER" else "Hesap.KDV:"

        self.lbl_tot_emtia = QtWidgets.QLabel(f"{label_emtia} 0,00 TL")
        self.lbl_tot_emtia.setStyleSheet(
            "background: #E8F5E9; color: #1B5E20; padding: 3px 8px; border-radius: 3px; font-weight: bold;"
        )
        hl.addWidget(self.lbl_tot_emtia)

        self.lbl_tot_masraf = QtWidgets.QLabel(f"{label_masraf} 0,00 TL")
        self.lbl_tot_masraf.setStyleSheet(
            "background: #EDE7F6; color: #4A148C; padding: 3px 8px; border-radius: 3px; font-weight: bold;"
        )
        hl.addWidget(self.lbl_tot_masraf)

        self.lbl_tot_kdv = QtWidgets.QLabel(f"{label_kdv} 0,00 TL")
        self.lbl_tot_kdv.setStyleSheet(
            "background: #E3F2FD; color: #0D47A1; padding: 3px 8px; border-radius: 3px; font-weight: bold;"
        )
        hl.addWidget(self.lbl_tot_kdv)

        self.lbl_tot_genel = QtWidgets.QLabel("GENEL TOPLAM: 0,00 TL")
        self.lbl_tot_genel.setStyleSheet(
            "background: #FFF9C4; color: #B71C1C; padding: 4px 12px; border: 1px solid #E09F3E; border-radius: 4px; font-size: 13px; font-weight: bold;"
        )
        hl.addWidget(self.lbl_tot_genel)
        return frame

    # ------------------------------------------------------------------
    # D TUŞU İLE KDV DAHİL / HARİÇ GEÇİŞİ
    # ------------------------------------------------------------------
    def toggle_kdv_mode(self, row: int | None = None, entered_val: float | None = None) -> None:
        """Kullanıcı tutar alanındayken [D] tuşuna bastığında KDV modunu değiştirir."""
        self.kdv_dahil = not self.kdv_dahil
        self.rb_kdv_dahil.setChecked(self.kdv_dahil)
        self.rb_kdv_haric.setChecked(not self.kdv_dahil)
        self._update_kdv_badge()

        if row is None:
            row = self.table.currentRow()
        if 0 <= row < self.table.rowCount():
            self._recalculate_row(row, override_val=entered_val)

    def _on_kdv_radio_toggled(self) -> None:
        self.kdv_dahil = self.rb_kdv_dahil.isChecked()
        self._update_kdv_badge()
        row = self.table.currentRow()
        if 0 <= row < self.table.rowCount():
            self._recalculate_row(row)

    def _update_kdv_badge(self) -> None:
        if self.kdv_dahil:
            self.lbl_kdv_badge.setText("KDV (DAHİL - İç Yüzde) [D Tuşu]")
            self.lbl_kdv_badge.setStyleSheet(
                "background: #E8F5E9; color: #1B5E20; font-weight: bold; padding: 3px 8px; border-radius: 3px; font-size: 11px; border: 1px solid #81C784;"
            )
        else:
            self.lbl_kdv_badge.setText("KDV (HARİÇ) [D Tuşu]")
            self.lbl_kdv_badge.setStyleSheet(
                "background: #E3F2FD; color: #0D47A1; font-weight: bold; padding: 3px 8px; border-radius: 3px; font-size: 11px; border: 1px solid #90CAF9;"
            )

    # ------------------------------------------------------------------
    # VERİTABANINDAN YÜKLEME VE TABLOYA AKTARMA
    # ------------------------------------------------------------------
    def load_from_db(self) -> None:
        self._updating_cells = True
        try:
            records = self.repo.list_isletme_kayitlari(self.firma_id, self.sayfa_turu)
            self.table.setRowCount(0)

            # Filtreleme (Seçilen ay)
            if self.secili_ay > 0:
                ay_prefix = f"-{self.secili_ay:02d}-"
                records = [r for r in records if ay_prefix in r["kayit_tarihi"]]

            self.table.setRowCount(len(records))
            for i, r in enumerate(records):
                self._populate_row(i, r)

            # Hızlı veri girişi için her zaman en az 15 satır hazır olsun
            if len(records) < 15:
                for _ in range(15 - len(records)):
                    self.add_empty_row()

            self._recalculate_totals()
            self._apply_text_filters()
        finally:
            self._updating_cells = False

    def _populate_row(self, row_idx: int, r: dict[str, Any]) -> None:
        kod = r.get("islem_kodu") or ("ML" if r.get("alt_tur") in ("MAL_ALIS", "MAL_SATIS") else "MS")
        vals = [
            kod,
            r.get("hesap_kodu", ""),
            r.get("belge_tarihi") or r.get("kayit_tarihi", ""),
            r.get("belge_no", ""),
            r.get("aciklama") or r.get("cari_unvan", ""),
            f"{int(r['kdv_orani'])}",
            fmt_money(r["matrah_tutar"]),
            fmt_money(r["kdv_tutar"]),
            fmt_money(r["toplam_tutar"]),
            r.get("stok_kodu", ""),
            str(r.get("miktar", "")) if r.get("miktar") else "",
            r.get("vergi_no", ""),
        ]
        bold_font = QtGui.QFont("DejaVu Sans", 9, QtGui.QFont.Bold)
        for col_idx, text in enumerate(vals):
            it = QtWidgets.QTableWidgetItem(text)
            if col_idx == self.COL_KOD:
                it.setFont(bold_font)
                it.setBackground(QtGui.QColor("#FFF9C4"))
                it.setTextAlignment(QtCore.Qt.AlignCenter)
                it.setData(QtCore.Qt.UserRole, int(r["id"]))  # DB ID'sini sakla
            elif col_idx in (self.COL_HESAP_KODU, self.COL_EVRAK_TARIHI, self.COL_EVRAK_NO, self.COL_KDV_ORAN, self.COL_STOK_KODU, self.COL_VERGI_NO):
                it.setTextAlignment(QtCore.Qt.AlignCenter)
            elif col_idx in (self.COL_TUTAR, self.COL_KDV, self.COL_TOPLAM, self.COL_MIKTAR):
                it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                it.setFont(QtGui.QFont("monospace", 9, QtGui.QFont.Bold))
                if col_idx == self.COL_TOPLAM:
                    it.setBackground(QtGui.QColor("#FFFDE7"))
            self.table.setItem(row_idx, col_idx, it)

    def add_empty_row(self) -> int:
        r = self.table.rowCount()
        self.table.insertRow(r)
        bugun = date.today()
        if self.secili_ay > 0:
            try:
                tarih_str = date(bugun.year, self.secili_ay, 1).strftime("%d.%m.%Y")
            except Exception:
                tarih_str = bugun.strftime("%d.%m.%Y")
        else:
            tarih_str = bugun.strftime("%d.%m.%Y")

        default_kod = "ML"
        vals = [
            default_kod,  # Kod
            "",           # Hesap Kodu
            tarih_str,    # Evrak Tarihi
            "",           # Evrak No
            "",           # Açıklama
            "20",         # KDV%
            "",           # Tutar
            "",           # İnd.KDV / Hesap.KDV
            "",           # Toplam
            "",           # Stok Kodu
            "",           # Miktar
            "",           # Vergi / TC No
        ]
        bold_font = QtGui.QFont("DejaVu Sans", 9, QtGui.QFont.Bold)
        for col_idx, text in enumerate(vals):
            it = QtWidgets.QTableWidgetItem(text)
            if col_idx == self.COL_KOD:
                it.setFont(bold_font)
                it.setBackground(QtGui.QColor("#FFF9C4"))
                it.setTextAlignment(QtCore.Qt.AlignCenter)
                it.setData(QtCore.Qt.UserRole, None)  # Yeni satır
            elif col_idx in (self.COL_HESAP_KODU, self.COL_EVRAK_TARIHI, self.COL_EVRAK_NO, self.COL_KDV_ORAN, self.COL_STOK_KODU, self.COL_VERGI_NO):
                it.setTextAlignment(QtCore.Qt.AlignCenter)
            elif col_idx in (self.COL_TUTAR, self.COL_KDV, self.COL_TOPLAM, self.COL_MIKTAR):
                it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                it.setFont(QtGui.QFont("monospace", 9, QtGui.QFont.Bold))
                if col_idx == self.COL_TOPLAM:
                    it.setBackground(QtGui.QColor("#FFFDE7"))
            self.table.setItem(r, col_idx, it)

        self._recalculate_totals()
        return r

    def is_row_processed(self, row: int) -> bool:
        """Satırda herhangi bir tutar, açıklama, evrak no veya hesap kodu işlenmiş mi kontrol eder."""
        if row < 0 or row >= self.table.rowCount():
            return False
        for col in (
            self.COL_TUTAR,
            self.COL_TOPLAM,
            self.COL_ACIKLAMA,
            self.COL_EVRAK_NO,
            self.COL_HESAP_KODU,
            self.COL_VERGI_NO,
        ):
            it = self.table.item(row, col)
            if it and it.text().strip():
                return True
        return False

    def add_row_cloned_from(self, src_row: int) -> int:
        """Yeni satır ekler ve üstteki satırın tutar kısımları (Tutar/KDV/Toplam) hariç tüm alanlarını alt satıra kopyalar."""
        new_r = self.add_empty_row()
        if src_row < 0 or src_row >= new_r:
            return new_r
        tutar_cols = {self.COL_TUTAR, self.COL_KDV, self.COL_TOPLAM}
        self._updating_cells = True
        try:
            for col in range(self.table.columnCount()):
                dst_it = self.table.item(new_r, col)
                src_it = self.table.item(src_row, col)
                if not dst_it or not src_it:
                    continue
                if col in tutar_cols:
                    dst_it.setText("")
                else:
                    dst_it.setText(src_it.text())
                if col == self.COL_KOD:
                    dst_it.setData(QtCore.Qt.UserRole, None)  # Yeni kayıt olarak işaretle
        finally:
            self._updating_cells = False
        self._recalculate_totals()
        return new_r

    # ------------------------------------------------------------------
    # CANLI HÜCRE HESAPLAMALARI
    # ------------------------------------------------------------------
    def _on_cell_changed(self, item: QtWidgets.QTableWidgetItem) -> None:
        if self._updating_cells or item is None:
            return
        col = item.column()
        row = item.row()

        if col == self.COL_KOD:
            kod = item.text().strip().upper()
            self._on_kod_applied(row, kod)
        elif col in (self.COL_TUTAR, self.COL_KDV, self.COL_TOPLAM, self.COL_KDV_ORAN):
            self._recalculate_row(row, changed_col=col)

    def _on_kod_applied(self, row: int, kod: str) -> None:
        self._updating_cells = True
        try:
            # Otomatik KDV Oranı Belirle
            kdv_it = self.table.item(row, self.COL_KDV_ORAN)
            aciklama_it = self.table.item(row, self.COL_ACIKLAMA)

            kod_list = (
                ZIRVE_GIDER_KOD_LISTESI
                if self.sayfa_turu == "GIDER"
                else ZIRVE_GELIR_KOD_LISTESI
            )
            match = next((item for item in kod_list if item[0] == kod), None)
            if match and kdv_it:
                kdv_it.setText(str(int(match[4])))
                if aciklama_it and not aciklama_it.text().strip():
                    aciklama_it.setText(match[1])

            if kod in ("DB", "DV"):
                # Demirbaş KDV'si doğrudan KDV alanına girilir
                tutar_it = self.table.item(row, self.COL_TUTAR)
                if tutar_it:
                    tutar_it.setText("")
        finally:
            self._updating_cells = False
        self._recalculate_row(row)

    def _recalculate_row(
        self, row: int, changed_col: int | None = None, override_val: float | None = None
    ) -> None:
        if self._updating_cells:
            return
        self._updating_cells = True
        try:
            kod_it = self.table.item(row, self.COL_KOD)
            oran_it = self.table.item(row, self.COL_KDV_ORAN)
            tutar_it = self.table.item(row, self.COL_TUTAR)
            kdv_it = self.table.item(row, self.COL_KDV)
            top_it = self.table.item(row, self.COL_TOPLAM)

            kod = kod_it.text().strip().upper() if kod_it else "ML"
            oran_val = _parse_float(oran_it.text()) if oran_it else 20.0
            val_tutar = override_val if override_val is not None else (_parse_float(tutar_it.text()) if tutar_it else 0.0)
            val_kdv = _parse_float(kdv_it.text()) if kdv_it else 0.0
            val_toplam = _parse_float(top_it.text()) if top_it else 0.0

            if kod in ("DB", "DV"):
                # Demirbaş KDV: Yalnızca KDV sütununa tutar girilir (Zirve Kılavuzu Örnek 4)
                if changed_col == self.COL_KDV or (val_kdv > 0 and val_tutar == 0):
                    kdv = val_kdv
                else:
                    kdv = val_tutar if val_tutar > 0 else val_toplam
                if tutar_it: tutar_it.setText("")
                if kdv_it: kdv_it.setText(fmt_money(kdv) if kdv > 0 else "")
                if top_it: top_it.setText(fmt_money(kdv) if kdv > 0 else "")
                self._recalculate_totals()
                return

            if changed_col == self.COL_TOPLAM and val_toplam > 0 and val_tutar == 0:
                # Toplamdan iç yüzde ile matrah ve KDV ayrıştır
                matrah = round(val_toplam / (1.0 + (oran_val / 100.0)), 2)
                kdv = round(val_toplam - matrah, 2)
                if tutar_it: tutar_it.setText(fmt_money(matrah))
                if kdv_it: kdv_it.setText(fmt_money(kdv))
            elif val_tutar > 0:
                if self.kdv_dahil:
                    # KDV DAHİL MODU (İç Yüzde)
                    # Girilen tutar KDV dahil tutardır
                    matrah = round(val_tutar / (1.0 + (oran_val / 100.0)), 2)
                    kdv = round(val_tutar - matrah, 2)
                    toplam = round(val_tutar, 2)
                    if tutar_it: tutar_it.setText(fmt_money(matrah))
                    if kdv_it: kdv_it.setText(fmt_money(kdv))
                    if top_it: top_it.setText(fmt_money(toplam))
                else:
                    # KDV HARİÇ MODU
                    # Girilen tutar matrahtır
                    matrah = round(val_tutar, 2)
                    kdv = round(matrah * oran_val / 100.0, 2)
                    toplam = round(matrah + kdv, 2)
                    if tutar_it: tutar_it.setText(fmt_money(matrah))
                    if kdv_it: kdv_it.setText(fmt_money(kdv))
                    if top_it: top_it.setText(fmt_money(toplam))

            self._recalculate_totals()
        finally:
            self._updating_cells = False

    def _recalculate_totals(self) -> None:
        tot_emtia = 0.0
        tot_masraf = 0.0
        tot_kdv = 0.0
        tot_genel = 0.0
        dolu_sayisi = 0

        emtia_kodlari = (
            "ML", "MI", "Mİ", "MK", "DE", "MM", "MZ", "TT", "TZ", "İS",
            "GD-01", "GD-10", "GD-20", "GL-01", "GL-10", "GL-20"
        )

        for r in range(self.table.rowCount()):
            kod_it = self.table.item(r, self.COL_KOD)
            tutar_it = self.table.item(r, self.COL_TUTAR)
            kdv_it = self.table.item(r, self.COL_KDV)
            top_it = self.table.item(r, self.COL_TOPLAM)

            kod = kod_it.text().strip().upper() if kod_it else "ML"
            t_val = _parse_float(tutar_it.text()) if tutar_it else 0.0
            k_val = _parse_float(kdv_it.text()) if kdv_it else 0.0
            tot_val = _parse_float(top_it.text()) if top_it else 0.0

            if t_val > 0 or k_val > 0 or tot_val > 0:
                dolu_sayisi += 1
                if kod in emtia_kodlari:
                    tot_emtia += t_val
                elif kod not in ("DB", "DV"):
                    tot_masraf += t_val
                tot_kdv += k_val
                tot_genel += tot_val

        label_emtia = "Alınan Mal:" if self.sayfa_turu == "GIDER" else "Satılan Mal:"
        label_masraf = "Masraflar:" if self.sayfa_turu == "GIDER" else "Hizmet/Diğer:"
        label_kdv = "İnd.KDV:" if self.sayfa_turu == "GIDER" else "Hesap.KDV:"

        self.lbl_sira_cnt.setText(f"Dolu: {dolu_sayisi} / {self.table.rowCount()}")
        self.lbl_tot_emtia.setText(f"{label_emtia} {fmt_money(tot_emtia)} TL")
        self.lbl_tot_masraf.setText(f"{label_masraf} {fmt_money(tot_masraf)} TL")
        self.lbl_tot_kdv.setText(f"{label_kdv} {fmt_money(tot_kdv)} TL")
        self.lbl_tot_genel.setText(f"GENEL TOPLAM: {fmt_money(tot_genel)} TL")

    # ------------------------------------------------------------------
    # FİLTRELEME VE EYLEMLER
    # ------------------------------------------------------------------
    def _on_filtre_radio_toggled(self) -> None:
        self.cb_ay.setEnabled(self.rb_filtre_ay.isChecked())
        if self.rb_filtre_ay.isChecked():
            self.secili_ay = self.cb_ay.currentIndex() + 1
        else:
            self.secili_ay = 0
        self.load_from_db()

    def _on_ay_changed(self) -> None:
        if self.rb_filtre_ay.isChecked():
            self.secili_ay = self.cb_ay.currentIndex() + 1
            self.load_from_db()

    def _apply_text_filters(self) -> None:
        evrak_flt = self.txt_flt_evrak.text().strip().lower()
        vkn_flt = self.txt_flt_vkn.text().strip().lower()
        acik_flt = self.txt_flt_aciklama.text().strip().lower()

        for r in range(self.table.rowCount()):
            it_evrak = self.table.item(r, self.COL_EVRAK_NO)
            it_vkn = self.table.item(r, self.COL_VERGI_NO)
            it_acik = self.table.item(r, self.COL_ACIKLAMA)

            txt_evrak = it_evrak.text().strip().lower() if it_evrak else ""
            txt_vkn = it_vkn.text().strip().lower() if it_vkn else ""
            txt_acik = it_acik.text().strip().lower() if it_acik else ""

            match = (
                (not evrak_flt or evrak_flt in txt_evrak)
                and (not vkn_flt or vkn_flt in txt_vkn)
                and (not acik_flt or acik_flt in txt_acik)
            )
            self.table.setRowHidden(r, not match)

    def open_kod_rehberi(self) -> None:
        dlg = IsletmeKodRehberiDialog(self.repo, self.firma_id, self.sayfa_turu, parent=self)
        if dlg.exec_() == QtWidgets.QDialog.Accepted and dlg.secilen_kod:
            r = self.table.currentRow()
            if r < 0:
                r = self.add_empty_row()
            kod_it = self.table.item(r, self.COL_KOD)
            if kod_it:
                kod = dlg.secilen_kod["kod"]
                kod_it.setText(kod)
                self._on_kod_applied(r, kod)
            self.table.setCurrentCell(r, self.COL_ACIKLAMA)

    def delete_selected_row(self) -> None:
        r = self.table.currentRow()
        if r < 0:
            return
        kod_it = self.table.item(r, self.COL_KOD)
        db_id = kod_it.data(QtCore.Qt.UserRole) if kod_it else None

        ans = QtWidgets.QMessageBox.question(
            self,
            "Satır Sil",
            f"{r + 1}. sıradaki işletme defteri satırını silmek istiyor musunuz?",
            QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No,
        )
        if ans == QtWidgets.QMessageBox.Yes:
            if db_id:
                self.repo.delete_isletme_kaydi(int(db_id))
            self.table.removeRow(r)
            self._recalculate_totals()
            self.veri_degisti.emit()

    def save_to_db(self) -> None:
        """Tablodaki tüm dolu satırları topluca veritabanına kaydeder."""
        kaydedilen_sayisi = 0
        try:
            emtia_kodlari = (
                "ML", "MI", "Mİ", "MK", "DE", "MM", "MZ", "TT", "TZ", "İS",
                "GD-01", "GD-10", "GD-20", "GL-01", "GL-10", "GL-20"
            )

            for r in range(self.table.rowCount()):
                kod_it = self.table.item(r, self.COL_KOD)
                tutar_it = self.table.item(r, self.COL_TUTAR)
                kdv_it = self.table.item(r, self.COL_KDV)
                top_it = self.table.item(r, self.COL_TOPLAM)

                val_tutar = _parse_float(tutar_it.text()) if tutar_it else 0.0
                val_kdv = _parse_float(kdv_it.text()) if kdv_it else 0.0
                val_toplam = _parse_float(top_it.text()) if top_it else 0.0

                if val_tutar <= 0 and val_kdv <= 0 and val_toplam <= 0:
                    continue  # Boş satırı atla

                db_id = kod_it.data(QtCore.Qt.UserRole) if kod_it else None

                kod = kod_it.text().strip().upper() if kod_it else "ML"
                h_kodu = self.table.item(r, self.COL_HESAP_KODU).text().strip()
                tarih = self.table.item(r, self.COL_EVRAK_TARIHI).text().strip()
                if not tarih:
                    tarih = date.today().strftime("%d.%m.%Y")
                evrak_no = self.table.item(r, self.COL_EVRAK_NO).text().strip()
                aciklama = self.table.item(r, self.COL_ACIKLAMA).text().strip()
                kdv_oran = _parse_float(self.table.item(r, self.COL_KDV_ORAN).text())
                stok_kodu = self.table.item(r, self.COL_STOK_KODU).text().strip()
                miktar = _parse_float(self.table.item(r, self.COL_MIKTAR).text())
                vergi_no = self.table.item(r, self.COL_VERGI_NO).text().strip()

                is_mal = kod in emtia_kodlari
                is_demirbas = kod in ("DB", "DV", "DA", "MS-AM")

                alt_tur = (
                    "SABIT_KIYMET" if is_demirbas
                    else "MAL_ALIS" if (self.sayfa_turu == "GIDER" and is_mal)
                    else "MAL_SATIS" if (self.sayfa_turu == "GELIR" and is_mal)
                    else "HIZMET_GELIR" if (self.sayfa_turu == "GELIR" and kod in ("HZ", "HK", "HZ-20"))
                    else "DIGER_GELIR" if self.sayfa_turu == "GELIR"
                    else "GIDER"
                )

                yeni_id = self.repo.save_isletme_kaydi(
                    firma_id=self.firma_id,
                    sayfa_turu=self.sayfa_turu,
                    kayit_tarihi=tarih,
                    belge_tarihi=tarih,
                    belge_no=evrak_no,
                    belge_turu="FT",
                    islem_kodu=kod,
                    alt_tur=alt_tur,
                    cari_unvan=aciklama,
                    vergi_no=vergi_no,
                    aciklama=aciklama,
                    kdv_orani=kdv_oran,
                    matrah_tutar=val_tutar,
                    kdv_tutar=val_kdv,
                    kayit_id=int(db_id) if db_id else None,
                    hesap_kodu=h_kodu,
                    stok_kodu=stok_kodu,
                    miktar=miktar,
                )
                if kod_it:
                    kod_it.setData(QtCore.Qt.UserRole, yeni_id)
                kaydedilen_sayisi += 1

            QtWidgets.QMessageBox.information(
                self,
                "Kayıt Başarılı",
                f"{kaydedilen_sayisi} adet {self.sayfa_turu} kaydı başarıyla kaydedildi.",
            )
            self.load_from_db()
            self.veri_degisti.emit()
        except Exception as exc:
            QtWidgets.QMessageBox.critical(
                self, "Kayıt Hatası", f"İşletme defteri kaydedilirken hata oluştu:\n{exc}"
            )

    def copy_current_row(self) -> None:
        r = self.table.currentRow()
        if r < 0:
            return
        vals = [self.table.item(r, c).text() if self.table.item(r, c) else "" for c in range(self.table.columnCount())]
        new_r = self.add_empty_row()
        for c, text in enumerate(vals):
            it = self.table.item(new_r, c)
            if it:
                it.setText(text)
        self.recalc_totals()

    def print_preview(self) -> None:
        firma = self.repo.get_firma(self.firma_id) or {}
        firma_unvan = firma.get("unvan", "İşletme")
        tur_ad = "GİDER SAYFASI" if self.sayfa_turu == "GIDER" else "GELİR SAYFASI"
        rows_html = []
        for r in range(self.table.rowCount()):
            it_kod = self.table.item(r, self.COL_KOD)
            if not it_kod or not it_kod.text().strip():
                continue
            cols = [
                self.table.item(r, self.COL_SIRA).text() if self.table.item(r, self.COL_SIRA) else "",
                self.table.item(r, self.COL_TARIH).text() if self.table.item(r, self.COL_TARIH) else "",
                self.table.item(r, self.COL_EVRAK_NO).text() if self.table.item(r, self.COL_EVRAK_NO) else "",
                self.table.item(r, self.COL_KOD).text() if self.table.item(r, self.COL_KOD) else "",
                self.table.item(r, self.COL_ACIKLAMA).text() if self.table.item(r, self.COL_ACIKLAMA) else "",
                self.table.item(r, self.COL_KDV_ORAN).text() if self.table.item(r, self.COL_KDV_ORAN) else "",
                self.table.item(r, self.COL_TUTAR).text() if self.table.item(r, self.COL_TUTAR) else "0.00",
                self.table.item(r, self.COL_KDV).text() if self.table.item(r, self.COL_KDV) else "0.00",
                self.table.item(r, self.COL_TOPLAM).text() if self.table.item(r, self.COL_TOPLAM) else "0.00",
            ]
            rows_html.append(
                f"<tr><td>{cols[0]}</td><td>{cols[1]}</td><td>{cols[2]}</td><td>{cols[3]}</td>"
                f"<td>{cols[4]}</td><td align='center'>{cols[5]}</td><td align='right'>{cols[6]}</td>"
                f"<td align='right'>{cols[7]}</td><td align='right'>{cols[8]}</td></tr>"
            )
        html = f"""
        <html>
        <head><style>
        body {{ font-family: sans-serif; font-size: 11px; }}
        table {{ width: 100%; border-collapse: collapse; margin-top: 10px; }}
        th, td {{ border: 1px solid #ccc; padding: 4px 6px; }}
        th {{ background: #f0f4f8; font-weight: bold; }}
        </style></head>
        <body>
        <h2>{firma_unvan} — İŞLETME DEFTERİ {tur_ad}</h2>
        <p>Tarih: {date.today().strftime('%d.%m.%Y')}</p>
        <table>
        <thead>
        <tr><th>Sıra</th><th>Tarih</th><th>Evrak No</th><th>Kod</th><th>Açıklama</th><th>KDV %</th><th>Matrah/Tutar</th><th>KDV</th><th>Toplam</th></tr>
        </thead>
        <tbody>
        {''.join(rows_html)}
        </tbody>
        </table>
        </body></html>
        """
        dlg = HtmlReportDialog(
            f"İşletme Defteri {tur_ad} — Yazdır / PDF",
            html,
            default_pdf_name=f"isletme_{self.sayfa_turu.lower()}_{self.firma_id}.pdf",
            parent=self,
        )
        if QtWidgets.QApplication.platformName() != "offscreen":
            dlg.exec_()

    def _on_table_context_menu(self, pos: QtCore.QPoint) -> QtWidgets.QMenu:
        row = self.table.rowAt(pos.y())
        if row >= 0:
            self.table.selectRow(row)
        menu = QtWidgets.QMenu(self)

        tur = "Gider" if self.sayfa_turu == "GIDER" else "Gelir"
        act_add = menu.addAction(f"➕ Yeni {tur} Satırı Ekle [F3]")
        act_add.triggered.connect(self.add_empty_row)

        act_save = menu.addAction("💾 Değişiklikleri Kaydet [F2]")
        act_save.triggered.connect(self.save_to_db)

        act_kdv = menu.addAction("🔄 KDV Dahil / Hariç Değiştir [D Tuşu]")
        act_kdv.triggered.connect(self.toggle_kdv_mode)

        act_kopya = menu.addAction("📋 Satırı Kopyala / Çoğalt")
        act_kopya.triggered.connect(self.copy_current_row)

        menu.addSeparator()
        act_print = menu.addAction("🖨️ Sayfayı Yazdır / PDF [F8]")
        act_print.triggered.connect(self.print_preview)

        act_csv = menu.addAction("📊 CSV / Excel'e Aktar")
        act_csv.triggered.connect(lambda: export_table_to_csv(self, self.table, f"isletme_{self.sayfa_turu.lower()}.csv"))

        menu.addSeparator()
        act_del = menu.addAction("🗑️ Seçili Satırı Sil [Del]")
        act_del.triggered.connect(self.delete_selected_row)

        if QtWidgets.QApplication.platformName() != "offscreen":
            menu.exec_(self.table.viewport().mapToGlobal(pos))
        return menu



# ----------------------------------------------------------------------
# ZİRVE İŞLETME KOD REHBERİ DİYALOĞU
# ----------------------------------------------------------------------
class IsletmeKodRehberiDialog(QtWidgets.QDialog):
    """Zirve İşletme Defteri F1 Kod Rehberi penceresi."""

    def __init__(
        self,
        repo: Repository,
        firma_id: int,
        sayfa_turu: str,
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.sayfa_turu = sayfa_turu
        self.secilen_kod: dict[str, Any] | None = None

        baslik = "Gider İşlem Kodları Rehberi [F1]" if sayfa_turu == "GIDER" else "Gelir İşlem Kodları Rehberi [F1]"
        self.setWindowTitle(baslik)
        self.resize(720, 460)

        vbox = QtWidgets.QVBoxLayout(self)

        top = QtWidgets.QHBoxLayout()
        top.addWidget(QtWidgets.QLabel("Kod / Açıklama Ara:"))
        self.txt_ara = QtWidgets.QLineEdit()
        self.txt_ara.setPlaceholderText("Örn: ML, MS, KR, Kira, Ücret, Demirbaş, Mal...")
        self.txt_ara.textChanged.connect(self._refresh_list)
        top.addWidget(self.txt_ara, 1)
        vbox.addLayout(top)

        self.table = QtWidgets.QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["Kod", "Tuş No", "İşlem Açıklaması", "Kategori / Tür", "KDV %"])
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QtWidgets.QAbstractItemView.SingleSelection)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(0, QtWidgets.QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QtWidgets.QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(2, QtWidgets.QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(3, QtWidgets.QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(4, QtWidgets.QHeaderView.ResizeToContents)
        self.table.doubleClicked.connect(self._accept_selection)
        vbox.addWidget(self.table, 1)

        btns = QtWidgets.QHBoxLayout()
        info = QtWidgets.QLabel("İpucu: Tabloda satıra çift tıklayarak veya [Enter] tuşuyla seçebilirsiniz.")
        info.setStyleSheet("color: #455A64; font-style: italic;")
        btns.addWidget(info, 1)
        btn_sec = QtWidgets.QPushButton("Seç ve Aktar [Enter]")
        btn_sec.setObjectName("PrimaryBtn")
        btn_sec.clicked.connect(self._accept_selection)
        btn_iptal = QtWidgets.QPushButton("Vazgeç [ESC]")
        btn_iptal.clicked.connect(self.reject)
        btns.addWidget(btn_sec)
        btns.addWidget(btn_iptal)
        vbox.addLayout(btns)

        self._refresh_list()

    def _refresh_list(self) -> None:
        q = self.txt_ara.text().strip().lower()
        raw_list = (
            ZIRVE_GIDER_KOD_LISTESI
            if self.sayfa_turu == "GIDER"
            else ZIRVE_GELIR_KOD_LISTESI
        )
        filtered = [
            item for item in raw_list
            if not q or q in item[0].lower() or q in item[1].lower() or q in item[2].lower()
        ]
        self.table.setRowCount(len(filtered))
        bold_font = QtGui.QFont("DejaVu Sans", 10, QtGui.QFont.Bold)
        for i, (kod, ad, tus, alt, kdv) in enumerate(filtered):
            it0 = QtWidgets.QTableWidgetItem(kod)
            it0.setFont(bold_font)
            it0.setBackground(QtGui.QColor("#FFF9C4"))
            it0.setTextAlignment(QtCore.Qt.AlignCenter)
            it0.setData(QtCore.Qt.UserRole, {"kod": kod, "ad": ad, "alt_tur": alt, "kdv_orani": kdv})

            it1 = QtWidgets.QTableWidgetItem(tus or "-")
            it1.setTextAlignment(QtCore.Qt.AlignCenter)

            it2 = QtWidgets.QTableWidgetItem(ad)
            it3 = QtWidgets.QTableWidgetItem(alt)
            it4 = QtWidgets.QTableWidgetItem(f"%{int(kdv)}")
            it4.setTextAlignment(QtCore.Qt.AlignCenter)

            self.table.setItem(i, 0, it0)
            self.table.setItem(i, 1, it1)
            self.table.setItem(i, 2, it2)
            self.table.setItem(i, 3, it3)
            self.table.setItem(i, 4, it4)

        if filtered:
            self.table.selectRow(0)

    def _accept_selection(self) -> None:
        r = self.table.currentRow()
        if r >= 0 and self.table.item(r, 0):
            self.secilen_kod = self.table.item(r, 0).data(QtCore.Qt.UserRole)
            self.accept()


# ----------------------------------------------------------------------
# ANA İŞLETME DEFTERİ MODÜL PENCERESİ (4 SEKME)
# ----------------------------------------------------------------------
class IsletmeDefteriWidget(QtWidgets.QWidget):
    """Zirve Finansman İşletme Defteri Modülü Ana Arayüzü."""

    veri_degisti = QtCore.pyqtSignal()

    def __init__(
        self,
        repo: Repository,
        firma_id: int,
        close_callback: Any | None = None,
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.close_callback = close_callback

        vbox = QtWidgets.QVBoxLayout(self)
        vbox.setContentsMargins(6, 6, 6, 6)
        vbox.setSpacing(6)

        # Aktif firma işletme defteri değilse bilgilendir
        firma = self.repo.get_firma(self.firma_id) or {}
        if firma.get("defter_turu") != "ISLETME":
            uyari = QtWidgets.QLabel(
                "ℹ️ <b>Bilgilendirme:</b> Aktif firma 'Bilanço Esası (1. Sınıf)' olarak seçilidir. "
                "Eğitim ve pratik amacıyla İşletme Defteri modülünü de tam yetkiyle kullanabilirsiniz."
            )
            uyari.setStyleSheet(
                "background:#EFF6FF; color:#1E40AF; border:1px solid #BFDBFE; padding:6px 10px; border-radius:4px; font-size:11px;"
            )
            vbox.addWidget(uyari)

        # 4 Zirve Sekmesi
        self.tabs = QtWidgets.QTabWidget()
        self.gider_page = _ZirveLedgerGrid(repo, firma_id, "GIDER", self)
        self.gelir_page = _ZirveLedgerGrid(repo, firma_id, "GELIR", self)
        self.grid_gider = self.gider_page
        self.grid_gelir = self.gelir_page
        self.gider_page.veri_degisti.connect(self._on_changed)
        self.gelir_page.veri_degisti.connect(self._on_changed)

        self.tabs.addTab(self.gider_page, "Gider Sayfası (F10)")
        self.tabs.addTab(self.gelir_page, "Gelir Sayfası (F10)")
        self._build_ozet_tab()
        self._build_kdv_kontrol_tab()
        self._build_yanyana_tab()
        from zirvepardus.ui.raporlar import attach_raporlar_tab
        self.raporlar_tab = attach_raporlar_tab(self.tabs, self.repo, self.firma_id, "isletme_defteri")
        self.tabs.currentChanged.connect(self._on_tab_changed)
        vbox.addWidget(self.tabs, 1)

        from zirvepardus.ui.erp_adapter import get_active_erp_profile
        if get_active_erp_profile(parent) == "KLASIK":
            from zirvepardus.ui.zirve_classic_theme import apply_zirve_classic_to_widget, zirve_metal_btn

            z_top = QtWidgets.QHBoxLayout()
            z_top.setSpacing(6)
            zb_kay = zirve_metal_btn("Kaydet (F2)", min_h=24, primary_blue=True)
            zb_ekl = zirve_metal_btn("Satır Ekle (F3)", min_h=24)
            zb_sil = zirve_metal_btn("Sil (Ctrl+Delete)", min_h=24)
            zb_kdv = zirve_metal_btn("KDV Kontrolü (F6)", min_h=24)
            zb_ozet = zirve_metal_btn("Hesap Özeti (Alt+H)", min_h=24)
            zb_rap = zirve_metal_btn("Raporlar (F12)", min_h=24)
            self.zb_excel = zirve_metal_btn("Excel Yükle (Ctrl+Shift+X)", min_h=24)
            self.zb_kdv_beyan = zirve_metal_btn("KDV Beyannamesi (Alt+K)", text_color="#8B0000", min_h=24)
            zb_kap = zirve_metal_btn("Kapat (Esc)", text_color="#8B0000", min_h=24)
            zb_kay.clicked.connect(self.handle_f2)
            zb_ekl.clicked.connect(self.handle_f3)
            zb_sil.clicked.connect(self.handle_delete)
            zb_kdv.clicked.connect(lambda: self.tabs.setCurrentIndex(3))
            zb_ozet.clicked.connect(self.open_hesap_ozeti_dialog)
            self.zb_ozet = zb_ozet
            zb_rap.clicked.connect(self.print_ozet)
            self.zb_excel.clicked.connect(self.open_excel_veri_cekme_dialog)
            self.zb_kdv_beyan.clicked.connect(self.open_kdv_beyannamesi_dialog)
            zb_kap.clicked.connect(self.handle_esc)
            for zb in (zb_kay, zb_ekl, zb_sil, zb_kdv, zb_ozet, zb_rap, self.zb_excel, self.zb_kdv_beyan, zb_kap):
                z_top.addWidget(zb, 1)
            vbox.insertLayout(0, z_top)

            z_bot = QtWidgets.QHBoxLayout()
            z_bot.setSpacing(8)
            self.zb_kdv_ozet = zirve_metal_btn("KDV Özeti (Alt+Ö)", min_h=23)
            self.zb_kdv_gec = zirve_metal_btn("KDV Sayfasına Geç (Alt+K)", text_color="#8B0000", min_h=23)
            self.zb_muh_gec = zirve_metal_btn("Muhtasar Sayfasına Geç (Alt+U)", text_color="#8B0000", min_h=23)
            self.zb_kdv_ozet.clicked.connect(lambda: self.tabs.setCurrentIndex(3))
            self.zb_kdv_gec.clicked.connect(self.open_kdv_beyannamesi_dialog)
            self.zb_muh_gec.clicked.connect(lambda: self.tabs.setCurrentIndex(2))
            for zb in (self.zb_kdv_ozet, self.zb_kdv_gec, self.zb_muh_gec):
                z_bot.addWidget(zb, 1)
            vbox.addLayout(z_bot)

            apply_zirve_classic_to_widget(self)

        # Alt Fonksiyon Tuşları Şeridi
        vbox.addWidget(
            FunctionKeyBar(
                self,
                [
                    ("F1", "Kod Rehberi", self.handle_f1),
                    ("F2", "Defteri Kaydet", self.handle_f2),
                    ("F3", "Satır Ekle", self.handle_f3),
                    ("F5", "Yenile", self.handle_f5),
                    ("F6", "KDV Kontrolü", lambda: self.tabs.setCurrentIndex(3)),
                    ("F8", "Defter / Özet Yazdır (PDF)", self.print_ozet),
                    ("F10", "Gelir/Gider Geçiş", self.toggle_sayfa),
                    ("Ctrl+Delete", "Satır Sil", self.handle_delete),
                    ("Esc", "Modülü Kapat", self.handle_esc),
                ],
            )
        )

        from zirvepardus.ui.erp_adapter import attach_erp_strip
        attach_erp_strip(
            self,
            vbox,
            "isletme_defteri",
            on_new=self.handle_f3,
            on_save=self.handle_f2,
            on_guide=self.handle_f1,
            f9_actions=[
                ("Gelir / Gider Geçişi (F10)", self.toggle_sayfa),
                ("KDV Kontrolü", lambda: self.tabs.setCurrentIndex(3)),
                ("İşletme Hesabı Özeti", lambda: self.tabs.setCurrentIndex(2)),
                ("Defter / Özet Yazdır", self.print_ozet),
            ],
        )

    # ------------------------------------------------------------------
    # SEKME 3: VUK 194 İŞLETME HESABI ÖZETİ (Zirve image-309 Tasarımı)
    # ------------------------------------------------------------------
    def _build_ozet_tab(self) -> None:
        page = QtWidgets.QWidget()
        vbox = QtWidgets.QVBoxLayout(page)
        vbox.setContentsMargins(8, 8, 8, 8)
        vbox.setSpacing(8)

        emtia_grp = QtWidgets.QGroupBox("Dönem Başı ve Dönem Sonu Emtia (Stok) Mevcudu")
        el = QtWidgets.QHBoxLayout(emtia_grp)
        firma = self.repo.get_firma(self.firma_id) or {}

        el.addWidget(QtWidgets.QLabel("Dönem Başı Emtia (TL):"))
        self.spn_db = QtWidgets.QDoubleSpinBox()
        self.spn_db.setRange(0.0, 999_999_999.0)
        self.spn_db.setDecimals(2)
        self.spn_db.setMaximumWidth(150)
        self.spn_db.setValue(float(firma.get("donem_basi_emtia", 0.0)))
        el.addWidget(self.spn_db)

        el.addWidget(QtWidgets.QLabel("Dönem Sonu Emtia (TL):"))
        self.spn_ds = QtWidgets.QDoubleSpinBox()
        self.spn_ds.setRange(0.0, 999_999_999.0)
        self.spn_ds.setDecimals(2)
        self.spn_ds.setMaximumWidth(150)
        self.spn_ds.setValue(float(firma.get("donem_sonu_emtia", 0.0)))
        el.addWidget(self.spn_ds)

        btn_emtia_kaydet = QtWidgets.QPushButton("Emtia Mevcutlarını Kaydet ve Özeti Hesapla")
        btn_emtia_kaydet.setObjectName("PrimaryBtn")
        btn_emtia_kaydet.clicked.connect(self._save_emtia)
        el.addWidget(btn_emtia_kaydet)
        el.addStretch(1)

        btn_csv_gid = QtWidgets.QPushButton("Gider CSV")
        btn_csv_gid.clicked.connect(
            lambda: export_table_to_csv(self, self.gider_page.table, "isletme_gider_sayfasi.csv")
        )
        btn_csv_gel = QtWidgets.QPushButton("Gelir CSV")
        btn_csv_gel.clicked.connect(
            lambda: export_table_to_csv(self, self.gelir_page.table, "isletme_gelir_sayfasi.csv")
        )
        el.addWidget(btn_csv_gid)
        el.addWidget(btn_csv_gel)
        vbox.addWidget(emtia_grp)

        self.txt_ozet_html = QtWidgets.QTextBrowser()
        vbox.addWidget(self.txt_ozet_html, 1)

        self.tabs.addTab(page, "Hesap Özeti (Alt + H)")

    # ------------------------------------------------------------------
    # SEKME 4: AYLIK KDV KONTROL TABLOSU (KDV-1 BEYANNAME ÖZETİ)
    # ------------------------------------------------------------------
    def _build_kdv_kontrol_tab(self) -> None:
        page = QtWidgets.QWidget()
        vbox = QtWidgets.QVBoxLayout(page)
        vbox.setContentsMargins(8, 8, 8, 8)
        vbox.setSpacing(8)

        lbl_info = QtWidgets.QLabel(
            "Aylık KDV Dağılımı ve Defter-Beyan KDV Kontrol Tablosu (Hesaplanan vs İndirilecek KDV)"
        )
        lbl_info.setStyleSheet("font-size: 13px; font-weight: bold; color: #16324F;")
        vbox.addWidget(lbl_info)

        self.tbl_kdv_aylik = QtWidgets.QTableWidget(13, 5)
        self.tbl_kdv_aylik.setHorizontalHeaderLabels(
            ["Dönem / Ay", "İndirilecek KDV (Gider)", "Hesaplanan KDV (Gelir)", "Ödenecek KDV", "Sonraki Döneme Devreden KDV"]
        )
        self.tbl_kdv_aylik.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_kdv_aylik.setAlternatingRowColors(True)
        self.tbl_kdv_aylik.verticalHeader().setVisible(False)
        self.tbl_kdv_aylik.horizontalHeader().setSectionResizeMode(0, QtWidgets.QHeaderView.ResizeToContents)
        for c in range(1, 5):
            self.tbl_kdv_aylik.horizontalHeader().setSectionResizeMode(c, QtWidgets.QHeaderView.Stretch)
        vbox.addWidget(self.tbl_kdv_aylik, 1)

        self.tabs.addTab(page, "KDV Kontrolü (F6)")

    # ------------------------------------------------------------------
    # HESAPLAMALAR VE RAPORLAR
    # ------------------------------------------------------------------
    def _on_tab_changed(self, idx: int) -> None:
        if idx == 2:
            self.refresh_ozet()
        elif idx == 3:
            self.refresh_kdv_kontrol()
        elif idx == 4:
            self.refresh_yanyana()
        elif idx == 5 and hasattr(self, "raporlar_tab"):
            self.raporlar_tab.refresh_all()

    def _save_emtia(self) -> None:
        self.repo.update_firma(
            self.firma_id,
            {
                "donem_basi_emtia": self.spn_db.value(),
                "donem_sonu_emtia": self.spn_ds.value(),
            },
        )
        self.refresh_ozet()
        self.veri_degisti.emit()

    def refresh_ozet(self) -> None:
        ozet = self.repo.get_isletme_hesabi_ozeti(self.firma_id)
        firma = self.repo.get_firma(self.firma_id) or {}
        vkn = firma.get("vergi_no") or firma.get("tc_kimlik_no") or "-"

        kar_str = fmt_money(ozet["donem_kari"])
        zar_str = fmt_money(ozet["donem_zarari"])
        kar_color = "#2E7D32" if ozet["donem_kari"] > 0 else "#666"
        zar_color = "#C62828" if ozet["donem_zarari"] > 0 else "#666"

        html = f"""
        <html><head><style>
            body {{ font-family: DejaVu Sans, sans-serif; font-size: 12px; margin: 16px; color: #16324F; }}
            h2 {{ color: #C62828; margin-bottom: 2px; font-size: 17px; }}
            .sub {{ color: #546E7A; font-size: 11px; margin-bottom: 14px; }}
            table.t-acc {{ width: 100%; border-collapse: collapse; margin-top: 10px; font-size: 12px; }}
            table.t-acc th {{ background-color: #1E4976; color: #FFF; padding: 7px 10px; border: 1px solid #10253B; }}
            table.t-acc td {{ padding: 7px 10px; border: 1px solid #C5D1DE; }}
            .money {{ text-align: right; font-family: monospace; font-size: 13px; }}
            .bold-row {{ background-color: #F0F4F8; font-weight: bold; }}
            .kar-row {{ background-color: #E8F5E9; font-weight: bold; color: #1B5E20; }}
            .zarar-row {{ background-color: #FFEBEE; font-weight: bold; color: #B71C1C; }}
            .genel-row {{ background-color: #FFF9C4; font-weight: bold; font-size: 13px; border-top: 2px solid #E09F3E; }}
            .kdv-box {{ margin-top: 20px; background: #F8FAFC; border: 1px solid #CFD8DC; padding: 12px; border-radius: 4px; }}
        </style></head><body>
            <h2>{firma.get('unvan', '')} [{firma.get('kisa_kod', '')}]</h2>
            <div class='sub'><b>İŞLETME HESABI ÖZETİ (VUK MADDE 194)</b> &nbsp;|&nbsp;
                 Mali Dönem: {firma.get('donem_yili', 2026)} &nbsp;|&nbsp;
                 Vergi Dairesi: {firma.get('vergi_dairesi', '')} &nbsp;|&nbsp; VKN/TC: {vkn}</div>

            <table class='t-acc'>
                <tr>
                    <th colspan='2' width='50%'>GİDER KALEMLERİ (SOL SAYFA)</th>
                    <th colspan='2' width='50%'>GELİR KALEMLERİ (SAĞ SAYFA)</th>
                </tr>
                <tr>
                    <td>1. Dönem Başı Emtia Mevcudu</td>
                    <td class='money'>{fmt_money(ozet['donem_basi_emtia'])}</td>
                    <td>1. Dönem İçi Satılan Emtia Bedeli</td>
                    <td class='money'>{fmt_money(ozet['satilan_emtia'])}</td>
                </tr>
                <tr>
                    <td>2. Dönem İçi Satın Alınan Emtia (Mal)</td>
                    <td class='money'>{fmt_money(ozet['alinan_emtia'])}</td>
                    <td>2. Hizmet ve Diğer Hasılat / Gelirler</td>
                    <td class='money'>{fmt_money(ozet['diger_hasilat'])}</td>
                </tr>
                <tr>
                    <td>3. Dönem İçi Giderler / Masraflar</td>
                    <td class='money'>{fmt_money(ozet['donem_giderleri'])}</td>
                    <td>3. Dönem Sonu Emtia Mevcudu</td>
                    <td class='money'>{fmt_money(ozet['donem_sonu_emtia'])}</td>
                </tr>
                <tr class='bold-row'>
                    <td>GİDER ARA TOPLAMI</td>
                    <td class='money'>{fmt_money(ozet['gider_toplam'])}</td>
                    <td>GELİR ARA TOPLAMI</td>
                    <td class='money'>{fmt_money(ozet['gelir_toplam'])}</td>
                </tr>
                <tr class='kar-row'>
                    <td>DÖNEM KÂRI (Gelir > Gider ise)</td>
                    <td class='money' style='color:{kar_color};'>{kar_str}</td>
                    <td style='color:#777;'>DÖNEM ZARARI (Gider > Gelir ise)</td>
                    <td class='money' style='color:{zar_color};'>{zar_str}</td>
                </tr>
                <tr class='genel-row'>
                    <td>GENEL TOPLAM (GİDER + KÂR)</td>
                    <td class='money'>{fmt_money(ozet['genel_toplam'])}</td>
                    <td>GENEL TOPLAM (GELİR + ZARAR)</td>
                    <td class='money'>{fmt_money(ozet['genel_toplam'])}</td>
                </tr>
            </table>

            <div class='kdv-box'>
                <b style='font-size: 13px; color: #16324F;'>KDV Kontrol Bilgisi (Defter-Beyan KDV-1 Özeti)</b><br><br>
                <table width='100%' style='font-size: 12px;'>
                    <tr>
                        <td><b>Dönem İçi Hesaplanan KDV (Gelir):</b> {fmt_money(ozet['hesaplanan_kdv'])} TL</td>
                        <td><b>Dönem İçi İndirilecek KDV (Gider):</b> {fmt_money(ozet['indirilecek_kdv'])} TL</td>
                        <td><b>{ 'ÖDENECEK KDV:' if ozet['hesaplanan_kdv'] >= ozet['indirilecek_kdv'] else 'DEVREDEN KDV:' }</b>
                            <b style='font-size: 13px; color: { "#C62828" if ozet["hesaplanan_kdv"] >= ozet["indirilecek_kdv"] else "#1565C0" };'>
                                {fmt_money(abs(ozet['hesaplanan_kdv'] - ozet['indirilecek_kdv']))} TL</b>
                        </td>
                    </tr>
                </table>
            </div>
        </body></html>
        """
        self.txt_ozet_html.setHtml(html)

    def refresh_kdv_kontrol(self) -> None:
        giderler = self.repo.list_isletme_kayitlari(self.firma_id, "GIDER")
        gelirler = self.repo.list_isletme_kayitlari(self.firma_id, "GELIR")

        top_ind = 0.0
        top_hes = 0.0
        bold_font = QtGui.QFont("DejaVu Sans", 9, QtGui.QFont.Bold)

        for ay in range(1, 13):
            prefix = f"-{ay:02d}-"
            ind = sum(r["kdv_tutar"] for r in giderler if prefix in r["kayit_tarihi"])
            hes = sum(r["kdv_tutar"] for r in gelirler if prefix in r["kayit_tarihi"])
            top_ind += ind
            top_hes += hes

            fark = hes - ind
            odenecek = fark if fark > 0 else 0.0
            devreden = abs(fark) if fark < 0 else 0.0

            r_idx = ay - 1
            it_ay = QtWidgets.QTableWidgetItem(f"{ay:02d} - {AYLAR[ay][1]}")
            it_ind = QtWidgets.QTableWidgetItem(fmt_money(ind))
            it_hes = QtWidgets.QTableWidgetItem(fmt_money(hes))
            it_odn = QtWidgets.QTableWidgetItem(fmt_money(odenecek) if odenecek > 0 else "-")
            it_dev = QtWidgets.QTableWidgetItem(fmt_money(devreden) if devreden > 0 else "-")

            it_ind.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
            it_hes.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
            it_odn.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
            it_dev.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)

            self.tbl_kdv_aylik.setItem(r_idx, 0, it_ay)
            self.tbl_kdv_aylik.setItem(r_idx, 1, it_ind)
            self.tbl_kdv_aylik.setItem(r_idx, 2, it_hes)
            self.tbl_kdv_aylik.setItem(r_idx, 3, it_odn)
            self.tbl_kdv_aylik.setItem(r_idx, 4, it_dev)

        # 13. Satır: Yıllık Toplam
        tot_fark = top_hes - top_ind
        it_t0 = QtWidgets.QTableWidgetItem("YILLIK GENEL TOPLAM")
        it_t0.setFont(bold_font)
        it_t0.setBackground(QtGui.QColor("#FFF9C4"))
        it_t1 = QtWidgets.QTableWidgetItem(fmt_money(top_ind))
        it_t1.setFont(bold_font)
        it_t1.setBackground(QtGui.QColor("#FFF9C4"))
        it_t1.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
        it_t2 = QtWidgets.QTableWidgetItem(fmt_money(top_hes))
        it_t2.setFont(bold_font)
        it_t2.setBackground(QtGui.QColor("#FFF9C4"))
        it_t2.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
        it_t3 = QtWidgets.QTableWidgetItem(fmt_money(tot_fark if tot_fark > 0 else 0.0))
        it_t3.setFont(bold_font)
        it_t3.setBackground(QtGui.QColor("#FFF9C4"))
        it_t3.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
        it_t4 = QtWidgets.QTableWidgetItem(fmt_money(abs(tot_fark) if tot_fark < 0 else 0.0))
        it_t4.setFont(bold_font)
        it_t4.setBackground(QtGui.QColor("#FFF9C4"))
        it_t4.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)

        self.tbl_kdv_aylik.setItem(12, 0, it_t0)
        self.tbl_kdv_aylik.setItem(12, 1, it_t1)
        self.tbl_kdv_aylik.setItem(12, 2, it_t2)
        self.tbl_kdv_aylik.setItem(12, 3, it_t3)
        self.tbl_kdv_aylik.setItem(12, 4, it_t4)

    def open_hesap_ozeti_dialog(self) -> None:
        from zirvepardus.ui.zirve_finansman_dialogs import ZirveIsletmeHesapOzetiDialog

        dlg = ZirveIsletmeHesapOzetiDialog(self.repo, self.firma_id, parent=self)
        dlg.exec_()

    def open_excel_veri_cekme_dialog(self) -> None:
        from zirvepardus.ui.zirve_finansman_dialogs import ZirveExcelVeriCekmeDialog

        dlg = ZirveExcelVeriCekmeDialog(self.repo, self.firma_id, parent=self)
        if dlg.exec_() == QtWidgets.QDialog.Accepted and dlg.imported_count > 0:
            self.refresh_all()

    def open_kdv_beyannamesi_dialog(self) -> None:
        from zirvepardus.ui.zirve_finansman_dialogs import ZirveKdvBeyannamesiDialog

        dlg = ZirveKdvBeyannamesiDialog(self.repo, self.firma_id, parent=self)
        dlg.exec_()

    def print_ozet(self) -> None:
        self.refresh_ozet()
        dlg = HtmlReportDialog(
            "İşletme Hesabı Özeti (VUK Madde 194) — Yazdır / PDF",
            self.txt_ozet_html.toHtml(),
            default_pdf_name=f"isletme_ozeti_{self.firma_id}.pdf",
            parent=self,
        )
        dlg.exec_()

    # ------------------------------------------------------------------
    # FONKSİYON TUŞLARI YÖNETİMİ
    # ------------------------------------------------------------------
    def toggle_sayfa(self) -> None:
        """F10 ile Gider ve Gelir sayfaları arasında geçiş yapar."""
        cur = self.tabs.currentIndex()
        if cur == 0:
            self.tabs.setCurrentIndex(1)
        else:
            self.tabs.setCurrentIndex(0)

    def handle_f1(self) -> None:
        idx = self.tabs.currentIndex()
        if idx == 0:
            self.gider_page.open_kod_rehberi()
        elif idx == 1:
            self.gelir_page.open_kod_rehberi()

    def handle_f2(self) -> None:
        idx = self.tabs.currentIndex()
        if idx == 0:
            self.gider_page.save_to_db()
        elif idx == 1:
            self.gelir_page.save_to_db()
        elif idx == 2:
            self._save_emtia()

    def handle_f3(self) -> None:
        idx = self.tabs.currentIndex()
        if idx == 0:
            self.gider_page.add_empty_row()
        elif idx == 1:
            self.gelir_page.add_empty_row()

    def handle_f5(self) -> None:
        self.gider_page.load_from_db()
        self.gelir_page.load_from_db()
        self.refresh_ozet()
        self.refresh_kdv_kontrol()
        self.refresh_yanyana()

    def handle_delete(self) -> None:
        idx = self.tabs.currentIndex()
        if idx == 0:
            self.gider_page.delete_selected_row()
        elif idx == 1:
            self.gelir_page.delete_selected_row()

    def handle_esc(self) -> None:
        if callable(self.close_callback):
            self.close_callback()

    def _on_changed(self) -> None:
        self.refresh_ozet()
        self.refresh_kdv_kontrol()
        self.refresh_yanyana()
        self.veri_degisti.emit()

    # ------------------------------------------------------------------
    # SEKME 5: GELİR & GİDER SAYFALARI YAN YANA GÖRÜNÜMÜ
    # ------------------------------------------------------------------
    def _build_yanyana_tab(self) -> None:
        page = QtWidgets.QWidget()
        vl = QtWidgets.QVBoxLayout(page)
        vl.setContentsMargins(8, 8, 8, 8)
        vl.setSpacing(6)

        top = QtWidgets.QHBoxLayout()
        top.addWidget(QtWidgets.QLabel("🔎 Ara:"))
        self.txt_yy_ara = QtWidgets.QLineEdit()
        self.txt_yy_ara.setPlaceholderText("Belge no, cari veya açıklama ara...")
        self.txt_yy_ara.setClearButtonEnabled(True)
        self.txt_yy_ara.textChanged.connect(self.refresh_yanyana)
        top.addWidget(self.txt_yy_ara, 1)

        btn_yenile = QtWidgets.QPushButton("🔄 Yenile [F5]")
        btn_yenile.clicked.connect(self.refresh_yanyana)
        top.addWidget(btn_yenile)

        btn_yazdir = QtWidgets.QPushButton("🖨️ Yan Yana Resmi Defter Yazdır (HTML)")
        btn_yazdir.setObjectName("PrimaryBtn")
        btn_yazdir.clicked.connect(self.print_yanyana_defter)
        top.addWidget(btn_yazdir)
        vl.addLayout(top)

        splitter = QtWidgets.QSplitter(QtCore.Qt.Horizontal)

        # Sol: Gider Sayfası
        grp_gid = QtWidgets.QGroupBox("📉 SOL SAYFA: GİDERLER (Emtia Alışı & Masraflar)")
        grp_gid.setStyleSheet("QGroupBox { font-weight: bold; color: #991B1B; }")
        gl_gid = QtWidgets.QVBoxLayout(grp_gid)
        self.tbl_yy_gider = QtWidgets.QTableWidget(0, 7)
        self.tbl_yy_gider.setHorizontalHeaderLabels(["Sıra", "Tarih", "Belge No", "Açıklama", "Matrah", "KDV", "Toplam"])
        self.tbl_yy_gider.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_yy_gider.setAlternatingRowColors(True)
        self.tbl_yy_gider.verticalHeader().setVisible(False)
        self.tbl_yy_gider.horizontalHeader().setSectionResizeMode(3, QtWidgets.QHeaderView.Stretch)
        gl_gid.addWidget(self.tbl_yy_gider, 1)
        self.lbl_yy_gider_ozet = QtWidgets.QLabel("Gider Toplamı: 0,00 TL")
        self.lbl_yy_gider_ozet.setStyleSheet("font-weight:bold; color:#991B1B; padding:3px;")
        gl_gid.addWidget(self.lbl_yy_gider_ozet)
        splitter.addWidget(grp_gid)

        # Sağ: Gelir Sayfası
        grp_gel = QtWidgets.QGroupBox("📈 SAĞ SAYFA: GELİRLER (Mal Satışı & Hasılat)")
        grp_gel.setStyleSheet("QGroupBox { font-weight: bold; color: #166534; }")
        gl_gel = QtWidgets.QVBoxLayout(grp_gel)
        self.tbl_yy_gelir = QtWidgets.QTableWidget(0, 7)
        self.tbl_yy_gelir.setHorizontalHeaderLabels(["Sıra", "Tarih", "Belge No", "Açıklama", "Matrah", "KDV", "Toplam"])
        self.tbl_yy_gelir.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_yy_gelir.setAlternatingRowColors(True)
        self.tbl_yy_gelir.verticalHeader().setVisible(False)
        self.tbl_yy_gelir.horizontalHeader().setSectionResizeMode(3, QtWidgets.QHeaderView.Stretch)
        gl_gel.addWidget(self.tbl_yy_gelir, 1)
        self.lbl_yy_gelir_ozet = QtWidgets.QLabel("Gelir Toplamı: 0,00 TL")
        self.lbl_yy_gelir_ozet.setStyleSheet("font-weight:bold; color:#166534; padding:3px;")
        gl_gel.addWidget(self.lbl_yy_gelir_ozet)
        splitter.addWidget(grp_gel)

        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 1)
        vl.addWidget(splitter, 1)

        self.lbl_yy_karsilastirma = QtWidgets.QLabel("")
        self.lbl_yy_karsilastirma.setStyleSheet(
            "background:#EFF6FF; border:1px solid #BFDBFE; border-radius:4px; "
            "padding:6px 10px; font-weight:bold; color:#1E3A8A;"
        )
        vl.addWidget(self.lbl_yy_karsilastirma)

        self.tabs.addTab(page, "Gelir / Gider Yan Yana")
        self.refresh_yanyana()

    @staticmethod
    def _fill_yy_table(tbl: QtWidgets.QTableWidget, rows: list[dict[str, Any]]) -> tuple[float, float, float]:
        tbl.setRowCount(len(rows))
        tm = tk = tt = 0.0
        for i, r in enumerate(rows):
            m = float(r.get("matrah_tutar") or 0.0)
            k = float(r.get("kdv_tutar") or 0.0)
            t = float(r.get("toplam_tutar") or 0.0)
            tm += m
            tk += k
            tt += t
            vals = [
                str(r.get("sira_no", i + 1)),
                r.get("kayit_tarihi", ""),
                r.get("belge_no") or "-",
                r.get("aciklama") or r.get("cari_unvan") or "-",
                fmt_money(m),
                fmt_money(k),
                fmt_money(t),
            ]
            for c_i, val in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(val)
                if c_i in (0, 4, 5, 6):
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                tbl.setItem(i, c_i, it)
        return tm, tk, tt

    def refresh_yanyana(self) -> None:
        if not hasattr(self, "tbl_yy_gider"):
            return
        q = self.txt_yy_ara.text().strip().lower() if hasattr(self, "txt_yy_ara") else ""
        giderler = self.repo.list_isletme_kayitlari(self.firma_id, "GIDER")
        gelirler = self.repo.list_isletme_kayitlari(self.firma_id, "GELIR")
        if q:
            giderler = [g for g in giderler if q in f"{g.get('belge_no','')} {g.get('cari_unvan','')} {g.get('aciklama','')}".lower()]
            gelirler = [g for g in gelirler if q in f"{g.get('belge_no','')} {g.get('cari_unvan','')} {g.get('aciklama','')}".lower()]
        gm, gk, gt = self._fill_yy_table(self.tbl_yy_gider, giderler)
        hm, hk, ht = self._fill_yy_table(self.tbl_yy_gelir, gelirler)
        self.lbl_yy_gider_ozet.setText(
            f"Kayıt: {len(giderler)} | Matrah: {fmt_money(gm)} TL | İnd. KDV: {fmt_money(gk)} TL | Toplam: {fmt_money(gt)} TL"
        )
        self.lbl_yy_gelir_ozet.setText(
            f"Kayıt: {len(gelirler)} | Matrah: {fmt_money(hm)} TL | Hes. KDV: {fmt_money(hk)} TL | Toplam: {fmt_money(ht)} TL"
        )
        fark = hm - gm
        net_kdv = hk - gk
        durum = "KÂR (Gelir > Gider)" if fark >= 0 else "ZARAR (Gider > Gelir)"
        self.lbl_yy_karsilastirma.setText(
            f"Karşılaştırma: Gelir Matrahı ({fmt_money(hm)} TL) − Gider Matrahı ({fmt_money(gm)} TL) = "
            f"{fmt_money(abs(fark))} TL [{durum}]   |   Net KDV Farkı: {fmt_money(net_kdv)} TL"
        )

    def print_yanyana_defter(self) -> None:
        firma = self.repo.get_firma(self.firma_id) or {}
        giderler = self.repo.list_isletme_kayitlari(self.firma_id, "GIDER")
        gelirler = self.repo.list_isletme_kayitlari(self.firma_id, "GELIR")
        n = max(len(giderler), len(gelirler), 1)
        trs = []
        gm = hm = 0.0
        for i in range(n):
            gd = giderler[i] if i < len(giderler) else None
            gl = gelirler[i] if i < len(gelirler) else None
            if gd:
                gm += float(gd.get("matrah_tutar") or 0.0)
            if gl:
                hm += float(gl.get("matrah_tutar") or 0.0)
            trs.append(
                "<tr>"
                f"<td class='num'>{gd.get('sira_no','') if gd else ''}</td>"
                f"<td>{gd.get('kayit_tarihi','') if gd else ''}</td>"
                f"<td>{gd.get('belge_no','') if gd else ''}</td>"
                f"<td>{(gd.get('aciklama') or gd.get('cari_unvan') or '') if gd else ''}</td>"
                f"<td class='num'>{fmt_money(float(gd.get('matrah_tutar') or 0.0)) if gd else ''}</td>"
                f"<td class='num' style='border-left:2px solid #16324F;'>{gl.get('sira_no','') if gl else ''}</td>"
                f"<td>{gl.get('kayit_tarihi','') if gl else ''}</td>"
                f"<td>{gl.get('belge_no','') if gl else ''}</td>"
                f"<td>{(gl.get('aciklama') or gl.get('cari_unvan') or '') if gl else ''}</td>"
                f"<td class='num'>{fmt_money(float(gl.get('matrah_tutar') or 0.0)) if gl else ''}</td>"
                "</tr>"
            )
        govde = (
            "<table><thead>"
            "<tr><th colspan='5' style='text-align:center; background:#FEE2E2; color:#991B1B;'>SOL SAYFA — GİDERLER</th>"
            "<th colspan='5' style='text-align:center; background:#DCFCE7; color:#166534; border-left:2px solid #16324F;'>SAĞ SAYFA — GELİRLER</th></tr>"
            "<tr><th>Sıra</th><th>Tarih</th><th>Belge No</th><th>Açıklama</th><th class='num'>Matrah</th>"
            "<th style='border-left:2px solid #16324F;'>Sıra</th><th>Tarih</th><th>Belge No</th><th>Açıklama</th><th class='num'>Matrah</th></tr>"
            "</thead>"
            f"<tbody>{''.join(trs)}"
            f"<tr class='total-row'><td colspan='4'>GİDER MATRAHI TOPLAMI</td><td class='num'>{fmt_money(gm)}</td>"
            f"<td colspan='4' style='border-left:2px solid #16324F;'>GELİR MATRAHI TOPLAMI</td><td class='num'>{fmt_money(hm)}</td></tr>"
            "</tbody></table>"
        )
        html = build_report_html(firma, "İşletme Defteri (Gelir & Gider Sayfaları Yan Yana)", "VUK 194 Resmi Defter Dökümü", govde)
        HtmlReportDialog("İşletme Defteri Yan Yana Döküm", html, self).exec_()

