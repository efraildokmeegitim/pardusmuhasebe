"""Logo Tiger 3 Enterprise için tamamen bağımsız yerel ERP formları.

Zirve Finansman veya Mikro arayüz bileşenlerini içermez; doğrudan Logo Tiger 3'ün
kendi üst kart şeridi, sekmeleri, renk paleti (#1B365D lacivert & #E65100 turuncu)
ve kısayolları (F2 Kaydet / ESC Vazgeç) ile tasarlanmıştır.
"""

from __future__ import annotations

from typing import Any, Callable

from PyQt5 import QtCore, QtGui, QtWidgets

from zirvepardus.db.repository import Repository, fmt_money
from zirvepardus.ui.erp_forms.pickers import ErpCariKodWidget
from zirvepardus.ui.widgets import attach_hesap_picker

_LOGO_STYLE = """
QDialog {
    background-color: #F0F4F8;
    font-family: "DejaVu Sans", "Segoe UI", Tahoma, sans-serif;
}
QGroupBox {
    background-color: #FFFFFF;
    border: 1px solid #B8C7DB;
    border-radius: 4px;
    margin-top: 8px;
    padding-top: 10px;
    font-weight: bold;
    color: #1B365D;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 10px;
    padding: 0 6px;
    background-color: #F0F4F8;
}
QLineEdit, QComboBox, QDoubleSpinBox, QSpinBox, QDateEdit, QPlainTextEdit {
    background-color: #FFFFFF;
    border: 1px solid #94A3B8;
    border-radius: 3px;
    padding: 4px 7px;
    font-size: 11px;
    color: #0F172A;
}
QLineEdit:focus, QComboBox:focus, QDoubleSpinBox:focus, QSpinBox:focus, QDateEdit:focus, QPlainTextEdit:focus {
    border: 1.5px solid #E65100;
    background-color: #FFFDF5;
}
QTabWidget::pane {
    background-color: #FFFFFF;
    border: 1px solid #B8C7DB;
    border-radius: 4px;
}
QTabBar::tab {
    background-color: #E2E8F0;
    color: #334155;
    min-width: 145px;
    padding: 8px 16px;
    margin-right: 3px;
    border-top-left-radius: 4px;
    border-top-right-radius: 4px;
    font-weight: bold;
    font-size: 11px;
}
QTabBar::tab:selected {
    background-color: #FFFFFF;
    color: #1B365D;
    border-top: 3px solid #E65100;
}
"""


def _build_logo_header(title: str, subtitle: str, module_code: str = "") -> QtWidgets.QFrame:
    bar = QtWidgets.QFrame()
    bar.setStyleSheet(
        "QFrame { background-color: #1B365D; border-bottom: 3px solid #E65100; } "
        "QLabel { background: transparent; border: none; }"
    )
    hl = QtWidgets.QHBoxLayout(bar)
    hl.setContentsMargins(14, 9, 14, 9)
    hl.setSpacing(10)

    badge = QtWidgets.QLabel("LOGO TIGER 3")
    badge.setStyleSheet(
        "background-color: #E65100; color: #FFFFFF; font-weight: bold; "
        "font-size: 10px; padding: 3px 8px; border-radius: 3px;"
    )
    hl.addWidget(badge)

    if module_code:
        code_lbl = QtWidgets.QLabel(f"[{module_code}]")
        code_lbl.setStyleSheet(
            "background-color: #2A4D7F; color: #E2E8F0; font-weight: bold; "
            "font-size: 10px; padding: 3px 7px; border-radius: 3px; border: 1px solid #4A6FA5;"
        )
        hl.addWidget(code_lbl)

    lbl_t = QtWidgets.QLabel(title)
    lbl_t.setStyleSheet("color: #FFFFFF; font-weight: bold; font-size: 13px;")
    hl.addWidget(lbl_t)
    hl.addStretch(1)

    lbl_sub = QtWidgets.QLabel(subtitle)
    lbl_sub.setStyleSheet("color: #CBD5E1; font-size: 10.5px; font-weight: bold;")
    hl.addWidget(lbl_sub)
    return bar


def build_tiger_command_bar(actions: list[tuple[str, Callable[[], None], bool]]) -> QtWidgets.QFrame:
    """Logo Tiger 3 form üst komut ve kısayol şeridi."""
    bar = QtWidgets.QFrame()
    bar.setStyleSheet(
        "QFrame { background-color: #E8EEF6; border-bottom: 1px solid #CBD5E1; }"
    )
    hl = QtWidgets.QHBoxLayout(bar)
    hl.setContentsMargins(12, 5, 12, 5)
    hl.setSpacing(6)
    for label, cb, is_accent in actions:
        btn = QtWidgets.QPushButton(label)
        btn.setCursor(QtCore.Qt.PointingHandCursor)
        if is_accent:
            btn.setStyleSheet(
                "QPushButton { background-color: #E65100; color: #FFFFFF; border: 1px solid #BF360C; "
                "border-radius: 3px; padding: 4px 12px; font-weight: bold; font-size: 10.5px; }"
                "QPushButton:hover { background-color: #F57C00; }"
            )
        else:
            btn.setStyleSheet(
                "QPushButton { background-color: #FFFFFF; color: #1B365D; border: 1px solid #9FB6D4; "
                "border-radius: 3px; padding: 4px 11px; font-weight: bold; font-size: 10.5px; }"
                "QPushButton:hover { background-color: #F1F5F9; border-color: #1B365D; }"
            )
        btn.clicked.connect(lambda _chk=False, fn=cb: fn())
        hl.addWidget(btn)
    hl.addStretch(1)
    return bar


def build_tiger_status_bar(
    left_text: str,
    right_text: str = "Kullanıcı: SERVER  |  İşyeri: 00 - Merkez  |  Dönem: 2026",
) -> QtWidgets.QFrame:
    """Logo Tiger 3 form alt durum çubuğu."""
    bar = QtWidgets.QFrame()
    bar.setStyleSheet(
        "QFrame { background-color: #E2E8F0; border-top: 1px solid #CBD5E1; }"
        "QLabel { background: transparent; border: none; color: #1B365D; font-size: 10px; font-weight: bold; }"
    )
    hl = QtWidgets.QHBoxLayout(bar)
    hl.setContentsMargins(12, 4, 12, 4)
    hl.setSpacing(8)
    hl.addWidget(QtWidgets.QLabel(left_text))
    hl.addStretch(1)
    lbl_r = QtWidgets.QLabel(right_text)
    lbl_r.setStyleSheet("color: #475569; font-size: 10px; font-weight: bold;")
    hl.addWidget(lbl_r)
    return bar


class LogoCariKartForm(QtWidgets.QDialog):
    """Logo Tiger 3 Enterprise Cari Hesap Kartı (Alıcı / Satıcı)."""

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
        self._mode = mode
        self._cari_id: int | None = int(cari_data["id"]) if cari_data and cari_data.get("id") else None
        self.saved_cari_id: int | None = self._cari_id

        self.setModal(True)
        self.setMinimumSize(740, 560)
        self.setStyleSheet(_LOGO_STYLE)
        self.setWindowTitle("Cari Hesap Kartı — Logo Tiger 3 Enterprise")

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        mod_txt = {"NEW": "Yeni Kayıt", "INSPECT": "İncele (Salt Okunur)", "EDIT": "Değiştir"}.get(mode, mode)
        root.addWidget(_build_logo_header("CARİ HESAP KARTI", f"Mod: {mod_txt}  •  F2 Kaydet  •  ESC Vazgeç", module_code="01"))
        root.addWidget(
            build_tiger_command_bar(
                [
                    ("F2 • Kaydet", self._on_save, True),
                    ("Otomatik Kod", self.generate_next_cari_code, False),
                    ("Vazgeç [Esc]", self.reject, False),
                ]
            )
        )

        body = QtWidgets.QWidget()
        bv = QtWidgets.QVBoxLayout(body)
        bv.setContentsMargins(14, 10, 14, 12)
        bv.setSpacing(10)

        # Logo Sabit Üst Kart Şeridi
        top_card = QtWidgets.QGroupBox("Kart Kimlik Bilgileri")
        tg = QtWidgets.QGridLayout(top_card)
        tg.setContentsMargins(12, 12, 12, 10)
        tg.setSpacing(8)

        self.txt_kod = QtWidgets.QLineEdit()
        self.txt_kod.setPlaceholderText("120.01.001")
        self.txt_unvan = QtWidgets.QLineEdit()
        self.txt_unvan.setPlaceholderText("Ticari Ünvanı / Adı Soyadı")
        self.cmb_tip = QtWidgets.QComboBox()
        self.cmb_tip.addItem("(AL) Alıcı (Müşteri)", "ALICI")
        self.cmb_tip.addItem("(SA) Satıcı (Tedarikçi)", "SATICI")
        self.cmb_tip.addItem("(AS) Alıcı + Satıcı", "ALICI_SATICI")
        self.cmb_tip.addItem("(PR) Personel", "PERSONEL")
        self.txt_ozel_kod = QtWidgets.QLineEdit()
        self.txt_grup_kodu = QtWidgets.QLineEdit()
        self.cmb_statu = QtWidgets.QComboBox()
        self.cmb_statu.addItem("Kullanımda", 1)
        self.cmb_statu.addItem("Kullanım Dışı", 0)

        tg.addWidget(QtWidgets.QLabel("Kodu (*):"), 0, 0)
        tg.addWidget(self.txt_kod, 0, 1)
        tg.addWidget(QtWidgets.QLabel("Kart Türü:"), 0, 2)
        tg.addWidget(self.cmb_tip, 0, 3)
        tg.addWidget(QtWidgets.QLabel("Statü:"), 0, 4)
        tg.addWidget(self.cmb_statu, 0, 5)

        tg.addWidget(QtWidgets.QLabel("Ünvanı (*):"), 1, 0)
        tg.addWidget(self.txt_unvan, 1, 1, 1, 3)
        tg.addWidget(QtWidgets.QLabel("Özel Kod / Grup:"), 1, 4)
        w_og = QtWidgets.QWidget()
        hl_og = QtWidgets.QHBoxLayout(w_og)
        hl_og.setContentsMargins(0, 0, 0, 0)
        hl_og.setSpacing(4)
        self.txt_ozel_kod.setPlaceholderText("Özel Kod")
        self.txt_grup_kodu.setPlaceholderText("Yetki/Grup")
        hl_og.addWidget(self.txt_ozel_kod)
        hl_og.addWidget(self.txt_grup_kodu)
        tg.addWidget(w_og, 1, 5)
        bv.addWidget(top_card)

        # Logo Sekmeleri: İletişim | Ticari Bilgiler | Muhasebe & Banka | e-Devlet & Notlar
        self.tabs = QtWidgets.QTabWidget()
        self.tabs.setUsesScrollButtons(False)

        # Sekme 1: İletişim
        t_ilet = QtWidgets.QWidget()
        fl1 = QtWidgets.QFormLayout(t_ilet)
        fl1.setContentsMargins(14, 14, 14, 14)
        fl1.setSpacing(9)
        self.txt_adres = QtWidgets.QLineEdit()
        self.txt_ilce = QtWidgets.QLineEdit()
        self.txt_il = QtWidgets.QLineEdit()
        self.txt_tel = QtWidgets.QLineEdit()
        self.txt_eposta = QtWidgets.QLineEdit()
        self.txt_yetkili = QtWidgets.QLineEdit()

        w_il_ilce = QtWidgets.QWidget()
        hl_ii = QtWidgets.QHBoxLayout(w_il_ilce)
        hl_ii.setContentsMargins(0, 0, 0, 0)
        hl_ii.setSpacing(6)
        self.txt_ilce.setPlaceholderText("İlçe")
        self.txt_il.setPlaceholderText("İl")
        hl_ii.addWidget(self.txt_ilce)
        hl_ii.addWidget(self.txt_il)

        fl1.addRow("Adres:", self.txt_adres)
        fl1.addRow("İlçe / İl:", w_il_ilce)
        fl1.addRow("Telefon:", self.txt_tel)
        fl1.addRow("E-Posta:", self.txt_eposta)
        fl1.addRow("İlgili Kişi:", self.txt_yetkili)
        self.tabs.addTab(t_ilet, "İletişim")

        # Sekme 2: Ticari Bilgiler
        t_tic = QtWidgets.QWidget()
        fl2 = QtWidgets.QFormLayout(t_tic)
        fl2.setContentsMargins(14, 14, 14, 14)
        fl2.setSpacing(9)
        self.txt_vd = QtWidgets.QLineEdit()
        self.txt_vkn = QtWidgets.QLineEdit()
        self.spn_risk = QtWidgets.QDoubleSpinBox()
        self.spn_risk.setRange(0.0, 999_999_999.0)
        self.spn_risk.setGroupSeparatorShown(True)
        self.spn_risk.setSuffix(" ₺")
        self.spn_iskonto = QtWidgets.QDoubleSpinBox()
        self.spn_iskonto.setRange(0.0, 100.0)
        self.spn_iskonto.setSuffix(" %")
        self.spn_vade = QtWidgets.QSpinBox()
        self.spn_vade.setRange(0, 365)
        self.spn_vade.setSuffix(" Gün")
        self.cmb_pb = QtWidgets.QComboBox()
        self.cmb_pb.addItems(["TRY", "USD", "EUR", "GBP"])

        fl2.addRow("Vergi Dairesi:", self.txt_vd)
        fl2.addRow("VKN / TCKN:", self.txt_vkn)
        fl2.addRow("Risk Limiti:", self.spn_risk)
        fl2.addRow("Ödeme Vade / İskonto:", self._pair(self.spn_vade, self.spn_iskonto))
        fl2.addRow("İşlem Dövizi:", self.cmb_pb)
        self.tabs.addTab(t_tic, "Ticari Bilgiler")

        # Sekme 3: Muhasebe Kodları & Banka
        t_muh = QtWidgets.QWidget()
        fl3 = QtWidgets.QFormLayout(t_muh)
        fl3.setContentsMargins(14, 14, 14, 14)
        fl3.setSpacing(9)
        self.txt_muh = QtWidgets.QLineEdit("120.01")
        self.txt_banka_adi = QtWidgets.QLineEdit()
        self.txt_banka_sube = QtWidgets.QLineEdit()
        self.txt_iban = QtWidgets.QLineEdit()
        fl3.addRow("Muhasebe Hesap Kodu:", attach_hesap_picker(self.txt_muh, self.repo, self.firma_id, self))
        fl3.addRow("Banka Adı / Şube:", self._pair(self.txt_banka_adi, self.txt_banka_sube))
        fl3.addRow("IBAN Numarası:", self.txt_iban)
        self.tabs.addTab(t_muh, "Muhasebe ve Banka")

        # Sekme 4: e-Devlet & Notlar
        t_edev = QtWidgets.QWidget()
        fl4 = QtWidgets.QFormLayout(t_edev)
        fl4.setContentsMargins(14, 14, 14, 14)
        fl4.setSpacing(9)
        self.cmb_efatura = QtWidgets.QComboBox()
        self.cmb_efatura.addItem("e-Arşiv Fatura Mükellefi", "EARSIV")
        self.cmb_efatura.addItem("e-Fatura Temel Senaryo", "TEMEL")
        self.cmb_efatura.addItem("e-Fatura Ticari Senaryo", "TICARI")
        self.txt_efatura_pk = QtWidgets.QLineEdit()
        self.txt_notlar = QtWidgets.QPlainTextEdit()
        self.txt_notlar.setMaximumHeight(90)
        fl4.addRow("e-Fatura / e-Arşiv Senaryosu:", self.cmb_efatura)
        fl4.addRow("Posta Kutusu (PK) Etiketi:", self.txt_efatura_pk)
        fl4.addRow("Özel Notlar:", self.txt_notlar)
        self.tabs.addTab(t_edev, "e-Devlet & Notlar")

        bv.addWidget(self.tabs, 1)

        # Alt Buton Çubuğu
        btn_row = QtWidgets.QHBoxLayout()
        btn_row.setSpacing(8)
        self.btn_switch_edit = QtWidgets.QPushButton("✏️ Değiştir Moduna Geç")
        self.btn_switch_edit.clicked.connect(lambda: self._set_readonly(False))
        btn_row.addWidget(self.btn_switch_edit)
        btn_row.addStretch(1)

        self.btn_save = QtWidgets.QPushButton("Kaydet [F2]")
        self.btn_save.setCursor(QtCore.Qt.PointingHandCursor)
        self.btn_save.setStyleSheet(
            "QPushButton { background-color: #E65100; color: #FFFFFF; font-weight: bold; "
            "padding: 7px 22px; border: 1px solid #BF360C; border-radius: 3px; font-size: 11.5px; }"
            "QPushButton:hover { background-color: #F57C00; }"
        )
        self.btn_save.clicked.connect(self._on_save)
        btn_cancel = QtWidgets.QPushButton("Vazgeç [Esc]")
        btn_cancel.setStyleSheet(
            "QPushButton { background-color: #FFFFFF; color: #334155; font-weight: bold; "
            "padding: 7px 18px; border: 1px solid #94A3B8; border-radius: 3px; font-size: 11.5px; }"
        )
        btn_cancel.clicked.connect(self.reject)
        btn_row.addWidget(self.btn_save)
        btn_row.addWidget(btn_cancel)
        bv.addLayout(btn_row)
        root.addWidget(body, 1)
        root.addWidget(build_tiger_status_bar("Cari Hesap Kartı  •  F2 Kaydet  •  ESC Vazgeç"))

        QtWidgets.QShortcut(QtGui.QKeySequence("F2"), self, self._on_save)
        self.cmb_tip.currentIndexChanged.connect(self._auto_muh)

        if cari_data:
            self._load_data(cari_data)
        else:
            tum = self.repo.list_cariler(self.firma_id)
            self.txt_kod.setText(f"CRI-{len(tum) + 1:03d}")

        self._set_readonly(mode == "INSPECT")

    def generate_next_cari_code(self) -> str:
        prefix = "320.01." if self.cmb_tip.currentData() == "SATICI" else "120.01."
        mevcut = self.repo.list_cariler(self.firma_id)
        max_no = 0
        for c in mevcut:
            k = str(c.get("kod") or "")
            if k.startswith(prefix):
                tail = k[len(prefix) :]
                if tail.isdigit():
                    max_no = max(max_no, int(tail))
        yeni_kod = f"{prefix}{max_no + 1:03d}"
        self.txt_kod.setText(yeni_kod)
        return yeni_kod

    @staticmethod
    def _pair(w1: QtWidgets.QWidget, w2: QtWidgets.QWidget) -> QtWidgets.QWidget:
        box = QtWidgets.QWidget()
        hl = QtWidgets.QHBoxLayout(box)
        hl.setContentsMargins(0, 0, 0, 0)
        hl.setSpacing(6)
        hl.addWidget(w1)
        hl.addWidget(w2)
        return box

    def _auto_muh(self) -> None:
        if self._cari_id:
            return
        t = self.cmb_tip.currentData()
        self.txt_muh.setText("320.01" if t == "SATICI" else ("335.01" if t == "PERSONEL" else "120.01"))

    def _load_data(self, c: dict[str, Any]) -> None:
        self.txt_kod.setText(str(c.get("kod") or ""))
        self.txt_unvan.setText(str(c.get("unvan") or ""))
        idx = self.cmb_tip.findData(c.get("cari_tipi") or "ALICI")
        if idx >= 0:
            self.cmb_tip.setCurrentIndex(idx)
        self.txt_ozel_kod.setText(str(c.get("ozel_kod") or ""))
        self.txt_grup_kodu.setText(str(c.get("grup_kodu") or ""))
        st_idx = self.cmb_statu.findData(1 if c.get("aktif", 1) else 0)
        if st_idx >= 0:
            self.cmb_statu.setCurrentIndex(st_idx)
        self.txt_adres.setText(str(c.get("adres") or ""))
        self.txt_ilce.setText(str(c.get("ilce") or ""))
        self.txt_il.setText(str(c.get("il") or ""))
        self.txt_tel.setText(str(c.get("telefon") or ""))
        self.txt_eposta.setText(str(c.get("eposta") or ""))
        self.txt_yetkili.setText(str(c.get("yetkili") or ""))
        self.txt_vd.setText(str(c.get("vergi_dairesi") or ""))
        self.txt_vkn.setText(str(c.get("vergi_no") or ""))
        self.spn_risk.setValue(float(c.get("risk_limiti") or 0.0))
        self.spn_iskonto.setValue(float(c.get("iskonto_orani") or 0.0))
        self.spn_vade.setValue(int(c.get("vade_gun") or 0))
        pb_idx = self.cmb_pb.findText(str(c.get("para_birimi") or "TRY"))
        if pb_idx >= 0:
            self.cmb_pb.setCurrentIndex(pb_idx)
        self.txt_muh.setText(str(c.get("muhasebe_kodu") or "120.01"))
        self.txt_banka_adi.setText(str(c.get("banka_adi") or ""))
        self.txt_banka_sube.setText(str(c.get("banka_sube") or ""))
        self.txt_iban.setText(str(c.get("iban") or ""))
        ef_idx = self.cmb_efatura.findData(c.get("efatura_senaryo") or "EARSIV")
        if ef_idx >= 0:
            self.cmb_efatura.setCurrentIndex(ef_idx)
        self.txt_efatura_pk.setText(str(c.get("efatura_pk") or ""))
        self.txt_notlar.setPlainText(str(c.get("notlar") or ""))

    def _set_readonly(self, ro: bool) -> None:
        for w in self.findChildren(QtWidgets.QLineEdit):
            w.setReadOnly(ro)
        for w in self.findChildren(QtWidgets.QPlainTextEdit):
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
                QtWidgets.QMessageBox.warning(self, "Eksik Bilgi", "Kodu ve Ünvanı alanları zorunludur.")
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
                grup_kodu=self.txt_grup_kodu.text().strip(),
                ozel_kod=self.txt_ozel_kod.text().strip(),
                efatura_senaryo=self.cmb_efatura.currentData() or "EARSIV",
                efatura_pk=self.txt_efatura_pk.text().strip(),
                aktif=int(self.cmb_statu.currentData() or 1),
                yetkili=self.txt_yetkili.text().strip(),
                ilce=self.txt_ilce.text().strip(),
                il=self.txt_il.text().strip(),
                para_birimi=self.cmb_pb.currentText(),
                vade_gun=self.spn_vade.value(),
                iskonto_orani=self.spn_iskonto.value(),
                banka_adi=self.txt_banka_adi.text().strip(),
                banka_sube=self.txt_banka_sube.text().strip(),
                iban=self.txt_iban.text().strip(),
                notlar=self.txt_notlar.toPlainText(),
            )
            self.accept()
        except Exception as exc:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Kayıt Hatası", str(exc))


class LogoMalzemeKartForm(QtWidgets.QDialog):
    """Logo Tiger 3 Enterprise Malzeme Kartı ((TM) Ticari Mal)."""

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
        self.setMinimumSize(740, 520)
        self.setStyleSheet(_LOGO_STYLE)
        self.setWindowTitle("Malzeme Kartı (TM) — Logo Tiger 3 Enterprise")

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        mod_txt = {"NEW": "Yeni Kayıt", "INSPECT": "İncele (Salt Okunur)", "EDIT": "Değiştir"}.get(mode, mode)
        root.addWidget(_build_logo_header("MALZEME KARTI — (TM) Ticari Mal", f"Mod: {mod_txt}  •  F2 Kaydet", module_code="02"))
        root.addWidget(
            build_tiger_command_bar(
                [
                    ("F2 • Kaydet", self._on_save, True),
                    ("EAN-13 Barkod Üret", self.generate_ean13_barcode, False),
                    ("Vazgeç [Esc]", self.reject, False),
                ]
            )
        )

        body = QtWidgets.QWidget()
        bv = QtWidgets.QVBoxLayout(body)
        bv.setContentsMargins(14, 10, 14, 12)
        bv.setSpacing(10)

        top_grp = QtWidgets.QGroupBox("Malzeme Kimlik Bilgileri")
        tg = QtWidgets.QGridLayout(top_grp)
        tg.setContentsMargins(12, 12, 12, 10)
        tg.setSpacing(8)
        self.txt_kod = QtWidgets.QLineEdit()
        self.txt_ad = QtWidgets.QLineEdit()
        self.txt_barkod = QtWidgets.QLineEdit()
        self.cmb_birim = QtWidgets.QComboBox()
        self.cmb_birim.addItems(["Adet", "Kg", "Kutu", "Paket", "Litre", "Metre"])

        tg.addWidget(QtWidgets.QLabel("Kodu (*):"), 0, 0)
        tg.addWidget(self.txt_kod, 0, 1)
        tg.addWidget(QtWidgets.QLabel("Ana Birim:"), 0, 2)
        tg.addWidget(self.cmb_birim, 0, 3)
        tg.addWidget(QtWidgets.QLabel("Açıklaması (*):"), 1, 0)
        tg.addWidget(self.txt_ad, 1, 1, 1, 3)
        barkod_row = QtWidgets.QHBoxLayout()
        barkod_row.setContentsMargins(0, 0, 0, 0)
        barkod_row.setSpacing(6)
        barkod_row.addWidget(self.txt_barkod, 1)
        self.btn_gen_barkod = QtWidgets.QPushButton("Barkod Üret [F6]")
        self.btn_gen_barkod.setCursor(QtCore.Qt.PointingHandCursor)
        self.btn_gen_barkod.clicked.connect(self._generate_ean13)
        barkod_row.addWidget(self.btn_gen_barkod)
        tg.addWidget(QtWidgets.QLabel("Barkod No:"), 2, 0)
        tg.addLayout(barkod_row, 2, 1, 1, 3)
        bv.addWidget(top_grp)

        self.tabs = QtWidgets.QTabWidget()
        self.tabs.setUsesScrollButtons(False)
        t1 = QtWidgets.QWidget()
        fl1 = QtWidgets.QFormLayout(t1)
        fl1.setContentsMargins(14, 14, 14, 14)
        fl1.setSpacing(9)
        self.cmb_kdv = QtWidgets.QComboBox()
        for r in (20.0, 10.0, 1.0, 0.0):
            self.cmb_kdv.addItem(f"% {r:.0f} KDV", r)
        self.spn_alis = QtWidgets.QDoubleSpinBox()
        self.spn_alis.setRange(0.0, 999_999_999.0)
        self.spn_alis.setSuffix(" ₺")
        self.spn_satis = QtWidgets.QDoubleSpinBox()
        self.spn_satis.setRange(0.0, 999_999_999.0)
        self.spn_satis.setSuffix(" ₺")
        self.spn_kritik = QtWidgets.QDoubleSpinBox()
        self.spn_kritik.setRange(0.0, 999_999.0)
        self.spn_kritik.setValue(5.0)
        fl1.addRow("KDV Oranı (Alış / Satış):", self.cmb_kdv)
        fl1.addRow("Birim Alış Fiyatı:", self.spn_alis)
        sat_box = QtWidgets.QHBoxLayout()
        sat_box.setContentsMargins(0, 0, 0, 0)
        sat_box.setSpacing(6)
        sat_box.addWidget(self.spn_satis, 1)
        self._markup_btns: list[QtWidgets.QPushButton] = []
        for pct in (25, 35, 50):
            mb = QtWidgets.QPushButton(f"+%{pct}")
            mb.setMinimumWidth(52)
            mb.setCursor(QtCore.Qt.PointingHandCursor)
            mb.clicked.connect(lambda _c=False, p=pct: self._apply_markup(p))
            sat_box.addWidget(mb)
            self._markup_btns.append(mb)
        fl1.addRow("Birim Satış Fiyatı:", sat_box)
        fl1.addRow("Asgari (Kritik) Stok:", self.spn_kritik)
        self.lbl_marj = QtWidgets.QLabel("Kâr Marjı: % 0,0  |  KDV Dahil Satış: 0,00 ₺")
        self.lbl_marj.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Preferred)
        self.lbl_marj.setStyleSheet(
            "background: #EEF3FA; border: 1px solid #9FB6D4; border-left: 4px solid #E65100; "
            "padding: 5px 10px; font-weight: bold; font-size: 11px; color: #1B365D;"
        )
        fl1.addRow("Kârlılık / KDV Özeti:", self.lbl_marj)
        self.tabs.addTab(t1, "Genel Bilgiler & Fiyatlar")

        t2 = QtWidgets.QWidget()
        fl2 = QtWidgets.QFormLayout(t2)
        fl2.setContentsMargins(14, 14, 14, 14)
        fl2.setSpacing(9)
        self.txt_alis_muh = QtWidgets.QLineEdit("153.20")
        self.txt_satis_muh = QtWidgets.QLineEdit("600.20")
        fl2.addRow("Alışlar Muhasebe Kodu:", attach_hesap_picker(self.txt_alis_muh, self.repo, self.firma_id, self))
        fl2.addRow("Satışlar Muhasebe Kodu:", attach_hesap_picker(self.txt_satis_muh, self.repo, self.firma_id, self))
        self.tabs.addTab(t2, "Muhasebe Kodları")

        t3 = QtWidgets.QWidget()
        fl3 = QtWidgets.QFormLayout(t3)
        fl3.setContentsMargins(14, 14, 14, 14)
        fl3.setSpacing(9)
        self.cmb_birim2 = QtWidgets.QComboBox()
        self.cmb_birim2.addItems(["", "Koli", "Paket", "Kutu", "Palet"])
        self.spn_birim2_kat = QtWidgets.QDoubleSpinBox()
        self.spn_birim2_kat.setRange(1.0, 999_999.0)
        self.spn_birim2_kat.setValue(1.0)
        self.txt_depo = QtWidgets.QLineEdit("Merkez Depo")
        self.chk_seri = QtWidgets.QCheckBox("Seri / Lot Numarası Takibi Zorunlu")
        fl3.addRow("2. Birim (Ambalaj):", self.cmb_birim2)
        fl3.addRow("2. Birim Çevrim Katsayısı:", self.spn_birim2_kat)
        fl3.addRow("Varsayılan Depo:", self.txt_depo)
        fl3.addRow("İzlenebilirlik:", self.chk_seri)
        self.tabs.addTab(t3, "Birimler & Depo")

        bv.addWidget(self.tabs, 1)

        btn_row = QtWidgets.QHBoxLayout()
        self.btn_switch_edit = QtWidgets.QPushButton("✏️ Değiştir Moduna Geç")
        self.btn_switch_edit.clicked.connect(lambda: self._set_readonly(False))
        btn_row.addWidget(self.btn_switch_edit)
        btn_row.addStretch(1)

        self.btn_save = QtWidgets.QPushButton("Kaydet [F2]")
        self.btn_save.setCursor(QtCore.Qt.PointingHandCursor)
        self.btn_save.setStyleSheet(
            "QPushButton { background-color: #E65100; color: #FFFFFF; font-weight: bold; "
            "padding: 7px 22px; border: 1px solid #BF360C; border-radius: 3px; font-size: 11.5px; }"
            "QPushButton:hover { background-color: #F57C00; }"
        )
        self.btn_save.clicked.connect(self._on_save)
        btn_cancel = QtWidgets.QPushButton("Vazgeç [Esc]")
        btn_cancel.setStyleSheet(
            "QPushButton { background-color: #FFFFFF; color: #334155; font-weight: bold; "
            "padding: 7px 18px; border: 1px solid #94A3B8; border-radius: 3px; font-size: 11.5px; }"
        )
        btn_cancel.clicked.connect(self.reject)
        btn_row.addWidget(self.btn_save)
        btn_row.addWidget(btn_cancel)
        bv.addLayout(btn_row)
        root.addWidget(body, 1)
        root.addWidget(build_tiger_status_bar("Malzeme (Stok) Kartı  •  F2 Kaydet  •  ESC Vazgeç"))

        self.lbl_fiyat_analiz = self.lbl_marj
        QtWidgets.QShortcut(QtGui.QKeySequence("F2"), self, self._on_save)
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

    def generate_ean13_barcode(self) -> str:
        return self._generate_ean13()

    def _generate_ean13(self) -> str:
        seed_n = len(self.repo.list_stoklar(self.firma_id)) + 1001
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
                QtWidgets.QMessageBox.warning(self, "Eksik Bilgi", "Malzeme Kodu ve Açıklaması zorunludur.")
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
                QtWidgets.QMessageBox.warning(self, "Kayıt Hatası", str(exc))


class LogoKasaFisiForm(QtWidgets.QDialog):
    """Logo Tiger 3 Kasa İşlem Fişi (Cari Hesap Tahsilat / Ödeme)."""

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
        self.setMinimumSize(760, 540)
        self.setStyleSheet(_LOGO_STYLE)
        self.setWindowTitle("Kasa İşlemleri — Logo Tiger 3 Enterprise")

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(_build_logo_header("KASA İŞLEM FİŞİ", "Cari Hesap Tahsilat / Ödeme  •  F2 Kaydet", module_code="03"))
        root.addWidget(
            build_tiger_command_bar(
                [
                    ("F2 • Kaydet", self._on_save, True),
                    ("Cari Bakiyesini Çek", self.fill_from_cari_balance, False),
                    ("Vazgeç [Esc]", self.reject, False),
                ]
            )
        )

        body = QtWidgets.QWidget()
        bv = QtWidgets.QVBoxLayout(body)
        bv.setContentsMargins(14, 10, 14, 12)
        bv.setSpacing(10)

        grp = QtWidgets.QGroupBox("Fiş Başlık ve Hareket Bilgileri")
        fl = QtWidgets.QFormLayout(grp)
        fl.setContentsMargins(12, 14, 12, 12)
        fl.setSpacing(9)

        self.cmb_tur = QtWidgets.QComboBox()
        self.cmb_tur.addItem("(11) Cari Hesaptan Tahsilat (+)", "TAHSILAT")
        self.cmb_tur.addItem("(12) Cari Hesaba Ödeme / Tediye (-)", "TEDIYE")
        if default_tur == "TEDIYE":
            self.cmb_tur.setCurrentIndex(1)

        self.dt_tarih = QtWidgets.QDateEdit(QtCore.QDate.currentDate())
        self.dt_tarih.setCalendarPopup(True)
        self.dt_tarih.setDisplayFormat("dd.MM.yyyy")
        self.txt_fis_no = QtWidgets.QLineEdit("KSA-001")

        self.cmb_kasa = QtWidgets.QComboBox()
        for k in self.repo.list_kasalar(self.firma_id):
            self.cmb_kasa.addItem(f"[{k['kod']}] {k['ad']}", k["id"])
        if default_kasa_id is not None:
            idx = self.cmb_kasa.findData(default_kasa_id)
            if idx >= 0:
                self.cmb_kasa.setCurrentIndex(idx)

        self.w_cari = ErpCariKodWidget(self.repo, self.firma_id, profil="LOGO_TIGER", allow_empty=True, parent=self)

        self.txt_karsi_muh = QtWidgets.QLineEdit()
        self.spn_tutar = QtWidgets.QDoubleSpinBox()
        self.spn_tutar.setRange(0.0, 999_999_999.0)
        self.spn_tutar.setGroupSeparatorShown(True)
        self.spn_tutar.setSuffix(" ₺")
        self.cmb_doviz = QtWidgets.QComboBox()
        self.cmb_doviz.addItems(["TRY", "USD", "EUR"])
        self.spn_kur = QtWidgets.QDoubleSpinBox()
        self.spn_kur.setRange(0.0001, 9999.0)
        self.spn_kur.setDecimals(4)
        self.spn_kur.setValue(1.0)
        self.txt_ozel_kod = QtWidgets.QLineEdit()
        self.txt_ozel_kod.setPlaceholderText("Özel Kod")
        self.txt_ack = QtWidgets.QLineEdit()
        self.chk_entegre = QtWidgets.QCheckBox("Otomatik Mahsup/Kasa Muhasebe Fişi Kes (100)")
        self.chk_entegre.setChecked(True)

        w_tn = QtWidgets.QWidget()
        hl_tn = QtWidgets.QHBoxLayout(w_tn)
        hl_tn.setContentsMargins(0, 0, 0, 0)
        hl_tn.addWidget(self.dt_tarih)
        hl_tn.addWidget(self.txt_fis_no, 1)

        w_dk = QtWidgets.QWidget()
        hl_dk = QtWidgets.QHBoxLayout(w_dk)
        hl_dk.setContentsMargins(0, 0, 0, 0)
        hl_dk.setSpacing(6)
        hl_dk.addWidget(self.cmb_doviz)
        hl_dk.addWidget(self.spn_kur)
        hl_dk.addWidget(self.txt_ozel_kod, 1)

        fl.addRow("İşlem Türü:", self.cmb_tur)
        fl.addRow("Tarih / Fiş No:", w_tn)
        fl.addRow("Kasa Kodu:", self.cmb_kasa)
        fl.addRow("Cari Hesap:", self.w_cari)
        fl.addRow("Karşı Muhasebe Kodu:", attach_hesap_picker(self.txt_karsi_muh, self.repo, self.firma_id, self))
        fl.addRow("Tutar:", self.spn_tutar)
        fl.addRow("Döviz / Kur / Özel Kod:", w_dk)
        fl.addRow("Açıklama:", self.txt_ack)
        fl.addRow("", self.chk_entegre)
        bv.addWidget(grp)

        self.lbl_tdhp = QtWidgets.QLabel("")
        self.lbl_tdhp.setStyleSheet(
            "background: #EEF3FA; border: 1px solid #9FB6D4; border-left: 4px solid #E65100; "
            "padding: 7px 10px; font-size: 11px; color: #1B365D;"
        )
        bv.addWidget(self.lbl_tdhp)

        btn_row = QtWidgets.QHBoxLayout()
        btn_row.addStretch(1)
        btn_save = QtWidgets.QPushButton("Kaydet [F2]")
        btn_save.setStyleSheet(
            "QPushButton { background-color: #E65100; color: #FFFFFF; font-weight: bold; "
            "padding: 7px 22px; border: 1px solid #BF360C; border-radius: 3px; }"
        )
        btn_save.clicked.connect(self._on_save)
        btn_cancel = QtWidgets.QPushButton("Vazgeç [Esc]")
        btn_cancel.setStyleSheet(
            "QPushButton { background-color: #FFFFFF; color: #334155; font-weight: bold; "
            "padding: 7px 18px; border: 1px solid #94A3B8; border-radius: 3px; }"
        )
        btn_cancel.clicked.connect(self.reject)
        btn_row.addWidget(btn_save)
        btn_row.addWidget(btn_cancel)
        bv.addLayout(btn_row)
        root.addWidget(body, 1)
        root.addWidget(build_tiger_status_bar("Kasa İşlem Fişi  •  F2 Kaydet  •  ESC Vazgeç"))

        QtWidgets.QShortcut(QtGui.QKeySequence("F2"), self, self._on_save)
        self.spn_tutar.valueChanged.connect(self._refresh_preview)
        self.cmb_tur.currentIndexChanged.connect(self._refresh_preview)
        self._refresh_preview()

    def fill_from_cari_balance(self) -> float:
        cid = self.w_cari.current_cari_id()
        if not cid:
            return 0.0
        for c in self.repo.list_cariler(self.firma_id):
            if int(c.get("id") or 0) == int(cid):
                tutar = round(abs(float(c.get("bakiye") or 0.0)), 2)
                if tutar > 0:
                    self.spn_tutar.setValue(tutar)
                return tutar
        return 0.0

    def _refresh_preview(self) -> None:
        tutar = fmt_money(self.spn_tutar.value())
        if self.cmb_tur.currentData() == "TAHSILAT":
            self.lbl_tdhp.setText(f"📒 TDHP Muhasebeleştirme: Borç 100 Kasa [{tutar} ₺]  ⇄  Alacak 120 / Karşı [{tutar} ₺]")
        else:
            self.lbl_tdhp.setText(f"📒 TDHP Muhasebeleştirme: Borç 320 / Karşı [{tutar} ₺]  ⇄  Alacak 100 Kasa [{tutar} ₺]")

    def _on_save(self) -> None:
        kid = self.cmb_kasa.currentData()
        if not kid or self.spn_tutar.value() <= 0:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Uyarı", "Kasa ve sıfırdan büyük tutar giriniz.")
            return
        yon = "GIRIS" if self.cmb_tur.currentData() == "TAHSILAT" else "CIKIS"
        try:
            self.repo.save_kasa_hareketi(
                firma_id=self.firma_id,
                kasa_id=int(kid),
                tarih=self.dt_tarih.date().toString("yyyy-MM-dd"),
                makbuz_no=self.txt_fis_no.text().strip() or "KSA-001",
                islem_yonu=yon,
                tutar=self.spn_tutar.value(),
                aciklama=self.txt_ack.text().strip() or "Logo Kasa İşlemi",
                cari_id=self.w_cari.current_cari_id(),
                karsi_muh_kodu=self.txt_karsi_muh.text().strip(),
                entegre_et=self.chk_entegre.isChecked(),
            )
            self.accept()
        except Exception as exc:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Hata", str(exc))


class LogoBankaFisiForm(QtWidgets.QDialog):
    """Logo Tiger 3 Banka İşlem / Havale-EFT Fişi."""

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
        self.setMinimumSize(760, 540)
        self.setStyleSheet(_LOGO_STYLE)
        self.setWindowTitle("Banka Fişi — Logo Tiger 3 Enterprise")

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(_build_logo_header("BANKA FİŞİ", "Gelen / Gönderilen Havale-EFT  •  F2 Kaydet", module_code="04"))
        root.addWidget(
            build_tiger_command_bar(
                [
                    ("F2 • Kaydet", self._on_save, True),
                    ("Cari Bakiyesini Çek", self.fill_from_cari_balance, False),
                    ("Vazgeç [Esc]", self.reject, False),
                ]
            )
        )

        body = QtWidgets.QWidget()
        bv = QtWidgets.QVBoxLayout(body)
        bv.setContentsMargins(14, 10, 14, 12)
        bv.setSpacing(10)

        grp = QtWidgets.QGroupBox("Banka Dekont ve Havale Bilgileri")
        fl = QtWidgets.QFormLayout(grp)
        fl.setContentsMargins(12, 14, 12, 12)
        fl.setSpacing(9)

        self.cmb_tur = QtWidgets.QComboBox()
        self.cmb_tur.addItem("(03) Gelen Havale / EFT (+)", "GELEN_HAVALE")
        self.cmb_tur.addItem("(04) Gönderilen Havale / EFT (-)", "GIDEN_HAVALE")
        self.cmb_tur.addItem("POS / Kredi Kartı Tahsilatı (+)", "POS_TAHSILAT")
        self.cmb_tur.addItem("Banka Masraf / Komisyon (-)", "MASRAF")
        if default_tur in ("CIKIS", "GIDEN_HAVALE"):
            self.cmb_tur.setCurrentIndex(1)

        self.dt_tarih = QtWidgets.QDateEdit(QtCore.QDate.currentDate())
        self.dt_tarih.setCalendarPopup(True)
        self.dt_tarih.setDisplayFormat("dd.MM.yyyy")
        self.txt_dekont = QtWidgets.QLineEdit("DK-001")

        self.cmb_banka = QtWidgets.QComboBox()
        for b in self.repo.list_bankalar(self.firma_id):
            self.cmb_banka.addItem(f"[{b['kod']}] {b['banka_adi']}", b["id"])
        if default_banka_id is not None:
            idx = self.cmb_banka.findData(default_banka_id)
            if idx >= 0:
                self.cmb_banka.setCurrentIndex(idx)

        self.w_cari = ErpCariKodWidget(self.repo, self.firma_id, profil="LOGO_TIGER", allow_empty=True, parent=self)

        self.txt_karsi_muh = QtWidgets.QLineEdit()
        self.spn_tutar = QtWidgets.QDoubleSpinBox()
        self.spn_tutar.setRange(0.0, 999_999_999.0)
        self.spn_tutar.setGroupSeparatorShown(True)
        self.spn_tutar.setSuffix(" ₺")
        self.cmb_doviz = QtWidgets.QComboBox()
        self.cmb_doviz.addItems(["TRY", "USD", "EUR"])
        self.spn_kur = QtWidgets.QDoubleSpinBox()
        self.spn_kur.setRange(0.0001, 9999.0)
        self.spn_kur.setDecimals(4)
        self.spn_kur.setValue(1.0)
        self.txt_ozel_kod = QtWidgets.QLineEdit()
        self.txt_ozel_kod.setPlaceholderText("Özel Kod")
        self.txt_ack = QtWidgets.QLineEdit()
        self.chk_entegre = QtWidgets.QCheckBox("Otomatik Mahsup Muhasebe Fişi Kes (102)")
        self.chk_entegre.setChecked(True)

        w_tn = QtWidgets.QWidget()
        hl_tn = QtWidgets.QHBoxLayout(w_tn)
        hl_tn.setContentsMargins(0, 0, 0, 0)
        hl_tn.addWidget(self.dt_tarih)
        hl_tn.addWidget(self.txt_dekont, 1)

        w_dk = QtWidgets.QWidget()
        hl_dk = QtWidgets.QHBoxLayout(w_dk)
        hl_dk.setContentsMargins(0, 0, 0, 0)
        hl_dk.setSpacing(6)
        hl_dk.addWidget(self.cmb_doviz)
        hl_dk.addWidget(self.spn_kur)
        hl_dk.addWidget(self.txt_ozel_kod, 1)

        fl.addRow("Fiş Türü:", self.cmb_tur)
        fl.addRow("Tarih / Dekont No:", w_tn)
        fl.addRow("Banka Hesabı:", self.cmb_banka)
        fl.addRow("Cari Hesap:", self.w_cari)
        fl.addRow("Karşı Muhasebe Kodu:", attach_hesap_picker(self.txt_karsi_muh, self.repo, self.firma_id, self))
        fl.addRow("Tutar:", self.spn_tutar)
        fl.addRow("Döviz / Kur / Özel Kod:", w_dk)
        fl.addRow("Açıklama:", self.txt_ack)
        fl.addRow("", self.chk_entegre)
        bv.addWidget(grp)

        self.lbl_tdhp = QtWidgets.QLabel("")
        self.lbl_tdhp.setStyleSheet(
            "background: #EEF3FA; border: 1px solid #9FB6D4; border-left: 4px solid #E65100; "
            "padding: 7px 10px; font-size: 11px; color: #1B365D;"
        )
        bv.addWidget(self.lbl_tdhp)

        btn_row = QtWidgets.QHBoxLayout()
        btn_row.addStretch(1)
        btn_save = QtWidgets.QPushButton("Kaydet [F2]")
        btn_save.setStyleSheet(
            "QPushButton { background-color: #E65100; color: #FFFFFF; font-weight: bold; "
            "padding: 7px 22px; border: 1px solid #BF360C; border-radius: 3px; }"
        )
        btn_save.clicked.connect(self._on_save)
        btn_cancel = QtWidgets.QPushButton("Vazgeç [Esc]")
        btn_cancel.setStyleSheet(
            "QPushButton { background-color: #FFFFFF; color: #334155; font-weight: bold; "
            "padding: 7px 18px; border: 1px solid #94A3B8; border-radius: 3px; }"
        )
        btn_cancel.clicked.connect(self.reject)
        btn_row.addWidget(btn_save)
        btn_row.addWidget(btn_cancel)
        bv.addLayout(btn_row)
        root.addWidget(body, 1)
        root.addWidget(build_tiger_status_bar("Banka Fişi  •  F2 Kaydet  •  ESC Vazgeç"))

        QtWidgets.QShortcut(QtGui.QKeySequence("F2"), self, self._on_save)
        self.spn_tutar.valueChanged.connect(self._refresh_preview)
        self.cmb_tur.currentIndexChanged.connect(self._refresh_preview)
        self._refresh_preview()

    def fill_from_cari_balance(self) -> float:
        cid = self.w_cari.current_cari_id()
        if not cid:
            return 0.0
        for c in self.repo.list_cariler(self.firma_id):
            if int(c.get("id") or 0) == int(cid):
                tutar = round(abs(float(c.get("bakiye") or 0.0)), 2)
                if tutar > 0:
                    self.spn_tutar.setValue(tutar)
                return tutar
        return 0.0

    def _refresh_preview(self) -> None:
        tutar = fmt_money(self.spn_tutar.value())
        giris = self.cmb_tur.currentData() in ("GELEN_HAVALE", "POS_TAHSILAT")
        if giris:
            self.lbl_tdhp.setText(f"📒 TDHP Muhasebeleştirme: Borç 102 Banka [{tutar} ₺]  ⇄  Alacak 120 / Karşı [{tutar} ₺]")
        else:
            self.lbl_tdhp.setText(f"📒 TDHP Muhasebeleştirme: Borç 320 / Karşı [{tutar} ₺]  ⇄  Alacak 102 Banka [{tutar} ₺]")

    def _on_save(self) -> None:
        bid = self.cmb_banka.currentData()
        if not bid or self.spn_tutar.value() <= 0:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Uyarı", "Banka ve sıfırdan büyük tutar giriniz.")
            return
        try:
            self.repo.save_banka_hareketi(
                firma_id=self.firma_id,
                banka_id=int(bid),
                tarih=self.dt_tarih.date().toString("yyyy-MM-dd"),
                dekont_no=self.txt_dekont.text().strip() or "DK-001",
                islem_turu=self.cmb_tur.currentData(),
                tutar=self.spn_tutar.value(),
                aciklama=self.txt_ack.text().strip() or "Logo Banka Dekontu",
                cari_id=self.w_cari.current_cari_id(),
                karsi_muh_kodu=self.txt_karsi_muh.text().strip(),
                entegre_et=self.chk_entegre.isChecked(),
            )
            self.accept()
        except Exception as exc:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Hata", str(exc))
