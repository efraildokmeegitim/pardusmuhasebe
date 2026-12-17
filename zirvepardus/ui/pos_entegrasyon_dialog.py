"""Pardus Hızlı Satış (TurkuazPOS) Entegrasyon ve Yönetim Diyaloğu."""

from __future__ import annotations

import os
import subprocess
from typing import Any, Dict
from PyQt5 import QtCore, QtGui, QtWidgets

from zirvepardus.db.repository import Repository
from zirvepardus.pos_sync import PosSyncService


class PosEntegrasyonDialog(QtWidgets.QDialog):
    """Pardus Hızlı Satış (TurkuazPOS) Entegrasyon ve Senkronizasyon Penceresi."""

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
        self.sync_service = PosSyncService(repo.db_path, firma_id)

        self._apply_erp_window_title()
        self.resize(760, 560)
        self.setWindowFlags(self.windowFlags() & ~QtCore.Qt.WindowContextHelpButtonHint)

        self._build_ui()
        self._load_ayarlar()
        self._check_status()
        self._apply_erp_styling()
        if self.profil_kodu == "KLASIK":
            from zirvepardus.ui.zirve_classic_theme import ZIRVE_FORM_DIALOG_QSS, apply_zirve_classic_to_widget

            self.setStyleSheet(ZIRVE_FORM_DIALOG_QSS)
            apply_zirve_classic_to_widget(self)

    def _apply_erp_window_title(self) -> None:
        if self.profil_kodu == "LOGO_TIGER":
            self.setWindowTitle("Logo Tiger 3 — Perakende Satış & Hızlı POS Terminal Entegrasyonu [F9: İşlemler]")
        elif self.profil_kodu == "MIKRO":
            self.setWindowTitle("Mikro Jump / Fly — [067100] Hızlı Satış & Kasa Terminal Yönetimi [Alt+S: Kaydet]")
        else:
            self.setWindowTitle("Pardus Finansman — Hızlı Satış (TurkuazPOS) Entegrasyon & Yönetim Paneli")

    def _apply_erp_styling(self) -> None:
        if self.profil_kodu == "LOGO_TIGER":
            self.banner.setStyleSheet(
                "QFrame {"
                "  background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #142B47, stop:1 #1B365D);"
                "  border-radius: 6px;"
                "  border-bottom: 3px solid #E65100;"
                "  padding: 12px;"
                "}"
            )
            self.lbl_erp_badge.setText("LOGO TIGER 3 MODU")
            self.lbl_erp_badge.setStyleSheet("background: #E65100; color: white; font-weight: bold; padding: 2px 8px; border-radius: 3px; font-size: 10px;")
            self.lbl_erp_badge.setVisible(True)
        elif self.profil_kodu == "MIKRO":
            self.banner.setStyleSheet(
                "QFrame {"
                "  background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #1C262B, stop:1 #263238);"
                "  border-radius: 6px;"
                "  border-bottom: 3px solid #00838F;"
                "  padding: 12px;"
                "}"
            )
            self.lbl_erp_badge.setText("MİKRO 067100")
            self.lbl_erp_badge.setStyleSheet("background: #00838F; color: white; font-weight: bold; padding: 2px 8px; border-radius: 3px; font-size: 10px;")
            self.lbl_erp_badge.setVisible(True)
        else:
            self.lbl_erp_badge.setVisible(False)
            self.banner.setStyleSheet(
                "QFrame { background: #E2E8F0; border: 1px solid #94A3B8; padding: 6px; }"
            )
            self._b_title.setStyleSheet("color: #0F172A; font-size: 13px; font-weight: bold;")
            self._b_desc.setStyleSheet("color: #334155; font-size: 11px;")

    def _build_ui(self) -> None:
        vbox = QtWidgets.QVBoxLayout(self)
        vbox.setContentsMargins(18, 16, 18, 16)
        vbox.setSpacing(14)

        # Başlık ve Bilgi Kutusu
        self.banner = QtWidgets.QFrame()
        self.banner.setStyleSheet(
            "QFrame {"
            "  background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #1E3A8A, stop:1 #3B82F6);"
            "  border-radius: 6px;"
            "  padding: 12px;"
            "}"
        )
        b_box = QtWidgets.QHBoxLayout(self.banner)
        b_box.setContentsMargins(8, 4, 8, 4)

        b_txt = QtWidgets.QVBoxLayout()
        h_title = QtWidgets.QHBoxLayout()
        b_title = QtWidgets.QLabel("Pardus Hızlı Satış (TurkuazPOS) Entegrasyonu")
        b_title.setStyleSheet("color: white; font-size: 14px; font-weight: bold;")
        self._b_title = b_title
        h_title.addWidget(b_title)
        self.lbl_erp_badge = QtWidgets.QLabel("")
        h_title.addWidget(self.lbl_erp_badge)
        h_title.addStretch(1)
        b_txt.addLayout(h_title)
        b_desc = QtWidgets.QLabel(
            "Uygulamalar birbirinden %100 bağımsız çalışabilir. İsteğe bağlı olarak bu entegrasyonu "
            "açtığınızda fiyat değişimleri kasaya anında yansır, kasadaki satışlar muhasebeye otomatik akar."
        )
        b_desc.setWordWrap(True)
        b_desc.setStyleSheet("color: #E0E7FF; font-size: 11px;")
        self._b_desc = b_desc
        b_txt.addWidget(b_desc)
        b_box.addLayout(b_txt, 1)

        vbox.addWidget(self.banner)

        # Durum Şeridi
        status_bar = QtWidgets.QFrame()
        status_bar.setStyleSheet("background: #F8FAFC; border: 1px solid #E2E8F0; border-radius: 6px; padding: 8px;")
        s_box = QtWidgets.QHBoxLayout(status_bar)
        
        self.lbl_status = QtWidgets.QLabel("Bağlantı Durumu: Kontrol ediliyor...")
        self.lbl_status.setStyleSheet("font-weight: bold; font-size: 12px;")
        s_box.addWidget(self.lbl_status)
        s_box.addStretch(1)

        self.btn_pos_ac = QtWidgets.QPushButton("🚀 Hızlı Satış Kasasını Aç")
        self.btn_pos_ac.setStyleSheet(
            "QPushButton { background: #10B981; color: white; font-weight: bold; padding: 6px 14px; border-radius: 4px; }"
            "QPushButton:hover { background: #059669; }"
        )
        self.btn_pos_ac.clicked.connect(self._start_pos_app)
        s_box.addWidget(self.btn_pos_ac)

        vbox.addWidget(status_bar)

        # Sekmeli Ayar Ekranı
        tabs = QtWidgets.QTabWidget()
        
        # Sekme 1: Entegrasyon ve Ağ Ayarları
        tab_genel = QtWidgets.QWidget()
        fl = QtWidgets.QFormLayout(tab_genel)
        fl.setSpacing(12)
        fl.setContentsMargins(12, 14, 12, 14)

        self.chk_aktif = QtWidgets.QCheckBox("Hızlı Satış (POS) Entegrasyonunu Etkinleştir (Canlı Senkronizasyon)")
        self.chk_aktif.setStyleSheet("font-weight: bold; font-size: 12px; color: #1E293B;")
        self.chk_aktif.toggled.connect(self._on_aktif_toggled)
        fl.addRow("", self.chk_aktif)

        self.txt_pos_yolu = QtWidgets.QLineEdit()
        self.txt_pos_yolu.setPlaceholderText("/home/efrail/Projeler/pardushizlisatis")
        btn_goz_at = QtWidgets.QPushButton("Gözat...")
        btn_goz_at.clicked.connect(self._browse_pos_path)
        h_pos = QtWidgets.QHBoxLayout()
        h_pos.addWidget(self.txt_pos_yolu, 1)
        h_pos.addWidget(btn_goz_at)
        fl.addRow("Hızlı Satış Klasörü:", h_pos)

        self.spn_port = QtWidgets.QSpinBox()
        self.spn_port.setRange(1024, 65535)
        self.spn_port.setValue(5858)
        fl.addRow("Yerel Senkronizasyon Portu:", self.spn_port)

        self.chk_otomatik_fatura = QtWidgets.QCheckBox("POS Satışlarını Otomatik Perakende Satış Faturasına Dönüştür")
        self.chk_otomatik_fatura.setChecked(True)
        fl.addRow("", self.chk_otomatik_fatura)

        self.chk_otomatik_stok = QtWidgets.QCheckBox("Satılan Ürünlerin Stok Miktarını Muhasebeden Otomatik Düş")
        self.chk_otomatik_stok.setChecked(True)
        fl.addRow("", self.chk_otomatik_stok)

        tabs.addTab(tab_genel, "Genel / Ağ Ayarları")

        # Sekme 2: Bekleyen Fişler & Senkronizasyon Geçmişi
        tab_gecmis = QtWidgets.QWidget()
        g_box = QtWidgets.QVBoxLayout(tab_gecmis)
        g_box.setContentsMargins(10, 10, 10, 10)

        self.tbl_fisler = QtWidgets.QTableWidget(0, 6)
        self.tbl_fisler.setHorizontalHeaderLabels([
            "Fiş No", "Tarih", "Müşteri", "Ödeme Türü", "Tutar", "Muhasebe Durumu"
        ])
        self.tbl_fisler.horizontalHeader().setStretchLastSection(True)
        g_box.addWidget(self.tbl_fisler)

        btn_yenile_fis = QtWidgets.QPushButton("Fiş Listesini Yenile")
        btn_yenile_fis.clicked.connect(self._load_fis_gecmisi)
        g_box.addWidget(btn_yenile_fis, 0, QtCore.Qt.AlignRight)

        tabs.addTab(tab_gecmis, "Kasadan Gelen Satış Fişleri")

        vbox.addWidget(tabs, 1)

        # Alt Butonlar
        bottom_bar = QtWidgets.QHBoxLayout()
        self.btn_manuel_sync = QtWidgets.QPushButton("🔄 Şimdi Senkronize Et (Ürün Kataloğu Gönder)")
        self.btn_manuel_sync.clicked.connect(self._manual_sync_catalog)
        bottom_bar.addWidget(self.btn_manuel_sync)

        bottom_bar.addStretch(1)

        btn_kaydet = QtWidgets.QPushButton("Kaydet ve Kapat [F2]")
        btn_kaydet.setStyleSheet(
            "QPushButton { background: #1E3A8A; color: white; font-weight: bold; padding: 7px 18px; border-radius: 4px; }"
            "QPushButton:hover { background: #2B6CB0; }"
        )
        btn_kaydet.clicked.connect(self._save_and_close)
        bottom_bar.addWidget(btn_kaydet)

        btn_iptal = QtWidgets.QPushButton("Kapat [Esc]")
        btn_iptal.clicked.connect(self.reject)
        bottom_bar.addWidget(btn_iptal)

        vbox.addLayout(bottom_bar)

    def _browse_pos_path(self) -> None:
        d = QtWidgets.QFileDialog.getExistingDirectory(
            self, "Hızlı Satış Uygulama Klasörünü Seçin", self.txt_pos_yolu.text()
        )
        if d:
            self.txt_pos_yolu.setText(d)

    def _load_ayarlar(self) -> None:
        ayarlar = self.sync_service.get_ayarlar()
        self.chk_aktif.setChecked(bool(ayarlar.get("aktif", 0)))
        self.txt_pos_yolu.setText(ayarlar.get("pos_uygulama_yolu") or "")
        self.spn_port.setValue(int(ayarlar.get("sunucu_port") or 5858))
        self.chk_otomatik_fatura.setChecked(bool(ayarlar.get("otomatik_fatura_kesilsin", 1)))
        self.chk_otomatik_stok.setChecked(bool(ayarlar.get("otomatik_stok_dusulsun", 1)))
        self._load_fis_gecmisi()

    def _on_aktif_toggled(self, checked: bool) -> None:
        if checked:
            self.sync_service.port = self.spn_port.value()
            basarili = self.sync_service.start_server()
            if basarili:
                self.lbl_status.setText("🟢 Entegrasyon Etkin — Yerel Senkronizasyon Sunucusu Çalışıyor (Port: %d)" % self.spn_port.value())
                self.lbl_status.setStyleSheet("color: #059669; font-weight: bold;")
            else:
                self.lbl_status.setText("🟡 Entegrasyon Açık Fakat Sunucu Portu Beklemede")
        else:
            self.sync_service.stop_server()
            self.lbl_status.setText("⚪ Entegrasyon Devre Dışı (Uygulamalar Bağımsız Modda)")
            self.lbl_status.setStyleSheet("color: #64748B; font-weight: bold;")

    def _check_status(self) -> None:
        ayarlar = self.sync_service.get_ayarlar()
        if ayarlar.get("aktif"):
            self.lbl_status.setText("🟢 Entegrasyon Etkin — Yerel Senkronizasyon Sunucusu Hazır")
            self.lbl_status.setStyleSheet("color: #059669; font-weight: bold;")
        else:
            self.lbl_status.setText("⚪ Entegrasyon Devre Dışı (Uygulamalar Bağımsız Modda)")
            self.lbl_status.setStyleSheet("color: #64748B; font-weight: bold;")

    def _save_and_close(self) -> None:
        ayarlar = {
            "aktif": 1 if self.chk_aktif.isChecked() else 0,
            "pos_uygulama_yolu": self.txt_pos_yolu.text().strip(),
            "sunucu_port": self.spn_port.value(),
            "api_anahtari": "pardus-pos-secret-token",
            "otomatik_fatura_kesilsin": 1 if self.chk_otomatik_fatura.isChecked() else 0,
            "varsayilan_kasa_kodu": "100.01",
            "varsayilan_pos_banka_kodu": "108.01",
            "varsayilan_pesin_cari_kod": "120.PERAKENDE",
            "otomatik_stok_dusulsun": 1 if self.chk_otomatik_stok.isChecked() else 0,
        }
        self.sync_service.set_ayarlar(ayarlar)

        if ayarlar["aktif"]:
            self.sync_service.start_server()
        else:
            self.sync_service.stop_server()

        QtWidgets.QMessageBox.information(
            self,
            "Başarılı",
            "Hızlı Satış entegrasyon ayarları başarıyla kaydedildi.",
        )
        self.accept()

    def _start_pos_app(self) -> None:
        yol = self.txt_pos_yolu.text().strip()
        if not os.path.exists(yol):
            QtWidgets.QMessageBox.warning(
                self,
                "Uygulama Bulunamadı",
                f"Belirtilen klasörde Pardus Hızlı Satış bulunamadı:\n{yol}\n\n"
                "Uygulamanın kurulu olduğu dizini seçiniz.",
            )
            return

        try:
            # Bağımsız arka plan süreci olarak başlat
            subprocess.Popen(["npm", "run", "dev"], cwd=yol)
            QtWidgets.QMessageBox.information(
                self,
                "Hızlı Satış Başlatıldı",
                "Pardus Hızlı Satış (TurkuazPOS) başarıyla arka planda başlatıldı.",
            )
        except Exception as e:
            QtWidgets.QMessageBox.critical(
                self,
                "Başlatma Hatası",
                f"Hızlı Satış başlatılırken hata oluştu:\n{e}",
            )

    def _manual_sync_catalog(self) -> None:
        stoklar = self.repo.list_stok_kartlari(self.firma_id)
        if not stoklar:
            QtWidgets.QMessageBox.warning(self, "Bilgi", "Senkronize edilecek stok kartı bulunamadı.")
            return

        for s in stoklar:
            self.sync_service.urun_degisikligi_bildir("URUN_GUNCELLE", s["id"], dict(s))

        QtWidgets.QMessageBox.information(
            self,
            "Senkronizasyon Kuyruğuna Eklendi",
            f"Toplam {len(stoklar)} adet ürün ve fiyat bilgisi senkronizasyon kuyruğuna eklendi.\n"
            "Hızlı Satış kasası bağlandığında otomatik olarak güncellenecektir.",
        )

    def _load_fis_gecmisi(self) -> None:
        cursor = self.repo.conn.cursor()
        rows = cursor.execute(
            """
            SELECT p.fis_no, p.tarih, p.musteri_adi, p.odeme_turu, p.toplam_tutar,
                   p.muhasebe_fis_id, p.isletme_kayit_id, f.defter_turu
            FROM pos_gelen_fisler p
            LEFT JOIN firmalar f ON f.id = p.firma_id
            WHERE p.firma_id = ?
            ORDER BY p.id DESC LIMIT 50
            """,
            (self.firma_id,),
        ).fetchall()

        self.tbl_fisler.setRowCount(0)
        for r_idx, row in enumerate(rows):
            self.tbl_fisler.insertRow(r_idx)
            self.tbl_fisler.setItem(r_idx, 0, QtWidgets.QTableWidgetItem(str(row[0])))
            self.tbl_fisler.setItem(r_idx, 1, QtWidgets.QTableWidgetItem(str(row[1])))
            self.tbl_fisler.setItem(r_idx, 2, QtWidgets.QTableWidgetItem(str(row[2])))
            self.tbl_fisler.setItem(r_idx, 3, QtWidgets.QTableWidgetItem(str(row[3])))
            self.tbl_fisler.setItem(r_idx, 4, QtWidgets.QTableWidgetItem(f"{float(row[4]):,.2f} TL"))
            
            defter_turu = str(row[7] or "BILANCO").upper()
            if row[6]: # isletme_kayit_id
                durum_str = f"✅ İşletme Defteri (Gelir No: {row[6]})"
            elif row[5]: # muhasebe_fis_id
                durum_str = f"✅ Genel Muhasebe (Fiş No: {row[5]})"
            else:
                durum_str = "⏳ İşleniyor"
            self.tbl_fisler.setItem(r_idx, 5, QtWidgets.QTableWidgetItem(durum_str))
