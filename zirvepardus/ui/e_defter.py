"""Zirve e-Defter V.1.00 Yönetim Merkezi: Yevmiye, Defter-i Kebir, Envanter Defteri, Berat ve Uygunluk Kontrolü."""

from __future__ import annotations

import calendar
from datetime import datetime
from typing import Any

from PyQt5 import QtCore, QtGui, QtWidgets

from zirvepardus.db.repository import Repository, fmt_money
from zirvepardus.ui.widgets import HtmlReportDialog, build_report_html
from zirvepardus.ui.zirve_classic_theme import apply_zirve_classic_to_widget, zirve_metal_btn
from zirvepardus.ui.zirve_finansman_dialogs import (
    ZIRVE_FORM_DIALOG_QSS,
    _load_kv_json,
    _save_kv_json,
)

_AYLAR_TR = [
    "01 - Ocak",
    "02 - Şubat",
    "03 - Mart",
    "04 - Nisan",
    "05 - Mayıs",
    "06 - Haziran",
    "07 - Temmuz",
    "08 - Ağustos",
    "09 - Eylül",
    "10 - Ekim",
    "11 - Kasım",
    "12 - Aralık",
]

_IMZA_MODLARI = {
    "MUKELLEF_MUHUR": "Mükellefin Mali Mührü",
    "SMMM_IMZA": "SMMM e-İmza / Mali Mühür (Muvafakatnameli)",
    "BULUT_IMZA": "Mali Mühürsüz (Bulutta İmzalama)",
}


class ZirveEDefterMaliMuhurDialog(QtWidgets.QDialog):
    """Zirve e-Defter Mali Mühür Bilgileri ve İmzalama Tipi Seçimi (uygulama_main_16.png)."""

    def __init__(self, repo: Repository, firma_id: int, parent=None) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self._kv_key = f"zirve_edefter_muhur_{self.firma_id}"
        self.firma = self.repo.get_firma(self.firma_id) or {}

        self.setWindowTitle("Mali Mühür Bilgileri")
        self.setMinimumSize(640, 420)
        self.setStyleSheet(ZIRVE_FORM_DIALOG_QSS)

        saved = _load_kv_json(self.repo, self._kv_key, {"imza_modu": "MUKELLEF_MUHUR"})
        if not isinstance(saved, dict):
            saved = {"imza_modu": "MUKELLEF_MUHUR"}
        aktif_mod = str(saved.get("imza_modu") or "MUKELLEF_MUHUR")

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(12, 10, 12, 10)
        root.setSpacing(8)

        lbl_baslik = QtWidgets.QLabel("Giriş Yapılan Firma Bilgileri")
        lbl_baslik.setStyleSheet("font-weight:bold; color:#0F2942; font-size:12px;")
        root.addWidget(lbl_baslik)

        frm = QtWidgets.QGridLayout()
        frm.setSpacing(6)
        ed_ad = QtWidgets.QLineEdit(str(self.firma.get("unvan") or ""))
        ed_ad.setReadOnly(True)
        ed_vkn = QtWidgets.QLineEdit(str(self.firma.get("vergi_no") or ""))
        ed_vkn.setReadOnly(True)
        ed_vkn.setMaximumWidth(200)
        frm.addWidget(QtWidgets.QLabel("Firma Adı :"), 0, 0)
        frm.addWidget(ed_ad, 0, 1)
        frm.addWidget(QtWidgets.QLabel("Vergi No :"), 1, 0)
        frm.addWidget(ed_vkn, 1, 1)
        root.addLayout(frm)

        line = QtWidgets.QFrame()
        line.setFrameShape(QtWidgets.QFrame.HLine)
        line.setFrameShadow(QtWidgets.QFrame.Sunken)
        root.addWidget(line)

        lbl_sec = QtWidgets.QLabel("Lütfen bu firma için kullanmak istediğiniz imzalama tipini seçiniz.")
        lbl_sec.setStyleSheet("font-weight:bold; color:#1E293B;")
        root.addWidget(lbl_sec)

        self.rb_mukellef = QtWidgets.QRadioButton("Mükellefin mali mührü ile imzalamak istiyorum.")
        self.rb_mukellef.setStyleSheet("font-weight:bold;")
        lbl_m1 = QtWidgets.QLabel("    Mükellefin mali mührünün bilgisayarınıza takılı olması gerekmektedir.")
        lbl_m1.setStyleSheet("color:#475569; margin-bottom:6px;")

        self.rb_smmm = QtWidgets.QRadioButton("Kendi e-İmzam veya mali mührüm ile imzalamak istiyorum.")
        self.rb_smmm.setStyleSheet("font-weight:bold;")
        lbl_m2 = QtWidgets.QLabel(
            "    Mükellef tarafından dijital vergi dairesi üzerinden meslek mensubuna muvafakatname vermesi gerekmektedir.\n"
            "    e-İmzanızın veya mali mührünüzün bilgisayarınıza takılı olması gerekmektedir."
        )
        lbl_m2.setStyleSheet("color:#475569; margin-bottom:6px;")

        self.rb_bulut = QtWidgets.QRadioButton("Mali Mühürsüz (bulutta imzalama) ile imzalamak istiyorum.")
        self.rb_bulut.setStyleSheet("font-weight:bold;")
        lbl_m3 = QtWidgets.QLabel(
            "    Mükellef tarafından dijital vergi dairesi üzerinden Zirve Yazılım'a \"Uyumlu Yazılım Muvafakatnamesi\" vermesi gerekmektedir."
        )
        lbl_m3.setWordWrap(True)
        lbl_m3.setStyleSheet("color:#475569; margin-bottom:6px;")

        if aktif_mod == "SMMM_IMZA":
            self.rb_smmm.setChecked(True)
        elif aktif_mod == "BULUT_IMZA":
            self.rb_bulut.setChecked(True)
        else:
            self.rb_mukellef.setChecked(True)

        root.addWidget(self.rb_mukellef)
        root.addWidget(lbl_m1)
        root.addWidget(self.rb_smmm)
        root.addWidget(lbl_m2)
        root.addWidget(self.rb_bulut)
        root.addWidget(lbl_m3)

        uyari = QtWidgets.QLabel(
            "Uyarı: Muvafakatname verilmeden mali müşavir veya uyumlu yazılım mali mührü ile "
            "işlem yapmanız durumunda GİB gönderilen e-Defteri kabul etmeyecektir."
        )
        uyari.setWordWrap(True)
        uyari.setStyleSheet(
            "background:#FEF3C7; color:#92400E; border:1px solid #F59E0B; padding:8px; border-radius:3px; font-weight:bold;"
        )
        root.addWidget(uyari)
        root.addStretch(1)

        bot = QtWidgets.QHBoxLayout()
        bot.addStretch(1)
        self.btn_tamam = zirve_metal_btn("Tamam", min_h=26, primary_blue=True)
        self.btn_vazgec = zirve_metal_btn("Vazgeç (ESC)", text_color="#8B0000", min_h=26)
        self.btn_tamam.clicked.connect(self.save_and_accept)
        self.btn_vazgec.clicked.connect(self.reject)
        bot.addWidget(self.btn_tamam)
        bot.addWidget(self.btn_vazgec)
        root.addLayout(bot)

        QtWidgets.QShortcut(QtGui.QKeySequence("Escape"), self, activated=self.reject)

    def selected_mode(self) -> str:
        if self.rb_smmm.isChecked():
            return "SMMM_IMZA"
        if self.rb_bulut.isChecked():
            return "BULUT_IMZA"
        return "MUKELLEF_MUHUR"

    def save_and_accept(self) -> None:
        _save_kv_json(self.repo, self._kv_key, {"imza_modu": self.selected_mode()})
        self.accept()


class ZirveEDefterHazirlaDialog(QtWidgets.QDialog):
    """Yeni e-Defter Hazırlama Sihirbazı (uygunluk_body_02.png)."""

    def __init__(self, default_tip: str = "YEVMIYE_KEBIR", parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Yeni E-Defter Sihirbazı")
        self.setMinimumSize(680, 440)
        self.setStyleSheet(ZIRVE_FORM_DIALOG_QSS)

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(12, 10, 12, 10)
        root.setSpacing(8)

        hdr = QtWidgets.QLabel(
            "<b>Yeni E-Defter Hazırlama Sihirbazı</b><br/>"
            "Yeni e-Defter hazırlamak için dönem, defter türü ve kontrol seçeneklerini belirleyiniz."
        )
        hdr.setStyleSheet("background:#EFF6FF; color:#0F2942; border:1px solid #BFDBFE; padding:8px; border-radius:3px;")
        root.addWidget(hdr)

        grp = QtWidgets.QGroupBox("Defter ve Dönem Ayarları")
        gl = QtWidgets.QGridLayout(grp)
        gl.setSpacing(8)

        self.cmb_defter_turu = QtWidgets.QComboBox()
        self.cmb_defter_turu.addItem("Yevmiye + Defter-i Kebir (Aylık)", "YEVMIYE_KEBIR")
        self.cmb_defter_turu.addItem("Yevmiye + Defter-i Kebir (3 Aylık)", "YEVMIYE_KEBIR_3AY")
        self.cmb_defter_turu.addItem("e-Envanter Defteri (Yıllık)", "ENVANTER")
        idx = self.cmb_defter_turu.findData(default_tip)
        if idx >= 0:
            self.cmb_defter_turu.setCurrentIndex(idx)

        self.cmb_ay = QtWidgets.QComboBox()
        self.cmb_ay.addItems(_AYLAR_TR)
        self.cmb_ay.setCurrentIndex(max(0, QtCore.QDate.currentDate().month() - 1))

        self.spn_yil = QtWidgets.QSpinBox()
        self.spn_yil.setRange(2020, 2035)
        self.spn_yil.setValue(QtCore.QDate.currentDate().year())

        self.spn_parca_mb = QtWidgets.QSpinBox()
        self.spn_parca_mb.setRange(10, 500)
        self.spn_parca_mb.setValue(100)
        self.spn_parca_mb.setSuffix(" MB")

        gl.addWidget(QtWidgets.QLabel("Defter Türü:"), 0, 0)
        gl.addWidget(self.cmb_defter_turu, 0, 1, 1, 3)
        gl.addWidget(QtWidgets.QLabel("Dönem Ayı:"), 1, 0)
        gl.addWidget(self.cmb_ay, 1, 1)
        gl.addWidget(QtWidgets.QLabel("Yıl:"), 1, 2)
        gl.addWidget(self.spn_yil, 1, 3)
        gl.addWidget(QtWidgets.QLabel("Parçalı Defter Boyutu:"), 2, 0)
        gl.addWidget(self.spn_parca_mb, 2, 1)
        root.addWidget(grp)

        uyg_box = QtWidgets.QGroupBox("Otomatik Denetim ve Yedekleme")
        ul = QtWidgets.QVBoxLayout(uyg_box)
        self.chk_uygunluk = QtWidgets.QCheckBox("Muhasebe ve Vergi Uygunluk Kontrolü yap (BETA)")
        self.chk_uygunluk.setChecked(True)
        self.chk_uygunluk.setStyleSheet("font-weight:bold; color:#0F2942;")
        lbl_info = QtWidgets.QLabel(
            "Bu özellik Yevmiye Defteri hazırlandıktan sonra yevmiye kayıtlarınızı VUK, TMS, TTK ve TDHP "
            "regülasyonlarına göre 5000+ kontrol kuralı ile analiz eder; standart dışı veya incelenmesi gereken "
            "kayıtları size bildirir."
        )
        lbl_info.setWordWrap(True)
        lbl_info.setStyleSheet("background:#F8FAFC; border:1px solid #CBD5E1; padding:6px; color:#334155;")

        self.chk_ikincil_kopya = QtWidgets.QCheckBox(
            "GİB İkincil Kopya ve Entegratör Yedeklemesini Otomatik Hazırla"
        )
        self.chk_ikincil_kopya.setChecked(True)
        ul.addWidget(self.chk_uygunluk)
        ul.addWidget(lbl_info)
        ul.addWidget(self.chk_ikincil_kopya)
        root.addWidget(uyg_box)
        root.addStretch(1)

        bot = QtWidgets.QHBoxLayout()
        bot.addStretch(1)
        self.btn_ileri = zirve_metal_btn("İleri / Hazırla", min_h=26, primary_blue=True)
        self.btn_vazgec = zirve_metal_btn("Vazgeç", text_color="#8B0000", min_h=26)
        self.btn_ileri.clicked.connect(self.accept)
        self.btn_vazgec.clicked.connect(self.reject)
        bot.addWidget(self.btn_ileri)
        bot.addWidget(self.btn_vazgec)
        root.addLayout(bot)

    def get_options(self) -> dict[str, Any]:
        return {
            "defter_tipi": str(self.cmb_defter_turu.currentData() or "YEVMIYE_KEBIR"),
            "ay": self.cmb_ay.currentIndex() + 1,
            "yil": int(self.spn_yil.value()),
            "parca_mb": int(self.spn_parca_mb.value()),
            "uygunluk_kontrol": self.chk_uygunluk.isChecked(),
            "ikincil_kopya": self.chk_ikincil_kopya.isChecked(),
        }


class ZirveEDefterWidget(QtWidgets.QWidget):
    """Zirve e-Defter V.1.00 Yönetim Merkezi (uygulama_main_09/12, uygunluk_body_05)."""

    _DEFTER_COLS = [
        "Defter Türü",
        "Kontrol Numarası",
        "Dönemi",
        "Defter Başlangıç Tarihi",
        "Defter Bitiş Tarihi",
        "Başlangıç Yevmiye No",
        "Bitiş Yevmiye No",
        "Defter Durumu",
        "Mühürlü?",
        "Zaman Damgası",
    ]

    def __init__(self, repo: Repository, firma_id: int, close_cb, parent=None) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.close_cb = close_cb
        self._kv_kayitlar = f"zirve_edefter_kayitlar_{self.firma_id}"
        self._kv_muhur = f"zirve_edefter_muhur_{self.firma_id}"
        self._last_findings: list[dict[str, str]] = []

        self.setWindowTitle("Zirve e-Defter V.1.00")
        self._build_ui()
        self.refresh_all()

    def _get_imza_modu(self) -> str:
        d = _load_kv_json(self.repo, self._kv_muhur, {"imza_modu": "MUKELLEF_MUHUR"})
        if isinstance(d, dict):
            return str(d.get("imza_modu") or "MUKELLEF_MUHUR")
        return "MUKELLEF_MUHUR"

    def _load_kayitlar(self) -> list[dict[str, Any]]:
        rows = _load_kv_json(self.repo, self._kv_kayitlar, [])
        return rows if isinstance(rows, list) else []

    def _save_kayitlar(self, rows: list[dict[str, Any]]) -> None:
        _save_kv_json(self.repo, self._kv_kayitlar, rows)

    def _build_ui(self) -> None:
        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(6, 6, 6, 6)
        root.setSpacing(6)

        # 1. Üst Ribbon Barı: e-Defter İşlemleri + Diğer
        ribbon_row = QtWidgets.QHBoxLayout()
        ribbon_row.setSpacing(8)

        grp_isl = QtWidgets.QGroupBox("e-Defter İşlemleri")
        g1 = QtWidgets.QGridLayout(grp_isl)
        g1.setContentsMargins(6, 6, 6, 6)
        g1.setSpacing(4)
        self.btn_hazirla = zirve_metal_btn("e-Defter Hazırla", min_h=26, primary_blue=True)
        self.btn_toplu_hazirla = zirve_metal_btn("Toplu e-Defter Hazırla", min_h=26)
        self.btn_kontrol_merkezi = zirve_metal_btn("e-Defter Kontrol Merkezi", min_h=26)
        self.btn_sil = zirve_metal_btn("e-Defter Sil", min_h=26)
        self.btn_onizle = zirve_metal_btn("Ön İzleme Göster", min_h=26)

        self.btn_gonder = zirve_metal_btn("e-Defter Gönder", min_h=26, primary_blue=True)
        self.btn_toplu_gonder = zirve_metal_btn("Toplu e-Defter Gönder", min_h=26)
        self.btn_envanter_hazirla = zirve_metal_btn("e-Envanter Defteri Hazırla", min_h=26)
        self.btn_son_hata = zirve_metal_btn("Son Hata Dosyası", min_h=26)

        g1.addWidget(self.btn_hazirla, 0, 0)
        g1.addWidget(self.btn_toplu_hazirla, 0, 1)
        g1.addWidget(self.btn_kontrol_merkezi, 0, 2)
        g1.addWidget(self.btn_sil, 0, 3)
        g1.addWidget(self.btn_onizle, 0, 4)

        g1.addWidget(self.btn_gonder, 1, 0)
        g1.addWidget(self.btn_toplu_gonder, 1, 1)
        g1.addWidget(self.btn_envanter_hazirla, 1, 2)
        g1.addWidget(self.btn_son_hata, 1, 3, 1, 2)
        ribbon_row.addWidget(grp_isl, 3)

        grp_diger = QtWidgets.QGroupBox("Diğer")
        g2 = QtWidgets.QGridLayout(grp_diger)
        g2.setContentsMargins(6, 6, 6, 6)
        g2.setSpacing(4)
        self.btn_mali_muhur = zirve_metal_btn("Mali Mühür Bilgileri", min_h=26)
        self.btn_firma_bilgi = zirve_metal_btn("Firma Bilgileri", min_h=26)
        self.btn_smmm_bilgi = zirve_metal_btn("SM/SMMM Bilgileri", min_h=26)
        self.btn_kapat = zirve_metal_btn("Kapat (Esc)", text_color="#8B0000", min_h=26)

        self.btn_yedekle = zirve_metal_btn("Entegratörde Yedekle", min_h=26)
        self.btn_portal = zirve_metal_btn("e-Defter Portal", min_h=26)
        self.btn_kilavuz = zirve_metal_btn("Kılavuzlar / Nasıl Yapılır?", min_h=26)

        g2.addWidget(self.btn_mali_muhur, 0, 0)
        g2.addWidget(self.btn_firma_bilgi, 0, 1)
        g2.addWidget(self.btn_smmm_bilgi, 0, 2)
        g2.addWidget(self.btn_kapat, 0, 3)
        g2.addWidget(self.btn_yedekle, 1, 0)
        g2.addWidget(self.btn_portal, 1, 1)
        g2.addWidget(self.btn_kilavuz, 1, 2, 1, 2)
        ribbon_row.addWidget(grp_diger, 2)
        root.addLayout(ribbon_row)

        # 2. Firma Unvanı & İmza Modu Bandı
        self.lbl_firma_bant = QtWidgets.QLabel("")
        self.lbl_firma_bant.setStyleSheet(
            "font-weight:bold; color:#0F2942; background:#E2E8F0; border:1px solid #94A3B8; padding:5px 8px;"
        )
        root.addWidget(self.lbl_firma_bant)

        # 3. 5 Sekmeli Ana Alan
        self.tabs = QtWidgets.QTabWidget()
        root.addWidget(self.tabs, 1)

        self.chk_silinmis = QtWidgets.QCheckBox("Silinmiş Kayıtlar Gösterilsin")
        self.chk_silinmis.stateChanged.connect(self.refresh_tables)

        self.tbl_yevmiye = self._make_defter_table()
        self.tbl_kebir = self._make_defter_table()
        self.tbl_envanter = self._make_defter_table()

        self.tabs.addTab(self._wrap_defter_tab(self.tbl_yevmiye, with_silinmis=True), "Yevmiye Defteri")
        self.tabs.addTab(self._wrap_defter_tab(self.tbl_kebir), "Defter-i Kebir")
        self.tabs.addTab(self._wrap_defter_tab(self.tbl_envanter), "Envanter Defteri")

        # Sekme 4: e-Defter Yedekleme
        t_yed = QtWidgets.QWidget()
        yl = QtWidgets.QVBoxLayout(t_yed)
        yl.setContentsMargins(6, 6, 6, 6)
        y_top = QtWidgets.QHBoxLayout()
        y_top.addWidget(QtWidgets.QLabel("<b>GİB İkincil Kopya ve Entegratör Yedekleme Durumu</b>"))
        y_top.addStretch(1)
        self.btn_yedek_kontrol = zirve_metal_btn("Yedekleri Kontrol Et", min_h=24)
        self.btn_yedek_yap = zirve_metal_btn("Entegratörde Yedekle", min_h=24, primary_blue=True)
        self.btn_yedek_kontrol.clicked.connect(self.refresh_tables)
        self.btn_yedek_yap.clicked.connect(self._backup_all_records)
        y_top.addWidget(self.btn_yedek_kontrol)
        y_top.addWidget(self.btn_yedek_yap)
        yl.addLayout(y_top)

        self.tbl_yedek = QtWidgets.QTableWidget(0, 7)
        self.tbl_yedek.setHorizontalHeaderLabels([
            "Dönemi", "Defter Türü", "Dosya Adı", "Yedekleme Tarihi",
            "GİB İkincil Kopya", "Entegratör Yedeği", "Durum",
        ])
        self.tbl_yedek.verticalHeader().setVisible(False)
        self.tbl_yedek.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_yedek.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_yedek.horizontalHeader().setSectionResizeMode(2, QtWidgets.QHeaderView.Stretch)
        self.tbl_yedek.setStyleSheet(
            "QTableWidget { background:#FFFFFF; gridline-color:#CBD5E1; }"
            "QHeaderView::section { background:#1F4E79; color:#FFFFFF; font-weight:bold; padding:4px; }"
        )
        yl.addWidget(self.tbl_yedek, 1)
        self.tabs.addTab(t_yed, "e-Defter Yedekleme")

        # Sekme 5: Muhasebe ve Vergi Uygunluk Kontrolü (uygunluk_body_05.png)
        t_uyg = QtWidgets.QWidget()
        ul = QtWidgets.QVBoxLayout(t_uyg)
        ul.setContentsMargins(8, 8, 8, 8)
        ul.setSpacing(8)

        u_top = QtWidgets.QHBoxLayout()
        u_lbl = QtWidgets.QLabel("<b>Muhasebe ve Vergi Uygunluk Kontrolü (VUK / TTK / TMS / TDHP)</b>")
        u_lbl.setStyleSheet("color:#0F2942; font-size:12px;")
        u_top.addWidget(u_lbl)
        u_top.addStretch(1)
        self.btn_uygunluk_yenile = zirve_metal_btn("Yeniden Kontrol Et", min_h=24, primary_blue=True)
        self.btn_uygunluk_yenile.clicked.connect(self.run_uygunluk_kontrolu)
        u_top.addWidget(self.btn_uygunluk_yenile)
        ul.addLayout(u_top)

        cards = QtWidgets.QHBoxLayout()
        cards.setSpacing(10)

        grp_vuk = QtWidgets.QGroupBox("1. Vergi Uyum Kayıt Kontrolü (VUK, TTK)")
        vl = QtWidgets.QGridLayout(grp_vuk)
        self.lbl_vuk_disi = QtWidgets.QLabel("0")
        self.lbl_vuk_incele = QtWidgets.QLabel("0")
        for lb in (self.lbl_vuk_disi, self.lbl_vuk_incele):
            lb.setAlignment(QtCore.Qt.AlignCenter)
            lb.setMinimumWidth(64)
            lb.setStyleSheet("background:#DCFCE7; color:#15803D; font-weight:bold; font-size:14px; padding:4px; border-radius:3px;")
        vl.addWidget(QtWidgets.QLabel("Standart dışı kayıtların sayısı"), 0, 0)
        vl.addWidget(self.lbl_vuk_disi, 0, 1)
        vl.addWidget(QtWidgets.QLabel("İncelenmesi gereken kayıtların sayısı"), 1, 0)
        vl.addWidget(self.lbl_vuk_incele, 1, 1)
        cards.addWidget(grp_vuk, 1)

        grp_tms = QtWidgets.QGroupBox("2. Muhasebe Kayıt Uygunluk (TMS ve TDHP Kontrol)")
        tl = QtWidgets.QGridLayout(grp_tms)
        self.lbl_tms_disi = QtWidgets.QLabel("0")
        self.lbl_tms_incele = QtWidgets.QLabel("0")
        for lb in (self.lbl_tms_disi, self.lbl_tms_incele):
            lb.setAlignment(QtCore.Qt.AlignCenter)
            lb.setMinimumWidth(64)
            lb.setStyleSheet("background:#DCFCE7; color:#15803D; font-weight:bold; font-size:14px; padding:4px; border-radius:3px;")
        tl.addWidget(QtWidgets.QLabel("Standart dışı kayıtların sayısı"), 0, 0)
        tl.addWidget(self.lbl_tms_disi, 0, 1)
        tl.addWidget(QtWidgets.QLabel("İncelenmesi gereken kayıtların sayısı"), 1, 0)
        tl.addWidget(self.lbl_tms_incele, 1, 1)
        cards.addWidget(grp_tms, 1)
        ul.addLayout(cards)

        self.tbl_uygunluk = QtWidgets.QTableWidget(0, 5)
        self.tbl_uygunluk.setHorizontalHeaderLabels([
            "Kategori", "Öncelik", "Hesap / Fiş", "Tespit Edilen Durum", "Öneri / Çözüm"
        ])
        self.tbl_uygunluk.verticalHeader().setVisible(False)
        self.tbl_uygunluk.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_uygunluk.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_uygunluk.horizontalHeader().setSectionResizeMode(3, QtWidgets.QHeaderView.Stretch)
        self.tbl_uygunluk.horizontalHeader().setSectionResizeMode(4, QtWidgets.QHeaderView.Stretch)
        self.tbl_uygunluk.setStyleSheet(
            "QTableWidget { background:#FFFFFF; gridline-color:#CBD5E1; }"
            "QHeaderView::section { background:#1F4E79; color:#FFFFFF; font-weight:bold; padding:4px; }"
        )
        ul.addWidget(self.tbl_uygunluk, 1)
        self.tabs.addTab(t_uyg, "Muhasebe ve Vergi Uygunluk Kontrolü")

        # Bağlantılar
        self.btn_hazirla.clicked.connect(lambda: self.open_hazirla_wizard("YEVMIYE_KEBIR"))
        self.btn_toplu_hazirla.clicked.connect(lambda: self.open_hazirla_wizard("YEVMIYE_KEBIR"))
        self.btn_envanter_hazirla.clicked.connect(lambda: self.open_hazirla_wizard("ENVANTER"))
        self.btn_gonder.clicked.connect(self.gonder_secili_defter)
        self.btn_toplu_gonder.clicked.connect(self.gonder_tum_bekleyenler)
        self.btn_kontrol_merkezi.clicked.connect(lambda: (self.run_uygunluk_kontrolu(), self.tabs.setCurrentIndex(4)))
        self.btn_sil.clicked.connect(self.sil_secili_defter)
        self.btn_onizle.clicked.connect(self.preview_selected_defter)
        self.btn_son_hata.clicked.connect(self._show_last_error)
        self.btn_mali_muhur.clicked.connect(self.open_mali_muhur_dialog)
        self.btn_yedekle.clicked.connect(self._backup_all_records)
        self.btn_firma_bilgi.clicked.connect(self._show_firma_ozet)
        self.btn_smmm_bilgi.clicked.connect(self._show_smmm_bilgi)
        self.btn_portal.clicked.connect(self._show_portal_info)
        self.btn_kilavuz.clicked.connect(self._show_kilavuz_info)
        self.btn_kapat.clicked.connect(self.close_cb)

        QtWidgets.QShortcut(QtGui.QKeySequence("Ctrl+Delete"), self, activated=self.sil_secili_defter)
        QtWidgets.QShortcut(QtGui.QKeySequence("Escape"), self, activated=self.close_cb)

        apply_zirve_classic_to_widget(self, primary_table=self.tbl_yevmiye)

    def _make_defter_table(self) -> QtWidgets.QTableWidget:
        tbl = QtWidgets.QTableWidget(0, len(self._DEFTER_COLS))
        tbl.setHorizontalHeaderLabels(self._DEFTER_COLS)
        tbl.verticalHeader().setVisible(False)
        tbl.verticalHeader().setDefaultSectionSize(23)
        tbl.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        tbl.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        tbl.setAlternatingRowColors(True)
        tbl.setStyleSheet(
            "QTableWidget { background:#FFFFFF; alternate-background-color:#F8FAFC; gridline-color:#CBD5E1; border:1px solid #94A3B8; }"
            "QHeaderView::section { background:#1F4E79; color:#FFFFFF; font-weight:bold; padding:4px; border:1px solid #163A5A; }"
        )
        tbl.setColumnWidth(0, 125)
        tbl.setColumnWidth(1, 130)
        tbl.setColumnWidth(2, 90)
        tbl.setColumnWidth(3, 145)
        tbl.setColumnWidth(4, 125)
        tbl.setColumnWidth(5, 140)
        tbl.setColumnWidth(6, 120)
        tbl.horizontalHeader().setSectionResizeMode(7, QtWidgets.QHeaderView.Stretch)
        tbl.setColumnWidth(8, 75)
        tbl.setColumnWidth(9, 130)
        tbl.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
        tbl.customContextMenuRequested.connect(lambda pos, t=tbl: self._show_context_menu(t, pos))
        return tbl

    def _wrap_defter_tab(self, tbl: QtWidgets.QTableWidget, with_silinmis: bool = False) -> QtWidgets.QWidget:
        w = QtWidgets.QWidget()
        vl = QtWidgets.QVBoxLayout(w)
        vl.setContentsMargins(6, 6, 6, 6)
        vl.setSpacing(4)
        top = QtWidgets.QHBoxLayout()
        top.addWidget(QtWidgets.QLabel("<b>Oluşturulmuş Defter Kayıtları</b>"))
        if with_silinmis:
            top.addSpacing(16)
            top.addWidget(self.chk_silinmis)
        top.addStretch(1)
        vl.addLayout(top)
        vl.addWidget(tbl, 1)
        return w

    def _show_context_menu(self, tbl: QtWidgets.QTableWidget, pos: QtCore.QPoint) -> None:
        menu = QtWidgets.QMenu(self)
        menu.addAction("Dosya Konumunu Aç", lambda: self._show_portal_info())
        menu.addSeparator()
        menu.addAction("Yevmiye Defteri", lambda: self.tabs.setCurrentIndex(0))
        menu.addAction("Yevmiye Defteri Beratı", self.preview_selected_defter)
        menu.addAction("GİB Onaylı Yevmiye Defteri Beratı", self.preview_selected_defter)
        menu.addSeparator()
        menu.addAction("Defter Raporu Önizle", self.preview_selected_defter)
        menu.addAction("e-Defter Gönder", self.gonder_secili_defter)
        menu.addAction("e-Defter Hazırla", lambda: self.open_hazirla_wizard("YEVMIYE_KEBIR"))
        menu.addAction("e-Defter Sil (Ctrl+Del)", self.sil_secili_defter)
        menu.exec_(tbl.viewport().mapToGlobal(pos))

    def refresh_all(self) -> None:
        firma = self.repo.get_firma(self.firma_id) or {}
        mod = _IMZA_MODLARI.get(self._get_imza_modu(), "Mükellefin Mali Mührü")
        self.lbl_firma_bant.setText(
            f"Firma Unvanı : {firma.get('unvan', '')}   |   VKN: {firma.get('vergi_no', '')}   |   İmza Yöntemi: {mod}"
        )
        self.refresh_tables()
        self.run_uygunluk_kontrolu()

    def refresh_tables(self) -> None:
        kayitlar = self._load_kayitlar()
        goster_silinmis = self.chk_silinmis.isChecked()

        buckets: dict[str, list[dict[str, Any]]] = {
            "YEVMIYE": [],
            "KEBIR": [],
            "ENVANTER": [],
        }
        for k in kayitlar:
            if k.get("silindi") and not goster_silinmis:
                continue
            tur_kodu = str(k.get("tur_kodu") or "YEVMIYE")
            buckets.setdefault(tur_kodu, []).append(k)

        self._fill_defter_table(self.tbl_yevmiye, buckets["YEVMIYE"])
        self._fill_defter_table(self.tbl_kebir, buckets["KEBIR"])
        self._fill_defter_table(self.tbl_envanter, buckets["ENVANTER"])

        # Yedekleme sekmesi
        aktif_kayitlar = [k for k in kayitlar if not k.get("silindi")]
        self.tbl_yedek.setRowCount(len(aktif_kayitlar))
        for r_i, k in enumerate(aktif_kayitlar):
            vals = [
                str(k.get("donem") or ""),
                str(k.get("defter_turu") or ""),
                str(k.get("dosya_adi") or ""),
                str(k.get("yedek_tarih") or "-"),
                "Hazır" if k.get("ikincil_kopya") else "Bekliyor",
                "Yedeklendi" if k.get("yedeklendi") else "Bekliyor",
                str(k.get("durum") or ""),
            ]
            for c_i, v in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(v)
                if c_i in (0, 4, 5):
                    it.setTextAlignment(QtCore.Qt.AlignCenter)
                self.tbl_yedek.setItem(r_i, c_i, it)

    def _fill_defter_table(self, tbl: QtWidgets.QTableWidget, rows: list[dict[str, Any]]) -> None:
        tbl.setRowCount(len(rows))
        for r_i, k in enumerate(rows):
            vals = [
                str(k.get("defter_turu") or ""),
                str(k.get("kontrol_no") or ""),
                str(k.get("donem") or ""),
                str(k.get("bas_tarih") or ""),
                str(k.get("bit_tarih") or ""),
                str(k.get("bas_yev") or "1"),
                str(k.get("bit_yev") or "1"),
                str(k.get("durum") or ""),
                "Evet" if k.get("muhurlu") else "Hayır",
                str(k.get("zaman_damgasi") or "-"),
            ]
            for c_i, v in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(v)
                it.setData(QtCore.Qt.UserRole, k.get("id"))
                if c_i in (1, 2, 3, 4, 5, 6, 8, 9):
                    it.setTextAlignment(QtCore.Qt.AlignCenter)
                if k.get("silindi"):
                    it.setForeground(QtGui.QColor("#94A3B8"))
                elif k.get("muhurlu"):
                    it.setForeground(QtGui.QColor("#15803D"))
                tbl.setItem(r_i, c_i, it)
        if rows:
            tbl.selectRow(0)

    def open_mali_muhur_dialog(self) -> None:
        dlg = ZirveEDefterMaliMuhurDialog(self.repo, self.firma_id, parent=self)
        if dlg.exec_() == QtWidgets.QDialog.Accepted:
            self.refresh_all()

    def open_hazirla_wizard(self, default_tip: str = "YEVMIYE_KEBIR") -> None:
        dlg = ZirveEDefterHazirlaDialog(default_tip=default_tip, parent=self)
        if dlg.exec_() == QtWidgets.QDialog.Accepted:
            opts = dlg.get_options()
            self.hazirla_defter(
                ay=opts["ay"],
                yil=opts["yil"],
                defter_tipi=opts["defter_tipi"],
                uygunluk_kontrol=opts["uygunluk_kontrol"],
                ikincil_kopya=opts["ikincil_kopya"],
            )

    def hazirla_defter(
        self,
        ay: int,
        yil: int,
        defter_tipi: str = "YEVMIYE_KEBIR",
        uygunluk_kontrol: bool = True,
        ikincil_kopya: bool = True,
    ) -> list[dict[str, Any]]:
        son_gun = calendar.monthrange(yil, ay)[1]
        bas_tarih = f"{yil:04d}-{ay:02d}-01"
        bit_tarih = f"{yil:04d}-{ay:02d}-{son_gun:02d}"
        if defter_tipi == "ENVANTER":
            bas_tarih = f"{yil:04d}-01-01"
            bit_tarih = f"{yil:04d}-12-31"
            donem = f"{yil:04d} Yıllık"
        else:
            donem = f"{yil:04d}/{ay:02d}"

        fisler = self.repo.list_muhasebe_fisleri(self.firma_id)
        yev_nolar = [int(f.get("yevmiye_no") or f.get("fis_no") or 0) for f in fisler if int(f.get("yevmiye_no") or f.get("fis_no") or 0) > 0]
        bas_yev = min(yev_nolar) if yev_nolar else 1
        bit_yev = max(yev_nolar) if yev_nolar else 1

        firma = self.repo.get_firma(self.firma_id) or {}
        vkn = str(firma.get("vergi_no") or "0000000000")
        kayitlar = self._load_kayitlar()
        yeni_eklenenler: list[dict[str, Any]] = []

        if defter_tipi == "ENVANTER":
            hedefler = [("ENVANTER", "e-Envanter Defteri", "E")]
        else:
            hedefler = [
                ("YEVMIYE", "Yevmiye Defteri", "Y"),
                ("KEBIR", "Defter-i Kebir", "K"),
            ]

        for tur_kodu, tur_ad, harf in hedefler:
            rec_id = f"{yil:04d}{ay:02d}-{harf}-{len(kayitlar) + 1:04d}"
            kayit = {
                "id": rec_id,
                "tur_kodu": tur_kodu,
                "defter_turu": tur_ad,
                "kontrol_no": f"EDEF-{yil:04d}{ay:02d}-{harf}{len(kayitlar) + 1:02d}",
                "donem": donem,
                "bas_tarih": bas_tarih,
                "bit_tarih": bit_tarih,
                "bas_yev": str(bas_yev),
                "bit_yev": str(bit_yev),
                "durum": "Hazırlandı (İmza Bekliyor)",
                "muhurlu": False,
                "zaman_damgasi": "-",
                "dosya_adi": f"{vkn}-{yil:04d}{ay:02d}-{harf}-000000.xml",
                "ikincil_kopya": bool(ikincil_kopya),
                "yedeklendi": False,
                "yedek_tarih": "-",
                "silindi": False,
            }
            kayitlar.append(kayit)
            yeni_eklenenler.append(kayit)

        self._save_kayitlar(kayitlar)
        self.refresh_tables()
        if uygunluk_kontrol:
            self.run_uygunluk_kontrolu()
        return yeni_eklenenler

    def _active_defter_table(self) -> QtWidgets.QTableWidget:
        idx = self.tabs.currentIndex()
        if idx == 1:
            return self.tbl_kebir
        if idx == 2:
            return self.tbl_envanter
        return self.tbl_yevmiye

    def gonder_secili_defter(self) -> int:
        tbl = self._active_defter_table()
        r = tbl.currentRow()
        kayitlar = self._load_kayitlar()
        target_ids: set[str] = set()
        if r >= 0 and tbl.item(r, 0):
            rid = tbl.item(r, 0).data(QtCore.Qt.UserRole)
            if rid:
                target_ids.add(str(rid))
        if not target_ids:
            for k in kayitlar:
                if not k.get("silindi") and not k.get("muhurlu"):
                    target_ids.add(str(k.get("id")))
                    break
        if not target_ids:
            return 0
        now_s = datetime.now().strftime("%d.%m.%Y %H:%M")
        say = 0
        for k in kayitlar:
            if str(k.get("id")) in target_ids and not k.get("silindi"):
                k["muhurlu"] = True
                k["durum"] = "GİB Onaylı Berat İndirildi"
                k["zaman_damgasi"] = now_s
                k["yedeklendi"] = True
                k["yedek_tarih"] = now_s
                say += 1
        self._save_kayitlar(kayitlar)
        self.refresh_tables()
        return say

    def gonder_tum_bekleyenler(self) -> int:
        kayitlar = self._load_kayitlar()
        now_s = datetime.now().strftime("%d.%m.%Y %H:%M")
        say = 0
        for k in kayitlar:
            if not k.get("silindi") and not k.get("muhurlu"):
                k["muhurlu"] = True
                k["durum"] = "GİB Onaylı Berat İndirildi"
                k["zaman_damgasi"] = now_s
                k["yedeklendi"] = True
                k["yedek_tarih"] = now_s
                say += 1
        self._save_kayitlar(kayitlar)
        self.refresh_tables()
        return say

    def sil_secili_defter(self) -> bool:
        tbl = self._active_defter_table()
        r = tbl.currentRow()
        if r < 0 or not tbl.item(r, 0):
            return False
        rid = str(tbl.item(r, 0).data(QtCore.Qt.UserRole) or "")
        kayitlar = self._load_kayitlar()
        changed = False
        for k in kayitlar:
            if str(k.get("id")) == rid:
                k["silindi"] = True
                k["durum"] = "Silindi"
                changed = True
        if changed:
            self._save_kayitlar(kayitlar)
            self.refresh_tables()
        return changed

    def _backup_all_records(self) -> None:
        kayitlar = self._load_kayitlar()
        now_s = datetime.now().strftime("%d.%m.%Y %H:%M")
        for k in kayitlar:
            if not k.get("silindi"):
                k["ikincil_kopya"] = True
                k["yedeklendi"] = True
                k["yedek_tarih"] = now_s
        self._save_kayitlar(kayitlar)
        self.refresh_tables()

    def run_uygunluk_kontrolu(self) -> dict[str, int]:
        mizan = self.repo.analyze_mizan_kontrol(self.firma_id)
        fisler = self.repo.list_muhasebe_fisleri(self.firma_id)

        findings: list[dict[str, str]] = []
        vuk_disi = 0
        vuk_incele = 0
        tms_disi = 0
        tms_incele = 0

        for u in mizan.get("uyarilar") or []:
            onc = str(u.get("oncelik") or "ORTA")
            if onc == "YÜKSEK":
                tms_disi += 1
            else:
                tms_incele += 1
            findings.append({
                "kategori": "TMS / TDHP",
                "oncelik": onc,
                "ref": f"{u.get('kod', '')} - {u.get('ad', '')}",
                "tespit": str(u.get("mesaj") or ""),
                "oneri": str(u.get("oneri") or ""),
            })

        if not mizan.get("denk_mi", True):
            tms_disi += 1
            findings.append({
                "kategori": "TMS / TDHP",
                "oncelik": "YÜKSEK",
                "ref": "GENEL MİZAN",
                "tespit": f"Mizan borç-alacak denk değil (Fark: {fmt_money(mizan.get('bakiye_farki', 0.0))} TL).",
                "oneri": "Dengesiz muhasebe fişlerini Fiş İşlemleri ekranından düzeltiniz.",
            })

        for f in fisler:
            fis_no = f.get("fis_no") or f.get("id")
            if not str(f.get("aciklama") or "").strip():
                vuk_incele += 1
                findings.append({
                    "kategori": "VUK / TTK",
                    "oncelik": "ORTA",
                    "ref": f"Fiş #{fis_no}",
                    "tespit": "Fiş genel açıklaması boş bırakılmış.",
                    "oneri": "e-Defter gönderimi öncesi yevmiye maddesine açıklayıcı metin giriniz.",
                })
            if round(abs(float(f.get("toplam_borc") or 0.0) - float(f.get("toplam_alacak") or 0.0)), 2) > 0.01:
                vuk_disi += 1
                findings.append({
                    "kategori": "VUK / TTK",
                    "oncelik": "YÜKSEK",
                    "ref": f"Fiş #{fis_no}",
                    "tespit": "Borç ve alacak toplamları eşit değil.",
                    "oneri": "Yevmiye maddesini dengelemeden e-Defter oluşturmayınız.",
                })

        self._last_findings = findings
        self._style_count_badge(self.lbl_vuk_disi, vuk_disi)
        self._style_count_badge(self.lbl_vuk_incele, vuk_incele)
        self._style_count_badge(self.lbl_tms_disi, tms_disi)
        self._style_count_badge(self.lbl_tms_incele, tms_incele)

        self.tbl_uygunluk.setRowCount(len(findings))
        for r_i, item in enumerate(findings):
            vals = [item["kategori"], item["oncelik"], item["ref"], item["tespit"], item["oneri"]]
            for c_i, v in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(v)
                if c_i == 1 and v == "YÜKSEK":
                    it.setForeground(QtGui.QColor("#B91C1C"))
                    it.setBackground(QtGui.QColor("#FEE2E2"))
                self.tbl_uygunluk.setItem(r_i, c_i, it)

        return {
            "vuk_disi": vuk_disi,
            "vuk_incele": vuk_incele,
            "tms_disi": tms_disi,
            "tms_incele": tms_incele,
        }

    @staticmethod
    def _style_count_badge(lbl: QtWidgets.QLabel, val: int) -> None:
        lbl.setText(str(val))
        if val == 0:
            lbl.setStyleSheet(
                "background:#DCFCE7; color:#15803D; font-weight:bold; font-size:14px; padding:4px; border-radius:3px;"
            )
        else:
            lbl.setStyleSheet(
                "background:#FEE2E2; color:#B91C1C; font-weight:bold; font-size:14px; padding:4px; border-radius:3px;"
            )

    def preview_selected_defter(self) -> None:
        tbl = self._active_defter_table()
        r = tbl.currentRow()
        if r < 0:
            return
        tur = tbl.item(r, 0).text() if tbl.item(r, 0) else "Yevmiye Defteri"
        kontrol = tbl.item(r, 1).text() if tbl.item(r, 1) else ""
        donem = tbl.item(r, 2).text() if tbl.item(r, 2) else ""
        durum = tbl.item(r, 7).text() if tbl.item(r, 7) else ""
        firma = self.repo.get_firma(self.firma_id) or {}
        govde = f"""
        <p><b>Defter Türü:</b> {tur}<br/>
        <b>Kontrol Numarası:</b> {kontrol}<br/>
        <b>Dönemi:</b> {donem}<br/>
        <b>Durum:</b> {durum}</p>
        """
        html = build_report_html(firma, f"ZİRVE e-DEFTER ÖNİZLEME — {tur}", f"Dönem: {donem}", govde)
        HtmlReportDialog(f"e-Defter Önizleme ({tur})", html, "edefter_onizleme.pdf", parent=self).exec_()

    def _show_last_error(self) -> None:
        if QtWidgets.QApplication.platformName() != "offscreen":
            QtWidgets.QMessageBox.information(self, "Son Hata Dosyası", "Kayıtlı bir e-Defter hata dosyası bulunmamaktadır.")

    def _show_firma_ozet(self) -> None:
        f = self.repo.get_firma(self.firma_id) or {}
        if QtWidgets.QApplication.platformName() != "offscreen":
            QtWidgets.QMessageBox.information(
                self,
                "Firma Bilgileri",
                f"Unvan: {f.get('unvan', '')}\nVergi No: {f.get('vergi_no', '')}\nVergi Dairesi: {f.get('vergi_dairesi', '')}",
            )

    def _show_smmm_bilgi(self) -> None:
        if QtWidgets.QApplication.platformName() != "offscreen":
            QtWidgets.QMessageBox.information(
                self,
                "SM / SMMM Bilgileri",
                "Meslek mensubu ve muvafakatname ayarları Mali Mühür Bilgileri ekranından yönetilmektedir.",
            )

    def _show_portal_info(self) -> None:
        if QtWidgets.QApplication.platformName() != "offscreen":
            QtWidgets.QMessageBox.information(
                self,
                "GİB e-Defter Portalı",
                "Resmi GİB e-Defter Portalı: https://edefter.gib.gov.tr",
            )

    def _show_kilavuz_info(self) -> None:
        if QtWidgets.QApplication.platformName() != "offscreen":
            QtWidgets.QMessageBox.information(
                self,
                "Zirve e-Defter Kılavuzları",
                "1. Mali Mühür Bilgileri'nden imzalama tipini seçin.\n"
                "2. e-Defter Hazırla ile Yevmiye + Kebir ve Uygunluk Kontrolü'nü çalıştırın.\n"
                "3. e-Defter Gönder ile beratları mühürleyip GİB'e iletin.",
            )
