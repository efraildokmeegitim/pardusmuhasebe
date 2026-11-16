"""ZirvePardus Finansman kapsamlı muhasebe kuralları, entegrasyon ve PyQt5 arayüz test paketi."""

from __future__ import annotations

import os
from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
if not os.environ.get("XDG_RUNTIME_DIR") or not os.access(
    os.environ.get("XDG_RUNTIME_DIR", ""), os.W_OK
):
    rt = Path("/tmp") / f"zp-test-rt-{os.getuid()}"
    rt.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.environ["XDG_RUNTIME_DIR"] = str(rt)

from PyQt5 import QtCore, QtGui, QtWidgets

from zirvepardus.db.repository import Repository
from zirvepardus.db.seed import ensure_seed_data
from zirvepardus.theme import APP_STYLESHEET
from zirvepardus.ui.bordro_beyanname import (
    BeyannamelerModuleWidget,
    PersonelBordroWidget,
    ZirveBordroSssDialog,
    ZirveGelirGeciciVergiDialog,
    ZirveGelirVergisiBeyannamesiDialog,
    ZirveKiraEntegrasyonuWidget,
    ZirveKurumGeciciVergiDialog,
    ZirveSerbestMeslekMakbuzuWidget,
    ZirveYeniEBeyanKdv1Dialog,
)
from zirvepardus.ui.cari_stok import (
    CariModuleWidget,
    StokModuleWidget,
    ZirveCariMutabakatDialog,
    ZirveSeriNoTakipDialog,
    ZirveStokBirimDegisikligiDialog,
    ZirveYeniSeriNoGirisDialog,
)
from zirvepardus.ui.fatura_irsaliye import FaturaModuleWidget
from zirvepardus.ui.finans_kasa_banka import BankaModuleWidget, CekSenetModuleWidget, KasaModuleWidget
from zirvepardus.ui.genel_muhasebe import GenelMuhasebeWidget, ZirveMizanKontrolDialog
from zirvepardus.edonusum.portal_edefter import EDefterPortalWidget
from zirvepardus.edonusum.models import EDonusumManager
from zirvepardus.ui.isletme_defteri import IsletmeDefteriWidget
from zirvepardus.ui.main_window import MainWindow, ZirveGuncellemeDialog
from zirvepardus.ui.sinav_egitim import SinavEgitimMerkeziDialog


class ZirvePardusAccountingTests(unittest.TestCase):
    """Muhasebe motoru, TDHP denetimleri, entegrasyon ve İşletme Defteri testleri."""

    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmpdir.name) / "test_zp.sqlite3"
        self.repo = Repository(self.db_path)
        ensure_seed_data(self.repo)
        firmalar = self.repo.list_firmalar()
        self.f_bilanco = next(f["id"] for f in firmalar if f["defter_turu"] == "BILANCO")
        self.f_isletme = next(f["id"] for f in firmalar if f["defter_turu"] == "ISLETME")

    def tearDown(self) -> None:
        self.repo.close()
        self.tmpdir.cleanup()

    def test_seed_bilanco_and_mizan_equality(self) -> None:
        mizan = self.repo.get_mizan(self.f_bilanco, sadece_hareket_gorenler=True)
        detaylar = [r for r in mizan if r["detay"] == 1]
        borc_top = round(sum(r["borc"] for r in detaylar), 2)
        alacak_top = round(sum(r["alacak"] for r in detaylar), 2)
        self.assertGreater(borc_top, 0)
        self.assertAlmostEqual(borc_top, alacak_top, places=2)

        bil = self.repo.get_bilanco(self.f_bilanco)
        self.assertAlmostEqual(bil["aktif_toplam"], bil["pasif_toplam"], places=2)

    def test_tdhp_rejects_ana_hesap_and_unbalanced_mahsup(self) -> None:
        # Ana hesaba (100 - Detay: Hayır) doğrudan fiş kesilememeli
        with self.assertRaises(ValueError):
            self.repo.save_muhasebe_fisi(
                firma_id=self.f_bilanco,
                fis_turu="MAHSUP",
                tarih="2026-02-01",
                aciklama="Hatalı ana hesap testi",
                satirlar=[
                    {"hesap_kodu": "100", "borc": 1000.0, "alacak": 0.0},
                    {"hesap_kodu": "102.01", "borc": 0.0, "alacak": 1000.0},
                ],
            )

        # Dengesiz Mahsup fişi kaydedilememeli
        with self.assertRaises(ValueError):
            self.repo.save_muhasebe_fisi(
                firma_id=self.f_bilanco,
                fis_turu="MAHSUP",
                tarih="2026-02-01",
                aciklama="Dengesiz mahsup testi",
                satirlar=[
                    {"hesap_kodu": "100.01", "borc": 1200.0, "alacak": 0.0},
                    {"hesap_kodu": "102.01", "borc": 0.0, "alacak": 1000.0},
                ],
            )

    def test_tahsil_and_tediye_auto_kasa_balancing(self) -> None:
        # Tahsil fişinde yalnız alacak satırı girildiğinde 100.01 Kasa otomatik borçlanmalı
        tahsil_id = self.repo.save_muhasebe_fisi(
            firma_id=self.f_bilanco,
            fis_turu="TAHSIL",
            tarih="2026-02-05",
            aciklama="Müşteri nakit tahsilatı",
            satirlar=[
                {"hesap_kodu": "120.01", "aciklama": "Tahsilat", "borc": 0.0, "alacak": 5000.0},
            ],
        )
        fis = self.repo.get_muhasebe_fisi(tahsil_id)
        self.assertIsNotNone(fis)
        self.assertAlmostEqual(fis["toplam_borc"], 5000.0, places=2)
        self.assertAlmostEqual(fis["toplam_alacak"], 5000.0, places=2)
        hesaplar = [s["hesap_kodu"] for s in fis["satirlar"]]
        self.assertIn("100.01", hesaplar)

        # Tediye fişinde yalnız borç satırı girildiğinde 100.01 Kasa otomatik alacaklanmalı
        tediye_id = self.repo.save_muhasebe_fisi(
            firma_id=self.f_bilanco,
            fis_turu="TEDIYE",
            tarih="2026-02-06",
            aciklama="Satıcı nakit ödemesi",
            satirlar=[
                {"hesap_kodu": "320.01", "aciklama": "Ödeme", "borc": 3200.0, "alacak": 0.0},
            ],
        )
        tfis = self.repo.get_muhasebe_fisi(tediye_id)
        self.assertAlmostEqual(tfis["toplam_borc"], 3200.0, places=2)
        self.assertAlmostEqual(tfis["toplam_alacak"], 3200.0, places=2)

    def test_irsaliye_to_fatura_ubl_xml_and_7a_yansitma(self) -> None:
        cariler = self.repo.list_cariler(self.f_bilanco)
        stoklar = self.repo.list_stoklar(self.f_bilanco)
        alici_id = cariler[0]["id"]
        stok = stoklar[0]

        irs_id = self.repo.save_irsaliye_siparis(
            firma_id=self.f_bilanco,
            belge_no="IRS-2026-009",
            belge_kategorisi="SATIS_IRSALIYE",
            tarih="2026-02-10",
            cari_id=alici_id,
            kalemler=[
                {
                    "stok_id": stok["id"],
                    "stok_kodu": stok["kod"],
                    "stok_adi": stok["ad"],
                    "miktar": 2.0,
                    "birim": stok["birim"],
                    "birim_fiyat": 25000.0,
                    "kdv_orani": 20.0,
                }
            ],
            aciklama="Sevk irsaliyesi testi",
        )
        fat_id = self.repo.faturalastir_belge(irs_id, tarih="2026-02-11")
        detay = self.repo.get_fatura_detay(fat_id)
        self.assertAlmostEqual(detay["ara_toplam"], 50000.0, places=2)
        self.assertAlmostEqual(detay["kdv_toplam"], 10000.0, places=2)
        self.assertAlmostEqual(detay["genel_toplam"], 60000.0, places=2)
        self.assertEqual(int(detay["entegre_edildi"]), 1)

        # UBL-TR 2.1 XML geçerli XML olmalı
        xml_str = self.repo.generate_ubl_xml(fat_id)
        root = ET.fromstring(xml_str)
        self.assertTrue(root.tag.endswith("Invoice"))

        # 7/A Yansıtma fişi üretildikten sonra bilanço denk kalmalı
        yans_id = self.repo.olustur_yansitma_fisi(self.f_bilanco, "2026-12-31")
        self.assertGreater(yans_id, 0)
        bil = self.repo.get_bilanco(self.f_bilanco)
        self.assertAlmostEqual(bil["aktif_toplam"], bil["pasif_toplam"], places=2)

    def test_isletme_defteri_fatura_integration_and_vuk_summary(self) -> None:
        ozet_once = self.repo.get_isletme_hesabi_ozeti(self.f_isletme)
        self.assertAlmostEqual(
            ozet_once["gider_toplam"] + ozet_once["donem_kari"],
            ozet_once["gelir_toplam"] + ozet_once["donem_zarari"],
            places=2,
        )

        cari_id = self.repo.upsert_cari(
            self.f_isletme, "MUS-101", "OKUL AİLE BİRLİĞİ", "ALICI", "MERKEZ", "1231231230"
        )
        self.repo.save_fatura(
            firma_id=self.f_isletme,
            fatura_no="ISL2026000005",
            fatura_turu="SATIS",
            tarih="2026-02-15",
            cari_id=cari_id,
            kalemler=[
                {
                    "stok_id": None,
                    "stok_kodu": "KRT-01",
                    "stok_adi": "Kırtasiye Seti Satışı",
                    "miktar": 10.0,
                    "birim": "Paket",
                    "birim_fiyat": 500.0,
                    "kdv_orani": 20.0,
                }
            ],
            entegre_et=True,
        )
        ozet_sonra = self.repo.get_isletme_hesabi_ozeti(self.f_isletme)
        self.assertAlmostEqual(
            ozet_sonra["satilan_emtia"],
            ozet_once["satilan_emtia"] + 5000.0,
            places=2,
        )
        self.assertAlmostEqual(
            ozet_sonra["gider_toplam"] + ozet_sonra["donem_kari"],
            ozet_sonra["gelir_toplam"] + ozet_sonra["donem_zarari"],
            places=2,
        )

    def test_backup_and_restore(self) -> None:
        yedek_dosya = Path(self.tmpdir.name) / "yedek.sqlite3"
        self.repo.backup_to(yedek_dosya)
        self.assertTrue(yedek_dosya.exists())

        self.repo.create_firma("99_GECICI", "GEÇİCİ FİRMA", 2026, "BILANCO")
        self.assertEqual(len(self.repo.list_firmalar()), 3)

        self.repo.restore_from(yedek_dosya)
        self.assertEqual(len(self.repo.list_firmalar()), 2)


class ZirvePardusGuiTests(unittest.TestCase):
    """Offscreen PyQt5 modül, sekme ve klavye işlevi etkileşim testleri."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
        cls.app.setStyle("Fusion")
        cls.app.setFont(QtGui.QFont("DejaVu Sans", 9))
        cls.app.setStyleSheet(APP_STYLESHEET)

    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmpdir.name) / "gui_test.sqlite3"
        self.repo = Repository(self.db_path)
        ensure_seed_data(self.repo)
        firmalar = self.repo.list_firmalar()
        self.f_bilanco = next(f["id"] for f in firmalar if f["defter_turu"] == "BILANCO")
        self.f_isletme = next(f["id"] for f in firmalar if f["defter_turu"] == "ISLETME")

    def tearDown(self) -> None:
        self.repo.close()
        self.tmpdir.cleanup()

    def test_open_all_modules_and_voucher_ctrl_k_ctrl_b_workflow(self) -> None:
        win = MainWindow(self.repo, firma_id=self.f_bilanco)
        win.show()
        self.app.processEvents()

        # Tüm 15 modül karosunun hatasız açıldığını doğrula
        for mod in MainWindow.MODULES:
            w = win.open_module(mod["key"])
            self.app.processEvents()
            self.assertIsNotNone(w)

        gm = win.open_module("genel_muhasebe")
        self.assertIsInstance(gm, GenelMuhasebeWidget)
        gm.tabs.setCurrentIndex(0)
        gm.new_voucher()
        gm.txt_fis_aciklama.setText("Ctrl+K ve Ctrl+B Otomatik Test Fişi")

        # 1. satır: 153.20 Ticari Mallar Borç 10.000 TL, KDV %20
        gm.fis_grid.item(0, 0).setText("153.20")
        gm.fis_grid.item(0, 5).setText("Test Mal Alışı")
        gm.fis_grid.item(0, 6).setText("10000")
        gm.fis_grid.item(0, 8).setText("20")
        gm.fis_grid.setCurrentCell(0, 6)
        self.app.processEvents()

        # Ctrl+K ile otomatik 191.20 İndirilecek KDV (2.000 TL) satırı ekle
        gm.ayir_kdv(ic_yuzde=False)
        self.app.processEvents()
        self.assertEqual(gm.fis_grid.item(1, 0).text(), "191.20")
        self.assertIn("2.000,00", gm.fis_grid.item(1, 6).text())

        # 3. satır: 320.01 Satıcılar seçip Ctrl+B ile fiş bakiyesini (12.000 TL Alacak) kapat
        gm.fis_grid.item(2, 0).setText("320.01")
        gm.fis_grid.setCurrentCell(2, 0)
        gm.kapat_fis_bakiyesi()
        self.app.processEvents()
        self.assertIn("12.000,00", gm.fis_grid.item(2, 7).text())

        fis_sayisi_once = len(self.repo.list_muhasebe_fisleri(self.f_bilanco))
        # QMessageBox.information bloklamaması için doğrudan repo üzerinden veya mock ile kontrol
        QtWidgets.QMessageBox.information = lambda *args, **kwargs: QtWidgets.QMessageBox.Ok
        gm.save_current_voucher()
        self.app.processEvents()
        fis_sayisi_sonra = len(self.repo.list_muhasebe_fisleri(self.f_bilanco))
        self.assertEqual(fis_sayisi_sonra, fis_sayisi_once + 1)

        win.close_all_module_tabs()
        win.close()

    def test_isletme_defteri_ui_and_fatura_live_sync(self) -> None:
        QtWidgets.QMessageBox.information = lambda *args, **kwargs: QtWidgets.QMessageBox.Ok
        win = MainWindow(self.repo, firma_id=self.f_isletme)
        win.show()
        isl = win.open_module("isletme_defteri")
        self.assertIsInstance(isl, IsletmeDefteriWidget)

        # Zirve Finansman doğrudan tablo hücresine veri girişi ve otomatik hesaplama
        db_gider_once = len(self.repo.list_isletme_kayitlari(self.f_isletme, "GIDER"))
        gp = isl.gider_page
        r = gp.add_empty_row()
        gp.table.item(r, gp.COL_EVRAK_NO).setText("GDR-901")
        gp.table.item(r, gp.COL_ACIKLAMA).setText("Şubat Elektrik Faturası")
        gp.table.item(r, gp.COL_KOD).setText("MS")
        gp.table.item(r, gp.COL_KDV_ORAN).setText("20")
        gp.table.item(r, gp.COL_TUTAR).setText("2500")
        gp.table.item(r, gp.COL_VERGI_NO).setText("1234567890")
        self.app.processEvents()

        # Otomatik KDV Hariç: Matrah 2.500, KDV 500,00 TL ve Toplam 3.000,00 TL
        self.assertIn("500,00", gp.table.item(r, gp.COL_KDV).text())
        self.assertIn("3.000,00", gp.table.item(r, gp.COL_TOPLAM).text())

        # 'D' tuşuna basma simülasyonu: KDV Dahil (iç yüzde) moduna geçiş
        gp.toggle_kdv_mode(r)
        self.app.processEvents()
        self.assertTrue(gp.kdv_dahil)
        # 2.500 TL KDV Dahil olunca: Matrah = 2.083,33 TL, KDV = 416,67 TL, Toplam = 2.500,00 TL
        self.assertIn("2.083,33", gp.table.item(r, gp.COL_TUTAR).text())
        self.assertIn("416,67", gp.table.item(r, gp.COL_KDV).text())
        self.assertIn("2.500,00", gp.table.item(r, gp.COL_TOPLAM).text())

        # Tekrar 'D' tuşuna basınca KDV Hariç moduna geri dönüş
        gp.toggle_kdv_mode(r)
        self.app.processEvents()
        self.assertFalse(gp.kdv_dahil)

        # [F2] Defteri Kaydet
        gp.save_to_db()
        self.app.processEvents()
        db_gider_sonra = len(self.repo.list_isletme_kayitlari(self.f_isletme, "GIDER"))
        self.assertEqual(db_gider_sonra, db_gider_once + 1)

        # Fatura modülünden kesilen faturanın açık olan İşletme Defteri sekmesini canlı güncellediğini doğrula
        self.repo.upsert_cari(self.f_isletme, "ALC-55", "TEST MÜŞTERİ", "ALICI")
        ft = win.open_module("fatura")
        self.assertIsInstance(ft, FaturaModuleWidget)
        onceki_gelir_kayit = len(self.repo.list_isletme_kayitlari(self.f_isletme, "GELIR"))
        ft.txt_kalem_ad.setText("Muhasebe Eğitim Kitabı")
        ft.spn_miktar.setValue(5.0)
        ft.spn_fiyat.setValue(300.0)
        ft.add_kalem()
        ft.save_fatura()
        self.app.processEvents()
        yeni_gelir_kayit = len(self.repo.list_isletme_kayitlari(self.f_isletme, "GELIR"))
        self.assertEqual(yeni_gelir_kayit, onceki_gelir_kayit + 1)

        win.close()

    def test_fatura_module_grid_and_kdv_recalculation(self) -> None:
        """Aşama 2: Fatura kalem tablosu canlı hesaplama, D tuşu KDV toggle ve yazı ile tutar kontrolü."""
        from zirvepardus.ui.fatura_irsaliye import para_yaziyla

        self.assertEqual(para_yaziyla(1250.50), "YALNIZ: #BİN İKİYÜZELLİ TL ELLİ KR#")
        self.assertEqual(para_yaziyla(0), "YALNIZ: #SIFIR TL#")
        self.assertEqual(para_yaziyla(1000000.00), "YALNIZ: #BİRMİLYON TL#")

        win = MainWindow(self.repo, firma_id=self.f_bilanco)
        win.show()
        ft = win.open_module("fatura")
        self.assertIsInstance(ft, FaturaModuleWidget)

        # Yeni fatura temizliği
        ft.yeni_fatura()
        self.app.processEvents()
        self.assertEqual(ft.tbl_kalemler.rowCount(), 1)
        r = 0
        ft.tbl_kalemler.item(r, ft.COL_MAL_HIZMET).setText("Örnek Sunucu Donanımı")
        ft.tbl_kalemler.item(r, ft.COL_MIKTAR).setText("2")
        ft.tbl_kalemler.item(r, ft.COL_BIRIM_FIYAT).setText("10000")
        ft.tbl_kalemler.item(r, ft.COL_ISKONTO_ORAN).setText("10")
        ft.tbl_kalemler.item(r, ft.COL_KDV_ORAN).setText("20")
        self.app.processEvents()

        # 2 x 10.000 = 20.000 TL, %10 İskonto = 2.000 TL -> Matrah = 18.000 TL, %20 KDV = 3.600 TL, Satır Toplamı = 21.600 TL
        matrah_text = ft.tbl_kalemler.item(r, ft.COL_MATRAH).text()
        kdv_tutari_text = ft.tbl_kalemler.item(r, ft.COL_KDV_TUTARI).text()
        toplam_text = ft.tbl_kalemler.item(r, ft.COL_SATIR_TOPLAM).text()

        self.assertIn("18.000,00", matrah_text)
        self.assertIn("3.600,00", kdv_tutari_text)
        self.assertIn("21.600,00", toplam_text)

        # Alt toplam kartı kontrolleri
        self.assertIn("21.600,00", ft.lbl_genel_toplam.text())
        self.assertIn("3.600,00", ft.lbl_kdv_toplam.text())
        self.assertIn("18.000,00", ft.lbl_matrah.text())
        self.assertIn("YİRMİBİRBİN ALTIYÜZ TL", ft.lbl_yaziyla.text())

        # 'D' tuşu KDV dahil toggle simülasyonu
        ft.toggle_kdv_mode(r)
        self.app.processEvents()
        self.assertTrue(ft.kdv_dahil)
        # KDV Dahil modunda: Satır brüt = 20.000, net = 18.000 (KDV dahil) -> Matrah = 15.000, KDV = 3.000, Satır Toplam = 18.000
        self.assertIn("15.000,00", ft.tbl_kalemler.item(r, ft.COL_MATRAH).text())
        self.assertIn("3.000,00", ft.tbl_kalemler.item(r, ft.COL_KDV_TUTARI).text())
        self.assertIn("18.000,00", ft.tbl_kalemler.item(r, ft.COL_SATIR_TOPLAM).text())

        # Tekrar 'D' tuşu ile KDV hariç moduna dönüş
        ft.toggle_kdv_mode(r)
        self.app.processEvents()
        self.assertFalse(ft.kdv_dahil)
        self.assertIn("18.000,00", ft.tbl_kalemler.item(r, ft.COL_MATRAH).text())

        # e-Arşiv / e-Fatura HTML önizleme oluşturma testi
        dlg = ft.goster_onizleme()
        self.assertIn("e-Arşiv / e-Fatura Önizleme", dlg.windowTitle())
        self.assertIn("Örnek Sunucu Donanımı", dlg.viewer.toHtml())
        dlg.close()

        win.close()

    def test_dashboard_kpi_cards_and_quick_shortcuts(self) -> None:
        """Aşama 1: Modern Ana Menü KPI kartları, arama/filtreleme ve kısayol mekanizması testi."""
        win = MainWindow(self.repo, firma_id=self.f_bilanco)
        win.show()
        self.app.processEvents()

        # 1. 4 Finansal KPI kartının varlığı ve değerleri
        self.assertIsNotNone(win.kpi_nakit)
        self.assertIsNotNone(win.kpi_satis)
        self.assertIsNotNone(win.kpi_alacak)
        self.assertIsNotNone(win.kpi_borc)

        self.assertIn("₺", win.kpi_nakit.val_lbl.text())
        self.assertIn("₺", win.kpi_satis.val_lbl.text())
        self.assertIn("₺", win.kpi_alacak.val_lbl.text())
        self.assertIn("₺", win.kpi_borc.val_lbl.text())

        # 2. Modül arama filtresi testi
        win.txt_modul_ara.setText("Fatura")
        self.app.processEvents()

        # Fatura kartı görünür olmalı
        fatura_card = next(card for card, m in win.ticari_buttons if m["key"] == "fatura")
        self.assertTrue(fatura_card.isVisible())

        # Kasa kartı 'fatura' içermediğinden gizlenmiş olmalı
        kasa_card = next(card for card, m in win.ticari_buttons if m["key"] == "kasa")
        self.assertFalse(kasa_card.isVisible())

        # Aramayı temizle
        win.txt_modul_ara.setText("")
        self.app.processEvents()
        self.assertTrue(kasa_card.isVisible())

        # 3. Kategori sekmesi filtresi testi
        win._set_category_filter("ticari")
        self.app.processEvents()
        self.assertTrue(win.panel_ticari.isVisible())
        self.assertFalse(win.panel_muhasebe.isVisible())

        win._set_category_filter("all")
        self.app.processEvents()
        self.assertTrue(win.panel_ticari.isVisible())
        self.assertTrue(win.panel_muhasebe.isVisible())

        # 4. Kısayol arama odaklanma testi
        win.workspace_tabs.setCurrentIndex(0)
        win._focus_search_input()
        self.app.processEvents()
        self.assertTrue(win.txt_modul_ara.hasFocus())

        win.close()

    def test_cari_module_kpi_ekstre_and_babs_mutabakat(self) -> None:
        """Aşama 4: Cari modülü mini KPI kartları, filtreler, ekstre devir hesaplaması ve Ba-Bs mutabakatı testi."""
        win = MainWindow(self.repo, firma_id=self.f_bilanco)
        win.show()
        cari_w = win.open_module("cari")
        self.assertIsInstance(cari_w, CariModuleWidget)
        self.app.processEvents()

        # 1. Mini KPI kartlarının doğrulanması
        self.assertIn("Cari Kart", cari_w.lbl_kpi_sayi.text())
        self.assertIn("₺", cari_w.lbl_kpi_alacak.text())
        self.assertIn("₺", cari_w.lbl_kpi_borc.text())

        # 2. Yeni cari oluşturma ve kaydetme
        cari_w.new_cari_form()
        cari_w.txt_kod.setText("CRI-TEST")
        cari_w.txt_unvan.setText("TEST MÜŞTERİ TİC. LTD. ŞTİ.")
        cari_w.txt_vkn.setText("1112223334")
        cari_w.txt_eposta.setText("info@testmusteri.com")
        cari_w.save_cari()
        self.app.processEvents()

        test_cari = next((c for c in self.repo.list_cariler(self.f_bilanco) if c["kod"] == "CRI-TEST"), None)
        self.assertIsNotNone(test_cari)
        self.assertEqual(test_cari["eposta"], "info@testmusteri.com")

        # 3. Dekont ile borç kaydı ve ekstre kontrolü
        cari_w.secili_cari_id = test_cari["id"]
        cari_w.refresh_ekstre()
        cari_w.spn_dek_tutar.setValue(5000.0)
        cari_w.txt_dek_ack.setText("Test Açılış Borç Dekontu")
        cari_w.add_dekont()
        self.app.processEvents()

        ekstre = self.repo.get_cari_ekstre(test_cari["id"])
        self.assertEqual(len(ekstre), 1)
        self.assertEqual(ekstre[0]["borc"], 5000.0)
        self.assertEqual(ekstre[0]["bakiye_yonu"], "B")

        # 4. Form Ba-Bs Mutabakat Mektubu Diyaloğu Kontrolü
        dlg = ZirveCariMutabakatDialog(self.repo, self.f_bilanco, test_cari["id"], parent=win)
        self.assertIn("FORM BA / FORM BS VE CARİ HESAP MUTABAKAT MEKTUBU", dlg.current_html)
        self.assertIn("TEST MÜŞTERİ TİC. LTD. ŞTİ.", dlg.current_html)
        self.assertIn("5.000,00", dlg.current_html)
        dlg.close()

        # 5. Hareket varken silme engeli denetimi
        with self.assertRaises(ValueError):
            self.repo.delete_cari(test_cari["id"])

        win.close()

    def test_kasa_and_banka_modules_and_reports(self) -> None:
        """Aşama 5: Kasa ve Banka modülü KPI kartları, çoklu kart yönetimi, hareketler ve raporlar testi."""
        win = MainWindow(self.repo, firma_id=self.f_bilanco)
        win.show()

        # --- A. KASA MODÜLÜ TESTLERİ ---
        kasa_w = win.open_module("kasa")
        self.assertIsInstance(kasa_w, KasaModuleWidget)
        self.app.processEvents()

        # 1. Kasa KPI kartlarının doğrulanması
        self.assertIn("₺", kasa_w.lbl_kpi_mevcut.text())
        self.assertIn("Adet Kasa", kasa_w.lbl_kpi_kasa_sayisi.text())

        # 2. Yeni Kasa Kartı Ekleme
        kasa_w.tabs.setCurrentIndex(1)
        kasa_w._clear_kasa_form()
        kasa_w.txt_kasa_kod.setText("99")
        kasa_w.txt_kasa_ad.setText("TEST ŞUBE TL KASASI")
        kasa_w.save_kasa_karti()
        self.app.processEvents()

        yeni_kasa = next((k for k in self.repo.list_kasalar(self.f_bilanco) if k["kod"] == "99"), None)
        self.assertIsNotNone(yeni_kasa)
        self.assertEqual(yeni_kasa["ad"], "TEST ŞUBE TL KASASI")

        # 3. Kasa Tahsilat Fişi (Giriş) Kaydetme
        kasa_w.tabs.setCurrentIndex(0)
        idx = kasa_w.cmb_islem_kasa.findData(yeni_kasa["id"])
        self.assertGreaterEqual(idx, 0)
        kasa_w.cmb_islem_kasa.setCurrentIndex(idx)
        kasa_w.cmb_yon.setCurrentIndex(0)  # GIRIS
        kasa_w.spn_tutar.setValue(15000.0)
        kasa_w.txt_ack.setText("Nakit Sermaye Girişi")
        kasa_w.save_hareket()
        self.app.processEvents()

        # 4. Kasa Tediye Fişi (Çıkış) Kaydetme
        kasa_w.cmb_yon.setCurrentIndex(1)  # CIKIS
        kasa_w.spn_tutar.setValue(3500.0)
        kasa_w.txt_ack.setText("Kırtasiye ve Ofis Harcaması")
        kasa_w.save_hareket()
        self.app.processEvents()

        # Günlük Kasa Defteri hesaplamasını doğrula
        defter = self.repo.get_gunluk_kasa_defteri(self.f_bilanco, kasa_id=yeni_kasa["id"])
        self.assertEqual(defter["toplam_giris"], 15000.0)
        self.assertEqual(defter["toplam_cikis"], 3500.0)
        self.assertEqual(defter["kapanis_bakiye"], 11500.0)

        # Hareket varken kasa kartı silinemez
        with self.assertRaises(ValueError):
            self.repo.delete_kasa(yeni_kasa["id"])

        # --- B. BANKA MODÜLÜ TESTLERİ ---
        banka_w = win.open_module("banka")
        self.assertIsInstance(banka_w, BankaModuleWidget)
        self.app.processEvents()

        # 1. Banka KPI kartları
        self.assertIn("₺", banka_w.lbl_kpi_banka_mevcut.text())
        self.assertIn("Hesap", banka_w.lbl_kpi_hesap_sayisi.text())

        # 2. Yeni Banka Kartı Açma
        banka_w.tabs.setCurrentIndex(1)
        banka_w._clear_banka_form()
        banka_w.txt_b_kod.setText("B99")
        banka_w.txt_b_ad.setText("TEST VAKIFBANK HESABI")
        banka_w.txt_b_iban.setText("TR99 0001 5000 0000 0000 0000 99")
        banka_w.save_banka_karti()
        self.app.processEvents()

        yeni_banka = next((b for b in self.repo.list_bankalar(self.f_bilanco) if b["kod"] == "B99"), None)
        self.assertIsNotNone(yeni_banka)
        self.assertEqual(yeni_banka["banka_adi"], "TEST VAKIFBANK HESABI")

        # 3. Banka Dekontu: Gelen Havale (+)
        banka_w.tabs.setCurrentIndex(0)
        b_idx = banka_w.cmb_banka.findData(yeni_banka["id"])
        self.assertGreaterEqual(b_idx, 0)
        banka_w.cmb_banka.setCurrentIndex(b_idx)
        banka_w.cmb_tur.setCurrentIndex(0)  # GELEN_HAVALE
        banka_w.spn_tutar.setValue(50000.0)
        banka_w.txt_ack.setText("Merkezden Fon Transferi")
        banka_w.save_hareket()
        self.app.processEvents()

        # 4. Banka Dekontu: Gönderilen Havale (-)
        banka_w.cmb_tur.setCurrentIndex(1)  # GIDEN_HAVALE
        banka_w.spn_tutar.setValue(12500.0)
        banka_w.txt_ack.setText("Tedarikçi EFT Ödemesi")
        banka_w.save_hareket()
        self.app.processEvents()

        # Banka Ekstresi hesaplamasını doğrula
        ekstre = self.repo.get_banka_ekstre(self.f_bilanco, banka_id=yeni_banka["id"])
        self.assertEqual(ekstre["toplam_giris"], 50000.0)
        self.assertEqual(ekstre["toplam_cikis"], 12500.0)
        self.assertEqual(ekstre["kapanis_bakiye"], 37500.0)

        # Hareket varken banka hesabı silinemez
        with self.assertRaises(ValueError):
            self.repo.delete_banka(yeni_banka["id"])

        win.close()

    def test_genel_muhasebe_kpis_and_voucher_print(self) -> None:
        """Aşama 6: Genel Muhasebe KPI kartları, Fiş girişi, mizan, resmi döküm ve raporlama testi."""
        win = MainWindow(self.repo, firma_id=self.f_bilanco)
        win.show()
        self.app.processEvents()

        gm_w = win.open_module("muhasebe")
        self.assertIsNotNone(gm_w)
        self.app.processEvents()

        # 1. 4 Mini KPI kartının varlığı ve başlatılması
        self.assertIsNotNone(gm_w.kpi_fisler)
        self.assertIsNotNone(gm_w.kpi_borc)
        self.assertIsNotNone(gm_w.kpi_alacak)
        self.assertIsNotNone(gm_w.kpi_kar)

        self.assertIn("Fiş", gm_w.lbl_kpi_fisler.text())
        self.assertIn("₺", gm_w.lbl_kpi_borc.text())
        self.assertIn("₺", gm_w.lbl_kpi_alacak.text())

        # 2. Fiş Girişi: 100 Kasa (Borç) 5.000 TL, 120 Alıcılar (Alacak) 5.000 TL
        gm_w.tabs.setCurrentIndex(0)
        gm_w.new_voucher()
        self.app.processEvents()

        gm_w.fis_grid.setItem(0, 0, QtWidgets.QTableWidgetItem("100.01"))
        gm_w.fis_grid.setItem(0, 1, QtWidgets.QTableWidgetItem("MERKEZ TL KASASI"))
        gm_w.fis_grid.setItem(0, 5, QtWidgets.QTableWidgetItem("Müşteri Tahsilatı"))
        gm_w.fis_grid.setItem(0, 6, QtWidgets.QTableWidgetItem("5000,00"))
        gm_w.fis_grid.setItem(0, 7, QtWidgets.QTableWidgetItem("0,00"))

        # Ctrl+B bakiye kapatma simülasyonu
        gm_w.cmb_kapatma_hesabi.setCurrentText("120.01")
        gm_w.kapat_fis_bakiyesi()
        self.app.processEvents()

        # Fiş dengede olmalı
        self.assertIn("DENGEDE", gm_w.lbl_fark.text())
        self.assertIn("5.000,00", gm_w.lbl_top_borc.text())
        self.assertIn("5.000,00", gm_w.lbl_top_alacak.text())

        # F2 ile Fişi kaydet
        gm_w.handle_f2()
        self.app.processEvents()

        # KPI kartlarının güncellendiğini doğrula
        self.assertIn("Fiş", gm_w.lbl_kpi_fisler.text())

        # 3. F8 Fiş Yazdır / PDF Testi
        gm_w.tabs.setCurrentIndex(1)  # Fiş Listesi
        gm_w.tbl_fis_listesi.selectRow(0)
        gm_w.print_current_voucher()
        self.app.processEvents()

        # 4. Mizan ve Yevmiye sekmeleri dökümü
        gm_w.tabs.setCurrentIndex(3)  # Mizan
        self.app.processEvents()
        self.assertGreater(gm_w.tbl_mizan.rowCount(), 0)

        gm_w.tabs.setCurrentIndex(4)  # Yevmiye
        self.app.processEvents()
        self.assertIn("Yevmiye", gm_w.txt_yevmiye_html.toHtml())

        # 5. Mali Tablolar (Bilanço & Gelir Tablosu)
        gm_w.tabs.setCurrentIndex(5)
        self.app.processEvents()
        html = gm_w.txt_mali_html.toHtml()
        self.assertIn("AYRINTILI BİLANÇO", html)
        self.assertIn("GELİR TABLOSU", html)

        win.close()

    def test_stok_module_kpis_filters_depo_and_envanter_reports(self) -> None:
        """Aşama 7: Stok modülü KPI kartları, filtreler, depo fişleri, kâr analizi ve envanter raporu testi."""
        win = MainWindow(self.repo, firma_id=self.f_bilanco)
        win.show()
        self.app.processEvents()

        stok_w = win.open_module("stok")
        self.assertIsNotNone(stok_w)
        self.app.processEvents()

        # 1. 4 Mini KPI kartının varlığı ve değerleri
        self.assertIsNotNone(stok_w.kpi_kart_sayisi)
        self.assertIsNotNone(stok_w.kpi_envanter)
        self.assertIsNotNone(stok_w.kpi_kritik)
        self.assertIsNotNone(stok_w.kpi_hareket)

        self.assertIn("Stok", stok_w.lbl_kpi_kartlar.text())
        self.assertIn("₺", stok_w.lbl_kpi_envanter.text())

        # 2. Yeni Stok Kartı Tanıtımı (STK-TEST)
        stok_w.new_stok_form()
        stok_w.txt_kod.setText("STK-TEST")
        stok_w.txt_ad.setText("TEST ÖZEL ÜRÜN")
        stok_w.txt_barkod.setText("869000000001")
        stok_w.spn_alis.setValue(100.0)
        stok_w.spn_satis.setValue(160.0)
        stok_w.spn_kritik.setValue(10.0)
        stok_w.save_stok()
        self.app.processEvents()

        yeni_stk = next((s for s in self.repo.list_stoklar(self.f_bilanco) if s["kod"] == "STK-TEST"), None)
        self.assertIsNotNone(yeni_stk)
        self.assertEqual(yeni_stk["ad"], "TEST ÖZEL ÜRÜN")

        # 3. Filtre Testleri
        stok_w._set_filter("KRITIK")
        self.app.processEvents()
        self.assertTrue(stok_w.btn_f_kritik.isChecked())

        stok_w._set_filter("TUMU")
        self.app.processEvents()
        self.assertTrue(stok_w.btn_f_tum.isChecked())

        # 4. Depo Fişi Girişi (+50 Adet Giriş)
        stok_w.tabs.setCurrentIndex(1)  # Stok Hareket Ekstresi
        stok_w.secili_stok_id = yeni_stk["id"]
        stok_w.refresh_ekstre()
        self.app.processEvents()

        stok_w.cmb_har_tur.setCurrentIndex(0)  # GIRIS
        stok_w.spn_har_miktar.setValue(50.0)
        stok_w.spn_har_fiyat.setValue(100.0)
        stok_w.txt_har_evrak.setText("SF-101")
        stok_w.txt_har_ack.setText("Açılış Depo Sayımı")
        stok_w.add_stok_fis()
        self.app.processEvents()

        # Ekstreyi doğrula
        ekstre = self.repo.get_stok_ekstre(yeni_stk["id"])
        self.assertEqual(len(ekstre), 1)
        self.assertEqual(ekstre[0]["giris_miktar"], 50.0)
        self.assertEqual(ekstre[0]["kalan_miktar"], 50.0)

        # Depo Çıkış Fişi (-10 Adet Çıkış)
        stok_w.cmb_har_tur.setCurrentIndex(1)  # CIKIS
        stok_w.spn_har_miktar.setValue(10.0)
        stok_w.spn_har_fiyat.setValue(100.0)
        stok_w.txt_har_evrak.setText("SF-102")
        stok_w.txt_har_ack.setText("Şubeye Sevkiyat")
        stok_w.add_stok_fis()
        self.app.processEvents()

        ekstre2 = self.repo.get_stok_ekstre(yeni_stk["id"])
        self.assertEqual(len(ekstre2), 2)
        self.assertEqual(ekstre2[1]["cikis_miktar"], 10.0)
        self.assertEqual(ekstre2[1]["kalan_miktar"], 40.0)

        # 5. Kâr Analizi Sekmesi Testi
        stok_w.tabs.setCurrentIndex(2)  # Maliyet ve Kâr Analizi
        self.app.processEvents()
        self.assertGreater(stok_w.tbl_analiz.rowCount(), 0)
        self.assertIn("POTANSİYEL BRÜT KÂR", stok_w.lbl_analiz_ozet.text())

        # 6. Resmi Envanter Raporu ve Ekstre Dökümü (PDF)
        stok_w.print_envanter()
        self.app.processEvents()
        stok_w.print_stok_ekstresi()
        self.app.processEvents()

        # 7. Hareketi olan stok kartı silinemez
        with self.assertRaises(ValueError):
            self.repo.delete_stok(yeni_stk["id"])

        win.close()

    def test_personel_bordro_module_kpis_batch_payroll_and_pusula(self) -> None:
        """Aşama 8: Personel Bordro modülü KPI kartları, filtreler, toplu bordro tahakkuku, muhasebe entegrasyonu ve ücret hesap pusulası testi."""
        win = MainWindow(self.repo, firma_id=self.f_bilanco)
        win.show()
        bordro_w = win.open_module("personel_bordro")
        self.assertIsInstance(bordro_w, PersonelBordroWidget)
        self.app.processEvents()

        # 1. 4 Mini KPI Kartının Varlığı ve Değerleri
        self.assertIn("Çalışan", bordro_w.lbl_kpi_personel.text())
        self.assertIn("₺", bordro_w.lbl_kpi_brut.text())
        self.assertIn("₺", bordro_w.lbl_kpi_net.text())
        self.assertIn("₺", bordro_w.lbl_kpi_maliyet.text())

        # 2. Yeni Personel Kartı Oluşturma ve Kaydetme
        bordro_w.new_personel_form()
        bordro_w.txt_sicil.setText("PER-999")
        bordro_w.txt_tc.setText("12345678901")
        bordro_w.txt_ad.setText("TEST PERSONELİ")
        bordro_w.txt_gorev.setText("Sistem Analisti")
        bordro_w.spn_brut.setValue(35000.0)
        bordro_w.save_personel()
        self.app.processEvents()

        personeller = self.repo.list_personeller(self.f_bilanco)
        yeni_per = next((p for p in personeller if p["sicil_no"] == "PER-999"), None)
        self.assertIsNotNone(yeni_per)
        self.assertEqual(yeni_per["ad_soyad"], "TEST PERSONELİ")
        self.assertEqual(yeni_per["brut_ucret"], 35000.0)

        # 3. Personel Filtreleri Testi
        bordro_w._set_personel_filter("AKTIF")
        self.app.processEvents()
        self.assertTrue(bordro_w.btn_f_aktif.isChecked())

        bordro_w._set_personel_filter("TUMU")
        self.app.processEvents()
        self.assertTrue(bordro_w.btn_f_tum.isChecked())

        # 4. Toplu Bordro Hesaplama ve Tahakkuk Fişi Entegrasyonu
        bordro_w.tabs.setCurrentIndex(1)  # Aylık Ücret Bordrosu Sekmesi
        bordro_w.cmb_donem_ay.setCurrentIndex(0)  # 01 - Ocak
        bordro_w.spn_donem_yil.setValue(2026)
        bordro_w.chk_entegre.setChecked(True)
        self.app.processEvents()

        bordro_w.calculate_all_payroll()
        self.app.processEvents()

        # Bordro kayıtlarını DB'den doğrula
        bordrolar = self.repo.list_bordrolar(self.f_bilanco, donem_ay=1, donem_yil=2026)
        self.assertGreaterEqual(len(bordrolar), 1)
        per_bordro = next((b for b in bordrolar if b["sicil_no"] == "PER-999"), None)
        self.assertIsNotNone(per_bordro)
        self.assertEqual(per_bordro["brut_kazanc"], 35000.0)
        self.assertGreater(per_bordro["net_odenen"], 0)
        self.assertGreater(per_bordro["toplam_isveren_maliyeti"], per_bordro["brut_kazanc"])

        # Otomatik Genel Muhasebe Tahakkuk Fişini doğrula
        fisler = self.repo.list_muhasebe_fisleri(self.f_bilanco)
        bordro_fisi = next((f for f in fisler if "Bordro Tahakkuku" in (f.get("aciklama") or "")), None)
        self.assertIsNotNone(bordro_fisi)

        # 5. Ücret Hesap Pusulası Önizleme ve Yazdırma (PDF)
        bordro_w.tabs.setCurrentIndex(2)  # Ücret Hesap Pusulası Sekmesi
        bordro_w.secili_bordro_id = per_bordro["id"]
        bordro_w.refresh_pusula()
        self.app.processEvents()

        pusula_html = bordro_w.txt_pusula_html.toHtml()
        self.assertIn("ÜCRET HESAP PUSULASI", pusula_html)
        self.assertIn("TEST PERSONELİ", pusula_html)

        bordro_w.print_pusula()
        self.app.processEvents()

        bordro_w.print_bordro()
        self.app.processEvents()

        # 6. Bordrosu olan personel silinemez (bütünlük kuralı)
        with self.assertRaises(ValueError):
            self.repo.delete_personel(yeni_per["id"])

        win.close()

    def test_beyannameler_module_kpis_kdv_tahakkuk_and_official_reports(self) -> None:
        """Aşama 9: Beyannameler modülü KPI kartları, 5 sekmeli mimari, KDV tahakkuk mahsup fişi, MUHSGK, Geçici Vergi ve Form Ba/Bs testleri."""
        win = MainWindow(self.repo, firma_id=self.f_bilanco)
        win.show()
        beyan_w = win.open_module("beyannameler")
        self.assertIsInstance(beyan_w, BeyannamelerModuleWidget)
        self.app.processEvents()

        # 1. 4 Mini Finansal KPI Kartının Varlığı ve Değerleri
        self.assertIn("₺", beyan_w.lbl_kpi_kdv.text())
        self.assertIn("₺", beyan_w.lbl_kpi_muhtasar.text())
        self.assertIn("₺", beyan_w.lbl_kpi_sgk.text())
        self.assertIn("₺", beyan_w.lbl_kpi_gecici.text())

        # 2. KDV-1 Sekmesi (Tab 0) ve Oran Dağılımı Tablosu
        beyan_w.tabs.setCurrentIndex(0)
        self.app.processEvents()
        self.assertEqual(beyan_w.tbl_kdv_oran.rowCount(), 4)
        self.assertEqual(beyan_w.tbl_kdv_oran.item(0, 0).text(), "%20")
        self.assertEqual(beyan_w.tbl_kdv_oran.item(3, 0).text(), "TOPLAM")
        self.assertIn("TL", beyan_w.txt_kdv_top_matrah.text())
        self.assertIn("TL", beyan_w.txt_kdv_top_hesaplanan.text())

        # 3. KDV Tahakkuk Mahsup Fişi Kesme (191/391 Kapatma, 360/190 Aktarma)
        # Dönem ayını Ocak olarak ayarla ve fişi kes
        beyan_w.cmb_donem_ay.setCurrentIndex(1)  # 01 - Ocak
        self.app.processEvents()

        # KDV mahsup fişini kes
        beyan_w.post_kdv_voucher()
        self.app.processEvents()

        # Muhasebe fişini DB'den doğrula
        fisler = self.repo.list_muhasebe_fisleri(self.f_bilanco)
        kdv_fisi = next((f for f in fisler if "KDV Tahakkuk" in (f.get("aciklama") or "") or "KDV-" in (f.get("evrak_no") or "")), None)
        self.assertIsNotNone(kdv_fisi)
        self.assertEqual(kdv_fisi["fis_turu"], "MAHSUP")

        # Fiş satırlarının dengesini doğrula
        fis_detay = self.repo.get_muhasebe_fisi(kdv_fisi["id"])
        self.assertIsNotNone(fis_detay)
        satirlar = fis_detay["satirlar"]
        top_borc = round(sum(float(s["borc"]) for s in satirlar), 2)
        top_alacak = round(sum(float(s["alacak"]) for s in satirlar), 2)
        self.assertGreater(top_borc, 0)
        self.assertAlmostEqual(top_borc, top_alacak, places=2)

        # 4. MUHSGK Sekmesi (Tab 1)
        beyan_w.tabs.setCurrentIndex(1)
        self.app.processEvents()
        self.assertIn("Çalışan", beyan_w.lbl_m_personel_sayisi.text())
        self.assertIn("TL", beyan_w.lbl_m_brut_ucret.text())
        self.assertEqual(beyan_w.tbl_sgk_primler.rowCount(), 4)

        # 5. Geçici Vergi Sekmesi (Tab 2)
        beyan_w.tabs.setCurrentIndex(2)
        self.app.processEvents()
        self.assertEqual(beyan_w.tbl_gecici.rowCount(), 8)
        self.assertIn("600 Brüt Satışlar Hasılatı", beyan_w.tbl_gecici.item(0, 0).text())
        self.assertIn("GEÇİCİ VERGİ", beyan_w.lbl_gecici_ozet.text())

        # 6. Form Ba & Form Bs Sekmesi (Tab 3)
        beyan_w.tabs.setCurrentIndex(3)
        self.app.processEvents()
        self.assertIsNotNone(beyan_w.tbl_ba)
        self.assertIsNotNone(beyan_w.tbl_bs)
        self.assertIn("GENEL", beyan_w.lbl_ba_ozet.text())
        self.assertIn("GENEL", beyan_w.lbl_bs_ozet.text())

        # 7. Resmi e-Beyanname Paketi (Tab 4) ve PDF Raporu
        beyan_w.tabs.setCurrentIndex(4)
        self.app.processEvents()
        beyan_html = beyan_w.viewer.toHtml()
        self.assertIn("KATMA DEĞER VERGİSİ BEYANNAMESİ", beyan_html)
        self.assertIn("MUHTASAR VE PRİM HİZMET", beyan_html)
        self.assertIn("GEÇİCİ VERGİ", beyan_html)
        self.assertIn("FORM Ba", beyan_html)
        self.assertIn("FORM Bs", beyan_html)

        beyan_w.print_beyanname()
        self.app.processEvents()

        win.close()

    def test_beyannameler_advanced_kdv2_muhsgk_gecici_babs_mutabakat_and_xml(self) -> None:
        """Zirve Yazılım Blog Standartlarında Beyannameler Modülü: KDV-2 Tevkifat, MUHSGK Vergi/SGK, Geçici Vergi, Ba-Bs Mutabakat Mektubu ve GİB BDP XML testi."""
        win = MainWindow(self.repo, firma_id=self.f_bilanco)
        win.show()
        beyan_w = win.open_module("beyannameler")
        self.assertIsInstance(beyan_w, BeyannamelerModuleWidget)
        self.app.processEvents()

        # 1. KDV-1 ve KDV-2 Tevkifat Testi
        beyan_w.tabs.setCurrentIndex(0)
        self.app.processEvents()
        self.assertGreaterEqual(beyan_w.tbl_kdv_tevkifat.rowCount(), 5)
        self.assertEqual(beyan_w.tbl_kdv_tevkifat.item(0, 0).text(), "601")
        self.assertIn("Yapım İşleri", beyan_w.tbl_kdv_tevkifat.item(0, 1).text())
        self.assertEqual(beyan_w.tbl_kdv_tevkifat.item(0, 2).text(), "4/10")

        # KDV-2 Tevkifat Mahsup Fişi Kesme
        beyan_w.post_kdv2_voucher()
        self.app.processEvents()
        fisler = self.repo.list_muhasebe_fisleri(self.f_bilanco)
        kdv2_fisi = next((f for f in fisler if "KDV2" in str(f.get("fis_no") or "") or "KDV-2" in str(f.get("aciklama") or "")), None)
        self.assertIsNotNone(kdv2_fisi)
        detay_kdv2 = self.repo.get_muhasebe_fisi(kdv2_fisi["id"])
        self.assertIsNotNone(detay_kdv2)
        top_b = round(sum(float(s["borc"]) for s in detay_kdv2["satirlar"]), 2)
        top_a = round(sum(float(s["alacak"]) for s in detay_kdv2["satirlar"]), 2)
        self.assertGreater(top_b, 0)
        self.assertAlmostEqual(top_b, top_a, places=2)

        # 2. MUHSGK Vergi Kodları ve Çalışanlar Listesi & Tahakkuk Fişi
        beyan_w.tabs.setCurrentIndex(1)
        beyan_w.cmb_donem_ay.setCurrentIndex(1)  # Ocak (Seed bordroları Ocak ayındadır)
        self.app.processEvents()
        self.assertEqual(beyan_w.tbl_muhsgk_kodlar.rowCount(), 5)
        self.assertEqual(beyan_w.tbl_muhsgk_kodlar.item(0, 0).text(), "011")
        self.assertEqual(beyan_w.tbl_muhsgk_kodlar.item(1, 0).text(), "012")
        self.assertEqual(beyan_w.tbl_muhsgk_kodlar.item(2, 0).text(), "021")
        self.assertEqual(beyan_w.tbl_muhsgk_kodlar.item(3, 0).text(), "041")
        self.assertEqual(beyan_w.tbl_muhsgk_kodlar.item(4, 0).text(), "TOPLAM")

        self.assertGreaterEqual(beyan_w.tbl_muhsgk_calisanlar.rowCount(), 1)
        self.assertIn("TL", beyan_w.tbl_muhsgk_calisanlar.item(0, 4).text())

        # MUHSGK Tahakkuk Mahsup Fişi Kesme
        beyan_w.post_muhsgk_voucher()
        self.app.processEvents()
        fisler = self.repo.list_muhasebe_fisleri(self.f_bilanco)
        muh_fisi = next((f for f in fisler if "MUH-" in str(f.get("fis_no") or "") or "MUHSGK" in str(f.get("aciklama") or "")), None)
        self.assertIsNotNone(muh_fisi)
        detay_muh = self.repo.get_muhasebe_fisi(muh_fisi["id"])
        top_b_muh = round(sum(float(s["borc"]) for s in detay_muh["satirlar"]), 2)
        top_a_muh = round(sum(float(s["alacak"]) for s in detay_muh["satirlar"]), 2)
        self.assertGreater(top_b_muh, 0)
        self.assertAlmostEqual(top_b_muh, top_a_muh, places=2)

        # 3. Geçici Vergi Çeyrek Seçimi, KKEG ve Fiş Kesme
        beyan_w.tabs.setCurrentIndex(2)
        self.app.processEvents()
        beyan_w.cmb_gecici_donem.setCurrentIndex(1)  # 2. Dönem
        beyan_w.spn_gecici_kkeg.setValue(1250.0)
        beyan_w.spn_gecici_zarar.setValue(250.0)
        self.app.processEvents()
        self.assertIn("KKEG", beyan_w.lbl_gecici_ozet.text())

        # Geçici Vergi Mahsup Fişi Kesme
        beyan_w.post_gecici_voucher()
        self.app.processEvents()
        fisler = self.repo.list_muhasebe_fisleri(self.f_bilanco)
        gv_fisi = next((f for f in fisler if "GV-" in str(f.get("fis_no") or "") or "Geçici Vergi" in str(f.get("aciklama") or "")), None)
        self.assertIsNotNone(gv_fisi)
        detay_gv = self.repo.get_muhasebe_fisi(gv_fisi["id"])
        top_b_gv = round(sum(float(s["borc"]) for s in detay_gv["satirlar"]), 2)
        top_a_gv = round(sum(float(s["alacak"]) for s in detay_gv["satirlar"]), 2)
        self.assertGreater(top_b_gv, 0)
        self.assertAlmostEqual(top_b_gv, top_a_gv, places=2)

        # 4. Form Ba-Bs Mutabakat Mektubu (PDF)
        beyan_w.tabs.setCurrentIndex(3)
        self.app.processEvents()
        beyan_w.print_ba_mutabakat()
        beyan_w.print_bs_mutabakat()
        self.app.processEvents()

        # 5. Yıllık Gelir & Kurumlar Vergisi (0001 / 0010) + Raporlar sekmesi
        self.assertEqual(beyan_w.tabs.count(), 8)
        beyan_w.tabs.setCurrentIndex(4)
        self.app.processEvents()
        self.assertIn("KURUMLAR", beyan_w.lbl_yillik_ozet.text().upper())
        beyan_w.post_yillik_kv_voucher()
        self.app.processEvents()
        fisler = self.repo.list_muhasebe_fisleri(self.f_bilanco)
        kv_fisi = next((f for f in fisler if "KV-" in str(f.get("fis_no") or "") or "Kurumlar Vergisi" in str(f.get("aciklama") or "")), None)
        self.assertIsNotNone(kv_fisi)
        detay_kv = self.repo.get_muhasebe_fisi(kv_fisi["id"])
        top_b_kv = round(sum(float(s["borc"]) for s in detay_kv["satirlar"]), 2)
        top_a_kv = round(sum(float(s["alacak"]) for s in detay_kv["satirlar"]), 2)
        self.assertGreater(top_b_kv, 0)
        self.assertAlmostEqual(top_b_kv, top_a_kv, places=2)

        # 6. Diğer Beyannameler (Damga, Konaklama, ÖTV 1-4, Turizm, GEKAP)
        beyan_w.tabs.setCurrentIndex(5)
        self.app.processEvents()
        self.assertEqual(beyan_w.tbl_diger_beyan.rowCount(), 8)
        beyan_w.post_damga_voucher()
        beyan_w.post_konaklama_voucher()
        self.app.processEvents()

        # 7. GİB BDP e-Beyanname XML Çıktıları
        beyan_w.tabs.setCurrentIndex(6)
        self.app.processEvents()

        for gorunum_idx, kod in [
            (1, "KDV1"),
            (2, "MUHSGK"),
            (3, "GECICI"),
            (4, "BABS"),
            (5, "KURUMLAR"),
            (6, "YGV"),
            (7, "DAMGA"),
            (8, "KONAKLAMA"),
        ]:
            beyan_w.cmb_paket_gorunum.setCurrentIndex(gorunum_idx)
            self.app.processEvents()
            xml_text = beyan_w.viewer.toPlainText()
            self.assertIn('<?xml version="1.0"', xml_text)
            self.assertIn(kod, xml_text)
            self.assertIn('ebeyanname:Beyanname', xml_text)

        beyan_w.export_bdp_xml()
        self.app.processEvents()

        win.close()

    def test_sinav_egitim_modu_rubric_evaluation_backup_and_reset(self) -> None:
        """Aşama 10: Eğitim & Sınav Modu, 3 sekmeli mimari, otomatik notlandırma rubriği, veri yedekleme ve sıfırlama testi."""
        win = MainWindow(self.repo, firma_id=self.f_bilanco)
        win.show()
        self.app.processEvents()

        # 1. Sınav & Eğitim Merkezi Dialogunun Açılması
        dlg = SinavEgitimMerkeziDialog(self.repo, aktif_firma_id=self.f_bilanco, parent=win)
        self.assertEqual(dlg.tabs.count(), 3)
        self.app.processEvents()

        # 2. Yeni Öğrenci Sınav Firması Oluşturma (Tab 0)
        dlg.tabs.setCurrentIndex(0)
        dlg.txt_ogrenci_ad.setText("MEHMET DEMİR")
        dlg.txt_okul_no.setText("105 - 11/A")
        dlg.txt_sinav_kod.setText("SNV-99")
        dlg.chk_bos_tdhp.setChecked(True)
        dlg.create_sinav_firmasi()
        self.app.processEvents()

        # Firmanın oluştuğunu doğrula
        firmalar = self.repo.list_firmalar()
        sinav_f = next((f for f in firmalar if f["kisa_kod"] == "SNV-99"), None)
        self.assertIsNotNone(sinav_f)
        self.assertIn("MEHMET DEMİR", sinav_f["unvan"])
        self.assertEqual(dlg.firma_id, sinav_f["id"])

        # 3. Sınav Değerlendirme ve Not Tutanağı (Tab 1)
        dlg.tabs.setCurrentIndex(1)
        dlg.refresh_degerlendirme()
        self.app.processEvents()

        self.assertIn("İncelenen Sınav Firması", dlg.lbl_aktif_firma_bilgi.text())
        self.assertIn("TOPLAM PUAN", dlg.lbl_puan_kart.text())
        self.assertEqual(dlg.tbl_puanlama.rowCount(), 5)

        # Resmi Not Tutanağı HTML ve PDF Çıktı Testi
        tutanak_html = dlg._generate_sinav_tutanagi_html()
        self.assertIn("RESMİ SINAV VE EĞİTİM DEĞERLENDİRME TUTANAĞI", tutanak_html)
        self.assertIn("MEHMET DEMİR", tutanak_html)
        self.assertIn("DERS ÖĞRETMENİ / SINAV KOMİSYONU", tutanak_html)

        dlg.print_sinav_tutanagi()
        self.app.processEvents()

        # 4. Veri Güvenliği, Yedekleme ve Sıfırlama (Tab 2)
        dlg.tabs.setCurrentIndex(2)
        self.app.processEvents()

        # Bilanço firmasında bir hareket oluştur ve temizleme testi yap
        test_f_id = self.f_bilanco
        fisler_once = self.repo.list_muhasebe_fisleri(test_f_id)
        self.assertGreater(len(fisler_once), 0)

        # Veri temizleme testi (clear_firma_hareketleri)
        self.repo.clear_firma_hareketleri(test_f_id)
        fisler_sonra = self.repo.list_muhasebe_fisleri(test_f_id)
        self.assertEqual(len(fisler_sonra), 0)

        # Fakat firma kartı ve Tekdüzen Hesap Planı korunmalı
        firma_hala_var = self.repo.get_firma(test_f_id)
        self.assertIsNotNone(firma_hala_var)
        hp = self.repo.list_hesap_plani(test_f_id)
        self.assertGreater(len(hp), 0)

        dlg.close()
        win.close()

    def test_cek_senet_bordro_coklu_cek_ve_senet_integration_and_ui(self) -> None:
        """Çek ve Senet modülü: Bir bordroda birden fazla çek, birden fazla senet veya karma giriş, ortalama vade, cari ve muhasebe entegrasyonu testi."""
        win = MainWindow(self.repo, firma_id=self.f_bilanco)
        win.show()
        cs_w = win.open_module("cek_senet")
        self.assertIsInstance(cs_w, CekSenetModuleWidget)
        self.app.processEvents()

        # 1. Mini KPI kartlarının doğrulanması
        self.assertIn("PORTFÖYDEKİ ÇEKLER", cs_w.lbl_kpi_cek["widget"].findChild(QtWidgets.QLabel).text())
        self.assertIn("PORTFÖYDEKİ SENETLER", cs_w.lbl_kpi_senet["widget"].findChild(QtWidgets.QLabel).text())

        # 2. Yeni Bordro Girişi: Aynı bordroda 2 Çek + 2 Senet (Toplam 4 Evrak)
        cs_w.new_bordro_form()
        cs_w.txt_bordro_no.setText("BRD-2026-TEST")
        cs_w.dt_bordro_tarih.setDate(QtCore.QDate(2026, 2, 1))

        # Cari seçimi (Alıcı müşteri)
        cariler = self.repo.list_cariler(self.f_bilanco)
        c_alici = next(c["id"] for c in cariler if "ALICI" in c["unvan"].upper() or "EĞİTİM" in c["unvan"].upper())
        c_idx = cs_w.cmb_bordro_cari.findData(c_alici)
        self.assertGreaterEqual(c_idx, 0)
        cs_w.cmb_bordro_cari.setCurrentIndex(c_idx)

        # Tabloyu temizle ve 2 Çek + 2 Senet ekle
        cs_w.clear_kalem_table()
        # Çek 1: 40.000 TL, 45 gün sonra
        cs_w.add_kalem_row("MUSTERI_CEKI", "CK-001", "774101", "2026-03-18", 40000.0, "GARANTİ BBVA", "Kadıköy", "TR11", "Müşteri A")
        # Çek 2: 60.000 TL, 75 gün sonra
        cs_w.add_kalem_row("MUSTERI_CEKI", "CK-002", "774102", "2026-04-17", 60000.0, "İŞ BANKASI", "Beşiktaş", "TR22", "Müşteri A")
        # Senet 1: 25.000 TL, 60 gün sonra
        cs_w.add_kalem_row("MUSTERI_SENEDI", "SN-001", "SNT-101", "2026-04-02", 25000.0, "İSTANBUL", "", "", "Müşteri A")
        # Senet 2: 35.000 TL, 90 gün sonra
        cs_w.add_kalem_row("MUSTERI_SENEDI", "SN-002", "SNT-102", "2026-05-02", 35000.0, "ANKARA", "", "", "Müşteri A")
        self.app.processEvents()

        # 3. Canlı Özet Hesaplamalarının Doğrulanması
        self.assertIn("2 Adet", cs_w.lbl_sum_cek.text())
        self.assertIn("100.000,00", cs_w.lbl_sum_cek.text())
        self.assertIn("2 Adet", cs_w.lbl_sum_senet.text())
        self.assertIn("60.000,00", cs_w.lbl_sum_senet.text())
        self.assertIn("160.000,00", cs_w.lbl_sum_genel.text())
        self.assertIn("4 Belge", cs_w.lbl_sum_genel.text())
        self.assertIn("Gün", cs_w.lbl_sum_ort_vade.text())

        # 4. Bordroyu Kaydet ve Entegrasyonu Doğrula
        cs_w.save_bordro()
        self.app.processEvents()
        self.assertIsNotNone(cs_w.secili_bordro_id)

        # Veritabanı Bordro Kaydı Denetimi
        bordro = self.repo.get_cek_senet_bordro(cs_w.secili_bordro_id)
        self.assertIsNotNone(bordro)
        self.assertEqual(bordro["bordro_no"], "BRD-2026-TEST")
        self.assertEqual(bordro["belge_adedi"], 4)
        self.assertEqual(bordro["cek_adedi"], 2)
        self.assertEqual(bordro["senet_adedi"], 2)
        self.assertEqual(bordro["cek_toplam"], 100000.0)
        self.assertEqual(bordro["senet_toplam"], 60000.0)
        self.assertEqual(bordro["toplam_tutar"], 160000.0)
        self.assertGreater(bordro["ortalama_vade_gun"], 0)
        self.assertEqual(len(bordro["kalemler"]), 4)

        # Cari Hareket Denetimi (Alacak = 160.000 TL)
        cari_hrk = self.repo.conn.execute(
            "SELECT * FROM cari_hareketler WHERE kaynak_modul = 'CEKSENET_BORDRO' AND kaynak_id = ?",
            (cs_w.secili_bordro_id,),
        ).fetchone()
        self.assertIsNotNone(cari_hrk)
        self.assertEqual(float(cari_hrk["alacak"]), 160000.0)
        self.assertEqual(float(cari_hrk["borc"]), 0.0)
        self.assertIn("2 Çek, 2 Senet", cari_hrk["aciklama"])

        # Genel Muhasebe Mahsup Fişi Denetimi (101 Çek Borç: 100.000 TL, 121 Senet Borç: 60.000 TL, 120 Cari Alacak: 160.000 TL)
        mf_row = self.repo.conn.execute(
            "SELECT * FROM muhasebe_fisleri WHERE kaynak_modul = 'CEKSENET_BORDRO' AND kaynak_id = ?",
            (cs_w.secili_bordro_id,),
        ).fetchone()
        self.assertIsNotNone(mf_row)
        fis_id = int(mf_row["id"])
        satirlar = self.repo.conn.execute("SELECT * FROM muhasebe_fis_satirlari WHERE fis_id = ?", (fis_id,)).fetchall()
        top_borc = round(sum(float(s["borc"]) for s in satirlar), 2)
        top_alacak = round(sum(float(s["alacak"]) for s in satirlar), 2)
        self.assertEqual(top_borc, 160000.0)
        self.assertEqual(top_alacak, 160000.0)
        self.assertEqual(top_borc, top_alacak)

        # Resmi A4/PDF Bordro Çıktısı Doğrulaması
        html = cs_w._generate_bordro_html(cs_w.secili_bordro_id)
        self.assertIn("RESMİ ÇEK / SENET", html)
        self.assertIn("BORDRO KAPSAMINDAKİ ÇEK VE SENET LİSTESİ", html)
        self.assertIn("ÇEKLER TOPLAMI (2 ADET)", html)
        self.assertIn("SENETLER TOPLAMI (2 ADET)", html)
        self.assertIn("160.000,00 ₺", html)
        self.assertIn("YÜZALTMIŞBİN TL", html)
        self.assertIn("TESLİM EDEN", html)
        self.assertIn("TESLİM ALAN", html)

        # 5. Bordro Detayı İnceleme ve Düzenleme Testi
        cs_w.tabs.setCurrentIndex(0)
        cs_w.tbl_bordrolar.selectRow(0)
        cs_w.edit_selected_bordro()
        self.assertEqual(cs_w.tbl_kalemler.rowCount(), 4)

        cs_w.close()
        win.close()

    def test_personel_bordro_advanced_ozluk_puantaj_kidem_ihbar_and_banka_reports(self) -> None:
        """Personel Bordro modülü: Detaylı özlük kartları, puantaj/mesai/avans bordrosu, kıdem/ihbar tazminat motoru ve banka maaş listesi testi."""
        win = MainWindow(self.repo, firma_id=self.f_bilanco)
        win.show()
        bordro_w = win.open_module("personel_bordro")
        self.assertIsInstance(bordro_w, PersonelBordroWidget)
        self.app.processEvents()

        # 1. Gelişmiş Özlük Kartı Oluşturma ve Kaydetme
        bordro_w.new_personel_form()
        bordro_w.txt_sicil.setText("PER-077")
        bordro_w.txt_tc.setText("11122233344")
        bordro_w.txt_ad.setText("KEMAL SUNAL")
        bordro_w.cmb_departman.setCurrentText("AR-GE / Bilgi İşlem")
        bordro_w.txt_gorev.setText("Kıdemli Yazılım Mimarı")
        bordro_w.dt_ise_giris.setDate(QtCore.QDate(2023, 1, 15))
        bordro_w.spn_brut.setValue(48000.0)
        bordro_w.txt_banka_adi.setText("İŞ BANKASI")
        bordro_w.txt_iban.setText("TR550006400000998877665544")
        bordro_w.txt_telefon.setText("0533 111 2233")
        bordro_w.txt_email.setText("kemal.sunal@zirveteknoloji.com.tr")
        bordro_w.save_personel()
        self.app.processEvents()

        p = next((x for x in self.repo.list_personeller(self.f_bilanco) if x["sicil_no"] == "PER-077"), None)
        self.assertIsNotNone(p)
        self.assertEqual(p["departman"], "AR-GE / Bilgi İşlem")
        self.assertEqual(p["iban"], "TR550006400000998877665544")
        self.assertEqual(p["brut_ucret"], 48000.0)

        # 2. Puantaj, Fazla Mesai, Ek Kazanç ve Avans Kesintili Bordro Tahakkuku
        bordro_w.tabs.setCurrentIndex(1)  # Puantaj & Bordro Sekmesi
        bordro_w.cmb_donem_ay.setCurrentIndex(1)  # 02 - Şubat
        bordro_w.spn_donem_yil.setValue(2026)
        
        idx = bordro_w.cmb_personel.findData(p["id"])
        self.assertGreaterEqual(idx, 0)
        bordro_w.cmb_personel.setCurrentIndex(idx)
        
        bordro_w.spn_gun.setValue(30)
        bordro_w.spn_mesai_saat.setValue(10.0)  # 10 saat fazla mesai
        self.assertGreater(bordro_w.spn_mesai_ucret.value(), 0.0)
        bordro_w.spn_ek_kazanc.setValue(2500.0)  # Yol + yemek yardımı
        bordro_w.spn_avans.setValue(3000.0)  # Avans kesintisi
        bordro_w.spn_bes.setValue(1000.0)  # Bireysel Emeklilik
        bordro_w.chk_entegre.setChecked(True)
        self.app.processEvents()

        bordro_w.calculate_payroll()
        self.app.processEvents()

        b_rows = self.repo.list_bordrolar(self.f_bilanco, donem_ay=2, donem_yil=2026)
        p_bordro = next((b for b in b_rows if b["personel_id"] == p["id"]), None)
        self.assertIsNotNone(p_bordro)
        self.assertGreater(p_bordro["brut_kazanc"], 48000.0)
        self.assertEqual(p_bordro["kesinti_avans"], 3000.0)
        self.assertEqual(p_bordro["kesinti_bes"], 1000.0)
        self.assertGreater(p_bordro["net_odenen"], 0.0)

        # Otomatik muhasebe mahsup fişinin borç-alacak eşitliği
        mf_row = self.repo.conn.execute(
            "SELECT * FROM muhasebe_fisleri WHERE kaynak_modul = 'BORDRO' AND kaynak_id = ?",
            (p_bordro["id"],),
        ).fetchone()
        self.assertIsNotNone(mf_row)
        fis_lines = self.repo.conn.execute("SELECT * FROM muhasebe_fis_satirlari WHERE fis_id = ?", (mf_row["id"],)).fetchall()
        top_borc = round(sum(float(s["borc"]) for s in fis_lines), 2)
        top_alacak = round(sum(float(s["alacak"]) for s in fis_lines), 2)
        self.assertEqual(top_borc, top_alacak)

        # 3. Kıdem ve İhbar Tazminatı Hesaplama Motoru (Sekme 4)
        bordro_w.tabs.setCurrentIndex(3)  # Kıdem & İhbar Sekmesi
        idx_taz = bordro_w.cmb_taz_personel.findData(p["id"])
        self.assertGreaterEqual(idx_taz, 0)
        bordro_w.cmb_taz_personel.setCurrentIndex(idx_taz)
        bordro_w.dt_taz_cikis.setDate(QtCore.QDate(2026, 3, 31))  # 2023-01-15'ten 2026-03-31'e: 3 Yıl 2 Ay
        bordro_w.cmb_fesih.setCurrentIndex(0)  # İşveren Feshi
        bordro_w.spn_taz_ek.setValue(3500.0)
        self.app.processEvents()

        bordro_w.calculate_tazminat()
        self.app.processEvents()

        taz = bordro_w._aktif_tazminat_sonucu
        self.assertIsNotNone(taz)
        self.assertEqual(taz["hizmet_yil"], 3)
        self.assertTrue(taz["kidem_hak_eder"])
        self.assertTrue(taz["ihbar_hak_eder"])
        self.assertEqual(taz["ihbar_hafta"], 8)  # 3 yıldan fazla çalışan için 8 hafta ihbar
        self.assertEqual(taz["ihbar_gun"], 56)
        self.assertTrue(taz["tavan_asildi"])  # 48.000 + 3.500 = 51.500 TL > 41.828,42 TL tavan
        self.assertAlmostEqual(taz["kideme_esas_ucret"], 41828.42, places=2)
        self.assertGreater(taz["net_kidem"], 0.0)
        self.assertGreater(taz["net_ihbar"], 0.0)
        self.assertGreater(taz["toplam_net_tazminat"], 0.0)

        bordro_w.print_tazminat()
        self.app.processEvents()

        # 4. Resmi Dökümler (Sekme 3): Ücret Pusulası, İcmal ve Banka Listesi
        bordro_w.tabs.setCurrentIndex(2)
        bordro_w.secili_bordro_id = p_bordro["id"]

        # Banka Maaş Listesi
        bordro_w.cmb_rapor_tipi.setCurrentIndex(2)  # BANKA
        self.app.processEvents()
        banka_html = bordro_w.txt_pusula_html.toHtml()
        self.assertIn("BANKA PERSONEL MAAŞ ÖDEME TALİMATI", banka_html)
        self.assertIn("TR550006400000998877665544", banka_html)
        self.assertIn("KEMAL SUNAL", banka_html)

        # Aylık Bordro İcmal Cetveli
        bordro_w.cmb_rapor_tipi.setCurrentIndex(1)  # ICMAL
        self.app.processEvents()
        icmal_html = bordro_w.txt_pusula_html.toHtml()
        self.assertIn("AYLIK ÜCRET BORDROSU İCMAL CETVELİ", icmal_html)

        # Ücret Hesap Pusulası
        bordro_w.cmb_rapor_tipi.setCurrentIndex(0)  # PUSULA
        self.app.processEvents()
        pusula_html = bordro_w.txt_pusula_html.toHtml()
        self.assertIn("ÜCRET HESAP PUSULASI", pusula_html)
        self.assertIn("KEMAL SUNAL", pusula_html)

        bordro_w.print_active_report()
        self.app.processEvents()

        bordro_w.close()
        win.close()

    def test_all_modules_right_click_context_menus(self) -> None:
        """Tüm ön ve genel muhasebe modüllerinde sağ tuş bağlam menüleri (Context Menu) işlevsellik testi."""
        win = MainWindow(self.repo, firma_id=self.f_bilanco)
        win.show()
        self.app.processEvents()

        # 1. Cari Modülü Sağ Tuş Menüsü
        cari_w = win.open_module("cari")
        self.assertEqual(cari_w.tbl_cari.contextMenuPolicy(), QtCore.Qt.ContextMenuPolicy.CustomContextMenu)
        self.assertEqual(cari_w.tbl_ekstre.contextMenuPolicy(), QtCore.Qt.ContextMenuPolicy.CustomContextMenu)
        m_cari = cari_w._on_cari_context_menu(QtCore.QPoint(10, 10))
        self.assertGreaterEqual(len(m_cari.actions()), 8)
        m_ekstre = cari_w._on_ekstre_context_menu(QtCore.QPoint(10, 10))
        self.assertGreaterEqual(len(m_ekstre.actions()), 3)

        # 2. Stok Modülü Sağ Tuş Menüsü ve Raf Barkod Etiketi
        stok_w = win.open_module("stok")
        self.assertEqual(stok_w.tbl_stok.contextMenuPolicy(), QtCore.Qt.ContextMenuPolicy.CustomContextMenu)
        self.assertEqual(stok_w.tbl_ekstre.contextMenuPolicy(), QtCore.Qt.ContextMenuPolicy.CustomContextMenu)
        m_stok = stok_w._on_stok_context_menu(QtCore.QPoint(10, 10))
        self.assertGreaterEqual(len(m_stok.actions()), 7)
        m_sh = stok_w._on_stok_hareket_context_menu(QtCore.QPoint(10, 10))
        self.assertGreaterEqual(len(m_sh.actions()), 3)
        stok_w.print_barkod_etiketi()

        # 3. Fatura Modülü Sağ Tuş Menüsü
        fat_w = win.open_module("fatura")
        self.assertEqual(fat_w.tbl_faturalar.contextMenuPolicy(), QtCore.Qt.ContextMenuPolicy.CustomContextMenu)
        self.assertEqual(fat_w.tbl_kalemler.contextMenuPolicy(), QtCore.Qt.ContextMenuPolicy.CustomContextMenu)
        m_fat = fat_w._on_faturalar_context_menu(QtCore.QPoint(10, 10))
        self.assertGreaterEqual(len(m_fat.actions()), 6)
        m_kalem = fat_w._on_kalemler_context_menu(QtCore.QPoint(10, 10))
        self.assertGreaterEqual(len(m_kalem.actions()), 5)

        # 4. Kasa Modülü Sağ Tuş Menüsü
        kasa_w = win.open_module("kasa")
        self.assertEqual(kasa_w.table.contextMenuPolicy(), QtCore.Qt.ContextMenuPolicy.CustomContextMenu)
        self.assertEqual(kasa_w.tbl_kasalar.contextMenuPolicy(), QtCore.Qt.ContextMenuPolicy.CustomContextMenu)
        m_kasa_h = kasa_w._on_hareket_context_menu(QtCore.QPoint(10, 10))
        self.assertGreaterEqual(len(m_kasa_h.actions()), 5)
        m_kasa_c = kasa_w._on_kasa_card_context_menu(QtCore.QPoint(10, 10))
        self.assertGreaterEqual(len(m_kasa_c.actions()), 5)

        # 5. Banka Modülü Sağ Tuş Menüsü
        banka_w = win.open_module("banka")
        self.assertEqual(banka_w.table.contextMenuPolicy(), QtCore.Qt.ContextMenuPolicy.CustomContextMenu)
        self.assertEqual(banka_w.tbl_bankalar.contextMenuPolicy(), QtCore.Qt.ContextMenuPolicy.CustomContextMenu)
        m_bnk_h = banka_w._on_hareket_context_menu(QtCore.QPoint(10, 10))
        self.assertGreaterEqual(len(m_bnk_h.actions()), 5)
        m_bnk_c = banka_w._on_banka_card_context_menu(QtCore.QPoint(10, 10))
        self.assertGreaterEqual(len(m_bnk_c.actions()), 5)

        # 6. Genel Muhasebe Modülü Sağ Tuş Menüsü
        gm_w = win.open_module("muhasebe")
        self.assertEqual(gm_w.tbl_fis_listesi.contextMenuPolicy(), QtCore.Qt.ContextMenuPolicy.CustomContextMenu)
        self.assertEqual(gm_w.fis_grid.contextMenuPolicy(), QtCore.Qt.ContextMenuPolicy.CustomContextMenu)
        self.assertEqual(gm_w.tbl_tdhp.contextMenuPolicy(), QtCore.Qt.ContextMenuPolicy.CustomContextMenu)
        self.assertEqual(gm_w.tbl_mizan.contextMenuPolicy(), QtCore.Qt.ContextMenuPolicy.CustomContextMenu)
        m_gm_fl = gm_w._on_fis_listesi_context_menu(QtCore.QPoint(10, 10))
        self.assertGreaterEqual(len(m_gm_fl.actions()), 8)
        m_gm_gr = gm_w._on_fis_grid_context_menu(QtCore.QPoint(10, 10))
        self.assertGreaterEqual(len(m_gm_gr.actions()), 5)
        m_gm_hp = gm_w._on_tdhp_context_menu(QtCore.QPoint(10, 10))
        self.assertGreaterEqual(len(m_gm_hp.actions()), 3)
        m_gm_mz = gm_w._on_mizan_context_menu(QtCore.QPoint(10, 10))
        self.assertGreaterEqual(len(m_gm_mz.actions()), 3)

        # 7. Çek & Senet Modülü Sağ Tuş Menüsü
        cek_w = win.open_module("cek_senet")
        self.assertEqual(cek_w.tbl_bordrolar.contextMenuPolicy(), QtCore.Qt.ContextMenuPolicy.CustomContextMenu)
        self.assertEqual(cek_w.tbl_kalemler.contextMenuPolicy(), QtCore.Qt.ContextMenuPolicy.CustomContextMenu)
        self.assertEqual(cek_w.tbl_portfoy.contextMenuPolicy(), QtCore.Qt.ContextMenuPolicy.CustomContextMenu)
        m_cek_b = cek_w._on_bordrolar_context_menu(QtCore.QPoint(10, 10))
        self.assertGreaterEqual(len(m_cek_b.actions()), 6)
        m_cek_k = cek_w._on_kalemler_context_menu(QtCore.QPoint(10, 10))
        self.assertGreaterEqual(len(m_cek_k.actions()), 3)
        m_cek_p = cek_w._on_portfoy_context_menu(QtCore.QPoint(10, 10))
        self.assertGreaterEqual(len(m_cek_p.actions()), 3)

        # 8. Personel & Bordro Modülü Sağ Tuş Menüsü
        pb_w = win.open_module("bordro")
        self.assertEqual(pb_w.tbl_personeller.contextMenuPolicy(), QtCore.Qt.ContextMenuPolicy.CustomContextMenu)
        self.assertEqual(pb_w.tbl_bordro.contextMenuPolicy(), QtCore.Qt.ContextMenuPolicy.CustomContextMenu)
        m_pb_per = pb_w._on_personeller_context_menu(QtCore.QPoint(10, 10))
        self.assertGreaterEqual(len(m_pb_per.actions()), 8)
        m_pb_brd = pb_w._on_bordro_context_menu(QtCore.QPoint(10, 10))
        self.assertGreaterEqual(len(m_pb_brd.actions()), 6)

        # 9. Beyannameler Modülü Sağ Tuş Menüsü
        beyan_w = win.open_module("beyanname")
        self.assertEqual(beyan_w.tbl_ba.contextMenuPolicy(), QtCore.Qt.ContextMenuPolicy.CustomContextMenu)
        self.assertEqual(beyan_w.tbl_bs.contextMenuPolicy(), QtCore.Qt.ContextMenuPolicy.CustomContextMenu)
        self.assertEqual(beyan_w.tbl_kdv_tevkifat.contextMenuPolicy(), QtCore.Qt.ContextMenuPolicy.CustomContextMenu)
        self.assertEqual(beyan_w.tbl_muhsgk_calisanlar.contextMenuPolicy(), QtCore.Qt.ContextMenuPolicy.CustomContextMenu)
        m_by_ba = beyan_w._on_ba_context_menu(QtCore.QPoint(10, 10))
        self.assertGreaterEqual(len(m_by_ba.actions()), 2)
        m_by_bs = beyan_w._on_bs_context_menu(QtCore.QPoint(10, 10))
        self.assertGreaterEqual(len(m_by_bs.actions()), 2)
        m_by_tev = beyan_w._on_kdv_tevkifat_context_menu(QtCore.QPoint(10, 10))
        self.assertGreaterEqual(len(m_by_tev.actions()), 1)
        m_by_sgk = beyan_w._on_muhsgk_calisanlar_context_menu(QtCore.QPoint(10, 10))
        self.assertGreaterEqual(len(m_by_sgk.actions()), 2)

        # 10. İşletme Defteri Modülü Sağ Tuş Menüsü
        win_isl = MainWindow(self.repo, firma_id=self.f_isletme)
        win_isl.show()
        self.app.processEvents()
        isl_w = win_isl.open_module("isletme")
        self.assertEqual(isl_w.grid_gider.table.contextMenuPolicy(), QtCore.Qt.ContextMenuPolicy.CustomContextMenu)
        self.assertEqual(isl_w.grid_gelir.table.contextMenuPolicy(), QtCore.Qt.ContextMenuPolicy.CustomContextMenu)
        m_isl_gid = isl_w.grid_gider._on_table_context_menu(QtCore.QPoint(10, 10))
        self.assertGreaterEqual(len(m_isl_gid.actions()), 6)
        m_isl_gel = isl_w.grid_gelir._on_table_context_menu(QtCore.QPoint(10, 10))
        self.assertGreaterEqual(len(m_isl_gel.actions()), 6)

        win_isl.close()
        win.close()

    def test_satici_plasiyer_yonetimi_and_performans_raporu(self):
        """Zirve Finansman: Satıcı/Plasiyer tanımlama, cari/fatura/kasa entegrasyonu ve performans raporu testi."""
        from zirvepardus.ui.main_window import ZirveSaticiYonetimiDialog

        # 1. Satıcı Ekleme / Güncelleme / Listeleme
        s1_id = self.repo.upsert_satici(
            firma_id=self.f_bilanco,
            kod="SAT02",
            ad_soyad="AYŞE DEMİR (EGE BÖLGE)",
            telefon="05441112233",
            eposta="ayse@example.com",
            komisyon_orani=5.0,
            aktif=True,
        )
        self.assertGreater(s1_id, 0)
        saticilar = self.repo.list_saticilar(self.f_bilanco)
        satici_kodlari = [s["kod"] for s in saticilar]
        self.assertIn("SAT01", satici_kodlari)
        self.assertIn("SAT02", satici_kodlari)

        # 2. Cari Karta Satıcı Atama
        cari_id = self.repo.upsert_cari(
            firma_id=self.f_bilanco,
            kod="CRI-SATICI-TEST",
            unvan="TEST SATICI VE MÜŞTERİ A.Ş.",
            cari_tipi="ALICI",
            satici_kodu="SAT02",
        )
        cari = self.repo.get_cari(cari_id)
        self.assertEqual(cari["satici_kodu"], "SAT02")

        # 3. Faturada Cari Satıcısının Otomatik Çekilmesi ve Komisyonlu Satış
        fat_id = self.repo.save_fatura(
            firma_id=self.f_bilanco,
            fatura_turu="SATIS",
            fatura_no="SAT-2026-001",
            tarih="2026-03-15",
            cari_id=cari_id,
            satici_kodu="",  # Boş verilirse cari kartından SAT02 almalı
            kalemler=[
                {
                    "stok_id": 1,
                    "miktar": 10.0,
                    "birim_fiyat": 1000.0,
                    "iskonto_orani": 0.0,
                    "kdv_orani": 20.0,
                }
            ],
            entegre_et=True,
        )
        fat = self.repo.get_fatura_detay(fat_id)
        self.assertIsNotNone(fat)
        self.assertEqual(fat["satici_kodu"], "SAT02")

        # 4. Kasa Tahsilatında Satıcı Kodunun İşlenmesi
        kasalar = self.repo.list_kasalar(self.f_bilanco)
        kasa_id = kasalar[0]["id"]
        self.repo.save_kasa_hareketi(
            firma_id=self.f_bilanco,
            kasa_id=kasa_id,
            tarih="2026-03-16",
            makbuz_no="MAK-SAT-01",
            islem_yonu="GIRIS",
            tutar=6000.0,
            aciklama="Ayşe Demir tahsilatı",
            cari_id=cari_id,
            satici_kodu="SAT02",
            entegre_et=False,
        )

        # 5. Satıcı Performans Raporunun Doğrulanması (Ciro, Komisyon, Tahsilat)
        rapor = self.repo.get_satici_performans_raporu(self.f_bilanco)
        ayse_perf = next((r for r in rapor if r["kod"] == "SAT02"), None)
        self.assertIsNotNone(ayse_perf)
        self.assertEqual(ayse_perf["fatura_adet"], 1)
        # 10 * 1000 = 10000 TL matrah, %20 KDV dahil 12000 TL genel toplam
        self.assertAlmostEqual(ayse_perf["satis_toplam"], 12000.0, places=2)
        # %5 komisyon = 600 TL
        self.assertAlmostEqual(ayse_perf["hakedis_komisyon"], 600.0, places=2)
        # 6000 TL tahsilat
        self.assertAlmostEqual(ayse_perf["toplam_tahsilat"], 6000.0, places=2)

        # 6. Dialog ve GUI Etkileşimi
        win = MainWindow(self.repo, firma_id=self.f_bilanco)
        win.show()
        self.app.processEvents()

        dlg = ZirveSaticiYonetimiDialog(self.repo, self.f_bilanco, win)
        self.assertEqual(dlg.tabs.count(), 2)
        self.assertGreaterEqual(dlg.tbl_saticilar.rowCount(), 2)
        self.assertGreaterEqual(dlg.tbl_rapor.rowCount(), 1)
        dlg.close()
        win.close()

    def test_depo_yonetimi_transfer_sayim_and_depo_durumu(self):
        """Zirve Ticari / Finansman: Çoklu Depo Yönetimi, Alış/Satış Depo Etkisi, Depo Transfer Fişi ve Depo Sayım Fişi."""
        from zirvepardus.ui.cari_stok import ZirveDepoDurumuDialog, ZirveDepoYonetimiDialog, StokModuleWidget

        # 1. Depo Tanımları (MERKEZ default + MARMARA ve EGE)
        depolar = self.repo.list_depolar(self.f_bilanco)
        self.assertTrue(any(d["kod"] == "MERKEZ" for d in depolar))

        marmara_id = self.repo.upsert_depo(
            firma_id=self.f_bilanco,
            kod="MARMARA",
            ad="Marmara Bölge Lojistik Deposu",
            yetkili="Hakan Yılmaz",
            telefon="0212 555 1020",
        )
        ege_id = self.repo.upsert_depo(
            firma_id=self.f_bilanco,
            kod="EGE",
            ad="İzmir Ege Dağıtım Deposu",
            yetkili="Kemal Öz",
            telefon="0232 444 3040",
        )
        self.assertIsNotNone(marmara_id)
        self.assertIsNotNone(ege_id)

        # 2. Stok Kartı Açılışı
        stok_id = self.repo.upsert_stok(
            firma_id=self.f_bilanco,
            kod="STK-DP-01",
            ad="Endüstriyel Akıllı Sensör",
            alis_fiyati=500.0,
            satis_fiyati=800.0,
            birim="ADET",
        )

        # 3. Alış Faturası ile MARMARA deposuna 50 Adet Giriş
        cariler = self.repo.list_cariler(self.f_bilanco)
        cari_id = cariler[0]["id"]

        self.repo.save_fatura(
            firma_id=self.f_bilanco,
            fatura_no="FT-ALIS-DP01",
            fatura_turu="ALIS",
            tarih="2026-03-20",
            cari_id=cari_id,
            depo_kodu="MARMARA",
            kalemler=[{
                "stok_id": stok_id,
                "miktar": 50.0,
                "birim_fiyat": 500.0,
                "kdv_orani": 20.0,
            }],
            entegre_et=False,
        )

        # MARMARA deposu mevcudu 50 olmalı, MERKEZ ve EGE 0 olmalı
        stk_marmara = self.repo.get_stok(stok_id, depo_kodu="MARMARA")
        self.assertAlmostEqual(stk_marmara["mevcut_miktar"], 50.0)

        stk_ege = self.repo.get_stok(stok_id, depo_kodu="EGE")
        self.assertAlmostEqual(stk_ege["mevcut_miktar"], 0.0)

        # 4. Satış Faturası ile MARMARA deposundan 10 Adet Çıkış
        self.repo.save_fatura(
            firma_id=self.f_bilanco,
            fatura_no="FT-SAT-DP01",
            fatura_turu="SATIS",
            tarih="2026-03-21",
            cari_id=cari_id,
            depo_kodu="MARMARA",
            kalemler=[{
                "stok_id": stok_id,
                "miktar": 10.0,
                "birim_fiyat": 800.0,
                "kdv_orani": 20.0,
            }],
            entegre_et=False,
        )

        stk_marmara = self.repo.get_stok(stok_id, depo_kodu="MARMARA")
        self.assertAlmostEqual(stk_marmara["mevcut_miktar"], 40.0)

        # 5. Depolar Arası Transfer Fişi (MARMARA -> EGE 15 Adet)
        trf_id = self.repo.save_depo_transfer(
            firma_id=self.f_bilanco,
            belge_no="TRF-001",
            tarih="2026-03-22",
            cikis_depo="MARMARA",
            giris_depo="EGE",
            stok_id=stok_id,
            miktar=15.0,
            aciklama="Bölge ikmali",
        )
        self.assertIsNotNone(trf_id)

        # Transfer sonrası: MARMARA = 25, EGE = 15, Toplam = 40
        stk_marmara = self.repo.get_stok(stok_id, depo_kodu="MARMARA")
        stk_ege = self.repo.get_stok(stok_id, depo_kodu="EGE")
        stk_toplam = self.repo.get_stok(stok_id)

        self.assertAlmostEqual(stk_marmara["mevcut_miktar"], 25.0)
        self.assertAlmostEqual(stk_ege["mevcut_miktar"], 15.0)
        self.assertAlmostEqual(stk_toplam["mevcut_miktar"], 40.0)

        # 6. Depo Durumu Analizi [F7]
        depo_durumu = self.repo.get_stok_depo_durumu(self.f_bilanco, stok_id)
        d_marmara = next((d for d in depo_durumu if d["depo_kodu"] == "MARMARA"), None)
        d_ege = next((d for d in depo_durumu if d["depo_kodu"] == "EGE"), None)
        self.assertIsNotNone(d_marmara)
        self.assertIsNotNone(d_ege)
        self.assertAlmostEqual(d_marmara["mevcut_miktar"], 25.0)
        self.assertAlmostEqual(d_ege["mevcut_miktar"], 15.0)
        self.assertAlmostEqual(d_marmara["envanter_degeri"], 25.0 * 500.0)

        # 7. Stok (Depo) Sayım Fişi ve Otomatik Fazla/Eksik Düzeltmesi
        # EGE deposunda sayım yapılıyor: Kayıtlı 15 iken fiili sayım 18 çıkıyor (+3 Sayım Fazlası)
        res_fazla = self.repo.save_stok_sayim_fisi(
            firma_id=self.f_bilanco,
            sayim_no="SYM-EGE-01",
            tarih="2026-03-25",
            depo_kodu="EGE",
            stok_id=stok_id,
            sayim_miktari=18.0,
            aciklama="Ege periyodik sayım",
        )
        self.assertAlmostEqual(res_fazla["fark_miktari"], 3.0)
        stk_ege_post = self.repo.get_stok(stok_id, depo_kodu="EGE")
        self.assertAlmostEqual(stk_ege_post["mevcut_miktar"], 18.0)

        # MARMARA deposunda sayım: Kayıtlı 25 iken fiili sayım 22 çıkıyor (-3 Sayım Eksiği)
        res_eksik = self.repo.save_stok_sayim_fisi(
            firma_id=self.f_bilanco,
            sayim_no="SYM-MAR-01",
            tarih="2026-03-25",
            depo_kodu="MARMARA",
            stok_id=stok_id,
            sayim_miktari=22.0,
            aciklama="Marmara zayi/hasar sayımı",
        )
        self.assertAlmostEqual(res_eksik["fark_miktari"], -3.0)
        stk_mar_post = self.repo.get_stok(stok_id, depo_kodu="MARMARA")
        self.assertAlmostEqual(stk_mar_post["mevcut_miktar"], 22.0)

        sayim_listesi = self.repo.list_stok_sayim_fisleri(self.f_bilanco)
        self.assertGreaterEqual(len(sayim_listesi), 2)

        # 8. GUI Diyalogları ve Arayüz Kontrolü
        win = MainWindow(self.repo, firma_id=self.f_bilanco)
        win.show()
        self.app.processEvents()

        # Depo Yönetim Penceresi
        dlg_depo = ZirveDepoYonetimiDialog(self.repo, self.f_bilanco, win)
        self.assertGreaterEqual(dlg_depo.tbl_depolar.rowCount(), 3)
        dlg_depo.close()

        # Depo Durumu Penceresi [F7]
        dlg_durum = ZirveDepoDurumuDialog(self.repo, self.f_bilanco, stok_id, win)
        self.assertGreaterEqual(dlg_durum.tbl_depolar.rowCount(), 3)
        dlg_durum.close()

        # Stok Modülünde Transfer ve Sayım Sekmeleri
        stk_mod = StokModuleWidget(self.repo, self.f_bilanco, lambda: None, win)
        self.assertEqual(stk_mod.tabs.count(), 6)
        stk_mod.refresh_depo_transfer()
        stk_mod.refresh_sayim_fisleri()
        self.assertGreaterEqual(stk_mod.tbl_transfer.rowCount(), 1)
        self.assertGreaterEqual(stk_mod.tbl_sayim.rowCount(), 2)

        stk_mod.close()
        win.close()

    def test_mizan_kontrolu_tdhp_vuk_tms_and_dialog(self) -> None:
        """Zirve Masaüstü: Mizan Kontrolü Servisi, kural denetimi ve arayüz testi."""
        # 1. Başlangıç mizan analizi (Seed verisi dengeli olmalı)
        analiz = self.repo.analyze_mizan_kontrol(self.f_bilanco)
        self.assertTrue(analiz["denk_mi"])
        self.assertEqual(analiz["bakiye_farki"], 0.0)
        self.assertIn("hesaplar", analiz)
        self.assertIn("uyarilar", analiz)

        # 2. Ters bakiye ve kasa eksiye düşme senaryosu oluştur
        # 100 Kasa hesabına borçtan fazla alacak kaydı girerek ters bakiye üret
        fis_id = self.repo.save_muhasebe_fisi(
            firma_id=self.f_bilanco,
            fis_no=9999,
            fis_turu="MAHSUP",
            tarih="2026-11-01",
            aciklama="Hatalı Kasa ve Aktif/Pasif Ters Bakiye Kaydı",
            satirlar=[
                {
                    "hesap_kodu": "320.01",
                    "hesap_adi": "Yurtiçi Satıcılar",
                    "borc": 500000.0,
                    "alacak": 0.0,
                    "aciklama": "Aşırı Kasa Çıkışı ile Ters Bakiye",
                },
                {
                    "hesap_kodu": "100.01",
                    "hesap_adi": "Merkez TL Kasası",
                    "borc": 0.0,
                    "alacak": 500000.0,
                    "aciklama": "Aşırı Kasa Çıkışı ile Ters Bakiye",
                },
            ],
        )

        # 3. Mizan kontrolü analizi tekrar çalıştır
        analiz_hatali = self.repo.analyze_mizan_kontrol(self.f_bilanco)
        self.assertTrue(analiz_hatali["denk_mi"])  # Çift taraflı kayıt denk ama hesap yönleri hatalı
        self.assertGreater(len(analiz_hatali["uyarilar"]), 0)

        # 100 Kasa uyarısı tespit edildi mi?
        kasa_uyarisi = any(u["hesap_kodu"] == "100" or "100" in u["hesap_kodu"] for u in analiz_hatali["uyarilar"])
        self.assertTrue(kasa_uyarisi)

        # Kritik hata tespit edildi mi?
        has_kritik = any(u["oncelik"] == "KRITIK" for u in analiz_hatali["uyarilar"])
        self.assertTrue(has_kritik)

        # 4. GUI Diyalog Kontrolü (ZirveMizanKontrolDialog)
        win = MainWindow(self.repo, firma_id=self.f_bilanco)
        win.show()
        self.app.processEvents()

        dlg = ZirveMizanKontrolDialog(self.repo, self.f_bilanco, parent=win)
        self.assertEqual(dlg.tabs.count(), 2)
        # Uyarı tablosunda en az 1 satır olmalı
        self.assertGreater(dlg.tbl_uyarilar.rowCount(), 0)
        # Tüm hesaplar denetim tablosunda hesaplar listelenmiş olmalı
        self.assertGreater(dlg.tbl_hesaplar.rowCount(), 0)

        # Rapor HTML üretim kontrolü
        report_html = dlg._generate_report_html()
        self.assertIn("MİZAN KONTROL VE MEVZUAT UYUMLULUK DENETİM RAPORU", report_html)
        self.assertIn("KRITIK", report_html)

        dlg.close()

        # 5. e-Defter Entegrasyon Kontrolü: chk_mizan_kontrol
        mgr = EDonusumManager(self.repo)
        edefter_widget = EDefterPortalWidget(mgr, self.f_bilanco, parent=win)
        self.assertTrue(hasattr(edefter_widget, "chk_mizan_kontrol"))
        self.assertTrue(edefter_widget.chk_mizan_kontrol.isChecked())
        edefter_widget.close()

        win.close()

    def test_yillik_gelir_vergisi_beyannamesi_and_dialog(self) -> None:
        """Zirve Masaüstü: Yıllık Gelir Vergisi Beyannamesi (0001 - YGV) 6 Sekme ve Tahakkuk Fişi Testi."""
        # 1. Bilanço ve İşletme firmaları için detay veri motorunu test et
        detay_bilanco = self.repo.get_gelir_vergisi_beyannamesi_detay(
            self.f_bilanco,
            yil=2026,
            kkeg=15000.0,
            bagkur_primi=24000.0,
            zarar=0.0,
        )
        self.assertEqual(detay_bilanco["yil"], 2026)
        self.assertTrue(detay_bilanco["is_bilanco"])
        self.assertIn("genel_bilgiler", detay_bilanco)
        self.assertIn("kazanc_bildirim_detayi", detay_bilanco)
        self.assertIn("gelir_bildirimi", detay_bilanco)
        self.assertIn("vergi_bildirimi", detay_bilanco)
        self.assertIn("duzenleme_bilgileri", detay_bilanco)
        self.assertIn("ekler", detay_bilanco)

        vb = detay_bilanco["vergi_bildirimi"]
        self.assertGreater(vb["matrah"], 0.0)
        self.assertGreater(vb["hesaplanan_gelir_vergisi"], 0.0)
        self.assertEqual(vb["damga_vergisi"], 486.20)
        self.assertAlmostEqual(vb["taksit_1"] + vb["taksit_2"], vb["odenecek_gelir_vergisi"], places=2)

        # İşletme defteri için de kontrol et
        detay_isletme = self.repo.get_gelir_vergisi_beyannamesi_detay(self.f_isletme, yil=2026)
        self.assertFalse(detay_isletme["is_bilanco"])
        self.assertIn("genel_bilgiler", detay_isletme)

        # 2. Tahakkuk ve Mahsup Fişi Kesimi (691/371/360)
        fis_id = self.repo.post_yillik_gelir_vergisi_tahakkuk_fisi(
            self.f_bilanco,
            yil=2026,
            kkeg=15000.0,
            bagkur_primi=24000.0,
        )
        self.assertGreater(fis_id, 0)
        fis = self.repo.get_muhasebe_fisi(fis_id)
        self.assertEqual(fis["fis_turu"], "MAHSUP")
        hesap_kodlari = [s["hesap_kodu"] for s in fis["satirlar"]]
        self.assertIn("691.02", hesap_kodlari)
        self.assertIn("360.01", hesap_kodlari)

        # 3. GİB e-Beyanname XML Dökümü Kontrolü
        xml = self.repo.generate_beyanname_xml(self.f_bilanco, "YGV", yil=2026)
        self.assertIn("<ebeyanname:Beyanname", xml)
        self.assertIn('kod="YGV"', xml)
        self.assertIn("<GenelBilgiler>", xml)
        self.assertIn("<KazancBildirimDetayi>", xml)
        self.assertIn("<GelirBildirimi>", xml)
        self.assertIn("<VergiBildirimi>", xml)
        self.assertIn("<DuzenlemeBilgileri>", xml)
        self.assertIn("<Ekler>", xml)

        # 4. GUI Diyalog Kontrolü (ZirveGelirVergisiBeyannamesiDialog)
        win = MainWindow(self.repo, firma_id=self.f_bilanco)
        win.show()
        self.app.processEvents()

        dlg = ZirveGelirVergisiBeyannamesiDialog(self.repo, self.f_bilanco, yil=2026, parent=win)
        self.assertEqual(dlg.tabs.count(), 6)
        self.assertIn("Genel Bilgiler", dlg.tabs.tabText(0))
        self.assertIn("Kazanc Bildirim Detayı", dlg.tabs.tabText(1).replace("ç", "c"))
        self.assertIn("Gelir Bildirimi", dlg.tabs.tabText(2))
        self.assertIn("Vergi Bildirimi", dlg.tabs.tabText(3))
        self.assertIn("Düzenleme Bilgileri", dlg.tabs.tabText(4))
        self.assertIn("Ekler", dlg.tabs.tabText(5))

        # Rapor HTML kontrolü
        report_html = dlg._generate_report_html()
        self.assertIn("YILLIK GELİR VERGİSİ BEYANNAMESİ", report_html)
        self.assertIn("GELİR VERGİSİ SAFİ MATRAHI", report_html)

        dlg.close()
        win.close()

    def test_ocak_2026_guncelleme_icerigi_and_dialog(self) -> None:
        """Zirve Masaüstü: Ocak 2026 Güncelleme İçeriği (v9.01 - 140126-01.1) ve diyalog testi."""
        win = MainWindow(self.repo, firma_id=self.f_bilanco)
        win.show()
        self.app.processEvents()

        # Ana ekrandaki güncelleme kutusu kontrolü
        self.assertTrue(hasattr(win, "open_guncelleme_dialog"))

        # Güncelleme diyalogu testi
        dlg = ZirveGuncellemeDialog(parent=win)
        self.assertIn("Güncelleme İçeriği", dlg.windowTitle())
        self.assertIn("2026", dlg.windowTitle())

        dlg.close()
        win.close()

    def test_yeni_ebeyan_kdv1_beyannamesi_and_dialog(self) -> None:
        """Zirve Masaüstü: Yeni e-Beyan KDV-1 Beyannamesi (7 Sekme, BTRANS POS kontrolü, GİB entegrasyonu)."""
        # 1. Repository get_yeni_ebeyan_kdv1_detay kontrolü
        detay = self.repo.get_yeni_ebeyan_kdv1_detay(self.f_bilanco, yil=2026, ay=1)
        self.assertEqual(detay["yil"], 2026)
        self.assertEqual(detay["ay"], 1)
        self.assertIn("genel_bilgiler", detay)
        self.assertIn("matrah", detay)
        self.assertIn("indirimler", detay)
        self.assertIn("ihrac_kaydiyla", detay)
        self.assertIn("istisnalar", detay)
        self.assertIn("sonuc_hesaplari", detay)
        self.assertIn("ekler", detay)

        # Matrah ve İndirimler
        m = detay["matrah"]
        self.assertGreater(m["toplam_matrah"], 0.0)
        self.assertGreater(m["toplam_hesaplanan_kdv"], 0.0)

        ind = detay["indirimler"]
        self.assertGreaterEqual(ind["toplam_indirimler"], 0.0)

        # Sonuç Hesapları ve POS
        sh = detay["sonuc_hesaplari"]
        self.assertIn("kredi_karti_pos_btrans", sh)
        self.assertGreaterEqual(sh["kredi_karti_pos_btrans"], 0.0)
        self.assertEqual(sh["damga_vergisi"], 512.40)

        # 2. GUI Diyalog Kontrolü (ZirveYeniEBeyanKdv1Dialog)
        win = MainWindow(self.repo, firma_id=self.f_bilanco)
        win.show()
        self.app.processEvents()

        dlg = ZirveYeniEBeyanKdv1Dialog(self.repo, self.f_bilanco, yil=2026, ay=1, parent=win)
        self.assertEqual(dlg.tabs.count(), 7)
        self.assertIn("Genel Bilgiler", dlg.tabs.tabText(0))
        self.assertIn("Matrah", dlg.tabs.tabText(1))
        self.assertIn("İndirimler", dlg.tabs.tabText(2))
        self.assertIn("İhraç Kaydıyla", dlg.tabs.tabText(3))
        self.assertIn("İstisnalar", dlg.tabs.tabText(4))
        self.assertIn("Sonuç Hesapları", dlg.tabs.tabText(5))
        self.assertIn("Ekler", dlg.tabs.tabText(6))

        # Şerit butonları kontrolü
        self.assertTrue(hasattr(dlg, "btn_hazirla"))
        self.assertTrue(hasattr(dlg, "btn_kaydet"))
        self.assertTrue(hasattr(dlg, "btn_tahakkuk_kes"))
        self.assertTrue(hasattr(dlg, "btn_gonder"))
        self.assertTrue(hasattr(dlg, "btn_onayla"))
        self.assertTrue(hasattr(dlg, "btn_pos_kontrol"))
        self.assertTrue(hasattr(dlg, "btn_kdv_kontrol"))
        self.assertTrue(hasattr(dlg, "btn_kod_tablosu"))

        # POS Kontrol ve KDV Kontrol fonksiyonları
        dlg.show_pos_kontrol()
        dlg.show_kdv_kontrol()
        dlg.show_kod_tablosu()
        dlg.save_beyanname()
        dlg.gibe_gonder()
        dlg.gipteki_beyannameyi_onayla()

        # Rapor HTML kontrolü
        report_html = dlg._generate_report_html()
        self.assertIn("KATMA DEĞER VERGİSİ BEYANNAMESİ 1", report_html)
        self.assertIn("TOPLAM MATRAH VE HESAPLANAN KDV", report_html)
        self.assertIn("BTRANS", report_html)

        dlg.close()

        # BeyannamelerModuleWidget içindeki buton ve açılış kontrolü
        bm = BeyannamelerModuleWidget(self.repo, self.f_bilanco, close_cb=lambda: None, parent=win)
        self.assertTrue(hasattr(bm, "btn_yeni_ebeyan_kdv1"))
        self.assertTrue(hasattr(bm, "open_yeni_ebeyan_kdv1_dialog"))
        bm.close()

        win.close()

    def test_yenilenen_kira_entegrasyonu_modulu(self) -> None:
        """Zirve Masaüstü / Zirve Müşavir: Yenilenen Kira Entegrasyonu Modülü Testi.
        - Gayrimenkul Ekle [F11], Kaydet [F2], Sil [Ctrl+Del]
        - Kira Tahakkuku Oluştur [F9] (Toplu ve tekil)
        - Muhasebe Fişi Kes [F5] (770.03 / 360.01 / 102.01)
        - Kira Ödeme Notları [F6], Tarih Yenileme [F3], Yazdırma [F12], Kod Kopyalama [Ctrl+F1]
        """
        # 1. Repository Gayrimenkul CRUD ve Brüt/Net/Stopaj hesaplama
        gid = self.repo.upsert_gayrimenkul(
            firma_id=self.f_bilanco,
            kod="GM-TEST",
            aciklama="Kadıköy Lojistik Deposu",
            kira_baslangic="2026-01-01",
            kira_bitis="2026-12-31",
            kira_ucreti=20000.0,
            kira_suresi="AYLIK",
            ucret_turu="NET",
            stopaj_orani=20.0,
            adres="Bağdat Cad. No: 12 Kadıköy / İSTANBUL",
            brut_hesap_kodu="770.03",
            stopaj_hesap_kodu="360.01",
            net_hesap_kodu="102.01",
            mal_sahibi_ad_soyad="FATMA KAYA",
            mal_sahibi_vkn_tckn="98765432102",
        )
        self.assertIsNotNone(gid)
        g = self.repo.get_gayrimenkul(gid)
        self.assertEqual(g["kod"], "GM-TEST")
        self.assertEqual(g["net_ucret"], 20000.0)
        self.assertEqual(g["brut_ucret"], 25000.0)  # 20000 / 0.80
        self.assertEqual(g["stopaj_tutari"], 5000.0)

        # 2. Kira Tahakkukları Oluşturma [F9]
        c = self.repo.create_kira_tahakkuklari(self.f_bilanco, yil=2026, tahakkuk_gunu=5, gayrimenkul_id=gid, ay=1)
        self.assertGreaterEqual(c, 1)

        tahakkuklar = self.repo.list_kira_tahakkuklari(self.f_bilanco, gayrimenkul_id=gid, yil=2026, ay=1)
        self.assertEqual(len(tahakkuklar), 1)
        t = tahakkuklar[0]
        self.assertEqual(t["brut_tutar"], 25000.0)
        self.assertEqual(t["stopaj_tutari"], 5000.0)
        self.assertEqual(t["net_tutar"], 20000.0)
        self.assertEqual(t["muhasebelesti"], 0)

        # 3. Muhasebe Fişi Kesme [F5]
        fis_id = self.repo.post_kira_muhasebe_fisi(self.f_bilanco, tahakkuk_id=t["id"])
        self.assertIsNotNone(fis_id)
        fis = self.repo.get_muhasebe_fisi(fis_id)
        self.assertEqual(fis["fis_turu"], "MAHSUP")
        satir_kodlari = [s["hesap_kodu"] for s in fis["satirlar"]]
        self.assertIn("770.03", satir_kodlari)
        self.assertIn("360.01", satir_kodlari)
        self.assertIn("102.01", satir_kodlari)

        # 4. GUI Modül Arayüzü Testi (ZirveKiraEntegrasyonuWidget)
        win = MainWindow(self.repo, firma_id=self.f_bilanco)
        win.show()
        self.app.processEvents()

        # Ana pencereden modülü açma
        kira_widget = win.open_module("kira_entegrasyonu")
        self.assertIsInstance(kira_widget, ZirveKiraEntegrasyonuWidget)

        # Şerit Menü Butonları kontrolü
        self.assertTrue(hasattr(kira_widget, "btn_ekle"))
        self.assertTrue(hasattr(kira_widget, "btn_sil"))
        self.assertTrue(hasattr(kira_widget, "btn_kaydet"))
        self.assertTrue(hasattr(kira_widget, "btn_tahakkuk"))
        self.assertTrue(hasattr(kira_widget, "btn_muhasebe"))
        self.assertTrue(hasattr(kira_widget, "btn_notlar"))
        self.assertTrue(hasattr(kira_widget, "btn_yenile_tarih"))
        self.assertTrue(hasattr(kira_widget, "btn_yazdir"))
        self.assertTrue(hasattr(kira_widget, "btn_kopyala_kod"))
        self.assertTrue(hasattr(kira_widget, "btn_muhsgk"))

        # Tablolar kontrolü
        self.assertGreaterEqual(kira_widget.tbl_gayrimenkuller.rowCount(), 1)
        self.assertGreaterEqual(kira_widget.tbl_tahakkuklar.rowCount(), 1)

        # Hesap kodu kopyalama ve MUHSGK kontrolü
        kira_widget.hesap_kodlarini_kopyala()
        kira_widget.open_muhsgk_bilgisi()

        # HTML Raporu Kontrolü
        html = kira_widget._generate_report_html()
        self.assertIn("KİRA TAHAKKUK VE ÖDEME LİSTESİ", html)
        self.assertIn("GM-TEST", html)

        win.close_module_tab("kira_entegrasyonu")
        win.close()

    def test_kurum_gecici_vergi_and_dialog(self) -> None:
        """Zirve Masaüstü: Kurum Geçici Vergi Beyannamesi (KGECICI) ve KVK 32/C Yurt İçi Asgari Geçici Vergi Testi.
        - Repository get_kurum_gecici_vergi_detay (Standart %25 vs KVK 32/C %10 Asgari vergi kıyası)
        - 6 Sekmeli Resmi Dialog (Genel Bilgiler, Matrah, Vergi, Asgari Vergi, Düzenleme, Ekler)
        - Şerit Butonları (Hazırla [F5], Kaydet [F2], Fiş Kes, Kod Tablosu, e-Paket XML, PDF Rapor)
        - BeyannamelerModuleWidget üzerinden açılış ve buton entegrasyonu
        """
        # 1. Repository Hesaplama Motoru Testi (Standart Durum)
        detay_standart = self.repo.get_kurum_gecici_vergi_detay(
            self.f_bilanco, yil=2026, ceyrek=1, kkeg=5000.0, istisnalar=0.0, asgari_vergi_tabi_mi=True
        )
        self.assertEqual(detay_standart["yil"], 2026)
        self.assertEqual(detay_standart["ceyrek"], 1)
        self.assertIn("genel_bilgiler", detay_standart)
        self.assertIn("matrah_bildirimi", detay_standart)
        self.assertIn("vergi_bildirimi", detay_standart)
        self.assertIn("asgari_vergi", detay_standart)
        self.assertIn("duzenleme_bilgileri", detay_standart)
        self.assertIn("ekler", detay_standart)

        asg_s = detay_standart["asgari_vergi"]
        # Standartta %25 vergi, %10 asgari vergiden büyüktür veya eşittir
        self.assertEqual(asg_s["tabi_mi"], True)
        self.assertFalse(asg_s["asgari_uygulandi"])
        self.assertEqual(asg_s["uygulanan_nihai_vergi"], asg_s["standart_vergi"])

        # 2. Repository KVK 32/C Asgari Vergi Tetiklenme Testi (Yüksek İstisna Nedeniyle Asgari Vergi Devreye Girer)
        # Kurum kazancı öncesi: 100.000 TL -> %10 Asgari vergi: 10.000 TL
        # İstisna: 80.000 TL -> Kalan Matrah: 20.000 TL -> %25 Standart vergi: 5.000 TL
        # 10.000 TL > 5.000 TL olduğundan Asgari Vergi uygulanmalıdır!
        mat_ind_oncesi = detay_standart["matrah_bildirimi"]["kurum_kazanci_indirim_oncesi"]
        if mat_ind_oncesi > 0:
            yuksek_istisna = round(mat_ind_oncesi * 0.85, 2)
            detay_asgari = self.repo.get_kurum_gecici_vergi_detay(
                self.f_bilanco, yil=2026, ceyrek=1, kkeg=0.0, istisnalar=yuksek_istisna, asgari_vergi_tabi_mi=True
            )
            asg_tetik = detay_asgari["asgari_vergi"]
            self.assertTrue(asg_tetik["asgari_uygulandi"])
            self.assertEqual(asg_tetik["uygulanan_nihai_vergi"], asg_tetik["hesaplanan_asgari_vergi"])
            self.assertGreater(asg_tetik["asgari_fark"], 0.0)

            # Blog Yazısı Örneği: KVK 32/C-2 uyarınca düşülebilen istisnalar (risturn, emisyon primi vb.)
            # Asgari matrahtan 30.000 TL düşüldüğünde asgari matrah ve asgari vergi azalmalıdır
            detay_dusen = self.repo.get_kurum_gecici_vergi_detay(
                self.f_bilanco,
                yil=2026,
                ceyrek=1,
                kkeg=0.0,
                istisnalar=yuksek_istisna,
                asgari_dusen_istisnalar=30000.0,
                indirimli_vergi_hakki=1000.0,
                asgari_vergi_tabi_mi=True,
            )
            self.assertLess(detay_dusen["asgari_vergi"]["asgari_matrah"], asg_tetik["asgari_matrah"])

        # 3. ZirveKurumGeciciVergiDialog GUI ve 6 Sekme Kontrolü
        win = MainWindow(self.repo, firma_id=self.f_bilanco)
        win.show()
        self.app.processEvents()

        dlg = ZirveKurumGeciciVergiDialog(self.repo, self.f_bilanco, yil=2026, ceyrek=1, parent=win)
        self.assertEqual(dlg.tabs.count(), 6)
        self.assertIn("Genel Bilgiler", dlg.tabs.tabText(0))
        self.assertIn("Matrah Bildirimi", dlg.tabs.tabText(1))
        self.assertIn("Vergi Bildirimi", dlg.tabs.tabText(2))
        self.assertIn("Yurt İçi Asgari Geçici Vergi", dlg.tabs.tabText(3))
        self.assertIn("Düzenleme Bilgileri", dlg.tabs.tabText(4))
        self.assertIn("Ekler", dlg.tabs.tabText(5))

        # Asgari Vergi Sekmesi Ek Kontrolleri (Rehber tablosu ve giriş kutuları)
        self.assertTrue(hasattr(dlg, "spn_a_dusen_istisna"))
        self.assertTrue(hasattr(dlg, "chk_a_zarar_dus"))
        self.assertTrue(hasattr(dlg, "spn_a_indirimli_hakki"))
        self.assertTrue(hasattr(dlg, "tbl_asgari_rehber"))
        self.assertGreaterEqual(dlg.tbl_asgari_rehber.rowCount(), 6)

        # Şerit Menü Butonları
        self.assertTrue(hasattr(dlg, "btn_hazirla"))
        self.assertTrue(hasattr(dlg, "btn_kaydet"))
        self.assertTrue(hasattr(dlg, "btn_fis_kes"))
        self.assertTrue(hasattr(dlg, "btn_kod_tablosu"))
        self.assertTrue(hasattr(dlg, "btn_otomatik_doldur"))
        self.assertTrue(hasattr(dlg, "btn_kod_kopyala"))
        self.assertTrue(hasattr(dlg, "btn_geciciye_yapistir"))
        self.assertTrue(hasattr(dlg, "btn_xml_kaydet"))
        self.assertTrue(hasattr(dlg, "btn_pdf_rapor"))
        self.assertTrue(hasattr(dlg, "btn_pdf_tahakkuk"))

        # İşlem fonksiyonları
        dlg.show_kod_tablosu()
        dlg.kod_tablosu_kopyala()
        dlg.geciciye_yapistir()
        dlg.save_beyanname()
        dlg.gibe_gonder()

        # XML ve HTML Çıktı Testleri
        xml_out = dlg._generate_gib_xml()
        self.assertIn('turu="KGECICI"', xml_out)
        self.assertIn("<asgari_vergi_uygulandi>", xml_out)
        self.assertIn("<standart_vergi>", xml_out)

        html_out = dlg._generate_report_html()
        self.assertIn("KURUMLAR GEÇİCİ VERGİ BEYANNAMESİ", html_out)
        self.assertIn("KVK 32/C YURT İÇİ ASGARİ GEÇİCİ VERGİ DEĞERLENDİRMESİ", html_out)

        dlg.close()

        # 4. BeyannamelerModuleWidget içindeki buton ve açılış kontrolü
        bm = BeyannamelerModuleWidget(self.repo, self.f_bilanco, close_cb=lambda: None, parent=win)
        self.assertTrue(hasattr(bm, "btn_kurum_gecici"))
        self.assertTrue(hasattr(bm, "open_kurum_gecici_dialog"))
        bm.close()

        win.close()

    def test_gelir_gecici_vergi_and_dialog(self) -> None:
        """Zirve Masaüstü: Gelir Geçici Vergi Beyannamesi (GGECICI) Testi.
        - Bilanço, İşletme Defteri ve Serbest Meslek Defteri entegrasyonu
        - GVK Mükerrer 120 (%15 vergi oranı) ve GVK 89 indirimleri
        - 5 Sekmeli Resmi Dialog (Genel Bilgiler, Matrah, Vergi, Düzenleme, Ekler)
        - Şerit Butonları (Hazırla [F5], Kaydet [F2], Fiş Kes, Kod Tablosu, e-Paket XML, PDF Rapor)
        - BeyannamelerModuleWidget üzerinden açılış ve buton entegrasyonu
        """
        # 1. Repository Hesaplama Motoru Testi (Bilanço)
        detay_bilanco = self.repo.get_gelir_gecici_vergi_detay(
            self.f_bilanco,
            yil=2026,
            ceyrek=1,
            kkeg=2000.0,
            bagkur_primi=1500.0,
            egitim_saglik=500.0,
            kesinti_stopaj=300.0,
        )
        self.assertEqual(detay_bilanco["yil"], 2026)
        self.assertEqual(detay_bilanco["ceyrek"], 1)
        self.assertIn("genel_bilgiler", detay_bilanco)
        self.assertIn("matrah_bildirimi", detay_bilanco)
        self.assertIn("vergi_bildirimi", detay_bilanco)
        self.assertIn("duzenleme_bilgileri", detay_bilanco)
        self.assertIn("ekler", detay_bilanco)

        vb = detay_bilanco["vergi_bildirimi"]
        self.assertEqual(vb["vergi_orani"], 15.0)
        self.assertEqual(vb["damga_vergisi"], 432.80)
        self.assertGreaterEqual(vb["toplam_tahakkuk"], 432.80)

        # 2. Repository Hesaplama Motoru Testi (İşletme Defteri)
        detay_isletme = self.repo.get_gelir_gecici_vergi_detay(
            self.f_isletme,
            yil=2026,
            ceyrek=1,
            kkeg=0.0,
            bagkur_primi=2000.0,
        )
        self.assertEqual(detay_isletme["defter_turu"], "ISLETME")
        self.assertIsNotNone(detay_isletme["ekler"]["isletme_hesap_ozeti"])

        # 3. ZirveGelirGeciciVergiDialog GUI ve 5 Sekme Kontrolü
        win = MainWindow(self.repo, firma_id=self.f_bilanco)
        win.show()
        self.app.processEvents()

        dlg = ZirveGelirGeciciVergiDialog(self.repo, self.f_bilanco, yil=2026, ceyrek=1, parent=win)
        self.assertEqual(dlg.tabs.count(), 5)
        self.assertIn("Genel Bilgiler", dlg.tabs.tabText(0))
        self.assertIn("Matrah Bildirimi", dlg.tabs.tabText(1))
        self.assertIn("Vergi Bildirimi", dlg.tabs.tabText(2))
        self.assertIn("Düzenleme Bilgileri", dlg.tabs.tabText(3))
        self.assertIn("Ekler", dlg.tabs.tabText(4))

        # Şerit Butonları
        self.assertTrue(hasattr(dlg, "btn_hazirla"))
        self.assertTrue(hasattr(dlg, "btn_kaydet"))
        self.assertTrue(hasattr(dlg, "btn_fis_kes"))
        self.assertTrue(hasattr(dlg, "btn_kod_tablosu"))
        self.assertTrue(hasattr(dlg, "btn_otomatik_doldur"))
        self.assertTrue(hasattr(dlg, "btn_kod_kopyala"))
        self.assertTrue(hasattr(dlg, "btn_geciciye_yapistir"))
        self.assertTrue(hasattr(dlg, "btn_xml_kaydet"))
        self.assertTrue(hasattr(dlg, "btn_pdf_rapor"))
        self.assertTrue(hasattr(dlg, "btn_pdf_tahakkuk"))

        # İşlem fonksiyonları
        dlg.show_kod_tablosu()
        dlg.kod_tablosu_kopyala()
        dlg.geciciye_yapistir()
        dlg.save_beyanname()
        dlg.gibe_gonder()

        # XML ve HTML çıktıları
        xml_out = dlg._generate_gib_xml()
        self.assertIn('turu="GGECICI"', xml_out)
        self.assertIn("<oran>15</oran>", xml_out)

        html_out = dlg._generate_report_html()
        self.assertIn("GELİR GEÇİCİ VERGİ BEYANNAMESİ", html_out)
        self.assertIn("GVK Mükerrer 120", dlg.lbl_matrah_uyari.text())

        dlg.close()

        # 4. BeyannamelerModuleWidget buton ve akıllı açılış kontrolü
        bm = BeyannamelerModuleWidget(self.repo, self.f_bilanco, close_cb=lambda: None, parent=win)
        self.assertTrue(hasattr(bm, "btn_gelir_gecici"))
        self.assertTrue(hasattr(bm, "open_gelir_gecici_dialog"))
        self.assertTrue(hasattr(bm, "open_gecici_vergi_by_firma_turu"))
        bm.close()

        win.close()

    def test_edefter_bulutta_imzalama_ve_yedekleme(self) -> None:
        """Zirve Masaüstü: Yenilenen e-Defter Bulutta İmzalama ve Yedekleme (Mali Mühürsüz) iş akışı testi.
        
        Kılavuz: https://blog.zirveyazilim.net/yenilenen-e-defter-bulutta-imzalama-ve-yedekleme
        1. Dijital Vergi Dairesi muvafakatname ve mali mühürsüz (bulut) imza seçimi.
        2. e-Defter Hazırlama Sihirbazı (5 Adım) kontrolleri:
           - Muhasebe ve Vergi Uygunluk Kontrolü (5.000+ kural)
           - Mizan Kontrolü (TDHP / VUK / TMS)
           - Bulutta HSM imzalama (PIN sormadan) ve e-Defter Raporu
           - GİB web servisine gönderim ve GİB Onaylı Berat indirme
           - Otomatik bulut yedekleme ve ardışık yedeklerde versiyon artırma (v1, v2)
        3. EDefterPortalWidget sekmeleri, rozet ve arayüz butonları.
        """
        from zirvepardus.edonusum.models import EDonusumManager
        from zirvepardus.edonusum.portal_edefter import EDefterPortalWidget, ZirveEDefterBulutSihirbaziDialog

        manager = EDonusumManager(self.repo)

        # 1. Widget Arayüzü Denetimi
        portal = EDefterPortalWidget(manager, self.f_bilanco)
        self.assertEqual(portal.tabs.count(), 3)
        self.assertIn("Bulut Yedekleme", portal.tabs.tabText(2))
        self.assertTrue(hasattr(portal, "lbl_bulut_muvafakat"))
        self.assertIn("Muvafakatname", portal.lbl_bulut_muvafakat.text())
        self.assertTrue(hasattr(portal, "btn_bulut_sihirbazi"))
        self.assertTrue(hasattr(portal, "tbl_yedekler"))

        # 2. Sihirbaz Başlatma (2026/01 dönemi)
        dlg = ZirveEDefterBulutSihirbaziDialog(manager, self.f_bilanco, donem_yil=2026, donem_ay=1, parent=portal)
        self.assertEqual(dlg.step_stack.count(), 5)

        # Adım 1: İmzalama modeli ve Ön denetimler
        self.assertTrue(dlg.rb_bulut_imza.isChecked())
        self.assertTrue(dlg.chk_muhasebe_uygunluk.isChecked())
        self.assertTrue(dlg.chk_mizan_kontrol.isChecked())

        # Ön kontrolleri çalıştır
        res_check = dlg._run_preflight_checks()
        self.assertTrue(res_check)
        self.assertIn("YAPAY ZEKÂ", dlg.txt_kontrol_sonuclari.toPlainText().upper())
        self.assertIn("UYGUNDUR", dlg.txt_kontrol_sonuclari.toPlainText())

        # Adım 2: Defter Bilgileri
        dlg._go_next()
        self.assertEqual(dlg.step_stack.currentIndex(), 1)
        self.assertEqual(dlg.spn_max_boyut_mb.value(), 100)
        self.assertIn("2026 Yılı 01. Ay", dlg.txt_defter_aciklama.text())

        # Adım 3: Bulutta İmzalama (PIN Kodu gerekmeden)
        dlg._go_next()
        self.assertEqual(dlg.step_stack.currentIndex(), 2)
        self.assertEqual(dlg.prog_imza.value(), 100)
        self.assertIn("BULUT İMZA BAŞLATILDI", dlg.txt_imza_log.toPlainText())
        self.assertIn("Mali Mühür Tipi: BULUT HSM", dlg.txt_imza_log.toPlainText())
        self.assertIn("eDefterRaporu_2026_01.xml", dlg.txt_imza_log.toPlainText())

        # Defter beratlarının veritabanında IMZALANDI olduğunu doğrula
        kayitlar = manager.list_edefter_kayitlar(self.f_bilanco)
        self.assertTrue(any(k["donem_yil"] == 2026 and k["donem_ay"] == 1 and k["durum"] == "IMZALANDI" for k in kayitlar))

        # Adım 4 & 5: GİB Gönderim, Onaylı Berat İndirme ve Otomatik Bulut Yedekleme
        dlg._go_next()
        self.assertEqual(dlg.step_stack.currentIndex(), 3)
        dlg._go_next()  # Adım 4'ten 5'e geçiş
        self.assertEqual(dlg.step_stack.currentIndex(), 4)
        self.assertIn("GİB Onaylı Berat İndirildi", dlg.lbl_gib_durum.text())

        # Otomatik Bulut Yedek Kontrolü (Versiyon 1)
        yedekler = manager.list_edefter_bulut_yedekler(self.f_bilanco)
        self.assertGreaterEqual(len(yedekler), 1)
        y1 = next((y for y in yedekler if y["donem_yil"] == 2026 and y["donem_ay"] == 1 and y["versiyon_no"] == 1), None)
        self.assertIsNotNone(y1)
        self.assertEqual(y1["durum"], "YEDEKLENDI")
        self.assertEqual(y1["yedekleme_turu"], "BULUT_OTOMATIK")
        self.assertIn("eDefter_2026_01_v1.zip", y1["dosya_adi"])
        self.assertGreater(len(y1["sha256"]), 20)

        # Versiyonlama Testi: Aynı döneme yeni bir yedek daha gönderilirse versiyon numarası otomatik v2 olmalı
        dlg._create_extra_version_backup()
        yedekler_post = manager.list_edefter_bulut_yedekler(self.f_bilanco)
        y2 = next((y for y in yedekler_post if y["donem_yil"] == 2026 and y["donem_ay"] == 1 and y["versiyon_no"] == 2), None)
        self.assertIsNotNone(y2)
        self.assertIn("eDefter_2026_01_v2.zip", y2["dosya_adi"])

        dlg.close()

        # 3. Portal Tablo Yenileme ve Sekme 3 Kontrolü
        portal.refresh_all()
        self.assertGreaterEqual(portal.tbl_yedekler.rowCount(), 2)
        self.assertEqual(portal.tbl_yedekler.item(0, 2).text(), "v2")
        self.assertEqual(portal.tbl_yedekler.item(1, 2).text(), "v1")

        # Manuel indirme ve yedekleme aksiyonları
        portal.tbl_yedekler.selectRow(0)
        portal._on_yedek_indir_clicked()
        portal.close()

    def test_muhsgk_duzeltmeleri_and_dialog(self) -> None:
        """Zirve Masaüstü: MUHSGK Düzeltmeleri Nasıl Yapılır? (Vergi ve SGK İptal/Ek/Asıl) iş akışı testi.
        
        Kılavuz: https://blog.zirveyazilim.net/muhsgk-duzeltmeleri-nasil-yapilir
        1. Vergilere Tabi İşlemler Alanı: Unutulan Serbest Meslek Makbuzu (022) ekleme, %20 stopaj.
        2. Düzeltme Onay Kutusu: "Aşağıdaki kutucuk sadece düzeltme beyannamelerinde işaretlenmelidir".
        3. SGK Bildirim Tablosu:
           - İptal-Ek Senaryosu (Raporlu personel için 'I' ve 'E' mahiyetleri).
           - İptal-Asıl Senaryosu (Kanun güncellemesi ve 'A' mahiyeti).
           - Yasal Süresi Dışında Verilme ("B-Yasal Süresi Dışında Verilme" ve Kanun: 00000).
           - Seçilenlere belge mahiyeti uygulama (A, I, E).
           - Excel'e gönderme ve Excel'den alma desteği.
           - GİB BDP Düzeltme XML çıktısı (duzeltmeMi="EVET").
        4. BeyannamelerModuleWidget buton ve sağ tık bağlam menüsü entegrasyonu.
        """
        from zirvepardus.ui.bordro_beyanname import BeyannamelerModuleWidget, ZirveMuhsgkDuzeltmeDialog

        win = MainWindow(self.repo, firma_id=self.f_bilanco)
        win.show()
        self.app.processEvents()

        # 1. Beyannameler modülünde MUHSGK düzeltme butonu kontrolü
        bm = BeyannamelerModuleWidget(self.repo, self.f_bilanco, close_cb=lambda: None, parent=win)
        self.assertTrue(hasattr(bm, "btn_muhsgk_duzeltme"))
        self.assertTrue(hasattr(bm, "open_muhsgk_duzeltme_dialog"))

        # 2. Düzeltme Diyaloğunu Aç
        dlg = ZirveMuhsgkDuzeltmeDialog(self.repo, self.f_bilanco, yil=2026, ay=1, parent=bm)
        self.assertEqual(dlg.tabs.count(), 2)
        self.assertTrue(dlg.chk_sadece_duzeltme.isChecked())
        self.assertIn("DÜZELTME MODU", dlg.badge_duzeltme.text())

        # 3. Sekme 1: Vergilere Tabi İşlemler (022 SMM ekleme)
        dlg.tabs.setCurrentIndex(0)
        v_once = dlg.tbl_vergi_kalemler.rowCount()
        dlg._add_smm_row()
        self.assertEqual(dlg.tbl_vergi_kalemler.rowCount(), v_once + 1)
        son_satir = dlg.tbl_vergi_kalemler.rowCount() - 1
        self.assertEqual(dlg.tbl_vergi_kalemler.item(son_satir, 0).text(), "022")
        self.assertEqual(dlg.tbl_vergi_kalemler.item(son_satir, 4).text(), "20")
        self.assertAlmostEqual(float(dlg.tbl_vergi_kalemler.item(son_satir, 5).text()), 3000.0)  # 15.000 * %20

        # 4. Sekme 2: SGK Bildirim Tablosu ve İptal-Ek Senaryosu
        dlg.tabs.setCurrentIndex(1)
        self.assertGreater(dlg.tbl_sgk_duzeltme.rowCount(), 0)

        # İptal-Ek örneği çalıştır
        dlg._generate_iptal_ek_sample()
        mahiyetler = [dlg.tbl_sgk_duzeltme.item(r, 0).text() for r in range(dlg.tbl_sgk_duzeltme.rowCount())]
        self.assertIn("I", mahiyetler)
        self.assertIn("E", mahiyetler)

        # Toplu mahiyet değiştirme (Tümünü Asıl yap)
        dlg._select_all_sgk()
        idx_a = dlg.cmb_mahiyet_sec.findData("A")
        self.assertGreaterEqual(idx_a, 0)
        dlg.cmb_mahiyet_sec.setCurrentIndex(idx_a)
        dlg._apply_mahiyet_to_selected()
        for r in range(dlg.tbl_sgk_duzeltme.rowCount()):
            self.assertEqual(dlg.tbl_sgk_duzeltme.item(r, 0).text(), "A")

        # Yasal Süresi Dışında Verilme (Tahakkuk nedeni B ve Kanun 00000 olmalı)
        idx_b = dlg.cmb_tahakkuk_nedeni.findData("YASAL_SURE_DISINDA")
        self.assertGreaterEqual(idx_b, 0)
        dlg.cmb_tahakkuk_nedeni.setCurrentIndex(idx_b)
        self.assertEqual(dlg.cmb_kanun_no.currentData(), "00000")
        for r in range(dlg.tbl_sgk_duzeltme.rowCount()):
            self.assertEqual(dlg.tbl_sgk_duzeltme.item(r, 6).text(), "00000")

        # Excel'den alma simülasyonu
        dlg._import_sgk_excel()

        # 5. GİB BDP Düzeltme XML Formatı Doğrulaması
        xml_duzeltme = dlg.generate_duzeltme_xml()
        self.assertIn('kod="MUHSGK"', xml_duzeltme)
        self.assertIn('duzeltmeMi="EVET"', xml_duzeltme)
        self.assertIn('duzeltmeOnayKutusu="EVET"', xml_duzeltme)
        self.assertIn('tahakkukNedeni="YASAL_SURE_DISINDA"', xml_duzeltme)
        self.assertIn('turKodu="022"', xml_duzeltme)
        self.assertIn("belgeMahiyeti=", xml_duzeltme)

        # Kaydet ve Raporla
        dlg.save_duzeltme()
        dlg.export_duzeltme_xml()
        dlg.print_duzeltme_raporu()

        dlg.close()
        bm.close()
        win.close()

    def test_bordro_personel_sss_and_advanced_calculations(self) -> None:
        """Zirve Masaüstü: Bordro-Personel Destek Ekibimize Sıkça Sorulan Sorular ve Hesaplama Simülatörü testi."""
        win = MainWindow(self.repo, firma_id=self.f_bilanco)
        win.show()
        self.app.processEvents()

        bw = PersonelBordroWidget(self.repo, self.f_bilanco, lambda: None, parent=win)
        bw.show()
        self.app.processEvents()

        # [F10] SSS Diyaloğunu Aç
        dlg = ZirveBordroSssDialog(self.repo, self.f_bilanco, parent=bw)
        dlg.show()
        self.app.processEvents()

        self.assertEqual(dlg.tabs.count(), 7)

        # 1. Sekme: Kümülatif Vergi Dilimleri ve Asgari Ücret İstisnası
        dlg.tabs.setCurrentIndex(0)
        dlg.spn_sim_brut.setValue(60000.0)
        dlg.spn_sim_kumulatif.setValue(200000.0)
        dlg._hesapla_dilim_simulasyonu()
        self.assertIn("SİMÜLASYON HESAPLAMA ÇIKTISI", dlg.txt_dilim_sonuc.toHtml())
        self.assertIn("Asgari Ücret GV İstisnası", dlg.txt_dilim_sonuc.toHtml())

        # 2. Sekme: Özel Sigortalar (Sağlık/Hayat) & BES
        dlg.tabs.setCurrentIndex(1)
        dlg.spn_sig_brut.setValue(70000.0)
        dlg.spn_sig_saglik.setValue(4000.0)
        dlg.spn_sig_hayat.setValue(3000.0)
        dlg.chk_bes_dahil.setChecked(True)
        dlg._hesapla_sigorta_bes()
        self.assertIn("SİGORTA VE BES VERGİ ETKİSİ", dlg.txt_sig_sonuc.toHtml())
        self.assertIn("Otomatik Katılım BES Kesintisi", dlg.txt_sig_sonuc.toHtml())

        # 3. Sekme: Yemek ve Yol İstisnası
        dlg.tabs.setCurrentIndex(2)
        dlg.spn_yemek_gun.setValue(22)
        dlg.spn_gunluk_yemek.setValue(400.0)
        dlg._hesapla_yemek_yol()
        self.assertIn("YEMEK & YOL İSTİSNA ANALİZİ", dlg.txt_yemek_sonuc.toPlainText())
        self.assertIn("SGK Matrahına İlave Edilecek Yemek Farkı", dlg.txt_yemek_sonuc.toPlainText())

        # 4. Sekme: İcra Kesintisi (İİK 83 - 1/4 Kuralı)
        dlg.tabs.setCurrentIndex(3)
        dlg.spn_icra_brut.setValue(40000.0)
        dlg.spn_dosya_borcu.setValue(50000.0)
        dlg._hesapla_icra_kesintisi()
        self.assertIn("İCRA KESİNTİSİ HESAPLAMA TABLOSU", dlg.txt_icra_sonuc.toHtml())
        self.assertIn("Hesaplanan İcra Kesintisi (1/4)", dlg.txt_icra_sonuc.toHtml())

        # 5. Sekme: 5746 Ar-Ge ve SGK Tavan
        dlg.tabs.setCurrentIndex(4)
        dlg.spn_arge_brut.setValue(85000.0)
        dlg._hesapla_arge_tesvik()
        self.assertIn("5746 SAYILI KANUN TEŞVİK ANALİZİ", dlg.txt_arge_sonuc.toHtml())
        self.assertIn("5746 SGK İşveren Hissesi Teşviki (%50)", dlg.txt_arge_sonuc.toHtml())

        # 6. Sekme: Toplu Ücret Artışı Önizleme ve Uygulama
        dlg.tabs.setCurrentIndex(5)
        dlg.cmb_artis_turu.setCurrentIndex(0)  # YUZDE
        dlg.spn_artis_degeri.setValue(10.0)
        dlg._preview_toplu_ucret()
        self.assertIn("Eski Ücret", dlg.txt_toplu_sonuc.toHtml())
        self.assertIn("Yeni Ücret", dlg.txt_toplu_sonuc.toHtml())
        dlg._apply_toplu_ucret()

        # Raporlama fonksiyonu testi
        dlg._print_sss_report()

        dlg.close()
        bw.close()
        win.close()

    def test_seri_no_takibi_giris_cikis_servis_ve_dialogs(self) -> None:
        """Zirve Ticari/Finansman: Seri Numarası Takibi, Alış/Satış, Servis Durum Değişiklikleri ve Arayüz Testi."""
        # 1. Seri No takipli yeni stok kartı oluştur
        stok_id = self.repo.upsert_stok(
            firma_id=self.f_bilanco,
            kod="TEL-IPHONE15",
            ad="Apple iPhone 15 128GB Akıllı Telefon",
            barkod="195949012345",
            birim="Adet",
            alis_fiyati=45000.0,
            satis_fiyati=58000.0,
            kdv_orani=20.0,
            kritik_miktar=3.0,
            depo="MERKEZ",
            seri_no_kullan=1,
        )
        stk = self.repo.get_stok(stok_id)
        self.assertEqual(int(stk["seri_no_kullan"]), 1)

        # 2. Seri No Girişi (Açılış/Alış Faturası ile)
        seri_1 = "IMEI-354890123456781"
        seri_2 = "IMEI-354890123456782"
        s1_id = self.repo.save_stok_seri_no_giris(
            firma_id=self.f_bilanco,
            stok_id=stok_id,
            seri_no=seri_1,
            tarih="2026-11-01",
            depo_kodu="MERKEZ",
            belge_turu="FATURA_ALIS",
            evrak_no="ALIS-001",
            cari_unvan="Apple Dağıtım A.Ş.",
        )
        s2_id = self.repo.save_stok_seri_no_giris(
            firma_id=self.f_bilanco,
            stok_id=stok_id,
            seri_no=seri_2,
            tarih="2026-11-01",
            depo_kodu="MERKEZ",
            belge_turu="FATURA_ALIS",
            evrak_no="ALIS-001",
            cari_unvan="Apple Dağıtım A.Ş.",
        )
        self.assertGreater(s1_id, 0)
        self.assertGreater(s2_id, 0)

        seri_listesi = self.repo.list_stok_seri_nolar(self.f_bilanco, stok_id=stok_id)
        self.assertEqual(len(seri_listesi), 2)
        self.assertEqual(seri_listesi[0]["durum"], "STOKTA")

        # 3. Satış Çıkışı (Satıldı Durumu)
        self.repo.save_stok_seri_no_cikis(
            firma_id=self.f_bilanco,
            stok_id=stok_id,
            seri_no=seri_1,
            tarih="2026-11-05",
            belge_turu="FATURA_SATIS",
            evrak_no="SAT-001",
            cari_unvan="Ahmet Yılmaz",
        )
        s1_guncel = next(s for s in self.repo.list_stok_seri_nolar(self.f_bilanco, stok_id=stok_id) if s["id"] == s1_id)
        self.assertEqual(s1_guncel["durum"], "SATILDI")
        self.assertEqual(s1_guncel["cari_unvan"], "Ahmet Yılmaz")

        # 4. Durum Değiştirme (Arıza / Servis / Onarıldı / Müşteriye Teslim / Defolu)
        self.repo.update_seri_no_durum(
            seri_no_id=s1_id,
            yeni_durum="ARIZA",
            tarih="2026-11-10",
            aciklama="Ekran dokunmatiği arızası ile servise geldi.",
            servis_notu="Ön cam ve ekran ünitesi değişecek.",
        )
        s1_ariza = next(s for s in self.repo.list_stok_seri_nolar(self.f_bilanco, stok_id=stok_id) if s["id"] == s1_id)
        self.assertEqual(s1_ariza["durum"], "ARIZA")
        self.assertEqual(s1_ariza["servis_notu"], "Ön cam ve ekran ünitesi değişecek.")

        # Hareket geçmişi doğrulaması
        hareketler = self.repo.get_seri_no_hareketleri(s1_id)
        self.assertGreaterEqual(len(hareketler), 3)  # GIRIS, CIKIS, DURUM_DEGISIKLIGI

        # 5. GUI Diyalogları ve Arayüz Testi
        win = MainWindow(self.repo, firma_id=self.f_bilanco)
        win.show()
        self.app.processEvents()

        # Stok modülünde Seri No Takip butonu ve diyalog
        stk_mod = StokModuleWidget(self.repo, self.f_bilanco, lambda: None, win)
        stk_mod.show()
        self.app.processEvents()

        dlg_seri = ZirveSeriNoTakipDialog(self.repo, self.f_bilanco, secili_stok_id=stok_id, parent=stk_mod)
        dlg_seri.show()
        self.app.processEvents()

        self.assertGreaterEqual(dlg_seri.tbl_seri_takip.rowCount(), 2)

        # Durum filtreleme testi
        idx_ariza = dlg_seri.cmb_durum.findData("ARIZA")
        dlg_seri.cmb_durum.setCurrentIndex(idx_ariza)
        self.assertEqual(dlg_seri.tbl_seri_takip.rowCount(), 1)

        # Rapor baskı testi
        dlg_seri._print_seri_no_dokumu()

        # Yeni Seri No Giriş Diyaloğu & Sıralı Seri Üretici
        dlg_yeni = ZirveYeniSeriNoGirisDialog(self.repo, self.f_bilanco, secili_stok_id=stok_id, varsayilan_miktar=3, parent=dlg_seri)
        dlg_yeni.show()
        self.app.processEvents()

        dlg_yeni.txt_seri_no.setText("SN-2026-100")
        dlg_yeni.spn_miktar.setValue(3)
        dlg_yeni._generate_sirali_seri_nolar()
        self.assertEqual(dlg_yeni.lst_seriler.count(), 3)
        self.assertEqual(dlg_yeni.lst_seriler.item(0).text(), "SN-2026-100")
        self.assertEqual(dlg_yeni.lst_seriler.item(2).text(), "SN-2026-102")

        dlg_yeni._do_save()
        self.assertEqual(len(dlg_yeni.eklenen_seri_nolar), 3)

        dlg_yeni.close()
        dlg_seri.close()
        stk_mod.close()

        # Fatura modülünde Shift+S çağırma testi
        fat_mod = FaturaModuleWidget(self.repo, self.f_bilanco, lambda: None, win)
        fat_mod.show()
        self.app.processEvents()
        fat_mod.open_seri_no_giris(0)

        fat_mod.close()
        win.close()

    def test_stok_birim_degisikligi_coklu_birim_ve_fatura_cevirimi(self) -> None:
        """Zirve Ticari/Finansman: Stok Modülünde Birim Değişikliği, 2./3. Birim Çevrim Katsayıları ve Fatura Entegrasyonu Testi."""
        # 1. Yeni Stok Kartı Tanımlama (1. Birim: Adet, 2. Birim: Paket = 24 Adet, 3. Birim: Koli = 240 Adet)
        stok_id = self.repo.upsert_stok(
            firma_id=self.f_bilanco,
            kod="STK-BIRIM-01",
            ad="Tükenmez Kalem 0.7mm",
            barkod="8690001122334",
            birim="Adet",
            alis_fiyati=10.0,
            satis_fiyati=20.0,
            kdv_orani=20.0,
            kritik_miktar=50.0,
            birim_2="Paket",
            birim_2_katsayi=24.0,
            birim_2_islem="*",
            birim_3="Koli",
            birim_3_katsayi=240.0,
            birim_3_islem="*",
            alis_birimi_no=3,   # Alış birimi: Koli
            satis_birimi_no=1,  # Satış birimi: Adet
        )
        self.assertIsNotNone(stok_id)

        stk = self.repo.get_stok(stok_id)
        self.assertEqual(stk["birim"], "Adet")
        self.assertEqual(stk["birim_2"], "Paket")
        self.assertEqual(stk["birim_2_katsayi"], 24.0)
        self.assertEqual(stk["birim_3"], "Koli")
        self.assertEqual(stk["birim_3_katsayi"], 240.0)
        self.assertEqual(stk["alis_birimi_no"], 3)
        self.assertEqual(stk["satis_birimi_no"], 1)

        # Çarpan hesaplama testi
        carpan_adet = self.repo.get_stok_birim_carpan(stk, "Adet")
        carpan_paket = self.repo.get_stok_birim_carpan(stk, "Paket")
        carpan_koli = self.repo.get_stok_birim_carpan(stk, "Koli")
        self.assertEqual(carpan_adet, 1.0)
        self.assertEqual(carpan_paket, 24.0)
        self.assertEqual(carpan_koli, 240.0)

        # 2. Fatura Modülü Entegrasyonu: Koli ile Alış Yapma (1 Koli Alış -> Stok Hareketine 240 Adet Yansımalı)
        cariler = self.repo.list_cariler(self.f_bilanco)
        cari_id = cariler[0]["id"]

        fatura_id = self.repo.save_fatura(
            firma_id=self.f_bilanco,
            fatura_no="FT-KOLI-001",
            fatura_turu="ALIS",
            tarih="2026-03-01",
            cari_id=cari_id,
            kalemler=[
                {
                    "stok_id": stok_id,
                    "stok_kodu": "STK-BIRIM-01",
                    "stok_adi": "Tükenmez Kalem 0.7mm",
                    "miktar": 2.0,      # 2 Koli
                    "birim": "Koli",
                    "birim_fiyat": 2400.0, # Koli fiyatı (10 TL * 240)
                    "iskonto_orani": 0.0,
                    "kdv_orani": 20.0,
                }
            ],
        )
        self.assertGreater(fatura_id, 0)

        # Stok mevcudu 2 Koli * 240 = 480 Adet olmalıdır
        stk_son = self.repo.get_stok(stok_id)
        self.assertEqual(stk_son["mevcut_miktar"], 480.0)

        # 3. Paket ile Satış Yapma (5 Paket Satış -> 5 * 24 = 120 Adet Çıkış, Kalan 360 Adet)
        fatura_satis_id = self.repo.save_fatura(
            firma_id=self.f_bilanco,
            fatura_no="FT-PKT-001",
            fatura_turu="SATIS",
            tarih="2026-03-02",
            cari_id=cari_id,
            kalemler=[
                {
                    "stok_id": stok_id,
                    "stok_kodu": "STK-BIRIM-01",
                    "stok_adi": "Tükenmez Kalem 0.7mm",
                    "miktar": 5.0,      # 5 Paket
                    "birim": "Paket",
                    "birim_fiyat": 480.0,
                    "iskonto_orani": 0.0,
                    "kdv_orani": 20.0,
                }
            ],
        )
        self.assertGreater(fatura_satis_id, 0)

        stk_kalan = self.repo.get_stok(stok_id)
        self.assertEqual(stk_kalan["mevcut_miktar"], 360.0)

        # 4. Hareket Görmüş Stokta Ana Birim Değiştirme ve Dönüşüm Katsayısı Testi
        # Adet olan ana birimi "Düzine" (12 Adet) yapalım: 1 Eski Adet = 1/12 Düzine veya 1 Düzine = 12 Adet
        # 360 Adet / 12 = 30 Düzine kalmalı
        har_sayisi = self.repo.get_stok_hareket_sayisi(stok_id)
        self.assertEqual(har_sayisi, 2)

        self.repo.degistir_stok_ana_birimi(
            stok_id=stok_id,
            yeni_birim="Düzine",
            cevir_tarihi_hareketler=True,
            donusum_katsayisi=1.0 / 12.0,
        )

        stk_duzine = self.repo.get_stok(stok_id)
        self.assertEqual(stk_duzine["birim"], "Düzine")
        self.assertEqual(stk_duzine["mevcut_miktar"], 30.0)

        # 5. UI Diyalog Testi (ZirveStokBirimDegisikligiDialog & StokModuleWidget)
        win = MainWindow(self.repo, firma_id=self.f_bilanco)
        win.show()
        self.app.processEvents()

        stk_mod = StokModuleWidget(self.repo, self.f_bilanco, lambda: None, win)
        stk_mod.show()
        stk_mod.secili_stok_id = stok_id
        self.app.processEvents()

        dlg_birim = ZirveStokBirimDegisikligiDialog(self.repo, self.f_bilanco, stok_id, parent=stk_mod)
        dlg_birim.show()
        self.app.processEvents()

        self.assertGreater(dlg_birim.hareket_sayisi, 0)
        self.assertTrue(dlg_birim.grp_donusum.isVisible())

        # Form alanlarını güncelle ve kaydet
        dlg_birim.txt_b2.setText("Kutu")
        dlg_birim.spn_b2_kat.setValue(10.0)
        dlg_birim.txt_b3.setText("Sandık")
        dlg_birim.spn_b3_kat.setValue(100.0)
        dlg_birim._do_save()

        stk_guncel = self.repo.get_stok(stok_id)
        self.assertEqual(stk_guncel["birim_2"], "Kutu")
        self.assertEqual(stk_guncel["birim_3"], "Sandık")

        dlg_birim.close()
        stk_mod.close()
        win.close()

    def test_gib_ebelge_entegrasyonu_ve_muhasebelestirme(self) -> None:
        """GİB e-Belge Entegrasyonu (Express Aktarım), SMMM şifreleri ve muhasebeleştirme testi."""
        from zirvepardus.ui.gib_ebelge import (
            ZirveGibEBelgeWidget,
            ZirveSmmmBilgileriDialog,
            ZirveEBelgeEntegrasyonAyarlariDialog,
            ZirveEBelgeOnizlemeDialog,
        )

        win = MainWindow(self.repo, firma_id=self.f_bilanco)
        win.show()
        self.app.processEvents()

        # 1. SMMM Ayarları ve e-Beyanname Şifreleri (F10 / F8)
        smmm_dlg = ZirveSmmmBilgileriDialog(self.repo, parent=win)
        smmm_dlg.txt_vkn.setText("39201948512")
        smmm_dlg.txt_ad_soyad.setText("AHMET METİN YILMAZ")
        smmm_dlg.txt_ebeyan_kod.setText("0618429001")
        smmm_dlg.txt_ebeyan_parola.setText("Zb9812*kL")
        smmm_dlg.txt_ebeyan_sifre.setText("TrPardus2026!")
        smmm_dlg.save_data()

        smmm_data = self.repo.get_smmm_ayarlar()
        self.assertIsNotNone(smmm_data)
        self.assertEqual(smmm_data["vkn_tckn"], "39201948512")
        self.assertEqual(smmm_data["ebeyan_kullanici_kodu"], "0618429001")

        # 2. Bilanço Usulü Firmada GİB e-Belge Widget Başlatma
        gib_widget = ZirveGibEBelgeWidget(self.repo, self.f_bilanco, lambda: None, win)
        gib_widget.show()
        self.app.processEvents()

        self.assertEqual(gib_widget.tabs.count(), 4)
        self.assertTrue(gib_widget.is_bilanco)
        self.assertIn("Muhasebeleştir", gib_widget.btn_muhasebelestir.text())

        # Faturaları İndir (Simülasyon)
        gib_widget._agreement_accepted = True
        belgeler_once = len(self.repo.list_gib_ebelgeler(self.f_bilanco))
        gib_widget.faturalari_indir()
        self.app.processEvents()

        belgeler_sonra = len(self.repo.list_gib_ebelgeler(self.f_bilanco))
        self.assertGreater(belgeler_sonra, belgeler_once)

        # Sekme 1: Kaydedilen Belgeler tablosu
        self.assertGreater(gib_widget.tbl_kaydedilen.rowCount(), 0)

        # Sekme 2: Günlük Raporlar tablosu
        raporlar = self.repo.list_gib_ebelge_raporlar(self.f_bilanco)
        self.assertGreater(len(raporlar), 0)
        self.assertEqual(gib_widget.tbl_raporlar.rowCount(), len(raporlar))

        # Entegrasyon Ayarları Diyaloğu Testi
        ayarlar_dlg = ZirveEBelgeEntegrasyonAyarlariDialog(is_bilanco=True, parent=gib_widget)
        ayarlar = ayarlar_dlg.get_settings()
        self.assertEqual(ayarlar["alis_matrah"], "153.20")
        self.assertEqual(ayarlar["alis_kdv"], "191.20")
        self.assertEqual(ayarlar["kapatma_alis"], "320.01")
        ayarlar_dlg.close()

        # Fatura Görsel / HTML Önizleme Testi
        ornek_belge = self.repo.list_gib_ebelgeler(self.f_bilanco)[0]
        onizleme_dlg = ZirveEBelgeOnizlemeDialog(ornek_belge, parent=gib_widget)
        self.assertIn("GELİR İDARESİ BAŞKANLIĞI", onizleme_dlg.findChild(QtWidgets.QTextBrowser).toHtml())
        onizleme_dlg.close()

        # 3. Bilanço Usulü Fiş Oluşturma (Muhasebeleştir F7)
        # Seçili faturayı muhasebeleştir
        gib_widget.tbl_kaydedilen.selectRow(0)
        gib_widget.muhasebelestir_secili()
        self.app.processEvents()

        # Fişin Genel Muhasebe'de oluştuğunu doğrula
        secili_id = int(gib_widget.tbl_kaydedilen.item(0, 0).text())
        guncel_belge = next(b for b in self.repo.list_gib_ebelgeler(self.f_bilanco) if int(b["id"]) == secili_id)
        self.assertEqual(guncel_belge["durum"], "MUHASEBELESTI")
        self.assertIsNotNone(guncel_belge["muhasebe_fis_id"])

        fis_id = guncel_belge["muhasebe_fis_id"]
        son_fis = self.repo.get_muhasebe_fisi(fis_id)
        self.assertIn("GİB e-Belge", son_fis["aciklama"])

        # Fiş satırlarını (153/600, 191/391, 320/120) kontrol et
        satirlar = son_fis.get("satirlar", [])
        hesap_kodlari = [s["hesap_kodu"] for s in satirlar]
        self.assertTrue(any(hk.startswith("153") or hk.startswith("600") for hk in hesap_kodlari))
        self.assertTrue(any(hk.startswith("191") or hk.startswith("391") for hk in hesap_kodlari))
        self.assertTrue(any(hk.startswith("320") or hk.startswith("120") for hk in hesap_kodlari))

        # 4. İşletme Defteri (2. Sınıf) Firmada Gelir Gider Kaydı Testi
        gib_widget_isletme = ZirveGibEBelgeWidget(self.repo, self.f_isletme, lambda: None, win)
        gib_widget_isletme.show()
        self.app.processEvents()

        self.assertFalse(gib_widget_isletme.is_bilanco)
        self.assertIn("Gelir Gider Kaydı", gib_widget_isletme.btn_muhasebelestir.text())

        # İşletme defteri için faturayı muhasebeleştir
        kayitlar_once = len(self.repo.list_isletme_kayitlari(self.f_isletme, "GIDER"))
        gib_widget_isletme.tbl_kaydedilen.selectRow(0)
        gib_widget_isletme.muhasebelestir_secili()
        self.app.processEvents()

        kayitlar_sonra = len(self.repo.list_isletme_kayitlari(self.f_isletme, "GIDER"))
        self.assertGreater(kayitlar_sonra, kayitlar_once)

        # MainWindow modül geçiş testi
        mod_w = win.open_module("gib_ebelge")
        self.assertIsInstance(mod_w, ZirveGibEBelgeWidget)

        gib_widget_isletme.close()
        gib_widget.close()
        win.close()

    def test_zirve_demirbas_modulu_tam_is_akisi(self) -> None:
        """Zirve Masaüstü: Demirbaş Modülü (Kart oluşturma, F4 kopyalama, F11 alış fişi, F9 satış fişi, 7338 yeniden değerleme)."""
        from zirvepardus.ui.demirbas import (
            DemirbasModuleWidget,
            ZirveDemirbasKopyalamaDialog,
            ZirveDemirbasAlisFisiDialog,
            ZirveDemirbasSatisFisiDialog,
            ZirveYenidenDegerlemeDialog,
            ZirveEnflasyonUyarlamasiDialog,
        )

        win = MainWindow(self.repo, firma_id=self.f_bilanco)
        win.show()
        self.app.processEvents()

        dmb_mod = win.open_module("demirbas")
        self.assertIsInstance(dmb_mod, DemirbasModuleWidget)
        self.app.processEvents()

        # 1. Yeni Demirbaş Kartı Oluşturma [F3 & F2]
        dmb_mod.new_dmb()
        dmb_mod.txt_kod.setText("DMB-TEST-01")
        dmb_mod.txt_ad.setText("Test Sunucu ve Ağ Donanımı")
        dmb_mod.spn_bedel.setValue(80000.0)
        dmb_mod.spn_omur.setValue(4)  # %25
        dmb_mod.spn_onceki_birikmis.setValue(20000.0)
        dmb_mod.save_dmb()
        self.app.processEvents()

        dmb_list = self.repo.list_demirbaslar(self.f_bilanco)
        kayitli = next(d for d in dmb_list if d["kod"] == "DMB-TEST-01")
        self.assertEqual(kayitli["ad"], "Test Sunucu ve Ağ Donanımı")
        self.assertEqual(kayitli["amortisman_orani"], 25.0)
        self.assertEqual(kayitli["yillik_amortisman"], 20000.0)

        # 2. Demirbaş Kopyalama [F4]
        yeni_ids = self.repo.copy_demirbas(kayitli["id"], adet=2, yeni_kodlar=["DMB-TEST-02", "DMB-TEST-03"])
        self.assertEqual(len(yeni_ids), 2)
        dmb_list_after = self.repo.list_demirbaslar(self.f_bilanco)
        kodlar = [d["kod"] for d in dmb_list_after]
        self.assertIn("DMB-TEST-02", kodlar)
        self.assertIn("DMB-TEST-03", kodlar)

        # 3. Demirbaş Alış Muhasebe Fişi Kesme [F11]
        fid_alis = self.repo.demirbas_alis_muhasebelestir(
            demirbas_id=kayitli["id"],
            cari_hesap_kodu="320.01",
            kdv_hesap_kodu="191.20",
            fis_tarihi="2026-01-10",
        )
        self.assertGreater(fid_alis, 0)
        fis_alis = self.repo.get_muhasebe_fisi(fid_alis)
        self.assertIn("Demirbaş Alış Fişi", fis_alis["aciklama"])
        satir_kodlari = [s["hesap_kodu"] for s in fis_alis["satirlar"]]
        self.assertIn("255.01", satir_kodlari)
        self.assertIn("191.20", satir_kodlari)
        self.assertIn("320.01", satir_kodlari)

        # 4. Demirbaş Satış Muhasebe Fişi Kesme [F9]
        fid_satis = self.repo.demirbas_satis_muhasebelestir(
            demirbas_id=kayitli["id"],
            satis_bedeli=95000.0,
            satis_tarihi="2026-01-28",
            satilan_cari_kod="120.01",
            satis_kdv_hesap_kodu="391.20",
            satis_kar_hesap_kodu="679.01",
            satis_zarar_hesap_kodu="689.01",
            satis_fatura_no="SF-00101",
        )
        self.assertGreater(fid_satis, 0)
        fis_satis = self.repo.get_muhasebe_fisi(fid_satis)
        self.assertIn("Demirbaş Satış Fişi", fis_satis["aciklama"])
        satir_satis_kodlari = [s["hesap_kodu"] for s in fis_satis["satirlar"]]
        self.assertIn("120.01", satir_satis_kodlari)
        self.assertIn("257.01", satir_satis_kodlari)
        self.assertIn("255.01", satir_satis_kodlari)
        self.assertIn("679.01", satir_satis_kodlari)  # Satış kârı

        guncel_dmb = self.repo.get_demirbas(kayitli["id"])
        self.assertEqual(guncel_dmb["satildi"], 1)
        self.assertEqual(guncel_dmb["satis_fatura_no"], "SF-00101")

        # 5. 7338 Sayılı Kanun Yeniden Değerleme Hesaplama ve Fiş Kesme
        res_7338 = self.repo.yeniden_degerleme_hesapla_ve_uygula(
            firma_id=self.f_bilanco,
            kanun_turu="7338_GECICI_32",
            degerleme_orani=0.20,  # %20
        )
        self.assertGreater(res_7338["demirbas_sayisi"], 0)
        self.assertGreater(res_7338["toplam_deger_artisi"], 0.0)
        self.assertGreater(res_7338["toplam_odenecek_vergi"], 0.0)

        fid_7338 = self.repo.yeniden_degerleme_muhasebelestir(
            firma_id=self.f_bilanco,
            tarih="2026-01-31",
            aktif_hesap_kodu="255.01",
            birikmis_amort_kodu="257.01",
            deger_artis_fonu_kodu="522.01",
        )
        self.assertGreater(fid_7338, 0)
        fis_7338 = self.repo.get_muhasebe_fisi(fid_7338)
        self.assertIn("Yeniden Değerleme", fis_7338["aciklama"])
        f7338_kodlar = [s["hesap_kodu"] for s in fis_7338["satirlar"]]
        self.assertIn("255.01", f7338_kodlar)
        self.assertIn("522.01", f7338_kodlar)
        self.assertIn("360.90", f7338_kodlar)

        # 6. Binek Araç ve Kıst Amortisman Kontrolü
        dmb_mod.new_dmb()
        dmb_mod.txt_kod.setText("DMB-OTO-01")
        dmb_mod.txt_ad.setText("Şirket Binek Makam Otomobili")
        dmb_mod.dt_alis.setDate(QtCore.QDate(2026, 10, 1))  # 10. Ay (3 ay kıst)
        dmb_mod.spn_bedel.setValue(600000.0)
        dmb_mod.spn_omur.setValue(5)  # %20 yıllık = 120.000 TL, 3 ay kıst = 30.000 TL
        dmb_mod.chk_binek_oto.setChecked(True)
        dmb_mod.chk_kist.setChecked(True)
        dmb_mod.save_dmb()
        self.app.processEvents()

        oto_dmb = next(d for d in self.repo.list_demirbaslar(self.f_bilanco) if d["kod"] == "DMB-OTO-01")
        self.assertEqual(oto_dmb["binek_oto_mu"], 1)
        self.assertEqual(oto_dmb["kist_amortisman"], 1)
        self.assertEqual(oto_dmb["yillik_amortisman"], 30000.0)  # (600.000 * %20 / 12) * 3 = 30.000 TL

        dmb_mod.close()
        win.close()

    def test_bordro_personel_5746_takip_ve_toplu_kanun(self) -> None:
        """Zirve Masaüstü: Bordro/Personel 5746 Takip ve Toplu Kanun No Değiştir Testi.
        
        Resmi Rehber: https://blog.zirveyazilim.net/bordro-personel-5746-takip
        Kapsam:
        1. Personel Kartında Kanun No ve Ar-Ge GV Kodu tanımlama.
        2. Toplu Kanun No Değiştir (Eski: 05510, Yeni: 05746).
        3. 5746 Takip Diyaloğu (Orta Tablo Projeler, Alt Tablo Personel Çalışma Süresi, Aylık Takip Günleri).
        4. 5746 Teşvikli Bordro Tahakkuku (SGK İşveren %50 Hazine Desteği, GV Terkini, DV İstisnası ve Net İlave).
        """
        win = MainWindow(self.repo, firma_id=self.f_bilanco)
        win.show()
        self.app.processEvents()

        bordro_w = win.open_module("bordro")
        self.assertIsNotNone(bordro_w)

        # 1. Ar-Ge Personeli Kartı Oluşturma
        bordro_w.new_personel_form()
        bordro_w.txt_sicil.setText("PER-ARGE-01")
        bordro_w.txt_tc.setText("11111111112")
        bordro_w.txt_ad.setText("Ahmet Ar-Ge Uzmanı")
        bordro_w.cmb_departman.setCurrentText("AR-GE / Bilgi İşlem")
        bordro_w.txt_gorev.setText("Kıdemli Ar-Ge Mühendisi")
        bordro_w.spn_brut.setValue(80000.0)
        bordro_w.cmb_kanun_no.setCurrentIndex(bordro_w.cmb_kanun_no.findData("05746"))
        bordro_w.cmb_arge_gv.setCurrentIndex(bordro_w.cmb_arge_gv.findData("E"))  # Doktoralı (%95 GV)
        bordro_w.save_personel()
        self.app.processEvents()

        p_arge = next(p for p in self.repo.list_personeller(self.f_bilanco) if p["sicil_no"] == "PER-ARGE-01")
        self.assertEqual(p_arge["kanun_no"], "05746")
        self.assertEqual(p_arge["arge_gv_kodu"], "E")

        # 2. Toplu Kanun No Değiştirme
        degisen = self.repo.toplu_kanun_no_degistir(
            firma_id=self.f_bilanco,
            eski_kanun_no="05510",
            yeni_kanun_no="05746",
            sube_veya_departman="TUM_SUBELER",
        )
        self.assertGreaterEqual(degisen, 0)

        # Toplu Kanun Dialog Testi
        from zirvepardus.ui.bordro_beyanname import ZirveTopluKanunDegistirDialog, Zirve5746TakipDialog
        dlg_toplu = ZirveTopluKanunDegistirDialog(self.repo, self.f_bilanco)
        dlg_toplu.cmb_eski_kanun.setCurrentIndex(dlg_toplu.cmb_eski_kanun.findData("*"))
        dlg_toplu.cmb_yeni_kanun.setCurrentIndex(dlg_toplu.cmb_yeni_kanun.findData("05746"))
        dlg_toplu._toplu_degistir()

        # 3. 5746 Takip Diyaloğu ve Proje Yönetimi
        dlg_5746 = Zirve5746TakipDialog(self.repo, self.f_bilanco)
        self.assertGreater(dlg_5746.tbl_personeller.rowCount(), 0)
        self.assertGreater(dlg_5746.tbl_projeler.rowCount(), 0)

        # Yeni proje ekle ve kaydet
        dlg_5746._add_proje_row()
        r_prj = dlg_5746.tbl_projeler.rowCount() - 1
        dlg_5746.tbl_projeler.item(r_prj, 0).setText("Bilişim Vadisi Teknopark")
        dlg_5746.tbl_projeler.item(r_prj, 1).setText("PRJ-5746-AI-2026")
        dlg_5746.tbl_projeler.item(r_prj, 2).setText("Otonom Muhasebe ve Bordro AI Projesi")
        dlg_5746.tbl_projeler.item(r_prj, 3).setText("2026-01-01")
        dlg_5746.tbl_projeler.item(r_prj, 4).setText("2026-12-31")
        dlg_5746.tbl_projeler.item(r_prj, 5).setText("H")  # 5746 Ar-Ge Merkezi

        # Projeye personel ata
        dlg_5746._add_pp_row()
        r_pp = dlg_5746.tbl_proje_personel.rowCount() - 1
        dlg_5746.tbl_proje_personel.item(r_pp, 0).setText("PRJ-5746-AI-2026")
        dlg_5746.tbl_proje_personel.item(r_pp, 0).setData(QtCore.Qt.UserRole + 1, p_arge["id"])
        dlg_5746.tbl_proje_personel.item(r_pp, 1).setText(p_arge["ad_soyad"])
        dlg_5746.tbl_proje_personel.item(r_pp, 2).setText(p_arge["tc_no"])
        dlg_5746.tbl_proje_personel.item(r_pp, 3).setText("180.0")

        # Aylık takip günleri
        dlg_5746.save_all()
        self.app.processEvents()

        # Kayıtların repository doğrulaması
        prj_list = self.repo.list_arge_projeleri(self.f_bilanco)
        self.assertTrue(any(p["proje_kodu"] == "PRJ-5746-AI-2026" for p in prj_list))

        pp_list = self.repo.list_arge_proje_personelleri(self.f_bilanco, "PRJ-5746-AI-2026")
        self.assertTrue(any(pp["personel_id"] == p_arge["id"] for pp in pp_list))

        # 4. 5746 Teşvikli Bordro Tahakkuku
        bid = self.repo.hesapla_ve_kaydet_bordro(
            firma_id=self.f_bilanco,
            personel_id=p_arge["id"],
            donem_ay=1,
            donem_yil=2026,
            prim_gun=30,
            entegre_et=True,
        )
        self.assertGreater(bid, 0)
        bordro_data = self.repo.get_bordro(bid)
        self.assertEqual(bordro_data["kanun_no"], "05746")
        # 5746 SGK işveren desteği > 0 olmalı
        self.assertGreater(bordro_data.get("arge_sgk_isveren_destegi", 0.0), 0.0)
        # 5746 GV terkin tutarı > 0 olmalı
        self.assertGreater(bordro_data.get("arge_gv_terkin_tutari", 0.0), 0.0)
        # 5746 DV istisna tutarı > 0 olmalı
        self.assertGreater(bordro_data.get("arge_dv_istisna_tutari", 0.0), 0.0)

        # Muhasebe fişi kontrolü
        fis_id = self.repo.get_kaynak_fisi_id(self.f_bilanco, "BORDRO", bid)
        self.assertIsNotNone(fis_id)

        dlg_5746.close()
        bordro_w.close()
        win.close()

    def test_bordro_personel_e_isten_cikis_bildirgeler_ve_raporlar(self):
        """Zirve Masaüstü: e-İşten Çıkış, Bildirgeler ve Raporlar (30. Kıdem, 31. İhbar, 24. İbraname ve SGK Ayrılış) Testi.
        
        Resmi Rehber: https://blog.zirveyazilim.net/e-isten-cikis-bildirgeler-raporlar
        """
        from zirvepardus.ui.bordro_beyanname import (
            PersonelBordroWidget,
            ZirveEIstenCikisDialog,
            ZirveIbranameDialog,
            ZirveBildirgeRaporlarDialog,
            ZirveTazminatBordrosuDialog,
        )
        from zirvepardus.ui.main_window import MainWindow

        win = MainWindow(self.repo, firma_id=self.f_bilanco)
        bordro_w = PersonelBordroWidget(self.repo, self.f_bilanco, close_cb=lambda: None, parent=win)

        # 1. İşten Çıkan Personel Tanımla (2 Yıl Kıdemli)
        pid = self.repo.upsert_personel(
            firma_id=self.f_bilanco,
            sicil_no="PER-AYRILAN-01",
            tc_no="44455566677",
            ad_soyad="Kemal İştenayrılan",
            gorevi="Kıdemli Muhasebe Uzmanı",
            ise_giris_tarihi="2024-01-15",
            brut_ucret=35000.0,
            departman="Finans / Muhasebe",
            sgk_statu="NORMAL",
            tesvik_5510=1,
            isten_cikis_tarihi="2026-03-31",
            cikis_kodu="04",
            aktif=0,
        )
        self.assertGreater(pid, 0)

        # Personelin çıkış yaptığı dönemin bordrosunu hazırla (2026/03)
        bid = self.repo.hesapla_ve_kaydet_bordro(
            firma_id=self.f_bilanco,
            personel_id=pid,
            donem_ay=3,
            donem_yil=2026,
            prim_gun=30,
            entegre_et=False,
        )
        self.assertGreater(bid, 0)

        # 2. Bildirge / Raporlar [F6] Merkezi Testi
        dlg_raporlar = ZirveBildirgeRaporlarDialog(self.repo, self.f_bilanco, secili_personel_id=pid, parent=win)
        self.assertEqual(dlg_raporlar.lst_raporlar.count(), 6)
        dlg_raporlar.close()

        # 3. 30. Kıdem Tazminatı Bordrosu Testi
        dlg_kidem = ZirveTazminatBordrosuDialog(self.repo, self.f_bilanco, varsayilan_tur="KIDEM", personel_id=pid, parent=win)
        # Personel seçildi, hesaplama yapıldı mı?
        self.assertIsNotNone(dlg_kidem._aktif_sonuc)
        res_k = dlg_kidem._aktif_sonuc
        self.assertTrue(res_k["kidem_hak_eder"])
        self.assertGreater(res_k["brut_kidem"], 70000.0) # ~2 yıl kıdem
        self.assertGreater(res_k["net_kidem"], 69000.0)
        # Kaydet [F2] testi
        dlg_kidem._kaydet()
        kayitlar_k = self.repo.list_kidem_ihbar_kayitlari(self.f_bilanco, "KIDEM")
        self.assertTrue(any(k["personel_id"] == pid for k in kayitlar_k))
        dlg_kidem.close()

        # 4. 31. İhbar Tazminatı Bordrosu Testi
        dlg_ihbar = ZirveTazminatBordrosuDialog(self.repo, self.f_bilanco, varsayilan_tur="IHBAR", personel_id=pid, parent=win)
        self.assertIsNotNone(dlg_ihbar._aktif_sonuc)
        res_i = dlg_ihbar._aktif_sonuc
        self.assertTrue(res_i["ihbar_hak_eder"])
        self.assertEqual(res_i["ihbar_hafta"], 6) # 1.5 - 3 yıl arası 6 hafta
        self.assertGreater(res_i["brut_ihbar"], 0.0)
        self.assertGreater(res_i["net_ihbar"], 0.0)
        dlg_ihbar._kaydet()
        kayitlar_i = self.repo.list_kidem_ihbar_kayitlari(self.f_bilanco, "IHBAR")
        self.assertTrue(any(k["personel_id"] == pid for k in kayitlar_i))
        dlg_ihbar.close()

        # 5. e-İşten Çıkış ve Sigortalı İşten Ayrılış Bildirgesi Testi
        dlg_cikis = ZirveEIstenCikisDialog(self.repo, self.f_bilanco, personel_id=pid, parent=win)
        self.assertEqual(dlg_cikis.tbl_kazanclar.rowCount(), 5) # Son 5 ay kazançları
        # E-İşten Ayrılma Bildirgesi Hazırla [F6]
        dlg_cikis.submit_sgk_bildirgesi()
        # SGK arşiv kaydı kontrolü
        esgk_list = self.repo.conn.execute(
            "SELECT * FROM edonusum_esgk_kayitlar WHERE firma_id = ? AND personel_id = ? AND islem_turu = 'ISTEN_AYRILIS'",
            (self.f_bilanco, pid),
        ).fetchall()
        self.assertGreaterEqual(len(esgk_list), 1)
        self.assertEqual(esgk_list[0]["cikis_nedeni_kodu"], "04")
        dlg_cikis.close()

        # 6. 24. İbraname Hazırlama ve Yazdırma Testi
        dlg_ibra = ZirveIbranameDialog(self.repo, self.f_bilanco, parent=win)
        self.assertGreaterEqual(dlg_ibra.tbl_kaynak.rowCount(), 1)
        # Personeli seçip sağ listeye aktar
        dlg_ibra.tbl_kaynak.selectRow(dlg_ibra.tbl_kaynak.rowCount() - 1)
        dlg_ibra._ekle_secilenler()
        self.assertGreaterEqual(dlg_ibra.tbl_hedef.rowCount(), 1)
        self.assertTrue(dlg_ibra.btn_yazdir.isEnabled())
        dlg_ibra.close()

        bordro_w.close()
        win.close()

    def test_toplu_ucret_degisikligi_ve_bordro_yazdirma(self):
        """Zirve Masaüstü Bordro/Personel: Toplu Ücret Değişikliği (Oran, Tutar, Eski->Yeni) ve Bordro Hazırlama/Yazdırma."""
        from zirvepardus.ui.bordro_beyanname import (
            PersonelBordroWidget,
            ZirveTopluUcretDegistirDialog,
            ZirveBordroHazirlaDialog,
            ZirveBordroYazdirDialog,
        )

        win = MainWindow(self.repo, firma_id=self.f_bilanco)
        win.show()
        self.app.processEvents()

        bordro_w = PersonelBordroWidget(self.repo, self.f_bilanco, close_cb=lambda: None, parent=win)
        self.app.processEvents()

        # 1. Personel Kartları Tanımlama (1 Normal 40.000 TL, 1 Normal 35.000 TL, 1 Asgari Ücretli 26.005,50 TL)
        p1_id = self.repo.upsert_personel(
            firma_id=self.f_bilanco,
            sicil_no="PER-TOPLU-01",
            tc_no="22233344455",
            ad_soyad="Zirve Test Kıdemli Uzman",
            gorevi="Kıdemli Yazılımcı",
            ise_giris_tarihi="2024-01-01",
            brut_ucret=40000.0,
            asgari_ucretli=0,
            departman="AR-GE / Bilgi İşlem",
        )
        p2_id = self.repo.upsert_personel(
            firma_id=self.f_bilanco,
            sicil_no="PER-TOPLU-02",
            tc_no="33344455566",
            ad_soyad="Zirve Test Muhasebeci",
            gorevi="Muhasebe Yetkilisi",
            ise_giris_tarihi="2024-01-01",
            brut_ucret=35000.0,
            asgari_ucretli=0,
            departman="Genel Yönetim",
        )
        p_asgari_id = self.repo.upsert_personel(
            firma_id=self.f_bilanco,
            sicil_no="PER-ASGARI-01",
            tc_no="44455566677",
            ad_soyad="Zirve Test Asgari Personel",
            gorevi="Destek Elemanı",
            ise_giris_tarihi="2024-01-01",
            brut_ucret=26005.50,
            asgari_ucretli=1,
            departman="Genel Yönetim",
        )

        # 2. Toplu Ücret Değişikliği Testi - 1. Yöntem: Oran (%) ile Ücret Artışı
        dlg_ucret = ZirveTopluUcretDegistirDialog(self.repo, self.f_bilanco, parent=win)
        self.assertGreaterEqual(dlg_ucret.tbl_personeller.rowCount(), 3)
        # Asgari ücretlinin checkbox'ı devre dışı olmalı
        for r in range(dlg_ucret.tbl_personeller.rowCount()):
            it = dlg_ucret.tbl_personeller.item(r, 1)
            if it and it.data(QtCore.Qt.UserRole) == p_asgari_id:
                chk = dlg_ucret.tbl_personeller.cellWidget(r, 0).findChild(QtWidgets.QCheckBox)
                self.assertFalse(chk.isEnabled())

        # Oran %20 artış uygula
        dlg_ucret.spn_oran.setValue(20.0)
        dlg_ucret._hesapla_yeni_ucret("ORAN")
        degisen = self.repo.toplu_ucret_degistir(self.f_bilanco, [p1_id, p_asgari_id], "ORAN", 20.0)
        # Sadece p1 değişmeli, asgari ücretli muaf olmalı
        self.assertEqual(degisen, 1)
        p1 = self.repo.get_personel(p1_id)
        self.assertAlmostEqual(p1["brut_ucret"], 48000.0, places=2)
        p_asgari = self.repo.get_personel(p_asgari_id)
        self.assertAlmostEqual(p_asgari["brut_ucret"], 26005.50, places=2)

        # 3. Toplu Ücret Değişikliği Testi - 2. Yöntem: Tutar (TL) ile Ücret Artışı
        degisen_tutar = self.repo.toplu_ucret_degistir(self.f_bilanco, [p2_id], "TUTAR", 5000.0)
        self.assertEqual(degisen_tutar, 1)
        p2 = self.repo.get_personel(p2_id)
        self.assertAlmostEqual(p2["brut_ucret"], 40000.0, places=2) # 35000 + 5000 = 40000

        # 4. Toplu Ücret Değişikliği Testi - 3. Yöntem: Eski Ücret -> Yeni Ücret ile Toplu Değiştirme
        # Mevcut ücreti 40000 TL olan p2'yi 45000 TL yapalım
        degisen_ey = self.repo.toplu_ucret_eski_yeni_degistir(self.f_bilanco, 40000.0, 45000.0)
        self.assertEqual(degisen_ey, 1)
        p2_son = self.repo.get_personel(p2_id)
        self.assertAlmostEqual(p2_son["brut_ucret"], 45000.0, places=2)
        dlg_ucret.close()

        # 5. Bordro Hazırla [F9] Dialog Testi
        dlg_hazirla = ZirveBordroHazirlaDialog(self.repo, self.f_bilanco, parent=win)
        self.assertGreaterEqual(dlg_hazirla.tbl_puantaj.rowCount(), 3)
        dlg_hazirla.cmb_ay.setCurrentIndex(2) # 3. Ay (Mart)
        dlg_hazirla.spn_yil.setValue(2026)
        dlg_hazirla._onayla_ve_kaydet()
        # Bordroların kaydedildiğini doğrula
        bordrolar = self.repo.list_bordrolar(self.f_bilanco, donem_ay=3, donem_yil=2026)
        self.assertGreaterEqual(len(bordrolar), 3)
        dlg_hazirla.close()

        # 6. Bordro Yazdır [F12] Dialog Testi
        dlg_yazdir = ZirveBordroYazdirDialog(self.repo, self.f_bilanco, donem_ay=3, donem_yil=2026, parent=win)
        self.assertEqual(dlg_yazdir.cmb_islem_tipi.currentText(), "Seçilen Firma")
        # Aynı sayfada dök işareti varsayılan False olmalı
        self.assertFalse(dlg_yazdir.chk_ayni_sayfada.isChecked())
        dlg_yazdir._goster_f12() # HTML/PDF render headless safe
        dlg_yazdir.close()

    def test_icra_nafaka_ve_bes_islemleri(self):
        """Zirve Desktop 'Bordro/Personel Modülünde İcra, Nafaka ve BES' kılavuzu entegrasyon testi.

        Rehber: https://blog.zirveyazilim.net/bordro-personel-icra-nafaka-ve-bes
        Kapsam:
          1. İcra Takip:
             - Öncelik Sırası (1, 2) ve kuralı: Sistem aynı anda birden fazla icra kesmez.
             - Öncelik 1 tamamlanana kadar (kalan borç bitene dek) 1/4 kesinti uygulanır, sonra 2'ye geçer.
          2. Nafaka Takip:
             - Sabit aylık nafaka kesintisi tanımlama ve takip.
          3. BES (Bireysel Emeklilik Sistemi):
             - Toplu BES Uygula (%3 yasal oran).
             - Online BES (Anadolu Hayat Entegrasyonu).
             - BES EXCEL ve Maaş EXCEL dökümleri.
          4. Bordro Otomatik Kesinti Entegrasyonu:
             - Bordro hesaplanırken aktif BES, Nafaka ve öncelikli İcra'nın otomatik net ücretten kesilmesi.
          5. ZirveIcraNafakaBesDialog UI bileşenleri ve kontrolleri.
        """
        from zirvepardus.ui.bordro_beyanname import PersonelBordroWidget, ZirveIcraNafakaBesDialog

        win = MainWindow(self.repo, firma_id=self.f_bilanco)
        win.show()
        self.app.processEvents()

        # Test personeli
        p_id = self.repo.upsert_personel(
            firma_id=self.f_bilanco,
            sicil_no="PER-ICRA-01",
            tc_no="33333333333",
            ad_soyad="Ahmet Kesintili",
            departman="Üretim",
            gorevi="Usta",
            ise_giris_tarihi="2024-01-15",
            brut_ucret=40000.0,
            aktif=1,
        )

        # 1. İcra Kayıtları (Öncelik Sırası 1 ve 2)
        icra1_id = self.repo.save_icra_dosyasi(
            firma_id=self.f_bilanco,
            personel_id=p_id,
            icra_dairesi="İstanbul 1. İcra Dairesi",
            dosya_no="2026/1001",
            alacakli_adi="X Varlık Yönetim A.Ş.",
            toplam_borc=10000.0,
            kalan_borc=10000.0,
            kesinti_turu="ORAN_1_4",
            oncelik_sirasi=1,
            baslangic_yil=2026,
            baslangic_ay=1,
            durum="AKTIF",
        )
        self.assertIsNotNone(icra1_id)

        icra2_id = self.repo.save_icra_dosyasi(
            firma_id=self.f_bilanco,
            personel_id=p_id,
            icra_dairesi="Ankara 3. İcra Dairesi",
            dosya_no="2026/2002",
            alacakli_adi="Y Finansman A.Ş.",
            toplam_borc=25000.0,
            kalan_borc=25000.0,
            kesinti_turu="ORAN_1_4",
            oncelik_sirasi=2,
            baslangic_yil=2026,
            baslangic_ay=1,
            durum="AKTIF",
        )
        self.assertIsNotNone(icra2_id)

        # Aktif icra kesintisi kontrolü (Öncelik sırası 1 olan gelmeli, 30.000 TL netin %25'i = 7.500 TL)
        kesinti_tutar = self.repo.get_aktif_icra_kesintisi(self.f_bilanco, p_id, net_maas=30000.0, donem_yil=2026, donem_ay=1)
        self.assertAlmostEqual(kesinti_tutar, 7500.0, places=2)

        # 2. Nafaka Kaydı
        nafaka_id = self.repo.save_nafaka_dosyasi(
            firma_id=self.f_bilanco,
            personel_id=p_id,
            mahkeme_veya_daire="İstanbul 2. Aile Mahkemesi",
            dosya_no="2025/555",
            alacakli_adi="Ayşe Kesintili",
            aylik_nafaka_tutari=3500.0,
            baslangic_yil=2026,
            baslangic_ay=1,
            durum="AKTIF",
        )
        self.assertIsNotNone(nafaka_id)
        nafaka_tutar = self.repo.get_aktif_nafaka_kesintisi(self.f_bilanco, p_id, donem_yil=2026, donem_ay=1)
        self.assertAlmostEqual(nafaka_tutar, 3500.0, places=2)

        # 3. BES Kaydı ve Toplu BES Uygula (%3)
        etkilenen_bes = self.repo.toplu_bes_uygula(
            firma_id=self.f_bilanco,
            kapsam="TUM_FIRMA",
            kesinti_orani=3.0,
            bes_sirketi="Anadolu Hayat Emeklilik",
            bes_aktif=True,
        )
        self.assertGreaterEqual(etkilenen_bes, 1)

        bes_bilgi = self.repo.get_personel_bes_kaydi(self.f_bilanco, p_id)
        self.assertIsNotNone(bes_bilgi)
        self.assertEqual(bes_bilgi["bes_sirketi"], "Anadolu Hayat Emeklilik")
        self.assertAlmostEqual(bes_bilgi["kesinti_orani"], 3.0, places=2)

        # Aktif BES kesinti tutarı (40.000 * %3 = 1.200 TL)
        bes_tutar = self.repo.get_aktif_bes_kesintisi(self.f_bilanco, p_id, brut_kazanc=40000.0)
        self.assertAlmostEqual(bes_tutar, 1200.0, places=2)

        # 4. Bordro Hesaplama ve Otomatik Kesinti Entegrasyonu
        b_id = self.repo.hesapla_ve_kaydet_bordro(
            firma_id=self.f_bilanco,
            personel_id=p_id,
            donem_ay=1,
            donem_yil=2026,
            prim_gun=30,
            normal_gun=30,
            ek_brut=0.0,
            entegre_et=False,
        )
        bordro = self.repo.get_bordro(b_id)
        self.assertIsNotNone(bordro)
        # BES kesintisi (1200 TL) bordroya yansımış olmalı
        self.assertAlmostEqual(bordro["kesinti_bes"], 1200.0, places=2)
        # İcra kesintisi bordroya yansımış olmalı
        self.assertGreater(bordro["kesinti_icra"], 0.0)

        # 5. UI Dialog Testi (ZirveIcraNafakaBesDialog)
        pw = PersonelBordroWidget(self.repo, self.f_bilanco, close_cb=lambda: None, parent=win)
        dlg = ZirveIcraNafakaBesDialog(self.repo, self.f_bilanco, personel_id=p_id, parent=pw)
        self.assertEqual(dlg.tabs.count(), 3)
        self.assertEqual(dlg.tabs.tabText(0), "1. ⚖️ İcra Takip (Sıralı Kesinti)")
        self.assertEqual(dlg.tabs.tabText(1), "2. 👨‍👩‍👧 Nafaka Takip")
        self.assertEqual(dlg.tabs.tabText(2), "3. 🛡️ BES & Tahsilat Dosyaları (Excel)")

        # Tab 1: İcra Listesi
        self.assertGreaterEqual(dlg.tbl_icra.rowCount(), 2)
        # Tab 2: Nafaka Listesi
        dlg.tabs.setCurrentIndex(1)
        self.assertGreaterEqual(dlg.tbl_nafaka.rowCount(), 1)
        # Tab 3: BES & Excel export simülasyonları
        dlg.tabs.setCurrentIndex(2)
        dlg._online_bes_entegrasyonu()
        dlg._export_bes_excel()
        dlg._export_maas_excel()

        dlg.close()
    def test_toplu_isten_cikis_ve_personel_kopyalama(self):
        """Zirve Desktop 'Bordro/Personel Modülünde Toplu İşten Çıkış ve Personel Kopyalama' testi.

        Rehber: https://blog.zirveyazilim.net/toplu-isten-cikis-ve-personel-kopyalama
        Kapsam:
          1. Toplu İşten Çıkış:
             - Firma Şube Listesi / Proje bazlı personellerin filtrelenmesi.
             - İşten Çıkış Tarihi ve İşten Çıkış Sebebi (Kod: 16 - Nakil vb.).
             - Seçilen Personelleri İşten Çıkart [F2] ile toplu çıkış kaydı ve SGK e-Sigorta kaydı.
             - Toplu İşten Çıkış XML dosyası oluşturma desteği.
          2. Personel Kopyalama (Transfer / Nakil):
             - Şube / Firma seçimi.
             - Seçilen personellerin yeni işe gireceği firma / şube ve yeni işe giriş tarihi seçimi.
             - Kopyala [F2] butonuyla personellerin özlük haklarıyla yeni firmaya aktarılması.
          3. UI Entegrasyonları:
             - ZirveTopluIstenCikisDialog ve ZirvePersonelKopyalaDialog pencereleri.
             - PersonelBordroWidget üst bar ve sağ tık menü butonları.
        """
        from zirvepardus.ui.bordro_beyanname import (
            PersonelBordroWidget,
            ZirveTopluIstenCikisDialog,
            ZirvePersonelKopyalaDialog,
        )

        win = MainWindow(self.repo, firma_id=self.f_bilanco)
        win.show()
        self.app.processEvents()

        # Kaynak firma için 2 aktif personel ekle
        p1_id = self.repo.upsert_personel(
            firma_id=self.f_bilanco,
            sicil_no="PER-NAKIL-01",
            tc_no="44444444441",
            ad_soyad="Mehmet Transfer",
            departman="Üretim",
            gorevi="Usta Başı",
            ise_giris_tarihi="2023-05-01",
            brut_ucret=45000.0,
            aktif=1,
        )
        p2_id = self.repo.upsert_personel(
            firma_id=self.f_bilanco,
            sicil_no="PER-NAKIL-02",
            tc_no="44444444442",
            ad_soyad="Ali Nakil",
            departman="Üretim",
            gorevi="Montaj Elemanı",
            ise_giris_tarihi="2023-06-01",
            brut_ucret=35000.0,
            aktif=1,
        )

        # 1. Toplu İşten Çıkış Testi
        dlg_cikis = ZirveTopluIstenCikisDialog(self.repo, self.f_bilanco, parent=win)
        self.assertGreaterEqual(dlg_cikis.tbl_personeller.rowCount(), 2)

        # XML çıktısını test et
        xml_res = dlg_cikis._generate_sgk_xml()
        self.assertIn("SGK_TOPLU_ISTEN_AYRILIS_BILDIRGESI", xml_res)
        self.assertIn("44444444441", xml_res)

        # Toplu çıkış uygula
        cikis_yapilan = self.repo.toplu_isten_cikis(
            firma_id=self.f_bilanco,
            personel_ids=[p1_id, p2_id],
            cikis_tarihi="2026-03-31",
            cikis_kodu="16",
            sgk_bildirgesi_olustur=True,
        )
        self.assertEqual(cikis_yapilan, 2)

        # Çıkış kayıtlarını doğrula
        p1_son = self.repo.get_personel(p1_id)
        self.assertEqual(p1_son["isten_cikis_tarihi"], "2026-03-31")
        self.assertEqual(p1_son["cikis_kodu"], "16")
        self.assertEqual(p1_son["aktif"], 0)

        # SGK arşiv kaydının oluştuğunu doğrula
        sgk_kayitlar = self.repo.list_esgk_kayitlar(self.f_bilanco)
        ayrilis_bulundu = any(k.get("islem_turu") == "ISTEN_AYRILIS" and k.get("tc_kimlik_no") == "44444444441" for k in sgk_kayitlar)
        self.assertTrue(ayrilis_bulundu)
        dlg_cikis.close()

        # 2. Personel Kopyalama (Transfer / Nakil) Testi
        dlg_kopya = ZirvePersonelKopyalaDialog(self.repo, self.f_bilanco, parent=win)
        self.assertGreaterEqual(dlg_kopya.tbl_personeller.rowCount(), 2)

        # Hedef firma (f_isletme) seçilerek kopyalama işlemi
        kopyalanan_ids = self.repo.kopyala_personeller(
            kaynak_firma_id=self.f_bilanco,
            hedef_firma_id=self.f_isletme,
            personel_ids=[p1_id, p2_id],
            yeni_ise_giris_tarihi="2026-04-01",
            hedef_sube_adi="2. Şube (Fabrika)",
        )
        self.assertEqual(len(kopyalanan_ids), 2)

        # Hedef firmada personellerin aktif ve doğru tarihte oluştuğunu doğrula
        p1_hedef = self.repo.get_personel(kopyalanan_ids[0])
        self.assertEqual(p1_hedef["firma_id"], self.f_isletme)
        self.assertEqual(p1_hedef["tc_no"], "44444444441")
        self.assertEqual(p1_hedef["ise_giris_tarihi"], "2026-04-01")
        self.assertEqual(p1_hedef["isten_cikis_tarihi"], "")
        self.assertEqual(p1_hedef["aktif"], 1)
        self.assertEqual(p1_hedef["sube_adi"], "2. Şube (Fabrika)")

        dlg_kopya.close()

        # 3. PersonelBordroWidget Buton ve Menü Kontrolleri
        pw = PersonelBordroWidget(self.repo, self.f_bilanco, close_cb=lambda: None, parent=win)
        self.assertTrue(hasattr(pw, "open_toplu_isten_cikis_dialog"))
        self.assertTrue(hasattr(pw, "open_personel_kopyala_dialog"))

        pw.close()
        win.close()

    def test_fazla_mesai_izin_ek_odeme_ve_avans(self) -> None:
        """Zirve Masaüstü: Bordro/Personel Fazla Mesai, İzin, Ek Ödeme, Ek Kesinti ve Avans Entegrasyon Testi.
        
        Resmi Kaynak: https://blog.zirveyazilim.net/bordro-personel-fazla-mesai-avans
        Test Edilen Özellikler:
        1. Fazla Mesai Kayıtları ve Toplu Mesai Dağıtımı [F3] (1. Hafta içi, 2. Bayram, 3. Hafta sonu).
        2. Personel Ek Ödeme Cetveli (Prim sabit tutar ve Günlük Yol ÇG çarpanı).
        3. Personel Ek Kesinti Cetveli (Kasa Tazminatı 300 TL).
        4. Personel Avans Cetveli (Avans tutarı 4.000 TL).
        5. Personel İzin Cetveli (Yıllık İzin kaydı).
        6. Bordro Hazırla [F9] ve izin_mesai_avans_kullan flag'i ile bordro kalemlerine otomatik aktarımı.
        7. ZirveFazlaMesaiDialog ve ZirveIzinOdemeAvansDialog UI ekranları ve butonları.
        """
        from zirvepardus.ui.bordro_beyanname import (
            ZirveFazlaMesaiDialog,
            ZirveIzinOdemeAvansDialog,
            ZirveBordroHazirlaDialog,
        )

        win = QtWidgets.QMainWindow()
        win.show()
        self.app.processEvents()

        # 1. Test Personelleri Tanımla
        p1_id = self.repo.save_personel(
            firma_id=self.f_bilanco,
            sicil_no="MESAI-01",
            tc_no="55555555551",
            ad_soyad="Mesai Personeli 1",
            ise_giris_tarihi="2026-01-01",
            brut_ucret=30000.0, # Saatlik brüt: 30000 / 225 = 133.333 TL
            aktif=1,
        )
        p2_id = self.repo.save_personel(
            firma_id=self.f_bilanco,
            sicil_no="MESAI-02",
            tc_no="55555555552",
            ad_soyad="Mesai Personeli 2",
            ise_giris_tarihi="2026-01-01",
            brut_ucret=36000.0,
            aktif=1,
        )

        # 2. Fazla Mesai Kayıtları [F3]
        # P1 için 7.5 saat Hafta İçi (%50 zamlı -> 1.5x)
        m1_id = self.repo.save_mesai_kaydi(
            firma_id=self.f_bilanco,
            personel_id=p1_id,
            mesai_tarihi="2026-05-10",
            mesai_tipi=1,
            saat=7.5,
            carpan=1.5,
            aciklama="Hafta içi fazla mesai",
        )
        self.assertGreater(m1_id, 0)

        # Toplu Mesai Ver [F3]: P1 ve P2 için 19 Mayıs Resmi Bayram Tatili (2. Mesai, 1.5x, 7.5 saat)
        eklenen_mesai = self.repo.toplu_mesai_ver(
            firma_id=self.f_bilanco,
            personel_ids=[p1_id, p2_id],
            mesai_tarihi="2026-05-19",
            mesai_tipi=2,
            saat=7.5,
            carpan=1.5,
            aciklama="19 Mayıs Gençlik ve Spor Bayramı Mesaisi",
        )
        self.assertEqual(eklenen_mesai, 2)

        # Kayıtlı mesaileri listele
        p1_mesailer = self.repo.list_mesai_kayitlari(self.f_bilanco, personel_id=p1_id, yil=2026, ay=5)
        self.assertEqual(len(p1_mesailer), 2)
        toplam_mesai_saat = sum(m["saat"] for m in p1_mesailer)
        self.assertEqual(toplam_mesai_saat, 15.0)

        # 3. Personel Ek Ödeme Cetveli
        # Sabit Tutar: Prim 2.500 TL
        o1_id = self.repo.save_ek_odeme(
            firma_id=self.f_bilanco,
            personel_id=p1_id,
            donem_yil=2026,
            donem_ay=5,
            odeme_adi="Performans Primi",
            hesaplama_turu="SABIT_TUTAR",
            tutar=2500.0,
        )
        self.assertGreater(o1_id, 0)

        # Değer x Çarpan (ÇG): Günlük 100 TL Yol Yardımı (30 gün * 100 = 3000 TL)
        o2_id = self.repo.save_ek_odeme(
            firma_id=self.f_bilanco,
            personel_id=p1_id,
            donem_yil=2026,
            donem_ay=5,
            odeme_adi="Yol Yardımı (ÇG)",
            hesaplama_turu="CARPAN_CG",
            deger=100.0,
            carpan_tipi="CG",
        )
        self.assertGreater(o2_id, 0)

        # 4. Personel Ek Kesinti Cetveli
        # Kasa Tazminatı 300 TL
        k1_id = self.repo.save_ek_kesinti(
            firma_id=self.f_bilanco,
            personel_id=p1_id,
            donem_yil=2026,
            donem_ay=5,
            kesinti_adi="Kasa Tazminatı Kesintisi",
            tutar=300.0,
        )
        self.assertGreater(k1_id, 0)

        # 5. Personel Avans Cetveli
        # 4.000 TL Avans
        a1_id = self.repo.save_avans(
            firma_id=self.f_bilanco,
            personel_id=p1_id,
            donem_yil=2026,
            donem_ay=5,
            avans_tarihi="2026-05-15",
            avans_tutari=4000.0,
            aciklama="Mayıs ayı maaş avansı",
        )
        self.assertGreater(a1_id, 0)

        # 6. Personel İzin Cetveli
        # 3 günlük Yıllık İzin
        iz1_id = self.repo.save_izin(
            firma_id=self.f_bilanco,
            personel_id=p1_id,
            izin_tipi="YILLIK_IZIN",
            baslangic_tarihi="2026-05-20",
            bitis_tarihi="2026-05-22",
            gun_sayisi=3,
            ucretli_mi=1,
            aciklama="Yıllık ücretli izin",
        )
        self.assertGreater(iz1_id, 0)

        # 7. Aylık Otomatik Kalem Toplamlarını Doğrula
        otomatik = self.repo.get_personel_aylik_mesai_ve_ek_kalemler(
            firma_id=self.f_bilanco,
            personel_id=p1_id,
            yil=2026,
            ay=5,
            prim_gun=30,
        )
        self.assertEqual(otomatik["toplam_mesai_saat"], 15.0)
        self.assertGreater(otomatik["toplam_mesai_ucreti"], 0.0)
        # Ek ödeme: 2500 (prim) + 3000 (100 * 30 gün yol) = 5500 TL
        self.assertEqual(otomatik["toplam_ek_odeme"], 5500.0)
        self.assertEqual(otomatik["toplam_ek_kesinti"], 300.0)
        self.assertEqual(otomatik["toplam_avans"], 4000.0)
        self.assertEqual(otomatik["toplam_izin_gun"], 3)

        # 8. Bordro Hazırla Entegrasyonu: izin_mesai_avans_kullan=True
        b_id = self.repo.hesapla_ve_kaydet_bordro(
            firma_id=self.f_bilanco,
            personel_id=p1_id,
            donem_ay=5,
            donem_yil=2026,
            prim_gun=30,
            normal_gun=30,
            izin_mesai_avans_kullan=True,
        )
        self.assertGreater(b_id, 0)

        # Bordro kaydını veritabanından çek ve doğrula
        bordro = self.repo.get_bordro(b_id)
        self.assertEqual(bordro["mesai_saat"], 15.0)
        self.assertEqual(bordro["ek_kazanc"], 5500.0)
        self.assertEqual(bordro["kesinti_avans"], 4000.0)
        self.assertEqual(bordro["izin_gun"], 3)
        self.assertGreater(bordro["brut_kazanc"], 30000.0 + 5500.0)
        # Avans ve ek kesinti net ücretten düşmüş olmalı
        self.assertGreater(bordro["net_odenen"], 0.0)

        # 9. UI Dialogları Testi (Offscreen açılış ve kontroller)
        pw = PersonelBordroWidget(self.repo, self.f_bilanco, close_cb=lambda: None, parent=win)
        self.assertTrue(hasattr(pw, "open_fazla_mesai_dialog"))
        self.assertTrue(hasattr(pw, "open_izin_odeme_avans_dialog"))

        # Fazla Mesai Dialog
        dlg_mesai = ZirveFazlaMesaiDialog(self.repo, self.f_bilanco, personel_id=p1_id, parent=win)
        self.assertEqual(dlg_mesai.tab_widget.count(), 2)
        dlg_mesai._load_kayitlar()
        self.assertGreaterEqual(dlg_mesai.tbl_kayitlar.rowCount(), 2)
        dlg_mesai.close()

        # İzin, Ödeme, Avans Dialog
        dlg_izin = ZirveIzinOdemeAvansDialog(self.repo, self.f_bilanco, personel_id=p1_id, parent=win)
        self.assertEqual(dlg_izin.tabs.count(), 4)
        self.assertGreaterEqual(dlg_izin.tbl_odemeler.rowCount(), 2)
        self.assertGreaterEqual(dlg_izin.tbl_kesintiler.rowCount(), 1)
        self.assertGreaterEqual(dlg_izin.tbl_avanslar.rowCount(), 1)
        self.assertGreaterEqual(dlg_izin.tbl_izinler.rowCount(), 1)
        dlg_izin.close()

        # Bordro Hazırla Dialog Önizleme
        dlg_bh = ZirveBordroHazirlaDialog(self.repo, self.f_bilanco, parent=win)
        idx_ay5 = dlg_bh.cmb_ay.findData(5)
        dlg_bh.cmb_ay.setCurrentIndex(idx_ay5)
        dlg_bh.spn_yil.setValue(2026)
        dlg_bh.chk_ek_kayitlar.setChecked(True)
        dlg_bh._puantaj_onizle()
        self.assertGreaterEqual(dlg_bh.tbl_puantaj.rowCount(), 2)
        dlg_bh.close()

        pw.close()
        win.close()

    def test_personel_tanimlama_ayarlar_ve_bordro_hazirlama(self) -> None:
        """Zirve Masaüstü: Ayarlar [F7], Kanuni Parametreler, Personel Tanımlama ve Bordro Hazırlama Testi.
        
        Resmi Rehber: https://blog.zirveyazilim.net/personel-tanimlama-bordro-hazirlama
        Test Adımları:
        1. Ayarlar [F7] & Kanuni Değerler:
           - get_bordro_parametreleri ve save_bordro_parametreleri
           - copy_bordro_ayarlari ile önceki yıl (2025 -> 2026) parametre kopyalama
           - ZirveBordroAyarlarDialog üzerinden 'Kanuni Değerleri İnternetten Güncelle' simülasyonu
        2. Personel Tanımlama & Gelişmiş Özlük Bilgileri:
           - tahakkuk_sekli ('NET' ve 'BRUT')
           - personel_grubu ('STAJYER', 'NORMAL', 'EMEKLİ', 'YÖNETİCİ', 'AR-GE')
           - otomatik_bes ('E' ve 'H')
           - Personel kartlarının veri tabanında doğru kolonlarla saklanması
        3. e-İşe Giriş Bildirgesi [F6]:
           - kaydet_esgk_ise_giris_bildirgesi ile SGK e-Sigorta onay kaydı ve barkod oluşumu
           - ZirveEIseGirisDialog offscreen testi ve XML dosya hazırlığı
        4. Bordro Hazırlama [F9]:
           - ZirveBordroHazirlaDialog: Bordro Tipi ('Tüm Personeller' vs 'Seçilen Personel')
           - Bordro Hazırlama Şekli ('Standart Bordro Hazırla' vs 'İzin, fazla mesai ve avans kayıtlarını kullan')
           - Puantaj kontrolü ve bordro tahakkuku
        """
        from zirvepardus.ui.bordro_beyanname import ZirveBordroAyarlarDialog, ZirveEIseGirisDialog, ZirveBordroHazirlaDialog

        # 1. Bordro Parametreleri & Ayarlar [F7] Testi
        p_2025 = self.repo.get_bordro_parametreleri(self.f_bilanco, yil=2025)
        self.assertEqual(p_2025["yil"], 2025)
        self.repo.save_bordro_parametreleri(
            firma_id=self.f_bilanco,
            yil=2025,
            taban_ucret=20002.50,
            tavan_ucret=150018.75,
            asgari_ucret_net=17002.12,
            yemek_istisnasi_gunluk=157.0,
            yol_istisnasi_gunluk=76.0,
        )
        p_2025_updated = self.repo.get_bordro_parametreleri(self.f_bilanco, yil=2025)
        self.assertEqual(p_2025_updated["taban_ucret"], 20002.50)

        # 2025 -> 2026 kopyalama
        kopya_res = self.repo.copy_bordro_ayarlari(self.f_bilanco, kaynak_yil=2025, hedef_yil=2026)
        self.assertTrue(kopya_res)
        p_2026 = self.repo.get_bordro_parametreleri(self.f_bilanco, yil=2026)
        self.assertEqual(p_2026["taban_ucret"], 20002.50)

        # ZirveBordroAyarlarDialog Testi
        win = QtWidgets.QMainWindow()
        dlg_ayar = ZirveBordroAyarlarDialog(self.repo, self.f_bilanco, yil=2026, parent=win)
        self.assertEqual(dlg_ayar.param_tabs.count(), 3)
        dlg_ayar._internetten_guncelle()
        self.assertEqual(dlg_ayar.spn_taban.value(), 26005.50)
        self.assertEqual(dlg_ayar.spn_tavan.value(), 195041.25)
        self.assertEqual(dlg_ayar.spn_net_asgari.value(), 22104.68)
        self.assertEqual(dlg_ayar.spn_yemek.value(), 170.0)
        self.assertEqual(dlg_ayar.spn_yol.value(), 88.0)
        dlg_ayar._kaydet()
        dlg_ayar.close()

        p_2026_guncel = self.repo.get_bordro_parametreleri(self.f_bilanco, yil=2026)
        self.assertEqual(p_2026_guncel["taban_ucret"], 26005.50)
        self.assertEqual(p_2026_guncel["yemek_istisnasi_gunluk"], 170.0)

        # 2. Personel Tanımlama & Gelişmiş Özlük Kartı Testi
        pid_stajyer = self.repo.save_personel(
            firma_id=self.f_bilanco,
            sicil_no="STJ-001",
            tc_no="98765432101",
            ad_soyad="Emre Stajyer",
            gorevi="Stajyer Mühendis",
            ise_giris_tarihi="2026-06-01",
            brut_ucret=13000.0,
            tahakkuk_sekli="NET",
            personel_grubu="STAJYER",
            otomatik_bes="H",
        )
        self.assertGreater(pid_stajyer, 0)
        p_stj = self.repo.get_personel(pid_stajyer)
        self.assertEqual(p_stj["tahakkuk_sekli"], "NET")
        self.assertEqual(p_stj["personel_grubu"], "STAJYER")
        self.assertEqual(p_stj["otomatik_bes"], "H")

        pid_yonetici = self.repo.save_personel(
            firma_id=self.f_bilanco,
            sicil_no="YON-002",
            tc_no="98765432102",
            ad_soyad="Leyla Müdür",
            gorevi="Mali İşler Müdürü",
            ise_giris_tarihi="2026-01-15",
            brut_ucret=95000.0,
            tahakkuk_sekli="BRUT",
            personel_grubu="YONETICI",
            otomatik_bes="E",
        )
        p_yon = self.repo.get_personel(pid_yonetici)
        self.assertEqual(p_yon["tahakkuk_sekli"], "BRUT")
        self.assertEqual(p_yon["personel_grubu"], "YONETICI")
        self.assertEqual(p_yon["otomatik_bes"], "E")

        # 3. e-İşe Giriş Bildirgesi [F6] Testi
        rid = self.repo.kaydet_esgk_ise_giris_bildirgesi(
            firma_id=self.f_bilanco,
            personel_id=pid_stajyer,
            ise_giris_tarihi="2026-06-01",
            sigorta_kolu="07 - Çırak / Stajyer",
            meslek_kodu="3119.01",
            meslek_adi="Mühendislik Stajyeri",
            ucret=13000.0,
        )
        self.assertGreater(rid, 0)
        esgk_list = self.repo.list_esgk_kayitlar(self.f_bilanco)
        ise_giris_kayitlari = [k for k in esgk_list if k["islem_turu"] == "ISE_GIRIS" and k["personel_id"] == pid_stajyer]
        self.assertTrue(len(ise_giris_kayitlari) > 0)
        self.assertTrue(ise_giris_kayitlari[0]["barkod"].startswith("SGK-GIR-"))
        self.assertEqual(ise_giris_kayitlari[0]["durum"], "ONAYLANDI")

        # ZirveEIseGirisDialog Testi
        dlg_egiris = ZirveEIseGirisDialog(self.repo, self.f_bilanco, personel_id=pid_stajyer, parent=win)
        dlg_egiris._on_personel_changed()
        self.assertIn("STJ-001", dlg_egiris.txt_onizleme.toHtml())
        self.assertIn("Emre Stajyer", dlg_egiris.txt_onizleme.toHtml())
        dlg_egiris.close()

        # 4. Bordro Hazırla [F9] Dialog Seçenekleri ve Tahakkuk Testi
        dlg_bh = ZirveBordroHazirlaDialog(self.repo, self.f_bilanco, parent=win)
        self.assertEqual(dlg_bh.cmb_bordro_tipi.count(), 2)
        self.assertEqual(dlg_bh.cmb_hazirlama_sekli.count(), 2)

        # Standart Bordro Hazırla seçimi
        dlg_bh.cmb_hazirlama_sekli.setCurrentIndex(1) # Standart
        dlg_bh.cmb_bordro_tipi.setCurrentIndex(0) # Tüm personeller
        dlg_bh._puantaj_onizle()
        self.assertGreaterEqual(dlg_bh.tbl_puantaj.rowCount(), 2)
        dlg_bh.close()

        win.close()

    def test_maas_bordrosu_nasil_hesaplanir(self) -> None:
        """Zirve Blog 'Maaş Bordrosu Nedir? Nasıl Hesaplanır?' Resmi Rehber Testi.
        
        Resmi Rehber: https://blog.zirveyazilim.net/maas-bordrosu-nasil-hesaplanir
        İncelenen Hesaplamalar:
        - SGK İşçi Payı (%14)
        - İşsizlik Sigortası İşçi Payı (%1)
        - Gelir Vergisi Matrahı = Brüt - (SGK İşçi + İşsizlik İşçi)
        - Hesaplanan Gelir Vergisi (Dilimli / %15)
        - 7349 Sayılı Asgari Ücret Vergi İstisnası (GV ve DV)
        - Ödenecek Gelir Vergisi ve Ödenecek Damga Vergisi
        - Asgari Ücretli (26.005,50 TL) ve Standart Brüt Ücretli bordro tahakkuku
        - ZirveBordroSssDialog 7. Sekme (Maaş Bordrosu Hesaplama Rehberi)
        """
        from zirvepardus.ui.bordro_beyanname import ZirveBordroSssDialog

        # 1. Asgari Ücretli Personel Oluşturma ve Bordro Tahakkuku (26.005,50 TL)
        pid_asgari = self.repo.save_personel(
            firma_id=self.f_bilanco,
            sicil_no="ASG-001",
            tc_no="11223344556",
            ad_soyad="Asgari Ücretli Çalışan",
            gorevi="Personel",
            ise_giris_tarihi="2026-01-01",
            brut_ucret=26005.50,
            asgari_ucretli=1,
            tesvik_5510=1,
        )

        bid_asgari = self.repo.hesapla_ve_kaydet_bordro(
            firma_id=self.f_bilanco,
            personel_id=pid_asgari,
            donem_ay=1,
            donem_yil=2026,
            prim_gun=30,
            normal_gun=30,
            asgari_ucret_baz=26005.50,
        )

        b_asgari = self.repo.conn.execute("SELECT * FROM bordrolar WHERE id = ?", (bid_asgari,)).fetchone()
        # SGK İşçi Payı (%14): 26.005,50 x 0,14 = 3.640,77 TL
        self.assertAlmostEqual(b_asgari["sgk_isci_payi"], 3640.77, places=2)
        # İşsizlik Sigortası İşçi Payı (%1): 26.005,50 x 0,01 = 260,06 TL
        self.assertAlmostEqual(b_asgari["issizlik_isci_payi"], 260.06, places=2)
        # Gelir Vergisi Matrahı: 26.005,50 - 3.900,83 = 22.104,67 TL
        self.assertAlmostEqual(b_asgari["gelir_vergisi_matrahi"], 22104.67, delta=0.02)
        # 7349 İstisnası nedeniyle ödenecek Gelir ve Damga Vergisi 0 TL olmalı
        self.assertEqual(b_asgari["odenecek_gv"], 0.0)
        self.assertEqual(b_asgari["odenecek_dv"], 0.0)
        # Net Maaş: 26.005,50 - (3.640,77 + 260,06) = 22.104,67 TL
        self.assertAlmostEqual(b_asgari["net_odenen"], 22104.67, delta=0.02)
        # İşveren Maliyeti: 26.005,50 x (1 + 0.155 + 0.02) = 30.556,46 TL
        self.assertAlmostEqual(b_asgari["sgk_isveren_payi"], round(26005.50 * 0.155, 2), places=2)
        self.assertAlmostEqual(b_asgari["issizlik_isveren_payi"], round(26005.50 * 0.02, 2), places=2)

        # 2. Standart Brüt Ücretli Personel Oluşturma (45.000 TL)
        pid_standart = self.repo.save_personel(
            firma_id=self.f_bilanco,
            sicil_no="STD-002",
            tc_no="99887766554",
            ad_soyad="Uzman Personel",
            gorevi="Mühendis",
            ise_giris_tarihi="2026-01-01",
            brut_ucret=45000.0,
            tesvik_5510=1,
        )

        bid_standart = self.repo.hesapla_ve_kaydet_bordro(
            firma_id=self.f_bilanco,
            personel_id=pid_standart,
            donem_ay=1,
            donem_yil=2026,
            prim_gun=30,
            normal_gun=30,
            asgari_ucret_baz=26005.50,
        )

        b_std = self.repo.conn.execute("SELECT * FROM bordrolar WHERE id = ?", (bid_standart,)).fetchone()
        self.assertAlmostEqual(b_std["sgk_isci_payi"], 45000.0 * 0.14, places=2)
        self.assertAlmostEqual(b_std["issizlik_isci_payi"], 45000.0 * 0.01, places=2)
        # Asgari ücreti aştığı için ödenecek vergi oluşur
        self.assertGreater(b_std["odenecek_gv"], 0.0)
        self.assertGreater(b_std["odenecek_dv"], 0.0)
        self.assertGreater(b_std["net_odenen"], 30000.0)

        # 3. ZirveBordroSssDialog 7. Sekme Testi
        win = QtWidgets.QMainWindow()
        dlg_sss = ZirveBordroSssDialog(self.repo, self.f_bilanco, parent=win)
        self.assertEqual(dlg_sss.tabs.count(), 7)
        self.assertIn("Maaş Bordrosu Hesaplama", dlg_sss.tabs.tabText(6))

        # 1. Örnek: Asgari ücret simülasyonu
        dlg_sss.cmb_ornek_secim.setCurrentIndex(0)
        dlg_sss._hesapla_ornek_bordro()
        self.assertIn("RESMİ MAAŞ BORDROSU HESAPLAMA ÇIKTISI", dlg_sss.txt_ornek_sonuc.toHtml())
        self.assertIn("22.104,67 TL", dlg_sss.txt_ornek_sonuc.toHtml())

        # 2. Örnek: Standart brüt ücret simülasyonu
        dlg_sss.cmb_ornek_secim.setCurrentIndex(1)
        dlg_sss._hesapla_ornek_bordro()
        self.assertIn("45.000,00 TL", dlg_sss.txt_ornek_sonuc.toHtml())

        dlg_sss.close()
        win.close()

    def test_yenilenen_serbest_meslek_makbuzu_modulu(self) -> None:
        """Zirve Masaüstü / Zirve Blog: Yenilenen Serbest Meslek Makbuzu Modülü Testi:
        - Tanımlamalar, netten/brütten hesaplama, stopaj ve KDV tevkifatı hesapları
        - Makbuz Hazırlama (seçili firma ve çoklu firma)
        - e-SMM Belge Gönderimi ('E-SERBEST MESLEK MAKBUZU İMZALANDI')
        - e-SMM İptal İşlemi ('DOKÜMAN İPTAL EDİLDİ')
        - Tek Tıklamayla Muhasebe Fişi Oluşturma (Bilanço: 770.02, 191.20, 360.01, 320.01)
        - İşletme defteri firmasında SMM gider kaydı
        - ZirveSerbestMeslekMakbuzuWidget arayüz ve sekme doğrulaması
        """
        # 1. Matematiksel Motor Testi
        # 15.000 TL Brüt, %20 Stopaj, %20 KDV, Tevkifatsız
        calc1 = self.repo.calculate_smm_tutarlari(15000.0, ucret_turu="BRUT", kdv_orani=20.0, stopaj_orani=20.0)
        self.assertEqual(calc1["brut_ucret"], 15000.0)
        self.assertEqual(calc1["stopaj_tutari"], 3000.0)
        self.assertEqual(calc1["hesaplanan_kdv"], 3000.0)
        self.assertEqual(calc1["net_kdv"], 3000.0)
        self.assertEqual(calc1["net_alinan"], 15000.0) # 15000 - 3000 + 3000 = 15000
        self.assertEqual(calc1["toplam_tutar"], 18000.0)

        # 2/10 KDV Tevkifatlı Test:
        calc2 = self.repo.calculate_smm_tutarlari(
            20000.0, ucret_turu="BRUT", kdv_orani=20.0, stopaj_orani=20.0, tevkifat_pay=2, tevkifat_payda=10
        )
        self.assertEqual(calc2["brut_ucret"], 20000.0)
        self.assertEqual(calc2["stopaj_tutari"], 4000.0)
        self.assertEqual(calc2["hesaplanan_kdv"], 4000.0)
        self.assertEqual(calc2["kdv_tevkifat_tutari"], 800.0) # 4000 * 0.2 = 800
        self.assertEqual(calc2["net_kdv"], 3200.0) # 4000 - 800 = 3200
        self.assertEqual(calc2["net_alinan"], 19200.0) # 20000 - 4000 + 3200 = 19200

        # 2. DB Tanım ve Makbuz Oluşturma Testi
        self.repo.save_smm_tanim(self.f_bilanco, {
            "ucret_turu": "BRUT",
            "ucret": 25000.0,
            "kdv_orani": 20.0,
            "stopaj_orani": 20.0,
            "urun_hizmet_aciklama": "Aylık Müşavirlik Hizmet Bedeli",
            "brut_ucret_hesap_kodu": "770.02",
            "kdv_hesap_kodu": "191.20",
            "net_ucret_hesap_kodu": "320.01",
            "stopaj_hesap_kodu": "360.01",
        })
        tanim = self.repo.get_smm_tanim(self.f_bilanco)
        self.assertEqual(tanim["ucret"], 25000.0)

        # Makbuz Oluştur
        mid = self.repo.create_serbest_meslek_makbuzu(
            firma_id=self.f_bilanco,
            makbuz_tarihi="2026-02-15",
            makbuz_no="SMM-2026-00001",
            aciklama="Şubat 2026 Mali Müşavirlik Hizmeti",
            ucret=25000.0,
            ucret_turu="BRUT",
        )
        self.assertGreater(mid, 0)
        makbuzlar = self.repo.list_serbest_meslek_makbuzlari(firma_id=self.f_bilanco)
        self.assertEqual(len(makbuzlar), 1)
        m = makbuzlar[0]
        self.assertEqual(m["makbuz_no"], "SMM-2026-00001")
        self.assertEqual(m["brut_ucret"], 25000.0)
        self.assertEqual(m["stopaj_tutari"], 5000.0)
        self.assertEqual(m["net_alinan"], 25000.0)
        self.assertEqual(m["durum"], "HAZIRLANDI")

        # Gönderilmeden önce muhasebe fişi kesilemez kuralı testi
        with self.assertRaises(ValueError):
            self.repo.post_smm_muhasebe_fisi([mid])

        # Makbuz Düzeltme Testi
        self.repo.update_smm_makbuz(
            makbuz_id=mid,
            makbuz_no="SMM-2026-00001",
            makbuz_tarihi="2026-02-15",
            aciklama="Şubat 2026 Mali Müşavirlik Hizmeti (Düzeltildi)",
            brut_ucret=30000.0,
        )
        m_guncel = self.repo.conn.execute("SELECT * FROM serbest_meslek_makbuzlari WHERE id = ?", (mid,)).fetchone()
        self.assertEqual(m_guncel["brut_ucret"], 30000.0)
        self.assertEqual(m_guncel["stopaj_tutari"], 6000.0)

        # e-SMM Gönderim Testi
        c_gon = self.repo.gonder_esmm_makbuzlari([mid])
        self.assertEqual(c_gon, 1)
        m_gon = self.repo.conn.execute("SELECT * FROM serbest_meslek_makbuzlari WHERE id = ?", (mid,)).fetchone()
        self.assertEqual(m_gon["durum"], "IMZALANDI")

        # Gönderilen makbuzda düzeltme yapılamaz kuralı testi
        with self.assertRaises(ValueError):
            self.repo.update_smm_makbuz(mid, "SMM-2026-00001", "2026-02-15", "Hatalı Deneme", 35000.0)

        # Tek Tıklamayla Muhasebe Fişi Kesme Testi (Bilanço)
        fisler = self.repo.post_smm_muhasebe_fisi([mid])
        self.assertEqual(len(fisler), 1)
        fis_id = fisler[0]
        satirlar = self.repo.conn.execute(
            "SELECT * FROM muhasebe_fis_satirlari WHERE fis_id = ? ORDER BY id ASC", (fis_id,)
        ).fetchall()
        self.assertEqual(len(satirlar), 4)
        # 770.02 Borç: 30000, 191.20 Borç: 6000, 360.01 Alacak: 6000, 320.01 Alacak: 30000
        self.assertEqual(satirlar[0]["hesap_kodu"], "770.02")
        self.assertEqual(satirlar[0]["borc"], 30000.0)
        self.assertEqual(satirlar[1]["hesap_kodu"], "191.20")
        self.assertEqual(satirlar[1]["borc"], 6000.0)
        self.assertEqual(satirlar[2]["hesap_kodu"], "360.01")
        self.assertEqual(satirlar[2]["alacak"], 6000.0)
        self.assertEqual(satirlar[3]["hesap_kodu"], "320.01")
        self.assertEqual(satirlar[3]["alacak"], 30000.0)

        # İşletme defteri firması için SMM ve fiş kesme testi
        mid_isl = self.repo.create_serbest_meslek_makbuzu(
            firma_id=self.f_isletme,
            makbuz_tarihi="2026-02-18",
            makbuz_no="SMM-2026-ISL-01",
            aciklama="İşletme Defteri Müşavirlik Ücreti",
            ucret=10000.0,
            ucret_turu="BRUT",
        )
        self.repo.gonder_esmm_makbuzlari([mid_isl])
        isl_fisler = self.repo.post_smm_muhasebe_fisi([mid_isl])
        self.assertEqual(len(isl_fisler), 1)
        isl_kayit = self.repo.conn.execute(
            "SELECT * FROM isletme_kayitlari WHERE kaynak_modul = 'SMM' AND kaynak_id = ?", (mid_isl,)
        ).fetchone()
        self.assertIsNotNone(isl_kayit)
        self.assertEqual(isl_kayit["sayfa_turu"], "GIDER")
        self.assertEqual(isl_kayit["matrah_tutar"], 10000.0)
        self.assertEqual(isl_kayit["kdv_tutar"], 2000.0)

        # İptal Etme Testi
        self.repo.iptal_et_esmm_makbuz(mid_isl, "Mükellef talebi ile iptal")
        m_iptal = self.repo.conn.execute("SELECT * FROM serbest_meslek_makbuzlari WHERE id = ?", (mid_isl,)).fetchone()
        self.assertEqual(m_iptal["durum"], "IPTAL_EDILDI")
        self.assertEqual(m_iptal["iptal_aciklamasi"], "Mükellef talebi ile iptal")

        # 3. GUI Widget Doğrulaması
        win = MainWindow(self.repo, firma_id=self.f_bilanco)
        win.show()
        self.app.processEvents()

        w_smm = win.open_module("smm")
        self.assertIsInstance(w_smm, ZirveSerbestMeslekMakbuzuWidget)
        self.assertEqual(w_smm.main_tabs.count(), 3)
        self.assertEqual(w_smm.sub_tabs.count(), 4)

        # Tabloda listelenen makbuzu doğrula
        self.assertGreaterEqual(w_smm.tbl_firma_makbuzlar.rowCount(), 1)
        w_smm.main_tabs.setCurrentIndex(1)
        self.app.processEvents()
        self.assertGreaterEqual(w_smm.tbl_genel_liste.rowCount(), 1)

        # 4. Firma Bilgileri Modülü 'Defter / Firma Modül Bilgileri' Kontrolü
        from zirvepardus.ui.login_firma import FirmaBilgileriWidget
        fb = FirmaBilgileriWidget(self.repo, self.f_bilanco, close_cb=lambda: None, parent=win)
        self.assertTrue(hasattr(fb, "chk_gorunsun_smm"))
        self.assertTrue(fb.chk_gorunsun_smm.isChecked())
        fb.chk_gorunsun_smm.setChecked(True)
        fb.chk_gorunsun_kira.setChecked(True)
        fb.save()
        self.app.processEvents()

        f_up = self.repo.get_firma(self.f_bilanco)
        self.assertEqual(f_up["gorunsun_smm"], 1)
        self.assertEqual(f_up["gorunsun_kira"], 1)

        win.close()

    def test_modul_raporlari_ve_genel_raporlar_merkezi(self) -> None:
        """Her modülün Raporlar sekmesi ve Genel Raporlar Merkezi testi."""
        from zirvepardus.ui.raporlar import GenelRaporlarWidget, MODULE_REPORT_DEFS, ModulRaporlarWidget

        win = MainWindow(self.repo, self.f_bilanco, "ZIRVE")
        win.show()
        self.app.processEvents()

        # 1. Genel Raporlar Merkezi modülünü aç ve tüm modül kategorilerindeki tüm raporları çalıştır
        genel_rpr = win.open_module("genel_raporlar")
        self.assertIsInstance(genel_rpr, GenelRaporlarWidget)
        self.assertEqual(genel_rpr.lst_moduller.count(), len(MODULE_REPORT_DEFS))

        for m_idx in range(genel_rpr.lst_moduller.count()):
            genel_rpr.lst_moduller.setCurrentRow(m_idx)
            self.app.processEvents()
            for r_idx in range(genel_rpr.rapor_widget.lst_raporlar.count()):
                genel_rpr.rapor_widget.lst_raporlar.setCurrentRow(r_idx)
                genel_rpr.rapor_widget.run_selected_report()
                self.assertGreaterEqual(genel_rpr.rapor_widget.tbl_rapor.columnCount(), 2)

        # 2. Sekmeli modüllerde '📊 Raporlar' sekmesinin varlığını doğrula
        for mkey in ("cari", "stok", "fatura", "kasa", "banka", "cek_senet", "isletme_defteri", "genel_muhasebe", "personel_bordro", "firma_bilgileri"):
            w = win.open_module(mkey)
            self.assertTrue(hasattr(w, "raporlar_tab"), f"{mkey} modülünde raporlar_tab eksik")
            self.assertIsInstance(w.raporlar_tab, ModulRaporlarWidget)

        # 3. İşletme Defteri (7), Genel Muhasebe (7) ve Finansal Analiz + Ek Mali Tablolar (10) kontrolleri
        self.assertEqual(len(MODULE_REPORT_DEFS["isletme_defteri"]["reports"]), 7)
        self.assertEqual(len(MODULE_REPORT_DEFS["genel_muhasebe"]["reports"]), 7)
        self.assertEqual(len(MODULE_REPORT_DEFS["finansal_analiz"]["reports"]), 10)
        gm_w = win.open_module("genel_muhasebe")
        self.assertTrue(hasattr(gm_w, "finansal_analiz_tab"))
        isl_w = win.open_module("isletme_defteri")
        self.assertTrue(hasattr(isl_w, "tbl_yy_gider"))
        self.assertTrue(hasattr(isl_w, "tbl_yy_gelir"))
        isl_w.refresh_yanyana()

        win.close()

    def test_hizli_fis_ve_ustad_fis_islemleri(self) -> None:
        """Zirve Finansman Hızlı Fiş ve Üstad Fiş şablonları, KDV/Stopaj hesaplama, gruplu kayıt ve UI testi."""
        from unittest.mock import patch
        from zirvepardus.ui.hizli_ustad_fis import HizliFisWidget, UstadFisWidget

        # 1. Backend şablon yönetimi
        hizli_sablonlar = self.repo.list_fis_sablonlari(self.f_bilanco, "HIZLI")
        ustad_sablonlar = self.repo.list_fis_sablonlari(self.f_bilanco, "USTAD")
        self.assertGreaterEqual(len(hizli_sablonlar), 8)
        self.assertGreaterEqual(len(ustad_sablonlar), 2)

        sid = self.repo.save_fis_sablonu(
            self.f_bilanco,
            "HIZLI",
            "Özel Yakıt Gideri",
            "Özel",
            "MAHSUP",
            "Araç yakıt fişi",
            {"islem_yonu": "ALIS_GIDER", "ana_hesap": "770.05", "karsi_hesap": "100.01", "kdv_orani": 20.0, "kdv_dahil": True, "stopaj_orani": 0.0, "belge_turu": "FT"},
        )
        self.assertGreater(sid, 0)
        self.repo.delete_fis_sablonu(sid)

        # 2. KDV Dahil + Stopajlı Hızlı Fiş satır üretimi ve denge kontrolü
        sonuc = self.repo.build_hizli_ustad_satirlari(
            self.f_bilanco,
            {
                "islem_yonu": "ALIS_GIDER",
                "ana_hesap": "770.02",
                "karsi_hesap": "320.01",
                "tutar": 12000.0,
                "kdv_orani": 20.0,
                "kdv_dahil": True,
                "stopaj_orani": 20.0,
                "evrak_tarihi": "2026-03-15",
                "evrak_no": "SMM-101",
                "belge_turu": "SM",
                "aciklama": "Müşavirlik SMM",
            },
        )
        self.assertAlmostEqual(sonuc["matrah"], 10000.0, places=2)
        self.assertAlmostEqual(sonuc["kdv_tutari"], 2000.0, places=2)
        self.assertAlmostEqual(sonuc["stopaj_tutari"], 2000.0, places=2)
        self.assertEqual(
            round(sum(s["borc"] for s in sonuc["satirlar"]), 2),
            round(sum(s["alacak"] for s in sonuc["satirlar"]), 2),
        )

        # 3. Hızlı Fiş & Üstad Fiş gruplama modları
        h_ids = self.repo.post_hizli_fisler(
            self.f_bilanco,
            [
                {"islem_yonu": "ALIS_GIDER", "ana_hesap": "153.01", "karsi_hesap": "320.01", "tutar": 5000.0, "kdv_orani": 20.0, "kdv_dahil": False, "evrak_tarihi": "2026-03-16", "aciklama": "Mal Alış 1"},
                {"islem_yonu": "SATIS_GELIR", "ana_hesap": "600.01", "karsi_hesap": "120.01", "tutar": 8000.0, "kdv_orani": 20.0, "kdv_dahil": False, "evrak_tarihi": "2026-03-16", "aciklama": "Mal Satış 1"},
            ],
            birlestir=True,
            ortak_tarih="2026-03-16",
        )
        self.assertEqual(len(h_ids), 1)
        fis_birlesik = self.repo.get_muhasebe_fisi(h_ids[0])
        self.assertIsNotNone(fis_birlesik)
        self.assertEqual(len(fis_birlesik["satirlar"]), 6)

        u_ids = self.repo.post_ustad_fisler(
            self.f_bilanco,
            [
                {"islem_yonu": "ALIS_GIDER", "ana_hesap": "770.01", "karsi_hesap": "100.01", "tutar": 1200.0, "kdv_orani": 20.0, "kdv_dahil": True, "evrak_tarihi": "2026-03-17", "aciklama": "Kırtasiye"},
                {"islem_yonu": "ALIS_GIDER", "ana_hesap": "770.01", "karsi_hesap": "100.01", "tutar": 2400.0, "kdv_orani": 20.0, "kdv_dahil": True, "evrak_tarihi": "2026-03-18", "aciklama": "Kargo"},
            ],
            gruplama="TARIH_BAZLI",
        )
        self.assertEqual(len(u_ids), 2)

        # 4. GUI Testi: GenelMuhasebeWidget içinde Hızlı Fiş ve Üstad Fiş sekmeleri
        win = MainWindow(self.repo, self.f_bilanco, "ZIRVE")
        gm = win.open_module("genel_muhasebe")
        self.assertIsInstance(gm.hizli_fis_tab, HizliFisWidget)
        self.assertIsInstance(gm.ustad_fis_tab, UstadFisWidget)

        gm.hizli_fis_tab.spn_tutar.setValue(1200.0)
        gm.hizli_fis_tab.txt_aciklama.setText("UI Hızlı Fiş Testi")
        gm.hizli_fis_tab.add_to_queue()
        self.assertEqual(gm.hizli_fis_tab.tbl_kuyruk.rowCount(), 1)
        gm.hizli_fis_tab.send_current_to_grid()
        self.assertEqual(gm.tabs.currentIndex(), 0)
        self.assertGreater(gm.recalc_fis_totals()[0], 0.0)

        with patch("PyQt5.QtWidgets.QMessageBox.information"):
            gm.hizli_fis_tab.post_queue()
            self.assertEqual(gm.hizli_fis_tab.tbl_kuyruk.rowCount(), 0)

            gm.ustad_fis_tab.load_selected_template()
            gm.ustad_fis_tab.ustad_grid.item(0, 6).setText("3600.00")
            gm.ustad_fis_tab.post_all()

        win.close()

    def test_mali_tablo_dipnotlar_ve_yorumlar(self) -> None:
        """Mali tablo dipnotları ve yorumlarının otomatik üretimi, ekleme/düzenleme/silme ve rapor çıktısı testi."""
        from zirvepardus.ui.raporlar import DipnotlarPanel

        # 1. Otomatik dipnot ve yorum üretimi
        for kod in ("gm_bilanco_gelir", "satislarin_maliyeti", "nakit_akim", "kar_dagitim", "finansal_oranlar"):
            items = self.repo.get_tablo_dipnotlar(self.f_bilanco, kod, "2026-01-01", "2026-12-31")
            self.assertGreaterEqual(len(items), 2, f"{kod} için otomatik dipnot/yorum eksik")
            self.assertTrue(any(d["tur"] == "YORUM" for d in items), f"{kod} için otomatik YORUM eksik")

        # 2. Kullanıcı ekleme, düzenleme, silme ve otomatik sıfırlama
        new_id = self.repo.save_tablo_dipnot(
            self.f_bilanco,
            "nakit_akim",
            "Özel Banka Kredisi Dipnotu",
            "Uzun vadeli yatırım kredisi 2027 yılında başlayacaktır.",
            tur="DIPNOT",
            dipnot_no=9,
        )
        self.assertGreater(new_id, 0)
        self.repo.save_tablo_dipnot(
            self.f_bilanco,
            "nakit_akim",
            "Güncel Banka Kredisi Dipnotu",
            "Ödemeler 2027 Q1 itibarıyla başlayacaktır.",
            tur="YORUM",
            dipnot_no=9,
            dipnot_id=new_id,
        )
        liste = self.repo.get_tablo_dipnotlar(self.f_bilanco, "nakit_akim")
        guncel = [d for d in liste if d["id"] == new_id]
        self.assertEqual(len(guncel), 1)
        self.assertEqual(guncel[0]["baslik"], "Güncel Banka Kredisi Dipnotu")
        self.assertEqual(guncel[0]["tur"], "YORUM")

        self.repo.delete_tablo_dipnot(new_id)
        liste_sonra = self.repo.get_tablo_dipnotlar(self.f_bilanco, "nakit_akim")
        self.assertFalse(any(d["id"] == new_id for d in liste_sonra))

        reset_items = self.repo.reset_tablo_dipnotlar(self.f_bilanco, "nakit_akim", "2026-01-01", "2026-12-31")
        self.assertGreaterEqual(len(reset_items), 2)

        # 3. GUI entegrasyonu: ModulRaporlarWidget ve GenelMuhasebeWidget
        win = MainWindow(self.repo, self.f_bilanco, "ZIRVE")
        gm = win.open_module("genel_muhasebe")
        self.assertIsInstance(gm.mali_dipnot_panel, DipnotlarPanel)
        self.assertGreaterEqual(gm.mali_dipnot_panel.tbl.rowCount(), 2)
        html = gm._generate_mali_html()
        self.assertIn("Dipnotlar ve Finansal Yorumlar", html)

        self.assertIsInstance(gm.finansal_analiz_tab.dipnot_panel, DipnotlarPanel)
        self.assertGreaterEqual(gm.finansal_analiz_tab.dipnot_panel.tbl.rowCount(), 2)
        self.assertIn("Dipnotlar ve Finansal Yorumlar", gm.finansal_analiz_tab.dipnot_panel.to_html())

        win.close()

    def test_gm_kdv_kisayol_ve_isletme_asagi_tus_satir(self) -> None:
        """Genel Muhasebe alış/satış KDV ayrıştırma+kapatma kısayolları ve İşletme Defteri aşağı tuşu satır kopyalama testi."""
        win = MainWindow(self.repo, self.f_bilanco, "ZIRVE")

        # 1. Genel Muhasebe: Alış KDV Ayrıştır + Kapat (KDV Dahil %20)
        gm = win.open_module("genel_muhasebe")
        gm.new_voucher()
        gm.cmb_kapatma_hesabi.setCurrentText("320.01")
        gm.fis_grid.setCurrentCell(0, 0)
        gm.fis_grid.item(0, 0).setText("153.01")
        gm.fis_grid.item(0, 6).setText("1200.00")
        gm.ayir_kdv_ve_kapat("ALIS", ic_yuzde=True, kdv_orani=20)
        b1, a1 = gm.recalc_fis_totals()
        self.assertAlmostEqual(b1, 1200.00, places=2)
        self.assertAlmostEqual(a1, 1200.00, places=2)
        self.assertEqual(gm.fis_grid.item(1, 0).text().strip(), "191.20")
        self.assertEqual(gm.fis_grid.item(2, 0).text().strip(), "320.01")

        # 2. Genel Muhasebe: Satış KDV Ayrıştır + Otomatik 120.01'e Kapat (KDV Hariç %10)
        gm.new_voucher()
        gm.fis_grid.setCurrentCell(0, 0)
        gm.fis_grid.item(0, 0).setText("600.01")
        gm.fis_grid.item(0, 7).setText("2000.00")
        gm.ayir_kdv_ve_kapat("SATIS", ic_yuzde=False, kdv_orani=10)
        b2, a2 = gm.recalc_fis_totals()
        self.assertAlmostEqual(b2, 2200.00, places=2)
        self.assertAlmostEqual(a2, 2200.00, places=2)
        self.assertEqual(gm.fis_grid.item(1, 0).text().strip(), "391.10")
        self.assertEqual(gm.fis_grid.item(2, 0).text().strip(), "120.01")

        # 3. İşletme Defteri: Satır işlenip Aşağı (Key_Down) tuşuna basılınca tutar hariç alt satıra kopyalama
        isl = win.open_module("isletme_defteri")
        grid = isl.gider_page
        last_r = grid.table.rowCount() - 1
        grid.table.item(last_r, grid.COL_KOD).setText("GG")
        grid.table.item(last_r, grid.COL_EVRAK_NO).setText("FTR-900")
        grid.table.item(last_r, grid.COL_ACIKLAMA).setText("Elektrik Faturası")
        grid.table.item(last_r, grid.COL_KDV_ORAN).setText("20")
        grid.table.item(last_r, grid.COL_TUTAR).setText("1000.00")
        grid.table.setCurrentCell(last_r, grid.COL_TUTAR)

        ev = QtGui.QKeyEvent(QtCore.QEvent.KeyPress, QtCore.Qt.Key_Down, QtCore.Qt.NoModifier)
        QtWidgets.QApplication.sendEvent(grid.table, ev)

        self.assertEqual(grid.table.rowCount(), last_r + 2)
        new_r = last_r + 1
        self.assertEqual(grid.table.currentRow(), new_r)
        self.assertEqual(grid.table.item(new_r, grid.COL_KOD).text(), "GG")
        self.assertEqual(grid.table.item(new_r, grid.COL_EVRAK_NO).text(), "FTR-900")
        self.assertEqual(grid.table.item(new_r, grid.COL_ACIKLAMA).text(), "Elektrik Faturası")
        self.assertEqual(grid.table.item(new_r, grid.COL_KDV_ORAN).text(), "20")
        self.assertEqual(grid.table.item(new_r, grid.COL_TUTAR).text(), "")
        self.assertEqual(grid.table.item(new_r, grid.COL_KDV).text(), "")
        self.assertEqual(grid.table.item(new_r, grid.COL_TOPLAM).text(), "")

        win.close()

    def test_erp_arayuz_profilleri_klasik_logo_mikro(self) -> None:
        from zirvepardus.erp_profiles import (
            ERP_PROFILES,
            MODULE_PROFILE_META,
            find_module_by_mikro_code,
            get_shortcut_comparison,
        )
        from zirvepardus.ui.login_firma import FirmaSecimDialog
        from zirvepardus.ui.main_window import MainWindow

        self.assertEqual(set(ERP_PROFILES.keys()), {"KLASIK", "LOGO_TIGER", "MIKRO"})
        self.assertGreaterEqual(len(MODULE_PROFILE_META), 21)
        self.assertEqual(find_module_by_mikro_code("081000"), "genel_muhasebe")
        self.assertEqual(find_module_by_mikro_code("011100"), "stok")
        self.assertGreaterEqual(len(get_shortcut_comparison()), 5)

        dlg = FirmaSecimDialog(self.repo)
        self.assertEqual(dlg.cmb_profil.count(), 3)
        idx_logo = dlg.cmb_profil.findData("LOGO_TIGER")
        dlg.cmb_profil.setCurrentIndex(idx_logo)
        self.assertEqual(dlg.secilen_profil, "LOGO_TIGER")
        dlg.close()

        win = MainWindow(self.repo, self.f_bilanco, "ZIRVE")
        self.assertEqual(win.arayuz_profili, "KLASIK")
        self.assertEqual(win.dashboard_stack.currentIndex(), 0)
        self.assertFalse(win.logo_nav_panel.isVisible())
        self.assertFalse(win.mikro_code_bar.isVisible())

        win.set_arayuz_profili("LOGO_TIGER")
        self.assertEqual(win.arayuz_profili, "LOGO_TIGER")
        self.assertEqual(win.dashboard_stack.currentIndex(), 1)
        self.assertFalse(win.logo_nav_panel.isHidden())
        self.assertTrue(win.mikro_code_bar.isHidden())
        self.assertGreater(win.logo_tree.topLevelItemCount(), 0)

        win.set_arayuz_profili("MIKRO")
        self.assertEqual(win.arayuz_profili, "MIKRO")
        self.assertEqual(win.dashboard_stack.currentIndex(), 2)
        self.assertTrue(win.logo_nav_panel.isHidden())
        self.assertFalse(win.mikro_code_bar.isHidden())
        win.txt_mikro_kod.setText("081000")
        win._on_mikro_code_entered()
        self.assertIn("genel_muhasebe", win._open_tabs)
        idx_gm = win.workspace_tabs.indexOf(win._open_tabs["genel_muhasebe"])
        self.assertIn("081000", win.workspace_tabs.tabText(idx_gm))

        win.set_arayuz_profili("KLASIK")
        self.assertEqual(win.arayuz_profili, "KLASIK")
        self.assertEqual(win.dashboard_stack.currentIndex(), 0)
        self.assertTrue(win.logo_nav_panel.isHidden())
        self.assertTrue(win.mikro_code_bar.isHidden())
        win.close()

    def test_erp_modul_seritleri_logo_f9_ve_mikro_evrak_seri(self) -> None:
        from zirvepardus.ui.main_window import MainWindow

        win = MainWindow(self.repo, self.f_bilanco, "ZIRVE")
        keys = [
            "cari",
            "stok",
            "fatura",
            "irsaliye",
            "kasa",
            "banka",
            "cek_senet",
            "gelir_gider",
            "isletme_defteri",
            "genel_muhasebe",
            "demirbas",
            "personel_bordro",
            "beyannameler",
        ]
        widgets = {k: win.open_module(k) for k in keys}

        for w in widgets.values():
            self.assertTrue(hasattr(w, "erp_strip"))
            self.assertTrue(w.erp_strip.isHidden())

        win.set_arayuz_profili("LOGO_TIGER")
        for w in widgets.values():
            self.assertFalse(w.erp_strip.isHidden())
            self.assertFalse(w.erp_strip.btn_f9.isHidden())
            self.assertGreaterEqual(len(w.erp_strip.f9_menu.actions()), 3)
            self.assertTrue(w.erp_strip.evrak_box.isHidden())

        win.set_arayuz_profili("MIKRO")
        self.assertIn("041110", widgets["cari"].erp_strip.lbl_badge.text())
        self.assertIn("011100", widgets["stok"].erp_strip.lbl_badge.text())
        self.assertIn("061100", widgets["fatura"].erp_strip.lbl_badge.text())
        self.assertIn("081000", widgets["genel_muhasebe"].erp_strip.lbl_badge.text())
        self.assertIn("085100", widgets["isletme_defteri"].erp_strip.lbl_badge.text())
        self.assertIn("111100", widgets["personel_bordro"].erp_strip.lbl_badge.text())
        self.assertIn("091100", widgets["beyannameler"].erp_strip.lbl_badge.text())
        self.assertTrue(widgets["cari"].erp_strip.evrak_box.isHidden())
        self.assertTrue(widgets["stok"].erp_strip.evrak_box.isHidden())
        for evrak_key in ("fatura", "irsaliye", "kasa", "banka", "cek_senet", "gelir_gider", "genel_muhasebe"):
            self.assertFalse(widgets[evrak_key].erp_strip.evrak_box.isHidden())

        win.set_arayuz_profili("KLASIK")
        for w in widgets.values():
            self.assertTrue(w.erp_strip.isHidden())
        win.close()

    def test_satis_faturasi_taksitlendirme_ve_tahsilat(self) -> None:
        from datetime import date, timedelta
        from zirvepardus.ui.main_window import MainWindow

        cariler = self.repo.list_cariler(self.f_bilanco)
        stoklar = self.repo.list_stoklar(self.f_bilanco)
        self.assertTrue(cariler and stoklar)
        cari_id = int(cariler[0]["id"])
        stok = stoklar[0]

        fatura_id = self.repo.save_fatura(
            firma_id=self.f_bilanco,
            fatura_no="TKS-2026-001",
            fatura_turu="SATIS",
            tarih=date.today().isoformat(),
            cari_id=cari_id,
            kalemler=[
                {
                    "stok_id": int(stok["id"]),
                    "stok_kodu": stok["kod"],
                    "aciklama": stok["ad"],
                    "miktar": 1.0,
                    "birim": stok["birim"],
                    "birim_fiyat": 10000.0,
                    "iskonto_oran": 0.0,
                    "kdv_oran": 20.0,
                }
            ],
            odeme_tipi="TAKSITLI",
            entegre_et=True,
        )
        # KDV dahil 12.000,00 TL -> 2.000 TL peşinat + 4 eşit taksit (2.500 TL x 4)
        ilk_vade = (date.today() + timedelta(days=30)).isoformat()
        olusan = self.repo.create_fatura_taksit_plani(
            firma_id=self.f_bilanco,
            fatura_id=fatura_id,
            cari_id=cari_id,
            toplam_tutar=12000.0,
            taksit_sayisi=4,
            ilk_vade_tarihi=ilk_vade,
            pesinat=2000.0,
            periyot_gun=30,
        )
        self.assertEqual(len(olusan), 5)

        taksitler = self.repo.list_fatura_taksitler(self.f_bilanco, fatura_id=fatura_id)
        self.assertEqual(len(taksitler), 5)
        self.assertEqual(taksitler[0]["efektif_durum"], "ODENDI")
        self.assertAlmostEqual(float(taksitler[1]["tutar"]), 2500.0, places=2)

        # 1. Taksit için önce 1.000 TL kısmi tahsilat, sonra 1.500 TL tam tahsilat
        t1_id = int(taksitler[1]["id"])
        res1 = self.repo.tahsil_et_taksit(self.f_bilanco, t1_id, 1000.0, date.today().isoformat(), "KASA")
        self.assertEqual(res1["durum"], "KISMI")
        res2 = self.repo.tahsil_et_taksit(self.f_bilanco, t1_id, 1500.0, date.today().isoformat(), "KASA")
        self.assertEqual(res2["durum"], "ODENDI")

        ozet = self.repo.get_taksit_ozet(self.f_bilanco)
        self.assertAlmostEqual(ozet["toplam"], 12000.0, places=2)
        self.assertAlmostEqual(ozet["odenen"], 4500.0, places=2)
        self.assertAlmostEqual(ozet["kalan"], 7500.0, places=2)

        win = MainWindow(self.repo, self.f_bilanco, "ZIRVE")
        fatura_w = win.open_module("fatura")
        self.assertIsNotNone(fatura_w.cmb_odeme.findData("TAKSITLI"))
        self.assertGreaterEqual(fatura_w.cmb_odeme.findData("TAKSITLI"), 0)
        fatura_w.refresh_taksit_takip()
        self.assertGreaterEqual(fatura_w.tbl_taksitler.rowCount(), 5)
        win.close()

    def test_item_picker_and_stok_secim_add_new(self) -> None:
        """Fatura stok seçim ve genel Item Picker diyaloglarında yeni kart ekleme (F3) ve seçim testi."""
        from zirvepardus.ui.fatura_irsaliye import StokSecimDialog
        from zirvepardus.ui.widgets import ItemPickerDialog, attach_combo_picker

        win = MainWindow(self.repo, self.f_bilanco, "ZIRVE")
        fatura_w = win.open_module("fatura")

        # 1. StokSecimDialog yeni stok kartı ekleme butonu ve metodu
        stk_dlg = StokSecimDialog(self.repo, self.f_bilanco, parent=fatura_w)
        self.assertTrue(hasattr(stk_dlg, "btn_yeni_stok"))
        self.assertTrue(hasattr(stk_dlg, "_open_new_stok_dialog"))
        self.assertIn("Yeni Stok Kartı Ekle", stk_dlg.btn_yeni_stok.text())

        # 2. ItemPickerDialog on_add_new desteği
        added_record = {"id": 9999, "kod": "TEST_KOD", "ad": "Test Öğe"}
        dlg = ItemPickerDialog(
            "Test Seçim",
            ["Kod", "Ad"],
            [(1, ["K1", "A1"])],
            parent=win,
            on_add_new=lambda: added_record,
            add_new_label="➕ Yeni Ekle [F3]",
        )
        self.assertIsNotNone(dlg.btn_add_new)
        self.assertFalse(dlg.btn_add_new.isHidden())
        dlg._trigger_add_new()
        self.assertEqual(dlg.selected_data, added_record)

        # 3. attach_combo_picker akıllı seçim ve yenileme
        test_combo = QtWidgets.QComboBox()
        test_combo.addItem("Mevcut 1", 1)
        w = attach_combo_picker(
            test_combo,
            "Test Picker",
            headers=["Ad"],
            rows_fn=lambda: [(1, ["Mevcut 1"]), (2, ["Yeni 2"])],
            parent=win,
            on_add_new=lambda: 2,
        )
        self.assertIsNotNone(w)

        # 4. Fatura modülündeki combo'larda on_add_new bağlantıları
        # Cari, Satıcı ve Depo picker'larının düzgün oluşturulduğunu doğrula
        self.assertGreater(fatura_w.cmb_cari.count(), 0)
        self.assertGreater(fatura_w.cmb_satici.count(), 0)
        self.assertGreater(fatura_w.cmb_depo.count(), 0)
        win.close()

    def test_gider_pusulasi_ve_mustahsil_makbuzu_entegrasyonu(self) -> None:
        """Gider Pusulası (VUK 234) ve Müstahsil Makbuzu (VUK 235) hesaplama, kayıt ve UI testleri."""
        from zirvepardus.ui.gider_mustahsil import GiderPusulasiModuleWidget, MustahsilMakbuzuModuleWidget

        # 1. Gider Pusulası Hesaplama ve Bilanço Entegrasyonu
        calc_gp = self.repo.calculate_gider_pusulasi(
            brut_tutar=10000.0,
            stopaj_orani=10.0,
            kdv_orani=20.0,
            kdv_tevkifat_orani=50.0,
        )
        self.assertEqual(calc_gp["brut_tutar"], 10000.0)
        self.assertEqual(calc_gp["stopaj_tutari"], 1000.0)
        self.assertEqual(calc_gp["kdv_tutari"], 2000.0)
        self.assertEqual(calc_gp["kdv_tevkifat_tutari"], 1000.0)
        # Muhataba ödenecek Net = Brüt - Stopaj = 10000 - 1000 = 9000.0 (KDV 2 Nolu KDV ile beyan edilir)
        self.assertEqual(calc_gp["net_tutar"], 9000.0)

        gp_id = self.repo.save_gider_pusulasi(
            firma_id=self.f_bilanco,
            pusula_no="GP-TEST-001",
            tarih="2026-03-01",
            muhatap_ad_soyad="Ahmet Usta (Esnaf Muaf)",
            tc_kimlik_no="12345678901",
            islem_turu="HIZMET",
            aciklama="Ofis boya badana işi",
            brut_tutar=5000.0,
            stopaj_orani=10.0,
            odeme_sekli="NAKIT",
            entegre_et=True,
        )
        self.assertGreater(gp_id, 0)
        gp_list = self.repo.list_gider_pusulalari(self.f_bilanco)
        self.assertTrue(any(r["pusula_no"] == "GP-TEST-001" for r in gp_list))

        # 2. Müstahsil Makbuzu Hesaplama, Stok Girişi ve Entegrasyon
        calc_mm = self.repo.calculate_mustahsil_makbuzu(
            miktar=500.0,
            birim_fiyat=20.0,
            gv_stopaj_orani=2.0,
            bagkur_kesinti_orani=2.0,
            borsa_tescil_orani=0.1,
        )
        self.assertEqual(calc_mm["brut_tutar"], 10000.0)
        self.assertEqual(calc_mm["gv_stopaj_tutari"], 200.0)
        self.assertEqual(calc_mm["bagkur_tutari"], 200.0)
        self.assertEqual(calc_mm["borsa_tutari"], 10.0)
        # Net = 10000 - 410 = 9590.0
        self.assertEqual(calc_mm["net_odenen"], 9590.0)

        # Önce test için zirai stok kartı ekleyelim
        stk_id = self.repo.upsert_stok(
            firma_id=self.f_bilanco,
            kod="BUGDAY-01",
            ad="Ekmeklik Buğday",
            birim="Kg",
            kdv_orani=1.0,
            alis_fiyati=20.0,
            satis_fiyati=25.0,
        )

        mm_id = self.repo.save_mustahsil_makbuzu(
            firma_id=self.f_bilanco,
            makbuz_no="MM-TEST-001",
            tarih="2026-03-02",
            ciftci_ad_soyad="Mehmet Çiftçi",
            tc_kimlik_no="98765432109",
            urun_kodu="BUGDAY-01",
            urun_adi="Ekmeklik Buğday",
            miktar=1000.0,
            birim="Kg",
            birim_fiyat=15.0,
            gv_stopaj_orani=2.0,
            bagkur_kesinti_orani=2.0,
            borsa_tescil_orani=0.1,
            borsa_tescilli=True,
            odeme_sekli="NAKIT",
            entegre_et=True,
        )
        self.assertGreater(mm_id, 0)
        mm_list = self.repo.list_mustahsil_makbuzlari(self.f_bilanco)
        self.assertTrue(any(r["makbuz_no"] == "MM-TEST-001" for r in mm_list))

        # Stok miktarının arttığını doğrula
        stk_row = self.repo.get_stok(stk_id)
        self.assertGreaterEqual(float(stk_row["mevcut_miktar"]), 1000.0)

        # 3. MainWindow üzerinden modüllerin açılması
        win = MainWindow(self.repo, self.f_bilanco, "ZIRVE")
        gp_widget = win.open_module("gider_pusulasi")
        self.assertIsInstance(gp_widget, GiderPusulasiModuleWidget)
        self.assertGreater(gp_widget.table.rowCount(), 0)

        mm_widget = win.open_module("mustahsil")
        self.assertIsInstance(mm_widget, MustahsilMakbuzuModuleWidget)
        self.assertGreater(mm_widget.table.rowCount(), 0)

        # 4. Silme işlemleri
        self.repo.delete_gider_pusulasi(gp_id)
        self.assertFalse(any(r["id"] == gp_id for r in self.repo.list_gider_pusulalari(self.f_bilanco)))

        self.repo.delete_mustahsil_makbuzu(mm_id)
        self.assertFalse(any(r["id"] == mm_id for r in self.repo.list_mustahsil_makbuzlari(self.f_bilanco)))

        win.close()

    def test_toolbar_butonlari_hesap_makinesi_ve_notlar(self) -> None:
        """Araç çubuğundaki tüm butonların, hesap makinesinin ve notların çalıştığını test eder."""
        win = MainWindow(self.repo, self.f_bilanco, "ZIRVE")

        # 1. Ajanda & Notlar testi (CRUD)
        not_id = self.repo.save_ajanda_not(
            firma_id=self.f_bilanco,
            baslik="KDV Beyannamesi Hatırlatması",
            icerik="Ayın 26'sında muhasebe fişleri kapatılacak.",
            oncelik="ACIL",
            kategori="VERGI",
            hatirlatma_tarihi="2026-02-26",
            tamamlandi=0,
        )
        self.assertGreater(not_id, 0)
        notlar = self.repo.list_ajanda_notlar(self.f_bilanco)
        self.assertTrue(any(n["id"] == not_id for n in notlar))

        # Not güncelleme ve tamamlama
        self.repo.set_ajanda_not_tamamlandi(not_id, True)
        aktif_notlar = self.repo.list_ajanda_notlar(self.f_bilanco, sadece_aktif=True)
        self.assertFalse(any(n["id"] == not_id for n in aktif_notlar))

        # Notlar penceresini oluşturma ve kontrol
        from zirvepardus.ui.main_window import ZirveNotlarDialog, ZirveUyarilarDialog
        dlg_not = ZirveNotlarDialog(self.repo, self.f_bilanco)
        self.assertGreater(dlg_not.tbl_notlar.rowCount(), 0)

        # 2. Akıllı Uyarılar penceresi kontrolü
        dlg_uyari = ZirveUyarilarDialog(self.repo, self.f_bilanco)
        self.assertGreater(dlg_uyari.tbl_uyarilar.rowCount(), 0)

        # 3. Hesap makinesi metodunun hata vermeden çalıştığını test et (Mock veya doğrudan çağrı)
        win.open_hesap_makinesi()

        # 4. Şube ve lokasyon doğrudan sekme açılışı
        fb_widget = win.open_module_tab_direct("firma_bilgileri", 2)
        self.assertEqual(fb_widget.tabs.currentIndex(), 2)

        # 5. Not silme
        self.repo.delete_ajanda_not(not_id)
        self.assertFalse(any(n["id"] == not_id for n in self.repo.list_ajanda_notlar(self.f_bilanco)))

        win.close()

    def test_zirve_finansman_firma_secim_ekrani_layout_and_workflow(self) -> None:
        """Zirve Finansman orijinal açılış diyaloğu bileşenleri, kullanıcı seçimi, yıllar listesi ve F2 giriş testi."""
        from zirvepardus.ui.login_firma import FirmaSecimDialog

        dlg = FirmaSecimDialog(self.repo, aktif_firma_id=self.f_bilanco)
        dlg.show()
        self.app.processEvents()

        # 1. Sol panel bileşenleri ve tanı bilgileri
        self.assertEqual(dlg.windowTitle(), "Pardus Muhasebe - Firma ve Dönem Seçimi")
        self.assertGreaterEqual(dlg.table.rowCount(), 2)

        # 2. Kullanıcı adı, şifre ve app.py geriye dönük uyumluluk
        self.assertEqual(dlg.txt_kullanici.text(), "SERVER")
        dlg.cmb_kullanici.setCurrentText("ZIRVE_AKADEMI")
        self.assertEqual(dlg.txt_kullanici.text(), "ZIRVE_AKADEMI")

        # 3. Yıllar listesi ve çalışma ayı kontrolü
        self.assertGreaterEqual(dlg.list_yillar.count(), 2)
        self.assertIn("2026", [dlg.list_yillar.item(i).text() for i in range(dlg.list_yillar.count())])
        self.assertEqual(dlg.cmb_ay.count(), 13)  # Tüm Yıl + 12 ay

        # 4. Firma seçimi ve F2 ile giriş tetiklemesi
        dlg.table.selectRow(0)
        self.app.processEvents()
        self.assertIsNotNone(dlg.secilen_firma_id)
        self.assertEqual(dlg.secilen_profil, "KLASIK")

        # Context menu oluşturulabilmeli
        m = dlg.table.contextMenuPolicy()
        self.assertEqual(m, QtCore.Qt.CustomContextMenu)

        dlg.close()

    def test_kullanici_yetki_islemleri_and_ticari_ayarlar(self) -> None:
        """Zirve Ticari/Finansman: Kullanıcı yetki işlemleri, Ticari Ayarlar ve kısıtlama testleri."""
        from zirvepardus.ui.ticari_ayarlar import (
            ServerSifreDogrulamaDialog,
            KullaniciYetkileriDialog,
            TicariAyarlarWidget,
        )

        # 1. Kullanıcı tanımlama ve şifre doğrulaması
        self.repo.ensure_default_kullanicilar()
        kullanicilar = self.repo.list_kullanicilar()
        self.assertGreaterEqual(len(kullanicilar), 3)
        self.assertTrue(any(k["kullanici_kodu"] == "SERVER" for k in kullanicilar))

        # Yeni kullanıcı ekleme
        self.repo.upsert_kullanici(
            kullanici_kodu="TEST_USER",
            kullanici_adi="Test Kullanıcı",
            sifre="1234",
            rol="KULLANICI",
            varsayilan_sube="Merkez",
            varsayilan_depo="01_ANA",
            stok_tutari_gorunmesin=1,
            sadece_kendi_evraklari=1,
        )
        u = self.repo.get_kullanici("TEST_USER")
        self.assertIsNotNone(u)
        self.assertEqual(u["rol"], "KULLANICI")
        self.assertEqual(u["stok_tutari_gorunmesin"], 1)
        self.assertTrue(self.repo.verify_kullanici_sifre("TEST_USER", "1234"))
        self.assertFalse(self.repo.verify_kullanici_sifre("TEST_USER", "yanlis"))

        # 2. Firma yasaklama kontrolü
        self.repo.set_kullanici_yasakli_firmalar("TEST_USER", [self.f_isletme])
        self.assertTrue(self.repo.can_kullanici_access_firma("TEST_USER", self.f_bilanco))
        self.assertFalse(self.repo.can_kullanici_access_firma("TEST_USER", self.f_isletme))
        # SERVER her firmaya girebilmeli
        self.assertTrue(self.repo.can_kullanici_access_firma("SERVER", self.f_isletme))

        # 3. Modül yetkilendirme kontrolü
        self.repo.set_kullanici_modul_yetkisi("TEST_USER", "banka", "GENEL", "ENGELLE", firma_id=self.f_bilanco)
        self.assertFalse(self.repo.can_kullanici_access_module("TEST_USER", "banka", firma_id=self.f_bilanco))
        self.assertTrue(self.repo.can_kullanici_access_module("TEST_USER", "fatura", firma_id=self.f_bilanco))

        # 4. Cari, Kasa, Banka özel kart yetkileri
        self.repo.set_kullanici_cari_yetki("TEST_USER", self.f_bilanco, "PERSONEL", False)
        cari_yetkiler = self.repo.get_kullanici_cari_yetkileri("TEST_USER", self.f_bilanco)
        self.assertFalse(cari_yetkiler["PERSONEL"])
        self.assertTrue(cari_yetkiler["MUSTERI"])

        # 5. UI Bileşenleri kontrolü
        # TicariAyarlarWidget
        w_ayarlar = TicariAyarlarWidget(self.repo, self.f_bilanco, close_cb=lambda: None)
        self.assertIsNotNone(w_ayarlar)

        # KullaniciYetkileriDialog
        dlg_yetki = KullaniciYetkileriDialog(self.repo, self.f_bilanco)
        self.assertIn("Kullanıcı ve Yetki Tanımları", dlg_yetki.windowTitle())
        self.assertGreaterEqual(dlg_yetki.tbl_users.rowCount(), 3)
        self.assertEqual(dlg_yetki.tabs.count(), 5)
        dlg_yetki.close()

        # Temizlik
        self.repo.delete_kullanici("TEST_USER")
        self.assertIsNone(self.repo.get_kullanici("TEST_USER"))


if __name__ == "__main__":
    unittest.main()









