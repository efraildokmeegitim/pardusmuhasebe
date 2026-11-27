"""Logo Tiger 3 Enterprise ve Mikro Jump/Fly v17 için yerel İşletme Defteri (084000)
ve Sabit Kıymet / Demirbaş Yönetimi (087000) modülleri.
"""

from __future__ import annotations

from typing import Callable

from PyQt5 import QtCore, QtGui, QtWidgets

from zirvepardus.db.repository import Repository, fmt_money
from zirvepardus.ui.erp_forms.irsaliye_cek_modules import (
    _erp_browser_banner,
    _erp_btn,
    _erp_header,
    _erp_table_css,
)
from zirvepardus.ui.erp_forms.pickers import ErpCariKodWidget, _theme_colors


class ErpIsletmeKayitDialog(QtWidgets.QDialog):
    """İşletme Defteri Gider / Gelir kayıt diyalogu."""

    def __init__(
        self,
        repo: Repository,
        firma_id: int,
        sayfa_turu: str = "GIDER",
        profil: str = "LOGO_TIGER",
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.sayfa_turu = sayfa_turu.upper()
        self.profil = profil
        self.saved_kayit_id: int | None = None

        is_mikro = profil == "MIKRO"
        yon_lbl = "Gider" if self.sayfa_turu == "GIDER" else "Gelir"
        title = (
            f"084000 - İşletme Defteri Kaydı ({yon_lbl})"
            if is_mikro
            else f"İŞLETME DEFTERİ KAYDI ({yon_lbl.upper()})"
        )
        hint = "Alt+S Sakla  •  ESC Çıkış" if is_mikro else "F2 Kaydet  •  ESC Vazgeç"
        hdr_bg, acc_col, _, light_bg = _theme_colors(profil)

        self.setModal(True)
        self.setMinimumWidth(680)
        self.setWindowTitle(title)

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(_erp_header(profil, "084000", title, hint))

        body = QtWidgets.QWidget()
        body.setStyleSheet("background: #F4F6F9;")
        bv = QtWidgets.QVBoxLayout(body)
        bv.setContentsMargins(14, 12, 14, 12)
        bv.setSpacing(10)

        grp = QtWidgets.QGroupBox("Evrak ve Tutar Bilgileri")
        grp.setStyleSheet(
            f"QGroupBox {{ background: #FFFFFF; border: 1px solid #CBD5E1; border-radius: 4px; "
            f"margin-top: 8px; padding-top: 10px; font-weight: bold; color: {hdr_bg}; }}"
        )
        grid = QtWidgets.QGridLayout(grp)
        grid.setContentsMargins(12, 12, 12, 10)
        grid.setSpacing(8)

        today = QtCore.QDate.currentDate()
        self.dt_kayit = QtWidgets.QDateEdit(today)
        self.dt_kayit.setCalendarPopup(True)
        self.dt_kayit.setDisplayFormat("dd.MM.yyyy")

        self.dt_belge = QtWidgets.QDateEdit(today)
        self.dt_belge.setCalendarPopup(True)
        self.dt_belge.setDisplayFormat("dd.MM.yyyy")

        self.txt_belge_no = QtWidgets.QLineEdit("ISL-001")
        self.txt_belge_no.setMinimumWidth(115)

        self.cmb_belge_turu = QtWidgets.QComboBox()
        for t in ("FATURA", "FIS", "MAKBUZ", "DIGER"):
            self.cmb_belge_turu.addItem(t, t)

        self.cmb_alt_tur = QtWidgets.QComboBox()
        if self.sayfa_turu == "GIDER":
            self.cmb_alt_tur.addItem("Mal Alışı (MAL_ALIS)", "MAL_ALIS")
            self.cmb_alt_tur.addItem("Genel İşletme Gideri (GENEL_GIDER)", "GENEL_GIDER")
        else:
            self.cmb_alt_tur.addItem("Mal Satışı (MAL_SATIS)", "MAL_SATIS")
            self.cmb_alt_tur.addItem("Hizmet / Diğer Gelir (HIZMET_GELIR)", "HIZMET_GELIR")

        self.w_cari = ErpCariKodWidget(self.repo, self.firma_id, profil=profil, allow_empty=True, parent=self)
        self.txt_ack = QtWidgets.QLineEdit()
        self.txt_ack.setPlaceholderText("İşletme defteri işlem açıklaması...")

        self.spn_matrah = QtWidgets.QDoubleSpinBox()
        self.spn_matrah.setRange(0.0, 999_999_999.99)
        self.spn_matrah.setDecimals(2)
        self.spn_matrah.setSuffix(" ₺")
        self.spn_matrah.valueChanged.connect(self._recalc)

        self.spn_kdv = QtWidgets.QDoubleSpinBox()
        self.spn_kdv.setRange(0.0, 100.0)
        self.spn_kdv.setDecimals(2)
        self.spn_kdv.setValue(20.0)
        self.spn_kdv.setSuffix(" %")
        self.spn_kdv.valueChanged.connect(self._recalc)

        grid.addWidget(QtWidgets.QLabel("Kayıt Tarihi:"), 0, 0)
        grid.addWidget(self.dt_kayit, 0, 1)
        grid.addWidget(QtWidgets.QLabel("Belge Tarihi:"), 0, 2)
        grid.addWidget(self.dt_belge, 0, 3)

        grid.addWidget(QtWidgets.QLabel("Belge No:"), 1, 0)
        grid.addWidget(self.txt_belge_no, 1, 1)
        grid.addWidget(QtWidgets.QLabel("Belge Türü:"), 1, 2)
        grid.addWidget(self.cmb_belge_turu, 1, 3)

        grid.addWidget(QtWidgets.QLabel("Alt Tür:"), 2, 0)
        grid.addWidget(self.cmb_alt_tur, 2, 1, 1, 3)

        grid.addWidget(QtWidgets.QLabel("Cari Hesap:"), 3, 0)
        grid.addWidget(self.w_cari, 3, 1, 1, 3)

        grid.addWidget(QtWidgets.QLabel("Açıklama:"), 4, 0)
        grid.addWidget(self.txt_ack, 4, 1, 1, 3)

        grid.addWidget(QtWidgets.QLabel("Matrah:"), 5, 0)
        grid.addWidget(self.spn_matrah, 5, 1)
        grid.addWidget(QtWidgets.QLabel("KDV Oranı:"), 5, 2)
        grid.addWidget(self.spn_kdv, 5, 3)
        bv.addWidget(grp)

        self.lbl_tot = QtWidgets.QLabel("KDV Tutarı: 0,00 ₺  |  Genel Toplam: 0,00 ₺")
        self.lbl_tot.setStyleSheet(
            f"background: {light_bg}; border: 1px solid #CBD5E1; border-left: 4px solid {acc_col}; "
            f"padding: 7px 12px; font-weight: bold; color: {hdr_bg};"
        )
        bv.addWidget(self.lbl_tot)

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

        for seq in ("F2", "Alt+S"):
            QtWidgets.QShortcut(QtGui.QKeySequence(seq), self, self._on_save)

    def _recalc(self) -> None:
        matrah = float(self.spn_matrah.value())
        oran = float(self.spn_kdv.value())
        kdv = round(matrah * oran / 100.0, 2)
        toplam = round(matrah + kdv, 2)
        self.lbl_tot.setText(f"KDV Tutarı: {fmt_money(kdv)} ₺  |  Genel Toplam: {fmt_money(toplam)} ₺")

    def _on_save(self) -> None:
        matrah = float(self.spn_matrah.value())
        if matrah <= 0:
            QtWidgets.QMessageBox.warning(self, "Uyarı", "Matrah tutarı sıfırdan büyük olmalıdır.")
            return
        alt_tur = str(self.cmb_alt_tur.currentData())
        cari_unvan = self.w_cari.txt_unvan.text().strip() or (
            "MUHTELİF SATICILAR" if self.sayfa_turu == "GIDER" else "MUHTELİF MÜŞTERİLER"
        )
        try:
            self.saved_kayit_id = self.repo.save_isletme_kaydi(
                firma_id=self.firma_id,
                sayfa_turu=self.sayfa_turu,
                kayit_tarihi=self.dt_kayit.date().toString("yyyy-MM-dd"),
                belge_tarihi=self.dt_belge.date().toString("yyyy-MM-dd"),
                belge_no=self.txt_belge_no.text().strip(),
                belge_turu=str(self.cmb_belge_turu.currentData()),
                islem_kodu=alt_tur,
                alt_tur=alt_tur,
                cari_unvan=cari_unvan,
                aciklama=self.txt_ack.text().strip() or alt_tur,
                kdv_orani=float(self.spn_kdv.value()),
                matrah_tutar=matrah,
                hesap_kodu=self.w_cari.txt_kod.text().strip(),
            )
        except Exception as exc:
            QtWidgets.QMessageBox.warning(self, "Hata", str(exc))
            return
        self.accept()


class ErpIsletmeDefteriWidget(QtWidgets.QWidget):
    """Logo Tiger 3 ve Mikro Jump için bağımsız İşletme Defteri ekranı."""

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
        is_mikro = profil == "MIKRO"
        hdr_bg, acc_col, _, light_bg = _theme_colors(profil)

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(8)
        root.addWidget(_erp_browser_banner(profil, "084000", "İşletme Defteri (Gelir / Gider & VUK 194 Özeti)"))

        self.tabs = QtWidgets.QTabWidget()
        self.tabs.setStyleSheet(
            "QTabBar::tab { background: #E2E8F0; color: #1E293B; padding: 7px 18px; "
            "font-weight: bold; font-size: 11px; min-width: 140px; } "
            f"QTabBar::tab:selected {{ background: #FFFFFF; color: {hdr_bg}; border-top: 3px solid {acc_col}; }}"
        )

        self.tbl_gider = self._create_isletme_table(profil)
        self.tbl_gelir = self._create_isletme_table(profil)
        self.tabs.addTab(self.tbl_gider, "Gider Sayfası")
        self.tabs.addTab(self.tbl_gelir, "Gelir Sayfası")
        root.addWidget(self.tabs, 1)

        self.lbl_ozet = QtWidgets.QLabel("VUK 194 Özeti yükleniyor...")
        self.lbl_ozet.setStyleSheet(
            f"background: {light_bg}; border: 1px solid #CBD5E1; border-left: 4px solid {acc_col}; "
            f"padding: 6px 12px; font-weight: bold; font-size: 11px; color: {hdr_bg};"
        )
        root.addWidget(self.lbl_ozet)

        act = QtWidgets.QHBoxLayout()
        btn_gider = _erp_btn("+ Yeni Gider Kaydı", profil, accent=True)
        btn_gelir = _erp_btn("+ Yeni Gelir Kaydı", profil)
        btn_sil = _erp_btn("Seçili Kaydı Sil", profil)
        btn_yenile = _erp_btn("Yenile [F5]", profil)
        btn_kapat = _erp_btn("ESC • Çıkış" if is_mikro else "Kapat [Esc]", profil)

        btn_gider.clicked.connect(lambda: self._open_kayit("GIDER"))
        btn_gelir.clicked.connect(lambda: self._open_kayit("GELIR"))
        btn_sil.clicked.connect(self._delete_selected)
        btn_yenile.clicked.connect(self.refresh_all)
        btn_kapat.clicked.connect(self.close_cb)

        for b in (btn_gider, btn_gelir, btn_sil, btn_yenile):
            act.addWidget(b)
        act.addStretch(1)
        act.addWidget(btn_kapat)
        root.addLayout(act)

        QtWidgets.QShortcut(QtGui.QKeySequence("F5"), self, self.refresh_all)
        QtWidgets.QShortcut(QtGui.QKeySequence("Escape"), self, self.close_cb)
        self.refresh_all()

    def _create_isletme_table(self, profil: str) -> QtWidgets.QTableWidget:
        tbl = QtWidgets.QTableWidget(0, 8)
        tbl.setHorizontalHeaderLabels(["Tarih", "Belge No", "Tür", "Cari Ünvanı", "Açıklama", "Matrah", "KDV", "Toplam"])
        tbl.setStyleSheet(_erp_table_css(profil))
        tbl.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        tbl.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        tbl.setAlternatingRowColors(True)
        tbl.verticalHeader().setVisible(False)
        hh = tbl.horizontalHeader()
        hh.setSectionResizeMode(4, QtWidgets.QHeaderView.Stretch)
        tbl.setColumnWidth(0, 90)
        tbl.setColumnWidth(1, 105)
        tbl.setColumnWidth(2, 110)
        tbl.setColumnWidth(3, 180)
        tbl.setColumnWidth(5, 110)
        tbl.setColumnWidth(6, 95)
        tbl.setColumnWidth(7, 115)
        return tbl

    def _open_kayit(self, sayfa_turu: str) -> None:
        dlg = ErpIsletmeKayitDialog(self.repo, self.firma_id, sayfa_turu=sayfa_turu, profil=self.profil, parent=self)
        if dlg.exec_() == QtWidgets.QDialog.Accepted:
            self.tabs.setCurrentIndex(0 if sayfa_turu == "GIDER" else 1)
            self.refresh_all()
            self.veri_degisti.emit()

    def _delete_selected(self) -> None:
        tbl = self.tbl_gider if self.tabs.currentIndex() == 0 else self.tbl_gelir
        r = tbl.currentRow()
        if r < 0 or not tbl.item(r, 0):
            return
        kid = tbl.item(r, 0).data(QtCore.Qt.UserRole)
        if kid:
            self.repo.delete_isletme_kaydi(int(kid))
            self.refresh_all()
            self.veri_degisti.emit()

    def _fill_side(self, tbl: QtWidgets.QTableWidget, rows: list[dict]) -> None:
        tbl.setRowCount(len(rows))
        for i, row in enumerate(rows):
            vals = [
                str(row.get("kayit_tarihi") or ""),
                str(row.get("belge_no") or ""),
                str(row.get("alt_tur") or row.get("belge_turu") or ""),
                str(row.get("cari_unvan") or ""),
                str(row.get("aciklama") or ""),
                fmt_money(row.get("matrah_tutar", 0.0)),
                fmt_money(row.get("kdv_tutar", 0.0)),
                fmt_money(row.get("toplam_tutar", 0.0)),
            ]
            for j, val in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(val)
                if j == 0:
                    it.setData(QtCore.Qt.UserRole, int(row["id"]))
                if j >= 5:
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                tbl.setItem(i, j, it)

    def refresh_all(self) -> None:
        giderler = self.repo.list_isletme_kayitlari(self.firma_id, "GIDER")
        gelirler = self.repo.list_isletme_kayitlari(self.firma_id, "GELIR")
        self._fill_side(self.tbl_gider, giderler)
        self._fill_side(self.tbl_gelir, gelirler)

        ozet = self.repo.get_isletme_hesabi_ozeti(self.firma_id)
        gider_top = float(ozet.get("gider_toplam", 0.0))
        gelir_top = float(ozet.get("gelir_toplam", 0.0))
        kar = float(ozet.get("donem_kari", 0.0))
        zarar = float(ozet.get("donem_zarari", 0.0))
        sonuc_lbl = f"Dönem Kârı: {fmt_money(kar)} ₺" if kar >= zarar else f"Dönem Zararı: {fmt_money(zarar)} ₺"
        self.lbl_ozet.setText(
            f"Gider Kaydı: {len(giderler)}  |  Gelir Kaydı: {len(gelirler)}  |  "
            f"Toplam Gider: {fmt_money(gider_top)} ₺  |  Toplam Gelir: {fmt_money(gelir_top)} ₺  |  {sonuc_lbl}"
        )


class ErpSabitKiymetDialog(QtWidgets.QDialog):
    """Logo Tiger 3 ve Mikro Jump için Sabit Kıymet (Demirbaş) Tanıtım Kartı."""

    def __init__(
        self,
        repo: Repository,
        firma_id: int,
        profil: str = "LOGO_TIGER",
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.profil = profil
        self.saved_demirbas_id: int | None = None

        is_mikro = profil == "MIKRO"
        title = "087000 - Sabit Kıymet (Demirbaş) Tanıtım Kartı" if is_mikro else "SABİT KIYMET KARTI"
        hint = "Alt+S Sakla  •  ESC Çıkış" if is_mikro else "F2 Kaydet  •  ESC Vazgeç"
        hdr_bg, acc_col, _, light_bg = _theme_colors(profil)

        self.setModal(True)
        self.setMinimumWidth(680)
        self.setWindowTitle(title)

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(_erp_header(profil, "087000", title, hint))

        body = QtWidgets.QWidget()
        body.setStyleSheet("background: #F4F6F9;")
        bv = QtWidgets.QVBoxLayout(body)
        bv.setContentsMargins(14, 12, 14, 12)
        bv.setSpacing(10)

        grp = QtWidgets.QGroupBox("Demirbaş ve Amortisman Bilgileri")
        grp.setStyleSheet(
            f"QGroupBox {{ background: #FFFFFF; border: 1px solid #CBD5E1; border-radius: 4px; "
            f"margin-top: 8px; padding-top: 10px; font-weight: bold; color: {hdr_bg}; }}"
        )
        grid = QtWidgets.QGridLayout(grp)
        grid.setContentsMargins(12, 12, 12, 10)
        grid.setSpacing(8)

        self.txt_kod = QtWidgets.QLineEdit("DM-001")
        self.txt_ad = QtWidgets.QLineEdit()
        self.txt_ad.setPlaceholderText("Örn: Dizüstü Bilgisayar / Ofis Mobilyası")

        self.dt_alis = QtWidgets.QDateEdit(QtCore.QDate.currentDate())
        self.dt_alis.setCalendarPopup(True)
        self.dt_alis.setDisplayFormat("dd.MM.yyyy")

        self.txt_fatura_no = QtWidgets.QLineEdit("DMB-2026-001")

        self.spn_bedel = QtWidgets.QDoubleSpinBox()
        self.spn_bedel.setRange(0.0, 999_999_999.99)
        self.spn_bedel.setDecimals(2)
        self.spn_bedel.setSuffix(" ₺")

        self.spn_kdv = QtWidgets.QDoubleSpinBox()
        self.spn_kdv.setRange(0.0, 100.0)
        self.spn_kdv.setDecimals(2)
        self.spn_kdv.setValue(20.0)
        self.spn_kdv.setSuffix(" %")

        self.spn_omur = QtWidgets.QSpinBox()
        self.spn_omur.setRange(1, 50)
        self.spn_omur.setValue(5)

        self.cmb_yontem = QtWidgets.QComboBox()
        self.cmb_yontem.addItem("Normal Amortisman (NORMAL)", "NORMAL")
        self.cmb_yontem.addItem("Azalan Bakiyeler (AZALAN)", "AZALAN")

        self.txt_aktif_kod = QtWidgets.QLineEdit("255.01")
        self.txt_birikmis_kod = QtWidgets.QLineEdit("257.01")
        self.txt_gider_kod = QtWidgets.QLineEdit("770.50")

        grid.addWidget(QtWidgets.QLabel("Demirbaş Kodu (*):"), 0, 0)
        grid.addWidget(self.txt_kod, 0, 1)
        grid.addWidget(QtWidgets.QLabel("Alış Tarihi:"), 0, 2)
        grid.addWidget(self.dt_alis, 0, 3)

        grid.addWidget(QtWidgets.QLabel("Demirbaş Adı (*):"), 1, 0)
        grid.addWidget(self.txt_ad, 1, 1, 1, 3)

        grid.addWidget(QtWidgets.QLabel("Fatura No:"), 2, 0)
        grid.addWidget(self.txt_fatura_no, 2, 1)
        grid.addWidget(QtWidgets.QLabel("KDV Oranı:"), 2, 2)
        grid.addWidget(self.spn_kdv, 2, 3)

        grid.addWidget(QtWidgets.QLabel("Alış Bedeli (*):"), 3, 0)
        grid.addWidget(self.spn_bedel, 3, 1)
        grid.addWidget(QtWidgets.QLabel("Faydalı Ömür (Yıl):"), 3, 2)
        grid.addWidget(self.spn_omur, 3, 3)

        grid.addWidget(QtWidgets.QLabel("Amortisman Yöntemi:"), 4, 0)
        grid.addWidget(self.cmb_yontem, 4, 1)
        grid.addWidget(QtWidgets.QLabel("Aktif Hesap Kodu:"), 4, 2)
        grid.addWidget(self.txt_aktif_kod, 4, 3)

        grid.addWidget(QtWidgets.QLabel("Birikmiş Amort. Kodu:"), 5, 0)
        grid.addWidget(self.txt_birikmis_kod, 5, 1)
        grid.addWidget(QtWidgets.QLabel("Gider Hesap Kodu:"), 5, 2)
        grid.addWidget(self.txt_gider_kod, 5, 3)
        bv.addWidget(grp)

        note = QtWidgets.QLabel("TDHP: Demirbaş alışı 255 / 191 / 320, amortisman gideri 770 / 257 hesaplarıyla izlenir.")
        note.setStyleSheet(
            f"background: {light_bg}; border: 1px solid #CBD5E1; border-left: 4px solid {acc_col}; "
            f"padding: 6px 10px; font-weight: bold; font-size: 11px; color: {hdr_bg};"
        )
        bv.addWidget(note)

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

        for seq in ("F2", "Alt+S"):
            QtWidgets.QShortcut(QtGui.QKeySequence(seq), self, self._on_save)

    def _on_save(self) -> None:
        kod = self.txt_kod.text().strip()
        ad = self.txt_ad.text().strip()
        bedel = float(self.spn_bedel.value())
        if not kod or not ad:
            QtWidgets.QMessageBox.warning(self, "Uyarı", "Demirbaş kodu ve adı zorunludur.")
            return
        if bedel <= 0:
            QtWidgets.QMessageBox.warning(self, "Uyarı", "Alış bedeli sıfırdan büyük olmalıdır.")
            return
        try:
            self.saved_demirbas_id = self.repo.save_demirbas(
                firma_id=self.firma_id,
                kod=kod,
                ad=ad,
                alis_tarihi=self.dt_alis.date().toString("yyyy-MM-dd"),
                fatura_no=self.txt_fatura_no.text().strip(),
                alis_bedeli=bedel,
                kdv_orani=float(self.spn_kdv.value()),
                faydali_omur_yil=int(self.spn_omur.value()),
                amortisman_yontemi=str(self.cmb_yontem.currentData()),
                aktif_hesap_kodu=self.txt_aktif_kod.text().strip() or "255.01",
                birikmis_amort_kodu=self.txt_birikmis_kod.text().strip() or "257.01",
                gider_hesap_kodu=self.txt_gider_kod.text().strip() or "770.50",
            )
        except Exception as exc:
            QtWidgets.QMessageBox.warning(self, "Hata", str(exc))
            return
        self.accept()


class ErpSabitKiymetBrowser(QtWidgets.QWidget):
    """Logo Tiger 3 ve Mikro Jump için bağımsız Sabit Kıymetler (Demirbaş) tarayıcısı."""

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
        is_mikro = profil == "MIKRO"
        hdr_bg, acc_col, _, light_bg = _theme_colors(profil)

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(8)
        root.addWidget(_erp_browser_banner(profil, "087000", "Sabit Kıymetler (Demirbaşlar & Amortisman)"))

        self.table = QtWidgets.QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(
            ["Kod", "Sabit Kıymet Adı", "Alış Tarihi", "Alış Bedeli", "Ömür (Yıl)", "Yöntem / Oran", "Yıllık Amortisman"]
        )
        self.table.setStyleSheet(_erp_table_css(profil))
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
        self.table.setColumnWidth(0, 95)
        self.table.setColumnWidth(2, 95)
        self.table.setColumnWidth(3, 125)
        self.table.setColumnWidth(4, 90)
        self.table.setColumnWidth(5, 130)
        self.table.setColumnWidth(6, 135)
        root.addWidget(self.table, 1)

        self.lbl_ozet = QtWidgets.QLabel("Sabit kıymet özetleri yükleniyor...")
        self.lbl_ozet.setStyleSheet(
            f"background: {light_bg}; border: 1px solid #CBD5E1; border-left: 4px solid {acc_col}; "
            f"padding: 6px 12px; font-weight: bold; font-size: 11px; color: {hdr_bg};"
        )
        root.addWidget(self.lbl_ozet)

        act = QtWidgets.QHBoxLayout()
        btn_yeni = _erp_btn("F4 • Yeni Sabit Kıymet" if is_mikro else "Yeni Sabit Kıymet [Ins]", profil, accent=True)
        btn_amort = _erp_btn("Amortisman Muhasebeleştir", profil)
        btn_yenile = _erp_btn("Yenile [F5]", profil)
        btn_kapat = _erp_btn("ESC • Çıkış" if is_mikro else "Kapat [Esc]", profil)

        btn_yeni.clicked.connect(self._new_demirbas)
        btn_amort.clicked.connect(self._muhasebelestir)
        btn_yenile.clicked.connect(self.refresh_all)
        btn_kapat.clicked.connect(self.close_cb)

        for b in (btn_yeni, btn_amort, btn_yenile):
            act.addWidget(b)
        act.addStretch(1)
        act.addWidget(btn_kapat)
        root.addLayout(act)

        QtWidgets.QShortcut(QtGui.QKeySequence("F5"), self, self.refresh_all)
        QtWidgets.QShortcut(QtGui.QKeySequence("Escape"), self, self.close_cb)
        self.refresh_all()

    def _new_demirbas(self) -> None:
        dlg = ErpSabitKiymetDialog(self.repo, self.firma_id, profil=self.profil, parent=self)
        if dlg.exec_() == QtWidgets.QDialog.Accepted:
            self.refresh_all()
            self.veri_degisti.emit()

    def _muhasebelestir(self) -> None:
        tarih = QtCore.QDate.currentDate().toString("yyyy-MM-dd")
        try:
            self.repo.amortisman_muhasebelestir(self.firma_id, tarih)
        except Exception as exc:
            QtWidgets.QMessageBox.warning(self, "Uyarı", str(exc))
            return
        QtWidgets.QMessageBox.information(self, "Bilgi", f"{tarih} tarihli amortisman kaydı muhasebeleştirildi.")
        self.veri_degisti.emit()

    def refresh_all(self) -> None:
        rows = self.repo.list_demirbaslar(self.firma_id)
        self.table.setRowCount(len(rows))
        tot_bedel = tot_amort = 0.0
        for i, d in enumerate(rows):
            bedel = float(d.get("alis_bedeli") or 0.0)
            amort = float(d.get("yillik_amortisman") or 0.0)
            tot_bedel += bedel
            tot_amort += amort
            yontem_oran = f"{d.get('amortisman_yontemi', 'NORMAL')} (%{float(d.get('amortisman_orani') or 0.0):.1f})"
            vals = [
                str(d.get("kod") or ""),
                str(d.get("ad") or ""),
                str(d.get("alis_tarihi") or ""),
                fmt_money(bedel),
                str(d.get("faydali_omur_yil") or 0),
                yontem_oran,
                fmt_money(amort),
            ]
            for j, val in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(val)
                if j in (3, 4, 6):
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                self.table.setItem(i, j, it)

        self.lbl_ozet.setText(
            f"Toplam Sabit Kıymet Adedi: {len(rows)}  |  Toplam Alış Bedeli: {fmt_money(tot_bedel)} ₺  |  "
            f"Yıllık Amortisman Toplamı: {fmt_money(tot_amort)} ₺"
        )
