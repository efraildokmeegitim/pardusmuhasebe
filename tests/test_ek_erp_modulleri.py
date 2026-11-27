"""Döviz Kurları ve Form Ba-Bs Servisleri Birim Testleri."""

import os
import tempfile
import unittest

from zirvepardus.babs_service import BaBsService
from zirvepardus.db.repository import Repository
from zirvepardus.doviz_service import DovizKurlariService


class TestEkErpModulleri(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tmp_dir.name, "test_erp_features.db")
        self.repo = Repository(self.db_path)
        self.firma_id = self.repo.create_firma("TEST_AŞ", "Test Sanayi A.Ş.", 2026, "BILANCO")

    def tearDown(self) -> None:
        self.repo.close()
        self.tmp_dir.cleanup()

    def test_doviz_kurlari_servisi(self) -> None:
        """TCMB veya yedek kur tablosu başarıyla kaydedilip okunabilmelidir."""
        svc = DovizKurlariService(self.db_path)
        kurlar = svc.get_kurlar("2026-01-15")
        self.assertGreater(len(kurlar), 0)
        kodlar = [k["doviz_kodu"] for k in kurlar]
        self.assertIn("USD", kodlar)
        self.assertIn("EUR", kodlar)

    def test_babs_mutabakat_servisi(self) -> None:
        """5000 TL haddini aşan faturalar Ba bildirimine dahil edilmelidir."""
        # 1. Cari aç
        cari_id = self.repo.upsert_cari(
            self.firma_id,
            kod="320.01",
            unvan="Büyük Tedarikçi Ltd. Şti.",
            vergi_no="9876543210",
        )

        # 2. 5000 TL üzeri alış faturası kes
        self.repo.save_fatura(
            self.firma_id,
            fatura_no="GIB202600000001",
            fatura_turu="ALIS",
            tarih="2026-01-10",
            cari_id=cari_id,
            kalemler=[
                {
                    "stok_kodu": "HM01",
                    "stok_adi": "Hammadde",
                    "miktar": 10,
                    "birim_fiyat": 1000.0,
                    "kdv_orani": 20.0,
                }
            ],
        )

        babs = BaBsService(self.db_path, self.firma_id)
        res = babs.babs_hesapla(2026, 1, "BA", limit_tutar=5000.0)

        self.assertEqual(res["satir_sayisi"], 1)
        self.assertEqual(res["satirlar"][0]["unvan"], "Büyük Tedarikçi Ltd. Şti.")
        self.assertEqual(res["satirlar"][0]["vergi_tc_no"], "9876543210")
        self.assertGreaterEqual(res["satirlar"][0]["toplam_tutar"], 10000.0)

        # Mektup metni üretimi
        mektup = babs.mutabakat_mektubu_olustur(
            "Büyük Tedarikçi Ltd. Şti.", "9876543210", 2026, 1, 1, 10000.0, "BA"
        )
        self.assertIn("Büyük Tedarikçi Ltd. Şti.", mektup)
        self.assertIn("Form BA Mutabakatı", mektup)


if __name__ == "__main__":
    unittest.main()
