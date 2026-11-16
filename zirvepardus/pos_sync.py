"""Pardus Hızlı Satış (TurkuazPOS) ve Pardus Finansman Çift Yönlü Senkronizasyon Servisi.

Özellikler:
- %100 Çevrimdışı / Bağımsız çalışabilme desteği.
- İsteğe bağlı (Opt-in) hafif REST/HTTP senkronizasyon sunucusu (Varsayılan port: 5858).
- Muhasebe tarafında fiyat / stok / ürün değiştiğinde POS'a bildirim kuyruğu (Outbox).
- POS tarafında kesilen perakende satış fişlerini otomatik perakende faturaya ve kasa tahsilatına dönüştürme.
- Bağlantı koptuğunda kesintisiz çalışma, bağlantı geldiğinde otomatik uzlaşma (reconciliation).
"""

from __future__ import annotations

import json
import logging
import sqlite3
import threading
from datetime import datetime
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Any, Dict, List, Optional
import urllib.parse

logger = logging.getLogger("zirvepardus.pos_sync")


class PosSyncService:
    """ZirvePardus - TurkuazPOS Çift Yönlü Senkronizasyon Yöneticisi."""

    def __init__(self, db_path: str, firma_id: int = 1, port: int = 5858) -> None:
        self.db_path = db_path
        self.firma_id = firma_id
        self.port = port
        self.server: Optional[HTTPServer] = None
        self.server_thread: Optional[threading.Thread] = None
        self.is_running = False

    def get_ayarlar(self) -> Dict[str, Any]:
        """Firmanın POS entegrasyon ayarlarını getirir."""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            row = cursor.execute(
                "SELECT * FROM pos_entegrasyon_ayarlari WHERE firma_id = ?",
                (self.firma_id,),
            ).fetchone()
            if not row:
                # Varsayılan ayar oluştur
                cursor.execute(
                    """
                    INSERT INTO pos_entegrasyon_ayarlari (
                        firma_id, aktif, pos_uygulama_yolu, sunucu_port, api_anahtari
                    ) VALUES (?, 0, '/home/efrail/Projeler/pardushizlisatis', ?, 'pardus-pos-secret-token')
                    """,
                    (self.firma_id, self.port),
                )
                conn.commit()
                row = cursor.execute(
                    "SELECT * FROM pos_entegrasyon_ayarlari WHERE firma_id = ?",
                    (self.firma_id,),
                ).fetchone()
            return dict(row)

    def set_ayarlar(self, ayarlar: Dict[str, Any]) -> None:
        """POS entegrasyon ayarlarını günceller."""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                UPDATE pos_entegrasyon_ayarlari SET
                    aktif = :aktif,
                    pos_uygulama_yolu = :pos_uygulama_yolu,
                    sunucu_port = :sunucu_port,
                    api_anahtari = :api_anahtari,
                    otomatik_fatura_kesilsin = :otomatik_fatura_kesilsin,
                    varsayilan_kasa_kodu = :varsayilan_kasa_kodu,
                    varsayilan_pos_banka_kodu = :varsayilan_pos_banka_kodu,
                    varsayilan_pesin_cari_kod = :varsayilan_pesin_cari_kod,
                    otomatik_stok_dusulsun = :otomatik_stok_dusulsun
                WHERE firma_id = :firma_id
                """,
                {**ayarlar, "firma_id": self.firma_id},
            )
            conn.commit()

    # ------------------------------------------------------------------
    # KUYRUK İŞLEMLERİ (Muhasebe -> POS)
    # ------------------------------------------------------------------
    def urun_degisikligi_bildir(
        self, olay_tipi: str, stok_id: int, stok_verisi: Dict[str, Any]
    ) -> None:
        """Fiyat, KDV veya barkod değiştiğinde POS senkronizasyon kuyruğuna ekler."""
        ayarlar = self.get_ayarlar()
        if not ayarlar.get("aktif"):
            return  # Entegrasyon kapalıysa işlem yapma

        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO pos_sync_kuyrugu (
                    firma_id, olay_tipi, tablo_adi, kayit_id, veri_json, durum
                ) VALUES (?, ?, 'stok_kartlari', ?, ?, 'BEKLIYOR')
                """,
                (
                    self.firma_id,
                    olay_tipi,
                    stok_id,
                    json.dumps(stok_verisi, ensure_ascii=False),
                ),
            )
            conn.commit()

    def get_bekleyen_degisiklikler(self, limit: int = 100) -> List[Dict[str, Any]]:
        """POS uygulamasının çekmesi için bekleyen fiyat/ürün güncellemelerini döner."""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                """
                SELECT id, olay_tipi, tablo_adi, kayit_id, veri_json, olusturma_zamani
                FROM pos_sync_kuyrugu
                WHERE firma_id = ? AND durum = 'BEKLIYOR'
                ORDER BY id ASC LIMIT ?
                """,
                (self.firma_id, limit),
            ).fetchall()
            return [dict(r) for r in rows]

    def degisiklikleri_onayla(self, kuyruk_id_listesi: List[int]) -> None:
        """POS uygulaması güncellemeleri başarıyla aldığında durumunu günceller."""
        if not kuyruk_id_listesi:
            return
        now_str = datetime.now().isoformat()
        with sqlite3.connect(self.db_path) as conn:
            placeholders = ",".join("?" for _ in kuyruk_id_listesi)
            conn.execute(
                f"""
                UPDATE pos_sync_kuyrugu
                SET durum = 'ILETILDI', gonderim_zamani = ?
                WHERE id IN ({placeholders})
                """,
                [now_str, *kuyruk_id_listesi],
            )
            conn.commit()

    # ------------------------------------------------------------------
    # POS -> MUHASEBE (Satış Fişi Entegrasyonu)
    # ------------------------------------------------------------------
    def pos_fisi_kaydet(self, fis_verisi: Dict[str, Any]) -> Dict[str, Any]:
        """TurkuazPOS'tan gelen satış fişini muhasebeleştirir."""
        pos_fis_id = str(fis_verisi.get("pos_fis_id") or fis_verisi.get("id"))
        fis_no = str(fis_verisi.get("fis_no") or f"POS-{pos_fis_id}")
        tarih = str(fis_verisi.get("tarih") or datetime.now().strftime("%Y-%m-%d"))
        odeme_turu = str(fis_verisi.get("odeme_turu") or "NAKIT")
        toplam_tutar = float(fis_verisi.get("toplam_tutar") or 0.0)
        nakit_tutar = float(fis_verisi.get("nakit_tutar") or 0.0)
        kart_tutar = float(fis_verisi.get("kart_tutar") or 0.0)
        veresiye_tutar = float(fis_verisi.get("veresiye_tutar") or 0.0)
        musteri_adi = str(fis_verisi.get("musteri_adi") or "Perakende Müşteri")
        kalemler = fis_verisi.get("kalemler") or []

        ayarlar = self.get_ayarlar()

        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()

            # 1. Zaten işlenmiş mi kontrol et (Idempotency)
            mevcut = cursor.execute(
                "SELECT id, muhasebelesti FROM pos_gelen_fisler WHERE firma_id = ? AND pos_fis_id = ?",
                (self.firma_id, pos_fis_id),
            ).fetchone()

            if mevcut:
                return {
                    "durum": "OK",
                    "mesaj": "Fiş daha önce kaydedilmiş",
                    "gelen_fis_id": mevcut[0],
                }

            # 2. Gelen fiş kütüğüne yaz
            cursor.execute(
                """
                INSERT INTO pos_gelen_fisler (
                    firma_id, pos_fis_id, pos_kasa_kodu, fis_no, tarih,
                    odeme_turu, toplam_tutar, nakit_tutar, kart_tutar, veresiye_tutar,
                    musteri_adi, kalemler_json, muhasebelesti
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
                """,
                (
                    self.firma_id,
                    pos_fis_id,
                    fis_verisi.get("kasa_kodu", "KASA-1"),
                    fis_no,
                    tarih,
                    odeme_turu,
                    toplam_tutar,
                    nakit_tutar,
                    kart_tutar,
                    veresiye_tutar,
                    musteri_adi,
                    json.dumps(kalemler, ensure_ascii=False),
                ),
            )
            gelen_fis_id = cursor.lastrowid

            # 3. İsteğe Bağlı: Otomatik Perakende Satış Faturası Oluştur
            fatura_id = None
            if ayarlar.get("otomatik_fatura_kesilsin"):
                # Perakende cari kartı var mı kontrol et / oluştur
                cari_row = cursor.execute(
                    "SELECT id FROM cari_kartlar WHERE firma_id = ? AND kod = '120.PERAKENDE'",
                    (self.firma_id,),
                ).fetchone()
                if not cari_row:
                    cursor.execute(
                        """
                        INSERT INTO cari_kartlar (
                            firma_id, kod, unvan, cari_tipi, mukellef_turu, muhasebe_kodu
                        ) VALUES (?, '120.PERAKENDE', 'Perakende Müşteriler (POS)', 'ALICI', 'SAHIS', '120.01')
                        """,
                        (self.firma_id,),
                    )
                    cari_id = cursor.lastrowid
                else:
                    cari_id = cari_row[0]

                cursor.execute(
                    """
                    INSERT INTO faturalar (
                        firma_id, fatura_no, fatura_turu, senaryo, tarih,
                        vade_tarihi, cari_id, odeme_tipi, ara_toplam,
                        kdv_toplam, genel_toplam, aciklama
                    ) VALUES (?, ?, 'SATIS', 'EARSIV', ?, ?, ?, 'KASA', ?, ?, ?, ?)
                    """,
                    (
                        self.firma_id,
                        fis_no,
                        tarih,
                        tarih,
                        cari_id,
                        round(toplam_tutar / 1.20, 2),
                        round(toplam_tutar - (toplam_tutar / 1.20), 2),
                        toplam_tutar,
                        f"Pardus Hızlı Satış Fişi No: {fis_no}",
                    ),
                )
                fatura_id = cursor.lastrowid
                cursor.execute(
                    "UPDATE pos_gelen_fisler SET fatura_id = ? WHERE id = ?",
                    (fatura_id, gelen_fis_id),
                )

            # 4. İsteğe Bağlı: Stok hareketini kaydet (Çıkış)
            if ayarlar.get("otomatik_stok_dusulsun"):
                for k in kalemler:
                    barkod = k.get("barkod")
                    miktar = float(k.get("miktar") or 1.0)
                    birim_fiyat = float(k.get("birim_fiyat") or 0.0)
                    if barkod:
                        stk_row = cursor.execute(
                            "SELECT id FROM stok_kartlari WHERE firma_id = ? AND barkod = ?",
                            (self.firma_id, barkod),
                        ).fetchone()
                        if stk_row:
                            stk_id = stk_row[0]
                            cursor.execute(
                                """
                                INSERT INTO stok_hareketleri (
                                    firma_id, stok_id, depo_kodu, tarih, evrak_no,
                                    islem_turu, aciklama, giris_miktar, cikis_miktar,
                                    birim_fiyat, toplam_tutar, kaynak_modul, kaynak_id
                                ) VALUES (
                                    ?, ?, 'MERKEZ', ?, ?,
                                    'CIKIS', 'Pardus Hızlı Satış Çıkışı', 0.0, ?,
                                    ?, ?, 'POS', ?
                                )
                                """,
                                (
                                    self.firma_id,
                                    stk_id,
                                    tarih,
                                    fis_no,
                                    miktar,
                                    birim_fiyat,
                                    miktar * birim_fiyat,
                                    gelen_fis_id,
                                ),
                            )

            # 5. Kasa Tahsilat Kaydı
            if nakit_tutar > 0:
                kasa_row = cursor.execute(
                    "SELECT id FROM kasa_kartlari WHERE firma_id = ? AND kod = '100.01'",
                    (self.firma_id,),
                ).fetchone()
                if not kasa_row:
                    cursor.execute(
                        """
                        INSERT INTO kasa_kartlari (firma_id, kod, ad, muhasebe_kodu)
                        VALUES (?, '100.01', 'MERKEZ NAKİT KASA', '100.01')
                        """,
                        (self.firma_id,),
                    )
                    kasa_id = cursor.lastrowid
                else:
                    kasa_id = kasa_row[0]

                cursor.execute(
                    """
                    INSERT INTO kasa_hareketleri (
                        firma_id, kasa_id, tarih, makbuz_no, islem_yonu,
                        karsi_tip, aciklama, giris, cikis, kaynak_modul, kaynak_id
                    ) VALUES (
                        ?, ?, ?, ?, 'GIRIS',
                        'DIGER', ?, ?, 0.0, 'POS', ?
                    )
                    """,
                    (
                        self.firma_id,
                        kasa_id,
                        tarih,
                        fis_no,
                        f"POS Nakit Satış Tahsilatı (Fiş: {fis_no})",
                        nakit_tutar,
                        gelen_fis_id,
                    ),
                )

            # ----------------------------------------------------------
            # 6. RESMİ DEFTER MEVZUATI: 2. SINIF (İŞLETME) vs 1. SINIF (BİLANÇO/TDHP)
            # ----------------------------------------------------------
            firma_row = cursor.execute(
                "SELECT defter_turu, unvan FROM firmalar WHERE id = ?",
                (self.firma_id,),
            ).fetchone()
            defter_turu = (firma_row[0] if firma_row else "BILANCO").upper()

            # Kalemlerdeki KDV oranlarına göre matrah ve KDV ayrıştırması
            kdv_gruplari: Dict[float, Dict[str, float]] = {}
            if kalemler:
                for klm in kalemler:
                    oran = float(klm.get("kdv_orani") or 20.0)
                    miktar = float(klm.get("miktar") or 1.0)
                    birim_fiyat = float(klm.get("birim_fiyat") or 0.0)
                    satir_brut = miktar * birim_fiyat
                    if satir_brut <= 0 and toplam_tutar > 0:
                        satir_brut = toplam_tutar

                    matrah = round(satir_brut / (1.0 + (oran / 100.0)), 2)
                    kdv = round(satir_brut - matrah, 2)

                    if oran not in kdv_gruplari:
                        kdv_gruplari[oran] = {"matrah": 0.0, "kdv": 0.0, "toplam": 0.0}
                    kdv_gruplari[oran]["matrah"] += matrah
                    kdv_gruplari[oran]["kdv"] += kdv
                    kdv_gruplari[oran]["toplam"] += satir_brut
            else:
                # Kalem detayı yoksa standart %20 KDV ile ayrıştır
                matrah = round(toplam_tutar / 1.20, 2)
                kdv = round(toplam_tutar - matrah, 2)
                kdv_gruplari[20.0] = {"matrah": matrah, "kdv": kdv, "toplam": toplam_tutar}

            muhasebe_fis_id = None
            isletme_kayit_id = None

            if defter_turu in ("ISLETME", "SERBEST"):
                # ======================================================
                # 2. SINIF TACİR: İŞLETME DEFTERİ GELİR SAYFASINA KAYIT (VUK 194 / DBS)
                # ======================================================
                max_sira_row = cursor.execute(
                    "SELECT COALESCE(MAX(sira_no), 0) FROM isletme_kayitlari WHERE firma_id = ? AND sayfa_turu = 'GELIR'",
                    (self.firma_id,),
                ).fetchone()
                sira_no = int(max_sira_row[0]) + 1

                for kdv_orani, tutarlar in kdv_gruplari.items():
                    cursor.execute(
                        """
                        INSERT INTO isletme_kayitlari (
                            firma_id, sayfa_turu, sira_no, kayit_tarihi, belge_tarihi,
                            belge_no, belge_turu, islem_kodu, alt_tur, cari_unvan,
                            aciklama, kdv_orani, matrah_tutar, kdv_tutar, toplam_tutar,
                            kaynak_modul, kaynak_id
                        ) VALUES (
                            ?, 'GELIR', ?, ?, ?,
                            ?, 'ÖKC', '01.01', 'HASILAT', ?,
                            ?, ?, ?, ?, ?,
                            'POS', ?
                        )
                        """,
                        (
                            self.firma_id,
                            sira_no,
                            tarih,
                            tarih,
                            fis_no,
                            musteri_adi,
                            f"TurkuazPOS Satış Hasılatı (Fiş: {fis_no})",
                            kdv_orani,
                            tutarlar["matrah"],
                            tutarlar["kdv"],
                            tutarlar["toplam"],
                            gelen_fis_id,
                        ),
                    )
                    isletme_kayit_id = cursor.lastrowid
                    sira_no += 1

                cursor.execute(
                    "UPDATE pos_gelen_fisler SET isletme_kayit_id = ? WHERE id = ?",
                    (isletme_kayit_id, gelen_fis_id),
                )

            else:
                # ======================================================
                # 1. SINIF TACİR: GENEL MUHASEBE / BİLANÇO ESASI (TDHP / VUK 182)
                # Çift taraflı kayıt: Borç (100/108/120) = Alacak (600/391)
                # ======================================================
                max_fis_row = cursor.execute(
                    "SELECT COALESCE(MAX(fis_no), 0) FROM muhasebe_fisleri WHERE firma_id = ?",
                    (self.firma_id,),
                ).fetchone()
                yeni_fis_no = int(max_fis_row[0]) + 1

                fis_turu = "TAHSIL" if (kart_tutar == 0 and veresiye_tutar == 0) else "MAHSUP"

                cursor.execute(
                    """
                    INSERT INTO muhasebe_fisleri (
                        firma_id, fis_no, fis_turu, tarih, aciklama,
                        kaynak_modul, kaynak_id, toplam_borc, toplam_alacak
                    ) VALUES (?, ?, ?, ?, ?, 'POS', ?, ?, ?)
                    """,
                    (
                        self.firma_id,
                        yeni_fis_no,
                        fis_turu,
                        tarih,
                        f"Pardus Hızlı Satış Fişi No: {fis_no} ({odeme_turu})",
                        gelen_fis_id,
                        toplam_tutar,
                        toplam_tutar,
                    ),
                )
                muhasebe_fis_id = cursor.lastrowid

                # Hesap Planı Kontrolü & Oluşturma Yardımcısı
                def _get_or_create_hesap(kod: str, ad: str, tip: str) -> None:
                    var_mi = cursor.execute(
                        "SELECT id FROM hesap_plani WHERE firma_id = ? AND kod = ?",
                        (self.firma_id, kod),
                    ).fetchone()
                    if not var_mi:
                        cursor.execute(
                            """
                            INSERT INTO hesap_plani (firma_id, kod, ad, tip, detay)
                            VALUES (?, ?, ?, ?, 1)
                            """,
                            (self.firma_id, kod, ad, tip),
                        )

                satir_sira = 1

                # 1. BORÇ SATIRLARI (Nakit, Kart veya Veresiye)
                if nakit_tutar > 0:
                    kasa_kodu = ayarlar.get("varsayilan_kasa_kodu") or "100.01"
                    _get_or_create_hesap(kasa_kodu, "MERKEZ NAKİT KASA", "AKTIF")
                    cursor.execute(
                        """
                        INSERT INTO muhasebe_fis_satirlari (
                            fis_id, sira_no, hesap_kodu, hesap_adi, evrak_tarihi,
                            evrak_no, belge_turu, aciklama, borc, alacak, kdv_orani
                        ) VALUES (?, ?, ?, 'MERKEZ NAKİT KASA', ?, ?, 'ÖKC', 'POS Nakit Tahsilat', ?, 0.0, 0.0)
                        """,
                        (muhasebe_fis_id, satir_sira, kasa_kodu, tarih, fis_no, nakit_tutar),
                    )
                    satir_sira += 1

                if kart_tutar > 0:
                    pos_kodu = ayarlar.get("varsayilan_pos_banka_kodu") or "108.01"
                    _get_or_create_hesap(pos_kodu, "KREDİ KARTI / POS SLİPLERİ", "AKTIF")
                    cursor.execute(
                        """
                        INSERT INTO muhasebe_fis_satirlari (
                            fis_id, sira_no, hesap_kodu, hesap_adi, evrak_tarihi,
                            evrak_no, belge_turu, aciklama, borc, alacak, kdv_orani
                        ) VALUES (?, ?, ?, 'KREDİ KARTI / POS SLİPLERİ', ?, ?, 'ÖKC', 'POS Kredi Kartı Tahsilat', ?, 0.0, 0.0)
                        """,
                        (muhasebe_fis_id, satir_sira, pos_kodu, tarih, fis_no, kart_tutar),
                    )
                    satir_sira += 1

                if veresiye_tutar > 0:
                    musteri_kodu = ayarlar.get("varsayilan_pesin_cari_kod") or "120.PERAKENDE"
                    _get_or_create_hesap(musteri_kodu, "ALICILAR / PERAKENDE MÜŞTERİ", "AKTIF")
                    cursor.execute(
                        """
                        INSERT INTO muhasebe_fis_satirlari (
                            fis_id, sira_no, hesap_kodu, hesap_adi, evrak_tarihi,
                            evrak_no, belge_turu, aciklama, borc, alacak, kdv_orani
                        ) VALUES (?, ?, ?, 'ALICILAR / PERAKENDE', ?, ?, 'ÖKC', 'POS Veresiye Açık Hesap', ?, 0.0, 0.0)
                        """,
                        (muhasebe_fis_id, satir_sira, musteri_kodu, tarih, fis_no, veresiye_tutar),
                    )
                    satir_sira += 1

                # 2. ALACAK SATIRLARI (600 Yurtiçi Satışlar & 391 Hesaplanan KDV)
                for kdv_orani, tutarlar in kdv_gruplari.items():
                    satis_kodu = f"600.{int(kdv_orani):02d}"
                    kdv_kodu = f"391.{int(kdv_orani):02d}"

                    _get_or_create_hesap(satis_kodu, f"YURTİÇİ SATIŞLAR (%{int(kdv_orani)})", "GELIR")
                    _get_or_create_hesap(kdv_kodu, f"HESAPLANAN KDV (%{int(kdv_orani)})", "PASIF")

                    # 600 Satış Matrahı
                    cursor.execute(
                        """
                        INSERT INTO muhasebe_fis_satirlari (
                            fis_id, sira_no, hesap_kodu, hesap_adi, evrak_tarihi,
                            evrak_no, belge_turu, aciklama, borc, alacak, kdv_orani
                        ) VALUES (?, ?, ?, ?, ?, ?, 'ÖKC', 'POS Perakende Satış Matrahı', 0.0, ?, ?)
                        """,
                        (muhasebe_fis_id, satir_sira, satis_kodu, f"YURTİÇİ SATIŞLAR (%{int(kdv_orani)})", tarih, fis_no, tutarlar["matrah"], kdv_orani),
                    )
                    satir_sira += 1

                    # 391 KDV Tutarı
                    if tutarlar["kdv"] > 0:
                        cursor.execute(
                            """
                            INSERT INTO muhasebe_fis_satirlari (
                                fis_id, sira_no, hesap_kodu, hesap_adi, evrak_tarihi,
                                evrak_no, belge_turu, aciklama, borc, alacak, kdv_orani
                            ) VALUES (?, ?, ?, ?, ?, ?, 'ÖKC', 'POS Hesaplanan KDV', 0.0, ?, ?)
                            """,
                            (muhasebe_fis_id, satir_sira, kdv_kodu, f"HESAPLANAN KDV (%{int(kdv_orani)})", tarih, fis_no, tutarlar["kdv"], kdv_orani),
                        )
                        satir_sira += 1

                cursor.execute(
                    "UPDATE pos_gelen_fisler SET muhasebe_fis_id = ? WHERE id = ?",
                    (muhasebe_fis_id, gelen_fis_id),
                )

            conn.commit()

            return {
                "durum": "OK",
                "mesaj": f"Fiş başarıyla işlendi ({defter_turu})",
                "gelen_fis_id": gelen_fis_id,
                "fatura_id": fatura_id,
                "defter_turu": defter_turu,
                "muhasebe_fis_id": muhasebe_fis_id,
                "isletme_kayit_id": isletme_kayit_id,
            }

    # ------------------------------------------------------------------
    # HTTP SENKRONİZASYON SUNUCUSU (Local API)
    # ------------------------------------------------------------------
    def start_server(self) -> bool:
        """Hafif HTTP senkronizasyon sunucusunu arka planda başlatır."""
        if self.is_running:
            return True

        ayarlar = self.get_ayarlar()
        if not ayarlar.get("aktif"):
            logger.info("POS senkronizasyon ayarı kapalı, sunucu başlatılmadı.")
            return False

        service = self

        class SyncHttpHandler(BaseHTTPRequestHandler):
            def log_message(self, format: str, *args: Any) -> None:
                # Standart HTTP erişim loglarını sessize al
                pass

            def send_json(self, status: int, data: Dict[str, Any]) -> None:
                payload = json.dumps(data, ensure_ascii=False).encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(payload)))
                self.send_header("Access-Control-Allow-Origin", "*")
                self.send_header(
                    "Access-Control-Allow-Headers", "Content-Type, Authorization"
                )
                self.send_header(
                    "Access-Control-Allow-Methods", "GET, POST, OPTIONS"
                )
                self.end_headers()
                self.wfile.write(payload)

            def do_OPTIONS(self) -> None:
                self.send_response(200)
                self.send_header("Access-Control-Allow-Origin", "*")
                self.send_header(
                    "Access-Control-Allow-Headers", "Content-Type, Authorization"
                )
                self.send_header(
                    "Access-Control-Allow-Methods", "GET, POST, OPTIONS"
                )
                self.end_headers()

            def do_GET(self) -> None:
                parsed = urllib.parse.urlparse(self.path)
                path = parsed.path

                # 1. Heartbeat / Sağlık Kontrolü
                if path == "/api/status":
                    self.send_json(
                        200,
                        {
                            "uygulama": "Pardus Finansman",
                            "durum": "ONLINE",
                            "zaman": datetime.now().isoformat(),
                        },
                    )
                    return

                # 2. Bekleyen Fiyat & Ürün Güncellemelerini Çek
                if path == "/api/products/pull-updates":
                    updates = service.get_bekleyen_degisiklikler()
                    self.send_json(
                        200, {"durum": "OK", "sayi": len(updates), "guncellemeler": updates}
                    )
                    return

                # 3. Tüm Aktif Ürün Kataloğunu Çek (İlk kurulum veya tam senkron)
                if path == "/api/products/catalog":
                    with sqlite3.connect(service.db_path) as conn:
                        conn.row_factory = sqlite3.Row
                        rows = conn.execute(
                            """
                            SELECT id, kod, ad, barkod, satis_fiyati, kdv_orani, birim, bakiye
                            FROM stok_kartlari
                            WHERE firma_id = ?
                            """,
                            (service.firma_id,),
                        ).fetchall()
                        urunler = [dict(r) for r in rows]
                    self.send_json(200, {"durum": "OK", "urunler": urunler})
                    return

                self.send_json(404, {"hata": "Bulunamadı"})

            def do_POST(self) -> None:
                content_len = int(self.headers.get("Content-Length", 0))
                body = self.rfile.read(content_len).decode("utf-8")
                try:
                    data = json.loads(body) if body else {}
                except Exception as e:
                    self.send_json(400, {"hata": f"Geçersiz JSON: {e}"})
                    return

                parsed = urllib.parse.urlparse(self.path)
                path = parsed.path

                # 1. Güncellemeleri aldığını onaylama (ACK)
                if path == "/api/products/ack-updates":
                    id_list = data.get("kuyruk_id_listesi", [])
                    service.degisiklikleri_onayla(id_list)
                    self.send_json(200, {"durum": "OK", "onaylanan": len(id_list)})
                    return

                # 2. POS Satış Fişini Muhasebeye Kaydetme
                if path == "/api/sales/push-receipt":
                    sonuc = service.pos_fisi_kaydet(data)
                    self.send_json(200, sonuc)
                    return

                # 3. Toplu Çevrimdışı Fiş Senkronizasyonu (Reconciliation)
                if path == "/api/sales/bulk-push":
                    fisler = data.get("fisler", [])
                    kaydedilenler = []
                    for f in fisler:
                        res = service.pos_fisi_kaydet(f)
                        kaydedilenler.append(res)
                    self.send_json(
                        200,
                        {
                            "durum": "OK",
                            "toplam": len(fisler),
                            "detaylar": kaydedilenler,
                        },
                    )
                    return

                self.send_json(404, {"hata": "Bilinmeyen POST adresi"})

        try:
            self.server = HTTPServer(("127.0.0.1", self.port), SyncHttpHandler)
            self.server_thread = threading.Thread(
                target=self.server.serve_forever, daemon=True
            )
            self.server_thread.start()
            self.is_running = True
            logger.info(
                f"Pardus POS Senkronizasyon Sunucusu 127.0.0.1:{self.port} adresinde başlatıldı."
            )
            return True
        except Exception as err:
            logger.warning(
                f"POS Senkronizasyon sunucusu başlatılamadı (Port meşgul olabilir): {err}"
            )
            self.is_running = False
            return False

    def stop_server(self) -> None:
        """Sunucuyu güvenle kapatır."""
        if self.server:
            self.server.shutdown()
            self.server.server_close()
            self.server = None
        self.is_running = False
        logger.info("Pardus POS Senkronizasyon Sunucusu durduruldu.")
