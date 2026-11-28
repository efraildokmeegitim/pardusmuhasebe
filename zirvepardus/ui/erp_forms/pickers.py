"""Logo Tiger 3 ve Mikro Jump / Fly için klavye odaklı akıllı Stok ve Cari Rehber Diyalogları.

Türkçe-duyarlı çok kelimeli arama (smart_match), canlı otomatik tamamlama (QCompleter),
anlık stok/bakiye/risk önizleme, tek eşleşmede otomatik çözümleme ve rehber içinden
[F3] Yeni Kart oluşturma özelliklerini destekler.
"""

from __future__ import annotations

from typing import Any

from PyQt5 import QtCore, QtGui, QtWidgets

from zirvepardus.db.repository import Repository, fmt_money

_TR_TRANS = str.maketrans("İIıŞşĞğÜüÖöÇç", "iiissgguuoocc")


def _norm_tr(text: Any) -> str:
    """Türkçe karakterleri ASCII'ye indirgeyip küçük harfe çevirir."""
    return str(text or "").translate(_TR_TRANS).lower().strip()


def smart_match(query: str, *fields: Any) -> bool:
    """Boşlukla ayrılmış tüm kelimelerin alanların birleşiminde Türkçe-duyarlı geçip geçmediğini kontrol eder."""
    q = _norm_tr(query)
    if not q:
        return True
    haystack = " ".join(_norm_tr(f) for f in fields if f is not None)
    return all(tok in haystack for tok in q.split())


def _theme_colors(profil: str) -> tuple[str, str, str, str]:
    """(header_bg, accent, sel_bg, light_bg) döndürür."""
    if profil == "MIKRO":
        return ("#263238", "#00838F", "#00838F", "#E0F2F1")
    return ("#1B365D", "#E65100", "#1B365D", "#EEF3FA")


class _BaseErpPickerDialog(QtWidgets.QDialog):
    """Ok tuşları + Enter + Çift Tıklama + F3 Yeni Kart + Canlı Önizleme destekli ortak ERP rehber penceresi."""

    def __init__(
        self,
        title: str,
        badge_text: str,
        placeholder: str,
        headers: list[str],
        profil: str = "LOGO_TIGER",
        initial_query: str = "",
        enable_add_new: bool = False,
        add_new_label: str = "+ Yeni Kart [F3]",
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.profil = profil
        self.setModal(True)
        self.resize(920, 560)
        self.setWindowTitle(title)
        hdr_bg, accent, sel_bg, light_bg = _theme_colors(profil)
        self._hdr_bg = hdr_bg
        self._accent = accent
        self._light_bg = light_bg

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Üst Başlık Bandı
        top_bar = QtWidgets.QFrame()
        top_bar.setStyleSheet(
            f"QFrame {{ background: {hdr_bg}; border-bottom: 3px solid {accent}; }} "
            "QLabel { background: transparent; border: none; color: #FFFFFF; }"
        )
        hl = QtWidgets.QHBoxLayout(top_bar)
        hl.setContentsMargins(14, 8, 14, 8)
        b_lbl = QtWidgets.QLabel(badge_text)
        b_lbl.setStyleSheet(
            f"background: {accent}; color: #FFFFFF; font-weight: bold; font-size: 10px; "
            "padding: 3px 8px; border-radius: 3px;"
        )
        t_lbl = QtWidgets.QLabel(title)
        t_lbl.setStyleSheet("font-weight: bold; font-size: 13px; color: #FFFFFF;")
        hint_txt = "↑↓ Gez  •  Enter / Çift Tık Seç  •  F3 Yeni  •  ESC Kapat" if enable_add_new else "↑↓ Gez  •  Enter / Çift Tık Seç  •  ESC Kapat"
        h_lbl = QtWidgets.QLabel(hint_txt)
        h_lbl.setStyleSheet("font-size: 10.5px; color: #CBD5E1; font-weight: bold;")
        hl.addWidget(b_lbl)
        hl.addWidget(t_lbl)
        hl.addStretch(1)
        hl.addWidget(h_lbl)
        root.addWidget(top_bar)

        body = QtWidgets.QWidget()
        body.setStyleSheet("background: #F0F4F8;")
        bv = QtWidgets.QVBoxLayout(body)
        bv.setContentsMargins(12, 10, 12, 10)
        bv.setSpacing(7)

        # Arama Satırı
        srch = QtWidgets.QHBoxLayout()
        lbl_s = QtWidgets.QLabel("Akıllı Ara:")
        lbl_s.setStyleSheet(f"font-weight: bold; color: {hdr_bg};")
        self.txt_ara = QtWidgets.QLineEdit(initial_query)
        self.txt_ara.setPlaceholderText(placeholder)
        self.txt_ara.setClearButtonEnabled(True)
        self.txt_ara.setStyleSheet(
            f"background: #FFFFFF; border: 2px solid {accent}; border-radius: 3px; "
            "padding: 6px 10px; font-size: 12px; color: #0F172A;"
        )
        srch.addWidget(lbl_s)
        srch.addWidget(self.txt_ara, 1)
        bv.addLayout(srch)

        # Hızlı Filtre Satırı (alt sınıflar doldurur)
        self.filter_layout = QtWidgets.QHBoxLayout()
        self.filter_layout.setContentsMargins(0, 0, 0, 0)
        self.filter_layout.setSpacing(6)
        bv.addLayout(self.filter_layout)

        # Veri Tablosu
        self.table = QtWidgets.QTableWidget(0, len(headers))
        self.table.setHorizontalHeaderLabels(headers)
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QtWidgets.QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.setStyleSheet(
            f"QTableWidget {{ background: #FFFFFF; alternate-background-color: {light_bg}; "
            f"border: 1px solid #CBD5E1; font-size: 11.5px; selection-background-color: {sel_bg}; selection-color: #FFFFFF; }}"
            f"QHeaderView::section {{ background: {hdr_bg}; color: #FFFFFF; font-weight: bold; padding: 6px; border: 1px solid #334155; font-size: 11px; }}"
        )
        bv.addWidget(self.table, 1)

        # Canlı Seçim Önizleme Şeridi
        self.lbl_preview = QtWidgets.QLabel("Kayıt önizlemesi bekleniyor...")
        self.lbl_preview.setWordWrap(True)
        self.lbl_preview.setStyleSheet(
            f"background: #FFFFFF; border: 1px solid #CBD5E1; border-left: 4px solid {accent}; "
            f"padding: 6px 10px; font-size: 11px; color: {hdr_bg}; font-weight: bold;"
        )
        bv.addWidget(self.lbl_preview)

        # Alt Buton Barı
        btns = QtWidgets.QHBoxLayout()
        self.lbl_count = QtWidgets.QLabel("0 kayıt listelendi")
        self.lbl_count.setStyleSheet(f"font-size: 11px; font-weight: bold; color: {hdr_bg};")
        btns.addWidget(self.lbl_count)
        btns.addStretch(1)

        self.btn_new_card: QtWidgets.QPushButton | None = None
        if enable_add_new:
            self.btn_new_card = QtWidgets.QPushButton(add_new_label)
            self.btn_new_card.setAutoDefault(False)
            self.btn_new_card.setCursor(QtCore.Qt.PointingHandCursor)
            self.btn_new_card.setStyleSheet(
                f"QPushButton {{ background: #FFFFFF; color: {hdr_bg}; border: 1px solid {hdr_bg}; "
                "font-weight: bold; padding: 7px 14px; border-radius: 3px; font-size: 11px; }"
                f"QPushButton:hover {{ background: {light_bg}; }}"
            )
            self.btn_new_card.clicked.connect(self._on_create_new)
            btns.addWidget(self.btn_new_card)
            QtWidgets.QShortcut(QtGui.QKeySequence("F3"), self, self._on_create_new)

        self.btn_ok = QtWidgets.QPushButton("Seç ve Aktar [Enter]")
        self.btn_ok.setDefault(True)
        self.btn_ok.setAutoDefault(True)
        self.btn_ok.setCursor(QtCore.Qt.PointingHandCursor)
        self.btn_ok.setStyleSheet(
            f"QPushButton {{ background: {accent}; color: #FFFFFF; font-weight: bold; "
            "padding: 7px 20px; border-radius: 3px; font-size: 11.5px; }"
        )
        self.btn_cancel = QtWidgets.QPushButton("Vazgeç [ESC]")
        self.btn_cancel.setAutoDefault(False)
        self.btn_cancel.setStyleSheet(
            "QPushButton { background: #FFFFFF; color: #334155; border: 1px solid #94A3B8; "
            "font-weight: bold; padding: 7px 16px; border-radius: 3px; }"
        )
        self.btn_ok.clicked.connect(self._accept_current)
        self.btn_cancel.clicked.connect(self.reject)
        btns.addWidget(self.btn_ok)
        btns.addWidget(self.btn_cancel)
        bv.addLayout(btns)
        root.addWidget(body, 1)

        self.txt_ara.textChanged.connect(self.refresh_rows)
        self.table.doubleClicked.connect(self._on_dbl_click)
        self.table.itemSelectionChanged.connect(self._update_preview)
        self.txt_ara.installEventFilter(self)
        self.table.installEventFilter(self)
        self.txt_ara.setFocus()
        self.txt_ara.selectAll()

    def eventFilter(self, obj: QtCore.QObject, event: QtCore.QEvent) -> bool:
        if event.type() == QtCore.QEvent.KeyPress and obj in (self.txt_ara, self.table):
            key = event.key()  # type: ignore[attr-defined]
            if key in (QtCore.Qt.Key_Return, QtCore.Qt.Key_Enter):
                self._accept_current()
                return True
            if obj is self.txt_ara and key in (
                QtCore.Qt.Key_Down,
                QtCore.Qt.Key_Up,
                QtCore.Qt.Key_PageDown,
                QtCore.Qt.Key_PageUp,
            ):
                rc = self.table.rowCount()
                if rc > 0:
                    cur = self.table.currentRow()
                    if cur < 0:
                        nxt = 0
                    elif key == QtCore.Qt.Key_Down:
                        nxt = min(rc - 1, cur + 1)
                    elif key == QtCore.Qt.Key_Up:
                        nxt = max(0, cur - 1)
                    elif key == QtCore.Qt.Key_PageDown:
                        nxt = min(rc - 1, cur + 10)
                    else:
                        nxt = max(0, cur - 10)
                    self.table.selectRow(nxt)
                    it = self.table.item(nxt, 0)
                    if it:
                        self.table.scrollToItem(it)
                return True
        return super().eventFilter(obj, event)

    def _on_dbl_click(self, idx: QtCore.QModelIndex) -> None:
        if idx.isValid():
            self.table.selectRow(idx.row())
        self._accept_current()

    def _update_preview(self) -> None:
        pass

    def _on_create_new(self) -> None:
        pass

    def refresh_rows(self) -> None:  # pragma: no cover - alt sınıfta doldurulur
        raise NotImplementedError

    def _accept_current(self) -> None:  # pragma: no cover
        raise NotImplementedError


class ErpStokPickerDialog(_BaseErpPickerDialog):
    """Akıllı Stok / Malzeme Kartı Rehberi [F1 / F10]."""

    def __init__(
        self,
        repo: Repository,
        firma_id: int,
        profil: str = "LOGO_TIGER",
        initial_query: str = "",
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        self.repo = repo
        self.firma_id = firma_id
        self.secilen_stok: dict[str, Any] | None = None
        super().__init__(
            title="Malzeme / Stok Kartı Seçim Rehberi",
            badge_text="MİKRO 011100" if profil == "MIKRO" else "LOGO TIGER 3",
            placeholder="Stok Kodu, Barkod, Depo veya Ürün Adı ile çok kelimeli ara...",
            headers=["Kodu", "Barkod", "Malzeme / Stok Adı", "Birim", "Alış Fiyatı", "Satış Fiyatı", "KDV %", "Mevcut"],
            profil=profil,
            initial_query=initial_query,
            enable_add_new=True,
            add_new_label="+ Yeni Malzeme [F3]",
            parent=parent,
        )
        self.cmb_durum = QtWidgets.QComboBox()
        for lbl, val in [("Tüm Stoklar", ""), ("Stokta Var (>0)", "STOKTA"), ("Kritik / Biten", "KRITIK")]:
            self.cmb_durum.addItem(lbl, val)
        self.cmb_durum.currentIndexChanged.connect(self.refresh_rows)

        self.cmb_sira = QtWidgets.QComboBox()
        for lbl, val in [("Koda Göre", "KOD"), ("Ada Göre", "AD"), ("Mevcut Miktara Göre", "MIKTAR"), ("Satış Fiyatına Göre", "FIYAT")]:
            self.cmb_sira.addItem(lbl, val)
        self.cmb_sira.currentIndexChanged.connect(self.refresh_rows)

        self.filter_layout.addWidget(QtWidgets.QLabel("Stok Durumu:"))
        self.filter_layout.addWidget(self.cmb_durum)
        self.filter_layout.addWidget(QtWidgets.QLabel("Sırala:"))
        self.filter_layout.addWidget(self.cmb_sira)
        self.filter_layout.addStretch(1)

        self.table.horizontalHeader().setSectionResizeMode(2, QtWidgets.QHeaderView.Stretch)
        self.refresh_rows()

    def refresh_rows(self) -> None:
        q = self.txt_ara.text().strip()
        durum = str(self.cmb_durum.currentData() or "") if hasattr(self, "cmb_durum") else ""
        sira = str(self.cmb_sira.currentData() or "KOD") if hasattr(self, "cmb_sira") else "KOD"

        all_rows = self.repo.list_stoklar(self.firma_id)
        rows = [
            s
            for s in all_rows
            if smart_match(q, s.get("kod"), s.get("barkod"), s.get("ad"), s.get("birim"), s.get("depo"))
        ]
        if durum == "STOKTA":
            rows = [s for s in rows if float(s.get("mevcut_miktar") or 0.0) > 0.004]
        elif durum == "KRITIK":
            rows = [
                s
                for s in rows
                if float(s.get("mevcut_miktar") or 0.0) <= 0.004
                or (float(s.get("kritik_miktar") or 0.0) > 0 and float(s.get("mevcut_miktar") or 0.0) <= float(s.get("kritik_miktar") or 0.0))
            ]

        if sira == "AD":
            rows.sort(key=lambda s: _norm_tr(s.get("ad")))
        elif sira == "MIKTAR":
            rows.sort(key=lambda s: float(s.get("mevcut_miktar") or 0.0), reverse=True)
        elif sira == "FIYAT":
            rows.sort(key=lambda s: float(s.get("satis_fiyati") or 0.0), reverse=True)
        else:
            rows.sort(key=lambda s: str(s.get("kod") or ""))

        kritik_fg = QtGui.QColor("#B91C1C")
        bold_font = QtGui.QFont("DejaVu Sans", 10, QtGui.QFont.Bold)
        self.table.setRowCount(len(rows))
        for i, s in enumerate(rows):
            mevcut = float(s.get("mevcut_miktar") or 0.0)
            krit = float(s.get("kritik_miktar") or 0.0)
            is_krit = mevcut <= 0.004 or (krit > 0 and mevcut <= krit)
            vals = [
                s["kod"],
                s.get("barkod") or "",
                s["ad"],
                s.get("birim") or "Adet",
                fmt_money(s.get("alis_fiyati", 0.0)),
                fmt_money(s.get("satis_fiyati", 0.0)),
                f"%{int(float(s.get('kdv_orani', 20.0)))}",
                f"{mevcut:,.2f}".replace(".", ","),
            ]
            for j, v in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(str(v))
                if j == 0:
                    it.setData(QtCore.Qt.UserRole, s)
                    it.setFont(bold_font)
                if j >= 4:
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                if is_krit and j in (0, 2, 7):
                    it.setForeground(kritik_fg)
                    it.setFont(bold_font)
                self.table.setItem(i, j, it)
        self.lbl_count.setText(f"{len(rows)} malzeme listelendi")
        if rows:
            self.table.selectRow(0)
        self._update_preview()

    def _update_preview(self) -> None:
        r = self.table.currentRow()
        if r < 0 or not self.table.item(r, 0):
            self.lbl_preview.setText("Seçili Malzeme: Listede kayıt seçiniz.")
            return
        s = self.table.item(r, 0).data(QtCore.Qt.UserRole)
        if not isinstance(s, dict):
            return
        alis = float(s.get("alis_fiyati") or 0.0)
        satis = float(s.get("satis_fiyati") or 0.0)
        kdv = float(s.get("kdv_orani") or 20.0)
        kdv_dahil = round(satis * (1.0 + kdv / 100.0), 2)
        marj = ((satis - alis) / alis * 100.0) if alis > 0 else 0.0
        mevcut = float(s.get("mevcut_miktar") or 0.0)
        krit = float(s.get("kritik_miktar") or 0.0)
        durum_txt = "KRİTİK / BİTEN" if (mevcut <= 0.004 or (krit > 0 and mevcut <= krit)) else "Yeterli"
        self.lbl_preview.setText(
            f"[{s.get('kod')}] {s.get('ad')}  |  Barkod: {s.get('barkod') or '-'}  |  Depo: {s.get('depo') or 'Merkez'}  |  "
            f"KDV Dahil Satış: {fmt_money(kdv_dahil)} ₺  |  Marj: %{marj:,.1f}".replace(".", ",")
            + f"  |  Stok: {fmt_money(mevcut)} ({durum_txt})"
        )

    def _on_create_new(self) -> None:
        if self.profil == "MIKRO":
            from zirvepardus.ui.erp_forms.mikro_forms import MikroStokKartForm

            dlg = MikroStokKartForm(self.repo, self.firma_id, mode="NEW", parent=self)
        else:
            from zirvepardus.ui.erp_forms.logo_tiger_forms import LogoMalzemeKartForm

            dlg = LogoMalzemeKartForm(self.repo, self.firma_id, mode="NEW", parent=self)
        if dlg.exec_() == QtWidgets.QDialog.Accepted:
            self.refresh_rows()
            sid = getattr(dlg, "saved_stok_id", None)
            if sid:
                for i in range(self.table.rowCount()):
                    it = self.table.item(i, 0)
                    st = it.data(QtCore.Qt.UserRole) if it else None
                    if isinstance(st, dict) and int(st.get("id") or 0) == int(sid):
                        self.table.selectRow(i)
                        break

    def _accept_current(self) -> None:
        r = self.table.currentRow()
        if r < 0 or not self.table.item(r, 0):
            return
        self.secilen_stok = self.table.item(r, 0).data(QtCore.Qt.UserRole)
        self.accept()


class ErpCariPickerDialog(_BaseErpPickerDialog):
    """Akıllı Cari Hesap Kartı Rehberi [F10]."""

    def __init__(
        self,
        repo: Repository,
        firma_id: int,
        profil: str = "LOGO_TIGER",
        initial_query: str = "",
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        self.repo = repo
        self.firma_id = firma_id
        self.secilen_cari: dict[str, Any] | None = None
        super().__init__(
            title="Cari Hesap Seçim Rehberi",
            badge_text="MİKRO 041110" if profil == "MIKRO" else "LOGO TIGER 3",
            placeholder="Cari Kodu, Ünvan, VKN/TCKN veya Telefon ile çok kelimeli ara...",
            headers=["Cari Kodu", "Cari Ünvanı", "Tür", "VKN / TCKN", "Güncel Bakiye"],
            profil=profil,
            initial_query=initial_query,
            enable_add_new=True,
            add_new_label="+ Yeni Cari [F3]",
            parent=parent,
        )
        self.cmb_tip = QtWidgets.QComboBox()
        for lbl, val in [
            ("Tüm Cariler", ""),
            ("Alıcı (Müşteri)", "ALICI"),
            ("Satıcı (Tedarikçi)", "SATICI"),
            ("Alıcı + Satıcı", "ALICI_SATICI"),
            ("Borçlu (B)", "BORCLU"),
            ("Alacaklı (A)", "ALACAKLI"),
        ]:
            self.cmb_tip.addItem(lbl, val)
        self.cmb_tip.currentIndexChanged.connect(self.refresh_rows)
        self.filter_layout.addWidget(QtWidgets.QLabel("Cari Filtresi:"))
        self.filter_layout.addWidget(self.cmb_tip)
        self.filter_layout.addStretch(1)

        self.table.horizontalHeader().setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
        self.refresh_rows()

    def refresh_rows(self) -> None:
        q = self.txt_ara.text().strip()
        tip_f = str(self.cmb_tip.currentData() or "") if hasattr(self, "cmb_tip") else ""
        all_rows = self.repo.list_cariler(self.firma_id)
        rows = [
            c
            for c in all_rows
            if smart_match(
                q,
                c.get("kod"),
                c.get("unvan"),
                c.get("vergi_no"),
                c.get("vergi_dairesi"),
                c.get("telefon"),
                c.get("cari_tipi"),
            )
        ]
        if tip_f in ("ALICI", "SATICI", "ALICI_SATICI"):
            rows = [c for c in rows if str(c.get("cari_tipi") or "").upper() == tip_f]
        elif tip_f == "BORCLU":
            rows = [c for c in rows if c.get("bakiye_yonu") == "(B)" and float(c.get("bakiye") or 0.0) > 0.004]
        elif tip_f == "ALACAKLI":
            rows = [c for c in rows if c.get("bakiye_yonu") == "(A)" and float(c.get("bakiye") or 0.0) > 0.004]

        self.table.setRowCount(len(rows))
        for i, c in enumerate(rows):
            vals = [
                c["kod"],
                c["unvan"],
                c["cari_tipi"],
                c.get("vergi_no") or "",
                f"{fmt_money(c.get('bakiye', 0.0))} {c.get('bakiye_yonu', '')}",
            ]
            for j, v in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(str(v))
                if j == 0:
                    it.setData(QtCore.Qt.UserRole, c)
                    it.setFont(QtGui.QFont("DejaVu Sans", 10, QtGui.QFont.Bold))
                if j == 4:
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                self.table.setItem(i, j, it)
        self.lbl_count.setText(f"{len(rows)} cari listelendi")
        if rows:
            self.table.selectRow(0)
        self._update_preview()

    def _update_preview(self) -> None:
        r = self.table.currentRow()
        if r < 0 or not self.table.item(r, 0):
            self.lbl_preview.setText("Seçili Cari: Listede kayıt seçiniz.")
            return
        c = self.table.item(r, 0).data(QtCore.Qt.UserRole)
        if not isinstance(c, dict):
            return
        bak = float(c.get("bakiye") or 0.0)
        yon = c.get("bakiye_yonu") or ""
        risk = float(c.get("risk_limiti") or 0.0)
        risk_uyari = "  |  ⚠ RİSK LİMİTİ AŞILDI!" if (risk > 0 and yon == "(B)" and bak > risk) else ""
        self.lbl_preview.setText(
            f"[{c.get('kod')}] {c.get('unvan')}  |  VD/VKN: {c.get('vergi_dairesi') or '-'}/{c.get('vergi_no') or '-'}  |  "
            f"Tel: {c.get('telefon') or '-'}  |  Risk: {fmt_money(risk)} ₺  |  Bakiye: {fmt_money(bak)} ₺ {yon}{risk_uyari}"
        )

    def _on_create_new(self) -> None:
        if self.profil == "MIKRO":
            from zirvepardus.ui.erp_forms.mikro_forms import MikroCariKartForm

            dlg = MikroCariKartForm(self.repo, self.firma_id, mode="NEW", parent=self)
        else:
            from zirvepardus.ui.erp_forms.logo_tiger_forms import LogoCariKartForm

            dlg = LogoCariKartForm(self.repo, self.firma_id, mode="NEW", parent=self)
        if dlg.exec_() == QtWidgets.QDialog.Accepted:
            self.refresh_rows()
            cid = getattr(dlg, "saved_cari_id", None)
            if cid:
                for i in range(self.table.rowCount()):
                    it = self.table.item(i, 0)
                    cr = it.data(QtCore.Qt.UserRole) if it else None
                    if isinstance(cr, dict) and int(cr.get("id") or 0) == int(cid):
                        self.table.selectRow(i)
                        break

    def _accept_current(self) -> None:
        r = self.table.currentRow()
        if r < 0 or not self.table.item(r, 0):
            return
        self.secilen_cari = self.table.item(r, 0).data(QtCore.Qt.UserRole)
        self.accept()


class ErpCariKodWidget(QtWidgets.QWidget):
    """QCompleter + Akıllı Tek-Eşleşme + Canlı Bakiye Rozetli ERP Cari Kodu + [F10] Rehber bileşeni."""

    cari_degisti = QtCore.pyqtSignal(object)

    def __init__(
        self,
        repo: Repository,
        firma_id: int,
        profil: str = "LOGO_TIGER",
        allow_empty: bool = True,
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.profil = profil
        self.allow_empty = allow_empty
        self.secilen_cari: dict[str, Any] | None = None
        self._completer_map: dict[str, dict[str, Any]] = {}

        hl = QtWidgets.QHBoxLayout(self)
        hl.setContentsMargins(0, 0, 0, 0)
        hl.setSpacing(4)

        self.txt_kod = QtWidgets.QLineEdit()
        self.txt_kod.setFixedWidth(120)
        self.txt_kod.setPlaceholderText("Cari Kodu / Ad [F10]")
        self.txt_kod.returnPressed.connect(self._resolve_by_code)
        self.txt_kod.installEventFilter(self)

        self._completer = QtWidgets.QCompleter([], self)
        self._completer.setCaseSensitivity(QtCore.Qt.CaseInsensitive)
        self._completer.setFilterMode(QtCore.Qt.MatchContains)
        self._completer.activated[str].connect(self._on_completer_picked)
        self.txt_kod.setCompleter(self._completer)

        self.btn_pick = QtWidgets.QPushButton("F10")
        self.btn_pick.setFixedWidth(38)
        self.btn_pick.setStyleSheet("padding: 3px 4px; font-weight: bold;")
        self.btn_pick.setToolTip("Cari Rehberi [F10] • Yeni Cari [F3]")
        self.btn_pick.clicked.connect(lambda: self.open_picker())

        self.txt_unvan = QtWidgets.QLineEdit()
        self.txt_unvan.setReadOnly(True)
        self.txt_unvan.setPlaceholderText("Carisiz / Seçim Yok" if allow_empty else "Cari Hesap Ünvanı...")

        self.lbl_bakiye = QtWidgets.QLabel("")
        self.lbl_bakiye.setVisible(False)
        self.lbl_bakiye.setStyleSheet(
            "background: #EEF3FA; border: 1px solid #9FB6D4; border-radius: 3px; "
            "padding: 2px 6px; font-size: 10.5px; font-weight: bold; color: #1B365D;"
        )

        hl.addWidget(self.txt_kod)
        hl.addWidget(self.btn_pick)
        hl.addWidget(self.txt_unvan, 1)
        hl.addWidget(self.lbl_bakiye)

        if allow_empty:
            btn_clr = QtWidgets.QPushButton("×")
            btn_clr.setFixedWidth(24)
            btn_clr.setToolTip("Cari seçimini temizle")
            btn_clr.setStyleSheet("padding: 2px 4px; font-weight: bold;")
            btn_clr.clicked.connect(self.clear)
            hl.addWidget(btn_clr)

        self.refresh_completer()

    def refresh_completer(self) -> None:
        items: list[str] = []
        self._completer_map.clear()
        for c in self.repo.list_cariler(self.firma_id):
            label = f"{c['kod']} — {c['unvan']}"
            items.append(label)
            self._completer_map[label] = c
        self._completer.setModel(QtCore.QStringListModel(items, self._completer))

    def _on_completer_picked(self, text: str) -> None:
        cari = self._completer_map.get(text)
        if cari:
            QtCore.QTimer.singleShot(0, lambda c=cari: self.apply_cari(c))

    def eventFilter(self, obj: QtCore.QObject, event: QtCore.QEvent) -> bool:
        if obj is self.txt_kod and event.type() == QtCore.QEvent.KeyPress:
            k = event.key()  # type: ignore[attr-defined]
            if k in (QtCore.Qt.Key_F1, QtCore.Qt.Key_F10):
                self.open_picker()
                return True
            if k == QtCore.Qt.Key_F3:
                self._quick_create_cari()
                return True
        return super().eventFilter(obj, event)

    def _quick_create_cari(self) -> None:
        if self.profil == "MIKRO":
            from zirvepardus.ui.erp_forms.mikro_forms import MikroCariKartForm

            dlg = MikroCariKartForm(self.repo, self.firma_id, mode="NEW", parent=self)
        else:
            from zirvepardus.ui.erp_forms.logo_tiger_forms import LogoCariKartForm

            dlg = LogoCariKartForm(self.repo, self.firma_id, mode="NEW", parent=self)
        if dlg.exec_() == QtWidgets.QDialog.Accepted:
            self.refresh_completer()
            cid = getattr(dlg, "saved_cari_id", None)
            if cid:
                for c in self.repo.list_cariler(self.firma_id):
                    if int(c["id"]) == int(cid):
                        self.apply_cari(c)
                        break

    def apply_cari(self, cari: dict[str, Any] | None) -> None:
        self.secilen_cari = cari
        if cari:
            self.txt_kod.blockSignals(True)
            self.txt_kod.setText(str(cari.get("kod") or ""))
            self.txt_kod.blockSignals(False)
            self.txt_unvan.setText(str(cari.get("unvan") or ""))
            self.txt_unvan.setCursorPosition(0)
            bak = float(cari.get("bakiye") or 0.0)
            yon = cari.get("bakiye_yonu") or ""
            risk = float(cari.get("risk_limiti") or 0.0)
            asildi = risk > 0 and yon == "(B)" and bak > risk
            self.lbl_bakiye.setText(f"Bakiye: {fmt_money(bak)} ₺ {yon}".strip())
            if asildi:
                self.lbl_bakiye.setStyleSheet(
                    "background: #FEF2F2; border: 1px solid #FCA5A5; border-radius: 3px; "
                    "padding: 2px 6px; font-size: 10.5px; font-weight: bold; color: #B91C1C;"
                )
                self.lbl_bakiye.setToolTip(f"Risk Limiti ({fmt_money(risk)} ₺) aşıldı!")
            else:
                self.lbl_bakiye.setStyleSheet(
                    "background: #EEF3FA; border: 1px solid #9FB6D4; border-radius: 3px; "
                    "padding: 2px 6px; font-size: 10.5px; font-weight: bold; color: #1B365D;"
                )
                self.lbl_bakiye.setToolTip("")
            self.lbl_bakiye.setVisible(True)
        else:
            self.txt_kod.clear()
            self.txt_unvan.clear()
            self.lbl_bakiye.clear()
            self.lbl_bakiye.setVisible(False)
        self.cari_degisti.emit(cari)

    def clear(self) -> None:
        self.apply_cari(None)

    def current_cari_id(self) -> int | None:
        return int(self.secilen_cari["id"]) if self.secilen_cari else None

    def _resolve_by_code(self) -> None:
        q = self.txt_kod.text().strip()
        if not q:
            if self.allow_empty:
                self.clear()
            else:
                self.open_picker()
            return
        cariler = self.repo.list_cariler(self.firma_id)
        exact = next((c for c in cariler if str(c["kod"]).upper() == q.upper()), None)
        if exact:
            self.apply_cari(exact)
            return
        fuzzy = [
            c
            for c in cariler
            if smart_match(q, c.get("kod"), c.get("unvan"), c.get("vergi_no"))
        ]
        if len(fuzzy) == 1:
            self.apply_cari(fuzzy[0])
        else:
            self.open_picker(q)

    def open_picker(self, initial_query: str = "") -> None:
        q = initial_query or self.txt_kod.text().strip()
        dlg = ErpCariPickerDialog(self.repo, self.firma_id, profil=self.profil, initial_query=q, parent=self)
        if dlg.exec_() == QtWidgets.QDialog.Accepted and dlg.secilen_cari:
            self.apply_cari(dlg.secilen_cari)


class ErpStokKodWidget(QtWidgets.QWidget):
    """QCompleter + Akıllı Tek-Eşleşme + Canlı Stok/Fiyat Rozetli ERP Stok Kodu + [F10] Rehber bileşeni."""

    stok_degisti = QtCore.pyqtSignal(object)

    def __init__(
        self,
        repo: Repository,
        firma_id: int,
        profil: str = "LOGO_TIGER",
        allow_empty: bool = True,
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.profil = profil
        self.allow_empty = allow_empty
        self.secilen_stok: dict[str, Any] | None = None
        self._completer_map: dict[str, dict[str, Any]] = {}

        hl = QtWidgets.QHBoxLayout(self)
        hl.setContentsMargins(0, 0, 0, 0)
        hl.setSpacing(4)

        self.txt_kod = QtWidgets.QLineEdit()
        self.txt_kod.setFixedWidth(120)
        self.txt_kod.setPlaceholderText("Stok Kodu / Ad [F10]")
        self.txt_kod.returnPressed.connect(self._resolve_by_code)
        self.txt_kod.installEventFilter(self)

        self._completer = QtWidgets.QCompleter([], self)
        self._completer.setCaseSensitivity(QtCore.Qt.CaseInsensitive)
        self._completer.setFilterMode(QtCore.Qt.MatchContains)
        self._completer.activated[str].connect(self._on_completer_picked)
        self.txt_kod.setCompleter(self._completer)

        self.btn_pick = QtWidgets.QPushButton("F10")
        self.btn_pick.setFixedWidth(38)
        self.btn_pick.setStyleSheet("padding: 3px 4px; font-weight: bold;")
        self.btn_pick.setToolTip("Stok Rehberi [F10] • Yeni Stok [F3]")
        self.btn_pick.clicked.connect(lambda: self.open_picker())

        self.txt_ad = QtWidgets.QLineEdit()
        self.txt_ad.setReadOnly(True)
        self.txt_ad.setPlaceholderText("Stok Seçimi Yok" if allow_empty else "Stok / Malzeme Adı...")

        self.lbl_stok_bilgi = QtWidgets.QLabel("")
        self.lbl_stok_bilgi.setVisible(False)
        self.lbl_stok_bilgi.setStyleSheet(
            "background: #ECFDF5; border: 1px solid #6EE7B7; border-radius: 3px; "
            "padding: 2px 6px; font-size: 10.5px; font-weight: bold; color: #065F46;"
        )

        hl.addWidget(self.txt_kod)
        hl.addWidget(self.btn_pick)
        hl.addWidget(self.txt_ad, 1)
        hl.addWidget(self.lbl_stok_bilgi)

        if allow_empty:
            btn_clr = QtWidgets.QPushButton("×")
            btn_clr.setFixedWidth(24)
            btn_clr.setToolTip("Stok seçimini temizle")
            btn_clr.setStyleSheet("padding: 2px 4px; font-weight: bold;")
            btn_clr.clicked.connect(self.clear)
            hl.addWidget(btn_clr)

        self.refresh_completer()

    def refresh_completer(self) -> None:
        items: list[str] = []
        self._completer_map.clear()
        for s in self.repo.list_stoklar(self.firma_id):
            label = f"{s['kod']} — {s['ad']}"
            items.append(label)
            self._completer_map[label] = s
        self._completer.setModel(QtCore.QStringListModel(items, self._completer))

    def _on_completer_picked(self, text: str) -> None:
        st = self._completer_map.get(text)
        if st:
            QtCore.QTimer.singleShot(0, lambda x=st: self.apply_stok(x))

    def eventFilter(self, obj: QtCore.QObject, event: QtCore.QEvent) -> bool:
        if obj is self.txt_kod and event.type() == QtCore.QEvent.KeyPress:
            k = event.key()  # type: ignore[attr-defined]
            if k in (QtCore.Qt.Key_F1, QtCore.Qt.Key_F10):
                self.open_picker()
                return True
        return super().eventFilter(obj, event)

    def apply_stok(self, stok: dict[str, Any] | None) -> None:
        self.secilen_stok = stok
        if stok:
            self.txt_kod.blockSignals(True)
            self.txt_kod.setText(str(stok.get("kod") or ""))
            self.txt_kod.blockSignals(False)
            self.txt_ad.setText(str(stok.get("ad") or ""))
            self.txt_ad.setCursorPosition(0)
            mevcut = float(stok.get("mevcut_miktar") or 0.0)
            satis = float(stok.get("satis_fiyati") or 0.0)
            self.lbl_stok_bilgi.setText(f"Stok: {fmt_money(mevcut)} | {fmt_money(satis)} ₺")
            self.lbl_stok_bilgi.setVisible(True)
        else:
            self.txt_kod.clear()
            self.txt_ad.clear()
            self.lbl_stok_bilgi.clear()
            self.lbl_stok_bilgi.setVisible(False)
        self.stok_degisti.emit(stok)

    def clear(self) -> None:
        self.apply_stok(None)

    def current_stok_id(self) -> int | None:
        return int(self.secilen_stok["id"]) if self.secilen_stok else None

    def _resolve_by_code(self) -> None:
        q = self.txt_kod.text().strip()
        if not q:
            if self.allow_empty:
                self.clear()
            else:
                self.open_picker()
            return
        stoklar = self.repo.list_stoklar(self.firma_id)
        exact = next(
            (s for s in stoklar if str(s["kod"]).upper() == q.upper() or str(s.get("barkod") or "").upper() == q.upper()),
            None,
        )
        if exact:
            self.apply_stok(exact)
            return
        fuzzy = [
            s
            for s in stoklar
            if smart_match(q, s.get("kod"), s.get("barkod"), s.get("ad"))
        ]
        if len(fuzzy) == 1:
            self.apply_stok(fuzzy[0])
        else:
            self.open_picker(q)

    def open_picker(self, initial_query: str = "") -> None:
        q = initial_query or self.txt_kod.text().strip()
        dlg = ErpStokPickerDialog(self.repo, self.firma_id, profil=self.profil, initial_query=q, parent=self)
        if dlg.exec_() == QtWidgets.QDialog.Accepted and dlg.secilen_stok:
            self.apply_stok(dlg.secilen_stok)
