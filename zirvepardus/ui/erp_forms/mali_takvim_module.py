"""Logo Tiger 3 Enterprise ve Mikro Jump/Fly v17 için Gelişmiş Muhasebeci / SMMM Mali Takvimi (192000).

Özellikler:
  - Resmî GİB, SGK, e-Defter ve Ba/Bs son günlerini otomatik hesaplar; hafta sonuna
    denk gelen beyanname ve ödeme sürelerini VUK Md. 18 uyarınca ilk iş gününe uzatır.
  - Etkileşimli aylık takvim (QCalendarWidget) üzerinde son günleri kategoriye göre
    renklendirir ve gün seçildiğinde sağdaki ajandada vurgular.
  - SMMM'ye özel hatırlatma / görev ekleme, "Tamamlandı / Bekliyor" durumu işaretleme,
    kalan gün geri sayımı (BUGÜN!, X gün kaldı, Geçti), `Ctrl+P` PDF ve `Ctrl+E` Excel/CSV çıktısı sunar.
"""

from __future__ import annotations

import calendar
from datetime import date, timedelta
from typing import Any, Callable

from PyQt5 import QtCore, QtGui, QtWidgets

from zirvepardus.db.repository import Repository
from zirvepardus.ui.erp_forms.irsaliye_cek_modules import (
    _erp_browser_banner,
    _erp_btn,
    _erp_kpi_strip,
    _erp_table_css,
)
from zirvepardus.ui.erp_forms.pickers import _theme_colors


_KAT_RENKLERI: dict[str, tuple[str, str]] = {
    "VERGI": ("#1D4ED8", "#DBEAFE"),
    "SGK": ("#0F766E", "#CCFBF1"),
    "EDEFTER": ("#9333EA", "#F3E8FF"),
    "OZEL": ("#B45309", "#FEF3C7"),
}


def _vuk_is_gunune_uzat(d: date) -> date:
    """VUK Md. 18: Cumartesi veya Pazar gününe gelen süreyi takip eden Pazartesi'ye taşır."""
    if d.weekday() == 5:  # Cumartesi
        return d + timedelta(days=2)
    if d.weekday() == 6:  # Pazar
        return d + timedelta(days=1)
    return d


def _generate_gib_takvim_for_month(yil: int, ay: int) -> list[dict[str, str]]:
    """Verilen yıl/ay için resmî Türkiye GİB, SGK, e-Defter ve Vergi Takvimi görevlerini üretir."""
    son_gun = calendar.monthrange(yil, ay)[1]
    gorevler: list[dict[str, str]] = []

    def _ekle(gun: int, kat: str, baslik: str, aciklama: str, key_suf: str) -> None:
        ham = date(yil, ay, min(gun, son_gun))
        resmi = _vuk_is_gunune_uzat(ham)
        not_uzama = f" (Hafta sonu nedeniyle {resmi.strftime('%d.%m.%Y')} ilk iş gününe uzadı)" if resmi != ham else ""
        gorevler.append(
            {
                "tarih": resmi.isoformat(),
                "kategori": kat,
                "baslik": baslik,
                "aciklama": f"{aciklama}{not_uzama}",
                "otomatik_anahtar": f"GIB_{yil:04d}{ay:02d}_{key_suf}",
            }
        )

    # Her ayın 26'sı ve 28'i + ay sonu sabit resmî yükümlülükler
    _ekle(26, "SGK", "MUHSGK Beyannamesi (Muhtasar ve Prim)", "Önceki aya ait Stopaj ve SGK bildirimlerinin son günü.", "MUHSGK")
    _ekle(26, "VERGI", "Damga Vergisi Beyannamesi", "Sürekli Damga Vergisi mükellefleri için beyan ve ödeme.", "DAMGA")
    _ekle(28, "VERGI", "KDV-1 ve KDV-2 Beyannameleri", "Katma Değer Vergisi beyan ve ödeme son günü.", "KDV")
    _ekle(son_gun, "SGK", "SGK Prim Ödemesi (4/a & 4/b)", "Cari dönem SGK ve işsizlik sigortası prim ödemesi.", "SGK_ODE")
    _ekle(son_gun, "EDEFTER", "Form Ba / Form Bs Bildirimleri", "5.000 TL ve üzeri mal/hizmet alış-satış bildirimleri.", "BABS")
    _ekle(son_gun, "EDEFTER", "e-Defter Berat Yükleme", "GİB e-Defter Yevmiye/Kebir beratı yükleme son günü.", "EDEFTER")

    # Çeyreklik Geçici Vergi dönemleri (Şubat, Mayıs, Ağustos, Kasım — ayın 17'si)
    if ay in (2, 5, 8, 11):
        _ekle(17, "VERGI", "Geçici Vergi Beyannamesi", "Üç aylık Kurumlar / Gelir Geçici Vergi beyanı ve ödemesi.", "GECICI")

    # Yıllık dönüm noktaları
    if ay == 1:
        _ekle(31, "VERGI", "MTV 1. Taksit Ödemesi", "Motorlu Taşıtlar Vergisi 1. taksit son ödeme günü.", "MTV1")
    elif ay == 3:
        _ekle(31, "VERGI", "Yıllık Gelir Vergisi Beyannamesi", "Ticari/Serbest Meslek/Kira kazançları YGV 1. taksiti.", "YGV")
    elif ay == 4:
        _ekle(30, "VERGI", "Kurumlar Vergisi Beyannamesi", "Ltd. ve A.Ş. yıllık Kurumlar Vergisi beyan ve ödemesi.", "KV")
    elif ay == 5:
        _ekle(31, "VERGI", "Emlak Vergisi 1. Taksit Ödemesi", "Belediye Emlak / Çevre Temizlik Vergisi 1. taksit.", "EMLAK1")
    elif ay == 7:
        _ekle(31, "VERGI", "MTV 2. Taksit Ödemesi", "Motorlu Taşıtlar Vergisi 2. taksit son ödeme günü.", "MTV2")
    elif ay == 11:
        _ekle(30, "VERGI", "Emlak Vergisi 2. Taksit Ödemesi", "Belediye Emlak Vergisi 2. taksit son ödeme günü.", "EMLAK2")
    elif ay == 12:
        _ekle(31, "EDEFTER", "Resmî Defter Noter Açılış Tasdikleri", "Yeni mali yıl Yevmiye, Kebir ve Envanter defteri tasdiki.", "TASDIK")

    return gorevler


class ErpMaliTakvimWidget(QtWidgets.QWidget):
    """Logo Tiger 3 ve Mikro Jump için Gelişmiş Muhasebeci / SMMM Mali Takvim Merkezi (192000)."""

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

        self._ensure_schema()

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(8)

        # Üst filtre (arama + kategori)
        flt_w = QtWidgets.QWidget()
        fl = QtWidgets.QHBoxLayout(flt_w)
        fl.setContentsMargins(0, 0, 0, 0)
        fl.setSpacing(6)
        self.txt_ara = QtWidgets.QLineEdit()
        self.txt_ara.setPlaceholderText("Beyanname veya görev ara...")
        self.txt_ara.setMinimumWidth(195)
        self.txt_ara.textChanged.connect(self.refresh_table)
        self.cmb_kat = QtWidgets.QComboBox()
        for lbl, kod in (
            ("Tüm Kategoriler", "TUMU"),
            ("VERGI • Vergi / Beyanname", "VERGI"),
            ("SGK • MUHSGK ve Prim", "SGK"),
            ("EDEFTER • e-Defter / Ba-Bs", "EDEFTER"),
            ("OZEL • SMMM Özel Görevler", "OZEL"),
        ):
            self.cmb_kat.addItem(lbl, kod)
        self.cmb_kat.currentIndexChanged.connect(self.refresh_table)
        fl.addWidget(self.txt_ara)
        fl.addWidget(self.cmb_kat)
        root.addWidget(_erp_browser_banner(profil, "192000", "Gelişmiş Muhasebeci / SMMM Mali Takvimi", flt_w))

        kpi_row, self._takvim_kpi = _erp_kpi_strip(
            [
                ("toplam", "BU AYKİ TOPLAM GÖREV", self._hdr_bg),
                ("yaklasan", "YAKLAŞAN / BEKLEYEN", self._acc_col),
                ("tamamlanan", "TAMAMLANAN", "#0F766E"),
                ("geciken", "SÜRESİ GEÇEN", "#B91C1C"),
            ]
        )
        root.addLayout(kpi_row)

        splitter = QtWidgets.QSplitter(QtCore.Qt.Horizontal)

        # Sol: Etkileşimli Takvim + SMMM Özel Görev Ekleme Kartı
        left_w = QtWidgets.QWidget()
        lv = QtWidgets.QVBoxLayout(left_w)
        lv.setContentsMargins(0, 0, 6, 0)
        lv.setSpacing(8)

        self.calendar = QtWidgets.QCalendarWidget()
        self.calendar.setGridVisible(True)
        self.calendar.setVerticalHeaderFormat(QtWidgets.QCalendarWidget.NoVerticalHeader)
        self.calendar.setStyleSheet(
            f"QCalendarWidget QWidget#qt_calendar_navigationbar {{ background: {hdr_bg}; color: #FFFFFF; }}"
            f"QCalendarWidget QToolButton {{ color: #FFFFFF; font-weight: bold; background: transparent; padding: 4px; }}"
            f"QCalendarWidget QAbstractItemView:enabled {{ selection-background-color: {acc_col}; selection-color: #FFFFFF; }}"
        )
        self.calendar.currentPageChanged.connect(self._on_page_changed)
        self.calendar.selectionChanged.connect(self._on_date_selected)
        lv.addWidget(self.calendar, 1)

        grp_add = QtWidgets.QGroupBox("+ Yeni SMMM Hatırlatma / Görev Ekle")
        grp_add.setStyleSheet(
            f"QGroupBox {{ background: #FFFFFF; border: 1px solid #CBD5E1; border-radius: 4px; "
            f"margin-top: 8px; padding-top: 10px; font-weight: bold; color: {hdr_bg}; }}"
        )
        fg = QtWidgets.QGridLayout(grp_add)
        fg.setContentsMargins(10, 10, 10, 10)
        fg.setSpacing(6)
        self.txt_baslik = QtWidgets.QLineEdit()
        self.txt_baslik.setPlaceholderText("Örn: Müşteri Fatura Teslimi / Mizan Kontrolü")
        self.cmb_yeni_kat = QtWidgets.QComboBox()
        for kod, acik in (("OZEL", "Özel Görev"), ("VERGI", "Vergi"), ("SGK", "SGK"), ("EDEFTER", "e-Defter")):
            self.cmb_yeni_kat.addItem(acik, kod)
        self.txt_ack = QtWidgets.QLineEdit()
        self.txt_ack.setPlaceholderText("Not / Sorumlu açıklaması...")
        btn_ekle = _erp_btn("Seçili Güne Ekle", profil, accent=True)
        btn_ekle.clicked.connect(self.add_custom_task)

        fg.addWidget(QtWidgets.QLabel("Başlık:"), 0, 0)
        fg.addWidget(self.txt_baslik, 0, 1, 1, 2)
        fg.addWidget(QtWidgets.QLabel("Kategori:"), 1, 0)
        fg.addWidget(self.cmb_yeni_kat, 1, 1)
        fg.addWidget(btn_ekle, 1, 2)
        fg.addWidget(QtWidgets.QLabel("Açıklama:"), 2, 0)
        fg.addWidget(self.txt_ack, 2, 1, 1, 2)
        lv.addWidget(grp_add)
        splitter.addWidget(left_w)

        # Sağ: Aylık Mali Takvim Ajanda Tablosu
        right_w = QtWidgets.QWidget()
        rv = QtWidgets.QVBoxLayout(right_w)
        rv.setContentsMargins(4, 0, 0, 0)
        rv.setSpacing(6)

        self.table = QtWidgets.QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(
            ["Tarih", "Kalan Gün", "Kategori", "Beyanname / Görev Başlığı", "Açıklama", "Durum"]
        )
        self.table.setStyleSheet(_erp_table_css(profil))
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(3, QtWidgets.QHeaderView.Stretch)
        for c, w in ((0, 92), (1, 95), (2, 85), (4, 210), (5, 115)):
            self.table.setColumnWidth(c, w)
        self.table.doubleClicked.connect(self.toggle_selected_status)
        rv.addWidget(self.table, 1)
        splitter.addWidget(right_w)
        splitter.setSizes([380, 660])
        root.addWidget(splitter, 1)

        self.lbl_ozet = QtWidgets.QLabel("Mali Takvim özetleri yükleniyor...")
        self.lbl_ozet.setStyleSheet(
            f"background: {light_bg}; border: 1px solid #CBD5E1; border-left: 4px solid {acc_col}; "
            f"padding: 6px 12px; font-weight: bold; font-size: 11px; color: {hdr_bg};"
        )
        root.addWidget(self.lbl_ozet)

        act = QtWidgets.QHBoxLayout()
        btn_toggle = _erp_btn("Tamamlandı / Bekliyor İşaretle", profil, accent=True)
        btn_sil = _erp_btn("Seçili Görevi Sil", profil)
        btn_pdf = _erp_btn("PDF / Yazdır [Ctrl+P]", profil)
        btn_csv = _erp_btn("Excel / CSV [Ctrl+E]", profil)
        btn_yen = _erp_btn("Yenile [F5]", profil)
        btn_kpt = _erp_btn("ESC • Çıkış" if self.is_mikro else "Kapat [Esc]", profil)

        btn_toggle.clicked.connect(self.toggle_selected_status)
        btn_sil.clicked.connect(self.delete_selected_task)
        btn_pdf.clicked.connect(lambda: self.export_pdf())
        btn_csv.clicked.connect(lambda: self.export_csv())
        btn_yen.clicked.connect(self.refresh_all)
        btn_kpt.clicked.connect(self.close_cb)

        for b in (btn_toggle, btn_sil, btn_pdf, btn_csv, btn_yen):
            act.addWidget(b)
        act.addStretch(1)
        act.addWidget(btn_kpt)
        root.addLayout(act)

        QtWidgets.QShortcut(QtGui.QKeySequence("F5"), self, self.refresh_all)
        QtWidgets.QShortcut(QtGui.QKeySequence("Ctrl+P"), self, self.export_pdf)
        QtWidgets.QShortcut(QtGui.QKeySequence("Ctrl+E"), self, self.export_csv)
        QtWidgets.QShortcut(QtGui.QKeySequence("Escape"), self, self.close_cb)
        self.refresh_all()

    # --- Veritabanı Kalıcılığı ---

    def _ensure_schema(self) -> None:
        self.repo.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS mali_takvim_gorevler (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                firma_id INTEGER NOT NULL,
                tarih TEXT NOT NULL,
                kategori TEXT NOT NULL DEFAULT 'VERGI',
                baslik TEXT NOT NULL,
                aciklama TEXT DEFAULT '',
                durum TEXT NOT NULL DEFAULT 'BEKLIYOR',
                otomatik_anahtar TEXT DEFAULT '',
                UNIQUE(firma_id, otomatik_anahtar)
            )
            """
        )
        self.repo.conn.commit()

    def _seed_month_if_needed(self, yil: int, ay: int) -> None:
        mevcut = {
            r[0]
            for r in self.repo.conn.execute(
                "SELECT otomatik_anahtar FROM mali_takvim_gorevler WHERE firma_id = ? AND otomatik_anahtar != ''",
                (self.firma_id,),
            ).fetchall()
        }
        for g in _generate_gib_takvim_for_month(yil, ay):
            if g["otomatik_anahtar"] in mevcut:
                continue
            self.repo.conn.execute(
                """
                INSERT OR IGNORE INTO mali_takvim_gorevler
                (firma_id, tarih, kategori, baslik, aciklama, durum, otomatik_anahtar)
                VALUES (?, ?, ?, ?, ?, 'BEKLIYOR', ?)
                """,
                (self.firma_id, g["tarih"], g["kategori"], g["baslik"], g["aciklama"], g["otomatik_anahtar"]),
            )
        self.repo.conn.commit()

    def _list_month_tasks(self, yil: int, ay: int) -> list[dict[str, Any]]:
        prefix = f"{yil:04d}-{ay:02d}-%"
        cur = self.repo.conn.execute(
            """
            SELECT * FROM mali_takvim_gorevler
            WHERE firma_id = ? AND tarih LIKE ?
            ORDER BY tarih ASC, id ASC
            """,
            (self.firma_id, prefix),
        )
        return [dict(r) for r in cur.fetchall()]

    # --- Etkileşim ---

    def _on_page_changed(self, year: int, month: int) -> None:
        self._seed_month_if_needed(year, month)
        self.refresh_all()

    def _on_date_selected(self) -> None:
        sel = self.calendar.selectedDate().toString("yyyy-MM-dd")
        for r in range(self.table.rowCount()):
            it = self.table.item(r, 0)
            if it and it.text() == sel:
                self.table.selectRow(r)
                return

    def add_custom_task(self) -> int | None:
        baslik = self.txt_baslik.text().strip()
        if not baslik:
            return None
        tarih = self.calendar.selectedDate().toString("yyyy-MM-dd")
        kat = str(self.cmb_yeni_kat.currentData() or "OZEL")
        ack = self.txt_ack.text().strip()
        cur = self.repo.conn.execute(
            """
            INSERT INTO mali_takvim_gorevler
            (firma_id, tarih, kategori, baslik, aciklama, durum, otomatik_anahtar)
            VALUES (?, ?, ?, ?, ?, 'BEKLIYOR', NULL)
            """,
            (self.firma_id, tarih, kat, baslik, ack),
        )
        self.repo.conn.commit()
        self.txt_baslik.clear()
        self.txt_ack.clear()
        self.refresh_all()
        return int(cur.lastrowid)

    def toggle_selected_status(self) -> None:
        r = self.table.currentRow()
        if r < 0 or not self.table.item(r, 0):
            if self.table.rowCount() == 0 or not self.table.item(0, 0):
                return
            r = 0
        gid = self.table.item(r, 0).data(QtCore.Qt.UserRole)
        if not gid:
            return
        row = self.repo.conn.execute(
            "SELECT durum FROM mali_takvim_gorevler WHERE id = ?", (int(gid),)
        ).fetchone()
        if not row:
            return
        yeni = "TAMAMLANDI" if row["durum"] != "TAMAMLANDI" else "BEKLIYOR"
        self.repo.conn.execute("UPDATE mali_takvim_gorevler SET durum = ? WHERE id = ?", (yeni, int(gid)))
        self.repo.conn.commit()
        self.refresh_table()

    def delete_selected_task(self) -> None:
        r = self.table.currentRow()
        if r < 0 or not self.table.item(r, 0):
            return
        gid = self.table.item(r, 0).data(QtCore.Qt.UserRole)
        if gid:
            self.repo.conn.execute("DELETE FROM mali_takvim_gorevler WHERE id = ?", (int(gid),))
            self.repo.conn.commit()
            self.refresh_all()

    # --- Görünüm Yenileme ---

    def _paint_calendar_marks(self, tasks: list[dict[str, Any]]) -> None:
        self.calendar.setDateTextFormat(QtCore.QDate(), QtGui.QTextCharFormat())
        bold_font = QtGui.QFont()
        bold_font.setBold(True)
        for t in tasks:
            d = QtCore.QDate.fromString(str(t.get("tarih") or ""), "yyyy-MM-dd")
            if not d.isValid():
                continue
            fg_hex, bg_hex = _KAT_RENKLERI.get(str(t.get("kategori") or "VERGI"), ("#1E293B", "#E2E8F0"))
            fmt = QtGui.QTextCharFormat()
            fmt.setFont(bold_font)
            if t.get("durum") == "TAMAMLANDI":
                fmt.setBackground(QtGui.QColor("#DCFCE7"))
                fmt.setForeground(QtGui.QColor("#166534"))
            else:
                fmt.setBackground(QtGui.QColor(bg_hex))
                fmt.setForeground(QtGui.QColor(fg_hex))
            self.calendar.setDateTextFormat(d, fmt)

    def refresh_table(self) -> None:
        yil = int(self.calendar.yearShown())
        ay = int(self.calendar.monthShown())
        rows = self._list_month_tasks(yil, ay)
        self._paint_calendar_marks(rows)

        kat_f = str(self.cmb_kat.currentData() or "TUMU")
        q = self.txt_ara.text().strip().lower()
        filtered = [
            r
            for r in rows
            if (kat_f == "TUMU" or r.get("kategori") == kat_f)
            and (not q or q in str(r.get("baslik") or "").lower() or q in str(r.get("aciklama") or "").lower())
        ]

        bugun = date.today()
        bold_font = QtGui.QFont()
        bold_font.setBold(True)

        self.table.setRowCount(len(filtered))
        tamam = gecik = yaklasan = 0
        for i, r in enumerate(filtered):
            t_str = str(r.get("tarih") or "")
            durum = str(r.get("durum") or "BEKLIYOR")
            kat = str(r.get("kategori") or "VERGI")
            try:
                fark = (date.fromisoformat(t_str) - bugun).days
            except ValueError:
                fark = 0

            if durum == "TAMAMLANDI":
                tamam += 1
                kalan_txt = "Tamamlandı"
                durum_txt = "TAMAMLANDI ✓"
                d_fg = QtGui.QColor("#0F766E")
            elif fark < 0:
                gecik += 1
                kalan_txt = f"{abs(fark)} gün geçti"
                durum_txt = "SÜRESİ GEÇTİ"
                d_fg = QtGui.QColor("#B91C1C")
            elif fark == 0:
                yaklasan += 1
                kalan_txt = "BUGÜN SON!"
                durum_txt = "SON GÜN"
                d_fg = QtGui.QColor("#B45309")
            else:
                yaklasan += 1
                kalan_txt = f"{fark} gün kaldı"
                durum_txt = "BEKLIYOR"
                d_fg = QtGui.QColor("#1D4ED8")

            fg_hex, bg_hex = _KAT_RENKLERI.get(kat, ("#1E293B", "#E2E8F0"))
            vals = [t_str, kalan_txt, kat, str(r.get("baslik") or ""), str(r.get("aciklama") or ""), durum_txt]
            for j, val in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(val)
                if j == 0:
                    it.setData(QtCore.Qt.UserRole, int(r["id"]))
                elif j == 2:
                    it.setFont(bold_font)
                    it.setBackground(QtGui.QColor(bg_hex))
                    it.setForeground(QtGui.QColor(fg_hex))
                elif j in (1, 5):
                    it.setFont(bold_font)
                    it.setForeground(d_fg)
                self.table.setItem(i, j, it)

        self._takvim_kpi["toplam"].setText(f"{len(filtered)} Görev")
        self._takvim_kpi["yaklasan"].setText(f"{yaklasan} Adet")
        self._takvim_kpi["tamamlanan"].setText(f"{tamam} Tamam")
        self._takvim_kpi["geciken"].setText(f"{gecik} Gecikmiş")

        self.lbl_ozet.setText(
            f"Dönem: {ay:02d}/{yil}  |  Toplam Görev: {len(filtered)}  |  Bekleyen: {yaklasan}  |  "
            f"Tamamlanan: {tamam}  |  Süresi Geçen: {gecik}"
        )

    def refresh_all(self) -> None:
        yil = int(self.calendar.yearShown())
        ay = int(self.calendar.monthShown())
        self._seed_month_if_needed(yil, ay)
        self.refresh_table()

    def export_pdf(self, file_path: str | None = None) -> str | None:
        from zirvepardus.ui.erp_forms.erp_ux_helpers import export_table_to_pdf

        firma = self.repo.get_firma(self.firma_id) or {}
        yil = int(self.calendar.yearShown())
        ay = int(self.calendar.monthShown())
        kpis = [
            ("Toplam Görev", self._takvim_kpi["toplam"].text()),
            ("Bekleyen", self._takvim_kpi["yaklasan"].text()),
            ("Tamamlanan", self._takvim_kpi["tamamlanan"].text()),
            ("Süresi Geçen", self._takvim_kpi["geciken"].text()),
        ]
        return export_table_to_pdf(
            self.table,
            f"SMMM Mali Takvim ve Beyanname Ajandası ({ay:02d}/{yil})",
            default_name=f"mali_takvim_{yil}_{ay:02d}",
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

        return export_table_to_csv(self.table, default_name="mali_takvim", parent=self, file_path=file_path)
