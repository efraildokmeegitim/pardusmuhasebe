"""Logo Tiger 3 Enterprise, Mikro Jump/Fly v17 ve Zirve Finansman için:
ErpFinansAnalizWidget (044100):
  1. Cari Yaşlandırma (0-30 / 31-60 / 61-90 / 90+ Gün FIFO Analizi)
  2. Cari Bakiye & Form BA/BS Resmî Mutabakat Mektubu (A4 PDF)
  3. Döviz Kurları & 646/656 Kambiyo Kâr/Zarar Değerleme Fişi
  4. CFO Finansal Rasyolar & 30/60/90 Gün Nakit Akışı Projeksiyonu
"""

from __future__ import annotations

from datetime import date
from html import escape
from typing import Any, Callable

from PyQt5 import QtCore, QtGui, QtPrintSupport, QtWidgets

from zirvepardus.db.repository import Repository, fmt_money
from zirvepardus.ui.erp_forms.irsaliye_cek_modules import (
    _erp_browser_banner,
    _erp_btn,
    _erp_kpi_strip,
    _erp_table_css,
)
from zirvepardus.ui.erp_forms.pickers import _theme_colors


def _parse_num(raw: str) -> float:
    txt = (raw or "").strip().replace("₺", "").replace("TL", "").strip()
    if not txt:
        return 0.0
    if "," in txt and "." in txt:
        if txt.rfind(",") > txt.rfind("."):
            txt = txt.replace(".", "").replace(",", ".")
        else:
            txt = txt.replace(",", "")
    elif "," in txt:
        txt = txt.replace(",", ".")
    try:
        return float(txt)
    except ValueError:
        return 0.0


def _compute_fifo_aging(hareketler: list[dict[str, Any]], as_of: date) -> tuple[str, list[float]]:
    """Cari hareketleri FIFO mantığıyla kapatıp açık bakiyeyi 0-30, 31-60, 61-90, 90+ kovalarına ayırır."""
    net = round(sum(float(h.get("borc") or 0.0) - float(h.get("alacak") or 0.0) for h in hareketler), 2)
    if abs(net) < 0.01:
        return "-", [0.0, 0.0, 0.0, 0.0]

    yon = "B" if net > 0 else "A"
    hedef = abs(net)
    # En yeniden eskiye doğru açık bakiyeyi eşleştir (kalan en eski kalemlerin yaşını bul)
    buckets = [0.0, 0.0, 0.0, 0.0]
    kalan = hedef
    for h in reversed(hareketler):
        if kalan <= 0.004:
            break
        tutar = float(h.get("borc") or 0.0) if yon == "B" else float(h.get("alacak") or 0.0)
        if tutar <= 0.004:
            continue
        pay = min(kalan, tutar)
        kalan = round(kalan - pay, 2)
        try:
            hd = date.fromisoformat(str(h.get("tarih") or as_of.isoformat())[:10])
        except ValueError:
            hd = as_of
        gun = max(0, (as_of - hd).days)
        if gun <= 30:
            buckets[0] += pay
        elif gun <= 60:
            buckets[1] += pay
        elif gun <= 90:
            buckets[2] += pay
        else:
            buckets[3] += pay
    if kalan > 0.004:
        buckets[3] += kalan
    return yon, [round(x, 2) for x in buckets]


class ErpFinansAnalizWidget(QtWidgets.QWidget):
    """Cari Yaşlandırma, Mutabakat, Kur Değerleme ve Nakit Akışı Merkezi (044100)."""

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
        self._updating_kur = False

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(8)

        root.addWidget(_erp_browser_banner(profil, "044100", "Cari Yaşlandırma, Mutabakat, Kur Değerleme ve Nakit Akışı"))

        kpi_row, self._fa_kpi = _erp_kpi_strip(
            [
                ("toplam_alacak", "TOPLAM TİCARİ ALACAK", "#0F766E"),
                ("toplam_borc", "TOPLAM TİCARİ BORÇ", "#B91C1C"),
                ("vade_90", "90+ GÜN VADESİ GEÇEN", "#B45309"),
                ("net_isletme", "NET İŞLETME SERMAYESİ", "#1D4ED8"),
            ]
        )
        root.addLayout(kpi_row)

        self.tabs = QtWidgets.QTabWidget()
        self.tabs.setStyleSheet(
            "QTabBar::tab { background: #E2E8F0; color: #1E293B; padding: 7px 16px; "
            "font-weight: bold; font-size: 11px; min-width: 140px; } "
            f"QTabBar::tab:selected {{ background: #FFFFFF; color: {hdr_bg}; border-top: 3px solid {acc_col}; }}"
        )
        self.tabs.addTab(self._build_yaslandirma_tab(), "1. Cari Yaşlandırma (0-90+)")
        self.tabs.addTab(self._build_mutabakat_tab(), "2. Bakiye & BA/BS Mutabakat")
        self.tabs.addTab(self._build_kur_tab(), "3. Döviz & 646/656 Kur Değerleme")
        self.tabs.addTab(self._build_rasyo_tab(), "4. CFO Rasyolar & Nakit Akışı")
        root.addWidget(self.tabs, 1)

        self.lbl_ozet = QtWidgets.QLabel("Finansal analiz verileri yükleniyor...")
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

    def _build_yaslandirma_tab(self) -> QtWidgets.QWidget:
        w = QtWidgets.QWidget()
        v = QtWidgets.QVBoxLayout(w)
        v.setContentsMargins(8, 8, 8, 8)
        v.setSpacing(8)

        bar = QtWidgets.QHBoxLayout()
        bar.addWidget(QtWidgets.QLabel("Rapor Tarihi:"))
        self.dt_yas_tarih = QtWidgets.QDateEdit(QtCore.QDate.currentDate())
        self.dt_yas_tarih.setCalendarPopup(True)
        self.dt_yas_tarih.setDisplayFormat("dd.MM.yyyy")
        bar.addWidget(self.dt_yas_tarih)

        bar.addWidget(QtWidgets.QLabel("Bakiye Yönü:"))
        self.cmb_yas_yon = QtWidgets.QComboBox()
        for lbl, val in [("Tümü", "TUMU"), ("Alacaklarımız (B)", "B"), ("Borçlarımız (A)", "A")]:
            self.cmb_yas_yon.addItem(lbl, val)
        self.cmb_yas_yon.currentIndexChanged.connect(self.refresh_yaslandirma)
        bar.addWidget(self.cmb_yas_yon)

        self.txt_yas_ara = QtWidgets.QLineEdit()
        self.txt_yas_ara.setPlaceholderText("Cari kodu veya ünvan ara...")
        self.txt_yas_ara.setClearButtonEnabled(True)
        self.txt_yas_ara.textChanged.connect(self.refresh_yaslandirma)
        bar.addWidget(self.txt_yas_ara, 1)

        btn_h = _erp_btn("Yaşlandırma Hesapla", self.profil, accent=True)
        btn_h.clicked.connect(self.refresh_yaslandirma)
        bar.addWidget(btn_h)
        v.addLayout(bar)

        self.tbl_yaslandirma = QtWidgets.QTableWidget(0, 9)
        self.tbl_yaslandirma.setHorizontalHeaderLabels(
            ["Cari Kodu", "Cari Ünvanı", "Yön", "0-30 Gün", "31-60 Gün", "61-90 Gün", "90+ Gün", "Toplam Bakiye", "Risk Durumu"]
        )
        self.tbl_yaslandirma.setStyleSheet(_erp_table_css(self.profil))
        self.tbl_yaslandirma.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_yaslandirma.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_yaslandirma.setAlternatingRowColors(True)
        self.tbl_yaslandirma.verticalHeader().setVisible(False)
        self.tbl_yaslandirma.horizontalHeader().setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
        self.tbl_yaslandirma.setColumnWidth(0, 90)
        self.tbl_yaslandirma.setColumnWidth(2, 48)
        for col in (3, 4, 5, 6, 7):
            self.tbl_yaslandirma.setColumnWidth(col, 102)
        self.tbl_yaslandirma.setColumnWidth(8, 120)
        v.addWidget(self.tbl_yaslandirma, 1)
        return w

    def _build_mutabakat_tab(self) -> QtWidgets.QWidget:
        w = QtWidgets.QWidget()
        v = QtWidgets.QVBoxLayout(w)
        v.setContentsMargins(8, 8, 8, 8)
        v.setSpacing(8)

        bar = QtWidgets.QHBoxLayout()
        bar.addWidget(QtWidgets.QLabel("Cari:"))
        self.cmb_mut_cari = QtWidgets.QComboBox()
        self.cmb_mut_cari.setMinimumWidth(240)
        bar.addWidget(self.cmb_mut_cari)

        bar.addWidget(QtWidgets.QLabel("Yıl / Ay:"))
        self.spn_mut_yil = QtWidgets.QSpinBox()
        self.spn_mut_yil.setRange(2020, 2035)
        self.spn_mut_yil.setValue(QtCore.QDate.currentDate().year())
        bar.addWidget(self.spn_mut_yil)

        self.cmb_mut_ay = QtWidgets.QComboBox()
        aylar = [
            "01 Ocak", "02 Şubat", "03 Mart", "04 Nisan", "05 Mayıs", "06 Haziran",
            "07 Temmuz", "08 Ağustos", "09 Eylül", "10 Ekim", "11 Kasım", "12 Aralık",
        ]
        for idx, ay_ad in enumerate(aylar, start=1):
            self.cmb_mut_ay.addItem(ay_ad, idx)
        self.cmb_mut_ay.setCurrentIndex(max(0, QtCore.QDate.currentDate().month() - 1))
        bar.addWidget(self.cmb_mut_ay)

        btn_calc = _erp_btn("Mutabakat Hesapla", self.profil)
        btn_calc.clicked.connect(self.refresh_mutabakat)
        bar.addWidget(btn_calc)

        btn_pdf = _erp_btn("Resmî Mutabakat Mektubu PDF", self.profil, accent=True)
        btn_pdf.clicked.connect(lambda: self.export_mutabakat_mektubu_pdf())
        bar.addWidget(btn_pdf)
        bar.addStretch(1)
        v.addLayout(bar)

        self.tbl_mutabakat = QtWidgets.QTableWidget(0, 6)
        self.tbl_mutabakat.setHorizontalHeaderLabels(
            ["Cari Kodu", "Cari Ünvanı", "VKN / TCKN", "Dönem Fatura Adedi", "Fatura Matrahı (TL)", "Dönem Sonu Bakiye"]
        )
        self.tbl_mutabakat.setStyleSheet(_erp_table_css(self.profil))
        self.tbl_mutabakat.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_mutabakat.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_mutabakat.setAlternatingRowColors(True)
        self.tbl_mutabakat.verticalHeader().setVisible(False)
        self.tbl_mutabakat.horizontalHeader().setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
        v.addWidget(self.tbl_mutabakat, 1)
        return w

    def _build_kur_tab(self) -> QtWidgets.QWidget:
        w = QtWidgets.QWidget()
        v = QtWidgets.QVBoxLayout(w)
        v.setContentsMargins(8, 8, 8, 8)
        v.setSpacing(8)

        bar = QtWidgets.QHBoxLayout()
        bar.addWidget(QtWidgets.QLabel("Değerleme Tarihi:"))
        self.dt_kur_tarih = QtWidgets.QDateEdit(QtCore.QDate.currentDate())
        self.dt_kur_tarih.setCalendarPopup(True)
        self.dt_kur_tarih.setDisplayFormat("dd.MM.yyyy")
        bar.addWidget(self.dt_kur_tarih)

        btn_recalc = _erp_btn("Kur Farkı Hesapla", self.profil)
        btn_recalc.clicked.connect(self._recalc_kur_table)
        bar.addWidget(btn_recalc)

        btn_post = _erp_btn("646 / 656 Kur Değerleme Fişi Kes", self.profil, accent=True)
        btn_post.clicked.connect(self.post_kur_degerleme_fisi)
        bar.addWidget(btn_post)
        bar.addStretch(1)
        v.addLayout(bar)

        self.tbl_kur = QtWidgets.QTableWidget(0, 7)
        self.tbl_kur.setHorizontalHeaderLabels(
            ["Döviz", "Açıklama", "Döviz Bakiyesi", "Maliyet Kuru", "TCMB Değerleme Kuru", "Kur Farkı (TL)", "Muhasebe Hesabı"]
        )
        self.tbl_kur.setStyleSheet(_erp_table_css(self.profil))
        self.tbl_kur.setAlternatingRowColors(True)
        self.tbl_kur.verticalHeader().setVisible(False)
        self.tbl_kur.horizontalHeader().setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
        v.addWidget(self.tbl_kur, 1)

        default_rates = [
            ["USD", "Amerikan Doları (TCMB Efektif/Döviz Alış)", "0.00", "38.20", "40.15", "0,00", "102.02"],
            ["EUR", "Euro (TCMB Döviz Alış)", "0.00", "41.50", "43.40", "0,00", "102.02"],
            ["GBP", "İngiliz Sterlini", "0.00", "49.10", "51.00", "0,00", "102.02"],
            ["CHF", "İsviçre Frangı", "0.00", "43.00", "44.60", "0,00", "102.02"],
            ["XAU", "Altın (Gram / TL Değerleme)", "0.00", "3850.00", "4120.00", "0,00", "102.02"],
        ]
        self._updating_kur = True
        self.tbl_kur.setRowCount(len(default_rates))
        for i, row in enumerate(default_rates):
            for j, val in enumerate(row):
                it = QtWidgets.QTableWidgetItem(val)
                if j in (0, 1, 5):
                    it.setFlags(it.flags() & ~QtCore.Qt.ItemIsEditable)
                if j in (2, 3, 4, 5):
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                self.tbl_kur.setItem(i, j, it)
        self._updating_kur = False
        self.tbl_kur.itemChanged.connect(self._on_kur_item_changed)
        return w

    def _build_rasyo_tab(self) -> QtWidgets.QWidget:
        w = QtWidgets.QWidget()
        v = QtWidgets.QVBoxLayout(w)
        v.setContentsMargins(8, 8, 8, 8)
        v.setSpacing(8)

        self.tbl_rasyo = QtWidgets.QTableWidget(0, 4)
        self.tbl_rasyo.setHorizontalHeaderLabels(["Finansal Gösterge / Rasyo", "Hesaplanan Değer", "Hedef / Referans", "CFO Yorumu"])
        self.tbl_rasyo.setStyleSheet(_erp_table_css(self.profil))
        self.tbl_rasyo.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_rasyo.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_rasyo.setAlternatingRowColors(True)
        self.tbl_rasyo.verticalHeader().setVisible(False)
        self.tbl_rasyo.horizontalHeader().setSectionResizeMode(3, QtWidgets.QHeaderView.Stretch)
        self.tbl_rasyo.setColumnWidth(0, 260)
        self.tbl_rasyo.setColumnWidth(1, 155)
        self.tbl_rasyo.setColumnWidth(2, 155)
        v.addWidget(self.tbl_rasyo, 1)
        return w

    def _on_kur_item_changed(self, item: QtWidgets.QTableWidgetItem) -> None:
        if self._updating_kur or item.column() not in (2, 3, 4):
            return
        self._recalc_kur_table()

    def _recalc_kur_table(self) -> float:
        self._updating_kur = True
        tot_fark = 0.0
        for r in range(self.tbl_kur.rowCount()):
            dov_mik = _parse_num(self.tbl_kur.item(r, 2).text() if self.tbl_kur.item(r, 2) else "0")
            maliyet = _parse_num(self.tbl_kur.item(r, 3).text() if self.tbl_kur.item(r, 3) else "0")
            degerleme = _parse_num(self.tbl_kur.item(r, 4).text() if self.tbl_kur.item(r, 4) else "0")
            fark = round(dov_mik * (degerleme - maliyet), 2)
            tot_fark += fark
            it = self.tbl_kur.item(r, 5)
            if it:
                it.setText(fmt_money(fark))
                it.setForeground(QtGui.QColor("#0F766E" if fark >= 0 else "#B91C1C"))
        self._updating_kur = False
        return round(tot_fark, 2)

    def post_kur_degerleme_fisi(self) -> int | None:
        self._recalc_kur_table()
        satirlar: list[dict[str, Any]] = []
        for r in range(self.tbl_kur.rowCount()):
            dov_kod = (self.tbl_kur.item(r, 0).text() if self.tbl_kur.item(r, 0) else "USD").strip()
            dov_mik = _parse_num(self.tbl_kur.item(r, 2).text() if self.tbl_kur.item(r, 2) else "0")
            maliyet = _parse_num(self.tbl_kur.item(r, 3).text() if self.tbl_kur.item(r, 3) else "0")
            degerleme = _parse_num(self.tbl_kur.item(r, 4).text() if self.tbl_kur.item(r, 4) else "0")
            fark = round(dov_mik * (degerleme - maliyet), 2)
            if abs(fark) < 0.01:
                continue
            hesap_kod = (self.tbl_kur.item(r, 6).text() if self.tbl_kur.item(r, 6) else "102.02").strip() or "102.02"
            if not self.repo.get_hesap(self.firma_id, hesap_kod):
                self.repo.upsert_hesap(self.firma_id, hesap_kod, "Döviz Mevduat Hesabı", tip="AKTIF", detay=1)
            if fark > 0:
                if not self.repo.get_hesap(self.firma_id, "646.01"):
                    self.repo.upsert_hesap(self.firma_id, "646.01", "Kambiyo Kârları", tip="GELIR_TABLOSU", detay=1)
                satirlar.append({"hesap_kodu": hesap_kod, "aciklama": f"{dov_kod} Kur Değerleme Artışı", "borc": fark, "alacak": 0.0})
                satirlar.append({"hesap_kodu": "646.01", "aciklama": f"{dov_kod} Kambiyo Kârı", "borc": 0.0, "alacak": fark})
            else:
                zarar = abs(fark)
                if not self.repo.get_hesap(self.firma_id, "656.01"):
                    self.repo.upsert_hesap(self.firma_id, "656.01", "Kambiyo Zararları", tip="GELIR_TABLOSU", detay=1)
                satirlar.append({"hesap_kodu": "656.01", "aciklama": f"{dov_kod} Kambiyo Zararı", "borc": zarar, "alacak": 0.0})
                satirlar.append({"hesap_kodu": hesap_kod, "aciklama": f"{dov_kod} Kur Değerleme Düşüşü", "borc": 0.0, "alacak": zarar})
        if not satirlar:
            return None
        fis_id = self.repo.save_muhasebe_fisi(
            firma_id=self.firma_id,
            fis_turu="MAHSUP",
            tarih=self.dt_kur_tarih.date().toString("yyyy-MM-dd"),
            aciklama="Dönem Sonu 646 / 656 Kur Değerleme Fişi",
            satirlar=satirlar,
        )
        self.refresh_all()
        self.veri_degisti.emit()
        return fis_id

    def refresh_yaslandirma(self) -> None:
        rapor_iso = self.dt_yas_tarih.date().toString("yyyy-MM-dd")
        as_of = date.fromisoformat(rapor_iso)
        yon_f = str(self.cmb_yas_yon.currentData() or "TUMU")
        ara = self.txt_yas_ara.text().strip().lower()
        cariler = self.repo.list_cariler(self.firma_id)

        rows: list[tuple[str, str, str, list[float], float]] = []
        tot_b = [0.0, 0.0, 0.0, 0.0]
        tot_alacak = tot_borc = tot_90 = 0.0

        for c in cariler:
            kod = str(c.get("kod") or "")
            unvan = str(c.get("unvan") or "")
            if ara and ara not in kod.lower() and ara not in unvan.lower():
                continue
            ekstre = self.repo.get_cari_ekstre(int(c["id"]), bitis_tarih=rapor_iso)
            yon, buckets = _compute_fifo_aging(ekstre, as_of)
            toplam = round(sum(buckets), 2)
            if yon == "B":
                tot_alacak += toplam
                tot_90 += buckets[3]
            elif yon == "A":
                tot_borc += toplam
            if yon_f != "TUMU" and yon != yon_f:
                continue
            if toplam < 0.01:
                continue
            for idx in range(4):
                tot_b[idx] += buckets[idx]
            rows.append((kod, unvan, yon, buckets, toplam))

        self.tbl_yaslandirma.setRowCount(len(rows) + 1)
        risk_fg = QtGui.QColor("#B91C1C")
        ok_fg = QtGui.QColor("#0F766E")
        bold = QtGui.QFont()
        bold.setBold(True)

        for i, (kod, unvan, yon, buckets, toplam) in enumerate(rows):
            risk = "GECİKMİŞ (90+)" if buckets[3] > 0.01 else ("TAKİPTE (61-90)" if buckets[2] > 0.01 else "NORMAL")
            vals = [
                kod,
                unvan,
                yon,
                fmt_money(buckets[0]),
                fmt_money(buckets[1]),
                fmt_money(buckets[2]),
                fmt_money(buckets[3]),
                fmt_money(toplam),
                risk,
            ]
            for j, val in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(val)
                if j == 2:
                    it.setTextAlignment(QtCore.Qt.AlignCenter)
                elif j in (3, 4, 5, 6, 7):
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                if j in (6, 8) and buckets[3] > 0.01:
                    it.setFont(bold)
                    it.setForeground(risk_fg)
                elif j == 8:
                    it.setForeground(ok_fg)
                self.tbl_yaslandirma.setItem(i, j, it)

        t_row = len(rows)
        tot_bg = QtGui.QColor("#1B365D" if not self.is_mikro else "#263238")
        tot_fg = QtGui.QColor("#FFFFFF")
        t_vals = [
            "",
            f"YAŞLANDIRMA GENEL TOPLAMI ({len(rows)} Cari)",
            "",
            fmt_money(tot_b[0]),
            fmt_money(tot_b[1]),
            fmt_money(tot_b[2]),
            fmt_money(tot_b[3]),
            fmt_money(sum(tot_b)),
            "",
        ]
        for j, val in enumerate(t_vals):
            it = QtWidgets.QTableWidgetItem(val)
            it.setFont(bold)
            it.setBackground(tot_bg)
            it.setForeground(tot_fg)
            if j in (3, 4, 5, 6, 7):
                it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
            self.tbl_yaslandirma.setItem(t_row, j, it)

        self._fa_kpi["toplam_alacak"].setText(f"{fmt_money(tot_alacak)} ₺")
        self._fa_kpi["toplam_borc"].setText(f"{fmt_money(tot_borc)} ₺")
        self._fa_kpi["vade_90"].setText(f"{fmt_money(tot_90)} ₺")
        self.lbl_ozet.setText(
            f"Yaşlandırılan Cari: {len(rows)}  |  Ticari Alacak: {fmt_money(tot_alacak)} ₺  |  "
            f"Ticari Borç: {fmt_money(tot_borc)} ₺  |  90+ Gün Geciken: {fmt_money(tot_90)} ₺"
        )

    def refresh_mutabakat(self) -> None:
        cariler = self.repo.list_cariler(self.firma_id)
        prev_cid = self.cmb_mut_cari.currentData()
        self.cmb_mut_cari.blockSignals(True)
        self.cmb_mut_cari.clear()
        for c in cariler:
            self.cmb_mut_cari.addItem(f"{c['kod']} - {c['unvan']}", int(c["id"]))
        if prev_cid is not None:
            idx = self.cmb_mut_cari.findData(prev_cid)
            if idx >= 0:
                self.cmb_mut_cari.setCurrentIndex(idx)
        self.cmb_mut_cari.blockSignals(False)

        yil = int(self.spn_mut_yil.value())
        ay = int(self.cmb_mut_ay.currentData() or 1)
        self.tbl_mutabakat.setRowCount(len(cariler))
        for i, c in enumerate(cariler):
            m = self.repo.get_cari_babs_mutabakat(self.firma_id, int(c["id"]), yil, ay)
            bak = float(m.get("donem_sonu_bakiye") or 0.0)
            yon = str(m.get("bakiye_yonu") or "")
            vals = [
                str(c.get("kod") or ""),
                str(c.get("unvan") or ""),
                str(c.get("vergi_no") or "-"),
                str(m.get("fatura_adedi") or 0),
                fmt_money(m.get("matrah_toplam") or 0.0),
                f"{fmt_money(bak)} ₺ ({yon})" if yon else fmt_money(bak),
            ]
            for j, val in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(val)
                if j == 0:
                    it.setData(QtCore.Qt.UserRole, int(c["id"]))
                if j >= 3:
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                self.tbl_mutabakat.setItem(i, j, it)

    def export_mutabakat_mektubu_pdf(self, file_path: str | None = None) -> str | None:
        cid = self.cmb_mut_cari.currentData()
        if not cid:
            return None
        yil = int(self.spn_mut_yil.value())
        ay = int(self.cmb_mut_ay.currentData() or 1)
        firma = self.repo.get_firma(self.firma_id) or {}
        cari = self.repo.get_cari(int(cid)) or {}
        m = self.repo.get_cari_babs_mutabakat(self.firma_id, int(cid), yil, ay)

        if not file_path:
            default_fn = f"mutabakat_{cari.get('kod', 'cari')}_{yil}_{ay:02d}.pdf"
            chosen, _ = QtWidgets.QFileDialog.getSaveFileName(self, "Mutabakat Mektubu PDF Kaydet", default_fn, "PDF (*.pdf)")
            if not chosen:
                return None
            file_path = chosen

        bak = float(m.get("donem_sonu_bakiye") or 0.0)
        yon = "BORÇLU" if m.get("bakiye_yonu") == "B" else ("ALACAKLI" if m.get("bakiye_yonu") == "A" else "BAKİYE SIFIR")
        html = f"""
        <html><body style="font-family: DejaVu Sans, sans-serif; font-size: 10.5pt; color: #1E293B;">
          <div style="border-bottom: 3px solid {self._hdr_bg}; padding-bottom: 8px; margin-bottom: 14px;">
            <h2 style="margin:0; color:{self._hdr_bg};">RESMÎ CARİ BAKİYE &amp; BA/BS MUTABAKAT MEKTUBU</h2>
            <p style="margin:4px 0 0 0; color:#475569;">Dönem: <b>{ay:02d}/{yil}</b> &nbsp;|&nbsp; Düzenleme Tarihi: <b>{date.today().strftime('%d.%m.%Y')}</b></p>
          </div>
          <table width="100%" cellspacing="0" cellpadding="6" style="border:1px solid #CBD5E1; margin-bottom:14px;">
            <tr><td width="50%"><b>GÖNDEREN FİRMA:</b><br/>{escape(str(firma.get('unvan') or ''))}<br/>VKN: {escape(str(firma.get('vergi_no') or '-'))}</td>
                <td width="50%"><b>MUHATAP CARİ:</b><br/>{escape(str(cari.get('unvan') or ''))}<br/>VKN/TCKN: {escape(str(cari.get('vergi_no') or '-'))}</td></tr>
          </table>
          <p>Sayın Yetkili,<br/>Şirketimiz kayıtlarına göre <b>{ay:02d}/{yil}</b> dönemi itibarıyla cari hesap ve Form Ba/Bs mutabakat özetimiz aşağıdadır:</p>
          <table width="100%" cellspacing="0" cellpadding="8" style="border-collapse:collapse; border:1px solid #94A3B8; margin:12px 0;">
            <tr style="background:{self._hdr_bg}; color:#FFFFFF;"><th align="left">Mutabakat Kalemi</th><th align="right">Değer</th></tr>
            <tr><td style="border:1px solid #CBD5E1;">Dönem Fatura Adedi</td><td align="right" style="border:1px solid #CBD5E1;">{int(m.get('fatura_adedi') or 0)} Adet</td></tr>
            <tr><td style="border:1px solid #CBD5E1;">Dönem Fatura Matrah Toplamı (KDV Hariç)</td><td align="right" style="border:1px solid #CBD5E1;">{fmt_money(m.get('matrah_toplam') or 0.0)} TL</td></tr>
            <tr><td style="border:1px solid #CBD5E1;">Dönem Sonu Net Bakiye ({yon})</td><td align="right" style="border:1px solid #CBD5E1;"><b>{fmt_money(bak)} TL</b></td></tr>
          </table>
          <p style="margin-top:16px;">[ &nbsp; ] Kayıtlarınızla <b>MUTABIKIZ</b>. &nbsp;&nbsp;&nbsp; [ &nbsp; ] <b>MUTABIK DEĞİLİZ</b> (Ekstre ektedir).</p>
          <table width="100%" style="margin-top:34px;">
            <tr><td align="center"><b>{escape(str(firma.get('unvan') or ''))}</b><br/><br/>Kaşe / İmza</td>
                <td align="center"><b>{escape(str(cari.get('unvan') or ''))}</b><br/><br/>Kaşe / İmza</td></tr>
          </table>
        </body></html>
        """
        printer = QtPrintSupport.QPrinter(QtPrintSupport.QPrinter.HighResolution)
        printer.setOutputFormat(QtPrintSupport.QPrinter.PdfFormat)
        printer.setOutputFileName(file_path)
        doc = QtGui.QTextDocument()
        doc.setHtml(html)
        doc.print_(printer)
        return file_path

    def refresh_rasyolar(self) -> None:
        bil = self.repo.get_bilanco(self.firma_id)
        gt = self.repo.get_gelir_tablosu(self.firma_id)
        donen = float(bil.get("top_donen") or 0.0)
        kvyk = float(bil.get("top_kvyk") or 0.0)
        uvyk = float(bil.get("top_uvyk") or 0.0)
        ozkay = float(bil.get("top_ozkaynak") or 0.0)
        net_isl = round(donen - kvyk, 2)

        kasa_b = sum(float(k.get("bakiye") or 0.0) for k in self.repo.list_kasalar(self.firma_id))
        banka_b = sum(float(b.get("bakiye") or 0.0) for b in self.repo.list_bankalar(self.firma_id))
        hazir = round(kasa_b + banka_b, 2)

        cari_oran = round(donen / kvyk, 2) if kvyk > 0.01 else 0.0
        nakit_oran = round(hazir / kvyk, 2) if kvyk > 0.01 else 0.0
        net_satis = float(gt.get("net_satislar") or 0.0)
        brut_kar = float(gt.get("brut_satis_kari") or 0.0)
        net_kar = float(gt.get("donem_net_kari") or 0.0)
        brut_marj = round((brut_kar / net_satis) * 100.0, 2) if net_satis > 0.01 else 0.0
        net_marj = round((net_kar / net_satis) * 100.0, 2) if net_satis > 0.01 else 0.0
        borc_ozk = round((kvyk + uvyk) / ozkay, 2) if ozkay > 0.01 else 0.0

        cekler = self.repo.list_cek_senetler(self.firma_id)
        tahsil_cek = sum(float(c.get("tutar") or 0.0) for c in cekler if c.get("durum") == "PORTFOYDE")
        odeme_cek = sum(float(c.get("tutar") or 0.0) for c in cekler if c.get("durum") == "VERILDI")
        nakit_proj = round(hazir + tahsil_cek - odeme_cek, 2)

        rows = [
            ("Cari Oran (Dönen Varlıklar / KVYK)", f"{cari_oran:.2f}x", ">= 1.50x", "Kısa vadeli borç ödeme gücü güçlü." if cari_oran >= 1.5 else "Likidite yakından izlenmeli."),
            ("Nakit Oran (Hazır Değerler / KVYK)", f"{nakit_oran:.2f}x", ">= 0.20x", "Anlık nakit rezervi yeterli." if nakit_oran >= 0.2 else "Nakit tamponu artırılmalı."),
            ("Net İşletme Sermayesi (Dönen - KVYK)", f"{fmt_money(net_isl)} ₺", "> 0,00 ₺", "Pozitif işletme sermayesi." if net_isl > 0 else "Negatif işletme sermayesi riski."),
            ("Brüt Kâr Marjı (%)", f"% {brut_marj:.2f}", ">= % 20,00", "Ticari mal kârlılığı sağlıklı." if brut_marj >= 20 else "Maliyet/fiyat optimizasyonu önerilir."),
            ("Net Kâr Marjı (%)", f"% {net_marj:.2f}", ">= % 10,00", "Dönem net verimliliği iyi." if net_marj >= 10 else "Faaliyet giderleri gözden geçirilmeli."),
            ("Toplam Borç / Özkaynak Kaldıracı", f"{borc_ozk:.2f}x", "<= 1.50x", "Özkaynak yapısı dengeli." if borc_ozk <= 1.5 else "Yüksek finansal kaldıraç."),
            ("30-90 Gün Net Nakit Projeksiyonu", f"{fmt_money(nakit_proj)} ₺", f"Hazır: {fmt_money(hazir)} ₺", f"Portföy Çek (+{fmt_money(tahsil_cek)} ₺) / Verilen (-{fmt_money(odeme_cek)} ₺)"),
        ]
        self.tbl_rasyo.setRowCount(len(rows))
        for i, row in enumerate(rows):
            for j, val in enumerate(row):
                it = QtWidgets.QTableWidgetItem(val)
                if j == 1:
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                    f = QtGui.QFont()
                    f.setBold(True)
                    it.setFont(f)
                self.tbl_rasyo.setItem(i, j, it)
        self._fa_kpi["net_isletme"].setText(f"{fmt_money(net_isl)} ₺")

    def active_report_table(self) -> tuple[QtWidgets.QTableWidget, str, str]:
        idx = self.tabs.currentIndex()
        m = {
            0: (self.tbl_yaslandirma, "Cari Yaşlandırma Raporu (0-90+ Gün)"),
            1: (self.tbl_mutabakat, "Cari Bakiye & BA/BS Mutabakat Listesi"),
            2: (self.tbl_kur, "Döviz Kurları & Kur Değerleme Tablosu"),
            3: (self.tbl_rasyo, "CFO Finansal Rasyolar & Nakit Akışı"),
        }
        tbl, title = m.get(idx, (self.tbl_yaslandirma, "Finansal Analiz"))
        return tbl, title, self.lbl_ozet.text()

    def export_csv(self, file_path: str | None = None) -> str | None:
        from zirvepardus.ui.erp_forms.erp_ux_helpers import export_table_to_csv

        tbl, _, _ = self.active_report_table()
        return export_table_to_csv(tbl, "finans_analiz_044100", parent=self, file_path=file_path)

    def export_pdf(self, file_path: str | None = None) -> str | None:
        from zirvepardus.ui.erp_forms.erp_ux_helpers import export_table_to_pdf

        tbl, title, summary = self.active_report_table()
        firma = self.repo.get_firma(self.firma_id) or {}
        kpis = [
            ("Ticari Alacak", self._fa_kpi["toplam_alacak"].text()),
            ("Ticari Borç", self._fa_kpi["toplam_borc"].text()),
            ("90+ Gün Geciken", self._fa_kpi["vade_90"].text()),
            ("Net İşletme Sermayesi", self._fa_kpi["net_isletme"].text()),
        ]
        return export_table_to_pdf(
            tbl,
            title,
            default_name="finans_analiz_044100",
            firma_info=firma,
            profil=self.profil,
            summary_text=summary,
            kpis=kpis,
            include_signature=True,
            parent=self,
            file_path=file_path,
        )

    def refresh_all(self) -> None:
        self.refresh_yaslandirma()
        self.refresh_mutabakat()
        self._recalc_kur_table()
        self.refresh_rasyolar()
