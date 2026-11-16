"""e-Dönüşüm ve Kamu Portalları Simülatörü Ana Penceresi.

GİB e-Beyanname, Dijital Vergi Dairesi, SGK İşveren Sistemi, Defter-Beyan Sistemi,
e-Defter ve e-Arşiv Fatura platformlarını tek merkezden yöneten modern eğitim arayüzü.
"""

from __future__ import annotations

from typing import Any

from PyQt5 import QtCore, QtGui, QtWidgets

from zirvepardus.db.repository import Repository
from zirvepardus.edonusum.models import EDonusumManager
from zirvepardus.edonusum.portal_dijital_vd import DijitalVergiDairesiWidget
from zirvepardus.edonusum.portal_earsiv import EArsivPortalWidget
from zirvepardus.edonusum.portal_ebeyanname import EBeyannamePortalWidget
from zirvepardus.edonusum.portal_edefter import EDefterPortalWidget
from zirvepardus.edonusum.portal_esgk import EsgkPortalWidget
from zirvepardus.edonusum.portal_defterbeyan import DefterBeyanPortalWidget


class EDonusumMainWindow(QtWidgets.QMainWindow):
    """e-Dönüşüm ve Kamu Portalları Simülatörü Ana Penceresi."""

    def __init__(
        self,
        repo: Repository,
        firma_id: int | None = None,
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.manager = EDonusumManager(self.repo)

        # Firma belirleme
        firmalar = self.repo.list_firmalar()
        if firma_id and any(f["id"] == firma_id for f in firmalar):
            self.firma_id = firma_id
        elif firmalar:
            self.firma_id = firmalar[0]["id"]
        else:
            self.firma_id = self.repo.create_firma("EGITIM", "Eğitim Ticaret A.Ş.", 2026, "BILANCO")

        self.manager.ensure_seed_data(self.firma_id)

        self.setWindowTitle("Pardus e-Dönüşüm ve Kamu Portalları Simülatörü — (GİB / SGK / Defter-Beyan / e-Defter)")
        self.resize(1280, 850)

        # Merkezi düzen
        central = QtWidgets.QWidget(self)
        self.setCentralWidget(central)
        main_layout = QtWidgets.QVBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # Üst Portal Seçim ve Firma Araç Çubuğu
        main_layout.addWidget(self._build_top_control_bar())

        # Yığıt Widget'ı (Portal Ekranları)
        self.stack = QtWidgets.QStackedWidget()
        self.portal_ebeyanname = EBeyannamePortalWidget(self.manager, self.firma_id, self)
        self.portal_dvd = DijitalVergiDairesiWidget(self.manager, self.firma_id, self)
        self.portal_esgk = EsgkPortalWidget(self.manager, self.firma_id, self)
        self.portal_dbs = DefterBeyanPortalWidget(self.manager, self.firma_id, self)
        self.portal_edefter = EDefterPortalWidget(self.manager, self.firma_id, self)
        self.portal_earsiv = EArsivPortalWidget(self.manager, self.firma_id, self)

        self.stack.addWidget(self.portal_ebeyanname)  # 0
        self.stack.addWidget(self.portal_dvd)         # 1
        self.stack.addWidget(self.portal_esgk)        # 2
        self.stack.addWidget(self.portal_dbs)         # 3
        self.stack.addWidget(self.portal_edefter)     # 4
        self.stack.addWidget(self.portal_earsiv)      # 5

        main_layout.addWidget(self.stack, 1)

        # Durum Çubuğu
        self.statusBar().showMessage("e-Dönüşüm Simülatörü Hazır — Öğrenci Laboratuvarı Eğitim Modu Aktif")

    def _build_top_control_bar(self) -> QtWidgets.QWidget:
        bar = QtWidgets.QFrame()
        bar.setStyleSheet("background: #0F172A; color: #FFFFFF; border-bottom: 2px solid #334155;")
        vbox = QtWidgets.QVBoxLayout(bar)
        vbox.setContentsMargins(10, 8, 10, 8)
        vbox.setSpacing(6)

        # Üst Satır: Başlık, Firma Seçici ve Eğitim Düğmeleri
        row1 = QtWidgets.QHBoxLayout()

        brand = QtWidgets.QLabel("🌐 <b>e-DÖNÜŞÜM & KAMU PORTALLARI EĞİTİM SİMÜLATÖRÜ</b>")
        brand.setStyleSheet("font-size: 13px; color: #38BDF8; font-weight: bold;")
        row1.addWidget(brand)

        row1.addSpacing(15)
        row1.addWidget(QtWidgets.QLabel("Aktif Mükellef (Firma):"))

        self.cmb_firma = QtWidgets.QComboBox()
        self.cmb_firma.setStyleSheet(
            "background: #1E293B; color: #F8FAFC; padding: 4px 8px; border: 1px solid #475569; border-radius: 4px; min-width: 260px;"
        )
        self._refresh_firma_combo()
        self.cmb_firma.currentIndexChanged.connect(self._on_firma_changed)
        row1.addWidget(self.cmb_firma)

        row1.addStretch(1)

        btn_senaryo = QtWidgets.QPushButton("⚡ Örnek Senaryo Yükle")
        btn_senaryo.setStyleSheet("background: #0284C7; color: white; font-weight: bold; padding: 5px 12px; border-radius: 4px;")
        btn_senaryo.clicked.connect(self._load_sample_scenario)
        row1.addWidget(btn_senaryo)

        btn_rehber = QtWidgets.QPushButton("📖 Staj & Mevzuat Rehberi")
        btn_rehber.setStyleSheet("background: #059669; color: white; font-weight: bold; padding: 5px 12px; border-radius: 4px;")
        btn_rehber.clicked.connect(self._show_student_guide)
        row1.addWidget(btn_rehber)

        btn_sifirla = QtWidgets.QPushButton("🔄 Verileri Sıfırla")
        btn_sifirla.setStyleSheet("background: #DC2626; color: white; font-weight: bold; padding: 5px 12px; border-radius: 4px;")
        btn_sifirla.clicked.connect(self._reset_simulation_data)
        row1.addWidget(btn_sifirla)

        vbox.addLayout(row1)

        # Orta Satır: Portal Düğmeleri (Platform Seçimi)
        row2 = QtWidgets.QHBoxLayout()
        self.btn_group = QtWidgets.QButtonGroup(self)

        portallar = [
            ("🏛️ e-Beyanname (ebyn.gib.gov.tr)", 0, "#800000", "#D4AF37"),
            ("🔴 Dijital Vergi Dairesi (dijital.gib.gov.tr)", 1, "#0F294A", "#E30613"),
            ("🛡️ SGK İşveren Sistemi (uyg.sgk.gov.tr)", 2, "#003366", "#F59E0B"),
            ("📘 Defter-Beyan Sistemi (defterbeyan.gov.tr)", 3, "#1B365D", "#E65100"),
            ("📑 GİB e-Defter Portalı (edefter.gov.tr)", 4, "#004D40", "#00897B"),
            ("🧾 GİB e-Arşiv Fatura (earsivportal.efatura.gov.tr)", 5, "#8B0000", "#FFB300"),
        ]

        for text, idx, active_bg, border_accent in portallar:
            btn = QtWidgets.QPushButton(text)
            btn.setCheckable(True)
            btn.setStyleSheet(f"""
                QPushButton {{
                    background: #1E293B; color: #CBD5E1; font-weight: bold; font-size: 11px;
                    padding: 6px 12px; border-radius: 4px; border: 1px solid #334155;
                }}
                QPushButton:hover {{
                    background: #334155; color: #FFFFFF;
                }}
                QPushButton:checked {{
                    background: {active_bg}; color: #FFFFFF; border: 2px solid {border_accent}; font-weight: bold;
                }}
            """)
            if idx == 0:
                btn.setChecked(True)
            btn.clicked.connect(lambda _, i=idx: self.switch_portal(i))
            self.btn_group.addButton(btn, idx)
            row2.addWidget(btn)

        row2.addStretch(1)
        vbox.addLayout(row2)

        # Alt Satır: Gerçekçi Tarayıcı Adres Çubuğu (Browser Address Bar)
        row3 = QtWidgets.QHBoxLayout()
        row3.setSpacing(6)

        btn_back = QtWidgets.QPushButton("◀")
        btn_back.setFixedSize(28, 26)
        btn_back.setStyleSheet("background: #1E293B; color: #94A3B8; border: 1px solid #334155; border-radius: 3px;")
        row3.addWidget(btn_back)

        btn_fwd = QtWidgets.QPushButton("▶")
        btn_fwd.setFixedSize(28, 26)
        btn_fwd.setStyleSheet("background: #1E293B; color: #94A3B8; border: 1px solid #334155; border-radius: 3px;")
        row3.addWidget(btn_fwd)

        btn_reload = QtWidgets.QPushButton("🔄")
        btn_reload.setFixedSize(28, 26)
        btn_reload.setStyleSheet("background: #1E293B; color: #94A3B8; border: 1px solid #334155; border-radius: 3px;")
        btn_reload.clicked.connect(lambda: self._reload_active_portal())
        row3.addWidget(btn_reload)

        # Adres Çubuğu
        addr_box = QtWidgets.QFrame()
        addr_box.setStyleSheet("background: #020617; border: 1px solid #334155; border-radius: 14px; padding: 2px 10px;")
        addr_layout = QtWidgets.QHBoxLayout(addr_box)
        addr_layout.setContentsMargins(6, 2, 6, 2)
        addr_layout.setSpacing(6)

        lbl_lock = QtWidgets.QLabel("🔒")
        lbl_lock.setStyleSheet("color: #22C55E; font-size: 13px;")
        addr_layout.addWidget(lbl_lock)

        self.txt_url = QtWidgets.QLineEdit("https://ebyn.gib.gov.tr/")
        self.txt_url.setReadOnly(True)
        self.txt_url.setStyleSheet("background: transparent; color: #E2E8F0; font-family: monospace; font-size: 12px; border: none;")
        addr_layout.addWidget(self.txt_url, 1)

        lbl_cert = QtWidgets.QPushButton("🔒 T.C. Kamu SM EV SSL [Güvenli]")
        lbl_cert.setCursor(QtCore.Qt.PointingHandCursor)
        lbl_cert.setToolTip("Kamu Sertifikasyon Merkezi Nitelikli SSL/TLS Sertifikası Detayları")
        lbl_cert.setStyleSheet("""
            QPushButton {
                color: #22C55E; font-size: 10.5px; font-weight: bold; background: #0F172A;
                padding: 3px 8px; border: 1px solid #166534; border-radius: 4px;
            }
            QPushButton:hover {
                background: #14532D; color: #86EFAC;
            }
        """)
        lbl_cert.clicked.connect(self._show_certificate_details)
        addr_layout.addWidget(lbl_cert)

        row3.addWidget(addr_box, 1)

        vbox.addLayout(row3)
        return bar

    def _show_certificate_details(self) -> None:
        idx = self.stack.currentIndex()
        portal_hosts = [
            ("ebyn.gib.gov.tr", "T.C. Hazine ve Maliye Bakanlığı — Gelir İdaresi Başkanlığı", "GİB Elektronik Beyanname Gönderme Servisi"),
            ("dijital.gib.gov.tr", "T.C. Hazine ve Maliye Bakanlığı — Gelir İdaresi Başkanlığı", "Dijital Vergi Dairesi Sistemi"),
            ("uyg.sgk.gov.tr", "T.C. Sosyal Güvenlik Kurumu Başkanlığı", "e-Sigorta İşveren ve Tescil Sistemi"),
            ("defterbeyan.gov.tr", "T.C. Hazine ve Maliye Bakanlığı — Gelir İdaresi Başkanlığı", "Defter-Beyan Sistemi Üretim Ortamı"),
            ("edefter.gov.tr", "T.C. Hazine ve Maliye Bakanlığı — Gelir İdaresi Başkanlığı", "Elektronik Defter ve Berat Platformu"),
            ("earsivportal.efatura.gov.tr", "T.C. Hazine ve Maliye Bakanlığı — Gelir İdaresi Başkanlığı", "e-Arşiv Fatura Portalı (5.000 / 30.000 TL)"),
        ]
        host, org, unit = portal_hosts[idx] if idx < len(portal_hosts) else ("gib.gov.tr", "T.C. Hazine ve Maliye Bakanlığı", "Kamu Portalı")

        dlg = QtWidgets.QDialog(self)
        dlg.setWindowTitle(f"🔒 Güvenli Bağlantı ve Sertifika — {host}")
        dlg.resize(520, 420)
        vbox = QtWidgets.QVBoxLayout(dlg)

        info_box = QtWidgets.QFrame()
        info_box.setStyleSheet("background: #064E3B; border-radius: 6px; padding: 12px; color: #FFFFFF;")
        iv = QtWidgets.QVBoxLayout(info_box)
        t_icon = QtWidgets.QLabel("🛡️ <b>Bağlantı Güvenli ve Şifrelenmiş (TLS 1.3 / AES-256-GCM)</b>")
        t_icon.setStyleSheet("color: #6EE7B7; font-size: 12px;")
        iv.addWidget(t_icon)
        desc = QtWidgets.QLabel(
            f"Bu siteye ({host}) gönderdiğiniz e-Beyanname, e-İmza, şifre ve mükellef verileri "
            "üçüncü şahıslara karşı 256-bit SHA-384 nitelikli kamu anahtarı ile korunmaktadır."
        )
        desc.setWordWrap(True)
        desc.setStyleSheet("color: #D1FAE5; font-size: 11px;")
        iv.addWidget(desc)
        vbox.addWidget(info_box)

        # Sertifika Ağacı ve Ayrıntılar
        cert_group = QtWidgets.QGroupBox("T.C. Kamu Sertifikasyon Merkezi (Kamu SM) Nitelikli EV SSL")
        cert_group.setStyleSheet("font-weight: bold; color: #0F172A; margin-top: 8px;")
        fl = QtWidgets.QFormLayout(cert_group)
        fl.setSpacing(6)

        fl.addRow("Alan Adı (CN):", QtWidgets.QLabel(f"<b>{host}</b>"))
        fl.addRow("Kurum (O):", QtWidgets.QLabel(org))
        fl.addRow("Birim (OU):", QtWidgets.QLabel(unit))
        fl.addRow("Sertifika Veren (CA):", QtWidgets.QLabel("T.C. TÜBİTAK BİLGEM Kamu Sertifikasyon Merkezi Kök-4"))
        fl.addRow("Seri Numarası:", QtWidgets.QLabel("4B:92:EF:81:AA:29:40:11:7C:E0"))
        fl.addRow("Geçerlilik Başlangıcı:", QtWidgets.QLabel("01.01.2026 00:00:00 GMT"))
        fl.addRow("Geçerlilik Bitişi:", QtWidgets.QLabel("01.01.2027 23:59:59 GMT"))
        fl.addRow("İmza Algoritması:", QtWidgets.QLabel("SHA-384 with RSA Encryption (2048 Bit)"))
        fl.addRow("Durum Denetimi (OCSP):", QtWidgets.QLabel("✅ http://ocsp.kamusm.gov.tr (Geçerli / İptal Edilmemiş)"))

        vbox.addWidget(cert_group)

        btn_box = QtWidgets.QHBoxLayout()
        btn_box.addStretch(1)
        btn_close = QtWidgets.QPushButton("Kapat")
        btn_close.setStyleSheet("background: #0F172A; color: white; padding: 6px 18px; border-radius: 4px; font-weight: bold;")
        btn_close.clicked.connect(dlg.accept)
        btn_box.addWidget(btn_close)
        vbox.addLayout(btn_box)

        dlg.exec_()

    def _reload_active_portal(self) -> None:
        idx = self.stack.currentIndex()
        if idx == 0:
            self.portal_ebeyanname.refresh_all()
        elif idx == 1:
            self.portal_dvd.refresh_all()
        elif idx == 2:
            self.portal_esgk.refresh_all()
        elif idx == 3:
            self.portal_dbs.refresh_all()
        elif idx == 4:
            self.portal_edefter.refresh_all()
        elif idx == 5:
            self.portal_earsiv.refresh_all()
        self.statusBar().showMessage("Portal Sayfası Yenilendi")

    def _refresh_firma_combo(self) -> None:
        self.cmb_firma.blockSignals(True)
        self.cmb_firma.clear()
        firmalar = self.repo.list_firmalar()
        sel_idx = 0
        for i, f in enumerate(firmalar):
            self.cmb_firma.addItem(f"{f['kisa_kod']} — {f['unvan']}", f["id"])
            if f["id"] == self.firma_id:
                sel_idx = i
        self.cmb_firma.setCurrentIndex(sel_idx)
        self.cmb_firma.blockSignals(False)

    def _on_firma_changed(self, idx: int) -> None:
        f_id = self.cmb_firma.currentData()
        if f_id:
            self.firma_id = f_id
            self.manager.ensure_seed_data(self.firma_id)
            self.portal_ebeyanname.set_firma_id(self.firma_id)
            self.portal_dvd.set_firma_id(self.firma_id)
            self.portal_esgk.set_firma_id(self.firma_id)
            self.portal_dbs.set_firma_id(self.firma_id)
            self.portal_edefter.set_firma_id(self.firma_id)
            self.portal_earsiv.set_firma_id(self.firma_id)
            firma = self.repo.get_firma(self.firma_id) or {}
            self.statusBar().showMessage(f"Aktif Firma Değiştirildi: {firma.get('unvan')}")

    def switch_portal(self, index: int) -> None:
        self.stack.setCurrentIndex(index)
        portal_urls = [
            "https://ebyn.gib.gov.tr/",
            "https://dijital.gib.gov.tr/",
            "https://uyg.sgk.gov.tr/IsverenSistemi/",
            "https://defterbeyan.gov.tr/",
            "https://edefter.gov.tr/",
            "https://earsivportal.efatura.gov.tr/",
        ]
        portal_names = [
            "GİB e-Beyanname Portalı (ebyn.gib.gov.tr)",
            "GİB Dijital Vergi Dairesi (dijital.gib.gov.tr)",
            "SGK İşveren Sistemi (uyg.sgk.gov.tr)",
            "Defter-Beyan Sistemi (defterbeyan.gov.tr)",
            "GİB e-Defter ve Berat Portalı (edefter.gov.tr)",
            "GİB e-Arşiv Fatura Portalı (earsivportal.efatura.gov.tr)",
        ]
        if hasattr(self, "txt_url"):
            self.txt_url.setText(portal_urls[index])
        # Düğme durumunu eşle
        btn = self.btn_group.button(index)
        if btn and not btn.isChecked():
            btn.setChecked(True)
        self.statusBar().showMessage(f"Aktif Platform: {portal_names[index]}")


    def _load_sample_scenario(self) -> None:
        """Eğitim için zengin bir senaryo paketi yükler."""
        self.manager.ensure_seed_data(self.firma_id)
        self.portal_ebeyanname.refresh_all()
        self.portal_dvd.refresh_all()
        self.portal_esgk.refresh_all()
        self.portal_dbs.refresh_all()
        self.portal_edefter.refresh_all()
        self.portal_earsiv.refresh_all()

        QtWidgets.QMessageBox.information(
            self,
            "Örnek Senaryo Hazır",
            "Öğrencileriniz için örnek senaryo verileri yüklendi:\n\n"
            "1. e-Beyanname: Onay bekleyen KDV-1 ve tahakkuk fişleri\n"
            "2. Dijital Vergi Dairesi: 2 adet okunmamış e-Tebligat ve vergi borçları\n"
            "3. SGK Portalı: İşe giriş bildirgesi ve MUHSGK tahakkuku\n"
            "4. DBS & e-Defter: Hazır yevmiye ve berat kayıtları\n"
            "5. e-Arşiv: SMS onayı bekleyen taslak faturalar",
        )

    def _reset_simulation_data(self) -> None:
        res = QtWidgets.QMessageBox.question(
            self,
            "Simülasyon Verilerini Sıfırla",
            "Aktif firmanın e-Dönüşüm simülasyonundaki tüm tebligat, bildirge, beyanname ve "
            "fatura kayıtları sıfırlanacaktır. Devam etmek istiyor musunuz?",
        )
        if res == QtWidgets.QMessageBox.Yes:
            cur = self.repo.conn.cursor()
            cur.execute("DELETE FROM edonusum_ebeyanname_paketler WHERE firma_id = ?", (self.firma_id,))
            cur.execute("DELETE FROM edonusum_esgk_kayitlar WHERE firma_id = ?", (self.firma_id,))
            cur.execute("DELETE FROM edonusum_esgk_muhsgk_tahakkuk WHERE firma_id = ?", (self.firma_id,))
            cur.execute("DELETE FROM edonusum_dijital_vd_tebligat WHERE firma_id = ?", (self.firma_id,))
            cur.execute("DELETE FROM edonusum_dijital_vd_borclar WHERE firma_id = ?", (self.firma_id,))
            cur.execute("DELETE FROM edonusum_edefter_kayitlar WHERE firma_id = ?", (self.firma_id,))
            cur.execute("DELETE FROM edonusum_earsiv_faturalar WHERE firma_id = ?", (self.firma_id,))
            cur.execute("DELETE FROM edonusum_dbs_kayitlar WHERE firma_id = ?", (self.firma_id,))
            self.repo.conn.commit()

            self.manager.ensure_seed_data(self.firma_id)
            self.portal_ebeyanname.refresh_all()
            self.portal_dvd.refresh_all()
            self.portal_esgk.refresh_all()
            self.portal_dbs.refresh_all()
            self.portal_edefter.refresh_all()
            self.portal_earsiv.refresh_all()

            QtWidgets.QMessageBox.information(
                self, "Sıfırlama Tamamlandı", "Simülasyon temizlenerek başlangıç eğitim durumuna getirildi."
            )

    def _show_student_guide(self) -> None:
        dlg = QtWidgets.QDialog(self)
        dlg.setWindowTitle("MEB Muhasebe-Finansman / e-Dönüşüm Öğrenci ve Öğretmen Kılavuzu")
        dlg.resize(750, 550)
        v = QtWidgets.QVBoxLayout(dlg)

        guide_html = """
        <html>
        <head><meta charset="utf-8"><style>
        body { font-family: sans-serif; font-size: 11px; margin: 15px; color: #1E293B; line-height: 1.5; }
        h2 { color: #003366; border-bottom: 2px solid #003366; padding-bottom: 4px; }
        h3 { color: #B71C1C; margin-top: 15px; }
        ul { margin-top: 4px; padding-left: 20px; }
        li { margin-bottom: 5px; }
        .badge { background: #E2E8F0; padding: 2px 6px; border-radius: 3px; font-weight: bold; }
        </style></head>
        <body>
        <h2>🎓 TÜRKİYE e-DÖNÜŞÜM VE KAMU PLATFORMLARI EĞİTİM KILAVUZU</h2>
        <p>Bu simülatör, meslek liseleri ve üniversitelerde mali mühür ve resmi e-Devlet şifresi gerektirmeden,
        öğrencilerin tüm kamu portallarını birebir deneyimlemesi için tasarlanmıştır.</p>

        <h3>1. GİB e-Beyanname Portalı (ebyn.gib.gov.tr)</h3>
        <ul>
          <li><b>BDP Paketi Yükleme:</b> XML veya ZIP formatındaki beyanname paketleri sisteme yüklenir.</li>
          <li><b>Şematron Kontrolü:</b> Matrah tutarları ve vergi oranları doğruluk süzgecinden geçirilir. Hatalı paketler onaylanamaz.</li>
          <li><b>Özel Onay Türleri:</b> <span class="badge">DZT</span> (Düzeltme), <span class="badge">KSS</span> (Kanuni Süresinden Sonra) ve <span class="badge">PŞN</span> (Pişmanlık - VUK 371).</li>
          <li><b>Tahakkuk Fişi:</b> Barkodlu resmi tahakkuk çıktısı ödeme vadesini ve vergi borcunu kesinleştirir.</li>
        </ul>

        <h3>2. GİB Dijital Vergi Dairesi ve e-Tebligat (dijital.gib.gov.tr)</h3>
        <ul>
          <li><b>e-Tebligat (VUK 107/A):</b> Tebliğ evrakı ulaştığı tarihi takip eden <b>5. günün sonunda</b> tebliğ edilmiş sayılır.</li>
          <li><b>Borç ve Ödeme:</b> GİB Sanal POS ile kredi kartı üzerinden anında vergi tahsilat makbuzu alınır.</li>
          <li><b>Vergi Levhası:</b> Her yıl Mayıs ayı sonuna kadar barkodlu olarak onaylanıp işyerinde bulundurulmalıdır.</li>
        </ul>

        <h3>3. SGK İşveren Portalı (uyg.sgk.gov.tr)</h3>
        <ul>
          <li><b>İşe Giriş Bildirgesi (5510/8. Md):</b> Çalışmaya başlamadan en az <b>1 gün önce</b> verilmelidir. Aksi halde 1 asgari ücret İPC uygulanır.</li>
          <li><b>İşten Ayrılış Bildirgesi (5510/9. Md):</b> Ayrılış tarihinden itibaren <b>en geç 10 gün içinde</b> verilmelidir.</li>
          <li><b>MUHSGK:</b> %5 Hazine teşvik indirimi ve prim tahakkuk fişleri üretilir.</li>
        </ul>

        <h3>4. Defter-Beyan Sistemi (defterbeyan.gov.tr)</h3>
        <ul>
          <li>İşletme defteri ve serbest meslek kazanç defteri mükellefleri için BDP paketine gerek olmadan tek tuşla KDV1 ve MUHSGK beyannamesi oluşturulup onaylanır.</li>
        </ul>

        <h3>5. GİB e-Defter Portalı (edefter.gov.tr)</h3>
        <ul>
          <li>Yevmiye ve Kebir Defteri XML üretimi, Mali Mühür PIN doğrulaması, Berat paketleme, GİB'e yükleme ve GİB Onaylı Berat indirme adımları uygulanır.</li>
        </ul>
        </body></html>
        """

        browser = QtWidgets.QTextBrowser()
        browser.setHtml(guide_html)
        v.addWidget(browser, 1)

        btn_kapat = QtWidgets.QPushButton("Kılavuzu Kapat")
        btn_kapat.setStyleSheet("background: #003366; color: white; font-weight: bold; padding: 8px;")
        btn_kapat.clicked.connect(dlg.accept)
        v.addWidget(btn_kapat)

        if QtWidgets.QApplication.platformName() != "offscreen":
            dlg.exec_()
