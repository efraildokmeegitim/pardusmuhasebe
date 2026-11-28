"""Logo Tiger 3 Enterprise ve Mikro Jump/Fly v17 için yerel Mali Tablolar & Raporlar modülü.

Zirve Finansman bileşenlerini içermez; Mizan (085100), Muavin Defter (085200),
Gelir Tablosu ve Bilanço (085300) ekranlarını aktif ERP temasına göre sunar.
"""

from __future__ import annotations

from datetime import datetime
import hashlib
from pathlib import Path
from typing import Any, Callable
from xml.sax.saxutils import escape

from PyQt5 import QtCore, QtGui, QtWidgets

from zirvepardus.db.repository import Repository, fmt_money
from zirvepardus.ui.erp_forms.irsaliye_cek_modules import _erp_btn, _erp_kpi_strip, _erp_table_css
from zirvepardus.ui.erp_forms.pickers import _theme_colors


class ErpMaliRaporlarWidget(QtWidgets.QWidget):
    """Logo Tiger 3 ve Mikro Jump için bağımsız Mizan, Muavin, Gelir Tablosu ve Bilanço ekranı."""

    veri_degisti = QtCore.pyqtSignal()

    def __init__(
        self,
        repo: Repository,
        firma_id: int,
        close_cb: Callable[[], None],
        profil: str = "LOGO_TIGER",
        baslangic_sekme: int = 0,
        parent: QtWidgets.QWidget | None = None,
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

        firma = self.repo.get_firma(self.firma_id) or {}
        self._yil = int(firma.get("donem_yili") or QtCore.QDate.currentDate().year())

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(8)

        # Üst ERP rozeti + başlık banner'ı
        self.banner = QtWidgets.QFrame()
        self.banner.setStyleSheet(
            f"QFrame {{ background: {light_bg}; border: 1px solid #CBD5E1; "
            f"border-left: 4px solid {acc_col}; border-radius: 3px; }} "
            "QLabel { background: transparent; border: none; }"
        )
        bl = QtWidgets.QHBoxLayout(self.banner)
        bl.setContentsMargins(10, 6, 10, 6)
        self.lbl_badge = QtWidgets.QLabel("MİKRO 085100" if self.is_mikro else "LOGO TIGER 3")
        self.lbl_badge.setStyleSheet(
            f"background: {hdr_bg}; color: #FFFFFF; font-weight: bold; font-size: 10px; "
            "padding: 3px 9px; border-radius: 3px;"
        )
        self.lbl_banner_title = QtWidgets.QLabel("Genel Muhasebe Mali Tablolar & Raporlar")
        self.lbl_banner_title.setStyleSheet(f"color: {hdr_bg}; font-weight: bold; font-size: 12px;")
        bl.addWidget(self.lbl_badge)
        bl.addWidget(self.lbl_banner_title)
        bl.addStretch(1)
        root.addWidget(self.banner)

        # 4 Sekmeli Mali Tablolar QTabWidget
        self.tabs = QtWidgets.QTabWidget()
        self.tabs.setStyleSheet(
            "QTabBar::tab { background: #E2E8F0; color: #1E293B; padding: 7px 18px; "
            "font-weight: bold; font-size: 11px; min-width: 125px; } "
            f"QTabBar::tab:selected {{ background: #FFFFFF; color: {hdr_bg}; border-top: 3px solid {acc_col}; }}"
        )

        self.tab_mizan = self._build_mizan_tab()
        self.tab_muavin = self._build_muavin_tab()
        self.tab_gelir = self._build_gelir_tab()
        self.tab_bilanco = self._build_bilanco_tab()
        self.tab_yevmiye = self._build_yevmiye_tab()

        self.tabs.addTab(self.tab_mizan, "085100 • Mizan" if self.is_mikro else "Mizan")
        self.tabs.addTab(self.tab_muavin, "085200 • Muavin Defter" if self.is_mikro else "Muavin Defter")
        self.tabs.addTab(self.tab_gelir, "085300 • Gelir Tablosu" if self.is_mikro else "Gelir Tablosu")
        self.tabs.addTab(self.tab_bilanco, "085300 • Bilanço" if self.is_mikro else "Bilanço")
        self.tabs.addTab(self.tab_yevmiye, "085400 • Yevmiye Defteri" if self.is_mikro else "Yevmiye Defteri")
        self.tabs.currentChanged.connect(self._on_tab_changed)
        root.addWidget(self.tabs, 1)

        # Alt aksiyon çubuğu
        bot = QtWidgets.QHBoxLayout()
        hint_lbl = QtWidgets.QLabel("İpucu: Mizan satırına çift tıklayarak ilgili hesabın Muavin Defterine geçebilirsiniz.")
        hint_lbl.setStyleSheet("color: #475569; font-size: 11px;")
        bot.addWidget(hint_lbl)
        bot.addStretch(1)

        btn_pdf = _erp_btn("PDF / Yazdır [Ctrl+P]", profil)
        btn_csv = _erp_btn("Excel / CSV [Ctrl+E]", profil)
        btn_yenile = _erp_btn("F5 • Yenile" if self.is_mikro else "Yenile [F5]", profil, accent=True)
        btn_kapat = _erp_btn("ESC • Çıkış" if self.is_mikro else "Kapat [Esc]", profil)
        btn_pdf.clicked.connect(lambda: self.export_pdf())
        btn_csv.clicked.connect(self.export_csv)
        btn_yenile.clicked.connect(self.refresh_all)
        btn_kapat.clicked.connect(self.close_cb)
        bot.addWidget(btn_pdf)
        bot.addWidget(btn_csv)
        bot.addWidget(btn_yenile)
        bot.addWidget(btn_kapat)
        root.addLayout(bot)

        QtWidgets.QShortcut(QtGui.QKeySequence("Ctrl+E"), self, self.export_csv)
        QtWidgets.QShortcut(QtGui.QKeySequence("F5"), self, self.refresh_all)
        QtWidgets.QShortcut(QtGui.QKeySequence("Escape"), self, self.close_cb)

        idx = max(0, min(4, int(baslangic_sekme)))
        self.tabs.setCurrentIndex(idx)
        self._on_tab_changed(idx)
        self.refresh_all()

    def _summary_label_css(self) -> str:
        return (
            f"background: {self._light_bg}; border: 1px solid #CBD5E1; "
            f"border-left: 4px solid {self._acc_col}; padding: 6px 12px; "
            f"font-weight: bold; font-size: 11px; color: {self._hdr_bg};"
        )

    def _on_tab_changed(self, idx: int) -> None:
        if self.is_mikro:
            kod_map = {
                0: ("MİKRO 085100", "Genel / Detaylı Mizan"),
                1: ("MİKRO 085200", "Muavin Defter Dökümü"),
                2: ("MİKRO 085300", "Gelir Tablosu (VUK / TDHP)"),
                3: ("MİKRO 085300", "Aktif / Pasif Bilanço"),
                4: ("MİKRO 085400", "Resmi Yevmiye Defteri (VUK 183)"),
            }
            badge, title = kod_map.get(idx, ("MİKRO 085100", "Mali Tablolar"))
            self.lbl_badge.setText(badge)
            self.lbl_banner_title.setText(title)
        else:
            title_map = {
                0: "Genel Muhasebe — Mizan",
                1: "Genel Muhasebe — Muavin Defter",
                2: "Genel Muhasebe — Gelir Tablosu",
                3: "Genel Muhasebe — Bilanço",
                4: "Genel Muhasebe — Resmi Yevmiye Defteri",
            }
            self.lbl_badge.setText("LOGO TIGER 3")
            self.lbl_banner_title.setText(title_map.get(idx, "Mali Tablolar & Raporlar"))

    # --- Sekme 0: Mizan ---

    def _build_mizan_tab(self) -> QtWidgets.QWidget:
        w = QtWidgets.QWidget()
        v = QtWidgets.QVBoxLayout(w)
        v.setContentsMargins(8, 8, 8, 8)
        v.setSpacing(8)

        # Mizan Finansal Özet KPI Kartları
        kpi_row = QtWidgets.QHBoxLayout()
        kpi_row.setSpacing(8)
        self._miz_kpi: dict[str, QtWidgets.QLabel] = {}
        kpi_specs = [
            ("borc", "BORÇ TOPLAMI", self._hdr_bg),
            ("alacak", "ALACAK TOPLAMI", self._acc_col),
            ("borc_bakiye", "BORÇ BAKİYE TOPLAMI", "#0F766E"),
            ("alacak_bakiye", "ALACAK BAKİYE TOPLAMI", "#1D4ED8"),
        ]
        for key, baslik, border_col in kpi_specs:
            card = QtWidgets.QFrame()
            card.setStyleSheet(
                f"QFrame {{ background: #FFFFFF; border: 1px solid #CBD5E1; "
                f"border-left: 4px solid {border_col}; border-radius: 4px; }}"
            )
            cv = QtWidgets.QVBoxLayout(card)
            cv.setContentsMargins(10, 6, 10, 6)
            cv.setSpacing(2)
            lbl_t = QtWidgets.QLabel(baslik)
            lbl_t.setStyleSheet(
                "font-size: 8pt; font-weight: bold; color: #475569; border: none; background: transparent;"
            )
            lbl_v = QtWidgets.QLabel("0,00 ₺")
            lbl_v.setStyleSheet(
                f"font-size: 12pt; font-weight: bold; color: {border_col}; border: none; background: transparent;"
            )
            cv.addWidget(lbl_t)
            cv.addWidget(lbl_v)
            self._miz_kpi[key] = lbl_v
            kpi_row.addWidget(card, 1)
        v.addLayout(kpi_row)

        flt = QtWidgets.QHBoxLayout()
        flt.addWidget(QtWidgets.QLabel("İlk Tarih:"))
        self.dt_mizan_bas = QtWidgets.QDateEdit(QtCore.QDate(self._yil, 1, 1))
        self.dt_mizan_bas.setCalendarPopup(True)
        self.dt_mizan_bas.setDisplayFormat("dd.MM.yyyy")
        flt.addWidget(self.dt_mizan_bas)

        flt.addWidget(QtWidgets.QLabel("Son Tarih:"))
        self.dt_mizan_bit = QtWidgets.QDateEdit(QtCore.QDate.currentDate())
        self.dt_mizan_bit.setCalendarPopup(True)
        self.dt_mizan_bit.setDisplayFormat("dd.MM.yyyy")
        flt.addWidget(self.dt_mizan_bit)

        flt.addWidget(QtWidgets.QLabel("TDHP Sınıf:"))
        self.cmb_mizan_sinif = QtWidgets.QComboBox()
        for sinif_lbl, sinif_kod in (
            ("Tüm Sınıflar", ""),
            ("1 • Dönen Varlıklar", "1"),
            ("2 • Duran Varlıklar", "2"),
            ("3 • KVYK", "3"),
            ("4 • UVYK", "4"),
            ("5 • Özkaynaklar", "5"),
            ("6 • Gelir Tablosu", "6"),
            ("7 • Maliyet", "7"),
        ):
            self.cmb_mizan_sinif.addItem(sinif_lbl, sinif_kod)
        self.cmb_mizan_sinif.currentIndexChanged.connect(self.refresh_mizan)
        flt.addWidget(self.cmb_mizan_sinif)

        self.chk_hareket = QtWidgets.QCheckBox("Sadece Hareket Görenler")
        self.chk_hareket.setChecked(True)
        self.chk_hareket.toggled.connect(self.refresh_mizan)
        flt.addWidget(self.chk_hareket)

        self.txt_mizan_ara = QtWidgets.QLineEdit()
        self.txt_mizan_ara.setPlaceholderText("Hesap kodu veya adı ara...")
        self.txt_mizan_ara.textChanged.connect(self.refresh_mizan)
        flt.addWidget(self.txt_mizan_ara, 1)

        btn_m = _erp_btn("F5 • Yenile" if self.is_mikro else "Yenile [F5]", self.profil)
        btn_m.clicked.connect(self.refresh_mizan)
        flt.addWidget(btn_m)
        v.addLayout(flt)

        self.tbl_mizan = QtWidgets.QTableWidget(0, 6)
        self.tbl_mizan.setHorizontalHeaderLabels(
            ["Hesap Kodu", "Hesap Adı", "Borç Toplamı", "Alacak Toplamı", "Borç Bakiye", "Alacak Bakiye"]
        )
        self.tbl_mizan.setStyleSheet(_erp_table_css(self.profil))
        self.tbl_mizan.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_mizan.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_mizan.setAlternatingRowColors(True)
        self.tbl_mizan.verticalHeader().setVisible(False)
        hh = self.tbl_mizan.horizontalHeader()
        hh.setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
        self.tbl_mizan.setColumnWidth(0, 120)
        self.tbl_mizan.setColumnWidth(2, 130)
        self.tbl_mizan.setColumnWidth(3, 130)
        self.tbl_mizan.setColumnWidth(4, 130)
        self.tbl_mizan.setColumnWidth(5, 130)
        self.tbl_mizan.itemDoubleClicked.connect(self._open_muavin_for_item)
        v.addWidget(self.tbl_mizan, 1)

        self.lbl_mizan_ozet = QtWidgets.QLabel("Toplamlar yükleniyor...")
        self.lbl_mizan_ozet.setStyleSheet(self._summary_label_css())
        v.addWidget(self.lbl_mizan_ozet)
        return w

    def refresh_mizan(self) -> None:
        bas = self.dt_mizan_bas.date().toString("yyyy-MM-dd")
        bit = self.dt_mizan_bit.date().toString("yyyy-MM-dd")
        rows = self.repo.get_mizan(
            self.firma_id,
            bas_tarih=bas,
            bit_tarih=bit,
            sadece_hareket_gorenler=self.chk_hareket.isChecked(),
        )
        sinif = str(self.cmb_mizan_sinif.currentData() or "")
        q = self.txt_mizan_ara.text().strip().lower()
        filtered = [
            r
            for r in rows
            if (not sinif or str(r["kod"]).startswith(sinif))
            and (not q or q in str(r["kod"]).lower() or q in str(r["ad"]).lower())
        ]

        bold_font = QtGui.QFont()
        bold_font.setBold(True)
        ana_bg = QtGui.QColor("#E8F4F5" if self.is_mikro else "#EEF2F6")
        tot_bg = QtGui.QColor(self._hdr_bg)
        tot_fg = QtGui.QColor("#FFFFFF")

        self.tbl_mizan.setRowCount(len(filtered) + (1 if filtered else 0))
        tot_b = tot_a = tot_bb = tot_ab = 0.0
        for i, r in enumerate(filtered):
            kod = str(r["kod"])
            is_ana = "." not in kod
            if is_ana:
                tot_b += float(r["borc"])
                tot_a += float(r["alacak"])
                tot_bb += float(r["borc_bakiye"])
                tot_ab += float(r["alacak_bakiye"])

            vals = [
                kod,
                str(r["ad"]),
                fmt_money(r["borc"]),
                fmt_money(r["alacak"]),
                fmt_money(r["borc_bakiye"]),
                fmt_money(r["alacak_bakiye"]),
            ]
            for j, val in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(val)
                if j >= 2:
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                if is_ana:
                    it.setFont(bold_font)
                    it.setBackground(ana_bg)
                self.tbl_mizan.setItem(i, j, it)

        if filtered:
            tot_row = len(filtered)
            tot_vals = [
                "",
                "MİZAN GENEL TOPLAMI (Ana Hesaplar)",
                fmt_money(tot_b),
                fmt_money(tot_a),
                fmt_money(tot_bb),
                fmt_money(tot_ab),
            ]
            for j, val in enumerate(tot_vals):
                it = QtWidgets.QTableWidgetItem(val)
                it.setFont(bold_font)
                it.setBackground(tot_bg)
                it.setForeground(tot_fg)
                if j >= 2:
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                self.tbl_mizan.setItem(tot_row, j, it)

        self._miz_kpi["borc"].setText(f"{fmt_money(tot_b)} ₺")
        self._miz_kpi["alacak"].setText(f"{fmt_money(tot_a)} ₺")
        self._miz_kpi["borc_bakiye"].setText(f"{fmt_money(tot_bb)} ₺")
        self._miz_kpi["alacak_bakiye"].setText(f"{fmt_money(tot_ab)} ₺")

        fark_ba = abs(round(tot_b - tot_a, 2))
        fark_bak = abs(round(tot_bb - tot_ab, 2))
        durum = "DENK" if (fark_ba < 0.01 and fark_bak < 0.01) else "FARK VAR"
        self.lbl_mizan_ozet.setText(
            f"Hesap: {len(filtered)}  |  Ana Hesap Borç: {fmt_money(tot_b)} ₺  |  "
            f"Alacak: {fmt_money(tot_a)} ₺  |  Borç Bakiye: {fmt_money(tot_bb)} ₺  |  "
            f"Alacak Bakiye: {fmt_money(tot_ab)} ₺ ({durum})"
        )

    def _open_muavin_for_item(self, item: QtWidgets.QTableWidgetItem) -> None:
        r = item.row()
        kod_item = self.tbl_mizan.item(r, 0)
        if not kod_item:
            return
        kod = kod_item.text().strip()
        if kod:
            self.open_muavin_for_kod(kod)

    def open_muavin_for_kod(self, hesap_kodu: str) -> None:
        self.txt_muavin_kod.setText(hesap_kodu.strip())
        self.dt_muavin_bas.setDate(self.dt_mizan_bas.date())
        self.dt_muavin_bit.setDate(self.dt_mizan_bit.date())
        self.tabs.setCurrentIndex(1)
        self.refresh_muavin()

    # --- Sekme 1: Muavin Defter ---

    def _build_muavin_tab(self) -> QtWidgets.QWidget:
        w = QtWidgets.QWidget()
        v = QtWidgets.QVBoxLayout(w)
        v.setContentsMargins(8, 8, 8, 8)
        v.setSpacing(8)

        flt = QtWidgets.QHBoxLayout()
        flt.addWidget(QtWidgets.QLabel("Hesap Kodu:"))
        self.txt_muavin_kod = QtWidgets.QLineEdit("100")
        self.txt_muavin_kod.setMaximumWidth(140)
        self.txt_muavin_kod.returnPressed.connect(self.refresh_muavin)
        flt.addWidget(self.txt_muavin_kod)

        btn_pick = _erp_btn("[F10] Hesap Seç", self.profil)
        btn_pick.clicked.connect(self._pick_muavin_hesap)
        flt.addWidget(btn_pick)

        flt.addWidget(QtWidgets.QLabel("İlk Tarih:"))
        self.dt_muavin_bas = QtWidgets.QDateEdit(QtCore.QDate(self._yil, 1, 1))
        self.dt_muavin_bas.setCalendarPopup(True)
        self.dt_muavin_bas.setDisplayFormat("dd.MM.yyyy")
        flt.addWidget(self.dt_muavin_bas)

        flt.addWidget(QtWidgets.QLabel("Son Tarih:"))
        self.dt_muavin_bit = QtWidgets.QDateEdit(QtCore.QDate.currentDate())
        self.dt_muavin_bit.setCalendarPopup(True)
        self.dt_muavin_bit.setDisplayFormat("dd.MM.yyyy")
        flt.addWidget(self.dt_muavin_bit)

        btn_list = _erp_btn("Listele", self.profil, accent=True)
        btn_list.clicked.connect(self.refresh_muavin)
        flt.addWidget(btn_list)
        flt.addStretch(1)
        v.addLayout(flt)

        self.tbl_muavin = QtWidgets.QTableWidget(0, 9)
        self.tbl_muavin.setHorizontalHeaderLabels(
            ["Tarih", "Fiş No", "Yevmiye", "Fiş Türü", "Hesap Kodu", "Açıklama", "Borç", "Alacak", "Bakiye"]
        )
        self.tbl_muavin.setStyleSheet(_erp_table_css(self.profil))
        self.tbl_muavin.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_muavin.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_muavin.setAlternatingRowColors(True)
        self.tbl_muavin.verticalHeader().setVisible(False)
        hh = self.tbl_muavin.horizontalHeader()
        hh.setSectionResizeMode(5, QtWidgets.QHeaderView.Stretch)
        self.tbl_muavin.setColumnWidth(0, 88)
        self.tbl_muavin.setColumnWidth(1, 95)
        self.tbl_muavin.setColumnWidth(2, 72)
        self.tbl_muavin.setColumnWidth(3, 86)
        self.tbl_muavin.setColumnWidth(4, 96)
        self.tbl_muavin.setColumnWidth(6, 108)
        self.tbl_muavin.setColumnWidth(7, 108)
        self.tbl_muavin.setColumnWidth(8, 122)
        v.addWidget(self.tbl_muavin, 1)

        self.lbl_muavin_ozet = QtWidgets.QLabel("Hareket: 0")
        self.lbl_muavin_ozet.setStyleSheet(self._summary_label_css())
        v.addWidget(self.lbl_muavin_ozet)
        return w

    def _pick_muavin_hesap(self) -> None:
        from zirvepardus.ui.widgets import HesapRehberiDialog

        dlg = HesapRehberiDialog(
            self.repo,
            self.firma_id,
            baslangic_arama=self.txt_muavin_kod.text().strip(),
            sadece_detay_secilebilir=False,
            parent=self,
        )
        if dlg.exec_() == QtWidgets.QDialog.Accepted and dlg.secilen_hesap:
            self.txt_muavin_kod.setText(str(dlg.secilen_hesap.get("kod") or ""))
            self.refresh_muavin()

    def refresh_muavin(self) -> None:
        kod = self.txt_muavin_kod.text().strip()
        if not kod:
            self.tbl_muavin.setRowCount(0)
            self.lbl_muavin_ozet.setText("Hesap kodu giriniz veya [F10] ile seçiniz.")
            return
        bas = self.dt_muavin_bas.date().toString("yyyy-MM-dd")
        bit = self.dt_muavin_bit.date().toString("yyyy-MM-dd")
        rows = self.repo.get_muavin(self.firma_id, kod, bas_tarih=bas, bit_tarih=bit)
        self.tbl_muavin.setRowCount(len(rows))
        tot_b = tot_a = 0.0
        for i, r in enumerate(rows):
            borc = float(r.get("borc") or 0.0)
            alacak = float(r.get("alacak") or 0.0)
            tot_b += borc
            tot_a += alacak
            bak_str = f"{fmt_money(r.get('bakiye', 0.0))} ({r.get('bakiye_yonu', '-')})"
            vals = [
                str(r.get("tarih") or ""),
                str(r.get("fis_no") or ""),
                str(r.get("yevmiye_no") or ""),
                str(r.get("fis_turu") or ""),
                str(r.get("hesap_kodu") or ""),
                str(r.get("aciklama") or ""),
                fmt_money(borc),
                fmt_money(alacak),
                bak_str,
            ]
            for j, val in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(val)
                if j >= 6:
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                self.tbl_muavin.setItem(i, j, it)

        fark = round(tot_b - tot_a, 2)
        yon = "B" if fark > 0.004 else ("A" if fark < -0.004 else "-")
        self.lbl_muavin_ozet.setText(
            f"Hesap: {kod}  |  Hareket: {len(rows)}  |  Toplam Borç: {fmt_money(tot_b)} ₺  |  "
            f"Toplam Alacak: {fmt_money(tot_a)} ₺  |  Kalan Bakiye: {fmt_money(abs(fark))} ₺ ({yon})"
        )

    # --- Sekme 2: Gelir Tablosu ---

    def _build_gelir_tab(self) -> QtWidgets.QWidget:
        w = QtWidgets.QWidget()
        v = QtWidgets.QVBoxLayout(w)
        v.setContentsMargins(8, 8, 8, 8)
        v.setSpacing(8)

        kpi_row = QtWidgets.QHBoxLayout()
        kpi_row.setSpacing(8)
        self._gel_kpi: dict[str, QtWidgets.QLabel] = {}
        kpi_specs = [
            ("net_satis", "NET SATIŞLAR", self._hdr_bg),
            ("brut_marj", "BRÜT KÂR MARJI (%)", self._acc_col),
            ("faaliyet", "FAALİYET KÂRI", "#0F766E"),
            ("net_kar", "DÖNEM NET KÂRI / ZARARI", "#1D4ED8"),
        ]
        for key, baslik, border_col in kpi_specs:
            card = QtWidgets.QFrame()
            card.setStyleSheet(
                f"QFrame {{ background: #FFFFFF; border: 1px solid #CBD5E1; "
                f"border-left: 4px solid {border_col}; border-radius: 4px; }}"
            )
            cv = QtWidgets.QVBoxLayout(card)
            cv.setContentsMargins(10, 6, 10, 6)
            cv.setSpacing(2)
            lbl_t = QtWidgets.QLabel(baslik)
            lbl_t.setStyleSheet(
                "font-size: 8pt; font-weight: bold; color: #475569; border: none; background: transparent;"
            )
            lbl_v = QtWidgets.QLabel("0,00 ₺")
            lbl_v.setStyleSheet(
                f"font-size: 12pt; font-weight: bold; color: {border_col}; border: none; background: transparent;"
            )
            cv.addWidget(lbl_t)
            cv.addWidget(lbl_v)
            self._gel_kpi[key] = lbl_v
            kpi_row.addWidget(card, 1)
        v.addLayout(kpi_row)

        self.tbl_gelir = QtWidgets.QTableWidget(0, 3)
        self.tbl_gelir.setHorizontalHeaderLabels(["Gelir Tablosu Kalemi (TDHP)", "Tutar (TL)", "Pay %"])
        self.tbl_gelir.setStyleSheet(_erp_table_css(self.profil))
        self.tbl_gelir.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_gelir.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_gelir.verticalHeader().setVisible(False)
        hh = self.tbl_gelir.horizontalHeader()
        hh.setSectionResizeMode(0, QtWidgets.QHeaderView.Stretch)
        self.tbl_gelir.setColumnWidth(1, 165)
        self.tbl_gelir.setColumnWidth(2, 85)
        v.addWidget(self.tbl_gelir, 1)

        self.lbl_gelir_ozet = QtWidgets.QLabel("Gelir tablosu yükleniyor...")
        self.lbl_gelir_ozet.setStyleSheet(self._summary_label_css())
        v.addWidget(self.lbl_gelir_ozet)
        return w

    def refresh_gelir_tablosu(self) -> None:
        gt = self.repo.get_gelir_tablosu(self.firma_id)
        satirlar = gt.get("satirlar") or []
        net_satis = float(gt.get("net_satislar", 0.0))
        brut_kar = float(
            gt.get(
                "brut_satis_kari",
                next(
                    (float(t) for k, t, _ in satirlar if "BRÜT SATIŞ KÂRI" in str(k).upper()),
                    0.0,
                ),
            )
        )
        faaliyet = float(gt.get("faaliyet_kari", 0.0))
        net_kar = float(gt.get("donem_net_kari", 0.0))

        bold_font = QtGui.QFont()
        bold_font.setBold(True)
        ozet_bg = QtGui.QColor(self._light_bg)
        ozet_fg = QtGui.QColor(self._hdr_bg)
        tot_bg = QtGui.QColor(self._hdr_bg)
        tot_fg = QtGui.QColor("#FFFFFF")
        neg_fg = QtGui.QColor("#B91C1C")

        self.tbl_gelir.setRowCount(len(satirlar))
        for i, (kalem, tutar, ozet_mi) in enumerate(satirlar):
            kalem_str = str(kalem)
            it0 = QtWidgets.QTableWidgetItem(kalem_str)
            t_val = float(tutar or 0.0)
            t_str = f"-{fmt_money(abs(t_val))}" if t_val < -0.004 else fmt_money(t_val)
            it1 = QtWidgets.QTableWidgetItem(t_str)
            it1.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)

            pay = (t_val / net_satis * 100.0) if abs(net_satis) > 0.004 else 0.0
            pay_str = f"-%{abs(pay):.1f}" if pay < -0.04 else f"%{pay:.1f}"
            it2 = QtWidgets.QTableWidgetItem(pay_str)
            it2.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)

            is_final = "DÖNEM NET" in kalem_str.upper() or i == len(satirlar) - 1
            if is_final:
                for it in (it0, it1, it2):
                    it.setFont(bold_font)
                    it.setBackground(tot_bg)
                    it.setForeground(tot_fg)
            elif ozet_mi:
                for it in (it0, it1, it2):
                    it.setFont(bold_font)
                    it.setBackground(ozet_bg)
                    it.setForeground(neg_fg if t_val < -0.004 and it is not it0 else ozet_fg)
            elif t_val < -0.004:
                it1.setForeground(neg_fg)
                it2.setForeground(neg_fg)

            self.tbl_gelir.setItem(i, 0, it0)
            self.tbl_gelir.setItem(i, 1, it1)
            self.tbl_gelir.setItem(i, 2, it2)

        brut_marj = (brut_kar / net_satis * 100.0) if abs(net_satis) > 0.004 else 0.0
        net_marj = (net_kar / net_satis * 100.0) if abs(net_satis) > 0.004 else 0.0
        self._gel_kpi["net_satis"].setText(f"{fmt_money(net_satis)} ₺")
        self._gel_kpi["brut_marj"].setText(f"%{brut_marj:.1f}")
        self._gel_kpi["faaliyet"].setText(f"{fmt_money(faaliyet)} ₺")
        self._gel_kpi["net_kar"].setText(
            f"{fmt_money(net_kar)} ₺ (%{net_marj:.1f})" if abs(net_satis) > 0.004 else f"{fmt_money(net_kar)} ₺"
        )

        self.lbl_gelir_ozet.setText(
            f"Brüt Satışlar: {fmt_money(gt.get('brut_satislar', 0.0))} ₺  |  "
            f"Net Satışlar: {fmt_money(net_satis)} ₺  |  "
            f"Faaliyet Kârı: {fmt_money(faaliyet)} ₺  |  "
            f"Dönem Net Kârı: {fmt_money(net_kar)} ₺"
        )

    # --- Sekme 3: Bilanço ---

    def _build_bilanco_tab(self) -> QtWidgets.QWidget:
        w = QtWidgets.QWidget()
        v = QtWidgets.QVBoxLayout(w)
        v.setContentsMargins(8, 8, 8, 8)
        v.setSpacing(8)

        # Finansal Analiz KPI Şeridi
        kpi_row = QtWidgets.QHBoxLayout()
        kpi_row.setSpacing(8)
        self._bil_kpi: dict[str, QtWidgets.QLabel] = {}
        kpi_specs = [
            ("aktif", "TOPLAM AKTİF (VARLIKLAR)", self._hdr_bg),
            ("pasif", "TOPLAM PASİF (KAYNAKLAR)", self._acc_col),
            ("cari_oran", "CARİ ORAN (LİKİDİTE)", "#0F766E"),
            ("ozkaynak_oran", "ÖZKAYNAK ORANI (%)", "#1D4ED8"),
        ]
        for key, baslik, border_col in kpi_specs:
            card = QtWidgets.QFrame()
            card.setStyleSheet(
                f"QFrame {{ background: #FFFFFF; border: 1px solid #CBD5E1; "
                f"border-left: 4px solid {border_col}; border-radius: 4px; }}"
            )
            cv = QtWidgets.QVBoxLayout(card)
            cv.setContentsMargins(10, 6, 10, 6)
            cv.setSpacing(2)
            lbl_t = QtWidgets.QLabel(baslik)
            lbl_t.setStyleSheet(
                "font-size: 8pt; font-weight: bold; color: #475569; border: none; background: transparent;"
            )
            lbl_v = QtWidgets.QLabel("0,00 ₺")
            lbl_v.setStyleSheet(
                f"font-size: 12pt; font-weight: bold; color: {border_col}; border: none; background: transparent;"
            )
            cv.addWidget(lbl_t)
            cv.addWidget(lbl_v)
            self._bil_kpi[key] = lbl_v
            kpi_row.addWidget(card, 1)
        v.addLayout(kpi_row)

        splitter = QtWidgets.QSplitter(QtCore.Qt.Horizontal)

        self.tbl_aktif = QtWidgets.QTableWidget(0, 3)
        self.tbl_aktif.setHorizontalHeaderLabels(["AKTİF (Varlıklar)", "Tutar (TL)", "Pay %"])
        self.tbl_aktif.setStyleSheet(_erp_table_css(self.profil))
        self.tbl_aktif.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_aktif.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_aktif.verticalHeader().setVisible(False)
        self.tbl_aktif.horizontalHeader().setSectionResizeMode(0, QtWidgets.QHeaderView.Stretch)
        self.tbl_aktif.setColumnWidth(1, 135)
        self.tbl_aktif.setColumnWidth(2, 72)

        self.tbl_pasif = QtWidgets.QTableWidget(0, 3)
        self.tbl_pasif.setHorizontalHeaderLabels(["PASİF (Kaynaklar)", "Tutar (TL)", "Pay %"])
        self.tbl_pasif.setStyleSheet(_erp_table_css(self.profil))
        self.tbl_pasif.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_pasif.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_pasif.verticalHeader().setVisible(False)
        self.tbl_pasif.horizontalHeader().setSectionResizeMode(0, QtWidgets.QHeaderView.Stretch)
        self.tbl_pasif.setColumnWidth(1, 135)
        self.tbl_pasif.setColumnWidth(2, 72)

        splitter.addWidget(self.tbl_aktif)
        splitter.addWidget(self.tbl_pasif)
        splitter.setSizes([500, 500])
        v.addWidget(splitter, 1)

        self.lbl_bilanco_ozet = QtWidgets.QLabel("Bilanço yükleniyor...")
        self.lbl_bilanco_ozet.setStyleSheet(self._summary_label_css())
        v.addWidget(self.lbl_bilanco_ozet)
        return w

    def _fill_bilanco_side(
        self,
        table: QtWidgets.QTableWidget,
        sections: list[tuple[str, float, list[tuple[str, float]]]],
        total_label: str,
        total_value: float,
        grand_total: float = 0.0,
    ) -> None:
        satirlar: list[tuple[str, float, str]] = []
        for grp_name, grp_tot, items in sections:
            satirlar.append((grp_name, grp_tot, "GRP"))
            for kalem, val in items:
                satirlar.append((f"   {kalem}", float(val), "ITEM"))
        satirlar.append((total_label, float(total_value), "TOT"))

        bold_font = QtGui.QFont()
        bold_font.setBold(True)
        grp_bg = QtGui.QColor(self._light_bg)
        grp_fg = QtGui.QColor(self._hdr_bg)
        tot_bg = QtGui.QColor(self._hdr_bg)
        tot_fg = QtGui.QColor("#FFFFFF")
        neg_fg = QtGui.QColor("#B91C1C")

        table.setRowCount(len(satirlar))
        for i, (ad, tutar, kind) in enumerate(satirlar):
            it0 = QtWidgets.QTableWidgetItem(ad)
            t_str = f"-{fmt_money(abs(tutar))}" if tutar < -0.004 else fmt_money(tutar)
            it1 = QtWidgets.QTableWidgetItem(t_str)
            it1.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
            pay = (tutar / grand_total * 100.0) if abs(grand_total) > 0.004 else 0.0
            pay_str = f"-%{abs(pay):.1f}" if pay < -0.04 else f"%{pay:.1f}"
            it2 = QtWidgets.QTableWidgetItem(pay_str)
            it2.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)

            if kind == "GRP":
                for it in (it0, it1, it2):
                    it.setFont(bold_font)
                    it.setBackground(grp_bg)
                    it.setForeground(grp_fg)
            elif kind == "TOT":
                for it in (it0, it1, it2):
                    it.setFont(bold_font)
                    it.setBackground(tot_bg)
                    it.setForeground(tot_fg)
            elif tutar < -0.004:
                it1.setForeground(neg_fg)
                it2.setForeground(neg_fg)

            table.setItem(i, 0, it0)
            table.setItem(i, 1, it1)
            table.setItem(i, 2, it2)

    def refresh_bilanco(self) -> None:
        bil = self.repo.get_bilanco(self.firma_id)
        akt = float(bil.get("aktif_toplam", 0.0))
        pas = float(bil.get("pasif_toplam", 0.0))
        top_donen = float(bil.get("top_donen", 0.0))
        top_kvyk = float(bil.get("top_kvyk", 0.0))
        top_ozkaynak = float(bil.get("top_ozkaynak", 0.0))

        self._fill_bilanco_side(
            self.tbl_aktif,
            [
                ("I. DÖNEN VARLIKLAR", top_donen, bil.get("donen") or []),
                ("II. DURAN VARLIKLAR", float(bil.get("top_duran", 0.0)), bil.get("duran") or []),
            ],
            "AKTİF TOPLAMI",
            akt,
            grand_total=akt,
        )
        self._fill_bilanco_side(
            self.tbl_pasif,
            [
                ("III. KISA VADELİ YABANCI KAYNAKLAR", top_kvyk, bil.get("kvyk") or []),
                ("IV. UZUN VADELİ YABANCI KAYNAKLAR", float(bil.get("top_uvyk", 0.0)), bil.get("uvyk") or []),
                ("V. ÖZKAYNAKLAR", top_ozkaynak, bil.get("ozkaynak") or []),
            ],
            "PASİF TOPLAMI",
            pas,
            grand_total=pas,
        )

        self._bil_kpi["aktif"].setText(f"{fmt_money(akt)} ₺")
        self._bil_kpi["pasif"].setText(f"{fmt_money(pas)} ₺")
        if abs(top_kvyk) > 0.004:
            cari_str = f"{(top_donen / top_kvyk):.2f}x"
        elif top_donen > 0.004:
            cari_str = "∞ (Borç Yok)"
        else:
            cari_str = "0.00x"
        ozk_oran = (top_ozkaynak / pas * 100.0) if abs(pas) > 0.004 else 0.0
        self._bil_kpi["cari_oran"].setText(cari_str)
        self._bil_kpi["ozkaynak_oran"].setText(f"%{ozk_oran:.1f}")

        fark = round(akt - pas, 2)
        denge_durumu = "DENK" if abs(fark) < 0.01 else "FARK VAR"
        self.lbl_bilanco_ozet.setText(
            f"Aktif Toplamı: {fmt_money(akt)} ₺  |  Pasif Toplamı: {fmt_money(pas)} ₺  |  "
            f"Denge Farkı: {fmt_money(abs(fark))} ₺ ({denge_durumu})"
        )

    # --- Sekme 4: Resmi Yevmiye Defteri ---

    def _build_yevmiye_tab(self) -> QtWidgets.QWidget:
        w = QtWidgets.QWidget()
        v = QtWidgets.QVBoxLayout(w)
        v.setContentsMargins(8, 8, 8, 8)
        v.setSpacing(8)

        kpi_row, self._yev_kpi = _erp_kpi_strip(
            [
                ("madde", "YEVMİYE MADDE ADEDİ", self._hdr_bg),
                ("borc", "YEVMİYE BORÇ TOPLAMI", "#0F766E"),
                ("alacak", "YEVMİYE ALACAK TOPLAMI", "#1D4ED8"),
                ("denge", "E-DEFTER / DENGE", "#15803D"),
            ]
        )
        v.addLayout(kpi_row)

        flt = QtWidgets.QHBoxLayout()
        flt.addWidget(QtWidgets.QLabel("İlk Tarih:"))
        self.dt_yev_bas = QtWidgets.QDateEdit(QtCore.QDate(self._yil, 1, 1))
        self.dt_yev_bas.setCalendarPopup(True)
        self.dt_yev_bas.setDisplayFormat("dd.MM.yyyy")
        flt.addWidget(self.dt_yev_bas)

        flt.addWidget(QtWidgets.QLabel("Son Tarih:"))
        self.dt_yev_bit = QtWidgets.QDateEdit(QtCore.QDate.currentDate())
        self.dt_yev_bit.setCalendarPopup(True)
        self.dt_yev_bit.setDisplayFormat("dd.MM.yyyy")
        flt.addWidget(self.dt_yev_bit)

        btn_yev = _erp_btn("Yevmiye Listele", self.profil, accent=True)
        btn_yev.clicked.connect(self.refresh_yevmiye)
        flt.addWidget(btn_yev)

        btn_num = _erp_btn("Madde Numarala (1..N)", self.profil)
        btn_num.clicked.connect(self.renumber_yevmiye)
        flt.addWidget(btn_num)

        btn_xbrl = _erp_btn("e-Defter XML (XBRL-GL)", self.profil)
        btn_xbrl.clicked.connect(lambda: self.export_edefter_xml())
        flt.addWidget(btn_xbrl)

        btn_berat = _erp_btn("e-Defter Beratı XML", self.profil)
        btn_berat.clicked.connect(lambda: self.export_berat_xml())
        flt.addWidget(btn_berat)

        flt.addStretch(1)
        v.addLayout(flt)

        self.tbl_yevmiye = QtWidgets.QTableWidget(0, 8)
        self.tbl_yevmiye.setHorizontalHeaderLabels(
            ["Yevmiye", "Tarih", "Fiş No / Tür", "Hesap Kodu", "Hesap Adı", "Açıklama", "Borç (TL)", "Alacak (TL)"]
        )
        self.tbl_yevmiye.setStyleSheet(_erp_table_css(self.profil))
        self.tbl_yevmiye.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_yevmiye.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_yevmiye.setAlternatingRowColors(True)
        self.tbl_yevmiye.verticalHeader().setVisible(False)
        hh = self.tbl_yevmiye.horizontalHeader()
        hh.setSectionResizeMode(5, QtWidgets.QHeaderView.Stretch)
        self.tbl_yevmiye.setColumnWidth(0, 72)
        self.tbl_yevmiye.setColumnWidth(1, 88)
        self.tbl_yevmiye.setColumnWidth(2, 115)
        self.tbl_yevmiye.setColumnWidth(3, 95)
        self.tbl_yevmiye.setColumnWidth(4, 185)
        self.tbl_yevmiye.setColumnWidth(6, 110)
        self.tbl_yevmiye.setColumnWidth(7, 110)
        v.addWidget(self.tbl_yevmiye, 1)

        self.lbl_yevmiye_ozet = QtWidgets.QLabel("Yevmiye defteri yükleniyor...")
        self.lbl_yevmiye_ozet.setStyleSheet(self._summary_label_css())
        v.addWidget(self.lbl_yevmiye_ozet)
        return w

    def renumber_yevmiye(self) -> int:
        count = self.repo.renumber_yevmiye(self.firma_id)
        self.refresh_yevmiye()
        self.veri_degisti.emit()
        if QtWidgets.QApplication.platformName() != "offscreen":
            QtWidgets.QMessageBox.information(
                self,
                "Yevmiye Numaralama",
                f"{count} adet muhasebe fişi 1'den başlayarak tarih/fiş sırasına göre numaralandı.",
            )
        return count

    def _build_edefter_xbrl_str(self) -> tuple[str, dict[str, Any]]:
        firma = self.repo.get_firma(self.firma_id) or {}
        vkn = str(firma.get("vergi_no") or "1111111111")
        unvan = str(firma.get("unvan") or "MÜKELLEF FİRMA")
        bas = self.dt_yev_bas.date().toString("yyyy-MM-dd")
        bit = self.dt_yev_bit.date().toString("yyyy-MM-dd")
        fisler = self.repo.get_yevmiye_dokumu(self.firma_id, bas_tarih=bas, bit_tarih=bit)

        tot_b = tot_a = 0.0
        y_nos: list[int] = []
        entry_blocks: list[str] = []
        for idx, fis in enumerate(fisler, start=1):
            yno = int(fis.get("yevmiye_no") or idx)
            y_nos.append(yno)
            tar = str(fis.get("tarih") or bas)
            fis_ack = escape(str(fis.get("aciklama") or ""))
            fis_no = escape(str(fis.get("fis_no") or idx))
            detail_blocks: list[str] = []
            for s_idx, s in enumerate(fis.get("satirlar") or [], start=1):
                b = float(s.get("borc") or 0.0)
                a = float(s.get("alacak") or 0.0)
                tot_b += b
                tot_a += a
                dk_flag = "D" if b >= a else "C"
                tutar = b if b >= a else a
                detail_blocks.append(
                    f"      <gl-cor:entryDetail>\n"
                    f"        <gl-cor:lineNumber>{s_idx}</gl-cor:lineNumber>\n"
                    f"        <gl-cor:accountMainID>{escape(str(s.get('hesap_kodu') or ''))}</gl-cor:accountMainID>\n"
                    f"        <gl-cor:accountMainDescription>{escape(str(s.get('hesap_adi') or ''))}</gl-cor:accountMainDescription>\n"
                    f"        <gl-cor:amount>{tutar:.2f}</gl-cor:amount>\n"
                    f"        <gl-cor:debitCreditCode>{dk_flag}</gl-cor:debitCreditCode>\n"
                    f"        <gl-cor:detailComment>{escape(str(s.get('aciklama') or ''))}</gl-cor:detailComment>\n"
                    f"      </gl-cor:entryDetail>"
                )
            details_xml = "\n".join(detail_blocks)
            entry_blocks.append(
                f"    <gl-cor:entryHeader>\n"
                f"      <gl-cor:entryNumber>{yno}</gl-cor:entryNumber>\n"
                f"      <gl-cor:enteredDate>{escape(tar)}</gl-cor:enteredDate>\n"
                f"      <gl-cor:documentNumber>{fis_no}</gl-cor:documentNumber>\n"
                f"      <gl-cor:entryComment>{fis_ack}</gl-cor:entryComment>\n"
                f"{details_xml}\n"
                f"    </gl-cor:entryHeader>"
            )

        entries_xml = "\n".join(entry_blocks)
        xml_str = (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<xbrli:xbrl xmlns:xbrli="http://www.xbrl.org/2003/instance"\n'
            '            xmlns:gl-cor="http://www.xbrl.org/int/gl/cor/2006-10-25"\n'
            '            xmlns:gl-bus="http://www.xbrl.org/int/gl/bus/2006-10-25"\n'
            '            xmlns:edefter="http://www.edefter.gov.tr">\n'
            '  <edefter:defter>\n'
            f"    <edefter:VKN>{escape(vkn)}</edefter:VKN>\n"
            f"    <edefter:Unvan>{escape(unvan)}</edefter:Unvan>\n"
            f"    <edefter:BaslangicTarihi>{escape(bas)}</edefter:BaslangicTarihi>\n"
            f"    <edefter:BitisTarihi>{escape(bit)}</edefter:BitisTarihi>\n"
            f"    <edefter:YevmiyeMaddeSayisi>{len(fisler)}</edefter:YevmiyeMaddeSayisi>\n"
            f"    <edefter:ToplamBorc>{tot_b:.2f}</edefter:ToplamBorc>\n"
            f"    <edefter:ToplamAlacak>{tot_a:.2f}</edefter:ToplamAlacak>\n"
            "  </edefter:defter>\n"
            "  <gl-cor:accountingEntries>\n"
            f"{entries_xml}\n"
            "  </gl-cor:accountingEntries>\n"
            "</xbrli:xbrl>\n"
        )
        sha256 = hashlib.sha256(xml_str.encode("utf-8")).hexdigest()
        meta = {
            "vkn": vkn,
            "unvan": unvan,
            "bas": bas,
            "bit": bit,
            "madde_sayisi": len(fisler),
            "bas_no": min(y_nos) if y_nos else 0,
            "bit_no": max(y_nos) if y_nos else 0,
            "toplam_borc": round(tot_b, 2),
            "toplam_alacak": round(tot_a, 2),
            "sha256": sha256,
        }
        return xml_str, meta

    def export_edefter_xml(self, file_path: str | None = None) -> str | None:
        xml_str, meta = self._build_edefter_xbrl_str()
        if not file_path:
            yil_ay = self.dt_yev_bit.date().toString("yyyyMM")
            default_fn = f"{meta['vkn']}-{yil_ay}-Y-000000.xml"
            chosen, _ = QtWidgets.QFileDialog.getSaveFileName(
                self, "GİB e-Defter Yevmiye XML Kaydet", default_fn, "XML Dosyaları (*.xml)"
            )
            if not chosen:
                return None
            file_path = chosen
        Path(file_path).write_text(xml_str, encoding="utf-8")
        return file_path

    def export_berat_xml(self, file_path: str | None = None) -> str | None:
        _xml_str, meta = self._build_edefter_xbrl_str()
        now_iso = datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
        berat_xml = (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<edefter:berat xmlns:edefter="http://www.edefter.gov.tr"\n'
            '               xmlns:ds="http://www.w3.org/2000/09/xmldsig#">\n'
            f"  <edefter:VKN>{escape(meta['vkn'])}</edefter:VKN>\n"
            f"  <edefter:Unvan>{escape(meta['unvan'])}</edefter:Unvan>\n"
            "  <edefter:DefterTuru>YEVMIYE_BERATI</edefter:DefterTuru>\n"
            f"  <edefter:DonemBaslangic>{escape(meta['bas'])}</edefter:DonemBaslangic>\n"
            f"  <edefter:DonemBitis>{escape(meta['bit'])}</edefter:DonemBitis>\n"
            f"  <edefter:YevmiyeBaslangicNo>{meta['bas_no']}</edefter:YevmiyeBaslangicNo>\n"
            f"  <edefter:YevmiyeBitisNo>{meta['bit_no']}</edefter:YevmiyeBitisNo>\n"
            f"  <edefter:MaddeSayisi>{meta['madde_sayisi']}</edefter:MaddeSayisi>\n"
            f"  <edefter:ToplamBorc>{meta['toplam_borc']:.2f}</edefter:ToplamBorc>\n"
            f"  <edefter:ToplamAlacak>{meta['toplam_alacak']:.2f}</edefter:ToplamAlacak>\n"
            f"  <ds:DigestMethod Algorithm=\"http://www.w3.org/2001/04/xmlenc#sha256\" />\n"
            f"  <ds:DigestValue>{meta['sha256']}</ds:DigestValue>\n"
            f"  <edefter:OlusturmaZamani>{now_iso}</edefter:OlusturmaZamani>\n"
            "</edefter:berat>\n"
        )
        if not file_path:
            yil_ay = self.dt_yev_bit.date().toString("yyyyMM")
            default_fn = f"{meta['vkn']}-{yil_ay}-YB-000000.xml"
            chosen, _ = QtWidgets.QFileDialog.getSaveFileName(
                self, "GİB e-Defter Beratı XML Kaydet", default_fn, "XML Dosyaları (*.xml)"
            )
            if not chosen:
                return None
            file_path = chosen
        Path(file_path).write_text(berat_xml, encoding="utf-8")
        return file_path

    def refresh_yevmiye(self) -> None:
        bas = self.dt_yev_bas.date().toString("yyyy-MM-dd")
        bit = self.dt_yev_bit.date().toString("yyyy-MM-dd")
        fisler = self.repo.get_yevmiye_dokumu(self.firma_id, bas_tarih=bas, bit_tarih=bit)
        flat_rows: list[tuple[str, str, str, str, str, str, float, float]] = []
        tot_b = tot_a = 0.0
        for fis in fisler:
            yno = str(fis.get("yevmiye_no") or "")
            tar = str(fis.get("tarih") or "")
            fn_tur = f"#{fis.get('fis_no', '')} ({fis.get('fis_turu', '')})"
            for s in fis.get("satirlar") or []:
                b = float(s.get("borc") or 0.0)
                a = float(s.get("alacak") or 0.0)
                tot_b += b
                tot_a += a
                flat_rows.append((
                    yno,
                    tar,
                    fn_tur,
                    str(s.get("hesap_kodu") or ""),
                    str(s.get("hesap_adi") or ""),
                    str(s.get("aciklama") or fis.get("aciklama") or ""),
                    b,
                    a,
                ))

        self.tbl_yevmiye.setRowCount(len(flat_rows) + 1)
        for i, (yno, tar, fnt, hkod, had, ack, b, a) in enumerate(flat_rows):
            vals = [
                yno,
                tar,
                fnt,
                hkod,
                had,
                ack,
                fmt_money(b) if b > 0 else "",
                fmt_money(a) if a > 0 else "",
            ]
            for j, val in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(val)
                if j in (0, 6, 7):
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                self.tbl_yevmiye.setItem(i, j, it)

        tot_row = len(flat_rows)
        tot_bg = QtGui.QColor("#1B365D" if not self.is_mikro else "#263238")
        tot_fg = QtGui.QColor("#FFFFFF")
        tot_font = QtGui.QFont()
        tot_font.setBold(True)
        tot_vals = [
            "",
            "",
            "",
            "",
            f"YEVMİYE GENEL TOPLAMI ({len(fisler)} Madde / {len(flat_rows)} Satır)",
            "",
            fmt_money(tot_b),
            fmt_money(tot_a),
        ]
        for j, val in enumerate(tot_vals):
            it = QtWidgets.QTableWidgetItem(val)
            it.setFont(tot_font)
            it.setBackground(tot_bg)
            it.setForeground(tot_fg)
            if j in (6, 7):
                it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
            self.tbl_yevmiye.setItem(tot_row, j, it)

        fark = round(tot_b - tot_a, 2)
        denge_txt = "DENGELİ ✓" if abs(fark) < 0.005 else f"FARK: {fmt_money(fark)} ₺"
        self._yev_kpi["madde"].setText(f"{len(fisler)} Madde")
        self._yev_kpi["borc"].setText(f"{fmt_money(tot_b)} ₺")
        self._yev_kpi["alacak"].setText(f"{fmt_money(tot_a)} ₺")
        self._yev_kpi["denge"].setText(denge_txt)

        self.lbl_yevmiye_ozet.setText(
            f"Yevmiye Maddesi: {len(fisler)}  |  Satır: {len(flat_rows)}  |  "
            f"Yevmiye Borç Toplamı: {fmt_money(tot_b)} ₺  |  Alacak Toplamı: {fmt_money(tot_a)} ₺  |  Durum: {denge_txt}"
        )

    def active_report_table(self) -> tuple[QtWidgets.QTableWidget, str, str]:
        idx = self.tabs.currentIndex()
        tbl_map = {
            0: (self.tbl_mizan, "Genel / Detaylı Mizan", self.lbl_mizan_ozet.text()),
            1: (self.tbl_muavin, "Muavin Defter Dökümü", self.lbl_muavin_ozet.text()),
            2: (self.tbl_gelir, "Gelir Tablosu (VUK / TDHP)", self.lbl_gelir_ozet.text()),
            3: (self.tbl_aktif, "Aktif / Pasif Bilanço", self.lbl_bilanco_ozet.text()),
            4: (self.tbl_yevmiye, "Resmi Yevmiye Defteri", self.lbl_yevmiye_ozet.text()),
        }
        return tbl_map.get(idx, (self.tbl_mizan, "Mali Tablolar", ""))

    def export_pdf(self, file_path: str | None = None) -> str | None:
        from zirvepardus.ui.erp_forms.erp_ux_helpers import export_bilanco_to_pdf, export_table_to_pdf

        firma = self.repo.get_firma(self.firma_id) or {}
        if self.tabs.currentIndex() == 3:
            kpis = [
                ("Toplam Aktif", self._bil_kpi["aktif"].text()),
                ("Toplam Pasif", self._bil_kpi["pasif"].text()),
                ("Cari Oran (Likidite)", self._bil_kpi["cari_oran"].text()),
                ("Özkaynak Oranı", self._bil_kpi["ozkaynak_oran"].text()),
            ]
            return export_bilanco_to_pdf(
                self.tbl_aktif,
                self.tbl_pasif,
                title="Aktif / Pasif Bilanço",
                firma_info=firma,
                profil=self.profil,
                summary_text=self.lbl_bilanco_ozet.text(),
                kpis=kpis,
                parent=self,
                file_path=file_path,
            )

        idx = self.tabs.currentIndex()
        kpis = None
        if idx == 0:
            kpis = [
                ("Borç Toplamı", self._miz_kpi["borc"].text()),
                ("Alacak Toplamı", self._miz_kpi["alacak"].text()),
                ("Borç Bakiye Toplamı", self._miz_kpi["borc_bakiye"].text()),
                ("Alacak Bakiye Toplamı", self._miz_kpi["alacak_bakiye"].text()),
            ]
        elif idx == 2:
            kpis = [
                ("Net Satışlar", self._gel_kpi["net_satis"].text()),
                ("Brüt Kâr Marjı", self._gel_kpi["brut_marj"].text()),
                ("Faaliyet Kârı", self._gel_kpi["faaliyet"].text()),
                ("Dönem Net Kârı", self._gel_kpi["net_kar"].text()),
            ]
        elif idx == 4:
            kpis = [
                ("Yevmiye Madde", self._yev_kpi["madde"].text()),
                ("Borç Toplamı", self._yev_kpi["borc"].text()),
                ("Alacak Toplamı", self._yev_kpi["alacak"].text()),
                ("e-Defter Dengesi", self._yev_kpi["denge"].text()),
            ]
        tbl, baslik, summary = self.active_report_table()
        return export_table_to_pdf(
            tbl,
            baslik,
            default_name=baslik.lower().replace(" ", "_"),
            firma_info=firma,
            profil=self.profil,
            summary_text=summary,
            kpis=kpis,
            include_signature=idx in (0, 2, 4),
            parent=self,
            file_path=file_path,
        )

    def export_csv(self, file_path: str | None = None) -> str | None:
        from zirvepardus.ui.erp_forms.erp_ux_helpers import export_table_to_csv

        idx = self.tabs.currentIndex()
        tbl_map = {
            0: (self.tbl_mizan, "mizan"),
            1: (self.tbl_muavin, "muavin"),
            2: (self.tbl_gelir, "gelir_tablosu"),
            3: (self.tbl_aktif, "bilanco_aktif"),
            4: (self.tbl_yevmiye, "yevmiye_defteri"),
        }
        tbl, ad = tbl_map.get(idx, (self.tbl_mizan, "mali_rapor"))
        return export_table_to_csv(tbl, ad, parent=self, file_path=file_path)

    def refresh_all(self) -> None:
        self.refresh_mizan()
        self.refresh_muavin()
        self.refresh_gelir_tablosu()
        self.refresh_bilanco()
        self.refresh_yevmiye()
