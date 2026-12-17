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
        else:
            btn_miz.clicked.connect(self._open_mizan_dialog)
        self.btn_miz = btn_miz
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

    def _open_mizan_dialog(self) -> None:
        dlg = ZirveMizanDialog(self.repo, self.firma_id, parent=self)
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


def _load_kv_json(repo: Repository, key: str, default):
    import json
    repo.conn.execute("CREATE TABLE IF NOT EXISTS zirve_ui_kv (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
    row = repo.conn.execute("SELECT value FROM zirve_ui_kv WHERE key = ?", (key,)).fetchone()
    if not row:
        return default
    try:
        return json.loads(row["value"])
    except Exception:
        return default


def _save_kv_json(repo: Repository, key: str, data) -> None:
    import json
    repo.conn.execute("CREATE TABLE IF NOT EXISTS zirve_ui_kv (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
    repo.conn.execute(
        "INSERT OR REPLACE INTO zirve_ui_kv (key, value) VALUES (?, ?)",
        (key, json.dumps(data, ensure_ascii=False)),
    )
    repo.conn.commit()


# =====================================================================
# 18) GİDER KARTI PENCERESİ (zirve/gider ve genel muhasebe/gider 4.png)
# =====================================================================
class ZirveGiderKartiDialog(QtWidgets.QDialog):
    """Klasik Zirve Finansman Gider Kartı giriş penceresi."""

    def __init__(self, repo: Repository, firma_id: int, parent=None) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.saved_card: dict | None = None
        self.setWindowTitle("Gider Kartı")
        self.setMinimumSize(640, 360)
        self.setStyleSheet(ZIRVE_FORM_DIALOG_QSS)

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(8)

        grp_top = QtWidgets.QGroupBox()
        top_l = QtWidgets.QGridLayout(grp_top)
        top_l.setContentsMargins(8, 8, 8, 8)
        top_l.setHorizontalSpacing(10)
        self.ed_ana_kod = QtWidgets.QLineEdit()
        self.cmb_detay = QtWidgets.QComboBox()
        self.cmb_detay.addItems(["E", "H"])
        top_l.addWidget(QtWidgets.QLabel("Ana Gider Kodu :"), 0, 0)
        top_l.addWidget(self.ed_ana_kod, 0, 1)
        lbl_detay = QtWidgets.QLabel("Detay (E/H)")
        lbl_detay.setStyleSheet("color: #A00000; font-weight: bold;")
        top_l.addWidget(lbl_detay, 0, 2)
        top_l.addWidget(self.cmb_detay, 0, 3)
        root.addWidget(grp_top)

        grp_mid = QtWidgets.QGroupBox()
        mid_l = QtWidgets.QGridLayout(grp_mid)
        mid_l.setContentsMargins(8, 10, 8, 10)
        mid_l.setHorizontalSpacing(10)
        mid_l.setVerticalSpacing(6)

        self.ed_kod = QtWidgets.QLineEdit()
        self.ed_ad = QtWidgets.QLineEdit()
        self.ed_birim = QtWidgets.QLineEdit("ADET")
        self.sp_kdv = QtWidgets.QDoubleSpinBox()
        self.sp_kdv.setRange(0.0, 100.0)
        self.sp_kdv.setDecimals(2)
        self.sp_kdv.setValue(20.0)
        self.ed_ozel_kod = QtWidgets.QLineEdit()

        self.cmb_doviz = QtWidgets.QComboBox()
        self.cmb_doviz.addItems(["TL", "USD", "EUR", "GBP"])
        self.sp_fiyat_tl = QtWidgets.QDoubleSpinBox()
        self.sp_fiyat_tl.setRange(0.0, 999999999.0)
        self.sp_fiyat_tl.setDecimals(2)
        self.sp_fiyat_dvz = QtWidgets.QDoubleSpinBox()
        self.sp_fiyat_dvz.setRange(0.0, 999999999.0)
        self.sp_fiyat_dvz.setDecimals(2)

        mid_l.addWidget(QtWidgets.QLabel("Gider Kodu :"), 0, 0)
        mid_l.addWidget(self.ed_kod, 0, 1, 1, 2)
        mid_l.addWidget(QtWidgets.QLabel("Gider Adı :"), 1, 0)
        mid_l.addWidget(self.ed_ad, 1, 1, 1, 5)

        mid_l.addWidget(QtWidgets.QLabel("Birim :"), 2, 0)
        mid_l.addWidget(self.ed_birim, 2, 1)
        mid_l.addWidget(QtWidgets.QLabel("KDV (%) :"), 2, 2)
        mid_l.addWidget(self.sp_kdv, 2, 3)
        mid_l.addWidget(QtWidgets.QLabel("Özel Kod :"), 2, 4)
        mid_l.addWidget(self.ed_ozel_kod, 2, 5)

        mid_l.addWidget(QtWidgets.QLabel("Döviz Cinsi :"), 3, 0)
        mid_l.addWidget(self.cmb_doviz, 3, 1)
        mid_l.addWidget(QtWidgets.QLabel("Birim Fiyat (TL) :"), 3, 2)
        mid_l.addWidget(self.sp_fiyat_tl, 3, 3)
        mid_l.addWidget(QtWidgets.QLabel("Birim Fiyat (Dvz) :"), 3, 4)
        mid_l.addWidget(self.sp_fiyat_dvz, 3, 5)
        root.addWidget(grp_mid)

        grp_muh = QtWidgets.QGroupBox()
        muh_l = QtWidgets.QGridLayout(grp_muh)
        muh_l.setContentsMargins(8, 8, 8, 8)
        muh_l.setHorizontalSpacing(10)
        muh_l.setVerticalSpacing(6)
        self.ed_muh1 = QtWidgets.QLineEdit("770.01")
        self.ed_muh2 = QtWidgets.QLineEdit()
        self.ed_kdv_muh = QtWidgets.QLineEdit("191.01")
        muh_l.addWidget(QtWidgets.QLabel("Muh. Kodu (F1) :"), 0, 0)
        muh_l.addWidget(self.ed_muh1, 0, 1)
        muh_l.addWidget(QtWidgets.QLabel("Muh. Kodu - 2 (F1) :"), 0, 2)
        muh_l.addWidget(self.ed_muh2, 0, 3)
        muh_l.addWidget(QtWidgets.QLabel("KDV M.Kodu (F1) :"), 1, 0)
        muh_l.addWidget(self.ed_kdv_muh, 1, 1)
        root.addWidget(grp_muh)

        btn_row = QtWidgets.QHBoxLayout()
        btn_row.setSpacing(8)
        self.btn_kaydet_cik = zirve_metal_btn("Kaydet / Çık (F2)", min_h=26, primary_blue=True)
        self.btn_kaydet_yeni = zirve_metal_btn("Kaydet - Yeni Kart (F3)", min_h=26)
        self.btn_kapat = zirve_metal_btn("Kapat (Esc)", text_color="#8B0000", min_h=26)
        btn_row.addWidget(self.btn_kaydet_cik, 1)
        btn_row.addWidget(self.btn_kaydet_yeni, 1)
        btn_row.addWidget(self.btn_kapat, 1)
        root.addLayout(btn_row)

        self.btn_kaydet_cik.clicked.connect(lambda: self.save_card(close_after=True, show_msg=True))
        self.btn_kaydet_yeni.clicked.connect(lambda: self.save_card(close_after=False, show_msg=True))
        self.btn_kapat.clicked.connect(self.reject)

        QtWidgets.QShortcut(QtGui.QKeySequence("F2"), self, activated=lambda: self.save_card(close_after=True, show_msg=True))
        QtWidgets.QShortcut(QtGui.QKeySequence("F3"), self, activated=lambda: self.save_card(close_after=False, show_msg=True))
        QtWidgets.QShortcut(QtGui.QKeySequence("Escape"), self, activated=self.reject)

    def save_card(self, close_after: bool = True, show_msg: bool = True) -> bool:
        kod = self.ed_kod.text().strip().upper()
        ad = self.ed_ad.text().strip()
        if not kod or not ad:
            if show_msg:
                QtWidgets.QMessageBox.warning(self, "Eksik Bilgi", "Gider Kodu ve Gider Adı zorunludur.")
            return False

        card = {
            "ana_kod": self.ed_ana_kod.text().strip().upper(),
            "detay": self.cmb_detay.currentText(),
            "kod": kod,
            "ad": ad,
            "birim": self.ed_birim.text().strip() or "ADET",
            "kdv_orani": float(self.sp_kdv.value()),
            "ozel_kod": self.ed_ozel_kod.text().strip(),
            "doviz": self.cmb_doviz.currentText(),
            "birim_fiyat_tl": float(self.sp_fiyat_tl.value()),
            "birim_fiyat_dvz": float(self.sp_fiyat_dvz.value()),
            "muh_kodu": self.ed_muh1.text().strip(),
            "muh_kodu_2": self.ed_muh2.text().strip(),
            "kdv_muh_kodu": self.ed_kdv_muh.text().strip(),
        }
        key = f"zirve_gider_kartlari_{self.firma_id}"
        cards = _load_kv_json(self.repo, key, [])
        cards = [c for c in cards if c.get("kod") != kod]
        cards.append(card)
        _save_kv_json(self.repo, key, cards)

        if card["birim_fiyat_tl"] > 0:
            tarih = QtCore.QDate.currentDate().toString("yyyy-MM-dd")
            self.repo.save_gelir_gider(
                self.firma_id,
                tarih,
                f"GK-{kod}",
                "GIDER",
                kod,
                ad,
                "KASA",
                card["muh_kodu"] or "770.01",
                card["kdv_orani"],
                card["birim_fiyat_tl"],
            )

        self.saved_card = card
        if close_after:
            if show_msg:
                QtWidgets.QMessageBox.information(self, "Gider Kartı", f"Gider kartı kaydedildi: {kod} - {ad}")
            self.accept()
        else:
            if show_msg:
                QtWidgets.QMessageBox.information(self, "Gider Kartı", f"Gider kartı kaydedildi: {kod}")
            self.ed_kod.clear()
            self.ed_ad.clear()
            self.sp_fiyat_tl.setValue(0.0)
            self.sp_fiyat_dvz.setValue(0.0)
            self.ed_kod.setFocus()
        return True


# =====================================================================
# 19) GİDER RAPORLARI PENCERESİ (zirve/gider ve genel muhasebe/gider 3.png)
# =====================================================================
class ZirveGiderRaporDialog(QtWidgets.QDialog):
    """Klasik Zirve Finansman Gider Raporları penceresi (14 rapor + filtreler)."""

    RAPOR_LISTESI = [
        "1- Gider Kartları Listesi",
        "2- Gider Hareketleri - Kartlara Göre",
        "3- Gelir Kartları Listesi",
        "4- Gelir Hareketleri - Kartlara Göre",
        "5- Gider Hareketleri Dökümü",
        "6- Gelir Hareketleri Dökümü",
        "7- Gelir / Gider Raporu (Karşılaştırmalı)",
        "8- Gelir / Gider Grup Karşılaştırma Listesi",
        "9- Gider Toplamları Aylık",
        "10- Gelir Toplamları Aylık",
        "11 - Gider Durum Raporu (Ana Kodlu Liste)",
        "12 - Gelir Durum Raporu (Ana Kodlu Liste)",
        "13 - Gider/Gelir Mizan Raporu (Kod'a göre)",
        "14 - Gelir/Gider Mizan Raporu (Kod'a göre)",
    ]

    def __init__(self, repo: Repository, firma_id: int, parent=None) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.setWindowTitle("Gider Raporları")
        self.setMinimumSize(1020, 620)
        self.setStyleSheet(ZIRVE_FORM_DIALOG_QSS)

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(6, 6, 6, 6)
        root.setSpacing(6)

        top_row = QtWidgets.QHBoxLayout()
        top_row.setSpacing(6)

        # Sol: 14 rapor seçimi + alt kontroller
        left_col = QtWidgets.QVBoxLayout()
        left_col.setSpacing(6)

        grp_rapor = QtWidgets.QGroupBox("RAPOR SEÇİMİ")
        grp_rapor.setFixedWidth(315)
        rap_l = QtWidgets.QVBoxLayout(grp_rapor)
        rap_l.setContentsMargins(6, 14, 6, 6)
        rap_l.setSpacing(2)

        self.btn_group = QtWidgets.QButtonGroup(self)
        self.report_radios: list[QtWidgets.QRadioButton] = []
        for idx, title in enumerate(self.RAPOR_LISTESI):
            rb = QtWidgets.QRadioButton(title)
            if idx == 0:
                rb.setChecked(True)
            self.btn_group.addButton(rb, idx)
            self.report_radios.append(rb)
            rap_l.addWidget(rb)
        left_col.addWidget(grp_rapor)

        grp_yaz = QtWidgets.QGroupBox("Filtre Seçenekleri Rapora Yazılsın")
        grp_yaz.setFixedWidth(315)
        yaz_l = QtWidgets.QHBoxLayout(grp_yaz)
        yaz_l.setContentsMargins(8, 12, 8, 6)
        self.rb_flt_evet = QtWidgets.QRadioButton("Evet")
        self.rb_flt_hayir = QtWidgets.QRadioButton("Hayır")
        self.rb_flt_hayir.setChecked(True)
        yaz_l.addWidget(self.rb_flt_evet)
        yaz_l.addWidget(self.rb_flt_hayir)
        yaz_l.addStretch(1)
        left_col.addWidget(grp_yaz)

        left_btns = QtWidgets.QHBoxLayout()
        self.btn_goster = zirve_metal_btn("Göster (F2)", min_h=24, primary_blue=True)
        self.btn_kapat = zirve_metal_btn("Kapat (Esc)", text_color="#8B0000", min_h=24)
        left_btns.addWidget(self.btn_goster)
        left_btns.addWidget(self.btn_kapat)
        left_col.addLayout(left_btns)
        top_row.addLayout(left_col)

        # Sağ: Rapor Filtreleri + canlı sonuç tablosu
        right_col = QtWidgets.QVBoxLayout()
        right_col.setSpacing(6)

        grp_flt = QtWidgets.QGroupBox("RAPOR FİLTRELERİ")
        flt_l = QtWidgets.QHBoxLayout(grp_flt)
        flt_l.setContentsMargins(8, 14, 8, 8)
        flt_l.setSpacing(8)
        self.ed_bas = QtWidgets.QLineEdit()
        self.ed_bas.setPlaceholderText("Başlangıç Kodu")
        self.ed_bit = QtWidgets.QLineEdit()
        self.ed_bit.setPlaceholderText("Bitiş Kodu")
        self.btn_temizle = zirve_metal_btn("Filtreleri Temizle", min_h=24)
        self.btn_excel = zirve_metal_btn("Excel / CSV", min_h=24)
        flt_l.addWidget(QtWidgets.QLabel("Başlangıç Gider/Gelir Kodu :"))
        flt_l.addWidget(self.ed_bas, 1)
        flt_l.addWidget(QtWidgets.QLabel("Bitiş Gider/Gelir Kodu :"))
        flt_l.addWidget(self.ed_bit, 1)
        flt_l.addWidget(self.btn_temizle)
        flt_l.addWidget(self.btn_excel)
        right_col.addWidget(grp_flt)

        self.tbl = QtWidgets.QTableWidget(0, 7)
        self.tbl.setHorizontalHeaderLabels([
            "Kaynak", "Tarih / Kod", "Belge / Birim", "Açıklama / Adı", "KDV %", "Matrah / Fiyat", "Toplam (TL)"
        ])
        self.tbl.setStyleSheet(ZIRVE_BLUE_GRID_CSS)
        self.tbl.verticalHeader().setVisible(False)
        self.tbl.verticalHeader().setDefaultSectionSize(22)
        self.tbl.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl.horizontalHeader().setStretchLastSection(True)
        self.tbl.setColumnWidth(0, 95)
        self.tbl.setColumnWidth(1, 105)
        self.tbl.setColumnWidth(2, 100)
        self.tbl.setColumnWidth(3, 220)
        self.tbl.setColumnWidth(4, 65)
        self.tbl.setColumnWidth(5, 110)
        right_col.addWidget(self.tbl, 1)

        self.lbl_ozet = QtWidgets.QLabel("Kayıt: 0 | Toplam: 0,00 ₺")
        self.lbl_ozet.setStyleSheet("font-weight: bold; color: #0B2545; padding: 3px 6px;")
        right_col.addWidget(self.lbl_ozet)

        top_row.addLayout(right_col, 1)
        root.addLayout(top_row, 1)

        self.btn_goster.clicked.connect(self.run_report)
        self.btn_temizle.clicked.connect(self.clear_filters)
        self.btn_excel.clicked.connect(self.export_csv)
        self.btn_kapat.clicked.connect(self.reject)
        self.btn_group.idClicked.connect(lambda _id: self.run_report())

        QtWidgets.QShortcut(QtGui.QKeySequence("F2"), self, activated=self.run_report)
        QtWidgets.QShortcut(QtGui.QKeySequence("Escape"), self, activated=self.reject)

        self.run_report()

    def clear_filters(self) -> None:
        self.ed_bas.clear()
        self.ed_bit.clear()
        self.run_report()

    def run_report(self) -> None:
        k_bas = self.ed_bas.text().strip().upper()
        k_bit = self.ed_bit.text().strip().upper()

        cards = _load_kv_json(self.repo, f"zirve_gider_kartlari_{self.firma_id}", [])
        gg_rows = self.repo.list_gelir_gider(self.firma_id)
        gp_rows = self.repo.list_gider_pusulalari(self.firma_id)

        rows_out: list[tuple[str, str, str, str, float, float, float]] = []
        for c in cards:
            kod = str(c.get("kod") or "").upper()
            if k_bas and kod < k_bas:
                continue
            if k_bit and kod > k_bit:
                continue
            fiyat = float(c.get("birim_fiyat_tl") or 0.0)
            kdv_o = float(c.get("kdv_orani") or 0.0)
            rows_out.append((
                "Gider Kartı",
                kod,
                str(c.get("birim") or "ADET"),
                str(c.get("ad") or ""),
                kdv_o,
                fiyat,
                round(fiyat * (1.0 + kdv_o / 100.0), 2),
            ))

        for g in gg_rows:
            kat = str(g.get("kategori") or "").upper()
            if k_bas and kat < k_bas:
                continue
            if k_bit and kat > k_bit:
                continue
            rows_out.append((
                str(g.get("tur") or "GIDER"),
                str(g.get("tarih") or "")[:10],
                str(g.get("belge_no") or ""),
                f"{kat} - {g.get('aciklama') or ''}".strip(" -"),
                float(g.get("kdv_orani") or 0.0),
                float(g.get("matrah") or 0.0),
                float(g.get("toplam") or 0.0),
            ))

        for p in gp_rows:
            rows_out.append((
                "Gider Pus.",
                str(p.get("tarih") or "")[:10],
                str(p.get("belge_no") or ""),
                str(p.get("satici_unvan") or p.get("aciklama") or ""),
                0.0,
                float(p.get("brut_tutar") or 0.0),
                float(p.get("net_odenen") or 0.0),
            ))

        self.tbl.setRowCount(len(rows_out))
        tot = 0.0
        for idx, (kaynak, tkod, bbir, ack, kdvo, mat, top) in enumerate(rows_out):
            tot += top
            vals = [kaynak, tkod, bbir, ack, f"{kdvo:g}", fmt_money(mat), fmt_money(top)]
            for c_i, v in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(v)
                if c_i >= 4:
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                self.tbl.setItem(idx, c_i, it)

        rid = self.btn_group.checkedId()
        r_ad = self.RAPOR_LISTESI[rid] if 0 <= rid < len(self.RAPOR_LISTESI) else "Gider Raporu"
        self.lbl_ozet.setText(f"{r_ad}  |  Kayıt: {len(rows_out)}  |  Toplam: {fmt_money(tot)} ₺")

    def export_csv(self) -> None:
        path, _ = QtWidgets.QFileDialog.getSaveFileName(self, "Gider Raporu Dışa Aktar", "gider_raporu.csv", "CSV (*.csv)")
        if not path:
            return
        import csv
        with open(path, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f, delimiter=";")
            w.writerow([self.tbl.horizontalHeaderItem(c).text() for c in range(self.tbl.columnCount())])
            for r in range(self.tbl.rowCount()):
                w.writerow([self.tbl.item(r, c).text() if self.tbl.item(r, c) else "" for c in range(self.tbl.columnCount())])
        QtWidgets.QMessageBox.information(self, "Dışa Aktar", f"Rapor kaydedildi:\n{path}")


# =====================================================================
# 20) İŞLETME HESAP ÖZETİ PENCERESİ (zirve/işletme/işl 3.png)
# =====================================================================
class ZirveIsletmeHesapOzetiDialog(QtWidgets.QDialog):
    """Klasik Zirve Finansman İşletme Hesap Özeti penceresi."""

    def __init__(self, repo: Repository, firma_id: int, parent=None) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.setWindowTitle("İşletme Hesap Özeti")
        self.setMinimumSize(1040, 640)
        self.setStyleSheet(ZIRVE_FORM_DIALOG_QSS)

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(6)

        lbl_head = QtWidgets.QLabel("Hesap Özeti")
        lbl_head.setAlignment(QtCore.Qt.AlignCenter)
        lbl_head.setStyleSheet("font-size: 16px; font-weight: bold; color: #0B2545;")
        root.addWidget(lbl_head)

        # Üst filtre şeridi
        grp_top = QtWidgets.QGroupBox()
        top_l = QtWidgets.QGridLayout(grp_top)
        top_l.setContentsMargins(8, 8, 8, 8)
        top_l.setHorizontalSpacing(8)
        top_l.setVerticalSpacing(4)

        self.cmb_donem = QtWidgets.QComboBox()
        self.cmb_donem.addItems(["1. Geçici (01-03)", "2. Geçici (04-06)", "3. Geçici (07-09)", "4. Geçici / Yıllık"])
        self.dt_bas = QtWidgets.QDateEdit(QtCore.QDate(QtCore.QDate.currentDate().year(), 1, 1))
        self.dt_bas.setDisplayFormat("dd.MM.yyyy")
        self.dt_bas.setCalendarPopup(True)
        self.dt_bit = QtWidgets.QDateEdit(QtCore.QDate(QtCore.QDate.currentDate().year(), 12, 31))
        self.dt_bit.setDisplayFormat("dd.MM.yyyy")
        self.dt_bit.setCalendarPopup(True)
        self.sp_kar = QtWidgets.QDoubleSpinBox()
        self.sp_kar.setRange(0.0, 100.0)
        self.sp_kar.setDecimals(2)
        self.rb_mali = QtWidgets.QRadioButton("Mali")
        self.rb_ticari = QtWidgets.QRadioButton("Ticari")
        self.rb_mali.setChecked(True)
        self.btn_hesapla = zirve_metal_btn("Hesapla (F2)", min_h=24, primary_blue=True)

        top_l.addWidget(QtWidgets.QLabel("Beyanname Dönemi:"), 0, 0)
        top_l.addWidget(self.cmb_donem, 0, 1)
        top_l.addWidget(QtWidgets.QLabel("Başlangıç Tarihi (F6):"), 0, 2)
        top_l.addWidget(self.dt_bas, 0, 3)
        top_l.addWidget(QtWidgets.QLabel("Bitiş Tarihi:"), 0, 4)
        top_l.addWidget(self.dt_bit, 0, 5)
        top_l.addWidget(QtWidgets.QLabel("Karlılık Oranı (%) (F5):"), 1, 0)
        top_l.addWidget(self.sp_kar, 1, 1)
        top_l.addWidget(self.rb_mali, 1, 2)
        top_l.addWidget(self.rb_ticari, 1, 3)
        top_l.addWidget(self.btn_hesapla, 1, 5)
        root.addWidget(grp_top)

        # Orta alan: Sol GİDERLER / GELİRLER tablosu + Sağ Kayıtlı Hesap Özetleri
        mid_row = QtWidgets.QHBoxLayout()
        mid_row.setSpacing(8)

        grp_form = QtWidgets.QGroupBox("Zirve Hesap Özeti (VUK Madde 194)")
        form_l = QtWidgets.QGridLayout(grp_form)
        form_l.setContentsMargins(10, 16, 10, 10)
        form_l.setHorizontalSpacing(12)
        form_l.setVerticalSpacing(6)

        lbl_gid = QtWidgets.QLabel("GİDERLER")
        lbl_gid.setStyleSheet("font-weight: bold; color: #8B0000;")
        lbl_gel = QtWidgets.QLabel("GELİRLER")
        lbl_gel.setStyleSheet("font-weight: bold; color: #0B4F6C;")
        form_l.addWidget(lbl_gid, 0, 0, 1, 2)
        form_l.addWidget(lbl_gel, 0, 2, 1, 2)

        def _ro_num() -> QtWidgets.QLineEdit:
            e = QtWidgets.QLineEdit("0,00")
            e.setReadOnly(True)
            e.setAlignment(QtCore.Qt.AlignRight)
            return e

        self.ed_db_stok = _ro_num()
        self.ed_alinan = _ro_num()
        self.ed_giderler = _ro_num()
        self.ed_gider_toplam = _ro_num()
        self.ed_kar = _ro_num()
        self.ed_gider_genel = _ro_num()

        self.ed_hasilat = _ro_num()
        self.ed_diger_gelir = _ro_num()
        self.ed_ds_stok = _ro_num()
        self.ed_gelir_toplam = _ro_num()
        self.ed_zarar = _ro_num()
        self.ed_gelir_genel = _ro_num()

        g_rows = [
            ("Dönem Başı Stok Mevcudu :", self.ed_db_stok),
            ("Satın Alınan Mal Bedeli :", self.ed_alinan),
            ("Dönem İçi Yapılan Giderler :", self.ed_giderler),
            ("Toplam :", self.ed_gider_toplam),
            ("Kar :", self.ed_kar),
            ("Genel Toplam :", self.ed_gider_genel),
        ]
        gel_rows = [
            ("Dönem İçi Elde Edilen Hasılat :", self.ed_hasilat),
            ("Dönem İçi Diğer Gelirler :", self.ed_diger_gelir),
            ("Dönem Sonu Stok Mevcudu :", self.ed_ds_stok),
            ("Toplam :", self.ed_gelir_toplam),
            ("Zarar :", self.ed_zarar),
            ("Genel Toplam :", self.ed_gelir_genel),
        ]
        for i, (lbl_t, ed) in enumerate(g_rows, start=1):
            form_l.addWidget(QtWidgets.QLabel(lbl_t), i, 0)
            form_l.addWidget(ed, i, 1)
        for i, (lbl_t, ed) in enumerate(gel_rows, start=1):
            form_l.addWidget(QtWidgets.QLabel(lbl_t), i, 2)
            form_l.addWidget(ed, i, 3)
        form_l.setRowStretch(7, 1)
        mid_row.addWidget(grp_form, 2)

        grp_kay = QtWidgets.QGroupBox("Kayıtlı Hesap Özetleri")
        kay_l = QtWidgets.QVBoxLayout(grp_kay)
        kay_l.setContentsMargins(6, 14, 6, 6)
        kay_l.setSpacing(6)
        self.tbl_kayitli = QtWidgets.QTableWidget(0, 4)
        self.tbl_kayitli.setHorizontalHeaderLabels(["Dönem", "Dönem Sonu Stok", "Kar", "Zarar"])
        self.tbl_kayitli.setStyleSheet(ZIRVE_BLUE_GRID_CSS)
        self.tbl_kayitli.verticalHeader().setVisible(False)
        self.tbl_kayitli.verticalHeader().setDefaultSectionSize(22)
        self.tbl_kayitli.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_kayitli.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_kayitli.horizontalHeader().setStretchLastSection(True)
        kay_l.addWidget(self.tbl_kayitli, 1)
        self.btn_ozet_sil = zirve_metal_btn("Kayıtlı Hesap Özeti Sil", min_h=24)
        kay_l.addWidget(self.btn_ozet_sil)
        mid_row.addWidget(grp_kay, 1)

        root.addLayout(mid_row, 1)

        # Alt buton şeridi
        bot_row = QtWidgets.QHBoxLayout()
        bot_row.setSpacing(6)
        self.btn_yazdir = zirve_metal_btn("Yazdır (Alt+Y)", min_h=24)
        self.btn_kaydet = zirve_metal_btn("Hesap Özeti Kaydet (F2)", min_h=24, primary_blue=True)
        self.btn_yukle = zirve_metal_btn("Kayıtlı Hesap Özetini Yükle (Alt+E)", min_h=24)
        self.btn_kapat = zirve_metal_btn("Kapat (Esc)", text_color="#8B0000", min_h=24)
        bot_row.addWidget(self.btn_yazdir)
        bot_row.addWidget(self.btn_kaydet)
        bot_row.addWidget(self.btn_yukle)
        bot_row.addStretch(1)
        bot_row.addWidget(self.btn_kapat)
        root.addLayout(bot_row)

        self.btn_hesapla.clicked.connect(self.recalculate)
        self.btn_kaydet.clicked.connect(lambda: self.save_snapshot(show_msg=True))
        self.btn_yukle.clicked.connect(self.load_selected_snapshot)
        self.btn_ozet_sil.clicked.connect(self.delete_selected_snapshot)
        self.btn_yazdir.clicked.connect(lambda: QtWidgets.QMessageBox.information(self, "Yazdır", "İşletme Hesap Özeti yazdırma önizlemesi hazır."))
        self.btn_kapat.clicked.connect(self.reject)

        QtWidgets.QShortcut(QtGui.QKeySequence("F2"), self, activated=self.recalculate)
        QtWidgets.QShortcut(QtGui.QKeySequence("Escape"), self, activated=self.reject)

        self.recalculate()
        self._refresh_snapshots()

    def recalculate(self) -> dict:
        ozet = self.repo.get_isletme_hesabi_ozeti(self.firma_id)
        self.ed_db_stok.setText(fmt_money(ozet["donem_basi_emtia"]))
        self.ed_alinan.setText(fmt_money(ozet["alinan_emtia"]))
        self.ed_giderler.setText(fmt_money(ozet["donem_giderleri"]))
        self.ed_gider_toplam.setText(fmt_money(ozet["gider_toplam"]))
        self.ed_kar.setText(fmt_money(ozet["donem_kari"]))
        self.ed_gider_genel.setText(fmt_money(ozet["genel_toplam"]))

        self.ed_hasilat.setText(fmt_money(ozet["satilan_emtia"]))
        self.ed_diger_gelir.setText(fmt_money(ozet["diger_hasilat"]))
        self.ed_ds_stok.setText(fmt_money(ozet["donem_sonu_emtia"]))
        self.ed_gelir_toplam.setText(fmt_money(ozet["gelir_toplam"]))
        self.ed_zarar.setText(fmt_money(ozet["donem_zarari"]))
        self.ed_gelir_genel.setText(fmt_money(ozet["genel_toplam"]))
        return ozet

    def _refresh_snapshots(self) -> None:
        snaps = _load_kv_json(self.repo, f"zirve_isletme_ozetleri_{self.firma_id}", [])
        self.tbl_kayitli.setRowCount(len(snaps))
        for i, s in enumerate(snaps):
            vals = [
                str(s.get("donem") or ""),
                fmt_money(float(s.get("donem_sonu_emtia") or 0.0)),
                fmt_money(float(s.get("donem_kari") or 0.0)),
                fmt_money(float(s.get("donem_zarari") or 0.0)),
            ]
            for c_i, v in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(v)
                if c_i >= 1:
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                self.tbl_kayitli.setItem(i, c_i, it)

    def save_snapshot(self, show_msg: bool = True) -> dict:
        ozet = self.recalculate()
        snap = {
            "donem": self.cmb_donem.currentText(),
            "donem_basi_emtia": ozet["donem_basi_emtia"],
            "alinan_emtia": ozet["alinan_emtia"],
            "donem_giderleri": ozet["donem_giderleri"],
            "gider_toplam": ozet["gider_toplam"],
            "satilan_emtia": ozet["satilan_emtia"],
            "diger_hasilat": ozet["diger_hasilat"],
            "donem_sonu_emtia": ozet["donem_sonu_emtia"],
            "gelir_toplam": ozet["gelir_toplam"],
            "donem_kari": ozet["donem_kari"],
            "donem_zarari": ozet["donem_zarari"],
            "genel_toplam": ozet["genel_toplam"],
        }
        key = f"zirve_isletme_ozetleri_{self.firma_id}"
        snaps = _load_kv_json(self.repo, key, [])
        snaps.append(snap)
        _save_kv_json(self.repo, key, snaps)
        self._refresh_snapshots()
        if show_msg:
            QtWidgets.QMessageBox.information(self, "Hesap Özeti", f"{snap['donem']} hesap özeti kaydedildi.")
        return snap

    def load_selected_snapshot(self) -> None:
        r = self.tbl_kayitli.currentRow()
        if r < 0:
            return
        snaps = _load_kv_json(self.repo, f"zirve_isletme_ozetleri_{self.firma_id}", [])
        if r < len(snaps):
            s = snaps[r]
            self.ed_db_stok.setText(fmt_money(float(s.get("donem_basi_emtia") or 0.0)))
            self.ed_alinan.setText(fmt_money(float(s.get("alinan_emtia") or 0.0)))
            self.ed_giderler.setText(fmt_money(float(s.get("donem_giderleri") or 0.0)))
            self.ed_gider_toplam.setText(fmt_money(float(s.get("gider_toplam") or 0.0)))
            self.ed_kar.setText(fmt_money(float(s.get("donem_kari") or 0.0)))
            self.ed_gider_genel.setText(fmt_money(float(s.get("genel_toplam") or 0.0)))
            self.ed_hasilat.setText(fmt_money(float(s.get("satilan_emtia") or 0.0)))
            self.ed_diger_gelir.setText(fmt_money(float(s.get("diger_hasilat") or 0.0)))
            self.ed_ds_stok.setText(fmt_money(float(s.get("donem_sonu_emtia") or 0.0)))
            self.ed_gelir_toplam.setText(fmt_money(float(s.get("gelir_toplam") or 0.0)))
            self.ed_zarar.setText(fmt_money(float(s.get("donem_zarari") or 0.0)))
            self.ed_gelir_genel.setText(fmt_money(float(s.get("genel_toplam") or 0.0)))

    def delete_selected_snapshot(self) -> None:
        r = self.tbl_kayitli.currentRow()
        if r < 0:
            return
        key = f"zirve_isletme_ozetleri_{self.firma_id}"
        snaps = _load_kv_json(self.repo, key, [])
        if r < len(snaps):
            snaps.pop(r)
            _save_kv_json(self.repo, key, snaps)
            self._refresh_snapshots()


# =====================================================================
# 21) İRSALİYE RAPORLARI PENCERESİ (zirve/irsaliye/irsaliye3.png)
# =====================================================================
class ZirveIrsaliyeRaporDialog(QtWidgets.QDialog):
    """Klasik Zirve Finansman İrsaliye Raporları penceresi."""

    RAPOR_LISTESI = [
        "1 - İrsaliye ve Stok Fişleri Listesi",
        "2 - Faturalanmamış İrsaliyelerin Cari Dağılımı",
        "3 - İrsaliye ve Stok Fişleri Listesi (Detaylı)",
        "4 - Stoklara Göre İrsaliye Durumu",
        "5 - Carilere Göre İrsaliye Durumu",
    ]

    TUR_LISTESI = [
        "Satış",
        "Satış İade",
        "Alış",
        "Alış İade",
        "Konsinye Çıkış",
        "Konsinye Çıkış İade",
        "Konsinye Giriş",
        "Konsinye Giriş İade",
        "Depo Sayım Fazlası",
        "Depo Sayım Eksiği",
        "Depo Transfer",
        "Üretimden Giriş",
        "Üretime Sevk",
        "Üretime Sevk-İade",
        "Fire",
        "Sarf",
        "Açılış",
    ]

    def __init__(self, repo: Repository, firma_id: int, parent=None) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.setWindowTitle("İrsaliye Raporları")
        self.setMinimumSize(1060, 660)
        self.setStyleSheet(ZIRVE_FORM_DIALOG_QSS)

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(6, 6, 6, 6)
        root.setSpacing(6)

        top_row = QtWidgets.QHBoxLayout()
        top_row.setSpacing(6)

        # Sol: Rapor Seçimi + Filtre Yazılsın + Göster/Kapat
        left_col = QtWidgets.QVBoxLayout()
        left_col.setSpacing(6)

        grp_rap = QtWidgets.QGroupBox("RAPOR SEÇİMİ")
        grp_rap.setFixedWidth(300)
        rap_l = QtWidgets.QVBoxLayout(grp_rap)
        rap_l.setContentsMargins(6, 14, 6, 6)
        rap_l.setSpacing(3)

        self.btn_group = QtWidgets.QButtonGroup(self)
        self.report_radios: list[QtWidgets.QRadioButton] = []
        for idx, title in enumerate(self.RAPOR_LISTESI):
            rb = QtWidgets.QRadioButton(title)
            if idx == 0:
                rb.setChecked(True)
            self.btn_group.addButton(rb, idx)
            self.report_radios.append(rb)
            rap_l.addWidget(rb)
        rap_l.addStretch(1)
        left_col.addWidget(grp_rap)

        grp_yaz = QtWidgets.QGroupBox("Filtre Seçenekleri Rapora Yazılsın")
        grp_yaz.setFixedWidth(300)
        yaz_l = QtWidgets.QHBoxLayout(grp_yaz)
        yaz_l.setContentsMargins(8, 12, 8, 6)
        self.rb_flt_evet = QtWidgets.QRadioButton("Evet")
        self.rb_flt_hayir = QtWidgets.QRadioButton("Hayır")
        self.rb_flt_hayir.setChecked(True)
        yaz_l.addWidget(self.rb_flt_evet)
        yaz_l.addWidget(self.rb_flt_hayir)
        yaz_l.addStretch(1)
        left_col.addWidget(grp_yaz)

        left_btns = QtWidgets.QHBoxLayout()
        self.btn_goster = zirve_metal_btn("Göster (F2)", min_h=24, primary_blue=True)
        self.btn_kapat = zirve_metal_btn("Kapat (Esc)", text_color="#8B0000", min_h=24)
        left_btns.addWidget(self.btn_goster)
        left_btns.addWidget(self.btn_kapat)
        left_col.addLayout(left_btns)
        top_row.addLayout(left_col)

        # Sağ: Rapor Filtreleri
        grp_flt = QtWidgets.QGroupBox("RAPOR FİLTRELERİ")
        flt_l = QtWidgets.QVBoxLayout(grp_flt)
        flt_l.setContentsMargins(8, 14, 8, 8)
        flt_l.setSpacing(5)

        grid = QtWidgets.QGridLayout()
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(4)

        self.chk_tarih = QtWidgets.QCheckBox("İrsaliye Tarihi")
        self.dt_bas = QtWidgets.QDateEdit(QtCore.QDate(QtCore.QDate.currentDate().year(), 1, 1))
        self.dt_bas.setDisplayFormat("dd.MM.yyyy")
        self.dt_bas.setCalendarPopup(True)
        self.dt_bit = QtWidgets.QDateEdit(QtCore.QDate.currentDate())
        self.dt_bit.setDisplayFormat("dd.MM.yyyy")
        self.dt_bit.setCalendarPopup(True)
        grid.addWidget(self.chk_tarih, 0, 0)
        grid.addWidget(self.dt_bas, 0, 1)
        grid.addWidget(QtWidgets.QLabel("—"), 0, 2)
        grid.addWidget(self.dt_bit, 0, 3)

        self.chk_tam_fat = QtWidgets.QCheckBox("Tamamı Faturalanan")
        self.chk_kismi_fat = QtWidgets.QCheckBox("Kısmi Faturalanan")
        self.chk_faturasiz = QtWidgets.QCheckBox("Faturalanmayan")
        self.chk_tam_fat.setChecked(True)
        self.chk_kismi_fat.setChecked(True)
        self.chk_faturasiz.setChecked(True)
        fat_row = QtWidgets.QHBoxLayout()
        fat_row.addWidget(self.chk_tam_fat)
        fat_row.addWidget(self.chk_kismi_fat)
        fat_row.addWidget(self.chk_faturasiz)
        grid.addWidget(QtWidgets.QLabel("İrsaliyeler:"), 1, 0)
        grid.addLayout(fat_row, 1, 1, 1, 3)

        self.ed_cari_bas = QtWidgets.QLineEdit()
        self.ed_cari_bas.setPlaceholderText("Başlangıç Cari Kodu")
        self.ed_cari_bit = QtWidgets.QLineEdit()
        self.ed_cari_bit.setPlaceholderText("Bitiş Cari Kodu")
        grid.addWidget(QtWidgets.QLabel("Başlangıç Cari:"), 2, 0)
        grid.addWidget(self.ed_cari_bas, 2, 1)
        grid.addWidget(QtWidgets.QLabel("Bitiş Cari:"), 2, 2)
        grid.addWidget(self.ed_cari_bit, 2, 3)

        self.cmb_sube = QtWidgets.QComboBox()
        self.cmb_sube.addItems(["<-- Hepsi -->", "MERKEZ", "ŞUBE 1"])
        self.cmb_depo = QtWidgets.QComboBox()
        self.cmb_depo.addItems(["<-- Hepsi -->", "MERKEZ", "DEPO2", "SUBE1"])
        self.ed_satici = QtWidgets.QLineEdit()
        self.ed_satici.setPlaceholderText("Satıcı Kodu")
        grid.addWidget(QtWidgets.QLabel("Şube Kodu:"), 3, 0)
        grid.addWidget(self.cmb_sube, 3, 1)
        grid.addWidget(QtWidgets.QLabel("Depo:"), 3, 2)
        grid.addWidget(self.cmb_depo, 3, 3)
        grid.addWidget(QtWidgets.QLabel("Satıcı:"), 4, 0)
        grid.addWidget(self.ed_satici, 4, 1)
        self.chk_ent1 = QtWidgets.QCheckBox("Ent. 1")
        self.chk_ent2 = QtWidgets.QCheckBox("Ent. 2")
        ent_r = QtWidgets.QHBoxLayout()
        ent_r.addWidget(self.chk_ent1)
        ent_r.addWidget(self.chk_ent2)
        grid.addLayout(ent_r, 4, 2, 1, 2)
        flt_l.addLayout(grid)

        grp_tur = QtWidgets.QGroupBox("İrsaliye Türü")
        tur_g = QtWidgets.QGridLayout(grp_tur)
        tur_g.setContentsMargins(8, 12, 8, 6)
        tur_g.setHorizontalSpacing(8)
        tur_g.setVerticalSpacing(2)
        self.tur_checks: list[QtWidgets.QCheckBox] = []
        for i, ad in enumerate(self.TUR_LISTESI):
            ck = QtWidgets.QCheckBox(ad)
            if i < 4:
                ck.setChecked(True)
            self.tur_checks.append(ck)
            tur_g.addWidget(ck, i % 4, i // 4)
        flt_l.addWidget(grp_tur)

        flt_btns = QtWidgets.QHBoxLayout()
        self.btn_temizle = zirve_metal_btn("Filtreleri Temizle", min_h=24)
        self.btn_excel = zirve_metal_btn("Excel / CSV", min_h=24)
        flt_btns.addWidget(self.btn_temizle)
        flt_btns.addWidget(self.btn_excel)
        flt_btns.addStretch(1)
        flt_l.addLayout(flt_btns)

        top_row.addWidget(grp_flt, 1)
        root.addLayout(top_row)

        self.tbl = QtWidgets.QTableWidget(0, 7)
        self.tbl.setHorizontalHeaderLabels([
            "Tarih", "Belge No", "Kategori", "Cari Ünvanı", "Depo", "Durum", "Genel Toplam"
        ])
        self.tbl.setStyleSheet(ZIRVE_BLUE_GRID_CSS)
        self.tbl.verticalHeader().setVisible(False)
        self.tbl.verticalHeader().setDefaultSectionSize(22)
        self.tbl.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl.horizontalHeader().setStretchLastSection(True)
        self.tbl.setColumnWidth(0, 95)
        self.tbl.setColumnWidth(1, 120)
        self.tbl.setColumnWidth(2, 145)
        self.tbl.setColumnWidth(3, 270)
        self.tbl.setColumnWidth(4, 100)
        self.tbl.setColumnWidth(5, 110)
        root.addWidget(self.tbl, 1)

        self.lbl_ozet = QtWidgets.QLabel("Kayıt: 0 | Toplam: 0,00 ₺")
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
        self.chk_tarih.setChecked(False)
        self.ed_cari_bas.clear()
        self.ed_cari_bit.clear()
        self.cmb_sube.setCurrentIndex(0)
        self.cmb_depo.setCurrentIndex(0)
        self.ed_satici.clear()
        for i, ck in enumerate(self.tur_checks):
            ck.setChecked(i < 4)
        self.run_report()

    def run_report(self) -> None:
        rows = self.repo.list_irsaliye_siparis(self.firma_id)
        depo_flt = self.cmb_depo.currentText().strip().upper()
        c_bas = self.ed_cari_bas.text().strip().upper()
        c_bit = self.ed_cari_bit.text().strip().upper()
        sat_flt = self.ed_satici.text().strip().upper()
        d_bas = self.dt_bas.date().toString("yyyy-MM-dd")
        d_bit = self.dt_bit.date().toString("yyyy-MM-dd")

        filtered: list[dict] = []
        for r in rows:
            if self.chk_tarih.isChecked():
                tar = str(r.get("tarih") or "")[:10]
                if tar < d_bas or tar > d_bit:
                    continue
            if depo_flt and "HEPSI" not in depo_flt:
                if str(r.get("depo_kodu") or "MERKEZ").upper() != depo_flt:
                    continue
            cunv = str(r.get("cari_unvan") or "").upper()
            if c_bas and c_bas not in cunv:
                continue
            if c_bit and cunv > c_bit and c_bit not in cunv:
                continue
            if sat_flt and sat_flt not in str(r.get("satici_kodu") or "").upper():
                continue
            filtered.append(r)

        self.tbl.setRowCount(len(filtered))
        tot = 0.0
        for idx, r in enumerate(filtered):
            genel = float(r.get("genel_toplam") or 0.0)
            tot += genel
            vals = [
                str(r.get("tarih") or "")[:10],
                str(r.get("belge_no") or ""),
                str(r.get("belge_kategorisi") or ""),
                str(r.get("cari_unvan") or ""),
                str(r.get("depo_kodu") or "MERKEZ"),
                str(r.get("durum") or "BEKLIYOR"),
                fmt_money(genel),
            ]
            for c_i, v in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(v)
                if c_i == 6:
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                self.tbl.setItem(idx, c_i, it)

        rid = self.btn_group.checkedId()
        r_ad = self.RAPOR_LISTESI[rid] if 0 <= rid < len(self.RAPOR_LISTESI) else "İrsaliye Raporu"
        self.lbl_ozet.setText(f"{r_ad}  |  Kayıt: {len(filtered)}  |  Genel Toplam: {fmt_money(tot)} ₺")

    def export_csv(self) -> None:
        path, _ = QtWidgets.QFileDialog.getSaveFileName(self, "İrsaliye Raporu Dışa Aktar", "irsaliye_raporu.csv", "CSV (*.csv)")
        if not path:
            return
        import csv
        with open(path, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f, delimiter=";")
            w.writerow([self.tbl.horizontalHeaderItem(c).text() for c in range(self.tbl.columnCount())])
            for r in range(self.tbl.rowCount()):
                w.writerow([self.tbl.item(r, c).text() if self.tbl.item(r, c) else "" for c in range(self.tbl.columnCount())])
        QtWidgets.QMessageBox.information(self, "Dışa Aktar", f"Rapor kaydedildi:\n{path}")


# =====================================================================
# 22) ÖDEME / TAHSİLAT TABLOSU PENCERESİ (zirve/KASA/18.png)
# =====================================================================
class ZirveOdemeTahsilatTablosuDialog(QtWidgets.QDialog):
    """Klasik Zirve Finansman Ödeme / Tahsilat Tablosu penceresi."""

    def __init__(self, repo: Repository, firma_id: int, parent=None) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.setWindowTitle("Ödeme / Tahsilat Tablosu")
        self.setMinimumSize(1100, 660)
        self.setStyleSheet(ZIRVE_FORM_DIALOG_QSS)

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(6, 6, 6, 6)
        root.setSpacing(6)

        # Üst metal buton şeridi
        top_btns = QtWidgets.QHBoxLayout()
        top_btns.setSpacing(5)
        self.btn_yeni = zirve_metal_btn("Yeni Kayıt (F3)", min_h=24, primary_blue=True)
        self.btn_incele = zirve_metal_btn("İncele (F4)", min_h=24)
        self.btn_duzelt = zirve_metal_btn("Düzelt (F7)", min_h=24)
        self.btn_sil = zirve_metal_btn("Sil (Ctrl+Del)", min_h=24)
        self.btn_rapor = zirve_metal_btn("Raporlar (F5)", min_h=24)
        self.btn_kapat = zirve_metal_btn("Kapat (Esc)", text_color="#8B0000", min_h=24)
        for b in (self.btn_yeni, self.btn_incele, self.btn_duzelt, self.btn_sil, self.btn_rapor, self.btn_kapat):
            top_btns.addWidget(b, 1)
        root.addLayout(top_btns)

        # Filtre satırı
        flt_row = QtWidgets.QHBoxLayout()
        flt_row.setSpacing(6)
        self.chk_tarih = QtWidgets.QCheckBox("Başlangıç / Bitiş Tarihi")
        self.dt_bas = QtWidgets.QDateEdit(QtCore.QDate(QtCore.QDate.currentDate().year(), 1, 1))
        self.dt_bas.setDisplayFormat("dd.MM.yyyy")
        self.dt_bas.setCalendarPopup(True)
        self.dt_bit = QtWidgets.QDateEdit(QtCore.QDate(QtCore.QDate.currentDate().year(), 12, 31))
        self.dt_bit.setDisplayFormat("dd.MM.yyyy")
        self.dt_bit.setCalendarPopup(True)
        self.ed_cari = QtWidgets.QLineEdit()
        self.ed_cari.setPlaceholderText("Cari Ünvanı")
        self.cmb_tur = QtWidgets.QComboBox()
        self.cmb_tur.addItems(["Hepsi", "Fatura", "Kasa", "Çek / Senet"])
        self.btn_filtrele = zirve_metal_btn("Filtrele", min_h=24)
        flt_row.addWidget(self.chk_tarih)
        flt_row.addWidget(self.dt_bas)
        flt_row.addWidget(self.dt_bit)
        flt_row.addWidget(QtWidgets.QLabel("Cari Ünvanı:"))
        flt_row.addWidget(self.ed_cari, 1)
        flt_row.addWidget(QtWidgets.QLabel("İşlem Türü:"))
        flt_row.addWidget(self.cmb_tur)
        flt_row.addWidget(self.btn_filtrele)
        root.addLayout(flt_row)

        # Orta splitter: Sol ÖDEMELER | Sağ TAHSİLATLAR
        split_lr = QtWidgets.QSplitter(QtCore.Qt.Horizontal)

        w_od = QtWidgets.QWidget()
        od_l = QtWidgets.QVBoxLayout(w_od)
        od_l.setContentsMargins(0, 0, 0, 0)
        od_l.setSpacing(4)
        od_hdr = QtWidgets.QHBoxLayout()
        lbl_od = QtWidgets.QLabel("ÖDEMELER")
        lbl_od.setStyleSheet("font-weight: bold; color: #8B0000;")
        self.rb_od_odenmeyen = QtWidgets.QRadioButton("Ödenmeyenler")
        self.rb_od_odenen = QtWidgets.QRadioButton("Ödenenler")
        self.rb_od_hepsi = QtWidgets.QRadioButton("Hepsi")
        self.rb_od_hepsi.setChecked(True)
        od_hdr.addWidget(lbl_od)
        od_hdr.addStretch(1)
        od_hdr.addWidget(self.rb_od_odenmeyen)
        od_hdr.addWidget(self.rb_od_odenen)
        od_hdr.addWidget(self.rb_od_hepsi)
        od_l.addLayout(od_hdr)

        self.tbl_odeme = QtWidgets.QTableWidget(0, 7)
        self.tbl_odeme.setHorizontalHeaderLabels(["Vade Tarihi", "İşlem Türü", "Evrak No", "Cari", "Tutar (TL)", "Kalan (TL)", "Ödenen (TL)"])
        self.tbl_odeme.setStyleSheet(ZIRVE_BLUE_GRID_CSS)
        self.tbl_odeme.verticalHeader().setVisible(False)
        self.tbl_odeme.verticalHeader().setDefaultSectionSize(22)
        self.tbl_odeme.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_odeme.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_odeme.horizontalHeader().setStretchLastSection(True)
        od_l.addWidget(self.tbl_odeme, 1)
        split_lr.addWidget(w_od)

        w_th = QtWidgets.QWidget()
        th_l = QtWidgets.QVBoxLayout(w_th)
        th_l.setContentsMargins(0, 0, 0, 0)
        th_l.setSpacing(4)
        th_hdr = QtWidgets.QHBoxLayout()
        lbl_th = QtWidgets.QLabel("TAHSİLATLAR")
        lbl_th.setStyleSheet("font-weight: bold; color: #0B4F6C;")
        self.rb_th_edilmeyen = QtWidgets.QRadioButton("Tahsil Edilmeyenler")
        self.rb_th_edilen = QtWidgets.QRadioButton("Tahsil Edilenler")
        self.rb_th_hepsi = QtWidgets.QRadioButton("Hepsi")
        self.rb_th_hepsi.setChecked(True)
        th_hdr.addWidget(lbl_th)
        th_hdr.addStretch(1)
        th_hdr.addWidget(self.rb_th_edilmeyen)
        th_hdr.addWidget(self.rb_th_edilen)
        th_hdr.addWidget(self.rb_th_hepsi)
        th_l.addLayout(th_hdr)

        self.tbl_tahsilat = QtWidgets.QTableWidget(0, 7)
        self.tbl_tahsilat.setHorizontalHeaderLabels(["Vade Tarihi", "İşlem Türü", "Evrak No", "Cari", "Tutar (TL)", "Kalan (TL)", "Tahsil Edl. (TL)"])
        self.tbl_tahsilat.setStyleSheet(ZIRVE_BLUE_GRID_CSS)
        self.tbl_tahsilat.verticalHeader().setVisible(False)
        self.tbl_tahsilat.verticalHeader().setDefaultSectionSize(22)
        self.tbl_tahsilat.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_tahsilat.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_tahsilat.horizontalHeader().setStretchLastSection(True)
        th_l.addWidget(self.tbl_tahsilat, 1)
        split_lr.addWidget(w_th)

        root.addWidget(split_lr, 2)

        # Alt detay tablosu (Kasa hareketleri)
        self.tbl_detay = QtWidgets.QTableWidget(0, 7)
        self.tbl_detay.setHorizontalHeaderLabels(["Tarih", "İşlem Türü", "Evrak No", "Açıklama", "Dvz", "Tutar (TL)", "Kasa"])
        self.tbl_detay.setStyleSheet(ZIRVE_BLUE_GRID_CSS)
        self.tbl_detay.verticalHeader().setVisible(False)
        self.tbl_detay.verticalHeader().setDefaultSectionSize(22)
        self.tbl_detay.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_detay.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_detay.horizontalHeader().setStretchLastSection(True)
        root.addWidget(self.tbl_detay, 1)

        self.lbl_ozet = QtWidgets.QLabel("Ödeme: 0,00 ₺  |  Tahsilat: 0,00 ₺  |  Kasa Hareketi: 0")
        self.lbl_ozet.setStyleSheet("font-weight: bold; color: #0B2545; padding: 3px 6px;")
        root.addWidget(self.lbl_ozet)

        self.btn_filtrele.clicked.connect(self.refresh_data)
        self.btn_kapat.clicked.connect(self.reject)
        self.btn_yeni.clicked.connect(self.refresh_data)
        self.btn_incele.clicked.connect(self.refresh_data)
        self.btn_duzelt.clicked.connect(self.refresh_data)
        self.btn_rapor.clicked.connect(self.refresh_data)
        for rb in (self.rb_od_odenmeyen, self.rb_od_odenen, self.rb_od_hepsi, self.rb_th_edilmeyen, self.rb_th_edilen, self.rb_th_hepsi):
            rb.toggled.connect(self.refresh_data)

        QtWidgets.QShortcut(QtGui.QKeySequence("Escape"), self, activated=self.reject)

        self.refresh_data()

    def refresh_data(self) -> None:
        cari_flt = self.ed_cari.text().strip().upper()
        d_bas = self.dt_bas.date().toString("yyyy-MM-dd")
        d_bit = self.dt_bit.date().toString("yyyy-MM-dd")

        faturalar = self.repo.list_faturalar(self.firma_id)
        odemeler: list[dict] = []
        tahsilatlar: list[dict] = []
        for f in faturalar:
            if cari_flt and cari_flt not in str(f.get("cari_unvan") or "").upper():
                continue
            tar = str(f.get("vade_tarihi") or f.get("tarih") or "")[:10]
            if self.chk_tarih.isChecked() and (tar < d_bas or tar > d_bit):
                continue
            ft = str(f.get("fatura_turu") or "").upper()
            if ft in ("ALIS", "SATIS_IADE"):
                odemeler.append(f)
            else:
                tahsilatlar.append(f)

        def _fill_ft(tbl: QtWidgets.QTableWidget, items: list[dict]) -> float:
            tbl.setRowCount(len(items))
            tot = 0.0
            for i, f in enumerate(items):
                tutar = float(f.get("genel_toplam") or 0.0)
                odenen = float(f.get("odenen_tutar") or 0.0)
                kalan = max(0.0, round(tutar - odenen, 2))
                tot += tutar
                vals = [
                    str(f.get("vade_tarihi") or f.get("tarih") or "")[:10],
                    str(f.get("fatura_turu") or ""),
                    str(f.get("fatura_no") or ""),
                    str(f.get("cari_unvan") or ""),
                    fmt_money(tutar),
                    fmt_money(kalan),
                    fmt_money(odenen),
                ]
                for c_i, v in enumerate(vals):
                    it = QtWidgets.QTableWidgetItem(v)
                    if c_i >= 4:
                        it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                    tbl.setItem(i, c_i, it)
            return tot

        tot_od = _fill_ft(self.tbl_odeme, odemeler)
        tot_th = _fill_ft(self.tbl_tahsilat, tahsilatlar)

        kasa_hrk = self.repo.list_kasa_hareketleri(self.firma_id)
        self.tbl_detay.setRowCount(len(kasa_hrk))
        for i, h in enumerate(kasa_hrk):
            tutar = float(h.get("giris") or 0.0) or float(h.get("cikis") or 0.0)
            tur = "TAHSİLAT" if float(h.get("giris") or 0.0) > 0 else "ÖDEME"
            vals = [
                str(h.get("tarih") or "")[:10],
                tur,
                str(h.get("belge_no") or ""),
                str(h.get("aciklama") or ""),
                str(h.get("doviz") or "TL"),
                fmt_money(tutar),
                str(h.get("kasa_adi") or ""),
            ]
            for c_i, v in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(v)
                if c_i == 5:
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                self.tbl_detay.setItem(i, c_i, it)

        self.lbl_ozet.setText(
            f"Ödemeler Toplamı: {fmt_money(tot_od)} ₺  |  Tahsilatlar Toplamı: {fmt_money(tot_th)} ₺  |  Kasa Hareketi: {len(kasa_hrk)}"
        )


# =====================================================================
# 23) ÇEK / SENET -- DURUM DEĞİŞTİRME (zirve/KASA/19.png)
# =====================================================================
class ZirveCekSenetDurumDegistirDialog(QtWidgets.QDialog):
    """Klasik Zirve Finansman Çek / Senet Durum Değiştirme penceresi."""

    DURUMLAR = [
        ("Tahsil Edildi (Kasaya)", "TAHSIL_EDILDI"),
        ("Bankaya Tahsile Verildi", "BANKA_TAHSIL"),
        ("Bankaya Teminata Verildi", "BANKA_TEMINAT"),
        ("Ciro Edildi", "CIROLU"),
        ("Ödendi (Kendi Çek/Senet)", "ODENDI"),
        ("Karşılıksız", "KARSILIKSIZ"),
        ("İade Edildi", "IADE"),
        ("Portföyde", "PORTFOYDE"),
    ]

    def __init__(self, repo: Repository, firma_id: int, parent=None) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.updated_count = 0
        self.setWindowTitle("Çek / Senet — Durum Değiştirme")
        self.setMinimumSize(1040, 640)
        self.setStyleSheet(ZIRVE_FORM_DIALOG_QSS)

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(6)

        lbl_head = QtWidgets.QLabel("Durum Değiştirme")
        lbl_head.setAlignment(QtCore.Qt.AlignCenter)
        lbl_head.setStyleSheet("font-size: 15px; font-weight: bold; color: #8B0000;")
        root.addWidget(lbl_head)

        # Üst form gridi
        grp_top = QtWidgets.QGroupBox()
        g = QtWidgets.QGridLayout(grp_top)
        g.setContentsMargins(8, 8, 8, 8)
        g.setHorizontalSpacing(8)
        g.setVerticalSpacing(5)

        self.dt_bordro = QtWidgets.QDateEdit(QtCore.QDate.currentDate())
        self.dt_bordro.setDisplayFormat("dd.MM.yyyy")
        self.dt_bordro.setCalendarPopup(True)
        self.ed_bordro_no = QtWidgets.QLineEdit("DD0001")
        self.cmb_ent = QtWidgets.QComboBox()
        self.cmb_ent.addItems(["1", "2", "1,2"])
        self.tm_saat = QtWidgets.QTimeEdit(QtCore.QTime.currentTime())
        self.tm_saat.setDisplayFormat("HH:mm:ss")
        self.cmb_devir = QtWidgets.QComboBox()
        self.cmb_devir.addItems(["Hayır", "Evet"])
        self.ed_departman = QtWidgets.QLineEdit()

        g.addWidget(QtWidgets.QLabel("Bordro Tarihi:"), 0, 0)
        g.addWidget(self.dt_bordro, 0, 1)
        g.addWidget(QtWidgets.QLabel("Bordro No:"), 0, 2)
        g.addWidget(self.ed_bordro_no, 0, 3)
        g.addWidget(QtWidgets.QLabel("Ent. Kodu:"), 0, 4)
        g.addWidget(self.cmb_ent, 0, 5)
        g.addWidget(QtWidgets.QLabel("Saat:"), 0, 6)
        g.addWidget(self.tm_saat, 0, 7)
        g.addWidget(QtWidgets.QLabel("Devir?:"), 0, 8)
        g.addWidget(self.cmb_devir, 0, 9)
        g.addWidget(QtWidgets.QLabel("Departman:"), 0, 10)
        g.addWidget(self.ed_departman, 0, 11)

        self.rb_musteri = QtWidgets.QRadioButton("Çek/Senet")
        self.rb_kendi = QtWidgets.QRadioButton("Kendi Çekimiz/Senetimiz")
        self.rb_musteri.setChecked(True)
        self.cmb_yeni_durum = QtWidgets.QComboBox()
        for lbl, code in self.DURUMLAR:
            self.cmb_yeni_durum.addItem(lbl, code)

        g.addWidget(self.rb_musteri, 1, 0, 1, 2)
        g.addWidget(self.rb_kendi, 1, 2, 1, 3)
        g.addWidget(QtWidgets.QLabel("Yeni Durum:"), 1, 5)
        g.addWidget(self.cmb_yeni_durum, 1, 6, 1, 6)

        self.cmb_kasa = QtWidgets.QComboBox()
        self.cmb_kasa.addItem("Seçiniz...", None)
        for k in self.repo.list_kasalar(self.firma_id):
            self.cmb_kasa.addItem(f"{k['kod']} - {k['ad']}", int(k["id"]))
        self.ed_muh_kasa = QtWidgets.QLineEdit("100.01")

        self.cmb_banka = QtWidgets.QComboBox()
        self.cmb_banka.addItem("Seçiniz...", None)
        for b in self.repo.list_bankalar(self.firma_id):
            self.cmb_banka.addItem(f"{b['kod']} - {b['banka_adi']}", int(b["id"]))
        self.ed_muh_banka = QtWidgets.QLineEdit("102.01")

        g.addWidget(QtWidgets.QLabel("Kasa Adı:"), 2, 0)
        g.addWidget(self.cmb_kasa, 2, 1, 1, 5)
        g.addWidget(QtWidgets.QLabel("Muh. Kodu (F1):"), 2, 6)
        g.addWidget(self.ed_muh_kasa, 2, 7, 1, 5)

        g.addWidget(QtWidgets.QLabel("Banka Adı:"), 3, 0)
        g.addWidget(self.cmb_banka, 3, 1, 1, 5)
        g.addWidget(QtWidgets.QLabel("Muh. Kodu (F1):"), 3, 6)
        g.addWidget(self.ed_muh_banka, 3, 7, 1, 5)

        self.ed_islem_yapan = QtWidgets.QLineEdit()
        self.ed_aciklama = QtWidgets.QLineEdit()
        self.sp_masraf = QtWidgets.QDoubleSpinBox()
        self.sp_masraf.setRange(0.0, 9999999.0)
        self.sp_masraf.setDecimals(2)
        self.ed_gider_muh = QtWidgets.QLineEdit("770.01")

        g.addWidget(QtWidgets.QLabel("İşlemi Yapan:"), 4, 0)
        g.addWidget(self.ed_islem_yapan, 4, 1, 1, 3)
        g.addWidget(QtWidgets.QLabel("Açıklama:"), 4, 4)
        g.addWidget(self.ed_aciklama, 4, 5, 1, 7)

        g.addWidget(QtWidgets.QLabel("Masraf (TL):"), 5, 0)
        g.addWidget(self.sp_masraf, 5, 1, 1, 2)
        g.addWidget(QtWidgets.QLabel("Gider Muh. Kodu:"), 5, 6)
        g.addWidget(self.ed_gider_muh, 5, 7, 1, 5)
        root.addWidget(grp_top)

        # Araç düğmeleri
        mid_tb = QtWidgets.QHBoxLayout()
        self.btn_tumunu = zirve_metal_btn("Tümünü Seç (F4)", min_h=24)
        self.btn_yenile = zirve_metal_btn("Evrak Listesini Yenile", min_h=24)
        mid_tb.addWidget(self.btn_tumunu)
        mid_tb.addWidget(self.btn_yenile)
        mid_tb.addStretch(1)
        root.addLayout(mid_tb)

        # Çek/Senet seçim tablosu
        self.tbl = QtWidgets.QTableWidget(0, 9)
        self.tbl.setHorizontalHeaderLabels([
            "Seç", "Tür", "Vade Tarihi", "Portföy No", "Para Cinsi", "Tutar (TL)", "Çek/Senet No", "Mevcut Durum", "Borçlu / Keşideci"
        ])
        self.tbl.setStyleSheet(ZIRVE_BLUE_GRID_CSS)
        self.tbl.verticalHeader().setVisible(False)
        self.tbl.verticalHeader().setDefaultSectionSize(22)
        self.tbl.horizontalHeader().setStretchLastSection(True)
        self.tbl.setColumnWidth(0, 40)
        self.tbl.setColumnWidth(1, 120)
        self.tbl.setColumnWidth(2, 95)
        self.tbl.setColumnWidth(3, 105)
        self.tbl.setColumnWidth(4, 75)
        self.tbl.setColumnWidth(5, 105)
        self.tbl.setColumnWidth(6, 110)
        self.tbl.setColumnWidth(7, 115)
        root.addWidget(self.tbl, 1)

        bot = QtWidgets.QHBoxLayout()
        bot.setSpacing(8)
        self.btn_kaydet_cik = zirve_metal_btn("Kaydet / Çık (F2)", min_h=26, primary_blue=True)
        self.btn_kaydet_yeni = zirve_metal_btn("Kaydet / Yeni Bordro (F6)", min_h=26)
        self.btn_kapat = zirve_metal_btn("Kapat (Esc)", text_color="#8B0000", min_h=26)
        bot.addStretch(1)
        bot.addWidget(self.btn_kaydet_cik)
        bot.addWidget(self.btn_kaydet_yeni)
        bot.addWidget(self.btn_kapat)
        bot.addStretch(1)
        root.addLayout(bot)

        self.btn_tumunu.clicked.connect(self._toggle_all)
        self.btn_yenile.clicked.connect(self.load_evraklar)
        self.btn_kaydet_cik.clicked.connect(lambda: self.apply_status_change(close_after=True, show_msg=True))
        self.btn_kaydet_yeni.clicked.connect(lambda: self.apply_status_change(close_after=False, show_msg=True))
        self.btn_kapat.clicked.connect(self.reject)

        QtWidgets.QShortcut(QtGui.QKeySequence("F2"), self, activated=lambda: self.apply_status_change(close_after=True, show_msg=True))
        QtWidgets.QShortcut(QtGui.QKeySequence("Escape"), self, activated=self.reject)

        self.load_evraklar()

    def load_evraklar(self) -> None:
        rows = self.repo.list_cek_senetler(self.firma_id)
        self.tbl.setRowCount(len(rows))
        for i, r in enumerate(rows):
            chk = QtWidgets.QTableWidgetItem("")
            chk.setFlags(QtCore.Qt.ItemIsUserCheckable | QtCore.Qt.ItemIsEnabled | QtCore.Qt.ItemIsSelectable)
            chk.setCheckState(QtCore.Qt.Unchecked)
            chk.setData(QtCore.Qt.UserRole, int(r["id"]))
            self.tbl.setItem(i, 0, chk)
            vals = [
                str(r.get("evrak_tipi") or ""),
                str(r.get("vade_tarihi") or "")[:10],
                str(r.get("portfoy_no") or ""),
                str(r.get("doviz") or "TL"),
                fmt_money(float(r.get("tutar") or 0.0)),
                str(r.get("evrak_no") or ""),
                str(r.get("durum") or ""),
                str(r.get("kesideci") or r.get("cari_unvan") or ""),
            ]
            for c_i, v in enumerate(vals, start=1):
                it = QtWidgets.QTableWidgetItem(v)
                if c_i == 5:
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                self.tbl.setItem(i, c_i, it)

    def _toggle_all(self) -> None:
        all_chk = all(
            self.tbl.item(r, 0) and self.tbl.item(r, 0).checkState() == QtCore.Qt.Checked
            for r in range(self.tbl.rowCount())
        ) if self.tbl.rowCount() > 0 else False
        st = QtCore.Qt.Unchecked if all_chk else QtCore.Qt.Checked
        for r in range(self.tbl.rowCount()):
            if self.tbl.item(r, 0):
                self.tbl.item(r, 0).setCheckState(st)

    def apply_status_change(self, close_after: bool = True, show_msg: bool = True) -> int:
        yeni_durum = str(self.cmb_yeni_durum.currentData() or "TAHSIL_EDILDI")
        tarih = self.dt_bordro.date().toString("yyyy-MM-dd")
        banka_id = self.cmb_banka.currentData()
        cnt = 0
        for r in range(self.tbl.rowCount()):
            it0 = self.tbl.item(r, 0)
            if it0 and it0.checkState() == QtCore.Qt.Checked:
                cs_id = int(it0.data(QtCore.Qt.UserRole) or 0)
                if cs_id > 0:
                    self.repo.cek_senet_islem_yap(cs_id, yeni_durum, tarih, banka_id=banka_id)
                    cnt += 1
        if cnt == 0:
            if show_msg:
                QtWidgets.QMessageBox.warning(self, "Seçim Yok", "Durumu değiştirilecek en az bir çek/senet seçiniz.")
            return 0
        self.updated_count = cnt
        self.load_evraklar()
        if show_msg:
            QtWidgets.QMessageBox.information(self, "Durum Değiştirme", f"{cnt} adet çek/senet durumu '{yeni_durum}' olarak güncellendi.")
        if close_after:
            self.accept()
        return cnt


# =====================================================================
# 24) BANKA KREDİSİ VE TAKSİT PLANI (zirve/banka/120358.png)
# =====================================================================
class ZirveBankaKredisiDialog(QtWidgets.QDialog):
    """Klasik Zirve Finansman Banka Kredisi ve Taksit Planı penceresi."""

    def __init__(self, repo: Repository, firma_id: int, parent=None) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.saved_kredi: dict | None = None
        self.setWindowTitle("Banka Kredisi ve Taksit Planı")
        self.setMinimumSize(980, 600)
        self.setStyleSheet(ZIRVE_FORM_DIALOG_QSS)

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(6)

        grp = QtWidgets.QGroupBox("Kredi Bilgileri")
        g = QtWidgets.QGridLayout(grp)
        g.setContentsMargins(8, 14, 8, 8)
        g.setHorizontalSpacing(8)
        g.setVerticalSpacing(5)

        self.dt_tarih = QtWidgets.QDateEdit(QtCore.QDate.currentDate())
        self.dt_tarih.setDisplayFormat("dd.MM.yyyy")
        self.dt_tarih.setCalendarPopup(True)
        self.ed_kredi_no = QtWidgets.QLineEdit("KRD-2026-001")
        self.cmb_banka = QtWidgets.QComboBox()
        for b in self.repo.list_bankalar(self.firma_id):
            self.cmb_banka.addItem(f"{b['kod']} - {b['banka_adi']}", int(b["id"]))
        self.sp_faiz = QtWidgets.QDoubleSpinBox()
        self.sp_faiz.setRange(0.0, 50.0)
        self.sp_faiz.setDecimals(2)
        self.sp_faiz.setValue(3.49)
        self.cmb_doviz = QtWidgets.QComboBox()
        self.cmb_doviz.addItems(["TL", "USD", "EUR"])
        self.sp_tutar = QtWidgets.QDoubleSpinBox()
        self.sp_tutar.setRange(100.0, 999999999.0)
        self.sp_tutar.setDecimals(2)
        self.sp_tutar.setValue(120000.0)
        self.sp_taksit = QtWidgets.QSpinBox()
        self.sp_taksit.setRange(1, 120)
        self.sp_taksit.setValue(12)
        self.sp_bsmv = QtWidgets.QDoubleSpinBox()
        self.sp_bsmv.setRange(0.0, 30.0)
        self.sp_bsmv.setValue(5.0)
        self.sp_kkdf = QtWidgets.QDoubleSpinBox()
        self.sp_kkdf.setRange(0.0, 30.0)
        self.sp_kkdf.setValue(0.0)
        self.ed_aciklama = QtWidgets.QLineEdit()
        self.btn_plan = zirve_metal_btn("Taksit Planı Oluştur", min_h=24, primary_blue=True)

        g.addWidget(QtWidgets.QLabel("Tarih:"), 0, 0)
        g.addWidget(self.dt_tarih, 0, 1)
        g.addWidget(QtWidgets.QLabel("Kredi No:"), 0, 2)
        g.addWidget(self.ed_kredi_no, 0, 3)
        g.addWidget(QtWidgets.QLabel("Banka:"), 0, 4)
        g.addWidget(self.cmb_banka, 0, 5, 1, 3)

        g.addWidget(QtWidgets.QLabel("Kredi Tutarı:"), 1, 0)
        g.addWidget(self.sp_tutar, 1, 1)
        g.addWidget(QtWidgets.QLabel("Faiz Oranı (%):"), 1, 2)
        g.addWidget(self.sp_faiz, 1, 3)
        g.addWidget(QtWidgets.QLabel("Taksit Sayısı:"), 1, 4)
        g.addWidget(self.sp_taksit, 1, 5)
        g.addWidget(QtWidgets.QLabel("Döviz Cinsi:"), 1, 6)
        g.addWidget(self.cmb_doviz, 1, 7)

        g.addWidget(QtWidgets.QLabel("BSMV (%):"), 2, 0)
        g.addWidget(self.sp_bsmv, 2, 1)
        g.addWidget(QtWidgets.QLabel("KKDF (%):"), 2, 2)
        g.addWidget(self.sp_kkdf, 2, 3)
        g.addWidget(QtWidgets.QLabel("Açıklama:"), 2, 4)
        g.addWidget(self.ed_aciklama, 2, 5, 1, 2)
        g.addWidget(self.btn_plan, 2, 7)
        root.addWidget(grp)

        self.tbl_taksit = QtWidgets.QTableWidget(0, 8)
        self.tbl_taksit.setHorizontalHeaderLabels([
            "No", "Taksit Tarihi", "Ödendi mi?", "Taksit Tutarı", "Ana Para Tutarı", "Faiz Tutarı", "BSMV Tutarı", "KKDF Tutarı"
        ])
        self.tbl_taksit.setStyleSheet(ZIRVE_BLUE_GRID_CSS)
        self.tbl_taksit.verticalHeader().setVisible(False)
        self.tbl_taksit.verticalHeader().setDefaultSectionSize(22)
        self.tbl_taksit.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_taksit.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_taksit.horizontalHeader().setStretchLastSection(True)
        root.addWidget(self.tbl_taksit, 1)

        bot = QtWidgets.QHBoxLayout()
        bot.setSpacing(8)
        self.btn_odeme = zirve_metal_btn("Taksit Ödemesi İşle", min_h=24)
        self.btn_kaydet = zirve_metal_btn("Kaydet / Çık (F2)", min_h=24, primary_blue=True)
        self.btn_kapat = zirve_metal_btn("Kapat (Esc)", text_color="#8B0000", min_h=24)
        bot.addWidget(self.btn_odeme)
        bot.addStretch(1)
        bot.addWidget(self.btn_kaydet)
        bot.addWidget(self.btn_kapat)
        root.addLayout(bot)

        self.btn_plan.clicked.connect(self.generate_plan)
        self.btn_odeme.clicked.connect(self._mark_selected_paid)
        self.btn_kaydet.clicked.connect(lambda: self.save_kredi(show_msg=True))
        self.btn_kapat.clicked.connect(self.reject)

        QtWidgets.QShortcut(QtGui.QKeySequence("F2"), self, activated=lambda: self.save_kredi(show_msg=True))
        QtWidgets.QShortcut(QtGui.QKeySequence("Escape"), self, activated=self.reject)

        self.generate_plan()

    def generate_plan(self) -> list[dict]:
        p = float(self.sp_tutar.value())
        n = int(self.sp_taksit.value())
        r = float(self.sp_faiz.value()) / 100.0
        bsmv_r = float(self.sp_bsmv.value()) / 100.0
        kkdf_r = float(self.sp_kkdf.value()) / 100.0

        if r > 0:
            base_taksit = p * (r * (1.0 + r) ** n) / (((1.0 + r) ** n) - 1.0)
        else:
            base_taksit = p / max(1, n)

        kalan = p
        plan: list[dict] = []
        bas_tar = self.dt_tarih.date()
        self.tbl_taksit.setRowCount(n)
        for i in range(1, n + 1):
            faiz = round(kalan * r, 2)
            anapara = round(min(kalan, base_taksit - faiz), 2) if i < n else round(kalan, 2)
            bsmv = round(faiz * bsmv_r, 2)
            kkdf = round(faiz * kkdf_r, 2)
            taksit = round(anapara + faiz + bsmv + kkdf, 2)
            kalan = max(0.0, round(kalan - anapara, 2))
            vade = bas_tar.addMonths(i).toString("dd.MM.yyyy")
            row_d = {
                "no": i,
                "tarih": vade,
                "odendi": "Hayır",
                "taksit": taksit,
                "anapara": anapara,
                "faiz": faiz,
                "bsmv": bsmv,
                "kkdf": kkdf,
            }
            plan.append(row_d)
            vals = [
                str(i), vade, "Hayır",
                fmt_money(taksit), fmt_money(anapara), fmt_money(faiz), fmt_money(bsmv), fmt_money(kkdf),
            ]
            for c_i, v in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(v)
                if c_i >= 3:
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                self.tbl_taksit.setItem(i - 1, c_i, it)
        return plan

    def _mark_selected_paid(self) -> None:
        r = self.tbl_taksit.currentRow()
        if r >= 0 and self.tbl_taksit.item(r, 2):
            self.tbl_taksit.item(r, 2).setText("Evet")

    def save_kredi(self, show_msg: bool = True) -> dict:
        plan = []
        for r in range(self.tbl_taksit.rowCount()):
            plan.append({
                "no": int(self.tbl_taksit.item(r, 0).text() if self.tbl_taksit.item(r, 0) else r + 1),
                "tarih": self.tbl_taksit.item(r, 1).text() if self.tbl_taksit.item(r, 1) else "",
                "odendi": self.tbl_taksit.item(r, 2).text() if self.tbl_taksit.item(r, 2) else "Hayır",
                "taksit": self.tbl_taksit.item(r, 3).text() if self.tbl_taksit.item(r, 3) else "0,00",
            })
        kredi = {
            "tarih": self.dt_tarih.date().toString("yyyy-MM-dd"),
            "kredi_no": self.ed_kredi_no.text().strip() or "KRD-2026-001",
            "banka": self.cmb_banka.currentText(),
            "tutar": float(self.sp_tutar.value()),
            "faiz_orani": float(self.sp_faiz.value()),
            "taksit_sayisi": int(self.sp_taksit.value()),
            "doviz": self.cmb_doviz.currentText(),
            "aciklama": self.ed_aciklama.text().strip(),
            "plan": plan,
        }
        key = f"zirve_banka_kredileri_{self.firma_id}"
        krediler = _load_kv_json(self.repo, key, [])
        krediler.append(kredi)
        _save_kv_json(self.repo, key, krediler)
        self.saved_kredi = kredi
        if show_msg:
            QtWidgets.QMessageBox.information(self, "Banka Kredisi", f"Kredi planı kaydedildi: {kredi['kredi_no']}")
            self.accept()
        return kredi


# =====================================================================
# 25) MİZAN PENCERESİ (zirve/gider ve genel muhasebe/gen muh 2.png)
# =====================================================================
class ZirveMizanDialog(QtWidgets.QDialog):
    """Klasik Zirve Finansman Mizan penceresi."""

    MIZAN_TURLERI = [
        "Aylık Mizan",
        "İki Tarih Arası (Kapanış Hariç)",
        "İki Tarih Arası (Kapanış Dahil)",
        "Aylara Göre Mizan (Detay)",
        "Aylık Mizan (Ana Hesap)",
        "Açılış Mizanı",
        "Kapanış Mizanı",
        "Şablon Mizan",
        "İki Tarih Arası (Açılış Hariç)",
        "İki Tar. Arası (Açıl. ve Kap. Hariç)",
    ]

    MIZAN_TIPLERI = [
        "Normal",
        "Şubelere Göre Mizan",
        "Masr. Merkezlerine Göre Mizan",
        "Stoklu Mizan",
        "Dövizlere Göre Mizan",
        "Dövizli Mizan",
    ]

    def __init__(self, repo: Repository, firma_id: int, parent=None) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.setWindowTitle("Mizan")
        self.setMinimumSize(1080, 660)
        self.setStyleSheet(ZIRVE_FORM_DIALOG_QSS)

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(6, 6, 6, 6)
        root.setSpacing(6)

        # Üst: Mizan Türü (10 radyo)
        grp_tur = QtWidgets.QGroupBox("Mizan Türü")
        tur_g = QtWidgets.QGridLayout(grp_tur)
        tur_g.setContentsMargins(8, 12, 8, 6)
        tur_g.setHorizontalSpacing(12)
        tur_g.setVerticalSpacing(2)
        self.tur_group = QtWidgets.QButtonGroup(self)
        self.tur_radios: list[QtWidgets.QRadioButton] = []
        for i, ad in enumerate(self.MIZAN_TURLERI):
            rb = QtWidgets.QRadioButton(ad)
            if i == 1:
                rb.setChecked(True)
            self.tur_group.addButton(rb, i)
            self.tur_radios.append(rb)
            tur_g.addWidget(rb, i % 2, i // 2)
        root.addWidget(grp_tur)

        # Orta satır: Sol filtreler + Sağ Mizan Tipi & Butonlar
        mid_row = QtWidgets.QHBoxLayout()
        mid_row.setSpacing(6)

        grp_flt = QtWidgets.QGroupBox()
        flt_g = QtWidgets.QGridLayout(grp_flt)
        flt_g.setContentsMargins(8, 8, 8, 8)
        flt_g.setHorizontalSpacing(8)
        flt_g.setVerticalSpacing(4)

        self.ed_bas_kod = QtWidgets.QLineEdit("100")
        self.ed_bit_kod = QtWidgets.QLineEdit("961")
        self.dt_bas = QtWidgets.QDateEdit(QtCore.QDate(QtCore.QDate.currentDate().year(), 1, 1))
        self.dt_bas.setDisplayFormat("dd.MM.yyyy")
        self.dt_bas.setCalendarPopup(True)
        self.dt_bit = QtWidgets.QDateEdit(QtCore.QDate(QtCore.QDate.currentDate().year(), 12, 31))
        self.dt_bit.setDisplayFormat("dd.MM.yyyy")
        self.dt_bit.setCalendarPopup(True)
        self.cmb_doviz = QtWidgets.QComboBox()
        self.cmb_doviz.addItems(["TL", "USD", "EUR"])
        self.cmb_borc_alacak = QtWidgets.QComboBox()
        self.cmb_borc_alacak.addItems(["Tümü", "Borçlu", "Alacaklı"])
        self.chk_sadece_hareket = QtWidgets.QCheckBox("Sadece hareket görenler")
        self.chk_sadece_hareket.setChecked(False)

        flt_g.addWidget(QtWidgets.QLabel("Başlangıç Hesap Kodu (F1):"), 0, 0)
        flt_g.addWidget(self.ed_bas_kod, 0, 1, 1, 3)
        flt_g.addWidget(QtWidgets.QLabel("Bitiş Hesap Kodu (F9):"), 1, 0)
        flt_g.addWidget(self.ed_bit_kod, 1, 1, 1, 3)
        flt_g.addWidget(QtWidgets.QLabel("Başlangıç Tarihi:"), 2, 0)
        flt_g.addWidget(self.dt_bas, 2, 1)
        flt_g.addWidget(QtWidgets.QLabel("Bitiş Tarihi:"), 2, 2)
        flt_g.addWidget(self.dt_bit, 2, 3)
        flt_g.addWidget(QtWidgets.QLabel("Para Birimi:"), 3, 0)
        flt_g.addWidget(self.cmb_doviz, 3, 1)
        flt_g.addWidget(QtWidgets.QLabel("Borçlu / Alacaklı:"), 3, 2)
        flt_g.addWidget(self.cmb_borc_alacak, 3, 3)
        flt_g.addWidget(self.chk_sadece_hareket, 4, 0, 1, 4)
        mid_row.addWidget(grp_flt, 1)

        right_col = QtWidgets.QVBoxLayout()
        right_col.setSpacing(6)
        grp_tip = QtWidgets.QGroupBox("Mizan Tipi")
        tip_g = QtWidgets.QGridLayout(grp_tip)
        tip_g.setContentsMargins(8, 12, 8, 6)
        self.tip_radios: list[QtWidgets.QRadioButton] = []
        for i, ad in enumerate(self.MIZAN_TIPLERI):
            rb = QtWidgets.QRadioButton(ad)
            if i == 0:
                rb.setChecked(True)
            self.tip_radios.append(rb)
            tip_g.addWidget(rb, i % 3, i // 3)
        right_col.addWidget(grp_tip)

        btn_g = QtWidgets.QGridLayout()
        btn_g.setSpacing(4)
        self.btn_yenile = zirve_metal_btn("Mizan Yenile (F2)", min_h=24, primary_blue=True)
        self.btn_aylik = zirve_metal_btn("Aylık Özet F5", min_h=24)
        self.btn_excel = zirve_metal_btn("Excel Ctrl+Shift+L", min_h=24)
        self.btn_kapat = zirve_metal_btn("Kapat (Esc)", text_color="#8B0000", min_h=24)
        btn_g.addWidget(self.btn_yenile, 0, 0)
        btn_g.addWidget(self.btn_aylik, 0, 1)
        btn_g.addWidget(self.btn_excel, 1, 0)
        btn_g.addWidget(self.btn_kapat, 1, 1)
        right_col.addLayout(btn_g)
        mid_row.addLayout(right_col, 1)
        root.addLayout(mid_row)

        # Hızlı bul satırı
        bul_row = QtWidgets.QHBoxLayout()
        self.ed_kod_bul = QtWidgets.QLineEdit()
        self.ed_kod_bul.setPlaceholderText("Hesap Kodu Bul...")
        self.ed_ad_bul = QtWidgets.QLineEdit()
        self.ed_ad_bul.setPlaceholderText("Hesap Adı Bul...")
        bul_row.addWidget(QtWidgets.QLabel("Hesap Kodu Bul:"))
        bul_row.addWidget(self.ed_kod_bul)
        bul_row.addWidget(QtWidgets.QLabel("Hesap Adı Bul:"))
        bul_row.addWidget(self.ed_ad_bul, 1)
        root.addLayout(bul_row)

        self.tbl = QtWidgets.QTableWidget(0, 7)
        self.tbl.setHorizontalHeaderLabels([
            "Hesap Kodu", "Hesap Adı", "Detay", "Borç Toplamı", "Alacak Toplamı", "Borç Bakiye", "Alacak Bakiye"
        ])
        self.tbl.setStyleSheet(ZIRVE_BLUE_GRID_CSS)
        self.tbl.verticalHeader().setVisible(False)
        self.tbl.verticalHeader().setDefaultSectionSize(22)
        self.tbl.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl.horizontalHeader().setStretchLastSection(True)
        self.tbl.setColumnWidth(0, 110)
        self.tbl.setColumnWidth(1, 310)
        self.tbl.setColumnWidth(2, 55)
        self.tbl.setColumnWidth(3, 130)
        self.tbl.setColumnWidth(4, 130)
        self.tbl.setColumnWidth(5, 130)
        root.addWidget(self.tbl, 1)

        self.lbl_toplam = QtWidgets.QLabel("Toplam :  Borç: 0,00 ₺  |  Alacak: 0,00 ₺  |  Borç Bakiye: 0,00 ₺  |  Alacak Bakiye: 0,00 ₺")
        self.lbl_toplam.setStyleSheet("font-weight: bold; color: #0B2545; padding: 3px 6px;")
        root.addWidget(self.lbl_toplam)

        self.btn_yenile.clicked.connect(self.refresh_mizan)
        self.btn_aylik.clicked.connect(self._open_aylik_ozet)
        self.btn_excel.clicked.connect(self._export_csv)
        self.btn_kapat.clicked.connect(self.reject)
        self.ed_kod_bul.textChanged.connect(self.refresh_mizan)
        self.ed_ad_bul.textChanged.connect(self.refresh_mizan)
        self.chk_sadece_hareket.toggled.connect(self.refresh_mizan)

        QtWidgets.QShortcut(QtGui.QKeySequence("F2"), self, activated=self.refresh_mizan)
        QtWidgets.QShortcut(QtGui.QKeySequence("F5"), self, activated=self._open_aylik_ozet)
        QtWidgets.QShortcut(QtGui.QKeySequence("Escape"), self, activated=self.reject)

        self.refresh_mizan()

    def refresh_mizan(self) -> None:
        bas_t = self.dt_bas.date().toString("yyyy-MM-dd")
        bit_t = self.dt_bit.date().toString("yyyy-MM-dd")
        rows = self.repo.get_mizan(
            self.firma_id,
            bas_tarih=bas_t,
            bit_tarih=bit_t,
            sadece_hareket_gorenler=self.chk_sadece_hareket.isChecked(),
        )
        k_bas = self.ed_bas_kod.text().strip()
        k_bit = self.ed_bit_kod.text().strip()
        f_kod = self.ed_kod_bul.text().strip().upper()
        f_ad = self.ed_ad_bul.text().strip().upper()
        ba_flt = self.cmb_borc_alacak.currentText()

        filtered: list[dict] = []
        for r in rows:
            kod = str(r.get("kod") or "")
            ad = str(r.get("ad") or "")
            if k_bas and kod < k_bas:
                continue
            if k_bit and kod > k_bit + "z":
                continue
            if f_kod and f_kod not in kod.upper():
                continue
            if f_ad and f_ad not in ad.upper():
                continue
            if ba_flt == "Borçlu" and float(r.get("borc_bakiye") or 0.0) <= 0:
                continue
            if ba_flt == "Alacaklı" and float(r.get("alacak_bakiye") or 0.0) <= 0:
                continue
            filtered.append(r)

        self.tbl.setRowCount(len(filtered))
        tot_b = tot_a = tot_bb = tot_ab = 0.0
        for i, r in enumerate(filtered):
            b = float(r.get("borc") or 0.0)
            a = float(r.get("alacak") or 0.0)
            bb = float(r.get("borc_bakiye") or 0.0)
            ab = float(r.get("alacak_bakiye") or 0.0)
            tot_b += b
            tot_a += a
            tot_bb += bb
            tot_ab += ab
            vals = [
                str(r.get("kod") or ""),
                str(r.get("ad") or ""),
                "E" if int(r.get("detay") or 0) else "H",
                fmt_money(b),
                fmt_money(a),
                fmt_money(bb),
                fmt_money(ab),
            ]
            for c_i, v in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(v)
                if c_i >= 3:
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                self.tbl.setItem(i, c_i, it)

        self.lbl_toplam.setText(
            f"Hesap: {len(filtered)}  |  Borç: {fmt_money(tot_b)} ₺  |  Alacak: {fmt_money(tot_a)} ₺  |  Borç Bakiye: {fmt_money(tot_bb)} ₺  |  Alacak Bakiye: {fmt_money(tot_ab)} ₺"
        )

    def _open_aylik_ozet(self) -> None:
        r = self.tbl.currentRow()
        kod = self.tbl.item(r, 0).text() if r >= 0 and self.tbl.item(r, 0) else "100.01"
        dlg = ZirveAylikOzetDialog(self.repo, self.firma_id, default_hesap_kodu=kod, parent=self)
        dlg.exec_()

    def _export_csv(self) -> None:
        path, _ = QtWidgets.QFileDialog.getSaveFileName(self, "Mizan Dışa Aktar", "mizan.csv", "CSV (*.csv)")
        if not path:
            return
        import csv
        with open(path, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f, delimiter=";")
            w.writerow([self.tbl.horizontalHeaderItem(c).text() for c in range(self.tbl.columnCount())])
            for r in range(self.tbl.rowCount()):
                w.writerow([self.tbl.item(r, c).text() if self.tbl.item(r, c) else "" for c in range(self.tbl.columnCount())])
        QtWidgets.QMessageBox.information(self, "Dışa Aktar", f"Mizan kaydedildi:\n{path}")


# =====================================================================
# 26) CARİ TOPLU SİLME İŞLEMLERİ (zirve/cari/122704.png)
# =====================================================================
class ZirveTopluCariSilDialog(QtWidgets.QDialog):
    """Klasik Zirve Finansman Cari Toplu Silme İşlemleri penceresi."""

    def __init__(self, repo: Repository, firma_id: int, parent=None) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.deleted_count = 0
        self.setWindowTitle("Cari Toplu Silme İşlemleri")
        self.setMinimumSize(960, 580)
        self.setStyleSheet(ZIRVE_FORM_DIALOG_QSS)

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(6, 6, 6, 6)
        root.setSpacing(6)

        top = QtWidgets.QHBoxLayout()
        self.ed_filtre = QtWidgets.QLineEdit()
        self.ed_filtre.setPlaceholderText("Cari Kodu / Ünvan / VKN ile filtrele...")
        self.btn_tumunu = zirve_metal_btn("Tümünü Seç", min_h=24)
        top.addWidget(QtWidgets.QLabel("Filtre:"))
        top.addWidget(self.ed_filtre, 1)
        top.addWidget(self.btn_tumunu)
        root.addLayout(top)

        self.tbl = QtWidgets.QTableWidget(0, 9)
        self.tbl.setHorizontalHeaderLabels([
            "Seç", "Cari Kodu", "Cari Adı", "Detay", "e-Fatura", "Muhasebe Hesap Kodu", "Şehir", "Adres (1)", "VKN/TCKN"
        ])
        self.tbl.setStyleSheet(ZIRVE_BLUE_GRID_CSS)
        self.tbl.verticalHeader().setVisible(False)
        self.tbl.verticalHeader().setDefaultSectionSize(22)
        self.tbl.horizontalHeader().setStretchLastSection(True)
        self.tbl.setColumnWidth(0, 40)
        self.tbl.setColumnWidth(1, 100)
        self.tbl.setColumnWidth(2, 220)
        self.tbl.setColumnWidth(3, 50)
        self.tbl.setColumnWidth(4, 70)
        self.tbl.setColumnWidth(5, 130)
        self.tbl.setColumnWidth(6, 95)
        self.tbl.setColumnWidth(7, 145)
        root.addWidget(self.tbl, 1)

        bot = QtWidgets.QHBoxLayout()
        self.lbl_bilgi = QtWidgets.QLabel("Not: Hareketi veya faturası bulunan cariler güvenlik amacıyla atlanır.")
        self.lbl_bilgi.setStyleSheet("color: #8B0000;")
        self.btn_sil = zirve_metal_btn("Toplu Cari Silme (F2)", min_h=26, primary_blue=True)
        self.btn_kapat = zirve_metal_btn("Kapat (Esc)", text_color="#8B0000", min_h=26)
        bot.addWidget(self.lbl_bilgi, 1)
        bot.addWidget(self.btn_sil)
        bot.addWidget(self.btn_kapat)
        root.addLayout(bot)

        self.ed_filtre.textChanged.connect(self.load_cariler)
        self.btn_tumunu.clicked.connect(self._toggle_all)
        self.btn_sil.clicked.connect(lambda: self.delete_selected(show_msg=True))
        self.btn_kapat.clicked.connect(self.reject)

        QtWidgets.QShortcut(QtGui.QKeySequence("F2"), self, activated=lambda: self.delete_selected(show_msg=True))
        QtWidgets.QShortcut(QtGui.QKeySequence("Escape"), self, activated=self.reject)

        self.load_cariler()

    def load_cariler(self) -> None:
        flt = self.ed_filtre.text().strip()
        rows = self.repo.list_cariler(self.firma_id, arama=flt)
        self.tbl.setRowCount(len(rows))
        for i, c in enumerate(rows):
            chk = QtWidgets.QTableWidgetItem("")
            chk.setFlags(QtCore.Qt.ItemIsUserCheckable | QtCore.Qt.ItemIsEnabled | QtCore.Qt.ItemIsSelectable)
            chk.setCheckState(QtCore.Qt.Unchecked)
            chk.setData(QtCore.Qt.UserRole, int(c["id"]))
            self.tbl.setItem(i, 0, chk)
            vals = [
                str(c.get("kod") or ""),
                str(c.get("unvan") or ""),
                "E",
                "Evet" if c.get("efatura_mukellefi") else "",
                str(c.get("muhasebe_kodu") or ""),
                str(c.get("il") or ""),
                str(c.get("adres") or ""),
                str(c.get("vergi_no") or c.get("tc_no") or ""),
            ]
            for c_i, v in enumerate(vals, start=1):
                self.tbl.setItem(i, c_i, QtWidgets.QTableWidgetItem(v))

    def _toggle_all(self) -> None:
        all_chk = all(
            self.tbl.item(r, 0) and self.tbl.item(r, 0).checkState() == QtCore.Qt.Checked
            for r in range(self.tbl.rowCount())
        ) if self.tbl.rowCount() > 0 else False
        st = QtCore.Qt.Unchecked if all_chk else QtCore.Qt.Checked
        for r in range(self.tbl.rowCount()):
            if self.tbl.item(r, 0):
                self.tbl.item(r, 0).setCheckState(st)

    def delete_selected(self, show_msg: bool = True) -> tuple[int, int]:
        deleted = 0
        skipped = 0
        for r in range(self.tbl.rowCount()):
            it0 = self.tbl.item(r, 0)
            if it0 and it0.checkState() == QtCore.Qt.Checked:
                cid = int(it0.data(QtCore.Qt.UserRole) or 0)
                if cid > 0:
                    try:
                        self.repo.delete_cari(cid)
                        deleted += 1
                    except ValueError:
                        skipped += 1
        self.deleted_count += deleted
        self.load_cariler()
        if show_msg:
            QtWidgets.QMessageBox.information(
                self,
                "Toplu Cari Silme",
                f"Silinen cari: {deleted}\nHareketi olduğu için atlanan cari: {skipped}",
            )
        return deleted, skipped


# =====================================================================
# 27) MATRAH ARTIRIMI 7440 SAYILI KANUN (zirve/FİRMA BİLGİLERİ/121714.png)
# =====================================================================
class ZirveMatrahArtirimiDialog(QtWidgets.QDialog):
    """Klasik Zirve Finansman Matrah Artırımı (7440 Sayılı Kanun) penceresi."""

    KURUMLAR_ROWS = [
        ("2018", 35.0, 200000.0, 20.0),
        ("2019", 30.0, 215000.0, 20.0),
        ("2020", 25.0, 230000.0, 20.0),
        ("2021", 20.0, 260000.0, 20.0),
        ("2022", 25.0, 500000.0, 20.0),
    ]

    def __init__(self, repo: Repository, firma_id: int, parent=None) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.setWindowTitle("Matrah Artırımı — 7440 Sayılı Kanun")
        self.setMinimumSize(1040, 620)
        self.setStyleSheet(ZIRVE_FORM_DIALOG_QSS)

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(6)

        firma = self.repo.get_firma(self.firma_id) or {}
        top_row = QtWidgets.QHBoxLayout()
        lbl_f = QtWidgets.QLabel(f"Firma Tanıtıcı Adı: {firma.get('kisa_kod', '')} — {firma.get('unvan', '')}")
        lbl_f.setStyleSheet("font-weight: bold; color: #8B0000; font-size: 13px;")
        self.btn_kaydet = zirve_metal_btn("Kaydet (F2)", min_h=24, primary_blue=True)
        self.btn_kapat = zirve_metal_btn("Kapat (Esc)", text_color="#8B0000", min_h=24)
        top_row.addWidget(lbl_f, 1)
        top_row.addWidget(self.btn_kaydet)
        top_row.addWidget(self.btn_kapat)
        root.addLayout(top_row)

        self.tabs = QtWidgets.QTabWidget()
        t1 = QtWidgets.QWidget()
        t1_l = QtWidgets.QVBoxLayout(t1)
        t1_l.setContentsMargins(6, 6, 6, 6)
        t1_l.setSpacing(6)

        lbl_sub = QtWidgets.QLabel("Kurumlar Vergisi / Yıllık Gelir Vergisi Matrah Artırımı")
        lbl_sub.setAlignment(QtCore.Qt.AlignCenter)
        lbl_sub.setStyleSheet("background: #2C679E; color: white; font-weight: bold; padding: 4px;")
        t1_l.addWidget(lbl_sub)

        self.tbl_kurumlar = QtWidgets.QTableWidget(len(self.KURUMLAR_ROWS), 9)
        self.tbl_kurumlar.setHorizontalHeaderLabels([
            "Yıllar", "İlgili Yıl Vergi Matrahı (TL)", "Artırım Oranı (%)", "Artırılan Matrah (TL)",
            "Asgari Matrah (TL)", "Hesaplamaya Esas Matrah", "Vergi Oranı (%)", "Ödenecek Vergi (TL)", "Uygulansın"
        ])
        self.tbl_kurumlar.setStyleSheet(ZIRVE_BLUE_GRID_CSS)
        self.tbl_kurumlar.verticalHeader().setVisible(False)
        self.tbl_kurumlar.verticalHeader().setDefaultSectionSize(24)
        self.tbl_kurumlar.horizontalHeader().setStretchLastSection(True)
        for i, (yil, oran, asgari, v_oran) in enumerate(self.KURUMLAR_ROWS):
            self.tbl_kurumlar.setItem(i, 0, QtWidgets.QTableWidgetItem(yil))
            self.tbl_kurumlar.setItem(i, 1, QtWidgets.QTableWidgetItem("0.00"))
            self.tbl_kurumlar.setItem(i, 2, QtWidgets.QTableWidgetItem(f"{oran:g}"))
            self.tbl_kurumlar.setItem(i, 3, QtWidgets.QTableWidgetItem("0,00"))
            self.tbl_kurumlar.setItem(i, 4, QtWidgets.QTableWidgetItem(fmt_money(asgari)))
            self.tbl_kurumlar.setItem(i, 5, QtWidgets.QTableWidgetItem("0,00"))
            self.tbl_kurumlar.setItem(i, 6, QtWidgets.QTableWidgetItem(f"{v_oran:g}"))
            self.tbl_kurumlar.setItem(i, 7, QtWidgets.QTableWidgetItem("0,00"))
            chk = QtWidgets.QTableWidgetItem("EVET")
            chk.setFlags(QtCore.Qt.ItemIsUserCheckable | QtCore.Qt.ItemIsEnabled | QtCore.Qt.ItemIsSelectable)
            chk.setCheckState(QtCore.Qt.Checked)
            self.tbl_kurumlar.setItem(i, 8, chk)
        t1_l.addWidget(self.tbl_kurumlar, 2)

        bot_split = QtWidgets.QHBoxLayout()
        self.tbl_odeme = QtWidgets.QTableWidget(2, 4)
        self.tbl_odeme.setHorizontalHeaderLabels(["Ödeme Şekli", "T. Sayısı", "Taksit Tutarı", "Toplam"])
        self.tbl_odeme.setStyleSheet(ZIRVE_BLUE_GRID_CSS)
        self.tbl_odeme.verticalHeader().setVisible(False)
        self.tbl_odeme.verticalHeader().setDefaultSectionSize(24)
        self.tbl_odeme.horizontalHeader().setStretchLastSection(True)
        self.tbl_odeme.setItem(0, 0, QtWidgets.QTableWidgetItem("Peşin (-%10 İndirimli)"))
        self.tbl_odeme.setItem(0, 1, QtWidgets.QTableWidgetItem("1"))
        self.tbl_odeme.setItem(1, 0, QtWidgets.QTableWidgetItem("12 Taksit"))
        self.tbl_odeme.setItem(1, 1, QtWidgets.QTableWidgetItem("12"))
        bot_split.addWidget(self.tbl_odeme, 1)

        self.lbl_toplam = QtWidgets.QLabel("Toplam Uygulanacak Artırım Ödenecek Vergi: 0,00 TL")
        self.lbl_toplam.setStyleSheet("font-weight: bold; color: #8B0000; font-size: 13px; padding: 8px;")
        bot_split.addWidget(self.lbl_toplam, 1)
        t1_l.addLayout(bot_split, 1)

        self.tabs.addTab(t1, "Kurumlar/Yıllık Gelir Vergisi Matrah Artırımı")

        t2 = QtWidgets.QWidget()
        t2_l = QtWidgets.QVBoxLayout(t2)
        t2_l.addWidget(QtWidgets.QLabel("KDV Matrah Artırımı (7440 Sayılı Kanun Madde 5/3) — 2018-2022 Hesaplanan KDV Toplamı Üzerinden"))
        self.tabs.addTab(t2, "KDV Matrah Artırımı")

        t3 = QtWidgets.QWidget()
        t3_l = QtWidgets.QVBoxLayout(t3)
        t3_l.addWidget(QtWidgets.QLabel("Stopaj (Ücret / Kira / Serbest Meslek) Matrah Artırımı"))
        self.tabs.addTab(t3, "Stopaj Matrah Artırımı")

        root.addWidget(self.tabs, 1)

        self.tbl_kurumlar.itemChanged.connect(lambda _it: self.recalculate())
        self.btn_kaydet.clicked.connect(lambda: self.save_hesaplama(show_msg=True))
        self.btn_kapat.clicked.connect(self.reject)

        QtWidgets.QShortcut(QtGui.QKeySequence("F2"), self, activated=lambda: self.save_hesaplama(show_msg=True))
        QtWidgets.QShortcut(QtGui.QKeySequence("Escape"), self, activated=self.reject)

        self.recalculate()

    def recalculate(self) -> float:
        self.tbl_kurumlar.blockSignals(True)
        toplam_vergi = 0.0
        for i, (_yil, _oran, asgari, _voran) in enumerate(self.KURUMLAR_ROWS):
            try:
                matrah = float((self.tbl_kurumlar.item(i, 1).text() if self.tbl_kurumlar.item(i, 1) else "0").replace(".", "").replace(",", "."))
            except Exception:
                matrah = 0.0
            try:
                oran = float((self.tbl_kurumlar.item(i, 2).text() if self.tbl_kurumlar.item(i, 2) else "0").replace(",", "."))
            except Exception:
                oran = _oran
            try:
                v_oran = float((self.tbl_kurumlar.item(i, 6).text() if self.tbl_kurumlar.item(i, 6) else "20").replace(",", "."))
            except Exception:
                v_oran = _voran

            artirilan = round(matrah * oran / 100.0, 2)
            uygulansin = bool(self.tbl_kurumlar.item(i, 8) and self.tbl_kurumlar.item(i, 8).checkState() == QtCore.Qt.Checked)
            esas = max(artirilan, asgari) if uygulansin else 0.0
            vergi = round(esas * v_oran / 100.0, 2)
            toplam_vergi += vergi

            self.tbl_kurumlar.setItem(i, 3, QtWidgets.QTableWidgetItem(fmt_money(artirilan)))
            self.tbl_kurumlar.setItem(i, 5, QtWidgets.QTableWidgetItem(fmt_money(esas)))
            self.tbl_kurumlar.setItem(i, 7, QtWidgets.QTableWidgetItem(fmt_money(vergi)))
            if self.tbl_kurumlar.item(i, 8):
                self.tbl_kurumlar.item(i, 8).setText("EVET" if uygulansin else "HAYIR")

        pesin = round(toplam_vergi * 0.90, 2)
        taksit_12 = round(toplam_vergi / 12.0, 2)
        self.tbl_odeme.setItem(0, 2, QtWidgets.QTableWidgetItem(fmt_money(pesin)))
        self.tbl_odeme.setItem(0, 3, QtWidgets.QTableWidgetItem(fmt_money(pesin)))
        self.tbl_odeme.setItem(1, 2, QtWidgets.QTableWidgetItem(fmt_money(taksit_12)))
        self.tbl_odeme.setItem(1, 3, QtWidgets.QTableWidgetItem(fmt_money(toplam_vergi)))
        self.lbl_toplam.setText(f"Toplam Uygulanacak Artırım Ödenecek Vergi: {fmt_money(toplam_vergi)} TL")
        self.tbl_kurumlar.blockSignals(False)
        return toplam_vergi

    def save_hesaplama(self, show_msg: bool = True) -> float:
        toplam = self.recalculate()
        _save_kv_json(self.repo, f"zirve_matrah_artirimi_{self.firma_id}", {"toplam_vergi": toplam})
        if show_msg:
            QtWidgets.QMessageBox.information(self, "Matrah Artırımı", f"7440 Sayılı Kanun matrah artırımı kaydedildi.\nToplam Ödenecek Vergi: {fmt_money(toplam)} TL")
        return toplam


# =====================================================================
# 28) DÖVİZ KURLARI / KUR GİR (zirve/gider ve genel muhasebe/gen muh 5.png)
# =====================================================================
class ZirveKurGirDialog(QtWidgets.QDialog):
    """Klasik Zirve Finansman Döviz Kurları (Kur Gir) penceresi."""

    DEFAULT_RATES = {
        "USD": (36.4500, 36.5200, 36.4200, 36.5800),
        "EUR": (39.8000, 39.8800, 39.7500, 39.9500),
        "GBP": (46.9000, 47.0500, 46.8000, 47.1500),
        "CHF": (41.2000, 41.3200, 41.1000, 41.4000),
        "JPY": (0.2410, 0.2430, 0.2400, 0.2440),
        "SAR": (9.7100, 9.7500, 9.6800, 9.7800),
    }

    KUR_SECENEKLERI = [
        "MB Döviz Alış",
        "MB Döviz Satış",
        "MB Efektif Alış",
        "MB Efektif Satış",
        "Banka 1 Efektif Alış",
        "Banka 1 Efektif Satış",
        "Banka 2 Efektif Alış",
        "Banka 2 Efektif Satış",
    ]

    def __init__(self, repo: Repository, firma_id: int, parent=None) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.setWindowTitle("Döviz Kurları (Kur Gir)")
        self.setMinimumSize(980, 560)
        self.setStyleSheet(ZIRVE_FORM_DIALOG_QSS)

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(6)

        top = QtWidgets.QHBoxLayout()
        lbl_dvz = QtWidgets.QLabel("Döviz Cinsi:")
        lbl_dvz.setStyleSheet("font-weight: bold; color: #8B0000;")
        self.cmb_doviz = QtWidgets.QComboBox()
        self.cmb_doviz.addItems(["USD", "EUR", "GBP", "CHF", "JPY", "SAR"])
        self.btn_satir_ekle = zirve_metal_btn("Satır Ekle", min_h=24)
        top.addWidget(lbl_dvz)
        top.addWidget(self.cmb_doviz)
        top.addWidget(self.btn_satir_ekle)
        top.addStretch(1)
        root.addLayout(top)

        self.tbl = QtWidgets.QTableWidget(0, 9)
        self.tbl.setHorizontalHeaderLabels([
            "Kur Tarihi", "MB Döviz Alış", "MB Döviz Satış", "MB Efektif Alış",
            "MB Efektif Satış", "Banka 1 Ef.Alış", "Banka 1 Ef.Sat.", "Banka 2 Ef.Alış", "Banka 2 Ef.Sat."
        ])
        self.tbl.setStyleSheet(ZIRVE_BLUE_GRID_CSS)
        self.tbl.verticalHeader().setVisible(False)
        self.tbl.verticalHeader().setDefaultSectionSize(22)
        self.tbl.horizontalHeader().setStretchLastSection(True)
        for c_i in range(9):
            self.tbl.setColumnWidth(c_i, 102)
        root.addWidget(self.tbl, 1)

        # Alt satır: Sol Uygulanacak Kur (8 radyo) + Sağ İnternetten Kur Güncelle & Tarihler
        bot_grid = QtWidgets.QHBoxLayout()
        bot_grid.setSpacing(8)

        grp_sec = QtWidgets.QGroupBox("Uygulanacak Kur Olarak Seçilecek Değer")
        sec_g = QtWidgets.QGridLayout(grp_sec)
        sec_g.setContentsMargins(8, 12, 8, 6)
        sec_g.setHorizontalSpacing(14)
        sec_g.setVerticalSpacing(2)
        self.kur_group = QtWidgets.QButtonGroup(self)
        self.kur_radios: list[QtWidgets.QRadioButton] = []
        for i, ad in enumerate(self.KUR_SECENEKLERI):
            rb = QtWidgets.QRadioButton(ad)
            if i == 1:
                rb.setChecked(True)
            self.kur_group.addButton(rb, i)
            self.kur_radios.append(rb)
            sec_g.addWidget(rb, i % 2, i // 2)
        bot_grid.addWidget(grp_sec, 2)

        right_box = QtWidgets.QVBoxLayout()
        self.btn_guncelle = zirve_metal_btn("İnternetten Kur Güncelle (F3)", min_h=24, primary_blue=True)
        right_box.addWidget(self.btn_guncelle)
        tar_row = QtWidgets.QHBoxLayout()
        self.dt_bas = QtWidgets.QDateEdit(QtCore.QDate.currentDate())
        self.dt_bas.setDisplayFormat("dd.MM.yyyy")
        self.dt_bas.setCalendarPopup(True)
        self.dt_bit = QtWidgets.QDateEdit(QtCore.QDate.currentDate())
        self.dt_bit.setDisplayFormat("dd.MM.yyyy")
        self.dt_bit.setCalendarPopup(True)
        tar_row.addWidget(QtWidgets.QLabel("Kur Baş. Tarihi:"))
        tar_row.addWidget(self.dt_bas)
        tar_row.addWidget(QtWidgets.QLabel("Kur Bitiş Tarihi:"))
        tar_row.addWidget(self.dt_bit)
        right_box.addLayout(tar_row)
        bot_grid.addLayout(right_box, 1)
        root.addLayout(bot_grid)

        act_row = QtWidgets.QHBoxLayout()
        act_row.setSpacing(12)
        self.btn_kaydet = zirve_metal_btn("Kaydet (F2)", min_h=26, primary_blue=True)
        self.btn_yazdir = zirve_metal_btn("Yazdır (F12)", min_h=26)
        self.btn_kapat = zirve_metal_btn("Kapat (Esc)", text_color="#8B0000", min_h=26)
        act_row.addWidget(self.btn_kaydet, 1)
        act_row.addWidget(self.btn_yazdir, 1)
        act_row.addWidget(self.btn_kapat, 1)
        root.addLayout(act_row)

        self.cmb_doviz.currentTextChanged.connect(self.load_kurlar)
        self.btn_satir_ekle.clicked.connect(self._add_today_row)
        self.btn_guncelle.clicked.connect(self._update_reference_rates)
        self.btn_kaydet.clicked.connect(lambda: self.save_kurlar(show_msg=True))
        self.btn_yazdir.clicked.connect(lambda: QtWidgets.QMessageBox.information(self, "Yazdır", "Döviz kurları listesi yazdırma önizlemesi hazır."))
        self.btn_kapat.clicked.connect(self.reject)

        QtWidgets.QShortcut(QtGui.QKeySequence("F2"), self, activated=lambda: self.save_kurlar(show_msg=True))
        QtWidgets.QShortcut(QtGui.QKeySequence("F3"), self, activated=self._update_reference_rates)
        QtWidgets.QShortcut(QtGui.QKeySequence("Escape"), self, activated=self.reject)

        self.load_kurlar()

    def load_kurlar(self) -> None:
        dvz = self.cmb_doviz.currentText()
        saved = _load_kv_json(self.repo, f"zirve_kurlar_{self.firma_id}_{dvz}", None)
        if not saved:
            da, ds, ea, es = self.DEFAULT_RATES.get(dvz, (1.0, 1.0, 1.0, 1.0))
            today_s = QtCore.QDate.currentDate().toString("dd.MM.yyyy")
            saved = [[today_s, f"{da:.4f}", f"{ds:.4f}", f"{ea:.4f}", f"{es:.4f}", f"{ea:.4f}", f"{es:.4f}", f"{ea:.4f}", f"{es:.4f}"]]
        self.tbl.setRowCount(len(saved))
        for r_i, row in enumerate(saved):
            for c_i in range(9):
                val = str(row[c_i]) if c_i < len(row) else "0.0000"
                it = QtWidgets.QTableWidgetItem(val)
                if c_i >= 1:
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                self.tbl.setItem(r_i, c_i, it)

    def _add_today_row(self) -> None:
        dvz = self.cmb_doviz.currentText()
        da, ds, ea, es = self.DEFAULT_RATES.get(dvz, (1.0, 1.0, 1.0, 1.0))
        r = self.tbl.rowCount()
        self.tbl.insertRow(r)
        vals = [self.dt_bit.date().toString("dd.MM.yyyy"), f"{da:.4f}", f"{ds:.4f}", f"{ea:.4f}", f"{es:.4f}", f"{ea:.4f}", f"{es:.4f}", f"{ea:.4f}", f"{es:.4f}"]
        for c_i, v in enumerate(vals):
            it = QtWidgets.QTableWidgetItem(v)
            if c_i >= 1:
                it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
            self.tbl.setItem(r, c_i, it)

    def _update_reference_rates(self) -> None:
        self._add_today_row()
        self.save_kurlar(show_msg=False)

    def save_kurlar(self, show_msg: bool = True) -> int:
        dvz = self.cmb_doviz.currentText()
        rows_out: list[list[str]] = []
        for r in range(self.tbl.rowCount()):
            rows_out.append([self.tbl.item(r, c).text() if self.tbl.item(r, c) else "" for c in range(9)])
        _save_kv_json(self.repo, f"zirve_kurlar_{self.firma_id}_{dvz}", rows_out)
        if show_msg:
            QtWidgets.QMessageBox.information(self, "Döviz Kurları", f"{dvz} için {len(rows_out)} adet kur satırı kaydedildi.")
        return len(rows_out)


# =====================================================================
# 29) HESAP PLANI PENCERESİ (zirve/gider ve genel muhasebe/gen muh6.png)
# =====================================================================
ZIRVE_NAVY_GRID_CSS = """
QTableWidget {
    background-color: #264F7B;
    color: #FFFFFF;
    gridline-color: #5D82A8;
    selection-background-color: #DFB49D;
    selection-color: #000000;
    border: 1px solid #3C5D82;
    font-size: 11px;
}
QHeaderView::section {
    background-color: #EFECE6;
    color: #000000;
    font-weight: bold;
    border: 1px solid #B6B2A8;
    padding: 3px 6px;
}
"""


class ZirveHesapBilgiGirisiDialog(QtWidgets.QDialog):
    """Klasik Zirve Hesap Planı Bilgi Girişi / Düzeltme penceresi (gm_06.png)."""

    def __init__(
        self,
        repo: Repository,
        firma_id: int,
        hesap_kodu: str,
        hesap_adi: str = "",
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.hesap_kodu = hesap_kodu.strip()
        self._kv_key = f"hesap_ek_bilgi_{self.firma_id}_{self.hesap_kodu}"

        self.setWindowTitle("Hesap Planı Bilgi Girişi")
        self.setMinimumSize(780, 540)
        self.setStyleSheet(ZIRVE_FORM_DIALOG_QSS)

        hesap = self.repo.get_hesap(self.firma_id, self.hesap_kodu) or {}
        if not hesap_adi:
            hesap_adi = str(hesap.get("ad") or "")
        kayitli = _load_kv_json(self.repo, self._kv_key, {})
        if not isinstance(kayitli, dict):
            kayitli = {}

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(6)

        hdr = QtWidgets.QLabel(f"Hesap Kodu: {self.hesap_kodu}   —   {hesap_adi}")
        hdr.setStyleSheet("font-weight:bold; color:#0F2942; background:#E2E8F0; padding:5px 8px; border:1px solid #94A3B8;")
        root.addWidget(hdr)

        cols = QtWidgets.QHBoxLayout()
        cols.setSpacing(8)

        # Sol Sütun
        left_col = QtWidgets.QVBoxLayout()
        left_col.setSpacing(6)

        grp_genel = QtWidgets.QGroupBox("Genel Bilgiler")
        gl = QtWidgets.QGridLayout(grp_genel)
        gl.setSpacing(4)
        self.ed_kod = QtWidgets.QLineEdit(self.hesap_kodu)
        self.ed_kod.setReadOnly(True)
        self.ed_ad = QtWidgets.QLineEdit(hesap_adi)
        self.cmb_kdv = QtWidgets.QComboBox()
        self.cmb_kdv.addItems(["0", "1", "10", "20"])
        kdv_val = str(int(float(kayitli.get("kdv_orani", hesap.get("kdv_orani") or 0))))
        if self.cmb_kdv.findText(kdv_val) >= 0:
            self.cmb_kdv.setCurrentText(kdv_val)
        self.ed_kdv_hesap = QtWidgets.QLineEdit(str(kayitli.get("kdv_hesap_kodu") or ""))
        self.ed_vd = QtWidgets.QLineEdit(str(kayitli.get("vergi_dairesi") or ""))
        self.ed_vkn = QtWidgets.QLineEdit(str(kayitli.get("vkn") or ""))

        gl.addWidget(QtWidgets.QLabel("Hesap Kodu:"), 0, 0)
        gl.addWidget(self.ed_kod, 0, 1)
        gl.addWidget(QtWidgets.QLabel("KDV %:"), 0, 2)
        gl.addWidget(self.cmb_kdv, 0, 3)
        gl.addWidget(QtWidgets.QLabel("Hesap Adı:"), 1, 0)
        gl.addWidget(self.ed_ad, 1, 1, 1, 3)
        gl.addWidget(QtWidgets.QLabel("KDV Hesap Kodu:"), 2, 0)
        gl.addWidget(self.ed_kdv_hesap, 2, 1)
        gl.addWidget(QtWidgets.QLabel("Vergi Dairesi:"), 2, 2)
        gl.addWidget(self.ed_vd, 2, 3)
        gl.addWidget(QtWidgets.QLabel("Vergi / TC No:"), 3, 0)
        gl.addWidget(self.ed_vkn, 3, 1, 1, 3)
        left_col.addWidget(grp_genel)

        grp_stok = QtWidgets.QGroupBox("Stok Takibi")
        sl = QtWidgets.QHBoxLayout(grp_stok)
        self.chk_stok_takip = QtWidgets.QCheckBox("Stok Takibi Yapılsın")
        self.chk_stok_takip.setChecked(bool(kayitli.get("stok_takip", False)))
        self.cmb_stok_birim = QtWidgets.QComboBox()
        self.cmb_stok_birim.addItems(["Adet", "Kg", "Lt", "Mt", "Paket"])
        if self.cmb_stok_birim.findText(str(kayitli.get("stok_birim") or "Adet")) >= 0:
            self.cmb_stok_birim.setCurrentText(str(kayitli.get("stok_birim") or "Adet"))
        self.ed_stok_kodu = QtWidgets.QLineEdit(str(kayitli.get("stok_kodu") or ""))
        self.ed_stok_kodu.setPlaceholderText("Stok Kodu")
        sl.addWidget(self.chk_stok_takip)
        sl.addWidget(self.cmb_stok_birim)
        sl.addWidget(self.ed_stok_kodu, 1)
        left_col.addWidget(grp_stok)

        grp_tev = QtWidgets.QGroupBox("Tevkifat Bilgileri")
        tvl = QtWidgets.QHBoxLayout(grp_tev)
        self.chk_tevkifat = QtWidgets.QCheckBox("Tevkifat Uygula")
        self.chk_tevkifat.setChecked(bool(kayitli.get("tevkifat", False)))
        self.cmb_tevkifat_oran = QtWidgets.QComboBox()
        self.cmb_tevkifat_oran.addItems(["Yok", "2/10", "3/10", "4/10", "5/10", "7/10", "9/10", "10/10"])
        if self.cmb_tevkifat_oran.findText(str(kayitli.get("tevkifat_oran") or "Yok")) >= 0:
            self.cmb_tevkifat_oran.setCurrentText(str(kayitli.get("tevkifat_oran") or "Yok"))
        self.ed_tevkifat_hesap = QtWidgets.QLineEdit(str(kayitli.get("tevkifat_hesap") or ""))
        self.ed_tevkifat_hesap.setPlaceholderText("360.02 Tevkifat Hesabı")
        tvl.addWidget(self.chk_tevkifat)
        tvl.addWidget(self.cmb_tevkifat_oran)
        tvl.addWidget(self.ed_tevkifat_hesap, 1)
        left_col.addWidget(grp_tev)

        grp_kdv_tur = QtWidgets.QGroupBox("KDV İşlem Türü - Kod")
        ktl = QtWidgets.QHBoxLayout(grp_kdv_tur)
        self.cmb_kdv_islem = QtWidgets.QComboBox()
        self.cmb_kdv_islem.addItems(["Normal KDV", "Kısmi İstisna", "Tam İstisna", "İhraç Kayıtlı", "Özel Matrah"])
        if self.cmb_kdv_islem.findText(str(kayitli.get("kdv_islem_turu") or "Normal KDV")) >= 0:
            self.cmb_kdv_islem.setCurrentText(str(kayitli.get("kdv_islem_turu") or "Normal KDV"))
        self.ed_ozel_matrah = QtWidgets.QLineEdit(str(kayitli.get("kdv_islem_kodu") or ""))
        self.ed_ozel_matrah.setPlaceholderText("Kod (örn. 301 / 701)")
        ktl.addWidget(self.cmb_kdv_islem, 1)
        ktl.addWidget(self.ed_ozel_matrah)
        left_col.addWidget(grp_kdv_tur)

        grp_stopaj = QtWidgets.QGroupBox("Stopaj Bilgileri")
        stl = QtWidgets.QHBoxLayout(grp_stopaj)
        stl.addWidget(QtWidgets.QLabel("Stopaj %:"))
        self.spn_stopaj = QtWidgets.QDoubleSpinBox()
        self.spn_stopaj.setRange(0.0, 50.0)
        self.spn_stopaj.setValue(float(kayitli.get("stopaj_orani") or 0.0))
        self.ed_stopaj_hesap = QtWidgets.QLineEdit(str(kayitli.get("stopaj_hesap") or "360.01"))
        self.ed_odeme_turu = QtWidgets.QLineEdit(str(kayitli.get("odeme_turu_kodu") or "022"))
        self.ed_odeme_turu.setMaximumWidth(70)
        stl.addWidget(self.spn_stopaj)
        stl.addWidget(QtWidgets.QLabel("Hesap:"))
        stl.addWidget(self.ed_stopaj_hesap, 1)
        stl.addWidget(QtWidgets.QLabel("Ödeme Türü:"))
        stl.addWidget(self.ed_odeme_turu)
        left_col.addWidget(grp_stopaj)

        cols.addLayout(left_col, 3)

        # Sağ Sütun: Ek Bilgiler
        grp_ek = QtWidgets.QGroupBox("Ek Bilgiler")
        el = QtWidgets.QVBoxLayout(grp_ek)
        el.setSpacing(6)
        self.chk_detay = QtWidgets.QCheckBox("Detay Hesap (Muavin Çalışır)")
        self.chk_detay.setChecked(bool(kayitli.get("detay", int(hesap.get("detay") or 1))))
        el.addWidget(self.chk_detay)

        el.addWidget(QtWidgets.QLabel("Hesap Karakteri:"))
        self.cmb_karakter = QtWidgets.QComboBox()
        self.cmb_karakter.addItems(["Borçlu / Alacaklı", "Borçlu", "Alacaklı"])
        if self.cmb_karakter.findText(str(kayitli.get("karakter") or "Borçlu / Alacaklı")) >= 0:
            self.cmb_karakter.setCurrentText(str(kayitli.get("karakter") or "Borçlu / Alacaklı"))
        el.addWidget(self.cmb_karakter)

        self.chk_babs = QtWidgets.QCheckBox("Ba / Bs Formlarına Dahil Et")
        self.chk_babs.setChecked(bool(kayitli.get("babs", False)))
        self.chk_kur_farki = QtWidgets.QCheckBox("Kur Farkı Hesaplamasında Kullan")
        self.chk_kur_farki.setChecked(bool(kayitli.get("kur_farki", False)))
        self.chk_yurtici_satis = QtWidgets.QCheckBox("Yurtiçi Satış Hesabı mı?")
        self.chk_yurtici_satis.setChecked(bool(kayitli.get("yurtici_satis", False)))
        self.chk_ilave_kdv = QtWidgets.QCheckBox("İlave Edilecek KDV Hesabı mı?")
        self.chk_ilave_kdv.setChecked(bool(kayitli.get("ilave_kdv", False)))
        self.chk_iade_kdv = QtWidgets.QCheckBox("İade KDV Hesabı mı?")
        self.chk_iade_kdv.setChecked(bool(kayitli.get("iade_kdv", False)))
        self.chk_kk_satis = QtWidgets.QCheckBox("Kredi Kartlı Satış Hesabı mı?")
        self.chk_kk_satis.setChecked(bool(kayitli.get("kk_satis", False)))
        for c in (
            self.chk_babs,
            self.chk_kur_farki,
            self.chk_yurtici_satis,
            self.chk_ilave_kdv,
            self.chk_iade_kdv,
            self.chk_kk_satis,
        ):
            el.addWidget(c)
        el.addStretch(1)
        cols.addWidget(grp_ek, 2)
        root.addLayout(cols, 1)

        bot = QtWidgets.QHBoxLayout()
        bot.addStretch(1)
        self.btn_kaydet = zirve_metal_btn("Kaydet (F2)", min_h=26, primary_blue=True)
        self.btn_iptal = zirve_metal_btn("İptal (Esc)", text_color="#8B0000", min_h=26)
        self.btn_kaydet.clicked.connect(self.save_bilgi)
        self.btn_iptal.clicked.connect(self.reject)
        bot.addWidget(self.btn_kaydet)
        bot.addWidget(self.btn_iptal)
        root.addLayout(bot)

        QtWidgets.QShortcut(QtGui.QKeySequence("F2"), self, activated=self.save_bilgi)
        QtWidgets.QShortcut(QtGui.QKeySequence("Escape"), self, activated=self.reject)

    def save_bilgi(self) -> None:
        ad = self.ed_ad.text().strip().upper() or self.hesap_kodu
        kdv_o = float(self.cmb_kdv.currentText() or 0)
        if not self.repo.get_hesap(self.firma_id, self.hesap_kodu):
            self.repo.ensure_alt_hesap(self.firma_id, self.hesap_kodu, ad, "AKTIF")
        self.repo.conn.execute(
            "UPDATE hesap_plani SET ad = ?, kdv_orani = ?, detay = ? WHERE firma_id = ? AND kod = ?",
            (ad, kdv_o, 1 if self.chk_detay.isChecked() else 0, self.firma_id, self.hesap_kodu),
        )
        self.repo.conn.commit()
        data = {
            "kdv_orani": kdv_o,
            "kdv_hesap_kodu": self.ed_kdv_hesap.text().strip(),
            "vergi_dairesi": self.ed_vd.text().strip(),
            "vkn": self.ed_vkn.text().strip(),
            "stok_takip": self.chk_stok_takip.isChecked(),
            "stok_birim": self.cmb_stok_birim.currentText(),
            "stok_kodu": self.ed_stok_kodu.text().strip(),
            "tevkifat": self.chk_tevkifat.isChecked(),
            "tevkifat_oran": self.cmb_tevkifat_oran.currentText(),
            "tevkifat_hesap": self.ed_tevkifat_hesap.text().strip(),
            "kdv_islem_turu": self.cmb_kdv_islem.currentText(),
            "kdv_islem_kodu": self.ed_ozel_matrah.text().strip(),
            "stopaj_orani": float(self.spn_stopaj.value()),
            "stopaj_hesap": self.ed_stopaj_hesap.text().strip(),
            "odeme_turu_kodu": self.ed_odeme_turu.text().strip(),
            "detay": self.chk_detay.isChecked(),
            "karakter": self.cmb_karakter.currentText(),
            "babs": self.chk_babs.isChecked(),
            "kur_farki": self.chk_kur_farki.isChecked(),
            "yurtici_satis": self.chk_yurtici_satis.isChecked(),
            "ilave_kdv": self.chk_ilave_kdv.isChecked(),
            "iade_kdv": self.chk_iade_kdv.isChecked(),
            "kk_satis": self.chk_kk_satis.isChecked(),
        }
        _save_kv_json(self.repo, self._kv_key, data)
        self.accept()


class ZirveHesapPlaniDialog(QtWidgets.QDialog):
    """Klasik Zirve Finansman koyu lacivert Hesap Planı penceresi."""

    def __init__(self, repo: Repository, firma_id: int, parent=None) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.selected_hesap_kodu: str = ""
        self.setWindowTitle("Hesap Planı")
        self.setMinimumSize(1120, 680)
        self.setStyleSheet(ZIRVE_FORM_DIALOG_QSS)

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(6, 6, 6, 6)
        root.setSpacing(6)

        firma = self.repo.get_firma(self.firma_id) or {}
        top_hdr = QtWidgets.QHBoxLayout()
        lbl_f = QtWidgets.QLabel(f"Firma Ünvanı :   {firma.get('unvan', '')}")
        lbl_f.setStyleSheet("font-weight: bold; color: #A00000; font-size: 12px;")
        top_hdr.addWidget(lbl_f, 1)

        self.lbl_hesap_sayisi = QtWidgets.QLabel("Hesap Sayısı = 0")
        self.lbl_hesap_sayisi.setStyleSheet("font-weight: bold; color: #0F2942; font-size: 11px;")
        top_hdr.addWidget(self.lbl_hesap_sayisi)

        self.btn_cari_sorgu = zirve_metal_btn("Carileri İnternetten Sorgula Ctrl+Shift+N", min_h=22)
        self.btn_onbellek = zirve_metal_btn("Güncelle ve Ön Belleği Temizle", min_h=22)
        top_hdr.addWidget(self.btn_cari_sorgu)
        top_hdr.addWidget(self.btn_onbellek)
        root.addLayout(top_hdr)

        ara_row = QtWidgets.QHBoxLayout()
        self.ed_ara = QtWidgets.QLineEdit()
        self.ed_ara.setPlaceholderText("Hesap kodu veya adı ile ara...")
        self.btn_filtrele = zirve_metal_btn("Filtrele", min_h=24, primary_blue=True)
        self.btn_icerik = zirve_metal_btn("* İçerik Ara", min_h=24)
        ara_row.addWidget(self.ed_ara, 1)
        ara_row.addWidget(self.btn_filtrele)
        ara_row.addWidget(self.btn_icerik)
        root.addLayout(ara_row)

        self.tbl = QtWidgets.QTableWidget(0, 7)
        self.tbl.setHorizontalHeaderLabels([
            "Hesap Kodu", "Hesap Adı", "Detay E/H", "Borç Toplamı", "Alacak Toplamı", "Bakiye Toplamı", "Bak. Tipi"
        ])
        self.tbl.setStyleSheet(ZIRVE_NAVY_GRID_CSS)
        self.tbl.verticalHeader().setVisible(False)
        self.tbl.verticalHeader().setDefaultSectionSize(21)
        self.tbl.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl.horizontalHeader().setStretchLastSection(True)
        self.tbl.setColumnWidth(0, 120)
        self.tbl.setColumnWidth(1, 380)
        self.tbl.setColumnWidth(2, 80)
        self.tbl.setColumnWidth(3, 120)
        self.tbl.setColumnWidth(4, 120)
        self.tbl.setColumnWidth(5, 120)
        root.addWidget(self.tbl, 1)

        self.lbl_secili = QtWidgets.QLabel("Hesap Kodu :   —")
        self.lbl_secili.setStyleSheet("font-weight: bold; color: #8B0000; padding: 2px 4px;")
        root.addWidget(self.lbl_secili)

        btn_grid = QtWidgets.QGridLayout()
        btn_grid.setSpacing(4)
        self.btn_yeni = zirve_metal_btn("Yeni Hesap F3", min_h=24)
        self.btn_kaydet = zirve_metal_btn("Kaydet F2", min_h=24)
        self.btn_sil = zirve_metal_btn("Sil Ctrl+Del", min_h=24)
        self.btn_bilgi_girisi = zirve_metal_btn("Hesap Kodu Bilgi Girişi / Düzeltme F9", min_h=24)
        self.btn_tdhp_gec = zirve_metal_btn("Tek Düzen Hesap Planına Geç Alt+T", min_h=24)
        self.btn_zirve_hp = zirve_metal_btn("Zirve Hesap Planına Geç Alt+Z", min_h=24)

        self.btn_yapistir = zirve_metal_btn("Kod Yapıştır Çık Enter", min_h=24, primary_blue=True)
        self.btn_fis_kontrol = zirve_metal_btn("Fiş Kontrol", min_h=24)
        self.btn_kopyala = zirve_metal_btn("Hesap Kopyala F6", min_h=24)
        self.btn_virman = zirve_metal_btn("Hesaplar Arası Virman F7", min_h=24)
        self.btn_excel = zirve_metal_btn("Excel'e Aktar", min_h=24)
        self.btn_yazdir = zirve_metal_btn("Yazdır F12", min_h=24)

        self.btn_muavin = zirve_metal_btn("Muavin F4", min_h=24)
        self.btn_aylik = zirve_metal_btn("Aylık Özet F5", min_h=24)
        self.btn_mizan = zirve_metal_btn("Mizan Alt+M", min_h=24)
        self.btn_kapat = zirve_metal_btn("Kapat (Esc)", text_color="#8B0000", min_h=24)

        for c_i, b in enumerate((self.btn_yeni, self.btn_kaydet, self.btn_sil, self.btn_bilgi_girisi, self.btn_tdhp_gec, self.btn_zirve_hp)):
            btn_grid.addWidget(b, 0, c_i)
        for c_i, b in enumerate((self.btn_yapistir, self.btn_fis_kontrol, self.btn_kopyala, self.btn_virman, self.btn_excel, self.btn_yazdir)):
            btn_grid.addWidget(b, 1, c_i)
        btn_grid.addWidget(self.btn_muavin, 2, 0)
        btn_grid.addWidget(self.btn_aylik, 2, 1)
        btn_grid.addWidget(self.btn_mizan, 2, 2)
        btn_grid.addWidget(self.btn_kapat, 2, 5)
        root.addLayout(btn_grid)

        self.ed_ara.textChanged.connect(self.load_hesaplar)
        self.btn_filtrele.clicked.connect(self.load_hesaplar)
        self.btn_icerik.clicked.connect(self.load_hesaplar)
        self.btn_onbellek.clicked.connect(self.load_hesaplar)
        self.tbl.itemSelectionChanged.connect(self._on_sel_changed)
        self.tbl.cellDoubleClicked.connect(lambda _r, _c: self._accept_selected())
        self.btn_yeni.clicked.connect(self.add_new_account)
        self.btn_bilgi_girisi.clicked.connect(self.open_hesap_bilgi_girisi)
        self.btn_yapistir.clicked.connect(self._accept_selected)
        self.btn_aylik.clicked.connect(self._open_aylik)
        self.btn_mizan.clicked.connect(self._open_mizan)
        self.btn_excel.clicked.connect(self._export_csv)
        self.btn_kapat.clicked.connect(self.reject)

        QtWidgets.QShortcut(QtGui.QKeySequence("F3"), self, activated=self.add_new_account)
        QtWidgets.QShortcut(QtGui.QKeySequence("F5"), self, activated=self._open_aylik)
        QtWidgets.QShortcut(QtGui.QKeySequence("F9"), self, activated=self.open_hesap_bilgi_girisi)
        QtWidgets.QShortcut(QtGui.QKeySequence("Escape"), self, activated=self.reject)

        self.load_hesaplar()

    def load_hesaplar(self) -> None:
        rows = self.repo.list_hesap_plani(self.firma_id, arama=self.ed_ara.text().strip())
        self.lbl_hesap_sayisi.setText(f"Hesap Sayısı = {len(rows)}")
        self.tbl.setRowCount(len(rows))
        for i, h in enumerate(rows):
            kod = str(h.get("kod") or "")
            ad = str(h.get("ad") or "")
            detay = int(h.get("detay") or 0)
            borc = float(h.get("borc_toplam") or 0.0)
            alacak = float(h.get("alacak_toplam") or 0.0)
            fark = round(borc - alacak, 2)
            bak = abs(fark)
            tip = "B" if fark > 0.004 else ("A" if fark < -0.004 else "-")

            if len(kod) <= 2:
                fg = QtGui.QColor("#22E54A")
                bold = True
            elif len(kod) == 3 and not detay:
                fg = QtGui.QColor("#29D9FF")
                bold = True
            elif detay == 1:
                fg = QtGui.QColor("#FFE066")
                bold = False
            else:
                fg = QtGui.QColor("#FFFFFF")
                bold = False

            vals = [
                kod, ad, "Evet" if detay else "Hayır",
                fmt_money(borc), fmt_money(alacak), fmt_money(bak), tip
            ]
            for c_i, v in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(v)
                it.setForeground(fg)
                if bold:
                    fnt = it.font()
                    fnt.setBold(True)
                    it.setFont(fnt)
                if c_i in (3, 4, 5):
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                elif c_i in (2, 6):
                    it.setTextAlignment(QtCore.Qt.AlignCenter)
                self.tbl.setItem(i, c_i, it)

        if rows:
            self.tbl.selectRow(0)

    def open_hesap_bilgi_girisi(self) -> None:
        r = self.tbl.currentRow()
        kod = self.tbl.item(r, 0).text() if r >= 0 and self.tbl.item(r, 0) else "100.01"
        ad = self.tbl.item(r, 1).text() if r >= 0 and self.tbl.item(r, 1) else ""
        dlg = ZirveHesapBilgiGirisiDialog(self.repo, self.firma_id, kod, ad, parent=self)
        if dlg.exec_() == QtWidgets.QDialog.Accepted:
            self.load_hesaplar()

    def _on_sel_changed(self) -> None:
        r = self.tbl.currentRow()
        if r < 0:
            return
        kod = self.tbl.item(r, 0).text() if self.tbl.item(r, 0) else ""
        ad = self.tbl.item(r, 1).text() if self.tbl.item(r, 1) else ""
        self.lbl_secili.setText(f"Hesap Kodu :   {kod}    |    Hesap Adı :   {ad}")

    def _accept_selected(self) -> None:
        r = self.tbl.currentRow()
        if r >= 0 and self.tbl.item(r, 0):
            self.selected_hesap_kodu = self.tbl.item(r, 0).text()
            self.accept()

    def add_new_account(self) -> None:
        kod, ok1 = QtWidgets.QInputDialog.getText(self, "Yeni Hesap", "Hesap Kodu (örn. 100.09):")
        if not ok1 or not kod.strip():
            return
        ad, ok2 = QtWidgets.QInputDialog.getText(self, "Yeni Hesap", "Hesap Adı:")
        if not ok2 or not ad.strip():
            return
        self.repo.ensure_alt_hesap(self.firma_id, kod.strip(), ad.strip().upper(), "AKTIF")
        self.load_hesaplar()

    def _open_aylik(self) -> None:
        r = self.tbl.currentRow()
        kod = self.tbl.item(r, 0).text() if r >= 0 and self.tbl.item(r, 0) else "100.01"
        ZirveAylikOzetDialog(self.repo, self.firma_id, default_hesap_kodu=kod, parent=self).exec_()

    def _open_mizan(self) -> None:
        ZirveMizanDialog(self.repo, self.firma_id, parent=self).exec_()

    def _export_csv(self) -> None:
        path, _ = QtWidgets.QFileDialog.getSaveFileName(self, "Hesap Planı Dışa Aktar", "hesap_plani.csv", "CSV (*.csv)")
        if not path:
            return
        import csv
        with open(path, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f, delimiter=";")
            w.writerow([self.tbl.horizontalHeaderItem(c).text() for c in range(self.tbl.columnCount())])
            for r in range(self.tbl.rowCount()):
                w.writerow([self.tbl.item(r, c).text() if self.tbl.item(r, c) else "" for c in range(self.tbl.columnCount())])
        QtWidgets.QMessageBox.information(self, "Dışa Aktar", f"Hesap planı kaydedildi:\n{path}")


# =====================================================================
# 30) FİŞ İŞLEMLERİ PENCERESİ (zirve/gider ve genel muhasebe/gen muh 7.png)
# =====================================================================
class ZirveFisIslemleriDialog(QtWidgets.QDialog):
    """Klasik Zirve Finansman Fiş İşlemleri ve Fiş Ayrıntısı penceresi."""

    def __init__(self, repo: Repository, firma_id: int, parent=None) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.deleted_count = 0
        self.setWindowTitle("Fiş İşlemleri")
        self.setMinimumSize(1080, 660)
        self.setStyleSheet(ZIRVE_FORM_DIALOG_QSS)

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(6, 6, 6, 6)
        root.setSpacing(6)

        firma = self.repo.get_firma(self.firma_id) or {}
        lbl_f = QtWidgets.QLabel(f"Firma Ünvanı :   {firma.get('unvan', '')}")
        lbl_f.setStyleSheet("font-weight: bold; color: #A00000; font-size: 12px;")
        root.addWidget(lbl_f)

        # Üst 2 satırlı metal buton çubuğu
        btn_g = QtWidgets.QGridLayout()
        btn_g.setSpacing(4)
        self.btn_duzelt = zirve_metal_btn("Fişi Düzelt F1", min_h=24)
        self.btn_goster = zirve_metal_btn("Belirtilen Fişi Göster F7", min_h=24)
        self.btn_listeler = zirve_metal_btn("Fiş Listeleri Alt+S", min_h=24)
        self.btn_sil = zirve_metal_btn("Fiş Sil Ctrl+Del", min_h=24)
        self.btn_sirala = zirve_metal_btn("Fiş Sırala (Yevmiye No) F3", min_h=24)
        self.btn_yenile = zirve_metal_btn("Yenile F5", min_h=24)

        self.btn_kopyala = zirve_metal_btn("Fişi Kopyala", min_h=24)
        self.btn_kilitle = zirve_metal_btn("Fiş Kilitle / Aç F2", min_h=24)
        self.btn_mizan = zirve_metal_btn("Mizan", min_h=24)
        self.btn_aylik = zirve_metal_btn("Aylık Özet", min_h=24)
        self.btn_yazdir = zirve_metal_btn("Fiş / Fişleri Yazdır (F12)", min_h=24)
        self.btn_kapat = zirve_metal_btn("Kapat (Esc)", text_color="#8B0000", min_h=24)

        for c_i, b in enumerate((self.btn_duzelt, self.btn_goster, self.btn_listeler, self.btn_sil, self.btn_sirala, self.btn_yenile)):
            btn_g.addWidget(b, 0, c_i)
        for c_i, b in enumerate((self.btn_kopyala, self.btn_kilitle, self.btn_mizan, self.btn_aylik, self.btn_yazdir, self.btn_kapat)):
            btn_g.addWidget(b, 1, c_i)
        root.addLayout(btn_g)

        lbl_lst = QtWidgets.QLabel("Fiş Listesi")
        lbl_lst.setStyleSheet("font-weight: bold; color: #A00000; font-size: 13px;")
        root.addWidget(lbl_lst)

        self.tbl_fisler = QtWidgets.QTableWidget(0, 7)
        self.tbl_fisler.setHorizontalHeaderLabels([
            "Fiş Tarihi", "Fiş Türü", "Fiş Numarası", "Yevmiye No", "Borç Toplamı", "Alacak Toplamı", "Fiş Açıklaması"
        ])
        self.tbl_fisler.setStyleSheet(ZIRVE_BLUE_GRID_CSS)
        self.tbl_fisler.verticalHeader().setVisible(False)
        self.tbl_fisler.verticalHeader().setDefaultSectionSize(22)
        self.tbl_fisler.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_fisler.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_fisler.horizontalHeader().setStretchLastSection(True)
        root.addWidget(self.tbl_fisler, 1)

        self.lbl_ayrinti = QtWidgets.QLabel("Fiş Ayrıntısı (Listelenen: 0)")
        self.lbl_ayrinti.setStyleSheet("font-weight: bold; color: #A00000; font-size: 13px;")
        root.addWidget(self.lbl_ayrinti)

        self.tbl_detay = QtWidgets.QTableWidget(0, 7)
        self.tbl_detay.setHorizontalHeaderLabels([
            "Hesap Kodu", "Hesap Adı", "Evrak Tarihi", "Evrak No", "Açıklama", "Borç Tutarı", "Alacak Tutarı"
        ])
        self.tbl_detay.setStyleSheet(ZIRVE_NAVY_GRID_CSS)
        self.tbl_detay.verticalHeader().setVisible(False)
        self.tbl_detay.verticalHeader().setDefaultSectionSize(21)
        self.tbl_detay.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_detay.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_detay.horizontalHeader().setStretchLastSection(True)
        root.addWidget(self.tbl_detay, 1)

        self.btn_yenile.clicked.connect(self.load_fisler)
        self.btn_sil.clicked.connect(lambda: self.delete_selected_fis(show_msg=True))
        self.btn_mizan.clicked.connect(lambda: ZirveMizanDialog(self.repo, self.firma_id, parent=self).exec_())
        self.btn_aylik.clicked.connect(lambda: ZirveAylikOzetDialog(self.repo, self.firma_id, parent=self).exec_())
        self.btn_kapat.clicked.connect(self.reject)
        self.tbl_fisler.itemSelectionChanged.connect(self._load_selected_detay)

        QtWidgets.QShortcut(QtGui.QKeySequence("F5"), self, activated=self.load_fisler)
        QtWidgets.QShortcut(QtGui.QKeySequence("Escape"), self, activated=self.reject)

        self.load_fisler()

    def load_fisler(self) -> None:
        rows = self.repo.list_muhasebe_fisleri(self.firma_id)
        self.tbl_fisler.setRowCount(len(rows))
        for i, f in enumerate(rows):
            it0 = QtWidgets.QTableWidgetItem(str(f.get("tarih") or "")[:10])
            it0.setData(QtCore.Qt.UserRole, int(f["id"]))
            self.tbl_fisler.setItem(i, 0, it0)
            vals = [
                str(f.get("fis_turu") or ""),
                str(f.get("fis_no") or ""),
                str(f.get("yevmiye_no") or ""),
                fmt_money(float(f.get("toplam_borc") or f.get("borc_toplam") or 0.0)),
                fmt_money(float(f.get("toplam_alacak") or f.get("alacak_toplam") or 0.0)),
                str(f.get("aciklama") or ""),
            ]
            for c_i, v in enumerate(vals, start=1):
                it = QtWidgets.QTableWidgetItem(v)
                if c_i in (4, 5):
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                self.tbl_fisler.setItem(i, c_i, it)

        self.lbl_ayrinti.setText(f"Fiş Ayrıntısı (Listelenen: {len(rows)})")
        if rows:
            self.tbl_fisler.selectRow(0)
            self._load_selected_detay()
        else:
            self.tbl_detay.setRowCount(0)

    def _load_selected_detay(self) -> None:
        r = self.tbl_fisler.currentRow()
        if r < 0 or not self.tbl_fisler.item(r, 0):
            self.tbl_detay.setRowCount(0)
            return
        fis_id = int(self.tbl_fisler.item(r, 0).data(QtCore.Qt.UserRole) or 0)
        detay = self.repo.get_muhasebe_fisi(fis_id)
        satirlar = (detay or {}).get("satirlar") or []
        self.tbl_detay.setRowCount(len(satirlar))
        for i, s in enumerate(satirlar):
            vals = [
                str(s.get("hesap_kodu") or ""),
                str(s.get("hesap_adi") or ""),
                str(s.get("evrak_tarihi") or detay.get("tarih") or "")[:10],
                str(s.get("evrak_no") or ""),
                str(s.get("aciklama") or ""),
                fmt_money(float(s.get("borc") or 0.0)),
                fmt_money(float(s.get("alacak") or 0.0)),
            ]
            for c_i, v in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(v)
                if c_i >= 5:
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                self.tbl_detay.setItem(i, c_i, it)

    def delete_selected_fis(self, show_msg: bool = True) -> bool:
        r = self.tbl_fisler.currentRow()
        if r < 0 or not self.tbl_fisler.item(r, 0):
            return False
        fis_id = int(self.tbl_fisler.item(r, 0).data(QtCore.Qt.UserRole) or 0)
        if fis_id <= 0:
            return False
        self.repo.delete_muhasebe_fisi(fis_id)
        self.deleted_count += 1
        self.load_fisler()
        if show_msg:
            QtWidgets.QMessageBox.information(self, "Fiş Sil", "Seçili muhasebe fişi silindi.")
        return True


# =====================================================================
# 31) DEFTER TASDİK BİLGİLERİ (zirve/FİRMA BİLGİLERİ/121844.png)
# =====================================================================
class ZirveDefterTasdikDialog(QtWidgets.QDialog):
    """Klasik Zirve Finansman Defter Tasdik Bilgileri penceresi."""

    YASAL_DEFTERLER = [
        ("1", "YEVMİYE DEFTERİ", "B"),
        ("2", "DEFTERİ KEBİR", "B"),
        ("3", "ENVANTER DEFTERİ", "B"),
        ("4", "KASA DEFTERİ", "B"),
        ("5", "KARAR DEFTERİ", "İ"),
        ("6", "İŞLETME DEFTERİ", "İ"),
        ("7", "SERBEST MESLEK DEFTERİ", "S"),
        ("8", "ORTAKLAR PAY DEFTERİ", "İ"),
    ]

    def __init__(self, repo: Repository, firma_id: int, parent=None) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.setWindowTitle("Defter Tasdik Bilgileri")
        self.setMinimumSize(1080, 660)
        self.setStyleSheet(ZIRVE_FORM_DIALOG_QSS)

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(6, 6, 6, 6)
        root.setSpacing(6)

        top_split = QtWidgets.QHBoxLayout()
        top_split.setSpacing(8)

        # Sol: Firma Listesi
        grp_f = QtWidgets.QGroupBox("Firma Listesi")
        grp_f.setFixedWidth(360)
        fl = QtWidgets.QVBoxLayout(grp_f)
        fl.setContentsMargins(6, 14, 6, 6)
        self.tbl_firma = QtWidgets.QTableWidget(0, 2)
        self.tbl_firma.setHorizontalHeaderLabels(["Firma Tanıtıcı Adı", "Firma Ünvanı"])
        self.tbl_firma.setStyleSheet(ZIRVE_BLUE_GRID_CSS)
        self.tbl_firma.verticalHeader().setVisible(False)
        self.tbl_firma.verticalHeader().setDefaultSectionSize(22)
        self.tbl_firma.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_firma.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_firma.horizontalHeader().setStretchLastSection(True)
        for idx, f in enumerate(self.repo.list_firmalar()):
            self.tbl_firma.insertRow(idx)
            it0 = QtWidgets.QTableWidgetItem(str(f.get("kisa_kod") or ""))
            it0.setData(QtCore.Qt.UserRole, int(f["id"]))
            self.tbl_firma.setItem(idx, 0, it0)
            self.tbl_firma.setItem(idx, 1, QtWidgets.QTableWidgetItem(str(f.get("unvan") or "")))
        fl.addWidget(self.tbl_firma)
        top_split.addWidget(grp_f)

        # Sağ: Yasal Defterler + Tasdik Detayları
        right_col = QtWidgets.QVBoxLayout()
        right_col.setSpacing(6)

        grp_def = QtWidgets.QGroupBox("Yasal Defterler")
        dl = QtWidgets.QVBoxLayout(grp_def)
        dl.setContentsMargins(6, 14, 6, 6)
        self.tbl_defter = QtWidgets.QTableWidget(len(self.YASAL_DEFTERLER), 3)
        self.tbl_defter.setHorizontalHeaderLabels(["Kod", "Defterin Nevi", "B/İ/S"])
        self.tbl_defter.setStyleSheet(ZIRVE_BLUE_GRID_CSS)
        self.tbl_defter.verticalHeader().setVisible(False)
        self.tbl_defter.verticalHeader().setDefaultSectionSize(21)
        self.tbl_defter.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_defter.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_defter.horizontalHeader().setStretchLastSection(True)
        self.tbl_defter.setColumnWidth(0, 50)
        self.tbl_defter.setColumnWidth(1, 280)
        for i, (dkod, dad, dtur) in enumerate(self.YASAL_DEFTERLER):
            self.tbl_defter.setItem(i, 0, QtWidgets.QTableWidgetItem(dkod))
            self.tbl_defter.setItem(i, 1, QtWidgets.QTableWidgetItem(dad))
            self.tbl_defter.setItem(i, 2, QtWidgets.QTableWidgetItem(dtur))
        self.tbl_defter.selectRow(0)
        dl.addWidget(self.tbl_defter)
        right_col.addWidget(grp_def, 1)

        grp_det = QtWidgets.QGroupBox("Tasdik Giriş Bilgileri")
        dg = QtWidgets.QGridLayout(grp_det)
        dg.setContentsMargins(8, 12, 8, 6)
        dg.setHorizontalSpacing(8)
        dg.setVerticalSpacing(4)

        self.cmb_donem = QtWidgets.QComboBox()
        yr = QtCore.QDate.currentDate().year()
        self.cmb_donem.addItems([str(yr), str(yr + 1), str(yr - 1)])
        self.rb_tek = QtWidgets.QRadioButton("Tek")
        self.rb_cift = QtWidgets.QRadioButton("Çift")
        self.rb_dort = QtWidgets.QRadioButton("Dört")
        self.rb_cift.setChecked(True)
        self.rb_noter = QtWidgets.QRadioButton("Noter")
        self.rb_diger = QtWidgets.QRadioButton("Diğer")
        self.rb_noter.setChecked(True)
        self.sp_sayfa = QtWidgets.QSpinBox()
        self.sp_sayfa.setRange(1, 10000)
        self.sp_sayfa.setValue(100)
        self.ed_noter = QtWidgets.QLineEdit("ANKARA 1. NOTERLİĞİ")
        self.dt_tasdik = QtWidgets.QDateEdit(QtCore.QDate.currentDate())
        self.dt_tasdik.setDisplayFormat("dd.MM.yyyy")
        self.dt_tasdik.setCalendarPopup(True)
        self.ed_yevmiye = QtWidgets.QLineEdit("1024")
        self.btn_ekle = zirve_metal_btn("Defter Kaydı Ekle", min_h=24, primary_blue=True)

        dg.addWidget(QtWidgets.QLabel("Hesap Dönemi:"), 0, 0)
        dg.addWidget(self.cmb_donem, 0, 1)
        dg.addWidget(QtWidgets.QLabel("Sayfa Sayısı:"), 0, 2)
        dg.addWidget(self.sp_sayfa, 0, 3)
        say_r = QtWidgets.QHBoxLayout()
        say_r.addWidget(self.rb_tek)
        say_r.addWidget(self.rb_cift)
        say_r.addWidget(self.rb_dort)
        dg.addWidget(QtWidgets.QLabel("Sayfa:"), 0, 4)
        dg.addLayout(say_r, 0, 5)

        dg.addWidget(QtWidgets.QLabel("Noter Adı:"), 1, 0)
        dg.addWidget(self.ed_noter, 1, 1, 1, 2)
        dg.addWidget(QtWidgets.QLabel("Tasdik Tarihi:"), 1, 3)
        dg.addWidget(self.dt_tasdik, 1, 4)
        dg.addWidget(QtWidgets.QLabel("Yevmiye No:"), 1, 5)
        dg.addWidget(self.ed_yevmiye, 1, 6)

        on_r = QtWidgets.QHBoxLayout()
        on_r.addWidget(self.rb_noter)
        on_r.addWidget(self.rb_diger)
        dg.addWidget(QtWidgets.QLabel("Onaylayan:"), 2, 0)
        dg.addLayout(on_r, 2, 1, 1, 2)
        dg.addWidget(self.btn_ekle, 2, 5, 1, 2)
        right_col.addWidget(grp_det)

        top_split.addLayout(right_col, 1)
        root.addLayout(top_split, 1)

        lbl_kay = QtWidgets.QLabel("Kayıt Bilgileri")
        lbl_kay.setStyleSheet("font-weight: bold; color: #A00000; font-size: 13px;")
        root.addWidget(lbl_kay)

        self.tbl_kayit = QtWidgets.QTableWidget(0, 8)
        self.tbl_kayit.setHorizontalHeaderLabels([
            "Hes. Dönemi", "Defter Kodu", "Defterin Nevi", "S. Sayısı", "Tek/Çift", "Noter Adı", "Tasdik Tarihi", "Yevmiye No"
        ])
        self.tbl_kayit.setStyleSheet(ZIRVE_BLUE_GRID_CSS)
        self.tbl_kayit.verticalHeader().setVisible(False)
        self.tbl_kayit.verticalHeader().setDefaultSectionSize(22)
        self.tbl_kayit.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_kayit.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_kayit.horizontalHeader().setStretchLastSection(True)
        root.addWidget(self.tbl_kayit, 1)

        bot = QtWidgets.QHBoxLayout()
        bot.setSpacing(8)
        self.btn_kaydet = zirve_metal_btn("Kaydet (F2)", min_h=26, primary_blue=True)
        self.btn_teslim = zirve_metal_btn("Defter Teslim Tutanağı (F6)", min_h=26)
        self.btn_onay = zirve_metal_btn("Defter Onay Formu (F12)", min_h=26)
        self.btn_kapat = zirve_metal_btn("Kapat (Esc)", text_color="#8B0000", min_h=26)
        bot.addWidget(self.btn_kaydet, 1)
        bot.addWidget(self.btn_teslim, 1)
        bot.addWidget(self.btn_onay, 1)
        bot.addWidget(self.btn_kapat, 1)
        root.addLayout(bot)

        self.btn_ekle.clicked.connect(self.add_defter_kaydi)
        self.btn_kaydet.clicked.connect(lambda: self.save_kayitlar(show_msg=True))
        self.btn_teslim.clicked.connect(lambda: QtWidgets.QMessageBox.information(self, "Teslim Tutanağı", "Defter Teslim Tutanağı yazdırma önizlemesi hazır."))
        self.btn_onay.clicked.connect(lambda: QtWidgets.QMessageBox.information(self, "Onay Formu", "Defter Onay Formu yazdırma önizlemesi hazır."))
        self.btn_kapat.clicked.connect(self.reject)

        QtWidgets.QShortcut(QtGui.QKeySequence("F2"), self, activated=lambda: self.save_kayitlar(show_msg=True))
        QtWidgets.QShortcut(QtGui.QKeySequence("Escape"), self, activated=self.reject)

        self._load_kayitlar()

    def _load_kayitlar(self) -> None:
        rows = _load_kv_json(self.repo, f"zirve_defter_tasdik_{self.firma_id}", [])
        self.tbl_kayit.setRowCount(len(rows))
        for i, r in enumerate(rows):
            vals = [
                str(r.get("donem") or ""),
                str(r.get("kod") or ""),
                str(r.get("nevi") or ""),
                str(r.get("sayfa") or ""),
                str(r.get("tip") or ""),
                str(r.get("noter") or ""),
                str(r.get("tarih") or ""),
                str(r.get("yevmiye") or ""),
            ]
            for c_i, v in enumerate(vals):
                self.tbl_kayit.setItem(i, c_i, QtWidgets.QTableWidgetItem(v))

    def add_defter_kaydi(self) -> None:
        dr = self.tbl_defter.currentRow()
        if dr < 0:
            dr = 0
        kod = self.tbl_defter.item(dr, 0).text() if self.tbl_defter.item(dr, 0) else "1"
        nevi = self.tbl_defter.item(dr, 1).text() if self.tbl_defter.item(dr, 1) else "YEVMİYE DEFTERİ"
        tip = "Tek" if self.rb_tek.isChecked() else ("Dört" if self.rb_dort.isChecked() else "Çift")
        r = self.tbl_kayit.rowCount()
        self.tbl_kayit.insertRow(r)
        vals = [
            self.cmb_donem.currentText(),
            kod,
            nevi,
            str(self.sp_sayfa.value()),
            tip,
            self.ed_noter.text().strip(),
            self.dt_tasdik.date().toString("dd.MM.yyyy"),
            self.ed_yevmiye.text().strip(),
        ]
        for c_i, v in enumerate(vals):
            self.tbl_kayit.setItem(r, c_i, QtWidgets.QTableWidgetItem(v))

    def save_kayitlar(self, show_msg: bool = True) -> int:
        out: list[dict] = []
        for r in range(self.tbl_kayit.rowCount()):
            out.append({
                "donem": self.tbl_kayit.item(r, 0).text() if self.tbl_kayit.item(r, 0) else "",
                "kod": self.tbl_kayit.item(r, 1).text() if self.tbl_kayit.item(r, 1) else "",
                "nevi": self.tbl_kayit.item(r, 2).text() if self.tbl_kayit.item(r, 2) else "",
                "sayfa": self.tbl_kayit.item(r, 3).text() if self.tbl_kayit.item(r, 3) else "",
                "tip": self.tbl_kayit.item(r, 4).text() if self.tbl_kayit.item(r, 4) else "",
                "noter": self.tbl_kayit.item(r, 5).text() if self.tbl_kayit.item(r, 5) else "",
                "tarih": self.tbl_kayit.item(r, 6).text() if self.tbl_kayit.item(r, 6) else "",
                "yevmiye": self.tbl_kayit.item(r, 7).text() if self.tbl_kayit.item(r, 7) else "",
            })
        _save_kv_json(self.repo, f"zirve_defter_tasdik_{self.firma_id}", out)
        if show_msg:
            QtWidgets.QMessageBox.information(self, "Defter Tasdik", f"{len(out)} adet defter tasdik kaydı saklandı.")
        return len(out)


# =====================================================================
# 32) GENEL KURUL KARARI EVRAKLARI (zirve/FİRMA BİLGİLERİ/122258.png)
# =====================================================================
class ZirveGenelKurulDialog(QtWidgets.QDialog):
    """Klasik Zirve Finansman Genel Kurul ve Yıllık Faaliyet Raporu penceresi."""

    YAZDIR_SECENEKLERI = [
        "Yıllık Faaliyet Raporu",
        "Genel Kurul Kararı",
        "Çağrı Mektubu",
        "Hazirun Listesi",
        "Genel Kurul Toplantı Tutanağı",
        "Dilekçe (Ticaret Odası)",
    ]

    def __init__(self, repo: Repository, firma_id: int, parent=None) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.setWindowTitle("Genel Kurul")
        self.setMinimumSize(1060, 660)
        self.setStyleSheet(ZIRVE_FORM_DIALOG_QSS)

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(6, 6, 6, 6)
        root.setSpacing(6)

        firma = self.repo.get_firma(self.firma_id) or {}
        top = QtWidgets.QHBoxLayout()
        lbl_f = QtWidgets.QLabel(f"Firma Tanıtıcı Adı (F8) :   {firma.get('kisa_kod', '')} — {firma.get('unvan', '')}")
        lbl_f.setStyleSheet("font-weight: bold; color: #0B2545;")
        self.btn_kaydet = zirve_metal_btn("Kaydet (F2)", min_h=24, primary_blue=True)
        self.btn_sil = zirve_metal_btn("Sil (Ctrl+Del)", min_h=24)
        self.btn_yazdir = zirve_metal_btn("Yazdır (F12)", min_h=24)
        self.btn_kapat = zirve_metal_btn("Kapat (Esc)", text_color="#8B0000", min_h=24)
        top.addWidget(lbl_f, 1)
        top.addWidget(self.btn_kaydet)
        top.addWidget(self.btn_sil)
        top.addWidget(self.btn_yazdir)
        top.addWidget(self.btn_kapat)
        root.addLayout(top)

        self.tabs = QtWidgets.QTabWidget()

        # Sekme 1: Genel Kurul Kararı Evrakları
        t1 = QtWidgets.QWidget()
        t1_l = QtWidgets.QHBoxLayout(t1)
        t1_l.setContentsMargins(6, 6, 6, 6)
        t1_l.setSpacing(8)

        grp_kar = QtWidgets.QGroupBox("GENEL KURUL KARARI")
        kg = QtWidgets.QGridLayout(grp_kar)
        kg.setContentsMargins(8, 14, 8, 8)
        kg.setHorizontalSpacing(8)
        kg.setVerticalSpacing(5)
        self.ed_donem = QtWidgets.QLineEdit(str(QtCore.QDate.currentDate().year()))
        self.dt_karar = QtWidgets.QDateEdit(QtCore.QDate.currentDate())
        self.dt_karar.setDisplayFormat("dd.MM.yyyy")
        self.dt_karar.setCalendarPopup(True)
        self.ed_karar_no = QtWidgets.QLineEdit("2026/01")
        self.ed_karar_metni = QtWidgets.QLineEdit("Olağan Genel Kurul Toplantısı Çağrı Kararı")
        self.txt_katilanlar = QtWidgets.QPlainTextEdit()
        self.txt_katilanlar.setMaximumHeight(90)
        self.dt_toplanti = QtWidgets.QDateEdit(QtCore.QDate.currentDate())
        self.dt_toplanti.setDisplayFormat("dd.MM.yyyy")
        self.dt_toplanti.setCalendarPopup(True)
        self.ed_saat = QtWidgets.QLineEdit("10:00")
        self.txt_gundem = QtWidgets.QPlainTextEdit("1. Açılış ve toplantı başkanlığının oluşturulması.\n2. Yıllık faaliyet raporunun okunması ve müzakeresi.\n3. Bilanço ve gelir tablosunun onaylanması.")

        kg.addWidget(QtWidgets.QLabel("Dönemi :"), 0, 0)
        kg.addWidget(self.ed_donem, 0, 1)
        kg.addWidget(QtWidgets.QLabel("Karar Tarihi :"), 1, 0)
        kg.addWidget(self.dt_karar, 1, 1)
        kg.addWidget(QtWidgets.QLabel("Karar No :"), 2, 0)
        kg.addWidget(self.ed_karar_no, 2, 1)
        kg.addWidget(QtWidgets.QLabel("Kararın Metni :"), 3, 0)
        kg.addWidget(self.ed_karar_metni, 3, 1)
        kg.addWidget(QtWidgets.QLabel("Toplantıya Katılanlar :"), 4, 0)
        kg.addWidget(self.txt_katilanlar, 4, 1)
        kg.addWidget(QtWidgets.QLabel("Toplantı Tarihi :"), 5, 0)
        kg.addWidget(self.dt_toplanti, 5, 1)
        kg.addWidget(QtWidgets.QLabel("Toplantı Saati :"), 6, 0)
        kg.addWidget(self.ed_saat, 6, 1)
        kg.addWidget(QtWidgets.QLabel("Gündem :"), 7, 0)
        kg.addWidget(self.txt_gundem, 7, 1)
        t1_l.addWidget(grp_kar, 3)

        right_col = QtWidgets.QVBoxLayout()
        right_col.setSpacing(8)
        grp_yaz = QtWidgets.QGroupBox("Yazdırma Seçeneği")
        yl = QtWidgets.QVBoxLayout(grp_yaz)
        yl.setContentsMargins(8, 12, 8, 6)
        self.yazdir_radios: list[QtWidgets.QRadioButton] = []
        for idx, ad in enumerate(self.YAZDIR_SECENEKLERI):
            rb = QtWidgets.QRadioButton(ad)
            if idx == 0:
                rb.setChecked(True)
            self.yazdir_radios.append(rb)
            yl.addWidget(rb)
        right_col.addWidget(grp_yaz)

        grp_tut = QtWidgets.QGroupBox("GENEL KURUL TOPLANTI TUTANAĞI")
        tg = QtWidgets.QGridLayout(grp_tut)
        tg.setContentsMargins(8, 14, 8, 8)
        tg.setHorizontalSpacing(8)
        tg.setVerticalSpacing(5)
        self.ed_pay_toplam = QtWidgets.QLineEdit("1000")
        self.ed_itibari = QtWidgets.QLineEdit("100.000,00")
        self.ed_baskan = QtWidgets.QLineEdit()
        self.cmb_ucret_tayin = QtWidgets.QComboBox()
        self.cmb_ucret_tayin.addItems(["Hayır", "Evet"])
        self.ed_ucret = QtWidgets.QLineEdit("0,00")
        self.rb_net = QtWidgets.QRadioButton("Net")
        self.rb_brut = QtWidgets.QRadioButton("Brüt")
        self.rb_net.setChecked(True)
        self.ed_bitis_saat = QtWidgets.QLineEdit("11:30")
        self.cmb_ortaklik = QtWidgets.QComboBox()
        self.cmb_ortaklik.addItems(["Tek Ortaklı", "Çok Ortaklı"])

        tg.addWidget(QtWidgets.QLabel("Şirket Paylarının Toplamı :"), 0, 0)
        tg.addWidget(self.ed_pay_toplam, 0, 1)
        tg.addWidget(QtWidgets.QLabel("Toplam İtibari Değer :"), 1, 0)
        tg.addWidget(self.ed_itibari, 1, 1)
        tg.addWidget(QtWidgets.QLabel("Genel Kurul Toplantı Başkanı :"), 2, 0)
        tg.addWidget(self.ed_baskan, 2, 1)
        tg.addWidget(QtWidgets.QLabel("Müdürlere Ücret Tayin :"), 3, 0)
        tg.addWidget(self.cmb_ucret_tayin, 3, 1)
        tg.addWidget(QtWidgets.QLabel("Tayin Edilen Ücret :"), 4, 0)
        tg.addWidget(self.ed_ucret, 4, 1)
        ub_r = QtWidgets.QHBoxLayout()
        ub_r.addWidget(self.rb_net)
        ub_r.addWidget(self.rb_brut)
        tg.addWidget(QtWidgets.QLabel("Ücret Şekli :"), 5, 0)
        tg.addLayout(ub_r, 5, 1)
        tg.addWidget(QtWidgets.QLabel("Toplantı Bitiş Saati :"), 6, 0)
        tg.addWidget(self.ed_bitis_saat, 6, 1)
        tg.addWidget(QtWidgets.QLabel("Ortaklık Yapısı :"), 7, 0)
        tg.addWidget(self.cmb_ortaklik, 7, 1)
        right_col.addWidget(grp_tut, 1)
        t1_l.addLayout(right_col, 2)

        self.tabs.addTab(t1, "Genel Kurul Kararı Evrakları")

        # Sekme 2: Yıllık Faaliyet Raporu Bilgileri
        t2 = QtWidgets.QWidget()
        t2_l = QtWidgets.QVBoxLayout(t2)
        t2_l.setContentsMargins(8, 8, 8, 8)
        t2_l.addWidget(QtWidgets.QLabel("Yıllık Faaliyet Raporu Özeti:"))
        self.txt_faaliyet = QtWidgets.QPlainTextEdit(
            f"{firma.get('unvan', '')} — {QtCore.QDate.currentDate().year()} Hesap Dönemi Yıllık Faaliyet Raporu"
        )
        t2_l.addWidget(self.txt_faaliyet, 1)
        self.tabs.addTab(t2, "Yıllık Faaliyet Raporu Bilgileri")

        root.addWidget(self.tabs, 1)

        self.btn_kaydet.clicked.connect(lambda: self.save_karar(show_msg=True))
        self.btn_sil.clicked.connect(self._clear_form)
        self.btn_yazdir.clicked.connect(lambda: QtWidgets.QMessageBox.information(self, "Yazdır", "Genel Kurul belgesi yazdırma önizlemesi hazır."))
        self.btn_kapat.clicked.connect(self.reject)

        QtWidgets.QShortcut(QtGui.QKeySequence("F2"), self, activated=lambda: self.save_karar(show_msg=True))
        QtWidgets.QShortcut(QtGui.QKeySequence("Escape"), self, activated=self.reject)

        self._load_karar()

    def _load_karar(self) -> None:
        d = _load_kv_json(self.repo, f"zirve_genel_kurul_{self.firma_id}", None)
        if isinstance(d, dict):
            self.ed_donem.setText(str(d.get("donem") or self.ed_donem.text()))
            self.ed_karar_no.setText(str(d.get("karar_no") or self.ed_karar_no.text()))
            self.ed_karar_metni.setText(str(d.get("karar_metni") or self.ed_karar_metni.text()))
            self.ed_baskan.setText(str(d.get("baskan") or ""))

    def _clear_form(self) -> None:
        self.ed_karar_no.clear()
        self.ed_karar_metni.clear()
        self.txt_katilanlar.clear()
        self.ed_baskan.clear()

    def save_karar(self, show_msg: bool = True) -> dict:
        data = {
            "donem": self.ed_donem.text().strip(),
            "karar_tarihi": self.dt_karar.date().toString("dd.MM.yyyy"),
            "karar_no": self.ed_karar_no.text().strip(),
            "karar_metni": self.ed_karar_metni.text().strip(),
            "toplanti_tarihi": self.dt_toplanti.date().toString("dd.MM.yyyy"),
            "baskan": self.ed_baskan.text().strip(),
            "pay_toplam": self.ed_pay_toplam.text().strip(),
            "itibari_deger": self.ed_itibari.text().strip(),
        }
        _save_kv_json(self.repo, f"zirve_genel_kurul_{self.firma_id}", data)
        if show_msg:
            QtWidgets.QMessageBox.information(self, "Genel Kurul", f"Genel Kurul kararı kaydedildi: {data['karar_no']}")
        return data


class ZirveTaksitliSatisDialog(QtWidgets.QDialog):
    """Zirve Finansman Taksitli Satışlar ve Ödeme Planları ekranı (cari/122625.png)."""

    def __init__(
        self,
        repo: Repository,
        firma_id: int,
        selected_cari_id: int | None = None,
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self._initial_cari_id = selected_cari_id
        self._kv_key = f"zirve_taksit_planlari_{self.firma_id}"
        self._planlar: list[dict[str, Any]] = _load_kv_json(self.repo, self._kv_key, [])
        if not isinstance(self._planlar, list):
            self._planlar = []
        self._cariler: list[dict[str, Any]] = []
        self._filtered_cariler: list[dict[str, Any]] = []
        self._visible_planlar: list[dict[str, Any]] = []

        self.setWindowTitle("Taksitli Satışlar ve Ödeme Planları")
        self.resize(1120, 680)
        self.setModal(True)
        self.setStyleSheet(ZIRVE_FORM_DIALOG_QSS)

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(6)

        # ── Üst Bölüm: Cari Arama + Cari Listesi ────────────────────────────────
        top_bar = QtWidgets.QHBoxLayout()
        top_bar.setSpacing(6)
        top_bar.addWidget(zirve_field_label("Cari Arama (Kod / Ünvan):", "blue"))
        self.txt_cari_ara = QtWidgets.QLineEdit()
        self.txt_cari_ara.setPlaceholderText("Cari kodu veya ünvanı yazınız...")
        self.txt_cari_ara.textChanged.connect(self._refresh_cariler)
        top_bar.addWidget(self.txt_cari_ara, 1)
        root.addLayout(top_bar)

        self.tbl_cari = QtWidgets.QTableWidget(0, 8)
        self.tbl_cari.setHorizontalHeaderLabels(
            ["Cari Kodu", "Ünvanı", "Giriş Tutarı", "Çıkış Tutarı", "Bakiye", "B/A", "Ödeme Plan Bakiye", "Şehir"]
        )
        self.tbl_cari.setStyleSheet(ZIRVE_BLUE_GRID_CSS)
        self.tbl_cari.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_cari.setSelectionMode(QtWidgets.QAbstractItemView.SingleSelection)
        self.tbl_cari.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_cari.setAlternatingRowColors(True)
        self.tbl_cari.verticalHeader().setVisible(False)
        self.tbl_cari.horizontalHeader().setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
        self.tbl_cari.setColumnWidth(6, 135)
        self.tbl_cari.setMinimumHeight(140)
        self.tbl_cari.itemSelectionChanged.connect(self._refresh_planlar)
        root.addWidget(self.tbl_cari, 2)

        # ── Orta Bölüm: Ödeme Planı Araç Çubuğu + Plan Listesi ─────────────────
        mid_bar = QtWidgets.QHBoxLayout()
        mid_bar.setSpacing(5)
        self.btn_yeni_plan = zirve_metal_btn("Yeni Plan (F3)", text_color="#0F5132", min_h=25)
        self.btn_yeni_plan.clicked.connect(self.create_plan_dialog)
        self.btn_iptal = zirve_metal_btn("İptal Et / Geri Al", min_h=25)
        self.btn_iptal.clicked.connect(self.toggle_selected_plan_active)
        self.btn_plan_sil = zirve_metal_btn("Plan Sil", text_color="#8B0000", min_h=25)
        self.btn_plan_sil.clicked.connect(self.delete_selected_plan)
        self.btn_yazdir = zirve_metal_btn("Excel / CSV", min_h=25)
        self.btn_yazdir.clicked.connect(self._export_taksitler)
        self.btn_kapat = zirve_metal_btn("Kapat (Esc)", min_h=25)
        self.btn_kapat.clicked.connect(self.reject)

        for b in (self.btn_yeni_plan, self.btn_iptal, self.btn_plan_sil, self.btn_yazdir):
            mid_bar.addWidget(b)
        mid_bar.addStretch(1)
        mid_bar.addWidget(self.btn_kapat)
        root.addLayout(mid_bar)

        self.tbl_plan = QtWidgets.QTableWidget(0, 9)
        self.tbl_plan.setHorizontalHeaderLabels(
            ["Tarih", "Evrak No", "Evrak Türü", "Aktif (E/H)", "Dvz. Cinsi", "Tutar (TL)", "Tahsilat (TL)", "Bakiye (TL)", "Açıklama"]
        )
        self.tbl_plan.setStyleSheet(ZIRVE_BLUE_GRID_CSS)
        self.tbl_plan.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_plan.setSelectionMode(QtWidgets.QAbstractItemView.SingleSelection)
        self.tbl_plan.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_plan.setAlternatingRowColors(True)
        self.tbl_plan.verticalHeader().setVisible(False)
        self.tbl_plan.horizontalHeader().setSectionResizeMode(8, QtWidgets.QHeaderView.Stretch)
        self.tbl_plan.setMinimumHeight(130)
        self.tbl_plan.itemSelectionChanged.connect(self._refresh_taksitler)
        root.addWidget(self.tbl_plan, 2)

        # ── Alt Bölüm: Sol Özet Paneli + Sağ Taksit Hareketleri ─────────────────
        bot_row = QtWidgets.QHBoxLayout()
        bot_row.setSpacing(8)

        grp_ozet = QtWidgets.QGroupBox("Seçili Plan Özeti")
        grp_ozet.setFixedWidth(250)
        og = QtWidgets.QGridLayout(grp_ozet)
        og.setContentsMargins(10, 12, 10, 10)
        og.setVerticalSpacing(6)
        self.lbl_ozet_toplam = QtWidgets.QLabel("0,00 TL")
        self.lbl_ozet_odenen = QtWidgets.QLabel("0,00 TL")
        self.lbl_ozet_kalan = QtWidgets.QLabel("0,00 TL")
        self.lbl_ozet_adet = QtWidgets.QLabel("0 / 0")
        for lbl in (self.lbl_ozet_toplam, self.lbl_ozet_odenen, self.lbl_ozet_kalan, self.lbl_ozet_adet):
            lbl.setStyleSheet("font-weight: bold; color: #0F172A;")
        self.lbl_ozet_kalan.setStyleSheet("font-weight: bold; color: #8B0000;")
        og.addWidget(zirve_field_label("Toplam Tutar :", "blue"), 0, 0)
        og.addWidget(self.lbl_ozet_toplam, 0, 1, QtCore.Qt.AlignRight)
        og.addWidget(zirve_field_label("Tahsil Edilen :", "blue"), 1, 0)
        og.addWidget(self.lbl_ozet_odenen, 1, 1, QtCore.Qt.AlignRight)
        og.addWidget(zirve_field_label("Kalan Bakiye :", "blue"), 2, 0)
        og.addWidget(self.lbl_ozet_kalan, 2, 1, QtCore.Qt.AlignRight)
        og.addWidget(zirve_field_label("Ödenen / Adet :", "blue"), 3, 0)
        og.addWidget(self.lbl_ozet_adet, 3, 1, QtCore.Qt.AlignRight)
        og.setRowStretch(4, 1)
        bot_row.addWidget(grp_ozet)

        taksit_box = QtWidgets.QVBoxLayout()
        taksit_box.setSpacing(4)
        taksit_bar = QtWidgets.QHBoxLayout()
        taksit_bar.setSpacing(5)
        self.btn_tahsil_et = zirve_metal_btn("Taksit Tahsil Et (F2)", text_color="#0F5132", min_h=24)
        self.btn_tahsil_et.clicked.connect(self.pay_selected_installment)
        self.btn_odeme_sil = zirve_metal_btn("Ödeme Sil (Ctrl+Del)", text_color="#8B0000", min_h=24)
        self.btn_odeme_sil.clicked.connect(self.unpay_selected_installment)
        taksit_bar.addWidget(self.btn_tahsil_et)
        taksit_bar.addWidget(self.btn_odeme_sil)
        taksit_bar.addStretch(1)
        taksit_box.addLayout(taksit_bar)

        self.tbl_taksit = QtWidgets.QTableWidget(0, 8)
        self.tbl_taksit.setHorizontalHeaderLabels(
            ["Vade Tarihi", "Ö.Plan Kodu", "Evrak No", "Ödendi", "Tutar (TL)", "Ödenen (TL)", "Bakiye (TL)", "Döviz Cinsi"]
        )
        self.tbl_taksit.setStyleSheet(ZIRVE_SILVER_GRID_CSS)
        self.tbl_taksit.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_taksit.setSelectionMode(QtWidgets.QAbstractItemView.SingleSelection)
        self.tbl_taksit.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_taksit.setAlternatingRowColors(True)
        self.tbl_taksit.verticalHeader().setVisible(False)
        self.tbl_taksit.horizontalHeader().setSectionResizeMode(2, QtWidgets.QHeaderView.Stretch)
        taksit_box.addWidget(self.tbl_taksit, 1)
        bot_row.addLayout(taksit_box, 1)

        root.addLayout(bot_row, 2)

        QtWidgets.QShortcut(QtGui.QKeySequence("F3"), self, activated=self.create_plan_dialog)
        QtWidgets.QShortcut(QtGui.QKeySequence("F2"), self, activated=self.pay_selected_installment)
        QtWidgets.QShortcut(QtGui.QKeySequence("Ctrl+Delete"), self, activated=self.unpay_selected_installment)
        QtWidgets.QShortcut(QtGui.QKeySequence("Escape"), self, activated=self.reject)

        self._refresh_cariler()

    def _save_plans(self) -> None:
        _save_kv_json(self.repo, self._kv_key, self._planlar)

    def _selected_cari_id(self) -> int | None:
        row = self.tbl_cari.currentRow()
        if 0 <= row < len(self._filtered_cariler):
            return int(self._filtered_cariler[row]["id"])
        return None

    def _selected_plan(self) -> dict[str, Any] | None:
        row = self.tbl_plan.currentRow()
        if 0 <= row < len(self._visible_planlar):
            return self._visible_planlar[row]
        return None

    def _cari_plan_bakiye(self, cari_id: int) -> float:
        total = 0.0
        for p in self._planlar:
            if int(p.get("cari_id") or 0) == cari_id and str(p.get("aktif", "E")) == "E":
                total += sum(float(t.get("bakiye") or 0.0) for t in p.get("taksitler", []))
        return total

    def _refresh_cariler(self) -> None:
        prev_cid = self._selected_cari_id() or self._initial_cari_id
        self._initial_cari_id = None
        self._cariler = self.repo.list_cariler(self.firma_id)
        q = self.txt_cari_ara.text().strip().lower()
        if q:
            self._filtered_cariler = [
                c
                for c in self._cariler
                if q in str(c.get("kod", "")).lower() or q in str(c.get("unvan", "")).lower()
            ]
        else:
            self._filtered_cariler = list(self._cariler)

        self.tbl_cari.blockSignals(True)
        self.tbl_cari.setRowCount(len(self._filtered_cariler))
        sel_row = 0 if self._filtered_cariler else -1
        for i, c in enumerate(self._filtered_cariler):
            cid = int(c["id"])
            if prev_cid and cid == prev_cid:
                sel_row = i
            borc = float(c.get("toplam_borc") or 0.0)
            alacak = float(c.get("toplam_alacak") or 0.0)
            bak = borc - alacak
            ba = "B" if bak > 0 else ("A" if bak < 0 else "-")
            plan_bak = self._cari_plan_bakiye(cid)
            vals = [
                str(c.get("kod", "")),
                str(c.get("unvan", "")),
                fmt_money(borc),
                fmt_money(alacak),
                fmt_money(abs(bak)),
                ba,
                fmt_money(plan_bak),
                str(c.get("sehir", "") or ""),
            ]
            for col, val in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(val)
                if col in (2, 3, 4, 6):
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                self.tbl_cari.setItem(i, col, it)
        self.tbl_cari.blockSignals(False)
        if sel_row >= 0:
            self.tbl_cari.selectRow(sel_row)
        self._refresh_planlar()

    def _refresh_planlar(self) -> None:
        cid = self._selected_cari_id()
        if cid is None:
            self._visible_planlar = []
        else:
            self._visible_planlar = [p for p in self._planlar if int(p.get("cari_id") or 0) == cid]

        self.tbl_plan.blockSignals(True)
        self.tbl_plan.setRowCount(len(self._visible_planlar))
        for i, p in enumerate(self._visible_planlar):
            taksitler = p.get("taksitler", [])
            tutar = sum(float(t.get("tutar") or 0.0) for t in taksitler)
            tahsil = sum(float(t.get("odenen") or 0.0) for t in taksitler)
            bakiye = sum(float(t.get("bakiye") or 0.0) for t in taksitler)
            vals = [
                str(p.get("tarih", "")),
                str(p.get("evrak_no", "")),
                str(p.get("evrak_turu", "Taksitli Satış")),
                str(p.get("aktif", "E")),
                str(p.get("dvz", "TL")),
                fmt_money(tutar),
                fmt_money(tahsil),
                fmt_money(bakiye),
                str(p.get("aciklama", "")),
            ]
            for col, val in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(val)
                if col in (5, 6, 7):
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                self.tbl_plan.setItem(i, col, it)
        self.tbl_plan.blockSignals(False)
        if self._visible_planlar:
            self.tbl_plan.selectRow(0)
        self._refresh_taksitler()

    def _refresh_taksitler(self) -> None:
        plan = self._selected_plan()
        if not plan:
            self.tbl_taksit.setRowCount(0)
            self.lbl_ozet_toplam.setText("0,00 TL")
            self.lbl_ozet_odenen.setText("0,00 TL")
            self.lbl_ozet_kalan.setText("0,00 TL")
            self.lbl_ozet_adet.setText("0 / 0")
            return

        taksitler = plan.get("taksitler", [])
        self.tbl_taksit.setRowCount(len(taksitler))
        toplam = 0.0
        odenen = 0.0
        kalan = 0.0
        odenen_adet = 0
        for i, t in enumerate(taksitler):
            tt = float(t.get("tutar") or 0.0)
            oo = float(t.get("odenen") or 0.0)
            kk = float(t.get("bakiye") or 0.0)
            toplam += tt
            odenen += oo
            kalan += kk
            if str(t.get("odendi", "H")) == "E":
                odenen_adet += 1
            vals = [
                str(t.get("vade_tarihi", "")),
                str(t.get("plan_kodu", "")),
                str(t.get("evrak_no", "")),
                str(t.get("odendi", "H")),
                fmt_money(tt),
                fmt_money(oo),
                fmt_money(kk),
                str(t.get("dvz", plan.get("dvz", "TL"))),
            ]
            for col, val in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(val)
                if col in (4, 5, 6):
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                if col == 3 and val == "E":
                    it.setForeground(QtGui.QColor("#0F5132"))
                self.tbl_taksit.setItem(i, col, it)

        dvz = str(plan.get("dvz", "TL"))
        self.lbl_ozet_toplam.setText(f"{fmt_money(toplam)} {dvz}")
        self.lbl_ozet_odenen.setText(f"{fmt_money(odenen)} {dvz}")
        self.lbl_ozet_kalan.setText(f"{fmt_money(kalan)} {dvz}")
        self.lbl_ozet_adet.setText(f"{odenen_adet} / {len(taksitler)}")

    def add_plan(
        self,
        cari_id: int,
        evrak_no: str,
        evrak_turu: str = "Taksitli Satış",
        tarih_str: str | None = None,
        tutar: float = 0.0,
        pesinat: float = 0.0,
        taksit_sayisi: int = 3,
        dvz: str = "TL",
        aciklama: str = "",
    ) -> dict[str, Any]:
        qd = QtCore.QDate.fromString(tarih_str, "dd.MM.yyyy") if tarih_str else QtCore.QDate.currentDate()
        if not qd.isValid():
            qd = QtCore.QDate.currentDate()
        adet = max(1, int(taksit_sayisi))
        kalan_ana = max(0.0, float(tutar) - float(pesinat))
        taksit_tutari = round(kalan_ana / adet, 2)
        plan_kodu = f"OP-{len(self._planlar) + 1:04d}"

        taksitler: list[dict[str, Any]] = []
        if pesinat > 0:
            taksitler.append(
                {
                    "vade_tarihi": qd.toString("dd.MM.yyyy"),
                    "plan_kodu": plan_kodu,
                    "evrak_no": f"{evrak_no}-P",
                    "odendi": "E",
                    "tutar": round(float(pesinat), 2),
                    "odenen": round(float(pesinat), 2),
                    "bakiye": 0.0,
                    "dvz": dvz,
                }
            )
        dagitilan = 0.0
        for idx in range(adet):
            pay = round(kalan_ana - dagitilan, 2) if idx == adet - 1 else taksit_tutari
            dagitilan += pay
            vade = qd.addMonths(idx + 1).toString("dd.MM.yyyy")
            taksitler.append(
                {
                    "vade_tarihi": vade,
                    "plan_kodu": plan_kodu,
                    "evrak_no": f"{evrak_no}/{idx + 1}",
                    "odendi": "H",
                    "tutar": pay,
                    "odenen": 0.0,
                    "bakiye": pay,
                    "dvz": dvz,
                }
            )

        plan = {
            "id": len(self._planlar) + 1,
            "cari_id": int(cari_id),
            "plan_kodu": plan_kodu,
            "tarih": qd.toString("dd.MM.yyyy"),
            "evrak_no": evrak_no.strip() or plan_kodu,
            "evrak_turu": evrak_turu,
            "aktif": "E",
            "dvz": dvz,
            "aciklama": aciklama.strip(),
            "taksitler": taksitler,
        }
        self._planlar.append(plan)
        self._save_plans()
        self._refresh_cariler()
        return plan

    def create_plan_dialog(self) -> None:
        cid = self._selected_cari_id()
        if cid is None:
            QtWidgets.QMessageBox.information(self, "Uyarı", "Lütfen önce bir Cari Hesap seçiniz.")
            return

        dlg = QtWidgets.QDialog(self)
        dlg.setWindowTitle("Yeni Taksitli Satış / Ödeme Planı")
        dlg.setStyleSheet(ZIRVE_FORM_DIALOG_QSS)
        dlg.resize(440, 320)
        fl = QtWidgets.QFormLayout(dlg)
        fl.setContentsMargins(12, 12, 12, 12)
        fl.setSpacing(8)

        ed_evrak = QtWidgets.QLineEdit(f"TS-{len(self._planlar) + 1:04d}")
        cmb_tur = QtWidgets.QComboBox()
        cmb_tur.addItems(["Taksitli Satış", "Ödeme Planı", "Senetli Satış"])
        dt_bas = QtWidgets.QDateEdit(QtCore.QDate.currentDate())
        dt_bas.setCalendarPopup(True)
        dt_bas.setDisplayFormat("dd.MM.yyyy")
        spn_tutar = QtWidgets.QDoubleSpinBox()
        spn_tutar.setRange(0.0, 999_999_999.0)
        spn_tutar.setDecimals(2)
        spn_tutar.setValue(12000.0)
        spn_pesinat = QtWidgets.QDoubleSpinBox()
        spn_pesinat.setRange(0.0, 999_999_999.0)
        spn_pesinat.setDecimals(2)
        spn_taksit = QtWidgets.QSpinBox()
        spn_taksit.setRange(1, 60)
        spn_taksit.setValue(6)
        cmb_dvz = QtWidgets.QComboBox()
        cmb_dvz.addItems(["TL", "USD", "EUR"])
        ed_ack = QtWidgets.QLineEdit()

        fl.addRow("Evrak No:", ed_evrak)
        fl.addRow("Evrak Türü:", cmb_tur)
        fl.addRow("Başlangıç Tarihi:", dt_bas)
        fl.addRow("Toplam Tutar:", spn_tutar)
        fl.addRow("Peşinat:", spn_pesinat)
        fl.addRow("Taksit Sayısı:", spn_taksit)
        fl.addRow("Döviz Cinsi:", cmb_dvz)
        fl.addRow("Açıklama:", ed_ack)

        btns = QtWidgets.QHBoxLayout()
        b_ok = zirve_metal_btn("Planı Oluştur (F2)", text_color="#0F5132", min_h=26)
        b_cancel = zirve_metal_btn("Vazgeç", min_h=26)
        b_ok.clicked.connect(dlg.accept)
        b_cancel.clicked.connect(dlg.reject)
        btns.addStretch(1)
        btns.addWidget(b_ok)
        btns.addWidget(b_cancel)
        fl.addRow(btns)

        if dlg.exec_() == QtWidgets.QDialog.Accepted:
            self.add_plan(
                cari_id=cid,
                evrak_no=ed_evrak.text(),
                evrak_turu=cmb_tur.currentText(),
                tarih_str=dt_bas.date().toString("dd.MM.yyyy"),
                tutar=spn_tutar.value(),
                pesinat=spn_pesinat.value(),
                taksit_sayisi=spn_taksit.value(),
                dvz=cmb_dvz.currentText(),
                aciklama=ed_ack.text(),
            )

    def toggle_selected_plan_active(self) -> None:
        plan = self._selected_plan()
        if not plan:
            return
        plan["aktif"] = "H" if str(plan.get("aktif", "E")) == "E" else "E"
        self._save_plans()
        self._refresh_cariler()

    def delete_selected_plan(self) -> None:
        plan = self._selected_plan()
        if not plan:
            return
        self._planlar = [p for p in self._planlar if p is not plan]
        self._save_plans()
        self._refresh_cariler()

    def pay_selected_installment(self) -> None:
        plan = self._selected_plan()
        row = self.tbl_taksit.currentRow()
        if not plan or row < 0 or row >= len(plan.get("taksitler", [])):
            return
        t = plan["taksitler"][row]
        tt = float(t.get("tutar") or 0.0)
        t["odendi"] = "E"
        t["odenen"] = tt
        t["bakiye"] = 0.0
        self._save_plans()
        self._refresh_cariler()

    def unpay_selected_installment(self) -> None:
        plan = self._selected_plan()
        row = self.tbl_taksit.currentRow()
        if not plan or row < 0 or row >= len(plan.get("taksitler", [])):
            return
        t = plan["taksitler"][row]
        tt = float(t.get("tutar") or 0.0)
        t["odendi"] = "H"
        t["odenen"] = 0.0
        t["bakiye"] = tt
        self._save_plans()
        self._refresh_cariler()

    def _export_taksitler(self) -> None:
        from zirvepardus.ui.widgets import export_table_to_csv

        export_table_to_csv(self, self.tbl_taksit, "taksit_plani.csv")


class ZirveExcelVeriCekmeDialog(QtWidgets.QDialog):
    """Zirve İşletme Defteri Excel'den Veri Çekme Formu (işl7.png)."""

    def __init__(
        self,
        repo: Repository,
        firma_id: int,
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self._kv_key = f"zirve_excel_sablon_{self.firma_id}"
        self.imported_count = 0

        self.setWindowTitle("Excel'den Veri Çekme Formu")
        self.resize(760, 620)
        self.setModal(True)
        self.setStyleSheet(ZIRVE_FORM_DIALOG_QSS)

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(8)

        grp_ust = QtWidgets.QGroupBox("Excel Dosyası Bilgileri")
        ug = QtWidgets.QVBoxLayout(grp_ust)
        ug.setContentsMargins(10, 12, 10, 10)
        ug.setSpacing(6)

        row_ack = QtWidgets.QHBoxLayout()
        row_ack.addWidget(zirve_field_label("Açıklama - Excel Sayfa Adı :", "blue"))
        self.ed_sayfa_ack = QtWidgets.QLineEdit("İşletme Defteri Aktarımı - Sayfa1")
        row_ack.addWidget(self.ed_sayfa_ack, 1)
        ug.addLayout(row_ack)

        self.tbl_sayfalar = QtWidgets.QTableWidget(1, 3)
        self.tbl_sayfalar.setHorizontalHeaderLabels(["Açıklama", "Excel Sayfa Adı", "Ondalık Simgesi"])
        self.tbl_sayfalar.setStyleSheet(ZIRVE_BLUE_GRID_CSS)
        self.tbl_sayfalar.verticalHeader().setVisible(False)
        self.tbl_sayfalar.horizontalHeader().setSectionResizeMode(0, QtWidgets.QHeaderView.Stretch)
        self.tbl_sayfalar.setColumnWidth(1, 135)
        self.tbl_sayfalar.setColumnWidth(2, 135)
        self.tbl_sayfalar.setFixedHeight(66)
        for c, val in enumerate(["İşletme Defteri Aktarımı", "Sayfa1", ","]):
            self.tbl_sayfalar.setItem(0, c, QtWidgets.QTableWidgetItem(val))
        ug.addWidget(self.tbl_sayfalar)

        ug.addWidget(zirve_field_label("Excel Sütun No - Zirve Tablo Sütun Adı", "blue"))
        self.tbl_esleme = QtWidgets.QTableWidget(0, 2)
        self.tbl_esleme.setHorizontalHeaderLabels(["Excel Sütun No", "Zirve Tablo Sütun Başlık Adı"])
        self.tbl_esleme.setStyleSheet(ZIRVE_SILVER_GRID_CSS)
        self.tbl_esleme.verticalHeader().setVisible(False)
        self.tbl_esleme.horizontalHeader().setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
        self.tbl_esleme.setColumnWidth(0, 140)
        ug.addWidget(self.tbl_esleme, 1)

        btn_tab_row = QtWidgets.QHBoxLayout()
        btn_tab_row.addStretch(1)
        self.btn_tablo_kaydet = zirve_metal_btn("Tabloları Kaydet (F2)", min_h=25)
        self.btn_tablo_kaydet.clicked.connect(lambda: self.save_template(show_msg=True))
        btn_tab_row.addWidget(self.btn_tablo_kaydet)
        btn_tab_row.addStretch(1)
        ug.addLayout(btn_tab_row)
        root.addWidget(grp_ust, 1)

        grp_alt = QtWidgets.QGroupBox("Aktarım Ayarları ve Dosya Seçimi")
        ag = QtWidgets.QGridLayout(grp_alt)
        ag.setContentsMargins(10, 12, 10, 10)
        ag.setHorizontalSpacing(10)
        ag.setVerticalSpacing(6)

        self.cmb_ana_kod = QtWidgets.QComboBox()
        self.cmb_ana_kod.addItems(["ML", "Gİ", "DE", "Dİ", "Mİ", "Sİ"])
        self.cmb_sayfa_turu = QtWidgets.QComboBox()
        self.cmb_sayfa_turu.addItems(["GIDER", "GELIR"])

        w_kod = QtWidgets.QWidget()
        hk = QtWidgets.QHBoxLayout(w_kod)
        hk.setContentsMargins(0, 0, 0, 0)
        hk.setSpacing(6)
        hk.addWidget(zirve_field_label("Ana Hesap Kodu:", "blue"))
        hk.addWidget(self.cmb_ana_kod)
        hk.addWidget(zirve_field_label("Sayfa:", "blue"))
        hk.addWidget(self.cmb_sayfa_turu)
        ag.addWidget(w_kod, 0, 0)

        lbl_not = QtWidgets.QLabel(
            "Not : İşletme Defteri Excel aktarımı için; Tarih, Açıklama,\n"
            "Evrak Tarihi, KDV Oran ve Matrah sütunları mutlaka girilmelidir."
        )
        lbl_not.setStyleSheet("color: #8B0000; font-size: 10.5px;")
        ag.addWidget(lbl_not, 0, 1)

        grp_kdv = QtWidgets.QGroupBox("KDV")
        kl = QtWidgets.QHBoxLayout(grp_kdv)
        kl.setContentsMargins(8, 6, 8, 6)
        self.rb_kdv_dahil = QtWidgets.QRadioButton("Dahil")
        self.rb_kdv_haric = QtWidgets.QRadioButton("Hariç")
        self.rb_kdv_haric.setChecked(True)
        kl.addWidget(self.rb_kdv_dahil)
        kl.addWidget(self.rb_kdv_haric)
        ag.addWidget(grp_kdv, 0, 2)

        dosya_row = QtWidgets.QHBoxLayout()
        dosya_row.addWidget(zirve_field_label("Excel Dosya Adı (F1) :", "red"))
        self.ed_dosya = QtWidgets.QLineEdit()
        self.ed_dosya.setPlaceholderText("CSV / TSV / Excel dosyası seçiniz...")
        self.btn_dosya_sec = zirve_metal_btn("...", min_h=23)
        self.btn_dosya_sec.setFixedWidth(32)
        self.btn_dosya_sec.clicked.connect(self._browse_file)
        dosya_row.addWidget(self.ed_dosya, 1)
        dosya_row.addWidget(self.btn_dosya_sec)
        ag.addLayout(dosya_row, 1, 0, 1, 3)

        act_row = QtWidgets.QHBoxLayout()
        act_row.addStretch(1)
        self.btn_aktar = zirve_metal_btn("Aktar (F3)", text_color="#0F5132", min_h=26)
        self.btn_aktar.clicked.connect(self._on_aktar)
        self.btn_kapat = zirve_metal_btn("Kapat (Esc)", text_color="#8B0000", min_h=26)
        self.btn_kapat.clicked.connect(self.reject)
        act_row.addWidget(self.btn_aktar)
        act_row.addWidget(self.btn_kapat)
        act_row.addStretch(1)
        ag.addLayout(act_row, 2, 0, 1, 3)

        root.addWidget(grp_alt)

        QtWidgets.QShortcut(QtGui.QKeySequence("F1"), self, activated=self._browse_file)
        QtWidgets.QShortcut(QtGui.QKeySequence("F2"), self, activated=lambda: self.save_template(show_msg=True))
        QtWidgets.QShortcut(QtGui.QKeySequence("F3"), self, activated=self._on_aktar)
        QtWidgets.QShortcut(QtGui.QKeySequence("Escape"), self, activated=self.reject)

        self._load_template()

    def _default_mapping(self) -> list[list[str]]:
        return [
            ["A", "Tarih"],
            ["B", "Evrak Tarihi"],
            ["C", "Evrak No"],
            ["D", "Açıklama"],
            ["E", "KDV Oranı"],
            ["F", "Matrah"],
            ["G", "Toplam"],
            ["H", "Hesap Kodu"],
        ]

    def _load_template(self) -> None:
        saved = _load_kv_json(self.repo, self._kv_key, None)
        rows = self._default_mapping()
        if isinstance(saved, dict):
            if saved.get("sayfa_ack"):
                self.ed_sayfa_ack.setText(str(saved["sayfa_ack"]))
            if isinstance(saved.get("esleme"), list) and saved["esleme"]:
                rows = saved["esleme"]
        self.tbl_esleme.setRowCount(len(rows))
        for r_i, pair in enumerate(rows):
            self.tbl_esleme.setItem(r_i, 0, QtWidgets.QTableWidgetItem(str(pair[0]) if len(pair) > 0 else ""))
            self.tbl_esleme.setItem(r_i, 1, QtWidgets.QTableWidgetItem(str(pair[1]) if len(pair) > 1 else ""))

    def save_template(self, show_msg: bool = True) -> dict[str, Any]:
        esleme: list[list[str]] = []
        for r_i in range(self.tbl_esleme.rowCount()):
            c0 = self.tbl_esleme.item(r_i, 0)
            c1 = self.tbl_esleme.item(r_i, 1)
            esleme.append([c0.text().strip() if c0 else "", c1.text().strip() if c1 else ""])
        data = {
            "sayfa_ack": self.ed_sayfa_ack.text().strip(),
            "ana_kod": self.cmb_ana_kod.currentText(),
            "sayfa_turu": self.cmb_sayfa_turu.currentText(),
            "kdv_dahil": self.rb_kdv_dahil.isChecked(),
            "esleme": esleme,
        }
        _save_kv_json(self.repo, self._kv_key, data)
        if show_msg and QtWidgets.QApplication.platformName() != "offscreen":
            QtWidgets.QMessageBox.information(self, "Şablon Kaydedildi", "Excel sütun eşleme tablosu kaydedildi.")
        return data

    def _browse_file(self) -> None:
        path, _ = QtWidgets.QFileDialog.getOpenFileName(
            self,
            "Excel / CSV Dosyası Seç",
            "",
            "Veri Dosyaları (*.csv *.tsv *.txt *.xlsx);;Tüm Dosyalar (*)",
        )
        if path:
            self.ed_dosya.setText(path)

    @staticmethod
    def _col_letter_to_idx(letter: str) -> int | None:
        s = letter.strip().upper()
        if not s or not s.isalpha():
            return None
        idx = 0
        for ch in s:
            idx = idx * 26 + (ord(ch) - ord("A") + 1)
        return idx - 1

    @staticmethod
    def _parse_num(val: str) -> float:
        s = str(val or "").strip().replace(" ", "")
        if not s:
            return 0.0
        if "," in s and "." in s:
            if s.rfind(",") > s.rfind("."):
                s = s.replace(".", "").replace(",", ".")
            else:
                s = s.replace(",", "")
        elif "," in s:
            s = s.replace(",", ".")
        try:
            return float(s)
        except ValueError:
            return 0.0

    def import_csv_file(self, path: str, show_msg: bool = True) -> int:
        import csv
        from pathlib import Path

        p = Path(path)
        if not p.exists():
            if show_msg and QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Dosya Bulunamadı", f"Dosya bulunamadı: {path}")
            return 0

        self.save_template(show_msg=False)
        col_map: dict[str, int] = {}
        for r_i in range(self.tbl_esleme.rowCount()):
            c0 = self.tbl_esleme.item(r_i, 0)
            c1 = self.tbl_esleme.item(r_i, 1)
            idx = self._col_letter_to_idx(c0.text() if c0 else "")
            name = (c1.text() if c1 else "").strip().lower()
            if idx is not None and name:
                col_map[name] = idx

        raw = p.read_text(encoding="utf-8-sig", errors="replace")
        lines = [ln for ln in raw.splitlines() if ln.strip()]
        if not lines:
            return 0
        delim = ";" if lines[0].count(";") >= lines[0].count(",") else ","
        reader = csv.reader(lines, delimiter=delim)
        ana_kod = self.cmb_ana_kod.currentText()
        sayfa_turu = self.cmb_sayfa_turu.currentText()
        kdv_dahil = self.rb_kdv_dahil.isChecked()
        alt_tur = "GIDER" if sayfa_turu == "GIDER" else "DIGER_GELIR"

        count = 0
        for row_idx, row in enumerate(reader):
            if not row:
                continue
            first_cell = str(row[0]).strip().lower()
            if row_idx == 0 and any(h in first_cell for h in ("tarih", "date", "kod")):
                continue

            def _get(key: str, default: str = "") -> str:
                ci = col_map.get(key)
                if ci is not None and 0 <= ci < len(row):
                    return str(row[ci]).strip()
                return default

            tarih = _get("tarih") or QtCore.QDate.currentDate().toString("yyyy-MM-dd")
            evrak_t = _get("evrak tarihi") or tarih
            evrak_no = _get("evrak no") or f"XLS-{count + 1:03d}"
            ack = _get("açıklama") or "Excel Aktarımı"
            kdv_oran = self._parse_num(_get("kdv oranı") or "20")
            raw_matrah = self._parse_num(_get("matrah") or "0")
            raw_toplam = self._parse_num(_get("toplam") or "0")
            hesap_kodu = _get("hesap kodu")

            if kdv_dahil and raw_matrah > 0 and kdv_oran > 0:
                matrah = round(raw_matrah / (1.0 + kdv_oran / 100.0), 2)
                kdv_tutar = round(raw_matrah - matrah, 2)
            elif raw_matrah > 0:
                matrah = round(raw_matrah, 2)
                kdv_tutar = round(matrah * kdv_oran / 100.0, 2)
            elif raw_toplam > 0:
                matrah = round(raw_toplam / (1.0 + kdv_oran / 100.0), 2)
                kdv_tutar = round(raw_toplam - matrah, 2)
            else:
                matrah = 0.0
                kdv_tutar = 0.0

            self.repo.save_isletme_kaydi(
                firma_id=self.firma_id,
                sayfa_turu=sayfa_turu,
                kayit_tarihi=tarih,
                belge_tarihi=evrak_t,
                belge_no=evrak_no,
                belge_turu="FT",
                islem_kodu=ana_kod,
                alt_tur=alt_tur,
                cari_unvan=ack,
                aciklama=ack,
                kdv_orani=kdv_oran,
                matrah_tutar=matrah,
                kdv_tutar=kdv_tutar,
                hesap_kodu=hesap_kodu,
            )
            count += 1

        self.imported_count = count
        if show_msg and QtWidgets.QApplication.platformName() != "offscreen":
            QtWidgets.QMessageBox.information(self, "Aktarım Tamamlandı", f"{count} adet kayıt işletme defterine aktarıldı.")
        return count

    def _on_aktar(self) -> None:
        path = self.ed_dosya.text().strip()
        if not path:
            QtWidgets.QMessageBox.information(self, "Uyarı", "Lütfen aktarılacak CSV/Excel dosyasını seçiniz.")
            return
        if self.import_csv_file(path, show_msg=True) > 0:
            self.accept()


class ZirveKdvKodTablosuDialog(QtWidgets.QDialog):
    """Zirve KDV Kod Tablosu Hazırla [F5] Penceresi (frame_02.png / frame_04.png)."""

    def __init__(
        self,
        repo: Repository,
        firma_id: int,
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self._firma = self.repo.get_firma(self.firma_id) or {}

        self.setWindowTitle("KDV Kod Tablosu")
        self.resize(1040, 560)
        self.setModal(True)
        self.setStyleSheet(ZIRVE_FORM_DIALOG_QSS)

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(10, 8, 10, 8)
        root.setSpacing(6)

        hdr = QtWidgets.QHBoxLayout()
        hdr.addWidget(QtWidgets.QLabel("<b>Firma Unvanı :</b>"))
        lbl_unv = QtWidgets.QLabel(str(self._firma.get("unvan") or self._firma.get("kisa_kod") or ""))
        lbl_unv.setStyleSheet("color: #8B0000; font-weight: bold;")
        hdr.addWidget(lbl_unv, 1)
        root.addLayout(hdr)

        body = QtWidgets.QHBoxLayout()
        body.setSpacing(10)

        # Sol Bölme: Matrah Kod Tablosu + İndirilecek KDV Tablosu
        left_v = QtWidgets.QVBoxLayout()
        left_v.setSpacing(6)

        lbl_no = QtWidgets.QLabel("<b>No6 için Hesap Kodları</b>")
        lbl_no.setStyleSheet("color: #111827;")
        left_v.addWidget(lbl_no)
        lbl_tip = QtWidgets.QLabel('Örnek : 9 / 10 Tevkifat Oranı İçin; Tevkifat-1 kısmına "9", Tevkifat-2 kısımına da "10" yazılmalıdır.')
        lbl_tip.setStyleSheet("font-size: 10.5px; color: #374151;")
        left_v.addWidget(lbl_tip)

        self.tbl_kod_matrah = QtWidgets.QTableWidget(0, 7)
        self.tbl_kod_matrah.setHorizontalHeaderLabels([
            "Kod", "Kdv Oranı", "Tevkifat-1 (Pay)", "Tevkifat-2 (Payda)", "Hesap Kodu 1", "Hesap Kodu 2", "Hesap Kodu 3"
        ])
        self.tbl_kod_matrah.setStyleSheet(ZIRVE_BLUE_GRID_CSS)
        self.tbl_kod_matrah.setAlternatingRowColors(True)
        self.tbl_kod_matrah.verticalHeader().setVisible(False)
        self.tbl_kod_matrah.verticalHeader().setDefaultSectionSize(20)
        self.tbl_kod_matrah.horizontalHeader().setSectionResizeMode(QtWidgets.QHeaderView.Stretch)
        left_v.addWidget(self.tbl_kod_matrah, 3)

        mid_ind = QtWidgets.QHBoxLayout()
        mid_ind.addWidget(QtWidgets.QLabel("İndirilecek KDV (191 li Hesaplar)"))
        mid_ind.addStretch(1)
        b_ktev = zirve_metal_btn("Kısmi Tevkifat Uygulanan İşlemler Kod Tablosu", text_color="#6D28D9", min_h=22)
        b_ktev.setFixedWidth(345)
        mid_ind.addWidget(b_ktev)
        left_v.addLayout(mid_ind)

        self.tbl_kod_ind = QtWidgets.QTableWidget(0, 6)
        self.tbl_kod_ind.setHorizontalHeaderLabels([
            "Kod", "Kdv Oranı", "Hesap Kodu 1", "Hesap Kodu 2", "Hesap Kodu 3", "Hesap Kodu 4"
        ])
        self.tbl_kod_ind.setStyleSheet(ZIRVE_BLUE_GRID_CSS)
        self.tbl_kod_ind.setAlternatingRowColors(True)
        self.tbl_kod_ind.verticalHeader().setVisible(False)
        self.tbl_kod_ind.verticalHeader().setDefaultSectionSize(20)
        self.tbl_kod_ind.horizontalHeader().setSectionResizeMode(QtWidgets.QHeaderView.Stretch)
        left_v.addWidget(self.tbl_kod_ind, 2)
        body.addLayout(left_v, 4)

        # Sağ Bölme: 10'dan fazla Hesap Kodu ek tablosu
        right_v = QtWidgets.QVBoxLayout()
        right_v.setSpacing(6)
        lbl_ek = QtWidgets.QLabel("10 dan fazla Hesap Kodu kullanılacaksa\naşağıdaki tablo kullanılabilir.")
        lbl_ek.setStyleSheet("color: #B91C1C; font-weight: bold; font-size: 11px;")
        right_v.addWidget(lbl_ek)

        self.tbl_kod_ek = QtWidgets.QTableWidget(10, 1)
        self.tbl_kod_ek.setHorizontalHeaderLabels(["Hesap Kodu"])
        self.tbl_kod_ek.setStyleSheet(ZIRVE_BLUE_GRID_CSS)
        self.tbl_kod_ek.verticalHeader().setVisible(False)
        self.tbl_kod_ek.verticalHeader().setDefaultSectionSize(20)
        self.tbl_kod_ek.horizontalHeader().setSectionResizeMode(QtWidgets.QHeaderView.Stretch)
        right_v.addWidget(self.tbl_kod_ek, 1)
        body.addLayout(right_v, 1)
        root.addLayout(body, 1)

        # Alt Notlar + Butonlar
        bot = QtWidgets.QHBoxLayout()
        notes_v = QtWidgets.QVBoxLayout()
        notes_v.setSpacing(1)
        for nt in (
            "F1 --- Hesap Planı Tablosunu Açar. (Hesap Kodunda iken)",
            'Not : Detayı "H"ayır olan hesap kodları da girilebilir.',
            "Not : 611 li hesap kodları için (-) değer otomatik olarak alınır.",
        ):
            lb = QtWidgets.QLabel(nt)
            lb.setStyleSheet("font-size: 10.5px; color: #111827;")
            notes_v.addWidget(lb)
        bot.addLayout(notes_v, 1)

        self.btn_kaydet_cik = zirve_metal_btn("Kaydet Çık (F2)", min_h=24)
        self.btn_kapat = zirve_metal_btn("Kapat (ESC)", min_h=24)
        self.btn_kaydet = zirve_metal_btn("Kaydet (F3)", min_h=24)
        self.btn_kaydet_cik.clicked.connect(self._save_and_close)
        self.btn_kaydet.clicked.connect(lambda: self._save_data(show_msg=True))
        self.btn_kapat.clicked.connect(self.reject)
        for b in (self.btn_kaydet_cik, self.btn_kapat, self.btn_kaydet):
            b.setFixedWidth(120)
            bot.addWidget(b)
        root.addLayout(bot)

        QtWidgets.QShortcut(QtGui.QKeySequence("F2"), self, activated=self._save_and_close)
        QtWidgets.QShortcut(QtGui.QKeySequence("F3"), self, activated=lambda: self._save_data(show_msg=True))
        QtWidgets.QShortcut(QtGui.QKeySequence("Escape"), self, activated=self.reject)

        self._load_data()

    def _kv_key(self) -> str:
        return f"zirve_kdv1_kod_tablosu_{self.firma_id}"

    def _load_data(self) -> None:
        default_matrah = [
            ["No6", "1,00", "", "", "600.01", "", ""],
            ["No8", "", "", "", "", "", ""],
            ["No10", "", "", "", "", "", ""],
            ["No12", "", "", "", "", "", ""],
            ["No7", "", "", "", "", "", ""],
            ["No9", "", "", "", "", "", ""],
            ["No11", "", "", "", "", "", ""],
            ["No13", "", "", "", "", "", ""],
            ["No8.1", "10,00", "", "", "600.10", "", ""],
            ["No9.1", "", "", "", "", "", ""],
            ["No10.1", "20,00", "", "", "600.20", "601.02", ""],
        ]
        default_ind = [
            ["İnd.KDV1", "1,00", "191.01", "", "", ""],
            ["İnd.KDV2", "", "", "", "", ""],
            ["İnd.KDV3", "", "", "", "", ""],
            ["İnd.KDV4", "10,00", "191.10", "", "", ""],
            ["İnd.KDV5", "20,00", "191.20", "", "", ""],
            ["İthalde Öd. KDV 1", "1,00", "", "", "", ""],
            ["İthalde Öd. KDV 10", "10,00", "", "", "", ""],
            ["İthalde Öd. KDV 20", "20,00", "", "", "", ""],
        ]
        saved = _load_kv_json(self.repo, self._kv_key(), None)
        m_rows = saved.get("matrah") if isinstance(saved, dict) and isinstance(saved.get("matrah"), list) else default_matrah
        i_rows = saved.get("ind") if isinstance(saved, dict) and isinstance(saved.get("ind"), list) else default_ind

        self.tbl_kod_matrah.setRowCount(len(m_rows))
        for r_i, row_vals in enumerate(m_rows):
            for c_i in range(7):
                val = str(row_vals[c_i]) if c_i < len(row_vals) else ""
                it = QtWidgets.QTableWidgetItem(val)
                if c_i == 1:
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                self.tbl_kod_matrah.setItem(r_i, c_i, it)

        self.tbl_kod_ind.setRowCount(len(i_rows))
        for r_i, row_vals in enumerate(i_rows):
            for c_i in range(6):
                val = str(row_vals[c_i]) if c_i < len(row_vals) else ""
                it = QtWidgets.QTableWidgetItem(val)
                if c_i == 1:
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                self.tbl_kod_ind.setItem(r_i, c_i, it)

    def _save_data(self, show_msg: bool = False) -> None:
        m_rows = [
            [(self.tbl_kod_matrah.item(r, c).text() if self.tbl_kod_matrah.item(r, c) else "") for c in range(7)]
            for r in range(self.tbl_kod_matrah.rowCount())
        ]
        i_rows = [
            [(self.tbl_kod_ind.item(r, c).text() if self.tbl_kod_ind.item(r, c) else "") for c in range(6)]
            for r in range(self.tbl_kod_ind.rowCount())
        ]
        _save_kv_json(self.repo, self._kv_key(), {"matrah": m_rows, "ind": i_rows})
        if show_msg and QtWidgets.QApplication.platformName() != "offscreen":
            QtWidgets.QMessageBox.information(self, "Kaydedildi", "KDV-1 kod tablosu kaydedildi.")

    def _save_and_close(self) -> None:
        self._save_data(show_msg=False)
        self.accept()


class ZirveKdvBeyannamesiDialog(QtWidgets.QDialog):
    """Zirve 9 Sekmeli Katma Değer Vergisi Beyannamesi (KDV-1, işl8.png)."""

    _AYLAR = [
        "OCAK",
        "ŞUBAT",
        "MART",
        "NİSAN",
        "MAYIS",
        "HAZİRAN",
        "TEMMUZ",
        "AĞUSTOS",
        "EYLÜL",
        "EKİM",
        "KASIM",
        "ARALIK",
    ]

    def __init__(
        self,
        repo: Repository,
        firma_id: int,
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self._firma = self.repo.get_firma(self.firma_id) or {}

        self.setWindowTitle(
            f"Katma Değer Vergisi Beyannamesi --- Çalışma Yılı : {QtCore.QDate.currentDate().year()} --- Firma Tanıtıcı Adı : {self._firma.get('kisa_kod', '')}"
        )
        self.resize(1240, 720)
        self.setModal(True)
        self.setStyleSheet(ZIRVE_FORM_DIALOG_QSS)

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(6, 5, 6, 5)
        root.setSpacing(4)

        # ── 1. Üst 2 Satırlı Klasik Zirve Metal Bar (frame_06.png) ─────────────
        top_grid = QtWidgets.QGridLayout()
        top_grid.setSpacing(3)
        self.btn_kaydet = zirve_metal_btn("Kaydet (F2)", min_h=22)
        self.btn_kod_tablo = zirve_metal_btn("Kod Tablosu Hazırla (F5)", min_h=22)
        self.btn_hazirla = zirve_metal_btn("Beyanname Hazırla (F9)", min_h=22)
        self.btn_kontrol = zirve_metal_btn("KDV Kontrol (F6)", min_h=22)
        self.btn_xml = zirve_metal_btn("XML Dosya Oluştur (F11)", min_h=22)
        self.btn_yazdir = zirve_metal_btn("Yazdır (F12)", min_h=22)

        self.btn_sil = zirve_metal_btn("Sil (Ctrl+Del)", min_h=22)
        self.btn_kopyala = zirve_metal_btn("Kod Tablosu Kopyala (F7)", min_h=22)
        self.btn_muavin = zirve_metal_btn("Muavin (F4)", min_h=22)
        self.btn_pos = zirve_metal_btn("Pos Kontrol", min_h=22)
        self.btn_mizan = zirve_metal_btn("Mizan (Alt+M)", min_h=22)
        self.btn_xml_sil = zirve_metal_btn("XML Dosya Sil", min_h=22)
        self.btn_kapat = zirve_metal_btn("Kapat (Esc)", text_color="#8B0000", min_h=22)

        row1 = [self.btn_kaydet, self.btn_kod_tablo, self.btn_hazirla, self.btn_kontrol, self.btn_xml, self.btn_yazdir]
        for c, b in enumerate(row1):
            top_grid.addWidget(b, 0, c)
            top_grid.setColumnStretch(c, 1)
        top_grid.addWidget(self.btn_sil, 1, 0)
        top_grid.addWidget(self.btn_kopyala, 1, 1)
        w_mp = QtWidgets.QHBoxLayout()
        w_mp.setSpacing(3)
        w_mp.addWidget(self.btn_muavin, 1)
        w_mp.addWidget(self.btn_pos, 1)
        top_grid.addLayout(w_mp, 1, 2)
        top_grid.addWidget(self.btn_mizan, 1, 3)
        top_grid.addWidget(self.btn_xml_sil, 1, 4)
        top_grid.addWidget(self.btn_kapat, 1, 5)
        root.addLayout(top_grid)

        # ── 2. Dönem, Hazırlanmış Dönemler ve Firma Şeridi (frame_06.png) ──────
        info_bar = QtWidgets.QHBoxLayout()
        info_bar.setSpacing(6)

        lbl_hd = QtWidgets.QLabel("Hazırlanmış KDV\nBey.Dönemleri")
        lbl_hd.setStyleSheet("font-weight: bold; font-size: 11px; color: #111827;")
        info_bar.addWidget(lbl_hd)

        self.lst_hazir_donemler = QtWidgets.QListWidget()
        self.lst_hazir_donemler.setFixedSize(150, 56)
        self.lst_hazir_donemler.setStyleSheet("QListWidget { background: #FFFFFF; border: 1px solid #8E8E8E; font-size: 10px; } QListWidget::item:selected { background: #0078D7; color: #FFFFFF; }")
        self.lst_hazir_donemler.itemClicked.connect(self._on_hazir_donem_clicked)
        info_bar.addWidget(self.lst_hazir_donemler)

        mid_col = QtWidgets.QVBoxLayout()
        mid_col.setSpacing(2)
        top_t_row = QtWidgets.QHBoxLayout()
        top_t_row.addStretch(1)
        b_tev_gec = zirve_metal_btn("Tevkifat Kısmına Geç", min_h=20)
        b_tev_gec.setFixedWidth(165)
        b_tev_gec.clicked.connect(lambda: self.tabs.setCurrentIndex(1))
        top_t_row.addWidget(b_tev_gec)
        top_t_row.addStretch(1)
        mid_col.addLayout(top_t_row)

        f_row = QtWidgets.QHBoxLayout()
        f_row.setSpacing(8)
        ay_v = QtWidgets.QVBoxLayout()
        ay_v.setSpacing(1)
        ay_v.addWidget(zirve_field_label("KDV Ayı / Ayları (F3)", "black"))
        self.cmb_ay = QtWidgets.QComboBox()
        for idx, ay in enumerate(self._AYLAR, 1):
            self.cmb_ay.addItem(ay, idx)
        cur_m = max(1, min(12, QtCore.QDate.currentDate().month()))
        self.cmb_ay.setCurrentIndex(cur_m - 1)
        self.cmb_ay.setFixedWidth(170)
        self.cmb_ay.setStyleSheet("color: #000080; font-weight: bold;")
        self.cmb_ay.currentIndexChanged.connect(lambda: self._load_saved_or_prepare())
        ay_v.addWidget(self.cmb_ay)
        f_row.addLayout(ay_v)

        ft_v = QtWidgets.QVBoxLayout()
        ft_v.setSpacing(1)
        ft_v.addWidget(zirve_field_label("Firma Tanıtıcı Adı (F8)", "black"))
        self.cmb_firma_tanitici = QtWidgets.QComboBox()
        firmalar = self.repo.list_firmalar() if hasattr(self.repo, "list_firmalar") else []
        for f_r in firmalar:
            self.cmb_firma_tanitici.addItem(str(f_r.get("kisa_kod") or f_r.get("unvan") or ""), f_r.get("id"))
        if self.cmb_firma_tanitici.count() == 0:
            self.cmb_firma_tanitici.addItem(str(self._firma.get("kisa_kod") or self._firma.get("unvan") or ""), self.firma_id)
        else:
            idx_f = self.cmb_firma_tanitici.findData(self.firma_id)
            if idx_f >= 0:
                self.cmb_firma_tanitici.setCurrentIndex(idx_f)
        self.cmb_firma_tanitici.setStyleSheet("color: #000080; font-weight: bold;")
        ft_v.addWidget(self.cmb_firma_tanitici)
        f_row.addLayout(ft_v, 1)

        self.ed_firma_tanitici = QtWidgets.QLineEdit(
            f"{self._firma.get('kisa_kod', '')} - {self._firma.get('unvan', '')}".strip(" -")
        )
        self.ed_firma_tanitici.hide()
        mid_col.addLayout(f_row)
        info_bar.addLayout(mid_col, 1)

        # Sağ küçük butonlar: !!! SON Kontrol !!!, SMS, PDF Bey., PDF Tah.
        r_btns = QtWidgets.QHBoxLayout()
        r_btns.setSpacing(3)
        b_son = zirve_metal_btn("!!! SON Kontrol !!!", text_color="#8B0000", min_h=22)
        b_son.clicked.connect(lambda: self.tabs.setCurrentIndex(6))
        b_sms = zirve_metal_btn("SMS", min_h=22)
        b_sms.setFixedWidth(54)
        b_pdf_b = zirve_metal_btn("PDF Bey.", min_h=22)
        b_pdf_b.setFixedWidth(78)
        b_pdf_b.clicked.connect(self._print_beyanname)
        b_pdf_t = zirve_metal_btn("PDF Tah.", min_h=22)
        b_pdf_t.setFixedWidth(78)
        for rb in (b_son, b_sms, b_pdf_b, b_pdf_t):
            r_btns.addWidget(rb)
        info_bar.addLayout(r_btns)
        root.addLayout(info_bar)

        # ── 3. Açılır Üst KDV Kontrol Paneli (frame_08.png) ─────────────────────
        self.w_kdv_kontrol_panel = QtWidgets.QFrame()
        self.w_kdv_kontrol_panel.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.w_kdv_kontrol_panel.setStyleSheet("QFrame { background: #E5E7EB; border: 1px solid #8E8E8E; }")
        self.w_kdv_kontrol_panel.setVisible(False)
        kdv_p_h = QtWidgets.QHBoxLayout(self.w_kdv_kontrol_panel)
        kdv_p_h.setContentsMargins(6, 4, 6, 4)
        kdv_p_h.setSpacing(8)

        # Sol: Mizan (Ana) Hesap Kodları
        kp_l = QtWidgets.QVBoxLayout()
        kp_l.setSpacing(3)
        kp_lh = QtWidgets.QHBoxLayout()
        kp_lh.addWidget(QtWidgets.QLabel("<b>Mizan (Ana) Hesap Kodları :</b>"))
        self.ed_kdv_mizan_kodlar = QtWidgets.QLineEdit("'600','601','390','391','392','190','191','192'")
        kp_lh.addWidget(self.ed_kdv_mizan_kodlar, 1)
        b_kp_yen = zirve_metal_btn("Yenile (F6)", min_h=20)
        b_kp_yen.clicked.connect(self._refresh_kdv_kontrol_panel)
        b_kp_kap = zirve_metal_btn("Kapat (Esc)", text_color="#8B0000", min_h=20)
        b_kp_kap.clicked.connect(lambda: self.w_kdv_kontrol_panel.setVisible(False))
        kp_lh.addWidget(b_kp_yen)
        kp_lh.addWidget(b_kp_kap)
        kp_l.addLayout(kp_lh)

        self.tbl_kdv_mizan = QtWidgets.QTableWidget(0, 7)
        self.tbl_kdv_mizan.setHorizontalHeaderLabels([
            "Hesap Kodu", "Hesap Adı", "Detay", "Borçlu", "Alacaklı", "Borç Bakiye", "Alacak Bakiye"
        ])
        self.tbl_kdv_mizan.setStyleSheet(ZIRVE_BLUE_GRID_CSS)
        self.tbl_kdv_mizan.setAlternatingRowColors(True)
        self.tbl_kdv_mizan.verticalHeader().setVisible(False)
        self.tbl_kdv_mizan.verticalHeader().setDefaultSectionSize(19)
        self.tbl_kdv_mizan.horizontalHeader().setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
        self.tbl_kdv_mizan.setFixedHeight(145)
        kp_l.addWidget(self.tbl_kdv_mizan)
        kdv_p_h.addLayout(kp_l, 3)

        # Sağ: Dönem KDV lerine ait Kayıtlar
        kp_r = QtWidgets.QVBoxLayout()
        kp_r.setSpacing(3)
        lbl_dk = QtWidgets.QLabel("<b>Dönem KDV lerine ait Kayıtlar</b>")
        lbl_dk.setAlignment(QtCore.Qt.AlignCenter)
        kp_r.addWidget(lbl_dk)
        self.tbl_donem_kdv = QtWidgets.QTableWidget(0, 3)
        self.tbl_donem_kdv.setHorizontalHeaderLabels(["KDV Dönemleri", "Devreden KDV", "Ödenen KDV"])
        self.tbl_donem_kdv.setStyleSheet(ZIRVE_BLUE_GRID_CSS)
        self.tbl_donem_kdv.setAlternatingRowColors(True)
        self.tbl_donem_kdv.verticalHeader().setVisible(False)
        self.tbl_donem_kdv.verticalHeader().setDefaultSectionSize(19)
        self.tbl_donem_kdv.horizontalHeader().setSectionResizeMode(QtWidgets.QHeaderView.Stretch)
        self.tbl_donem_kdv.setFixedHeight(145)
        kp_r.addWidget(self.tbl_donem_kdv)
        kdv_p_h.addLayout(kp_r, 2)
        root.addWidget(self.w_kdv_kontrol_panel)

        # ── 4. 9 Sekmeli KDV-1 Yapısı ───────────────────────────────────────────
        self.tabs = QtWidgets.QTabWidget()
        self.tabs.setUsesScrollButtons(False)

        # 1. Genel Bilgiler F10 (frame_09.png)
        t_genel = QtWidgets.QWidget()
        gl_v = QtWidgets.QVBoxLayout(t_genel)
        gl_v.setContentsMargins(18, 12, 18, 12)
        gl_v.setSpacing(10)

        gb_hdr = QtWidgets.QHBoxLayout()
        gb_hdr.addStretch(1)
        gb_title_v = QtWidgets.QVBoxLayout()
        lbl_g_t1 = QtWidgets.QLabel("KATMA DEĞER VERGİSİ BEYANNAMESİ - 1")
        lbl_g_t1.setStyleSheet("color: #1E3A8A; font-weight: bold; font-size: 16px;")
        lbl_g_t1.setAlignment(QtCore.Qt.AlignCenter)
        lbl_g_t2 = QtWidgets.QLabel("(Gerçek Usulde Vergilendirilen Mükellefler İçin)")
        lbl_g_t2.setStyleSheet("color: #1E3A8A; font-weight: bold; font-size: 11.5px;")
        lbl_g_t2.setAlignment(QtCore.Qt.AlignCenter)
        gb_title_v.addWidget(lbl_g_t1)
        gb_title_v.addWidget(lbl_g_t2)
        gb_hdr.addLayout(gb_title_v)
        gb_hdr.addStretch(1)
        lbl_1015 = QtWidgets.QLabel("1015A")
        lbl_1015.setStyleSheet("color: #1E3A8A; font-weight: bold; font-size: 15px;")
        gb_hdr.addWidget(lbl_1015)
        gl_v.addLayout(gb_hdr)

        blue_grp_css = "QGroupBox { border: 2px solid #2563EB; margin-top: 8px; padding: 8px; font-weight: bold; } QGroupBox::title { color: #111827; }"
        grp_idari = QtWidgets.QGroupBox("İdari Bilgiler")
        grp_idari.setStyleSheet(blue_grp_css)
        grp_idari.setFixedWidth(260)
        id_l = QtWidgets.QFormLayout(grp_idari)
        self.ed_yil = QtWidgets.QLineEdit(str(QtCore.QDate.currentDate().year()))
        self.ed_vd = QtWidgets.QLineEdit(str(self._firma.get("vergi_dairesi", "") or "006261"))
        id_l.addRow("YILI", self.ed_yil)
        id_l.addRow("V.D. KODU", self.ed_vd)
        gl_v.addWidget(grp_idari)

        grp_muk = QtWidgets.QGroupBox("Mükellefin")
        grp_muk.setStyleSheet(blue_grp_css)
        grp_muk.setMaximumWidth(660)
        mk_l = QtWidgets.QGridLayout(grp_muk)
        mk_l.setSpacing(6)
        self.ed_vkn = QtWidgets.QLineEdit(str(self._firma.get("vergi_no", "") or ""))
        self.ed_unvan = QtWidgets.QLineEdit(str(self._firma.get("unvan", "")))
        self.ed_unvan_devam = QtWidgets.QLineEdit("ANONİM / LİMİTED ŞİRKETİ")
        self.ed_tic_sicil = QtWidgets.QLineEdit("01123456")
        self.ed_eposta = QtWidgets.QLineEdit("info@zirvepardus.local")
        self.ed_tel_alan = QtWidgets.QLineEdit("312")
        self.ed_tel_alan.setFixedWidth(60)
        self.ed_tel_no = QtWidgets.QLineEdit("4440000")

        mk_l.addWidget(QtWidgets.QLabel("Vergi Kimlik Numarası\n(T.C. Kimlik No)"), 0, 0)
        mk_l.addWidget(self.ed_vkn, 0, 1)
        mk_l.addWidget(QtWidgets.QLabel("Soyadı (Unvanı)"), 1, 0)
        mk_l.addWidget(self.ed_unvan, 1, 1, 1, 2)
        mk_l.addWidget(QtWidgets.QLabel("Adı (Unvanın Devamı)"), 2, 0)
        mk_l.addWidget(self.ed_unvan_devam, 2, 1, 1, 2)
        mk_l.addWidget(QtWidgets.QLabel("Ticaret Sicil No"), 3, 0)
        mk_l.addWidget(self.ed_tic_sicil, 3, 1)
        mk_l.addWidget(QtWidgets.QLabel("E - Posta Adresi"), 4, 0)
        mk_l.addWidget(self.ed_eposta, 4, 1, 1, 2)
        mk_l.addWidget(QtWidgets.QLabel("İrtibat Telefon No"), 5, 0)
        tel_h = QtWidgets.QHBoxLayout()
        tel_h.addWidget(self.ed_tel_alan)
        tel_h.addWidget(self.ed_tel_no, 1)
        mk_l.addLayout(tel_h, 5, 1)
        gl_v.addWidget(grp_muk)

        chk_bos_bey = QtWidgets.QCheckBox("Beyannamede beyan edilecek bilgim bulunmamaktadır.")
        chk_bos_bey.setStyleSheet("color: #8B0000; font-size: 11px;")
        gl_v.addWidget(chk_bos_bey)
        gl_v.addStretch(1)
        self.tabs.addTab(t_genel, "Genel Bilgiler F10")

        # 2. Tamamı F10 (QScrollArea içinde frame_06.png + frame_08.png)
        tam_scroll = QtWidgets.QScrollArea()
        tam_scroll.setWidgetResizable(True)
        tam_scroll.setFrameShape(QtWidgets.QFrame.NoFrame)
        t_tam = QtWidgets.QWidget()
        tl = QtWidgets.QVBoxLayout(t_tam)
        tl.setContentsMargins(6, 4, 6, 8)
        tl.setSpacing(6)

        vkn_str = str(self._firma.get("vergi_no") or "")
        lbl_firma_bant = QtWidgets.QLabel(
            f"Firma : {self._firma.get('kisa_kod', '')}   --   Vergi No : {vkn_str}   --   T.C. Kimlik No : {vkn_str}"
        )
        lbl_firma_bant.setAlignment(QtCore.Qt.AlignCenter)
        lbl_firma_bant.setStyleSheet("background: #D8EAD2; color: #8B0000; font-weight: bold; padding: 2px; border: 1px solid #9CA3AF;")
        tl.addWidget(lbl_firma_bant)

        # TABLO - 1 TEVKİFAT UYGULANMAYAN İŞLEMLER + Sağ Not
        t1_wrap = QtWidgets.QHBoxLayout()
        t1_wrap.setSpacing(12)
        t1_box = QtWidgets.QWidget()
        t1g = QtWidgets.QGridLayout(t1_box)
        t1g.setContentsMargins(10, 4, 10, 4)
        t1g.setHorizontalSpacing(10)
        t1g.setVerticalSpacing(4)
        lbl_t1_hdr = QtWidgets.QLabel("TABLO - 1   TEVKİFAT UYGULANMAYAN İŞLEMLER")
        lbl_t1_hdr.setStyleSheet("font-weight: bold; color: #111827; border-bottom: 1px solid #9CA3AF;")
        t1g.addWidget(lbl_t1_hdr, 0, 0, 1, 5)
        t1g.addWidget(QtWidgets.QLabel("MATRAH"), 1, 1)
        t1g.addWidget(QtWidgets.QLabel("KDV ORANI (%)"), 1, 2)
        t1g.addWidget(QtWidgets.QLabel("VERGİ"), 1, 4)

        self.spn_matrah_1 = QtWidgets.QDoubleSpinBox()
        self.spn_matrah_10 = QtWidgets.QDoubleSpinBox()
        self.spn_matrah_20 = QtWidgets.QDoubleSpinBox()
        self.spn_vergi_1 = QtWidgets.QDoubleSpinBox()
        self.spn_vergi_10 = QtWidgets.QDoubleSpinBox()
        self.spn_vergi_20 = QtWidgets.QDoubleSpinBox()
        for spn in (
            self.spn_matrah_1,
            self.spn_matrah_10,
            self.spn_matrah_20,
            self.spn_vergi_1,
            self.spn_vergi_10,
            self.spn_vergi_20,
        ):
            spn.setRange(0.0, 999_999_999.0)
            spn.setDecimals(2)
            spn.setGroupSeparatorShown(True)
            spn.setButtonSymbols(QtWidgets.QAbstractSpinBox.NoButtons)
            spn.setAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
            spn.setFixedWidth(180)
            spn.valueChanged.connect(self._recalc_totals)

        t1_rows = [
            ("6", self.spn_matrah_1, "1", "7", self.spn_vergi_1),
            ("8.1", self.spn_matrah_10, "10", "9.1", self.spn_vergi_10),
            ("10.1", self.spn_matrah_20, "20", "11.1", self.spn_vergi_20),
        ]
        for r_i, (kod_m, s_mat, oran_t, kod_v, s_ver) in enumerate(t1_rows, 2):
            t1g.addWidget(QtWidgets.QLabel(kod_m), r_i, 0)
            t1g.addWidget(s_mat, r_i, 1)
            lbl_o = QtWidgets.QLabel(oran_t)
            lbl_o.setAlignment(QtCore.Qt.AlignCenter)
            t1g.addWidget(lbl_o, r_i, 2)
            t1g.addWidget(QtWidgets.QLabel(kod_v), r_i, 3)
            t1g.addWidget(s_ver, r_i, 4)
        t1_wrap.addWidget(t1_box, 4)

        lbl_not1 = QtWidgets.QLabel(
            "<b>Not :</b><br/>F1 veya çift mouse tık Genel Muhasebe kod tablosu hazırlama ekranına geçer (1. Sınıf firmalar için)"
        )
        lbl_not1.setWordWrap(True)
        lbl_not1.setStyleSheet("color: #8B0000; font-size: 10.5px;")
        lbl_not1.setFixedWidth(185)
        t1_wrap.addWidget(lbl_not1, 1, QtCore.Qt.AlignTop)
        tl.addLayout(t1_wrap)

        # TABLO - 2 KISMİ TEVKİFAT UYGULANAN İŞLEMLER + Sağ Not
        t2_wrap = QtWidgets.QHBoxLayout()
        t2_wrap.setSpacing(12)
        t2_v = QtWidgets.QVBoxLayout()
        lbl_t2_hdr = QtWidgets.QLabel("TABLO - 2   KISMİ TEVKİFAT UYGULANAN İŞLEMLER")
        lbl_t2_hdr.setStyleSheet("font-weight: bold; color: #111827; border-bottom: 1px solid #9CA3AF;")
        t2_v.addWidget(lbl_t2_hdr)

        self.tbl_tablo2 = QtWidgets.QTableWidget(0, 5)
        self.tbl_tablo2.setHorizontalHeaderLabels(["İşlem Türü", "Matrah", "Kdv Oranı", "Tevkifat Oranı", "Vergi"])
        self.tbl_tablo2.setStyleSheet(ZIRVE_BLUE_GRID_CSS)
        self.tbl_tablo2.verticalHeader().setVisible(False)
        self.tbl_tablo2.horizontalHeader().setSectionResizeMode(QtWidgets.QHeaderView.Stretch)
        self.tbl_tablo2.setMinimumHeight(110)
        t2_v.addWidget(self.tbl_tablo2)
        t2_wrap.addLayout(t2_v, 4)

        lbl_not2 = QtWidgets.QLabel(
            "<b>Not :</b><br/>Kısmi tevkifat uygulanan işlemler tablosunu otomatik doldurabilmek için, "
            "Kod Tablosu Hazırla (F5) penceresinde bulunan Kısmi Tevkifat Uygulanan İşlemler Kod Tablosunu kullanabilirsiniz."
        )
        lbl_not2.setWordWrap(True)
        lbl_not2.setStyleSheet("color: #8B0000; font-size: 10.5px;")
        lbl_not2.setFixedWidth(185)
        t2_wrap.addWidget(lbl_not2, 1, QtCore.Qt.AlignTop)
        tl.addLayout(t2_wrap)

        # 7440 SAYILI KANUN (6/2-a)
        lbl_7440 = QtWidgets.QLabel("7440 SAYILI KANUNUN (6/2-a) MADDESİ KAPSAMINDAKİ İŞLEMLER")
        lbl_7440.setStyleSheet("font-weight: bold; color: #111827; border-bottom: 1px solid #9CA3AF;")
        tl.addWidget(lbl_7440)
        g74 = QtWidgets.QGridLayout()
        g74.setHorizontalSpacing(10)
        g74.setVerticalSpacing(3)
        g74.addWidget(QtWidgets.QLabel("MATRAH"), 0, 0)
        g74.addWidget(QtWidgets.QLabel("KDV ORANI (%)"), 0, 1)
        g74.addWidget(QtWidgets.QLabel("VERGİ"), 0, 2)
        for ri, orn in enumerate(["1", "10", "20"], 1):
            ed_m = QtWidgets.QLineEdit()
            ed_m.setFixedWidth(180)
            lb_o = QtWidgets.QLabel(orn)
            lb_o.setAlignment(QtCore.Qt.AlignCenter)
            ed_v = QtWidgets.QLineEdit()
            ed_v.setFixedWidth(180)
            g74.addWidget(ed_m, ri, 0)
            g74.addWidget(lb_o, ri, 1)
            g74.addWidget(ed_v, ri, 2)
        g74.addWidget(QtWidgets.QLabel("Vergi Toplamı"), 4, 1)
        ed_vt = QtWidgets.QLineEdit()
        ed_vt.setFixedWidth(180)
        g74.addWidget(ed_vt, 4, 2)
        g74.setColumnStretch(3, 1)
        tl.addLayout(g74)

        # TABLO - 5 SONUÇ HESAPLARI (frame_08.png)
        lbl_t5 = QtWidgets.QLabel("TABLO - 5   SONUÇ HESAPLARI")
        lbl_t5.setStyleSheet("font-weight: bold; color: #111827; border-bottom: 1px solid #9CA3AF;")
        tl.addWidget(lbl_t5)
        g5 = QtWidgets.QGridLayout()
        g5.setHorizontalSpacing(8)
        g5.setVerticalSpacing(3)
        self.ed_t5_tecil = QtWidgets.QLineEdit("0,00")
        self.ed_t5_odenecek = QtWidgets.QLineEdit("0,00")
        self.ed_t5_7440 = QtWidgets.QLineEdit("")
        self.ed_t5_bu_donem_odenecek = QtWidgets.QLineEdit("0,00")
        self.ed_t5_iade = QtWidgets.QLineEdit("")
        self.ed_t5_devreden = QtWidgets.QLineEdit("0,00")
        for ed5 in (
            self.ed_t5_tecil,
            self.ed_t5_odenecek,
            self.ed_t5_7440,
            self.ed_t5_bu_donem_odenecek,
            self.ed_t5_iade,
            self.ed_t5_devreden,
        ):
            ed5.setReadOnly(True)
            ed5.setAlignment(QtCore.Qt.AlignRight)
            ed5.setFixedWidth(220)
        t5_rows = [
            ("Tecil Edilecek Katma Değer Vergisi", "38", self.ed_t5_tecil, False),
            ("Ödenmesi Gereken Katma Değer Vergisi", "", self.ed_t5_odenecek, True),
            ("7440 Sayılı Kanunun (6/2-a) Maddesi Kapsamındaki İşlemler Nedeniyle Hesaplanan KDV", "", self.ed_t5_7440, True),
            ("Bu Dönemde Ödenmesi Gereken Katma Değer Vergisi", "", self.ed_t5_bu_donem_odenecek, True),
            ("İade Edilmesi Gereken Katma Değer Vergisi", "40", self.ed_t5_iade, False),
            ("Sonraki Döneme Devreden Katma Değer Vergisi", "", self.ed_t5_devreden, False),
        ]
        for r5, (t_lbl, kod_no, w_ed, is_b) in enumerate(t5_rows):
            lb = QtWidgets.QLabel(f"<b>{t_lbl}</b>" if is_b else t_lbl)
            g5.addWidget(lb, r5, 0)
            g5.addWidget(QtWidgets.QLabel(kod_no), r5, 1)
            g5.addWidget(w_ed, r5, 2)
        g5.setColumnStretch(0, 1)
        tl.addLayout(g5)

        # TABLO - 6 DİĞER BİLGİLER (frame_08.png)
        lbl_t6 = QtWidgets.QLabel("TABLO - 6   DİĞER BİLGİLER")
        lbl_t6.setStyleSheet("font-weight: bold; color: #111827; border-bottom: 1px solid #9CA3AF;")
        tl.addWidget(lbl_t6)
        g6 = QtWidgets.QGridLayout()
        g6.setHorizontalSpacing(8)
        g6.setVerticalSpacing(3)
        self.ed_t6_ozel_matrah = QtWidgets.QLineEdit("")
        self.ed_t6_aylik_teslim = QtWidgets.QLineEdit("0,00")
        self.ed_t6_kumulatif_teslim = QtWidgets.QLineEdit("0,00")
        self.ed_pos_kredi_karti = QtWidgets.QLineEdit("0,00")
        for ed6 in (
            self.ed_t6_ozel_matrah,
            self.ed_t6_aylik_teslim,
            self.ed_t6_kumulatif_teslim,
            self.ed_pos_kredi_karti,
        ):
            ed6.setAlignment(QtCore.Qt.AlignRight)
            ed6.setFixedWidth(220)
        t6_rows = [
            ("Özel Matrah Şekline Tabi İşlemlerde Matraha Dahil Olmayan Bedel", "42", self.ed_t6_ozel_matrah),
            ("Teslim ve Hizmetlerin Karşılığını Teşkil Eden Bedel (aylık)", "", self.ed_t6_aylik_teslim),
            ("Teslim ve Hizmetlerin Karşılığını Teşkil Eden Bedel (Kümülatif)", "44", self.ed_t6_kumulatif_teslim),
            ("Kredi Kartı İle Tahsil Edilen Teslim ve Hizmetlerin KDV Dahil Karşılığını Teşkil Eden Bedel", "45", self.ed_pos_kredi_karti),
        ]
        for r6, (t_lbl, kod_no, w_ed) in enumerate(t6_rows):
            g6.addWidget(QtWidgets.QLabel(t_lbl), r6, 0)
            g6.addWidget(QtWidgets.QLabel(kod_no), r6, 1)
            g6.addWidget(w_ed, r6, 2)
        g6.setColumnStretch(0, 1)
        tl.addLayout(g6)

        tam_scroll.setWidget(t_tam)
        self.tabs.addTab(tam_scroll, "Tamamı F10")

        # 3. Matrah F10 (tbl_tablo1 uyumluluk için burada)
        t_matrah = QtWidgets.QWidget()
        ml = QtWidgets.QVBoxLayout(t_matrah)
        ml.addWidget(QtWidgets.QLabel("TABLO - 1 Matrah ve Vergi Dağılımı Özeti"))
        self.tbl_tablo1 = QtWidgets.QTableWidget(0, 4)
        self.tbl_tablo1.setHorizontalHeaderLabels(["İşlem Türü", "Matrah", "KDV Oranı (%)", "Vergi"])
        self.tbl_tablo1.setStyleSheet(ZIRVE_BLUE_GRID_CSS)
        self.tbl_tablo1.verticalHeader().setVisible(False)
        self.tbl_tablo1.horizontalHeader().setSectionResizeMode(0, QtWidgets.QHeaderView.Stretch)
        ml.addWidget(self.tbl_tablo1, 1)
        self.tabs.addTab(t_matrah, "Matrah F10")

        # 4. İndirimler F10
        t_ind = QtWidgets.QWidget()
        il = QtWidgets.QFormLayout(t_ind)
        il.setContentsMargins(14, 14, 14, 14)
        il.setSpacing(8)
        self.spn_onceki_devreden = QtWidgets.QDoubleSpinBox()
        self.spn_bu_donem_ind = QtWidgets.QDoubleSpinBox()
        self.spn_ind_toplam = QtWidgets.QDoubleSpinBox()
        for spn in (self.spn_onceki_devreden, self.spn_bu_donem_ind, self.spn_ind_toplam):
            spn.setRange(0.0, 999_999_999.0)
            spn.setDecimals(2)
            spn.setGroupSeparatorShown(True)
        self.spn_ind_toplam.setReadOnly(True)
        self.spn_onceki_devreden.valueChanged.connect(self._recalc_totals)
        self.spn_bu_donem_ind.valueChanged.connect(self._recalc_totals)
        il.addRow("101 - Önceki Dönemden Devreden İnd. KDV:", self.spn_onceki_devreden)
        il.addRow("102 - Bu Döneme Ait İndirilecek KDV:", self.spn_bu_donem_ind)
        il.addRow("İndirimler Toplamı:", self.spn_ind_toplam)
        self.tabs.addTab(t_ind, "İndirimler F10")

        # 5. İhraç Kaydıyla Teslimler F10
        t_ihrac = QtWidgets.QWidget()
        ihl = QtWidgets.QVBoxLayout(t_ihrac)
        self.tbl_ihrac = QtWidgets.QTableWidget(0, 4)
        self.tbl_ihrac.setHorizontalHeaderLabels(["İstisna Kodu", "Teslim Tutarı", "KDV Oranı", "Tecil Edilebilir KDV"])
        self.tbl_ihrac.setStyleSheet(ZIRVE_SILVER_GRID_CSS)
        self.tbl_ihrac.verticalHeader().setVisible(False)
        ihl.addWidget(self.tbl_ihrac)
        self.tabs.addTab(t_ihrac, "İhraç Kaydıyla Teslimler F10")

        # 6. İstisnalar-Diğer İade Hakkı Doğuran İşl. F10
        t_ist = QtWidgets.QWidget()
        isl = QtWidgets.QVBoxLayout(t_ist)
        self.tbl_istisna = QtWidgets.QTableWidget(0, 3)
        self.tbl_istisna.setHorizontalHeaderLabels(["İstisna Türü", "Teslim / Hizmet Tutarı", "Yüklenilen KDV"])
        self.tbl_istisna.setStyleSheet(ZIRVE_SILVER_GRID_CSS)
        self.tbl_istisna.verticalHeader().setVisible(False)
        isl.addWidget(self.tbl_istisna)
        self.tabs.addTab(t_ist, "İstisnalar-Diğer İade Hakkı Doğuran İşl. F10")

        # 7. Sonuç Hesapları F10
        t_sonuc = QtWidgets.QWidget()
        sl = QtWidgets.QFormLayout(t_sonuc)
        sl.setContentsMargins(14, 14, 14, 14)
        sl.setSpacing(8)
        self.lbl_hesaplanan_kdv = QtWidgets.QLabel("0,00 TL")
        self.lbl_indirilecek_kdv = QtWidgets.QLabel("0,00 TL")
        self.lbl_odenecek_kdv = QtWidgets.QLabel("0,00 TL")
        self.lbl_sonraki_devreden = QtWidgets.QLabel("0,00 TL")
        for lbl in (self.lbl_hesaplanan_kdv, self.lbl_indirilecek_kdv, self.lbl_odenecek_kdv, self.lbl_sonraki_devreden):
            lbl.setStyleSheet("font-weight: bold; font-size: 12px; color: #0F172A;")
        self.lbl_odenecek_kdv.setStyleSheet("font-weight: bold; font-size: 12px; color: #8B0000;")
        sl.addRow("Toplam Hesaplanan KDV:", self.lbl_hesaplanan_kdv)
        sl.addRow("Toplam İndirilecek KDV:", self.lbl_indirilecek_kdv)
        sl.addRow("Ödenmesi Gereken KDV:", self.lbl_odenecek_kdv)
        sl.addRow("Sonraki Döneme Devreden KDV:", self.lbl_sonraki_devreden)
        self.tabs.addTab(t_sonuc, "Sonuç Hesapları F10")

        # 8. Düzenleme Bilgileri F10 (frame_10.png)
        t_duz = QtWidgets.QWidget()
        dl_v = QtWidgets.QVBoxLayout(t_duz)
        dl_v.setContentsMargins(18, 10, 18, 10)
        dl_v.setSpacing(10)

        grp_sifat = QtWidgets.QGroupBox("Beyannamenin Hangi Sıfatla Verildiği")
        grp_sifat.setStyleSheet(blue_grp_css)
        grp_sifat.setMaximumWidth(660)
        sf_g = QtWidgets.QGridLayout(grp_sifat)
        sf_g.setSpacing(5)
        chk_m1 = QtWidgets.QCheckBox("Mükellef")
        chk_m1.setChecked(True)
        chk_m2 = QtWidgets.QCheckBox("Mirasçı")
        chk_m3 = QtWidgets.QCheckBox("Kanuni Temsilci")
        sf_h = QtWidgets.QHBoxLayout()
        sf_h.addWidget(chk_m1)
        sf_h.addWidget(chk_m2)
        sf_h.addWidget(chk_m3)
        sf_h.addStretch(1)
        sf_g.addLayout(sf_h, 0, 0, 1, 3)
        sf_g.addWidget(QtWidgets.QLabel("Soyadı (Unvanı)"), 1, 0)
        sf_g.addWidget(QtWidgets.QLineEdit(str(self._firma.get("unvan", ""))), 1, 1, 1, 2)
        sf_g.addWidget(QtWidgets.QLabel("Ticaret Sicil No"), 2, 0)
        sf_g.addWidget(QtWidgets.QLineEdit("01123456"), 2, 1)
        sf_g.addWidget(QtWidgets.QLabel("E-Posta Adresi"), 3, 0)
        sf_g.addWidget(QtWidgets.QLineEdit("info@zirvepardus.local"), 3, 1, 1, 2)
        dl_v.addWidget(grp_sifat)

        grp_duz = QtWidgets.QGroupBox("Beyannameyi Düzenleyen")
        grp_duz.setMaximumWidth(660)
        dz_l = QtWidgets.QFormLayout(grp_duz)
        self.ed_smmm_ad = QtWidgets.QLineEdit("SMMM / YETKİLİ")
        self.ed_smmm_oda = QtWidgets.QLineEdit("")
        dz_l.addRow("Soyadı (Unvanı):", self.ed_smmm_ad)
        dz_l.addRow("Oda Sicil No:", self.ed_smmm_oda)
        dl_v.addWidget(grp_duz)
        dl_v.addStretch(1)
        self.tabs.addTab(t_duz, "Düzenleme Bilgileri F10")

        # 9. Ekler F10
        t_ek = QtWidgets.QWidget()
        ekl = QtWidgets.QVBoxLayout(t_ek)
        self.txt_ek_not = QtWidgets.QPlainTextEdit("İndirilecek KDV Listesi ve Yüklenilen KDV Ekleri")
        ekl.addWidget(self.txt_ek_not)
        self.tabs.addTab(t_ek, "Ekler F10")

        self.tabs.setCurrentIndex(1)
        root.addWidget(self.tabs, 1)

        # Bağlantılar ve kısayollar
        self.btn_kaydet.clicked.connect(lambda: self.save_beyanname(show_msg=True))
        self.btn_kod_tablo.clicked.connect(lambda: ZirveKdvKodTablosuDialog(self.repo, self.firma_id, parent=self).exec_())
        self.btn_hazirla.clicked.connect(lambda: self.prepare_beyanname(show_msg=True))
        self.btn_kontrol.clicked.connect(self._toggle_kdv_kontrol_panel)
        self.btn_pos.clicked.connect(self._pos_kontrol)
        self.btn_xml.clicked.connect(self._export_xml_dialog)
        self.btn_yazdir.clicked.connect(self._print_beyanname)
        self.btn_sil.clicked.connect(self._clear_beyanname)
        self.btn_mizan.clicked.connect(self._open_mizan)
        self.btn_muavin.clicked.connect(self._open_mizan)
        self.btn_kapat.clicked.connect(self.reject)

        QtWidgets.QShortcut(QtGui.QKeySequence("F2"), self, activated=lambda: self.save_beyanname(show_msg=True))
        QtWidgets.QShortcut(QtGui.QKeySequence("F5"), self, activated=lambda: ZirveKdvKodTablosuDialog(self.repo, self.firma_id, parent=self).exec_())
        QtWidgets.QShortcut(QtGui.QKeySequence("F6"), self, activated=self._toggle_kdv_kontrol_panel)
        QtWidgets.QShortcut(QtGui.QKeySequence("F9"), self, activated=lambda: self.prepare_beyanname(show_msg=True))
        QtWidgets.QShortcut(QtGui.QKeySequence("F10"), self, activated=lambda: self.tabs.setCurrentIndex((self.tabs.currentIndex() + 1) % self.tabs.count()))
        QtWidgets.QShortcut(QtGui.QKeySequence("F11"), self, activated=self._export_xml_dialog)
        QtWidgets.QShortcut(QtGui.QKeySequence("Escape"), self, activated=self.reject)

        self._refresh_hazir_donemler()
        self._load_saved_or_prepare()

    def _refresh_hazir_donemler(self) -> None:
        if not hasattr(self, "lst_hazir_donemler"):
            return
        self.lst_hazir_donemler.clear()
        for ay_i, ay_ad in reversed(list(enumerate(self._AYLAR, 1))):
            if _load_kv_json(self.repo, f"zirve_kdv_beyan_{self.firma_id}_{ay_i:02d}", None):
                it = QtWidgets.QListWidgetItem(ay_ad)
                it.setData(QtCore.Qt.UserRole, ay_i)
                self.lst_hazir_donemler.addItem(it)

    def _on_hazir_donem_clicked(self, item: QtWidgets.QListWidgetItem) -> None:
        ay_i = item.data(QtCore.Qt.UserRole)
        if ay_i:
            idx = self.cmb_ay.findData(ay_i)
            if idx >= 0:
                self.cmb_ay.setCurrentIndex(idx)

    def _toggle_kdv_kontrol_panel(self) -> None:
        vis = not self.w_kdv_kontrol_panel.isVisible()
        self.w_kdv_kontrol_panel.setVisible(vis)
        if vis:
            self._refresh_kdv_kontrol_panel()

    def _refresh_kdv_kontrol_panel(self) -> None:
        try:
            mizan = self.repo.get_mizan(self.firma_id)
        except Exception:
            mizan = []
        kdv_kodlar = ("190", "191", "192", "390", "391", "392", "600", "601")
        filtreli = [r for r in mizan if str(r.get("hesap_kodu") or "").startswith(kdv_kodlar)]
        self.tbl_kdv_mizan.setRowCount(len(filtreli))
        for r_i, r in enumerate(filtreli):
            kod = str(r.get("hesap_kodu") or "")
            ad = str(r.get("hesap_adi") or "")
            det = "H" if len(kod) <= 3 else "E"
            b_t = float(r.get("borc") or 0.0)
            a_t = float(r.get("alacak") or 0.0)
            bb = max(0.0, b_t - a_t)
            ab = max(0.0, a_t - b_t)
            for c_i, val in enumerate([kod, ad, det, fmt_money(b_t), fmt_money(a_t), fmt_money(bb), fmt_money(ab)]):
                it = QtWidgets.QTableWidgetItem(val)
                if c_i >= 3:
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                self.tbl_kdv_mizan.setItem(r_i, c_i, it)

        donem_rows = []
        for ay_i, ay_ad in reversed(list(enumerate(self._AYLAR, 1))):
            d = _load_kv_json(self.repo, f"zirve_kdv_beyan_{self.firma_id}_{ay_i:02d}", None)
            if isinstance(d, dict):
                h_kdv = float(d.get("vergi_1") or 0.0) + float(d.get("vergi_10") or 0.0) + float(d.get("vergi_20") or 0.0)
                i_kdv = float(d.get("onceki_devreden") or 0.0) + float(d.get("bu_donem_ind") or 0.0)
                donem_rows.append((ay_ad.capitalize(), max(0.0, i_kdv - h_kdv), max(0.0, h_kdv - i_kdv)))
        self.tbl_donem_kdv.setRowCount(len(donem_rows))
        for r_i, (d_ad, dev, oden) in enumerate(donem_rows):
            self.tbl_donem_kdv.setItem(r_i, 0, QtWidgets.QTableWidgetItem(d_ad))
            for c_i, val in ((1, fmt_money(dev)), (2, fmt_money(oden))):
                it = QtWidgets.QTableWidgetItem(val)
                it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                self.tbl_donem_kdv.setItem(r_i, c_i, it)

    def _pos_kontrol(self) -> None:
        ay_no = int(self.cmb_ay.currentData() or 1)
        pos_top = 0.0
        for f in self.repo.list_faturalar(self.firma_id):
            tur = str(f.get("fatura_turu") or "").upper()
            odeme = str(f.get("odeme_turu") or "").upper()
            if "ALIS" not in tur and ("KART" in odeme or "POS" in odeme):
                pos_top += float(f.get("genel_toplam") or 0.0)
        self.ed_pos_kredi_karti.setText(fmt_money(pos_top))
        if QtWidgets.QApplication.platformName() != "offscreen":
            QtWidgets.QMessageBox.information(
                self,
                "POS Kontrol",
                f"{ay_no:02d}. dönem kredi kartlı satış tutarı güncellendi: {fmt_money(pos_top)} TL",
            )

    def _kv_key(self) -> str:
        ay_no = int(self.cmb_ay.currentData() or 1)
        return f"zirve_kdv_beyan_{self.firma_id}_{ay_no:02d}"

    def _recalc_totals(self) -> None:
        hesaplanan = (
            float(self.spn_vergi_1.value())
            + float(self.spn_vergi_10.value())
            + float(self.spn_vergi_20.value())
        )
        ind_top = float(self.spn_onceki_devreden.value()) + float(self.spn_bu_donem_ind.value())
        self.spn_ind_toplam.blockSignals(True)
        self.spn_ind_toplam.setValue(round(ind_top, 2))
        self.spn_ind_toplam.blockSignals(False)

        odenecek = max(0.0, hesaplanan - ind_top)
        devreden = max(0.0, ind_top - hesaplanan)
        self.lbl_hesaplanan_kdv.setText(f"{fmt_money(hesaplanan)} TL")
        self.lbl_indirilecek_kdv.setText(f"{fmt_money(ind_top)} TL")
        self.lbl_odenecek_kdv.setText(f"{fmt_money(odenecek)} TL")
        self.lbl_sonraki_devreden.setText(f"{fmt_money(devreden)} TL")

        matrah_top = float(self.spn_matrah_1.value()) + float(self.spn_matrah_10.value()) + float(self.spn_matrah_20.value())
        if hasattr(self, "ed_t5_odenecek"):
            self.ed_t5_odenecek.setText(fmt_money(odenecek))
            self.ed_t5_bu_donem_odenecek.setText(fmt_money(odenecek))
            self.ed_t5_devreden.setText(fmt_money(devreden))
        if hasattr(self, "ed_t6_aylik_teslim"):
            self.ed_t6_aylik_teslim.setText(fmt_money(matrah_top))
            self.ed_t6_kumulatif_teslim.setText(fmt_money(matrah_top))

        rows = [
            ("503 - %1 KDV'ye Tabi İşlemler", self.spn_matrah_1.value(), "1", self.spn_vergi_1.value()),
            ("504 - %10 KDV'ye Tabi İşlemler", self.spn_matrah_10.value(), "10", self.spn_vergi_10.value()),
            ("505 - %20 KDV'ye Tabi İşlemler", self.spn_matrah_20.value(), "20", self.spn_vergi_20.value()),
        ]
        self.tbl_tablo1.setRowCount(len(rows))
        for r_i, (tur, mat, orn, vrg) in enumerate(rows):
            self.tbl_tablo1.setItem(r_i, 0, QtWidgets.QTableWidgetItem(tur))
            it_m = QtWidgets.QTableWidgetItem(fmt_money(mat))
            it_m.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
            self.tbl_tablo1.setItem(r_i, 1, it_m)
            it_o = QtWidgets.QTableWidgetItem(orn)
            it_o.setTextAlignment(QtCore.Qt.AlignCenter)
            self.tbl_tablo1.setItem(r_i, 2, it_o)
            it_v = QtWidgets.QTableWidgetItem(fmt_money(vrg))
            it_v.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
            self.tbl_tablo1.setItem(r_i, 3, it_v)

    def _load_saved_or_prepare(self) -> None:
        saved = _load_kv_json(self.repo, self._kv_key(), None)
        if isinstance(saved, dict):
            self.spn_matrah_1.setValue(float(saved.get("matrah_1") or 0.0))
            self.spn_matrah_10.setValue(float(saved.get("matrah_10") or 0.0))
            self.spn_matrah_20.setValue(float(saved.get("matrah_20") or 0.0))
            self.spn_vergi_1.setValue(float(saved.get("vergi_1") or 0.0))
            self.spn_vergi_10.setValue(float(saved.get("vergi_10") or 0.0))
            self.spn_vergi_20.setValue(float(saved.get("vergi_20") or 0.0))
            self.spn_onceki_devreden.setValue(float(saved.get("onceki_devreden") or 0.0))
            self.spn_bu_donem_ind.setValue(float(saved.get("bu_donem_ind") or 0.0))
            self._recalc_totals()
        else:
            self.prepare_beyanname(show_msg=False)

    def prepare_beyanname(self, show_msg: bool = True) -> dict[str, float]:
        ay_no = int(self.cmb_ay.currentData() or 1)
        m1 = m10 = m20 = 0.0
        v1 = v10 = v20 = 0.0
        ind_kdv = 0.0

        def _in_month(tarih_str: str) -> bool:
            s = str(tarih_str or "").strip()
            if len(s) >= 7 and s[4] == "-":
                try:
                    return int(s[5:7]) == ay_no
                except ValueError:
                    return True
            if len(s) >= 5 and s[2] == ".":
                try:
                    return int(s[3:5]) == ay_no
                except ValueError:
                    return True
            return True

        for f in self.repo.list_faturalar(self.firma_id):
            if not _in_month(str(f.get("tarih") or "")):
                continue
            tur = str(f.get("fatura_turu") or "").upper()
            matrah = float(f.get("ara_toplam") or f.get("matrah") or 0.0)
            kdv = float(f.get("kdv_toplam") or 0.0)
            if "ALIS" in tur:
                ind_kdv += kdv
            else:
                oran = round((kdv / matrah) * 100.0) if matrah > 0 else 20
                if oran <= 2:
                    m1 += matrah
                    v1 += kdv
                elif oran <= 12:
                    m10 += matrah
                    v10 += kdv
                else:
                    m20 += matrah
                    v20 += kdv

        for g in self.repo.list_isletme_kayitlari(self.firma_id, "GELIR"):
            if not _in_month(str(g.get("kayit_tarihi") or "")):
                continue
            matrah = float(g.get("matrah_tutar") or 0.0)
            kdv = float(g.get("kdv_tutar") or 0.0)
            oran = float(g.get("kdv_orani") or 20.0)
            if oran <= 2:
                m1 += matrah
                v1 += kdv
            elif oran <= 12:
                m10 += matrah
                v10 += kdv
            else:
                m20 += matrah
                v20 += kdv

        for gd in self.repo.list_isletme_kayitlari(self.firma_id, "GIDER"):
            if not _in_month(str(gd.get("kayit_tarihi") or "")):
                continue
            ind_kdv += float(gd.get("kdv_tutar") or 0.0)

        self.spn_matrah_1.setValue(round(m1, 2))
        self.spn_matrah_10.setValue(round(m10, 2))
        self.spn_matrah_20.setValue(round(m20, 2))
        self.spn_vergi_1.setValue(round(v1, 2))
        self.spn_vergi_10.setValue(round(v10, 2))
        self.spn_vergi_20.setValue(round(v20, 2))
        self.spn_bu_donem_ind.setValue(round(ind_kdv, 2))
        self._recalc_totals()

        if show_msg and QtWidgets.QApplication.platformName() != "offscreen":
            QtWidgets.QMessageBox.information(
                self,
                "KDV Beyannamesi",
                f"{self.cmb_ay.currentText()} dönemi için fatura ve işletme kayıtlarından beyanname hazırlandı.",
            )
        return {
            "hesaplanan_kdv": round(v1 + v10 + v20, 2),
            "indirilecek_kdv": round(ind_kdv, 2),
        }

    def save_beyanname(self, show_msg: bool = True) -> dict[str, Any]:
        data = {
            "donem_ay": int(self.cmb_ay.currentData() or 1),
            "yil": self.ed_yil.text().strip(),
            "matrah_1": round(self.spn_matrah_1.value(), 2),
            "matrah_10": round(self.spn_matrah_10.value(), 2),
            "matrah_20": round(self.spn_matrah_20.value(), 2),
            "vergi_1": round(self.spn_vergi_1.value(), 2),
            "vergi_10": round(self.spn_vergi_10.value(), 2),
            "vergi_20": round(self.spn_vergi_20.value(), 2),
            "onceki_devreden": round(self.spn_onceki_devreden.value(), 2),
            "bu_donem_ind": round(self.spn_bu_donem_ind.value(), 2),
        }
        _save_kv_json(self.repo, self._kv_key(), data)
        self._refresh_hazir_donemler()
        if show_msg and QtWidgets.QApplication.platformName() != "offscreen":
            QtWidgets.QMessageBox.information(self, "Kaydedildi", f"{self.cmb_ay.currentText()} KDV-1 beyannamesi kaydedildi.")
        return data

    def build_xml_content(self) -> str:
        hesaplanan = round(self.spn_vergi_1.value() + self.spn_vergi_10.value() + self.spn_vergi_20.value(), 2)
        ind_top = round(self.spn_onceki_devreden.value() + self.spn_bu_donem_ind.value(), 2)
        odenecek = round(max(0.0, hesaplanan - ind_top), 2)
        devreden = round(max(0.0, ind_top - hesaplanan), 2)
        return (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<beyanname kodVer="KDV1_33">\n'
            "  <genel>\n"
            f"    <yil>{self.ed_yil.text().strip()}</yil>\n"
            f"    <ay>{int(self.cmb_ay.currentData() or 1):02d}</ay>\n"
            f"    <vkn>{self.ed_vkn.text().strip()}</vkn>\n"
            f"    <unvan>{self.ed_unvan.text().strip()}</unvan>\n"
            "  </genel>\n"
            "  <matrah>\n"
            f"    <oran1 matrah=\"{self.spn_matrah_1.value():.2f}\" vergi=\"{self.spn_vergi_1.value():.2f}\" />\n"
            f"    <oran10 matrah=\"{self.spn_matrah_10.value():.2f}\" vergi=\"{self.spn_vergi_10.value():.2f}\" />\n"
            f"    <oran20 matrah=\"{self.spn_matrah_20.value():.2f}\" vergi=\"{self.spn_vergi_20.value():.2f}\" />\n"
            "  </matrah>\n"
            "  <ozet>\n"
            f"    <hesaplananKdv>{hesaplanan:.2f}</hesaplananKdv>\n"
            f"    <indirilecekKdv>{ind_top:.2f}</indirilecekKdv>\n"
            f"    <odenecekKdv>{odenecek:.2f}</odenecekKdv>\n"
            f"    <devredenKdv>{devreden:.2f}</devredenKdv>\n"
            "  </ozet>\n"
            "</beyanname>\n"
        )

    def _export_xml_dialog(self) -> None:
        xml_txt = self.build_xml_content()
        path, _ = QtWidgets.QFileDialog.getSaveFileName(
            self,
            "KDV Beyannamesi XML Kaydet",
            f"KDV1_{self.ed_yil.text().strip()}_{int(self.cmb_ay.currentData() or 1):02d}.xml",
            "XML Dosyaları (*.xml)",
        )
        if path:
            from pathlib import Path

            Path(path).write_text(xml_txt, encoding="utf-8")
            QtWidgets.QMessageBox.information(self, "XML Oluşturuldu", f"KDV-1 XML dosyası oluşturuldu:\n{path}")

    def _print_beyanname(self) -> None:
        from zirvepardus.ui.widgets import HtmlReportDialog, build_report_html

        govde = (
            f"<h3>KDV-1 Beyanname Özeti ({self.cmb_ay.currentText()} {self.ed_yil.text().strip()})</h3>"
            f"<p><b>Toplam Hesaplanan KDV:</b> {self.lbl_hesaplanan_kdv.text()}<br>"
            f"<b>Toplam İndirilecek KDV:</b> {self.lbl_indirilecek_kdv.text()}<br>"
            f"<b>Ödenecek KDV:</b> {self.lbl_odenecek_kdv.text()}<br>"
            f"<b>Sonraki Döneme Devreden KDV:</b> {self.lbl_sonraki_devreden.text()}</p>"
        )
        html = build_report_html(self._firma, "KDV-1 BEYANNAMESİ", self.cmb_ay.currentText(), govde)
        HtmlReportDialog("KDV-1 Beyannamesi", html, "kdv1_beyan.pdf", parent=self).exec_()

    def _clear_beyanname(self) -> None:
        for spn in (
            self.spn_matrah_1,
            self.spn_matrah_10,
            self.spn_matrah_20,
            self.spn_vergi_1,
            self.spn_vergi_10,
            self.spn_vergi_20,
            self.spn_onceki_devreden,
            self.spn_bu_donem_ind,
        ):
            spn.setValue(0.0)
        self._recalc_totals()

    def _open_mizan(self) -> None:
        ZirveMizanDialog(self.repo, self.firma_id, parent=self).exec_()


class ZirveETebligatDialog(QtWidgets.QDialog):
    """Zirve e-Tebligat İşlemleri ekranı (FİRMA BİLGİLERİ/122033.png)."""

    def __init__(
        self,
        repo: Repository,
        firma_id: int,
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self._kv_key = f"zirve_etebligat_{self.firma_id}"
        firma = self.repo.get_firma(self.firma_id) or {}
        self._firma_kod = str(firma.get("kisa_kod") or firma.get("unvan") or "FİRMA")

        self.setWindowTitle(f"{self._firma_kod} e-Tebligat İşlemleri")
        self.resize(1080, 580)
        self.setModal(True)
        self.setStyleSheet(ZIRVE_FORM_DIALOG_QSS)

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(8)

        lbl_title = QtWidgets.QLabel(f"{self._firma_kod} e-Tebligat İşlemleri")
        lbl_title.setAlignment(QtCore.Qt.AlignCenter)
        lbl_title.setStyleSheet("font-size: 13px; font-weight: bold; color: #1E3A8A;")
        root.addWidget(lbl_title)

        top_bar = QtWidgets.QHBoxLayout()
        top_bar.setSpacing(8)
        self.cmb_kurum = QtWidgets.QComboBox()
        self.cmb_kurum.addItems(
            [
                "Gelir İdaresi Başkanlığı",
                "Sosyal Güvenlik Kurumu (SGK)",
                "Ticaret Bakanlığı",
                "UETS / Adalet Bakanlığı",
                "Tümü",
            ]
        )
        self.cmb_kurum.setFixedWidth(230)
        self.cmb_kurum.currentIndexChanged.connect(self._refresh_table)

        self.btn_kontrol = zirve_metal_btn("e-Tebligat Kontrol Başlat (F2)", min_h=25)
        self.btn_kontrol.clicked.connect(lambda: self.kontrol_baslat(show_msg=True))
        self.btn_goster = zirve_metal_btn("e-Tebligat Göster", min_h=25)
        self.btn_goster.clicked.connect(lambda: self.show_selected_tebligat(show_msg=True))
        self.btn_yeni_kayit = zirve_metal_btn("Yeni Tebligat Kaydı", text_color="#0F5132", min_h=25)
        self.btn_yeni_kayit.clicked.connect(self._open_add_dialog)

        top_bar.addWidget(self.cmb_kurum)
        top_bar.addWidget(self.btn_kontrol)
        top_bar.addWidget(self.btn_goster)
        top_bar.addWidget(self.btn_yeni_kayit)
        top_bar.addStretch(1)
        root.addLayout(top_bar)

        lbl_list = QtWidgets.QLabel("Tebligat Listesi")
        lbl_list.setAlignment(QtCore.Qt.AlignCenter)
        lbl_list.setStyleSheet("background: #2E4D7B; color: #FFFFFF; font-weight: bold; padding: 4px;")
        root.addWidget(lbl_list)

        self.tbl_tebligat = QtWidgets.QTableWidget(0, 8)
        self.tbl_tebligat.setHorizontalHeaderLabels(
            [
                "Kurum",
                "Gönderen Birim",
                "Tebliğ Edilen Belge Türü",
                "Belge No",
                "Gönderme Tarihi",
                "Tebliğ Tarihi",
                "Okundu mu?",
                "Döküman",
            ]
        )
        self.tbl_tebligat.setStyleSheet(ZIRVE_BLUE_GRID_CSS)
        self.tbl_tebligat.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_tebligat.setSelectionMode(QtWidgets.QAbstractItemView.SingleSelection)
        self.tbl_tebligat.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_tebligat.setAlternatingRowColors(True)
        self.tbl_tebligat.verticalHeader().setVisible(False)
        self.tbl_tebligat.horizontalHeader().setSectionResizeMode(2, QtWidgets.QHeaderView.Stretch)
        self.tbl_tebligat.setColumnWidth(0, 165)
        self.tbl_tebligat.setColumnWidth(1, 155)
        self.tbl_tebligat.setColumnWidth(3, 115)
        self.tbl_tebligat.setColumnWidth(4, 128)
        self.tbl_tebligat.setColumnWidth(5, 115)
        self.tbl_tebligat.setColumnWidth(6, 95)
        self.tbl_tebligat.setColumnWidth(7, 85)
        root.addWidget(self.tbl_tebligat, 1)

        bot_row = QtWidgets.QHBoxLayout()
        left_info = QtWidgets.QVBoxLayout()
        self.lbl_kayit_sayisi = QtWidgets.QLabel("Kayıt Sayısı = 0")
        self.lbl_kayit_sayisi.setStyleSheet("font-weight: bold; color: #0F172A;")
        lbl_not = QtWidgets.QLabel(
            "*e-Tebligat kontrol edebilmek için Firma Bilgileri e-İşlemler sekmesi Firma Vergi Dairesi Şifresi alanına şifrelerinizi tanımlamanız gerekmektedir.\n"
            "** Tebligat göster butonuna basıldığında tebliğ edildi olarak değerlendirilmektedir."
        )
        lbl_not.setStyleSheet("color: #334155; font-size: 10px;")
        left_info.addWidget(self.lbl_kayit_sayisi)
        left_info.addWidget(lbl_not)
        bot_row.addLayout(left_info, 1)

        self.btn_kapat = zirve_metal_btn("Kapat (Esc)", text_color="#8B0000", min_h=25)
        self.btn_kapat.clicked.connect(self.reject)
        bot_row.addWidget(self.btn_kapat, 0, QtCore.Qt.AlignBottom)
        root.addLayout(bot_row)

        QtWidgets.QShortcut(QtGui.QKeySequence("F2"), self, activated=lambda: self.kontrol_baslat(show_msg=True))
        QtWidgets.QShortcut(QtGui.QKeySequence("Escape"), self, activated=self.reject)

        self._visible_indices: list[int] = []
        self._refresh_table()

    def _load_records(self) -> list[dict[str, Any]]:
        data = _load_kv_json(self.repo, self._kv_key, [])
        return data if isinstance(data, list) else []

    def _save_records(self, data: list[dict[str, Any]]) -> None:
        _save_kv_json(self.repo, self._kv_key, data)

    def add_tebligat(
        self,
        kurum: str,
        gonderen_birim: str,
        belge_turu: str,
        belge_no: str,
        gonderme_tarihi: str | None = None,
        teblig_tarihi: str | None = None,
        okundu: str = "Hayır",
        dokuman: str = "PDF",
    ) -> dict[str, Any]:
        today_s = QtCore.QDate.currentDate().toString("dd.MM.yyyy")
        rec = {
            "kurum": kurum.strip(),
            "gonderen_birim": gonderen_birim.strip(),
            "belge_turu": belge_turu.strip(),
            "belge_no": belge_no.strip(),
            "gonderme_tarihi": gonderme_tarihi or today_s,
            "teblig_tarihi": teblig_tarihi or today_s,
            "okundu": okundu,
            "dokuman": dokuman,
        }
        records = self._load_records()
        records.append(rec)
        self._save_records(records)
        self._refresh_table()
        return rec

    def _refresh_table(self) -> None:
        records = self._load_records()
        sel_kurum = self.cmb_kurum.currentText()
        self._visible_indices = [
            i for i, r in enumerate(records) if sel_kurum == "Tümü" or str(r.get("kurum", "")) == sel_kurum
        ]
        self.tbl_tebligat.setRowCount(len(self._visible_indices))
        for row_i, rec_idx in enumerate(self._visible_indices):
            r = records[rec_idx]
            vals = [
                str(r.get("kurum", "")),
                str(r.get("gonderen_birim", "")),
                str(r.get("belge_turu", "")),
                str(r.get("belge_no", "")),
                str(r.get("gonderme_tarihi", "")),
                str(r.get("teblig_tarihi", "")),
                str(r.get("okundu", "Hayır")),
                str(r.get("dokuman", "PDF")),
            ]
            for c_i, val in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(val)
                if c_i == 6 and val == "Evet":
                    it.setForeground(QtGui.QColor("#0F5132"))
                self.tbl_tebligat.setItem(row_i, c_i, it)
        self.lbl_kayit_sayisi.setText(f"Kayıt Sayısı = {len(self._visible_indices)}")
        if self._visible_indices:
            self.tbl_tebligat.selectRow(0)

    def kontrol_baslat(self, show_msg: bool = True) -> None:
        self._refresh_table()
        if show_msg and QtWidgets.QApplication.platformName() != "offscreen":
            QtWidgets.QMessageBox.information(
                self,
                "e-Tebligat Kontrolü",
                f"{self.cmb_kurum.currentText()} için tebligat listesi güncellendi ({len(self._visible_indices)} kayıt).",
            )

    def show_selected_tebligat(self, show_msg: bool = True) -> dict[str, Any] | None:
        row = self.tbl_tebligat.currentRow()
        if row < 0 or row >= len(self._visible_indices):
            if show_msg and QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.information(self, "Bilgi", "Lütfen görüntülenecek bir tebligat seçiniz.")
            return None
        rec_idx = self._visible_indices[row]
        records = self._load_records()
        rec = records[rec_idx]
        rec["okundu"] = "Evet"
        self._save_records(records)
        self._refresh_table()
        if show_msg and QtWidgets.QApplication.platformName() != "offscreen":
            QtWidgets.QMessageBox.information(
                self,
                "e-Tebligat Görüntüleme",
                f"Kurum: {rec.get('kurum')}\nBirim: {rec.get('gonderen_birim')}\nBelge: {rec.get('belge_turu')} ({rec.get('belge_no')})",
            )
        return rec

    def _open_add_dialog(self) -> None:
        dlg = QtWidgets.QDialog(self)
        dlg.setWindowTitle("Yeni e-Tebligat Kaydı")
        dlg.setStyleSheet(ZIRVE_FORM_DIALOG_QSS)
        dlg.resize(420, 220)
        fl = QtWidgets.QFormLayout(dlg)
        fl.setContentsMargins(12, 12, 12, 12)
        fl.setSpacing(8)

        cmb_k = QtWidgets.QComboBox()
        cmb_k.addItems(["Gelir İdaresi Başkanlığı", "Sosyal Güvenlik Kurumu (SGK)", "Ticaret Bakanlığı", "UETS / Adalet Bakanlığı"])
        ed_birim = QtWidgets.QLineEdit("Çankaya Vergi Dairesi")
        ed_tur = QtWidgets.QLineEdit("Ödeme Emri / Bilgi İsteme Yazısı")
        ed_no = QtWidgets.QLineEdit(f"ETB-{len(self._load_records()) + 1:04d}")
        fl.addRow("Kurum:", cmb_k)
        fl.addRow("Gönderen Birim:", ed_birim)
        fl.addRow("Belge Türü:", ed_tur)
        fl.addRow("Belge No:", ed_no)

        btns = QtWidgets.QHBoxLayout()
        b_ok = zirve_metal_btn("Kaydet (F2)", text_color="#0F5132", min_h=25)
        b_ok.clicked.connect(dlg.accept)
        b_cancel = zirve_metal_btn("Vazgeç", min_h=25)
        b_cancel.clicked.connect(dlg.reject)
        btns.addStretch(1)
        btns.addWidget(b_ok)
        btns.addWidget(b_cancel)
        fl.addRow(btns)

        if dlg.exec_() == QtWidgets.QDialog.Accepted:
            self.add_tebligat(
                kurum=cmb_k.currentText(),
                gonderen_birim=ed_birim.text(),
                belge_turu=ed_tur.text(),
                belge_no=ed_no.text(),
            )


class ZirveVadesiGelmisFaturalarDialog(QtWidgets.QDialog):
    """Zirve Vadesi Gelmiş Faturalar ve Gecikme Takibi ekranı (fatura/10.png)."""

    def __init__(
        self,
        repo: Repository,
        firma_id: int,
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id

        self.setWindowTitle("Vadesi Gelmiş Faturalar ve Gecikme Takibi")
        self.resize(1020, 560)
        self.setModal(True)
        self.setStyleSheet(ZIRVE_FORM_DIALOG_QSS)

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(8)

        flt = QtWidgets.QHBoxLayout()
        flt.setSpacing(6)
        flt.addWidget(zirve_field_label("Referans Tarihi:", "blue"))
        self.dt_referans = QtWidgets.QDateEdit(QtCore.QDate.currentDate())
        self.dt_referans.setCalendarPopup(True)
        self.dt_referans.setDisplayFormat("dd.MM.yyyy")
        self.dt_referans.dateChanged.connect(self.refresh_list)
        flt.addWidget(self.dt_referans)

        flt.addWidget(zirve_field_label("Tür:", "blue"))
        self.cmb_tur = QtWidgets.QComboBox()
        self.cmb_tur.addItems(["Hepsi", "SATIS", "ALIS"])
        self.cmb_tur.currentIndexChanged.connect(self.refresh_list)
        flt.addWidget(self.cmb_tur)

        flt.addWidget(zirve_field_label("Cari:", "blue"))
        self.txt_cari_ara = QtWidgets.QLineEdit()
        self.txt_cari_ara.setPlaceholderText("Cari ünvanı veya fatura no...")
        self.txt_cari_ara.textChanged.connect(self.refresh_list)
        flt.addWidget(self.txt_cari_ara, 1)

        self.btn_filtrele = zirve_metal_btn("Filtrele (F2)", min_h=24)
        self.btn_filtrele.clicked.connect(self.refresh_list)
        self.btn_excel = zirve_metal_btn("Excel / CSV", min_h=24)
        self.btn_excel.clicked.connect(self._export_csv)
        self.btn_kapat = zirve_metal_btn("Kapat (Esc)", text_color="#8B0000", min_h=24)
        self.btn_kapat.clicked.connect(self.reject)
        flt.addWidget(self.btn_filtrele)
        flt.addWidget(self.btn_excel)
        flt.addWidget(self.btn_kapat)
        root.addLayout(flt)

        self.tbl_vade = QtWidgets.QTableWidget(0, 8)
        self.tbl_vade.setHorizontalHeaderLabels(
            [
                "Fatura Tarihi",
                "Vade Tarihi",
                "Fatura No",
                "Fatura Türü",
                "Cari Ünvanı",
                "Gecikme (Gün)",
                "KDV Dahil Tutar (TL)",
                "Durum",
            ]
        )
        self.tbl_vade.setStyleSheet(ZIRVE_BLUE_GRID_CSS)
        self.tbl_vade.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_vade.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_vade.setAlternatingRowColors(True)
        self.tbl_vade.verticalHeader().setVisible(False)
        self.tbl_vade.horizontalHeader().setSectionResizeMode(4, QtWidgets.QHeaderView.Stretch)
        self.tbl_vade.setColumnWidth(5, 110)
        self.tbl_vade.setColumnWidth(6, 150)
        self.tbl_vade.setColumnWidth(7, 145)
        root.addWidget(self.tbl_vade, 1)

        self.lbl_ozet = QtWidgets.QLabel("Toplam Fatura: 0 | Toplam Tutar: 0,00 TL")
        self.lbl_ozet.setStyleSheet(
            "background: #EAEAEA; border: 1px solid #BDBDBD; padding: 5px 10px; font-weight: bold; color: #8B0000;"
        )
        root.addWidget(self.lbl_ozet)

        QtWidgets.QShortcut(QtGui.QKeySequence("F2"), self, activated=self.refresh_list)
        QtWidgets.QShortcut(QtGui.QKeySequence("Escape"), self, activated=self.reject)

        self.refresh_list()

    @staticmethod
    def _parse_qdate(s: str) -> QtCore.QDate:
        txt = str(s or "").strip()
        for fmt in ("yyyy-MM-dd", "dd.MM.yyyy"):
            qd = QtCore.QDate.fromString(txt[:10], fmt)
            if qd.isValid():
                return qd
        return QtCore.QDate.currentDate()

    def refresh_list(self) -> None:
        ref_date = self.dt_referans.date()
        tur_flt = self.cmb_tur.currentText()
        q = self.txt_cari_ara.text().strip().lower()

        faturalar = self.repo.list_faturalar(self.firma_id)
        rows: list[tuple[str, str, str, str, str, int, float, str]] = []
        toplam = 0.0
        for f in faturalar:
            ftur = str(f.get("fatura_turu") or "SATIS").upper()
            if tur_flt != "Hepsi" and tur_flt not in ftur:
                continue
            cari_ad = str(f.get("cari_unvan") or "")
            fno = str(f.get("fatura_no") or "")
            if q and q not in cari_ad.lower() and q not in fno.lower():
                continue
            f_tarih = str(f.get("tarih") or "")
            v_tarih = str(f.get("vade_tarihi") or f_tarih)
            qd_vade = self._parse_qdate(v_tarih)
            gecikme = qd_vade.daysTo(ref_date)
            if gecikme < 0:
                continue
            tutar = float(f.get("genel_toplam") or 0.0)
            toplam += tutar
            durum = f"{gecikme} Gün Gecikmiş" if gecikme > 0 else "Bugün Vadesi Doluyor"
            rows.append(
                (
                    self._parse_qdate(f_tarih).toString("dd.MM.yyyy"),
                    qd_vade.toString("dd.MM.yyyy"),
                    fno,
                    ftur,
                    cari_ad,
                    gecikme,
                    tutar,
                    durum,
                )
            )

        self.tbl_vade.setRowCount(len(rows))
        for r_i, r in enumerate(rows):
            vals = [r[0], r[1], r[2], r[3], r[4], str(r[5]), fmt_money(r[6]), r[7]]
            for c_i, val in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(val)
                if c_i in (5, 6):
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                if r[5] > 0 and c_i in (5, 7):
                    it.setForeground(QtGui.QColor("#8B0000"))
                self.tbl_vade.setItem(r_i, c_i, it)

        self.lbl_ozet.setText(f"Toplam Fatura: {len(rows)} | Toplam Tutar: {fmt_money(toplam)} TL")

    def _export_csv(self) -> None:
        from zirvepardus.ui.widgets import export_table_to_csv

        export_table_to_csv(self, self.tbl_vade, "vadesi_gelmis_faturalar.csv")


class ZirveHizliFisDialog(QtWidgets.QDialog):
    """Zirve Hızlı / Seri Muhasebe Fişi Oluşturma ekranı (gen muh 3.png)."""

    _SABLONLAR = [
        "Satış Faturası Mahsubu (120 / 600 + 391)",
        "Alış Faturası Mahsubu (153 + 191 / 320)",
        "Genel Gider Fişi (770 + 191 / 100)",
        "Banka Tahsilat / Havale (102 / 120)",
        "Banka Ödeme / EFT (320 / 102)",
    ]

    def __init__(
        self,
        repo: Repository,
        firma_id: int,
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.saved_fis_id: int | None = None

        self.setWindowTitle("Hızlı / Seri Muhasebe Fişi Oluşturma (F12)")
        self.resize(820, 520)
        self.setModal(True)
        self.setStyleSheet(ZIRVE_FORM_DIALOG_QSS)

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(8)

        grp_top = QtWidgets.QGroupBox("Şablon ve Tutar Bilgileri")
        tg = QtWidgets.QGridLayout(grp_top)
        tg.setContentsMargins(10, 12, 10, 10)
        tg.setHorizontalSpacing(10)
        tg.setVerticalSpacing(6)

        self.cmb_sablon = QtWidgets.QComboBox()
        self.cmb_sablon.addItems(self._SABLONLAR)
        self.cmb_sablon.currentIndexChanged.connect(self.build_preview_rows)

        self.dt_tarih = QtWidgets.QDateEdit(QtCore.QDate.currentDate())
        self.dt_tarih.setCalendarPopup(True)
        self.dt_tarih.setDisplayFormat("dd.MM.yyyy")

        self.cmb_fis_turu = QtWidgets.QComboBox()
        self.cmb_fis_turu.addItems(["MAHSUP", "TAHSIL", "TEDIYE"])

        self.spn_matrah = QtWidgets.QDoubleSpinBox()
        self.spn_matrah.setRange(0.01, 999_999_999.0)
        self.spn_matrah.setDecimals(2)
        self.spn_matrah.setGroupSeparatorShown(True)
        self.spn_matrah.setValue(10000.0)
        self.spn_matrah.valueChanged.connect(self.build_preview_rows)

        self.cmb_kdv = QtWidgets.QComboBox()
        self.cmb_kdv.addItems(["20", "10", "1", "0"])
        self.cmb_kdv.currentIndexChanged.connect(self.build_preview_rows)

        self.ed_aciklama = QtWidgets.QLineEdit("Hızlı şablonlu muhasebe fişi")
        self.ed_aciklama.textChanged.connect(self.build_preview_rows)

        self.btn_onizle = zirve_metal_btn("Satırları Oluştur (F5)", min_h=24)
        self.btn_onizle.clicked.connect(self.build_preview_rows)

        tg.addWidget(zirve_field_label("Fiş Şablonu :", "blue"), 0, 0)
        tg.addWidget(self.cmb_sablon, 0, 1, 1, 3)
        tg.addWidget(zirve_field_label("Fiş Tarihi :", "blue"), 0, 4)
        tg.addWidget(self.dt_tarih, 0, 5)

        tg.addWidget(zirve_field_label("Fiş Türü :", "blue"), 1, 0)
        tg.addWidget(self.cmb_fis_turu, 1, 1)
        tg.addWidget(zirve_field_label("Matrah (TL) :", "blue"), 1, 2)
        tg.addWidget(self.spn_matrah, 1, 3)
        tg.addWidget(zirve_field_label("KDV (%) :", "blue"), 1, 4)
        tg.addWidget(self.cmb_kdv, 1, 5)

        tg.addWidget(zirve_field_label("Açıklama :", "blue"), 2, 0)
        tg.addWidget(self.ed_aciklama, 2, 1, 1, 4)
        tg.addWidget(self.btn_onizle, 2, 5)
        tg.setColumnStretch(1, 1)
        tg.setColumnStretch(3, 1)
        root.addWidget(grp_top)

        self.tbl_satir = QtWidgets.QTableWidget(0, 4)
        self.tbl_satir.setHorizontalHeaderLabels(["Hesap Kodu", "Açıklama", "Borç (TL)", "Alacak (TL)"])
        self.tbl_satir.setStyleSheet(ZIRVE_BLUE_GRID_CSS)
        self.tbl_satir.setAlternatingRowColors(True)
        self.tbl_satir.verticalHeader().setVisible(False)
        self.tbl_satir.horizontalHeader().setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
        self.tbl_satir.setColumnWidth(0, 130)
        self.tbl_satir.setColumnWidth(2, 130)
        self.tbl_satir.setColumnWidth(3, 130)
        root.addWidget(self.tbl_satir, 1)

        self.lbl_denge = QtWidgets.QLabel("Borç: 0,00 TL  |  Alacak: 0,00 TL  |  Durum: DENK")
        self.lbl_denge.setStyleSheet(
            "background: #EAEAEA; border: 1px solid #BDBDBD; padding: 5px 10px; font-weight: bold; color: #0F5132;"
        )
        root.addWidget(self.lbl_denge)

        root.addWidget(zirve_hline())
        bot_row = QtWidgets.QHBoxLayout()
        bot_row.addStretch(1)
        self.btn_kaydet = zirve_metal_btn("Kaydet / Çık (F2)", text_color="#0F5132", min_h=26)
        self.btn_kaydet.clicked.connect(lambda: self.save_fis(show_msg=True))
        self.btn_kapat = zirve_metal_btn("Kapat (Esc)", text_color="#8B0000", min_h=26)
        self.btn_kapat.clicked.connect(self.reject)
        bot_row.addWidget(self.btn_kaydet)
        bot_row.addWidget(self.btn_kapat)
        bot_row.addStretch(1)
        root.addLayout(bot_row)

        QtWidgets.QShortcut(QtGui.QKeySequence("F2"), self, activated=lambda: self.save_fis(show_msg=True))
        QtWidgets.QShortcut(QtGui.QKeySequence("F5"), self, activated=self.build_preview_rows)
        QtWidgets.QShortcut(QtGui.QKeySequence("Escape"), self, activated=self.reject)

        self._preview_rows: list[dict[str, Any]] = []
        self.build_preview_rows()

    def _resolve_detay_kod(self, prefix: str) -> str:
        hesaplar = self.repo.list_hesap_plani(self.firma_id)
        for h in hesaplar:
            kod = str(h.get("kod") or "")
            if int(h.get("detay") or 0) == 1 and kod.startswith(prefix + "."):
                return kod
        return f"{prefix}.01"

    def build_preview_rows(self) -> list[dict[str, Any]]:
        sablon_idx = self.cmb_sablon.currentIndex()
        matrah = round(float(self.spn_matrah.value()), 2)
        kdv_oran = float(self.cmb_kdv.currentText() or "0")
        kdv = round(matrah * kdv_oran / 100.0, 2)
        toplam = round(matrah + kdv, 2)
        ack = self.ed_aciklama.text().strip() or "Hızlı Fiş"

        rows: list[dict[str, Any]] = []
        if sablon_idx == 0:  # Satış Faturası Mahsubu
            rows.append({"hesap_kodu": self._resolve_detay_kod("120"), "aciklama": f"{ack} (Alıcılar)", "borc": toplam, "alacak": 0.0})
            rows.append({"hesap_kodu": self._resolve_detay_kod("600"), "aciklama": f"{ack} (Yurtiçi Satışlar)", "borc": 0.0, "alacak": matrah})
            if kdv > 0:
                rows.append({"hesap_kodu": self._resolve_detay_kod("391"), "aciklama": f"{ack} (Hesaplanan KDV %{int(kdv_oran)})", "borc": 0.0, "alacak": kdv})
        elif sablon_idx == 1:  # Alış Faturası Mahsubu
            rows.append({"hesap_kodu": self._resolve_detay_kod("153"), "aciklama": f"{ack} (Ticari Mallar)", "borc": matrah, "alacak": 0.0})
            if kdv > 0:
                rows.append({"hesap_kodu": self._resolve_detay_kod("191"), "aciklama": f"{ack} (İndirilecek KDV %{int(kdv_oran)})", "borc": kdv, "alacak": 0.0})
            rows.append({"hesap_kodu": self._resolve_detay_kod("320"), "aciklama": f"{ack} (Satıcılar)", "borc": 0.0, "alacak": toplam})
        elif sablon_idx == 2:  # Genel Gider Fişi
            rows.append({"hesap_kodu": self._resolve_detay_kod("770"), "aciklama": f"{ack} (Genel Yönetim Gideri)", "borc": matrah, "alacak": 0.0})
            if kdv > 0:
                rows.append({"hesap_kodu": self._resolve_detay_kod("191"), "aciklama": f"{ack} (İndirilecek KDV %{int(kdv_oran)})", "borc": kdv, "alacak": 0.0})
            rows.append({"hesap_kodu": self._resolve_detay_kod("100"), "aciklama": f"{ack} (Kasa)", "borc": 0.0, "alacak": toplam})
        elif sablon_idx == 3:  # Banka Tahsilat
            rows.append({"hesap_kodu": self._resolve_detay_kod("102"), "aciklama": f"{ack} (Bankalar)", "borc": matrah, "alacak": 0.0})
            rows.append({"hesap_kodu": self._resolve_detay_kod("120"), "aciklama": f"{ack} (Alıcılar)", "borc": 0.0, "alacak": matrah})
        else:  # Banka Ödeme
            rows.append({"hesap_kodu": self._resolve_detay_kod("320"), "aciklama": f"{ack} (Satıcılar)", "borc": matrah, "alacak": 0.0})
            rows.append({"hesap_kodu": self._resolve_detay_kod("102"), "aciklama": f"{ack} (Bankalar)", "borc": 0.0, "alacak": matrah})

        self._preview_rows = rows
        self.tbl_satir.setRowCount(len(rows))
        top_b = top_a = 0.0
        for r_i, r in enumerate(rows):
            top_b += float(r["borc"])
            top_a += float(r["alacak"])
            self.tbl_satir.setItem(r_i, 0, QtWidgets.QTableWidgetItem(r["hesap_kodu"]))
            self.tbl_satir.setItem(r_i, 1, QtWidgets.QTableWidgetItem(r["aciklama"]))
            it_b = QtWidgets.QTableWidgetItem(fmt_money(r["borc"]))
            it_b.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
            self.tbl_satir.setItem(r_i, 2, it_b)
            it_a = QtWidgets.QTableWidgetItem(fmt_money(r["alacak"]))
            it_a.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
            self.tbl_satir.setItem(r_i, 3, it_a)

        self.lbl_denge.setText(f"Borç: {fmt_money(top_b)} TL  |  Alacak: {fmt_money(top_a)} TL  |  Durum: DENK")
        return rows

    def save_fis(self, show_msg: bool = True) -> int | None:
        rows = self.build_preview_rows()
        try:
            fis_id = self.repo.save_muhasebe_fisi(
                self.firma_id,
                self.cmb_fis_turu.currentText(),
                self.dt_tarih.date().toString("yyyy-MM-dd"),
                self.ed_aciklama.text().strip() or "Hızlı Fiş",
                rows,
            )
            self.saved_fis_id = int(fis_id)
            if show_msg and QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.information(self, "Fiş Kaydedildi", f"Hızlı muhasebe fişi (#{fis_id}) kaydedildi.")
                self.accept()
            return self.saved_fis_id
        except Exception as exc:
            if show_msg and QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Fiş Hatası", str(exc))
            return None


class ZirveIlgiliCariDialog(QtWidgets.QDialog):
    """Zirve İlgili Cari / Sevk Adresi ekranı (irsaliye/irsaliye12.png)."""

    def __init__(
        self,
        repo: Repository,
        firma_id: int,
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self._kv_key = f"zirve_ilgili_cari_{self.firma_id}"

        self.setWindowTitle("İlgili Cari / Sevk Adresi")
        self.resize(600, 320)
        self.setModal(True)
        self.setStyleSheet(ZIRVE_FORM_DIALOG_QSS)

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(8)

        grid = QtWidgets.QGridLayout()
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(7)

        self.ed_cari_kod = QtWidgets.QLineEdit()
        self.cmb_cari = QtWidgets.QComboBox()
        self.cmb_cari.addItem("-- Cari Seçiniz --", None)
        self._cariler = self.repo.list_cariler(self.firma_id)
        for c in self._cariler:
            self.cmb_cari.addItem(f"{c.get('kod', '')} - {c.get('unvan', '')}", c)
        self.cmb_cari.currentIndexChanged.connect(self._on_cari_picked)

        self.ed_unvan = QtWidgets.QLineEdit()
        self.cmb_adres_tipi = QtWidgets.QComboBox()
        self.cmb_adres_tipi.addItems(["Sevk Adresi", "Fatura Adresi", "Merkez Adresi", "Şube / Depo"])
        self.txt_adres = QtWidgets.QPlainTextEdit()
        self.txt_adres.setFixedHeight(68)
        self.ed_ilce = QtWidgets.QLineEdit()
        self.ed_sehir = QtWidgets.QLineEdit()
        self.ed_ulke = QtWidgets.QLineEdit("TÜRKİYE")

        grid.addWidget(zirve_field_label("Cari Kodu :", "blue"), 0, 0)
        grid.addWidget(self.ed_cari_kod, 0, 1)
        grid.addWidget(self.cmb_cari, 0, 2, 1, 4)

        grid.addWidget(zirve_field_label("Ünvanı :", "blue"), 1, 0)
        grid.addWidget(self.ed_unvan, 1, 1, 1, 5)

        grid.addWidget(zirve_field_label("Adres Tipi :", "blue"), 2, 0)
        grid.addWidget(self.cmb_adres_tipi, 2, 1, 1, 2)

        grid.addWidget(zirve_field_label("Adres :", "blue"), 3, 0)
        grid.addWidget(self.txt_adres, 3, 1, 1, 5)

        grid.addWidget(zirve_field_label("İlçe :", "blue"), 4, 0)
        grid.addWidget(self.ed_ilce, 4, 1)
        grid.addWidget(zirve_field_label("Şehir :", "blue"), 4, 2)
        grid.addWidget(self.ed_sehir, 4, 3)
        grid.addWidget(zirve_field_label("Ülke :", "blue"), 4, 4)
        grid.addWidget(self.ed_ulke, 4, 5)

        grid.setColumnStretch(1, 1)
        grid.setColumnStretch(3, 1)
        grid.setColumnStretch(5, 1)
        root.addLayout(grid, 1)

        root.addWidget(zirve_hline())
        bot = QtWidgets.QHBoxLayout()
        bot.addStretch(1)
        self.btn_kaydet = zirve_metal_btn("Kaydet / Çık (F2)", text_color="#0F5132", min_h=26)
        self.btn_kaydet.clicked.connect(lambda: (self.save_data(show_msg=True), self.accept()))
        self.btn_kapat = zirve_metal_btn("Kapat (Esc)", text_color="#8B0000", min_h=26)
        self.btn_kapat.clicked.connect(self.reject)
        bot.addWidget(self.btn_kaydet)
        bot.addWidget(self.btn_kapat)
        bot.addStretch(1)
        root.addLayout(bot)

        QtWidgets.QShortcut(QtGui.QKeySequence("F2"), self, activated=lambda: (self.save_data(show_msg=True), self.accept()))
        QtWidgets.QShortcut(QtGui.QKeySequence("Escape"), self, activated=self.reject)

        self._load_data()

    def _on_cari_picked(self) -> None:
        c = self.cmb_cari.currentData()
        if isinstance(c, dict):
            self.ed_cari_kod.setText(str(c.get("kod") or ""))
            self.ed_unvan.setText(str(c.get("unvan") or ""))
            if c.get("adres"):
                self.txt_adres.setPlainText(str(c.get("adres") or ""))
            if c.get("sehir"):
                self.ed_sehir.setText(str(c.get("sehir") or ""))

    def _load_data(self) -> None:
        d = _load_kv_json(self.repo, self._kv_key, None)
        if isinstance(d, dict):
            self.ed_cari_kod.setText(str(d.get("cari_kod") or ""))
            self.ed_unvan.setText(str(d.get("unvan") or ""))
            idx = self.cmb_adres_tipi.findText(str(d.get("adres_tipi") or ""))
            if idx >= 0:
                self.cmb_adres_tipi.setCurrentIndex(idx)
            self.txt_adres.setPlainText(str(d.get("adres") or ""))
            self.ed_ilce.setText(str(d.get("ilce") or ""))
            self.ed_sehir.setText(str(d.get("sehir") or ""))
            self.ed_ulke.setText(str(d.get("ulke") or "TÜRKİYE"))

    def save_data(self, show_msg: bool = False) -> dict[str, Any]:
        data = {
            "cari_kod": self.ed_cari_kod.text().strip(),
            "unvan": self.ed_unvan.text().strip(),
            "adres_tipi": self.cmb_adres_tipi.currentText(),
            "adres": self.txt_adres.toPlainText().strip(),
            "ilce": self.ed_ilce.text().strip(),
            "sehir": self.ed_sehir.text().strip(),
            "ulke": self.ed_ulke.text().strip() or "TÜRKİYE",
        }
        _save_kv_json(self.repo, self._kv_key, data)
        if show_msg and QtWidgets.QApplication.platformName() != "offscreen":
            QtWidgets.QMessageBox.information(self, "İlgili Cari", "Sevk / ilgili cari adresi kaydedildi.")
        return data


class ZirveKurumlarVergisiBeyannamesiDialog(QtWidgets.QDialog):
    """Zirve 8 Sekmeli Kurumlar Vergisi Beyannamesi (1010)."""

    def __init__(
        self,
        repo: Repository,
        firma_id: int,
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self._firma = self.repo.get_firma(self.firma_id) or {}

        self.setWindowTitle("Kurumlar Vergisi Beyannamesi (1010)")
        self.resize(1080, 680)
        self.setModal(True)
        self.setStyleSheet(ZIRVE_FORM_DIALOG_QSS)

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(6)

        # Üst 2 Satırlı Metal Buton Barı
        top_grid = QtWidgets.QGridLayout()
        top_grid.setSpacing(4)
        self.btn_kaydet = zirve_metal_btn("Kaydet (F2)", text_color="#0F5132", min_h=24)
        self.btn_sil = zirve_metal_btn("Beyanname Sil", text_color="#8B0000", min_h=24)
        self.btn_muavin = zirve_metal_btn("Muavin (F4)", min_h=24)
        self.btn_gecici = zirve_metal_btn("Geçici Vergi (F5)", min_h=24)
        self.btn_xml = zirve_metal_btn("XML Dosya Oluştur (F11)", min_h=24)
        self.btn_kapat = zirve_metal_btn("Kapat (Esc)", text_color="#8B0000", min_h=24)

        self.btn_hazirla = zirve_metal_btn("Beyanname Hazırla (F6)", text_color="#1E3A8A", min_h=24)
        self.btn_mizan = zirve_metal_btn("Mizan (Alt+M)", min_h=24)
        self.btn_xml_sil = zirve_metal_btn("XML Dosya Sil", min_h=24)
        self.btn_pdf = zirve_metal_btn("PDF Bey.", min_h=24)

        for c, b in enumerate([self.btn_kaydet, self.btn_sil, self.btn_muavin, self.btn_gecici, self.btn_xml, self.btn_kapat]):
            top_grid.addWidget(b, 0, c)
        top_grid.addWidget(self.btn_hazirla, 1, 0, 1, 2)
        top_grid.addWidget(self.btn_mizan, 1, 2)
        top_grid.addWidget(self.btn_xml_sil, 1, 3)
        top_grid.addWidget(self.btn_pdf, 1, 4, 1, 2)
        root.addLayout(top_grid)

        # Dönem ve Firma Satırı
        info_bar = QtWidgets.QHBoxLayout()
        info_bar.setSpacing(8)
        info_bar.addWidget(zirve_field_label("Çalışma Yılı:", "blue"))
        self.cmb_yil = QtWidgets.QComboBox()
        cur_y = QtCore.QDate.currentDate().year()
        for y in range(2024, max(2027, cur_y + 1) + 1):
            self.cmb_yil.addItem(str(y), y)
        idx_y = self.cmb_yil.findData(cur_y)
        if idx_y >= 0:
            self.cmb_yil.setCurrentIndex(idx_y)
        self.cmb_yil.setFixedWidth(90)
        self.cmb_yil.currentIndexChanged.connect(self._load_saved_or_prepare)
        info_bar.addWidget(self.cmb_yil)

        info_bar.addWidget(zirve_field_label("Firma Arama (F8):", "blue"))
        self.ed_firma = QtWidgets.QLineEdit(
            f"{self._firma.get('kisa_kod', '')} - {self._firma.get('unvan', '')}".strip(" -")
        )
        self.ed_firma.setReadOnly(True)
        info_bar.addWidget(self.ed_firma, 1)

        lbl_kod_title = QtWidgets.QLabel("KURUMLAR VERGİSİ BEYANNAMESİ   1010")
        lbl_kod_title.setStyleSheet("font-size: 13px; font-weight: bold; color: #0369A1;")
        info_bar.addWidget(lbl_kod_title)
        self.btn_sms = zirve_metal_btn("SMS", min_h=22)
        self.btn_pdf_bey = zirve_metal_btn("PDF Bey.", min_h=22)
        self.btn_pdf_tah = zirve_metal_btn("PDF Tah.", min_h=22)
        for b_sm in (self.btn_sms, self.btn_pdf_bey, self.btn_pdf_tah):
            b_sm.setFixedWidth(78)
            info_bar.addWidget(b_sm)
        self.btn_pdf_bey.clicked.connect(self._print_pdf)
        self.btn_pdf_tah.clicked.connect(self._print_pdf)
        root.addLayout(info_bar)

        # 8 Sekmeli Yapı
        self.tabs = QtWidgets.QTabWidget()
        self.tabs.setUsesScrollButtons(False)

        # 1. Genel Bilgiler (F10)
        t_genel = QtWidgets.QWidget()
        gl = QtWidgets.QVBoxLayout(t_genel)
        grp_idari = QtWidgets.QGroupBox("İdari Bilgiler")
        ig = QtWidgets.QFormLayout(grp_idari)
        self.ed_vd_kod = QtWidgets.QLineEdit("006254")
        self.ed_vd = QtWidgets.QLineEdit(str(self._firma.get("vergi_dairesi", "") or ""))
        self.ed_donem_tipi = QtWidgets.QLineEdit("Yıllık")
        self.ed_donem_tipi.setReadOnly(True)
        ig.addRow("Vergi Dairesi Kodu:", self.ed_vd_kod)
        ig.addRow("Vergi Dairesi:", self.ed_vd)
        ig.addRow("Dönem Tipi:", self.ed_donem_tipi)
        gl.addWidget(grp_idari)

        grp_muk = QtWidgets.QGroupBox("Mükellefin")
        mg = QtWidgets.QFormLayout(grp_muk)
        self.ed_vkn = QtWidgets.QLineEdit(str(self._firma.get("vergi_no", "") or ""))
        self.ed_unvan = QtWidgets.QLineEdit(str(self._firma.get("unvan", "") or ""))
        self.ed_tsicil = QtWidgets.QLineEdit(str(self._firma.get("ticaret_sicil_no", "") or ""))
        self.ed_eposta = QtWidgets.QLineEdit(str(self._firma.get("eposta", "") or ""))
        self.ed_tel = QtWidgets.QLineEdit(str(self._firma.get("telefon", "") or ""))
        mg.addRow("Vergi Kimlik No (TCKN/VKN):", self.ed_vkn)
        mg.addRow("Soyadı (Ünvanı):", self.ed_unvan)
        mg.addRow("Ticaret Sicil No:", self.ed_tsicil)
        mg.addRow("E-Posta Adresi:", self.ed_eposta)
        mg.addRow("İrtibat Telefon No:", self.ed_tel)
        gl.addWidget(grp_muk)
        gl.addStretch(1)
        self.tabs.addTab(t_genel, "Genel Bilgiler (F10)")

        # 2. Kuruma Bağlı İşy. ve Geçmiş Yıl Zararları (F10)
        t_zarar = QtWidgets.QWidget()
        zl = QtWidgets.QVBoxLayout(t_zarar)
        self.tbl_zararlar = QtWidgets.QTableWidget(0, 3)
        self.tbl_zararlar.setHorizontalHeaderLabels(["Zarar Yılı", "Mahsup Edilecek Zarar (TL)", "Açıklama"])
        self.tbl_zararlar.setStyleSheet(ZIRVE_BLUE_GRID_CSS)
        self.tbl_zararlar.verticalHeader().setVisible(False)
        self.tbl_zararlar.horizontalHeader().setSectionResizeMode(2, QtWidgets.QHeaderView.Stretch)
        zl.addWidget(self.tbl_zararlar, 1)
        z_row = QtWidgets.QHBoxLayout()
        z_row.addWidget(zirve_field_label("Toplam Geçmiş Yıl Zararı (TL):", "blue"))
        self.spn_gecmis_zarar = QtWidgets.QDoubleSpinBox()
        self.spn_gecmis_zarar.setRange(0.0, 999_999_999.0)
        self.spn_gecmis_zarar.setDecimals(2)
        self.spn_gecmis_zarar.valueChanged.connect(self.recalc_vergi)
        z_row.addWidget(self.spn_gecmis_zarar)
        z_row.addStretch(1)
        zl.addLayout(z_row)
        self.tabs.addTab(t_zarar, "Kuruma Bağlı İşy. ve Geçmiş Yıl Zararları (F10)")

        # 3. Kazanç ve İlaveler (F10)
        t_kaz = QtWidgets.QWidget()
        kl_root = QtWidgets.QVBoxLayout(t_kaz)
        kl_root.setContentsMargins(10, 8, 10, 8)
        kl_root.setSpacing(6)

        hdr_zk = QtWidgets.QHBoxLayout()
        hdr_zk.addStretch(2)
        lbl_zar = QtWidgets.QLabel("ZARAR")
        lbl_zar.setAlignment(QtCore.Qt.AlignCenter)
        lbl_zar.setFixedWidth(150)
        lbl_zar.setStyleSheet("font-weight: bold; color: #1E293B;")
        lbl_kar = QtWidgets.QLabel("KAR")
        lbl_kar.setAlignment(QtCore.Qt.AlignCenter)
        lbl_kar.setFixedWidth(150)
        lbl_kar.setStyleSheet("font-weight: bold; color: #1E293B;")
        hdr_zk.addWidget(lbl_zar)
        hdr_zk.addWidget(lbl_kar)
        kl_root.addLayout(hdr_zk)

        kl = QtWidgets.QFormLayout()
        kl.setSpacing(6)
        self.spn_ticari_kar = QtWidgets.QDoubleSpinBox()
        self.spn_kkeg = QtWidgets.QDoubleSpinBox()
        self.spn_istisna = QtWidgets.QDoubleSpinBox()
        for spn in (self.spn_ticari_kar, self.spn_kkeg, self.spn_istisna):
            spn.setRange(0.0, 999_999_999.0)
            spn.setDecimals(2)
            spn.setGroupSeparatorShown(True)
            spn.setFixedWidth(160)
            spn.valueChanged.connect(self.recalc_vergi)
        kl.addRow("Ticari Bilanço Kârı veya Zararı:", self.spn_ticari_kar)

        lbl_ilave = QtWidgets.QLabel("İLAVELER")
        lbl_ilave.setAlignment(QtCore.Qt.AlignCenter)
        lbl_ilave.setStyleSheet("background: #E2E8F0; border: 1px solid #94A3B8; font-weight: bold; padding: 2px;")
        kl.addRow(lbl_ilave)
        kl.addRow("Kanunen Kabul Edilmeyen Giderler (KKEG):", self.spn_kkeg)
        kl.addRow("Zarar Olsa Dahi İndirilecek İstisna ve İndirimler:", self.spn_istisna)
        kl_root.addLayout(kl)

        lbl_ist_hdr = QtWidgets.QLabel("ZARAR OLSA DAHİ İNDİRİLECEK İSTİSNA VE İNDİRİMLER")
        lbl_ist_hdr.setAlignment(QtCore.Qt.AlignCenter)
        lbl_ist_hdr.setStyleSheet("background: #E2E8F0; border: 1px solid #94A3B8; font-weight: bold; padding: 2px;")
        kl_root.addWidget(lbl_ist_hdr)

        self.tbl_kv_istisnalar = QtWidgets.QTableWidget(0, 3)
        self.tbl_kv_istisnalar.setHorizontalHeaderLabels(["Türü", "Açıklama", "Tutarı"])
        self.tbl_kv_istisnalar.setStyleSheet(ZIRVE_BLUE_GRID_CSS)
        self.tbl_kv_istisnalar.verticalHeader().setVisible(False)
        self.tbl_kv_istisnalar.horizontalHeader().setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
        self.tbl_kv_istisnalar.setMaximumHeight(140)
        kl_root.addWidget(self.tbl_kv_istisnalar)

        self.lbl_kar_ilaveler_top = QtWidgets.QLabel("Kar ve İlaveler Toplamı: 0,00 TL")
        self.lbl_kar_ilaveler_top.setStyleSheet("font-weight: bold; color: #0F172A; padding: 4px; background: #E2E8F0; border: 1px solid #CBD5E1;")
        kl_root.addWidget(self.lbl_kar_ilaveler_top)
        kl_root.addStretch(1)
        self.tabs.addTab(t_kaz, "Kazanç ve İlaveler (F10)")

        # 4. Vergi Bildirimi (F10)
        t_vrg = QtWidgets.QWidget()
        vl = QtWidgets.QFormLayout(t_vrg)
        vl.setContentsMargins(14, 14, 14, 14)
        vl.setSpacing(7)
        self.spn_safi_kazanc = QtWidgets.QDoubleSpinBox()
        self.spn_kv_matrah = QtWidgets.QDoubleSpinBox()
        self.spn_hesaplanan_kv = QtWidgets.QDoubleSpinBox()
        self.spn_asgari_kv = QtWidgets.QDoubleSpinBox()
        self.spn_nihai_kv = QtWidgets.QDoubleSpinBox()
        self.spn_vergi_indirimi = QtWidgets.QDoubleSpinBox()
        for spn in (
            self.spn_safi_kazanc,
            self.spn_kv_matrah,
            self.spn_hesaplanan_kv,
            self.spn_asgari_kv,
            self.spn_nihai_kv,
            self.spn_vergi_indirimi,
        ):
            spn.setRange(0.0, 999_999_999.0)
            spn.setDecimals(2)
            spn.setGroupSeparatorShown(True)
            spn.setReadOnly(True)

        w_oran = QtWidgets.QWidget()
        ho = QtWidgets.QHBoxLayout(w_oran)
        ho.setContentsMargins(0, 0, 0, 0)
        self.rb_oran_25 = QtWidgets.QRadioButton("%25 (Genel Kurumlar Oranı)")
        self.rb_oran_30 = QtWidgets.QRadioButton("%30 (KVK 32. Mad. Finans/Banka)")
        self.rb_oran_25.setChecked(True)
        self.rb_oran_25.toggled.connect(self.recalc_vergi)
        ho.addWidget(self.rb_oran_25)
        ho.addWidget(self.rb_oran_30)

        w_ind_row = QtWidgets.QWidget()
        hi = QtWidgets.QHBoxLayout(w_ind_row)
        hi.setContentsMargins(0, 0, 0, 0)
        hi.addWidget(self.spn_vergi_indirimi, 1)
        self.btn_indirim_hesapla = zirve_metal_btn("Hesapla", min_h=23)
        self.btn_indirim_sil = zirve_metal_btn("Sil", min_h=23)
        self.btn_indirim_hesapla.clicked.connect(self._calc_uyumlu_indirim)
        self.btn_indirim_sil.clicked.connect(lambda: (self.spn_vergi_indirimi.setValue(0.0), self._update_nihai_only()))
        hi.addWidget(self.btn_indirim_hesapla)
        hi.addWidget(self.btn_indirim_sil)

        vl.addRow("Dönem Safi Kurum Kazancı:", self.spn_safi_kazanc)
        vl.addRow("Kurumlar Vergisi Oranı:", w_oran)
        vl.addRow("Kurumlar Vergisi Matrahı:", self.spn_kv_matrah)
        vl.addRow("Hesaplanan Kurumlar Vergisi:", self.spn_hesaplanan_kv)
        vl.addRow("Hesaplanan Yurt İçi Asgari Kurumlar Vergisi (%10):", self.spn_asgari_kv)
        vl.addRow("Hesaplanan Vergi İndirimi Tutarı (%5):", w_ind_row)
        vl.addRow("Nihai Hesaplanan Kurumlar Vergisi:", self.spn_nihai_kv)
        self.tabs.addTab(t_vrg, "Vergi Bildirimi (F10)")

        # 5-8 Ek sekmeler
        t_asg = QtWidgets.QWidget()
        al = QtWidgets.QVBoxLayout(t_asg)
        al.addWidget(QtWidgets.QLabel("Yurt İçi Asgari Kurumlar Vergisi (%10) hesaplaması Vergi Bildirimi sekmesinde takip edilmektedir."))
        al.addStretch(1)
        self.tabs.addTab(t_asg, "Yurt İçi Asgari Kurumlar Vergisi (F10)")

        t_duz = QtWidgets.QWidget()
        dl = QtWidgets.QFormLayout(t_duz)
        self.ed_smmm = QtWidgets.QLineEdit("SMMM / YMM YETKİLİ")
        dl.addRow("Beyannameyi Düzenleyen:", self.ed_smmm)
        self.tabs.addTab(t_duz, "Düzenleme Bilgileri (F10)")

        t_ekler = QtWidgets.QWidget()
        ekl = QtWidgets.QVBoxLayout(t_ekler)
        ekl.setContentsMargins(6, 6, 6, 6)
        ekl.setSpacing(4)
        self.kv_ek_tabs = QtWidgets.QTabWidget()
        self.kv_ek_tabs.setUsesScrollButtons(False)
        w_ortak = QtWidgets.QWidget()
        ol = QtWidgets.QVBoxLayout(w_ortak)
        self.tbl_kv_ortaklar = QtWidgets.QTableWidget(0, 6)
        self.tbl_kv_ortaklar.setHorizontalHeaderLabels(
            ["Genel Md./Müdür", "Y.Kurulu Üyesi", "Ortak", "Kanuni Temsilci", "Vergi Kimlik No", "Soyadı / Unvanı"]
        )
        self.tbl_kv_ortaklar.setStyleSheet(ZIRVE_BLUE_GRID_CSS)
        self.tbl_kv_ortaklar.verticalHeader().setVisible(False)
        self.tbl_kv_ortaklar.horizontalHeader().setSectionResizeMode(5, QtWidgets.QHeaderView.Stretch)
        ol.addWidget(self.tbl_kv_ortaklar)
        self.kv_ek_tabs.addTab(w_ortak, "Kurum Ortakları ve YK Bildirimi")
        w_not = QtWidgets.QWidget()
        nl = QtWidgets.QVBoxLayout(w_not)
        self.txt_ekler = QtWidgets.QPlainTextEdit("Bilanço, Gelir Tablosu ve Kesinti Yoluyla Ödenen Vergilere İlişkin Liste")
        nl.addWidget(self.txt_ekler)
        self.kv_ek_tabs.addTab(w_not, "Ayrıntılı Bilanço / Gelir Tablosu / Kesinti Listesi")
        ekl.addWidget(self.kv_ek_tabs, 1)
        self.tabs.addTab(t_ekler, "Ekler (F10)")

        t_ekb = QtWidgets.QWidget()
        ebl = QtWidgets.QVBoxLayout(t_ekb)
        self.txt_ek_bilgi = QtWidgets.QPlainTextEdit("Ek Açıklamalar")
        ebl.addWidget(self.txt_ek_bilgi)
        self.tabs.addTab(t_ekb, "Ek Bilgiler (F10)")

        self.tabs.setCurrentIndex(3)
        root.addWidget(self.tabs, 1)

        # Bağlantılar
        self.btn_kaydet.clicked.connect(lambda: self.save_beyanname(show_msg=True))
        self.btn_sil.clicked.connect(self._clear_all)
        self.btn_hazirla.clicked.connect(lambda: self.prepare_beyanname(show_msg=True))
        self.btn_muavin.clicked.connect(lambda: ZirveMizanDialog(self.repo, self.firma_id, parent=self).exec_())
        self.btn_mizan.clicked.connect(lambda: ZirveMizanDialog(self.repo, self.firma_id, parent=self).exec_())
        self.btn_xml.clicked.connect(self._export_xml_dialog)
        self.btn_pdf.clicked.connect(self._print_pdf)
        self.btn_kapat.clicked.connect(self.reject)

        QtWidgets.QShortcut(QtGui.QKeySequence("F2"), self, activated=lambda: self.save_beyanname(show_msg=True))
        QtWidgets.QShortcut(QtGui.QKeySequence("F6"), self, activated=lambda: self.prepare_beyanname(show_msg=True))
        QtWidgets.QShortcut(QtGui.QKeySequence("F11"), self, activated=self._export_xml_dialog)
        QtWidgets.QShortcut(QtGui.QKeySequence("Escape"), self, activated=self.reject)

        self._load_saved_or_prepare()

    def _kv_key(self) -> str:
        yil = int(self.cmb_yil.currentData() or QtCore.QDate.currentDate().year())
        return f"zirve_kurumlar_beyan_{self.firma_id}_{yil}"

    def _calc_uyumlu_indirim(self) -> None:
        ind = round(self.spn_hesaplanan_kv.value() * 0.05, 2)
        self.spn_vergi_indirimi.setValue(ind)
        self._update_nihai_only()

    def _update_nihai_only(self) -> None:
        baz = max(self.spn_hesaplanan_kv.value(), self.spn_asgari_kv.value())
        self.spn_nihai_kv.setValue(round(max(0.0, baz - self.spn_vergi_indirimi.value()), 2))

    def recalc_vergi(self) -> dict[str, float]:
        safi = round(max(0.0, self.spn_ticari_kar.value() + self.spn_kkeg.value() - self.spn_istisna.value()), 2)
        matrah = round(max(0.0, safi - self.spn_gecmis_zarar.value()), 2)
        oran = 0.30 if self.rb_oran_30.isChecked() else 0.25
        kv = round(matrah * oran, 2)
        asgari = round(safi * 0.10, 2)
        self.spn_safi_kazanc.setValue(safi)
        self.spn_kv_matrah.setValue(matrah)
        self.spn_hesaplanan_kv.setValue(kv)
        self.spn_asgari_kv.setValue(asgari)
        if hasattr(self, "lbl_kar_ilaveler_top"):
            kar_ilave = round(self.spn_ticari_kar.value() + self.spn_kkeg.value(), 2)
            self.lbl_kar_ilaveler_top.setText(f"Kar ve İlaveler Toplamı: {fmt_money(kar_ilave)} TL  |  Safi Kurum Kazancı: {fmt_money(safi)} TL")
        self._update_nihai_only()
        return {"matrah": matrah, "kv": kv, "nihai_kv": self.spn_nihai_kv.value()}

    def _load_saved_or_prepare(self) -> None:
        saved = _load_kv_json(self.repo, self._kv_key(), None)
        if isinstance(saved, dict):
            self.spn_ticari_kar.setValue(float(saved.get("ticari_kar") or 0.0))
            self.spn_kkeg.setValue(float(saved.get("kkeg") or 0.0))
            self.spn_istisna.setValue(float(saved.get("istisna") or 0.0))
            self.spn_gecmis_zarar.setValue(float(saved.get("gecmis_zarar") or 0.0))
            if float(saved.get("oran") or 0.25) >= 0.30:
                self.rb_oran_30.setChecked(True)
            else:
                self.rb_oran_25.setChecked(True)
            self.recalc_vergi()
        else:
            self.prepare_beyanname(show_msg=False)

    def prepare_beyanname(self, show_msg: bool = True) -> dict[str, float]:
        gelir = 0.0
        gider = 0.0
        for f in self.repo.list_faturalar(self.firma_id):
            tur = str(f.get("fatura_turu") or "").upper()
            mat = float(f.get("ara_toplam") or 0.0)
            if "ALIS" in tur:
                gider += mat
            else:
                gelir += mat
        for g in self.repo.list_isletme_kayitlari(self.firma_id, "GELIR"):
            gelir += float(g.get("matrah_tutar") or 0.0)
        for gd in self.repo.list_isletme_kayitlari(self.firma_id, "GIDER"):
            gider += float(gd.get("matrah_tutar") or 0.0)

        self.spn_ticari_kar.setValue(round(max(0.0, gelir - gider), 2))
        res = self.recalc_vergi()
        if show_msg and QtWidgets.QApplication.platformName() != "offscreen":
            QtWidgets.QMessageBox.information(
                self,
                "Kurumlar Vergisi",
                f"{self.cmb_yil.currentText()} dönemi beyannamesi hazırlandı.\nMatrah: {fmt_money(res['matrah'])} TL",
            )
        return res

    def save_beyanname(self, show_msg: bool = True) -> dict[str, Any]:
        data = {
            "yil": int(self.cmb_yil.currentData() or QtCore.QDate.currentDate().year()),
            "ticari_kar": round(self.spn_ticari_kar.value(), 2),
            "kkeg": round(self.spn_kkeg.value(), 2),
            "istisna": round(self.spn_istisna.value(), 2),
            "gecmis_zarar": round(self.spn_gecmis_zarar.value(), 2),
            "oran": 0.30 if self.rb_oran_30.isChecked() else 0.25,
            "matrah": round(self.spn_kv_matrah.value(), 2),
            "hesaplanan_kv": round(self.spn_hesaplanan_kv.value(), 2),
        }
        _save_kv_json(self.repo, self._kv_key(), data)
        if show_msg and QtWidgets.QApplication.platformName() != "offscreen":
            QtWidgets.QMessageBox.information(self, "Kaydedildi", f"{data['yil']} Kurumlar Vergisi Beyannamesi kaydedildi.")
        return data

    def build_xml_content(self) -> str:
        yil = int(self.cmb_yil.currentData() or QtCore.QDate.currentDate().year())
        return (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<beyanname kodVer="KURUMLAR_1010">\n'
            "  <genel>\n"
            f"    <yil>{yil}</yil>\n"
            f"    <vkn>{self.ed_vkn.text().strip()}</vkn>\n"
            f"    <unvan>{self.ed_unvan.text().strip()}</unvan>\n"
            "  </genel>\n"
            "  <vergiBildirimi>\n"
            f"    <safiKazanc>{self.spn_safi_kazanc.value():.2f}</safiKazanc>\n"
            f"    <matrah>{self.spn_kv_matrah.value():.2f}</matrah>\n"
            f"    <hesaplananKurumlarVergisi>{self.spn_hesaplanan_kv.value():.2f}</hesaplananKurumlarVergisi>\n"
            f"    <nihaiKurumlarVergisi>{self.spn_nihai_kv.value():.2f}</nihaiKurumlarVergisi>\n"
            "  </vergiBildirimi>\n"
            "</beyanname>\n"
        )

    def _export_xml_dialog(self) -> None:
        xml_txt = self.build_xml_content()
        path, _ = QtWidgets.QFileDialog.getSaveFileName(
            self, "Kurumlar Vergisi XML Kaydet", f"KV1010_{self.cmb_yil.currentText()}.xml", "XML (*.xml)"
        )
        if path:
            from pathlib import Path

            Path(path).write_text(xml_txt, encoding="utf-8")
            QtWidgets.QMessageBox.information(self, "XML", f"XML kaydedildi:\n{path}")

    def _print_pdf(self) -> None:
        from zirvepardus.ui.widgets import HtmlReportDialog, build_report_html

        govde = (
            f"<h3>Kurumlar Vergisi Beyannamesi (1010) — {self.cmb_yil.currentText()}</h3>"
            f"<p><b>Safi Kurum Kazancı:</b> {fmt_money(self.spn_safi_kazanc.value())} TL<br>"
            f"<b>Kurumlar Vergisi Matrahı:</b> {fmt_money(self.spn_kv_matrah.value())} TL<br>"
            f"<b>Hesaplanan Kurumlar Vergisi:</b> {fmt_money(self.spn_hesaplanan_kv.value())} TL<br>"
            f"<b>Nihai Kurumlar Vergisi:</b> {fmt_money(self.spn_nihai_kv.value())} TL</p>"
        )
        html = build_report_html(self._firma, "KURUMLAR VERGİSİ BEYANNAMESİ (1010)", self.cmb_yil.currentText(), govde)
        HtmlReportDialog("Kurumlar Vergisi (1010)", html, "kurumlar_1010.pdf", parent=self).exec_()

    def _clear_all(self) -> None:
        for spn in (self.spn_ticari_kar, self.spn_kkeg, self.spn_istisna, self.spn_gecmis_zarar, self.spn_vergi_indirimi):
            spn.setValue(0.0)
        self.recalc_vergi()


class ZirveKdv2BeyannamesiDialog(QtWidgets.QDialog):
    """Zirve 6 Sekmeli KDV-2 Vergi Sorumluları Beyannamesi (1015B)."""

    _AYLAR = [
        "OCAK", "ŞUBAT", "MART", "NİSAN", "MAYIS", "HAZİRAN",
        "TEMMUZ", "AĞUSTOS", "EYLÜL", "EKİM", "KASIM", "ARALIK",
    ]

    def __init__(
        self,
        repo: Repository,
        firma_id: int,
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self._firma = self.repo.get_firma(self.firma_id) or {}

        self.setWindowTitle("Katma Değer Vergisi 2 Beyannamesi (1015B)")
        self.resize(1080, 680)
        self.setModal(True)
        self.setStyleSheet(ZIRVE_FORM_DIALOG_QSS)

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(6)

        # Üst 2 Satırlı Metal Buton Barı
        top_grid = QtWidgets.QGridLayout()
        top_grid.setSpacing(4)
        self.btn_kaydet = zirve_metal_btn("Kaydet (F2)", text_color="#0F5132", min_h=24)
        self.btn_kod_tablo = zirve_metal_btn("Kod Tablosu Hazırla (F5)", min_h=24)
        self.btn_hazirla = zirve_metal_btn("Beyanname Hazırla (F9)", text_color="#1E3A8A", min_h=24)
        self.btn_xml = zirve_metal_btn("XML Dosya Oluştur (F11)", min_h=24)
        self.btn_yazdir = zirve_metal_btn("Yazdır (F12)", min_h=24)

        self.btn_sil = zirve_metal_btn("Sil (Ctrl+Del)", text_color="#8B0000", min_h=24)
        self.btn_kopyala = zirve_metal_btn("Kod Tablosu Kopyala (F7)", min_h=24)
        self.btn_muavin = zirve_metal_btn("Muavin (F4)", min_h=24)
        self.btn_mizan = zirve_metal_btn("Mizan (Alt+M)", min_h=24)
        self.btn_xml_sil = zirve_metal_btn("XML Dosya Sil", min_h=24)
        self.btn_kapat = zirve_metal_btn("Kapat (Esc)", text_color="#8B0000", min_h=24)

        for c, b in enumerate([self.btn_kaydet, self.btn_kod_tablo, self.btn_hazirla, self.btn_xml, self.btn_yazdir]):
            top_grid.addWidget(b, 0, c)
        top_grid.addWidget(self.btn_sil, 1, 0)
        top_grid.addWidget(self.btn_kopyala, 1, 1)
        hb_mid = QtWidgets.QHBoxLayout()
        hb_mid.setSpacing(4)
        hb_mid.addWidget(self.btn_muavin, 1)
        hb_mid.addWidget(self.btn_mizan, 1)
        top_grid.addLayout(hb_mid, 1, 2)
        top_grid.addWidget(self.btn_xml_sil, 1, 3)
        top_grid.addWidget(self.btn_kapat, 1, 4)
        root.addLayout(top_grid)

        # Dönem ve Başlık (Hazırlanmış Dönemler + KDV-2 Ayı + Firma + SMS/PDF)
        info_bar = QtWidgets.QHBoxLayout()
        info_bar.setSpacing(8)
        info_bar.addWidget(zirve_field_label("Hazırlanmış\nKDV-2 Bey.\nDönemleri", "black"))
        self.lst_hazir_donemler = QtWidgets.QListWidget()
        self.lst_hazir_donemler.setFixedSize(160, 44)
        self.lst_hazir_donemler.itemClicked.connect(self._on_hazir_donem_clicked)
        info_bar.addWidget(self.lst_hazir_donemler)

        mid_col = QtWidgets.QVBoxLayout()
        mid_col.setSpacing(2)
        self.btn_tablo3_gec = zirve_metal_btn("Tevkifat Tablo 3 Kısmına Geç", min_h=20)
        self.btn_tablo3_gec.clicked.connect(lambda: self.tabs.setCurrentIndex(2))
        mid_col.addWidget(self.btn_tablo3_gec)
        ay_row = QtWidgets.QHBoxLayout()
        ay_row.addWidget(zirve_field_label("KDV-2 Ayı (F3):", "blue"))
        self.cmb_ay = QtWidgets.QComboBox()
        for idx, ay in enumerate(self._AYLAR, 1):
            self.cmb_ay.addItem(ay, idx)
        self.cmb_ay.setCurrentIndex(max(0, min(11, QtCore.QDate.currentDate().month() - 1)))
        self.cmb_ay.currentIndexChanged.connect(self._load_saved)
        ay_row.addWidget(self.cmb_ay)
        mid_col.addLayout(ay_row)
        info_bar.addLayout(mid_col)

        info_bar.addWidget(zirve_field_label("Firma Tanıtıcı Adı (F8):", "blue"))
        self.ed_firma = QtWidgets.QLineEdit(
            f"{self._firma.get('kisa_kod', '')} - {self._firma.get('unvan', '')}".strip(" -")
        )
        self.ed_firma.setReadOnly(True)
        info_bar.addWidget(self.ed_firma, 1)

        self.btn_sms = zirve_metal_btn("SMS", min_h=22)
        self.btn_pdf_bey = zirve_metal_btn("PDF Bey.", min_h=22)
        self.btn_pdf_tah = zirve_metal_btn("PDF Tah.", min_h=22)
        for b_sm in (self.btn_sms, self.btn_pdf_bey, self.btn_pdf_tah):
            b_sm.setFixedWidth(78)
            info_bar.addWidget(b_sm)

        self.chk_bos_beyan = QtWidgets.QCheckBox("Beyan Edilecek Bilgi Bulunmamaktadır.")
        self.chk_bos_beyan.setStyleSheet("color: #8B0000; font-weight: bold;")
        info_bar.addWidget(self.chk_bos_beyan)
        root.addLayout(info_bar)

        lbl_banner = QtWidgets.QLabel("KATMA DEĞER VERGİSİ BEYANNAMESİ (Vergi Sorumluları İçin)   1015B")
        lbl_banner.setAlignment(QtCore.Qt.AlignCenter)
        lbl_banner.setStyleSheet("font-size: 13px; font-weight: bold; color: #1E3A8A;")
        root.addWidget(lbl_banner)

        # 6 Sekmeli Yapı
        self.tabs = QtWidgets.QTabWidget()
        self.tabs.setUsesScrollButtons(False)

        t_gen = QtWidgets.QWidget()
        gf = QtWidgets.QFormLayout(t_gen)
        self.ed_vkn = QtWidgets.QLineEdit(str(self._firma.get("vergi_no", "") or ""))
        self.ed_unvan = QtWidgets.QLineEdit(str(self._firma.get("unvan", "") or ""))
        gf.addRow("Vergi Kimlik / TC No:", self.ed_vkn)
        gf.addRow("Ünvanı:", self.ed_unvan)
        self.tabs.addTab(t_gen, "Genel Bilgiler (F10)")

        t_tam = QtWidgets.QWidget()
        tl = QtWidgets.QVBoxLayout(t_tam)
        tl.setSpacing(6)

        grp_tam = QtWidgets.QGroupBox("TAM TEVKİFAT UYGULANAN İŞLEMLERE AİT BİLDİRİM")
        gtl = QtWidgets.QHBoxLayout(grp_tam)
        self.spn_tam_matrah = QtWidgets.QDoubleSpinBox()
        self.spn_tam_matrah.setRange(0.0, 999_999_999.0)
        self.spn_tam_matrah.valueChanged.connect(self.recalc_totals)
        self.spn_tam_vergi = QtWidgets.QDoubleSpinBox()
        self.spn_tam_vergi.setRange(0.0, 999_999_999.0)
        self.spn_tam_vergi.valueChanged.connect(self.recalc_totals)
        gtl.addWidget(zirve_field_label("Tam Tevkifat Matrah Toplamı:", "blue"))
        gtl.addWidget(self.spn_tam_matrah)
        gtl.addWidget(zirve_field_label("Tam Tevkifat Vergi Toplamı:", "blue"))
        gtl.addWidget(self.spn_tam_vergi)
        gtl.addStretch(1)
        tl.addWidget(grp_tam)

        bar_kes = QtWidgets.QHBoxLayout()
        bar_kes.addWidget(zirve_field_label("KATMA DEĞER VERGİSİ KESİNTİSİ YAPILAN MÜKELLEFLERE AİT BİLDİRİM", "blue"))
        bar_kes.addStretch(1)
        self.btn_oto_doldur = zirve_metal_btn("Otomatik Doldur (Ctrl+F10)", min_h=23)
        self.btn_satir_ekle = zirve_metal_btn("+ Satır Ekle", text_color="#0F5132", min_h=23)
        self.btn_tablo_bosalt = zirve_metal_btn("Tabloyu Boşalt", text_color="#8B0000", min_h=23)
        self.btn_oto_doldur.clicked.connect(self.prepare_from_faturalar)
        self.btn_satir_ekle.clicked.connect(self._open_add_kesinti_dialog)
        self.btn_tablo_bosalt.clicked.connect(self._clear_kesintiler)
        bar_kes.addWidget(self.btn_oto_doldur)
        bar_kes.addWidget(self.btn_satir_ekle)
        bar_kes.addWidget(self.btn_tablo_bosalt)
        tl.addLayout(bar_kes)

        self.tbl_kesinti = QtWidgets.QTableWidget(0, 7)
        self.tbl_kesinti.setHorizontalHeaderLabels(
            ["TC / Vergi Kimlik No", "Satıcı Ünvanı", "Vergiye Tabi Matrah", "KDV Oranı (%)", "Tevkifat Oranı", "Tevkif Edilen KDV", "Ödeme Türü"]
        )
        self.tbl_kesinti.setStyleSheet(ZIRVE_BLUE_GRID_CSS)
        self.tbl_kesinti.verticalHeader().setVisible(False)
        self.tbl_kesinti.horizontalHeader().setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
        self.tbl_kesinti.setColumnWidth(0, 140)
        self.tbl_kesinti.setColumnWidth(2, 135)
        self.tbl_kesinti.setColumnWidth(5, 135)
        tl.addWidget(self.tbl_kesinti, 1)
        sum_form = QtWidgets.QFormLayout()
        sum_form.setSpacing(4)
        self.lbl_tamami_matrah = QtWidgets.QLabel("0,00 TL")
        self.lbl_tamami_tevkif = QtWidgets.QLabel("0,00 TL")
        self.lbl_tamami_odenecek = QtWidgets.QLabel("0,00 TL")
        self.lbl_tamami_odenecek.setStyleSheet("font-weight: bold; color: #8B0000;")
        sum_form.addRow("Toplam KDV Matrahı (14+28):", self.lbl_tamami_matrah)
        sum_form.addRow("Tevkif Edilen KDV Toplamı (15+29):", self.lbl_tamami_tevkif)
        sum_form.addRow("Ödenmesi Gereken KDV (31+32):", self.lbl_tamami_odenecek)
        tl.addLayout(sum_form)
        self.tabs.addTab(t_tam, "Tamamı (F10)")

        t_sat = QtWidgets.QWidget()
        sl = QtWidgets.QVBoxLayout(t_sat)
        sl.addWidget(QtWidgets.QLabel("Kesinti yapılan satıcı listesi Tamamı sekmesindeki bildirim tablosu ile senkronizedir."))
        sl.addStretch(1)
        self.tabs.addTab(t_sat, "Kesinti Yapılan Satıcılar (F10)")

        t_vrg = QtWidgets.QWidget()
        vf = QtWidgets.QFormLayout(t_vrg)
        self.lbl_kismi_tevkif = QtWidgets.QLabel("0,00 TL")
        self.lbl_odenecek_kdv2 = QtWidgets.QLabel("0,00 TL")
        self.lbl_odenecek_kdv2.setStyleSheet("font-weight: bold; font-size: 13px; color: #8B0000;")
        vf.addRow("Kısmi Tevkifat Kesinti Toplamı:", self.lbl_kismi_tevkif)
        vf.addRow("Ödenmesi Gereken KDV-2 (31+32):", self.lbl_odenecek_kdv2)
        self.tabs.addTab(t_vrg, "Vergi Bildirimi (F10)")

        t_duz = QtWidgets.QWidget()
        df = QtWidgets.QFormLayout(t_duz)
        df.addRow("Beyannameyi Düzenleyen:", QtWidgets.QLineEdit("SMMM / YETKİLİ"))
        self.tabs.addTab(t_duz, "Düzenleme Bilgileri (F10)")

        t_ek = QtWidgets.QWidget()
        ef = QtWidgets.QVBoxLayout(t_ek)
        ef.addWidget(QtWidgets.QPlainTextEdit("117 Seri Nolu KDV Tebliği Tevkifat Ekleri"))
        self.tabs.addTab(t_ek, "Ekler")

        self.tabs.setCurrentIndex(1)
        root.addWidget(self.tabs, 1)

        self.btn_kaydet.clicked.connect(lambda: self.save_beyanname(show_msg=True))
        self.btn_hazirla.clicked.connect(self.prepare_from_faturalar)
        self.btn_kod_tablo.clicked.connect(self.prepare_from_faturalar)
        self.btn_muavin.clicked.connect(lambda: ZirveMizanDialog(self.repo, self.firma_id, parent=self).exec_())
        self.btn_mizan.clicked.connect(lambda: ZirveMizanDialog(self.repo, self.firma_id, parent=self).exec_())
        self.btn_xml.clicked.connect(self._export_xml_dialog)
        self.btn_sil.clicked.connect(self._clear_kesintiler)
        self.btn_kapat.clicked.connect(self.reject)

        QtWidgets.QShortcut(QtGui.QKeySequence("F2"), self, activated=lambda: self.save_beyanname(show_msg=True))
        QtWidgets.QShortcut(QtGui.QKeySequence("F11"), self, activated=self._export_xml_dialog)
        QtWidgets.QShortcut(QtGui.QKeySequence("Escape"), self, activated=self.reject)

        self._rows: list[dict[str, Any]] = []
        self._load_saved()
        self._refresh_hazir_donemler()

    def _kv_key(self) -> str:
        ay = int(self.cmb_ay.currentData() or 1)
        return f"zirve_kdv2_beyan_{self.firma_id}_{ay:02d}"

    @staticmethod
    def _parse_tevkifat_ratio(ratio_str: str) -> float:
        s = str(ratio_str or "").strip()
        if "/" in s:
            parts = s.split("/", 1)
            try:
                num = float(parts[0].strip())
                den = float(parts[1].strip())
                return num / den if den > 0 else 0.0
            except ValueError:
                return 0.0
        try:
            return float(s)
        except ValueError:
            return 0.0

    def add_kesinti_row(
        self,
        vkn: str,
        unvan: str,
        matrah: float,
        kdv_oran: float = 20.0,
        tevkifat_oran: str = "9/10",
        odeme_turu: str = "117 Tebliğ",
    ) -> dict[str, Any]:
        oran = self._parse_tevkifat_ratio(tevkifat_oran)
        tevkif_kdv = round(float(matrah) * (float(kdv_oran) / 100.0) * oran, 2)
        row = {
            "vkn": vkn.strip(),
            "unvan": unvan.strip(),
            "matrah": round(float(matrah), 2),
            "kdv_oran": float(kdv_oran),
            "tevkifat_oran": tevkifat_oran.strip(),
            "tevkif_kdv": tevkif_kdv,
            "odeme_turu": odeme_turu.strip(),
        }
        self._rows.append(row)
        self.recalc_totals()
        return row

    def recalc_totals(self) -> float:
        self.tbl_kesinti.setRowCount(len(self._rows))
        kismi_top = 0.0
        for r_i, r in enumerate(self._rows):
            kismi_top += float(r.get("tevkif_kdv") or 0.0)
            vals = [
                str(r.get("vkn", "")),
                str(r.get("unvan", "")),
                fmt_money(float(r.get("matrah") or 0.0)),
                f"{float(r.get('kdv_oran') or 0.0):.0f}",
                str(r.get("tevkifat_oran", "")),
                fmt_money(float(r.get("tevkif_kdv") or 0.0)),
                str(r.get("odeme_turu", "")),
            ]
            for c_i, val in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(val)
                if c_i in (2, 3, 5):
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                self.tbl_kesinti.setItem(r_i, c_i, it)

        toplam = round(kismi_top + float(self.spn_tam_vergi.value()), 2)
        matrah_top = round(sum(float(r.get("matrah") or 0.0) for r in self._rows) + float(self.spn_tam_matrah.value()), 2)
        self.lbl_kismi_tevkif.setText(f"{fmt_money(kismi_top)} TL")
        self.lbl_odenecek_kdv2.setText(f"{fmt_money(toplam)} TL")
        if hasattr(self, "lbl_tamami_matrah"):
            self.lbl_tamami_matrah.setText(f"{fmt_money(matrah_top)} TL")
            self.lbl_tamami_tevkif.setText(f"{fmt_money(toplam)} TL")
            self.lbl_tamami_odenecek.setText(f"{fmt_money(toplam)} TL")
        return toplam

    def _refresh_hazir_donemler(self) -> None:
        if not hasattr(self, "lst_hazir_donemler"):
            return
        self.lst_hazir_donemler.clear()
        for idx, ay in enumerate(self._AYLAR, 1):
            saved = _load_kv_json(self.repo, f"zirve_kdv2_beyan_{self.firma_id}_{idx:02d}", None)
            if isinstance(saved, dict):
                it = QtWidgets.QListWidgetItem(ay)
                it.setData(QtCore.Qt.UserRole, idx)
                self.lst_hazir_donemler.addItem(it)

    def _on_hazir_donem_clicked(self, item: QtWidgets.QListWidgetItem) -> None:
        ay = int(item.data(QtCore.Qt.UserRole) or 1)
        idx = self.cmb_ay.findData(ay)
        if idx >= 0:
            self.cmb_ay.setCurrentIndex(idx)

    def _load_saved(self) -> None:
        saved = _load_kv_json(self.repo, self._kv_key(), None)
        if isinstance(saved, dict):
            self._rows = list(saved.get("rows") or [])
            self.spn_tam_matrah.setValue(float(saved.get("tam_matrah") or 0.0))
            self.spn_tam_vergi.setValue(float(saved.get("tam_vergi") or 0.0))
        else:
            self._rows = []
            self.spn_tam_matrah.setValue(0.0)
            self.spn_tam_vergi.setValue(0.0)
        self.recalc_totals()

    def prepare_from_faturalar(self) -> None:
        self._rows = []
        for f in self.repo.list_faturalar(self.firma_id):
            if "ALIS" in str(f.get("fatura_turu") or "").upper() and float(f.get("kdv_toplam") or 0.0) > 0:
                self.add_kesinti_row(
                    vkn="1111111111",
                    unvan=str(f.get("cari_unvan") or "TEDARİKÇİ"),
                    matrah=float(f.get("ara_toplam") or 0.0),
                    kdv_oran=20.0,
                    tevkifat_oran="9/10",
                )
        self.recalc_totals()

    def _open_add_kesinti_dialog(self) -> None:
        dlg = QtWidgets.QDialog(self)
        dlg.setWindowTitle("KDV-2 Kesinti Satırı Ekle")
        dlg.setStyleSheet(ZIRVE_FORM_DIALOG_QSS)
        fl = QtWidgets.QFormLayout(dlg)
        ed_vkn = QtWidgets.QLineEdit("1234567890")
        ed_unvan = QtWidgets.QLineEdit()
        spn_mat = QtWidgets.QDoubleSpinBox()
        spn_mat.setRange(0.0, 999_999_999.0)
        spn_mat.setValue(10000.0)
        cmb_tev = QtWidgets.QComboBox()
        cmb_tev.addItems(["9/10", "7/10", "5/10", "3/10", "2/10"])
        fl.addRow("TC / Vergi Kimlik No:", ed_vkn)
        fl.addRow("Satıcı Ünvanı:", ed_unvan)
        fl.addRow("Matrah (TL):", spn_mat)
        fl.addRow("Tevkifat Oranı:", cmb_tev)
        b_ok = zirve_metal_btn("Ekle", text_color="#0F5132", min_h=24)
        b_ok.clicked.connect(dlg.accept)
        fl.addRow(b_ok)
        if dlg.exec_() == QtWidgets.QDialog.Accepted and ed_unvan.text().strip():
            self.add_kesinti_row(ed_vkn.text(), ed_unvan.text(), spn_mat.value(), 20.0, cmb_tev.currentText())

    def _clear_kesintiler(self) -> None:
        self._rows = []
        self.spn_tam_matrah.setValue(0.0)
        self.spn_tam_vergi.setValue(0.0)
        self.recalc_totals()

    def save_beyanname(self, show_msg: bool = True) -> dict[str, Any]:
        toplam = self.recalc_totals()
        data = {
            "ay": int(self.cmb_ay.currentData() or 1),
            "tam_matrah": round(self.spn_tam_matrah.value(), 2),
            "tam_vergi": round(self.spn_tam_vergi.value(), 2),
            "toplam_kdv2": toplam,
            "rows": self._rows,
        }
        _save_kv_json(self.repo, self._kv_key(), data)
        self._refresh_hazir_donemler()
        if show_msg and QtWidgets.QApplication.platformName() != "offscreen":
            QtWidgets.QMessageBox.information(self, "Kaydedildi", f"{self.cmb_ay.currentText()} KDV-2 Beyannamesi kaydedildi.")
        return data

    def build_xml_content(self) -> str:
        toplam = self.recalc_totals()
        ay = int(self.cmb_ay.currentData() or 1)
        return (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<beyanname kodVer="KDV2_1015B">\n'
            "  <genel>\n"
            f"    <ay>{ay:02d}</ay>\n"
            f"    <vkn>{self.ed_vkn.text().strip()}</vkn>\n"
            f"    <unvan>{self.ed_unvan.text().strip()}</unvan>\n"
            "  </genel>\n"
            "  <vergiBildirimi>\n"
            f"    <odenecekKdv2>{toplam:.2f}</odenecekKdv2>\n"
            "  </vergiBildirimi>\n"
            "</beyanname>\n"
        )

    def _export_xml_dialog(self) -> None:
        xml_txt = self.build_xml_content()
        path, _ = QtWidgets.QFileDialog.getSaveFileName(
            self, "KDV-2 XML Kaydet", f"KDV2_1015B_{int(self.cmb_ay.currentData() or 1):02d}.xml", "XML (*.xml)"
        )
        if path:
            from pathlib import Path

            Path(path).write_text(xml_txt, encoding="utf-8")
            QtWidgets.QMessageBox.information(self, "XML", f"KDV-2 XML kaydedildi:\n{path}")
















class ZirveMuhsgkBeyannamesiDialog(QtWidgets.QDialog):
    """Zirve 8 Sekmeli Muhtasar ve Prim Hizmet Beyannamesi (1003A)."""

    _AYLAR = [
        "OCAK", "ŞUBAT", "MART", "NİSAN", "MAYIS", "HAZİRAN",
        "TEMMUZ", "AĞUSTOS", "EYLÜL", "EKİM", "KASIM", "ARALIK",
    ]

    def __init__(
        self,
        repo: Repository,
        firma_id: int,
        ay: int | None = None,
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self._firma = self.repo.get_firma(self.firma_id) or {}
        self._stopaj_rows: list[dict[str, Any]] = []
        self._sgk_rows: list[dict[str, Any]] = []

        self.setWindowTitle("Muhtasar Beyanname (1003A)")
        self.resize(1180, 740)
        self.setModal(True)
        self.setStyleSheet(ZIRVE_FORM_DIALOG_QSS)

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(6)

        # Üst 2 Satır x 6 Sütun Metal Buton Barı (muhsgk/f2.png)
        top_grid = QtWidgets.QGridLayout()
        top_grid.setSpacing(4)
        self.btn_kaydet = zirve_metal_btn("Kaydet (F2)", text_color="#0F5132", min_h=24)
        self.btn_muavin = zirve_metal_btn("Muavin (F4)", min_h=24)
        self.btn_kod_tablo = zirve_metal_btn("Kod Tablosu Hazırla (F5)", min_h=24)
        self.btn_hazirla = zirve_metal_btn("Beyanname Hazırla (F9)", min_h=24, primary_blue=True)
        self.btn_xml = zirve_metal_btn("XML Dosya Oluştur (F11)", min_h=24)
        self.btn_yazdir = zirve_metal_btn("Yazdır (F12)", min_h=24)

        self.btn_sil = zirve_metal_btn("Sil (Ctrl+Del)", text_color="#8B0000", min_h=24)
        self.btn_mizan = zirve_metal_btn("Mizan (Alt+M)", min_h=24)
        self.btn_kopyala = zirve_metal_btn("Önceki Döneme Ait Beyannameyi Kopyala (F7)", min_h=24)
        self.btn_xml_sil = zirve_metal_btn("XML Dosya Sil", min_h=24)
        self.btn_kapat = zirve_metal_btn("Kapat (Esc)", text_color="#8B0000", min_h=24)

        for c, b in enumerate([self.btn_kaydet, self.btn_muavin, self.btn_kod_tablo, self.btn_hazirla, self.btn_xml, self.btn_yazdir]):
            top_grid.addWidget(b, 0, c)
        top_grid.addWidget(self.btn_sil, 1, 0)
        top_grid.addWidget(self.btn_mizan, 1, 1)
        top_grid.addWidget(self.btn_kopyala, 1, 2, 1, 2)
        top_grid.addWidget(self.btn_xml_sil, 1, 4)
        top_grid.addWidget(self.btn_kapat, 1, 5)
        root.addLayout(top_grid)

        # Üst Bilgi Şeridi (Hazırlanmış Dönemler + Çalışma Ayı + Firma + SMS/PDF + Merkez/Şubeler)
        info_bar = QtWidgets.QHBoxLayout()
        info_bar.setSpacing(8)
        info_bar.addWidget(zirve_field_label("Hazırlanmış\nMuhtasar\nBey.Dönemleri", "black"))
        self.lst_hazir_donemler = QtWidgets.QListWidget()
        self.lst_hazir_donemler.setFixedSize(155, 48)
        self.lst_hazir_donemler.itemClicked.connect(self._on_hazir_donem_clicked)
        info_bar.addWidget(self.lst_hazir_donemler)

        mid_col = QtWidgets.QVBoxLayout()
        mid_col.setSpacing(2)
        top_mid = QtWidgets.QHBoxLayout()
        self.btn_stopaj_gec = zirve_metal_btn("Stopaj Tablosu Kısmına Geç", min_h=20)
        self.btn_stopaj_gec.clicked.connect(lambda: self.tabs.setCurrentIndex(1))
        top_mid.addStretch(1)
        top_mid.addWidget(self.btn_stopaj_gec)
        top_mid.addStretch(1)
        mid_col.addLayout(top_mid)

        bot_mid = QtWidgets.QHBoxLayout()
        bot_mid.setSpacing(6)
        bot_mid.addWidget(zirve_field_label("Çalışma Ayı / Ayları (F3):", "blue"))
        self.cmb_ay = QtWidgets.QComboBox()
        for idx, ay_ad in enumerate(self._AYLAR, 1):
            self.cmb_ay.addItem(ay_ad, idx)
        hedef_ay = ay or QtCore.QDate.currentDate().month()
        self.cmb_ay.setCurrentIndex(max(0, min(11, int(hedef_ay) - 1)))
        self.cmb_ay.currentIndexChanged.connect(self._load_saved_or_prepare)
        bot_mid.addWidget(self.cmb_ay)

        bot_mid.addWidget(zirve_field_label("Firma Tanıtıcı Adı (F8):", "blue"))
        self.ed_firma = QtWidgets.QLineEdit(
            f"{self._firma.get('kisa_kod', '')} - {self._firma.get('unvan', '')}".strip(" -")
        )
        self.ed_firma.setReadOnly(True)
        bot_mid.addWidget(self.ed_firma, 1)
        mid_col.addLayout(bot_mid)
        info_bar.addLayout(mid_col, 1)

        right_btns = QtWidgets.QVBoxLayout()
        right_btns.setSpacing(2)
        self.btn_nasil = zirve_metal_btn("Muh-Sgk Nasıl Yapılır?", text_color="#7E22CE", min_h=20)
        right_btns.addWidget(self.btn_nasil)
        hb_pdf = QtWidgets.QHBoxLayout()
        hb_pdf.setSpacing(3)
        self.btn_sms = zirve_metal_btn("SMS", min_h=20)
        self.btn_pdf_bey = zirve_metal_btn("PDF Bey.", min_h=20)
        self.btn_pdf_tah = zirve_metal_btn("PDF Tah.", min_h=20)
        for b_sm in (self.btn_sms, self.btn_pdf_bey, self.btn_pdf_tah):
            b_sm.setFixedWidth(78)
            hb_pdf.addWidget(b_sm)
        right_btns.addLayout(hb_pdf)
        info_bar.addLayout(right_btns)

        sube_col = QtWidgets.QVBoxLayout()
        sube_col.setSpacing(2)
        sube_col.addWidget(zirve_field_label("Firmanın Merkez ve Şubeleri", "black"))
        self.lst_subeler = QtWidgets.QListWidget()
        self.lst_subeler.setFixedSize(160, 34)
        self.lst_subeler.addItem("1 - MERKEZ")
        self.lst_subeler.setCurrentRow(0)
        sube_col.addWidget(self.lst_subeler)
        info_bar.addLayout(sube_col)
        root.addLayout(info_bar)

        # 8 Sekme (muhsgk/f2.png)
        self.tabs = QtWidgets.QTabWidget()
        self.tabs.setUsesScrollButtons(False)

        # 1. Genel Bilgiler (F10)
        t_gen = QtWidgets.QWidget()
        gl = QtWidgets.QFormLayout(t_gen)
        gl.setContentsMargins(14, 12, 14, 12)
        gl.setSpacing(7)
        self.ed_vd = QtWidgets.QLineEdit(str(self._firma.get("vergi_dairesi", "") or ""))
        self.ed_il_ilce = QtWidgets.QLineEdit(str(self._firma.get("il_ilce", "ANKARA - ÇANKAYA") or ""))
        self.ed_vkn = QtWidgets.QLineEdit(str(self._firma.get("vergi_no", "") or self._firma.get("tc_kimlik_no", "") or ""))
        self.ed_unvan = QtWidgets.QLineEdit(str(self._firma.get("unvan", "") or ""))
        self.ed_tsicil = QtWidgets.QLineEdit(str(self._firma.get("ticaret_sicil_no", "") or ""))
        self.ed_eposta = QtWidgets.QLineEdit(str(self._firma.get("eposta", "") or ""))
        self.ed_tel = QtWidgets.QLineEdit(str(self._firma.get("telefon", "") or ""))
        w_per = QtWidgets.QWidget()
        hp = QtWidgets.QHBoxLayout(w_per)
        hp.setContentsMargins(0, 0, 0, 0)
        self.rb_aylik = QtWidgets.QRadioButton("Aylık")
        self.rb_uc_aylik = QtWidgets.QRadioButton("Üç Aylık")
        self.rb_aylik.setChecked(True)
        hp.addWidget(self.rb_aylik)
        hp.addWidget(self.rb_uc_aylik)
        gl.addRow("Vergi Dairesi Müdürlüğü:", self.ed_vd)
        gl.addRow("İl - İlçe:", self.ed_il_ilce)
        gl.addRow("Beyanname Dönem Tipi:", w_per)
        gl.addRow("Vergi Kimlik No (TCKN):", self.ed_vkn)
        gl.addRow("Soyadı (Ünvanı):", self.ed_unvan)
        gl.addRow("Ticaret Sicil No:", self.ed_tsicil)
        gl.addRow("E-Posta Adresi:", self.ed_eposta)
        gl.addRow("Telefon No:", self.ed_tel)
        self.tabs.addTab(t_gen, "Genel Bilgiler (F10)")

        # 2. Tamamı (F10) - 1003A Resmi Form
        t_tam = QtWidgets.QWidget()
        tl = QtWidgets.QVBoxLayout(t_tam)
        tl.setContentsMargins(10, 8, 10, 8)
        tl.setSpacing(6)

        hdr_row = QtWidgets.QHBoxLayout()
        hdr_text = QtWidgets.QLabel(
            "MUHTASAR VE PRİM HİZMET BEYANNAMESİ\n"
            "(GVK'nın 94 üncü ve Geçici 67 nci Maddeleri, KVK'nın 15 inci ve 30 uncu Maddeleri ile\n"
            "Damga Vergisi Kanununun 19 uncu ve 23 üncü Maddelerine Göre Yapılan Tevkifatlar için)"
        )
        hdr_text.setAlignment(QtCore.Qt.AlignCenter)
        hdr_text.setStyleSheet("font-size: 11px; font-weight: bold; color: #C2410C;")
        hdr_row.addWidget(hdr_text, 1)
        lbl_1003a = QtWidgets.QLabel("1003A")
        lbl_1003a.setStyleSheet("font-size: 24px; font-weight: bold; color: #EA580C; padding-right: 16px;")
        hdr_row.addWidget(lbl_1003a)
        tl.addLayout(hdr_row)

        lbl_mv = QtWidgets.QLabel("MATRAH VE VERGİ BİLDİRİMİ")
        lbl_mv.setAlignment(QtCore.Qt.AlignCenter)
        lbl_mv.setStyleSheet("background: #E2E8F0; border: 1px solid #94A3B8; font-weight: bold; padding: 2px;")
        tl.addWidget(lbl_mv)

        self.tbl_matrah_vergi = QtWidgets.QTableWidget(0, 3)
        self.tbl_matrah_vergi.setHorizontalHeaderLabels(
            ["ÖDEMELERİN TÜR KODU (*)", "ÖDEMELERİN GAYRİSAFİ TUTARI", "GELİR VERGİSİ KESİNTİSİ TUTARI"]
        )
        self.tbl_matrah_vergi.setStyleSheet(ZIRVE_BLUE_GRID_CSS)
        self.tbl_matrah_vergi.verticalHeader().setVisible(False)
        self.tbl_matrah_vergi.horizontalHeader().setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
        self.tbl_matrah_vergi.horizontalHeader().setSectionResizeMode(2, QtWidgets.QHeaderView.Stretch)
        self.tbl_matrah_vergi.setColumnWidth(0, 210)
        tl.addWidget(self.tbl_matrah_vergi, 1)

        self.lbl_tamami_toplam = QtWidgets.QLabel("TOPLAM (a) Gayrisafi: 0,00 TL   |   (b) Gelir Vergisi Kesintisi: 0,00 TL")
        self.lbl_tamami_toplam.setStyleSheet("font-weight: bold; color: #8B0000; background: #F8FAFC; padding: 4px; border: 1px solid #CBD5E1;")
        tl.addWidget(self.lbl_tamami_toplam)
        self.tabs.addTab(t_tam, "Tamamı (F10)")

        # 3. Vergiye Tabi İşlemler (F10)
        t_vti = QtWidgets.QWidget()
        vl = QtWidgets.QVBoxLayout(t_vti)
        v_bar = QtWidgets.QHBoxLayout()
        v_bar.addWidget(zirve_field_label("Ödeme Tür Kodu & Stopaj Satırları", "blue"))
        v_bar.addStretch(1)
        self.btn_stopaj_ekle = zirve_metal_btn("+ Satır Ekle", text_color="#0F5132", min_h=22)
        self.btn_stopaj_sil = zirve_metal_btn("Tabloyu Boşalt", text_color="#8B0000", min_h=22)
        self.btn_stopaj_ekle.clicked.connect(self._open_add_stopaj_dialog)
        self.btn_stopaj_sil.clicked.connect(self._clear_stopaj)
        v_bar.addWidget(self.btn_stopaj_ekle)
        v_bar.addWidget(self.btn_stopaj_sil)
        vl.addLayout(v_bar)

        self.tbl_vergi_islem = QtWidgets.QTableWidget(0, 4)
        self.tbl_vergi_islem.setHorizontalHeaderLabels(["Tür Kodu", "Açıklama", "Gayrisafi Tutar (TL)", "GV Kesintisi (TL)"])
        self.tbl_vergi_islem.setStyleSheet(ZIRVE_BLUE_GRID_CSS)
        self.tbl_vergi_islem.verticalHeader().setVisible(False)
        self.tbl_vergi_islem.horizontalHeader().setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
        vl.addWidget(self.tbl_vergi_islem, 1)
        self.tabs.addTab(t_vti, "Vergiye Tabi İşlemler (F10)")

        # 4. Ödemeler (F10)
        t_ode = QtWidgets.QWidget()
        ol = QtWidgets.QVBoxLayout(t_ode)
        self.tbl_odemeler = QtWidgets.QTableWidget(0, 5)
        self.tbl_odemeler.setHorizontalHeaderLabels(["VKN / TCKN", "Ad Soyad / Ünvan", "Tür Kodu", "Gayrisafi Tutar", "Kesinti Tutarı"])
        self.tbl_odemeler.setStyleSheet(ZIRVE_BLUE_GRID_CSS)
        self.tbl_odemeler.verticalHeader().setVisible(False)
        self.tbl_odemeler.horizontalHeader().setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
        ol.addWidget(self.tbl_odemeler, 1)
        self.tabs.addTab(t_ode, "Ödemeler (F10)")

        # 5. Vergi Bildirimi (F10) - ÇALIŞAN BİLGİLERİ + TAHAKKUKA ESAS İCMAL CETVELİ (muhsgk/f3.png)
        t_vb = QtWidgets.QWidget()
        vbl = QtWidgets.QVBoxLayout(t_vb)
        vbl.setSpacing(8)
        lbl_cb = QtWidgets.QLabel("ÇALIŞAN BİLGİLERİ")
        lbl_cb.setAlignment(QtCore.Qt.AlignCenter)
        lbl_cb.setStyleSheet("background: #E2E8F0; border: 1px solid #94A3B8; font-weight: bold; padding: 2px;")
        vbl.addWidget(lbl_cb)

        self.tbl_calisan_bilgi = QtWidgets.QTableWidget(2, 9)
        self.tbl_calisan_bilgi.setHorizontalHeaderLabels([
            "Çalışan Bilgisi", "Toplam Çalışan", "GV Muaf / İstisna", "SGK Muaf / İstisna",
            "GV Matrahı Top.", "Asg. Ücr. İst. GV", "GV Kesintisi Top.", "Asg. Ücr. İst. DV", "DV Kesintisi Top."
        ])
        self.tbl_calisan_bilgi.setStyleSheet(ZIRVE_BLUE_GRID_CSS)
        self.tbl_calisan_bilgi.verticalHeader().setVisible(False)
        self.tbl_calisan_bilgi.horizontalHeader().setSectionResizeMode(QtWidgets.QHeaderView.Stretch)
        self.tbl_calisan_bilgi.setMaximumHeight(140)
        vbl.addWidget(self.tbl_calisan_bilgi)

        lbl_icm = QtWidgets.QLabel("TAHAKKUKA ESAS İCMAL CETVELİ")
        lbl_icm.setAlignment(QtCore.Qt.AlignCenter)
        lbl_icm.setStyleSheet("background: #E2E8F0; border: 1px solid #94A3B8; font-weight: bold; padding: 2px;")
        vbl.addWidget(lbl_icm)

        icm_form = QtWidgets.QFormLayout()
        icm_form.setContentsMargins(20, 6, 20, 6)
        self.lbl_icmal_matrah = QtWidgets.QLabel("0,00")
        self.lbl_icmal_tahakkuk = QtWidgets.QLabel("0,00")
        self.lbl_icmal_odenecek = QtWidgets.QLabel("0,00")
        self.lbl_icmal_damga = QtWidgets.QLabel("0,00")
        for lbl in (self.lbl_icmal_matrah, self.lbl_icmal_tahakkuk, self.lbl_icmal_odenecek, self.lbl_icmal_damga):
            lbl.setStyleSheet("font-weight: bold; color: #0F172A; background: #FFFFFF; border: 1px solid #CBD5E1; padding: 3px 8px;")
            lbl.setAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
            lbl.setFixedWidth(180)
        icm_form.addRow("Matrah:", self.lbl_icmal_matrah)
        icm_form.addRow("Tahakkuk Eden:", self.lbl_icmal_tahakkuk)
        icm_form.addRow("Ödenecek Vergi:", self.lbl_icmal_odenecek)
        icm_form.addRow("Ödenecek Damga Vergisi:", self.lbl_icmal_damga)
        vbl.addLayout(icm_form)
        vbl.addStretch(1)
        self.tabs.addTab(t_vb, "Vergi Bildirimi (F10)")

        # 6. Düzenleme Bilgileri (F10)
        t_duz = QtWidgets.QWidget()
        dl = QtWidgets.QFormLayout(t_duz)
        self.ed_smmm = QtWidgets.QLineEdit("SMMM / YETKİLİ")
        dl.addRow("Beyannameyi Düzenleyen SMMM:", self.ed_smmm)
        self.tabs.addTab(t_duz, "Düzenleme Bilgileri (F10)")

        # 7. Ekler (F10)
        t_ek = QtWidgets.QWidget()
        el = QtWidgets.QVBoxLayout(t_ek)
        self.txt_ekler = QtWidgets.QPlainTextEdit("İşyeri / Şube Çalışan Sayıları ve Tevkifat Ekleri")
        el.addWidget(self.txt_ekler)
        self.tabs.addTab(t_ek, "Ekler (F10)")

        # 8. SGK Bildirimleri (F10) (muhsgk/f5.png)
        t_sgk = QtWidgets.QWidget()
        sl = QtWidgets.QVBoxLayout(t_sgk)
        sl.setSpacing(5)
        lbl_sgk_hdr = QtWidgets.QLabel("SİGORTALI ÇALIŞAN BİLGİLERİ (KAPSAR NİTELİKLİ)")
        lbl_sgk_hdr.setAlignment(QtCore.Qt.AlignCenter)
        lbl_sgk_hdr.setStyleSheet("background: #E2E8F0; border: 1px solid #94A3B8; font-weight: bold; padding: 2px;")
        sl.addWidget(lbl_sgk_hdr)

        self.chk_sgk_duzeltme = QtWidgets.QCheckBox(
            "Bu döneme ilişkin önceki beyannamede beyan ettiğim sigortalı çalışan bilgilerinin, "
            "aşağıdaki tabloda yapmış olduğum değişiklik ve eklemeler dışında aynı olduğunu beyan ederim."
        )
        self.chk_sgk_duzeltme.setStyleSheet("color: #B91C1C; font-size: 11px;")
        sl.addWidget(self.chk_sgk_duzeltme)

        sgk_bar = QtWidgets.QHBoxLayout()
        sgk_bar.addWidget(zirve_field_label("Tc Kimlik No", "black"))
        self.ed_sgk_tckn = QtWidgets.QLineEdit()
        self.ed_sgk_tckn.setFixedWidth(130)
        sgk_bar.addWidget(self.ed_sgk_tckn)
        sgk_bar.addWidget(zirve_field_label("Ad Soyad", "black"))
        self.ed_sgk_ad = QtWidgets.QLineEdit()
        self.ed_sgk_ad.setFixedWidth(160)
        sgk_bar.addWidget(self.ed_sgk_ad)
        sgk_bar.addStretch(1)
        self.btn_sgk_sil = zirve_metal_btn("SGK Bildirimleri Sil", min_h=22)
        self.btn_sgk_duzenle = zirve_metal_btn("Personelleri Düzenle", min_h=22)
        self.btn_sgk_excel = zirve_metal_btn("Excele Gönder", min_h=22)
        self.btn_sgk_sil.clicked.connect(lambda: (self._sgk_rows.clear(), self._render_tables()))
        sgk_bar.addWidget(self.btn_sgk_sil)
        sgk_bar.addWidget(self.btn_sgk_duzenle)
        sgk_bar.addWidget(self.btn_sgk_excel)
        sl.addLayout(sgk_bar)

        self.tbl_sgk_calisanlar = QtWidgets.QTableWidget(0, 8)
        self.tbl_sgk_calisanlar.setHorizontalHeaderLabels([
            "TC Kimlik No", "Adı Soyadı", "Gün", "Hak Edilen Ücret",
            "GV Matrahı", "Hesaplanan GV", "Asg. Ücr. İst. GV", "G.V. Kesintisi"
        ])
        self.tbl_sgk_calisanlar.setStyleSheet(ZIRVE_BLUE_GRID_CSS)
        self.tbl_sgk_calisanlar.verticalHeader().setVisible(False)
        self.tbl_sgk_calisanlar.horizontalHeader().setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
        for c_w, w_px in ((0, 110), (2, 55), (3, 120), (4, 110), (5, 115), (6, 120), (7, 110)):
            self.tbl_sgk_calisanlar.setColumnWidth(c_w, w_px)
        sl.addWidget(self.tbl_sgk_calisanlar, 1)

        sgk_bot = QtWidgets.QHBoxLayout()
        sgk_bot.addWidget(QtWidgets.QLabel("Not: Muhtasar beyanname dönemi üç aylık olanların SGK bildirimlerini aylık yapmaları gerekmektedir."))
        sgk_bot.addStretch(1)
        sgk_bot.addWidget(zirve_metal_btn("SGK Bildirimleri Haricindekileri Sil", min_h=22))
        sgk_bot.addWidget(zirve_metal_btn("Şube Personel Sayıları", min_h=22))
        sl.addLayout(sgk_bot)
        self.tabs.addTab(t_sgk, "SGK Bildirimleri (F10)")

        self.tabs.setCurrentIndex(1)
        root.addWidget(self.tabs, 1)

        # Bağlantılar & Kısayollar
        self.btn_kaydet.clicked.connect(lambda: self.save_beyanname(show_msg=True))
        self.btn_hazirla.clicked.connect(lambda: self.prepare_beyanname(show_msg=True))
        self.btn_kod_tablo.clicked.connect(lambda: self.prepare_beyanname(show_msg=False))
        self.btn_muavin.clicked.connect(lambda: ZirveMizanDialog(self.repo, self.firma_id, parent=self).exec_())
        self.btn_mizan.clicked.connect(lambda: ZirveMizanDialog(self.repo, self.firma_id, parent=self).exec_())
        self.btn_xml.clicked.connect(self._export_xml_dialog)
        self.btn_yazdir.clicked.connect(self._print_pdf)
        self.btn_pdf_bey.clicked.connect(self._print_pdf)
        self.btn_pdf_tah.clicked.connect(self._print_pdf)
        self.btn_sil.clicked.connect(self._clear_stopaj)
        self.btn_kapat.clicked.connect(self.reject)

        QtWidgets.QShortcut(QtGui.QKeySequence("F2"), self, activated=lambda: self.save_beyanname(show_msg=True))
        QtWidgets.QShortcut(QtGui.QKeySequence("F9"), self, activated=lambda: self.prepare_beyanname(show_msg=True))
        QtWidgets.QShortcut(QtGui.QKeySequence("F11"), self, activated=self._export_xml_dialog)
        QtWidgets.QShortcut(QtGui.QKeySequence("Escape"), self, activated=self.reject)

        self._load_saved_or_prepare()
        self._refresh_hazir_donemler()

    def _kv_key(self) -> str:
        ay = int(self.cmb_ay.currentData() or 1)
        return f"zirve_muhsgk_beyan_{self.firma_id}_{ay:02d}"

    def _refresh_hazir_donemler(self) -> None:
        self.lst_hazir_donemler.clear()
        for idx, ay in enumerate(self._AYLAR, 1):
            if isinstance(_load_kv_json(self.repo, f"zirve_muhsgk_beyan_{self.firma_id}_{idx:02d}", None), dict):
                it = QtWidgets.QListWidgetItem(ay)
                it.setData(QtCore.Qt.UserRole, idx)
                self.lst_hazir_donemler.addItem(it)

    def _on_hazir_donem_clicked(self, item: QtWidgets.QListWidgetItem) -> None:
        ay = int(item.data(QtCore.Qt.UserRole) or 1)
        idx = self.cmb_ay.findData(ay)
        if idx >= 0:
            self.cmb_ay.setCurrentIndex(idx)

    def _load_saved_or_prepare(self) -> None:
        saved = _load_kv_json(self.repo, self._kv_key(), None)
        if isinstance(saved, dict):
            self._stopaj_rows = list(saved.get("stopaj_rows") or [])
            self._sgk_rows = list(saved.get("sgk_rows") or [])
            self._render_tables()
        else:
            self.prepare_beyanname(show_msg=False)

    def prepare_beyanname(self, show_msg: bool = True) -> dict[str, float]:
        personeller = self.repo.list_personeller(self.firma_id)
        asgari_top = 0.0
        diger_top = 0.0
        asgari_gv = 0.0
        diger_gv = 0.0
        dv_top = 0.0
        self._sgk_rows = []
        for p in personeller:
            brut = float(p.get("brut_ucret") or 0.0)
            gv_mat = round(brut * 0.85, 2)
            gv_kes = round(max(0.0, gv_mat * 0.15 - 638.01), 2)
            dv_kes = round(max(0.0, brut * 0.00759 - 37.98), 2)
            dv_top += dv_kes
            if brut <= 27000.0:
                asgari_top += brut
                asgari_gv += gv_kes
            else:
                diger_top += brut
                diger_gv += gv_kes
            self._sgk_rows.append({
                "tckn": str(p.get("tc_kimlik_no") or ""),
                "ad_soyad": f"{p.get('ad', '')} {p.get('soyad', '')}".strip(),
                "gun": 30,
                "brut": brut,
                "gv_matrah": gv_mat,
                "hes_gv": round(gv_mat * 0.15, 2),
                "ist_gv": 638.01,
                "gv_kes": gv_kes,
            })

        self._stopaj_rows = []
        if asgari_top > 0:
            self._stopaj_rows.append({"kod": "011", "aciklama": "Asgari Ücret Ödemeleri", "matrah": round(asgari_top, 2), "kesinti": round(asgari_gv, 2)})
        if diger_top > 0:
            self._stopaj_rows.append({"kod": "012", "aciklama": "Diğer Ücret Ödemeleri", "matrah": round(diger_top, 2), "kesinti": round(diger_gv, 2)})
        if (asgari_top + diger_top) > 0:
            self._stopaj_rows.append({"kod": "302", "aciklama": "Ücret Damga Vergisi Tevkifatı", "matrah": round(asgari_top + diger_top, 2), "kesinti": round(dv_top, 2)})

        self._render_tables()
        top_mat = round(sum(r["matrah"] for r in self._stopaj_rows if r["kod"] != "302"), 2)
        top_kes = round(sum(r["kesinti"] for r in self._stopaj_rows), 2)
        if show_msg and QtWidgets.QApplication.platformName() != "offscreen":
            QtWidgets.QMessageBox.information(
                self, "MuhSGK (1003A)", f"{self.cmb_ay.currentText()} dönemi hazırlandı.\nToplam Kesinti: {fmt_money(top_kes)} TL"
            )
        return {"matrah": top_mat, "kesinti": top_kes}

    def _render_tables(self) -> None:
        self.tbl_matrah_vergi.setRowCount(len(self._stopaj_rows))
        self.tbl_vergi_islem.setRowCount(len(self._stopaj_rows))
        top_mat = 0.0
        top_gv = 0.0
        top_dv = 0.0
        for r_i, r in enumerate(self._stopaj_rows):
            kod = str(r.get("kod", ""))
            mat = float(r.get("matrah") or 0.0)
            kes = float(r.get("kesinti") or 0.0)
            if kod == "302":
                top_dv += kes
            else:
                top_mat += mat
                top_gv += kes
            for c_i, val in enumerate([kod, fmt_money(mat), fmt_money(kes)]):
                it = QtWidgets.QTableWidgetItem(val)
                if c_i > 0:
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                self.tbl_matrah_vergi.setItem(r_i, c_i, it)
            for c_i, val in enumerate([kod, str(r.get("aciklama", "")), fmt_money(mat), fmt_money(kes)]):
                it = QtWidgets.QTableWidgetItem(val)
                if c_i >= 2:
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                self.tbl_vergi_islem.setItem(r_i, c_i, it)

        self.lbl_tamami_toplam.setText(
            f"TOPLAM (a) Gayrisafi: {fmt_money(top_mat)} TL   |   (b) Gelir Vergisi + DV Kesintisi: {fmt_money(top_gv + top_dv)} TL"
        )
        self.lbl_icmal_matrah.setText(fmt_money(top_mat))
        self.lbl_icmal_tahakkuk.setText(fmt_money(top_gv))
        self.lbl_icmal_odenecek.setText(fmt_money(top_gv))
        self.lbl_icmal_damga.setText(fmt_money(top_dv))

        # Çalışan Bilgileri özet satırları
        asg_n = sum(1 for r in self._sgk_rows if r["brut"] <= 27000.0)
        dig_n = len(self._sgk_rows) - asg_n
        asg_mat = sum(r["gv_matrah"] for r in self._sgk_rows if r["brut"] <= 27000.0)
        dig_mat = sum(r["gv_matrah"] for r in self._sgk_rows if r["brut"] > 27000.0)
        asg_gv = sum(r["gv_kes"] for r in self._sgk_rows if r["brut"] <= 27000.0)
        dig_gv = sum(r["gv_kes"] for r in self._sgk_rows if r["brut"] > 27000.0)
        cb_rows = [
            ["Asgari Ücretli", str(asg_n), "0", "0", fmt_money(asg_mat), fmt_money(asg_n * 638.01), fmt_money(asg_gv), fmt_money(asg_n * 37.98), "0,00"],
            ["Diğer Ücretli", str(dig_n), "0", "0", fmt_money(dig_mat), fmt_money(dig_n * 638.01), fmt_money(dig_gv), fmt_money(dig_n * 37.98), fmt_money(top_dv)],
        ]
        for r_i, row_vals in enumerate(cb_rows):
            for c_i, val in enumerate(row_vals):
                it = QtWidgets.QTableWidgetItem(val)
                if c_i > 0:
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                self.tbl_calisan_bilgi.setItem(r_i, c_i, it)

        # SGK Bildirimleri tablosu
        self.tbl_sgk_calisanlar.setRowCount(len(self._sgk_rows))
        for r_i, r in enumerate(self._sgk_rows):
            vals = [
                r["tckn"], r["ad_soyad"], str(r["gun"]),
                fmt_money(r["brut"]), fmt_money(r["gv_matrah"]),
                fmt_money(r["hes_gv"]), fmt_money(r["ist_gv"]), fmt_money(r["gv_kes"]),
            ]
            for c_i, val in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(val)
                if c_i >= 2:
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                self.tbl_sgk_calisanlar.setItem(r_i, c_i, it)

    def _open_add_stopaj_dialog(self) -> None:
        dlg = QtWidgets.QDialog(self)
        dlg.setWindowTitle("Stopaj Satırı Ekle")
        dlg.setStyleSheet(ZIRVE_FORM_DIALOG_QSS)
        fl = QtWidgets.QFormLayout(dlg)
        ed_kod = QtWidgets.QLineEdit("041")
        ed_ack = QtWidgets.QLineEdit("İşyeri Kira Ödemesi")
        spn_mat = QtWidgets.QDoubleSpinBox()
        spn_mat.setRange(0.0, 999_999_999.0)
        spn_mat.setValue(10000.0)
        spn_kes = QtWidgets.QDoubleSpinBox()
        spn_kes.setRange(0.0, 999_999_999.0)
        spn_kes.setValue(2000.0)
        fl.addRow("Ödeme Tür Kodu:", ed_kod)
        fl.addRow("Açıklama:", ed_ack)
        fl.addRow("Gayrisafi Tutar:", spn_mat)
        fl.addRow("GV Kesintisi:", spn_kes)
        b_ok = zirve_metal_btn("Ekle", text_color="#0F5132", min_h=24)
        b_ok.clicked.connect(dlg.accept)
        fl.addRow(b_ok)
        if dlg.exec_() == QtWidgets.QDialog.Accepted:
            self._stopaj_rows.append({
                "kod": ed_kod.text().strip(),
                "aciklama": ed_ack.text().strip(),
                "matrah": round(spn_mat.value(), 2),
                "kesinti": round(spn_kes.value(), 2),
            })
            self._render_tables()

    def _clear_stopaj(self) -> None:
        self._stopaj_rows = []
        self._render_tables()

    def save_beyanname(self, show_msg: bool = True) -> dict[str, Any]:
        ay = int(self.cmb_ay.currentData() or 1)
        data = {
            "ay": ay,
            "stopaj_rows": self._stopaj_rows,
            "sgk_rows": self._sgk_rows,
            "toplam_kesinti": round(sum(float(r.get("kesinti") or 0.0) for r in self._stopaj_rows), 2),
        }
        _save_kv_json(self.repo, self._kv_key(), data)
        self._refresh_hazir_donemler()
        if show_msg and QtWidgets.QApplication.platformName() != "offscreen":
            QtWidgets.QMessageBox.information(self, "Kaydedildi", f"{self.cmb_ay.currentText()} MuhSGK (1003A) kaydedildi.")
        return data

    def build_xml_content(self) -> str:
        ay = int(self.cmb_ay.currentData() or 1)
        top_kes = round(sum(float(r.get("kesinti") or 0.0) for r in self._stopaj_rows), 2)
        return (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<beyanname kodVer="MUHSGK_1003A">\n'
            "  <genel>\n"
            f"    <ay>{ay:02d}</ay>\n"
            f"    <vkn>{self.ed_vkn.text().strip()}</vkn>\n"
            f"    <unvan>{self.ed_unvan.text().strip()}</unvan>\n"
            "  </genel>\n"
            "  <vergiBildirimi>\n"
            f"    <toplamKesinti>{top_kes:.2f}</toplamKesinti>\n"
            f"    <sigortaliSayisi>{len(self._sgk_rows)}</sigortaliSayisi>\n"
            "  </vergiBildirimi>\n"
            "</beyanname>\n"
        )

    def _export_xml_dialog(self) -> None:
        xml_txt = self.build_xml_content()
        path, _ = QtWidgets.QFileDialog.getSaveFileName(
            self, "MuhSGK XML Kaydet", f"MUHSGK_1003A_{int(self.cmb_ay.currentData() or 1):02d}.xml", "XML (*.xml)"
        )
        if path:
            from pathlib import Path
            Path(path).write_text(xml_txt, encoding="utf-8")
            QtWidgets.QMessageBox.information(self, "XML", f"MuhSGK XML kaydedildi:\n{path}")

    def _print_pdf(self) -> None:
        from zirvepardus.ui.widgets import HtmlReportDialog, build_report_html
        govde = f"<h3>Muhtasar ve Prim Hizmet Beyannamesi (1003A) — {self.cmb_ay.currentText()}</h3><p>{self.lbl_tamami_toplam.text()}</p>"
        html = build_report_html(self._firma, "MUHTASAR VE PRİM HİZMET BEYANNAMESİ (1003A)", self.cmb_ay.currentText(), govde)
        HtmlReportDialog("MuhSGK (1003A)", html, "muhsgk_1003a.pdf", parent=self).exec_()


class ZirveEBeyannamePaketDialog(QtWidgets.QDialog):
    """Zirve e-Beyanname Paket Oluşturma Merkezi (full_26.png / kdv2/f5.png)."""

    _COLS = [
        "Firmalar", "Kdv1", "Kdv2", "MuhSgk", "Geç.", "BA", "BS",
        "Gelir", "Kurumlar", "Kdv4", "Poset", "Damga", "Turizm", "MuhSgk2",
    ]

    def __init__(
        self,
        repo: Repository,
        firma_id: int,
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self._firma = self.repo.get_firma(self.firma_id) or {}

        self.setWindowTitle("e-Beyanname Paket Oluşturma")
        self.resize(1180, 680)
        self.setModal(True)
        self.setStyleSheet(ZIRVE_FORM_DIALOG_QSS)

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(6)

        # Üst Klasör & Paket Adı & Gönder Barı
        top_grid = QtWidgets.QGridLayout()
        top_grid.setSpacing(4)
        top_grid.addWidget(zirve_metal_btn("Paket Klasörü :", min_h=24), 0, 0)
        self.ed_paket_klasor = QtWidgets.QLineEdit("C:\\zirvenet\\eBeyanname")
        top_grid.addWidget(self.ed_paket_klasor, 0, 1)
        self.btn_paket_olustur = zirve_metal_btn("Paket Oluştur", min_h=24, primary_blue=True)
        top_grid.addWidget(self.btn_paket_olustur, 0, 2, 1, 2)
        lbl_gib = QtWidgets.QLabel("www.gib.gov.tr")
        lbl_gib.setAlignment(QtCore.Qt.AlignCenter)
        lbl_gib.setStyleSheet("color: #1D4ED8; font-weight: bold; font-size: 13px;")
        top_grid.addWidget(lbl_gib, 0, 4)

        top_grid.addWidget(zirve_field_label("Paket Adı :", "black"), 1, 0)
        self.ed_paket_adi = QtWidgets.QLineEdit("BEYAN_PAKET")
        top_grid.addWidget(self.ed_paket_adi, 1, 1)
        self.btn_epaket_gonder = zirve_metal_btn("e - Paket Gönder", text_color="#7E22CE", min_h=24)
        self.btn_epaket_sayfa = zirve_metal_btn("e - Paket Sayfası", text_color="#7E22CE", min_h=24)
        self.btn_kapat = zirve_metal_btn("Kapat (Esc)", text_color="#8B0000", min_h=24)
        top_grid.addWidget(self.btn_epaket_gonder, 1, 2)
        top_grid.addWidget(self.btn_epaket_sayfa, 1, 3)
        top_grid.addWidget(self.btn_kapat, 1, 4)
        top_grid.setColumnStretch(1, 2)
        top_grid.setColumnStretch(2, 1)
        top_grid.setColumnStretch(3, 1)
        root.addLayout(top_grid)

        # Dönem Seçim Sütunları
        donem_row = QtWidgets.QHBoxLayout()
        donem_row.setSpacing(6)
        ay_items = [f"{i}- {ad}" for i, ad in enumerate(["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"], 1)]
        self._donem_combos: dict[str, QtWidgets.QComboBox] = {}
        for title in ("KDV - 1 Beyannamesi", "KDV - 2 Beyan.", "MuhSgk Beyanname", "Geçici Vergi Beyan.", "Ba - Bs Formları", "Damga Vergisi"):
            box = QtWidgets.QGroupBox(title)
            bl = QtWidgets.QVBoxLayout(box)
            bl.setContentsMargins(4, 14, 4, 4)
            cmb = QtWidgets.QComboBox()
            if "Geçici" in title:
                cmb.addItems(["Ocak - Şubat - Mart", "Nisan - Mayıs - Haziran", "Temmuz - Ağustos - Eylül", "Ekim - Kasım - Aralık"])
            else:
                cmb.addItems(ay_items)
                cmb.setCurrentIndex(max(0, QtCore.QDate.currentDate().month() - 1))
            self._donem_combos[title] = cmb
            bl.addWidget(cmb)
            donem_row.addWidget(box)

        box_yillik = QtWidgets.QGroupBox("Basit Usul, Gelir ve Kurumlar Vergisi Dönemi")
        byl = QtWidgets.QVBoxLayout(box_yillik)
        byl.setContentsMargins(4, 14, 4, 4)
        self.ed_yillik_donem = QtWidgets.QLineEdit(str(QtCore.QDate.currentDate().year()))
        self.ed_yillik_donem.setAlignment(QtCore.Qt.AlignCenter)
        byl.addWidget(self.ed_yillik_donem)
        donem_row.addWidget(box_yillik)
        root.addLayout(donem_row)

        # Kayıtları Tara & Filtre Barı
        scan_bar = QtWidgets.QHBoxLayout()
        scan_bar.setSpacing(6)
        self.btn_tara = zirve_metal_btn("Kayıtları Tara", min_h=28)
        self.btn_tara.setFixedWidth(160)
        scan_bar.addWidget(self.btn_tara)
        for grp_t in ("KDV - 1 Beyannamesi", "Muhtasar Beyannamesi"):
            gb = QtWidgets.QGroupBox(grp_t)
            gl = QtWidgets.QHBoxLayout(gb)
            gl.setContentsMargins(6, 12, 6, 4)
            r1 = QtWidgets.QRadioButton("Hepsi")
            r1.setChecked(True)
            gl.addWidget(r1)
            gl.addWidget(QtWidgets.QRadioButton("Aylık"))
            gl.addWidget(QtWidgets.QRadioButton("3 Aylık"))
            scan_bar.addWidget(gb)
        scan_bar.addWidget(zirve_metal_btn("BDP de xml dosya kontrolü", min_h=24))
        scan_bar.addWidget(zirve_metal_btn("xml Dosya İçerik Kontrolü", min_h=24))
        scan_bar.addStretch(1)
        root.addLayout(scan_bar)

        # 14 Sütunlu Firma x Beyanname Matris Tablosu
        self.tbl_paket = QtWidgets.QTableWidget(0, len(self._COLS))
        self.tbl_paket.setHorizontalHeaderLabels(self._COLS)
        self.tbl_paket.setStyleSheet(ZIRVE_BLUE_GRID_CSS)
        self.tbl_paket.verticalHeader().setVisible(False)
        self.tbl_paket.horizontalHeader().setSectionResizeMode(0, QtWidgets.QHeaderView.Stretch)
        for c in range(1, len(self._COLS)):
            self.tbl_paket.setColumnWidth(c, 68)
        root.addWidget(self.tbl_paket, 1)

        self.lbl_paket_ozet = QtWidgets.QLabel("Seçili Beyanname Sayısı: 0")
        self.lbl_paket_ozet.setStyleSheet("font-weight: bold; color: #0F172A; padding: 3px;")
        root.addWidget(self.lbl_paket_ozet)

        self.btn_tara.clicked.connect(self.scan_records)
        self.btn_paket_olustur.clicked.connect(lambda: self.create_package(show_msg=True))
        self.btn_epaket_gonder.clicked.connect(lambda: self.create_package(show_msg=True))
        self.btn_kapat.clicked.connect(self.reject)
        QtWidgets.QShortcut(QtGui.QKeySequence("Escape"), self, activated=self.reject)

        self.scan_records()

    def scan_records(self) -> int:
        firmalar = self.repo.list_firmalar()
        self.tbl_paket.setRowCount(len(firmalar))
        ay = self._donem_combos["KDV - 1 Beyannamesi"].currentIndex() + 1
        yil = int(self.ed_yillik_donem.text().strip() or QtCore.QDate.currentDate().year())
        toplam_isaret = 0

        for r_i, f in enumerate(firmalar):
            fid = int(f.get("id") or 0)
            kod = str(f.get("kisa_kod") or f.get("unvan") or f"FIRMA_{fid}")
            it_f = QtWidgets.QTableWidgetItem(kod)
            it_f.setCheckState(QtCore.Qt.Checked if fid == self.firma_id else QtCore.Qt.Unchecked)
            self.tbl_paket.setItem(r_i, 0, it_f)

            checks = {
                1: _load_kv_json(self.repo, f"zirve_kdv1_beyan_{fid}_{ay:02d}", None) is not None,
                2: _load_kv_json(self.repo, f"zirve_kdv2_beyan_{fid}_{ay:02d}", None) is not None,
                3: _load_kv_json(self.repo, f"zirve_muhsgk_beyan_{fid}_{ay:02d}", None) is not None,
                7: _load_kv_json(self.repo, f"zirve_ygv_beyan_{fid}_{yil}", None) is not None,
                8: _load_kv_json(self.repo, f"zirve_kurumlar_beyan_{fid}_{yil}", None) is not None,
            }
            for c_i in range(1, len(self._COLS)):
                it = QtWidgets.QTableWidgetItem("")
                it.setFlags(it.flags() | QtCore.Qt.ItemIsUserCheckable)
                aktif = bool(checks.get(c_i, False))
                it.setCheckState(QtCore.Qt.Checked if aktif else QtCore.Qt.Unchecked)
                if aktif:
                    toplam_isaret += 1
                self.tbl_paket.setItem(r_i, c_i, it)

        self.lbl_paket_ozet.setText(f"Taranan Firma: {len(firmalar)}  |  Hazır Beyanname Sayısı: {toplam_isaret}")
        return toplam_isaret

    def create_package(self, show_msg: bool = True) -> dict[str, Any]:
        secilenler: list[str] = []
        for r_i in range(self.tbl_paket.rowCount()):
            f_ad = self.tbl_paket.item(r_i, 0).text() if self.tbl_paket.item(r_i, 0) else ""
            for c_i in range(1, len(self._COLS)):
                it = self.tbl_paket.item(r_i, c_i)
                if it is not None and it.checkState() == QtCore.Qt.Checked:
                    secilenler.append(f"{f_ad}:{self._COLS[c_i]}")
        res = {
            "paket_adi": self.ed_paket_adi.text().strip() or "BEYAN_PAKET",
            "klasor": self.ed_paket_klasor.text().strip(),
            "secilenler": secilenler,
        }
        if show_msg and QtWidgets.QApplication.platformName() != "offscreen":
            QtWidgets.QMessageBox.information(
                self,
                "e-Beyanname Paket",
                f"Paket: {res['paket_adi']}\nDahil Edilen Beyanname: {len(secilenler)}",
            )
        return res


# =====================================================================
# 34) KLASİK ZİRVE ÜSTAD FİŞ GİRİŞİ (blog.zirveyazilim.net/.../ustat-fis)
# =====================================================================
class ZirveUstatFisDialog(QtWidgets.QDialog):
    """Zirve Masaüstü 1:1 formül tabanlı Üstad Fiş Girişi penceresi."""

    _COLS = [
        "Alan",
        "Muh.Hesap Kodu",
        "B / A ?",
        "Türü (E/H/K/S)",
        "Tutar",
        "Satır Açıklaması",
        "İlişkili Alan",
        "İşaret",
        "Katsayı",
    ]

    _VARSAYILAN_TANIMLAR: list[dict[str, Any]] = [
        {
            "ad": "Binek Araçlar",
            "satirlar": [
                {"alan": "A1", "hesap": "100.01", "ba": "Alacaklı", "tur": "Elle Girilecek", "tutar": 0.0, "aciklama": "Binek Araç Gideri (KDV Dahil)", "iliskili": "", "isaret": "", "katsayi": "0"},
                {"alan": "A2", "hesap": "770.01", "ba": "Borçlu", "tur": "Hesaplanacak", "tutar": 0.0, "aciklama": "%70 İndirilebilir Binek Gideri", "iliskili": "A1", "isaret": "*", "katsayi": "0,58334"},
                {"alan": "A3", "hesap": "191.20", "ba": "Borçlu", "tur": "Hesaplanacak", "tutar": 0.0, "aciklama": "%70 İndirilecek KDV (%20)", "iliskili": "A1", "isaret": "*", "katsayi": "0,11666"},
                {"alan": "A4", "hesap": "770.02", "ba": "Borçlu", "tur": "Hesaplanacak", "tutar": 0.0, "aciklama": "%30 KKEG Binek Gideri", "iliskili": "A1", "isaret": "*", "katsayi": "0,25"},
                {"alan": "A5", "hesap": "770.03", "ba": "Borçlu", "tur": "Hesaplanacak", "tutar": 0.0, "aciklama": "%30 KKEG KDV", "iliskili": "A1", "isaret": "*", "katsayi": "0,05"},
                {"alan": "A6", "hesap": "950.01", "ba": "Borçlu", "tur": "Hesaplanacak", "tutar": 0.0, "aciklama": "KKEG Nazım Borç (%30)", "iliskili": "A1", "isaret": "*", "katsayi": "0,30"},
                {"alan": "A7", "hesap": "951.01", "ba": "Alacaklı", "tur": "Hesaplanacak", "tutar": 0.0, "aciklama": "KKEG Nazım Alacak (%30)", "iliskili": "A1", "isaret": "*", "katsayi": "0,30"},
            ],
        },
        {
            "ad": "KDV Dahil Satışlar",
            "satirlar": [
                {"alan": "A1", "hesap": "100.01", "ba": "Borçlu", "tur": "Elle Girilecek", "tutar": 0.0, "aciklama": "Peşin Satış Tahsilatı", "iliskili": "", "isaret": "", "katsayi": "0"},
                {"alan": "A2", "hesap": "600.01", "ba": "Alacaklı", "tur": "Hesaplanacak", "tutar": 0.0, "aciklama": "Yurtiçi Satışlar (%20 KDV Hariç)", "iliskili": "A1", "isaret": "/", "katsayi": "1,20"},
                {"alan": "A3", "hesap": "391.20", "ba": "Alacaklı", "tur": "Kapatılacak", "tutar": 0.0, "aciklama": "Hesaplanan KDV (%20)", "iliskili": "", "isaret": "", "katsayi": "0"},
            ],
        },
        {
            "ad": "KDV Hariç Satışlar",
            "satirlar": [
                {"alan": "A1", "hesap": "600.01", "ba": "Alacaklı", "tur": "Elle Girilecek", "tutar": 0.0, "aciklama": "Yurtiçi Satış Matrahı", "iliskili": "", "isaret": "", "katsayi": "0"},
                {"alan": "A2", "hesap": "391.20", "ba": "Alacaklı", "tur": "Hesaplanacak", "tutar": 0.0, "aciklama": "Hesaplanan KDV (%20)", "iliskili": "A1", "isaret": "*", "katsayi": "0,20"},
                {"alan": "A3", "hesap": "120.01", "ba": "Borçlu", "tur": "Kapatılacak", "tutar": 0.0, "aciklama": "Alıcılar Cari Hesap", "iliskili": "", "isaret": "", "katsayi": "0"},
            ],
        },
        {
            "ad": "KDV Dahil Alışlar",
            "satirlar": [
                {"alan": "A1", "hesap": "320.01", "ba": "Alacaklı", "tur": "Elle Girilecek", "tutar": 0.0, "aciklama": "Satıcılar Fatura Toplamı", "iliskili": "", "isaret": "", "katsayi": "0"},
                {"alan": "A2", "hesap": "153.01", "ba": "Borçlu", "tur": "Hesaplanacak", "tutar": 0.0, "aciklama": "Ticari Mallar Alışı", "iliskili": "A1", "isaret": "/", "katsayi": "1,20"},
                {"alan": "A3", "hesap": "191.20", "ba": "Borçlu", "tur": "Kapatılacak", "tutar": 0.0, "aciklama": "İndirilecek KDV (%20)", "iliskili": "", "isaret": "", "katsayi": "0"},
            ],
        },
        {
            "ad": "Serbest Meslek Makbuzu",
            "satirlar": [
                {"alan": "A1", "hesap": "770.02", "ba": "Borçlu", "tur": "Elle Girilecek", "tutar": 0.0, "aciklama": "Serbest Meslek Brüt Ücret", "iliskili": "", "isaret": "", "katsayi": "0"},
                {"alan": "A2", "hesap": "191.20", "ba": "Borçlu", "tur": "Hesaplanacak", "tutar": 0.0, "aciklama": "İndirilecek KDV (%20)", "iliskili": "A1", "isaret": "*", "katsayi": "0,20"},
                {"alan": "A3", "hesap": "360.01", "ba": "Alacaklı", "tur": "Hesaplanacak", "tutar": 0.0, "aciklama": "Gelir Vergisi Stopajı (%20)", "iliskili": "A1", "isaret": "*", "katsayi": "0,20"},
                {"alan": "A4", "hesap": "100.01", "ba": "Alacaklı", "tur": "Kapatılacak", "tutar": 0.0, "aciklama": "Net Ödenen Tutar", "iliskili": "", "isaret": "", "katsayi": "0"},
            ],
        },
    ]

    def __init__(self, repo: Repository, firma_id: int, parent=None) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.saved_fis_id: int | None = None
        self.transferred_rows: list[dict[str, Any]] = []
        self.evrak_tarihi_iso: str = QtCore.QDate.currentDate().toString("yyyy-MM-dd")
        self.fis_aciklama: str = ""
        self._updating = False

        self.setWindowTitle("Üstad Fiş Girişi")
        self.setMinimumSize(1240, 650)
        self.setStyleSheet(ZIRVE_FORM_DIALOG_QSS)

        self._kv_key = f"ustat_fis_tanimlar_{self.firma_id}"
        saved = _load_kv_json(self.repo, self._kv_key, None)
        if isinstance(saved, list) and saved:
            self._tanimlar: list[dict[str, Any]] = saved
        else:
            import copy
            self._tanimlar = copy.deepcopy(self._VARSAYILAN_TANIMLAR)

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(6)

        # Üst Fiş & Evrak Bilgileri (2 satırlı ferah grid)
        top_box = QtWidgets.QFrame()
        top_box.setStyleSheet("background:#F1F5F9; border:1px solid #94A3B8; border-radius:2px;")
        tl = QtWidgets.QGridLayout(top_box)
        tl.setContentsMargins(8, 6, 8, 6)
        tl.setHorizontalSpacing(8)
        tl.setVerticalSpacing(4)

        self.ed_tanim_bul = QtWidgets.QLineEdit()
        self.ed_tanim_bul.setMinimumWidth(140)
        self.ed_tanim_bul.setPlaceholderText("Şablon ara...")
        self.btn_filtrele = zirve_metal_btn("Filtrele (F6)", min_h=22)

        self.ed_hesap_kodu = QtWidgets.QLineEdit()
        self.ed_hesap_kodu.setMinimumWidth(95)
        self.ed_hesap_kodu.setPlaceholderText("100.01")
        btn_hp = zirve_metal_btn("...", min_h=22)
        btn_hp.setFixedWidth(28)
        btn_hp.clicked.connect(self._pick_top_hesap)
        hp_w = QtWidgets.QHBoxLayout()
        hp_w.setSpacing(3)
        hp_w.addWidget(self.ed_hesap_kodu)
        hp_w.addWidget(btn_hp)

        self.cmb_bt = QtWidgets.QComboBox()
        self.cmb_bt.addItems(["1 - Fa", "2 - Mr", "3 - Sm", "4 - Mk", "5 - Dk", "8 - Diğ"])
        self.cmb_bt.setMinimumWidth(82)

        self.ed_aciklama = QtWidgets.QLineEdit()
        self.ed_aciklama.setMinimumWidth(200)

        self.cmb_sube = QtWidgets.QComboBox()
        self.cmb_sube.addItems(["01 - Merkez", "02 - Şube"])
        self.cmb_sube.setMinimumWidth(105)

        self.dt_evrak = QtWidgets.QDateEdit(QtCore.QDate.currentDate())
        self.dt_evrak.setCalendarPopup(True)
        self.dt_evrak.setDisplayFormat("dd.MM.yyyy")
        self.dt_evrak.setMinimumWidth(105)

        self.ed_seri = QtWidgets.QLineEdit()
        self.ed_seri.setMaximumWidth(55)
        self.ed_evrak_no = QtWidgets.QLineEdit()
        self.ed_evrak_no.setMinimumWidth(95)

        tl.addWidget(QtWidgets.QLabel("Tanım Bul:"), 0, 0)
        tl.addWidget(self.ed_tanim_bul, 0, 1)
        tl.addWidget(self.btn_filtrele, 0, 2)
        tl.addWidget(QtWidgets.QLabel("Hesap Kodu:"), 0, 3)
        tl.addLayout(hp_w, 0, 4)
        tl.addWidget(QtWidgets.QLabel("B.T.:"), 0, 5)
        tl.addWidget(self.cmb_bt, 0, 6)
        tl.addWidget(QtWidgets.QLabel("Şube:"), 0, 7)
        tl.addWidget(self.cmb_sube, 0, 8)

        tl.addWidget(QtWidgets.QLabel("Açıklama:"), 1, 0)
        tl.addWidget(self.ed_aciklama, 1, 1, 1, 4)
        tl.addWidget(QtWidgets.QLabel("Evrak Tarihi:"), 1, 5)
        tl.addWidget(self.dt_evrak, 1, 6)
        tl.addWidget(QtWidgets.QLabel("Seri / Evrak No:"), 1, 7)
        ev_w = QtWidgets.QHBoxLayout()
        ev_w.setSpacing(4)
        ev_w.addWidget(self.ed_seri)
        ev_w.addWidget(self.ed_evrak_no, 1)
        tl.addLayout(ev_w, 1, 8)
        tl.setColumnStretch(4, 1)
        root.addWidget(top_box)

        # Orta Alan: Sol Tanım Adı (F8) + Sağ 9-Sütunlu Formül Izgarası
        splitter = QtWidgets.QSplitter(QtCore.Qt.Horizontal)

        left_w = QtWidgets.QWidget()
        ll = QtWidgets.QVBoxLayout(left_w)
        ll.setContentsMargins(0, 0, 0, 0)
        ll.setSpacing(4)
        lbl_tanim = QtWidgets.QLabel("Tanım Adı (F8)")
        lbl_tanim.setStyleSheet("font-weight:bold; color:#0F172A; background:#CBD5E1; padding:3px 6px;")
        ll.addWidget(lbl_tanim)

        self.lst_tanimlar = QtWidgets.QListWidget()
        self.lst_tanimlar.setStyleSheet(
            "QListWidget { background: #FFFFFF; border: 1px solid #94A3B8; font-size: 11px; }"
            "QListWidget::item { padding: 4px 6px; }"
            "QListWidget::item:selected { background: #1D4ED8; color: #FFFFFF; font-weight: bold; }"
        )
        ll.addWidget(self.lst_tanimlar, 1)

        t_btns = QtWidgets.QHBoxLayout()
        t_btns.setSpacing(4)
        self.btn_tanim_yeni = zirve_metal_btn("+ Yeni Tanım", min_h=22)
        self.btn_tanim_kaydet = zirve_metal_btn("Tanım Kaydet", min_h=22)
        self.btn_tanim_sil = zirve_metal_btn("Sil", text_color="#8B0000", min_h=22)
        t_btns.addWidget(self.btn_tanim_yeni)
        t_btns.addWidget(self.btn_tanim_kaydet)
        t_btns.addWidget(self.btn_tanim_sil)
        ll.addLayout(t_btns)
        splitter.addWidget(left_w)

        right_w = QtWidgets.QWidget()
        rl = QtWidgets.QVBoxLayout(right_w)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.setSpacing(4)

        self.tbl_formula = QtWidgets.QTableWidget(0, len(self._COLS))
        self.tbl_formula.setHorizontalHeaderLabels(self._COLS)
        self.tbl_formula.verticalHeader().setVisible(False)
        self.tbl_formula.verticalHeader().setDefaultSectionSize(24)
        self.tbl_formula.setAlternatingRowColors(True)
        self.tbl_formula.setStyleSheet(
            "QTableWidget { background:#FFFFFF; alternate-background-color:#F8FAFC; gridline-color:#CBD5E1; border:1px solid #94A3B8; }"
            "QHeaderView::section { background:#1F4E79; color:#FFFFFF; font-weight:bold; padding:4px; border:1px solid #163A5A; }"
        )
        self.tbl_formula.setColumnWidth(0, 50)
        self.tbl_formula.setColumnWidth(1, 125)
        self.tbl_formula.setColumnWidth(2, 90)
        self.tbl_formula.setColumnWidth(3, 120)
        self.tbl_formula.setColumnWidth(4, 105)
        self.tbl_formula.horizontalHeader().setSectionResizeMode(5, QtWidgets.QHeaderView.Stretch)
        self.tbl_formula.setColumnWidth(6, 85)
        self.tbl_formula.setColumnWidth(7, 55)
        self.tbl_formula.setColumnWidth(8, 80)
        rl.addWidget(self.tbl_formula, 1)

        f_bar = QtWidgets.QHBoxLayout()
        f_bar.setSpacing(6)
        self.btn_satir_ekle = zirve_metal_btn("+ Satır Ekle", min_h=22)
        self.btn_satir_sil = zirve_metal_btn("Satır Sil", min_h=22)
        self.btn_hesapla = zirve_metal_btn("Hesapla", min_h=22)
        self.lbl_denge = QtWidgets.QLabel("Borç: 0,00 TL  |  Alacak: 0,00 TL  |  DENGEDE")
        self.lbl_denge.setStyleSheet("font-weight:bold; color:#15803D; padding:2px 8px;")
        f_bar.addWidget(self.btn_satir_ekle)
        f_bar.addWidget(self.btn_satir_sil)
        f_bar.addWidget(self.btn_hesapla)
        f_bar.addStretch(1)
        f_bar.addWidget(self.lbl_denge)
        rl.addLayout(f_bar)

        splitter.addWidget(right_w)
        splitter.setSizes([235, 865])
        root.addWidget(splitter, 1)

        # Alt İşlem & Klasik Onay Kutuları Alanı
        bot_box = QtWidgets.QFrame()
        bot_box.setStyleSheet("background:#E2E8F0; border:1px solid #94A3B8; border-radius:2px;")
        bl = QtWidgets.QHBoxLayout(bot_box)
        bl.setContentsMargins(6, 6, 6, 6)
        bl.setSpacing(8)

        act_btns = QtWidgets.QHBoxLayout()
        act_btns.setSpacing(6)
        self.btn_fise_aktar = zirve_metal_btn("Fişe Aktar F3", min_h=28, primary_blue=True)
        self.btn_fisi_kaydet = zirve_metal_btn("Fişi Kaydet F2", min_h=28, primary_blue=True)
        self.btn_cikis = zirve_metal_btn("Çıkış Esc", text_color="#8B0000", min_h=28)
        act_btns.addWidget(self.btn_fise_aktar)
        act_btns.addWidget(self.btn_fisi_kaydet)
        act_btns.addWidget(self.btn_cikis)
        bl.addLayout(act_btns)

        chk_grid = QtWidgets.QGridLayout()
        chk_grid.setHorizontalSpacing(10)
        chk_grid.setVerticalSpacing(2)
        self.chk_enter_in = QtWidgets.QCheckBox("Enter tuşu ile bir alt satıra in (Tutar da)")
        self.chk_enter_in.setChecked(True)
        self.chk_goster_bilgi = QtWidgets.QCheckBox("Fiş giriş bilgilerini göster Alt+G")
        self.chk_goster_bilgi.setChecked(True)
        self.chk_kapat_bosalt = QtWidgets.QCheckBox("Kapat.hes.kodunu boşalt Alt+C")
        self.chk_cari_ekle = QtWidgets.QCheckBox("Cari adını muavin açıklamasına ekle Alt+M")
        self.chk_koda_gore = QtWidgets.QCheckBox("Hesap planı koda göre sıralı gelsin Alt+P")
        self.chk_firma_al = QtWidgets.QCheckBox("Üstat fiş giriş bilgilerini firma kayıtlarından al")
        chk_grid.addWidget(self.chk_enter_in, 0, 0)
        chk_grid.addWidget(self.chk_goster_bilgi, 0, 1)
        chk_grid.addWidget(self.chk_kapat_bosalt, 0, 2)
        chk_grid.addWidget(self.chk_cari_ekle, 1, 0)
        chk_grid.addWidget(self.chk_koda_gore, 1, 1)
        chk_grid.addWidget(self.chk_firma_al, 1, 2)
        bl.addLayout(chk_grid, 1)

        ay_box = QtWidgets.QVBoxLayout()
        ay_box.setSpacing(2)
        ay_box.addWidget(QtWidgets.QLabel("Çalışma Ayı (F9)"))
        self.cmb_calisma_ayi = QtWidgets.QComboBox()
        aylar = [
            "01 - Ocak", "02 - Şubat", "03 - Mart", "04 - Nisan",
            "05 - Mayıs", "06 - Haziran", "07 - Temmuz", "08 - Ağustos",
            "09 - Eylül", "10 - Ekim", "11 - Kasım", "12 - Aralık",
        ]
        self.cmb_calisma_ayi.addItems(aylar)
        self.cmb_calisma_ayi.setCurrentIndex(max(0, QtCore.QDate.currentDate().month() - 1))
        ay_box.addWidget(self.cmb_calisma_ayi)
        bl.addLayout(ay_box)

        root.addWidget(bot_box)

        # Sinyaller
        self.ed_tanim_bul.textChanged.connect(self._populate_tanim_list)
        self.btn_filtrele.clicked.connect(lambda: self._populate_tanim_list(self.ed_tanim_bul.text()))
        self.lst_tanimlar.currentRowChanged.connect(self._on_tanim_selected)
        self.tbl_formula.itemChanged.connect(self._on_formula_item_changed)
        self.btn_satir_ekle.clicked.connect(lambda: self._append_formula_row({}))
        self.btn_satir_sil.clicked.connect(self._delete_selected_row)
        self.btn_hesapla.clicked.connect(self.recalculate_formulas)
        self.btn_tanim_yeni.clicked.connect(self._new_tanim)
        self.btn_tanim_kaydet.clicked.connect(self._save_current_tanim)
        self.btn_tanim_sil.clicked.connect(self._delete_current_tanim)
        self.btn_fise_aktar.clicked.connect(self.transfer_to_grid)
        self.btn_fisi_kaydet.clicked.connect(self.save_to_voucher)
        self.btn_cikis.clicked.connect(self.reject)

        QtWidgets.QShortcut(QtGui.QKeySequence("F2"), self, activated=self.save_to_voucher)
        QtWidgets.QShortcut(QtGui.QKeySequence("F3"), self, activated=self.transfer_to_grid)
        QtWidgets.QShortcut(QtGui.QKeySequence("F6"), self, activated=self.ed_tanim_bul.setFocus)
        QtWidgets.QShortcut(QtGui.QKeySequence("F8"), self, activated=self.lst_tanimlar.setFocus)
        QtWidgets.QShortcut(QtGui.QKeySequence("Escape"), self, activated=self.reject)

        self._populate_tanim_list()

    @staticmethod
    def _parse_tr_num(val: str) -> float:
        t = (val or "").strip().replace("TL", "").replace(" ", "")
        if not t:
            return 0.0
        if "," in t and "." in t:
            t = t.replace(".", "").replace(",", ".")
        elif "," in t:
            t = t.replace(",", ".")
        try:
            return float(t)
        except ValueError:
            return 0.0

    def _pick_top_hesap(self) -> None:
        dlg = ZirveHesapPlaniDialog(self.repo, self.firma_id, parent=self)
        if dlg.exec_() == QtWidgets.QDialog.Accepted and dlg.selected_hesap_kodu:
            self.ed_hesap_kodu.setText(dlg.selected_hesap_kodu)

    def _populate_tanim_list(self, arama: str = "") -> None:
        q = (arama or "").strip().lower()
        self.lst_tanimlar.blockSignals(True)
        self.lst_tanimlar.clear()
        for t in self._tanimlar:
            ad = str(t.get("ad") or "")
            if q and q not in ad.lower():
                continue
            it = QtWidgets.QListWidgetItem(ad)
            it.setData(QtCore.Qt.UserRole, ad)
            self.lst_tanimlar.addItem(it)
        self.lst_tanimlar.blockSignals(False)
        if self.lst_tanimlar.count() > 0:
            self.lst_tanimlar.setCurrentRow(0)
            self._on_tanim_selected(0)

    def _on_tanim_selected(self, row: int) -> None:
        if row < 0:
            return
        it = self.lst_tanimlar.item(row)
        if not it:
            return
        ad = it.data(QtCore.Qt.UserRole)
        tanim = next((x for x in self._tanimlar if x.get("ad") == ad), None)
        if not tanim:
            return
        self._updating = True
        self.tbl_formula.setRowCount(0)
        for s in tanim.get("satirlar") or []:
            self._append_formula_row(s, trigger_recalc=False)
        self._updating = False
        self.recalculate_formulas()

    def _append_formula_row(self, s: dict[str, Any], trigger_recalc: bool = True) -> None:
        prev = self._updating
        self._updating = True
        r = self.tbl_formula.rowCount()
        self.tbl_formula.insertRow(r)

        alan = str(s.get("alan") or f"A{r + 1}")
        hesap = str(s.get("hesap") or "")
        ba = str(s.get("ba") or "Borçlu")
        tur = str(s.get("tur") or "Elle Girilecek")
        tutar = float(s.get("tutar") or 0.0)
        aciklama = str(s.get("aciklama") or "")
        iliskili = str(s.get("iliskili") or "")
        isaret = str(s.get("isaret") or "")
        katsayi = str(s.get("katsayi") or "0")

        it_alan = QtWidgets.QTableWidgetItem(alan)
        it_alan.setTextAlignment(QtCore.Qt.AlignCenter)
        self.tbl_formula.setItem(r, 0, it_alan)
        self.tbl_formula.setItem(r, 1, QtWidgets.QTableWidgetItem(hesap))

        cmb_ba = QtWidgets.QComboBox()
        cmb_ba.addItems(["Borçlu", "Alacaklı"])
        idx_ba = cmb_ba.findText(ba)
        if idx_ba >= 0:
            cmb_ba.setCurrentIndex(idx_ba)
        cmb_ba.currentIndexChanged.connect(self.recalculate_formulas)
        self.tbl_formula.setCellWidget(r, 2, cmb_ba)

        cmb_tur = QtWidgets.QComboBox()
        cmb_tur.addItems(["Elle Girilecek", "Hesaplanacak", "Kapatılacak", "Sabit"])
        idx_tur = cmb_tur.findText(tur)
        if idx_tur >= 0:
            cmb_tur.setCurrentIndex(idx_tur)
        cmb_tur.currentIndexChanged.connect(self.recalculate_formulas)
        self.tbl_formula.setCellWidget(r, 3, cmb_tur)

        it_tutar = QtWidgets.QTableWidgetItem(f"{tutar:,.2f}".replace(",", "X").replace(".", ",").replace("X", "."))
        it_tutar.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
        self.tbl_formula.setItem(r, 4, it_tutar)

        self.tbl_formula.setItem(r, 5, QtWidgets.QTableWidgetItem(aciklama))

        it_il = QtWidgets.QTableWidgetItem(iliskili)
        it_il.setTextAlignment(QtCore.Qt.AlignCenter)
        self.tbl_formula.setItem(r, 6, it_il)

        cmb_is = QtWidgets.QComboBox()
        cmb_is.addItems(["", "*", "/", "+", "-"])
        idx_is = cmb_is.findText(isaret)
        if idx_is >= 0:
            cmb_is.setCurrentIndex(idx_is)
        cmb_is.currentIndexChanged.connect(self.recalculate_formulas)
        self.tbl_formula.setCellWidget(r, 7, cmb_is)

        it_kat = QtWidgets.QTableWidgetItem(katsayi)
        it_kat.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
        self.tbl_formula.setItem(r, 8, it_kat)

        self._updating = prev
        if trigger_recalc:
            self.recalculate_formulas()

    def _cell_text(self, r: int, c: int) -> str:
        w = self.tbl_formula.cellWidget(r, c)
        if isinstance(w, QtWidgets.QComboBox):
            return w.currentText().strip()
        it = self.tbl_formula.item(r, c)
        return it.text().strip() if it else ""

    def _on_formula_item_changed(self, item: QtWidgets.QTableWidgetItem) -> None:
        if self._updating:
            return
        if item.column() in (0, 4, 6, 8):
            self.recalculate_formulas()

    def recalculate_formulas(self) -> None:
        if self._updating:
            return
        self._updating = True
        try:
            alan_map: dict[str, float] = {}
            rows = self.tbl_formula.rowCount()

            # 1. Geçiş: Elle Girilecek ve Sabit değerler
            for r in range(rows):
                alan = self._cell_text(r, 0).upper()
                tur = self._cell_text(r, 3)
                tutar = self._parse_tr_num(self._cell_text(r, 4))
                if tur in ("Elle Girilecek", "Sabit") and alan:
                    alan_map[alan] = tutar

            # 2. Geçiş: Hesaplanacak satırlar
            for r in range(rows):
                alan = self._cell_text(r, 0).upper()
                tur = self._cell_text(r, 3)
                if tur != "Hesaplanacak":
                    continue
                iliskili = self._cell_text(r, 6).upper()
                isaret = self._cell_text(r, 7)
                katsayi = self._parse_tr_num(self._cell_text(r, 8))
                baz = alan_map.get(iliskili, 0.0)
                if isaret == "*":
                    val = baz * katsayi
                elif isaret == "/":
                    val = (baz / katsayi) if katsayi != 0 else 0.0
                elif isaret == "+":
                    val = baz + katsayi
                elif isaret == "-":
                    val = baz - katsayi
                else:
                    val = baz
                val = round(val, 2)
                if alan:
                    alan_map[alan] = val
                it_t = self.tbl_formula.item(r, 4)
                if it_t is None:
                    it_t = QtWidgets.QTableWidgetItem()
                    it_t.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                    self.tbl_formula.setItem(r, 4, it_t)
                it_t.setText(f"{val:,.2f}".replace(",", "X").replace(".", ",").replace("X", "."))

            # 3. Geçiş: Borç/Alacak toplamları ve Kapatılacak satırlar
            top_b = 0.0
            top_a = 0.0
            kapat_rows: list[int] = []
            for r in range(rows):
                tur = self._cell_text(r, 3)
                if tur == "Kapatılacak":
                    kapat_rows.append(r)
                    continue
                ba = self._cell_text(r, 2)
                tutar = self._parse_tr_num(self._cell_text(r, 4))
                if ba == "Borçlu":
                    top_b += tutar
                else:
                    top_a += tutar

            for r in kapat_rows:
                ba = self._cell_text(r, 2)
                fark_kap = round(abs(top_b - top_a), 2)
                it_t = self.tbl_formula.item(r, 4)
                if it_t is None:
                    it_t = QtWidgets.QTableWidgetItem()
                    it_t.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                    self.tbl_formula.setItem(r, 4, it_t)
                it_t.setText(f"{fark_kap:,.2f}".replace(",", "X").replace(".", ",").replace("X", "."))
                if ba == "Borçlu":
                    top_b += fark_kap
                else:
                    top_a += fark_kap

            top_b = round(top_b, 2)
            top_a = round(top_a, 2)
            fark = round(abs(top_b - top_a), 2)
            if fark < 0.01:
                self.lbl_denge.setText(
                    f"Borç: {fmt_money(top_b)} TL  |  Alacak: {fmt_money(top_a)} TL  |  ✓ DENGEDE"
                )
                self.lbl_denge.setStyleSheet("font-weight:bold; color:#15803D; padding:2px 8px;")
            else:
                self.lbl_denge.setText(
                    f"Borç: {fmt_money(top_b)} TL  |  Alacak: {fmt_money(top_a)} TL  |  FARK: {fmt_money(fark)} TL"
                )
                self.lbl_denge.setStyleSheet("font-weight:bold; color:#B91C1C; padding:2px 8px;")
        finally:
            self._updating = False

    def _delete_selected_row(self) -> None:
        r = self.tbl_formula.currentRow()
        if r >= 0:
            self.tbl_formula.removeRow(r)
            self.recalculate_formulas()

    def _collect_tanim_rows(self) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for r in range(self.tbl_formula.rowCount()):
            out.append({
                "alan": self._cell_text(r, 0),
                "hesap": self._cell_text(r, 1),
                "ba": self._cell_text(r, 2),
                "tur": self._cell_text(r, 3),
                "tutar": self._parse_tr_num(self._cell_text(r, 4)),
                "aciklama": self._cell_text(r, 5),
                "iliskili": self._cell_text(r, 6),
                "isaret": self._cell_text(r, 7),
                "katsayi": self._cell_text(r, 8),
            })
        return out

    def _new_tanim(self) -> None:
        ad, ok = QtWidgets.QInputDialog.getText(self, "Yeni Üstad Tanımı", "Tanım Adı:")
        if not ok or not ad.strip():
            return
        yeni = {
            "ad": ad.strip(),
            "satirlar": [
                {"alan": "A1", "hesap": "100.01", "ba": "Borçlu", "tur": "Elle Girilecek", "tutar": 0.0, "aciklama": ad.strip(), "iliskili": "", "isaret": "", "katsayi": "0"},
                {"alan": "A2", "hesap": "600.01", "ba": "Alacaklı", "tur": "Kapatılacak", "tutar": 0.0, "aciklama": ad.strip(), "iliskili": "", "isaret": "", "katsayi": "0"},
            ],
        }
        self._tanimlar.append(yeni)
        _save_kv_json(self.repo, self._kv_key, self._tanimlar)
        self._populate_tanim_list(self.ed_tanim_bul.text())
        self.lst_tanimlar.setCurrentRow(self.lst_tanimlar.count() - 1)

    def _save_current_tanim(self) -> None:
        it = self.lst_tanimlar.currentItem()
        if not it:
            return
        ad = it.data(QtCore.Qt.UserRole)
        satirlar = self._collect_tanim_rows()
        for s in satirlar:
            s["tutar"] = 0.0
        for t in self._tanimlar:
            if t.get("ad") == ad:
                t["satirlar"] = satirlar
                break
        _save_kv_json(self.repo, self._kv_key, self._tanimlar)

    def _delete_current_tanim(self) -> None:
        it = self.lst_tanimlar.currentItem()
        if not it or len(self._tanimlar) <= 1:
            return
        ad = it.data(QtCore.Qt.UserRole)
        self._tanimlar = [t for t in self._tanimlar if t.get("ad") != ad]
        _save_kv_json(self.repo, self._kv_key, self._tanimlar)
        self._populate_tanim_list(self.ed_tanim_bul.text())

    def _build_voucher_lines(self) -> list[dict[str, Any]]:
        self.recalculate_formulas()
        ev_tarih = self.dt_evrak.date().toString("yyyy-MM-dd")
        ev_no = f"{self.ed_seri.text().strip()}{self.ed_evrak_no.text().strip()}".strip()
        bt_txt = self.cmb_bt.currentText().split("-")[0].strip()
        bt_map = {"1": "FT", "2": "MR", "3": "SM", "4": "MK", "5": "DK", "8": "DG"}
        bt = bt_map.get(bt_txt, "FT")
        genel_acik = self.ed_aciklama.text().strip()
        satirlar: list[dict[str, Any]] = []
        for r in range(self.tbl_formula.rowCount()):
            kod = self._cell_text(r, 1)
            tutar = round(self._parse_tr_num(self._cell_text(r, 4)), 2)
            if not kod or tutar <= 0:
                continue
            ba = self._cell_text(r, 2)
            acik = self._cell_text(r, 5) or genel_acik or "Üstad Fiş Kaydı"
            satirlar.append({
                "hesap_kodu": kod,
                "hesap_adi": acik,
                "evrak_tarihi": ev_tarih,
                "evrak_no": ev_no,
                "belge_turu": bt,
                "aciklama": acik,
                "borc": tutar if ba == "Borçlu" else 0.0,
                "alacak": tutar if ba == "Alacaklı" else 0.0,
                "kdv_orani": 0.0,
            })
        return satirlar

    def transfer_to_grid(self) -> None:
        satirlar = self._build_voucher_lines()
        if not satirlar:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Üstad Fiş", "Aktarılacak tutarlı satır bulunamadı.")
            return
        self.evrak_tarihi_iso = self.dt_evrak.date().toString("yyyy-MM-dd")
        tanim_ad = self.lst_tanimlar.currentItem().text() if self.lst_tanimlar.currentItem() else "Üstad Fiş"
        self.fis_aciklama = self.ed_aciklama.text().strip() or tanim_ad
        self.transferred_rows = satirlar
        self.accept()

    def save_to_voucher(self) -> int | None:
        satirlar = self._build_voucher_lines()
        if not satirlar:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Üstad Fiş", "Kaydedilecek tutarlı satır bulunamadı.")
            return None
        for s in satirlar:
            kod = s["hesap_kodu"]
            if not self.repo.get_hesap(self.firma_id, kod):
                tip = "NAZIM" if kod.startswith("9") else ("GIDER" if kod.startswith("7") else "AKTIF")
                self.repo.ensure_alt_hesap(self.firma_id, kod, s["aciklama"][:40].upper(), tip)
        tanim_ad = self.lst_tanimlar.currentItem().text() if self.lst_tanimlar.currentItem() else "Üstad Fiş"
        acik = self.ed_aciklama.text().strip() or f"Üstad Fiş — {tanim_ad}"
        ev_tarih = self.dt_evrak.date().toString("yyyy-MM-dd")
        fis_id = self.repo.save_muhasebe_fisi(
            self.firma_id,
            "MAHSUP",
            ev_tarih,
            acik,
            satirlar,
            kaynak_modul="USTAD_FIS",
        )
        self.saved_fis_id = fis_id
        self.accept()
        return fis_id

