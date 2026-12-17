"""Zirve Finansman tarzı Ana Çalışma Penceresi.

Masaüstü ERP görünümü:
- Üstte standart masaüstü Menü Çubuğu (QMenuBar: Firma, Ticari İşlemler, Muhasebe, Bordro, Beyannameler, Araçlar).
- Altında Zirve lacivert/altın kurumsal aktif firma şeridi ve hızlı araç butonları.
- Sekmeli çalışma alanında ilk sekme Zirve Finansman Masaüstü Modül Panosu (Ticari İşlemler ve Muhasebe İşlemleri).
- Her modül Zirve tarzı kapatılabilir sekme olarak açılır; ESC veya Kapat ile Ana Menü'ye dönülür.
"""

from __future__ import annotations

from pathlib import Path
import shutil
import subprocess
from typing import Any, Callable

from PyQt5 import QtCore, QtGui, QtWidgets

from zirvepardus.config import APP_TITLE, APP_VERSION, DEFTER_TURLERI
from zirvepardus.db.repository import Repository
from zirvepardus.db.seed import ensure_seed_data
from zirvepardus.erp_profiles import (
    ERP_PROFILES,
    find_module_by_mikro_code,
    get_logo_tree_structure,
    get_mikro_grouped_menu,
    get_mikro_menu_list,
    get_module_display_title,
    get_profile_info,
    get_shortcut_comparison,
    normalize_profile_code,
)
from zirvepardus.theme import (
    get_profile_stylesheet,
    make_badge_icon,
    make_zirve_icon,
    make_zirve_toolbar_icon,
)
from zirvepardus.ui.bordro_beyanname import (
    BeyannamelerModuleWidget,
    PersonelBordroWidget,
    ZirveKiraEntegrasyonuWidget,
    ZirveSerbestMeslekMakbuzuWidget,
)
from zirvepardus.ui.demirbas import DemirbasModuleWidget
from zirvepardus.ui.gib_ebelge import ZirveGibEBelgeWidget
from zirvepardus.ui.gider_mustahsil import (
    GiderPusulasiModuleWidget,
    MustahsilMakbuzuModuleWidget,
)
from zirvepardus.ui.cari_stok import CariModuleWidget, StokModuleWidget
from zirvepardus.ui.fatura_irsaliye import FaturaModuleWidget, IrsaliyeSiparisWidget
from zirvepardus.ui.finans_kasa_banka import (
    BankaModuleWidget,
    CekSenetModuleWidget,
    GelirGiderWidget,
    KasaModuleWidget,
)
from zirvepardus.ui.genel_muhasebe import GenelMuhasebeWidget
from zirvepardus.ui.isletme_defteri import IsletmeDefteriWidget
from zirvepardus.ui.ticari_ayarlar import TicariAyarlarWidget, KullaniciYetkileriDialog
from zirvepardus.ui.login_firma import FirmaBilgileriWidget, FirmaSecimDialog, YeniFirmaDialog
from zirvepardus.ui.raporlar import GenelRaporlarWidget
from zirvepardus.ui.sinav_egitim import SinavEgitimMerkeziDialog
from zirvepardus.ui.widgets import KdvCalculatorDialog

DEFTER_ETIKET = dict(DEFTER_TURLERI)


class KisayolRehberiDialog(QtWidgets.QDialog):
    """Öğrenciler ve SMMM stajyerleri için Pardus Muhasebe klavye kısayolları başvuru penceresi."""

    def __init__(self, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Pardus Muhasebe Klavye Kısayolları Rehberi")
        self.resize(720, 500)

        vbox = QtWidgets.QVBoxLayout(self)
        lbl = QtWidgets.QLabel(
            "Pardus Muhasebe Klavye Kısayolları (Meslek Lisesi ve SMMM Staj Rehberi)"
        )
        lbl.setStyleSheet("font-size: 14px; font-weight: bold; color: #16324F;")
        vbox.addWidget(lbl)

        kisayollar = [
            ("F1 / Alt+F1", "Genel Muhasebe & İşletme", "Hesap Planı / Kod Rehberini açar (Sarı alt hesap seçimi veya ML/MS kod seçimi)"),
            ("F2", "Tüm Modüller", "Aktif fişi, faturayı, defter satırlarını veya bordroyu kaydeder"),
            ("F3 / Insert", "Tüm Modüller", "Yeni satır ekler, yeni fiş, yeni fatura veya yeni kart açar"),
            ("F4", "Genel Muhasebe", "Seçili hesabın Muavin (Defter-i Kebir) hareket dökümünü açar"),
            ("F5", "Tüm Modüller", "Tabloları, mizanı ve hesaplamaları yeniler"),
            ("F8", "Tüm Modüller", "Yazdırma / PDF kaydetme / e-Fatura görsel önizleme penceresini açar"),
            ("F9", "Ana Pencere", "Firma ve Mali Dönem Değiştirme ekranını açar"),
            ("Ctrl+K", "Fiş & İşletme Defteri", "Satırdaki tutardan KDV ayırır (KDV Hariç)"),
            ("Alt+K", "Fiş & İşletme Defteri", "KDV dahil tutardan iç yüzde ile matrah ve KDV ayırır"),
            ("Ctrl+B", "Genel Muhasebe", "Fişin açık kalan bakiyesini seçili satıra kapatır (Bakiye Kapat)"),
            ("Ctrl+F", "Genel Muhasebe", "Kesilmiş muhasebe fişleri listesine ve arama ekranına geçer"),
            ("Ctrl+Delete", "Tüm Modüller", "Seçili satırı veya kaydı siler"),
            ("Home / Alt+Home", "Ana Pencere", "Ana Menü (Modüller) sekmesine döner"),
            ("ESC", "Açık Modül / Pencere", "Aktif modül sekmesini veya açık diyalog penceresini kapatır"),
        ]

        tbl = QtWidgets.QTableWidget(len(kisayollar), 3)
        tbl.setHorizontalHeaderLabels(["Tuş Kombinasyonu", "Kullanıldığı Ekran", "İşlevi"])
        tbl.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        tbl.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        tbl.setAlternatingRowColors(True)
        tbl.verticalHeader().setVisible(False)
        tbl.horizontalHeader().setSectionResizeMode(0, QtWidgets.QHeaderView.ResizeToContents)
        tbl.horizontalHeader().setSectionResizeMode(1, QtWidgets.QHeaderView.ResizeToContents)
        tbl.horizontalHeader().setSectionResizeMode(2, QtWidgets.QHeaderView.Stretch)

        bold_font = QtGui.QFont("DejaVu Sans", 10, QtGui.QFont.Bold)
        for i, (tus, ekran, aciklama) in enumerate(kisayollar):
            it0 = QtWidgets.QTableWidgetItem(tus)
            it0.setFont(bold_font)
            it0.setBackground(QtGui.QColor("#FFF9C4"))
            it1 = QtWidgets.QTableWidgetItem(ekran)
            it2 = QtWidgets.QTableWidgetItem(aciklama)
            tbl.setItem(i, 0, it0)
            tbl.setItem(i, 1, it1)
            tbl.setItem(i, 2, it2)

        vbox.addWidget(tbl, 1)

        btns = QtWidgets.QHBoxLayout()
        btns.addStretch(1)
        btn_ok = QtWidgets.QPushButton("Kapat [ESC]")
        btn_ok.setObjectName("PrimaryBtn")
        btn_ok.clicked.connect(self.accept)
        btns.addWidget(btn_ok)
        vbox.addLayout(btns)


class ZirveGuncellemeDialog(QtWidgets.QDialog):
    """Pardus Masaüstü resmi Ocak 2026 güncelleme içeriği penceresi."""

    def __init__(self, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Pardus Masaüstü — Güncelleme İçeriği (v2026.1)")
        self.resize(840, 620)

        vbox = QtWidgets.QVBoxLayout(self)
        vbox.setContentsMargins(12, 12, 12, 10)
        vbox.setSpacing(10)

        # Üst Başlık
        hdr = QtWidgets.QFrame()
        hdr.setStyleSheet("background: #0F2942; border-radius: 6px; padding: 10px; color: white;")
        hl = QtWidgets.QHBoxLayout(hdr)
        hl.setContentsMargins(8, 4, 8, 4)

        icon_lbl = QtWidgets.QLabel("🚀")
        icon_lbl.setStyleSheet("font-size: 28px;")
        hl.addWidget(icon_lbl)

        tv = QtWidgets.QVBoxLayout()
        t1 = QtWidgets.QLabel("PARDUS MUHASEBE OCAK 2026 GÜNCELLEME İÇERİĞİ")
        t1.setStyleSheet("font-size: 13px; font-weight: bold; color: #FFFFFF;")
        t2 = QtWidgets.QLabel("Sürüm: v2026.1 | Pardus Ön Muhasebe, Ticari & Genel Muhasebe Paketi")
        t2.setStyleSheet("font-size: 11px; color: #90CAF9;")
        tv.addWidget(t1)
        tv.addWidget(t2)
        hl.addLayout(tv, 1)

        vbox.addWidget(hdr)

        # Sekmeli veya Zengin Metin Alanı
        browser = QtWidgets.QTextBrowser()
        browser.setOpenExternalLinks(True)
        browser.setHtml("""
        <html>
        <head>
          <style>
            body { font-family: 'DejaVu Sans', sans-serif; font-size: 11.5px; color: #1E293B; line-height: 1.5; }
            h2 { color: #0F2942; font-size: 13px; border-bottom: 2px solid #CBD5E1; padding-bottom: 3px; margin-top: 14px; }
            ul { margin-top: 4px; margin-bottom: 8px; padding-left: 18px; }
            li { margin-bottom: 3px; }
            b { color: #0F766E; }
            .badge { background: #EEF2F6; color: #1E40AF; padding: 2px 6px; border-radius: 3px; font-weight: bold; font-size: 10px; }
          </style>
        </head>
        <body>
          <p>Bu güncelleme ile birlikte; <b>e-Beyanname</b>, <b>Yeni Express Aktarım</b>, <b>Bordro</b>, <b>Genel Muhasebe</b>, <b>İşletme Defteri</b> ve <b>Banka Entegrasyonları</b> modüllerinde önemli geliştirmeler yapılmış olup performans iyileştirmeleri sağlanmıştır.</p>

          <h2>📑 1. Beyanname Modülü Geliştirmeleri</h2>
          <ul>
            <li><b>Yeni e-Beyan KDV-1:</b> Tam İstisna Kapsamına Giren İşlemler Tablosuna, istisna türlerinin işletme defteri kayıtlarından otomatik aktarılması sağlandı. GİB'den gelen kredi kartı BTRANS tutarının sonuç hesaplarında gösterilmesi ve fatura ekleme/çıkarma satırlarının indirimler toplamına yansıtılması sağlandı.</li>
            <li><b>Yeni e-Beyan KDV-2:</b> Katma Değer Vergisi Kesintisi Yapılan Mükelleflere Ait Bildirim Tablosunda T.C. Kimlik No ve VKN alanlarına harf girişi engellendi. Kesinti Yapılan Satıcılar sekmesine otomatik doldurma özelliği yenilendi.</li>
            <li><b>Kısmi Tevkifat:</b> Kısmi Tevkifat Kapsamındaki İşlemler tablosunda bulunan Fatura Türü alanının Express Aktarımdan inen faturalar için otomatik doldurulması sağlandı.</li>
          </ul>

          <h2>⚡ 2. Yeni Express Aktarım ve Akıllı Muhasebe</h2>
          <ul>
            <li>Entegrasyon ayarlarında bulunan Akıllı Muhasebe Ayarlarına <b>VKN/TCKN</b> alanı eklendi.</li>
            <li>Faturalar indirildiğinde otomatik yapılan önceden aktarılan faturaları kontrol etme (yeşil renkli satırlar) işleminde işletme defterine işlenen kayıtların da kontrolü sağlandı.</li>
            <li>Fatura satırında <b>Ctrl+Del</b> ile satır silme işlemi geliştirildi.</li>
            <li>Aktarılan fiş içerisinde aynı matrah hesap kodu kullanıldığında tek hesap kodunda birleştirilmesi sağlandı.</li>
            <li>Stoklu Express Aktarımda net toplam ile genel toplam sütun değerleri optimize edildi.</li>
          </ul>

          <h2>👥 3. Personel & Bordro Modülü Geliştirmeleri</h2>
          <ul>
            <li>Excel'den personel aktarma modülünde; <b>İşten Çıkış Nedeni</b>, <b>2821 SK Görev Kodu</b> ve <b>Öğrenim Durumu</b> alanlarının aktarılması sağlandı.</li>
            <li>Genel listeye işten çıkan personellerin filtrelenebilmesi için durum filtresi eklendi.</li>
            <li>Personel kartında bulunan sicil bilgileri sekmesine <b>Sigorta Kolu</b> alanı eklendi.</li>
            <li>Ücret Bordrosu, Puantaj Cetveli ve Ücret Pusulası Raporunda Şube Adresi uzunluğu artırıldı.</li>
          </ul>

          <h2>📊 4. Genel Muhasebe ve Mizan Geliştirmeleri</h2>
          <ul>
            <li>Fiş işlemlerinde “Seçilen Fişteki Belgeyi Göster” seçeneği ile fişler arasında gezinirken fatura görselinin anlık güncellenmesi sağlandı.</li>
            <li><b>Mizan Excel raporuna genel toplam bakiye alanı</b> eklendi.</li>
            <li>1000 satırı geçen fişlerde gelen uyarılar ile ilgili performans düzenlemesi yapıldı.</li>
          </ul>

          <h2>📘 5. İşletme Defteri ve Kira Modülü Geliştirmeleri</h2>
          <ul>
            <li>Belge Türü, Satış Türü, Kayıt Türü ve Kayıt Alt Türü kolonlarında <b>[F5] tuşu ile üstten alt satırlara otomatik kopyalama</b> sağlandı.</li>
            <li>Gayrimenkul kira bilgileri süresine <b>Üç Aylık</b> seçeneği eklendi; işletme defteri kira gider kaydına faaliyet kodunun otomatik yansıması sağlandı.</li>
          </ul>

          <h2>🏦 6. Online Banka ve Aktarım Modülü</h2>
          <ul>
            <li>Kuveyt Türk, Ziraat Bankası, Halkbank, Vakıfbank, Türkiye Finans ve Yapı Kredi bankalarının PDF/Excel ekstre aktarma şablonları güncellendi.</li>
            <li>Enpara ve TEB başvuru dokümanları güncellendi.</li>
          </ul>

          <h2>🏢 7. Firma Bilgileri ve e-Defter</h2>
          <ul>
            <li>Faaliyet Bilgileri sekmesine birden fazla NACE kodunun tanımlanabileceği <b>'Diğer NACE Kodları'</b> özelliği eklendi.</li>
            <li>Pardus uygulamasından e-Defter modülü açıldığında kullanıcının yetkisi varsa doğrudan ilgili firmaya geçiş sağlandı.</li>
          </ul>
        </body>
        </html>
        """)
        vbox.addWidget(browser, 1)

        bottom = QtWidgets.QHBoxLayout()
        bottom.addStretch(1)
        btn_close = QtWidgets.QPushButton("Kapat [ESC]")
        btn_close.setObjectName("PrimaryBtn")
        btn_close.clicked.connect(self.accept)
        bottom.addWidget(btn_close)
        vbox.addLayout(bottom)


# ----------------------------------------------------------------------
# ZİRVE GÖSTERGE KARTI (Modern KPI Bileşeni)
# ----------------------------------------------------------------------
class ZirveKpiCard(QtWidgets.QFrame):
    """Zirve modern finansal gösterge kartı (Nakit, Ciro, Alacak, Borç)."""

    clicked = QtCore.pyqtSignal()

    def __init__(
        self,
        title: str,
        initial_value: str,
        subtext: str,
        badge_code: str,
        color: str = "#1565C0",
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("KpiCard")
        self.color = color
        self.setCursor(QtCore.Qt.PointingHandCursor)
        self.setFocusPolicy(QtCore.Qt.StrongFocus)
        self.setMinimumHeight(84)
        self.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Fixed)

        self._normal_style = f"""
            QFrame#KpiCard {{
                background-color: #FFFFFF;
                border: 1px solid #D5DFEB;
                border-top: 3.5px solid {color};
                border-radius: 8px;
            }}
        """
        self._hover_style = f"""
            QFrame#KpiCard {{
                background-color: #F8FAFD;
                border: 1.5px solid {color};
                border-top: 4px solid {color};
                border-radius: 8px;
            }}
        """
        self.setStyleSheet(self._normal_style)

        hl = QtWidgets.QHBoxLayout(self)
        hl.setContentsMargins(14, 10, 14, 10)
        hl.setSpacing(12)

        # 1. Rozet İkonu
        self.icon_lbl = QtWidgets.QLabel()
        self.icon_lbl.setPixmap(make_badge_icon(badge_code, color, "#FFFFFF", 38).pixmap(38, 38))
        self.icon_lbl.setFixedSize(38, 38)
        hl.addWidget(self.icon_lbl, 0, QtCore.Qt.AlignVCenter)

        # 2. Metinler
        col = QtWidgets.QVBoxLayout()
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(2)

        self.title_lbl = QtWidgets.QLabel(title)
        self.title_lbl.setStyleSheet(
            f"font-size: 10px; font-weight: bold; color: {color}; letter-spacing: 0.5px;"
        )
        col.addWidget(self.title_lbl)

        self.val_lbl = QtWidgets.QLabel(initial_value)
        self.val_lbl.setStyleSheet("font-size: 16px; font-weight: bold; color: #102A43;")
        col.addWidget(self.val_lbl)

        self.sub_lbl = QtWidgets.QLabel(subtext)
        self.sub_lbl.setStyleSheet("font-size: 9.5px; color: #627D98;")
        col.addWidget(self.sub_lbl)

        hl.addLayout(col, 1)

        # 3. İnce Aç Oku
        self.arrow = QtWidgets.QLabel("›")
        self.arrow.setStyleSheet("font-size: 18px; font-weight: bold; color: #9AA5B1;")
        hl.addWidget(self.arrow, 0, QtCore.Qt.AlignVCenter)

    def set_data(self, val_text: str, sub_text: str) -> None:
        self.val_lbl.setText(val_text)
        self.sub_lbl.setText(sub_text)

    def enterEvent(self, event: QtCore.QEvent) -> None:
        super().enterEvent(event)
        self.setStyleSheet(self._hover_style)
        self.arrow.setStyleSheet(f"font-size: 18px; font-weight: bold; color: {self.color};")

    def leaveEvent(self, event: QtCore.QEvent) -> None:
        super().leaveEvent(event)
        self.setStyleSheet(self._normal_style)
        self.arrow.setStyleSheet("font-size: 18px; font-weight: bold; color: #9AA5B1;")

    def mousePressEvent(self, event: QtGui.QMouseEvent) -> None:
        if event.button() == QtCore.Qt.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)


# ----------------------------------------------------------------------
# ZİRVE MODÜL KARTI (Modern & Şık Görsel Bileşen)
# ----------------------------------------------------------------------
# ----------------------------------------------------------------------
# ZİRVE MODÜL KARTI (Resmi Zirve v10 Buton Karosu)
# ----------------------------------------------------------------------
class ZirveVerticalTabButton(QtWidgets.QPushButton):
    """Sağ kenardaki resmi Zirve v10 'Eski Menü' dikey döndürülmüş (-90°) kulakçık butonu."""

    def __init__(self, text: str = "Eski Menü", parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self._vtext = text
        self._hovered = False
        self.setFixedSize(28, 108)
        self.setCursor(QtCore.Qt.PointingHandCursor)

    def enterEvent(self, event: QtCore.QEvent) -> None:
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event: QtCore.QEvent) -> None:
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, _event: QtGui.QPaintEvent) -> None:
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.Antialiasing, True)

        bg = QtGui.QColor("#2B4C7E" if self._hovered else "#323B4B")
        p.setBrush(QtGui.QBrush(bg))
        p.setPen(QtCore.Qt.NoPen)

        # Sol köşeleri yuvarlatılmış, sağ kenarı düz dikey kulakçık
        path = QtGui.QPainterPath()
        w, h, r = float(self.width()), float(self.height()), 4.0
        path.moveTo(w, 0)
        path.lineTo(r, 0)
        path.quadTo(0, 0, 0, r)
        path.lineTo(0, h - r)
        path.quadTo(0, h, r, h)
        path.lineTo(w, h)
        path.closeSubpath()
        p.drawPath(path)

        # -90 derece dikey metin çizimi
        p.save()
        p.translate(w / 2.0 + 4.0, h / 2.0)
        p.rotate(-90.0)
        p.setPen(QtGui.QColor("#FFFFFF"))
        p.setFont(QtGui.QFont("DejaVu Sans", 9, QtGui.QFont.Bold))
        rect = QtCore.QRectF(-h / 2.0, -w / 2.0, h, w)
        p.drawText(rect, QtCore.Qt.AlignCenter, self._vtext)
        p.restore()
        p.end()


class ZirveModuleCard(QtWidgets.QFrame):
    """Zirve v10 masaüstü modülü için birebir beyaz karo, açık mavi ikon ve kobalt mavi seçim stili."""

    clicked = QtCore.pyqtSignal()

    def __init__(self, mod: dict[str, Any], parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self.mod = mod
        self.color = mod.get("color", "#85B2EE")
        self.shortcut = mod.get("shortcut", "")
        self.is_active = bool(mod.get("active", False))
        self.setObjectName("ZirveModuleCard")
        self.setCursor(QtCore.Qt.PointingHandCursor)
        self.setFocusPolicy(QtCore.Qt.StrongFocus)
        self.setFixedSize(142, 86)

        # Resmi Zirve v10 beyaz düz karo + alt ince gölge çizgisi
        self._normal_style = """
            QFrame#ZirveModuleCard {
                background-color: #FFFFFF;
                border: 1px solid #C6CFCB;
                border-bottom: 2px solid #9FAEA8;
                border-radius: 1px;
            }
        """
        self._hover_style = """
            QFrame#ZirveModuleCard {
                background-color: #F7FBFA;
                border: 1.5px solid #4A90E2;
                border-bottom: 2px solid #2B6CB0;
                border-radius: 1px;
            }
        """
        self._active_style = """
            QFrame#ZirveModuleCard {
                background-color: #4A90E2;
                border: 1px solid #357ABD;
                border-bottom: 2px solid #23527C;
                border-radius: 1px;
            }
        """
        self.setStyleSheet(self._active_style if self.is_active else self._normal_style)

        vbox = QtWidgets.QVBoxLayout(self)
        vbox.setContentsMargins(10, 9, 6, 7)
        vbox.setSpacing(2)

        # 1. Üst Sol: İkon (MevzuatTR ve Zirve Drive için geniş logo alanı)
        top_row = QtWidgets.QHBoxLayout()
        top_row.setContentsMargins(0, 0, 0, 0)
        self.icon_lbl = QtWidgets.QLabel()
        self.icon_lbl.setStyleSheet("background: transparent; border: none;")
        self._render_icon(self.is_active)
        top_row.addWidget(self.icon_lbl, 0, QtCore.Qt.AlignLeft | QtCore.Qt.AlignTop)
        top_row.addStretch(1)
        vbox.addLayout(top_row)

        vbox.addStretch(1)

        # 2. Alt: Modül Başlığı (Kesilme olmadan tam metin ve 2 satır sarmalama desteği)
        self.title_lbl = QtWidgets.QLabel(mod["title"])
        self.title_lbl.setStyleSheet(
            "background: transparent; border: none; font-size: 10px; font-weight: bold; color: "
            + ("#FFFFFF" if self.is_active else "#334155")
            + ";"
        )
        self.title_lbl.setWordWrap(True)
        self.title_lbl.setAlignment(QtCore.Qt.AlignLeft | QtCore.Qt.AlignBottom)
        vbox.addWidget(self.title_lbl)

        # Geriye dönük test uyumluluk özellikleri (sub_lbl, tag_lbl, arrow_lbl vb.)
        self.sub_lbl = QtWidgets.QLabel(mod.get("subtitle", ""))
        self.sub_lbl.setVisible(False)
        self.tag_lbl = QtWidgets.QLabel(mod.get("tag", ""))
        self.tag_lbl.setVisible(False)
        self.arrow_lbl = QtWidgets.QLabel("➔")
        self.arrow_lbl.setVisible(False)

    def _render_icon(self, active: bool) -> None:
        key = self.mod["key"].lower()
        if key in ("mevzuat", "drive"):
            w, h = 116, 28
            pix = QtGui.QPixmap(w, h)
            pix.fill(QtCore.Qt.transparent)
            p = QtGui.QPainter(pix)
            p.setRenderHint(QtGui.QPainter.Antialiasing, True)
            col_main = QtGui.QColor("#FFFFFF" if active else "#85B2EE")
            if key == "mevzuat":
                p.setPen(col_main)
                p.setFont(QtGui.QFont("DejaVu Sans", 11, QtGui.QFont.Bold))
                p.drawText(QtCore.QRectF(0, 0, w, h), QtCore.Qt.AlignLeft | QtCore.Qt.AlignVCenter, "MevzuatTR")
            else:
                p.setPen(QtCore.Qt.NoPen)
                p.setBrush(QtGui.QBrush(col_main))
                p.drawEllipse(QtCore.QRectF(2, 12, 12, 9))
                p.drawEllipse(QtCore.QRectF(8, 7, 14, 13))
                p.drawEllipse(QtCore.QRectF(17, 12, 11, 9))
                p.drawRect(QtCore.QRectF(7, 15, 16, 6))
                p.setPen(QtGui.QColor("#FFFFFF" if active else "#94A3B8"))
                p.setFont(QtGui.QFont("DejaVu Sans", 7, QtGui.QFont.Bold))
                p.drawText(QtCore.QRectF(32, 1, 70, 11), QtCore.Qt.AlignLeft | QtCore.Qt.AlignVCenter, "pardus")
                p.setPen(col_main)
                p.setFont(QtGui.QFont("DejaVu Sans", 12, QtGui.QFont.Bold))
                p.drawText(QtCore.QRectF(32, 9, 80, 18), QtCore.Qt.AlignLeft | QtCore.Qt.AlignVCenter, "Drive")
            p.end()
            self.icon_lbl.setPixmap(pix)
            self.icon_lbl.setFixedSize(w, h)
        else:
            self.icon_lbl.setPixmap(
                make_zirve_icon(self.mod["key"], "#85B2EE", 30, active=active).pixmap(30, 30)
            )
            self.icon_lbl.setFixedSize(30, 30)

    def set_active(self, active: bool) -> None:
        self.is_active = active
        self.setStyleSheet(self._active_style if active else self._normal_style)
        self.title_lbl.setStyleSheet(
            "background: transparent; border: none; font-size: 10px; font-weight: bold; color: "
            + ("#FFFFFF" if active else "#334155")
            + ";"
        )
        self._render_icon(active)

    def enterEvent(self, event: QtCore.QEvent) -> None:
        super().enterEvent(event)
        if not self.is_active:
            self.setStyleSheet(self._hover_style)

    def leaveEvent(self, event: QtCore.QEvent) -> None:
        super().leaveEvent(event)
        if not self.is_active:
            self.setStyleSheet(self._normal_style)

    def mousePressEvent(self, event: QtGui.QMouseEvent) -> None:
        if event.button() == QtCore.Qt.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)

    def keyPressEvent(self, event: QtGui.QKeyEvent) -> None:
        if event.key() in (QtCore.Qt.Key_Return, QtCore.Qt.Key_Enter, QtCore.Qt.Key_Space):
            self.clicked.emit()
            event.accept()
            return
        super().keyPressEvent(event)

    def minimumSizeHint(self) -> QtCore.QSize:
        return QtCore.QSize(142, 86)


# ----------------------------------------------------------------------
# ZİRVE MODÜL GRUBU KONTEYNERİ (Panel)
# ----------------------------------------------------------------------
class ZirveSectionPanel(QtWidgets.QFrame):
    """Zirve masaüstü modül grubu için şık kart konteyneri."""

    def __init__(
        self,
        title: str,
        subtitle: str,
        badge_text: str,
        icon_code: str,
        header_color: str,
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("ZirveSectionPanel")
        self.setStyleSheet(
            "QFrame#ZirveSectionPanel {"
            "  background-color: transparent;"
            "  border: none;"
            "}"
        )

        vbox = QtWidgets.QVBoxLayout(self)
        vbox.setContentsMargins(6, 4, 6, 6)
        vbox.setSpacing(6)

        # Başlık Şeridi (Resmi Zirve v10'da sekmeler üstte olduğu için panel içi başlık gizlidir)
        hdr = QtWidgets.QHBoxLayout()
        hdr.setSpacing(8)

        icon_lbl = QtWidgets.QLabel()
        icon_lbl.setPixmap(make_badge_icon(icon_code, header_color, "#FFFFFF", 24).pixmap(24, 24))
        icon_lbl.setFixedSize(24, 24)
        hdr.addWidget(icon_lbl)

        txt_col = QtWidgets.QVBoxLayout()
        txt_col.setSpacing(1)
        lbl_title = QtWidgets.QLabel(title)
        lbl_title.setStyleSheet("font-size: 11.5px; font-weight: bold; color: #1E293B;")
        lbl_sub = QtWidgets.QLabel(subtitle)
        lbl_sub.setStyleSheet("font-size: 9.5px; color: #475569;")
        txt_col.addWidget(lbl_title)
        txt_col.addWidget(lbl_sub)
        hdr.addLayout(txt_col, 1)

        lbl_cnt = QtWidgets.QLabel(badge_text)
        lbl_cnt.setStyleSheet(
            f"background-color: #FFFFFF; color: {header_color}; font-size: 10px; font-weight: bold; padding: 2px 8px; border-radius: 4px; border: 1px solid #CBD5E1;"
        )
        hdr.addWidget(lbl_cnt)

        # Test uyumluluğu için bileşenler oluşturulur ancak resmi tasarımda gizlenir
        hdr_widget = QtWidgets.QWidget()
        hdr_widget.setLayout(hdr)
        hdr_widget.setVisible(False)
        vbox.addWidget(hdr_widget)

        self.grid = QtWidgets.QGridLayout()
        self.grid.setSpacing(8)
        self.grid.setContentsMargins(0, 2, 0, 0)
        vbox.addLayout(self.grid, 1)

    def minimumSizeHint(self) -> QtCore.QSize:
        return QtCore.QSize(300, 250)


class MainWindow(QtWidgets.QMainWindow):
    """Zirve Finansman tarzı çok sekmeli masaüstü ERP ana penceresi."""

    MODULES_TICARI: list[dict[str, Any]] = [
        {
            "key": "cari",
            "title": "Cari Hesaplar",
            "subtitle": "Müşteri ve Satıcı Kartları, Ekstre",
            "badge": "CRİ",
            "color": "#1565C0",
            "tag": "Ön Muhasebe",
            "shortcut": "Alt+1",
        },
        {
            "key": "stok",
            "title": "Stok İşlemleri",
            "subtitle": "Malzeme Kartları, Envanter",
            "badge": "STK",
            "color": "#00838F",
            "tag": "Envanter",
            "shortcut": "Alt+2",
        },
        {
            "key": "fatura",
            "title": "Fatura İşlemleri",
            "subtitle": "Alış, Satış ve İade, UBL-TR",
            "badge": "FTR",
            "color": "#2E7D32",
            "tag": "e-Arşiv / UBL",
            "shortcut": "Alt+3",
        },
        {
            "key": "irsaliye",
            "title": "İrsaliye ve Sipariş",
            "subtitle": "Sevk İrsaliyesi, Faturalama",
            "badge": "İRS",
            "color": "#558B2F",
            "tag": "Sevk & Sipariş",
            "shortcut": "Alt+4",
        },
        {
            "key": "kasa",
            "title": "Kasa İşlemleri",
            "subtitle": "Nakit Tahsilat / Tediye, Kasa",
            "badge": "KSA",
            "color": "#EF6C00",
            "tag": "Nakit Kasa",
            "shortcut": "Alt+5",
        },
        {
            "key": "banka",
            "title": "Banka İşlemleri",
            "subtitle": "Mevduat, Havale/EFT, Ekstre",
            "badge": "BNK",
            "color": "#0277BD",
            "tag": "Mevduat / EFT",
            "shortcut": "Alt+6",
        },
        {
            "key": "cek_senet",
            "title": "Çek - Senet",
            "subtitle": "Portföy, Ciro ve Bordrolar",
            "badge": "ÇEK",
            "color": "#6A1B9A",
            "tag": "Portföy / Ciro",
            "shortcut": "Alt+7",
        },
        {
            "key": "gelir_gider",
            "title": "Gelir - Gider Fişi",
            "subtitle": "Masraf / Gelir Fişi ve Kayıt",
            "badge": "MSF",
            "color": "#AD1457",
            "tag": "Masraf Fişi",
            "shortcut": "Alt+8",
        },
        {
            "key": "gider_pusulasi",
            "title": "Gider Pusulası",
            "subtitle": "Esnaf Muaflığı, Stopaj [VUK 234]",
            "badge": "GDR",
            "color": "#9C27B0",
            "tag": "VUK 234 / Stopaj",
            "shortcut": "Alt+P",
        },
        {
            "key": "mustahsil",
            "title": "Müstahsil Makbuzu",
            "subtitle": "Zirai Mahsul, Çiftçi [VUK 235]",
            "badge": "MST",
            "color": "#2E7D32",
            "tag": "VUK 235 / Mahsul",
            "shortcut": "Alt+M",
        },
        {
            "key": "ayarlar",
            "title": "Ticari Ayarları",
            "subtitle": "Kullanıcı Yetkileri, Şube & Depo [F5]",
            "badge": "AYR",
            "color": "#475569",
            "tag": "Yetkiler [F5]",
            "shortcut": "Alt+Y",
        },
    ]

    MODULES_MUHASEBE: list[dict[str, Any]] = [
        {
            "key": "isletme_defteri",
            "title": "İşletme Defteri (DBS)",
            "subtitle": "Gider / Gelir Sayfası, VUK 194",
            "badge": "İŞL",
            "color": "#C62828",
            "tag": "DBS / VUK 194",
            "shortcut": "Alt+9",
        },
        {
            "key": "genel_muhasebe",
            "title": "Genel Muhasebe",
            "subtitle": "Mahsup / Tahsil / Tediye, TDHP",
            "badge": "GMH",
            "color": "#16324F",
            "tag": "TDHP / Fişler",
            "shortcut": "Alt+0",
        },
        {
            "key": "mizan_mali",
            "title": "Mizan ve Mali Tablolar",
            "subtitle": "Mizan, Yevmiye, Bilanço, Gelir",
            "badge": "MZN",
            "color": "#283593",
            "tag": "Mali Tablolar",
            "shortcut": "Ctrl+M",
        },
        {
            "key": "personel_bordro",
            "title": "Bordro / Personel",
            "subtitle": "SGK / Ücret Bordrosu ve Fişi",
            "badge": "BRD",
            "color": "#00695C",
            "tag": "SGK / Ücret",
            "shortcut": "Ctrl+P",
        },
        {
            "key": "demirbas",
            "title": "Demirbaş / Amortisman",
            "subtitle": "Sabit Kıymet, Amortisman",
            "badge": "DMB",
            "color": "#4E342E",
            "tag": "Sabit Kıymet",
            "shortcut": "Ctrl+D",
        },
        {
            "key": "kira_entegrasyonu",
            "title": "Kira Entegrasyonu",
            "subtitle": "Gayrimenkul, Tahakkuk, Fiş",
            "badge": "KRA",
            "color": "#0E7490",
            "tag": "Kira & Stopaj",
            "shortcut": "Ctrl+K",
        },
        {
            "key": "smm",
            "title": "Serbest Meslek Makbuzu",
            "subtitle": "e-SMM, Makbuz, Fiş Kesme",
            "badge": "SMM",
            "color": "#0891B2",
            "tag": "e-SMM / Fiş",
            "shortcut": "Ctrl+Shift+S",
        },
        {
            "key": "gib_ebelge",
            "title": "GİB e-Belge Entegrasyonu",
            "subtitle": "Express Aktarım, e-Arşiv İndirme",
            "badge": "EBL",
            "color": "#0284C7",
            "tag": "Express / GİB",
            "shortcut": "Ctrl+G",
        },
        {
            "key": "e_defter",
            "title": "Zirve e-Defter Yönetimi",
            "subtitle": "Yevmiye, Kebir, Envanter, Berat & Uygunluk",
            "badge": "EDF",
            "color": "#1E3A8A",
            "tag": "e-Defter V.1.00",
            "shortcut": "Ctrl+Shift+D",
        },
        {
            "key": "beyannameler",
            "title": "Beyannameler (e-Beyan)",
            "subtitle": "KDV-1, Muhtasar, Form Ba-Bs",
            "badge": "BYN",
            "color": "#B71C1C",
            "tag": "e-Beyanname",
            "shortcut": "Ctrl+E",
        },
        {
            "key": "mali_takvim",
            "title": "Mali Takvim (SMMM Ajanda)",
            "subtitle": "KDV, Muhtasar, SGK, Geçici Vergi",
            "badge": "TKV",
            "color": "#0F766E",
            "tag": "SMMM Takvimi",
            "shortcut": "Ctrl+Shift+T",
        },
        {
            "key": "firma_bilgileri",
            "title": "Firma ve Dönem Bilgileri",
            "subtitle": "Mükellef Kartı, NACE Kodu",
            "badge": "FRM",
            "color": "#37474F",
            "tag": "Mükellef Kartı",
            "shortcut": "Ctrl+I",
        },
        {
            "key": "sinav_firmasi",
            "title": "Boş Sınav Firması Aç",
            "subtitle": "Öğrenci Sınavı Uygulama Firması",
            "badge": "SNV",
            "color": "#1B5E20",
            "tag": "Eğitim & Sınav",
            "shortcut": "Ctrl+S",
        },
        {
            "key": "edonusum_sim",
            "title": "e-Dönüşüm Portalları",
            "subtitle": "GİB, SGK, DBS, e-Defter, e-Arşiv",
            "badge": "EDN",
            "color": "#0284C7",
            "tag": "e-Dönüşüm Simülatörü",
            "shortcut": "Ctrl+Shift+E",
        },
        {
            "key": "genel_raporlar",
            "title": "Genel Raporlar Merkezi",
            "subtitle": "Tüm Modül Raporları & Yönetici Özeti",
            "badge": "RPR",
            "color": "#0F766E",
            "tag": "Konsolide Rapor",
            "shortcut": "Ctrl+R",
        },
    ]

    MODULES: list[dict[str, Any]] = MODULES_TICARI + MODULES_MUHASEBE

    def __init__(
        self,
        repo: Repository,
        firma_id: int,
        kullanici_adi: str = "ZIRVE",
        parent: QtWidgets.QWidget | None = None,
        arayuz_profili: str = "KLASIK",
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = int(firma_id)
        self.kullanici_adi = kullanici_adi
        self.arayuz_profili = normalize_profile_code(arayuz_profili)
        self._open_tabs: dict[str, QtWidgets.QWidget] = {}
        self._standalone_erp_windows: dict[str, QtWidgets.QMainWindow] = {}

        self.setWindowTitle(APP_TITLE)
        self.setWindowIcon(make_badge_icon("PM", "#16324F", "#FFFDE7", 48))
        self.resize(1380, 840)
        self.setMinimumSize(920, 600)

        # 1. Klasik Masaüstü Menü Çubuğu (QMenuBar)
        self._build_main_menu_bar()

        central = QtWidgets.QWidget()
        self.setCentralWidget(central)
        root = QtWidgets.QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # 2. Üst Kurumsal Firma Başlık Şeridi
        root.addWidget(self._build_top_header())

        # 2B. Mikro Jump/Fly Menü Kodu Hızlı Erişim Çubuğu (yalnızca MIKRO profilinde görünür)
        self.mikro_code_bar = self._build_mikro_code_bar()
        root.addWidget(self.mikro_code_bar)

        # 3. Orta Çalışma Alanı: Logo Tiger Sol Ağaç Paneli + Sekmeli Ana Çalışma Alanı
        body_row = QtWidgets.QHBoxLayout()
        body_row.setContentsMargins(0, 0, 0, 0)
        body_row.setSpacing(0)

        self.logo_nav_panel = self._build_logo_nav_panel()
        body_row.addWidget(self.logo_nav_panel)

        self.workspace_tabs = QtWidgets.QTabWidget()
        self.workspace_tabs.setObjectName("MainWorkspaceTabs")
        self.workspace_tabs.setTabsClosable(True)
        self.workspace_tabs.setMovable(False)
        self.workspace_tabs.tabCloseRequested.connect(self._on_tab_close_requested)
        self.workspace_tabs.currentChanged.connect(self._on_workspace_tab_changed)

        self.dashboard_page = self._build_dashboard_page()
        self.workspace_tabs.addTab(
            self.dashboard_page,
            make_badge_icon("ANA", "#1E4976", "#FFFFFF", 24),
            "Pardus Muhasebe — Ana Menü",
        )
        # Ana Menü sekmesinin kapatma düğmesini gizle
        self.workspace_tabs.tabBar().setTabButton(0, QtWidgets.QTabBar.RightSide, None)
        self.workspace_tabs.tabBar().setTabButton(0, QtWidgets.QTabBar.LeftSide, None)
        # Tek sekme (Ana Menü) varken tabBar'ı gizle, böylece temiz görünüm elde edilir
        self.workspace_tabs.tabBar().setVisible(False)

        body_row.addWidget(self.workspace_tabs, 1)
        root.addLayout(body_row, 1)

        self._build_status_bar()
        self._register_global_shortcuts()
        self.refresh_firma_context()
        self.set_arayuz_profili(self.arayuz_profili)

    def _build_mikro_code_bar(self) -> QtWidgets.QFrame:
        """Mikro Jump/Fly tarzı 6 haneli menü kodu giriş ve hızlı erişim şeridi."""
        bar = QtWidgets.QFrame()
        bar.setObjectName("MikroCodeBar")
        hl = QtWidgets.QHBoxLayout(bar)
        hl.setContentsMargins(12, 5, 12, 5)
        hl.setSpacing(8)

        lbl = QtWidgets.QLabel("Mikro Menü Kodu:")
        lbl.setStyleSheet("font-weight: bold; color: #006064;")
        hl.addWidget(lbl)

        self.txt_mikro_kod = QtWidgets.QLineEdit()
        self.txt_mikro_kod.setPlaceholderText("Örn: 011100 (Stok), 041110 (Cari), 061100 (Fatura), 081000 (Muhasebe)")
        self.txt_mikro_kod.setMinimumWidth(340)
        self.txt_mikro_kod.setMaximumWidth(440)
        mikro_items = [f"{kod} - {ad.split('•', 1)[-1].strip()}" for kod, _key, ad in get_mikro_menu_list()]
        completer = QtWidgets.QCompleter(mikro_items, self.txt_mikro_kod)
        completer.setCaseSensitivity(QtCore.Qt.CaseInsensitive)
        completer.setFilterMode(QtCore.Qt.MatchContains)
        self.txt_mikro_kod.setCompleter(completer)
        self.txt_mikro_kod.returnPressed.connect(self._on_mikro_code_entered)
        hl.addWidget(self.txt_mikro_kod)

        btn_go = QtWidgets.QPushButton("Aç [Enter]")
        btn_go.setStyleSheet("background: #00838F; color: #FFFFFF; font-weight: bold; padding: 4px 10px; border-radius: 3px;")
        btn_go.clicked.connect(self._on_mikro_code_entered)
        hl.addWidget(btn_go)

        for kod, key, kisa in [
            ("011100", "stok", "Stok"),
            ("041110", "cari", "Cari"),
            ("061100", "fatura", "Fatura"),
            ("031100", "kasa", "Kasa"),
            ("081000", "genel_muhasebe", "Muhasebe"),
            ("085100", "isletme_defteri", "İşletme"),
            ("091100", "beyannameler", "Beyanname"),
            ("192000", "mali_takvim", "Takvim"),
        ]:
            b = QtWidgets.QPushButton(f"{kod} {kisa}")
            b.setStyleSheet(
                "QPushButton { background: #FFFFFF; color: #263238; border: 1px solid #B0BEC5; border-radius: 3px; padding: 3px 8px; font-size: 10.5px; }"
                "QPushButton:hover { background: #E0F7FA; border-color: #00838F; }"
            )
            b.clicked.connect(lambda _chk=False, k=key: self.open_module(k))
            hl.addWidget(b)

        hl.addStretch(1)
        bar.setVisible(False)
        return bar

    def _on_mikro_code_entered(self) -> None:
        raw = self.txt_mikro_kod.text().strip()
        if not raw:
            return
        kod_token = raw.split(" - ", 1)[0].strip()
        key = find_module_by_mikro_code(kod_token) or find_module_by_mikro_code(raw)
        if key:
            self.open_module(key)
            self.txt_mikro_kod.clear()
        else:
            QtWidgets.QMessageBox.information(
                self,
                "Mikro Menü Kodu",
                f"'{raw}' ile eşleşen bir modül bulunamadı.\nÖrnek kodlar: 011100, 041110, 061100, 081000, 085100",
            )

    def _build_logo_nav_panel(self) -> QtWidgets.QFrame:
        """Logo Tiger 3 tarzı sol modül ağaç gezgini."""
        panel = QtWidgets.QFrame()
        panel.setObjectName("LogoNavPanel")
        panel.setFixedWidth(255)
        vl = QtWidgets.QVBoxLayout(panel)
        vl.setContentsMargins(8, 8, 8, 8)
        vl.setSpacing(6)

        lbl = QtWidgets.QLabel("LOGO TIGER 3 — MODÜL AĞACI")
        lbl.setStyleSheet("font-weight: bold; color: #1B365D; font-size: 11px; padding: 4px 2px;")
        vl.addWidget(lbl)

        self.logo_tree = QtWidgets.QTreeWidget()
        self.logo_tree.setObjectName("LogoModuleTree")
        self.logo_tree.setHeaderHidden(True)
        self.logo_tree.setIndentation(16)
        for grup_adi, maddeler in get_logo_tree_structure().items():
            parent_item = QtWidgets.QTreeWidgetItem([grup_adi])
            font_p = parent_item.font(0)
            font_p.setBold(True)
            parent_item.setFont(0, font_p)
            for mod_key, mod_ad in maddeler:
                child = QtWidgets.QTreeWidgetItem([mod_ad])
                child.setData(0, QtCore.Qt.UserRole, mod_key)
                parent_item.addChild(child)
            self.logo_tree.addTopLevelItem(parent_item)
            parent_item.setExpanded(True)

        self.logo_tree.itemClicked.connect(self._on_logo_tree_item_activated)
        self.logo_tree.itemDoubleClicked.connect(self._on_logo_tree_item_activated)
        vl.addWidget(self.logo_tree, 1)

        hint = QtWidgets.QLabel("İpucu: Ins Yeni • F2 Kaydet • F9 İşlemler • F10 Liste")
        hint.setWordWrap(True)
        hint.setStyleSheet("color: #475569; font-size: 10px; padding: 4px;")
        vl.addWidget(hint)

        panel.setVisible(False)
        return panel

    def _on_logo_tree_item_activated(self, item: QtWidgets.QTreeWidgetItem, _col: int = 0) -> None:
        mod_key = item.data(0, QtCore.Qt.UserRole)
        if mod_key:
            self.open_module(str(mod_key))

    def set_arayuz_profili(self, profil_kodu: str) -> None:
        """Aktif ERP arayüz profilini (KLASIK / LOGO_TIGER / MIKRO) canlı değiştirir."""
        profil = normalize_profile_code(profil_kodu)
        self.arayuz_profili = profil
        info = get_profile_info(profil)

        if hasattr(self, "cmb_arayuz_profili"):
            idx = self.cmb_arayuz_profili.findData(profil)
            if idx >= 0 and self.cmb_arayuz_profili.currentIndex() != idx:
                self.cmb_arayuz_profili.blockSignals(True)
                self.cmb_arayuz_profili.setCurrentIndex(idx)
                self.cmb_arayuz_profili.blockSignals(False)

        self.logo_nav_panel.setVisible(profil == "LOGO_TIGER")
        self.mikro_code_bar.setVisible(profil == "MIKRO")

        app = QtWidgets.QApplication.instance()
        if app is not None:
            app.setStyleSheet(get_profile_stylesheet(profil))

        if profil == "LOGO_TIGER":
            ana_baslik = "Logo Tiger 3 — Ana Masaüstü"
            if hasattr(self, "dashboard_stack"):
                self.dashboard_stack.setCurrentIndex(1)
        elif profil == "MIKRO":
            ana_baslik = "Mikro Jump/Fly — Ana Menü"
            if hasattr(self, "dashboard_stack"):
                self.dashboard_stack.setCurrentIndex(2)
        else:
            ana_baslik = "Pardus Muhasebe — Ana Menü"
            if hasattr(self, "dashboard_stack"):
                self.dashboard_stack.setCurrentIndex(0)
        self.workspace_tabs.setTabText(0, ana_baslik)

        # Açık modül sekmelerinin başlıklarını ve iç ERP şeritlerini aktif profile göre güncelle
        for mod_key, w in self._open_tabs.items():
            t_idx = self.workspace_tabs.indexOf(w)
            if t_idx > 0:
                self.workspace_tabs.setTabText(t_idx, get_module_display_title(mod_key, profil, mod_key))
            if hasattr(w, "apply_erp_profile"):
                w.apply_erp_profile(profil)

        self.setWindowTitle(f"{APP_TITLE} [{info['ad']}]")

    def _on_user_erp_selected(self, idx: int) -> None:
        """Üst çubuktan kullanıcı ERP seçtiğinde gerçek bağımsız uygulamaya geçer."""
        kod = str(self.cmb_arayuz_profili.itemData(idx) or "KLASIK")
        if kod == "KLASIK":
            self.set_arayuz_profili("KLASIK")
            return
        if QtWidgets.QApplication.platformName() == "offscreen":
            self.set_arayuz_profili(kod)
            return
        self.launch_standalone_erp(kod)

    def launch_standalone_erp(self, profil_kodu: str) -> QtWidgets.QMainWindow | None:
        """Logo Tiger 3 veya Mikro'nun gerçek bağımsız ana penceresini açar."""
        kod = normalize_profile_code(profil_kodu)
        if kod == "KLASIK":
            self.show()
            self.raise_()
            self.activateWindow()
            return self

        win = self._standalone_erp_windows.get(kod)
        if win is None:
            kullanici = getattr(self, "kullanici_adi", "SERVER")
            if kod == "LOGO_TIGER":
                from zirvepardus.apps.logo_tiger_app import launch_logo_tiger_app

                win = launch_logo_tiger_app(
                    self.repo,
                    firma_id=int(self.firma_id),
                    kullanici_adi=kullanici,
                    quick=True,
                )
            elif kod == "MIKRO":
                from zirvepardus.apps.mikro_app import launch_mikro_app

                win = launch_mikro_app(
                    self.repo,
                    firma_id=int(self.firma_id),
                    kullanici_adi=kullanici,
                    quick=True,
                )
            if win is None:
                return None
            self._standalone_erp_windows[kod] = win

        win._zirve_parent_window = self
        win.firma_id = int(self.firma_id)
        if hasattr(win, "_refresh_header"):
            win._refresh_header()
        if hasattr(self, "cmb_arayuz_profili"):
            k_idx = self.cmb_arayuz_profili.findData("KLASIK")
            if k_idx >= 0:
                self.cmb_arayuz_profili.blockSignals(True)
                self.cmb_arayuz_profili.setCurrentIndex(k_idx)
                self.cmb_arayuz_profili.blockSignals(False)
        win.showMaximized()
        win.raise_()
        win.activateWindow()
        self.hide()
        return win

    def _open_shortcut_comparison_dialog(self) -> None:
        """Öğrenciler için Klasik / Logo Tiger / Mikro kısayol karşılaştırma tablosu."""
        dlg = QtWidgets.QDialog(self)
        dlg.setWindowTitle("ERP Arayüzleri Kısayol & Akış Karşılaştırması")
        dlg.resize(780, 360)
        vl = QtWidgets.QVBoxLayout(dlg)

        info = QtWidgets.QLabel(
            "Aynı muhasebe çekirdeği üzerinde üç farklı sektörel ERP arayüzü arasındaki temel kısayol ve gezinme farkları:"
        )
        info.setWordWrap(True)
        vl.addWidget(info)

        rows = get_shortcut_comparison()
        tbl = QtWidgets.QTableWidget(len(rows), 4)
        tbl.setHorizontalHeaderLabels(["İşlem", "Klasik Finansman", "Logo Tiger 3", "Mikro Jump / Fly"])
        tbl.verticalHeader().setVisible(False)
        tbl.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        tbl.setAlternatingRowColors(True)
        for r_idx, row in enumerate(rows):
            tbl.setItem(r_idx, 0, QtWidgets.QTableWidgetItem(row["islem"]))
            tbl.setItem(r_idx, 1, QtWidgets.QTableWidgetItem(row["klasik"]))
            tbl.setItem(r_idx, 2, QtWidgets.QTableWidgetItem(row["logo"]))
            tbl.setItem(r_idx, 3, QtWidgets.QTableWidgetItem(row["mikro"]))
        tbl.horizontalHeader().setSectionResizeMode(QtWidgets.QHeaderView.Stretch)
        vl.addWidget(tbl, 1)

        btn_ok = QtWidgets.QPushButton("Kapat")
        btn_ok.clicked.connect(dlg.accept)
        vl.addWidget(btn_ok, 0, QtCore.Qt.AlignRight)
        dlg.exec_()

    # ------------------------------------------------------------------
    # 1. KLASİK MASAÜSTÜ MENÜ ÇUBUĞU (QMenuBar)
    # ------------------------------------------------------------------
    def _build_main_menu_bar(self) -> None:
        mb = self.menuBar()

        # Firma İşlemleri
        m_firma = mb.addMenu("&Firma İşlemleri")
        m_firma.addAction("Firma ve Dönem Seçimi [F9]", self.switch_firma_dialog)
        m_firma.addAction("Yeni Firma Aç [F3]", lambda: self._open_new_firma(False))
        m_firma.addAction("Boş Sınav Firması Aç", self.open_exam_firma_dialog)
        m_firma.addAction("Firma / Mükellef Bilgileri", lambda: self.open_module("firma_bilgileri"))
        m_firma.addSeparator()
        m_firma.addAction("Veritabanı Yedeği Al...", self.backup_database)
        m_firma.addAction("Yedekten Geri Yükle...", self.restore_database)
        m_firma.addSeparator()
        m_firma.addAction("Çıkış", self.close)

        # Ticari İşlemler (Ön Muhasebe)
        m_ticari = mb.addMenu("&Ticari İşlemler")
        m_ticari.addAction("Cari Hesap Kartları ve Ekstre", lambda: self.open_module("cari"))
        m_ticari.addAction("Stok Kartları ve Envanter", lambda: self.open_module("stok"))
        m_ticari.addAction("Fatura ve e-Fatura İşlemleri", lambda: self.open_module("fatura"))
        m_ticari.addAction("İrsaliye ve Sipariş Yönetimi", lambda: self.open_module("irsaliye"))
        m_ticari.addAction("Kasa İşlemleri ve Kasa Defteri", lambda: self.open_module("kasa"))
        m_ticari.addAction("Banka İşlemleri ve Ekstre", lambda: self.open_module("banka"))
        m_ticari.addAction("Çek / Senet Portföyü", lambda: self.open_module("cek_senet"))
        m_ticari.addAction("Cari Yaşlandırma, Mutabakat & Kur Değerleme", lambda: self.open_module("finans_analiz"))
        m_ticari.addAction("Üretim / Reçete (BOM) & Proje Kârlılığı", lambda: self.open_module("uretim_proje"))
        m_ticari.addAction("Gelir - Gider Fişi", lambda: self.open_module("gelir_gider"))
        m_ticari.addSeparator()
        m_ticari.addAction("Gider Pusulası Düzenleme [VUK 234]", lambda: self.open_module("gider_pusulasi"))
        m_ticari.addAction("Müstahsil Makbuzu Girişi [VUK 235]", lambda: self.open_module("mustahsil"))
        m_ticari.addAction("Serbest Meslek Makbuzu (e-SMM Alış/Gider)", lambda: self.open_module("smm"))
        m_ticari.addSeparator()
        m_ticari.addAction("Depo Tanımları ve Yönetimi", self.open_depolar_dialog)
        m_ticari.addAction("Satıcı / Plasiyer Tanımları ve Performans Raporu", self.open_saticilar_dialog)

        # Muhasebe İşlemleri
        m_muh = mb.addMenu("&Muhasebe İşlemleri")
        m_muh.addAction("İşletme Defteri (Gider ve Gelir Sayfaları)", lambda: self.open_module("isletme_defteri"))
        m_muh.addAction("Genel Muhasebe Fiş Girişi [Ctrl+F]", lambda: self.open_module("genel_muhasebe"))
        m_muh.addAction("Mizan ve Mali Tablolar", lambda: self.open_module("mizan_mali"))
        m_muh.addAction("Kira Entegrasyonu ve Tahakkuk Fişi", lambda: self.open_module("kira_entegrasyonu"))
        m_muh.addAction("Serbest Meslek Makbuzu (e-SMM) [Ctrl+Shift+S]", lambda: self.open_module("smm"))
        m_muh.addAction("GİB e-Belge Entegrasyonu (Express Aktarım) [Ctrl+G]", lambda: self.open_module("gib_ebelge"))
        m_muh.addAction("📘 Zirve e-Defter Yönetim Merkezi [Ctrl+Shift+D]", lambda: self.open_module("e_defter"))
        m_muh.addSeparator()
        m_muh.addAction("Tekdüzen Hesap Planı [F1]", lambda: self._open_tdhp_direct())
        m_muh.addAction("7/A Yansıtma Fişi Kes", lambda: self._open_yansitma_direct())
        m_muh.addAction("Dönem Sonu 7/A Yansıtma & 690 Kapanış Sihirbazı", lambda: self.open_module("donem_sonu"))

        # Express Aktarım Menüsü
        m_express = mb.addMenu("&Express Aktarım")
        m_express.addAction("⚡ GİB e-Belge Entegrasyonu [Ctrl+G]", lambda: self.open_module("gib_ebelge"))
        m_express.addAction("🏢 SM, SMMM, YMM Bilgileri ve e-Beyanname Şifreleri [F10 / F8]", lambda: self._open_smmm_dialog_direct())
        m_express.addAction("⚙️ Entegrasyon Ayarları", lambda: self._open_gib_ayarlar_direct())

        # Bordro ve Personel
        m_bor = mb.addMenu("&Bordro ve Personel")
        m_bor.addAction("Personel Kartları ve Ücret Bordrosu", lambda: self.open_module("personel_bordro"))
        m_bor.addAction("Demirbaş Listesi ve Amortisman Fişi", lambda: self.open_module("demirbas"))

        # Beyannameler
        m_beyan = mb.addMenu("&Beyannameler")
        m_beyan.addAction("KDV-1 Beyannamesi Özeti", lambda: self.open_module("beyannameler"))
        m_beyan.addAction("Muhtasar ve Prim Hizmet Beyannamesi", lambda: self.open_module("beyannameler"))
        m_beyan.addAction("Geçici Vergi Matrahı", lambda: self.open_module("beyannameler"))
        m_beyan.addAction("Form Ba / Form Bs Bildirimleri", lambda: self.open_module("beyannameler"))
        m_beyan.addSeparator()
        m_beyan.addAction("📅 Gelişmiş Muhasebeci Mali Takvimi (SMMM)", lambda: self.open_module("mali_takvim"))

        # e-Dönüşüm Portalları
        m_edonusum = mb.addMenu("&e-Dönüşüm Portalları")
        m_edonusum.addAction("🌐 Tüm e-Dönüşüm Portalları Simülatörü", self.open_edonusum_simulator)
        m_edonusum.addSeparator()
        m_edonusum.addAction("🏛️ GİB e-Beyanname (ebyn.gib.gov.tr)", lambda: self.open_edonusum_simulator(0))
        m_edonusum.addAction("🔴 Dijital Vergi Dairesi & e-Tebligat", lambda: self.open_edonusum_simulator(1))
        m_edonusum.addAction("🛡️ SGK İşveren Sistemi (e-Sigorta)", lambda: self.open_edonusum_simulator(2))
        m_edonusum.addAction("📘 Defter-Beyan Sistemi (defterbeyan.gov.tr)", lambda: self.open_edonusum_simulator(3))
        m_edonusum.addAction("📑 GİB e-Defter ve Berat Portalı", lambda: self.open_edonusum_simulator(4))
        m_edonusum.addAction("📘 Zirve e-Defter Yönetim Merkezi", lambda: self.open_module("e_defter"))
        m_edonusum.addAction("📄 Zirve e-Fatura / e-Arşiv / e-Belge Gönderim Paketi", self._open_ebelge_paketi_direct)
        m_edonusum.addAction("🧾 GİB e-Arşiv Fatura (5.000 / 30.000 TL)", lambda: self.open_edonusum_simulator(5))

        # Eğitim ve Güvenlik
        m_sinav = mb.addMenu("&Eğitim ve Sınav")
        m_sinav.addAction("🎓 Öğrenci Sınav Firması Aç [Alt+S]", lambda: self.open_sinav_merkezi(0))
        m_sinav.addAction("📊 Sınav Değerlendirme & Puanlama Tutanağı", lambda: self.open_sinav_merkezi(1))
        m_sinav.addSeparator()
        m_sinav.addAction("💾 Veritabanı Yedeği Al (Backup)", self.backup_database)
        m_sinav.addAction("🔄 Yedekten Geri Yükle (Restore)", self.restore_database)
        m_sinav.addAction("🧹 Aktif Firma Hareketlerini Sıfırla", lambda: self.open_sinav_merkezi(2))

        # Araçlar ve Yardım
        m_arac = mb.addMenu("&Araçlar")
        m_arac.addAction("🧮 Hesap Makinesi (Pardus / Sistem)", self.open_hesap_makinesi)
        m_arac.addAction("🔢 KDV & Stopaj Hesap Makinesi", self.open_kdv_calculator)
        m_arac.addSeparator()
        m_arac.addAction("📝 Ajanda & Kullanıcı Notları", self.open_ajanda_notlar)
        m_arac.addAction("📅 Gelişmiş Muhasebeci Mali Takvimi (SMMM)", lambda: self.open_module("mali_takvim"))
        m_arac.addAction("📥 Toplu Excel/CSV Veri Aktarım & Açılış Fişi", lambda: self.open_module("veri_aktarim"))
        m_arac.addAction("🔔 Akıllı Uyarılar & Hatırlatmalar", self.open_uyarilar_dialog)
        m_arac.addAction("📁 Resmi Evrak ve Dijital Arşiv", self.open_arsiv_dialog)
        m_arac.addSeparator()
        m_arac.addAction("⌨️ Klavye Kısayolları Rehberi [Shift+F1]", self.open_shortcuts_dialog)
        m_arac.addAction("🚀 Güncelleme Notları (Ocak 2026)", self.open_guncelleme_dialog)

    def _open_ebelge_paketi_direct(self) -> None:
        from zirvepardus.ui.e_belge_paketi import ZirveEBelgePaketiDialog

        fid = int(self.firma_id or self.repo.list_firmalar()[0]["id"])
        ZirveEBelgePaketiDialog(self.repo, fid, mod="EFATURA", parent=self).exec_()

    def open_edonusum_simulator(self, portal_index: int = 0) -> None:
        """e-Dönüşüm ve Kamu Portalları Simülatörünü açar."""
        from zirvepardus.edonusum.main_window import EDonusumMainWindow
        if not hasattr(self, "_edonusum_win") or self._edonusum_win is None:
            self._edonusum_win = EDonusumMainWindow(self.repo, firma_id=self.firma_id)
        else:
            self._edonusum_win.set_firma_id(self.firma_id)
        self._edonusum_win.switch_portal(portal_index)
        self._edonusum_win.show()
        self._edonusum_win.raise_()
        self._edonusum_win.activateWindow()

    def _open_new_firma(self, sinav_modu: bool) -> None:
        if sinav_modu:
            self.open_sinav_merkezi(0)
            return
        dlg = YeniFirmaDialog(self.repo, sinav_modu=sinav_modu, parent=self)
        if dlg.exec_() == QtWidgets.QDialog.Accepted and dlg.olusan_firma_id:
            self.close_all_module_tabs()
            self.firma_id = int(dlg.olusan_firma_id)
            self.refresh_firma_context()

    def _open_tdhp_direct(self) -> None:
        gm = self.open_module("genel_muhasebe")
        if isinstance(gm, GenelMuhasebeWidget):
            gm.tabs.setCurrentIndex(2)

    def _open_yansitma_direct(self) -> None:
        gm = self.open_module("genel_muhasebe")
        if isinstance(gm, GenelMuhasebeWidget):
            gm.tabs.setCurrentIndex(5)

    def _open_smmm_dialog_direct(self) -> None:
        from zirvepardus.ui.gib_ebelge import ZirveSmmmBilgileriDialog
        dlg = ZirveSmmmBilgileriDialog(self.repo, parent=self)
        if QtWidgets.QApplication.platformName() != "offscreen":
            dlg.exec_()

    def _open_gib_ayarlar_direct(self) -> None:
        from zirvepardus.ui.gib_ebelge import ZirveEBelgeEntegrasyonAyarlariDialog
        firma = self.repo.get_firma(self.firma_id) or {}
        is_bilanco = firma.get("defter_turu") != "ISLETME"
        dlg = ZirveEBelgeEntegrasyonAyarlariDialog(is_bilanco=is_bilanco, parent=self)
        if QtWidgets.QApplication.platformName() != "offscreen":
            dlg.exec_()

    # ------------------------------------------------------------------
    # 2. ÜST KURUMSAL BAŞLIK ŞERİDİ
    # ------------------------------------------------------------------
    # ------------------------------------------------------------------
    # 2. ÜST BEYAZ ŞERİT (Zirve Logo, Araçlar ve Pencere Kontrolleri)
    # ------------------------------------------------------------------
    def _build_top_header(self) -> QtWidgets.QFrame:
        """Resmi Zirve v10 üst beyaz çubuğu: Mor Zirve logosu, 'Üretim' başlığı, vektörel gri araç ikonları ve hızlı butonlar."""
        bar = QtWidgets.QFrame()
        bar.setObjectName("TopHeaderBar")
        bar.setStyleSheet(
            "QFrame#TopHeaderBar {"
            "  background-color: #FFFFFF;"
            "  border-bottom: 1px solid #EAECEF;"
            "  min-height: 48px;"
            "  max-height: 50px;"
            "}"
        )
        hl = QtWidgets.QHBoxLayout(bar)
        hl.setContentsMargins(20, 4, 16, 4)
        hl.setSpacing(8)

        # 1. Zirve Logo: Mor daire içinde 'ü', üstte 'zirve', altında kalın 'Üretim'
        logo_box = QtWidgets.QHBoxLayout()
        logo_box.setSpacing(7)

        logo_lbl = QtWidgets.QLabel()
        pix = QtGui.QPixmap(32, 32)
        pix.fill(QtCore.Qt.transparent)
        p = QtGui.QPainter(pix)
        p.setRenderHint(QtGui.QPainter.Antialiasing, True)
        p.setBrush(QtGui.QBrush(QtGui.QColor("#781D68")))
        p.setPen(QtCore.Qt.NoPen)
        p.drawEllipse(1, 1, 30, 30)
        p.setFont(QtGui.QFont("DejaVu Sans", 15, QtGui.QFont.Bold))
        p.setPen(QtGui.QColor("#FFFFFF"))
        p.drawText(QtCore.QRectF(0, 0, 32, 30), QtCore.Qt.AlignCenter, "ü")
        p.end()
        logo_lbl.setPixmap(pix)
        logo_lbl.setFixedSize(32, 32)
        logo_box.addWidget(logo_lbl)

        title_col = QtWidgets.QVBoxLayout()
        title_col.setContentsMargins(0, 0, 0, 0)
        title_col.setSpacing(0)
        lbl_brand_sub = QtWidgets.QLabel("pardus")
        lbl_brand_sub.setStyleSheet("font-size: 8.5px; font-weight: bold; color: #4A5568; margin-bottom: -2px;")
        lbl_brand_main = QtWidgets.QLabel("Muhasebe")
        lbl_brand_main.setStyleSheet("font-size: 16px; font-weight: bold; color: #333842;")
        title_col.addWidget(lbl_brand_sub)
        title_col.addWidget(lbl_brand_main)
        logo_box.addLayout(title_col)

        hl.addLayout(logo_box)
        hl.addStretch(1)

        # 2. Orta-Sağ: Resmi Zirve Düz Gri Vektörel Araç İkonları (2 Grup)
        def _add_tool_btn(layout: QtWidgets.QHBoxLayout, icon_key: str, tooltip: str, cb: Callable[[], Any]) -> None:
            btn = QtWidgets.QPushButton()
            btn.setIcon(make_zirve_toolbar_icon(icon_key, "#828A95", 20))
            btn.setIconSize(QtCore.QSize(20, 20))
            btn.setToolTip(tooltip)
            btn.setFixedSize(28, 28)
            btn.setCursor(QtCore.Qt.PointingHandCursor)
            btn.setStyleSheet(
                "QPushButton { background: transparent; border: none; border-radius: 4px; }"
                "QPushButton:hover { background-color: #F1F5F9; }"
            )
            btn.clicked.connect(cb)
            layout.addWidget(btn)

        tools_grp1 = QtWidgets.QHBoxLayout()
        tools_grp1.setSpacing(6)
        for ik, tip, fn in [
            ("warning", "Akıllı Uyarılar ve Bildirimler", self.open_uyarilar_dialog),
            ("globe", "e-Dönüşüm ve Kamu Portalları", self.open_edonusum_simulator),
            ("archive", "Resmi Evrak ve Dosya Arşivi", self.open_arsiv_dialog),
            ("bell", "Gelişmiş Muhasebeci Mali Takvimi (SMMM)", lambda: self.open_module("mali_takvim")),
            ("cash", "Hesap Makinesi (Pardus / KDV)", self.open_hesap_makinesi),
            ("book", "Klavye Kısayolları Rehberi", self.open_shortcuts_dialog),
            ("pin", "Şube ve Lokasyon Bilgisi", lambda: self.open_module_tab_direct("firma_bilgileri", 2)),
        ]:
            _add_tool_btn(tools_grp1, ik, tip, fn)
        hl.addLayout(tools_grp1)

        sep1 = QtWidgets.QFrame()
        sep1.setFrameShape(QtWidgets.QFrame.VLine)
        sep1.setStyleSheet("background-color: #CBD5E1; max-width: 1px; margin: 6px 8px;")
        hl.addWidget(sep1)

        tools_grp2 = QtWidgets.QHBoxLayout()
        tools_grp2.setSpacing(6)
        for ik, tip, fn in [
            ("download", "Güncelleme Notları", self.open_guncelleme_dialog),
            ("cloud", "Pardus Drive Bulut Yedek", self.backup_database),
            ("keyboard", "Klavye Kısayolları", self.open_shortcuts_dialog),
            ("info", "Firma ve Dönem Bilgileri", lambda: self.open_module("firma_bilgileri")),
            ("chat", "Mesajlar ve Duyurular", self.open_guncelleme_dialog),
            ("edit", "Ajanda & Notlar", self.open_ajanda_notlar),
            ("help", "Yardım Merkezi", self.open_shortcuts_dialog),
        ]:
            _add_tool_btn(tools_grp2, ik, tip, fn)
        hl.addLayout(tools_grp2)

        sep2 = QtWidgets.QFrame()
        sep2.setFrameShape(QtWidgets.QFrame.VLine)
        sep2.setStyleSheet("background-color: #CBD5E1; max-width: 1px; margin: 6px 8px;")
        hl.addWidget(sep2)

        # Arayüz Profili Seçici (Klasik / Logo Tiger 3 / Mikro)
        lbl_erp = QtWidgets.QLabel("Arayüz:")
        lbl_erp.setStyleSheet("color: #334155; font-weight: bold; font-size: 10.5px;")
        hl.addWidget(lbl_erp)

        self.cmb_arayuz_profili = QtWidgets.QComboBox()
        self.cmb_arayuz_profili.setObjectName("ArayuzProfilCombo")
        for kod in ("KLASIK", "LOGO_TIGER", "MIKRO"):
            self.cmb_arayuz_profili.addItem(ERP_PROFILES[kod]["kisa_ad"], kod)
        self.cmb_arayuz_profili.setToolTip("Çalışma Arayüzü Profili (Klasik / Logo Tiger 3 / Mikro)")
        self.cmb_arayuz_profili.setMinimumWidth(105)
        self.cmb_arayuz_profili.activated.connect(self._on_user_erp_selected)
        hl.addWidget(self.cmb_arayuz_profili)

        btn_erp_kisayol = QtWidgets.QPushButton("ERP Kısayol")
        btn_erp_kisayol.setCursor(QtCore.Qt.PointingHandCursor)
        btn_erp_kisayol.setToolTip("Klasik, Logo Tiger 3 ve Mikro kısayol karşılaştırması")
        btn_erp_kisayol.setStyleSheet(
            "QPushButton { background: #EFF6FF; color: #1E40AF; border: 1px solid #93C5FD; border-radius: 4px; padding: 4px 8px; font-weight: bold; font-size: 10.5px; }"
            "QPushButton:hover { background: #DBEAFE; }"
        )
        btn_erp_kisayol.clicked.connect(self._open_shortcut_comparison_dialog)
        hl.addWidget(btn_erp_kisayol)

        # Hızlı Butonlar
        btn_firma = QtWidgets.QPushButton("Firma Değiştir [F9]")
        btn_firma.setCursor(QtCore.Qt.PointingHandCursor)
        btn_firma.setStyleSheet(
            "QPushButton { background: #F8FAFC; color: #334155; border: 1px solid #CBD5E1; border-radius: 4px; padding: 4px 10px; font-weight: bold; font-size: 10.5px; }"
            "QPushButton:hover { background: #E2E8F0; border-color: #94A3B8; }"
        )
        btn_firma.clicked.connect(self.switch_firma_dialog)
        hl.addWidget(btn_firma)

        btn_sinav = QtWidgets.QPushButton("Sınav Modu")
        btn_sinav.setCursor(QtCore.Qt.PointingHandCursor)
        btn_sinav.setStyleSheet(
            "QPushButton { background: #FFFBEB; color: #92400E; border: 1px solid #F59E0B; border-radius: 4px; padding: 4px 10px; font-weight: bold; font-size: 10.5px; }"
            "QPushButton:hover { background: #FEF3C7; }"
        )
        btn_sinav.clicked.connect(self.open_exam_firma_dialog)
        hl.addWidget(btn_sinav)

        # Test uyumluluğu için görünmez label
        self.lbl_firma_badge = QtWidgets.QLabel("")
        self.lbl_firma_badge.setVisible(False)
        hl.addWidget(self.lbl_firma_badge)

        return bar

    # ------------------------------------------------------------------
    # 3. ZİRVE RESMİ V10 MASAÜSTÜ MODÜL PANOSU (2 KUŞAKLI GERÇEK MİMARİ)
    # ------------------------------------------------------------------
    def _build_dashboard_page(self) -> QtWidgets.QWidget:
        """Resmi Zirve v10 İki Kuşaklı Ana Menü: Üst Beyaz Kuşak (Firma, Duyuru, Güncelleme, Sekmeler) + Alt Adaçayı Tuval."""
        self._selected_category = "ticari"

        scroll = QtWidgets.QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QtWidgets.QFrame.NoFrame)
        scroll.setStyleSheet("QScrollArea { background-color: #C2CEC8; border: none; }")

        page = QtWidgets.QWidget()
        page.setObjectName("ZirveV10Canvas")
        page.setStyleSheet("QWidget#ZirveV10Canvas { background-color: #C2CEC8; }")
        root_vbox = QtWidgets.QVBoxLayout(page)
        root_vbox.setContentsMargins(0, 0, 0, 0)
        root_vbox.setSpacing(0)

        # ==============================================================
        # KUŞAK 1: BEYAZ ÜST PANEL (Firma Başlığı, Duyuru, Güncelleme, Sekmeler ve Sağda Eski Menü)
        # ==============================================================
        top_white_band = QtWidgets.QFrame()
        top_white_band.setObjectName("ZirveWhiteTopBand")
        top_white_band.setStyleSheet(
            "QFrame#ZirveWhiteTopBand {"
            "  background-color: #FFFFFF;"
            "  border: none;"
            "}"
        )
        band_hl = QtWidgets.QHBoxLayout(top_white_band)
        band_hl.setContentsMargins(22, 12, 0, 0)
        band_hl.setSpacing(12)

        band_left_vbox = QtWidgets.QVBoxLayout()
        band_left_vbox.setContentsMargins(0, 0, 14, 0)
        band_left_vbox.setSpacing(10)

        # 1A. Üst Bilgi Satırı: Sol (Firma + Duyuru) | Sağ (Güncelleme İçerik Listesi)
        info_row = QtWidgets.QHBoxLayout()
        info_row.setSpacing(24)

        left_info = QtWidgets.QVBoxLayout()
        left_info.setSpacing(8)

        self.lbl_v10_firma_header = QtWidgets.QLabel("DENEME - Yıl: 2026 - Kullanıcı: SERVER")
        self.lbl_v10_firma_header.setStyleSheet(
            "font-size: 13.5px; font-weight: bold; color: #333A45; background: transparent;"
        )
        left_info.addWidget(self.lbl_v10_firma_header)

        # Duyuru Başlığı + 5 Yuvarlak Nokta (4. mavi aktif nokta)
        duyuru_hdr = QtWidgets.QHBoxLayout()
        duyuru_hdr.setSpacing(18)
        lbl_duyuru_tag = QtWidgets.QLabel("Duyuru")
        lbl_duyuru_tag.setStyleSheet("color: #A0AAB5; font-weight: bold; font-size: 11px;")
        duyuru_hdr.addWidget(lbl_duyuru_tag)

        dots_lbl = QtWidgets.QLabel()
        dots_pix = QtGui.QPixmap(66, 12)
        dots_pix.fill(QtCore.Qt.transparent)
        dp = QtGui.QPainter(dots_pix)
        dp.setRenderHint(QtGui.QPainter.Antialiasing, True)
        dp.setPen(QtCore.Qt.NoPen)
        for di in range(5):
            dp.setBrush(QtGui.QBrush(QtGui.QColor("#3B82F6" if di == 3 else "#DCE1E7")))
            dp.drawEllipse(di * 13 + 2, 2, 7, 7)
        dp.end()
        dots_lbl.setPixmap(dots_pix)
        dots_lbl.setFixedSize(66, 12)
        duyuru_hdr.addWidget(dots_lbl)
        duyuru_hdr.addStretch(1)
        left_info.addLayout(duyuru_hdr)

        lbl_duyuru_link = QtWidgets.QLabel(
            "<a href='#' style='color: #3B82F6; text-decoration: none; font-size: 11.5px;'>"
            "Pardus Muhasebe Laboratuvar ve Kurumsal Sürümü Güncellemesi Yayında!</a>"
        )
        lbl_duyuru_link.setTextFormat(QtCore.Qt.RichText)
        lbl_duyuru_link.linkActivated.connect(lambda _u: self.open_guncelleme_dialog())
        left_info.addWidget(lbl_duyuru_link)
        left_info.addStretch(1)

        info_row.addLayout(left_info, 5)

        # Sağ: Güncelleme İçerik Listesi (Word-wrap aktif, sağdan kesilmez)
        guncelleme_box = QtWidgets.QFrame()
        guncelleme_box.setCursor(QtCore.Qt.PointingHandCursor)
        guncelleme_box.setToolTip("Güncelleme İçeriğini Görüntülemek İçin Tıklayınız")
        guncelleme_box.setMinimumWidth(420)
        guncelleme_box.setMaximumWidth(520)
        guncelleme_box.setStyleSheet(
            "QFrame { background: transparent; border: none; }"
            "QFrame:hover QLabel { color: #2563EB; }"
        )
        gb_vbox = QtWidgets.QVBoxLayout(guncelleme_box)
        gb_vbox.setContentsMargins(0, 4, 8, 0)
        gb_vbox.setSpacing(5)

        lbl_gnc_title = QtWidgets.QLabel("Güncelleme İçerik Listesi")
        lbl_gnc_title.setStyleSheet("font-size: 11px; font-weight: bold; color: #A0AAB5;")
        lbl_gnc_body = QtWidgets.QLabel(
            "Pardus muhasebe masaüstü programları v2026.1 güncelleme içeriği\n"
            "1. Express aktarım (stoklu), indirilen faturanın aynı ekranda ön izlemeye alınması..."
        )
        lbl_gnc_body.setWordWrap(True)
        lbl_gnc_body.setStyleSheet("font-size: 10.5px; font-weight: bold; color: #333A45; line-height: 1.35;")
        gb_vbox.addWidget(lbl_gnc_title)
        gb_vbox.addWidget(lbl_gnc_body)
        gb_vbox.addStretch(1)
        guncelleme_box.mousePressEvent = lambda _e: self.open_guncelleme_dialog()

        info_row.addWidget(guncelleme_box, 4)
        band_left_vbox.addLayout(info_row)

        band_left_vbox.addSpacing(6)

        # 1B. Kategori Sekmeleri Çubuğu (Beyaz zeminin en altında, aktif sekme alttaki adaçayı tuvaliyle birleşir!)
        tab_bar_row = QtWidgets.QHBoxLayout()
        tab_bar_row.setContentsMargins(16, 0, 8, 0)
        tab_bar_row.setSpacing(8)

        self.btn_flt_ticari = QtWidgets.QPushButton("Ticari")
        self.btn_flt_ticari.setObjectName("ZirveCatTab")
        self.btn_flt_ticari.setCheckable(True)
        self.btn_flt_ticari.setChecked(True)
        self.btn_flt_ticari.setCursor(QtCore.Qt.PointingHandCursor)
        self.btn_flt_ticari.setFixedSize(88, 32)
        self.btn_flt_ticari.clicked.connect(lambda: self._set_category_filter("ticari"))
        tab_bar_row.addWidget(self.btn_flt_ticari)

        self.btn_flt_muhasebe = QtWidgets.QPushButton("Muhasebe")
        self.btn_flt_muhasebe.setObjectName("ZirveCatTab")
        self.btn_flt_muhasebe.setCheckable(True)
        self.btn_flt_muhasebe.setCursor(QtCore.Qt.PointingHandCursor)
        self.btn_flt_muhasebe.setFixedSize(96, 32)
        self.btn_flt_muhasebe.clicked.connect(lambda: self._set_category_filter("muhasebe"))
        tab_bar_row.addWidget(self.btn_flt_muhasebe)

        self.btn_flt_all = QtWidgets.QPushButton("Üretim")
        self.btn_flt_all.setObjectName("ZirveCatTab")
        self.btn_flt_all.setCheckable(True)
        self.btn_flt_all.setCursor(QtCore.Qt.PointingHandCursor)
        self.btn_flt_all.setFixedSize(88, 32)
        self.btn_flt_all.clicked.connect(lambda: self._set_category_filter("uretim"))
        tab_bar_row.addWidget(self.btn_flt_all)

        tab_bar_row.addStretch(1)

        # Hata / Görüş Bildir (Sağ altta beyaz kuşak içinde, gri konuşma ikonuyla)
        btn_feedback = QtWidgets.QPushButton("  Hata/Görüş Bildir")
        btn_feedback.setIcon(make_zirve_toolbar_icon("chat", "#94A3B8", 16))
        btn_feedback.setIconSize(QtCore.QSize(16, 16))
        btn_feedback.setCursor(QtCore.Qt.PointingHandCursor)
        btn_feedback.setStyleSheet(
            "QPushButton {"
            "  background-color: transparent;"
            "  color: #475569;"
            "  border: none;"
            "  font-weight: bold;"
            "  font-size: 10.5px;"
            "  padding: 4px 10px;"
            "}"
            "QPushButton:hover { color: #1E293B; background-color: #F1F5F9; border-radius: 4px; }"
        )
        btn_feedback.clicked.connect(self.open_shortcuts_dialog)
        tab_bar_row.addWidget(btn_feedback)

        band_left_vbox.addLayout(tab_bar_row)
        band_hl.addLayout(band_left_vbox, 1)

        # Sağ Kenar: Döndürülmüş (-90°) 'Eski Menü' Dikey Kulakçığı
        eski_col = QtWidgets.QVBoxLayout()
        eski_col.setContentsMargins(0, 18, 0, 8)
        btn_eski_menu = ZirveVerticalTabButton("Eski Menü", parent=top_white_band)
        btn_eski_menu.setToolTip("Firma ve Dönem Seçimi / Klasik Menü [F9]")
        btn_eski_menu.clicked.connect(self.switch_firma_dialog)
        eski_col.addWidget(btn_eski_menu, 0, QtCore.Qt.AlignRight | QtCore.Qt.AlignTop)
        eski_col.addStretch(1)
        band_hl.addLayout(eski_col)

        root_vbox.addWidget(top_white_band)

        # ==============================================================
        # KUŞAK 2: ADAÇAYI YEŞİLİ MODÜL TUVALİ (Üste Hizalı, 3 Sütunlu Gruplar)
        # ==============================================================
        sage_area = QtWidgets.QFrame()
        sage_area.setObjectName("ZirveSageCanvas")
        sage_area.setStyleSheet("QFrame#ZirveSageCanvas { background-color: #C2CEC8; border: none; }")
        sage_vbox = QtWidgets.QVBoxLayout(sage_area)
        sage_vbox.setContentsMargins(10, 12, 14, 10)
        sage_vbox.setSpacing(8)

        panels_row = QtWidgets.QHBoxLayout()
        panels_row.setContentsMargins(0, 0, 0, 0)
        panels_row.setSpacing(18)

        # Panel 1: TİCARİ İŞLEMLER (ÖN MUHASEBE)
        self.panel_ticari = ZirveSectionPanel(
            title="TİCARİ İŞLEMLER (ÖN MUHASEBE)",
            subtitle="",
            badge_text="10 Modül",
            icon_code="TİC",
            header_color="#2B6CB0",
        )
        self.panel_ticari.layout().setContentsMargins(0, 0, 0, 0)
        self.panel_ticari.grid.setHorizontalSpacing(6)
        self.panel_ticari.grid.setVerticalSpacing(6)
        self.grp_ticari = self.panel_ticari
        self.ticari_buttons: list[tuple[Any, dict[str, Any]]] = []
        self._all_ticari_cards: list[tuple[ZirveModuleCard, dict[str, Any]]] = []

        # Panel 2: GENEL MUHASEBE VE DEFTERLER
        self.panel_muhasebe = ZirveSectionPanel(
            title="GENEL MUHASEBE VE DEFTERLER",
            subtitle="",
            badge_text="12 Modül",
            icon_code="MUH",
            header_color="#2B6CB0",
        )
        self.panel_muhasebe.layout().setContentsMargins(0, 0, 0, 0)
        self.panel_muhasebe.grid.setHorizontalSpacing(6)
        self.panel_muhasebe.grid.setVerticalSpacing(6)
        self.grp_muhasebe = self.panel_muhasebe
        self.muhasebe_buttons: list[tuple[Any, dict[str, Any]]] = []

        # Resmi Zirve v10 Ticari 3'lü Blok Yerleşimi (Aralarında 18px grup boşluğu: col 3 ve col 7 spacer)
        # Grup 1 (col 0,1,2) | Spacer (col 3) | Grup 2 (col 4,5,6) | Spacer (col 7) | Grup 3 (col 8,9,10)
        col_assignments = [
            # Grup 1: Temel Ticari Modüller
            ({"key": "firma_bilgileri", "title": "Firma Bilgileri", "badge": "FRM"}, 0, 0),
            ({"key": "siparis", "title": "Sipariş", "badge": "SİP"}, 1, 0),
            ({"key": "kasa", "title": "Kasa", "badge": "KSA"}, 2, 0),

            ({"key": "fatura", "title": "Fatura", "badge": "FTR"}, 0, 1),
            ({"key": "stok", "title": "Stok", "badge": "STK"}, 1, 1),
            ({"key": "banka", "title": "Banka", "badge": "BNK"}, 2, 1),

            ({"key": "irsaliye", "title": "İrsaliye", "badge": "İRS"}, 0, 2),
            ({"key": "cari", "title": "Cari", "badge": "CRİ", "active": True}, 1, 2),
            ({"key": "cek_senet", "title": "Çek - Senet", "badge": "ÇEK"}, 2, 2),

            # Grup 2: Gider/Gelir, Gider Pusulası, e-Fatura, e-Arşiv ve Servis (col 4, 5, 6)
            ({"key": "gelir_gider", "title": "Gider", "badge": "MSF"}, 0, 4),
            ({"key": "earsiv", "title": "e-Arşiv Fatura", "badge": "EAR"}, 1, 4),
            ({"key": "servis", "title": "Servis", "badge": "SRV"}, 2, 4),
            ({"key": "gider_pusulasi", "title": "Gider Pusulası\n[VUK 234]", "badge": "GDR"}, 3, 4),

            ({"key": "gelir", "title": "Gelir", "badge": "GLR"}, 0, 5),
            ({"key": "efatura", "title": "e-Fatura İşlemleri", "badge": "EFT"}, 1, 5),
            ({"key": "devir", "title": "Devir", "badge": "DVR"}, 2, 5),
            ({"key": "earsiv_int", "title": "e-Arşiv Fatura\n(İnteraktif)", "badge": "EAI"}, 3, 5),

            ({"key": "rapor", "title": "Ticari Raporları", "badge": "RPR"}, 0, 6),
            ({"key": "editor", "title": "Editör - Dilekçeler", "badge": "EDT"}, 1, 6),
            ({"key": "ayarlar", "title": "Ticari Ayarları", "badge": "AYR"}, 2, 6),

            # Grup 3: e-Dönüşüm, Müstahsil Makbuzu, Finansal Servisler, Hızlı Satış ve Zirve Drive (col 8, 9, 10)
            ({"key": "mustahsil", "title": "Müstahsil Makbuzu\n[VUK 235]", "badge": "MST"}, 0, 8),
            ({"key": "finansal", "title": "Finansal Servisler", "badge": "FNS"}, 1, 8),
            ({"key": "hizli_satis", "title": "Hızlı Satış (POS)\n[TurkuazPOS]", "badge": "POS"}, 2, 8),

            ({"key": "entegrasyon", "title": "Entegrasyon İşlemleri", "badge": "ENT"}, 0, 9),
            ({"key": "mevzuat", "title": "Online Mevzuat Bilgi\nSistemi", "badge": "MVZ"}, 1, 9),

            ({"key": "eirsaliye", "title": "E-İrsaliye", "badge": "EIR"}, 0, 10),
            ({"key": "drive", "title": "Pardus Drive Planlayıcı", "badge": "DRV"}, 1, 10),
            ({"key": "mali_takvim", "title": "Mali Takvim\n(SMMM Ajanda)", "badge": "TKV"}, 2, 10),
        ]

        # 3'lü modül blokları arasındaki resmi Zirve grup boşlukları
        self.panel_ticari.grid.setColumnMinimumWidth(3, 14)
        self.panel_ticari.grid.setColumnMinimumWidth(7, 14)

        for mod, r, c in col_assignments:
            card = self._create_zirve_card(mod)
            self.panel_ticari.grid.addWidget(card, r, c)
            self._all_ticari_cards.append((card, mod))
            if any(m["key"] == mod["key"] for m in self.MODULES_TICARI):
                orig_mod = next(m for m in self.MODULES_TICARI if m["key"] == mod["key"])
                self.ticari_buttons.append((card, orig_mod))

        for mod in self.MODULES_TICARI:
            if not any(m["key"] == mod["key"] for _, m in self.ticari_buttons):
                card = self._create_zirve_card(mod)
                card.setVisible(False)
                self.panel_ticari.grid.addWidget(card, 4, 0)
                self.ticari_buttons.append((card, mod))

        panels_row.addWidget(self.panel_ticari, 0, QtCore.Qt.AlignTop | QtCore.Qt.AlignLeft)

        # Muhasebe Grubu (3'lü blok boşluğu ile düzenli yerleşim)
        self.panel_muhasebe.grid.setColumnMinimumWidth(3, 14)
        for idx, mod in enumerate(self.MODULES_MUHASEBE):
            card_mod = dict(mod)
            if idx == 1:  # Genel Muhasebe seçili vurgu
                card_mod["active"] = True
            card = self._create_zirve_card(card_mod)
            r = idx % 3
            raw_c = idx // 3
            c = raw_c + (1 if raw_c >= 3 else 0)
            self.panel_muhasebe.grid.addWidget(card, r, c)
            self.muhasebe_buttons.append((card, mod))

        panels_row.addWidget(self.panel_muhasebe, 0, QtCore.Qt.AlignTop | QtCore.Qt.AlignLeft)
        self.panel_muhasebe.setVisible(False)

        # Panel 3: ÜRETİM VE ENVANTER İŞLEMLERİ
        self.panel_uretim = ZirveSectionPanel(
            title="ÜRETİM VE ENVANTER İŞLEMLERİ",
            subtitle="",
            badge_text="6 Modül",
            icon_code="ÜRT",
            header_color="#2B6CB0",
        )
        self.panel_uretim.layout().setContentsMargins(0, 0, 0, 0)
        self.panel_uretim.grid.setHorizontalSpacing(6)
        self.panel_uretim.grid.setVerticalSpacing(6)
        self.uretim_buttons: list[tuple[ZirveModuleCard, dict[str, Any]]] = []
        uretim_mods = [
            ({"key": "stok", "title": "Stok / Hammadde\nKartları", "badge": "STK", "active": True}, 0, 0),
            ({"key": "irsaliye", "title": "Üretim Sevk ve\nİrsaliye", "badge": "İRS"}, 1, 0),
            ({"key": "fatura", "title": "Üretim / Fason\nFaturaları", "badge": "FTR"}, 0, 1),
            ({"key": "siparis", "title": "Üretim Sipariş\nTakibi", "badge": "SİP"}, 1, 1),
            ({"key": "demirbas", "title": "Makine / Tesis ve\nAmortisman", "badge": "DMB"}, 0, 2),
            ({"key": "mizan_mali", "title": "Üretim Maliyet ve\nMizan", "badge": "MZN"}, 1, 2),
        ]
        for umod, ur, uc in uretim_mods:
            ucard = self._create_zirve_card(umod)
            self.panel_uretim.grid.addWidget(ucard, ur, uc)
            self.uretim_buttons.append((ucard, umod))

        panels_row.addWidget(self.panel_uretim, 0, QtCore.Qt.AlignTop | QtCore.Qt.AlignLeft)
        self.panel_uretim.setVisible(False)

        panels_row.addStretch(1)
        sage_vbox.addLayout(panels_row)

        # Modül karolarını üste yaslamak için esnek boşluk karoların ALTINA konur!
        sage_vbox.addStretch(1)

        # ==============================================================
        # ALT ŞERİT: Hızlı Menü Aktif (Ctrl+T) (kutucuk sağda) ve Arama
        # ==============================================================
        bottom_bar = QtWidgets.QHBoxLayout()
        bottom_bar.setContentsMargins(14, 4, 6, 4)
        bottom_bar.setSpacing(10)

        chk_hizli = QtWidgets.QCheckBox("Hızlı Menü Aktif (Ctrl+T)")
        chk_hizli.setLayoutDirection(QtCore.Qt.RightToLeft)
        chk_hizli.setChecked(False)
        chk_hizli.setCursor(QtCore.Qt.PointingHandCursor)
        chk_hizli.setStyleSheet(
            "QCheckBox { font-size: 11px; color: #5A6570; spacing: 6px; background: transparent; }"
            "QCheckBox::indicator { width: 12px; height: 12px; background: #FFFFFF; border: 1px solid #94A3B8; border-radius: 2px; }"
            "QCheckBox::indicator:checked { background: #4A90E2; border-color: #2B6CB0; }"
        )
        bottom_bar.addWidget(chk_hizli)

        bottom_bar.addStretch(1)

        lbl_search_icon = QtWidgets.QLabel("Modül Ara:")
        lbl_search_icon.setStyleSheet("font-size: 10.5px; font-weight: bold; color: #475569; background: transparent;")
        bottom_bar.addWidget(lbl_search_icon)

        self.txt_modul_ara = QtWidgets.QLineEdit()
        self.txt_modul_ara.setObjectName("ZirveDashSearch")
        self.txt_modul_ara.setPlaceholderText("Modül veya işlem ara [F3]...")
        self.txt_modul_ara.setFixedSize(210, 26)
        self.txt_modul_ara.setStyleSheet(
            "QLineEdit#ZirveDashSearch {"
            "  background-color: #FFFFFF;"
            "  border: 1px solid #9FAEA8;"
            "  border-radius: 3px;"
            "  padding: 2px 8px;"
            "  font-size: 10.5px;"
            "  color: #1E293B;"
            "}"
            "QLineEdit#ZirveDashSearch:focus { border: 1.5px solid #4A90E2; }"
        )
        self.txt_modul_ara.textChanged.connect(self._filter_tiles)
        bottom_bar.addWidget(self.txt_modul_ara)

        sage_vbox.addLayout(bottom_bar)
        root_vbox.addWidget(sage_area, 1)

        # --------------------------------------------------------------
        # Test Uyumluluğu İçin Arka Plan Bileşenleri (Gizli)
        # --------------------------------------------------------------
        self.kpi_nakit = ZirveKpiCard("NAKİT", "₺ 0,00", "", "NAK", "#0277BD", parent=self)
        self.kpi_satis = ZirveKpiCard("CİRO", "₺ 0,00", "", "SAT", "#2E7D32", parent=self)
        self.kpi_alacak = ZirveKpiCard("ALACAK", "₺ 0,00", "", "ALC", "#1565C0", parent=self)
        self.kpi_borc = ZirveKpiCard("BORÇ", "₺ 0,00", "", "BRÇ", "#C62828", parent=self)
        self.lbl_active_mode_badge = QtWidgets.QLabel("")
        self.lbl_defter_rehber = QtWidgets.QLabel("")

        for kpi in (self.kpi_nakit, self.kpi_satis, self.kpi_alacak, self.kpi_borc, self.lbl_active_mode_badge, self.lbl_defter_rehber):
            kpi.setVisible(False)
            root_vbox.addWidget(kpi)

        # İlk açılış sekme stillerini uygula
        self._apply_category_tab_styles("ticari")

        scroll.setWidget(page)
        self.klasik_dashboard_page = scroll
        self.logo_dashboard_page = self._build_logo_desktop_page()
        self.mikro_dashboard_page = self._build_mikro_desktop_page()

        self.dashboard_stack = QtWidgets.QStackedWidget()
        self.dashboard_stack.setObjectName("DashboardProfileStack")
        self.dashboard_stack.addWidget(self.klasik_dashboard_page)
        self.dashboard_stack.addWidget(self.logo_dashboard_page)
        self.dashboard_stack.addWidget(self.mikro_dashboard_page)
        return self.dashboard_stack

    def _build_logo_desktop_page(self) -> QtWidgets.QWidget:
        """Logo Tiger 3 tarzı Gümüş/Lacivert/Turuncu Çalışma Masaüstü (tüm 21 modül)."""
        scroll = QtWidgets.QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QtWidgets.QFrame.NoFrame)
        scroll.setStyleSheet("QScrollArea { background-color: #EAEFF5; border: none; }")

        canvas = QtWidgets.QWidget()
        canvas.setObjectName("LogoDesktopCanvas")
        canvas.setStyleSheet("QWidget#LogoDesktopCanvas { background-color: #EAEFF5; }")
        vl = QtWidgets.QVBoxLayout(canvas)
        vl.setContentsMargins(18, 14, 18, 14)
        vl.setSpacing(12)

        # Üst Logo Tiger 3 Masaüstü Banner
        hdr = QtWidgets.QFrame()
        hdr.setStyleSheet(
            "QFrame { background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #142B47, stop:1 #1B365D);"
            " border-radius: 6px; border-bottom: 3px solid #E65100; }"
        )
        hl = QtWidgets.QHBoxLayout(hdr)
        hl.setContentsMargins(16, 12, 16, 12)
        left_col = QtWidgets.QVBoxLayout()
        lbl_h = QtWidgets.QLabel("LOGO TIGER 3 — ÇALIŞMA MASAÜSTÜ")
        lbl_h.setStyleSheet("color: #FFFFFF; font-size: 15px; font-weight: bold; border: none;")
        self.lbl_logo_firma = QtWidgets.QLabel("Aktif Firma & Çalışma Dönemi")
        self.lbl_logo_firma.setStyleSheet("color: #CBD5E1; font-size: 11px; border: none;")
        left_col.addWidget(lbl_h)
        left_col.addWidget(self.lbl_logo_firma)
        hl.addLayout(left_col, 1)

        lbl_keys = QtWidgets.QLabel("Ins: Yeni Kart/Fiş  |  F2: Kaydet  |  F9: Bağlı İşlemler  |  F10: Liste/Rehber")
        lbl_keys.setStyleSheet(
            "color: #FFF3E0; background: rgba(230,81,0,0.25); border: 1px solid #E65100;"
            " border-radius: 4px; padding: 5px 10px; font-weight: bold; font-size: 10.5px;"
        )
        hl.addWidget(lbl_keys)
        vl.addWidget(hdr)

        # Sık Kullanılanlar (Masaüstü Kısayolları)
        fav_grp = QtWidgets.QGroupBox("Masaüstü Kısayolları (Sık Kullanılan Modüller)")
        fav_grp.setStyleSheet(
            "QGroupBox { background: #FFFFFF; border: 1px solid #B8C9DE; border-radius: 5px; font-weight: bold; color: #1B365D; padding-top: 16px; }"
        )
        fav_lay = QtWidgets.QHBoxLayout(fav_grp)
        fav_lay.setSpacing(8)
        for mod_key, label, icon_name in [
            ("cari", "Cari Hesaplar", "cari"),
            ("stok", "Malzemeler", "stok"),
            ("fatura", "Faturalar", "fatura"),
            ("genel_muhasebe", "Muhasebe Fişleri", "genel_muhasebe"),
            ("mizan_mali", "Mizan & Mali Tablolar", "mizan_mali"),
            ("kasa", "Kasalar", "kasa"),
            ("banka", "Bankalar", "banka"),
            ("hizli_satis", "Hızlı Satış (POS)", "kasa"),
            ("beyannameler", "Beyannameler", "beyannameler"),
            ("mali_takvim", "Mali Takvim", "beyannameler"),
        ]:
            btn = QtWidgets.QPushButton(label)
            btn.setIcon(make_zirve_icon(icon_name, 26))
            btn.setIconSize(QtCore.QSize(24, 24))
            btn.setCursor(QtCore.Qt.PointingHandCursor)
            btn.setStyleSheet(
                "QPushButton { background: #F8FAFC; color: #1B365D; border: 1px solid #C5D4E6; border-radius: 4px; padding: 8px 10px; font-weight: bold; font-size: 11px; }"
                "QPushButton:hover { background: #FFF3E0; border-color: #E65100; color: #BF360C; }"
            )
            btn.clicked.connect(lambda _c=False, k=mod_key: self.open_module(k))
            fav_lay.addWidget(btn)
        vl.addWidget(fav_grp)

        # Tüm Modül Grupları (2 Sütunlu Grid)
        grid = QtWidgets.QGridLayout()
        grid.setSpacing(10)
        gruplar = list(get_logo_tree_structure().items())
        for idx, (grup_adi, maddeler) in enumerate(gruplar):
            box = QtWidgets.QGroupBox(grup_adi)
            box.setStyleSheet(
                "QGroupBox { background: #FFFFFF; border: 1px solid #B8C9DE; border-radius: 5px; font-weight: bold; color: #1B365D; padding-top: 16px; }"
            )
            bl = QtWidgets.QVBoxLayout(box)
            bl.setSpacing(5)
            for mod_key, mod_ad in maddeler:
                b = QtWidgets.QPushButton(f"  {mod_ad}")
                b.setIcon(make_zirve_icon(mod_key, 22))
                b.setIconSize(QtCore.QSize(20, 20))
                b.setCursor(QtCore.Qt.PointingHandCursor)
                b.setStyleSheet(
                    "QPushButton { text-align: left; background: #F4F7FB; color: #1E293B; border: 1px solid #D5E0ED; border-radius: 3px; padding: 6px 10px; font-size: 11px; font-weight: 600; }"
                    "QPushButton:hover { background: #E8F0FE; border-color: #1B365D; color: #1B365D; }"
                )
                b.clicked.connect(lambda _c=False, k=mod_key: self.open_module(k))
                bl.addWidget(b)
            bl.addStretch(1)
            grid.addWidget(box, idx // 2, idx % 2)
        vl.addLayout(grid, 1)

        scroll.setWidget(canvas)
        return scroll

    def _build_mikro_desktop_page(self) -> QtWidgets.QWidget:
        """Mikro Jump / Fly tarzı 6 haneli menü kodlu Modül Matrisi (tüm 21 modül)."""
        scroll = QtWidgets.QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QtWidgets.QFrame.NoFrame)
        scroll.setStyleSheet("QScrollArea { background-color: #ECEFF1; border: none; }")

        canvas = QtWidgets.QWidget()
        canvas.setObjectName("MikroDesktopCanvas")
        canvas.setStyleSheet("QWidget#MikroDesktopCanvas { background-color: #ECEFF1; }")
        vl = QtWidgets.QVBoxLayout(canvas)
        vl.setContentsMargins(18, 14, 18, 14)
        vl.setSpacing(12)

        hdr = QtWidgets.QFrame()
        hdr.setStyleSheet(
            "QFrame { background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #1C262B, stop:1 #263238);"
            " border-radius: 6px; border-bottom: 3px solid #00838F; }"
        )
        hl = QtWidgets.QHBoxLayout(hdr)
        hl.setContentsMargins(16, 12, 16, 12)
        left_col = QtWidgets.QVBoxLayout()
        lbl_h = QtWidgets.QLabel("MİKRO JUMP / FLY — MENÜ KODLU ÇALIŞMA ALANI")
        lbl_h.setStyleSheet("color: #FFFFFF; font-size: 15px; font-weight: bold; border: none;")
        self.lbl_mikro_firma = QtWidgets.QLabel("Aktif Firma & Çalışma Dönemi")
        self.lbl_mikro_firma.setStyleSheet("color: #B0BEC5; font-size: 11px; border: none;")
        left_col.addWidget(lbl_h)
        left_col.addWidget(self.lbl_mikro_firma)
        hl.addLayout(left_col, 1)

        lbl_keys = QtWidgets.QLabel("Üstteki Mikro Menü Kodu kutusuna 6 haneli kod yazıp Enter'a basın (Örn: 011100, 061100, 081000)")
        lbl_keys.setStyleSheet(
            "color: #E0F7FA; background: rgba(0,131,143,0.3); border: 1px solid #00838F;"
            " border-radius: 4px; padding: 5px 10px; font-weight: bold; font-size: 10.5px;"
        )
        hl.addWidget(lbl_keys)
        vl.addWidget(hdr)

        grid = QtWidgets.QGridLayout()
        grid.setSpacing(10)
        gruplar = list(get_mikro_grouped_menu().items())
        for idx, (grup_adi, maddeler) in enumerate(gruplar):
            box = QtWidgets.QGroupBox(grup_adi)
            box.setStyleSheet(
                "QGroupBox { background: #FFFFFF; border: 1px solid #B0BEC5; border-radius: 5px; font-weight: bold; color: #006064; padding-top: 16px; }"
            )
            bl = QtWidgets.QVBoxLayout(box)
            bl.setSpacing(5)
            for kod, mod_key, mod_ad in maddeler:
                kisa_ad = mod_ad.split("•", 1)[-1].strip()
                row_btn = QtWidgets.QPushButton(f"[{kod}]   {kisa_ad}")
                row_btn.setIcon(make_zirve_icon(mod_key, 20))
                row_btn.setIconSize(QtCore.QSize(18, 18))
                row_btn.setCursor(QtCore.Qt.PointingHandCursor)
                row_btn.setStyleSheet(
                    "QPushButton { text-align: left; background: #F7FAFA; color: #263238; border: 1px solid #CFD8DC; border-radius: 3px; padding: 6px 10px; font-size: 11px; font-weight: 600; }"
                    "QPushButton:hover { background: #E0F7FA; border-color: #00838F; color: #004D40; }"
                )
                row_btn.clicked.connect(lambda _c=False, k=mod_key: self.open_module(k))
                bl.addWidget(row_btn)
            bl.addStretch(1)
            grid.addWidget(box, idx // 2, idx % 2)
        vl.addLayout(grid, 1)

        scroll.setWidget(canvas)
        return scroll

    def update_kpi_cards(self) -> None:
        """Dashboard KPI kartlarındaki finansal verileri anlık günceller."""
        summary = self.repo.get_dashboard_summary(self.firma_id)

        def fmt(n: float) -> str:
            return f"₺ {n:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")

        nakit = summary.get("nakit_toplam", 0.0)
        kasa = summary.get("kasa_toplam", 0.0)
        banka = summary.get("banka_toplam", 0.0)
        self.kpi_nakit.set_data(
            fmt(nakit),
            f"Kasa: {fmt(kasa)}  |  Banka: {fmt(banka)}"
        )

        ciro = summary.get("satis_ciro", 0.0)
        adet = summary.get("satis_adet", 0)
        self.kpi_satis.set_data(
            fmt(ciro),
            f"{adet} Adet Satış Faturası / Gelir"
        )

        alacak = summary.get("musteri_alacak", 0.0)
        borc = summary.get("satici_borc", 0.0)
        cari_sayisi = summary.get("cari_sayisi", 0)
        self.kpi_alacak.set_data(
            fmt(alacak),
            f"120 Hesaplar • Toplam {cari_sayisi} Cari"
        )
        self.kpi_borc.set_data(
            fmt(borc),
            "320 Hesaplar • Satıcı Bakiyeleri"
        )

    def _create_zirve_card(self, mod: dict[str, Any]) -> ZirveModuleCard:
        card = ZirveModuleCard(mod, parent=self)
        key = mod["key"]
        if key == "sinav_firmasi":
            card.clicked.connect(self.open_exam_firma_dialog)
        else:
            card.clicked.connect(lambda _c=False, k=key: self.open_module(k))
        return card

    def _create_zirve_tile_button(self, mod: dict[str, Any]) -> Any:
        return self._create_zirve_card(mod)

    def _apply_category_tab_styles(self, cat: str) -> None:
        active_tab_style = (
            "QPushButton#ZirveCatTab {"
            "  background-color: #C2CEC8;"
            "  color: #2D3748;"
            "  border: none;"
            "  border-top-left-radius: 2px;"
            "  border-top-right-radius: 2px;"
            "  padding: 6px 16px;"
            "  font-weight: bold;"
            "  font-size: 11.5px;"
            "}"
        )
        inactive_tab_style = (
            "QPushButton#ZirveCatTab {"
            "  background-color: #F3F5F4;"
            "  color: #4A5568;"
            "  border: none;"
            "  border-top-left-radius: 2px;"
            "  border-top-right-radius: 2px;"
            "  padding: 6px 16px;"
            "  font-weight: bold;"
            "  font-size: 11.5px;"
            "}"
            "QPushButton#ZirveCatTab:hover { background-color: #E5ECE9; color: #1E293B; }"
        )
        is_uretim = cat in ("all", "uretim")
        self.btn_flt_ticari.setStyleSheet(active_tab_style if cat == "ticari" else inactive_tab_style)
        self.btn_flt_muhasebe.setStyleSheet(active_tab_style if cat == "muhasebe" else inactive_tab_style)
        self.btn_flt_all.setStyleSheet(active_tab_style if is_uretim else inactive_tab_style)

    def _set_category_filter(self, cat: str) -> None:
        self._selected_category = cat
        self._apply_category_tab_styles(cat)
        self.btn_flt_ticari.setChecked(cat == "ticari")
        self.btn_flt_muhasebe.setChecked(cat == "muhasebe")
        self.btn_flt_all.setChecked(cat in ("all", "uretim"))
        self._filter_tiles()

    def _filter_tiles(self) -> None:
        q = self.txt_modul_ara.text().strip().lower()
        cat = getattr(self, "_selected_category", "ticari")

        if q:
            # Arama yaparken eşleşen modülleri göster
            any_tic = False
            for card, mod in getattr(self, "_all_ticari_cards", []):
                eslesme = (
                    q in mod["title"].lower()
                    or q in mod.get("subtitle", "").lower()
                    or q in mod.get("badge", "").lower()
                )
                card.setVisible(eslesme)
                any_tic = any_tic or eslesme
            for card, mod in self.ticari_buttons:
                if not any(c is card for c, _ in getattr(self, "_all_ticari_cards", [])):
                    card.setVisible(False)

            any_muh = False
            for card, mod in self.muhasebe_buttons:
                eslesme = (
                    q in mod["title"].lower()
                    or q in mod.get("subtitle", "").lower()
                    or q in mod.get("badge", "").lower()
                    or q in mod.get("tag", "").lower()
                    or q in mod.get("shortcut", "").lower()
                )
                card.setVisible(eslesme)
                any_muh = any_muh or eslesme

            if hasattr(self, "panel_uretim"):
                self.panel_uretim.setVisible(False)
            self.panel_ticari.setVisible(any_tic)
            self.panel_muhasebe.setVisible(any_muh)
            return

        if cat == "uretim":
            self.panel_ticari.setVisible(False)
            self.panel_muhasebe.setVisible(False)
            if hasattr(self, "panel_uretim"):
                self.panel_uretim.setVisible(True)
                for card, _mod in self.uretim_buttons:
                    card.setVisible(True)
            return

        if hasattr(self, "panel_uretim"):
            self.panel_uretim.setVisible(False)
        self.panel_ticari.setVisible(cat in ("all", "ticari"))
        self.panel_muhasebe.setVisible(cat in ("all", "muhasebe"))

        for card, _mod in getattr(self, "_all_ticari_cards", []):
            card.setVisible(cat in ("all", "ticari"))

        for card, _mod in self.muhasebe_buttons:
            card.setVisible(cat in ("all", "muhasebe"))

    # ------------------------------------------------------------------
    # DURUM ÇUBUĞU VE KISAYOLLAR
    # ------------------------------------------------------------------
    def _build_status_bar(self) -> None:
        sb = self.statusBar()
        self.lbl_status_left = QtWidgets.QLabel("")
        self.lbl_status_left.setStyleSheet("color: #FFFFFF; padding-left: 6px; font-size: 10.5px;")
        self.lbl_status_right = QtWidgets.QLabel(
            f"DB: {self.repo.db_path.name}  |  Kullanıcı: {self.kullanici_adi}  |  v{APP_VERSION}"
        )
        self.lbl_status_right.setStyleSheet("color: #CFD8DC; padding-right: 6px; font-size: 10.5px;")
        sb.addWidget(self.lbl_status_left, 1)
        sb.addPermanentWidget(self.lbl_status_right)

    def _register_global_shortcuts(self) -> None:
        QtWidgets.QShortcut(QtGui.QKeySequence("F9"), self, activated=self.switch_firma_dialog)
        QtWidgets.QShortcut(
            QtGui.QKeySequence("Alt+Home"),
            self,
            activated=lambda: self.workspace_tabs.setCurrentIndex(0),
        )
        QtWidgets.QShortcut(
            QtGui.QKeySequence("Shift+F1"),
            self,
            activated=self.open_shortcuts_dialog,
        )
        QtWidgets.QShortcut(
            QtGui.QKeySequence("F3"),
            self,
            activated=self._focus_search_input,
        )
        QtWidgets.QShortcut(
            QtGui.QKeySequence("Ctrl+K"),
            self,
            activated=self.open_kdv_calculator,
        )
        QtWidgets.QShortcut(
            QtGui.QKeySequence("Ctrl+S"),
            self,
            activated=self.open_exam_firma_dialog,
        )
        QtWidgets.QShortcut(
            QtGui.QKeySequence("Ctrl+M"),
            self,
            activated=lambda: self.open_module("mizan_mali"),
        )
        QtWidgets.QShortcut(
            QtGui.QKeySequence("Ctrl+P"),
            self,
            activated=lambda: self.open_module("personel_bordro"),
        )
        QtWidgets.QShortcut(
            QtGui.QKeySequence("Ctrl+D"),
            self,
            activated=lambda: self.open_module("demirbas"),
        )
        QtWidgets.QShortcut(
            QtGui.QKeySequence("Ctrl+E"),
            self,
            activated=lambda: self.open_module("beyannameler"),
        )
        QtWidgets.QShortcut(
            QtGui.QKeySequence("Ctrl+I"),
            self,
            activated=lambda: self.open_module("firma_bilgileri"),
        )

        alt_shortcuts = [
            ("Alt+1", "cari"),
            ("Alt+2", "stok"),
            ("Alt+3", "fatura"),
            ("Alt+4", "irsaliye"),
            ("Alt+5", "kasa"),
            ("Alt+6", "banka"),
            ("Alt+7", "cek_senet"),
            ("Alt+8", "gelir_gider"),
            ("Alt+9", "isletme_defteri"),
            ("Alt+0", "genel_muhasebe"),
        ]
        for key_seq, mod_k in alt_shortcuts:
            QtWidgets.QShortcut(
                QtGui.QKeySequence(key_seq),
                self,
                activated=lambda _c=False, k=mod_k: self.open_module(k),
            )

        QtWidgets.QShortcut(
            QtGui.QKeySequence("Alt+S"),
            self,
            activated=lambda: self.open_sinav_merkezi(0),
        )

    def _focus_search_input(self) -> None:
        self.workspace_tabs.setCurrentIndex(0)
        self.txt_modul_ara.setFocus()
        self.txt_modul_ara.selectAll()

    # ------------------------------------------------------------------
    # MODÜL AÇMA VE SEKME YÖNETİMİ
    # ------------------------------------------------------------------
    def open_module_tab_direct(self, module_key: str, sekme_index: int = 0) -> QtWidgets.QWidget:
        """Modülü açar ve belirtilen iç sekmesine doğrudan konumlanır."""
        return self.open_module(module_key, baslangic_sekme=sekme_index)

    def open_module(self, module_key: str, baslangic_sekme: int = 0) -> QtWidgets.QWidget:
        """Modülü yeni sekmede açar veya zaten açıksa odaklanır."""
        if module_key == "sinav_firmasi":
            return self.dashboard_page

        if module_key in ("edonusum_sim", "edonusum", "earsiv_int"):
            portal_idx = 5 if module_key == "earsiv_int" else 0
            self.open_edonusum_simulator(portal_idx)
            return self.dashboard_page

        if module_key == "drive":
            self.backup_database()
            return self.dashboard_page

        if module_key == "devir":
            self.switch_firma_dialog()
            return self.dashboard_page

        if module_key == "ayarlar":
            self._open_gib_ayarlar_direct()
            return self.dashboard_page

        if module_key == "mevzuat":
            self.open_guncelleme_dialog()
            return self.dashboard_page

        alias_map = {
            "siparis": "irsaliye",
            "gelir": "gelir_gider",
            "earsiv": "gib_ebelge",
            "efatura": "gib_ebelge",
            "emustahsil": "mustahsil",
            "eirsaliye": "irsaliye",
            "entegrasyon": "gib_ebelge",
            "finansal": "banka",
            "rapor": "mizan_mali",
            "editor": "beyannameler",
            "servis": "stok",
        }
        module_key = alias_map.get(module_key, module_key)

        # Kullanıcı Yetki Kontrolü (Resmi Zirve / Pardus Yetki Kısıtlaması)
        if not self.repo.can_kullanici_access_module(
            self.kullanici_adi, module_key, islem_turu="GENEL", firma_id=self.firma_id
        ):
            QtWidgets.QMessageBox.warning(
                self,
                "Yetki Yetersiz",
                f"'{self.kullanici_adi}' kullanıcısının bu modüle giriş yetkisi bulunmamaktadır!\n\n"
                f"Modül: {module_key.upper()}\n"
                "Lütfen sistem yöneticiniz (SERVER) ile iletişime geçiniz.",
            )
        if module_key in ("hizli_satis", "pos", "turkuazpos"):
            from zirvepardus.ui.pos_entegrasyon_dialog import PosEntegrasyonDialog
            dlg = PosEntegrasyonDialog(self.repo, self.firma_id, parent=self, profil_kodu=self.arayuz_profili)
            dlg.exec_()
            return self.dashboard_page

        if module_key in ("doviz", "doviz_kurlari", "kur"):
            from zirvepardus.ui.ek_moduller_dialog import DovizKurlariDialog
            dlg = DovizKurlariDialog(self.repo, parent=self, profil_kodu=self.arayuz_profili)
            dlg.exec_()
            return self.dashboard_page

        if module_key in ("babs", "form_babs", "ba_bs"):
            from zirvepardus.ui.ek_moduller_dialog import BaBsDialog
            dlg = BaBsDialog(self.repo, self.firma_id, parent=self, profil_kodu=self.arayuz_profili)
            dlg.exec_()
            return self.dashboard_page

        if module_key == "mizan_mali":
            gm_widget = self._open_tabs.get("genel_muhasebe")
            if isinstance(gm_widget, GenelMuhasebeWidget):
                gm_widget.refresh_all()
                gm_widget.tabs.setCurrentIndex(3)
                self.workspace_tabs.setCurrentWidget(gm_widget)
                return gm_widget
            module_key = "genel_muhasebe"
            baslangic_sekme = 3

        # Alt sekme veya özel yönlendirmeler (Mikro & Logo çoklu bağlantıları)
        if module_key == "cari_ekstre":
            module_key = "cari"
            baslangic_sekme = 1
        elif module_key == "cari_rapor":
            module_key = "cari"
            baslangic_sekme = 2
        elif module_key == "cari_saticilar":
            self.open_saticilar_dialog()
            return self.dashboard_page
        elif module_key == "stok_hareket":
            module_key = "stok"
            baslangic_sekme = 1
        elif module_key == "stok_maliyet":
            module_key = "stok"
            baslangic_sekme = 2
        elif module_key == "stok_transfer":
            module_key = "stok"
            baslangic_sekme = 3
        elif module_key == "stok_sayim":
            module_key = "stok"
            baslangic_sekme = 4
        elif module_key == "stok_depolar":
            self.open_depolar_dialog()
            return self.dashboard_page
        elif module_key == "personel_tahakkuk":
            module_key = "personel_bordro"
            baslangic_sekme = 1
        elif module_key == "personel_pusula":
            module_key = "personel_bordro"
            baslangic_sekme = 2
        elif module_key == "personel_tazminat":
            module_key = "personel_bordro"
            baslangic_sekme = 3
        elif module_key == "personel_puantaj":
            module_key = "personel_bordro"
            baslangic_sekme = 4

        existing = self._open_tabs.get(module_key)
        if existing is not None:
            idx = self.workspace_tabs.indexOf(existing)
            if idx >= 0:
                if baslangic_sekme > 0 and hasattr(existing, "tabs") and isinstance(existing.tabs, QtWidgets.QTabWidget):
                    existing.tabs.setCurrentIndex(baslangic_sekme)
                elif isinstance(existing, GenelMuhasebeWidget) and baslangic_sekme == 0:
                    existing.tabs.setCurrentIndex(0)
                self._refresh_widget(existing)
                self.workspace_tabs.setCurrentIndex(idx)
                return existing

        close_cb = lambda k=module_key: self.close_module_tab(k)
        widget = self._instantiate_module(module_key, close_cb, baslangic_sekme)
        self._connect_module_signals(widget)
        if hasattr(widget, "apply_erp_profile"):
            widget.apply_erp_profile(self.arayuz_profili)
        if self.arayuz_profili == "KLASIK" and not getattr(widget, "_is_zirve_classic", False):
            from zirvepardus.ui.zirve_classic_theme import apply_zirve_classic_to_widget

            if not widget.styleSheet():
                apply_zirve_classic_to_widget(widget)

        mod_meta = next((m for m in self.MODULES if m["key"] == module_key), None)
        raw_title = mod_meta["title"] if mod_meta else module_key
        tab_title = (
            raw_title
            if self.arayuz_profili == "KLASIK"
            else get_module_display_title(module_key, self.arayuz_profili, raw_title)
        )
        tab_icon = (
            make_badge_icon(mod_meta["badge"], mod_meta["color"], "#FFFFFF", 24)
            if mod_meta
            else QtGui.QIcon()
        )

        self._open_tabs[module_key] = widget
        new_idx = self.workspace_tabs.addTab(widget, tab_icon, tab_title)
        self.workspace_tabs.tabBar().setVisible(True)
        self.workspace_tabs.setCurrentIndex(new_idx)
        return widget

    def _instantiate_module(
        self,
        module_key: str,
        close_cb: Callable[[], None],
        baslangic_sekme: int = 0,
    ) -> QtWidgets.QWidget:
        fid = self.firma_id
        if module_key == "firma_bilgileri":
            return FirmaBilgileriWidget(self.repo, fid, close_cb, self, baslangic_sekme=baslangic_sekme)
        if module_key == "cari":
            return CariModuleWidget(self.repo, fid, close_cb, self)
        if module_key == "stok":
            return StokModuleWidget(self.repo, fid, close_cb, self)
        if module_key == "fatura":
            return FaturaModuleWidget(self.repo, fid, close_cb, self)
        if module_key == "irsaliye":
            return IrsaliyeSiparisWidget(self.repo, fid, close_cb, self)
        if module_key == "kasa":
            return KasaModuleWidget(self.repo, fid, close_cb, self)
        if module_key == "banka":
            return BankaModuleWidget(self.repo, fid, close_cb, self)
        if module_key == "cek_senet":
            return CekSenetModuleWidget(self.repo, fid, close_cb, self)
        if module_key == "gelir_gider":
            return GelirGiderWidget(self.repo, fid, close_cb, self)
        if module_key in ("genel_muhasebe", "muhasebe"):
            return GenelMuhasebeWidget(self.repo, fid, close_cb, baslangic_sekme=baslangic_sekme, parent=self)
        if module_key in ("isletme_defteri", "isletme"):
            return IsletmeDefteriWidget(self.repo, fid, close_cb, self)
        if module_key in ("personel_bordro", "bordro", "personel"):
            return PersonelBordroWidget(self.repo, fid, close_cb, self)
        if module_key == "demirbas":
            return DemirbasModuleWidget(self.repo, fid, close_cb, self)
        if module_key in ("kira_entegrasyonu", "kira"):
            return ZirveKiraEntegrasyonuWidget(self.repo, fid, close_cb, self)
        if module_key in ("smm", "serbest_meslek", "serbest_meslek_makbuzu"):
            return ZirveSerbestMeslekMakbuzuWidget(self.repo, fid, close_cb, self)
        if module_key in ("gider_pusulasi", "gider_pusula"):
            return GiderPusulasiModuleWidget(self.repo, fid, close_cb, self)
        if module_key in ("mustahsil", "mustahsil_makbuzu"):
            return MustahsilMakbuzuModuleWidget(self.repo, fid, close_cb, self)
        if module_key in ("gib_ebelge", "ebelge", "express_aktarim"):
            return ZirveGibEBelgeWidget(self.repo, fid, close_cb, self)
        if module_key in ("e_defter", "edefter"):
            from zirvepardus.ui.e_defter import ZirveEDefterWidget

            return ZirveEDefterWidget(self.repo, fid, close_cb, self)
        if module_key in ("beyannameler", "beyanname"):
            return BeyannamelerModuleWidget(self.repo, fid, close_cb, self)
        if module_key in ("mali_takvim", "takvim", "ajanda"):
            from zirvepardus.ui.erp_forms.mali_takvim_module import ErpMaliTakvimWidget

            return ErpMaliTakvimWidget(self.repo, fid, close_cb, profil="ZIRVE", parent=self)
        if module_key in ("veri_aktarim", "excel_aktarim"):
            from zirvepardus.ui.erp_forms.donem_ve_aktarim_module import ErpVeriAktarimWidget

            return ErpVeriAktarimWidget(self.repo, fid, close_cb, profil="ZIRVE", parent=self)
        if module_key in ("donem_sonu", "kapanis", "yansitma"):
            from zirvepardus.ui.erp_forms.donem_ve_aktarim_module import ErpDonemSonuWidget

            return ErpDonemSonuWidget(self.repo, fid, close_cb, profil="ZIRVE", parent=self)
        if module_key in ("finans_analiz", "yaslandirma", "mutabakat", "kur_degerleme"):
            from zirvepardus.ui.erp_forms.finans_analiz_module import ErpFinansAnalizWidget

            return ErpFinansAnalizWidget(self.repo, fid, close_cb, profil="ZIRVE", parent=self)
        if module_key in ("uretim_proje", "uretim", "bom", "proje"):
            from zirvepardus.ui.erp_forms.uretim_proje_module import ErpUretimProjeWidget

            return ErpUretimProjeWidget(self.repo, fid, close_cb, profil="ZIRVE", parent=self)
        if module_key in ("genel_raporlar", "raporlar"):
            return GenelRaporlarWidget(self.repo, fid, close_cb, self)
        if module_key in ("ayarlar", "ticari_ayarlar"):
            return TicariAyarlarWidget(self.repo, fid, close_cb, self)
        raise ValueError(f"Bilinmeyen modül anahtarı: {module_key}")

    def _connect_module_signals(self, widget: QtWidgets.QWidget) -> None:
        if hasattr(widget, "veri_degisti"):
            widget.veri_degisti.connect(self._on_any_module_data_changed)
        if hasattr(widget, "firma_guncellendi"):
            widget.firma_guncellendi.connect(self.refresh_firma_context)

    def _on_any_module_data_changed(self) -> None:
        sender = self.sender()
        for w in list(self._open_tabs.values()):
            if w is not sender:
                self._refresh_widget(w)

    @staticmethod
    def _refresh_widget(w: QtWidgets.QWidget) -> None:
        if isinstance(w, IsletmeDefteriWidget):
            w.gider_page.load_from_db()
            w.gelir_page.load_from_db()
            w.refresh_ozet()
            w.refresh_kdv_kontrol()
        elif isinstance(w, CariModuleWidget):
            w.refresh_cariler()
            w.refresh_ekstre()
        elif isinstance(w, StokModuleWidget):
            w.refresh_stoklar()
            w.refresh_ekstre()
        elif isinstance(w, BeyannamelerModuleWidget):
            w.refresh_html()
        elif isinstance(w, FirmaBilgileriWidget):
            w.load_data()
        elif isinstance(w, ZirveSerbestMeslekMakbuzuWidget):
            w.load_all_data()
        elif isinstance(w, GiderPusulasiModuleWidget):
            w.refresh_cariler()
            w.refresh_table()
        elif isinstance(w, MustahsilMakbuzuModuleWidget):
            w.refresh_cariler()
            w.refresh_stoklar()
            w.refresh_table()
        elif hasattr(w, "refresh_all"):
            w.refresh_all()

    def close_module_tab(self, module_key: str) -> None:
        widget = self._open_tabs.pop(module_key, None)
        if widget is not None:
            idx = self.workspace_tabs.indexOf(widget)
            if idx >= 1:
                self.workspace_tabs.removeTab(idx)
            widget.deleteLater()
        if self.workspace_tabs.count() <= 1:
            self.workspace_tabs.tabBar().setVisible(False)
        self.workspace_tabs.setCurrentIndex(0)

    def _on_tab_close_requested(self, tab_index: int) -> None:
        if tab_index <= 0:
            return
        widget = self.workspace_tabs.widget(tab_index)
        key_to_remove = next((k for k, v in self._open_tabs.items() if v is widget), None)
        if key_to_remove:
            self._open_tabs.pop(key_to_remove, None)
        self.workspace_tabs.removeTab(tab_index)
        if widget:
            widget.deleteLater()
        if self.workspace_tabs.count() <= 1:
            self.workspace_tabs.tabBar().setVisible(False)

    def _on_workspace_tab_changed(self, tab_index: int) -> None:
        if tab_index == 0:
            if self.workspace_tabs.count() <= 1:
                self.workspace_tabs.tabBar().setVisible(False)
            self.update_kpi_cards()
            return
        self.workspace_tabs.tabBar().setVisible(True)
        w = self.workspace_tabs.widget(tab_index)
        if w is not None:
            self._refresh_widget(w)

    def close_all_module_tabs(self) -> None:
        for key in list(self._open_tabs.keys()):
            self.close_module_tab(key)

    # ------------------------------------------------------------------
    # FİRMA BAĞLAMI VE REHBER BİLGİLERİ
    # ------------------------------------------------------------------
    def refresh_firma_context(self) -> None:
        firma = self.repo.get_firma(self.firma_id)
        if not firma:
            firmalar = self.repo.list_firmalar()
            if not firmalar:
                ensure_seed_data(self.repo)
                firmalar = self.repo.list_firmalar()
            self.firma_id = int(firmalar[0]["id"])
            firma = self.repo.get_firma(self.firma_id) or firmalar[0]

        defter_str = DEFTER_ETIKET.get(firma["defter_turu"], firma["defter_turu"])
        vkn = firma.get("vergi_no") or firma.get("tc_kimlik_no") or "-"
        self.lbl_firma_badge.setText(
            f"Firma: [{firma['kisa_kod']}] {firma['unvan']}   •   Dönem: {firma['donem_yili']}   •   {defter_str}   •   VKN: {vkn}"
        )
        if hasattr(self, "lbl_v10_firma_header"):
            self.lbl_v10_firma_header.setText(
                f"{firma['kisa_kod']} - Yıl: {firma['donem_yili']} - Kullanıcı: {self.kullanici_adi}"
            )
        ozet_metin = f"[{firma['kisa_kod']}] {firma['unvan']}  •  Dönem: {firma['donem_yili']}  •  {defter_str}  •  Kullanıcı: {self.kullanici_adi}"
        if hasattr(self, "lbl_logo_firma"):
            self.lbl_logo_firma.setText(ozet_metin)
        if hasattr(self, "lbl_mikro_firma"):
            self.lbl_mikro_firma.setText(ozet_metin)
        self.lbl_status_left.setText(
            f"Aktif: {firma['kisa_kod']} ({firma['donem_yili']})  |  "
            "F1: Rehber  •  F2: Kaydet  •  F3: Yeni  •  F4: Muavin  •  Ctrl+K: KDV Ayır  •  Ctrl+B: Bakiye Kapat  •  F9: Firma Değiştir"
        )
        self.lbl_active_mode_badge.setText(f"Aktif Defter: {defter_str}")

        if firma["defter_turu"] == "ISLETME":
            self.lbl_defter_rehber.setText(
                "<b>İşletme Defteri (2. Sınıf Tacir / DBS):</b> "
                "İşlemler doğrudan defter sayfalarına hücre hücre yazılır. "
                "Kesilen alış/satış faturaları otomatik olarak Gider/Gelir sayfalarına entegre edilir. "
                "Dönem kârı/zararı için <b>3. İşletme Hesabı Özeti (VUK 194)</b> sekmesini kullanın."
            )
        else:
            self.lbl_defter_rehber.setText(
                "<b>Genel Muhasebe (1. Sınıf Tacir / Bilanço Esası):</b> "
                "Fatura, Kasa, Banka, Çek ve Bordro işlemleri otomatik olarak <b>Mahsup/Tahsil/Tediye Fişi</b> üretir. "
                "Fiş girişinde yalnızca <b>sarı renkli alt hesaplara (Detay: Evet)</b> kayıt yapılır."
            )

        self.update_kpi_cards()

    # ------------------------------------------------------------------
    # FİRMA DEĞİŞTİRME, SINAV MODU VE YEDEKLEME ARAÇLARI
    # ------------------------------------------------------------------
    def switch_firma_dialog(self) -> None:
        dlg = FirmaSecimDialog(
            self.repo,
            aktif_firma_id=self.firma_id,
            parent=self,
            varsayilan_profil=self.arayuz_profili,
        )
        if dlg.exec_() == QtWidgets.QDialog.Accepted and dlg.secilen_firma_id:
            self.kullanici_adi = dlg.txt_kullanici.text().strip() or "ZIRVE"
            if int(dlg.secilen_firma_id) != self.firma_id:
                self.close_all_module_tabs()
                self.firma_id = int(dlg.secilen_firma_id)
            hedef_profil = getattr(dlg, "secilen_profil", "KLASIK")
            if hedef_profil in ("LOGO_TIGER", "MIKRO") and QtWidgets.QApplication.platformName() != "offscreen":
                self.refresh_firma_context()
                self.launch_standalone_erp(hedef_profil)
                return
            if hasattr(dlg, "secilen_profil") and dlg.secilen_profil != self.arayuz_profili:
                self.set_arayuz_profili(dlg.secilen_profil)
            self.refresh_firma_context()

    def open_exam_firma_dialog(self) -> None:
        self.open_sinav_merkezi(0)

    def open_sinav_merkezi(self, baslangic_sekme: int = 0) -> None:
        dlg = SinavEgitimMerkeziDialog(self.repo, aktif_firma_id=self.firma_id, parent=self)
        dlg.tabs.setCurrentIndex(baslangic_sekme)
        dlg.firma_degisti.connect(self._on_sinav_firma_degisti)
        dlg.exec_()

    def _on_sinav_firma_degisti(self, yeni_firma_id: int) -> None:
        self.close_all_module_tabs()
        self.firma_id = yeni_firma_id
        self.refresh_firma_context()

    def open_kdv_calculator(self) -> None:
        KdvCalculatorDialog(self).exec_()

    def open_shortcuts_dialog(self) -> None:
        KisayolRehberiDialog(self).exec_()

    def open_guncelleme_dialog(self) -> None:
        """Zirve Masaüstü Ocak 2026 resmi güncelleme içeriği penceresini açar."""
        ZirveGuncellemeDialog(self).exec_()

    def backup_database(self) -> None:
        firma = self.repo.get_firma(self.firma_id) or {"kisa_kod": "ZIRVE"}
        varsayilan = str(Path.home() / f"zirvepardus_yedek_{firma['kisa_kod']}.sqlite3")
        hedef, _ = QtWidgets.QFileDialog.getSaveFileName(
            self,
            "Veritabanı Yedeği Kaydet",
            varsayilan,
            "SQLite Yedek Dosyası (*.sqlite3 *.db)",
        )
        if not hedef:
            return
        try:
            self.repo.backup_to(hedef)
            QtWidgets.QMessageBox.information(
                self, "Yedekleme Tamamlandı", f"Tüm firma verileri başarıyla yedeklendi:\n{hedef}"
            )
        except Exception as exc:
            QtWidgets.QMessageBox.warning(self, "Yedekleme Hatası", str(exc))

    def restore_database(self) -> None:
        kaynak, _ = QtWidgets.QFileDialog.getOpenFileName(
            self,
            "Yedekten Geri Yükle",
            str(Path.home()),
            "SQLite Yedek Dosyası (*.sqlite3 *.db)",
        )
        if not kaynak:
            return
        ans = QtWidgets.QMessageBox.question(
            self,
            "Yedekten Geri Yükleme Onayı",
            "Mevcut veritabanı seçtiğiniz yedek dosyası ile değiştirilecek. Devam edilsin mi?",
        )
        if ans != QtWidgets.QMessageBox.Yes:
            return
        try:
            self.close_all_module_tabs()
            self.repo.restore_from(kaynak)
            firmalar = self.repo.list_firmalar()
            if firmalar:
                self.firma_id = int(firmalar[0]["id"])
            self.refresh_firma_context()
            QtWidgets.QMessageBox.information(
                self, "Geri Yükleme Tamamlandı", "Yedek veritabanı başarıyla yüklendi."
            )
        except Exception as exc:
            QtWidgets.QMessageBox.warning(self, "Geri Yükleme Hatası", str(exc))

    def open_depolar_dialog(self) -> None:
        """Zirve Finansman Depo Tanımları ve Yönetimi Penceresi."""
        from zirvepardus.ui.cari_stok import ZirveDepoYonetimiDialog
        dlg = ZirveDepoYonetimiDialog(self.repo, self.firma_id, parent=self)
        dlg.exec_()

    def open_saticilar_dialog(self) -> None:
        """Zirve Finansman Satıcı / Plasiyer Tanımları ve Performans Raporu Penceresi."""
        dlg = ZirveSaticiYonetimiDialog(self.repo, self.firma_id, parent=self)
        dlg.exec_()

    def open_hesap_makinesi(self) -> None:
        """Pardus / Linux sistem hesap makinesini (gnome-calculator vb.) başlatır, yoksa yerleşik KDV/muhasebe hesap makinesini açar."""
        candidates = ["gnome-calculator", "kcalc", "galculator", "xcalc", "speedcrunch"]
        for bin_name in candidates:
            bin_path = shutil.which(bin_name)
            if bin_path:
                try:
                    subprocess.Popen(
                        [bin_path],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        start_new_session=True,
                    )
                    return
                except Exception:
                    pass
        # Sistem hesap makinesi bulunamazsa yerleşik gelişmiş hesaplayıcıyı aç
        self.open_kdv_calculator()

    def open_ajanda_notlar(self) -> None:
        """Kullanıcının firma ve çalışma notlarını tutabileceği Ajanda / Not Defteri penceresini açar."""
        dlg = ZirveNotlarDialog(self.repo, self.firma_id, parent=self)
        dlg.exec_()

    def open_uyarilar_dialog(self) -> None:
        """Zirve Akıllı Denetim & Beyanname/Ödeme/Vade uyarı merkezini açar."""
        dlg = ZirveUyarilarDialog(self.repo, self.firma_id, parent=self)
        dlg.exec_()

    def open_arsiv_dialog(self) -> None:
        """Resmi evrak, rapor, mali mühür ve dijital arşiv yönetimini açar."""
        # Firma bilgileri içerisindeki Resmi Evrak, Mali Mühür & Arşiv sekmesine (8. sekme) yönlendir
        w = self.open_module("firma_bilgileri")
        if isinstance(w, FirmaBilgileriWidget):
            w.tabs.setCurrentIndex(8)


class ZirveNotlarDialog(QtWidgets.QDialog):
    """Pardus Masaüstü Uyumlu Ajanda, Not Tutma ve Hatırlatma Merkezi."""

    def __init__(self, repo: Repository, firma_id: int, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self._secili_not_id: int | None = None

        self.setWindowTitle("Pardus Muhasebe — Ajanda & Kullanıcı Notları")
        self.resize(840, 560)

        vbox = QtWidgets.QVBoxLayout(self)
        vbox.setContentsMargins(10, 10, 10, 10)
        vbox.setSpacing(8)

        # Üst Başlık
        hdr = QtWidgets.QFrame()
        hdr.setStyleSheet("background: #0F2942; border-radius: 5px; padding: 6px; color: white;")
        hl = QtWidgets.QHBoxLayout(hdr)
        hl.setContentsMargins(8, 4, 8, 4)
        lbl_icon = QtWidgets.QLabel("📝")
        lbl_icon.setStyleSheet("font-size: 20px;")
        hl.addWidget(lbl_icon)
        lbl_baslik = QtWidgets.QLabel("Kullanıcı Notları, Hatırlatmalar & Yapılacaklar (Ajanda)")
        lbl_baslik.setStyleSheet("font-size: 13px; font-weight: bold; color: #FFFFFF;")
        hl.addWidget(lbl_baslik)
        hl.addStretch(1)
        vbox.addWidget(hdr)

        # Arama ve Filtre Çubuğu
        f_row = QtWidgets.QHBoxLayout()
        f_row.setSpacing(8)
        f_row.addWidget(QtWidgets.QLabel("🔎 Not Ara:"))
        self.txt_ara = QtWidgets.QLineEdit()
        self.txt_ara.setPlaceholderText("Başlık, içerik veya kategori ara...")
        self.txt_ara.textChanged.connect(self.refresh_list)
        f_row.addWidget(self.txt_ara, 1)

        self.chk_sadece_aktif = QtWidgets.QCheckBox("Sadece Tamamlanmamışları Göster")
        self.chk_sadece_aktif.setChecked(False)
        self.chk_sadece_aktif.stateChanged.connect(self.refresh_list)
        f_row.addWidget(self.chk_sadece_aktif)
        vbox.addLayout(f_row)

        # Gövde (Splitter: Sol Liste, Sağ Form)
        splitter = QtWidgets.QSplitter(QtCore.Qt.Horizontal)

        # SOL: Not Listesi Tablosu
        self.tbl_notlar = QtWidgets.QTableWidget(0, 5)
        self.tbl_notlar.setHorizontalHeaderLabels(["Durum", "Öncelik", "Kategori", "Başlık", "Tarih"])
        self.tbl_notlar.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_notlar.setSelectionMode(QtWidgets.QAbstractItemView.SingleSelection)
        self.tbl_notlar.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_notlar.setAlternatingRowColors(True)
        self.tbl_notlar.verticalHeader().setVisible(False)
        self.tbl_notlar.horizontalHeader().setSectionResizeMode(3, QtWidgets.QHeaderView.Stretch)
        self.tbl_notlar.setColumnWidth(0, 60)
        self.tbl_notlar.setColumnWidth(1, 75)
        self.tbl_notlar.setColumnWidth(2, 85)
        self.tbl_notlar.setColumnWidth(4, 90)
        self.tbl_notlar.itemSelectionChanged.connect(self._on_not_selected)
        splitter.addWidget(self.tbl_notlar)

        # SAĞ: Not Düzenleme / Giriş Formu
        form_frame = QtWidgets.QFrame()
        form_frame.setObjectName("NotlarFormFrame")
        form_frame.setStyleSheet("QFrame#NotlarFormFrame { background: #FFFFFF; border: 1px solid #CBD5E1; border-radius: 4px; padding: 6px; }")
        fl = QtWidgets.QVBoxLayout(form_frame)
        fl.setSpacing(6)

        fl.addWidget(QtWidgets.QLabel("<b>Not Detayları</b>"))

        grid = QtWidgets.QGridLayout()
        grid.setSpacing(6)

        grid.addWidget(QtWidgets.QLabel("Başlık (*):"), 0, 0)
        self.txt_not_baslik = QtWidgets.QLineEdit()
        self.txt_not_baslik.setPlaceholderText("Not başlığı (örn: KDV-1 beyanname kontrolü)")
        grid.addWidget(self.txt_not_baslik, 0, 1, 1, 3)

        grid.addWidget(QtWidgets.QLabel("Kategori:"), 1, 0)
        self.cmb_kategori = QtWidgets.QComboBox()
        self.cmb_kategori.addItems(["GENEL", "VERGI", "SGK", "CARI", "MUHASEBE", "BANKA", "ODEME"])
        grid.addWidget(self.cmb_kategori, 1, 1)

        grid.addWidget(QtWidgets.QLabel("Öncelik:"), 1, 2)
        self.cmb_oncelik = QtWidgets.QComboBox()
        self.cmb_oncelik.addItems(["NORMAL", "YUKSEK", "ACIL", "DUSUK"])
        grid.addWidget(self.cmb_oncelik, 1, 3)

        grid.addWidget(QtWidgets.QLabel("Hatırlatma:"), 2, 0)
        self.dt_hatirlatma = QtWidgets.QDateEdit(QtCore.QDate.currentDate())
        self.dt_hatirlatma.setCalendarPopup(True)
        self.dt_hatirlatma.setDisplayFormat("yyyy-MM-dd")
        grid.addWidget(self.dt_hatirlatma, 2, 1)

        self.chk_tamamlandi = QtWidgets.QCheckBox("İşlem Tamamlandı")
        grid.addWidget(self.chk_tamamlandi, 2, 2, 1, 2)

        fl.addLayout(grid)

        fl.addWidget(QtWidgets.QLabel("Not İçeriği / Açıklama:"))
        self.txt_not_icerik = QtWidgets.QPlainTextEdit()
        self.txt_not_icerik.setPlaceholderText("Yapılacak işler, telefon numaraları, görüşme notları...")
        fl.addWidget(self.txt_not_icerik, 1)

        btn_row = QtWidgets.QHBoxLayout()
        btn_yeni = QtWidgets.QPushButton("Yeni [F3]")
        btn_yeni.clicked.connect(self._clear_form)
        btn_kaydet = QtWidgets.QPushButton("💾 Kaydet [F2]")
        btn_kaydet.setObjectName("PrimaryBtn")
        btn_kaydet.clicked.connect(self._save_not)
        btn_sil = QtWidgets.QPushButton("🗑 Sil [Del]")
        btn_sil.setObjectName("DangerBtn")
        btn_sil.clicked.connect(self._delete_not)

        btn_row.addWidget(btn_yeni)
        btn_row.addWidget(btn_kaydet)
        btn_row.addWidget(btn_sil)
        fl.addLayout(btn_row)

        splitter.addWidget(form_frame)
        splitter.setSizes([450, 390])
        vbox.addWidget(splitter, 1)

        # Alt Butonlar
        bottom = QtWidgets.QHBoxLayout()
        bottom.addStretch(1)
        btn_kapat = QtWidgets.QPushButton("Kapat [ESC]")
        btn_kapat.clicked.connect(self.accept)
        bottom.addWidget(btn_kapat)
        vbox.addLayout(bottom)

        QtWidgets.QShortcut(QtGui.QKeySequence("F2"), self, activated=self._save_not)
        QtWidgets.QShortcut(QtGui.QKeySequence("F3"), self, activated=self._clear_form)

        self.refresh_list()

    def refresh_list(self) -> None:
        q = self.txt_ara.text().strip()
        sadece_aktif = self.chk_sadece_aktif.isChecked()
        rows = self.repo.list_ajanda_notlar(self.firma_id, sadece_aktif=sadece_aktif, q=q)
        self.tbl_notlar.setRowCount(len(rows))
        for i, r in enumerate(rows):
            durum_str = "✓ Bitti" if r["tamamlandi"] else "⏳ Bekliyor"
            vals = [
                durum_str,
                r["oncelik"],
                r["kategori"],
                r["baslik"],
                r.get("hatirlatma_tarihi") or r.get("olusturma_zamani", "")[:10],
            ]
            for c_i, val in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(str(val))
                if c_i == 0:
                    it.setData(QtCore.Qt.UserRole, r)
                    if r["tamamlandi"]:
                        it.setForeground(QtGui.QColor("#15803D"))
                    else:
                        it.setForeground(QtGui.QColor("#B45309"))
                elif c_i == 1:
                    onc = r["oncelik"]
                    if onc == "ACIL":
                        it.setForeground(QtGui.QColor("#DC2626"))
                        it.setFont(QtGui.QFont("DejaVu Sans", 9, QtGui.QFont.Bold))
                    elif onc == "YUKSEK":
                        it.setForeground(QtGui.QColor("#EA580C"))
                self.tbl_notlar.setItem(i, c_i, it)

    def _on_not_selected(self) -> None:
        r = self.tbl_notlar.currentRow()
        if r < 0 or not self.tbl_notlar.item(r, 0):
            return
        data = self.tbl_notlar.item(r, 0).data(QtCore.Qt.UserRole)
        if not data:
            return
        self._secili_not_id = int(data["id"])
        self.txt_not_baslik.setText(data.get("baslik", ""))
        self.txt_not_icerik.setPlainText(data.get("icerik", ""))
        idx_kat = self.cmb_kategori.findText(data.get("kategori", "GENEL"))
        if idx_kat >= 0:
            self.cmb_kategori.setCurrentIndex(idx_kat)
        idx_onc = self.cmb_oncelik.findText(data.get("oncelik", "NORMAL"))
        if idx_onc >= 0:
            self.cmb_oncelik.setCurrentIndex(idx_onc)
        tarih_str = data.get("hatirlatma_tarihi") or ""
        if tarih_str:
            self.dt_hatirlatma.setDate(QtCore.QDate.fromString(tarih_str, "yyyy-MM-dd"))
        self.chk_tamamlandi.setChecked(bool(data.get("tamamlandi", 0)))

    def _clear_form(self) -> None:
        self._secili_not_id = None
        self.txt_not_baslik.clear()
        self.txt_not_icerik.clear()
        self.cmb_kategori.setCurrentIndex(0)
        self.cmb_oncelik.setCurrentIndex(0)
        self.dt_hatirlatma.setDate(QtCore.QDate.currentDate())
        self.chk_tamamlandi.setChecked(False)
        self.tbl_notlar.clearSelection()
        self.txt_not_baslik.setFocus()

    def _save_not(self) -> None:
        baslik = self.txt_not_baslik.text().strip()
        if not baslik:
            QtWidgets.QMessageBox.warning(self, "Eksik Alan", "Lütfen bir not başlığı girin.")
            self.txt_not_baslik.setFocus()
            return
        self.repo.save_ajanda_not(
            firma_id=self.firma_id,
            baslik=baslik,
            icerik=self.txt_not_icerik.toPlainText(),
            oncelik=self.cmb_oncelik.currentText(),
            kategori=self.cmb_kategori.currentText(),
            hatirlatma_tarihi=self.dt_hatirlatma.date().toString("yyyy-MM-dd"),
            tamamlandi=1 if self.chk_tamamlandi.isChecked() else 0,
            not_id=self._secili_not_id,
        )
        self.refresh_list()
        self._clear_form()

    def _delete_not(self) -> None:
        if not self._secili_not_id:
            return
        ans = QtWidgets.QMessageBox.question(self, "Notu Sil", "Seçili not silinsin mi?")
        if ans == QtWidgets.QMessageBox.Yes:
            self.repo.delete_ajanda_not(self._secili_not_id)
            self._clear_form()
            self.refresh_list()


class ZirveUyarilarDialog(QtWidgets.QDialog):
    """Pardus Akıllı Uyarılar ve Bildirimler Paneli."""

    def __init__(self, repo: Repository, firma_id: int, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id

        self.setWindowTitle("Pardus Muhasebe — Akıllı Uyarılar & Bildirim Merkezi")
        self.resize(760, 480)

        vbox = QtWidgets.QVBoxLayout(self)
        vbox.setContentsMargins(10, 10, 10, 10)
        vbox.setSpacing(8)

        hdr = QtWidgets.QFrame()
        hdr.setStyleSheet("background: #B91C1C; border-radius: 5px; padding: 6px; color: white;")
        hl = QtWidgets.QHBoxLayout(hdr)
        hl.setContentsMargins(8, 4, 8, 4)
        lbl_icon = QtWidgets.QLabel("🔔")
        lbl_icon.setStyleSheet("font-size: 20px;")
        hl.addWidget(lbl_icon)
        lbl_baslik = QtWidgets.QLabel("Mali Takvim, Beyanname ve Finansal Hatırlatmalar")
        lbl_baslik.setStyleSheet("font-size: 13px; font-weight: bold; color: #FFFFFF;")
        hl.addWidget(lbl_baslik)
        hl.addStretch(1)
        vbox.addWidget(hdr)

        self.tbl_uyarilar = QtWidgets.QTableWidget(0, 4)
        self.tbl_uyarilar.setHorizontalHeaderLabels(["Tür", "Konu / Başlık", "Son Tarih / Durum", "Öneri"])
        self.tbl_uyarilar.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_uyarilar.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_uyarilar.setAlternatingRowColors(True)
        self.tbl_uyarilar.verticalHeader().setVisible(False)
        self.tbl_uyarilar.horizontalHeader().setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
        self.tbl_uyarilar.horizontalHeader().setSectionResizeMode(3, QtWidgets.QHeaderView.Stretch)
        vbox.addWidget(self.tbl_uyarilar, 1)

        self._populate_uyarilar()

        bottom = QtWidgets.QHBoxLayout()
        bottom.addStretch(1)
        btn_kapat = QtWidgets.QPushButton("Kapat [ESC]")
        btn_kapat.clicked.connect(self.accept)
        bottom.addWidget(btn_kapat)
        vbox.addLayout(bottom)

    def _populate_uyarilar(self) -> None:
        uyarilar = [
            ("Mali Takvim", "KDV-1 Beyannamesi Verilme ve Ödeme Süresi", "Her ayın 28'i", "e-Beyanname modülünden KDV-1 paketini onaylayın."),
            ("Mali Takvim", "Muhtasar ve Prim Hizmet Beyannamesi (MPHB)", "Her ayın 26'sı", "Bordro tahakkuku yapıldıktan sonra e-Beyan paketleyin."),
            ("Mali Takvim", "Geçici Vergi Beyannamesi (3 Aylık)", "Dönem bitimini izleyen 2. ayın 17'si", "Mizan kontrolü yapıp 7/A yansıtma fişi kesin."),
            ("Finans", "Vadesi Geçen Müşteri Alacakları", "Takip Gerektirir", "Cari modülünden ekstre ve mutabakat mektubu gönderin."),
            ("Güvenlik", "Veritabanı Bulut / Yerel Yedekleme", "Haftalık / Günlük", "Zirve Drive / Araç çubuğundaki bulut butonundan yedek alın."),
        ]
        self.tbl_uyarilar.setRowCount(len(uyarilar))
        for i, (tur, baslik, tarih, oneri) in enumerate(uyarilar):
            it_tur = QtWidgets.QTableWidgetItem(tur)
            it_bas = QtWidgets.QTableWidgetItem(baslik)
            it_tar = QtWidgets.QTableWidgetItem(tarih)
            it_one = QtWidgets.QTableWidgetItem(oneri)
            it_tur.setFont(QtGui.QFont("DejaVu Sans", 9, QtGui.QFont.Bold))
            self.tbl_uyarilar.setItem(i, 0, it_tur)
            self.tbl_uyarilar.setItem(i, 1, it_bas)
            self.tbl_uyarilar.setItem(i, 2, it_tar)
            self.tbl_uyarilar.setItem(i, 3, it_one)


class ZirveSaticiYonetimiDialog(QtWidgets.QDialog):
    """Zirve Finansman standartlarında Satıcı / Plasiyer Tanımları ve Satış/Tahsilat Performans Raporu."""

    def __init__(self, repo: Repository, firma_id: int, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.secili_satici_id: int | None = None
        self.last_saved_satici_kod: str | None = None

        self.setWindowTitle("Pardus Muhasebe — Satıcı / Plasiyer Tanımları ve Performans Raporu")
        self.resize(880, 600)

        vbox = QtWidgets.QVBoxLayout(self)
        vbox.setContentsMargins(10, 10, 10, 10)
        vbox.setSpacing(8)

        # Sekmeler
        self.tabs = QtWidgets.QTabWidget()

        # SEKME 1: Satıcı Kartları Tanıtım
        t1 = QtWidgets.QWidget()
        tl1 = QtWidgets.QHBoxLayout(t1)
        tl1.setContentsMargins(6, 6, 6, 6)
        tl1.setSpacing(8)

        self.tbl_saticilar = QtWidgets.QTableWidget(0, 5)
        self.tbl_saticilar.setHorizontalHeaderLabels(["Kod", "Ad Soyad", "Telefon", "Komisyon %", "Durum"])
        self.tbl_saticilar.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_saticilar.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_saticilar.verticalHeader().setVisible(False)
        self.tbl_saticilar.horizontalHeader().setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
        self.tbl_saticilar.itemSelectionChanged.connect(self._on_satici_selected)
        tl1.addWidget(self.tbl_saticilar, 3)

        # Kart Formu
        grp_form = QtWidgets.QGroupBox("Satıcı Kartı Tanıtımı")
        fl = QtWidgets.QFormLayout(grp_form)
        self.txt_kod = QtWidgets.QLineEdit()
        self.txt_ad = QtWidgets.QLineEdit()
        self.txt_tel = QtWidgets.QLineEdit()
        self.txt_eposta = QtWidgets.QLineEdit()
        self.spn_komisyon = QtWidgets.QDoubleSpinBox()
        self.spn_komisyon.setRange(0.0, 100.0)
        self.spn_komisyon.setSuffix(" %")
        self.chk_aktif = QtWidgets.QCheckBox("Aktif Satıcı")
        self.chk_aktif.setChecked(True)

        fl.addRow("Satıcı Kodu (*):", self.txt_kod)
        fl.addRow("Adı Soyadı (*):", self.txt_ad)
        fl.addRow("Telefon:", self.txt_tel)
        fl.addRow("E-posta:", self.txt_eposta)
        fl.addRow("Komisyon Oranı:", self.spn_komisyon)
        fl.addRow("Durum:", self.chk_aktif)

        btn_box = QtWidgets.QHBoxLayout()
        btn_yeni = QtWidgets.QPushButton("Yeni [F3]")
        btn_yeni.clicked.connect(self._clear_form)
        btn_kaydet = QtWidgets.QPushButton("Kaydet [F2]")
        btn_kaydet.setObjectName("PrimaryBtn")
        btn_kaydet.clicked.connect(self._save_satici)
        btn_sil = QtWidgets.QPushButton("Sil [Del]")
        btn_sil.setObjectName("DangerBtn")
        btn_sil.clicked.connect(self._delete_satici)
        btn_box.addWidget(btn_yeni)
        btn_box.addWidget(btn_kaydet)
        btn_box.addWidget(btn_sil)
        fl.addRow(btn_box)

        tl1.addWidget(grp_form, 2)
        self.tabs.addTab(t1, "👤 Satıcı / Plasiyer Kartları")

        # SEKME 2: Satıcı Performans & Ciro Raporu
        t2 = QtWidgets.QWidget()
        tl2 = QtWidgets.QVBoxLayout(t2)
        tl2.setContentsMargins(6, 6, 6, 6)
        tl2.setSpacing(6)

        # Filtre Çubuğu
        r_bar = QtWidgets.QHBoxLayout()
        r_bar.addWidget(QtWidgets.QLabel("Tarih Aralığı:"))
        self.dt_rep_bas = QtWidgets.QDateEdit(QtCore.QDate.currentDate().addDays(-30))
        self.dt_rep_bas.setCalendarPopup(True)
        self.dt_rep_bas.setDisplayFormat("yyyy-MM-dd")
        self.dt_rep_bit = QtWidgets.QDateEdit(QtCore.QDate.currentDate())
        self.dt_rep_bit.setCalendarPopup(True)
        self.dt_rep_bit.setDisplayFormat("yyyy-MM-dd")
        r_bar.addWidget(self.dt_rep_bas)
        r_bar.addWidget(QtWidgets.QLabel("—"))
        r_bar.addWidget(self.dt_rep_bit)

        btn_rep_yenile = QtWidgets.QPushButton("Raporu Yenile [F5]")
        btn_rep_yenile.setObjectName("PrimaryBtn")
        btn_rep_yenile.clicked.connect(self.refresh_rapor)
        r_bar.addWidget(btn_rep_yenile)
        r_bar.addStretch(1)
        tl2.addLayout(r_bar)

        self.tbl_rapor = QtWidgets.QTableWidget(0, 8)
        self.tbl_rapor.setHorizontalHeaderLabels([
            "Satıcı Kodu", "Satıcı Adı Soyadı", "Fatura Adet", "Satış Cirosu (TL)",
            "Kasa Tahsilat (TL)", "Banka Tahsilat (TL)", "Toplam Tahsilat (TL)", "Hakediş Komisyon (TL)"
        ])
        self.tbl_rapor.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_rapor.setAlternatingRowColors(True)
        self.tbl_rapor.verticalHeader().setVisible(False)
        self.tbl_rapor.horizontalHeader().setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
        tl2.addWidget(self.tbl_rapor, 1)

        self.tabs.addTab(t2, "📊 Satıcı Bazlı Satış & Tahsilat Performans Raporu")
        vbox.addWidget(self.tabs, 1)

        # Alt Kapat
        bot = QtWidgets.QHBoxLayout()
        bot.addStretch(1)
        btn_kapat = QtWidgets.QPushButton("Kapat [ESC]")
        btn_kapat.clicked.connect(self.accept)
        bot.addWidget(btn_kapat)
        vbox.addLayout(bot)

        self.refresh_list()
        self.refresh_rapor()

    def refresh_list(self) -> None:
        from zirvepardus.db.repository import fmt_money
        saticilar = self.repo.list_saticilar(self.firma_id)
        self.tbl_saticilar.setRowCount(len(saticilar))
        for i, s in enumerate(saticilar):
            self.tbl_saticilar.setItem(i, 0, QtWidgets.QTableWidgetItem(s["kod"]))
            self.tbl_saticilar.setItem(i, 1, QtWidgets.QTableWidgetItem(s["ad_soyad"]))
            self.tbl_saticilar.setItem(i, 2, QtWidgets.QTableWidgetItem(s.get("telefon") or "-"))
            self.tbl_saticilar.setItem(i, 3, QtWidgets.QTableWidgetItem(f"%{float(s.get('komisyon_orani', 0.0)):.1f}"))
            self.tbl_saticilar.setItem(i, 4, QtWidgets.QTableWidgetItem("Aktif" if s["aktif"] else "Pasif"))
            self.tbl_saticilar.item(i, 0).setData(QtCore.Qt.UserRole, int(s["id"]))

    def _on_satici_selected(self) -> None:
        r = self.tbl_saticilar.currentRow()
        if r < 0 or not self.tbl_saticilar.item(r, 0):
            return
        s_id = int(self.tbl_saticilar.item(r, 0).data(QtCore.Qt.UserRole))
        s = self.repo.get_satici(s_id)
        if not s:
            return
        self.secili_satici_id = s_id
        self.txt_kod.setText(s["kod"])
        self.txt_ad.setText(s["ad_soyad"])
        self.txt_tel.setText(s.get("telefon") or "")
        self.txt_eposta.setText(s.get("eposta") or "")
        self.spn_komisyon.setValue(float(s.get("komisyon_orani") or 0.0))
        self.chk_aktif.setChecked(bool(s.get("aktif", 1)))

    def _clear_form(self) -> None:
        self.secili_satici_id = None
        sayi = len(self.repo.list_saticilar(self.firma_id)) + 1
        self.txt_kod.setText(f"SAT{sayi:02d}")
        self.txt_ad.clear()
        self.txt_tel.clear()
        self.txt_eposta.clear()
        self.spn_komisyon.setValue(3.0)
        self.chk_aktif.setChecked(True)
        self.txt_ad.setFocus()

    def _save_satici(self) -> None:
        kod = self.txt_kod.text().strip().upper()
        ad = self.txt_ad.text().strip()
        if not kod or not ad:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Eksik Alan", "Satıcı kodu ve adı soyadı zorunludur.")
            return
        try:
            self.last_saved_satici_kod = kod
            self.repo.upsert_satici(
                firma_id=self.firma_id,
                kod=kod,
                ad_soyad=ad,
                telefon=self.txt_tel.text().strip(),
                eposta=self.txt_eposta.text().strip(),
                komisyon_orani=self.spn_komisyon.value(),
                aktif=1 if self.chk_aktif.isChecked() else 0,
                satici_id=self.secili_satici_id,
            )
            self.refresh_list()
            self.refresh_rapor()
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.information(self, "Kaydedildi", "Satıcı kartı başarıyla kaydedildi.")
        except Exception as exc:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Kayıt Hatası", str(exc))

    def _delete_satici(self) -> None:
        if not self.secili_satici_id:
            return
        try:
            self.repo.delete_satici(self.secili_satici_id)
            self._clear_form()
            self.refresh_list()
            self.refresh_rapor()
        except Exception as exc:
            if QtWidgets.QApplication.platformName() != "offscreen":
                QtWidgets.QMessageBox.warning(self, "Silinemez", str(exc))

    def refresh_rapor(self) -> None:
        from zirvepardus.db.repository import fmt_money
        d_bas = self.dt_rep_bas.date().toString("yyyy-MM-dd")
        d_bit = self.dt_rep_bit.date().toString("yyyy-MM-dd")
        rows = self.repo.get_satici_performans_raporu(self.firma_id, baslangic_tarih=d_bas, bitis_tarih=d_bit)
        self.tbl_rapor.setRowCount(len(rows))
        for i, r in enumerate(rows):
            vals = [
                r["kod"],
                r["ad_soyad"],
                str(r["fatura_adet"]),
                fmt_money(r["satis_toplam"]),
                fmt_money(r["kasa_tahsilat"]),
                fmt_money(r["banka_tahsilat"]),
                fmt_money(r["toplam_tahsilat"]),
                fmt_money(r["hakedis_komisyon"]),
            ]
            for c_i, val in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(val)
                if c_i in (2, 3, 4, 5, 6, 7):
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                if c_i == 3:
                    it.setFont(QtGui.QFont("DejaVu Sans", 9, QtGui.QFont.Bold))
                    it.setForeground(QtGui.QColor("#0D47A1"))
                if c_i == 7:
                    it.setFont(QtGui.QFont("DejaVu Sans", 9, QtGui.QFont.Bold))
                    it.setForeground(QtGui.QColor("#15803D"))
                self.tbl_rapor.setItem(i, c_i, it)
