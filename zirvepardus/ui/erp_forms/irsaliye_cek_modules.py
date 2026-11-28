"""Logo Tiger 3 Enterprise ve Mikro Jump/Fly v17 için yerel İrsaliye/Sipariş & Çek/Senet Modülleri.

Zirve Finansman bileşenlerini içermez; aktif ERP profiline göre Logo (Lacivert/Turuncu,
F2 Kaydet, F9 Faturala) veya Mikro (Antrasit/Turkuaz, 062100/074100 kod rozetleri,
Evrak Seri/Sıra, Alt+S Sakla) görünümünde saf ızgara olarak çalışır.
"""

from __future__ import annotations

from typing import Any, Callable

from PyQt5 import QtCore, QtGui, QtWidgets

from zirvepardus.db.repository import Repository, fmt_money
from zirvepardus.ui.erp_forms.pickers import ErpCariKodWidget, ErpStokPickerDialog, _theme_colors


def _erp_kpi_strip(
    specs: list[tuple[str, str, str]],
) -> tuple[QtWidgets.QHBoxLayout, dict[str, QtWidgets.QLabel]]:
    """Kurumsal 4'lü canlı KPI kartı şeridi üretir."""
    row = QtWidgets.QHBoxLayout()
    row.setSpacing(8)
    labels: dict[str, QtWidgets.QLabel] = {}
    for key, baslik, border_col in specs:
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
        lbl_v = QtWidgets.QLabel("0")
        lbl_v.setStyleSheet(
            f"font-size: 12pt; font-weight: bold; color: {border_col}; border: none; background: transparent;"
        )
        cv.addWidget(lbl_t)
        cv.addWidget(lbl_v)
        labels[key] = lbl_v
        row.addWidget(card, 1)
    return row, labels


def _erp_header(profil: str, mikro_kod: str, title: str, right_hint: str) -> QtWidgets.QFrame:
    hdr_bg, accent, _, _ = _theme_colors(profil)
    badge = f"MİKRO {mikro_kod}" if profil == "MIKRO" else "LOGO TIGER 3"
    bar = QtWidgets.QFrame()
    bar.setStyleSheet(
        f"QFrame {{ background: {hdr_bg}; border-bottom: 3px solid {accent}; }} "
        "QLabel { background: transparent; border: none; color: #FFFFFF; }"
    )
    hl = QtWidgets.QHBoxLayout(bar)
    hl.setContentsMargins(14, 9, 14, 9)
    b = QtWidgets.QLabel(badge)
    b.setStyleSheet(
        f"background: {accent}; color: #FFFFFF; font-weight: bold; font-size: 10px; padding: 3px 8px; border-radius: 3px;"
    )
    t = QtWidgets.QLabel(title)
    t.setStyleSheet("font-weight: bold; font-size: 13px; color: #FFFFFF;")
    h = QtWidgets.QLabel(right_hint)
    h.setStyleSheet("font-size: 10.5px; color: #CBD5E1; font-weight: bold;")
    hl.addWidget(b)
    hl.addWidget(t)
    hl.addStretch(1)
    hl.addWidget(h)
    return bar


def _erp_browser_banner(profil: str, mikro_kod: str, title: str, right_w: QtWidgets.QWidget | None = None) -> QtWidgets.QFrame:
    hdr_bg, accent, _, light_bg = _theme_colors(profil)
    badge = f"MİKRO {mikro_kod}" if profil == "MIKRO" else "LOGO TIGER 3"
    bar = QtWidgets.QFrame()
    bar.setStyleSheet(
        f"QFrame {{ background: {light_bg}; border: 1px solid #CBD5E1; border-left: 4px solid {accent}; border-radius: 3px; }}"
        "QLabel { background: transparent; border: none; }"
    )
    hl = QtWidgets.QHBoxLayout(bar)
    hl.setContentsMargins(10, 6, 10, 6)
    b = QtWidgets.QLabel(badge)
    b.setStyleSheet(
        f"background: {hdr_bg}; color: #FFFFFF; font-weight: bold; font-size: 10px; padding: 2px 8px; border-radius: 3px;"
    )
    t = QtWidgets.QLabel(title)
    t.setStyleSheet(f"color: {hdr_bg}; font-weight: bold; font-size: 12px;")
    hl.addWidget(b)
    hl.addWidget(t)
    hl.addStretch(1)
    if right_w is not None:
        hl.addWidget(right_w)
    return bar


def _erp_table_css(profil: str) -> str:
    hdr_bg, _, sel_bg, light_bg = _theme_colors(profil)
    return (
        f"QTableWidget {{ background: #FFFFFF; alternate-background-color: {light_bg}; "
        f"border: 1px solid #CBD5E1; font-size: 11px; selection-background-color: {sel_bg}; selection-color: #FFFFFF; }}"
        f"QHeaderView::section {{ background: {hdr_bg}; color: #FFFFFF; font-weight: bold; padding: 5px 7px; border: 1px solid #334155; font-size: 11px; }}"
    )


def _erp_btn(text: str, profil: str, accent: bool = False) -> QtWidgets.QPushButton:
    hdr_bg, acc_col, _, light_bg = _theme_colors(profil)
    btn = QtWidgets.QPushButton(text)
    btn.setCursor(QtCore.Qt.PointingHandCursor)
    if accent:
        btn.setStyleSheet(
            f"QPushButton {{ background: {acc_col}; color: #FFFFFF; border-radius: 3px; padding: 5px 14px; font-weight: bold; font-size: 11px; }}"
        )
    else:
        btn.setStyleSheet(
            f"QPushButton {{ background: #FFFFFF; color: {hdr_bg}; border: 1px solid #94A3B8; "
            "border-radius: 3px; padding: 5px 12px; font-weight: bold; font-size: 11px; } "
            f"QPushButton:hover {{ background: {light_bg}; border-color: {acc_col}; }}"
        )
    return btn


# ---------------------------------------------------------------------------
# 1. İRSALİYE VE SİPARİŞ MODÜLÜ (LOGO / MİKRO 062100)
# ---------------------------------------------------------------------------
class ErpIrsaliyeDialog(QtWidgets.QDialog):
    """Logo Tiger 3 / Mikro Jump (062100) İrsaliye & Sipariş Evrakı (Saf Grid)."""

    def __init__(
        self,
        repo: Repository,
        firma_id: int,
        profil: str = "LOGO_TIGER",
        default_kat: str = "IRSALIYE_SATIS",
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.profil = profil
        self.saved_belge_id: int | None = None
        self._updating_grid = False

        is_mikro = profil == "MIKRO"
        title = "062100 - İrsaliye / Sipariş Evrakı" if is_mikro else "SATIŞ / SATINALMA İRSALİYESİ"
        hint = "F10 Stok Rehberi  •  Alt+S Sakla  •  ESC Çıkış" if is_mikro else "F10 Malzeme Rehberi  •  F2 Kaydet  •  ESC Vazgeç"
        hdr_bg, acc_col, _, light_bg = _theme_colors(profil)

        self.setModal(True)
        self.setMinimumSize(940, 580)
        self.setWindowTitle(title)
        if not is_mikro:
            from zirvepardus.ui.erp_forms.logo_tiger_forms import _LOGO_STYLE

            self.setStyleSheet(_LOGO_STYLE)

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(_erp_header(profil, "062100", title, hint))

        body = QtWidgets.QWidget()
        body.setStyleSheet("background: #F4F6F9;")
        bv = QtWidgets.QVBoxLayout(body)
        bv.setContentsMargins(14, 10, 14, 12)
        bv.setSpacing(10)

        grp = QtWidgets.QGroupBox("Evrak Başlık Bilgileri")
        grp.setStyleSheet(
            f"QGroupBox {{ background: #FFFFFF; border: 1px solid #CBD5E1; border-radius: 4px; "
            f"margin-top: 8px; padding-top: 10px; font-weight: bold; color: {hdr_bg}; }}"
        )
        hg = QtWidgets.QGridLayout(grp)
        hg.setContentsMargins(12, 12, 12, 10)
        hg.setSpacing(8)

        self.cmb_kat = QtWidgets.QComboBox()
        self.cmb_kat.addItem("Satış (Sevk) İrsaliyesi", "IRSALIYE_SATIS")
        self.cmb_kat.addItem("Alış (Mal Kabul) İrsaliyesi", "IRSALIYE_ALIS")
        self.cmb_kat.addItem("Alınan Müşteri Siparişi", "SIPARIS_ALINAN")
        self.cmb_kat.addItem("Verilen Tedarikçi Siparişi", "SIPARIS_VERILEN")
        idx_k = self.cmb_kat.findData(default_kat)
        if idx_k >= 0:
            self.cmb_kat.setCurrentIndex(idx_k)

        self.txt_belge_no = QtWidgets.QLineEdit("IRS-0001" if not is_mikro else "IR-000001")
        self.dt_tarih = QtWidgets.QDateEdit(QtCore.QDate.currentDate())
        self.dt_tarih.setCalendarPopup(True)
        self.dt_tarih.setDisplayFormat("dd.MM.yyyy")

        self.w_cari = ErpCariKodWidget(self.repo, self.firma_id, profil=profil, allow_empty=False, parent=self)
        cariler = self.repo.list_cariler(self.firma_id)
        if cariler:
            self.w_cari.apply_cari(cariler[0])

        self.txt_depo = QtWidgets.QLineEdit("MERKEZ")
        self.txt_ack = QtWidgets.QLineEdit()
        self.txt_ack.setPlaceholderText("Sevk / sipariş açıklaması...")

        hg.addWidget(QtWidgets.QLabel("Evrak Türü:"), 0, 0)
        hg.addWidget(self.cmb_kat, 0, 1)
        hg.addWidget(QtWidgets.QLabel("Seri/No:" if is_mikro else "Fiş No:"), 0, 2)
        hg.addWidget(self.txt_belge_no, 0, 3)
        hg.addWidget(QtWidgets.QLabel("Tarih:"), 0, 4)
        hg.addWidget(self.dt_tarih, 0, 5)

        hg.addWidget(QtWidgets.QLabel("Cari Hesap (*):"), 1, 0)
        hg.addWidget(self.w_cari, 1, 1, 1, 3)
        hg.addWidget(QtWidgets.QLabel("Depo/Ambar:"), 1, 4)
        hg.addWidget(self.txt_depo, 1, 5)

        hg.addWidget(QtWidgets.QLabel("Açıklama:"), 2, 0)
        hg.addWidget(self.txt_ack, 2, 1, 1, 5)
        bv.addWidget(grp)

        # 7 Sütunlu Saf İrsaliye Satır Izgarası
        self.tbl = QtWidgets.QTableWidget(0, 7)
        self.tbl.setHorizontalHeaderLabels(
            ["Stok/Malzeme Kodu [F10]", "Açıklama", "Miktar", "Birim", "Birim Fiyat", "KDV %", "Tutar (TL)"]
        )
        self.tbl.setStyleSheet(_erp_table_css(profil))
        self.tbl.verticalHeader().setVisible(False)
        hh = self.tbl.horizontalHeader()
        hh.setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
        self.tbl.setColumnWidth(0, 175)
        self.tbl.setColumnWidth(2, 75)
        self.tbl.setColumnWidth(3, 68)
        self.tbl.setColumnWidth(4, 100)
        self.tbl.setColumnWidth(5, 65)
        self.tbl.setColumnWidth(6, 115)
        self.tbl.itemChanged.connect(self._on_cell_changed)
        self.tbl.installEventFilter(self)
        bv.addWidget(self.tbl, 1)

        bot_info = QtWidgets.QHBoxLayout()
        btn_pick = _erp_btn("[F10] Stok Seç", profil, accent=True)
        btn_add = _erp_btn("+ Satır Ekle", profil)
        btn_pick.clicked.connect(self._open_stok_picker)
        btn_add.clicked.connect(self._append_empty_row)
        bot_info.addWidget(btn_pick)
        bot_info.addWidget(btn_add)
        bot_info.addStretch(1)
        self.lbl_tot = QtWidgets.QLabel("Ara Toplam: 0,00 ₺  |  KDV: 0,00 ₺  |  Genel Toplam: 0,00 ₺")
        self.lbl_tot.setStyleSheet(
            f"background: {light_bg}; border: 1px solid #CBD5E1; border-left: 4px solid {acc_col}; "
            f"padding: 6px 12px; font-weight: bold; color: {hdr_bg};"
        )
        bot_info.addWidget(self.lbl_tot)
        bv.addLayout(bot_info)

        btns = QtWidgets.QHBoxLayout()
        btns.addStretch(1)
        btn_save = _erp_btn("Alt+S • Sakla" if is_mikro else "Kaydet [F2]", profil, accent=True)
        btn_cancel = _erp_btn("ESC • Çıkış" if is_mikro else "Vazgeç [Esc]", profil)
        btn_save.clicked.connect(self._on_save)
        btn_cancel.clicked.connect(self.reject)
        btns.addWidget(btn_save)
        btns.addWidget(btn_cancel)
        bv.addLayout(btns)
        root.addWidget(body, 1)
        if not is_mikro:
            from zirvepardus.ui.erp_forms.logo_tiger_forms import build_tiger_status_bar

            root.addWidget(build_tiger_status_bar("Satış / Satınalma İrsaliyesi  •  F10 Rehber  •  F2 Kaydet"))

        for seq in ("F2", "Alt+S"):
            QtWidgets.QShortcut(QtGui.QKeySequence(seq), self, self._on_save)
        QtWidgets.QShortcut(QtGui.QKeySequence("F10"), self, self._open_stok_picker)
        for _ in range(4):
            self._append_empty_row()
        self.tbl.setCurrentCell(0, 0)

    def eventFilter(self, obj: QtCore.QObject, event: QtCore.QEvent) -> bool:
        if obj is getattr(self, "tbl", None) and event.type() == QtCore.QEvent.KeyPress:
            if event.key() in (QtCore.Qt.Key_F1, QtCore.Qt.Key_F10):  # type: ignore[attr-defined]
                self._open_stok_picker()
                return True
        return super().eventFilter(obj, event)

    def _open_stok_picker(self) -> None:
        r = max(0, self.tbl.currentRow())
        cur = self.tbl.item(r, 0).text().strip() if self.tbl.item(r, 0) else ""
        dlg = ErpStokPickerDialog(self.repo, self.firma_id, profil=self.profil, initial_query=cur, parent=self)
        if dlg.exec_() == QtWidgets.QDialog.Accepted and dlg.secilen_stok:
            self._apply_stok(r, dlg.secilen_stok)
            self.tbl.setCurrentCell(r, 2)

    def _append_empty_row(self) -> None:
        self._updating_grid = True
        r = self.tbl.rowCount()
        self.tbl.insertRow(r)
        for c_i in range(7):
            it = QtWidgets.QTableWidgetItem("")
            if c_i in (2, 4, 5, 6):
                it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
            if c_i in (1, 3, 6):
                it.setFlags(it.flags() & ~QtCore.Qt.ItemIsEditable)
            self.tbl.setItem(r, c_i, it)
        self._updating_grid = False

    def _apply_stok(self, r: int, st: dict[str, Any]) -> None:
        self._updating_grid = True
        try:
            kat = self.cmb_kat.currentData()
            fiyat = float(st.get("alis_fiyati", 0.0) if kat in ("IRSALIYE_ALIS", "SIPARIS_VERILEN") else st.get("satis_fiyati", 0.0) or 0.0)
            kdv = float(st.get("kdv_orani", 20.0) or 20.0)
            it0 = self.tbl.item(r, 0)
            if it0 is None:
                it0 = QtWidgets.QTableWidgetItem()
                self.tbl.setItem(r, 0, it0)
            it0.setText(str(st["kod"]))
            it0.setData(QtCore.Qt.UserRole, st)
            self.tbl.item(r, 1).setText(str(st["ad"]))
            if not self.tbl.item(r, 2).text().strip():
                self.tbl.item(r, 2).setText("1")
            self.tbl.item(r, 3).setText(str(st.get("birim") or "Adet"))
            self.tbl.item(r, 4).setText(f"{fiyat:.2f}")
            self.tbl.item(r, 5).setText(f"{kdv:.0f}")
        finally:
            self._updating_grid = False
        self._recalc()

    def _on_cell_changed(self, item: QtWidgets.QTableWidgetItem) -> None:
        if self._updating_grid:
            return
        if item.column() == 0:
            q = item.text().strip().upper()
            st = next(
                (s for s in self.repo.list_stoklar(self.firma_id) if str(s["kod"]).upper() == q or str(s.get("barkod") or "").upper() == q),
                None,
            )
            if st:
                self._apply_stok(item.row(), st)
                return
        if item.column() in (2, 4, 5):
            self._recalc()

    @staticmethod
    def _num(it: QtWidgets.QTableWidgetItem | None, d: float = 0.0) -> float:
        if not it:
            return d
        try:
            return float(it.text().strip().replace(",", ".") or d)
        except ValueError:
            return d

    def _recalc(self) -> None:
        self._updating_grid = True
        ara = 0.0
        kdv = 0.0
        try:
            for r in range(self.tbl.rowCount()):
                m = self._num(self.tbl.item(r, 2), 0.0)
                f = self._num(self.tbl.item(r, 4), 0.0)
                ko = self._num(self.tbl.item(r, 5), 20.0)
                if m > 0 or f > 0:
                    mt = round(m * f, 2)
                    kt = round(mt * ko / 100.0, 2)
                    ara += mt
                    kdv += kt
                    if self.tbl.item(r, 6):
                        self.tbl.item(r, 6).setText(fmt_money(mt + kt))
        finally:
            self._updating_grid = False
        self.lbl_tot.setText(f"Ara Toplam: {fmt_money(ara)} ₺  |  KDV: {fmt_money(kdv)} ₺  |  Genel Toplam: {fmt_money(ara + kdv)} ₺")

    def _on_save(self) -> None:
        cid = self.w_cari.current_cari_id()
        if not cid:
            return
        kalemler: list[dict[str, Any]] = []
        for r in range(self.tbl.rowCount()):
            kod = self.tbl.item(r, 0).text().strip() if self.tbl.item(r, 0) else ""
            st = self.tbl.item(r, 0).data(QtCore.Qt.UserRole) if self.tbl.item(r, 0) else None
            m = self._num(self.tbl.item(r, 2), 0.0)
            if not kod or m <= 0:
                continue
            kalemler.append(
                {
                    "stok_id": int(st["id"]) if isinstance(st, dict) else None,
                    "stok_kodu": kod,
                    "stok_adi": (self.tbl.item(r, 1).text().strip() if self.tbl.item(r, 1) else "") or kod,
                    "miktar": m,
                    "birim": (self.tbl.item(r, 3).text().strip() if self.tbl.item(r, 3) else "") or "Adet",
                    "birim_fiyat": self._num(self.tbl.item(r, 4), 0.0),
                    "kdv_orani": self._num(self.tbl.item(r, 5), 20.0),
                }
            )
        try:
            self.saved_belge_id = self.repo.save_irsaliye_siparis(
                firma_id=self.firma_id,
                belge_no=self.txt_belge_no.text().strip() or "IRS-0001",
                belge_kategorisi=self.cmb_kat.currentData(),
                tarih=self.dt_tarih.date().toString("yyyy-MM-dd"),
                cari_id=int(cid),
                kalemler=kalemler,
                aciklama=self.txt_ack.text().strip() or "İrsaliye / Sipariş Evrakı",
                depo_kodu=self.txt_depo.text().strip() or "MERKEZ",
            )
            self.accept()
        except Exception as exc:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Kayıt Hatası", str(exc))


def export_sevk_irsaliyesi_pdf(
    detay: dict[str, Any],
    firma_info: dict[str, Any] | None = None,
    profil: str = "LOGO_TIGER",
    parent: QtWidgets.QWidget | None = None,
    file_path: str | None = None,
) -> str | None:
    """Seçili İrsaliye veya Sipariş belgesini resmi A4 Sevk İrsaliyesi / Sipariş Formu PDF olarak üretir."""
    from datetime import datetime
    import html as _html
    from PyQt5 import QtPrintSupport

    target = file_path
    if not target:
        bno = str(detay.get("belge_no") or "evrak")
        selected, _ = QtWidgets.QFileDialog.getSaveFileName(
            parent,
            "İrsaliye / Sipariş Formu PDF Kaydet",
            f"{bno}.pdf",
            "PDF Dosyası (*.pdf);;Tüm Dosyalar (*)",
        )
        if not selected:
            return None
        target = selected if selected.lower().endswith(".pdf") else f"{selected}.pdf"

    hdr_bg, acc_col, _, light_bg = _theme_colors(profil)
    f = firma_info or {}
    unvan = _html.escape(str(f.get("unvan") or "ZİRVE PARDUS ERP"))
    vkn = _html.escape(str(f.get("vergi_no") or f.get("tc_kimlik_no") or "-"))
    kat = str(detay.get("belge_kategorisi") or "IRSALIYE_SATIS")
    evrak_baslik = "SİPARİŞ FORMU (063100)" if "SIPARIS" in kat else "SEVK İRSALİYESİ / TESLİM FİŞİ (062100)"
    cari = _html.escape(f"[{detay.get('cari_kodu', '')}] {detay.get('cari_unvan', '')}")
    bno = _html.escape(str(detay.get("belge_no") or ""))
    tarih = _html.escape(str(detay.get("tarih") or ""))
    depo = _html.escape(str(detay.get("depo_kodu") or "MERKEZ"))
    durum = _html.escape(str(detay.get("durum") or "BEKLIYOR"))
    tarih_now = datetime.now().strftime("%d.%m.%Y %H:%M")

    kalemler = detay.get("kalemler") or []
    satir_html = "".join(
        f'<tr style="background:{"#F8FAFC" if idx % 2 == 1 else "#FFFFFF"};">'
        f"<td>{idx + 1}</td>"
        f"<td>{_html.escape(str(k.get('stok_kodu') or ''))}</td>"
        f"<td>{_html.escape(str(k.get('stok_adi') or ''))}</td>"
        f"<td align='right'>{fmt_money(k.get('miktar') or 0.0)}</td>"
        f"<td>{_html.escape(str(k.get('birim') or 'Adet'))}</td>"
        f"<td align='right'>{fmt_money(k.get('birim_fiyat') or 0.0)}</td>"
        f"<td align='right'>%{float(k.get('kdv_orani') or 20.0):.0f}</td>"
        f"<td align='right'><b>{fmt_money(k.get('toplam_tutar') or 0.0)}</b></td></tr>"
        for idx, k in enumerate(kalemler)
    )

    html_doc = f"""
    <html><head><meta charset="utf-8" />
    <style>
      body {{ font-family: 'DejaVu Sans', sans-serif; font-size: 8.5pt; color: #0F172A; }}
      .hdr {{ border-bottom: 3px solid {acc_col}; padding-bottom: 6px; margin-bottom: 10px; }}
      .ttl {{ font-size: 13pt; font-weight: bold; color: {hdr_bg}; }}
      .meta {{ font-size: 8.5pt; color: #475569; margin-top: 2px; }}
      table.box {{ width: 100%; border-collapse: collapse; margin-bottom: 10px; }}
      table.box th {{ background: {hdr_bg}; color: #FFFFFF; padding: 5px 6px; border: 1px solid #334155; text-align: left; font-size: 8.5pt; }}
      table.box td {{ padding: 4px 6px; border: 1px solid #CBD5E1; font-size: 8pt; }}
    </style></head><body>
      <div class="hdr">
        <div class="ttl">{unvan} — {evrak_baslik}</div>
        <div class="meta">VKN/TCKN: {vkn} &nbsp;|&nbsp; Düzenleme: {tarih_now}</div>
      </div>
      <table class="box" width="100%">
        <tr><th colspan="4">BELGE VE CARİ BİLGİLERİ</th></tr>
        <tr>
          <td><b>Evrak No:</b> {bno}</td>
          <td><b>Tarih:</b> {tarih}</td>
          <td><b>Depo:</b> {depo}</td>
          <td><b>Durum:</b> {durum}</td>
        </tr>
        <tr><td colspan="4"><b>Cari / Muhatap:</b> {cari}</td></tr>
      </table>
      <table class="box" width="100%">
        <tr><th>#</th><th>Stok Kodu</th><th>Stok / Hizmet Açıklaması</th><th style="text-align:right;">Miktar</th><th>Birim</th><th style="text-align:right;">Birim Fiyat</th><th style="text-align:right;">KDV</th><th style="text-align:right;">Tutar (TL)</th></tr>
        {satir_html}
      </table>
      <table class="box" width="100%">
        <tr style="background:{light_bg};font-weight:bold;">
          <td width="34%">Ara Toplam: {fmt_money(detay.get('ara_toplam', 0.0))} ₺</td>
          <td width="33%">KDV Toplamı: {fmt_money(detay.get('kdv_toplam', 0.0))} ₺</td>
          <td width="33%" style="background:{hdr_bg};color:#FFFFFF;text-align:right;">GENEL TOPLAM: {fmt_money(detay.get('genel_toplam', 0.0))} ₺</td>
        </tr>
      </table>
      <table width="100%" cellspacing="0" cellpadding="6" style="margin-top:14px;">
        <tr>
          <td width="50%" style="border:1px solid #CBD5E1;padding:8px 12px;">
            <div style="font-size:7.5pt;color:#475569;font-weight:bold;">TESLİM EDEN / DEPO YETKİLİSİ</div>
            <div style="font-size:8.5pt;font-weight:bold;margin-top:4px;">{unvan}</div>
            <div style="font-size:7.5pt;color:#64748B;margin-top:16px;">Tarih / Kaşe / İmza</div>
          </td>
          <td width="50%" style="border:1px solid #CBD5E1;padding:8px 12px;">
            <div style="font-size:7.5pt;color:#475569;font-weight:bold;">TESLİM ALAN (EKSİKSİZ TESLİM ALDIM)</div>
            <div style="font-size:8.5pt;font-weight:bold;margin-top:4px;">{cari}</div>
            <div style="font-size:7.5pt;color:#64748B;margin-top:16px;">Ad Soyad / Tarih / İmza</div>
          </td>
        </tr>
      </table>
    </body></html>
    """

    printer = QtPrintSupport.QPrinter(QtPrintSupport.QPrinter.HighResolution)
    printer.setPageSize(QtPrintSupport.QPrinter.A4)
    printer.setOrientation(QtPrintSupport.QPrinter.Portrait)
    printer.setOutputFormat(QtPrintSupport.QPrinter.PdfFormat)
    printer.setOutputFileName(str(target))
    doc = QtGui.QTextDocument()
    doc.setHtml(html_doc)
    doc.print_(printer)
    return str(target)


class ErpIrsaliyeBrowser(QtWidgets.QWidget):
    """Logo Tiger 3 / Mikro Jump (062100/063100) 3 Sekmeli İrsaliye & Sipariş Merkezi."""

    veri_degisti = QtCore.pyqtSignal()

    def __init__(self, repo: Repository, firma_id: int, close_cb: Callable[[], None], profil: str = "LOGO_TIGER", parent: QtWidgets.QWidget | None = None) -> None:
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

        vbox = QtWidgets.QVBoxLayout(self)
        vbox.setContentsMargins(8, 8, 8, 8)
        vbox.setSpacing(6)

        right_w = QtWidgets.QWidget()
        rl = QtWidgets.QHBoxLayout(right_w)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.setSpacing(6)
        self.txt_ara = QtWidgets.QLineEdit()
        self.txt_ara.setPlaceholderText("Evrak no veya cari ara...")
        self.txt_ara.setMinimumWidth(190)
        self.txt_ara.textChanged.connect(self.refresh_all)
        self.cmb_filtre = QtWidgets.QComboBox()
        self.cmb_filtre.addItem("Tümü", "TUMU")
        self.cmb_filtre.addItem("Satış İrsaliyesi", "IRSALIYE_SATIS")
        self.cmb_filtre.addItem("Alış İrsaliyesi", "IRSALIYE_ALIS")
        self.cmb_filtre.addItem("Alınan Sipariş", "SIPARIS_ALINAN")
        self.cmb_filtre.addItem("Verilen Sipariş", "SIPARIS_VERILEN")
        self.cmb_filtre.currentIndexChanged.connect(self.refresh_all)
        rl.addWidget(self.txt_ara)
        rl.addWidget(self.cmb_filtre)
        vbox.addWidget(_erp_browser_banner(profil, "062100", "İrsaliye ve Sipariş Merkezi (062100 / 063100)", right_w))

        kpi_row, self._irs_kpi = _erp_kpi_strip(
            [
                ("toplam_belge", "TOPLAM EVRAK", self._hdr_bg),
                ("bekleyen", "FATURALANACAK (BEKLEYEN)", self._acc_col),
                ("faturalanan", "FATURALANDIRILAN", "#0F766E"),
                ("toplam_tutar", "GENEL TOPLAM TUTAR", "#1D4ED8"),
            ]
        )
        vbox.addLayout(kpi_row)

        self.tabs = QtWidgets.QTabWidget()
        self.tabs.setStyleSheet(
            "QTabBar::tab { background: #E2E8F0; color: #1E293B; padding: 7px 14px; "
            "font-weight: bold; font-size: 11px; min-width: 140px; } "
            f"QTabBar::tab:selected {{ background: #FFFFFF; color: {hdr_bg}; border-top: 3px solid {acc_col}; }}"
        )

        self.tbl_irsaliye = self._make_evrak_table(profil)
        self.tbl_siparis = self._make_evrak_table(profil)
        self.table = self._make_evrak_table(profil)
        self.tabs.addTab(self.tbl_irsaliye, "İrsaliyeler (062100)")
        self.tabs.addTab(self.tbl_siparis, "Siparişler (063100)")
        self.tabs.addTab(self.table, "Tüm Evraklar")
        vbox.addWidget(self.tabs, 1)

        self.lbl_ozet = QtWidgets.QLabel("İrsaliye / sipariş özetleri yükleniyor...")
        self.lbl_ozet.setStyleSheet(
            f"background: {light_bg}; border: 1px solid #CBD5E1; border-left: 4px solid {acc_col}; "
            f"padding: 6px 12px; font-weight: bold; font-size: 11px; color: {hdr_bg};"
        )
        vbox.addWidget(self.lbl_ozet)

        act = QtWidgets.QHBoxLayout()
        btn_s = _erp_btn("F4 • Satış İrsaliyesi" if self.is_mikro else "Yeni Satış İrsaliyesi [Ins]", profil, accent=True)
        btn_a = _erp_btn("Alış İrsaliyesi", profil)
        btn_sip_a = _erp_btn("+ Alınan Sipariş", profil)
        btn_sip_v = _erp_btn("+ Verilen Sipariş", profil)
        btn_fat = _erp_btn("F9 • Faturalaştır", profil)
        btn_evrak_pdf = _erp_btn("Evrak PDF (İrsaliye/Sipariş)", profil)
        btn_d = _erp_btn("Sil", profil)
        btn_pdf = _erp_btn("Liste PDF [Ctrl+P]", profil)
        btn_csv = _erp_btn("Excel / CSV [Ctrl+E]", profil)
        btn_c = _erp_btn("ESC • Çıkış" if self.is_mikro else "Kapat [Esc]", profil)

        btn_s.clicked.connect(lambda: self._open_dialog("IRSALIYE_SATIS"))
        btn_a.clicked.connect(lambda: self._open_dialog("IRSALIYE_ALIS"))
        btn_sip_a.clicked.connect(lambda: self._open_dialog("SIPARIS_ALINAN"))
        btn_sip_v.clicked.connect(lambda: self._open_dialog("SIPARIS_VERILEN"))
        btn_fat.clicked.connect(self.faturalastir_secili)
        btn_evrak_pdf.clicked.connect(lambda: self.export_selected_belge_pdf())
        btn_d.clicked.connect(self._delete_selected)
        btn_pdf.clicked.connect(lambda: self.export_pdf())
        btn_csv.clicked.connect(lambda: self.export_csv())
        btn_c.clicked.connect(self.close_cb)
        for b in (btn_s, btn_a, btn_sip_a, btn_sip_v, btn_fat, btn_evrak_pdf, btn_d, btn_pdf, btn_csv):
            act.addWidget(b)
        act.addStretch(1)
        act.addWidget(btn_c)
        vbox.addLayout(act)

        QtWidgets.QShortcut(QtGui.QKeySequence("F5"), self, self.refresh_all)
        QtWidgets.QShortcut(QtGui.QKeySequence("Ctrl+P"), self, self.export_pdf)
        QtWidgets.QShortcut(QtGui.QKeySequence("Ctrl+E"), self, self.export_csv)
        QtWidgets.QShortcut(QtGui.QKeySequence("Escape"), self, self.close_cb)
        self.refresh_all()

    def _make_evrak_table(self, profil: str) -> QtWidgets.QTableWidget:
        tbl = QtWidgets.QTableWidget(0, 6)
        tbl.setHorizontalHeaderLabels(["Tarih", "Evrak No", "Evrak Türü", "Cari Ünvanı", "Durum", "Genel Toplam"])
        tbl.setStyleSheet(_erp_table_css(profil))
        tbl.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        tbl.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        tbl.setAlternatingRowColors(True)
        tbl.verticalHeader().setVisible(False)
        bhh = tbl.horizontalHeader()
        bhh.setSectionResizeMode(3, QtWidgets.QHeaderView.Stretch)
        tbl.setColumnWidth(0, 95)
        tbl.setColumnWidth(1, 130)
        tbl.setColumnWidth(2, 140)
        tbl.setColumnWidth(4, 125)
        tbl.setColumnWidth(5, 125)
        return tbl

    def _active_table(self) -> QtWidgets.QTableWidget:
        idx = self.tabs.currentIndex()
        if idx == 0:
            return self.tbl_irsaliye
        if idx == 1:
            return self.tbl_siparis
        return self.table

    def _selected_belge_id(self) -> int | None:
        tbl = self._active_table()
        r = tbl.currentRow()
        if r < 0 or not tbl.item(r, 0):
            if tbl.rowCount() > 0 and tbl.item(0, 0):
                r = 0
            else:
                return None
        bid = tbl.item(r, 0).data(QtCore.Qt.UserRole)
        return int(bid) if bid else None

    def _open_dialog(self, kat: str) -> None:
        dlg = ErpIrsaliyeDialog(self.repo, self.firma_id, profil=self.profil, default_kat=kat, parent=self)
        if dlg.exec_() == QtWidgets.QDialog.Accepted:
            self.refresh_all()
            self.veri_degisti.emit()

    def faturalastir_secili(self) -> None:
        bid = self._selected_belge_id()
        if not bid:
            return
        try:
            self.repo.faturalastir_belge(int(bid))
            self.refresh_all()
            self.veri_degisti.emit()
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.information(self, "Faturalaştırıldı", "Seçili belge başarıyla faturaya dönüştürüldü.")
        except Exception as exc:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "İşlem Hatası", str(exc))

    def _delete_selected(self) -> None:
        tbl = self._active_table()
        r = tbl.currentRow()
        if r < 0 or not tbl.item(r, 0):
            return
        bid = tbl.item(r, 0).data(QtCore.Qt.UserRole)
        if bid:
            self.repo.delete_irsaliye_siparis(int(bid))
            self.refresh_all()
            self.veri_degisti.emit()

    def _populate_evrak_table(self, tbl: QtWidgets.QTableWidget, rows: list[dict[str, Any]]) -> None:
        bold_font = QtGui.QFont()
        bold_font.setBold(True)
        ok_fg = QtGui.QColor("#0F766E")
        wait_fg = QtGui.QColor("#B45309")

        tbl.setRowCount(len(rows))
        for i, b in enumerate(rows):
            durum = str(b.get("durum") or "BEKLIYOR")
            gtot = float(b.get("genel_toplam", 0.0))
            vals = [
                b.get("tarih") or "",
                b.get("belge_no") or "",
                b.get("belge_kategorisi") or "",
                b.get("cari_unvan") or "",
                durum,
                fmt_money(gtot),
            ]
            for j, v in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(str(v))
                if j == 0:
                    it.setData(QtCore.Qt.UserRole, int(b["id"]))
                if j == 4:
                    it.setFont(bold_font)
                    it.setForeground(ok_fg if durum.upper() == "FATURALANDI" else wait_fg)
                if j == 5:
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                tbl.setItem(i, j, it)

    def refresh_all(self) -> None:
        rows = self.repo.list_irsaliye_siparis(self.firma_id, belge_kategorisi=self.cmb_filtre.currentData())
        q = self.txt_ara.text().strip().lower()
        if q:
            rows = [
                r
                for r in rows
                if q in str(r.get("belge_no") or "").lower()
                or q in str(r.get("cari_unvan") or "").lower()
                or q in str(r.get("belge_kategorisi") or "").lower()
            ]

        irs_rows = [r for r in rows if "SIPARIS" not in str(r.get("belge_kategorisi") or "").upper()]
        sip_rows = [r for r in rows if "SIPARIS" in str(r.get("belge_kategorisi") or "").upper()]
        self._populate_evrak_table(self.tbl_irsaliye, irs_rows)
        self._populate_evrak_table(self.tbl_siparis, sip_rows)
        self._populate_evrak_table(self.table, rows)

        bekleyen = sum(1 for r in rows if str(r.get("durum") or "BEKLIYOR").upper() != "FATURALANDI")
        faturalanan = len(rows) - bekleyen
        toplam_tutar = sum(float(r.get("genel_toplam", 0.0)) for r in rows)

        self._irs_kpi["toplam_belge"].setText(f"{len(rows)} Adet")
        self._irs_kpi["bekleyen"].setText(f"{bekleyen} Adet")
        self._irs_kpi["faturalanan"].setText(f"{faturalanan} Adet")
        self._irs_kpi["toplam_tutar"].setText(f"{fmt_money(toplam_tutar)} ₺")
        self.lbl_ozet.setText(
            f"İrsaliye: {len(irs_rows)}  |  Sipariş: {len(sip_rows)}  |  Bekleyen: {bekleyen}  |  "
            f"Faturalanan: {faturalanan}  |  Genel Toplam: {fmt_money(toplam_tutar)} ₺"
        )

    def export_selected_belge_pdf(self, file_path: str | None = None) -> str | None:
        bid = self._selected_belge_id()
        if not bid:
            return None
        detay = self.repo.get_irsaliye_siparis_detay(bid)
        if not detay:
            return None
        firma = self.repo.get_firma(self.firma_id) or {}
        return export_sevk_irsaliyesi_pdf(detay, firma_info=firma, profil=self.profil, parent=self, file_path=file_path)

    def export_pdf(self, file_path: str | None = None) -> str | None:
        from zirvepardus.ui.erp_forms.erp_ux_helpers import export_table_to_pdf

        firma = self.repo.get_firma(self.firma_id) or {}
        idx = self.tabs.currentIndex()
        baslik = (
            "Sevk ve Alış İrsaliyeleri (062100)"
            if idx == 0
            else ("Alınan ve Verilen Siparişler (063100)" if idx == 1 else "İrsaliye ve Sipariş Listesi")
        )
        kpis = [
            ("Toplam Evrak", self._irs_kpi["toplam_belge"].text()),
            ("Faturalanacak", self._irs_kpi["bekleyen"].text()),
            ("Faturalandırılan", self._irs_kpi["faturalanan"].text()),
            ("Genel Toplam", self._irs_kpi["toplam_tutar"].text()),
        ]
        return export_table_to_pdf(
            self._active_table(),
            baslik,
            default_name="irsaliye_siparis_listesi",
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

        return export_table_to_csv(self._active_table(), default_name="irsaliye_siparis", parent=self, file_path=file_path)


# ---------------------------------------------------------------------------
# 2. ÇEK / SENET BORDROLARI MODÜLÜ (LOGO / MİKRO 074100)
# ---------------------------------------------------------------------------
class ErpCekSenetBordroDialog(QtWidgets.QDialog):
    """Logo Tiger 3 / Mikro Jump (074100) Çek / Senet Bordrosu Giriş Ekranı."""

    def __init__(
        self,
        repo: Repository,
        firma_id: int,
        profil: str = "LOGO_TIGER",
        default_tur: str = "GIRIS",
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.profil = profil
        self.saved_bordro_id: int | None = None

        is_mikro = profil == "MIKRO"
        title = "074100 - Çek / Senet Bordrosu" if is_mikro else "ÇEK / SENET BORDROSU"
        hint = "Alt+S Sakla  •  ESC Çıkış" if is_mikro else "F2 Kaydet  •  ESC Vazgeç"
        hdr_bg, acc_col, _, light_bg = _theme_colors(profil)

        self.setModal(True)
        self.setMinimumSize(940, 540)
        self.setWindowTitle(title)
        if not is_mikro:
            from zirvepardus.ui.erp_forms.logo_tiger_forms import _LOGO_STYLE

            self.setStyleSheet(_LOGO_STYLE)

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(_erp_header(profil, "074100", title, hint))

        body = QtWidgets.QWidget()
        body.setStyleSheet("background: #F4F6F9;")
        bv = QtWidgets.QVBoxLayout(body)
        bv.setContentsMargins(14, 10, 14, 12)
        bv.setSpacing(10)

        grp = QtWidgets.QGroupBox("Bordro Başlık Bilgileri")
        grp.setStyleSheet(
            f"QGroupBox {{ background: #FFFFFF; border: 1px solid #CBD5E1; border-radius: 4px; "
            f"margin-top: 8px; padding-top: 10px; font-weight: bold; color: {hdr_bg}; }}"
        )
        hg = QtWidgets.QGridLayout(grp)
        hg.setContentsMargins(12, 12, 12, 10)
        hg.setSpacing(8)

        self.cmb_tur = QtWidgets.QComboBox()
        self.cmb_tur.addItem("(01) Çek / Senet Giriş Bordrosu (Müşteriden)", "GIRIS")
        self.cmb_tur.addItem("(03) Çek / Senet Çıkış (Cari Hesaba Ciro)", "CIKIS_CARI")
        self.cmb_tur.addItem("(04) Kendi Çek / Senedimiz (Borç Verilen)", "BORC_VERILEN")
        idx_t = self.cmb_tur.findData(default_tur)
        if idx_t >= 0:
            self.cmb_tur.setCurrentIndex(idx_t)

        self.txt_bordro_no = QtWidgets.QLineEdit("CS-2026-001")
        self.txt_bordro_no.setMinimumWidth(120)
        self.dt_tarih = QtWidgets.QDateEdit(QtCore.QDate.currentDate())
        self.dt_tarih.setCalendarPopup(True)
        self.dt_tarih.setDisplayFormat("dd.MM.yyyy")

        self.w_cari = ErpCariKodWidget(self.repo, self.firma_id, profil=profil, allow_empty=False, parent=self)
        cariler = self.repo.list_cariler(self.firma_id)
        if cariler:
            self.w_cari.apply_cari(cariler[0])

        self.txt_ack = QtWidgets.QLineEdit()
        self.txt_ack.setPlaceholderText("Bordro açıklaması...")

        hg.addWidget(QtWidgets.QLabel("Bordro Türü:"), 0, 0)
        hg.addWidget(self.cmb_tur, 0, 1)
        hg.addWidget(QtWidgets.QLabel("Bordro No:"), 0, 2)
        hg.addWidget(self.txt_bordro_no, 0, 3)
        hg.addWidget(QtWidgets.QLabel("Tarih:"), 0, 4)
        hg.addWidget(self.dt_tarih, 0, 5)
        hg.addWidget(QtWidgets.QLabel("Cari Hesap (*):"), 1, 0)
        hg.addWidget(self.w_cari, 1, 1, 1, 3)
        hg.addWidget(QtWidgets.QLabel("Açıklama:"), 1, 4)
        hg.addWidget(self.txt_ack, 1, 5)
        bv.addWidget(grp)

        # 6 Sütunlu Saf Çek/Senet Kalem Tablosu
        self.tbl = QtWidgets.QTableWidget(0, 6)
        self.tbl.setHorizontalHeaderLabels(
            ["Tip (CEK / SENET)", "Çek / Senet No", "Vade (YYYY-AA-GG)", "Banka / Şube", "Keşideci / Borçlu", "Tutar (TL)"]
        )
        self.tbl.setStyleSheet(_erp_table_css(profil))
        self.tbl.verticalHeader().setVisible(False)
        chh = self.tbl.horizontalHeader()
        chh.setSectionResizeMode(4, QtWidgets.QHeaderView.Stretch)
        self.tbl.setColumnWidth(0, 140)
        self.tbl.setColumnWidth(1, 120)
        self.tbl.setColumnWidth(2, 145)
        self.tbl.setColumnWidth(3, 155)
        self.tbl.setColumnWidth(5, 115)
        self.tbl.itemChanged.connect(self._recalc)
        bv.addWidget(self.tbl, 1)

        sat_bar = QtWidgets.QHBoxLayout()
        btn_add = _erp_btn("+ Evrak Satırı Ekle", profil)
        btn_del = _erp_btn("- Satır Sil", profil)
        btn_add.clicked.connect(self._append_row)
        btn_del.clicked.connect(self._remove_row)
        sat_bar.addWidget(btn_add)
        sat_bar.addWidget(btn_del)
        sat_bar.addStretch(1)
        self.lbl_tot = QtWidgets.QLabel("Evrak Adedi: 0  |  Bordro Toplamı: 0,00 ₺")
        self.lbl_tot.setStyleSheet(
            f"background: {light_bg}; border: 1px solid #CBD5E1; border-left: 4px solid {acc_col}; "
            f"padding: 6px 12px; font-weight: bold; color: {hdr_bg};"
        )
        sat_bar.addWidget(self.lbl_tot)
        bv.addLayout(sat_bar)

        btns = QtWidgets.QHBoxLayout()
        btns.addStretch(1)
        btn_save = _erp_btn("Alt+S • Sakla" if is_mikro else "Kaydet [F2]", profil, accent=True)
        btn_cancel = _erp_btn("ESC • Çıkış" if is_mikro else "Vazgeç [Esc]", profil)
        btn_save.clicked.connect(self._on_save)
        btn_cancel.clicked.connect(self.reject)
        btns.addWidget(btn_save)
        btns.addWidget(btn_cancel)
        bv.addLayout(btns)
        root.addWidget(body, 1)
        if not is_mikro:
            from zirvepardus.ui.erp_forms.logo_tiger_forms import build_tiger_status_bar

            root.addWidget(build_tiger_status_bar("Çek / Senet Bordrosu  •  F2 Kaydet  •  ESC Vazgeç"))

        for seq in ("F2", "Alt+S"):
            QtWidgets.QShortcut(QtGui.QKeySequence(seq), self, self._on_save)
        self._append_row()

    def _append_row(self) -> None:
        r = self.tbl.rowCount()
        self.tbl.insertRow(r)
        vade_def = QtCore.QDate.currentDate().addDays(30).toString("yyyy-MM-dd")
        unvan_def = self.w_cari.txt_unvan.text().strip()
        defaults = ["MUSTERI_CEKI", f"CK-{r + 1:04d}", vade_def, "T. İş Bankası", unvan_def, "0.00"]
        self.tbl.blockSignals(True)
        for c_i, val in enumerate(defaults):
            it = QtWidgets.QTableWidgetItem(val)
            if c_i == 5:
                it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
            self.tbl.setItem(r, c_i, it)
        self.tbl.blockSignals(False)
        self._recalc()

    def _remove_row(self) -> None:
        r = self.tbl.currentRow()
        if r >= 0 and self.tbl.rowCount() > 1:
            self.tbl.removeRow(r)
            self._recalc()

    def _recalc(self) -> None:
        tot = 0.0
        cnt = 0
        for r in range(self.tbl.rowCount()):
            txt = (self.tbl.item(r, 5).text() if self.tbl.item(r, 5) else "0").strip().replace(",", ".")
            try:
                t = float(txt or 0.0)
            except ValueError:
                t = 0.0
            if t > 0:
                tot += t
                cnt += 1
        self.lbl_tot.setText(f"Evrak Adedi: {cnt}  |  Bordro Toplamı: {fmt_money(tot)} ₺")

    def _on_save(self) -> None:
        cid = self.w_cari.current_cari_id()
        if not cid:
            return
        kalemler: list[dict[str, Any]] = []
        for r in range(self.tbl.rowCount()):
            tip_raw = (self.tbl.item(r, 0).text() if self.tbl.item(r, 0) else "CEK").upper()
            evrak_tipi = "MUSTERI_SENEDI" if "SENET" in tip_raw or "SENED" in tip_raw else "MUSTERI_CEKI"
            tutar_txt = (self.tbl.item(r, 5).text() if self.tbl.item(r, 5) else "0").strip().replace(",", ".")
            try:
                tutar = float(tutar_txt or 0.0)
            except ValueError:
                tutar = 0.0
            if tutar <= 0:
                continue
            kalemler.append(
                {
                    "evrak_tipi": evrak_tipi,
                    "evrak_no": self.tbl.item(r, 1).text().strip() if self.tbl.item(r, 1) else "",
                    "vade_tarihi": self.tbl.item(r, 2).text().strip() if self.tbl.item(r, 2) else "",
                    "banka_adi": self.tbl.item(r, 3).text().strip() if self.tbl.item(r, 3) else "",
                    "kesideci": self.tbl.item(r, 4).text().strip() if self.tbl.item(r, 4) else "",
                    "tutar": tutar,
                }
            )
        try:
            self.saved_bordro_id = self.repo.save_cek_senet_bordrosu(
                firma_id=self.firma_id,
                bordro_no=self.txt_bordro_no.text().strip(),
                bordro_turu=self.cmb_tur.currentData(),
                tarih=self.dt_tarih.date().toString("yyyy-MM-dd"),
                cari_id=int(cid),
                aciklama=self.txt_ack.text().strip() or "Çek / Senet Bordrosu",
                kalemler=kalemler,
            )
            self.accept()
        except Exception as exc:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Bordro Hatası", str(exc))


class ErpCekSenetBrowser(QtWidgets.QWidget):
    """Logo Tiger 3 / Mikro Jump (074100) Çek ve Senet Bordroları Listesi."""

    veri_degisti = QtCore.pyqtSignal()

    def __init__(self, repo: Repository, firma_id: int, close_cb: Callable[[], None], profil: str = "LOGO_TIGER", parent: QtWidgets.QWidget | None = None) -> None:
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

        vbox = QtWidgets.QVBoxLayout(self)
        vbox.setContentsMargins(8, 8, 8, 8)
        vbox.setSpacing(6)

        self.txt_ara = QtWidgets.QLineEdit()
        self.txt_ara.setPlaceholderText("Bordro no, tür veya cari ara...")
        self.txt_ara.setMinimumWidth(220)
        self.txt_ara.textChanged.connect(self.refresh_all)
        vbox.addWidget(_erp_browser_banner(profil, "074100", "Çek ve Senet Bordroları", self.txt_ara))

        kpi_row, self._cek_kpi = _erp_kpi_strip(
            [
                ("giris_toplam", "GİRİŞ BORDROLARI", self._hdr_bg),
                ("cikis_toplam", "ÇIKIŞ / CİRO BORDROLARI", self._acc_col),
                ("net_portfoy", "NET PORTFÖY BAKİYESİ", "#0F766E"),
                ("evrak_adedi", "TOPLAM ÇEK / SENET ADEDİ", "#1D4ED8"),
            ]
        )
        vbox.addLayout(kpi_row)

        self.table = QtWidgets.QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(["Tarih", "Bordro No", "Bordro Türü", "Cari Ünvanı", "Evrak Adedi", "Toplam Tutar"])
        self.table.setStyleSheet(_erp_table_css(profil))
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        bhh = self.table.horizontalHeader()
        bhh.setSectionResizeMode(3, QtWidgets.QHeaderView.Stretch)
        self.table.setColumnWidth(0, 95)
        self.table.setColumnWidth(1, 130)
        self.table.setColumnWidth(2, 140)
        self.table.setColumnWidth(4, 125)
        self.table.setColumnWidth(5, 125)
        vbox.addWidget(self.table, 1)

        self.lbl_ozet = QtWidgets.QLabel("Çek / Senet portföy özeti yükleniyor...")
        self.lbl_ozet.setStyleSheet(
            f"background: {light_bg}; border: 1px solid #CBD5E1; border-left: 4px solid {acc_col}; "
            f"padding: 6px 12px; font-weight: bold; font-size: 11px; color: {hdr_bg};"
        )
        vbox.addWidget(self.lbl_ozet)

        act = QtWidgets.QHBoxLayout()
        btn_g = _erp_btn("F4 • Çek/Senet Giriş" if self.is_mikro else "Çek Giriş Bordrosu [Ins]", profil, accent=True)
        btn_c = _erp_btn("Çek Çıkış (Ciro)", profil)
        btn_d = _erp_btn("Bordroyu Sil", profil)
        btn_pdf = _erp_btn("PDF / Yazdır [Ctrl+P]", profil)
        btn_csv = _erp_btn("Excel / CSV [Ctrl+E]", profil)
        btn_r = _erp_btn("Yenile [F5]", profil)
        btn_x = _erp_btn("ESC • Çıkış" if self.is_mikro else "Kapat [Esc]", profil)
        btn_g.clicked.connect(lambda: self._open_bordro("GIRIS"))
        btn_c.clicked.connect(lambda: self._open_bordro("CIKIS_CARI"))
        btn_d.clicked.connect(self._delete_selected)
        btn_pdf.clicked.connect(lambda: self.export_pdf())
        btn_csv.clicked.connect(lambda: self.export_csv())
        btn_r.clicked.connect(self.refresh_all)
        btn_x.clicked.connect(self.close_cb)
        for b in (btn_g, btn_c, btn_d, btn_pdf, btn_csv, btn_r):
            act.addWidget(b)
        act.addStretch(1)
        act.addWidget(btn_x)
        vbox.addLayout(act)

        QtWidgets.QShortcut(QtGui.QKeySequence("F5"), self, self.refresh_all)
        QtWidgets.QShortcut(QtGui.QKeySequence("Ctrl+P"), self, self.export_pdf)
        QtWidgets.QShortcut(QtGui.QKeySequence("Ctrl+E"), self, self.export_csv)
        QtWidgets.QShortcut(QtGui.QKeySequence("Escape"), self, self.close_cb)
        self.refresh_all()

    def _open_bordro(self, tur: str) -> None:
        dlg = ErpCekSenetBordroDialog(self.repo, self.firma_id, profil=self.profil, default_tur=tur, parent=self)
        if dlg.exec_() == QtWidgets.QDialog.Accepted:
            self.refresh_all()
            self.veri_degisti.emit()

    def _delete_selected(self) -> None:
        r = self.table.currentRow()
        if r < 0 or not self.table.item(r, 0):
            return
        bid = self.table.item(r, 0).data(QtCore.Qt.UserRole)
        if bid:
            self.repo.delete_cek_senet_bordro(int(bid))
            self.refresh_all()
            self.veri_degisti.emit()

    def refresh_all(self) -> None:
        rows = self.repo.list_cek_senet_bordrolar(self.firma_id)
        q = self.txt_ara.text().strip().lower()
        if q:
            rows = [
                r
                for r in rows
                if q in str(r.get("bordro_no") or "").lower()
                or q in str(r.get("bordro_turu") or "").lower()
                or q in str(r.get("cari_unvan") or "").lower()
            ]

        bold_font = QtGui.QFont()
        bold_font.setBold(True)
        in_fg = QtGui.QColor("#0F766E")
        out_fg = QtGui.QColor("#B45309")

        self.table.setRowCount(len(rows))
        giris_tot = cikis_tot = 0.0
        evrak_say = 0
        for i, b in enumerate(rows):
            btur = str(b.get("bordro_turu") or "")
            tutar = float(b.get("toplam_tutar", 0.0))
            adet = int(b.get("belge_adedi", 0))
            evrak_say += adet
            if "GIRIS" in btur.upper():
                giris_tot += tutar
            else:
                cikis_tot += tutar

            vals = [
                b.get("tarih") or "",
                b.get("bordro_no") or "",
                btur,
                b.get("cari_unvan") or "",
                str(adet),
                fmt_money(tutar),
            ]
            for j, v in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(str(v))
                if j == 0:
                    it.setData(QtCore.Qt.UserRole, int(b["id"]))
                if j == 2:
                    it.setFont(bold_font)
                    it.setForeground(in_fg if "GIRIS" in btur.upper() else out_fg)
                if j >= 4:
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                self.table.setItem(i, j, it)

        net_portfoy = round(giris_tot - cikis_tot, 2)
        self._cek_kpi["giris_toplam"].setText(f"{fmt_money(giris_tot)} ₺")
        self._cek_kpi["cikis_toplam"].setText(f"{fmt_money(cikis_tot)} ₺")
        self._cek_kpi["net_portfoy"].setText(
            f"-{fmt_money(abs(net_portfoy))} ₺" if net_portfoy < -0.004 else f"{fmt_money(net_portfoy)} ₺"
        )
        self._cek_kpi["evrak_adedi"].setText(f"{evrak_say} Adet")
        self.lbl_ozet.setText(
            f"Bordro: {len(rows)}  |  Evrak: {evrak_say}  |  Giriş: {fmt_money(giris_tot)} ₺  |  "
            f"Çıkış / Ciro: {fmt_money(cikis_tot)} ₺  |  Net Portföy: {self._cek_kpi['net_portfoy'].text()}"
        )

    def export_pdf(self, file_path: str | None = None) -> str | None:
        from zirvepardus.ui.erp_forms.erp_ux_helpers import export_table_to_pdf

        firma = self.repo.get_firma(self.firma_id) or {}
        kpis = [
            ("Giriş Bordroları", self._cek_kpi["giris_toplam"].text()),
            ("Çıkış / Ciro", self._cek_kpi["cikis_toplam"].text()),
            ("Net Portföy", self._cek_kpi["net_portfoy"].text()),
            ("Evrak Adedi", self._cek_kpi["evrak_adedi"].text()),
        ]
        return export_table_to_pdf(
            self.table,
            "Çek ve Senet Bordro Listesi",
            default_name="cek_senet_bordrolari",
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

        return export_table_to_csv(self.table, default_name="cek_senet_bordrolari", parent=self, file_path=file_path)
