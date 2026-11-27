"""Logo Tiger 3 ve Mikro Jump / Fly için Cari Ekstre / Hareket Föyü ve Stok Hareket Föyü Pencereleri."""

from __future__ import annotations

from typing import Any

from PyQt5 import QtCore, QtGui, QtWidgets

from zirvepardus.db.repository import Repository, fmt_money
from zirvepardus.ui.erp_forms.pickers import _theme_colors
from zirvepardus.ui.widgets import export_table_to_csv


class ErpCariFoyDialog(QtWidgets.QDialog):
    """Logo (Hesap Özeti / Ekstre) ve Mikro (041210 Cari Hareket Föyü) Penceresi."""

    def __init__(
        self,
        repo: Repository,
        firma_id: int,
        cari_id: int,
        profil: str = "LOGO_TIGER",
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.cari_id = cari_id
        self.profil = profil
        self.cari = self.repo.get_cari(cari_id) or {}

        hdr_bg, accent, sel_bg, light_bg = _theme_colors(profil)
        is_mikro = profil == "MIKRO"
        title = "041210 - Cari Hesap Hareket Föyü" if is_mikro else "CARİ HESAP EKSTRESİ / HESAP ÖZETİ"
        badge = "MİKRO 041210" if is_mikro else "LOGO TIGER 3"

        self.setModal(True)
        self.resize(920, 560)
        self.setWindowTitle(f"{title} — [{self.cari.get('kod', '')}] {self.cari.get('unvan', '')}")

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Üst Başlık Bandı
        top = QtWidgets.QFrame()
        top.setStyleSheet(
            f"QFrame {{ background: {hdr_bg}; border-bottom: 3px solid {accent}; }} "
            "QLabel { background: transparent; border: none; color: #FFFFFF; }"
        )
        tl = QtWidgets.QHBoxLayout(top)
        tl.setContentsMargins(14, 9, 14, 9)
        b_lbl = QtWidgets.QLabel(badge)
        b_lbl.setStyleSheet(
            f"background: {accent}; color: #FFFFFF; font-weight: bold; font-size: 10px; padding: 3px 8px; border-radius: 3px;"
        )
        t_lbl = QtWidgets.QLabel(title)
        t_lbl.setStyleSheet("font-weight: bold; font-size: 13px; color: #FFFFFF;")
        tl.addWidget(b_lbl)
        tl.addWidget(t_lbl)
        tl.addStretch(1)
        tl.addWidget(QtWidgets.QLabel(f"VKN: {self.cari.get('vergi_no') or '-'}"))
        root.addWidget(top)

        body = QtWidgets.QWidget()
        body.setStyleSheet("background: #F8FAFC;")
        bv = QtWidgets.QVBoxLayout(body)
        bv.setContentsMargins(12, 10, 12, 12)
        bv.setSpacing(8)

        # Cari Bilgi & Tarih Filtre Şeridi
        flt_card = QtWidgets.QFrame()
        flt_card.setStyleSheet(
            f"QFrame {{ background: #FFFFFF; border: 1px solid #CBD5E1; border-left: 4px solid {accent}; border-radius: 4px; }}"
            "QLabel { background: transparent; border: none; }"
        )
        fl = QtWidgets.QHBoxLayout(flt_card)
        fl.setContentsMargins(12, 8, 12, 8)
        fl.setSpacing(10)

        lbl_c = QtWidgets.QLabel(f"<b>[{self.cari.get('kod', '')}]</b> {self.cari.get('unvan', '')}")
        lbl_c.setStyleSheet(f"font-size: 12px; color: {hdr_bg};")
        fl.addWidget(lbl_c, 1)

        fl.addWidget(QtWidgets.QLabel("Tarih:"))
        self.dt_bas = QtWidgets.QDateEdit(QtCore.QDate(QtCore.QDate.currentDate().year(), 1, 1))
        self.dt_bas.setCalendarPopup(True)
        self.dt_bas.setDisplayFormat("yyyy-MM-dd")
        self.dt_bit = QtWidgets.QDateEdit(QtCore.QDate.currentDate())
        self.dt_bit.setCalendarPopup(True)
        self.dt_bit.setDisplayFormat("yyyy-MM-dd")
        btn_list = QtWidgets.QPushButton("Listele [F5]")
        btn_list.setStyleSheet(
            f"QPushButton {{ background: {accent}; color: #FFFFFF; font-weight: bold; padding: 5px 12px; border-radius: 3px; }}"
        )
        btn_list.clicked.connect(self.refresh_rows)
        fl.addWidget(self.dt_bas)
        fl.addWidget(QtWidgets.QLabel("—"))
        fl.addWidget(self.dt_bit)
        fl.addWidget(btn_list)
        bv.addWidget(flt_card)

        # Ekstre Tablosu
        self.table = QtWidgets.QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(
            ["Tarih", "Evrak No", "İşlem Türü", "Açıklama", "Borç (TL)", "Alacak (TL)", "Bakiye"]
        )
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(3, QtWidgets.QHeaderView.Stretch)
        self.table.setStyleSheet(
            f"QTableWidget {{ background: #FFFFFF; alternate-background-color: {light_bg}; "
            f"border: 1px solid #CBD5E1; font-size: 11px; selection-background-color: {sel_bg}; selection-color: #FFFFFF; }}"
            f"QHeaderView::section {{ background: {hdr_bg}; color: #FFFFFF; font-weight: bold; padding: 6px; border: 1px solid #334155; }}"
        )
        bv.addWidget(self.table, 1)

        # Alt Özet & İşlemler
        bot = QtWidgets.QHBoxLayout()
        self.lbl_ozet = QtWidgets.QLabel("")
        self.lbl_ozet.setStyleSheet(
            f"background: {light_bg}; border: 1px solid #CBD5E1; border-left: 4px solid {accent}; "
            f"padding: 6px 12px; font-weight: bold; font-size: 11.5px; color: {hdr_bg};"
        )
        bot.addWidget(self.lbl_ozet, 1)

        btn_pdf = QtWidgets.QPushButton("PDF / Yazdır [Ctrl+P]")
        btn_pdf.clicked.connect(self.preview_pdf)
        btn_csv = QtWidgets.QPushButton("CSV Dışa Aktar")
        btn_csv.clicked.connect(lambda: export_table_to_csv(self, self.table, f"cari_foy_{self.cari.get('kod', '')}.csv"))
        btn_cls = QtWidgets.QPushButton("Kapat [ESC]")
        btn_cls.clicked.connect(self.reject)
        bot.addWidget(btn_pdf)
        bot.addWidget(btn_csv)
        bot.addWidget(btn_cls)
        bv.addLayout(bot)
        root.addWidget(body, 1)

        QtWidgets.QShortcut(QtGui.QKeySequence("F5"), self, self.refresh_rows)
        QtWidgets.QShortcut(QtGui.QKeySequence("Ctrl+P"), self, self.preview_pdf)
        self.refresh_rows()

    def export_pdf(self, file_path: str | None = None) -> str | None:
        from zirvepardus.ui.erp_forms.erp_ux_helpers import export_table_to_pdf

        firma = self.repo.get_firma(self.firma_id) or {}
        title = f"Cari Ekstresi — [{self.cari.get('kod', '')}] {self.cari.get('unvan', '')}"
        return export_table_to_pdf(
            self.table,
            title,
            default_name=f"cari_ekstre_{self.cari.get('kod', '')}",
            firma_info=firma,
            profil=self.profil,
            summary_text=self.lbl_ozet.text(),
            parent=self,
            file_path=file_path,
        )

    def preview_pdf(self) -> None:
        from zirvepardus.ui.erp_forms.erp_ux_helpers import preview_table_print

        firma = self.repo.get_firma(self.firma_id) or {}
        title = f"Cari Ekstresi — [{self.cari.get('kod', '')}] {self.cari.get('unvan', '')}"
        preview_table_print(
            self.table, title, firma_info=firma, profil=self.profil, summary_text=self.lbl_ozet.text(), parent=self
        )

    def refresh_rows(self) -> None:
        bas = self.dt_bas.date().toString("yyyy-MM-dd")
        bit = self.dt_bit.date().toString("yyyy-MM-dd")
        rows = self.repo.get_cari_ekstre(self.cari_id, baslangic_tarih=bas, bitis_tarih=bit)
        self.table.setRowCount(len(rows))
        top_b = 0.0
        top_a = 0.0
        son_bakiye = "0,00 -"
        for i, r in enumerate(rows):
            b = float(r.get("borc", 0.0) or 0.0)
            a = float(r.get("alacak", 0.0) or 0.0)
            top_b += b
            top_a += a
            bak_str = f"{fmt_money(r.get('bakiye', 0.0))} {r.get('bakiye_yonu', '')}"
            son_bakiye = bak_str
            vals = [
                r.get("tarih") or "",
                r.get("evrak_no") or "",
                r.get("islem_turu") or r.get("kaynak_modul") or "",
                r.get("aciklama") or "",
                fmt_money(b),
                fmt_money(a),
                bak_str,
            ]
            for j, v in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(str(v))
                if j >= 4:
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                self.table.setItem(i, j, it)
        self.lbl_ozet.setText(
            f"Hareket: {len(rows)}  |  Toplam Borç: {fmt_money(top_b)} ₺  |  "
            f"Toplam Alacak: {fmt_money(top_a)} ₺  |  Kalan Bakiye: {son_bakiye}"
        )


class ErpStokFoyDialog(QtWidgets.QDialog):
    """Logo (Malzeme Hareketleri) ve Mikro (012100 Stok Hareket Föyü) Penceresi."""

    def __init__(
        self,
        repo: Repository,
        firma_id: int,
        stok_id: int,
        profil: str = "LOGO_TIGER",
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.stok_id = stok_id
        self.profil = profil
        self.stok = self.repo.get_stok(stok_id) or {}

        hdr_bg, accent, sel_bg, light_bg = _theme_colors(profil)
        is_mikro = profil == "MIKRO"
        title = "012100 - Stok Hareket Föyü" if is_mikro else "MALZEME HAREKETLERİ"
        badge = "MİKRO 012100" if is_mikro else "LOGO TIGER 3"

        self.setModal(True)
        self.resize(900, 540)
        self.setWindowTitle(f"{title} — [{self.stok.get('kod', '')}] {self.stok.get('ad', '')}")

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        top = QtWidgets.QFrame()
        top.setStyleSheet(
            f"QFrame {{ background: {hdr_bg}; border-bottom: 3px solid {accent}; }} "
            "QLabel { background: transparent; border: none; color: #FFFFFF; }"
        )
        tl = QtWidgets.QHBoxLayout(top)
        tl.setContentsMargins(14, 9, 14, 9)
        b_lbl = QtWidgets.QLabel(badge)
        b_lbl.setStyleSheet(
            f"background: {accent}; color: #FFFFFF; font-weight: bold; font-size: 10px; padding: 3px 8px; border-radius: 3px;"
        )
        t_lbl = QtWidgets.QLabel(title)
        t_lbl.setStyleSheet("font-weight: bold; font-size: 13px; color: #FFFFFF;")
        tl.addWidget(b_lbl)
        tl.addWidget(t_lbl)
        tl.addStretch(1)
        tl.addWidget(QtWidgets.QLabel(f"Birim: {self.stok.get('birim', 'Adet')}"))
        root.addWidget(top)

        body = QtWidgets.QWidget()
        body.setStyleSheet("background: #F8FAFC;")
        bv = QtWidgets.QVBoxLayout(body)
        bv.setContentsMargins(12, 10, 12, 12)
        bv.setSpacing(8)

        hdr_card = QtWidgets.QFrame()
        hdr_card.setStyleSheet(
            f"QFrame {{ background: #FFFFFF; border: 1px solid #CBD5E1; border-left: 4px solid {accent}; border-radius: 4px; }}"
            "QLabel { background: transparent; border: none; }"
        )
        hl = QtWidgets.QHBoxLayout(hdr_card)
        hl.setContentsMargins(12, 8, 12, 8)
        lbl_s = QtWidgets.QLabel(
            f"<b>[{self.stok.get('kod', '')}]</b> {self.stok.get('ad', '')}  |  "
            f"Mevcut: {float(self.stok.get('mevcut_miktar', 0.0)):,.2f} {self.stok.get('birim', 'Adet')}"
        )
        lbl_s.setStyleSheet(f"font-size: 12px; color: {hdr_bg};")
        hl.addWidget(lbl_s, 1)
        bv.addWidget(hdr_card)

        self.table = QtWidgets.QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(
            ["Tarih", "Evrak No", "Depo", "İşlem / Açıklama", "Giriş Miktarı", "Çıkış Miktarı", "Kalan Miktar"]
        )
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(3, QtWidgets.QHeaderView.Stretch)
        self.table.setStyleSheet(
            f"QTableWidget {{ background: #FFFFFF; alternate-background-color: {light_bg}; "
            f"border: 1px solid #CBD5E1; font-size: 11px; selection-background-color: {sel_bg}; selection-color: #FFFFFF; }}"
            f"QHeaderView::section {{ background: {hdr_bg}; color: #FFFFFF; font-weight: bold; padding: 6px; border: 1px solid #334155; }}"
        )
        bv.addWidget(self.table, 1)

        bot = QtWidgets.QHBoxLayout()
        self.lbl_ozet = QtWidgets.QLabel("")
        self.lbl_ozet.setStyleSheet(
            f"background: {light_bg}; border: 1px solid #CBD5E1; border-left: 4px solid {accent}; "
            f"padding: 6px 12px; font-weight: bold; font-size: 11.5px; color: {hdr_bg};"
        )
        bot.addWidget(self.lbl_ozet, 1)
        btn_pdf = QtWidgets.QPushButton("PDF / Yazdır [Ctrl+P]")
        btn_pdf.clicked.connect(self.preview_pdf)
        btn_csv = QtWidgets.QPushButton("CSV Dışa Aktar")
        btn_csv.clicked.connect(lambda: export_table_to_csv(self, self.table, f"stok_foy_{self.stok.get('kod', '')}.csv"))
        btn_cls = QtWidgets.QPushButton("Kapat [ESC]")
        btn_cls.clicked.connect(self.reject)
        bot.addWidget(btn_pdf)
        bot.addWidget(btn_csv)
        bot.addWidget(btn_cls)
        bv.addLayout(bot)
        root.addWidget(body, 1)

        QtWidgets.QShortcut(QtGui.QKeySequence("Ctrl+P"), self, self.preview_pdf)
        self.refresh_rows()

    def export_pdf(self, file_path: str | None = None) -> str | None:
        from zirvepardus.ui.erp_forms.erp_ux_helpers import export_table_to_pdf

        firma = self.repo.get_firma(self.firma_id) or {}
        title = f"Stok Hareket Föyü — [{self.stok.get('kod', '')}] {self.stok.get('ad', '')}"
        return export_table_to_pdf(
            self.table,
            title,
            default_name=f"stok_foy_{self.stok.get('kod', '')}",
            firma_info=firma,
            profil=self.profil,
            summary_text=self.lbl_ozet.text(),
            parent=self,
            file_path=file_path,
        )

    def preview_pdf(self) -> None:
        from zirvepardus.ui.erp_forms.erp_ux_helpers import preview_table_print

        firma = self.repo.get_firma(self.firma_id) or {}
        title = f"Stok Hareket Föyü — [{self.stok.get('kod', '')}] {self.stok.get('ad', '')}"
        preview_table_print(
            self.table, title, firma_info=firma, profil=self.profil, summary_text=self.lbl_ozet.text(), parent=self
        )

    def refresh_rows(self) -> None:
        rows = self.repo.get_stok_ekstre(self.stok_id)
        self.table.setRowCount(len(rows))
        top_g = 0.0
        top_c = 0.0
        kalan = 0.0
        for i, r in enumerate(rows):
            g = float(r.get("giris_miktar", 0.0) or 0.0)
            c = float(r.get("cikis_miktar", 0.0) or 0.0)
            kalan = float(r.get("kalan_miktar", 0.0) or 0.0)
            top_g += g
            top_c += c
            ack = f"[{r.get('islem_turu', '')}] {r.get('aciklama', '')}".strip()
            vals = [
                r.get("tarih") or "",
                r.get("evrak_no") or "",
                r.get("depo_kodu") or "MERKEZ",
                ack,
                f"{g:,.2f}" if g > 0 else "",
                f"{c:,.2f}" if c > 0 else "",
                f"{kalan:,.2f}",
            ]
            for j, v in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(str(v))
                if j >= 4:
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                self.table.setItem(i, j, it)
        self.lbl_ozet.setText(
            f"Hareket: {len(rows)}  |  Toplam Giriş: {top_g:,.2f}  |  Toplam Çıkış: {top_c:,.2f}  |  Fiili Stok: {kalan:,.2f}"
        )
