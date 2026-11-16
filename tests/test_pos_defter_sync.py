"""Pardus Hızlı Satış (TurkuazPOS) ve Defter Türü (İşletme vs Bilanço) Entegrasyon Testleri."""

import os
import tempfile
import unittest

from zirvepardus.db.repository import Repository
from zirvepardus.pos_sync import PosSyncService


class TestPosDefterEntegrasyonu(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tmp_dir.name, "test_zirve.db")
        self.repo = Repository(self.db_path)

        # 1. Bilanço Esasına Göre Firma (1. Sınıf Tacir)
        self.firma_bilanco_id = self.repo.create_firma(
            kisa_kod="BILANCO_AŞ",
            unvan="Bilanço Esası Market A.Ş.",
            donem_yili=2026,
            defter_turu="BILANCO",
        )

        # 2. İşletme Hesabı Esasına Göre Firma (2. Sınıf Tacir)
        self.firma_isletme_id = self.repo.create_firma(
            kisa_kod="ISLETME_KOL",
            unvan="İşletme Defteri Bakkal",
            donem_yili=2026,
            defter_turu="ISLETME",
        )

    def tearDown(self) -> None:
        self.repo.close()
        self.tmp_dir.cleanup()

    def test_bilanco_esasi_muhasebe_fisi_kaydi(self) -> None:
        """1. Sınıf tacirde POS fişi Genel Muhasebe fişlerine çift taraflı (100/108 Borç - 600/391 Alacak) işlenmelidir."""
        sync = PosSyncService(self.db_path, firma_id=self.firma_bilanco_id)

        pos_fis = {
            "pos_fis_id": "POS-B101",
            "fis_no": "FIS-20260101-0001",
            "tarih": "2026-01-15",
            "odeme_turu": "PARCALI",
            "toplam_tutar": 1200.0,
            "nakit_tutar": 500.0,
            "kart_tutar": 700.0,
            "veresiye_tutar": 0.0,
            "musteri_adi": "Ahmet Yılmaz",
            "kalemler": [
                {"barkod": "8690001", "urun_adi": "Gıda Ürünü (%1 KDV)", "miktar": 1, "birim_fiyat": 202.0, "kdv_orani": 1},
                {"barkod": "8690002", "urun_adi": "Temizlik Ürünü (%20 KDV)", "miktar": 1, "birim_fiyat": 998.0, "kdv_orani": 20},
            ],
        }

        sonuc = sync.pos_fisi_kaydet(pos_fis)
        self.assertEqual(sonuc["durum"], "OK")
        self.assertEqual(sonuc["defter_turu"], "BILANCO")
        self.assertIsNotNone(sonuc["muhasebe_fis_id"])
        self.assertIsNone(sonuc["isletme_kayit_id"])

        # Genel Muhasebe Fişini ve Satırlarını Kontrol Et
        fis_id = sonuc["muhasebe_fis_id"]
        fis = self.repo.get_muhasebe_fisi(fis_id)
        self.assertIsNotNone(fis)
        self.assertEqual(fis["fis_turu"], "MAHSUP")
        self.assertEqual(fis["toplam_borc"], 1200.0)
        self.assertEqual(fis["toplam_alacak"], 1200.0)

        satirlar = fis["satirlar"]
        # Borç: 100.01 (500 TL), 108.01 (700 TL)
        borc_100 = sum(s["borc"] for s in satirlar if s["hesap_kodu"] == "100.01")
        borc_108 = sum(s["borc"] for s in satirlar if s["hesap_kodu"] == "108.01")
        self.assertAlmostEqual(borc_100, 500.0, places=2)
        self.assertAlmostEqual(borc_108, 700.0, places=2)

        # Alacak: 600 ve 391 hesapları
        alacak_toplam = sum(s["alacak"] for s in satirlar)
        self.assertAlmostEqual(alacak_toplam, 1200.0, places=2)

    def test_isletme_hesabi_esasi_gelir_kaydi(self) -> None:
        """2. Sınıf tacirde POS fişi İşletme Defteri GELİR sayfasına (DBS formatında) işlenmelidir."""
        sync = PosSyncService(self.db_path, firma_id=self.firma_isletme_id)

        pos_fis = {
            "pos_fis_id": "POS-I201",
            "fis_no": "FIS-20260101-0002",
            "tarih": "2026-01-16",
            "odeme_turu": "NAKIT",
            "toplam_tutar": 600.0,
            "nakit_tutar": 600.0,
            "kart_tutar": 0.0,
            "veresiye_tutar": 0.0,
            "musteri_adi": "Perakende Müşteri",
            "kalemler": [
                {"barkod": "8690003", "urun_adi": "Ekmek / Un (%1 KDV)", "miktar": 10, "birim_fiyat": 60.0, "kdv_orani": 1},
            ],
        }

        sonuc = sync.pos_fisi_kaydet(pos_fis)
        self.assertEqual(sonuc["durum"], "OK")
        self.assertEqual(sonuc["defter_turu"], "ISLETME")
        self.assertIsNotNone(sonuc["isletme_kayit_id"])
        self.assertIsNone(sonuc["muhasebe_fis_id"])

        # İşletme Defteri Kayıtlarını Kontrol Et
        gelirler = self.repo.list_isletme_kayitlari(self.firma_isletme_id, sayfa_turu="GELIR")
        self.assertEqual(len(gelirler), 1)
        kayit = gelirler[0]
        self.assertEqual(kayit["sayfa_turu"], "GELIR")
        self.assertEqual(kayit["belge_turu"], "ÖKC")
        self.assertEqual(kayit["belge_no"], "FIS-20260101-0002")
        self.assertAlmostEqual(kayit["toplam_tutar"], 600.0, places=2)
        self.assertAlmostEqual(kayit["kdv_orani"], 1.0, places=2)
        self.assertEqual(kayit["kaynak_modul"], "POS")


if __name__ == "__main__":
    unittest.main()
