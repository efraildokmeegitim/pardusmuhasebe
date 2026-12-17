"""Zirve Finansman tarzı Genel Muhasebe Modülü: Fiş Girişi, Fiş Listesi, TDHP, Muavin, Mizan, Yevmiye, Bilanço ve Gelir Tablosu."""

from __future__ import annotations

from datetime import date
from typing import Any

from PyQt5 import QtCore, QtGui, QtWidgets

from zirvepardus.config import BELGE_TURLERI, FIS_TURLERI, KDV_ORANLARI
from zirvepardus.db.repository import Repository, fmt_money
from zirvepardus.theme import COLORS
from zirvepardus.ui.finans_kasa_banka import ZirveFinansMiniKpi
from zirvepardus.ui.widgets import (
    FlowLayout,
    FunctionKeyBar,
    HesapRehberiDialog,
    HtmlReportDialog,
    MuavinDialog,
    build_report_html,
    export_table_to_csv,
)


def _parse_num(text: str) -> float:
    if not text:
        return 0.0
    t = text.strip().replace("TL", "").strip()
    if "," in t and "." in t:
        t = t.replace(".", "").replace(",", ".")
    elif "," in t:
        t = t.replace(",", ".")
    try:
        return round(float(t), 2)
    except ValueError:
        return 0.0


class ZirveMizanKontrolDialog(QtWidgets.QDialog):
    """Zirve Masaüstü standartlarında Yapay Zeka Destekli Mizan Kontrol ve Otomatik Denetim Penceresi."""

    def __init__(
        self,
        repo: Repository,
        firma_id: int,
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.firma = self.repo.get_firma(firma_id) or {}

        self.setWindowTitle("Pardus Masaüstü — Mizan Kontrol Servisi (TDHP, VUK, TMS Standartları)")
        self.resize(1020, 680)

        vbox = QtWidgets.QVBoxLayout(self)
        vbox.setContentsMargins(12, 10, 12, 10)
        vbox.setSpacing(8)

        # Üst Başlık ve Bilgilendirme Bandı
        hdr_frame = QtWidgets.QFrame()
        hdr_frame.setStyleSheet("background: #0F2942; border-radius: 6px; padding: 10px; color: white;")
        hl = QtWidgets.QHBoxLayout(hdr_frame)
        hl.setContentsMargins(8, 4, 8, 4)

        icon_lbl = QtWidgets.QLabel("⚖️")
        icon_lbl.setStyleSheet("font-size: 26px;")
        hl.addWidget(icon_lbl)

        title_v = QtWidgets.QVBoxLayout()
        t1 = QtWidgets.QLabel("PARDUS MİZAN KONTROL VE OTOMATİK DENETİM SERVİSİ")
        t1.setStyleSheet("font-size: 13px; font-weight: bold; color: #FFFFFF;")
        t2 = QtWidgets.QLabel("Tek Düzen Hesap Planı (TDHP), Vergi Usul Kanunu (VUK) ve TMS/TFRS Uygunluk Taraması")
        t2.setStyleSheet("font-size: 11px; color: #90CAF9;")
        title_v.addWidget(t1)
        title_v.addWidget(t2)
        hl.addLayout(title_v, 1)

        self.lbl_ozet_durum = QtWidgets.QLabel("Analiz Ediliyor...")
        self.lbl_ozet_durum.setStyleSheet("font-size: 12px; font-weight: bold; background: #1E3A8A; color: #FFFFFF; padding: 6px 12px; border-radius: 4px;")
        hl.addWidget(self.lbl_ozet_durum)
        vbox.addWidget(hdr_frame)

        # Dönem ve Filtre Çubuğu
        filtre_bar = QtWidgets.QHBoxLayout()
        filtre_bar.addWidget(QtWidgets.QLabel("Dönem Başlangıç:"))
        self.dt_bas = QtWidgets.QDateEdit(QtCore.QDate(date.today().year, 1, 1))
        self.dt_bas.setCalendarPopup(True)
        self.dt_bas.setDisplayFormat("yyyy-MM-dd")
        filtre_bar.addWidget(self.dt_bas)

        filtre_bar.addWidget(QtWidgets.QLabel("Bitiş:"))
        self.dt_bit = QtWidgets.QDateEdit(QtCore.QDate.currentDate())
        self.dt_bit.setCalendarPopup(True)
        self.dt_bit.setDisplayFormat("yyyy-MM-dd")
        filtre_bar.addWidget(self.dt_bit)

        btn_tara = QtWidgets.QPushButton("🔍 Yeniden Analiz Et [F5]")
        btn_tara.setObjectName("PrimaryBtn")
        btn_tara.clicked.connect(self.run_analysis)
        filtre_bar.addWidget(btn_tara)

        filtre_bar.addStretch(1)

        btn_yazdir = QtWidgets.QPushButton("🖨️ Denetim Raporunu Yazdır (PDF) [F8]")
        btn_yazdir.setObjectName("PrimaryBtn")
        btn_yazdir.clicked.connect(self.print_denetim_raporu)
        filtre_bar.addWidget(btn_yazdir)

        btn_csv = QtWidgets.QPushButton("CSV / Excel Aktar")
        btn_csv.clicked.connect(lambda: export_table_to_csv(self, self.tbl_hesaplar, "mizan_kontrol_raporu.csv"))
        filtre_bar.addWidget(btn_csv)
        vbox.addLayout(filtre_bar)

        # İki Sekmeli Sonuç Alanı: 1. Mizan Uyarıları & Öneriler, 2. Detaylı Hesap Tablosu
        self.tabs = QtWidgets.QTabWidget()
        vbox.addWidget(self.tabs, 1)

        # SEKME 1: Mizan Kontrol Uyarıları ve Düzeltme Önerileri
        t_uyari = QtWidgets.QWidget()
        tl_u = QtWidgets.QVBoxLayout(t_uyari)
        tl_u.setContentsMargins(6, 6, 6, 6)

        self.tbl_uyarilar = QtWidgets.QTableWidget(0, 5)
        self.tbl_uyarilar.setHorizontalHeaderLabels([
            "Öncelik / Seviye", "Hesap Kodu", "Hesap Adı", "Tespit Edilen Hata & Mevzuat Uyumsuzluğu", "Mevzuata Uygun Çözüm & Düzeltme Yönlendirmesi"
        ])
        self.tbl_uyarilar.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_uyarilar.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_uyarilar.setAlternatingRowColors(True)
        self.tbl_uyarilar.verticalHeader().setVisible(False)
        self.tbl_uyarilar.horizontalHeader().setSectionResizeMode(3, QtWidgets.QHeaderView.Stretch)
        self.tbl_uyarilar.horizontalHeader().setSectionResizeMode(4, QtWidgets.QHeaderView.Stretch)
        tl_u.addWidget(self.tbl_uyarilar, 1)
        self.tabs.addTab(t_uyari, "⚠️ Mizan Kontrol Uyarıları ve Çözüm Önerileri")

        # SEKME 2: Detaylı Mizan Hesap Durumu
        t_mizan = QtWidgets.QWidget()
        tl_m = QtWidgets.QVBoxLayout(t_mizan)
        tl_m.setContentsMargins(6, 6, 6, 6)

        self.tbl_hesaplar = QtWidgets.QTableWidget(0, 8)
        self.tbl_hesaplar.setHorizontalHeaderLabels([
            "Hesap Kodu", "Hesap Adı", "Borç Toplamı", "Alacak Toplamı", "Borç Bakiyesi", "Alacak Bakiyesi", "Bakiye", "Kontrol Durumu"
        ])
        self.tbl_hesaplar.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_hesaplar.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_hesaplar.setAlternatingRowColors(True)
        self.tbl_hesaplar.verticalHeader().setVisible(False)
        self.tbl_hesaplar.horizontalHeader().setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
        tl_m.addWidget(self.tbl_hesaplar, 1)
        self.tabs.addTab(t_mizan, "📋 Tüm Mizan Hesapları Denetim Tablosu")

        # Alt Özet Bandı
        bot = QtWidgets.QHBoxLayout()
        self.lbl_istatistik = QtWidgets.QLabel("Toplam Borç: 0.00 TL | Toplam Alacak: 0.00 TL")
        self.lbl_istatistik.setStyleSheet("font-weight: bold; color: #1E293B;")
        bot.addWidget(self.lbl_istatistik)
        bot.addStretch(1)

        btn_kapat = QtWidgets.QPushButton("Kapat [Esc]")
        btn_kapat.clicked.connect(self.accept)
        bot.addWidget(btn_kapat)
        vbox.addLayout(bot)

        self.last_analysis: dict[str, Any] = {}
        self.run_analysis()

    def run_analysis(self) -> None:
        bas = self.dt_bas.date().toString("yyyy-MM-dd")
        bit = self.dt_bit.date().toString("yyyy-MM-dd")
        res = self.repo.analyze_mizan_kontrol(self.firma_id, bas_tarih=bas, bit_tarih=bit)
        self.last_analysis = res

        # 1. Başlık Durumu
        kritik = res["kritik_hata_sayisi"]
        uyari = res["uyari_sayisi"]
        denk = res["denk_mi"]

        if kritik == 0 and uyari == 0 and denk:
            self.lbl_ozet_durum.setText("✓ MİZAN TAM DENK VE HATASIZ")
            self.lbl_ozet_durum.setStyleSheet("font-size: 12px; font-weight: bold; background: #15803D; color: #FFFFFF; padding: 6px 12px; border-radius: 4px;")
        elif kritik > 0 or not denk:
            self.lbl_ozet_durum.setText(f"⚠️ {kritik} KRİTİK HATA TESPİT EDİLDİ")
            self.lbl_ozet_durum.setStyleSheet("font-size: 12px; font-weight: bold; background: #B91C1C; color: #FFFFFF; padding: 6px 12px; border-radius: 4px;")
        else:
            self.lbl_ozet_durum.setText(f"ℹ️ {uyari} UYARI MEVCUT")
            self.lbl_ozet_durum.setStyleSheet("font-size: 12px; font-weight: bold; background: #D97706; color: #FFFFFF; padding: 6px 12px; border-radius: 4px;")

        self.lbl_istatistik.setText(
            f"Toplam Borç: {fmt_money(res['toplam_borc'])} TL  |  "
            f"Toplam Alacak: {fmt_money(res['toplam_alacak'])} TL  |  "
            f"Bakiye Dengesi: {'✓ EŞİT (DENK)' if denk else f'⚠️ FARK: {fmt_money(res['bakiye_farki'])} TL'}  |  "
            f"İncelenen Hesap: {res['hesap_sayisi']} Kalem"
        )

        # 2. Uyarılar Tablosu
        uyarilar = res["uyarilar"]
        self.tbl_uyarilar.setRowCount(len(uyarilar))
        for i, u in enumerate(uyarilar):
            onc = u["oncelik"]
            it_onc = QtWidgets.QTableWidgetItem(f"🔴 KRİTİK HATA" if onc == "YÜKSEK" else "🟡 UYARI")
            it_onc.setFont(QtGui.QFont("DejaVu Sans", 9, QtGui.QFont.Bold))
            if onc == "YÜKSEK":
                it_onc.setForeground(QtGui.QColor("#B91C1C"))
                it_onc.setBackground(QtGui.QColor("#FEE2E2"))
            else:
                it_onc.setForeground(QtGui.QColor("#B45309"))
                it_onc.setBackground(QtGui.QColor("#FEF3C7"))

            self.tbl_uyarilar.setItem(i, 0, it_onc)
            self.tbl_uyarilar.setItem(i, 1, QtWidgets.QTableWidgetItem(u["kod"]))
            self.tbl_uyarilar.setItem(i, 2, QtWidgets.QTableWidgetItem(u["ad"]))
            self.tbl_uyarilar.setItem(i, 3, QtWidgets.QTableWidgetItem(u["mesaj"]))
            self.tbl_uyarilar.setItem(i, 4, QtWidgets.QTableWidgetItem(u["oneri"]))

        # 3. Detaylı Hesap Tablosu
        hesaplar = res["hesaplar"]
        self.tbl_hesaplar.setRowCount(len(hesaplar))
        for i, h in enumerate(hesaplar):
            durum = h["durum"]
            vals = [
                h["kod"],
                h["ad"],
                fmt_money(h["borc"]),
                fmt_money(h["alacak"]),
                fmt_money(h["borc_bakiye"]) if h["borc_bakiye"] > 0 else "-",
                fmt_money(h["alacak_bakiye"]) if h["alacak_bakiye"] > 0 else "-",
                h["bakiye_yonu"],
                "✓ UYGUN" if durum == "UYGUN" else ("🔴 TERS BAKİYE / HATA" if durum == "KRITIK_HATA" else "🟡 UYARI"),
            ]
            for c_i, v in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(str(v))
                if c_i in (2, 3, 4, 5):
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                elif c_i in (0, 6, 7):
                    it.setTextAlignment(QtCore.Qt.AlignCenter)
                if c_i == 7:
                    if durum == "KRITIK_HATA":
                        it.setForeground(QtGui.QColor("#B91C1C"))
                        it.setBackground(QtGui.QColor("#FEE2E2"))
                        it.setFont(QtGui.QFont("DejaVu Sans", 9, QtGui.QFont.Bold))
                    elif durum == "UYARI":
                        it.setForeground(QtGui.QColor("#B45309"))
                        it.setBackground(QtGui.QColor("#FEF3C7"))
                    else:
                        it.setForeground(QtGui.QColor("#15803D"))
                        it.setBackground(QtGui.QColor("#ECFDF5"))
                self.tbl_hesaplar.setItem(i, c_i, it)

    def _generate_report_html(self) -> str:
        res = self.last_analysis
        if not res:
            return ""
        firma = self.firma

        trs_uyari = []
        for u in res["uyarilar"]:
            color = "#B91C1C" if u["oncelik"] in ("KRITIK", "YÜKSEK") else "#D97706"
            trs_uyari.append(
                f"<tr>"
                f"<td style='color:{color}; font-weight:bold; text-align:center;'>{u['oncelik']}</td>"
                f"<td><b>{u['kod']}</b></td>"
                f"<td>{u['ad']}</td>"
                f"<td>{u['mesaj']}</td>"
                f"<td>{u['oneri']}</td>"
                f"</tr>"
            )

        uyari_html = (
            f"<h3>Tespit Edilen Hatalar ve Çözüm Önerileri ({len(res['uyarilar'])} Adet)</h3>"
            f"<table><thead><tr><th style='width:80px;'>Öncelik</th><th style='width:70px;'>Hesap</th><th style='width:140px;'>Hesap Adı</th><th>Hata / Uyumsuzluk</th><th>Mevzuata Uygun Çözüm</th></tr></thead>"
            f"<tbody>{''.join(trs_uyari) if trs_uyari else '<tr><td colspan=5 style=text-align:center;color:green;>Mizanda hiçbir hata veya uyumsuzluk tespit edilmemiştir.</td></tr>'}</tbody></table>"
        )

        govde = f"""
        <table style="width:100%; border:none; margin-bottom:12px;">
          <tr>
            <td style="border:none;">
              <b>Rapor Türü:</b> Pardus Mizan Kontrol ve Otomatik Denetim Raporu<br/>
              <b>Denetim Standartları:</b> TDHP, VUK, TMS / TFRS, GİB e-Defter Kriterleri<br/>
              <b>Dönem Aralığı:</b> {res['tarih_araligi']}
            </td>
            <td style="border:none; text-align:right;">
              <b>Tarih:</b> {date.today()}<br/>
              <b>Genel Durum:</b> <b>{res['genel_durum']}</b><br/>
              <b>Kritik Hata:</b> {res['kritik_hata_sayisi']} | <b>Uyarı:</b> {res['uyari_sayisi']}
            </td>
          </tr>
        </table>
        <div style="background:#F1F5F9; border:1px solid #CBD5E1; padding:8px 12px; border-radius:4px; margin-bottom:12px; font-size:12px;">
          <b>Borç Toplamı:</b> {fmt_money(res['toplam_borc'])} TL &nbsp;|&nbsp;
          <b>Alacak Toplamı:</b> {fmt_money(res['toplam_alacak'])} TL &nbsp;|&nbsp;
          <b>Mizan Dengesi:</b> {'✓ TAM DENK' if res['denk_mi'] else f'⚠️ DENGESİZ (Fark: {fmt_money(res['bakiye_farki'])} TL)'}
        </div>
        {uyari_html}
        """

        return build_report_html(firma, "MİZAN KONTROL VE MEVZUAT UYUMLULUK DENETİM RAPORU", f"Dönem: {res['tarih_araligi']}", govde)

    def print_denetim_raporu(self) -> None:
        html = self._generate_report_html()
        if not html:
            return
        HtmlReportDialog("Mizan Kontrol Denetim Raporu", html, "mizan_kontrol_raporu.pdf", parent=self).exec_()


class GenelMuhasebeWidget(QtWidgets.QWidget):
    """Genel Muhasebe tam kapsamlı sekme grubu."""

    veri_degisti = QtCore.pyqtSignal()

    def __init__(
        self,
        repo: Repository,
        firma_id: int,
        close_cb,
        baslangic_sekme: int = 0,
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.close_cb = close_cb
        self.aktif_fis_id: int | None = None
        self._updating_grid = False

        vbox = QtWidgets.QVBoxLayout(self)
        vbox.setContentsMargins(6, 6, 6, 4)
        vbox.setSpacing(6)

        firma = self.repo.get_firma(self.firma_id) or {}
        if firma.get("defter_turu") != "BILANCO":
            uyari = QtWidgets.QLabel(
                "Bilgi: Aktif firmanın birincil defter türü 'İşletme Defteri' olarak seçili. "
                "Eğitim amacıyla Genel Muhasebe modülünü de tam yetkiyle kullanabilirsiniz."
            )
            uyari.setStyleSheet(
                "background:#FFF8E1; color:#795548; border:1px solid #FFE082; padding:5px 8px; border-radius:4px; font-weight:bold;"
            )
            vbox.addWidget(uyari)

        # 1. Mini Finansal KPI Kartları (Genel Muhasebe Göstergeleri)
        kpi_row = QtWidgets.QHBoxLayout()
        kpi_row.setSpacing(8)

        self.kpi_fisler = ZirveFinansMiniKpi("TOPLAM FİŞ / YEVMİYE", "📊", "#F8FAFC", "#CBD5E1", "#1E293B")
        self.kpi_borc = ZirveFinansMiniKpi("MİZAN BORÇ TOPLAMI", "⚖️", "#EFF6FF", "#BFDBFE", "#1E40AF")
        self.kpi_alacak = ZirveFinansMiniKpi("MİZAN ALACAK TOPLAMI", "⚖️", "#ECFDF5", "#A7F3D0", "#065F46")
        self.kpi_kar = ZirveFinansMiniKpi("DÖNEM NET KÂR / ZARAR", "📈", "#FFFBEB", "#FDE68A", "#B45309")

        self.lbl_kpi_fisler = self.kpi_fisler.lbl_val
        self.lbl_kpi_borc = self.kpi_borc.lbl_val
        self.lbl_kpi_alacak = self.kpi_alacak.lbl_val
        self.lbl_kpi_kar = self.kpi_kar.lbl_val

        kpi_row.addWidget(self.kpi_fisler)
        kpi_row.addWidget(self.kpi_borc)
        kpi_row.addWidget(self.kpi_alacak)
        kpi_row.addWidget(self.kpi_kar)
        vbox.addLayout(kpi_row)

        self.tabs = QtWidgets.QTabWidget()
        self.tabs.setObjectName("GenelMuhasebeTabs")
        vbox.addWidget(self.tabs, 1)

        self._build_fis_girisi_tab()
        self._build_fis_listesi_tab()
        self._build_tdhp_tab()
        self._build_mizan_tab()
        self._build_yevmiye_tab()
        self._build_mali_tablolar_tab()
        from zirvepardus.ui.raporlar import ModulRaporlarWidget, attach_raporlar_tab
        from zirvepardus.ui.hizli_ustad_fis import HizliFisWidget, UstadFisWidget
        self.raporlar_tab = attach_raporlar_tab(self.tabs, self.repo, self.firma_id, "genel_muhasebe")
        self.finansal_analiz_tab = ModulRaporlarWidget(self.repo, self.firma_id, "finansal_analiz", self.tabs)
        self.tabs.addTab(self.finansal_analiz_tab, "📈 Finansal Analiz")

        self.hizli_fis_tab = HizliFisWidget(self.repo, self.firma_id, self.tabs)
        self.hizli_fis_tab.fis_olusturuldu.connect(lambda _ids: (self.refresh_all(), self.veri_degisti.emit()))
        self.hizli_fis_tab.gride_aktar.connect(self._load_satirlar_into_fis_grid)
        self.tabs.addTab(self.hizli_fis_tab, "⚡ Hızlı Fiş")

        self.ustad_fis_tab = UstadFisWidget(self.repo, self.firma_id, self.tabs)
        self.ustad_fis_tab.fis_olusturuldu.connect(lambda _ids: (self.refresh_all(), self.veri_degisti.emit()))
        self.tabs.addTab(self.ustad_fis_tab, "🧙 Üstad Fiş")

        from zirvepardus.ui.zirve_finansman_dialogs import ZirveMuavinTabWidget

        self.muavin_tab = ZirveMuavinTabWidget(
            self.repo,
            self.firma_id,
            on_goto_mizan=lambda: self.tabs.setCurrentIndex(3),
            on_goto_fis_list=lambda: self.tabs.setCurrentIndex(1),
            parent=self.tabs,
        )
        self.tabs.addTab(self.muavin_tab, "7. 📖 Muavin Defteri")

        from zirvepardus.ui.erp_adapter import get_active_erp_profile
        if get_active_erp_profile(parent) == "KLASIK":
            from zirvepardus.ui.zirve_classic_theme import apply_zirve_classic_to_widget, zirve_metal_btn

            # Modern KPI kartlarını gizle (referansları koruyarak)
            for kpi_w in (self.kpi_fisler, self.kpi_borc, self.kpi_alacak, self.kpi_kar):
                kpi_w.setVisible(False)

            # Sekme başlıklarındaki emojileri temizle
            for t_idx, t_ad in enumerate([
                "1. Fiş İşlemleri",
                "2. Fiş Listesi [Ctrl+F]",
                "3. Hesap Planı (TDHP)",
                "4. Genel Mizan",
                "5. Resmi Yevmiye",
                "6. Mali Tablolar",
                "Raporlar",
                "Finansal Analiz",
                "Hızlı Fiş",
                "Üstad Fiş",
                "7. Muavin Defteri",
            ]):
                if t_idx < self.tabs.count():
                    self.tabs.setTabText(t_idx, t_ad)

            # 2 Satır x 6 Sütun Düzenli Metal Buton Barı (kırpılmasız)
            z_top = QtWidgets.QGridLayout()
            z_top.setSpacing(4)
            zb_yeni = zirve_metal_btn("Yeni Fiş (F3)", min_h=24, primary_blue=True)
            zb_kay = zirve_metal_btn("Fiş Kaydet (F2)", min_h=24, primary_blue=True)
            zb_hp = zirve_metal_btn("Hesap Planı (F1)", min_h=24)
            zb_miz = zirve_metal_btn("Mizan (Alt+M)", min_h=24)
            zb_mua = zirve_metal_btn("Muavin (F4)", min_h=24)
            zb_kap = zirve_metal_btn("Kapat (Esc)", text_color="#8B0000", min_h=24)

            zb_aylik = zirve_metal_btn("Aylık Özet (F5)", min_h=24)
            zb_oto = zirve_metal_btn("Otomatik / Dönem Sonu (Alt+İ)", min_h=24)
            zb_kur = zirve_metal_btn("Kur Gir", min_h=24)
            zb_fis_isl = zirve_metal_btn("Fiş İşlemleri (Ctrl+F)", min_h=24)
            zb_yev = zirve_metal_btn("Yevmiye / Yazdır (F8)", min_h=24)

            oto_menu = QtWidgets.QMenu(zb_oto)
            oto_menu.addAction("Mali Tablolar (Alt+B)", lambda: self.tabs.setCurrentIndex(4))
            oto_menu.addAction("Yevmiye (Alt+Y)", self.handle_f8)
            oto_menu.addAction("Kebir (Alt+K)", lambda: self.tabs.setCurrentIndex(9))
            oto_menu.addAction("Yansıtma İşlemleri (Alt+N)", lambda: self.tabs.setCurrentIndex(5))
            oto_menu.addAction("Otomatik Bilanço (Alt+O)", lambda: self.tabs.setCurrentIndex(4))
            oto_menu.addAction("Geçici Vergi Gelir Tablosu (Alt+G)", lambda: self.tabs.setCurrentIndex(4))
            oto_menu.addSeparator()
            oto_menu.addAction("Demirbaş Fişlerini Kes (Alt+Ş)", lambda: self.tabs.setCurrentIndex(5))
            oto_menu.addAction("Envanter Defteri", lambda: self.tabs.setCurrentIndex(4))
            oto_menu.addAction("Rasyolar Analizi", lambda: self.tabs.setCurrentIndex(4))
            oto_menu.addAction("Kur Farkı Fişleri", self.open_zirve_kur_gir_dialog)
            oto_menu.addAction("Karşıt İnceleme Tutanağı", lambda: self.tabs.setCurrentIndex(6))
            oto_menu.addAction("Hesap Kapatma Fişleri", lambda: self.tabs.setCurrentIndex(5))
            oto_menu.addAction("Otomatik Poliçe Mahsup Fişi", lambda: self.tabs.setCurrentIndex(0))
            oto_menu.addAction("Banka Kredisi Mahsup Fişleri", lambda: self.tabs.setCurrentIndex(0))
            oto_menu.addSeparator()
            oto_menu.addAction("Açılış Fişi (Alt+L)", lambda: self.tabs.setCurrentIndex(5))
            oto_menu.addAction("Kapanış Fişi (Alt+P)", lambda: self.tabs.setCurrentIndex(5))
            oto_menu.addSeparator()
            oto_menu.addAction("Zirve e-Defter Yönetim Merkezi", self.open_zirve_edefter_dialog)
            zb_oto.setMenu(oto_menu)

            self.zb_hp = zb_hp
            self.zb_oto = zb_oto
            self.zb_kur = zb_kur
            self.zb_aylik = zb_aylik
            self.zb_fis_isl = zb_fis_isl

            zb_yeni.clicked.connect(self.handle_f3)
            zb_kay.clicked.connect(self.handle_f2)
            zb_hp.clicked.connect(self.open_zirve_hesap_plani_dialog)
            zb_miz.clicked.connect(self.open_zirve_mizan_dialog)
            zb_mua.clicked.connect(lambda: self.tabs.setCurrentIndex(10))
            zb_aylik.clicked.connect(self.open_zirve_aylik_ozet_dialog)
            zb_kur.clicked.connect(self.open_zirve_kur_gir_dialog)
            zb_fis_isl.clicked.connect(self.open_zirve_fis_islemleri_dialog)
            zb_yev.clicked.connect(self.handle_f8)
            zb_kap.clicked.connect(self.close_cb)
            for c_i, zb in enumerate((zb_yeni, zb_kay, zb_hp, zb_miz, zb_mua, zb_kap)):
                z_top.addWidget(zb, 0, c_i)
            z_top.addWidget(zb_aylik, 1, 0)
            z_top.addWidget(zb_oto, 1, 1, 1, 2)
            z_top.addWidget(zb_kur, 1, 3)
            z_top.addWidget(zb_fis_isl, 1, 4)
            z_top.addWidget(zb_yev, 1, 5)
            vbox.insertLayout(0, z_top)

            # Klasik Zirve Hesap Özeti & KDV Ayırma Şeridi (ustat_02.png)
            z_info = QtWidgets.QFrame()
            z_info.setStyleSheet("background:#E2E8F0; border:1px solid #94A3B8; border-radius:2px;")
            zil = QtWidgets.QHBoxLayout(z_info)
            zil.setContentsMargins(8, 3, 8, 3)
            zil.setSpacing(10)

            self.lbl_z_ana_hesap = QtWidgets.QLabel("Ana Hesap : —")
            self.lbl_z_ana_hesap.setStyleSheet("font-weight:bold; color:#A00000;")
            self.lbl_z_hesap_ismi = QtWidgets.QLabel("Hesap İsmi : —")
            self.lbl_z_hesap_ismi.setStyleSheet("font-weight:bold; color:#A00000;")
            self.lbl_z_hesap_bakiye = QtWidgets.QLabel("Hesap Bakiyesi = 0,00 (B)  |  0,00 (A)")
            self.lbl_z_hesap_bakiye.setStyleSheet("font-weight:bold; color:#0F2942;")
            zil.addWidget(self.lbl_z_ana_hesap)
            zil.addWidget(self.lbl_z_hesap_ismi, 1)
            zil.addWidget(self.lbl_z_hesap_bakiye)

            zil.addWidget(QtWidgets.QLabel("KDV Ayırma:"))
            self.rb_z_kdv_dahil = QtWidgets.QRadioButton("Dahil")
            self.rb_z_kdv_haric = QtWidgets.QRadioButton("Hariç")
            self.rb_z_kdv_haric.setChecked(True)
            zil.addWidget(self.rb_z_kdv_dahil)
            zil.addWidget(self.rb_z_kdv_haric)
            vbox.addWidget(z_info)

            z_bot = QtWidgets.QHBoxLayout()
            z_bot.setSpacing(6)
            self.zb_bosalt = zirve_metal_btn("Ekranı Boşalt (Alt+E)", min_h=23)
            self.zb_kopyala = zirve_metal_btn("Fiş Düzelt / Kopyala (Alt+Z)", min_h=23)
            self.zb_kdv1 = zirve_metal_btn("KDV-1 Beyannamesi (Alt+K)", text_color="#8B0000", min_h=23)
            self.zb_hizli_fis = zirve_metal_btn("Hızlı Fiş (F12)", text_color="#0F5132", min_h=23)
            self.zb_ustat_fis = zirve_metal_btn("Üstat Fiş F6", min_h=23, primary_blue=True)
            self.zb_bosalt.clicked.connect(self.handle_f3)
            self.zb_kopyala.clicked.connect(self.open_zirve_fis_islemleri_dialog)
            self.zb_kdv1.clicked.connect(self.open_zirve_kdv_beyannamesi_dialog)
            self.zb_hizli_fis.clicked.connect(self.open_zirve_hizli_fis_dialog)
            self.zb_ustat_fis.clicked.connect(self.open_zirve_ustat_fis_dialog)
            for zb in (self.zb_bosalt, self.zb_kopyala, self.zb_kdv1, self.zb_hizli_fis, self.zb_ustat_fis):
                z_bot.addWidget(zb, 1)
            vbox.addLayout(z_bot)

            self.fis_grid.currentCellChanged.connect(self._update_classic_hesap_info)
            sc_u = QtWidgets.QShortcut(QtGui.QKeySequence("Ctrl+U"), self, activated=self.open_zirve_ustat_fis_dialog)
            sc_u.setContext(QtCore.Qt.WidgetWithChildrenShortcut)

            apply_zirve_classic_to_widget(self, primary_table=getattr(self, "tbl_mizan", None))

        self.tabs.currentChanged.connect(self._on_tab_changed)

        vbox.addWidget(
            FunctionKeyBar(
                self,
                [
                    ("F1", "Hesap Rehberi", self.open_rehber_for_current),
                    ("F2", "Fişi Kaydet", self.handle_f2),
                    ("F3", "Yeni Fiş", self.handle_f3),
                    ("F4", "Muavin", self.open_muavin_for_current),
                    ("F5", "Yenile / Kopyala", self.handle_f5),
                    ("Ctrl+K", "KDV Ayır", lambda: self.ayir_kdv(ic_yuzde=False)),
                    ("F6", "Alış KDV+Kapat", lambda: self.ayir_kdv_ve_kapat("ALIS", ic_yuzde=False)),
                    ("F7", "Satış KDV+Kapat", lambda: self.ayir_kdv_ve_kapat("SATIS", ic_yuzde=False)),
                    ("Ctrl+B", "Bakiye Kapat", self.kapat_fis_bakiyesi),
                    ("Ctrl+F", "Fiş Listesi", lambda: self.tabs.setCurrentIndex(1)),
                    ("F8", "Resmi Döküm / PDF", self.handle_f8),
                    ("Ctrl+Delete", "Satır Sil", self.handle_delete),
                    ("Esc", "Kapat", self.close_cb),
                ],
            )
        )

        QtWidgets.QShortcut(QtGui.QKeySequence("Alt+F1"), self, activated=self.open_rehber_for_current)
        QtWidgets.QShortcut(QtGui.QKeySequence("Alt+K"), self, activated=lambda: self.ayir_kdv(ic_yuzde=True))
        # Zirve Finansman Alış / Satış KDV ayrıştırma ve ilgili karşı hesaba otomatik kapatma kısayolları
        for seq, cb in [
            ("Alt+A", lambda: self.ayir_kdv_ve_kapat("ALIS", ic_yuzde=False)),
            ("Ctrl+Shift+A", lambda: self.ayir_kdv_ve_kapat("ALIS", ic_yuzde=True)),
            ("Shift+F6", lambda: self.ayir_kdv_ve_kapat("ALIS", ic_yuzde=True)),
            ("Ctrl+Shift+S", lambda: self.ayir_kdv_ve_kapat("SATIS", ic_yuzde=True)),
            ("Shift+F7", lambda: self.ayir_kdv_ve_kapat("SATIS", ic_yuzde=True)),
            ("Ctrl+1", lambda: self.ayir_kdv(ic_yuzde=False, kdv_orani=1)),
            ("Ctrl+2", lambda: self.ayir_kdv(ic_yuzde=False, kdv_orani=10)),
            ("Ctrl+3", lambda: self.ayir_kdv(ic_yuzde=False, kdv_orani=20)),
            ("Alt+1", lambda: self.ayir_kdv(ic_yuzde=True, kdv_orani=1)),
            ("Alt+2", lambda: self.ayir_kdv(ic_yuzde=True, kdv_orani=10)),
            ("Alt+3", lambda: self.ayir_kdv(ic_yuzde=True, kdv_orani=20)),
        ]:
            sc = QtWidgets.QShortcut(QtGui.QKeySequence(seq), self, activated=cb)
            sc.setContext(QtCore.Qt.WidgetWithChildrenShortcut)

        from zirvepardus.ui.erp_adapter import attach_erp_strip
        attach_erp_strip(
            self,
            vbox,
            "genel_muhasebe",
            on_new=self.new_voucher,
            on_save=self.save_current_voucher,
            on_guide=self.open_rehber_for_current,
            f9_actions=[
                ("KDV Ayır (F5)", self.ayir_kdv),
                ("KDV Ayır ve Kapat", self.ayir_kdv_ve_kapat),
                ("Fiş Bakiyesi Kapat", self.kapat_fis_bakiyesi),
                ("Fiş Listesi", lambda: self.tabs.setCurrentIndex(1)),
                ("Mizan", lambda: self.tabs.setCurrentIndex(3)),
            ],
            show_evrak_seri=True,
        )

        self.new_voucher()
        self.refresh_all()
        self.tabs.setCurrentIndex(baslangic_sekme)

    # ------------------------------------------------------------------
    # SEKME 1: FİŞ GİRİŞİ (MAHSUP / TAHSİL / TEDİYE / AÇILIŞ / KAPANIŞ)
    # ------------------------------------------------------------------
    def _build_fis_girisi_tab(self) -> None:
        page = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(page)

        hdr = QtWidgets.QGroupBox("Muhasebe Fiş Üst Bilgileri")
        hl = QtWidgets.QGridLayout(hdr)

        self.cmb_fis_turu = QtWidgets.QComboBox()
        for kod, etiket in FIS_TURLERI:
            self.cmb_fis_turu.addItem(etiket, kod)
        self.cmb_fis_turu.currentIndexChanged.connect(self.recalc_fis_totals)

        self.spn_fis_no = QtWidgets.QSpinBox()
        self.spn_fis_no.setRange(1, 999999)

        self.dt_fis_tarih = QtWidgets.QDateEdit(QtCore.QDate.currentDate())
        self.dt_fis_tarih.setCalendarPopup(True)
        self.dt_fis_tarih.setDisplayFormat("yyyy-MM-dd")

        self.lbl_fis_durum = QtWidgets.QLabel("YENİ FİŞ")
        self.lbl_fis_durum.setStyleSheet(
            "background:#E3F2FD; color:#0D47A1; padding:4px 8px; border-radius:3px; font-weight:bold;"
        )

        self.txt_fis_aciklama = QtWidgets.QLineEdit()
        self.txt_fis_aciklama.setPlaceholderText("Fiş genel açıklaması (Örn: Ocak ayı mal alış faturası kaydı)...")

        hl.addWidget(QtWidgets.QLabel("Fiş Türü:"), 0, 0)
        hl.addWidget(self.cmb_fis_turu, 0, 1)
        hl.addWidget(QtWidgets.QLabel("Fiş No:"), 0, 2)
        hl.addWidget(self.spn_fis_no, 0, 3)
        hl.addWidget(QtWidgets.QLabel("Fiş Tarihi:"), 0, 4)
        hl.addWidget(self.dt_fis_tarih, 0, 5)
        hl.addWidget(self.lbl_fis_durum, 0, 6)

        hl.addWidget(QtWidgets.QLabel("Genel Açıklama:"), 1, 0)
        hl.addWidget(self.txt_fis_aciklama, 1, 1, 1, 6)

        quick_tools = FlowLayout(margin=0, h_spacing=6, v_spacing=4)
        btn_kdv_dis = QtWidgets.QPushButton("[Ctrl+K] KDV Ayır")
        btn_kdv_dis.setToolTip("Aktif satırdaki matrah üzerinden alt satıra 191 / 391 KDV satırı ekler")
        btn_kdv_dis.clicked.connect(lambda: self.ayir_kdv(ic_yuzde=False))
        btn_kdv_ic = QtWidgets.QPushButton("[Alt+K] İç Yüzde KDV")
        btn_kdv_ic.setToolTip("KDV dahil girilen tutarı matrah + KDV olarak iki satıra ayırır")
        btn_kdv_ic.clicked.connect(lambda: self.ayir_kdv(ic_yuzde=True))
        btn_alis_kdv = QtWidgets.QPushButton("[F6] Alış KDV+Kapat")
        btn_alis_kdv.setToolTip("Seçili alış/gider satırında 191 KDV ayırır ve ilgili 320/100/102 hesabına Alacak kapatır (Shift+F6 / Ctrl+Shift+A: Dahil)")
        btn_alis_kdv.clicked.connect(lambda: self.ayir_kdv_ve_kapat("ALIS", ic_yuzde=False))
        btn_satis_kdv = QtWidgets.QPushButton("[F7] Satış KDV+Kapat")
        btn_satis_kdv.setToolTip("Seçili satış satırında 391 KDV ayırır ve ilgili 120/100/102 hesabına Borç kapatır (Shift+F7 / Ctrl+Shift+S: Dahil)")
        btn_satis_kdv.clicked.connect(lambda: self.ayir_kdv_ve_kapat("SATIS", ic_yuzde=False))
        btn_kapat = QtWidgets.QPushButton("[Ctrl+B] Bakiye Kapat")
        btn_kapat.setObjectName("SuccessBtn")
        btn_kapat.clicked.connect(self.kapat_fis_bakiyesi)
        btn_hizli_tab = QtWidgets.QPushButton("⚡ Hızlı Fiş")
        btn_hizli_tab.setToolTip("Hızlı Fiş şablonlu seri kayıt ekranına geç")
        btn_hizli_tab.clicked.connect(lambda: self.tabs.setCurrentWidget(self.hizli_fis_tab))
        btn_ustad_tab = QtWidgets.QPushButton("🧙 Üstad Fiş")
        btn_ustad_tab.setToolTip("Üstad Fiş toplu evrak ve akıllı dağıtım ekranına geç")
        btn_ustad_tab.clicked.connect(lambda: self.tabs.setCurrentWidget(self.ustad_fis_tab))
        quick_tools.addWidget(btn_kdv_dis)
        quick_tools.addWidget(btn_kdv_ic)
        quick_tools.addWidget(btn_alis_kdv)
        quick_tools.addWidget(btn_satis_kdv)
        quick_tools.addWidget(btn_kapat)
        quick_tools.addWidget(btn_hizli_tab)
        quick_tools.addWidget(btn_ustad_tab)
        hl.addLayout(quick_tools, 2, 0, 1, 7)
        hl.setColumnStretch(1, 2)
        layout.addWidget(hdr)

        # Fiş satır ızgarası
        self.fis_grid = QtWidgets.QTableWidget(30, 9)
        self.fis_grid.setHorizontalHeaderLabels(
            [
                "Hesap Kodu [F1]",
                "Hesap Adı",
                "Evrak Tarihi",
                "Evrak No",
                "Belge",
                "Satır Açıklaması",
                "Borç (TL)",
                "Alacak (TL)",
                "KDV %",
            ]
        )
        self.fis_grid.setAlternatingRowColors(True)
        self.fis_grid.horizontalHeader().setSectionResizeMode(0, QtWidgets.QHeaderView.ResizeToContents)
        self.fis_grid.horizontalHeader().setSectionResizeMode(1, QtWidgets.QHeaderView.ResizeToContents)
        self.fis_grid.horizontalHeader().setSectionResizeMode(5, QtWidgets.QHeaderView.Stretch)
        self.fis_grid.itemChanged.connect(self._on_fis_cell_changed)
        self.fis_grid.setContextMenuPolicy(QtCore.Qt.ContextMenuPolicy.CustomContextMenu)
        self.fis_grid.customContextMenuRequested.connect(self._on_fis_grid_context_menu)
        layout.addWidget(self.fis_grid, 1)

        # Alt Borç / Alacak / Bakiye Fark şeridi
        tot_bar = QtWidgets.QFrame()
        tot_bar.setStyleSheet("background:#FFFFFF; border:1px solid #B8C6D6; border-radius:4px;")
        tl = QtWidgets.QHBoxLayout(tot_bar)
        tl.setContentsMargins(10, 6, 10, 6)

        btn_satir_ekle = QtWidgets.QPushButton("+ 10 Satır Daha Ekle")
        btn_satir_ekle.clicked.connect(lambda: self._ensure_grid_rows(self.fis_grid.rowCount() + 10))
        tl.addWidget(btn_satir_ekle)

        tl.addWidget(QtWidgets.QLabel("Karşı Kapatma Hesabı:"))
        self.cmb_kapatma_hesabi = QtWidgets.QComboBox()
        self.cmb_kapatma_hesabi.addItems(["100.01", "102.01", "120.01", "320.01", "331.01", "108.01"])
        self.cmb_kapatma_hesabi.setEditable(True)
        tl.addWidget(self.cmb_kapatma_hesabi)

        tl.addStretch(1)
        self.lbl_top_borc = QtWidgets.QLabel("BORÇ: 0,00 TL")
        self.lbl_top_borc.setStyleSheet("font-size:13px; font-weight:bold; color:#0D47A1;")
        self.lbl_top_alacak = QtWidgets.QLabel("ALACAK: 0,00 TL")
        self.lbl_top_alacak.setStyleSheet("font-size:13px; font-weight:bold; color:#1B5E20;")
        self.lbl_fark = QtWidgets.QLabel("DENGEDE (0,00 TL)")
        self.lbl_fark.setStyleSheet(
            "font-size:13px; font-weight:bold; padding:4px 10px; border-radius:4px; background:#E8F5E9; color:#2E7D32;"
        )
        tl.addWidget(self.lbl_top_borc)
        tl.addSpacing(14)
        tl.addWidget(self.lbl_top_alacak)
        tl.addSpacing(14)
        tl.addWidget(self.lbl_fark)
        layout.addWidget(tot_bar)

        self.tabs.addTab(page, "1. ✍️ Fiş İşlemleri (Yevmiye Girişi)")

    def _ensure_grid_rows(self, total_rows: int) -> None:
        self._updating_grid = True
        eski = self.fis_grid.rowCount()
        self.fis_grid.setRowCount(total_rows)
        for r in range(eski, total_rows):
            self._init_empty_fis_row(r)
        self._updating_grid = False

    def _init_empty_fis_row(self, r: int) -> None:
        for c in range(9):
            it = self.fis_grid.item(r, c)
            if not it:
                it = QtWidgets.QTableWidgetItem("")
                self.fis_grid.setItem(r, c, it)
            else:
                it.setText("")
            if c == 1:
                it.setFlags(it.flags() & ~QtCore.Qt.ItemIsEditable)
                it.setBackground(QtGui.QColor("#F4F6F9"))
            if c in (6, 7, 8):
                it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)

    def new_voucher(self) -> None:
        self.aktif_fis_id = None
        self.spn_fis_no.setValue(self.repo.next_fis_no(self.firma_id))
        self.cmb_fis_turu.setCurrentIndex(0)
        self.dt_fis_tarih.setDate(QtCore.QDate.currentDate())
        self.txt_fis_aciklama.clear()
        self.lbl_fis_durum.setText("YENİ FİŞ [F2 ile Kaydet]")
        self.lbl_fis_durum.setStyleSheet(
            "background:#E3F2FD; color:#0D47A1; padding:4px 8px; border-radius:3px; font-weight:bold;"
        )
        self._updating_grid = True
        self.fis_grid.setRowCount(30)
        for r in range(30):
            self._init_empty_fis_row(r)
        self._updating_grid = False
        self.fis_grid.setCurrentCell(0, 0)
        self.recalc_fis_totals()

    def load_voucher(self, fis_id: int) -> None:
        fis = self.repo.get_muhasebe_fisi(fis_id)
        if not fis:
            return
        self.aktif_fis_id = fis_id
        idx = self.cmb_fis_turu.findData(fis["fis_turu"])
        if idx >= 0:
            self.cmb_fis_turu.setCurrentIndex(idx)
        self.spn_fis_no.setValue(int(fis["fis_no"]))
        self.dt_fis_tarih.setDate(QtCore.QDate.fromString(fis["tarih"], "yyyy-MM-dd"))
        self.txt_fis_aciklama.setText(fis["aciklama"] or "")
        self.lbl_fis_durum.setText(f"DÜZENLENİYOR — Fiş #{fis['fis_no']} (Yevmiye #{fis['yevmiye_no']})")
        self.lbl_fis_durum.setStyleSheet(
            "background:#FFF9C4; color:#5D4037; padding:4px 8px; border-radius:3px; font-weight:bold;"
        )

        satirlar = fis["satirlar"]
        toplam_satir = max(30, len(satirlar) + 8)
        self._updating_grid = True
        self.fis_grid.setRowCount(toplam_satir)
        for r in range(toplam_satir):
            self._init_empty_fis_row(r)
        for r, s in enumerate(satirlar):
            self.fis_grid.item(r, 0).setText(s["hesap_kodu"])
            self.fis_grid.item(r, 1).setText(s["hesap_adi"])
            self.fis_grid.item(r, 2).setText(s["evrak_tarihi"])
            self.fis_grid.item(r, 3).setText(s["evrak_no"])
            self.fis_grid.item(r, 4).setText(s["belge_turu"])
            self.fis_grid.item(r, 5).setText(s["aciklama"])
            self.fis_grid.item(r, 6).setText(fmt_money(s["borc"]) if float(s["borc"]) > 0 else "")
            self.fis_grid.item(r, 7).setText(fmt_money(s["alacak"]) if float(s["alacak"]) > 0 else "")
            self.fis_grid.item(r, 8).setText(str(int(s["kdv_orani"])))
        self._updating_grid = False
        self.recalc_fis_totals()
        self.tabs.setCurrentIndex(0)

    def _on_fis_cell_changed(self, item: QtWidgets.QTableWidgetItem) -> None:
        if self._updating_grid:
            return
        r = item.row()
        c = item.column()
        self._updating_grid = True
        try:
            if c == 0:
                kod = item.text().strip()
                if kod:
                    hesap = self.repo.get_hesap(self.firma_id, kod)
                    if hesap and int(hesap["detay"]) == 1:
                        self._apply_account_to_row(r, hesap)
                    else:
                        dlg = HesapRehberiDialog(
                            self.repo, self.firma_id, baslangic_arama=kod, sadece_detay_secilebilir=True, parent=self
                        )
                        if dlg.exec_() == QtWidgets.QDialog.Accepted and dlg.secilen_hesap:
                            self._apply_account_to_row(r, dlg.secilen_hesap)
                        else:
                            item.setText("")
                            self.fis_grid.item(r, 1).setText("")
                else:
                    self.fis_grid.item(r, 1).setText("")
            elif c in (6, 7):
                val = _parse_num(item.text())
                item.setText(fmt_money(val) if val > 0 else "")
                # Aynı satırda hem borç hem alacak olmasın
                other_col = 7 if c == 6 else 6
                if val > 0 and self.fis_grid.item(r, other_col):
                    self.fis_grid.item(r, other_col).setText("")
        finally:
            self._updating_grid = False
        self.recalc_fis_totals()

    def _apply_account_to_row(self, r: int, hesap: dict[str, Any]) -> None:
        self.fis_grid.item(r, 0).setText(hesap["kod"])
        self.fis_grid.item(r, 1).setText(hesap["ad"])
        self.fis_grid.item(r, 8).setText(str(int(hesap.get("kdv_orani", 0))))

        # Zirve seri giriş kolaylığı: Evrak tarihi, no, belge türü ve açıklamayı üst satırdan otomatik taşı
        fis_tar = self.dt_fis_tarih.date().toString("yyyy-MM-dd")
        if not self.fis_grid.item(r, 2).text().strip():
            ust_tar = self.fis_grid.item(r - 1, 2).text().strip() if r > 0 else ""
            self.fis_grid.item(r, 2).setText(ust_tar or fis_tar)
        if not self.fis_grid.item(r, 3).text().strip() and r > 0:
            self.fis_grid.item(r, 3).setText(self.fis_grid.item(r - 1, 3).text())
        if not self.fis_grid.item(r, 4).text().strip():
            ust_blg = self.fis_grid.item(r - 1, 4).text().strip() if r > 0 else ""
            self.fis_grid.item(r, 4).setText(ust_blg or "FT")
        if not self.fis_grid.item(r, 5).text().strip():
            ust_ack = self.fis_grid.item(r - 1, 5).text().strip() if r > 0 else ""
            self.fis_grid.item(r, 5).setText(ust_ack or self.txt_fis_aciklama.text().strip())

    def recalc_fis_totals(self) -> tuple[float, float]:
        borc = 0.0
        alacak = 0.0
        for r in range(self.fis_grid.rowCount()):
            b_it = self.fis_grid.item(r, 6)
            a_it = self.fis_grid.item(r, 7)
            borc += _parse_num(b_it.text() if b_it else "")
            alacak += _parse_num(a_it.text() if a_it else "")
        borc = round(borc, 2)
        alacak = round(alacak, 2)
        fark = round(borc - alacak, 2)

        self.lbl_top_borc.setText(f"BORÇ: {fmt_money(borc)} TL")
        self.lbl_top_alacak.setText(f"ALACAK: {fmt_money(alacak)} TL")

        fis_turu = self.cmb_fis_turu.currentData()
        if abs(fark) < 0.009:
            self.lbl_fark.setText("DENGEDE (0,00 TL)")
            self.lbl_fark.setStyleSheet(
                "font-size:13px; font-weight:bold; padding:4px 10px; border-radius:4px; background:#E8F5E9; color:#2E7D32;"
            )
        elif fis_turu == "TAHSIL" and fark < 0:
            self.lbl_fark.setText(f"TAHSİL FİŞİ: {fmt_money(abs(fark))} TL 100.01 Kasaya Borç Yazılacak")
            self.lbl_fark.setStyleSheet(
                "font-size:12px; font-weight:bold; padding:4px 10px; border-radius:4px; background:#E3F2FD; color:#0D47A1;"
            )
        elif fis_turu == "TEDIYE" and fark > 0:
            self.lbl_fark.setText(f"TEDİYE FİŞİ: {fmt_money(fark)} TL 100.01 Kasaya Alacak Yazılacak")
            self.lbl_fark.setStyleSheet(
                "font-size:12px; font-weight:bold; padding:4px 10px; border-radius:4px; background:#E3F2FD; color:#0D47A1;"
            )
        else:
            eksik_taraf = "Alacak Eksik" if fark > 0 else "Borç Eksik"
            self.lbl_fark.setText(f"FARK: {fmt_money(abs(fark))} TL ({eksik_taraf})")
            self.lbl_fark.setStyleSheet(
                "font-size:13px; font-weight:bold; padding:4px 10px; border-radius:4px; background:#FFEBEE; color:#C62828;"
            )
        return borc, alacak

    def ayir_kdv(
        self,
        ic_yuzde: bool = False,
        kdv_orani: int | None = None,
        zorla_yon: str | None = None,
    ) -> bool:
        """Ctrl+K / Ctrl+1..3 (Hariç) veya Alt+K / Alt+1..3 (Dahil) ile 191 / 391 KDV satırı oluşturur."""
        if self.tabs.currentIndex() != 0:
            return False
        r = self.fis_grid.currentRow()
        if r < 0:
            return False
        kod = self.fis_grid.item(r, 0).text().strip()
        borc = _parse_num(self.fis_grid.item(r, 6).text())
        alacak = _parse_num(self.fis_grid.item(r, 7).text())
        tutar = borc if borc > 0 else alacak
        if not kod or tutar <= 0:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.information(
                    self, "KDV Ayırma", "Önce satıra hesap kodunu ve Borç/Alacak tutarını giriniz."
                )
            return False

        if kdv_orani is not None and kdv_orani > 0:
            oran = int(kdv_orani)
        else:
            oran = int(_parse_num(self.fis_grid.item(r, 8).text()) or 20)
            if oran <= 0:
                oran = 20

        if ic_yuzde:
            matrah = round(tutar / (1.0 + oran / 100.0), 2)
            kdv_tutar = round(tutar - matrah, 2)
        else:
            matrah = tutar
            kdv_tutar = round(tutar * oran / 100.0, 2)

        if zorla_yon == "ALIS":
            satis_mi = False
            borc_tarafi = True
        elif zorla_yon == "SATIS":
            satis_mi = True
            borc_tarafi = False
        else:
            satis_mi = kod.startswith("60") or (alacak > 0 and not kod.startswith(("15", "7")))
            borc_tarafi = borc > 0

        kdv_kod = f"391.{oran:02d}" if satis_mi else f"191.{oran:02d}"
        kdv_ad = f"%{oran} HESAPLANAN KDV" if satis_mi else f"%{oran} İNDİRİLECEK KDV"
        kdv_hesap = self.repo.ensure_alt_hesap(
            self.firma_id, kdv_kod, kdv_ad, "PASIF" if satis_mi else "AKTIF", oran
        )

        # Boş satır bul veya altına satır aç
        hedef_r = r + 1
        if hedef_r >= self.fis_grid.rowCount():
            self._ensure_grid_rows(hedef_r + 5)
        elif self.fis_grid.item(hedef_r, 0).text().strip():
            self.fis_grid.insertRow(hedef_r)
            self._updating_grid = True
            self._init_empty_fis_row(hedef_r)
            self._updating_grid = False

        self._updating_grid = True
        self.fis_grid.item(r, 8).setText(str(oran))
        if ic_yuzde or zorla_yon in ("ALIS", "SATIS"):
            if borc_tarafi:
                self.fis_grid.item(r, 6).setText(fmt_money(matrah))
                self.fis_grid.item(r, 7).setText("0.00")
            else:
                self.fis_grid.item(r, 6).setText("0.00")
                self.fis_grid.item(r, 7).setText(fmt_money(matrah))
        self.fis_grid.item(hedef_r, 0).setText(kdv_hesap["kod"])
        self.fis_grid.item(hedef_r, 1).setText(kdv_hesap["ad"])
        self.fis_grid.item(hedef_r, 2).setText(self.fis_grid.item(r, 2).text())
        self.fis_grid.item(hedef_r, 3).setText(self.fis_grid.item(r, 3).text())
        self.fis_grid.item(hedef_r, 4).setText(self.fis_grid.item(r, 4).text() or "FT")
        self.fis_grid.item(hedef_r, 5).setText(self.fis_grid.item(r, 5).text() or kdv_ad)
        if borc_tarafi:
            self.fis_grid.item(hedef_r, 6).setText(fmt_money(kdv_tutar))
            self.fis_grid.item(hedef_r, 7).setText("0.00")
        else:
            self.fis_grid.item(hedef_r, 6).setText("0.00")
            self.fis_grid.item(hedef_r, 7).setText(fmt_money(kdv_tutar))
        self.fis_grid.item(hedef_r, 8).setText(str(oran))
        self._updating_grid = False
        self.recalc_fis_totals()
        return True

    def ayir_kdv_ve_kapat(
        self,
        islem_tipi: str,
        ic_yuzde: bool = False,
        kdv_orani: int | None = None,
    ) -> None:
        """Zirve Finansman kısayolu: Alış/Satış satırında KDV ayrıştırır ve ilgili karşı hesaba (320/120/100/102) kapatır."""
        if not self.ayir_kdv(ic_yuzde=ic_yuzde, kdv_orani=kdv_orani, zorla_yon=islem_tipi):
            return

        secili_kapatma = self.cmb_kapatma_hesabi.currentText().strip()
        if islem_tipi == "ALIS":
            if secili_kapatma.startswith(("100", "102", "320", "329", "331")):
                karsi_kod = secili_kapatma
            else:
                karsi_kod = "320.01"
                self.cmb_kapatma_hesabi.setCurrentText(karsi_kod)
            self.repo.ensure_alt_hesap(self.firma_id, karsi_kod, "SATICILAR", "PASIF")
        else:
            if secili_kapatma.startswith(("100", "102", "108", "120", "121")):
                karsi_kod = secili_kapatma
            else:
                karsi_kod = "120.01"
                self.cmb_kapatma_hesabi.setCurrentText(karsi_kod)
            self.repo.ensure_alt_hesap(self.firma_id, karsi_kod, "ALICILAR", "AKTIF")

        self.kapat_fis_bakiyesi()

    def kapat_fis_bakiyesi(self) -> None:
        """Ctrl+B ile fişin açık kalan Borç/Alacak farkını karşı hesaba yazar."""
        if self.tabs.currentIndex() != 0:
            return
        borc, alacak = self.recalc_fis_totals()
        fark = round(borc - alacak, 2)
        if abs(fark) < 0.009:
            return

        # İlk boş satırı bul
        bos_r = -1
        referans_r = 0
        for r in range(self.fis_grid.rowCount()):
            kod = self.fis_grid.item(r, 0).text().strip()
            b = _parse_num(self.fis_grid.item(r, 6).text())
            a = _parse_num(self.fis_grid.item(r, 7).text())
            if kod and b == 0 and a == 0:
                bos_r = r
                break
            if not kod and b == 0 and a == 0 and bos_r == -1:
                bos_r = r
            if kod:
                referans_r = r

        if bos_r == -1:
            bos_r = self.fis_grid.rowCount()
            self._ensure_grid_rows(bos_r + 5)

        mevcut_kod = self.fis_grid.item(bos_r, 0).text().strip()
        hedef_kod = mevcut_kod or self.cmb_kapatma_hesabi.currentText().strip() or "100.01"
        hesap = self.repo.ensure_alt_hesap(self.firma_id, hedef_kod, "KAPATMA HESABI", "AKTIF")

        self._updating_grid = True
        self._apply_account_to_row(bos_r, hesap)
        if referans_r >= 0:
            self.fis_grid.item(bos_r, 2).setText(self.fis_grid.item(referans_r, 2).text())
            self.fis_grid.item(bos_r, 3).setText(self.fis_grid.item(referans_r, 3).text())
            self.fis_grid.item(bos_r, 5).setText(self.fis_grid.item(referans_r, 5).text() or "Bakiye Kapama")
        if fark > 0:
            self.fis_grid.item(bos_r, 7).setText(fmt_money(fark))
        else:
            self.fis_grid.item(bos_r, 6).setText(fmt_money(abs(fark)))
        self._updating_grid = False
        self.recalc_fis_totals()

    def save_current_voucher(self) -> None:
        satirlar: list[dict[str, Any]] = []
        for r in range(self.fis_grid.rowCount()):
            kod = self.fis_grid.item(r, 0).text().strip()
            borc = _parse_num(self.fis_grid.item(r, 6).text())
            alacak = _parse_num(self.fis_grid.item(r, 7).text())
            if not kod and borc == 0 and alacak == 0:
                continue
            satirlar.append(
                {
                    "hesap_kodu": kod,
                    "evrak_tarihi": self.fis_grid.item(r, 2).text().strip(),
                    "evrak_no": self.fis_grid.item(r, 3).text().strip(),
                    "belge_turu": self.fis_grid.item(r, 4).text().strip() or "FT",
                    "aciklama": self.fis_grid.item(r, 5).text().strip(),
                    "borc": borc,
                    "alacak": alacak,
                    "kdv_orani": _parse_num(self.fis_grid.item(r, 8).text()),
                }
            )
        try:
            kayit_id = self.repo.save_muhasebe_fisi(
                firma_id=self.firma_id,
                fis_turu=self.cmb_fis_turu.currentData(),
                tarih=self.dt_fis_tarih.date().toString("yyyy-MM-dd"),
                aciklama=self.txt_fis_aciklama.text(),
                satirlar=satirlar,
                fis_id=self.aktif_fis_id,
                fis_no=self.spn_fis_no.value(),
            )
            self.veri_degisti.emit()
            self.refresh_all()
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.information(
                    self,
                    "Muhasebe Fişi Kaydedildi [F2]",
                    f"Fiş başarıyla kaydedildi (Kayıt ID: {kayit_id}). Yeni fiş ekranı açılıyor.",
                )
            self.new_voucher()
        except Exception as exc:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Fiş Kayıt Kontrol Uyarısı", str(exc))

    # ------------------------------------------------------------------
    # SEKME 2: FİŞ LİSTESİ [Ctrl+F]
    # ------------------------------------------------------------------
    def _build_fis_listesi_tab(self) -> None:
        page = QtWidgets.QWidget()
        vbox = QtWidgets.QVBoxLayout(page)

        flt = QtWidgets.QHBoxLayout()
        flt.addWidget(QtWidgets.QLabel("Fiş Türü:"))
        self.cmb_liste_turu = QtWidgets.QComboBox()
        self.cmb_liste_turu.addItem("Tümü", "TUMU")
        for kod, etiket in FIS_TURLERI:
            self.cmb_liste_turu.addItem(etiket, kod)
        self.cmb_liste_turu.currentIndexChanged.connect(self.refresh_fis_listesi)
        flt.addWidget(self.cmb_liste_turu)

        flt.addWidget(QtWidgets.QLabel("Arama:"))
        self.txt_liste_ara = QtWidgets.QLineEdit()
        self.txt_liste_ara.setPlaceholderText("Fiş no, açıklama veya kaynak modül ara...")
        self.txt_liste_ara.textChanged.connect(self.refresh_fis_listesi)
        flt.addWidget(self.txt_liste_ara, 1)

        btn_yev_no = QtWidgets.QPushButton("Yevmiye Maddelerini Yeniden Numarala")
        btn_yev_no.clicked.connect(self._renumber_yevmiye_ui)
        flt.addWidget(btn_yev_no)

        btn_csv = QtWidgets.QPushButton("CSV Aktar")
        btn_csv.clicked.connect(lambda: export_table_to_csv(self, self.tbl_fis_listesi, "muhasebe_fis_listesi.csv"))
        flt.addWidget(btn_csv)
        vbox.addLayout(flt)

        self.tbl_fis_listesi = QtWidgets.QTableWidget(0, 7)
        self.tbl_fis_listesi.setHorizontalHeaderLabels(
            ["Tarih", "Fiş No", "Yevmiye Madde", "Fiş Türü", "Kaynak Modül", "Açıklama", "Toplam Tutar (TL)"]
        )
        self.tbl_fis_listesi.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_fis_listesi.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_fis_listesi.setAlternatingRowColors(True)
        self.tbl_fis_listesi.verticalHeader().setVisible(False)
        self.tbl_fis_listesi.horizontalHeader().setSectionResizeMode(5, QtWidgets.QHeaderView.Stretch)
        self.tbl_fis_listesi.doubleClicked.connect(self._open_selected_voucher)
        self.tbl_fis_listesi.setContextMenuPolicy(QtCore.Qt.ContextMenuPolicy.CustomContextMenu)
        self.tbl_fis_listesi.customContextMenuRequested.connect(self._on_fis_listesi_context_menu)
        vbox.addWidget(self.tbl_fis_listesi, 1)

        info = QtWidgets.QLabel("İpucu: Herhangi bir fişe çift tıklayarak Fiş İşlemleri ekranında açıp düzenleyebilirsiniz.")
        info.setStyleSheet("color:#455A64; font-style:italic;")
        vbox.addWidget(info)

        self.tabs.addTab(page, "2. 📋 Fiş Listesi [Ctrl+F]")

    def refresh_fis_listesi(self) -> None:
        rows = self.repo.list_muhasebe_fisleri(
            self.firma_id,
            fis_turu=self.cmb_liste_turu.currentData(),
            arama=self.txt_liste_ara.text(),
        )
        self.tbl_fis_listesi.setRowCount(len(rows))
        for i, r in enumerate(rows):
            vals = [
                r["tarih"],
                str(r["fis_no"]),
                str(r["yevmiye_no"]),
                r["fis_turu"],
                r["kaynak_modul"],
                r["aciklama"],
                fmt_money(r["toplam_borc"]),
            ]
            for c_i, val in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(val)
                if c_i == 0:
                    it.setData(QtCore.Qt.UserRole, int(r["id"]))
                if c_i == 6:
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                self.tbl_fis_listesi.setItem(i, c_i, it)

    def _open_selected_voucher(self) -> None:
        r = self.tbl_fis_listesi.currentRow()
        if r >= 0 and self.tbl_fis_listesi.item(r, 0):
            fid = int(self.tbl_fis_listesi.item(r, 0).data(QtCore.Qt.UserRole))
            self.load_voucher(fid)

    def _renumber_yevmiye_ui(self) -> None:
        adet = self.repo.renumber_yevmiye(self.firma_id)
        self.refresh_all()
        if QtWidgets.QApplication.platformName() != "offscreen":
            QtWidgets.QMessageBox.information(
                self, "Yevmiye Numaralama", f"Toplam {adet} adet muhasebe fişi tarih sırasına göre numaralandırıldı."
            )

    # ------------------------------------------------------------------
    # SEKME 3: TEKDÜZEN HESAP PLANI (TDHP) - SARI ALT HESAPLI
    # ------------------------------------------------------------------
    def _build_tdhp_tab(self) -> None:
        page = QtWidgets.QWidget()
        vbox = QtWidgets.QVBoxLayout(page)

        top = QtWidgets.QHBoxLayout()
        top.addWidget(QtWidgets.QLabel("Hesap Ara:"))
        self.txt_tdhp_ara = QtWidgets.QLineEdit()
        self.txt_tdhp_ara.setPlaceholderText("Hesap kodu veya hesap adı yazın (Örn: 153, 600, KDV)...")
        self.txt_tdhp_ara.textChanged.connect(self.refresh_tdhp)
        top.addWidget(self.txt_tdhp_ara, 1)

        btn_csv = QtWidgets.QPushButton("Hesap Planını CSV Aktar")
        btn_csv.clicked.connect(lambda: export_table_to_csv(self, self.tbl_tdhp, "tekduzen_hesap_plani.csv"))
        top.addWidget(btn_csv)
        vbox.addLayout(top)

        self.tbl_tdhp = QtWidgets.QTableWidget(0, 7)
        self.tbl_tdhp.setHorizontalHeaderLabels(
            ["Hesap Kodu", "Hesap Adı", "Karakter", "Detay (Alt Hesap)", "KDV %", "Borç Toplamı", "Alacak Toplamı"]
        )
        self.tbl_tdhp.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_tdhp.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_tdhp.verticalHeader().setVisible(False)
        self.tbl_tdhp.horizontalHeader().setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
        self.tbl_tdhp.itemSelectionChanged.connect(self._fill_tdhp_form_from_selection)
        self.tbl_tdhp.doubleClicked.connect(self.open_muavin_for_current)
        self.tbl_tdhp.setContextMenuPolicy(QtCore.Qt.ContextMenuPolicy.CustomContextMenu)
        self.tbl_tdhp.customContextMenuRequested.connect(self._on_tdhp_context_menu)
        vbox.addWidget(self.tbl_tdhp, 1)

        grp = QtWidgets.QGroupBox("Hesap / Alt Hesap Ekle veya Güncelle [F3 Yeni / F2 Kaydet]")
        gl = QtWidgets.QHBoxLayout(grp)
        self.txt_hp_kod = QtWidgets.QLineEdit()
        self.txt_hp_kod.setPlaceholderText("Örn: 120.02")
        self.txt_hp_kod.setMaximumWidth(120)
        self.txt_hp_ad = QtWidgets.QLineEdit()
        self.txt_hp_ad.setPlaceholderText("Hesap adı...")
        self.cmb_hp_tip = QtWidgets.QComboBox()
        self.cmb_hp_tip.addItems(["AKTIF", "PASIF", "GELIR", "GIDER", "MALIYET", "NAZIM"])
        self.cmb_hp_kdv = QtWidgets.QComboBox()
        for o in KDV_ORANLARI:
            self.cmb_hp_kdv.addItem(f"%{o}", o)

        btn_hp_kaydet = QtWidgets.QPushButton("Hesabı Kaydet [F2]")
        btn_hp_kaydet.setObjectName("PrimaryBtn")
        btn_hp_kaydet.clicked.connect(self.save_tdhp_account)

        btn_hp_sil = QtWidgets.QPushButton("Hesabı Sil")
        btn_hp_sil.setObjectName("DangerBtn")
        btn_hp_sil.clicked.connect(self.delete_tdhp_account)

        gl.addWidget(QtWidgets.QLabel("Kod:"))
        gl.addWidget(self.txt_hp_kod)
        gl.addWidget(QtWidgets.QLabel("Hesap Adı:"))
        gl.addWidget(self.txt_hp_ad, 1)
        gl.addWidget(QtWidgets.QLabel("Tip:"))
        gl.addWidget(self.cmb_hp_tip)
        gl.addWidget(QtWidgets.QLabel("KDV:"))
        gl.addWidget(self.cmb_hp_kdv)
        gl.addWidget(btn_hp_kaydet)
        gl.addWidget(btn_hp_sil)
        vbox.addWidget(grp)

        self.tabs.addTab(page, "3. 📑 Tekdüzen Hesap Planı (TDHP)")

    def refresh_tdhp(self) -> None:
        rows = self.repo.list_hesap_plani(self.firma_id, arama=self.txt_tdhp_ara.text())
        self.tbl_tdhp.setRowCount(len(rows))
        sari = QtGui.QColor(COLORS["tdhp_alt_bg"])
        beyaz = QtGui.QColor(COLORS["tdhp_ana_bg"])
        kalin = QtGui.QFont("DejaVu Sans", 10, QtGui.QFont.Bold)

        for i, h in enumerate(rows):
            detay = int(h["detay"]) == 1
            bg = sari if detay else beyaz
            vals = [
                h["kod"],
                ("    " + h["ad"]) if "." in h["kod"] else h["ad"],
                h["tip"],
                "Evet (Alt Hesap)" if detay else "Hayır (Ana Hesap)",
                f"%{int(h['kdv_orani'])}",
                fmt_money(h["toplam_borc"]),
                fmt_money(h["toplam_alacak"]),
            ]
            for c_i, val in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(val)
                it.setBackground(bg)
                if not detay:
                    it.setFont(kalin)
                if c_i in (4, 5, 6):
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                if c_i == 0:
                    it.setData(QtCore.Qt.UserRole, h)
                self.tbl_tdhp.setItem(i, c_i, it)

    def _fill_tdhp_form_from_selection(self) -> None:
        r = self.tbl_tdhp.currentRow()
        if r < 0 or not self.tbl_tdhp.item(r, 0):
            return
        h = self.tbl_tdhp.item(r, 0).data(QtCore.Qt.UserRole)
        self.txt_hp_kod.setText(h["kod"])
        self.txt_hp_ad.setText(h["ad"])
        idx = self.cmb_hp_tip.findText(h["tip"])
        if idx >= 0:
            self.cmb_hp_tip.setCurrentIndex(idx)
        k_idx = self.cmb_hp_kdv.findData(int(h["kdv_orani"]))
        if k_idx >= 0:
            self.cmb_hp_kdv.setCurrentIndex(k_idx)

    def save_tdhp_account(self) -> None:
        try:
            self.repo.upsert_hesap(
                self.firma_id,
                self.txt_hp_kod.text(),
                self.txt_hp_ad.text(),
                self.cmb_hp_tip.currentText(),
                1,
                float(self.cmb_hp_kdv.currentData()),
            )
            self.refresh_tdhp()
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.information(self, "Hesap Planı", "Hesap planı kaydı güncellendi.")
        except Exception as exc:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Hesap Planı Hatası", str(exc))

    def delete_tdhp_account(self) -> None:
        kod = self.txt_hp_kod.text().strip()
        if not kod:
            return
        try:
            self.repo.delete_hesap(self.firma_id, kod)
            self.refresh_tdhp()
        except Exception as exc:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Silinemez", str(exc))

    # ------------------------------------------------------------------
    # SEKME 4: MİZAN
    # ------------------------------------------------------------------
    def _build_mizan_tab(self) -> None:
        page = QtWidgets.QWidget()
        vbox = QtWidgets.QVBoxLayout(page)

        bar = QtWidgets.QHBoxLayout()
        self.chk_mizan_tum = QtWidgets.QCheckBox("Hareket görmeyen hesapları da göster")
        self.chk_mizan_tum.toggled.connect(self.refresh_mizan)
        bar.addWidget(self.chk_mizan_tum)
        bar.addStretch(1)

        # Zirve Masaüstü: Yapay Zekâ / Otomatik Kural Destekli Mizan Kontrolü
        btn_mizan_kontrol = QtWidgets.QPushButton("🛡️ Mizan Kontrol (TDHP/VUK/TMS)")
        btn_mizan_kontrol.setObjectName("SuccessBtn")
        btn_mizan_kontrol.setToolTip("Ters bakiyeleri, bakiye vermemesi gereken hesapları ve e-Defter uyumsuzluklarını denetle")
        btn_mizan_kontrol.clicked.connect(self.open_mizan_kontrol_dialog)
        bar.addWidget(btn_mizan_kontrol)

        btn_pdf = QtWidgets.QPushButton("[F8] Resmi Mizan Yazdır / PDF")
        btn_pdf.setObjectName("PrimaryBtn")
        btn_pdf.clicked.connect(self.print_mizan)
        bar.addWidget(btn_pdf)

        btn_csv = QtWidgets.QPushButton("CSV (LibreOffice) Aktar")
        btn_csv.clicked.connect(lambda: export_table_to_csv(self, self.tbl_mizan, "genel_mizan.csv"))
        bar.addWidget(btn_csv)
        vbox.addLayout(bar)

        self.tbl_mizan = QtWidgets.QTableWidget(0, 6)
        self.tbl_mizan.setHorizontalHeaderLabels(
            ["Hesap Kodu", "Hesap Adı", "Borç Toplamı", "Alacak Toplamı", "Borç Bakiyesi", "Alacak Bakiyesi"]
        )
        self.tbl_mizan.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_mizan.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_mizan.verticalHeader().setVisible(False)
        self.tbl_mizan.horizontalHeader().setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
        self.tbl_mizan.doubleClicked.connect(self.open_muavin_for_current)
        self.tbl_mizan.setContextMenuPolicy(QtCore.Qt.ContextMenuPolicy.CustomContextMenu)
        self.tbl_mizan.customContextMenuRequested.connect(self._on_mizan_context_menu)
        vbox.addWidget(self.tbl_mizan, 1)

        self.lbl_mizan_toplam = QtWidgets.QLabel()
        self.lbl_mizan_toplam.setStyleSheet(
            "background:#FFF9C4; color:#16324F; border:1px solid #C5D1DE; padding:6px 10px; font-weight:bold;"
        )
        vbox.addWidget(self.lbl_mizan_toplam)

        self.tabs.addTab(page, "4. ⚖️ Genel Mizan Cetveli")

    def refresh_mizan(self) -> None:
        rows = self.repo.get_mizan(
            self.firma_id, sadece_hareket_gorenler=not self.chk_mizan_tum.isChecked()
        )
        self.tbl_mizan.setRowCount(len(rows))
        kalin = QtGui.QFont("DejaVu Sans", 10, QtGui.QFont.Bold)
        ana_bg = QtGui.QColor("#EEF3F9")

        genel_b = 0.0
        genel_a = 0.0
        genel_bb = 0.0
        genel_ab = 0.0

        for i, m in enumerate(rows):
            ana_mi = "." not in m["kod"]
            if ana_mi:
                genel_b += m["borc"]
                genel_a += m["alacak"]
                genel_bb += m["borc_bakiye"]
                genel_ab += m["alacak_bakiye"]
            vals = [
                m["kod"],
                m["ad"] if ana_mi else f"    {m['ad']}",
                fmt_money(m["borc"]),
                fmt_money(m["alacak"]),
                fmt_money(m["borc_bakiye"]) if m["borc_bakiye"] > 0 else "",
                fmt_money(m["alacak_bakiye"]) if m["alacak_bakiye"] > 0 else "",
            ]
            for c_i, val in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(val)
                if ana_mi:
                    it.setFont(kalin)
                    it.setBackground(ana_bg)
                if c_i >= 2:
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                self.tbl_mizan.setItem(i, c_i, it)

        self.lbl_mizan_toplam.setText(
            f"GENEL MİZAN TOPLAMI (Ana Hesaplar)  —  "
            f"Borç: {fmt_money(genel_b)} TL  |  Alacak: {fmt_money(genel_a)} TL  |  "
            f"Borç Bakiyesi: {fmt_money(genel_bb)} TL  |  Alacak Bakiyesi: {fmt_money(genel_ab)} TL"
        )

    def print_mizan(self) -> None:
        firma = self.repo.get_firma(self.firma_id) or {}
        rows = self.repo.get_mizan(self.firma_id, sadece_hareket_gorenler=True)
        trs = []
        gb = ga = gbb = gab = 0.0
        for m in rows:
            ana = "." not in m["kod"]
            if ana:
                gb += m["borc"]
                ga += m["alacak"]
                gbb += m["borc_bakiye"]
                gab += m["alacak_bakiye"]
            cls = ' class="bold-row"' if ana else ""
            trs.append(
                f"<tr{cls}><td>{m['kod']}</td><td>{m['ad']}</td>"
                f"<td class='num'>{fmt_money(m['borc'])}</td>"
                f"<td class='num'>{fmt_money(m['alacak'])}</td>"
                f"<td class='num'>{fmt_money(m['borc_bakiye'])}</td>"
                f"<td class='num'>{fmt_money(m['alacak_bakiye'])}</td></tr>"
            )
        trs.append(
            f"<tr class='total-row'><td colspan='2'>GENEL MİZAN TOPLAMI</td>"
            f"<td class='num'>{fmt_money(gb)}</td><td class='num'>{fmt_money(ga)}</td>"
            f"<td class='num'>{fmt_money(gbb)}</td><td class='num'>{fmt_money(gab)}</td></tr>"
        )
        govde = (
            "<table><thead><tr><th>Kod</th><th>Hesap Adı</th><th>Borç</th><th>Alacak</th>"
            f"<th>Borç Bakiyesi</th><th>Alacak Bakiyesi</th></tr></thead><tbody>{''.join(trs)}</tbody></table>"
        )
        html = build_report_html(firma, "GENEL MİZAN CETVELİ", f"Rapor Tarihi: {date.today()}", govde)
        HtmlReportDialog("Resmi Mizan Önizleme", html, "genel_mizan.pdf", parent=self).exec_()

    def open_mizan_kontrol_dialog(self) -> None:
        """Zirve Masaüstü / Finansman: Mizan Kontrol Servisi Penceresini açar."""
        dlg = ZirveMizanKontrolDialog(self.repo, self.firma_id, parent=self)
        dlg.exec_()

    # ------------------------------------------------------------------
    # SEKME 5: RESMİ YEVMİYE DEFTERİ
    # ------------------------------------------------------------------
    def _build_yevmiye_tab(self) -> None:
        page = QtWidgets.QWidget()
        vbox = QtWidgets.QVBoxLayout(page)
        top = QtWidgets.QHBoxLayout()
        top.addWidget(QtWidgets.QLabel("Resmi Yevmiye Defteri Madde Dökümü"))
        top.addStretch(1)
        btn_pdf = QtWidgets.QPushButton("[F8] Yevmiye Defteri PDF / Yazdır")
        btn_pdf.setObjectName("PrimaryBtn")
        btn_pdf.clicked.connect(self.print_yevmiye)
        top.addWidget(btn_pdf)
        vbox.addLayout(top)

        self.txt_yevmiye_html = QtWidgets.QTextBrowser()
        vbox.addWidget(self.txt_yevmiye_html, 1)
        self.tabs.addTab(page, "5. 📜 Resmi Yevmiye Defteri")

    def _generate_yevmiye_html(self) -> str:
        firma = self.repo.get_firma(self.firma_id) or {}
        maddeler = self.repo.get_yevmiye_dokumu(self.firma_id)
        parts = [
            "<table><thead><tr><th>Madde / Tarih</th><th>Hesap Kodu ve Adı</th><th>Evrak / Açıklama</th><th>Borç (TL)</th><th>Alacak (TL)</th></tr></thead><tbody>"
        ]
        genel_b = 0.0
        genel_a = 0.0
        for m in maddeler:
            parts.append(
                f"<tr class='bold-row'><td colspan='5' style='text-align:center;'>"
                f"────────── Yevmiye Madde No: {m['yevmiye_no']}  |  Tarih: {m['tarih']}  |  Fiş No: {m['fis_no']} ({m['fis_turu']}) ──────────"
                f"</td></tr>"
            )
            for s in m["satirlar"]:
                genel_b += float(s["borc"])
                genel_a += float(s["alacak"])
                girinti = "&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;" if float(s["alacak"]) > 0 else ""
                parts.append(
                    f"<tr><td>{s['evrak_tarihi']}</td>"
                    f"<td>{girinti}<b>{s['hesap_kodu']}</b> {s['hesap_adi']}</td>"
                    f"<td>{s['evrak_no']} - {s['aciklama']}</td>"
                    f"<td class='num'>{fmt_money(s['borc']) if float(s['borc']) > 0 else ''}</td>"
                    f"<td class='num'>{fmt_money(s['alacak']) if float(s['alacak']) > 0 else ''}</td></tr>"
                )
        parts.append(
            f"<tr class='total-row'><td colspan='3'>YEVMİYE DEFTERİ GENEL TOPLAMI</td>"
            f"<td class='num'>{fmt_money(genel_b)}</td><td class='num'>{fmt_money(genel_a)}</td></tr></tbody></table>"
        )
        return build_report_html(firma, "YEVMİYE DEFTERİ", f"Toplam Madde: {len(maddeler)}", "".join(parts))

    def refresh_yevmiye(self) -> None:
        self.txt_yevmiye_html.setHtml(self._generate_yevmiye_html())

    def print_yevmiye(self) -> None:
        HtmlReportDialog("Yevmiye Defteri", self._generate_yevmiye_html(), "yevmiye_defteri.pdf", parent=self).exec_()

    # ------------------------------------------------------------------
    # SEKME 6: BİLANÇO, GELİR TABLOSU VE DÖNEM SONU YANSITMA
    # ------------------------------------------------------------------
    def _build_mali_tablolar_tab(self) -> None:
        page = QtWidgets.QWidget()
        vbox = QtWidgets.QVBoxLayout(page)

        bar = QtWidgets.QHBoxLayout()
        btn_yansit = QtWidgets.QPushButton("7/A Maliyet Hesapları Yansıtma Fişini Otomatik Kes (760/770 -> 631/632)")
        btn_yansit.setObjectName("SuccessBtn")
        btn_yansit.clicked.connect(self._run_yansitma)
        bar.addWidget(btn_yansit)
        bar.addStretch(1)

        btn_print = QtWidgets.QPushButton("[F8] Bilanço ve Gelir Tablosu PDF / Yazdır")
        btn_print.setObjectName("PrimaryBtn")
        btn_print.clicked.connect(self.print_mali_tablolar)
        bar.addWidget(btn_print)
        vbox.addLayout(bar)

        from zirvepardus.ui.raporlar import DipnotlarPanel
        mali_split = QtWidgets.QSplitter(QtCore.Qt.Vertical)
        self.txt_mali_html = QtWidgets.QTextBrowser()
        mali_split.addWidget(self.txt_mali_html)
        self.mali_dipnot_panel = DipnotlarPanel(self.repo, self.firma_id, self)
        self.mali_dipnot_panel.degisti.connect(self.refresh_mali_tablolar)
        mali_split.addWidget(self.mali_dipnot_panel)
        mali_split.setStretchFactor(0, 3)
        mali_split.setStretchFactor(1, 1)
        vbox.addWidget(mali_split, 1)
        self.tabs.addTab(page, "6. 📊 Bilanço ve Gelir Tablosu")

    def _generate_mali_html(self) -> str:
        firma = self.repo.get_firma(self.firma_id) or {}
        bil = self.repo.get_bilanco(self.firma_id)
        gt = self.repo.get_gelir_tablosu(self.firma_id)

        aktif_rows = ["<tr class='bold-row'><td colspan='2'>I. DÖNEN VARLIKLAR</td></tr>"]
        for ad, tut in bil["donen"]:
            aktif_rows.append(f"<tr><td>{ad}</td><td class='num'>{fmt_money(tut)}</td></tr>")
        aktif_rows.append(f"<tr class='bold-row'><td>Dönen Varlıklar Toplamı</td><td class='num'>{fmt_money(bil['top_donen'])}</td></tr>")
        aktif_rows.append("<tr class='bold-row'><td colspan='2'>II. DURAN VARLIKLAR</td></tr>")
        for ad, tut in bil["duran"]:
            aktif_rows.append(f"<tr><td>{ad}</td><td class='num'>{fmt_money(tut)}</td></tr>")
        aktif_rows.append(f"<tr class='bold-row'><td>Duran Varlıklar Toplamı</td><td class='num'>{fmt_money(bil['top_duran'])}</td></tr>")
        aktif_rows.append(f"<tr class='total-row'><td>AKTİF (VARLIKLAR) TOPLAMI</td><td class='num'>{fmt_money(bil['aktif_toplam'])}</td></tr>")

        pasif_rows = ["<tr class='bold-row'><td colspan='2'>III. KISA VADELİ YABANCI KAYNAKLAR</td></tr>"]
        for ad, tut in bil["kvyk"]:
            pasif_rows.append(f"<tr><td>{ad}</td><td class='num'>{fmt_money(tut)}</td></tr>")
        pasif_rows.append(f"<tr class='bold-row'><td>KVYK Toplamı</td><td class='num'>{fmt_money(bil['top_kvyk'])}</td></tr>")
        pasif_rows.append("<tr class='bold-row'><td colspan='2'>IV. UZUN VADELİ YABANCI KAYNAKLAR</td></tr>")
        for ad, tut in bil["uvyk"]:
            pasif_rows.append(f"<tr><td>{ad}</td><td class='num'>{fmt_money(tut)}</td></tr>")
        pasif_rows.append(f"<tr class='bold-row'><td>UVYK Toplamı</td><td class='num'>{fmt_money(bil['top_uvyk'])}</td></tr>")
        pasif_rows.append("<tr class='bold-row'><td colspan='2'>V. ÖZKAYNAKLAR</td></tr>")
        for ad, tut in bil["ozkaynak"]:
            pasif_rows.append(f"<tr><td>{ad}</td><td class='num'>{fmt_money(tut)}</td></tr>")
        pasif_rows.append(f"<tr class='bold-row'><td>Özkaynaklar Toplamı</td><td class='num'>{fmt_money(bil['top_ozkaynak'])}</td></tr>")
        pasif_rows.append(f"<tr class='total-row'><td>PASİF (KAYNAKLAR) TOPLAMI</td><td class='num'>{fmt_money(bil['pasif_toplam'])}</td></tr>")

        gt_rows = []
        for kalem, tut, kalin_mi in gt["satirlar"]:
            cls = " class='bold-row'" if kalin_mi else ""
            gt_rows.append(f"<tr{cls}><td>{kalem}</td><td class='num'>{fmt_money(tut)}</td></tr>")

        self.mali_dipnot_panel.load_for_table("gm_bilanco_gelir")
        dipnot_html = self.mali_dipnot_panel.to_html()
        govde = f"""
        <h3>1. AYRINTILI BİLANÇO (AKTİF = PASİF)</h3>
        <table>
          <tr>
            <td style="width:50%; vertical-align:top; border:none; padding-right:8px;">
              <table><thead><tr><th>AKTİF (VARLIKLAR)</th><th>Tutar (TL)</th></tr></thead><tbody>{''.join(aktif_rows)}</tbody></table>
            </td>
            <td style="width:50%; vertical-align:top; border:none; padding-left:8px;">
              <table><thead><tr><th>PASİF (KAYNAKLAR)</th><th>Tutar (TL)</th></tr></thead><tbody>{''.join(pasif_rows)}</tbody></table>
            </td>
          </tr>
        </table>
        <br/>
        <h3>2. GELİR TABLOSU (600 - 692)</h3>
        <table><thead><tr><th>Gelir Tablosu Kalemi</th><th>Tutar (TL)</th></tr></thead><tbody>{''.join(gt_rows)}</tbody></table>
        {dipnot_html}
        """
        return build_report_html(firma, "BİLANÇO VE GELİR TABLOSU", f"Dönem Sonu Mali Tabloları ({date.today()})", govde)

    def refresh_mali_tablolar(self) -> None:
        self.txt_mali_html.setHtml(self._generate_mali_html())

    def print_mali_tablolar(self) -> None:
        HtmlReportDialog("Bilanço ve Gelir Tablosu", self._generate_mali_html(), "bilanco_gelir_tablosu.pdf", parent=self).exec_()

    def _run_yansitma(self) -> None:
        try:
            fid = self.repo.olustur_yansitma_fisi(self.firma_id, f"{date.today().year}-12-31")
            self.refresh_all()
            self.veri_degisti.emit()
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.information(
                    self, "Yansıtma Fişi Oluşturuldu", f"Dönem sonu 7/A yansıtma mahsup fişi oluşturuldu (Fiş ID: {fid})."
                )
        except Exception as exc:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.information(self, "Yansıtma Bilgisi", str(exc))

    # ------------------------------------------------------------------
    # ORTAK KISAYOL YÖNLENDİRİCİLERİ (F1, F2, F3, F4, F5, F8, SİL)
    # ------------------------------------------------------------------
    def open_zirve_mizan_dialog(self) -> None:
        from zirvepardus.ui.zirve_finansman_dialogs import ZirveMizanDialog

        dlg = ZirveMizanDialog(self.repo, self.firma_id, parent=self)
        dlg.exec_()

    def open_zirve_aylik_ozet_dialog(self) -> None:
        from zirvepardus.ui.zirve_finansman_dialogs import ZirveAylikOzetDialog

        dlg = ZirveAylikOzetDialog(self.repo, self.firma_id, default_hesap_kodu="100.01", parent=self)
        dlg.exec_()

    def open_zirve_kur_gir_dialog(self) -> None:
        from zirvepardus.ui.zirve_finansman_dialogs import ZirveKurGirDialog

        dlg = ZirveKurGirDialog(self.repo, self.firma_id, parent=self)
        dlg.exec_()

    def open_zirve_hesap_plani_dialog(self) -> None:
        from zirvepardus.ui.zirve_finansman_dialogs import ZirveHesapPlaniDialog

        dlg = ZirveHesapPlaniDialog(self.repo, self.firma_id, parent=self)
        dlg.exec_()

    def open_zirve_fis_islemleri_dialog(self) -> None:
        from zirvepardus.ui.zirve_finansman_dialogs import ZirveFisIslemleriDialog

        dlg = ZirveFisIslemleriDialog(self.repo, self.firma_id, parent=self)
        dlg.exec_()
        if dlg.deleted_count:
            self.refresh_all()
            self.veri_degisti.emit()

    def open_zirve_kdv_beyannamesi_dialog(self) -> None:
        from zirvepardus.ui.zirve_finansman_dialogs import ZirveKdvBeyannamesiDialog

        dlg = ZirveKdvBeyannamesiDialog(self.repo, self.firma_id, parent=self)
        dlg.exec_()

    def open_zirve_hizli_fis_dialog(self) -> None:
        from zirvepardus.ui.zirve_finansman_dialogs import ZirveHizliFisDialog

        dlg = ZirveHizliFisDialog(self.repo, self.firma_id, parent=self)
        if dlg.exec_() == QtWidgets.QDialog.Accepted and dlg.saved_fis_id:
            self.refresh_all()
            self.veri_degisti.emit()

    def open_zirve_ustat_fis_dialog(self) -> None:
        from zirvepardus.ui.zirve_finansman_dialogs import ZirveUstatFisDialog

        dlg = ZirveUstatFisDialog(self.repo, self.firma_id, parent=self)
        if dlg.exec_() == QtWidgets.QDialog.Accepted:
            if dlg.transferred_rows:
                self._load_satirlar_into_fis_grid(
                    dlg.transferred_rows,
                    "MAHSUP",
                    dlg.evrak_tarihi_iso,
                    dlg.fis_aciklama,
                )
            if dlg.saved_fis_id:
                self.refresh_all()
                self.veri_degisti.emit()

    def open_zirve_edefter_dialog(self) -> None:
        from zirvepardus.ui.e_defter import ZirveEDefterWidget

        dlg = QtWidgets.QDialog(self)
        dlg.setWindowTitle("Zirve e-Defter V.1.00")
        dlg.resize(1180, 680)
        vl = QtWidgets.QVBoxLayout(dlg)
        vl.setContentsMargins(4, 4, 4, 4)
        w = ZirveEDefterWidget(self.repo, self.firma_id, close_cb=dlg.accept, parent=dlg)
        vl.addWidget(w)
        dlg.exec_()

    def _update_classic_hesap_info(self, row: int, _col: int, _pr: int, _pc: int) -> None:
        if not hasattr(self, "lbl_z_ana_hesap") or row < 0:
            return
        it_kod = self.fis_grid.item(row, 0)
        kod = it_kod.text().strip() if it_kod else ""
        if not kod:
            self.lbl_z_ana_hesap.setText("Ana Hesap : —")
            self.lbl_z_hesap_ismi.setText("Hesap İsmi : —")
            self.lbl_z_hesap_bakiye.setText("Hesap Bakiyesi = 0,00 (B)  |  0,00 (A)")
            return
        ana = kod.split(".")[0] if "." in kod else kod[:3]
        h = self.repo.get_hesap(self.firma_id, kod) or {}
        ad = str(h.get("ad") or "")
        borc = float(h.get("borc_toplam") or 0.0)
        alacak = float(h.get("alacak_toplam") or 0.0)
        fark = round(borc - alacak, 2)
        b_txt = fmt_money(fark) if fark > 0 else "0,00"
        a_txt = fmt_money(abs(fark)) if fark < 0 else "0,00"
        self.lbl_z_ana_hesap.setText(f"Ana Hesap : {ana}")
        self.lbl_z_hesap_ismi.setText(f"Hesap İsmi : {ad or kod}")
        self.lbl_z_hesap_bakiye.setText(f"Hesap Bakiyesi = {b_txt} (B)  |  {a_txt} (A)")

    def _on_tab_changed(self, _idx: int) -> None:
        self.refresh_all()

    def refresh_all(self) -> None:
        self.refresh_kpi_cards()
        self.refresh_fis_listesi()
        self.refresh_tdhp()
        self.refresh_mizan()
        self.refresh_yevmiye()
        self.refresh_mali_tablolar()
        if hasattr(self, "muavin_tab"):
            self.muavin_tab.refresh_muavin()

    def refresh_kpi_cards(self) -> None:
        try:
            fisler = self.repo.list_muhasebe_fisleri(self.firma_id)
            fis_sayisi = len(fisler)
            row = self.repo.conn.execute(
                "SELECT COUNT(*) FROM muhasebe_fis_satirlari s JOIN muhasebe_fisleri f ON f.id = s.fis_id WHERE f.firma_id = ?",
                (self.firma_id,),
            ).fetchone()
            satir_sayisi = int(row[0]) if row else 0
            self.lbl_kpi_fisler.setText(f"{fis_sayisi} Fiş ({satir_sayisi} Satır)")

            mizan = self.repo.get_mizan(self.firma_id, sadece_hareket_gorenler=False)
            ana_hesaplar = [m for m in mizan if "." not in m["kod"]]
            top_borc = sum(m["borc"] for m in ana_hesaplar)
            top_alacak = sum(m["alacak"] for m in ana_hesaplar)
            self.lbl_kpi_borc.setText(fmt_money(top_borc) + " ₺")
            self.lbl_kpi_alacak.setText(fmt_money(top_alacak) + " ₺")

            gelir = self.repo.get_gelir_tablosu(self.firma_id)
            net_kar = float(gelir.get("donem_net_kari", 0.0))
            formatted_kar = fmt_money(abs(net_kar)) + " ₺"
            if net_kar > 0.005:
                self.lbl_kpi_kar.setText(f"+{formatted_kar} (KÂR)")
                self.lbl_kpi_kar.setStyleSheet(
                    "font-size: 13.5px; font-weight: bold; color: #15803D; border: none; background: transparent;"
                )
            elif net_kar < -0.005:
                self.lbl_kpi_kar.setText(f"-{formatted_kar} (ZARAR)")
                self.lbl_kpi_kar.setStyleSheet(
                    "font-size: 13.5px; font-weight: bold; color: #B91C1C; border: none; background: transparent;"
                )
            else:
                self.lbl_kpi_kar.setText(f"{formatted_kar} (DENK)")
                self.lbl_kpi_kar.setStyleSheet(
                    "font-size: 13.5px; font-weight: bold; color: #475569; border: none; background: transparent;"
                )
        except Exception:
            pass

    def print_current_voucher(self) -> None:
        idx = self.tabs.currentIndex()
        fid = None
        if idx == 1:
            r = self.tbl_fis_listesi.currentRow()
            if r >= 0 and self.tbl_fis_listesi.item(r, 0):
                fid = int(self.tbl_fis_listesi.item(r, 0).data(QtCore.Qt.UserRole))
        else:
            fid = self.aktif_fis_id

        firma = self.repo.get_firma(self.firma_id) or {}
        voucher = None
        if fid:
            voucher = self.repo.get_muhasebe_fisi(fid)

        if not voucher:
            top_borc, top_alacak, satirlar = self._collect_grid_rows()
            if not satirlar:
                if QtWidgets.QApplication.platformName() != "offscreen":
                    QtWidgets.QMessageBox.warning(self, "Yazdır Uyarısı", "Yazdırılacak geçerli fiş veya satır bulunamadı.")
                return
            voucher = {
                "fis_no": self.spn_fis_no.value(),
                "yevmiye_no": "-",
                "fis_turu": self.cmb_fis_turu.currentData() or self.cmb_fis_turu.currentText(),
                "tarih": self.dt_fis_tarih.date().toString("yyyy-MM-dd"),
                "aciklama": self.txt_fis_aciklama.text().strip(),
                "toplam_borc": top_borc,
                "toplam_alacak": top_alacak,
                "satirlar": satirlar,
            }

        turu_ad = voucher.get("fis_turu", "")
        for kod, etiket in FIS_TURLERI:
            if kod == voucher.get("fis_turu"):
                turu_ad = etiket
                break

        trs = []
        top_b = 0.0
        top_a = 0.0
        for s in voucher.get("satirlar", []):
            b = float(s.get("borc", 0.0))
            a = float(s.get("alacak", 0.0))
            top_b += b
            top_a += a
            sira = s.get("sira_no", len(trs) + 1)
            trs.append(
                f"<tr>"
                f"<td style='text-align:center;'>{sira}</td>"
                f"<td><b>{s.get('hesap_kodu', '')}</b></td>"
                f"<td>{s.get('hesap_adi', '')}</td>"
                f"<td style='text-align:center;'>{s.get('evrak_tarihi', '') or '-'}</td>"
                f"<td style='text-align:center;'>{s.get('evrak_no', '') or '-'}</td>"
                f"<td>{s.get('aciklama', '') or '-'}</td>"
                f"<td class='num'>{fmt_money(b) if b > 0 else ''}</td>"
                f"<td class='num'>{fmt_money(a) if a > 0 else ''}</td>"
                f"</tr>"
            )

        fark = round(top_b - top_a, 2)
        denge_str = "DENGEDE (0,00 TL)" if abs(fark) < 0.01 else f"FARK: {fmt_money(fark)} TL"

        trs.append(
            f"<tr class='total-row'>"
            f"<td colspan='6' style='text-align:right;'><b>TOPLAM (TL):</b></td>"
            f"<td class='num'><b>{fmt_money(top_b)}</b></td>"
            f"<td class='num'><b>{fmt_money(top_a)}</b></td>"
            f"</tr>"
        )

        govde = f"""
        <table style="margin-bottom: 12px; border:none; width:100%;">
          <tr>
            <td style="border:none; width:50%; vertical-align:top;">
              <b>Fiş No:</b> {voucher.get('fis_no', '')}<br/>
              <b>Yevmiye No:</b> {voucher.get('yevmiye_no', '-')}<br/>
              <b>Fiş Türü:</b> {turu_ad}
            </td>
            <td style="border:none; width:50%; text-align:right; vertical-align:top;">
              <b>Fiş Tarihi:</b> {voucher.get('tarih', '')}<br/>
              <b>Durum:</b> {denge_str}<br/>
              <b>Açıklama:</b> {voucher.get('aciklama', '') or '-'}
            </td>
          </tr>
        </table>
        <table>
          <thead>
            <tr>
              <th style="width:35px;">Sıra</th>
              <th style="width:90px;">Hesap Kodu</th>
              <th>Hesap Adı</th>
              <th style="width:85px;">Evrak Tarihi</th>
              <th style="width:80px;">Evrak No</th>
              <th>Satır Açıklaması</th>
              <th style="width:100px; text-align:right;">Borç (TL)</th>
              <th style="width:100px; text-align:right;">Alacak (TL)</th>
            </tr>
          </thead>
          <tbody>
            {''.join(trs)}
          </tbody>
        </table>
        <br/><br/>
        <table style="width:100%; border:none; margin-top:20px;">
          <tr>
            <td style="border:none; text-align:center; width:33%;">
              <b>DÜZENLEYEN</b><br/><br/><br/>
              .............................................<br/>
              İmza / Kaşe
            </td>
            <td style="border:none; text-align:center; width:33%;">
              <b>KONTROL EDEN (SMMM)</b><br/><br/><br/>
              .............................................<br/>
              İmza / Mühür
            </td>
            <td style="border:none; text-align:center; width:33%;">
              <b>ONAYLAYAN (YETKİLİ)</b><br/><br/><br/>
              .............................................<br/>
              İmza
            </td>
          </tr>
        </table>
        """
        html = build_report_html(
            firma,
            f"MUHASEBE {voucher.get('fis_turu', '').upper()} FİŞİ",
            f"Fiş No: {voucher.get('fis_no')} — Tarih: {voucher.get('tarih')}",
            govde,
        )
        HtmlReportDialog(f"Muhasebe Fişi #{voucher.get('fis_no')}", html, f"muhasebe_fisi_{voucher.get('fis_no')}.pdf", parent=self).exec_()

    def open_rehber_for_current(self) -> None:
        if self.tabs.currentIndex() == 0:
            r = max(0, self.fis_grid.currentRow())
            mevcut = self.fis_grid.item(r, 0).text().strip() if self.fis_grid.item(r, 0) else ""
            dlg = HesapRehberiDialog(self.repo, self.firma_id, baslangic_arama=mevcut, parent=self)
            if dlg.exec_() == QtWidgets.QDialog.Accepted and dlg.secilen_hesap:
                self._updating_grid = True
                self._apply_account_to_row(r, dlg.secilen_hesap)
                self._updating_grid = False
                self.fis_grid.setCurrentCell(r, 6)
        elif hasattr(self, "hizli_fis_tab") and self.tabs.currentWidget() is self.hizli_fis_tab:
            focus_w = QtWidgets.QApplication.focusWidget()
            target_le = (
                self.hizli_fis_tab.txt_karsi_hesap
                if focus_w is self.hizli_fis_tab.txt_karsi_hesap
                else self.hizli_fis_tab.txt_ana_hesap
            )
            self.hizli_fis_tab._pick_account(target_le)
        elif self.tabs.currentWidget() is self.ustad_fis_tab:
            self.ustad_fis_tab.pick_account_for_current_cell()
        else:
            dlg = HesapRehberiDialog(self.repo, self.firma_id, sadece_detay_secilebilir=False, parent=self)
            dlg.exec_()
            self.refresh_tdhp()

    def _load_satirlar_into_fis_grid(
        self, satirlar: list[dict[str, Any]], fis_turu: str, tarih: str, aciklama: str
    ) -> None:
        self.new_voucher()
        ft_idx = self.cmb_fis_turu.findData(fis_turu)
        if ft_idx >= 0:
            self.cmb_fis_turu.setCurrentIndex(ft_idx)
        d = QtCore.QDate.fromString(tarih, "yyyy-MM-dd")
        if d.isValid():
            self.dt_fis_tarih.setDate(d)
        self.txt_fis_aciklama.setText(aciklama)
        self._ensure_grid_rows(max(30, len(satirlar) + 5))
        self._updating_grid = True
        for r, s in enumerate(satirlar):
            self.fis_grid.item(r, 0).setText(str(s.get("hesap_kodu", "")))
            self.fis_grid.item(r, 1).setText(str(s.get("hesap_adi", "")))
            self.fis_grid.item(r, 2).setText(str(s.get("evrak_tarihi", "") or tarih))
            self.fis_grid.item(r, 3).setText(str(s.get("evrak_no", "")))
            self.fis_grid.item(r, 4).setText(str(s.get("belge_turu", "FT")))
            self.fis_grid.item(r, 5).setText(str(s.get("aciklama", "")))
            self.fis_grid.item(r, 6).setText(f"{float(s.get('borc', 0.0)):.2f}" if float(s.get("borc", 0.0)) > 0 else "0.00")
            self.fis_grid.item(r, 7).setText(f"{float(s.get('alacak', 0.0)):.2f}" if float(s.get("alacak", 0.0)) > 0 else "0.00")
            self.fis_grid.item(r, 8).setText(str(int(float(s.get("kdv_orani", 0.0) or 0.0))))
        self._updating_grid = False
        self.recalc_fis_totals()
        self.tabs.setCurrentIndex(0)

    def open_muavin_for_current(self) -> None:
        idx = self.tabs.currentIndex()
        kod = ""
        if idx == 0 and self.fis_grid.currentRow() >= 0:
            it = self.fis_grid.item(self.fis_grid.currentRow(), 0)
            kod = it.text().strip() if it else ""
        elif idx == 2 and self.tbl_tdhp.currentRow() >= 0:
            kod = self.tbl_tdhp.item(self.tbl_tdhp.currentRow(), 0).text().strip()
        elif idx == 3 and self.tbl_mizan.currentRow() >= 0:
            kod = self.tbl_mizan.item(self.tbl_mizan.currentRow(), 0).text().strip()

        if not kod:
            kod = "100"
        dlg = MuavinDialog(self.repo, self.firma_id, kod, parent=self)
        dlg.fis_secildi.connect(self.load_voucher)
        dlg.exec_()

    def handle_f2(self) -> None:
        if self.tabs.currentIndex() == 0:
            self.save_current_voucher()
        elif self.tabs.currentIndex() == 2:
            self.save_tdhp_account()
        elif self.tabs.currentWidget() is self.hizli_fis_tab:
            self.hizli_fis_tab.post_queue()
        elif self.tabs.currentWidget() is self.ustad_fis_tab:
            self.ustad_fis_tab.post_all()

    def handle_f3(self) -> None:
        if self.tabs.currentIndex() == 0:
            self.new_voucher()
        elif self.tabs.currentIndex() == 2:
            r = self.tbl_tdhp.currentRow()
            baz = self.tbl_tdhp.item(r, 0).text().strip() if r >= 0 else "120"
            self.txt_hp_kod.setText(f"{baz}.01" if "." not in baz else baz)
            self.txt_hp_ad.clear()
            self.txt_hp_ad.setFocus()

    def handle_f5(self) -> None:
        if self.tabs.currentIndex() == 0:
            r = self.fis_grid.currentRow()
            if r > 0:
                self._updating_grid = True
                for c in (2, 3, 4, 5):
                    self.fis_grid.item(r, c).setText(self.fis_grid.item(r - 1, c).text())
                self._updating_grid = False
        self.refresh_all()

    def handle_f8(self) -> None:
        idx = self.tabs.currentIndex()
        if idx in (0, 1):
            self.print_current_voucher()
        elif idx == 3:
            self.print_mizan()
        elif idx == 4:
            self.print_yevmiye()
        else:
            self.print_mali_tablolar()

    def handle_delete(self) -> None:
        idx = self.tabs.currentIndex()
        if idx == 0:
            r = self.fis_grid.currentRow()
            if r >= 0:
                self._updating_grid = True
                self.fis_grid.removeRow(r)
                self._ensure_grid_rows(max(30, self.fis_grid.rowCount()))
                self._updating_grid = False
                self.recalc_fis_totals()
        elif idx == 1:
            r = self.tbl_fis_listesi.currentRow()
            if r >= 0 and self.tbl_fis_listesi.item(r, 0):
                fid = int(self.tbl_fis_listesi.item(r, 0).data(QtCore.Qt.UserRole))
                ans = QtWidgets.QMessageBox.Yes
                if QtWidgets.QApplication.platformName() != "offscreen":
                    ans = QtWidgets.QMessageBox.question(self, "Fiş Sil", "Seçili muhasebe fişini silmek istiyor musunuz?")
                if ans == QtWidgets.QMessageBox.Yes:
                    self.repo.delete_muhasebe_fisi(fid)
                    self.refresh_all()
                    self.veri_degisti.emit()

    def new_voucher_of_type(self, tur: str) -> None:
        self.tabs.setCurrentIndex(0)
        self.new_voucher()
        idx = self.cmb_fis_turu.findData(tur)
        if idx >= 0:
            self.cmb_fis_turu.setCurrentIndex(idx)

    def ters_kayit_kes(self) -> None:
        r = self.tbl_fis_listesi.currentRow()
        if r < 0 or not self.tbl_fis_listesi.item(r, 0):
            QtWidgets.QMessageBox.warning(self, "Uyarı", "Lütfen ters kaydı kesilecek bir fiş seçiniz.")
            return
        fid = int(self.tbl_fis_listesi.item(r, 0).data(QtCore.Qt.UserRole))
        f = self.repo.get_muhasebe_fisi(fid)
        if not f:
            return
        self.tabs.setCurrentIndex(0)
        self.new_voucher()
        self.txt_fis_aciklama.setText(f"Ters Kayıt: {f.get('aciklama', '')}")
        idx = self.cmb_fis_turu.findData("MAHSUP")
        if idx >= 0:
            self.cmb_fis_turu.setCurrentIndex(idx)

        self._updating_grid = True
        satirlar = f.get("satirlar", [])
        self._ensure_grid_rows(max(30, len(satirlar) + 5))
        for i, s in enumerate(satirlar):
            borc = float(s.get("borc") or 0.0)
            alacak = float(s.get("alacak") or 0.0)
            self.fis_grid.item(i, 0).setText(str(s.get("hesap_kodu") or ""))
            self.fis_grid.item(i, 1).setText(str(s.get("hesap_adi") or ""))
            self.fis_grid.item(i, 2).setText(str(s.get("evrak_tarihi") or self.dt_fis_tarih.text()))
            self.fis_grid.item(i, 3).setText(str(s.get("evrak_no") or ""))
            self.fis_grid.item(i, 4).setText(str(s.get("belge_turu") or ""))
            self.fis_grid.item(i, 5).setText(f"Ters Kayıt - {s.get('satir_aciklama', '')}")
            self.fis_grid.item(i, 6).setText(f"{alacak:.2f}" if alacak > 0 else "")
            self.fis_grid.item(i, 7).setText(f"{borc:.2f}" if borc > 0 else "")
            self.fis_grid.item(i, 8).setText(str(s.get("kdv_orani") or ""))
        self._updating_grid = False
        self.recalc_fis_totals()
        QtWidgets.QMessageBox.information(
            self,
            "Ters Kayıt Hazırlandı",
            f"{f.get('fis_no')} nolu fişin ters kaydı ekrana yüklendi. Kontrol edip F2 ile kaydedebilirsiniz.",
        )

    def kopyala_secili_fis(self) -> None:
        r = self.tbl_fis_listesi.currentRow()
        if r < 0 or not self.tbl_fis_listesi.item(r, 0):
            return
        self._open_selected_voucher()
        self.cur_fis_id = None
        self.txt_fis_no.setText(str(self.repo.next_fis_no(self.firma_id)))
        self.txt_fis_aciklama.setText(f"{self.txt_fis_aciklama.text()} (Kopya)")

    def _on_fis_listesi_context_menu(self, pos: QtCore.QPoint) -> QtWidgets.QMenu:
        row = self.tbl_fis_listesi.rowAt(pos.y())
        if row >= 0:
            self.tbl_fis_listesi.selectRow(row)
        menu = QtWidgets.QMenu(self)

        act_open = menu.addAction("🔍 Fişi Aç / Düzenle [F4 / Çift Tık]")
        act_open.triggered.connect(self._open_selected_voucher)

        act_print = menu.addAction("🖨️ Fiş Dökümü / Yevmiye Maddesi Yazdır (A4) [F8]")
        act_print.triggered.connect(self.print_current_voucher)

        menu.addSeparator()
        act_mahsup = menu.addAction("➕ Yeni Mahsup Fişi [F2]")
        act_mahsup.triggered.connect(lambda: self.new_voucher_of_type("MAHSUP"))

        act_tahsil = menu.addAction("➕ Yeni Tahsil Fişi (100 Kasa Borç)")
        act_tahsil.triggered.connect(lambda: self.new_voucher_of_type("TAHSIL"))

        act_tediye = menu.addAction("➕ Yeni Tediye Fişi (100 Kasa Alacak)")
        act_tediye.triggered.connect(lambda: self.new_voucher_of_type("TEDIYE"))

        act_acilis = menu.addAction("➕ Yeni Açılış / Kapanış Fişi")
        act_acilis.triggered.connect(lambda: self.new_voucher_of_type("ACILIS"))

        menu.addSeparator()
        act_ters = menu.addAction("🔄 Fişin Ters Kaydını Kes (Ters Fiş)")
        act_ters.triggered.connect(self.ters_kayit_kes)

        act_kopya = menu.addAction("📋 Fişi Kopyala / Çoğalt")
        act_kopya.triggered.connect(self.kopyala_secili_fis)

        menu.addSeparator()
        act_csv = menu.addAction("📊 Fiş Listesini CSV / Excel'e Aktar")
        act_csv.triggered.connect(lambda: export_table_to_csv(self, self.tbl_fis_listesi, "muhasebe_fis_listesi.csv"))

        menu.addSeparator()
        act_renum = menu.addAction("🔢 Müteselsil Yevmiye Numarası Ver (Mevzuata Uygun Sırala)")
        act_renum.triggered.connect(self._renumber_yevmiye_ui)

        menu.addSeparator()
        act_sil = menu.addAction("🗑️ Seçili Fişi Sil [Del]")
        act_sil.triggered.connect(self.handle_delete)

        if QtWidgets.QApplication.platformName() != "offscreen":
            menu.exec_(self.tbl_fis_listesi.viewport().mapToGlobal(pos))
        return menu

    def _on_fis_grid_context_menu(self, pos: QtCore.QPoint) -> QtWidgets.QMenu:
        row = self.fis_grid.rowAt(pos.y())
        if row >= 0:
            self.fis_grid.setCurrentCell(row, self.fis_grid.currentColumn() if self.fis_grid.currentColumn() >= 0 else 0)
        menu = QtWidgets.QMenu(self)

        act_picker = menu.addAction("📖 Hesap Planı Rehberi [F1]")
        act_picker.triggered.connect(self.open_rehber_for_current)

        act_muavin = menu.addAction("🔍 Bu Hesabın Muavin Defterine Git [F4]")
        act_muavin.triggered.connect(self.open_muavin_for_current)

        act_bal = menu.addAction("⚖️ Bakiyeyi Kapat / Borç-Alacak Eşitle [Ctrl+B]")
        act_bal.triggered.connect(self.kapat_fis_bakiyesi)

        menu.addSeparator()
        # KDV Ayırma Alt Menüsü
        m_kdv = menu.addMenu("💰 KDV Ayrıştır (İç Yüzde / Dış Yüzde)")
        act_kdv20 = m_kdv.addAction("%20 KDV Ayır (Hariç) [Ctrl+K]")
        act_kdv20.triggered.connect(lambda: self.ayir_kdv(ic_yuzde=False, kdv_orani=20))
        act_kdv10 = m_kdv.addAction("%10 KDV Ayır (Hariç)")
        act_kdv10.triggered.connect(lambda: self.ayir_kdv(ic_yuzde=False, kdv_orani=10))
        act_kdv1 = m_kdv.addAction("%1 KDV Ayır (Hariç)")
        act_kdv1.triggered.connect(lambda: self.ayir_kdv(ic_yuzde=False, kdv_orani=1))
        m_kdv.addSeparator()
        act_kdv20_ic = m_kdv.addAction("%20 KDV Ayır (Dahil / İç Yüzde) [Alt+3]")
        act_kdv20_ic.triggered.connect(lambda: self.ayir_kdv(ic_yuzde=True, kdv_orani=20))
        act_kdv10_ic = m_kdv.addAction("%10 KDV Ayır (Dahil / İç Yüzde) [Alt+2]")
        act_kdv10_ic.triggered.connect(lambda: self.ayir_kdv(ic_yuzde=True, kdv_orani=10))
        act_kdv1_ic = m_kdv.addAction("%1 KDV Ayır (Dahil / İç Yüzde) [Alt+1]")
        act_kdv1_ic.triggered.connect(lambda: self.ayir_kdv(ic_yuzde=True, kdv_orani=1))

        act_sablon = menu.addAction("📋 Fiş Şablonu / Üstad Fiş Uygula [F8]")
        act_sablon.triggered.connect(self.uygula_fis_sablonu_dialog)

        menu.addSeparator()
        act_ins = menu.addAction("➕ Araya Yeni Satır Ekle [Ins]")
        act_ins.triggered.connect(self._insert_grid_row)

        act_sil = menu.addAction("🗑️ Seçili Satırı Sil [Ctrl+Del]")
        act_sil.triggered.connect(self.handle_delete)

        if QtWidgets.QApplication.platformName() != "offscreen":
            menu.exec_(self.fis_grid.viewport().mapToGlobal(pos))
        return menu

    def _insert_grid_row(self) -> None:
        r = self.fis_grid.currentRow()
        if r < 0:
            r = 0
        self._updating_grid = True
        self.fis_grid.insertRow(r)
        for c in range(9):
            self.fis_grid.setItem(r, c, QtWidgets.QTableWidgetItem(""))
        self._updating_grid = False

    def _on_tdhp_context_menu(self, pos: QtCore.QPoint) -> QtWidgets.QMenu:
        row = self.tbl_tdhp.rowAt(pos.y())
        if row >= 0:
            self.tbl_tdhp.selectRow(row)
        menu = QtWidgets.QMenu(self)

        act_muavin = menu.addAction("🔍 Hesabın Muavin Defterini Aç [F4 / Çift Tık]")
        act_muavin.triggered.connect(self.open_muavin_for_current)

        menu.addSeparator()
        act_alt = menu.addAction("➕ Yeni Alt Hesap Aç [F3]")
        act_alt.triggered.connect(self.handle_f3)

        act_save = menu.addAction("💾 Hesabı Kaydet [F2]")
        act_save.triggered.connect(self.save_tdhp_account)

        act_csv = menu.addAction("📊 Hesap Planını CSV'ye Aktar")
        act_csv.triggered.connect(lambda: export_table_to_csv(self, self.tbl_tdhp, "tekduzen_hesap_plani.csv"))

        menu.addSeparator()
        act_del = menu.addAction("🗑️ Hesabı Sil")
        act_del.triggered.connect(self.delete_tdhp_account)

        if QtWidgets.QApplication.platformName() != "offscreen":
            menu.exec_(self.tbl_tdhp.viewport().mapToGlobal(pos))
        return menu

    def _on_mizan_context_menu(self, pos: QtCore.QPoint) -> QtWidgets.QMenu:
        row = self.tbl_mizan.rowAt(pos.y())
        if row >= 0:
            self.tbl_mizan.selectRow(row)
        menu = QtWidgets.QMenu(self)

        act_muavin = menu.addAction("🔍 Hesabın Muavin Defterini Aç [F6 / Çift Tık]")
        act_muavin.triggered.connect(self.open_muavin_for_current)

        menu.addSeparator()
        act_kontrol = menu.addAction("🛡️ Mizan Kontrolü Yap (TDHP/VUK/TMS)")
        act_kontrol.triggered.connect(self.open_mizan_kontrol_dialog)

        act_print = menu.addAction("🖨️ Genel Mizan Raporunu Yazdır / PDF [F8]")
        act_print.triggered.connect(self.print_mizan)

        act_csv = menu.addAction("📊 Mizanı CSV / Excel'e Aktar")
        act_csv.triggered.connect(lambda: export_table_to_csv(self, self.tbl_mizan, "genel_mizan.csv"))

        if QtWidgets.QApplication.platformName() != "offscreen":
            menu.exec_(self.tbl_mizan.viewport().mapToGlobal(pos))
        return menu

    def uygula_fis_sablonu_dialog(self) -> None:
        """Kayıtlı fiş şablonlarından seçilen bir şablonu geçerli fiş gridine uygular."""
        sablonlar = self.repo.list_fis_sablonlari(self.firma_id)
        if not sablonlar:
            QtWidgets.QMessageBox.information(self, "Bilgi", "Kayıtlı fiş şablonu bulunamadı.")
            return

        items = [f"{s['ad']} ({s['kategori']})" for s in sablonlar]
        secim, ok = QtWidgets.QInputDialog.getItem(
            self,
            "Fiş Şablonu / Üstad Fiş Uygula",
            "Kullanmak istediğiniz şablonu seçiniz:",
            items,
            0,
            False,
        )
        if not ok or not secim:
            return
        secilen_ad = secim.split(" (")[0]
        sablon = next((s for s in sablonlar if s["ad"] == secilen_ad), None)
        if not sablon or not sablon.get("kurallar"):
            return

        # Kullanıcıdan tutar al
        tutar, t_ok = QtWidgets.QInputDialog.getDouble(
            self,
            "Şablon İşlem Tutarı",
            f"'{secilen_ad}' için işlem tutarını giriniz (TL):",
            1000.0,
            0.01,
            999_999_999.0,
            2,
        )
        if not t_ok or tutar <= 0:
            return

        k = sablon["kurallar"]
        evrak_no = self.txt_fis_no.text().strip() or "SBL-001"
        evrak_tarih = self.dt_fis_tarihi.date().toString("yyyy-MM-dd")
        payload = {
            "islem_yonu": k.get("islem_yonu", "ALIS_GIDER"),
            "ana_hesap": k.get("ana_hesap", "153.01"),
            "karsi_hesap": k.get("karsi_hesap", "320.01"),
            "tutar": tutar,
            "kdv_orani": float(k.get("kdv_orani", 20.0)),
            "kdv_dahil": bool(k.get("kdv_dahil", False)),
            "stopaj_orani": float(k.get("stopaj_orani", 0.0)),
            "evrak_no": evrak_no,
            "evrak_tarihi": evrak_tarih,
            "belge_turu": k.get("belge_turu", "FT"),
            "aciklama": f"{secilen_ad} Şablon Kaydı",
        }
        res = self.repo.build_hizli_ustad_satirlari(self.firma_id, payload)
        if not res or not res.get("satirlar"):
            QtWidgets.QMessageBox.warning(self, "Hata", "Şablon satırları hesaplanamadı.")
            return

        # Fiş gridine aktar
        self._load_satirlar_into_fis_grid(res["satirlar"])
        self.recalc_fis_totals()
        QtWidgets.QMessageBox.information(
            self,
            "Şablon Uygulandı",
            f"'{secilen_ad}' şablonundan {len(res['satirlar'])} satırlık yevmiye maddesi başarıyla fişe işlendi.",
        )

