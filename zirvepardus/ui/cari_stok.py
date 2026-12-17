"""Zirve Finansman tarzı Cari Hesap ve Stok Yönetimi Ön Muhasebe Modülleri."""

from __future__ import annotations

from datetime import date

from PyQt5 import QtCore, QtGui, QtWidgets

from zirvepardus.config import BIRIMLER, KDV_ORANLARI
from zirvepardus.db.repository import Repository, fmt_money
from zirvepardus.ui.finans_kasa_banka import ZirveFinansMiniKpi
from zirvepardus.ui.widgets import (
    FunctionKeyBar,
    HtmlReportDialog,
    attach_combo_picker,
    attach_hesap_picker,
    build_report_html,
    export_table_to_csv,
)


class ZirveDepoDurumuDialog(QtWidgets.QDialog):
    """Zirve Ticari / Finansman: Seçili Stoğun Tüm Depolardaki Dağılımı ve Mevcut Durumu [F7]."""

    def __init__(
        self,
        repo: Repository,
        firma_id: int,
        stok_id: int,
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.stok_id = stok_id
        self.stok = self.repo.get_stok(stok_id) or {}

        kod = self.stok.get("kod", "")
        ad = self.stok.get("ad", "")
        self.setWindowTitle(f"Stok Depo Durumu — [{kod}] {ad}")
        self.resize(760, 440)

        vbox = QtWidgets.QVBoxLayout(self)
        vbox.setContentsMargins(12, 12, 12, 10)
        vbox.setSpacing(10)

        # Bilgi Başlığı
        info_box = QtWidgets.QFrame()
        info_box.setStyleSheet("background:#EFF6FF; border:1px solid #BFDBFE; border-radius:6px; padding:10px;")
        ib_l = QtWidgets.QGridLayout(info_box)
        ib_l.setContentsMargins(6, 4, 6, 4)

        ib_l.addWidget(QtWidgets.QLabel(f"<b>Stok Kodu:</b> {kod}"), 0, 0)
        ib_l.addWidget(QtWidgets.QLabel(f"<b>Stok Adı:</b> {ad}"), 0, 1)
        ib_l.addWidget(QtWidgets.QLabel(f"<b>Birim:</b> {self.stok.get('birim', 'Adet')}"), 0, 2)
        ib_l.addWidget(QtWidgets.QLabel(f"<b>Birim Alış:</b> {fmt_money(self.stok.get('alis_fiyati', 0.0))} TL"), 1, 0)
        ib_l.addWidget(QtWidgets.QLabel(f"<b>Birim Satış:</b> {fmt_money(self.stok.get('satis_fiyati', 0.0))} TL"), 1, 1)
        ib_l.addWidget(QtWidgets.QLabel(f"<b>KDV:</b> %{int(self.stok.get('kdv_orani', 20.0))}"), 1, 2)
        vbox.addWidget(info_box)

        # Depolar Tablosu
        self.tbl_depolar = QtWidgets.QTableWidget(0, 6)
        self.tbl_depolar.setHorizontalHeaderLabels(
            ["Depo Kodu", "Depo Adı", "Giriş Miktarı", "Çıkış Miktarı", "Mevcut Miktar", "Depo Envanter Değeri"]
        )
        self.tbl_depolar.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_depolar.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_depolar.setAlternatingRowColors(True)
        self.tbl_depolar.verticalHeader().setVisible(False)
        self.tbl_depolar.horizontalHeader().setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
        vbox.addWidget(self.tbl_depolar, 1)

        # Alt Toplam ve Kapatma Butonu
        bot = QtWidgets.QHBoxLayout()
        self.lbl_ozet = QtWidgets.QLabel("Hesaplanıyor...")
        self.lbl_ozet.setStyleSheet("font-weight:bold; color:#1E3A8A; font-size:12px;")
        bot.addWidget(self.lbl_ozet)
        bot.addStretch(1)

        btn_kapat = QtWidgets.QPushButton("Kapat [Esc]")
        btn_kapat.setObjectName("PrimaryBtn")
        btn_kapat.clicked.connect(self.accept)
        bot.addWidget(btn_kapat)
        vbox.addLayout(bot)

        self._load_data()

    def _load_data(self) -> None:
        durumlar = self.repo.get_stok_depo_durumu(self.firma_id, self.stok_id)
        self.tbl_depolar.setRowCount(len(durumlar))

        top_mevcut = 0.0
        top_deger = 0.0

        for i, d in enumerate(durumlar):
            mevcut = float(d["mevcut_miktar"])
            deger = float(d["envanter_degeri"])
            top_mevcut += mevcut
            top_deger += deger

            vals = [
                d["depo_kodu"],
                d["depo_adi"],
                f"{float(d['giris_miktar']):,.2f}",
                f"{float(d['cikis_miktar']):,.2f}",
                f"{mevcut:,.2f}",
                f"{fmt_money(deger)} TL",
            ]
            for c_i, v in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(v)
                if c_i >= 2:
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                if c_i == 4:
                    it.setFont(QtGui.QFont("Segoe UI", 9, QtGui.QFont.Bold))
                    if mevcut > 0:
                        it.setForeground(QtGui.QColor("#15803D"))
                    elif mevcut < 0:
                        it.setForeground(QtGui.QColor("#B91C1C"))
                self.tbl_depolar.setItem(i, c_i, it)

        self.lbl_ozet.setText(
            f"Toplam Depo Mevcudu: {top_mevcut:,.2f} {self.stok.get('birim', 'Adet')}  |  "
            f"Toplam Depo Değeri: {fmt_money(top_deger)} TL"
        )


class ZirveDepoYonetimiDialog(QtWidgets.QDialog):
    """Zirve Ticari / Finansman: Depo Tanımları ve Yönetimi Penceresi."""

    def __init__(
        self,
        repo: Repository,
        firma_id: int,
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.secili_depo_id: int | None = None
        self.last_saved_depo_kod: str | None = None

        self.setWindowTitle("Depo Tanımları ve Yönetimi — Pardus Muhasebe")
        self.resize(780, 480)

        vbox = QtWidgets.QVBoxLayout(self)
        vbox.setContentsMargins(10, 10, 10, 10)
        vbox.setSpacing(8)

        splitter = QtWidgets.QSplitter(QtCore.Qt.Horizontal)
        vbox.addWidget(splitter, 1)

        # Sol: Depo Listesi Tablosu
        left_w = QtWidgets.QWidget()
        ll = QtWidgets.QVBoxLayout(left_w)
        ll.setContentsMargins(0, 0, 0, 0)

        self.tbl_depolar = QtWidgets.QTableWidget(0, 4)
        self.tbl_depolar.setHorizontalHeaderLabels(["Depo Kodu", "Depo Adı", "Yetkili", "Durum"])
        self.tbl_depolar.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_depolar.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_depolar.setAlternatingRowColors(True)
        self.tbl_depolar.verticalHeader().setVisible(False)
        self.tbl_depolar.horizontalHeader().setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
        self.tbl_depolar.itemSelectionChanged.connect(self._on_depo_selected)
        ll.addWidget(self.tbl_depolar, 1)
        splitter.addWidget(left_w)

        # Sağ: Depo Kartı Düzenleme Formu
        grp_form = QtWidgets.QGroupBox("Depo Kartı Bilgileri")
        grp_form.setMaximumWidth(380)
        fl = QtWidgets.QFormLayout(grp_form)
        fl.setSpacing(6)

        self.txt_kod = QtWidgets.QLineEdit()
        self.txt_kod.setPlaceholderText("Örn: MARMARA, EGE, ANKARA")
        self.txt_ad = QtWidgets.QLineEdit()
        self.txt_ad.setPlaceholderText("Örn: Marmara Bölge Deposu")
        self.txt_yetkili = QtWidgets.QLineEdit()
        self.txt_yetkili.setPlaceholderText("Depo Sorumlusu...")
        self.txt_telefon = QtWidgets.QLineEdit()
        self.txt_telefon.setPlaceholderText("Telefon No...")
        self.txt_adres = QtWidgets.QLineEdit()
        self.txt_adres.setPlaceholderText("Depo fiziki adresi...")
        self.chk_aktif = QtWidgets.QCheckBox("Depo Aktif")
        self.chk_aktif.setChecked(True)

        fl.addRow("Depo Kodu (*):", self.txt_kod)
        fl.addRow("Depo Adı (*):", self.txt_ad)
        fl.addRow("Yetkili:", self.txt_yetkili)
        fl.addRow("Telefon:", self.txt_telefon)
        fl.addRow("Adres:", self.txt_adres)
        fl.addRow("Durum:", self.chk_aktif)

        btn_box = QtWidgets.QHBoxLayout()
        btn_yeni = QtWidgets.QPushButton("Yeni Depo")
        btn_yeni.clicked.connect(self.new_depo)
        btn_box.addWidget(btn_yeni)

        btn_kaydet = QtWidgets.QPushButton("Kaydet [F2]")
        btn_kaydet.setObjectName("PrimaryBtn")
        btn_kaydet.clicked.connect(self.save_depo)
        btn_box.addWidget(btn_kaydet)

        btn_sil = QtWidgets.QPushButton("Sil")
        btn_sil.setObjectName("DangerBtn")
        btn_sil.clicked.connect(self.delete_depo)
        btn_box.addWidget(btn_sil)

        fl.addRow("", btn_box)
        splitter.addWidget(grp_form)

        # Kapat Butonu
        bot = QtWidgets.QHBoxLayout()
        bot.addStretch(1)
        btn_kapat = QtWidgets.QPushButton("Kapat [Esc]")
        btn_kapat.clicked.connect(self.accept)
        bot.addWidget(btn_kapat)
        vbox.addLayout(bot)

        self.refresh_list()

    def refresh_list(self) -> None:
        rows = self.repo.list_depolar(self.firma_id)
        self.tbl_depolar.setRowCount(len(rows))
        for i, r in enumerate(rows):
            vals = [
                r["kod"],
                r["ad"],
                r.get("yetkili", "") or "-",
                "Aktif" if r.get("aktif", 1) else "Pasif",
            ]
            for c_i, v in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(v)
                if c_i == 0:
                    it.setData(QtCore.Qt.UserRole, r)
                self.tbl_depolar.setItem(i, c_i, it)

    def _on_depo_selected(self) -> None:
        r = self.tbl_depolar.currentRow()
        if r < 0 or not self.tbl_depolar.item(r, 0):
            return
        d = self.tbl_depolar.item(r, 0).data(QtCore.Qt.UserRole)
        if not d:
            return
        self.secili_depo_id = int(d["id"])
        self.txt_kod.setText(d["kod"])
        self.txt_ad.setText(d["ad"])
        self.txt_yetkili.setText(d.get("yetkili", "") or "")
        self.txt_telefon.setText(d.get("telefon", "") or "")
        self.txt_adres.setText(d.get("adres", "") or "")
        self.chk_aktif.setChecked(bool(d.get("aktif", 1)))

    def new_depo(self) -> None:
        self.secili_depo_id = None
        self.txt_kod.clear()
        self.txt_ad.clear()
        self.txt_yetkili.clear()
        self.txt_telefon.clear()
        self.txt_adres.clear()
        self.chk_aktif.setChecked(True)
        self.txt_kod.setFocus()

    def save_depo(self) -> None:
        kod = self.txt_kod.text().strip().upper()
        ad = self.txt_ad.text().strip()
        if not kod or not ad:
            QtWidgets.QMessageBox.warning(self, "Eksik Bilgi", "Depo Kodu ve Depo Adı alanları zorunludur.")
            return
        try:
            self.last_saved_depo_kod = kod
            self.secili_depo_id = self.repo.upsert_depo(
                firma_id=self.firma_id,
                kod=kod,
                ad=ad,
                yetkili=self.txt_yetkili.text().strip(),
                telefon=self.txt_telefon.text().strip(),
                adres=self.txt_adres.text().strip(),
                aktif=1 if self.chk_aktif.isChecked() else 0,
                depo_id=self.secili_depo_id,
            )
            self.refresh_list()
            QtWidgets.QMessageBox.information(self, "Kaydedildi", f"'{kod}' deposu başarıyla kaydedildi.")
        except Exception as exc:
            QtWidgets.QMessageBox.warning(self, "Hata", str(exc))

    def delete_depo(self) -> None:
        if not self.secili_depo_id:
            QtWidgets.QMessageBox.warning(self, "Uyarı", "Lütfen silinecek bir depo seçiniz.")
            return
        kod = self.txt_kod.text().strip().upper()
        if kod == "MERKEZ":
            QtWidgets.QMessageBox.warning(self, "Engellendi", "Varsayılan 'MERKEZ' deposu silinemez.")
            return
        ans = QtWidgets.QMessageBox.question(self, "Depo Sil", f"'{kod}' deposunu silmek istediğinize emin misiniz?")
        if ans == QtWidgets.QMessageBox.Yes:
            try:
                self.repo.delete_depo(self.secili_depo_id)
                self.new_depo()
                self.refresh_list()
                QtWidgets.QMessageBox.information(self, "Silindi", "Depo başarıyla silindi.")
            except Exception as exc:
                QtWidgets.QMessageBox.warning(self, "Silinemez", str(exc))


class ZirveCariMutabakatDialog(QtWidgets.QDialog):
    """Zirve Finansman standartlarında Form Ba / Form Bs ve Cari Mutabakat Mektubu Penceresi."""

    def __init__(
        self,
        repo: Repository,
        firma_id: int,
        cari_id: int,
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.cari_id = cari_id
        self.cari = self.repo.get_cari(cari_id) or {}
        self.firma = self.repo.get_firma(firma_id) or {}

        kod = self.cari.get("kod", "")
        unvan = self.cari.get("unvan", "")
        self.setWindowTitle(f"Form Ba-Bs ve Cari Hesap Mutabakat Mektubu — [{kod}] {unvan}")
        self.resize(900, 720)

        vbox = QtWidgets.QVBoxLayout(self)
        vbox.setContentsMargins(12, 10, 12, 10)
        vbox.setSpacing(8)

        # Üst Ayar Çubuğu
        top_grp = QtWidgets.QGroupBox("Mutabakat Dönemi ve Muhatap Parametreleri")
        tl = QtWidgets.QHBoxLayout(top_grp)
        tl.setContentsMargins(10, 8, 10, 8)
        tl.setSpacing(10)

        tl.addWidget(QtWidgets.QLabel("Dönem Yılı:"))
        self.spn_yil = QtWidgets.QSpinBox()
        self.spn_yil.setRange(2000, 2099)
        self.spn_yil.setValue(int(self.firma.get("donem_yili", date.today().year)))
        self.spn_yil.valueChanged.connect(self.refresh_mutabakat)
        tl.addWidget(self.spn_yil)

        tl.addWidget(QtWidgets.QLabel("Mutabakat Ayı:"))
        self.cmb_ay = QtWidgets.QComboBox()
        aylar = [
            (1, "1 - Ocak"), (2, "2 - Şubat"), (3, "3 - Mart"), (4, "4 - Nisan"),
            (5, "5 - Mayıs"), (6, "6 - Haziran"), (7, "7 - Temmuz"), (8, "8 - Ağustos"),
            (9, "9 - Eylül"), (10, "10 - Ekim"), (11, "11 - Kasım"), (12, "12 - Aralık")
        ]
        for num, name in aylar:
            self.cmb_ay.addItem(name, num)
        cur_m = date.today().month
        self.cmb_ay.setCurrentIndex(max(0, cur_m - 1))
        self.cmb_ay.currentIndexChanged.connect(self.refresh_mutabakat)
        tl.addWidget(self.cmb_ay)

        tl.addWidget(QtWidgets.QLabel("Muhatap / Yetkili:"))
        self.txt_yetkili = QtWidgets.QLineEdit("Muhasebe / Finans Yetkilisi")
        self.txt_yetkili.textChanged.connect(self.refresh_mutabakat)
        tl.addWidget(self.txt_yetkili, 1)

        vbox.addWidget(top_grp)

        # A4 Belge Önizleme
        self.viewer = QtWidgets.QTextBrowser()
        self.viewer.setStyleSheet("background-color: #FFFFFF; border: 1px solid #D5DFEB; border-radius: 6px;")
        vbox.addWidget(self.viewer, 1)

        # Alt Butonlar
        btns = QtWidgets.QHBoxLayout()
        self.lbl_ozet = QtWidgets.QLabel("")
        self.lbl_ozet.setStyleSheet("font-weight: bold; color: #16324F;")
        btns.addWidget(self.lbl_ozet, 1)

        btn_pdf = QtWidgets.QPushButton("Yazdır / PDF Kaydet [F8]")
        btn_pdf.setObjectName("PrimaryBtn")
        btn_pdf.setCursor(QtCore.Qt.PointingHandCursor)
        btn_pdf.clicked.connect(self.print_mutabakat)
        btns.addWidget(btn_pdf)

        btn_kapat = QtWidgets.QPushButton("Kapat [ESC]")
        btn_kapat.setCursor(QtCore.Qt.PointingHandCursor)
        btn_kapat.clicked.connect(self.reject)
        btns.addWidget(btn_kapat)
        vbox.addLayout(btns)

        self.current_html = ""
        self.refresh_mutabakat()

    def refresh_mutabakat(self) -> None:
        yil = self.spn_yil.value()
        ay = int(self.cmb_ay.currentData())
        data = self.repo.get_cari_babs_mutabakat(self.firma_id, self.cari_id, yil, ay)
        yetkili = self.txt_yetkili.text().strip() or "Muhasebe / Finans Yetkilisi"

        f = data["firma"]
        c = data["cari"]
        donem = data["donem_adi"]
        fat_adet = data["fatura_adedi"]
        matrah = data["matrah_toplam"]
        kdv = data["kdv_toplam"]
        genel = data["genel_toplam"]
        bakiye = data["bakiye_tutari"]
        yon = data["bakiye_yonu"]

        self.lbl_ozet.setText(
            f"Dönem: {donem}  |  Fatura: {fat_adet} Adet  |  Matrah: {fmt_money(matrah)} TL  |  Bakiye: {fmt_money(bakiye)} TL ({yon})"
        )

        today_str = date.today().strftime("%d.%m.%Y")
        doc_no = f"MTB-{yil}{ay:02d}-{c.get('kod', '')}"

        self.current_html = f"""
        <!DOCTYPE html>
        <html>
        <head>
          <meta charset="utf-8">
          <style>
            body {{ font-family: 'DejaVu Sans', Arial, sans-serif; color: #102A43; margin: 20px; font-size: 12px; }}
            .header-tbl {{ width: 100%; border-bottom: 2px solid #1E4976; padding-bottom: 8px; margin-bottom: 15px; }}
            .title-box {{ text-align: center; margin: 20px 0 15px 0; }}
            .title-box h2 {{ margin: 0; font-size: 15px; color: #1E4976; letter-spacing: 0.5px; text-transform: uppercase; }}
            .target-box {{ background: #F8FBFE; border: 1px solid #D5DFEB; border-left: 4px solid #1565C0; padding: 10px; border-radius: 4px; margin-bottom: 15px; font-size: 11.5px; line-height: 1.5; }}
            table.data-tbl {{ width: 100%; border-collapse: collapse; margin: 15px 0; font-size: 11.5px; }}
            table.data-tbl th {{ background-color: #1E4976; color: #FFFFFF; border: 1px solid #1E4976; padding: 6px 8px; font-weight: bold; }}
            table.data-tbl td {{ border: 1px solid #D5DFEB; padding: 6px 8px; }}
            .num {{ text-align: right; }}
            .center {{ text-align: center; }}
            .highlight-box {{ background: #FFF9C4; border: 1.5px solid #E09F3E; padding: 10px; border-radius: 6px; margin: 15px 0; font-size: 12.5px; }}
            table.sign-tbl {{ width: 100%; margin-top: 25px; border-collapse: collapse; font-size: 11px; }}
            table.sign-tbl td {{ width: 50%; vertical-align: top; border: 1px dashed #A0AEC0; padding: 12px; }}
          </style>
        </head>
        <body>
          <table class="header-tbl">
            <tr>
              <td style="vertical-align: top;">
                <h3 style="margin: 0; color: #102A43; font-size: 14px;">{f.get('unvan', 'ŞİRKET ÜNVANI')}</h3>
                <div style="font-size: 10.5px; color: #486581; margin-top: 3px;">
                  {f.get('adres', '')} &nbsp;|&nbsp; Tel: {f.get('telefon', '-')}<br>
                  Vergi Dairesi: {f.get('vergi_dairesi', '-')} &nbsp;|&nbsp; VKN: {f.get('vergi_no', f.get('tc_kimlik_no', '-'))}
                </div>
              </td>
              <td style="text-align: right; vertical-align: top; font-size: 10.5px; color: #334E68;">
                <b>Tarih:</b> {today_str}<br>
                <b>Evrak No:</b> {doc_no}
              </td>
            </tr>
          </table>

          <div class="title-box">
            <h2>FORM BA / FORM BS VE CARİ HESAP MUTABAKAT MEKTUBU</h2>
          </div>

          <div class="target-box">
            <b>SAYIN:</b> {c.get('unvan', '')}<br>
            <b>Vergi Dairesi / VKN:</b> {c.get('vergi_dairesi', '-')} / {c.get('vergi_no', '-')}<br>
            <b>Muhatap:</b> {yetkili} &nbsp;|&nbsp; <b>Cari Kodu:</b> {c.get('kod', '')}
          </div>

          <p style="line-height: 1.6; margin: 10px 0;">
            Şirketimiz nezdindeki yasal muhasebe kayıtlarımızda, <b>{donem}</b> dönemi sonu itibariyle şirketiniz ile olan fatura adet, matrah ve cari hesap bakiyesi dökümü aşağıda bilgilerinize sunulmuştur:
          </p>

          <table class="data-tbl">
            <thead>
              <tr>
                <th style="text-align: left;">Dönem / Açıklama</th>
                <th class="center">Fatura Adedi</th>
                <th class="num">KDV Hariç Matrah (TL)</th>
                <th class="num">Hesaplanan KDV (TL)</th>
                <th class="num">Genel Toplam (TL)</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td><b>{donem} Dönemi Faturaları</b></td>
                <td class="center"><b>{fat_adet} Adet</b></td>
                <td class="num">{fmt_money(matrah)}</td>
                <td class="num">{fmt_money(kdv)}</td>
                <td class="num"><b>{fmt_money(genel)}</b></td>
              </tr>
            </tbody>
          </table>

          <div class="highlight-box">
            <b>{data['bitis']} Tarihi İtibariyle Cari Hesap Bakiyesi:</b>
            <span style="font-size: 14px; font-weight: bold; color: #102A43; margin-left: 8px;">
              ₺ {fmt_money(bakiye)} ({yon})
            </span>
          </div>

          <p style="font-size: 11px; line-height: 1.5; color: #486581;">
            Kayıtlarınızın yukarıdaki fatura adet, matrah ve bakiye tutarı ile mutabık olup olmadığını aşağıdaki onay bölümünü kaşeleyip imzalayarak tarafımıza e-posta / faks yolu ile iletmenizi rica ederiz.
          </p>

          <table class="sign-tbl">
            <tr>
              <td style="text-align: center;">
                <b>MUTABAKAT GÖNDEREN FİRMA</b><br>
                <div style="margin: 8px 0; font-weight: bold; color: #1E4976;">{f.get('unvan', '')}</div>
                <div style="margin-top: 40px; color: #627D98; font-size: 10.5px;">Yetkili Kaşe ve İmza</div>
              </td>
              <td>
                <b>KARŞI FİRMA ONAY / İTİRAZ BÖLÜMÜ</b><br><br>
                [ &nbsp; ] <b>MUTABIKIZ</b><br>
                [ &nbsp; ] <b>MUTABIK DEĞİLİZ</b> (Fark Tutarı: .................... TL)<br><br>
                Açıklama: ..............................................................<br><br>
                <div style="margin-top: 15px; color: #627D98; font-size: 10.5px;">Yetkili Kaşe ve İmza:</div>
              </td>
            </tr>
          </table>
        </body>
        </html>
        """
        self.viewer.setHtml(self.current_html)

    def print_mutabakat(self) -> None:
        HtmlReportDialog(
            "Form Ba-Bs Mutabakat Mektubu Önizleme",
            self.current_html,
            f"mutabakat_{self.cari.get('kod', 'cari')}.pdf",
            parent=self,
        ).exec_()


class CariKartDialog(QtWidgets.QDialog):
    """Zirve Finansman Detaylı Cari Hesap Kartı — Yeni, İnceleme (Salt Okunur) ve Değiştirme Popup Formu."""

    def __init__(self, module: "CariModuleWidget") -> None:
        super().__init__(module)
        self.module = module
        self._mode = "NEW"
        self.setWindowTitle("Cari Hesap Kartı")
        self.setMinimumWidth(680)
        self.setMinimumHeight(540)
        self.setModal(True)

        vbox = QtWidgets.QVBoxLayout(self)
        vbox.setContentsMargins(12, 10, 12, 10)
        vbox.setSpacing(8)

        from zirvepardus.ui.erp_adapter import attach_erp_dialog_header, get_active_erp_profile
        from zirvepardus.ui.zirve_classic_theme import (
            ZIRVE_FORM_DIALOG_QSS,
            zirve_field_label,
            zirve_hline,
            zirve_metal_btn,
        )

        self._profil = get_active_erp_profile(module)
        if self._profil == "KLASIK":
            self.setWindowTitle("CARİ KARTI — Zirve Finansman")
            self.resize(1120, 680)
            self.setMinimumSize(1020, 620)
            self.setStyleSheet(ZIRVE_FORM_DIALOG_QSS)
            vbox.setContentsMargins(10, 8, 10, 8)
            vbox.setSpacing(5)
        self.erp_header = attach_erp_dialog_header(
            self,
            vbox,
            module_key="cari",
            title_klasik="Cari Hesap Kartı",
            title_logo="CARİ HESAP KARTI (Alıcı / Satıcı)",
            title_mikro="Cari Hesap Tanıtım Kartı",
            mikro_kod="041110",
            on_save=self._on_save,
            profil=self._profil,
        )
        if self._profil == "KLASIK" and self.erp_header is not None:
            self.erp_header.setVisible(False)

        # Mod Bilgi Şeridi
        self.mode_banner = QtWidgets.QFrame()
        mb_l = QtWidgets.QHBoxLayout(self.mode_banner)
        mb_l.setContentsMargins(10, 4, 10, 4)
        mb_l.setSpacing(8)
        self.lbl_mode = QtWidgets.QLabel("")
        self.lbl_mode.setStyleSheet("font-weight: bold; border: none;")
        mb_l.addWidget(self.lbl_mode, 1)

        self.btn_switch_edit = QtWidgets.QPushButton("✏️ Değiştir Moduna Geç")
        self.btn_switch_edit.setObjectName("PrimaryBtn")
        self.btn_switch_edit.clicked.connect(lambda: self.set_mode("EDIT"))
        mb_l.addWidget(self.btn_switch_edit)
        if self._profil == "KLASIK":
            self.mode_banner.setVisible(False)
        vbox.addWidget(self.mode_banner)

        # --- Üst Başlık ve Kimlik Alanları (Gerçek Zirve Cari Kartı Düzeni) ---
        self.txt_ana_cari_kodu = QtWidgets.QLineEdit()
        self.cmb_detay = QtWidgets.QComboBox()
        self.cmb_detay.addItems(["E", "H"])
        self.cmb_detay.setFixedWidth(54)
        self.cmb_listede_gorunsun = QtWidgets.QComboBox()
        self.cmb_listede_gorunsun.addItems(["E", "H"])
        self.cmb_listede_gorunsun.setFixedWidth(54)
        self.cmb_kilitli = QtWidgets.QComboBox()
        self.cmb_kilitli.addItems(["H", "E"])
        self.cmb_kilitli.setFixedWidth(68)

        self.txt_kod = QtWidgets.QLineEdit()
        self.txt_kod.setPlaceholderText("Örn: 120.01")
        self.txt_kod.setClearButtonEnabled(True)
        self.txt_unvan = QtWidgets.QLineEdit()
        self.txt_unvan.setPlaceholderText("Şirket / Kişi Resmi Ticari Ünvanı")
        self.txt_unvan.setClearButtonEnabled(True)
        self.txt_kisa_ad = QtWidgets.QLineEdit()
        self.txt_kisa_ad.setPlaceholderText("Kısa ad / Tabela ünvanı (Opsiyonel)")

        self.cmb_tip = QtWidgets.QComboBox()
        self.cmb_tip.addItem("Alıcı (Müşteri - 120)", "ALICI")
        self.cmb_tip.addItem("Satıcı (Tedarikçi - 320)", "SATICI")
        self.cmb_tip.addItem("Alıcı + Satıcı (120/320)", "ALICI_SATICI")
        self.cmb_tip.addItem("Personel (335)", "PERSONEL")
        self.cmb_tip.addItem("Plasiyer / Satış Temsilcisi", "PLASIYER")
        self.cmb_tip.currentIndexChanged.connect(self.module._auto_muh_kodu)

        self.cmb_cari_kart_tipi = QtWidgets.QComboBox()
        self.cmb_cari_kart_tipi.addItems(["ALICI", "SATICI", "ALICI + SATICI", "PERSONEL", "DİĞER"])

        self.cmb_mukellef = QtWidgets.QComboBox()
        self.cmb_mukellef.addItem("Tüzel Kişi (Şirket / Kurum)", "TUZEL")
        self.cmb_mukellef.addItem("Gerçek Kişi (TCKN)", "GERCEK")
        self.cmb_mukellef.addItem("Şahıs İşletmesi", "SAHIS")
        self.cmb_mukellef.addItem("Yurt Dışı / İhracat", "YURTDISI")

        self.cmb_pb = QtWidgets.QComboBox()
        self.cmb_pb.addItems(["TL", "TRY", "USD", "EUR", "GBP"])

        self.txt_yetkili = QtWidgets.QLineEdit()
        self.txt_yetkili_gorev = QtWidgets.QLineEdit()
        self.txt_istihbarat = QtWidgets.QLineEdit()

        self.txt_muh = QtWidgets.QLineEdit("120.01")
        self.txt_muh.setMinimumWidth(78)
        self.txt_tevkifat_muh = QtWidgets.QLineEdit()
        self.txt_tevkifat_muh.setMinimumWidth(78)

        self.txt_ozel_kod = QtWidgets.QLineEdit()
        self.txt_ozel_kod2 = QtWidgets.QLineEdit()
        self.cmb_satici = QtWidgets.QComboBox()
        self.txt_departman = QtWidgets.QLineEdit()
        self.txt_grup_kodu = QtWidgets.QLineEdit()
        self.txt_grup_kodu2 = QtWidgets.QLineEdit()
        self.txt_grup_kodu3 = QtWidgets.QLineEdit()

        self.chk_aktif = QtWidgets.QCheckBox("Cari Kart Aktif (İşlemlerde Kullanılabilir)")
        self.chk_aktif.setChecked(True)
        self.cmb_kilitli.currentTextChanged.connect(lambda v: self.chk_aktif.setChecked(v != "E"))
        self.chk_aktif.toggled.connect(lambda ok: self.cmb_kilitli.setCurrentText("H" if ok else "E"))

        # --- Adres ve Kimlik Alanları ---
        self.txt_adres = QtWidgets.QLineEdit()
        self.txt_ilce = QtWidgets.QLineEdit()
        self.txt_il = QtWidgets.QLineEdit()
        self.txt_ulke_kodu = QtWidgets.QLineEdit("TR")
        self.txt_ulke_kodu.setFixedWidth(52)
        self.txt_ulke = QtWidgets.QLineEdit("TÜRKİYE")
        self.txt_posta_kodu = QtWidgets.QLineEdit()
        self.txt_tel_alan = QtWidgets.QLineEdit()
        self.txt_tel_alan.setFixedWidth(48)
        self.txt_tel = QtWidgets.QLineEdit()
        self.txt_faks_alan = QtWidgets.QLineEdit()
        self.txt_faks_alan.setFixedWidth(48)
        self.txt_faks = QtWidgets.QLineEdit()
        self.txt_vd = QtWidgets.QLineEdit()
        self.txt_vd_kodu = QtWidgets.QLineEdit()
        self.txt_vd_kodu.setFixedWidth(60)
        self.txt_vkn = QtWidgets.QLineEdit()
        self.txt_vkn.setMaxLength(11)
        self.txt_gsm_alan = QtWidgets.QLineEdit()
        self.txt_gsm_alan.setFixedWidth(48)
        self.txt_tel2 = QtWidgets.QLineEdit()
        self.txt_gsm2 = QtWidgets.QLineEdit()
        self.txt_eposta = QtWidgets.QLineEdit()
        self.txt_tel_ek2 = QtWidgets.QLineEdit()
        self.txt_tel_ek3 = QtWidgets.QLineEdit()
        self.txt_web = QtWidgets.QLineEdit()

        self.txt_sevk_adresi = QtWidgets.QLineEdit()
        self.txt_ilce2 = QtWidgets.QLineEdit()
        self.txt_il2 = QtWidgets.QLineEdit()
        self.txt_posta_kodu2 = QtWidgets.QLineEdit()
        self.txt_ulke2 = QtWidgets.QLineEdit()
        self.txt_tel_adr2 = QtWidgets.QLineEdit()
        self.txt_faks_adr2 = QtWidgets.QLineEdit()
        self.txt_gsm_adr2 = QtWidgets.QLineEdit()
        self.txt_tel2_adr2 = QtWidgets.QLineEdit()

        self.txt_sahis_soyad = QtWidgets.QLineEdit()
        self.txt_sahis_ad = QtWidgets.QLineEdit()
        self.txt_baba_adi = QtWidgets.QLineEdit()
        self.txt_ana_adi = QtWidgets.QLineEdit()
        self.txt_dogum_yeri = QtWidgets.QLineEdit()
        self.txt_dogum_yili = QtWidgets.QLineEdit()
        self.txt_dogum_yili.setFixedWidth(64)
        self.cmb_cinsiyet = QtWidgets.QComboBox()
        self.cmb_cinsiyet.addItems(["", "ERKEK", "KADIN"])
        self.txt_kimlik_seri = QtWidgets.QLineEdit()
        self.txt_ssk_bagkur = QtWidgets.QLineEdit()

        # --- Diğer Bilgiler ---
        self.spn_risk = QtWidgets.QDoubleSpinBox()
        self.spn_risk.setRange(0.0, 999_999_999.0)
        self.spn_risk.setDecimals(2)
        self.spn_risk.setGroupSeparatorShown(True)
        self.spn_risk.setSuffix(" ₺")
        self.spn_vade_gun = QtWidgets.QSpinBox()
        self.spn_vade_gun.setRange(0, 3650)
        self.spn_vade_gun.setSuffix(" Gün")
        self.spn_iskonto = QtWidgets.QDoubleSpinBox()
        self.spn_iskonto.setRange(0.0, 100.0)
        self.spn_iskonto.setDecimals(2)
        self.spn_iskonto.setSuffix(" %")
        self.spn_faiz = QtWidgets.QDoubleSpinBox()
        self.spn_faiz.setRange(0.0, 100.0)
        self.spn_faiz.setDecimals(2)
        self.spn_faiz.setSuffix(" %")
        self.cmb_fiyat_grubu = QtWidgets.QComboBox()
        self.cmb_fiyat_grubu.addItem("1. Satış Fiyatı (Standart)", "1")
        self.cmb_fiyat_grubu.addItem("2. Satış Fiyatı (Toptan)", "2")
        self.cmb_fiyat_grubu.addItem("3. Satış Fiyatı (Bayi/VIP)", "3")
        self.cmb_fiyat_grubu.addItem("Alış Fiyatı", "ALIS")
        self.cmb_odeme_sekli = QtWidgets.QComboBox()
        self.cmb_odeme_sekli.addItem("Açık Hesap (Vadeli)", "ACIK_HESAP")
        self.cmb_odeme_sekli.addItem("Nakit / Peşin", "NAKIT")
        self.cmb_odeme_sekli.addItem("Havale / EFT", "HAVALE")
        self.cmb_odeme_sekli.addItem("Çek / Senet", "CEK_SENET")
        self.cmb_odeme_sekli.addItem("Kredi Kartı / POS", "KREDI_KARTI")
        self.cmb_efatura_senaryo = QtWidgets.QComboBox()
        self.cmb_efatura_senaryo.addItem("e-Arşiv Fatura", "EARSIV")
        self.cmb_efatura_senaryo.addItem("Temel e-Fatura", "TEMELFATURA")
        self.cmb_efatura_senaryo.addItem("Ticari e-Fatura", "TICARIFATURA")
        self.cmb_efatura_senaryo.addItem("İhracat e-Fatura", "IHRACAT")
        self.txt_efatura_pk = QtWidgets.QLineEdit()
        self.txt_banka_adi = QtWidgets.QLineEdit()
        self.txt_banka_sube = QtWidgets.QLineEdit()
        self.txt_iban = QtWidgets.QLineEdit()
        self.txt_ticaret_sicil = QtWidgets.QLineEdit()
        self.txt_mersis = QtWidgets.QLineEdit()
        self.txt_notlar = QtWidgets.QPlainTextEdit()

        def _pair(w1: QtWidgets.QWidget, w2: QtWidgets.QWidget) -> QtWidgets.QWidget:
            box = QtWidgets.QWidget()
            hl = QtWidgets.QHBoxLayout(box)
            hl.setContentsMargins(0, 0, 0, 0)
            hl.setSpacing(4)
            hl.addWidget(w1, 1)
            hl.addWidget(w2, 1)
            return box

        # Üst Grid Yerleşimi
        top_grid = QtWidgets.QGridLayout()
        top_grid.setContentsMargins(2, 2, 2, 2)
        top_grid.setHorizontalSpacing(8)
        top_grid.setVerticalSpacing(4)

        top_grid.addWidget(zirve_field_label("Ana Cari Kodu", "maroon"), 0, 0)
        top_grid.addWidget(self.txt_ana_cari_kodu, 0, 1, 1, 2)
        top_grid.addWidget(zirve_field_label("Detay (E/H)", "red"), 0, 3)
        top_grid.addWidget(self.cmb_detay, 0, 4)
        top_grid.addWidget(zirve_field_label("Listede Görünsün", "red"), 0, 5)
        top_grid.addWidget(self.cmb_listede_gorunsun, 0, 6)
        top_grid.addWidget(zirve_field_label("Cari Hesap Kilitli", "red"), 0, 7)
        top_grid.addWidget(self.cmb_kilitli, 0, 8)

        w_kod = QtWidgets.QWidget()
        hk = QtWidgets.QHBoxLayout(w_kod)
        hk.setContentsMargins(0, 0, 0, 0)
        hk.setSpacing(3)
        hk.addWidget(self.txt_kod, 1)
        btn_kod_pick = zirve_metal_btn("...", min_h=21)
        btn_kod_pick.setFixedWidth(26)
        btn_kod_pick.setStyleSheet(btn_kod_pick.styleSheet() + "QPushButton { padding: 1px 3px; }")
        hk.addWidget(btn_kod_pick)

        top_grid.addWidget(zirve_field_label("Cari Kodu (F1)"), 1, 0)
        top_grid.addWidget(w_kod, 1, 1, 1, 2)
        top_grid.addWidget(zirve_field_label("Mükellef Türü"), 1, 3)
        top_grid.addWidget(self.cmb_mukellef, 1, 4)
        top_grid.addWidget(zirve_field_label("Tip"), 1, 5)
        top_grid.addWidget(self.cmb_tip, 1, 6)
        top_grid.addWidget(zirve_field_label("Takip Dvz. Cinsi"), 1, 7)
        top_grid.addWidget(self.cmb_pb, 1, 8)

        top_grid.addWidget(zirve_field_label("Cari Adı (F1)"), 2, 0)
        top_grid.addWidget(self.txt_unvan, 2, 1, 1, 6)
        top_grid.addWidget(zirve_field_label("Cari Kart Tipi"), 2, 7)
        top_grid.addWidget(self.cmb_cari_kart_tipi, 2, 8)

        top_grid.addWidget(zirve_hline(), 3, 0, 1, 9)

        top_grid.addWidget(zirve_field_label("Yetkili Adı/Soyadı"), 4, 0)
        top_grid.addWidget(self.txt_yetkili, 4, 1, 1, 2)
        top_grid.addWidget(zirve_field_label("Görevi"), 4, 3)
        top_grid.addWidget(self.txt_yetkili_gorev, 4, 4, 1, 2)
        top_grid.addWidget(zirve_field_label("İstihbarat", "red"), 4, 6)
        top_grid.addWidget(self.txt_istihbarat, 4, 7, 1, 2)

        top_grid.addWidget(zirve_hline(), 5, 0, 1, 9)

        top_grid.addWidget(zirve_field_label("Muh. Kodu (F1)", "blue"), 6, 0)
        top_grid.addWidget(
            attach_hesap_picker(self.txt_muh, self.module.repo, self.module.firma_id, self),
            6,
            1,
            1,
            3,
        )
        top_grid.addWidget(zirve_field_label("Tevkifat Hesap Kodu (F1)", "blue"), 6, 4, 1, 2)
        top_grid.addWidget(
            attach_hesap_picker(self.txt_tevkifat_muh, self.module.repo, self.module.firma_id, self),
            6,
            6,
            1,
            3,
        )

        top_grid.addWidget(zirve_hline(), 7, 0, 1, 9)

        def _add_new_cari_satici_action() -> Any:
            from zirvepardus.ui.main_window import ZirveSaticiYonetimiDialog

            dlg = ZirveSaticiYonetimiDialog(self.module.repo, self.module.firma_id, parent=self)
            dlg._clear_form()
            dlg.exec_()
            self.module._refresh_satici_combo()
            return getattr(dlg, "last_saved_satici_kod", None)

        satici_w = attach_combo_picker(
            self.cmb_satici,
            "Satıcı / Plasiyer Seçimi",
            ["Satıcı / Plasiyer"],
            parent=self,
            on_add_new=_add_new_cari_satici_action,
            add_new_label="➕ Yeni Satıcı Kartı [F3]",
        )
        top_grid.addWidget(zirve_metal_btn("Özel Kod 1", min_h=21), 8, 0)
        top_grid.addWidget(self.txt_ozel_kod, 8, 1, 1, 2)
        top_grid.addWidget(zirve_metal_btn("Özel Kod 2", min_h=21), 8, 3)
        top_grid.addWidget(self.txt_ozel_kod2, 8, 4)
        top_grid.addWidget(zirve_metal_btn("Satıcı (Alt+I)", min_h=21), 8, 5)
        top_grid.addWidget(satici_w, 8, 6)
        top_grid.addWidget(zirve_metal_btn("Departman", min_h=21), 8, 7)
        top_grid.addWidget(self.txt_departman, 8, 8)

        top_grid.addWidget(zirve_metal_btn("Grup Kodu 1", min_h=21), 9, 0)
        top_grid.addWidget(self.txt_grup_kodu, 9, 1, 1, 2)
        top_grid.addWidget(zirve_metal_btn("Grup Kodu 2", min_h=21), 9, 3)
        top_grid.addWidget(self.txt_grup_kodu2, 9, 4)
        top_grid.addWidget(zirve_metal_btn("Grup Kodu 3", min_h=21), 9, 5)
        top_grid.addWidget(self.txt_grup_kodu3, 9, 6)
        top_grid.setColumnStretch(1, 1)
        top_grid.setColumnStretch(4, 1)
        top_grid.setColumnStretch(6, 1)
        top_grid.setColumnStretch(8, 1)
        vbox.addLayout(top_grid)

        # --- 6 Sekmeli Zirve TabWidget ---
        self.form_tabs = QtWidgets.QTabWidget()
        self.form_tabs.setUsesScrollButtons(False)
        self.form_tabs.tabBar().setExpanding(False)

        # Sekme 1: Adres ve Kimlik Bilgileri (F10)
        tab_adres = QtWidgets.QWidget()
        ag = QtWidgets.QGridLayout(tab_adres)
        ag.setContentsMargins(8, 8, 8, 8)
        ag.setHorizontalSpacing(6)
        ag.setVerticalSpacing(4)

        ag.addWidget(zirve_field_label("Adres 1", "blue"), 0, 0)
        ag.addWidget(self.txt_adres, 0, 1, 1, 7)
        ag.addWidget(zirve_metal_btn("Adres Detayları (Alt+R)", min_h=21), 0, 8, 1, 2)

        w_ulke = QtWidgets.QWidget()
        hu = QtWidgets.QHBoxLayout(w_ulke)
        hu.setContentsMargins(0, 0, 0, 0)
        hu.setSpacing(3)
        hu.addWidget(self.txt_ulke_kodu)
        btn_u = zirve_metal_btn("...", min_h=21)
        btn_u.setFixedWidth(24)
        btn_u.setStyleSheet(btn_u.styleSheet() + "QPushButton { padding: 1px 3px; }")
        hu.addWidget(btn_u)

        ag.addWidget(zirve_field_label("İlçe", "blue"), 1, 0)
        ag.addWidget(self.txt_ilce, 1, 1)
        ag.addWidget(zirve_field_label("Şehir", "blue"), 1, 2)
        ag.addWidget(self.txt_il, 1, 3)
        ag.addWidget(zirve_field_label("Ülke Kodu", "blue"), 1, 4)
        ag.addWidget(w_ulke, 1, 5)
        ag.addWidget(zirve_field_label("Ülke", "blue"), 1, 6)
        ag.addWidget(self.txt_ulke, 1, 7)
        ag.addWidget(zirve_field_label("Posta Kodu", "blue"), 1, 8)
        ag.addWidget(self.txt_posta_kodu, 1, 9)

        def _num_pair(a: QtWidgets.QLineEdit, b: QtWidgets.QLineEdit) -> QtWidgets.QWidget:
            w = QtWidgets.QWidget()
            hl = QtWidgets.QHBoxLayout(w)
            hl.setContentsMargins(0, 0, 0, 0)
            hl.setSpacing(3)
            hl.addWidget(a)
            hl.addWidget(b, 1)
            return w

        w_vkn = QtWidgets.QWidget()
        hv = QtWidgets.QHBoxLayout(w_vkn)
        hv.setContentsMargins(0, 0, 0, 0)
        hv.setSpacing(3)
        hv.addWidget(self.txt_vkn, 1)
        btn_vkn = zirve_metal_btn("...", min_h=21)
        btn_vkn.setFixedWidth(24)
        btn_vkn.setStyleSheet(btn_vkn.styleSheet() + "QPushButton { padding: 1px 3px; }")
        hv.addWidget(btn_vkn)

        ag.addWidget(zirve_field_label("Telefon", "blue"), 2, 0)
        ag.addWidget(_num_pair(self.txt_tel_alan, self.txt_tel), 2, 1)
        ag.addWidget(zirve_field_label("Faks", "blue"), 2, 2)
        ag.addWidget(_num_pair(self.txt_faks_alan, self.txt_faks), 2, 3)
        ag.addWidget(zirve_field_label("Vergi D. (F1)", "blue"), 2, 4)
        ag.addWidget(self.txt_vd, 2, 5)
        ag.addWidget(self.txt_vd_kodu, 2, 6)
        ag.addWidget(zirve_field_label("Vergi/TC.Kimlik No", "blue"), 2, 7)
        ag.addWidget(w_vkn, 2, 8, 1, 2)

        ag.addWidget(zirve_field_label("GSM", "blue"), 3, 0)
        ag.addWidget(_num_pair(self.txt_gsm_alan, self.txt_tel2), 3, 1)
        ag.addWidget(zirve_field_label("GSM (2)", "blue"), 3, 2)
        ag.addWidget(self.txt_gsm2, 3, 3)
        ag.addWidget(zirve_field_label("E - Posta", "blue"), 3, 4)
        ag.addWidget(self.txt_eposta, 3, 5, 1, 5)

        ag.addWidget(zirve_field_label("Tel. (2)", "blue"), 4, 0)
        ag.addWidget(self.txt_tel_ek2, 4, 1)
        ag.addWidget(zirve_field_label("Tel. (3)", "blue"), 4, 2)
        ag.addWidget(self.txt_tel_ek3, 4, 3)
        ag.addWidget(zirve_field_label("Web Adresi", "blue"), 4, 4)
        ag.addWidget(self.txt_web, 4, 5, 1, 5)

        ag.addWidget(zirve_hline(), 5, 0, 1, 10)

        ag.addWidget(zirve_field_label("Adres 2", "maroon"), 6, 0)
        ag.addWidget(self.txt_sevk_adresi, 6, 1, 1, 9)

        ag.addWidget(zirve_field_label("İlçe", "maroon"), 7, 0)
        ag.addWidget(self.txt_ilce2, 7, 1)
        ag.addWidget(zirve_field_label("Şehir", "maroon"), 7, 2)
        ag.addWidget(self.txt_il2, 7, 3)
        ag.addWidget(zirve_field_label("Posta Kodu", "maroon"), 7, 4)
        ag.addWidget(self.txt_posta_kodu2, 7, 5)
        ag.addWidget(zirve_field_label("Ülke", "maroon"), 7, 8)
        ag.addWidget(self.txt_ulke2, 7, 9)

        ag.addWidget(zirve_field_label("Telefon", "maroon"), 8, 0)
        ag.addWidget(self.txt_tel_adr2, 8, 1)
        ag.addWidget(zirve_field_label("Faks", "maroon"), 8, 2)
        ag.addWidget(self.txt_faks_adr2, 8, 3)
        ag.addWidget(zirve_field_label("GSM", "maroon"), 8, 4)
        ag.addWidget(self.txt_gsm_adr2, 8, 5, 1, 3)
        ag.addWidget(zirve_field_label("Tel. (2)", "maroon"), 8, 8)
        ag.addWidget(self.txt_tel2_adr2, 8, 9)

        ag.addWidget(zirve_hline(), 9, 0, 1, 10)

        ag.addWidget(zirve_field_label("Soyadı", "maroon"), 10, 0)
        ag.addWidget(self.txt_sahis_soyad, 10, 1)
        ag.addWidget(zirve_field_label("Adı", "maroon"), 10, 2)
        ag.addWidget(self.txt_sahis_ad, 10, 3)
        ag.addWidget(zirve_field_label("Baba Adı", "maroon"), 10, 4)
        ag.addWidget(self.txt_baba_adi, 10, 5, 1, 2)
        ag.addWidget(zirve_field_label("Ana Adı", "maroon"), 10, 8)
        ag.addWidget(self.txt_ana_adi, 10, 9)

        ag.addWidget(zirve_field_label("D.Yeri/Yılı", "maroon"), 11, 0)
        ag.addWidget(_num_pair(self.txt_dogum_yeri, self.txt_dogum_yili), 11, 1)
        ag.addWidget(zirve_field_label("Cinsiyeti", "maroon"), 11, 2)
        ag.addWidget(self.cmb_cinsiyet, 11, 3)
        ag.addWidget(zirve_field_label("Seri No", "maroon"), 11, 4)
        ag.addWidget(self.txt_kimlik_seri, 11, 5, 1, 2)
        ag.addWidget(zirve_field_label("SSK/Bağkur No", "maroon"), 11, 8)
        ag.addWidget(self.txt_ssk_bagkur, 11, 9)
        for c in (1, 3, 5, 7, 9):
            ag.setColumnStretch(c, 1)
        self.form_tabs.addTab(tab_adres, "Adres ve Kimlik Bilgileri (F10)")

        # Sekme 2: Diğer Bilgiler (F10)
        tab_diger = QtWidgets.QWidget()
        fl3 = QtWidgets.QFormLayout(tab_diger)
        fl3.setContentsMargins(10, 10, 10, 10)
        fl3.setSpacing(6)
        fl3.addRow("Risk Limiti / Vade Günü:", _pair(self.spn_risk, self.spn_vade_gun))
        fl3.addRow("İskonto / Gecikme Faizi:", _pair(self.spn_iskonto, self.spn_faiz))
        fl3.addRow("Fiyat Grubu / Ödeme Şekli:", _pair(self.cmb_fiyat_grubu, self.cmb_odeme_sekli))
        fl3.addRow("e-Fatura Senaryo / PK:", _pair(self.cmb_efatura_senaryo, self.txt_efatura_pk))
        fl3.addRow("Banka Adı / Şube:", _pair(self.txt_banka_adi, self.txt_banka_sube))
        fl3.addRow("IBAN Numarası:", self.txt_iban)
        fl3.addRow("Ticaret Sicil / MERSİS:", _pair(self.txt_ticaret_sicil, self.txt_mersis))
        fl3.addRow("Kısa Ad / Kart Durumu:", _pair(self.txt_kisa_ad, self.chk_aktif))
        self.form_tabs.addTab(tab_diger, "Diğer Bilgiler (F10)")

        # Sekme 3: Şube Bilgileri (F10)
        tab_subeler = QtWidgets.QWidget()
        sv = QtWidgets.QVBoxLayout(tab_subeler)
        sv.setContentsMargins(8, 8, 8, 8)
        self.tbl_subeler = QtWidgets.QTableWidget(0, 5)
        self.tbl_subeler.setHorizontalHeaderLabels(["Şube Kodu", "Şube Adı", "Yetkili", "Telefon", "Adres"])
        self.tbl_subeler.horizontalHeader().setSectionResizeMode(4, QtWidgets.QHeaderView.Stretch)
        sv.addWidget(self.tbl_subeler, 1)
        sh = QtWidgets.QHBoxLayout()
        btn_sube_add = zirve_metal_btn("Şube Satırı Ekle", min_h=22)
        btn_sube_add.clicked.connect(lambda: self.tbl_subeler.insertRow(self.tbl_subeler.rowCount()))
        btn_sube_del = zirve_metal_btn("Seçili Şubeyi Sil", min_h=22)
        btn_sube_del.clicked.connect(lambda: self.tbl_subeler.removeRow(self.tbl_subeler.currentRow()))
        sh.addWidget(btn_sube_add)
        sh.addWidget(btn_sube_del)
        sh.addStretch(1)
        sv.addLayout(sh)
        self.form_tabs.addTab(tab_subeler, "Şube Bilgileri (F10)")

        # Sekme 4: Notlar (F10)
        tab_notlar = QtWidgets.QWidget()
        nv = QtWidgets.QVBoxLayout(tab_notlar)
        nv.setContentsMargins(8, 8, 8, 8)
        nv.addWidget(self.txt_notlar, 1)
        self.form_tabs.addTab(tab_notlar, "Notlar (F10)")

        # Sekme 5: Firma Görevlileri (F10)
        tab_gor = QtWidgets.QWidget()
        gv = QtWidgets.QVBoxLayout(tab_gor)
        gv.setContentsMargins(8, 8, 8, 8)
        self.tbl_gorevliler = QtWidgets.QTableWidget(0, 5)
        self.tbl_gorevliler.setHorizontalHeaderLabels(["Adı Soyadı", "Görevi", "Telefon", "GSM", "E-Posta"])
        self.tbl_gorevliler.horizontalHeader().setSectionResizeMode(0, QtWidgets.QHeaderView.Stretch)
        gv.addWidget(self.tbl_gorevliler, 1)
        gh = QtWidgets.QHBoxLayout()
        btn_gor_add = zirve_metal_btn("Görevli Ekle", min_h=22)
        btn_gor_add.clicked.connect(lambda: self.tbl_gorevliler.insertRow(self.tbl_gorevliler.rowCount()))
        gh.addWidget(btn_gor_add)
        gh.addStretch(1)
        gv.addLayout(gh)
        self.form_tabs.addTab(tab_gor, "Firma Görevlileri (F10)")

        # Sekme 6: Karta Özel Dosyalar (F10)
        tab_dosya = QtWidgets.QWidget()
        dv = QtWidgets.QVBoxLayout(tab_dosya)
        dv.setContentsMargins(8, 8, 8, 8)
        self.tbl_dosyalar = QtWidgets.QTableWidget(0, 4)
        self.tbl_dosyalar.setHorizontalHeaderLabels(["Dosya Adı", "Tür", "Tarih", "Açıklama"])
        self.tbl_dosyalar.horizontalHeader().setSectionResizeMode(0, QtWidgets.QHeaderView.Stretch)
        dv.addWidget(self.tbl_dosyalar, 1)
        self.form_tabs.addTab(tab_dosya, "Karta Özel Dosyalar (F10)")

        vbox.addWidget(self.form_tabs, 1)

        # --- Bilgi Bandı (2025 VKN / TCKN Yasal Uyarı + Canlı Doğrulama) ---
        info_frame = QtWidgets.QFrame()
        info_frame.setStyleSheet("QFrame { background: #FFFFFF; border: 1px solid #BDBDBD; }")
        inf_l = QtWidgets.QHBoxLayout(info_frame)
        inf_l.setContentsMargins(8, 5, 8, 5)
        inf_l.setSpacing(8)
        lbl_i = QtWidgets.QLabel("i")
        lbl_i.setAlignment(QtCore.Qt.AlignCenter)
        lbl_i.setFixedSize(22, 22)
        lbl_i.setStyleSheet(
            "background: #1D4ED8; color: #FFFFFF; font-weight: bold; font-size: 13px; border-radius: 11px;"
        )
        inf_l.addWidget(lbl_i)
        self.lbl_vkn_durum = QtWidgets.QLabel(
            "2025 yılı itibarıyla, 9.900 TL ve üzeri faturalar için alıcının adı, soyadı ve TC kimlik numarası "
            "(veya firma adı ve VKN) bilgilerinin doğru şekilde girilmesi zorunludur!"
        )
        self.lbl_vkn_durum.setWordWrap(True)
        self.lbl_vkn_durum.setStyleSheet("border: none; background: transparent; color: #111111; font-size: 10.5px;")
        inf_l.addWidget(self.lbl_vkn_durum, 1)
        vbox.addWidget(info_frame)

        def _update_vkn_badge(text: str) -> None:
            digits = "".join(ch for ch in text if ch.isdigit())
            if not digits:
                self.lbl_vkn_durum.setText(
                    "2025 yılı itibarıyla, 9.900 TL ve üzeri faturalar için alıcının adı, soyadı ve TC kimlik numarası "
                    "(veya firma adı ve VKN) bilgilerinin doğru şekilde girilmesi zorunludur!"
                )
                self.lbl_vkn_durum.setStyleSheet("border: none; background: transparent; color: #111111; font-size: 10.5px;")
            elif len(digits) == 10 and len(digits) == len(text.strip()):
                self.lbl_vkn_durum.setText("✅ Geçerli Kurumsal VKN formatı (10 hane)")
                self.lbl_vkn_durum.setStyleSheet("border: none; background: transparent; color: #166534; font-weight: bold; font-size: 10.5px;")
            elif len(digits) == 11 and len(digits) == len(text.strip()):
                self.lbl_vkn_durum.setText("✅ Geçerli Şahıs / TCKN formatı (11 hane)")
                self.lbl_vkn_durum.setStyleSheet("border: none; background: transparent; color: #166534; font-weight: bold; font-size: 10.5px;")
            else:
                self.lbl_vkn_durum.setText(f"⚠️ VKN/TCKN 10 veya 11 rakam olmalıdır (Şu an: {len(text.strip())} karakter)")
                self.lbl_vkn_durum.setStyleSheet("border: none; background: transparent; color: #92400E; font-weight: bold; font-size: 10.5px;")

        self.txt_vkn.textChanged.connect(_update_vkn_badge)

        # --- Alt Onay Kutuları + 4 Metalik Buton + Kayıt Gezgini ---
        bot_grid = QtWidgets.QHBoxLayout()
        bot_grid.setSpacing(10)

        left_bot = QtWidgets.QVBoxLayout()
        left_bot.setSpacing(4)
        chk_row = QtWidgets.QHBoxLayout()
        chk_row.setSpacing(24)
        self.chk_sms_bilgi = QtWidgets.QCheckBox("SMS ile bilgilendirilmek istiyorum")
        self.chk_mail_bilgi = QtWidgets.QCheckBox("Mail ile bilgilendirilmek istiyorum")
        self.chk_kagit_fatura = QtWidgets.QCheckBox("Faturalarımın kağıt fatura olarak gönderilmesini istiyorum")
        chk_row.addWidget(self.chk_sms_bilgi)
        chk_row.addWidget(self.chk_mail_bilgi)
        chk_row.addWidget(self.chk_kagit_fatura)
        chk_row.addStretch(1)
        left_bot.addLayout(chk_row)

        btn_bar = QtWidgets.QHBoxLayout()
        btn_bar.setSpacing(10)
        self.btn_save = zirve_metal_btn("Kaydet (F2)", text_color="#111111", min_h=27, primary_blue=True)
        self.btn_save_new = zirve_metal_btn("Kaydet / Yeni Kart (F6)", text_color="#111111", min_h=27)
        self.btn_copy_card = zirve_metal_btn("Kart Kopyala (F5)", text_color="#111111", min_h=27)
        btn_close = zirve_metal_btn("Kapat (Esc)", text_color="#8B0000", min_h=27)
        self.btn_save.clicked.connect(self._on_save)
        self.btn_save_new.clicked.connect(self._on_save_new)
        self.btn_copy_card.clicked.connect(self._on_copy_card)
        btn_close.clicked.connect(self.reject)
        btn_bar.addWidget(self.btn_save, 1)
        btn_bar.addWidget(self.btn_save_new, 1)
        btn_bar.addWidget(self.btn_copy_card, 1)
        btn_bar.addWidget(btn_close, 1)
        left_bot.addLayout(btn_bar)
        bot_grid.addLayout(left_bot, 1)

        nav_box = QtWidgets.QGroupBox("Kayıt Gezgini")
        nav_box.setStyleSheet("QGroupBox { color: #111111; font-weight: normal; margin-top: 6px; padding-top: 8px; }")
        nh = QtWidgets.QHBoxLayout(nav_box)
        nh.setContentsMargins(10, 4, 10, 4)
        nh.setSpacing(6)
        for sym, act in [("⏮", "FIRST"), ("◀", "PREV"), ("▶", "NEXT"), ("⏭", "LAST")]:
            nb = zirve_metal_btn(sym, text_color="#1D4ED8", min_h=24)
            nb.setFixedWidth(28)
            nb.clicked.connect(lambda _c=False, a=act: self._navigate_cari(a))
            nh.addWidget(nb)
        bot_grid.addWidget(nav_box)
        vbox.addLayout(bot_grid)

        QtWidgets.QShortcut(QtGui.QKeySequence("F2"), self, self._on_save)
        QtWidgets.QShortcut(QtGui.QKeySequence("F5"), self, self._on_copy_card)
        QtWidgets.QShortcut(QtGui.QKeySequence("F6"), self, self._on_save_new)
        QtWidgets.QShortcut(
            QtGui.QKeySequence("F10"),
            self,
            lambda: self.form_tabs.setCurrentIndex((self.form_tabs.currentIndex() + 1) % self.form_tabs.count()),
        )

    def _on_save(self) -> None:
        if self.module.save_cari():
            self.accept()

    def _on_save_new(self) -> None:
        if self.module.save_cari():
            self.module.prepare_new_cari()
            self.set_mode("NEW")

    def _on_copy_card(self) -> None:
        mevcut = self.txt_kod.text().strip()
        self.module.secili_cari_id = None
        if mevcut:
            self.txt_kod.setText(f"{mevcut}_KOPYA")
        self.set_mode("NEW")

    def _navigate_cari(self, action: str) -> None:
        tbl = self.module.tbl_cariler
        cnt = tbl.rowCount()
        if cnt <= 0:
            return
        cur = max(0, tbl.currentRow())
        if action == "FIRST":
            target = 0
        elif action == "PREV":
            target = max(0, cur - 1)
        elif action == "NEXT":
            target = min(cnt - 1, cur + 1)
        else:
            target = cnt - 1
        tbl.selectRow(target)
        self.module.on_cari_selected()

    def set_mode(self, mode: str) -> None:
        self._mode = mode
        is_inspect = mode == "INSPECT"
        for w in self.findChildren(QtWidgets.QLineEdit):
            w.setReadOnly(is_inspect)
        for w in self.findChildren(QtWidgets.QPlainTextEdit):
            w.setReadOnly(is_inspect)
        for w in self.findChildren(QtWidgets.QAbstractSpinBox):
            w.setReadOnly(is_inspect)
        for w in self.findChildren(QtWidgets.QComboBox):
            w.setEnabled(not is_inspect)
        for w in self.findChildren(QtWidgets.QCheckBox):
            w.setEnabled(not is_inspect)
        self.btn_save.setVisible(not is_inspect)
        if getattr(self, "btn_save_new", None) is not None:
            self.btn_save_new.setVisible(not is_inspect)
        self.btn_switch_edit.setVisible(is_inspect)
        if self._profil == "KLASIK":
            self.mode_banner.setVisible(is_inspect)

        if mode == "NEW":
            if self._profil == "LOGO_TIGER":
                self.setWindowTitle("CARİ HESAP KARTI — Yeni Kayıt")
            elif self._profil == "MIKRO":
                self.setWindowTitle("041110 - Cari Hesap Tanıtım Kartı (Yeni)")
            else:
                self.setWindowTitle("Yeni Cari Hesap Kartı Tanımlama")
            self.mode_banner.setStyleSheet("QFrame { background: #ECFDF5; border: 1px solid #10B981; border-radius: 3px; }")
            self.lbl_mode.setText("➕ YENİ CARİ KARTI TANIMLAMA")
            self.lbl_mode.setStyleSheet("font-weight: bold; color: #065F46; border: none;")
        elif is_inspect:
            if self._profil == "LOGO_TIGER":
                self.setWindowTitle(f"CARİ HESAP KARTI İncele — {self.txt_kod.text()}")
            elif self._profil == "MIKRO":
                self.setWindowTitle(f"041110 - Cari Hesap İnceleme — {self.txt_kod.text()}")
            else:
                self.setWindowTitle(f"Cari Kart İnceleme — {self.txt_kod.text()}")
            self.mode_banner.setStyleSheet("QFrame { background: #E0F2FE; border: 1px solid #0284C7; border-radius: 3px; }")
            self.lbl_mode.setText(f"👁 İNCELEME MODU (Salt Okunur) — {self.txt_kod.text()} | {self.txt_unvan.text()}")
            self.lbl_mode.setStyleSheet("font-weight: bold; color: #0369A1; border: none;")
        else:
            if self._profil == "LOGO_TIGER":
                self.setWindowTitle(f"CARİ HESAP KARTI Değiştir — {self.txt_kod.text()}")
            elif self._profil == "MIKRO":
                self.setWindowTitle(f"041110 - Cari Hesap Değişiklik — {self.txt_kod.text()}")
            else:
                self.setWindowTitle(f"Cari Kart Değiştirme — {self.txt_kod.text()}")
            self.mode_banner.setStyleSheet("QFrame { background: #FEF3C7; border: 1px solid #D97706; border-radius: 3px; }")
            self.lbl_mode.setText(f"✏️ DEĞİŞTİRME MODU — {self.txt_kod.text()} | {self.txt_unvan.text()}")
            self.lbl_mode.setStyleSheet("font-weight: bold; color: #92400E; border: none;")

def open_new_cari_quick_dialog(
    repo: Repository,
    firma_id: int,
    parent: QtWidgets.QWidget | None = None,
    default_unvan: str = "",
) -> dict[str, Any] | None:
    """Modül dışından (örneğin fatura, irsaliye, kasa, banka vb.) hızlıca yeni cari kartı oluşturma penceresi açar.
    Başarıyla kaydedilirse yeni oluşturulan cari sözlüğünü döndürür.
    """
    class _CariBridgeWidget(QtWidgets.QWidget):
        def __init__(self, r: Repository, f_id: int, p: QtWidgets.QWidget | None) -> None:
            super().__init__(p)
            self.repo = r
            self.firma_id = f_id
            self.secili_cari_id: int | None = None
            self.veri_degisti = QtCore.QObject()  # dummy
            self.veri_degisti.emit = lambda: None  # type: ignore

        def _auto_muh_kodu(self) -> None:
            if hasattr(self, "_cari_dlg"):
                tip = self._cari_dlg.cmb_tip.currentData()
                if tip == "SATICI":
                    self._cari_dlg.txt_muh.setText("320.01")
                elif tip == "PERSONEL":
                    self._cari_dlg.txt_muh.setText("335.01")
                else:
                    self._cari_dlg.txt_muh.setText("120.01")

        def _refresh_satici_combo(self) -> None:
            if hasattr(self, "_cari_dlg") and hasattr(self._cari_dlg, "cmb_satici"):
                c = self._cari_dlg.cmb_satici
                c.clear()
                c.addItem("--- Satıcı / Plasiyer Yok ---", "")
                for s in self.repo.list_saticilar(self.firma_id, sadece_aktif=True):
                    c.addItem(f"[{s['kod']}] {s['ad_soyad']}", s["kod"])

        def refresh_ekstre(self) -> None:
            pass

        def refresh_all(self) -> None:
            pass

        def save_cari(self) -> bool:
            try:
                d = self._cari_dlg
                self.secili_cari_id = self.repo.upsert_cari(
                    firma_id=self.firma_id,
                    kod=d.txt_kod.text(),
                    unvan=d.txt_unvan.text(),
                    cari_tipi=d.cmb_tip.currentData(),
                    vergi_dairesi=d.txt_vd.text(),
                    vergi_no=d.txt_vkn.text(),
                    telefon=d.txt_tel.text(),
                    eposta=d.txt_eposta.text(),
                    adres=d.txt_adres.text(),
                    risk_limiti=d.spn_risk.value(),
                    muhasebe_kodu=d.txt_muh.text(),
                    cari_id=self.secili_cari_id,
                    satici_kodu=d.cmb_satici.currentData() if hasattr(d, "cmb_satici") else "",
                    kisa_ad=d.txt_kisa_ad.text(),
                    mukellef_turu=d.cmb_mukellef.currentData() or "TUZEL",
                    grup_kodu=d.txt_grup_kodu.text(),
                    ozel_kod=d.txt_ozel_kod.text(),
                    efatura_senaryo=d.cmb_efatura_senaryo.currentData() or "EARSIV",
                    efatura_pk=d.txt_efatura_pk.text(),
                    aktif=1 if d.chk_aktif.isChecked() else 0,
                    yetkili=d.txt_yetkili.text(),
                    telefon2=d.txt_tel2.text(),
                    faks=d.txt_faks.text(),
                    web_sitesi=d.txt_web.text(),
                    ilce=d.txt_ilce.text(),
                    il=d.txt_il.text(),
                    ulke=d.txt_ulke.text(),
                    posta_kodu=d.txt_posta_kodu.text(),
                    sevk_adresi=d.txt_sevk_adresi.text(),
                    para_birimi=d.cmb_pb.currentText(),
                    vade_gun=d.spn_vade_gun.value(),
                    iskonto_orani=d.spn_iskonto.value(),
                    faiz_orani=d.spn_faiz.value(),
                    fiyat_grubu=d.cmb_fiyat_grubu.currentData() or "1",
                    odeme_sekli=d.cmb_odeme_sekli.currentData() or "ACIK_HESAP",
                    banka_adi=d.txt_banka_adi.text(),
                    banka_sube=d.txt_banka_sube.text(),
                    iban=d.txt_iban.text(),
                    ticaret_sicil_no=d.txt_ticaret_sicil.text(),
                    mersis_no=d.txt_mersis.text(),
                    notlar=d.txt_notlar.toPlainText(),
                )
                if QtWidgets.QApplication.platformName() != "offscreen":
                    QtWidgets.QMessageBox.information(self, "Cari Kaydedildi", "Cari hesap kartı başarıyla kaydedildi.")
                return True
            except Exception as exc:
                if QtWidgets.QApplication.platformName() != "offscreen":
                    QtWidgets.QMessageBox.warning(self, "Cari Kart Hatası", str(exc))
                    return False
                else:
                    raise

    bridge = _CariBridgeWidget(repo, firma_id, parent)
    dlg = CariKartDialog(bridge)  # type: ignore
    bridge._cari_dlg = dlg

    sayi = len(repo.list_cariler(firma_id)) + 1
    dlg.txt_kod.setText(f"CRI-{sayi:03d}")
    dlg.txt_unvan.setText(default_unvan)
    dlg.txt_kisa_ad.clear()
    dlg.cmb_mukellef.setCurrentIndex(0)
    dlg.txt_vd.clear()
    dlg.txt_vkn.clear()
    dlg.txt_grup_kodu.clear()
    dlg.txt_ozel_kod.clear()
    dlg.cmb_efatura_senaryo.setCurrentIndex(0)
    dlg.txt_efatura_pk.clear()
    dlg.chk_aktif.setChecked(True)
    dlg.txt_yetkili.clear()
    dlg.txt_tel.clear()
    dlg.txt_tel2.clear()
    dlg.txt_faks.clear()
    dlg.txt_eposta.clear()
    dlg.txt_web.clear()
    dlg.txt_adres.clear()
    dlg.txt_ilce.clear()
    dlg.txt_il.clear()
    dlg.txt_ulke.setText("TÜRKİYE")
    dlg.txt_posta_kodu.clear()
    dlg.txt_sevk_adresi.clear()
    dlg.cmb_pb.setCurrentIndex(0)
    dlg.spn_vade_gun.setValue(0)
    dlg.spn_risk.setValue(0.0)
    dlg.spn_iskonto.setValue(0.0)
    dlg.spn_faiz.setValue(0.0)
    dlg.cmb_fiyat_grubu.setCurrentIndex(0)
    dlg.cmb_odeme_sekli.setCurrentIndex(0)
    dlg.txt_banka_adi.clear()
    dlg.txt_banka_sube.clear()
    dlg.txt_iban.clear()
    dlg.txt_ticaret_sicil.clear()
    dlg.txt_mersis.clear()
    dlg.txt_notlar.clear()
    dlg.txt_muh.setText("120.01")
    bridge._refresh_satici_combo()
    dlg.cmb_satici.setCurrentIndex(0)
    dlg.form_tabs.setCurrentIndex(0)
    if default_unvan:
        dlg.txt_vd.setFocus()
    else:
        dlg.txt_unvan.setFocus()

    dlg.set_mode("NEW")
    if dlg.exec_() == QtWidgets.QDialog.Accepted and bridge.secili_cari_id:
        return repo.get_cari(bridge.secili_cari_id)
    return None


class CariModuleWidget(QtWidgets.QWidget):
    """Zirve Finansman Profesyonel Cari Hesap, Ekstre ve Form Ba-Bs Mutabakat Modülü."""

    veri_degisti = QtCore.pyqtSignal()

    def __init__(
        self, repo: Repository, firma_id: int, close_cb: Callable[[], None], parent: QtWidgets.QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.close_cb = close_cb
        self.secili_cari_id: int | None = None
        self._filter_kategori = "all"

        from zirvepardus.ui.zirve_classic_theme import (
            ZIRVE_BLUE_GRID_CSS,
            ZIRVE_CLASSIC_PAGE_CSS,
            ZIRVE_SILVER_GRID_CSS,
            zirve_metal_btn,
        )

        self.setStyleSheet(ZIRVE_CLASSIC_PAGE_CSS)

        vbox = QtWidgets.QVBoxLayout(self)
        vbox.setContentsMargins(6, 5, 6, 4)
        vbox.setSpacing(4)

        # 1. Uyumluluk için KPI kartları (gizli; testler tarafından okunur)
        kpi_host = QtWidgets.QWidget()
        kpi_host.setVisible(False)
        kpi_row = QtWidgets.QHBoxLayout(kpi_host)
        self.kpi_sayi, self.lbl_kpi_sayi = self._make_mini_kpi("TOPLAM CARİ", "0 Kart", "#1565C0")
        self.kpi_alacak, self.lbl_kpi_alacak = self._make_mini_kpi("120 MÜŞTERİ ALACAKLARI", "₺ 0,00", "#2E7D32")
        self.kpi_borc, self.lbl_kpi_borc = self._make_mini_kpi("320 TEDARİKÇİ BORÇLARI", "₺ 0,00", "#C62828")
        self.kpi_net, self.lbl_kpi_net = self._make_mini_kpi("NET BAKİYE DURUMU", "₺ 0,00 (-)", "#0277BD")
        for kw in (self.kpi_sayi, self.kpi_alacak, self.kpi_borc, self.kpi_net):
            kpi_row.addWidget(kw)
        vbox.addWidget(kpi_host)

        # 2. Klasik Zirve Finansman Tek Ekran Master-Detail + Raporlar Sekmesi
        self.tabs = QtWidgets.QTabWidget()
        self.tabs.setObjectName("CariTabs")
        self.tabs.tabBar().setVisible(False)

        tab_kartlar = QtWidgets.QWidget()
        t1_layout = QtWidgets.QVBoxLayout(tab_kartlar)
        t1_layout.setContentsMargins(2, 2, 2, 2)
        t1_layout.setSpacing(4)

        # Üst 5'li Metalik Buton Barı (cari.png ile birebir)
        top_bar = QtWidgets.QHBoxLayout()
        top_bar.setSpacing(6)
        btn_yeni = zirve_metal_btn("Yeni Cari Kartı (F3)")
        btn_yeni.clicked.connect(self.open_new_cari_dialog)
        self.btn_yeni = btn_yeni
        btn_duzelt = zirve_metal_btn("Kart İncele - Düzelt (F4)")
        btn_duzelt.clicked.connect(self.open_edit_cari_dialog)
        self.btn_duzelt = btn_duzelt
        btn_kopya = zirve_metal_btn("Kart Kopyala (F6)")
        btn_kopya.clicked.connect(self.copy_selected_cari)
        self.btn_kopya = btn_kopya
        btn_sil = zirve_metal_btn("Kart Sil (Ctrl+Del)")
        btn_sil.clicked.connect(self.delete_cari_action)
        self.btn_sil = btn_sil
        btn_kapat = zirve_metal_btn("Kapat (Esc)", text_color="#8B0000")
        btn_kapat.clicked.connect(self.close_cb)
        for b in (btn_yeni, btn_duzelt, btn_kopya, btn_sil, btn_kapat):
            top_bar.addWidget(b, 1)
        t1_layout.addLayout(top_bar)

        # Filtre Satırı (Cari Kodu | Adı | HEPSİ | Toplu Kart Sil | Silinen Cari Listesi | Tümü | Yenile)
        flt_row = QtWidgets.QHBoxLayout()
        flt_row.setSpacing(4)
        lbl_ck = QtWidgets.QLabel("Cari Kodu")
        lbl_ck.setStyleSheet("color: #8B0000; font-weight: bold;")
        self.txt_ara_kod = QtWidgets.QLineEdit()
        self.txt_ara_kod.setFixedWidth(120)
        self.txt_ara_kod.textChanged.connect(self.refresh_cariler)
        lbl_ca = QtWidgets.QLabel("Adı")
        lbl_ca.setStyleSheet("color: #8B0000; font-weight: bold;")
        self.txt_ara = QtWidgets.QLineEdit()
        self.txt_ara.setObjectName("SearchInput")
        self.txt_ara.textChanged.connect(self.refresh_cariler)
        self.cmb_tip_filtre = QtWidgets.QComboBox()
        for lbl, val in [
            ("HEPSİ", "all"),
            ("ALICI", "alici"),
            ("SATICI", "satici"),
            ("HER İKİSİ", "her_ikisi"),
            ("ORTAK", "ortak"),
            ("ÖZEL CARİ", "ozel"),
            ("PERSONEL", "personel"),
            ("PLASİYER", "plasiyer"),
            ("BORÇLU (B)", "borc"),
            ("ALACAKLI (A)", "alacak"),
        ]:
            self.cmb_tip_filtre.addItem(lbl, val)
        self.cmb_tip_filtre.setFixedWidth(115)
        self.cmb_tip_filtre.currentIndexChanged.connect(lambda: self._set_filter_kategori(str(self.cmb_tip_filtre.currentData() or "all")))

        btn_toplu_sil = zirve_metal_btn("Toplu Kart Sil", min_h=22)
        btn_toplu_sil.clicked.connect(self.open_toplu_cari_sil_dialog)
        self.btn_toplu_sil = btn_toplu_sil
        btn_silinen = zirve_metal_btn("Silinen Cari Listesi", min_h=22)
        btn_silinen.clicked.connect(self.open_silinen_cariler_dialog)
        self.btn_silinen = btn_silinen
        btn_tumu = zirve_metal_btn("Tümü", min_h=22)
        btn_tumu.clicked.connect(lambda: (self.txt_ara_kod.clear(), self.txt_ara.clear(), self.cmb_tip_filtre.setCurrentIndex(0)))
        btn_yen = zirve_metal_btn("↻", min_h=22)
        btn_yen.setFixedWidth(30)
        btn_yen.clicked.connect(self.refresh_all)

        flt_row.addWidget(lbl_ck)
        flt_row.addWidget(self.txt_ara_kod)
        flt_row.addWidget(lbl_ca)
        flt_row.addWidget(self.txt_ara, 1)
        flt_row.addWidget(self.cmb_tip_filtre)
        flt_row.addWidget(btn_toplu_sil)
        flt_row.addWidget(btn_silinen)
        flt_row.addWidget(btn_tumu)
        flt_row.addWidget(btn_yen)
        t1_layout.addLayout(flt_row)

        # Üst Master Tablo + Alt Detail Tablo (Dikey Splitter)
        splitter = QtWidgets.QSplitter(QtCore.Qt.Vertical)

        self.tbl_cari = QtWidgets.QTableWidget(0, 8)
        self.tbl_cari.setHorizontalHeaderLabels(
            ["Cari Kodu", "Cari Adı", "Detay / Muh.", "Cari Tipi", "Vergi / TC No", "Borç Toplamı", "Alacak Toplamı", "Bakiye (B/A)"]
        )
        self.tbl_cari.setStyleSheet(ZIRVE_BLUE_GRID_CSS)
        self.tbl_cari.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_cari.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_cari.setAlternatingRowColors(True)
        self.tbl_cari.verticalHeader().setVisible(False)
        self.tbl_cari.horizontalHeader().setMinimumSectionSize(75)
        self.tbl_cari.horizontalHeader().setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
        self.tbl_cari.horizontalHeader().setSectionResizeMode(0, QtWidgets.QHeaderView.ResizeToContents)
        for col_idx, col_w in [(2, 95), (3, 95), (4, 105), (5, 110), (6, 110), (7, 130)]:
            self.tbl_cari.setColumnWidth(col_idx, col_w)
        self.tbl_cari.itemSelectionChanged.connect(self._on_cari_selected)
        self.tbl_cari.doubleClicked.connect(lambda *_: self.open_inspect_cari_dialog())
        self.tbl_cari.setContextMenuPolicy(QtCore.Qt.ContextMenuPolicy.CustomContextMenu)
        self.tbl_cari.customContextMenuRequested.connect(self._on_cari_context_menu)
        splitter.addWidget(self.tbl_cari)

        # Orta İşlem Şeridi + Alt Hareketler Tablosu
        bottom_w = QtWidgets.QWidget()
        bv = QtWidgets.QVBoxLayout(bottom_w)
        bv.setContentsMargins(0, 2, 0, 0)
        bv.setSpacing(4)

        mid_grid = QtWidgets.QGridLayout()
        mid_grid.setSpacing(4)
        b_dek = zirve_metal_btn("Dekont İşlemleri (F8)", min_h=23)
        dek_menu = QtWidgets.QMenu(b_dek)
        dek_menu.addAction("Borç Dekontu\tCtrl+D", lambda: self.open_dekont_dialog("BORC_DEKONTU"))
        dek_menu.addAction("Alacak Dekontu\tCtrl+A", lambda: self.open_dekont_dialog("ALACAK_DEKONTU"))
        dek_menu.addSeparator()
        dek_menu.addAction("Ödeme Fişi\tCtrl+O", lambda: self.open_odeme_tahsilat_dialog("ODEME"))
        dek_menu.addAction("Tahsilat Fişi\tCtrl+L", lambda: self.open_odeme_tahsilat_dialog("TAHSILAT"))
        dek_menu.addSeparator()
        dek_menu.addAction("Virman Fişi\tCtrl+V", self.open_virman_dialog)
        dek_menu.addAction("Açılış Fişi\tCtrl+C", self.open_acilis_dialog)
        dek_menu.addSeparator()
        dek_menu.addAction("Toplu Dekont\tCtrl+N", self.open_toplu_dekont_dialog)
        dek_menu.addAction("Toplu Cari Silme", self.open_toplu_cari_sil_dialog)
        b_dek.setMenu(dek_menu)
        self.b_dek = b_dek
        b_bnk = zirve_metal_btn("Banka İşlemleri (F9)", min_h=23)
        b_bnk.clicked.connect(self.open_banka_fisi_dialog)
        self.b_bnk = b_bnk

        b_fat = zirve_metal_btn("Fatura İşlemleri (Alt + F)", min_h=23)
        fat_menu = QtWidgets.QMenu(b_fat)
        fat_menu.addAction("Fatura Raporları", self.open_fatura_rapor_dialog)
        fat_menu.addAction("Toplu Fatura Oluşturma", self.open_toplu_fatura_dialog)
        b_fat.setMenu(fat_menu)
        self.b_fat = b_fat

        b_cek = zirve_metal_btn("Çek / Senet İşlemleri (Alt + S)", min_h=23)
        b_cek.clicked.connect(self.open_cek_senet_durum_dialog)
        self.b_cek = b_cek

        b_har = zirve_metal_btn("Hareketler", text_color="#8B0000", min_h=23)
        b_har.clicked.connect(self.refresh_ekstre)
        b_odm = zirve_metal_btn("Ödeme Planı", text_color="#8B0000", min_h=23)
        b_odm.clicked.connect(self.open_taksitli_satis_dialog)
        self.b_odm = b_odm

        b_evr = zirve_metal_btn("Evrak Bul (Alt + B)", min_h=23)
        b_evr.clicked.connect(self.find_ekstre_evrak_dialog)
        self.b_evr = b_evr

        b_inc = zirve_metal_btn("Fiş İncele (Alt + N)", min_h=23)
        b_inc.clicked.connect(lambda: self.open_dekont_dialog("BORC"))
        b_fdz = zirve_metal_btn("Fiş Düzelt (F7)", min_h=23)
        b_fdz.clicked.connect(lambda: self.open_dekont_dialog("ALACAK"))
        self.b_fdz = b_fdz
        b_fsil = zirve_metal_btn("Fiş Sil (Ctrl + Del)", min_h=23)
        b_fsil.clicked.connect(self._delete_secili_ekstre_hareket)
        self.b_fsil = b_fsil

        self.dt_baslangic = QtWidgets.QDateEdit(QtCore.QDate(date.today().year, 1, 1))
        self.dt_baslangic.setCalendarPopup(True)
        self.dt_baslangic.setDisplayFormat("dd.MM.yyyy")
        self.dt_bitis = QtWidgets.QDateEdit(QtCore.QDate(date.today().year, 12, 31))
        self.dt_bitis.setCalendarPopup(True)
        self.dt_bitis.setDisplayFormat("dd.MM.yyyy")
        self.dt_baslangic.dateChanged.connect(self.refresh_ekstre)
        self.dt_bitis.dateChanged.connect(self.refresh_ekstre)

        cmb_dvz = QtWidgets.QComboBox()
        cmb_dvz.addItems(["Hepsi", "TL", "USD", "EUR"])
        cmb_ent = QtWidgets.QComboBox()
        cmb_ent.addItems(["7 - Hepsi", "1", "2"])
        cmb_isl = QtWidgets.QComboBox()
        cmb_isl.addItems(["Hepsi", "BORC_DEKONTU", "ALACAK_DEKONTU", "FATURA"])
        b_sube_bak = zirve_metal_btn("Cari Şube Bakiyeleri", min_h=23)
        b_sube_bak.clicked.connect(self.open_sube_bakiyeleri_dialog)
        self.b_sube_bak = b_sube_bak

        mid_grid.addWidget(b_dek, 0, 0)
        mid_grid.addWidget(b_bnk, 0, 1)
        mid_grid.addWidget(b_evr, 0, 2, 1, 2)
        mid_grid.addWidget(b_inc, 0, 4, 1, 2)
        mid_grid.addWidget(b_fdz, 0, 6)
        mid_grid.addWidget(b_fsil, 0, 7)

        mid_grid.addWidget(b_fat, 1, 0)
        mid_grid.addWidget(b_cek, 1, 1)
        mid_grid.addWidget(QtWidgets.QLabel("Baş.Tarihi"), 1, 2)
        mid_grid.addWidget(self.dt_baslangic, 1, 3)
        mid_grid.addWidget(QtWidgets.QLabel("BitişTarihi"), 1, 4)
        mid_grid.addWidget(self.dt_bitis, 1, 5)
        w_de = QtWidgets.QWidget()
        h_de = QtWidgets.QHBoxLayout(w_de)
        h_de.setContentsMargins(0, 0, 0, 0)
        h_de.setSpacing(4)
        h_de.addWidget(QtWidgets.QLabel("Dvz. Cinsi"))
        h_de.addWidget(cmb_dvz)
        h_de.addWidget(QtWidgets.QLabel("Ent. Kodu"))
        h_de.addWidget(cmb_ent)
        mid_grid.addWidget(w_de, 1, 6, 1, 2)

        mid_grid.addWidget(b_har, 2, 0)
        mid_grid.addWidget(b_odm, 2, 1)
        mid_grid.addWidget(QtWidgets.QLabel("İşlem Türü"), 2, 2)
        mid_grid.addWidget(cmb_isl, 2, 3, 1, 3)
        mid_grid.addWidget(b_sube_bak, 2, 6, 1, 2)
        bv.addLayout(mid_grid)

        self.tbl_ekstre = QtWidgets.QTableWidget(0, 7)
        self.tbl_ekstre.setHorizontalHeaderLabels(
            ["Tarih", "Evrak No", "İşlem Türü", "Açıklama", "Borç Tutarı", "Alacak Tutarı", "Bakiye (B/A)"]
        )
        self.tbl_ekstre.setStyleSheet(ZIRVE_SILVER_GRID_CSS)
        self.tbl_ekstre.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_ekstre.setAlternatingRowColors(True)
        self.tbl_ekstre.verticalHeader().setVisible(False)
        self.tbl_ekstre.horizontalHeader().setSectionResizeMode(3, QtWidgets.QHeaderView.Stretch)
        self.tbl_ekstre.setContextMenuPolicy(QtCore.Qt.ContextMenuPolicy.CustomContextMenu)
        self.tbl_ekstre.customContextMenuRequested.connect(self._on_ekstre_context_menu)
        bv.addWidget(self.tbl_ekstre, 1)

        # Alt Rapor Barı (Ekstre Yazdır | A4 Yan Ekstre | Fiş Yazdır | Raporlar)
        bot_bar = QtWidgets.QHBoxLayout()
        bot_bar.setSpacing(6)
        bot_bar.addWidget(QtWidgets.QLabel("Kısayollar"))
        b_ek_yaz = zirve_metal_btn("Ekstre Yazdır (Alt+Y)", text_color="#8B0000", min_h=24)
        b_ek_yaz.clicked.connect(self.print_ekstre)
        self.b_ek_yaz = b_ek_yaz
        chk_a4 = QtWidgets.QCheckBox("A4 Yan Ekstre")
        b_fis_yaz = zirve_metal_btn("Fiş Yazdır (F12)", text_color="#8B0000", min_h=24)
        b_fis_yaz.clicked.connect(self.print_ekstre)
        self.b_fis_yaz = b_fis_yaz
        b_rapor = zirve_metal_btn("Raporlar (F5)", text_color="#8B0000", min_h=24)
        b_rapor.clicked.connect(lambda: self.tabs.setCurrentIndex(1 if self.tabs.currentIndex() == 0 else 0))
        self.b_rapor = b_rapor
        bot_bar.addWidget(b_ek_yaz, 1)
        bot_bar.addWidget(chk_a4)
        bot_bar.addWidget(b_fis_yaz, 1)
        bot_bar.addWidget(b_rapor, 1)
        bv.addLayout(bot_bar)

        splitter.addWidget(bottom_w)
        splitter.setSizes([260, 320])
        t1_layout.addWidget(splitter, 1)

        # Popup Kart Formu (Yeni / İncele / Değiştir) — Test uyumluluğu için alanlar dışa aktarılır
        self._cari_dlg = CariKartDialog(self)
        self.txt_kod = self._cari_dlg.txt_kod
        self.txt_unvan = self._cari_dlg.txt_unvan
        self.cmb_tip = self._cari_dlg.cmb_tip
        self.txt_muh = self._cari_dlg.txt_muh
        self.txt_vd = self._cari_dlg.txt_vd
        self.txt_vkn = self._cari_dlg.txt_vkn
        self.txt_tel = self._cari_dlg.txt_tel
        self.txt_eposta = self._cari_dlg.txt_eposta
        self.txt_adres = self._cari_dlg.txt_adres
        self.spn_risk = self._cari_dlg.spn_risk
        self.cmb_satici = self._cari_dlg.cmb_satici
        self._refresh_satici_combo()

        self.tabs.addTab(tab_kartlar, "👥 Cari Kartları ve Hareketler")

        # Gizli Uyumluluk Konteyneri (test_zirvepardus.py uyumluluğu)
        compat_host = QtWidgets.QWidget()
        compat_host.setVisible(False)
        cl = QtWidgets.QVBoxLayout(compat_host)
        self.btn_f_all = self._make_flt_btn("Tümü", "all", cl, checked=True)
        self.btn_f_borc = self._make_flt_btn("Borç", "borc", cl)
        self.btn_f_alacak = self._make_flt_btn("Alacak", "alacak", cl)
        self.btn_f_alici = self._make_flt_btn("Alıcı", "alici", cl)
        self.btn_f_satici = self._make_flt_btn("Satıcı", "satici", cl)
        self.banner_cari = QtWidgets.QFrame()
        self.lbl_ekstre_header = QtWidgets.QLabel("Henüz bir Cari seçilmedi.")
        self.lbl_ekstre_bakiye = QtWidgets.QLabel("Bakiye: ₺ 0,00 (-)")
        self.lbl_ekstre_summary = QtWidgets.QLabel("Toplam Borç: 0,00 TL  |  Toplam Alacak: 0,00 TL  |  Kalan Bakiye: 0,00 TL (-)")
        self.dt_dek = QtWidgets.QDateEdit(QtCore.QDate.currentDate())
        self.txt_dek_no = QtWidgets.QLineEdit("DEK-001")
        self.cmb_dek_yon = QtWidgets.QComboBox()
        self.cmb_dek_yon.addItem("BORC", "BORC")
        self.cmb_dek_yon.addItem("ALACAK", "ALACAK")
        self.spn_dek_tutar = QtWidgets.QDoubleSpinBox()
        self.spn_dek_tutar.setRange(0.0, 999_999_999.0)
        self.txt_dek_ack = QtWidgets.QLineEdit()
        for cw in (self.banner_cari, self.lbl_ekstre_header, self.lbl_ekstre_bakiye, self.lbl_ekstre_summary, self.dt_dek, self.txt_dek_no, self.cmb_dek_yon, self.spn_dek_tutar, self.txt_dek_ack):
            cl.addWidget(cw)
        vbox.addWidget(compat_host)

        from zirvepardus.ui.raporlar import attach_raporlar_tab
        self.raporlar_tab = attach_raporlar_tab(self.tabs, self.repo, self.firma_id, "cari")
        vbox.addWidget(self.tabs, 1)

        # 3. Alt Fonksiyon Tuş Çubuğu (FunctionKeyBar)
        vbox.addWidget(
            FunctionKeyBar(
                self,
                [
                    ("F2", "Cari Kartı Kaydet", self.save_cari),
                    ("F3", "Yeni Cari Kart", self.new_cari_form),
                    ("F4", "Ekstre / Liste Geç", self.toggle_tab),
                    ("F5", "Yenile", self.refresh_all),
                    ("F8", "Cari Ekstre Yazdır / PDF", self.print_ekstre),
                    ("Ctrl+B", "Ba-Bs Mutabakat", self.open_babs_mutabakat),
                    ("Delete", "Cari Sil", self.delete_cari_action),
                    ("Esc", "Modülü Kapat", self.close_cb),
                ],
            )
        )

        from zirvepardus.ui.erp_adapter import attach_erp_strip
        attach_erp_strip(
            self,
            vbox,
            "cari",
            on_new=self.open_new_cari_dialog,
            on_save=self.save_cari,
            on_guide=self.toggle_tab,
            f9_actions=[
                ("Cari Hesap Ekstresi", lambda: self.tabs.setCurrentIndex(1)),
                ("Yeni Dekont / İşlem", self.add_dekont),
                ("Form Ba-Bs Mutabakatı", self.open_babs_mutabakat),
                ("Ekstre Yazdır / PDF", self.print_ekstre),
            ],
        )

        self.refresh_all()

    # ------------------------------------------------------------------
    # YARDIMCI GÖRSEL BİLEŞENLER
    # ------------------------------------------------------------------
    @staticmethod
    def _make_mini_kpi(title: str, val_text: str, color: str) -> tuple[QtWidgets.QFrame, QtWidgets.QLabel]:
        card = QtWidgets.QFrame()
        card.setObjectName("ZirveMiniKpi")
        card.setStyleSheet(f"""
            QFrame#ZirveMiniKpi {{
                background-color: #FFFFFF;
                border: 1px solid #C2CEDB;
                border-top: 3px solid {color};
                border-radius: 3px;
            }}
        """)
        vl = QtWidgets.QVBoxLayout(card)
        vl.setContentsMargins(10, 6, 10, 6)
        vl.setSpacing(2)

        lbl_t = QtWidgets.QLabel(title)
        lbl_t.setStyleSheet(f"border: none; background: transparent; font-size: 10px; font-weight: bold; color: {color}; letter-spacing: 0.3px;")
        vl.addWidget(lbl_t)

        lbl_v = QtWidgets.QLabel(val_text)
        lbl_v.setStyleSheet("border: none; background: transparent; font-size: 14px; font-weight: bold; color: #16324F;")
        vl.addWidget(lbl_v)
        return card, lbl_v

    def _make_flt_btn(self, text: str, cat_key: str, layout: QtWidgets.QLayout, checked: bool = False) -> QtWidgets.QPushButton:
        btn = QtWidgets.QPushButton(text)
        btn.setObjectName("FilterBtn")
        btn.setCheckable(True)
        btn.setChecked(checked)
        btn.setCursor(QtCore.Qt.PointingHandCursor)
        btn.clicked.connect(lambda: self._set_filter_kategori(cat_key))
        layout.addWidget(btn)
        return btn

    def _set_filter_kategori(self, cat: str) -> None:
        self._filter_kategori = cat
        self.btn_f_all.setChecked(cat == "all")
        self.btn_f_borc.setChecked(cat == "borc")
        self.btn_f_alacak.setChecked(cat == "alacak")
        self.btn_f_alici.setChecked(cat == "alici")
        self.btn_f_satici.setChecked(cat == "satici")
        self.refresh_cariler()

    # ------------------------------------------------------------------
    # TARİH ARALIĞI KISAYOLLARI
    # ------------------------------------------------------------------
    def _set_range_today(self) -> None:
        self.dt_baslangic.setDate(QtCore.QDate.currentDate())
        self.dt_bitis.setDate(QtCore.QDate.currentDate())
        self.refresh_ekstre()

    def _set_range_month(self) -> None:
        td = date.today()
        self.dt_baslangic.setDate(QtCore.QDate(td.year, td.month, 1))
        import calendar
        son_gun = calendar.monthrange(td.year, td.month)[1]
        self.dt_bitis.setDate(QtCore.QDate(td.year, td.month, son_gun))
        self.refresh_ekstre()

    def _set_range_year(self) -> None:
        td = date.today()
        self.dt_baslangic.setDate(QtCore.QDate(td.year, 1, 1))
        self.dt_bitis.setDate(QtCore.QDate(td.year, 12, 31))
        self.refresh_ekstre()

    def _set_range_all(self) -> None:
        self.dt_baslangic.setDate(QtCore.QDate(2000, 1, 1))
        self.dt_bitis.setDate(QtCore.QDate(2099, 12, 31))
        self.refresh_ekstre()

    def toggle_tab(self) -> None:
        self.tabs.setCurrentIndex(1 if self.tabs.currentIndex() == 0 else 0)

    # ------------------------------------------------------------------
    # VERİ YENİLEME VE LİSTELEME
    # ------------------------------------------------------------------
    def refresh_all(self) -> None:
        self.refresh_cariler()
        self.refresh_ekstre()

    def _auto_muh_kodu(self) -> None:
        if not self.secili_cari_id:
            self.txt_muh.setText("320.01" if self.cmb_tip.currentData() == "SATICI" else "120.01")

    def _refresh_satici_combo(self) -> None:
        if not hasattr(self, "cmb_satici"):
            return
        cur_val = self.cmb_satici.currentData() or ""
        self.cmb_satici.clear()
        self.cmb_satici.addItem("--- Satıcı / Plasiyer Yok ---", "")
        for s in self.repo.list_saticilar(self.firma_id, sadece_aktif=True):
            self.cmb_satici.addItem(f"[{s['kod']}] {s['ad_soyad']}", s["kod"])
        idx = self.cmb_satici.findData(cur_val)
        if idx >= 0:
            self.cmb_satici.setCurrentIndex(idx)

    def new_cari_form(self) -> None:
        self.secili_cari_id = None
        sayi = len(self.repo.list_cariler(self.firma_id)) + 1
        d = self._cari_dlg
        d.txt_kod.setText(f"CRI-{sayi:03d}")
        d.txt_unvan.clear()
        d.txt_kisa_ad.clear()
        d.cmb_mukellef.setCurrentIndex(0)
        d.txt_vd.clear()
        d.txt_vkn.clear()
        d.txt_grup_kodu.clear()
        d.txt_ozel_kod.clear()
        d.cmb_efatura_senaryo.setCurrentIndex(0)
        d.txt_efatura_pk.clear()
        d.chk_aktif.setChecked(True)
        d.txt_yetkili.clear()
        d.txt_tel.clear()
        d.txt_tel2.clear()
        d.txt_faks.clear()
        d.txt_eposta.clear()
        d.txt_web.clear()
        d.txt_adres.clear()
        d.txt_ilce.clear()
        d.txt_il.clear()
        d.txt_ulke.setText("TÜRKİYE")
        d.txt_posta_kodu.clear()
        d.txt_sevk_adresi.clear()
        d.cmb_pb.setCurrentIndex(0)
        d.spn_vade_gun.setValue(0)
        d.spn_risk.setValue(0.0)
        d.spn_iskonto.setValue(0.0)
        d.spn_faiz.setValue(0.0)
        d.cmb_fiyat_grubu.setCurrentIndex(0)
        d.cmb_odeme_sekli.setCurrentIndex(0)
        d.txt_banka_adi.clear()
        d.txt_banka_sube.clear()
        d.txt_iban.clear()
        d.txt_ticaret_sicil.clear()
        d.txt_mersis.clear()
        d.txt_notlar.clear()
        d.txt_muh.setText("320.01" if self.cmb_tip.currentData() == "SATICI" else "120.01")
        self._refresh_satici_combo()
        d.cmb_satici.setCurrentIndex(0)
        d.form_tabs.setCurrentIndex(0)
        d.txt_unvan.setFocus()
        self.tabs.setCurrentIndex(0)

    def open_new_cari_dialog(self) -> None:
        from zirvepardus.ui.erp_forms import open_cari_kart_form

        open_cari_kart_form(self, mode="NEW", cari_data=None)

    def open_inspect_cari_dialog(self) -> None:
        if self.tbl_cari.currentRow() < 0 or not self.secili_cari_id:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.information(self, "Seçim Yok", "İncelemek için listeden bir cari kart seçin.")
            return
        from zirvepardus.ui.erp_forms import open_cari_kart_form

        cari_data = self.repo.get_cari(self.secili_cari_id)
        open_cari_kart_form(self, mode="INSPECT", cari_data=cari_data)

    def open_edit_cari_dialog(self) -> None:
        if self.tbl_cari.currentRow() < 0 or not self.secili_cari_id:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.information(self, "Seçim Yok", "Değiştirmek için listeden bir cari kart seçin.")
            return
        from zirvepardus.ui.erp_forms import open_cari_kart_form

        cari_data = self.repo.get_cari(self.secili_cari_id)
        open_cari_kart_form(self, mode="EDIT", cari_data=cari_data)

    def copy_selected_cari(self) -> None:
        if self.tbl_cari.currentRow() < 0 or not self.secili_cari_id:
            return
        from zirvepardus.ui.erp_forms import open_cari_kart_form

        cari_data = dict(self.repo.get_cari(self.secili_cari_id) or {})
        cari_data.pop("id", None)
        cari_data["kod"] = f"{cari_data.get('kod', 'CRI')}_KOPYA"
        open_cari_kart_form(self, mode="NEW", cari_data=cari_data)

    def open_dekont_dialog(self, default_tur: str = "BORC_DEKONTU") -> None:
        from zirvepardus.ui.zirve_finansman_dialogs import ZirveCariDekontDialog

        cari = self.repo.get_cari(self.secili_cari_id) if self.secili_cari_id else None
        dlg = ZirveCariDekontDialog(self.repo, self.firma_id, default_tur=default_tur, default_cari=cari, parent=self)
        if dlg.exec_() == QtWidgets.QDialog.Accepted or dlg.saved_ids:
            self.refresh_all()
            self.veri_degisti.emit()

    def open_odeme_tahsilat_dialog(self, default_tur: str = "ODEME") -> None:
        from zirvepardus.ui.zirve_finansman_dialogs import ZirveCariOdemeTahsilatDialog

        cari = self.repo.get_cari(self.secili_cari_id) if self.secili_cari_id else None
        dlg = ZirveCariOdemeTahsilatDialog(self.repo, self.firma_id, default_tur=default_tur, default_cari=cari, parent=self)
        if dlg.exec_() == QtWidgets.QDialog.Accepted or dlg.saved_ids:
            self.refresh_all()
            self.veri_degisti.emit()

    def open_virman_dialog(self) -> None:
        from zirvepardus.ui.zirve_finansman_dialogs import ZirveCariVirmanDialog

        cari = self.repo.get_cari(self.secili_cari_id) if self.secili_cari_id else None
        dlg = ZirveCariVirmanDialog(self.repo, self.firma_id, default_cari=cari, parent=self)
        if dlg.exec_() == QtWidgets.QDialog.Accepted or dlg.saved_ids:
            self.refresh_all()
            self.veri_degisti.emit()

    def open_acilis_dialog(self) -> None:
        from zirvepardus.ui.zirve_finansman_dialogs import ZirveCariAcilisFisiDialog

        cari = self.repo.get_cari(self.secili_cari_id) if self.secili_cari_id else None
        dlg = ZirveCariAcilisFisiDialog(self.repo, self.firma_id, default_cari=cari, parent=self)
        if dlg.exec_() == QtWidgets.QDialog.Accepted or dlg.saved_ids:
            self.refresh_all()
            self.veri_degisti.emit()

    def open_toplu_dekont_dialog(self) -> None:
        from zirvepardus.ui.zirve_finansman_dialogs import ZirveTopluDekontDialog

        dlg = ZirveTopluDekontDialog(self.repo, self.firma_id, parent=self)
        if dlg.exec_() == QtWidgets.QDialog.Accepted or dlg.saved_ids:
            self.refresh_all()
            self.veri_degisti.emit()

    def open_toplu_cari_sil_dialog(self) -> None:
        from zirvepardus.ui.zirve_finansman_dialogs import ZirveTopluCariSilDialog

        dlg = ZirveTopluCariSilDialog(self.repo, self.firma_id, parent=self)
        if dlg.exec_() == QtWidgets.QDialog.Accepted or dlg.deleted_count:
            self.refresh_all()
            self.veri_degisti.emit()

    def open_banka_fisi_dialog(self) -> None:
        from zirvepardus.ui.zirve_finansman_dialogs import ZirveBankaFisiDialog

        dlg = ZirveBankaFisiDialog(self.repo, self.firma_id, parent=self)
        if dlg.exec_() == QtWidgets.QDialog.Accepted or dlg.saved_ids:
            self.refresh_all()
            self.veri_degisti.emit()

    def open_fatura_rapor_dialog(self) -> None:
        from zirvepardus.ui.zirve_finansman_dialogs import ZirveFaturaRaporDialog

        dlg = ZirveFaturaRaporDialog(self.repo, self.firma_id, parent=self)
        dlg.exec_()

    def open_toplu_fatura_dialog(self) -> None:
        from zirvepardus.ui.zirve_finansman_dialogs import ZirveTopluFaturaDialog

        dlg = ZirveTopluFaturaDialog(self.repo, self.firma_id, parent=self)
        if dlg.exec_() == QtWidgets.QDialog.Accepted:
            self.refresh_all()
            self.veri_degisti.emit()

    def open_cek_senet_durum_dialog(self) -> None:
        from zirvepardus.ui.zirve_finansman_dialogs import ZirveCekSenetDurumDegistirDialog

        dlg = ZirveCekSenetDurumDegistirDialog(self.repo, self.firma_id, parent=self)
        if dlg.exec_() == QtWidgets.QDialog.Accepted or dlg.updated_count:
            self.refresh_all()
            self.veri_degisti.emit()

    def find_ekstre_evrak_dialog(self) -> None:
        txt, ok = QtWidgets.QInputDialog.getText(self, "Evrak Bul", "Evrak No veya Açıklama:")
        if not ok or not txt.strip():
            return
        q = txt.strip().upper()
        for r in range(self.tbl_ekstre.rowCount()):
            row_txt = " ".join(self.tbl_ekstre.item(r, c).text().upper() if self.tbl_ekstre.item(r, c) else "" for c in range(self.tbl_ekstre.columnCount()))
            if q in row_txt:
                self.tbl_ekstre.selectRow(r)
                return
        QtWidgets.QMessageBox.information(self, "Evrak Bul", f"'{txt}' ile eşleşen hareket bulunamadı.")

    def _delete_secili_ekstre_hareket(self) -> None:
        r = self.tbl_ekstre.currentRow()
        if r < 0 or not self.tbl_ekstre.item(r, 0):
            return
        hid = self.tbl_ekstre.item(r, 0).data(QtCore.Qt.UserRole)
        if hid:
            self.repo.conn.execute("DELETE FROM cari_hareketler WHERE id = ?", (int(hid),))
            self.repo.conn.commit()
            self.refresh_all()
            self.veri_degisti.emit()

    def _on_cari_selected(self) -> None:
        r = self.tbl_cari.currentRow()
        if r < 0 or not self.tbl_cari.item(r, 0):
            return
        c = self.tbl_cari.item(r, 0).data(QtCore.Qt.UserRole)
        self.secili_cari_id = int(c["id"])
        d = self._cari_dlg
        d.txt_kod.setText(c["kod"])
        d.txt_unvan.setText(c["unvan"])
        d.txt_kisa_ad.setText(c.get("kisa_ad") or "")
        idx = d.cmb_tip.findData(c["cari_tipi"])
        if idx >= 0:
            d.cmb_tip.setCurrentIndex(idx)
        m_idx = d.cmb_mukellef.findData(c.get("mukellef_turu") or "TUZEL")
        if m_idx >= 0:
            d.cmb_mukellef.setCurrentIndex(m_idx)
        d.txt_vd.setText(c.get("vergi_dairesi") or "")
        d.txt_vkn.setText(c.get("vergi_no") or "")
        d.txt_grup_kodu.setText(c.get("grup_kodu") or "")
        d.txt_ozel_kod.setText(c.get("ozel_kod") or "")
        ef_idx = d.cmb_efatura_senaryo.findData(c.get("efatura_senaryo") or "EARSIV")
        if ef_idx >= 0:
            d.cmb_efatura_senaryo.setCurrentIndex(ef_idx)
        d.txt_efatura_pk.setText(c.get("efatura_pk") or "")
        d.chk_aktif.setChecked(bool(c.get("aktif", 1)))
        d.txt_yetkili.setText(c.get("yetkili") or "")
        d.txt_tel.setText(c.get("telefon") or "")
        d.txt_tel2.setText(c.get("telefon2") or "")
        d.txt_faks.setText(c.get("faks") or "")
        d.txt_eposta.setText(c.get("eposta") or "")
        d.txt_web.setText(c.get("web_sitesi") or "")
        d.txt_adres.setText(c.get("adres") or "")
        d.txt_ilce.setText(c.get("ilce") or "")
        d.txt_il.setText(c.get("il") or "")
        d.txt_ulke.setText(c.get("ulke") or "TÜRKİYE")
        d.txt_posta_kodu.setText(c.get("posta_kodu") or "")
        d.txt_sevk_adresi.setText(c.get("sevk_adresi") or "")
        pb_idx = d.cmb_pb.findText(c.get("para_birimi") or "TRY")
        if pb_idx >= 0:
            d.cmb_pb.setCurrentIndex(pb_idx)
        d.spn_vade_gun.setValue(int(c.get("vade_gun") or 0))
        d.spn_risk.setValue(float(c.get("risk_limiti") or 0.0))
        d.spn_iskonto.setValue(float(c.get("iskonto_orani") or 0.0))
        d.spn_faiz.setValue(float(c.get("faiz_orani") or 0.0))
        fg_idx = d.cmb_fiyat_grubu.findData(c.get("fiyat_grubu") or "1")
        if fg_idx >= 0:
            d.cmb_fiyat_grubu.setCurrentIndex(fg_idx)
        od_idx = d.cmb_odeme_sekli.findData(c.get("odeme_sekli") or "ACIK_HESAP")
        if od_idx >= 0:
            d.cmb_odeme_sekli.setCurrentIndex(od_idx)
        d.txt_banka_adi.setText(c.get("banka_adi") or "")
        d.txt_banka_sube.setText(c.get("banka_sube") or "")
        d.txt_iban.setText(c.get("iban") or "")
        d.txt_muh.setText(c.get("muhasebe_kodu") or "120.01")
        d.txt_ticaret_sicil.setText(c.get("ticaret_sicil_no") or "")
        d.txt_mersis.setText(c.get("mersis_no") or "")
        d.txt_notlar.setPlainText(c.get("notlar") or "")
        self._refresh_satici_combo()
        s_idx = d.cmb_satici.findData(c.get("satici_kodu") or "")
        if s_idx >= 0:
            d.cmb_satici.setCurrentIndex(s_idx)
        self.refresh_ekstre()

    def refresh_cariler(self) -> None:
        rows = self.repo.list_cariler(self.firma_id, self.txt_ara.text())
        kod_q = self.txt_ara_kod.text().strip().lower() if hasattr(self, "txt_ara_kod") else ""
        if kod_q:
            rows = [r for r in rows if kod_q in str(r.get("kod") or "").lower()]

        # Kullanıcı Cari Yetki Filtresi (Resmi Zirve / Pardus Personel vb. Cari Kısıtı)
        aktif_user = getattr(self.parent(), "kullanici_adi", "SERVER") if self.parent() else "SERVER"
        if aktif_user.upper() != "SERVER":
            cari_izinler = self.repo.get_kullanici_cari_yetkileri(aktif_user, self.firma_id)
            rows = [r for r in rows if cari_izinler.get(r.get("cari_tipi", "DIGER").upper(), True)]

        # Kategori filtresi
        cat = getattr(self, "_filter_kategori", "all")
        if cat == "borc":
            rows = [r for r in rows if r["bakiye_yonu"] == "B"]
        elif cat == "alacak":
            rows = [r for r in rows if r["bakiye_yonu"] == "A"]
        elif cat == "alici":
            rows = [r for r in rows if r["cari_tipi"] == "ALICI" or r["muhasebe_kodu"].startswith("120")]
        elif cat == "satici":
            rows = [r for r in rows if r["cari_tipi"] == "SATICI" or r["muhasebe_kodu"].startswith("320")]
        elif cat in ("her_ikisi", "ortak", "ozel", "personel", "plasiyer"):
            tip_map = {
                "her_ikisi": ("HER_IKISI", "HER İKİSİ", "ALICI/SATICI"),
                "ortak": ("ORTAK",),
                "ozel": ("OZEL", "ÖZEL CARİ", "OZEL CARI"),
                "personel": ("PERSONEL",),
                "plasiyer": ("PLASIYER", "PLASİYER"),
            }
            targets = tip_map[cat]
            rows = [r for r in rows if str(r.get("cari_tipi") or "").upper() in targets]

        # Mini KPI Kartlarını Güncelle
        tum_cariler = self.repo.list_cariler(self.firma_id)
        top_alacak = sum(c["bakiye"] for c in tum_cariler if c["bakiye_yonu"] == "B")
        top_borc = sum(c["bakiye"] for c in tum_cariler if c["bakiye_yonu"] == "A")
        net = round(top_alacak - top_borc, 2)
        net_yon = "Alacaklı" if net > 0.004 else ("Borçlu" if net < -0.004 else "Dengede")

        self.lbl_kpi_sayi.setText(f"{len(tum_cariler)} Cari Kart")
        self.lbl_kpi_alacak.setText(f"₺ {fmt_money(top_alacak)}")
        self.lbl_kpi_borc.setText(f"₺ {fmt_money(top_borc)}")
        self.lbl_kpi_net.setText(f"₺ {fmt_money(abs(net))} ({net_yon})")

        self.tbl_cari.setRowCount(len(rows))
        for i, c in enumerate(rows):
            yon = c["bakiye_yonu"]
            bakiye_str = f"{fmt_money(c['bakiye'])} ({yon})"

            vals = [
                c["kod"],
                c["unvan"],
                c["cari_tipi"],
                c["muhasebe_kodu"],
                c.get("vergi_no") or "-",
                fmt_money(c["toplam_borc"]),
                fmt_money(c["toplam_alacak"]),
                bakiye_str,
            ]

            bg_color = None
            if yon == "B":
                bg_color = QtGui.QColor("#F0F7FF")
            elif yon == "A":
                bg_color = QtGui.QColor("#FFF5F5")

            for c_i, val in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(val)
                if bg_color and i % 2 == 0:
                    it.setBackground(bg_color)
                if c_i == 0:
                    it.setData(QtCore.Qt.UserRole, c)
                    it.setFont(QtGui.QFont("DejaVu Sans", 9, QtGui.QFont.Bold))
                if c_i in (5, 6, 7):
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                if c_i == 7:
                    it.setFont(QtGui.QFont("DejaVu Sans", 9, QtGui.QFont.Bold))
                    if yon == "B":
                        it.setForeground(QtGui.QColor("#0D47A1"))
                    elif yon == "A":
                        it.setForeground(QtGui.QColor("#B71C1C"))

                self.tbl_cari.setItem(i, c_i, it)

        if rows and not self.secili_cari_id:
            self.tbl_cari.selectRow(0)

    def refresh_ekstre(self) -> None:
        if not self.secili_cari_id:
            self.tbl_ekstre.setRowCount(0)
            self.lbl_ekstre_header.setText("Henüz bir Cari seçilmedi.")
            self.lbl_ekstre_bakiye.setText("Bakiye: ₺ 0,00 (-)")
            self.lbl_ekstre_summary.setText("Toplam Borç: 0,00 TL  |  Toplam Alacak: 0,00 TL  |  Kalan Bakiye: 0,00 TL (-)")
            return

        cari = self.repo.get_cari(self.secili_cari_id) or {}
        baslangic = self.dt_baslangic.date().toString("yyyy-MM-dd")
        bitis = self.dt_bitis.date().toString("yyyy-MM-dd")

        rows = self.repo.get_cari_ekstre(self.secili_cari_id, baslangic, bitis)

        # Cari Banner Güncellemesi
        bakiye = rows[-1]["bakiye"] if rows else 0.0
        yon = rows[-1]["bakiye_yonu"] if rows else "-"
        yon_str = "Borçlu" if yon == "B" else ("Alacaklı" if yon == "A" else "Kapalı")

        self.lbl_ekstre_header.setText(
            f"[{cari.get('kod', '')}] {cari.get('unvan', '')}   •   VKN/TCKN: {cari.get('vergi_no', '-')}"
        )
        self.lbl_ekstre_bakiye.setText(f"Bakiye: ₺ {fmt_money(bakiye)} ({yon_str})")
        if yon == "B":
            self.lbl_ekstre_bakiye.setStyleSheet("background-color: #1565C0; color: #FFFFFF; font-size: 12px; font-weight: bold; padding: 4px 10px; border-radius: 4px;")
        elif yon == "A":
            self.lbl_ekstre_bakiye.setStyleSheet("background-color: #C62828; color: #FFFFFF; font-size: 12px; font-weight: bold; padding: 4px 10px; border-radius: 4px;")
        else:
            self.lbl_ekstre_bakiye.setStyleSheet("background-color: #546E7A; color: #FFFFFF; font-size: 12px; font-weight: bold; padding: 4px 10px; border-radius: 4px;")

        top_b = sum(float(r["borc"]) for r in rows)
        top_a = sum(float(r["alacak"]) for r in rows)
        self.lbl_ekstre_summary.setText(
            f"Toplam Borç: {fmt_money(top_b)} TL  |  Toplam Alacak: {fmt_money(top_a)} TL  |  "
            f"Dönem Sonu Bakiye: {fmt_money(bakiye)} TL ({yon_str})"
        )

        self.tbl_ekstre.setRowCount(len(rows))
        for i, r in enumerate(rows):
            vals = [
                r["tarih"],
                r["evrak_no"],
                r["islem_turu"],
                r["aciklama"],
                fmt_money(r["borc"]),
                fmt_money(r["alacak"]),
                f"{fmt_money(r['bakiye'])} ({r['bakiye_yonu']})",
            ]
            for c_i, val in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(val)
                if c_i in (4, 5, 6):
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                if c_i == 6:
                    it.setFont(QtGui.QFont("DejaVu Sans", 9, QtGui.QFont.Bold))
                self.tbl_ekstre.setItem(i, c_i, it)

    # ------------------------------------------------------------------
    # İŞLEM METOTLARI (KAYDET, SİL, DEKONT, YAZDIR, MUTABAKAT)
    # ------------------------------------------------------------------
    def save_cari(self) -> bool:
        try:
            d = self._cari_dlg
            self.secili_cari_id = self.repo.upsert_cari(
                firma_id=self.firma_id,
                kod=self.txt_kod.text(),
                unvan=self.txt_unvan.text(),
                cari_tipi=self.cmb_tip.currentData(),
                vergi_dairesi=self.txt_vd.text(),
                vergi_no=self.txt_vkn.text(),
                telefon=self.txt_tel.text(),
                eposta=self.txt_eposta.text(),
                adres=self.txt_adres.text(),
                risk_limiti=self.spn_risk.value(),
                muhasebe_kodu=self.txt_muh.text(),
                cari_id=self.secili_cari_id,
                satici_kodu=self.cmb_satici.currentData() if hasattr(self, "cmb_satici") else "",
                kisa_ad=d.txt_kisa_ad.text(),
                mukellef_turu=d.cmb_mukellef.currentData() or "TUZEL",
                grup_kodu=d.txt_grup_kodu.text(),
                ozel_kod=d.txt_ozel_kod.text(),
                efatura_senaryo=d.cmb_efatura_senaryo.currentData() or "EARSIV",
                efatura_pk=d.txt_efatura_pk.text(),
                aktif=1 if d.chk_aktif.isChecked() else 0,
                yetkili=d.txt_yetkili.text(),
                telefon2=d.txt_tel2.text(),
                faks=d.txt_faks.text(),
                web_sitesi=d.txt_web.text(),
                ilce=d.txt_ilce.text(),
                il=d.txt_il.text(),
                ulke=d.txt_ulke.text(),
                posta_kodu=d.txt_posta_kodu.text(),
                sevk_adresi=d.txt_sevk_adresi.text(),
                para_birimi=d.cmb_pb.currentText(),
                vade_gun=d.spn_vade_gun.value(),
                iskonto_orani=d.spn_iskonto.value(),
                faiz_orani=d.spn_faiz.value(),
                fiyat_grubu=d.cmb_fiyat_grubu.currentData() or "1",
                odeme_sekli=d.cmb_odeme_sekli.currentData() or "ACIK_HESAP",
                banka_adi=d.txt_banka_adi.text(),
                banka_sube=d.txt_banka_sube.text(),
                iban=d.txt_iban.text(),
                ticaret_sicil_no=d.txt_ticaret_sicil.text(),
                mersis_no=d.txt_mersis.text(),
                notlar=d.txt_notlar.toPlainText(),
            )
            self.refresh_all()
            self.veri_degisti.emit()
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.information(self, "Cari Kaydedildi", "Cari hesap kartı başarıyla kaydedildi.")
            return True
        except Exception as exc:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Cari Kart Hatası", str(exc))
                return False
            else:
                raise

    def delete_cari_action(self) -> None:
        if not self.secili_cari_id:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Uyarı", "Silmek için listeden bir Cari Kart seçiniz.")
            return
        cari = self.repo.get_cari(self.secili_cari_id) or {}
        if QtWidgets.QApplication.platformName() != "offscreen":
            ans = QtWidgets.QMessageBox.question(
                self,
                "Cari Kart Silme Onayı",
                f"[{cari.get('kod', '')}] {cari.get('unvan', '')} isimli cari kart silinecek.\n"
                "Bu işlemi onaylıyor musunuz?",
                QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No,
            )
            if ans != QtWidgets.QMessageBox.Yes:
                return
        try:
            self.repo.delete_cari(self.secili_cari_id)
            self.secili_cari_id = None
            self.new_cari_form()
            self.refresh_all()
            self.veri_degisti.emit()
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.information(self, "Cari Silindi", "Cari kart başarıyla silindi.")
        except Exception as exc:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Silme Engellendi", str(exc))
            else:
                raise

    def add_dekont(self) -> None:
        if not self.secili_cari_id:
            QtWidgets.QMessageBox.warning(self, "Uyarı", "Önce bir Cari Kart seçiniz.")
            return
        tutar = self.spn_dek_tutar.value()
        if tutar <= 0:
            QtWidgets.QMessageBox.warning(self, "Uyarı", "Dekont tutarı 0'dan büyük olmalıdır.")
            return
        yon = self.cmb_dek_yon.currentData()
        self.repo.add_cari_dekont(
            self.firma_id,
            self.secili_cari_id,
            self.dt_dek.date().toString("yyyy-MM-dd"),
            self.txt_dek_no.text(),
            "DEKONT",
            self.txt_dek_ack.text() or "Cari Borç/Alacak Dekont Kaydı",
            tutar if yon == "BORC" else 0.0,
            tutar if yon == "ALACAK" else 0.0,
        )
        self.spn_dek_tutar.setValue(0.0)
        self.refresh_all()
        self.veri_degisti.emit()

    def print_ekstre(self) -> None:
        if not self.secili_cari_id:
            QtWidgets.QMessageBox.warning(self, "Uyarı", "Ekstresi yazdırılacak bir Cari Hesap seçiniz.")
            return
        firma = self.repo.get_firma(self.firma_id) or {}
        baslangic = self.dt_baslangic.date().toString("yyyy-MM-dd")
        bitis = self.dt_bitis.date().toString("yyyy-MM-dd")
        rows = self.repo.get_cari_ekstre(self.secili_cari_id, baslangic, bitis)
        cari = self.repo.get_cari(self.secili_cari_id) or {}

        trs = [
            f"<tr><td>{r['tarih']}</td><td>{r['evrak_no']}</td><td>{r['islem_turu']}</td>"
            f"<td>{r['aciklama']}</td><td class='num'>{fmt_money(r['borc'])}</td>"
            f"<td class='num'>{fmt_money(r['alacak'])}</td><td class='num'><b>{fmt_money(r['bakiye'])} ({r['bakiye_yonu']})</b></td></tr>"
            for r in rows
        ]
        top_b = sum(float(r["borc"]) for r in rows)
        top_a = sum(float(r["alacak"]) for r in rows)
        net_bak = rows[-1]["bakiye"] if rows else 0.0
        yon_str = rows[-1]["bakiye_yonu"] if rows else "-"

        trs.append(
            f"<tr style='background:#EBF3FA; font-weight:bold;'><td colspan='4'>TOPLAMLAR</td>"
            f"<td class='num'>{fmt_money(top_b)} TL</td><td class='num'>{fmt_money(top_a)} TL</td>"
            f"<td class='num'>{fmt_money(net_bak)} TL ({yon_str})</td></tr>"
        )

        govde = (
            f"<div style='margin-bottom:12px; font-size:12px; background:#F4F7FA; padding:8px; border-radius:4px;'>"
            f"<b>VKN/TCKN:</b> {cari.get('vergi_no', '-')} &nbsp;|&nbsp; <b>Vergi Dairesi:</b> {cari.get('vergi_dairesi', '-')} &nbsp;|&nbsp; "
            f"<b>Tarih Aralığı:</b> {baslangic} — {bitis}</div>"
            "<table><thead><tr><th>Tarih</th><th>Evrak No</th><th>Tür</th><th>Açıklama</th>"
            f"<th>Borç (TL)</th><th>Alacak (TL)</th><th>Yürüyen Bakiye</th></tr></thead><tbody>{''.join(trs)}</tbody></table>"
        )
        html = build_report_html(firma, f"CARİ HESAP EKSTRESİ — {cari.get('unvan', '')}", f"Cari Kodu: {cari.get('kod', '')}", govde)
        HtmlReportDialog("Cari Hesap Ekstresi", html, f"cari_ekstre_{cari.get('kod', '')}.pdf", parent=self).exec_()

    def open_taksitli_satis_dialog(self) -> None:
        from zirvepardus.ui.zirve_finansman_dialogs import ZirveTaksitliSatisDialog

        dlg = ZirveTaksitliSatisDialog(
            self.repo,
            self.firma_id,
            selected_cari_id=self.secili_cari_id,
            parent=self,
        )
        dlg.exec_()

    def open_silinen_cariler_dialog(self) -> None:
        QtWidgets.QMessageBox.information(
            self,
            "Silinen Cari Listesi",
            "Silinen veya pasife alınan cari kartlar için arşiv kaydı bulunmamaktadır.",
        )

    def open_sube_bakiyeleri_dialog(self) -> None:
        cariler = self.repo.list_cariler(self.firma_id)
        sube_ozet: dict[str, list[float]] = {}
        for c in cariler:
            sube = str(c.get("sehir") or "MERKEZ").strip() or "MERKEZ"
            borc = float(c.get("toplam_borc") or 0.0)
            alacak = float(c.get("toplam_alacak") or 0.0)
            acc = sube_ozet.setdefault(sube, [0.0, 0.0, 0.0])
            acc[0] += borc
            acc[1] += alacak
            acc[2] += borc - alacak
        satirlar = [
            f"{sube}: Borç {fmt_money(v[0])} | Alacak {fmt_money(v[1])} | Bakiye {fmt_money(v[2])}"
            for sube, v in sorted(sube_ozet.items())
        ]
        QtWidgets.QMessageBox.information(
            self,
            "Cari Şube Bakiyeleri",
            "\n".join(satirlar) if satirlar else "Kayıtlı cari kart bulunamadı.",
        )

    def open_babs_mutabakat(self) -> None:
        if not self.secili_cari_id:
            QtWidgets.QMessageBox.warning(self, "Uyarı", "Mutabakat mektubu hazırlanacak bir Cari Hesap seçiniz.")
            return
        dlg = ZirveCariMutabakatDialog(self.repo, self.firma_id, self.secili_cari_id, parent=self)
        dlg.exec_()

    def _on_cari_context_menu(self, pos: QtCore.QPoint) -> QtWidgets.QMenu:
        row = self.tbl_cari.rowAt(pos.y())
        if row >= 0:
            self.tbl_cari.selectRow(row)
        menu = QtWidgets.QMenu(self)

        act_ekstre = menu.addAction("🔍 Cari Ekstresine Git")
        act_ekstre.triggered.connect(lambda: self.tabs.setCurrentIndex(1))

        act_incele = menu.addAction("👁 Cari Kartını İncele (Salt Okunur) [F4 / Çift Tık]")
        act_incele.triggered.connect(self.open_inspect_cari_dialog)

        act_duzenle = menu.addAction("✏️ Cari Kartını Değiştir (Düzenle)")
        act_duzenle.triggered.connect(self.open_edit_cari_dialog)

        menu.addSeparator()
        act_yeni = menu.addAction("➕ Yeni Cari Kartı Tanımla [F3]")
        act_yeni.triggered.connect(self.open_new_cari_dialog)

        act_kaydet = menu.addAction("💾 Değişiklikleri Kaydet [F2]")
        act_kaydet.triggered.connect(self.save_cari)

        menu.addSeparator()
        act_mutabakat = menu.addAction("📑 Form Ba-Bs / Cari Mutabakat Mektubu [Ctrl+B]")
        act_mutabakat.triggered.connect(self.open_babs_mutabakat)

        act_print = menu.addAction("🖨️ Cari Ekstresi Yazdır / PDF [F8]")
        act_print.triggered.connect(self.print_ekstre)

        menu.addSeparator()
        act_dekont = menu.addAction("⚡ Hızlı Dekont / Devir Girişi Yap")
        act_dekont.triggered.connect(lambda: (self.tabs.setCurrentIndex(1), self.txt_dek_ack.setFocus()))

        act_csv = menu.addAction("📊 Cari Listesini CSV / Excel'e Aktar")
        act_csv.triggered.connect(lambda: export_table_to_csv(self, self.tbl_cari, "cari_bakiye_listesi.csv"))

        menu.addSeparator()
        act_sil = menu.addAction("🗑️ Cari Kartını Sil [Del]")
        act_sil.triggered.connect(self.delete_cari_action)

        if QtWidgets.QApplication.platformName() != "offscreen":
            menu.exec_(self.tbl_cari.viewport().mapToGlobal(pos))
        return menu

    def _on_ekstre_context_menu(self, pos: QtCore.QPoint) -> QtWidgets.QMenu:
        row = self.tbl_ekstre.rowAt(pos.y())
        if row >= 0:
            self.tbl_ekstre.selectRow(row)
        menu = QtWidgets.QMenu(self)

        act_print = menu.addAction("🖨️ Cari Ekstresi Yazdır / PDF [F8]")
        act_print.triggered.connect(self.print_ekstre)

        act_mutabakat = menu.addAction("📑 Form Ba-Bs Mutabakat Mektubu [Ctrl+B]")
        act_mutabakat.triggered.connect(self.open_babs_mutabakat)

        menu.addSeparator()
        act_dekont = menu.addAction("⚡ Yeni Dekont / Devir Bakiyesi Girişi")
        act_dekont.triggered.connect(lambda: self.txt_dek_ack.setFocus())

        act_csv = menu.addAction("📊 Ekstre Hareketlerini CSV'ye Aktar")
        act_csv.triggered.connect(lambda: export_table_to_csv(self, self.tbl_ekstre, f"cari_ekstre_{self.txt_kod.text()}.csv"))

        if QtWidgets.QApplication.platformName() != "offscreen":
            menu.exec_(self.tbl_ekstre.viewport().mapToGlobal(pos))
        return menu


class StokKartDialog(QtWidgets.QDialog):
    """Yeni Stok Tanımlama, İnceleme (Salt Okunur) ve Değiştirme Popup Formu."""

    def __init__(self, module: "StokModuleWidget") -> None:
        super().__init__(module)
        self.module = module
        self._mode = "NEW"
        self.setWindowTitle("Stok Kartı")
        self.setMinimumWidth(580)
        self.setModal(True)

        vbox = QtWidgets.QVBoxLayout(self)
        vbox.setContentsMargins(12, 10, 12, 10)
        vbox.setSpacing(8)

        from zirvepardus.ui.erp_adapter import attach_erp_dialog_header, get_active_erp_profile
        from zirvepardus.ui.zirve_classic_theme import (
            ZIRVE_FORM_DIALOG_QSS,
            zirve_field_label,
            zirve_hline,
            zirve_metal_btn,
        )

        self._profil = get_active_erp_profile(module)
        if self._profil == "KLASIK":
            self.setWindowTitle("STOK KARTI — Zirve Finansman")
            self.resize(1060, 640)
            self.setMinimumSize(960, 560)
            self.setStyleSheet(ZIRVE_FORM_DIALOG_QSS)
            vbox.setContentsMargins(10, 8, 10, 8)
            vbox.setSpacing(6)
        self.erp_header = attach_erp_dialog_header(
            self,
            vbox,
            module_key="stok",
            title_klasik="Stok Tanıtım Kartı",
            title_logo="MALZEME KARTI (Ticari Mal)",
            title_mikro="Stok Tanıtım Kartı",
            mikro_kod="011100",
            on_save=self._on_save,
            profil=self._profil,
        )
        if self._profil == "KLASIK" and self.erp_header is not None:
            self.erp_header.setVisible(False)

        # Mod Bilgi Şeridi
        self.mode_banner = QtWidgets.QFrame()
        mb_l = QtWidgets.QHBoxLayout(self.mode_banner)
        mb_l.setContentsMargins(10, 4, 10, 4)
        mb_l.setSpacing(8)
        self.lbl_mode = QtWidgets.QLabel("")
        self.lbl_mode.setStyleSheet("font-weight: bold; border: none;")
        mb_l.addWidget(self.lbl_mode, 1)

        self.btn_switch_edit = QtWidgets.QPushButton("✏️ Değiştir Moduna Geç")
        self.btn_switch_edit.setObjectName("PrimaryBtn")
        self.btn_switch_edit.clicked.connect(lambda: self.set_mode("EDIT"))
        mb_l.addWidget(self.btn_switch_edit)
        if self._profil == "KLASIK":
            self.mode_banner.setVisible(False)
        vbox.addWidget(self.mode_banner)

        # Canlı Kâr Marjı Bandı
        self.lbl_kar_marji = QtWidgets.QLabel("💹 Kâr Marjı: %0.0 | KDV Dahil Satış: 0,00 ₺")
        self.lbl_kar_marji.setStyleSheet(
            "background: #FFFFFF; border: 1px solid #BDBDBD; "
            "padding: 4px 8px; font-size: 11px; color: #000080; font-weight: bold;"
        )
        if self._profil != "KLASIK":
            vbox.addWidget(self.lbl_kar_marji)

        self.txt_kod = QtWidgets.QLineEdit()
        self.txt_kod.setPlaceholderText("Örn: STK-001")
        self.txt_kod.setClearButtonEnabled(True)
        self.txt_ad = QtWidgets.QLineEdit()
        self.txt_ad.setPlaceholderText("Ürün ticari tam adı...")
        self.txt_ad.setClearButtonEnabled(True)
        self.txt_barkod = QtWidgets.QLineEdit()
        self.txt_barkod.setPlaceholderText("EAN-13 / Barkod no...")
        self.txt_barkod.setClearButtonEnabled(True)

        def _gen_barkod() -> None:
            import random
            digits = "869" + "".join(str(random.randint(0, 9)) for _ in range(9))
            total = sum(int(d) * (1 if i % 2 == 0 else 3) for i, d in enumerate(digits))
            chk = (10 - (total % 10)) % 10
            self.txt_barkod.setText(digits + str(chk))

        self.btn_barkod_gen = QtWidgets.QPushButton("🎲 Üret")
        self.btn_barkod_gen.setToolTip("Otomatik EAN-13 Barkod Üret")
        self.btn_barkod_gen.setMaximumWidth(68)
        self.btn_barkod_gen.clicked.connect(_gen_barkod)
        w_barkod = QtWidgets.QWidget()
        hb_barkod = QtWidgets.QHBoxLayout(w_barkod)
        hb_barkod.setContentsMargins(0, 0, 0, 0)
        hb_barkod.setSpacing(4)
        hb_barkod.addWidget(self.txt_barkod, 1)
        hb_barkod.addWidget(self.btn_barkod_gen)

        self.cmb_birim = QtWidgets.QComboBox()
        self.cmb_birim.addItems(BIRIMLER)
        self.cmb_kdv = QtWidgets.QComboBox()
        for o in KDV_ORANLARI:
            self.cmb_kdv.addItem(f"%{o}", float(o))
        self.cmb_kdv.setCurrentIndex(3)

        self.spn_alis = QtWidgets.QDoubleSpinBox()
        self.spn_alis.setRange(0.0, 99_999_999.0)
        self.spn_alis.setDecimals(2)
        self.spn_alis.setGroupSeparatorShown(True)
        self.spn_alis.setSuffix(" ₺")

        self.spn_satis = QtWidgets.QDoubleSpinBox()
        self.spn_satis.setRange(0.0, 99_999_999.0)
        self.spn_satis.setDecimals(2)
        self.spn_satis.setGroupSeparatorShown(True)
        self.spn_satis.setSuffix(" ₺")

        def _update_kar_marji() -> None:
            alis = self.spn_alis.value()
            satis = self.spn_satis.value()
            kdv = float(self.cmb_kdv.currentData() or 20.0)
            kdv_dahil = satis * (1.0 + kdv / 100.0)
            fark = satis - alis
            if alis > 0:
                marj = (fark / alis) * 100.0
                self.lbl_kar_marji.setText(
                    f"💹 Kâr Marjı: %{marj:.1f} ({fmt_money(fark)} ₺) | KDV Dahil: {fmt_money(kdv_dahil)} ₺"
                )
                if fark < 0:
                    self.lbl_kar_marji.setStyleSheet(
                        "background: #FEE2E2; border: 1px solid #DC2626; border-radius: 3px; "
                        "padding: 5px 8px; font-size: 11px; color: #991B1B; font-weight: bold;"
                    )
                else:
                    self.lbl_kar_marji.setStyleSheet(
                        "background: #DCFCE7; border: 1px solid #16A34A; border-radius: 3px; "
                        "padding: 5px 8px; font-size: 11px; color: #166534; font-weight: bold;"
                    )
            else:
                self.lbl_kar_marji.setText(
                    f"💹 Kâr: {fmt_money(fark)} ₺ | KDV Dahil Satış: {fmt_money(kdv_dahil)} ₺"
                )
                self.lbl_kar_marji.setStyleSheet(
                    "background: #F0F6FC; border: 1px solid #B6D0E8; border-radius: 3px; "
                    "padding: 5px 8px; font-size: 11px; color: #1E3A8A; font-weight: bold;"
                )

        self.spn_alis.valueChanged.connect(lambda *_: _update_kar_marji())
        self.spn_satis.valueChanged.connect(lambda *_: _update_kar_marji())
        self.cmb_kdv.currentIndexChanged.connect(lambda *_: _update_kar_marji())

        self.spn_kritik = QtWidgets.QDoubleSpinBox()
        self.spn_kritik.setRange(0.0, 999_999.0)
        self.spn_kritik.setValue(5.0)

        self.cmb_depo_secim = QtWidgets.QComboBox()
        self.txt_depo = QtWidgets.QLineEdit("MERKEZ")
        self.txt_depo.setVisible(False)
        self.cmb_depo_secim.currentIndexChanged.connect(
            lambda: self.txt_depo.setText(self.cmb_depo_secim.currentData() or "MERKEZ")
        )
        self.txt_alis_muh = QtWidgets.QLineEdit("153.20")
        self.txt_satis_muh = QtWidgets.QLineEdit("600.20")

        self.cmb_seri_no_kullan = QtWidgets.QComboBox()
        self.cmb_seri_no_kullan.addItem("HAYIR (Seri No Takipsiz)", 0)
        self.cmb_seri_no_kullan.addItem("EVET (Seri No / Lot Takibi Yapılsın)", 1)

        self.txt_birim_2 = QtWidgets.QLineEdit()
        self.txt_birim_2.setPlaceholderText("2. Birim (Örn: Paket)")
        self.spn_birim_2_kat = QtWidgets.QDoubleSpinBox()
        self.spn_birim_2_kat.setRange(0.0001, 999999.0)
        self.spn_birim_2_kat.setValue(1.0)
        self.cmb_birim_2_op = QtWidgets.QComboBox()
        self.cmb_birim_2_op.addItem("* (Çarpı)", "*")
        self.cmb_birim_2_op.addItem("/ (Bölü)", "/")
        w_b2_row = QtWidgets.QWidget()
        w_b2_l = QtWidgets.QHBoxLayout(w_b2_row)
        w_b2_l.setContentsMargins(0, 0, 0, 0)
        w_b2_l.addWidget(self.txt_birim_2, 2)
        w_b2_l.addWidget(self.spn_birim_2_kat, 1)
        w_b2_l.addWidget(self.cmb_birim_2_op, 1)

        self.txt_birim_3 = QtWidgets.QLineEdit()
        self.txt_birim_3.setPlaceholderText("3. Birim (Örn: Koli)")
        self.spn_birim_3_kat = QtWidgets.QDoubleSpinBox()
        self.spn_birim_3_kat.setRange(0.0001, 999999.0)
        self.spn_birim_3_kat.setValue(1.0)
        self.cmb_birim_3_op = QtWidgets.QComboBox()
        self.cmb_birim_3_op.addItem("* (Çarpı)", "*")
        self.cmb_birim_3_op.addItem("/ (Bölü)", "/")
        w_b3_row = QtWidgets.QWidget()
        w_b3_l = QtWidgets.QHBoxLayout(w_b3_row)
        w_b3_l.setContentsMargins(0, 0, 0, 0)
        w_b3_l.addWidget(self.txt_birim_3, 2)
        w_b3_l.addWidget(self.spn_birim_3_kat, 1)
        w_b3_l.addWidget(self.cmb_birim_3_op, 1)

        self.cmb_alis_birim_no = QtWidgets.QComboBox()
        self.cmb_alis_birim_no.addItem("1. Birim (Ana)", 1)
        self.cmb_alis_birim_no.addItem("2. Birim", 2)
        self.cmb_alis_birim_no.addItem("3. Birim", 3)

        self.cmb_satis_birim_no = QtWidgets.QComboBox()
        self.cmb_satis_birim_no.addItem("1. Birim (Ana)", 1)
        self.cmb_satis_birim_no.addItem("2. Birim", 2)
        self.cmb_satis_birim_no.addItem("3. Birim", 3)

        w_bs_row = QtWidgets.QWidget()
        w_bs_l = QtWidgets.QHBoxLayout(w_bs_row)
        w_bs_l.setContentsMargins(0, 0, 0, 0)
        w_bs_l.addWidget(QtWidgets.QLabel("Alış:"))
        w_bs_l.addWidget(self.cmb_alis_birim_no, 1)
        w_bs_l.addWidget(QtWidgets.QLabel("Satış:"))
        w_bs_l.addWidget(self.cmb_satis_birim_no, 1)

        self.txt_ozel_kod = QtWidgets.QLineEdit()
        self.txt_grup_kodu = QtWidgets.QLineEdit()
        self.txt_iade_muh = QtWidgets.QLineEdit("610.01")
        self.txt_notlar = QtWidgets.QPlainTextEdit()

        def _add_new_stok_depo_action() -> Any:
            dlg = ZirveDepoYonetimiDialog(self.module.repo, self.module.firma_id, parent=self)
            dlg.new_depo()
            dlg.exec_()
            self._refresh_depolar_combo()
            return getattr(dlg, "last_saved_depo_kod", None)

        depo_picker = attach_combo_picker(
            self.cmb_depo_secim,
            "Depo Seçimi",
            ["Depo"],
            parent=self,
            on_add_new=_add_new_stok_depo_action,
            add_new_label="➕ Yeni Depo Tanımla [F3]",
        )
        alis_muh_w = attach_hesap_picker(self.txt_alis_muh, module.repo, module.firma_id, self)
        satis_muh_w = attach_hesap_picker(self.txt_satis_muh, module.repo, module.firma_id, self)
        iade_muh_w = attach_hesap_picker(self.txt_iade_muh, module.repo, module.firma_id, self)

        if self._profil == "KLASIK":
            from zirvepardus.ui.zirve_classic_theme import ZIRVE_BLUE_GRID_CSS

            self.cmb_stok_tipi = QtWidgets.QComboBox()
            self.cmb_stok_tipi.addItems([
                "Ticari Mal", "Hammadde", "Yarı Mamul", "Mamul", "Hizmet", "Sabit Kıymet", "Ambalaj", "Diğer"
            ])
            self.cmb_kart_durum = QtWidgets.QComboBox()
            self.cmb_kart_durum.addItems(["Aktif", "Pasif"])
            self.txt_ad_2 = QtWidgets.QLineEdit()
            self.txt_ad_2.setPlaceholderText("Yabancı / İkinci Stok Adı...")
            self.txt_ozel_kod_2 = QtWidgets.QLineEdit()
            self.txt_grup_kodu_2 = QtWidgets.QLineEdit()
            self.txt_marka = QtWidgets.QLineEdit()
            self.txt_model = QtWidgets.QLineEdit()
            self.txt_raf_kodu = QtWidgets.QLineEdit()

            top_g = QtWidgets.QGridLayout()
            top_g.setContentsMargins(2, 2, 2, 2)
            top_g.setHorizontalSpacing(8)
            top_g.setVerticalSpacing(5)
            top_g.addWidget(zirve_field_label("Stok Kodu (F1)", "blue"), 0, 0)
            top_g.addWidget(self.txt_kod, 0, 1)
            top_g.addWidget(zirve_field_label("Stok Tipi"), 0, 2)
            top_g.addWidget(self.cmb_stok_tipi, 0, 3)
            top_g.addWidget(zirve_field_label("Kart Durumu"), 0, 4)
            top_g.addWidget(self.cmb_kart_durum, 0, 5)
            top_g.addWidget(zirve_field_label("Barkod No"), 0, 6)
            top_g.addWidget(w_barkod, 0, 7)

            top_g.addWidget(zirve_field_label("Stok Adı (F1)", "blue"), 1, 0)
            top_g.addWidget(self.txt_ad, 1, 1, 1, 5)
            top_g.addWidget(zirve_field_label("Yabancı / 2. Adı"), 1, 6)
            top_g.addWidget(self.txt_ad_2, 1, 7)

            top_g.addWidget(zirve_metal_btn("Özel Kod 1", min_h=21), 2, 0)
            top_g.addWidget(self.txt_ozel_kod, 2, 1)
            top_g.addWidget(zirve_metal_btn("Özel Kod 2", min_h=21), 2, 2)
            top_g.addWidget(self.txt_ozel_kod_2, 2, 3)
            top_g.addWidget(zirve_metal_btn("Grup Kodu 1", min_h=21), 2, 4)
            top_g.addWidget(self.txt_grup_kodu, 2, 5)
            top_g.addWidget(zirve_metal_btn("Grup Kodu 2", min_h=21), 2, 6)
            top_g.addWidget(self.txt_grup_kodu_2, 2, 7)

            top_g.addWidget(zirve_field_label("Marka"), 3, 0)
            top_g.addWidget(self.txt_marka, 3, 1)
            top_g.addWidget(zirve_field_label("Model"), 3, 2)
            top_g.addWidget(self.txt_model, 3, 3)
            top_g.addWidget(zirve_field_label("Varsayılan Depo", "blue"), 3, 4)
            top_g.addWidget(depo_picker, 3, 5)
            top_g.addWidget(zirve_field_label("Raf / Koridor"), 3, 6)
            top_g.addWidget(self.txt_raf_kodu, 3, 7)
            for c in (1, 3, 5, 7):
                top_g.setColumnStretch(c, 1)
            vbox.addLayout(top_g)
            vbox.addWidget(zirve_hline())

            stok_tabs = QtWidgets.QTabWidget()
            stok_tabs.setUsesScrollButtons(False)
            stok_tabs.tabBar().setExpanding(False)
            self.stok_tabs = stok_tabs

            def _dbl_spin(val: float = 0.0, suf: str = " ₺") -> QtWidgets.QDoubleSpinBox:
                sp = QtWidgets.QDoubleSpinBox()
                sp.setRange(0.0, 99_999_999.0)
                sp.setDecimals(2)
                sp.setValue(val)
                if suf:
                    sp.setSuffix(suf)
                return sp

            # 1) Fiyat ve Vergi Bilgileri (F10)
            tab_fiyat = QtWidgets.QWidget()
            tf_l = QtWidgets.QHBoxLayout(tab_fiyat)
            tf_l.setContentsMargins(8, 8, 8, 8)
            tf_l.setSpacing(10)

            grp_f = QtWidgets.QGroupBox("Fiyat Bilgileri (Alış / Satış)")
            fg = QtWidgets.QFormLayout(grp_f)
            fg.setContentsMargins(10, 14, 10, 8)
            fg.setSpacing(6)
            self.spn_alis_2 = _dbl_spin()
            self.spn_alis_3 = _dbl_spin()
            self.cmb_alis_dvz = QtWidgets.QComboBox()
            self.cmb_alis_dvz.addItems(["TL", "USD", "EUR", "GBP"])
            self.spn_satis_2 = _dbl_spin()
            self.spn_satis_3 = _dbl_spin()
            self.cmb_satis_dvz = QtWidgets.QComboBox()
            self.cmb_satis_dvz.addItems(["TL", "USD", "EUR", "GBP"])
            fg.addRow("1. Alış Fiyatı (Maliyet):", self.spn_alis)
            fg.addRow("2. Alış Fiyatı:", self.spn_alis_2)
            fg.addRow("3. Alış Fiyatı:", self.spn_alis_3)
            fg.addRow("Alış Döviz Cinsi:", self.cmb_alis_dvz)
            fg.addRow("1. Satış Fiyatı (Liste):", self.spn_satis)
            fg.addRow("2. Satış Fiyatı (Bayi):", self.spn_satis_2)
            fg.addRow("3. Satış Fiyatı (Toptan):", self.spn_satis_3)
            fg.addRow("Satış Döviz Cinsi:", self.cmb_satis_dvz)
            tf_l.addWidget(grp_f, 1)

            grp_v = QtWidgets.QGroupBox("Vergi, KDV ve İskonto Bilgileri")
            vg = QtWidgets.QFormLayout(grp_v)
            vg.setContentsMargins(10, 14, 10, 8)
            vg.setSpacing(6)
            self.cmb_kdv_durum = QtWidgets.QComboBox()
            self.cmb_kdv_durum.addItems(["KDV Hariç", "KDV Dahil"])
            self.spn_otv = _dbl_spin(0.0, " %")
            self.spn_oiv = _dbl_spin(0.0, " %")
            self.cmb_tevkifat = QtWidgets.QComboBox()
            self.cmb_tevkifat.addItems(["Yok", "2/10", "3/10", "5/10", "7/10", "9/10", "10/10"])
            self.spn_alis_isk = _dbl_spin(0.0, " %")
            self.spn_satis_isk = _dbl_spin(0.0, " %")
            self.spn_max_isk = _dbl_spin(0.0, " %")
            self.txt_gtip = QtWidgets.QLineEdit()
            self.cmb_ubl_birim = QtWidgets.QComboBox()
            self.cmb_ubl_birim.addItems(["C62 - Adet", "KGM - Kilogram", "LTR - Litre", "MTR - Metre", "MTK - Metrekare", "PA - Paket"])
            vg.addRow("KDV Oranı (%):", self.cmb_kdv)
            vg.addRow("Fiyat KDV Durumu:", self.cmb_kdv_durum)
            vg.addRow("ÖTV Oranı (%):", self.spn_otv)
            vg.addRow("ÖİV Oranı (%):", self.spn_oiv)
            vg.addRow("Tevkifat Oranı:", self.cmb_tevkifat)
            vg.addRow("Alış İskonto (%):", self.spn_alis_isk)
            vg.addRow("Satış İskonto (%):", self.spn_satis_isk)
            vg.addRow("Maks. İskonto Sınırı (%):", self.spn_max_isk)
            vg.addRow("GTİP Kodu:", self.txt_gtip)
            vg.addRow("e-Fatura UBL Birimi:", self.cmb_ubl_birim)
            tf_l.addWidget(grp_v, 1)
            stok_tabs.addTab(tab_fiyat, "Fiyat ve Vergi Bilgileri (F10)")

            # 2) Birimler ve Barkodlar (F10)
            tab_birim = QtWidgets.QWidget()
            tb_l = QtWidgets.QHBoxLayout(tab_birim)
            tb_l.setContentsMargins(8, 8, 8, 8)
            tb_l.setSpacing(10)
            grp_b = QtWidgets.QGroupBox("Birim Tanımları")
            bg = QtWidgets.QFormLayout(grp_b)
            bg.setContentsMargins(10, 14, 10, 8)
            bg.setSpacing(6)
            bg.addRow("1. Birim (Ana Birim):", self.cmb_birim)
            bg.addRow("2. Birim (Ad / Katsayı):", w_b2_row)
            bg.addRow("3. Birim (Ad / Katsayı):", w_b3_row)
            bg.addRow("Varsayılan Alış / Satış:", w_bs_row)
            tb_l.addWidget(grp_b, 1)

            grp_ek = QtWidgets.QGroupBox("Ölçüler ve Ek Barkodlar")
            ek_l = QtWidgets.QVBoxLayout(grp_ek)
            ek_l.setContentsMargins(10, 14, 10, 8)
            ek_f = QtWidgets.QFormLayout()
            self.spn_agirlik = _dbl_spin(0.0, " kg")
            self.spn_hacim = _dbl_spin(0.0, " m³")
            self.txt_olcu = QtWidgets.QLineEdit()
            self.txt_olcu.setPlaceholderText("En x Boy x Yükseklik...")
            ek_f.addRow("Birim Ağırlık:", self.spn_agirlik)
            ek_f.addRow("Hacim / Desi:", self.spn_hacim)
            ek_f.addRow("Ölçü / Ebat:", self.txt_olcu)
            ek_l.addLayout(ek_f)
            self.tbl_ek_barkod = QtWidgets.QTableWidget(2, 3)
            self.tbl_ek_barkod.setHorizontalHeaderLabels(["Barkod No", "Birim", "Açıklama"])
            self.tbl_ek_barkod.setStyleSheet(ZIRVE_BLUE_GRID_CSS)
            self.tbl_ek_barkod.verticalHeader().setVisible(False)
            self.tbl_ek_barkod.horizontalHeader().setStretchLastSection(True)
            ek_l.addWidget(self.tbl_ek_barkod, 1)
            tb_l.addWidget(grp_ek, 1)
            stok_tabs.addTab(tab_birim, "Birimler ve Barkodlar (F10)")

            # 3) Stok Seviye ve Depo (F10)
            tab_sev = QtWidgets.QWidget()
            ts_l = QtWidgets.QHBoxLayout(tab_sev)
            ts_l.setContentsMargins(8, 8, 8, 8)
            ts_l.setSpacing(10)
            grp_sev1 = QtWidgets.QGroupBox("Asgari / Azami Stok Seviyeleri")
            sg1 = QtWidgets.QFormLayout(grp_sev1)
            sg1.setContentsMargins(10, 14, 10, 8)
            sg1.setSpacing(6)
            self.spn_azami = _dbl_spin(1000.0, "")
            self.spn_siparis_sev = _dbl_spin(10.0, "")
            self.spn_tedarik_gun = QtWidgets.QSpinBox()
            self.spn_tedarik_gun.setRange(0, 365)
            self.spn_tedarik_gun.setValue(3)
            sg1.addRow("Kritik (Asgari) Seviye:", self.spn_kritik)
            sg1.addRow("Azami Stok Seviyesi:", self.spn_azami)
            sg1.addRow("Yeniden Sipariş Seviyesi:", self.spn_siparis_sev)
            sg1.addRow("Tedarik Süresi (Gün):", self.spn_tedarik_gun)
            ts_l.addWidget(grp_sev1, 1)

            grp_sev2 = QtWidgets.QGroupBox("Takip ve Depo Kuralları")
            sg2 = QtWidgets.QFormLayout(grp_sev2)
            sg2.setContentsMargins(10, 14, 10, 8)
            sg2.setSpacing(6)
            self.cmb_negatif = QtWidgets.QComboBox()
            self.cmb_negatif.addItems(["Uyarı Ver", "İzin Verme", "Serbest"])
            self.spn_garanti = QtWidgets.QSpinBox()
            self.spn_garanti.setRange(0, 120)
            self.spn_garanti.setValue(24)
            self.chk_skt = QtWidgets.QCheckBox("Son Kullanma Tarihi (SKT) Takibi Yapılsın")
            self.txt_uretici_kod = QtWidgets.QLineEdit()
            sg2.addRow("Seri No / Lot Takibi:", self.cmb_seri_no_kullan)
            sg2.addRow("Eksi Stok Kontrolü:", self.cmb_negatif)
            sg2.addRow("Garanti Süresi (Ay):", self.spn_garanti)
            sg2.addRow("Üretici Parça Kodu:", self.txt_uretici_kod)
            sg2.addRow("", self.chk_skt)
            ts_l.addWidget(grp_sev2, 1)
            stok_tabs.addTab(tab_sev, "Stok Seviye ve Depo (F10)")

            # 4) Muhasebe Kodları (F10)
            tab_muh = QtWidgets.QWidget()
            tm_g = QtWidgets.QGridLayout(tab_muh)
            tm_g.setContentsMargins(10, 12, 10, 10)
            tm_g.setHorizontalSpacing(12)
            tm_g.setVerticalSpacing(6)
            self.txt_alis_iade_muh = QtWidgets.QLineEdit("153.02")
            self.txt_alis_isk_muh = QtWidgets.QLineEdit("153.03")
            self.txt_satis_isk_muh = QtWidgets.QLineEdit("611.01")
            self.txt_ind_kdv_muh = QtWidgets.QLineEdit("191.01")
            self.txt_hes_kdv_muh = QtWidgets.QLineEdit("391.01")
            self.txt_smm_muh = QtWidgets.QLineEdit("621.01")
            self.txt_otv_muh = QtWidgets.QLineEdit()
            self.txt_tev_muh = QtWidgets.QLineEdit()
            self.txt_masraf_merkezi = QtWidgets.QLineEdit()

            muh_pairs = [
                ("Alış Muhasebe Kodu (F1):", alis_muh_w, "Satış Muhasebe Kodu (F1):", satis_muh_w),
                ("Alış İade Muh. Kodu:", self.txt_alis_iade_muh, "Satış İade Muh. Kodu (F1):", iade_muh_w),
                ("Alış İskonto Muh. Kodu:", self.txt_alis_isk_muh, "Satış İskonto Muh. Kodu:", self.txt_satis_isk_muh),
                ("İndirilecek KDV Muh. Kodu:", self.txt_ind_kdv_muh, "Hesaplanan KDV Muh. Kodu:", self.txt_hes_kdv_muh),
                ("Satılan Malın Maliyeti (621):", self.txt_smm_muh, "ÖTV Muhasebe Kodu:", self.txt_otv_muh),
                ("Tevkifat Muhasebe Kodu:", self.txt_tev_muh, "Masraf Merkezi Kodu:", self.txt_masraf_merkezi),
            ]
            for r_i, (l1, w1, l2, w2) in enumerate(muh_pairs):
                tm_g.addWidget(QtWidgets.QLabel(l1), r_i, 0)
                tm_g.addWidget(w1, r_i, 1)
                tm_g.addWidget(QtWidgets.QLabel(l2), r_i, 2)
                tm_g.addWidget(w2, r_i, 3)
            tm_g.setRowStretch(len(muh_pairs), 1)
            stok_tabs.addTab(tab_muh, "Muhasebe Kodları (F10)")

            # 5) Özellikler ve e-Ticaret (F10)
            tab_oz = QtWidgets.QWidget()
            oz_f = QtWidgets.QFormLayout(tab_oz)
            oz_f.setContentsMargins(12, 12, 12, 12)
            oz_f.setSpacing(8)
            self.txt_renk = QtWidgets.QLineEdit()
            self.txt_beden = QtWidgets.QLineEdit()
            self.txt_mensei = QtWidgets.QLineEdit("TÜRKİYE")
            self.txt_uretici_firma = QtWidgets.QLineEdit()
            self.chk_web_yayin = QtWidgets.QCheckBox("B2B / e-Ticaret Portalında Yayınlansın")
            self.txt_web_aciklama = QtWidgets.QPlainTextEdit()
            oz_f.addRow("Renk:", self.txt_renk)
            oz_f.addRow("Beden / Varyant:", self.txt_beden)
            oz_f.addRow("Menşei Ülke:", self.txt_mensei)
            oz_f.addRow("Üretici / İthalatçı Firma:", self.txt_uretici_firma)
            oz_f.addRow("", self.chk_web_yayin)
            oz_f.addRow("Web / Katalog Açıklaması:", self.txt_web_aciklama)
            stok_tabs.addTab(tab_oz, "Özellikler ve e-Ticaret (F10)")

            # 6) Notlar / Ek Bilgiler (F10)
            tab_s3 = QtWidgets.QWidget()
            snl = QtWidgets.QVBoxLayout(tab_s3)
            snl.setContentsMargins(10, 10, 10, 10)
            snl.setSpacing(6)
            oa_g = QtWidgets.QGridLayout()
            self.txt_ozel_alan_1 = QtWidgets.QLineEdit()
            self.txt_ozel_alan_2 = QtWidgets.QLineEdit()
            self.txt_ozel_alan_3 = QtWidgets.QLineEdit()
            self.txt_ozel_alan_4 = QtWidgets.QLineEdit()
            oa_g.addWidget(QtWidgets.QLabel("Özel Alan 1:"), 0, 0)
            oa_g.addWidget(self.txt_ozel_alan_1, 0, 1)
            oa_g.addWidget(QtWidgets.QLabel("Özel Alan 2:"), 0, 2)
            oa_g.addWidget(self.txt_ozel_alan_2, 0, 3)
            oa_g.addWidget(QtWidgets.QLabel("Özel Alan 3:"), 1, 0)
            oa_g.addWidget(self.txt_ozel_alan_3, 1, 1)
            oa_g.addWidget(QtWidgets.QLabel("Özel Alan 4:"), 1, 2)
            oa_g.addWidget(self.txt_ozel_alan_4, 1, 3)
            snl.addLayout(oa_g)
            snl.addWidget(QtWidgets.QLabel("Stok Kartı Notları:"))
            snl.addWidget(self.txt_notlar, 1)
            stok_tabs.addTab(tab_s3, "Notlar / Ek Bilgiler (F10)")
        else:
            stok_tabs = QtWidgets.QTabWidget()
            stok_tabs.setUsesScrollButtons(False)
            stok_tabs.tabBar().setExpanding(False)
            self.stok_tabs = stok_tabs
            tab_s1 = QtWidgets.QWidget()
            fl1 = QtWidgets.QFormLayout(tab_s1)
            fl1.setContentsMargins(10, 10, 10, 10)
            fl1.setSpacing(8)
            fl1.addRow("Stok Kodu (*):", self.txt_kod)
            fl1.addRow("Stok Adı (*):", self.txt_ad)
            fl1.addRow("Barkod No:", w_barkod)
            fl1.addRow("1. Birim / KDV:", module._pair(self.cmb_birim, self.cmb_kdv))
            fl1.addRow("Birim Alış (Maliyet):", self.spn_alis)
            fl1.addRow("Birim Satış (Fiyat):", self.spn_satis)
            fl1.addRow("Kritik Seviye / Depo:", module._pair(self.spn_kritik, depo_picker))
            stok_tabs.addTab(tab_s1, "📦 Stok Kartı & Fiyat")

            tab_s2 = QtWidgets.QWidget()
            fl2 = QtWidgets.QFormLayout(tab_s2)
            fl2.setContentsMargins(10, 10, 10, 10)
            fl2.setSpacing(8)
            fl2.addRow("Seri No Kullan:", self.cmb_seri_no_kullan)
            fl2.addRow("2. Birim (Ad/Kat/*):", w_b2_row)
            fl2.addRow("3. Birim (Ad/Kat/*):", w_b3_row)
            fl2.addRow("Alış / Satış Birimi:", w_bs_row)
            fl2.addRow("Alış / Satış Muh. Kodu (F1):", module._pair(alis_muh_w, satis_muh_w))
            fl2.addRow("Satış İade Muh. Kodu (F1):", iade_muh_w)
            stok_tabs.addTab(tab_s2, "⚖️ Çoklu Birim & Muhasebe")

        vbox.addWidget(stok_tabs, 1)

        if self._profil == "KLASIK":
            vbox.addWidget(self.lbl_kar_marji)
            bot_h = QtWidgets.QHBoxLayout()
            bot_h.setSpacing(10)
            self.btn_save = zirve_metal_btn("Kaydet (F2)", text_color="#111111", min_h=27, primary_blue=True)
            self.btn_save_new = zirve_metal_btn("Kaydet / Yeni Kart (F6)", text_color="#111111", min_h=27)
            self.btn_copy_card = zirve_metal_btn("Kart Kopyala (F5)", text_color="#111111", min_h=27)
            btn_close = zirve_metal_btn("Kapat (Esc)", text_color="#8B0000", min_h=27)
            self.btn_save.clicked.connect(self._on_save)
            self.btn_save_new.clicked.connect(self._on_save_new)
            self.btn_copy_card.clicked.connect(self._on_copy_card)
            btn_close.clicked.connect(self.reject)
            bot_h.addWidget(self.btn_save, 1)
            bot_h.addWidget(self.btn_save_new, 1)
            bot_h.addWidget(self.btn_copy_card, 1)
            bot_h.addWidget(btn_close, 1)

            nav_box = QtWidgets.QGroupBox("Kayıt Gezgini")
            nav_box.setStyleSheet("QGroupBox { color: #111111; font-weight: normal; margin-top: 6px; padding-top: 8px; }")
            nh = QtWidgets.QHBoxLayout(nav_box)
            nh.setContentsMargins(8, 4, 8, 4)
            nh.setSpacing(5)
            for sym, act in [("⏮", "FIRST"), ("◀", "PREV"), ("▶", "NEXT"), ("⏭", "LAST")]:
                nb = zirve_metal_btn(sym, text_color="#1D4ED8", min_h=24)
                nb.setFixedWidth(28)
                nb.clicked.connect(lambda _c=False, a=act: self._navigate_stok(a))
                nh.addWidget(nb)
            bot_h.addWidget(nav_box)
            vbox.addLayout(bot_h)
            QtWidgets.QShortcut(QtGui.QKeySequence("F2"), self, self._on_save)
            QtWidgets.QShortcut(QtGui.QKeySequence("F5"), self, self._on_copy_card)
            QtWidgets.QShortcut(QtGui.QKeySequence("F6"), self, self._on_save_new)
        else:
            btn_bar = QtWidgets.QHBoxLayout()
            btn_bar.setSpacing(6)
            save_label = "💾 Sakla [Alt+S]" if getattr(self, "_profil", "KLASIK") == "MIKRO" else "💾 Kaydet [F2]"
            self.btn_save = QtWidgets.QPushButton(save_label)
            self.btn_save.setObjectName("PrimaryBtn")
            self.btn_save.clicked.connect(self._on_save)
            btn_close = QtWidgets.QPushButton("Kapat [Esc]")
            btn_close.clicked.connect(self.reject)
            btn_bar.addStretch(1)
            btn_bar.addWidget(self.btn_save)
            btn_bar.addWidget(btn_close)
            vbox.addLayout(btn_bar)

    def _on_save(self) -> None:
        if self.module.save_stok():
            self.accept()

    def _on_save_new(self) -> None:
        if self.module.save_stok():
            self.module.prepare_new_stok()
            self.set_mode("NEW")

    def _on_copy_card(self) -> None:
        mevcut = self.txt_kod.text().strip()
        self.module.secili_stok_id = None
        if mevcut:
            self.txt_kod.setText(f"{mevcut}_KOPYA")
        self.set_mode("NEW")

    def _navigate_stok(self, action: str) -> None:
        tbl = self.module.tbl_stok
        cnt = tbl.rowCount()
        if cnt <= 0:
            return
        cur = max(0, tbl.currentRow())
        target = 0 if action == "FIRST" else (max(0, cur - 1) if action == "PREV" else (min(cnt - 1, cur + 1) if action == "NEXT" else cnt - 1))
        tbl.selectRow(target)
        self.module.on_stok_selected()

    def set_mode(self, mode: str) -> None:
        self._mode = mode
        is_inspect = mode == "INSPECT"
        for w in self.findChildren(QtWidgets.QLineEdit):
            w.setReadOnly(is_inspect)
        for sp in self.findChildren(QtWidgets.QAbstractSpinBox):
            sp.setReadOnly(is_inspect)
        for cb in self.findChildren(QtWidgets.QComboBox):
            cb.setEnabled(not is_inspect)
        self.btn_barkod_gen.setEnabled(not is_inspect)
        self.btn_save.setVisible(not is_inspect)
        if getattr(self, "btn_save_new", None) is not None:
            self.btn_save_new.setVisible(not is_inspect)
        self.btn_switch_edit.setVisible(is_inspect)
        if self._profil == "KLASIK":
            self.mode_banner.setVisible(is_inspect)

        if mode == "NEW":
            if self._profil == "LOGO_TIGER":
                self.setWindowTitle("MALZEME KARTI (Ticari Mal) — Yeni")
            elif self._profil == "MIKRO":
                self.setWindowTitle("011100 - Stok Tanıtım Kartı (Yeni)")
            else:
                self.setWindowTitle("Yeni Stok Kartı Tanımlama")
            self.mode_banner.setStyleSheet("QFrame { background: #ECFDF5; border: 1px solid #10B981; border-radius: 3px; }")
            self.lbl_mode.setText("➕ YENİ STOK KARTI TANIMLAMA")
            self.lbl_mode.setStyleSheet("font-weight: bold; color: #065F46; border: none;")
        elif is_inspect:
            if self._profil == "LOGO_TIGER":
                self.setWindowTitle(f"MALZEME KARTI İncele — {self.txt_kod.text()}")
            elif self._profil == "MIKRO":
                self.setWindowTitle(f"011100 - Stok Kartı İnceleme — {self.txt_kod.text()}")
            else:
                self.setWindowTitle(f"Stok Kartı İnceleme — {self.txt_kod.text()}")
            self.mode_banner.setStyleSheet("QFrame { background: #E0F2FE; border: 1px solid #0284C7; border-radius: 3px; }")
            self.lbl_mode.setText(f"👁 İNCELEME MODU (Salt Okunur) — {self.txt_kod.text()} | {self.txt_ad.text()}")
            self.lbl_mode.setStyleSheet("font-weight: bold; color: #0369A1; border: none;")
        else:
            if self._profil == "LOGO_TIGER":
                self.setWindowTitle(f"MALZEME KARTI Değiştir — {self.txt_kod.text()}")
            elif self._profil == "MIKRO":
                self.setWindowTitle(f"011100 - Stok Kartı Değişiklik — {self.txt_kod.text()}")
            else:
                self.setWindowTitle(f"Stok Kartı Değiştirme — {self.txt_kod.text()}")
            self.mode_banner.setStyleSheet("QFrame { background: #FEF3C7; border: 1px solid #D97706; border-radius: 3px; }")
            self.lbl_mode.setText(f"✏️ DEĞİŞTİRME MODU — {self.txt_kod.text()} | {self.txt_ad.text()}")
            self.lbl_mode.setStyleSheet("font-weight: bold; color: #92400E; border: none;")


class StokModuleWidget(QtWidgets.QWidget):
    """Zirve Finansman standartlarında Stok Kartları, Kritik Stok Kontrolü, Depo Fişleri ve Envanter Modülü."""

    veri_degisti = QtCore.pyqtSignal()

    def __init__(
        self, repo: Repository, firma_id: int, close_cb, parent: QtWidgets.QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.close_cb = close_cb
        self.secili_stok_id: int | None = None
        self.aktif_filtre: str = "TUMU"
        self._updating_form: bool = False

        vbox = QtWidgets.QVBoxLayout(self)
        vbox.setContentsMargins(6, 6, 6, 4)
        vbox.setSpacing(6)

        # 1. 4 Mini Finansal KPI Gösterge Kartı
        kpi_row = QtWidgets.QHBoxLayout()
        kpi_row.setSpacing(8)

        self.kpi_kart_sayisi = ZirveFinansMiniKpi("TOPLAM STOK KARTI", "📦", "#F8FAFC", "#CBD5E1", "#1E293B")
        self.kpi_envanter = ZirveFinansMiniKpi("TOPLAM ENVANTER TUTARI", "💰", "#EFF6FF", "#BFDBFE", "#1E40AF")
        self.kpi_kritik = ZirveFinansMiniKpi("KRİTİK SEVİYEDEKİ STOKLAR", "⚠️", "#FEF2F2", "#FECACA", "#DC2626")
        self.kpi_hareket = ZirveFinansMiniKpi("DÖNEM STOK HAREKETLERİ", "📊", "#FFFBEB", "#FDE68A", "#B45309")

        self.lbl_kpi_kartlar = self.kpi_kart_sayisi.lbl_val
        self.lbl_kpi_envanter = self.kpi_envanter.lbl_val
        self.lbl_kpi_kritik = self.kpi_kritik.lbl_val
        self.lbl_kpi_hareket = self.kpi_hareket.lbl_val

        kpi_row.addWidget(self.kpi_kart_sayisi)
        kpi_row.addWidget(self.kpi_envanter)
        kpi_row.addWidget(self.kpi_kritik)
        kpi_row.addWidget(self.kpi_hareket)
        vbox.addLayout(kpi_row)

        # 2. Üç Sekmeli Modern Modül Yapısı
        self.tabs = QtWidgets.QTabWidget()
        self.tabs.setObjectName("StokTabs")
        vbox.addWidget(self.tabs, 1)

        self._build_stok_kartlari_tab()
        self._build_stok_ekstre_tab()
        self._build_kar_analizi_tab()
        self._build_depo_transfer_tab()
        self._build_sayim_fisleri_tab()
        from zirvepardus.ui.raporlar import attach_raporlar_tab
        self.raporlar_tab = attach_raporlar_tab(self.tabs, self.repo, self.firma_id, "stok")

        from zirvepardus.ui.erp_adapter import get_active_erp_profile
        if get_active_erp_profile(parent) == "KLASIK":
            from zirvepardus.ui.zirve_classic_theme import apply_zirve_classic_to_widget, zirve_metal_btn

            # Modern KPI kartlarını gizle (referansları koruyarak)
            for kpi_w in (self.kpi_kart_sayisi, self.kpi_envanter, self.kpi_kritik, self.kpi_hareket):
                kpi_w.setVisible(False)

            # Sekme başlıklarındaki emojileri temizle
            for t_idx, t_ad in enumerate([
                "1. Stok Kartları ve Envanter Listesi",
                "2. Stok Hareket Ekstresi ve Depo Fişleri",
                "3. Maliyet ve Kâr Analizi",
                "4. Depolar Arası Transfer Fişleri",
                "5. Stok (Depo) Sayım Fişleri",
                "Raporlar",
            ]):
                if t_idx < self.tabs.count():
                    self.tabs.setTabText(t_idx, t_ad)

            z_top = QtWidgets.QHBoxLayout()
            z_top.setSpacing(6)
            self.zb_yeni = zirve_metal_btn("Yeni Stok Kartı (F3)", min_h=24, primary_blue=True)
            self.zb_duz = zirve_metal_btn("Kart İncele - Düzelt (F4)", min_h=24)
            self.zb_kopya = zirve_metal_btn("Kart Kopyala (F6)", min_h=24)
            self.zb_depo = zirve_metal_btn("Depo Durumu (F7)", min_h=24)
            self.zb_seri = zirve_metal_btn("Seri No Takibi", min_h=24)
            self.zb_rapor = zirve_metal_btn("Raporlar (F5)", text_color="#8B0000", min_h=24)
            self.zb_yazdir = zirve_metal_btn("Yazdır (F8)", min_h=24)
            self.zb_sil = zirve_metal_btn("Kart Sil (Ctrl+Del)", min_h=24)
            self.zb_kap = zirve_metal_btn("Kapat (Esc)", text_color="#8B0000", min_h=24)
            self.zb_yeni.clicked.connect(self.open_new_stok_dialog)
            self.zb_duz.clicked.connect(self.open_edit_stok_dialog)
            self.zb_kopya.clicked.connect(self.copy_selected_stok)
            self.zb_depo.clicked.connect(self.show_depo_durumu_dialog)
            self.zb_seri.clicked.connect(self.show_seri_no_takip_dialog)
            self.zb_rapor.clicked.connect(lambda: self.tabs.setCurrentIndex(self.tabs.count() - 1))
            self.zb_yazdir.clicked.connect(self.handle_f8)
            self.zb_sil.clicked.connect(self.delete_current_stok)
            self.zb_kap.clicked.connect(self.close_cb)
            for zb in (
                self.zb_yeni,
                self.zb_duz,
                self.zb_kopya,
                self.zb_depo,
                self.zb_seri,
                self.zb_rapor,
                self.zb_yazdir,
                self.zb_sil,
                self.zb_kap,
            ):
                z_top.addWidget(zb, 1)
            vbox.insertLayout(0, z_top)

            z_bot = QtWidgets.QHBoxLayout()
            z_bot.setSpacing(10)
            self.zb_ekstre_yaz = zirve_metal_btn("Ekstre Yazdır (Alt+Y)", text_color="#8B0000", min_h=23)
            self.zb_env_yaz = zirve_metal_btn("Envanter Yazdır (F12)", text_color="#8B0000", min_h=23)
            self.zb_bot_rapor = zirve_metal_btn("Raporlar (F5)", text_color="#8B0000", min_h=23)
            self.zb_ekstre_yaz.clicked.connect(self.handle_f8)
            self.zb_env_yaz.clicked.connect(self.print_envanter)
            self.zb_bot_rapor.clicked.connect(lambda: self.tabs.setCurrentIndex(self.tabs.count() - 1))
            for zb in (self.zb_ekstre_yaz, self.zb_env_yaz, self.zb_bot_rapor):
                z_bot.addWidget(zb, 1)
            vbox.addLayout(z_bot)

            apply_zirve_classic_to_widget(self, primary_table=self.tbl_stok)

        self.tabs.currentChanged.connect(self._on_tab_changed)

        vbox.addWidget(
            FunctionKeyBar(
                self,
                [
                    ("F2", "Stok Kaydet", self.save_stok),
                    ("F3", "Yeni Stok", self.new_stok_form),
                    ("F4", "Stok Ekstresi", lambda: self.tabs.setCurrentIndex(1)),
                    ("F5", "Yenile", self.refresh_all),
                    ("F8", "Resmi Rapor (PDF)", self.handle_f8),
                    ("Delete", "Stok Sil", self.delete_current_stok),
                    ("Esc", "Modülü Kapat", self.close_cb),
                ],
            )
        )

        from zirvepardus.ui.erp_adapter import attach_erp_strip
        attach_erp_strip(
            self,
            vbox,
            "stok",
            on_new=self.open_new_stok_dialog,
            on_save=self.save_stok,
            on_guide=lambda: self.tabs.setCurrentIndex(1),
            f9_actions=[
                ("Malzeme Hareketleri (Ekstre)", lambda: self.tabs.setCurrentIndex(1)),
                ("Depo Durumu (Tüm Depolar) [F7]", self.show_depo_durumu_dialog),
                ("Seri No / Lot / Parti Takibi", self.show_seri_no_takip_dialog),
                ("Depo Transfer Fişi", lambda: self.tabs.setCurrentIndex(3)),
                ("Sayım Fazlası / Eksiği Fişi", lambda: self.tabs.setCurrentIndex(4)),
                ("Birim Değiştir / Çevrim Katsayıları", self.show_birim_degisikligi_dialog),
                ("Envanter Raporu Yazdır (PDF)", self.print_envanter),
            ],
        )

        self.refresh_all()
        if self.tbl_stok.rowCount() > 0:
            self.tbl_stok.selectRow(0)

    # ------------------------------------------------------------------
    # SEKME 1: STOK KARTLARI VE ENVANTER LİSTESİ
    # ------------------------------------------------------------------
    def _build_stok_kartlari_tab(self) -> None:
        page = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(page)
        layout.setContentsMargins(4, 4, 4, 4)

        # Üst Arama ve Filtreleme Şeridi (Zirve Finansman 2 Katmanlı Araç Çubuğu)
        top_bar_frame = QtWidgets.QFrame()
        top_bar_frame.setStyleSheet(
            "QFrame { background-color: #EDF2F8; border: 1px solid #C2CEDB; border-radius: 3px; }"
        )
        top_bar_v = QtWidgets.QVBoxLayout(top_bar_frame)
        top_bar_v.setContentsMargins(8, 6, 8, 6)
        top_bar_v.setSpacing(6)

        row_filter = QtWidgets.QHBoxLayout()
        row_filter.setSpacing(6)
        lbl_ara = QtWidgets.QLabel("🔍 [F3] Hızlı Arama:")
        lbl_ara.setStyleSheet("border: none; background: transparent; font-weight: bold; color: #16324F;")
        row_filter.addWidget(lbl_ara)
        self.txt_ara = QtWidgets.QLineEdit()
        self.txt_ara.setPlaceholderText("Stok kodu, ürün adı veya barkod ile filtrele...")
        self.txt_ara.setMinimumWidth(220)
        self.txt_ara.textChanged.connect(self.refresh_stoklar)
        row_filter.addWidget(self.txt_ara, 1)

        # Hızlı Filtre Butonları
        filter_group = QtWidgets.QHBoxLayout()
        filter_group.setSpacing(4)
        self.btn_f_tum = QtWidgets.QPushButton("★ Tümü")
        self.btn_f_kritik = QtWidgets.QPushButton("⚠️ Kritik")
        self.btn_f_mevcut = QtWidgets.QPushButton("📦 Stokta (>0)")
        self.btn_f_biten = QtWidgets.QPushButton("⭕ Biten (=0)")

        for b, code in [
            (self.btn_f_tum, "TUMU"),
            (self.btn_f_kritik, "KRITIK"),
            (self.btn_f_mevcut, "MEVCUT"),
            (self.btn_f_biten, "BITEN"),
        ]:
            b.setObjectName("FilterBtn")
            b.setCheckable(True)
            b.clicked.connect(lambda checked, c=code: self._set_filter(c))
            filter_group.addWidget(b)

        self.btn_f_tum.setChecked(True)
        row_filter.addLayout(filter_group)

        lbl_depo = QtWidgets.QLabel("Depo:")
        lbl_depo.setStyleSheet("border: none; background: transparent; font-weight: bold; color: #16324F;")
        row_filter.addWidget(lbl_depo)
        self.cmb_flt_depo = QtWidgets.QComboBox()
        self.cmb_flt_depo.setMinimumWidth(140)
        self.cmb_flt_depo.addItem("Tüm Depolar", "TUMU")
        self._populate_depo_filter_combos()
        self.cmb_flt_depo.currentIndexChanged.connect(self.refresh_stoklar)
        row_filter.addWidget(self.cmb_flt_depo)
        top_bar_v.addLayout(row_filter)

        # Alt İşlem Şeridi
        row_actions = QtWidgets.QHBoxLayout()
        row_actions.setSpacing(6)

        btn_yeni_stok = QtWidgets.QPushButton("➕ Yeni Stok [F3]")
        btn_yeni_stok.setObjectName("PrimaryBtn")
        btn_yeni_stok.setToolTip("Yeni stok kartı tanımlama penceresini aç")
        btn_yeni_stok.clicked.connect(self.open_new_stok_dialog)
        row_actions.addWidget(btn_yeni_stok)

        btn_incele_stok = QtWidgets.QPushButton("👁 İncele [F4]")
        btn_incele_stok.setToolTip("Seçili stok kartını salt-okunur inceleme penceresinde aç")
        btn_incele_stok.clicked.connect(self.open_inspect_stok_dialog)
        row_actions.addWidget(btn_incele_stok)

        btn_degistir_stok = QtWidgets.QPushButton("✏️ Değiştir")
        btn_degistir_stok.setToolTip("Seçili stok kartını düzenleme penceresinde aç")
        btn_degistir_stok.clicked.connect(self.open_edit_stok_dialog)
        row_actions.addWidget(btn_degistir_stok)

        btn_sil_stok = QtWidgets.QPushButton("🗑 Sil [Del]")
        btn_sil_stok.setObjectName("DangerBtn")
        btn_sil_stok.setToolTip("Seçili stok kartını sil")
        btn_sil_stok.clicked.connect(self.delete_current_stok)
        row_actions.addWidget(btn_sil_stok)

        self.btn_depo_durum = QtWidgets.QPushButton("🏬 Depo Durumu [F7]")
        self.btn_depo_durum.setToolTip("Seçili stoğun tüm depolardaki dağılım ve mevcudunu göster")
        self.btn_depo_durum.clicked.connect(self.show_depo_durumu_dialog)
        row_actions.addWidget(self.btn_depo_durum)

        self.btn_seri_no_takip = QtWidgets.QPushButton("🔢 Seri No - Lot - Detay Takip")
        self.btn_seri_no_takip.setStyleSheet("font-weight:bold; color:#1D4ED8; background:#EFF6FF; border:1px solid #BFDBFE;")
        self.btn_seri_no_takip.setToolTip("Seri numarası hareketleri, durum değiştirme (Arıza/Servis/Defolu vb.) ve raporlar")
        self.btn_seri_no_takip.clicked.connect(self.show_seri_no_takip_dialog)
        row_actions.addWidget(self.btn_seri_no_takip)

        self.btn_birim_degistir = QtWidgets.QPushButton("🔄 Birim Değiştir / Çevrim")
        self.btn_birim_degistir.setStyleSheet("font-weight:bold; color:#047857; background:#ECFDF5; border:1px solid #A7F3D0;")
        self.btn_birim_degistir.setToolTip("Seçili stoğun birimini değiştir veya 2./3. birim katsayılarını tanımla")
        self.btn_birim_degistir.clicked.connect(self.show_birim_degisikligi_dialog)
        row_actions.addWidget(self.btn_birim_degistir)

        row_actions.addStretch()

        btn_csv = QtWidgets.QPushButton("📥 CSV Aktar")
        btn_csv.clicked.connect(lambda: export_table_to_csv(self, self.tbl_stok, "stok_envanter_listesi.csv"))
        row_actions.addWidget(btn_csv)

        btn_pdf = QtWidgets.QPushButton("🖨️ [F8] Envanter Raporu (PDF)")
        btn_pdf.setObjectName("PrimaryBtn")
        btn_pdf.clicked.connect(self.print_envanter)
        row_actions.addWidget(btn_pdf)
        top_bar_v.addLayout(row_actions)

        layout.addWidget(top_bar_frame)

        # Tam Genişlik Stok Tablosu
        self.tbl_stok = QtWidgets.QTableWidget(0, 10)
        self.tbl_stok.setHorizontalHeaderLabels(
            [
                "Stok Kodu",
                "Stok / Ürün Adı",
                "Barkod",
                "Birim",
                "KDV %",
                "Alış Fiyatı (TL)",
                "Satış Fiyatı (TL)",
                "Mevcut Miktar",
                "Envanter Tutarı (TL)",
                "Durum",
            ]
        )
        self.tbl_stok.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_stok.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_stok.setAlternatingRowColors(True)
        self.tbl_stok.verticalHeader().setVisible(False)
        self.tbl_stok.horizontalHeader().setSectionResizeMode(QtWidgets.QHeaderView.Interactive)
        self.tbl_stok.setColumnWidth(0, 95)
        self.tbl_stok.setColumnWidth(1, 220)
        self.tbl_stok.setColumnWidth(2, 110)
        self.tbl_stok.setColumnWidth(3, 65)
        self.tbl_stok.setColumnWidth(4, 58)
        self.tbl_stok.setColumnWidth(5, 110)
        self.tbl_stok.setColumnWidth(6, 120)
        self.tbl_stok.setColumnWidth(7, 100)
        self.tbl_stok.setColumnWidth(8, 138)
        self.tbl_stok.setColumnWidth(9, 105)
        self.tbl_stok.itemSelectionChanged.connect(self._on_stok_selected)
        self.tbl_stok.doubleClicked.connect(self.open_inspect_stok_dialog)
        self.tbl_stok.setContextMenuPolicy(QtCore.Qt.ContextMenuPolicy.CustomContextMenu)
        self.tbl_stok.customContextMenuRequested.connect(self._on_stok_context_menu)
        layout.addWidget(self.tbl_stok, 1)

        self.lbl_stok_tablo_ozet = QtWidgets.QLabel("Yükleniyor...")
        self.lbl_stok_tablo_ozet.setStyleSheet(
            "background:#F8FAFC; border:1px solid #CBD5E1; border-radius:4px; padding:6px 10px; font-weight:bold; color:#1E293B;"
        )
        layout.addWidget(self.lbl_stok_tablo_ozet)

        # Ayrı açılır Stok Kartı Tanıtım / İnceleme / Düzenleme Dialogu
        self._stok_dlg = StokKartDialog(self)
        self.txt_kod = self._stok_dlg.txt_kod
        self.txt_ad = self._stok_dlg.txt_ad
        self.txt_barkod = self._stok_dlg.txt_barkod
        self.cmb_birim = self._stok_dlg.cmb_birim
        self.cmb_kdv = self._stok_dlg.cmb_kdv
        self.spn_alis = self._stok_dlg.spn_alis
        self.spn_satis = self._stok_dlg.spn_satis
        self.spn_kritik = self._stok_dlg.spn_kritik
        self.cmb_depo_secim = self._stok_dlg.cmb_depo_secim
        self.txt_depo = self._stok_dlg.txt_depo
        self.txt_alis_muh = self._stok_dlg.txt_alis_muh
        self.txt_satis_muh = self._stok_dlg.txt_satis_muh
        self.cmb_seri_no_kullan = self._stok_dlg.cmb_seri_no_kullan
        self.txt_birim_2 = self._stok_dlg.txt_birim_2
        self.spn_birim_2_kat = self._stok_dlg.spn_birim_2_kat
        self.cmb_birim_2_op = self._stok_dlg.cmb_birim_2_op
        self.txt_birim_3 = self._stok_dlg.txt_birim_3
        self.spn_birim_3_kat = self._stok_dlg.spn_birim_3_kat
        self.cmb_birim_3_op = self._stok_dlg.cmb_birim_3_op
        self.cmb_alis_birim_no = self._stok_dlg.cmb_alis_birim_no
        self.cmb_satis_birim_no = self._stok_dlg.cmb_satis_birim_no

        self.tabs.addTab(page, "1. 📦 Stok Kartları ve Envanter Listesi")

    def _set_filter(self, code: str) -> None:
        self.aktif_filtre = code
        self.btn_f_tum.setChecked(code == "TUMU")
        self.btn_f_kritik.setChecked(code == "KRITIK")
        self.btn_f_mevcut.setChecked(code == "MEVCUT")
        self.btn_f_biten.setChecked(code == "BITEN")
        self.refresh_stoklar()

    # ------------------------------------------------------------------
    # SEKME 2: STOK HAREKET EKSTRESİ VE DEPO FİŞLERİ
    # ------------------------------------------------------------------
    def _build_stok_ekstre_tab(self) -> None:
        page = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(page)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(6)

        # Seçili Stok Kartı Vurgu Bandı
        self.lbl_secili_stok_baslik = QtWidgets.QLabel("Lütfen incelemek istediğiniz bir stok kartı seçiniz.")
        self.lbl_secili_stok_baslik.setStyleSheet(
            "background:#E0F2FE; color:#0369A1; border:1px solid #BAE6FD; padding:8px 12px; border-radius:4px; font-weight:bold; font-size:13px;"
        )
        layout.addWidget(self.lbl_secili_stok_baslik)

        # Depo Fişi Giriş Şeridi
        grp_fis = QtWidgets.QGroupBox("Depo Giriş / Çıkış / Sarf / Sayım Fişi Düzenle")
        fl = QtWidgets.QHBoxLayout(grp_fis)

        self.dt_har = QtWidgets.QDateEdit(QtCore.QDate.currentDate())
        self.dt_har.setCalendarPopup(True)
        self.dt_har.setDisplayFormat("yyyy-MM-dd")

        self.cmb_har_depo = QtWidgets.QComboBox()

        self.cmb_har_tur = QtWidgets.QComboBox()
        self.cmb_har_tur.addItem("GİRİŞ — Depo Giriş / Açılış Devir Fişi (+)", "GIRIS")
        self.cmb_har_tur.addItem("ÇIKIŞ — Depo Çıkış / Sarf Fişi (-)", "CIKIS")
        self.cmb_har_tur.addItem("FİRE — Fire / Bozulma / Zayi Fişi (-)", "FIRE")
        self.cmb_har_tur.addItem("SAYIM (+) — Sayım Fazlası Fişi (+)", "SAYIM_FAZLA")
        self.cmb_har_tur.addItem("SAYIM (-) — Sayım Noksanı Fişi (-)", "SAYIM_NOKSAN")

        self.spn_har_miktar = QtWidgets.QDoubleSpinBox()
        self.spn_har_miktar.setRange(0.01, 999_999.0)
        self.spn_har_miktar.setValue(1.0)

        self.spn_har_fiyat = QtWidgets.QDoubleSpinBox()
        self.spn_har_fiyat.setRange(0.0, 99_999_999.0)
        self.spn_har_fiyat.setSuffix(" TL")

        self.txt_har_evrak = QtWidgets.QLineEdit()
        self.txt_har_evrak.setPlaceholderText("Evrak No (Örn: SF-001)")

        self.txt_har_ack = QtWidgets.QLineEdit()
        self.txt_har_ack.setPlaceholderText("Depo fişi hareket açıklaması...")

        btn_fis_kaydet = QtWidgets.QPushButton("Stok Fişini İşle")
        btn_fis_kaydet.setObjectName("SuccessBtn")
        btn_fis_kaydet.clicked.connect(self.add_stok_fis)

        fl.addWidget(QtWidgets.QLabel("Tarih:"))
        fl.addWidget(self.dt_har)
        fl.addWidget(QtWidgets.QLabel("Depo:"))
        fl.addWidget(self.cmb_har_depo)
        fl.addWidget(self.cmb_har_tur)
        fl.addWidget(QtWidgets.QLabel("Miktar:"))
        fl.addWidget(self.spn_har_miktar)
        fl.addWidget(QtWidgets.QLabel("Fiyat:"))
        fl.addWidget(self.spn_har_fiyat)
        fl.addWidget(self.txt_har_evrak)
        fl.addWidget(self.txt_har_ack, 1)
        fl.addWidget(btn_fis_kaydet)

        layout.addWidget(grp_fis)

        # Hareket Tablosu
        self.tbl_ekstre = QtWidgets.QTableWidget(0, 9)
        self.tbl_ekstre.setHorizontalHeaderLabels(
            [
                "Tarih",
                "Evrak No",
                "İşlem Türü",
                "Kaynak Modül",
                "Açıklama",
                "Birim Fiyat (TL)",
                "Giriş Miktar",
                "Çıkış Miktar",
                "Kalan Miktar",
            ]
        )
        self.tbl_ekstre.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_ekstre.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_ekstre.setAlternatingRowColors(True)
        self.tbl_ekstre.verticalHeader().setVisible(False)
        self.tbl_ekstre.horizontalHeader().setSectionResizeMode(4, QtWidgets.QHeaderView.Stretch)
        self.tbl_ekstre.setContextMenuPolicy(QtCore.Qt.ContextMenuPolicy.CustomContextMenu)
        self.tbl_ekstre.customContextMenuRequested.connect(self._on_stok_hareket_context_menu)
        layout.addWidget(self.tbl_ekstre, 1)

        # Alt Butonlar
        bot_bar = QtWidgets.QHBoxLayout()
        btn_ekstre_pdf = QtWidgets.QPushButton("[F8] Stok Ekstresi Yazdır (PDF)")
        btn_ekstre_pdf.setObjectName("PrimaryBtn")
        btn_ekstre_pdf.clicked.connect(self.print_stok_ekstresi)
        bot_bar.addWidget(btn_ekstre_pdf)

        btn_har_sil = QtWidgets.QPushButton("Seçili Depo Fişini Sil")
        btn_har_sil.clicked.connect(self.delete_current_stok_hareketi)
        bot_bar.addWidget(btn_har_sil)

        bot_bar.addStretch(1)
        layout.addLayout(bot_bar)

        self.tabs.addTab(page, "2. 🔄 Stok Hareket Ekstresi ve Depo Fişleri")

    # ------------------------------------------------------------------
    # SEKME 3: STOK MALİYET VE KÂR ANALİZİ
    # ------------------------------------------------------------------
    def _build_kar_analizi_tab(self) -> None:
        page = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(page)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(6)

        info = QtWidgets.QLabel(
            "Bu raporda tanımlı tüm stokların maliyet (alış) fiyatları ile satış fiyatları arasındaki brüt kâr marjları ve mevcut envanterin potansiyel kârlılığı analiz edilir."
        )
        info.setStyleSheet("color:#475569; font-style:italic;")
        layout.addWidget(info)

        self.tbl_analiz = QtWidgets.QTableWidget(0, 9)
        self.tbl_analiz.setHorizontalHeaderLabels(
            [
                "Stok Kodu",
                "Stok / Ürün Adı",
                "Birim",
                "Mevcut Miktar",
                "Birim Alış (TL)",
                "Birim Satış (TL)",
                "Birim Kâr (TL)",
                "Kâr Marjı (%)",
                "Potansiyel Kâr (TL)",
            ]
        )
        self.tbl_analiz.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_analiz.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_analiz.setAlternatingRowColors(True)
        self.tbl_analiz.verticalHeader().setVisible(False)
        self.tbl_analiz.horizontalHeader().setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
        layout.addWidget(self.tbl_analiz, 1)

        self.lbl_analiz_ozet = QtWidgets.QLabel("Hesaplanıyor...")
        self.lbl_analiz_ozet.setStyleSheet(
            "background:#ECFDF5; border:1px solid #A7F3D0; border-radius:4px; padding:6px 10px; font-weight:bold; color:#065F46;"
        )
        layout.addWidget(self.lbl_analiz_ozet)

        self.tabs.addTab(page, "3. 📈 Maliyet ve Kâr Analizi")

    # ------------------------------------------------------------------
    # SEKME 4: DEPOLAR ARASI TRANSFER İŞLEMLERİ (Zirve Standartı)
    # ------------------------------------------------------------------
    def _build_depo_transfer_tab(self) -> None:
        page = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(page)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(6)

        grp_trf = QtWidgets.QGroupBox("Yeni Depo Transfer Fişi Düzenle [F2 Kaydet]")
        gl = QtWidgets.QGridLayout(grp_trf)

        self.dt_trf_tarih = QtWidgets.QDateEdit(QtCore.QDate.currentDate())
        self.dt_trf_tarih.setCalendarPopup(True)
        self.dt_trf_tarih.setDisplayFormat("yyyy-MM-dd")
        self.txt_trf_belge = QtWidgets.QLineEdit("TRF-001")

        self.cmb_trf_cikis = QtWidgets.QComboBox()
        self.cmb_trf_giris = QtWidgets.QComboBox()
        self.cmb_trf_stok = QtWidgets.QComboBox()

        self.spn_trf_miktar = QtWidgets.QDoubleSpinBox()
        self.spn_trf_miktar.setRange(0.01, 999_999.0)
        self.spn_trf_miktar.setValue(1.0)

        self.txt_trf_ack = QtWidgets.QLineEdit()
        self.txt_trf_ack.setPlaceholderText("Depolar arası sevk açıklaması...")

        btn_trf_kaydet = QtWidgets.QPushButton("Depo Transfer Fişini Kaydet [F2]")
        btn_trf_kaydet.setObjectName("PrimaryBtn")
        btn_trf_kaydet.clicked.connect(self.save_depo_transfer)

        gl.addWidget(QtWidgets.QLabel("Tarih:"), 0, 0)
        gl.addWidget(self.dt_trf_tarih, 0, 1)
        gl.addWidget(QtWidgets.QLabel("Fiş No:"), 0, 2)
        gl.addWidget(self.txt_trf_belge, 0, 3)
        gl.addWidget(QtWidgets.QLabel("Çıkış Deposu:"), 0, 4)
        gl.addWidget(self.cmb_trf_cikis, 0, 5)
        gl.addWidget(QtWidgets.QLabel("Hedef Depo:"), 0, 6)
        gl.addWidget(self.cmb_trf_giris, 0, 7)

        gl.addWidget(QtWidgets.QLabel("Transfer Edilecek Stok:"), 1, 0)
        gl.addWidget(self.cmb_trf_stok, 1, 1, 1, 3)
        gl.addWidget(QtWidgets.QLabel("Miktar:"), 1, 4)
        gl.addWidget(self.spn_trf_miktar, 1, 5)
        gl.addWidget(QtWidgets.QLabel("Açıklama:"), 1, 6)
        gl.addWidget(self.txt_trf_ack, 1, 7)
        gl.addWidget(btn_trf_kaydet, 1, 8)

        layout.addWidget(grp_trf)

        # Transfer Listesi Tablosu
        self.tbl_transfer = QtWidgets.QTableWidget(0, 8)
        self.tbl_transfer.setHorizontalHeaderLabels(
            ["Tarih", "Belge No", "İşlem Türü", "Çıkış Deposu", "Hedef Depo", "Açıklama", "Tutar", "Durum"]
        )
        self.tbl_transfer.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_transfer.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_transfer.setAlternatingRowColors(True)
        self.tbl_transfer.verticalHeader().setVisible(False)
        self.tbl_transfer.horizontalHeader().setSectionResizeMode(5, QtWidgets.QHeaderView.Stretch)
        layout.addWidget(self.tbl_transfer, 1)

        self.tabs.addTab(page, "4. 🚛 Depolar Arası Transfer Fişleri")

    # ------------------------------------------------------------------
    # SEKME 5: STOK (DEPO) SAYIM FİŞLERİ (Zirve Standartı)
    # ------------------------------------------------------------------
    def _build_sayim_fisleri_tab(self) -> None:
        page = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(page)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(6)

        grp_sym = QtWidgets.QGroupBox("Yeni Stok (Depo) Sayım Fişi [F2 Kaydet]")
        gl = QtWidgets.QGridLayout(grp_sym)

        self.dt_sym_tarih = QtWidgets.QDateEdit(QtCore.QDate.currentDate())
        self.dt_sym_tarih.setCalendarPopup(True)
        self.dt_sym_tarih.setDisplayFormat("yyyy-MM-dd")
        self.txt_sym_no = QtWidgets.QLineEdit("SYM-001")

        self.cmb_sym_depo = QtWidgets.QComboBox()
        self.cmb_sym_stok = QtWidgets.QComboBox()
        self.lbl_sym_kayitli = QtWidgets.QLabel("Kayıtlı Miktar: 0.00")
        self.lbl_sym_kayitli.setStyleSheet("font-weight:bold; color:#1E40AF; padding:4px;")

        self.spn_sym_sayim = QtWidgets.QDoubleSpinBox()
        self.spn_sym_sayim.setRange(0.0, 999_999.0)
        self.spn_sym_sayim.setValue(0.0)

        self.lbl_sym_fark = QtWidgets.QLabel("Fark: 0.00")
        self.lbl_sym_fark.setStyleSheet("font-weight:bold; padding:4px;")

        self.txt_sym_ack = QtWidgets.QLineEdit()
        self.txt_sym_ack.setPlaceholderText("Dönem sonu / periyodik depo sayımı...")

        btn_sym_kaydet = QtWidgets.QPushButton("Sayım Fişini İşle [F2]")
        btn_sym_kaydet.setObjectName("PrimaryBtn")
        btn_sym_kaydet.clicked.connect(self.save_stok_sayim)

        gl.addWidget(QtWidgets.QLabel("Tarih:"), 0, 0)
        gl.addWidget(self.dt_sym_tarih, 0, 1)
        gl.addWidget(QtWidgets.QLabel("Sayım No:"), 0, 2)
        gl.addWidget(self.txt_sym_no, 0, 3)
        gl.addWidget(QtWidgets.QLabel("Sayılan Depo:"), 0, 4)
        gl.addWidget(self.cmb_sym_depo, 0, 5)

        gl.addWidget(QtWidgets.QLabel("Sayılan Stok:"), 1, 0)
        gl.addWidget(self.cmb_sym_stok, 1, 1, 1, 2)
        gl.addWidget(self.lbl_sym_kayitli, 1, 3)
        gl.addWidget(QtWidgets.QLabel("Fiili Sayım:"), 1, 4)
        gl.addWidget(self.spn_sym_sayim, 1, 5)
        gl.addWidget(self.lbl_sym_fark, 1, 6)

        gl.addWidget(QtWidgets.QLabel("Açıklama:"), 2, 0)
        gl.addWidget(self.txt_sym_ack, 2, 1, 1, 4)
        gl.addWidget(btn_sym_kaydet, 2, 5, 1, 2)

        self.cmb_sym_stok.currentIndexChanged.connect(self._recalc_sayim_fark)
        self.cmb_sym_depo.currentIndexChanged.connect(self._recalc_sayim_fark)
        self.spn_sym_sayim.valueChanged.connect(self._recalc_sayim_fark)

        layout.addWidget(grp_sym)

        # Sayım Fişleri Listesi
        self.tbl_sayim = QtWidgets.QTableWidget(0, 9)
        self.tbl_sayim.setHorizontalHeaderLabels(
            ["Tarih", "Sayım No", "Depo", "Stok Kodu", "Stok Adı", "Kayıtlı Miktar", "Sayım Miktarı", "Fark", "Durum"]
        )
        self.tbl_sayim.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_sayim.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_sayim.setAlternatingRowColors(True)
        self.tbl_sayim.verticalHeader().setVisible(False)
        self.tbl_sayim.horizontalHeader().setSectionResizeMode(4, QtWidgets.QHeaderView.Stretch)
        layout.addWidget(self.tbl_sayim, 1)

        self.tabs.addTab(page, "5. 📋 Stok (Depo) Sayım Fişleri")

    # ------------------------------------------------------------------
    # YARDIMCI VE YENİLEME METOTLARI
    # ------------------------------------------------------------------
    @staticmethod
    def _pair(w1: QtWidgets.QWidget, w2: QtWidgets.QWidget) -> QtWidgets.QWidget:
        b = QtWidgets.QWidget()
        l = QtWidgets.QHBoxLayout(b)
        l.setContentsMargins(0, 0, 0, 0)
        l.addWidget(w1)
        l.addWidget(w2)
        return b

    def _on_tab_changed(self, idx: int) -> None:
        if idx == 1:
            self.refresh_ekstre()
        elif idx == 2:
            self.refresh_kar_analizi()
        elif idx == 3:
            self.refresh_depo_transfer()
        elif idx == 4:
            self.refresh_sayim_fisleri()

    def refresh_kpi_cards(self) -> None:
        try:
            stoklar = self.repo.list_stoklar(self.firma_id)
            top_env = sum(float(s["envanter_tutari"]) for s in stoklar)
            kritik_adet = sum(1 for s in stoklar if float(s["mevcut_miktar"]) <= float(s["kritik_miktar"]))
            hareket_sayisi = len(self.repo.conn.execute("SELECT id FROM stok_hareketleri WHERE firma_id = ?", (self.firma_id,)).fetchall())

            self.lbl_kpi_kartlar.setText(f"{len(stoklar)} Stok Kartı")
            self.lbl_kpi_envanter.setText(f"₺ {fmt_money(top_env)}")
            self.lbl_kpi_kritik.setText(f"{kritik_adet} Kalem")
            self.lbl_kpi_hareket.setText(f"{hareket_sayisi} Fiş")
        except Exception:
            pass

    def refresh_all(self) -> None:
        self._populate_depo_filter_combos()
        self.refresh_kpi_cards()
        self.refresh_stoklar()
        self.refresh_ekstre()
        self.refresh_kar_analizi()
        self.refresh_depo_transfer()
        self.refresh_sayim_fisleri()

    def _populate_depo_filter_combos(self) -> None:
        """Kayıtlı depoları arayüzdeki ilgili açılır kutulara doldurur."""
        try:
            depolar = self.repo.list_depolar(self.firma_id)
        except Exception:
            depolar = []

        # 1. Ana Ekran Depo Filtresi
        if hasattr(self, "cmb_flt_depo"):
            cur_f = self.cmb_flt_depo.currentData()
            self.cmb_flt_depo.blockSignals(True)
            self.cmb_flt_depo.clear()
            self.cmb_flt_depo.addItem("Tüm Depolar", "TUMU")
            for d in depolar:
                self.cmb_flt_depo.addItem(f"{d['kod']} - {d['ad']}", d["kod"])
            idx_f = self.cmb_flt_depo.findData(cur_f)
            if idx_f >= 0:
                self.cmb_flt_depo.setCurrentIndex(idx_f)
            self.cmb_flt_depo.blockSignals(False)

        # 2. Stok Kartı Formu Depo Seçimi
        if hasattr(self, "cmb_depo_secim"):
            cur_s = self.cmb_depo_secim.currentData()
            self.cmb_depo_secim.clear()
            for d in depolar:
                self.cmb_depo_secim.addItem(f"{d['kod']} - {d['ad']}", d["kod"])
            idx_s = self.cmb_depo_secim.findData(cur_s)
            if idx_s >= 0:
                self.cmb_depo_secim.setCurrentIndex(idx_s)

        # 3. Ekstre Depo Fişi Depo Seçimi
        if hasattr(self, "cmb_har_depo"):
            cur_h = self.cmb_har_depo.currentData()
            self.cmb_har_depo.clear()
            for d in depolar:
                self.cmb_har_depo.addItem(f"{d['kod']} - {d['ad']}", d["kod"])
            idx_h = self.cmb_har_depo.findData(cur_h)
            if idx_h >= 0:
                self.cmb_har_depo.setCurrentIndex(idx_h)

        # 4. Transfer Sekmesi Depoları
        if hasattr(self, "cmb_trf_cikis") and hasattr(self, "cmb_trf_giris"):
            c_cikis = self.cmb_trf_cikis.currentData()
            c_giris = self.cmb_trf_giris.currentData()
            self.cmb_trf_cikis.clear()
            self.cmb_trf_giris.clear()
            for d in depolar:
                self.cmb_trf_cikis.addItem(f"{d['kod']} - {d['ad']}", d["kod"])
                self.cmb_trf_giris.addItem(f"{d['kod']} - {d['ad']}", d["kod"])
            if self.cmb_trf_cikis.findData(c_cikis) >= 0:
                self.cmb_trf_cikis.setCurrentIndex(self.cmb_trf_cikis.findData(c_cikis))
            if self.cmb_trf_giris.findData(c_giris) >= 0:
                self.cmb_trf_giris.setCurrentIndex(self.cmb_trf_giris.findData(c_giris))
            elif self.cmb_trf_giris.count() > 1:
                self.cmb_trf_giris.setCurrentIndex(1)

        # 5. Sayım Sekmesi Depoları
        if hasattr(self, "cmb_sym_depo"):
            c_sym = self.cmb_sym_depo.currentData()
            self.cmb_sym_depo.clear()
            for d in depolar:
                self.cmb_sym_depo.addItem(f"{d['kod']} - {d['ad']}", d["kod"])
            if self.cmb_sym_depo.findData(c_sym) >= 0:
                self.cmb_sym_depo.setCurrentIndex(self.cmb_sym_depo.findData(c_sym))

        # Transfer ve Sayım Stok Listeleri
        try:
            stoklar = self.repo.list_stoklar(self.firma_id)
        except Exception:
            stoklar = []

        if hasattr(self, "cmb_trf_stok"):
            c_ts = self.cmb_trf_stok.currentData()
            self.cmb_trf_stok.clear()
            for s in stoklar:
                self.cmb_trf_stok.addItem(f"{s['kod']} - {s['ad']} (Mevcut: {float(s['mevcut_miktar']):,.2f})", s["id"])
            if self.cmb_trf_stok.findData(c_ts) >= 0:
                self.cmb_trf_stok.setCurrentIndex(self.cmb_trf_stok.findData(c_ts))

        if hasattr(self, "cmb_sym_stok"):
            c_ss = self.cmb_sym_stok.currentData()
            self.cmb_sym_stok.clear()
            for s in stoklar:
                self.cmb_sym_stok.addItem(f"{s['kod']} - {s['ad']}", s["id"])
            if self.cmb_sym_stok.findData(c_ss) >= 0:
                self.cmb_sym_stok.setCurrentIndex(self.cmb_sym_stok.findData(c_ss))

    def refresh_stoklar(self) -> None:
        flt_dp = self.cmb_flt_depo.currentData() if hasattr(self, "cmb_flt_depo") else "TUMU"
        tum_stoklar = self.repo.list_stoklar(self.firma_id, self.txt_ara.text().strip(), depo_kodu=flt_dp)

        # Filtreleme
        filtreli = []
        for s in tum_stoklar:
            mevcut = float(s["mevcut_miktar"])
            kritik = float(s["kritik_miktar"])
            if self.aktif_filtre == "KRITIK" and mevcut > kritik:
                continue
            if self.aktif_filtre == "MEVCUT" and mevcut <= 0.001:
                continue
            if self.aktif_filtre == "BITEN" and mevcut > 0.001:
                continue
            filtreli.append(s)

        self.tbl_stok.setRowCount(len(filtreli))
        kritik_bg = QtGui.QColor("#FEE2E2")
        kritik_fg = QtGui.QColor("#991B1B")
        normal_bg = QtGui.QColor("#ECFDF5")
        normal_fg = QtGui.QColor("#065F46")

        toplam_envanter = 0.0
        toplam_miktar = 0.0

        for i, s in enumerate(filtreli):
            mevcut = float(s["mevcut_miktar"])
            kritik_mi = mevcut <= float(s["kritik_miktar"])
            env_tutar = float(s["envanter_tutari"])
            toplam_envanter += env_tutar
            toplam_miktar += mevcut

            durum_str = "⚠️ KRİTİK SEVİYE" if kritik_mi else "✓ NORMAL"
            vals = [
                s["kod"],
                s["ad"],
                s["barkod"] or "-",
                s["birim"],
                f"%{int(s['kdv_orani'])}",
                fmt_money(s["alis_fiyati"]),
                fmt_money(s["satis_fiyati"]),
                f"{mevcut:,.2f}".replace(",", "X").replace(".", ",").replace("X", "."),
                fmt_money(env_tutar),
                durum_str,
            ]
            for c_i, val in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(val)
                if c_i == 0:
                    it.setData(QtCore.Qt.UserRole, s)
                if c_i == 9:
                    it.setBackground(kritik_bg if kritik_mi else normal_bg)
                    it.setForeground(kritik_fg if kritik_mi else normal_fg)
                    it.setTextAlignment(QtCore.Qt.AlignCenter)
                elif c_i >= 4:
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                self.tbl_stok.setItem(i, c_i, it)

        self.lbl_stok_tablo_ozet.setText(
            f"GÖSTERİLEN: {len(filtreli)} Kalem  |  "
            f"Toplam Mevcut: {toplam_miktar:,.2f} Birim  |  "
            f"Toplam Envanter Değeri: {fmt_money(toplam_envanter)} TL"
        )

        if filtreli and not self.secili_stok_id:
            self.tbl_stok.selectRow(0)

    def _on_stok_selected(self) -> None:
        r = self.tbl_stok.currentRow()
        if r < 0 or not self.tbl_stok.item(r, 0):
            return
        s = self.tbl_stok.item(r, 0).data(QtCore.Qt.UserRole)
        if not s:
            return
        self.secili_stok_id = int(s["id"])

        self._updating_form = True
        self.txt_kod.setText(s["kod"])
        self.txt_ad.setText(s["ad"])
        self.txt_barkod.setText(s["barkod"] or "")
        b_idx = self.cmb_birim.findText(s["birim"])
        if b_idx >= 0:
            self.cmb_birim.setCurrentIndex(b_idx)
        k_idx = self.cmb_kdv.findData(float(s["kdv_orani"]))
        if k_idx >= 0:
            self.cmb_kdv.setCurrentIndex(k_idx)
        self.spn_alis.setValue(float(s["alis_fiyati"]))
        self.spn_satis.setValue(float(s["satis_fiyati"]))
        self.spn_kritik.setValue(float(s["kritik_miktar"]))
        self.txt_depo.setText(s.get("depo", "Merkez Depo") or "Merkez Depo")
        self.txt_alis_muh.setText(s.get("alis_muh_kodu", "153.20") or "153.20")
        self.txt_satis_muh.setText(s.get("satis_muh_kodu", "600.20") or "600.20")
        sn_kullan = int(s.get("seri_no_kullan", 0))
        idx_sn = self.cmb_seri_no_kullan.findData(sn_kullan)
        if idx_sn >= 0:
            self.cmb_seri_no_kullan.setCurrentIndex(idx_sn)

        self.spn_har_fiyat.setValue(float(s["alis_fiyati"]))
        # Çoklu Birim alanlarını formda doldur
        self.txt_birim_2.setText(s.get("birim_2", "") or "")
        self.spn_birim_2_kat.setValue(float(s.get("birim_2_katsayi") or 1.0))
        idx_b2_op = self.cmb_birim_2_op.findData(s.get("birim_2_islem") or "*")
        if idx_b2_op >= 0:
            self.cmb_birim_2_op.setCurrentIndex(idx_b2_op)

        self.txt_birim_3.setText(s.get("birim_3", "") or "")
        self.spn_birim_3_kat.setValue(float(s.get("birim_3_katsayi") or 1.0))
        idx_b3_op = self.cmb_birim_3_op.findData(s.get("birim_3_islem") or "*")
        if idx_b3_op >= 0:
            self.cmb_birim_3_op.setCurrentIndex(idx_b3_op)

        idx_ab = self.cmb_alis_birim_no.findData(int(s.get("alis_birimi_no") or 1))
        if idx_ab >= 0:
            self.cmb_alis_birim_no.setCurrentIndex(idx_ab)
        idx_sb = self.cmb_satis_birim_no.findData(int(s.get("satis_birimi_no") or 1))
        if idx_sb >= 0:
            self.cmb_satis_birim_no.setCurrentIndex(idx_sb)

        self._updating_form = False

        # Başlık bandını güncelle
        mevcut = float(s["mevcut_miktar"])
        durum_text = "KRİTİK" if mevcut <= float(s["kritik_miktar"]) else "YETERLİ"
        seri_bilgi = " [SERİ NO TAKİPLİ]" if sn_kullan == 1 else ""
        birim_bilgi = f" (2.B: {s.get('birim_2')}, 3.B: {s.get('birim_3')})" if (s.get("birim_2") or s.get("birim_3")) else ""
        self.lbl_secili_stok_baslik.setText(
            f"📦 SEÇİLİ STOK: [{s['kod']}] {s['ad']}{seri_bilgi}{birim_bilgi}  —  "
            f"Mevcut: {mevcut:,.2f} {s['birim']} ({durum_text})  |  "
            f"Birim Alış: {fmt_money(s['alis_fiyati'])} TL  |  "
            f"Birim Satış: {fmt_money(s['satis_fiyati'])} TL"
        )
        self.refresh_ekstre()

    def open_new_stok_dialog(self) -> None:
        from zirvepardus.ui.erp_forms import open_stok_kart_form

        open_stok_kart_form(self, mode="NEW", stok_data=None)

    def copy_selected_stok(self) -> None:
        if not self.secili_stok_id:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.information(self, "Bilgi", "Lütfen kopyalamak istediğiniz stok kartını seçiniz.")
            return
        stok_data = dict(self.repo.get_stok(self.secili_stok_id) or {})
        if not stok_data:
            return
        stok_data.pop("id", None)
        stok_data["kod"] = f"{stok_data.get('kod', 'STK')}-K"
        from zirvepardus.ui.erp_forms import open_stok_kart_form

        open_stok_kart_form(self, mode="NEW", stok_data=stok_data)

    def open_inspect_stok_dialog(self) -> None:
        if not self.secili_stok_id:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.information(self, "Bilgi", "Lütfen incelemek istediğiniz stok kartını seçiniz.")
            return
        from zirvepardus.ui.erp_forms import open_stok_kart_form

        stok_data = self.repo.get_stok(self.secili_stok_id)
        open_stok_kart_form(self, mode="INSPECT", stok_data=stok_data)

    def open_edit_stok_dialog(self) -> None:
        if not self.secili_stok_id:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.information(self, "Bilgi", "Lütfen değiştirmek istediğiniz stok kartını seçiniz.")
            return
        from zirvepardus.ui.erp_forms import open_stok_kart_form

        stok_data = self.repo.get_stok(self.secili_stok_id)
        open_stok_kart_form(self, mode="EDIT", stok_data=stok_data)

    def new_stok_form(self) -> None:
        self.secili_stok_id = None
        tum = self.repo.list_stoklar(self.firma_id)
        yeni_no = len(tum) + 1
        self._updating_form = True
        self.txt_kod.setText(f"STK-{yeni_no:03d}")
        self.txt_ad.clear()
        self.txt_barkod.clear()
        self.cmb_seri_no_kullan.setCurrentIndex(0)
        self.spn_alis.setValue(0.0)
        self.spn_satis.setValue(0.0)
        self.spn_kritik.setValue(5.0)
        self.txt_birim_2.clear()
        self.spn_birim_2_kat.setValue(1.0)
        self.cmb_birim_2_op.setCurrentIndex(0)
        self.txt_birim_3.clear()
        self.spn_birim_3_kat.setValue(1.0)
        self.cmb_birim_3_op.setCurrentIndex(0)
        self.cmb_alis_birim_no.setCurrentIndex(0)
        self.cmb_satis_birim_no.setCurrentIndex(0)
        self._updating_form = False
        self.txt_ad.setFocus()
        self.lbl_secili_stok_baslik.setText("YENİ STOK KARTI GİRİŞİ — [F2] ile Kaydediniz.")

    def save_stok(self) -> bool:
        kod = self.txt_kod.text().strip().upper()
        ad = self.txt_ad.text().strip()
        if not kod or not ad:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Eksik Bilgi", "Lütfen Stok Kodu ve Stok Adı alanlarını doldurunuz.")
            return False
        try:
            self.secili_stok_id = self.repo.upsert_stok(
                firma_id=self.firma_id,
                kod=kod,
                ad=ad,
                barkod=self.txt_barkod.text().strip(),
                birim=self.cmb_birim.currentText(),
                alis_fiyati=self.spn_alis.value(),
                satis_fiyati=self.spn_satis.value(),
                kdv_orani=float(self.cmb_kdv.currentData()),
                kritik_miktar=self.spn_kritik.value(),
                depo=self.txt_depo.text().strip(),
                alis_muh_kodu=self.txt_alis_muh.text().strip(),
                satis_muh_kodu=self.txt_satis_muh.text().strip(),
                stok_id=self.secili_stok_id,
                seri_no_kullan=int(self.cmb_seri_no_kullan.currentData() or 0),
                birim_2=self.txt_birim_2.text().strip(),
                birim_2_katsayi=self.spn_birim_2_kat.value(),
                birim_2_islem=self.cmb_birim_2_op.currentData() or "*",
                birim_3=self.txt_birim_3.text().strip(),
                birim_3_katsayi=self.spn_birim_3_kat.value(),
                birim_3_islem=self.cmb_birim_3_op.currentData() or "*",
                satis_birimi_no=int(self.cmb_satis_birim_no.currentData() or 1),
                alis_birimi_no=int(self.cmb_alis_birim_no.currentData() or 1),
            )
            self.refresh_all()
            self.veri_degisti.emit()
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.information(self, "Stok Kaydedildi [F2]", f"'{kod} - {ad}' stok kartı başarıyla kaydedildi.")
            return True
        except Exception as exc:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Stok Kayıt Hatası", str(exc))
            return False

    def delete_current_stok(self) -> None:
        if not self.secili_stok_id:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Uyarı", "Silmek için bir stok kartı seçiniz.")
            return
        stk = self.repo.get_stok(self.secili_stok_id)
        if not stk:
            return
        ans = QtWidgets.QMessageBox.Yes
        if QtWidgets.QApplication.platformName() != "offscreen":
            ans = QtWidgets.QMessageBox.question(
                self,
                "Stok Kartını Sil",
                f"[{stk['kod']}] {stk['ad']} stok kartını silmek istediğinize emin misiniz?",
            )
        if ans == QtWidgets.QMessageBox.Yes:
            try:
                self.repo.delete_stok(self.secili_stok_id)
                self.secili_stok_id = None
                self.refresh_all()
                self.veri_degisti.emit()
                if QtWidgets.QApplication.platformName() != "offscreen":
                    QtWidgets.QMessageBox.information(self, "Silindi", "Stok kartı başarıyla silindi.")
            except Exception as exc:
                if QtWidgets.QApplication.platformName() != "offscreen":
                    QtWidgets.QMessageBox.warning(self, "Silinemez", str(exc))

    def add_stok_fis(self) -> None:
        if not self.secili_stok_id:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Uyarı", "Lütfen hareket işlenecek stok kartını seçiniz.")
            return
        mik = self.spn_har_miktar.value()
        if mik <= 0.0:
            return

        tur_data = self.cmb_har_tur.currentData()
        giris_mi = tur_data in ("GIRIS", "SAYIM_FAZLA")
        giris = mik if giris_mi else 0.0
        cikis = mik if not giris_mi else 0.0

        evrak = self.txt_har_evrak.text().strip() or "SF-001"
        ack = self.txt_har_ack.text().strip() or self.cmb_har_tur.currentText().split("—")[0].strip()
        depo_kd = self.cmb_har_depo.currentData() if hasattr(self, "cmb_har_depo") else "MERKEZ"

        self.repo.add_stok_hareketi(
            firma_id=self.firma_id,
            stok_id=self.secili_stok_id,
            tarih=self.dt_har.date().toString("yyyy-MM-dd"),
            evrak_no=evrak,
            islem_turu=tur_data,
            aciklama=ack,
            giris_miktar=giris,
            cikis_miktar=cikis,
            birim_fiyat=self.spn_har_fiyat.value(),
            depo_kodu=depo_kd or "MERKEZ",
        )
        self.txt_har_evrak.clear()
        self.txt_har_ack.clear()
        self.refresh_all()
        self.veri_degisti.emit()

    def delete_current_stok_hareketi(self) -> None:
        r = self.tbl_ekstre.currentRow()
        if r < 0 or not self.tbl_ekstre.item(r, 0):
            return
        hid = self.tbl_ekstre.item(r, 0).data(QtCore.Qt.UserRole)
        if not hid:
            return
        ans = QtWidgets.QMessageBox.Yes
        if QtWidgets.QApplication.platformName() != "offscreen":
            ans = QtWidgets.QMessageBox.question(self, "Stok Hareketi Sil", "Seçili stok depo fişini silmek istiyor musunuz?")
        if ans == QtWidgets.QMessageBox.Yes:
            try:
                self.repo.delete_stok_hareketi(int(hid))
                self.refresh_all()
                self.veri_degisti.emit()
            except Exception as exc:
                if QtWidgets.QApplication.platformName() != "offscreen":
                    QtWidgets.QMessageBox.warning(self, "Silinemez", str(exc))

    def refresh_ekstre(self) -> None:
        if not self.secili_stok_id:
            self.tbl_ekstre.setRowCount(0)
            return
        rows = self.repo.get_stok_ekstre(self.secili_stok_id)
        self.tbl_ekstre.setRowCount(len(rows))

        giris_fg = QtGui.QColor("#15803D")
        cikis_fg = QtGui.QColor("#B91C1C")

        for i, r in enumerate(rows):
            g = float(r["giris_miktar"])
            c = float(r["cikis_miktar"])
            vals = [
                r["tarih"],
                r["evrak_no"],
                r["islem_turu"],
                r.get("kaynak_modul", "STOK"),
                r["aciklama"],
                fmt_money(r["birim_fiyat"]),
                f"{g:.2f}" if g > 0 else "-",
                f"{c:.2f}" if c > 0 else "-",
                f"{r['kalan_miktar']:.2f}",
            ]
            for c_i, val in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(val)
                if c_i == 0:
                    it.setData(QtCore.Qt.UserRole, r["id"])
                if c_i == 6 and g > 0:
                    it.setForeground(giris_fg)
                elif c_i == 7 and c > 0:
                    it.setForeground(cikis_fg)
                if c_i >= 5:
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                self.tbl_ekstre.setItem(i, c_i, it)

    def refresh_kar_analizi(self) -> None:
        stoklar = self.repo.list_stoklar(self.firma_id)
        self.tbl_analiz.setRowCount(len(stoklar))

        top_maliyet = 0.0
        top_satis = 0.0

        for i, s in enumerate(stoklar):
            mevcut = max(0.0, float(s["mevcut_miktar"]))
            alis = float(s["alis_fiyati"])
            satis = float(s["satis_fiyati"])
            birim_kar = round(satis - alis, 2)
            marj = round((birim_kar / alis * 100.0), 1) if alis > 0 else 0.0
            pot_kar = round(mevcut * birim_kar, 2)

            top_maliyet += mevcut * alis
            top_satis += mevcut * satis

            vals = [
                s["kod"],
                s["ad"],
                s["birim"],
                f"{mevcut:,.2f}",
                fmt_money(alis),
                fmt_money(satis),
                fmt_money(birim_kar),
                f"%{marj:.1f}",
                fmt_money(pot_kar),
            ]
            for c_i, val in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(val)
                if c_i >= 3:
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                if c_i in (6, 7, 8):
                    if birim_kar > 0:
                        it.setForeground(QtGui.QColor("#15803D"))
                    elif birim_kar < 0:
                        it.setForeground(QtGui.QColor("#B91C1C"))
                self.tbl_analiz.setItem(i, c_i, it)

        pot_brut = round(top_satis - top_maliyet, 2)
        ort_marj = round((pot_brut / top_maliyet * 100.0), 1) if top_maliyet > 0 else 0.0
        self.lbl_analiz_ozet.setText(
            f"Toplam Stok Maliyeti: {fmt_money(top_maliyet)} TL  |  "
            f"Toplam Potansiyel Satış Değeri: {fmt_money(top_satis)} TL  |  "
            f"POTANSİYEL BRÜT KÂR: {fmt_money(pot_brut)} TL (Ortalama Kâr Marjı: %{ort_marj})"
        )

    # ------------------------------------------------------------------
    # RESMİ RAPORLAR VE PDF (A4 ENVANTER VE EKSTRE DÖKÜMÜ)
    # ------------------------------------------------------------------
    def handle_f8(self) -> None:
        idx = self.tabs.currentIndex()
        if idx == 1:
            self.print_stok_ekstresi()
        else:
            self.print_envanter()

    def print_envanter(self) -> None:
        firma = self.repo.get_firma(self.firma_id) or {}
        rows = self.repo.list_stoklar(self.firma_id)
        top_env = sum(r["envanter_tutari"] for r in rows)
        top_mik = sum(r["mevcut_miktar"] for r in rows)

        trs = []
        for s in rows:
            mevcut = float(s["mevcut_miktar"])
            kritik = float(s["kritik_miktar"])
            durum = "KRİTİK" if mevcut <= kritik else "NORMAL"
            trs.append(
                f"<tr>"
                f"<td><b>{s['kod']}</b></td>"
                f"<td>{s['ad']}</td>"
                f"<td>{s['barkod'] or '-'}</td>"
                f"<td style='text-align:center;'>{s['birim']}</td>"
                f"<td style='text-align:center;'>%{int(s['kdv_orani'])}</td>"
                f"<td class='num'>{fmt_money(s['alis_fiyati'])}</td>"
                f"<td class='num'>{fmt_money(s['satis_fiyati'])}</td>"
                f"<td class='num'><b>{mevcut:,.2f}</b></td>"
                f"<td class='num'><b>{fmt_money(s['envanter_tutari'])}</b></td>"
                f"<td style='text-align:center;'>{durum}</td>"
                f"</tr>"
            )

        trs.append(
            f"<tr class='total-row'>"
            f"<td colspan='7' style='text-align:right;'><b>GENEL ENVANTER TOPLAMI:</b></td>"
            f"<td class='num'><b>{top_mik:,.2f}</b></td>"
            f"<td class='num'><b>{fmt_money(top_env)} TL</b></td>"
            f"<td></td>"
            f"</tr>"
        )

        govde = f"""
        <table style="width:100%; border:none; margin-bottom:12px;">
          <tr>
            <td style="border:none;">
              <b>Rapor Adı:</b> Stok Envanter ve Depo Mevcut Listesi<br/>
              <b>Filtre:</b> Tüm Kayıtlı Stok Kartları<br/>
              <b>Toplam Kalem:</b> {len(rows)} Çeşit Ürün
            </td>
            <td style="border:none; text-align:right;">
              <b>Tarih:</b> {date.today()}<br/>
              <b>Değerleme Yöntemi:</b> Birim Alış Maliyeti (FIFO / Tartılı Ort.)<br/>
              <b>Envanter Değeri:</b> {fmt_money(top_env)} TL
            </td>
          </tr>
        </table>
        <table>
          <thead>
            <tr>
              <th style="width:80px;">Stok Kodu</th>
              <th>Stok Adı</th>
              <th style="width:85px;">Barkod</th>
              <th style="width:45px;">Birim</th>
              <th style="width:40px;">KDV</th>
              <th style="width:75px; text-align:right;">Alış Fiyatı</th>
              <th style="width:75px; text-align:right;">Satış Fiyatı</th>
              <th style="width:70px; text-align:right;">Mevcut</th>
              <th style="width:90px; text-align:right;">Envanter (TL)</th>
              <th style="width:65px; text-align:center;">Durum</th>
            </tr>
          </thead>
          <tbody>
            {''.join(trs)}
          </tbody>
        </table>
        <br/><br/>
        <table style="width:100%; border:none; margin-top:20px;">
          <tr>
            <td style="border:none; text-align:center; width:50%;">
              <b>DEPO / MAĞAZA SORUMLUSU</b><br/><br/><br/>
              .............................................<br/>
              İmza
            </td>
            <td style="border:none; text-align:center; width:50%;">
              <b>MALİ İŞLER / ŞİRKET MÜDÜRÜ</b><br/><br/><br/>
              .............................................<br/>
              İmza / Kaşe
            </td>
          </tr>
        </table>
        """
        html = build_report_html(firma, "STOK ENVANTER VE DEPO MEVCUT LİSTESİ", f"Tarih: {date.today()}", govde)
        HtmlReportDialog("Resmi Stok Envanter Raporu", html, "stok_envanter_raporu.pdf", parent=self).exec_()

    def print_stok_ekstresi(self) -> None:
        if not self.secili_stok_id:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Uyarı", "Lütfen ekstresi yazdırılacak bir stok kartı seçiniz.")
            return
        stk = self.repo.get_stok(self.secili_stok_id)
        if not stk:
            return
        firma = self.repo.get_firma(self.firma_id) or {}
        rows = self.repo.get_stok_ekstre(self.secili_stok_id)

        trs = []
        top_g = 0.0
        top_c = 0.0
        for r in rows:
            g = float(r["giris_miktar"])
            c = float(r["cikis_miktar"])
            top_g += g
            top_c += c
            trs.append(
                f"<tr>"
                f"<td style='text-align:center;'>{r['tarih']}</td>"
                f"<td>{r['evrak_no']}</td>"
                f"<td>{r['islem_turu']}</td>"
                f"<td style='text-align:center;'>{r.get('kaynak_modul', 'STOK')}</td>"
                f"<td>{r['aciklama']}</td>"
                f"<td class='num'>{fmt_money(r['birim_fiyat'])}</td>"
                f"<td class='num'>{g:,.2f}</td>"
                f"<td class='num'>{c:,.2f}</td>"
                f"<td class='num'><b>{float(r['kalan_miktar']):,.2f}</b></td>"
                f"</tr>"
            )

        kalan = round(top_g - top_c, 2)
        trs.append(
            f"<tr class='total-row'>"
            f"<td colspan='6' style='text-align:right;'><b>TOPLAMLAR:</b></td>"
            f"<td class='num'><b>{top_g:,.2f}</b></td>"
            f"<td class='num'><b>{top_c:,.2f}</b></td>"
            f"<td class='num'><b>{kalan:,.2f} {stk['birim']}</b></td>"
            f"</tr>"
        )

        govde = f"""
        <table style="width:100%; border:none; margin-bottom:12px;">
          <tr>
            <td style="border:none;">
              <b>Stok Kodu:</b> {stk['kod']}<br/>
              <b>Stok Adı:</b> {stk['ad']}<br/>
              <b>Barkod:</b> {stk['barkod'] or '-'}<br/>
              <b>Depo:</b> {stk.get('depo', 'Merkez Depo')}
            </td>
            <td style="border:none; text-align:right;">
              <b>Rapor Tarihi:</b> {date.today()}<br/>
              <b>Birim:</b> {stk['birim']} | <b>KDV:</b> %{int(stk['kdv_orani'])}<br/>
              <b>Birim Alış:</b> {fmt_money(stk['alis_fiyati'])} TL<br/>
              <b>GÜNCEL MEVCUT:</b> {kalan:,.2f} {stk['birim']}
            </td>
          </tr>
        </table>
        <table>
          <thead>
            <tr>
              <th style="width:85px;">Tarih</th>
              <th style="width:80px;">Evrak No</th>
              <th style="width:80px;">İşlem Türü</th>
              <th style="width:60px;">Kaynak</th>
              <th>Açıklama</th>
              <th style="width:80px; text-align:right;">Birim Fiyat</th>
              <th style="width:75px; text-align:right;">Giriş</th>
              <th style="width:75px; text-align:right;">Çıkış</th>
              <th style="width:80px; text-align:right;">Kalan</th>
            </tr>
          </thead>
          <tbody>
            {''.join(trs)}
          </tbody>
        </table>
        """
        html = build_report_html(firma, f"STOK HAREKET EKSTRESİ — {stk['ad']}", f"Kod: {stk['kod']}", govde)
        HtmlReportDialog(f"Stok Ekstresi - {stk['kod']}", html, f"stok_ekstre_{stk['kod']}.pdf", parent=self).exec_()

    def print_barkod_etiketi(self) -> None:
        if not self.secili_stok_id:
            QtWidgets.QMessageBox.warning(self, "Uyarı", "Lütfen etiket yazdırılacak bir stok seçiniz.")
            return
        stk = self.repo.get_stok(self.secili_stok_id)
        if not stk:
            return
        firma = self.repo.get_firma(self.firma_id) or {}
        fiyat = float(stk.get("fiyat_satis") or 0.0)
        kdv = float(stk.get("kdv_orani") or 20.0)
        kdv_dahil = fiyat * (1.0 + kdv / 100.0)
        barkod = stk.get("barkod") or stk.get("kod") or "0000000000"

        govde = f"""
        <div style="max-width: 420px; margin: 30px auto; border: 2px dashed #1E4976; border-radius: 8px; padding: 16px; background: #FFFFFF; text-align: center; font-family: sans-serif;">
          <div style="font-size: 13px; font-weight: bold; color: #1E4976; text-transform: uppercase; margin-bottom: 6px;">{firma.get('unvan', 'PARDUS TİCARET')}</div>
          <div style="font-size: 15px; font-weight: bold; color: #102A43; margin-bottom: 8px;">{stk.get('ad', '')}</div>
          <div style="background: #F0F4F8; padding: 6px; border-radius: 4px; margin-bottom: 10px;">
            <span style="font-size: 11px; color: #627D98;">Stok Kodu:</span> <b>{stk.get('kod', '')}</b> &nbsp;|&nbsp;
            <span style="font-size: 11px; color: #627D98;">Birim:</span> <b>{stk.get('birim', 'ADET')}</b>
          </div>
          <div style="font-size: 24px; font-weight: 800; color: #0B69A3; margin: 10px 0;">{fmt_money(kdv_dahil)} TL</div>
          <div style="font-size: 11px; color: #627D98; margin-bottom: 12px;">KDV Dahil (%{int(kdv)}) &nbsp;|&nbsp; KDV Hariç: {fmt_money(fiyat)} TL</div>
          <div style="letter-spacing: 4px; font-family: monospace; font-size: 18px; font-weight: bold; background: #F8FAFC; border: 1px solid #CBD5E1; padding: 8px; border-radius: 4px;">
            ||| | | || ||| || ||| |<br/>
            <span style="font-size: 13px; letter-spacing: 1px;">{barkod}</span>
          </div>
        </div>
        """
        html = build_report_html(firma, f"RAF / BARKOD ETİKETİ — {stk['ad']}", f"Kod: {stk['kod']}", govde)
        HtmlReportDialog(f"Barkod Etiketi - {stk['kod']}", html, f"barkod_etiket_{stk['kod']}.pdf", parent=self).exec_()

    def _on_stok_context_menu(self, pos: QtCore.QPoint) -> QtWidgets.QMenu:
        row = self.tbl_stok.rowAt(pos.y())
        if row >= 0:
            self.tbl_stok.selectRow(row)
        menu = QtWidgets.QMenu(self)

        act_incele = menu.addAction("👁 Stok Kartını İncele [F4 / Çift Tık]")
        act_incele.triggered.connect(self.open_inspect_stok_dialog)

        act_duzenle = menu.addAction("✏️ Stok Kartını Değiştir")
        act_duzenle.triggered.connect(self.open_edit_stok_dialog)

        act_git = menu.addAction("🔍 Stok Hareketlerine Git")
        act_git.triggered.connect(lambda: self.tabs.setCurrentIndex(1))

        menu.addSeparator()
        act_depo = menu.addAction("🏢 Depo Durumu (Tüm Depolardaki Envanter Dağılımı) [F7]")
        act_depo.triggered.connect(self.show_depo_durumu_dialog)

        act_seri = menu.addAction("🔢 Seri No / Lot / Parti Takibi [Ctrl+S]")
        act_seri.triggered.connect(self.show_seri_no_takip_dialog)

        act_sayim = menu.addAction("📋 Sayım Fazlası / Eksiği Fişine Git")
        act_sayim.triggered.connect(lambda: self.tabs.setCurrentIndex(4))

        menu.addSeparator()
        act_yeni = menu.addAction("➕ Yeni Stok Kartı Aç [F3]")
        act_yeni.triggered.connect(self.open_new_stok_dialog)

        act_birim = menu.addAction("🔄 Birim Değiştir / Çevrim Katsayıları")
        act_birim.triggered.connect(self.show_birim_degisikligi_dialog)

        menu.addSeparator()
        act_etiket = menu.addAction("🏷️ Raf & Barkod Etiketi Yazdır")
        act_etiket.triggered.connect(self.print_barkod_etiketi)

        act_rapor = menu.addAction("📄 Envanter Raporu Yazdır (PDF) [F8]")
        act_rapor.triggered.connect(self.print_envanter)

        act_csv = menu.addAction("📊 Stok Listesini CSV / Excel'e Aktar")
        act_csv.triggered.connect(lambda: export_table_to_csv(self, self.tbl_stok, "stok_envanter_listesi.csv"))

        menu.addSeparator()
        act_sil = menu.addAction("🗑️ Stok Kartını Sil [Del]")
        act_sil.triggered.connect(self.delete_current_stok)

        if QtWidgets.QApplication.platformName() != "offscreen":
            menu.exec_(self.tbl_stok.viewport().mapToGlobal(pos))
        return menu

    def _on_stok_hareket_context_menu(self, pos: QtCore.QPoint) -> QtWidgets.QMenu:
        row = self.tbl_ekstre.rowAt(pos.y())
        if row >= 0:
            self.tbl_ekstre.selectRow(row)
        menu = QtWidgets.QMenu(self)

        act_print = menu.addAction("🖨️ Stok Ekstresi Yazdır (PDF) [F8]")
        act_print.triggered.connect(self.print_stok_ekstresi)

        menu.addSeparator()
        act_csv = menu.addAction("📊 Hareketleri CSV'ye Aktar")
        act_csv.triggered.connect(lambda: export_table_to_csv(self, self.tbl_ekstre, f"stok_ekstre_{self.txt_kod.text()}.csv"))

        menu.addSeparator()
        act_sil = menu.addAction("🗑️ Seçili Depo Hareketini Sil")
        act_sil.triggered.connect(self.delete_current_stok_hareketi)

        if QtWidgets.QApplication.platformName() != "offscreen":
            menu.exec_(self.tbl_ekstre.viewport().mapToGlobal(pos))
        return menu

    # ------------------------------------------------------------------
    # ZİRVE DEPO YÖNETİMİ, TRANSFER VE SAYIM METOTLARI
    # ------------------------------------------------------------------
    def show_depo_durumu_dialog(self) -> None:
        """[F7] Seçili stok için tüm depolardaki dağılımı açar."""
        if not self.secili_stok_id:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Uyarı", "Lütfen depo durumunu incelemek istediğiniz bir stok kartı seçiniz.")
            return
        dlg = ZirveDepoDurumuDialog(self.repo, self.firma_id, self.secili_stok_id, parent=self)
        dlg.exec_()

    def save_depo_transfer(self) -> None:
        cikis_d = self.cmb_trf_cikis.currentData()
        giris_d = self.cmb_trf_giris.currentData()
        stok_id = self.cmb_trf_stok.currentData()
        miktar = self.spn_trf_miktar.value()
        belge_no = self.txt_trf_belge.text().strip() or "TRF-001"
        tarih = self.dt_trf_tarih.date().toString("yyyy-MM-dd")
        ack = self.txt_trf_ack.text().strip()

        if not stok_id:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Eksik Bilgi", "Lütfen transfer edilecek stok kartını seçiniz.")
            return

        if cikis_d == giris_d:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Hata", "Çıkış deposu ile hedef depo aynı olamaz.")
            return

        try:
            self.repo.save_depo_transfer(
                firma_id=self.firma_id,
                belge_no=belge_no,
                tarih=tarih,
                cikis_depo=cikis_d,
                giris_depo=giris_d,
                stok_id=int(stok_id),
                miktar=miktar,
                aciklama=ack,
            )
            self.txt_trf_ack.clear()
            self.refresh_all()
            self.veri_degisti.emit()
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.information(
                    self,
                    "Transfer Kaydedildi",
                    f"{miktar:.2f} miktar transfer fişi ({cikis_d} -> {giris_d}) başarıyla kaydedildi.",
                )
        except Exception as exc:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Transfer Hatası", str(exc))

    def refresh_depo_transfer(self) -> None:
        rows = self.repo.list_irsaliye_siparis(self.firma_id, belge_kategorisi="DEPO_TRANSFER")
        self.tbl_transfer.setRowCount(len(rows))
        for i, r in enumerate(rows):
            vals = [
                r["tarih"],
                r["belge_no"],
                "DEPOLAR ARASI TRANSFER",
                r.get("depo_kodu", "MERKEZ"),
                r.get("hedef_depo_kodu", ""),
                r.get("aciklama", ""),
                fmt_money(r.get("genel_toplam", 0.0)),
                r.get("durum", "ONAYLANDI"),
            ]
            for c_i, v in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(str(v))
                if c_i == 0:
                    it.setData(QtCore.Qt.UserRole, r["id"])
                if c_i == 6:
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                self.tbl_transfer.setItem(i, c_i, it)

    def _recalc_sayim_fark(self) -> None:
        dp = self.cmb_sym_depo.currentData() if hasattr(self, "cmb_sym_depo") else "MERKEZ"
        stok_id = self.cmb_sym_stok.currentData() if hasattr(self, "cmb_sym_stok") else None
        if not stok_id or not dp:
            self.lbl_sym_kayitli.setText("Kayıtlı Miktar: 0.00")
            self.lbl_sym_fark.setText("Fark: 0.00")
            return

        stk = self.repo.get_stok(int(stok_id), depo_kodu=dp)
        kayitli = float(stk.get("mevcut_miktar", 0.0) or 0.0) if stk else 0.0
        sayim = self.spn_sym_sayim.value()
        fark = round(sayim - kayitli, 2)

        self.lbl_sym_kayitli.setText(f"Kayıtlı Miktar ({dp}): {kayitli:,.2f}")
        if fark > 0:
            self.lbl_sym_fark.setText(f"Fark: +{fark:,.2f} (SAYIM FAZLASI)")
            self.lbl_sym_fark.setStyleSheet("font-weight:bold; color:#15803D; padding:4px;")
        elif fark < 0:
            self.lbl_sym_fark.setText(f"Fark: {fark:,.2f} (SAYIM EKSİĞİ)")
            self.lbl_sym_fark.setStyleSheet("font-weight:bold; color:#B91C1C; padding:4px;")
        else:
            self.lbl_sym_fark.setText("Fark: 0.00 (TAM DENK)")
            self.lbl_sym_fark.setStyleSheet("font-weight:bold; color:#475569; padding:4px;")

    def save_stok_sayim(self) -> None:
        dp = self.cmb_sym_depo.currentData()
        stok_id = self.cmb_sym_stok.currentData()
        sayim_no = self.txt_sym_no.text().strip() or "SYM-001"
        tarih = self.dt_sym_tarih.date().toString("yyyy-MM-dd")
        sayim_mik = self.spn_sym_sayim.value()
        ack = self.txt_sym_ack.text().strip()

        if not stok_id or not dp:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Eksik Bilgi", "Depo ve sayımı yapılan stok seçilmelidir.")
            return

        try:
            res = self.repo.save_stok_sayim_fisi(
                firma_id=self.firma_id,
                sayim_no=sayim_no,
                tarih=tarih,
                depo_kodu=dp,
                stok_id=int(stok_id),
                sayim_miktari=sayim_mik,
                aciklama=ack,
            )
            self.txt_sym_ack.clear()
            self.refresh_all()
            self.veri_degisti.emit()
            fark = res["fark_miktari"]
            durum_msg = (
                f"Sayım Fazlası Fişi (+{fark:.2f}) işlendi."
                if fark > 0
                else f"Sayım Eksiği Fişi ({fark:.2f}) işlendi."
                if fark < 0
                else "Kayıtlı miktar ile sayım tam denk, envanter düzeltmesine gerek kalmadı."
            )
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.information(
                    self,
                    "Sayım Fişi Kaydedildi",
                    f"Sayım fişi kaydedildi.\nKayıtlı: {res['kayitli_miktar']:.2f} | Fiili: {res['sayim_miktari']:.2f}\n{durum_msg}",
                )
        except Exception as exc:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Sayım Hatası", str(exc))

    def refresh_sayim_fisleri(self) -> None:
        flt_dp = self.cmb_flt_depo.currentData() if hasattr(self, "cmb_flt_depo") else "TUMU"
        rows = self.repo.list_stok_sayim_fisleri(self.firma_id, depo_kodu=flt_dp)
        self.tbl_sayim.setRowCount(len(rows))
        for i, r in enumerate(rows):
            fark = float(r["fark_miktari"])
            fark_str = f"+{fark:,.2f}" if fark > 0 else f"{fark:,.2f}"
            vals = [
                r["tarih"],
                r["sayim_no"],
                r["depo_kodu"],
                r["stok_kodu"],
                r["stok_adi"],
                f"{float(r['kayitli_miktar']):,.2f}",
                f"{float(r['sayim_miktari']):,.2f}",
                fark_str,
                r.get("islem_durumu", "ISLENDI"),
            ]
            for c_i, v in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(str(v))
                if c_i == 0:
                    it.setData(QtCore.Qt.UserRole, r["id"])
                if c_i in (5, 6, 7):
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                if c_i == 7:
                    if fark > 0:
                        it.setForeground(QtGui.QColor("#15803D"))
                    elif fark < 0:
                        it.setForeground(QtGui.QColor("#B91C1C"))
                self.tbl_sayim.setItem(i, c_i, it)

    def show_seri_no_takip_dialog(self) -> None:
        """Zirve Ticari/Finansman Seri No - Lot - Detay Takip penceresini açar."""
        dlg = ZirveSeriNoTakipDialog(self.repo, self.firma_id, secili_stok_id=self.secili_stok_id, parent=self)
        if QtWidgets.QApplication.platformName() != "offscreen":
            dlg.exec_()

    def show_birim_degisikligi_dialog(self) -> None:
        """Zirve Ticari/Finansman Stok Modülü Birim Değişikliği ve Çevrim Katsayıları penceresini açar."""
        if not self.secili_stok_id:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Uyarı", "Lütfen birimini değiştirmek istediğiniz bir stok kartı seçiniz.")
            return
        dlg = ZirveStokBirimDegisikligiDialog(self.repo, self.firma_id, self.secili_stok_id, parent=self)
        if QtWidgets.QApplication.platformName() != "offscreen":
            if dlg.exec_() == QtWidgets.QDialog.Accepted:
                self.refresh_all()
                self.veri_degisti.emit()
        else:
            # Test veya headless ortamda doğrudan tetiklenebilmesi için
            self.refresh_all()
            self.veri_degisti.emit()


class ZirveSeriNoTakipDialog(QtWidgets.QDialog):
    """Zirve Ticari/Finansman Programlarında Seri Numarası - Lot - Detay Takip Penceresi.

    Resmi Rehber Kaynağı: https://blog.zirveyazilim.net/zirve-ticari-finansman-programlarinda-seri-no-takibi-nasil-yapilir
    İşlevler:
    - Stok bazlı Seri Numarası ve Lot takibi listeleme
    - Durum Değiştirme ("Arıza Kaydı", "Servis Kaydı", "Onarıldı", "Müşteriye Teslim", "Defolu", "Stokta")
    - Durum Silme
    - Yeni Seri No girişi (Açılış/Devir/Tekil) ve Miktar kadar sıralı seri numarası üretimi
    - Seri No Hareket Geçmişi (Giriş, Çıkış/Satış, Servis/Arıza Durumları)
    - Seri No Dökümü ve Detaylı Rapor (PDF Çıktısı)
    """

    def __init__(
        self,
        repo: Repository,
        firma_id: int,
        secili_stok_id: int | None = None,
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.secili_stok_id = secili_stok_id

        self.setWindowTitle("Pardus Muhasebe — Seri No - Lot - Detay Takip")
        self.resize(1120, 720)

        main_layout = QtWidgets.QVBoxLayout(self)
        main_layout.setContentsMargins(10, 10, 10, 10)
        main_layout.setSpacing(8)

        # Üst Başlık Bannerı
        header_frame = QtWidgets.QFrame()
        header_frame.setStyleSheet(
            "background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0F172A, stop:1 #1E3A8A);"
            "border-radius: 6px; padding: 10px;"
        )
        hf_layout = QtWidgets.QHBoxLayout(header_frame)
        lbl_icon = QtWidgets.QLabel("🏷️")
        lbl_icon.setStyleSheet("font-size: 32px; background: transparent;")
        hf_layout.addWidget(lbl_icon)

        hf_text = QtWidgets.QVBoxLayout()
        lbl_title = QtWidgets.QLabel("Seri No - Lot - Detay Takip & Garanti / Servis Yönetimi")
        lbl_title.setStyleSheet("font-size: 15px; font-weight: bold; color: #FFFFFF; background: transparent;")
        lbl_sub = QtWidgets.QLabel(
            "Elektronik, bilgisayar ve cihazların benzersiz seri numaralarını (IMEI/SN), depo giriş-çıkışlarını, "
            "garanti durumlarını ve 5 farklı servis aşamasını (Arıza, Servis, Onarıldı, Müşteriye Teslim, Defolu) takip ediniz."
        )
        lbl_sub.setWordWrap(True)
        lbl_sub.setStyleSheet("font-size: 11px; color: #CBD5E1; background: transparent;")
        hf_text.addWidget(lbl_title)
        hf_text.addWidget(lbl_sub)
        hf_layout.addLayout(hf_text, 1)

        main_layout.addWidget(header_frame)

        # Filtre ve Arama Çubuğu
        flt_box = QtWidgets.QHBoxLayout()
        flt_box.addWidget(QtWidgets.QLabel("Stok:"))
        self.cmb_stok = QtWidgets.QComboBox()
        self.cmb_stok.addItem("★ Tüm Stoklar (Seri No Takipli)", None)
        self._populate_stok_combo()
        self.cmb_stok.currentIndexChanged.connect(self.refresh_seri_listesi)
        flt_box.addWidget(self.cmb_stok, 1)

        flt_box.addWidget(QtWidgets.QLabel("Durum:"))
        self.cmb_durum = QtWidgets.QComboBox()
        self.cmb_durum.addItem("★ Tümü", "TUMU")
        self.cmb_durum.addItem("📦 Stokta (Satılabilir)", "STOKTA")
        self.cmb_durum.addItem("💵 Satıldı", "SATILDI")
        self.cmb_durum.addItem("⚠️ Arıza Kaydı", "ARIZA")
        self.cmb_durum.addItem("🔧 Servis Kaydı", "SERVIS")
        self.cmb_durum.addItem("✅ Onarıldı", "ONARILDI")
        self.cmb_durum.addItem("🤝 Müşteriye Teslim", "MUSTERIYE_TESLIM")
        self.cmb_durum.addItem("❌ Defolu", "DEFOLU")
        self.cmb_durum.currentIndexChanged.connect(self.refresh_seri_listesi)
        flt_box.addWidget(self.cmb_durum)

        flt_box.addWidget(QtWidgets.QLabel("Depo:"))
        self.cmb_depo = QtWidgets.QComboBox()
        self.cmb_depo.addItem("Tüm Depolar", "TUMU")
        for dp in self.repo.list_depolar(self.firma_id):
            self.cmb_depo.addItem(f"{dp['kod']} - {dp['ad']}", dp["kod"])
        self.cmb_depo.currentIndexChanged.connect(self.refresh_seri_listesi)
        flt_box.addWidget(self.cmb_depo)

        self.txt_ara = QtWidgets.QLineEdit()
        self.txt_ara.setPlaceholderText("Seri no, stok adı/kodu veya cari ara...")
        self.txt_ara.textChanged.connect(self.refresh_seri_listesi)
        flt_box.addWidget(self.txt_ara, 1)

        main_layout.addLayout(flt_box)

        # Sekmeli Yapı: 1. Seri No Takip, 2. Seri No Hareket Geçmişi
        self.tabs = QtWidgets.QTabWidget()
        main_layout.addWidget(self.tabs, 1)

        self._build_tab_seri_takip()
        self._build_tab_hareket_gecmisi()

        # Alt Eylem ve Buton Çubuğu
        bottom_bar = QtWidgets.QHBoxLayout()

        btn_yeni_seri = QtWidgets.QPushButton("➕ Yeni Seri No / Sıralı Seri Üret [F3]")
        btn_yeni_seri.setStyleSheet("font-weight:bold; color:#065F46; background:#ECFDF5; border:1px solid #A7F3D0;")
        btn_yeni_seri.clicked.connect(self._open_yeni_seri_giris_dialog)
        bottom_bar.addWidget(btn_yeni_seri)

        btn_durum = QtWidgets.QPushButton("⚙️ Durum Değiştir (Servis/Arıza/Defolu)")
        btn_durum.setObjectName("PrimaryBtn")
        btn_durum.clicked.connect(self._open_durum_degistir_dialog)
        bottom_bar.addWidget(btn_durum)

        btn_durum_sil = QtWidgets.QPushButton("🗑️ Durum Sil / Kaydı Temizle")
        btn_durum_sil.clicked.connect(self._durum_sil_action)
        bottom_bar.addWidget(btn_durum_sil)

        bottom_bar.addStretch(1)

        btn_rapor = QtWidgets.QPushButton("🖨️ Raporlar: Seri No Dökümü (PDF)")
        btn_rapor.setIcon(self.style().standardIcon(QtWidgets.QStyle.SP_FileDialogContentsView))
        btn_rapor.clicked.connect(self._print_seri_no_dokumu)
        bottom_bar.addWidget(btn_rapor)

        btn_kapat = QtWidgets.QPushButton("Kapat [Esc]")
        btn_kapat.clicked.connect(self.close)
        bottom_bar.addWidget(btn_kapat)

        main_layout.addLayout(bottom_bar)

        self.refresh_seri_listesi()

    def _populate_stok_combo(self) -> None:
        self.cmb_stok.clear()
        self.cmb_stok.addItem("★ Tüm Stoklar (Seri No Takipli)", None)
        stoklar = self.repo.list_stoklar(self.firma_id)
        selected_idx = 0
        for i, s in enumerate(stoklar, start=1):
            ek = " (Seri No Takipli)" if int(s.get("seri_no_kullan", 0)) == 1 else ""
            self.cmb_stok.addItem(f"{s['kod']} - {s['ad']}{ek}", s["id"])
            if self.secili_stok_id and s["id"] == self.secili_stok_id:
                selected_idx = i
        if selected_idx > 0:
            self.cmb_stok.setCurrentIndex(selected_idx)

    # ------------------------------------------------------------------
    # SEKME 1: SERİ NO TAKİP LİSTESİ
    # ------------------------------------------------------------------
    def _build_tab_seri_takip(self) -> None:
        tab = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(tab)
        layout.setContentsMargins(4, 4, 4, 4)

        self.tbl_seri_takip = QtWidgets.QTableWidget(0, 10)
        self.tbl_seri_takip.setHorizontalHeaderLabels(
            [
                "Stok Kodu",
                "Stok Adı",
                "Seri Numarası",
                "Depo",
                "Durumu",
                "Giriş Tarihi",
                "Giriş Evrak / Belge",
                "Çıkış Tarihi",
                "Cari / Alıcı Ünvanı",
                "Servis / Garanti Notu",
            ]
        )
        self.tbl_seri_takip.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_seri_takip.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_seri_takip.setAlternatingRowColors(True)
        self.tbl_seri_takip.verticalHeader().setVisible(False)
        self.tbl_seri_takip.horizontalHeader().setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
        self.tbl_seri_takip.itemSelectionChanged.connect(self._on_seri_selected)
        self.tbl_seri_takip.doubleClicked.connect(lambda: self.tabs.setCurrentIndex(1))
        layout.addWidget(self.tbl_seri_takip, 1)

        self.lbl_ozet = QtWidgets.QLabel("Hazır...")
        self.lbl_ozet.setStyleSheet("background:#F8FAFC; border:1px solid #CBD5E1; padding:6px; font-weight:bold; color:#1E293B;")
        layout.addWidget(self.lbl_ozet)

        self.tabs.addTab(tab, "1. 🏷️ Seri No Takip Listesi")

    # ------------------------------------------------------------------
    # SEKME 2: SERİ NO HAREKET GEÇMİŞİ
    # ------------------------------------------------------------------
    def _build_tab_hareket_gecmisi(self) -> None:
        tab = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(tab)
        layout.setContentsMargins(4, 4, 4, 4)

        self.tbl_hareketler = QtWidgets.QTableWidget(0, 7)
        self.tbl_hareketler.setHorizontalHeaderLabels(
            ["Tarih", "İşlem Türü", "Eski Durum", "Yeni Durum", "Belge Türü", "Evrak No", "Açıklama / Servis Detayı"]
        )
        self.tbl_hareketler.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_hareketler.setAlternatingRowColors(True)
        self.tbl_hareketler.verticalHeader().setVisible(False)
        self.tbl_hareketler.horizontalHeader().setSectionResizeMode(6, QtWidgets.QHeaderView.Stretch)
        layout.addWidget(self.tbl_hareketler, 1)

        self.tabs.addTab(tab, "2. 📜 Seri No Hareket & Servis Geçmişi")

    def _get_secili_seri_id(self) -> int | None:
        r = self.tbl_seri_takip.currentRow()
        if r >= 0 and self.tbl_seri_takip.item(r, 0):
            return self.tbl_seri_takip.item(r, 0).data(QtCore.Qt.UserRole)
        return None

    def _on_seri_selected(self) -> None:
        seri_id = self._get_secili_seri_id()
        if not seri_id:
            self.tbl_hareketler.setRowCount(0)
            return

        hareketler = self.repo.get_seri_no_hareketleri(seri_id)
        self.tbl_hareketler.setRowCount(len(hareketler))
        for i, h in enumerate(hareketler):
            vals = [
                h["tarih"],
                h["islem_turu"],
                h.get("eski_durum", "") or "-",
                h["yeni_durum"],
                h.get("belge_turu", "") or "-",
                h.get("evrak_no", "") or "-",
                h.get("aciklama", "") or "",
            ]
            for c_i, v in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(str(v))
                if c_i == 3:
                    if v == "STOKTA":
                        it.setForeground(QtGui.QColor("#15803D"))
                    elif v in ("ARIZA", "DEFOLU"):
                        it.setForeground(QtGui.QColor("#B91C1C"))
                    elif v in ("SERVIS", "ONARILDI"):
                        it.setForeground(QtGui.QColor("#D97706"))
                self.tbl_hareketler.setItem(i, c_i, it)

    def refresh_seri_listesi(self) -> None:
        stok_id = self.cmb_stok.currentData()
        durum = self.cmb_durum.currentData()
        depo = self.cmb_depo.currentData()
        arama = self.txt_ara.text().strip()

        rows = self.repo.list_stok_seri_nolar(
            self.firma_id,
            stok_id=stok_id,
            durum=durum,
            arama=arama,
            depo_kodu=depo,
        )

        self.tbl_seri_takip.setRowCount(len(rows))
        stokta_sayisi = 0
        satilan_sayisi = 0
        servis_sayisi = 0

        for i, r in enumerate(rows):
            durum_str = r["durum"]
            if durum_str == "STOKTA":
                stokta_sayisi += 1
            elif durum_str == "SATILDI":
                satilan_sayisi += 1
            else:
                servis_sayisi += 1

            vals = [
                r["stok_kodu"],
                r["stok_adi"],
                r["seri_no"],
                r["depo_kodu"],
                durum_str,
                r["giris_tarihi"],
                f"{r.get('giris_belge_turu','')} {r.get('giris_evrak_no','')}".strip(),
                r.get("cikis_tarihi", "") or "-",
                r.get("cari_unvan", "") or "-",
                r.get("servis_notu", "") or "-",
            ]
            for c_i, val in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(str(val))
                if c_i == 0:
                    it.setData(QtCore.Qt.UserRole, r["id"])
                    it.setData(QtCore.Qt.UserRole + 1, r)
                if c_i == 2:
                    it.setFont(QtGui.QFont("DejaVu Sans", 9, QtGui.QFont.Bold))
                    it.setForeground(QtGui.QColor("#1D4ED8"))
                if c_i == 4:
                    it.setFont(QtGui.QFont("DejaVu Sans", 9, QtGui.QFont.Bold))
                    if durum_str == "STOKTA":
                        it.setForeground(QtGui.QColor("#15803D"))
                    elif durum_str == "SATILDI":
                        it.setForeground(QtGui.QColor("#475569"))
                    elif durum_str in ("ARIZA", "DEFOLU"):
                        it.setForeground(QtGui.QColor("#B91C1C"))
                    else:
                        it.setForeground(QtGui.QColor("#D97706"))
                self.tbl_seri_takip.setItem(i, c_i, it)

        self.lbl_ozet.setText(
            f"SERİ NO ENVANTERİ: Toplam {len(rows)} Adet  |  "
            f"📦 Stokta: {stokta_sayisi}  |  "
            f"💵 Satıldı: {satilan_sayisi}  |  "
            f"🔧 Arıza / Servis / Defolu: {servis_sayisi}"
        )

        if len(rows) > 0:
            self.tbl_seri_takip.selectRow(0)
        else:
            self.tbl_hareketler.setRowCount(0)

    # ------------------------------------------------------------------
    # 5 FARKLI SEÇENEK İLE DURUM DEĞİŞTİRME [Arıza/Servis/Onarıldı/Teslim/Defolu]
    # ------------------------------------------------------------------
    def _open_durum_degistir_dialog(self) -> None:
        seri_id = self._get_secili_seri_id()
        if not seri_id:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Seçim Yapılmadı", "Lütfen durumunu değiştirmek istediğiniz seri numarasını seçiniz.")
            return

        # Seçili seri numarası detayları
        r = self.tbl_seri_takip.currentRow()
        data = self.tbl_seri_takip.item(r, 0).data(QtCore.Qt.UserRole + 1)

        dlg = QtWidgets.QDialog(self)
        dlg.setWindowTitle("Pardus Seri No Durum Değiştir")
        dlg.resize(480, 300)
        vl = QtWidgets.QVBoxLayout(dlg)

        fl = QtWidgets.QFormLayout()
        lbl_info = QtWidgets.QLabel(f"<b>Stok:</b> {data['stok_kodu']} - {data['stok_adi']}<br/><b>Seri No:</b> {data['seri_no']}<br/><b>Mevcut Durum:</b> {data['durum']}")
        fl.addRow(lbl_info)

        cmb_yeni_durum = QtWidgets.QComboBox()
        # Zirve blog rehberindeki 5 seçenek + Stokta/Satıldı:
        cmb_yeni_durum.addItem("⚠️ Arıza Kaydı", "ARIZA")
        cmb_yeni_durum.addItem("🔧 Servis Kaydı", "SERVIS")
        cmb_yeni_durum.addItem("✅ Onarıldı", "ONARILDI")
        cmb_yeni_durum.addItem("🤝 Müşteriye Teslim", "MUSTERIYE_TESLIM")
        cmb_yeni_durum.addItem("❌ Defolu", "DEFOLU")
        cmb_yeni_durum.addItem("📦 Stokta (Normal Depo Mevcudu)", "STOKTA")
        fl.addRow("Yeni Durum (*):", cmb_yeni_durum)

        dt_islem = QtWidgets.QDateEdit(QtCore.QDate.currentDate())
        dt_islem.setCalendarPopup(True)
        dt_islem.setDisplayFormat("yyyy-MM-dd")
        fl.addRow("İşlem Tarihi:", dt_islem)

        txt_not = QtWidgets.QLineEdit()
        txt_not.setPlaceholderText("Servis, garanti veya arıza açıklaması giriniz...")
        fl.addRow("Servis / Açıklama Notu:", txt_not)
        vl.addLayout(fl)

        btn_box = QtWidgets.QHBoxLayout()
        btn_kaydet = QtWidgets.QPushButton("💾 Kaydet")
        btn_kaydet.setObjectName("PrimaryBtn")
        btn_iptal = QtWidgets.QPushButton("İptal")
        btn_iptal.clicked.connect(dlg.reject)

        def _do_save():
            yeni_d = cmb_yeni_durum.currentData()
            tarih_str = dt_islem.date().toString("yyyy-MM-dd")
            not_str = txt_not.text().strip()
            self.repo.update_seri_no_durum(
                seri_no_id=seri_id,
                yeni_durum=yeni_d,
                tarih=tarih_str,
                aciklama=f"Durum '{yeni_d}' olarak güncellendi.",
                servis_notu=not_str,
            )
            dlg.accept()

        btn_kaydet.clicked.connect(_do_save)
        btn_box.addStretch(1)
        btn_box.addWidget(btn_iptal)
        btn_box.addWidget(btn_kaydet)
        vl.addLayout(btn_box)

        if dlg.exec_() == QtWidgets.QDialog.Accepted:
            self.refresh_seri_listesi()
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.information(self, "Başarılı", "Seri numarası durumu başarıyla güncellendi.")

    def _durum_sil_action(self) -> None:
        seri_id = self._get_secili_seri_id()
        if not seri_id:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Seçim Yapılmadı", "Lütfen durumunu silmek/sıfırlamak istediğiniz seri numarasını seçiniz.")
            return

        ans = QtWidgets.QMessageBox.Yes
        if QtWidgets.QApplication.platformName() != "offscreen":
            ans = QtWidgets.QMessageBox.question(
                self,
                "Durum Sil",
                "Seçili seri numarasının arıza/servis durumunu silip 'STOKTA' durumuna döndürmek istiyor musunuz?",
            )
        if ans == QtWidgets.QMessageBox.Yes:
            self.repo.update_seri_no_durum(
                seri_no_id=seri_id,
                yeni_durum="STOKTA",
                tarih=date.today().strftime("%Y-%m-%d"),
                aciklama="Durum silindi, stoğa iade edildi.",
                servis_notu="",
            )
            self.refresh_seri_listesi()

    # ------------------------------------------------------------------
    # YENİ SERİ NO GİRİŞİ & SIRALI SERİ NUMARASI ÜRETİMİ
    # ------------------------------------------------------------------
    def _open_yeni_seri_giris_dialog(self) -> None:
        dlg = ZirveYeniSeriNoGirisDialog(self.repo, self.firma_id, secili_stok_id=self.cmb_stok.currentData(), parent=self)
        if dlg.exec_() == QtWidgets.QDialog.Accepted:
            self.refresh_seri_listesi()

    # ------------------------------------------------------------------
    # RESMİ PDF BASKILARI (SERİ NO DÖKÜMÜ VE DETAYLI RAPOR)
    # ------------------------------------------------------------------
    def _print_seri_no_dokumu(self) -> None:
        firma = self.repo.get_firma(self.firma_id) or {}
        stok_id = self.cmb_stok.currentData()
        durum = self.cmb_durum.currentData()
        rows = self.repo.list_stok_seri_nolar(self.firma_id, stok_id=stok_id, durum=durum)

        satirlar_html = []
        for r in rows:
            satirlar_html.append(
                f"<tr><td>{r['stok_kodu']}</td><td>{r['stok_adi']}</td>"
                f"<td style='font-family:monospace; font-weight:bold;'>{r['seri_no']}</td>"
                f"<td>{r['depo_kodu']}</td><td><b>{r['durum']}</b></td>"
                f"<td>{r['giris_tarihi']}</td><td>{r.get('cikis_tarihi','') or '-'}</td>"
                f"<td>{r.get('cari_unvan','') or '-'}</td><td>{r.get('servis_notu','') or '-'}</td></tr>"
            )

        govde = f"""
        <table style="width:100%; border-collapse:collapse; font-size:11px;" border="1" cellpadding="4">
          <tr style="background:#F1F5F9;">
            <th>Stok Kodu</th><th>Stok Adı</th><th>Seri Numarası</th><th>Depo</th><th>Durumu</th>
            <th>Giriş Tarihi</th><th>Çıkış Tarihi</th><th>Cari / Alıcı</th><th>Servis Notu</th>
          </tr>
          {''.join(satirlar_html)}
        </table>
        <p style="font-size:11px; color:#475569; margin-top:8px;">Toplam {len(rows)} adet seri numarası kayıtlıdır.</p>
        """
        html = build_report_html(firma, "SERİ NUMARASI / LOT ENVANTER DÖKÜMÜ", "Zirve Masaüstü Stok Seri No Takip Raporu", govde)
        HtmlReportDialog("Seri No Dökümü", html, "seri_no_envanter_dokumu.pdf", parent=self).exec_()


class ZirveYeniSeriNoGirisDialog(QtWidgets.QDialog):
    """Açılış fişi, Alış Faturası veya Manuel giriş için Seri No Girişi ve 'Miktar Kadar Ekle' sıralı üretici."""

    def __init__(
        self,
        repo: Repository,
        firma_id: int,
        secili_stok_id: int | None = None,
        varsayilan_miktar: int = 1,
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.secili_stok_id = secili_stok_id
        self.eklenen_seri_nolar: list[str] = []

        self.setWindowTitle("Seri Numarası Bilgileri Girişi [Shift+S / Açılış / Fatura]")
        self.resize(620, 480)

        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(8)

        form = QtWidgets.QFormLayout()
        self.cmb_stok = QtWidgets.QComboBox()
        for s in self.repo.list_stoklar(self.firma_id):
            self.cmb_stok.addItem(f"{s['kod']} - {s['ad']}", s["id"])
        if secili_stok_id:
            idx = self.cmb_stok.findData(secili_stok_id)
            if idx >= 0:
                self.cmb_stok.setCurrentIndex(idx)
        form.addRow("Stok Kartı (*):", self.cmb_stok)

        self.cmb_depo = QtWidgets.QComboBox()
        for d in self.repo.list_depolar(self.firma_id):
            self.cmb_depo.addItem(f"{d['kod']} - {d['ad']}", d["kod"])
        form.addRow("Giriş Deposu:", self.cmb_depo)

        self.txt_seri_no = QtWidgets.QLineEdit()
        self.txt_seri_no.setPlaceholderText("Örn: SN-2026-001 veya IMEI...")
        form.addRow("Başlangıç Seri No (*):", self.txt_seri_no)

        self.spn_miktar = QtWidgets.QSpinBox()
        self.spn_miktar.setRange(1, 1000)
        self.spn_miktar.setValue(varsayilan_miktar)
        form.addRow("Eklenecek Miktar:", self.spn_miktar)

        btn_uret = QtWidgets.QPushButton("⚡ Miktar Kadar Ekle (Sıralı Seri No Üret)")
        btn_uret.setStyleSheet("font-weight:bold; color:#1E40AF; background:#EFF6FF; border:1px solid #BFDBFE;")
        btn_uret.clicked.connect(self._generate_sirali_seri_nolar)
        form.addRow("", btn_uret)
        layout.addLayout(form)

        # Üretilen / Girilen Seri Numaraları Listesi
        layout.addWidget(QtWidgets.QLabel("Kaydedilecek Seri Numaraları Listesi:"))
        self.lst_seriler = QtWidgets.QListWidget()
        layout.addWidget(self.lst_seriler, 1)

        btn_box = QtWidgets.QHBoxLayout()
        btn_temizle = QtWidgets.QPushButton("Listeyi Temizle")
        btn_temizle.clicked.connect(self.lst_seriler.clear)
        btn_box.addWidget(btn_temizle)

        btn_box.addStretch(1)
        btn_iptal = QtWidgets.QPushButton("İptal")
        btn_iptal.clicked.connect(self.reject)
        btn_kaydet = QtWidgets.QPushButton("💾 Kaydet / Çık [F2]")
        btn_kaydet.setObjectName("PrimaryBtn")
        btn_kaydet.clicked.connect(self._do_save)
        btn_box.addWidget(btn_iptal)
        btn_box.addWidget(btn_kaydet)
        layout.addLayout(btn_box)

    def _generate_sirali_seri_nolar(self) -> None:
        kok = self.txt_seri_no.text().strip().upper()
        if not kok:
            kok = "SN-2026-"
        adet = self.spn_miktar.value()

        # Rakamla bitiyorsa devam ettir, değilse tire ve sıra ekle
        import re
        m = re.search(r"(\d+)$", kok)
        if m:
            prefix = kok[:m.start()]
            num_str = m.group(1)
            num_len = len(num_str)
            start_num = int(num_str)
            for i in range(adet):
                s_kod = f"{prefix}{start_num + i:0{num_len}d}"
                self.lst_seriler.addItem(s_kod)
        else:
            for i in range(1, adet + 1):
                self.lst_seriler.addItem(f"{kok}-{i:03d}")

    def _do_save(self) -> None:
        stok_id = self.cmb_stok.currentData()
        depo = self.cmb_depo.currentData() or "MERKEZ"
        if not stok_id:
            return

        # Listede hiç eleman yoksa ama kutuda tek seri no yazılmışsa ekle
        if self.lst_seriler.count() == 0 and self.txt_seri_no.text().strip():
            self.lst_seriler.addItem(self.txt_seri_no.text().strip().upper())

        if self.lst_seriler.count() == 0:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Hata", "Lütfen en az bir seri numarası ekleyin.")
            return

        tarih_str = date.today().strftime("%Y-%m-%d")
        for i in range(self.lst_seriler.count()):
            s_val = self.lst_seriler.item(i).text().strip()
            self.repo.save_stok_seri_no_giris(
                firma_id=self.firma_id,
                stok_id=int(stok_id),
                seri_no=s_val,
                tarih=tarih_str,
                depo_kodu=depo,
                belge_turu="MANUEL_GIRIS",
                evrak_no="ACILIS",
                cari_unvan="Açılış / Devir",
            )
            self.eklenen_seri_nolar.append(s_val)

        self.accept()


class ZirveStokBirimDegisikligiDialog(QtWidgets.QDialog):
    """Zirve Ticari / Finansman: Stok Birim Değişikliği ve Çoklu Birim Çevrim Sihirbazı.
    Stok kartında 1. Birim, 2. Birim ve 3. Birim tanımları, katsayıları (*, /)
    ve hareket görmüş stoklar için kontrollü birim dönüştürme penceresi.
    """

    def __init__(
        self,
        repo: Repository,
        firma_id: int,
        stok_id: int,
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.stok_id = stok_id
        self.stok = self.repo.get_stok(stok_id) or {}
        self.hareket_sayisi = self.repo.get_stok_hareket_sayisi(stok_id)

        self.setWindowTitle(f"Stok Birim Değişikliği ve Çevrim Katsayıları — [{self.stok.get('kod')}] {self.stok.get('ad')}")
        self.resize(650, 480)

        vbox = QtWidgets.QVBoxLayout(self)
        vbox.setContentsMargins(14, 14, 14, 14)
        vbox.setSpacing(10)

        # Bilgi ve Durum Kartı
        info_frame = QtWidgets.QFrame()
        info_frame.setStyleSheet(
            "background:#FEF3C7; border:1px solid #F59E0B; border-radius:6px; padding:10px;"
            if self.hareket_sayisi > 0
            else "background:#ECFDF5; border:1px solid #10B981; border-radius:6px; padding:10px;"
        )
        if_l = QtWidgets.QVBoxLayout(info_frame)
        if_l.setSpacing(4)

        lbl_stk_info = QtWidgets.QLabel(
            f"<b>Stok:</b> [{self.stok.get('kod')}] {self.stok.get('ad')}  |  "
            f"<b>Mevcut:</b> {float(self.stok.get('mevcut_miktar', 0.0)):,.2f} {self.stok.get('birim', 'Adet')}"
        )
        lbl_stk_info.setStyleSheet("font-size:12px; font-weight:bold; color:#1E293B;")
        if_l.addWidget(lbl_stk_info)

        if self.hareket_sayisi > 0:
            lbl_uyari = QtWidgets.QLabel(
                f"⚠️ <b>DİKKAT:</b> Bu stoğa ait toplam <b>{self.hareket_sayisi}</b> adet stok hareketi (fatura/irsaliye/depo fişi) bulunmaktadır.<br/>"
                f"Ana birimi değiştirdiğinizde, geçmiş hareketlerin ve fiyatların bozulmaması için dönüşüm katsayısı uygulanacaktır."
            )
            lbl_uyari.setStyleSheet("color:#92400E; font-size:11px;")
        else:
            lbl_uyari = QtWidgets.QLabel(
                "✓ Bu stoğa ait henüz herhangi bir hareket kaydı bulunmamaktadır. Birimleri serbestçe değiştirebilirsiniz."
            )
            lbl_uyari.setStyleSheet("color:#065F46; font-size:11px;")
        lbl_uyari.setWordWrap(True)
        if_l.addWidget(lbl_uyari)
        vbox.addWidget(info_frame)

        # Birimler Grubu
        grp_birimler = QtWidgets.QGroupBox("Stok Birim ve Çevrim Katsayıları (1. Birim, 2. Birim, 3. Birim)")
        fl = QtWidgets.QFormLayout(grp_birimler)
        fl.setSpacing(8)

        # 1. Ana Birim
        self.cmb_b1 = QtWidgets.QComboBox()
        self.cmb_b1.addItems(BIRIMLER)
        b1_curr = self.stok.get("birim", "Adet")
        if self.cmb_b1.findText(b1_curr) >= 0:
            self.cmb_b1.setCurrentIndex(self.cmb_b1.findText(b1_curr))
        fl.addRow("1. Birim (Ana / Baz Birim) (*):", self.cmb_b1)

        # 2. Birim & Katsayı
        self.txt_b2 = QtWidgets.QLineEdit(self.stok.get("birim_2", "") or "")
        self.txt_b2.setPlaceholderText("Örn: Paket")
        self.spn_b2_kat = QtWidgets.QDoubleSpinBox()
        self.spn_b2_kat.setRange(0.0001, 999999.0)
        self.spn_b2_kat.setDecimals(4)
        self.spn_b2_kat.setValue(float(self.stok.get("birim_2_katsayi") or 1.0))
        self.cmb_b2_islem = QtWidgets.QComboBox()
        self.cmb_b2_islem.addItem("* (Çarpı — Örn: 1 Paket = 24 Adet)", "*")
        self.cmb_b2_islem.addItem("/ (Bölü — Örn: 1000 Gr = 1 Kg)", "/")
        idx_op2 = self.cmb_b2_islem.findData(self.stok.get("birim_2_islem") or "*")
        if idx_op2 >= 0:
            self.cmb_b2_islem.setCurrentIndex(idx_op2)

        w_b2 = QtWidgets.QWidget()
        w_b2_l = QtWidgets.QHBoxLayout(w_b2)
        w_b2_l.setContentsMargins(0, 0, 0, 0)
        w_b2_l.addWidget(self.txt_b2, 2)
        w_b2_l.addWidget(QtWidgets.QLabel("Katsayı:"))
        w_b2_l.addWidget(self.spn_b2_kat, 1)
        w_b2_l.addWidget(self.cmb_b2_islem, 2)
        fl.addRow("2. Birim ve Çevrim:", w_b2)

        # 3. Birim & Katsayı
        self.txt_b3 = QtWidgets.QLineEdit(self.stok.get("birim_3", "") or "")
        self.txt_b3.setPlaceholderText("Örn: Koli")
        self.spn_b3_kat = QtWidgets.QDoubleSpinBox()
        self.spn_b3_kat.setRange(0.0001, 999999.0)
        self.spn_b3_kat.setDecimals(4)
        self.spn_b3_kat.setValue(float(self.stok.get("birim_3_katsayi") or 1.0))
        self.cmb_b3_islem = QtWidgets.QComboBox()
        self.cmb_b3_islem.addItem("* (Çarpı — Örn: 1 Koli = 240 Adet)", "*")
        self.cmb_b3_islem.addItem("/ (Bölü)", "/")
        idx_op3 = self.cmb_b3_islem.findData(self.stok.get("birim_3_islem") or "*")
        if idx_op3 >= 0:
            self.cmb_b3_islem.setCurrentIndex(idx_op3)

        w_b3 = QtWidgets.QWidget()
        w_b3_l = QtWidgets.QHBoxLayout(w_b3)
        w_b3_l.setContentsMargins(0, 0, 0, 0)
        w_b3_l.addWidget(self.txt_b3, 2)
        w_b3_l.addWidget(QtWidgets.QLabel("Katsayı:"))
        w_b3_l.addWidget(self.spn_b3_kat, 1)
        w_b3_l.addWidget(self.cmb_b3_islem, 2)
        fl.addRow("3. Birim ve Çevrim:", w_b3)

        # Varsayılan Alış ve Satış Birimi Seçimi (1, 2, 3)
        self.cmb_alis_birim_no = QtWidgets.QComboBox()
        self.cmb_alis_birim_no.addItem("1. Birim (Ana Birim)", 1)
        self.cmb_alis_birim_no.addItem("2. Birim", 2)
        self.cmb_alis_birim_no.addItem("3. Birim", 3)
        idx_ab = self.cmb_alis_birim_no.findData(int(self.stok.get("alis_birimi_no") or 1))
        if idx_ab >= 0:
            self.cmb_alis_birim_no.setCurrentIndex(idx_ab)

        self.cmb_satis_birim_no = QtWidgets.QComboBox()
        self.cmb_satis_birim_no.addItem("1. Birim (Ana Birim)", 1)
        self.cmb_satis_birim_no.addItem("2. Birim", 2)
        self.cmb_satis_birim_no.addItem("3. Birim", 3)
        idx_sb = self.cmb_satis_birim_no.findData(int(self.stok.get("satis_birimi_no") or 1))
        if idx_sb >= 0:
            self.cmb_satis_birim_no.setCurrentIndex(idx_sb)

        w_def = QtWidgets.QWidget()
        w_def_l = QtWidgets.QHBoxLayout(w_def)
        w_def_l.setContentsMargins(0, 0, 0, 0)
        w_def_l.addWidget(QtWidgets.QLabel("Varsayılan Alış:"))
        w_def_l.addWidget(self.cmb_alis_birim_no, 1)
        w_def_l.addWidget(QtWidgets.QLabel("Varsayılan Satış:"))
        w_def_l.addWidget(self.cmb_satis_birim_no, 1)
        fl.addRow("Fatura Varsayılanları:", w_def)

        vbox.addWidget(grp_birimler)

        # Hareketli Stoklar İçin Dönüşüm Seçeneği
        self.grp_donusum = QtWidgets.QGroupBox("Ana Birim Dönüşüm Katsayısı (Hareket Görmüş Stoklar İçin)")
        gl_don = QtWidgets.QHBoxLayout(self.grp_donusum)
        gl_don.addWidget(QtWidgets.QLabel("1 Eski Birim = "))
        self.spn_donusum_kat = QtWidgets.QDoubleSpinBox()
        self.spn_donusum_kat.setRange(0.0001, 999999.0)
        self.spn_donusum_kat.setDecimals(4)
        self.spn_donusum_kat.setValue(1.0)
        gl_don.addWidget(self.spn_donusum_kat)
        self.lbl_yeni_birim_ek = QtWidgets.QLabel(f"Yeni Birim ({b1_curr})")
        gl_don.addWidget(self.lbl_yeni_birim_ek)
        gl_don.addStretch(1)

        self.cmb_b1.currentTextChanged.connect(
            lambda t: self.lbl_yeni_birim_ek.setText(f"Yeni Birim ({t})")
        )
        self.grp_donusum.setVisible(self.hareket_sayisi > 0)
        vbox.addWidget(self.grp_donusum)

        # Butonlar
        btn_box = QtWidgets.QHBoxLayout()
        btn_iptal = QtWidgets.QPushButton("İptal [Esc]")
        btn_iptal.clicked.connect(self.reject)

        btn_kaydet = QtWidgets.QPushButton("💾 Birim Değişikliğini Onayla ve Kaydet [F2]")
        btn_kaydet.setObjectName("PrimaryBtn")
        btn_kaydet.clicked.connect(self._do_save)

        btn_box.addStretch(1)
        btn_box.addWidget(btn_iptal)
        btn_box.addWidget(btn_kaydet)
        vbox.addLayout(btn_box)

    def _do_save(self) -> None:
        yeni_b1 = self.cmb_b1.currentText().strip()
        eski_b1 = str(self.stok.get("birim") or "Adet").strip()
        b2 = self.txt_b2.text().strip()
        b2_kat = self.spn_b2_kat.value()
        b2_islem = self.cmb_b2_islem.currentData() or "*"
        b3 = self.txt_b3.text().strip()
        b3_kat = self.spn_b3_kat.value()
        b3_islem = self.cmb_b3_islem.currentData() or "*"
        ab_no = int(self.cmb_alis_birim_no.currentData() or 1)
        sb_no = int(self.cmb_satis_birim_no.currentData() or 1)

        # Ana birim değişti mi?
        ana_birim_degisti = (yeni_b1 != eski_b1)
        donusum_kat = self.spn_donusum_kat.value()

        if ana_birim_degisti and self.hareket_sayisi > 0:
            ans = QtWidgets.QMessageBox.Yes
            if QtWidgets.QApplication.platformName() != "offscreen":
                ans = QtWidgets.QMessageBox.question(
                    self,
                    "Ana Birim Değişikliği Onayı",
                    f"Bu stoğa ait {self.hareket_sayisi} adet hareket bulunmaktadır.\n\n"
                    f"Ana birim '{eski_b1}' -> '{yeni_b1}' olarak değiştirilecektir.\n"
                    f"Geçmiş hareket miktarları ve birim maliyetleri '1 {eski_b1} = {donusum_kat} {yeni_b1}' "
                    f"katsayısına göre güncellensin mi?",
                )
            if ans != QtWidgets.QMessageBox.Yes:
                return

            self.repo.degistir_stok_ana_birimi(
                stok_id=self.stok_id,
                yeni_birim=yeni_b1,
                cevir_tarihi_hareketler=True,
                donusum_katsayisi=donusum_kat,
            )

        # Çoklu birim ve katsayı alanlarını güncelle
        self.repo.upsert_stok(
            firma_id=self.firma_id,
            kod=self.stok["kod"],
            ad=self.stok["ad"],
            barkod=self.stok.get("barkod", "") or "",
            birim=yeni_b1,
            alis_fiyati=float(self.stok.get("alis_fiyati", 0.0)),
            satis_fiyati=float(self.stok.get("satis_fiyati", 0.0)),
            kdv_orani=float(self.stok.get("kdv_orani", 20.0)),
            kritik_miktar=float(self.stok.get("kritik_miktar", 5.0)),
            depo=self.stok.get("depo", "Merkez Depo") or "Merkez Depo",
            alis_muh_kodu=self.stok.get("alis_muh_kodu", "153.20") or "153.20",
            satis_muh_kodu=self.stok.get("satis_muh_kodu", "600.20") or "600.20",
            stok_id=self.stok_id,
            seri_no_kullan=int(self.stok.get("seri_no_kullan", 0)),
            birim_2=b2,
            birim_2_katsayi=b2_kat,
            birim_2_islem=b2_islem,
            birim_3=b3,
            birim_3_katsayi=b3_kat,
            birim_3_islem=b3_islem,
            satis_birimi_no=sb_no,
            alis_birimi_no=ab_no,
        )

        if QtWidgets.QApplication.platformName() != "offscreen":
            QtWidgets.QMessageBox.information(
                self,
                "Başarılı",
                f"[{self.stok['kod']}] stoğunun birim ve çevrim katsayısı bilgileri güncellendi.",
            )
        self.accept()


