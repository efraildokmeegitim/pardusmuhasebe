"""Zirve Finansman tarzı Hızlı Fiş ve Üstad Fiş Modülleri."""

from __future__ import annotations

from typing import Any

from PyQt5 import QtCore, QtGui, QtWidgets

from zirvepardus.config import BELGE_TURLERI, FIS_TURLERI, KDV_ORANLARI
from zirvepardus.db.repository import Repository, fmt_money
from zirvepardus.ui.widgets import HesapRehberiDialog


ISLEM_YONLERI = [
    ("ALIS_GIDER", "Alış / Gider (Ana + KDV Borç, Karşı Alacak)"),
    ("SATIS_GELIR", "Satış / Gelir (Karşı Borç, Ana + KDV Alacak)"),
    ("TAHSILAT", "Tahsilat (Karşı Kasa/Banka Borç, Ana Alacak)"),
    ("ODEME", "Ödeme / Virman (Ana Borç, Karşı Alacak)"),
]


def _parse_float(text: str) -> float:
    if not text:
        return 0.0
    t = str(text).strip().replace(" ", "")
    if "," in t and "." in t:
        if t.rfind(",") > t.rfind("."):
            t = t.replace(".", "").replace(",", ".")
        else:
            t = t.replace(",", "")
    elif "," in t:
        t = t.replace(",", ".")
    try:
        return float(t)
    except ValueError:
        return 0.0


class HizliFisWidget(QtWidgets.QWidget):
    """Zirve Finansman Hızlı Fiş İşlemleri: Şablonlu, otomatik KDV/Stopajlı hızlı yevmiye üretimi."""

    fis_olusturuldu = QtCore.pyqtSignal(list)
    gride_aktar = QtCore.pyqtSignal(list, str, str, str)  # satirlar, fis_turu, tarih, aciklama

    def __init__(self, repo: Repository, firma_id: int, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self._kuyruk: list[dict[str, Any]] = []
        self._sablonlar: list[dict[str, Any]] = []
        self._build_ui()
        self.refresh_sablonlar()

    def _build_ui(self) -> None:
        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(6, 6, 6, 6)
        root.setSpacing(8)

        # Üst Bilgi Şeridi
        banner = QtWidgets.QLabel(
            "⚡ Hızlı Fiş İşlemleri — Hazır şablonlarla tek satırda otomatik KDV (191/391) ve Stopaj (360) hesaplayarak "
            "anında dengeli yevmiye fişi oluşturun veya Fiş Girişi ızgarasına aktarın."
        )
        banner.setStyleSheet(
            "background:#EFF6FF; color:#1E3A8A; border:1px solid #BFDBFE; padding:6px 10px; border-radius:4px; font-weight:bold;"
        )
        banner.setWordWrap(True)
        root.addWidget(banner)

        # 1. Şablon Seçim ve Yönetim Çubuğu
        sablon_box = QtWidgets.QGroupBox("1. Hızlı Fiş Şablonu Seçimi")
        s_lay = QtWidgets.QHBoxLayout(sablon_box)
        s_lay.addWidget(QtWidgets.QLabel("Hazır / Özel Şablon:"))
        self.cmb_sablon = QtWidgets.QComboBox()
        self.cmb_sablon.setMinimumWidth(280)
        self.cmb_sablon.currentIndexChanged.connect(self._on_sablon_selected)
        s_lay.addWidget(self.cmb_sablon, 1)

        self.btn_sablon_kaydet = QtWidgets.QPushButton("💾 Mevcut Ayarı Şablon Kaydet")
        self.btn_sablon_kaydet.clicked.connect(self.save_current_as_template)
        s_lay.addWidget(self.btn_sablon_kaydet)

        self.btn_sablon_sil = QtWidgets.QPushButton("🗑️ Şablon Sil")
        self.btn_sablon_sil.clicked.connect(self.delete_selected_template)
        s_lay.addWidget(self.btn_sablon_sil)
        root.addWidget(sablon_box)

        # 2. Hızlı İşlem Giriş Formu
        form_box = QtWidgets.QGroupBox("2. Hızlı İşlem Bilgileri (KDV ve Stopaj Otomatik Hesaplanır)")
        fl = QtWidgets.QGridLayout(form_box)
        fl.setSpacing(6)

        self.cmb_yon = QtWidgets.QComboBox()
        for kod, ad in ISLEM_YONLERI:
            self.cmb_yon.addItem(ad, kod)
        self.cmb_yon.currentIndexChanged.connect(self._update_preview)

        self.cmb_fis_turu = QtWidgets.QComboBox()
        for kod, ad in FIS_TURLERI:
            self.cmb_fis_turu.addItem(ad, kod)

        self.cmb_belge_turu = QtWidgets.QComboBox()
        for kod, ad in BELGE_TURLERI:
            self.cmb_belge_turu.addItem(f"{kod} - {ad}", kod)

        self.dt_tarih = QtWidgets.QDateEdit(QtCore.QDate.currentDate())
        self.dt_tarih.setCalendarPopup(True)
        self.dt_tarih.setDisplayFormat("yyyy-MM-dd")

        self.txt_evrak_no = QtWidgets.QLineEdit()
        self.txt_evrak_no.setPlaceholderText("Fatura / Makbuz No")

        self.txt_ana_hesap = QtWidgets.QLineEdit("153.01")
        self.txt_ana_hesap.textChanged.connect(self._update_preview)
        self.txt_ana_hesap.installEventFilter(self)
        btn_ana_f1 = QtWidgets.QPushButton("F1")
        btn_ana_f1.setFixedWidth(34)
        btn_ana_f1.clicked.connect(lambda: self._pick_account(self.txt_ana_hesap))

        self.txt_karsi_hesap = QtWidgets.QLineEdit("320.01")
        self.txt_karsi_hesap.textChanged.connect(self._update_preview)
        self.txt_karsi_hesap.installEventFilter(self)
        btn_karsi_f1 = QtWidgets.QPushButton("F1")
        btn_karsi_f1.setFixedWidth(34)
        btn_karsi_f1.clicked.connect(lambda: self._pick_account(self.txt_karsi_hesap))

        self.spn_tutar = QtWidgets.QDoubleSpinBox()
        self.spn_tutar.setRange(0.0, 999_999_999.99)
        self.spn_tutar.setDecimals(2)
        self.spn_tutar.setSingleStep(100.0)
        self.spn_tutar.valueChanged.connect(self._update_preview)

        self.cmb_kdv = QtWidgets.QComboBox()
        for r in KDV_ORANLARI:
            self.cmb_kdv.addItem(f"%{int(r)}", float(r))
        self.cmb_kdv.setCurrentText("%20")
        self.cmb_kdv.currentIndexChanged.connect(self._update_preview)

        self.chk_kdv_dahil = QtWidgets.QCheckBox("KDV Dahil")
        self.chk_kdv_dahil.stateChanged.connect(self._update_preview)

        self.spn_stopaj = QtWidgets.QDoubleSpinBox()
        self.spn_stopaj.setRange(0.0, 50.0)
        self.spn_stopaj.setDecimals(1)
        self.spn_stopaj.setSuffix(" %")
        self.spn_stopaj.valueChanged.connect(self._update_preview)

        self.txt_aciklama = QtWidgets.QLineEdit()
        self.txt_aciklama.setPlaceholderText("İşlem açıklaması...")
        self.txt_aciklama.textChanged.connect(self._update_preview)

        fl.addWidget(QtWidgets.QLabel("İşlem Yönü:"), 0, 0)
        fl.addWidget(self.cmb_yon, 0, 1, 1, 2)
        fl.addWidget(QtWidgets.QLabel("Fiş Türü:"), 0, 3)
        fl.addWidget(self.cmb_fis_turu, 0, 4)
        fl.addWidget(QtWidgets.QLabel("Belge Türü:"), 0, 5)
        fl.addWidget(self.cmb_belge_turu, 0, 6)

        fl.addWidget(QtWidgets.QLabel("Evrak Tarihi:"), 1, 0)
        fl.addWidget(self.dt_tarih, 1, 1)
        fl.addWidget(QtWidgets.QLabel("Evrak No:"), 1, 2)
        fl.addWidget(self.txt_evrak_no, 1, 3)

        ana_box = QtWidgets.QHBoxLayout()
        ana_box.setContentsMargins(0, 0, 0, 0)
        ana_box.addWidget(self.txt_ana_hesap)
        ana_box.addWidget(btn_ana_f1)
        fl.addWidget(QtWidgets.QLabel("Ana Hesap (Stok/Gider/Gelir):"), 1, 4)
        fl.addLayout(ana_box, 1, 5)

        karsi_box = QtWidgets.QHBoxLayout()
        karsi_box.setContentsMargins(0, 0, 0, 0)
        karsi_box.addWidget(self.txt_karsi_hesap)
        karsi_box.addWidget(btn_karsi_f1)
        fl.addWidget(QtWidgets.QLabel("Karşı Hesap (Cari/Kasa/Banka):"), 2, 0)
        fl.addLayout(karsi_box, 2, 1)

        fl.addWidget(QtWidgets.QLabel("Tutar (TL):"), 2, 2)
        fl.addWidget(self.spn_tutar, 2, 3)

        kdv_box = QtWidgets.QHBoxLayout()
        kdv_box.setContentsMargins(0, 0, 0, 0)
        kdv_box.addWidget(self.cmb_kdv)
        kdv_box.addWidget(self.chk_kdv_dahil)
        fl.addWidget(QtWidgets.QLabel("KDV:"), 2, 4)
        fl.addLayout(kdv_box, 2, 5)

        fl.addWidget(QtWidgets.QLabel("Stopaj %:"), 2, 6)
        fl.addWidget(self.spn_stopaj, 1, 6)

        fl.addWidget(QtWidgets.QLabel("Açıklama:"), 3, 0)
        fl.addWidget(self.txt_aciklama, 3, 1, 1, 6)

        btn_row = QtWidgets.QHBoxLayout()
        btn_row.setSpacing(6)
        btn_row.addStretch(1)
        self.btn_kuyruga_ekle = QtWidgets.QPushButton("➕ Kuyruğa Ekle")
        self.btn_kuyruga_ekle.setObjectName("PrimaryBtn")
        self.btn_kuyruga_ekle.clicked.connect(self.add_to_queue)
        btn_row.addWidget(self.btn_kuyruga_ekle)

        self.btn_hemen_kaydet = QtWidgets.QPushButton("⚡ Tek İşlemi Hemen Fişleştir")
        self.btn_hemen_kaydet.setObjectName("SuccessBtn")
        self.btn_hemen_kaydet.clicked.connect(self.post_single_now)
        btn_row.addWidget(self.btn_hemen_kaydet)

        self.btn_gride_gonder = QtWidgets.QPushButton("➡️ Fiş Girişi Ekranına Aktar")
        self.btn_gride_gonder.clicked.connect(self.send_current_to_grid)
        btn_row.addWidget(self.btn_gride_gonder)
        fl.addLayout(btn_row, 4, 0, 1, 7)
        root.addWidget(form_box)

        # 3. Alt Splitter: Kuyruk Listesi + Canlı Yevmiye Önizleme
        splitter = QtWidgets.QSplitter(QtCore.Qt.Orientation.Horizontal)

        q_widget = QtWidgets.QWidget()
        ql = QtWidgets.QVBoxLayout(q_widget)
        ql.setContentsMargins(0, 0, 0, 0)
        ql.addWidget(QtWidgets.QLabel("3. Hızlı Fiş İşlem Kuyruğu (Seri Kayıt Listesi):"))
        self.tbl_kuyruk = QtWidgets.QTableWidget(0, 8)
        self.tbl_kuyruk.setHorizontalHeaderLabels(
            ["Tarih", "Evrak No", "Yön", "Ana Hesap", "Karşı Hesap", "Tutar", "KDV %", "Açıklama"]
        )
        self.tbl_kuyruk.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_kuyruk.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_kuyruk.horizontalHeader().setSectionResizeMode(7, QtWidgets.QHeaderView.Stretch)
        ql.addWidget(self.tbl_kuyruk, 1)

        q_btns = QtWidgets.QHBoxLayout()
        self.chk_birlestir = QtWidgets.QCheckBox("Kuyruktaki Tüm İşlemleri Tek Fişte Birleştir")
        q_btns.addWidget(self.chk_birlestir)
        q_btns.addStretch(1)

        btn_sil = QtWidgets.QPushButton("Seçiliyi Sil")
        btn_sil.clicked.connect(self.remove_selected_from_queue)
        q_btns.addWidget(btn_sil)

        btn_temizle = QtWidgets.QPushButton("Kuyruğu Temizle")
        btn_temizle.clicked.connect(self.clear_queue)
        q_btns.addWidget(btn_temizle)

        self.btn_kuyruk_kaydet = QtWidgets.QPushButton("💾 Kuyruktakileri Fişleştir [F2]")
        self.btn_kuyruk_kaydet.setObjectName("SuccessBtn")
        self.btn_kuyruk_kaydet.clicked.connect(self.post_queue)
        q_btns.addWidget(self.btn_kuyruk_kaydet)
        ql.addLayout(q_btns)
        splitter.addWidget(q_widget)

        p_widget = QtWidgets.QWidget()
        pl = QtWidgets.QVBoxLayout(p_widget)
        pl.setContentsMargins(0, 0, 0, 0)
        self.lbl_onizleme_ozet = QtWidgets.QLabel("4. Canlı Yevmiye Önizleme (Borç / Alacak Dağılımı):")
        self.lbl_onizleme_ozet.setStyleSheet("font-weight:bold; color:#0F172A;")
        pl.addWidget(self.lbl_onizleme_ozet)
        self.tbl_onizleme = QtWidgets.QTableWidget(0, 4)
        self.tbl_onizleme.setHorizontalHeaderLabels(["Hesap Kodu", "Hesap Adı", "Borç (TL)", "Alacak (TL)"])
        self.tbl_onizleme.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_onizleme.horizontalHeader().setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
        self.tbl_onizleme.setColumnWidth(0, 95)
        self.tbl_onizleme.setColumnWidth(2, 100)
        self.tbl_onizleme.setColumnWidth(3, 100)
        pl.addWidget(self.tbl_onizleme, 1)
        splitter.addWidget(p_widget)
        splitter.setSizes([560, 440])
        root.addWidget(splitter, 1)

    def eventFilter(self, obj: QtCore.QObject, event: QtCore.QEvent) -> bool:
        if obj in (self.txt_ana_hesap, self.txt_karsi_hesap):
            if event.type() == QtCore.QEvent.ShortcutOverride and event.key() == QtCore.Qt.Key_F1:  # type: ignore[attr-defined]
                event.accept()
                return True
            if event.type() == QtCore.QEvent.KeyPress and event.key() == QtCore.Qt.Key_F1:  # type: ignore[attr-defined]
                self._pick_account(obj)  # type: ignore[arg-type]
                return True
        return super().eventFilter(obj, event)

    def _pick_account(self, line_edit: QtWidgets.QLineEdit) -> None:
        dlg = HesapRehberiDialog(self.repo, self.firma_id, baslangic_arama=line_edit.text().strip(), parent=self)
        if dlg.exec_() == QtWidgets.QDialog.Accepted and dlg.secilen_hesap:
            line_edit.setText(dlg.secilen_hesap["kod"])
            self._update_preview()
        line_edit.setFocus()

    def refresh_sablonlar(self) -> None:
        self._sablonlar = self.repo.list_fis_sablonlari(self.firma_id, "HIZLI")
        self.cmb_sablon.blockSignals(True)
        self.cmb_sablon.clear()
        for s in self._sablonlar:
            kat = f"[{s['kategori']}] " if s.get("kategori") else ""
            self.cmb_sablon.addItem(f"{kat}{s['ad']}", s["id"])
        self.cmb_sablon.blockSignals(False)
        if self._sablonlar:
            self._on_sablon_selected(0)

    def _on_sablon_selected(self, idx: int) -> None:
        if idx < 0 or idx >= len(self._sablonlar):
            return
        s = self._sablonlar[idx]
        k = s.get("kurallar") or {}
        yon = k.get("islem_yonu", "ALIS_GIDER")
        y_idx = self.cmb_yon.findData(yon)
        if y_idx >= 0:
            self.cmb_yon.setCurrentIndex(y_idx)
        ft_idx = self.cmb_fis_turu.findData(s.get("fis_turu", "MAHSUP"))
        if ft_idx >= 0:
            self.cmb_fis_turu.setCurrentIndex(ft_idx)
        bt_idx = self.cmb_belge_turu.findData(k.get("belge_turu", "FT"))
        if bt_idx >= 0:
            self.cmb_belge_turu.setCurrentIndex(bt_idx)
        self.txt_ana_hesap.setText(str(k.get("ana_hesap", "153.01")))
        self.txt_karsi_hesap.setText(str(k.get("karsi_hesap", "320.01")))
        kdv_val = float(k.get("kdv_orani", 20.0) or 0.0)
        k_idx = self.cmb_kdv.findData(kdv_val)
        if k_idx >= 0:
            self.cmb_kdv.setCurrentIndex(k_idx)
        self.chk_kdv_dahil.setChecked(bool(k.get("kdv_dahil", False)))
        self.spn_stopaj.setValue(float(k.get("stopaj_orani", 0.0) or 0.0))
        if not self.txt_aciklama.text().strip():
            self.txt_aciklama.setText(str(s.get("varsayilan_aciklama", "")))
        self._update_preview()

    def _collect_form_item(self) -> dict[str, Any]:
        return {
            "islem_yonu": self.cmb_yon.currentData(),
            "fis_turu": self.cmb_fis_turu.currentData(),
            "belge_turu": self.cmb_belge_turu.currentData(),
            "evrak_tarihi": self.dt_tarih.date().toString("yyyy-MM-dd"),
            "evrak_no": self.txt_evrak_no.text().strip(),
            "ana_hesap": self.txt_ana_hesap.text().strip(),
            "karsi_hesap": self.txt_karsi_hesap.text().strip(),
            "tutar": float(self.spn_tutar.value()),
            "kdv_orani": float(self.cmb_kdv.currentData() or 0.0),
            "kdv_dahil": self.chk_kdv_dahil.isChecked(),
            "stopaj_orani": float(self.spn_stopaj.value()),
            "aciklama": self.txt_aciklama.text().strip(),
        }

    def _update_preview(self) -> None:
        item = self._collect_form_item()
        self.tbl_onizleme.setRowCount(0)
        if item["tutar"] <= 0 or not item["ana_hesap"] or not item["karsi_hesap"]:
            self.lbl_onizleme_ozet.setText("4. Canlı Yevmiye Önizleme (Tutar ve hesap kodu giriniz)")
            return
        try:
            res = self.repo.build_hizli_ustad_satirlari(self.firma_id, item)
        except Exception:
            return
        satirlar = res["satirlar"]
        self.tbl_onizleme.setRowCount(len(satirlar))
        for r, s in enumerate(satirlar):
            self.tbl_onizleme.setItem(r, 0, QtWidgets.QTableWidgetItem(s["hesap_kodu"]))
            self.tbl_onizleme.setItem(r, 1, QtWidgets.QTableWidgetItem(s["hesap_adi"]))
            b_it = QtWidgets.QTableWidgetItem(fmt_money(s["borc"]) if s["borc"] > 0 else "")
            b_it.setTextAlignment(QtCore.Qt.AlignmentFlag.AlignRight | QtCore.Qt.AlignmentFlag.AlignVCenter)
            a_it = QtWidgets.QTableWidgetItem(fmt_money(s["alacak"]) if s["alacak"] > 0 else "")
            a_it.setTextAlignment(QtCore.Qt.AlignmentFlag.AlignRight | QtCore.Qt.AlignmentFlag.AlignVCenter)
            self.tbl_onizleme.setItem(r, 2, b_it)
            self.tbl_onizleme.setItem(r, 3, a_it)
        self.lbl_onizleme_ozet.setText(
            f"4. Önizleme — Matrah: {fmt_money(res['matrah'])} | KDV: {fmt_money(res['kdv_tutari'])} | Stopaj: {fmt_money(res['stopaj_tutari'])}"
        )

    def add_to_queue(self) -> None:
        item = self._collect_form_item()
        if item["tutar"] <= 0:
            QtWidgets.QMessageBox.warning(self, "Uyarı", "Kuyruğa eklemek için 0'dan büyük bir tutar giriniz.")
            return
        self._kuyruk.append(item)
        self._refresh_queue_table()
        self.spn_tutar.setValue(0.0)
        self.txt_evrak_no.clear()
        self.txt_evrak_no.setFocus()

    def _refresh_queue_table(self) -> None:
        self.tbl_kuyruk.setRowCount(len(self._kuyruk))
        for r, k in enumerate(self._kuyruk):
            self.tbl_kuyruk.setItem(r, 0, QtWidgets.QTableWidgetItem(k["evrak_tarihi"]))
            self.tbl_kuyruk.setItem(r, 1, QtWidgets.QTableWidgetItem(k["evrak_no"]))
            self.tbl_kuyruk.setItem(r, 2, QtWidgets.QTableWidgetItem(k["islem_yonu"]))
            self.tbl_kuyruk.setItem(r, 3, QtWidgets.QTableWidgetItem(k["ana_hesap"]))
            self.tbl_kuyruk.setItem(r, 4, QtWidgets.QTableWidgetItem(k["karsi_hesap"]))
            t_it = QtWidgets.QTableWidgetItem(fmt_money(k["tutar"]))
            t_it.setTextAlignment(QtCore.Qt.AlignmentFlag.AlignRight | QtCore.Qt.AlignmentFlag.AlignVCenter)
            self.tbl_kuyruk.setItem(r, 5, t_it)
            self.tbl_kuyruk.setItem(r, 6, QtWidgets.QTableWidgetItem(f"%{int(k['kdv_orani'])}"))
            self.tbl_kuyruk.setItem(r, 7, QtWidgets.QTableWidgetItem(k["aciklama"]))

    def remove_selected_from_queue(self) -> None:
        rows = sorted({idx.row() for idx in self.tbl_kuyruk.selectedIndexes()}, reverse=True)
        for r in rows:
            if 0 <= r < len(self._kuyruk):
                self._kuyruk.pop(r)
        self._refresh_queue_table()

    def clear_queue(self) -> None:
        self._kuyruk.clear()
        self._refresh_queue_table()

    def post_single_now(self) -> None:
        item = self._collect_form_item()
        try:
            ids = self.repo.post_hizli_fisler(
                self.firma_id,
                [item],
                birlestir=False,
                fis_turu=item["fis_turu"],
                ortak_tarih=item["evrak_tarihi"],
                ortak_aciklama=item["aciklama"],
            )
            self.fis_olusturuldu.emit(ids)
            QtWidgets.QMessageBox.information(self, "Hızlı Fiş Kaydedildi", f"Muhasebe fişi oluşturuldu (ID: {ids[0]}).")
            self.spn_tutar.setValue(0.0)
            self.txt_evrak_no.clear()
        except Exception as exc:
            QtWidgets.QMessageBox.warning(self, "Hızlı Fiş Hatası", str(exc))

    def post_queue(self) -> None:
        if not self._kuyruk:
            if self.spn_tutar.value() > 0:
                self.post_single_now()
            else:
                QtWidgets.QMessageBox.warning(self, "Uyarı", "Kuyruk boş. Önce işlem ekleyiniz.")
            return
        try:
            ids = self.repo.post_hizli_fisler(
                self.firma_id,
                self._kuyruk,
                birlestir=self.chk_birlestir.isChecked(),
                fis_turu=str(self.cmb_fis_turu.currentData() or "MAHSUP"),
                ortak_tarih=self.dt_tarih.date().toString("yyyy-MM-dd"),
                ortak_aciklama=self.txt_aciklama.text().strip(),
            )
            self.clear_queue()
            self.fis_olusturuldu.emit(ids)
            QtWidgets.QMessageBox.information(
                self,
                "Hızlı Fişler Kaydedildi",
                f"{len(ids)} adet muhasebe fişi başarıyla oluşturuldu.",
            )
        except Exception as exc:
            QtWidgets.QMessageBox.warning(self, "Hızlı Fiş Hatası", str(exc))

    def send_current_to_grid(self) -> None:
        kayitlar = list(self._kuyruk)
        if not kayitlar:
            item = self._collect_form_item()
            if item["tutar"] <= 0:
                QtWidgets.QMessageBox.warning(self, "Uyarı", "Aktarılacak tutar giriniz veya kuyruğa işlem ekleyiniz.")
                return
            kayitlar = [item]
        try:
            tum_satirlar: list[dict[str, Any]] = []
            for k in kayitlar:
                tum_satirlar.extend(self.repo.build_hizli_ustad_satirlari(self.firma_id, k)["satirlar"])
            self.gride_aktar.emit(
                tum_satirlar,
                str(self.cmb_fis_turu.currentData() or "MAHSUP"),
                self.dt_tarih.date().toString("yyyy-MM-dd"),
                self.txt_aciklama.text().strip() or "Hızlı Fiş Aktarımı",
            )
        except Exception as exc:
            QtWidgets.QMessageBox.warning(self, "Aktarım Hatası", str(exc))

    def save_current_as_template(self) -> None:
        ad, ok = QtWidgets.QInputDialog.getText(self, "Hızlı Fiş Şablonu Kaydet", "Yeni şablon adı:")
        if not ok or not ad.strip():
            return
        item = self._collect_form_item()
        kurallar = {
            "islem_yonu": item["islem_yonu"],
            "ana_hesap": item["ana_hesap"],
            "karsi_hesap": item["karsi_hesap"],
            "kdv_orani": item["kdv_orani"],
            "kdv_dahil": item["kdv_dahil"],
            "stopaj_orani": item["stopaj_orani"],
            "belge_turu": item["belge_turu"],
        }
        self.repo.save_fis_sablonu(
            self.firma_id,
            "HIZLI",
            ad.strip(),
            "Özel Şablon",
            str(item["fis_turu"] or "MAHSUP"),
            item["aciklama"],
            kurallar,
        )
        self.refresh_sablonlar()

    def delete_selected_template(self) -> None:
        sid = self.cmb_sablon.currentData()
        if not sid:
            return
        self.repo.delete_fis_sablonu(int(sid))
        self.refresh_sablonlar()


class UstadFisWidget(QtWidgets.QWidget):
    """Zirve Finansman Üstad Fiş Modülü: Çoklu belge/KDV oranlı seri evrak işleme ve gruplu muhasebeleştirme."""

    fis_olusturuldu = QtCore.pyqtSignal(list)

    def __init__(self, repo: Repository, firma_id: int, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self._sablonlar: list[dict[str, Any]] = []
        self._build_ui()
        self.refresh_sablonlar()
        self._ensure_rows(8)

    def _build_ui(self) -> None:
        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(6, 6, 6, 6)
        root.setSpacing(6)

        banner = QtWidgets.QLabel(
            "🧙 Üstad Fiş (Seri Evrak & Akıllı Dağıtım) — Farklı belge türlerini (Fatura, Z Raporu, SMM, Dekont) ve "
            "farklı KDV/Stopaj oranlarını tek tabloda girin; tek fişte, tarih bazlı veya satır bazlı otomatik muhasebeleştirin."
        )
        banner.setStyleSheet(
            "background:#FEF3C7; color:#92400E; border:1px solid #FDE68A; padding:6px 10px; border-radius:4px; font-weight:bold;"
        )
        banner.setWordWrap(True)
        root.addWidget(banner)

        # Üst Kontrol & Şablon Çubuğu
        ctrl = QtWidgets.QGroupBox("Üstad Fiş Ayarları / Şablonlar")
        cl = QtWidgets.QGridLayout(ctrl)

        self.cmb_sablon = QtWidgets.QComboBox()
        self.cmb_sablon.setMinimumWidth(240)
        cl.addWidget(QtWidgets.QLabel("Üstad Şablon:"), 0, 0)
        cl.addWidget(self.cmb_sablon, 0, 1)

        btn_yukle = QtWidgets.QPushButton("📥 Şablonu Tabloya Yükle")
        btn_yukle.clicked.connect(self.load_selected_template)
        cl.addWidget(btn_yukle, 0, 2)

        btn_sablon_kaydet = QtWidgets.QPushButton("💾 Tabloyu Şablon Kaydet")
        btn_sablon_kaydet.clicked.connect(self.save_grid_as_template)
        cl.addWidget(btn_sablon_kaydet, 0, 3)

        self.cmb_gruplama = QtWidgets.QComboBox()
        self.cmb_gruplama.addItem("Tek Fişte Birleştir (Toplu Mahsup)", "TEK_FIS")
        self.cmb_gruplama.addItem("Evrak Tarihine Göre Grupla (Günlük İcmal)", "TARIH_BAZLI")
        self.cmb_gruplama.addItem("Her Satıra Ayrı Fiş Oluştur", "SATIR_BAZLI")
        cl.addWidget(QtWidgets.QLabel("Fiş Gruplama:"), 0, 4)
        cl.addWidget(self.cmb_gruplama, 0, 5)

        self.cmb_fis_turu = QtWidgets.QComboBox()
        for kod, ad in FIS_TURLERI:
            self.cmb_fis_turu.addItem(ad, kod)
        cl.addWidget(QtWidgets.QLabel("Fiş Türü:"), 1, 0)
        cl.addWidget(self.cmb_fis_turu, 1, 1)

        self.dt_tarih = QtWidgets.QDateEdit(QtCore.QDate.currentDate())
        self.dt_tarih.setCalendarPopup(True)
        self.dt_tarih.setDisplayFormat("yyyy-MM-dd")
        cl.addWidget(QtWidgets.QLabel("Varsayılan Tarih:"), 1, 2)
        cl.addWidget(self.dt_tarih, 1, 3)

        self.txt_genel_aciklama = QtWidgets.QLineEdit()
        self.txt_genel_aciklama.setPlaceholderText("Üstad fiş genel açıklaması...")
        cl.addWidget(QtWidgets.QLabel("Genel Açıklama:"), 1, 4)
        cl.addWidget(self.txt_genel_aciklama, 1, 5)
        root.addWidget(ctrl)

        # Geniş Üstad Fiş Tablosu
        self.ustad_grid = QtWidgets.QTableWidget(0, 11)
        self.ustad_grid.setHorizontalHeaderLabels(
            [
                "Belge",
                "İşlem Yönü",
                "Evrak Tarihi",
                "Evrak No",
                "Ana Hesap [F1]",
                "Karşı Hesap [F1]",
                "Tutar (TL)",
                "KDV %",
                "KDV Dahil?",
                "Stopaj %",
                "Satır Açıklaması",
            ]
        )
        self.ustad_grid.setAlternatingRowColors(True)
        self.ustad_grid.horizontalHeader().setSectionResizeMode(10, QtWidgets.QHeaderView.Stretch)
        self.ustad_grid.setColumnWidth(4, 115)
        self.ustad_grid.setColumnWidth(5, 115)
        self.ustad_grid.itemChanged.connect(self._recalc_totals)
        root.addWidget(self.ustad_grid, 1)

        # Alt İşlem & Özet Barı
        bot = QtWidgets.QHBoxLayout()
        btn_ekle = QtWidgets.QPushButton("+5 Satır Ekle")
        btn_ekle.clicked.connect(lambda: self._ensure_rows(self.ustad_grid.rowCount() + 5))
        bot.addWidget(btn_ekle)

        btn_kopyala = QtWidgets.QPushButton("Alt Satıra Kopyala")
        btn_kopyala.clicked.connect(self.duplicate_current_row)
        bot.addWidget(btn_kopyala)

        btn_hesap_sec = QtWidgets.QPushButton("[F1] Hesap Seç")
        btn_hesap_sec.clicked.connect(self.pick_account_for_current_cell)
        bot.addWidget(btn_hesap_sec)

        btn_temizle = QtWidgets.QPushButton("Tabloyu Temizle")
        btn_temizle.clicked.connect(self.clear_grid)
        bot.addWidget(btn_temizle)

        self.lbl_ozet = QtWidgets.QLabel("Evrak: 0 | Matrah: 0,00 | KDV: 0,00 | Genel Toplam: 0,00 TL")
        self.lbl_ozet.setStyleSheet("font-weight:bold; color:#1E293B; padding:0 8px;")
        bot.addWidget(self.lbl_ozet, 1)

        btn_onizle = QtWidgets.QPushButton("🔍 Yevmiye Önizle")
        btn_onizle.clicked.connect(self.preview_yevmiye)
        bot.addWidget(btn_onizle)

        self.btn_muhasebelestir = QtWidgets.QPushButton("🚀 Fişleri Muhasebeleştir [F2]")
        self.btn_muhasebelestir.setObjectName("SuccessBtn")
        self.btn_muhasebelestir.clicked.connect(self.post_all)
        bot.addWidget(self.btn_muhasebelestir)
        root.addLayout(bot)

    def _ensure_rows(self, total: int) -> None:
        eski = self.ustad_grid.rowCount()
        self.ustad_grid.blockSignals(True)
        self.ustad_grid.setRowCount(total)
        today_str = self.dt_tarih.date().toString("yyyy-MM-dd")
        for r in range(eski, total):
            cmb_b = QtWidgets.QComboBox()
            for kod, _ in BELGE_TURLERI:
                cmb_b.addItem(kod, kod)
            self.ustad_grid.setCellWidget(r, 0, cmb_b)

            cmb_y = QtWidgets.QComboBox()
            for kod, ad in ISLEM_YONLERI:
                cmb_y.addItem(ad.split(" (")[0], kod)
            cmb_y.currentIndexChanged.connect(self._recalc_totals)
            self.ustad_grid.setCellWidget(r, 1, cmb_y)

            self.ustad_grid.setItem(r, 2, QtWidgets.QTableWidgetItem(today_str))
            self.ustad_grid.setItem(r, 3, QtWidgets.QTableWidgetItem(""))
            self.ustad_grid.setItem(r, 4, QtWidgets.QTableWidgetItem(""))
            self.ustad_grid.setItem(r, 5, QtWidgets.QTableWidgetItem(""))
            t_it = QtWidgets.QTableWidgetItem("0.00")
            t_it.setTextAlignment(QtCore.Qt.AlignmentFlag.AlignRight | QtCore.Qt.AlignmentFlag.AlignVCenter)
            self.ustad_grid.setItem(r, 6, t_it)

            cmb_k = QtWidgets.QComboBox()
            for k in KDV_ORANLARI:
                cmb_k.addItem(f"%{int(k)}", float(k))
            cmb_k.setCurrentText("%20")
            cmb_k.currentIndexChanged.connect(self._recalc_totals)
            self.ustad_grid.setCellWidget(r, 7, cmb_k)

            chk_d = QtWidgets.QCheckBox()
            chk_d.stateChanged.connect(self._recalc_totals)
            w_chk = QtWidgets.QWidget()
            hl = QtWidgets.QHBoxLayout(w_chk)
            hl.setContentsMargins(0, 0, 0, 0)
            hl.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
            hl.addWidget(chk_d)
            w_chk._chk = chk_d  # type: ignore[attr-defined]
            self.ustad_grid.setCellWidget(r, 8, w_chk)

            s_it = QtWidgets.QTableWidgetItem("0")
            s_it.setTextAlignment(QtCore.Qt.AlignmentFlag.AlignRight | QtCore.Qt.AlignmentFlag.AlignVCenter)
            self.ustad_grid.setItem(r, 9, s_it)
            self.ustad_grid.setItem(r, 10, QtWidgets.QTableWidgetItem(""))
        self.ustad_grid.blockSignals(False)

    def refresh_sablonlar(self) -> None:
        self._sablonlar = self.repo.list_fis_sablonlari(self.firma_id, "USTAD")
        self.cmb_sablon.clear()
        for s in self._sablonlar:
            self.cmb_sablon.addItem(s["ad"], s["id"])

    def load_selected_template(self) -> None:
        idx = self.cmb_sablon.currentIndex()
        if idx < 0 or idx >= len(self._sablonlar):
            return
        s = self._sablonlar[idx]
        kurallar = s.get("kurallar") or {}
        g_idx = self.cmb_gruplama.findData(kurallar.get("gruplama", "TEK_FIS"))
        if g_idx >= 0:
            self.cmb_gruplama.setCurrentIndex(g_idx)
        self.txt_genel_aciklama.setText(str(s.get("varsayilan_aciklama", "")))
        satirlar = kurallar.get("satirlar") or []
        self.clear_grid()
        self._ensure_rows(max(8, len(satirlar) + 2))
        self.ustad_grid.blockSignals(True)
        for r, sat in enumerate(satirlar):
            cmb_b = self.ustad_grid.cellWidget(r, 0)
            if isinstance(cmb_b, QtWidgets.QComboBox):
                bi = cmb_b.findData(sat.get("belge_turu", "FT"))
                if bi >= 0:
                    cmb_b.setCurrentIndex(bi)
            cmb_y = self.ustad_grid.cellWidget(r, 1)
            if isinstance(cmb_y, QtWidgets.QComboBox):
                yi = cmb_y.findData(sat.get("islem_yonu", "ALIS_GIDER"))
                if yi >= 0:
                    cmb_y.setCurrentIndex(yi)
            self.ustad_grid.item(r, 4).setText(str(sat.get("ana_hesap", "")))
            self.ustad_grid.item(r, 5).setText(str(sat.get("karsi_hesap", "")))
            cmb_k = self.ustad_grid.cellWidget(r, 7)
            if isinstance(cmb_k, QtWidgets.QComboBox):
                ki = cmb_k.findData(float(sat.get("kdv_orani", 20.0) or 0.0))
                if ki >= 0:
                    cmb_k.setCurrentIndex(ki)
            w_chk = self.ustad_grid.cellWidget(r, 8)
            if w_chk is not None and hasattr(w_chk, "_chk"):
                w_chk._chk.setChecked(bool(sat.get("kdv_dahil", False)))
            self.ustad_grid.item(r, 9).setText(str(sat.get("stopaj_orani", 0)))
            self.ustad_grid.item(r, 10).setText(str(sat.get("aciklama", "")))
        self.ustad_grid.blockSignals(False)
        self._recalc_totals()

    def clear_grid(self) -> None:
        self.ustad_grid.setRowCount(0)
        self._ensure_rows(8)
        self._recalc_totals()

    def duplicate_current_row(self) -> None:
        r = self.ustad_grid.currentRow()
        if r < 0 or r + 1 >= self.ustad_grid.rowCount():
            return
        self.ustad_grid.blockSignals(True)
        for c in (2, 3, 4, 5, 6, 9, 10):
            src = self.ustad_grid.item(r, c)
            dst = self.ustad_grid.item(r + 1, c)
            if src and dst:
                dst.setText(src.text())
        for c in (0, 1, 7):
            sw = self.ustad_grid.cellWidget(r, c)
            dw = self.ustad_grid.cellWidget(r + 1, c)
            if isinstance(sw, QtWidgets.QComboBox) and isinstance(dw, QtWidgets.QComboBox):
                dw.setCurrentIndex(sw.currentIndex())
        self.ustad_grid.blockSignals(False)
        self._recalc_totals()

    def pick_account_for_current_cell(self) -> None:
        r = max(0, self.ustad_grid.currentRow())
        c = self.ustad_grid.currentColumn()
        target_col = 5 if c == 5 else 4
        it = self.ustad_grid.item(r, target_col)
        mevcut = it.text().strip() if it else ""
        dlg = HesapRehberiDialog(self.repo, self.firma_id, baslangic_arama=mevcut, parent=self)
        if dlg.exec_() == QtWidgets.QDialog.Accepted and dlg.secilen_hesap and it:
            it.setText(dlg.secilen_hesap["kod"])

    def collect_rows(self) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        for r in range(self.ustad_grid.rowCount()):
            ana = (self.ustad_grid.item(r, 4).text() if self.ustad_grid.item(r, 4) else "").strip()
            karsi = (self.ustad_grid.item(r, 5).text() if self.ustad_grid.item(r, 5) else "").strip()
            tutar = _parse_float(self.ustad_grid.item(r, 6).text() if self.ustad_grid.item(r, 6) else "0")
            if tutar <= 0 or (not ana and not karsi):
                continue
            cmb_b = self.ustad_grid.cellWidget(r, 0)
            cmb_y = self.ustad_grid.cellWidget(r, 1)
            cmb_k = self.ustad_grid.cellWidget(r, 7)
            w_chk = self.ustad_grid.cellWidget(r, 8)
            kdv_dahil = bool(w_chk._chk.isChecked()) if (w_chk is not None and hasattr(w_chk, "_chk")) else False
            rows.append(
                {
                    "belge_turu": cmb_b.currentData() if isinstance(cmb_b, QtWidgets.QComboBox) else "FT",
                    "islem_yonu": cmb_y.currentData() if isinstance(cmb_y, QtWidgets.QComboBox) else "ALIS_GIDER",
                    "evrak_tarihi": (self.ustad_grid.item(r, 2).text() if self.ustad_grid.item(r, 2) else "").strip(),
                    "evrak_no": (self.ustad_grid.item(r, 3).text() if self.ustad_grid.item(r, 3) else "").strip(),
                    "ana_hesap": ana,
                    "karsi_hesap": karsi,
                    "tutar": tutar,
                    "kdv_orani": float(cmb_k.currentData()) if isinstance(cmb_k, QtWidgets.QComboBox) else 0.0,
                    "kdv_dahil": kdv_dahil,
                    "stopaj_orani": _parse_float(self.ustad_grid.item(r, 9).text() if self.ustad_grid.item(r, 9) else "0"),
                    "aciklama": (self.ustad_grid.item(r, 10).text() if self.ustad_grid.item(r, 10) else "").strip(),
                }
            )
        return rows

    def _recalc_totals(self, *_args: Any) -> None:
        rows = self.collect_rows()
        top_matrah = 0.0
        top_kdv = 0.0
        for s in rows:
            t = s["tutar"]
            k = s["kdv_orani"]
            if k > 0:
                if s["kdv_dahil"]:
                    m = round(t / (1.0 + k / 100.0), 2)
                    kv = round(t - m, 2)
                else:
                    m = t
                    kv = round(m * (k / 100.0), 2)
            else:
                m = t
                kv = 0.0
            top_matrah += m
            top_kdv += kv
        self.lbl_ozet.setText(
            f"Evrak: {len(rows)} | Matrah: {fmt_money(top_matrah)} | KDV: {fmt_money(top_kdv)} | Genel Toplam: {fmt_money(top_matrah + top_kdv)} TL"
        )

    def preview_yevmiye(self) -> None:
        rows = self.collect_rows()
        if not rows:
            QtWidgets.QMessageBox.information(self, "Önizleme", "Önizlenecek tutarlı evrak satırı bulunamadı.")
            return
        tum_satirlar: list[dict[str, Any]] = []
        try:
            for s in rows:
                tum_satirlar.extend(self.repo.build_hizli_ustad_satirlari(self.firma_id, s)["satirlar"])
        except Exception as exc:
            QtWidgets.QMessageBox.warning(self, "Önizleme Hatası", str(exc))
            return

        dlg = QtWidgets.QDialog(self)
        dlg.setWindowTitle(f"Üstad Fiş Yevmiye Önizleme ({len(tum_satirlar)} satır)")
        dlg.resize(780, 460)
        lay = QtWidgets.QVBoxLayout(dlg)
        tbl = QtWidgets.QTableWidget(len(tum_satirlar), 5)
        tbl.setHorizontalHeaderLabels(["Hesap Kodu", "Hesap Adı", "Açıklama", "Borç (TL)", "Alacak (TL)"])
        tbl.horizontalHeader().setSectionResizeMode(2, QtWidgets.QHeaderView.Stretch)
        top_b = 0.0
        top_a = 0.0
        for r, st in enumerate(tum_satirlar):
            tbl.setItem(r, 0, QtWidgets.QTableWidgetItem(st["hesap_kodu"]))
            tbl.setItem(r, 1, QtWidgets.QTableWidgetItem(st["hesap_adi"]))
            tbl.setItem(r, 2, QtWidgets.QTableWidgetItem(st["aciklama"]))
            b_it = QtWidgets.QTableWidgetItem(fmt_money(st["borc"]) if st["borc"] > 0 else "")
            b_it.setTextAlignment(QtCore.Qt.AlignmentFlag.AlignRight | QtCore.Qt.AlignmentFlag.AlignVCenter)
            a_it = QtWidgets.QTableWidgetItem(fmt_money(st["alacak"]) if st["alacak"] > 0 else "")
            a_it.setTextAlignment(QtCore.Qt.AlignmentFlag.AlignRight | QtCore.Qt.AlignmentFlag.AlignVCenter)
            tbl.setItem(r, 3, b_it)
            tbl.setItem(r, 4, a_it)
            top_b += st["borc"]
            top_a += st["alacak"]
        lay.addWidget(tbl)
        lay.addWidget(QtWidgets.QLabel(f"<b>Toplam Borç:</b> {fmt_money(top_b)} TL   |   <b>Toplam Alacak:</b> {fmt_money(top_a)} TL"))
        btn_ok = QtWidgets.QPushButton("Kapat")
        btn_ok.clicked.connect(dlg.accept)
        lay.addWidget(btn_ok)
        dlg.exec_()

    def save_grid_as_template(self) -> None:
        ad, ok = QtWidgets.QInputDialog.getText(self, "Üstad Fiş Şablonu Kaydet", "Yeni şablon adı:")
        if not ok or not ad.strip():
            return
        satirlar: list[dict[str, Any]] = []
        for r in range(self.ustad_grid.rowCount()):
            ana = (self.ustad_grid.item(r, 4).text() if self.ustad_grid.item(r, 4) else "").strip()
            karsi = (self.ustad_grid.item(r, 5).text() if self.ustad_grid.item(r, 5) else "").strip()
            if not ana and not karsi:
                continue
            cmb_b = self.ustad_grid.cellWidget(r, 0)
            cmb_y = self.ustad_grid.cellWidget(r, 1)
            cmb_k = self.ustad_grid.cellWidget(r, 7)
            w_chk = self.ustad_grid.cellWidget(r, 8)
            satirlar.append(
                {
                    "belge_turu": cmb_b.currentData() if isinstance(cmb_b, QtWidgets.QComboBox) else "FT",
                    "islem_yonu": cmb_y.currentData() if isinstance(cmb_y, QtWidgets.QComboBox) else "ALIS_GIDER",
                    "ana_hesap": ana,
                    "karsi_hesap": karsi,
                    "kdv_orani": float(cmb_k.currentData()) if isinstance(cmb_k, QtWidgets.QComboBox) else 20.0,
                    "kdv_dahil": bool(w_chk._chk.isChecked()) if (w_chk is not None and hasattr(w_chk, "_chk")) else False,
                    "stopaj_orani": _parse_float(self.ustad_grid.item(r, 9).text() if self.ustad_grid.item(r, 9) else "0"),
                    "aciklama": (self.ustad_grid.item(r, 10).text() if self.ustad_grid.item(r, 10) else "").strip(),
                }
            )
        self.repo.save_fis_sablonu(
            self.firma_id,
            "USTAD",
            ad.strip(),
            "Özel Üstad Şablon",
            str(self.cmb_fis_turu.currentData() or "MAHSUP"),
            self.txt_genel_aciklama.text().strip(),
            {"gruplama": self.cmb_gruplama.currentData(), "satirlar": satirlar},
        )
        self.refresh_sablonlar()

    def post_all(self) -> None:
        rows = self.collect_rows()
        if not rows:
            QtWidgets.QMessageBox.warning(self, "Uyarı", "Muhasebeleştirilecek geçerli evrak satırı giriniz.")
            return
        try:
            ids = self.repo.post_ustad_fisler(
                self.firma_id,
                rows,
                gruplama=str(self.cmb_gruplama.currentData() or "TEK_FIS"),
                fis_turu=str(self.cmb_fis_turu.currentData() or "MAHSUP"),
                varsayilan_tarih=self.dt_tarih.date().toString("yyyy-MM-dd"),
                genel_aciklama=self.txt_genel_aciklama.text().strip(),
            )
            self.clear_grid()
            self.fis_olusturuldu.emit(ids)
            QtWidgets.QMessageBox.information(
                self,
                "Üstad Fişler Muhasebeleştirildi",
                f"{len(ids)} adet muhasebe fişi oluşturuldu.",
            )
        except Exception as exc:
            QtWidgets.QMessageBox.warning(self, "Üstad Fiş Hatası", str(exc))
