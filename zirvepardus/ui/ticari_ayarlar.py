"""Pardus / Zirve Ticari ve Finansman — Ticari Ayarlar ve Kullanıcı Yetki İşlemleri Modülü.

Resmi Kullanıcı Yetki Kılavuzu:
https://blog.zirveyazilim.net/zirve-ticari-finansman-programlarinda-kullanici-yetki-islemleri

Özellikler:
1. Ticari Ayarlar [Ayarlar (F7) / Yetkiler (F5)] Paneli
2. SERVER şifre doğrulamalı Kullanıcı & Yetki Yönetim Penceresi (YetkilerDialog)
3. Yeni Kullanıcı Oluşturma:
   - Kullanıcı Kodu, Kullanıcı Adı, Şifre, Rol (ADMIN / KULLANICI / KISITLI)
   - Varsayılan Şube & Depo Kısıtlaması
   - "Stok Tutarı Görünmesin" (Evet / Hayır)
   - "Sadece Kendi Evrak İşlemleri" (E / H)
   - "Program Girişte Kullanıcı Listesi Boş Gelsin"
4. Firma Görüntüleme & Giriş Kısıtlamaları (Kullanıcının Giriş Yapamayacağı Firmalar: Ekle / Çıkar / Tümünü Sil)
5. Modül Yetkileri:
   - Genel Yetki Tanımları: Tüm Modüllere Uygula (Tam Yetki, İnceleme/Kayıt, Sadece Görüntüleme, Giriş Engelli)
   - İstenilen Modül / Modüller & İşlem Türü (Yeni Kayıt, Değiştirme, Silme, Görüntüleme)
   - Tüm Firmalara Uygula
6. Özel Kart Yetkileri:
   - Cari Yetkileri: Cari tiplerine göre kısıt (Personel, Müşteri, Satıcı, Ortak vb.)
   - Kasa Yetkileri: Kasa kartı bazında yetkilendirme (E / H)
   - Banka Yetkileri: Banka hesap kartı bazında yetkilendirme (E / H)
"""

from __future__ import annotations

from typing import Any, Callable

from PyQt5 import QtCore, QtGui, QtWidgets

from zirvepardus.db.repository import Repository


class ServerSifreDogrulamaDialog(QtWidgets.QDialog):
    """Yetkiler ekranına girmeden önce SERVER / Yönetici şifresini sorgulayan resmi Zirve güvenlik penceresi."""

    def __init__(self, repo: Repository, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self.repo = repo
        self.setWindowTitle("Güvenlik Doğrulaması — SERVER Şifresi")
        self.setFixedSize(360, 160)
        self.setWindowFlags(self.windowFlags() & ~QtCore.Qt.WindowContextHelpButtonHint)

        vbox = QtWidgets.QVBoxLayout(self)
        vbox.setContentsMargins(18, 16, 18, 16)
        vbox.setSpacing(12)

        info = QtWidgets.QLabel(
            "<b>Kullanıcı ve yetki tanımlarına erişim için</b><br/>"
            "Lütfen <b>SERVER</b> yönetici şifresini giriniz:"
        )
        info.setTextFormat(QtCore.Qt.RichText)
        info.setStyleSheet("color: #1E293B; font-size: 11px;")
        vbox.addWidget(info)

        fl = QtWidgets.QFormLayout()
        fl.setSpacing(8)
        self.txt_sifre = QtWidgets.QLineEdit()
        self.txt_sifre.setEchoMode(QtWidgets.QLineEdit.Password)
        self.txt_sifre.setPlaceholderText("SERVER Şifresi (Varsayılan: Boş)")
        fl.addRow("Şifre:", self.txt_sifre)
        vbox.addLayout(fl)

        btn_box = QtWidgets.QHBoxLayout()
        btn_box.addStretch(1)
        btn_tamam = QtWidgets.QPushButton("Giriş Yap [F2]")
        btn_tamam.setStyleSheet("""
            QPushButton {
                background: #16324F;
                color: white;
                font-weight: bold;
                padding: 6px 16px;
                border-radius: 3px;
            }
            QPushButton:hover { background: #23527C; }
        """)
        btn_tamam.clicked.connect(self._verify)
        btn_iptal = QtWidgets.QPushButton("İptal [Esc]")
        btn_iptal.clicked.connect(self.reject)
        btn_box.addWidget(btn_tamam)
        btn_box.addWidget(btn_iptal)
        vbox.addLayout(btn_box)

        self.txt_sifre.returnPressed.connect(self._verify)
        QtWidgets.QShortcut(QtGui.QKeySequence("F2"), self, activated=self._verify)

    def _verify(self) -> None:
        sifre = self.txt_sifre.text().strip()
        if self.repo.verify_kullanici_sifre("SERVER", sifre):
            self.accept()
        else:
            QtWidgets.QMessageBox.critical(
                self,
                "Hatalı Şifre",
                "Girilen SERVER şifresi geçersiz!\nYetkiler ekranına sadece yetkili yönetici erişebilir.",
            )
            self.txt_sifre.selectAll()
            self.txt_sifre.setFocus()


class KullaniciYetkileriDialog(QtWidgets.QDialog):
    """Resmi Zirve / Pardus Kullanıcı Yetki İşlemleri Ana Yönetim Penceresi [F5]."""

    yetkiler_degisti = QtCore.pyqtSignal()

    def __init__(self, repo: Repository, aktif_firma_id: int, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self.repo = repo
        self.aktif_firma_id = aktif_firma_id
        self.secili_kullanici_kodu = "SERVER"

        self.setWindowTitle("Pardus Muhasebe — Ticari/Finansman Kullanıcı ve Yetki Tanımları [F5]")
        self.resize(1020, 680)
        self.setMinimumSize(940, 600)
        self.setWindowFlags(self.windowFlags() | QtCore.Qt.WindowMaximizeButtonHint)

        vbox = QtWidgets.QVBoxLayout(self)
        vbox.setContentsMargins(10, 10, 10, 10)
        vbox.setSpacing(8)

        # Üst Bilgilendirme Şeridi
        hdr = QtWidgets.QFrame()
        hdr.setStyleSheet("background: #16324F; color: #FFFFFF; border-radius: 4px; padding: 6px;")
        hl = QtWidgets.QHBoxLayout(hdr)
        hl.setContentsMargins(10, 6, 10, 6)
        lbl_title = QtWidgets.QLabel("KULLANICI VE MODÜL YETKİLERİ YÖNETİM MERKEZİ")
        lbl_title.setStyleSheet("font-size: 13px; font-weight: bold; color: #FFFFFF;")
        hl.addWidget(lbl_title)
        hl.addStretch(1)
        lbl_guide = QtWidgets.QLabel("SERVER • Tam Yetki Yönetimi (Resmi Zirve Finansman Standartları)")
        lbl_guide.setStyleSheet("color: #E09F3E; font-size: 11px; font-weight: bold;")
        hl.addWidget(lbl_guide)
        vbox.addWidget(hdr)

        # Ana Gövde (Sol: Kullanıcı Listesi ve Hızlı Form, Sağ: 5 Sekmeli Yetki Matrisi)
        splitter = QtWidgets.QSplitter(QtCore.Qt.Horizontal)
        splitter.setStyleSheet("QSplitter::handle { background: #CBD5E1; width: 3px; }")

        # SOL PANEL: Kullanıcı Listesi ve Temel Tanım Formu
        sol_panel = self._build_sol_panel()
        splitter.addWidget(sol_panel)

        # SAĞ PANEL: Yetki Sekmeleri (Firma Kısıtı, Genel/Modül Yetkileri, Cari, Kasa, Banka)
        sag_panel = self._build_sag_panel()
        splitter.addWidget(sag_panel)

        splitter.setStretchFactor(0, 4)
        splitter.setStretchFactor(1, 6)
        splitter.setSizes([380, 640])
        vbox.addWidget(splitter, 1)

        # Alt Buton Şeridi
        btn_bar = QtWidgets.QHBoxLayout()
        btn_bar.setContentsMargins(4, 4, 4, 4)
        lbl_status = QtWidgets.QLabel("F1: Yardım  •  F2: Kaydet  •  F5: Yenile  •  Esc: Kapat")
        lbl_status.setStyleSheet("color: #64748B; font-size: 11px;")
        btn_bar.addWidget(lbl_status)
        btn_bar.addStretch(1)

        self.btn_kaydet = QtWidgets.QPushButton("Değişiklikleri Kaydet [F2]")
        self.btn_kaydet.setStyleSheet("""
            QPushButton {
                background: #0284C7;
                color: white;
                font-weight: bold;
                padding: 6px 18px;
                border-radius: 3px;
                font-size: 11px;
            }
            QPushButton:hover { background: #0369A1; }
        """)
        self.btn_kaydet.clicked.connect(self._save_current_user_profile)
        btn_bar.addWidget(self.btn_kaydet)

        btn_kapat = QtWidgets.QPushButton("Kapat [Esc]")
        btn_kapat.setStyleSheet("padding: 6px 14px; font-size: 11px;")
        btn_kapat.clicked.connect(self.accept)
        btn_bar.addWidget(btn_kapat)

        vbox.addLayout(btn_bar)

        # Kısayollar
        QtWidgets.QShortcut(QtGui.QKeySequence("F2"), self, activated=self._save_current_user_profile)
        QtWidgets.QShortcut(QtGui.QKeySequence("F5"), self, activated=self.refresh_all)

        self.refresh_kullanicilar()

    # ------------------------------------------------------------------
    # SOL PANEL: KULLANICI LİSTESİ VE TEMEL BİLGİLER
    # ------------------------------------------------------------------
    def _build_sol_panel(self) -> QtWidgets.QWidget:
        w = QtWidgets.QWidget()
        vb = QtWidgets.QVBoxLayout(w)
        vb.setContentsMargins(0, 0, 4, 0)
        vb.setSpacing(6)

        grp_users = QtWidgets.QGroupBox("1. Kullanıcı Tanımları")
        grp_users.setStyleSheet("QGroupBox { font-weight: bold; color: #1E293B; }")
        g_vb = QtWidgets.QVBoxLayout(grp_users)
        g_vb.setContentsMargins(6, 12, 6, 6)
        g_vb.setSpacing(6)

        # Toolbar
        tb = QtWidgets.QHBoxLayout()
        btn_yeni = QtWidgets.QPushButton("＋ Yeni Kullanıcı")
        btn_yeni.setStyleSheet("background: #059669; color: white; font-weight: bold; font-size: 11px; padding: 4px 8px;")
        btn_yeni.clicked.connect(self._on_yeni_kullanici)
        tb.addWidget(btn_yeni)

        btn_sil = QtWidgets.QPushButton("🗑 Sil")
        btn_sil.setStyleSheet("background: #DC2626; color: white; font-weight: bold; font-size: 11px; padding: 4px 8px;")
        btn_sil.clicked.connect(self._on_sil_kullanici)
        tb.addWidget(btn_sil)
        g_vb.addLayout(tb)

        self.tbl_users = QtWidgets.QTableWidget(0, 3)
        self.tbl_users.setHorizontalHeaderLabels(["Kullanıcı", "Adı Soyadı", "Rol"])
        self.tbl_users.horizontalHeader().setStretchLastSection(True)
        self.tbl_users.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_users.setSelectionMode(QtWidgets.QAbstractItemView.SingleSelection)
        self.tbl_users.setStyleSheet("font-size: 11px;")
        self.tbl_users.itemSelectionChanged.connect(self._on_user_selection_changed)
        g_vb.addWidget(self.tbl_users, 1)

        # Kullanıcı Temel Kısıt ve Ayarları
        grp_detay = QtWidgets.QGroupBox("Kullanıcı Özel İzinleri & Kısıtlar")
        grp_detay.setStyleSheet("QGroupBox { font-size: 11px; font-weight: bold; color: #334155; } QLabel { font-size: 11px; color: #334155; }")
        d_fl = QtWidgets.QFormLayout(grp_detay)
        d_fl.setContentsMargins(8, 10, 8, 8)
        d_fl.setSpacing(5)
        d_fl.setLabelAlignment(QtCore.Qt.AlignLeft)

        self.txt_kullanici_kodu = QtWidgets.QLineEdit()
        self.txt_kullanici_adi = QtWidgets.QLineEdit()
        self.txt_kullanici_sifre = QtWidgets.QLineEdit()
        self.txt_kullanici_sifre.setEchoMode(QtWidgets.QLineEdit.Password)
        self.cmb_rol = QtWidgets.QComboBox()
        self.cmb_rol.addItems(["ADMIN", "KULLANICI", "KISITLI"])

        self.txt_varsayilan_sube = QtWidgets.QLineEdit()
        self.txt_varsayilan_depo = QtWidgets.QLineEdit()

        for fld in (self.txt_kullanici_kodu, self.txt_kullanici_adi, self.txt_kullanici_sifre, self.cmb_rol, self.txt_varsayilan_sube, self.txt_varsayilan_depo):
            fld.setFixedHeight(24)
            fld.setStyleSheet("font-size: 11px; padding: 2px 4px;")

        self.chk_stok_tutari = QtWidgets.QCheckBox("Stok Tutarı Görünmesin (Evet)")
        self.chk_sadece_kendi = QtWidgets.QCheckBox("Sadece Kendi Evrak İşlemleri (E)")
        self.chk_giriste_bos = QtWidgets.QCheckBox("Girişte Kullanıcı Listesi Boş Gelsin")
        for chk in (self.chk_stok_tutari, self.chk_sadece_kendi, self.chk_giriste_bos):
            chk.setStyleSheet("font-size: 11px; color: #1E293B;")

        d_fl.addRow("Kullanıcı Kodu:", self.txt_kullanici_kodu)
        d_fl.addRow("Adı Soyadı:", self.txt_kullanici_adi)
        d_fl.addRow("Yeni Şifre:", self.txt_kullanici_sifre)
        d_fl.addRow("Yetki Rolü:", self.cmb_rol)
        d_fl.addRow("Yetkili Şube:", self.txt_varsayilan_sube)
        d_fl.addRow("Yetkili Depo:", self.txt_varsayilan_depo)
        d_fl.addRow("", self.chk_stok_tutari)
        d_fl.addRow("", self.chk_sadece_kendi)
        d_fl.addRow("", self.chk_giriste_bos)

        g_vb.addWidget(grp_detay)
        vb.addWidget(grp_users)
        return w

    # ------------------------------------------------------------------
    # SAĞ PANEL: 5 SEKMELİ YETKİLENDİRME ALANI
    # ------------------------------------------------------------------
    def _build_sag_panel(self) -> QtWidgets.QWidget:
        w = QtWidgets.QWidget()
        vb = QtWidgets.QVBoxLayout(w)
        vb.setContentsMargins(4, 0, 0, 0)
        vb.setSpacing(6)

        # Üstte Firma Seçim Açılır Kutusu (Modül ve Özel Kart yetkileri için)
        firma_bar = QtWidgets.QHBoxLayout()
        firma_bar.setSpacing(8)
        lbl_f = QtWidgets.QLabel("İşlem Yapılan Firma:")
        lbl_f.setStyleSheet("font-weight: bold; font-size: 11px; color: #1E293B;")
        firma_bar.addWidget(lbl_f)

        self.cmb_hedef_firma = QtWidgets.QComboBox()
        self.cmb_hedef_firma.currentIndexChanged.connect(self._on_hedef_firma_changed)
        firma_bar.addWidget(self.cmb_hedef_firma, 1)

        self.btn_tum_firmalara_uygula = QtWidgets.QPushButton("Tüm Firmalara Uygula")
        self.btn_tum_firmalara_uygula.setStyleSheet("background: #0284C7; color: white; font-size: 11px; font-weight: bold; padding: 4px 10px;")
        self.btn_tum_firmalara_uygula.clicked.connect(self._on_tum_firmalara_uygula)
        firma_bar.addWidget(self.btn_tum_firmalara_uygula)

        vb.addLayout(firma_bar)

        self.tabs = QtWidgets.QTabWidget()
        self.tabs.setStyleSheet("""
            QTabBar::tab {
                font-size: 11px;
                padding: 6px 14px;
                font-weight: bold;
            }
            QTabBar::tab:selected {
                background: #16324F;
                color: #FFFFFF;
            }
        """)

        # Sekme 1: Firma Görüntüleme & Giriş Yetkisi
        self.tabs.addTab(self._build_tab_firma_yetkisi(), "Firma Görüntüleme / Yasaklama")

        # Sekme 2: Modül Yetkileri (Genel / Modül Bazlı)
        self.tabs.addTab(self._build_tab_modul_yetkileri(), "Modül Yetkileri")

        # Sekme 3: Cari Tip Yetkileri
        self.tabs.addTab(self._build_tab_cari_yetkileri(), "Cari Kart Yetkileri")

        # Sekme 4: Kasa Yetkileri
        self.tabs.addTab(self._build_tab_kasa_yetkileri(), "Kasa Yetkileri")

        # Sekme 5: Banka Yetkileri
        self.tabs.addTab(self._build_tab_banka_yetkileri(), "Banka Yetkileri")

        vb.addWidget(self.tabs, 1)
        return w

    # --- SEKME 1: FİRMA YASAKLAMA & GÖRÜNTÜLEME ---
    def _build_tab_firma_yetkisi(self) -> QtWidgets.QWidget:
        w = QtWidgets.QWidget()
        vb = QtWidgets.QVBoxLayout(w)
        vb.setContentsMargins(8, 8, 8, 8)
        vb.setSpacing(6)

        info = QtWidgets.QLabel(
            "Seçili kullanıcının sistemde görebileceği ve <b>giriş yapamayacağı</b> firmaları yönetin.<br/>"
            "Sol tablodan firmaları seçip <b>'Ekle ➔'</b> butonu ile yasaklı listeye aktarabilirsiniz."
        )
        info.setTextFormat(QtCore.Qt.RichText)
        info.setStyleSheet("color: #475569; font-size: 11px;")
        vb.addWidget(info)

        hl = QtWidgets.QHBoxLayout()
        # İzinli Firmalar
        vb_izinli = QtWidgets.QVBoxLayout()
        lbl_iz = QtWidgets.QLabel("Firma Tanıtıcı Adları (Kayıtlı Firmalar):")
        lbl_iz.setStyleSheet("font-weight: bold; color: #1E293B; font-size: 11px;")
        vb_izinli.addWidget(lbl_iz)
        self.lst_tum_firmalar = QtWidgets.QListWidget()
        self.lst_tum_firmalar.setSelectionMode(QtWidgets.QAbstractItemView.ExtendedSelection)
        self.lst_tum_firmalar.setStyleSheet("font-size: 11px; padding: 4px;")
        vb_izinli.addWidget(self.lst_tum_firmalar)
        hl.addLayout(vb_izinli, 1)

        # Butonlar
        vb_btns = QtWidgets.QVBoxLayout()
        vb_btns.setSpacing(8)
        vb_btns.addStretch(1)
        btn_ekle = QtWidgets.QPushButton("Ekle ➔")
        btn_ekle.setStyleSheet("font-weight: bold; background: #DC2626; color: white; padding: 7px 12px; font-size: 11px; border-radius: 3px;")
        btn_ekle.clicked.connect(self._on_yasakli_firma_ekle)
        vb_btns.addWidget(btn_ekle)

        btn_cikar = QtWidgets.QPushButton("⬅ Çıkar")
        btn_cikar.setStyleSheet("font-weight: bold; background: #059669; color: white; padding: 7px 12px; font-size: 11px; border-radius: 3px;")
        btn_cikar.clicked.connect(self._on_yasakli_firma_cikar)
        vb_btns.addWidget(btn_cikar)

        btn_tum_sil = QtWidgets.QPushButton("Tümünü İzinli Yap")
        btn_tum_sil.setStyleSheet("font-size: 10.5px; padding: 5px 8px;")
        btn_tum_sil.clicked.connect(self._on_yasakli_tum_sil)
        vb_btns.addWidget(btn_tum_sil)
        vb_btns.addStretch(1)
        hl.addLayout(vb_btns)

        # Yasaklı Firmalar
        vb_yasak = QtWidgets.QVBoxLayout()
        lbl_yk = QtWidgets.QLabel("Kullanıcının Giriş Yapamayacağı Firmalar:")
        lbl_yk.setStyleSheet("font-weight: bold; color: #991B1B; font-size: 11px;")
        vb_yasak.addWidget(lbl_yk)
        self.lst_yasakli_firmalar = QtWidgets.QListWidget()
        self.lst_yasakli_firmalar.setSelectionMode(QtWidgets.QAbstractItemView.ExtendedSelection)
        self.lst_yasakli_firmalar.setStyleSheet("background: #FEF2F2; color: #991B1B; font-weight: bold; font-size: 11px; padding: 4px;")
        vb_yasak.addWidget(self.lst_yasakli_firmalar)
        hl.addLayout(vb_yasak, 1)

        vb.addLayout(hl, 1)
        return w

    # --- SEKME 2: MODÜL YETKİLERİ ---
    def _build_tab_modul_yetkileri(self) -> QtWidgets.QWidget:
        w = QtWidgets.QWidget()
        vb = QtWidgets.QVBoxLayout(w)
        vb.setContentsMargins(8, 8, 8, 8)
        vb.setSpacing(8)

        # Hızlı Genel Yetki Bloğu
        top_grp = QtWidgets.QGroupBox("Genel Yetki Tanımları")
        top_grp.setStyleSheet("QGroupBox { font-weight: bold; color: #1E293B; }")
        t_hl = QtWidgets.QHBoxLayout(top_grp)
        t_hl.addWidget(QtWidgets.QLabel("Toplu Yetki Şablonu:"))

        self.cmb_toplu_yetki = QtWidgets.QComboBox()
        self.cmb_toplu_yetki.addItems([
            "TAM YETKİ (İnceleme, Yeni Kayıt, Değiştirme, Silme)",
            "KAYIT YETKİSİ (İnceleme, Yeni Kayıt)",
            "SADECE GÖRÜNTÜLEME (Salt Okunur)",
            "GİRİŞ ENGELLİ (Modüllere Giriş Yasak)",
        ])
        t_hl.addWidget(self.cmb_toplu_yetki, 1)

        btn_toplu_uygula = QtWidgets.QPushButton("Tüm Modüllere Uygula")
        btn_toplu_uygula.setStyleSheet("background: #16324F; color: white; font-weight: bold; padding: 5px 12px;")
        btn_toplu_uygula.clicked.connect(self._on_toplu_modul_yetkisi_uygula)
        t_hl.addWidget(btn_toplu_uygula)
        vb.addWidget(top_grp)

        # Tablo: Modüller ve Yetki Seviyeleri
        self.tbl_moduller = QtWidgets.QTableWidget(0, 4)
        self.tbl_moduller.setHorizontalHeaderLabels(["Modül Adı", "İşlem Türü", "Yetki Seviyesi", "Durum"])
        self.tbl_moduller.horizontalHeader().setSectionResizeMode(0, QtWidgets.QHeaderView.Stretch)
        self.tbl_moduller.horizontalHeader().setSectionResizeMode(2, QtWidgets.QHeaderView.ResizeToContents)
        self.tbl_moduller.setStyleSheet("font-size: 11px;")
        vb.addWidget(self.tbl_moduller, 1)

        return w

    # --- SEKME 3: CARİ YETKİLERİ ---
    def _build_tab_cari_yetkileri(self) -> QtWidgets.QWidget:
        w = QtWidgets.QWidget()
        vb = QtWidgets.QVBoxLayout(w)
        vb.setContentsMargins(8, 8, 8, 8)
        vb.setSpacing(8)

        info = QtWidgets.QLabel(
            "Cari modülündeki carilerden sadece işaretlenen türleri kullanıcının görmesine izin verilir.<br/>"
            "Örneğin: <b>Personel carilerinin</b> maaş gizliliği için işareti kaldırılabilir."
        )
        info.setTextFormat(QtCore.Qt.RichText)
        info.setStyleSheet("color: #475569; font-size: 11px;")
        vb.addWidget(info)

        self.tbl_cari_yetki = QtWidgets.QTableWidget(0, 3)
        self.tbl_cari_yetki.setHorizontalHeaderLabels(["Cari Kart Tipi", "Açıklama", "Görüntüleme İzni [E/H]"])
        self.tbl_cari_yetki.horizontalHeader().setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
        self.tbl_cari_yetki.setStyleSheet("font-size: 11px;")
        vb.addWidget(self.tbl_cari_yetki, 1)
        return w

    # --- SEKME 4: KASA YETKİLERİ ---
    def _build_tab_kasa_yetkileri(self) -> QtWidgets.QWidget:
        w = QtWidgets.QWidget()
        vb = QtWidgets.QVBoxLayout(w)
        vb.setContentsMargins(8, 8, 8, 8)
        vb.setSpacing(8)

        info = QtWidgets.QLabel(
            "Seçili firma altındaki tanımlı kasa kartları listelenir.<br/>"
            "Kullanıcının görmesini istemediğiniz kasaların izin kutusundaki işareti kaldırın (H)."
        )
        info.setTextFormat(QtCore.Qt.RichText)
        info.setStyleSheet("color: #475569; font-size: 11px;")
        vb.addWidget(info)

        self.tbl_kasa_yetki = QtWidgets.QTableWidget(0, 4)
        self.tbl_kasa_yetki.setHorizontalHeaderLabels(["Kasa Kodu", "Kasa Adı", "Şube", "Görüntüleme İzni"])
        self.tbl_kasa_yetki.horizontalHeader().setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
        self.tbl_kasa_yetki.setStyleSheet("font-size: 11px;")
        vb.addWidget(self.tbl_kasa_yetki, 1)
        return w

    # --- SEKME 5: BANKA YETKİLERİ ---
    def _build_tab_banka_yetkileri(self) -> QtWidgets.QWidget:
        w = QtWidgets.QWidget()
        vb = QtWidgets.QVBoxLayout(w)
        vb.setContentsMargins(8, 8, 8, 8)
        vb.setSpacing(8)

        info = QtWidgets.QLabel(
            "Seçili firmanın banka hesap kartları listelenir.<br/>"
            "Kullanıcının görmesini istemediğiniz banka/mevduat kartlarının iznini kaldırın (H)."
        )
        info.setTextFormat(QtCore.Qt.RichText)
        info.setStyleSheet("color: #475569; font-size: 11px;")
        vb.addWidget(info)

        self.tbl_banka_yetki = QtWidgets.QTableWidget(0, 4)
        self.tbl_banka_yetki.setHorizontalHeaderLabels(["Hesap No / Kod", "Banka Adı & Şube", "IBAN", "Görüntüleme İzni"])
        self.tbl_banka_yetki.horizontalHeader().setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
        self.tbl_banka_yetki.setStyleSheet("font-size: 11px;")
        vb.addWidget(self.tbl_banka_yetki, 1)
        return w

    # ------------------------------------------------------------------
    # VERİ YÜKLEME VE YÖNETİM METODLARI
    # ------------------------------------------------------------------
    def refresh_all(self) -> None:
        self.refresh_kullanicilar()
        self.refresh_firmalar_combo()
        self.load_user_details()

    def refresh_firmalar_combo(self) -> None:
        self.cmb_hedef_firma.blockSignals(True)
        self.cmb_hedef_firma.clear()
        firmalar = self.repo.list_firmalar()
        sel_idx = 0
        for i, f in enumerate(firmalar):
            self.cmb_hedef_firma.addItem(f"{f['kisa_kod']} - {f['unvan']}", int(f["id"]))
            if int(f["id"]) == self.aktif_firma_id:
                sel_idx = i
        self.cmb_hedef_firma.setCurrentIndex(sel_idx)
        self.cmb_hedef_firma.blockSignals(False)

    def refresh_kullanicilar(self) -> None:
        users = self.repo.list_kullanicilar()
        self.tbl_users.setRowCount(len(users))
        secilecek = 0
        for i, u in enumerate(users):
            if u["kullanici_kodu"] == self.secili_kullanici_kodu:
                secilecek = i
            c0 = QtWidgets.QTableWidgetItem(u["kullanici_kodu"])
            c0.setFont(QtGui.QFont("DejaVu Sans", 9, QtGui.QFont.Bold))
            if u["kullanici_kodu"] == "SERVER":
                c0.setForeground(QtGui.QBrush(QtGui.QColor("#DC2626")))
            c1 = QtWidgets.QTableWidgetItem(u["kullanici_adi"])
            c2 = QtWidgets.QTableWidgetItem(u["rol"])
            self.tbl_users.setItem(i, 0, c0)
            self.tbl_users.setItem(i, 1, c1)
            self.tbl_users.setItem(i, 2, c2)

        if users:
            self.tbl_users.selectRow(secilecek)
            self._on_user_selection_changed()

    def _on_user_selection_changed(self) -> None:
        r = self.tbl_users.currentRow()
        if r < 0:
            return
        kod = self.tbl_users.item(r, 0).text()
        self.secili_kullanici_kodu = kod
        self.load_user_details()

    def load_user_details(self) -> None:
        kod = self.secili_kullanici_kodu
        u = self.repo.get_kullanici(kod)
        if not u:
            return

        is_server = (kod.upper() == "SERVER")
        self.txt_kullanici_kodu.setText(u["kullanici_kodu"])
        self.txt_kullanici_kodu.setEnabled(not is_server)
        self.txt_kullanici_adi.setText(u["kullanici_adi"])
        self.txt_kullanici_sifre.clear()
        self.cmb_rol.setCurrentText(u.get("rol", "KULLANICI"))
        self.cmb_rol.setEnabled(not is_server)
        self.txt_varsayilan_sube.setText(u.get("varsayilan_sube", "") or "")
        self.txt_varsayilan_depo.setText(u.get("varsayilan_depo", "") or "")

        self.chk_stok_tutari.setChecked(bool(u.get("stok_tutari_gorunmesin", 0)))
        self.chk_sadece_kendi.setChecked(bool(u.get("sadece_kendi_evraklari", 0)))
        self.chk_giriste_bos.setChecked(bool(u.get("giriste_liste_bos", 0)))

        self.load_firma_yasaklari()
        self.load_modul_yetkileri()
        self.load_cari_yetkileri()
        self.load_kasa_yetkileri()
        self.load_banka_yetkileri()

    def _get_current_fid(self) -> int:
        return int(self.cmb_hedef_firma.currentData() or self.aktif_firma_id)

    # --- FİRMA YASAKLARI YÜKLEME ---
    def load_firma_yasaklari(self) -> None:
        kod = self.secili_kullanici_kodu
        all_firmas = self.repo.list_firmalar()
        yasakli_ids = set(self.repo.list_kullanici_yasakli_firmalar(kod))

        self.lst_tum_firmalar.clear()
        self.lst_yasakli_firmalar.clear()

        for f in all_firmas:
            fid = int(f["id"])
            item = QtWidgets.QListWidgetItem(f"{f['kisa_kod']} - {f['unvan']}")
            item.setData(QtCore.Qt.UserRole, fid)
            if fid in yasakli_ids:
                self.lst_yasakli_firmalar.addItem(item)
            else:
                self.lst_tum_firmalar.addItem(item)

    def _on_yasakli_firma_ekle(self) -> None:
        if self.secili_kullanici_kodu == "SERVER":
            QtWidgets.QMessageBox.warning(self, "Uyarı", "SERVER yöneticisi için firma engeli uygulanamaz.")
            return
        items = self.lst_tum_firmalar.selectedItems()
        if not items:
            return
        cur_yasaklar = set(self.repo.list_kullanici_yasakli_firmalar(self.secili_kullanici_kodu))
        for it in items:
            cur_yasaklar.add(int(it.data(QtCore.Qt.UserRole)))
        self.repo.set_kullanici_yasakli_firmalar(self.secili_kullanici_kodu, list(cur_yasaklar))
        self.load_firma_yasaklari()

    def _on_yasakli_firma_cikar(self) -> None:
        items = self.lst_yasakli_firmalar.selectedItems()
        if not items:
            return
        cur_yasaklar = set(self.repo.list_kullanici_yasakli_firmalar(self.secili_kullanici_kodu))
        for it in items:
            cur_yasaklar.discard(int(it.data(QtCore.Qt.UserRole)))
        self.repo.set_kullanici_yasakli_firmalar(self.secili_kullanici_kodu, list(cur_yasaklar))
        self.load_firma_yasaklari()

    def _on_yasakli_tum_sil(self) -> None:
        self.repo.set_kullanici_yasakli_firmalar(self.secili_kullanici_kodu, [])
        self.load_firma_yasaklari()

    # --- MODÜL YETKİLERİ YÜKLEME ---
    def load_modul_yetkileri(self) -> None:
        kod = self.secili_kullanici_kodu
        fid = self._get_current_fid()

        modul_tanimlari = [
            ("firma_bilgileri", "Firma Bilgileri & Tanımlamaları"),
            ("cari", "Cari Hesaplar & Müşteri-Satıcı Modülü"),
            ("stok", "Stok İşlemleri & Envanter"),
            ("fatura", "Fatura İşlemleri (Alış / Satış / e-Arşiv)"),
            ("irsaliye", "İrsaliye ve Sipariş Yönetimi"),
            ("kasa", "Kasa İşlemleri & Günlük Kasa Defteri"),
            ("banka", "Banka İşlemleri & POS"),
            ("cek_senet", "Çek - Senet Portföyü"),
            ("gelir_gider", "Hızlı Gelir / Gider Fişleri"),
            ("gider_pusulasi", "Gider Pusulası [VUK 234]"),
            ("mustahsil", "Müstahsil Makbuzu [VUK 235]"),
            ("earsiv", "e-Arşiv & GİB e-Belge Entegrasyonu"),
            ("demirbas", "Sabit Kıymet ve Demirbaş Modülü"),
            ("genel_muhasebe", "Genel Muhasebe (Fişler, Mizan, Bilanço)"),
            ("isletme_defteri", "İşletme Defteri (Gelir-Gider, DBS)"),
            ("personel_bordro", "Personel & Bordro Tahakkuku"),
            ("beyannameler", "Beyannameler ve Resmi Raporlar"),
        ]

        self.tbl_moduller.setRowCount(len(modul_tanimlari))
        for i, (mkey, mbaslik) in enumerate(modul_tanimlari):
            can_access = self.repo.can_kullanici_access_module(kod, mkey, firma_id=fid)
            it_ad = QtWidgets.QTableWidgetItem(mbaslik)
            it_ad.setData(QtCore.Qt.UserRole, mkey)

            it_tur = QtWidgets.QTableWidgetItem("Tüm İşlemler (Genel)")

            cmb = QtWidgets.QComboBox()
            cmb.addItems(["TAM", "KAYIT", "GORUNTULEME", "ENGELLE"])
            # Mevcut durumu seç
            if not can_access:
                cmb.setCurrentText("ENGELLE")
            else:
                cmb.setCurrentText("TAM")
            cmb.currentIndexChanged.connect(lambda _idx, k=mkey, c=cmb: self._on_modul_yetki_changed(k, c.currentText()))

            it_durum = QtWidgets.QTableWidgetItem("İzin Verildi" if can_access else "Giriş Engellendi")
            it_durum.setForeground(QtGui.QBrush(QtGui.QColor("#059669" if can_access else "#DC2626")))
            it_durum.setFont(QtGui.QFont("DejaVu Sans", 9, QtGui.QFont.Bold))

            self.tbl_moduller.setItem(i, 0, it_ad)
            self.tbl_moduller.setItem(i, 1, it_tur)
            self.tbl_moduller.setCellWidget(i, 2, cmb)
            self.tbl_moduller.setItem(i, 3, it_durum)

    def _on_modul_yetki_changed(self, modul_key: str, yetki: str) -> None:
        fid = self._get_current_fid()
        self.repo.set_kullanici_modul_yetkisi(
            self.secili_kullanici_kodu, modul_key, islem_turu="GENEL", yetki_seviyesi=yetki, firma_id=fid
        )

    def _on_toplu_modul_yetkisi_uygula(self) -> None:
        idx = self.cmb_toplu_yetki.currentIndex()
        yetki_map = {0: "TAM", 1: "KAYIT", 2: "GORUNTULEME", 3: "ENGELLE"}
        yetki = yetki_map.get(idx, "TAM")
        fid = self._get_current_fid()
        self.repo.apply_modul_yetkisi_to_all_modules(self.secili_kullanici_kodu, yetki, firma_id=fid)
        self.load_modul_yetkileri()
        QtWidgets.QMessageBox.information(
            self, "Yetkiler Güncellendi", f"'{self.secili_kullanici_kodu}' kullanıcısı için tüm modüllere '{yetki}' uygulandı."
        )

    # --- CARİ KART YETKİLERİ YÜKLEME ---
    def load_cari_yetkileri(self) -> None:
        kod = self.secili_kullanici_kodu
        fid = self._get_current_fid()
        yetkiler = self.repo.get_kullanici_cari_yetkileri(kod, fid)

        tipler = [
            ("MUSTERI", "Müşteri / Alıcı Carileri (120 Hesaplar)"),
            ("SATICI", "Tedarikçi / Satıcı Carileri (320 Hesaplar)"),
            ("PERSONEL", "Personel Özlük / Maaş Carileri (335 Hesaplar - Özel Gizlilik)"),
            ("ORTAK", "Şirket Ortakları ve İştirakler (131 / 331 Hesaplar)"),
            ("DIGER", "Diğer Çeşitli Alıcı / Satıcı Carileri"),
        ]
        self.tbl_cari_yetki.setRowCount(len(tipler))
        for i, (ctip, cdesc) in enumerate(tipler):
            it_tip = QtWidgets.QTableWidgetItem(ctip)
            it_tip.setFont(QtGui.QFont("DejaVu Sans", 9, QtGui.QFont.Bold))
            it_desc = QtWidgets.QTableWidgetItem(cdesc)

            chk = QtWidgets.QCheckBox("Görüntüleme İzni Var")
            chk.setChecked(yetkiler.get(ctip, True))
            chk.stateChanged.connect(lambda state, t=ctip: self.repo.set_kullanici_cari_yetki(self.secili_kullanici_kodu, self._get_current_fid(), t, bool(state)))

            self.tbl_cari_yetki.setItem(i, 0, it_tip)
            self.tbl_cari_yetki.setItem(i, 1, it_desc)
            self.tbl_cari_yetki.setCellWidget(i, 2, chk)

    # --- KASA YETKİLERİ YÜKLEME ---
    def load_kasa_yetkileri(self) -> None:
        kod = self.secili_kullanici_kodu
        fid = self._get_current_fid()
        kasalar = self.repo.list_kasalar(fid)
        yetkiler = self.repo.get_kullanici_kasa_yetkileri(kod, fid)

        self.tbl_kasa_yetki.setRowCount(len(kasalar))
        for i, k in enumerate(kasalar):
            kid = int(k["id"])
            c0 = QtWidgets.QTableWidgetItem(k.get("kasa_kodu", ""))
            c1 = QtWidgets.QTableWidgetItem(k.get("kasa_adi", ""))
            c2 = QtWidgets.QTableWidgetItem(k.get("sube", "Merkez") or "Merkez")

            chk = QtWidgets.QCheckBox("İzinli (E)")
            chk.setChecked(yetkiler.get(kid, True))
            chk.stateChanged.connect(lambda state, kid=kid: self.repo.set_kullanici_kasa_yetki(self.secili_kullanici_kodu, self._get_current_fid(), kid, bool(state)))

            self.tbl_kasa_yetki.setItem(i, 0, c0)
            self.tbl_kasa_yetki.setItem(i, 1, c1)
            self.tbl_kasa_yetki.setItem(i, 2, c2)
            self.tbl_kasa_yetki.setCellWidget(i, 3, chk)

    # --- BANKA YETKİLERİ YÜKLEME ---
    def load_banka_yetkileri(self) -> None:
        kod = self.secili_kullanici_kodu
        fid = self._get_current_fid()
        bankalar = self.repo.list_bankalar(fid)
        yetkiler = self.repo.get_kullanici_banka_yetkileri(kod, fid)

        self.tbl_banka_yetki.setRowCount(len(bankalar))
        for i, b in enumerate(bankalar):
            bid = int(b["id"])
            c0 = QtWidgets.QTableWidgetItem(b.get("hesap_no", "") or b.get("hesap_kodu", ""))
            c1 = QtWidgets.QTableWidgetItem(f"{b.get('banka_adi', '')} ({b.get('sube', '')})")
            c2 = QtWidgets.QTableWidgetItem(b.get("iban", "") or "-")

            chk = QtWidgets.QCheckBox("İzinli (E)")
            chk.setChecked(yetkiler.get(bid, True))
            chk.stateChanged.connect(lambda state, bid=bid: self.repo.set_kullanici_banka_yetki(self.secili_kullanici_kodu, self._get_current_fid(), bid, bool(state)))

            self.tbl_banka_yetki.setItem(i, 0, c0)
            self.tbl_banka_yetki.setItem(i, 1, c1)
            self.tbl_banka_yetki.setItem(i, 2, c2)
            self.tbl_banka_yetki.setCellWidget(i, 3, chk)

    def _on_hedef_firma_changed(self) -> None:
        self.load_modul_yetkileri()
        self.load_cari_yetkileri()
        self.load_kasa_yetkileri()
        self.load_banka_yetkileri()

    def _on_tum_firmalara_uygula(self) -> None:
        ans = QtWidgets.QMessageBox.question(
            self,
            "Tüm Firmalara Uygula",
            f"Seçili '{self.secili_kullanici_kodu}' kullanıcısının yetki ayarları kayıtlı TÜM firmalara kopyalansın mı?",
        )
        if ans == QtWidgets.QMessageBox.Yes:
            # Genel seviyede kaydet (firma_id=None)
            self.repo.apply_modul_yetkisi_to_all_modules(self.secili_kullanici_kodu, "TAM", firma_id=None)
            QtWidgets.QMessageBox.information(self, "Bilgi", "Yetkiler tüm firmalara başarıyla uygulandı.")

    # ------------------------------------------------------------------
    # KULLANICI EKLEME, SİLME VE KAYDETME
    # ------------------------------------------------------------------
    def _on_yeni_kullanici(self) -> None:
        kod, ok = QtWidgets.QInputDialog.getText(self, "Yeni Kullanıcı", "Kullanıcı Kodu (Örn: MUHASEBE1, SATIS):")
        if not ok or not kod.strip():
            return
        kod = kod.strip().upper()
        if self.repo.get_kullanici(kod):
            QtWidgets.QMessageBox.warning(self, "Uyarı", f"'{kod}' kullanıcısı zaten mevcut.")
            return

        self.repo.upsert_kullanici(
            kullanici_kodu=kod,
            kullanici_adi=kod,
            sifre="",
            rol="KULLANICI",
        )
        self.secili_kullanici_kodu = kod
        self.refresh_kullanicilar()

    def _on_sil_kullanici(self) -> None:
        kod = self.secili_kullanici_kodu
        if kod == "SERVER":
            QtWidgets.QMessageBox.warning(self, "Yetki Hatası", "SERVER ana yönetici hesabı silinemez.")
            return
        ans = QtWidgets.QMessageBox.question(
            self, "Kullanıcıyı Sil", f"'{kod}' kullanıcısını ve tüm yetki tanımlarını silmek istediğinize emin misiniz?"
        )
        if ans == QtWidgets.QMessageBox.Yes:
            self.repo.delete_kullanici(kod)
            self.secili_kullanici_kodu = "SERVER"
            self.refresh_kullanicilar()

    def _save_current_user_profile(self) -> None:
        kod = self.txt_kullanici_kodu.text().strip().upper()
        if not kod:
            QtWidgets.QMessageBox.warning(self, "Hata", "Kullanıcı kodu boş olamaz.")
            return
        ad = self.txt_kullanici_adi.text().strip() or kod
        sifre = self.txt_kullanici_sifre.text().strip()
        rol = self.cmb_rol.currentText()

        self.repo.upsert_kullanici(
            kullanici_kodu=kod,
            kullanici_adi=ad,
            sifre=sifre,
            rol=rol,
            varsayilan_sube=self.txt_varsayilan_sube.text().strip(),
            varsayilan_depo=self.txt_varsayilan_depo.text().strip(),
            stok_tutari_gorunmesin=1 if self.chk_stok_tutari.isChecked() else 0,
            sadece_kendi_evraklari=1 if self.chk_sadece_kendi.isChecked() else 0,
            giriste_liste_bos=1 if self.chk_giriste_bos.isChecked() else 0,
        )

        QtWidgets.QMessageBox.information(
            self,
            "Başarılı",
            f"'{kod}' kullanıcısının kimlik ve yetki ayarları başarıyla kaydedildi.",
        )
        self.yetkiler_degisti.emit()
        self.refresh_kullanicilar()


class TicariAyarlarWidget(QtWidgets.QWidget):
    """Zirve Ticari / Finansman standartlarında 'Ticari Ayarları' Modülü.

    Yetkiler [F5], Yazıcı Tanımları, Evrak Numaratörleri, Şube / Departman Ayarları içerir.
    """

    def __init__(self, repo: Repository, firma_id: int, close_cb: Callable[[], None], parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.close_cb = close_cb

        from zirvepardus.ui.erp_adapter import get_active_erp_profile
        from zirvepardus.ui.zirve_classic_theme import ZIRVE_CLASSIC_PAGE_CSS, zirve_metal_btn

        self._is_klasik = get_active_erp_profile(parent) == "KLASIK"
        if self._is_klasik:
            self.setStyleSheet(ZIRVE_CLASSIC_PAGE_CSS)

        vbox = QtWidgets.QVBoxLayout(self)
        vbox.setContentsMargins(10, 8, 10, 8)
        vbox.setSpacing(8)

        # Üst Araç Çubuğu
        if self._is_klasik:
            z_top = QtWidgets.QHBoxLayout()
            z_top.setSpacing(5)
            self.zb_yetki = zirve_metal_btn("Kullanıcı Yetkileri (F5)", min_h=24, primary_blue=True)
            self.zb_depo = zirve_metal_btn("Şube / Depo Yönetimi", min_h=24)
            self.zb_satici = zirve_metal_btn("Satıcı / Plasiyer", min_h=24)
            self.zb_seri = zirve_metal_btn("Seri No / Lot Takibi", min_h=24)
            self.zb_pos = zirve_metal_btn("Hızlı Satış (POS)", min_h=24)
            self.zb_kapat = zirve_metal_btn("Kapat (Esc)", text_color="#8B0000", min_h=24)

            self.zb_yetki.clicked.connect(self.open_yetkiler_dialog)
            self.zb_kapat.clicked.connect(self.close_cb)
            for zb in (self.zb_yetki, self.zb_depo, self.zb_satici, self.zb_seri, self.zb_pos, self.zb_kapat):
                z_top.addWidget(zb, 1)
            vbox.addLayout(z_top)
        else:
            top_bar = QtWidgets.QFrame()
            top_bar.setStyleSheet("background: #0F2942; border-radius: 4px; padding: 6px;")
            thl = QtWidgets.QHBoxLayout(top_bar)
            thl.setContentsMargins(12, 6, 12, 6)

            lbl_head = QtWidgets.QLabel("⚙️ TİCARİ AYARLAR VE SİSTEM YÖNETİMİ")
            lbl_head.setStyleSheet("color: #FFFFFF; font-size: 13px; font-weight: bold;")
            thl.addWidget(lbl_head)
            thl.addStretch(1)

            btn_yetkiler = QtWidgets.QPushButton("Yetkiler (F5)")
            btn_yetkiler.setStyleSheet("""
                QPushButton {
                    background: #E09F3E;
                    color: #0F2942;
                    font-weight: bold;
                    padding: 6px 16px;
                    border-radius: 3px;
                    font-size: 11px;
                }
                QPushButton:hover { background: #F59E0B; }
            """)
            btn_yetkiler.clicked.connect(self.open_yetkiler_dialog)
            thl.addWidget(btn_yetkiler)

            btn_kapat = QtWidgets.QPushButton("Kapat [Esc]")
            btn_kapat.setStyleSheet("padding: 6px 12px; font-size: 11px;")
            btn_kapat.clicked.connect(self.close_cb)
            thl.addWidget(btn_kapat)

            vbox.addWidget(top_bar)

        # Ana Gövde: Kart Gridleri
        grid = QtWidgets.QGridLayout()
        grid.setSpacing(14)

        # 1. Kart: Kullanıcı ve Yetki İşlemleri
        card_yetki = self._build_action_card(
            "🔑 Kullanıcı ve Yetki İşlemleri [F5]",
            "Kullanıcı tanımlama, şifre belirleme, firma görüntüleme engelleri,\n"
            "modül kısıtlamaları, kasa/banka/cari kart yetkilendirmeleri.",
            "Yetkiler Ekranını Aç [F5]",
            self.open_yetkiler_dialog,
            header_color="#1E3A8A",
        )
        grid.addWidget(card_yetki, 0, 0)

        # 2. Kart: Şube & Depo Tanımları
        def _open_depolar():
            from zirvepardus.ui.cari_stok import ZirveDepoYonetimiDialog
            ZirveDepoYonetimiDialog(self.repo, self.firma_id, parent=self).exec_()

        card_depo = self._build_action_card(
            "🏢 Şube ve Depo Yönetimi",
            "Ticari işlemler için şube ve depo kartları tanımlayın,\n"
            "kullanıcıların sadece kendi deposunda işlem yapmasını sağlayın.",
            "Depo Yönetimini Aç",
            _open_depolar,
            header_color="#065F46",
        )
        grid.addWidget(card_depo, 0, 1)

        # 3. Kart: Satıcı ve Plasiyer Tanımları
        def _open_saticilar():
            from zirvepardus.ui.main_window import ZirveSaticiYonetimiDialog
            ZirveSaticiYonetimiDialog(self.repo, self.firma_id, parent=self).exec_()

        card_satici = self._build_action_card(
            "👔 Satıcı / Plasiyer Yönetimi",
            "Fatura ve siparişlerde satış elemanı seçimi, prim katsayıları\n"
            "ve plasiyer performans raporları.",
            "Satıcı Tanımlarını Aç",
            _open_saticilar,
            header_color="#7C2D12",
        )
        grid.addWidget(card_satici, 1, 0)

        # 4. Kart: Seri No & Lot Takip Ayarları
        def _open_serino():
            from zirvepardus.ui.cari_stok import ZirveSeriNoTakipDialog
            ZirveSeriNoTakipDialog(self.repo, self.firma_id, parent=self).exec_()

        card_serino = self._build_action_card(
            "🏷️ Seri No ve Lot Detay Takip",
            "Garanti, son kullanma tarihi ve seri numaralı stokların\n"
            "giriş-çıkış hareket takibi ve durum yönetimi.",
            "Seri No Takibini Aç",
            _open_serino,
            header_color="#4C1D95",
        )
        grid.addWidget(card_serino, 1, 1)

        # 5. Kart: Pardus Hızlı Satış (TurkuazPOS) Entegrasyonu
        def _open_pos_entegrasyon():
            from zirvepardus.ui.pos_entegrasyon_dialog import PosEntegrasyonDialog
            profil = getattr(self.parent(), "arayuz_profili", "KLASIK") if self.parent() else "KLASIK"
            PosEntegrasyonDialog(self.repo, self.firma_id, parent=self, profil_kodu=profil).exec_()

        card_pos = self._build_action_card(
            "🛒 Pardus Hızlı Satış (TurkuazPOS) Entegrasyonu",
            "Market/Mağaza POS kasasıyla çift yönlü canlı senkronizasyon,\n"
            "çevrimdışı satış desteği, otomatik perakende faturalandırma.",
            "Hızlı Satış Entegrasyonunu Yönet",
            _open_pos_entegrasyon,
            header_color="#0F766E",
        )
        grid.addWidget(card_pos, 2, 0, 1, 2)

        if self._is_klasik:
            self.zb_depo.clicked.connect(_open_depolar)
            self.zb_satici.clicked.connect(_open_saticilar)
            self.zb_seri.clicked.connect(_open_serino)
            self.zb_pos.clicked.connect(_open_pos_entegrasyon)

        vbox.addLayout(grid)
        vbox.addStretch(1)

        QtWidgets.QShortcut(QtGui.QKeySequence("F5"), self, activated=self.open_yetkiler_dialog)
        QtWidgets.QShortcut(QtGui.QKeySequence("Esc"), self, activated=self.close_cb)

    def _build_action_card(
        self, title: str, desc: str, btn_text: str, cb: Callable[[], None], header_color: str = "#1E293B"
    ) -> QtWidgets.QFrame:
        if getattr(self, "_is_klasik", False):
            from zirvepardus.ui.zirve_classic_theme import zirve_metal_btn

            clean_title = title
            for em in ("🔑 ", "🏢 ", "👔 ", "🏷️ ", "🛒 "):
                clean_title = clean_title.replace(em, "")
            f = QtWidgets.QGroupBox(clean_title)
            vb = QtWidgets.QVBoxLayout(f)
            vb.setContentsMargins(10, 12, 10, 10)
            vb.setSpacing(8)
            lbl_d = QtWidgets.QLabel(desc)
            lbl_d.setStyleSheet("color: #334155; font-size: 11px;")
            lbl_d.setWordWrap(True)
            vb.addWidget(lbl_d)
            vb.addStretch(1)
            btn = zirve_metal_btn(btn_text, min_h=24, primary_blue=(header_color == "#1E3A8A"))
            btn.clicked.connect(cb)
            vb.addWidget(btn)
            return f

        f = QtWidgets.QFrame()
        f.setStyleSheet("""
            QFrame {
                background: #FFFFFF;
                border: 1px solid #CBD5E1;
                border-radius: 6px;
            }
        """)
        vb = QtWidgets.QVBoxLayout(f)
        vb.setContentsMargins(14, 14, 14, 14)
        vb.setSpacing(10)

        lbl_t = QtWidgets.QLabel(title)
        lbl_t.setStyleSheet(f"font-size: 13px; font-weight: bold; color: {header_color};")
        vb.addWidget(lbl_t)

        lbl_d = QtWidgets.QLabel(desc)
        lbl_d.setStyleSheet("color: #475569; font-size: 11px; line-height: 1.4;")
        lbl_d.setWordWrap(True)
        vb.addWidget(lbl_d)

        vb.addStretch(1)

        btn = QtWidgets.QPushButton(btn_text)
        btn.setStyleSheet(f"""
            QPushButton {{
                background: {header_color};
                color: #FFFFFF;
                font-weight: bold;
                font-size: 11px;
                padding: 7px 14px;
                border-radius: 4px;
            }}
            QPushButton:hover {{ opacity: 0.9; }}
        """)
        btn.clicked.connect(cb)
        vb.addWidget(btn)
        return f

    def open_yetkiler_dialog(self) -> None:
        """Kılavuz kuralı: Yetkiler sayfasına sadece server şifresi ile giriş yapılabilir."""
        auth_dlg = ServerSifreDogrulamaDialog(self.repo, parent=self)
        if auth_dlg.exec_() != QtWidgets.QDialog.Accepted:
            return

        dlg = KullaniciYetkileriDialog(self.repo, self.firma_id, parent=self)
        dlg.exec_()
