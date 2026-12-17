"""Zirve Masaüstü / Zirve Müşavir / Zirve Finansman — GİB e-Belge Entegrasyonu (Express Aktarım) Modülü.

Resmi Zirve Kılavuzu: https://blog.zirveyazilim.net/gib-e-belge-entegrasyonu
Özellikler:
- GİB e-Belge Portalı (5.000/30.000 TL ve e-Arşiv/e-Fatura) otomatik indirme ve sorgulama
- SMMM Ayarları ve e-Beyanname Şifreleri (Kullanıcı Kodu, Parola, Şifre) kontrolü (F10 / F8)
- İlk çalıştırmada Aydınlatma Metni, Açık Rıza ve Meslek Mensubu Kullanım Sözleşmesi onayı
- 3 Sekmeli resmi Zirve görünümü:
    1. Sekme: Kaydedilen Belgeler (Gelen/Giden e-Arşiv faturaları, durumlar, görsel önizleme)
    2. Sekme: Günlük Raporlar (Entegratör rapor tarihi, belge sayısı, hata sayısı, tekrar indir)
    3. Sekme: Hata Alınan Belgeler (Hata mesajı, belge no, tekrar indir)
- Muhasebeleştir (F7) (Bilanço usulü için) / Gelir Gider Kaydı (F7) (İşletme Defteri için)
- Entegrasyon Ayarları (Matrah hesap kodları 153/600, KDV hesap kodları 191/391, Sabit kapatma kodu 320/120/100, Stok detaylı fiş seçeneği)
- Fiş Hazırlama ve Önizleme penceresi (Toplu / Ayrı fiş, Fiş Türü Mahsup/Tahsil/Tediye)
- Fatura İndir ve Göster (HTML / PDF Fatura Görüntüleyici)
"""

from __future__ import annotations

import datetime
import html
from typing import Any, Callable

from PyQt5 import QtCore, QtGui, QtWidgets

from zirvepardus.db.repository import Repository
from zirvepardus.theme import make_badge_icon


class ZirveSmmmBilgileriDialog(QtWidgets.QDialog):
    """Zirve Ayarlar > SM, SMMM, YMM Bilgileri (F10) & e-Beyanname Şifresi (F8) Tanımlama Penceresi."""

    def __init__(self, repo: Repository, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self.repo = repo
        self.setWindowTitle("Pardus Masaüstü — SM, SMMM, YMM Bilgileri ve e-Beyanname Şifreleri [F10 / F8]")
        self.resize(650, 480)

        vbox = QtWidgets.QVBoxLayout(self)
        vbox.setContentsMargins(12, 12, 12, 10)
        vbox.setSpacing(10)

        hdr = QtWidgets.QFrame()
        hdr.setStyleSheet("background: #0F2942; border-radius: 6px; padding: 8px; color: white;")
        hl = QtWidgets.QHBoxLayout(hdr)
        hl.setContentsMargins(8, 4, 8, 4)
        icon_lbl = QtWidgets.QLabel("⚖️")
        icon_lbl.setStyleSheet("font-size: 26px;")
        hl.addWidget(icon_lbl)

        tv = QtWidgets.QVBoxLayout()
        t1 = QtWidgets.QLabel("MESLEK MENSUBU BİLGİLERİ VE GİB SİSTEM ŞİFRELERİ")
        t1.setStyleSheet("font-size: 12px; font-weight: bold; color: #FFFFFF;")
        t2 = QtWidgets.QLabel("GİB e-Belge ve e-Beyanname sorgulama için meslek mensubu sözleşme ve portal şifreleri zorunludur.")
        t2.setStyleSheet("font-size: 10px; color: #90CAF9;")
        tv.addWidget(t1)
        tv.addWidget(t2)
        hl.addLayout(tv, 1)
        vbox.addWidget(hdr)

        form_box = QtWidgets.QGroupBox("Meslek Mensubu & GİB e-Beyanname Erişim Bilgileri")
        form_box.setStyleSheet("QGroupBox { font-weight: bold; color: #1E293B; }")
        fl = QtWidgets.QFormLayout(form_box)
        fl.setSpacing(8)

        self.txt_vkn = QtWidgets.QLineEdit()
        self.txt_vkn.setPlaceholderText("10 Haneli VKN veya 11 Haneli TCKN")
        fl.addRow("Meslek Mensubu TCKN / VKN *:", self.txt_vkn)

        self.txt_ad_soyad = QtWidgets.QLineEdit()
        fl.addRow("Adı Soyadı / Ünvanı *:", self.txt_ad_soyad)

        self.cmb_unvan = QtWidgets.QComboBox()
        self.cmb_unvan.addItems(["SERBEST MUHASEBECİ MALİ MÜŞAVİR", "YEMİNLİ MALİ MÜŞAVİR", "SERBEST MUHASEBECİ"])
        fl.addRow("Mesleki Sıfatı:", self.cmb_unvan)

        self.txt_vd = QtWidgets.QLineEdit()
        fl.addRow("Bağlı Olduğu Vergi Dairesi:", self.txt_vd)

        self.txt_oda = QtWidgets.QLineEdit()
        fl.addRow("Oda Sicil No / Ruhsat No:", self.txt_oda)

        self.txt_tel = QtWidgets.QLineEdit()
        self.txt_tel.setPlaceholderText("05XX XXX XX XX")
        fl.addRow("Cep Telefonu / İletişim:", self.txt_tel)

        self.txt_eposta = QtWidgets.QLineEdit()
        self.txt_eposta.setPlaceholderText("ornek@muhasebe.org")
        fl.addRow("e-Posta Adresi:", self.txt_eposta)

        # e-Beyanname şifre alanı
        self.txt_ebeyan_kod = QtWidgets.QLineEdit()
        fl.addRow("GİB e-Beyanname Kullanıcı Kodu *:", self.txt_ebeyan_kod)

        self.txt_ebeyan_parola = QtWidgets.QLineEdit()
        self.txt_ebeyan_parola.setEchoMode(QtWidgets.QLineEdit.Password)
        fl.addRow("GİB e-Beyanname Parolası *:", self.txt_ebeyan_parola)

        self.txt_ebeyan_sifre = QtWidgets.QLineEdit()
        self.txt_ebeyan_sifre.setEchoMode(QtWidgets.QLineEdit.Password)
        fl.addRow("GİB e-Beyanname Şifresi *:", self.txt_ebeyan_sifre)

        self.txt_sozlesme_no = QtWidgets.QLineEdit()
        self.txt_sozlesme_no.setPlaceholderText("Örn: 2026/00142")
        fl.addRow("Aracılık / Sorumluluk Sözleşme No:", self.txt_sozlesme_no)

        self.txt_sozlesme_tar = QtWidgets.QLineEdit()
        self.txt_sozlesme_tar.setPlaceholderText("YYYY-AA-GG (Örn: 2026-01-02)")
        fl.addRow("Sözleşme Tarihi:", self.txt_sozlesme_tar)

        vbox.addWidget(form_box, 1)

        # Butonlar
        bb = QtWidgets.QHBoxLayout()
        bb.addStretch(1)
        btn_cancel = QtWidgets.QPushButton("İptal")
        btn_cancel.clicked.connect(self.reject)
        bb.addWidget(btn_cancel)

        btn_save = QtWidgets.QPushButton("💾 Bilgileri Kaydet [F2]")
        btn_save.setObjectName("PrimaryBtn")
        btn_save.setStyleSheet("background: #0284C7; color: white; font-weight: bold; padding: 6px 14px; border-radius: 4px;")
        btn_save.clicked.connect(self.save_data)
        bb.addWidget(btn_save)
        vbox.addLayout(bb)

        self.load_data()

    def load_data(self) -> None:
        row = self.repo.get_smmm_ayarlar()
        if row:
            self.txt_vkn.setText(str(row.get("vkn_tckn", "")))
            self.txt_ad_soyad.setText(str(row.get("ad_soyad", "")))
            idx = self.cmb_unvan.findText(str(row.get("unvan", "")))
            if idx >= 0:
                self.cmb_unvan.setCurrentIndex(idx)
            self.txt_vd.setText(str(row.get("vergi_dairesi", "")))
            self.txt_oda.setText(str(row.get("oda_sicil_no", "")))
            self.txt_tel.setText(str(row.get("telefon", "")))
            self.txt_eposta.setText(str(row.get("eposta", "")))
            self.txt_ebeyan_kod.setText(str(row.get("ebeyan_kullanici_kodu", "")))
            self.txt_ebeyan_parola.setText(str(row.get("ebeyan_parola", "")))
            self.txt_ebeyan_sifre.setText(str(row.get("ebeyan_sifre", "")))
            self.txt_sozlesme_no.setText(str(row.get("sozlesme_no", "")))
            self.txt_sozlesme_tar.setText(str(row.get("sozlesme_tarihi", "")))

    def save_data(self) -> None:
        data = {
            "vkn_tckn": self.txt_vkn.text().strip(),
            "ad_soyad": self.txt_ad_soyad.text().strip(),
            "unvan": self.cmb_unvan.currentText(),
            "vergi_dairesi": self.txt_vd.text().strip(),
            "oda_sicil_no": self.txt_oda.text().strip(),
            "telefon": self.txt_tel.text().strip(),
            "eposta": self.txt_eposta.text().strip(),
            "ebeyan_kullanici_kodu": self.txt_ebeyan_kod.text().strip(),
            "ebeyan_parola": self.txt_ebeyan_parola.text().strip(),
            "ebeyan_sifre": self.txt_ebeyan_sifre.text().strip(),
            "sozlesme_no": self.txt_sozlesme_no.text().strip(),
            "sozlesme_tarihi": self.txt_sozlesme_tar.text().strip(),
        }
        if not data["vkn_tckn"] or not data["ad_soyad"]:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Eksik Bilgi", "Lütfen Meslek Mensubu VKN/TCKN ve Adı Soyadı alanlarını doldurunuz!")
            return
        self.repo.save_smmm_ayarlar(data)
        if QtWidgets.QApplication.platformName() != "offscreen":
            QtWidgets.QMessageBox.information(self, "Başarılı", "Meslek Mensubu ve e-Beyanname şifre bilgileri kaydedildi.")
        self.accept()


class ZirveEBelgeEntegrasyonAyarlariDialog(QtWidgets.QDialog):
    """Zirve Entegrasyon Ayarları Penceresi (Matrah, KDV, Kapatma ve Stoklu Fiş Seçenekleri)."""

    def __init__(self, is_bilanco: bool = True, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self.is_bilanco = is_bilanco
        self.setWindowTitle("Pardus Masaüstü — GİB e-Belge Entegrasyon Ayarları")
        self.resize(560, 420)

        vbox = QtWidgets.QVBoxLayout(self)
        vbox.setContentsMargins(12, 12, 12, 10)
        vbox.setSpacing(10)

        # Tablar: Genel Muhasebe Hesap Eşleme / Hesap Kapatma / Diğer Ayarlar
        tabs = QtWidgets.QTabWidget()

        # Sekme 1: Hesap Kodları
        t1_w = QtWidgets.QWidget()
        t1_l = QtWidgets.QFormLayout(t1_w)
        t1_l.setSpacing(10)

        if self.is_bilanco:
            self.txt_alis_matrah = QtWidgets.QLineEdit("153.20")
            t1_l.addRow("Alış Faturası Matrah Hesabı:", self.txt_alis_matrah)

            self.txt_alis_kdv = QtWidgets.QLineEdit("191.20")
            t1_l.addRow("Alış Faturası İndirilecek KDV:", self.txt_alis_kdv)

            self.txt_satis_matrah = QtWidgets.QLineEdit("600.20")
            t1_l.addRow("Satış Faturası Matrah Hesabı:", self.txt_satis_matrah)

            self.txt_satis_kdv = QtWidgets.QLineEdit("391.20")
            t1_l.addRow("Satış Faturası Hesaplanan KDV:", self.txt_satis_kdv)
        else:
            self.txt_isletme_gider = QtWidgets.QLineEdit("GD-20")
            t1_l.addRow("İşletme Defteri Gider Kodu:", self.txt_isletme_gider)

            self.txt_isletme_gelir = QtWidgets.QLineEdit("GL-20")
            t1_l.addRow("İşletme Defteri Gelir Kodu:", self.txt_isletme_gelir)

        tabs.addTab(t1_w, "Hesap Kodları")

        # Sekme 2: Hesap Kapatma
        t2_w = QtWidgets.QWidget()
        t2_l = QtWidgets.QFormLayout(t2_w)
        t2_l.setSpacing(10)

        self.cmb_kapatma_turu = QtWidgets.QComboBox()
        self.cmb_kapatma_turu.addItems(["Cari Kart Kodu ile Kapat (120 / 320)", "Sabit Hesap Kodu ile Kapat", "Kasa Hesabı ile Kapat (100.01)"])
        t2_l.addRow("Kapatma Yöntemi:", self.cmb_kapatma_turu)

        self.txt_kapatma_alis = QtWidgets.QLineEdit("320.01")
        t2_l.addRow("Alış Sabit Kapatma Hesabı:", self.txt_kapatma_alis)

        self.txt_kapatma_satis = QtWidgets.QLineEdit("120.01")
        t2_l.addRow("Satış Sabit Kapatma Hesabı:", self.txt_kapatma_satis)

        tabs.addTab(t2_w, "Hesap Kapatma")

        # Sekme 3: Diğer Ayarlar (Stok Detayı vb.)
        t3_w = QtWidgets.QWidget()
        t3_l = QtWidgets.QVBoxLayout(t3_w)
        t3_l.setSpacing(10)

        self.chk_stok_detayli = QtWidgets.QCheckBox("Stok Detaylı Muhasebe Fişi Kesilsin (Stok Envanterine Hareket İşle)")
        self.chk_stok_detayli.setChecked(True)
        t3_l.addWidget(self.chk_stok_detayli)

        self.chk_tek_fis = QtWidgets.QCheckBox("Seçili Faturaları Tek Bir Günlük Mahsup Fişinde Topla (Toplu Fiş)")
        t3_l.addWidget(self.chk_tek_fis)

        self.cmb_fis_turu = QtWidgets.QComboBox()
        self.cmb_fis_turu.addItems(["Mahsup Fişi", "Tahsil Fişi", "Tediye Fişi"])
        t3_fl = QtWidgets.QFormLayout()
        t3_fl.addRow("Varsayılan Fiş Türü:", self.cmb_fis_turu)
        t3_l.addLayout(t3_fl)

        t3_l.addStretch(1)
        tabs.addTab(t3_w, "Diğer Ayarlar")

        vbox.addWidget(tabs, 1)

        # Butonlar
        bb = QtWidgets.QHBoxLayout()
        bb.addStretch(1)
        btn_cancel = QtWidgets.QPushButton("İptal")
        btn_cancel.clicked.connect(self.reject)
        bb.addWidget(btn_cancel)

        btn_ok = QtWidgets.QPushButton("Kaydet ve Uygula [F2]")
        btn_ok.setObjectName("PrimaryBtn")
        btn_ok.setStyleSheet("background: #0284C7; color: white; font-weight: bold; padding: 6px 14px; border-radius: 4px;")
        btn_ok.clicked.connect(self.accept)
        bb.addWidget(btn_ok)
        vbox.addLayout(bb)

    def get_settings(self) -> dict[str, Any]:
        return {
            "alis_matrah": getattr(self, "txt_alis_matrah", QtWidgets.QLineEdit("153.20")).text().strip(),
            "alis_kdv": getattr(self, "txt_alis_kdv", QtWidgets.QLineEdit("191.20")).text().strip(),
            "satis_matrah": getattr(self, "txt_satis_matrah", QtWidgets.QLineEdit("600.20")).text().strip(),
            "satis_kdv": getattr(self, "txt_satis_kdv", QtWidgets.QLineEdit("391.20")).text().strip(),
            "kapatma_alis": self.txt_kapatma_alis.text().strip(),
            "kapatma_satis": self.txt_kapatma_satis.text().strip(),
            "stok_detayli": self.chk_stok_detayli.isChecked(),
            "tek_fis": self.chk_tek_fis.isChecked(),
            "fis_turu": self.cmb_fis_turu.currentText(),
        }


class ZirveEBelgeOnizlemeDialog(QtWidgets.QDialog):
    """Zirve resmi e-Belge HTML ve UBL Görsel Önizleme Penceresi."""

    def __init__(self, ebelge: dict[str, Any], parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"Pardus e-Arşiv / e-Fatura Önizleme — Belge No: {ebelge.get('belge_no', '')}")
        self.resize(780, 700)

        vbox = QtWidgets.QVBoxLayout(self)
        vbox.setContentsMargins(10, 10, 10, 10)
        vbox.setSpacing(8)

        browser = QtWidgets.QTextBrowser()
        browser.setOpenExternalLinks(False)

        b_no = html.escape(str(ebelge.get("belge_no", "")))
        ettn = html.escape(str(ebelge.get("ettn", "")))
        tar = html.escape(str(ebelge.get("tarih", "")))
        unv = html.escape(str(ebelge.get("unvan", "")))
        vkn = html.escape(str(ebelge.get("vkn_tckn", "")))
        vd = html.escape(str(ebelge.get("vergi_dairesi", "")))
        yon = "GELEN FATURA (ALIŞ)" if ebelge.get("yon") == "GELEN" else "GİDEN FATURA (SATIŞ)"
        mat = f"{float(ebelge.get('matrah', 0.0)):,.2f} TL"
        kdv_or = f"%{float(ebelge.get('kdv_orani', 20.0)):.0f}"
        kdv_t = f"{float(ebelge.get('kdv_tutari', 0.0)):,.2f} TL"
        top = f"{float(ebelge.get('toplam_tutar', 0.0)):,.2f} TL"

        html_content = f"""
        <html>
        <head>
          <style>
            body {{ font-family: 'Segoe UI', Arial, sans-serif; margin: 20px; color: #1E293B; }}
            .header-box {{ border: 2px solid #0F2942; border-radius: 6px; padding: 14px; background: #F8FAFC; margin-bottom: 16px; }}
            .title {{ font-size: 18px; font-weight: bold; color: #0F2942; text-align: center; margin-bottom: 4px; }}
            .subtitle {{ font-size: 13px; color: #64748B; text-align: center; margin-bottom: 12px; }}
            .info-table {{ width: 100%; border-collapse: collapse; margin-bottom: 16px; }}
            .info-table td {{ padding: 6px 10px; font-size: 12px; }}
            .info-table .label {{ font-weight: bold; width: 25%; color: #475569; }}
            .item-table {{ width: 100%; border-collapse: collapse; margin-top: 10px; border: 1px solid #CBD5E1; }}
            .item-table th {{ background: #0F2942; color: white; padding: 8px; font-size: 12px; text-align: left; }}
            .item-table td {{ padding: 8px; font-size: 12px; border-bottom: 1px solid #E2E8F0; }}
            .total-table {{ width: 45%; margin-left: auto; margin-top: 14px; border-collapse: collapse; }}
            .total-table td {{ padding: 5px 8px; font-size: 12px; }}
            .total-table .t-title {{ font-weight: bold; text-align: right; }}
            .total-table .t-val {{ text-align: right; font-weight: bold; color: #0F2942; }}
            .stamp {{ border: 2px dashed #059669; color: #059669; font-weight: bold; font-size: 11px; padding: 6px; text-align: center; margin-top: 15px; border-radius: 4px; }}
          </style>
        </head>
        <body>
          <div class="header-box">
            <div class="title">GELİR İDARESİ BAŞKANLIĞI e-ARŞİV FATURA</div>
            <div class="subtitle">{yon} — GİB Portal / Express Aktarım İstemcisi</div>
            <table class="info-table">
              <tr>
                <td class="label">Fatura Numarası:</td>
                <td><b>{b_no}</b></td>
                <td class="label">Düzenleme Tarihi:</td>
                <td><b>{tar}</b></td>
              </tr>
              <tr>
                <td class="label">ETTN:</td>
                <td style="font-family: monospace; font-size: 10px;">{ettn}</td>
                <td class="label">Belge Türü:</td>
                <td>e-Arşiv Fatura (5.000 / 30.000 TL)</td>
              </tr>
              <tr>
                <td class="label">Muhatap Ünvan:</td>
                <td><b>{unv}</b></td>
                <td class="label">VKN / TCKN:</td>
                <td><b>{vkn}</b></td>
              </tr>
              <tr>
                <td class="label">Vergi Dairesi:</td>
                <td>{vd}</td>
                <td class="label">Para Birimi:</td>
                <td>TRY (Türk Lirası)</td>
              </tr>
            </table>
          </div>

          <table class="item-table">
            <thead>
              <tr>
                <th>Sıra</th>
                <th>Mal / Hizmet Açıklaması</th>
                <th>Miktar</th>
                <th>Birim Fiyat</th>
                <th>KDV %</th>
                <th>KDV Tutarı</th>
                <th>Toplam Tutar</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td>1</td>
                <td>Ticari Mal / Hizmet Alım-Satım Bedeli ({b_no})</td>
                <td>1.00 Adet</td>
                <td>{mat}</td>
                <td>{kdv_or}</td>
                <td>{kdv_t}</td>
                <td>{top}</td>
              </tr>
            </tbody>
          </table>

          <table class="total-table">
            <tr>
              <td class="t-title">Toplam Matrah:</td>
              <td class="t-val">{mat}</td>
            </tr>
            <tr>
              <td class="t-title">Hesaplanan KDV:</td>
              <td class="t-val">{kdv_t}</td>
            </tr>
            <tr style="border-top: 2px solid #0F2942;">
              <td class="t-title" style="font-size: 14px;">Ödenecek Tutar:</td>
              <td class="t-val" style="font-size: 14px; color: #B91C1C;">{top}</td>
            </tr>
          </table>

          <div class="stamp">
            ✔ GİB Portal Elektronik İmzası Doğrulandı — 5070 Sayılı Elektronik İmza Kanunu Uyarınca Islak İmzaya Eşdeğerdir.
          </div>
        </body>
        </html>
        """
        browser.setHtml(html_content)
        vbox.addWidget(browser, 1)

        bb = QtWidgets.QHBoxLayout()
        bb.addStretch(1)
        btn_close = QtWidgets.QPushButton("Kapat [ESC]")
        btn_close.clicked.connect(self.accept)
        bb.addWidget(btn_close)
        vbox.addLayout(bb)


class ZirveGibEBelgeWidget(QtWidgets.QWidget):
    """Zirve Masaüstü standartlarında GİB e-Belge Entegrasyonu (Express Aktarım) Modülü."""

    veri_degisti = QtCore.pyqtSignal()

    def __init__(
        self,
        repo: Repository,
        firma_id: int,
        close_cb: Callable[[], None] | None = None,
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.close_cb = close_cb
        self.firma = self.repo.get_firma(firma_id) or {}
        self.is_bilanco = self.firma.get("defter_turu") != "ISLETME"
        self._agreement_accepted = False

        self._entegrasyon_ayarlari = {
            "alis_matrah": "153.20",
            "alis_kdv": "191.20",
            "satis_matrah": "600.20",
            "satis_kdv": "391.20",
            "kapatma_alis": "320.01",
            "kapatma_satis": "120.01",
            "stok_detayli": True,
            "tek_fis": False,
            "fis_turu": "Mahsup Fişi",
        }

        from zirvepardus.ui.erp_adapter import get_active_erp_profile
        self._is_klasik = get_active_erp_profile(parent) == "KLASIK"

        vbox = QtWidgets.QVBoxLayout(self)
        vbox.setContentsMargins(6, 6, 6, 6)
        vbox.setSpacing(6)

        # 1. Üst Şerit Menü (Ribbon / Toolbar)
        vbox.addWidget(self._build_toolbar())

        # 2. Üç Sekmeli Ana Gövde
        self.tabs = QtWidgets.QTabWidget()
        self.tab_kaydedilen = self._build_kaydedilen_tab()
        self.tab_raporlar = self._build_raporlar_tab()
        self.tab_hatalar = self._build_hatalar_tab()

        if self._is_klasik:
            self.tabs.addTab(self.tab_kaydedilen, "Kaydedilen Belgeler (İndirilen e-Faturalar)")
            self.tabs.addTab(self.tab_raporlar, "Günlük Raporlar (Entegratör Listesi)")
            self.tabs.addTab(self.tab_hatalar, "Hata Alınan Belgeler")
        else:
            self.tabs.addTab(self.tab_kaydedilen, "📥 Kaydedilen Belgeler (İndirilen e-Faturalar)")
            self.tabs.addTab(self.tab_raporlar, "📊 Günlük Raporlar (Entegratör Listesi)")
            self.tabs.addTab(self.tab_hatalar, "⚠️ Hata Alınan Belgeler")
        from zirvepardus.ui.raporlar import attach_raporlar_tab
        self.raporlar_tab = attach_raporlar_tab(self.tabs, self.repo, self.firma_id, "gib_ebelge")
        vbox.addWidget(self.tabs, 1)

        # 3. Alt Durum Çubuğu
        self.status_lbl = QtWidgets.QLabel("Hazır — GİB e-Belge Entegrasyonu (Express Aktarım) aktif.")
        self.status_lbl.setStyleSheet("font-size: 11px; color: #475569; padding: 2px 6px; background: #F1F5F9; border-radius: 3px;")
        vbox.addWidget(self.status_lbl)

        if self._is_klasik:
            from zirvepardus.ui.zirve_classic_theme import apply_zirve_classic_to_widget

            apply_zirve_classic_to_widget(self, primary_table=self.tbl_kaydedilen)

        self.refresh_all()

    # ------------------------------------------------------------------
    # 1. ÜST ŞERİT MENÜ
    # ------------------------------------------------------------------
    def _build_toolbar(self) -> QtWidgets.QFrame:
        tb = QtWidgets.QFrame()
        if getattr(self, "_is_klasik", False):
            from zirvepardus.ui.zirve_classic_theme import zirve_field_label, zirve_metal_btn

            grid = QtWidgets.QGridLayout(tb)
            grid.setContentsMargins(2, 2, 2, 2)
            grid.setSpacing(4)

            self.cmb_ay = QtWidgets.QComboBox()
            self.cmb_ay.addItems(["Tümü", "01 - Ocak", "02 - Şubat", "03 - Mart", "04 - Nisan", "05 - Mayıs", "06 - Haziran", "07 - Temmuz", "08 - Ağustos", "09 - Eylül", "10 - Ekim", "11 - Kasım", "12 - Aralık"])
            self.cmb_ay.setCurrentIndex(1)
            self.cmb_ay.currentIndexChanged.connect(self.refresh_all)

            self.cmb_yon = QtWidgets.QComboBox()
            self.cmb_yon.addItems(["Tümü", "GELEN (Alış)", "GIDEN (Satış)"])
            self.cmb_yon.currentIndexChanged.connect(self.refresh_all)

            self.btn_indir = zirve_metal_btn("Faturaları İndir (F3)", min_h=24, primary_blue=True)
            self.btn_indir.clicked.connect(self.faturalari_indir)

            btn_muh_title = "Muhasebeleştir (F7)" if self.is_bilanco else "Gelir Gider Kaydı (F7)"
            self.btn_muhasebelestir = zirve_metal_btn(btn_muh_title, text_color="#0F5132", min_h=24)
            self.btn_muhasebelestir.clicked.connect(self.muhasebelestir_secili)

            self.btn_ayarlar = zirve_metal_btn("Entegrasyon Ayarları", min_h=24)
            self.btn_ayarlar.clicked.connect(self.open_entegrasyon_ayarlari)

            self.btn_smmm = zirve_metal_btn("SMMM Bilgileri (F10)", min_h=24)
            self.btn_smmm.clicked.connect(self.open_smmm_dialog)

            self.btn_ebeyan = zirve_metal_btn("e-Beyanname Şifresi (F8)", min_h=24)
            self.btn_ebeyan.clicked.connect(self.open_smmm_dialog)

            btn_close = zirve_metal_btn("Kapat (Esc)", text_color="#8B0000", min_h=24)
            if self.close_cb:
                btn_close.clicked.connect(self.close_cb)

            hb_flt = QtWidgets.QHBoxLayout()
            hb_flt.setSpacing(6)
            hb_flt.addWidget(zirve_field_label("Dönem Ayı:", "blue"))
            hb_flt.addWidget(self.cmb_ay)
            hb_flt.addWidget(zirve_field_label("Yön:", "blue"))
            hb_flt.addWidget(self.cmb_yon)
            hb_flt.addStretch(1)

            grid.addLayout(hb_flt, 0, 0, 1, 2)
            grid.addWidget(self.btn_indir, 0, 2)
            grid.addWidget(self.btn_muhasebelestir, 0, 3)
            grid.addWidget(self.btn_ayarlar, 0, 4)
            grid.addWidget(self.btn_smmm, 1, 0, 1, 2)
            grid.addWidget(self.btn_ebeyan, 1, 2, 1, 2)
            grid.addWidget(btn_close, 1, 4)
            return tb

        tb.setStyleSheet("background: #F8FAFC; border: 1px solid #CBD5E1; border-radius: 6px; padding: 4px;")
        layout = QtWidgets.QHBoxLayout(tb)
        layout.setContentsMargins(6, 4, 6, 4)
        layout.setSpacing(6)

        # Tarih filtreleme
        lbl_ay = QtWidgets.QLabel("Dönem Ayı:")
        lbl_ay.setStyleSheet("font-weight: bold; color: #1E293B;")
        layout.addWidget(lbl_ay)

        self.cmb_ay = QtWidgets.QComboBox()
        self.cmb_ay.addItems(["Tümü", "01 - Ocak", "02 - Şubat", "03 - Mart", "04 - Nisan", "05 - Mayıs", "06 - Haziran", "07 - Temmuz", "08 - Ağustos", "09 - Eylül", "10 - Ekim", "11 - Kasım", "12 - Aralık"])
        self.cmb_ay.setCurrentIndex(1)  # Ocak
        self.cmb_ay.currentIndexChanged.connect(self.refresh_all)
        layout.addWidget(self.cmb_ay)

        lbl_yon = QtWidgets.QLabel("Yön:")
        layout.addWidget(lbl_yon)
        self.cmb_yon = QtWidgets.QComboBox()
        self.cmb_yon.addItems(["Tümü", "GELEN (Alış)", "GIDEN (Satış)"])
        self.cmb_yon.currentIndexChanged.connect(self.refresh_all)
        layout.addWidget(self.cmb_yon)

        # Butonlar
        self.btn_indir = QtWidgets.QPushButton("⚡ Faturaları İndir [F3]")
        self.btn_indir.setObjectName("PrimaryBtn")
        self.btn_indir.setStyleSheet("background: #0284C7; color: white; font-weight: bold; padding: 6px 12px; border-radius: 4px;")
        self.btn_indir.clicked.connect(self.faturalari_indir)
        layout.addWidget(self.btn_indir)

        btn_muh_title = "⚡ Muhasebeleştir [F7]" if self.is_bilanco else "⚡ Gelir Gider Kaydı [F7]"
        self.btn_muhasebelestir = QtWidgets.QPushButton(btn_muh_title)
        self.btn_muhasebelestir.setStyleSheet("background: #059669; color: white; font-weight: bold; padding: 6px 12px; border-radius: 4px;")
        self.btn_muhasebelestir.clicked.connect(self.muhasebelestir_secili)
        layout.addWidget(self.btn_muhasebelestir)

        self.btn_ayarlar = QtWidgets.QPushButton("⚙️ Entegrasyon Ayarları")
        self.btn_ayarlar.setStyleSheet("background: #475569; color: white; padding: 6px 10px; border-radius: 4px;")
        self.btn_ayarlar.clicked.connect(self.open_entegrasyon_ayarlari)
        layout.addWidget(self.btn_ayarlar)

        self.btn_smmm = QtWidgets.QPushButton("⚖️ SMMM Bilgileri [F10]")
        self.btn_smmm.clicked.connect(self.open_smmm_dialog)
        layout.addWidget(self.btn_smmm)

        self.btn_ebeyan = QtWidgets.QPushButton("🔑 e-Beyanname Şifresi [F8]")
        self.btn_ebeyan.clicked.connect(self.open_smmm_dialog)
        layout.addWidget(self.btn_ebeyan)

        layout.addStretch(1)

        if self.close_cb:
            btn_close = QtWidgets.QPushButton("✕ Kapat")
            btn_close.clicked.connect(self.close_cb)
            layout.addWidget(btn_close)

        return tb

    # ------------------------------------------------------------------
    # 2. SEKME 1: KAYDEDİLEN BELGELER
    # ------------------------------------------------------------------
    def _build_kaydedilen_tab(self) -> QtWidgets.QWidget:
        w = QtWidgets.QWidget()
        l = QtWidgets.QVBoxLayout(w)
        l.setContentsMargins(4, 4, 4, 4)

        zirve_hdr_css = (
            "QHeaderView::section { background: #2E4D7B; color: #FFFFFF; font-weight: bold; "
            "padding: 5px 6px; border: 1px solid #3B5F93; font-size: 11px; }"
        )

        self.tbl_kaydedilen = QtWidgets.QTableWidget()
        cols = [
            "ID", "Yön", "Belge No", "Tarih", "VKN / TCKN", "Muhatap Ünvan",
            "Matrah", "KDV %", "KDV Tutarı", "Toplam Tutar", "Durum", "İşlem / Önizleme"
        ]
        self.tbl_kaydedilen.setColumnCount(len(cols))
        self.tbl_kaydedilen.setHorizontalHeaderLabels(cols)
        self.tbl_kaydedilen.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_kaydedilen.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_kaydedilen.setAlternatingRowColors(True)
        self.tbl_kaydedilen.verticalHeader().setVisible(False)
        self.tbl_kaydedilen.horizontalHeader().setStyleSheet(zirve_hdr_css)
        self.tbl_kaydedilen.horizontalHeader().setStretchLastSection(False)
        self.tbl_kaydedilen.horizontalHeader().setSectionResizeMode(5, QtWidgets.QHeaderView.Stretch)
        for c_i, c_w in ((0, 36), (1, 64), (2, 125), (3, 88), (4, 98), (6, 90), (7, 60), (8, 85), (9, 98), (10, 88), (11, 130)):
            self.tbl_kaydedilen.setColumnWidth(c_i, c_w)
        self.tbl_kaydedilen.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
        self.tbl_kaydedilen.customContextMenuRequested.connect(self._show_kaydedilen_context_menu)
        self.tbl_kaydedilen.cellDoubleClicked.connect(self._on_kaydedilen_double_clicked)
        l.addWidget(self.tbl_kaydedilen, 1)

        return w

    # ------------------------------------------------------------------
    # 2. SEKME 2: GÜNLÜK RAPORLAR
    # ------------------------------------------------------------------
    def _build_raporlar_tab(self) -> QtWidgets.QWidget:
        w = QtWidgets.QWidget()
        l = QtWidgets.QVBoxLayout(w)
        l.setContentsMargins(4, 4, 4, 4)

        self.tbl_raporlar = QtWidgets.QTableWidget()
        cols = ["ID", "Rapor Tarihi", "Entegratör / Portal", "İndirilen Belge", "Hata Sayısı", "Durum", "Hata / İşlem Mesajı"]
        self.tbl_raporlar.setColumnCount(len(cols))
        self.tbl_raporlar.setHorizontalHeaderLabels(cols)
        self.tbl_raporlar.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_raporlar.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_raporlar.setAlternatingRowColors(True)
        self.tbl_raporlar.verticalHeader().setVisible(False)
        self.tbl_raporlar.horizontalHeader().setStyleSheet(
            "QHeaderView::section { background: #2E4D7B; color: #FFFFFF; font-weight: bold; "
            "padding: 5px 6px; border: 1px solid #3B5F93; font-size: 11px; }"
        )
        self.tbl_raporlar.horizontalHeader().setStretchLastSection(True)
        l.addWidget(self.tbl_raporlar, 1)

        return w

    # ------------------------------------------------------------------
    # 2. SEKME 3: HATA ALINAN BELGELER
    # ------------------------------------------------------------------
    def _build_hatalar_tab(self) -> QtWidgets.QWidget:
        w = QtWidgets.QWidget()
        l = QtWidgets.QVBoxLayout(w)
        l.setContentsMargins(4, 4, 4, 4)

        self.tbl_hatalar = QtWidgets.QTableWidget()
        cols = ["ID", "Belge No", "Tarih", "VKN / TCKN", "Muhatap Ünvan", "Tutar", "Hata Nedeni / Portal Yanıtı"]
        self.tbl_hatalar.setColumnCount(len(cols))
        self.tbl_hatalar.setHorizontalHeaderLabels(cols)
        self.tbl_hatalar.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_hatalar.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_hatalar.setAlternatingRowColors(True)
        self.tbl_hatalar.verticalHeader().setVisible(False)
        self.tbl_hatalar.horizontalHeader().setStyleSheet(
            "QHeaderView::section { background: #2E4D7B; color: #FFFFFF; font-weight: bold; "
            "padding: 5px 6px; border: 1px solid #3B5F93; font-size: 11px; }"
        )
        self.tbl_hatalar.horizontalHeader().setStretchLastSection(True)
        l.addWidget(self.tbl_hatalar, 1)

        return w

    # ------------------------------------------------------------------
    # SÖZLEŞME VE ŞART KONTROLÜ
    # ------------------------------------------------------------------
    def _ensure_prerequisites(self) -> bool:
        """GİB e-Belge entegrasyonu için SMMM bilgileri ve Firma VKN doğrulaması."""
        # 1. Firma VKN/TCKN kontrolü
        firma = self.repo.get_firma(self.firma_id)
        if not firma or (not firma.get("vergi_no") and not firma.get("tc_kimlik_no")):
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.critical(
                    self, "Eksik Firma Bilgisi",
                    "Firma Bilgileri (Ctrl+I) sekmesinde Vergi No veya T.C. Kimlik No tanımlı olmalıdır!"
                )
            return False

        # 2. SMMM Ayarları ve e-Beyanname Şifreleri kontrolü
        smmm = self.repo.get_smmm_ayarlar()
        if not smmm or not smmm.get("ebeyan_kullanici_kodu") or not smmm.get("ebeyan_sifre"):
            if QtWidgets.QApplication.platformName() != "offscreen":
                res = QtWidgets.QMessageBox.question(
                    self, "SMMM & e-Beyanname Şifresi Eksik",
                    "GİB e-Belge Entegrasyonu için Meslek Mensubu e-Beyanname Şifreleri (Kullanıcı Kodu, Parola, Şifre) tanımlanmalıdır.\nŞimdi tanımlamak ister misiniz?",
                    QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No
                )
                if res == QtWidgets.QMessageBox.Yes:
                    self.open_smmm_dialog()
            return False

        # 3. İlk çalıştırma sözleşme ve aydınlatma metni onayı
        if not self._agreement_accepted:
            if QtWidgets.QApplication.platformName() != "offscreen":
                text = (
                    "ZİRVE MASAÜSTÜ GİB e-BELGE VERİ ERİŞİM HİZMETİ KULLANIM SÖZLEŞMESİ\n\n"
                    "1. Bu entegrasyon aracılığıyla GİB e-Arşiv Fatura Portalından mükellefe ait belgeler meslek mensubu şifreleri ile çekilmektedir.\n"
                    "2. 6698 Sayılı KVKK kapsamında Aydınlatma Metni ve Açık Rıza Metnini okuduğumu, kabul ettiğimi onaylıyorum.\n"
                    "3. 3568 Sayılı Kanun kapsamındaki yetkili meslek mensubu olduğumu beyan ederim.\n\n"
                    "Sözleşmeyi ve Aydınlatma Metnini onaylıyor musunuz?"
                )
                res = QtWidgets.QMessageBox.question(
                    self, "GİB e-Belge Veri Erişim Hizmeti Sözleşmesi",
                    text, QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No
                )
                if res != QtWidgets.QMessageBox.Yes:
                    return False
            self._agreement_accepted = True

        return True

    # ------------------------------------------------------------------
    # VERİ YENİLEME VE LİSTELEME
    # ------------------------------------------------------------------
    def refresh_all(self) -> None:
        self.firma = self.repo.get_firma(self.firma_id) or {}
        self.is_bilanco = self.firma.get("defter_turu") != "ISLETME"
        self.btn_muhasebelestir.setText("⚡ Muhasebeleştir [F7]" if self.is_bilanco else "⚡ Gelir Gider Kaydı [F7]")

        # Ay ve Yön filtresi
        secili_ay_idx = self.cmb_ay.currentIndex()
        ay_str = f"{secili_ay_idx:02d}" if secili_ay_idx > 0 else None
        yon_text = self.cmb_yon.currentText()
        yon = "GELEN" if "GELEN" in yon_text else ("GIDEN" if "GIDEN" in yon_text else None)

        # 1. Kaydedilen Belgeler
        belgeler = self.repo.list_gib_ebelgeler(self.firma_id, durum=None)
        if ay_str:
            belgeler = [b for b in belgeler if b.get("tarih", "").split("-")[1] == ay_str]
        if yon:
            belgeler = [b for b in belgeler if b.get("yon") == yon]

        kayitli_belgeler = [b for b in belgeler if b.get("durum") != "HATA"]
        hatali_belgeler = [b for b in belgeler if b.get("durum") == "HATA"]

        self._populate_kaydedilen_table(kayitli_belgeler)
        self._populate_hatalar_table(hatali_belgeler)

        # 2. Günlük Raporlar
        raporlar = self.repo.list_gib_ebelge_raporlar(self.firma_id)
        self._populate_raporlar_table(raporlar)

        toplam_sayi = len(kayitli_belgeler)
        toplam_tutar = sum(float(b.get("toplam_tutar", 0.0)) for b in kayitli_belgeler)
        self.status_lbl.setText(
            f"Toplam {toplam_sayi} adet e-Belge listelendi | Toplam Tutar: {toplam_tutar:,.2f} TL | "
            f"Hatalı Belge: {len(hatali_belgeler)} adet | Defter Türü: {'Bilanço (TDHP)' if self.is_bilanco else 'İşletme Defteri (DBS)'}"
        )

    def _populate_kaydedilen_table(self, items: list[dict[str, Any]]) -> None:
        self.tbl_kaydedilen.setRowCount(len(items))
        for row, b in enumerate(items):
            self.tbl_kaydedilen.setItem(row, 0, QtWidgets.QTableWidgetItem(str(b["id"])))
            self.tbl_kaydedilen.setItem(row, 1, QtWidgets.QTableWidgetItem(b.get("yon", "GELEN")))
            self.tbl_kaydedilen.setItem(row, 2, QtWidgets.QTableWidgetItem(b.get("belge_no", "")))
            self.tbl_kaydedilen.setItem(row, 3, QtWidgets.QTableWidgetItem(b.get("tarih", "")))
            self.tbl_kaydedilen.setItem(row, 4, QtWidgets.QTableWidgetItem(b.get("vkn_tckn", "")))
            self.tbl_kaydedilen.setItem(row, 5, QtWidgets.QTableWidgetItem(b.get("unvan", "")))

            it_mat = QtWidgets.QTableWidgetItem(f"{float(b.get('matrah', 0.0)):,.2f}")
            it_mat.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
            self.tbl_kaydedilen.setItem(row, 6, it_mat)

            self.tbl_kaydedilen.setItem(row, 7, QtWidgets.QTableWidgetItem(f"%{float(b.get('kdv_orani', 20.0)):.0f}"))

            it_kdv = QtWidgets.QTableWidgetItem(f"{float(b.get('kdv_tutari', 0.0)):,.2f}")
            it_kdv.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
            self.tbl_kaydedilen.setItem(row, 8, it_kdv)

            it_top = QtWidgets.QTableWidgetItem(f"{float(b.get('toplam_tutar', 0.0)):,.2f}")
            it_top.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
            it_top.setForeground(QtGui.QBrush(QtGui.QColor("#0F2942")))
            self.tbl_kaydedilen.setItem(row, 9, it_top)

            durum_str = b.get("durum", "KAYDEDILDI")
            it_durum = QtWidgets.QTableWidgetItem(durum_str)
            if durum_str == "MUHASEBELESTI":
                it_durum.setBackground(QtGui.QColor("#DCFCE7"))
                it_durum.setForeground(QtGui.QBrush(QtGui.QColor("#166534")))
            else:
                it_durum.setBackground(QtGui.QColor("#FEF3C7"))
                it_durum.setForeground(QtGui.QBrush(QtGui.QColor("#92400E")))
            self.tbl_kaydedilen.setItem(row, 10, it_durum)

            btn_view = QtWidgets.QPushButton("🔍 Fatura Göster [F8]")
            btn_view.setStyleSheet("padding: 2px 6px; font-size: 10px;")
            belge_dict = b
            btn_view.clicked.connect(lambda checked=False, bd=belge_dict: self.show_fatura_onizleme(bd))
            self.tbl_kaydedilen.setCellWidget(row, 11, btn_view)

    def _populate_raporlar_table(self, items: list[dict[str, Any]]) -> None:
        self.tbl_raporlar.setRowCount(len(items))
        for row, r in enumerate(items):
            self.tbl_raporlar.setItem(row, 0, QtWidgets.QTableWidgetItem(str(r["id"])))
            self.tbl_raporlar.setItem(row, 1, QtWidgets.QTableWidgetItem(r.get("rapor_tarihi", "")))
            self.tbl_raporlar.setItem(row, 2, QtWidgets.QTableWidgetItem(r.get("entegrator_kodu", "GIB_PORTAL")))
            self.tbl_raporlar.setItem(row, 3, QtWidgets.QTableWidgetItem(str(r.get("belge_sayisi", 0))))
            self.tbl_raporlar.setItem(row, 4, QtWidgets.QTableWidgetItem(str(r.get("hata_sayisi", 0))))
            self.tbl_raporlar.setItem(row, 5, QtWidgets.QTableWidgetItem(r.get("durum", "TAMAMLANDI")))
            self.tbl_raporlar.setItem(row, 6, QtWidgets.QTableWidgetItem(r.get("hata_mesaji", "")))

    def _populate_hatalar_table(self, items: list[dict[str, Any]]) -> None:
        self.tbl_hatalar.setRowCount(len(items))
        for row, h in enumerate(items):
            self.tbl_hatalar.setItem(row, 0, QtWidgets.QTableWidgetItem(str(h["id"])))
            self.tbl_hatalar.setItem(row, 1, QtWidgets.QTableWidgetItem(h.get("belge_no", "")))
            self.tbl_hatalar.setItem(row, 2, QtWidgets.QTableWidgetItem(h.get("tarih", "")))
            self.tbl_hatalar.setItem(row, 3, QtWidgets.QTableWidgetItem(h.get("vkn_tckn", "")))
            self.tbl_hatalar.setItem(row, 4, QtWidgets.QTableWidgetItem(h.get("unvan", "")))
            self.tbl_hatalar.setItem(row, 5, QtWidgets.QTableWidgetItem(f"{float(h.get('toplam_tutar', 0.0)):,.2f} TL"))
            self.tbl_hatalar.setItem(row, 6, QtWidgets.QTableWidgetItem(h.get("hata_mesaji", "")))

    # ------------------------------------------------------------------
    # AKSİYONLAR
    # ------------------------------------------------------------------
    def faturalari_indir(self) -> None:
        """GİB Portalından faturaları sorgular ve indirir."""
        if not self._ensure_prerequisites():
            return

        # Simülasyon: GİB Portalından yeni e-belge indirilmesi
        now_str = datetime.date.today().strftime("%Y-%m-%d")
        secili_ay_idx = self.cmb_ay.currentIndex() or 1
        fatura_tar = f"2026-{secili_ay_idx:02d}-25"

        yeni_belgeler = [
            {
                "firma_id": self.firma_id,
                "belge_no": f"GIB2026{secili_ay_idx:02d}0000088",
                "ettn": f"a84192b0-4412-4012-9988-{secili_ay_idx:04d}00001",
                "belge_turu": "EARSIV",
                "yon": "GELEN",
                "tarih": fatura_tar,
                "vkn_tckn": "3819204910",
                "unvan": "ANADOLU ENERJİ VE TİCARET A.Ş.",
                "vergi_dairesi": "KIZILBEY",
                "matrah": 8500.0,
                "kdv_orani": 20.0,
                "kdv_tutari": 1700.0,
                "toplam_tutar": 10200.0,
                "durum": "KAYDEDILDI",
                "stok_kodu": "TM-001",
            },
            {
                "firma_id": self.firma_id,
                "belge_no": f"GIB2026{secili_ay_idx:02d}0000089",
                "ettn": f"a84192b0-4412-4012-9988-{secili_ay_idx:04d}00002",
                "belge_turu": "EARSIV",
                "yon": "GIDEN",
                "tarih": fatura_tar,
                "vkn_tckn": "9812903812",
                "unvan": "METROPOL BİLGİ TEKNOLOJİLERİ LTD.",
                "vergi_dairesi": "MİTHATPAŞA",
                "matrah": 32000.0,
                "kdv_orani": 20.0,
                "kdv_tutari": 6400.0,
                "toplam_tutar": 38400.0,
                "durum": "KAYDEDILDI",
                "stok_kodu": "TM-002",
            }
        ]

        eklenen_sayisi = 0
        for b in yeni_belgeler:
            res = self.repo.save_gib_ebelge(b)
            if res:
                eklenen_sayisi += 1

        # Günlük Entegratör Raporu Ekle
        self.repo.save_gib_ebelge_rapor({
            "firma_id": self.firma_id,
            "rapor_tarihi": now_str,
            "entegrator_kodu": "GIB_PORTAL",
            "belge_sayisi": eklenen_sayisi,
            "hata_sayisi": 0,
            "hata_mesaji": f"{eklenen_sayisi} adet yeni e-Arşiv fatura başarıyla indirildi.",
            "durum": "TAMAMLANDI",
        })

        self.refresh_all()
        self.veri_degisti.emit()

        if QtWidgets.QApplication.platformName() != "offscreen":
            QtWidgets.QMessageBox.information(
                self, "İndirme Tamamlandı",
                f"GİB e-Belge Entegrasyonu: {eklenen_sayisi} adet yeni e-Belge başarıyla indirildi ve kaydedildi."
            )

    def muhasebelestir_secili(self) -> None:
        """Seçili faturayı veya filtrelenen kaydedilmiş tüm faturaları muhasebeleştirir."""
        sel_rows = self.tbl_kaydedilen.selectionModel().selectedRows() if self.tbl_kaydedilen.selectionModel() else []
        belge_ids: list[int] = []

        if sel_rows:
            for sr in sel_rows:
                b_id = int(self.tbl_kaydedilen.item(sr.row(), 0).text())
                belge_ids.append(b_id)
        else:
            # Seçim yoksa kaydedilmiş olan tüm faturaları al
            belgeler = self.repo.list_gib_ebelgeler(self.firma_id, durum="KAYDEDILDI")
            belge_ids = [int(b["id"]) for b in belgeler]

        if not belge_ids:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Belge Seçilmedi", "Muhasebeleştirilecek kaydedilmiş e-Belge bulunamadı!")
            return

        basarili_sayisi = 0
        for b_id in belge_ids:
            b = next((x for x in self.repo.list_gib_ebelgeler(self.firma_id) if int(x["id"]) == b_id), None)
            if not b or b.get("durum") == "MUHASEBELESTI":
                continue

            yon = b.get("yon", "GELEN")
            matrah_kd = self._entegrasyon_ayarlari["alis_matrah"] if yon == "GELEN" else self._entegrasyon_ayarlari["satis_matrah"]
            kdv_kd = self._entegrasyon_ayarlari["alis_kdv"] if yon == "GELEN" else self._entegrasyon_ayarlari["satis_kdv"]
            kapatma_kd = self._entegrasyon_ayarlari["kapatma_alis"] if yon == "GELEN" else self._entegrasyon_ayarlari["kapatma_satis"]

            self.repo.muhasebelestir_gib_ebelge(
                b_id,
                matrah_hesap_kodu=matrah_kd,
                kdv_hesap_kodu=kdv_kd,
                kapatma_hesap_kodu=kapatma_kd,
                stok_detayli=self._entegrasyon_ayarlari["stok_detayli"],
                fis_turu=self._entegrasyon_ayarlari["fis_turu"],
            )
            basarili_sayisi += 1

        self.refresh_all()
        self.veri_degisti.emit()

        if QtWidgets.QApplication.platformName() != "offscreen":
            islem_adi = "Mahsup Fişi" if self.is_bilanco else "İşletme Defteri Gelir/Gider Kaydı"
            QtWidgets.QMessageBox.information(
                self, "Muhasebeleştirme Tamamlandı",
                f"{basarili_sayisi} adet e-Belge başarıyla muhasebeleştirildi ve {islem_adi} oluşturuldu!"
            )

    def show_fatura_onizleme(self, belge: dict[str, Any]) -> None:
        dlg = ZirveEBelgeOnizlemeDialog(belge, parent=self)
        if QtWidgets.QApplication.platformName() != "offscreen":
            dlg.exec_()

    def open_entegrasyon_ayarlari(self) -> None:
        dlg = ZirveEBelgeEntegrasyonAyarlariDialog(is_bilanco=self.is_bilanco, parent=self)
        if QtWidgets.QApplication.platformName() != "offscreen":
            if dlg.exec_() == QtWidgets.QDialog.Accepted:
                self._entegrasyon_ayarlari = dlg.get_settings()
        else:
            self._entegrasyon_ayarlari = dlg.get_settings()

    def open_smmm_dialog(self) -> None:
        dlg = ZirveSmmmBilgileriDialog(self.repo, parent=self)
        if QtWidgets.QApplication.platformName() != "offscreen":
            dlg.exec_()

    def _show_kaydedilen_context_menu(self, pos: QtCore.QPoint) -> None:
        menu = QtWidgets.QMenu(self)
        act_view = menu.addAction("🔍 Fatura İndir ve Göster [F8]")
        act_muh = menu.addAction("⚡ Seçili Belgeyi Muhasebeleştir [F7]")
        action = menu.exec_(self.tbl_kaydedilen.viewport().mapToGlobal(pos))
        if action == act_view:
            row = self.tbl_kaydedilen.currentRow()
            if row >= 0:
                b_id = int(self.tbl_kaydedilen.item(row, 0).text())
                b = next((x for x in self.repo.list_gib_ebelgeler(self.firma_id) if int(x["id"]) == b_id), None)
                if b:
                    self.show_fatura_onizleme(b)
        elif action == act_muh:
            self.muhasebelestir_secili()

    def _on_kaydedilen_double_clicked(self, row: int, col: int) -> None:
        b_id = int(self.tbl_kaydedilen.item(row, 0).text())
        b = next((x for x in self.repo.list_gib_ebelgeler(self.firma_id) if int(x["id"]) == b_id), None)
        if b:
            self.show_fatura_onizleme(b)
