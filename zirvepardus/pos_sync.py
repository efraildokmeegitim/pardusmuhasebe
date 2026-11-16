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
                cursor.execute(
                    """
                    INSERT INTO faturalar (
                        firma_id, fatura_turu, seri_no, fatura_no, tarih,
                        vade_tarihi, cari_unvan, brut_toplam, kdv_toplam,
                        genel_toplam, aciklama
                    ) VALUES (?, 'SATIS', 'POS', ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        self.firma_id,
                        fis_no,
                        tarih,
                        tarih,
                        musteri_adi,
                        toplam_tutar,
                        round(toplam_tutar * 0.1666, 2),  # Ortalama KDV payı
                        toplam_tutar,
                        f"Pardus Hızlı Satış Fişi No: {fis_no}",
                    ),
                )
                fatura_id = cursor.lastrowid
                cursor.execute(
                    "UPDATE pos_gelen_fisler SET fatura_id = ? WHERE id = ?",
                    (fatura_id, gelen_fis_id),
                )

            # 4. İsteğe Bağlı: Stok miktarlarını düş
            if ayarlar.get("otomatik_stok_dusulsun"):
                for k in kalemler:
                    barkod = k.get("barkod")
                    miktar = float(k.get("miktar") or 1.0)
                    if barkod:
                        cursor.execute(
                            """
                            UPDATE stok_kartlari
                            SET bakiye = bakiye - ?
                            WHERE firma_id = ? AND barkod = ?
                            """,
                            (miktar, self.firma_id, barkod),
                        )

            # 5. Kasa / Banka Tahsilat Kaydı
            if nakit_tutar > 0:
                cursor.execute(
                    """
                    INSERT INTO kasa_hareketleri (
                        firma_id, tarih, hareket_tipi, tutar, aciklama
                    ) VALUES (?, ?, 'GIRIS', ?, ?)
                    """,
                    (
                        self.firma_id,
                        tarih,
                        nakit_tutar,
                        f"POS Nakit Satış Tahsilatı (Fiş: {fis_no})",
                    ),
                )

            conn.commit()

            return {
                "durum": "OK",
                "mesaj": "Fiş başarıyla muhasebeleşti",
                "gelen_fis_id": gelen_fis_id,
                "fatura_id": fatura_id,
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
