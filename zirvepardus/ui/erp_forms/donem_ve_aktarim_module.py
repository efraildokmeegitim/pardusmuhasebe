"""Logo Tiger 3 Enterprise, Mikro Jump/Fly v17 ve Zirve Finansman için:
1. ErpVeriAktarimWidget (502100): Toplu Excel / CSV Veri Aktarım ve Açılış Fişi Sihirbazı
2. ErpDonemSonuWidget   (088000): Dönem Sonu 7/A Yansıtma, 690 Gelir-Gider Kapatma ve Kapanış Sihirbazı
"""

from __future__ import annotations

import csv
from pathlib import Path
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

# TDHP 7/A -> Yansıtma ve Gelir Tablosu Hesap Eşleşmesi
_TDHP_7A_MAP: dict[str, tuple[str, str, str]] = {
    "710": ("711.01", "151.01", "Direkt İlk Madde Malzeme Yansıtma"),
    "720": ("721.01", "151.01", "Direkt İşçilik Giderleri Yansıtma"),
    "730": ("731.01", "151.01", "Genel Üretim Giderleri Yansıtma"),
    "740": ("741.01", "622.01", "Hizmet Üretim Maliyeti Yansıtma"),
    "750": ("751.01", "630.01", "Ar-Ge Giderleri Yansıtma"),
    "760": ("761.01", "631.01", "Pazarlama Satış Dağıtım Yansıtma"),
    "770": ("771.01", "632.01", "Genel Yönetim Giderleri Yansıtma"),
    "780": ("781.01", "660.01", "Finansman Giderleri Yansıtma"),
}


def _parse_float(raw: str) -> float:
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


class ErpVeriAktarimWidget(QtWidgets.QWidget):
    """Toplu Excel / CSV Veri Aktarım ve Açılış Fişi Sihirbazı (502100)."""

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
        self._son_islem = "Hazır"

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(8)

        root.addWidget(_erp_browser_banner(profil, "502100", "Toplu Excel / CSV Veri Aktarım ve Açılış Fişi Sihirbazı"))

        kpi_row, self._akt_kpi = _erp_kpi_strip(
            [
                ("mevcut_cari", "KAYITLI CARİ KART", hdr_bg),
                ("mevcut_stok", "KAYITLI STOK KARTI", "#0F766E"),
                ("hazir_satir", "ÖNİZLEME SATIRI", acc_col),
                ("son_islem", "SON AKTARIM DURUMU", "#1D4ED8"),
            ]
        )
        root.addLayout(kpi_row)

        self.tabs = QtWidgets.QTabWidget()
        self.tabs.setStyleSheet(
            "QTabBar::tab { background: #E2E8F0; color: #1E293B; padding: 7px 18px; "
            "font-weight: bold; font-size: 11px; min-width: 145px; } "
            f"QTabBar::tab:selected {{ background: #FFFFFF; color: {hdr_bg}; border-top: 3px solid {acc_col}; }}"
        )
        self.tabs.addTab(self._build_cari_tab(), "1. Cari Kartlar (CSV/Excel)")
        self.tabs.addTab(self._build_stok_tab(), "2. Stok Kartları (CSV/Excel)")
        self.tabs.addTab(self._build_mizan_tab(), "3. Mizan / Açılış Fişi Aktar")
        self.tabs.currentChanged.connect(lambda _: self._update_kpis())
        root.addWidget(self.tabs, 1)

        bot = QtWidgets.QHBoxLayout()
        self.lbl_ozet = QtWidgets.QLabel("Şablon CSV indirebilir, örnek veri doldurabilir veya CSV yükleyip aktarabilirsiniz.")
        self.lbl_ozet.setStyleSheet(
            f"background: {light_bg}; border: 1px solid #CBD5E1; border-left: 4px solid {acc_col}; "
            f"padding: 6px 12px; font-weight: bold; font-size: 11px; color: {hdr_bg};"
        )
        bot.addWidget(self.lbl_ozet, 1)
        btn_cls = _erp_btn("ESC • Çıkış" if self.is_mikro else "Kapat [Esc]", profil)
        btn_cls.clicked.connect(self.close_cb)
        bot.addWidget(btn_cls)
        root.addLayout(bot)

        QtWidgets.QShortcut(QtGui.QKeySequence("Escape"), self, self.close_cb)
        self.refresh_all()

    def _build_cari_tab(self) -> QtWidgets.QWidget:
        w = QtWidgets.QWidget()
        v = QtWidgets.QVBoxLayout(w)
        v.setContentsMargins(8, 8, 8, 8)
        v.setSpacing(8)

        bar = QtWidgets.QHBoxLayout()
        for text, accent, cb in [
            ("Şablon CSV Kaydet", False, lambda: self.export_template_csv(0)),
            ("CSV Dosyası Yükle...", False, lambda: self.load_csv_file(0)),
            ("Örnek Cari Doldur", False, self.fill_sample_cari),
            ("Carileri Veritabanına Aktar", True, self.import_cariler_from_table),
        ]:
            b = _erp_btn(text, self.profil, accent=accent)
            b.clicked.connect(cb)
            bar.addWidget(b)
        bar.addStretch(1)
        v.addLayout(bar)

        self.tbl_cari = QtWidgets.QTableWidget(0, 7)
        self.tbl_cari.setHorizontalHeaderLabels(
            ["Cari Kodu", "Ünvan", "Tip (ALICI/SATICI)", "Vergi Dairesi", "VKN / TCKN", "Telefon", "Muhasebe Kodu"]
        )
        self.tbl_cari.setStyleSheet(_erp_table_css(self.profil))
        self.tbl_cari.horizontalHeader().setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
        self.tbl_cari.verticalHeader().setVisible(False)
        v.addWidget(self.tbl_cari, 1)
        return w

    def _build_stok_tab(self) -> QtWidgets.QWidget:
        w = QtWidgets.QWidget()
        v = QtWidgets.QVBoxLayout(w)
        v.setContentsMargins(8, 8, 8, 8)
        v.setSpacing(8)

        bar = QtWidgets.QHBoxLayout()
        for text, accent, cb in [
            ("Şablon CSV Kaydet", False, lambda: self.export_template_csv(1)),
            ("CSV Dosyası Yükle...", False, lambda: self.load_csv_file(1)),
            ("Örnek Stok Doldur", False, self.fill_sample_stok),
            ("Stokları Veritabanına Aktar", True, self.import_stoklar_from_table),
        ]:
            b = _erp_btn(text, self.profil, accent=accent)
            b.clicked.connect(cb)
            bar.addWidget(b)
        bar.addStretch(1)
        v.addLayout(bar)

        self.tbl_stok = QtWidgets.QTableWidget(0, 8)
        self.tbl_stok.setHorizontalHeaderLabels(
            ["Stok Kodu", "Stok Adı", "Barkod", "Birim", "KDV %", "Alış Fiyatı", "Satış Fiyatı", "Kritik Miktar"]
        )
        self.tbl_stok.setStyleSheet(_erp_table_css(self.profil))
        self.tbl_stok.horizontalHeader().setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
        self.tbl_stok.verticalHeader().setVisible(False)
        v.addWidget(self.tbl_stok, 1)
        return w

    def _build_mizan_tab(self) -> QtWidgets.QWidget:
        w = QtWidgets.QWidget()
        v = QtWidgets.QVBoxLayout(w)
        v.setContentsMargins(8, 8, 8, 8)
        v.setSpacing(8)

        bar = QtWidgets.QHBoxLayout()
        bar.addWidget(QtWidgets.QLabel("Fiş Tarihi:"))
        self.dt_acilis = QtWidgets.QDateEdit(QtCore.QDate(QtCore.QDate.currentDate().year(), 1, 1))
        self.dt_acilis.setCalendarPopup(True)
        self.dt_acilis.setDisplayFormat("dd.MM.yyyy")
        bar.addWidget(self.dt_acilis)

        bar.addWidget(QtWidgets.QLabel("Fiş Türü:"))
        self.cmb_fis_turu = QtWidgets.QComboBox()
        self.cmb_fis_turu.addItem("ACILIS (Açılış Fişi)", "ACILIS")
        self.cmb_fis_turu.addItem("MAHSUP (Mizan Aktarım)", "MAHSUP")
        bar.addWidget(self.cmb_fis_turu)

        self.txt_acilis_ack = QtWidgets.QLineEdit("Excel/CSV Toplu Açılış Mizanı Aktarımı")
        self.txt_acilis_ack.setMinimumWidth(220)
        bar.addWidget(self.txt_acilis_ack, 1)

        for text, accent, cb in [
            ("Şablon CSV", False, lambda: self.export_template_csv(2)),
            ("CSV Yükle", False, lambda: self.load_csv_file(2)),
            ("Örnek Mizan", False, self.fill_sample_mizan),
            ("Açılış / Mahsup Fişi Oluştur", True, self.create_acilis_fisi_from_table),
        ]:
            b = _erp_btn(text, self.profil, accent=accent)
            b.clicked.connect(cb)
            bar.addWidget(b)
        v.addLayout(bar)

        self.tbl_mizan = QtWidgets.QTableWidget(0, 4)
        self.tbl_mizan.setHorizontalHeaderLabels(["Hesap Kodu", "Açıklama", "Borç (TL)", "Alacak (TL)"])
        self.tbl_mizan.setStyleSheet(_erp_table_css(self.profil))
        self.tbl_mizan.horizontalHeader().setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
        self.tbl_mizan.verticalHeader().setVisible(False)
        v.addWidget(self.tbl_mizan, 1)

        self.lbl_mizan_denge = QtWidgets.QLabel("Borç: 0,00 ₺  |  Alacak: 0,00 ₺  |  Fark: 0,00 ₺")
        self.lbl_mizan_denge.setStyleSheet("font-weight: bold; color: #1E293B; padding: 4px;")
        v.addWidget(self.lbl_mizan_denge)
        return w

    def _populate_table(self, tbl: QtWidgets.QTableWidget, rows: list[list[str]]) -> None:
        tbl.setRowCount(len(rows))
        for i, row in enumerate(rows):
            for j in range(tbl.columnCount()):
                val = str(row[j]) if j < len(row) else ""
                tbl.setItem(i, j, QtWidgets.QTableWidgetItem(val))
        self._update_kpis()

    def fill_sample_cari(self) -> None:
        self._populate_table(
            self.tbl_cari,
            [
                ["320.901", "PARDUS BULUT BİLİŞİM A.Ş.", "SATICI", "Çankaya VD", "7210445566", "0312 444 00 10", "320.01"],
                ["120.902", "KAYA LOJİSTİK VE TEDARİK LTD.", "ALICI", "Kadıköy VD", "5410998877", "0216 333 22 11", "120.01"],
            ],
        )

    def fill_sample_stok(self) -> None:
        self._populate_table(
            self.tbl_stok,
            [
                ["STK-901", "Kurumsal Masaüstü Linux İş İstasyonu", "8699000100901", "Adet", "20", "18500.00", "24900.00", "3"],
                ["STK-902", "27 inç IPS Muhasebe Monitörü", "8699000100902", "Adet", "20", "4200.00", "5950.00", "5"],
            ],
        )

    def fill_sample_mizan(self) -> None:
        self._populate_table(
            self.tbl_mizan,
            [
                ["100.01", "Kasa Devir Bakiyesi", "25000.00", "0.00"],
                ["102.01", "Banka Devir Bakiyesi", "75000.00", "0.00"],
                ["500.01", "Ortaklar Sermaye Devri", "0.00", "100000.00"],
            ],
        )

    def export_template_csv(self, tab_index: int, file_path: str | None = None) -> str | None:
        spec = {
            0: (
                "sablon_cariler.csv",
                ["kod", "unvan", "cari_tipi", "vergi_dairesi", "vergi_no", "telefon", "muhasebe_kodu"],
                ["120.100", "ÖRNEK MÜŞTERİ LTD. ŞTİ.", "ALICI", "Çankaya VD", "1234567890", "0312 111 22 33", "120.01"],
            ),
            1: (
                "sablon_stoklar.csv",
                ["kod", "ad", "barkod", "birim", "kdv_orani", "alis_fiyati", "satis_fiyati", "kritik_miktar"],
                ["STK-100", "ÖRNEK TİCARİ MAL", "8690000000100", "Adet", "20", "1000.00", "1450.00", "5"],
            ),
            2: (
                "sablon_mizan_acilis.csv",
                ["hesap_kodu", "aciklama", "borc", "alacak"],
                ["100.01", "Dönem Başı Kasa Devri", "10000.00", "0.00"],
            ),
        }
        fname, headers, sample = spec[tab_index]
        if not file_path:
            chosen, _ = QtWidgets.QFileDialog.getSaveFileName(self, "CSV Şablon Kaydet", fname, "CSV (*.csv)")
            if not chosen:
                return None
            file_path = chosen
        with open(file_path, "w", encoding="utf-8-sig", newline="") as fp:
            writer = csv.writer(fp, delimiter=";")
            writer.writerow(headers)
            writer.writerow(sample)
        return file_path

    def load_csv_file(self, tab_index: int, file_path: str | None = None) -> int:
        if not file_path:
            chosen, _ = QtWidgets.QFileDialog.getOpenFileName(self, "CSV Dosyası Seç", "", "CSV (*.csv *.txt)")
            if not chosen:
                return 0
            file_path = chosen
        raw = None
        for enc in ("utf-8-sig", "utf-8", "cp1254"):
            try:
                raw = Path(file_path).read_text(encoding=enc)
                break
            except UnicodeDecodeError:
                continue
        if not raw:
            return 0
        delim = ";" if raw.count(";") >= raw.count(",") else ","
        parsed = list(csv.reader(raw.splitlines(), delimiter=delim))
        if not parsed:
            return 0
        first_l = " ".join(parsed[0]).lower()
        data_rows = parsed[1:] if any(k in first_l for k in ("kod", "unvan", "hesap", "borc")) else parsed
        data_rows = [r for r in data_rows if any(c.strip() for c in r)]
        tbl = (self.tbl_cari, self.tbl_stok, self.tbl_mizan)[tab_index]
        self._populate_table(tbl, data_rows)
        self.tabs.setCurrentIndex(tab_index)
        return len(data_rows)

    def import_cariler_from_table(self) -> int:
        count = 0
        for r in range(self.tbl_cari.rowCount()):
            kod = (self.tbl_cari.item(r, 0).text() if self.tbl_cari.item(r, 0) else "").strip()
            unvan = (self.tbl_cari.item(r, 1).text() if self.tbl_cari.item(r, 1) else "").strip()
            if not kod or not unvan:
                continue
            tip = (self.tbl_cari.item(r, 2).text() if self.tbl_cari.item(r, 2) else "ALICI_SATICI").strip() or "ALICI_SATICI"
            vd = (self.tbl_cari.item(r, 3).text() if self.tbl_cari.item(r, 3) else "").strip()
            vn = (self.tbl_cari.item(r, 4).text() if self.tbl_cari.item(r, 4) else "").strip()
            tel = (self.tbl_cari.item(r, 5).text() if self.tbl_cari.item(r, 5) else "").strip()
            muh = (self.tbl_cari.item(r, 6).text() if self.tbl_cari.item(r, 6) else "120.01").strip() or "120.01"
            self.repo.upsert_cari(
                self.firma_id,
                kod=kod,
                unvan=unvan,
                cari_tipi=tip,
                vergi_dairesi=vd,
                vergi_no=vn,
                telefon=tel,
                muhasebe_kodu=muh,
            )
            count += 1
        self._son_islem = f"{count} Cari Aktarıldı"
        self.refresh_all()
        self.veri_degisti.emit()
        return count

    def import_stoklar_from_table(self) -> int:
        count = 0
        for r in range(self.tbl_stok.rowCount()):
            kod = (self.tbl_stok.item(r, 0).text() if self.tbl_stok.item(r, 0) else "").strip()
            ad = (self.tbl_stok.item(r, 1).text() if self.tbl_stok.item(r, 1) else "").strip()
            if not kod or not ad:
                continue
            barkod = (self.tbl_stok.item(r, 2).text() if self.tbl_stok.item(r, 2) else "").strip()
            birim = (self.tbl_stok.item(r, 3).text() if self.tbl_stok.item(r, 3) else "Adet").strip() or "Adet"
            kdv = _parse_float(self.tbl_stok.item(r, 4).text() if self.tbl_stok.item(r, 4) else "20")
            alis = _parse_float(self.tbl_stok.item(r, 5).text() if self.tbl_stok.item(r, 5) else "0")
            satis = _parse_float(self.tbl_stok.item(r, 6).text() if self.tbl_stok.item(r, 6) else "0")
            krit = _parse_float(self.tbl_stok.item(r, 7).text() if self.tbl_stok.item(r, 7) else "5")
            self.repo.upsert_stok(
                self.firma_id,
                kod=kod,
                ad=ad,
                barkod=barkod,
                birim=birim,
                kdv_orani=kdv or 20.0,
                alis_fiyati=alis,
                satis_fiyati=satis,
                kritik_miktar=krit or 5.0,
            )
            count += 1
        self._son_islem = f"{count} Stok Aktarıldı"
        self.refresh_all()
        self.veri_degisti.emit()
        return count

    def create_acilis_fisi_from_table(self) -> int | None:
        satirlar: list[dict[str, Any]] = []
        for r in range(self.tbl_mizan.rowCount()):
            kod = (self.tbl_mizan.item(r, 0).text() if self.tbl_mizan.item(r, 0) else "").strip()
            ack = (self.tbl_mizan.item(r, 1).text() if self.tbl_mizan.item(r, 1) else "").strip()
            b = _parse_float(self.tbl_mizan.item(r, 2).text() if self.tbl_mizan.item(r, 2) else "0")
            a = _parse_float(self.tbl_mizan.item(r, 3).text() if self.tbl_mizan.item(r, 3) else "0")
            if kod and (b > 0 or a > 0):
                satirlar.append({"hesap_kodu": kod, "aciklama": ack, "borc": b, "alacak": a})
        if not satirlar:
            return None
        fis_id = self.repo.save_muhasebe_fisi(
            firma_id=self.firma_id,
            fis_turu=str(self.cmb_fis_turu.currentData() or "ACILIS"),
            tarih=self.dt_acilis.date().toString("yyyy-MM-dd"),
            aciklama=self.txt_acilis_ack.text().strip() or "Açılış Fişi",
            satirlar=satirlar,
        )
        self._son_islem = f"Fiş #{fis_id} Kesildi"
        self.refresh_all()
        self.veri_degisti.emit()
        return fis_id

    def _update_kpis(self) -> None:
        idx = self.tabs.currentIndex()
        tbl = (self.tbl_cari, self.tbl_stok, self.tbl_mizan)[idx]
        self._akt_kpi["hazir_satir"].setText(f"{tbl.rowCount()} Satır")
        self._akt_kpi["son_islem"].setText(self._son_islem)
        tb = ta = 0.0
        for r in range(self.tbl_mizan.rowCount()):
            tb += _parse_float(self.tbl_mizan.item(r, 2).text() if self.tbl_mizan.item(r, 2) else "0")
            ta += _parse_float(self.tbl_mizan.item(r, 3).text() if self.tbl_mizan.item(r, 3) else "0")
        self.lbl_mizan_denge.setText(
            f"Borç: {fmt_money(tb)} ₺  |  Alacak: {fmt_money(ta)} ₺  |  Fark: {fmt_money(tb - ta)} ₺"
        )

    def refresh_all(self) -> None:
        c_cnt = len(self.repo.list_cariler(self.firma_id))
        s_cnt = len(self.repo.list_stoklar(self.firma_id))
        self._akt_kpi["mevcut_cari"].setText(f"{c_cnt} Kart")
        self._akt_kpi["mevcut_stok"].setText(f"{s_cnt} Kart")
        self._update_kpis()
        self.lbl_ozet.setText(f"Aktif Firma: {c_cnt} Cari, {s_cnt} Stok Kartı  |  Son İşlem: {self._son_islem}")


class ErpDonemSonuWidget(QtWidgets.QWidget):
    """Dönem Sonu 7/A Yansıtma, 690 Gelir-Gider Kapatma ve Kapanış Sihirbazı (088000)."""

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
        self._preview_lines: list[dict[str, Any]] = []
        self._preview_title = "Dönem Sonu İşlem Önizlemesi"

        firma = self.repo.get_firma(self.firma_id) or {}
        yil = int(firma.get("donem_yili") or QtCore.QDate.currentDate().year())

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(8)

        root.addWidget(_erp_browser_banner(profil, "088000", "Dönem Sonu 7/A Yansıtma, 690 Kapatma ve Kapanış Sihirbazı"))

        kpi_row, self._ds_kpi = _erp_kpi_strip(
            [
                ("maliyet_7a", "7/A MALİYET BAKİYESİ", "#B45309"),
                ("gelir_6xx", "6xx GELİR TOPLAMI", "#0F766E"),
                ("gider_6xx", "6xx GİDER / MALİYET", "#B91C1C"),
                ("net_sonuc", "DÖNEM NET SONUCU", "#1D4ED8"),
            ]
        )
        root.addLayout(kpi_row)

        ctrl = QtWidgets.QHBoxLayout()
        ctrl.addWidget(QtWidgets.QLabel("Kapanış Tarihi:"))
        self.dt_kapanis = QtWidgets.QDateEdit(QtCore.QDate(yil, 12, 31))
        self.dt_kapanis.setCalendarPopup(True)
        self.dt_kapanis.setDisplayFormat("dd.MM.yyyy")
        ctrl.addWidget(self.dt_kapanis)

        for label, accent, cb in [
            ("1. 7/A Yansıtma Önizle", False, self.preview_yansitma),
            ("7/A Yansıtma Fişi Kes", True, self.post_yansitma_fisi),
            ("2. 6xx → 690 Önizle", False, self.preview_690_kapatma),
            ("690 Kapatma Fişi Kes", True, self.post_690_kapatma_fisi),
            ("3. Kapanış Bilançosu Önizle", False, self.preview_kapanis_fisi),
            ("Kapanış Fişi Kes", True, self.post_kapanis_fisi),
        ]:
            b = _erp_btn(label, profil, accent=accent)
            b.clicked.connect(cb)
            ctrl.addWidget(b)
        ctrl.addStretch(1)
        root.addLayout(ctrl)

        self.table = QtWidgets.QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["Hesap Kodu", "Hesap Adı", "Açıklama", "Borç (TL)", "Alacak (TL)"])
        self.table.setStyleSheet(_erp_table_css(profil))
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(2, QtWidgets.QHeaderView.Stretch)
        self.table.setColumnWidth(0, 100)
        self.table.setColumnWidth(1, 210)
        self.table.setColumnWidth(3, 120)
        self.table.setColumnWidth(4, 120)
        root.addWidget(self.table, 1)

        self.lbl_ozet = QtWidgets.QLabel("Dönem sonu yansıtma veya kapatma önizlemesi seçiniz.")
        self.lbl_ozet.setStyleSheet(
            f"background: {light_bg}; border: 1px solid #CBD5E1; border-left: 4px solid {acc_col}; "
            f"padding: 6px 12px; font-weight: bold; font-size: 11px; color: {hdr_bg};"
        )
        root.addWidget(self.lbl_ozet)

        bot = QtWidgets.QHBoxLayout()
        btn_pdf = _erp_btn("PDF / Yazdır [Ctrl+P]", profil)
        btn_csv = _erp_btn("Excel / CSV [Ctrl+E]", profil)
        btn_ref = _erp_btn("Yenile [F5]", profil)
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
        self.refresh_all()
        self.preview_yansitma()

    def _ensure_detay_hesap(self, preferred_kod: str, fallback_ad: str, tip: str = "GELIR_TABLOSU") -> tuple[str, str]:
        h = self.repo.get_hesap(self.firma_id, preferred_kod)
        if h and int(h.get("detay") or 0) == 1:
            return str(h["kod"]), str(h["ad"])
        prefix = preferred_kod.split(".")[0]
        all_h = self.repo.list_hesap_plani(self.firma_id)
        for item in all_h:
            if str(item.get("kod") or "").startswith(prefix + ".") and int(item.get("detay") or 0) == 1:
                return str(item["kod"]), str(item["ad"])
        self.repo.upsert_hesap(self.firma_id, preferred_kod, fallback_ad, tip=tip, detay=1)
        return preferred_kod, fallback_ad

    def _detail_mizan(self) -> list[dict[str, Any]]:
        return [
            m for m in self.repo.get_mizan(self.firma_id, sadece_hareket_gorenler=True)
            if int(m.get("detay") or 0) == 1
        ]

    def _render_preview(self, lines: list[dict[str, Any]], title: str) -> list[dict[str, Any]]:
        self._preview_lines = lines
        self._preview_title = title
        self.table.setRowCount(len(lines))
        tb = ta = 0.0
        for i, s in enumerate(lines):
            b = float(s.get("borc") or 0.0)
            a = float(s.get("alacak") or 0.0)
            tb += b
            ta += a
            vals = [
                str(s.get("hesap_kodu") or ""),
                str(s.get("hesap_adi") or ""),
                str(s.get("aciklama") or ""),
                fmt_money(b) if b > 0 else "",
                fmt_money(a) if a > 0 else "",
            ]
            for j, val in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(val)
                if j >= 3:
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                self.table.setItem(i, j, it)
        self.lbl_ozet.setText(
            f"{title}  |  Satır: {len(lines)}  |  Borç: {fmt_money(tb)} ₺  |  Alacak: {fmt_money(ta)} ₺"
        )
        return lines

    def preview_yansitma(self) -> list[dict[str, Any]]:
        lines: list[dict[str, Any]] = []
        for m in self._detail_mizan():
            kod = str(m["kod"])
            grp = kod[:3]
            if grp not in _TDHP_7A_MAP:
                continue
            net_b = round(float(m["borc_bakiye"]) - float(m["alacak_bakiye"]), 2)
            if net_b <= 0.004:
                continue
            yans_kod, hedef_kod, ack = _TDHP_7A_MAP[grp]
            y_kod, y_ad = self._ensure_detay_hesap(yans_kod, f"{grp} Yansıtma Hesabı", "MALIYET")
            h_kod, h_ad = self._ensure_detay_hesap(hedef_kod, ack, "GELIR_TABLOSU")
            lines.append({"hesap_kodu": h_kod, "hesap_adi": h_ad, "aciklama": ack, "borc": net_b, "alacak": 0.0})
            lines.append({"hesap_kodu": y_kod, "hesap_adi": y_ad, "aciklama": ack, "borc": 0.0, "alacak": net_b})
        return self._render_preview(lines, "1. 7/A Maliyet Yansıtma Önizlemesi")

    def preview_690_kapatma(self) -> list[dict[str, Any]]:
        lines: list[dict[str, Any]] = []
        k_kod, k_ad = self._ensure_detay_hesap("690.01", "Dönem Kârı veya Zararı", "GELIR_TABLOSU")
        net_690 = 0.0
        for m in self._detail_mizan():
            kod = str(m["kod"])
            if not kod.startswith("6") or kod.startswith("690") or kod.startswith("692"):
                continue
            b_bak = round(float(m["borc_bakiye"]) - float(m["alacak_bakiye"]), 2)
            if abs(b_bak) < 0.01:
                continue
            if b_bak > 0:
                lines.append({"hesap_kodu": kod, "hesap_adi": m["ad"], "aciklama": "690 Kapatma", "borc": 0.0, "alacak": b_bak})
                net_690 -= b_bak
            else:
                tutar = abs(b_bak)
                lines.append({"hesap_kodu": kod, "hesap_adi": m["ad"], "aciklama": "690 Kapatma", "borc": tutar, "alacak": 0.0})
                net_690 += tutar
        net_690 = round(net_690, 2)
        if abs(net_690) >= 0.01:
            if net_690 > 0:
                p_kod, p_ad = self._ensure_detay_hesap("590.01", "Dönem Net Kârı", "PASIF")
                lines.append({"hesap_kodu": k_kod, "hesap_adi": k_ad, "aciklama": "Dönem Kârı 690 Mahsup", "borc": 0.0, "alacak": net_690})
                lines.append({"hesap_kodu": k_kod, "hesap_adi": k_ad, "aciklama": "690 → 590 Bilanço Devri", "borc": net_690, "alacak": 0.0})
                lines.append({"hesap_kodu": p_kod, "hesap_adi": p_ad, "aciklama": "Dönem Net Kârı Bilançoya Devir", "borc": 0.0, "alacak": net_690})
            else:
                z_tutar = abs(net_690)
                z_kod, z_ad = self._ensure_detay_hesap("591.01", "Dönem Net Zararı (-)", "PASIF")
                lines.append({"hesap_kodu": k_kod, "hesap_adi": k_ad, "aciklama": "Dönem Zararı 690 Mahsup", "borc": z_tutar, "alacak": 0.0})
                lines.append({"hesap_kodu": z_kod, "hesap_adi": z_ad, "aciklama": "Dönem Net Zararı Bilançoya Devir", "borc": z_tutar, "alacak": 0.0})
                lines.append({"hesap_kodu": k_kod, "hesap_adi": k_ad, "aciklama": "690 → 591 Bilanço Devri", "borc": 0.0, "alacak": z_tutar})
        return self._render_preview(lines, "2. Gelir Tablosu (6xx → 690 → 590/591) Kapatma Önizlemesi")

    def preview_kapanis_fisi(self) -> list[dict[str, Any]]:
        lines: list[dict[str, Any]] = []
        for m in self._detail_mizan():
            kod = str(m["kod"])
            if kod[0] not in ("1", "2", "3", "4", "5"):
                continue
            fark = round(float(m["borc_bakiye"]) - float(m["alacak_bakiye"]), 2)
            if abs(fark) < 0.01:
                continue
            if fark > 0:
                lines.append({"hesap_kodu": kod, "hesap_adi": m["ad"], "aciklama": "Dönem Sonu Kapanış", "borc": 0.0, "alacak": fark})
            else:
                lines.append({"hesap_kodu": kod, "hesap_adi": m["ad"], "aciklama": "Dönem Sonu Kapanış", "borc": abs(fark), "alacak": 0.0})
        return self._render_preview(lines, "3. Bilanço Hesapları (1xx-5xx) Kapanış Fişi Önizlemesi")

    def _post_preview(self, lines: list[dict[str, Any]], fis_turu: str, aciklama: str) -> int | None:
        if not lines:
            return None
        fis_id = self.repo.save_muhasebe_fisi(
            firma_id=self.firma_id,
            fis_turu=fis_turu,
            tarih=self.dt_kapanis.date().toString("yyyy-MM-dd"),
            aciklama=aciklama,
            satirlar=lines,
        )
        self.refresh_all()
        self.veri_degisti.emit()
        return fis_id

    def post_yansitma_fisi(self) -> int | None:
        return self._post_preview(self.preview_yansitma(), "MAHSUP", "Dönem Sonu 7/A Maliyet Yansıtma Fişi")

    def post_690_kapatma_fisi(self) -> int | None:
        return self._post_preview(self.preview_690_kapatma(), "MAHSUP", "Dönem Sonu 6xx → 690 Kapatma Fişi")

    def post_kapanis_fisi(self) -> int | None:
        return self._post_preview(self.preview_kapanis_fisi(), "KAPANIS", "Dönem Sonu Bilanço Kapanış Fişi")

    def export_csv(self, file_path: str | None = None) -> str | None:
        from zirvepardus.ui.erp_forms.erp_ux_helpers import export_table_to_csv

        return export_table_to_csv(self.table, "donem_sonu_fis", parent=self, file_path=file_path)

    def export_pdf(self, file_path: str | None = None) -> str | None:
        from zirvepardus.ui.erp_forms.erp_ux_helpers import export_table_to_pdf

        firma = self.repo.get_firma(self.firma_id) or {}
        kpis = [
            ("7/A Maliyet", self._ds_kpi["maliyet_7a"].text()),
            ("6xx Gelir", self._ds_kpi["gelir_6xx"].text()),
            ("6xx Gider/Maliyet", self._ds_kpi["gider_6xx"].text()),
            ("Dönem Net Sonucu", self._ds_kpi["net_sonuc"].text()),
        ]
        return export_table_to_pdf(
            self.table,
            self._preview_title,
            default_name="donem_sonu_kapanis",
            firma_info=firma,
            profil=self.profil,
            summary_text=self.lbl_ozet.text(),
            kpis=kpis,
            include_signature=True,
            parent=self,
            file_path=file_path,
        )

    def refresh_all(self) -> None:
        m7 = g6 = m6 = 0.0
        for m in self._detail_mizan():
            kod = str(m["kod"])
            b_bak = float(m["borc_bakiye"]) - float(m["alacak_bakiye"])
            if kod[:3] in _TDHP_7A_MAP and b_bak > 0:
                m7 += b_bak
            elif kod.startswith("6") and not kod.startswith("690") and not kod.startswith("692"):
                if b_bak < 0:
                    g6 += abs(b_bak)
                elif b_bak > 0:
                    m6 += b_bak
        gt = self.repo.get_gelir_tablosu(self.firma_id)
        self._ds_kpi["maliyet_7a"].setText(f"{fmt_money(m7)} ₺")
        self._ds_kpi["gelir_6xx"].setText(f"{fmt_money(g6)} ₺")
        self._ds_kpi["gider_6xx"].setText(f"{fmt_money(m6)} ₺")
        self._ds_kpi["net_sonuc"].setText(f"{fmt_money(gt.get('donem_net_kari', 0.0))} ₺")
