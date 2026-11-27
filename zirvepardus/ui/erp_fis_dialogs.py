"""Ayrı Pencere (Modal Form) Finans Fişi Diyalogları — Kasa ve Banka Fişleri.

Zirve Finansman, Logo Tiger 3 ve Mikro Jump/Fly görünümlerine uyumlu olarak
Kasa Tahsilat/Tediye Makbuzu ve Banka Havale/EFT/Dekont Fişi formlarını
bağımsız pencereler halinde sunar; canlı TDHP yevmiye önizlemesi gösterir.
"""

from __future__ import annotations

from PyQt5 import QtCore, QtWidgets

from zirvepardus.db.repository import Repository, fmt_money
from zirvepardus.ui.erp_adapter import attach_erp_dialog_header, get_active_erp_profile
from zirvepardus.ui.widgets import attach_combo_picker, attach_hesap_picker


class KasaFisiDialog(QtWidgets.QDialog):
    """Ayrı Pencere Kasa Tahsilat / Tediye Makbuzu Formu."""

    def __init__(
        self,
        repo: Repository,
        firma_id: int,
        parent: QtWidgets.QWidget | None = None,
        default_tur: str = "TAHSILAT",
        default_kasa_id: int | None = None,
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self._profil = get_active_erp_profile(parent)
        self.saved_hareket_id: int | None = None

        self.setModal(True)
        self.setMinimumWidth(740)

        if self._profil == "LOGO_TIGER":
            self.setWindowTitle("KASA İŞLEM FİŞİ (Cari Hesap Tahsilat / Ödeme)")
        elif self._profil == "MIKRO":
            self.setWindowTitle("072100 - Kasa Tahsilat / Tediye Makbuzu")
        else:
            self.setWindowTitle("Kasa Hareket Fişi (Tahsilat / Tediye)")

        vbox = QtWidgets.QVBoxLayout(self)
        vbox.setContentsMargins(12, 10, 12, 10)
        vbox.setSpacing(8)

        self.erp_header = attach_erp_dialog_header(
            self,
            vbox,
            module_key="kasa",
            title_klasik="Kasa Hareket Fişi",
            title_logo="KASA İŞLEM FİŞİ (Cari Hesap Tahsilat / Ödeme)",
            title_mikro="Kasa Tahsilat / Tediye Makbuzu",
            mikro_kod="072100",
            show_evrak_seri=True,
            on_save=self._on_save,
            profil=self._profil,
        )

        # Form Alanları
        grp = QtWidgets.QGroupBox("Fiş Başlık ve İşlem Bilgileri")
        fl = QtWidgets.QFormLayout(grp)
        fl.setContentsMargins(10, 10, 10, 10)
        fl.setSpacing(8)

        self.cmb_tur = QtWidgets.QComboBox()
        self.cmb_tur.addItem("Nakit Tahsilat — Kasaya Giriş (+)", "TAHSILAT")
        self.cmb_tur.addItem("Nakit Tediye — Kasadan Çıkış (-)", "TEDIYE")
        if default_tur == "TEDIYE":
            self.cmb_tur.setCurrentIndex(1)

        self.dt_tarih = QtWidgets.QDateEdit(QtCore.QDate.currentDate())
        self.dt_tarih.setCalendarPopup(True)
        self.dt_tarih.setDisplayFormat("yyyy-MM-dd")

        self.txt_makbuz = QtWidgets.QLineEdit("KSA-001")
        self.txt_makbuz.setPlaceholderText("Fiş / Makbuz No")
        self.txt_makbuz.setClearButtonEnabled(True)

        self.cmb_kasa = QtWidgets.QComboBox()
        kasalar = self.repo.list_kasalar(self.firma_id)
        for k in kasalar:
            self.cmb_kasa.addItem(f"[{k['kod']}] {k['ad']} ({k['para_birimi']})", k["id"])
        if default_kasa_id is not None:
            idx = self.cmb_kasa.findData(default_kasa_id)
            if idx >= 0:
                self.cmb_kasa.setCurrentIndex(idx)

        self.cmb_cari = QtWidgets.QComboBox()
        self.cmb_cari.addItem("--- Carisiz / Doğrudan Muhasebe İşlemi ---", None)
        for c in self.repo.list_cariler(self.firma_id):
            self.cmb_cari.addItem(
                f"[{c['kod']}] {c['unvan']} ({fmt_money(c['bakiye'])} {c['bakiye_yonu']})",
                c["id"],
            )

        self.txt_karsi_muh = QtWidgets.QLineEdit()
        self.txt_karsi_muh.setPlaceholderText("Carisiz ise karşı TDHP hesabı (Örn: 770.01 / 600.01)")
        self.txt_karsi_muh.setClearButtonEnabled(True)

        self.spn_tutar = QtWidgets.QDoubleSpinBox()
        self.spn_tutar.setRange(0.0, 999_999_999.0)
        self.spn_tutar.setDecimals(2)
        self.spn_tutar.setGroupSeparatorShown(True)
        self.spn_tutar.setSuffix(" ₺")

        self.txt_aciklama = QtWidgets.QLineEdit()
        self.txt_aciklama.setPlaceholderText("Kasa makbuz açıklaması...")
        self.txt_aciklama.setClearButtonEnabled(True)

        self.chk_entegre = QtWidgets.QCheckBox("Otomatik TDHP Muhasebe Fişi Oluştur (100 Kasa)")
        self.chk_entegre.setChecked(True)

        w_tarih_no = QtWidgets.QWidget()
        hl_tn = QtWidgets.QHBoxLayout(w_tarih_no)
        hl_tn.setContentsMargins(0, 0, 0, 0)
        hl_tn.setSpacing(6)
        hl_tn.addWidget(self.dt_tarih)
        hl_tn.addWidget(self.txt_makbuz, 1)

        cari_picker = attach_combo_picker(
            self.cmb_cari,
            "Cari Hesap Seçimi",
            ["Cari Kodu", "Cari Ünvanı", "Tür", "VKN / TCKN", "Bakiye"],
            lambda: [(None, ["---", "Carisiz / Doğrudan Muhasebe İşlemi", "", "", ""])]
            + [
                (
                    c["id"],
                    [
                        c["kod"],
                        c["unvan"],
                        c["cari_tipi"],
                        c.get("vergi_no") or "",
                        f"{fmt_money(c['bakiye'])} {c['bakiye_yonu']}",
                    ],
                )
                for c in self.repo.list_cariler(self.firma_id)
            ],
            parent=self,
        )

        fl.addRow("İşlem Türü (*):", self.cmb_tur)
        fl.addRow("Tarih / Fiş No (*):", w_tarih_no)
        fl.addRow("Kasa Kartı (*):", self.cmb_kasa)
        fl.addRow("İlgili Cari Hesap:", cari_picker)
        fl.addRow("Karşı Muhasebe Kodu:", attach_hesap_picker(self.txt_karsi_muh, self.repo, self.firma_id, self))
        fl.addRow("İşlem Tutarı (TL) (*):", self.spn_tutar)
        fl.addRow("Açıklama:", self.txt_aciklama)
        fl.addRow("", self.chk_entegre)
        vbox.addWidget(grp)

        # Canlı TDHP Önizleme Bandı
        self.lbl_tdhp_preview = QtWidgets.QLabel("")
        self.lbl_tdhp_preview.setWordWrap(True)
        self.lbl_tdhp_preview.setStyleSheet(
            "background: #F8FAFC; border: 1px solid #CBD5E1; border-left: 4px solid #0284C7; "
            "border-radius: 3px; padding: 8px 10px; font-size: 11px; color: #0F172A;"
        )
        vbox.addWidget(self.lbl_tdhp_preview)

        # Alt Buton Çubuğu
        btn_bar = QtWidgets.QHBoxLayout()
        btn_bar.setSpacing(6)
        btn_bar.addStretch(1)
        save_txt = "💾 Sakla [Alt+S]" if self._profil == "MIKRO" else "💾 Kaydet [F2]"
        self.btn_save = QtWidgets.QPushButton(save_txt)
        self.btn_save.setObjectName("PrimaryBtn")
        self.btn_save.clicked.connect(self._on_save)
        btn_cancel = QtWidgets.QPushButton("Vazgeç [Esc]")
        btn_cancel.clicked.connect(self.reject)
        btn_bar.addWidget(self.btn_save)
        btn_bar.addWidget(btn_cancel)
        vbox.addLayout(btn_bar)

        for sig in (
            self.cmb_tur.currentIndexChanged,
            self.cmb_kasa.currentIndexChanged,
            self.cmb_cari.currentIndexChanged,
        ):
            sig.connect(self._update_tdhp_preview)
        self.spn_tutar.valueChanged.connect(self._update_tdhp_preview)
        self.txt_karsi_muh.textChanged.connect(self._update_tdhp_preview)
        self.chk_entegre.toggled.connect(self._update_tdhp_preview)

        self._update_tdhp_preview()

    def _update_tdhp_preview(self) -> None:
        if not self.chk_entegre.isChecked():
            self.lbl_tdhp_preview.setText(
                "📒 <b>TDHP Önizleme:</b> Muhasebe entegrasyonu kapalı (yalnızca kasa hareketi işlenecek)."
            )
            return

        tur = self.cmb_tur.currentData()
        tutar = fmt_money(self.spn_tutar.value())
        cari_id = self.cmb_cari.currentData()
        karsi_txt = self.txt_karsi_muh.text().strip()

        if cari_id:
            karsi_hesap = "120 Alıcılar" if tur == "TAHSILAT" else "320 Satıcılar"
            cari_row = next((c for c in self.repo.list_cariler(self.firma_id) if c["id"] == cari_id), None)
            if cari_row and cari_row.get("muhasebe_kodu"):
                karsi_hesap = f"{cari_row['muhasebe_kodu']} ({cari_row['unvan']})"
        else:
            karsi_hesap = karsi_txt or ("600 / 649 Gelir Hesabı" if tur == "TAHSILAT" else "770 / 329 Gider Hesabı")

        kasa_kod = "100.01 Kasa"
        kasa_id = self.cmb_kasa.currentData()
        if kasa_id:
            k_row = next((k for k in self.repo.list_kasalar(self.firma_id) if k["id"] == kasa_id), None)
            if k_row:
                kasa_kod = f"{k_row.get('muhasebe_kodu') or '100.01'} ({k_row['ad']})"

        if tur == "TAHSILAT":
            ozet = (
                f"📒 <b>Canlı TDHP Yevmiye Önizlemesi (Tahsilat):</b> "
                f"<b>Borç:</b> {kasa_kod} [{tutar} ₺]  ⇄  "
                f"<b>Alacak:</b> {karsi_hesap} [{tutar} ₺]"
            )
        else:
            ozet = (
                f"📒 <b>Canlı TDHP Yevmiye Önizlemesi (Tediye):</b> "
                f"<b>Borç:</b> {karsi_hesap} [{tutar} ₺]  ⇄  "
                f"<b>Alacak:</b> {kasa_kod} [{tutar} ₺]"
            )
        self.lbl_tdhp_preview.setText(ozet)

    def _on_save(self) -> None:
        kasa_id = self.cmb_kasa.currentData()
        if not kasa_id:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Kasa Seçilmedi", "Lütfen bir kasa kartı seçiniz.")
            return
        tutar = self.spn_tutar.value()
        if tutar <= 0:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Geçersiz Tutar", "Lütfen sıfırdan büyük bir tutar giriniz.")
            return

        islem_yonu = "GIRIS" if self.cmb_tur.currentData() == "TAHSILAT" else "CIKIS"
        makbuz_no = self.txt_makbuz.text().strip() or "KSA-001"
        if self._profil == "MIKRO" and hasattr(self, "erp_header"):
            seri = self.erp_header.txt_seri.text().strip()
            sira = self.erp_header.txt_sira.text().strip()
            if seri and sira and makbuz_no == "KSA-001":
                makbuz_no = f"{seri}-{sira}"

        try:
            self.saved_hareket_id = self.repo.save_kasa_hareketi(
                firma_id=self.firma_id,
                kasa_id=int(kasa_id),
                tarih=self.dt_tarih.date().toString("yyyy-MM-dd"),
                makbuz_no=makbuz_no,
                islem_yonu=islem_yonu,
                tutar=tutar,
                aciklama=self.txt_aciklama.text().strip() or ("Kasa Tahsilat Fişi" if islem_yonu == "GIRIS" else "Kasa Tediye Fişi"),
                cari_id=self.cmb_cari.currentData(),
                karsi_muh_kodu=self.txt_karsi_muh.text().strip(),
                entegre_et=self.chk_entegre.isChecked(),
            )
            self.accept()
        except Exception as exc:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Kasa Fişi Hatası", str(exc))


class BankaFisiDialog(QtWidgets.QDialog):
    """Ayrı Pencere Banka Havale / EFT / Dekont Fişi Formu."""

    def __init__(
        self,
        repo: Repository,
        firma_id: int,
        parent: QtWidgets.QWidget | None = None,
        default_tur: str = "GIRIS",
        default_banka_id: int | None = None,
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self._profil = get_active_erp_profile(parent)
        self.saved_hareket_id: int | None = None

        self.setModal(True)
        self.setMinimumWidth(740)

        if self._profil == "LOGO_TIGER":
            self.setWindowTitle("BANKA FİŞİ (Gelen / Gönderilen Havale-EFT)")
        elif self._profil == "MIKRO":
            self.setWindowTitle("082100 - Gelen / Giden Havale Dekontu")
        else:
            self.setWindowTitle("Banka Hareket Fişi (Havale / EFT)")

        vbox = QtWidgets.QVBoxLayout(self)
        vbox.setContentsMargins(12, 10, 12, 10)
        vbox.setSpacing(8)

        self.erp_header = attach_erp_dialog_header(
            self,
            vbox,
            module_key="banka",
            title_klasik="Banka Hareket Fişi",
            title_logo="BANKA FİŞİ (Gelen / Gönderilen Havale-EFT)",
            title_mikro="Gelen / Giden Havale Dekontu",
            mikro_kod="082100",
            show_evrak_seri=True,
            on_save=self._on_save,
            profil=self._profil,
        )

        grp = QtWidgets.QGroupBox("Banka Dekont ve İşlem Bilgileri")
        fl = QtWidgets.QFormLayout(grp)
        fl.setContentsMargins(10, 10, 10, 10)
        fl.setSpacing(8)

        self.cmb_tur = QtWidgets.QComboBox()
        self.cmb_tur.addItem("Gelen Havale / EFT (+)", "GELEN_HAVALE")
        self.cmb_tur.addItem("Gönderilen Havale / EFT (-)", "GIDEN_HAVALE")
        self.cmb_tur.addItem("Kasadan Bankaya Yatırılan (+)", "YATIRILAN")
        self.cmb_tur.addItem("Bankadan Kasaya Çekilen (-)", "CEKILEN")
        self.cmb_tur.addItem("POS / Kredi Kartı Tahsilatı (+)", "POS_TAHSILAT")
        self.cmb_tur.addItem("Banka Komisyon / Masraf Kesintisi (-)", "MASRAF")
        if default_tur in ("CIKIS", "GIDEN_HAVALE"):
            self.cmb_tur.setCurrentIndex(1)

        self.dt_tarih = QtWidgets.QDateEdit(QtCore.QDate.currentDate())
        self.dt_tarih.setCalendarPopup(True)
        self.dt_tarih.setDisplayFormat("yyyy-MM-dd")

        self.txt_dekont = QtWidgets.QLineEdit("DK-001")
        self.txt_dekont.setPlaceholderText("Dekont / Fiş No")
        self.txt_dekont.setClearButtonEnabled(True)

        self.cmb_banka = QtWidgets.QComboBox()
        for b in self.repo.list_bankalar(self.firma_id):
            self.cmb_banka.addItem(f"[{b['kod']}] {b['banka_adi']} ({b['hesap_no']})", b["id"])
        if default_banka_id is not None:
            idx = self.cmb_banka.findData(default_banka_id)
            if idx >= 0:
                self.cmb_banka.setCurrentIndex(idx)

        self.cmb_cari = QtWidgets.QComboBox()
        self.cmb_cari.addItem("--- Carisiz / Doğrudan Banka İşlemi ---", None)
        for c in self.repo.list_cariler(self.firma_id):
            self.cmb_cari.addItem(
                f"[{c['kod']}] {c['unvan']} ({fmt_money(c['bakiye'])} {c['bakiye_yonu']})",
                c["id"],
            )

        self.txt_karsi_muh = QtWidgets.QLineEdit()
        self.txt_karsi_muh.setPlaceholderText("Carisiz ise karşı TDHP hesabı (Örn: 770.01 / 100.01)")
        self.txt_karsi_muh.setClearButtonEnabled(True)

        self.spn_tutar = QtWidgets.QDoubleSpinBox()
        self.spn_tutar.setRange(0.0, 999_999_999.0)
        self.spn_tutar.setDecimals(2)
        self.spn_tutar.setGroupSeparatorShown(True)
        self.spn_tutar.setSuffix(" ₺")

        self.txt_aciklama = QtWidgets.QLineEdit()
        self.txt_aciklama.setPlaceholderText("Banka dekont açıklaması...")
        self.txt_aciklama.setClearButtonEnabled(True)

        self.chk_entegre = QtWidgets.QCheckBox("Otomatik TDHP Mahsup Fişi Oluştur (102 Bankalar)")
        self.chk_entegre.setChecked(True)

        w_tarih_no = QtWidgets.QWidget()
        hl_tn = QtWidgets.QHBoxLayout(w_tarih_no)
        hl_tn.setContentsMargins(0, 0, 0, 0)
        hl_tn.setSpacing(6)
        hl_tn.addWidget(self.dt_tarih)
        hl_tn.addWidget(self.txt_dekont, 1)

        cari_picker = attach_combo_picker(
            self.cmb_cari,
            "Cari Hesap Seçimi",
            ["Cari Kodu", "Cari Ünvanı", "Tür", "VKN / TCKN", "Bakiye"],
            lambda: [(None, ["---", "Carisiz / Doğrudan Banka İşlemi", "", "", ""])]
            + [
                (
                    c["id"],
                    [
                        c["kod"],
                        c["unvan"],
                        c["cari_tipi"],
                        c.get("vergi_no") or "",
                        f"{fmt_money(c['bakiye'])} {c['bakiye_yonu']}",
                    ],
                )
                for c in self.repo.list_cariler(self.firma_id)
            ],
            parent=self,
        )

        fl.addRow("İşlem Türü (*):", self.cmb_tur)
        fl.addRow("Tarih / Dekont No (*):", w_tarih_no)
        fl.addRow("Banka Hesabı (*):", self.cmb_banka)
        fl.addRow("İlgili Cari Hesap:", cari_picker)
        fl.addRow("Karşı Muhasebe Kodu:", attach_hesap_picker(self.txt_karsi_muh, self.repo, self.firma_id, self))
        fl.addRow("İşlem Tutarı (TL) (*):", self.spn_tutar)
        fl.addRow("Açıklama:", self.txt_aciklama)
        fl.addRow("", self.chk_entegre)
        vbox.addWidget(grp)

        self.lbl_tdhp_preview = QtWidgets.QLabel("")
        self.lbl_tdhp_preview.setWordWrap(True)
        self.lbl_tdhp_preview.setStyleSheet(
            "background: #F8FAFC; border: 1px solid #CBD5E1; border-left: 4px solid #0284C7; "
            "border-radius: 3px; padding: 8px 10px; font-size: 11px; color: #0F172A;"
        )
        vbox.addWidget(self.lbl_tdhp_preview)

        btn_bar = QtWidgets.QHBoxLayout()
        btn_bar.setSpacing(6)
        btn_bar.addStretch(1)
        save_txt = "💾 Sakla [Alt+S]" if self._profil == "MIKRO" else "💾 Kaydet [F2]"
        self.btn_save = QtWidgets.QPushButton(save_txt)
        self.btn_save.setObjectName("PrimaryBtn")
        self.btn_save.clicked.connect(self._on_save)
        btn_cancel = QtWidgets.QPushButton("Vazgeç [Esc]")
        btn_cancel.clicked.connect(self.reject)
        btn_bar.addWidget(self.btn_save)
        btn_bar.addWidget(btn_cancel)
        vbox.addLayout(btn_bar)

        for sig in (
            self.cmb_tur.currentIndexChanged,
            self.cmb_banka.currentIndexChanged,
            self.cmb_cari.currentIndexChanged,
        ):
            sig.connect(self._update_tdhp_preview)
        self.spn_tutar.valueChanged.connect(self._update_tdhp_preview)
        self.txt_karsi_muh.textChanged.connect(self._update_tdhp_preview)
        self.chk_entegre.toggled.connect(self._update_tdhp_preview)

        self._update_tdhp_preview()

    def _update_tdhp_preview(self) -> None:
        if not self.chk_entegre.isChecked():
            self.lbl_tdhp_preview.setText(
                "📒 <b>TDHP Önizleme:</b> Muhasebe entegrasyonu kapalı (yalnızca banka hareketi işlenecek)."
            )
            return

        tur = self.cmb_tur.currentData()
        is_giris = tur in ("GELEN_HAVALE", "YATIRILAN", "POS_TAHSILAT")
        tutar = fmt_money(self.spn_tutar.value())
        cari_id = self.cmb_cari.currentData()
        karsi_txt = self.txt_karsi_muh.text().strip()

        if cari_id:
            karsi_hesap = "120 Alıcılar" if is_giris else "320 Satıcılar"
            cari_row = next((c for c in self.repo.list_cariler(self.firma_id) if c["id"] == cari_id), None)
            if cari_row and cari_row.get("muhasebe_kodu"):
                karsi_hesap = f"{cari_row['muhasebe_kodu']} ({cari_row['unvan']})"
        elif tur in ("YATIRILAN", "CEKILEN"):
            karsi_hesap = karsi_txt or "100.01 Merkez Kasa"
        elif tur == "MASRAF":
            karsi_hesap = karsi_txt or "770.05 Banka Komisyon & Masrafları"
        else:
            karsi_hesap = karsi_txt or ("120 / 600 Hesabı" if is_giris else "320 / 770 Hesabı")

        banka_kod = "102.01 Bankalar"
        banka_id = self.cmb_banka.currentData()
        if banka_id:
            b_row = next((b for b in self.repo.list_bankalar(self.firma_id) if b["id"] == banka_id), None)
            if b_row:
                banka_kod = f"{b_row.get('muhasebe_kodu') or '102.01'} ({b_row['banka_adi']})"

        if is_giris:
            ozet = (
                f"📒 <b>Canlı TDHP Yevmiye Önizlemesi (Giriş):</b> "
                f"<b>Borç:</b> {banka_kod} [{tutar} ₺]  ⇄  "
                f"<b>Alacak:</b> {karsi_hesap} [{tutar} ₺]"
            )
        else:
            ozet = (
                f"📒 <b>Canlı TDHP Yevmiye Önizlemesi (Çıkış):</b> "
                f"<b>Borç:</b> {karsi_hesap} [{tutar} ₺]  ⇄  "
                f"<b>Alacak:</b> {banka_kod} [{tutar} ₺]"
            )
        self.lbl_tdhp_preview.setText(ozet)

    def _on_save(self) -> None:
        banka_id = self.cmb_banka.currentData()
        if not banka_id:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Banka Seçilmedi", "Lütfen bir banka hesabı seçiniz.")
            return
        tutar = self.spn_tutar.value()
        if tutar <= 0:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Geçersiz Tutar", "Lütfen sıfırdan büyük bir tutar giriniz.")
            return

        dekont_no = self.txt_dekont.text().strip() or "DK-001"
        if self._profil == "MIKRO" and hasattr(self, "erp_header"):
            seri = self.erp_header.txt_seri.text().strip()
            sira = self.erp_header.txt_sira.text().strip()
            if seri and sira and dekont_no == "DK-001":
                dekont_no = f"{seri}-{sira}"

        try:
            self.saved_hareket_id = self.repo.save_banka_hareketi(
                firma_id=self.firma_id,
                banka_id=int(banka_id),
                tarih=self.dt_tarih.date().toString("yyyy-MM-dd"),
                dekont_no=dekont_no,
                islem_turu=self.cmb_tur.currentData(),
                tutar=tutar,
                aciklama=self.txt_aciklama.text().strip() or "Banka Dekontu",
                cari_id=self.cmb_cari.currentData(),
                karsi_muh_kodu=self.txt_karsi_muh.text().strip(),
                entegre_et=self.chk_entegre.isChecked(),
            )
            self.accept()
        except Exception as exc:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Banka Fişi Hatası", str(exc))
