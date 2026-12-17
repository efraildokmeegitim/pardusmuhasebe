"""Zirve Finansman / Pardus Muhasebe tarzı Gider Pusulası (VUK 234) ve Müstahsil Makbuzu (VUK 235) modülleri.

Ön Muhasebe / Ticari İşlemler kapsamında:
- Gider Pusulası: Esnaf muaflığından yararlanan veya vergi mükellefi olmayan kişilerden yapılan
  mal ve hizmet alımları, telif ve hurda alımları için Gelir Vergisi stopajı ve isteğe bağlı KDV tevkifatı hesabı.
- Müstahsil Makbuzu: Çiftçilerden ve zirai üreticilerden doğrudan zirai mahsul alımları için
  GV Stopajı, SGK Bağ-Kur prim kesintisi ve Ticaret Borsası tescil payı hesabı; otomatik stok/hammadde girişi.
- Her iki belge Cari Hesap, Kasa/Banka ve Muhasebe (Bilanço: Mahsup Fişi / İşletme Defteri: Gider Sayfası) entegrasyonuna tam uyumludur.
"""

from __future__ import annotations

import uuid
from typing import Any, Callable
from PyQt5 import QtCore, QtGui, QtWidgets

from zirvepardus.db.repository import Repository, fmt_money
from zirvepardus.ui.widgets import (
    FunctionKeyBar,
    HtmlReportDialog,
    ItemPickerDialog,
    attach_combo_picker,
)


class GiderPusulasiModuleWidget(QtWidgets.QWidget):
    """Zirve Finansman Tarzı Gider Pusulası Düzenleme ve Takip Modülü [VUK 234]."""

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

        vbox = QtWidgets.QVBoxLayout(self)
        vbox.setContentsMargins(6, 6, 6, 4)
        vbox.setSpacing(6)

        # Başlık ve Üst Bar
        header = QtWidgets.QFrame()
        header.setStyleSheet("background:#F1F5F9; border:1px solid #CBD5E1; border-radius:5px; padding:4px;")
        hl = QtWidgets.QHBoxLayout(header)
        hl.setContentsMargins(6, 4, 6, 4)

        lbl_title = QtWidgets.QLabel("📄 Gider Pusulası Düzenleme & Listesi [VUK 234]")
        lbl_title.setFont(QtGui.QFont("DejaVu Sans", 11, QtGui.QFont.Bold))
        lbl_title.setStyleSheet("color:#1E293B;")
        hl.addWidget(lbl_title)
        hl.addStretch(1)

        btn_yeni = QtWidgets.QPushButton("➕ Yeni Pusula [F2]")
        btn_yeni.setObjectName("PrimaryBtn")
        btn_yeni.clicked.connect(self.new_form)
        hl.addWidget(btn_yeni)

        btn_yazdir = QtWidgets.QPushButton("🖨️ Yazdır / Önizle")
        btn_yazdir.clicked.connect(self.print_selected)
        hl.addWidget(btn_yazdir)

        btn_sil = QtWidgets.QPushButton("🗑️ Sil [Ctrl+Del]")
        btn_sil.setObjectName("DangerBtn")
        btn_sil.clicked.connect(self.delete_selected)
        hl.addWidget(btn_sil)

        if self.close_cb:
            btn_kapat = QtWidgets.QPushButton("✕ Kapat [Esc]")
            btn_kapat.clicked.connect(self.close_cb)
            hl.addWidget(btn_kapat)

        vbox.addWidget(header)

        from zirvepardus.ui.erp_adapter import get_active_erp_profile
        if get_active_erp_profile(parent) == "KLASIK":
            from zirvepardus.ui.zirve_classic_theme import apply_zirve_classic_to_widget, zirve_metal_btn

            header.setVisible(False)
            z_bar = QtWidgets.QHBoxLayout()
            z_bar.setSpacing(6)
            zb1 = zirve_metal_btn("Yeni Gider / Pusula (F3)", min_h=24, primary_blue=True)
            zb2 = zirve_metal_btn("Yazdır / Önizle (F12)", min_h=24)
            zb3 = zirve_metal_btn("Sil (Ctrl+Del)", min_h=24)
            zb_kart = zirve_metal_btn("Gider Kartı (F4)", min_h=24)
            zb_rap = zirve_metal_btn("Raporlar (F5)", min_h=24)
            zb_egider = zirve_metal_btn("e-Gider Gönder", text_color="#A00000", min_h=24)
            zb1.clicked.connect(self.new_form)
            zb2.clicked.connect(self.print_selected)
            zb3.clicked.connect(self.delete_selected)
            zb_kart.clicked.connect(self.open_gider_karti_dialog)
            zb_rap.clicked.connect(self.open_gider_rapor_dialog)
            zb_egider.clicked.connect(self._open_egider_paketi)
            self.zb_kart = zb_kart
            self.zb_rap = zb_rap
            self.zb_egider_gonder = zb_egider
            z_bar.addWidget(zb1, 1)
            z_bar.addWidget(zb_kart, 1)
            z_bar.addWidget(zb_rap, 1)
            z_bar.addWidget(zb_egider, 1)
            z_bar.addWidget(zb2, 1)
            z_bar.addWidget(zb3, 1)
            if self.close_cb:
                zb4 = zirve_metal_btn("Kapat (Esc)", text_color="#8B0000", min_h=24)
                zb4.clicked.connect(self.close_cb)
                z_bar.addWidget(zb4, 1)
            vbox.addLayout(z_bar)
            QtCore.QTimer.singleShot(0, lambda: apply_zirve_classic_to_widget(self))

        # Ana Bölüm (Splitter: Sol Form Girişi, Sağ Liste)
        splitter = QtWidgets.QSplitter(QtCore.Qt.Horizontal)

        # SOL: Veri Giriş Formu
        form_frame = QtWidgets.QFrame()
        form_frame.setObjectName("GiderFormFrame")
        form_frame.setMaximumWidth(460)
        form_frame.setStyleSheet("QFrame#GiderFormFrame { background:#FFFFFF; border:1px solid #E2E8F0; border-radius:6px; padding:6px; }")
        fl = QtWidgets.QVBoxLayout(form_frame)
        fl.setSpacing(8)

        lbl_form = QtWidgets.QLabel("Pusula Giriş Formu")
        lbl_form.setFont(QtGui.QFont("DejaVu Sans", 10, QtGui.QFont.Bold))
        lbl_form.setStyleSheet("color:#0F172A; border-bottom:1px solid #E2E8F0; padding-bottom:4px;")
        fl.addWidget(lbl_form)

        gl = QtWidgets.QGridLayout()
        gl.setSpacing(6)

        # Pusula No & Tarih
        gl.addWidget(QtWidgets.QLabel("Pusula No:"), 0, 0)
        self.txt_pusula_no = QtWidgets.QLineEdit()
        self.txt_pusula_no.setPlaceholderText("GP-2026-00001")
        gl.addWidget(self.txt_pusula_no, 0, 1)

        gl.addWidget(QtWidgets.QLabel("Tarih:"), 0, 2)
        self.date_tarih = QtWidgets.QDateEdit(QtCore.QDate.currentDate())
        self.date_tarih.setCalendarPopup(True)
        self.date_tarih.setDisplayFormat("yyyy-MM-dd")
        gl.addWidget(self.date_tarih, 0, 3)

        # Cari Seçimi
        gl.addWidget(QtWidgets.QLabel("Cari Seçimi:"), 1, 0)
        self.cmb_cari = QtWidgets.QComboBox()
        self.cmb_cari.currentIndexChanged.connect(self._on_cari_selected)
        gl.addWidget(
            attach_combo_picker(
                self.cmb_cari,
                "Cari Rehberi",
                headers=["Kod", "Ünvan / Ad"],
                rows_fn=self._get_cari_picker_rows,
                parent=self,
                on_add_new=self._quick_add_cari,
                add_new_label="➕ Yeni Cari Kartı [F3]",
            ),
            1, 1, 1, 3,
        )

        # Muhatap Ad Soyad & TCKN
        gl.addWidget(QtWidgets.QLabel("Muhatap Adı:"), 2, 0)
        self.txt_muhatap = QtWidgets.QLineEdit()
        self.txt_muhatap.setPlaceholderText("Vergi mükellefi olmayan kişi / esnaf")
        gl.addWidget(self.txt_muhatap, 2, 1)

        gl.addWidget(QtWidgets.QLabel("TC Kimlik No:"), 2, 2)
        self.txt_tckn = QtWidgets.QLineEdit()
        self.txt_tckn.setMaxLength(11)
        self.txt_tckn.setPlaceholderText("11 haneli TCKN")
        gl.addWidget(self.txt_tckn, 2, 3)

        # Adres & İşlem Türü
        gl.addWidget(QtWidgets.QLabel("Adres:"), 3, 0)
        self.txt_adres = QtWidgets.QLineEdit()
        gl.addWidget(self.txt_adres, 3, 1, 1, 3)

        gl.addWidget(QtWidgets.QLabel("İşlem Türü:"), 4, 0)
        self.cmb_islem_turu = QtWidgets.QComboBox()
        self.cmb_islem_turu.addItems(["HIZMET", "MAL", "TELIF", "HURDA"])
        self.cmb_islem_turu.currentTextChanged.connect(self._on_islem_turu_changed)
        gl.addWidget(self.cmb_islem_turu, 4, 1)

        gl.addWidget(QtWidgets.QLabel("Ödeme Şekli:"), 4, 2)
        self.cmb_odeme = QtWidgets.QComboBox()
        self.cmb_odeme.addItems(["NAKIT", "BANKA", "ACIK_HESAP"])
        gl.addWidget(self.cmb_odeme, 4, 3)

        # Açıklama
        gl.addWidget(QtWidgets.QLabel("Açıklama:"), 5, 0)
        self.txt_aciklama = QtWidgets.QLineEdit()
        self.txt_aciklama.setPlaceholderText("Yapılan iş, alınan hurda/hizmet açıklaması")
        gl.addWidget(self.txt_aciklama, 5, 1, 1, 3)

        # Tutarlar
        gl.addWidget(QtWidgets.QLabel("Brüt Tutar (TL):"), 6, 0)
        self.spn_brut = QtWidgets.QDoubleSpinBox()
        self.spn_brut.setRange(0.0, 99999999.99)
        self.spn_brut.setDecimals(2)
        self.spn_brut.valueChanged.connect(self._recalculate)
        gl.addWidget(self.spn_brut, 6, 1)

        gl.addWidget(QtWidgets.QLabel("GV Stopajı (%):"), 6, 2)
        self.spn_stopaj = QtWidgets.QDoubleSpinBox()
        self.spn_stopaj.setRange(0.0, 100.0)
        self.spn_stopaj.setValue(10.0)
        self.spn_stopaj.valueChanged.connect(self._recalculate)
        gl.addWidget(self.spn_stopaj, 6, 3)

        gl.addWidget(QtWidgets.QLabel("KDV Oranı (%):"), 7, 0)
        self.spn_kdv = QtWidgets.QDoubleSpinBox()
        self.spn_kdv.setRange(0.0, 100.0)
        self.spn_kdv.setValue(0.0)
        self.spn_kdv.valueChanged.connect(self._recalculate)
        gl.addWidget(self.spn_kdv, 7, 1)

        gl.addWidget(QtWidgets.QLabel("KDV Tevkifat (%):"), 7, 2)
        self.spn_tev = QtWidgets.QDoubleSpinBox()
        self.spn_tev.setRange(0.0, 100.0)
        self.spn_tev.setValue(0.0)
        self.spn_tev.valueChanged.connect(self._recalculate)
        gl.addWidget(self.spn_tev, 7, 3)

        fl.addLayout(gl)

        # Hesaplanan Özet Kutusu
        ozet_box = QtWidgets.QFrame()
        ozet_box.setStyleSheet("background:#F8FAFC; border:1px solid #CBD5E1; border-radius:4px; padding:8px;")
        ol = QtWidgets.QGridLayout(ozet_box)
        ol.setSpacing(4)

        ol.addWidget(QtWidgets.QLabel("Stopaj Kesintisi:"), 0, 0)
        self.lbl_stopaj_tutari = QtWidgets.QLabel("0,00 TL")
        self.lbl_stopaj_tutari.setStyleSheet("font-weight:bold; color:#DC2626;")
        ol.addWidget(self.lbl_stopaj_tutari, 0, 1)

        ol.addWidget(QtWidgets.QLabel("KDV Tutarı:"), 0, 2)
        self.lbl_kdv_tutari = QtWidgets.QLabel("0,00 TL")
        ol.addWidget(self.lbl_kdv_tutari, 0, 3)

        ol.addWidget(QtWidgets.QLabel("Ödenecek Net Tutar:"), 1, 0)
        self.lbl_net_tutar = QtWidgets.QLabel("0,00 TL")
        self.lbl_net_tutar.setFont(QtGui.QFont("DejaVu Sans", 11, QtGui.QFont.Bold))
        self.lbl_net_tutar.setStyleSheet("color:#15803D;")
        ol.addWidget(self.lbl_net_tutar, 1, 1, 1, 3)

        fl.addWidget(ozet_box)

        # Entegrasyon Onayı
        self.chk_entegre = QtWidgets.QCheckBox("Muhasebeye (Fiş / Defter) ve Kasa/Bankaya Otomatik Entegre Et")
        self.chk_entegre.setChecked(True)
        fl.addWidget(self.chk_entegre)

        # Kaydet Butonu
        btn_kaydet = QtWidgets.QPushButton("💾 Gider Pusulasını Kaydet [F2]")
        btn_kaydet.setObjectName("SuccessBtn")
        btn_kaydet.setMinimumHeight(34)
        btn_kaydet.clicked.connect(self.save_form)
        fl.addWidget(btn_kaydet)

        fl.addStretch(1)
        splitter.addWidget(form_frame)
        splitter.setSizes([430, 790])

        # SAĞ: Geçmiş Düzenlenen Pusulalar Tablosu
        list_frame = QtWidgets.QFrame()
        list_frame.setObjectName("GiderListFrame")
        list_frame.setStyleSheet("QFrame#GiderListFrame { background:#FFFFFF; border:1px solid #E2E8F0; border-radius:6px; padding:6px; }")
        ll = QtWidgets.QVBoxLayout(list_frame)
        ll.setSpacing(6)

        search_bar = QtWidgets.QHBoxLayout()
        search_bar.addWidget(QtWidgets.QLabel("🔎 Ara:"))
        self.txt_ara = QtWidgets.QLineEdit()
        self.txt_ara.setPlaceholderText("Pusula No, Muhatap veya TCKN ara...")
        self.txt_ara.textChanged.connect(self.refresh_table)
        search_bar.addWidget(self.txt_ara, 1)
        ll.addLayout(search_bar)

        self.table = QtWidgets.QTableWidget(0, 8)
        self.table.setHorizontalHeaderLabels([
            "Pusula No", "Tarih", "Muhatap / Cari Hesap", "İşlem Türü", "Brüt Tutar", "Stopaj", "Net Tutar", "Entegrasyon"
        ])
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QtWidgets.QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(28)

        # Başlık yüksekliği, kurumsal lacivert görünüm ve okunaklı dolgu (padding)
        header = self.table.horizontalHeader()
        header.setFixedHeight(38)
        header.setDefaultAlignment(QtCore.Qt.AlignCenter)
        header.setMinimumSectionSize(80)
        header.setStyleSheet(
            "QHeaderView::section {"
            "  background-color: #2E4D7B;"
            "  color: #FFFFFF;"
            "  font-weight: bold;"
            "  font-size: 11px;"
            "  padding: 6px 8px;"
            "  border: 1px solid #3B5F93;"
            "}"
        )
        self.table.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAsNeeded)

        for col_idx in range(8):
            header.setSectionResizeMode(col_idx, QtWidgets.QHeaderView.Interactive)

        self.table.setColumnWidth(0, 115)  # Pusula No
        self.table.setColumnWidth(1, 95)   # Tarih
        self.table.setColumnWidth(2, 220)  # Muhatap / Cari Hesap
        self.table.setColumnWidth(3, 100)  # İşlem Türü
        self.table.setColumnWidth(4, 110)  # Brüt Tutar
        self.table.setColumnWidth(5, 100)  # Stopaj
        self.table.setColumnWidth(6, 110)  # Net Tutar
        self.table.setColumnWidth(7, 105)  # Entegrasyon

        self.table.doubleClicked.connect(self.load_selected_to_form)
        ll.addWidget(self.table, 1)

        splitter.addWidget(list_frame)
        splitter.setSizes([360, 920])
        vbox.addWidget(splitter, 1)

        # Alt Fonksiyon Tuş Çubuğu
        f_bar = FunctionKeyBar(
            self,
            [
                ("F2", "Kaydet", self.save_form),
                ("F3", "Yeni Cari Kartı", self._quick_add_cari),
                ("F5", "Listeyi Yenile", self.refresh_table),
                ("Esc", "Kapat", self.close_cb or (lambda: None)),
            ],
        )
        vbox.addWidget(f_bar)

        self.refresh_cariler()
        self.new_form()
        self.refresh_table()

    def _handle_fkey(self, key: str) -> None:
        if key == "F2":
            self.save_form()
        elif key == "F5":
            self.refresh_table()
        elif key == "Esc" and self.close_cb:
            self.close_cb()

    def _get_cari_picker_rows(self) -> list[tuple[Any, list[str]]]:
        cariler = self.repo.list_cariler(self.firma_id)
        return [(c["id"], [c["kod"], c["unvan"]]) for c in cariler]

    def _quick_add_cari(self) -> Any:
        from zirvepardus.ui.cari_stok import CariKartDialog, CariModuleWidget
        dummy = CariModuleWidget(self.repo, self.firma_id, lambda: None, parent=self)
        dummy.new_cari_form()
        dlg = CariKartDialog(dummy)
        dlg.set_mode("NEW")
        if dlg.exec_() == QtWidgets.QDialog.Accepted and dummy.secili_cari_id:
            self.refresh_cariler()
            return dummy.secili_cari_id
        return None

    def refresh_cariler(self) -> None:
        self.cmb_cari.blockSignals(True)
        self.cmb_cari.clear()
        self.cmb_cari.addItem("-- Seçilmedi (Doğrudan Muhatap Girişi) --", None)
        cariler = self.repo.list_cariler(self.firma_id)
        for c in cariler:
            self.cmb_cari.addItem(f"{c['kod']} - {c['unvan']}", c["id"])
        self.cmb_cari.blockSignals(False)

    def _on_cari_selected(self) -> None:
        cari_id = self.cmb_cari.currentData()
        if not cari_id:
            return
        cari = self.repo.get_cari(cari_id)
        if cari:
            self.txt_muhatap.setText(cari.get("unvan", ""))
            self.txt_tckn.setText(cari.get("tc_kimlik_no") or cari.get("vergi_no") or "")
            self.txt_adres.setText(f"{cari.get('adres', '')} {cari.get('ilce', '')} {cari.get('il', '')}".strip())

    def _on_islem_turu_changed(self, text: str) -> None:
        # VUK 234 / GVK 94 Tipik stopaj oranları:
        # Hizmet: %10, Telif: %17 veya %20, Hurda: %2, Mal: %5
        if text == "HIZMET":
            self.spn_stopaj.setValue(10.0)
        elif text == "TELIF":
            self.spn_stopaj.setValue(17.0)
        elif text == "HURDA":
            self.spn_stopaj.setValue(2.0)
        elif text == "MAL":
            self.spn_stopaj.setValue(5.0)

    def _recalculate(self) -> None:
        calc = self.repo.calculate_gider_pusulasi(
            brut_tutar=self.spn_brut.value(),
            stopaj_orani=self.spn_stopaj.value(),
            kdv_orani=self.spn_kdv.value(),
            kdv_tevkifat_orani=self.spn_tev.value(),
        )
        self.lbl_stopaj_tutari.setText(fmt_money(calc["stopaj_tutari"]))
        self.lbl_kdv_tutari.setText(fmt_money(calc["kdv_tutari"]))
        self.lbl_net_tutar.setText(fmt_money(calc["net_tutar"]))

    def open_gider_karti_dialog(self) -> None:
        from zirvepardus.ui.zirve_finansman_dialogs import ZirveGiderKartiDialog

        dlg = ZirveGiderKartiDialog(self.repo, self.firma_id, parent=self)
        if dlg.exec_() == QtWidgets.QDialog.Accepted:
            self.refresh_all()
            self.veri_degisti.emit()

    def open_gider_rapor_dialog(self) -> None:
        from zirvepardus.ui.zirve_finansman_dialogs import ZirveGiderRaporDialog

        dlg = ZirveGiderRaporDialog(self.repo, self.firma_id, parent=self)
        dlg.exec_()

    def _open_egider_paketi(self) -> None:
        from zirvepardus.ui.e_belge_paketi import ZirveEBelgePaketiDialog

        ZirveEBelgePaketiDialog(self.repo, self.firma_id, mod="EGIDER", parent=self).exec_()

    def new_form(self) -> None:
        self.txt_pusula_no.setText(self.repo.next_gider_pusulasi_no(self.firma_id))
        self.date_tarih.setDate(QtCore.QDate.currentDate())
        self.cmb_cari.setCurrentIndex(0)
        self.txt_muhatap.clear()
        self.txt_tckn.clear()
        self.txt_adres.clear()
        self.txt_aciklama.clear()
        self.cmb_islem_turu.setCurrentText("HIZMET")
        self.cmb_odeme.setCurrentText("NAKIT")
        self.spn_brut.setValue(0.0)
        self.spn_stopaj.setValue(10.0)
        self.spn_kdv.setValue(0.0)
        self.spn_tev.setValue(0.0)
        self._recalculate()

    def save_form(self) -> None:
        muhatap = self.txt_muhatap.text().strip()
        if not muhatap:
            QtWidgets.QMessageBox.warning(self, "Eksik Bilgi", "Lütfen muhatap kişi adı veya cari seçimi yapınız.")
            return

        if self.spn_brut.value() <= 0:
            QtWidgets.QMessageBox.warning(self, "Tutar Hatası", "Lütfen 0'dan büyük bir brüt tutar giriniz.")
            return

        pusula_no = self.txt_pusula_no.text().strip() or self.repo.next_gider_pusulasi_no(self.firma_id)
        tarih = self.date_tarih.date().toString("yyyy-MM-dd")
        cari_id = self.cmb_cari.currentData()

        try:
            self.repo.save_gider_pusulasi(
                firma_id=self.firma_id,
                pusula_no=pusula_no,
                tarih=tarih,
                muhatap_ad_soyad=muhatap,
                tc_kimlik_no=self.txt_tckn.text().strip(),
                adres=self.txt_adres.text().strip(),
                islem_turu=self.cmb_islem_turu.currentText(),
                aciklama=self.txt_aciklama.text().strip(),
                brut_tutar=self.spn_brut.value(),
                stopaj_orani=self.spn_stopaj.value(),
                kdv_orani=self.spn_kdv.value(),
                kdv_tevkifat_orani=self.spn_tev.value(),
                odeme_sekli=self.cmb_odeme.currentText(),
                cari_id=cari_id,
                entegre_et=self.chk_entegre.isChecked(),
            )
            QtWidgets.QMessageBox.information(
                self, "Başarılı", f"{pusula_no} numaralı Gider Pusulası başarıyla kaydedildi ve entegre edildi."
            )
            self.refresh_table()
            self.new_form()
            self.veri_degisti.emit()
        except Exception as e:
            QtWidgets.QMessageBox.critical(self, "Kayıt Hatası", f"Gider pusulası kaydedilirken hata oluştu:\n{e}")

    def refresh_table(self) -> None:
        q = self.txt_ara.text().strip().lower()
        records = self.repo.list_gider_pusulalari(self.firma_id)
        if q:
            records = [
                r for r in records
                if q in r["pusula_no"].lower()
                or q in r["muhatap_ad_soyad"].lower()
                or q in (r["tc_kimlik_no"] or "").lower()
            ]

        self.table.setRowCount(len(records))
        for i, r in enumerate(records):
            vals = [
                r["pusula_no"],
                r["tarih"],
                r.get("cari_unvan") or r["muhatap_ad_soyad"],
                r["islem_turu"],
                fmt_money(r["brut_tutar"]),
                f"%{int(r['stopaj_orani'])} ({fmt_money(r['stopaj_tutari'])})",
                fmt_money(r["net_tutar"]),
                "✓ Evet" if r["entegre_edildi"] else "Hayır",
            ]
            for col, v in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(str(v))
                if col in (0, 1, 3, 7):
                    it.setTextAlignment(QtCore.Qt.AlignCenter)
                elif col in (4, 5, 6):
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                if col == 0:
                    it.setData(QtCore.Qt.UserRole, r)
                    it.setFont(QtGui.QFont("DejaVu Sans", 9, QtGui.QFont.Bold))
                self.table.setItem(i, col, it)

    def load_selected_to_form(self) -> None:
        r = self.table.currentRow()
        if r < 0:
            return
        it = self.table.item(r, 0)
        if not it:
            return
        data = it.data(QtCore.Qt.UserRole)
        if not data:
            return
        self.txt_pusula_no.setText(data["pusula_no"])
        self.date_tarih.setDate(QtCore.QDate.fromString(data["tarih"], "yyyy-MM-dd"))
        idx = self.cmb_cari.findData(data.get("cari_id"))
        if idx >= 0:
            self.cmb_cari.setCurrentIndex(idx)
        else:
            self.cmb_cari.setCurrentIndex(0)
        self.txt_muhatap.setText(data["muhatap_ad_soyad"])
        self.txt_tckn.setText(data.get("tc_kimlik_no") or "")
        self.txt_adres.setText(data.get("adres") or "")
        self.txt_aciklama.setText(data.get("aciklama") or "")
        self.cmb_islem_turu.setCurrentText(data.get("islem_turu", "HIZMET"))
        self.cmb_odeme.setCurrentText(data.get("odeme_sekli", "NAKIT"))
        self.spn_brut.setValue(float(data["brut_tutar"]))
        self.spn_stopaj.setValue(float(data["stopaj_orani"]))
        self.spn_kdv.setValue(float(data.get("kdv_orani", 0.0)))
        self.spn_tev.setValue(float(data.get("kdv_tevkifat_orani", 0.0)))
        self._recalculate()

    def print_selected(self) -> None:
        r = self.table.currentRow()
        if r < 0:
            QtWidgets.QMessageBox.information(self, "Seçim Yapınız", "Lütfen yazdırmak için listeden bir pusula seçiniz.")
            return
        it = self.table.item(r, 0)
        if not it:
            return
        data = it.data(QtCore.Qt.UserRole)
        if not data:
            return

        firma = self.repo.get_firma(self.firma_id) or {}
        html = f"""
        <!DOCTYPE html>
        <html>
        <head><meta charset="utf-8"/></head>
        <body style="font-family:'DejaVu Sans',Arial,sans-serif; color:#1C2833; font-size:11px; margin:20px;">
          <table style="width:100%; border-bottom:2px solid #0F2942; padding-bottom:8px; margin-bottom:15px;">
            <tr>
              <td style="width:60%;">
                <h2 style="margin:0; color:#0F2942;">{firma.get('unvan', 'ŞİRKET ÜNVANI')}</h2>
                <div style="color:#546E7A; font-size:10px;">
                  <b>Adres:</b> {firma.get('adres', '')} {firma.get('ilce', '')} / {firma.get('il', '')}<br/>
                  <b>VKN/TCKN:</b> {firma.get('vergi_no', '')} &nbsp;|&nbsp; <b>VD:</b> {firma.get('vergi_dairesi', '')}
                </div>
              </td>
              <td style="width:40%; text-align:right;">
                <div style="background:#1E4976; color:#FFF; padding:6px 12px; font-weight:bold; font-size:13px; border-radius:4px; display:inline-block;">
                  GİDER PUSULASI [VUK 234]
                </div>
                <div style="margin-top:6px; font-size:11px;"><b>Pusula No:</b> {data['pusula_no']}</div>
                <div style="font-size:11px;"><b>Tarih:</b> {data['tarih']}</div>
              </td>
            </tr>
          </table>

          <table style="width:100%; border:1px solid #CBD5E1; border-collapse:collapse; margin-bottom:15px;" border="1">
            <tr style="background:#F1F5F9; font-weight:bold;">
              <td colspan="2" style="padding:6px; color:#1E4976;">MUHATAP / İŞİ YAPAN BİLGİLERİ</td>
            </tr>
            <tr>
              <td style="padding:6px; width:50%;"><b>Adı Soyadı:</b> {data['muhatap_ad_soyad']}</td>
              <td style="padding:6px; width:50%;"><b>T.C. Kimlik No:</b> {data.get('tc_kimlik_no', '-')}</td>
            </tr>
            <tr>
              <td colspan="2" style="padding:6px;"><b>İkametgah Adresi:</b> {data.get('adres', '-')}</td>
            </tr>
          </table>

          <table style="width:100%; border:1px solid #CBD5E1; border-collapse:collapse; margin-bottom:15px;" border="1">
            <tr style="background:#F1F5F9; font-weight:bold; text-align:center;">
              <th style="padding:6px;">İşlem Türü</th>
              <th style="padding:6px;">Açıklama</th>
              <th style="padding:6px;">Brüt Tutar</th>
              <th style="padding:6px;">Stopaj Oranı</th>
              <th style="padding:6px;">Stopaj Tutarı</th>
              <th style="padding:6px;">Net Ödenen</th>
            </tr>
            <tr style="text-align:center;">
              <td style="padding:8px;">{data['islem_turu']}</td>
              <td style="padding:8px; text-align:left;">{data.get('aciklama', '-')}</td>
              <td style="padding:8px; text-align:right;">{fmt_money(data['brut_tutar'])}</td>
              <td style="padding:8px;">%{int(data['stopaj_orani'])}</td>
              <td style="padding:8px; text-align:right; color:#DC2626;">{fmt_money(data['stopaj_tutari'])}</td>
              <td style="padding:8px; text-align:right; font-weight:bold; color:#15803D;">{fmt_money(data['net_tutar'])}</td>
            </tr>
          </table>

          <table style="width:100%; margin-top:40px;">
            <tr>
              <td style="width:50%; text-align:center;">
                <b>TESLİM EDEN (Muhatap)</b><br/><br/><br/>
                {data['muhatap_ad_soyad']}<br/>İmza
              </td>
              <td style="width:50%; text-align:center;">
                <b>TESLİM ALAN (Firma Yetkilisi)</b><br/><br/><br/>
                Kaşe / İmza
              </td>
            </tr>
          </table>
        </body>
        </html>
        """
        dlg = HtmlReportDialog(f"Gider Pusulası - {data['pusula_no']}", html, default_pdf_name=f"GiderPusulasi_{data['pusula_no']}.pdf", parent=self)
        dlg.exec_()

    def delete_selected(self) -> None:
        r = self.table.currentRow()
        if r < 0:
            QtWidgets.QMessageBox.information(self, "Seçim Yapınız", "Lütfen silmek için bir pusula seçiniz.")
            return
        it = self.table.item(r, 0)
        if not it:
            return
        data = it.data(QtCore.Qt.UserRole)
        if not data:
            return

        res = QtWidgets.QMessageBox.question(
            self,
            "Silme Onayı",
            f"{data['pusula_no']} numaralı Gider Pusulasını ve bağlı tüm muhasebe/kasa kayıtlarını silmek istediğinize emin misiniz?",
            QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No,
        )
        if res == QtWidgets.QMessageBox.Yes:
            self.repo.delete_gider_pusulasi(data["id"])
            self.refresh_table()
            self.new_form()
            self.veri_degisti.emit()


class MustahsilMakbuzuModuleWidget(QtWidgets.QWidget):
    """Zirve Finansman Tarzı Müstahsil Makbuzu Düzenleme ve Envanter Modülü [VUK 235]."""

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

        vbox = QtWidgets.QVBoxLayout(self)
        vbox.setContentsMargins(6, 6, 6, 4)
        vbox.setSpacing(6)

        # Başlık ve Üst Bar
        header = QtWidgets.QFrame()
        header.setStyleSheet("background:#F1F5F9; border:1px solid #CBD5E1; border-radius:5px; padding:4px;")
        hl = QtWidgets.QHBoxLayout(header)
        hl.setContentsMargins(6, 4, 6, 4)

        lbl_title = QtWidgets.QLabel("🌾 Müstahsil Makbuzu Girişi & Mahsul Envanteri [VUK 235]")
        lbl_title.setFont(QtGui.QFont("DejaVu Sans", 11, QtGui.QFont.Bold))
        lbl_title.setStyleSheet("color:#1E293B;")
        hl.addWidget(lbl_title)
        hl.addStretch(1)

        btn_yeni = QtWidgets.QPushButton("➕ Yeni Makbuz [F2]")
        btn_yeni.setObjectName("PrimaryBtn")
        btn_yeni.clicked.connect(self.new_form)
        hl.addWidget(btn_yeni)

        btn_yazdir = QtWidgets.QPushButton("🖨️ Yazdır / Önizle")
        btn_yazdir.clicked.connect(self.print_selected)
        hl.addWidget(btn_yazdir)

        btn_sil = QtWidgets.QPushButton("🗑️ Sil [Ctrl+Del]")
        btn_sil.setObjectName("DangerBtn")
        btn_sil.clicked.connect(self.delete_selected)
        hl.addWidget(btn_sil)

        if self.close_cb:
            btn_kapat = QtWidgets.QPushButton("✕ Kapat [Esc]")
            btn_kapat.clicked.connect(self.close_cb)
            hl.addWidget(btn_kapat)

        vbox.addWidget(header)

        from zirvepardus.ui.erp_adapter import get_active_erp_profile
        if get_active_erp_profile(parent) == "KLASIK":
            from zirvepardus.ui.zirve_classic_theme import apply_zirve_classic_to_widget, zirve_metal_btn

            header.setVisible(False)
            z_bar = QtWidgets.QHBoxLayout()
            z_bar.setSpacing(6)
            zb1 = zirve_metal_btn("Yeni Makbuz (F3)", min_h=24, primary_blue=True)
            zb_emus = zirve_metal_btn("e-Müstahsil Gönder", text_color="#A00000", min_h=24)
            zb2 = zirve_metal_btn("Yazdır / Önizle (F12)", min_h=24)
            zb3 = zirve_metal_btn("Sil (Ctrl+Del)", min_h=24)
            zb1.clicked.connect(self.new_form)
            zb_emus.clicked.connect(self._open_emustahsil_paketi)
            zb2.clicked.connect(self.print_selected)
            zb3.clicked.connect(self.delete_selected)
            self.zb_emustahsil_gonder = zb_emus
            z_bar.addWidget(zb1, 1)
            z_bar.addWidget(zb_emus, 1)
            z_bar.addWidget(zb2, 1)
            z_bar.addWidget(zb3, 1)
            if self.close_cb:
                zb4 = zirve_metal_btn("Kapat (Esc)", text_color="#8B0000", min_h=24)
                zb4.clicked.connect(self.close_cb)
                z_bar.addWidget(zb4, 1)
            vbox.addLayout(z_bar)
            QtCore.QTimer.singleShot(0, lambda: apply_zirve_classic_to_widget(self))

        # Splitter: Sol Form Girişi, Sağ Liste
        splitter = QtWidgets.QSplitter(QtCore.Qt.Horizontal)

        # SOL: Veri Giriş Formu
        form_frame = QtWidgets.QFrame()
        form_frame.setObjectName("MustahsilFormFrame")
        form_frame.setMaximumWidth(460)
        form_frame.setStyleSheet("QFrame#MustahsilFormFrame { background:#FFFFFF; border:1px solid #E2E8F0; border-radius:6px; padding:6px; }")
        fl = QtWidgets.QVBoxLayout(form_frame)
        fl.setSpacing(8)

        lbl_form = QtWidgets.QLabel("Müstahsil Makbuzu Formu")
        lbl_form.setFont(QtGui.QFont("DejaVu Sans", 10, QtGui.QFont.Bold))
        lbl_form.setStyleSheet("color:#0F172A; border-bottom:1px solid #E2E8F0; padding-bottom:4px;")
        fl.addWidget(lbl_form)

        gl = QtWidgets.QGridLayout()
        gl.setSpacing(6)

        # Makbuz No & Tarih
        gl.addWidget(QtWidgets.QLabel("Makbuz No:"), 0, 0)
        self.txt_makbuz_no = QtWidgets.QLineEdit()
        self.txt_makbuz_no.setPlaceholderText("MM-2026-00001")
        gl.addWidget(self.txt_makbuz_no, 0, 1)

        gl.addWidget(QtWidgets.QLabel("Tarih:"), 0, 2)
        self.date_tarih = QtWidgets.QDateEdit(QtCore.QDate.currentDate())
        self.date_tarih.setCalendarPopup(True)
        self.date_tarih.setDisplayFormat("yyyy-MM-dd")
        gl.addWidget(self.date_tarih, 0, 3)

        # Çiftçi Cari Seçimi
        gl.addWidget(QtWidgets.QLabel("Çiftçi / Cari:"), 1, 0)
        self.cmb_cari = QtWidgets.QComboBox()
        self.cmb_cari.currentIndexChanged.connect(self._on_cari_selected)
        gl.addWidget(
            attach_combo_picker(
                self.cmb_cari,
                "Çiftçi / Cari Rehberi",
                headers=["Kod", "Ünvan / Ad"],
                rows_fn=self._get_cari_picker_rows,
                parent=self,
                on_add_new=self._quick_add_cari,
                add_new_label="➕ Yeni Çiftçi Kartı [F3]",
            ),
            1, 1, 1, 3,
        )

        # Çiftçi Adı & TCKN
        gl.addWidget(QtWidgets.QLabel("Çiftçi Adı:"), 2, 0)
        self.txt_ciftci = QtWidgets.QLineEdit()
        self.txt_ciftci.setPlaceholderText("Üretici çiftçi adı soyadı")
        gl.addWidget(self.txt_ciftci, 2, 1)

        gl.addWidget(QtWidgets.QLabel("TC Kimlik No:"), 2, 2)
        self.txt_tckn = QtWidgets.QLineEdit()
        self.txt_tckn.setMaxLength(11)
        gl.addWidget(self.txt_tckn, 2, 3)

        # ÇKS No & Adres
        gl.addWidget(QtWidgets.QLabel("ÇKS No:"), 3, 0)
        self.txt_cks = QtWidgets.QLineEdit()
        self.txt_cks.setPlaceholderText("Çiftçi Kayıt Sistemi Belge No")
        gl.addWidget(self.txt_cks, 3, 1)

        gl.addWidget(QtWidgets.QLabel("Adres / Köy:"), 3, 2)
        self.txt_adres = QtWidgets.QLineEdit()
        gl.addWidget(self.txt_adres, 3, 3)

        # Ürün / Stok Seçimi (Envantere doğrudan giriş)
        gl.addWidget(QtWidgets.QLabel("Mahsul / Stok:"), 4, 0)
        self.cmb_stok = QtWidgets.QComboBox()
        self.cmb_stok.currentIndexChanged.connect(self._on_stok_selected)
        gl.addWidget(
            attach_combo_picker(
                self.cmb_stok,
                "Stok / Mahsul Rehberi",
                headers=["Stok Kodu", "Mahsul / Ürün Adı", "Birim"],
                rows_fn=self._get_stok_picker_rows,
                parent=self,
                on_add_new=self._quick_add_stok,
                add_new_label="➕ Yeni Stok / Mahsul Kartı [F3]",
            ),
            4, 1, 1, 3,
        )

        # Miktar, Birim, Birim Fiyat
        gl.addWidget(QtWidgets.QLabel("Miktar:"), 5, 0)
        self.spn_miktar = QtWidgets.QDoubleSpinBox()
        self.spn_miktar.setRange(0.001, 9999999.0)
        self.spn_miktar.setValue(100.0)
        self.spn_miktar.valueChanged.connect(self._recalculate)
        gl.addWidget(self.spn_miktar, 5, 1)

        gl.addWidget(QtWidgets.QLabel("Birim:"), 5, 2)
        self.cmb_birim = QtWidgets.QComboBox()
        self.cmb_birim.addItems(["Kg", "Ton", "Litre", "Adet", "Kasa", "Çuval"])
        gl.addWidget(self.cmb_birim, 5, 3)

        gl.addWidget(QtWidgets.QLabel("Birim Fiyat (TL):"), 6, 0)
        self.spn_fiyat = QtWidgets.QDoubleSpinBox()
        self.spn_fiyat.setRange(0.0, 999999.99)
        self.spn_fiyat.setDecimals(2)
        self.spn_fiyat.valueChanged.connect(self._recalculate)
        gl.addWidget(self.spn_fiyat, 6, 1)

        gl.addWidget(QtWidgets.QLabel("Borsa Tescili:"), 6, 2)
        self.chk_borsa = QtWidgets.QCheckBox("Borsa Tescilli")
        self.chk_borsa.setChecked(True)
        self.chk_borsa.toggled.connect(self._on_borsa_toggled)
        gl.addWidget(self.chk_borsa, 6, 3)

        # Kesinti Oranları
        gl.addWidget(QtWidgets.QLabel("GV Stopaj (%):"), 7, 0)
        self.spn_stopaj = QtWidgets.QDoubleSpinBox()
        self.spn_stopaj.setRange(0.0, 10.0)
        self.spn_stopaj.setValue(2.0)
        self.spn_stopaj.valueChanged.connect(self._recalculate)
        gl.addWidget(self.spn_stopaj, 7, 1)

        gl.addWidget(QtWidgets.QLabel("SGK Bağ-Kur (%):"), 7, 2)
        self.spn_bagkur = QtWidgets.QDoubleSpinBox()
        self.spn_bagkur.setRange(0.0, 10.0)
        self.spn_bagkur.setValue(2.0)
        self.spn_bagkur.valueChanged.connect(self._recalculate)
        gl.addWidget(self.spn_bagkur, 7, 3)

        gl.addWidget(QtWidgets.QLabel("Borsa Tescil (%):"), 8, 0)
        self.spn_borsa_payi = QtWidgets.QDoubleSpinBox()
        self.spn_borsa_payi.setRange(0.0, 5.0)
        self.spn_borsa_payi.setValue(0.1)
        self.spn_borsa_payi.valueChanged.connect(self._recalculate)
        gl.addWidget(self.spn_borsa_payi, 8, 1)

        gl.addWidget(QtWidgets.QLabel("Ödeme Şekli:"), 8, 2)
        self.cmb_odeme = QtWidgets.QComboBox()
        self.cmb_odeme.addItems(["NAKIT", "BANKA", "ACIK_HESAP"])
        gl.addWidget(self.cmb_odeme, 8, 3)

        fl.addLayout(gl)

        # Hesaplama Özeti
        ozet_box = QtWidgets.QFrame()
        ozet_box.setStyleSheet("background:#F8FAFC; border:1px solid #CBD5E1; border-radius:4px; padding:8px;")
        ol = QtWidgets.QGridLayout(ozet_box)
        ol.setSpacing(4)

        ol.addWidget(QtWidgets.QLabel("Brüt Tutar:"), 0, 0)
        self.lbl_brut = QtWidgets.QLabel("0,00 TL")
        self.lbl_brut.setStyleSheet("font-weight:bold;")
        ol.addWidget(self.lbl_brut, 0, 1)

        ol.addWidget(QtWidgets.QLabel("GV Stopajı:"), 0, 2)
        self.lbl_stopaj = QtWidgets.QLabel("0,00 TL")
        self.lbl_stopaj.setStyleSheet("color:#DC2626;")
        ol.addWidget(self.lbl_stopaj, 0, 3)

        ol.addWidget(QtWidgets.QLabel("Bağ-Kur Kesintisi:"), 1, 0)
        self.lbl_bagkur = QtWidgets.QLabel("0,00 TL")
        self.lbl_bagkur.setStyleSheet("color:#DC2626;")
        ol.addWidget(self.lbl_bagkur, 1, 1)

        ol.addWidget(QtWidgets.QLabel("Borsa Tescil Ücreti:"), 1, 2)
        self.lbl_borsa_tutari = QtWidgets.QLabel("0,00 TL")
        self.lbl_borsa_tutari.setStyleSheet("color:#D97706;")
        ol.addWidget(self.lbl_borsa_tutari, 1, 3)

        ol.addWidget(QtWidgets.QLabel("Çiftçiye Net Ödenen:"), 2, 0)
        self.lbl_net = QtWidgets.QLabel("0,00 TL")
        self.lbl_net.setFont(QtGui.QFont("DejaVu Sans", 11, QtGui.QFont.Bold))
        self.lbl_net.setStyleSheet("color:#15803D;")
        ol.addWidget(self.lbl_net, 2, 1, 1, 3)

        fl.addWidget(ozet_box)

        # Entegrasyon Onayı
        self.chk_entegre = QtWidgets.QCheckBox("Stok Envanterine, Kasaya/Bankaya ve Muhasebeye Entegre Et")
        self.chk_entegre.setChecked(True)
        fl.addWidget(self.chk_entegre)

        # Kaydet Butonu
        btn_kaydet = QtWidgets.QPushButton("💾 Müstahsil Makbuzunu Kaydet [F2]")
        btn_kaydet.setObjectName("SuccessBtn")
        btn_kaydet.setMinimumHeight(34)
        btn_kaydet.clicked.connect(self.save_form)
        fl.addWidget(btn_kaydet)

        fl.addStretch(1)
        splitter.addWidget(form_frame)
        splitter.setSizes([430, 790])

        # SAĞ: Geçmiş Makbuzlar Tablosu
        list_frame = QtWidgets.QFrame()
        list_frame.setObjectName("MustahsilListFrame")
        list_frame.setStyleSheet("QFrame#MustahsilListFrame { background:#FFFFFF; border:1px solid #E2E8F0; border-radius:6px; padding:6px; }")
        ll = QtWidgets.QVBoxLayout(list_frame)
        ll.setSpacing(6)

        search_bar = QtWidgets.QHBoxLayout()
        search_bar.addWidget(QtWidgets.QLabel("🔎 Ara:"))
        self.txt_ara = QtWidgets.QLineEdit()
        self.txt_ara.setPlaceholderText("Makbuz No, Çiftçi veya Mahsul ara...")
        self.txt_ara.textChanged.connect(self.refresh_table)
        search_bar.addWidget(self.txt_ara, 1)
        ll.addLayout(search_bar)

        self.table = QtWidgets.QTableWidget(0, 9)
        self.table.setHorizontalHeaderLabels([
            "Makbuz No", "Tarih", "Çiftçi / Üretici", "Mahsul / Stok", "Miktar", "Brüt Bedel", "Kesintiler", "Net Ödenen", "Entegrasyon"
        ])
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QtWidgets.QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(28)

        # Başlık yüksekliği, kurumsal yeşil/lacivert görünüm ve okunaklı dolgu (padding)
        header = self.table.horizontalHeader()
        header.setFixedHeight(38)
        header.setDefaultAlignment(QtCore.Qt.AlignCenter)
        header.setMinimumSectionSize(80)
        header.setStyleSheet(
            "QHeaderView::section {"
            "  background-color: #1E4976;"
            "  color: #FFFFFF;"
            "  font-weight: bold;"
            "  font-size: 11px;"
            "  padding: 6px 8px;"
            "  border: 1px solid #2B5B8E;"
            "}"
        )
        self.table.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAsNeeded)

        for col_idx in range(9):
            header.setSectionResizeMode(col_idx, QtWidgets.QHeaderView.Interactive)

        self.table.setColumnWidth(0, 115)  # Makbuz No
        self.table.setColumnWidth(1, 95)   # Tarih
        self.table.setColumnWidth(2, 220)  # Çiftçi / Üretici
        self.table.setColumnWidth(3, 140)  # Mahsul / Stok
        self.table.setColumnWidth(4, 90)   # Miktar
        self.table.setColumnWidth(5, 105)  # Brüt Bedel
        self.table.setColumnWidth(6, 105)  # Kesintiler
        self.table.setColumnWidth(7, 110)  # Net Ödenen
        self.table.setColumnWidth(8, 105)  # Entegrasyon

        self.table.doubleClicked.connect(self.load_selected_to_form)
        ll.addWidget(self.table, 1)

        splitter.addWidget(list_frame)
        splitter.setSizes([360, 920])
        vbox.addWidget(splitter, 1)

        # Alt Fonksiyon Çubuğu
        f_bar = FunctionKeyBar(
            self,
            [
                ("F2", "Kaydet", self.save_form),
                ("F3", "Yeni Mahsul/Cari", self._quick_add_stok),
                ("F5", "Listeyi Yenile", self.refresh_table),
                ("Esc", "Kapat", self.close_cb or (lambda: None)),
            ],
        )
        vbox.addWidget(f_bar)

        self.refresh_cariler()
        self.refresh_stoklar()
        self.new_form()
        self.refresh_table()

    def _handle_fkey(self, key: str) -> None:
        if key == "F2":
            self.save_form()
        elif key == "F5":
            self.refresh_table()
        elif key == "Esc" and self.close_cb:
            self.close_cb()

    def _get_cari_picker_rows(self) -> list[tuple[Any, list[str]]]:
        cariler = self.repo.list_cariler(self.firma_id)
        return [(c["id"], [c["kod"], c["unvan"]]) for c in cariler]

    def _get_stok_picker_rows(self) -> list[tuple[Any, list[str]]]:
        stoklar = self.repo.list_stoklar(self.firma_id)
        return [(s["id"], [s["kod"], s["ad"], s["birim"]]) for s in stoklar]

    def _quick_add_cari(self) -> Any:
        from zirvepardus.ui.cari_stok import CariKartDialog, CariModuleWidget
        dummy = CariModuleWidget(self.repo, self.firma_id, lambda: None, parent=self)
        dummy.new_cari_form()
        dlg = CariKartDialog(dummy)
        dlg.set_mode("NEW")
        if dlg.exec_() == QtWidgets.QDialog.Accepted and dummy.secili_cari_id:
            self.refresh_cariler()
            return dummy.secili_cari_id
        return None

    def _quick_add_stok(self) -> Any:
        from zirvepardus.ui.cari_stok import StokKartDialog, StokModuleWidget
        dummy = StokModuleWidget(self.repo, self.firma_id, lambda: None, parent=self)
        dummy.new_stok_form()
        dlg = StokKartDialog(dummy)
        dlg.set_mode("NEW")
        if dlg.exec_() == QtWidgets.QDialog.Accepted and dummy.secili_stok_id:
            self.refresh_stoklar()
            return dummy.secili_stok_id
        return None

    def refresh_cariler(self) -> None:
        self.cmb_cari.blockSignals(True)
        self.cmb_cari.clear()
        self.cmb_cari.addItem("-- Seçilmedi (Doğrudan Çiftçi Girişi) --", None)
        cariler = self.repo.list_cariler(self.firma_id)
        for c in cariler:
            self.cmb_cari.addItem(f"{c['kod']} - {c['unvan']}", c["id"])
        self.cmb_cari.blockSignals(False)

    def refresh_stoklar(self) -> None:
        self.cmb_stok.blockSignals(True)
        self.cmb_stok.clear()
        self.cmb_stok.addItem("-- Stok Kartı Seçiniz --", None)
        stoklar = self.repo.list_stoklar(self.firma_id)
        for s in stoklar:
            self.cmb_stok.addItem(f"{s['kod']} - {s['ad']}", s["id"])
        self.cmb_stok.blockSignals(False)

    def _on_cari_selected(self) -> None:
        cari_id = self.cmb_cari.currentData()
        if not cari_id:
            return
        cari = self.repo.get_cari(cari_id)
        if cari:
            self.txt_ciftci.setText(cari.get("unvan", ""))
            self.txt_tckn.setText(cari.get("tc_kimlik_no") or cari.get("vergi_no") or "")
            self.txt_adres.setText(f"{cari.get('adres', '')} {cari.get('ilce', '')} {cari.get('il', '')}".strip())

    def _on_stok_selected(self) -> None:
        stok_id = self.cmb_stok.currentData()
        if not stok_id:
            return
        stok = self.repo.get_stok(stok_id)
        if stok:
            idx = self.cmb_birim.findText(stok.get("birim", "Kg"))
            if idx >= 0:
                self.cmb_birim.setCurrentIndex(idx)
            if float(stok.get("alis_fiyati", 0.0)) > 0:
                self.spn_fiyat.setValue(float(stok["alis_fiyati"]))

    def _on_borsa_toggled(self, checked: bool) -> None:
        # Borsa tescilli alımlarda stopaj oranı %2 (hayvansal %1), tescilsizlerde %4 (hayvansal %2)
        if checked:
            self.spn_stopaj.setValue(2.0)
            self.spn_borsa_payi.setValue(0.1)
        else:
            self.spn_stopaj.setValue(4.0)
            self.spn_borsa_payi.setValue(0.0)
        self._recalculate()

    def _recalculate(self) -> None:
        calc = self.repo.calculate_mustahsil_makbuzu(
            miktar=self.spn_miktar.value(),
            birim_fiyat=self.spn_fiyat.value(),
            gv_stopaj_orani=self.spn_stopaj.value(),
            bagkur_kesinti_orani=self.spn_bagkur.value(),
            borsa_tescil_orani=self.spn_borsa_payi.value(),
        )
        self.lbl_brut.setText(fmt_money(calc["brut_tutar"]))
        self.lbl_stopaj.setText(fmt_money(calc["gv_stopaj_tutari"]))
        self.lbl_bagkur.setText(fmt_money(calc["bagkur_tutari"]))
        self.lbl_borsa_tutari.setText(fmt_money(calc["borsa_tutari"]))
        self.lbl_net.setText(fmt_money(calc["net_odenen"]))

    def new_form(self) -> None:
        self.txt_makbuz_no.setText(self.repo.next_mustahsil_makbuzu_no(self.firma_id))
        self.date_tarih.setDate(QtCore.QDate.currentDate())
        self.cmb_cari.setCurrentIndex(0)
        self.txt_ciftci.clear()
        self.txt_tckn.clear()
        self.txt_cks.clear()
        self.txt_adres.clear()
        self.cmb_stok.setCurrentIndex(0)
        self.spn_miktar.setValue(100.0)
        self.cmb_birim.setCurrentText("Kg")
        self.spn_fiyat.setValue(0.0)
        self.chk_borsa.setChecked(True)
        self.spn_stopaj.setValue(2.0)
        self.spn_bagkur.setValue(2.0)
        self.spn_borsa_payi.setValue(0.1)
        self.cmb_odeme.setCurrentText("NAKIT")
        self._recalculate()

    def save_form(self) -> None:
        ciftci = self.txt_ciftci.text().strip()
        if not ciftci:
            QtWidgets.QMessageBox.warning(self, "Eksik Bilgi", "Lütfen çiftçi / üretici adı giriniz.")
            return

        if self.spn_miktar.value() <= 0 or self.spn_fiyat.value() <= 0:
            QtWidgets.QMessageBox.warning(self, "Tutar Hatası", "Lütfen miktar ve birim fiyatı 0'dan büyük giriniz.")
            return

        stok_id = self.cmb_stok.currentData()
        stok = self.repo.get_stok(stok_id) if stok_id else None
        urun_kodu = stok.get("kod", "") if stok else "ZIRAI-01"
        urun_adi = stok.get("ad", "") if stok else "Zirai Mahsul"

        makbuz_no = self.txt_makbuz_no.text().strip() or self.repo.next_mustahsil_makbuzu_no(self.firma_id)
        tarih = self.date_tarih.date().toString("yyyy-MM-dd")
        cari_id = self.cmb_cari.currentData()

        try:
            self.repo.save_mustahsil_makbuzu(
                firma_id=self.firma_id,
                makbuz_no=makbuz_no,
                tarih=tarih,
                ciftci_ad_soyad=ciftci,
                tc_kimlik_no=self.txt_tckn.text().strip(),
                ciftci_kayit_no=self.txt_cks.text().strip(),
                adres=self.txt_adres.text().strip(),
                urun_kodu=urun_kodu,
                urun_adi=urun_adi,
                miktar=self.spn_miktar.value(),
                birim=self.cmb_birim.currentText(),
                birim_fiyat=self.spn_fiyat.value(),
                gv_stopaj_orani=self.spn_stopaj.value(),
                bagkur_kesinti_orani=self.spn_bagkur.value(),
                borsa_tescil_orani=self.spn_borsa_payi.value(),
                borsa_tescilli=self.chk_borsa.isChecked(),
                odeme_sekli=self.cmb_odeme.currentText(),
                cari_id=cari_id,
                entegre_et=self.chk_entegre.isChecked(),
            )
            QtWidgets.QMessageBox.information(
                self, "Başarılı", f"{makbuz_no} numaralı Müstahsil Makbuzu başarıyla kaydedildi, stok ve muhasebe entegrasyonu sağlandı."
            )
            self.refresh_table()
            self.new_form()
            self.veri_degisti.emit()
        except Exception as e:
            QtWidgets.QMessageBox.critical(self, "Kayıt Hatası", f"Müstahsil makbuzu kaydedilirken hata oluştu:\n{e}")

    def refresh_table(self) -> None:
        q = self.txt_ara.text().strip().lower()
        records = self.repo.list_mustahsil_makbuzlari(self.firma_id)
        if q:
            records = [
                r for r in records
                if q in r["makbuz_no"].lower()
                or q in r["ciftci_ad_soyad"].lower()
                or q in r["urun_adi"].lower()
            ]

        self.table.setRowCount(len(records))
        for i, r in enumerate(records):
            toplam_kesinti = float(r["gv_stopaj_tutari"]) + float(r["bagkur_tutari"]) + float(r["borsa_tutari"])
            vals = [
                r["makbuz_no"],
                r["tarih"],
                r.get("cari_unvan") or r["ciftci_ad_soyad"],
                r["urun_adi"],
                f"{float(r['miktar']):.2f} {r['birim']}",
                fmt_money(r["brut_tutar"]),
                fmt_money(toplam_kesinti),
                fmt_money(r["net_odenen"]),
                "✓ Evet" if r["entegre_edildi"] else "Hayır",
            ]
            for col, v in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(str(v))
                if col in (0, 1, 4, 8):
                    it.setTextAlignment(QtCore.Qt.AlignCenter)
                elif col in (5, 6, 7):
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                if col == 0:
                    it.setData(QtCore.Qt.UserRole, r)
                    it.setFont(QtGui.QFont("DejaVu Sans", 9, QtGui.QFont.Bold))
                self.table.setItem(i, col, it)

    def load_selected_to_form(self) -> None:
        r = self.table.currentRow()
        if r < 0:
            return
        it = self.table.item(r, 0)
        if not it:
            return
        data = it.data(QtCore.Qt.UserRole)
        if not data:
            return
        self.txt_makbuz_no.setText(data["makbuz_no"])
        self.date_tarih.setDate(QtCore.QDate.fromString(data["tarih"], "yyyy-MM-dd"))
        idx = self.cmb_cari.findData(data.get("cari_id"))
        if idx >= 0:
            self.cmb_cari.setCurrentIndex(idx)
        else:
            self.cmb_cari.setCurrentIndex(0)
        self.txt_ciftci.setText(data["ciftci_ad_soyad"])
        self.txt_tckn.setText(data.get("tc_kimlik_no") or "")
        self.txt_cks.setText(data.get("ciftci_kayit_no") or "")
        self.txt_adres.setText(data.get("adres") or "")
        self.spn_miktar.setValue(float(data["miktar"]))
        idx_b = self.cmb_birim.findText(data.get("birim", "Kg"))
        if idx_b >= 0:
            self.cmb_birim.setCurrentIndex(idx_b)
        self.spn_fiyat.setValue(float(data["birim_fiyat"]))
        self.chk_borsa.setChecked(bool(data.get("borsa_tescilli", 1)))
        self.spn_stopaj.setValue(float(data["gv_stopaj_orani"]))
        self.spn_bagkur.setValue(float(data["bagkur_kesinti_orani"]))
        self.spn_borsa_payi.setValue(float(data.get("borsa_tescil_orani", 0.0)))
        self.cmb_odeme.setCurrentText(data.get("odeme_sekli", "NAKIT"))
        self._recalculate()

    def print_selected(self) -> None:
        r = self.table.currentRow()
        if r < 0:
            QtWidgets.QMessageBox.information(self, "Seçim Yapınız", "Lütfen yazdırmak için listeden bir makbuz seçiniz.")
            return
        it = self.table.item(r, 0)
        if not it:
            return
        data = it.data(QtCore.Qt.UserRole)
        if not data:
            return

        firma = self.repo.get_firma(self.firma_id) or {}
        toplam_kesinti = float(data["gv_stopaj_tutari"]) + float(data["bagkur_tutari"]) + float(data["borsa_tutari"])
        html = f"""
        <!DOCTYPE html>
        <html>
        <head><meta charset="utf-8"/></head>
        <body style="font-family:'DejaVu Sans',Arial,sans-serif; color:#1C2833; font-size:11px; margin:20px;">
          <table style="width:100%; border-bottom:2px solid #2E7D32; padding-bottom:8px; margin-bottom:15px;">
            <tr>
              <td style="width:60%;">
                <h2 style="margin:0; color:#1E4976;">{firma.get('unvan', 'ŞİRKET ÜNVANI')}</h2>
                <div style="color:#546E7A; font-size:10px;">
                  <b>Adres:</b> {firma.get('adres', '')} {firma.get('ilce', '')} / {firma.get('il', '')}<br/>
                  <b>VKN/TCKN:</b> {firma.get('vergi_no', '')} &nbsp;|&nbsp; <b>VD:</b> {firma.get('vergi_dairesi', '')}
                </div>
              </td>
              <td style="width:40%; text-align:right;">
                <div style="background:#2E7D32; color:#FFF; padding:6px 12px; font-weight:bold; font-size:13px; border-radius:4px; display:inline-block;">
                  MÜSTAHSİL MAKBUZU [VUK 235]
                </div>
                <div style="margin-top:6px; font-size:11px;"><b>Makbuz No:</b> {data['makbuz_no']}</div>
                <div style="font-size:11px;"><b>Tarih:</b> {data['tarih']}</div>
              </td>
            </tr>
          </table>

          <table style="width:100%; border:1px solid #CBD5E1; border-collapse:collapse; margin-bottom:15px;" border="1">
            <tr style="background:#F1F5F9; font-weight:bold;">
              <td colspan="2" style="padding:6px; color:#2E7D32;">ÇİFTÇİ / MÜSTAHSİL BİLGİLERİ</td>
            </tr>
            <tr>
              <td style="padding:6px; width:50%;"><b>Çiftçi Adı Soyadı:</b> {data['ciftci_ad_soyad']}</td>
              <td style="padding:6px; width:50%;"><b>T.C. Kimlik No:</b> {data.get('tc_kimlik_no', '-')}</td>
            </tr>
            <tr>
              <td style="padding:6px;"><b>ÇKS Belge No:</b> {data.get('ciftci_kayit_no', '-')}</td>
              <td style="padding:6px;"><b>İkamet / Köy:</b> {data.get('adres', '-')}</td>
            </tr>
          </table>

          <table style="width:100%; border:1px solid #CBD5E1; border-collapse:collapse; margin-bottom:15px;" border="1">
            <tr style="background:#F1F5F9; font-weight:bold; text-align:center;">
              <th style="padding:6px;">Mahsul Kodu</th>
              <th style="padding:6px;">Mahsul Cinsi</th>
              <th style="padding:6px;">Miktar</th>
              <th style="padding:6px;">Birim Fiyat</th>
              <th style="padding:6px;">Brüt Tutar</th>
            </tr>
            <tr style="text-align:center;">
              <td style="padding:8px;">{data['urun_kodu']}</td>
              <td style="padding:8px; text-align:left;">{data['urun_adi']}</td>
              <td style="padding:8px;">{float(data['miktar']):.2f} {data['birim']}</td>
              <td style="padding:8px; text-align:right;">{fmt_money(data['birim_fiyat'])}</td>
              <td style="padding:8px; text-align:right; font-weight:bold;">{fmt_money(data['brut_tutar'])}</td>
            </tr>
          </table>

          <div style="float:right; width:340px; margin-bottom:20px;">
            <table style="width:100%; border-collapse:collapse; border:1px solid #CBD5E1;" border="1">
              <tr>
                <td style="padding:4px 8px;"><b>Brüt Mahsul Bedeli:</b></td>
                <td style="padding:4px 8px; text-align:right;">{fmt_money(data['brut_tutar'])}</td>
              </tr>
              <tr>
                <td style="padding:4px 8px; color:#DC2626;">Gelir Vergisi Stopajı (%{data['gv_stopaj_orani']}):</td>
                <td style="padding:4px 8px; text-align:right; color:#DC2626;">-{fmt_money(data['gv_stopaj_tutari'])}</td>
              </tr>
              <tr>
                <td style="padding:4px 8px; color:#DC2626;">SGK Bağ-Kur Kesintisi (%{data['bagkur_kesinti_orani']}):</td>
                <td style="padding:4px 8px; text-align:right; color:#DC2626;">-{fmt_money(data['bagkur_tutari'])}</td>
              </tr>
              <tr>
                <td style="padding:4px 8px; color:#D97706;">Ticaret Borsası Tescil Payı (%{data['borsa_tescil_orani']}):</td>
                <td style="padding:4px 8px; text-align:right; color:#D97706;">-{fmt_money(data['borsa_tutari'])}</td>
              </tr>
              <tr style="background:#F0FDF4; font-size:12px;">
                <td style="padding:6px 8px; font-weight:bold; color:#15803D;">ÇİFTÇİYE ÖDENEN NET BEDEL:</td>
                <td style="padding:6px 8px; text-align:right; font-weight:bold; color:#15803D;">{fmt_money(data['net_odenen'])}</td>
              </tr>
            </table>
          </div>
          <div style="clear:both;"></div>

          <table style="width:100%; margin-top:30px;">
            <tr>
              <td style="width:50%; text-align:center;">
                <b>TESLİM EDEN (Müstahsil / Çiftçi)</b><br/><br/><br/>
                {data['ciftci_ad_soyad']}<br/>İmza
              </td>
              <td style="width:50%; text-align:center;">
                <b>TESLİM ALAN (Tüccar / Firma Yetkilisi)</b><br/><br/><br/>
                Kaşe / İmza
              </td>
            </tr>
          </table>
        </body>
        </html>
        """
        dlg = HtmlReportDialog(f"Müstahsil Makbuzu - {data['makbuz_no']}", html, default_pdf_name=f"MustahsilMakbuzu_{data['makbuz_no']}.pdf", parent=self)
        dlg.exec_()

    def delete_selected(self) -> None:
        r = self.table.currentRow()
        if r < 0:
            QtWidgets.QMessageBox.information(self, "Seçim Yapınız", "Lütfen silmek için bir makbuz seçiniz.")
            return
        it = self.table.item(r, 0)
        if not it:
            return
        data = it.data(QtCore.Qt.UserRole)
        if not data:
            return

        res = QtWidgets.QMessageBox.question(
            self,
            "Silme Onayı",
            f"{data['makbuz_no']} numaralı Müstahsil Makbuzunu ve bağlı stok/muhasebe/kasa kayıtlarını silmek istediğinize emin misiniz?",
            QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No,
        )
        if res == QtWidgets.QMessageBox.Yes:
            self.repo.delete_mustahsil_makbuzu(data["id"])
            self.refresh_table()
            self.new_form()
            self.veri_degisti.emit()

    def _open_emustahsil_paketi(self) -> None:
        from zirvepardus.ui.e_belge_paketi import ZirveEBelgePaketiDialog

        ZirveEBelgePaketiDialog(self.repo, self.firma_id, mod="EMUSTAHSIL", parent=self).exec_()
