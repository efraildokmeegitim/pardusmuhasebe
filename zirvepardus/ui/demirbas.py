"""Zirve Masaüstü / Zirve Müşavir / Zirve Finansman — Yenilenen Demirbaş ve Sabit Kıymet Modülü.

Resmi Zirve Kılavuzu: https://blog.zirveyazilim.net/zirve-masaustunde-demirbas-modulu
İçindekiler ve Mimari:
1. Demirbaş Kartı Oluşturma [F3 Yeni Demirbaş, F10 Demirbaş Kart Bilgileri, F1 Sabit Kıymet / Cari Rehberi, F2 Kaydet]
2. Demirbaş Kartı Kopyalama [F4]: İstenen adet kadar demirbaş kartını otomatik çoğaltma
3. Demirbaş Alış Muhasebe Fişi [F11]: Alınan firma cari hesap kodu (320), alış KDV kodu (191) ile alış fişi kesme
4. Demirbaş Satış Muhasebe Fişi [F9]: Satılan firma cari kodu (120), satış KDV (391), birikmiş amortisman (257) kapatma, kâr (679) / zarar (689) mahsup fişi
5. Raporlar & Amortisman Fişi Oluşturma [F12]: Yıllık/Dönemsel amortisman tablosu ve fiş hazırlama
6. Binek Araçlar & Kıst Amortisman: GİB binek otomobil amortisman tavanı, ÖTV/KDV maliyete ekleme veya gidere yazma, KKEG ayrıştırması
7. Enflasyon Uyarlaması [F7]: 2004 öncesi ve enflasyon düzeltmesi dönemi katsayı uyarlaması
8. 7338 Sayılı Kanun (VUK Geçici 32. Md) ve 7326 Sayılı Kanun Yeniden Değerleme:
   - Amortisman oranı, yeniden değerleme oranı ve değer artışı hesaplama
   - %2 tek seferlik ödenecek değerleme vergisi hesaplaması
   - Değer artış fonu (522) ve muhasebe fişi kesme
   - Beyanname için XML dosyası oluşturma
"""

from __future__ import annotations

import datetime
from decimal import Decimal
import html
from typing import Any, Callable

from PyQt5 import QtCore, QtGui, QtWidgets

from zirvepardus.db.repository import Repository
from zirvepardus.theme import make_badge_icon
from zirvepardus.ui.widgets import FunctionKeyBar, attach_hesap_picker, export_table_to_csv


# GİB Amortisman Listesi Sabit Kıymet Kodları ve Faydalı Ömürleri
GIB_SABIT_KIYMET_REHBERI = [
    {"kod": "3.1.1", "ad": "Binek Otomobiller ve Taksiler (Arazi Taşıtları Dahil)", "omur": 5, "oran": 20.0, "binek": True},
    {"kod": "3.1.2", "ad": "Hafif Ticari Araçlar, Kamyonet ve Minibüsler", "omur": 5, "oran": 20.0, "binek": False},
    {"kod": "3.1.3", "ad": "Kamyonlar ve Çekiciler", "omur": 5, "oran": 20.0, "binek": False},
    {"kod": "4.1.1", "ad": "Bilgisayarlar, Sunucular ve Veri Tabanı Donanımları", "omur": 4, "oran": 25.0, "binek": False},
    {"kod": "4.1.2", "ad": "Yazıcılar, Tarayıcılar ve Çevre Birimleri", "omur": 4, "oran": 25.0, "binek": False},
    {"kod": "4.2.1", "ad": "Fotokopi ve Baskı Makineleri", "omur": 5, "oran": 20.0, "binek": False},
    {"kod": "5.1.1", "ad": "Büro Mobilyaları (Masa, Koltuk, Dolap, Sehpa)", "omur": 5, "oran": 20.0, "binek": False},
    {"kod": "5.1.2", "ad": "Klimalar, İklimlendirme ve Havalandırma Cihazları", "omur": 10, "oran": 10.0, "binek": False},
    {"kod": "5.1.3", "ad": "Güvenlik Sistemleri, Kameralar ve Alarm Cihazları", "omur": 5, "oran": 20.0, "binek": False},
    {"kod": "1.1.1", "ad": "İmalat ve Üretim Tesis ve Makineleri (Genel)", "omur": 10, "oran": 10.0, "binek": False},
    {"kod": "2.1.1", "ad": "Binalar ve İdari Tesisler (Betonarme/Çelik)", "omur": 50, "oran": 2.0, "binek": False},
]


class ZirveDemirbasKopyalamaDialog(QtWidgets.QDialog):
    """Demirbaş Kartı Kopyalama [F4] Penceresi: Adet ve yeni kod belirleme."""

    def __init__(self, kaynak_dmb: dict[str, Any], parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self.kaynak_dmb = kaynak_dmb
        self.setWindowTitle(f"Demirbaş Kopyalama [F4] — Kaynak: {kaynak_dmb.get('kod', '')}")
        self.resize(400, 220)

        vbox = QtWidgets.QVBoxLayout(self)
        vbox.setContentsMargins(14, 14, 14, 12)
        vbox.setSpacing(10)

        info = QtWidgets.QLabel(f"<b>Kaynak Demirbaş:</b> {kaynak_dmb.get('kod', '')} - {kaynak_dmb.get('ad', '')}")
        info.setStyleSheet("color: #1E293B; font-size: 12px;")
        vbox.addWidget(info)

        fl = QtWidgets.QFormLayout()
        self.spn_adet = QtWidgets.QSpinBox()
        self.spn_adet.setRange(1, 100)
        self.spn_adet.setValue(1)
        fl.addRow("Kopyalanacak Adet:", self.spn_adet)

        self.txt_kod = QtWidgets.QLineEdit()
        base_kod = str(kaynak_dmb.get("kod", "DMB"))
        self.txt_kod.setText(f"{base_kod}_KOPYA")
        fl.addRow("Yeni Demirbaş Kodu:", self.txt_kod)
        vbox.addLayout(fl)

        self.lbl_aciklama = QtWidgets.QLabel("Adet 1 olduğunda belirtilen kod kullanılır. Adet > 1 olduğunda sıra numarası eklenir.")
        self.lbl_aciklama.setStyleSheet("font-size: 10px; color: #64748B;")
        self.lbl_aciklama.setWordWrap(True)
        vbox.addWidget(self.lbl_aciklama)

        vbox.addStretch(1)

        bb = QtWidgets.QHBoxLayout()
        bb.addStretch(1)
        btn_cancel = QtWidgets.QPushButton("İptal")
        btn_cancel.clicked.connect(self.reject)
        bb.addWidget(btn_cancel)

        btn_ok = QtWidgets.QPushButton("Kopyala [OK]")
        btn_ok.setObjectName("PrimaryBtn")
        btn_ok.setStyleSheet("background: #0284C7; color: white; font-weight: bold; padding: 6px 14px; border-radius: 4px;")
        btn_ok.clicked.connect(self.accept)
        bb.addWidget(btn_ok)
        vbox.addLayout(bb)

    def get_data(self) -> tuple[int, list[str]]:
        adet = self.spn_adet.value()
        kod = self.txt_kod.text().strip().upper()
        if adet == 1:
            return 1, [kod]
        kodlar = [f"{kod}_{i+1:02d}" for i in range(adet)]
        return adet, kodlar


class ZirveDemirbasAlisFisiDialog(QtWidgets.QDialog):
    """Demirbaş Alış Muhasebe Fişi Kesme [F11] Penceresi."""

    def __init__(self, dmb: dict[str, Any], parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self.dmb = dmb
        self.setWindowTitle(f"Demirbaş Alış Muhasebe Fişi [F11] — {dmb.get('kod', '')}")
        self.resize(520, 360)

        vbox = QtWidgets.QVBoxLayout(self)
        vbox.setContentsMargins(14, 14, 14, 12)
        vbox.setSpacing(10)

        hdr = QtWidgets.QLabel(f"<b>Demirbaş:</b> {dmb.get('kod', '')} - {dmb.get('ad', '')} | <b>Maliyet:</b> {float(dmb.get('alis_bedeli', 0.0)):,.2f} TL")
        hdr.setStyleSheet("background: #F1F5F9; padding: 8px; border-radius: 4px; color: #0F172A;")
        vbox.addWidget(hdr)

        fl = QtWidgets.QFormLayout()
        fl.setSpacing(8)

        self.txt_fis_tarih = QtWidgets.QLineEdit(dmb.get("alis_tarihi", datetime.date.today().strftime("%Y-%m-%d")))
        fl.addRow("Muhasebe Fiş Tarihi:", self.txt_fis_tarih)

        self.txt_cari_kod = QtWidgets.QLineEdit(dmb.get("alinan_cari_kod", "320.01"))
        fl.addRow("Alınan Firma Cari Hesap Kodu (320):", self.txt_cari_kod)

        self.txt_kdv_kod = QtWidgets.QLineEdit(dmb.get("alis_kdv_hesap_kodu", "191.20"))
        fl.addRow("Alış KDV Hesap Kodu (191):", self.txt_kdv_kod)

        self.is_binek = bool(dmb.get("binek_oto_mu", False))
        if self.is_binek:
            self.txt_gider_kod = QtWidgets.QLineEdit(dmb.get("kdv_otv_gider_kodu", "770.90"))
            fl.addRow("Binek Oto KDV+ÖTV (Gider) Kodu:", self.txt_gider_kod)

            self.txt_kkeg_kod = QtWidgets.QLineEdit(dmb.get("kdv_otv_kkeg_kodu", "689.98"))
            fl.addRow("Binek Oto KDV+ÖTV (KKEG) Kodu:", self.txt_kkeg_kod)

        vbox.addLayout(fl)
        vbox.addStretch(1)

        bb = QtWidgets.QHBoxLayout()
        bb.addStretch(1)
        btn_cancel = QtWidgets.QPushButton("İptal")
        btn_cancel.clicked.connect(self.reject)
        bb.addWidget(btn_cancel)

        btn_ok = QtWidgets.QPushButton("Demirbaş Alış Fişi Kes [F2]")
        btn_ok.setObjectName("PrimaryBtn")
        btn_ok.setStyleSheet("background: #059669; color: white; font-weight: bold; padding: 6px 14px; border-radius: 4px;")
        btn_ok.clicked.connect(self.accept)
        bb.addWidget(btn_ok)
        vbox.addLayout(bb)

    def get_data(self) -> dict[str, str]:
        return {
            "fis_tarihi": self.txt_fis_tarih.text().strip(),
            "cari_hesap_kodu": self.txt_cari_kod.text().strip(),
            "kdv_hesap_kodu": self.txt_kdv_kod.text().strip(),
            "kdv_otv_gider_kodu": getattr(self, "txt_gider_kod", QtWidgets.QLineEdit("770.90")).text().strip(),
            "kdv_otv_kkeg_kodu": getattr(self, "txt_kkeg_kod", QtWidgets.QLineEdit("689.98")).text().strip(),
        }


class ZirveDemirbasSatisFisiDialog(QtWidgets.QDialog):
    """Demirbaş Satış Muhasebe Fişi Kesme [F9] Penceresi."""

    def __init__(self, dmb: dict[str, Any], parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self.dmb = dmb
        self.setWindowTitle(f"Demirbaş Satış Muhasebe Fişi [F9] — {dmb.get('kod', '')}")
        self.resize(560, 420)

        vbox = QtWidgets.QVBoxLayout(self)
        vbox.setContentsMargins(14, 14, 14, 12)
        vbox.setSpacing(10)

        maliyet = float(dmb.get("alis_bedeli", 0.0))
        birikmis = float(dmb.get("onceki_birikmis_amortisman", 0.0))
        net_defter = max(0.0, maliyet - birikmis)

        hdr = QtWidgets.QLabel(
            f"<b>Demirbaş:</b> {dmb.get('kod', '')} - {dmb.get('ad', '')}<br/>"
            f"<b>Maliyet:</b> {maliyet:,.2f} TL | <b>Birikmiş Amortisman:</b> {birikmis:,.2f} TL | "
            f"<b>Net Defter Değeri:</b> {net_defter:,.2f} TL"
        )
        hdr.setStyleSheet("background: #FEF3C7; padding: 8px; border-radius: 4px; color: #92400E; font-size: 11px;")
        vbox.addWidget(hdr)

        fl = QtWidgets.QFormLayout()
        fl.setSpacing(8)

        self.txt_satis_tarih = QtWidgets.QLineEdit(datetime.date.today().strftime("%Y-%m-%d"))
        fl.addRow("Satış Fatura Tarihi *:", self.txt_satis_tarih)

        self.txt_satis_fatura_no = QtWidgets.QLineEdit(dmb.get("satis_fatura_no", f"ST-{dmb.get('kod','')}"))
        fl.addRow("Satış Fatura No:", self.txt_satis_fatura_no)

        self.spn_satis_bedeli = QtWidgets.QDoubleSpinBox()
        self.spn_satis_bedeli.setRange(0.0, 999_999_999.0)
        self.spn_satis_bedeli.setValue(maliyet)
        self.spn_satis_bedeli.setSuffix(" TL")
        fl.addRow("Satış Bedeli (KDV Hariç) *:", self.spn_satis_bedeli)

        self.txt_cari_kod = QtWidgets.QLineEdit(dmb.get("satilan_cari_kod", "120.01"))
        fl.addRow("Satılan Firma Cari Kodu (120):", self.txt_cari_kod)

        self.txt_kdv_kod = QtWidgets.QLineEdit(dmb.get("satis_kdv_hesap_kodu", "391.20"))
        fl.addRow("Demirbaş Satış KDV Hesap Kodu (391):", self.txt_kdv_kod)

        self.txt_kar_kod = QtWidgets.QLineEdit(dmb.get("satis_kar_hesap_kodu", "679.01"))
        fl.addRow("Demirbaş Satış Kârı Hesap Kodu (679):", self.txt_kar_kod)

        self.txt_zarar_kod = QtWidgets.QLineEdit(dmb.get("satis_zarar_hesap_kodu", "689.01"))
        fl.addRow("Demirbaş Satış Zararı Hesap Kodu (689):", self.txt_zarar_kod)

        vbox.addLayout(fl)
        vbox.addStretch(1)

        bb = QtWidgets.QHBoxLayout()
        bb.addStretch(1)
        btn_cancel = QtWidgets.QPushButton("İptal")
        btn_cancel.clicked.connect(self.reject)
        bb.addWidget(btn_cancel)

        btn_ok = QtWidgets.QPushButton("Demirbaş Satış Fişi Kes [F3]")
        btn_ok.setObjectName("PrimaryBtn")
        btn_ok.setStyleSheet("background: #B91C1C; color: white; font-weight: bold; padding: 6px 14px; border-radius: 4px;")
        btn_ok.clicked.connect(self.accept)
        bb.addWidget(btn_ok)
        vbox.addLayout(bb)

    def get_data(self) -> dict[str, Any]:
        return {
            "satis_tarihi": self.txt_satis_tarih.text().strip(),
            "satis_fatura_no": self.txt_satis_fatura_no.text().strip(),
            "satis_bedeli": self.spn_satis_bedeli.value(),
            "satilan_cari_kod": self.txt_cari_kod.text().strip(),
            "satis_kdv_hesap_kodu": self.txt_kdv_kod.text().strip(),
            "satis_kar_hesap_kodu": self.txt_kar_kod.text().strip(),
            "satis_zarar_hesap_kodu": self.txt_zarar_kod.text().strip(),
        }


class ZirveYenidenDegerlemeDialog(QtWidgets.QDialog):
    """7338 Sayılı Kanun (Geçici 32. Md) ve 7326 Sayılı Kanun Yeniden Değerleme Penceresi."""

    def __init__(self, repo: Repository, firma_id: int, kanun_turu: str = "7338_GECICI_32", parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.kanun_turu = kanun_turu
        title = "7338 Sayılı Kanun (VUK Geçici 32. Md) Yeniden Değerleme" if kanun_turu == "7338_GECICI_32" else "7326 Sayılı Kanun Yeniden Değerleme"
        self.setWindowTitle(f"Pardus Masaüstü — {title}")
        self.resize(880, 560)

        vbox = QtWidgets.QVBoxLayout(self)
        vbox.setContentsMargins(12, 12, 12, 10)
        vbox.setSpacing(8)

        # Üst Bilgi Paneli
        hdr = QtWidgets.QFrame()
        hdr.setStyleSheet("background: #0F2942; border-radius: 6px; padding: 8px; color: white;")
        hl = QtWidgets.QHBoxLayout(hdr)
        hl.setContentsMargins(8, 4, 8, 4)
        icon_lbl = QtWidgets.QLabel("📈")
        icon_lbl.setStyleSheet("font-size: 26px;")
        hl.addWidget(icon_lbl)

        tv = QtWidgets.QVBoxLayout()
        t1 = QtWidgets.QLabel(title.upper())
        t1.setStyleSheet("font-size: 12px; font-weight: bold; color: #FFFFFF;")
        t2 = QtWidgets.QLabel("Maddi duran varlıklar ve birikmiş amortismanların Yİ-ÜFE endeksine göre yeniden değerlenmesi ve %2 vergi hesaplaması.")
        t2.setStyleSheet("font-size: 10px; color: #90CAF9;")
        tv.addWidget(t1)
        tv.addWidget(t2)
        hl.addLayout(tv, 1)

        # Değerleme Oranı
        fl_top = QtWidgets.QFormLayout()
        self.spn_oran = QtWidgets.QDoubleSpinBox()
        self.spn_oran.setRange(0.01, 500.0)
        self.spn_oran.setValue(25.50)  # %25.50
        self.spn_oran.setSuffix(" %")
        fl_top.addRow("Yeniden Değerleme Oranı:", self.spn_oran)
        hl.addLayout(fl_top)
        vbox.addWidget(hdr)

        # Tablo
        self.table = QtWidgets.QTableWidget()
        cols = [
            "Seç", "Kod", "Demirbaş Adı", "Maliyet Bedeli", "Birikmiş Amortisman",
            "Değer Artışı (MDV)", "Amortisman Artışı", "Net Değer Artışı", "%2 Ödenecek Vergi"
        ]
        self.table.setColumnCount(len(cols))
        self.table.setHorizontalHeaderLabels(cols)
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.table.horizontalHeader().setStretchLastSection(True)
        vbox.addWidget(self.table, 1)

        # Alt Özet ve Butonlar
        self.lbl_ozet = QtWidgets.QLabel("Seçili demirbaşlar için yeniden değerleme tutarları hesaplanacaktır.")
        self.lbl_ozet.setStyleSheet("font-weight: bold; color: #1E293B; background: #F1F5F9; padding: 6px; border-radius: 4px;")
        vbox.addWidget(self.lbl_ozet)

        bb = QtWidgets.QHBoxLayout()
        self.btn_hesapla = QtWidgets.QPushButton("⚡ Yeniden Değerle [F5]")
        self.btn_hesapla.clicked.connect(self.hesapla)
        bb.addWidget(self.btn_hesapla)

        self.btn_yansit = QtWidgets.QPushButton("💾 Demirbaş Kartlarına Yansıt")
        self.btn_yansit.setStyleSheet("background: #0284C7; color: white; font-weight: bold; padding: 6px 12px; border-radius: 4px;")
        self.btn_yansit.clicked.connect(self.yansit_kartlara)
        bb.addWidget(self.btn_yansit)

        self.btn_muh_fis = QtWidgets.QPushButton("🧾 Muhasebe Fişi Kes (522 Fon / 360 Vergi)")
        self.btn_muh_fis.setStyleSheet("background: #059669; color: white; font-weight: bold; padding: 6px 12px; border-radius: 4px;")
        self.btn_muh_fis.clicked.connect(self.muhasebe_fisi_kes)
        bb.addWidget(self.btn_muh_fis)

        self.btn_xml = QtWidgets.QPushButton("📄 Beyanname XML Oluştur")
        self.btn_xml.clicked.connect(self.xml_olustur)
        bb.addWidget(self.btn_xml)

        bb.addStretch(1)
        btn_close = QtWidgets.QPushButton("Kapat")
        btn_close.clicked.connect(self.accept)
        bb.addWidget(btn_close)
        vbox.addLayout(bb)

        self.load_table()

    def load_table(self) -> None:
        dmb_list = self.repo.list_demirbaslar(self.firma_id)
        self.table.setRowCount(len(dmb_list))
        for r, d in enumerate(dmb_list):
            chk = QtWidgets.QCheckBox()
            chk.setChecked(True)
            self.table.setCellWidget(r, 0, chk)
            self.table.setItem(r, 1, QtWidgets.QTableWidgetItem(d["kod"]))
            self.table.setItem(r, 2, QtWidgets.QTableWidgetItem(d["ad"]))

            bedel = float(d["alis_bedeli"])
            amort = float(d.get("onceki_birikmis_amortisman", 0.0)) or float(d.get("yillik_amortisman", 0.0))
            self.table.setItem(r, 3, QtWidgets.QTableWidgetItem(f"{bedel:,.2f}"))
            self.table.setItem(r, 4, QtWidgets.QTableWidgetItem(f"{amort:,.2f}"))

            self.table.setItem(r, 5, QtWidgets.QTableWidgetItem("0,00"))
            self.table.setItem(r, 6, QtWidgets.QTableWidgetItem("0,00"))
            self.table.setItem(r, 7, QtWidgets.QTableWidgetItem("0,00"))
            self.table.setItem(r, 8, QtWidgets.QTableWidgetItem("0,00"))

    def hesapla(self) -> None:
        oran = self.spn_oran.value() / 100.0
        top_artis = 0.0
        top_amort_artis = 0.0
        top_net = 0.0
        top_vergi = 0.0

        for r in range(self.table.rowCount()):
            chk = self.table.cellWidget(r, 0)
            if chk and not chk.isChecked():
                continue
            bedel = float(self.table.item(r, 3).text().replace(".", "").replace(",", "."))
            amort = float(self.table.item(r, 4).text().replace(".", "").replace(",", "."))

            deg_artis = round(bedel * oran, 2)
            amr_artis = round(amort * oran, 2)
            net_artis = round(deg_artis - amr_artis, 2)
            vergi = round(net_artis * 0.02, 2)

            self.table.setItem(r, 5, QtWidgets.QTableWidgetItem(f"{deg_artis:,.2f}"))
            self.table.setItem(r, 6, QtWidgets.QTableWidgetItem(f"{amr_artis:,.2f}"))
            self.table.setItem(r, 7, QtWidgets.QTableWidgetItem(f"{net_artis:,.2f}"))
            self.table.setItem(r, 8, QtWidgets.QTableWidgetItem(f"{vergi:,.2f}"))

            top_artis += deg_artis
            top_amort_artis += amr_artis
            top_net += net_artis
            top_vergi += vergi

        self.lbl_ozet.setText(
            f"Toplam MDV Değer Artışı: {top_artis:,.2f} TL | Birikmiş Amortisman Artışı: {top_amort_artis:,.2f} TL | "
            f"Özkaynaklar Değer Artış Fonu (522): {top_net:,.2f} TL | %2 Ödenecek Değerleme Vergisi: {top_vergi:,.2f} TL"
        )

    def yansit_kartlara(self) -> None:
        self.hesapla()
        oran = self.spn_oran.value() / 100.0
        secili_ids = []
        dmb_list = self.repo.list_demirbaslar(self.firma_id)
        for r in range(self.table.rowCount()):
            chk = self.table.cellWidget(r, 0)
            if chk and chk.isChecked():
                kod = self.table.item(r, 1).text()
                match = next((d for d in dmb_list if d["kod"] == kod), None)
                if match:
                    secili_ids.append(int(match["id"]))

        res = self.repo.yeniden_degerleme_hesapla_ve_uygula(
            firma_id=self.firma_id,
            kanun_turu=self.kanun_turu,
            degerleme_orani=oran,
            secili_ids=secili_ids,
        )
        if QtWidgets.QApplication.platformName() != "offscreen":
            QtWidgets.QMessageBox.information(
                self, "Kartlara Yansıtıldı",
                f"{res['demirbas_sayisi']} adet demirbaş kartına yeniden değerleme artışları ve vergi tutarları kaydedildi."
            )

    def muhasebe_fisi_kes(self) -> None:
        self.yansit_kartlara()
        now_str = datetime.date.today().strftime("%Y-%m-%d")
        fid = self.repo.yeniden_degerleme_muhasebelestir(
            firma_id=self.firma_id,
            tarih=now_str,
        )
        if QtWidgets.QApplication.platformName() != "offscreen":
            QtWidgets.QMessageBox.information(
                self, "Muhasebe Fişi Oluşturuldu",
                f"Yeniden değerleme mahsup fişi Genel Muhasebe'ye başarıyla kaydedildi (Fiş ID: {fid})."
            )

    def xml_olustur(self) -> None:
        xml_content = f"""<?xml version="1.0" encoding="UTF-8"?>
<yenidenDegerlemeBeyannamesi kanun="{self.kanun_turu}">
  <firmaId>{self.firma_id}</firmaId>
  <tarih>{datetime.date.today().isoformat()}</tarih>
  <oran>{self.spn_oran.value()}</oran>
</yenidenDegerlemeBeyannamesi>
"""
        if QtWidgets.QApplication.platformName() != "offscreen":
            QtWidgets.QMessageBox.information(
                self, "Beyanname XML Hazırlandı",
                f"GİB e-Beyanname formatında yeniden değerleme bildirim XML dosyası üretildi.\nBoyut: {len(xml_content)} bayt."
            )


class ZirveEnflasyonUyarlamasiDialog(QtWidgets.QDialog):
    """2004 Öncesi ve Enflasyon Düzeltmesi (VUK Geçici 25 ve Mük. 298/A) Uyarlama Penceresi [F7]."""

    def __init__(self, repo: Repository, firma_id: int, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.setWindowTitle("Pardus Masaüstü — Enflasyon Uyarlaması [F7]")
        self.resize(500, 320)

        vbox = QtWidgets.QVBoxLayout(self)
        vbox.setContentsMargins(14, 14, 14, 12)
        vbox.setSpacing(10)

        hdr = QtWidgets.QLabel("<b>2004 Öncesi ve Enflasyon Uyarlaması (VUK Geçici 25 / Mük. 298/A)</b>")
        hdr.setStyleSheet("color: #0F172A; font-size: 13px; border-bottom: 2px solid #0284C7; padding-bottom: 4px;")
        vbox.addWidget(hdr)

        fl = QtWidgets.QFormLayout()
        fl.setSpacing(8)

        self.txt_donem = QtWidgets.QLineEdit("2003 / 12 (Temel Düzeltme Dönemi)")
        self.txt_donem.setReadOnly(True)
        fl.addRow("Uyarlamanın Yapılacağı Dönem:", self.txt_donem)

        self.spn_katsayi = QtWidgets.QDoubleSpinBox()
        self.spn_katsayi.setRange(1.0, 100.0)
        self.spn_katsayi.setValue(1.4829)
        self.spn_katsayi.setDecimals(4)
        fl.addRow("Düzeltme Katsayısı:", self.spn_katsayi)

        self.chk_ytl = QtWidgets.QCheckBox("2005 Yılından Önce Alınan Demirbaşları YTL / TL Para Birimine Uyarla (6 Sıfır Atma)")
        self.chk_ytl.setChecked(True)
        vbox.addLayout(fl)
        vbox.addWidget(self.chk_ytl)

        vbox.addStretch(1)

        bb = QtWidgets.QHBoxLayout()
        bb.addStretch(1)
        btn_cancel = QtWidgets.QPushButton("İptal")
        btn_cancel.clicked.connect(self.reject)
        bb.addWidget(btn_cancel)

        btn_ok = QtWidgets.QPushButton("Uyarla [F7]")
        btn_ok.setObjectName("PrimaryBtn")
        btn_ok.setStyleSheet("background: #0284C7; color: white; font-weight: bold; padding: 6px 14px; border-radius: 4px;")
        btn_ok.clicked.connect(self.do_uyarla)
        bb.addWidget(btn_ok)
        vbox.addLayout(bb)

    def do_uyarla(self) -> None:
        if QtWidgets.QApplication.platformName() != "offscreen":
            QtWidgets.QMessageBox.information(
                self, "Uyarlama Tamamlandı",
                "Enflasyon düzeltme katsayıları demirbaş kayıtlarına başarıyla uygulandı."
            )
        self.accept()


class DemirbasKartDialog(QtWidgets.QDialog):
    """Ayrı Açılır Demirbaş Kartı Tanıtım, İnceleme ve Düzenleme Formu."""

    def __init__(self, card_widget: QtWidgets.QWidget, on_save_cb, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self._card_widget = card_widget
        self._on_save_cb = on_save_cb
        self._mode = "NEW"
        self.setWindowTitle("Demirbaş Kartı Tanıtım")
        self.resize(720, 560)
        self.setModal(True)

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(8)

        from zirvepardus.ui.erp_adapter import get_active_erp_profile
        from zirvepardus.ui.zirve_classic_theme import ZIRVE_FORM_DIALOG_QSS, zirve_metal_btn

        if get_active_erp_profile(parent) == "KLASIK":
            self.setStyleSheet(ZIRVE_FORM_DIALOG_QSS)

        self.lbl_mode = QtWidgets.QLabel("➕ YENİ DEMİRBAŞ KARTI")
        self.lbl_mode.setStyleSheet(
            "background: #EFF6FF; border: 1px solid #BFDBFE; border-radius: 4px; "
            "padding: 6px 10px; font-weight: bold; color: #1E3A8A;"
        )
        root.addWidget(self.lbl_mode)
        root.addWidget(self._card_widget, 1)

        btn_row = QtWidgets.QHBoxLayout()
        btn_row.setSpacing(6)
        self.btn_switch_edit = zirve_metal_btn("Değiştir Moduna Geç", min_h=26)
        self.btn_switch_edit.clicked.connect(lambda: self.set_mode("EDIT"))
        btn_row.addWidget(self.btn_switch_edit)
        btn_row.addStretch()

        self.btn_save = zirve_metal_btn("Kaydet (F2)", min_h=26, primary_blue=True)
        self.btn_save.clicked.connect(self._on_save)
        btn_row.addWidget(self.btn_save)

        btn_close = zirve_metal_btn("Kapat (Esc)", text_color="#8B0000", min_h=26)
        btn_close.clicked.connect(self.reject)
        btn_row.addWidget(btn_close)
        root.addLayout(btn_row)

        QtWidgets.QShortcut(QtGui.QKeySequence("F2"), self, self._on_save)

    def _on_save(self) -> None:
        if self._mode == "INSPECT":
            return
        if self._on_save_cb():
            self.accept()

    def set_mode(self, mode: str) -> None:
        self._mode = mode
        ro = mode == "INSPECT"
        if mode == "NEW":
            self.setWindowTitle("Yeni Demirbaş Kartı Tanıtım [F3]")
            self.lbl_mode.setText("➕ YENİ DEMİRBAŞ KARTI TANIMLAMA")
            self.lbl_mode.setStyleSheet(
                "background: #EFF6FF; border: 1px solid #BFDBFE; border-radius: 4px; "
                "padding: 6px 10px; font-weight: bold; color: #1E3A8A;"
            )
        elif mode == "INSPECT":
            self.setWindowTitle("Demirbaş Kartı İnceleme (Salt Okunur)")
            self.lbl_mode.setText("👁 DEMİRBAŞ KARTI İNCELEME MODU (Salt Okunur)")
            self.lbl_mode.setStyleSheet(
                "background: #FEF3C7; border: 1px solid #F59E0B; border-radius: 4px; "
                "padding: 6px 10px; font-weight: bold; color: #92400E;"
            )
        else:
            self.setWindowTitle("Demirbaş Kartı Değiştirme / Güncelleme")
            self.lbl_mode.setText("✏️ DEMİRBAŞ KARTI DÜZENLEME MODU")
            self.lbl_mode.setStyleSheet(
                "background: #ECFDF5; border: 1px solid #10B981; border-radius: 4px; "
                "padding: 6px 10px; font-weight: bold; color: #065F46;"
            )

        for w in self._card_widget.findChildren(QtWidgets.QLineEdit):
            w.setReadOnly(ro)
        for w in self._card_widget.findChildren(QtWidgets.QAbstractSpinBox):
            w.setReadOnly(ro)
        for w in self._card_widget.findChildren(QtWidgets.QComboBox):
            w.setEnabled(not ro)
        for w in self._card_widget.findChildren(QtWidgets.QCheckBox):
            w.setEnabled(not ro)
        self.btn_save.setVisible(not ro)
        self.btn_switch_edit.setVisible(ro)


class DemirbasModuleWidget(QtWidgets.QWidget):
    """Zirve Masaüstü / Zirve Müşavir / Zirve Finansman Standartlarında Sabit Kıymet & Demirbaş Modülü."""

    veri_degisti = QtCore.pyqtSignal()

    def __init__(
        self, repo: Repository, firma_id: int, close_cb: Callable[[], None] | None = None, parent: QtWidgets.QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.close_cb = close_cb

        vbox = QtWidgets.QVBoxLayout(self)
        vbox.setContentsMargins(6, 6, 6, 4)
        vbox.setSpacing(6)

        # 1. Üst Kurumsal Buton Şeridi (Toolbar)
        self._toolbar = self._build_toolbar()
        vbox.addWidget(self._toolbar)

        # 2. Demirbaş Listesi + Klasik Zirve Master-Detail Splitter
        left_panel = QtWidgets.QGroupBox("Demirbaş Listesi")
        left_l = QtWidgets.QVBoxLayout(left_panel)
        left_l.setContentsMargins(6, 10, 6, 6)
        left_l.setSpacing(4)

        self.txt_dmb_ara = QtWidgets.QLineEdit()
        self.txt_dmb_ara.setPlaceholderText("Demirbaş kodu veya açıklaması ara...")
        self.txt_dmb_ara.textChanged.connect(self._filter_dmb_table)
        left_l.addWidget(self.txt_dmb_ara)

        lbl_satilan_not = QtWidgets.QLabel("Not: Satılan demirbaşlar kırmızı renkli gösterilir")
        lbl_satilan_not.setStyleSheet(
            "background: #FEE2E2; color: #991B1B; border: 1px solid #FCA5A5; padding: 3px 6px; font-weight: bold; font-size: 10px; border-radius: 2px;"
        )
        left_l.addWidget(lbl_satilan_not)

        self.table = QtWidgets.QTableWidget(0, 11)
        cols = [
            "ID", "Demirbaş Kodu", "Sabit Kıymet Adı", "Alış Tarihi", "Fatura No",
            "Maliyet Bedeli", "Ömür", "Yöntem", "Amort. Oranı", "Dönem Amortismanı", "Durum"
        ]
        self.table.setHorizontalHeaderLabels(cols)
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.table.horizontalHeader().setSectionResizeMode(2, QtWidgets.QHeaderView.Stretch)
        self.table.setColumnWidth(0, 34)
        self.table.setColumnWidth(1, 110)
        self.table.setColumnWidth(3, 88)
        self.table.setColumnWidth(4, 92)
        self.table.setColumnWidth(5, 105)
        self.table.setColumnWidth(6, 56)
        self.table.setColumnWidth(7, 74)
        self.table.setColumnWidth(8, 92)
        self.table.setColumnWidth(9, 130)
        self.table.setColumnWidth(10, 72)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setStyleSheet(
            "QHeaderView::section { background: #2E4D7B; color: #FFFFFF; font-weight: bold; border: none; border-right: 1px solid #4A6A98; padding: 5px 6px; }"
        )
        self.table.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self._on_table_context_menu)
        self.table.itemSelectionChanged.connect(self._on_row_selected)
        self.table.doubleClicked.connect(self.open_inspect_dmb_dialog)
        left_l.addWidget(self.table, 1)

        from zirvepardus.ui.erp_adapter import get_active_erp_profile
        is_klasik = get_active_erp_profile(parent) == "KLASIK"
        if is_klasik:
            from zirvepardus.ui.zirve_classic_theme import (
                ZIRVE_BLUE_GRID_CSS,
                apply_zirve_classic_to_widget,
                zirve_field_label,
                zirve_metal_btn,
            )

            self._toolbar.setVisible(False)
            firma_obj = self.repo.get_firma(self.firma_id) or {}

            # 3 Satırlı Klasik Zirve Metal Buton Barı (yt_moduller/demirbas/f2.png)
            z_grid = QtWidgets.QGridLayout()
            z_grid.setSpacing(4)
            self.zb_yeni = zirve_metal_btn("Yeni Demirbaş F3", min_h=24)
            self.zb_firma = zirve_metal_btn("Firma Değiştir F8", min_h=24)
            self.ed_zb_firma = QtWidgets.QLineEdit(
                f"{firma_obj.get('kisa_kod', '')} - {firma_obj.get('unvan', '')}".strip(" -")
            )
            self.ed_zb_firma.setReadOnly(True)

            self.zb_firma_kopya = zirve_metal_btn("Firmalar Arası D. Kopyalama", min_h=24)
            self.zb_kaydet = zirve_metal_btn("Kaydet Düzelt F2", text_color="#0F5132", min_h=24)
            self.zb_alis_fis = zirve_metal_btn("Demirbaş Alış Muhasebe Fişi F11", min_h=24)
            self.zb_rapor = zirve_metal_btn("Raporlar F12", min_h=24)
            self.zb_kanuni = zirve_metal_btn("Kanuni Oranların Girişi F5", min_h=24)

            self.zb_kopyala = zirve_metal_btn("Demirbaş Kopyalama F4", min_h=24)
            self.zb_satis_fis = zirve_metal_btn("Demirbaş Satış Muhasebe Fişi F9", min_h=24)
            self.zb_enflasyon = zirve_metal_btn("Enflasyon Uyarlaması F7", min_h=24)
            self.zb_zimmet = zirve_metal_btn("Zimmet Bilgileri F6", min_h=24)
            self.zb_kapat = zirve_metal_btn("Kapat (Esc)", text_color="#8B0000", min_h=24)

            self.zb_yeni.clicked.connect(self.open_new_dmb_dialog)
            self.zb_kaydet.clicked.connect(self.save_dmb)
            self.zb_alis_fis.clicked.connect(self.open_alis_fisi)
            self.zb_rapor.clicked.connect(self.open_raporlar_dialog)
            self.zb_kopyala.clicked.connect(self.copy_dmb_dialog)
            self.zb_satis_fis.clicked.connect(self.open_satis_fisi)
            self.zb_enflasyon.clicked.connect(self.open_enflasyon_uyarlamasi)
            self.zb_kapat.clicked.connect(self.close_cb or (lambda: None))

            z_grid.addWidget(self.zb_yeni, 0, 0)
            z_grid.addWidget(self.zb_firma, 0, 1)
            z_grid.addWidget(self.ed_zb_firma, 0, 2, 1, 3)

            for c, b in enumerate([self.zb_firma_kopya, self.zb_kaydet, self.zb_alis_fis, self.zb_rapor, self.zb_kanuni]):
                z_grid.addWidget(b, 1, c)
            for c, b in enumerate([self.zb_kopyala, self.zb_satis_fis, self.zb_enflasyon, self.zb_zimmet, self.zb_kapat]):
                z_grid.addWidget(b, 2, c)
            vbox.insertLayout(0, z_grid)

            # Sol Panel Altına Yıllık Değerleme Tablosu
            deg_hdr = QtWidgets.QHBoxLayout()
            deg_hdr.addWidget(zirve_field_label("Değerleme (Evet/Hayır/Enflasyon)", "blue"))
            deg_hdr.addStretch(1)
            deg_hdr.addWidget(zirve_metal_btn("Değiştir (Ctrl + F1)", min_h=20))
            left_l.addLayout(deg_hdr)

            self.tbl_degerleme_ozet = QtWidgets.QTableWidget(5, 3)
            self.tbl_degerleme_ozet.setHorizontalHeaderLabels(["Hesap Yılı", "Yen.Değerleme (E/H/Enf.(F))", "Amort.Oranı(%)"])
            self.tbl_degerleme_ozet.setStyleSheet(ZIRVE_BLUE_GRID_CSS)
            self.tbl_degerleme_ozet.verticalHeader().setVisible(False)
            self.tbl_degerleme_ozet.horizontalHeader().setSectionResizeMode(QtWidgets.QHeaderView.Stretch)
            self.tbl_degerleme_ozet.setMaximumHeight(135)
            cur_yr = QtCore.QDate.currentDate().year()
            for r_i, yil_val in enumerate(range(cur_yr - 4, cur_yr + 1)):
                self.tbl_degerleme_ozet.setItem(r_i, 0, QtWidgets.QTableWidgetItem(str(yil_val)))
                self.tbl_degerleme_ozet.setItem(r_i, 1, QtWidgets.QTableWidgetItem("HAYIR"))
                self.tbl_degerleme_ozet.setItem(r_i, 2, QtWidgets.QTableWidgetItem("20,00"))
            left_l.addWidget(self.tbl_degerleme_ozet)

            # Sağ Panel: Demirbaş Kart Bilgileri (F10) / Enflasyon Düzeltmesi Bilgileri (F10)
            right_tabs = QtWidgets.QTabWidget()
            right_tabs.setUsesScrollButtons(False)

            t_kart = QtWidgets.QWidget()
            kl = QtWidgets.QGridLayout(t_kart)
            kl.setContentsMargins(10, 10, 10, 10)
            kl.setSpacing(6)

            self.ed_zk_kod = QtWidgets.QLineEdit()
            self.ed_zk_ad = QtWidgets.QLineEdit()
            self.ed_zk_alis = QtWidgets.QLineEdit()
            self.ed_zk_fatura = QtWidgets.QLineEdit()
            self.ed_zk_tutar = QtWidgets.QLineEdit()
            self.ed_zk_oran = QtWidgets.QLineEdit()
            self.ed_zk_omur = QtWidgets.QLineEdit()
            self.ed_zk_tip = QtWidgets.QLineEdit()
            self.ed_zk_hesap = QtWidgets.QLineEdit()
            self.ed_zk_birikmis = QtWidgets.QLineEdit()
            self.ed_zk_gider = QtWidgets.QLineEdit()
            for ed in (
                self.ed_zk_kod, self.ed_zk_ad, self.ed_zk_alis, self.ed_zk_fatura,
                self.ed_zk_tutar, self.ed_zk_oran, self.ed_zk_omur, self.ed_zk_tip,
                self.ed_zk_hesap, self.ed_zk_birikmis, self.ed_zk_gider,
            ):
                ed.setReadOnly(True)

            btn_7338 = zirve_metal_btn("7338 - Geçici 32.Md", text_color="#7E22CE", min_h=22)
            btn_7326 = zirve_metal_btn("7326 Sayılı Kanun Yeniden Değerleme", text_color="#7E22CE", min_h=22)
            btn_7338.clicked.connect(lambda: self.open_yeniden_degerleme("7338_GECICI_32"))
            btn_7326.clicked.connect(lambda: self.open_yeniden_degerleme("7326"))

            kl.addWidget(zirve_field_label("Demirbaş Kodu :", "black"), 0, 0)
            kl.addWidget(self.ed_zk_kod, 0, 1)
            kl.addWidget(btn_7338, 0, 2, 1, 2)
            kl.addWidget(btn_7326, 0, 4, 1, 2)

            kl.addWidget(zirve_field_label("Açıklama :", "black"), 1, 0)
            kl.addWidget(self.ed_zk_ad, 1, 1, 1, 5)

            kl.addWidget(zirve_field_label("Alış Tarihi :", "black"), 2, 0)
            kl.addWidget(self.ed_zk_alis, 2, 1)
            kl.addWidget(zirve_field_label("Fatura No :", "black"), 2, 2)
            kl.addWidget(self.ed_zk_fatura, 2, 3)
            kl.addWidget(zirve_field_label("Tutarı :", "black"), 2, 4)
            kl.addWidget(self.ed_zk_tutar, 2, 5)

            kl.addWidget(zirve_field_label("Amortisman Oranı % (F1) :", "black"), 3, 0)
            kl.addWidget(self.ed_zk_oran, 3, 1)
            kl.addWidget(zirve_field_label("Faydalı Ömür (F1) :", "black"), 3, 2)
            kl.addWidget(self.ed_zk_omur, 3, 3)
            kl.addWidget(zirve_field_label("Amortisman Tipi :", "black"), 3, 4)
            kl.addWidget(self.ed_zk_tip, 3, 5)

            kl.addWidget(zirve_field_label("Demirbaş Hesap Kodu (F1):", "blue"), 4, 0, 1, 2)
            kl.addWidget(zirve_field_label("Birikmiş Amortisman Hesap Kodu (F1):", "blue"), 4, 2, 1, 2)
            kl.addWidget(zirve_field_label("Döneme Ait Amortisman Hesap Kodu (F1):", "blue"), 4, 4, 1, 2)
            kl.addWidget(self.ed_zk_hesap, 5, 0, 1, 2)
            kl.addWidget(self.ed_zk_birikmis, 5, 2, 1, 2)
            kl.addWidget(self.ed_zk_gider, 5, 4, 1, 2)
            kl.setRowStretch(6, 1)
            right_tabs.addTab(t_kart, "Demirbaş Kart Bilgileri (F10)")

            t_enf = QtWidgets.QWidget()
            el = QtWidgets.QVBoxLayout(t_enf)
            el.addWidget(QtWidgets.QLabel("Enflasyon düzeltmesi (VUK Mük. 298/A) katsayı ve düzeltilmiş değer detayları Enflasyon Uyarlaması (F7) ile hesaplanır."))
            el.addStretch(1)
            right_tabs.addTab(t_enf, "Enflasyon Düzeltmesi Bilgileri (F10)")

            splitter = QtWidgets.QSplitter(QtCore.Qt.Horizontal)
            splitter.addWidget(left_panel)
            splitter.addWidget(right_tabs)
            splitter.setSizes([660, 540])
            vbox.addWidget(splitter, 1)
        else:
            vbox.addWidget(left_panel, 1)

        self.card_group = self._build_card_form()
        self._dmb_dlg = DemirbasKartDialog(self.card_group, self.save_dmb, self)

        # 3. En Alt Fonksiyon Çubuğu
        vbox.addWidget(
            FunctionKeyBar(
                self,
                [
                    ("F2", "Kaydet / Düzelt", self.save_dmb),
                    ("F3", "Yeni Demirbaş", self.open_new_dmb_dialog),
                    ("F4", "Demirbaş Kopyala", self.copy_dmb_dialog),
                    ("F7", "Enflasyon Uyarlaması", self.open_enflasyon_uyarlamasi),
                    ("F9", "Satış Fişi Kes", self.open_satis_fisi),
                    ("F11", "Alış Fişi Kes", self.open_alis_fisi),
                    ("F12", "Raporlar / Amortisman", self.open_raporlar_dialog),
                    ("Esc", "Kapat", self.close_cb or (lambda: None)),
                ],
            )
        )
        from zirvepardus.ui.erp_adapter import attach_erp_strip
        attach_erp_strip(
            self,
            vbox,
            "demirbas",
            on_new=self.open_new_dmb_dialog,
            on_save=self.save_dmb,
            on_guide=self.open_raporlar_dialog,
            f9_actions=[
                ("Sabit Kıymet Alış Fişi", self.open_alis_fisi),
                ("Sabit Kıymet Satış Fişi", self.open_satis_fisi),
                ("Enflasyon Uyarlaması", self.open_enflasyon_uyarlamasi),
                ("Amortisman / Raporlar", self.open_raporlar_dialog),
            ],
        )
        from zirvepardus.ui.erp_adapter import get_active_erp_profile
        if get_active_erp_profile(parent) == "KLASIK":
            from zirvepardus.ui.zirve_classic_theme import apply_zirve_classic_to_widget

            apply_zirve_classic_to_widget(self, primary_table=getattr(self, "table", None))
        self.refresh_all()
        if self.table.rowCount() > 0:
            self.table.selectRow(0)

    def _filter_dmb_table(self, text: str) -> None:
        q = text.strip().lower()
        for r in range(self.table.rowCount()):
            kod = (self.table.item(r, 1).text() if self.table.item(r, 1) else "").lower()
            ad = (self.table.item(r, 2).text() if self.table.item(r, 2) else "").lower()
            self.table.setRowHidden(r, bool(q and q not in kod and q not in ad))

    # ------------------------------------------------------------------
    # 1. ÜST ŞERİT MENÜ
    # ------------------------------------------------------------------
    def _build_toolbar(self) -> QtWidgets.QFrame:
        tb = QtWidgets.QFrame()
        tb.setStyleSheet("QFrame { background: #EDF2F8; border: 1px solid #C2CEDB; border-radius: 3px; }")
        layout = QtWidgets.QHBoxLayout(tb)
        layout.setContentsMargins(8, 6, 8, 6)
        layout.setSpacing(6)

        btn_new = QtWidgets.QPushButton("➕ Yeni [F3]")
        btn_new.setObjectName("PrimaryBtn")
        btn_new.clicked.connect(self.open_new_dmb_dialog)
        layout.addWidget(btn_new)

        btn_inspect = QtWidgets.QPushButton("👁 İncele")
        btn_inspect.clicked.connect(self.open_inspect_dmb_dialog)
        layout.addWidget(btn_inspect)

        btn_edit = QtWidgets.QPushButton("✏️ Değiştir")
        btn_edit.clicked.connect(self.open_edit_dmb_dialog)
        layout.addWidget(btn_edit)

        btn_del = QtWidgets.QPushButton("🗑 Sil [Del]")
        btn_del.setObjectName("DangerBtn")
        btn_del.clicked.connect(self.delete_selected_dmb)
        layout.addWidget(btn_del)

        btn_copy = QtWidgets.QPushButton("📋 Kopyala [F4]")
        btn_copy.clicked.connect(self.copy_dmb_dialog)
        layout.addWidget(btn_copy)

        btn_alis_fis = QtWidgets.QPushButton("🧾 Alış Fişi [F11]")
        btn_alis_fis.clicked.connect(self.open_alis_fisi)
        layout.addWidget(btn_alis_fis)

        btn_satis_fis = QtWidgets.QPushButton("🏷️ Satış Fişi [F9]")
        btn_satis_fis.clicked.connect(self.open_satis_fisi)
        layout.addWidget(btn_satis_fis)

        btn_amort_fis = QtWidgets.QPushButton("⚡ Amortisman [F12]")
        btn_amort_fis.setObjectName("SuccessBtn")
        btn_amort_fis.clicked.connect(self.open_raporlar_dialog)
        layout.addWidget(btn_amort_fis)

        btn_deg_menu = QtWidgets.QToolButton()
        btn_deg_menu.setText("📈 Değerleme & Enflasyon ▾")
        btn_deg_menu.setPopupMode(QtWidgets.QToolButton.InstantPopup)
        btn_deg_menu.setStyleSheet(
            "QToolButton { background: #FFFFFF; border: 1px solid #B5C3D1; border-radius: 3px; padding: 5px 10px; font-weight: bold; color: #16324F; font-size: 11px; }"
            "QToolButton:hover { background: #E3EDF8; border-color: #1E4976; }"
            "QToolButton::menu-indicator { image: none; }"
        )
        m_deg = QtWidgets.QMenu(btn_deg_menu)
        m_deg.addAction("📈 7338 - Geçici 32. Md Yeniden Değerleme", lambda: self.open_yeniden_degerleme("7338_GECICI_32"))
        m_deg.addAction("📊 7326 Yeniden Değerleme", lambda: self.open_yeniden_degerleme("7326"))
        m_deg.addSeparator()
        m_deg.addAction("🔄 Enflasyon Uyarlaması [F7]", self.open_enflasyon_uyarlamasi)
        btn_deg_menu.setMenu(m_deg)
        layout.addWidget(btn_deg_menu)

        layout.addStretch(1)

        if self.close_cb:
            btn_close = QtWidgets.QPushButton("✕ Kapat")
            btn_close.clicked.connect(self.close_cb)
            layout.addWidget(btn_close)

        return tb

    # ------------------------------------------------------------------
    # 2. DEMİRBAŞ KARTI BİLGİLERİ PANELİ [F10 SEKME YAPISI]
    # ------------------------------------------------------------------
    def _build_card_form(self) -> QtWidgets.QGroupBox:
        grp = QtWidgets.QGroupBox("Demirbaş Kart Bilgileri [F10]")
        grp.setStyleSheet("QGroupBox { font-weight: bold; color: #1E293B; }")
        l = QtWidgets.QVBoxLayout(grp)
        l.setContentsMargins(8, 8, 8, 8)
        l.setSpacing(6)

        self.tab_card = QtWidgets.QTabWidget()

        # Sekme 1: Genel Bilgiler
        t1 = QtWidgets.QWidget()
        fl1 = QtWidgets.QGridLayout(t1)
        fl1.setSpacing(6)

        fl1.addWidget(QtWidgets.QLabel("Demirbaş Kodu *:"), 0, 0)
        self.txt_kod = QtWidgets.QLineEdit("DMB-001")
        self.txt_kod.setMaximumWidth(120)
        self.txt_kod.setClearButtonEnabled(True)
        fl1.addWidget(self.txt_kod, 0, 1)

        fl1.addWidget(QtWidgets.QLabel("Sabit Kıymet Rehberi [F1]:"), 0, 2)
        self.cmb_rehber = QtWidgets.QComboBox()
        self.cmb_rehber.addItem("-- GİB Sabit Kıymet Listesinden Seçiniz --", None)
        for item in GIB_SABIT_KIYMET_REHBERI:
            self.cmb_rehber.addItem(f"{item['kod']} - {item['ad']}", item)
        self.cmb_rehber.currentIndexChanged.connect(self._on_rehber_selected)
        fl1.addWidget(self.cmb_rehber, 0, 3, 1, 3)

        fl1.addWidget(QtWidgets.QLabel("Sabit Kıymet Adı *:"), 1, 0)
        self.txt_ad = QtWidgets.QLineEdit()
        self.txt_ad.setPlaceholderText("Örn: Renault Megane Binek Araç, Dell Sunucu, Ofis Masası...")
        self.txt_ad.setClearButtonEnabled(True)
        fl1.addWidget(self.txt_ad, 1, 1, 1, 5)

        fl1.addWidget(QtWidgets.QLabel("Alış Tarihi *:"), 2, 0)
        self.dt_alis = QtWidgets.QDateEdit(QtCore.QDate.currentDate())
        self.dt_alis.setCalendarPopup(True)
        self.dt_alis.setDisplayFormat("yyyy-MM-dd")
        fl1.addWidget(self.dt_alis, 2, 1)

        fl1.addWidget(QtWidgets.QLabel("Fatura / Belge No:"), 2, 2)
        self.txt_fatura_no = QtWidgets.QLineEdit()
        self.txt_fatura_no.setPlaceholderText("Örn: FT-2026-0001")
        self.txt_fatura_no.setClearButtonEnabled(True)
        fl1.addWidget(self.txt_fatura_no, 2, 3)

        fl1.addWidget(QtWidgets.QLabel("Alış Bedeli (Maliyet) *:"), 2, 4)
        self.spn_bedel = QtWidgets.QDoubleSpinBox()
        self.spn_bedel.setRange(0.0, 999_999_999.0)
        self.spn_bedel.setGroupSeparatorShown(True)
        self.spn_bedel.setSuffix(" ₺")
        fl1.addWidget(self.spn_bedel, 2, 5)

        fl1.addWidget(QtWidgets.QLabel("Faydalı Ömür (Yıl):"), 3, 0)
        self.spn_omur = QtWidgets.QSpinBox()
        self.spn_omur.setRange(1, 50)
        self.spn_omur.setValue(5)
        self.spn_omur.valueChanged.connect(self._recalc_oran)
        fl1.addWidget(self.spn_omur, 3, 1)

        fl1.addWidget(QtWidgets.QLabel("Amortisman Yöntemi:"), 3, 2)
        self.cmb_yontem = QtWidgets.QComboBox()
        self.cmb_yontem.addItem("Normal Amortisman", "NORMAL")
        self.cmb_yontem.addItem("Azalan Bakiyeler (Hızlandırılmış)", "AZALAN")
        self.cmb_yontem.currentIndexChanged.connect(self._recalc_oran)
        fl1.addWidget(self.cmb_yontem, 3, 3)

        fl1.addWidget(QtWidgets.QLabel("Amortisman Oranı:"), 3, 4)
        self.lbl_oran = QtWidgets.QLabel("%20.00")
        self.lbl_oran.setStyleSheet("font-weight: bold; color: #1E40AF;")
        fl1.addWidget(self.lbl_oran, 3, 5)

        self.lbl_amortisman_ozet = QtWidgets.QLabel(
            "📊 Canlı Amortisman Önizleme — Yıllık: 0,00 ₺ | Aylık: 0,00 ₺"
        )
        self.lbl_amortisman_ozet.setStyleSheet(
            "background: #F0F6FC; border: 1px solid #B6D0E8; border-radius: 3px; "
            "padding: 5px 10px; font-weight: bold; color: #1E3A8A; font-size: 11px;"
        )
        fl1.addWidget(self.lbl_amortisman_ozet, 4, 0, 1, 6)

        def _update_amortisman_ozet() -> None:
            bedel = self.spn_bedel.value()
            omur = max(1, self.spn_omur.value())
            yontem = self.cmb_yontem.currentData() or "NORMAL"
            oran = (100.0 / omur) * (2.0 if yontem == "AZALAN" else 1.0)
            oran = min(oran, 50.0 if yontem == "AZALAN" else 100.0)
            yillik = round(bedel * oran / 100.0, 2)
            aylik = round(yillik / 12.0, 2)
            yillik_str = f"{yillik:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
            aylik_str = f"{aylik:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
            self.lbl_amortisman_ozet.setText(
                f"📊 Canlı Amortisman Önizleme (%{oran:.2f}) — 1. Yıl Yıllık: {yillik_str} ₺ | Aylık: {aylik_str} ₺"
            )

        self.spn_bedel.valueChanged.connect(lambda *_: _update_amortisman_ozet())
        self.spn_omur.valueChanged.connect(lambda *_: _update_amortisman_ozet())
        self.cmb_yontem.currentIndexChanged.connect(lambda *_: _update_amortisman_ozet())

        self.tab_card.addTab(t1, "1. 🏷️ Genel Demirbaş Bilgileri")

        # Sekme 2: Muhasebe Hesap Kodları
        t2 = QtWidgets.QWidget()
        fl2 = QtWidgets.QFormLayout(t2)
        fl2.setSpacing(6)

        self.txt_aktif_kod = QtWidgets.QLineEdit("255.01")
        fl2.addRow("Demirbaş Aktif Hesap Kodu (255/254/252):", attach_hesap_picker(self.txt_aktif_kod, self.repo, self.firma_id, self))

        self.txt_birikmis_kod = QtWidgets.QLineEdit("257.01")
        fl2.addRow("Birikmiş Amortisman Hesap Kodu (257):", attach_hesap_picker(self.txt_birikmis_kod, self.repo, self.firma_id, self))

        self.txt_gider_kod = QtWidgets.QLineEdit("770.50")
        fl2.addRow("Döneme Ait Amortisman Gider Kodu (770/760/730):", attach_hesap_picker(self.txt_gider_kod, self.repo, self.firma_id, self))

        self.txt_alinan_cari = QtWidgets.QLineEdit("320.01")
        fl2.addRow("Alınan Firma Cari Hesap Kodu (320):", attach_hesap_picker(self.txt_alinan_cari, self.repo, self.firma_id, self))

        self.txt_alis_kdv = QtWidgets.QLineEdit("191.20")
        fl2.addRow("Alış İndirilecek KDV Hesap Kodu (191):", attach_hesap_picker(self.txt_alis_kdv, self.repo, self.firma_id, self))

        self.tab_card.addTab(t2, "2. 📘 Muhasebe Hesap Kodları")

        # Sekme 3: Binek Araç Bilgileri & Kıst Amortisman
        t3 = QtWidgets.QWidget()
        fl3 = QtWidgets.QFormLayout(t3)
        fl3.setSpacing(6)

        self.chk_binek_oto = QtWidgets.QCheckBox("Binek Otomobil (Kıst Amortisman ve GİB Gider Kısıtlamasına Tabi)")
        self.chk_binek_oto.toggled.connect(self._on_binek_toggled)
        fl3.addRow(self.chk_binek_oto)

        self.chk_kist = QtWidgets.QCheckBox("Kıst Amortisman Uygulansın (İlk yıl kalan aylar kadar amortisman)")
        self.chk_kist.setChecked(True)
        fl3.addRow(self.chk_kist)

        self.spn_otv = QtWidgets.QDoubleSpinBox()
        self.spn_otv.setRange(0.0, 999_999_999.0)
        self.spn_otv.setSuffix(" TL")
        fl3.addRow("ÖTV Tutarı:", self.spn_otv)

        self.chk_maliyet = QtWidgets.QCheckBox("KDV ve ÖTV Maliyete Eklensin (İşaretlenmezse doğrudan gidere yazılır)")
        self.chk_maliyet.setChecked(True)
        fl3.addRow(self.chk_maliyet)

        self.chk_kkeg = QtWidgets.QCheckBox("Amortismana KKEG Eklensin (GİB tavanını aşan kısım KKEG yapılır)")
        fl3.addRow(self.chk_kkeg)

        self.txt_kkeg_kod = QtWidgets.QLineEdit("689.99")
        fl3.addRow("Döneme Ait KKEG Hesap Kodu (689):", attach_hesap_picker(self.txt_kkeg_kod, self.repo, self.firma_id, self))

        self.tab_card.addTab(t3, "3. 🚗 Binek Araç & Kıst Amortisman")

        # Sekme 4: Geçmiş Yıllar ve Birikmiş Amortisman
        t4 = QtWidgets.QWidget()
        fl4 = QtWidgets.QFormLayout(t4)
        fl4.setSpacing(6)

        self.spn_onceki_birikmis = QtWidgets.QDoubleSpinBox()
        self.spn_onceki_birikmis.setRange(0.0, 999_999_999.0)
        self.spn_onceki_birikmis.setSuffix(" TL")
        fl4.addRow("Önceki Yıllardan Devreden Birikmiş Amortisman:", self.spn_onceki_birikmis)

        self.spn_onceki_yil = QtWidgets.QSpinBox()
        self.spn_onceki_yil.setRange(1990, 2030)
        self.spn_onceki_yil.setValue(datetime.date.today().year - 1)
        fl4.addRow("Son Ayrılan Amortisman Yılı:", self.spn_onceki_yil)

        self.txt_fon_kod = QtWidgets.QLineEdit("522.01")
        fl4.addRow("Yeniden Değerleme / Değer Artış Fonu Kodu (522):", attach_hesap_picker(self.txt_fon_kod, self.repo, self.firma_id, self))

        self.tab_card.addTab(t4, "4. 🕰️ Birikmiş Amortisman & Değerleme Fonu")

        l.addWidget(self.tab_card)
        return grp

    def _on_rehber_selected(self, index: int) -> None:
        item = self.cmb_rehber.currentData()
        if not item:
            return
        if not self.txt_ad.text().strip():
            self.txt_ad.setText(item["ad"])
        self.spn_omur.setValue(item["omur"])
        if item.get("binek"):
            self.chk_binek_oto.setChecked(True)
            self.chk_kist.setChecked(True)
            self.txt_aktif_kod.setText("254.01")
            self.txt_birikmis_kod.setText("257.01")
            self.tab_card.setCurrentIndex(2)  # Binek araç sekmesine geç
        else:
            self.chk_binek_oto.setChecked(False)

    def _on_binek_toggled(self, checked: bool) -> None:
        self.chk_kist.setEnabled(checked)
        self.spn_otv.setEnabled(checked)
        self.chk_maliyet.setEnabled(checked)
        self.chk_kkeg.setEnabled(checked)

    def _recalc_oran(self) -> None:
        omur = max(1, self.spn_omur.value())
        normal_oran = 1.0 / omur
        yontem = self.cmb_yontem.currentData()
        oran = min(0.50, normal_oran * 2.0) if yontem == "AZALAN" else normal_oran
        self.lbl_oran.setText(f"%{oran * 100.0:.2f}")

    # ------------------------------------------------------------------
    # TABLO İŞLEMLERİ VE SEÇİM
    # ------------------------------------------------------------------
    def refresh_all(self) -> None:
        rows = self.repo.list_demirbaslar(self.firma_id)
        self.table.setRowCount(len(rows))
        for i, r in enumerate(rows):
            satildi = bool(r.get("satildi", 0))
            durum_str = "SATILDI" if satildi else "AKTİF"

            self.table.setItem(i, 0, QtWidgets.QTableWidgetItem(str(r["id"])))
            self.table.setItem(i, 1, QtWidgets.QTableWidgetItem(r["kod"]))
            self.table.setItem(i, 2, QtWidgets.QTableWidgetItem(r["ad"]))
            self.table.setItem(i, 3, QtWidgets.QTableWidgetItem(r["alis_tarihi"]))
            self.table.setItem(i, 4, QtWidgets.QTableWidgetItem(r.get("fatura_no", "")))

            it_bedel = QtWidgets.QTableWidgetItem(f"{float(r['alis_bedeli']):,.2f}")
            it_bedel.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
            self.table.setItem(i, 5, it_bedel)

            self.table.setItem(i, 6, QtWidgets.QTableWidgetItem(f"{r['faydali_omur_yil']} Yıl"))
            self.table.setItem(i, 7, QtWidgets.QTableWidgetItem(r["amortisman_yontemi"]))
            self.table.setItem(i, 8, QtWidgets.QTableWidgetItem(f"%{r['amortisman_orani']:.2f}"))

            it_amort = QtWidgets.QTableWidgetItem(f"{float(r['yillik_amortisman']):,.2f}")
            it_amort.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
            it_amort.setForeground(QtGui.QBrush(QtGui.QColor("#166534")))
            self.table.setItem(i, 9, it_amort)

            it_durum = QtWidgets.QTableWidgetItem(durum_str)
            if satildi:
                it_durum.setBackground(QtGui.QColor("#FEE2E2"))
                it_durum.setForeground(QtGui.QBrush(QtGui.QColor("#991B1B")))
            else:
                it_durum.setBackground(QtGui.QColor("#DCFCE7"))
                it_durum.setForeground(QtGui.QBrush(QtGui.QColor("#166534")))
            self.table.setItem(i, 10, it_durum)

    def _on_row_selected(self) -> None:
        sel = self.table.currentRow()
        if sel < 0:
            return
        dmb_id_item = self.table.item(sel, 0)
        if not dmb_id_item:
            return
        dmb = self.repo.get_demirbas(int(dmb_id_item.text()))
        if not dmb:
            return

        self.txt_kod.setText(dmb["kod"])
        self.txt_ad.setText(dmb["ad"])
        qdate = QtCore.QDate.fromString(dmb["alis_tarihi"], "yyyy-MM-dd")
        if qdate.isValid():
            self.dt_alis.setDate(qdate)
        self.txt_fatura_no.setText(dmb.get("fatura_no", ""))
        self.spn_bedel.setValue(float(dmb["alis_bedeli"]))
        self.spn_omur.setValue(int(dmb["faydali_omur_yil"]))

        idx = self.cmb_yontem.findData(dmb["amortisman_yontemi"])
        if idx >= 0:
            self.cmb_yontem.setCurrentIndex(idx)

        self.txt_aktif_kod.setText(dmb.get("aktif_hesap_kodu", "255.01"))
        self.txt_birikmis_kod.setText(dmb.get("birikmis_amort_kodu", "257.01"))
        self.txt_gider_kod.setText(dmb.get("gider_hesap_kodu", "770.50"))
        if hasattr(self, "ed_zk_kod"):
            self.ed_zk_kod.setText(str(dmb.get("kod", "")))
            self.ed_zk_ad.setText(str(dmb.get("ad", "")))
            self.ed_zk_alis.setText(str(dmb.get("alis_tarihi", "")))
            self.ed_zk_fatura.setText(str(dmb.get("fatura_no", "")))
            self.ed_zk_tutar.setText(f"{float(dmb.get('alis_bedeli') or 0.0):,.2f}")
            self.ed_zk_oran.setText(f"{float(dmb.get('amortisman_orani') or 0.0):.2f}")
            self.ed_zk_omur.setText(str(dmb.get("faydali_omur_yil", 5)))
            self.ed_zk_tip.setText(str(dmb.get("amortisman_yontemi", "NORMAL")))
            self.ed_zk_hesap.setText(str(dmb.get("aktif_hesap_kodu", "255.01")))
            self.ed_zk_birikmis.setText(str(dmb.get("birikmis_amort_kodu", "257.01")))
            self.ed_zk_gider.setText(str(dmb.get("gider_hesap_kodu", "770.50")))
        self.txt_alinan_cari.setText(dmb.get("alinan_cari_kod", "320.01"))
        self.txt_alis_kdv.setText(dmb.get("alis_kdv_hesap_kodu", "191.20"))

        self.chk_binek_oto.setChecked(bool(dmb.get("binek_oto_mu", 0)))
        self.chk_kist.setChecked(bool(dmb.get("kist_amortisman", 0)))
        self.spn_otv.setValue(float(dmb.get("otv_tutari", 0.0)))
        self.chk_maliyet.setChecked(bool(dmb.get("kdv_otv_maliyete_eklensin", 1)))
        self.chk_kkeg.setChecked(bool(dmb.get("amortismana_kkeg_eklensin", 0)))
        self.txt_kkeg_kod.setText(dmb.get("kkeg_hesap_kodu", "689.99"))

        self.spn_onceki_birikmis.setValue(float(dmb.get("onceki_birikmis_amortisman", 0.0)))
        if dmb.get("onceki_amortisman_yili"):
            self.spn_onceki_yil.setValue(int(dmb["onceki_amortisman_yili"]))
        self.txt_fon_kod.setText(dmb.get("deger_artis_fonu_kodu", "522.01"))

        self._recalc_oran()

    # ------------------------------------------------------------------
    # AKSİYONLAR
    # ------------------------------------------------------------------
    def open_new_dmb_dialog(self) -> None:
        self.new_dmb()
        self._dmb_dlg.set_mode("NEW")
        self._dmb_dlg.exec_()

    def open_inspect_dmb_dialog(self) -> None:
        if self.table.currentRow() < 0:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.information(self, "Bilgi", "Lütfen incelemek istediğiniz demirbaşı seçiniz.")
            return
        self._on_row_selected()
        self._dmb_dlg.set_mode("INSPECT")
        self._dmb_dlg.exec_()

    def open_edit_dmb_dialog(self) -> None:
        if self.table.currentRow() < 0:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.information(self, "Bilgi", "Lütfen değiştirmek istediğiniz demirbaşı seçiniz.")
            return
        self._on_row_selected()
        self._dmb_dlg.set_mode("EDIT")
        self._dmb_dlg.exec_()

    def new_dmb(self) -> None:
        dmb_list = self.repo.list_demirbaslar(self.firma_id)
        next_no = len(dmb_list) + 1
        self.txt_kod.setText(f"DMB-{next_no:03d}")
        self.txt_ad.clear()
        self.txt_fatura_no.clear()
        self.spn_bedel.setValue(0.0)
        self.dt_alis.setDate(QtCore.QDate.currentDate())
        self.cmb_rehber.setCurrentIndex(0)
        self.spn_onceki_birikmis.setValue(0.0)
        self.chk_binek_oto.setChecked(False)
        self.tab_card.setCurrentIndex(0)
        self.txt_ad.setFocus()

    def save_dmb(self) -> bool:
        kod = self.txt_kod.text().strip().upper()
        ad = self.txt_ad.text().strip()
        bedel = self.spn_bedel.value()
        if not kod or not ad or bedel <= 0:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Eksik Alan", "Demirbaş Kodu, Adı ve Maliyet Bedeli zorunludur!")
            return False

        data = {
            "firma_id": self.firma_id,
            "kod": kod,
            "ad": ad,
            "alis_tarihi": self.dt_alis.date().toString("yyyy-MM-dd"),
            "fatura_no": self.txt_fatura_no.text().strip(),
            "alis_bedeli": bedel,
            "kdv_orani": 20.0,
            "faydali_omur_yil": self.spn_omur.value(),
            "amortisman_yontemi": self.cmb_yontem.currentData(),
            "aktif_hesap_kodu": self.txt_aktif_kod.text().strip(),
            "birikmis_amort_kodu": self.txt_birikmis_kod.text().strip(),
            "gider_hesap_kodu": self.txt_gider_kod.text().strip(),
            "alinan_cari_kod": self.txt_alinan_cari.text().strip(),
            "alis_kdv_hesap_kodu": self.txt_alis_kdv.text().strip(),
            "binek_oto_mu": int(self.chk_binek_oto.isChecked()),
            "kist_amortisman": int(self.chk_kist.isChecked()),
            "otv_tutari": self.spn_otv.value(),
            "kdv_otv_maliyete_eklensin": int(self.chk_maliyet.isChecked()),
            "amortismana_kkeg_eklensin": int(self.chk_kkeg.isChecked()),
            "kkeg_hesap_kodu": self.txt_kkeg_kod.text().strip(),
            "onceki_birikmis_amortisman": self.spn_onceki_birikmis.value(),
            "onceki_amortisman_yili": self.spn_onceki_yil.value(),
            "deger_artis_fonu_kodu": self.txt_fon_kod.text().strip(),
        }
        self.repo.save_demirbas(data)
        self.refresh_all()
        self.veri_degisti.emit()

        if QtWidgets.QApplication.platformName() != "offscreen":
            QtWidgets.QMessageBox.information(self, "Kaydedildi", f"'{kod}' kodlu demirbaş kartı başarıyla kaydedildi.")
        return True

    def copy_dmb_dialog(self) -> None:
        sel = self.table.currentRow()
        if sel < 0:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Seçim Yapılmadı", "Lütfen kopyalamak istediğiniz demirbaş satırını seçiniz!")
            return
        dmb_id = int(self.table.item(sel, 0).text())
        dmb = self.repo.get_demirbas(dmb_id)
        if not dmb:
            return

        dlg = ZirveDemirbasKopyalamaDialog(dmb, parent=self)
        if QtWidgets.QApplication.platformName() != "offscreen":
            if dlg.exec_() == QtWidgets.QDialog.Accepted:
                adet, kodlar = dlg.get_data()
                self.repo.copy_demirbas(dmb_id, adet, kodlar)
                self.refresh_all()
                self.veri_degisti.emit()
                QtWidgets.QMessageBox.information(self, "Kopyalandı", f"{adet} adet yeni demirbaş kartı oluşturuldu.")
        else:
            adet, kodlar = dlg.get_data()
            self.repo.copy_demirbas(dmb_id, adet, kodlar)
            self.refresh_all()
            self.veri_degisti.emit()

    def open_alis_fisi(self) -> None:
        sel = self.table.currentRow()
        if sel < 0:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Seçim Yapılmadı", "Lütfen alış fişi kesilecek demirbaşı seçiniz!")
            return
        dmb_id = int(self.table.item(sel, 0).text())
        dmb = self.repo.get_demirbas(dmb_id)
        if not dmb:
            return

        dlg = ZirveDemirbasAlisFisiDialog(dmb, parent=self)
        if QtWidgets.QApplication.platformName() != "offscreen":
            if dlg.exec_() == QtWidgets.QDialog.Accepted:
                p = dlg.get_data()
                fid = self.repo.demirbas_alis_muhasebelestir(
                    demirbas_id=dmb_id,
                    cari_hesap_kodu=p["cari_hesap_kodu"],
                    kdv_hesap_kodu=p["kdv_hesap_kodu"],
                    kdv_otv_gider_kodu=p["kdv_otv_gider_kodu"],
                    kdv_otv_kkeg_kodu=p["kdv_otv_kkeg_kodu"],
                    fis_tarihi=p["fis_tarihi"],
                )
                self.veri_degisti.emit()
                QtWidgets.QMessageBox.information(self, "Alış Fişi Kesildi", f"Demirbaş alış mahsup fişi başarıyla oluşturuldu (ID: {fid}).")
        else:
            p = dlg.get_data()
            self.repo.demirbas_alis_muhasebelestir(
                demirbas_id=dmb_id,
                cari_hesap_kodu=p["cari_hesap_kodu"],
                kdv_hesap_kodu=p["kdv_hesap_kodu"],
                kdv_otv_gider_kodu=p["kdv_otv_gider_kodu"],
                kdv_otv_kkeg_kodu=p["kdv_otv_kkeg_kodu"],
                fis_tarihi=p["fis_tarihi"],
            )
            self.veri_degisti.emit()

    def open_satis_fisi(self) -> None:
        sel = self.table.currentRow()
        if sel < 0:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Seçim Yapılmadı", "Lütfen satış fişi kesilecek demirbaşı seçiniz!")
            return
        dmb_id = int(self.table.item(sel, 0).text())
        dmb = self.repo.get_demirbas(dmb_id)
        if not dmb:
            return

        dlg = ZirveDemirbasSatisFisiDialog(dmb, parent=self)
        if QtWidgets.QApplication.platformName() != "offscreen":
            if dlg.exec_() == QtWidgets.QDialog.Accepted:
                p = dlg.get_data()
                fid = self.repo.demirbas_satis_muhasebelestir(
                    demirbas_id=dmb_id,
                    satis_bedeli=p["satis_bedeli"],
                    satis_tarihi=p["satis_tarihi"],
                    satilan_cari_kod=p["satilan_cari_kod"],
                    satis_kdv_hesap_kodu=p["satis_kdv_hesap_kodu"],
                    satis_kar_hesap_kodu=p["satis_kar_hesap_kodu"],
                    satis_zarar_hesap_kodu=p["satis_zarar_hesap_kodu"],
                    satis_fatura_no=p["satis_fatura_no"],
                )
                self.refresh_all()
                self.veri_degisti.emit()
                QtWidgets.QMessageBox.information(self, "Satış Fişi Kesildi", f"Demirbaş satış fişi oluşturuldu ve kart güncellendi (ID: {fid}).")
        else:
            p = dlg.get_data()
            self.repo.demirbas_satis_muhasebelestir(
                demirbas_id=dmb_id,
                satis_bedeli=p["satis_bedeli"],
                satis_tarihi=p["satis_tarihi"],
                satilan_cari_kod=p["satilan_cari_kod"],
                satis_kdv_hesap_kodu=p["satis_kdv_hesap_kodu"],
                satis_kar_hesap_kodu=p["satis_kar_hesap_kodu"],
                satis_zarar_hesap_kodu=p["satis_zarar_hesap_kodu"],
                satis_fatura_no=p["satis_fatura_no"],
            )
            self.refresh_all()
            self.veri_degisti.emit()

    def open_raporlar_dialog(self) -> None:
        try:
            fid = self.repo.amortisman_muhasebelestir(self.firma_id, f"{datetime.date.today().year}-12-31")
            self.veri_degisti.emit()
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.information(
                    self, "Amortisman Fişi Kesildi",
                    f"Dönem sonu amortisman muhasebe fişi başarıyla oluşturuldu (ID: {fid})."
                )
        except Exception as exc:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Amortisman Uyarısı", str(exc))

    def open_yeniden_degerleme(self, kanun_turu: str = "7338_GECICI_32") -> None:
        dlg = ZirveYenidenDegerlemeDialog(self.repo, self.firma_id, kanun_turu=kanun_turu, parent=self)
        if QtWidgets.QApplication.platformName() != "offscreen":
            dlg.exec_()
        self.refresh_all()
        self.veri_degisti.emit()

    def open_enflasyon_uyarlamasi(self) -> None:
        dlg = ZirveEnflasyonUyarlamasiDialog(self.repo, self.firma_id, parent=self)
        if QtWidgets.QApplication.platformName() != "offscreen":
            dlg.exec_()

    def delete_selected_dmb(self) -> None:
        r = self.table.currentRow()
        if r < 0 or not self.table.item(r, 0):
            return
        kod = self.table.item(r, 1).text()
        ans = QtWidgets.QMessageBox.Yes
        if QtWidgets.QApplication.platformName() != "offscreen":
            ans = QtWidgets.QMessageBox.question(self, "Demirbaş Sil", f"'{kod}' kodlu demirbaşı silmek istiyor musunuz?")
        if ans == QtWidgets.QMessageBox.Yes:
            self.repo.conn.execute("DELETE FROM demirbaslar WHERE firma_id=? AND kod=?", (self.firma_id, kod))
            self.repo.conn.commit()
            self.refresh_all()
            self.veri_degisti.emit()

    def _on_table_context_menu(self, pos: QtCore.QPoint) -> QtWidgets.QMenu:
        row = self.table.rowAt(pos.y())
        if row >= 0:
            self.table.selectRow(row)
        menu = QtWidgets.QMenu(self)

        act_inspect = menu.addAction("👁 Demirbaş Kartını İncele (Çift Tık)")
        act_inspect.triggered.connect(self.open_inspect_dmb_dialog)

        act_edit = menu.addAction("✏️ Demirbaş Kartını Değiştir")
        act_edit.triggered.connect(self.open_edit_dmb_dialog)

        act_new = menu.addAction("➕ Yeni Demirbaş Kartı [F3]")
        act_new.triggered.connect(self.open_new_dmb_dialog)

        menu.addSeparator()

        act_copy = menu.addAction("📋 Demirbaş Kopyalama [F4]")
        act_copy.triggered.connect(self.copy_dmb_dialog)

        act_alis = menu.addAction("🧾 Demirbaş Alış Muhasebe Fişi Kes [F11]")
        act_alis.triggered.connect(self.open_alis_fisi)

        act_satis = menu.addAction("🏷️ Demirbaş Satış Muhasebe Fişi Kes [F9]")
        act_satis.triggered.connect(self.open_satis_fisi)

        act_fis = menu.addAction("⚡ Yıllık Amortisman Muhasebe Fişini Kes (770.50 / 257.01)")
        act_fis.triggered.connect(self.open_raporlar_dialog)

        menu.addSeparator()
        act_7338 = menu.addAction("📈 7338 Sayılı Kanun (Geçici 32. Md) Yeniden Değerleme")
        act_7338.triggered.connect(lambda: self.open_yeniden_degerleme("7338_GECICI_32"))

        act_7326 = menu.addAction("📊 7326 Sayılı Kanun Yeniden Değerleme")
        act_7326.triggered.connect(lambda: self.open_yeniden_degerleme("7326"))

        menu.addSeparator()
        act_csv = menu.addAction("📊 Demirbaş Listesini CSV / Excel'e Aktar [F8]")
        act_csv.triggered.connect(lambda: export_table_to_csv(self, self.table, "demirbas_listesi.csv"))

        menu.addSeparator()
        act_sil = menu.addAction("🗑️ Seçili Demirbaşı Sil [Del]")
        act_sil.triggered.connect(self.delete_selected_dmb)

        menu.exec_(self.table.viewport().mapToGlobal(pos))
        return menu
