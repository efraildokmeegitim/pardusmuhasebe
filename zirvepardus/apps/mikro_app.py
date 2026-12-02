"""Uygulama 3: Mikro Jump / Fly v17 Bağımsız Masaüstü Uygulaması.

Tamamen kendi açılış ekranına (MikroLoginDialog), kendi ana penceresine
(MikroMainWindow), 6 haneli menü kodu çubuğuna, sol kodlu gezinme ağacına,
yerel Mikro browser ekranlarına ve Mikro kart/evrak formlarına sahiptir.
"""

from __future__ import annotations

import sys
from typing import Any, Callable

from PyQt5 import QtCore, QtGui, QtWidgets

from zirvepardus.db.repository import Repository, fmt_money
from zirvepardus.erp_profiles import find_module_by_mikro_code
from zirvepardus.ui.erp_forms.mikro_forms import (
    MikroBankaFisiForm,
    MikroCariKartForm,
    MikroKasaFisiForm,
    MikroStokKartForm,
)


# ---------------------------------------------------------------------------
# 1. MİKRO JUMP / FLY v17 BAĞIMSIZ GİRİŞ PENCERESİ (SEKME YOK)
# ---------------------------------------------------------------------------
class MikroLoginDialog(QtWidgets.QDialog):
    """Mikro Jump / Fly v17 açılış / kullanıcı ve veri tabanı giriş penceresi."""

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

        self.setWindowTitle("Mikro Jump / Fly v17 — Kullanıcı ve Veri Tabanı Girişi")
        self.setMinimumSize(760, 470)
        self.resize(760, 470)
        self.setModal(True)

        root = QtWidgets.QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Sol Marka Paneli (Mikro Antrasit + Turkuaz)
        brand = QtWidgets.QFrame()
        brand.setFixedWidth(285)
        brand.setStyleSheet(
            "QFrame { background-color: #263238; border-right: 4px solid #00838F; color: #ECEFF1; }"
            "QLabel { background: transparent; border: none; }"
        )
        bv = QtWidgets.QVBoxLayout(brand)
        bv.setContentsMargins(24, 28, 22, 20)
        bv.setSpacing(12)

        lbl_badge = QtWidgets.QLabel("MİKRO")
        lbl_badge.setFixedWidth(120)
        lbl_badge.setAlignment(QtCore.Qt.AlignCenter)
        lbl_badge.setStyleSheet(
            "background-color: #00838F; color: #FFFFFF; font-size: 20px; "
            "font-weight: bold; padding: 6px 12px; border-radius: 4px; letter-spacing: 2px;"
        )
        bv.addWidget(lbl_badge)

        lbl_prod = QtWidgets.QLabel("JUMP / FLY\nv17")
        lbl_prod.setStyleSheet("font-size: 24px; font-weight: bold; color: #80DEEA;")
        bv.addWidget(lbl_prod)

        lbl_sub = QtWidgets.QLabel("Ticari, Üretim & Mali Müşavirlik Sistemi\n6 Haneli Menü Kodları & Seri/Sıra Evrak Takibi")
        lbl_sub.setWordWrap(True)
        lbl_sub.setStyleSheet("font-size: 11px; color: #B0BEC5;")
        bv.addWidget(lbl_sub)
        bv.addSpacing(10)

        info = QtWidgets.QFrame()
        info.setStyleSheet(
            "QFrame { background: rgba(255,255,255,0.06); border: 1px solid #37474F; border-radius: 5px; }"
            "QLabel { background: transparent; border: none; }"
        )
        iv = QtWidgets.QVBoxLayout(info)
        iv.setContentsMargins(12, 10, 12, 10)
        iv.setSpacing(5)
        for txt, col in [
            ("SQL Sunucu: LOCALHOST\\MIKRO", "#ECEFF1"),
            ("Veri Tabanı: MIKRODB_V17", "#ECEFF1"),
            ("Lisans: ● Tam Sürüm Aktif", "#4DB6AC"),
        ]:
            l_i = QtWidgets.QLabel(txt)
            l_i.setStyleSheet(f"font-size: 10.5px; color: {col}; font-weight: bold;")
            iv.addWidget(l_i)
        bv.addWidget(info)
        bv.addStretch(1)

        lbl_ver = QtWidgets.QLabel("Mikro Jump v17.04  |  Pardus GNU/Linux")
        lbl_ver.setStyleSheet("font-size: 10px; color: #90A4AE;")
        bv.addWidget(lbl_ver)
        root.addWidget(brand)

        # Sağ Giriş Kartı
        right = QtWidgets.QWidget()
        right.setStyleSheet("background-color: #EFF5F5; color: #263238;")
        rv = QtWidgets.QVBoxLayout(right)
        rv.setContentsMargins(28, 24, 28, 20)
        rv.setSpacing(12)

        lbl_hdr = QtWidgets.QLabel("Mikro Kullanıcı ve Veri Tabanı Girişi")
        lbl_hdr.setStyleSheet("font-size: 17px; font-weight: bold; color: #006064;")
        rv.addWidget(lbl_hdr)

        lbl_desc = QtWidgets.QLabel("Çalışılacak veri tabanı (firma), mali yıl ve kullanıcı kodunu seçiniz.")
        lbl_desc.setStyleSheet("font-size: 11px; color: #546E7A;")
        rv.addWidget(lbl_desc)

        card = QtWidgets.QFrame()
        card.setObjectName("MikroLoginCard")
        card.setStyleSheet(
            "QFrame#MikroLoginCard { background: #FFFFFF; border: 1px solid #B2DFDB; border-radius: 6px; }"
            "QFrame#MikroLoginCard QLabel { background: transparent; border: none; }"
        )
        fl = QtWidgets.QFormLayout(card)
        fl.setContentsMargins(20, 18, 20, 18)
        fl.setSpacing(11)
        fl.setLabelAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)

        inp_css = (
            "QLineEdit, QComboBox, QDateEdit { background: #FFFFFF; border: 1px solid #80CBC4; "
            "border-radius: 3px; padding: 5px 8px; font-size: 11.5px; color: #263238; min-height: 24px; }"
            "QLineEdit:focus, QComboBox:focus, QDateEdit:focus { border: 1.5px solid #00838F; }"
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
        self.cmb_yil = QtWidgets.QComboBox()
        self.cmb_yil.setStyleSheet(inp_css)
        self.dt_tarih = QtWidgets.QDateEdit(QtCore.QDate.currentDate())
        self.dt_tarih.setCalendarPopup(True)
        self.dt_tarih.setDisplayFormat("dd.MM.yyyy")
        self.dt_tarih.setStyleSheet(inp_css)

        for f in self.repo.list_firmalar():
            self.cmb_firma.addItem(f"{f['kisa_kod']} - {f['unvan']}", int(f["id"]))
        if aktif_firma_id is not None:
            idx = self.cmb_firma.findData(int(aktif_firma_id))
            if idx >= 0:
                self.cmb_firma.setCurrentIndex(idx)

        self.cmb_firma.currentIndexChanged.connect(self._refresh_yillar)
        self._refresh_yillar()

        for lbl_t, w in [
            ("Kullanıcı Kodu:", self.cmb_kullanici),
            ("Kullanıcı Şifresi:", self.txt_sifre),
            ("Veri Tabanı / Firma:", self.cmb_firma),
            ("Mali Yıl:", self.cmb_yil),
            ("Çalışma Tarihi:", self.dt_tarih),
        ]:
            lbl = QtWidgets.QLabel(lbl_t)
            lbl.setStyleSheet("font-size: 11.5px; font-weight: bold; color: #004D40;")
            fl.addRow(lbl, w)

        rv.addWidget(card, 1)

        btn_row = QtWidgets.QHBoxLayout()
        btn_row.addStretch(1)
        btn_cikis = QtWidgets.QPushButton("Çıkış [Esc]")
        btn_cikis.setStyleSheet(
            "QPushButton { background: #FFFFFF; color: #455A64; border: 1px solid #B0BEC5; "
            "border-radius: 4px; padding: 8px 18px; font-weight: bold; font-size: 11.5px; }"
        )
        btn_cikis.clicked.connect(self.reject)
        btn_giris = QtWidgets.QPushButton("Giriş [F2]")
        btn_giris.setCursor(QtCore.Qt.PointingHandCursor)
        btn_giris.setStyleSheet(
            "QPushButton { background: #00838F; color: #FFFFFF; border: 1px solid #006064; "
            "border-radius: 4px; padding: 8px 26px; font-weight: bold; font-size: 12px; }"
        )
        btn_giris.clicked.connect(self._on_login)
        btn_row.addWidget(btn_cikis)
        btn_row.addWidget(btn_giris)
        rv.addLayout(btn_row)
        root.addWidget(right, 1)

        QtWidgets.QShortcut(QtGui.QKeySequence("F2"), self, self._on_login)
        QtWidgets.QShortcut(QtGui.QKeySequence("Return"), self, self._on_login)

    def _refresh_yillar(self) -> None:
        fid = self.cmb_firma.currentData()
        self.cmb_yil.clear()
        yil = 2026
        if fid is not None:
            f = self.repo.get_firma(int(fid))
            if f:
                yil = int(f.get("donem_yili", 2026))
        for y in (yil, yil - 1, yil - 2):
            self.cmb_yil.addItem(f"{y} Mali Yılı", y)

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
        self.secilen_donem_yili = int(self.cmb_yil.currentData() or 2026)
        self.accept()


# ---------------------------------------------------------------------------
# 2. YEREL MİKRO BROWSER (LİSTE) EKRANLARI
# ---------------------------------------------------------------------------
_MIKRO_TABLE_CSS = """
QTableWidget {
    background-color: #FFFFFF;
    alternate-background-color: #F4F9F9;
    border: 1px solid #80CBC4;
    gridline-color: #E0F2F1;
    font-size: 11px;
    selection-background-color: #00838F;
    selection-color: #FFFFFF;
}
QHeaderView::section {
    background-color: #263238;
    color: #80DEEA;
    font-weight: bold;
    padding: 5px 7px;
    border: 1px solid #37474F;
    font-size: 11px;
}
"""


def _mikro_browser_banner(mikro_kod: str, title: str, right_widget: QtWidgets.QWidget | None = None) -> QtWidgets.QFrame:
    bar = QtWidgets.QFrame()
    bar.setStyleSheet(
        "QFrame { background: #E0F2F1; border: 1px solid #80CBC4; border-left: 4px solid #00838F; border-radius: 3px; }"
        "QLabel { background: transparent; border: none; }"
    )
    hl = QtWidgets.QHBoxLayout(bar)
    hl.setContentsMargins(10, 6, 10, 6)
    lbl_b = QtWidgets.QLabel(f"MİKRO {mikro_kod}")
    lbl_b.setStyleSheet(
        "background: #263238; color: #80DEEA; font-weight: bold; font-size: 10px; padding: 2px 8px; border-radius: 3px;"
    )
    hl.addWidget(lbl_b)
    lbl_t = QtWidgets.QLabel(title)
    lbl_t.setStyleSheet("color: #006064; font-weight: bold; font-size: 12px;")
    hl.addWidget(lbl_t)
    hl.addStretch(1)
    if right_widget is not None:
        hl.addWidget(right_widget)
    return bar


def _mikro_btn(text: str, accent: bool = False) -> QtWidgets.QPushButton:
    btn = QtWidgets.QPushButton(text)
    btn.setCursor(QtCore.Qt.PointingHandCursor)
    if accent:
        btn.setStyleSheet(
            "QPushButton { background: #00838F; color: #FFFFFF; border: 1px solid #006064; "
            "border-radius: 3px; padding: 5px 12px; font-weight: bold; font-size: 11px; }"
            "QPushButton:hover { background: #0097A7; }"
        )
    else:
        btn.setStyleSheet(
            "QPushButton { background: #FFFFFF; color: #263238; border: 1px solid #80CBC4; "
            "border-radius: 3px; padding: 5px 12px; font-weight: bold; font-size: 11px; }"
            "QPushButton:hover { background: #B2EBF2; }"
        )
    return btn


class MikroCariBrowser(QtWidgets.QWidget):
    """Mikro Jump (041110) Cari Hesap Tanıtım Kartları Listesi."""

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
        self.txt_ara.setPlaceholderText("Cari Kodu / Ünvanı ara...")
        self.txt_ara.setFixedWidth(240)
        self.txt_ara.textChanged.connect(self.refresh_all)
        vbox.addWidget(_mikro_browser_banner("041110", "Cari Hesap Tanıtım Kartları", self.txt_ara))

        from zirvepardus.ui.erp_forms.irsaliye_cek_modules import _erp_kpi_strip

        kpi_row, self._cari_kpi = _erp_kpi_strip(
            [
                ("kart_adedi", "TOPLAM CARİ KART", "#263238"),
                ("borc_toplam", "TOPLAM BORÇ", "#0F766E"),
                ("alacak_toplam", "TOPLAM ALACAK", "#00838F"),
                ("net_bakiye", "NET CARİ BAKİYE", "#1D4ED8"),
            ]
        )
        vbox.addLayout(kpi_row)

        self.table = QtWidgets.QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(["Cari Kodu", "Cari Ünvanı", "Tipi", "VKN / TCKN", "Borç", "Alacak", "Bakiye"])
        self.table.setStyleSheet(_MIKRO_TABLE_CSS)
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
        self.table.doubleClicked.connect(lambda: self._open_card("EDIT"))
        self.table.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self._on_context_menu)
        vbox.addWidget(self.table, 1)

        self.lbl_ozet = QtWidgets.QLabel("Cari özetleri yükleniyor...")
        self.lbl_ozet.setStyleSheet(
            "background: #E0F2F1; border: 1px solid #CBD5E1; border-left: 4px solid #00838F; "
            "padding: 6px 12px; font-weight: bold; font-size: 11px; color: #263238;"
        )
        vbox.addWidget(self.lbl_ozet)

        act = QtWidgets.QHBoxLayout()
        btn_new = _mikro_btn("F4 • Yeni Kart", accent=True)
        btn_edit = _mikro_btn("F2 • Değiştir")
        btn_insp = _mikro_btn("İncele")
        btn_foy = _mikro_btn("F8 • Hareket Föyü")
        btn_pdf = _mikro_btn("PDF / Yazdır [Ctrl+P]")
        btn_csv = _mikro_btn("Excel / CSV [Ctrl+E]")
        btn_del = _mikro_btn("Sil")
        btn_cls = _mikro_btn("ESC • Çıkış")

        btn_new.clicked.connect(lambda: self._open_card("NEW"))
        btn_edit.clicked.connect(lambda: self._open_card("EDIT"))
        btn_insp.clicked.connect(lambda: self._open_card("INSPECT"))
        btn_foy.clicked.connect(self.open_foy)
        btn_pdf.clicked.connect(lambda: self.export_pdf())
        btn_csv.clicked.connect(lambda: self.export_csv())
        btn_del.clicked.connect(self._delete_selected)
        btn_cls.clicked.connect(self.close_cb)

        for b in (btn_new, btn_edit, btn_insp, btn_foy, btn_pdf, btn_csv, btn_del):
            act.addWidget(b)
        act.addStretch(1)
        act.addWidget(btn_cls)
        vbox.addLayout(act)
        QtWidgets.QShortcut(QtGui.QKeySequence("F8"), self, self.open_foy)
        QtWidgets.QShortcut(QtGui.QKeySequence("Ctrl+P"), self, self.export_pdf)
        QtWidgets.QShortcut(QtGui.QKeySequence("Ctrl+E"), self, self.export_csv)
        self.refresh_all()

    def _on_context_menu(self, pos: QtCore.QPoint) -> None:
        m = QtWidgets.QMenu(self)
        m.addAction("F4 • Yeni Kart", lambda: self._open_card("NEW"))
        m.addAction("F2 • Değiştir", lambda: self._open_card("EDIT"))
        m.addAction("İncele", lambda: self._open_card("INSPECT"))
        m.addAction("F8 • Hareket Föyü", self.open_foy)
        m.addSeparator()
        m.addAction("Yenile [F5]", self.refresh_all)
        m.addAction("Excel / CSV Dışa Aktar [Ctrl+E]", self.export_csv)
        m.addAction("Sil", self._delete_selected)
        m.exec_(self.table.viewport().mapToGlobal(pos))

    def export_csv(self, file_path: str | None = None) -> str | None:
        from zirvepardus.ui.erp_forms.erp_ux_helpers import export_table_to_csv

        return export_table_to_csv(self.table, "mikro_cariler_041110", parent=self, file_path=file_path)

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
            "041110 - Cari Hesap Tanıtım Kartları",
            default_name="mikro_cariler_041110",
            firma_info=firma,
            profil="MIKRO",
            summary_text=self.lbl_ozet.text(),
            kpis=kpis,
            include_signature=True,
            parent=self,
            file_path=file_path,
        )

    def open_foy(self) -> None:
        c = self._selected_cari()
        if not c:
            return
        from zirvepardus.ui.erp_forms.foy_dialogs import ErpCariFoyDialog

        ErpCariFoyDialog(self.repo, self.firma_id, int(c["id"]), profil="MIKRO", parent=self).exec_()

    def _selected_cari(self) -> dict[str, Any] | None:
        r = self.table.currentRow()
        if r < 0 or not self.table.item(r, 0):
            return None
        return self.table.item(r, 0).data(QtCore.Qt.UserRole)

    def _open_card(self, mode: str) -> None:
        c = None if mode == "NEW" else self._selected_cari()
        if mode != "NEW" and not c:
            return
        dlg = MikroCariKartForm(self.repo, self.firma_id, mode=mode, cari_data=c, parent=self)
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
                QtWidgets.QMessageBox.warning(self, "Hata", str(exc))

    def refresh_all(self) -> None:
        rows = self.repo.list_cariler(self.firma_id, self.txt_ara.text().strip())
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


class MikroStokBrowser(QtWidgets.QWidget):
    """Mikro Jump (011100) Stok Tanıtım Kartları Listesi."""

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
        self.txt_ara.setPlaceholderText("Stok Kodu / İsmi ara...")
        self.txt_ara.setFixedWidth(240)
        self.txt_ara.textChanged.connect(self.refresh_all)
        vbox.addWidget(_mikro_browser_banner("011100", "Stok Tanıtım Kartları", self.txt_ara))

        self.table = QtWidgets.QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(["Stok Kodu", "Stok İsmi", "Birim", "KDV %", "Alış Fiyatı", "Satış Fiyatı", "Miktar"])
        self.table.setStyleSheet(_MIKRO_TABLE_CSS)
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
        btn_new = _mikro_btn("F4 • Yeni Stok", accent=True)
        btn_edit = _mikro_btn("F2 • Değiştir")
        btn_insp = _mikro_btn("İncele")
        btn_foy = _mikro_btn("F8 • Stok Föyü")
        btn_del = _mikro_btn("Sil")
        btn_cls = _mikro_btn("ESC • Çıkış")

        btn_new.clicked.connect(lambda: self._open_card("NEW"))
        btn_edit.clicked.connect(lambda: self._open_card("EDIT"))
        btn_insp.clicked.connect(lambda: self._open_card("INSPECT"))
        btn_foy.clicked.connect(self.open_foy)
        btn_del.clicked.connect(self._delete_selected)
        btn_cls.clicked.connect(self.close_cb)

        for b in (btn_new, btn_edit, btn_insp, btn_foy, btn_del):
            act.addWidget(b)
        act.addStretch(1)
        act.addWidget(btn_cls)
        vbox.addLayout(act)
        QtWidgets.QShortcut(QtGui.QKeySequence("F8"), self, self.open_foy)
        self.refresh_all()

    def _on_context_menu(self, pos: QtCore.QPoint) -> None:
        m = QtWidgets.QMenu(self)
        m.addAction("F4 • Yeni Stok", lambda: self._open_card("NEW"))
        m.addAction("F2 • Değiştir", lambda: self._open_card("EDIT"))
        m.addAction("İncele", lambda: self._open_card("INSPECT"))
        m.addAction("F8 • Stok Föyü", self.open_foy)
        m.addSeparator()
        m.addAction("Yenile [F5]", self.refresh_all)
        m.addAction("Excel / CSV Dışa Aktar [Ctrl+E]", self.export_csv)
        m.addAction("Sil", self._delete_selected)
        m.exec_(self.table.viewport().mapToGlobal(pos))

    def export_csv(self, file_path: str | None = None) -> str | None:
        from zirvepardus.ui.erp_forms.erp_ux_helpers import export_table_to_csv

        return export_table_to_csv(self.table, "mikro_stoklar_011100", parent=self, file_path=file_path)

    def open_foy(self) -> None:
        s = self._selected_stok()
        if not s:
            return
        from zirvepardus.ui.erp_forms.foy_dialogs import ErpStokFoyDialog

        ErpStokFoyDialog(self.repo, self.firma_id, int(s["id"]), profil="MIKRO", parent=self).exec_()

    def _selected_stok(self) -> dict[str, Any] | None:
        r = self.table.currentRow()
        if r < 0 or not self.table.item(r, 0):
            return None
        return self.table.item(r, 0).data(QtCore.Qt.UserRole)

    def _open_card(self, mode: str) -> None:
        s = None if mode == "NEW" else self._selected_stok()
        if mode != "NEW" and not s:
            return
        dlg = MikroStokKartForm(self.repo, self.firma_id, mode=mode, stok_data=s, parent=self)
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
                QtWidgets.QMessageBox.warning(self, "Hata", str(exc))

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


class MikroKasaBrowser(QtWidgets.QWidget):
    """Mikro Jump (072100) Kasa Makbuz Listesi."""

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
        self.txt_ara.setPlaceholderText("Seri/sıra, kasa adı, cins veya açıklama ara...")
        self.txt_ara.setClearButtonEnabled(True)
        self.txt_ara.setFixedWidth(260)
        self.txt_ara.textChanged.connect(self.refresh_all)
        vbox.addWidget(_mikro_browser_banner("072100", "Kasa Tahsilat / Tediye Makbuzları", self.txt_ara))

        from zirvepardus.ui.erp_forms.irsaliye_cek_modules import _erp_kpi_strip

        kpi_row, self._kasa_kpi = _erp_kpi_strip(
            [
                ("islem_adedi", "KASA İŞLEM ADEDİ", "#263238"),
                ("giris_toplam", "TOPLAM TAHSİLAT (+)", "#0F766E"),
                ("cikis_toplam", "TOPLAM TEDİYE (-)", "#B91C1C"),
                ("net_bakiye", "NET KASA BAKİYESİ", "#1D4ED8"),
            ]
        )
        vbox.addLayout(kpi_row)

        self.table = QtWidgets.QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(["Tarih", "Seri/Sıra", "Kasa", "Cins", "Açıklama", "Tahsilat (+)", "Tediye (-)"])
        self.table.setStyleSheet(_MIKRO_TABLE_CSS)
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
            "background: #E0F2F1; border: 1px solid #CBD5E1; border-left: 4px solid #00838F; "
            "padding: 6px 12px; font-weight: bold; font-size: 11px; color: #263238;"
        )
        vbox.addWidget(self.lbl_ozet)

        act = QtWidgets.QHBoxLayout()
        btn_t = _mikro_btn("F4 • Tahsilat Makbuzu (+)", accent=True)
        btn_o = _mikro_btn("Tediye Makbuzu (-)")
        btn_pdf = _mikro_btn("PDF / Yazdır [Ctrl+P]")
        btn_csv = _mikro_btn("Excel / CSV [Ctrl+E]")
        btn_d = _mikro_btn("Evrakı Sil")
        btn_c = _mikro_btn("ESC • Çıkış")

        btn_t.clicked.connect(lambda: self._open_fis("TAHSILAT"))
        btn_o.clicked.connect(lambda: self._open_fis("TEDIYE"))
        btn_pdf.clicked.connect(lambda: self.export_pdf())
        btn_csv.clicked.connect(lambda: self.export_csv())
        btn_d.clicked.connect(self._delete_selected)
        btn_c.clicked.connect(self.close_cb)
        for b in (btn_t, btn_o, btn_pdf, btn_csv, btn_d):
            act.addWidget(b)
        act.addStretch(1)
        act.addWidget(btn_c)
        vbox.addLayout(act)
        QtWidgets.QShortcut(QtGui.QKeySequence("Ctrl+P"), self, self.export_pdf)
        QtWidgets.QShortcut(QtGui.QKeySequence("Ctrl+E"), self, self.export_csv)
        QtWidgets.QShortcut(QtGui.QKeySequence("F5"), self, self.refresh_all)
        self.refresh_all()

    def export_csv(self, file_path: str | None = None) -> str | None:
        from zirvepardus.ui.erp_forms.erp_ux_helpers import export_table_to_csv

        return export_table_to_csv(self.table, "mikro_kasa_072100", parent=self, file_path=file_path)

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
            "072100 - Kasa Tahsilat / Tediye Makbuzları",
            default_name="mikro_kasa_072100",
            firma_info=firma,
            profil="MIKRO",
            summary_text=self.lbl_ozet.text(),
            kpis=kpis,
            include_signature=True,
            parent=self,
            file_path=file_path,
        )

    def _on_context_menu(self, pos: QtCore.QPoint) -> None:
        m = QtWidgets.QMenu(self)
        m.addAction("F4 • Tahsilat Makbuzu (+)", lambda: self._open_fis("TAHSILAT"))
        m.addAction("Tediye Makbuzu (-)", lambda: self._open_fis("TEDIYE"))
        m.addSeparator()
        m.addAction("Yenile [F5]", self.refresh_all)
        m.addAction("PDF / Yazdır [Ctrl+P]", self.export_pdf)
        m.addAction("Excel / CSV Dışa Aktar [Ctrl+E]", self.export_csv)
        m.addAction("Evrakı Sil", self._delete_selected)
        m.exec_(self.table.viewport().mapToGlobal(pos))

    def _open_fis(self, tur: str) -> None:
        dlg = MikroKasaFisiForm(self.repo, self.firma_id, parent=self, default_tur=tur)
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
        rows = self.repo.list_kasa_hareketleri(self.firma_id)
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
            f"Kasa Makbuzu: {len(rows)}  |  Toplam Tahsilat (+): {fmt_money(tot_in)} ₺  |  "
            f"Toplam Tediye (-): {fmt_money(tot_out)} ₺  |  Net Kasa Bakiyesi: {fmt_money(net)} ₺"
        )


class MikroBankaBrowser(QtWidgets.QWidget):
    """Mikro Jump (082100) Banka Dekont Listesi."""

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
        self.txt_ara.setPlaceholderText("Dekont no, banka adı, cins veya açıklama ara...")
        self.txt_ara.setClearButtonEnabled(True)
        self.txt_ara.setFixedWidth(260)
        self.txt_ara.textChanged.connect(self.refresh_all)
        vbox.addWidget(_mikro_browser_banner("082100", "Gelen / Giden Havale Dekontları", self.txt_ara))

        from zirvepardus.ui.erp_forms.irsaliye_cek_modules import _erp_kpi_strip

        kpi_row, self._banka_kpi = _erp_kpi_strip(
            [
                ("islem_adedi", "BANKA İŞLEM ADEDİ", "#263238"),
                ("giris_toplam", "TOPLAM GELEN (+)", "#0F766E"),
                ("cikis_toplam", "TOPLAM GİDEN (-)", "#B91C1C"),
                ("net_bakiye", "NET BANKA BAKİYESİ", "#1D4ED8"),
            ]
        )
        vbox.addLayout(kpi_row)

        self.table = QtWidgets.QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(["Tarih", "Seri/Sıra", "Banka", "Cins", "Açıklama", "Gelen (+)", "Giden (-)"])
        self.table.setStyleSheet(_MIKRO_TABLE_CSS)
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
            "background: #E0F2F1; border: 1px solid #CBD5E1; border-left: 4px solid #00838F; "
            "padding: 6px 12px; font-weight: bold; font-size: 11px; color: #263238;"
        )
        vbox.addWidget(self.lbl_ozet)

        act = QtWidgets.QHBoxLayout()
        btn_t = _mikro_btn("F4 • Gelen Havale (+)", accent=True)
        btn_o = _mikro_btn("Giden Havale (-)")
        btn_pdf = _mikro_btn("PDF / Yazdır [Ctrl+P]")
        btn_csv = _mikro_btn("Excel / CSV [Ctrl+E]")
        btn_d = _mikro_btn("Evrakı Sil")
        btn_c = _mikro_btn("ESC • Çıkış")

        btn_t.clicked.connect(lambda: self._open_fis("GIRIS"))
        btn_o.clicked.connect(lambda: self._open_fis("CIKIS"))
        btn_pdf.clicked.connect(lambda: self.export_pdf())
        btn_csv.clicked.connect(lambda: self.export_csv())
        btn_d.clicked.connect(self._delete_selected)
        btn_c.clicked.connect(self.close_cb)
        for b in (btn_t, btn_o, btn_pdf, btn_csv, btn_d):
            act.addWidget(b)
        act.addStretch(1)
        act.addWidget(btn_c)
        vbox.addLayout(act)
        QtWidgets.QShortcut(QtGui.QKeySequence("Ctrl+P"), self, self.export_pdf)
        QtWidgets.QShortcut(QtGui.QKeySequence("Ctrl+E"), self, self.export_csv)
        QtWidgets.QShortcut(QtGui.QKeySequence("F5"), self, self.refresh_all)
        self.refresh_all()

    def export_csv(self, file_path: str | None = None) -> str | None:
        from zirvepardus.ui.erp_forms.erp_ux_helpers import export_table_to_csv

        return export_table_to_csv(self.table, "mikro_banka_082100", parent=self, file_path=file_path)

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
            "082100 - Gelen / Giden Havale Dekontları",
            default_name="mikro_banka_082100",
            firma_info=firma,
            profil="MIKRO",
            summary_text=self.lbl_ozet.text(),
            kpis=kpis,
            include_signature=True,
            parent=self,
            file_path=file_path,
        )

    def _on_context_menu(self, pos: QtCore.QPoint) -> None:
        m = QtWidgets.QMenu(self)
        m.addAction("F4 • Gelen Havale (+)", lambda: self._open_fis("GIRIS"))
        m.addAction("Giden Havale (-)", lambda: self._open_fis("CIKIS"))
        m.addSeparator()
        m.addAction("Yenile [F5]", self.refresh_all)
        m.addAction("PDF / Yazdır [Ctrl+P]", self.export_pdf)
        m.addAction("Excel / CSV Dışa Aktar [Ctrl+E]", self.export_csv)
        m.addAction("Evrakı Sil", self._delete_selected)
        m.exec_(self.table.viewport().mapToGlobal(pos))

    def _open_fis(self, tur: str) -> None:
        dlg = MikroBankaFisiForm(self.repo, self.firma_id, parent=self, default_tur=tur)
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
        rows = self.repo.list_banka_hareketleri(self.firma_id)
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
# 3. MİKRO JUMP / FLY v17 BAĞIMSIZ ANA PENCERE
# ---------------------------------------------------------------------------
class MikroMainWindow(QtWidgets.QMainWindow):
    """Mikro Jump / Fly v17 Bağımsız Ana Masaüstü Penceresi."""

    def __init__(self, repo: Repository, firma_id: int, kullanici_adi: str = "SERVER") -> None:
        super().__init__()
        self.repo = repo
        self.firma_id = firma_id
        self.kullanici_adi = kullanici_adi
        self.arayuz_profili = "MIKRO"
        self._open_tabs: dict[str, QtWidgets.QWidget] = {}

        self.resize(1280, 780)
        self._build_ui()
        self._refresh_header()

    def _build_ui(self) -> None:
        self._build_menu_bar()
        central = QtWidgets.QWidget()
        self.setCentralWidget(central)
        root = QtWidgets.QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Üst Mikro Komut ve Kod Barı
        top = QtWidgets.QFrame()
        top.setStyleSheet(
            "QFrame { background: #263238; border-bottom: 3px solid #00838F; } "
            "QLabel { background: transparent; border: none; color: #ECEFF1; }"
        )
        tl = QtWidgets.QHBoxLayout(top)
        tl.setContentsMargins(12, 7, 12, 7)
        tl.setSpacing(8)

        lbl_m = QtWidgets.QLabel("MİKRO v17")
        lbl_m.setStyleSheet(
            "background: #00838F; color: #FFFFFF; font-weight: bold; font-size: 11px; padding: 4px 10px; border-radius: 3px;"
        )
        tl.addWidget(lbl_m)

        tl.addWidget(QtWidgets.QLabel("Menü Kodu:"))
        self.txt_mikro_kod = QtWidgets.QLineEdit()
        self.txt_mikro_kod.setPlaceholderText("011100, 041110, 085100...")
        self.txt_mikro_kod.setFixedWidth(260)
        self.txt_mikro_kod.setStyleSheet(
            "QLineEdit { background: #FFFFFF; color: #263238; border: 1.5px solid #80DEEA; "
            "border-radius: 3px; padding: 4px 8px; font-weight: bold; font-size: 11px; }"
        )
        _mikro_kod_liste = [
            "011100 - Stok Kartları",
            "041110 - Cari Hesaplar",
            "061100 - Alış / Satış Faturaları",
            "062100 - İrsaliye & Sipariş",
            "065100 - Hızlı Satış (POS)",
            "072100 - Kasa Makbuzları",
            "074100 - Çek / Senet Bordroları",
            "081000 - Muhasebe Fişi",
            "082100 - Banka Havale Dekontu",
            "083000 - Genel Geçici Mizan",
            "084000 - İşletme Defteri",
            "085100 - Mali Tablolar & Mizan",
            "087000 - Sabit Kıymetler",
            "111100 - Personel & Bordro",
            "181000 - GİB e-Belge Merkezi",
            "191000 - Beyannameler",
            "192000 - Mali Takvim (SMMM)",
            "501000 - Yeni Firma / Veri Tabanı Oluştur",
            "501100 - Firma Tanıtım Kartı",
        ]
        comp = QtWidgets.QCompleter(_mikro_kod_liste, self)
        comp.setCaseSensitivity(QtCore.Qt.CaseInsensitive)
        comp.setFilterMode(QtCore.Qt.MatchContains)
        comp.activated.connect(lambda: QtCore.QTimer.singleShot(0, self._on_code_entered))
        self.txt_mikro_kod.setCompleter(comp)
        self.txt_mikro_kod.returnPressed.connect(self._on_code_entered)
        tl.addWidget(self.txt_mikro_kod)

        btn_go = QtWidgets.QPushButton("Aç")
        btn_go.setCursor(QtCore.Qt.PointingHandCursor)
        btn_go.setStyleSheet(
            "QPushButton { background: #00838F; color: #FFFFFF; border-radius: 3px; padding: 4px 12px; font-weight: bold; }"
        )
        btn_go.clicked.connect(self._on_code_entered)
        tl.addWidget(btn_go)

        self.lbl_firma_info = QtWidgets.QLabel("")
        self.lbl_firma_info.setStyleSheet("font-weight: bold; font-size: 11px; color: #B2DFDB;")
        tl.addWidget(self.lbl_firma_info)
        tl.addStretch(1)

        btn_sw = QtWidgets.QPushButton("Veri Tabanı Değiştir")
        btn_sw.setCursor(QtCore.Qt.PointingHandCursor)
        btn_sw.setStyleSheet(
            "QPushButton { background: #FFFFFF; color: #263238; border-radius: 3px; padding: 4px 10px; font-weight: bold; font-size: 10.5px; }"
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

        btn_to_logo = QtWidgets.QPushButton("Logo Tiger 3")
        btn_to_logo.setCursor(QtCore.Qt.PointingHandCursor)
        btn_to_logo.setToolTip("Logo Tiger 3 bağımsız uygulamasına geç")
        btn_to_logo.setStyleSheet(
            "QPushButton { background: #E65100; color: #FFFFFF; border-radius: 3px; padding: 4px 9px; font-weight: bold; font-size: 10.5px; }"
            "QPushButton:hover { background: #BF360C; }"
        )
        btn_to_logo.clicked.connect(lambda: self._switch_standalone_app("LOGO_TIGER"))
        tl.addWidget(btn_to_logo)

        btn_login = QtWidgets.QPushButton("Giriş Ekranı")
        btn_login.setCursor(QtCore.Qt.PointingHandCursor)
        btn_login.setToolTip("Ortak sekmeli firma ve ERP giriş ekranını aç")
        btn_login.setStyleSheet(
            "QPushButton { background: #37474F; color: #FFFFFF; border-radius: 3px; padding: 4px 9px; font-weight: bold; font-size: 10.5px; }"
            "QPushButton:hover { background: #455A64; }"
        )
        btn_login.clicked.connect(self._open_shared_login_dialog)
        tl.addWidget(btn_login)
        root.addWidget(top)

        # Gövde: Sol Kodlu Mikro Ağacı + Sağ Sekmeli Çalışma Alanı
        splitter = QtWidgets.QSplitter(QtCore.Qt.Horizontal)

        nav = QtWidgets.QFrame()
        nav.setFixedWidth(275)
        nav.setStyleSheet("QFrame { background: #ECEFF1; border-right: 1px solid #B0BEC5; }")
        nv = QtWidgets.QVBoxLayout(nav)
        nv.setContentsMargins(6, 8, 6, 8)
        nv.setSpacing(6)

        lbl_tr = QtWidgets.QLabel("MİKRO MENÜ KODLARI")
        lbl_tr.setStyleSheet("font-weight: bold; font-size: 11px; color: #006064; padding: 4px;")
        nv.addWidget(lbl_tr)

        self.mikro_tree = QtWidgets.QTreeWidget()
        self.mikro_tree.setHeaderHidden(True)
        self.mikro_tree.setStyleSheet(
            "QTreeWidget { background: #FFFFFF; border: 1px solid #B0BEC5; font-size: 11px; color: #263238; }"
            "QTreeWidget::item { padding: 4px; }"
            "QTreeWidget::item:selected { background: #00838F; color: #FFFFFF; }"
        )
        mikro_spec = [
            ("01 • Stok Yönetimi", [
                ("011100 - Stok Tanıtım Kartı", "stok"),
                ("012100 - Stok Hareket Föyü", "stok_hareket"),
                ("014100 - Depolar Arası Transfer", "stok_transfer"),
                ("015100 - Stok Sayım Fişi", "stok_sayim"),
                ("021100 - Üretim / BOM & Proje Kârlılığı", "uretim_proje"),
            ]),
            ("04 • Cari Hesap Yönetimi", [
                ("041110 - Cari Hesap Tanıtım Kartı", "cari"),
                ("041210 - Cari Hareket Föyü / Ekstre", "cari_ekstre"),
            ]),
            ("06 • Fatura & İrsaliye", [
                ("061100 - Alış / Satış Faturası", "fatura"),
                ("062100 - İrsaliye & Sipariş Evrakı", "irsaliye"),
                ("065100 - Hızlı Satış (POS)", "hizli_satis"),
            ]),
            ("07 • Kasa & Çek/Senet", [
                ("072100 - Kasa Tahsilat / Tediye Makbuzu", "kasa"),
                ("074100 - Çek / Senet Bordroları", "cek_senet"),
                ("044100 - Yaşlandırma, Mutabakat & Kur", "finans_analiz"),
            ]),
            ("08 • Banka & Genel Muhasebe", [
                ("082100 - Gelen / Giden Havale Dekontu", "banka"),
                ("081000 - Muhasebe Fişi (Mahsup/Tahsil)", "genel_muhasebe"),
                ("083000 - Genel Geçici Mizan", "mizan_mali"),
                ("084000 - İşletme Defteri", "isletme_defteri"),
                ("085100 - Mali Tablolar & Bilanço", "genel_raporlar"),
                ("087000 - Sabit Kıymetler (Demirbaş)", "demirbas"),
                ("088000 - Dönem Sonu 7/A & Kapanış", "donem_sonu"),
            ]),
            ("11 • Personel & e-Devlet", [
                ("111100 - Personel Sicil Kartı & Bordro", "personel_bordro"),
                ("181000 - GİB e-Belge Merkezi", "gib_ebelge"),
                ("191000 - Beyannameler", "beyannameler"),
                ("192000 - Mali Takvim (SMMM)", "mali_takvim"),
                ("502100 - Toplu Excel/CSV Aktarım", "veri_aktarim"),
            ]),
        ]
        for grp, items in mikro_spec:
            p_it = QtWidgets.QTreeWidgetItem([grp])
            p_it.setFont(0, QtGui.QFont("DejaVu Sans", 9, QtGui.QFont.Bold))
            for lbl, key in items:
                c_it = QtWidgets.QTreeWidgetItem([lbl])
                c_it.setData(0, QtCore.Qt.UserRole, key)
                p_it.addChild(c_it)
            self.mikro_tree.addTopLevelItem(p_it)
            p_it.setExpanded(True)
        self.mikro_tree.itemDoubleClicked.connect(self._on_tree_clicked)
        self.mikro_tree.itemActivated.connect(self._on_tree_clicked)
        nv.addWidget(self.mikro_tree, 1)
        splitter.addWidget(nav)

        self.workspace_tabs = QtWidgets.QTabWidget()
        self.workspace_tabs.setUsesScrollButtons(False)
        self.workspace_tabs.setTabsClosable(True)
        self.workspace_tabs.tabCloseRequested.connect(self._close_tab_by_index)
        self.workspace_tabs.setStyleSheet(
            "QTabBar::tab { background: #CFD8DC; color: #263238; min-width: 170px; padding: 8px 18px; font-weight: bold; font-size: 11px; }"
            "QTabBar::tab:selected { background: #FFFFFF; color: #006064; border-top: 3px solid #00838F; }"
        )
        self.dashboard_page = self._build_mikro_dashboard()
        self.workspace_tabs.addTab(self.dashboard_page, "Mikro Masaüstü")
        self.workspace_tabs.tabBar().setTabButton(0, QtWidgets.QTabBar.RightSide, None)
        splitter.addWidget(self.workspace_tabs)
        splitter.setStretchFactor(1, 1)
        root.addWidget(splitter, 1)

        from zirvepardus.ui.erp_forms.erp_ux_helpers import ErpFunctionKeyBar

        self.fkey_bar = ErpFunctionKeyBar(
            "MIKRO",
            [
                ("F4", "Yeni", lambda: self._dispatch_active("NEW")),
                ("F2", "Değiştir", lambda: self._dispatch_active("EDIT")),
                ("F3", "Ara", lambda: self._dispatch_active("FIND")),
                ("F5", "Yenile", lambda: self._dispatch_active("REFRESH")),
                ("F7", "Sil", lambda: self._dispatch_active("DELETE")),
                ("F8", "Föy", lambda: self._dispatch_active("FOY")),
                ("F10", "Menü Kodu", lambda: self._dispatch_active("MENU_CODE")),
                ("Ctrl+E", "Excel/CSV", self._export_active_table),
                ("Ctrl+P", "Yazdır/PDF", self._print_active_table),
                ("Esc", "Çıkış", self._close_active_tab),
            ],
            parent=self,
        )
        root.addWidget(self.fkey_bar)
        QtWidgets.QShortcut(QtGui.QKeySequence("F1"), self, self._open_kisayol_rehberi)
        QtWidgets.QShortcut(QtGui.QKeySequence("F2"), self, lambda: self._dispatch_active("EDIT"))
        QtWidgets.QShortcut(QtGui.QKeySequence("F3"), self, lambda: self._dispatch_active("FIND"))
        QtWidgets.QShortcut(QtGui.QKeySequence("Ctrl+F"), self, lambda: self._dispatch_active("FIND"))
        QtWidgets.QShortcut(QtGui.QKeySequence("F4"), self, lambda: self._dispatch_active("NEW"))
        QtWidgets.QShortcut(QtGui.QKeySequence("F5"), self, lambda: self._dispatch_active("REFRESH"))
        QtWidgets.QShortcut(QtGui.QKeySequence("F7"), self, lambda: self._dispatch_active("DELETE"))
        QtWidgets.QShortcut(QtGui.QKeySequence("F8"), self, lambda: self._dispatch_active("FOY"))
        QtWidgets.QShortcut(QtGui.QKeySequence("F10"), self, lambda: self._dispatch_active("MENU_CODE"))
        QtWidgets.QShortcut(QtGui.QKeySequence("Ctrl+E"), self, self._export_active_table)
        QtWidgets.QShortcut(QtGui.QKeySequence("Ctrl+P"), self, self._print_active_table)
        QtWidgets.QShortcut(QtGui.QKeySequence("Escape"), self, self._close_active_tab)

    def _build_menu_bar(self) -> None:
        mb = self.menuBar()
        mb.setStyleSheet(
            "QMenuBar { background: #ECEFF1; color: #263238; font-weight: bold; font-size: 11px; "
            "border-bottom: 1px solid #B0BEC5; padding: 2px 6px; } "
            "QMenuBar::item:selected { background: #00838F; color: #FFFFFF; }"
        )
        m_sis = mb.addMenu("Sistem")
        m_sis.addAction("501000 - Yeni Firma / Veri Tabanı Oluştur...", self._create_new_firma)
        m_sis.addAction("Veri Tabanı Değiştir", self._switch_firma)
        m_sis.addAction("501100 - Firma Tanıtım Kartı", lambda: self.open_module("firma_bilgileri"))
        m_sis.addAction("502100 - Toplu Excel/CSV Veri Aktarım", lambda: self.open_module("veri_aktarim"))
        m_sis.addAction("Excel / CSV Dışa Aktar [Ctrl+E]", self._export_active_table)
        m_sis.addAction("PDF / Baskı Önizleme [Ctrl+P]", self._print_active_table)
        m_sis.addSeparator()
        m_sis.addAction("Çıkış", self.close)

        m_stok = mb.addMenu("01 Stok")
        m_stok.addAction("011100 - Stok Tanıtım Kartları", lambda: self.open_module("stok"))
        m_stok.addAction("021100 - Üretim / BOM & Proje Kârlılığı", lambda: self.open_module("uretim_proje"))

        m_cari = mb.addMenu("04 Cari")
        m_cari.addAction("041110 - Cari Hesaplar", lambda: self.open_module("cari"))

        m_fat = mb.addMenu("06 Fatura")
        m_fat.addAction("061100 - Alış / Satış Faturası", lambda: self.open_module("fatura"))
        m_fat.addAction("062100 - İrsaliye & Sipariş Evrakı", lambda: self.open_module("irsaliye"))
        m_fat.addAction("065100 - Hızlı Satış (POS)", lambda: self.open_module("hizli_satis"))

        m_fin = mb.addMenu("07-08 Finans")
        m_fin.addAction("072100 - Kasa Makbuzları", lambda: self.open_module("kasa"))
        m_fin.addAction("074100 - Çek / Senet Bordroları", lambda: self.open_module("cek_senet"))
        m_fin.addAction("044100 - Yaşlandırma, Mutabakat & Kur", lambda: self.open_module("finans_analiz"))
        m_fin.addAction("082100 - Banka Havale Dekontları", lambda: self.open_module("banka"))

        m_muh = mb.addMenu("08 Muhasebe")
        m_muh.addAction("081000 - Muhasebe Fişi", lambda: self.open_module("genel_muhasebe"))
        m_muh.addAction("084000 - İşletme Defteri", lambda: self.open_module("isletme_defteri"))
        m_muh.addAction("085100 - Mali Tablolar & Mizan", lambda: self.open_module("genel_raporlar"))
        m_muh.addAction("087000 - Sabit Kıymetler", lambda: self.open_module("demirbas"))
        m_muh.addAction("088000 - Dönem Sonu 7/A & Kapanış", lambda: self.open_module("donem_sonu"))

        m_per = mb.addMenu("11 Personel")
        m_per.addAction("111100 - Personel Sicil & Bordro", lambda: self.open_module("personel_bordro"))

        m_dev = mb.addMenu("18-19 e-Devlet")
        m_dev.addAction("181000 - GİB e-Belge Merkezi", lambda: self.open_module("gib_ebelge"))
        m_dev.addAction("191000 - Vergi Beyannameleri", lambda: self.open_module("beyannameler"))
        m_dev.addAction("192000 - Mali Takvim (SMMM)", lambda: self.open_module("mali_takvim"))

        m_yrd = mb.addMenu("Yardım")
        m_yrd.addAction("Kısayollar ve Menü Kodları Rehberi", self._open_kisayol_rehberi)

    def _open_kisayol_rehberi(self) -> None:
        from zirvepardus.ui.erp_forms.erp_ux_helpers import ErpKisayolRehberiDialog

        ErpKisayolRehberiDialog(profil="MIKRO", parent=self).exec_()

    def _dispatch_active(self, action: str) -> None:
        if action == "MENU_CODE":
            self.txt_mikro_kod.setFocus()
            self.txt_mikro_kod.selectAll()
            return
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
        elif action == "FOY" and hasattr(w, "open_foy"):
            w.open_foy()

    def _export_active_table(self) -> str | None:
        w = self.workspace_tabs.currentWidget()
        if w is None:
            return None
        if hasattr(w, "export_csv"):
            return w.export_csv()
        if hasattr(w, "table"):
            from zirvepardus.ui.erp_forms.erp_ux_helpers import export_table_to_csv

            return export_table_to_csv(w.table, "mikro_rapor", parent=self)
        return None

    def _print_active_table(self, pdf_path: str | None = None) -> str | None:
        from zirvepardus.ui.erp_forms.erp_ux_helpers import export_table_to_pdf, preview_table_print

        w = self.workspace_tabs.currentWidget()
        if w is None:
            return None
        if hasattr(w, "export_pdf") and pdf_path:
            return w.export_pdf(file_path=pdf_path)
        tbl = getattr(w, "table", None)
        title = self.workspace_tabs.tabText(self.workspace_tabs.currentIndex()) or "Mikro Jump Raporu"
        if tbl is None and hasattr(w, "active_report_table"):
            tbl, title, summary = w.active_report_table()
        else:
            summary = ""
        if tbl is None:
            return None
        firma = self.repo.get_firma(self.firma_id) or {}
        if pdf_path:
            return export_table_to_pdf(
                tbl, title, default_name="mikro_rapor", firma_info=firma, profil="MIKRO",
                summary_text=summary, parent=self, file_path=pdf_path,
            )
        preview_table_print(tbl, title, firma_info=firma, profil="MIKRO", summary_text=summary, parent=self)
        return None

    def _close_active_tab(self) -> None:
        idx = self.workspace_tabs.currentIndex()
        if idx > 0:
            self._close_tab_by_index(idx)

    def _build_mikro_dashboard(self) -> QtWidgets.QWidget:
        scroll = QtWidgets.QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QtWidgets.QFrame.NoFrame)
        scroll.setStyleSheet("QScrollArea { background: #EFF5F5; border: none; }")

        w = QtWidgets.QWidget()
        w.setStyleSheet("background: #EFF5F5;")
        vl = QtWidgets.QVBoxLayout(w)
        vl.setContentsMargins(18, 16, 18, 16)
        vl.setSpacing(12)

        lbl = QtWidgets.QLabel("Mikro Jump / Fly v17 — Kontrol ve Menü Merkezi")
        lbl.setStyleSheet("font-size: 17px; font-weight: bold; color: #006064;")
        vl.addWidget(lbl)

        # Canlı Mikro Finansal KPI Kartları
        kpi_row = QtWidgets.QHBoxLayout()
        kpi_row.setSpacing(12)
        self._kpi_labels: dict[str, QtWidgets.QLabel] = {}
        for k_key, baslik, renk in [
            ("nakit", "KASA + BANKA MEVCUDU", "#006064"),
            ("satis", "DÖNEM NET SATIŞLARI", "#00838F"),
            ("kar", "DÖNEM NET KÂRI", "#2E7D32"),
            ("kart", "CARİ / STOK KARTLARI", "#37474F"),
        ]:
            card = QtWidgets.QFrame()
            card.setStyleSheet(
                f"QFrame {{ background: #FFFFFF; border: 1px solid #B2DFDB; border-top: 4px solid {renk}; border-radius: 5px; }}"
                "QLabel { background: transparent; border: none; }"
            )
            cl = QtWidgets.QVBoxLayout(card)
            cl.setContentsMargins(14, 10, 14, 10)
            lt = QtWidgets.QLabel(baslik)
            lt.setStyleSheet("font-size: 10.5px; font-weight: bold; color: #607D8B;")
            lv = QtWidgets.QLabel("0")
            lv.setStyleSheet(f"font-size: 19px; font-weight: bold; color: {renk};")
            cl.addWidget(lt)
            cl.addWidget(lv)
            self._kpi_labels[k_key] = lv
            kpi_row.addWidget(card)
        vl.addLayout(kpi_row)

        grp = QtWidgets.QGroupBox("Sık Kullanılan Mikro Menü Kodları")
        grp.setStyleSheet(
            "QGroupBox { background: #FFFFFF; border: 1px solid #B2DFDB; border-radius: 5px; "
            "margin-top: 8px; padding-top: 12px; font-weight: bold; color: #006064; }"
        )
        grid = QtWidgets.QGridLayout(grp)
        grid.setContentsMargins(14, 14, 14, 14)
        grid.setSpacing(10)
        cards = [
            ("041110", "Cari Hesap Kartları", "cari", 0, 0),
            ("011100", "Stok Tanıtım Kartları", "stok", 0, 1),
            ("061100", "Alış / Satış Faturaları", "fatura", 0, 2),
            ("085100", "Mali Tablolar / Mizan", "genel_raporlar", 0, 3),
            ("072100", "Kasa Tahsilat / Tediye", "kasa", 1, 0),
            ("082100", "Banka Havale Dekontları", "banka", 1, 1),
            ("081000", "Genel Muhasebe Fişleri", "genel_muhasebe", 1, 2),
            ("192000", "Mali Takvim (SMMM)", "mali_takvim", 1, 3),
        ]
        for col_idx in range(4):
            grid.setColumnStretch(col_idx, 1)
        for kod, ad, key, r, c in cards:
            btn = QtWidgets.QPushButton(f"[{kod}]\n{ad}")
            btn.setCursor(QtCore.Qt.PointingHandCursor)
            btn.setMinimumHeight(64)
            btn.setMinimumWidth(0)
            btn.setStyleSheet(
                "QPushButton { background: #FFFFFF; color: #263238; border: 1px solid #80CBC4; "
                "border-left: 5px solid #00838F; border-radius: 4px; text-align: left; padding: 8px 10px; font-weight: bold; font-size: 11px; }"
                "QPushButton:hover { background: #E0F2F1; }"
            )
            btn.clicked.connect(lambda _c=False, k=key: self.open_module(k))
            grid.addWidget(btn, r, c)
        vl.addWidget(grp)

        # Yönetici Kokpiti: Canlı Finansal Grafik + SMMM Akıllı Uyarılar
        from zirvepardus.ui.erp_forms.dashboard_widgets import ErpExecutiveChartCard, ErpSmartAlertsPanel

        exec_row = QtWidgets.QHBoxLayout()
        exec_row.setSpacing(12)
        self.dash_chart = ErpExecutiveChartCard(profil="MIKRO", parent=w)
        self.dash_alerts = ErpSmartAlertsPanel(self.open_module, profil="MIKRO", parent=w)
        exec_row.addWidget(self.dash_chart, 5)
        exec_row.addWidget(self.dash_alerts, 6)
        vl.addLayout(exec_row)

        grp_evr = QtWidgets.QGroupBox("Son İşlem Evrakları (Çift Tıkla Aç)")
        grp_evr.setStyleSheet(grp.styleSheet())
        ve = QtWidgets.QVBoxLayout(grp_evr)
        ve.setContentsMargins(10, 12, 10, 10)
        self.tbl_dash_evrak = QtWidgets.QTableWidget(0, 5)
        self.tbl_dash_evrak.setHorizontalHeaderLabels(
            ["Tarih", "Evrak No", "Modül / Tür", "Cari / Açıklama", "Tutar (TL)"]
        )
        self.tbl_dash_evrak.setStyleSheet(_MIKRO_TABLE_CSS)
        self.tbl_dash_evrak.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_dash_evrak.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_dash_evrak.setAlternatingRowColors(True)
        self.tbl_dash_evrak.verticalHeader().setVisible(False)
        self.tbl_dash_evrak.setMinimumHeight(190)
        ehh = self.tbl_dash_evrak.horizontalHeader()
        ehh.setSectionResizeMode(3, QtWidgets.QHeaderView.Stretch)
        self.tbl_dash_evrak.setColumnWidth(0, 90)
        self.tbl_dash_evrak.setColumnWidth(1, 115)
        self.tbl_dash_evrak.setColumnWidth(2, 140)
        self.tbl_dash_evrak.setColumnWidth(4, 125)
        self.tbl_dash_evrak.doubleClicked.connect(self._open_dash_evrak)
        ve.addWidget(self.tbl_dash_evrak)
        vl.addWidget(grp_evr, 1)

        scroll.setWidget(w)
        return scroll

    def _open_dash_evrak(self) -> None:
        r = self.tbl_dash_evrak.currentRow()
        if r < 0 or not self.tbl_dash_evrak.item(r, 0):
            return
        mod = self.tbl_dash_evrak.item(r, 0).data(QtCore.Qt.UserRole)
        if mod:
            self.open_module(str(mod))

    def _refresh_header(self) -> None:
        f = self.repo.get_firma(self.firma_id) or {}
        kod = f.get("kisa_kod", "")
        unvan = f.get("unvan", "")
        yil = f.get("donem_yili", 2026)
        self.setWindowTitle(f"MİKRO JUMP / FLY v17 — [{kod}] {unvan}")
        self.lbl_firma_info.setText(f"[{kod}] {unvan}  |  Mali Yıl: {yil}  |  Kullanıcı: {self.kullanici_adi}")
        self._refresh_dashboard()

    def _refresh_dashboard(self) -> None:
        kasa_b = sum(float(k.get("bakiye", 0.0)) for k in self.repo.list_kasalar(self.firma_id))
        banka_b = sum(float(b.get("bakiye", 0.0)) for b in self.repo.list_bankalar(self.firma_id))
        gt = self.repo.get_gelir_tablosu(self.firma_id)
        cariler = self.repo.list_cariler(self.firma_id)
        stoklar = self.repo.list_stoklar(self.firma_id)

        self._kpi_labels["nakit"].setText(f"{fmt_money(kasa_b + banka_b)} ₺")
        self._kpi_labels["satis"].setText(f"{fmt_money(gt.get('net_satislar', 0.0))} ₺")
        self._kpi_labels["kar"].setText(f"{fmt_money(gt.get('donem_net_kari', 0.0))} ₺")
        self._kpi_labels["kart"].setText(f"{len(cariler)} Cari / {len(stoklar)} Stok")

        evraklar: list[tuple[str, str, str, str, float, str]] = []
        for fat in self.repo.list_faturalar(self.firma_id)[:8]:
            evraklar.append((
                str(fat.get("tarih") or ""),
                str(fat.get("fatura_no") or ""),
                f"061100 • {fat.get('fatura_turu') or 'FATURA'}",
                str(fat.get("cari_unvan") or ""),
                float(fat.get("genel_toplam") or 0.0),
                "fatura",
            ))
        for fis in list(reversed(self.repo.list_muhasebe_fisleri(self.firma_id)))[:8]:
            evraklar.append((
                str(fis.get("tarih") or ""),
                f"#{fis.get('fis_no') or ''}",
                f"081000 • {fis.get('fis_turu') or 'MAHSUP'}",
                str(fis.get("aciklama") or ""),
                float(fis.get("toplam_borc") or 0.0),
                "genel_muhasebe",
            ))
        evraklar.sort(key=lambda x: x[0], reverse=True)
        evraklar = evraklar[:10]

        self.tbl_dash_evrak.setRowCount(len(evraklar))
        for i, (tar, no, tur, ack, tutar, mod_key) in enumerate(evraklar):
            vals = [tar, no, tur, ack, fmt_money(tutar)]
            for j, val in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(val)
                if j == 0:
                    it.setData(QtCore.Qt.UserRole, mod_key)
                if j == 4:
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                self.tbl_dash_evrak.setItem(i, j, it)
        if hasattr(self, "dash_chart"):
            self.dash_chart.refresh_from_repo(self.repo, self.firma_id)
        if hasattr(self, "dash_alerts"):
            self.dash_alerts.refresh_from_repo(self.repo, self.firma_id)

    def _on_code_entered(self) -> None:
        raw = self.txt_mikro_kod.text().strip()
        if not raw:
            return
        kod = raw.split()[0].split("-")[0].strip()
        local_map = {
            "011100": "stok",
            "012100": "stok_hareket",
            "014100": "stok_transfer",
            "015100": "stok_sayim",
            "021100": "uretim_proje",
            "041110": "cari",
            "041210": "cari_ekstre",
            "044100": "finans_analiz",
            "061100": "fatura",
            "062100": "irsaliye",
            "065100": "hizli_satis",
            "072100": "kasa",
            "074100": "cek_senet",
            "082100": "banka",
            "081000": "genel_muhasebe",
            "083000": "mizan_mali",
            "084000": "isletme_defteri",
            "085100": "genel_raporlar",
            "087000": "demirbas",
            "088000": "donem_sonu",
            "111100": "personel_bordro",
            "181000": "gib_ebelge",
            "191000": "beyannameler",
            "192000": "mali_takvim",
            "501000": "yeni_firma",
            "501100": "firma_bilgileri",
            "502100": "veri_aktarim",
        }
        key = local_map.get(kod) or find_module_by_mikro_code(kod) or kod.lower()
        self.open_module(key)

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
        elif module_key == "cari_ekstre":
            module_key = "cari"
        elif module_key == "stok_hareket":
            module_key = "stok"
            baslangic_sekme = 0
        elif module_key == "stok_transfer":
            module_key = "stok"
            baslangic_sekme = 2
        elif module_key == "stok_sayim":
            module_key = "stok"
            baslangic_sekme = 3

        if module_key == "yeni_firma":
            self._create_new_firma()
            return self.dashboard_page

        if module_key == "hizli_satis":
            from zirvepardus.ui.pos_entegrasyon_dialog import PosEntegrasyonDialog

            PosEntegrasyonDialog(self.repo, self.firma_id, parent=self, profil_kodu="MIKRO").exec_()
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
        if hasattr(w, "apply_erp_profile"):
            w.apply_erp_profile("MIKRO")

        titles = {
            "cari": "041110 - Cari Hesaplar",
            "stok": "011100 - Stok Kartları",
            "kasa": "072100 - Kasa Makbuzları",
            "banka": "082100 - Banka Dekontları",
            "fatura": "061100 - Faturalar",
            "irsaliye": "062100 - İrsaliye & Sipariş",
            "uretim_proje": "021100 - Üretim / BOM & Proje",
            "cek_senet": "074100 - Çek / Senet",
            "finans_analiz": "044100 - Yaşlandırma, Mutabakat & Kur",
            "genel_muhasebe": "081000 - Muhasebe Fişleri",
            "isletme_defteri": "084000 - İşletme Defteri",
            "demirbas": "087000 - Sabit Kıymetler",
            "personel_bordro": "111100 - Personel & Bordro",
            "gib_ebelge": "181000 - e-Belge",
            "beyannameler": "191000 - Beyannameler",
            "mali_takvim": "192000 - Mali Takvim",
            "veri_aktarim": "502100 - Excel / CSV Veri Aktarım",
            "donem_sonu": "088000 - Dönem Sonu 7/A & Kapanış",
            "genel_raporlar": "085100 - Mali Tablolar & Mizan",
            "firma_bilgileri": "501100 - Firma Tanıtım Kartı",
        }
        self._open_tabs[module_key] = w
        idx = self.workspace_tabs.addTab(w, titles.get(module_key, module_key))
        self.workspace_tabs.setCurrentIndex(idx)
        return w

    def _instantiate_module(self, key: str, close_cb: Callable[[], None], baslangic_sekme: int = 0) -> QtWidgets.QWidget:
        fid = self.firma_id
        if key == "cari":
            return MikroCariBrowser(self.repo, fid, close_cb, self)
        if key == "stok":
            from zirvepardus.ui.erp_forms.stok_depo_module import ErpStokYonetimWidget
            return ErpStokYonetimWidget(self.repo, fid, close_cb, profil="MIKRO", parent=self, baslangic_sekme=baslangic_sekme)
        if key == "kasa":
            return MikroKasaBrowser(self.repo, fid, close_cb, self)
        if key == "banka":
            return MikroBankaBrowser(self.repo, fid, close_cb, self)
        if key == "fatura":
            from zirvepardus.ui.erp_forms.mikro_modules import MikroFaturaBrowser
            return MikroFaturaBrowser(self.repo, fid, close_cb, self)
        if key == "irsaliye":
            from zirvepardus.ui.erp_forms.irsaliye_cek_modules import ErpIrsaliyeBrowser
            return ErpIrsaliyeBrowser(self.repo, fid, close_cb, profil="MIKRO", parent=self)
        if key == "uretim_proje":
            from zirvepardus.ui.erp_forms.uretim_proje_module import ErpUretimProjeWidget
            return ErpUretimProjeWidget(self.repo, fid, close_cb, profil="MIKRO", parent=self)
        if key == "cek_senet":
            from zirvepardus.ui.erp_forms.irsaliye_cek_modules import ErpCekSenetBrowser
            return ErpCekSenetBrowser(self.repo, fid, close_cb, profil="MIKRO", parent=self)
        if key == "finans_analiz":
            from zirvepardus.ui.erp_forms.finans_analiz_module import ErpFinansAnalizWidget
            return ErpFinansAnalizWidget(self.repo, fid, close_cb, profil="MIKRO", parent=self)
        if key == "genel_muhasebe":
            if baslangic_sekme == 0:
                from zirvepardus.ui.erp_forms.mikro_modules import MikroMuhasebeBrowser
                return MikroMuhasebeBrowser(self.repo, fid, close_cb, self)
            from zirvepardus.ui.erp_forms.mali_raporlar_module import ErpMaliRaporlarWidget
            return ErpMaliRaporlarWidget(
                self.repo, fid, close_cb, profil="MIKRO", baslangic_sekme=max(0, baslangic_sekme - 1), parent=self
            )
        if key == "isletme_defteri":
            from zirvepardus.ui.erp_forms.isletme_demirbas_modules import ErpIsletmeDefteriWidget
            return ErpIsletmeDefteriWidget(self.repo, fid, close_cb, profil="MIKRO", parent=self)
        if key == "demirbas":
            from zirvepardus.ui.erp_forms.isletme_demirbas_modules import ErpSabitKiymetBrowser
            return ErpSabitKiymetBrowser(self.repo, fid, close_cb, profil="MIKRO", parent=self)
        if key == "personel_bordro":
            from zirvepardus.ui.erp_forms.ik_edevlet_modules import ErpPersonelBordroWidget
            return ErpPersonelBordroWidget(self.repo, fid, close_cb, profil="MIKRO", parent=self)
        if key == "gib_ebelge":
            from zirvepardus.ui.erp_forms.ik_edevlet_modules import ErpGibEBelgeWidget
            return ErpGibEBelgeWidget(self.repo, fid, close_cb, profil="MIKRO", parent=self)
        if key == "beyannameler":
            from zirvepardus.ui.erp_forms.ik_edevlet_modules import ErpBeyannameMerkeziWidget
            return ErpBeyannameMerkeziWidget(self.repo, fid, close_cb, profil="MIKRO", parent=self)
        if key == "mali_takvim":
            from zirvepardus.ui.erp_forms.mali_takvim_module import ErpMaliTakvimWidget
            return ErpMaliTakvimWidget(self.repo, fid, close_cb, profil="MIKRO", parent=self)
        if key == "veri_aktarim":
            from zirvepardus.ui.erp_forms.donem_ve_aktarim_module import ErpVeriAktarimWidget
            return ErpVeriAktarimWidget(self.repo, fid, close_cb, profil="MIKRO", parent=self)
        if key == "donem_sonu":
            from zirvepardus.ui.erp_forms.donem_ve_aktarim_module import ErpDonemSonuWidget
            return ErpDonemSonuWidget(self.repo, fid, close_cb, profil="MIKRO", parent=self)
        if key == "genel_raporlar":
            from zirvepardus.ui.erp_forms.mali_raporlar_module import ErpMaliRaporlarWidget
            return ErpMaliRaporlarWidget(
                self.repo, fid, close_cb, profil="MIKRO", baslangic_sekme=0, parent=self
            )
        if key == "firma_bilgileri":
            from zirvepardus.ui.erp_forms.erp_ux_helpers import ErpFirmaBilgileriWidget
            return ErpFirmaBilgileriWidget(self.repo, fid, close_cb, profil="MIKRO", parent=self)
        raise ValueError(f"Desteklenmeyen Mikro modülü: {key}")

    def _create_new_firma(self) -> None:
        from zirvepardus.ui.erp_forms.erp_ux_helpers import ErpYeniFirmaDialog

        dlg = ErpYeniFirmaDialog(self.repo, profil="MIKRO", parent=self)
        if dlg.exec_() == QtWidgets.QDialog.Accepted and dlg.created_firma_id:
            self.firma_id = int(dlg.created_firma_id)
            while self.workspace_tabs.count() > 1:
                self._close_tab_by_index(1)
            self._refresh_header()

    def _switch_firma(self) -> None:
        dlg = MikroLoginDialog(self.repo, aktif_firma_id=self.firma_id, parent=self)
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
        if target == "LOGO_TIGER":
            if zirve_parent is not None and hasattr(zirve_parent, "launch_standalone_erp"):
                self.hide()
                zirve_parent.launch_standalone_erp("LOGO_TIGER")
                return
            from zirvepardus.apps.logo_tiger_app import launch_logo_tiger_app

            w = launch_logo_tiger_app(self.repo, firma_id=self.firma_id, kullanici_adi=self.kullanici_adi, quick=True)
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
        if hedef == "MIKRO":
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


def launch_mikro_app(
    repo: Repository,
    firma_id: int | None = None,
    kullanici_adi: str = "SERVER",
    quick: bool = False,
) -> MikroMainWindow | None:
    """Mikro Jump / Fly v17 bağımsız uygulamasını başlatır."""
    if firma_id is None:
        firmalar = repo.list_firmalar()
        if quick and firmalar:
            firma_id = int(firmalar[0]["id"])
        else:
            dlg = MikroLoginDialog(repo)
            if dlg.exec_() != QtWidgets.QDialog.Accepted or not dlg.secilen_firma_id:
                return None
            firma_id = int(dlg.secilen_firma_id)
            kullanici_adi = dlg.secilen_kullanici
    return MikroMainWindow(repo, firma_id=int(firma_id), kullanici_adi=kullanici_adi)


def main() -> int:
    from zirvepardus.config import get_db_path
    from zirvepardus.db.seed import ensure_seed_data
    from zirvepardus.theme import APP_STYLESHEET

    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication(sys.argv[:1])
    app.setStyle("Fusion")
    app.setStyleSheet(APP_STYLESHEET)

    repo = Repository(get_db_path())
    ensure_seed_data(repo)
    win = launch_mikro_app(repo)
    if win is None:
        repo.close()
        return 0
    win.show()
    rc = app.exec_()
    repo.close()
    return int(rc)


if __name__ == "__main__":
    raise SystemExit(main())
