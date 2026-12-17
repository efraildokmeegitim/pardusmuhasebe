"""Döviz Kurları ve Form Ba-Bs Mutabakat UI Diyalogları (Zirve, Logo Tiger 3 ve Mikro Uyumlu)."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Optional
from PyQt5 import QtCore, QtGui, QtWidgets

from zirvepardus.babs_service import BaBsService
from zirvepardus.db.repository import Repository
from zirvepardus.doviz_service import DovizKurlariService


class DovizKurlariDialog(QtWidgets.QDialog):
    """TCMB Günlük Döviz Kurları İndirme ve Yönetim Penceresi."""

    def __init__(
        self,
        repo: Repository,
        parent: QtWidgets.QWidget | None = None,
        profil_kodu: str = "KLASIK",
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.profil_kodu = profil_kodu
        self.doviz_svc = DovizKurlariService(repo.db_path)

        self.setWindowTitle("TCMB Günlük Gösterge Kurları [Döviz Tablosu]")
        self.resize(680, 480)
        self.setWindowFlags(self.windowFlags() & ~QtCore.Qt.WindowContextHelpButtonHint)

        self._build_ui()
        self._load_kurlar()
        if self.profil_kodu == "KLASIK":
            from zirvepardus.ui.zirve_classic_theme import ZIRVE_FORM_DIALOG_QSS, apply_zirve_classic_to_widget

            self.setStyleSheet(ZIRVE_FORM_DIALOG_QSS)
            apply_zirve_classic_to_widget(self, primary_table=self.tbl_kurlar)

    def _build_ui(self) -> None:
        vbox = QtWidgets.QVBoxLayout(self)
        vbox.setContentsMargins(16, 14, 16, 14)
        vbox.setSpacing(10)

        # Üst Panel: Tarih ve Butonlar
        top_bar = QtWidgets.QHBoxLayout()
        top_bar.addWidget(QtWidgets.QLabel("Kur Tarihi:"))
        self.dt_tarih = QtWidgets.QDateEdit()
        self.dt_tarih.setCalendarPopup(True)
        self.dt_tarih.setDate(QtCore.QDate.currentDate())
        self.dt_tarih.dateChanged.connect(self._load_kurlar)
        top_bar.addWidget(self.dt_tarih)

        self.btn_indir = QtWidgets.QPushButton("🌐 TCMB'den Kurları İndir")
        self.btn_indir.setStyleSheet("background: #0284C7; color: white; font-weight: bold; padding: 5px 12px; border-radius: 3px;")
        self.btn_indir.clicked.connect(self._indir_tcmb)
        top_bar.addWidget(self.btn_indir)

        top_bar.addStretch(1)
        vbox.addLayout(top_bar)

        # Kur Tablosu
        self.tbl_kurlar = QtWidgets.QTableWidget(0, 5)
        self.tbl_kurlar.setHorizontalHeaderLabels([
            "Döviz Cinsi", "Döviz Alış (₺)", "Döviz Satış (₺)", "Efektif Alış (₺)", "Efektif Satış (₺)"
        ])
        self.tbl_kurlar.horizontalHeader().setStretchLastSection(True)
        self.tbl_kurlar.setAlternatingRowColors(True)
        vbox.addWidget(self.tbl_kurlar, 1)

        # Alt Bilgi ve Kapat
        bot_bar = QtWidgets.QHBoxLayout()
        self.lbl_kaynak = QtWidgets.QLabel("Kaynak: -")
        self.lbl_kaynak.setStyleSheet("color: #64748B; font-size: 11px;")
        bot_bar.addWidget(self.lbl_kaynak)
        bot_bar.addStretch(1)

        btn_kapat = QtWidgets.QPushButton("Kapat [Esc]")
        btn_kapat.clicked.connect(self.accept)
        bot_bar.addWidget(btn_kapat)
        vbox.addLayout(bot_bar)

    def _load_kurlar(self) -> None:
        tarih = self.dt_tarih.date().toString("yyyy-MM-dd")
        kurlar = self.doviz_svc.get_kurlar(tarih)
        self.tbl_kurlar.setRowCount(0)
        kaynaklar = set()
        for r_idx, k in enumerate(kurlar):
            self.tbl_kurlar.insertRow(r_idx)
            self.tbl_kurlar.setItem(r_idx, 0, QtWidgets.QTableWidgetItem(k["doviz_kodu"]))
            self.tbl_kurlar.setItem(r_idx, 1, QtWidgets.QTableWidgetItem(f"{k['doviz_alis']:.4f}"))
            self.tbl_kurlar.setItem(r_idx, 2, QtWidgets.QTableWidgetItem(f"{k['doviz_satis']:.4f}"))
            self.tbl_kurlar.setItem(r_idx, 3, QtWidgets.QTableWidgetItem(f"{k['efektif_alis']:.4f}"))
            self.tbl_kurlar.setItem(r_idx, 4, QtWidgets.QTableWidgetItem(f"{k['efektif_satis']:.4f}"))
            kaynaklar.add(k.get("kaynak", "TCMB"))
        self.lbl_kaynak.setText(f"Kur Veri Kaynağı: {', '.join(kaynaklar)}")

    def _indir_tcmb(self) -> None:
        tarih = self.dt_tarih.date().toString("yyyy-MM-dd")
        self.doviz_svc.tcmb_kurlari_indir(tarih)
        self._load_kurlar()
        QtWidgets.QMessageBox.information(
            self, "Kurlar Güncellendi", f"{tarih} tarihli TCMB döviz kurları başarıyla sisteme aktarıldı."
        )


class BaBsDialog(QtWidgets.QDialog):
    """VUK 396 Form Ba / Form Bs Bildirim ve Mutabakat Yönetim Penceresi."""

    def __init__(
        self,
        repo: Repository,
        firma_id: int,
        parent: QtWidgets.QWidget | None = None,
        profil_kodu: str = "KLASIK",
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.profil_kodu = profil_kodu
        self.babs_svc = BaBsService(repo.db_path, firma_id)

        self.setWindowTitle("Form Ba - Form Bs Hazırlama ve Mutabakat Sihirbazı [VUK 396]")
        self.resize(880, 580)
        self.setWindowFlags(self.windowFlags() & ~QtCore.Qt.WindowContextHelpButtonHint)

        self._build_ui()
        self._hesapla()
        if self.profil_kodu == "KLASIK":
            from zirvepardus.ui.zirve_classic_theme import ZIRVE_FORM_DIALOG_QSS, apply_zirve_classic_to_widget

            self.setStyleSheet(ZIRVE_FORM_DIALOG_QSS)
            apply_zirve_classic_to_widget(self, primary_table=self.tbl_babs)

    def _build_ui(self) -> None:
        vbox = QtWidgets.QVBoxLayout(self)
        vbox.setContentsMargins(16, 14, 16, 14)
        vbox.setSpacing(12)

        # Üst Filtre Barı
        top_bar = QtWidgets.QHBoxLayout()
        top_bar.addWidget(QtWidgets.QLabel("Yıl:"))
        self.spn_yil = QtWidgets.QSpinBox()
        self.spn_yil.setRange(2020, 2030)
        self.spn_yil.setValue(2026)
        top_bar.addWidget(self.spn_yil)

        top_bar.addWidget(QtWidgets.QLabel("Ay:"))
        self.cmb_ay = QtWidgets.QComboBox()
        for i in range(1, 13):
            self.cmb_ay.addItem(f"{i:02d} - Ay", i)
        self.cmb_ay.setCurrentIndex(datetime.now().month - 1)
        top_bar.addWidget(self.cmb_ay)

        top_bar.addWidget(QtWidgets.QLabel("Form Türü:"))
        self.cmb_tur = QtWidgets.QComboBox()
        self.cmb_tur.addItem("Form Ba (Mal/Hizmet Alımları)", "BA")
        self.cmb_tur.addItem("Form Bs (Mal/Hizmet Satışları)", "BS")
        top_bar.addWidget(self.cmb_tur)

        self.btn_hesapla = QtWidgets.QPushButton("🔍 Bildirimi Hazırla")
        self.btn_hesapla.setStyleSheet("background: #15803D; color: white; font-weight: bold; padding: 5px 12px; border-radius: 3px;")
        self.btn_hesapla.clicked.connect(self._hesapla)
        top_bar.addWidget(self.btn_hesapla)

        top_bar.addStretch(1)
        vbox.addLayout(top_bar)

        # Özet Bilgi Şeridi
        self.lbl_ozet = QtWidgets.QLabel("VUK 396 Haddi: 5.000 TL KDV Hariç")
        self.lbl_ozet.setStyleSheet("font-weight: bold; font-size: 11.5px; color: #1E3A8A; background: #EFF6FF; padding: 6px 10px; border-radius: 4px; border: 1px solid #BFDBFE;")
        vbox.addWidget(self.lbl_ozet)

        # Tablo
        self.tbl_babs = QtWidgets.QTableWidget(0, 5)
        self.tbl_babs.setHorizontalHeaderLabels([
            "Vergi / TC No", "Cari Ünvan", "Belge Sayısı", "KDV Hariç Tutar (TL)", "Mutabakat Durumu"
        ])
        self.tbl_babs.horizontalHeader().setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
        self.tbl_babs.setColumnWidth(0, 120)
        self.tbl_babs.setColumnWidth(2, 95)
        self.tbl_babs.setColumnWidth(3, 155)
        self.tbl_babs.setColumnWidth(4, 165)
        self.tbl_babs.setAlternatingRowColors(True)
        vbox.addWidget(self.tbl_babs, 1)

        # Alt Butonlar
        bot_bar = QtWidgets.QHBoxLayout()
        self.btn_mektup = QtWidgets.QPushButton("📄 Seçili Cari İçin Mutabakat Mektubu Yazdır")
        self.btn_mektup.clicked.connect(self._mektup_goster)
        bot_bar.addWidget(self.btn_mektup)

        bot_bar.addStretch(1)
        btn_kapat = QtWidgets.QPushButton("Kapat [Esc]")
        btn_kapat.clicked.connect(self.accept)
        bot_bar.addWidget(btn_kapat)
        vbox.addLayout(bot_bar)

    def _hesapla(self) -> None:
        yil = self.spn_yil.value()
        ay = int(self.cmb_ay.currentData())
        form_turu = str(self.cmb_tur.currentData())

        res = self.babs_svc.babs_hesapla(yil, ay, form_turu)
        satirlar = res["satirlar"]

        self.tbl_babs.setRowCount(0)
        for r_idx, s in enumerate(satirlar):
            self.tbl_babs.insertRow(r_idx)
            self.tbl_babs.setItem(r_idx, 0, QtWidgets.QTableWidgetItem(s["vergi_tc_no"]))
            self.tbl_babs.setItem(r_idx, 1, QtWidgets.QTableWidgetItem(s["unvan"]))
            self.tbl_babs.setItem(r_idx, 2, QtWidgets.QTableWidgetItem(str(s["belge_sayisi"])))
            self.tbl_babs.setItem(r_idx, 3, QtWidgets.QTableWidgetItem(f"{s['toplam_tutar']:,.2f} TL"))
            self.tbl_babs.setItem(r_idx, 4, QtWidgets.QTableWidgetItem("Bekliyor"))

        self.lbl_ozet.setText(
            f"Dönem: {res['donem']} | Toplam {len(satirlar)} Mükellef | "
            f"{res['toplam_belge']} Belge | Toplam Matrah: {res['toplam_matrah']:,.2f} TL"
        )

    def _mektup_goster(self) -> None:
        sel = self.tbl_babs.currentRow()
        if sel < 0:
            QtWidgets.QMessageBox.warning(self, "Uyarı", "Lütfen mutabakat mektubu oluşturmak için tablodan bir satır seçiniz.")
            return

        vkn = self.tbl_babs.item(sel, 0).text()
        unvan = self.tbl_babs.item(sel, 1).text()
        belge_sayisi = int(self.tbl_babs.item(sel, 2).text())
        tutar_str = self.tbl_babs.item(sel, 3).text().replace(" TL", "").replace(".", "").replace(",", ".")
        tutar = float(tutar_str)

        yil = self.spn_yil.value()
        ay = int(self.cmb_ay.currentData())
        form_turu = str(self.cmb_tur.currentData())

        mektup = self.babs_svc.mutabakat_mektubu_olustur(unvan, vkn, yil, ay, belge_sayisi, tutar, form_turu)

        dlg = QtWidgets.QDialog(self)
        dlg.setWindowTitle("Resmi Mutabakat Mektubu Önizleme")
        dlg.resize(600, 420)
        vl = QtWidgets.QVBoxLayout(dlg)
        txt = QtWidgets.QTextEdit()
        txt.setPlainText(mektup)
        txt.setReadOnly(True)
        txt.setFont(QtGui.QFont("Monospace", 10))
        vl.addWidget(txt)
        btn = QtWidgets.QPushButton("Kapat")
        btn.clicked.connect(dlg.accept)
        vl.addWidget(btn, 0, QtCore.Qt.AlignRight)
        dlg.exec_()
