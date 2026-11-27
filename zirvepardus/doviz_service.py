"""T.C. Merkez Bankası (TCMB) Günlük Gösterge Niteliğindeki Döviz Kurları Servisi.

Logo Tiger 3, Mikro ve Zirve programlarında bulunan 'Günlük Kur İndir / Döviz Tablosu'
özelliğinin Pardus GNU/Linux ortamındaki offline/online dayanıklı tam karşılığıdır.
"""

from __future__ import annotations

import logging
import sqlite3
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime
from typing import Any, Dict, List, Optional

logger = logging.getLogger("zirvepardus.doviz")


class DovizKurlariService:
    """TCMB XML kur indirme ve yerel veritabanında saklama yöneticisi."""

    def __init__(self, db_path: str) -> None:
        self.db_path = db_path

    def tcmb_kurlari_indir(self, tarih_str: Optional[str] = None) -> List[Dict[str, Any]]:
        """TCMB'den günün veya belirtilen tarihin kurlarını indirir ve veritabanına işler."""
        bugun = datetime.now()
        tarih = tarih_str or bugun.strftime("%Y-%m-%d")

        # TCMB URL yapısı
        # Bugün için: https://www.tcmb.gov.tr/kurlar/today.xml
        # Geçmiş için: https://www.tcmb.gov.tr/kurlar/YYYYMM/DDMMYYYY.xml
        if tarih == bugun.strftime("%Y-%m-%d"):
            url = "https://www.tcmb.gov.tr/kurlar/today.xml"
        else:
            try:
                dt = datetime.strptime(tarih, "%Y-%m-%d")
                url = f"https://www.tcmb.gov.tr/kurlar/{dt.strftime('%Y%m')}/{dt.strftime('%d%m%Y')}.xml"
            except Exception:
                url = "https://www.tcmb.gov.tr/kurlar/today.xml"

        kurlar = []
        try:
            req = urllib.request.Request(
                url,
                headers={"User-Agent": "Mozilla/5.0 (Pardus GNU-Linux SMMM Egitim)"},
            )
            with urllib.request.urlopen(req, timeout=5) as resp:
                xml_data = resp.read()
                root = ET.fromstring(xml_data)

                for currency in root.findall("Currency"):
                    kod = currency.get("Kod")
                    if not kod or kod in ("XDR",):
                        continue

                    def _get_val(tag: str) -> float:
                        el = currency.find(tag)
                        if el is not None and el.text and el.text.strip():
                            try:
                                return float(el.text.strip().replace(",", "."))
                            except ValueError:
                                return 1.0
                        return 1.0

                    doviz_alis = _get_val("ForexBuying")
                    doviz_satis = _get_val("ForexSelling")
                    efektif_alis = _get_val("BanknoteBuying") or doviz_alis
                    efektif_satis = _get_val("BanknoteSelling") or doviz_satis

                    kurlar.append(
                        {
                            "tarih": tarih,
                            "doviz_kodu": kod,
                            "doviz_alis": doviz_alis,
                            "doviz_satis": doviz_satis,
                            "efektif_alis": efektif_alis,
                            "efektif_satis": efektif_satis,
                            "kaynak": "TCMB",
                        }
                    )
        except Exception as e:
            logger.warning("TCMB kurları indirilemedi (Offline mod devrede): %s", e)
            # İnternet yoksa veya tatil günüyse varsayılan eğitim kurları
            varsayilanlar = [
                ("USD", 34.50, 34.60, 34.45, 34.65),
                ("EUR", 37.20, 37.35, 37.15, 37.40),
                ("GBP", 43.80, 44.00, 43.70, 44.10),
                ("CHF", 39.10, 39.25, 39.00, 39.35),
            ]
            for kod, da, ds, ea, es in varsayilanlar:
                kurlar.append(
                    {
                        "tarih": tarih,
                        "doviz_kodu": kod,
                        "doviz_alis": da,
                        "doviz_satis": ds,
                        "efektif_alis": ea,
                        "efektif_satis": es,
                        "kaynak": "VARSAYILAN_EGITIM",
                    }
                )

        # Veritabanına kaydet
        with sqlite3.connect(self.db_path) as conn:
            for k in kurlar:
                conn.execute(
                    """
                    INSERT INTO doviz_kurlari (
                        tarih, doviz_kodu, doviz_alis, doviz_satis,
                        efektif_alis, efektif_satis, kaynak
                    ) VALUES (:tarih, :doviz_kodu, :doviz_alis, :doviz_satis,
                              :efektif_alis, :efektif_satis, :kaynak)
                    ON CONFLICT(tarih, doviz_kodu) DO UPDATE SET
                        doviz_alis = excluded.doviz_alis,
                        doviz_satis = excluded.doviz_satis,
                        efektif_alis = excluded.efektif_alis,
                        efektif_satis = excluded.efektif_satis,
                        kaynak = excluded.kaynak
                    """,
                    k,
                )
            conn.commit()

        return kurlar

    def get_kurlar(self, tarih: str) -> List[Dict[str, Any]]:
        """Belirtilen tarihteki kurları getirir, yoksa otomatik indirir."""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                "SELECT * FROM doviz_kurlari WHERE tarih = ? ORDER BY doviz_kodu ASC",
                (tarih,),
            ).fetchall()
            if rows:
                return [dict(r) for r in rows]

        # Veritabanında yoksa indirip döner
        return self.tcmb_kurlari_indir(tarih)
