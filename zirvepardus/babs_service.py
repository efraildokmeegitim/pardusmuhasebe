"""VUK 396 Sıra No'lu Genel Tebliği Kapsamında Form Ba ve Form Bs Mutabakat Motoru.

Zirve, Logo Tiger 3 ve Mikro yazılımlarının 'Form Ba - Bs Hazırlama ve Mutabakat'
özelliğinin birebir karşılığıdır:
1. İlgili ay/yıl için 5.000 TL KDV hariç haddi aşan faturaları tespit eder.
2. Form Ba (Mal ve Hizmet Alımları) ve Form Bs (Mal ve Hizmet Satışları) icmallerini oluşturur.
3. Tedarikçi ve Müşterilere yönelik e-Posta / Yazılı Mutabakat Mektubu çıktısı üretir.
"""

from __future__ import annotations

import sqlite3
from typing import Any, Dict, List


class BaBsService:
    """Form Ba ve Form Bs mutabakat hazırlama ve yönetim servisi."""

    def __init__(self, db_path: str, firma_id: int) -> None:
        self.db_path = db_path
        self.firma_id = firma_id

    def babs_hesapla(
        self, yil: int, ay: int, form_turu: str = "BA", limit_tutar: float = 5000.0
    ) -> Dict[str, Any]:
        """Faturalardan VUK 396 haddini (5.000 TL) aşan Ba veya Bs bildirimini oluşturur."""
        ay_str = f"{ay:02d}"
        bas_tarih = f"{yil}-{ay_str}-01"
        bit_tarih = f"{yil}-{ay_str}-31"

        fatura_turu = "ALIS" if form_turu.upper() == "BA" else "SATIS"

        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()

            # Faturaları cari bazında grupla ve topla (KDV Hariç Matrah Toplamı)
            query = """
                SELECT c.id as cari_id,
                       c.unvan,
                       COALESCE(NULLIF(c.vergi_no, ''), '1111111111') as vergi_tc_no,
                       COUNT(f.id) as belge_sayisi,
                       SUM(f.ara_toplam) as toplam_matrah
                FROM faturalar f
                JOIN cari_kartlar c ON c.id = f.cari_id
                WHERE f.firma_id = ?
                  AND f.fatura_turu = ?
                  AND f.tarih >= ? AND f.tarih <= ?
                GROUP BY c.id
                HAVING toplam_matrah >= ?
                ORDER BY toplam_matrah DESC
            """
            rows = cursor.execute(
                query, (self.firma_id, fatura_turu, bas_tarih, bit_tarih, limit_tutar)
            ).fetchall()

            toplam_belge = sum(r["belge_sayisi"] for r in rows)
            toplam_tutar = sum(r["toplam_matrah"] for r in rows)

            # Ana bildirim kaydını aç / güncelle
            cursor.execute(
                """
                INSERT INTO ba_bs_bildirimleri (
                    firma_id, donem_yil, donem_ay, form_turu, limit_tutar,
                    toplam_belge_sayisi, toplam_matrah, durum
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 'TASLAK')
                ON CONFLICT(firma_id, donem_yil, donem_ay, form_turu) DO UPDATE SET
                    limit_tutar = excluded.limit_tutar,
                    toplam_belge_sayisi = excluded.toplam_belge_sayisi,
                    toplam_matrah = excluded.toplam_matrah
                """,
                (self.firma_id, yil, ay, form_turu, limit_tutar, toplam_belge, toplam_tutar),
            )
            bildirim_id_row = cursor.execute(
                "SELECT id FROM ba_bs_bildirimleri WHERE firma_id = ? AND donem_yil = ? AND donem_ay = ? AND form_turu = ?",
                (self.firma_id, yil, ay, form_turu),
            ).fetchone()
            bildirim_id = bildirim_id_row["id"]

            # Eski satırları temizle ve yenilerini yaz
            cursor.execute("DELETE FROM ba_bs_satirlari WHERE bildirim_id = ?", (bildirim_id,))

            satirlar = []
            for r in rows:
                cursor.execute(
                    """
                    INSERT INTO ba_bs_satirlari (
                        bildirim_id, cari_id, vergi_tc_no, unvan,
                        belge_sayisi, toplam_tutar, mutabakat_durumu
                    ) VALUES (?, ?, ?, ?, ?, ?, 'BEKLIYOR')
                    """,
                    (
                        bildirim_id,
                        r["cari_id"],
                        r["vergi_tc_no"],
                        r["unvan"],
                        r["belge_sayisi"],
                        r["toplam_matrah"],
                    ),
                )
                satirlar.append(
                    {
                        "cari_id": r["cari_id"],
                        "unvan": r["unvan"],
                        "vergi_tc_no": r["vergi_tc_no"],
                        "belge_sayisi": r["belge_sayisi"],
                        "toplam_tutar": r["toplam_matrah"],
                    }
                )

            conn.commit()

            return {
                "bildirim_id": bildirim_id,
                "donem": f"{ay_str}/{yil}",
                "form_turu": form_turu,
                "limit_tutar": limit_tutar,
                "satir_sayisi": len(satirlar),
                "toplam_belge": toplam_belge,
                "toplam_matrah": toplam_tutar,
                "satirlar": satirlar,
            }

    def mutabakat_mektubu_olustur(self, cari_unvan: str, vergi_no: str, yil: int, ay: int, belge_sayisi: int, toplam_tutar: float, form_turu: str = "BA") -> str:
        """Logo Tiger ve Zirve tarzı resmi Ba/Bs Mutabakat Mektubu metni üretir."""
        tur_ad = "Mal/Hizmet Alımı (Form Ba)" if form_turu.upper() == "BA" else "Mal/Hizmet Satışı (Form Bs)"
        return (
            f"SAYIN: {cari_unvan}\n"
            f"VKN / TCKN: {vergi_no}\n\n"
            f"Konu: {yil} Yılı {ay:02d}. Ay Form {form_turu} Mutabakatı\n\n"
            f"Vergi Usul Kanunu 396 Sıra No'lu Genel Tebliği gereğince, şirketimiz kayıtlarında "
            f"{yil}/{ay:02d} döneminde şirketinize ait {tur_ad} detayları aşağıdadır:\n\n"
            f"  • Toplam Belge Adedi : {belge_sayisi} Adet\n"
            f"  • KDV Hariç Toplam Tutar: {toplam_tutar:,.2f} TL\n\n"
            f"Kayıtlarınızın tarafımızla mutabık olup olmadığını onaylayarak kaşe/imzalı olarak "
            f"tarafımıza iletmenizi rica eder, iyi çalışmalar dileriz.\n"
        )
