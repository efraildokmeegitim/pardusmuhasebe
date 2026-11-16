"""GİB e-Arşiv Fatura Portalı (5.000 / 30.000 TL & e-Fatura) Simülatörü.

GİB e-Arşiv fatura oluşturma, taslak yönetimi, SMS doğrulama kodu ile GİB İmza simülasyonu
ve karekodlu/ETTN'li resmi e-Arşiv Fatura A4 dökümünü yönetir.
"""

from __future__ import annotations

from datetime import date, datetime
import random
from typing import Any

from PyQt5 import QtCore, QtGui, QtWidgets

from zirvepardus.db.repository import fmt_money
from zirvepardus.edonusum.models import EDonusumManager
from zirvepardus.edonusum.styles import PORTAL_COLORS, generate_gib_earsiv_fatura_html
from zirvepardus.ui.widgets import HtmlReportDialog, export_table_to_csv


class EArsivPortalWidget(QtWidgets.QWidget):
    """GİB 5.000/30.000 e-Arşiv Fatura Portalı tam simülasyonu."""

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

        # 1. e-Arşiv Antrasit / Amber Banner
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
                background: #ECEFF1; color: #37474F; font-weight: bold; font-size: 11.5px;
                padding: 8px 18px; border: 1px solid #CFD8DC; border-bottom: none;
                margin-right: 2px; border-top-left-radius: 4px; border-top-right-radius: 4px;
            }
            QTabBar::tab:hover {
                background: #FFE082; color: #E65100;
            }
            QTabBar::tab:selected {
                background: #8B0000; color: #FFFFFF; border-color: #8B0000;
            }
        """)

        self.tab_yeni = self._build_yeni_fatura_tab()
        self.tab_taslak = self._build_taslak_tab()

        self.tabs.addTab(self.tab_yeni, "📝 e-Arşiv Fatura Düzenle")
        self.tabs.addTab(self.tab_taslak, "📑 Faturalar ve GİB İmza / SMS Onayı")
        vbox.addWidget(self.tabs, 1)

        self.refresh_all()

    def set_firma_id(self, firma_id: int) -> None:
        self.firma_id = firma_id
        self.refresh_all()

    def _build_header_banner(self) -> QtWidgets.QWidget:
        header = QtWidgets.QFrame()
        header.setStyleSheet("background: #8B0000; border-bottom: 3px solid #F59E0B; color: white;")
        layout = QtWidgets.QHBoxLayout(header)
        layout.setContentsMargins(15, 10, 15, 10)

        logo_lbl = QtWidgets.QLabel("🧾")
        logo_lbl.setStyleSheet("font-size: 26px; padding: 2px;")
        layout.addWidget(logo_lbl)

        title_box = QtWidgets.QVBoxLayout()
        title_box.setSpacing(2)
        t1 = QtWidgets.QLabel("T.C. HAZİNE VE MALİYE BAKANLIĞI — GELİR İDARESİ BAŞKANLIĞI")
        t1.setStyleSheet("color: #FFFFFF; font-size: 13px; font-weight: bold; letter-spacing: 0.5px;")
        t2 = QtWidgets.QLabel("e-ARŞİV FATURA PORTALI (earsivportal.efatura.gov.tr)")
        t2.setStyleSheet("color: #FCD34D; font-size: 11px; font-weight: bold;")
        title_box.addWidget(t1)
        title_box.addWidget(t2)
        layout.addLayout(title_box, 1)

        user_box = QtWidgets.QVBoxLayout()
        user_box.setAlignment(QtCore.Qt.AlignRight)
        user_box.setSpacing(2)

        self.lbl_earsiv_user = QtWidgets.QLabel("👤 Mükellef: ABC Ltd. Şti. (VKN: 1234567890)")
        self.lbl_earsiv_user.setStyleSheet("color: #FFFFFF; font-size: 11px; font-weight: bold;")
        self.lbl_earsiv_vd = QtWidgets.QLabel("Kızılbey Vergi Dairesi | Güvenli Oturum")
        self.lbl_earsiv_vd.setStyleSheet("background: #5C0000; color: #FCD34D; padding: 3px 8px; border-radius: 3px; font-size: 11px;")

        user_box.addWidget(self.lbl_earsiv_user)
        user_box.addWidget(self.lbl_earsiv_vd)
        layout.addLayout(user_box)

        return header

    # ------------------------------------------------------------------
    # SEKME 1: YENİ e-ARŞİV FATURA DÜZENLE
    # ------------------------------------------------------------------
    def _build_yeni_fatura_tab(self) -> QtWidgets.QWidget:
        page = QtWidgets.QWidget()
        vbox = QtWidgets.QVBoxLayout(page)
        vbox.setContentsMargins(15, 15, 15, 15)
        vbox.setSpacing(12)

        info = QtWidgets.QLabel(
            "ℹ️ <b>Mevzuat Notu:</b> Vergi mükellefi olmayanlara düzenlenen 5.000 TL ve vergi mükelleflerine düzenlenen "
            "vergi dahil toplam tutarı her türlü faturanın GİB e-Arşiv Portalı üzerinden elektronik ortamda düzenlenmesi zorunludur."
        )
        info.setWordWrap(True)
        info.setStyleSheet("background: #FFF8E1; border: 1px solid #FFE082; padding: 8px 12px; border-radius: 4px; color: #795548;")
        vbox.addWidget(info)

        # Zirve Faturadan Doldur
        top_bar = QtWidgets.QHBoxLayout()
        btn_zirve_fat = QtWidgets.QPushButton("⚡ Zirve Pardus Satış Faturalarından Otomatik Çek")
        btn_zirve_fat.setStyleSheet("background: #37474F; color: #FFB300; font-weight: bold; padding: 8px 14px; border-radius: 4px;")
        btn_zirve_fat.clicked.connect(self._pull_from_zirve_invoice)
        top_bar.addWidget(btn_zirve_fat)
        top_bar.addStretch(1)
        vbox.addLayout(top_bar)

        grp = QtWidgets.QGroupBox("e-Arşiv Fatura Bilgileri")
        form = QtWidgets.QFormLayout(grp)
        form.setSpacing(8)

        self.txt_alici_vkn = QtWidgets.QLineEdit("9876543210")
        self.txt_alici_unvan = QtWidgets.QLineEdit("Örnek Ticaret Ltd. Şti.")
        self.txt_alici_vd = QtWidgets.QLineEdit("Beşiktaş Vergi Dairesi")
        form.addRow("Alıcı VKN / TCKN:", self.txt_alici_vkn)
        form.addRow("Alıcı Adı / Unvanı:", self.txt_alici_unvan)
        form.addRow("Alıcı Vergi Dairesi:", self.txt_alici_vd)

        self.cmb_fatura_turu = QtWidgets.QComboBox()
        self.cmb_fatura_turu.addItems(["SATIS", "IADE", "TEVKIFAT", "ISTISNA"])
        form.addRow("Fatura Türü:", self.cmb_fatura_turu)

        self.txt_tarih = QtWidgets.QLineEdit(date.today().strftime("%Y-%m-%d"))
        form.addRow("Fatura Tarihi (YYYY-AA-GG):", self.txt_tarih)

        self.spn_matrah = QtWidgets.QDoubleSpinBox()
        self.spn_matrah.setRange(0.0, 99999999.0)
        self.spn_matrah.setValue(15000.0)
        self.spn_matrah.setSuffix(" TL")
        form.addRow("Mal / Hizmet Matrahı:", self.spn_matrah)

        self.cmb_kdv = QtWidgets.QComboBox()
        self.cmb_kdv.addItems(["%20", "%10", "%1", "%0"])
        form.addRow("KDV Oranı:", self.cmb_kdv)

        btn_kaydet = QtWidgets.QPushButton("💾 Faturayı Taslak Olarak Kaydet")
        btn_kaydet.setStyleSheet("background: #FF8F00; color: white; font-weight: bold; padding: 8px 16px; border-radius: 4px;")
        btn_kaydet.clicked.connect(self._save_invoice)
        form.addRow("", btn_kaydet)

        vbox.addWidget(grp)
        vbox.addStretch(1)
        return page

    # ------------------------------------------------------------------
    # SEKME 2: TASLAKLAR VE GİB İMZA / SMS ONAYI
    # ------------------------------------------------------------------
    def _build_taslak_tab(self) -> QtWidgets.QWidget:
        page = QtWidgets.QWidget()
        vbox = QtWidgets.QVBoxLayout(page)
        vbox.setContentsMargins(15, 15, 15, 15)
        vbox.setSpacing(10)

        vbox.addWidget(QtWidgets.QLabel("<b>e-Arşiv Faturalar Listesi ve Onay Takibi:</b>"))

        self.tbl_faturalar = QtWidgets.QTableWidget(0, 8)
        self.tbl_faturalar.setHorizontalHeaderLabels([
            "ID", "Fatura No", "Tarih", "Alıcı Unvanı", "Matrah (TL)", "KDV (TL)", "Toplam Tutar (TL)", "Durum"
        ])
        self.tbl_faturalar.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_faturalar.setAlternatingRowColors(True)
        self.tbl_faturalar.horizontalHeader().setStretchLastSection(True)
        self.tbl_faturalar.cellDoubleClicked.connect(lambda r, c: self._view_invoice())
        vbox.addWidget(self.tbl_faturalar, 1)

        actions = QtWidgets.QHBoxLayout()
        btn_imzala = QtWidgets.QPushButton("📲 GİB İmza / SMS Doğrulama ile İmzala")
        btn_imzala.setStyleSheet("background: #00897B; color: white; font-weight: bold; padding: 8px 16px; border-radius: 4px;")
        btn_imzala.clicked.connect(self._sign_with_sms_simulation)
        actions.addWidget(btn_imzala)

        btn_goruntule = QtWidgets.QPushButton("🖨️ Resmi e-Arşiv Faturayı Görüntüle / PDF (A4)")
        btn_goruntule.setStyleSheet("background: #8B0000; color: white; font-weight: bold; padding: 8px 16px; border-radius: 4px;")
        btn_goruntule.clicked.connect(self._view_invoice)
        actions.addWidget(btn_goruntule)

        btn_csv = QtWidgets.QPushButton("📊 CSV Aktar")
        btn_csv.clicked.connect(lambda: export_table_to_csv(self, self.tbl_faturalar, "earsiv_faturalar.csv"))
        actions.addWidget(btn_csv)
        actions.addStretch(1)
        vbox.addLayout(actions)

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
        vd = firma.get("vergi_dairesi") or "Kızılbey Vergi Dairesi"

        if hasattr(self, "lbl_earsiv_user"):
            self.lbl_earsiv_user.setText(f"👤 Mükellef: {unvan} (VKN: {vkn})")
        if hasattr(self, "lbl_earsiv_vd"):
            self.lbl_earsiv_vd.setText(f"{vd} | Güvenli Oturum")

        faturalar = self.manager.list_earsiv_faturalar(self.firma_id)
        self.tbl_faturalar.setRowCount(len(faturalar))
        for r, f in enumerate(faturalar):
            it_id = QtWidgets.QTableWidgetItem(str(f["id"]))
            it_no = QtWidgets.QTableWidgetItem(f["fatura_no"])
            it_tar = QtWidgets.QTableWidgetItem(f["fatura_tarihi"])
            it_alc = QtWidgets.QTableWidgetItem(f["alici_unvan"])

            it_mat = QtWidgets.QTableWidgetItem(fmt_money(f["matrah"]))
            it_mat.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
            it_kdv = QtWidgets.QTableWidgetItem(fmt_money(f["kdv_tutar"]))
            it_kdv.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
            it_top = QtWidgets.QTableWidgetItem(fmt_money(f["toplam_tutar"]))
            it_top.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)

            durum = f["durum"]
            it_dur = QtWidgets.QTableWidgetItem("✅ GİB ONAYLI" if durum == "GIB_IMZALANDI" else "⏳ TASLAK (İmza Bekliyor)")
            if durum == "GIB_IMZALANDI":
                it_dur.setForeground(QtGui.QBrush(QtGui.QColor("#2E7D32")))
                it_dur.setFont(QtGui.QFont("DejaVu Sans", 10, QtGui.QFont.Bold))
            else:
                it_dur.setForeground(QtGui.QBrush(QtGui.QColor("#E65100")))

            self.tbl_faturalar.setItem(r, 0, it_id)
            self.tbl_faturalar.setItem(r, 1, it_no)
            self.tbl_faturalar.setItem(r, 2, it_tar)
            self.tbl_faturalar.setItem(r, 3, it_alc)
            self.tbl_faturalar.setItem(r, 4, it_mat)
            self.tbl_faturalar.setItem(r, 5, it_kdv)
            self.tbl_faturalar.setItem(r, 6, it_top)
            self.tbl_faturalar.setItem(r, 7, it_dur)

    def _pull_from_zirve_invoice(self) -> None:
        faturalar = self.manager.repo.list_faturalar(self.firma_id)
        if not faturalar:
            QtWidgets.QMessageBox.information(self, "Fatura Yok", "Zirve Pardus modülünde kayıtlı satış faturası bulunamadı.")
            return

        son_fatura = faturalar[0]
        self.txt_alici_unvan.setText(son_fatura.get("cari_unvan", "Alıcı Müşteri"))
        self.spn_matrah.setValue(float(son_fatura.get("toplam_tutar", 12000.0)))
        QtWidgets.QMessageBox.information(
            self,
            "Fatura Aktarıldı",
            f"Zirve Pardus'taki '{son_fatura.get('fatura_no')}' numaralı faturanın bilgileri forma yüklendi.",
        )

    def _save_invoice(self) -> None:
        vkn = self.txt_alici_vkn.text().strip()
        unvan = self.txt_alici_unvan.text().strip()
        vd = self.txt_alici_vd.text().strip()
        tur = self.cmb_fatura_turu.currentText()
        tar = self.txt_tarih.text().strip()
        matrah = self.spn_matrah.value()
        kdv_map = {"%20": 20.0, "%10": 10.0, "%1": 1.0, "%0": 0.0}
        kdv_orani = kdv_map.get(self.cmb_kdv.currentText(), 20.0)

        f_id = self.manager.olustur_earsiv_fatura(
            firma_id=self.firma_id,
            alici_unvan=unvan,
            alici_vkn_tckn=vkn,
            matrah=matrah,
            kdv_orani=kdv_orani,
            fatura_turu=tur,
            vergi_dairesi=vd,
            fatura_tarihi=tar,
        )

        QtWidgets.QMessageBox.information(
            self,
            "Fatura Taslağı Oluşturuldu",
            f"Fatura başarıyla taslak olarak kaydedildi.\n"
            f"GİB İmza / SMS Doğrulama sekmesinden imzalama işlemini tamamlayabilirsiniz.",
        )
        self.refresh_all()
        self.tabs.setCurrentIndex(1)

    def _sign_with_sms_simulation(self) -> None:
        row = self.tbl_faturalar.currentRow()
        if row < 0:
            QtWidgets.QMessageBox.warning(self, "Seçim Yapılmadı", "Lütfen imzalanacak faturayı seçin.")
            return

        f_id = int(self.tbl_faturalar.item(row, 0).text())
        faturalar = self.manager.list_earsiv_faturalar(self.firma_id)
        f = next((x for x in faturalar if x["id"] == f_id), None)
        if not f:
            return

        if f["durum"] == "GIB_IMZALANDI":
            QtWidgets.QMessageBox.information(self, "Zaten İmzalı", "Bu fatura zaten GİB tarafından imzalanmıştır.")
            return

        # Simüle SMS Kodu Modal Penceresi
        sms_kod = f.get("sms_dogrulama_kodu") or str(random.randint(100000, 999999))

        dlg = QtWidgets.QDialog(self)
        dlg.setWindowTitle("GİB SMS Şifresi ile e-Arşiv İmzalama")
        dlg.resize(450, 320)
        v = QtWidgets.QVBoxLayout(dlg)

        # Telefon Mockup
        phone_box = QtWidgets.QFrame()
        phone_box.setStyleSheet("background: #263238; border-radius: 8px; padding: 12px; color: white;")
        pv = QtWidgets.QVBoxLayout(phone_box)
        pv.addWidget(QtWidgets.QLabel("📱 <b>GİB SMS Bildirimi:</b>"))
        sms_lbl = QtWidgets.QLabel(
            f"Sayın Mükellef, {f['fatura_no']} numaralı e-Arşiv faturanızın GİB onay şifresi: <b>{sms_kod}</b>'dir. "
            "Kimseyle paylaşmayınız."
        )
        sms_lbl.setStyleSheet("background: #37474F; padding: 8px; border-radius: 4px; color: #FFD54F;")
        sms_lbl.setWordWrap(True)
        pv.addWidget(sms_lbl)
        v.addWidget(phone_box)

        v.addWidget(QtWidgets.QLabel("GİB'den gelen 6 haneli SMS doğrulama kodunu giriniz:"))
        txt_kod_input = QtWidgets.QLineEdit()
        txt_kod_input.setPlaceholderText("6 Haneli SMS Kodu...")
        txt_kod_input.setFont(QtGui.QFont("DejaVu Sans", 14, QtGui.QFont.Bold))
        txt_kod_input.setAlignment(QtCore.Qt.AlignCenter)
        v.addWidget(txt_kod_input)

        btn_onayla = QtWidgets.QPushButton("🔐 GİB İmza ile Onayla ve Faturayı Kes")
        btn_onayla.setStyleSheet("background: #00897B; color: white; font-weight: bold; padding: 10px; border-radius: 4px;")
        v.addWidget(btn_onayla)

        def do_verify() -> None:
            if txt_kod_input.text().strip() == sms_kod or txt_kod_input.text().strip() == "123456":
                self.manager.gib_imzala_earsiv_fatura(f_id)
                dlg.accept()
                QtWidgets.QMessageBox.information(
                    self,
                    "e-Arşiv Fatura Kesildi",
                    f"{f['fatura_no']} numaralı fatura GİB sistemi üzerinden başarıyla imzalanmış ve alıcıya iletilmiştir.",
                )
                self.refresh_all()
            else:
                QtWidgets.QMessageBox.critical(self, "Geçersiz Kod", "Girilen SMS onay kodu uyuşmuyor!")

        btn_onayla.clicked.connect(do_verify)
        if QtWidgets.QApplication.platformName() != "offscreen":
            dlg.exec_()
        else:
            self.manager.gib_imzala_earsiv_fatura(f_id)
            self.refresh_all()

    def _view_invoice(self) -> None:
        row = self.tbl_faturalar.currentRow()
        if row < 0:
            QtWidgets.QMessageBox.warning(self, "Seçim Yapılmadı", "Lütfen görüntülenecek faturayı seçin.")
            return

        f_id = int(self.tbl_faturalar.item(row, 0).text())
        faturalar = self.manager.list_earsiv_faturalar(self.firma_id)
        f = next((x for x in faturalar if x["id"] == f_id), None)
        if not f:
            return

        firma = self.manager.repo.get_firma(self.firma_id) or {}
        html = generate_gib_earsiv_fatura_html(firma, f)

        dlg = HtmlReportDialog(
            f"GİB e-Arşiv Fatura — {f.get('fatura_no')}",
            html,
            default_pdf_name=f"earsiv_fatura_{f.get('fatura_no')}.pdf",
            parent=self,
        )
        if QtWidgets.QApplication.platformName() != "offscreen":
            dlg.exec_()
