"""e-Dönüşüm ve Kamu Portalları Simülatörü kapsamlı birim ve entegrasyon testleri."""

from datetime import date
from pathlib import Path
import tempfile
import unittest

from PyQt5 import QtCore, QtWidgets

from zirvepardus.db.repository import Repository
from zirvepardus.edonusum.main_window import EDonusumMainWindow
from zirvepardus.edonusum.models import EDonusumManager
from zirvepardus.edonusum.styles import (
    generate_gib_earsiv_fatura_html,
    generate_gib_tahakkuk_html,
    generate_gib_vergi_levhasi_html,
    generate_sgk_ise_giris_html,
    generate_sgk_isten_ayrilis_html,
)


class TestEDonusumSimulator(unittest.TestCase):
    """e-Dönüşüm simülatörü iş mantığı, kamu portalları ve arayüz testleri."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QtWidgets.QApplication.instance()
        if cls.app is None:
            cls.app = QtWidgets.QApplication(["test_app", "-platform", "offscreen"])

    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "test_edonusum.db"
        self.repo = Repository(self.db_path)
        self.firma_id = self.repo.create_firma("TESTEDO", "Test e-Dönüşüm A.Ş.", 2026, "BILANCO")
        self.manager = EDonusumManager(self.repo)

    def tearDown(self) -> None:
        self.repo.close()
        self.temp_dir.cleanup()

    def test_manager_seed_data_and_ebeyanname_workflow(self) -> None:
        """e-Beyanname yükleme, şematron kontrolü ve tahakkuk onaylama testi."""
        self.manager.ensure_seed_data(self.firma_id)
        paketler = self.manager.list_ebeyanname_paketler(self.firma_id)
        self.assertGreaterEqual(len(paketler), 1)

        # Yeni geçerli paket yükleme
        p_id = self.manager.yukle_ebeyanname_paket(
            firma_id=self.firma_id,
            paket_adi="KDV1_TEST_202601.zip",
            donem_ay=1,
            donem_yil=2026,
            beyan_turu="KDV1",
            odenecek_vergi=15000.0,
            damga_vergisi=584.20,
            sematron_hatasi_var_mi=False,
        )
        self.assertGreater(p_id, 0)

        # Onaylama (Tahakkuk üretimi)
        thk_no = self.manager.onayla_ebeyanname_paket(p_id, onay_turu="NORMAL")
        self.assertTrue(thk_no.startswith("THK-"))

        guncel_paketler = self.manager.list_ebeyanname_paketler(self.firma_id)
        p = next(x for x in guncel_paketler if x["id"] == p_id)
        self.assertEqual(p["durum"], "ONAYLANDI")
        self.assertEqual(p["tahakkuk_no"], thk_no)
        self.assertAlmostEqual(p["toplam_tahakkuk"], 15584.20, places=2)

    def test_esgk_ise_giris_isten_ayrilis_and_muhsgk(self) -> None:
        """SGK işe giriş, ayrılış ve %5 Hazine teşvikli MUHSGK tahakkuku testi."""
        # İşe giriş bildirgesi
        giris_id = self.manager.kaydet_esgk_bildirge(
            firma_id=self.firma_id,
            islem_turu="ISE_GIRIS",
            tc_kimlik_no="12345678901",
            ad_soyad="Ahmet Test",
            islem_tarihi="2026-02-01",
            sigorta_kolu="01-Tüm Sigorta Kolları",
            meslek_kodu="4311.01",
            meslek_adi="Muhasebeci",
            ucret=26005.50,
        )
        self.assertGreater(giris_id, 0)

        # İşten ayrılış bildirgesi
        cikis_id = self.manager.kaydet_esgk_bildirge(
            firma_id=self.firma_id,
            islem_turu="ISTEN_AYRILIS",
            tc_kimlik_no="98765432109",
            ad_soyad="Mehmet Test",
            islem_tarihi="2026-02-10",
            cikis_nedeni_kodu="04",
            cikis_nedeni_aciklama="İşveren Feshi",
        )
        self.assertGreater(cikis_id, 0)

        kayitlar = self.manager.list_esgk_kayitlar(self.firma_id)
        self.assertEqual(len(kayitlar), 2)
        self.assertTrue(all(k["barkod"].startswith("SGK-") for k in kayitlar))

        # MUHSGK %5 Hazine indirimi hesabı
        pek_matrah = 100000.0  # 100.000 TL PEK
        thk_id = self.manager.olustur_esgk_muhsgk_tahakkuk(
            firma_id=self.firma_id,
            donem_ay=1,
            donem_yil=2026,
            sigortali_sayisi=4,
            pek_tutari=pek_matrah,
        )
        thk_list = self.manager.list_esgk_muhsgk_tahakkuklar(self.firma_id)
        t = next(x for x in thk_list if x["id"] == thk_id)

        # SGK İşçi (%14) = 14.000, İşveren (%20.5) = 20.500, İşsizlik İşçi (%1) = 1.000, İşsizlik İşveren (%2) = 2.000
        # 5510 %5 Hazine İndirimi = 5.000 TL
        # Net = 14.000 + 20.500 + 1.000 + 2.000 - 5.000 = 32.500 TL
        self.assertAlmostEqual(t["sgk_isci_payi"], 14000.0, places=2)
        self.assertAlmostEqual(t["sgk_isveren_payi"], 20500.0, places=2)
        self.assertAlmostEqual(t["hazine_indirimi_5510"], 5000.0, places=2)
        self.assertAlmostEqual(t["net_odenecek_sgk"], 32500.0, places=2)

    def test_dijital_vd_tebligat_and_borc_payment(self) -> None:
        """Dijital Vergi Dairesi e-Tebligat okuma ve sanal POS borç ödeme testi."""
        self.manager.ensure_seed_data(self.firma_id)
        tebligatlar = self.manager.list_dijital_vd_tebligatlar(self.firma_id)
        self.assertGreaterEqual(len(tebligatlar), 1)

        t_id = tebligatlar[0]["id"]
        self.manager.tebligat_oku(t_id)
        guncel_tebligat = next(x for x in self.manager.list_dijital_vd_tebligatlar(self.firma_id) if x["id"] == t_id)
        self.assertEqual(guncel_tebligat["durum"], "OKUNDU")
        self.assertTrue(len(guncel_tebligat["okunma_tarihi"]) > 0)

        # Borç ödeme
        borclar = self.manager.list_dijital_vd_borclar(self.firma_id)
        self.assertGreaterEqual(len(borclar), 1)
        b_id = borclar[0]["id"]
        makbuz = self.manager.borc_ode(b_id)
        self.assertTrue(makbuz.startswith("GİB-MAK-"))
        guncel_borc = next(x for x in self.manager.list_dijital_vd_borclar(self.firma_id) if x["id"] == b_id)
        self.assertEqual(guncel_borc["odendi"], 1)

    def test_edefter_and_earsiv_portal_workflows(self) -> None:
        """e-Defter 5 aşamalı iş akışı ve e-Arşiv fatura oluşturma testi."""
        # e-Defter
        b_id = self.manager.olustur_edefter_berati(
            firma_id=self.firma_id,
            donem_ay=1,
            donem_yil=2026,
            defter_turu="YEVMİYE DEFTERİ",
            toplam_borc=50000.0,
            toplam_alacak=50000.0,
        )
        self.manager.imzala_edefter_berati(b_id)
        gib_hash = self.manager.gib_onayla_edefter_berati(b_id)
        self.assertTrue(len(gib_hash) > 10)

        berat_kayitlari = self.manager.list_edefter_kayitlar(self.firma_id)
        b = next(x for x in berat_kayitlari if x["id"] == b_id)
        self.assertEqual(b["durum"], "GIB_ONAYLANDI")

        # e-Arşiv Fatura
        f_id = self.manager.olustur_earsiv_fatura(
            firma_id=self.firma_id,
            alici_unvan="Müşteri Ltd.",
            alici_vkn_tckn="1112223334",
            matrah=10000.0,
            kdv_orani=20.0,
        )
        self.manager.gib_imzala_earsiv_fatura(f_id)
        faturalar = self.manager.list_earsiv_faturalar(self.firma_id)
        f = next(x for x in faturalar if x["id"] == f_id)
        self.assertEqual(f["durum"], "GIB_IMZALANDI")
        self.assertAlmostEqual(f["toplam_tutar"], 12000.0, places=2)

    def test_dbs_and_official_document_generators(self) -> None:
        """Defter-Beyan kaydı ve resmi HTML belge üretim şablonları testi."""
        dbs_id = self.manager.ekle_dbs_kayit(
            firma_id=self.firma_id,
            kayit_turu="GIDER",
            belge_turu="Fatura",
            belge_tarihi="2026-01-15",
            belge_no="FAT-99",
            aciklama="Elektrik Faturası",
            kdv_orani=20.0,
            tutar=2000.0,
        )
        self.assertGreater(dbs_id, 0)

        firma = self.repo.get_firma(self.firma_id) or {}
        # HTML Şablon testleri
        html_thk = generate_gib_tahakkuk_html(
            firma, {"beyan_turu": "KDV1", "donem_yil": 2026, "donem_ay": 1, "odenecek_vergi": 1000.0}
        )
        self.assertIn("BEYANNAME TAHAKKUK FİŞİ", html_thk)
        self.assertIn("GELİR İDARESİ BAŞKANLIĞI", html_thk)

        html_giris = generate_sgk_ise_giris_html(
            firma, {"tc_kimlik_no": "123", "ad_soyad": "Ali Veli", "islem_tarihi": "2026-01-01"}
        )
        self.assertIn("SİGORTALI İŞE GİRİŞ BİLDİRGESİ", html_giris)

        html_cikis = generate_sgk_isten_ayrilis_html(
            firma, {"tc_kimlik_no": "123", "ad_soyad": "Ali Veli", "cikis_nedeni_kodu": "04"}
        )
        self.assertIn("SİGORTALI İŞTEN AYRILIŞ BİLDİRGESİ", html_cikis)

        html_levha = generate_gib_vergi_levhasi_html(firma, 2025)
        self.assertIn("VERGİ LEVHASI", html_levha)

        html_earsiv = generate_gib_earsiv_fatura_html(
            firma, {"fatura_no": "GIB2026001", "matrah": 1000.0, "kdv_tutar": 200.0, "toplam_tutar": 1200.0}
        )
        self.assertIn("e-ARŞİV FATURA", html_earsiv)

    def test_edonusum_main_window_and_navigation(self) -> None:
        """Ana pencere başlatma ve portal sekmeleri arası geçiş testi."""
        win = EDonusumMainWindow(self.repo, firma_id=self.firma_id)
        win.show()
        self.app.processEvents()

        # 6 Portalın da yığıtta yer aldığını doğrula
        self.assertEqual(win.stack.count(), 6)

        # Portallar arası geçiş testi
        for i in range(6):
            win.switch_portal(i)
            self.assertEqual(win.stack.currentIndex(), i)
            self.app.processEvents()

        win.close()


if __name__ == "__main__":
    unittest.main()
