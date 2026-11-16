"""BDP eğitim simülatörünün yerel taslak paketleme penceresi."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from PyQt5 import QtCore, QtGui, QtWidgets

from zirvepardus.bdp.models import BdpDeclaration, BdpManager, BdpPackage
from zirvepardus.bdp.styles import BDP_STYLE
from zirvepardus.db.repository import fmt_money


class BdpPackagingDialog(QtWidgets.QDialog):
    """Yerel eğitim taslaklarını paketleme simülasyonu."""

    def __init__(self, manager: BdpManager, firma_id: int, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self.manager = manager
        self.firma_id = firma_id
        self.last_package: BdpPackage | None = None

        self.setWindowTitle("BDP Eğitim Simülatörü — Taslak Paketleme")
        self.resize(900, 600)
        self.setMinimumSize(760, 500)
        self.setStyleSheet(BDP_STYLE)

        vbox = QtWidgets.QVBoxLayout(self)
        vbox.setSpacing(8)
        vbox.setContentsMargins(8, 8, 8, 8)

        # Açıklama
        info = QtWidgets.QLabel(
            "<b>Eğitim simülasyonu:</b> Yerel kayıtlı taslakları 'Ekle >>' ile seçip örnek paket "
            "dosyası oluşturabilirsiniz. Bu dosya resmî BDP paketi değildir; gönderim işlemi yalnızca "
            "uygulamanın yerel simülasyon veritabanında kayıt oluşturur."
        )
        info.setWordWrap(True)
        vbox.addWidget(info)

        # Çift Liste Alanı
        lists_layout = QtWidgets.QHBoxLayout()

        # Sol Liste: Kayıtlı Beyannameler
        v_sol = QtWidgets.QVBoxLayout()
        v_sol.addWidget(QtWidgets.QLabel("<b>Kayıtlı Beyannameler (Paketlenebilir):</b>"))
        self.tbl_kayitli = QtWidgets.QTableWidget(0, 4)
        self.tbl_kayitli.setHorizontalHeaderLabels(["Tür", "Dönem", "Mükellef", "Ödenecek"])
        self.tbl_kayitli.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_kayitli.horizontalHeader().setStretchLastSection(True)
        v_sol.addWidget(self.tbl_kayitli, 1)
        lists_layout.addLayout(v_sol, 1)

        # Orta Transfer Butonları
        v_btns = QtWidgets.QVBoxLayout()
        v_btns.setAlignment(QtCore.Qt.AlignCenter)
        v_btns.setSpacing(8)

        self.btn_ekle = QtWidgets.QPushButton("Ekle >>")
        self.btn_ekle.clicked.connect(self._add_selected)
        v_btns.addWidget(self.btn_ekle)

        self.btn_cikar = QtWidgets.QPushButton("<< Çıkar")
        self.btn_cikar.clicked.connect(self._remove_selected)
        v_btns.addWidget(self.btn_cikar)

        self.btn_tumunu_ekle = QtWidgets.QPushButton("Hepsini Ekle >>>")
        self.btn_tumunu_ekle.clicked.connect(self._add_all)
        v_btns.addWidget(self.btn_tumunu_ekle)

        lists_layout.addLayout(v_btns)

        # Sağ Liste: Paket İçeriği
        v_sag = QtWidgets.QVBoxLayout()
        v_sag.addWidget(QtWidgets.QLabel("<b>Pakete Dahil Edilen Beyannameler:</b>"))
        self.tbl_paket = QtWidgets.QTableWidget(0, 4)
        self.tbl_paket.setHorizontalHeaderLabels(["Tür", "Dönem", "Mükellef", "Ödenecek"])
        self.tbl_paket.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_paket.horizontalHeader().setStretchLastSection(True)
        v_sag.addWidget(self.tbl_paket, 1)
        lists_layout.addLayout(v_sag, 1)

        vbox.addLayout(lists_layout, 1)

        # Paket Adı Girişi
        pkg_box = QtWidgets.QHBoxLayout()
        pkg_box.addWidget(QtWidgets.QLabel("<b>Paket Dosya Adı:</b>"))
        self.txt_paket_adi = QtWidgets.QLineEdit()
        self.txt_paket_adi.setText(f"PAKET_{datetime.now().strftime('%Y%m%d_%H%M%S')}.bxml")
        pkg_box.addWidget(self.txt_paket_adi, 1)
        vbox.addLayout(pkg_box)

        # İşlem Log Konsolu
        self.txt_log = QtWidgets.QTextEdit()
        self.txt_log.setReadOnly(True)
        self.txt_log.setMaximumHeight(90)
        self.txt_log.append("BDP Paketleme Konsolu Hazır. Lütfen pakete eklenecek beyannameyi seçin.")
        vbox.addWidget(self.txt_log)

        # Alt Butonlar
        bot_bar = QtWidgets.QHBoxLayout()

        self.btn_paket_olustur = QtWidgets.QPushButton("Taslak Paketi Oluştur (.bxml)")
        self.btn_paket_olustur.clicked.connect(self._create_package_only)
        bot_bar.addWidget(self.btn_paket_olustur)

        self.btn_gonder = QtWidgets.QPushButton("Yerel Portal Simülasyonuna Kaydet")
        self.btn_gonder.clicked.connect(self._send_to_ebeyanname)
        bot_bar.addWidget(self.btn_gonder)

        self.btn_portal_ac = QtWidgets.QPushButton("Yerel e-Beyanname Simülasyonunu Aç")
        self.btn_portal_ac.clicked.connect(self._open_ebeyanname_portal)
        bot_bar.addWidget(self.btn_portal_ac)

        bot_bar.addStretch(1)

        btn_kapat = QtWidgets.QPushButton("Kapat")
        btn_kapat.clicked.connect(self.accept)
        bot_bar.addWidget(btn_kapat)

        vbox.addLayout(bot_bar)

        self._available_decls: list[BdpDeclaration] = []
        self._package_decls: list[BdpDeclaration] = []
        self._load_declarations()

    def _load_declarations(self) -> None:
        all_decls = self.manager.list_saved_declarations()
        if not all_decls and self.manager.active_declaration:
            all_decls = [self.manager.active_declaration]

        self._available_decls = list(all_decls)
        self._package_decls = []
        self._refresh_tables()

    def _refresh_tables(self) -> None:
        # Sol Tablo
        self.tbl_kayitli.setRowCount(len(self._available_decls))
        for r, d in enumerate(self._available_decls):
            d.calculate_results()
            self.tbl_kayitli.setItem(r, 0, QtWidgets.QTableWidgetItem(d.beyan_turu))
            self.tbl_kayitli.setItem(r, 1, QtWidgets.QTableWidgetItem(f"{d.donem_yil}/{d.donem_ay:02d}"))
            self.tbl_kayitli.setItem(r, 2, QtWidgets.QTableWidgetItem(d.unvan or d.ad))
            odenecek = float(d.sonuc_data.get("odenecek_vergi", 0.0))
            it_tut = QtWidgets.QTableWidgetItem(fmt_money(odenecek) + " TL")
            it_tut.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
            self.tbl_kayitli.setItem(r, 3, it_tut)

        # Sağ Tablo
        self.tbl_paket.setRowCount(len(self._package_decls))
        for r, d in enumerate(self._package_decls):
            d.calculate_results()
            self.tbl_paket.setItem(r, 0, QtWidgets.QTableWidgetItem(d.beyan_turu))
            self.tbl_paket.setItem(r, 1, QtWidgets.QTableWidgetItem(f"{d.donem_yil}/{d.donem_ay:02d}"))
            self.tbl_paket.setItem(r, 2, QtWidgets.QTableWidgetItem(d.unvan or d.ad))
            odenecek = float(d.sonuc_data.get("odenecek_vergi", 0.0))
            it_tut = QtWidgets.QTableWidgetItem(fmt_money(odenecek) + " TL")
            it_tut.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
            self.tbl_paket.setItem(r, 3, it_tut)

        # Otomatik paket adı güncelle
        if self._package_decls:
            first = self._package_decls[0]
            vkn = first.vergi_no or first.tc_kimlik_no or "VKN"
            self.txt_paket_adi.setText(f"{first.beyan_turu}_{first.donem_yil}{first.donem_ay:02d}_{vkn}.bxml")

    def _add_selected(self) -> None:
        r = self.tbl_kayitli.currentRow()
        if r >= 0 and r < len(self._available_decls):
            d = self._available_decls.pop(r)
            self._package_decls.append(d)
            self._refresh_tables()

    def _remove_selected(self) -> None:
        r = self.tbl_paket.currentRow()
        if r >= 0 and r < len(self._package_decls):
            d = self._package_decls.pop(r)
            self._available_decls.append(d)
            self._refresh_tables()

    def _add_all(self) -> None:
        self._package_decls.extend(self._available_decls)
        self._available_decls.clear()
        self._refresh_tables()

    def _create_package_only(self) -> BdpPackage | None:
        if not self._package_decls:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Beyanname Yok", "Lütfen pakete en az 1 adet beyanname ekleyin.")
            return None

        # Eğitim simülatörünün temel yerel kontrolleri
        tum_hatalar = []
        for d in self._package_decls:
            h = d.validate_local()
            if h:
                tum_hatalar.extend([f"[{d.beyan_turu}] {err}" for err in h])

        if tum_hatalar:
            hata_metni = "\n• " + "\n• ".join(tum_hatalar)
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.critical(
                    self,
                    "Yerel Ön Kontrol Hatası",
                    f"Taslak paket oluşturulamadı:\n{hata_metni}\n\n"
                    "Bu kontroller resmî GİB şematron doğrulaması değildir.",
                )
            self.txt_log.append(f"❌ Yerel ön kontrol: {len(tum_hatalar)} hata.")
            return None

        p_adi = self.txt_paket_adi.text().strip() or "BDP_PAKET.bxml"
        pkg = self.manager.create_package(self._package_decls, p_adi)
        self.last_package = pkg

        self.txt_log.append(f"✅ Eğitim taslak paketi oluşturuldu: {pkg.dosya_yolu}")
        self.txt_log.append(f"📦 Paketteki Beyanname Sayısı: {len(pkg.beyannameler)}")

        if QtWidgets.QApplication.platformName() != "offscreen":
            QtWidgets.QMessageBox.information(
                self,
                "Paket Oluşturuldu",
                f"BDP paketi başarıyla üretildi:\n\n"
                f"Dosya: {pkg.dosya_yolu}\n"
                f"Beyanname Sayısı: {len(pkg.beyannameler)}\n\n"
                "Bu yalnızca eğitim amaçlı taslak pakettir; resmî BDP paketi değildir.",
            )
        return pkg

    def _send_to_ebeyanname(self) -> None:
        pkg = self.last_package or self._create_package_only()
        if not pkg:
            return

        try:
            p_id = self.manager.send_package_to_ebeyanname(pkg, self.firma_id)
            self.txt_log.append(f"Eğitim simülasyonuna kaydedildi. Yerel kayıt no: {p_id}")

            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.information(
                    self,
                    "Yerel Eğitim Simülasyonuna Kaydedildi",
                    f"Taslak paket yerel eğitim simülasyonuna kaydedildi.\n\n"
                    f"Paket Adı: {pkg.paket_adi}\n"
                    f"Yerel kayıt no: #{p_id}\n\n"
                    "GİB'e veya ebyn.gib.gov.tr portalına veri gönderilmedi.",
                )
        except Exception as e:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.critical(self, "Simülasyon Hatası", f"Yerel kayıt oluşturulamadı:\n{e}")

    def _open_ebeyanname_portal(self) -> None:
        from zirvepardus.edonusum.main_window import EDonusumMainWindow

        win = EDonusumMainWindow(self.manager.repo, firma_id=self.firma_id)
        win.switch_portal(0)  # e-Beyanname sekmesi
        win.show()
        if QtWidgets.QApplication.platformName() != "offscreen":
            win.raise_()
            win.activateWindow()
