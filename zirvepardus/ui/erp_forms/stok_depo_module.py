"""Logo Tiger 3 Enterprise ve Mikro Jump/Fly v17 için uçtan uca Stok, Depo, Transfer ve Sayım (011100-015100) modülü."""

from __future__ import annotations

from typing import Any, Callable

from PyQt5 import QtCore, QtGui, QtWidgets

from zirvepardus.db.repository import Repository, fmt_money
from zirvepardus.ui.erp_forms.irsaliye_cek_modules import (
    _erp_browser_banner,
    _erp_btn,
    _erp_kpi_strip,
    _erp_table_css,
)
from zirvepardus.ui.erp_forms.pickers import _theme_colors


class ErpStokYonetimWidget(QtWidgets.QWidget):
    """Logo Tiger 3 ve Mikro Jump için 4 sekmeli Stok, Depo, Depolar Arası Transfer ve Sayım Merkezi."""

    veri_degisti = QtCore.pyqtSignal()

    def __init__(
        self,
        repo: Repository,
        firma_id: int,
        close_cb: Callable[[], None],
        profil: str = "LOGO_TIGER",
        parent: QtWidgets.QWidget | None = None,
        baslangic_sekme: int = 0,
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.close_cb = close_cb
        self.profil = profil
        self.is_mikro = profil == "MIKRO"
        hdr_bg, acc_col, _, light_bg = _theme_colors(profil)
        self._hdr_bg = hdr_bg
        self._acc_col = acc_col
        self._light_bg = light_bg

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(8)

        # Üst filtre (arama + depo)
        right_w = QtWidgets.QWidget()
        rl = QtWidgets.QHBoxLayout(right_w)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.setSpacing(6)
        self.txt_ara = QtWidgets.QLineEdit()
        self.txt_ara.setPlaceholderText("Stok kodu, barkod veya ad ara...")
        self.txt_ara.setMinimumWidth(205)
        self.txt_ara.textChanged.connect(self.refresh_stoklar)
        self.cmb_depo = QtWidgets.QComboBox()
        self.cmb_depo.setMinimumWidth(145)
        self.cmb_depo.currentIndexChanged.connect(self.refresh_stoklar)
        self.cmb_stok_durum = QtWidgets.QComboBox()
        for s_lbl, s_val in [("Tüm Stoklar", ""), ("Stokta Var", "STOKTA"), ("Kritik / Biten", "KRITIK")]:
            self.cmb_stok_durum.addItem(s_lbl, s_val)
        self.cmb_stok_durum.currentIndexChanged.connect(self.refresh_stoklar)
        rl.addWidget(self.txt_ara)
        rl.addWidget(self.cmb_depo)
        rl.addWidget(self.cmb_stok_durum)

        baslik = (
            "Stok Kartları, Depolar, Transfer ve Sayım Yönetimi"
            if self.is_mikro
            else "Malzemeler (TM), Depolar, Transfer ve Sayım Yönetimi"
        )
        root.addWidget(_erp_browser_banner(profil, "011100", baslik, right_w))

        kpi_row, self._stok_kpi = _erp_kpi_strip(
            [
                ("kart_adedi", "TOPLAM STOK KARTI", self._hdr_bg),
                ("toplam_miktar", "TOPLAM FİZİKİ MİKTAR", self._acc_col),
                ("envanter_degeri", "ENVANTER DEĞERİ (MALİYET)", "#0F766E"),
                ("kritik_stok", "KRİTİK / BİTEN STOK", "#B91C1C"),
            ]
        )
        root.addLayout(kpi_row)

        self.tabs = QtWidgets.QTabWidget()
        self.tabs.setStyleSheet(
            "QTabBar::tab { background: #E2E8F0; color: #1E293B; padding: 7px 14px; "
            "font-weight: bold; font-size: 11px; min-width: 130px; } "
            f"QTabBar::tab:selected {{ background: #FFFFFF; color: {hdr_bg}; border-top: 3px solid {acc_col}; }}"
        )

        self.tabs.addTab(self._build_kartlar_tab(), "Stok / Malzeme Kartları")
        self.tabs.addTab(self._build_depolar_tab(), "Depolar ve Depo Envanteri")
        self.tabs.addTab(self._build_transfer_tab(), "Depolar Arası Transfer (014100)")
        self.tabs.addTab(self._build_sayim_tab(), "Stok Sayım Fişi (015100)")
        if 0 <= baslangic_sekme < self.tabs.count():
            self.tabs.setCurrentIndex(baslangic_sekme)
        root.addWidget(self.tabs, 1)

        self.lbl_ozet = QtWidgets.QLabel("Stok ve envanter özetleri yükleniyor...")
        self.lbl_ozet.setStyleSheet(
            f"background: {light_bg}; border: 1px solid #CBD5E1; border-left: 4px solid {acc_col}; "
            f"padding: 6px 12px; font-weight: bold; font-size: 11px; color: {hdr_bg};"
        )
        root.addWidget(self.lbl_ozet)

        act = QtWidgets.QHBoxLayout()
        btn_yeni = _erp_btn("F4 • Yeni Stok Kartı" if self.is_mikro else "Yeni Malzeme [Ins]", profil, accent=True)
        btn_duz = _erp_btn("Değiştir [F2]", profil)
        btn_foy = _erp_btn("F8 • Hareket Föyü" if self.is_mikro else "Hareketler [F8]", profil)
        btn_sil = _erp_btn("Sil", profil)
        btn_pdf = _erp_btn("PDF / Yazdır [Ctrl+P]", profil)
        btn_csv = _erp_btn("Excel / CSV [Ctrl+E]", profil)
        btn_yen = _erp_btn("Yenile [F5]", profil)
        btn_kpt = _erp_btn("ESC • Çıkış" if self.is_mikro else "Kapat [Esc]", profil)

        btn_yeni.clicked.connect(self._new_stok)
        btn_duz.clicked.connect(self._edit_selected)
        btn_foy.clicked.connect(self._open_foy)
        btn_sil.clicked.connect(self._delete_selected)
        btn_pdf.clicked.connect(lambda: self.export_pdf())
        btn_csv.clicked.connect(lambda: self.export_csv())
        btn_yen.clicked.connect(self.refresh_all)
        btn_kpt.clicked.connect(self.close_cb)

        for b in (btn_yeni, btn_duz, btn_foy, btn_sil, btn_pdf, btn_csv, btn_yen):
            act.addWidget(b)
        act.addStretch(1)
        act.addWidget(btn_kpt)
        root.addLayout(act)

        QtWidgets.QShortcut(QtGui.QKeySequence("F5"), self, self.refresh_all)
        QtWidgets.QShortcut(QtGui.QKeySequence("F2"), self, self._edit_selected)
        QtWidgets.QShortcut(QtGui.QKeySequence("F8"), self, self._open_foy)
        QtWidgets.QShortcut(QtGui.QKeySequence("Ctrl+P"), self, self.export_pdf)
        QtWidgets.QShortcut(QtGui.QKeySequence("Ctrl+E"), self, self.export_csv)
        QtWidgets.QShortcut(QtGui.QKeySequence("Escape"), self, self.close_cb)
        self.refresh_all()

    # --- Sekme Oluşturucular ---

    def _build_kartlar_tab(self) -> QtWidgets.QWidget:
        w = QtWidgets.QWidget()
        v = QtWidgets.QVBoxLayout(w)
        v.setContentsMargins(6, 8, 6, 6)
        v.setSpacing(6)

        self.table = QtWidgets.QTableWidget(0, 8)
        self.table.setHorizontalHeaderLabels(
            ["Kod", "Barkod", "Stok / Malzeme Adı", "Birim", "KDV %", "Alış Fiyatı", "Satış Fiyatı", "Mevcut Miktar"]
        )
        self.table.setStyleSheet(_erp_table_css(self.profil))
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(2, QtWidgets.QHeaderView.Stretch)
        for c, width in ((0, 95), (1, 115), (3, 70), (4, 65), (5, 110), (6, 110), (7, 110)):
            self.table.setColumnWidth(c, width)
        self.table.doubleClicked.connect(self._edit_selected)
        self.table.itemSelectionChanged.connect(self._refresh_selected_stok_depolar)
        v.addWidget(self.table, 1)
        return w

    def _build_depolar_tab(self) -> QtWidgets.QWidget:
        w = QtWidgets.QWidget()
        v = QtWidgets.QVBoxLayout(w)
        v.setContentsMargins(8, 8, 8, 8)
        v.setSpacing(8)

        frm = QtWidgets.QHBoxLayout()
        frm.addWidget(QtWidgets.QLabel("Depo Kodu:"))
        self.txt_depo_kod = QtWidgets.QLineEdit()
        self.txt_depo_kod.setPlaceholderText("SUBE-01")
        self.txt_depo_kod.setMaximumWidth(120)
        frm.addWidget(self.txt_depo_kod)

        frm.addWidget(QtWidgets.QLabel("Depo Adı:"))
        self.txt_depo_ad = QtWidgets.QLineEdit()
        self.txt_depo_ad.setPlaceholderText("Ankara Şube Deposu...")
        frm.addWidget(self.txt_depo_ad, 1)

        frm.addWidget(QtWidgets.QLabel("Yetkili:"))
        self.txt_depo_yetkili = QtWidgets.QLineEdit()
        self.txt_depo_yetkili.setMaximumWidth(150)
        frm.addWidget(self.txt_depo_yetkili)

        btn_add_depo = _erp_btn("+ Yeni Depo Kaydet", self.profil, accent=True)
        btn_add_depo.clicked.connect(self.save_depo)
        frm.addWidget(btn_add_depo)
        v.addLayout(frm)

        splitter = QtWidgets.QSplitter(QtCore.Qt.Horizontal)

        self.tbl_depolar = QtWidgets.QTableWidget(0, 5)
        self.tbl_depolar.setHorizontalHeaderLabels(["Depo Kodu", "Depo Adı", "Yetkili", "Çeşit", "Toplam Miktar"])
        self.tbl_depolar.setStyleSheet(_erp_table_css(self.profil))
        self.tbl_depolar.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_depolar.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_depolar.verticalHeader().setVisible(False)
        self.tbl_depolar.horizontalHeader().setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
        splitter.addWidget(self.tbl_depolar)

        self.tbl_stok_depo_durum = QtWidgets.QTableWidget(0, 5)
        self.tbl_stok_depo_durum.setHorizontalHeaderLabels(["Depo Kodu", "Depo Adı", "Giriş", "Çıkış", "Mevcut"])
        self.tbl_stok_depo_durum.setStyleSheet(_erp_table_css(self.profil))
        self.tbl_stok_depo_durum.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_stok_depo_durum.verticalHeader().setVisible(False)
        self.tbl_stok_depo_durum.horizontalHeader().setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
        splitter.addWidget(self.tbl_stok_depo_durum)
        splitter.setSizes([520, 480])
        v.addWidget(splitter, 1)
        return w

    def _build_transfer_tab(self) -> QtWidgets.QWidget:
        w = QtWidgets.QWidget()
        v = QtWidgets.QVBoxLayout(w)
        v.setContentsMargins(12, 12, 12, 12)
        v.setSpacing(10)

        grp = QtWidgets.QGroupBox("Depolar Arası Stok Transfer Fişi (014100)")
        grp.setStyleSheet(
            f"QGroupBox {{ background: #FFFFFF; border: 1px solid #CBD5E1; border-radius: 4px; "
            f"margin-top: 8px; padding-top: 12px; font-weight: bold; color: {self._hdr_bg}; }}"
        )
        g = QtWidgets.QGridLayout(grp)
        g.setContentsMargins(14, 14, 14, 14)
        g.setSpacing(8)

        self.txt_tr_no = QtWidgets.QLineEdit("TRF-2026-001")
        self.dt_tr_tar = QtWidgets.QDateEdit(QtCore.QDate.currentDate())
        self.dt_tr_tar.setCalendarPopup(True)
        self.dt_tr_tar.setDisplayFormat("yyyy-MM-dd")
        self.cmb_tr_cikis = QtWidgets.QComboBox()
        self.cmb_tr_giris = QtWidgets.QComboBox()
        self.cmb_tr_stok = QtWidgets.QComboBox()
        self.spn_tr_miktar = QtWidgets.QDoubleSpinBox()
        self.spn_tr_miktar.setRange(0.01, 9_999_999.0)
        self.spn_tr_miktar.setDecimals(2)
        self.spn_tr_miktar.setValue(1.0)
        self.txt_tr_ack = QtWidgets.QLineEdit("Depolar arası sevkiyat")

        g.addWidget(QtWidgets.QLabel("Transfer Fiş No:"), 0, 0)
        g.addWidget(self.txt_tr_no, 0, 1)
        g.addWidget(QtWidgets.QLabel("Tarih:"), 0, 2)
        g.addWidget(self.dt_tr_tar, 0, 3)

        g.addWidget(QtWidgets.QLabel("Çıkış Deposu:"), 1, 0)
        g.addWidget(self.cmb_tr_cikis, 1, 1)
        g.addWidget(QtWidgets.QLabel("Giriş (Hedef) Deposu:"), 1, 2)
        g.addWidget(self.cmb_tr_giris, 1, 3)

        g.addWidget(QtWidgets.QLabel("Stok / Malzeme:"), 2, 0)
        g.addWidget(self.cmb_tr_stok, 2, 1, 1, 2)
        g.addWidget(self.spn_tr_miktar, 2, 3)

        g.addWidget(QtWidgets.QLabel("Açıklama:"), 3, 0)
        g.addWidget(self.txt_tr_ack, 3, 1, 1, 3)

        v.addWidget(grp)
        hb = QtWidgets.QHBoxLayout()
        btn_tr = _erp_btn("Transferi Kaydet", self.profil, accent=True)
        btn_tr.clicked.connect(self.save_transfer)
        hb.addWidget(btn_tr)
        hb.addStretch(1)
        v.addLayout(hb)
        v.addStretch(1)
        return w

    def _build_sayim_tab(self) -> QtWidgets.QWidget:
        w = QtWidgets.QWidget()
        v = QtWidgets.QVBoxLayout(w)
        v.setContentsMargins(8, 8, 8, 8)
        v.setSpacing(8)

        frm = QtWidgets.QHBoxLayout()
        frm.addWidget(QtWidgets.QLabel("Sayım No:"))
        self.txt_say_no = QtWidgets.QLineEdit("SAY-2026-001")
        self.txt_say_no.setMaximumWidth(120)
        frm.addWidget(self.txt_say_no)

        frm.addWidget(QtWidgets.QLabel("Depo:"))
        self.cmb_say_depo = QtWidgets.QComboBox()
        frm.addWidget(self.cmb_say_depo)

        frm.addWidget(QtWidgets.QLabel("Stok:"))
        self.cmb_say_stok = QtWidgets.QComboBox()
        frm.addWidget(self.cmb_say_stok, 1)

        frm.addWidget(QtWidgets.QLabel("Fiili Sayım:"))
        self.spn_say_miktar = QtWidgets.QDoubleSpinBox()
        self.spn_say_miktar.setRange(0.0, 9_999_999.0)
        self.spn_say_miktar.setDecimals(2)
        self.spn_say_miktar.setValue(5.0)
        frm.addWidget(self.spn_say_miktar)

        btn_say = _erp_btn("Sayım Fişini Kaydet", self.profil, accent=True)
        btn_say.clicked.connect(self.save_sayim)
        frm.addWidget(btn_say)
        v.addLayout(frm)

        self.tbl_sayim = QtWidgets.QTableWidget(0, 7)
        self.tbl_sayim.setHorizontalHeaderLabels(
            ["Tarih", "Sayım No", "Depo", "Stok Kodu", "Stok Adı", "Sayım Miktarı", "Fark"]
        )
        self.tbl_sayim.setStyleSheet(_erp_table_css(self.profil))
        self.tbl_sayim.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_sayim.verticalHeader().setVisible(False)
        self.tbl_sayim.horizontalHeader().setSectionResizeMode(4, QtWidgets.QHeaderView.Stretch)
        v.addWidget(self.tbl_sayim, 1)
        return w

    # --- Aksiyonlar ---

    def _selected_stok_id(self) -> int | None:
        r = self.table.currentRow()
        if r < 0 or not self.table.item(r, 0):
            return None
        sid = self.table.item(r, 0).data(QtCore.Qt.UserRole)
        return int(sid) if sid else None

    def _new_stok(self) -> None:
        if self.is_mikro:
            from zirvepardus.ui.erp_forms.mikro_forms import MikroStokKartForm

            dlg = MikroStokKartForm(self.repo, self.firma_id, parent=self)
        else:
            from zirvepardus.ui.erp_forms.logo_tiger_forms import LogoStokKartForm

            dlg = LogoStokKartForm(self.repo, self.firma_id, parent=self)
        if dlg.exec_() == QtWidgets.QDialog.Accepted:
            self.refresh_all()
            self.veri_degisti.emit()

    def _edit_selected(self) -> None:
        sid = self._selected_stok_id()
        if not sid:
            return
        if self.is_mikro:
            from zirvepardus.ui.erp_forms.mikro_forms import MikroStokKartForm

            dlg = MikroStokKartForm(self.repo, self.firma_id, stok_id=sid, parent=self)
        else:
            from zirvepardus.ui.erp_forms.logo_tiger_forms import LogoStokKartForm

            dlg = LogoStokKartForm(self.repo, self.firma_id, stok_id=sid, parent=self)
        if dlg.exec_() == QtWidgets.QDialog.Accepted:
            self.refresh_all()
            self.veri_degisti.emit()

    def _open_foy(self) -> None:
        sid = self._selected_stok_id()
        if not sid:
            if self.table.rowCount() == 0 or not self.table.item(0, 0):
                return
            sid = int(self.table.item(0, 0).data(QtCore.Qt.UserRole))
        from zirvepardus.ui.erp_forms.foy_dialogs import ErpStokFoyDialog

        ErpStokFoyDialog(self.repo, self.firma_id, sid, profil=self.profil, parent=self).exec_()

    def _delete_selected(self) -> None:
        sid = self._selected_stok_id()
        if sid:
            self.repo.delete_stok(sid)
            self.refresh_all()
            self.veri_degisti.emit()

    def save_depo(self) -> int | None:
        kod = self.txt_depo_kod.text().strip().upper()
        ad = self.txt_depo_ad.text().strip()
        if not kod or not ad:
            return None
        did = self.repo.upsert_depo(
            self.firma_id,
            kod=kod,
            ad=ad,
            yetkili=self.txt_depo_yetkili.text().strip(),
        )
        self.txt_depo_kod.clear()
        self.txt_depo_ad.clear()
        self.refresh_all()
        self.veri_degisti.emit()
        return did

    def save_transfer(self) -> int | None:
        cikis = str(self.cmb_tr_cikis.currentData() or "")
        giris = str(self.cmb_tr_giris.currentData() or "")
        sid = self.cmb_tr_stok.currentData()
        if not cikis or not giris or not sid:
            return None
        try:
            tid = self.repo.save_depo_transfer(
                self.firma_id,
                belge_no=self.txt_tr_no.text().strip() or "TRF-001",
                tarih=self.dt_tr_tar.date().toString("yyyy-MM-dd"),
                cikis_depo=cikis,
                giris_depo=giris,
                stok_id=int(sid),
                miktar=float(self.spn_tr_miktar.value()),
                aciklama=self.txt_tr_ack.text().strip(),
            )
        except Exception as exc:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Transfer Hatası", str(exc))
            return None
        self.refresh_all()
        self.veri_degisti.emit()
        if QtWidgets.QApplication.platformName() != "offscreen":
            QtWidgets.QMessageBox.information(self, "Transfer Kaydedildi", f"{cikis} → {giris} stok transferi tamamlandı.")
        return tid

    def save_sayim(self) -> dict[str, Any] | None:
        depo_kod = str(self.cmb_say_depo.currentData() or "MERKEZ")
        sid = self.cmb_say_stok.currentData()
        if not sid:
            return None
        res = self.repo.save_stok_sayim_fisi(
            self.firma_id,
            sayim_no=self.txt_say_no.text().strip() or "SAY-001",
            tarih=QtCore.QDate.currentDate().toString("yyyy-MM-dd"),
            depo_kodu=depo_kod,
            stok_id=int(sid),
            sayim_miktari=float(self.spn_say_miktar.value()),
            aciklama="ERP Sayım Fişi",
        )
        self.refresh_all()
        self.veri_degisti.emit()
        return res

    # --- Veri Yenileme ---

    def refresh_stoklar(self) -> None:
        depo_kod = self.cmb_depo.currentData()
        rows = self.repo.list_stoklar(
            self.firma_id,
            arama=self.txt_ara.text().strip(),
            depo_kodu=str(depo_kod) if depo_kod else None,
        )
        durum_f = str(self.cmb_stok_durum.currentData() or "") if hasattr(self, "cmb_stok_durum") else ""
        if durum_f == "STOKTA":
            rows = [s for s in rows if float(s.get("mevcut_miktar") or 0.0) > 0.004]
        elif durum_f == "KRITIK":
            rows = [
                s
                for s in rows
                if float(s.get("mevcut_miktar") or 0.0) <= 0.004
                or (float(s.get("kritik_miktar") or 0.0) > 0 and float(s.get("mevcut_miktar") or 0.0) <= float(s.get("kritik_miktar") or 0.0))
            ]
        bold_font = QtGui.QFont()
        bold_font.setBold(True)
        kritik_fg = QtGui.QColor("#B91C1C")

        self.table.setSortingEnabled(False)
        self.table.setRowCount(len(rows))
        tot_mik = tot_val = 0.0
        kritik_say = 0
        for i, s in enumerate(rows):
            mevcut = float(s.get("mevcut_miktar") or 0.0)
            alis = float(s.get("alis_fiyati") or 0.0)
            krit = float(s.get("kritik_miktar") or 0.0)
            env = float(s.get("envanter_tutari") if s.get("envanter_tutari") is not None else mevcut * alis)
            tot_mik += mevcut
            tot_val += env
            is_krit = mevcut <= 0.004 or (krit > 0 and mevcut <= krit)
            if is_krit:
                kritik_say += 1

            vals = [
                str(s.get("kod") or ""),
                str(s.get("barkod") or ""),
                str(s.get("ad") or ""),
                str(s.get("birim") or "Adet"),
                f"%{float(s.get('kdv_orani') or 20.0):.0f}",
                fmt_money(alis),
                fmt_money(s.get("satis_fiyati") or 0.0),
                fmt_money(mevcut),
            ]
            for j, v in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(v)
                if j == 0:
                    it.setData(QtCore.Qt.UserRole, int(s["id"]))
                if j >= 4:
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                if is_krit and j in (0, 2, 7):
                    it.setFont(bold_font)
                    it.setForeground(kritik_fg)
                self.table.setItem(i, j, it)
        self.table.setSortingEnabled(True)

        self._stok_kpi["kart_adedi"].setText(f"{len(rows)} Kart")
        self._stok_kpi["toplam_miktar"].setText(f"{fmt_money(tot_mik)}")
        self._stok_kpi["envanter_degeri"].setText(f"{fmt_money(tot_val)} ₺")
        self._stok_kpi["kritik_stok"].setText(f"{kritik_say} Kart")
        self.lbl_ozet.setText(
            f"Stok Kartı: {len(rows)}  |  Toplam Fiziki Miktar: {fmt_money(tot_mik)}  |  "
            f"Envanter Maliyeti: {fmt_money(tot_val)} ₺  |  Kritik Stok: {kritik_say}"
        )
        self._refresh_selected_stok_depolar()

    def _refresh_selected_stok_depolar(self) -> None:
        sid = self._selected_stok_id()
        if not sid and self.table.rowCount() > 0 and self.table.item(0, 0):
            sid = int(self.table.item(0, 0).data(QtCore.Qt.UserRole))
        if not sid:
            self.tbl_stok_depo_durum.setRowCount(0)
            return
        durumlar = self.repo.get_stok_depo_durumu(self.firma_id, sid)
        self.tbl_stok_depo_durum.setRowCount(len(durumlar))
        for i, d in enumerate(durumlar):
            vals = [
                str(d.get("depo_kodu") or ""),
                str(d.get("depo_adi") or ""),
                fmt_money(d.get("giris_miktar") or 0.0),
                fmt_money(d.get("cikis_miktar") or 0.0),
                fmt_money(d.get("mevcut_miktar") or 0.0),
            ]
            for j, v in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(v)
                if j >= 2:
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                self.tbl_stok_depo_durum.setItem(i, j, it)

    def refresh_all(self) -> None:
        depolar = self.repo.list_depolar(self.firma_id)
        stoklar = self.repo.list_stoklar(self.firma_id)

        # Depo combo kutularını güncelle
        cur_flt = self.cmb_depo.currentData()
        self.cmb_depo.blockSignals(True)
        self.cmb_depo.clear()
        self.cmb_depo.addItem("Tüm Depolar", None)
        for d in depolar:
            self.cmb_depo.addItem(f"[{d['kod']}] {d['ad']}", d["kod"])
        idx = self.cmb_depo.findData(cur_flt)
        if idx >= 0:
            self.cmb_depo.setCurrentIndex(idx)
        self.cmb_depo.blockSignals(False)

        for cmb in (self.cmb_tr_cikis, self.cmb_tr_giris, self.cmb_say_depo):
            cur = cmb.currentData()
            cmb.clear()
            for d in depolar:
                cmb.addItem(f"[{d['kod']}] {d['ad']}", d["kod"])
            ix = cmb.findData(cur)
            if ix >= 0:
                cmb.setCurrentIndex(ix)
        if self.cmb_tr_giris.count() > 1 and self.cmb_tr_giris.currentIndex() == self.cmb_tr_cikis.currentIndex():
            self.cmb_tr_giris.setCurrentIndex(1)

        for cmb in (self.cmb_tr_stok, self.cmb_say_stok):
            cur = cmb.currentData()
            cmb.clear()
            for s in stoklar:
                cmb.addItem(f"[{s['kod']}] {s['ad']}", int(s["id"]))
            ix = cmb.findData(cur)
            if ix >= 0:
                cmb.setCurrentIndex(ix)

        # Depolar tablosu
        self.tbl_depolar.setRowCount(len(depolar))
        for i, d in enumerate(depolar):
            vals = [
                str(d.get("kod") or ""),
                str(d.get("ad") or ""),
                str(d.get("yetkili") or ""),
                str(d.get("urun_cesit_sayisi") or 0),
                fmt_money(d.get("toplam_stok_miktari") or 0.0),
            ]
            for j, v in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(v)
                if j >= 3:
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                self.tbl_depolar.setItem(i, j, it)

        # Sayım geçmişi tablosu
        sayimlar = self.repo.list_stok_sayim_fisleri(self.firma_id)
        self.tbl_sayim.setRowCount(len(sayimlar))
        for i, sy in enumerate(sayimlar):
            vals = [
                str(sy.get("tarih") or ""),
                str(sy.get("sayim_no") or ""),
                str(sy.get("depo_kodu") or ""),
                str(sy.get("stok_kodu") or ""),
                str(sy.get("stok_adi") or ""),
                fmt_money(sy.get("sayim_miktari") or 0.0),
                fmt_money(sy.get("fark_miktari") or 0.0),
            ]
            for j, v in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(v)
                if j >= 5:
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                self.tbl_sayim.setItem(i, j, it)

        self.refresh_stoklar()

    def export_pdf(self, file_path: str | None = None) -> str | None:
        from zirvepardus.ui.erp_forms.erp_ux_helpers import export_table_to_pdf

        firma = self.repo.get_firma(self.firma_id) or {}
        idx = self.tabs.currentIndex()
        tbl_map = {
            0: (self.table, "Stok / Malzeme Envanter Listesi", "stok_listesi"),
            1: (self.tbl_depolar, "Depolar ve Envanter Durumu", "depo_listesi"),
            3: (self.tbl_sayim, "Stok Sayım Fişleri", "stok_sayim"),
        }
        tbl, baslik, ad = tbl_map.get(idx, (self.table, "Stok / Malzeme Envanter Listesi", "stok_listesi"))
        kpis = [
            ("Stok Kartı", self._stok_kpi["kart_adedi"].text()),
            ("Fiziki Miktar", self._stok_kpi["toplam_miktar"].text()),
            ("Envanter Değeri", self._stok_kpi["envanter_degeri"].text()),
            ("Kritik Stok", self._stok_kpi["kritik_stok"].text()),
        ]
        return export_table_to_pdf(
            tbl,
            baslik,
            default_name=ad,
            firma_info=firma,
            profil=self.profil,
            summary_text=self.lbl_ozet.text(),
            kpis=kpis,
            include_signature=True,
            parent=self,
            file_path=file_path,
        )

    def export_csv(self, file_path: str | None = None) -> str | None:
        from zirvepardus.ui.erp_forms.erp_ux_helpers import export_table_to_csv

        idx = self.tabs.currentIndex()
        tbl = self.tbl_depolar if idx == 1 else (self.tbl_sayim if idx == 3 else self.table)
        ad = "depolar" if idx == 1 else ("stok_sayim" if idx == 3 else "stok_listesi")
        return export_table_to_csv(tbl, default_name=ad, parent=self, file_path=file_path)
