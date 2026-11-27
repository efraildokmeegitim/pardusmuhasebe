"""Logo Tiger 3 Enterprise ve Mikro Jump/Fly v17 için uçtan uca İK ve Bordro (111100) modülü.

İçerik:
  - 3 Sekmeli Personel Sicil Kartı (Ekle / Düzenle: Kimlik, Ücret/SGK/Kanun, Banka/İletişim)
  - 6 Sekmeli Yönetim Ekranı:
      0. Personel Sicil Kartları (Listeleme, Ekle, Düzenle, Sil, Arama)
      1. Aylık Puantaj (31 Günlük Cetvel, Standart Doldurma, Eksik Gün & Fazla Mesai)
      2. Aylık Bordro ve Ücret Pusulası (Tekli / Toplu Tahakkuk, İşveren Maliyeti, Md. 37 PDF Pusula)
      3. İzin ve Avans Yönetimi
      4. Kıdem ve İhbar Tazminatı Hesaplama (Resmi Tavan ve Damga/Gelir Vergisi Kesintileri)
      5. Bordro Mevzuat Parametreleri (2026 Asgari/Tavan, SGK, 5510, İstisnalar, BES)
"""

from __future__ import annotations

import calendar
from datetime import datetime
import html as _html
from typing import Any, Callable

from PyQt5 import QtCore, QtGui, QtPrintSupport, QtWidgets

from zirvepardus.db.repository import Repository, fmt_money
from zirvepardus.ui.erp_forms.erp_ux_helpers import _theme_colors
from zirvepardus.ui.erp_forms.irsaliye_cek_modules import (
    _erp_browser_banner,
    _erp_btn,
    _erp_header,
    _erp_kpi_strip,
    _erp_table_css,
)


_PUANTAJ_KODLARI = [
    ("N", "N • Normal Çalışma"),
    ("H", "H • Hafta Tatili"),
    ("R", "R • Sağlık Raporu"),
    ("Üİ", "Üİ • Ücretli İzin"),
    ("ÜZ", "ÜZ • Ücretsiz İzin"),
    ("RT", "RT • Resmi Tatil"),
]


class ErpPersonelKartDialog(QtWidgets.QDialog):
    """Logo Tiger 3 ve Mikro Jump için 3 sekmeli Personel Sicil Kartı diyalogu (Ekle / Düzenle)."""

    def __init__(
        self,
        repo: Repository,
        firma_id: int,
        profil: str = "LOGO_TIGER",
        parent: QtWidgets.QWidget | None = None,
        personel_id: int | None = None,
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.profil = profil
        self.personel_id = personel_id
        self.saved_personel_id: int | None = None

        is_mikro = profil == "MIKRO"
        hdr_bg, acc_col, _, _ = _theme_colors(profil)
        islem_txt = "Güncelle" if personel_id else "Yeni Kayıt"
        title = (
            f"111100 - Personel Sicil Kartı ({islem_txt})"
            if is_mikro
            else f"PERSONEL SİCİL KARTI ({islem_txt.upper()})"
        )
        hint = "Alt+S Sakla  •  ESC Vazgeç" if is_mikro else "F2 Kaydet  •  ESC Kapat"

        self.setModal(True)
        self.setMinimumWidth(720)
        self.setWindowTitle(title)

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(_erp_header(profil, "111100", title, hint))

        body = QtWidgets.QWidget()
        body.setStyleSheet("background: #F4F6F9;")
        bv = QtWidgets.QVBoxLayout(body)
        bv.setContentsMargins(14, 12, 14, 12)
        bv.setSpacing(10)

        self.tabs = QtWidgets.QTabWidget()
        self.tabs.setStyleSheet(
            "QTabBar::tab { background: #E2E8F0; color: #1E293B; padding: 6px 16px; "
            "font-weight: bold; font-size: 11px; } "
            f"QTabBar::tab:selected {{ background: #FFFFFF; color: {hdr_bg}; border-top: 3px solid {acc_col}; }}"
        )

        # Sekme 0: Kimlik ve Sicil
        t0 = QtWidgets.QWidget()
        f0 = QtWidgets.QGridLayout(t0)
        f0.setContentsMargins(12, 12, 12, 12)
        f0.setSpacing(8)
        self.txt_sicil = QtWidgets.QLineEdit("PER-010")
        self.txt_tc = QtWidgets.QLineEdit("11111111110")
        self.txt_tc.setMaxLength(11)
        self.txt_ad = QtWidgets.QLineEdit()
        self.txt_ad.setPlaceholderText("Adı ve Soyadı...")
        self.txt_gorev = QtWidgets.QLineEdit("Muhasebe Uzmanı")
        self.txt_dep = QtWidgets.QLineEdit("Genel Yönetim")
        self.cmb_medeni = QtWidgets.QComboBox()
        self.cmb_medeni.addItem("Bekar", "BEKAR")
        self.cmb_medeni.addItem("Evli", "EVLI")
        self.spn_cocuk = QtWidgets.QSpinBox()
        self.spn_cocuk.setRange(0, 15)
        self.dt_giris = QtWidgets.QDateEdit(QtCore.QDate.currentDate())
        self.dt_giris.setCalendarPopup(True)
        self.dt_giris.setDisplayFormat("dd.MM.yyyy")
        self.txt_cikis = QtWidgets.QLineEdit()
        self.txt_cikis.setPlaceholderText("YYYY-AA-GG (Çalışıyorsa boş)")
        self.chk_aktif = QtWidgets.QCheckBox("Aktif Personel")
        self.chk_aktif.setChecked(True)

        f0.addWidget(QtWidgets.QLabel("Sicil No:"), 0, 0)
        f0.addWidget(self.txt_sicil, 0, 1)
        f0.addWidget(QtWidgets.QLabel("T.C. Kimlik No:"), 0, 2)
        f0.addWidget(self.txt_tc, 0, 3)
        f0.addWidget(QtWidgets.QLabel("Adı Soyadı:"), 1, 0)
        f0.addWidget(self.txt_ad, 1, 1, 1, 3)
        f0.addWidget(QtWidgets.QLabel("Görevi:"), 2, 0)
        f0.addWidget(self.txt_gorev, 2, 1)
        f0.addWidget(QtWidgets.QLabel("Departman:"), 2, 2)
        f0.addWidget(self.txt_dep, 2, 3)
        f0.addWidget(QtWidgets.QLabel("Medeni Durum:"), 3, 0)
        f0.addWidget(self.cmb_medeni, 3, 1)
        f0.addWidget(QtWidgets.QLabel("Çocuk Sayısı:"), 3, 2)
        f0.addWidget(self.spn_cocuk, 3, 3)
        f0.addWidget(QtWidgets.QLabel("İşe Giriş Tarihi:"), 4, 0)
        f0.addWidget(self.dt_giris, 4, 1)
        f0.addWidget(QtWidgets.QLabel("İşten Çıkış:"), 4, 2)
        f0.addWidget(self.txt_cikis, 4, 3)
        f0.addWidget(self.chk_aktif, 5, 1)
        self.tabs.addTab(t0, "Kimlik ve Sicil")

        # Sekme 1: Ücret ve SGK
        t1 = QtWidgets.QWidget()
        f1 = QtWidgets.QGridLayout(t1)
        f1.setContentsMargins(12, 12, 12, 12)
        f1.setSpacing(8)
        self.spn_brut = QtWidgets.QDoubleSpinBox()
        self.spn_brut.setRange(0.0, 9_999_999.99)
        self.spn_brut.setDecimals(2)
        self.spn_brut.setValue(35000.0)
        self.spn_brut.setSuffix(" ₺")
        self.cmb_ucret_tip = QtWidgets.QComboBox()
        self.cmb_ucret_tip.addItem("Aylık Maktu", "AYLIK")
        self.cmb_ucret_tip.addItem("Günlük Yevmiye", "GUNLUK")
        self.cmb_statu = QtWidgets.QComboBox()
        self.cmb_statu.addItem("Normal (4/a)", "NORMAL")
        self.cmb_statu.addItem("Emekli (SGDP)", "EMEKLI_SGDP")
        self.cmb_kanun = QtWidgets.QComboBox()
        for kod, aciklama in (
            ("05510", "05510 • %5 Hazine İndirimi"),
            ("06111", "06111 • Genç / Kadın İstihdam"),
            ("00000", "00000 • Kanunsuz / Normal"),
        ):
            self.cmb_kanun.addItem(aciklama, kod)
        self.chk_tesvik = QtWidgets.QCheckBox("5510 SGK Hazine Teşviki Uygula")
        self.chk_tesvik.setChecked(True)
        self.cmb_bes = QtWidgets.QComboBox()
        self.cmb_bes.addItem("Evet — Otomatik BES (%3)", "E")
        self.cmb_bes.addItem("Hayır — Muaf / Caymış", "H")
        self.txt_gider_kod = QtWidgets.QLineEdit("770.01")

        f1.addWidget(QtWidgets.QLabel("Brüt Ücret:"), 0, 0)
        f1.addWidget(self.spn_brut, 0, 1)
        f1.addWidget(QtWidgets.QLabel("Ücret Tipi:"), 0, 2)
        f1.addWidget(self.cmb_ucret_tip, 0, 3)
        f1.addWidget(QtWidgets.QLabel("SGK Statüsü:"), 1, 0)
        f1.addWidget(self.cmb_statu, 1, 1)
        f1.addWidget(QtWidgets.QLabel("Kanun / Teşvik No:"), 1, 2)
        f1.addWidget(self.cmb_kanun, 1, 3)
        f1.addWidget(QtWidgets.QLabel("Otomatik BES:"), 2, 0)
        f1.addWidget(self.cmb_bes, 2, 1)
        f1.addWidget(QtWidgets.QLabel("Gider Hesap Kodu:"), 2, 2)
        f1.addWidget(self.txt_gider_kod, 2, 3)
        f1.addWidget(self.chk_tesvik, 3, 1, 1, 3)
        self.tabs.addTab(t1, "Ücret ve SGK")

        # Sekme 2: Banka ve İletişim
        t2 = QtWidgets.QWidget()
        f2 = QtWidgets.QGridLayout(t2)
        f2.setContentsMargins(12, 12, 12, 12)
        f2.setSpacing(8)
        self.txt_banka = QtWidgets.QLineEdit("ZİRAAT BANKASI")
        self.txt_iban = QtWidgets.QLineEdit()
        self.txt_iban.setPlaceholderText("TR00 0000 0000 0000 0000 0000 00")
        self.txt_tel = QtWidgets.QLineEdit()
        self.txt_email = QtWidgets.QLineEdit()
        self.txt_adres = QtWidgets.QLineEdit()

        f2.addWidget(QtWidgets.QLabel("Banka Adı:"), 0, 0)
        f2.addWidget(self.txt_banka, 0, 1)
        f2.addWidget(QtWidgets.QLabel("IBAN:"), 0, 2)
        f2.addWidget(self.txt_iban, 0, 3)
        f2.addWidget(QtWidgets.QLabel("Telefon:"), 1, 0)
        f2.addWidget(self.txt_tel, 1, 1)
        f2.addWidget(QtWidgets.QLabel("E-posta:"), 1, 2)
        f2.addWidget(self.txt_email, 1, 3)
        f2.addWidget(QtWidgets.QLabel("Adres:"), 2, 0)
        f2.addWidget(self.txt_adres, 2, 1, 1, 3)
        self.tabs.addTab(t2, "Banka ve İletişim")

        bv.addWidget(self.tabs, 1)

        act = QtWidgets.QHBoxLayout()
        act.addStretch(1)
        btn_save = _erp_btn("Alt+S • Sakla" if is_mikro else "Kaydet [F2]", profil, accent=True)
        btn_cancel = _erp_btn("ESC • Vazgeç" if is_mikro else "Vazgeç [Esc]", profil)
        btn_save.clicked.connect(self._on_save)
        btn_cancel.clicked.connect(self.reject)
        act.addWidget(btn_save)
        act.addWidget(btn_cancel)
        bv.addLayout(act)
        root.addWidget(body, 1)

        QtWidgets.QShortcut(QtGui.QKeySequence("F2"), self, self._on_save)
        QtWidgets.QShortcut(QtGui.QKeySequence("Alt+S"), self, self._on_save)
        QtWidgets.QShortcut(QtGui.QKeySequence("Escape"), self, self.reject)

        if self.personel_id:
            self._load_existing()

    def _load_existing(self) -> None:
        p = self.repo.get_personel(int(self.personel_id or 0))
        if not p:
            return
        self.txt_sicil.setText(str(p.get("sicil_no") or ""))
        self.txt_tc.setText(str(p.get("tc_no") or ""))
        self.txt_ad.setText(str(p.get("ad_soyad") or ""))
        self.txt_gorev.setText(str(p.get("gorevi") or ""))
        self.txt_dep.setText(str(p.get("departman") or ""))
        idx_med = self.cmb_medeni.findData(str(p.get("medeni_durum") or "BEKAR"))
        if idx_med >= 0:
            self.cmb_medeni.setCurrentIndex(idx_med)
        self.spn_cocuk.setValue(int(p.get("cocuk_sayisi") or 0))
        d_g = QtCore.QDate.fromString(str(p.get("ise_giris_tarihi") or ""), "yyyy-MM-dd")
        if d_g.isValid():
            self.dt_giris.setDate(d_g)
        self.txt_cikis.setText(str(p.get("isten_cikis_tarihi") or ""))
        self.chk_aktif.setChecked(bool(int(p.get("aktif") if p.get("aktif") is not None else 1)))

        self.spn_brut.setValue(float(p.get("brut_ucret") or 0.0))
        for cmb, val in (
            (self.cmb_ucret_tip, p.get("ucret_tipi")),
            (self.cmb_statu, p.get("sgk_statu")),
            (self.cmb_kanun, p.get("kanun_no")),
            (self.cmb_bes, p.get("otomatik_bes")),
        ):
            idx = cmb.findData(str(val or ""))
            if idx >= 0:
                cmb.setCurrentIndex(idx)
        self.chk_tesvik.setChecked(bool(int(p.get("tesvik_5510") if p.get("tesvik_5510") is not None else 1)))
        self.txt_gider_kod.setText(str(p.get("gider_hesap_kodu") or "770.01"))

        self.txt_banka.setText(str(p.get("banka_adi") or ""))
        self.txt_iban.setText(str(p.get("iban") or ""))
        self.txt_tel.setText(str(p.get("telefon") or ""))
        self.txt_email.setText(str(p.get("email") or ""))
        self.txt_adres.setText(str(p.get("adres") or ""))

    def _on_save(self) -> None:
        ad = self.txt_ad.text().strip()
        if not ad:
            QtWidgets.QMessageBox.warning(self, "Uyarı", "Personel adı soyadı zorunludur.")
            return
        try:
            self.saved_personel_id = self.repo.upsert_personel(
                self.firma_id,
                sicil_no=self.txt_sicil.text().strip() or "PER-NEW",
                tc_no=self.txt_tc.text().strip() or "11111111110",
                ad_soyad=ad,
                gorevi=self.txt_gorev.text().strip() or "Personel",
                ise_giris_tarihi=self.dt_giris.date().toString("yyyy-MM-dd"),
                brut_ucret=float(self.spn_brut.value()),
                medeni_durum=str(self.cmb_medeni.currentData() or "BEKAR"),
                cocuk_sayisi=int(self.spn_cocuk.value()),
                departman=self.txt_dep.text().strip() or "Genel Yönetim",
                sgk_statu=str(self.cmb_statu.currentData() or "NORMAL"),
                tesvik_5510=1 if self.chk_tesvik.isChecked() else 0,
                isten_cikis_tarihi=self.txt_cikis.text().strip(),
                ucret_tipi=str(self.cmb_ucret_tip.currentData() or "AYLIK"),
                banka_adi=self.txt_banka.text().strip(),
                iban=self.txt_iban.text().strip(),
                telefon=self.txt_tel.text().strip(),
                email=self.txt_email.text().strip(),
                adres=self.txt_adres.text().strip(),
                gider_hesap_kodu=self.txt_gider_kod.text().strip() or "770.01",
                kanun_no=str(self.cmb_kanun.currentData() or "05510"),
                otomatik_bes=str(self.cmb_bes.currentData() or "E"),
                aktif=1 if self.chk_aktif.isChecked() else 0,
            )
        except Exception as exc:
            QtWidgets.QMessageBox.warning(self, "Hata", str(exc))
            return
        self.accept()


def export_ucret_pusulasi_pdf(
    bordro: dict[str, Any],
    personel: dict[str, Any] | None = None,
    firma_info: dict[str, Any] | None = None,
    profil: str = "LOGO_TIGER",
    parent: QtWidgets.QWidget | None = None,
    file_path: str | None = None,
) -> str | None:
    """4857 Sayılı İş Kanunu Md. 37 uyarınca resmi Ücret Hesap Pusulası PDF çıktısı üretir."""
    target = file_path
    if not target:
        sicil = str(bordro.get("sicil_no") or "personel")
        donem = f"{int(bordro.get('donem_ay', 1)):02d}_{int(bordro.get('donem_yil', 2026))}"
        selected, _ = QtWidgets.QFileDialog.getSaveFileName(
            parent,
            "Ücret Hesap Pusulası PDF Kaydet",
            f"ucret_pusulasi_{sicil}_{donem}.pdf",
            "PDF Dosyası (*.pdf);;Tüm Dosyalar (*)",
        )
        if not selected:
            return None
        target = selected if selected.lower().endswith(".pdf") else f"{selected}.pdf"

    hdr_bg, acc_col, _, light_bg = _theme_colors(profil)
    f = firma_info or {}
    p = personel or bordro
    unvan = _html.escape(str(f.get("unvan") or "ZİRVE PARDUS ERP"))
    vkn = _html.escape(str(f.get("vergi_no") or f.get("tc_kimlik_no") or "-"))
    sgk_isyeri = _html.escape(str(f.get("sgk_sicil_no") or "-"))
    donem_str = f"{int(bordro.get('donem_ay', 1)):02d}/{int(bordro.get('donem_yil', 2026))}"

    ad_soyad = _html.escape(str(bordro.get("ad_soyad") or p.get("ad_soyad") or ""))
    sicil_no = _html.escape(str(bordro.get("sicil_no") or p.get("sicil_no") or ""))
    tc_no = _html.escape(str(bordro.get("tc_no") or p.get("tc_no") or ""))
    gorev = _html.escape(str(bordro.get("gorevi") or p.get("gorevi") or "-"))
    iban = _html.escape(str(bordro.get("iban") or p.get("iban") or "-"))
    kanun = _html.escape(str(bordro.get("kanun_no") or p.get("kanun_no") or "05510"))
    tarih_str = datetime.now().strftime("%d.%m.%Y %H:%M")

    brut = float(bordro.get("brut_kazanc") or 0.0)
    mesai_tut = float(bordro.get("mesai_ucreti") or 0.0)
    ek_kazanc = float(bordro.get("ek_kazanc") or 0.0)
    normal_kazanc = max(0.0, round(brut - mesai_tut - ek_kazanc, 2))
    sgk_isci = float(bordro.get("sgk_isci_payi") or 0.0)
    iss_isci = float(bordro.get("issizlik_isci_payi") or 0.0)
    gv_od = float(bordro.get("odenecek_gv") or 0.0)
    dv_od = float(bordro.get("odenecek_dv") or 0.0)
    avans = float(bordro.get("kesinti_avans") or 0.0)
    bes = float(bordro.get("kesinti_bes") or 0.0)
    icra = float(bordro.get("kesinti_icra") or 0.0)
    kes_tot = float(bordro.get("kesintiler_toplami") or 0.0)
    net_odenen = float(bordro.get("net_odenen") or 0.0)
    isv_sgk = float(bordro.get("sgk_isveren_payi") or 0.0) + float(bordro.get("issizlik_isveren_payi") or 0.0)
    isv_mal = float(bordro.get("toplam_isveren_maliyeti") or 0.0)

    kaz_rows = [
        ("Normal Günlük / Aylık Hak Ediş", f"{int(bordro.get('normal_gun') or bordro.get('prim_gun') or 30)} Gün", fmt_money(normal_kazanc)),
        ("Fazla Mesai Kazancı", f"{float(bordro.get('mesai_saat', 0.0)):.1f} Saat", fmt_money(mesai_tut)),
        ("Ek Ödeme / Prim / Sosyal Yardım", "-", fmt_money(ek_kazanc)),
        ("BRÜT KAZANÇ TOPLAMI", f"{int(bordro.get('prim_gun', 30))} Gün", fmt_money(brut)),
    ]
    kes_rows = [
        ("SGK İşçi Payı (%14)", fmt_money(sgk_isci)),
        ("İşsizlik Sigortası İşçi (%1)", fmt_money(iss_isci)),
        ("Ödenecek Gelir Vergisi (Asg. Üc. İst. Sonrası)", fmt_money(gv_od)),
        ("Ödenecek Damga Vergisi (Asg. Üc. İst. Sonrası)", fmt_money(dv_od)),
        ("Avans / BES / İcra Kesintileri", fmt_money(round(avans + bes + icra, 2))),
        ("YASAL VE DİĞER KESİNTİLER TOPLAMI", fmt_money(kes_tot)),
    ]

    kaz_html = "".join(
        f'<tr style="background:{"#F1F5F9" if i == len(kaz_rows) - 1 else "#FFFFFF"};'
        f'font-weight:{"bold" if i == len(kaz_rows) - 1 else "normal"};">'
        f"<td>{_html.escape(k)}</td><td align='right'>{_html.escape(g)}</td><td align='right'>{t} ₺</td></tr>"
        for i, (k, g, t) in enumerate(kaz_rows)
    )
    kes_html = "".join(
        f'<tr style="background:{"#F1F5F9" if i == len(kes_rows) - 1 else "#FFFFFF"};'
        f'font-weight:{"bold" if i == len(kes_rows) - 1 else "normal"};">'
        f"<td>{_html.escape(k)}</td><td align='right'>{t} ₺</td></tr>"
        for i, (k, t) in enumerate(kes_rows)
    )

    html_doc = f"""
    <html><head><meta charset="utf-8" />
    <style>
      body {{ font-family: 'DejaVu Sans', sans-serif; font-size: 8.5pt; color: #0F172A; }}
      .hdr {{ border-bottom: 3px solid {acc_col}; padding-bottom: 6px; margin-bottom: 10px; }}
      .ttl {{ font-size: 13pt; font-weight: bold; color: {hdr_bg}; }}
      .meta {{ font-size: 8.5pt; color: #475569; margin-top: 2px; }}
      table.box {{ width: 100%; border-collapse: collapse; margin-bottom: 10px; }}
      table.box th {{ background: {hdr_bg}; color: #FFFFFF; padding: 5px 7px; border: 1px solid #334155; text-align: left; font-size: 8.5pt; }}
      table.box td {{ padding: 4px 7px; border: 1px solid #CBD5E1; font-size: 8pt; }}
    </style></head><body>
      <div class="hdr">
        <div class="ttl">{unvan} — ÜCRET HESAP PUSULASI (4857 Md. 37)</div>
        <div class="meta">Dönem: {donem_str} &nbsp;|&nbsp; VKN: {vkn} &nbsp;|&nbsp; SGK Sicil: {sgk_isyeri} &nbsp;|&nbsp; Tarih: {tarih_str}</div>
      </div>

      <table class="box" width="100%">
        <tr><th colspan="4">PERSONEL KİMLİK VE SİCİL BİLGİLERİ</th></tr>
        <tr>
          <td><b>Adı Soyadı:</b> {ad_soyad}</td>
          <td><b>Sicil No:</b> {sicil_no}</td>
          <td><b>T.C. Kimlik:</b> {tc_no}</td>
          <td><b>Kanun No:</b> {kanun}</td>
        </tr>
        <tr>
          <td><b>Görevi:</b> {gorev}</td>
          <td><b>Prim Gün:</b> {int(bordro.get('prim_gun', 30))} Gün</td>
          <td colspan="2"><b>Banka / IBAN:</b> {iban}</td>
        </tr>
      </table>

      <table width="100%" cellspacing="0" cellpadding="0"><tr>
        <td width="49%" valign="top" style="padding-right:6px;">
          <table class="box" width="100%">
            <tr><th>KAZANÇ KALEMLERİ</th><th style="text-align:right;">Gün/Saat</th><th style="text-align:right;">Tutar</th></tr>
            {kaz_html}
          </table>
        </td>
        <td width="2%"></td>
        <td width="49%" valign="top" style="padding-left:6px;">
          <table class="box" width="100%">
            <tr><th>KESİNTİ KALEMLERİ</th><th style="text-align:right;">Tutar</th></tr>
            {kes_html}
          </table>
        </td>
      </tr></table>

      <table class="box" width="100%">
        <tr style="background:{light_bg};">
          <td width="34%"><b>GV Matrahı (Kümülatif):</b> {fmt_money(bordro.get('gelir_vergisi_matrahi', 0.0))} ₺ ({fmt_money(bordro.get('kumulatif_gv_matrahi', 0.0))} ₺)</td>
          <td width="33%"><b>SGK İşveren + İşs. Payı:</b> {fmt_money(isv_sgk)} ₺ (Toplam Maliyet: {fmt_money(isv_mal)} ₺)</td>
          <td width="33%" style="background:{hdr_bg};color:#FFFFFF;font-size:10pt;font-weight:bold;text-align:right;">
            NET ÖDENEN: {fmt_money(net_odenen)} ₺
          </td>
        </tr>
      </table>

      <table width="100%" cellspacing="0" cellpadding="6" style="margin-top:12px;">
        <tr>
          <td width="50%" style="border:1px solid #CBD5E1;padding:8px 12px;">
            <div style="font-size:7.5pt;color:#475569;font-weight:bold;">İŞVEREN / SMMM ONAY</div>
            <div style="font-size:9pt;font-weight:bold;margin-top:4px;">{unvan}</div>
            <div style="font-size:7.5pt;color:#64748B;margin-top:16px;">Tarih / Kaşe / İmza</div>
          </td>
          <td width="50%" style="border:1px solid #CBD5E1;padding:8px 12px;">
            <div style="font-size:7.5pt;color:#475569;font-weight:bold;">PERSONEL (YUKARIDAKİ HAK EDİŞİ TESLİM ALDIM)</div>
            <div style="font-size:9pt;font-weight:bold;margin-top:4px;">{ad_soyad}</div>
            <div style="font-size:7.5pt;color:#64748B;margin-top:16px;">Tarih / İmza</div>
          </td>
        </tr>
      </table>
    </body></html>
    """

    printer = QtPrintSupport.QPrinter(QtPrintSupport.QPrinter.HighResolution)
    printer.setPageSize(QtPrintSupport.QPrinter.A4)
    printer.setOrientation(QtPrintSupport.QPrinter.Landscape)
    printer.setOutputFormat(QtPrintSupport.QPrinter.PdfFormat)
    printer.setOutputFileName(str(target))
    doc = QtGui.QTextDocument()
    doc.setHtml(html_doc)
    doc.print_(printer)
    return str(target)


class ErpPersonelBordroWidget(QtWidgets.QWidget):
    """Logo Tiger 3 ve Mikro Jump için uçtan uca 6 sekmeli İK, Puantaj, Bordro ve Tazminat modülü."""

    veri_degisti = QtCore.pyqtSignal()

    def __init__(
        self,
        repo: Repository,
        firma_id: int,
        close_cb: Callable[[], None],
        profil: str = "LOGO_TIGER",
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.close_cb = close_cb
        self.profil = profil
        self.is_mikro = profil == "MIKRO"
        hdr_bg, acc_col, _, light_bg = _theme_colors(profil)
        self._hdr_bg = hdr_bg
        self._acc_col = acc_col
        self._light_bg = light_bg

        firma = self.repo.get_firma(self.firma_id) or {}
        yil = int(firma.get("donem_yili") or QtCore.QDate.currentDate().year())
        ay = int(QtCore.QDate.currentDate().month())
        mevcut_b = self.repo.list_bordrolar(self.firma_id, donem_yil=yil)
        if mevcut_b:
            ay = max(int(b.get("donem_ay") or ay) for b in mevcut_b)

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(8)

        self.txt_ara = QtWidgets.QLineEdit()
        self.txt_ara.setPlaceholderText("Sicil, T.C. veya ad soyad ara...")
        self.txt_ara.setMinimumWidth(220)
        self.txt_ara.textChanged.connect(self.refresh_all)
        root.addWidget(_erp_browser_banner(profil, "111100", "Personel Sicil, Puantaj, Bordro, İzin ve Tazminat Merkezi", self.txt_ara))

        kpi_row, self._per_kpi = _erp_kpi_strip(
            [
                ("personel", "AKTİF PERSONEL", self._hdr_bg),
                ("brut", "DÖNEM BRÜT ÜCRET", self._acc_col),
                ("sgk_vergi", "SGK + VERGİ KESİNTİSİ", "#0F766E"),
                ("net", "TOPLAM NET ÖDENEN", "#1D4ED8"),
            ]
        )
        root.addLayout(kpi_row)

        self.tabs = QtWidgets.QTabWidget()
        self.tabs.setStyleSheet(
            "QTabBar::tab { background: #E2E8F0; color: #1E293B; padding: 7px 14px; "
            "font-weight: bold; font-size: 11px; min-width: 120px; } "
            f"QTabBar::tab:selected {{ background: #FFFFFF; color: {hdr_bg}; border-top: 3px solid {acc_col}; }}"
        )

        self.tabs.addTab(self._build_personel_tab(), "Personel Sicil Kartları")
        self.tabs.addTab(self._build_puantaj_tab(yil, ay), "Aylık Puantaj (31 Gün)")
        self.tabs.addTab(self._build_bordro_tab(yil, ay), "Aylık Bordro ve Pusula")
        self.tabs.addTab(self._build_izin_avans_tab(), "İzin ve Avans")
        self.tabs.addTab(self._build_tazminat_tab(), "Kıdem ve İhbar Tazminatı")
        self.tabs.addTab(self._build_parametre_tab(yil), "Bordro Parametreleri")
        root.addWidget(self.tabs, 1)

        self.lbl_ozet = QtWidgets.QLabel("Personel ve bordro özetleri yükleniyor...")
        self.lbl_ozet.setStyleSheet(
            f"background: {light_bg}; border: 1px solid #CBD5E1; border-left: 4px solid {acc_col}; "
            f"padding: 6px 12px; font-weight: bold; font-size: 11px; color: {hdr_bg};"
        )
        root.addWidget(self.lbl_ozet)

        act = QtWidgets.QHBoxLayout()
        btn_yeni = _erp_btn("F4 • Yeni Personel" if self.is_mikro else "Yeni Personel [Ins]", profil, accent=True)
        btn_duzenle = _erp_btn("Değiştir [F2]", profil)
        btn_toplu = _erp_btn("Toplu Bordro Hesapla", profil)
        btn_pusula = _erp_btn("Ücret Pusulası (PDF)", profil)
        btn_pdf = _erp_btn("PDF / Yazdır [Ctrl+P]", profil)
        btn_csv = _erp_btn("Excel / CSV [Ctrl+E]", profil)
        btn_yenile = _erp_btn("Yenile [F5]", profil)
        btn_kapat = _erp_btn("ESC • Çıkış" if self.is_mikro else "Kapat [Esc]", profil)

        btn_yeni.clicked.connect(self._new_personel)
        btn_duzenle.clicked.connect(self._edit_selected_personel)
        btn_toplu.clicked.connect(self.toplu_bordro_hesapla)
        btn_pusula.clicked.connect(lambda: self.export_ucret_pusulasi())
        btn_pdf.clicked.connect(lambda: self.export_pdf())
        btn_csv.clicked.connect(lambda: self.export_csv())
        btn_yenile.clicked.connect(self.refresh_all)
        btn_kapat.clicked.connect(self.close_cb)

        for b in (btn_yeni, btn_duzenle, btn_toplu, btn_pusula, btn_pdf, btn_csv, btn_yenile):
            act.addWidget(b)
        act.addStretch(1)
        act.addWidget(btn_kapat)
        root.addLayout(act)

        QtWidgets.QShortcut(QtGui.QKeySequence("F5"), self, self.refresh_all)
        QtWidgets.QShortcut(QtGui.QKeySequence("F2"), self, self._edit_selected_personel)
        QtWidgets.QShortcut(QtGui.QKeySequence("Ctrl+P"), self, self.export_pdf)
        QtWidgets.QShortcut(QtGui.QKeySequence("Ctrl+E"), self, self.export_csv)
        QtWidgets.QShortcut(QtGui.QKeySequence("Escape"), self, self.close_cb)
        self.refresh_all()

    # --- Sekme Oluşturucular ---

    def _build_personel_tab(self) -> QtWidgets.QWidget:
        w = QtWidgets.QWidget()
        v = QtWidgets.QVBoxLayout(w)
        v.setContentsMargins(6, 8, 6, 6)
        v.setSpacing(6)

        self.tbl_personel = QtWidgets.QTableWidget(0, 8)
        self.tbl_personel.setHorizontalHeaderLabels(
            ["Sicil No", "T.C. No", "Ad Soyad", "Görevi", "Departman", "İşe Giriş", "Kanun No", "Brüt Ücret"]
        )
        self.tbl_personel.setStyleSheet(_erp_table_css(self.profil))
        self.tbl_personel.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_personel.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_personel.setAlternatingRowColors(True)
        self.tbl_personel.verticalHeader().setVisible(False)
        phh = self.tbl_personel.horizontalHeader()
        phh.setSectionResizeMode(2, QtWidgets.QHeaderView.Stretch)
        self.tbl_personel.setColumnWidth(0, 90)
        self.tbl_personel.setColumnWidth(1, 110)
        self.tbl_personel.setColumnWidth(3, 175)
        self.tbl_personel.setColumnWidth(4, 130)
        self.tbl_personel.setColumnWidth(5, 95)
        self.tbl_personel.setColumnWidth(6, 75)
        self.tbl_personel.setColumnWidth(7, 115)
        self.tbl_personel.doubleClicked.connect(self._edit_selected_personel)
        v.addWidget(self.tbl_personel, 1)

        bar = QtWidgets.QHBoxLayout()
        btn_del = _erp_btn("Seçili Personeli Sil", self.profil)
        btn_tek = _erp_btn("Seçili Personel İçin Tekil Bordro Hesapla", self.profil)
        btn_del.clicked.connect(self._delete_selected_personel)
        btn_tek.clicked.connect(self._hesapla_secili)
        bar.addWidget(btn_tek)
        bar.addWidget(btn_del)
        bar.addStretch(1)
        v.addLayout(bar)
        return w

    def _build_puantaj_tab(self, yil: int, ay: int) -> QtWidgets.QWidget:
        w = QtWidgets.QWidget()
        v = QtWidgets.QVBoxLayout(w)
        v.setContentsMargins(6, 8, 6, 6)
        v.setSpacing(6)

        bar = QtWidgets.QHBoxLayout()
        bar.addWidget(QtWidgets.QLabel("Personel:"))
        self.cmb_puan_per = QtWidgets.QComboBox()
        self.cmb_puan_per.setMinimumWidth(240)
        self.cmb_puan_per.currentIndexChanged.connect(self.refresh_puantaj)
        bar.addWidget(self.cmb_puan_per)

        bar.addWidget(QtWidgets.QLabel("Ay / Yıl:"))
        self.cmb_puan_ay = QtWidgets.QComboBox()
        for a in range(1, 13):
            self.cmb_puan_ay.addItem(f"{a:02d}. Ay", a)
        self.cmb_puan_ay.setCurrentIndex(max(0, ay - 1))
        self.cmb_puan_ay.currentIndexChanged.connect(self.refresh_puantaj)
        bar.addWidget(self.cmb_puan_ay)

        self.spn_puan_yil = QtWidgets.QSpinBox()
        self.spn_puan_yil.setRange(2000, 2100)
        self.spn_puan_yil.setValue(yil)
        self.spn_puan_yil.valueChanged.connect(self.refresh_puantaj)
        bar.addWidget(self.spn_puan_yil)

        bar.addWidget(QtWidgets.QLabel("Fazla Mesai (Saat):"))
        self.spn_puan_mesai = QtWidgets.QDoubleSpinBox()
        self.spn_puan_mesai.setRange(0.0, 200.0)
        self.spn_puan_mesai.setDecimals(1)
        bar.addWidget(self.spn_puan_mesai)

        btn_std = _erp_btn("Standart 30 Gün Doldur", self.profil)
        btn_kaydet = _erp_btn("Puantajı Kaydet", self.profil, accent=True)
        btn_std.clicked.connect(self._fill_standard_puantaj)
        btn_kaydet.clicked.connect(self.save_puantaj)
        bar.addWidget(btn_std)
        bar.addWidget(btn_kaydet)
        v.addLayout(bar)

        self.tbl_puantaj = QtWidgets.QTableWidget(0, 4)
        self.tbl_puantaj.setHorizontalHeaderLabels(["Gün", "Haftanın Günü", "Puantaj Kodu", "Açıklama"])
        self.tbl_puantaj.setStyleSheet(_erp_table_css(self.profil))
        self.tbl_puantaj.verticalHeader().setVisible(False)
        self.tbl_puantaj.horizontalHeader().setSectionResizeMode(3, QtWidgets.QHeaderView.Stretch)
        self.tbl_puantaj.setColumnWidth(0, 75)
        self.tbl_puantaj.setColumnWidth(1, 145)
        self.tbl_puantaj.setColumnWidth(2, 220)
        v.addWidget(self.tbl_puantaj, 1)

        self.lbl_puan_ozet = QtWidgets.QLabel("Puantaj özeti yükleniyor...")
        self.lbl_puan_ozet.setStyleSheet(
            f"background: {self._light_bg}; border: 1px solid #CBD5E1; border-left: 4px solid {self._acc_col}; "
            f"padding: 5px 10px; font-weight: bold; color: {self._hdr_bg};"
        )
        v.addWidget(self.lbl_puan_ozet)
        return w

    def _build_bordro_tab(self, yil: int, ay: int) -> QtWidgets.QWidget:
        w = QtWidgets.QWidget()
        v = QtWidgets.QVBoxLayout(w)
        v.setContentsMargins(6, 8, 6, 6)
        v.setSpacing(6)

        b_flt = QtWidgets.QHBoxLayout()
        b_flt.addWidget(QtWidgets.QLabel("Dönem Ay:"))
        self.cmb_ay = QtWidgets.QComboBox()
        for a in range(1, 13):
            self.cmb_ay.addItem(f"{a:02d}. Ay", a)
        self.cmb_ay.setCurrentIndex(max(0, ay - 1))
        self.cmb_ay.currentIndexChanged.connect(self.refresh_bordrolar)
        b_flt.addWidget(self.cmb_ay)

        b_flt.addWidget(QtWidgets.QLabel("Yıl:"))
        self.spn_yil = QtWidgets.QSpinBox()
        self.spn_yil.setRange(2000, 2100)
        self.spn_yil.setValue(yil)
        self.spn_yil.valueChanged.connect(self.refresh_bordrolar)
        b_flt.addWidget(self.spn_yil)

        btn_sil_b = _erp_btn("Seçili Bordroyu Sil", self.profil)
        btn_sil_b.clicked.connect(self._delete_selected_bordro)
        b_flt.addStretch(1)
        b_flt.addWidget(btn_sil_b)
        v.addLayout(b_flt)

        self.tbl_bordro = QtWidgets.QTableWidget(0, 9)
        self.tbl_bordro.setHorizontalHeaderLabels(
            [
                "Sicil No",
                "Ad Soyad",
                "Dönem",
                "Prim Gün",
                "Brüt Kazanç",
                "SGK İşçi",
                "Gelir+Damga V.",
                "Net Ödenen",
                "İşveren Maliyeti",
            ]
        )
        self.tbl_bordro.setStyleSheet(_erp_table_css(self.profil))
        self.tbl_bordro.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_bordro.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_bordro.setAlternatingRowColors(True)
        self.tbl_bordro.verticalHeader().setVisible(False)
        bhh = self.tbl_bordro.horizontalHeader()
        bhh.setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
        for col_idx, width in ((0, 85), (2, 70), (3, 72), (4, 110), (5, 100), (6, 115), (7, 115), (8, 120)):
            self.tbl_bordro.setColumnWidth(col_idx, width)
        self.tbl_bordro.doubleClicked.connect(lambda: self.export_ucret_pusulasi())
        v.addWidget(self.tbl_bordro, 1)
        return w

    def _build_izin_avans_tab(self) -> QtWidgets.QWidget:
        w = QtWidgets.QWidget()
        v = QtWidgets.QVBoxLayout(w)
        v.setContentsMargins(6, 8, 6, 6)
        v.setSpacing(6)

        splitter = QtWidgets.QSplitter(QtCore.Qt.Horizontal)

        # Sol: İzinler
        w_izin = QtWidgets.QWidget()
        vi = QtWidgets.QVBoxLayout(w_izin)
        vi.setContentsMargins(0, 0, 4, 0)
        hi = QtWidgets.QHBoxLayout()
        hi.addWidget(QtWidgets.QLabel("<b>İzin Kayıtları</b>"))
        btn_izin_ekle = _erp_btn("+ Yeni İzin", self.profil, accent=True)
        btn_izin_sil = _erp_btn("Sil", self.profil)
        btn_izin_ekle.clicked.connect(self._add_izin_dialog)
        btn_izin_sil.clicked.connect(self._delete_selected_izin)
        hi.addStretch(1)
        hi.addWidget(btn_izin_ekle)
        hi.addWidget(btn_izin_sil)
        vi.addLayout(hi)

        self.tbl_izin = QtWidgets.QTableWidget(0, 6)
        self.tbl_izin.setHorizontalHeaderLabels(["Personel", "İzin Türü", "Başlangıç", "Bitiş", "Gün", "Açıklama"])
        self.tbl_izin.setStyleSheet(_erp_table_css(self.profil))
        self.tbl_izin.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_izin.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_izin.verticalHeader().setVisible(False)
        self.tbl_izin.horizontalHeader().setSectionResizeMode(5, QtWidgets.QHeaderView.Stretch)
        vi.addWidget(self.tbl_izin, 1)
        splitter.addWidget(w_izin)

        # Sağ: Avanslar
        w_av = QtWidgets.QWidget()
        va = QtWidgets.QVBoxLayout(w_av)
        va.setContentsMargins(4, 0, 0, 0)
        ha = QtWidgets.QHBoxLayout()
        ha.addWidget(QtWidgets.QLabel("<b>Personel Avans Kayıtları</b>"))
        btn_av_ekle = _erp_btn("+ Yeni Avans", self.profil, accent=True)
        btn_av_sil = _erp_btn("Sil", self.profil)
        btn_av_ekle.clicked.connect(self._add_avans_dialog)
        btn_av_sil.clicked.connect(self._delete_selected_avans)
        ha.addStretch(1)
        ha.addWidget(btn_av_ekle)
        ha.addWidget(btn_av_sil)
        va.addLayout(ha)

        self.tbl_avans = QtWidgets.QTableWidget(0, 6)
        self.tbl_avans.setHorizontalHeaderLabels(["Personel", "Tarih", "Dönem", "Tutar (TL)", "Ödeme", "Açıklama"])
        self.tbl_avans.setStyleSheet(_erp_table_css(self.profil))
        self.tbl_avans.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_avans.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_avans.verticalHeader().setVisible(False)
        self.tbl_avans.horizontalHeader().setSectionResizeMode(5, QtWidgets.QHeaderView.Stretch)
        va.addWidget(self.tbl_avans, 1)
        splitter.addWidget(w_av)

        splitter.setSizes([500, 500])
        v.addWidget(splitter, 1)
        return w

    def _build_tazminat_tab(self) -> QtWidgets.QWidget:
        w = QtWidgets.QWidget()
        v = QtWidgets.QVBoxLayout(w)
        v.setContentsMargins(6, 8, 6, 6)
        v.setSpacing(8)

        bar = QtWidgets.QHBoxLayout()
        bar.addWidget(QtWidgets.QLabel("Personel:"))
        self.cmb_taz_per = QtWidgets.QComboBox()
        self.cmb_taz_per.setMinimumWidth(220)
        bar.addWidget(self.cmb_taz_per)

        bar.addWidget(QtWidgets.QLabel("Çıkış Tarihi:"))
        self.dt_taz_cikis = QtWidgets.QDateEdit(QtCore.QDate.currentDate())
        self.dt_taz_cikis.setCalendarPopup(True)
        self.dt_taz_cikis.setDisplayFormat("dd.MM.yyyy")
        bar.addWidget(self.dt_taz_cikis)

        bar.addWidget(QtWidgets.QLabel("Fesih Nedeni:"))
        self.cmb_taz_neden = QtWidgets.QComboBox()
        for lbl, kod in (
            ("İşveren Feshi (Kıdem + İhbar)", "ISVEREN_FESHI"),
            ("Emeklilik (Sadece Kıdem)", "EMEKLILIK"),
            ("İstifa (Hak Yok)", "ISTIFA"),
            ("Evlilik — Kadın İşçi 1 Yıl", "EVLILIK"),
            ("Askerlik (Sadece Kıdem)", "ASKERLIK"),
        ):
            self.cmb_taz_neden.addItem(lbl, kod)
        bar.addWidget(self.cmb_taz_neden)

        bar.addWidget(QtWidgets.QLabel("Ek Yol/Yemek:"))
        self.spn_taz_ek = QtWidgets.QDoubleSpinBox()
        self.spn_taz_ek.setRange(0.0, 999_999.99)
        self.spn_taz_ek.setDecimals(2)
        self.spn_taz_ek.setSuffix(" ₺")
        bar.addWidget(self.spn_taz_ek)

        btn_calc = _erp_btn("Tazminat Hesapla", self.profil, accent=True)
        btn_calc.clicked.connect(self.hesapla_tazminat)
        bar.addWidget(btn_calc)
        v.addLayout(bar)

        self.tbl_tazminat = QtWidgets.QTableWidget(0, 2)
        self.tbl_tazminat.setHorizontalHeaderLabels(["Kıdem & İhbar Tazminatı Kalemi", "Değer / Tutar"])
        self.tbl_tazminat.setStyleSheet(_erp_table_css(self.profil))
        self.tbl_tazminat.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_tazminat.verticalHeader().setVisible(False)
        self.tbl_tazminat.horizontalHeader().setSectionResizeMode(0, QtWidgets.QHeaderView.Stretch)
        self.tbl_tazminat.setColumnWidth(1, 220)
        v.addWidget(self.tbl_tazminat, 1)
        return w

    def _build_parametre_tab(self, yil: int) -> QtWidgets.QWidget:
        w = QtWidgets.QWidget()
        v = QtWidgets.QVBoxLayout(w)
        v.setContentsMargins(10, 10, 10, 10)
        v.setSpacing(10)

        grp = QtWidgets.QGroupBox(f"{yil} Yılı Yasal SGK, Vergi İstisnası ve Mesai Parametreleri")
        grp.setStyleSheet(
            f"QGroupBox {{ background: #FFFFFF; border: 1px solid #CBD5E1; border-radius: 4px; "
            f"margin-top: 8px; padding-top: 12px; font-weight: bold; color: {self._hdr_bg}; }}"
        )
        grid = QtWidgets.QGridLayout(grp)
        grid.setContentsMargins(14, 14, 14, 14)
        grid.setSpacing(8)

        self.spn_par_yil = QtWidgets.QSpinBox()
        self.spn_par_yil.setRange(2020, 2100)
        self.spn_par_yil.setValue(yil)
        self.spn_par_yil.valueChanged.connect(self.refresh_parametreler)

        def _dbl(lo: float, hi: float, dec: int = 2) -> QtWidgets.QDoubleSpinBox:
            sp = QtWidgets.QDoubleSpinBox()
            sp.setRange(lo, hi)
            sp.setDecimals(dec)
            return sp

        self.spn_taban = _dbl(0.0, 9_999_999.99)
        self.spn_tavan = _dbl(0.0, 99_999_999.99)
        self.spn_sgk_isci = _dbl(0.0, 50.0)
        self.spn_iss_isci = _dbl(0.0, 20.0)
        self.spn_sgk_isv = _dbl(0.0, 50.0)
        self.spn_ind_5510 = _dbl(0.0, 20.0)
        self.spn_iss_isv = _dbl(0.0, 20.0)
        self.spn_dv_oran = _dbl(0.0, 1.0, dec=5)
        self.spn_bes_oran = _dbl(0.0, 20.0)
        self.spn_yemek_ist = _dbl(0.0, 5000.0)
        self.spn_yol_ist = _dbl(0.0, 5000.0)

        fields = [
            ("Parametre Yılı:", self.spn_par_yil, "Asgari Ücret Brüt (Taban):", self.spn_taban),
            ("SGK Tavan Ücret:", self.spn_tavan, "Damga Vergisi Oranı:", self.spn_dv_oran),
            ("SGK İşçi Payı (%):", self.spn_sgk_isci, "İşsizlik İşçi (%):", self.spn_iss_isci),
            ("SGK İşveren Payı (%):", self.spn_sgk_isv, "5510 Hazine İndirimi (%):", self.spn_ind_5510),
            ("İşsizlik İşveren (%):", self.spn_iss_isv, "Otomatik BES (%):", self.spn_bes_oran),
            ("Günlük Yemek İstisnası (₺):", self.spn_yemek_ist, "Günlük Yol İstisnası (₺):", self.spn_yol_ist),
        ]
        for row_idx, (l1, w1, l2, w2) in enumerate(fields):
            grid.addWidget(QtWidgets.QLabel(l1), row_idx, 0)
            grid.addWidget(w1, row_idx, 1)
            grid.addWidget(QtWidgets.QLabel(l2), row_idx, 2)
            grid.addWidget(w2, row_idx, 3)

        v.addWidget(grp)
        btn_save_p = _erp_btn("Parametreleri Kaydet", self.profil, accent=True)
        btn_save_p.clicked.connect(self.save_parametreler)
        hb = QtWidgets.QHBoxLayout()
        hb.addWidget(btn_save_p)
        hb.addStretch(1)
        v.addLayout(hb)
        v.addStretch(1)
        return w

    # --- İş Mantığı ve Veri Yenileme ---

    def _new_personel(self) -> None:
        dlg = ErpPersonelKartDialog(self.repo, self.firma_id, profil=self.profil, parent=self)
        if dlg.exec_() == QtWidgets.QDialog.Accepted:
            self.refresh_all()
            self.veri_degisti.emit()

    def _edit_selected_personel(self) -> None:
        r = self.tbl_personel.currentRow()
        if r < 0 or not self.tbl_personel.item(r, 0):
            return
        pid = self.tbl_personel.item(r, 0).data(QtCore.Qt.UserRole)
        if not pid:
            return
        dlg = ErpPersonelKartDialog(self.repo, self.firma_id, profil=self.profil, parent=self, personel_id=int(pid))
        if dlg.exec_() == QtWidgets.QDialog.Accepted:
            self.refresh_all()
            self.veri_degisti.emit()

    def _delete_selected_personel(self) -> None:
        r = self.tbl_personel.currentRow()
        if r < 0 or not self.tbl_personel.item(r, 0):
            return
        pid = self.tbl_personel.item(r, 0).data(QtCore.Qt.UserRole)
        if pid:
            self.repo.delete_personel(int(pid))
            self.refresh_all()
            self.veri_degisti.emit()

    def _hesapla_secili(self) -> None:
        r = self.tbl_personel.currentRow()
        if r < 0 or not self.tbl_personel.item(r, 0):
            if self.tbl_personel.rowCount() == 0:
                return
            r = 0
        pid = int(self.tbl_personel.item(r, 0).data(QtCore.Qt.UserRole))
        ay = int(self.cmb_ay.currentData())
        yil = int(self.spn_yil.value())
        try:
            self.repo.hesapla_ve_kaydet_bordro(self.firma_id, pid, donem_ay=ay, donem_yil=yil, izin_mesai_avans_kullan=True)
        except Exception as exc:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Uyarı", str(exc))
            return
        self.refresh_bordrolar()
        self.tabs.setCurrentIndex(2)
        self.veri_degisti.emit()

    def toplu_bordro_hesapla(self) -> int:
        ay = int(self.cmb_ay.currentData())
        yil = int(self.spn_yil.value())
        pers = [p for p in self.repo.list_personeller(self.firma_id) if int(p.get("aktif") or 1) == 1]
        count = 0
        for p in pers:
            self.repo.hesapla_ve_kaydet_bordro(
                self.firma_id,
                int(p["id"]),
                donem_ay=ay,
                donem_yil=yil,
                izin_mesai_avans_kullan=True,
            )
            count += 1
        self.refresh_bordrolar()
        self.tabs.setCurrentIndex(2)
        self.veri_degisti.emit()
        if QtWidgets.QApplication.platformName() != "offscreen":
            QtWidgets.QMessageBox.information(self, "Toplu Bordro Tamam", f"{ay:02d}/{yil} dönemi için {count} personelin bordrosu hesaplandı.")
        return count

    def _delete_selected_bordro(self) -> None:
        r = self.tbl_bordro.currentRow()
        if r < 0 or not self.tbl_bordro.item(r, 0):
            return
        bid = self.tbl_bordro.item(r, 0).data(QtCore.Qt.UserRole)
        if bid:
            self.repo.delete_bordro(int(bid))
            self.refresh_bordrolar()
            self.veri_degisti.emit()

    def _fill_standard_puantaj(self) -> None:
        ay = int(self.cmb_puan_ay.currentData())
        yil = int(self.spn_puan_yil.value())
        gun_map = self.repo.build_default_puantaj_gun_map(yil, ay)
        self._populate_puantaj_table(gun_map, yil, ay)

    def _populate_puantaj_table(self, gun_map: dict[str, str], yil: int, ay: int) -> None:
        gun_say = calendar.monthrange(yil, ay)[1]
        gun_adlari = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"]
        self.tbl_puantaj.setRowCount(gun_say)
        for g in range(1, gun_say + 1):
            r = g - 1
            tarih = QtCore.QDate(yil, ay, g)
            hafta_gun = gun_adlari[tarih.dayOfWeek() - 1]
            kod = str(gun_map.get(str(g), "H" if tarih.dayOfWeek() == 7 else "N"))
            self.tbl_puantaj.setItem(r, 0, QtWidgets.QTableWidgetItem(f"{g:02d}.{ay:02d}"))
            self.tbl_puantaj.setItem(r, 1, QtWidgets.QTableWidgetItem(hafta_gun))
            cmb = QtWidgets.QComboBox()
            for pk_kod, pk_lbl in _PUANTAJ_KODLARI:
                cmb.addItem(pk_lbl, pk_kod)
            idx = cmb.findData(kod)
            if idx >= 0:
                cmb.setCurrentIndex(idx)
            self.tbl_puantaj.setCellWidget(r, 2, cmb)
            self.tbl_puantaj.setItem(r, 3, QtWidgets.QTableWidgetItem("Hafta Tatili" if kod == "H" else "Fiili Çalışma"))
        ozet = self.repo.ozetle_puantaj(gun_map, yil, ay)
        self.lbl_puan_ozet.setText(
            f"Dönem ({ay:02d}/{yil})  |  Normal: {ozet.get('normal_gun', 0)}  |  "
            f"Hafta Tatili: {ozet.get('hafta_tatili_gun', 0)}  |  Rapor/Ücretsiz: {ozet.get('eksik_gun', 0)}  |  "
            f"Prim Gün: {ozet.get('prim_gun', 30)}"
        )

    def refresh_puantaj(self) -> None:
        pid = self.cmb_puan_per.currentData()
        if not pid:
            self.tbl_puantaj.setRowCount(0)
            return
        ay = int(self.cmb_puan_ay.currentData())
        yil = int(self.spn_puan_yil.value())
        data = self.repo.get_personel_puantaj(self.firma_id, int(pid), yil, ay)
        self.spn_puan_mesai.blockSignals(True)
        self.spn_puan_mesai.setValue(float(data.get("fazla_mesai_saat") or 0.0))
        self.spn_puan_mesai.blockSignals(False)
        self._populate_puantaj_table(data.get("gun_map") or {}, yil, ay)

    def save_puantaj(self) -> int | None:
        pid = self.cmb_puan_per.currentData()
        if not pid:
            return None
        ay = int(self.cmb_puan_ay.currentData())
        yil = int(self.spn_puan_yil.value())
        gun_map: dict[str, str] = {}
        for r in range(self.tbl_puantaj.rowCount()):
            cmb = self.tbl_puantaj.cellWidget(r, 2)
            kod = str(cmb.currentData() or "N") if isinstance(cmb, QtWidgets.QComboBox) else "N"
            gun_map[str(r + 1)] = kod
        rec_id = self.repo.save_personel_puantaj(
            self.firma_id,
            int(pid),
            yil,
            ay,
            gun_map,
            fazla_mesai_saat=float(self.spn_puan_mesai.value()),
        )
        ozet = self.repo.ozetle_puantaj(gun_map, yil, ay)
        self.lbl_puan_ozet.setText(
            f"Kaydedildi ({ay:02d}/{yil})  |  Normal: {ozet.get('normal_gun', 0)}  |  "
            f"Hafta Tatili: {ozet.get('hafta_tatili_gun', 0)}  |  Eksik: {ozet.get('eksik_gun', 0)}  |  "
            f"Prim Gün: {ozet.get('prim_gun', 30)}"
        )
        return rec_id

    def _add_izin_dialog(self) -> None:
        pers = self.repo.list_personeller(self.firma_id)
        if not pers:
            return
        dlg = QtWidgets.QDialog(self)
        dlg.setWindowTitle("Yeni Personel İzin Kaydı")
        fl = QtWidgets.QFormLayout(dlg)
        cmb_p = QtWidgets.QComboBox()
        for p in pers:
            cmb_p.addItem(f"[{p['sicil_no']}] {p['ad_soyad']}", int(p["id"]))
        cmb_t = QtWidgets.QComboBox()
        for t in ("YILLIK_IZIN", "MAZERET", "RAPOR", "UCRETSIZ_IZIN"):
            cmb_t.addItem(t, t)
        dt_b = QtWidgets.QDateEdit(QtCore.QDate.currentDate())
        dt_b.setCalendarPopup(True)
        dt_b.setDisplayFormat("yyyy-MM-dd")
        dt_s = QtWidgets.QDateEdit(QtCore.QDate.currentDate())
        dt_s.setCalendarPopup(True)
        dt_s.setDisplayFormat("yyyy-MM-dd")
        spn_g = QtWidgets.QSpinBox()
        spn_g.setRange(1, 365)
        txt_a = QtWidgets.QLineEdit("Yıllık İzin")
        fl.addRow("Personel:", cmb_p)
        fl.addRow("İzin Türü:", cmb_t)
        fl.addRow("Başlangıç:", dt_b)
        fl.addRow("Bitiş:", dt_s)
        fl.addRow("Gün Sayısı:", spn_g)
        fl.addRow("Açıklama:", txt_a)
        bb = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel)
        bb.accepted.connect(dlg.accept)
        bb.rejected.connect(dlg.reject)
        fl.addRow(bb)
        if dlg.exec_() == QtWidgets.QDialog.Accepted:
            tur = str(cmb_t.currentData())
            self.repo.save_izin(
                self.firma_id,
                int(cmb_p.currentData()),
                tur,
                dt_b.date().toString("yyyy-MM-dd"),
                dt_s.date().toString("yyyy-MM-dd"),
                gun_sayisi=int(spn_g.value()),
                ucretli_mi=0 if tur in ("UCRETSIZ_IZIN", "RAPOR") else 1,
                aciklama=txt_a.text(),
            )
            self.refresh_izin_avans()

    def _add_avans_dialog(self) -> None:
        pers = self.repo.list_personeller(self.firma_id)
        if not pers:
            return
        dlg = QtWidgets.QDialog(self)
        dlg.setWindowTitle("Yeni Personel Avans Kaydı")
        fl = QtWidgets.QFormLayout(dlg)
        cmb_p = QtWidgets.QComboBox()
        for p in pers:
            cmb_p.addItem(f"[{p['sicil_no']}] {p['ad_soyad']}", int(p["id"]))
        spn_tut = QtWidgets.QDoubleSpinBox()
        spn_tut.setRange(1.0, 9_999_999.99)
        spn_tut.setDecimals(2)
        spn_tut.setValue(2500.0)
        cmb_od = QtWidgets.QComboBox()
        for o in ("BANKA", "KASA"):
            cmb_od.addItem(o, o)
        txt_a = QtWidgets.QLineEdit("Maaş Avansı")
        fl.addRow("Personel:", cmb_p)
        fl.addRow("Avans Tutarı (₺):", spn_tut)
        fl.addRow("Ödeme Kanalı:", cmb_od)
        fl.addRow("Açıklama:", txt_a)
        bb = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel)
        bb.accepted.connect(dlg.accept)
        bb.rejected.connect(dlg.reject)
        fl.addRow(bb)
        if dlg.exec_() == QtWidgets.QDialog.Accepted:
            ay = int(self.cmb_ay.currentData())
            yil = int(self.spn_yil.value())
            self.repo.save_avans(
                self.firma_id,
                int(cmb_p.currentData()),
                yil,
                ay,
                QtCore.QDate.currentDate().toString("yyyy-MM-dd"),
                float(spn_tut.value()),
                odeme_sekli=str(cmb_od.currentData()),
                aciklama=txt_a.text(),
            )
            self.refresh_izin_avans()

    def _delete_selected_izin(self) -> None:
        r = self.tbl_izin.currentRow()
        if r >= 0 and self.tbl_izin.item(r, 0):
            iid = self.tbl_izin.item(r, 0).data(QtCore.Qt.UserRole)
            if iid:
                self.repo.delete_izin(self.firma_id, int(iid))
                self.refresh_izin_avans()

    def _delete_selected_avans(self) -> None:
        r = self.tbl_avans.currentRow()
        if r >= 0 and self.tbl_avans.item(r, 0):
            aid = self.tbl_avans.item(r, 0).data(QtCore.Qt.UserRole)
            if aid:
                self.repo.delete_avans(self.firma_id, int(aid))
                self.refresh_izin_avans()

    def refresh_izin_avans(self) -> None:
        izinler = self.repo.list_izinler(self.firma_id)
        self.tbl_izin.setRowCount(len(izinler))
        for i, iz in enumerate(izinler):
            vals = [
                f"{iz.get('sicil_no', '')} • {iz.get('ad_soyad', '')}",
                str(iz.get("izin_tipi") or ""),
                str(iz.get("baslangic_tarihi") or ""),
                str(iz.get("bitis_tarihi") or ""),
                str(iz.get("gun_sayisi") or 0),
                str(iz.get("aciklama") or ""),
            ]
            for j, v in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(v)
                if j == 0:
                    it.setData(QtCore.Qt.UserRole, int(iz["id"]))
                if j == 4:
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                self.tbl_izin.setItem(i, j, it)

        avanslar = self.repo.list_avanslar(self.firma_id)
        self.tbl_avans.setRowCount(len(avanslar))
        for i, av in enumerate(avanslar):
            vals = [
                f"{av.get('sicil_no', '')} • {av.get('ad_soyad', '')}",
                str(av.get("avans_tarihi") or ""),
                f"{int(av.get('donem_ay', 1)):02d}/{int(av.get('donem_yil', 2026))}",
                fmt_money(av.get("avans_tutari") or 0.0),
                str(av.get("odeme_sekli") or ""),
                str(av.get("aciklama") or ""),
            ]
            for j, v in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(v)
                if j == 0:
                    it.setData(QtCore.Qt.UserRole, int(av["id"]))
                if j == 3:
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                self.tbl_avans.setItem(i, j, it)

    def hesapla_tazminat(self) -> dict[str, Any] | None:
        pid = self.cmb_taz_per.currentData()
        if not pid:
            return None
        res = self.repo.hesapla_kidem_ihbar_tazminati(
            int(pid),
            cikis_tarihi=self.dt_taz_cikis.date().toString("yyyy-MM-dd"),
            fesih_nedeni=str(self.cmb_taz_neden.currentData() or "ISVEREN_FESHI"),
            yol_yemek_ek=float(self.spn_taz_ek.value()),
        )
        rows = [
            ("Personel", f"[{res.get('sicil_no', '')}] {res.get('ad_soyad', '')}"),
            ("İşe Giriş / İşten Çıkış", f"{res.get('ise_giris_tarihi', '')} → {res.get('cikis_tarihi', '')}"),
            ("Toplam Hizmet Süresi", f"{res.get('hizmet_metni', '')} ({res.get('toplam_hizmet_gun', 0)} gün)"),
            ("Giydirilmiş Brüt Ücret", f"{fmt_money(res.get('giydirilmis_brut', 0.0))} ₺"),
            ("Kıdeme Esas Ücret (Tavan Kontrollü)", f"{fmt_money(res.get('kideme_esas_ucret', 0.0))} ₺"),
            ("Brüt Kıdem Tazminatı", f"{fmt_money(res.get('brut_kidem', 0.0))} ₺"),
            ("Kıdem Damga Vergisi (-)", f"-{fmt_money(res.get('kidem_dv', 0.0))} ₺"),
            ("Net Kıdem Tazminatı", f"{fmt_money(res.get('net_kidem', 0.0))} ₺"),
            ("İhbar Süresi (Hafta / Gün)", f"{res.get('ihbar_hafta', 0)} Hafta ({res.get('ihbar_gun', 0)} Gün)"),
            ("Brüt İhbar Tazminatı", f"{fmt_money(res.get('brut_ihbar', 0.0))} ₺"),
            ("İhbar Gelir + Damga Vergisi (-)", f"-{fmt_money(float(res.get('ihbar_gv', 0.0)) + float(res.get('ihbar_dv', 0.0)))} ₺"),
            ("Net İhbar Tazminatı", f"{fmt_money(res.get('net_ihbar', 0.0))} ₺"),
            ("TOPLAM NET TAZMİNAT", f"{fmt_money(res.get('toplam_net_tazminat', 0.0))} ₺"),
        ]
        bold_font = QtGui.QFont()
        bold_font.setBold(True)
        tot_bg = QtGui.QColor(self._hdr_bg)
        tot_fg = QtGui.QColor("#FFFFFF")
        soft_bg = QtGui.QColor(self._light_bg)

        self.tbl_tazminat.setRowCount(len(rows))
        for i, (ad, val) in enumerate(rows):
            it0 = QtWidgets.QTableWidgetItem(ad)
            it1 = QtWidgets.QTableWidgetItem(val)
            it1.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
            if i == len(rows) - 1:
                for it in (it0, it1):
                    it.setFont(bold_font)
                    it.setBackground(tot_bg)
                    it.setForeground(tot_fg)
            elif ad in ("Net Kıdem Tazminatı", "Net İhbar Tazminatı"):
                for it in (it0, it1):
                    it.setFont(bold_font)
                    it.setBackground(soft_bg)
            self.tbl_tazminat.setItem(i, 0, it0)
            self.tbl_tazminat.setItem(i, 1, it1)
        return res

    def refresh_parametreler(self) -> None:
        yil = int(self.spn_par_yil.value())
        p = self.repo.get_bordro_parametreleri(self.firma_id, yil=yil)
        mapping = [
            (self.spn_taban, "taban_ucret"),
            (self.spn_tavan, "tavan_ucret"),
            (self.spn_sgk_isci, "sgk_isci_orani"),
            (self.spn_iss_isci, "issizlik_isci_orani"),
            (self.spn_sgk_isv, "sgk_isveren_orani"),
            (self.spn_ind_5510, "sgk_5510_indirim_orani"),
            (self.spn_iss_isv, "issizlik_isveren_orani"),
            (self.spn_dv_oran, "damga_vergisi_orani"),
            (self.spn_bes_oran, "otomatik_bes_orani"),
            (self.spn_yemek_ist, "yemek_istisnasi_gunluk"),
            (self.spn_yol_ist, "yol_istisnasi_gunluk"),
        ]
        for sp, key in mapping:
            sp.blockSignals(True)
            sp.setValue(float(p.get(key) or 0.0))
            sp.blockSignals(False)

    def save_parametreler(self) -> int:
        yil = int(self.spn_par_yil.value())
        rec_id = self.repo.save_bordro_parametreleri(
            self.firma_id,
            yil=yil,
            taban_ucret=float(self.spn_taban.value()),
            tavan_ucret=float(self.spn_tavan.value()),
            sgk_isci_orani=float(self.spn_sgk_isci.value()),
            issizlik_isci_orani=float(self.spn_iss_isci.value()),
            sgk_isveren_orani=float(self.spn_sgk_isv.value()),
            sgk_5510_indirim_orani=float(self.spn_ind_5510.value()),
            issizlik_isveren_orani=float(self.spn_iss_isv.value()),
            damga_vergisi_orani=float(self.spn_dv_oran.value()),
            otomatik_bes_orani=float(self.spn_bes_oran.value()),
            yemek_istisnasi_gunluk=float(self.spn_yemek_ist.value()),
            yol_istisnasi_gunluk=float(self.spn_yol_ist.value()),
        )
        if QtWidgets.QApplication.platformName() != "offscreen":
            QtWidgets.QMessageBox.information(self, "Kaydedildi", f"{yil} yılı bordro mevzuat parametreleri güncellendi.")
        return rec_id

    def refresh_bordrolar(self) -> None:
        ay = int(self.cmb_ay.currentData())
        yil = int(self.spn_yil.value())
        b_rows = self.repo.list_bordrolar(self.firma_id, donem_ay=ay, donem_yil=yil)
        q = self.txt_ara.text().strip().lower()
        if q:
            b_rows = [
                b
                for b in b_rows
                if q in str(b.get("sicil_no") or "").lower() or q in str(b.get("ad_soyad") or "").lower()
            ]

        bold_font = QtGui.QFont()
        bold_font.setBold(True)
        tot_bg = QtGui.QColor(self._hdr_bg)
        tot_fg = QtGui.QColor("#FFFFFF")

        self.tbl_bordro.setRowCount(len(b_rows) + (1 if b_rows else 0))
        tot_brut = tot_sgk = tot_vergi = tot_net = tot_isv = 0.0
        for i, b in enumerate(b_rows):
            brut = float(b.get("brut_kazanc") or 0.0)
            net = float(b.get("net_odenen") or 0.0)
            sgk_isci = float(b.get("sgk_isci_payi") or 0.0) + float(b.get("issizlik_isci_payi") or 0.0)
            vergi = float(b.get("odenecek_gv") or 0.0) + float(b.get("odenecek_dv") or 0.0)
            isv_mal = float(b.get("toplam_isveren_maliyeti") or 0.0)
            tot_brut += brut
            tot_sgk += sgk_isci
            tot_vergi += vergi
            tot_net += net
            tot_isv += isv_mal
            vals = [
                str(b.get("sicil_no") or ""),
                str(b.get("ad_soyad") or ""),
                f"{int(b.get('donem_ay', ay)):02d}/{int(b.get('donem_yil', yil))}",
                str(b.get("prim_gun") or 30),
                fmt_money(brut),
                fmt_money(sgk_isci),
                fmt_money(vergi),
                fmt_money(net),
                fmt_money(isv_mal),
            ]
            for j, val in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(val)
                if j == 0:
                    it.setData(QtCore.Qt.UserRole, int(b["id"]))
                if j >= 3:
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                self.tbl_bordro.setItem(i, j, it)

        if b_rows:
            tr = len(b_rows)
            tot_vals = [
                "",
                "BORDRO GENEL TOPLAMI",
                f"{ay:02d}/{yil}",
                f"{len(b_rows)} Kişi",
                fmt_money(tot_brut),
                fmt_money(tot_sgk),
                fmt_money(tot_vergi),
                fmt_money(tot_net),
                fmt_money(tot_isv),
            ]
            for j, val in enumerate(tot_vals):
                it = QtWidgets.QTableWidgetItem(val)
                it.setFont(bold_font)
                it.setBackground(tot_bg)
                it.setForeground(tot_fg)
                if j >= 3:
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                self.tbl_bordro.setItem(tr, j, it)

        tot_kesinti = round(tot_sgk + tot_vergi, 2)
        p_count = self.tbl_personel.rowCount()
        self._per_kpi["personel"].setText(f"{p_count} Kişi")
        self._per_kpi["brut"].setText(f"{fmt_money(tot_brut)} ₺")
        self._per_kpi["sgk_vergi"].setText(f"{fmt_money(tot_kesinti)} ₺")
        self._per_kpi["net"].setText(f"{fmt_money(tot_net)} ₺")

        self.lbl_ozet.setText(
            f"Aktif Personel: {p_count}  |  Dönem ({ay:02d}/{yil}) Bordro: {len(b_rows)}  |  "
            f"Brüt: {fmt_money(tot_brut)} ₺  |  SGK+Vergi: {fmt_money(tot_kesinti)} ₺  |  "
            f"Net Ödenen: {fmt_money(tot_net)} ₺  |  İşveren Maliyeti: {fmt_money(tot_isv)} ₺"
        )

    def refresh_all(self) -> None:
        pers = self.repo.list_personeller(self.firma_id)
        q = self.txt_ara.text().strip().lower()
        filtered = (
            [
                p
                for p in pers
                if q in str(p.get("sicil_no") or "").lower()
                or q in str(p.get("tc_no") or "").lower()
                or q in str(p.get("ad_soyad") or "").lower()
            ]
            if q
            else pers
        )
        self.tbl_personel.setRowCount(len(filtered))
        for i, p in enumerate(filtered):
            vals = [
                str(p.get("sicil_no") or ""),
                str(p.get("tc_no") or ""),
                str(p.get("ad_soyad") or ""),
                str(p.get("gorevi") or ""),
                str(p.get("departman") or ""),
                str(p.get("ise_giris_tarihi") or ""),
                str(p.get("kanun_no") or "05510"),
                fmt_money(p.get("brut_ucret") or 0.0),
            ]
            for j, val in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(val)
                if j == 0:
                    it.setData(QtCore.Qt.UserRole, int(p["id"]))
                if j == 7:
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                self.tbl_personel.setItem(i, j, it)

        # Puantaj & Tazminat personel seçim kutularını senkronla
        for cmb in (self.cmb_puan_per, self.cmb_taz_per):
            cur = cmb.currentData()
            cmb.blockSignals(True)
            cmb.clear()
            for p in pers:
                cmb.addItem(f"[{p['sicil_no']}] {p['ad_soyad']}", int(p["id"]))
            if cur is not None:
                idx = cmb.findData(cur)
                if idx >= 0:
                    cmb.setCurrentIndex(idx)
            cmb.blockSignals(False)

        self.refresh_puantaj()
        self.refresh_bordrolar()
        self.refresh_izin_avans()
        self.hesapla_tazminat()
        self.refresh_parametreler()

    def export_ucret_pusulasi(self, file_path: str | None = None) -> str | None:
        r = self.tbl_bordro.currentRow()
        bid = self.tbl_bordro.item(r, 0).data(QtCore.Qt.UserRole) if (r >= 0 and self.tbl_bordro.item(r, 0)) else None
        if not bid and self.tbl_bordro.rowCount() > 0 and self.tbl_bordro.item(0, 0):
            bid = self.tbl_bordro.item(0, 0).data(QtCore.Qt.UserRole)
        if not bid:
            return None
        bordro = self.repo.get_bordro(int(bid))
        if not bordro:
            return None
        personel = self.repo.get_personel(int(bordro["personel_id"])) or {}
        firma = self.repo.get_firma(self.firma_id) or {}
        return export_ucret_pusulasi_pdf(bordro, personel=personel, firma_info=firma, profil=self.profil, parent=self, file_path=file_path)

    def _active_table_meta(self) -> tuple[QtWidgets.QTableWidget, str, str]:
        idx = self.tabs.currentIndex()
        ay = int(self.cmb_ay.currentData())
        yil = int(self.spn_yil.value())
        mapping = {
            0: (self.tbl_personel, "Personel Sicil Listesi", "personel_sicil"),
            1: (self.tbl_puantaj, f"Aylık Puantaj Cetveli ({ay:02d}/{yil})", "puantaj_cetveli"),
            2: (self.tbl_bordro, f"Aylık Ücret Bordrosu ({ay:02d}/{yil})", "aylik_bordro"),
            3: (self.tbl_izin, "Personel İzin Kayıtları", "personel_izinler"),
            4: (self.tbl_tazminat, "Kıdem ve İhbar Tazminatı Hesabı", "kidem_ihbar_tazminati"),
        }
        return mapping.get(idx, (self.tbl_bordro, "Personel ve Bordro Özeti", "personel_bordro"))

    def export_pdf(self, file_path: str | None = None) -> str | None:
        from zirvepardus.ui.erp_forms.erp_ux_helpers import export_table_to_pdf

        firma = self.repo.get_firma(self.firma_id) or {}
        tbl, baslik, ad = self._active_table_meta()
        kpis = [
            ("Aktif Personel", self._per_kpi["personel"].text()),
            ("Dönem Brüt", self._per_kpi["brut"].text()),
            ("SGK + Vergi", self._per_kpi["sgk_vergi"].text()),
            ("Net Ödenen", self._per_kpi["net"].text()),
        ]
        return export_table_to_pdf(
            tbl,
            baslik,
            default_name=ad,
            firma_info=firma,
            profil=self.profil,
            summary_text=self.lbl_ozet.text(),
            kpis=kpis,
            include_signature=True,
            parent=self,
            file_path=file_path,
        )

    def export_csv(self, file_path: str | None = None) -> str | None:
        from zirvepardus.ui.erp_forms.erp_ux_helpers import export_table_to_csv

        tbl, _, ad = self._active_table_meta()
        return export_table_to_csv(tbl, default_name=ad, parent=self, file_path=file_path)
