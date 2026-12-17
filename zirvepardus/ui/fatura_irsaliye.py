"""Zirve Finansman tarzı profesyonel Fatura, GİB e-Fatura/e-Arşiv ve İrsaliye Modülleri."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any

from PyQt5 import QtCore, QtGui, QtWidgets

from zirvepardus.config import BIRIMLER, KDV_ORANLARI
from zirvepardus.db.repository import Repository, fmt_money
from zirvepardus.theme import make_badge_icon
from zirvepardus.ui.widgets import (
    FunctionKeyBar,
    HtmlReportDialog,
    attach_combo_picker,
    build_report_html,
    export_table_to_csv,
)


def _parse_float(val: Any, default: float = 0.0) -> float:
    if val is None:
        return default
    s = str(val).strip().replace(" TL", "").replace("TL", "").replace(" ", "")
    if not s:
        return default
    # 1.234,56 -> 1234.56 veya 1234.56
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".")
    elif "," in s:
        s = s.replace(",", ".")
    try:
        return float(s)
    except Exception:
        return default


def para_yaziyla(tutar: float) -> str:
    """Sayısal tutarı resmi fatura dipnotu için Türkçe yazıya çevirir."""
    birler = ["", "BİR", "İKİ", "ÜÇ", "DÖRT", "BEŞ", "ALTI", "YEDİ", "SEKİZ", "DOKUZ"]
    onlar = ["", "ON", "YİRMİ", "OTUZ", "KIRK", "ELLİ", "ALTMIŞ", "YETMİŞ", "SEKSEN", "DOKSAN"]
    basamaklar = ["", "BİN", "MİLYON", "MİLYAR", "TRİLYON"]

    def uc_basamak(n: int) -> str:
        s = ""
        yuz = n // 100
        on = (n % 100) // 10
        bir = n % 10
        if yuz == 1:
            s += "YÜZ"
        elif yuz > 1:
            s += birler[yuz] + "YÜZ"
        if on > 0:
            s += onlar[on]
        if bir > 0:
            s += birler[bir]
        return s

    tamsayi = int(abs(tutar))
    kurus = int(round((abs(tutar) - tamsayi) * 100))

    if tamsayi == 0:
        metin = "SIFIR"
    else:
        gruplar = []
        temp = tamsayi
        while temp > 0:
            gruplar.append(temp % 1000)
            temp //= 1000

        kelimeler = []
        for idx, g in enumerate(gruplar):
            if g == 0:
                continue
            if idx == 1 and g == 1:
                kelimeler.append("BİN")
            else:
                kelimeler.append(uc_basamak(g) + basamaklar[idx])
        metin = " ".join(reversed(kelimeler)).strip()

    sonuc = f"{metin} TL"
    if kurus > 0:
        k_on = kurus // 10
        k_bir = kurus % 10
        k_metin = (onlar[k_on] + " " + birler[k_bir]).strip()
        sonuc += f" {k_metin} KR"
    return f"YALNIZ: #{sonuc}#"


# ----------------------------------------------------------------------
# STOK SEÇİM REHBERİ DİYALOĞU [F1]
# ----------------------------------------------------------------------
class StokSecimDialog(QtWidgets.QDialog):
    """Fatura satırında hızlı stok seçimi için arama rehberi."""

    def __init__(self, repo: Repository, firma_id: int, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.secilen_stok: dict[str, Any] | None = None

        self.setWindowTitle("Stok Rehberi ve Kart Seçimi [F1]")
        self.resize(780, 480)

        vbox = QtWidgets.QVBoxLayout(self)

        top = QtWidgets.QHBoxLayout()
        top.addWidget(QtWidgets.QLabel("Stok Kodu / Adı / Barkod Ara:"))
        self.txt_ara = QtWidgets.QLineEdit()
        self.txt_ara.setPlaceholderText("Aramak için yazın...")
        self.txt_ara.textChanged.connect(self._refresh_list)
        top.addWidget(self.txt_ara, 1)

        self.btn_yeni_stok = QtWidgets.QPushButton("➕ Yeni Stok Kartı Ekle [F3]")
        self.btn_yeni_stok.setObjectName("SuccessBtn")
        self.btn_yeni_stok.setCursor(QtCore.Qt.PointingHandCursor)
        self.btn_yeni_stok.clicked.connect(self._open_new_stok_dialog)
        top.addWidget(self.btn_yeni_stok)
        QtWidgets.QShortcut(QtGui.QKeySequence("F3"), self, activated=self._open_new_stok_dialog)

        vbox.addLayout(top)

        self.table = QtWidgets.QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(
            ["Stok Kodu", "Mal / Malzeme Adı", "Birim", "Mevcut Miktar", "Alış Fiyatı", "Satış Fiyatı", "KDV %"]
        )
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QtWidgets.QAbstractItemView.SingleSelection)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
        self.table.doubleClicked.connect(self._accept_selection)
        vbox.addWidget(self.table, 1)

        btns = QtWidgets.QHBoxLayout()
        btn_yeni_alt = QtWidgets.QPushButton("➕ Yeni Stok Kartı Ekle [F3]")
        btn_yeni_alt.clicked.connect(self._open_new_stok_dialog)
        btns.addWidget(btn_yeni_alt)
        btns.addStretch(1)
        btn_sec = QtWidgets.QPushButton("Seç ve Satıra Aktar [Enter]")
        btn_sec.setObjectName("PrimaryBtn")
        btn_sec.clicked.connect(self._accept_selection)
        btns.addWidget(btn_sec)
        btn_ipt = QtWidgets.QPushButton("Vazgeç [Esc]")
        btn_ipt.clicked.connect(self.reject)
        btns.addWidget(btn_ipt)
        vbox.addLayout(btns)

        self._refresh_list()

    def _open_new_stok_dialog(self) -> None:
        from zirvepardus.ui.cari_stok import StokKartDialog, StokModuleWidget
        dummy_mod = StokModuleWidget(self.repo, self.firma_id, lambda: None, parent=self)
        dummy_mod.new_stok_form()
        # Eğer arama kutusuna bir isim/kod yazılmışsa önceden dolduralım
        search_txt = self.txt_ara.text().strip()
        if search_txt:
            if search_txt.isalnum() and len(search_txt) <= 15:
                dummy_mod.txt_kod.setText(search_txt.upper())
            else:
                dummy_mod.txt_ad.setText(search_txt)
        dlg = StokKartDialog(dummy_mod)
        dlg.set_mode("NEW")
        if dlg.exec_() == QtWidgets.QDialog.Accepted and dummy_mod.secili_stok_id:
            stok = self.repo.get_stok(dummy_mod.secili_stok_id)
            if stok:
                self.secilen_stok = stok
                self.accept()
                return
        self._refresh_list()

    def _refresh_list(self) -> None:
        q = self.txt_ara.text().strip().lower()
        stoklar = self.repo.list_stoklar(self.firma_id)
        if q:
            stoklar = [
                s
                for s in stoklar
                if q in s["kod"].lower()
                or q in s["ad"].lower()
                or q in str(s.get("barkod", "")).lower()
            ]

        self.table.setRowCount(len(stoklar))
        for i, s in enumerate(stoklar):
            vals = [
                s["kod"],
                s["ad"],
                s["birim"],
                f"{float(s['mevcut_miktar']):.2f}",
                fmt_money(float(s["alis_fiyati"])),
                fmt_money(float(s["satis_fiyati"])),
                f"%{int(float(s['kdv_orani']))}",
            ]
            for c_i, v in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(v)
                if c_i == 0:
                    it.setData(QtCore.Qt.UserRole, s)
                    it.setTextAlignment(QtCore.Qt.AlignCenter)
                    it.setFont(QtGui.QFont("DejaVu Sans", 9, QtGui.QFont.Bold))
                elif c_i in (2, 6):
                    it.setTextAlignment(QtCore.Qt.AlignCenter)
                elif c_i in (3, 4, 5):
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                self.table.setItem(i, c_i, it)

    def _accept_selection(self) -> None:
        r = self.table.currentRow()
        if r >= 0 and self.table.item(r, 0):
            self.secilen_stok = self.table.item(r, 0).data(QtCore.Qt.UserRole)
            self.accept()


# ----------------------------------------------------------------------
# FATURA KALEMLERİ TABLO BİLEŞENİ (Doğrudan Hücreden Seri Veri Girişi)
# ----------------------------------------------------------------------
class _FaturaKalemTableWidget(QtWidgets.QTableWidget):
    """Fatura satırlarında D tuşu ile KDV dahil/hariç geçişi ve klavye gezinimi."""

    def __init__(self, fatura_modul: FaturaModuleWidget, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(0, 10, parent)
        self.fm = fatura_modul

    def keyPressEvent(self, event: QtGui.QKeyEvent) -> None:
        # Tutar sütunlarındayken [D] tuşuna basılırsa KDV Dahil/Hariç geçişi yap
        if event.key() == QtCore.Qt.Key_D and not (
            event.modifiers() & (QtCore.Qt.ControlModifier | QtCore.Qt.AltModifier)
        ):
            col = self.currentColumn()
            if col in (self.fm.COL_FIYAT, self.fm.COL_MATRAH, self.fm.COL_KDV_TUTAR, self.fm.COL_TOPLAM):
                r = self.currentRow()
                self.fm.toggle_kdv_mode(r)
                event.accept()
                return

        # Shift+S tuşuna basıldığında Seri Numarası Bilgileri Girişini aç
        if event.key() == QtCore.Qt.Key_S and (event.modifiers() & QtCore.Qt.ShiftModifier):
            r = self.currentRow()
            self.fm.open_seri_no_giris(r)
            event.accept()
            return

        # F1 tuşuna basıldığında Stok Rehberini aç
        if event.key() == QtCore.Qt.Key_F1:
            self.fm.open_stok_rehberi()
            event.accept()
            return

        # Son hücrede Enter basıldığında otomatik yeni satır aç
        if event.key() in (QtCore.Qt.Key_Return, QtCore.Qt.Key_Enter):
            if self.currentColumn() >= self.fm.COL_TOPLAM - 1:
                r = self.currentRow()
                if r == self.rowCount() - 1:
                    self.fm.add_empty_row()
                    self.setCurrentCell(r + 1, self.fm.COL_STOK_KODU)
                    event.accept()
                    return

        super().keyPressEvent(event)


# ----------------------------------------------------------------------
# PROFESYONEL FATURA MODÜLÜ (Aşama 2)
# ----------------------------------------------------------------------
class FaturaModuleWidget(QtWidgets.QWidget):
    """Alış/Satış/İade Faturası, e-Fatura/e-Arşiv GİB A4 Önizleme ve Muhasebe Entegrasyonu."""

    veri_degisti = QtCore.pyqtSignal()

    # Sütun Sabitleri
    COL_STOK_KODU = 0
    COL_STOK_ADI = 1
    COL_MIKTAR = 2
    COL_BIRIM = 3
    COL_FIYAT = 4
    COL_ISKONTO = 5
    COL_KDV_ORAN = 6
    COL_MATRAH = 7
    COL_KDV_TUTAR = 8
    COL_TOPLAM = 9

    # Test ve harici çağrılar için sütun alias'ları
    COL_MAL_HIZMET = COL_STOK_ADI
    COL_BIRIM_FIYAT = COL_FIYAT
    COL_ISKONTO_ORAN = COL_ISKONTO
    COL_KDV_TUTARI = COL_KDV_TUTAR
    COL_SATIR_TOPLAM = COL_TOPLAM

    def __init__(
        self, repo: Repository, firma_id: int, close_cb, parent: QtWidgets.QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.close_cb = close_cb
        self.kalem_listesi: list[dict[str, Any]] = []
        self._updating_cells = False
        self.kdv_dahil = False
        self._pending_taksit_ayari: dict[str, Any] | None = None

        vbox = QtWidgets.QVBoxLayout(self)
        vbox.setContentsMargins(8, 8, 8, 6)
        vbox.setSpacing(6)

        from zirvepardus.ui.erp_adapter import get_active_erp_profile
        from zirvepardus.ui.zirve_classic_theme import (
            ZIRVE_BLUE_GRID_CSS,
            ZIRVE_CLASSIC_PAGE_CSS,
            ZIRVE_SILVER_GRID_CSS,
            zirve_metal_btn,
        )

        self._is_zirve_classic = get_active_erp_profile(parent) == "KLASIK"
        if self._is_zirve_classic:
            self.setStyleSheet(ZIRVE_CLASSIC_PAGE_CSS)
            top_zirve = QtWidgets.QGridLayout()
            top_zirve.setContentsMargins(0, 0, 0, 2)
            top_zirve.setHorizontalSpacing(5)
            top_zirve.setVerticalSpacing(4)
            z_b1 = zirve_metal_btn("Yeni Fatura (F3)", min_h=24, primary_blue=True)
            z_b2 = zirve_metal_btn("Kaydet / Yeni (F6)", min_h=24)
            z_b3 = zirve_metal_btn("İptal Et / Geri Al", min_h=24)
            z_b4 = zirve_metal_btn("Toplu Fatura", min_h=24)
            z_b5 = zirve_metal_btn("Raporlar (F5)", min_h=24)
            z_b6 = zirve_metal_btn("Kopyala (F8)", min_h=24)
            z_b7 = zirve_metal_btn("Kaydet (F2)", min_h=24, primary_blue=True)
            z_b8 = zirve_metal_btn("Sil (Ctrl+Del)", min_h=24)
            z_b9 = zirve_metal_btn("İncele (F4)", min_h=24)
            z_b10 = zirve_metal_btn("Stok Rehberi (F1)", min_h=24)
            z_b11 = zirve_metal_btn("Yazdır (F12)", min_h=24)
            z_b12 = zirve_metal_btn("Kapat (Esc)", text_color="#8B0000", min_h=24)

            yeni_menu = QtWidgets.QMenu(z_b1)
            yeni_menu.addAction("Satış Faturası (Ctrl+F1)", lambda: self.start_yeni_fatura("SATIS"))
            yeni_menu.addAction("Satış İade Faturası (Ctrl+F2)", lambda: self.start_yeni_fatura("SATIS_IADE"))
            yeni_menu.addAction("Alış Faturası (Ctrl+F3)", lambda: self.start_yeni_fatura("ALIS"))
            yeni_menu.addAction("Alış İade Faturası (Ctrl+F4)", lambda: self.start_yeni_fatura("ALIS_IADE"))
            yeni_menu.addAction("Gider Faturası (Ctrl+F5)", lambda: self.start_yeni_fatura("ALIS"))
            yeni_menu.addAction("Perakende Satış Faturası (Ctrl+F6)", lambda: self.start_yeni_fatura("SATIS"))
            yeni_menu.addAction("Perakende Satış İade Faturası (Ctrl+F7)", lambda: self.start_yeni_fatura("SATIS_IADE"))
            yeni_menu.addSeparator()
            yeni_menu.addAction("Müstahsil Makbuzu", lambda: self.open_ebelge_paketi("EMUSTAHSIL"))
            yeni_menu.addAction("Gider Pusulası", lambda: self.open_ebelge_paketi("EGIDER"))
            yeni_menu.addAction("SMM Makbuzu", lambda: self.open_ebelge_paketi("ESMM"))
            yeni_menu.addSeparator()
            yeni_menu.addAction("İhraç Kayıtlı Satış Faturası", lambda: self.start_yeni_fatura("SATIS"))
            yeni_menu.addAction("İhraç Kayıtlı Alış Faturası", lambda: self.start_yeni_fatura("ALIS"))
            yeni_menu.addAction("Gider Pusulası (KDV'li)", lambda: self.open_ebelge_paketi("EGIDER"))
            yeni_menu.addAction("İhracat Faturası", lambda: self.start_yeni_fatura("SATIS"))
            yeni_menu.addAction("Yolcu Beraber Fatura", lambda: self.start_yeni_fatura("SATIS"))
            yeni_menu.addSeparator()
            yeni_menu.addAction("Toplu Fatura Oluşturma", self.open_toplu_fatura_dialog)
            z_b1.setMenu(yeni_menu)
            self.z_b1 = z_b1
            self.z_b5 = z_b5

            z_b2.clicked.connect(self.save_fatura)
            z_b3.clicked.connect(self.refresh_all)
            z_b4.clicked.connect(self.open_toplu_fatura_dialog)
            z_b5.clicked.connect(self.open_fatura_rapor_dialog)
            z_b6.clicked.connect(self.preview_efatura)
            z_b7.clicked.connect(self.save_fatura)
            z_b8.clicked.connect(self.delete_selected_fatura)
            z_b9.clicked.connect(self.preview_efatura)
            z_b10.clicked.connect(self.open_stok_rehberi)
            z_b11.clicked.connect(self.preview_efatura)
            z_b12.clicked.connect(self.close_cb)
            for idx_b, zb in enumerate([z_b1, z_b2, z_b3, z_b4, z_b5, z_b6]):
                top_zirve.addWidget(zb, 0, idx_b)
            for idx_b, zb in enumerate([z_b7, z_b8, z_b9, z_b10, z_b11, z_b12]):
                top_zirve.addWidget(zb, 1, idx_b)
            self.z_vade = zirve_metal_btn("Vadesi Gelmiş Faturalar", text_color="#4C1D95", min_h=23)
            self.z_vade.clicked.connect(self.open_vadesi_gelmis_faturalar_dialog)
            top_zirve.addWidget(self.z_vade, 2, 0)
            self.z_ilgili_cari = zirve_metal_btn("İlgili Cari / Sevk", min_h=23)
            self.z_ilgili_cari.clicked.connect(self.open_ilgili_cari_dialog)
            top_zirve.addWidget(self.z_ilgili_cari, 2, 1)

            self.z_efatura = zirve_metal_btn("e-Fatura", text_color="#A00000", min_h=23)
            self.z_earsiv = zirve_metal_btn("e-Arşiv Fatura", text_color="#A00000", min_h=23)
            self.z_egider = zirve_metal_btn("e-Gider", text_color="#A00000", min_h=23)
            self.z_emustahsil = zirve_metal_btn("e-Müstahsil", text_color="#A00000", min_h=23)
            self.z_efatura.clicked.connect(lambda: self.open_ebelge_paketi("EFATURA"))
            self.z_earsiv.clicked.connect(lambda: self.open_ebelge_paketi("EARSIV"))
            self.z_egider.clicked.connect(lambda: self.open_ebelge_paketi("EGIDER"))
            self.z_emustahsil.clicked.connect(lambda: self.open_ebelge_paketi("EMUSTAHSIL"))
            top_zirve.addWidget(self.z_efatura, 2, 2)
            top_zirve.addWidget(self.z_earsiv, 2, 3)
            top_zirve.addWidget(self.z_egider, 2, 4)
            top_zirve.addWidget(self.z_emustahsil, 2, 5)
            vbox.addLayout(top_zirve)

        self.tabs = QtWidgets.QTabWidget()
        vbox.addWidget(self.tabs, 1)

        self._build_yeni_fatura_tab()
        self._build_fatura_listesi_tab()
        self._build_taksit_takip_tab()
        from zirvepardus.ui.raporlar import attach_raporlar_tab
        self.raporlar_tab = attach_raporlar_tab(self.tabs, self.repo, self.firma_id, "fatura")

        if self._is_zirve_classic:
            self.tbl_kalemler.setStyleSheet(ZIRVE_SILVER_GRID_CSS)
            self.tbl_faturalar.setStyleSheet(ZIRVE_BLUE_GRID_CSS)
            for t_idx, t_ad in enumerate([
                "1. Yeni Fatura Girişi (e-Arşiv / e-Fatura)",
                "2. Kesilen / Alınan Faturalar ve e-Belgeler",
                "Taksit / Vade Takibi",
                "Raporlar",
            ]):
                if t_idx < self.tabs.count():
                    self.tabs.setTabText(t_idx, t_ad)

        self.lbl_matrah = self.lbl_matrah_toplam
        self.txt_no = self.txt_fatura_no

        vbox.addWidget(
            FunctionKeyBar(
                self,
                [
                    ("F2", "Faturayı Kaydet ve Entegre Et", self.save_fatura),
                    ("F3", "Satır Ekle / Yeni Fatura", self.add_empty_row),
                    ("F1", "Stok Rehberi", self.open_stok_rehberi),
                    ("F5", "Yenile", self.refresh_all),
                    ("F8", "e-Fatura / e-Arşiv Önizle ve Yazdır", self.preview_efatura),
                    ("Ctrl+Delete", "Seçili Faturayı Sil", self.delete_selected_fatura),
                    ("Esc", "Modülü Kapat", self.close_cb),
                ],
            )
        )
        from zirvepardus.ui.erp_adapter import attach_erp_strip
        attach_erp_strip(
            self,
            vbox,
            "fatura",
            on_new=self.add_empty_row,
            on_save=self.save_fatura,
            on_guide=self.open_stok_rehberi,
            f9_actions=[
                ("Faturayı Kaydet ve Muhasebeleştir", self.save_fatura),
                ("Fatura Listesi", lambda: self.tabs.setCurrentIndex(1)),
                ("e-Fatura / e-Arşiv Görsel Önizleme", self.preview_efatura),
                ("KDV Tevkifatı Uygula / Hesapla", self.open_tevkifat_dialog),
                ("İrsaliyeden Faturaya Aktar", self.irsaliyeden_fatura_aktar),
                ("Yazdır / PDF Rapor Al", self.print_fatura_rapor),
            ],
            show_evrak_seri=True,
        )
        QtWidgets.QShortcut(QtGui.QKeySequence("Ctrl+F1"), self, lambda: self._set_fatura_turu_shortcut("SATIS"))
        QtWidgets.QShortcut(QtGui.QKeySequence("Ctrl+F2"), self, lambda: self._set_fatura_turu_shortcut("SATIS_IADE"))
        QtWidgets.QShortcut(QtGui.QKeySequence("Ctrl+F3"), self, lambda: self._set_fatura_turu_shortcut("ALIS"))
        QtWidgets.QShortcut(QtGui.QKeySequence("Ctrl+F4"), self, lambda: self._set_fatura_turu_shortcut("ALIS_IADE"))
        self.refresh_all()

    def _set_fatura_turu_shortcut(self, tur: str) -> None:
        self.tabs.setCurrentIndex(0)
        if hasattr(self, "cmb_fatura_turu"):
            idx = self.cmb_fatura_turu.findData(tur)
            if idx >= 0:
                self.cmb_fatura_turu.setCurrentIndex(idx)

    def open_toplu_fatura_dialog(self) -> None:
        from zirvepardus.ui.zirve_finansman_dialogs import ZirveTopluFaturaDialog

        dlg = ZirveTopluFaturaDialog(self.repo, self.firma_id, parent=self)
        if dlg.exec_() == QtWidgets.QDialog.Accepted:
            self.refresh_all()
            self.veri_degisti.emit()

    def start_yeni_fatura(self, fatura_turu: str = "SATIS") -> None:
        self.tabs.setCurrentIndex(0)
        self.reset_form()
        idx = self.cmb_turu.findData(fatura_turu)
        if idx >= 0:
            self.cmb_turu.setCurrentIndex(idx)

    def open_fatura_rapor_dialog(self) -> None:
        from zirvepardus.ui.zirve_finansman_dialogs import ZirveFaturaRaporDialog

        dlg = ZirveFaturaRaporDialog(self.repo, self.firma_id, parent=self)
        dlg.exec_()

    def open_vadesi_gelmis_faturalar_dialog(self) -> None:
        from zirvepardus.ui.zirve_finansman_dialogs import ZirveVadesiGelmisFaturalarDialog

        dlg = ZirveVadesiGelmisFaturalarDialog(self.repo, self.firma_id, parent=self)
        dlg.exec_()

    def open_ebelge_paketi(self, mod: str = "EFATURA") -> None:
        from zirvepardus.ui.e_belge_paketi import ZirveEBelgePaketiDialog

        dlg = ZirveEBelgePaketiDialog(self.repo, self.firma_id, mod=mod, parent=self)
        dlg.exec_()
        self.refresh_all()

    def open_ilgili_cari_dialog(self) -> None:
        from zirvepardus.ui.zirve_finansman_dialogs import ZirveIlgiliCariDialog

        dlg = ZirveIlgiliCariDialog(self.repo, self.firma_id, parent=self)
        dlg.exec_()

    # ------------------------------------------------------------------
    # 1. FATURA GİRİŞİ SEKMESİ
    # ------------------------------------------------------------------
    def _build_yeni_fatura_tab(self) -> None:
        self._editing_fatura_id: int | None = None
        self._view_mode: str = "NEW"

        page = QtWidgets.QWidget()
        vbox = QtWidgets.QVBoxLayout(page)
        vbox.setContentsMargins(10, 8, 10, 8)
        vbox.setSpacing(8)

        # İnceleme / Değiştirme Modu Bilgi Şeridi
        self.mode_banner = QtWidgets.QFrame()
        self.mode_banner.setVisible(False)
        mb_lay = QtWidgets.QHBoxLayout(self.mode_banner)
        mb_lay.setContentsMargins(10, 5, 10, 5)
        mb_lay.setSpacing(8)
        self.lbl_mode_info = QtWidgets.QLabel("")
        self.lbl_mode_info.setStyleSheet("font-weight: bold; font-size: 11px; border: none;")
        mb_lay.addWidget(self.lbl_mode_info, 1)

        self.btn_switch_edit = QtWidgets.QPushButton("✏️ Değiştir Moduna Geç")
        self.btn_switch_edit.setObjectName("PrimaryBtn")
        self.btn_switch_edit.clicked.connect(lambda: self._set_fatura_mode("EDIT"))
        mb_lay.addWidget(self.btn_switch_edit)

        self.btn_switch_inspect = QtWidgets.QPushButton("👁 İnceleme Moduna Dön")
        self.btn_switch_inspect.clicked.connect(lambda: self._set_fatura_mode("INSPECT"))
        mb_lay.addWidget(self.btn_switch_inspect)

        self.btn_cancel_mode = QtWidgets.QPushButton("🆕 Yeni Fatura Moduna Dön")
        self.btn_cancel_mode.clicked.connect(self.reset_form)
        mb_lay.addWidget(self.btn_cancel_mode)
        vbox.addWidget(self.mode_banner)

        # Üst Buton Çubuğu
        top_act = QtWidgets.QHBoxLayout()
        self.btn_save = QtWidgets.QPushButton("[F2] Faturayı Kaydet")
        self.btn_save.setObjectName("PrimaryBtn")
        self.btn_save.clicked.connect(self.save_fatura)
        top_act.addWidget(self.btn_save)

        self.btn_add_row = QtWidgets.QPushButton("[F3] Satır Ekle")
        self.btn_add_row.setObjectName("SuccessBtn")
        self.btn_add_row.clicked.connect(self.add_empty_row)
        top_act.addWidget(self.btn_add_row)

        self.btn_stk = QtWidgets.QPushButton("[F1] Stok Rehberi")
        self.btn_stk.clicked.connect(self.open_stok_rehberi)
        top_act.addWidget(self.btn_stk)

        self.btn_del_row = QtWidgets.QPushButton("Satır Sil [Ctrl+Delete]")
        self.btn_del_row.setObjectName("DangerBtn")
        self.btn_del_row.clicked.connect(self.remove_current_row)
        top_act.addWidget(self.btn_del_row)

        btn_new_fat = QtWidgets.QPushButton("Yeni Fatura Aç")
        btn_new_fat.clicked.connect(self.reset_form)
        top_act.addWidget(btn_new_fat)

        top_act.addStretch(1)

        btn_prev = QtWidgets.QPushButton("[F8] e-Fatura / e-Arşiv Görüntüle")
        btn_prev.setStyleSheet("background-color: #E3F2FD; color: #0D47A1; font-weight: bold; border: 1px solid #90CAF9; border-radius: 4px; padding: 5px 12px;")
        btn_prev.clicked.connect(self.preview_current_invoice)
        top_act.addWidget(btn_prev)

        vbox.addLayout(top_act)

        # Fatura Üst Bilgileri Kartı
        hdr_frame = QtWidgets.QFrame()
        hdr_frame.setStyleSheet(
            "QFrame { background-color: #FFFFFF; border: 1px solid #CFDCE8; border-radius: 6px; padding: 8px; }"
        )
        gl = QtWidgets.QGridLayout(hdr_frame)
        gl.setContentsMargins(8, 6, 8, 6)
        gl.setSpacing(8)

        self.cmb_turu = QtWidgets.QComboBox()
        self.cmb_turu.addItem("Satış Faturası (120 / 600 + 391)", "SATIS")
        self.cmb_turu.addItem("Alış Faturası (153 + 191 / 320)", "ALIS")
        self.cmb_turu.addItem("Satıştan İade Faturası (610 + 191 / 120)", "SATIS_IADE")
        self.cmb_turu.addItem("Alıştan İade Faturası (320 / 153 + 391)", "ALIS_IADE")
        self.cmb_turu.currentIndexChanged.connect(self._on_fatura_turu_changed)

        self.cmb_senaryo = QtWidgets.QComboBox()
        self.cmb_senaryo.addItems(["EARSIV (e-Arşiv Fatura)", "TICARIFATURA (e-Fatura Ticari)", "TEMELFATURA (e-Fatura Temel)", "KAGIT (Matbu / Kağıt)"])

        self.txt_fatura_no = QtWidgets.QLineEdit(self.repo.next_fatura_no(self.firma_id))
        self.txt_fatura_no.setStyleSheet("font-weight: bold; color: #1E4976;")

        self.dt_tarih = QtWidgets.QDateEdit(QtCore.QDate.currentDate())
        self.dt_tarih.setCalendarPopup(True)
        self.dt_tarih.setDisplayFormat("dd.MM.yyyy")

        self.dt_vade = QtWidgets.QDateEdit(QtCore.QDate.currentDate().addDays(30))
        self.dt_vade.setCalendarPopup(True)
        self.dt_vade.setDisplayFormat("dd.MM.yyyy")

        self.cmb_cari = QtWidgets.QComboBox()
        self.cmb_cari.currentIndexChanged.connect(self._on_cari_changed)

        self.lbl_cari_vkn = QtWidgets.QLabel("VKN/TCKN: -")
        self.lbl_cari_vkn.setStyleSheet("color: #546E7A; font-size: 11px;")

        self.cmb_odeme = QtWidgets.QComboBox()
        self.cmb_odeme.addItem("Açık Fatura (Cari Hesaba Borç/Alacak)", "ACIK")
        self.cmb_odeme.addItem("Kapalı Fatura — Nakit Kasa (100)", "KASA")
        self.cmb_odeme.addItem("Kapalı Fatura — Banka Hesabı (102)", "BANKA")
        self.cmb_odeme.addItem("Taksitli Satış / Ödeme Planı", "TAKSITLI")
        self.cmb_odeme.currentIndexChanged.connect(self._on_odeme_sekli_changed)

        # Zirve Finansman: Satıcı (Plasiyer / Satış Elemanı) Seçimi
        self.cmb_satici = QtWidgets.QComboBox()
        self._refresh_satici_combo()

        self.txt_aciklama = QtWidgets.QLineEdit()
        self.txt_aciklama.setPlaceholderText("Fatura genel açıklaması, sevk notu, sipariş numarası vb...")

        self.chk_entegre = QtWidgets.QCheckBox(
            "Anında Muhasebeleştir (Bilanço ise Mahsup Fişi, İşletme ise Gelir/Gider Sayfası kaydı üretir)"
        )
        self.chk_entegre.setChecked(True)
        self.chk_entegre.setStyleSheet("font-weight: bold; color: #1B5E20; font-size: 11px;")

        gl.addWidget(QtWidgets.QLabel("Fatura Türü:"), 0, 0)
        gl.addWidget(self.cmb_turu, 0, 1)
        gl.addWidget(QtWidgets.QLabel("Belge Senaryosu:"), 0, 2)
        gl.addWidget(self.cmb_senaryo, 0, 3)
        gl.addWidget(QtWidgets.QLabel("Fatura No:"), 0, 4)
        gl.addWidget(self.txt_fatura_no, 0, 5)

        def _add_new_cari_action() -> Any:
            from zirvepardus.ui.cari_stok import open_new_cari_quick_dialog
            new_c = open_new_cari_quick_dialog(self.repo, self.firma_id, parent=self)
            if new_c:
                self.refresh_all()
                return new_c
            return None

        def _add_new_satici_action() -> Any:
            from zirvepardus.ui.main_window import ZirveSaticiYonetimiDialog
            dlg = ZirveSaticiYonetimiDialog(self.repo, self.firma_id, parent=self)
            dlg._clear_form()
            dlg.exec_()
            self._refresh_satici_combo()
            return getattr(dlg, "last_saved_satici_kod", None)

        def _add_new_depo_action() -> Any:
            from zirvepardus.ui.cari_stok import ZirveDepoYonetimiDialog
            dlg = ZirveDepoYonetimiDialog(self.repo, self.firma_id, parent=self)
            dlg.new_depo()
            dlg.exec_()
            self._refresh_satici_combo()
            return getattr(dlg, "last_saved_depo_kod", None)

        gl.addWidget(QtWidgets.QLabel("Cari Hesap (*):"), 1, 0)
        gl.addWidget(
            attach_combo_picker(
                self.cmb_cari,
                "Cari Hesap Seçimi",
                ["Cari Kodu", "Cari Ünvanı", "Tür", "VKN / TCKN", "Bakiye"],
                lambda: [
                    (
                        c,
                        [
                            c["kod"],
                            c["unvan"],
                            c["cari_tipi"],
                            c.get("vergi_no") or "",
                            f"{fmt_money(c['bakiye'])} {c['bakiye_yonu']}",
                        ],
                    )
                    for c in self.repo.list_cariler(self.firma_id)
                ],
                parent=self,
                on_add_new=_add_new_cari_action,
                add_new_label="➕ Yeni Cari Kartı [F3]",
            ),
            1,
            1,
            1,
            2,
        )
        gl.addWidget(self.lbl_cari_vkn, 1, 3)
        gl.addWidget(QtWidgets.QLabel("Tarih / Vade:"), 1, 4)
        p_dt = QtWidgets.QWidget()
        pl = QtWidgets.QHBoxLayout(p_dt)
        pl.setContentsMargins(0, 0, 0, 0)
        pl.addWidget(self.dt_tarih)
        pl.addWidget(self.dt_vade)
        gl.addWidget(p_dt, 1, 5)

        gl.addWidget(QtWidgets.QLabel("Ödeme Şekli:"), 2, 0)
        p_odm = QtWidgets.QWidget()
        pol = QtWidgets.QHBoxLayout(p_odm)
        pol.setContentsMargins(0, 0, 0, 0)
        pol.setSpacing(4)
        pol.addWidget(self.cmb_odeme, 1)
        self.btn_taksit_plan = QtWidgets.QPushButton("📅 Taksit Planı")
        self.btn_taksit_plan.setVisible(False)
        self.btn_taksit_plan.clicked.connect(self.open_taksit_plan_dialog)
        pol.addWidget(self.btn_taksit_plan)
        gl.addWidget(p_odm, 2, 1)
        gl.addWidget(QtWidgets.QLabel("Satıcı / Plasiyer:"), 2, 2)
        gl.addWidget(
            attach_combo_picker(
                self.cmb_satici,
                "Satıcı / Plasiyer Seçimi",
                ["Satıcı / Plasiyer"],
                parent=self,
                on_add_new=_add_new_satici_action,
                add_new_label="➕ Yeni Satıcı Kartı [F3]",
            ),
            2,
            3,
        )

        # Zirve Finansman: İşlem Deposu
        self.cmb_depo = QtWidgets.QComboBox()
        gl.addWidget(QtWidgets.QLabel("Depo:"), 2, 4)
        gl.addWidget(
            attach_combo_picker(
                self.cmb_depo,
                "Depo Seçimi",
                ["Depo"],
                parent=self,
                on_add_new=_add_new_depo_action,
                add_new_label="➕ Yeni Depo Tanımla [F3]",
            ),
            2,
            5,
        )

        gl.addWidget(QtWidgets.QLabel("Açıklama:"), 3, 0)
        gl.addWidget(self.txt_aciklama, 3, 1, 1, 5)

        gl.addWidget(self.chk_entegre, 4, 0, 1, 6)
        vbox.addWidget(hdr_frame)

        # Zirve Doğrudan Grid Kalem Tablosu
        self.tbl_kalemler = _FaturaKalemTableWidget(self, self)
        self.tbl_kalemler.setHorizontalHeaderLabels(
            [
                "Stok Kodu [F1]",
                "Mal / Hizmet Açıklaması",
                "Miktar",
                "Birim",
                "Birim Fiyat",
                "İskonto %",
                "KDV %",
                "Matrah (Net)",
                "KDV Tutarı",
                "Satır Toplamı",
            ]
        )
        self.tbl_kalemler.setAlternatingRowColors(True)
        self.tbl_kalemler.verticalHeader().setDefaultSectionSize(28)
        self.tbl_kalemler.horizontalHeader().setSectionResizeMode(self.COL_STOK_KODU, QtWidgets.QHeaderView.ResizeToContents)
        self.tbl_kalemler.horizontalHeader().setSectionResizeMode(self.COL_STOK_ADI, QtWidgets.QHeaderView.Stretch)
        self.tbl_kalemler.horizontalHeader().setSectionResizeMode(self.COL_MIKTAR, QtWidgets.QHeaderView.ResizeToContents)
        self.tbl_kalemler.horizontalHeader().setSectionResizeMode(self.COL_BIRIM, QtWidgets.QHeaderView.ResizeToContents)
        self.tbl_kalemler.horizontalHeader().setSectionResizeMode(self.COL_FIYAT, QtWidgets.QHeaderView.ResizeToContents)
        self.tbl_kalemler.horizontalHeader().setSectionResizeMode(self.COL_ISKONTO, QtWidgets.QHeaderView.ResizeToContents)
        self.tbl_kalemler.horizontalHeader().setSectionResizeMode(self.COL_KDV_ORAN, QtWidgets.QHeaderView.ResizeToContents)
        self.tbl_kalemler.horizontalHeader().setSectionResizeMode(self.COL_MATRAH, QtWidgets.QHeaderView.ResizeToContents)
        self.tbl_kalemler.horizontalHeader().setSectionResizeMode(self.COL_KDV_TUTAR, QtWidgets.QHeaderView.ResizeToContents)
        self.tbl_kalemler.horizontalHeader().setSectionResizeMode(self.COL_TOPLAM, QtWidgets.QHeaderView.ResizeToContents)
        self.tbl_kalemler.cellChanged.connect(self._on_table_cell_changed)
        self.tbl_kalemler.cellDoubleClicked.connect(self._on_table_double_clicked)
        self.tbl_kalemler.setContextMenuPolicy(QtCore.Qt.ContextMenuPolicy.CustomContextMenu)
        self.tbl_kalemler.customContextMenuRequested.connect(self._on_kalemler_context_menu)
        vbox.addWidget(self.tbl_kalemler, 1)

        # Alt Toplamlar ve Dipnot Kartı
        footer_frame = QtWidgets.QFrame()
        footer_frame.setStyleSheet(
            "QFrame { background-color: #FFFFFF; border: 1px solid #B0C4DE; border-top: 2px solid #1E4976; border-radius: 6px; padding: 6px 12px; }"
        )
        fl = QtWidgets.QHBoxLayout(footer_frame)
        fl.setContentsMargins(8, 4, 8, 4)
        fl.setSpacing(12)

        # Sol: KDV Modu ve Yazıyla Tutar
        left_w = QtWidgets.QWidget()
        left_w.setFixedWidth(330)
        left_box = QtWidgets.QVBoxLayout(left_w)
        left_box.setContentsMargins(0, 0, 0, 0)
        left_box.setSpacing(4)

        kdv_mode_box = QtWidgets.QHBoxLayout()
        kdv_mode_box.setSpacing(6)
        self.rb_haric = QtWidgets.QRadioButton("Hariç")
        self.rb_dahil = QtWidgets.QRadioButton("Dahil")
        self.rb_haric.setChecked(True)
        self.rb_haric.toggled.connect(self._on_kdv_radio_toggled)
        kdv_mode_box.addWidget(QtWidgets.QLabel("<b>KDV:</b>"))
        kdv_mode_box.addWidget(self.rb_haric)
        kdv_mode_box.addWidget(self.rb_dahil)
        self.lbl_kdv_badge = QtWidgets.QLabel("KDV [D]")
        self.lbl_kdv_badge.setStyleSheet(
            "background: #E3F2FD; color: #0D47A1; font-weight: bold; padding: 2px 6px; border-radius: 3px; font-size: 10px; border: 1px solid #90CAF9;"
        )
        kdv_mode_box.addWidget(self.lbl_kdv_badge)
        kdv_mode_box.addStretch(1)
        left_box.addLayout(kdv_mode_box)

        self.lbl_yaziyla = QtWidgets.QLabel("YALNIZ: #SIFIR TL#")
        self.lbl_yaziyla.setStyleSheet("color: #455A64; font-size: 11px; font-weight: bold; font-style: italic;")
        left_box.addWidget(self.lbl_yaziyla)
        fl.addWidget(left_w)
        fl.addStretch(1)

        # Sağ: Tutar Kutuları
        self.lbl_ara_toplam = QtWidgets.QLabel("Mal/Hizmet: 0,00 TL")
        self.lbl_ara_toplam.setStyleSheet("background: #F1F5F9; color: #1E293B; font-weight: bold; padding: 4px 8px; border-radius: 4px;")
        fl.addWidget(self.lbl_ara_toplam)

        self.lbl_iskonto_toplam = QtWidgets.QLabel("İskonto: 0,00 TL")
        self.lbl_iskonto_toplam.setStyleSheet("background: #FEF3C7; color: #92400E; font-weight: bold; padding: 4px 8px; border-radius: 4px;")
        fl.addWidget(self.lbl_iskonto_toplam)

        self.lbl_matrah_toplam = QtWidgets.QLabel("Matrah: 0,00 TL")
        self.lbl_matrah_toplam.setStyleSheet("background: #E0F2FE; color: #0369A1; font-weight: bold; padding: 4px 8px; border-radius: 4px;")
        fl.addWidget(self.lbl_matrah_toplam)

        self.lbl_kdv_toplam = QtWidgets.QLabel("KDV: 0,00 TL")
        self.lbl_kdv_toplam.setStyleSheet("background: #E0E7FF; color: #3730A3; font-weight: bold; padding: 4px 8px; border-radius: 4px;")
        fl.addWidget(self.lbl_kdv_toplam)

        self.lbl_genel_toplam = QtWidgets.QLabel("GENEL TOPLAM: 0,00 TL")
        self.lbl_genel_toplam.setStyleSheet(
            "background: #FFF9C4; color: #B71C1C; padding: 6px 14px; border: 1.5px solid #E09F3E; border-radius: 6px; font-size: 13px; font-weight: bold;"
        )
        fl.addWidget(self.lbl_genel_toplam)

        vbox.addWidget(footer_frame)

        # Testler ve geriye dönük uyumluluk için arayüz değişkenleri (gizli)
        self._compat_widget = QtWidgets.QWidget()
        self.txt_kalem_ad = QtWidgets.QLineEdit(self._compat_widget)
        self.spn_miktar = QtWidgets.QDoubleSpinBox(self._compat_widget)
        self.spn_miktar.setRange(0.01, 999_999.0)
        self.spn_miktar.setValue(1.0)
        self.spn_fiyat = QtWidgets.QDoubleSpinBox(self._compat_widget)
        self.spn_fiyat.setRange(0.0, 999_999_999.0)
        self.spn_iskonto = QtWidgets.QDoubleSpinBox(self._compat_widget)
        self.cmb_birim = QtWidgets.QComboBox(self._compat_widget)
        self.cmb_birim.addItems(BIRIMLER)
        self.cmb_kdv = QtWidgets.QComboBox(self._compat_widget)
        for o in KDV_ORANLARI:
            self.cmb_kdv.addItem(f"%{o} KDV", float(o))
        self.cmb_kdv.setCurrentIndex(3)
        self.cmb_stok = QtWidgets.QComboBox(self._compat_widget)

        self.tabs.addTab(page, "1. Yeni Fatura Girişi (e-Arşiv / e-Fatura)")

    # ------------------------------------------------------------------
    # 2. FATURALAR VE e-BELGE LİSTESİ SEKMESİ
    # ------------------------------------------------------------------
    def _build_fatura_listesi_tab(self) -> None:
        page = QtWidgets.QWidget()
        vbox = QtWidgets.QVBoxLayout(page)
        vbox.setContentsMargins(10, 8, 10, 8)
        vbox.setSpacing(8)

        top = QtWidgets.QHBoxLayout()
        top.setSpacing(8)

        top.addWidget(QtWidgets.QLabel("Tür:"))
        self.cmb_flt_tur = QtWidgets.QComboBox()
        self.cmb_flt_tur.addItem("Tüm Faturalar", "TUMU")
        self.cmb_flt_tur.addItem("Satış Faturaları", "SATIS")
        self.cmb_flt_tur.addItem("Alış Faturaları", "ALIS")
        self.cmb_flt_tur.addItem("Satıştan İade Faturaları", "SATIS_IADE")
        self.cmb_flt_tur.addItem("Alıştan İade Faturaları", "ALIS_IADE")
        self.cmb_flt_tur.currentIndexChanged.connect(self.refresh_fatura_listesi)
        top.addWidget(self.cmb_flt_tur)

        top.addWidget(QtWidgets.QLabel("Satıcı:"))
        self.cmb_flt_satici = QtWidgets.QComboBox()
        self.cmb_flt_satici.currentIndexChanged.connect(self.refresh_fatura_listesi)
        top.addWidget(self.cmb_flt_satici)

        top.addWidget(QtWidgets.QLabel("Depo:"))
        self.cmb_flt_depo = QtWidgets.QComboBox()
        self.cmb_flt_depo.currentIndexChanged.connect(self.refresh_fatura_listesi)
        top.addWidget(self.cmb_flt_depo)

        self.txt_flt_ara = QtWidgets.QLineEdit()
        self.txt_flt_ara.setPlaceholderText("Fatura No veya Cari Ünvanı ile ara...")
        self.txt_flt_ara.textChanged.connect(self._apply_list_filter)
        top.addWidget(self.txt_flt_ara, 1)

        btn_incele = QtWidgets.QPushButton("👁 İncele [F4]")
        btn_incele.clicked.connect(self.inspect_selected_fatura)
        top.addWidget(btn_incele)

        btn_degistir = QtWidgets.QPushButton("✏️ Değiştir")
        btn_degistir.clicked.connect(self.edit_selected_fatura)
        top.addWidget(btn_degistir)

        btn_efat = QtWidgets.QPushButton("[F8] GİB Resmi Görselini Aç / Yazdır")
        btn_efat.setObjectName("PrimaryBtn")
        btn_efat.clicked.connect(self.preview_efatura)
        top.addWidget(btn_efat)

        btn_csv = QtWidgets.QPushButton("Excel / CSV Aktar")
        btn_csv.clicked.connect(lambda: export_table_to_csv(self, self.tbl_faturalar, "faturalar_listesi.csv"))
        top.addWidget(btn_csv)

        btn_toplu = QtWidgets.QPushButton("📑 Toplu Fatura Oluşturma")
        btn_toplu.setObjectName("SuccessBtn")
        btn_toplu.clicked.connect(self.open_toplu_fatura_dialog)
        top.addWidget(btn_toplu)
        vbox.addLayout(top)

        self.tbl_faturalar = QtWidgets.QTableWidget(0, 11)
        self.tbl_faturalar.setHorizontalHeaderLabels(
            ["Tarih", "Fatura No", "Tür", "Senaryo", "Cari Ünvanı", "Depo", "Satıcı", "Ödeme", "KDV Hariç", "KDV Toplam", "Genel Toplam"]
        )
        self.tbl_faturalar.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_faturalar.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_faturalar.setAlternatingRowColors(True)
        self.tbl_faturalar.verticalHeader().setVisible(False)
        self.tbl_faturalar.horizontalHeader().setSectionResizeMode(4, QtWidgets.QHeaderView.Stretch)
        self.tbl_faturalar.doubleClicked.connect(self.preview_efatura)
        self.tbl_faturalar.setContextMenuPolicy(QtCore.Qt.ContextMenuPolicy.CustomContextMenu)
        self.tbl_faturalar.customContextMenuRequested.connect(self._on_faturalar_context_menu)
        vbox.addWidget(self.tbl_faturalar, 1)

        self.tabs.addTab(page, "2. Kesilen / Alınan Faturalar ve e-Belgeler")

    # ------------------------------------------------------------------
    # TABLO ETKİLEŞİMİ VE HÜCRE HESAPLAMALARI
    # ------------------------------------------------------------------
    def add_empty_row(self) -> int:
        r = self.tbl_kalemler.rowCount()
        self.tbl_kalemler.insertRow(r)

        self._updating_cells = True
        try:
            it_kod = QtWidgets.QTableWidgetItem("")
            it_kod.setTextAlignment(QtCore.Qt.AlignCenter)
            it_kod.setFont(QtGui.QFont("DejaVu Sans", 9, QtGui.QFont.Bold))
            self.tbl_kalemler.setItem(r, self.COL_STOK_KODU, it_kod)

            it_ad = QtWidgets.QTableWidgetItem("Ticari Mal / Hizmet")
            self.tbl_kalemler.setItem(r, self.COL_STOK_ADI, it_ad)

            it_mik = QtWidgets.QTableWidgetItem("1,00")
            it_mik.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
            self.tbl_kalemler.setItem(r, self.COL_MIKTAR, it_mik)

            it_bir = QtWidgets.QTableWidgetItem("Adet")
            it_bir.setTextAlignment(QtCore.Qt.AlignCenter)
            self.tbl_kalemler.setItem(r, self.COL_BIRIM, it_bir)

            it_fiy = QtWidgets.QTableWidgetItem("0,00")
            it_fiy.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
            self.tbl_kalemler.setItem(r, self.COL_FIYAT, it_fiy)

            it_isk = QtWidgets.QTableWidgetItem("0")
            it_isk.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
            self.tbl_kalemler.setItem(r, self.COL_ISKONTO, it_isk)

            it_kdv_o = QtWidgets.QTableWidgetItem("20")
            it_kdv_o.setTextAlignment(QtCore.Qt.AlignCenter)
            self.tbl_kalemler.setItem(r, self.COL_KDV_ORAN, it_kdv_o)

            it_mat = QtWidgets.QTableWidgetItem("0,00")
            it_mat.setFlags(QtCore.Qt.ItemIsEnabled | QtCore.Qt.ItemIsSelectable)
            it_mat.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
            it_mat.setBackground(QtGui.QColor("#F8FAFC"))
            self.tbl_kalemler.setItem(r, self.COL_MATRAH, it_mat)

            it_kdv_t = QtWidgets.QTableWidgetItem("0,00")
            it_kdv_t.setFlags(QtCore.Qt.ItemIsEnabled | QtCore.Qt.ItemIsSelectable)
            it_kdv_t.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
            it_kdv_t.setBackground(QtGui.QColor("#F8FAFC"))
            self.tbl_kalemler.setItem(r, self.COL_KDV_TUTAR, it_kdv_t)

            it_top = QtWidgets.QTableWidgetItem("0,00")
            it_top.setFlags(QtCore.Qt.ItemIsEnabled | QtCore.Qt.ItemIsSelectable)
            it_top.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
            it_top.setBackground(QtGui.QColor("#FFFDE7"))
            it_top.setFont(QtGui.QFont("DejaVu Sans", 9, QtGui.QFont.Bold))
            self.tbl_kalemler.setItem(r, self.COL_TOPLAM, it_top)
        finally:
            self._updating_cells = False

        self._recalculate_totals()
        return r

    def remove_current_row(self) -> None:
        r = self.tbl_kalemler.currentRow()
        if r >= 0:
            self.tbl_kalemler.removeRow(r)
            self._recalculate_totals()

    def _on_table_cell_changed(self, row: int, col: int) -> None:
        if self._updating_cells:
            return
        if col in (self.COL_MIKTAR, self.COL_FIYAT, self.COL_ISKONTO, self.COL_KDV_ORAN):
            self._calculate_row(row)
        elif col == self.COL_STOK_KODU:
            # Kod yazıldıysa otomatik stoktan bilgileri doldur
            kod_it = self.tbl_kalemler.item(row, self.COL_STOK_KODU)
            if kod_it:
                kod = kod_it.text().strip().upper()
                stok = next((s for s in self.repo.list_stoklar(self.firma_id) if s["kod"].upper() == kod), None)
                if stok:
                    self._populate_row_from_stok(row, stok)

    def _on_table_double_clicked(self, row: int, col: int) -> None:
        if col in (self.COL_STOK_KODU, self.COL_STOK_ADI):
            self.open_stok_rehberi()

    def _calculate_row(self, row: int) -> None:
        if self._updating_cells:
            return
        self._updating_cells = True
        try:
            mik = _parse_float(self.tbl_kalemler.item(row, self.COL_MIKTAR).text() if self.tbl_kalemler.item(row, self.COL_MIKTAR) else 1.0, 1.0)
            fiyat = _parse_float(self.tbl_kalemler.item(row, self.COL_FIYAT).text() if self.tbl_kalemler.item(row, self.COL_FIYAT) else 0.0, 0.0)
            isk = _parse_float(self.tbl_kalemler.item(row, self.COL_ISKONTO).text() if self.tbl_kalemler.item(row, self.COL_ISKONTO) else 0.0, 0.0)
            kdv_o = _parse_float(self.tbl_kalemler.item(row, self.COL_KDV_ORAN).text() if self.tbl_kalemler.item(row, self.COL_KDV_ORAN) else 20.0, 20.0)

            if self.kdv_dahil:
                # KDV Dahil Hesaplama (İç Yüzde)
                brut_dahil = round(mik * fiyat, 2)
                isk_tutar = round(brut_dahil * isk / 100.0, 2)
                net_dahil = round(brut_dahil - isk_tutar, 2)
                matrah = round(net_dahil / (1.0 + (kdv_o / 100.0)), 2)
                kdv_t = round(net_dahil - matrah, 2)
                toplam = net_dahil
            else:
                # KDV Hariç Hesaplama
                brut = round(mik * fiyat, 2)
                isk_tutar = round(brut * isk / 100.0, 2)
                matrah = round(brut - isk_tutar, 2)
                kdv_t = round(matrah * kdv_o / 100.0, 2)
                toplam = round(matrah + kdv_t, 2)

            it_mat = self.tbl_kalemler.item(row, self.COL_MATRAH)
            it_kdv = self.tbl_kalemler.item(row, self.COL_KDV_TUTAR)
            it_top = self.tbl_kalemler.item(row, self.COL_TOPLAM)

            if it_mat:
                it_mat.setText(fmt_money(matrah))
            if it_kdv:
                it_kdv.setText(fmt_money(kdv_t))
            if it_top:
                it_top.setText(fmt_money(toplam))
        finally:
            self._updating_cells = False

        self._recalculate_totals()

    def _recalculate_totals(self) -> None:
        tot_ara = 0.0
        tot_isk = 0.0
        tot_matrah = 0.0
        tot_kdv = 0.0
        tot_genel = 0.0

        for r in range(self.tbl_kalemler.rowCount()):
            it_mik = self.tbl_kalemler.item(r, self.COL_MIKTAR)
            it_fiy = self.tbl_kalemler.item(r, self.COL_FIYAT)
            it_isk = self.tbl_kalemler.item(r, self.COL_ISKONTO)
            it_mat = self.tbl_kalemler.item(r, self.COL_MATRAH)
            it_kdv = self.tbl_kalemler.item(r, self.COL_KDV_TUTAR)
            it_top = self.tbl_kalemler.item(r, self.COL_TOPLAM)

            mik = _parse_float(it_mik.text() if it_mik else 0.0)
            fiy = _parse_float(it_fiy.text() if it_fiy else 0.0)
            isk = _parse_float(it_isk.text() if it_isk else 0.0)
            mat = _parse_float(it_mat.text() if it_mat else 0.0)
            kdv = _parse_float(it_kdv.text() if it_kdv else 0.0)
            top = _parse_float(it_top.text() if it_top else 0.0)

            brut = round(mik * fiy, 2)
            isk_tutar = round(brut * isk / 100.0, 2)

            tot_ara += brut
            tot_isk += isk_tutar
            tot_matrah += mat
            tot_kdv += kdv
            tot_genel += top

        self.lbl_ara_toplam.setText(f"Mal/Hizmet: {fmt_money(tot_ara)} TL")
        self.lbl_iskonto_toplam.setText(f"İskonto: {fmt_money(tot_isk)} TL")
        self.lbl_matrah_toplam.setText(f"Matrah: {fmt_money(tot_matrah)} TL")
        self.lbl_kdv_toplam.setText(f"KDV: {fmt_money(tot_kdv)} TL")
        self.lbl_genel_toplam.setText(f"GENEL TOPLAM: {fmt_money(tot_genel)} TL")
        self.lbl_yaziyla.setText(para_yaziyla(tot_genel))

    def toggle_kdv_mode(self, row: int | None = None) -> None:
        """KDV dahil ve hariç hesaplama modu arasında geçiş yapar."""
        self.kdv_dahil = not self.kdv_dahil
        self.rb_dahil.setChecked(self.kdv_dahil)
        self.rb_haric.setChecked(not self.kdv_dahil)
        self._update_kdv_badge()
        for r in range(self.tbl_kalemler.rowCount()):
            self._calculate_row(r)

    def _on_kdv_radio_toggled(self) -> None:
        if self.rb_dahil.isChecked() != self.kdv_dahil:
            self.kdv_dahil = self.rb_dahil.isChecked()
            self._update_kdv_badge()
            for r in range(self.tbl_kalemler.rowCount()):
                self._calculate_row(r)

    def _update_kdv_badge(self) -> None:
        if self.kdv_dahil:
            self.lbl_kdv_badge.setText("KDV [D: Dahil]")
            self.lbl_kdv_badge.setStyleSheet(
                "background: #FFF3E0; color: #E65100; font-weight: bold; padding: 2px 6px; border-radius: 3px; font-size: 10px; border: 1px solid #FFB74D;"
            )
        else:
            self.lbl_kdv_badge.setText("KDV [D: Hariç]")
            self.lbl_kdv_badge.setStyleSheet(
                "background: #E3F2FD; color: #0D47A1; font-weight: bold; padding: 2px 6px; border-radius: 3px; font-size: 10px; border: 1px solid #90CAF9;"
            )

    def open_stok_rehberi(self) -> None:
        dlg = StokSecimDialog(self.repo, self.firma_id, parent=self)
        if dlg.exec_() == QtWidgets.QDialog.Accepted and dlg.secilen_stok:
            r = self.tbl_kalemler.currentRow()
            if r < 0:
                r = self.add_empty_row()
            self._populate_row_from_stok(r, dlg.secilen_stok)

    def open_seri_no_giris(self, row: int | None = None) -> None:
        """Zirve Ticari/Finansman: Fatura satırındayken Shift+S ile Seri Numarası Bilgileri penceresini açar."""
        from zirvepardus.ui.cari_stok import ZirveYeniSeriNoGirisDialog, ZirveSeriNoTakipDialog
        if row is None or row < 0:
            row = self.tbl_kalemler.currentRow()
        if row < 0:
            row = self.add_empty_row()

        it_kod = self.tbl_kalemler.item(row, self.COL_STOK_KODU)
        stok_id = it_kod.data(QtCore.Qt.UserRole) if it_kod else None
        it_mik = self.tbl_kalemler.item(row, self.COL_MIKTAR)
        mik = int(_parse_float(it_mik.text() if it_mik else 1.0, 1.0))
        if mik <= 0:
            mik = 1

        tur = self.cmb_turu.currentData() if hasattr(self, "cmb_turu") else "ALIS"

        if tur in ("ALIS", "ALIS_IADE"):
            # Alış faturasında yeni seri numaraları girilir veya üretilir
            dlg = ZirveYeniSeriNoGirisDialog(
                self.repo,
                self.firma_id,
                secili_stok_id=stok_id,
                varsayilan_miktar=mik,
                parent=self,
            )
            if QtWidgets.QApplication.platformName() != "offscreen":
                if dlg.exec_() == QtWidgets.QDialog.Accepted:
                    if dlg.eklenen_seri_nolar and it_mik:
                        it_mik.setText(f"{len(dlg.eklenen_seri_nolar):.2f}")
                        self._calculate_row(row)
        else:
            # Satış faturasında mevcut seri numaraları seçilir / çıkış yapılır
            dlg = ZirveSeriNoTakipDialog(
                self.repo,
                self.firma_id,
                secili_stok_id=stok_id,
                parent=self,
            )
            if QtWidgets.QApplication.platformName() != "offscreen":
                dlg.exec_()

    def _populate_row_from_stok(self, row: int, s: dict[str, Any]) -> None:
        self._updating_cells = True
        try:
            it_kod = self.tbl_kalemler.item(row, self.COL_STOK_KODU)
            it_ad = self.tbl_kalemler.item(row, self.COL_STOK_ADI)
            it_bir = self.tbl_kalemler.item(row, self.COL_BIRIM)
            it_fiy = self.tbl_kalemler.item(row, self.COL_FIYAT)
            it_kdv = self.tbl_kalemler.item(row, self.COL_KDV_ORAN)

            tur = self.cmb_turu.currentData()
            fiyat = float(s["satis_fiyati"]) if tur in ("SATIS", "SATIS_IADE") else float(s["alis_fiyati"])

            # Zirve Mantığı: Fatura türüne göre varsayılan birim (Alış Birimi veya Satış Birimi)
            b_no = int(s.get("satis_birimi_no") or 1) if tur in ("SATIS", "SATIS_IADE") else int(s.get("alis_birimi_no") or 1)
            varsayilan_birim = s.get("birim", "Adet")
            if b_no == 2 and s.get("birim_2"):
                varsayilan_birim = s.get("birim_2")
            elif b_no == 3 and s.get("birim_3"):
                varsayilan_birim = s.get("birim_3")

            if it_kod:
                it_kod.setText(s["kod"])
                it_kod.setData(QtCore.Qt.UserRole, int(s["id"]))
            if it_ad:
                it_ad.setText(s["ad"])
            if it_bir:
                it_bir.setText(varsayilan_birim)
            if it_fiy:
                it_fiy.setText(fmt_money(fiyat))
            if it_kdv:
                it_kdv.setText(str(int(float(s.get("kdv_orani", 20.0)))))
        finally:
            self._updating_cells = False

        self._calculate_row(row)

    # ------------------------------------------------------------------
    # GERİYE DÖNÜK TEST UYUMLULUĞU (add_kalem vb.)
    # ------------------------------------------------------------------
    def add_kalem(self) -> None:
        """Birim testleri ve harici çağrılar için satır ekleme köprüsü."""
        r = self.add_empty_row()
        ad = self.txt_kalem_ad.text().strip() or "Ticari Mal / Hizmet"
        mik = self.spn_miktar.value()
        bf = self.spn_fiyat.value()
        isk = self.spn_iskonto.value()
        kdv_o = float(self.cmb_kdv.currentData() or 20.0)
        birim = self.cmb_birim.currentText() or "Adet"
        stok_data = self.cmb_stok.currentData()

        self._updating_cells = True
        try:
            it_kod = self.tbl_kalemler.item(r, self.COL_STOK_KODU)
            if it_kod:
                it_kod.setText(stok_data["kod"] if stok_data else "HIZMET")
                if stok_data:
                    it_kod.setData(QtCore.Qt.UserRole, int(stok_data["id"]))
            if self.tbl_kalemler.item(r, self.COL_STOK_ADI):
                self.tbl_kalemler.item(r, self.COL_STOK_ADI).setText(ad)
            if self.tbl_kalemler.item(r, self.COL_MIKTAR):
                self.tbl_kalemler.item(r, self.COL_MIKTAR).setText(f"{mik:.2f}")
            if self.tbl_kalemler.item(r, self.COL_BIRIM):
                self.tbl_kalemler.item(r, self.COL_BIRIM).setText(birim)
            if self.tbl_kalemler.item(r, self.COL_FIYAT):
                self.tbl_kalemler.item(r, self.COL_FIYAT).setText(fmt_money(bf))
            if self.tbl_kalemler.item(r, self.COL_ISKONTO):
                self.tbl_kalemler.item(r, self.COL_ISKONTO).setText(f"{isk:.0f}")
            if self.tbl_kalemler.item(r, self.COL_KDV_ORAN):
                self.tbl_kalemler.item(r, self.COL_KDV_ORAN).setText(f"{int(kdv_o)}")
        finally:
            self._updating_cells = False

        self._calculate_row(r)

    def remove_kalem(self) -> None:
        self.remove_current_row()

    # ------------------------------------------------------------------
    # VERİ YENİLEME VE FORM SIFIRLAMA
    # ------------------------------------------------------------------
    def refresh_all(self) -> None:
        self.cmb_cari.blockSignals(True)
        self.cmb_cari.clear()
        cariler = self.repo.list_cariler(self.firma_id)
        for c in cariler:
            vkn = c.get("vergi_no") or c.get("tc_kimlik_no") or ""
            vkn_str = f" [VKN: {vkn}]" if vkn else ""
            self.cmb_cari.addItem(f"{c['kod']} - {c['unvan']}{vkn_str}", c)
        self.cmb_cari.blockSignals(False)

        self.cmb_stok.blockSignals(True)
        self.cmb_stok.clear()
        self.cmb_stok.addItem("-- Serbest Hizmet / Kalem --", None)
        for s in self.repo.list_stoklar(self.firma_id):
            self.cmb_stok.addItem(f"{s['kod']} - {s['ad']} (Stok: {s['mevcut_miktar']:.0f})", s)
        self.cmb_stok.blockSignals(False)

        self._on_cari_changed()
        self._refresh_satici_combo()
        self.refresh_fatura_listesi()
        if hasattr(self, "refresh_taksit_takip"):
            self.refresh_taksit_takip()

        if self.tbl_kalemler.rowCount() == 0:
            self.add_empty_row()

    def reset_form(self) -> None:
        self._editing_fatura_id = None
        self._pending_taksit_ayari = None
        self._set_fatura_mode("NEW")
        self.txt_fatura_no.setText(self.repo.next_fatura_no(self.firma_id))
        self.dt_tarih.setDate(QtCore.QDate.currentDate())
        self.dt_vade.setDate(QtCore.QDate.currentDate().addDays(30))
        self.txt_aciklama.clear()
        self.tbl_kalemler.setRowCount(0)
        self.add_empty_row()
        self.tabs.setCurrentIndex(0)

    def _set_fatura_mode(self, mode: str) -> None:
        """mode: 'NEW', 'INSPECT', 'EDIT'."""
        self._view_mode = mode
        readonly = mode == "INSPECT"
        for w in (
            self.cmb_turu,
            self.cmb_senaryo,
            self.txt_fatura_no,
            self.cmb_cari,
            self.dt_tarih,
            self.dt_vade,
            self.cmb_odeme,
            self.txt_aciklama,
            self.chk_entegre,
            self.rb_haric,
            self.rb_dahil,
        ):
            w.setEnabled(not readonly)
        if hasattr(self, "cmb_satici"):
            self.cmb_satici.setEnabled(not readonly)
        if hasattr(self, "cmb_depo"):
            self.cmb_depo.setEnabled(not readonly)

        self.tbl_kalemler.setEditTriggers(
            QtWidgets.QAbstractItemView.NoEditTriggers
            if readonly
            else QtWidgets.QAbstractItemView.AllEditTriggers
        )
        if hasattr(self, "btn_save"):
            self.btn_save.setEnabled(not readonly)
            self.btn_save.setText(
                "[F2] Faturayı Güncelle" if mode == "EDIT" else "[F2] Faturayı Kaydet"
            )
        for b in ("btn_add_row", "btn_stk", "btn_del_row"):
            if hasattr(self, b):
                getattr(self, b).setEnabled(not readonly)

        if not hasattr(self, "mode_banner"):
            return
        if mode == "NEW":
            self.mode_banner.setVisible(False)
            return

        fat_no = self.txt_fatura_no.text().strip()
        if mode == "INSPECT":
            self.mode_banner.setStyleSheet(
                "QFrame { background: #EBF4FF; border: 1px solid #5B9BD5; border-radius: 3px; }"
            )
            self.lbl_mode_info.setText(
                f"👁 İNCELEME MODU — Kayıtlı Fatura ({fat_no}) salt-okunur görüntüleniyor."
            )
            self.lbl_mode_info.setStyleSheet("font-weight: bold; color: #1E3A8A; font-size: 11px; border: none;")
            self.btn_switch_edit.setVisible(True)
            self.btn_switch_inspect.setVisible(False)
        else:
            self.mode_banner.setStyleSheet(
                "QFrame { background: #FEF3C7; border: 1px solid #F59E0B; border-radius: 3px; }"
            )
            self.lbl_mode_info.setText(
                f"✏️ DEĞİŞTİRME MODU — Fatura ({fat_no}) düzenleniyor. Kaydetmek için [F2] Faturayı Güncelle'ye basın."
            )
            self.lbl_mode_info.setStyleSheet("font-weight: bold; color: #92400E; font-size: 11px; border: none;")
            self.btn_switch_edit.setVisible(False)
            self.btn_switch_inspect.setVisible(True)
        self.mode_banner.setVisible(True)

    def inspect_selected_fatura(self) -> None:
        r = self.tbl_faturalar.currentRow()
        if r < 0 or not self.tbl_faturalar.item(r, 0):
            return
        fid = int(self.tbl_faturalar.item(r, 0).data(QtCore.Qt.UserRole))
        self.load_fatura_by_id(fid, mode="INSPECT")

    def edit_selected_fatura(self) -> None:
        r = self.tbl_faturalar.currentRow()
        if r < 0 or not self.tbl_faturalar.item(r, 0):
            return
        fid = int(self.tbl_faturalar.item(r, 0).data(QtCore.Qt.UserRole))
        self.load_fatura_by_id(fid, mode="EDIT")

    def load_fatura_by_id(self, fatura_id: int, mode: str = "INSPECT") -> None:
        d = self.repo.get_fatura_detay(fatura_id)
        if not d:
            return
        self._editing_fatura_id = int(d["id"])
        idx_t = self.cmb_turu.findData(d.get("fatura_turu"))
        if idx_t >= 0:
            self.cmb_turu.setCurrentIndex(idx_t)
        sen = str(d.get("senaryo") or "EARSIV")
        for i in range(self.cmb_senaryo.count()):
            if self.cmb_senaryo.itemText(i).startswith(sen):
                self.cmb_senaryo.setCurrentIndex(i)
                break
        self.txt_fatura_no.setText(str(d.get("fatura_no") or ""))
        for i in range(self.cmb_cari.count()):
            c_data = self.cmb_cari.itemData(i)
            if c_data and int(c_data["id"]) == int(d["cari_id"]):
                self.cmb_cari.setCurrentIndex(i)
                break
        dt_t = QtCore.QDate.fromString(str(d.get("tarih") or ""), "yyyy-MM-dd")
        if dt_t.isValid():
            self.dt_tarih.setDate(dt_t)
        dt_v = QtCore.QDate.fromString(str(d.get("vade_tarihi") or ""), "yyyy-MM-dd")
        if dt_v.isValid():
            self.dt_vade.setDate(dt_v)
        idx_o = self.cmb_odeme.findData(d.get("odeme_tipi"))
        if idx_o >= 0:
            self.cmb_odeme.setCurrentIndex(idx_o)
        if hasattr(self, "cmb_satici"):
            idx_s = self.cmb_satici.findData(d.get("satici_kodu") or "")
            if idx_s >= 0:
                self.cmb_satici.setCurrentIndex(idx_s)
        if hasattr(self, "cmb_depo"):
            idx_d = self.cmb_depo.findData(d.get("depo_kodu") or "MERKEZ")
            if idx_d >= 0:
                self.cmb_depo.setCurrentIndex(idx_d)
        self.txt_aciklama.setText(str(d.get("aciklama") or ""))

        self._updating_cells = True
        try:
            self.tbl_kalemler.setRowCount(0)
            for k in d.get("kalemler", []):
                r = self.add_empty_row()
                self._updating_cells = True
                it_kod = self.tbl_kalemler.item(r, self.COL_STOK_KODU)
                it_ad = self.tbl_kalemler.item(r, self.COL_STOK_ADI)
                it_mik = self.tbl_kalemler.item(r, self.COL_MIKTAR)
                it_bir = self.tbl_kalemler.item(r, self.COL_BIRIM)
                it_fiy = self.tbl_kalemler.item(r, self.COL_FIYAT)
                it_isk = self.tbl_kalemler.item(r, self.COL_ISKONTO)
                it_kdv = self.tbl_kalemler.item(r, self.COL_KDV_ORAN)
                if it_kod:
                    it_kod.setText(str(k.get("stok_kodu") or ""))
                    if k.get("stok_id"):
                        it_kod.setData(QtCore.Qt.UserRole, int(k["stok_id"]))
                if it_ad:
                    it_ad.setText(str(k.get("stok_adi") or ""))
                if it_mik:
                    it_mik.setText(f"{float(k.get('miktar', 1.0)):.2f}")
                if it_bir:
                    it_bir.setText(str(k.get("birim") or "Adet"))
                if it_fiy:
                    it_fiy.setText(f"{float(k.get('birim_fiyat', 0.0)):.2f}")
                if it_isk:
                    it_isk.setText(f"{float(k.get('iskonto_orani', 0.0)):.2f}")
                if it_kdv:
                    it_kdv.setText(f"{float(k.get('kdv_orani', 20.0)):.0f}")
                self._calculate_row(r)
            if self.tbl_kalemler.rowCount() == 0:
                self.add_empty_row()
        finally:
            self._updating_cells = False
        self._recalculate_totals()
        self.tabs.setCurrentIndex(0)
        self._set_fatura_mode(mode)

    def yeni_fatura(self) -> None:
        """Yeni fatura formunu sıfırlar."""
        self.reset_form()

    def goster_onizleme(self) -> HtmlReportDialog:
        """Giriş yapılmakta olan taslak faturanın anlık resmi A4 e-Arşiv / e-Fatura görsel önizlemesini üretir."""
        firma = self.repo.get_firma(self.firma_id) or {}
        cari_obj = self.cmb_cari.currentData() or {}
        cari_unvan = cari_obj.get("unvan", "MUHTELİF MÜŞTERİ")
        cari_vkn = cari_obj.get("vergi_no") or cari_obj.get("tc_kimlik_no") or "-"
        cari_vd = cari_obj.get("vergi_dairesi", "-")
        fatura_no = self.txt_fatura_no.text().strip() or "TASLAK-0001"
        tarih_str = self.dt_tarih.date().toString("yyyy-MM-dd")
        senaryo = self.cmb_senaryo.currentText()

        kalem_rows = []
        for r in range(self.tbl_kalemler.rowCount()):
            kod = self.tbl_kalemler.item(r, self.COL_STOK_KODU).text() if self.tbl_kalemler.item(r, self.COL_STOK_KODU) else ""
            ad = self.tbl_kalemler.item(r, self.COL_STOK_ADI).text() if self.tbl_kalemler.item(r, self.COL_STOK_ADI) else ""
            mik_s = self.tbl_kalemler.item(r, self.COL_MIKTAR).text() if self.tbl_kalemler.item(r, self.COL_MIKTAR) else "1"
            birim = self.tbl_kalemler.item(r, self.COL_BIRIM).text() if self.tbl_kalemler.item(r, self.COL_BIRIM) else "Adet"
            fiy_s = self.tbl_kalemler.item(r, self.COL_FIYAT).text() if self.tbl_kalemler.item(r, self.COL_FIYAT) else "0"
            isk_s = self.tbl_kalemler.item(r, self.COL_ISKONTO).text() if self.tbl_kalemler.item(r, self.COL_ISKONTO) else "0"
            kdv_s = self.tbl_kalemler.item(r, self.COL_KDV_ORAN).text() if self.tbl_kalemler.item(r, self.COL_KDV_ORAN) else "20"
            mat_s = self.tbl_kalemler.item(r, self.COL_MATRAH).text() if self.tbl_kalemler.item(r, self.COL_MATRAH) else "0"
            kdvt_s = self.tbl_kalemler.item(r, self.COL_KDV_TUTAR).text() if self.tbl_kalemler.item(r, self.COL_KDV_TUTAR) else "0"
            top_s = self.tbl_kalemler.item(r, self.COL_TOPLAM).text() if self.tbl_kalemler.item(r, self.COL_TOPLAM) else "0"

            kalem_rows.append(f"""
            <tr>
              <td style="text-align:center;">{r + 1}</td>
              <td><b>{kod}</b></td>
              <td>{ad}</td>
              <td style="text-align:right;">{mik_s}</td>
              <td style="text-align:center;">{birim}</td>
              <td style="text-align:right;">{fiy_s} TL</td>
              <td style="text-align:right;">%{isk_s}</td>
              <td style="text-align:right;">{mat_s} TL</td>
              <td style="text-align:center;">%{kdv_s}</td>
              <td style="text-align:right;">{kdvt_s} TL</td>
              <td style="text-align:right; font-weight:bold;">{top_s} TL</td>
            </tr>
            """)

        ettn = str(uuid.uuid5(uuid.NAMESPACE_DNS, f"{fatura_no}_{tarih_str}"))
        senaryo_ad = "e-ARŞİV FATURA" if "EARSIV" in senaryo else "e-FATURA"
        badge_renk = "#C62828" if "EARSIV" in senaryo else "#1565C0"

        html = f"""
        <!DOCTYPE html>
        <html>
        <head><meta charset="utf-8"/></head>
        <body style="font-family:'DejaVu Sans',Arial,sans-serif; color:#1C2833; font-size:11px; margin:15px;">
          <table style="width:100%; border-collapse:collapse; margin-bottom:15px; border-bottom:2px solid {badge_renk}; padding-bottom:8px;">
            <tr>
              <td style="width:58%; vertical-align:top;">
                <h2 style="margin:0 0 4px 0; color:#0F2942; font-size:16px;">{firma.get('unvan', 'ŞİRKET ÜNVANI')}</h2>
                <div style="color:#546E7A; line-height:1.5;">
                  <b>Adres:</b> {firma.get('adres', '')} {firma.get('ilce', '')} / {firma.get('il', '')}<br/>
                  <b>Vergi Dairesi:</b> {firma.get('vergi_dairesi', '')} &nbsp;|&nbsp; <b>VKN/TCKN:</b> {firma.get('vergi_no', firma.get('tc_kimlik_no', ''))}
                </div>
              </td>
              <td style="width:42%; vertical-align:top; text-align:right;">
                <div style="display:inline-block; background:{badge_renk}; color:#FFFFFF; padding:6px 16px; border-radius:4px; font-size:14px; font-weight:bold; letter-spacing:1px; margin-bottom:6px;">
                  {senaryo_ad} (TASLAK ÖNİZLEME)
                </div>
                <div style="font-size:11px; color:#546E7A;"><b>Fatura No:</b> {fatura_no} &nbsp;|&nbsp; <b>Tarih:</b> {tarih_str}</div>
                <div style="font-family:monospace; font-size:9.5px; color:#78909C;">ETTN: {ettn}</div>
              </td>
            </tr>
          </table>

          <div style="background:#F8FAFC; border:1px solid #D5DFEB; border-left:4px solid #1E4976; border-radius:4px; padding:8px 12px; margin-bottom:14px;">
            <div style="font-weight:bold; color:#1E4976; font-size:11px; margin-bottom:4px;">SAYIN (ALICI BİLGİLERİ):</div>
            <div style="font-size:12px; font-weight:bold; color:#0F2942;">{cari_unvan}</div>
            <div style="color:#475569;"><b>VKN/TCKN:</b> {cari_vkn} &nbsp;|&nbsp; <b>Vergi Dairesi:</b> {cari_vd}</div>
          </div>

          <table style="width:100%; border-collapse:collapse; margin-bottom:12px;" border="1" bordercolor="#CBD5E1">
            <thead>
              <tr style="background:#E2E8F0; color:#1E293B; font-weight:bold; text-align:center;">
                <th style="padding:5px;">#</th>
                <th style="padding:5px;">Stok Kodu</th>
                <th style="padding:5px;">Mal / Hizmet Cinsi</th>
                <th style="padding:5px;">Miktar</th>
                <th style="padding:5px;">Birim</th>
                <th style="padding:5px;">Birim Fiyat</th>
                <th style="padding:5px;">İsk %</th>
                <th style="padding:5px;">Matrah</th>
                <th style="padding:5px;">KDV%</th>
                <th style="padding:5px;">KDV Tutarı</th>
                <th style="padding:5px;">Satır Toplamı</th>
              </tr>
            </thead>
            <tbody>
              {''.join(kalem_rows)}
            </tbody>
          </table>

          <div style="float:right; width:340px; background:#F8FAFC; border:1px solid #CBD5E1; border-radius:4px; padding:10px; font-size:11px;">
            <table style="width:100%; border-collapse:collapse;">
              <tr><td style="color:#546E7A; padding:3px 0;">{self.lbl_ara_toplam.text()}</td></tr>
              <tr><td style="color:#546E7A; padding:3px 0;">{self.lbl_iskonto_toplam.text()}</td></tr>
              <tr><td style="font-weight:bold; padding:3px 0;">{self.lbl_matrah_toplam.text()}</td></tr>
              <tr><td style="color:#546E7A; padding:3px 0;">{self.lbl_kdv_toplam.text()}</td></tr>
              <tr style="border-top:2px solid #1E4976;"><td style="font-size:13px; font-weight:bold; color:#1E4976; padding:6px 0;">{self.lbl_genel_toplam.text()}</td></tr>
            </table>
          </div>
          <div style="clear:both;"></div>
          <div style="margin-top:10px; font-style:italic; font-size:11px; font-weight:bold; color:#0F2942;">
            {self.lbl_yaziyla.text()}
          </div>
        </body>
        </html>
        """
        dlg = HtmlReportDialog(
            f"e-Arşiv / e-Fatura Önizleme — {fatura_no}",
            html,
            f"fatura_{fatura_no}.pdf",
            parent=self,
        )
        return dlg

    def _refresh_satici_combo(self) -> None:
        if hasattr(self, "cmb_satici"):
            cur = self.cmb_satici.currentData() or ""
            self.cmb_satici.clear()
            self.cmb_satici.addItem("--- Satıcı / Plasiyer Yok ---", "")
            for s in self.repo.list_saticilar(self.firma_id, sadece_aktif=True):
                self.cmb_satici.addItem(f"[{s['kod']}] {s['ad_soyad']}", s["kod"])
            idx = self.cmb_satici.findData(cur)
            if idx >= 0:
                self.cmb_satici.setCurrentIndex(idx)

        if hasattr(self, "cmb_flt_satici"):
            flt_cur = self.cmb_flt_satici.currentData() or "TUMU"
            self.cmb_flt_satici.clear()
            self.cmb_flt_satici.addItem("Tüm Satıcılar", "TUMU")
            for s in self.repo.list_saticilar(self.firma_id, sadece_aktif=True):
                self.cmb_flt_satici.addItem(f"[{s['kod']}] {s['ad_soyad']}", s["kod"])
            flt_idx = self.cmb_flt_satici.findData(flt_cur)
            if flt_idx >= 0:
                self.cmb_flt_satici.setCurrentIndex(flt_idx)

        try:
            depolar = self.repo.list_depolar(self.firma_id)
        except Exception:
            depolar = []

        if hasattr(self, "cmb_depo"):
            cur_d = self.cmb_depo.currentData() or "MERKEZ"
            self.cmb_depo.clear()
            for d in depolar:
                self.cmb_depo.addItem(f"{d['kod']} - {d['ad']}", d["kod"])
            idx_d = self.cmb_depo.findData(cur_d)
            if idx_d >= 0:
                self.cmb_depo.setCurrentIndex(idx_d)

        if hasattr(self, "cmb_flt_depo"):
            cur_fd = self.cmb_flt_depo.currentData() or "TUMU"
            self.cmb_flt_depo.clear()
            self.cmb_flt_depo.addItem("Tüm Depolar", "TUMU")
            for d in depolar:
                self.cmb_flt_depo.addItem(f"{d['kod']} - {d['ad']}", d["kod"])
            idx_fd = self.cmb_flt_depo.findData(cur_fd)
            if idx_fd >= 0:
                self.cmb_flt_depo.setCurrentIndex(idx_fd)

    def _on_cari_changed(self) -> None:
        c = self.cmb_cari.currentData()
        if c:
            vkn = c.get("vergi_no") or c.get("tc_kimlik_no") or "-"
            vd = c.get("vergi_dairesi") or ""
            vd_str = f" / {vd} VD" if vd else ""
            self.lbl_cari_vkn.setText(f"VKN/TCKN: <b>{vkn}</b>{vd_str}")
            # Carinin varsayılan satıcısı varsa otomatik seç
            if hasattr(self, "cmb_satici") and c.get("satici_kodu"):
                idx = self.cmb_satici.findData(c["satici_kodu"])
                if idx >= 0:
                    self.cmb_satici.setCurrentIndex(idx)
        else:
            self.lbl_cari_vkn.setText("VKN/TCKN: -")

    def _on_fatura_turu_changed(self) -> None:
        # Fatura türü değiştikçe serbest fiyatları veya stokları güncelle
        pass

    # ------------------------------------------------------------------
    # FATURA KAYIT (Veritabanı & Entegrasyon)
    # ------------------------------------------------------------------
    def save_fatura(self) -> None:
        if getattr(self, "_view_mode", "NEW") == "INSPECT":
            QtWidgets.QMessageBox.information(
                self,
                "İnceleme Modu",
                "Belge şu anda salt okunur İnceleme Modunda.\nDeğişiklik yapmak için üstteki 'Değiştir Moduna Geç' butonunu kullanın.",
            )
            return

        cari_obj = self.cmb_cari.currentData()
        if not cari_obj:
            QtWidgets.QMessageBox.warning(self, "Cari Eksik", "Lütfen faturanın düzenleneceği Cari Hesabı seçin.")
            return

        kalemler_to_save: list[dict[str, Any]] = []
        for r in range(self.tbl_kalemler.rowCount()):
            it_kod = self.tbl_kalemler.item(r, self.COL_STOK_KODU)
            it_ad = self.tbl_kalemler.item(r, self.COL_STOK_ADI)
            it_mik = self.tbl_kalemler.item(r, self.COL_MIKTAR)
            it_bir = self.tbl_kalemler.item(r, self.COL_BIRIM)
            it_fiy = self.tbl_kalemler.item(r, self.COL_FIYAT)
            it_isk = self.tbl_kalemler.item(r, self.COL_ISKONTO)
            it_kdv = self.tbl_kalemler.item(r, self.COL_KDV_ORAN)

            mik = _parse_float(it_mik.text() if it_mik else 0.0)
            fiy = _parse_float(it_fiy.text() if it_fiy else 0.0)
            if mik <= 0 or fiy <= 0:
                continue

            stok_id = it_kod.data(QtCore.Qt.UserRole) if it_kod else None
            stok_kodu = it_kod.text().strip() if it_kod else "HIZMET"
            stok_adi = it_ad.text().strip() if it_ad else "Ticari Mal / Hizmet"
            birim = it_bir.text().strip() if it_bir else "Adet"
            isk = _parse_float(it_isk.text() if it_isk else 0.0)
            kdv_o = _parse_float(it_kdv.text() if it_kdv else 20.0)

            kalemler_to_save.append(
                {
                    "stok_id": stok_id,
                    "stok_kodu": stok_kodu,
                    "stok_adi": stok_adi,
                    "miktar": mik,
                    "birim": birim,
                    "birim_fiyat": fiy,
                    "iskonto_orani": isk,
                    "kdv_orani": kdv_o,
                }
            )

        if not kalemler_to_save:
            QtWidgets.QMessageBox.warning(self, "Kalem Yok", "Faturaya en az bir satır miktar ve fiyatı olan kalem girmelisiniz.")
            return

        try:
            senaryo_raw = self.cmb_senaryo.currentText().split()[0]
            sat_kodu = self.cmb_satici.currentData() if hasattr(self, "cmb_satici") else ""
            depo_kd = self.cmb_depo.currentData() if hasattr(self, "cmb_depo") else "MERKEZ"
            fatura_no_str = self.txt_fatura_no.text().strip()
            is_update = getattr(self, "_editing_fatura_id", None) is not None
            if is_update:
                fatura_id = self.repo.update_fatura(
                    fatura_id=int(self._editing_fatura_id),
                    firma_id=self.firma_id,
                    fatura_no=fatura_no_str,
                    fatura_turu=self.cmb_turu.currentData(),
                    tarih=self.dt_tarih.date().toString("yyyy-MM-dd"),
                    cari_id=int(cari_obj["id"]),
                    kalemler=kalemler_to_save,
                    senaryo=senaryo_raw,
                    vade_tarihi=self.dt_vade.date().toString("yyyy-MM-dd"),
                    odeme_tipi=self.cmb_odeme.currentData(),
                    aciklama=self.txt_aciklama.text().strip(),
                    entegre_et=self.chk_entegre.isChecked(),
                    satici_kodu=sat_kodu or "",
                    depo_kodu=depo_kd or "MERKEZ",
                )
            else:
                fatura_id = self.repo.save_fatura(
                    firma_id=self.firma_id,
                    fatura_no=fatura_no_str,
                    fatura_turu=self.cmb_turu.currentData(),
                    tarih=self.dt_tarih.date().toString("yyyy-MM-dd"),
                    cari_id=int(cari_obj["id"]),
                    kalemler=kalemler_to_save,
                    senaryo=senaryo_raw,
                    vade_tarihi=self.dt_vade.date().toString("yyyy-MM-dd"),
                    odeme_tipi=self.cmb_odeme.currentData(),
                    aciklama=self.txt_aciklama.text().strip(),
                    entegre_et=self.chk_entegre.isChecked(),
                    satici_kodu=sat_kodu or "",
                    depo_kodu=depo_kd or "MERKEZ",
                )
            odeme_kodu = self.cmb_odeme.currentData()
            taksit_bilgi = ""
            if odeme_kodu == "TAKSITLI":
                ft_row = self.repo.conn.execute(
                    "SELECT genel_toplam FROM faturalar WHERE id = ?", (int(fatura_id),)
                ).fetchone()
                g_toplam = float(ft_row["genel_toplam"]) if ft_row else 0.0
                if g_toplam > 0:
                    ayar = self._pending_taksit_ayari or {
                        "taksit_sayisi": 3,
                        "pesinat": 0.0,
                        "ilk_vade": self.dt_vade.date().toString("yyyy-MM-dd"),
                        "periyot_gun": 30,
                        "vade_farki": 0.0,
                        "odeme_kanali": "KASA",
                    }
                    olusan = self.repo.create_fatura_taksit_plani(
                        firma_id=self.firma_id,
                        fatura_id=int(fatura_id),
                        cari_id=int(cari_obj["id"]),
                        toplam_tutar=g_toplam,
                        taksit_sayisi=int(ayar["taksit_sayisi"]),
                        ilk_vade_tarihi=str(ayar["ilk_vade"]),
                        pesinat=float(ayar["pesinat"]),
                        periyot_gun=int(ayar["periyot_gun"]),
                        vade_farki_oran=float(ayar["vade_farki"]),
                        odeme_kanali=str(ayar["odeme_kanali"]),
                    )
                    taksit_bilgi = f"\nTaksit Planı: {len(olusan)} satır oluşturuldu."

            self.refresh_all()
            self.veri_degisti.emit()
            title = "Fatura Güncellendi" if is_update else "Fatura Kaydedildi"
            msg = (
                f"Fatura ve bağlı cari/stok/muhasebe kayıtları güncellendi.\nBelge No: {fatura_no_str}\nFatura ID: {fatura_id}{taksit_bilgi}"
                if is_update
                else f"Fatura başarıyla kaydedildi ve entegrasyonu tamamlandı.\nBelge No: {fatura_no_str}\nFatura ID: {fatura_id}{taksit_bilgi}"
            )
            QtWidgets.QMessageBox.information(self, title, msg)
            self.reset_form()
            self.tabs.setCurrentIndex(1)
        except Exception as exc:
            QtWidgets.QMessageBox.critical(self, "Kayıt Hatası", f"Fatura kaydedilirken hata oluştu:\n{exc}")

    # ------------------------------------------------------------------
    # FATURA LİSTESİ VE e-FATURA ÖNİZLEME
    # ------------------------------------------------------------------
    def refresh_fatura_listesi(self) -> None:
        tur = self.cmb_flt_tur.currentData() if hasattr(self, "cmb_flt_tur") else "TUMU"
        sat_flt = self.cmb_flt_satici.currentData() if hasattr(self, "cmb_flt_satici") else "TUMU"
        depo_flt = self.cmb_flt_depo.currentData() if hasattr(self, "cmb_flt_depo") else "TUMU"
        rows = self.repo.list_faturalar(self.firma_id, fatura_turu=tur, satici_kodu=sat_flt, depo_kodu=depo_flt)
        self.tbl_faturalar.setRowCount(len(rows))
        for i, r in enumerate(rows):
            vals = [
                r["tarih"],
                r["fatura_no"],
                r["fatura_turu"],
                r["senaryo"],
                r["cari_unvan"],
                r.get("depo_kodu") or "MERKEZ",
                r.get("satici_kodu") or "-",
                r["odeme_tipi"],
                fmt_money(r["ara_toplam"]),
                fmt_money(r["kdv_toplam"]),
                fmt_money(r["genel_toplam"]),
            ]
            for c_i, val in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(val)
                if c_i == 0:
                    it.setData(QtCore.Qt.UserRole, int(r["id"]))
                    it.setTextAlignment(QtCore.Qt.AlignCenter)
                elif c_i in (1, 2, 3, 5, 6, 7):
                    it.setTextAlignment(QtCore.Qt.AlignCenter)
                    if c_i == 1:
                        it.setFont(QtGui.QFont("DejaVu Sans", 9, QtGui.QFont.Bold))
                elif c_i >= 8:
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                    it.setFont(QtGui.QFont("monospace", 9))
                    if c_i == 10:
                        it.setBackground(QtGui.QColor("#FFFDE7"))
                        it.setFont(QtGui.QFont("monospace", 9, QtGui.QFont.Bold))
                self.tbl_faturalar.setItem(i, c_i, it)

    def _apply_list_filter(self) -> None:
        q = self.txt_flt_ara.text().strip().lower()
        for r in range(self.tbl_faturalar.rowCount()):
            it_no = self.tbl_faturalar.item(r, 1)
            it_unv = self.tbl_faturalar.item(r, 4)
            match = not q or (it_no and q in it_no.text().lower()) or (it_unv and q in it_unv.text().lower())
            self.tbl_faturalar.setRowHidden(r, not match)

    def preview_current_invoice(self) -> None:
        """Giriş yapılmakta olan faturanın anlık önizlemesi."""
        QtWidgets.QMessageBox.information(
            self,
            "Önizleme Bilgisi",
            "Faturayı kaydettikten sonra resmi GİB A4 e-Arşiv / e-Fatura görseli ve UBL-TR XML formatı otomatik hazırlanır.",
        )

    def preview_efatura(self) -> None:
        self.tabs.setCurrentIndex(1)
        r = self.tbl_faturalar.currentRow()
        if r < 0 or not self.tbl_faturalar.item(r, 0):
            QtWidgets.QMessageBox.information(self, "Seçim Yapın", "Lütfen listeden görüntülemek istediğiniz faturayı seçin.")
            return
        fatura_id = int(self.tbl_faturalar.item(r, 0).data(QtCore.Qt.UserRole))
        ft = self.repo.get_fatura_detay(fatura_id)
        if not ft:
            return
        firma = self.repo.get_firma(self.firma_id) or {}
        xml_str = self.repo.generate_ubl_xml(fatura_id)

        # GİB Standartlarında Profesyonel A4 e-Arşiv / e-Fatura Şablonu
        kalem_rows = [
            f"""
            <tr>
              <td style="text-align:center;">{k['sira_no']}</td>
              <td><b>{k['stok_kodu']}</b></td>
              <td>{k['stok_adi']}</td>
              <td style="text-align:right;">{k['miktar']:.2f}</td>
              <td style="text-align:center;">{k['birim']}</td>
              <td style="text-align:right;">{fmt_money(k['birim_fiyat'])} TL</td>
              <td style="text-align:right;">%{k.get('iskonto_orani', 0.0):.0f}</td>
              <td style="text-align:right;">{fmt_money(k.get('matrah', k['birim_fiyat'] * k['miktar']))} TL</td>
              <td style="text-align:center;">%{k['kdv_orani']:.0f}</td>
              <td style="text-align:right;">{fmt_money(k['kdv_tutari'])} TL</td>
              <td style="text-align:right; font-weight:bold;">{fmt_money(k['toplam_tutar'])} TL</td>
            </tr>
            """
            for k in ft["kalemler"]
        ]

        ettn = str(uuid.uuid5(uuid.NAMESPACE_DNS, f"{ft['fatura_no']}_{ft['tarih']}"))
        senaryo_ad = "e-ARŞİV FATURA" if "EARSIV" in ft["senaryo"] else "e-FATURA"
        badge_renk = "#C62828" if "EARSIV" in ft["senaryo"] else "#1565C0"

        govde = f"""
        <div style="font-family:'DejaVu Sans',Arial,sans-serif; color:#1C2833; font-size:11px;">
          <!-- Üst Başlık & Logo & Belge Künyesi -->
          <table style="width:100%; border-collapse:collapse; margin-bottom:15px; border-bottom:2px solid {badge_renk}; padding-bottom:8px;">
            <tr>
              <td style="width:58%; vertical-align:top;">
                <h2 style="margin:0 0 4px 0; color:#0F2942; font-size:16px;">{firma.get('unvan', 'ŞİRKET ÜNVANI')}</h2>
                <div style="color:#546E7A; line-height:1.5;">
                  <b>Adres:</b> {firma.get('adres', '')} {firma.get('ilce', '')} / {firma.get('il', '')}<br/>
                  <b>Vergi Dairesi:</b> {firma.get('vergi_dairesi', '')} &nbsp;|&nbsp; <b>VKN/TCKN:</b> {firma.get('vergi_no', firma.get('tc_kimlik_no', ''))}<br/>
                  <b>Ticaret Sicil No:</b> {firma.get('ticaret_sicil_no', '12345')} &nbsp;|&nbsp; <b>Mersis No:</b> {firma.get('mersis_no', '012345678900001')}
                </div>
              </td>
              <td style="width:42%; vertical-align:top; text-align:right;">
                <div style="display:inline-block; background:{badge_renk}; color:#FFFFFF; padding:6px 16px; border-radius:4px; font-size:14px; font-weight:bold; letter-spacing:1px; margin-bottom:6px;">
                  {senaryo_ad}
                </div>
                <table style="margin-left:auto; text-align:left; font-size:11px; border-collapse:collapse;">
                  <tr><td style="padding:2px 6px; font-weight:bold; color:#546E7A;">Fatura No:</td><td style="padding:2px 6px; font-weight:bold; color:#0F2942;">{ft['fatura_no']}</td></tr>
                  <tr><td style="padding:2px 6px; font-weight:bold; color:#546E7A;">Düzenleme Tarihi:</td><td style="padding:2px 6px;">{ft['tarih']}</td></tr>
                  <tr><td style="padding:2px 6px; font-weight:bold; color:#546E7A;">Düzenleme Saati:</td><td style="padding:2px 6px;">{datetime.now().strftime('%H:%M:%S')}</td></tr>
                  <tr><td style="padding:2px 6px; font-weight:bold; color:#546E7A;">Fatura Tipi:</td><td style="padding:2px 6px;">{ft['fatura_turu']}</td></tr>
                  <tr><td style="padding:2px 6px; font-weight:bold; color:#546E7A;">ETTN:</td><td style="padding:2px 6px; font-family:monospace; font-size:9.5px;">{ettn}</td></tr>
                </table>
              </td>
            </tr>
          </table>

          <!-- Alıcı / Muhatap Bilgileri -->
          <div style="background:#F8FAFC; border:1px solid #D5DFEB; border-left:4px solid #1E4976; border-radius:4px; padding:8px 12px; margin-bottom:14px;">
            <div style="font-weight:bold; color:#1E4976; font-size:11px; margin-bottom:4px; text-transform:uppercase;">SAYIN (ALICI BİLGİLERİ):</div>
            <div style="font-size:12px; font-weight:bold; color:#0F2942; margin-bottom:2px;">{ft['cari_unvan']}</div>
            <div style="color:#475569;">
              <b>Vergi Dairesi:</b> {ft.get('cari_vd', '-')} &nbsp;&nbsp;|&nbsp;&nbsp; <b>VKN / TCKN:</b> {ft.get('cari_vkn', '-')} &nbsp;&nbsp;|&nbsp;&nbsp; <b>Ödeme Türü:</b> {ft.get('odeme_tipi', 'Açık')}
            </div>
          </div>

          <!-- Kalemler Tablosu -->
          <table style="width:100%; border-collapse:collapse; margin-bottom:12px;" border="1" bordercolor="#CBD5E1">
            <thead>
              <tr style="background:#E2E8F0; color:#1E293B; font-weight:bold; text-align:center;">
                <th style="padding:6px 4px;">#</th>
                <th style="padding:6px 6px;">Stok Kodu</th>
                <th style="padding:6px 6px;">Mal / Hizmet Cinsi</th>
                <th style="padding:6px 6px;">Miktar</th>
                <th style="padding:6px 4px;">Birim</th>
                <th style="padding:6px 6px;">Birim Fiyat</th>
                <th style="padding:6px 4px;">İsk %</th>
                <th style="padding:6px 6px;">Matrah</th>
                <th style="padding:6px 4px;">KDV%</th>
                <th style="padding:6px 6px;">KDV Tutarı</th>
                <th style="padding:6px 8px;">Satır Toplamı</th>
              </tr>
            </thead>
            <tbody>
              {''.join(kalem_rows)}
            </tbody>
          </table>

          <!-- Alt KDV ve Toplamlar Kutusu -->
          <table style="width:100%; border-collapse:collapse; margin-top:10px;">
            <tr>
              <td style="width:55%; vertical-align:top;">
                <div style="background:#F1F5F9; border:1px solid #CBD5E1; border-radius:4px; padding:8px 10px; margin-bottom:8px;">
                  <b>{para_yaziyla(ft['genel_toplam'])}</b>
                </div>
                <div style="font-size:10px; color:#64748B; line-height:1.4;">
                  Bu fatura 509 Sıra No'lu VUK Genel Tebliği uyarınca elektronik ortamda üretilmiş, saklanmış ve ibraz edilmiştir.<br/>
                  GİB e-Belge Doğrulama Kodu: <b>{ettn[:16].upper()}</b>
                </div>
              </td>
              <td style="width:45%; vertical-align:top;">
                <table style="width:100%; border-collapse:collapse; border:1px solid #CBD5E1;" border="1" bordercolor="#CBD5E1">
                  <tr>
                    <td style="padding:5px 8px; font-weight:bold; background:#F8FAFC;">Mal / Hizmet Toplam Tutarı:</td>
                    <td style="padding:5px 8px; text-align:right;">{fmt_money(ft['ara_toplam'])} TL</td>
                  </tr>
                  <tr>
                    <td style="padding:5px 8px; font-weight:bold; background:#F8FAFC;">Toplam İskonto:</td>
                    <td style="padding:5px 8px; text-align:right;">{fmt_money(ft.get('iskonto_toplam', 0.0))} TL</td>
                  </tr>
                  <tr>
                    <td style="padding:5px 8px; font-weight:bold; background:#F8FAFC;">Hesaplanan KDV:</td>
                    <td style="padding:5px 8px; text-align:right;">{fmt_money(ft['kdv_toplam'])} TL</td>
                  </tr>
                  <tr style="background:#FFF9C4; color:#B71C1C; font-size:13px; font-weight:bold;">
                    <td style="padding:7px 8px;">ÖDENECEK GENEL TOPLAM:</td>
                    <td style="padding:7px 8px; text-align:right;">{fmt_money(ft['genel_toplam'])} TL</td>
                  </tr>
                </table>
              </td>
            </tr>
          </table>
        </div>
        """
        html = build_report_html(firma, f"GİB {senaryo_ad} GÖRSEL ÖNİZLEME", f"Belge No: {ft['fatura_no']}", govde)
        HtmlReportDialog(
            f"e-Fatura Önizleme — {ft['fatura_no']}",
            html,
            f"efatura_{ft['fatura_no']}.pdf",
            extra_xml=(f"{ft['fatura_no']}_ubl.xml", xml_str),
            parent=self,
        ).exec_()

    def delete_selected_fatura(self) -> None:
        if self.tabs.currentIndex() != 1:
            self.tabs.setCurrentIndex(1)
        r = self.tbl_faturalar.currentRow()
        if r < 0 or not self.tbl_faturalar.item(r, 0):
            QtWidgets.QMessageBox.warning(self, "Seçim Yok", "Lütfen listeden iptal edilecek faturayı seçin.")
            return
        fid = int(self.tbl_faturalar.item(r, 0).data(QtCore.Qt.UserRole))
        ans = QtWidgets.QMessageBox.question(
            self,
            "Fatura İptal ve Silme",
            "Seçili faturayı ve ona bağlı stok, cari ve muhasebe entegrasyon kayıtlarını silmek istiyor musunuz?",
            QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No,
        )
        if ans == QtWidgets.QMessageBox.Yes:
            self.repo.delete_fatura(fid)
            self.refresh_all()
            self.veri_degisti.emit()

    def yeni_satis_faturasi(self) -> None:
        self.tabs.setCurrentIndex(0)
        idx = self.cmb_tur.findData("SATIS")
        if idx >= 0:
            self.cmb_tur.setCurrentIndex(idx)
        self.yeni_fatura()

    def yeni_alis_faturasi(self) -> None:
        self.tabs.setCurrentIndex(0)
        idx = self.cmb_tur.findData("ALIS")
        if idx >= 0:
            self.cmb_tur.setCurrentIndex(idx)
        self.yeni_fatura()

    def yeni_iade_faturasi(self) -> None:
        self.tabs.setCurrentIndex(0)
        idx = self.cmb_tur.findData("IADE")
        if idx >= 0:
            self.cmb_tur.setCurrentIndex(idx)
        self.yeni_fatura()

    def kopyala_secili_kalem(self) -> None:
        r = self.tbl_kalemler.currentRow()
        if r < 0:
            return
        vals = [self.tbl_kalemler.item(r, c).text() if self.tbl_kalemler.item(r, c) else "" for c in range(self.tbl_kalemler.columnCount())]
        new_r = self.add_empty_row()
        for c, text in enumerate(vals):
            it = self.tbl_kalemler.item(new_r, c)
            if it:
                it.setText(text)
        self._calculate_row(new_r)
        self._recalculate_totals()

    def _on_faturalar_context_menu(self, pos: QtCore.QPoint) -> QtWidgets.QMenu:
        row = self.tbl_faturalar.rowAt(pos.y())
        if row >= 0:
            self.tbl_faturalar.selectRow(row)
        menu = QtWidgets.QMenu(self)

        act_preview = menu.addAction("🔍 e-Fatura / Resmi Fatura Önizle [F8 / Çift Tık]")
        act_preview.triggered.connect(self.preview_efatura)

        act_inspect = menu.addAction("👁 Faturayı İncele (Salt Okunur) [F4]")
        act_inspect.triggered.connect(self.inspect_selected_fatura)

        act_edit = menu.addAction("✏️ Faturayı Değiştir (Düzenle)")
        act_edit.triggered.connect(self.edit_selected_fatura)

        menu.addSeparator()
        act_muh = menu.addAction("⚡ Faturayı Genel Muhasebeye Aktar / Yeniden Muhasebeleştir")
        act_muh.triggered.connect(self.muhasebelestir_selected_fatura)

        act_print = menu.addAction("🖨️ Faturayı Yazdır / PDF İndir")
        act_print.triggered.connect(self.print_fatura_rapor)

        menu.addSeparator()
        act_satis = menu.addAction("➕ Yeni Satış Faturası Kes [F2]")
        act_satis.triggered.connect(self.yeni_satis_faturasi)

        act_alis = menu.addAction("➕ Yeni Alış Faturası Girişi")
        act_alis.triggered.connect(self.yeni_alis_faturasi)

        act_iade = menu.addAction("➕ Yeni İade Faturası Girişi")
        act_iade.triggered.connect(self.yeni_iade_faturasi)

        menu.addSeparator()
        act_csv = menu.addAction("📊 Fatura Listesini CSV / Excel'e Aktar")
        act_csv.triggered.connect(lambda: export_table_to_csv(self, self.tbl_faturalar, "faturalar_listesi.csv"))

        menu.addSeparator()
        act_sil = menu.addAction("🗑️ Faturayı İptal Et / Sil [Del]")
        act_sil.triggered.connect(self.delete_selected_fatura)

        if QtWidgets.QApplication.platformName() != "offscreen":
            menu.exec_(self.tbl_faturalar.viewport().mapToGlobal(pos))
        return menu

    def _on_kalemler_context_menu(self, pos: QtCore.QPoint) -> QtWidgets.QMenu:
        row = self.tbl_kalemler.rowAt(pos.y())
        if row >= 0:
            self.tbl_kalemler.selectRow(row)
        menu = QtWidgets.QMenu(self)

        act_stok = menu.addAction("📦 Stok Rehberinden Seç [F10]")
        act_stok.triggered.connect(self.open_stok_rehberi)

        act_ekle = menu.addAction("➕ Yeni Kalem Satırı Ekle [F3 / Ins]")
        act_ekle.triggered.connect(self.add_empty_row)

        act_tevkifat = menu.addAction("📑 KDV Tevkifatı Hesapla (Tebliğ Oranları)")
        act_tevkifat.triggered.connect(self.open_tevkifat_dialog)

        act_kdv = menu.addAction("🔄 KDV Dahil / Hariç Değiştir [F7]")
        act_kdv.triggered.connect(self.toggle_kdv_mode)

        act_kopya = menu.addAction("📋 Seçili Satırı Kopyala / Çoğalt")
        act_kopya.triggered.connect(self.kopyala_secili_kalem)

        menu.addSeparator()
        act_irs = menu.addAction("📥 Açık İrsaliyeden Satır Çek")
        act_irs.triggered.connect(self.irsaliyeden_fatura_aktar)

        menu.addSeparator()
        act_sil = menu.addAction("🗑️ Seçili Satırı Sil [Del]")
        act_sil.triggered.connect(self.remove_current_row)

        if QtWidgets.QApplication.platformName() != "offscreen":
            menu.exec_(self.tbl_kalemler.viewport().mapToGlobal(pos))
        return menu

    def muhasebelestir_selected_fatura(self) -> None:
        """Seçili faturayı genel muhasebe veya işletme defterine yeniden entegre eder."""
        r = self.tbl_faturalar.currentRow()
        if r < 0 or not self.tbl_faturalar.item(r, 0):
            QtWidgets.QMessageBox.information(self, "Seçim Yapın", "Lütfen muhasebeleştirilecek faturayı seçiniz.")
            return
        fatura_id = int(self.tbl_faturalar.item(r, 0).data(QtCore.Qt.UserRole))
        ft = self.repo.get_fatura_detay(fatura_id)
        if not ft:
            return
        try:
            # Önce eski entegrasyon fişi varsa sil
            self.repo.delete_kaynak_fisi(self.firma_id, "FATURA", fatura_id)
            cari = self.repo.get_cari(int(ft["cari_id"])) or {"unvan": ft.get("cari_unvan", "Cari"), "muhasebe_kodu": "120.01"}
            self.repo._entegre_fatura(
                firma_id=self.firma_id,
                fatura_id=fatura_id,
                fatura_no=ft["fatura_no"],
                fatura_turu=ft["fatura_turu"],
                tarih=ft["tarih"],
                cari=cari,
                kalemler=ft["kalemler"],
                genel_toplam=float(ft["genel_toplam"]),
                kapatma_hesap_kodu="100.01" if ft.get("odeme_tipi") == "KASA" else "",
            )
            self.veri_degisti.emit()
            QtWidgets.QMessageBox.information(
                self,
                "Muhasebeleştirme Tamamlandı",
                f"'{ft['fatura_no']}' numaralı fatura muhasebeye başarıyla aktarıldı.",
            )
        except Exception as exc:
            QtWidgets.QMessageBox.critical(self, "Entegrasyon Hatası", f"Muhasebeleştirme sırasında hata:\n{exc}")

    def print_fatura_rapor(self) -> None:
        """Fatura önizlemesini doğrudan açar."""
        if self.tabs.currentIndex() == 0:
            self.preview_current_invoice()
        else:
            self.preview_efatura()

    def open_tevkifat_dialog(self) -> None:
        """KDV Genel Uygulama Tebliği Tevkifat Oranı Seçimi ve Hesaplama"""
        oranlar = [
            ("2/10 - Temizlik Hizmetleri", 2, 10),
            ("3/10 - Yapım İşleri ve Bakım Onarım", 3, 10),
            ("5/10 - Özel Güvenlik ve Koruma", 5, 10),
            ("7/10 - Servis Taşımacılığı Hizmeti", 7, 10),
            ("9/10 - İşgücü Temin Hizmetleri", 9, 10),
            ("4/10 - Fason Tekstil ve Konfeksiyon", 4, 10),
            ("5/10 - Makine / Teçhizat Onarım", 5, 10),
            ("Tevkifat Yok / Sıfırla (0/10)", 0, 10),
        ]
        items = [f"{o[0]}" for o in oranlar]
        secim, ok = QtWidgets.QInputDialog.getItem(
            self,
            "KDV Tevkifatı Seçimi (VUK 117 Seri Nolu Tebliğ)",
            "Uygulamak istediğiniz tevkifat türünü ve oranını seçiniz:",
            items,
            0,
            False,
        )
        if not ok or not secim:
            return
        pay, payda = 0, 10
        for ad, p, pd in oranlar:
            if secim == ad:
                pay, payda = p, pd
                break
        
        # Seçili satır veya tüm satırlara uygula
        r = self.tbl_kalemler.currentRow()
        hedef_satirlar = [r] if r >= 0 else list(range(self.tbl_kalemler.rowCount()))
        for row_idx in hedef_satirlar:
            it_ad = self.tbl_kalemler.item(row_idx, self.COL_STOK_ADI)
            if it_ad:
                cur_text = it_ad.text()
                if " [Tevkifat " in cur_text:
                    cur_text = cur_text.split(" [Tevkifat ")[0]
                if pay > 0:
                    it_ad.setText(f"{cur_text} [Tevkifat {pay}/{payda}]")
                else:
                    it_ad.setText(cur_text)
        QtWidgets.QMessageBox.information(
            self,
            "Tevkifat Bilgisi Eklendi",
            f"KDV Tevkifatı ({pay}/{payda}) fatura kalemlerine başarıyla uygulandı.",
        )

    def irsaliyeden_fatura_aktar(self) -> None:
        """Açık (faturalanmamış) irsaliye ve siparişleri listeler ve faturaya aktarır."""
        rows = self.repo.conn.execute(
            "SELECT * FROM irsaliye_siparis WHERE firma_id = ? AND durum != 'FATURALANDI' ORDER BY tarih DESC",
            (self.firma_id,),
        ).fetchall()
        if not rows:
            QtWidgets.QMessageBox.information(
                self, "Bilgi", "Faturalanmayı bekleyen açık sipariş veya irsaliye bulunamadı."
            )
            return

        items = [
            f"ID:{r['id']} | {r['tarih']} | {r['belge_kategorisi']} | No:{r['belge_no']} | Toplam:{float(r['genel_toplam']):.2f} TL"
            for r in rows
        ]
        secim, ok = QtWidgets.QInputDialog.getItem(
            self,
            "İrsaliye / Sipariş Seçimi",
            "Faturaya aktarmak istediğiniz açık irsaliye veya siparişi seçiniz:",
            items,
            0,
            False,
        )
        if not ok or not secim:
            return
        belge_id = int(secim.split("|")[0].replace("ID:", "").strip())
        belge = self.repo.conn.execute("SELECT * FROM irsaliye_siparis WHERE id = ?", (belge_id,)).fetchone()
        if not belge:
            return

        kalemler = [
            dict(k)
            for k in self.repo.conn.execute(
                "SELECT * FROM irsaliye_siparis_kalemleri WHERE belge_id = ?", (belge_id,)
            ).fetchall()
        ]
        if not kalemler:
            QtWidgets.QMessageBox.warning(self, "Uyarı", "Seçilen belgede kalem kaydı bulunamadı.")
            return

        # Cariyi seç
        for i in range(self.cmb_cari.count()):
            c_data = self.cmb_cari.itemData(i)
            if c_data and int(c_data["id"]) == int(belge["cari_id"]):
                self.cmb_cari.setCurrentIndex(i)
                break

        # Kalemleri ekle
        self._updating_cells = True
        try:
            self.tbl_kalemler.setRowCount(0)
            for k in kalemler:
                r_idx = self.add_empty_row()
                self._updating_cells = True
                it_kod = self.tbl_kalemler.item(r_idx, self.COL_STOK_KODU)
                it_ad = self.tbl_kalemler.item(r_idx, self.COL_STOK_ADI)
                it_mik = self.tbl_kalemler.item(r_idx, self.COL_MIKTAR)
                it_bir = self.tbl_kalemler.item(r_idx, self.COL_BIRIM)
                it_fiy = self.tbl_kalemler.item(r_idx, self.COL_FIYAT)
                it_kdv = self.tbl_kalemler.item(r_idx, self.COL_KDV_ORAN)
                if it_kod:
                    it_kod.setText(str(k.get("stok_kodu") or ""))
                    if k.get("stok_id"):
                        it_kod.setData(QtCore.Qt.UserRole, int(k["stok_id"]))
                if it_ad:
                    it_ad.setText(str(k.get("stok_adi") or ""))
                if it_mik:
                    it_mik.setText(f"{float(k.get('miktar', 1.0)):.2f}")
                if it_bir:
                    it_bir.setText(str(k.get("birim") or "Adet"))
                if it_fiy:
                    it_fiy.setText(f"{float(k.get('birim_fiyat', 0.0)):.2f}")
                if it_kdv:
                    it_kdv.setText(f"{float(k.get('kdv_orani', 20.0)):.0f}")
                self._calculate_row(r_idx)
        finally:
            self._updating_cells = False

        self.txt_aciklama.setText(f"{belge['belge_no']} nolu irsaliyeden aktarıldı.")
        self._recalculate_totals()
        self.tabs.setCurrentIndex(0)
        QtWidgets.QMessageBox.information(
            self,
            "İrsaliye Aktarıldı",
            f"{belge['belge_no']} nolu irsaliyenin tüm kalemleri fatura tablosuna aktarıldı.\nFaturayı kontrol edip [F2] ile kaydedebilirsiniz.",
        )

    # ------------------------------------------------------------------
    # TAKSİTLENDİRME PLANI VE VADE TAKİBİ SEKMESİ
    # ------------------------------------------------------------------
    def _on_odeme_sekli_changed(self) -> None:
        is_taksit = self.cmb_odeme.currentData() == "TAKSITLI"
        if hasattr(self, "btn_taksit_plan"):
            self.btn_taksit_plan.setVisible(is_taksit)

    def _current_fatura_genel_toplam(self) -> float:
        toplam = 0.0
        for r in range(self.tbl_kalemler.rowCount()):
            it = self.tbl_kalemler.item(r, self.COL_TOPLAM)
            if it:
                txt = it.text().replace(".", "").replace(",", ".").replace("₺", "").strip()
                try:
                    toplam += float(txt)
                except ValueError:
                    pass
        return round(toplam, 2)

    def open_taksit_plan_dialog(self) -> None:
        """Fatura için peşinat, taksit sayısı, periyot ve vade farkı planlayıcısını açar."""
        genel_toplam = self._current_fatura_genel_toplam()
        dlg = QtWidgets.QDialog(self)
        dlg.setWindowTitle("Satış / Alış Faturası Taksitlendirme Planı")
        dlg.resize(620, 440)
        vl = QtWidgets.QVBoxLayout(dlg)

        form = QtWidgets.QGridLayout()
        lbl_top = QtWidgets.QLabel(f"Fatura Genel Toplamı: {fmt_money(genel_toplam)} ₺")
        lbl_top.setStyleSheet("font-weight: bold; font-size: 12px; color: #1E40AF;")
        form.addWidget(lbl_top, 0, 0, 1, 4)

        sp_taksit = QtWidgets.QSpinBox()
        sp_taksit.setRange(1, 36)
        sp_taksit.setValue(int((self._pending_taksit_ayari or {}).get("taksit_sayisi", 3)))

        sp_pesinat = QtWidgets.QDoubleSpinBox()
        sp_pesinat.setRange(0.0, max(0.0, genel_toplam - 0.01))
        sp_pesinat.setDecimals(2)
        sp_pesinat.setValue(float((self._pending_taksit_ayari or {}).get("pesinat", 0.0)))

        dt_ilk = QtWidgets.QDateEdit(self.dt_vade.date())
        dt_ilk.setCalendarPopup(True)
        dt_ilk.setDisplayFormat("yyyy-MM-dd")

        cmb_periyot = QtWidgets.QComboBox()
        cmb_periyot.addItem("Aylık (30 Gün)", 30)
        cmb_periyot.addItem("15 Günlük", 15)
        cmb_periyot.addItem("Haftalık (7 Gün)", 7)

        sp_vade_fark = QtWidgets.QDoubleSpinBox()
        sp_vade_fark.setRange(0.0, 100.0)
        sp_vade_fark.setDecimals(2)
        sp_vade_fark.setSuffix(" %")
        sp_vade_fark.setValue(float((self._pending_taksit_ayari or {}).get("vade_farki", 0.0)))

        cmb_kanal = QtWidgets.QComboBox()
        cmb_kanal.addItem("Nakit Kasa", "KASA")
        cmb_kanal.addItem("Banka / Havale / POS", "BANKA")

        form.addWidget(QtWidgets.QLabel("Taksit Sayısı:"), 1, 0)
        form.addWidget(sp_taksit, 1, 1)
        form.addWidget(QtWidgets.QLabel("Peşinat (₺):"), 1, 2)
        form.addWidget(sp_pesinat, 1, 3)
        form.addWidget(QtWidgets.QLabel("İlk Vade:"), 2, 0)
        form.addWidget(dt_ilk, 2, 1)
        form.addWidget(QtWidgets.QLabel("Periyot:"), 2, 2)
        form.addWidget(cmb_periyot, 2, 3)
        form.addWidget(QtWidgets.QLabel("Vade Farkı (%):"), 3, 0)
        form.addWidget(sp_vade_fark, 3, 1)
        form.addWidget(QtWidgets.QLabel("Tahsilat Kanalı:"), 3, 2)
        form.addWidget(cmb_kanal, 3, 3)
        vl.addLayout(form)

        tbl_prev = QtWidgets.QTableWidget(0, 4)
        tbl_prev.setHorizontalHeaderLabels(["Taksit No", "Vade Tarihi", "Tutar (₺)", "Açıklama"])
        tbl_prev.verticalHeader().setVisible(False)
        tbl_prev.horizontalHeader().setSectionResizeMode(QtWidgets.QHeaderView.Stretch)
        vl.addWidget(tbl_prev, 1)

        def _recalc_preview() -> None:
            t_say = sp_taksit.value()
            pes = sp_pesinat.value()
            vf = sp_vade_fark.value()
            per = int(cmb_periyot.currentData() or 30)
            kalan = max(0.0, round((genel_toplam - pes) * (1.0 + vf / 100.0), 2))
            rows_p: list[tuple[str, str, str, str]] = []
            if pes > 0:
                rows_p.append(("0 (Peşinat)", QtCore.QDate.currentDate().toString("yyyy-MM-dd"), fmt_money(pes), "Peşinat"))
            taban = round(kalan / t_say, 2) if t_say > 0 else 0.0
            biriken = 0.0
            for i in range(1, t_say + 1):
                t_i = taban if i < t_say else round(kalan - biriken, 2)
                if i < t_say:
                    biriken = round(biriken + t_i, 2)
                vd = dt_ilk.date().addDays((i - 1) * per).toString("yyyy-MM-dd")
                rows_p.append((f"{i}/{t_say}", vd, fmt_money(t_i), "Taksit"))
            tbl_prev.setRowCount(len(rows_p))
            for idx, (c0, c1, c2, c3) in enumerate(rows_p):
                tbl_prev.setItem(idx, 0, QtWidgets.QTableWidgetItem(c0))
                tbl_prev.setItem(idx, 1, QtWidgets.QTableWidgetItem(c1))
                tbl_prev.setItem(idx, 2, QtWidgets.QTableWidgetItem(c2))
                tbl_prev.setItem(idx, 3, QtWidgets.QTableWidgetItem(c3))

        sp_taksit.valueChanged.connect(_recalc_preview)
        sp_pesinat.valueChanged.connect(_recalc_preview)
        sp_vade_fark.valueChanged.connect(_recalc_preview)
        dt_ilk.dateChanged.connect(_recalc_preview)
        cmb_periyot.currentIndexChanged.connect(_recalc_preview)
        _recalc_preview()

        btns = QtWidgets.QHBoxLayout()
        btns.addStretch(1)
        btn_ok = QtWidgets.QPushButton("Planı Onayla")
        btn_ok.setObjectName("SuccessBtn")
        btn_cancel = QtWidgets.QPushButton("İptal")
        btn_ok.clicked.connect(dlg.accept)
        btn_cancel.clicked.connect(dlg.reject)
        btns.addWidget(btn_ok)
        btns.addWidget(btn_cancel)
        vl.addLayout(btns)

        if dlg.exec_() == QtWidgets.QDialog.Accepted:
            self._pending_taksit_ayari = {
                "taksit_sayisi": sp_taksit.value(),
                "pesinat": sp_pesinat.value(),
                "ilk_vade": dt_ilk.date().toString("yyyy-MM-dd"),
                "periyot_gun": int(cmb_periyot.currentData() or 30),
                "vade_farki": sp_vade_fark.value(),
                "odeme_kanali": str(cmb_kanal.currentData() or "KASA"),
            }

    def _build_taksit_takip_tab(self) -> None:
        page = QtWidgets.QWidget()
        vl = QtWidgets.QVBoxLayout(page)
        vl.setContentsMargins(8, 8, 8, 8)
        vl.setSpacing(8)

        # KPI Şeridi
        kpi_row = QtWidgets.QHBoxLayout()
        def _mk_kpi(baslik: str, renk: str) -> tuple[QtWidgets.QFrame, QtWidgets.QLabel]:
            f = QtWidgets.QFrame()
            f.setStyleSheet(f"QFrame {{ background: #FFFFFF; border: 1px solid #CBD5E1; border-left: 4px solid {renk}; border-radius: 4px; }}")
            fl = QtWidgets.QVBoxLayout(f)
            fl.setContentsMargins(10, 6, 10, 6)
            t = QtWidgets.QLabel(baslik)
            t.setStyleSheet("font-size: 10px; font-weight: bold; color: #475569; border: none;")
            v = QtWidgets.QLabel("₺ 0,00")
            v.setStyleSheet(f"font-size: 14px; font-weight: bold; color: {renk}; border: none;")
            fl.addWidget(t)
            fl.addWidget(v)
            return f, v

        f1, self.lbl_taksit_toplam = _mk_kpi("TOPLAM TAKSİT PLANI", "#1E40AF")
        f2, self.lbl_taksit_odenen = _mk_kpi("TAHSİL EDİLEN / ÖDENEN", "#2E7D32")
        f3, self.lbl_taksit_kalan = _mk_kpi("KALAN TAKSİT BAKİYESİ", "#0277BD")
        f4, self.lbl_taksit_geciken = _mk_kpi("VADESİ GEÇEN TAKSİTLER", "#C62828")
        for f in (f1, f2, f3, f4):
            kpi_row.addWidget(f)
        vl.addLayout(kpi_row)

        # Filtre ve İşlem Çubuğu
        flt = QtWidgets.QHBoxLayout()
        self.txt_taksit_ara = QtWidgets.QLineEdit()
        self.txt_taksit_ara.setPlaceholderText("Fatura no, cari kodu veya ünvan ile ara...")
        self.txt_taksit_ara.textChanged.connect(self.refresh_taksit_takip)
        flt.addWidget(self.txt_taksit_ara, 1)

        self.cmb_taksit_durum = QtWidgets.QComboBox()
        self.cmb_taksit_durum.addItem("Tümü", "TUMU")
        self.cmb_taksit_durum.addItem("Bekleyenler", "BEKLEYENLER")
        self.cmb_taksit_durum.addItem("Vadesi Geçenler", "GECIKENLER")
        self.cmb_taksit_durum.addItem("Ödenenler", "ODENENLER")
        self.cmb_taksit_durum.currentIndexChanged.connect(self.refresh_taksit_takip)
        flt.addWidget(self.cmb_taksit_durum)

        btn_tahsil = QtWidgets.QPushButton("💰 Taksit Tahsil Et / Öde")
        btn_tahsil.setObjectName("SuccessBtn")
        btn_tahsil.clicked.connect(self.tahsil_et_secili_taksit)
        flt.addWidget(btn_tahsil)

        btn_yenile = QtWidgets.QPushButton("Yenile")
        btn_yenile.clicked.connect(self.refresh_taksit_takip)
        flt.addWidget(btn_yenile)
        vl.addLayout(flt)

        self.tbl_taksitler = QtWidgets.QTableWidget(0, 9)
        self.tbl_taksitler.setHorizontalHeaderLabels([
            "ID", "Fatura No", "Cari Ünvanı", "Taksit", "Vade Tarihi",
            "Tutar (₺)", "Ödenen (₺)", "Kalan (₺)", "Durum"
        ])
        self.tbl_taksitler.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_taksitler.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_taksitler.setAlternatingRowColors(True)
        self.tbl_taksitler.verticalHeader().setVisible(False)
        self.tbl_taksitler.horizontalHeader().setSectionResizeMode(2, QtWidgets.QHeaderView.Stretch)
        self.tbl_taksitler.setColumnWidth(0, 42)
        vl.addWidget(self.tbl_taksitler, 1)

        self.tabs.addTab(page, "💳 Taksit & Vade Takibi")

    def refresh_taksit_takip(self) -> None:
        if not hasattr(self, "tbl_taksitler"):
            return
        ozet = self.repo.get_taksit_ozet(self.firma_id)
        self.lbl_taksit_toplam.setText(f"₺ {fmt_money(ozet['toplam'])}")
        self.lbl_taksit_odenen.setText(f"₺ {fmt_money(ozet['odenen'])}")
        self.lbl_taksit_kalan.setText(f"₺ {fmt_money(ozet['kalan'])}")
        self.lbl_taksit_geciken.setText(f"₺ {fmt_money(ozet['geciken'])}")

        durum = str(self.cmb_taksit_durum.currentData() or "TUMU")
        q = self.txt_taksit_ara.text().strip()
        rows = self.repo.list_fatura_taksitler(self.firma_id, durum_filtre=durum, search=q)
        self.tbl_taksitler.setRowCount(len(rows))
        for i, r in enumerate(rows):
            dur = r["efektif_durum"]
            t_lbl = "Peşinat" if int(r["taksit_no"]) == 0 else f"{r['taksit_no']}. Taksit"
            vals = [
                str(r["id"]),
                str(r["fatura_no"]),
                str(r["cari_unvan"]),
                t_lbl,
                str(r["vade_tarihi"]),
                fmt_money(float(r["tutar"])),
                fmt_money(float(r["odenen_tutar"])),
                fmt_money(float(r["kalan_tutar"])),
                dur,
            ]
            for c_idx, val in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(val)
                if c_idx in (5, 6, 7):
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                if c_idx == 8:
                    if dur == "ODENDI":
                        it.setForeground(QtGui.QColor("#1B5E20"))
                    elif dur == "GECIKTI":
                        it.setForeground(QtGui.QColor("#C62828"))
                    else:
                        it.setForeground(QtGui.QColor("#B45309"))
                self.tbl_taksitler.setItem(i, c_idx, it)

    def tahsil_et_secili_taksit(self) -> None:
        row_idx = self.tbl_taksitler.currentRow()
        if row_idx < 0:
            QtWidgets.QMessageBox.information(self, "Taksit Tahsilatı", "Lütfen listeden bir taksit satırı seçin.")
            return
        taksit_id = int(self.tbl_taksitler.item(row_idx, 0).text())
        kalan_txt = self.tbl_taksitler.item(row_idx, 7).text().replace(".", "").replace(",", ".")
        kalan = float(kalan_txt or 0.0)
        if kalan <= 0.009:
            QtWidgets.QMessageBox.information(self, "Taksit Tahsilatı", "Seçili taksit tamamen ödenmiş durumdadır.")
            return

        dlg = QtWidgets.QDialog(self)
        dlg.setWindowTitle("Taksit Tahsilatı / Ödemesi")
        fl = QtWidgets.QFormLayout(dlg)
        sp_tutar = QtWidgets.QDoubleSpinBox()
        sp_tutar.setRange(0.01, kalan)
        sp_tutar.setDecimals(2)
        sp_tutar.setValue(kalan)
        dt_odm = QtWidgets.QDateEdit(QtCore.QDate.currentDate())
        dt_odm.setCalendarPopup(True)
        dt_odm.setDisplayFormat("yyyy-MM-dd")
        cmb_k = QtWidgets.QComboBox()
        cmb_k.addItem("Nakit Kasa (100)", "KASA")
        cmb_k.addItem("Banka Hesabı (102)", "BANKA")
        fl.addRow("Tahsilat Tutarı (₺):", sp_tutar)
        fl.addRow("Ödeme Tarihi:", dt_odm)
        fl.addRow("Ödeme Kanalı:", cmb_k)
        bb = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel)
        bb.accepted.connect(dlg.accept)
        bb.rejected.connect(dlg.reject)
        fl.addRow(bb)
        if dlg.exec_() == QtWidgets.QDialog.Accepted:
            self.repo.tahsil_et_taksit(
                firma_id=self.firma_id,
                taksit_id=taksit_id,
                odeme_tutari=sp_tutar.value(),
                odeme_tarihi=dt_odm.date().toString("yyyy-MM-dd"),
                odeme_kanali=str(cmb_k.currentData() or "KASA"),
            )
            self.refresh_taksit_takip()
            self.veri_degisti.emit()


# ----------------------------------------------------------------------
# İRSALİYE VE SİPARİŞ MODÜLÜ
# ----------------------------------------------------------------------
class IrsaliyeSiparisWidget(QtWidgets.QWidget):
    """Sipariş ve İrsaliye oluşturma (çoklu kalem) + Tek Tuşla Faturalaştırma modülü."""

    veri_degisti = QtCore.pyqtSignal()

    COL_STOK_KODU = 0
    COL_STOK_ADI = 1
    COL_MIKTAR = 2
    COL_BIRIM = 3
    COL_FIYAT = 4
    COL_KDV_ORAN = 5
    COL_MATRAH = 6
    COL_KDV_TUTAR = 7
    COL_TOPLAM = 8

    def __init__(
        self, repo: Repository, firma_id: int, close_cb, parent: QtWidgets.QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.close_cb = close_cb
        self._updating_cells = False
        self._editing_belge_id: int | None = None
        self._view_mode: str = "NEW"  # "NEW", "INSPECT", "EDIT"

        vbox = QtWidgets.QVBoxLayout(self)
        vbox.setContentsMargins(6, 6, 6, 4)
        vbox.setSpacing(6)

        from zirvepardus.ui.erp_adapter import get_active_erp_profile
        from zirvepardus.ui.zirve_classic_theme import (
            ZIRVE_CLASSIC_PAGE_CSS,
            zirve_metal_btn,
        )

        self._is_zirve_classic = get_active_erp_profile(parent) == "KLASIK"
        if self._is_zirve_classic:
            self.setStyleSheet(ZIRVE_CLASSIC_PAGE_CSS)

        # Üst Zirve Araç Çubuğu
        tbar_frame = QtWidgets.QFrame()
        if not self._is_zirve_classic:
            tbar_frame.setStyleSheet(
                "QFrame { background: #F0F6FC; border: 1px solid #B6D0E8; border-radius: 3px; }"
            )
        tbar = QtWidgets.QHBoxLayout(tbar_frame)
        tbar.setContentsMargins(4, 4, 4, 4)
        tbar.setSpacing(5)

        if self._is_zirve_classic:
            self.btn_kaydet = zirve_metal_btn("Kaydet (F2)", min_h=24, primary_blue=True)
            self.btn_satir_ekle = zirve_metal_btn("Satır Ekle (F3)", min_h=24)
            self.btn_raporlar = zirve_metal_btn("Raporlar (F5)", min_h=24)
            self.btn_stok_rehber = zirve_metal_btn("Stok Rehberi (F1)", min_h=24)
            self.btn_satir_sil = zirve_metal_btn("Satır Sil (Ctrl+Del)", min_h=24)
            btn_yeni_belge = zirve_metal_btn("Yeni İrsaliye", min_h=24, primary_blue=True)
            self.btn_ir_seri = zirve_metal_btn("Seri No (Shift+S)", min_h=24)
            btn_kapat_z = zirve_metal_btn("Kapat (Esc)", text_color="#8B0000", min_h=24)
            btn_kapat_z.clicked.connect(self.close_cb)
        else:
            self.btn_kaydet = QtWidgets.QPushButton("💾 [F2] Belgeyi Kaydet")
            self.btn_kaydet.setObjectName("PrimaryBtn")
            self.btn_satir_ekle = QtWidgets.QPushButton("➕ [F3] Satır Ekle")
            self.btn_satir_ekle.setObjectName("SuccessBtn")
            self.btn_raporlar = QtWidgets.QPushButton("📊 Raporlar")
            self.btn_stok_rehber = QtWidgets.QPushButton("🔍 [F1] Stok Rehberi")
            self.btn_satir_sil = QtWidgets.QPushButton("🗑 Satır Sil [Ctrl+Delete]")
            self.btn_satir_sil.setObjectName("DangerBtn")
            btn_yeni_belge = QtWidgets.QPushButton("📄 Yeni Belge")
            self.btn_ir_seri = QtWidgets.QPushButton("🔢 [Shift+S] Seri No")
            btn_kapat_z = None

        self.btn_kaydet.clicked.connect(self.save_belge)
        tbar.addWidget(self.btn_kaydet)
        self.btn_satir_ekle.clicked.connect(self.add_empty_row)
        tbar.addWidget(self.btn_satir_ekle)
        if self._is_zirve_classic:
            self.btn_raporlar.clicked.connect(self.open_irsaliye_rapor_dialog)
        else:
            self.btn_raporlar.clicked.connect(
                lambda: __import__("zirvepardus.ui.raporlar", fromlist=["ModulRaporlarDialog"]).ModulRaporlarDialog(self.repo, self.firma_id, "irsaliye", self).exec_()
            )
        tbar.addWidget(self.btn_raporlar)
        self.btn_stok_rehber.clicked.connect(self.open_stok_rehberi)
        tbar.addWidget(self.btn_stok_rehber)
        self.btn_satir_sil.clicked.connect(self.remove_selected_row)
        tbar.addWidget(self.btn_satir_sil)
        self.btn_yeni_belge = btn_yeni_belge
        if self._is_zirve_classic:
            belge_menu = QtWidgets.QMenu(btn_yeni_belge)
            belge_menu.addAction("Satış İrsaliyesi (Ctrl+F1)", lambda: self.start_yeni_belge("IRSALIYE_SATIS"))
            belge_menu.addAction("Satış İade İrsaliyesi (Ctrl+F2)", lambda: self.start_yeni_belge("IRSALIYE_ALIS"))
            belge_menu.addAction("Alış İrsaliyesi (Ctrl+F3)", lambda: self.start_yeni_belge("IRSALIYE_ALIS"))
            belge_menu.addAction("Alış İade İrsaliyesi (Ctrl+F4)", lambda: self.start_yeni_belge("IRSALIYE_SATIS"))
            belge_menu.addSeparator()
            belge_menu.addAction("Konsinye Çıkış İrsaliyesi (Ctrl+F5)", lambda: self.start_yeni_belge("IRSALIYE_SATIS"))
            belge_menu.addAction("Konsinye Giriş İrsaliyesi (Ctrl+F7)", lambda: self.start_yeni_belge("IRSALIYE_ALIS"))
            belge_menu.addSeparator()
            belge_menu.addAction("Depo Sayım Fazlası (Ctrl+F9)", lambda: self.start_yeni_belge("IRSALIYE_ALIS"))
            belge_menu.addAction("Depo Sayım Eksiği (Shift+F1)", lambda: self.start_yeni_belge("IRSALIYE_SATIS"))
            belge_menu.addAction("Depo Transfer Fişi (Shift+F2)", lambda: self.start_yeni_belge("IRSALIYE_SATIS"))
            belge_menu.addAction("Üretimden Giriş Fişi (Shift+F3)", lambda: self.start_yeni_belge("IRSALIYE_ALIS"))
            belge_menu.addAction("Üretime Sevk Fişi (Shift+F4)", lambda: self.start_yeni_belge("IRSALIYE_SATIS"))
            belge_menu.addAction("Fire Fişi (Shift+F5)", lambda: self.start_yeni_belge("IRSALIYE_SATIS"))
            belge_menu.addAction("Sarf Fişi (Shift+F6)", lambda: self.start_yeni_belge("IRSALIYE_SATIS"))
            belge_menu.addAction("Açılış Fişi (Shift+F7)", lambda: self.start_yeni_belge("IRSALIYE_ALIS"))
            belge_menu.addAction("Stok (Depo) Sayım Fişleri (Shift+F8)", lambda: self.start_yeni_belge("IRSALIYE_ALIS"))
            belge_menu.addSeparator()
            belge_menu.addAction("Alınan Müşteri Siparişi", lambda: self.start_yeni_belge("SIPARIS_ALINAN"))
            belge_menu.addAction("Verilen Tedarikçi Siparişi", lambda: self.start_yeni_belge("SIPARIS_VERILEN"))
            belge_menu.addAction("Toplu Sipariş Oluşturma", self.open_toplu_siparis_dialog)
            belge_menu.addAction("Sipariş Raporları", self.open_siparis_rapor_dialog)
            btn_yeni_belge.setMenu(belge_menu)
        else:
            btn_yeni_belge.clicked.connect(self.reset_form)
        tbar.addWidget(btn_yeni_belge)
        self.btn_ir_seri.setToolTip("Açılış Fişi / Sevk için Seri Numarası Bilgileri Girişi")
        self.btn_ir_seri.clicked.connect(self.open_irsaliye_seri_no)
        tbar.addWidget(self.btn_ir_seri)
        if btn_kapat_z is not None:
            tbar.addWidget(btn_kapat_z)

        tbar.addStretch(1)
        vbox.addWidget(tbar_frame)

        # İnceleme / Değiştirme Modu Bilgi Çubuğu
        self.mode_banner = QtWidgets.QFrame()
        self.mode_banner.setVisible(False)
        mb_lay = QtWidgets.QHBoxLayout(self.mode_banner)
        mb_lay.setContentsMargins(10, 4, 10, 4)
        mb_lay.setSpacing(8)
        self.lbl_mode_banner = QtWidgets.QLabel("")
        self.lbl_mode_banner.setStyleSheet("font-weight: bold; border: none;")
        mb_lay.addWidget(self.lbl_mode_banner, 1)

        self.btn_switch_edit = QtWidgets.QPushButton("✏️ Değiştir Moduna Geç")
        self.btn_switch_edit.setObjectName("PrimaryBtn")
        self.btn_switch_edit.clicked.connect(lambda: self._set_belge_mode("EDIT"))
        mb_lay.addWidget(self.btn_switch_edit)

        self.btn_switch_inspect = QtWidgets.QPushButton("👁 İnceleme Moduna Dön")
        self.btn_switch_inspect.clicked.connect(lambda: self._set_belge_mode("INSPECT"))
        mb_lay.addWidget(self.btn_switch_inspect)

        self.btn_cancel_mode = QtWidgets.QPushButton("🆕 Yeni Belge")
        self.btn_cancel_mode.clicked.connect(self.reset_form)
        mb_lay.addWidget(self.btn_cancel_mode)
        vbox.addWidget(self.mode_banner)

        # Üst Belge Bilgileri ve Hızlı Kalem Ekleme
        self.grp_ust = QtWidgets.QGroupBox("Yeni Sipariş / Sevk İrsaliyesi Üst Bilgileri [F2 Kaydet]")
        gl = QtWidgets.QGridLayout(self.grp_ust)
        gl.setContentsMargins(10, 12, 10, 8)
        gl.setSpacing(6)

        self.cmb_kat = QtWidgets.QComboBox()
        self.cmb_kat.addItem("Alınan Müşteri Siparişi", "SIPARIS_ALINAN")
        self.cmb_kat.addItem("Verilen Tedarikçi Siparişi", "SIPARIS_VERILEN")
        self.cmb_kat.addItem("Satış Sevk İrsaliyesi", "IRSALIYE_SATIS")
        self.cmb_kat.addItem("Alış Sevk İrsaliyesi", "IRSALIYE_ALIS")

        self.txt_no = QtWidgets.QLineEdit("IRS-2026-001")
        self.txt_no.setClearButtonEnabled(True)
        self.dt_tarih = QtWidgets.QDateEdit(QtCore.QDate.currentDate())
        self.dt_tarih.setCalendarPopup(True)
        self.dt_tarih.setDisplayFormat("yyyy-MM-dd")
        self.cmb_cari = QtWidgets.QComboBox()
        self.cmb_depo = QtWidgets.QComboBox()
        self.txt_ack = QtWidgets.QLineEdit()
        self.txt_ack.setPlaceholderText("Sevk adresi, plaka / şoför bilgisi veya sipariş notu...")
        self.txt_ack.setClearButtonEnabled(True)

        gl.addWidget(QtWidgets.QLabel("Belge Türü:"), 0, 0)
        gl.addWidget(self.cmb_kat, 0, 1)
        gl.addWidget(QtWidgets.QLabel("Belge No:"), 0, 2)
        gl.addWidget(self.txt_no, 0, 3)
        gl.addWidget(QtWidgets.QLabel("Tarih:"), 0, 4)
        gl.addWidget(self.dt_tarih, 0, 5)

        def _add_new_irs_cari_action() -> Any:
            from zirvepardus.ui.cari_stok import open_new_cari_quick_dialog
            new_c = open_new_cari_quick_dialog(self.repo, self.firma_id, parent=self)
            if new_c:
                self.refresh_all()
                return new_c["id"]
            return None

        def _add_new_irs_depo_action() -> Any:
            from zirvepardus.ui.cari_stok import ZirveDepoYonetimiDialog
            dlg = ZirveDepoYonetimiDialog(self.repo, self.firma_id, parent=self)
            dlg.new_depo()
            dlg.exec_()
            self.refresh_all()
            return getattr(dlg, "last_saved_depo_kod", None)

        def _add_new_irs_stok_action() -> Any:
            from zirvepardus.ui.cari_stok import StokKartDialog, CariStokModuleWidget
            bridge_stok = CariStokModuleWidget(self.repo, self.firma_id, parent=self)
            dlg = StokKartDialog(bridge_stok)
            sayi = len(self.repo.list_stoklar(self.firma_id)) + 1
            dlg.txt_kod.setText(f"STK-{sayi:03d}")
            dlg.set_mode("NEW")
            if dlg.exec_() == QtWidgets.QDialog.Accepted and bridge_stok.secili_stok_id:
                self.refresh_all()
                new_stk = self.repo.get_stok(bridge_stok.secili_stok_id)
                return new_stk
            return None

        gl.addWidget(QtWidgets.QLabel("Cari Hesap (*):"), 1, 0)
        gl.addWidget(
            attach_combo_picker(
                self.cmb_cari,
                "Cari Hesap Seçimi",
                ["Cari Kodu", "Cari Ünvanı", "Tür", "VKN / TCKN", "Bakiye"],
                lambda: [
                    (
                        c["id"],
                        [
                            c["kod"],
                            c["unvan"],
                            c["cari_tipi"],
                            c.get("vergi_no") or "",
                            f"{fmt_money(c['bakiye'])} {c['bakiye_yonu']}",
                        ],
                    )
                    for c in self.repo.list_cariler(self.firma_id)
                ],
                parent=self,
                on_add_new=_add_new_irs_cari_action,
                add_new_label="➕ Yeni Cari Kartı [F3]",
            ),
            1,
            1,
            1,
            2,
        )
        gl.addWidget(QtWidgets.QLabel("Depo:"), 1, 3)
        gl.addWidget(
            attach_combo_picker(
                self.cmb_depo,
                "Depo Seçimi",
                ["Depo"],
                parent=self,
                on_add_new=_add_new_irs_depo_action,
                add_new_label="➕ Yeni Depo Tanımla [F3]",
            ),
            1,
            4,
        )
        p_ack = QtWidgets.QHBoxLayout()
        p_ack.setContentsMargins(0, 0, 0, 0)
        p_ack.addWidget(QtWidgets.QLabel("Açıklama:"))
        p_ack.addWidget(self.txt_ack, 1)
        gl.addLayout(p_ack, 1, 5)

        # Hızlı Ürün Ekleme Satırı (birden fazla ürün eklemek için pratik bar)
        self.cmb_stok = QtWidgets.QComboBox()
        self.spn_mik = QtWidgets.QDoubleSpinBox()
        self.spn_mik.setRange(0.01, 999_999.0)
        self.spn_mik.setValue(1.0)
        self.spn_fiyat = QtWidgets.QDoubleSpinBox()
        self.spn_fiyat.setRange(0.0, 99_999_999.0)
        self.spn_fiyat.setDecimals(2)
        self.spn_fiyat.setGroupSeparatorShown(True)
        self.spn_fiyat.setSuffix(" ₺")
        self.btn_kaleme_ekle = QtWidgets.QPushButton("⬇ Listeye Ürün Ekle")
        self.btn_kaleme_ekle.setObjectName("PrimaryBtn")
        self.btn_kaleme_ekle.clicked.connect(self.add_selected_stok_to_grid)

        quick_bar = QtWidgets.QHBoxLayout()
        quick_bar.setContentsMargins(0, 2, 0, 0)
        quick_bar.setSpacing(6)
        quick_bar.addWidget(QtWidgets.QLabel("Hızlı Ürün Ekle:"))
        quick_bar.addWidget(
            attach_combo_picker(
                self.cmb_stok,
                "Stok Kartı Seçimi",
                ["Stok Kodu", "Malzeme / Hizmet Adı", "Mevcut Miktar", "Birim", "Satış Fiyatı"],
                lambda: [
                    (
                        s,
                        [
                            s["kod"],
                            s["ad"],
                            f"{float(s.get('mevcut_miktar', 0.0)):.2f}",
                            s.get("birim", "Adet"),
                            f"{fmt_money(s.get('satis_fiyati', 0.0))} ₺",
                        ],
                    )
                    for s in self.repo.list_stoklar(self.firma_id)
                ],
                parent=self,
                on_add_new=_add_new_irs_stok_action,
                add_new_label="➕ Yeni Stok Kartı [F3]",
            ),
            3,
        )
        quick_bar.addWidget(QtWidgets.QLabel("Miktar:"))
        quick_bar.addWidget(self.spn_mik)
        quick_bar.addWidget(QtWidgets.QLabel("Birim Fiyat:"))
        quick_bar.addWidget(self.spn_fiyat)
        quick_bar.addWidget(self.btn_kaleme_ekle)
        gl.addLayout(quick_bar, 2, 0, 1, 6)

        vbox.addWidget(self.grp_ust)

        # Dikey Splitter: Üstte Çoklu Kalem Tablosu, Altta Kayıtlı Sipariş/İrsaliye Listesi
        splitter = QtWidgets.QSplitter(QtCore.Qt.Vertical)

        # Üst Panel: Çoklu Ürün Kalemleri Tablosu + Toplam Şeridi
        kalem_w = QtWidgets.QWidget()
        kalem_l = QtWidgets.QVBoxLayout(kalem_w)
        kalem_l.setContentsMargins(0, 0, 0, 0)
        kalem_l.setSpacing(4)

        self.tbl_kalemler = QtWidgets.QTableWidget(0, 9)
        self.tbl_kalemler.setHorizontalHeaderLabels(
            [
                "Stok Kodu [F1]",
                "Mal / Hizmet Açıklaması",
                "Miktar",
                "Birim",
                "Birim Fiyat",
                "KDV %",
                "Matrah (Net)",
                "KDV Tutarı",
                "Satır Toplamı",
            ]
        )
        self.tbl_kalemler.setAlternatingRowColors(True)
        self.tbl_kalemler.verticalHeader().setDefaultSectionSize(26)
        self.tbl_kalemler.horizontalHeader().setSectionResizeMode(self.COL_STOK_ADI, QtWidgets.QHeaderView.Stretch)
        for col_idx, col_w in [(0, 115), (2, 80), (3, 75), (4, 105), (5, 70), (6, 110), (7, 100), (8, 115)]:
            self.tbl_kalemler.setColumnWidth(col_idx, col_w)
        self.tbl_kalemler.itemChanged.connect(self._on_kalem_item_changed)
        self.tbl_kalemler.cellDoubleClicked.connect(self._on_kalem_double_clicked)
        kalem_l.addWidget(self.tbl_kalemler, 1)

        # Kalem Toplamları Şeridi
        tot_bar = QtWidgets.QFrame()
        tot_bar.setStyleSheet(
            "QFrame { background: #F0F6FC; border: 1px solid #B6D0E8; border-radius: 3px; }"
        )
        tot_l = QtWidgets.QHBoxLayout(tot_bar)
        tot_l.setContentsMargins(10, 4, 10, 4)
        self.lbl_kalem_ozet = QtWidgets.QLabel("0 Kalem | Ara Toplam: 0,00 TL | KDV: 0,00 TL | GENEL TOPLAM: 0,00 TL")
        self.lbl_kalem_ozet.setStyleSheet("font-weight: bold; color: #1E3A8A; font-size: 11.5px; border: none;")
        tot_l.addWidget(self.lbl_kalem_ozet)
        tot_l.addStretch(1)
        kalem_l.addWidget(tot_bar)
        splitter.addWidget(kalem_w)

        # Alt Panel: Kayıtlı Sipariş ve İrsaliyeler
        list_w = QtWidgets.QWidget()
        list_l = QtWidgets.QVBoxLayout(list_w)
        list_l.setContentsMargins(0, 4, 0, 0)
        list_l.setSpacing(4)

        bar = QtWidgets.QHBoxLayout()
        lbl_lst = QtWidgets.QLabel("📋 Kayıtlı Sipariş ve İrsaliyeler (İncelemek için çift tıklayın veya F4):")
        lbl_lst.setStyleSheet("font-weight: bold; color: #1E3A8A;")
        bar.addWidget(lbl_lst)
        bar.addStretch(1)

        btn_incele = QtWidgets.QPushButton("👁 İncele [F4]")
        btn_incele.clicked.connect(self.inspect_selected_belge)
        bar.addWidget(btn_incele)

        btn_degistir = QtWidgets.QPushButton("✏️ Değiştir")
        btn_degistir.setObjectName("PrimaryBtn")
        btn_degistir.clicked.connect(self.edit_selected_belge)
        bar.addWidget(btn_degistir)

        btn_belge_sil = QtWidgets.QPushButton("🗑 Sil")
        btn_belge_sil.setObjectName("DangerBtn")
        btn_belge_sil.clicked.connect(self.delete_selected_belge)
        bar.addWidget(btn_belge_sil)

        btn_faturala = QtWidgets.QPushButton("🧾 Seçili Sipariş / İrsaliyeyi Tek Tuşla Faturalaştır")
        btn_faturala.setObjectName("SuccessBtn")
        btn_faturala.clicked.connect(self.convert_to_invoice)
        bar.addWidget(btn_faturala)
        btn_sip_rapor = QtWidgets.QPushButton("📊 Sipariş Raporları (F5)")
        btn_sip_rapor.setObjectName("PrimaryBtn")
        btn_sip_rapor.clicked.connect(self.open_siparis_raporlari)
        bar.addWidget(btn_sip_rapor)
        list_l.addLayout(bar)

        self.table = QtWidgets.QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(
            ["Tarih", "Belge No", "Kategori", "Cari Ünvanı", "Açıklama", "Genel Toplam", "Durum"]
        )
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(3, QtWidgets.QHeaderView.Stretch)
        self.table.setContextMenuPolicy(QtCore.Qt.ContextMenuPolicy.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self._on_table_context_menu)
        self.table.doubleClicked.connect(lambda *_: self.inspect_selected_belge())
        list_l.addWidget(self.table, 1)
        splitter.addWidget(list_w)

        splitter.setSizes([260, 220])
        vbox.addWidget(splitter, 1)

        vbox.addWidget(
            FunctionKeyBar(
                self,
                [
                    ("F1", "Stok Rehberi", self.open_stok_rehberi),
                    ("F2", "Belgeyi Kaydet", self.save_belge),
                    ("F3", "Satır Ekle", self.add_empty_row),
                    ("F4", "İncele", self.inspect_selected_belge),
                    ("F5", "Yenile", self.refresh_all),
                    ("Esc", "Modülü Kapat", self.close_cb),
                ],
            )
        )

        # Klavye kısayolları
        QtWidgets.QShortcut(QtGui.QKeySequence("F1"), self, activated=self.open_stok_rehberi)
        QtWidgets.QShortcut(QtGui.QKeySequence("F3"), self, activated=self.add_empty_row)
        QtWidgets.QShortcut(QtGui.QKeySequence("F4"), self, activated=self.inspect_selected_belge)
        QtWidgets.QShortcut(QtGui.QKeySequence("Ctrl+Delete"), self, activated=self.remove_selected_row)
        QtWidgets.QShortcut(QtGui.QKeySequence("Shift+S"), self, activated=self.open_irsaliye_seri_no)

        from zirvepardus.ui.erp_adapter import attach_erp_strip
        attach_erp_strip(
            self,
            vbox,
            "irsaliye",
            on_new=self.add_empty_row,
            on_save=self.save_belge,
            on_guide=self.open_stok_rehberi,
            f9_actions=[
                ("Belgeyi Kaydet", self.save_belge),
                ("Seçili Belgeyi İncele", self.inspect_selected_belge),
                ("İrsaliye Seri No", self.open_irsaliye_seri_no),
            ],
            show_evrak_seri=True,
        )

        self.cmb_stok.currentIndexChanged.connect(self._on_stok_changed)
        self.refresh_all()
        self.add_empty_row()

    def open_siparis_raporlari(self) -> None:
        from zirvepardus.ui.zirve_finansman_dialogs import ZirveSiparisRaporDialog

        ZirveSiparisRaporDialog(self.repo, self.firma_id, parent=self).exec_()

    def _on_stok_changed(self) -> None:
        s = self.cmb_stok.currentData()
        if s:
            self.spn_fiyat.setValue(float(s["satis_fiyati"]))

    def add_empty_row(self) -> int:
        self._updating_cells = True
        try:
            r = self.tbl_kalemler.rowCount()
            self.tbl_kalemler.insertRow(r)
            defaults = ["", "", "1.00", "Adet", "0.00", "20", "0.00", "0.00", "0.00"]
            for c, val in enumerate(defaults):
                it = QtWidgets.QTableWidgetItem(val)
                if c in (
                    self.COL_MIKTAR,
                    self.COL_FIYAT,
                    self.COL_KDV_ORAN,
                    self.COL_MATRAH,
                    self.COL_KDV_TUTAR,
                    self.COL_TOPLAM,
                ):
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                if c in (self.COL_MATRAH, self.COL_KDV_TUTAR, self.COL_TOPLAM):
                    it.setFlags(it.flags() & ~QtCore.Qt.ItemIsEditable)
                    it.setBackground(QtGui.QColor("#FFFCE6"))
                self.tbl_kalemler.setItem(r, c, it)
            self.tbl_kalemler.setCurrentCell(r, self.COL_STOK_KODU)
            return r
        finally:
            self._updating_cells = False

    def add_selected_stok_to_grid(self) -> None:
        s = self.cmb_stok.currentData()
        if not s:
            return
        mik = self.spn_mik.value()
        fiy = self.spn_fiyat.value()
        # Eğer tek boş satır varsa üzerine yaz, değilse yeni satır aç
        target_row = -1
        for r in range(self.tbl_kalemler.rowCount()):
            it_kod = self.tbl_kalemler.item(r, self.COL_STOK_KODU)
            it_ad = self.tbl_kalemler.item(r, self.COL_STOK_ADI)
            if (not it_kod or not it_kod.text().strip()) and (not it_ad or not it_ad.text().strip()):
                target_row = r
                break
        if target_row < 0:
            target_row = self.add_empty_row()
        self._populate_row_from_stok(target_row, s, miktar=mik, birim_fiyat=fiy)
        self.spn_mik.setValue(1.0)

    def remove_selected_row(self) -> None:
        r = self.tbl_kalemler.currentRow()
        if r >= 0:
            self.tbl_kalemler.removeRow(r)
            if self.tbl_kalemler.rowCount() == 0:
                self.add_empty_row()
            self._recalculate_totals()

    def reset_form(self) -> None:
        self._editing_belge_id = None
        self._set_belge_mode("NEW")
        self.txt_no.setText("IRS-2026-001")
        self.dt_tarih.setDate(QtCore.QDate.currentDate())
        self.txt_ack.clear()
        self.tbl_kalemler.setRowCount(0)
        self.add_empty_row()
        self._recalculate_totals()

    def open_toplu_siparis_dialog(self) -> None:
        from zirvepardus.ui.zirve_finansman_dialogs import ZirveTopluSiparisDialog

        dlg = ZirveTopluSiparisDialog(self.repo, self.firma_id, parent=self)
        if dlg.exec_() == QtWidgets.QDialog.Accepted:
            self.refresh_all()
            self.veri_degisti.emit()

    def open_siparis_rapor_dialog(self) -> None:
        from zirvepardus.ui.zirve_finansman_dialogs import ZirveSiparisRaporDialog

        dlg = ZirveSiparisRaporDialog(self.repo, self.firma_id, parent=self)
        dlg.exec_()

    def start_yeni_belge(self, belge_kategorisi: str = "IRSALIYE_SATIS") -> None:
        self.reset_form()
        idx = self.cmb_kat.findData(belge_kategorisi)
        if idx >= 0:
            self.cmb_kat.setCurrentIndex(idx)

    def open_irsaliye_rapor_dialog(self) -> None:
        from zirvepardus.ui.zirve_finansman_dialogs import ZirveIrsaliyeRaporDialog

        dlg = ZirveIrsaliyeRaporDialog(self.repo, self.firma_id, parent=self)
        dlg.exec_()

    def _set_belge_mode(self, mode: str) -> None:
        self._view_mode = mode
        is_inspect = mode == "INSPECT"
        is_edit = mode == "EDIT"

        self.cmb_kat.setEnabled(not is_inspect)
        self.txt_no.setReadOnly(is_inspect)
        self.dt_tarih.setReadOnly(is_inspect)
        self.cmb_cari.setEnabled(not is_inspect)
        self.cmb_depo.setEnabled(not is_inspect)
        self.txt_ack.setReadOnly(is_inspect)
        self.cmb_stok.setEnabled(not is_inspect)
        self.spn_mik.setEnabled(not is_inspect)
        self.spn_fiyat.setEnabled(not is_inspect)

        self.tbl_kalemler.setEditTriggers(
            QtWidgets.QAbstractItemView.NoEditTriggers
            if is_inspect
            else QtWidgets.QAbstractItemView.DoubleClicked
            | QtWidgets.QAbstractItemView.EditKeyPressed
            | QtWidgets.QAbstractItemView.AnyKeyPressed
        )
        self.btn_kaydet.setEnabled(not is_inspect)
        self.btn_satir_ekle.setEnabled(not is_inspect)
        self.btn_stok_rehber.setEnabled(not is_inspect)
        self.btn_satir_sil.setEnabled(not is_inspect)
        self.btn_kaleme_ekle.setEnabled(not is_inspect)

        if mode == "NEW":
            self.mode_banner.setVisible(False)
            self.grp_ust.setTitle("Yeni Sipariş / Sevk İrsaliyesi Üst Bilgileri [F2 Kaydet]")
            self.btn_kaydet.setText("💾 [F2] Belgeyi Kaydet")
        elif is_inspect:
            self.mode_banner.setVisible(True)
            self.mode_banner.setStyleSheet(
                "QFrame { background: #E0F2FE; border: 1px solid #0284C7; border-radius: 3px; }"
            )
            self.lbl_mode_banner.setText(
                f"👁 İNCELEME MODU (Salt Okunur) — Belge No: {self.txt_no.text()} | Değişiklik için 'Değiştir Moduna Geç'e tıklayın."
            )
            self.lbl_mode_banner.setStyleSheet("font-weight: bold; color: #0369A1; border: none;")
            self.btn_switch_edit.setVisible(True)
            self.btn_switch_inspect.setVisible(False)
            self.grp_ust.setTitle("Sipariş / İrsaliye Üst Bilgileri [İNCELEME MODU - Salt Okunur]")
            self.btn_kaydet.setText("💾 [F2] Belgeyi Kaydet")
        elif is_edit:
            self.mode_banner.setVisible(True)
            self.mode_banner.setStyleSheet(
                "QFrame { background: #FEF3C7; border: 1px solid #D97706; border-radius: 3px; }"
            )
            self.lbl_mode_banner.setText(
                f"✏️ DEĞİŞTİRME MODU — Belge No: {self.txt_no.text()} | Düzenlemeyi tamamlayınca 'Değişiklikleri Kaydet [F2]'ye basın."
            )
            self.lbl_mode_banner.setStyleSheet("font-weight: bold; color: #92400E; border: none;")
            self.btn_switch_edit.setVisible(False)
            self.btn_switch_inspect.setVisible(True)
            self.grp_ust.setTitle("Sipariş / İrsaliye Üst Bilgileri [DEĞİŞTİRME MODU]")
            self.btn_kaydet.setText("💾 [F2] Değişiklikleri Kaydet")

    def _selected_belge_id(self) -> int | None:
        r = self.table.currentRow()
        if r < 0 or not self.table.item(r, 0):
            return None
        val = self.table.item(r, 0).data(QtCore.Qt.UserRole)
        return int(val) if val is not None else None

    def load_belge_by_id(self, belge_id: int, mode: str = "INSPECT") -> bool:
        detay = self.repo.get_irsaliye_siparis_detay(belge_id)
        if not detay:
            return False

        self._editing_belge_id = int(belge_id)
        self._set_belge_mode("EDIT")

        idx_kat = self.cmb_kat.findData(detay.get("belge_kategorisi"))
        if idx_kat >= 0:
            self.cmb_kat.setCurrentIndex(idx_kat)
        self.txt_no.setText(str(detay.get("belge_no") or ""))
        qd = QtCore.QDate.fromString(str(detay.get("tarih") or ""), "yyyy-MM-dd")
        if qd.isValid():
            self.dt_tarih.setDate(qd)

        cari_id = int(detay.get("cari_id") or 0)
        for i in range(self.cmb_cari.count()):
            if int(self.cmb_cari.itemData(i) or 0) == cari_id:
                self.cmb_cari.setCurrentIndex(i)
                break

        idx_depo = self.cmb_depo.findData(detay.get("depo_kodu") or "MERKEZ")
        if idx_depo >= 0:
            self.cmb_depo.setCurrentIndex(idx_depo)
        self.txt_ack.setText(str(detay.get("aciklama") or ""))

        self._updating_cells = True
        try:
            kalemler = detay.get("kalemler") or []
            self.tbl_kalemler.setRowCount(0)
            for k in kalemler:
                r = self.add_empty_row()
                self._updating_cells = True
                it_kod = self.tbl_kalemler.item(r, self.COL_STOK_KODU)
                it_ad = self.tbl_kalemler.item(r, self.COL_STOK_ADI)
                it_mik = self.tbl_kalemler.item(r, self.COL_MIKTAR)
                it_bir = self.tbl_kalemler.item(r, self.COL_BIRIM)
                it_fiy = self.tbl_kalemler.item(r, self.COL_FIYAT)
                it_kdv = self.tbl_kalemler.item(r, self.COL_KDV_ORAN)
                if it_kod:
                    it_kod.setText(str(k.get("stok_kodu") or ""))
                    if k.get("stok_id") is not None:
                        it_kod.setData(QtCore.Qt.UserRole, int(k["stok_id"]))
                if it_ad:
                    it_ad.setText(str(k.get("stok_adi") or ""))
                if it_mik:
                    it_mik.setText(f"{float(k.get('miktar') or 0.0):.2f}")
                if it_bir:
                    it_bir.setText(str(k.get("birim") or "Adet"))
                if it_fiy:
                    it_fiy.setText(f"{float(k.get('birim_fiyat') or 0.0):.2f}")
                if it_kdv:
                    it_kdv.setText(f"{float(k.get('kdv_orani') or 20.0):.0f}")
                self._calculate_row(r)
            if not kalemler:
                self.add_empty_row()
        finally:
            self._updating_cells = False
        self._recalculate_totals()
        self._set_belge_mode(mode)
        return True

    def inspect_selected_belge(self) -> None:
        bid = self._selected_belge_id()
        if bid is None:
            QtWidgets.QMessageBox.information(self, "Seçim Yok", "İncelemek için listeden bir sipariş / irsaliye seçin.")
            return
        self.load_belge_by_id(bid, mode="INSPECT")

    def edit_selected_belge(self) -> None:
        bid = self._selected_belge_id()
        if bid is None:
            QtWidgets.QMessageBox.information(self, "Seçim Yok", "Değiştirmek için listeden bir sipariş / irsaliye seçin.")
            return
        self.load_belge_by_id(bid, mode="EDIT")

    def delete_selected_belge(self) -> None:
        bid = self._selected_belge_id()
        if bid is None:
            QtWidgets.QMessageBox.information(self, "Seçim Yok", "Silmek için listeden bir sipariş / irsaliye seçin.")
            return
        r = self.table.currentRow()
        belge_no = self.table.item(r, 1).text() if self.table.item(r, 1) else str(bid)
        if (
            QtWidgets.QMessageBox.question(
                self,
                "Belge Sil",
                f"'{belge_no}' numaralı sipariş / irsaliye kaydını silmek istediğinize emin misiniz?",
            )
            != QtWidgets.QMessageBox.Yes
        ):
            return
        try:
            self.repo.delete_irsaliye_siparis(bid)
            if self._editing_belge_id == bid:
                self.reset_form()
            self.refresh_all()
            self.veri_degisti.emit()
        except Exception as exc:
            QtWidgets.QMessageBox.warning(self, "Silme Hatası", str(exc))

    def open_stok_rehberi(self) -> None:
        dlg = StokSecimDialog(self.repo, self.firma_id, parent=self)
        if dlg.exec_() == QtWidgets.QDialog.Accepted and dlg.secilen_stok:
            r = self.tbl_kalemler.currentRow()
            if r < 0:
                r = self.add_empty_row()
            self._populate_row_from_stok(r, dlg.secilen_stok)

    def _on_kalem_double_clicked(self, row: int, col: int) -> None:
        if col in (self.COL_STOK_KODU, self.COL_STOK_ADI):
            self.tbl_kalemler.setCurrentCell(row, col)
            self.open_stok_rehberi()

    def _populate_row_from_stok(
        self, row: int, s: dict[str, Any], miktar: float | None = None, birim_fiyat: float | None = None
    ) -> None:
        self._updating_cells = True
        try:
            it_kod = self.tbl_kalemler.item(row, self.COL_STOK_KODU)
            it_ad = self.tbl_kalemler.item(row, self.COL_STOK_ADI)
            it_mik = self.tbl_kalemler.item(row, self.COL_MIKTAR)
            it_bir = self.tbl_kalemler.item(row, self.COL_BIRIM)
            it_fiy = self.tbl_kalemler.item(row, self.COL_FIYAT)
            it_kdv = self.tbl_kalemler.item(row, self.COL_KDV_ORAN)

            if it_kod:
                it_kod.setText(str(s["kod"]))
                it_kod.setData(QtCore.Qt.UserRole, int(s["id"]))
            if it_ad:
                it_ad.setText(str(s["ad"]))
            if it_mik and miktar is not None:
                it_mik.setText(f"{float(miktar):.2f}")
            if it_bir:
                it_bir.setText(str(s.get("birim", "Adet")))
            if it_fiy:
                fiyat_val = float(birim_fiyat) if birim_fiyat is not None else float(s.get("satis_fiyati", 0.0))
                it_fiy.setText(f"{fiyat_val:.2f}")
            if it_kdv:
                it_kdv.setText(f"{float(s.get('kdv_orani', 20.0)):.0f}")
        finally:
            self._updating_cells = False
        self._calculate_row(row)

    def _on_kalem_item_changed(self, item: QtWidgets.QTableWidgetItem) -> None:
        if self._updating_cells:
            return
        if item.column() in (self.COL_MIKTAR, self.COL_FIYAT, self.COL_KDV_ORAN):
            self._calculate_row(item.row())

    def _calculate_row(self, row: int) -> None:
        self._updating_cells = True
        try:
            mik = _parse_float(self.tbl_kalemler.item(row, self.COL_MIKTAR).text() if self.tbl_kalemler.item(row, self.COL_MIKTAR) else "1", 1.0)
            fiy = _parse_float(self.tbl_kalemler.item(row, self.COL_FIYAT).text() if self.tbl_kalemler.item(row, self.COL_FIYAT) else "0", 0.0)
            kdv_o = _parse_float(self.tbl_kalemler.item(row, self.COL_KDV_ORAN).text() if self.tbl_kalemler.item(row, self.COL_KDV_ORAN) else "20", 20.0)
            matrah = round(mik * fiy, 2)
            kdv_t = round(matrah * kdv_o / 100.0, 2)
            toplam = round(matrah + kdv_t, 2)
            if self.tbl_kalemler.item(row, self.COL_MATRAH):
                self.tbl_kalemler.item(row, self.COL_MATRAH).setText(fmt_money(matrah))
            if self.tbl_kalemler.item(row, self.COL_KDV_TUTAR):
                self.tbl_kalemler.item(row, self.COL_KDV_TUTAR).setText(fmt_money(kdv_t))
            if self.tbl_kalemler.item(row, self.COL_TOPLAM):
                self.tbl_kalemler.item(row, self.COL_TOPLAM).setText(fmt_money(toplam))
        finally:
            self._updating_cells = False
        self._recalculate_totals()

    def _recalculate_totals(self) -> None:
        kalem_say = 0
        ara = 0.0
        kdv = 0.0
        for r in range(self.tbl_kalemler.rowCount()):
            it_ad = self.tbl_kalemler.item(r, self.COL_STOK_ADI)
            it_kod = self.tbl_kalemler.item(r, self.COL_STOK_KODU)
            if not (it_ad and it_ad.text().strip()) and not (it_kod and it_kod.text().strip()):
                continue
            kalem_say += 1
            mik = _parse_float(self.tbl_kalemler.item(r, self.COL_MIKTAR).text() if self.tbl_kalemler.item(r, self.COL_MIKTAR) else "1", 1.0)
            fiy = _parse_float(self.tbl_kalemler.item(r, self.COL_FIYAT).text() if self.tbl_kalemler.item(r, self.COL_FIYAT) else "0", 0.0)
            kdv_o = _parse_float(self.tbl_kalemler.item(r, self.COL_KDV_ORAN).text() if self.tbl_kalemler.item(r, self.COL_KDV_ORAN) else "20", 20.0)
            m = round(mik * fiy, 2)
            kv = round(m * kdv_o / 100.0, 2)
            ara += m
            kdv += kv
        genel = round(ara + kdv, 2)
        self.lbl_kalem_ozet.setText(
            f"{kalem_say} Kalem | Ara Toplam: {fmt_money(ara)} TL | KDV: {fmt_money(kdv)} TL | GENEL TOPLAM: {fmt_money(genel)} TL"
        )

    def refresh_all(self) -> None:
        self.cmb_cari.clear()
        for c in self.repo.list_cariler(self.firma_id):
            self.cmb_cari.addItem(f"{c['kod']} - {c['unvan']}", c["id"])
        self.cmb_stok.clear()
        for s in self.repo.list_stoklar(self.firma_id):
            self.cmb_stok.addItem(f"{s['kod']} - {s['ad']}", s)

        if hasattr(self, "cmb_depo"):
            cur_d = self.cmb_depo.currentData() or "MERKEZ"
            self.cmb_depo.clear()
            for d in self.repo.list_depolar(self.firma_id):
                self.cmb_depo.addItem(f"{d['kod']} - {d['ad']}", d["kod"])
            idx_d = self.cmb_depo.findData(cur_d)
            if idx_d >= 0:
                self.cmb_depo.setCurrentIndex(idx_d)

        rows = self.repo.list_irsaliye_siparis(self.firma_id)
        self.table.setRowCount(len(rows))
        for i, r in enumerate(rows):
            vals = [
                r["tarih"],
                r["belge_no"],
                r["belge_kategorisi"],
                r["cari_unvan"],
                r["aciklama"],
                fmt_money(r["genel_toplam"]),
                r["durum"],
            ]
            for c_i, val in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(val)
                if c_i == 0:
                    it.setData(QtCore.Qt.UserRole, int(r["id"]))
                if c_i == 5:
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                self.table.setItem(i, c_i, it)

    def save_belge(self) -> None:
        if getattr(self, "_view_mode", "NEW") == "INSPECT":
            QtWidgets.QMessageBox.information(
                self,
                "İnceleme Modu",
                "Belge şu anda salt okunur İnceleme Modunda.\nDeğişiklik yapmak için üstteki 'Değiştir Moduna Geç' butonunu kullanın.",
            )
            return

        cari_id = self.cmb_cari.currentData()
        if not cari_id:
            QtWidgets.QMessageBox.warning(self, "Eksik Bilgi", "Cari hesap seçilmelidir.")
            return
        depo_kd = (self.cmb_depo.currentData() if hasattr(self, "cmb_depo") else "MERKEZ") or "MERKEZ"

        kalemler: list[dict[str, Any]] = []
        for r in range(self.tbl_kalemler.rowCount()):
            it_kod = self.tbl_kalemler.item(r, self.COL_STOK_KODU)
            it_ad = self.tbl_kalemler.item(r, self.COL_STOK_ADI)
            kod = it_kod.text().strip() if it_kod else ""
            ad = it_ad.text().strip() if it_ad else ""
            if not kod and not ad:
                continue
            stok_id = it_kod.data(QtCore.Qt.UserRole) if it_kod else None
            mik = _parse_float(self.tbl_kalemler.item(r, self.COL_MIKTAR).text() if self.tbl_kalemler.item(r, self.COL_MIKTAR) else "1", 1.0)
            birim = self.tbl_kalemler.item(r, self.COL_BIRIM).text().strip() if self.tbl_kalemler.item(r, self.COL_BIRIM) else "Adet"
            fiy = _parse_float(self.tbl_kalemler.item(r, self.COL_FIYAT).text() if self.tbl_kalemler.item(r, self.COL_FIYAT) else "0", 0.0)
            kdv_o = _parse_float(self.tbl_kalemler.item(r, self.COL_KDV_ORAN).text() if self.tbl_kalemler.item(r, self.COL_KDV_ORAN) else "20", 20.0)
            if mik <= 0:
                continue
            kalemler.append(
                {
                    "stok_id": stok_id,
                    "stok_kodu": kod,
                    "stok_adi": ad,
                    "miktar": mik,
                    "birim": birim or "Adet",
                    "birim_fiyat": fiy,
                    "kdv_orani": kdv_o,
                    "depo_kodu": depo_kd,
                }
            )

        if not kalemler:
            s = self.cmb_stok.currentData()
            if not s:
                QtWidgets.QMessageBox.warning(self, "Eksik Bilgi", "En az bir ürün kalemi eklenmelidir.")
                return
            kalemler.append(
                {
                    "stok_id": s["id"],
                    "stok_kodu": s["kod"],
                    "stok_adi": s["ad"],
                    "miktar": self.spn_mik.value(),
                    "birim": s["birim"],
                    "birim_fiyat": self.spn_fiyat.value(),
                    "kdv_orani": float(s["kdv_orani"]),
                    "depo_kodu": depo_kd,
                }
            )

        try:
            is_update = getattr(self, "_editing_belge_id", None) is not None
            if is_update:
                self.repo.update_irsaliye_siparis(
                    int(self._editing_belge_id),
                    self.firma_id,
                    self.txt_no.text(),
                    self.cmb_kat.currentData(),
                    self.dt_tarih.date().toString("yyyy-MM-dd"),
                    int(cari_id),
                    kalemler,
                    self.txt_ack.text(),
                    depo_kodu=depo_kd,
                )
            else:
                self.repo.save_irsaliye_siparis(
                    self.firma_id,
                    self.txt_no.text(),
                    self.cmb_kat.currentData(),
                    self.dt_tarih.date().toString("yyyy-MM-dd"),
                    int(cari_id),
                    kalemler,
                    self.txt_ack.text(),
                    depo_kodu=depo_kd,
                )
            self.reset_form()
            self.refresh_all()
            self.veri_degisti.emit()
            title = "Güncellendi" if is_update else "Kaydedildi"
            msg = (
                f"{len(kalemler)} kalemli sipariş / irsaliye güncellendi."
                if is_update
                else f"{len(kalemler)} kalemli sipariş / irsaliye kaydedildi."
            )
            QtWidgets.QMessageBox.information(self, title, msg)
        except Exception as exc:
            QtWidgets.QMessageBox.warning(self, "Hata", str(exc))

    def open_irsaliye_seri_no(self) -> None:
        """İrsaliye modülünde Shift+S ile Seri Numarası Bilgileri Girişini açar."""
        from zirvepardus.ui.cari_stok import ZirveYeniSeriNoGirisDialog, ZirveSeriNoTakipDialog
        row = self.tbl_kalemler.currentRow()
        stok_id = None
        mik = int(self.spn_mik.value())
        if row >= 0:
            it_kod = self.tbl_kalemler.item(row, self.COL_STOK_KODU)
            if it_kod and it_kod.data(QtCore.Qt.UserRole):
                stok_id = it_kod.data(QtCore.Qt.UserRole)
                it_mik = self.tbl_kalemler.item(row, self.COL_MIKTAR)
                if it_mik:
                    mik = int(_parse_float(it_mik.text(), 1.0))
        if not stok_id:
            s = self.cmb_stok.currentData()
            stok_id = s["id"] if s else None
        if mik <= 0:
            mik = 1

        kat = self.cmb_kat.currentData() or "IRSALIYE_ALIS"
        if kat in ("IRSALIYE_ALIS", "SIPARIS_VERILEN"):
            dlg = ZirveYeniSeriNoGirisDialog(
                self.repo,
                self.firma_id,
                secili_stok_id=stok_id,
                varsayilan_miktar=mik,
                parent=self,
            )
            if QtWidgets.QApplication.platformName() != "offscreen":
                if dlg.exec_() == QtWidgets.QDialog.Accepted:
                    if dlg.eklenen_seri_nolar:
                        self.spn_mik.setValue(float(len(dlg.eklenen_seri_nolar)))
        else:
            dlg = ZirveSeriNoTakipDialog(
                self.repo,
                self.firma_id,
                secili_stok_id=stok_id,
                parent=self,
            )
            if QtWidgets.QApplication.platformName() != "offscreen":
                dlg.exec_()

    def convert_to_invoice(self) -> None:
        r = self.table.currentRow()
        if r < 0 or not self.table.item(r, 0):
            return
        bid = int(self.table.item(r, 0).data(QtCore.Qt.UserRole))
        try:
            ft_id = self.repo.faturalastir_belge(bid)
            self.refresh_all()
            self.veri_degisti.emit()
            QtWidgets.QMessageBox.information(
                self,
                "Faturalaştırma Başarılı",
                f"Belge faturaya dönüştürüldü ve stok/cari/muhasebe kayıtları otomatik oluşturuldu (Fatura ID: {ft_id}).",
            )
        except Exception as exc:
            QtWidgets.QMessageBox.warning(self, "Faturalaştırma Uyarısı", str(exc))

    def _on_table_context_menu(self, pos: QtCore.QPoint) -> QtWidgets.QMenu:
        row = self.table.rowAt(pos.y())
        if row >= 0:
            self.table.selectRow(row)
        menu = QtWidgets.QMenu(self)

        act_inspect = menu.addAction("👁 Belgeyi İncele (Salt Okunur) [F4 / Çift Tık]")
        act_inspect.triggered.connect(self.inspect_selected_belge)

        act_edit = menu.addAction("✏️ Belgeyi Değiştir (Düzenle)")
        act_edit.triggered.connect(self.edit_selected_belge)

        act_faturala = menu.addAction("🧾 Seçili İrsaliye / Siparişi Faturalaştır")
        act_faturala.triggered.connect(self.convert_to_invoice)

        act_print = menu.addAction("🖨️ İrsaliye Formu / Sevk İrsaliyesi Yazdır (PDF)")
        act_print.triggered.connect(self.print_selected_irsaliye)

        menu.addSeparator()
        act_kaydet = menu.addAction("💾 Belgeyi Kaydet [F2]")
        act_kaydet.triggered.connect(self.save_belge)

        act_csv = menu.addAction("📊 İrsaliye Listesini CSV / Excel'e Aktar")
        act_csv.triggered.connect(lambda: export_table_to_csv(self, self.table, "irsaliye_listesi.csv"))

        menu.addSeparator()
        act_sil = menu.addAction("🗑 Seçili Belgeyi Sil")
        act_sil.triggered.connect(self.delete_selected_belge)

        if QtWidgets.QApplication.platformName() != "offscreen":
            menu.exec_(self.table.viewport().mapToGlobal(pos))
        return menu

    def print_selected_irsaliye(self) -> None:
        """Seçili irsaliye/sipariş için resmi sevk irsaliyesi raporu üretir."""
        r = self.table.currentRow()
        if r < 0 or not self.table.item(r, 0):
            QtWidgets.QMessageBox.information(self, "Seçim Yapın", "Lütfen yazdırılacak irsaliyeyi seçiniz.")
            return
        bid = int(self.table.item(r, 0).data(QtCore.Qt.UserRole))
        detay = self.repo.get_irsaliye_siparis_detay(bid)
        if not detay:
            return
        firma = self.repo.get_firma(self.firma_id) or {}
        kalem_rows = [
            f"""
            <tr>
              <td style="text-align:center;">{idx+1}</td>
              <td><b>{k.get('stok_kodu', '')}</b></td>
              <td>{k.get('stok_adi', '')}</td>
              <td style="text-align:right;">{float(k.get('miktar', 1.0)):.2f}</td>
              <td style="text-align:center;">{k.get('birim', 'Adet')}</td>
              <td style="text-align:right;">{fmt_money(float(k.get('birim_fiyat', 0.0)))} TL</td>
              <td style="text-align:right; font-weight:bold;">{fmt_money(float(k.get('satir_toplami', 0.0)))} TL</td>
            </tr>
            """
            for idx, k in enumerate(detay.get("kalemler", []))
        ]
        govde = f"""
        <div style="font-family:'DejaVu Sans',Arial,sans-serif; color:#1C2833; font-size:11px;">
          <table style="width:100%; border-bottom:2px solid #00838F; padding-bottom:8px; margin-bottom:12px;">
            <tr>
              <td style="width:60%;">
                <h2 style="margin:0; color:#006064;">{firma.get('unvan', 'ŞİRKET')}</h2>
                <div style="color:#546E7A; font-size:10px;">{firma.get('adres', '')} {firma.get('ilce', '')} / {firma.get('il', '')}</div>
                <div style="color:#546E7A; font-size:10px;">VKN/TCKN: {firma.get('vergi_no', '')}</div>
              </td>
              <td style="width:40%; text-align:right;">
                <div style="background:#00838F; color:#FFFFFF; padding:4px 12px; border-radius:3px; font-weight:bold; font-size:13px; display:inline-block;">
                  SEVK İRSALİYESİ
                </div>
                <div style="font-size:11px; margin-top:4px;"><b>İrsaliye No:</b> {detay['belge_no']}</div>
                <div style="font-size:11px;"><b>Tarih:</b> {detay['tarih']}</div>
              </td>
            </tr>
          </table>
          <div style="background:#E0F2F1; border:1px solid #80CBC4; padding:8px; border-radius:4px; margin-bottom:12px;">
            <b>SEVK EDİLEN CARİ:</b> {detay.get('cari_unvan', '')}<br/>
            <b>Açıklama:</b> {detay.get('aciklama', '')}
          </div>
          <table style="width:100%; border-collapse:collapse; margin-bottom:12px;" border="1" bordercolor="#CBD5E1">
            <thead>
              <tr style="background:#ECEFF1; font-weight:bold; text-align:center;">
                <th>#</th><th>Stok Kodu</th><th>Mal / Hizmet Cinsi</th><th>Miktar</th><th>Birim</th><th>Birim Fiyat</th><th>Toplam</th>
              </tr>
            </thead>
            <tbody>{''.join(kalem_rows)}</tbody>
          </table>
          <div style="text-align:right; font-size:13px; font-weight:bold; color:#006064;">
            GENEL TOPLAM: {fmt_money(float(detay['genel_toplam']))} TL
          </div>
        </div>
        """
        html = build_report_html(firma, f"SEVK İRSALİYESİ — {detay['belge_no']}", f"Belge No: {detay['belge_no']}", govde)
        HtmlReportDialog(
            f"İrsaliye Yazdır — {detay['belge_no']}",
            html,
            f"irsaliye_{detay['belge_no']}.pdf",
            parent=self,
        ).exec_()


