"""Logo Tiger 3 Enterprise, Mikro Jump/Fly v17 ve Zirve Finansman için:
ErpUretimProjeWidget (021100):
  1. Ürün Reçeteleri (BOM - Bill of Materials & Fire Oranı)
  2. Üretim Emirleri & Maliyet Muhasebesi (150 -> 152 Tamamlama Fişi)
  3. Masraf Merkezi / Proje Kârlılığı & Bütçe Sapma Analizi
"""

from __future__ import annotations

from datetime import date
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


class ErpUretimProjeWidget(QtWidgets.QWidget):
    """Üretim / Reçete (BOM) ve Masraf Merkezi / Proje Kârlılığı Merkezi (021100)."""

    veri_degisti = QtCore.pyqtSignal()

    def __init__(
        self,
        repo: Repository,
        firma_id: int,
        close_cb: Callable[[], None],
        profil: str = "LOGO_TIGER",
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
        self._ensure_tables()

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(8)

        root.addWidget(_erp_browser_banner(profil, "021100", "Üretim / Reçete (BOM) ve Masraf Merkezi / Proje Kârlılığı"))

        kpi_row, self._up_kpi = _erp_kpi_strip(
            [
                ("recete_adedi", "TANIMLI REÇETE (BOM)", hdr_bg),
                ("uretim_emri", "ÜRETİM EMRİ ADEDİ", "#0F766E"),
                ("toplam_maliyet", "TOPLAM ÜRETİM MALİYETİ", acc_col),
                ("aktif_proje", "MASRAF / PROJE MERKEZİ", "#1D4ED8"),
            ]
        )
        root.addLayout(kpi_row)

        self.tabs = QtWidgets.QTabWidget()
        self.tabs.setStyleSheet(
            "QTabBar::tab { background: #E2E8F0; color: #1E293B; padding: 7px 16px; "
            "font-weight: bold; font-size: 11px; min-width: 155px; } "
            f"QTabBar::tab:selected {{ background: #FFFFFF; color: {hdr_bg}; border-top: 3px solid {acc_col}; }}"
        )
        self.tabs.addTab(self._build_recete_tab(), "1. Ürün Reçeteleri (BOM)")
        self.tabs.addTab(self._build_emir_tab(), "2. Üretim Emirleri & Maliyet")
        self.tabs.addTab(self._build_proje_tab(), "3. Masraf Merkezi / Proje Kârlılığı")
        root.addWidget(self.tabs, 1)

        self.lbl_ozet = QtWidgets.QLabel("Üretim reçeteleri ve proje kârlılığı yükleniyor...")
        self.lbl_ozet.setStyleSheet(
            f"background: {light_bg}; border: 1px solid #CBD5E1; border-left: 4px solid {acc_col}; "
            f"padding: 6px 12px; font-weight: bold; font-size: 11px; color: {hdr_bg};"
        )
        root.addWidget(self.lbl_ozet)

        bot = QtWidgets.QHBoxLayout()
        btn_pdf = _erp_btn("PDF / Yazdır [Ctrl+P]", profil)
        btn_csv = _erp_btn("Excel / CSV [Ctrl+E]", profil)
        btn_ref = _erp_btn("Yenile [F5]", profil, accent=True)
        btn_cls = _erp_btn("ESC • Çıkış" if self.is_mikro else "Kapat [Esc]", profil)
        btn_pdf.clicked.connect(lambda: self.export_pdf())
        btn_csv.clicked.connect(lambda: self.export_csv())
        btn_ref.clicked.connect(self.refresh_all)
        btn_cls.clicked.connect(self.close_cb)
        for b in (btn_pdf, btn_csv, btn_ref):
            bot.addWidget(b)
        bot.addStretch(1)
        bot.addWidget(btn_cls)
        root.addLayout(bot)

        QtWidgets.QShortcut(QtGui.QKeySequence("Ctrl+P"), self, self.export_pdf)
        QtWidgets.QShortcut(QtGui.QKeySequence("Ctrl+E"), self, self.export_csv)
        QtWidgets.QShortcut(QtGui.QKeySequence("F5"), self, self.refresh_all)
        QtWidgets.QShortcut(QtGui.QKeySequence("Escape"), self, self.close_cb)
        self.refresh_all()

    def _ensure_tables(self) -> None:
        self.repo.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS erp_uretim_receteler (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                firma_id INTEGER NOT NULL,
                mamul_stok_id INTEGER NOT NULL,
                hammadde_stok_id INTEGER NOT NULL,
                miktar REAL DEFAULT 1,
                fire_orani REAL DEFAULT 0,
                birim_maliyet REAL DEFAULT 0,
                aciklama TEXT DEFAULT ''
            )
            """
        )
        self.repo.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS erp_uretim_emirleri (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                firma_id INTEGER NOT NULL,
                emir_no TEXT NOT NULL,
                tarih TEXT NOT NULL,
                mamul_stok_id INTEGER NOT NULL,
                miktar REAL DEFAULT 1,
                toplam_maliyet REAL DEFAULT 0,
                durum TEXT DEFAULT 'PLANLANDI',
                aciklama TEXT DEFAULT ''
            )
            """
        )
        self.repo.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS erp_proje_masraf (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                firma_id INTEGER NOT NULL,
                proje_kodu TEXT NOT NULL,
                proje_adi TEXT NOT NULL,
                butce REAL DEFAULT 0,
                gelir REAL DEFAULT 0,
                gider REAL DEFAULT 0,
                durum TEXT DEFAULT 'AKTIF'
            )
            """
        )
        self.repo.conn.commit()

    def _build_recete_tab(self) -> QtWidgets.QWidget:
        w = QtWidgets.QWidget()
        v = QtWidgets.QVBoxLayout(w)
        v.setContentsMargins(8, 8, 8, 8)
        v.setSpacing(8)

        bar = QtWidgets.QHBoxLayout()
        bar.addWidget(QtWidgets.QLabel("Mamul:"))
        self.cmb_rec_mamul = QtWidgets.QComboBox()
        self.cmb_rec_mamul.setMinimumWidth(190)
        bar.addWidget(self.cmb_rec_mamul)

        bar.addWidget(QtWidgets.QLabel("Hammadde:"))
        self.cmb_rec_ham = QtWidgets.QComboBox()
        self.cmb_rec_ham.setMinimumWidth(190)
        bar.addWidget(self.cmb_rec_ham)

        bar.addWidget(QtWidgets.QLabel("Miktar:"))
        self.spn_rec_miktar = QtWidgets.QDoubleSpinBox()
        self.spn_rec_miktar.setRange(0.01, 999_999.0)
        self.spn_rec_miktar.setValue(1.0)
        bar.addWidget(self.spn_rec_miktar)

        bar.addWidget(QtWidgets.QLabel("Fire %:"))
        self.spn_rec_fire = QtWidgets.QDoubleSpinBox()
        self.spn_rec_fire.setRange(0.0, 99.0)
        self.spn_rec_fire.setValue(2.0)
        bar.addWidget(self.spn_rec_fire)

        btn_add = _erp_btn("Reçete Kalemi Ekle", self.profil, accent=True)
        btn_add.clicked.connect(self.add_recete_line)
        bar.addWidget(btn_add)
        bar.addStretch(1)
        v.addLayout(bar)

        self.tbl_recete = QtWidgets.QTableWidget(0, 7)
        self.tbl_recete.setHorizontalHeaderLabels(
            ["Mamul Kodu", "Mamul Adı", "Hammadde", "Miktar", "Fire %", "Birim Maliyet (TL)", "Satır Maliyeti (TL)"]
        )
        self.tbl_recete.setStyleSheet(_erp_table_css(self.profil))
        self.tbl_recete.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_recete.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_recete.verticalHeader().setVisible(False)
        self.tbl_recete.horizontalHeader().setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
        self.tbl_recete.horizontalHeader().setSectionResizeMode(2, QtWidgets.QHeaderView.Stretch)
        v.addWidget(self.tbl_recete, 1)
        return w

    def _build_emir_tab(self) -> QtWidgets.QWidget:
        w = QtWidgets.QWidget()
        v = QtWidgets.QVBoxLayout(w)
        v.setContentsMargins(8, 8, 8, 8)
        v.setSpacing(8)

        bar = QtWidgets.QHBoxLayout()
        bar.addWidget(QtWidgets.QLabel("Emir No:"))
        self.txt_emir_no = QtWidgets.QLineEdit("URE-2026-001")
        self.txt_emir_no.setFixedWidth(120)
        bar.addWidget(self.txt_emir_no)

        bar.addWidget(QtWidgets.QLabel("Üretilecek Mamul:"))
        self.cmb_emir_mamul = QtWidgets.QComboBox()
        self.cmb_emir_mamul.setMinimumWidth(210)
        bar.addWidget(self.cmb_emir_mamul)

        bar.addWidget(QtWidgets.QLabel("Miktar:"))
        self.spn_emir_miktar = QtWidgets.QDoubleSpinBox()
        self.spn_emir_miktar.setRange(1.0, 999_999.0)
        self.spn_emir_miktar.setValue(5.0)
        bar.addWidget(self.spn_emir_miktar)

        btn_new = _erp_btn("Üretim Emri Aç", self.profil)
        btn_new.clicked.connect(self.create_uretim_emri)
        bar.addWidget(btn_new)

        btn_done = _erp_btn("Üretimi Tamamla & 150→152 Fişi Kes", self.profil, accent=True)
        btn_done.clicked.connect(self.complete_selected_emir)
        bar.addWidget(btn_done)
        bar.addStretch(1)
        v.addLayout(bar)

        self.tbl_emir = QtWidgets.QTableWidget(0, 6)
        self.tbl_emir.setHorizontalHeaderLabels(
            ["Emir No", "Tarih", "Mamul", "Miktar", "Toplam Maliyet (TL)", "Durum"]
        )
        self.tbl_emir.setStyleSheet(_erp_table_css(self.profil))
        self.tbl_emir.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_emir.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_emir.verticalHeader().setVisible(False)
        self.tbl_emir.horizontalHeader().setSectionResizeMode(2, QtWidgets.QHeaderView.Stretch)
        v.addWidget(self.tbl_emir, 1)
        return w

    def _build_proje_tab(self) -> QtWidgets.QWidget:
        w = QtWidgets.QWidget()
        v = QtWidgets.QVBoxLayout(w)
        v.setContentsMargins(8, 8, 8, 8)
        v.setSpacing(8)

        bar = QtWidgets.QHBoxLayout()
        self.txt_prj_kod = QtWidgets.QLineEdit("PRJ-01")
        self.txt_prj_kod.setFixedWidth(90)
        self.txt_prj_ad = QtWidgets.QLineEdit()
        self.txt_prj_ad.setPlaceholderText("Proje / Masraf Merkezi Adı...")
        self.spn_prj_butce = QtWidgets.QDoubleSpinBox()
        self.spn_prj_butce.setRange(0.0, 999_999_999.0)
        self.spn_prj_butce.setPrefix("Bütçe: ")
        self.spn_prj_gelir = QtWidgets.QDoubleSpinBox()
        self.spn_prj_gelir.setRange(0.0, 999_999_999.0)
        self.spn_prj_gelir.setPrefix("Gelir: ")
        self.spn_prj_gider = QtWidgets.QDoubleSpinBox()
        self.spn_prj_gider.setRange(0.0, 999_999_999.0)
        self.spn_prj_gider.setPrefix("Gider: ")
        btn_prj = _erp_btn("Proje / Masraf Merkezi Ekle", self.profil, accent=True)
        btn_prj.clicked.connect(self.add_proje)

        for wid in (self.txt_prj_kod, self.txt_prj_ad, self.spn_prj_butce, self.spn_prj_gelir, self.spn_prj_gider, btn_prj):
            bar.addWidget(wid)
        v.addLayout(bar)

        self.tbl_proje = QtWidgets.QTableWidget(0, 8)
        self.tbl_proje.setHorizontalHeaderLabels(
            ["Proje Kodu", "Proje / Masraf Merkezi", "Bütçe (TL)", "Gelir (TL)", "Gider (TL)", "Net Kâr (TL)", "Kâr Marjı %", "Bütçe Sapması"]
        )
        self.tbl_proje.setStyleSheet(_erp_table_css(self.profil))
        self.tbl_proje.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_proje.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_proje.verticalHeader().setVisible(False)
        self.tbl_proje.horizontalHeader().setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
        v.addWidget(self.tbl_proje, 1)
        return w

    def _populate_stok_combos(self) -> None:
        stoklar = self.repo.list_stoklar(self.firma_id)
        for cmb in (self.cmb_rec_mamul, self.cmb_rec_ham, self.cmb_emir_mamul):
            prev = cmb.currentData()
            cmb.blockSignals(True)
            cmb.clear()
            for s in stoklar:
                cmb.addItem(f"{s['kod']} - {s['ad']}", int(s["id"]))
            if prev is not None:
                idx = cmb.findData(prev)
                if idx >= 0:
                    cmb.setCurrentIndex(idx)
            cmb.blockSignals(False)
        if self.cmb_rec_ham.count() > 1 and self.cmb_rec_ham.currentIndex() == self.cmb_rec_mamul.currentIndex():
            self.cmb_rec_ham.setCurrentIndex(1)

    def add_recete_line(self) -> int | None:
        mid = self.cmb_rec_mamul.currentData()
        hid = self.cmb_rec_ham.currentData()
        if not mid or not hid:
            return None
        ham = self.repo.get_stok(int(hid)) or {}
        birim_mal = float(ham.get("alis_fiyati") or 100.0)
        cur = self.repo.conn.execute(
            """
            INSERT INTO erp_uretim_receteler
                (firma_id, mamul_stok_id, hammadde_stok_id, miktar, fire_orani, birim_maliyet)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (self.firma_id, int(mid), int(hid), self.spn_rec_miktar.value(), self.spn_rec_fire.value(), birim_mal),
        )
        self.repo.conn.commit()
        self.refresh_all()
        self.veri_degisti.emit()
        return int(cur.lastrowid)

    def _bom_unit_cost(self, mamul_id: int) -> float:
        rows = self.repo.conn.execute(
            "SELECT miktar, fire_orani, birim_maliyet FROM erp_uretim_receteler WHERE firma_id = ? AND mamul_stok_id = ?",
            (self.firma_id, mamul_id),
        ).fetchall()
        if not rows:
            st = self.repo.get_stok(mamul_id) or {}
            return float(st.get("alis_fiyati") or 500.0)
        return round(
            sum(float(r["miktar"]) * (1.0 + float(r["fire_orani"]) / 100.0) * float(r["birim_maliyet"]) for r in rows),
            2,
        )

    def create_uretim_emri(self) -> int | None:
        mid = self.cmb_emir_mamul.currentData()
        if not mid:
            return None
        emir_no = self.txt_emir_no.text().strip() or f"URE-{date.today().strftime('%Y%m%d')}"
        mik = self.spn_emir_miktar.value()
        top_mal = round(self._bom_unit_cost(int(mid)) * mik, 2)
        cur = self.repo.conn.execute(
            """
            INSERT INTO erp_uretim_emirleri
                (firma_id, emir_no, tarih, mamul_stok_id, miktar, toplam_maliyet, durum)
            VALUES (?, ?, ?, ?, ?, ?, 'PLANLANDI')
            """,
            (self.firma_id, emir_no, date.today().isoformat(), int(mid), mik, top_mal),
        )
        self.repo.conn.commit()
        self.refresh_all()
        if self.tbl_emir.rowCount() > 0:
            self.tbl_emir.selectRow(0)
        self.veri_degisti.emit()
        return int(cur.lastrowid)

    def complete_selected_emir(self) -> int | None:
        r = self.tbl_emir.currentRow()
        if r < 0 and self.tbl_emir.rowCount() > 0:
            r = 0
        if r < 0 or not self.tbl_emir.item(r, 0):
            return None
        eid = self.tbl_emir.item(r, 0).data(QtCore.Qt.UserRole)
        if not eid:
            return None
        row = self.repo.conn.execute("SELECT * FROM erp_uretim_emirleri WHERE id = ?", (int(eid),)).fetchone()
        if not row:
            return None
        tutar = round(float(row["toplam_maliyet"] or 0.0), 2)
        if tutar <= 0:
            tutar = 1000.0
        if not self.repo.get_hesap(self.firma_id, "152.01"):
            self.repo.upsert_hesap(self.firma_id, "152.01", "Mamuller", tip="AKTIF", detay=1)
        if not self.repo.get_hesap(self.firma_id, "150.01"):
            self.repo.upsert_hesap(self.firma_id, "150.01", "İlk Madde ve Malzeme", tip="AKTIF", detay=1)
        fis_id = self.repo.save_muhasebe_fisi(
            firma_id=self.firma_id,
            fis_turu="MAHSUP",
            tarih=str(row["tarih"] or date.today().isoformat()),
            aciklama=f"Üretim Emri Tamamlama: {row['emir_no']}",
            satirlar=[
                {"hesap_kodu": "152.01", "aciklama": f"Mamul Girişi ({row['emir_no']})", "borc": tutar, "alacak": 0.0},
                {"hesap_kodu": "150.01", "aciklama": f"Hammadde Sarf ({row['emir_no']})", "borc": 0.0, "alacak": tutar},
            ],
        )
        self.repo.conn.execute("UPDATE erp_uretim_emirleri SET durum = 'TAMAMLANDI' WHERE id = ?", (int(eid),))
        self.repo.conn.commit()
        self.refresh_all()
        self.veri_degisti.emit()
        return fis_id

    def add_proje(self) -> int | None:
        kod = self.txt_prj_kod.text().strip().upper()
        ad = self.txt_prj_ad.text().strip()
        if not kod or not ad:
            return None
        cur = self.repo.conn.execute(
            """
            INSERT INTO erp_proje_masraf (firma_id, proje_kodu, proje_adi, butce, gelir, gider, durum)
            VALUES (?, ?, ?, ?, ?, ?, 'AKTIF')
            """,
            (
                self.firma_id,
                kod,
                ad,
                self.spn_prj_butce.value(),
                self.spn_prj_gelir.value(),
                self.spn_prj_gider.value(),
            ),
        )
        self.repo.conn.commit()
        self.refresh_all()
        self.veri_degisti.emit()
        return int(cur.lastrowid)

    def refresh_all(self) -> None:
        self._populate_stok_combos()
        stok_map = {int(s["id"]): s for s in self.repo.list_stoklar(self.firma_id)}

        rec_rows = self.repo.conn.execute(
            "SELECT * FROM erp_uretim_receteler WHERE firma_id = ? ORDER BY id DESC", (self.firma_id,)
        ).fetchall()
        self.tbl_recete.setRowCount(len(rec_rows))
        for i, r in enumerate(rec_rows):
            m = stok_map.get(int(r["mamul_stok_id"]), {})
            h = stok_map.get(int(r["hammadde_stok_id"]), {})
            mik = float(r["miktar"] or 0.0)
            fire = float(r["fire_orani"] or 0.0)
            bm = float(r["birim_maliyet"] or 0.0)
            sat_mal = round(mik * (1.0 + fire / 100.0) * bm, 2)
            vals = [
                str(m.get("kod") or ""),
                str(m.get("ad") or ""),
                f"{h.get('kod', '')} - {h.get('ad', '')}",
                fmt_money(mik),
                f"% {fire:.1f}",
                fmt_money(bm),
                fmt_money(sat_mal),
            ]
            for j, val in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(val)
                if j >= 3:
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                self.tbl_recete.setItem(i, j, it)

        emir_rows = self.repo.conn.execute(
            "SELECT * FROM erp_uretim_emirleri WHERE firma_id = ? ORDER BY id DESC", (self.firma_id,)
        ).fetchall()
        self.tbl_emir.setRowCount(len(emir_rows))
        tot_uretim_mal = 0.0
        for i, e in enumerate(emir_rows):
            m = stok_map.get(int(e["mamul_stok_id"]), {})
            tm = float(e["toplam_maliyet"] or 0.0)
            tot_uretim_mal += tm
            vals = [
                str(e["emir_no"]),
                str(e["tarih"]),
                f"{m.get('kod', '')} - {m.get('ad', '')}",
                fmt_money(e["miktar"] or 0.0),
                fmt_money(tm),
                str(e["durum"]),
            ]
            for j, val in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(val)
                if j == 0:
                    it.setData(QtCore.Qt.UserRole, int(e["id"]))
                if j in (3, 4):
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                self.tbl_emir.setItem(i, j, it)

        prj_rows = self.repo.conn.execute(
            "SELECT * FROM erp_proje_masraf WHERE firma_id = ? ORDER BY id DESC", (self.firma_id,)
        ).fetchall()
        self.tbl_proje.setRowCount(len(prj_rows))
        for i, p in enumerate(prj_rows):
            butce = float(p["butce"] or 0.0)
            gelir = float(p["gelir"] or 0.0)
            gider = float(p["gider"] or 0.0)
            kar = round(gelir - gider, 2)
            marj = round((kar / gelir) * 100.0, 1) if gelir > 0 else 0.0
            sapma = round(butce - gider, 2)
            vals = [
                str(p["proje_kodu"]),
                str(p["proje_adi"]),
                fmt_money(butce),
                fmt_money(gelir),
                fmt_money(gider),
                fmt_money(kar),
                f"% {marj:.1f}",
                fmt_money(sapma),
            ]
            for j, val in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(val)
                if j >= 2:
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                self.tbl_proje.setItem(i, j, it)

        self._up_kpi["recete_adedi"].setText(f"{len(rec_rows)} Kalem")
        self._up_kpi["uretim_emri"].setText(f"{len(emir_rows)} Emir")
        self._up_kpi["toplam_maliyet"].setText(f"{fmt_money(tot_uretim_mal)} ₺")
        self._up_kpi["aktif_proje"].setText(f"{len(prj_rows)} Proje")
        self.lbl_ozet.setText(
            f"Reçete Kalemi: {len(rec_rows)}  |  Üretim Emri: {len(emir_rows)}  |  "
            f"Toplam Üretim Maliyeti: {fmt_money(tot_uretim_mal)} ₺  |  Proje / Masraf Merkezi: {len(prj_rows)}"
        )

    def active_report_table(self) -> tuple[QtWidgets.QTableWidget, str, str]:
        idx = self.tabs.currentIndex()
        m = {
            0: (self.tbl_recete, "Ürün Reçeteleri (BOM) Listesi"),
            1: (self.tbl_emir, "Üretim Emirleri ve Maliyet Listesi"),
            2: (self.tbl_proje, "Masraf Merkezi ve Proje Kârlılığı"),
        }
        tbl, title = m.get(idx, (self.tbl_recete, "Üretim ve Proje"))
        return tbl, title, self.lbl_ozet.text()

    def export_csv(self, file_path: str | None = None) -> str | None:
        from zirvepardus.ui.erp_forms.erp_ux_helpers import export_table_to_csv

        tbl, _, _ = self.active_report_table()
        return export_table_to_csv(tbl, "uretim_proje_021100", parent=self, file_path=file_path)

    def export_pdf(self, file_path: str | None = None) -> str | None:
        from zirvepardus.ui.erp_forms.erp_ux_helpers import export_table_to_pdf

        tbl, title, summary = self.active_report_table()
        firma = self.repo.get_firma(self.firma_id) or {}
        kpis = [
            ("Reçete (BOM)", self._up_kpi["recete_adedi"].text()),
            ("Üretim Emri", self._up_kpi["uretim_emri"].text()),
            ("Üretim Maliyeti", self._up_kpi["toplam_maliyet"].text()),
            ("Aktif Proje", self._up_kpi["aktif_proje"].text()),
        ]
        return export_table_to_pdf(
            tbl,
            title,
            default_name="uretim_proje_021100",
            firma_info=firma,
            profil=self.profil,
            summary_text=summary,
            kpis=kpis,
            include_signature=True,
            parent=self,
            file_path=file_path,
        )
