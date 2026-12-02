"""Uygulama 2: Logo Tiger 3 Enterprise Bağımsız Masaüstü Uygulaması.

Tamamen kendi açılış ekranına (LogoTigerLoginDialog), kendi ana penceresine
(LogoTigerMainWindow), sol modül ağacına, Logo browser (liste) ekranlarına ve
Logo Tiger 3 iç kart/fiş formlarına sahip bağımsız ERP uygulamasıdır.
"""

from __future__ import annotations

import sys
from typing import Any, Callable

from PyQt5 import QtCore, QtGui, QtWidgets

from zirvepardus.db.repository import Repository, fmt_money
from zirvepardus.ui.erp_forms.logo_tiger_forms import (
    LogoBankaFisiForm,
    LogoCariKartForm,
    LogoKasaFisiForm,
    LogoMalzemeKartForm,
)


# ---------------------------------------------------------------------------
# 1. LOGO TIGER 3 BAĞIMSIZ GİRİŞ PENCERESİ (SEKME YOK)
# ---------------------------------------------------------------------------
class LogoTigerLoginDialog(QtWidgets.QDialog):
    """Logo Tiger 3 Enterprise açılış / sistem giriş penceresi."""

    def __init__(
        self,
        repo: Repository,
        aktif_firma_id: int | None = None,
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.secilen_firma_id: int | None = aktif_firma_id
        self.secilen_kullanici: str = "SERVER"
        self.secilen_donem_yili: int = 2026

        self.setWindowTitle("Logo Tiger 3 Enterprise — Sisteme Giriş")
        self.setMinimumSize(760, 470)
        self.resize(760, 470)
        self.setModal(True)

        root = QtWidgets.QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Sol Marka Paneli
        brand = QtWidgets.QFrame()
        brand.setFixedWidth(285)
        brand.setStyleSheet(
            "QFrame { background-color: #1B365D; border-right: 4px solid #E65100; color: #FFFFFF; }"
            "QLabel { background: transparent; border: none; }"
        )
        bv = QtWidgets.QVBoxLayout(brand)
        bv.setContentsMargins(24, 28, 22, 20)
        bv.setSpacing(12)

        lbl_badge = QtWidgets.QLabel("LOGO")
        lbl_badge.setFixedWidth(108)
        lbl_badge.setAlignment(QtCore.Qt.AlignCenter)
        lbl_badge.setStyleSheet(
            "background-color: #E65100; color: #FFFFFF; font-size: 20px; "
            "font-weight: bold; padding: 6px 12px; border-radius: 4px; letter-spacing: 2px;"
        )
        bv.addWidget(lbl_badge)

        lbl_prod = QtWidgets.QLabel("TIGER 3\nENTERPRISE")
        lbl_prod.setStyleSheet("font-size: 24px; font-weight: bold; color: #FFFFFF;")
        bv.addWidget(lbl_prod)

        lbl_sub = QtWidgets.QLabel("Kurumsal Kaynak Planlama • ERP\nOrtak TDHP & e-Devlet Altyapısı")
        lbl_sub.setWordWrap(True)
        lbl_sub.setStyleSheet("font-size: 11px; color: #CBD5E1;")
        bv.addWidget(lbl_sub)
        bv.addSpacing(10)

        info = QtWidgets.QFrame()
        info.setStyleSheet(
            "QFrame { background: rgba(255,255,255,0.08); border: 1px solid #335584; border-radius: 5px; }"
            "QLabel { background: transparent; border: none; }"
        )
        iv = QtWidgets.QVBoxLayout(info)
        iv.setContentsMargins(12, 10, 12, 10)
        iv.setSpacing(5)
        for txt, col in [
            ("Veritabanı Sunucusu: LOCALHOST\\SQL", "#E2E8F0"),
            ("Veritabanı Adı: TIGER3_PARDUS", "#E2E8F0"),
            ("Bağlantı Durumu: ● Çevrimiçi", "#4ADE80"),
        ]:
            l_i = QtWidgets.QLabel(txt)
            l_i.setWordWrap(True)
            l_i.setStyleSheet(f"font-size: 10.5px; color: {col}; font-weight: bold;")
            iv.addWidget(l_i)
        bv.addWidget(info)
        bv.addStretch(1)

        lbl_ver = QtWidgets.QLabel("Sürüm: 2.91.00.00  |  TDHP Uyumlu")
        lbl_ver.setStyleSheet("font-size: 10px; color: #94A3B8;")
        bv.addWidget(lbl_ver)
        root.addWidget(brand)

        # Sağ Giriş Kartı
        right = QtWidgets.QWidget()
        right.setStyleSheet("background-color: #F4F6F9; color: #1E293B;")
        rv = QtWidgets.QVBoxLayout(right)
        rv.setContentsMargins(28, 24, 28, 20)
        rv.setSpacing(12)

        lbl_hdr = QtWidgets.QLabel("Sisteme Giriş")
        lbl_hdr.setStyleSheet("font-size: 18px; font-weight: bold; color: #1B365D;")
        rv.addWidget(lbl_hdr)

        lbl_desc = QtWidgets.QLabel("Kullanıcı bilgileriniz, çalışılacak firma ve mali dönemi seçiniz.")
        lbl_desc.setStyleSheet("font-size: 11px; color: #64748B;")
        rv.addWidget(lbl_desc)

        card = QtWidgets.QFrame()
        card.setObjectName("LogoLoginCard")
        card.setStyleSheet(
            "QFrame#LogoLoginCard { background: #FFFFFF; border: 1px solid #CBD5E1; border-radius: 6px; }"
            "QFrame#LogoLoginCard QLabel { background: transparent; border: none; }"
        )
        fl = QtWidgets.QFormLayout(card)
        fl.setContentsMargins(20, 18, 20, 18)
        fl.setSpacing(11)
        fl.setLabelAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)

        inp_css = (
            "QLineEdit, QComboBox, QDateEdit { background: #FFFFFF; border: 1px solid #94A3B8; "
            "border-radius: 3px; padding: 5px 8px; font-size: 11.5px; color: #0F172A; min-height: 24px; }"
            "QLineEdit:focus, QComboBox:focus, QDateEdit:focus { border: 1.5px solid #E65100; }"
        )

        self.cmb_kullanici = QtWidgets.QComboBox()
        self.cmb_kullanici.setEditable(True)
        users = [u["kullanici_kodu"] for u in self.repo.list_kullanicilar()] or ["SERVER", "PARDUS"]
        self.cmb_kullanici.addItems(users)
        self.cmb_kullanici.setCurrentText("SERVER")
        self.cmb_kullanici.setStyleSheet(inp_css)

        self.txt_sifre = QtWidgets.QLineEdit()
        self.txt_sifre.setEchoMode(QtWidgets.QLineEdit.Password)
        self.txt_sifre.setPlaceholderText("Şifre (varsayılan: boş)")
        self.txt_sifre.setStyleSheet(inp_css)

        self.cmb_firma = QtWidgets.QComboBox()
        self.cmb_firma.setStyleSheet(inp_css)
        self.cmb_donem = QtWidgets.QComboBox()
        self.cmb_donem.setStyleSheet(inp_css)
        self.dt_tarih = QtWidgets.QDateEdit(QtCore.QDate.currentDate())
        self.dt_tarih.setCalendarPopup(True)
        self.dt_tarih.setDisplayFormat("dd.MM.yyyy")
        self.dt_tarih.setStyleSheet(inp_css)

        for f in self.repo.list_firmalar():
            self.cmb_firma.addItem(f"[{f['kisa_kod']}] {f['unvan']}", int(f["id"]))
        if aktif_firma_id is not None:
            idx = self.cmb_firma.findData(int(aktif_firma_id))
            if idx >= 0:
                self.cmb_firma.setCurrentIndex(idx)

        self.cmb_firma.currentIndexChanged.connect(self._refresh_donemler)
        self._refresh_donemler()

        for lbl_t, w in [
            ("Kullanıcı Adı:", self.cmb_kullanici),
            ("Şifre:", self.txt_sifre),
            ("Firma:", self.cmb_firma),
            ("Çalışma Dönemi:", self.cmb_donem),
            ("Çalışma Tarihi:", self.dt_tarih),
        ]:
            lbl = QtWidgets.QLabel(lbl_t)
            lbl.setStyleSheet("font-size: 11.5px; font-weight: bold; color: #334155;")
            fl.addRow(lbl, w)

        rv.addWidget(card, 1)

        btn_row = QtWidgets.QHBoxLayout()
        btn_row.addStretch(1)
        btn_vazgec = QtWidgets.QPushButton("Vazgeç [Esc]")
        btn_vazgec.setStyleSheet(
            "QPushButton { background: #FFFFFF; color: #475569; border: 1px solid #94A3B8; "
            "border-radius: 4px; padding: 8px 18px; font-weight: bold; font-size: 11.5px; }"
        )
        btn_vazgec.clicked.connect(self.reject)
        btn_tamam = QtWidgets.QPushButton("Tamam [F2]")
        btn_tamam.setCursor(QtCore.Qt.PointingHandCursor)
        btn_tamam.setStyleSheet(
            "QPushButton { background: #E65100; color: #FFFFFF; border: 1px solid #BF360C; "
            "border-radius: 4px; padding: 8px 26px; font-weight: bold; font-size: 12px; }"
        )
        btn_tamam.clicked.connect(self._on_login)
        btn_row.addWidget(btn_vazgec)
        btn_row.addWidget(btn_tamam)
        rv.addLayout(btn_row)
        root.addWidget(right, 1)

        QtWidgets.QShortcut(QtGui.QKeySequence("F2"), self, self._on_login)
        QtWidgets.QShortcut(QtGui.QKeySequence("Return"), self, self._on_login)

    def _refresh_donemler(self) -> None:
        fid = self.cmb_firma.currentData()
        self.cmb_donem.clear()
        yil = 2026
        if fid is not None:
            f = self.repo.get_firma(int(fid))
            if f:
                yil = int(f.get("donem_yili", 2026))
        for i, y in enumerate([yil, yil - 1, yil - 2]):
            self.cmb_donem.addItem(f"{i + 1:02d} - 01.01.{y} - 31.12.{y}", y)

    def _on_login(self) -> None:
        fid = self.cmb_firma.currentData()
        if fid is None:
            return
        user = self.cmb_kullanici.currentText().strip().upper() or "SERVER"
        pw = self.txt_sifre.text().strip()
        if not self.repo.verify_kullanici_sifre(user, pw):
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.critical(self, "Hatalı Şifre", f"'{user}' kullanıcısının şifresi hatalı!")
            return
        if not self.repo.can_kullanici_access_firma(user, int(fid)):
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.critical(self, "Yetki Yok", "Bu firmaya giriş yetkiniz yok.")
            return
        self.secilen_firma_id = int(fid)
        self.secilen_kullanici = user
        self.secilen_donem_yili = int(self.cmb_donem.currentData() or 2026)
        self.accept()


# ---------------------------------------------------------------------------
# 2. YEREL LOGO TIGER 3 BROWSER (LİSTE) EKRANLARI
# ---------------------------------------------------------------------------
_LOGO_TABLE_CSS = """
QTableWidget {
    background-color: #FFFFFF;
    alternate-background-color: #F8FAFC;
    border: 1px solid #9FB6D4;
    gridline-color: #E2E8F0;
    font-size: 11px;
    selection-background-color: #1B365D;
    selection-color: #FFFFFF;
}
QHeaderView::section {
    background-color: #1B365D;
    color: #FFFFFF;
    font-weight: bold;
    padding: 5px 7px;
    border: 1px solid #2A4A78;
    font-size: 11px;
}
"""


def _logo_browser_banner(title: str, right_widget: QtWidgets.QWidget | None = None) -> QtWidgets.QFrame:
    bar = QtWidgets.QFrame()
    bar.setStyleSheet(
        "QFrame { background: #EEF3FA; border: 1px solid #9FB6D4; border-left: 4px solid #E65100; border-radius: 3px; }"
        "QLabel { background: transparent; border: none; }"
    )
    hl = QtWidgets.QHBoxLayout(bar)
    hl.setContentsMargins(10, 6, 10, 6)
    lbl_b = QtWidgets.QLabel("LOGO TIGER 3")
    lbl_b.setStyleSheet(
        "background: #1B365D; color: #FFFFFF; font-weight: bold; font-size: 10px; padding: 2px 8px; border-radius: 3px;"
    )
    hl.addWidget(lbl_b)
    lbl_t = QtWidgets.QLabel(title)
    lbl_t.setStyleSheet("color: #1B365D; font-weight: bold; font-size: 12px;")
    hl.addWidget(lbl_t)
    hl.addStretch(1)
    if right_widget is not None:
        hl.addWidget(right_widget)
    return bar


def _logo_btn(text: str, accent: bool = False) -> QtWidgets.QPushButton:
    btn = QtWidgets.QPushButton(text)
    btn.setCursor(QtCore.Qt.PointingHandCursor)
    if accent:
        btn.setStyleSheet(
            "QPushButton { background: #E65100; color: #FFFFFF; border: 1px solid #BF360C; "
            "border-radius: 3px; padding: 5px 12px; font-weight: bold; font-size: 11px; }"
            "QPushButton:hover { background: #F57C00; }"
        )
    else:
        btn.setStyleSheet(
            "QPushButton { background: #FFFFFF; color: #1B365D; border: 1px solid #9FB6D4; "
            "border-radius: 3px; padding: 5px 12px; font-weight: bold; font-size: 11px; }"
            "QPushButton:hover { background: #FFF3E0; border-color: #E65100; }"
        )
    return btn


class LogoCariBrowser(QtWidgets.QWidget):
    """Logo Tiger 3 Cari Hesaplar Browser Ekranı."""

    veri_degisti = QtCore.pyqtSignal()

    def __init__(self, repo: Repository, firma_id: int, close_cb: Callable[[], None], parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.close_cb = close_cb

        vbox = QtWidgets.QVBoxLayout(self)
        vbox.setContentsMargins(8, 8, 8, 8)
        vbox.setSpacing(6)

        flt_w = QtWidgets.QWidget()
        flt_l = QtWidgets.QHBoxLayout(flt_w)
        flt_l.setContentsMargins(0, 0, 0, 0)
        flt_l.setSpacing(6)
        self.txt_ara = QtWidgets.QLineEdit()
        self.txt_ara.setPlaceholderText("Kod / Ünvan / VKN ara...")
        self.txt_ara.setFixedWidth(210)
        self.txt_ara.textChanged.connect(self.refresh_all)
        self.cmb_tip_filtre = QtWidgets.QComboBox()
        for t_lbl, t_val in [
            ("Tüm Türler", ""),
            ("Alıcı (Müşteri)", "ALICI"),
            ("Satıcı (Tedarikçi)", "SATICI"),
            ("Alıcı + Satıcı", "ALICI_SATICI"),
        ]:
            self.cmb_tip_filtre.addItem(t_lbl, t_val)
        self.cmb_tip_filtre.currentIndexChanged.connect(self.refresh_all)
        self.cmb_bakiye_filtre = QtWidgets.QComboBox()
        for b_lbl, b_val in [
            ("Tüm Bakiyeler", ""),
            ("Borçlu (B)", "BORCLU"),
            ("Alacaklı (A)", "ALACAKLI"),
            ("Risk Limiti Aşımı", "RISK_ASIMI"),
        ]:
            self.cmb_bakiye_filtre.addItem(b_lbl, b_val)
        self.cmb_bakiye_filtre.currentIndexChanged.connect(self.refresh_all)
        flt_l.addWidget(self.txt_ara)
        flt_l.addWidget(self.cmb_tip_filtre)
        flt_l.addWidget(self.cmb_bakiye_filtre)
        vbox.addWidget(_logo_browser_banner("Cari Hesaplar (Alıcılar & Satıcılar)", flt_w))

        from zirvepardus.ui.erp_forms.irsaliye_cek_modules import _erp_kpi_strip

        kpi_row, self._cari_kpi = _erp_kpi_strip(
            [
                ("kart_adedi", "TOPLAM CARİ KART", "#1B365D"),
                ("borc_toplam", "TOPLAM BORÇ (ALACAKLARIMIZ)", "#0F766E"),
                ("alacak_toplam", "TOPLAM ALACAK (BORÇLARIMIZ)", "#E65100"),
                ("net_bakiye", "NET CARİ BAKİYE", "#1D4ED8"),
            ]
        )
        vbox.addLayout(kpi_row)

        self.table = QtWidgets.QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(["Kod", "Ünvan", "Tür", "VKN / TCKN", "Borç", "Alacak", "Bakiye"])
        self.table.setStyleSheet(_LOGO_TABLE_CSS)
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
        self.table.doubleClicked.connect(lambda: self._open_card("EDIT"))
        self.table.itemSelectionChanged.connect(self._update_cari_preview)
        self.table.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self._on_context_menu)

        self.pnl_cari_detay = QtWidgets.QFrame()
        self.pnl_cari_detay.setFixedWidth(260)
        self.pnl_cari_detay.setStyleSheet(
            "QFrame { background: #FFFFFF; border: 1px solid #CBD5E1; border-top: 3px solid #E65100; border-radius: 4px; }"
            "QLabel { background: transparent; border: none; color: #1E293B; font-size: 11px; }"
        )
        pv = QtWidgets.QVBoxLayout(self.pnl_cari_detay)
        pv.setContentsMargins(12, 10, 12, 10)
        pv.setSpacing(6)
        lbl_ph = QtWidgets.QLabel("SEÇİLİ CARİ HIZLI KARTI")
        lbl_ph.setStyleSheet("font-weight: bold; color: #1B365D; font-size: 11px;")
        pv.addWidget(lbl_ph)
        self.lbl_c_unvan = QtWidgets.QLabel("Cari seçiniz...")
        self.lbl_c_unvan.setWordWrap(True)
        self.lbl_c_unvan.setStyleSheet("font-weight: bold; color: #E65100; font-size: 12px;")
        pv.addWidget(self.lbl_c_unvan)
        self.lbl_c_meta = QtWidgets.QLabel("-")
        self.lbl_c_meta.setWordWrap(True)
        pv.addWidget(self.lbl_c_meta)
        self.lbl_c_ilet = QtWidgets.QLabel("-")
        self.lbl_c_ilet.setWordWrap(True)
        pv.addWidget(self.lbl_c_ilet)
        self.lbl_c_bak = QtWidgets.QLabel("Bakiye: 0,00 ₺")
        self.lbl_c_bak.setStyleSheet("font-weight: bold; color: #1B365D; padding-top: 4px;")
        pv.addWidget(self.lbl_c_bak)
        self.prg_c_risk = QtWidgets.QProgressBar()
        self.prg_c_risk.setRange(0, 100)
        self.prg_c_risk.setValue(0)
        self.prg_c_risk.setFormat("Risk Kullanımı: %p%")
        pv.addWidget(self.prg_c_risk)
        pv.addStretch(1)
        b_p_ext = _logo_btn("Ekstre [F8]")
        b_p_tah = _logo_btn("Tahsilat Fişi", accent=True)
        b_p_edt = _logo_btn("Kartı Değiştir")
        b_p_ext.clicked.connect(self.open_ekstre)
        b_p_tah.clicked.connect(self._open_kasa_tahsilat)
        b_p_edt.clicked.connect(lambda: self._open_card("EDIT"))
        for bp in (b_p_ext, b_p_tah, b_p_edt):
            pv.addWidget(bp)

        split = QtWidgets.QSplitter(QtCore.Qt.Horizontal)
        split.addWidget(self.table)
        split.addWidget(self.pnl_cari_detay)
        split.setStretchFactor(0, 1)
        vbox.addWidget(split, 1)

        self.lbl_ozet = QtWidgets.QLabel("Cari özetleri yükleniyor...")
        self.lbl_ozet.setStyleSheet(
            "background: #EEF2F6; border: 1px solid #CBD5E1; border-left: 4px solid #E65100; "
            "padding: 6px 12px; font-weight: bold; font-size: 11px; color: #1B365D;"
        )
        vbox.addWidget(self.lbl_ozet)

        act = QtWidgets.QHBoxLayout()
        btn_new = _logo_btn("Ekle [Ins]", accent=True)
        btn_edit = _logo_btn("Değiştir [F2]")
        btn_insp = _logo_btn("İncele")
        btn_ext = _logo_btn("Ekstre [F8]")
        btn_pdf = _logo_btn("PDF / Yazdır [Ctrl+P]")
        btn_csv = _logo_btn("Excel / CSV [Ctrl+E]")
        btn_del = _logo_btn("Çıkar")
        btn_f9 = _logo_btn("F9 • İşlemler ▾")
        f9_menu = QtWidgets.QMenu(btn_f9)
        f9_menu.addAction("Ekle [Ins]", lambda: self._open_card("NEW"))
        f9_menu.addAction("Değiştir", lambda: self._open_card("EDIT"))
        f9_menu.addAction("İncele", lambda: self._open_card("INSPECT"))
        f9_menu.addAction("Hesap Özeti / Ekstre [F8]", self.open_ekstre)
        f9_menu.addSeparator()
        f9_menu.addAction("Kasa Tahsilat Fişi Aç", self._open_kasa_tahsilat)
        f9_menu.addAction("Yenile [F5]", self.refresh_all)
        btn_f9.setMenu(f9_menu)
        btn_cls = _logo_btn("Kapat [Esc]")

        btn_new.clicked.connect(lambda: self._open_card("NEW"))
        btn_edit.clicked.connect(lambda: self._open_card("EDIT"))
        btn_insp.clicked.connect(lambda: self._open_card("INSPECT"))
        btn_ext.clicked.connect(self.open_ekstre)
        btn_pdf.clicked.connect(lambda: self.export_pdf())
        btn_csv.clicked.connect(lambda: self.export_csv())
        btn_del.clicked.connect(self._delete_selected)
        btn_cls.clicked.connect(self.close_cb)

        for b in (btn_new, btn_edit, btn_insp, btn_ext, btn_pdf, btn_csv, btn_del, btn_f9):
            act.addWidget(b)
        act.addStretch(1)
        act.addWidget(btn_cls)
        vbox.addLayout(act)

        QtWidgets.QShortcut(QtGui.QKeySequence("Insert"), self, lambda: self._open_card("NEW"))
        QtWidgets.QShortcut(QtGui.QKeySequence("F8"), self, self.open_ekstre)
        QtWidgets.QShortcut(QtGui.QKeySequence("Ctrl+P"), self, self.export_pdf)
        QtWidgets.QShortcut(QtGui.QKeySequence("Ctrl+E"), self, self.export_csv)
        self.refresh_all()

    def _selected_cari(self) -> dict[str, Any] | None:
        r = self.table.currentRow()
        if r < 0 or not self.table.item(r, 0):
            return None
        return self.table.item(r, 0).data(QtCore.Qt.UserRole)

    def _on_context_menu(self, pos: QtCore.QPoint) -> None:
        m = QtWidgets.QMenu(self)
        m.addAction("Ekle [Ins]", lambda: self._open_card("NEW"))
        m.addAction("Değiştir", lambda: self._open_card("EDIT"))
        m.addAction("İncele", lambda: self._open_card("INSPECT"))
        m.addAction("Hesap Özeti / Ekstre [F8]", self.open_ekstre)
        m.addSeparator()
        m.addAction("Kasa Tahsilat Fişi", self._open_kasa_tahsilat)
        m.addAction("Excel / CSV Dışa Aktar [Ctrl+E]", self.export_csv)
        m.addAction("Çıkar (Sil)", self._delete_selected)
        m.exec_(self.table.viewport().mapToGlobal(pos))

    def export_csv(self, file_path: str | None = None) -> str | None:
        from zirvepardus.ui.erp_forms.erp_ux_helpers import export_table_to_csv

        return export_table_to_csv(self.table, "logo_cari_hesaplar", parent=self, file_path=file_path)

    def export_pdf(self, file_path: str | None = None) -> str | None:
        from zirvepardus.ui.erp_forms.erp_ux_helpers import export_table_to_pdf

        firma = self.repo.get_firma(self.firma_id) or {}
        kpis = [
            ("Cari Kartı", self._cari_kpi["kart_adedi"].text()),
            ("Toplam Borç", self._cari_kpi["borc_toplam"].text()),
            ("Toplam Alacak", self._cari_kpi["alacak_toplam"].text()),
            ("Net Bakiye", self._cari_kpi["net_bakiye"].text()),
        ]
        return export_table_to_pdf(
            self.table,
            "Cari Hesaplar Bakiye Listesi",
            default_name="logo_cari_hesaplar",
            firma_info=firma,
            profil="LOGO_TIGER",
            summary_text=self.lbl_ozet.text(),
            kpis=kpis,
            include_signature=True,
            parent=self,
            file_path=file_path,
        )

    def open_ekstre(self) -> None:
        c = self._selected_cari()
        if not c:
            return
        from zirvepardus.ui.erp_forms.foy_dialogs import ErpCariFoyDialog

        ErpCariFoyDialog(self.repo, self.firma_id, int(c["id"]), profil="LOGO_TIGER", parent=self).exec_()

    def _open_card(self, mode: str) -> None:
        c = None if mode == "NEW" else self._selected_cari()
        if mode != "NEW" and not c:
            return
        dlg = LogoCariKartForm(self.repo, self.firma_id, mode=mode, cari_data=c, parent=self)
        if dlg.exec_() == QtWidgets.QDialog.Accepted:
            self.refresh_all()
            self.veri_degisti.emit()

    def _open_kasa_tahsilat(self) -> None:
        dlg = LogoKasaFisiForm(self.repo, self.firma_id, parent=self, default_tur="TAHSILAT")
        if dlg.exec_() == QtWidgets.QDialog.Accepted:
            self.refresh_all()
            self.veri_degisti.emit()

    def _delete_selected(self) -> None:
        c = self._selected_cari()
        if not c:
            return
        try:
            self.repo.delete_cari(int(c["id"]))
            self.refresh_all()
            self.veri_degisti.emit()
        except Exception as exc:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Silinemedi", str(exc))

    def _update_cari_preview(self) -> None:
        c = self._selected_cari()
        if not c:
            self.lbl_c_unvan.setText("Cari seçiniz...")
            self.lbl_c_meta.setText("-")
            self.lbl_c_ilet.setText("-")
            self.lbl_c_bak.setText("Bakiye: 0,00 ₺")
            self.prg_c_risk.setValue(0)
            return
        self.lbl_c_unvan.setText(f"[{c.get('kod', '')}] {c.get('unvan', '')}")
        self.lbl_c_meta.setText(
            f"Tür: {c.get('cari_tipi', '-')}\n"
            f"VD / VKN: {c.get('vergi_dairesi') or '-'} / {c.get('vergi_no') or '-'}"
        )
        self.lbl_c_ilet.setText(
            f"Tel: {c.get('telefon') or '-'}\n"
            f"E-Posta: {c.get('eposta') or '-'}"
        )
        bak = float(c.get("bakiye") or 0.0)
        yon = c.get("bakiye_yonu") or ""
        self.lbl_c_bak.setText(
            f"Borç: {fmt_money(c.get('toplam_borc', 0.0))} ₺\n"
            f"Alacak: {fmt_money(c.get('toplam_alacak', 0.0))} ₺\n"
            f"Bakiye: {fmt_money(bak)} ₺ {yon}"
        )
        risk = float(c.get("risk_limiti") or 0.0)
        pct = min(100, int(round((bak / risk) * 100))) if risk > 0 and yon == "(B)" else 0
        self.prg_c_risk.setValue(pct)

    def refresh_all(self) -> None:
        rows = self.repo.list_cariler(self.firma_id, self.txt_ara.text().strip())
        tip_f = str(self.cmb_tip_filtre.currentData() or "") if hasattr(self, "cmb_tip_filtre") else ""
        bak_f = str(self.cmb_bakiye_filtre.currentData() or "") if hasattr(self, "cmb_bakiye_filtre") else ""
        if tip_f:
            rows = [c for c in rows if str(c.get("cari_tipi") or "").upper() == tip_f]
        if bak_f == "BORCLU":
            rows = [c for c in rows if c.get("bakiye_yonu") == "(B)" and float(c.get("bakiye") or 0.0) > 0.004]
        elif bak_f == "ALACAKLI":
            rows = [c for c in rows if c.get("bakiye_yonu") == "(A)" and float(c.get("bakiye") or 0.0) > 0.004]
        elif bak_f == "RISK_ASIMI":
            rows = [
                c
                for c in rows
                if float(c.get("risk_limiti") or 0.0) > 0
                and c.get("bakiye_yonu") == "(B)"
                and float(c.get("bakiye") or 0.0) > float(c.get("risk_limiti") or 0.0)
            ]
        self.table.setRowCount(len(rows))
        tot_b = tot_a = 0.0
        for i, c in enumerate(rows):
            b_val = float(c.get("toplam_borc", 0.0))
            a_val = float(c.get("toplam_alacak", 0.0))
            tot_b += b_val
            tot_a += a_val
            vals = [
                c["kod"],
                c["unvan"],
                c["cari_tipi"],
                c.get("vergi_no") or "",
                fmt_money(b_val),
                fmt_money(a_val),
                f"{fmt_money(c.get('bakiye', 0.0))} {c.get('bakiye_yonu', '')}",
            ]
            for j, v in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(str(v))
                if j == 0:
                    it.setData(QtCore.Qt.UserRole, c)
                if j >= 4:
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                self.table.setItem(i, j, it)
        net = round(tot_b - tot_a, 2)
        yon = "(B)" if net > 0.004 else ("(A)" if net < -0.004 else "")
        self._cari_kpi["kart_adedi"].setText(f"{len(rows)} Kart")
        self._cari_kpi["borc_toplam"].setText(f"{fmt_money(tot_b)} ₺")
        self._cari_kpi["alacak_toplam"].setText(f"{fmt_money(tot_a)} ₺")
        self._cari_kpi["net_bakiye"].setText(f"{fmt_money(abs(net))} ₺ {yon}".strip())
        self.lbl_ozet.setText(
            f"Cari Kartı: {len(rows)}  |  Toplam Borç: {fmt_money(tot_b)} ₺  |  "
            f"Toplam Alacak: {fmt_money(tot_a)} ₺  |  Net Bakiye: {self._cari_kpi['net_bakiye'].text()}"
        )
        self._update_cari_preview()


class LogoMalzemeBrowser(QtWidgets.QWidget):
    """Logo Tiger 3 Malzemeler Browser Ekranı."""

    veri_degisti = QtCore.pyqtSignal()

    def __init__(self, repo: Repository, firma_id: int, close_cb: Callable[[], None], parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.close_cb = close_cb

        vbox = QtWidgets.QVBoxLayout(self)
        vbox.setContentsMargins(8, 8, 8, 8)
        vbox.setSpacing(6)

        self.txt_ara = QtWidgets.QLineEdit()
        self.txt_ara.setPlaceholderText("Malzeme kodu / açıklaması ara...")
        self.txt_ara.setFixedWidth(240)
        self.txt_ara.textChanged.connect(self.refresh_all)
        vbox.addWidget(_logo_browser_banner("Malzemeler (Stok Kartları)", self.txt_ara))

        self.table = QtWidgets.QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(["Kod", "Açıklama", "Birim", "KDV %", "Alış Fiyatı", "Satış Fiyatı", "Fiili Stok"])
        self.table.setStyleSheet(_LOGO_TABLE_CSS)
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
        self.table.doubleClicked.connect(lambda: self._open_card("EDIT"))
        self.table.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self._on_context_menu)
        vbox.addWidget(self.table, 1)

        act = QtWidgets.QHBoxLayout()
        btn_new = _logo_btn("Ekle [Ins]", accent=True)
        btn_edit = _logo_btn("Değiştir [F2]")
        btn_insp = _logo_btn("İncele")
        btn_har = _logo_btn("Hareketler [F8]")
        btn_del = _logo_btn("Çıkar")
        btn_cls = _logo_btn("Kapat [Esc]")

        btn_new.clicked.connect(lambda: self._open_card("NEW"))
        btn_edit.clicked.connect(lambda: self._open_card("EDIT"))
        btn_insp.clicked.connect(lambda: self._open_card("INSPECT"))
        btn_har.clicked.connect(self.open_hareketler)
        btn_del.clicked.connect(self._delete_selected)
        btn_cls.clicked.connect(self.close_cb)

        for b in (btn_new, btn_edit, btn_insp, btn_har, btn_del):
            act.addWidget(b)
        act.addStretch(1)
        act.addWidget(btn_cls)
        vbox.addLayout(act)
        QtWidgets.QShortcut(QtGui.QKeySequence("F8"), self, self.open_hareketler)
        self.refresh_all()

    def open_hareketler(self) -> None:
        s = self._selected_stok()
        if not s:
            return
        from zirvepardus.ui.erp_forms.foy_dialogs import ErpStokFoyDialog

        ErpStokFoyDialog(self.repo, self.firma_id, int(s["id"]), profil="LOGO_TIGER", parent=self).exec_()

    def _on_context_menu(self, pos: QtCore.QPoint) -> None:
        m = QtWidgets.QMenu(self)
        m.addAction("Ekle [Ins]", lambda: self._open_card("NEW"))
        m.addAction("Değiştir [F2]", lambda: self._open_card("EDIT"))
        m.addAction("İncele", lambda: self._open_card("INSPECT"))
        m.addAction("Malzeme Hareketleri [F8]", self.open_hareketler)
        m.addSeparator()
        m.addAction("Yenile [F5]", self.refresh_all)
        m.addAction("Excel / CSV Dışa Aktar [Ctrl+E]", self.export_csv)
        m.addAction("Çıkar (Sil)", self._delete_selected)
        m.exec_(self.table.viewport().mapToGlobal(pos))

    def export_csv(self, file_path: str | None = None) -> str | None:
        from zirvepardus.ui.erp_forms.erp_ux_helpers import export_table_to_csv

        return export_table_to_csv(self.table, "logo_malzemeler", parent=self, file_path=file_path)

    def _selected_stok(self) -> dict[str, Any] | None:
        r = self.table.currentRow()
        if r < 0 or not self.table.item(r, 0):
            return None
        return self.table.item(r, 0).data(QtCore.Qt.UserRole)

    def _open_card(self, mode: str) -> None:
        s = None if mode == "NEW" else self._selected_stok()
        if mode != "NEW" and not s:
            return
        dlg = LogoMalzemeKartForm(self.repo, self.firma_id, mode=mode, stok_data=s, parent=self)
        if dlg.exec_() == QtWidgets.QDialog.Accepted:
            self.refresh_all()
            self.veri_degisti.emit()

    def _delete_selected(self) -> None:
        s = self._selected_stok()
        if not s:
            return
        try:
            self.repo.delete_stok(int(s["id"]))
            self.refresh_all()
            self.veri_degisti.emit()
        except Exception as exc:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Silinemedi", str(exc))

    def refresh_all(self) -> None:
        rows = self.repo.list_stoklar(self.firma_id, self.txt_ara.text().strip())
        self.table.setRowCount(len(rows))
        for i, s in enumerate(rows):
            vals = [
                s["kod"],
                s["ad"],
                s.get("birim") or "Adet",
                f"% {float(s.get('kdv_orani', 20)):.0f}",
                fmt_money(s.get("alis_fiyati", 0.0)),
                fmt_money(s.get("satis_fiyati", 0.0)),
                f"{float(s.get('mevcut_miktar', 0.0)):,.2f}",
            ]
            for j, v in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(str(v))
                if j == 0:
                    it.setData(QtCore.Qt.UserRole, s)
                if j >= 3:
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                self.table.setItem(i, j, it)


class LogoKasaBrowser(QtWidgets.QWidget):
    """Logo Tiger 3 Kasa İşlemleri Browser Ekranı."""

    veri_degisti = QtCore.pyqtSignal()

    def __init__(self, repo: Repository, firma_id: int, close_cb: Callable[[], None], parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.close_cb = close_cb

        vbox = QtWidgets.QVBoxLayout(self)
        vbox.setContentsMargins(8, 8, 8, 8)
        vbox.setSpacing(6)

        flt_w = QtWidgets.QWidget()
        flt_l = QtWidgets.QHBoxLayout(flt_w)
        flt_l.setContentsMargins(0, 0, 0, 0)
        flt_l.setSpacing(6)
        self.txt_ara = QtWidgets.QLineEdit()
        self.txt_ara.setPlaceholderText("Fiş no, kasa adı, tür veya açıklama ara...")
        self.txt_ara.setClearButtonEnabled(True)
        self.txt_ara.setFixedWidth(220)
        self.txt_ara.textChanged.connect(self.refresh_all)
        self.cmb_kasa_filtre = QtWidgets.QComboBox()
        self.cmb_kasa_filtre.addItem("Tüm Kasalar", "")
        for k in self.repo.list_kasalar(self.firma_id):
            self.cmb_kasa_filtre.addItem(f"[{k['kod']}] {k['ad']}", k["kod"])
        self.cmb_kasa_filtre.currentIndexChanged.connect(self.refresh_all)
        self.cmb_yon_filtre = QtWidgets.QComboBox()
        for y_lbl, y_val in [("Tüm İşlemler", ""), ("Tahsilat (+)", "TAHSILAT"), ("Tediye (-)", "TEDIYE")]:
            self.cmb_yon_filtre.addItem(y_lbl, y_val)
        self.cmb_yon_filtre.currentIndexChanged.connect(self.refresh_all)
        flt_l.addWidget(self.txt_ara)
        flt_l.addWidget(self.cmb_kasa_filtre)
        flt_l.addWidget(self.cmb_yon_filtre)
        vbox.addWidget(_logo_browser_banner("Kasa İşlemleri (Tahsilat / Ödeme Fişleri)", flt_w))

        from zirvepardus.ui.erp_forms.irsaliye_cek_modules import _erp_kpi_strip

        kpi_row, self._kasa_kpi = _erp_kpi_strip(
            [
                ("islem_adedi", "KASA İŞLEM ADEDİ", "#1B365D"),
                ("giris_toplam", "TOPLAM TAHSİLAT (+)", "#0F766E"),
                ("cikis_toplam", "TOPLAM TEDİYE (-)", "#B91C1C"),
                ("net_bakiye", "NET KASA BAKİYESİ", "#1D4ED8"),
            ]
        )
        vbox.addLayout(kpi_row)

        self.table = QtWidgets.QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(["Tarih", "Fiş No", "Kasa", "Tür", "Cari / Açıklama", "Tahsilat (+)", "Ödeme (-)"])
        self.table.setStyleSheet(_LOGO_TABLE_CSS)
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(4, QtWidgets.QHeaderView.Stretch)
        self.table.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self._on_context_menu)
        vbox.addWidget(self.table, 1)

        self.lbl_ozet = QtWidgets.QLabel("Kasa özetleri yükleniyor...")
        self.lbl_ozet.setStyleSheet(
            "background: #EEF2F6; border: 1px solid #CBD5E1; border-left: 4px solid #E65100; "
            "padding: 6px 12px; font-weight: bold; font-size: 11px; color: #1B365D;"
        )
        vbox.addWidget(self.lbl_ozet)

        act = QtWidgets.QHBoxLayout()
        btn_tah = _logo_btn("Yeni Tahsilat Fişi (+)", accent=True)
        btn_ted = _logo_btn("Yeni Ödeme Fişi (-)")
        btn_pdf = _logo_btn("PDF / Yazdır [Ctrl+P]")
        btn_csv = _logo_btn("Excel / CSV [Ctrl+E]")
        btn_del = _logo_btn("Fişi Çıkar")
        btn_f9 = _logo_btn("F9 • İşlemler ▾")
        f9_menu = QtWidgets.QMenu(btn_f9)
        f9_menu.addAction("Yeni Tahsilat Fişi (+)", lambda: self._open_fis("TAHSILAT"))
        f9_menu.addAction("Yeni Ödeme Fişi (-)", lambda: self._open_fis("TEDIYE"))
        f9_menu.addSeparator()
        f9_menu.addAction("Yenile [F5]", self.refresh_all)
        f9_menu.addAction("PDF / Yazdır [Ctrl+P]", self.export_pdf)
        f9_menu.addAction("Excel / CSV [Ctrl+E]", self.export_csv)
        btn_f9.setMenu(f9_menu)
        btn_cls = _logo_btn("Kapat [Esc]")

        btn_tah.clicked.connect(lambda: self._open_fis("TAHSILAT"))
        btn_ted.clicked.connect(lambda: self._open_fis("TEDIYE"))
        btn_pdf.clicked.connect(lambda: self.export_pdf())
        btn_csv.clicked.connect(lambda: self.export_csv())
        btn_del.clicked.connect(self._delete_selected)
        btn_cls.clicked.connect(self.close_cb)

        for b in (btn_tah, btn_ted, btn_pdf, btn_csv, btn_del, btn_f9):
            act.addWidget(b)
        act.addStretch(1)
        act.addWidget(btn_cls)
        vbox.addLayout(act)
        QtWidgets.QShortcut(QtGui.QKeySequence("Ctrl+P"), self, self.export_pdf)
        QtWidgets.QShortcut(QtGui.QKeySequence("Ctrl+E"), self, self.export_csv)
        QtWidgets.QShortcut(QtGui.QKeySequence("F5"), self, self.refresh_all)
        self.refresh_all()

    def export_csv(self, file_path: str | None = None) -> str | None:
        from zirvepardus.ui.erp_forms.erp_ux_helpers import export_table_to_csv

        return export_table_to_csv(self.table, "logo_kasa_islemleri", parent=self, file_path=file_path)

    def export_pdf(self, file_path: str | None = None) -> str | None:
        from zirvepardus.ui.erp_forms.erp_ux_helpers import export_table_to_pdf

        firma = self.repo.get_firma(self.firma_id) or {}
        kpis = [
            ("Kasa İşlem Adedi", self._kasa_kpi["islem_adedi"].text()),
            ("Toplam Tahsilat (+)", self._kasa_kpi["giris_toplam"].text()),
            ("Toplam Tediye (-)", self._kasa_kpi["cikis_toplam"].text()),
            ("Net Kasa Bakiyesi", self._kasa_kpi["net_bakiye"].text()),
        ]
        return export_table_to_pdf(
            self.table,
            "Kasa İşlemleri (Tahsilat / Tediye Fişleri)",
            default_name="logo_kasa_islemleri",
            firma_info=firma,
            profil="LOGO_TIGER",
            summary_text=self.lbl_ozet.text(),
            kpis=kpis,
            include_signature=True,
            parent=self,
            file_path=file_path,
        )

    def _on_context_menu(self, pos: QtCore.QPoint) -> None:
        m = QtWidgets.QMenu(self)
        m.addAction("Yeni Tahsilat Fişi (+)", lambda: self._open_fis("TAHSILAT"))
        m.addAction("Yeni Ödeme Fişi (-)", lambda: self._open_fis("TEDIYE"))
        m.addSeparator()
        m.addAction("Yenile [F5]", self.refresh_all)
        m.addAction("PDF / Yazdır [Ctrl+P]", self.export_pdf)
        m.addAction("Excel / CSV Dışa Aktar [Ctrl+E]", self.export_csv)
        m.addAction("Fişi Çıkar", self._delete_selected)
        m.exec_(self.table.viewport().mapToGlobal(pos))

    def _open_fis(self, tur: str) -> None:
        dlg = LogoKasaFisiForm(self.repo, self.firma_id, parent=self, default_tur=tur)
        if dlg.exec_() == QtWidgets.QDialog.Accepted:
            self.refresh_all()
            self.veri_degisti.emit()

    def _delete_selected(self) -> None:
        r = self.table.currentRow()
        if r < 0 or not self.table.item(r, 0):
            return
        hid = self.table.item(r, 0).data(QtCore.Qt.UserRole)
        if hid:
            self.repo.delete_kasa_hareketi(int(hid))
            self.refresh_all()
            self.veri_degisti.emit()

    def refresh_all(self) -> None:
        q = self.txt_ara.text().strip().lower() if hasattr(self, "txt_ara") else ""
        k_filtre = str(self.cmb_kasa_filtre.currentData() or "") if hasattr(self, "cmb_kasa_filtre") else ""
        y_filtre = str(self.cmb_yon_filtre.currentData() or "") if hasattr(self, "cmb_yon_filtre") else ""
        rows = self.repo.list_kasa_hareketleri(self.firma_id)
        if k_filtre:
            rows = [h for h in rows if str(h.get("kasa_kod") or "") == k_filtre]
        if y_filtre == "TAHSILAT":
            rows = [h for h in rows if float(h.get("giris", 0.0)) > 0]
        elif y_filtre == "TEDIYE":
            rows = [h for h in rows if float(h.get("cikis", 0.0)) > 0]
        if q:
            rows = [
                h
                for h in rows
                if q in (h.get("makbuz_no") or "").lower()
                or q in (h.get("kasa_ad") or h.get("kasa_kod") or "").lower()
                or q in (h.get("islem_yonu") or "").lower()
                or q in (h.get("aciklama") or "").lower()
                or q in (h.get("tarih") or "").lower()
            ]
        self.table.setRowCount(len(rows))
        tot_in = tot_out = 0.0
        for i, h in enumerate(rows):
            giris_v = float(h.get("giris", 0.0))
            cikis_v = float(h.get("cikis", 0.0))
            tot_in += giris_v
            tot_out += cikis_v
            vals = [
                h.get("tarih") or "",
                h.get("makbuz_no") or "",
                h.get("kasa_ad") or h.get("kasa_kod") or "",
                h.get("islem_yonu") or "",
                h.get("aciklama") or "",
                fmt_money(giris_v),
                fmt_money(cikis_v),
            ]
            for j, v in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(str(v))
                if j == 0:
                    it.setData(QtCore.Qt.UserRole, int(h["id"]))
                if j >= 5:
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                self.table.setItem(i, j, it)
        net = round(tot_in - tot_out, 2)
        self._kasa_kpi["islem_adedi"].setText(f"{len(rows)} Fiş")
        self._kasa_kpi["giris_toplam"].setText(f"{fmt_money(tot_in)} ₺")
        self._kasa_kpi["cikis_toplam"].setText(f"{fmt_money(tot_out)} ₺")
        self._kasa_kpi["net_bakiye"].setText(f"{fmt_money(net)} ₺")
        self.lbl_ozet.setText(
            f"Kasa İşlemi: {len(rows)}  |  Toplam Tahsilat (+): {fmt_money(tot_in)} ₺  |  "
            f"Toplam Tediye (-): {fmt_money(tot_out)} ₺  |  Net Kasa Bakiyesi: {fmt_money(net)} ₺"
        )


class LogoBankaBrowser(QtWidgets.QWidget):
    """Logo Tiger 3 Banka İşlemleri Browser Ekranı."""

    veri_degisti = QtCore.pyqtSignal()

    def __init__(self, repo: Repository, firma_id: int, close_cb: Callable[[], None], parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.close_cb = close_cb

        vbox = QtWidgets.QVBoxLayout(self)
        vbox.setContentsMargins(8, 8, 8, 8)
        vbox.setSpacing(6)

        flt_w = QtWidgets.QWidget()
        flt_l = QtWidgets.QHBoxLayout(flt_w)
        flt_l.setContentsMargins(0, 0, 0, 0)
        flt_l.setSpacing(6)
        self.txt_ara = QtWidgets.QLineEdit()
        self.txt_ara.setPlaceholderText("Dekont no, banka adı, tür veya açıklama ara...")
        self.txt_ara.setClearButtonEnabled(True)
        self.txt_ara.setFixedWidth(220)
        self.txt_ara.textChanged.connect(self.refresh_all)
        self.cmb_banka_filtre = QtWidgets.QComboBox()
        self.cmb_banka_filtre.addItem("Tüm Bankalar", "")
        for bk in self.repo.list_bankalar(self.firma_id):
            self.cmb_banka_filtre.addItem(f"[{bk['kod']}] {bk['banka_adi']}", bk["kod"])
        self.cmb_banka_filtre.currentIndexChanged.connect(self.refresh_all)
        self.cmb_yon_filtre = QtWidgets.QComboBox()
        for y_lbl, y_val in [("Tüm İşlemler", ""), ("Gelen (+)", "GIRIS"), ("Giden (-)", "CIKIS")]:
            self.cmb_yon_filtre.addItem(y_lbl, y_val)
        self.cmb_yon_filtre.currentIndexChanged.connect(self.refresh_all)
        flt_l.addWidget(self.txt_ara)
        flt_l.addWidget(self.cmb_banka_filtre)
        flt_l.addWidget(self.cmb_yon_filtre)
        vbox.addWidget(_logo_browser_banner("Banka Fişleri (Gelen / Gönderilen Havale-EFT)", flt_w))

        from zirvepardus.ui.erp_forms.irsaliye_cek_modules import _erp_kpi_strip

        kpi_row, self._banka_kpi = _erp_kpi_strip(
            [
                ("islem_adedi", "BANKA İŞLEM ADEDİ", "#1B365D"),
                ("giris_toplam", "TOPLAM GELEN (+)", "#0F766E"),
                ("cikis_toplam", "TOPLAM GİDEN (-)", "#B91C1C"),
                ("net_bakiye", "NET BANKA BAKİYESİ", "#1D4ED8"),
            ]
        )
        vbox.addLayout(kpi_row)

        self.table = QtWidgets.QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(["Tarih", "Dekont No", "Banka", "İşlem Türü", "Açıklama", "Yatan (+)", "Çekilen (-)"])
        self.table.setStyleSheet(_LOGO_TABLE_CSS)
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(4, QtWidgets.QHeaderView.Stretch)
        self.table.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self._on_context_menu)
        vbox.addWidget(self.table, 1)

        self.lbl_ozet = QtWidgets.QLabel("Banka özetleri yükleniyor...")
        self.lbl_ozet.setStyleSheet(
            "background: #EEF2F6; border: 1px solid #CBD5E1; border-left: 4px solid #E65100; "
            "padding: 6px 12px; font-weight: bold; font-size: 11px; color: #1B365D;"
        )
        vbox.addWidget(self.lbl_ozet)

        act = QtWidgets.QHBoxLayout()
        btn_in = _logo_btn("Gelen Havale/EFT (+)", accent=True)
        btn_out = _logo_btn("Gönderilen Havale/EFT (-)")
        btn_pdf = _logo_btn("PDF / Yazdır [Ctrl+P]")
        btn_csv = _logo_btn("Excel / CSV [Ctrl+E]")
        btn_del = _logo_btn("Dekontu Çıkar")
        btn_f9 = _logo_btn("F9 • İşlemler ▾")
        f9_menu = QtWidgets.QMenu(btn_f9)
        f9_menu.addAction("Gelen Havale/EFT (+)", lambda: self._open_fis("GIRIS"))
        f9_menu.addAction("Gönderilen Havale/EFT (-)", lambda: self._open_fis("CIKIS"))
        f9_menu.addSeparator()
        f9_menu.addAction("Yenile [F5]", self.refresh_all)
        f9_menu.addAction("PDF / Yazdır [Ctrl+P]", self.export_pdf)
        f9_menu.addAction("Excel / CSV [Ctrl+E]", self.export_csv)
        btn_f9.setMenu(f9_menu)
        btn_cls = _logo_btn("Kapat [Esc]")

        btn_in.clicked.connect(lambda: self._open_fis("GIRIS"))
        btn_out.clicked.connect(lambda: self._open_fis("CIKIS"))
        btn_pdf.clicked.connect(lambda: self.export_pdf())
        btn_csv.clicked.connect(lambda: self.export_csv())
        btn_del.clicked.connect(self._delete_selected)
        btn_cls.clicked.connect(self.close_cb)

        for b in (btn_in, btn_out, btn_pdf, btn_csv, btn_del, btn_f9):
            act.addWidget(b)
        act.addStretch(1)
        act.addWidget(btn_cls)
        vbox.addLayout(act)
        QtWidgets.QShortcut(QtGui.QKeySequence("Ctrl+P"), self, self.export_pdf)
        QtWidgets.QShortcut(QtGui.QKeySequence("Ctrl+E"), self, self.export_csv)
        QtWidgets.QShortcut(QtGui.QKeySequence("F5"), self, self.refresh_all)
        self.refresh_all()

    def export_csv(self, file_path: str | None = None) -> str | None:
        from zirvepardus.ui.erp_forms.erp_ux_helpers import export_table_to_csv

        return export_table_to_csv(self.table, "logo_banka_fisleri", parent=self, file_path=file_path)

    def export_pdf(self, file_path: str | None = None) -> str | None:
        from zirvepardus.ui.erp_forms.erp_ux_helpers import export_table_to_pdf

        firma = self.repo.get_firma(self.firma_id) or {}
        kpis = [
            ("Banka İşlem Adedi", self._banka_kpi["islem_adedi"].text()),
            ("Toplam Gelen (+)", self._banka_kpi["giris_toplam"].text()),
            ("Toplam Giden (-)", self._banka_kpi["cikis_toplam"].text()),
            ("Net Banka Bakiyesi", self._banka_kpi["net_bakiye"].text()),
        ]
        return export_table_to_pdf(
            self.table,
            "Banka Fişleri (Gelen / Gönderilen Havale-EFT)",
            default_name="logo_banka_fisleri",
            firma_info=firma,
            profil="LOGO_TIGER",
            summary_text=self.lbl_ozet.text(),
            kpis=kpis,
            include_signature=True,
            parent=self,
            file_path=file_path,
        )

    def _on_context_menu(self, pos: QtCore.QPoint) -> None:
        m = QtWidgets.QMenu(self)
        m.addAction("Gelen Havale/EFT (+)", lambda: self._open_fis("GIRIS"))
        m.addAction("Gönderilen Havale/EFT (-)", lambda: self._open_fis("CIKIS"))
        m.addSeparator()
        m.addAction("Yenile [F5]", self.refresh_all)
        m.addAction("PDF / Yazdır [Ctrl+P]", self.export_pdf)
        m.addAction("Excel / CSV Dışa Aktar [Ctrl+E]", self.export_csv)
        m.addAction("Dekontu Çıkar", self._delete_selected)
        m.exec_(self.table.viewport().mapToGlobal(pos))

    def _open_fis(self, tur: str) -> None:
        dlg = LogoBankaFisiForm(self.repo, self.firma_id, parent=self, default_tur=tur)
        if dlg.exec_() == QtWidgets.QDialog.Accepted:
            self.refresh_all()
            self.veri_degisti.emit()

    def _delete_selected(self) -> None:
        r = self.table.currentRow()
        if r < 0 or not self.table.item(r, 0):
            return
        hid = self.table.item(r, 0).data(QtCore.Qt.UserRole)
        if hid:
            self.repo.delete_banka_hareketi(int(hid))
            self.refresh_all()
            self.veri_degisti.emit()

    def refresh_all(self) -> None:
        q = self.txt_ara.text().strip().lower() if hasattr(self, "txt_ara") else ""
        b_filtre = str(self.cmb_banka_filtre.currentData() or "") if hasattr(self, "cmb_banka_filtre") else ""
        y_filtre = str(self.cmb_yon_filtre.currentData() or "") if hasattr(self, "cmb_yon_filtre") else ""
        rows = self.repo.list_banka_hareketleri(self.firma_id)
        if b_filtre:
            rows = [h for h in rows if str(h.get("banka_kod") or "") == b_filtre]
        if y_filtre == "GIRIS":
            rows = [h for h in rows if float(h.get("giris", 0.0)) > 0]
        elif y_filtre == "CIKIS":
            rows = [h for h in rows if float(h.get("cikis", 0.0)) > 0]
        if q:
            rows = [
                h
                for h in rows
                if q in (h.get("dekont_no") or "").lower()
                or q in (h.get("banka_adi") or "").lower()
                or q in (h.get("islem_turu") or "").lower()
                or q in (h.get("aciklama") or "").lower()
                or q in (h.get("tarih") or "").lower()
            ]
        self.table.setRowCount(len(rows))
        tot_in = tot_out = 0.0
        for i, h in enumerate(rows):
            giris_v = float(h.get("giris", 0.0))
            cikis_v = float(h.get("cikis", 0.0))
            tot_in += giris_v
            tot_out += cikis_v
            vals = [
                h.get("tarih") or "",
                h.get("dekont_no") or "",
                h.get("banka_adi") or "",
                h.get("islem_turu") or "",
                h.get("aciklama") or "",
                fmt_money(giris_v),
                fmt_money(cikis_v),
            ]
            for j, v in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(str(v))
                if j == 0:
                    it.setData(QtCore.Qt.UserRole, int(h["id"]))
                if j >= 5:
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                self.table.setItem(i, j, it)
        net = round(tot_in - tot_out, 2)
        self._banka_kpi["islem_adedi"].setText(f"{len(rows)} Dekont")
        self._banka_kpi["giris_toplam"].setText(f"{fmt_money(tot_in)} ₺")
        self._banka_kpi["cikis_toplam"].setText(f"{fmt_money(tot_out)} ₺")
        self._banka_kpi["net_bakiye"].setText(f"{fmt_money(net)} ₺")
        self.lbl_ozet.setText(
            f"Banka Dekontu: {len(rows)}  |  Toplam Gelen (+): {fmt_money(tot_in)} ₺  |  "
            f"Toplam Giden (-): {fmt_money(tot_out)} ₺  |  Net Banka Bakiyesi: {fmt_money(net)} ₺"
        )


# ---------------------------------------------------------------------------
# 3. LOGO TIGER 3 BAĞIMSIZ ANA PENCERE
# ---------------------------------------------------------------------------
class LogoTigerMainWindow(QtWidgets.QMainWindow):
    """Logo Tiger 3 Enterprise Bağımsız Ana Masaüstü Penceresi."""

    def __init__(self, repo: Repository, firma_id: int, kullanici_adi: str = "SERVER") -> None:
        super().__init__()
        self.repo = repo
        self.firma_id = firma_id
        self.kullanici_adi = kullanici_adi
        self.arayuz_profili = "LOGO_TIGER"
        self._open_tabs: dict[str, QtWidgets.QWidget] = {}

        self.resize(1280, 780)
        self._build_ui()
        self._refresh_header()

    def _build_ui(self) -> None:
        from zirvepardus.ui.erp_forms.erp_ux_helpers import ErpFunctionKeyBar

        self._build_menu_bar()
        central = QtWidgets.QWidget()
        self.setCentralWidget(central)
        root = QtWidgets.QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Üst Logo Tiger 3 Araç Şeridi
        top = QtWidgets.QFrame()
        top.setStyleSheet(
            "QFrame { background: #1B365D; border-bottom: 3px solid #E65100; } "
            "QLabel { background: transparent; border: none; color: #FFFFFF; }"
        )
        tl = QtWidgets.QHBoxLayout(top)
        tl.setContentsMargins(12, 7, 12, 7)
        tl.setSpacing(8)

        lbl_logo = QtWidgets.QLabel("LOGO TIGER 3")
        lbl_logo.setStyleSheet(
            "background: #E65100; color: #FFFFFF; font-weight: bold; font-size: 11px; padding: 4px 10px; border-radius: 3px;"
        )
        tl.addWidget(lbl_logo)

        self.lbl_firma_info = QtWidgets.QLabel("")
        self.lbl_firma_info.setStyleSheet("font-weight: bold; font-size: 11.5px; color: #E2E8F0;")
        tl.addWidget(self.lbl_firma_info)
        tl.addStretch(1)

        for label, key in [
            ("Cari Hesaplar", "cari"),
            ("Malzemeler", "stok"),
            ("Faturalar", "fatura"),
            ("Kasa", "kasa"),
            ("Banka", "banka"),
            ("Muhasebe Fişleri", "genel_muhasebe"),
        ]:
            b = QtWidgets.QPushButton(label)
            b.setCursor(QtCore.Qt.PointingHandCursor)
            b.setStyleSheet(
                "QPushButton { background: #264878; color: #FFFFFF; border: 1px solid #3D6399; "
                "border-radius: 3px; padding: 4px 10px; font-weight: bold; font-size: 10.5px; }"
                "QPushButton:hover { background: #E65100; border-color: #FF8F00; }"
            )
            b.clicked.connect(lambda _c=False, k=key: self.open_module(k))
            tl.addWidget(b)

        btn_sw = QtWidgets.QPushButton("Firma Değiştir")
        btn_sw.setCursor(QtCore.Qt.PointingHandCursor)
        btn_sw.setStyleSheet(
            "QPushButton { background: #FFFFFF; color: #1B365D; border-radius: 3px; padding: 4px 10px; font-weight: bold; font-size: 10.5px; }"
        )
        btn_sw.clicked.connect(self._switch_firma)
        tl.addWidget(btn_sw)

        btn_to_zirve = QtWidgets.QPushButton("Zirve Finansman")
        btn_to_zirve.setCursor(QtCore.Qt.PointingHandCursor)
        btn_to_zirve.setToolTip("Zirve Finansman ana penceresine geç")
        btn_to_zirve.setStyleSheet(
            "QPushButton { background: #0F766E; color: #FFFFFF; border-radius: 3px; padding: 4px 9px; font-weight: bold; font-size: 10.5px; }"
            "QPushButton:hover { background: #115E59; }"
        )
        btn_to_zirve.clicked.connect(lambda: self._switch_standalone_app("KLASIK"))
        tl.addWidget(btn_to_zirve)

        btn_to_mikro = QtWidgets.QPushButton("Mikro v17")
        btn_to_mikro.setCursor(QtCore.Qt.PointingHandCursor)
        btn_to_mikro.setToolTip("Mikro Jump/Fly v17 bağımsız uygulamasına geç")
        btn_to_mikro.setStyleSheet(
            "QPushButton { background: #00838F; color: #FFFFFF; border-radius: 3px; padding: 4px 9px; font-weight: bold; font-size: 10.5px; }"
            "QPushButton:hover { background: #006064; }"
        )
        btn_to_mikro.clicked.connect(lambda: self._switch_standalone_app("MIKRO"))
        tl.addWidget(btn_to_mikro)

        btn_login = QtWidgets.QPushButton("Giriş Ekranı")
        btn_login.setCursor(QtCore.Qt.PointingHandCursor)
        btn_login.setToolTip("Ortak sekmeli firma ve ERP giriş ekranını aç")
        btn_login.setStyleSheet(
            "QPushButton { background: #334155; color: #FFFFFF; border-radius: 3px; padding: 4px 9px; font-weight: bold; font-size: 10.5px; }"
            "QPushButton:hover { background: #475569; }"
        )
        btn_login.clicked.connect(self._open_shared_login_dialog)
        tl.addWidget(btn_login)
        root.addWidget(top)

        # Ana Gövde: Sol Logo Ağacı + Sağ Sekmeli Çalışma Alanı
        splitter = QtWidgets.QSplitter(QtCore.Qt.Horizontal)

        nav_panel = QtWidgets.QFrame()
        nav_panel.setFixedWidth(250)
        nav_panel.setStyleSheet("QFrame { background: #F1F5F9; border-right: 1px solid #CBD5E1; }")
        nv = QtWidgets.QVBoxLayout(nav_panel)
        nv.setContentsMargins(6, 8, 6, 8)
        nv.setSpacing(6)

        lbl_tree_hdr = QtWidgets.QLabel("LOGO TIGER 3 MENÜ AĞACI")
        lbl_tree_hdr.setStyleSheet("font-weight: bold; font-size: 11px; color: #1B365D; padding: 4px;")
        nv.addWidget(lbl_tree_hdr)

        self.logo_tree = QtWidgets.QTreeWidget()
        self.logo_tree.setHeaderHidden(True)
        self.logo_tree.setStyleSheet(
            "QTreeWidget { background: #FFFFFF; border: 1px solid #CBD5E1; font-size: 11px; color: #1E293B; }"
            "QTreeWidget::item { padding: 4px; }"
            "QTreeWidget::item:selected { background: #1B365D; color: #FFFFFF; }"
        )
        tree_spec = [
            ("Ana Kayıtlar", [("Cari Hesaplar", "cari"), ("Malzemeler (Stok)", "stok"), ("Toplu Excel/CSV Aktarım", "veri_aktarim"), ("Firma Bilgileri", "firma_bilgileri")]),
            ("Satınalma & Satış", [("Faturalar (Alış / Satış)", "fatura"), ("İrsaliyeler & Siparişler", "irsaliye"), ("Üretim / BOM & Proje", "uretim_proje"), ("Hızlı Satış (POS)", "hizli_satis")]),
            ("Finans", [("Kasa İşlemleri", "kasa"), ("Banka Fişleri", "banka"), ("Çek ve Senet Bordroları", "cek_senet"), ("Yaşlandırma, Mutabakat & Kur", "finans_analiz")]),
            ("Muhasebe", [("Muhasebe Fişleri (Yevmiye)", "genel_muhasebe"), ("Mizan & Mali Tablolar", "mizan_mali"), ("İşletme Defteri", "isletme_defteri"), ("Sabit Kıymet (Demirbaş)", "demirbas"), ("Dönem Sonu 7/A & Kapanış", "donem_sonu")]),
            ("İnsan Kaynakları", [("Sicil & Ücret Bordrosu", "personel_bordro")]),
            ("e-Devlet & Raporlar", [("e-Fatura / e-Arşiv GİB", "gib_ebelge"), ("Beyannameler", "beyannameler"), ("Mali Takvim (SMMM)", "mali_takvim"), ("Yönetici Raporları", "genel_raporlar")]),
        ]
        for grp_name, items in tree_spec:
            parent_item = QtWidgets.QTreeWidgetItem([grp_name])
            parent_item.setFont(0, QtGui.QFont("DejaVu Sans", 9, QtGui.QFont.Bold))
            for lbl, key in items:
                child = QtWidgets.QTreeWidgetItem([lbl])
                child.setData(0, QtCore.Qt.UserRole, key)
                parent_item.addChild(child)
            self.logo_tree.addTopLevelItem(parent_item)
            parent_item.setExpanded(True)
        self.logo_tree.itemDoubleClicked.connect(self._on_tree_clicked)
        self.logo_tree.itemActivated.connect(self._on_tree_clicked)
        nv.addWidget(self.logo_tree, 1)
        splitter.addWidget(nav_panel)

        self.workspace_tabs = QtWidgets.QTabWidget()
        self.workspace_tabs.setUsesScrollButtons(False)
        self.workspace_tabs.setTabsClosable(True)
        self.workspace_tabs.tabCloseRequested.connect(self._close_tab_by_index)
        self.workspace_tabs.setStyleSheet(
            "QTabBar::tab { background: #E2E8F0; color: #1E293B; min-width: 165px; padding: 8px 18px; font-weight: bold; font-size: 11px; }"
            "QTabBar::tab:selected { background: #FFFFFF; color: #1B365D; border-top: 3px solid #E65100; }"
        )

        self.dashboard_page = self._build_logo_dashboard()
        self.workspace_tabs.addTab(self.dashboard_page, "Tiger 3 Masaüstü")
        # Ana masaüstü sekmesi kapatılamaz
        self.workspace_tabs.tabBar().setTabButton(0, QtWidgets.QTabBar.RightSide, None)
        splitter.addWidget(self.workspace_tabs)
        splitter.setStretchFactor(1, 1)
        root.addWidget(splitter, 1)

        from zirvepardus.ui.erp_forms.erp_ux_helpers import ErpFunctionKeyBar

        self.fkey_bar = ErpFunctionKeyBar(
            "LOGO_TIGER",
            [
                ("Ins", "Ekle", lambda: self._dispatch_active("NEW")),
                ("F2", "Değiştir", lambda: self._dispatch_active("EDIT")),
                ("F3", "Bul", lambda: self._dispatch_active("FIND")),
                ("F4", "İncele", lambda: self._dispatch_active("INSPECT")),
                ("F5", "Yenile", lambda: self._dispatch_active("REFRESH")),
                ("F8", "Ekstre/Föy", lambda: self._dispatch_active("FOY")),
                ("F9", "İşlemler", lambda: self._dispatch_active("CONTEXT")),
                ("Del", "Çıkar", lambda: self._dispatch_active("DELETE")),
                ("Ctrl+E", "Excel/CSV", self._export_active_table),
                ("Ctrl+P", "Yazdır/PDF", self._print_active_table),
                ("Esc", "Kapat", self._close_active_tab),
            ],
            parent=self,
        )
        root.addWidget(self.fkey_bar)
        QtWidgets.QShortcut(QtGui.QKeySequence("Insert"), self, lambda: self._dispatch_active("NEW"))
        QtWidgets.QShortcut(QtGui.QKeySequence("F1"), self, self._open_kisayol_rehberi)
        QtWidgets.QShortcut(QtGui.QKeySequence("F2"), self, lambda: self._dispatch_active("EDIT"))
        QtWidgets.QShortcut(QtGui.QKeySequence("F3"), self, lambda: self._dispatch_active("FIND"))
        QtWidgets.QShortcut(QtGui.QKeySequence("Ctrl+F"), self, lambda: self._dispatch_active("FIND"))
        QtWidgets.QShortcut(QtGui.QKeySequence("F4"), self, lambda: self._dispatch_active("INSPECT"))
        QtWidgets.QShortcut(QtGui.QKeySequence("F5"), self, lambda: self._dispatch_active("REFRESH"))
        QtWidgets.QShortcut(QtGui.QKeySequence("F8"), self, lambda: self._dispatch_active("FOY"))
        QtWidgets.QShortcut(QtGui.QKeySequence("F9"), self, lambda: self._dispatch_active("CONTEXT"))
        QtWidgets.QShortcut(QtGui.QKeySequence("Delete"), self, lambda: self._dispatch_active("DELETE"))
        QtWidgets.QShortcut(QtGui.QKeySequence("Ctrl+E"), self, self._export_active_table)
        QtWidgets.QShortcut(QtGui.QKeySequence("Ctrl+P"), self, self._print_active_table)
        QtWidgets.QShortcut(QtGui.QKeySequence("Escape"), self, self._close_active_tab)

    def _build_menu_bar(self) -> None:
        mb = self.menuBar()
        mb.setStyleSheet(
            "QMenuBar { background: #F1F5F9; color: #1B365D; font-weight: bold; font-size: 11px; "
            "border-bottom: 1px solid #CBD5E1; padding: 2px 6px; } "
            "QMenuBar::item:selected { background: #1B365D; color: #FFFFFF; }"
        )
        m_dosya = mb.addMenu("Dosya")
        m_dosya.addAction("Yeni Firma / Şirket Oluştur...", self._create_new_firma)
        m_dosya.addAction("Firma / Dönem Değiştir", self._switch_firma)
        m_dosya.addAction("Firma Bilgileri", lambda: self.open_module("firma_bilgileri"))
        m_dosya.addSeparator()
        m_dosya.addAction("Excel / CSV Dışa Aktar [Ctrl+E]", self._export_active_table)
        m_dosya.addAction("PDF / Baskı Önizleme [Ctrl+P]", self._print_active_table)
        m_dosya.addAction("Çıkış", self.close)

        m_ana = mb.addMenu("Ana Kayıtlar")
        m_ana.addAction("Cari Hesaplar", lambda: self.open_module("cari"))
        m_ana.addAction("Malzemeler (Stok Kartları)", lambda: self.open_module("stok"))
        m_ana.addAction("Toplu Excel/CSV Veri Aktarım & Açılış", lambda: self.open_module("veri_aktarim"))

        m_tic = mb.addMenu("Satınalma ve Satış")
        m_tic.addAction("Faturalar", lambda: self.open_module("fatura"))
        m_tic.addAction("İrsaliyeler & Siparişler", lambda: self.open_module("irsaliye"))
        m_tic.addAction("Üretim / Reçete (BOM) & Proje Kârlılığı", lambda: self.open_module("uretim_proje"))
        m_tic.addAction("Hızlı Satış (POS)", lambda: self.open_module("hizli_satis"))

        m_fin = mb.addMenu("Finans")
        m_fin.addAction("Kasa İşlemleri", lambda: self.open_module("kasa"))
        m_fin.addAction("Banka Fişleri", lambda: self.open_module("banka"))
        m_fin.addAction("Çek ve Senet Bordroları", lambda: self.open_module("cek_senet"))
        m_fin.addAction("Cari Yaşlandırma, Mutabakat & Kur Değerleme", lambda: self.open_module("finans_analiz"))

        m_muh = mb.addMenu("Genel Muhasebe")
        m_muh.addAction("Muhasebe Fişleri (Yevmiye)", lambda: self.open_module("genel_muhasebe"))
        m_muh.addAction("Mizan & Mali Tablolar", lambda: self.open_module("genel_raporlar"))
        m_muh.addAction("İşletme Defteri", lambda: self.open_module("isletme_defteri"))
        m_muh.addAction("Sabit Kıymetler (Demirbaş)", lambda: self.open_module("demirbas"))
        m_muh.addAction("Dönem Sonu 7/A Yansıtma & Kapanış", lambda: self.open_module("donem_sonu"))

        m_dev = mb.addMenu("e-Devlet ve Raporlar")
        m_dev.addAction("Personel & Bordro", lambda: self.open_module("personel_bordro"))
        m_dev.addAction("e-Fatura / e-Arşiv GİB", lambda: self.open_module("gib_ebelge"))
        m_dev.addAction("Vergi Beyannameleri", lambda: self.open_module("beyannameler"))
        m_dev.addAction("Mali Takvim (SMMM Ajandası)", lambda: self.open_module("mali_takvim"))

        m_yrd = mb.addMenu("Yardım")
        m_yrd.addAction("Klavye Kısayolları Rehberi", self._open_kisayol_rehberi)

    def _open_kisayol_rehberi(self) -> None:
        from zirvepardus.ui.erp_forms.erp_ux_helpers import ErpKisayolRehberiDialog

        ErpKisayolRehberiDialog(profil="LOGO_TIGER", parent=self).exec_()

    def _dispatch_active(self, action: str) -> None:
        w = self.workspace_tabs.currentWidget()
        if w is None:
            return
        if action == "REFRESH":
            if w is self.dashboard_page:
                self._refresh_header()
            elif hasattr(w, "refresh_all"):
                w.refresh_all()
        elif action == "NEW":
            for fn_name, args in (
                ("_open_card", ("NEW",)),
                ("_open_fis", ("TAHSILAT",)),
                ("_new_demirbas", ()),
                ("_new_personel", ()),
                ("_new_fatura", ()),
            ):
                if hasattr(w, fn_name):
                    getattr(w, fn_name)(*args)
                    return
        elif action == "EDIT":
            if hasattr(w, "_open_card"):
                w._open_card("EDIT")
            elif hasattr(w, "_inspect_selected"):
                w._inspect_selected()
        elif action == "INSPECT":
            if hasattr(w, "_open_card"):
                w._open_card("INSPECT")
            elif hasattr(w, "_inspect_selected"):
                w._inspect_selected()
        elif action == "FIND":
            for attr in ("txt_ara", "txt_yas_ara", "txt_mizan_ara"):
                le = getattr(w, attr, None)
                if le is not None:
                    le.setFocus()
                    le.selectAll()
                    return
        elif action == "DELETE":
            if hasattr(w, "_delete_selected"):
                w._delete_selected()
        elif action == "CONTEXT":
            tbl = getattr(w, "table", None)
            if tbl is not None and hasattr(w, "_on_context_menu"):
                w._on_context_menu(tbl.viewport().rect().center())
        elif action == "FOY":
            if hasattr(w, "open_ekstre"):
                w.open_ekstre()
            elif hasattr(w, "open_hareketler"):
                w.open_hareketler()

    def _export_active_table(self) -> str | None:
        w = self.workspace_tabs.currentWidget()
        if w is None:
            return None
        if hasattr(w, "export_csv"):
            return w.export_csv()
        if hasattr(w, "table"):
            from zirvepardus.ui.erp_forms.erp_ux_helpers import export_table_to_csv

            return export_table_to_csv(w.table, "logo_tiger_rapor", parent=self)
        return None

    def _print_active_table(self, pdf_path: str | None = None) -> str | None:
        from zirvepardus.ui.erp_forms.erp_ux_helpers import export_table_to_pdf, preview_table_print

        w = self.workspace_tabs.currentWidget()
        if w is None:
            return None
        if hasattr(w, "export_pdf") and pdf_path:
            return w.export_pdf(file_path=pdf_path)
        tbl = getattr(w, "table", None)
        title = self.workspace_tabs.tabText(self.workspace_tabs.currentIndex()) or "Logo Tiger 3 Raporu"
        if tbl is None and hasattr(w, "active_report_table"):
            tbl, title, summary = w.active_report_table()
        else:
            summary = ""
        if tbl is None:
            return None
        firma = self.repo.get_firma(self.firma_id) or {}
        if pdf_path:
            return export_table_to_pdf(
                tbl, title, default_name="logo_tiger_rapor", firma_info=firma, profil="LOGO_TIGER",
                summary_text=summary, parent=self, file_path=pdf_path,
            )
        preview_table_print(tbl, title, firma_info=firma, profil="LOGO_TIGER", summary_text=summary, parent=self)
        return None

    def _close_active_tab(self) -> None:
        idx = self.workspace_tabs.currentIndex()
        if idx > 0:
            self._close_tab_by_index(idx)

    def _build_logo_dashboard(self) -> QtWidgets.QWidget:
        scroll = QtWidgets.QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QtWidgets.QFrame.NoFrame)
        scroll.setStyleSheet("QScrollArea { background: #F4F6F9; border: none; }")

        w = QtWidgets.QWidget()
        w.setStyleSheet("background: #F4F6F9;")
        vl = QtWidgets.QVBoxLayout(w)
        vl.setContentsMargins(18, 16, 18, 16)
        vl.setSpacing(12)

        lbl_w = QtWidgets.QLabel("Logo Tiger 3 Enterprise — Çalışma Alanı")
        lbl_w.setStyleSheet("font-size: 17px; font-weight: bold; color: #1B365D;")
        vl.addWidget(lbl_w)

        kpi_row = QtWidgets.QHBoxLayout()
        kpi_row.setSpacing(12)
        self._kpi_labels: dict[str, QtWidgets.QLabel] = {}
        for k_key, baslik, renk in [
            ("cari", "CARİ HESAPLAR", "#1B365D"),
            ("stok", "MALZEME KARTLARI", "#E65100"),
            ("kasa", "KASA BAKİYESİ", "#047857"),
            ("banka", "BANKA BAKİYESİ", "#0369A1"),
            ("net_kar", "DÖNEM NET KÂRI", "#7C3AED"),
        ]:
            card = QtWidgets.QFrame()
            card.setStyleSheet(
                f"QFrame {{ background: #FFFFFF; border: 1px solid #CBD5E1; border-top: 4px solid {renk}; border-radius: 5px; }}"
                "QLabel { background: transparent; border: none; }"
            )
            cl = QtWidgets.QVBoxLayout(card)
            cl.setContentsMargins(14, 12, 14, 12)
            l_t = QtWidgets.QLabel(baslik)
            l_t.setStyleSheet("font-size: 10.5px; font-weight: bold; color: #64748B;")
            l_v = QtWidgets.QLabel("0")
            l_v.setStyleSheet(f"font-size: 20px; font-weight: bold; color: {renk};")
            cl.addWidget(l_t)
            cl.addWidget(l_v)
            self._kpi_labels[k_key] = l_v
            kpi_row.addWidget(card)
        vl.addLayout(kpi_row)

        # Hızlı Modül Kartları (8 Modül)
        grp = QtWidgets.QGroupBox("Hızlı Erişim — Logo Tiger 3 Modülleri")
        grp.setStyleSheet(
            "QGroupBox { background: #FFFFFF; border: 1px solid #CBD5E1; border-radius: 5px; "
            "margin-top: 8px; padding-top: 12px; font-weight: bold; color: #1B365D; }"
        )
        grid = QtWidgets.QGridLayout(grp)
        grid.setContentsMargins(14, 14, 14, 14)
        grid.setSpacing(10)
        quick_mods = [
            ("Cari Hesaplar", "Alıcı / Satıcı Browser ve F9 İşlemler", "cari", 0, 0),
            ("Malzemeler", "(TM) Ticari Mal Kartları ve Depo", "stok", 0, 1),
            ("Faturalar", "Alış, Satış ve İade Faturaları", "fatura", 0, 2),
            ("Mali Tablolar / Mizan", "Mizan, Gelir Tablosu, Bilanço", "genel_raporlar", 0, 3),
            ("Kasa İşlemleri", "Tahsilat ve Ödeme Fişleri", "kasa", 1, 0),
            ("Banka Fişleri", "Havale, EFT ve Dekont İşlemleri", "banka", 1, 1),
            ("Muhasebe Fişleri", "Yevmiye, Defter-i Kebir ve Mizan", "genel_muhasebe", 1, 2),
            ("Mali Takvim (SMMM)", "GİB, SGK, e-Defter Son Günler", "mali_takvim", 1, 3),
        ]
        for bas, alt, key, r, c in quick_mods:
            btn = QtWidgets.QPushButton(f"{bas}\n{alt}")
            btn.setCursor(QtCore.Qt.PointingHandCursor)
            btn.setMinimumHeight(68)
            btn.setStyleSheet(
                "QPushButton { background: #F8FAFC; color: #1B365D; border: 1px solid #CBD5E1; "
                "border-left: 4px solid #E65100; border-radius: 4px; text-align: left; padding: 10px 12px; font-weight: bold; }"
                "QPushButton:hover { background: #FFF7ED; border-color: #E65100; }"
            )
            btn.clicked.connect(lambda _c=False, k=key: self.open_module(k))
            grid.addWidget(btn, r, c)
        vl.addWidget(grp)

        # Yönetici Kokpiti: Canlı Finansal Grafik + SMMM Akıllı Uyarılar
        from zirvepardus.ui.erp_forms.dashboard_widgets import ErpExecutiveChartCard, ErpSmartAlertsPanel

        exec_row = QtWidgets.QHBoxLayout()
        exec_row.setSpacing(12)
        self.dash_chart = ErpExecutiveChartCard(profil="LOGO_TIGER", parent=w)
        self.dash_alerts = ErpSmartAlertsPanel(self.open_module, profil="LOGO_TIGER", parent=w)
        exec_row.addWidget(self.dash_chart, 5)
        exec_row.addWidget(self.dash_alerts, 6)
        vl.addLayout(exec_row)

        # Canlı İzleme Tabloları: Son Faturalar & Son Muhasebe Fişleri
        live_row = QtWidgets.QHBoxLayout()
        live_row.setSpacing(12)

        grp_fat = QtWidgets.QGroupBox("Son Faturalar (Çift Tıkla Aç)")
        grp_fat.setStyleSheet(grp.styleSheet())
        vf = QtWidgets.QVBoxLayout(grp_fat)
        vf.setContentsMargins(10, 12, 10, 10)
        self.tbl_dash_fat = QtWidgets.QTableWidget(0, 5)
        self.tbl_dash_fat.setHorizontalHeaderLabels(["Tarih", "Fiş No", "Tür", "Cari Ünvanı", "Toplam (TL)"])
        self.tbl_dash_fat.setStyleSheet(_LOGO_TABLE_CSS)
        self.tbl_dash_fat.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_dash_fat.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_dash_fat.setAlternatingRowColors(True)
        self.tbl_dash_fat.verticalHeader().setVisible(False)
        self.tbl_dash_fat.setMinimumHeight(190)
        fhh = self.tbl_dash_fat.horizontalHeader()
        fhh.setSectionResizeMode(3, QtWidgets.QHeaderView.Stretch)
        self.tbl_dash_fat.setColumnWidth(0, 86)
        self.tbl_dash_fat.setColumnWidth(1, 122)
        self.tbl_dash_fat.setColumnWidth(2, 65)
        self.tbl_dash_fat.setColumnWidth(4, 100)
        self.tbl_dash_fat.doubleClicked.connect(lambda: self.open_module("fatura"))
        vf.addWidget(self.tbl_dash_fat)

        grp_fis = QtWidgets.QGroupBox("Son Muhasebe Fişleri (Çift Tıkla Aç)")
        grp_fis.setStyleSheet(grp.styleSheet())
        vm = QtWidgets.QVBoxLayout(grp_fis)
        vm.setContentsMargins(10, 12, 10, 10)
        self.tbl_dash_fis = QtWidgets.QTableWidget(0, 5)
        self.tbl_dash_fis.setHorizontalHeaderLabels(["Tarih", "Fiş No", "Tür", "Açıklama", "Tutar (TL)"])
        self.tbl_dash_fis.setStyleSheet(_LOGO_TABLE_CSS)
        self.tbl_dash_fis.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_dash_fis.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_dash_fis.setAlternatingRowColors(True)
        self.tbl_dash_fis.verticalHeader().setVisible(False)
        self.tbl_dash_fis.setMinimumHeight(190)
        mhh = self.tbl_dash_fis.horizontalHeader()
        mhh.setSectionResizeMode(3, QtWidgets.QHeaderView.Stretch)
        self.tbl_dash_fis.setColumnWidth(0, 86)
        self.tbl_dash_fis.setColumnWidth(1, 68)
        self.tbl_dash_fis.setColumnWidth(2, 75)
        self.tbl_dash_fis.setColumnWidth(4, 105)
        self.tbl_dash_fis.doubleClicked.connect(lambda: self.open_module("genel_muhasebe"))
        vm.addWidget(self.tbl_dash_fis)

        live_row.addWidget(grp_fat, 1)
        live_row.addWidget(grp_fis, 1)
        vl.addLayout(live_row, 1)

        scroll.setWidget(w)
        return scroll

    def _refresh_header(self) -> None:
        f = self.repo.get_firma(self.firma_id) or {}
        kod = f.get("kisa_kod", "")
        unvan = f.get("unvan", "")
        yil = f.get("donem_yili", 2026)
        self.setWindowTitle(f"LOGO TIGER 3 ENTERPRISE — [{kod}] {unvan}")
        self.lbl_firma_info.setText(f"[{kod}] {unvan}  |  Dönem: {yil}  |  Kullanıcı: {self.kullanici_adi}")

        cariler = self.repo.list_cariler(self.firma_id)
        stoklar = self.repo.list_stoklar(self.firma_id)
        kasa_b = sum(float(k.get("bakiye", 0.0)) for k in self.repo.list_kasalar(self.firma_id))
        banka_b = sum(float(b.get("bakiye", 0.0)) for b in self.repo.list_bankalar(self.firma_id))
        net_kar = float(self.repo.get_gelir_tablosu(self.firma_id).get("donem_net_kari", 0.0))
        self._kpi_labels["cari"].setText(f"{len(cariler)} Kart")
        self._kpi_labels["stok"].setText(f"{len(stoklar)} Kart")
        self._kpi_labels["kasa"].setText(f"{fmt_money(kasa_b)} ₺")
        self._kpi_labels["banka"].setText(f"{fmt_money(banka_b)} ₺")
        self._kpi_labels["net_kar"].setText(f"{fmt_money(net_kar)} ₺")
        self._refresh_dashboard_tables()

    def _refresh_dashboard_tables(self) -> None:
        faturalar = self.repo.list_faturalar(self.firma_id)[:8]
        self.tbl_dash_fat.setRowCount(len(faturalar))
        for i, row in enumerate(faturalar):
            vals = [
                str(row.get("tarih") or ""),
                str(row.get("fatura_no") or ""),
                str(row.get("fatura_turu") or ""),
                str(row.get("cari_unvan") or ""),
                fmt_money(row.get("genel_toplam") or 0.0),
            ]
            for j, val in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(val)
                if j == 4:
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                self.tbl_dash_fat.setItem(i, j, it)

        fisler = list(reversed(self.repo.list_muhasebe_fisleri(self.firma_id)))[:8]
        self.tbl_dash_fis.setRowCount(len(fisler))
        for i, row in enumerate(fisler):
            vals = [
                str(row.get("tarih") or ""),
                str(row.get("fis_no") or ""),
                str(row.get("fis_turu") or ""),
                str(row.get("aciklama") or ""),
                fmt_money(row.get("toplam_borc") or 0.0),
            ]
            for j, val in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(val)
                if j in (1, 4):
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                self.tbl_dash_fis.setItem(i, j, it)
        if hasattr(self, "dash_chart"):
            self.dash_chart.refresh_from_repo(self.repo, self.firma_id)
        if hasattr(self, "dash_alerts"):
            self.dash_alerts.refresh_from_repo(self.repo, self.firma_id)

    def _on_tree_clicked(self, item: QtWidgets.QTreeWidgetItem) -> None:
        key = item.data(0, QtCore.Qt.UserRole)
        if key:
            self.open_module(str(key))

    def _close_tab_by_index(self, idx: int) -> None:
        if idx <= 0:
            return
        w = self.workspace_tabs.widget(idx)
        for k, val in list(self._open_tabs.items()):
            if val is w:
                del self._open_tabs[k]
        self.workspace_tabs.removeTab(idx)

    def open_module(self, module_key: str) -> QtWidgets.QWidget:
        baslangic_sekme = 0
        if module_key == "mizan_mali":
            module_key = "genel_muhasebe"
            baslangic_sekme = 3

        if module_key == "hizli_satis":
            from zirvepardus.ui.pos_entegrasyon_dialog import PosEntegrasyonDialog

            PosEntegrasyonDialog(self.repo, self.firma_id, parent=self, profil_kodu="LOGO_TIGER").exec_()
            return self.dashboard_page

        if module_key in self._open_tabs:
            w = self._open_tabs[module_key]
            idx = self.workspace_tabs.indexOf(w)
            if idx >= 0:
                if hasattr(w, "refresh_all"):
                    w.refresh_all()
                self.workspace_tabs.setCurrentIndex(idx)
                return w

        close_cb = lambda k=module_key: self._close_tab_by_index(self.workspace_tabs.indexOf(self._open_tabs.get(k)))
        w = self._instantiate_module(module_key, close_cb, baslangic_sekme)
        if hasattr(w, "veri_degisti"):
            w.veri_degisti.connect(self._refresh_header)
        if hasattr(w, "apply_erp_profile"):
            w.apply_erp_profile("LOGO_TIGER")

        titles = {
            "cari": "Cari Hesaplar",
            "stok": "Malzemeler",
            "kasa": "Kasa İşlemleri",
            "banka": "Banka Fişleri",
            "fatura": "Faturalar",
            "irsaliye": "İrsaliyeler & Siparişler",
            "uretim_proje": "Üretim / BOM & Proje",
            "cek_senet": "Çek / Senet Bordroları",
            "finans_analiz": "Yaşlandırma, Mutabakat & Kur",
            "genel_muhasebe": "Muhasebe Fişleri",
            "isletme_defteri": "İşletme Defteri",
            "demirbas": "Sabit Kıymetler",
            "personel_bordro": "Personel & Bordro",
            "gib_ebelge": "e-Fatura / e-Arşiv GİB",
            "beyannameler": "Beyannameler",
            "mali_takvim": "Mali Takvim (SMMM)",
            "veri_aktarim": "Excel / CSV Veri Aktarım",
            "donem_sonu": "Dönem Sonu 7/A & Kapanış",
            "genel_raporlar": "Yönetici Raporları",
            "firma_bilgileri": "Firma Bilgileri",
        }
        self._open_tabs[module_key] = w
        idx = self.workspace_tabs.addTab(w, titles.get(module_key, module_key))
        self.workspace_tabs.setCurrentIndex(idx)
        return w

    def _instantiate_module(self, key: str, close_cb: Callable[[], None], baslangic_sekme: int = 0) -> QtWidgets.QWidget:
        fid = self.firma_id
        if key == "cari":
            return LogoCariBrowser(self.repo, fid, close_cb, self)
        if key == "stok":
            from zirvepardus.ui.erp_forms.stok_depo_module import ErpStokYonetimWidget
            return ErpStokYonetimWidget(self.repo, fid, close_cb, profil="LOGO_TIGER", parent=self, baslangic_sekme=baslangic_sekme)
        if key == "kasa":
            return LogoKasaBrowser(self.repo, fid, close_cb, self)
        if key == "banka":
            return LogoBankaBrowser(self.repo, fid, close_cb, self)
        if key == "fatura":
            from zirvepardus.ui.erp_forms.logo_modules import LogoFaturaBrowser
            return LogoFaturaBrowser(self.repo, fid, close_cb, self)
        if key == "irsaliye":
            from zirvepardus.ui.erp_forms.irsaliye_cek_modules import ErpIrsaliyeBrowser
            return ErpIrsaliyeBrowser(self.repo, fid, close_cb, profil="LOGO_TIGER", parent=self)
        if key == "uretim_proje":
            from zirvepardus.ui.erp_forms.uretim_proje_module import ErpUretimProjeWidget
            return ErpUretimProjeWidget(self.repo, fid, close_cb, profil="LOGO_TIGER", parent=self)
        if key == "cek_senet":
            from zirvepardus.ui.erp_forms.irsaliye_cek_modules import ErpCekSenetBrowser
            return ErpCekSenetBrowser(self.repo, fid, close_cb, profil="LOGO_TIGER", parent=self)
        if key == "finans_analiz":
            from zirvepardus.ui.erp_forms.finans_analiz_module import ErpFinansAnalizWidget
            return ErpFinansAnalizWidget(self.repo, fid, close_cb, profil="LOGO_TIGER", parent=self)
        if key == "genel_muhasebe":
            if baslangic_sekme == 0:
                from zirvepardus.ui.erp_forms.logo_modules import LogoMuhasebeBrowser
                return LogoMuhasebeBrowser(self.repo, fid, close_cb, self)
            from zirvepardus.ui.erp_forms.mali_raporlar_module import ErpMaliRaporlarWidget
            return ErpMaliRaporlarWidget(
                self.repo, fid, close_cb, profil="LOGO_TIGER", baslangic_sekme=max(0, baslangic_sekme - 1), parent=self
            )
        if key == "isletme_defteri":
            from zirvepardus.ui.erp_forms.isletme_demirbas_modules import ErpIsletmeDefteriWidget
            return ErpIsletmeDefteriWidget(self.repo, fid, close_cb, profil="LOGO_TIGER", parent=self)
        if key == "demirbas":
            from zirvepardus.ui.erp_forms.isletme_demirbas_modules import ErpSabitKiymetBrowser
            return ErpSabitKiymetBrowser(self.repo, fid, close_cb, profil="LOGO_TIGER", parent=self)
        if key == "personel_bordro":
            from zirvepardus.ui.erp_forms.ik_edevlet_modules import ErpPersonelBordroWidget
            return ErpPersonelBordroWidget(self.repo, fid, close_cb, profil="LOGO_TIGER", parent=self)
        if key == "gib_ebelge":
            from zirvepardus.ui.erp_forms.ik_edevlet_modules import ErpGibEBelgeWidget
            return ErpGibEBelgeWidget(self.repo, fid, close_cb, profil="LOGO_TIGER", parent=self)
        if key == "beyannameler":
            from zirvepardus.ui.erp_forms.ik_edevlet_modules import ErpBeyannameMerkeziWidget
            return ErpBeyannameMerkeziWidget(self.repo, fid, close_cb, profil="LOGO_TIGER", parent=self)
        if key == "mali_takvim":
            from zirvepardus.ui.erp_forms.mali_takvim_module import ErpMaliTakvimWidget
            return ErpMaliTakvimWidget(self.repo, fid, close_cb, profil="LOGO_TIGER", parent=self)
        if key == "veri_aktarim":
            from zirvepardus.ui.erp_forms.donem_ve_aktarim_module import ErpVeriAktarimWidget
            return ErpVeriAktarimWidget(self.repo, fid, close_cb, profil="LOGO_TIGER", parent=self)
        if key == "donem_sonu":
            from zirvepardus.ui.erp_forms.donem_ve_aktarim_module import ErpDonemSonuWidget
            return ErpDonemSonuWidget(self.repo, fid, close_cb, profil="LOGO_TIGER", parent=self)
        if key == "genel_raporlar":
            from zirvepardus.ui.erp_forms.mali_raporlar_module import ErpMaliRaporlarWidget
            return ErpMaliRaporlarWidget(
                self.repo, fid, close_cb, profil="LOGO_TIGER", baslangic_sekme=0, parent=self
            )
        if key == "firma_bilgileri":
            from zirvepardus.ui.erp_forms.erp_ux_helpers import ErpFirmaBilgileriWidget
            return ErpFirmaBilgileriWidget(self.repo, fid, close_cb, profil="LOGO_TIGER", parent=self)
        raise ValueError(f"Desteklenmeyen Logo modülü: {key}")

    def _create_new_firma(self) -> None:
        from zirvepardus.ui.erp_forms.erp_ux_helpers import ErpYeniFirmaDialog

        dlg = ErpYeniFirmaDialog(self.repo, profil="LOGO_TIGER", parent=self)
        if dlg.exec_() == QtWidgets.QDialog.Accepted and dlg.created_firma_id:
            self.firma_id = int(dlg.created_firma_id)
            while self.workspace_tabs.count() > 1:
                self._close_tab_by_index(1)
            self._refresh_header()

    def _switch_firma(self) -> None:
        dlg = LogoTigerLoginDialog(self.repo, aktif_firma_id=self.firma_id, parent=self)
        if dlg.exec_() == QtWidgets.QDialog.Accepted and dlg.secilen_firma_id:
            self.firma_id = int(dlg.secilen_firma_id)
            self.kullanici_adi = dlg.secilen_kullanici
            while self.workspace_tabs.count() > 1:
                self._close_tab_by_index(1)
            self._refresh_header()

    def _switch_standalone_app(self, target: str) -> None:
        zirve_parent = getattr(self, "_zirve_parent_window", None)
        if target == "KLASIK":
            if zirve_parent is not None:
                zirve_parent.show()
                zirve_parent.raise_()
                zirve_parent.activateWindow()
            else:
                from zirvepardus.ui.main_window import MainWindow

                w = MainWindow(self.repo, firma_id=self.firma_id, kullanici_adi=self.kullanici_adi)
                self._zirve_parent_window = w
                w.showMaximized()
            self.hide()
            return
        if target == "MIKRO":
            if zirve_parent is not None and hasattr(zirve_parent, "launch_standalone_erp"):
                self.hide()
                zirve_parent.launch_standalone_erp("MIKRO")
                return
            from zirvepardus.apps.mikro_app import launch_mikro_app

            w = launch_mikro_app(self.repo, firma_id=self.firma_id, kullanici_adi=self.kullanici_adi, quick=True)
            if w is not None:
                self._peer_window = w
                w.showMaximized()
                self.hide()

    def _open_shared_login_dialog(self) -> None:
        from zirvepardus.ui.login_firma import FirmaSecimDialog
        from zirvepardus.app import create_app_window_for_profile

        dlg = FirmaSecimDialog(
            self.repo,
            aktif_firma_id=self.firma_id,
            parent=self,
            varsayilan_profil=self.arayuz_profili,
        )
        if dlg.exec_() != QtWidgets.QDialog.Accepted or not dlg.secilen_firma_id:
            return
        yeni_fid = int(dlg.secilen_firma_id)
        yeni_user = dlg.txt_kullanici.text().strip() or self.kullanici_adi
        hedef = getattr(dlg, "secilen_profil", "KLASIK")
        if hedef == "LOGO_TIGER":
            self.firma_id = yeni_fid
            self.kullanici_adi = yeni_user
            while self.workspace_tabs.count() > 1:
                self._close_tab_by_index(1)
            self._refresh_header()
            return
        w = create_app_window_for_profile(self.repo, firma_id=yeni_fid, kullanici_adi=yeni_user, profil=hedef)
        self._peer_window = w
        w.showMaximized()
        self.hide()

    def closeEvent(self, event: QtGui.QCloseEvent) -> None:
        zirve_parent = getattr(self, "_zirve_parent_window", None)
        if zirve_parent is not None and not zirve_parent.isVisible():
            zirve_parent.show()
            zirve_parent.raise_()
        super().closeEvent(event)


def launch_logo_tiger_app(
    repo: Repository,
    firma_id: int | None = None,
    kullanici_adi: str = "SERVER",
    quick: bool = False,
) -> LogoTigerMainWindow | None:
    """Logo Tiger 3 Enterprise bağımsız uygulamasını başlatır."""
    if firma_id is None:
        firmalar = repo.list_firmalar()
        if quick and firmalar:
            firma_id = int(firmalar[0]["id"])
        else:
            dlg = LogoTigerLoginDialog(repo)
            if dlg.exec_() != QtWidgets.QDialog.Accepted or not dlg.secilen_firma_id:
                return None
            firma_id = int(dlg.secilen_firma_id)
            kullanici_adi = dlg.secilen_kullanici
    return LogoTigerMainWindow(repo, firma_id=int(firma_id), kullanici_adi=kullanici_adi)


def main() -> int:
    from zirvepardus.config import get_db_path
    from zirvepardus.db.seed import ensure_seed_data
    from zirvepardus.theme import APP_STYLESHEET

    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication(sys.argv[:1])
    app.setStyle("Fusion")
    app.setStyleSheet(APP_STYLESHEET)

    repo = Repository(get_db_path())
    ensure_seed_data(repo)
    win = launch_logo_tiger_app(repo)
    if win is None:
        repo.close()
        return 0
    win.show()
    rc = app.exec_()
    repo.close()
    return int(rc)


if __name__ == "__main__":
    raise SystemExit(main())
