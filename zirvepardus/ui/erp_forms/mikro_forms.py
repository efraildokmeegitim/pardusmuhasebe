"""Mikro Jump / Fly v17 için tamamen bağımsız yerel ERP formları.

Zirve Finansman veya Logo Tiger bileşenlerini içermez; Mikro'nun kendine özgü
antrasit/turkuaz (#263238 / #00838F) görünümü, 6 haneli menü kodları (011100, 041110,
072100, 082100), kompakt 2 sütunlu tanıtım kartı yapısı, evrak seri/sıra alanları
ve Alt+S Sakla / ESC Çıkış kısayollarıyla tasarlanmıştır.
"""

from __future__ import annotations

from typing import Any

from PyQt5 import QtCore, QtGui, QtWidgets

from zirvepardus.db.repository import Repository, fmt_money
from zirvepardus.ui.erp_forms.pickers import ErpCariKodWidget
from zirvepardus.ui.widgets import attach_hesap_picker

_MIKRO_STYLE = """
QDialog {
    background-color: #EFF5F5;
    font-family: "DejaVu Sans", "Segoe UI", Tahoma, sans-serif;
}
QGroupBox {
    background-color: #FFFFFF;
    border: 1px solid #B2DFDB;
    border-radius: 4px;
    margin-top: 8px;
    padding-top: 10px;
    font-weight: bold;
    color: #006064;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 10px;
    padding: 0 5px;
    background-color: #EFF5F5;
}
QLineEdit, QComboBox, QDoubleSpinBox, QSpinBox, QDateEdit, QPlainTextEdit {
    background-color: #FFFFFF;
    border: 1px solid #80CBC4;
    border-radius: 3px;
    padding: 4px 7px;
    font-size: 11px;
    color: #263238;
}
QLineEdit:focus, QComboBox:focus, QDoubleSpinBox:focus, QDateEdit:focus, QPlainTextEdit:focus {
    border: 1.5px solid #00838F;
}
"""


def _build_mikro_header(mikro_kod: str, title: str, right_hint: str) -> QtWidgets.QFrame:
    bar = QtWidgets.QFrame()
    bar.setStyleSheet(
        "QFrame { background-color: #263238; border-bottom: 3px solid #00838F; } "
        "QLabel { background: transparent; border: none; }"
    )
    hl = QtWidgets.QHBoxLayout(bar)
    hl.setContentsMargins(14, 9, 14, 9)
    hl.setSpacing(10)

    badge = QtWidgets.QLabel(f"MİKRO {mikro_kod}")
    badge.setStyleSheet(
        "background-color: #00838F; color: #FFFFFF; font-weight: bold; "
        "font-size: 10px; padding: 3px 9px; border-radius: 3px;"
    )
    hl.addWidget(badge)

    lbl_t = QtWidgets.QLabel(title)
    lbl_t.setStyleSheet("color: #80DEEA; font-weight: bold; font-size: 13px;")
    hl.addWidget(lbl_t)
    hl.addStretch(1)

    lbl_h = QtWidgets.QLabel(right_hint)
    lbl_h.setStyleSheet("color: #B0BEC5; font-size: 10.5px; font-weight: bold;")
    hl.addWidget(lbl_h)
    return bar


class MikroCariKartForm(QtWidgets.QDialog):
    """Mikro Jump/Fly (041110) Cari Hesap Tanıtım Kartı — Kompakt 2 Sütunlu Mikro Yerleşimi."""

    def __init__(
        self,
        repo: Repository,
        firma_id: int,
        mode: str = "NEW",
        cari_data: dict[str, Any] | None = None,
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self._cari_id: int | None = int(cari_data["id"]) if cari_data and cari_data.get("id") else None
        self.saved_cari_id: int | None = self._cari_id

        self.setModal(True)
        self.setMinimumSize(780, 500)
        self.setStyleSheet(_MIKRO_STYLE)
        self.setWindowTitle("041110 - Cari Hesap Tanıtım Kartı")

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(_build_mikro_header("041110", "Cari Hesap Tanıtım Kartı", "Alt+S Sakla  •  ESC Çıkış"))

        body = QtWidgets.QWidget()
        bv = QtWidgets.QVBoxLayout(body)
        bv.setContentsMargins(14, 10, 14, 12)
        bv.setSpacing(10)

        # 3 Sekmeli Kurumsal Mikro 041110 Cari Hesap Tanıtım Kartı
        self.tabs = QtWidgets.QTabWidget()
        self.tabs.setUsesScrollButtons(False)
        self.tabs.setStyleSheet(
            "QTabBar::tab { background: #CFD8DC; color: #263238; min-width: 185px; padding: 7px 14px; font-weight: bold; font-size: 11px; } "
            "QTabBar::tab:selected { background: #FFFFFF; color: #006064; border-top: 3px solid #00838F; }"
        )

        self.txt_kod = QtWidgets.QLineEdit()
        self.txt_unvan = QtWidgets.QLineEdit()
        self.cmb_tip = QtWidgets.QComboBox()
        self.cmb_tip.addItem("Müşteri / Alıcı (120)", "ALICI")
        self.cmb_tip.addItem("Satıcı / Tedarikçi (320)", "SATICI")
        self.cmb_tip.addItem("Müşteri + Satıcı", "ALICI_SATICI")
        self.txt_grup = QtWidgets.QLineEdit()
        self.txt_vd = QtWidgets.QLineEdit()
        self.txt_vkn = QtWidgets.QLineEdit()
        self.txt_muh = QtWidgets.QLineEdit("120.01")
        self.txt_tel = QtWidgets.QLineEdit()
        self.txt_eposta = QtWidgets.QLineEdit()
        self.spn_risk = QtWidgets.QDoubleSpinBox()
        self.spn_risk.setRange(0.0, 999_999_999.0)
        self.spn_risk.setGroupSeparatorShown(True)
        self.spn_risk.setSuffix(" ₺")
        self.txt_adres = QtWidgets.QLineEdit()
        self.txt_yetkili = QtWidgets.QLineEdit()
        self.spn_vade_gun = QtWidgets.QSpinBox()
        self.spn_vade_gun.setRange(0, 365)
        self.spn_vade_gun.setSuffix(" Gün")
        self.cmb_efatura = QtWidgets.QComboBox()
        self.cmb_efatura.addItem("e-Arşiv Fatura", "EARSIV")
        self.cmb_efatura.addItem("e-Fatura Temel", "TEMEL")
        self.cmb_efatura.addItem("e-Fatura Ticari", "TICARI")

        t_genel = QtWidgets.QWidget()
        g1 = QtWidgets.QGridLayout(t_genel)
        g1.setContentsMargins(14, 14, 14, 14)
        g1.setSpacing(10)
        g1.addWidget(QtWidgets.QLabel("Cari Kodu (*):"), 0, 0)
        g1.addWidget(self.txt_kod, 0, 1)
        g1.addWidget(QtWidgets.QLabel("Cari Tipi:"), 0, 2)
        g1.addWidget(self.cmb_tip, 0, 3)
        g1.addWidget(QtWidgets.QLabel("Cari Ünvanı (*):"), 1, 0)
        g1.addWidget(self.txt_unvan, 1, 1, 1, 3)
        g1.addWidget(QtWidgets.QLabel("Vergi Dairesi:"), 2, 0)
        g1.addWidget(self.txt_vd, 2, 1)
        vkn_box = QtWidgets.QHBoxLayout()
        vkn_box.setContentsMargins(0, 0, 0, 0)
        vkn_box.setSpacing(6)
        vkn_box.addWidget(self.txt_vkn, 1)
        self.lbl_vkn_durum = QtWidgets.QLabel("VKN/TCKN")
        self.lbl_vkn_durum.setStyleSheet("font-size: 10.5px; font-weight: bold; color: #64748B;")
        vkn_box.addWidget(self.lbl_vkn_durum)
        g1.addWidget(QtWidgets.QLabel("VKN / TCKN:"), 2, 2)
        g1.addLayout(vkn_box, 2, 3)
        g1.addWidget(QtWidgets.QLabel("Grup Kodu:"), 3, 0)
        g1.addWidget(self.txt_grup, 3, 1)
        g1.addWidget(QtWidgets.QLabel("Yetkili Kişi:"), 3, 2)
        g1.addWidget(self.txt_yetkili, 3, 3)
        g1.setRowStretch(4, 1)
        self.tabs.addTab(t_genel, "Genel ve Kimlik")

        t_ilet = QtWidgets.QWidget()
        g2 = QtWidgets.QGridLayout(t_ilet)
        g2.setContentsMargins(14, 14, 14, 14)
        g2.setSpacing(10)
        g2.addWidget(QtWidgets.QLabel("Telefon:"), 0, 0)
        g2.addWidget(self.txt_tel, 0, 1)
        g2.addWidget(QtWidgets.QLabel("E-Posta:"), 0, 2)
        g2.addWidget(self.txt_eposta, 0, 3)
        g2.addWidget(QtWidgets.QLabel("Açık Adres:"), 1, 0)
        g2.addWidget(self.txt_adres, 1, 1, 1, 3)
        g2.setRowStretch(2, 1)
        self.tabs.addTab(t_ilet, "Adres ve İletişim")

        t_fin = QtWidgets.QWidget()
        g3 = QtWidgets.QGridLayout(t_fin)
        g3.setContentsMargins(14, 14, 14, 14)
        g3.setSpacing(10)
        g3.addWidget(QtWidgets.QLabel("Muhasebe Kodu:"), 0, 0)
        g3.addWidget(attach_hesap_picker(self.txt_muh, self.repo, self.firma_id, self), 0, 1)
        g3.addWidget(QtWidgets.QLabel("Risk Limiti:"), 0, 2)
        g3.addWidget(self.spn_risk, 0, 3)
        g3.addWidget(QtWidgets.QLabel("e-Belge Senaryosu:"), 1, 0)
        g3.addWidget(self.cmb_efatura, 1, 1)
        g3.addWidget(QtWidgets.QLabel("Ödeme Vadesi:"), 1, 2)
        g3.addWidget(self.spn_vade_gun, 1, 3)
        g3.setRowStretch(2, 1)
        self.tabs.addTab(t_fin, "Muhasebe ve Finans")

        bv.addWidget(self.tabs, 1)

        btn_row = QtWidgets.QHBoxLayout()
        self.btn_switch_edit = QtWidgets.QPushButton("✏️ Değiştir")
        self.btn_switch_edit.clicked.connect(lambda: self._set_readonly(False))
        btn_row.addWidget(self.btn_switch_edit)
        btn_row.addStretch(1)

        self.btn_save = QtWidgets.QPushButton("Alt+S • Sakla")
        self.btn_save.setCursor(QtCore.Qt.PointingHandCursor)
        self.btn_save.setStyleSheet(
            "QPushButton { background-color: #00838F; color: #FFFFFF; font-weight: bold; "
            "padding: 7px 22px; border: 1px solid #006064; border-radius: 3px; font-size: 11.5px; }"
            "QPushButton:hover { background-color: #0097A7; }"
        )
        self.btn_save.clicked.connect(self._on_save)
        btn_cancel = QtWidgets.QPushButton("ESC • Çıkış")
        btn_cancel.setStyleSheet(
            "QPushButton { background-color: #FFFFFF; color: #37474F; font-weight: bold; "
            "padding: 7px 18px; border: 1px solid #B0BEC5; border-radius: 3px; font-size: 11.5px; }"
        )
        btn_cancel.clicked.connect(self.reject)
        btn_row.addWidget(self.btn_save)
        btn_row.addWidget(btn_cancel)
        bv.addLayout(btn_row)
        root.addWidget(body, 1)

        for seq in ("Alt+S", "F2"):
            QtWidgets.QShortcut(QtGui.QKeySequence(seq), self, self._on_save)
        self.cmb_tip.currentIndexChanged.connect(self._auto_muh)
        self.txt_vkn.textChanged.connect(self._validate_vkn_live)

        if cari_data:
            self._load_data(cari_data)
        else:
            tum = self.repo.list_cariler(self.firma_id)
            self.txt_kod.setText(f"CRI-{len(tum) + 1:03d}")
        self._validate_vkn_live()
        self._set_readonly(mode == "INSPECT")

    def _validate_vkn_live(self) -> None:
        v = self.txt_vkn.text().strip()
        if not v:
            self.lbl_vkn_durum.setText("Boş")
            self.lbl_vkn_durum.setStyleSheet("font-size: 10.5px; font-weight: bold; color: #64748B;")
        elif v.isdigit() and len(v) == 10:
            self.lbl_vkn_durum.setText("VKN ✓")
            self.lbl_vkn_durum.setStyleSheet("font-size: 10.5px; font-weight: bold; color: #0F766E;")
        elif v.isdigit() and len(v) == 11:
            self.lbl_vkn_durum.setText("TCKN ✓")
            self.lbl_vkn_durum.setStyleSheet("font-size: 10.5px; font-weight: bold; color: #0F766E;")
        else:
            self.lbl_vkn_durum.setText("10/11 Hane!")
            self.lbl_vkn_durum.setStyleSheet("font-size: 10.5px; font-weight: bold; color: #B45309;")

    def _auto_muh(self) -> None:
        if self._cari_id:
            return
        self.txt_muh.setText("320.01" if self.cmb_tip.currentData() == "SATICI" else "120.01")

    def _load_data(self, c: dict[str, Any]) -> None:
        self.txt_kod.setText(str(c.get("kod") or ""))
        self.txt_unvan.setText(str(c.get("unvan") or ""))
        idx = self.cmb_tip.findData(c.get("cari_tipi") or "ALICI")
        if idx >= 0:
            self.cmb_tip.setCurrentIndex(idx)
        self.txt_vd.setText(str(c.get("vergi_dairesi") or ""))
        self.txt_vkn.setText(str(c.get("vergi_no") or ""))
        self.txt_grup.setText(str(c.get("grup_kodu") or ""))
        self.txt_muh.setText(str(c.get("muhasebe_kodu") or "120.01"))
        self.txt_tel.setText(str(c.get("telefon") or ""))
        self.txt_eposta.setText(str(c.get("eposta") or ""))
        self.spn_risk.setValue(float(c.get("risk_limiti") or 0.0))
        self.txt_adres.setText(str(c.get("adres") or ""))
        self.txt_yetkili.setText(str(c.get("yetkili") or ""))
        self.spn_vade_gun.setValue(int(c.get("vade_gun") or 0))
        ef_idx = self.cmb_efatura.findData(c.get("efatura_senaryo") or "EARSIV")
        if ef_idx >= 0:
            self.cmb_efatura.setCurrentIndex(ef_idx)

    def _set_readonly(self, ro: bool) -> None:
        for w in self.findChildren(QtWidgets.QLineEdit):
            w.setReadOnly(ro)
        for w in self.findChildren(QtWidgets.QAbstractSpinBox):
            w.setReadOnly(ro)
        for w in self.findChildren(QtWidgets.QComboBox):
            w.setEnabled(not ro)
        self.btn_save.setVisible(not ro)
        self.btn_switch_edit.setVisible(ro)

    def _on_save(self) -> None:
        if not self.btn_save.isVisible():
            return
        kod = self.txt_kod.text().strip().upper()
        unvan = self.txt_unvan.text().strip()
        if not kod or not unvan:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Eksik Bilgi", "Cari Kodu ve Cari Ünvanı giriniz.")
            return
        try:
            self.saved_cari_id = self.repo.upsert_cari(
                firma_id=self.firma_id,
                kod=kod,
                unvan=unvan,
                cari_tipi=self.cmb_tip.currentData() or "ALICI",
                vergi_dairesi=self.txt_vd.text().strip(),
                vergi_no=self.txt_vkn.text().strip(),
                telefon=self.txt_tel.text().strip(),
                adres=self.txt_adres.text().strip(),
                risk_limiti=self.spn_risk.value(),
                muhasebe_kodu=self.txt_muh.text().strip() or "120.01",
                eposta=self.txt_eposta.text().strip(),
                cari_id=self._cari_id,
                yetkili=self.txt_yetkili.text().strip(),
                vade_gun=int(self.spn_vade_gun.value()),
                grup_kodu=self.txt_grup.text().strip(),
                efatura_senaryo=self.cmb_efatura.currentData() or "EARSIV",
            )
            self.accept()
        except Exception as exc:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Hata", str(exc))


class MikroStokKartForm(QtWidgets.QDialog):
    """Mikro Jump/Fly (011100) Stok Tanıtım Kartı."""

    def __init__(
        self,
        repo: Repository,
        firma_id: int,
        mode: str = "NEW",
        stok_data: dict[str, Any] | None = None,
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self._stok_id: int | None = int(stok_data["id"]) if stok_data and stok_data.get("id") else None
        self.saved_stok_id: int | None = self._stok_id

        self.setModal(True)
        self.setMinimumSize(740, 440)
        self.setStyleSheet(_MIKRO_STYLE)
        self.setWindowTitle("011100 - Stok Tanıtım Kartı")

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(_build_mikro_header("011100", "Stok Tanıtım Kartı", "Alt+S Sakla  •  ESC Çıkış"))

        body = QtWidgets.QWidget()
        bv = QtWidgets.QVBoxLayout(body)
        bv.setContentsMargins(14, 10, 14, 12)
        bv.setSpacing(10)

        # 3 Sekmeli Kurumsal Mikro 011100 Stok Tanıtım Kartı
        self.tabs = QtWidgets.QTabWidget()
        self.tabs.setUsesScrollButtons(False)
        self.tabs.setStyleSheet(
            "QTabBar::tab { background: #CFD8DC; color: #263238; min-width: 185px; padding: 7px 14px; font-weight: bold; font-size: 11px; } "
            "QTabBar::tab:selected { background: #FFFFFF; color: #006064; border-top: 3px solid #00838F; }"
        )

        self.txt_kod = QtWidgets.QLineEdit()
        self.txt_ad = QtWidgets.QLineEdit()
        self.txt_barkod = QtWidgets.QLineEdit()
        self.cmb_birim = QtWidgets.QComboBox()
        self.cmb_birim.addItems(["Adet", "Kg", "Kutu", "Paket", "Litre", "Metre"])
        self.cmb_kdv = QtWidgets.QComboBox()
        for r in (20.0, 10.0, 1.0, 0.0):
            self.cmb_kdv.addItem(f"% {r:.0f}", r)
        self.spn_alis = QtWidgets.QDoubleSpinBox()
        self.spn_alis.setRange(0.0, 999_999_999.0)
        self.spn_alis.setSuffix(" ₺")
        self.spn_satis = QtWidgets.QDoubleSpinBox()
        self.spn_satis.setRange(0.0, 999_999_999.0)
        self.spn_satis.setSuffix(" ₺")
        self.spn_kritik = QtWidgets.QDoubleSpinBox()
        self.spn_kritik.setRange(0.0, 999_999.0)
        self.spn_kritik.setValue(5.0)
        self.txt_alis_muh = QtWidgets.QLineEdit("153.20")
        self.txt_satis_muh = QtWidgets.QLineEdit("600.20")

        t_genel = QtWidgets.QWidget()
        s1 = QtWidgets.QGridLayout(t_genel)
        s1.setContentsMargins(14, 14, 14, 14)
        s1.setSpacing(10)
        self.cmb_birim2 = QtWidgets.QComboBox()
        self.cmb_birim2.addItems(["", "Koli", "Paket", "Kutu", "Palet"])
        self.spn_birim2_kat = QtWidgets.QDoubleSpinBox()
        self.spn_birim2_kat.setRange(1.0, 999_999.0)
        self.spn_birim2_kat.setValue(1.0)
        self.txt_depo = QtWidgets.QLineEdit("Merkez Depo")
        self.chk_seri = QtWidgets.QCheckBox("Seri / Lot Takibi")
        s1.addWidget(QtWidgets.QLabel("Stok Kodu (*):"), 0, 0)
        s1.addWidget(self.txt_kod, 0, 1)
        s1.addWidget(QtWidgets.QLabel("Ana Birim:"), 0, 2)
        s1.addWidget(self.cmb_birim, 0, 3)
        s1.addWidget(QtWidgets.QLabel("Stok İsmi (*):"), 1, 0)
        s1.addWidget(self.txt_ad, 1, 1, 1, 3)
        b_box = QtWidgets.QHBoxLayout()
        b_box.setContentsMargins(0, 0, 0, 0)
        b_box.setSpacing(6)
        b_box.addWidget(self.txt_barkod, 1)
        self.btn_gen_barkod = QtWidgets.QPushButton("Barkod Üret [F6]")
        self.btn_gen_barkod.clicked.connect(self._generate_ean13)
        b_box.addWidget(self.btn_gen_barkod)
        s1.addWidget(QtWidgets.QLabel("Barkod:"), 2, 0)
        s1.addLayout(b_box, 2, 1, 1, 3)
        s1.addWidget(QtWidgets.QLabel("2. Birim / Katsayı:"), 3, 0)
        b2_box = QtWidgets.QHBoxLayout()
        b2_box.setContentsMargins(0, 0, 0, 0)
        b2_box.addWidget(self.cmb_birim2, 1)
        b2_box.addWidget(self.spn_birim2_kat, 1)
        s1.addLayout(b2_box, 3, 1)
        s1.addWidget(QtWidgets.QLabel("Depo / Seri:"), 3, 2)
        dp_box = QtWidgets.QHBoxLayout()
        dp_box.setContentsMargins(0, 0, 0, 0)
        dp_box.addWidget(self.txt_depo, 1)
        dp_box.addWidget(self.chk_seri)
        s1.addLayout(dp_box, 3, 3)
        s1.setRowStretch(4, 1)
        self.tabs.addTab(t_genel, "Genel ve Birim")

        t_fiyat = QtWidgets.QWidget()
        s2 = QtWidgets.QGridLayout(t_fiyat)
        s2.setContentsMargins(14, 14, 14, 14)
        s2.setSpacing(10)
        s2.addWidget(QtWidgets.QLabel("Alış Fiyatı:"), 0, 0)
        s2.addWidget(self.spn_alis, 0, 1)
        s2.addWidget(QtWidgets.QLabel("Satış Fiyatı:"), 0, 2)
        sat_box = QtWidgets.QHBoxLayout()
        sat_box.setContentsMargins(0, 0, 0, 0)
        sat_box.setSpacing(4)
        sat_box.addWidget(self.spn_satis, 1)
        self._markup_btns: list[QtWidgets.QPushButton] = []
        for pct in (25, 35, 50):
            mb = QtWidgets.QPushButton(f"+%{pct}")
            mb.setMinimumWidth(52)
            mb.clicked.connect(lambda _c=False, p=pct: self._apply_markup(p))
            sat_box.addWidget(mb)
            self._markup_btns.append(mb)
        s2.addLayout(sat_box, 0, 3)
        s2.addWidget(QtWidgets.QLabel("KDV Oranı:"), 1, 0)
        s2.addWidget(self.cmb_kdv, 1, 1)
        s2.addWidget(QtWidgets.QLabel("Minimum Stok:"), 1, 2)
        s2.addWidget(self.spn_kritik, 1, 3)
        self.lbl_marj = QtWidgets.QLabel("Kâr Marjı: % 0,0  |  KDV Dahil Satış: 0,00 ₺")
        self.lbl_marj.setStyleSheet(
            "background: #E0F2F1; border: 1px solid #80CBC4; border-left: 4px solid #00838F; "
            "padding: 6px 10px; font-weight: bold; color: #263238;"
        )
        s2.addWidget(self.lbl_marj, 2, 0, 1, 4)
        s2.setRowStretch(3, 1)
        self.tabs.addTab(t_fiyat, "Fiyat ve Vergi")

        t_muh = QtWidgets.QWidget()
        s3 = QtWidgets.QGridLayout(t_muh)
        s3.setContentsMargins(14, 14, 14, 14)
        s3.setSpacing(10)
        s3.addWidget(QtWidgets.QLabel("Alış Muh. Kodu:"), 0, 0)
        s3.addWidget(attach_hesap_picker(self.txt_alis_muh, self.repo, self.firma_id, self), 0, 1)
        s3.addWidget(QtWidgets.QLabel("Satış Muh. Kodu:"), 1, 0)
        s3.addWidget(attach_hesap_picker(self.txt_satis_muh, self.repo, self.firma_id, self), 1, 1)
        s3.setRowStretch(2, 1)
        self.tabs.addTab(t_muh, "Muhasebe Kodları")

        bv.addWidget(self.tabs, 1)

        btn_row = QtWidgets.QHBoxLayout()
        self.btn_switch_edit = QtWidgets.QPushButton("✏️ Değiştir")
        self.btn_switch_edit.clicked.connect(lambda: self._set_readonly(False))
        btn_row.addWidget(self.btn_switch_edit)
        btn_row.addStretch(1)

        self.btn_save = QtWidgets.QPushButton("Alt+S • Sakla")
        self.btn_save.setCursor(QtCore.Qt.PointingHandCursor)
        self.btn_save.setStyleSheet(
            "QPushButton { background-color: #00838F; color: #FFFFFF; font-weight: bold; "
            "padding: 7px 22px; border: 1px solid #006064; border-radius: 3px; font-size: 11.5px; }"
        )
        self.btn_save.clicked.connect(self._on_save)
        btn_cancel = QtWidgets.QPushButton("ESC • Çıkış")
        btn_cancel.setStyleSheet(
            "QPushButton { background-color: #FFFFFF; color: #37474F; font-weight: bold; "
            "padding: 7px 18px; border: 1px solid #B0BEC5; border-radius: 3px; font-size: 11.5px; }"
        )
        btn_cancel.clicked.connect(self.reject)
        btn_row.addWidget(self.btn_save)
        btn_row.addWidget(btn_cancel)
        bv.addLayout(btn_row)
        root.addWidget(body, 1)

        for seq in ("Alt+S", "F2"):
            QtWidgets.QShortcut(QtGui.QKeySequence(seq), self, self._on_save)
        QtWidgets.QShortcut(QtGui.QKeySequence("F6"), self, self._generate_ean13)
        self.spn_alis.valueChanged.connect(self._update_margin_preview)
        self.spn_satis.valueChanged.connect(self._update_margin_preview)
        self.cmb_kdv.currentIndexChanged.connect(self._update_margin_preview)
        if stok_data:
            self._load_data(stok_data)
        else:
            tum = self.repo.list_stoklar(self.firma_id)
            self.txt_kod.setText(f"STK-{len(tum) + 1:03d}")
        self._update_margin_preview()
        self._set_readonly(mode == "INSPECT")

    def _generate_ean13(self) -> str:
        seed_n = len(self.repo.list_stoklar(self.firma_id)) + 2001
        base = f"869000{seed_n:06d}"[:12]
        s = sum(int(d) * (1 if i % 2 == 0 else 3) for i, d in enumerate(base))
        chk = (10 - (s % 10)) % 10
        code = f"{base}{chk}"
        self.txt_barkod.setText(code)
        return code

    def _apply_markup(self, pct: int) -> None:
        alis = self.spn_alis.value()
        if alis > 0:
            self.spn_satis.setValue(round(alis * (1.0 + pct / 100.0), 2))

    def _update_margin_preview(self) -> None:
        alis = self.spn_alis.value()
        satis = self.spn_satis.value()
        kdv = float(self.cmb_kdv.currentData() or 0.0)
        kdv_dahil = round(satis * (1.0 + kdv / 100.0), 2)
        marj = ((satis - alis) / alis * 100.0) if alis > 0 else 0.0
        marj_txt = f"{marj:,.1f}".replace(".", ",")
        self.lbl_marj.setText(f"Kâr Marjı: % {marj_txt}  |  KDV Dahil Satış: {fmt_money(kdv_dahil)} ₺")

    def _load_data(self, s: dict[str, Any]) -> None:
        self.txt_kod.setText(str(s.get("kod") or ""))
        self.txt_ad.setText(str(s.get("ad") or ""))
        self.txt_barkod.setText(str(s.get("barkod") or ""))
        b_idx = self.cmb_birim.findText(str(s.get("birim") or "Adet"))
        if b_idx >= 0:
            self.cmb_birim.setCurrentIndex(b_idx)
        k_idx = self.cmb_kdv.findData(float(s.get("kdv_orani") or 20.0))
        if k_idx >= 0:
            self.cmb_kdv.setCurrentIndex(k_idx)
        self.spn_alis.setValue(float(s.get("alis_fiyati") or 0.0))
        self.spn_satis.setValue(float(s.get("satis_fiyati") or 0.0))
        self.spn_kritik.setValue(float(s.get("kritik_miktar") or 5.0))
        self.txt_alis_muh.setText(str(s.get("alis_muh_kodu") or "153.20"))
        self.txt_satis_muh.setText(str(s.get("satis_muh_kodu") or "600.20"))
        b2_idx = self.cmb_birim2.findText(str(s.get("birim_2") or ""))
        if b2_idx >= 0:
            self.cmb_birim2.setCurrentIndex(b2_idx)
        self.spn_birim2_kat.setValue(max(1.0, float(s.get("birim_2_katsayi") or 1.0)))
        self.txt_depo.setText(str(s.get("depo") or "Merkez Depo"))
        self.chk_seri.setChecked(bool(int(s.get("seri_no_kullan") or 0)))

    def _set_readonly(self, ro: bool) -> None:
        for w in self.findChildren(QtWidgets.QLineEdit):
            w.setReadOnly(ro)
        for w in self.findChildren(QtWidgets.QAbstractSpinBox):
            w.setReadOnly(ro)
        for w in self.findChildren(QtWidgets.QComboBox):
            w.setEnabled(not ro)
        self.chk_seri.setEnabled(not ro)
        self.btn_gen_barkod.setEnabled(not ro)
        for mb in self._markup_btns:
            mb.setEnabled(not ro)
        self.btn_save.setVisible(not ro)
        self.btn_switch_edit.setVisible(ro)

    def _on_save(self) -> None:
        if not self.btn_save.isVisible():
            return
        kod = self.txt_kod.text().strip().upper()
        ad = self.txt_ad.text().strip()
        if not kod or not ad:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Eksik Bilgi", "Stok Kodu ve Stok İsmi zorunludur.")
            return
        try:
            self.saved_stok_id = self.repo.upsert_stok(
                firma_id=self.firma_id,
                kod=kod,
                ad=ad,
                barkod=self.txt_barkod.text().strip(),
                birim=self.cmb_birim.currentText(),
                alis_fiyati=self.spn_alis.value(),
                satis_fiyati=self.spn_satis.value(),
                kdv_orani=float(self.cmb_kdv.currentData()),
                kritik_miktar=self.spn_kritik.value(),
                depo=self.txt_depo.text().strip() or "Merkez Depo",
                alis_muh_kodu=self.txt_alis_muh.text().strip() or "153.20",
                satis_muh_kodu=self.txt_satis_muh.text().strip() or "600.20",
                stok_id=self._stok_id,
                seri_no_kullan=1 if self.chk_seri.isChecked() else 0,
                birim_2=self.cmb_birim2.currentText(),
                birim_2_katsayi=self.spn_birim2_kat.value(),
            )
            self.accept()
        except Exception as exc:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Hata", str(exc))


class MikroKasaFisiForm(QtWidgets.QDialog):
    """Mikro Jump/Fly (072100) Kasa Tahsilat / Tediye Makbuzu."""

    def __init__(
        self,
        repo: Repository,
        firma_id: int,
        parent: QtWidgets.QWidget | None = None,
        default_tur: str = "TAHSILAT",
        default_kasa_id: int | None = None,
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.setModal(True)
        self.setMinimumSize(720, 440)
        self.setStyleSheet(_MIKRO_STYLE)
        self.setWindowTitle("072100 - Kasa Tahsilat / Tediye Makbuzu")

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(_build_mikro_header("072100", "Kasa Tahsilat / Tediye Makbuzu", "Alt+S Sakla  •  ESC Çıkış"))

        body = QtWidgets.QWidget()
        bv = QtWidgets.QVBoxLayout(body)
        bv.setContentsMargins(14, 10, 14, 12)
        bv.setSpacing(10)

        grp = QtWidgets.QGroupBox("Evrak ve Makbuz Bilgileri")
        fl = QtWidgets.QFormLayout(grp)
        fl.setContentsMargins(12, 14, 12, 12)
        fl.setSpacing(9)

        self.txt_seri = QtWidgets.QLineEdit("A")
        self.txt_seri.setFixedWidth(45)
        self.txt_sira = QtWidgets.QLineEdit("000001")
        self.txt_sira.setFixedWidth(85)
        self.dt_tarih = QtWidgets.QDateEdit(QtCore.QDate.currentDate())
        self.dt_tarih.setCalendarPopup(True)
        self.dt_tarih.setDisplayFormat("dd.MM.yyyy")

        w_evrak = QtWidgets.QWidget()
        hl_ev = QtWidgets.QHBoxLayout(w_evrak)
        hl_ev.setContentsMargins(0, 0, 0, 0)
        hl_ev.addWidget(QtWidgets.QLabel("Seri:"))
        hl_ev.addWidget(self.txt_seri)
        hl_ev.addWidget(QtWidgets.QLabel("Sıra:"))
        hl_ev.addWidget(self.txt_sira)
        hl_ev.addWidget(QtWidgets.QLabel("Tarih:"))
        hl_ev.addWidget(self.dt_tarih)
        hl_ev.addStretch(1)

        self.cmb_tur = QtWidgets.QComboBox()
        self.cmb_tur.addItem("Kasa Tahsilat Makbuzu (+)", "TAHSILAT")
        self.cmb_tur.addItem("Kasa Tediye Makbuzu (-)", "TEDIYE")
        if default_tur == "TEDIYE":
            self.cmb_tur.setCurrentIndex(1)

        self.cmb_kasa = QtWidgets.QComboBox()
        for k in self.repo.list_kasalar(self.firma_id):
            self.cmb_kasa.addItem(f"[{k['kod']}] {k['ad']}", k["id"])
        if default_kasa_id is not None:
            idx = self.cmb_kasa.findData(default_kasa_id)
            if idx >= 0:
                self.cmb_kasa.setCurrentIndex(idx)

        self.w_cari = ErpCariKodWidget(self.repo, self.firma_id, profil="MIKRO", allow_empty=True, parent=self)

        self.txt_karsi_muh = QtWidgets.QLineEdit()
        self.spn_tutar = QtWidgets.QDoubleSpinBox()
        self.spn_tutar.setRange(0.0, 999_999_999.0)
        self.spn_tutar.setGroupSeparatorShown(True)
        self.spn_tutar.setSuffix(" ₺")
        self.txt_ack = QtWidgets.QLineEdit()
        self.chk_entegre = QtWidgets.QCheckBox("Entegrasyon ile Muhasebeleştir (100)")
        self.chk_entegre.setChecked(True)

        fl.addRow("Evrak Seri / Sıra / Tarih:", w_evrak)
        fl.addRow("Evrak Cinsi:", self.cmb_tur)
        fl.addRow("Kasa Kodu:", self.cmb_kasa)
        fl.addRow("Cari Kodu:", self.w_cari)
        fl.addRow("Karşı Muhasebe Kodu:", attach_hesap_picker(self.txt_karsi_muh, self.repo, self.firma_id, self))
        fl.addRow("Meblağ:", self.spn_tutar)
        fl.addRow("Açıklama:", self.txt_ack)
        fl.addRow("", self.chk_entegre)
        bv.addWidget(grp)

        self.lbl_tdhp = QtWidgets.QLabel("")
        self.lbl_tdhp.setStyleSheet(
            "background: #E0F2F1; border: 1px solid #80CBC4; border-left: 4px solid #00838F; "
            "padding: 7px 10px; font-size: 11px; color: #004D40;"
        )
        bv.addWidget(self.lbl_tdhp)

        btn_row = QtWidgets.QHBoxLayout()
        btn_row.addStretch(1)
        btn_save = QtWidgets.QPushButton("Alt+S • Sakla")
        btn_save.setStyleSheet(
            "QPushButton { background-color: #00838F; color: #FFFFFF; font-weight: bold; "
            "padding: 7px 22px; border: 1px solid #006064; border-radius: 3px; }"
        )
        btn_save.clicked.connect(self._on_save)
        btn_cancel = QtWidgets.QPushButton("ESC • Çıkış")
        btn_cancel.setStyleSheet(
            "QPushButton { background-color: #FFFFFF; color: #37474F; font-weight: bold; "
            "padding: 7px 18px; border: 1px solid #B0BEC5; border-radius: 3px; }"
        )
        btn_cancel.clicked.connect(self.reject)
        btn_row.addWidget(btn_save)
        btn_row.addWidget(btn_cancel)
        bv.addLayout(btn_row)
        root.addWidget(body, 1)

        for seq in ("Alt+S", "F2"):
            QtWidgets.QShortcut(QtGui.QKeySequence(seq), self, self._on_save)
        self.spn_tutar.valueChanged.connect(self._refresh_preview)
        self.cmb_tur.currentIndexChanged.connect(self._refresh_preview)
        self._refresh_preview()

    def _refresh_preview(self) -> None:
        tutar = fmt_money(self.spn_tutar.value())
        if self.cmb_tur.currentData() == "TAHSILAT":
            self.lbl_tdhp.setText(f"📒 TDHP Entegrasyon: Borç 100 Kasa [{tutar} ₺]  ⇄  Alacak 120 / Karşı [{tutar} ₺]")
        else:
            self.lbl_tdhp.setText(f"📒 TDHP Entegrasyon: Borç 320 / Karşı [{tutar} ₺]  ⇄  Alacak 100 Kasa [{tutar} ₺]")

    def _on_save(self) -> None:
        kid = self.cmb_kasa.currentData()
        if not kid or self.spn_tutar.value() <= 0:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Uyarı", "Kasa ve sıfırdan büyük meblağ giriniz.")
            return
        yon = "GIRIS" if self.cmb_tur.currentData() == "TAHSILAT" else "CIKIS"
        makbuz_no = f"{self.txt_seri.text().strip()}-{self.txt_sira.text().strip()}".strip("-") or "A-000001"
        try:
            self.repo.save_kasa_hareketi(
                firma_id=self.firma_id,
                kasa_id=int(kid),
                tarih=self.dt_tarih.date().toString("yyyy-MM-dd"),
                makbuz_no=makbuz_no,
                islem_yonu=yon,
                tutar=self.spn_tutar.value(),
                aciklama=self.txt_ack.text().strip() or "Mikro Kasa Makbuzu",
                cari_id=self.w_cari.current_cari_id(),
                karsi_muh_kodu=self.txt_karsi_muh.text().strip(),
                entegre_et=self.chk_entegre.isChecked(),
            )
            self.accept()
        except Exception as exc:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Hata", str(exc))


class MikroBankaFisiForm(QtWidgets.QDialog):
    """Mikro Jump/Fly (082100) Gelen / Giden Havale Dekontu."""

    def __init__(
        self,
        repo: Repository,
        firma_id: int,
        parent: QtWidgets.QWidget | None = None,
        default_tur: str = "GIRIS",
        default_banka_id: int | None = None,
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.setModal(True)
        self.setMinimumSize(720, 440)
        self.setStyleSheet(_MIKRO_STYLE)
        self.setWindowTitle("082100 - Gelen / Giden Havale Dekontu")

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(_build_mikro_header("082100", "Gelen / Giden Havale Dekontu", "Alt+S Sakla  •  ESC Çıkış"))

        body = QtWidgets.QWidget()
        bv = QtWidgets.QVBoxLayout(body)
        bv.setContentsMargins(14, 10, 14, 12)
        bv.setSpacing(10)

        grp = QtWidgets.QGroupBox("Banka Evrak Bilgileri")
        fl = QtWidgets.QFormLayout(grp)
        fl.setContentsMargins(12, 14, 12, 12)
        fl.setSpacing(9)

        self.txt_seri = QtWidgets.QLineEdit("B")
        self.txt_seri.setFixedWidth(45)
        self.txt_sira = QtWidgets.QLineEdit("000001")
        self.txt_sira.setFixedWidth(85)
        self.dt_tarih = QtWidgets.QDateEdit(QtCore.QDate.currentDate())
        self.dt_tarih.setCalendarPopup(True)
        self.dt_tarih.setDisplayFormat("dd.MM.yyyy")

        w_evrak = QtWidgets.QWidget()
        hl_ev = QtWidgets.QHBoxLayout(w_evrak)
        hl_ev.setContentsMargins(0, 0, 0, 0)
        hl_ev.addWidget(QtWidgets.QLabel("Seri:"))
        hl_ev.addWidget(self.txt_seri)
        hl_ev.addWidget(QtWidgets.QLabel("Sıra:"))
        hl_ev.addWidget(self.txt_sira)
        hl_ev.addWidget(QtWidgets.QLabel("Tarih:"))
        hl_ev.addWidget(self.dt_tarih)
        hl_ev.addStretch(1)

        self.cmb_tur = QtWidgets.QComboBox()
        self.cmb_tur.addItem("Gelen Havale / EFT (+)", "GELEN_HAVALE")
        self.cmb_tur.addItem("Giden Havale / EFT (-)", "GIDEN_HAVALE")
        self.cmb_tur.addItem("POS / Kredi Kartı (+)", "POS_TAHSILAT")
        self.cmb_tur.addItem("Banka Masraf / Komisyon (-)", "MASRAF")
        if default_tur in ("CIKIS", "GIDEN_HAVALE"):
            self.cmb_tur.setCurrentIndex(1)

        self.cmb_banka = QtWidgets.QComboBox()
        for b in self.repo.list_bankalar(self.firma_id):
            self.cmb_banka.addItem(f"[{b['kod']}] {b['banka_adi']}", b["id"])
        if default_banka_id is not None:
            idx = self.cmb_banka.findData(default_banka_id)
            if idx >= 0:
                self.cmb_banka.setCurrentIndex(idx)

        self.w_cari = ErpCariKodWidget(self.repo, self.firma_id, profil="MIKRO", allow_empty=True, parent=self)

        self.txt_karsi_muh = QtWidgets.QLineEdit()
        self.spn_tutar = QtWidgets.QDoubleSpinBox()
        self.spn_tutar.setRange(0.0, 999_999_999.0)
        self.spn_tutar.setGroupSeparatorShown(True)
        self.spn_tutar.setSuffix(" ₺")
        self.txt_ack = QtWidgets.QLineEdit()
        self.chk_entegre = QtWidgets.QCheckBox("Entegrasyon ile Muhasebeleştir (102)")
        self.chk_entegre.setChecked(True)

        fl.addRow("Evrak Seri / Sıra / Tarih:", w_evrak)
        fl.addRow("Dekont Cinsi:", self.cmb_tur)
        fl.addRow("Banka Kodu:", self.cmb_banka)
        fl.addRow("Cari Kodu:", self.w_cari)
        fl.addRow("Karşı Muhasebe Kodu:", attach_hesap_picker(self.txt_karsi_muh, self.repo, self.firma_id, self))
        fl.addRow("Meblağ:", self.spn_tutar)
        fl.addRow("Açıklama:", self.txt_ack)
        fl.addRow("", self.chk_entegre)
        bv.addWidget(grp)

        self.lbl_tdhp = QtWidgets.QLabel("")
        self.lbl_tdhp.setStyleSheet(
            "background: #E0F2F1; border: 1px solid #80CBC4; border-left: 4px solid #00838F; "
            "padding: 7px 10px; font-size: 11px; color: #004D40;"
        )
        bv.addWidget(self.lbl_tdhp)

        btn_row = QtWidgets.QHBoxLayout()
        btn_row.addStretch(1)
        btn_save = QtWidgets.QPushButton("Alt+S • Sakla")
        btn_save.setStyleSheet(
            "QPushButton { background-color: #00838F; color: #FFFFFF; font-weight: bold; "
            "padding: 7px 22px; border: 1px solid #006064; border-radius: 3px; }"
        )
        btn_save.clicked.connect(self._on_save)
        btn_cancel = QtWidgets.QPushButton("ESC • Çıkış")
        btn_cancel.setStyleSheet(
            "QPushButton { background-color: #FFFFFF; color: #37474F; font-weight: bold; "
            "padding: 7px 18px; border: 1px solid #B0BEC5; border-radius: 3px; }"
        )
        btn_cancel.clicked.connect(self.reject)
        btn_row.addWidget(btn_save)
        btn_row.addWidget(btn_cancel)
        bv.addLayout(btn_row)
        root.addWidget(body, 1)

        for seq in ("Alt+S", "F2"):
            QtWidgets.QShortcut(QtGui.QKeySequence(seq), self, self._on_save)
        self.spn_tutar.valueChanged.connect(self._refresh_preview)
        self.cmb_tur.currentIndexChanged.connect(self._refresh_preview)
        self._refresh_preview()

    def _refresh_preview(self) -> None:
        tutar = fmt_money(self.spn_tutar.value())
        giris = self.cmb_tur.currentData() in ("GELEN_HAVALE", "POS_TAHSILAT")
        if giris:
            self.lbl_tdhp.setText(f"📒 TDHP Entegrasyon: Borç 102 Banka [{tutar} ₺]  ⇄  Alacak 120 / Karşı [{tutar} ₺]")
        else:
            self.lbl_tdhp.setText(f"📒 TDHP Entegrasyon: Borç 320 / Karşı [{tutar} ₺]  ⇄  Alacak 102 Banka [{tutar} ₺]")

    def _on_save(self) -> None:
        bid = self.cmb_banka.currentData()
        if not bid or self.spn_tutar.value() <= 0:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Uyarı", "Banka ve sıfırdan büyük meblağ giriniz.")
            return
        dekont_no = f"{self.txt_seri.text().strip()}-{self.txt_sira.text().strip()}".strip("-") or "B-000001"
        try:
            self.repo.save_banka_hareketi(
                firma_id=self.firma_id,
                banka_id=int(bid),
                tarih=self.dt_tarih.date().toString("yyyy-MM-dd"),
                dekont_no=dekont_no,
                islem_turu=self.cmb_tur.currentData(),
                tutar=self.spn_tutar.value(),
                aciklama=self.txt_ack.text().strip() or "Mikro Banka Dekontu",
                cari_id=self.w_cari.current_cari_id(),
                karsi_muh_kodu=self.txt_karsi_muh.text().strip(),
                entegre_et=self.chk_entegre.isChecked(),
            )
            self.accept()
        except Exception as exc:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Hata", str(exc))
