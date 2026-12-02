"""Gerçek Zirve Finansman ekran görüntülerine göre tasarlanmış modüler ekranlar.

İçerik:
  1. ZirveCariDekontDialog    (Borç / Alacak Dekontu)
  2. ZirveTopluFaturaDialog   (Çoklu Cariye Şablonlu Toplu Fatura Oluşturma)
  3. ZirveSiparisRaporDialog  (8 Raporlu Sipariş Raporları ve Filtre Merkezi)
  4. ZirveMuavinTabWidget     (Detay / Ana / Tüm Hesaplar Muavin Defteri)
"""

from __future__ import annotations

from typing import Any, Callable

from PyQt5 import QtCore, QtGui, QtWidgets

from zirvepardus.db.repository import Repository, fmt_money
from zirvepardus.ui.erp_forms.pickers import ErpCariKodWidget, ErpStokPickerDialog, smart_match
from zirvepardus.ui.widgets import attach_hesap_picker
from zirvepardus.ui.zirve_classic_theme import (
    ZIRVE_BLUE_GRID_CSS,
    ZIRVE_CLASSIC_PAGE_CSS,
    ZIRVE_FORM_DIALOG_QSS,
    ZIRVE_SILVER_GRID_CSS,
    zirve_field_label,
    zirve_form_bottom_bar,
    zirve_form_title,
    zirve_hline,
    zirve_metal_btn,
)

_ZIRVE_BTN_CSS = (
    "QPushButton { background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #F8FAFC, stop:1 #CBD5E1); "
    "border: 1px solid #64748B; border-radius: 3px; padding: 5px 12px; font-weight: bold; font-size: 11px; color: #0F172A; }"
    "QPushButton:hover { background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #FFFFFF, stop:1 #E2E8F0); border-color: #1E4976; }"
)
_ZIRVE_TABLE_CSS = (
    "QTableWidget { background: #FFFFFF; alternate-background-color: #F1F5F9; border: 1px solid #94A3B8; "
    "font-size: 11px; selection-background-color: #1E4976; selection-color: #FFFFFF; }"
    "QHeaderView::section { background: #2E4D7B; color: #FFFFFF; font-weight: bold; padding: 5px; border: 1px solid #3B5F93; font-size: 11px; }"
)


class ZirveCariDekontDialog(QtWidgets.QDialog):
    """Zirve Finansman Borç / Alacak Dekontu Girişi (CEARD1 — Klasik Zirve görünümü)."""

    def __init__(
        self,
        repo: Repository,
        firma_id: int,
        default_tur: str = "BORC_DEKONTU",
        default_cari: dict[str, Any] | None = None,
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.saved_ids: list[int] = []

        self.setModal(True)
        self.setMinimumSize(940, 440)
        self.resize(960, 460)
        self.setWindowTitle("CARİ DEKONT — Zirve Finansman")
        self.setStyleSheet(ZIRVE_FORM_DIALOG_QSS)

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(14, 8, 14, 10)
        root.setSpacing(6)

        # Üst Bordo Başlık + Sağda Dekont Tipi
        hdr_row = QtWidgets.QHBoxLayout()
        hdr_row.addStretch(1)
        self.lbl_title = zirve_form_title("Borç Dekontu")
        hdr_row.addWidget(self.lbl_title)
        hdr_row.addStretch(1)
        hdr_row.addWidget(zirve_field_label("Tip:"))
        self.cmb_dekont_tipi = QtWidgets.QComboBox()
        self.cmb_dekont_tipi.addItem("Borç Dekontu (+B)", "BORC_DEKONTU")
        self.cmb_dekont_tipi.addItem("Alacak Dekontu (+A)", "ALACAK_DEKONTU")
        idx = self.cmb_dekont_tipi.findData(default_tur)
        if idx >= 0:
            self.cmb_dekont_tipi.setCurrentIndex(idx)
        self.cmb_dekont_tipi.currentIndexChanged.connect(self._sync_title)
        hdr_row.addWidget(self.cmb_dekont_tipi)
        root.addLayout(hdr_row)
        root.addWidget(zirve_hline())

        # Bölüm 1: Tarih / Saat / Evrak No / Ent. Kodu / Vade / Şube / Özel Kodlar
        g1 = QtWidgets.QGridLayout()
        g1.setContentsMargins(2, 2, 2, 2)
        g1.setHorizontalSpacing(8)
        g1.setVerticalSpacing(5)

        self.dt_tarih = QtWidgets.QDateEdit(QtCore.QDate.currentDate())
        self.dt_tarih.setCalendarPopup(True)
        self.dt_tarih.setDisplayFormat("dd.MM.yyyy")
        self.tm_saat = QtWidgets.QTimeEdit(QtCore.QTime.currentTime())
        self.tm_saat.setDisplayFormat("HH:mm:ss")
        self.txt_evrak_no = QtWidgets.QLineEdit("0000000001")
        self.cmb_ent_kodu = QtWidgets.QComboBox()
        self.cmb_ent_kodu.addItems(["1", "2"])
        self.cmb_ent_kodu.setFixedWidth(54)

        self.spn_vade_gun = QtWidgets.QSpinBox()
        self.spn_vade_gun.setRange(0, 720)
        self.spn_vade_gun.setFixedWidth(60)
        self.dt_vade_tarihi = QtWidgets.QDateEdit(QtCore.QDate.currentDate())
        self.dt_vade_tarihi.setCalendarPopup(True)
        self.dt_vade_tarihi.setDisplayFormat("dd.MM.yyyy")
        self.spn_vade_gun.valueChanged.connect(lambda d: self.dt_vade_tarihi.setDate(self.dt_tarih.date().addDays(int(d))))
        self.cmb_sube = QtWidgets.QComboBox()
        self.cmb_sube.addItems(["1 - MERKEZ", "2 - ŞUBE"])

        self.txt_ozel_kod1 = QtWidgets.QLineEdit()
        self.txt_ozel_kod2 = QtWidgets.QLineEdit()
        self.txt_departman = QtWidgets.QLineEdit("MERKEZ")
        self.txt_kamp_kodu = QtWidgets.QLineEdit()

        g1.addWidget(zirve_field_label("Tarih"), 0, 0)
        g1.addWidget(self.dt_tarih, 0, 1)
        g1.addWidget(zirve_field_label("Saat"), 0, 2)
        g1.addWidget(self.tm_saat, 0, 3)
        g1.addWidget(zirve_field_label("Evrak No"), 0, 4)
        g1.addWidget(self.txt_evrak_no, 0, 5)
        g1.addWidget(zirve_field_label("Ent. Kodu"), 0, 6)
        g1.addWidget(self.cmb_ent_kodu, 0, 7)

        g1.addWidget(zirve_field_label("Vade Günü"), 1, 0)
        g1.addWidget(self.spn_vade_gun, 1, 1)
        g1.addWidget(zirve_field_label("Vade Tarihi"), 1, 2)
        g1.addWidget(self.dt_vade_tarihi, 1, 3)
        g1.addWidget(zirve_field_label("Şube", "blue"), 1, 4)
        g1.addWidget(self.cmb_sube, 1, 5, 1, 3)

        btn_ok1 = zirve_metal_btn("Özel Kod 1", min_h=22)
        btn_ok2 = zirve_metal_btn("Özel Kod 2", min_h=22)
        btn_dep3 = zirve_metal_btn("Departman 3", min_h=22)
        btn_kamp4 = zirve_metal_btn("Kamp. Kodu 4", min_h=22)
        g1.addWidget(btn_ok1, 2, 0)
        g1.addWidget(self.txt_ozel_kod1, 2, 1)
        g1.addWidget(btn_ok2, 2, 2)
        g1.addWidget(self.txt_ozel_kod2, 2, 3)
        g1.addWidget(btn_dep3, 2, 4)
        g1.addWidget(self.txt_departman, 2, 5)
        g1.addWidget(btn_kamp4, 2, 6)
        g1.addWidget(self.txt_kamp_kodu, 2, 7)
        for col in (1, 3, 5, 7):
            g1.setColumnStretch(col, 1)
        root.addLayout(g1)
        root.addWidget(zirve_hline())

        # Bölüm 2: Cari Unvanı / Cari Kodu / Cari Şube / Muh. Kodu (F1) + Gelir/Gider
        g2 = QtWidgets.QGridLayout()
        g2.setContentsMargins(2, 2, 2, 2)
        g2.setHorizontalSpacing(8)
        g2.setVerticalSpacing(5)

        self.w_cari = ErpCariKodWidget(repo, firma_id, profil="KLASIK", allow_empty=False, parent=self)
        if default_cari:
            self.w_cari.apply_cari(default_cari)
        else:
            cariler = repo.list_cariler(firma_id)
            if cariler:
                self.w_cari.apply_cari(cariler[0])

        self.txt_cari_muh = QtWidgets.QLineEdit("120.01")
        self.txt_cari_muh.setMinimumWidth(78)
        self.cmb_cari_sube = QtWidgets.QComboBox()
        self.cmb_cari_sube.addItems(["", "MERKEZ", "ŞUBE"])
        self.txt_gelir_ad = QtWidgets.QLineEdit("GENEL GELİRLER")
        self.txt_gelir_kod = QtWidgets.QLineEdit("GENEL")
        self.txt_karsi_muh = QtWidgets.QLineEdit("600.01")
        self.txt_karsi_muh.setMinimumWidth(78)
        self.cmb_gider_tipi = QtWidgets.QComboBox()
        self.cmb_gider_tipi.addItems(["", "GENEL GİDER", "SATIŞ / HİZMET", "FAİZ / KOMİSYON"])

        g2.addWidget(zirve_field_label("Cari Unvanı", "blue"), 0, 0)
        g2.addWidget(self.w_cari, 0, 1, 1, 3)
        g2.addWidget(zirve_field_label("Cari Şube", "blue"), 0, 4)
        g2.addWidget(self.cmb_cari_sube, 0, 5)
        g2.addWidget(zirve_field_label("Muh. Kodu (F1)", "blue"), 0, 6)
        g2.addWidget(attach_hesap_picker(self.txt_cari_muh, repo, firma_id, self), 0, 7)

        g2.addWidget(zirve_field_label("Gelir/Gider Adı (F1)", "blue"), 1, 0)
        g2.addWidget(self.txt_gelir_ad, 1, 1, 1, 2)
        g2.addWidget(zirve_field_label("Gider Kodu", "blue"), 1, 3)
        g2.addWidget(self.txt_gelir_kod, 1, 4)
        g2.addWidget(zirve_field_label("Muh. Kodu (F1)", "blue"), 1, 5)
        g2.addWidget(attach_hesap_picker(self.txt_karsi_muh, repo, firma_id, self), 1, 6)
        g2.addWidget(self.cmb_gider_tipi, 1, 7)
        g2.setColumnStretch(1, 2)
        g2.setColumnStretch(5, 1)
        g2.setColumnStretch(7, 1)
        root.addLayout(g2)
        root.addWidget(zirve_hline())

        # Bölüm 3: Döviz Bilgileri
        g3 = QtWidgets.QHBoxLayout()
        g3.setSpacing(10)
        self.cmb_doviz = QtWidgets.QComboBox()
        self.cmb_doviz.addItems(["TL", "USD", "EUR"])
        self.cmb_doviz.setFixedWidth(90)
        self.spn_gunluk_kur = QtWidgets.QDoubleSpinBox()
        self.spn_gunluk_kur.setRange(0.0, 9999.0)
        self.spn_gunluk_kur.setDecimals(4)
        self.spn_gunluk_kur.setValue(1.0)
        self.spn_uyg_kur = QtWidgets.QDoubleSpinBox()
        self.spn_uyg_kur.setRange(0.0, 9999.0)
        self.spn_uyg_kur.setDecimals(4)
        self.spn_uyg_kur.setValue(1.0)
        g3.addStretch(1)
        g3.addWidget(zirve_field_label("İşlem Dvz. Cinsi"))
        g3.addWidget(self.cmb_doviz)
        g3.addSpacing(20)
        g3.addWidget(zirve_field_label("Günlük Kur"))
        g3.addWidget(self.spn_gunluk_kur)
        g3.addSpacing(20)
        g3.addWidget(zirve_field_label("Uyg. Kur"))
        g3.addWidget(self.spn_uyg_kur)
        g3.addStretch(1)
        root.addLayout(g3)
        root.addWidget(zirve_hline())

        # Bölüm 4: Açıklama / Tahsilatı-Ödemeyi Yapan / Tutar (Dvz) / Tutar (TL)
        g4 = QtWidgets.QGridLayout()
        g4.setContentsMargins(2, 2, 2, 2)
        g4.setHorizontalSpacing(8)
        g4.setVerticalSpacing(6)

        self.txt_aciklama = QtWidgets.QLineEdit()
        self.txt_aciklama.setPlaceholderText("Dekont açıklaması...")
        self.txt_yapan = QtWidgets.QLineEdit()
        self.txt_yapan.setPlaceholderText("Tahsilatı / Ödemeyi Yapan")
        self.spn_tutar_dvz = QtWidgets.QDoubleSpinBox()
        self.spn_tutar_dvz.setRange(0.0, 999_999_999.0)
        self.spn_tutar_dvz.setDecimals(2)
        self.spn_tutar = QtWidgets.QDoubleSpinBox()
        self.spn_tutar.setRange(0.0, 999_999_999.0)
        self.spn_tutar.setDecimals(2)
        self.spn_tutar.setGroupSeparatorShown(True)
        self.spn_tutar.setStyleSheet("font-size: 12px; font-weight: bold; color: #8B0000;")

        g4.addWidget(zirve_field_label("Açıklama", "maroon"), 0, 0)
        g4.addWidget(self.txt_aciklama, 0, 1, 1, 3)
        g4.addWidget(zirve_field_label("Tahsilatı / Ödemeyi Yapan", "maroon"), 1, 0)
        g4.addWidget(self.txt_yapan, 1, 1, 1, 3)
        g4.addWidget(zirve_field_label("Tutar (Dvz)", "maroon"), 2, 0)
        g4.addWidget(self.spn_tutar_dvz, 2, 1)
        g4.addWidget(zirve_field_label("Tutar (TL)", "maroon"), 2, 2)
        g4.addWidget(self.spn_tutar, 2, 3)
        g4.setColumnStretch(1, 1)
        g4.setColumnStretch(3, 1)
        root.addLayout(g4)
        root.addWidget(zirve_hline())

        # Alt 3 Metalik Buton
        btn_row, btn_f2, btn_f6, btn_esc = zirve_form_bottom_bar(
            "Kaydet / Çık (F2)", "Kaydet / Yeni Fiş (F6)", "Kapat (Esc)"
        )
        btn_f2.clicked.connect(lambda: self.save_dekont(close_after=True))
        btn_f6.clicked.connect(lambda: self.save_dekont(close_after=False))
        btn_esc.clicked.connect(self.reject)
        root.addLayout(btn_row)

        QtWidgets.QShortcut(QtGui.QKeySequence("F2"), self, lambda: self.save_dekont(close_after=True))
        QtWidgets.QShortcut(QtGui.QKeySequence("F6"), self, lambda: self.save_dekont(close_after=False))
        self._sync_title()

    def _sync_title(self) -> None:
        tip = self.cmb_dekont_tipi.currentData()
        if tip == "ALACAK_DEKONTU":
            self.lbl_title.setText("Alacak Dekontu")
        else:
            self.lbl_title.setText("Borç Dekontu")

    def save_dekont(self, close_after: bool = True) -> int | None:
        cid = self.w_cari.current_cari_id()
        tutar = float(self.spn_tutar.value())
        if not cid or tutar <= 0:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Eksik Bilgi", "Geçerli bir cari ve sıfırdan büyük tutar giriniz.")
            return None
        tip = str(self.cmb_dekont_tipi.currentData() or "BORC_DEKONTU")
        borc = tutar if tip == "BORC_DEKONTU" else 0.0
        alacak = tutar if tip == "ALACAK_DEKONTU" else 0.0
        ack = self.txt_aciklama.text().strip() or ("Borç Dekontu" if tip == "BORC_DEKONTU" else "Alacak Dekontu")
        if self.txt_yapan.text().strip():
            ack = f"{ack} ({self.txt_yapan.text().strip()})"
        hid = self.repo.add_cari_dekont(
            firma_id=self.firma_id,
            cari_id=int(cid),
            tarih=self.dt_tarih.date().toString("yyyy-MM-dd"),
            evrak_no=self.txt_evrak_no.text().strip() or "DK-001",
            islem_turu=tip,
            aciklama=ack,
            borc=borc,
            alacak=alacak,
        )
        self.saved_ids.append(int(hid))
        if close_after:
            self.accept()
        else:
            self.spn_tutar.setValue(0.0)
            self.txt_evrak_no.setText(f"{len(self.saved_ids) + 1:010d}")
            self.txt_aciklama.clear()
        return int(hid)


class ZirveKasaFisiDialog(QtWidgets.QDialog):
    """Gerçek Zirve Finansman Kasa Fişi Girişi (zirve/KASA/2.png birebir düzen)."""

    def __init__(
        self,
        repo: Repository,
        firma_id: int,
        default_tur: str = "TAHSILAT",
        default_kasa_id: int | None = None,
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.saved_ids: list[int] = []

        self.setModal(True)
        self.setMinimumSize(940, 420)
        self.resize(960, 440)
        self.setWindowTitle("KASA FİŞİ — Zirve Finansman")
        self.setStyleSheet(ZIRVE_FORM_DIALOG_QSS)

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(14, 8, 14, 10)
        root.setSpacing(6)

        hdr = QtWidgets.QHBoxLayout()
        hdr.addStretch(1)
        self.lbl_title = zirve_form_title("Kasa Tahsilat Fişi")
        hdr.addWidget(self.lbl_title)
        hdr.addStretch(1)
        hdr.addWidget(zirve_field_label("Fiş Türü:"))
        self.cmb_islem_turu = QtWidgets.QComboBox()
        self.cmb_islem_turu.addItem("Kasa Tahsilat Fişi (Giriş)", "TAHSILAT")
        self.cmb_islem_turu.addItem("Kasa Ödeme Fişi (Çıkış)", "ODEME")
        idx_t = self.cmb_islem_turu.findData(default_tur)
        if idx_t >= 0:
            self.cmb_islem_turu.setCurrentIndex(idx_t)
        self.cmb_islem_turu.currentIndexChanged.connect(self._sync_title)
        hdr.addWidget(self.cmb_islem_turu)
        root.addLayout(hdr)
        root.addWidget(zirve_hline())

        # Bölüm 1: Tarih / Saat / Evrak No / Ent. Kodu / Şube / Özel Kodlar
        g1 = QtWidgets.QGridLayout()
        g1.setHorizontalSpacing(8)
        g1.setVerticalSpacing(5)
        self.dt_tarih = QtWidgets.QDateEdit(QtCore.QDate.currentDate())
        self.dt_tarih.setCalendarPopup(True)
        self.dt_tarih.setDisplayFormat("dd.MM.yyyy")
        self.tm_saat = QtWidgets.QTimeEdit(QtCore.QTime.currentTime())
        self.tm_saat.setDisplayFormat("HH:mm:ss")
        self.txt_evrak_no = QtWidgets.QLineEdit("0000000001")
        self.cmb_ent_kodu = QtWidgets.QComboBox()
        self.cmb_ent_kodu.addItems(["1", "2"])
        self.cmb_sube = QtWidgets.QComboBox()
        self.cmb_sube.addItems(["1 - MERKEZ", "2 - ŞUBE"])
        self.txt_ozel_kod1 = QtWidgets.QLineEdit()
        self.txt_ozel_kod2 = QtWidgets.QLineEdit()
        self.txt_departman = QtWidgets.QLineEdit("MERKEZ")

        g1.addWidget(zirve_field_label("Tarih"), 0, 0)
        g1.addWidget(self.dt_tarih, 0, 1)
        g1.addWidget(zirve_field_label("Saat"), 0, 2)
        g1.addWidget(self.tm_saat, 0, 3)
        g1.addWidget(zirve_field_label("Evrak No"), 0, 4)
        g1.addWidget(self.txt_evrak_no, 0, 5)
        g1.addWidget(zirve_field_label("Ent. Kodu"), 0, 6)
        g1.addWidget(self.cmb_ent_kodu, 0, 7)
        g1.addWidget(zirve_field_label("Şube", "blue"), 0, 8)
        g1.addWidget(self.cmb_sube, 0, 9)

        g1.addWidget(zirve_metal_btn("Özel Kod 1", min_h=22), 1, 0)
        g1.addWidget(self.txt_ozel_kod1, 1, 1, 1, 2)
        g1.addWidget(zirve_metal_btn("Özel Kod 2", min_h=22), 1, 3)
        g1.addWidget(self.txt_ozel_kod2, 1, 4, 1, 2)
        g1.addWidget(zirve_metal_btn("Departman 3", min_h=22), 1, 6)
        g1.addWidget(self.txt_departman, 1, 7, 1, 3)
        root.addLayout(g1)
        root.addWidget(zirve_hline())

        # Bölüm 2: Kasa Adı / Kodu / Muh. Kodu (F1)
        g2 = QtWidgets.QGridLayout()
        g2.setHorizontalSpacing(8)
        g2.setVerticalSpacing(5)
        self.cmb_kasa = QtWidgets.QComboBox()
        self.txt_kasa_kod = QtWidgets.QLineEdit()
        self.txt_kasa_kod.setReadOnly(True)
        self.txt_kasa_muh = QtWidgets.QLineEdit("100.01")
        for k in self.repo.list_kasalar(self.firma_id):
            self.cmb_kasa.addItem(f"{k['ad']}", k)
        if default_kasa_id is not None:
            for i in range(self.cmb_kasa.count()):
                kd = self.cmb_kasa.itemData(i)
                if kd and int(kd["id"]) == int(default_kasa_id):
                    self.cmb_kasa.setCurrentIndex(i)
                    break
        self.cmb_kasa.currentIndexChanged.connect(self._sync_kasa_fields)
        self._sync_kasa_fields()

        g2.addWidget(zirve_field_label("Kasa Adı", "blue"), 0, 0)
        g2.addWidget(self.cmb_kasa, 0, 1, 1, 2)
        g2.addWidget(zirve_field_label("Kasa Kodu", "blue"), 0, 3)
        g2.addWidget(self.txt_kasa_kod, 0, 4)
        g2.addWidget(zirve_field_label("Muh. Kodu (F1)", "blue"), 0, 5)
        g2.addWidget(attach_hesap_picker(self.txt_kasa_muh, repo, firma_id, self), 0, 6)

        # Bölüm 3: Cari / Gider Hesabı
        self.w_cari = ErpCariKodWidget(repo, firma_id, profil="KLASIK", allow_empty=True, parent=self)
        self.txt_karsi_kod = QtWidgets.QLineEdit("GENEL")
        self.txt_karsi_muh = QtWidgets.QLineEdit("120.01")

        g2.addWidget(zirve_field_label("Cari / Gider Adı (F1)", "blue"), 1, 0)
        g2.addWidget(self.w_cari, 1, 1, 1, 2)
        g2.addWidget(zirve_field_label("Gider Kodu", "blue"), 1, 3)
        g2.addWidget(self.txt_karsi_kod, 1, 4)
        g2.addWidget(zirve_field_label("Muh. Kodu (F1)", "blue"), 1, 5)
        g2.addWidget(attach_hesap_picker(self.txt_karsi_muh, repo, firma_id, self), 1, 6)
        g2.setColumnStretch(1, 2)
        g2.setColumnStretch(4, 1)
        g2.setColumnStretch(6, 1)
        root.addLayout(g2)
        root.addWidget(zirve_hline())

        # Bölüm 4: Döviz
        g3 = QtWidgets.QHBoxLayout()
        g3.setSpacing(10)
        self.cmb_doviz = QtWidgets.QComboBox()
        self.cmb_doviz.addItems(["TL", "USD", "EUR"])
        self.spn_gunluk_kur = QtWidgets.QDoubleSpinBox()
        self.spn_gunluk_kur.setRange(0.0, 9999.0)
        self.spn_gunluk_kur.setDecimals(4)
        self.spn_gunluk_kur.setValue(1.0)
        self.spn_uyg_kur = QtWidgets.QDoubleSpinBox()
        self.spn_uyg_kur.setRange(0.0, 9999.0)
        self.spn_uyg_kur.setDecimals(4)
        self.spn_uyg_kur.setValue(1.0)
        g3.addStretch(1)
        g3.addWidget(zirve_field_label("Dvz. Cinsi"))
        g3.addWidget(self.cmb_doviz)
        g3.addSpacing(20)
        g3.addWidget(zirve_field_label("Günlük Kur"))
        g3.addWidget(self.spn_gunluk_kur)
        g3.addSpacing(20)
        g3.addWidget(zirve_field_label("Uyg. Kur"))
        g3.addWidget(self.spn_uyg_kur)
        g3.addStretch(1)
        root.addLayout(g3)
        root.addWidget(zirve_hline())

        # Bölüm 5: Açıklama / Tahsilatı-Ödemeyi Yapan / Tutar (TL)
        g4 = QtWidgets.QGridLayout()
        g4.setHorizontalSpacing(8)
        g4.setVerticalSpacing(6)
        self.txt_aciklama = QtWidgets.QLineEdit()
        self.txt_yapan = QtWidgets.QLineEdit()
        self.spn_tutar = QtWidgets.QDoubleSpinBox()
        self.spn_tutar.setRange(0.0, 999_999_999.0)
        self.spn_tutar.setDecimals(2)
        self.spn_tutar.setGroupSeparatorShown(True)
        self.spn_tutar.setStyleSheet("font-size: 12px; font-weight: bold; color: #8B0000;")

        g4.addWidget(zirve_field_label("Açıklama", "maroon"), 0, 0)
        g4.addWidget(self.txt_aciklama, 0, 1, 1, 3)
        g4.addWidget(zirve_field_label("Tahsilatı / Ödemeyi Yapan", "maroon"), 1, 0)
        g4.addWidget(self.txt_yapan, 1, 1, 1, 3)
        g4.addWidget(zirve_field_label("Tutar (TL)", "maroon"), 2, 2)
        g4.addWidget(self.spn_tutar, 2, 3)
        g4.setColumnStretch(1, 2)
        g4.setColumnStretch(3, 1)
        root.addLayout(g4)
        root.addWidget(zirve_hline())

        btn_row, btn_f2, btn_f6, btn_esc = zirve_form_bottom_bar(
            "Kaydet / Çık (F2)", "Kaydet / Yeni Fiş (F6)", "Kapat (Esc)"
        )
        btn_f2.clicked.connect(lambda: self.save_fis(close_after=True))
        btn_f6.clicked.connect(lambda: self.save_fis(close_after=False))
        btn_esc.clicked.connect(self.reject)
        root.addLayout(btn_row)

        QtWidgets.QShortcut(QtGui.QKeySequence("F2"), self, lambda: self.save_fis(close_after=True))
        QtWidgets.QShortcut(QtGui.QKeySequence("F6"), self, lambda: self.save_fis(close_after=False))
        self._sync_title()

    def _sync_title(self) -> None:
        tur = str(self.cmb_islem_turu.currentData() or "TAHSILAT")
        self.lbl_title.setText("Kasa Tahsilat Fişi" if tur == "TAHSILAT" else "Kasa Ödeme Fişi")

    def _sync_kasa_fields(self) -> None:
        kd = self.cmb_kasa.currentData()
        if kd:
            self.txt_kasa_kod.setText(str(kd.get("kod", "")))
            self.txt_kasa_muh.setText(str(kd.get("muhasebe_kodu", "100.01")))

    def save_fis(self, close_after: bool = True) -> int | None:
        kd = self.cmb_kasa.currentData()
        tutar = float(self.spn_tutar.value())
        if not kd or tutar <= 0:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Eksik Bilgi", "Kasa seçiniz ve sıfırdan büyük tutar giriniz.")
            return None
        tur = str(self.cmb_islem_turu.currentData() or "TAHSILAT")
        yon = "GIRIS" if tur == "TAHSILAT" else "CIKIS"
        ack = self.txt_aciklama.text().strip() or ("Kasa Tahsilat Fişi" if yon == "GIRIS" else "Kasa Ödeme Fişi")
        if self.txt_yapan.text().strip():
            ack = f"{ack} ({self.txt_yapan.text().strip()})"
        hid = self.repo.save_kasa_hareketi(
            firma_id=self.firma_id,
            kasa_id=int(kd["id"]),
            tarih=self.dt_tarih.date().toString("yyyy-MM-dd"),
            makbuz_no=self.txt_evrak_no.text().strip() or "0000000001",
            islem_yonu=yon,
            tutar=tutar,
            aciklama=ack,
            cari_id=self.w_cari.current_cari_id(),
            karsi_muh_kodu=self.txt_karsi_muh.text().strip(),
        )
        self.saved_ids.append(int(hid))
        if close_after:
            self.accept()
        else:
            self.spn_tutar.setValue(0.0)
            self.txt_evrak_no.setText(f"{len(self.saved_ids) + 1:010d}")
            self.txt_aciklama.clear()
        return int(hid)


class ZirveBankaFisiDialog(QtWidgets.QDialog):
    """Gerçek Zirve Finansman Banka Dekontu / Fişi Girişi."""

    def __init__(
        self,
        repo: Repository,
        firma_id: int,
        default_tur: str = "GIRIS",
        default_banka_id: int | None = None,
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.saved_ids: list[int] = []

        self.setModal(True)
        self.setMinimumSize(940, 420)
        self.resize(960, 440)
        self.setWindowTitle("BANKA FİŞİ — Zirve Finansman")
        self.setStyleSheet(ZIRVE_FORM_DIALOG_QSS)

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(14, 8, 14, 10)
        root.setSpacing(6)

        hdr = QtWidgets.QHBoxLayout()
        hdr.addStretch(1)
        self.lbl_title = zirve_form_title("Banka Tahsilat / Giriş Fişi")
        hdr.addWidget(self.lbl_title)
        hdr.addStretch(1)
        hdr.addWidget(zirve_field_label("Fiş Türü:"))
        self.cmb_islem_turu = QtWidgets.QComboBox()
        self.cmb_islem_turu.addItem("Bankaya Yatırılan / Giriş", "GIRIS")
        self.cmb_islem_turu.addItem("Bankadan Çekilen / Ödeme", "CIKIS")
        self.cmb_islem_turu.addItem("Gelen Havale / EFT", "HAVALE_GELEN")
        self.cmb_islem_turu.addItem("Gönderilen Havale / EFT", "HAVALE_GIDEN")
        self.cmb_islem_turu.addItem("Faiz Geliri Fişi", "FAIZ_GELIRI")
        idx_t = self.cmb_islem_turu.findData(default_tur)
        if idx_t >= 0:
            self.cmb_islem_turu.setCurrentIndex(idx_t)
        self.cmb_islem_turu.currentIndexChanged.connect(self._sync_title)
        hdr.addWidget(self.cmb_islem_turu)
        root.addLayout(hdr)
        root.addWidget(zirve_hline())

        g1 = QtWidgets.QGridLayout()
        g1.setHorizontalSpacing(8)
        g1.setVerticalSpacing(5)
        self.dt_tarih = QtWidgets.QDateEdit(QtCore.QDate.currentDate())
        self.dt_tarih.setCalendarPopup(True)
        self.dt_tarih.setDisplayFormat("dd.MM.yyyy")
        self.tm_saat = QtWidgets.QTimeEdit(QtCore.QTime.currentTime())
        self.tm_saat.setDisplayFormat("HH:mm:ss")
        self.txt_evrak_no = QtWidgets.QLineEdit("0000000001")
        self.cmb_ent_kodu = QtWidgets.QComboBox()
        self.cmb_ent_kodu.addItems(["1", "2"])
        self.cmb_sube = QtWidgets.QComboBox()
        self.cmb_sube.addItems(["1 - MERKEZ", "2 - ŞUBE"])
        self.txt_ozel_kod1 = QtWidgets.QLineEdit()
        self.txt_ozel_kod2 = QtWidgets.QLineEdit()
        self.txt_departman = QtWidgets.QLineEdit("MERKEZ")

        g1.addWidget(zirve_field_label("Tarih"), 0, 0)
        g1.addWidget(self.dt_tarih, 0, 1)
        g1.addWidget(zirve_field_label("Saat"), 0, 2)
        g1.addWidget(self.tm_saat, 0, 3)
        g1.addWidget(zirve_field_label("Evrak No"), 0, 4)
        g1.addWidget(self.txt_evrak_no, 0, 5)
        g1.addWidget(zirve_field_label("Ent. Kodu"), 0, 6)
        g1.addWidget(self.cmb_ent_kodu, 0, 7)
        g1.addWidget(zirve_field_label("Şube", "blue"), 0, 8)
        g1.addWidget(self.cmb_sube, 0, 9)

        g1.addWidget(zirve_metal_btn("Özel Kod 1", min_h=22), 1, 0)
        g1.addWidget(self.txt_ozel_kod1, 1, 1, 1, 2)
        g1.addWidget(zirve_metal_btn("Özel Kod 2", min_h=22), 1, 3)
        g1.addWidget(self.txt_ozel_kod2, 1, 4, 1, 2)
        g1.addWidget(zirve_metal_btn("Departman 3", min_h=22), 1, 6)
        g1.addWidget(self.txt_departman, 1, 7, 1, 3)
        root.addLayout(g1)
        root.addWidget(zirve_hline())

        g2 = QtWidgets.QGridLayout()
        g2.setHorizontalSpacing(8)
        g2.setVerticalSpacing(5)
        self.cmb_banka = QtWidgets.QComboBox()
        self.txt_banka_kod = QtWidgets.QLineEdit()
        self.txt_banka_kod.setReadOnly(True)
        self.txt_banka_muh = QtWidgets.QLineEdit("102.01")
        self.txt_banka_muh.setMinimumWidth(78)
        for b in self.repo.list_bankalar(self.firma_id):
            self.cmb_banka.addItem(f"{b['banka_adi']} ({b.get('sube', '')})", b)
        if default_banka_id is not None:
            for i in range(self.cmb_banka.count()):
                bd = self.cmb_banka.itemData(i)
                if bd and int(bd["id"]) == int(default_banka_id):
                    self.cmb_banka.setCurrentIndex(i)
                    break
        self.cmb_banka.currentIndexChanged.connect(self._sync_banka_fields)
        self._sync_banka_fields()

        g2.addWidget(zirve_field_label("Banka Adı", "blue"), 0, 0)
        g2.addWidget(self.cmb_banka, 0, 1, 1, 2)
        g2.addWidget(zirve_field_label("Banka Kodu", "blue"), 0, 3)
        g2.addWidget(self.txt_banka_kod, 0, 4)
        g2.addWidget(zirve_field_label("Muh. Kodu (F1)", "blue"), 0, 5)
        g2.addWidget(attach_hesap_picker(self.txt_banka_muh, repo, firma_id, self), 0, 6)

        self.w_cari = ErpCariKodWidget(repo, firma_id, profil="KLASIK", allow_empty=True, parent=self)
        self.txt_karsi_kod = QtWidgets.QLineEdit("GENEL")
        self.txt_karsi_muh = QtWidgets.QLineEdit("120.01")
        self.txt_karsi_muh.setMinimumWidth(78)

        g2.addWidget(zirve_field_label("Cari / Gider Adı (F1)", "blue"), 1, 0)
        g2.addWidget(self.w_cari, 1, 1, 1, 2)
        g2.addWidget(zirve_field_label("Karşı Kodu", "blue"), 1, 3)
        g2.addWidget(self.txt_karsi_kod, 1, 4)
        g2.addWidget(zirve_field_label("Muh. Kodu (F1)", "blue"), 1, 5)
        g2.addWidget(attach_hesap_picker(self.txt_karsi_muh, repo, firma_id, self), 1, 6)
        g2.setColumnStretch(1, 2)
        g2.setColumnStretch(4, 1)
        g2.setColumnStretch(6, 1)
        root.addLayout(g2)
        root.addWidget(zirve_hline())

        g3 = QtWidgets.QHBoxLayout()
        g3.setSpacing(10)
        self.cmb_doviz = QtWidgets.QComboBox()
        self.cmb_doviz.addItems(["TL", "USD", "EUR"])
        self.spn_gunluk_kur = QtWidgets.QDoubleSpinBox()
        self.spn_gunluk_kur.setRange(0.0, 9999.0)
        self.spn_gunluk_kur.setDecimals(4)
        self.spn_gunluk_kur.setValue(1.0)
        self.spn_uyg_kur = QtWidgets.QDoubleSpinBox()
        self.spn_uyg_kur.setRange(0.0, 9999.0)
        self.spn_uyg_kur.setDecimals(4)
        self.spn_uyg_kur.setValue(1.0)
        g3.addStretch(1)
        g3.addWidget(zirve_field_label("Dvz. Cinsi"))
        g3.addWidget(self.cmb_doviz)
        g3.addSpacing(20)
        g3.addWidget(zirve_field_label("Günlük Kur"))
        g3.addWidget(self.spn_gunluk_kur)
        g3.addSpacing(20)
        g3.addWidget(zirve_field_label("Uyg. Kur"))
        g3.addWidget(self.spn_uyg_kur)
        g3.addStretch(1)
        root.addLayout(g3)
        root.addWidget(zirve_hline())

        g4 = QtWidgets.QGridLayout()
        g4.setHorizontalSpacing(8)
        g4.setVerticalSpacing(6)
        self.txt_aciklama = QtWidgets.QLineEdit()
        self.txt_yapan = QtWidgets.QLineEdit()
        self.spn_tutar = QtWidgets.QDoubleSpinBox()
        self.spn_tutar.setRange(0.0, 999_999_999.0)
        self.spn_tutar.setDecimals(2)
        self.spn_tutar.setGroupSeparatorShown(True)
        self.spn_tutar.setStyleSheet("font-size: 12px; font-weight: bold; color: #8B0000;")

        g4.addWidget(zirve_field_label("Açıklama", "maroon"), 0, 0)
        g4.addWidget(self.txt_aciklama, 0, 1, 1, 3)
        g4.addWidget(zirve_field_label("İşlemi Yapan", "maroon"), 1, 0)
        g4.addWidget(self.txt_yapan, 1, 1, 1, 3)
        g4.addWidget(zirve_field_label("Tutar (TL)", "maroon"), 2, 2)
        g4.addWidget(self.spn_tutar, 2, 3)
        g4.setColumnStretch(1, 2)
        g4.setColumnStretch(3, 1)
        root.addLayout(g4)
        root.addWidget(zirve_hline())

        btn_row, btn_f2, btn_f6, btn_esc = zirve_form_bottom_bar(
            "Kaydet / Çık (F2)", "Kaydet / Yeni Fiş (F6)", "Kapat (Esc)"
        )
        btn_f2.clicked.connect(lambda: self.save_fis(close_after=True))
        btn_f6.clicked.connect(lambda: self.save_fis(close_after=False))
        btn_esc.clicked.connect(self.reject)
        root.addLayout(btn_row)

        QtWidgets.QShortcut(QtGui.QKeySequence("F2"), self, lambda: self.save_fis(close_after=True))
        QtWidgets.QShortcut(QtGui.QKeySequence("F6"), self, lambda: self.save_fis(close_after=False))
        self._sync_title()

    def _sync_title(self) -> None:
        self.lbl_title.setText(self.cmb_islem_turu.currentText())

    def _sync_banka_fields(self) -> None:
        bd = self.cmb_banka.currentData()
        if bd:
            self.txt_banka_kod.setText(str(bd.get("kod", "")))
            self.txt_banka_muh.setText(str(bd.get("muhasebe_kodu", "102.01")))

    def save_fis(self, close_after: bool = True) -> int | None:
        bd = self.cmb_banka.currentData()
        tutar = float(self.spn_tutar.value())
        if not bd or tutar <= 0:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Eksik Bilgi", "Banka seçiniz ve sıfırdan büyük tutar giriniz.")
            return None
        tur = str(self.cmb_islem_turu.currentData() or "GIRIS")
        yon = "CIKIS" if tur in ("CIKIS", "HAVALE_GIDEN") else "GIRIS"
        ack = self.txt_aciklama.text().strip() or self.cmb_islem_turu.currentText()
        if self.txt_yapan.text().strip():
            ack = f"{ack} ({self.txt_yapan.text().strip()})"
        hid = self.repo.save_banka_hareketi(
            firma_id=self.firma_id,
            banka_id=int(bd["id"]),
            tarih=self.dt_tarih.date().toString("yyyy-MM-dd"),
            dekont_no=self.txt_evrak_no.text().strip() or "0000000001",
            islem_turu=yon,
            tutar=tutar,
            aciklama=ack,
            cari_id=self.w_cari.current_cari_id(),
            karsi_muh_kodu=self.txt_karsi_muh.text().strip(),
        )
        self.saved_ids.append(int(hid))
        if close_after:
            self.accept()
        else:
            self.spn_tutar.setValue(0.0)
            self.txt_evrak_no.setText(f"{len(self.saved_ids) + 1:010d}")
            self.txt_aciklama.clear()
        return int(hid)


class ZirveTopluFaturaDialog(QtWidgets.QDialog):
    """Zirve Finansman Çoklu Cariye Şablonlu Toplu Fatura Oluşturma Ekranı."""

    def __init__(self, repo: Repository, firma_id: int, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.created_fatura_ids: list[int] = []

        self.setModal(True)
        self.resize(1040, 630)
        self.setWindowTitle("Toplu Fatura Oluşturma — Zirve Finansman")
        self.setStyleSheet(ZIRVE_FORM_DIALOG_QSS)

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(10, 8, 10, 10)
        root.setSpacing(6)

        split = QtWidgets.QSplitter(QtCore.Qt.Horizontal)

        # Sol Şablon Paneli
        left = QtWidgets.QWidget()
        lv = QtWidgets.QVBoxLayout(left)
        lv.setContentsMargins(0, 0, 0, 0)
        lv.setSpacing(6)
        top_l = QtWidgets.QHBoxLayout()
        btn_y_sab = zirve_metal_btn("Yeni Şablon", min_h=24)
        btn_s_sab = zirve_metal_btn("Şablon Sil", min_h=24, primary_blue=True)
        btn_y_sab.clicked.connect(self._add_sablon)
        btn_s_sab.clicked.connect(self._del_sablon)
        top_l.addWidget(btn_y_sab)
        top_l.addWidget(btn_s_sab)
        lv.addLayout(top_l)
        self.lst_sablon = QtWidgets.QListWidget()
        self.lst_sablon.setStyleSheet("QListWidget { background: #FFFFFF; border: 1px solid #8E8E8E; }")
        self.lst_sablon.addItems(["Aylık Hizmet Faturası", "Bakım Sözleşme Faturası"])
        self.lst_sablon.setCurrentRow(0)
        lv.addWidget(self.lst_sablon, 1)
        left.setMaximumWidth(230)
        split.addWidget(left)

        # Sağ Üst (Cariler) + Sağ Alt (Stoklar)
        right = QtWidgets.QWidget()
        rv = QtWidgets.QVBoxLayout(right)
        rv.setContentsMargins(0, 0, 0, 0)
        rv.setSpacing(6)

        c_bar = QtWidgets.QHBoxLayout()
        btn_c_add = zirve_metal_btn("Cari Ekle", min_h=24)
        btn_c_all = zirve_metal_btn("Tümünü Seç", min_h=24)
        btn_c_del = zirve_metal_btn("Satır Sil (Ctrl+Del)", min_h=24)
        btn_c_add.clicked.connect(self._load_cariler)
        btn_c_all.clicked.connect(self._select_all_cariler)
        btn_c_del.clicked.connect(lambda: self._remove_current_row(self.tbl_cariler))
        c_bar.addWidget(btn_c_add)
        c_bar.addWidget(btn_c_all)
        c_bar.addWidget(btn_c_del)
        c_bar.addStretch(1)
        rv.addLayout(c_bar)

        self.tbl_cariler = QtWidgets.QTableWidget(0, 5)
        self.tbl_cariler.setHorizontalHeaderLabels(["Seç", "Cari Kodu", "Cari Adı", "Bakiye", "Para Birimi"])
        self.tbl_cariler.setStyleSheet(ZIRVE_BLUE_GRID_CSS)
        self.tbl_cariler.verticalHeader().setVisible(False)
        self.tbl_cariler.horizontalHeader().setSectionResizeMode(2, QtWidgets.QHeaderView.Stretch)
        self.tbl_cariler.setColumnWidth(0, 45)
        rv.addWidget(self.tbl_cariler, 1)

        s_bar = QtWidgets.QHBoxLayout()
        btn_s_add = zirve_metal_btn("Stok Ekle [F10]", min_h=24)
        btn_s_del = zirve_metal_btn("Satır Sil (Ctrl+Del)", min_h=24)
        btn_s_add.clicked.connect(self._pick_stok)
        btn_s_del.clicked.connect(lambda: self._remove_current_row(self.tbl_stoklar))
        s_bar.addWidget(btn_s_add)
        s_bar.addWidget(btn_s_del)
        s_bar.addStretch(1)
        rv.addLayout(s_bar)

        self.tbl_stoklar = QtWidgets.QTableWidget(0, 6)
        self.tbl_stoklar.setHorizontalHeaderLabels(["Stok Kodu", "Stok Adı", "Birim", "Miktar", "Birim Fiyat", "KDV %"])
        self.tbl_stoklar.setStyleSheet(ZIRVE_BLUE_GRID_CSS)
        self.tbl_stoklar.verticalHeader().setVisible(False)
        self.tbl_stoklar.horizontalHeader().setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
        rv.addWidget(self.tbl_stoklar, 1)

        split.addWidget(right)
        split.setStretchFactor(1, 1)
        root.addWidget(split, 1)
        root.addWidget(zirve_hline())

        # Alt Fatura Oluşturma Çubuğu
        bot = QtWidgets.QHBoxLayout()
        self.cmb_sube = QtWidgets.QComboBox()
        self.cmb_sube.addItems(["1 - MERKEZ"])
        self.cmb_depo = QtWidgets.QComboBox()
        self.cmb_depo.addItems(["MERKEZ"])
        self.dt_tarih = QtWidgets.QDateEdit(QtCore.QDate.currentDate())
        self.dt_tarih.setCalendarPopup(True)
        self.dt_tarih.setDisplayFormat("dd.MM.yyyy")
        self.cmb_fatura_turu = QtWidgets.QComboBox()
        for ad, kod in [
            ("Satış Faturası", "SATIS"),
            ("Satış İade Faturası", "SATIS_IADE"),
            ("Alış Faturası", "ALIS"),
            ("Alış İade Faturası", "ALIS_IADE"),
        ]:
            self.cmb_fatura_turu.addItem(ad, kod)

        btn_create = zirve_metal_btn("Toplu Fatura Oluştur (F3)", min_h=26, primary_blue=True)
        btn_create.clicked.connect(self.create_bulk_invoices)
        btn_close = zirve_metal_btn("Kapat (Esc)", text_color="#8B0000", min_h=26)
        btn_close.clicked.connect(self.reject)

        bot.addWidget(QtWidgets.QLabel("Şube:"))
        bot.addWidget(self.cmb_sube)
        bot.addWidget(QtWidgets.QLabel("Depo:"))
        bot.addWidget(self.cmb_depo)
        bot.addWidget(QtWidgets.QLabel("Fatura Tarihi:"))
        bot.addWidget(self.dt_tarih)
        bot.addWidget(QtWidgets.QLabel("Fatura Türü:"))
        bot.addWidget(self.cmb_fatura_turu)
        bot.addStretch(1)
        bot.addWidget(btn_create)
        bot.addWidget(btn_close)
        root.addLayout(bot)

        QtWidgets.QShortcut(QtGui.QKeySequence("F3"), self, self.create_bulk_invoices)
        QtWidgets.QShortcut(QtGui.QKeySequence("F10"), self, self._pick_stok)
        self._load_cariler()

    def _add_sablon(self) -> None:
        self.lst_sablon.addItem(f"Özel Şablon #{self.lst_sablon.count() + 1}")

    def _del_sablon(self) -> None:
        r = self.lst_sablon.currentRow()
        if r >= 0:
            self.lst_sablon.takeItem(r)

    def _load_cariler(self) -> None:
        rows = self.repo.list_cariler(self.firma_id)
        self.tbl_cariler.setRowCount(len(rows))
        for i, c in enumerate(rows):
            chk = QtWidgets.QTableWidgetItem()
            chk.setCheckState(QtCore.Qt.Checked if i < 2 else QtCore.Qt.Unchecked)
            chk.setData(QtCore.Qt.UserRole, c)
            self.tbl_cariler.setItem(i, 0, chk)
            self.tbl_cariler.setItem(i, 1, QtWidgets.QTableWidgetItem(str(c["kod"])))
            self.tbl_cariler.setItem(i, 2, QtWidgets.QTableWidgetItem(str(c["unvan"])))
            self.tbl_cariler.setItem(i, 3, QtWidgets.QTableWidgetItem(fmt_money(c.get("bakiye", 0.0))))
            self.tbl_cariler.setItem(i, 4, QtWidgets.QTableWidgetItem(str(c.get("para_birimi") or "TRY")))

    def _select_all_cariler(self) -> None:
        for i in range(self.tbl_cariler.rowCount()):
            it = self.tbl_cariler.item(i, 0)
            if it:
                it.setCheckState(QtCore.Qt.Checked)

    @staticmethod
    def _remove_current_row(tbl: QtWidgets.QTableWidget) -> None:
        r = tbl.currentRow()
        if r >= 0:
            tbl.removeRow(r)

    def _pick_stok(self) -> None:
        dlg = ErpStokPickerDialog(self.repo, self.firma_id, profil="LOGO_TIGER", parent=self)
        if dlg.exec_() == QtWidgets.QDialog.Accepted and dlg.secilen_stok:
            self.add_stok_row(dlg.secilen_stok)

    def add_stok_row(self, st: dict[str, Any], miktar: float = 1.0) -> None:
        r = self.tbl_stoklar.rowCount()
        self.tbl_stoklar.insertRow(r)
        it0 = QtWidgets.QTableWidgetItem(str(st["kod"]))
        it0.setData(QtCore.Qt.UserRole, st)
        self.tbl_stoklar.setItem(r, 0, it0)
        self.tbl_stoklar.setItem(r, 1, QtWidgets.QTableWidgetItem(str(st["ad"])))
        self.tbl_stoklar.setItem(r, 2, QtWidgets.QTableWidgetItem(str(st.get("birim") or "Adet")))
        self.tbl_stoklar.setItem(r, 3, QtWidgets.QTableWidgetItem(f"{miktar:.2f}"))
        self.tbl_stoklar.setItem(r, 4, QtWidgets.QTableWidgetItem(f"{float(st.get('satis_fiyati') or 0.0):.2f}"))
        self.tbl_stoklar.setItem(r, 5, QtWidgets.QTableWidgetItem(f"{float(st.get('kdv_orani') or 20.0):.0f}"))

    def create_bulk_invoices(self) -> list[int]:
        kalemler: list[dict[str, Any]] = []
        for r in range(self.tbl_stoklar.rowCount()):
            kod = self.tbl_stoklar.item(r, 0).text().strip() if self.tbl_stoklar.item(r, 0) else ""
            if not kod:
                continue
            st = self.tbl_stoklar.item(r, 0).data(QtCore.Qt.UserRole)
            mik = float((self.tbl_stoklar.item(r, 3).text() if self.tbl_stoklar.item(r, 3) else "1").replace(",", ".") or 1.0)
            fiy = float((self.tbl_stoklar.item(r, 4).text() if self.tbl_stoklar.item(r, 4) else "0").replace(",", ".") or 0.0)
            kdv = float((self.tbl_stoklar.item(r, 5).text() if self.tbl_stoklar.item(r, 5) else "20").replace(",", ".") or 20.0)
            kalemler.append(
                {
                    "stok_id": int(st["id"]) if isinstance(st, dict) else None,
                    "stok_kodu": kod,
                    "stok_adi": self.tbl_stoklar.item(r, 1).text() if self.tbl_stoklar.item(r, 1) else kod,
                    "miktar": mik,
                    "birim": self.tbl_stoklar.item(r, 2).text() if self.tbl_stoklar.item(r, 2) else "Adet",
                    "birim_fiyat": fiy,
                    "iskonto_orani": 0.0,
                    "kdv_orani": kdv,
                }
            )
        if not kalemler:
            return []

        created: list[int] = []
        tur = str(self.cmb_fatura_turu.currentData() or "SATIS")
        tarih = self.dt_tarih.date().toString("yyyy-MM-dd")
        depo = self.cmb_depo.currentText() or "MERKEZ"
        sab_ad = self.lst_sablon.currentItem().text() if self.lst_sablon.currentItem() else "Toplu Fatura"
        for i in range(self.tbl_cariler.rowCount()):
            it = self.tbl_cariler.item(i, 0)
            if not it or it.checkState() != QtCore.Qt.Checked:
                continue
            cari = it.data(QtCore.Qt.UserRole)
            if not isinstance(cari, dict):
                continue
            fno = self.repo.next_fatura_no(self.firma_id, prefix="TPL2026")
            fid = self.repo.save_fatura(
                firma_id=self.firma_id,
                fatura_no=fno,
                fatura_turu=tur,
                tarih=tarih,
                cari_id=int(cari["id"]),
                kalemler=kalemler,
                aciklama=f"Toplu Fatura ({sab_ad})",
                depo_kodu=depo,
            )
            created.append(int(fid))
        self.created_fatura_ids = created
        if created:
            self.accept()
        return created


class ZirveSiparisRaporDialog(QtWidgets.QDialog):
    """Zirve Finansman 8 Raporlu Sipariş Raporları ve Filtre Merkezi."""

    _RAPORLAR = [
        "1 - Siparişlerin Dökümü",
        "2 - Stok Kartlarına Göre Siparişler",
        "3 - Cari Hesap Kartlarına Göre Siparişler",
        "4 - Sipariş Durum Raporu",
        "5 - Verilen Sipariş İşlemleri Listesi",
        "6 - Alınan Sipariş İşlemleri Listesi",
        "7 - Teslim Edilmemiş Siparişler Listesi",
        "8 - Teslim Alınmamış Siparişler Listesi",
    ]

    def __init__(self, repo: Repository, firma_id: int, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.setModal(True)
        self.resize(1040, 630)
        self.setWindowTitle("Sipariş Raporları — Zirve Finansman")
        self.setStyleSheet(ZIRVE_FORM_DIALOG_QSS)

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(10, 8, 10, 10)
        root.setSpacing(6)

        top_split = QtWidgets.QSplitter(QtCore.Qt.Horizontal)

        # Sol: RAPOR SEÇİMİ
        grp_r = QtWidgets.QGroupBox("RAPOR SEÇİMİ")
        grp_r.setStyleSheet("QGroupBox { color: #000080; }")
        rv = QtWidgets.QVBoxLayout(grp_r)
        self.rapor_radios: list[QtWidgets.QRadioButton] = []
        for idx, ad in enumerate(self._RAPORLAR):
            rb = QtWidgets.QRadioButton(ad)
            if idx == 0:
                rb.setChecked(True)
            self.rapor_radios.append(rb)
            rv.addWidget(rb)
        rv.addStretch(1)
        grp_r.setMinimumWidth(285)
        top_split.addWidget(grp_r)

        # Sağ: RAPOR FİLTRELERİ + SONUÇ TABLOSU
        right = QtWidgets.QWidget()
        rgv = QtWidgets.QVBoxLayout(right)
        rgv.setContentsMargins(0, 0, 0, 0)
        rgv.setSpacing(6)

        grp_f = QtWidgets.QGroupBox("RAPOR FİLTRELERİ")
        fg = QtWidgets.QGridLayout(grp_f)
        fg.setSpacing(6)

        self.dt_bas = QtWidgets.QDateEdit(QtCore.QDate(2026, 1, 1))
        self.dt_bas.setCalendarPopup(True)
        self.dt_bas.setDisplayFormat("dd.MM.yyyy")
        self.dt_bit = QtWidgets.QDateEdit(QtCore.QDate(2026, 12, 31))
        self.dt_bit.setCalendarPopup(True)
        self.dt_bit.setDisplayFormat("dd.MM.yyyy")

        self.chk_alinan = QtWidgets.QCheckBox("Alınan Siparişler")
        self.chk_alinan.setChecked(True)
        self.chk_verilen = QtWidgets.QCheckBox("Verilen Siparişler")
        self.chk_verilen.setChecked(True)
        self.txt_cari_bas = QtWidgets.QLineEdit()
        self.txt_cari_bas.setPlaceholderText("Başlangıç Cari Kodu / Adı")
        self.txt_cari_bit = QtWidgets.QLineEdit()
        self.txt_cari_bit.setPlaceholderText("Bitiş Cari Kodu")
        self.cmb_depo = QtWidgets.QComboBox()
        self.cmb_depo.addItem("<-- Hepsi -->", "")
        for d in self.repo.list_depolar(self.firma_id):
            self.cmb_depo.addItem(f"[{d['kod']}] {d['ad']}", d["kod"])

        fg.addWidget(QtWidgets.QLabel("Başlangıç Tarihi:"), 0, 0)
        fg.addWidget(self.dt_bas, 0, 1)
        fg.addWidget(QtWidgets.QLabel("Bitiş Tarihi:"), 0, 2)
        fg.addWidget(self.dt_bit, 0, 3)
        fg.addWidget(self.chk_alinan, 0, 4)
        fg.addWidget(self.chk_verilen, 0, 5)

        fg.addWidget(QtWidgets.QLabel("Cari Kodu / Arama:"), 1, 0)
        fg.addWidget(self.txt_cari_bas, 1, 1, 1, 2)
        fg.addWidget(QtWidgets.QLabel("Depo:"), 1, 3)
        fg.addWidget(self.cmb_depo, 1, 4, 1, 2)
        rgv.addWidget(grp_f)

        self.tbl_rapor = QtWidgets.QTableWidget(0, 7)
        self.tbl_rapor.setHorizontalHeaderLabels(["Tarih", "Belge No", "Sipariş Türü", "Cari Ünvanı", "Depo", "Net Toplam", "Durum"])
        self.tbl_rapor.setStyleSheet(ZIRVE_BLUE_GRID_CSS)
        self.tbl_rapor.verticalHeader().setVisible(False)
        self.tbl_rapor.horizontalHeader().setSectionResizeMode(3, QtWidgets.QHeaderView.Stretch)
        rgv.addWidget(self.tbl_rapor, 1)

        top_split.addWidget(right)
        top_split.setStretchFactor(1, 1)
        root.addWidget(top_split, 1)

        bot = QtWidgets.QHBoxLayout()
        btn_show = zirve_metal_btn("Raporu Hazırla (F2)", min_h=26, primary_blue=True)
        btn_clr = zirve_metal_btn("Filtreleri Temizle", min_h=26)
        btn_csv = zirve_metal_btn("Excel / CSV", min_h=26)
        btn_esc = zirve_metal_btn("Kapat (Esc)", text_color="#8B0000", min_h=26)
        btn_show.clicked.connect(self.run_report)
        btn_clr.clicked.connect(self.clear_filters)
        btn_csv.clicked.connect(self._export_csv)
        btn_esc.clicked.connect(self.reject)
        bot.addWidget(btn_show)
        bot.addWidget(btn_clr)
        bot.addWidget(btn_csv)
        bot.addStretch(1)
        bot.addWidget(btn_esc)
        root.addLayout(bot)

        QtWidgets.QShortcut(QtGui.QKeySequence("F2"), self, self.run_report)
        self.run_report()

    def clear_filters(self) -> None:
        self.dt_bas.setDate(QtCore.QDate(2026, 1, 1))
        self.dt_bit.setDate(QtCore.QDate(2026, 12, 31))
        self.chk_alinan.setChecked(True)
        self.chk_verilen.setChecked(True)
        self.txt_cari_bas.clear()
        self.txt_cari_bit.clear()
        self.cmb_depo.setCurrentIndex(0)
        self.run_report()

    def run_report(self) -> int:
        bas = self.dt_bas.date().toString("yyyy-MM-dd")
        bit = self.dt_bit.date().toString("yyyy-MM-dd")
        depo = str(self.cmb_depo.currentData() or "")
        q = self.txt_cari_bas.text().strip()
        rows = [
            r
            for r in self.repo.list_irsaliye_siparis(self.firma_id)
            if "SIPARIS" in str(r.get("belge_kategorisi") or "").upper()
        ]
        sel_idx = next((i for i, rb in enumerate(self.rapor_radios) if rb.isChecked()), 0)
        filtered: list[dict[str, Any]] = []
        for r in rows:
            t = str(r.get("tarih") or "")
            if bas and t < bas:
                continue
            if bit and t > bit:
                continue
            kat = str(r.get("belge_kategorisi") or "").upper()
            if sel_idx == 4 and kat != "SIPARIS_VERILEN":
                continue
            if sel_idx == 5 and kat != "SIPARIS_ALINAN":
                continue
            if not self.chk_alinan.isChecked() and kat == "SIPARIS_ALINAN":
                continue
            if not self.chk_verilen.isChecked() and kat == "SIPARIS_VERILEN":
                continue
            if depo and str(r.get("depo_kodu") or "") != depo:
                continue
            if q and not smart_match(q, r.get("belge_no"), r.get("cari_kodu"), r.get("cari_unvan")):
                continue
            if sel_idx in (6, 7) and str(r.get("durum") or "").upper() == "FATURALASTI":
                continue
            filtered.append(r)

        self.tbl_rapor.setRowCount(len(filtered))
        for i, r in enumerate(filtered):
            vals = [
                r.get("tarih") or "",
                r.get("belge_no") or "",
                r.get("belge_kategorisi") or "",
                f"{r.get('cari_kodu', '')} - {r.get('cari_unvan', '')}",
                r.get("depo_kodu") or "MERKEZ",
                fmt_money(r.get("genel_toplam") or 0.0),
                r.get("durum") or "ACIK",
            ]
            for j, v in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(str(v))
                if j == 5:
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                self.tbl_rapor.setItem(i, j, it)
        return len(filtered)

    def _export_csv(self) -> None:
        from zirvepardus.ui.erp_forms.erp_ux_helpers import export_table_to_csv

        export_table_to_csv(self.tbl_rapor, "zirve_siparis_raporu", parent=self)


class ZirveMuavinTabWidget(QtWidgets.QWidget):
    """Zirve Genel Muhasebe Muavin Defteri Sekmesi (genel muhasebe 1.png)."""

    def __init__(
        self,
        repo: Repository,
        firma_id: int,
        on_goto_mizan: Callable[[], None] | None = None,
        on_goto_fis_list: Callable[[], None] | None = None,
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.setStyleSheet(ZIRVE_CLASSIC_PAGE_CSS)

        vbox = QtWidgets.QVBoxLayout(self)
        vbox.setContentsMargins(6, 6, 6, 6)
        vbox.setSpacing(6)

        # Üst Filtre & Hızlı İşlemler Satırı (genel muhasebe 1.png)
        top_row = QtWidgets.QHBoxLayout()
        flt_grp = QtWidgets.QGroupBox("Hesap Tipi ve Muavin Filtreleri")
        flt_grp.setStyleSheet("QGroupBox { border: 1px solid #BDBDBD; margin-top: 8px; padding-top: 8px; font-weight: bold; color: #000080; }")
        fg = QtWidgets.QGridLayout(flt_grp)
        fg.setSpacing(5)

        self.rb_detay = QtWidgets.QRadioButton("Detay Hesaplar")
        self.rb_ana = QtWidgets.QRadioButton("Ana Hesaplar")
        self.rb_tumu = QtWidgets.QRadioButton("Tüm Hesaplar")
        self.rb_detay.setChecked(True)

        self.txt_hesap_kod = QtWidgets.QLineEdit()
        self.txt_hesap_kod.setPlaceholderText("Hesap Kodu (boş = tüm hareketli hesaplar)")
        self.dt_bas = QtWidgets.QDateEdit(QtCore.QDate(2026, 1, 1))
        self.dt_bas.setCalendarPopup(True)
        self.dt_bas.setDisplayFormat("dd.MM.yyyy")
        self.dt_bit = QtWidgets.QDateEdit(QtCore.QDate(2026, 12, 31))
        self.dt_bit.setCalendarPopup(True)
        self.dt_bit.setDisplayFormat("dd.MM.yyyy")
        self.cmb_ba_filtre = QtWidgets.QComboBox()
        self.cmb_ba_filtre.addItems(["Tümü", "Borçlu", "Alacaklı"])
        self.txt_evrak_ara = QtWidgets.QLineEdit()
        self.txt_evrak_ara.setPlaceholderText("Evrak No F4")
        self.txt_ack_ara = QtWidgets.QLineEdit()
        self.txt_ack_ara.setPlaceholderText("Açıklama F6")

        h_tip = QtWidgets.QHBoxLayout()
        h_tip.addWidget(self.rb_detay)
        h_tip.addWidget(self.rb_ana)
        h_tip.addWidget(self.rb_tumu)
        h_tip.addStretch(1)

        fg.addLayout(h_tip, 0, 0, 1, 4)
        fg.addWidget(QtWidgets.QLabel("Hesap Kodu (F1):"), 1, 0)
        fg.addWidget(attach_hesap_picker(self.txt_hesap_kod, repo, firma_id, self), 1, 1, 1, 3)
        fg.addWidget(QtWidgets.QLabel("Başlangıç:"), 2, 0)
        fg.addWidget(self.dt_bas, 2, 1)
        fg.addWidget(QtWidgets.QLabel("Bitiş:"), 2, 2)
        fg.addWidget(self.dt_bit, 2, 3)
        fg.addWidget(QtWidgets.QLabel("Borç / Alacak:"), 3, 0)
        fg.addWidget(self.cmb_ba_filtre, 3, 1)
        fg.addWidget(QtWidgets.QLabel("Evrak / Açıklama:"), 3, 2)
        w_ea = QtWidgets.QWidget()
        h_ea = QtWidgets.QHBoxLayout(w_ea)
        h_ea.setContentsMargins(0, 0, 0, 0)
        h_ea.setSpacing(4)
        h_ea.addWidget(self.txt_evrak_ara)
        h_ea.addWidget(self.txt_ack_ara)
        fg.addWidget(w_ea, 3, 3)
        top_row.addWidget(flt_grp, 1)

        # Sağ Hızlı İşlem Butonları (genel muhasebe 1.png 3x4 metalik küme)
        act_grp = QtWidgets.QGroupBox("Muavin İşlemleri")
        act_grp.setStyleSheet("QGroupBox { border: 1px solid #BDBDBD; margin-top: 8px; padding-top: 8px; font-weight: bold; color: #111111; }")
        ag = QtWidgets.QGridLayout(act_grp)
        ag.setSpacing(4)
        btn_yen = zirve_metal_btn("Muavin Yenile (F2)", min_h=23, primary_blue=True)
        btn_xls = zirve_metal_btn("Excel (Ctrl+Shift+L)", min_h=23)
        btn_miz = zirve_metal_btn("Mizan (Alt+M)", min_h=23)
        btn_fis = zirve_metal_btn("Fiş Düzeltme F3", min_h=23)
        btn_babs = zirve_metal_btn("Ba/Bs F7", min_h=23)
        btn_aylik = zirve_metal_btn("Aylık Özet F5", min_h=23)
        btn_yen.clicked.connect(self.refresh_muavin)
        btn_xls.clicked.connect(self._export_csv)
        btn_aylik.clicked.connect(self._open_aylik_ozet)
        if on_goto_mizan:
            btn_miz.clicked.connect(on_goto_mizan)
        if on_goto_fis_list:
            btn_fis.clicked.connect(on_goto_fis_list)
        ag.addWidget(btn_fis, 0, 0)
        ag.addWidget(btn_babs, 0, 1)
        ag.addWidget(btn_yen, 0, 2)
        ag.addWidget(btn_aylik, 1, 0)
        ag.addWidget(btn_miz, 1, 1)
        ag.addWidget(btn_xls, 1, 2)
        top_row.addWidget(act_grp)
        vbox.addLayout(top_row)

        self.tbl_muavin = QtWidgets.QTableWidget(0, 10)
        self.tbl_muavin.setHorizontalHeaderLabels(
            ["Fiş Tarihi", "Tür", "Fiş Numarası", "Yev. No", "Hesap Kodu", "Evrak No", "Açıklama", "Borç Tutarı", "Alacak Tutarı", "Bakiye (B/A)"]
        )
        self.tbl_muavin.setStyleSheet(ZIRVE_SILVER_GRID_CSS)
        self.tbl_muavin.verticalHeader().setVisible(False)
        self.tbl_muavin.horizontalHeader().setSectionResizeMode(6, QtWidgets.QHeaderView.Stretch)
        vbox.addWidget(self.tbl_muavin, 1)

        self.lbl_muavin_ozet = QtWidgets.QLabel("Dönem Toplamı — Borç: 0,00 ₺  |  Alacak: 0,00 ₺  |  Bakiye: 0,00 ₺")
        self.lbl_muavin_ozet.setStyleSheet(
            "background: #F0F0F0; border: 1px solid #BDBDBD; "
            "padding: 5px 12px; font-weight: bold; font-size: 11px; color: #8B0000;"
        )
        vbox.addWidget(self.lbl_muavin_ozet)

        self.txt_hesap_kod.returnPressed.connect(self.refresh_muavin)
        self.txt_evrak_ara.textChanged.connect(self.refresh_muavin)
        self.txt_ack_ara.textChanged.connect(self.refresh_muavin)
        self.cmb_ba_filtre.currentIndexChanged.connect(self.refresh_muavin)

    def refresh_muavin(self) -> int:
        bas = self.dt_bas.date().toString("yyyy-MM-dd")
        bit = self.dt_bit.date().toString("yyyy-MM-dd")
        kod = self.txt_hesap_kod.text().strip()
        if kod:
            rows = self.repo.get_muavin(self.firma_id, kod, bas_tarih=bas, bit_tarih=bit)
        else:
            rows = []
            for h in self.repo.list_hesap_plani(self.firma_id, sadece_detay=True):
                if float(h.get("toplam_borc") or 0.0) > 0 or float(h.get("toplam_alacak") or 0.0) > 0:
                    rows.extend(self.repo.get_muavin(self.firma_id, str(h["kod"]), bas_tarih=bas, bit_tarih=bit))

        ev_q = self.txt_evrak_ara.text().strip()
        ack_q = self.txt_ack_ara.text().strip()
        ba = self.cmb_ba_filtre.currentText()
        filtered: list[dict[str, Any]] = []
        for r in rows:
            if ev_q and not smart_match(ev_q, r.get("evrak_no"), r.get("fis_no")):
                continue
            if ack_q and not smart_match(ack_q, r.get("aciklama"), r.get("hesap_kodu"), r.get("hesap_adi")):
                continue
            if ba == "Borçlu" and float(r.get("borc") or 0.0) <= 0:
                continue
            if ba == "Alacaklı" and float(r.get("alacak") or 0.0) <= 0:
                continue
            filtered.append(r)

        self.tbl_muavin.setRowCount(len(filtered))
        tot_b = tot_a = 0.0
        for i, r in enumerate(filtered):
            b = float(r.get("borc") or 0.0)
            a = float(r.get("alacak") or 0.0)
            tot_b += b
            tot_a += a
            vals = [
                r.get("tarih") or "",
                r.get("fis_turu") or "",
                str(r.get("fis_no") or ""),
                str(r.get("yevmiye_no") or ""),
                str(r.get("hesap_kodu") or ""),
                str(r.get("evrak_no") or ""),
                str(r.get("aciklama") or ""),
                fmt_money(b),
                fmt_money(a),
                f"{fmt_money(r.get('bakiye') or 0.0)} {r.get('bakiye_yonu') or ''}".strip(),
            ]
            for j, v in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(v)
                if j >= 7:
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                self.tbl_muavin.setItem(i, j, it)

        fark = round(tot_b - tot_a, 2)
        yon = "B" if fark > 0.004 else ("A" if fark < -0.004 else "-")
        self.lbl_muavin_ozet.setText(
            f"Dönem Toplamı ({len(filtered)} satır) — Borç: {fmt_money(tot_b)} ₺  |  "
            f"Alacak: {fmt_money(tot_a)} ₺  |  Bakiye: {fmt_money(abs(fark))} ₺ ({yon})"
        )
        return len(filtered)

    def _export_csv(self) -> None:
        from zirvepardus.ui.erp_forms.erp_ux_helpers import export_table_to_csv

        export_table_to_csv(self.tbl_muavin, "zirve_muavin_defteri", parent=self)

    def _open_aylik_ozet(self) -> None:
        dlg = ZirveAylikOzetDialog(
            self.repo,
            self.firma_id,
            default_hesap_kodu=self.txt_hesap_kod.text().strip(),
            parent=self,
        )
        dlg.exec_()


class ZirveCariOdemeTahsilatDialog(QtWidgets.QDialog):
    """Gerçek Zirve Finansman Cari Ödeme / Tahsilat Fişi (zirve/cari/Ekran görüntüsü 2026-12-02 122145.png)."""

    def __init__(
        self,
        repo: Repository,
        firma_id: int,
        default_tur: str = "ODEME",
        default_cari: dict[str, Any] | None = None,
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.saved_ids: list[int] = []
        self._tur = "TAHSILAT" if str(default_tur).upper() == "TAHSILAT" else "ODEME"

        self.setModal(True)
        self.setMinimumSize(940, 410)
        self.resize(960, 430)
        self.setWindowTitle("CARİ FİŞİ — Zirve Finansman")
        self.setStyleSheet(ZIRVE_FORM_DIALOG_QSS)

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(14, 8, 14, 10)
        root.setSpacing(6)

        hdr = QtWidgets.QHBoxLayout()
        hdr.addStretch(1)
        self.lbl_title = zirve_form_title("Cari Tahsilat Fişi" if self._tur == "TAHSILAT" else "Cari Ödeme fişi")
        hdr.addWidget(self.lbl_title)
        hdr.addStretch(1)
        self.cmb_tur = QtWidgets.QComboBox()
        self.cmb_tur.addItem("Cari Ödeme Fişi", "ODEME")
        self.cmb_tur.addItem("Cari Tahsilat Fişi", "TAHSILAT")
        self.cmb_tur.setCurrentIndex(1 if self._tur == "TAHSILAT" else 0)
        self.cmb_tur.currentIndexChanged.connect(
            lambda: self.lbl_title.setText("Cari Tahsilat Fişi" if self.cmb_tur.currentData() == "TAHSILAT" else "Cari Ödeme fişi")
        )
        hdr.addWidget(self.cmb_tur)
        root.addLayout(hdr)
        root.addWidget(zirve_hline())

        g1 = QtWidgets.QGridLayout()
        g1.setHorizontalSpacing(8)
        g1.setVerticalSpacing(5)
        self.dt_tarih = QtWidgets.QDateEdit(QtCore.QDate.currentDate())
        self.dt_tarih.setCalendarPopup(True)
        self.dt_tarih.setDisplayFormat("dd.MM.yyyy")
        self.txt_evrak_no = QtWidgets.QLineEdit("0000000001")
        self.cmb_ent_kodu = QtWidgets.QComboBox()
        self.cmb_ent_kodu.addItems(["1", "2"])
        self.tm_saat = QtWidgets.QTimeEdit(QtCore.QTime.currentTime())
        self.tm_saat.setDisplayFormat("HH:mm:ss")
        self.cmb_sube = QtWidgets.QComboBox()
        self.cmb_sube.addItems(["1 - MERKEZ", "2 - ŞUBE"])
        self.txt_satici = QtWidgets.QLineEdit()
        self.txt_ozel_kod1 = QtWidgets.QLineEdit()
        self.txt_ozel_kod2 = QtWidgets.QLineEdit()
        self.txt_departman = QtWidgets.QLineEdit("MERKEZ")
        self.txt_kamp_kodu = QtWidgets.QLineEdit()

        g1.addWidget(zirve_field_label("Tarih"), 0, 0)
        g1.addWidget(self.dt_tarih, 0, 1)
        g1.addWidget(zirve_field_label("Evrak No"), 0, 2)
        g1.addWidget(self.txt_evrak_no, 0, 3)
        g1.addWidget(zirve_field_label("Ent. Kodu"), 0, 4)
        g1.addWidget(self.cmb_ent_kodu, 0, 5)
        g1.addWidget(zirve_metal_btn("Özel Kod 1", min_h=22), 0, 6)
        g1.addWidget(self.txt_ozel_kod1, 0, 7)
        g1.addWidget(zirve_metal_btn("Özel Kod 2", min_h=22), 0, 8)
        g1.addWidget(self.txt_ozel_kod2, 0, 9)

        g1.addWidget(zirve_field_label("Saat"), 1, 0)
        g1.addWidget(self.tm_saat, 1, 1)
        g1.addWidget(zirve_field_label("Şube"), 1, 2)
        g1.addWidget(self.cmb_sube, 1, 3)
        g1.addWidget(zirve_field_label("Satıcı"), 1, 4)
        g1.addWidget(self.txt_satici, 1, 5)
        g1.addWidget(zirve_metal_btn("Departman 3", min_h=22), 1, 6)
        g1.addWidget(self.txt_departman, 1, 7)
        g1.addWidget(zirve_metal_btn("Kamp. Kodu 4", min_h=22), 1, 8)
        g1.addWidget(self.txt_kamp_kodu, 1, 9)
        root.addLayout(g1)
        root.addWidget(zirve_hline())

        g2 = QtWidgets.QGridLayout()
        g2.setHorizontalSpacing(8)
        g2.setVerticalSpacing(5)
        self.w_cari = ErpCariKodWidget(repo, firma_id, profil="KLASIK", allow_empty=False, parent=self)
        if default_cari:
            self.w_cari.apply_cari(default_cari)
        else:
            cariler = repo.list_cariler(firma_id)
            if cariler:
                self.w_cari.apply_cari(cariler[0])
        self.cmb_cari_sube = QtWidgets.QComboBox()
        self.cmb_cari_sube.addItems(["", "MERKEZ", "ŞUBE"])
        self.txt_cari_muh = QtWidgets.QLineEdit("120.01")
        self.txt_cari_muh.setMinimumWidth(78)

        g2.addWidget(zirve_field_label("Cari Unvanı", "blue"), 0, 0)
        g2.addWidget(self.w_cari, 0, 1, 1, 2)
        g2.addWidget(zirve_field_label("Cari Şube", "blue"), 0, 3)
        g2.addWidget(self.cmb_cari_sube, 0, 4)
        g2.addWidget(zirve_field_label("M. Kodu (F1)", "blue"), 0, 5)
        g2.addWidget(attach_hesap_picker(self.txt_cari_muh, repo, firma_id, self), 0, 6)

        self.cmb_kasa = QtWidgets.QComboBox()
        self.txt_kasa_kod = QtWidgets.QLineEdit()
        self.txt_kasa_kod.setReadOnly(True)
        self.txt_kasa_dvz = QtWidgets.QLineEdit("TL")
        self.txt_kasa_dvz.setReadOnly(True)
        self.txt_kasa_muh = QtWidgets.QLineEdit("100.01")
        self.txt_kasa_muh.setMinimumWidth(78)
        for k in repo.list_kasalar(firma_id):
            self.cmb_kasa.addItem(str(k["ad"]), k)
        self.cmb_kasa.currentIndexChanged.connect(self._sync_kasa)
        self._sync_kasa()

        g2.addWidget(zirve_field_label("Kasa Adı"), 1, 0)
        g2.addWidget(self.cmb_kasa, 1, 1)
        g2.addWidget(zirve_field_label("Kasa Kodu"), 1, 2)
        g2.addWidget(self.txt_kasa_kod, 1, 3)
        g2.addWidget(zirve_field_label("Dvz. Cinsi"), 1, 4)
        g2.addWidget(self.txt_kasa_dvz, 1, 5)
        g2.addWidget(attach_hesap_picker(self.txt_kasa_muh, repo, firma_id, self), 1, 6)
        g2.setColumnStretch(1, 2)
        root.addLayout(g2)
        root.addWidget(zirve_hline())

        g3 = QtWidgets.QHBoxLayout()
        self.cmb_doviz = QtWidgets.QComboBox()
        self.cmb_doviz.addItems(["TL", "USD", "EUR"])
        g3.addStretch(1)
        g3.addWidget(zirve_field_label("İşlem Dvz. Cinsi"))
        g3.addWidget(self.cmb_doviz)
        g3.addStretch(2)
        root.addLayout(g3)
        root.addWidget(zirve_hline())

        g4 = QtWidgets.QGridLayout()
        g4.setHorizontalSpacing(8)
        g4.setVerticalSpacing(6)
        self.txt_aciklama = QtWidgets.QLineEdit()
        self.txt_yapan = QtWidgets.QLineEdit()
        self.spn_tutar = QtWidgets.QDoubleSpinBox()
        self.spn_tutar.setRange(0.0, 999_999_999.0)
        self.spn_tutar.setDecimals(2)
        self.spn_tutar.setGroupSeparatorShown(True)
        self.spn_tutar.setStyleSheet("font-size: 12px; font-weight: bold; color: #8B0000;")

        g4.addWidget(zirve_field_label("Açıklama", "maroon"), 0, 0)
        g4.addWidget(self.txt_aciklama, 0, 1, 1, 3)
        g4.addWidget(zirve_field_label("Tahsilatı / Ödemeyi Yapan", "maroon"), 1, 0)
        g4.addWidget(self.txt_yapan, 1, 1, 1, 3)
        g4.addWidget(zirve_field_label("Tutar (TL)", "maroon"), 2, 2)
        g4.addWidget(self.spn_tutar, 2, 3)
        g4.setColumnStretch(1, 2)
        g4.setColumnStretch(3, 1)
        root.addLayout(g4)
        root.addWidget(zirve_hline())

        btn_row, btn_f2, btn_f6, btn_esc = zirve_form_bottom_bar("Kaydet / Çık (F2)", "Kaydet / Yeni Fiş (F6)", "Kapat (Esc)")
        btn_f2.clicked.connect(lambda: self.save_fis(close_after=True))
        btn_f6.clicked.connect(lambda: self.save_fis(close_after=False))
        btn_esc.clicked.connect(self.reject)
        root.addLayout(btn_row)

        QtWidgets.QShortcut(QtGui.QKeySequence("F2"), self, lambda: self.save_fis(close_after=True))
        QtWidgets.QShortcut(QtGui.QKeySequence("F6"), self, lambda: self.save_fis(close_after=False))

    def _sync_kasa(self) -> None:
        kd = self.cmb_kasa.currentData()
        if kd:
            self.txt_kasa_kod.setText(str(kd.get("kod", "")))
            self.txt_kasa_dvz.setText(str(kd.get("para_birimi", "TL")))
            self.txt_kasa_muh.setText(str(kd.get("muhasebe_kodu", "100.01")))

    def save_fis(self, close_after: bool = True) -> int | None:
        cid = self.w_cari.current_cari_id()
        kd = self.cmb_kasa.currentData()
        tutar = float(self.spn_tutar.value())
        if not cid or not kd or tutar <= 0:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Eksik Bilgi", "Cari, kasa ve sıfırdan büyük tutar giriniz.")
            return None
        tur = str(self.cmb_tur.currentData() or "ODEME")
        yon = "GIRIS" if tur == "TAHSILAT" else "CIKIS"
        ack = self.txt_aciklama.text().strip() or ("Cari Tahsilat Fişi" if yon == "GIRIS" else "Cari Ödeme Fişi")
        if self.txt_yapan.text().strip():
            ack = f"{ack} ({self.txt_yapan.text().strip()})"
        hid = self.repo.save_kasa_hareketi(
            firma_id=self.firma_id,
            kasa_id=int(kd["id"]),
            tarih=self.dt_tarih.date().toString("yyyy-MM-dd"),
            makbuz_no=self.txt_evrak_no.text().strip() or "0000000001",
            islem_yonu=yon,
            tutar=tutar,
            aciklama=ack,
            cari_id=int(cid),
            karsi_muh_kodu=self.txt_cari_muh.text().strip(),
            satici_kodu=self.txt_satici.text().strip(),
        )
        self.saved_ids.append(int(hid))
        if close_after:
            self.accept()
        else:
            self.spn_tutar.setValue(0.0)
            self.txt_evrak_no.setText(f"{len(self.saved_ids) + 1:010d}")
            self.txt_aciklama.clear()
        return int(hid)


class ZirveCariVirmanDialog(QtWidgets.QDialog):
    """Gerçek Zirve Finansman Cari Virman Fişi (zirve/cari/Ekran görüntüsü 2026-12-02 122249.png)."""

    def __init__(
        self,
        repo: Repository,
        firma_id: int,
        default_cari: dict[str, Any] | None = None,
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.saved_ids: list[int] = []

        self.setModal(True)
        self.setMinimumSize(940, 420)
        self.resize(960, 440)
        self.setWindowTitle("CARİ VİRMAN — Zirve Finansman")
        self.setStyleSheet(ZIRVE_FORM_DIALOG_QSS)

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(14, 8, 14, 10)
        root.setSpacing(6)
        root.addWidget(zirve_form_title("Virman Fişi"))
        root.addWidget(zirve_hline())

        g1 = QtWidgets.QGridLayout()
        g1.setHorizontalSpacing(8)
        g1.setVerticalSpacing(5)
        self.dt_tarih = QtWidgets.QDateEdit(QtCore.QDate.currentDate())
        self.dt_tarih.setCalendarPopup(True)
        self.dt_tarih.setDisplayFormat("dd.MM.yyyy")
        self.tm_saat = QtWidgets.QTimeEdit(QtCore.QTime.currentTime())
        self.tm_saat.setDisplayFormat("HH:mm:ss")
        self.txt_evrak_no = QtWidgets.QLineEdit("0000000001")
        self.cmb_ent_kodu = QtWidgets.QComboBox()
        self.cmb_ent_kodu.addItems(["1", "2"])
        self.cmb_sube = QtWidgets.QComboBox()
        self.cmb_sube.addItems(["1 - MERKEZ", "2 - ŞUBE"])
        self.txt_ozel_kod1 = QtWidgets.QLineEdit()
        self.txt_ozel_kod2 = QtWidgets.QLineEdit()
        self.txt_departman = QtWidgets.QLineEdit("MERKEZ")

        g1.addWidget(zirve_field_label("Tarih"), 0, 0)
        g1.addWidget(self.dt_tarih, 0, 1)
        g1.addWidget(zirve_field_label("Saat"), 0, 2)
        g1.addWidget(self.tm_saat, 0, 3)
        g1.addWidget(zirve_field_label("Evrak No"), 0, 4)
        g1.addWidget(self.txt_evrak_no, 0, 5)
        g1.addWidget(zirve_field_label("Ent. Kodu"), 0, 6)
        g1.addWidget(self.cmb_ent_kodu, 0, 7)
        g1.addWidget(zirve_field_label("Şube", "blue"), 0, 8)
        g1.addWidget(self.cmb_sube, 0, 9)

        g1.addWidget(zirve_metal_btn("Özel Kod 1", min_h=22), 1, 0)
        g1.addWidget(self.txt_ozel_kod1, 1, 1, 1, 2)
        g1.addWidget(zirve_metal_btn("Özel Kod 2", min_h=22), 1, 3)
        g1.addWidget(self.txt_ozel_kod2, 1, 4, 1, 2)
        g1.addWidget(zirve_metal_btn("Departman 3", min_h=22), 1, 6)
        g1.addWidget(self.txt_departman, 1, 7, 1, 3)
        root.addLayout(g1)
        root.addWidget(zirve_hline())

        g2 = QtWidgets.QGridLayout()
        g2.setHorizontalSpacing(8)
        g2.setVerticalSpacing(5)
        cariler = repo.list_cariler(firma_id)
        self.w_cari_yapan = ErpCariKodWidget(repo, firma_id, profil="KLASIK", allow_empty=False, parent=self)
        self.w_cari_yapilan = ErpCariKodWidget(repo, firma_id, profil="KLASIK", allow_empty=False, parent=self)
        if default_cari:
            self.w_cari_yapan.apply_cari(default_cari)
        elif cariler:
            self.w_cari_yapan.apply_cari(cariler[0])
        if len(cariler) > 1:
            self.w_cari_yapilan.apply_cari(cariler[1])
        elif cariler:
            self.w_cari_yapilan.apply_cari(cariler[0])

        self.txt_muh1 = QtWidgets.QLineEdit("120.01")
        self.txt_muh1.setMinimumWidth(78)
        self.txt_muh2 = QtWidgets.QLineEdit("120.01")
        self.txt_muh2.setMinimumWidth(78)
        self.cmb_sube1 = QtWidgets.QComboBox()
        self.cmb_sube1.addItems(["", "MERKEZ"])
        self.cmb_sube2 = QtWidgets.QComboBox()
        self.cmb_sube2.addItems(["", "MERKEZ"])

        g2.addWidget(zirve_field_label("(Virman Yapan)  Cari Unvanı", "maroon"), 0, 0)
        g2.addWidget(self.w_cari_yapan, 0, 1)
        g2.addWidget(zirve_field_label("Cari Şube", "blue"), 0, 2)
        g2.addWidget(self.cmb_sube1, 0, 3)
        g2.addWidget(zirve_field_label("Muh. Kodu (F1)", "blue"), 0, 4)
        g2.addWidget(attach_hesap_picker(self.txt_muh1, repo, firma_id, self), 0, 5)

        g2.addWidget(zirve_field_label("(Virman Yapılan)  Cari Unvanı", "maroon"), 1, 0)
        g2.addWidget(self.w_cari_yapilan, 1, 1)
        g2.addWidget(zirve_field_label("Cari Şube", "blue"), 1, 2)
        g2.addWidget(self.cmb_sube2, 1, 3)
        g2.addWidget(zirve_field_label("Muh. Kodu (F1)", "blue"), 1, 4)
        g2.addWidget(attach_hesap_picker(self.txt_muh2, repo, firma_id, self), 1, 5)
        g2.setColumnStretch(1, 2)
        root.addLayout(g2)
        root.addWidget(zirve_hline())

        g3 = QtWidgets.QHBoxLayout()
        self.cmb_doviz = QtWidgets.QComboBox()
        self.cmb_doviz.addItems(["TL", "USD", "EUR"])
        self.spn_gunluk_kur = QtWidgets.QDoubleSpinBox()
        self.spn_gunluk_kur.setRange(0.0, 9999.0)
        self.spn_gunluk_kur.setDecimals(4)
        self.spn_gunluk_kur.setValue(1.0)
        self.spn_uyg_kur = QtWidgets.QDoubleSpinBox()
        self.spn_uyg_kur.setRange(0.0, 9999.0)
        self.spn_uyg_kur.setDecimals(4)
        self.spn_uyg_kur.setValue(1.0)
        g3.addStretch(1)
        g3.addWidget(zirve_field_label("İşlem Dvz. Cinsi"))
        g3.addWidget(self.cmb_doviz)
        g3.addSpacing(20)
        g3.addWidget(zirve_field_label("Günlük Kur"))
        g3.addWidget(self.spn_gunluk_kur)
        g3.addSpacing(20)
        g3.addWidget(zirve_field_label("Uyg. Kur"))
        g3.addWidget(self.spn_uyg_kur)
        g3.addStretch(1)
        root.addLayout(g3)
        root.addWidget(zirve_hline())

        g4 = QtWidgets.QGridLayout()
        g4.setHorizontalSpacing(8)
        g4.setVerticalSpacing(6)
        self.txt_aciklama = QtWidgets.QLineEdit()
        self.txt_yapan = QtWidgets.QLineEdit()
        self.spn_tutar_dvz = QtWidgets.QDoubleSpinBox()
        self.spn_tutar_dvz.setRange(0.0, 999_999_999.0)
        self.spn_tutar = QtWidgets.QDoubleSpinBox()
        self.spn_tutar.setRange(0.0, 999_999_999.0)
        self.spn_tutar.setDecimals(2)
        self.spn_tutar.setGroupSeparatorShown(True)
        self.spn_tutar.setStyleSheet("font-size: 12px; font-weight: bold; color: #8B0000;")

        g4.addWidget(zirve_field_label("Açıklama", "maroon"), 0, 0)
        g4.addWidget(self.txt_aciklama, 0, 1, 1, 3)
        g4.addWidget(zirve_field_label("Virman Yapan", "maroon"), 1, 0)
        g4.addWidget(self.txt_yapan, 1, 1, 1, 3)
        g4.addWidget(zirve_field_label("Tutar (Dvz)", "maroon"), 2, 0)
        g4.addWidget(self.spn_tutar_dvz, 2, 1)
        g4.addWidget(zirve_field_label("Tutar (TL)", "maroon"), 2, 2)
        g4.addWidget(self.spn_tutar, 2, 3)
        g4.setColumnStretch(1, 1)
        g4.setColumnStretch(3, 1)
        root.addLayout(g4)
        root.addWidget(zirve_hline())

        btn_row, btn_f2, btn_f6, btn_esc = zirve_form_bottom_bar("Kaydet / Çık (F2)", "Kaydet / Yeni Fiş (F6)", "Kapat (Esc)")
        btn_f2.clicked.connect(lambda: self.save_virman(close_after=True))
        btn_f6.clicked.connect(lambda: self.save_virman(close_after=False))
        btn_esc.clicked.connect(self.reject)
        root.addLayout(btn_row)

        QtWidgets.QShortcut(QtGui.QKeySequence("F2"), self, lambda: self.save_virman(close_after=True))
        QtWidgets.QShortcut(QtGui.QKeySequence("F6"), self, lambda: self.save_virman(close_after=False))

    def save_virman(self, close_after: bool = True) -> list[int] | None:
        c1 = self.w_cari_yapan.current_cari_id()
        c2 = self.w_cari_yapilan.current_cari_id()
        tutar = float(self.spn_tutar.value())
        if not c1 or not c2 or int(c1) == int(c2) or tutar <= 0:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Eksik / Hatalı Bilgi", "İki farklı cari seçiniz ve sıfırdan büyük tutar giriniz.")
            return None
        tarih = self.dt_tarih.date().toString("yyyy-MM-dd")
        evrak = self.txt_evrak_no.text().strip() or "VR-001"
        ack = self.txt_aciklama.text().strip() or "Cari Virman Fişi"
        h1 = self.repo.add_cari_dekont(self.firma_id, int(c1), tarih, evrak, "VIRMAN", f"{ack} (Virman Çıkış)", borc=0.0, alacak=tutar)
        h2 = self.repo.add_cari_dekont(self.firma_id, int(c2), tarih, evrak, "VIRMAN", f"{ack} (Virman Giriş)", borc=tutar, alacak=0.0)
        self.saved_ids.extend([int(h1), int(h2)])
        if close_after:
            self.accept()
        else:
            self.spn_tutar.setValue(0.0)
            self.txt_evrak_no.setText(f"{len(self.saved_ids) // 2 + 1:010d}")
        return [int(h1), int(h2)]


class ZirveCariAcilisFisiDialog(QtWidgets.QDialog):
    """Gerçek Zirve Finansman Cari Açılış Fişi (zirve/cari/Ekran görüntüsü 2026-12-02 122309.png)."""

    def __init__(
        self,
        repo: Repository,
        firma_id: int,
        default_cari: dict[str, Any] | None = None,
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.saved_ids: list[int] = []

        self.setModal(True)
        self.setMinimumSize(920, 400)
        self.resize(940, 420)
        self.setWindowTitle("CARİ AÇILIŞ — Zirve Finansman")
        self.setStyleSheet(ZIRVE_FORM_DIALOG_QSS)

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(14, 8, 14, 10)
        root.setSpacing(6)
        root.addWidget(zirve_form_title("Cari Açılış Fişi"))
        root.addWidget(zirve_hline())

        g1 = QtWidgets.QGridLayout()
        g1.setHorizontalSpacing(8)
        g1.setVerticalSpacing(5)
        self.dt_tarih = QtWidgets.QDateEdit(QtCore.QDate(2026, 1, 1))
        self.dt_tarih.setCalendarPopup(True)
        self.dt_tarih.setDisplayFormat("dd.MM.yyyy")
        self.tm_saat = QtWidgets.QTimeEdit(QtCore.QTime.currentTime())
        self.tm_saat.setDisplayFormat("HH:mm:ss")
        self.cmb_ba = QtWidgets.QComboBox()
        self.cmb_ba.addItem("B - Borç Açılış", "B")
        self.cmb_ba.addItem("A - Alacak Açılış", "A")
        self.cmb_ent_kodu = QtWidgets.QComboBox()
        self.cmb_ent_kodu.addItems(["1", "2"])
        self.spn_vade_gun = QtWidgets.QSpinBox()
        self.dt_vade_tarihi = QtWidgets.QDateEdit(QtCore.QDate(2026, 1, 1))
        self.dt_vade_tarihi.setCalendarPopup(True)
        self.dt_vade_tarihi.setDisplayFormat("dd.MM.yyyy")
        self.cmb_sube = QtWidgets.QComboBox()
        self.cmb_sube.addItems(["1 - MERKEZ", "2 - ŞUBE"])
        self.txt_ozel_kod1 = QtWidgets.QLineEdit()
        self.txt_ozel_kod2 = QtWidgets.QLineEdit()
        self.txt_departman = QtWidgets.QLineEdit("MERKEZ")

        g1.addWidget(zirve_field_label("Tarih"), 0, 0)
        g1.addWidget(self.dt_tarih, 0, 1)
        g1.addWidget(zirve_field_label("Saat"), 0, 2)
        g1.addWidget(self.tm_saat, 0, 3)
        g1.addWidget(zirve_field_label("B/A"), 0, 4)
        g1.addWidget(self.cmb_ba, 0, 5)
        g1.addWidget(zirve_field_label("Ent. Kodu"), 0, 6)
        g1.addWidget(self.cmb_ent_kodu, 0, 7)

        g1.addWidget(zirve_field_label("Vade Günü"), 1, 0)
        g1.addWidget(self.spn_vade_gun, 1, 1)
        g1.addWidget(zirve_field_label("Vade Tarihi"), 1, 2)
        g1.addWidget(self.dt_vade_tarihi, 1, 3)
        g1.addWidget(zirve_field_label("Şube"), 1, 4)
        g1.addWidget(self.cmb_sube, 1, 5, 1, 3)

        g1.addWidget(zirve_metal_btn("Özel Kod 1", min_h=22), 2, 0)
        g1.addWidget(self.txt_ozel_kod1, 2, 1, 1, 2)
        g1.addWidget(zirve_metal_btn("Özel Kod 2", min_h=22), 2, 3)
        g1.addWidget(self.txt_ozel_kod2, 2, 4, 1, 2)
        g1.addWidget(zirve_metal_btn("Departman 3", min_h=22), 2, 6)
        g1.addWidget(self.txt_departman, 2, 7)
        root.addLayout(g1)
        root.addWidget(zirve_hline())

        g2 = QtWidgets.QGridLayout()
        g2.setHorizontalSpacing(8)
        self.w_cari = ErpCariKodWidget(repo, firma_id, profil="KLASIK", allow_empty=False, parent=self)
        if default_cari:
            self.w_cari.apply_cari(default_cari)
        else:
            cariler = repo.list_cariler(firma_id)
            if cariler:
                self.w_cari.apply_cari(cariler[0])
        self.cmb_cari_sube = QtWidgets.QComboBox()
        self.cmb_cari_sube.addItems(["", "MERKEZ"])
        g2.addWidget(zirve_field_label("Cari Unvanı", "blue"), 0, 0)
        g2.addWidget(self.w_cari, 0, 1)
        g2.addWidget(zirve_field_label("Cari Şube", "blue"), 0, 2)
        g2.addWidget(self.cmb_cari_sube, 0, 3)
        g2.setColumnStretch(1, 2)
        root.addLayout(g2)
        root.addWidget(zirve_hline())

        g3 = QtWidgets.QHBoxLayout()
        self.cmb_doviz = QtWidgets.QComboBox()
        self.cmb_doviz.addItems(["TL", "USD", "EUR"])
        self.spn_gunluk_kur = QtWidgets.QDoubleSpinBox()
        self.spn_gunluk_kur.setValue(1.0)
        self.spn_uyg_kur = QtWidgets.QDoubleSpinBox()
        self.spn_uyg_kur.setValue(1.0)
        g3.addStretch(1)
        g3.addWidget(zirve_field_label("İşlem Dvz. Cinsi"))
        g3.addWidget(self.cmb_doviz)
        g3.addSpacing(20)
        g3.addWidget(zirve_field_label("Günlük Kur"))
        g3.addWidget(self.spn_gunluk_kur)
        g3.addSpacing(20)
        g3.addWidget(zirve_field_label("Uyg. Kur"))
        g3.addWidget(self.spn_uyg_kur)
        g3.addStretch(1)
        root.addLayout(g3)
        root.addWidget(zirve_hline())

        g4 = QtWidgets.QGridLayout()
        self.txt_aciklama = QtWidgets.QLineEdit("Devir / Açılış Bakiyesi")
        self.txt_yapan = QtWidgets.QLineEdit()
        self.spn_tutar_dvz = QtWidgets.QDoubleSpinBox()
        self.spn_tutar_dvz.setRange(0.0, 999_999_999.0)
        self.spn_tutar = QtWidgets.QDoubleSpinBox()
        self.spn_tutar.setRange(0.0, 999_999_999.0)
        self.spn_tutar.setDecimals(2)
        self.spn_tutar.setGroupSeparatorShown(True)
        self.spn_tutar.setStyleSheet("font-size: 12px; font-weight: bold; color: #8B0000;")

        g4.addWidget(zirve_field_label("Açıklama", "maroon"), 0, 0)
        g4.addWidget(self.txt_aciklama, 0, 1, 1, 3)
        g4.addWidget(zirve_field_label("İşlemi Yapan", "maroon"), 1, 0)
        g4.addWidget(self.txt_yapan, 1, 1, 1, 3)
        g4.addWidget(zirve_field_label("Tutar (Dvz)", "maroon"), 2, 0)
        g4.addWidget(self.spn_tutar_dvz, 2, 1)
        g4.addWidget(zirve_field_label("Tutar (TL)", "maroon"), 2, 2)
        g4.addWidget(self.spn_tutar, 2, 3)
        g4.setColumnStretch(1, 1)
        g4.setColumnStretch(3, 1)
        root.addLayout(g4)
        root.addWidget(zirve_hline())

        btn_row, btn_f2, btn_f6, btn_esc = zirve_form_bottom_bar("Kaydet / Çık (F2)", "Kaydet / Yeni Fiş (F6)", "Kapat (Esc)")
        btn_f2.clicked.connect(lambda: self.save_acilis(close_after=True))
        btn_f6.clicked.connect(lambda: self.save_acilis(close_after=False))
        btn_esc.clicked.connect(self.reject)
        root.addLayout(btn_row)

        QtWidgets.QShortcut(QtGui.QKeySequence("F2"), self, lambda: self.save_acilis(close_after=True))
        QtWidgets.QShortcut(QtGui.QKeySequence("F6"), self, lambda: self.save_acilis(close_after=False))

    def save_acilis(self, close_after: bool = True) -> int | None:
        cid = self.w_cari.current_cari_id()
        tutar = float(self.spn_tutar.value())
        if not cid or tutar <= 0:
            return None
        ba = str(self.cmb_ba.currentData() or "B")
        borc = tutar if ba == "B" else 0.0
        alacak = tutar if ba == "A" else 0.0
        hid = self.repo.add_cari_dekont(
            firma_id=self.firma_id,
            cari_id=int(cid),
            tarih=self.dt_tarih.date().toString("yyyy-MM-dd"),
            evrak_no="ACILIS",
            islem_turu="ACILIS_FISI",
            aciklama=self.txt_aciklama.text().strip() or "Cari Açılış Fişi",
            borc=borc,
            alacak=alacak,
        )
        self.saved_ids.append(int(hid))
        if close_after:
            self.accept()
        else:
            self.spn_tutar.setValue(0.0)
        return int(hid)


class ZirveKasaVirmanDialog(QtWidgets.QDialog):
    """Gerçek Zirve Finansman Kasa Virman Fişi (zirve/KASA/3.png)."""

    def __init__(
        self,
        repo: Repository,
        firma_id: int,
        default_kasa_id: int | None = None,
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.saved_ids: list[int] = []

        self.setModal(True)
        self.setMinimumSize(940, 430)
        self.resize(960, 450)
        self.setWindowTitle("KASA VİRMAN — Zirve Finansman")
        self.setStyleSheet(ZIRVE_FORM_DIALOG_QSS)

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(14, 8, 14, 10)
        root.setSpacing(6)
        root.addWidget(zirve_form_title("Kasa Virman Fişi"))
        root.addWidget(zirve_hline())

        g1 = QtWidgets.QGridLayout()
        g1.setHorizontalSpacing(8)
        g1.setVerticalSpacing(5)
        self.dt_tarih = QtWidgets.QDateEdit(QtCore.QDate.currentDate())
        self.dt_tarih.setCalendarPopup(True)
        self.dt_tarih.setDisplayFormat("dd.MM.yyyy")
        self.tm_saat = QtWidgets.QTimeEdit(QtCore.QTime.currentTime())
        self.tm_saat.setDisplayFormat("HH:mm:ss")
        self.txt_evrak_no = QtWidgets.QLineEdit("0000000001")
        self.cmb_ent_kodu = QtWidgets.QComboBox()
        self.cmb_ent_kodu.addItems(["1", "2"])
        self.txt_ozel_kod1 = QtWidgets.QLineEdit()
        self.txt_ozel_kod2 = QtWidgets.QLineEdit()

        g1.addWidget(zirve_field_label("Tarih"), 0, 0)
        g1.addWidget(self.dt_tarih, 0, 1)
        g1.addWidget(zirve_field_label("Saat"), 0, 2)
        g1.addWidget(self.tm_saat, 0, 3)
        g1.addWidget(zirve_field_label("Evrak No"), 0, 4)
        g1.addWidget(self.txt_evrak_no, 0, 5)
        g1.addWidget(zirve_field_label("Ent. Kodu"), 0, 6)
        g1.addWidget(self.cmb_ent_kodu, 0, 7)

        g1.addWidget(zirve_metal_btn("Özel Kod 1", min_h=22), 1, 0)
        g1.addWidget(self.txt_ozel_kod1, 1, 1, 1, 3)
        g1.addWidget(zirve_metal_btn("Özel Kod 2", min_h=22), 1, 4)
        g1.addWidget(self.txt_ozel_kod2, 1, 5, 1, 3)
        root.addLayout(g1)
        root.addWidget(zirve_hline())

        kasalar = repo.list_kasalar(firma_id)
        g2 = QtWidgets.QGridLayout()
        g2.setHorizontalSpacing(8)
        g2.setVerticalSpacing(5)
        self.cmb_kasa_yapan = QtWidgets.QComboBox()
        self.cmb_kasa_yapilan = QtWidgets.QComboBox()
        self.txt_kod1 = QtWidgets.QLineEdit()
        self.txt_kod1.setReadOnly(True)
        self.txt_kod2 = QtWidgets.QLineEdit()
        self.txt_kod2.setReadOnly(True)
        self.txt_muh1 = QtWidgets.QLineEdit("100.01")
        self.txt_muh1.setMinimumWidth(78)
        self.txt_muh2 = QtWidgets.QLineEdit("100.02")
        self.txt_muh2.setMinimumWidth(78)
        for k in kasalar:
            self.cmb_kasa_yapan.addItem(str(k["ad"]), k)
            self.cmb_kasa_yapilan.addItem(str(k["ad"]), k)
        if len(kasalar) > 1:
            self.cmb_kasa_yapilan.setCurrentIndex(1)
        if default_kasa_id is not None:
            for i in range(self.cmb_kasa_yapan.count()):
                if int(self.cmb_kasa_yapan.itemData(i)["id"]) == int(default_kasa_id):
                    self.cmb_kasa_yapan.setCurrentIndex(i)
                    break

        def _sync_kasas() -> None:
            d1 = self.cmb_kasa_yapan.currentData()
            d2 = self.cmb_kasa_yapilan.currentData()
            if d1:
                self.txt_kod1.setText(str(d1.get("kod", "")))
                self.txt_muh1.setText(str(d1.get("muhasebe_kodu", "100.01")))
            if d2:
                self.txt_kod2.setText(str(d2.get("kod", "")))
                self.txt_muh2.setText(str(d2.get("muhasebe_kodu", "100.02")))

        self.cmb_kasa_yapan.currentIndexChanged.connect(_sync_kasas)
        self.cmb_kasa_yapilan.currentIndexChanged.connect(_sync_kasas)
        _sync_kasas()

        g2.addWidget(zirve_field_label("(Virman Yapan)  Kasa Adı", "blue"), 0, 0)
        g2.addWidget(self.cmb_kasa_yapan, 0, 1)
        g2.addWidget(zirve_field_label("Kasa Kodu", "blue"), 0, 2)
        g2.addWidget(self.txt_kod1, 0, 3)
        g2.addWidget(zirve_field_label("Muh. Kodu (F1)", "blue"), 0, 4)
        g2.addWidget(attach_hesap_picker(self.txt_muh1, repo, firma_id, self), 0, 5)

        g2.addWidget(zirve_field_label("(Virman Yapılan)  Kasa Adı", "blue"), 1, 0)
        g2.addWidget(self.cmb_kasa_yapilan, 1, 1)
        g2.addWidget(zirve_field_label("Kasa Kodu", "blue"), 1, 2)
        g2.addWidget(self.txt_kod2, 1, 3)
        g2.addWidget(zirve_field_label("Muh. Kodu (F1)", "blue"), 1, 4)
        g2.addWidget(attach_hesap_picker(self.txt_muh2, repo, firma_id, self), 1, 5)
        g2.setColumnStretch(1, 2)
        root.addLayout(g2)
        root.addWidget(zirve_hline())

        g4 = QtWidgets.QGridLayout()
        self.txt_aciklama = QtWidgets.QLineEdit("Kasalar Arası Virman")
        self.txt_yapan = QtWidgets.QLineEdit()
        self.spn_tutar = QtWidgets.QDoubleSpinBox()
        self.spn_tutar.setRange(0.0, 999_999_999.0)
        self.spn_tutar.setDecimals(2)
        self.spn_tutar.setGroupSeparatorShown(True)
        self.spn_tutar.setStyleSheet("font-size: 12px; font-weight: bold; color: #8B0000;")

        g4.addWidget(zirve_field_label("Açıklama", "maroon"), 0, 0)
        g4.addWidget(self.txt_aciklama, 0, 1, 1, 3)
        g4.addWidget(zirve_field_label("Virman Yapan", "maroon"), 1, 0)
        g4.addWidget(self.txt_yapan, 1, 1, 1, 3)
        g4.addWidget(zirve_field_label("Tutar (TL)", "maroon"), 2, 2)
        g4.addWidget(self.spn_tutar, 2, 3)
        g4.setColumnStretch(1, 2)
        g4.setColumnStretch(3, 1)
        root.addLayout(g4)
        root.addWidget(zirve_hline())

        btn_row, btn_f2, btn_f6, btn_esc = zirve_form_bottom_bar("Kaydet / Çık (F2)", "Kaydet / Yeni Fiş (F6)", "Kapat (Esc)")
        btn_f2.clicked.connect(lambda: self.save_virman(close_after=True))
        btn_f6.clicked.connect(lambda: self.save_virman(close_after=False))
        btn_esc.clicked.connect(self.reject)
        root.addLayout(btn_row)

        QtWidgets.QShortcut(QtGui.QKeySequence("F2"), self, lambda: self.save_virman(close_after=True))
        QtWidgets.QShortcut(QtGui.QKeySequence("F6"), self, lambda: self.save_virman(close_after=False))

    def save_virman(self, close_after: bool = True) -> list[int] | None:
        k1 = self.cmb_kasa_yapan.currentData()
        k2 = self.cmb_kasa_yapilan.currentData()
        tutar = float(self.spn_tutar.value())
        if not k1 or not k2 or int(k1["id"]) == int(k2["id"]) or tutar <= 0:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Eksik / Hatalı Bilgi", "İki farklı kasa seçiniz ve sıfırdan büyük tutar giriniz.")
            return None
        tarih = self.dt_tarih.date().toString("yyyy-MM-dd")
        evrak = self.txt_evrak_no.text().strip() or "KV-001"
        ack = self.txt_aciklama.text().strip() or "Kasa Virman Fişi"
        h1 = self.repo.save_kasa_hareketi(self.firma_id, int(k1["id"]), tarih, evrak, "CIKIS", tutar, f"{ack} -> {k2['ad']}", karsi_muh_kodu=self.txt_muh2.text().strip())
        h2 = self.repo.save_kasa_hareketi(self.firma_id, int(k2["id"]), tarih, evrak, "GIRIS", tutar, f"{ack} <- {k1['ad']}", karsi_muh_kodu=self.txt_muh1.text().strip())
        self.saved_ids.extend([int(h1), int(h2)])
        if close_after:
            self.accept()
        else:
            self.spn_tutar.setValue(0.0)
        return [int(h1), int(h2)]


class ZirveKasaAcilisDialog(QtWidgets.QDialog):
    """Gerçek Zirve Finansman Kasa Açılış Fişi (zirve/KASA/4.png)."""

    def __init__(
        self,
        repo: Repository,
        firma_id: int,
        default_kasa_id: int | None = None,
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.saved_ids: list[int] = []

        self.setModal(True)
        self.setMinimumSize(900, 380)
        self.resize(920, 400)
        self.setWindowTitle("KASA AÇILIŞ — Zirve Finansman")
        self.setStyleSheet(ZIRVE_FORM_DIALOG_QSS)

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(14, 8, 14, 10)
        root.setSpacing(6)
        root.addWidget(zirve_form_title("Kasa Açılış Fişi"))
        root.addWidget(zirve_hline())

        g1 = QtWidgets.QGridLayout()
        g1.setHorizontalSpacing(8)
        g1.setVerticalSpacing(5)
        self.dt_tarih = QtWidgets.QDateEdit(QtCore.QDate(2026, 1, 1))
        self.dt_tarih.setCalendarPopup(True)
        self.dt_tarih.setDisplayFormat("dd.MM.yyyy")
        self.cmb_ba = QtWidgets.QComboBox()
        self.cmb_ba.addItem("B - Borç (Kasa Giriş)", "GIRIS")
        self.cmb_ba.addItem("A - Alacak (Kasa Çıkış)", "CIKIS")
        self.cmb_ent_kodu = QtWidgets.QComboBox()
        self.cmb_ent_kodu.addItems(["1", "2"])
        self.cmb_sube = QtWidgets.QComboBox()
        self.cmb_sube.addItems(["1 - MERKEZ", "2 - ŞUBE"])
        self.txt_ozel_kod1 = QtWidgets.QLineEdit()
        self.txt_ozel_kod2 = QtWidgets.QLineEdit()
        self.txt_departman = QtWidgets.QLineEdit("MERKEZ")

        g1.addWidget(zirve_field_label("Tarih"), 0, 0)
        g1.addWidget(self.dt_tarih, 0, 1)
        g1.addWidget(zirve_field_label("B/A"), 0, 2)
        g1.addWidget(self.cmb_ba, 0, 3)
        g1.addWidget(zirve_field_label("Ent. Kodu"), 0, 4)
        g1.addWidget(self.cmb_ent_kodu, 0, 5)
        g1.addWidget(zirve_field_label("Şube"), 0, 6)
        g1.addWidget(self.cmb_sube, 0, 7)

        g1.addWidget(zirve_metal_btn("Özel Kod 1", min_h=22), 1, 0)
        g1.addWidget(self.txt_ozel_kod1, 1, 1, 1, 2)
        g1.addWidget(zirve_metal_btn("Özel Kod 2", min_h=22), 1, 3)
        g1.addWidget(self.txt_ozel_kod2, 1, 4, 1, 2)
        g1.addWidget(zirve_metal_btn("Departman 3", min_h=22), 1, 6)
        g1.addWidget(self.txt_departman, 1, 7)
        root.addLayout(g1)
        root.addWidget(zirve_hline())

        g2 = QtWidgets.QGridLayout()
        self.cmb_kasa = QtWidgets.QComboBox()
        self.txt_kasa_kod = QtWidgets.QLineEdit()
        self.txt_kasa_kod.setReadOnly(True)
        for k in repo.list_kasalar(firma_id):
            self.cmb_kasa.addItem(str(k["ad"]), k)
        if default_kasa_id is not None:
            for i in range(self.cmb_kasa.count()):
                if int(self.cmb_kasa.itemData(i)["id"]) == int(default_kasa_id):
                    self.cmb_kasa.setCurrentIndex(i)
                    break
        self.cmb_kasa.currentIndexChanged.connect(lambda: self.txt_kasa_kod.setText(str((self.cmb_kasa.currentData() or {}).get("kod", ""))))
        self.txt_kasa_kod.setText(str((self.cmb_kasa.currentData() or {}).get("kod", "")))

        g2.addWidget(zirve_field_label("Kasa Adı", "blue"), 0, 0)
        g2.addWidget(self.cmb_kasa, 0, 1)
        g2.addWidget(zirve_field_label("Kasa Kodu", "blue"), 0, 2)
        g2.addWidget(self.txt_kasa_kod, 0, 3)
        g2.setColumnStretch(1, 2)
        root.addLayout(g2)
        root.addWidget(zirve_hline())

        g4 = QtWidgets.QGridLayout()
        self.txt_aciklama = QtWidgets.QLineEdit("Kasa Açılış Bakiyesi")
        self.txt_yapan = QtWidgets.QLineEdit()
        self.spn_tutar = QtWidgets.QDoubleSpinBox()
        self.spn_tutar.setRange(0.0, 999_999_999.0)
        self.spn_tutar.setDecimals(2)
        self.spn_tutar.setGroupSeparatorShown(True)
        self.spn_tutar.setStyleSheet("font-size: 12px; font-weight: bold; color: #8B0000;")

        g4.addWidget(zirve_field_label("Açıklama", "maroon"), 0, 0)
        g4.addWidget(self.txt_aciklama, 0, 1, 1, 3)
        g4.addWidget(zirve_field_label("İşlemi Yapan", "maroon"), 1, 0)
        g4.addWidget(self.txt_yapan, 1, 1, 1, 3)
        g4.addWidget(zirve_field_label("Tutar (TL)", "maroon"), 2, 2)
        g4.addWidget(self.spn_tutar, 2, 3)
        g4.setColumnStretch(1, 2)
        g4.setColumnStretch(3, 1)
        root.addLayout(g4)
        root.addWidget(zirve_hline())

        btn_row, btn_f2, btn_f6, btn_esc = zirve_form_bottom_bar("Kaydet / Çık (F2)", "Kaydet / Yeni Fiş (F6)", "Kapat (Esc)")
        btn_f2.clicked.connect(lambda: self.save_acilis(close_after=True))
        btn_f6.clicked.connect(lambda: self.save_acilis(close_after=False))
        btn_esc.clicked.connect(self.reject)
        root.addLayout(btn_row)

        QtWidgets.QShortcut(QtGui.QKeySequence("F2"), self, lambda: self.save_acilis(close_after=True))
        QtWidgets.QShortcut(QtGui.QKeySequence("F6"), self, lambda: self.save_acilis(close_after=False))

    def save_acilis(self, close_after: bool = True) -> int | None:
        kd = self.cmb_kasa.currentData()
        tutar = float(self.spn_tutar.value())
        if not kd or tutar <= 0:
            return None
        yon = str(self.cmb_ba.currentData() or "GIRIS")
        hid = self.repo.save_kasa_hareketi(
            firma_id=self.firma_id,
            kasa_id=int(kd["id"]),
            tarih=self.dt_tarih.date().toString("yyyy-MM-dd"),
            makbuz_no="ACILIS",
            islem_yonu=yon,
            tutar=tutar,
            aciklama=self.txt_aciklama.text().strip() or "Kasa Açılış Fişi",
        )
        self.saved_ids.append(int(hid))
        if close_after:
            self.accept()
        else:
            self.spn_tutar.setValue(0.0)
        return int(hid)


class ZirveBankaVirmanDialog(QtWidgets.QDialog):
    """Gerçek Zirve Finansman Bankalar Arası Virman Fişi."""

    def __init__(
        self,
        repo: Repository,
        firma_id: int,
        default_banka_id: int | None = None,
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.saved_ids: list[int] = []

        self.setModal(True)
        self.setMinimumSize(940, 420)
        self.resize(960, 440)
        self.setWindowTitle("BANKA VİRMAN — Zirve Finansman")
        self.setStyleSheet(ZIRVE_FORM_DIALOG_QSS)

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(14, 8, 14, 10)
        root.setSpacing(6)
        root.addWidget(zirve_form_title("Banka Virman Fişi"))
        root.addWidget(zirve_hline())

        g1 = QtWidgets.QGridLayout()
        g1.setHorizontalSpacing(8)
        g1.setVerticalSpacing(5)
        self.dt_tarih = QtWidgets.QDateEdit(QtCore.QDate.currentDate())
        self.dt_tarih.setCalendarPopup(True)
        self.dt_tarih.setDisplayFormat("dd.MM.yyyy")
        self.tm_saat = QtWidgets.QTimeEdit(QtCore.QTime.currentTime())
        self.tm_saat.setDisplayFormat("HH:mm:ss")
        self.txt_evrak_no = QtWidgets.QLineEdit("0000000001")
        self.cmb_ent_kodu = QtWidgets.QComboBox()
        self.cmb_ent_kodu.addItems(["1", "2"])
        g1.addWidget(zirve_field_label("Tarih"), 0, 0)
        g1.addWidget(self.dt_tarih, 0, 1)
        g1.addWidget(zirve_field_label("Saat"), 0, 2)
        g1.addWidget(self.tm_saat, 0, 3)
        g1.addWidget(zirve_field_label("Evrak No"), 0, 4)
        g1.addWidget(self.txt_evrak_no, 0, 5)
        g1.addWidget(zirve_field_label("Ent. Kodu"), 0, 6)
        g1.addWidget(self.cmb_ent_kodu, 0, 7)
        root.addLayout(g1)
        root.addWidget(zirve_hline())

        bankalar = repo.list_bankalar(firma_id)
        g2 = QtWidgets.QGridLayout()
        g2.setHorizontalSpacing(8)
        g2.setVerticalSpacing(5)
        self.cmb_banka_yapan = QtWidgets.QComboBox()
        self.cmb_banka_yapilan = QtWidgets.QComboBox()
        self.txt_kod1 = QtWidgets.QLineEdit()
        self.txt_kod1.setReadOnly(True)
        self.txt_kod2 = QtWidgets.QLineEdit()
        self.txt_kod2.setReadOnly(True)
        self.txt_muh1 = QtWidgets.QLineEdit("102.01")
        self.txt_muh1.setMinimumWidth(78)
        self.txt_muh2 = QtWidgets.QLineEdit("102.02")
        self.txt_muh2.setMinimumWidth(78)
        for b in bankalar:
            lbl = f"{b['banka_adi']} ({b.get('sube', '')})"
            self.cmb_banka_yapan.addItem(lbl, b)
            self.cmb_banka_yapilan.addItem(lbl, b)
        if len(bankalar) > 1:
            self.cmb_banka_yapilan.setCurrentIndex(1)
        if default_banka_id is not None:
            for i in range(self.cmb_banka_yapan.count()):
                if int(self.cmb_banka_yapan.itemData(i)["id"]) == int(default_banka_id):
                    self.cmb_banka_yapan.setCurrentIndex(i)
                    break

        def _sync_b() -> None:
            b1 = self.cmb_banka_yapan.currentData()
            b2 = self.cmb_banka_yapilan.currentData()
            if b1:
                self.txt_kod1.setText(str(b1.get("kod", "")))
                self.txt_muh1.setText(str(b1.get("muhasebe_kodu", "102.01")))
            if b2:
                self.txt_kod2.setText(str(b2.get("kod", "")))
                self.txt_muh2.setText(str(b2.get("muhasebe_kodu", "102.02")))

        self.cmb_banka_yapan.currentIndexChanged.connect(_sync_b)
        self.cmb_banka_yapilan.currentIndexChanged.connect(_sync_b)
        _sync_b()

        g2.addWidget(zirve_field_label("(Virman Yapan)  Banka Adı", "blue"), 0, 0)
        g2.addWidget(self.cmb_banka_yapan, 0, 1)
        g2.addWidget(zirve_field_label("Banka Kodu", "blue"), 0, 2)
        g2.addWidget(self.txt_kod1, 0, 3)
        g2.addWidget(zirve_field_label("Muh. Kodu (F1)", "blue"), 0, 4)
        g2.addWidget(attach_hesap_picker(self.txt_muh1, repo, firma_id, self), 0, 5)

        g2.addWidget(zirve_field_label("(Virman Yapılan)  Banka Adı", "blue"), 1, 0)
        g2.addWidget(self.cmb_banka_yapilan, 1, 1)
        g2.addWidget(zirve_field_label("Banka Kodu", "blue"), 1, 2)
        g2.addWidget(self.txt_kod2, 1, 3)
        g2.addWidget(zirve_field_label("Muh. Kodu (F1)", "blue"), 1, 4)
        g2.addWidget(attach_hesap_picker(self.txt_muh2, repo, firma_id, self), 1, 5)
        g2.setColumnStretch(1, 2)
        root.addLayout(g2)
        root.addWidget(zirve_hline())

        g4 = QtWidgets.QGridLayout()
        self.txt_aciklama = QtWidgets.QLineEdit("Bankalar Arası Virman")
        self.spn_tutar = QtWidgets.QDoubleSpinBox()
        self.spn_tutar.setRange(0.0, 999_999_999.0)
        self.spn_tutar.setDecimals(2)
        self.spn_tutar.setGroupSeparatorShown(True)
        self.spn_tutar.setStyleSheet("font-size: 12px; font-weight: bold; color: #8B0000;")

        g4.addWidget(zirve_field_label("Açıklama", "maroon"), 0, 0)
        g4.addWidget(self.txt_aciklama, 0, 1, 1, 3)
        g4.addWidget(zirve_field_label("Tutar (TL)", "maroon"), 1, 2)
        g4.addWidget(self.spn_tutar, 1, 3)
        g4.setColumnStretch(1, 2)
        g4.setColumnStretch(3, 1)
        root.addLayout(g4)
        root.addWidget(zirve_hline())

        btn_row, btn_f2, btn_f6, btn_esc = zirve_form_bottom_bar("Kaydet / Çık (F2)", "Kaydet / Yeni Fiş (F6)", "Kapat (Esc)")
        btn_f2.clicked.connect(lambda: self.save_virman(close_after=True))
        btn_f6.clicked.connect(lambda: self.save_virman(close_after=False))
        btn_esc.clicked.connect(self.reject)
        root.addLayout(btn_row)

        QtWidgets.QShortcut(QtGui.QKeySequence("F2"), self, lambda: self.save_virman(close_after=True))
        QtWidgets.QShortcut(QtGui.QKeySequence("F6"), self, lambda: self.save_virman(close_after=False))

    def save_virman(self, close_after: bool = True) -> list[int] | None:
        b1 = self.cmb_banka_yapan.currentData()
        b2 = self.cmb_banka_yapilan.currentData()
        tutar = float(self.spn_tutar.value())
        if not b1 or not b2 or int(b1["id"]) == int(b2["id"]) or tutar <= 0:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Eksik / Hatalı Bilgi", "İki farklı banka seçiniz ve sıfırdan büyük tutar giriniz.")
            return None
        tarih = self.dt_tarih.date().toString("yyyy-MM-dd")
        evrak = self.txt_evrak_no.text().strip() or "BV-001"
        ack = self.txt_aciklama.text().strip() or "Banka Virman Fişi"
        h1 = self.repo.save_banka_hareketi(self.firma_id, int(b1["id"]), tarih, evrak, "CIKIS", tutar, f"{ack} -> {b2['banka_adi']}", karsi_muh_kodu=self.txt_muh2.text().strip())
        h2 = self.repo.save_banka_hareketi(self.firma_id, int(b2["id"]), tarih, evrak, "GIRIS", tutar, f"{ack} <- {b1['banka_adi']}", karsi_muh_kodu=self.txt_muh1.text().strip())
        self.saved_ids.extend([int(h1), int(h2)])
        if close_after:
            self.accept()
        else:
            self.spn_tutar.setValue(0.0)
        return [int(h1), int(h2)]


class ZirveBankaAcilisDialog(QtWidgets.QDialog):
    """Gerçek Zirve Finansman Banka Açılış Fişi."""

    def __init__(
        self,
        repo: Repository,
        firma_id: int,
        default_banka_id: int | None = None,
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.saved_ids: list[int] = []

        self.setModal(True)
        self.setMinimumSize(900, 380)
        self.resize(920, 400)
        self.setWindowTitle("BANKA AÇILIŞ — Zirve Finansman")
        self.setStyleSheet(ZIRVE_FORM_DIALOG_QSS)

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(14, 8, 14, 10)
        root.setSpacing(6)
        root.addWidget(zirve_form_title("Banka Açılış Fişi"))
        root.addWidget(zirve_hline())

        g1 = QtWidgets.QGridLayout()
        self.dt_tarih = QtWidgets.QDateEdit(QtCore.QDate(2026, 1, 1))
        self.dt_tarih.setCalendarPopup(True)
        self.dt_tarih.setDisplayFormat("dd.MM.yyyy")
        self.cmb_ba = QtWidgets.QComboBox()
        self.cmb_ba.addItem("B - Borç (Banka Giriş)", "GIRIS")
        self.cmb_ba.addItem("A - Alacak (Banka Çıkış)", "CIKIS")
        self.cmb_ent_kodu = QtWidgets.QComboBox()
        self.cmb_ent_kodu.addItems(["1", "2"])
        self.cmb_sube = QtWidgets.QComboBox()
        self.cmb_sube.addItems(["1 - MERKEZ", "2 - ŞUBE"])
        g1.addWidget(zirve_field_label("Tarih"), 0, 0)
        g1.addWidget(self.dt_tarih, 0, 1)
        g1.addWidget(zirve_field_label("B/A"), 0, 2)
        g1.addWidget(self.cmb_ba, 0, 3)
        g1.addWidget(zirve_field_label("Ent. Kodu"), 0, 4)
        g1.addWidget(self.cmb_ent_kodu, 0, 5)
        g1.addWidget(zirve_field_label("Şube"), 0, 6)
        g1.addWidget(self.cmb_sube, 0, 7)
        root.addLayout(g1)
        root.addWidget(zirve_hline())

        g2 = QtWidgets.QGridLayout()
        self.cmb_banka = QtWidgets.QComboBox()
        self.txt_banka_kod = QtWidgets.QLineEdit()
        self.txt_banka_kod.setReadOnly(True)
        for b in repo.list_bankalar(firma_id):
            self.cmb_banka.addItem(f"{b['banka_adi']} ({b.get('sube', '')})", b)
        if default_banka_id is not None:
            for i in range(self.cmb_banka.count()):
                if int(self.cmb_banka.itemData(i)["id"]) == int(default_banka_id):
                    self.cmb_banka.setCurrentIndex(i)
                    break
        self.cmb_banka.currentIndexChanged.connect(lambda: self.txt_banka_kod.setText(str((self.cmb_banka.currentData() or {}).get("kod", ""))))
        self.txt_banka_kod.setText(str((self.cmb_banka.currentData() or {}).get("kod", "")))
        g2.addWidget(zirve_field_label("Banka Adı", "blue"), 0, 0)
        g2.addWidget(self.cmb_banka, 0, 1)
        g2.addWidget(zirve_field_label("Banka Kodu", "blue"), 0, 2)
        g2.addWidget(self.txt_banka_kod, 0, 3)
        g2.setColumnStretch(1, 2)
        root.addLayout(g2)
        root.addWidget(zirve_hline())

        g4 = QtWidgets.QGridLayout()
        self.txt_aciklama = QtWidgets.QLineEdit("Banka Açılış Bakiyesi")
        self.spn_tutar = QtWidgets.QDoubleSpinBox()
        self.spn_tutar.setRange(0.0, 999_999_999.0)
        self.spn_tutar.setDecimals(2)
        self.spn_tutar.setGroupSeparatorShown(True)
        self.spn_tutar.setStyleSheet("font-size: 12px; font-weight: bold; color: #8B0000;")
        g4.addWidget(zirve_field_label("Açıklama", "maroon"), 0, 0)
        g4.addWidget(self.txt_aciklama, 0, 1, 1, 3)
        g4.addWidget(zirve_field_label("Tutar (TL)", "maroon"), 1, 2)
        g4.addWidget(self.spn_tutar, 1, 3)
        g4.setColumnStretch(1, 2)
        g4.setColumnStretch(3, 1)
        root.addLayout(g4)
        root.addWidget(zirve_hline())

        btn_row, btn_f2, btn_f6, btn_esc = zirve_form_bottom_bar("Kaydet / Çık (F2)", "Kaydet / Yeni Fiş (F6)", "Kapat (Esc)")
        btn_f2.clicked.connect(lambda: self.save_acilis(close_after=True))
        btn_f6.clicked.connect(lambda: self.save_acilis(close_after=False))
        btn_esc.clicked.connect(self.reject)
        root.addLayout(btn_row)

        QtWidgets.QShortcut(QtGui.QKeySequence("F2"), self, lambda: self.save_acilis(close_after=True))
        QtWidgets.QShortcut(QtGui.QKeySequence("F6"), self, lambda: self.save_acilis(close_after=False))

    def save_acilis(self, close_after: bool = True) -> int | None:
        bd = self.cmb_banka.currentData()
        tutar = float(self.spn_tutar.value())
        if not bd or tutar <= 0:
            return None
        yon = str(self.cmb_ba.currentData() or "GIRIS")
        hid = self.repo.save_banka_hareketi(
            firma_id=self.firma_id,
            banka_id=int(bd["id"]),
            tarih=self.dt_tarih.date().toString("yyyy-MM-dd"),
            dekont_no="ACILIS",
            islem_turu=yon,
            tutar=tutar,
            aciklama=self.txt_aciklama.text().strip() or "Banka Açılış Fişi",
        )
        self.saved_ids.append(int(hid))
        if close_after:
            self.accept()
        else:
            self.spn_tutar.setValue(0.0)
        return int(hid)


class ZirveTopluDekontDialog(QtWidgets.QDialog):
    """Gerçek Zirve Finansman Toplu Dekont Girişi (zirve/cari/Ekran görüntüsü 2026-12-02 122343.png)."""

    def __init__(self, repo: Repository, firma_id: int, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.saved_ids: list[int] = []

        self.setModal(True)
        self.resize(1040, 560)
        self.setWindowTitle("TOPLU DEKONT — Zirve Finansman")
        self.setStyleSheet(ZIRVE_FORM_DIALOG_QSS)

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(10, 8, 10, 10)
        root.setSpacing(6)

        top = QtWidgets.QHBoxLayout()
        btn_add = zirve_metal_btn("Satır Ekle", min_h=24, primary_blue=True)
        btn_del = zirve_metal_btn("Satır Sil", min_h=24)
        btn_add.clicked.connect(lambda: self.add_row())
        btn_del.clicked.connect(self._remove_row)
        top.addWidget(btn_add)
        top.addWidget(btn_del)
        top.addStretch(1)
        top.addWidget(zirve_metal_btn("Şablon Kaydet", min_h=24))
        top.addWidget(zirve_metal_btn("Şablon Yükle", min_h=24))
        root.addLayout(top)

        self.tbl = QtWidgets.QTableWidget(0, 8)
        self.tbl.setHorizontalHeaderLabels(
            ["Tarih", "İşlem Türü", "Evrak No", "Cari Kodu", "Cari Adı", "Dvz. Cinsi", "Tutar (TL)", "Açıklama"]
        )
        self.tbl.setStyleSheet(ZIRVE_SILVER_GRID_CSS)
        self.tbl.verticalHeader().setVisible(False)
        self.tbl.horizontalHeader().setSectionResizeMode(7, QtWidgets.QHeaderView.Stretch)
        root.addWidget(self.tbl, 1)

        self.lbl_count = QtWidgets.QLabel("Kayıt Sayısı = 0")
        self.lbl_count.setAlignment(QtCore.Qt.AlignCenter)
        self.lbl_count.setStyleSheet("background: #FFFFFF; border: 1px solid #BDBDBD; padding: 3px 10px;")
        root.addWidget(self.lbl_count)

        bot = QtWidgets.QHBoxLayout()
        bot.setSpacing(18)
        btn_xls = zirve_metal_btn("Excel'den Aktar (Ctrl+Shift+X)", min_h=27)
        btn_save = zirve_metal_btn("Kaydet / Çık (F2)", min_h=27, primary_blue=True)
        btn_esc = zirve_metal_btn("Kapat (Esc)", text_color="#8B0000", min_h=27)
        btn_save.clicked.connect(lambda: self.save_all(close_after=True))
        btn_esc.clicked.connect(self.reject)
        bot.addWidget(btn_xls, 1)
        bot.addWidget(btn_save, 1)
        bot.addWidget(btn_esc, 1)
        root.addLayout(bot)

        QtWidgets.QShortcut(QtGui.QKeySequence("F2"), self, lambda: self.save_all(close_after=True))
        self.add_row()

    def add_row(
        self,
        cari_kod: str = "",
        tutar: float = 0.0,
        tur: str = "BORC_DEKONTU",
        aciklama: str = "",
    ) -> int:
        r = self.tbl.rowCount()
        self.tbl.insertRow(r)
        cariler = self.repo.list_cariler(self.firma_id)
        if not cari_kod and cariler:
            cari_kod = str(cariler[0]["kod"])
            cari_ad = str(cariler[0]["unvan"])
        else:
            match = next((c for c in cariler if str(c["kod"]) == cari_kod), None)
            cari_ad = str(match["unvan"]) if match else ""
        vals = [
            QtCore.QDate.currentDate().toString("yyyy-MM-dd"),
            tur,
            f"TD-{r + 1:04d}",
            cari_kod,
            cari_ad,
            "TL",
            f"{float(tutar):.2f}",
            aciklama or "Toplu Dekont",
        ]
        for c_i, v in enumerate(vals):
            self.tbl.setItem(r, c_i, QtWidgets.QTableWidgetItem(v))
        self.lbl_count.setText(f"Kayıt Sayısı = {self.tbl.rowCount()}")
        return r

    def _remove_row(self) -> None:
        r = self.tbl.currentRow()
        if r >= 0:
            self.tbl.removeRow(r)
            self.lbl_count.setText(f"Kayıt Sayısı = {self.tbl.rowCount()}")

    def save_all(self, close_after: bool = True) -> list[int]:
        cariler = {str(c["kod"]).strip().upper(): int(c["id"]) for c in self.repo.list_cariler(self.firma_id)}
        created: list[int] = []
        for r in range(self.tbl.rowCount()):
            kod = (self.tbl.item(r, 3).text() if self.tbl.item(r, 3) else "").strip().upper()
            cid = cariler.get(kod)
            try:
                tutar = float((self.tbl.item(r, 6).text() if self.tbl.item(r, 6) else "0").replace(",", "."))
            except ValueError:
                tutar = 0.0
            if not cid or tutar <= 0:
                continue
            tarih = (self.tbl.item(r, 0).text() if self.tbl.item(r, 0) else QtCore.QDate.currentDate().toString("yyyy-MM-dd")).strip()
            tur = (self.tbl.item(r, 1).text() if self.tbl.item(r, 1) else "BORC_DEKONTU").strip()
            evrak = (self.tbl.item(r, 2).text() if self.tbl.item(r, 2) else "TD-001").strip()
            ack = (self.tbl.item(r, 7).text() if self.tbl.item(r, 7) else "Toplu Dekont").strip()
            borc = tutar if "BORC" in tur.upper() else 0.0
            alacak = tutar if "ALACAK" in tur.upper() else 0.0
            if borc == 0.0 and alacak == 0.0:
                borc = tutar
            hid = self.repo.add_cari_dekont(self.firma_id, cid, tarih, evrak, tur, ack, borc=borc, alacak=alacak)
            created.append(int(hid))
        self.saved_ids.extend(created)
        if close_after and created:
            self.accept()
        return created


class ZirveAylikOzetDialog(QtWidgets.QDialog):
    """Gerçek Zirve Finansman Aylık Özet Penceresi (zirve/gider ve genel muhasebe/gen muh 3.png)."""

    _AYLAR = [
        "Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran",
        "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık",
    ]

    def __init__(
        self,
        repo: Repository,
        firma_id: int,
        default_hesap_kodu: str = "",
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id

        self.setModal(True)
        self.resize(840, 520)
        self.setWindowTitle("Aylık Özet — Zirve Finansman")
        self.setStyleSheet(ZIRVE_FORM_DIALOG_QSS)

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(12, 8, 12, 10)
        root.setSpacing(6)

        firma = repo.get_firma(firma_id) or {}
        lbl_f = QtWidgets.QLabel(f"Firma Unvanı :   {firma.get('unvan', '')}")
        lbl_f.setStyleSheet("font-weight: bold; color: #8B0000; font-size: 11.5px;")
        root.addWidget(lbl_f)

        top = QtWidgets.QHBoxLayout()
        top.addWidget(zirve_field_label("Hesap Kodu / Adı (F1) :", "maroon"))
        self.txt_hesap = QtWidgets.QLineEdit(default_hesap_kodu or "100.01")
        top.addWidget(attach_hesap_picker(self.txt_hesap, repo, firma_id, self), 1)
        btn_y = zirve_metal_btn("Yenile (F2)", min_h=24, primary_blue=True)
        btn_y.clicked.connect(self.refresh_ozet)
        top.addWidget(btn_y)
        root.addLayout(top)

        self.tbl = QtWidgets.QTableWidget(12, 5)
        self.tbl.setHorizontalHeaderLabels(["Ay", "Borç Toplamı", "Alacak Toplamı", "Borç Bakiye", "Alacak Bakiye"])
        self.tbl.setStyleSheet(ZIRVE_SILVER_GRID_CSS)
        self.tbl.verticalHeader().setVisible(False)
        self.tbl.horizontalHeader().setSectionResizeMode(0, QtWidgets.QHeaderView.Stretch)
        root.addWidget(self.tbl, 1)

        self.lbl_toplam = QtWidgets.QLabel("Toplam :  Borç: 0,00 ₺   |   Alacak: 0,00 ₺")
        self.lbl_toplam.setStyleSheet("font-weight: bold; color: #000080; background: #FFFFFF; border: 1px solid #BDBDBD; padding: 5px 10px;")
        root.addWidget(self.lbl_toplam)

        bot = QtWidgets.QHBoxLayout()
        bot.addStretch(1)
        btn_esc = zirve_metal_btn("Kapat (Esc)", text_color="#8B0000", min_h=26)
        btn_esc.clicked.connect(self.reject)
        bot.addWidget(btn_esc)
        bot.addStretch(1)
        root.addLayout(bot)

        self.txt_hesap.returnPressed.connect(self.refresh_ozet)
        self.refresh_ozet()

    def refresh_ozet(self) -> None:
        kod = self.txt_hesap.text().strip() or "100.01"
        rows = self.repo.get_muavin(self.firma_id, kod)
        ay_borc = [0.0] * 12
        ay_alacak = [0.0] * 12
        for r in rows:
            tarih = str(r.get("tarih") or "")
            if len(tarih) >= 7 and tarih[5:7].isdigit():
                m = int(tarih[5:7]) - 1
                if 0 <= m < 12:
                    ay_borc[m] += float(r.get("borc") or 0.0)
                    ay_alacak[m] += float(r.get("alacak") or 0.0)

        tot_b = 0.0
        tot_a = 0.0
        for i, ay_ad in enumerate(self._AYLAR):
            b = ay_borc[i]
            a = ay_alacak[i]
            tot_b += b
            tot_a += a
            fark = b - a
            bb = fark if fark > 0 else 0.0
            ab = -fark if fark < 0 else 0.0
            vals = [ay_ad, fmt_money(b), fmt_money(a), fmt_money(bb), fmt_money(ab)]
            for c_i, v in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(v)
                if c_i >= 1:
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                self.tbl.setItem(i, c_i, it)

        self.lbl_toplam.setText(f"Toplam ({kod}) :   Borç: {fmt_money(tot_b)} ₺   |   Alacak: {fmt_money(tot_a)} ₺")


# =====================================================================
# 16) FATURA RAPORLARI PENCERESİ (zirve/fatura/3.png)
# =====================================================================
class ZirveFaturaRaporDialog(QtWidgets.QDialog):
    """Klasik Zirve Finansman Fatura Raporları penceresi (26 rapor + filtreler)."""

    RAPOR_LISTESI = [
        "Fatura Listesi (Cari Ünvana Göre)",
        "Fatura Listesi (Tarih Sıralı)",
        "Fatura Listesi (Fatura Numarasına Göre)",
        "Fatura Listesi (Özel Sıralı)",
        "Fatura İcmali (Günlük)",
        "Fatura İcmali (Aylık)",
        "Fatura İcmali (Yıllık)",
        "Fatura İcmali (Cari Ünvana Göre)",
        "Fatura Detayı (Stoklu)",
        "Fatura Detayı (Müşteri Bazında)",
        "Fatura Detayı (Fatura Bazında)",
        "Fatura Detayı (Tarih Bazında)",
        "Fatura KDV Dökümü (Oranlara Göre)",
        "Fatura KDV İcmali",
        "Tevkifatlı Faturalar Raporu",
        "İstisna / Muafiyetli Faturalar",
        "İade Faturaları Dökümü",
        "Satış Faturaları Kar-Zarar Analizi",
        "Satıcı Bazında Fatura İcmali",
        "Depo Bazında Fatura İcmali",
        "Dövizli Faturalar Raporu",
        "Vade Analizi ve Ödeme Takip",
        "Açık / Kapanmamış Faturalar",
        "e-Fatura / e-Arşiv Durum Raporu",
        "BA / BS Mutabakat Fatura Listesi",
        "Entegrasyon Kodlarına Göre İcmal",
    ]

    def __init__(self, repo: Repository, firma_id: int, parent=None) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.setWindowTitle("Fatura Raporları")
        self.setMinimumSize(1060, 660)
        self.setStyleSheet(ZIRVE_FORM_DIALOG_QSS)

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(6, 6, 6, 6)
        root.setSpacing(6)

        # Üst bölüm: Sol Rapor Seçimi (26 radio) + Sağ Rapor Filtreleri
        top_row = QtWidgets.QHBoxLayout()
        top_row.setSpacing(6)

        grp_rapor = QtWidgets.QGroupBox("RAPOR SEÇİMİ")
        grp_rapor.setFixedWidth(315)
        grp_rapor_l = QtWidgets.QVBoxLayout(grp_rapor)
        grp_rapor_l.setContentsMargins(4, 14, 4, 4)

        scroll = QtWidgets.QScrollArea()
        scroll.setWidgetResizable(True)
        scroll_w = QtWidgets.QWidget()
        scroll_l = QtWidgets.QVBoxLayout(scroll_w)
        scroll_l.setContentsMargins(4, 4, 4, 4)
        scroll_l.setSpacing(2)

        self.btn_group = QtWidgets.QButtonGroup(self)
        self.report_radios: list[QtWidgets.QRadioButton] = []
        for idx, title in enumerate(self.RAPOR_LISTESI):
            rb = QtWidgets.QRadioButton(title)
            if idx == 0:
                rb.setChecked(True)
            self.btn_group.addButton(rb, idx)
            self.report_radios.append(rb)
            scroll_l.addWidget(rb)
        scroll_l.addStretch(1)
        scroll.setWidget(scroll_w)
        grp_rapor_l.addWidget(scroll)
        top_row.addWidget(grp_rapor)

        # Sağ: Rapor Filtreleri
        grp_flt = QtWidgets.QGroupBox("RAPOR FİLTRELERİ")
        flt_l = QtWidgets.QVBoxLayout(grp_flt)
        flt_l.setContentsMargins(8, 16, 8, 8)
        flt_l.setSpacing(6)

        grid = QtWidgets.QGridLayout()
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(5)

        self.chk_fat_tarih = QtWidgets.QCheckBox("Fatura Tarihi")
        self.dt_fat_bas = QtWidgets.QDateEdit(QtCore.QDate(QtCore.QDate.currentDate().year(), 1, 1))
        self.dt_fat_bas.setDisplayFormat("dd.MM.yyyy")
        self.dt_fat_bas.setCalendarPopup(True)
        self.dt_fat_bit = QtWidgets.QDateEdit(QtCore.QDate.currentDate())
        self.dt_fat_bit.setDisplayFormat("dd.MM.yyyy")
        self.dt_fat_bit.setCalendarPopup(True)
        grid.addWidget(self.chk_fat_tarih, 0, 0)
        grid.addWidget(self.dt_fat_bas, 0, 1)
        grid.addWidget(QtWidgets.QLabel("—"), 0, 2)
        grid.addWidget(self.dt_fat_bit, 0, 3)

        self.chk_vade_tarih = QtWidgets.QCheckBox("Vade Tarihi")
        self.dt_vade_bas = QtWidgets.QDateEdit(QtCore.QDate(QtCore.QDate.currentDate().year(), 1, 1))
        self.dt_vade_bas.setDisplayFormat("dd.MM.yyyy")
        self.dt_vade_bas.setCalendarPopup(True)
        self.dt_vade_bit = QtWidgets.QDateEdit(QtCore.QDate.currentDate().addMonths(3))
        self.dt_vade_bit.setDisplayFormat("dd.MM.yyyy")
        self.dt_vade_bit.setCalendarPopup(True)
        grid.addWidget(self.chk_vade_tarih, 1, 0)
        grid.addWidget(self.dt_vade_bas, 1, 1)
        grid.addWidget(QtWidgets.QLabel("—"), 1, 2)
        grid.addWidget(self.dt_vade_bit, 1, 3)

        self.ed_ent1 = QtWidgets.QLineEdit()
        self.ed_ent2 = QtWidgets.QLineEdit()
        self.ed_ent3 = QtWidgets.QLineEdit()
        self.ed_ent1.setPlaceholderText("Ent. Kodu 1")
        self.ed_ent2.setPlaceholderText("Ent. Kodu 2")
        self.ed_ent3.setPlaceholderText("Ent. Kodu 3")
        grid.addWidget(QtWidgets.QLabel("Ent. Kodları (1/2/3):"), 2, 0)
        ent_row = QtWidgets.QHBoxLayout()
        ent_row.setSpacing(4)
        ent_row.addWidget(self.ed_ent1)
        ent_row.addWidget(self.ed_ent2)
        ent_row.addWidget(self.ed_ent3)
        grid.addLayout(ent_row, 2, 1, 1, 3)

        self.cmb_doviz = QtWidgets.QComboBox()
        self.cmb_doviz.addItems(["Tümü", "TL", "USD", "EUR", "GBP"])
        self.cmb_kdv = QtWidgets.QComboBox()
        self.cmb_kdv.addItems(["Tümü", "KDV Hariç", "KDV Dahil"])
        grid.addWidget(QtWidgets.QLabel("Döviz Cinsi:"), 3, 0)
        grid.addWidget(self.cmb_doviz, 3, 1)
        grid.addWidget(QtWidgets.QLabel("KDV Durumu:"), 3, 2)
        grid.addWidget(self.cmb_kdv, 3, 3)

        self.ed_cari_bas = QtWidgets.QLineEdit()
        self.ed_cari_bas.setPlaceholderText("Başlangıç Cari Kodu / Ünvan")
        self.ed_cari_bit = QtWidgets.QLineEdit()
        self.ed_cari_bit.setPlaceholderText("Bitiş Cari Kodu / Ünvan")
        grid.addWidget(QtWidgets.QLabel("Başlangıç Cari:"), 4, 0)
        grid.addWidget(self.ed_cari_bas, 4, 1)
        grid.addWidget(QtWidgets.QLabel("Bitiş Cari:"), 4, 2)
        grid.addWidget(self.ed_cari_bit, 4, 3)

        self.cmb_depo = QtWidgets.QComboBox()
        self.cmb_depo.addItems(["Tümü", "MERKEZ", "SUBE1", "DEPO2"])
        self.ed_satici = QtWidgets.QLineEdit()
        self.ed_satici.setPlaceholderText("Satıcı / Plasiyer Kodu")
        grid.addWidget(QtWidgets.QLabel("Depo:"), 5, 0)
        grid.addWidget(self.cmb_depo, 5, 1)
        grid.addWidget(QtWidgets.QLabel("Satıcı:"), 5, 2)
        grid.addWidget(self.ed_satici, 5, 3)

        flt_l.addLayout(grid)

        # Fatura Türü checkbox grubu
        grp_turu = QtWidgets.QGroupBox("Fatura Türü")
        turu_l = QtWidgets.QHBoxLayout(grp_turu)
        turu_l.setContentsMargins(8, 12, 8, 6)
        self.chk_satis = QtWidgets.QCheckBox("Satış Faturası")
        self.chk_alis = QtWidgets.QCheckBox("Alış Faturası")
        self.chk_satis_iade = QtWidgets.QCheckBox("Satış İade")
        self.chk_alis_iade = QtWidgets.QCheckBox("Alış İade")
        self.chk_proforma = QtWidgets.QCheckBox("Proforma")
        self.chk_ihracat = QtWidgets.QCheckBox("İhracat")
        for ck in (self.chk_satis, self.chk_alis, self.chk_satis_iade, self.chk_alis_iade):
            ck.setChecked(True)
        for ck in (self.chk_satis, self.chk_alis, self.chk_satis_iade, self.chk_alis_iade, self.chk_proforma, self.chk_ihracat):
            turu_l.addWidget(ck)
        turu_l.addStretch(1)
        flt_l.addWidget(grp_turu)

        # Alt buton şeridi
        btn_row = QtWidgets.QHBoxLayout()
        btn_row.setSpacing(6)
        self.btn_goster = zirve_metal_btn("Göster (F2)", min_h=24, primary_blue=True)
        self.btn_temizle = zirve_metal_btn("Filtreleri Temizle", min_h=24)
        self.btn_excel = zirve_metal_btn("Excel / CSV", min_h=24)
        self.btn_kapat = zirve_metal_btn("Kapat (Esc)", min_h=24)
        btn_row.addWidget(self.btn_goster)
        btn_row.addWidget(self.btn_temizle)
        btn_row.addWidget(self.btn_excel)
        btn_row.addStretch(1)
        btn_row.addWidget(self.btn_kapat)
        flt_l.addLayout(btn_row)

        top_row.addWidget(grp_flt, 1)
        root.addLayout(top_row)

        # Alt bölüm: Rapor Sonuç Tablosu
        self.tbl = QtWidgets.QTableWidget(0, 8)
        self.tbl.setHorizontalHeaderLabels([
            "Tarih", "Fatura No", "Fatura Türü", "Cari Kodu", "Cari Ünvanı", "Matrah", "KDV Tutarı", "Genel Toplam"
        ])
        self.tbl.setStyleSheet(ZIRVE_BLUE_GRID_CSS)
        self.tbl.verticalHeader().setVisible(False)
        self.tbl.verticalHeader().setDefaultSectionSize(22)
        self.tbl.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl.horizontalHeader().setStretchLastSection(True)
        self.tbl.setColumnWidth(0, 90)
        self.tbl.setColumnWidth(1, 110)
        self.tbl.setColumnWidth(2, 110)
        self.tbl.setColumnWidth(3, 100)
        self.tbl.setColumnWidth(4, 240)
        self.tbl.setColumnWidth(5, 110)
        self.tbl.setColumnWidth(6, 100)
        root.addWidget(self.tbl, 1)

        self.lbl_ozet = QtWidgets.QLabel("Kayıt: 0 | Matrah: 0,00 ₺ | KDV: 0,00 ₺ | Genel Toplam: 0,00 ₺")
        self.lbl_ozet.setStyleSheet("font-weight: bold; color: #0B2545; padding: 3px 6px;")
        root.addWidget(self.lbl_ozet)

        self.btn_goster.clicked.connect(self.run_report)
        self.btn_temizle.clicked.connect(self.clear_filters)
        self.btn_excel.clicked.connect(self.export_csv)
        self.btn_kapat.clicked.connect(self.reject)
        self.btn_group.idClicked.connect(lambda _id: self.run_report())

        QtWidgets.QShortcut(QtGui.QKeySequence("F2"), self, activated=self.run_report)
        QtWidgets.QShortcut(QtGui.QKeySequence("Escape"), self, activated=self.reject)

        self.run_report()

    def clear_filters(self) -> None:
        self.chk_fat_tarih.setChecked(False)
        self.chk_vade_tarih.setChecked(False)
        self.ed_ent1.clear()
        self.ed_ent2.clear()
        self.ed_ent3.clear()
        self.cmb_doviz.setCurrentIndex(0)
        self.cmb_kdv.setCurrentIndex(0)
        self.ed_cari_bas.clear()
        self.ed_cari_bit.clear()
        self.cmb_depo.setCurrentIndex(0)
        self.ed_satici.clear()
        for ck in (self.chk_satis, self.chk_alis, self.chk_satis_iade, self.chk_alis_iade):
            ck.setChecked(True)
        self.chk_proforma.setChecked(False)
        self.chk_ihracat.setChecked(False)
        self.run_report()

    def run_report(self) -> None:
        rows = self.repo.list_faturalar(self.firma_id)
        allowed_types: set[str] = set()
        if self.chk_satis.isChecked():
            allowed_types.add("SATIS")
        if self.chk_alis.isChecked():
            allowed_types.add("ALIS")
        if self.chk_satis_iade.isChecked():
            allowed_types.add("SATIS_IADE")
        if self.chk_alis_iade.isChecked():
            allowed_types.add("ALIS_IADE")
        if self.chk_proforma.isChecked():
            allowed_types.add("PROFORMA")
        if self.chk_ihracat.isChecked():
            allowed_types.add("IHRACAT")

        c_bas = self.ed_cari_bas.text().strip().upper()
        c_bit = self.ed_cari_bit.text().strip().upper()
        depo_flt = self.cmb_depo.currentText().strip().upper()
        sat_flt = self.ed_satici.text().strip().upper()
        d_bas = self.dt_fat_bas.date().toString("yyyy-MM-dd")
        d_bit = self.dt_fat_bit.date().toString("yyyy-MM-dd")

        filtered: list[dict] = []
        for r in rows:
            ft = str(r.get("fatura_turu") or "").upper()
            if allowed_types and ft not in allowed_types:
                continue
            if self.chk_fat_tarih.isChecked():
                tar = str(r.get("tarih") or "")[:10]
                if tar < d_bas or tar > d_bit:
                    continue
            ckod = str(r.get("cari_kodu") or "").upper()
            cunv = str(r.get("cari_unvan") or "").upper()
            if c_bas and c_bas not in ckod and c_bas not in cunv and ckod < c_bas:
                continue
            if c_bit and ckod > c_bit and c_bit not in ckod and c_bit not in cunv:
                continue
            if depo_flt != "TÜMÜ" and depo_flt != "TUMU":
                if str(r.get("depo_kodu") or "MERKEZ").upper() != depo_flt:
                    continue
            if sat_flt and sat_flt not in str(r.get("satici_kodu") or "").upper():
                continue
            filtered.append(r)

        rapor_idx = self.btn_group.checkedId()
        if rapor_idx == 1:
            filtered.sort(key=lambda x: str(x.get("tarih") or ""), reverse=True)
        elif rapor_idx == 2:
            filtered.sort(key=lambda x: str(x.get("fatura_no") or ""))
        else:
            filtered.sort(key=lambda x: str(x.get("cari_unvan") or ""))

        self.tbl.setRowCount(len(filtered))
        tot_m = 0.0
        tot_k = 0.0
        tot_g = 0.0
        for idx, r in enumerate(filtered):
            matrah = float(r.get("ara_toplam") or 0.0)
            kdv = float(r.get("kdv_toplam") or 0.0)
            genel = float(r.get("genel_toplam") or 0.0)
            tot_m += matrah
            tot_k += kdv
            tot_g += genel
            vals = [
                str(r.get("tarih") or "")[:10],
                str(r.get("fatura_no") or ""),
                str(r.get("fatura_turu") or ""),
                str(r.get("cari_kodu") or ""),
                str(r.get("cari_unvan") or ""),
                fmt_money(matrah),
                fmt_money(kdv),
                fmt_money(genel),
            ]
            for c_i, v in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(v)
                if c_i >= 5:
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                self.tbl.setItem(idx, c_i, it)

        rapor_adi = self.RAPOR_LISTESI[rapor_idx] if 0 <= rapor_idx < len(self.RAPOR_LISTESI) else "Fatura Raporu"
        self.lbl_ozet.setText(
            f"{rapor_adi}  |  Kayıt: {len(filtered)}  |  Matrah: {fmt_money(tot_m)} ₺  |  KDV: {fmt_money(tot_k)} ₺  |  Genel Toplam: {fmt_money(tot_g)} ₺"
        )

    def export_csv(self) -> None:
        path, _ = QtWidgets.QFileDialog.getSaveFileName(self, "Fatura Raporu Dışa Aktar", "fatura_raporu.csv", "CSV (*.csv)")
        if not path:
            return
        import csv
        with open(path, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f, delimiter=";")
            headers = [self.tbl.horizontalHeaderItem(c).text() for c in range(self.tbl.columnCount())]
            w.writerow(headers)
            for r in range(self.tbl.rowCount()):
                w.writerow([self.tbl.item(r, c).text() if self.tbl.item(r, c) else "" for c in range(self.tbl.columnCount())])
        QtWidgets.QMessageBox.information(self, "Dışa Aktar", f"Rapor kaydedildi:\n{path}")


# =====================================================================
# 17) TOPLU SİPARİŞ OLUŞTURMA PENCERESİ (zirve/ZirveFinansman Sipariş)
# =====================================================================
class ZirveTopluSiparisDialog(QtWidgets.QDialog):
    """Klasik Zirve Finansman Toplu Sipariş Oluşturma penceresi."""

    def __init__(self, repo: Repository, firma_id: int, parent=None) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.created_count = 0
        self.setWindowTitle("Toplu Sipariş Oluşturma")
        self.setMinimumSize(1020, 650)
        self.setStyleSheet(ZIRVE_FORM_DIALOG_QSS)

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(6, 6, 6, 6)
        root.setSpacing(6)

        main_row = QtWidgets.QHBoxLayout()
        main_row.setSpacing(6)

        # Sol: Şablonlar
        grp_sab = QtWidgets.QGroupBox("Şablonlar")
        grp_sab.setFixedWidth(270)
        sab_l = QtWidgets.QVBoxLayout(grp_sab)
        sab_l.setContentsMargins(6, 16, 6, 6)
        sab_l.setSpacing(4)
        self.lst_sablon = QtWidgets.QListWidget()
        self.lst_sablon.addItems([
            "Haftalık Müşteri Sevkiyatı",
            "Aylık Bayi Siparişi",
            "Tedarikçi Stok Tamamlama",
        ])
        self.lst_sablon.setCurrentRow(0)
        sab_l.addWidget(self.lst_sablon, 1)

        sab_btn_row = QtWidgets.QHBoxLayout()
        sab_btn_row.setSpacing(4)
        self.btn_yeni_sab = zirve_metal_btn("Yeni Şablon", min_h=22)
        self.btn_sil_sab = zirve_metal_btn("Şablon Sil", min_h=22)
        self.btn_duz_sab = zirve_metal_btn("Düzenle", min_h=22)
        sab_btn_row.addWidget(self.btn_yeni_sab)
        sab_btn_row.addWidget(self.btn_sil_sab)
        sab_btn_row.addWidget(self.btn_duz_sab)
        sab_l.addLayout(sab_btn_row)
        main_row.addWidget(grp_sab)

        # Sağ: Cariler (üst) + Stoklar (alt)
        right_col = QtWidgets.QVBoxLayout()
        right_col.setSpacing(6)

        grp_cari = QtWidgets.QGroupBox("Cariler")
        cari_l = QtWidgets.QVBoxLayout(grp_cari)
        cari_l.setContentsMargins(6, 16, 6, 6)
        cari_l.setSpacing(4)

        cari_tb = QtWidgets.QHBoxLayout()
        self.btn_cari_ekle = zirve_metal_btn("Cari Ekle", min_h=22)
        self.btn_cari_tumunu = zirve_metal_btn("Tümünü Seç", min_h=22)
        self.btn_cari_sil = zirve_metal_btn("Satır Sil", min_h=22)
        cari_tb.addWidget(self.btn_cari_ekle)
        cari_tb.addWidget(self.btn_cari_tumunu)
        cari_tb.addWidget(self.btn_cari_sil)
        cari_tb.addStretch(1)
        cari_l.addLayout(cari_tb)

        self.tbl_cari = QtWidgets.QTableWidget(0, 5)
        self.tbl_cari.setHorizontalHeaderLabels(["Seç", "Cari Kodu", "Cari Ünvanı", "İl / İlçe", "Özel Kod"])
        self.tbl_cari.setStyleSheet(ZIRVE_BLUE_GRID_CSS)
        self.tbl_cari.verticalHeader().setVisible(False)
        self.tbl_cari.verticalHeader().setDefaultSectionSize(22)
        self.tbl_cari.horizontalHeader().setStretchLastSection(True)
        self.tbl_cari.setColumnWidth(0, 42)
        self.tbl_cari.setColumnWidth(1, 110)
        self.tbl_cari.setColumnWidth(2, 290)
        self.tbl_cari.setColumnWidth(3, 140)
        cari_l.addWidget(self.tbl_cari)
        right_col.addWidget(grp_cari, 1)

        grp_stok = QtWidgets.QGroupBox("Stoklar")
        stok_l = QtWidgets.QVBoxLayout(grp_stok)
        stok_l.setContentsMargins(6, 16, 6, 6)
        stok_l.setSpacing(4)

        stok_tb = QtWidgets.QHBoxLayout()
        self.btn_stok_ekle = zirve_metal_btn("Stok Ekle [F10]", min_h=22)
        self.btn_stok_sil = zirve_metal_btn("Satır Sil", min_h=22)
        stok_tb.addWidget(self.btn_stok_ekle)
        stok_tb.addWidget(self.btn_stok_sil)
        stok_tb.addStretch(1)
        stok_l.addLayout(stok_tb)

        self.tbl_stok = QtWidgets.QTableWidget(0, 7)
        self.tbl_stok.setHorizontalHeaderLabels(["Stok Kodu", "Stok Adı", "Miktar", "Birim", "Birim Fiyat", "KDV %", "Tutar"])
        self.tbl_stok.setStyleSheet(ZIRVE_BLUE_GRID_CSS)
        self.tbl_stok.verticalHeader().setVisible(False)
        self.tbl_stok.verticalHeader().setDefaultSectionSize(22)
        self.tbl_stok.horizontalHeader().setStretchLastSection(True)
        self.tbl_stok.setColumnWidth(0, 110)
        self.tbl_stok.setColumnWidth(1, 250)
        self.tbl_stok.setColumnWidth(2, 75)
        self.tbl_stok.setColumnWidth(3, 65)
        self.tbl_stok.setColumnWidth(4, 95)
        self.tbl_stok.setColumnWidth(5, 65)
        stok_l.addWidget(self.tbl_stok)
        right_col.addWidget(grp_stok, 1)

        main_row.addLayout(right_col, 1)
        root.addLayout(main_row, 1)

        # Alt çubuk: Şube, Depo, Ent Kodu, Departman, Sipariş No, Sipariş Tarihi, Sipariş Türü, Toplu Sipariş Oluştur (F3)
        bot_box = QtWidgets.QGroupBox()
        bot_l = QtWidgets.QGridLayout(bot_box)
        bot_l.setContentsMargins(8, 8, 8, 8)
        bot_l.setHorizontalSpacing(8)
        bot_l.setVerticalSpacing(4)

        self.cmb_sube = QtWidgets.QComboBox()
        self.cmb_sube.addItems(["MERKEZ", "ŞUBE 1", "ŞUBE 2"])
        self.cmb_depo = QtWidgets.QComboBox()
        self.cmb_depo.addItems(["MERKEZ", "DEPO2", "SUBE1"])
        self.ed_ent = QtWidgets.QLineEdit()
        self.ed_dep = QtWidgets.QLineEdit()
        self.ed_sip_no = QtWidgets.QLineEdit("TSIP0001")
        self.dt_tarih = QtWidgets.QDateEdit(QtCore.QDate.currentDate())
        self.dt_tarih.setDisplayFormat("dd.MM.yyyy")
        self.dt_tarih.setCalendarPopup(True)
        self.cmb_turu = QtWidgets.QComboBox()
        self.cmb_turu.addItem("Alınan Sipariş", "SIPARIS_ALINAN")
        self.cmb_turu.addItem("Verilen Sipariş", "SIPARIS_VERILEN")

        bot_l.addWidget(QtWidgets.QLabel("Şube:"), 0, 0)
        bot_l.addWidget(self.cmb_sube, 0, 1)
        bot_l.addWidget(QtWidgets.QLabel("Depo:"), 0, 2)
        bot_l.addWidget(self.cmb_depo, 0, 3)
        bot_l.addWidget(QtWidgets.QLabel("Ent Kodu:"), 0, 4)
        bot_l.addWidget(self.ed_ent, 0, 5)
        bot_l.addWidget(QtWidgets.QLabel("Departman:"), 0, 6)
        bot_l.addWidget(self.ed_dep, 0, 7)

        bot_l.addWidget(QtWidgets.QLabel("Sipariş No:"), 1, 0)
        bot_l.addWidget(self.ed_sip_no, 1, 1)
        bot_l.addWidget(QtWidgets.QLabel("Sipariş Tarihi:"), 1, 2)
        bot_l.addWidget(self.dt_tarih, 1, 3)
        bot_l.addWidget(QtWidgets.QLabel("Sipariş Türü:"), 1, 4)
        bot_l.addWidget(self.cmb_turu, 1, 5)

        self.btn_olustur = zirve_metal_btn("Toplu Sipariş Oluştur (F3)", min_h=26, primary_blue=True)
        self.btn_kapat = zirve_metal_btn("Kapat (Esc)", min_h=26)
        bot_l.addWidget(self.btn_olustur, 1, 6)
        bot_l.addWidget(self.btn_kapat, 1, 7)

        root.addWidget(bot_box)

        # Sinyaller
        self.btn_yeni_sab.clicked.connect(self._add_template)
        self.btn_sil_sab.clicked.connect(self._del_template)
        self.btn_duz_sab.clicked.connect(self._rename_template)
        self.btn_cari_ekle.clicked.connect(self._pick_cari)
        self.btn_cari_tumunu.clicked.connect(self._toggle_all_cariler)
        self.btn_cari_sil.clicked.connect(lambda: self._del_row(self.tbl_cari))
        self.btn_stok_ekle.clicked.connect(self._pick_stok)
        self.btn_stok_sil.clicked.connect(lambda: self._del_row(self.tbl_stok))
        self.tbl_stok.itemChanged.connect(self._recalc_stok_row)
        self.btn_olustur.clicked.connect(lambda: self.create_bulk_orders(show_msg=True))
        self.btn_kapat.clicked.connect(self.reject)

        QtWidgets.QShortcut(QtGui.QKeySequence("F3"), self, activated=lambda: self.create_bulk_orders(show_msg=True))
        QtWidgets.QShortcut(QtGui.QKeySequence("F10"), self, activated=self._pick_stok)
        QtWidgets.QShortcut(QtGui.QKeySequence("Escape"), self, activated=self.reject)

        self._load_initial_data()

    def _load_initial_data(self) -> None:
        cariler = self.repo.list_cariler(self.firma_id)
        for c in cariler[:8]:
            self._append_cari_row(c, checked=False)
        stoklar = self.repo.list_stoklar(self.firma_id)
        if stoklar:
            self._append_stok_row(stoklar[0])

    def _append_cari_row(self, c: dict, checked: bool = True) -> None:
        r = self.tbl_cari.rowCount()
        self.tbl_cari.insertRow(r)
        chk_item = QtWidgets.QTableWidgetItem("")
        chk_item.setFlags(QtCore.Qt.ItemIsUserCheckable | QtCore.Qt.ItemIsEnabled | QtCore.Qt.ItemIsSelectable)
        chk_item.setCheckState(QtCore.Qt.Checked if checked else QtCore.Qt.Unchecked)
        chk_item.setData(QtCore.Qt.UserRole, int(c.get("id") or 0))
        self.tbl_cari.setItem(r, 0, chk_item)
        self.tbl_cari.setItem(r, 1, QtWidgets.QTableWidgetItem(str(c.get("kod") or "")))
        self.tbl_cari.setItem(r, 2, QtWidgets.QTableWidgetItem(str(c.get("unvan") or "")))
        il_ilce = f"{c.get('il') or ''} / {c.get('ilce') or ''}".strip(" /")
        self.tbl_cari.setItem(r, 3, QtWidgets.QTableWidgetItem(il_ilce))
        self.tbl_cari.setItem(r, 4, QtWidgets.QTableWidgetItem(str(c.get("ozel_kod") or "")))

    def _append_stok_row(self, s: dict, miktar: float = 1.0) -> None:
        self.tbl_stok.blockSignals(True)
        r = self.tbl_stok.rowCount()
        self.tbl_stok.insertRow(r)
        fiyat = float(s.get("satis_fiyati") or s.get("alis_fiyati") or 0.0)
        kdv = float(s.get("kdv_orani") or 20.0)
        tutar = round(miktar * fiyat, 2)
        it_kod = QtWidgets.QTableWidgetItem(str(s.get("kod") or ""))
        it_kod.setData(QtCore.Qt.UserRole, int(s.get("id") or 0))
        self.tbl_stok.setItem(r, 0, it_kod)
        self.tbl_stok.setItem(r, 1, QtWidgets.QTableWidgetItem(str(s.get("ad") or "")))
        self.tbl_stok.setItem(r, 2, QtWidgets.QTableWidgetItem(f"{miktar:g}"))
        self.tbl_stok.setItem(r, 3, QtWidgets.QTableWidgetItem(str(s.get("birim") or "Adet")))
        self.tbl_stok.setItem(r, 4, QtWidgets.QTableWidgetItem(f"{fiyat:.2f}"))
        self.tbl_stok.setItem(r, 5, QtWidgets.QTableWidgetItem(f"{kdv:g}"))
        it_tot = QtWidgets.QTableWidgetItem(fmt_money(tutar))
        it_tot.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
        self.tbl_stok.setItem(r, 6, it_tot)
        self.tbl_stok.blockSignals(False)

    def _recalc_stok_row(self, item: QtWidgets.QTableWidgetItem) -> None:
        if item.column() not in (2, 4):
            return
        r = item.row()
        self.tbl_stok.blockSignals(True)
        try:
            mik = float((self.tbl_stok.item(r, 2).text() if self.tbl_stok.item(r, 2) else "0").replace(",", "."))
            fiyat = float((self.tbl_stok.item(r, 4).text() if self.tbl_stok.item(r, 4) else "0").replace(",", "."))
            tot = round(mik * fiyat, 2)
            it_tot = QtWidgets.QTableWidgetItem(fmt_money(tot))
            it_tot.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
            self.tbl_stok.setItem(r, 6, it_tot)
        except Exception:
            pass
        self.tbl_stok.blockSignals(False)

    def _add_template(self) -> None:
        ad, ok = QtWidgets.QInputDialog.getText(self, "Yeni Şablon", "Şablon Adı:")
        if ok and ad.strip():
            self.lst_sablon.addItem(ad.strip())

    def _del_template(self) -> None:
        r = self.lst_sablon.currentRow()
        if r >= 0:
            self.lst_sablon.takeItem(r)

    def _rename_template(self) -> None:
        it = self.lst_sablon.currentItem()
        if not it:
            return
        ad, ok = QtWidgets.QInputDialog.getText(self, "Şablon Düzenle", "Şablon Adı:", text=it.text())
        if ok and ad.strip():
            it.setText(ad.strip())

    def _pick_cari(self) -> None:
        cariler = self.repo.list_cariler(self.firma_id)
        if not cariler:
            return
        items = [f"{c['kod']} - {c['unvan']}" for c in cariler]
        sec, ok = QtWidgets.QInputDialog.getItem(self, "Cari Seç", "Cari:", items, 0, False)
        if ok and sec:
            idx = items.index(sec)
            self._append_cari_row(cariler[idx], checked=True)

    def _toggle_all_cariler(self) -> None:
        all_checked = all(
            self.tbl_cari.item(r, 0) and self.tbl_cari.item(r, 0).checkState() == QtCore.Qt.Checked
            for r in range(self.tbl_cari.rowCount())
        ) if self.tbl_cari.rowCount() > 0 else False
        target = QtCore.Qt.Unchecked if all_checked else QtCore.Qt.Checked
        for r in range(self.tbl_cari.rowCount()):
            it = self.tbl_cari.item(r, 0)
            if it:
                it.setCheckState(target)

    def _pick_stok(self) -> None:
        stoklar = self.repo.list_stoklar(self.firma_id)
        if not stoklar:
            return
        items = [f"{s['kod']} - {s['ad']}" for s in stoklar]
        sec, ok = QtWidgets.QInputDialog.getItem(self, "Stok Seç", "Stok:", items, 0, False)
        if ok and sec:
            idx = items.index(sec)
            self._append_stok_row(stoklar[idx])

    def _del_row(self, tbl: QtWidgets.QTableWidget) -> None:
        r = tbl.currentRow()
        if r >= 0:
            tbl.removeRow(r)

    def create_bulk_orders(self, show_msg: bool = True) -> int:
        selected_cariler: list[tuple[int, str]] = []
        for r in range(self.tbl_cari.rowCount()):
            it0 = self.tbl_cari.item(r, 0)
            if it0 and it0.checkState() == QtCore.Qt.Checked:
                cid = int(it0.data(QtCore.Qt.UserRole) or 0)
                unvan = self.tbl_cari.item(r, 2).text() if self.tbl_cari.item(r, 2) else ""
                if cid > 0:
                    selected_cariler.append((cid, unvan))

        kalemler: list[dict] = []
        for r in range(self.tbl_stok.rowCount()):
            it0 = self.tbl_stok.item(r, 0)
            if not it0 or not it0.text().strip():
                continue
            stk_id = int(it0.data(QtCore.Qt.UserRole) or 0) or None
            kod = it0.text().strip()
            ad = self.tbl_stok.item(r, 1).text().strip() if self.tbl_stok.item(r, 1) else ""
            mik = float((self.tbl_stok.item(r, 2).text() if self.tbl_stok.item(r, 2) else "1").replace(",", "."))
            birim = self.tbl_stok.item(r, 3).text().strip() if self.tbl_stok.item(r, 3) else "Adet"
            fiyat = float((self.tbl_stok.item(r, 4).text() if self.tbl_stok.item(r, 4) else "0").replace(",", "."))
            kdv = float((self.tbl_stok.item(r, 5).text() if self.tbl_stok.item(r, 5) else "20").replace(",", "."))
            kalemler.append({
                "stok_id": stk_id,
                "stok_kodu": kod,
                "stok_adi": ad,
                "miktar": mik,
                "birim": birim,
                "birim_fiyat": fiyat,
                "kdv_orani": kdv,
            })

        if not selected_cariler or not kalemler:
            if show_msg:
                QtWidgets.QMessageBox.warning(self, "Eksik Seçim", "En az bir cari seçiniz ve en az bir stok satırı ekleyiniz.")
            return 0

        kat = str(self.cmb_turu.currentData() or "SIPARIS_ALINAN")
        tarih = self.dt_tarih.date().toString("yyyy-MM-dd")
        depo = self.cmb_depo.currentText().strip() or "MERKEZ"
        sablon = self.lst_sablon.currentItem().text() if self.lst_sablon.currentItem() else "Toplu Sipariş"
        base_no = self.ed_sip_no.text().strip() or "TSIP0001"
        import re
        m = re.match(r"^(.*?)(\d+)$", base_no)
        prefix = m.group(1) if m else base_no
        start_num = int(m.group(2)) if m else 1
        pad = len(m.group(2)) if m else 4

        created = 0
        for idx, (cid, _unvan) in enumerate(selected_cariler):
            belge_no = f"{prefix}{str(start_num + idx).zfill(pad)}"
            self.repo.save_irsaliye_siparis(
                firma_id=self.firma_id,
                belge_no=belge_no,
                belge_kategorisi=kat,
                tarih=tarih,
                cari_id=cid,
                kalemler=kalemler,
                aciklama=f"Toplu Sipariş ({sablon})",
                depo_kodu=depo,
            )
            created += 1

        self.created_count = created
        if show_msg:
            QtWidgets.QMessageBox.information(self, "Toplu Sipariş", f"{created} adet sipariş başarıyla oluşturuldu.")
            self.accept()
        return created

