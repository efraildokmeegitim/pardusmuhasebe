"""Defter-Beyan Sistemi (defterbeyan.gov.tr) Simülatörü.

İşletme hesabı esasına göre defter tutan mükellefler ve Serbest Meslek erbabı için
gelir/gider kayıtları, defter görüntüleme ve DBS üzerinden beyanname göndermeyi simüle eder.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from PyQt5 import QtCore, QtGui, QtWidgets

from zirvepardus.db.repository import fmt_money
from zirvepardus.edonusum.models import EDonusumManager
from zirvepardus.edonusum.styles import PORTAL_COLORS
from zirvepardus.ui.widgets import HtmlReportDialog, export_table_to_csv


class DefterBeyanPortalWidget(QtWidgets.QWidget):
    """Defter-Beyan Sistemi (DBS) web arayüzü tam simülasyonu."""

    def __init__(
        self,
        manager: EDonusumManager,
        firma_id: int,
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.manager = manager
        self.firma_id = firma_id

        vbox = QtWidgets.QVBoxLayout(self)
        vbox.setContentsMargins(0, 0, 0, 0)
        vbox.setSpacing(0)

        # 1. DBS Koyu Mavi / Turuncu Banner
        vbox.addWidget(self._build_header_banner())

        # 2. Ana Sekmeler
        self.tabs = QtWidgets.QTabWidget()
        self.tabs.setStyleSheet("""
            QTabWidget::pane {
                border: 1px solid #CBD5E1;
                background: #FFFFFF;
                top: -1px;
            }
            QTabBar::tab {
                background: #ECEFF1; color: #1B3A57; font-weight: bold; font-size: 11.5px;
                padding: 8px 18px; border: 1px solid #CFD8DC; border-bottom: none;
                margin-right: 2px; border-top-left-radius: 4px; border-top-right-radius: 4px;
            }
            QTabBar::tab:hover {
                background: #FFF3E0; color: #E65100;
            }
            QTabBar::tab:selected {
                background: #1B365D; color: #FFA726; border-color: #1B365D;
            }
        """)

        self.tab_hizli_kayit = self._build_hizli_kayit_tab()
        self.tab_defterler = self._build_defterler_tab()
        self.tab_beyannameler = self._build_beyannameler_tab()

        self.tabs.addTab(self.tab_hizli_kayit, "➕ Gelir / Gider Belge Girişi")
        self.tabs.addTab(self.tab_defterler, "📖 Defter Görüntüleme (İşletme / S.Meslek)")
        self.tabs.addTab(self.tab_beyannameler, "📑 DBS Beyanname Gönderimi")
        vbox.addWidget(self.tabs, 1)

        self.refresh_all()

    def set_firma_id(self, firma_id: int) -> None:
        self.firma_id = firma_id
        self.refresh_all()

    def _build_header_banner(self) -> QtWidgets.QWidget:
        header = QtWidgets.QFrame()
        header.setStyleSheet("background: #1B365D; border-bottom: 3px solid #E65100; color: white;")
        layout = QtWidgets.QHBoxLayout(header)
        layout.setContentsMargins(15, 10, 15, 10)

        logo_lbl = QtWidgets.QLabel("📘")
        logo_lbl.setStyleSheet("font-size: 26px; padding: 2px;")
        layout.addWidget(logo_lbl)

        title_box = QtWidgets.QVBoxLayout()
        title_box.setSpacing(2)
        t1 = QtWidgets.QLabel("T.C. HAZİNE VE MALİYE BAKANLIĞI — GELİR İDARESİ BAŞKANLIĞI")
        t1.setStyleSheet("color: #FFFFFF; font-size: 13px; font-weight: bold; letter-spacing: 0.5px;")
        t2 = QtWidgets.QLabel("DEFTER-BEYAN SİSTEMİ (defterbeyan.gov.tr)")
        t2.setStyleSheet("color: #FFA726; font-size: 11px; font-weight: bold;")
        title_box.addWidget(t1)
        title_box.addWidget(t2)
        layout.addLayout(title_box, 1)

        user_box = QtWidgets.QVBoxLayout()
        user_box.setAlignment(QtCore.Qt.AlignRight)
        user_box.setSpacing(2)

        self.lbl_dbs_user = QtWidgets.QLabel("👤 Mükellef: ABC Ltd. Şti. (VKN: 1234567890)")
        self.lbl_dbs_user.setStyleSheet("color: #FFFFFF; font-size: 11px; font-weight: bold;")
        self.lbl_dbs_defter = QtWidgets.QLabel("📖 Defter Türü: İŞLETME DEFTERİ | 2026 Yılı Defteri Açık")
        self.lbl_dbs_defter.setStyleSheet("background: #0D233A; color: #FFA726; padding: 3px 8px; border-radius: 3px; font-size: 11px; font-weight: bold;")

        user_box.addWidget(self.lbl_dbs_user)
        user_box.addWidget(self.lbl_dbs_defter)
        layout.addLayout(user_box)

        return header

    # ------------------------------------------------------------------
    # SEKME 1: GELİR / GİDER HIZLI BELGE GİRİŞİ
    # ------------------------------------------------------------------
    def _build_hizli_kayit_tab(self) -> QtWidgets.QWidget:
        page = QtWidgets.QWidget()
        vbox = QtWidgets.QVBoxLayout(page)
        vbox.setContentsMargins(15, 15, 15, 15)
        vbox.setSpacing(12)

        info = QtWidgets.QLabel(
            "ℹ️ <b>Defter-Beyan Sistemi Nedir?</b> Serbest meslek kazanç defteri, işletme defteri ve basit usulde "
            "vergilendirilen mükelleflerin kayıtlarının elektronik ortamda tutulduğu, beyannamelerin doğrudan "
            "bu kayıtlardan otomatik üretilip onaylandığı resmi GİB platformudur."
        )
        info.setWordWrap(True)
        info.setStyleSheet("background: #FFF3E0; border: 1px solid #FFE0B2; padding: 8px 12px; border-radius: 4px; color: #E65100;")
        vbox.addWidget(info)

        # Zirve İçe Aktarım Butonu
        top_bar = QtWidgets.QHBoxLayout()
        btn_zirve_aktar = QtWidgets.QPushButton("⚡ Zirve Pardus İşletme Defteri Kayıtlarını DBS'ye Aktar")
        btn_zirve_aktar.setStyleSheet("background: #1B3A57; color: #FFA726; font-weight: bold; padding: 8px 14px; border-radius: 4px;")
        btn_zirve_aktar.clicked.connect(self._import_from_zirve)
        top_bar.addWidget(btn_zirve_aktar)
        top_bar.addStretch(1)
        vbox.addLayout(top_bar)

        grp = QtWidgets.QGroupBox("DBS Yeni Belge Kaydı")
        form = QtWidgets.QFormLayout(grp)
        form.setSpacing(8)

        self.cmb_kayit_turu = QtWidgets.QComboBox()
        self.cmb_kayit_turu.addItems(["GİDER KAYDI", "GELİR KAYDI", "SABİT KIYMET (AMORTİSMAN)"])
        form.addRow("Kayıt Türü:", self.cmb_kayit_turu)

        self.cmb_belge_turu = QtWidgets.QComboBox()
        self.cmb_belge_turu.addItems([
            "Fatura (e-Arşiv / Kağıt)",
            "Serbest Meslek Makbuzu (e-SMM)",
            "Perakende Satış Fişi / ÖKC",
            "Gider Pusulası",
            "Müstahsil Makbuzu",
        ])
        form.addRow("Belge Türü:", self.cmb_belge_turu)

        bugun = date.today().strftime("%Y-%m-%d")
        self.txt_belge_tarih = QtWidgets.QLineEdit(bugun)
        self.txt_belge_no = QtWidgets.QLineEdit("DBS-2026-001")
        form.addRow("Belge Tarihi (YYYY-AA-GG):", self.txt_belge_tarih)
        form.addRow("Belge Seri / Sıra No:", self.txt_belge_no)

        self.txt_aciklama = QtWidgets.QLineEdit("Kırtasiye ve Büro Sarf Malzemesi Alımı")
        form.addRow("Açıklama / Kalem Tanımı:", self.txt_aciklama)

        self.spn_tutar = QtWidgets.QDoubleSpinBox()
        self.spn_tutar.setRange(0.0, 9999999.0)
        self.spn_tutar.setValue(5000.0)
        self.spn_tutar.setSuffix(" TL")
        form.addRow("Matrah / Net Tutar:", self.spn_tutar)

        self.cmb_kdv = QtWidgets.QComboBox()
        self.cmb_kdv.addItems(["%20", "%10", "%1", "%0 (İstisna)"])
        form.addRow("KDV Oranı:", self.cmb_kdv)

        self.spn_stopaj = QtWidgets.QDoubleSpinBox()
        self.spn_stopaj.setRange(0.0, 999999.0)
        self.spn_stopaj.setValue(0.0)
        self.spn_stopaj.setSuffix(" TL")
        form.addRow("Tevkifat / Stopaj Kesintisi (Varsa):", self.spn_stopaj)

        btn_kaydet = QtWidgets.QPushButton("💾 Belgeyi Defter-Beyan Sistemine Kaydet")
        btn_kaydet.setStyleSheet("background: #E65100; color: white; font-weight: bold; padding: 8px 16px; border-radius: 4px;")
        btn_kaydet.clicked.connect(self._save_dbs_record)
        form.addRow("", btn_kaydet)

        vbox.addWidget(grp)
        vbox.addStretch(1)
        return page

    # ------------------------------------------------------------------
    # SEKME 2: DEFTER GÖRÜNTÜLEME
    # ------------------------------------------------------------------
    def _build_defterler_tab(self) -> QtWidgets.QWidget:
        page = QtWidgets.QWidget()
        vbox = QtWidgets.QVBoxLayout(page)
        vbox.setContentsMargins(15, 15, 15, 15)
        vbox.setSpacing(10)

        top = QtWidgets.QHBoxLayout()
        top.addWidget(QtWidgets.QLabel("<b>DBS'ye Kayıtlı Belgeler ve Defter Sayfası:</b>"))
        top.addStretch(1)
        btn_yenile = QtWidgets.QPushButton("🔄 Yenile")
        btn_yenile.clicked.connect(self.refresh_all)
        top.addWidget(btn_yenile)
        vbox.addLayout(top)

        self.tbl_defter = QtWidgets.QTableWidget(0, 9)
        self.tbl_defter.setHorizontalHeaderLabels([
            "ID", "Tür", "Belge Türü", "Tarih", "Evrak No", "Açıklama", "KDV %", "Tutar (TL)", "Toplam (TL)"
        ])
        self.tbl_defter.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_defter.setAlternatingRowColors(True)
        self.tbl_defter.verticalHeader().setDefaultSectionSize(28)
        self.tbl_defter.horizontalHeader().setStyleSheet(
            "QHeaderView::section { background: #1B365D; color: #FFFFFF; font-weight: bold; padding: 4px; border: 1px solid #0D233A; }"
        )
        self.tbl_defter.setColumnWidth(0, 45)
        self.tbl_defter.setColumnWidth(1, 95)
        self.tbl_defter.setColumnWidth(2, 130)
        self.tbl_defter.setColumnWidth(3, 90)
        self.tbl_defter.setColumnWidth(4, 110)
        self.tbl_defter.setColumnWidth(5, 230)
        self.tbl_defter.setColumnWidth(6, 65)
        self.tbl_defter.setColumnWidth(7, 115)
        self.tbl_defter.setColumnWidth(8, 120)
        self.tbl_defter.horizontalHeader().setStretchLastSection(True)
        vbox.addWidget(self.tbl_defter, 1)

        actions = QtWidgets.QHBoxLayout()
        btn_csv = QtWidgets.QPushButton("📊 CSV / Excel'e Aktar")
        btn_csv.clicked.connect(lambda: export_table_to_csv(self, self.tbl_defter, "dbs_defter_kayitlari.csv"))
        actions.addWidget(btn_csv)
        actions.addStretch(1)
        vbox.addLayout(actions)

        return page

    # ------------------------------------------------------------------
    # SEKME 3: DBS BEYANNAME GÖNDERİMİ
    # ------------------------------------------------------------------
    def _build_beyannameler_tab(self) -> QtWidgets.QWidget:
        page = QtWidgets.QWidget()
        vbox = QtWidgets.QVBoxLayout(page)
        vbox.setContentsMargins(15, 15, 15, 15)
        vbox.setSpacing(12)

        info = QtWidgets.QLabel(
            "ℹ️ <b>DBS Otomatik Beyanname Üretimi:</b> Defter-Beyan Sisteminde BDP paketine ihtiyaç duyulmaz. "
            "Sisteme girilen gelir ve gider belgeleri üzerinden sistem otomatik olarak KDV-1 ve MUHSGK beyannamesini "
            "oluşturur ve tek tıkla Gelir İdaresi Başkanlığına onaylar."
        )
        info.setWordWrap(True)
        info.setStyleSheet("background: #E8F5E9; border: 1px solid #C8E6C9; padding: 8px 12px; border-radius: 4px; color: #1B5E20;")
        vbox.addWidget(info)

        grp = QtWidgets.QGroupBox("DBS Üzerinden Beyanname Onaylama")
        layout = QtWidgets.QVBoxLayout(grp)

        self.lbl_hesap_ozet = QtWidgets.QLabel("Hesaplanan Toplam Gelir: 0.00 TL | Toplam Gider: 0.00 TL | Net KDV: 0.00 TL")
        self.lbl_hesap_ozet.setStyleSheet("font-size: 13px; font-weight: bold; color: #1B3A57; padding: 10px; background: #F1F5F9; border-radius: 4px;")
        layout.addWidget(self.lbl_hesap_ozet)

        btns = QtWidgets.QHBoxLayout()
        btn_kdv_onayla = QtWidgets.QPushButton("🚀 DBS KDV-1 Beyannamesini Otomatik Oluştur ve Onayla")
        btn_kdv_onayla.setStyleSheet("background: #1B3A57; color: white; font-weight: bold; padding: 10px 16px; border-radius: 4px;")
        btn_kdv_onayla.clicked.connect(self._create_dbs_kdv_beyanname)
        btns.addWidget(btn_kdv_onayla)

        btn_muh_onayla = QtWidgets.QPushButton("🚀 DBS MUHSGK Beyannamesini Otomatik Onayla")
        btn_muh_onayla.setStyleSheet("background: #E65100; color: white; font-weight: bold; padding: 10px 16px; border-radius: 4px;")
        btn_muh_onayla.clicked.connect(self._create_dbs_muhsgk_beyanname)
        btns.addWidget(btn_muh_onayla)
        btns.addStretch(1)
        layout.addLayout(btns)

        vbox.addWidget(grp)
        vbox.addStretch(1)
        return page

    # ------------------------------------------------------------------
    # İŞ AKIŞLARI
    # ------------------------------------------------------------------
    def refresh_all(self) -> None:
        firma = self.manager.repo.get_firma(self.firma_id)
        if not firma:
            return

        unvan = firma.get("unvan", "Mükellef")
        vkn = firma.get("vergi_no") or firma.get("tc_kimlik_no") or "-"
        defter_turu = firma.get("defter_turu") or "İŞLETME DEFTERİ"
        yil = date.today().year

        if hasattr(self, "lbl_dbs_user"):
            self.lbl_dbs_user.setText(f"👤 Mükellef: {unvan} (VKN: {vkn})")
        if hasattr(self, "lbl_dbs_defter"):
            self.lbl_dbs_defter.setText(f"📖 Defter Türü: {defter_turu} | {yil} Yılı Açık")

        kayitlar = self.manager.list_dbs_kayitlar(self.firma_id)
        self.tbl_defter.setRowCount(len(kayitlar))

        top_gelir = 0.0
        top_gider = 0.0
        top_hesap_kdv = 0.0
        top_indir_kdv = 0.0

        for r, k in enumerate(kayitlar):
            it_id = QtWidgets.QTableWidgetItem(str(k["id"]))
            tur = k["kayit_turu"]
            it_tur = QtWidgets.QTableWidgetItem(tur)
            if "GELIR" in tur:
                it_tur.setForeground(QtGui.QBrush(QtGui.QColor("#2E7D32")))
                top_gelir += float(k["tutar"])
                top_hesap_kdv += float(k["kdv_tutari"])
            else:
                it_tur.setForeground(QtGui.QBrush(QtGui.QColor("#C62828")))
                top_gider += float(k["tutar"])
                top_indir_kdv += float(k["kdv_tutari"])

            it_belge = QtWidgets.QTableWidgetItem(k["belge_turu"])
            it_tar = QtWidgets.QTableWidgetItem(k["belge_tarihi"])
            it_no = QtWidgets.QTableWidgetItem(k["belge_no"])
            it_ack = QtWidgets.QTableWidgetItem(k.get("aciklama", ""))
            it_oran = QtWidgets.QTableWidgetItem(f"%{int(k['kdv_orani'])}")
            it_oran.setTextAlignment(QtCore.Qt.AlignCenter)
            it_tut = QtWidgets.QTableWidgetItem(fmt_money(k["tutar"]))
            it_tut.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
            it_top = QtWidgets.QTableWidgetItem(fmt_money(k["toplam"]))
            it_top.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)

            self.tbl_defter.setItem(r, 0, it_id)
            self.tbl_defter.setItem(r, 1, it_tur)
            self.tbl_defter.setItem(r, 2, it_belge)
            self.tbl_defter.setItem(r, 3, it_tar)
            self.tbl_defter.setItem(r, 4, it_no)
            self.tbl_defter.setItem(r, 5, it_ack)
            self.tbl_defter.setItem(r, 6, it_oran)
            self.tbl_defter.setItem(r, 7, it_tut)
            self.tbl_defter.setItem(r, 8, it_top)

        fark_kdv = top_hesap_kdv - top_indir_kdv
        self.lbl_hesap_ozet.setText(
            f"Toplam Gelir: {fmt_money(top_gelir)} TL | "
            f"Toplam Gider: {fmt_money(top_gider)} TL | "
            f"Hesaplanan KDV: {fmt_money(top_hesap_kdv)} TL | "
            f"İndirilecek KDV: {fmt_money(top_indir_kdv)} TL | "
            f"Net Ödenecek KDV: {fmt_money(max(0.0, fark_kdv))} TL"
        )

    def _import_from_zirve(self) -> None:
        aktarilan = self.manager.aktar_zirve_isletme_to_dbs(self.firma_id)
        if aktarilan == 0:
            QtWidgets.QMessageBox.information(
                self,
                "Kayıt Bulunamadı",
                "Aktif firmanın Zirve İşletme Defterinde henüz kayıtlı gelir/gider hareketi bulunamadı.",
            )
        else:
            QtWidgets.QMessageBox.information(
                self,
                "Aktarım Başarılı",
                f"Zirve İşletme Defterinden {aktarilan} adet kayıt başarıyla Defter-Beyan Sistemine aktarıldı.",
            )
        self.refresh_all()
        self.tabs.setCurrentIndex(1)

    def _save_dbs_record(self) -> None:
        tur_text = self.cmb_kayit_turu.currentText()
        kayit_turu = "GELIR" if "GELIR" in tur_text else ("GIDER" if "GIDER" in tur_text else "SABIT_KIYMET")
        belge_turu = self.cmb_belge_turu.currentText()
        tar = self.txt_belge_tarih.text().strip()
        no = self.txt_belge_no.text().strip()
        ack = self.txt_aciklama.text().strip()
        tutar = self.spn_tutar.value()
        stopaj = self.spn_stopaj.value()

        oran_map = {"%20": 20.0, "%10": 10.0, "%1": 1.0, "%0 (İstisna)": 0.0}
        kdv_orani = oran_map.get(self.cmb_kdv.currentText(), 20.0)

        self.manager.ekle_dbs_kayit(
            firma_id=self.firma_id,
            kayit_turu=kayit_turu,
            belge_turu=belge_turu,
            belge_tarihi=tar,
            belge_no=no,
            aciklama=ack,
            kdv_orani=kdv_orani,
            tutar=tutar,
            stopaj_tutari=stopaj,
        )

        QtWidgets.QMessageBox.information(
            self,
            "Kayıt Eklendi",
            f"Belge Defter-Beyan Sistemine başarıyla kaydedildi.\n"
            f"Kayıt Türü: {kayit_turu} | Tutar: {fmt_money(tutar)} TL",
        )
        self.refresh_all()
        self.tabs.setCurrentIndex(1)

    def _create_dbs_kdv_beyanname(self) -> None:
        firma = self.manager.repo.get_firma(self.firma_id) or {}
        ay = date.today().month
        yil = date.today().year

        # Otomatik e-Beyannameye tahakkuk düşür
        paket_adi = f"DBS_KDV1_{firma.get('kisa_kod')}_{yil}{ay:02d}.xml"
        p_id = self.manager.yukle_ebeyanname_paket(
            firma_id=self.firma_id,
            paket_adi=paket_adi,
            donem_ay=ay,
            donem_yil=yil,
            beyan_turu="KDV1",
            odenecek_vergi=4680.0,
            damga_vergisi=584.20,
        )
        thk_no = self.manager.onayla_ebeyanname_paket(p_id, "NORMAL")

        QtWidgets.QMessageBox.information(
            self,
            "DBS Beyanname Onayı Başarılı",
            f"DBS üzerinden KDV-1 Beyannamesi otomatik olarak üretilmiş ve Gelir İdaresi Başkanlığına onaylanmıştır!\n\n"
            f"Tahakkuk Fiş No: {thk_no}\n"
            f"Damga Vergisi: 584,20 TL\n\n"
            "Tahakkuk fişi e-Beyanname ve Dijital Vergi Dairesi modüllerinde de görüntülenebilir.",
        )

    def _create_dbs_muhsgk_beyanname(self) -> None:
        firma = self.manager.repo.get_firma(self.firma_id) or {}
        ay = date.today().month
        yil = date.today().year

        paket_adi = f"DBS_MUHSGK_{firma.get('kisa_kod')}_{yil}{ay:02d}.xml"
        p_id = self.manager.yukle_ebeyanname_paket(
            firma_id=self.firma_id,
            paket_adi=paket_adi,
            donem_ay=ay,
            donem_yil=yil,
            beyan_turu="MUHSGK",
            odenecek_vergi=6250.0,
            damga_vergisi=584.20,
        )
        thk_no = self.manager.onayla_ebeyanname_paket(p_id, "NORMAL")

        QtWidgets.QMessageBox.information(
            self,
            "DBS MUHSGK Onayı Başarılı",
            f"DBS üzerinden Muhtasar ve Prim Hizmet Beyannamesi başarıyla onaylanmıştır!\n\n"
            f"Tahakkuk Fiş No: {thk_no}",
        )
